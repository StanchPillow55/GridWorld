"""Operational and computational budget enforcement for autonomous grid controllers."""

from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, Field, model_validator

from backend.app.schemas import (
    ActionProposal,
    ActionType,
    CandidateAction,
    ProposalRoundRecord,
    ResourceUsage,
)


class ControllerBudgetConfig(BaseModel):
    """Budget configuration constraining operational actions and computational resources."""

    # Operational action budget
    max_total_actions: int = Field(default=15, description="Max non-noop interventions per episode.")
    action_cooldown_steps: int = Field(default=1, description="Minimum steps between non-noop actions.")

    # Simulation / forecast budget
    forecast_budget_per_step: int = Field(default=5, description="Max simulation lookahead calls per step.")
    max_forecast_budget_total: int = Field(default=50, description="Max total simulation calls per episode.")

    # Model inference budget
    max_model_calls_per_step: int = Field(default=3, description="Max model calls per step.")
    max_model_calls_total: int = Field(default=50, description="Max total model calls per episode.")
    max_token_budget_total: int = Field(default=100000, description="Total prompt + completion token ceiling.")

    # Wall-clock latency budget
    step_timeout_seconds: float = Field(default=30.0, description="Wall-clock execution cutoff per step in seconds.")

    @model_validator(mode="before")
    @classmethod
    def handle_aliases(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        aliases = {
            "max_actions": "max_total_actions",
            "action_cooldown": "action_cooldown_steps",
            "simulation_budget_per_step": "forecast_budget_per_step",
            "simulation_budget_total": "max_forecast_budget_total",
            "model_call_budget": "max_model_calls_total",
            "token_budget": "max_token_budget_total",
        }
        converted = dict(data)
        for alias, target in aliases.items():
            if alias in converted and target not in converted:
                converted[target] = converted.pop(alias)
        return converted

    @property
    def max_actions(self) -> int:
        return self.max_total_actions

    @property
    def action_cooldown(self) -> int:
        return self.action_cooldown_steps

    @property
    def simulation_budget_per_step(self) -> int:
        return self.forecast_budget_per_step

    @property
    def simulation_budget_total(self) -> int:
        return self.max_forecast_budget_total

    @property
    def model_call_budget(self) -> int:
        return self.max_model_calls_total

    @property
    def token_budget(self) -> int:
        return self.max_token_budget_total


class BudgetExceededError(RuntimeError):
    """Raised when an operation exceeds its configured operational or compute budget."""

    def __init__(
        self,
        resource: str,
        limit: Any,
        consumed: Any,
        message: Optional[str] = None,
    ):
        self.resource = resource
        self.limit = limit
        self.consumed = consumed
        msg = message or f"Budget exceeded for resource '{resource}': consumed {consumed} exceeds limit of {limit}."
        super().__init__(msg)


class BudgetEnforcementStatus(BaseModel):
    """Telemetry detailing remaining and consumed resources across all budget dimensions."""

    actions_taken: int = 0
    actions_remaining: int
    last_action_step: Optional[int] = None
    cooldown_active: bool = False
    cooldown_remaining_steps: int = 0
    forecasts_used_this_step: int = 0
    forecasts_remaining_this_step: int
    forecasts_used_total: int = 0
    forecasts_remaining_total: int
    model_calls_total: int = 0
    model_calls_remaining_total: int
    tokens_used_total: int = 0
    tokens_remaining_total: int
    budget_exhausted: bool = False
    exhausted_resource: Optional[str] = None


class BudgetEnforcedControllerWrapper:
    """Wraps any GridControllerContract or BaseController to enforce strict budgets.

    Enforces:
    1. Operational action cooldown and total action limits.
    2. Simulation / forecast calls per step and episode total.
    3. Model calls and token limits.
    """

    def __init__(
        self,
        controller: Any,
        budget_config: Optional[ControllerBudgetConfig] = None,
        strict_mode: bool = False,
    ):
        self.controller = controller
        self.config = budget_config or ControllerBudgetConfig()
        self.strict_mode = strict_mode

        # Tracking state
        self.actions_taken: int = 0
        self.last_action_step: Optional[int] = None
        self.forecasts_used_this_step: int = 0
        self.forecasts_used_total: int = 0
        self.model_calls_total: int = 0
        self.tokens_used_total: int = 0
        self.current_step: int = 0

    def initialize_budget(self, config: ControllerBudgetConfig) -> None:
        """Update active budget configuration and reset counters."""
        self.config = config
        self.reset()

    @property
    def name(self) -> str:
        return getattr(self.controller, "name", "budget_enforced_controller")

    @property
    def controller_type(self) -> str:
        ctrl_type = getattr(self.controller, "controller_type", "budget_enforced")
        if hasattr(ctrl_type, "value"):
            return str(ctrl_type.value)
        return str(ctrl_type)

    def check_action_permitted(self, action_type: Any, current_step: int) -> bool:
        """Check whether a non-noop action is permitted at current_step."""
        is_noop = (
            action_type == ActionType.NOOP
            or action_type == "noop"
            or action_type == "A0"
        )
        if is_noop:
            return True

        if self.actions_taken >= self.config.max_total_actions:
            return False

        if self.last_action_step is not None:
            elapsed = current_step - self.last_action_step
            if elapsed <= self.config.action_cooldown_steps:
                return False

        return True

    def record_action(self, action_type: Any, current_step: int) -> None:
        """Record consumption of a non-noop action."""
        is_noop = (
            action_type == ActionType.NOOP
            or action_type == "noop"
            or action_type == "A0"
        )
        if not is_noop:
            self.actions_taken += 1
            self.last_action_step = current_step

    def check_forecast_permitted(self) -> bool:
        """Check whether another simulation / forecast call is permitted."""
        step_ok = self.forecasts_used_this_step < self.config.forecast_budget_per_step
        total_ok = self.forecasts_used_total < self.config.max_forecast_budget_total
        return step_ok and total_ok

    def consume_simulation_call(self, count: int = 1) -> None:
        """Register simulation call consumption; raise BudgetExceededError if limit breached."""
        if self.forecasts_used_this_step + count > self.config.forecast_budget_per_step:
            raise BudgetExceededError(
                resource="forecast_budget_per_step",
                limit=self.config.forecast_budget_per_step,
                consumed=self.forecasts_used_this_step + count,
            )
        if self.forecasts_used_total + count > self.config.max_forecast_budget_total:
            raise BudgetExceededError(
                resource="max_forecast_budget_total",
                limit=self.config.max_forecast_budget_total,
                consumed=self.forecasts_used_total + count,
            )
        self.forecasts_used_this_step += count
        self.forecasts_used_total += count

    def consume_model_call(
        self, prompt_tokens: int = 0, completion_tokens: int = 0
    ) -> None:
        """Register model call and token consumption; raise BudgetExceededError if limit breached."""
        if self.model_calls_total + 1 > self.config.max_model_calls_total:
            raise BudgetExceededError(
                resource="max_model_calls_total",
                limit=self.config.max_model_calls_total,
                consumed=self.model_calls_total + 1,
            )
        tokens = prompt_tokens + completion_tokens
        if self.tokens_used_total + tokens > self.config.max_token_budget_total:
            raise BudgetExceededError(
                resource="max_token_budget_total",
                limit=self.config.max_token_budget_total,
                consumed=self.tokens_used_total + tokens,
            )
        self.model_calls_total += 1
        self.tokens_used_total += tokens

    def get_budget_status(self) -> BudgetEnforcementStatus:
        """Compute current budget status across all dimensions."""
        actions_rem = max(0, self.config.max_total_actions - self.actions_taken)
        step_sims_rem = max(0, self.config.forecast_budget_per_step - self.forecasts_used_this_step)
        total_sims_rem = max(0, self.config.max_forecast_budget_total - self.forecasts_used_total)
        calls_rem = max(0, self.config.max_model_calls_total - self.model_calls_total)
        tokens_rem = max(0, self.config.max_token_budget_total - self.tokens_used_total)

        cooldown_active = False
        cooldown_remaining = 0
        if self.last_action_step is not None:
            elapsed = self.current_step - self.last_action_step
            if elapsed <= self.config.action_cooldown_steps:
                cooldown_active = True
                cooldown_remaining = (self.config.action_cooldown_steps - elapsed) + 1

        exhausted = False
        exhausted_res = None
        if actions_rem == 0:
            exhausted = True
            exhausted_res = "max_total_actions"
        elif total_sims_rem == 0:
            exhausted = True
            exhausted_res = "max_forecast_budget_total"
        elif calls_rem == 0:
            exhausted = True
            exhausted_res = "max_model_calls_total"
        elif tokens_rem == 0:
            exhausted = True
            exhausted_res = "max_token_budget_total"

        return BudgetEnforcementStatus(
            actions_taken=self.actions_taken,
            actions_remaining=actions_rem,
            last_action_step=self.last_action_step,
            cooldown_active=cooldown_active,
            cooldown_remaining_steps=cooldown_remaining,
            forecasts_used_this_step=self.forecasts_used_this_step,
            forecasts_remaining_this_step=step_sims_rem,
            forecasts_used_total=self.forecasts_used_total,
            forecasts_remaining_total=total_sims_rem,
            model_calls_total=self.model_calls_total,
            model_calls_remaining_total=calls_rem,
            tokens_used_total=self.tokens_used_total,
            tokens_remaining_total=tokens_rem,
            budget_exhausted=exhausted,
            exhausted_resource=exhausted_res,
        )

    def act(
        self,
        observation: Any,
        candidates: List[CandidateAction],
        adapter: Optional[Any] = None,
        step_idx: int = 1,
    ) -> Tuple[ActionProposal, List[ProposalRoundRecord]]:
        """Execute decision cycle with budget enforcement."""
        self.current_step = step_idx
        self.forecasts_used_this_step = 0

        # Sync telemetry before action
        initial_usage = self.get_resource_usage()
        prev_sims = initial_usage.simulation_calls
        prev_models = initial_usage.model_calls
        prev_tokens = initial_usage.total_tokens

        # Call underlying controller
        if hasattr(self.controller, "act"):
            try:
                proposal, rounds = self.controller.act(observation, candidates, adapter, step_idx)
            except TypeError:
                proposal, rounds = self.controller.act(observation, candidates)
        else:
            raise TypeError(f"Wrapped object {self.controller} does not implement act().")

        # Sync telemetry after action
        post_usage = self.get_resource_usage()
        sim_delta = max(0, post_usage.simulation_calls - prev_sims)
        model_delta = max(0, post_usage.model_calls - prev_models)
        token_delta = max(0, post_usage.total_tokens - prev_tokens)

        self.forecasts_used_this_step += sim_delta
        self.forecasts_used_total += sim_delta
        self.model_calls_total += model_delta
        self.tokens_used_total += token_delta

        # Check action permissions
        if proposal.action_type != ActionType.NOOP:
            permitted = self.check_action_permitted(proposal.action_type, step_idx)
            if not permitted:
                if self.strict_mode:
                    reason = (
                        "cooldown active"
                        if (
                            self.last_action_step is not None
                            and (step_idx - self.last_action_step) <= self.config.action_cooldown_steps
                        )
                        else "action limit reached"
                    )
                    raise BudgetExceededError(
                        resource="action_budget",
                        limit=self.config.max_total_actions,
                        consumed=self.actions_taken,
                        message=f"Action '{proposal.action_id}' blocked: {reason}.",
                    )
                else:
                    # Gracefully degrade to safe NOOP
                    reason = (
                        f"cooldown active (cooldown={self.config.action_cooldown_steps})"
                        if (
                            self.last_action_step is not None
                            and (step_idx - self.last_action_step) <= self.config.action_cooldown_steps
                        )
                        else f"max actions reached ({self.config.max_total_actions})"
                    )
                    proposal = ActionProposal(
                        action_id="A0",
                        action_type=ActionType.NOOP,
                        rationale=f"[Budget Enforced: {reason}] Suppressed action '{proposal.action_id}'; safe NOOP substituted.",
                    )
            else:
                self.record_action(proposal.action_type, step_idx)

        return proposal, rounds

    def reset(self) -> None:
        """Reset budget counters and underlying controller."""
        self.actions_taken = 0
        self.last_action_step = None
        self.forecasts_used_this_step = 0
        self.forecasts_used_total = 0
        self.model_calls_total = 0
        self.tokens_used_total = 0
        self.current_step = 0
        if hasattr(self.controller, "reset") and callable(self.controller.reset):
            self.controller.reset()

    def get_resource_usage(self) -> ResourceUsage:
        """Retrieve resource usage from underlying controller or internal counters."""
        if hasattr(self.controller, "get_resource_usage") and callable(
            self.controller.get_resource_usage
        ):
            return self.controller.get_resource_usage()
        if hasattr(self.controller, "resource_usage") and isinstance(
            self.controller.resource_usage, ResourceUsage
        ):
            return self.controller.resource_usage
        return ResourceUsage(
            simulation_calls=self.forecasts_used_total,
            model_calls=self.model_calls_total,
            total_tokens=self.tokens_used_total,
        )

    @property
    def fallback_used(self) -> bool:
        return getattr(self.controller, "fallback_used", False)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.controller, name)
