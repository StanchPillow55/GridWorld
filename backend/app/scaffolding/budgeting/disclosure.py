"""Comparative benchmark resource disclosure and standardized reporting tables."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from backend.app.schemas import ExperimentRecord
from backend.app.scaffolding.budgeting.budgets import ControllerBudgetConfig


class ComparativeBenchmarkDisclosure(BaseModel):
    """Standardized disclosure of operational, simulation, and inference budgets alongside actual consumption."""

    scenario_id: str
    controller_type: str
    action_budget: int = Field(default=15, description="Allowed non-noop interventions.")
    actions_taken: int = Field(default=0, description="Actual non-noop interventions applied.")
    forecast_budget_per_step: int = Field(default=5, description="Allowed simulation calls per step.")
    simulation_calls_total: int = Field(default=0, description="Total simulation calls executed.")
    simulation_calls_per_step: float = Field(default=0.0, description="Mean simulations per executed step.")
    model_calls_total: int = Field(default=0, description="Total model inference requests made.")
    prompt_tokens_total: int = Field(default=0, description="Total prompt tokens consumed.")
    completion_tokens_total: int = Field(default=0, description="Total completion tokens generated.")
    total_tokens: int = Field(default=0, description="Total tokens consumed.")
    estimated_cost_usd: float = Field(default=0.0, description="Estimated total model API cost in USD.")
    latency_p95_ms: float = Field(default=0.0, description="Model latency or execution time in ms.")
    fallback_used: bool = Field(default=False, description="Whether fallback policy was triggered.")
    information_set_size: int = Field(default=8, description="Candidate action catalog size presented.")

    # Scientific benchmark performance metrics
    survival_steps: int = Field(default=0, description="Steps survived before blackout or horizon.")
    max_steps: int = Field(default=30, description="Episode horizon limit.")
    survived: bool = Field(default=False, description="Whether episode survived to horizon.")
    hard_failure: bool = Field(default=False, description="Whether terminal state was blackout/divergence.")
    overload_severity: float = Field(default=0.0, description="Integrated thermal violation severity.")

    @classmethod
    def from_experiment_record(
        cls,
        record: ExperimentRecord,
        budget_config: Optional[ControllerBudgetConfig] = None,
        candidate_count: int = 8,
    ) -> "ComparativeBenchmarkDisclosure":
        """Construct disclosure from persisted ExperimentRecord and budget configuration."""
        metrics = record.metrics
        res = metrics.resource_usage

        action_budget = (
            budget_config.max_total_actions
            if (budget_config and budget_config.max_total_actions is not None)
            else (getattr(record, "max_total_actions", None) or 15)
        )
        record_forecast_budget = getattr(record, "forecast_budget", None)
        forecast_budget = (
            budget_config.forecast_budget_per_step
            if (budget_config and budget_config.forecast_budget_per_step is not None)
            else (record_forecast_budget if record_forecast_budget is not None else 5)
        )
        record_catalog_limit = getattr(record, "candidate_catalog_limit", None)
        catalog_size = record_catalog_limit if record_catalog_limit is not None else (candidate_count or 8)

        ctrl_name = (
            record.controller_type.value
            if hasattr(record.controller_type, "value")
            else str(record.controller_type)
        )

        steps_count = max(1, metrics.survival_steps)
        sims_per_step = (
            res.simulation_calls / steps_count if steps_count > 0 else 0.0
        )

        return cls(
            scenario_id=record.scenario_id,
            controller_type=ctrl_name,
            action_budget=action_budget,
            actions_taken=metrics.actions_taken,
            forecast_budget_per_step=forecast_budget,
            simulation_calls_total=res.simulation_calls,
            simulation_calls_per_step=round(sims_per_step, 2),
            model_calls_total=res.model_calls,
            prompt_tokens_total=res.prompt_tokens,
            completion_tokens_total=res.completion_tokens,
            total_tokens=res.total_tokens,
            estimated_cost_usd=round(res.estimated_cost_usd, 6),
            latency_p95_ms=round(res.model_latency_ms, 2),
            fallback_used=metrics.fallback_used,
            information_set_size=catalog_size,
            survival_steps=metrics.survival_steps,
            max_steps=metrics.max_steps,
            survived=metrics.survived,
            hard_failure=metrics.hard_failure,
            overload_severity=round(metrics.overload_severity, 3),
        )

    @classmethod
    def generate_comparison_table(
        cls, disclosures: List["ComparativeBenchmarkDisclosure"]
    ) -> str:
        """Generate a standardized Markdown comparison table disclosing resource consumption."""
        if not disclosures:
            return "No benchmark disclosures available."

        headers = [
            "Controller",
            "Scenario",
            "Actions (Used/Budg)",
            "Sims (Tot/Step)",
            "Model Calls",
            "Total Tokens",
            "Cost ($)",
            "Survived (Steps)",
            "Fallback",
        ]

        rows = []
        for d in disclosures:
            surv_str = f"{'YES' if d.survived else 'NO'} ({d.survival_steps}/{d.max_steps})"
            fb_str = "YES" if d.fallback_used else "NO"
            rows.append(
                [
                    d.controller_type,
                    d.scenario_id,
                    f"{d.actions_taken}/{d.action_budget}",
                    f"{d.simulation_calls_total} ({d.simulation_calls_per_step:.1f})",
                    str(d.model_calls_total),
                    str(d.total_tokens),
                    f"${d.estimated_cost_usd:.4f}",
                    surv_str,
                    fb_str,
                ]
            )

        col_widths = [len(h) for h in headers]
        for row in rows:
            for idx, val in enumerate(row):
                col_widths[idx] = max(col_widths[idx], len(val))

        def format_row(vals: List[str]) -> str:
            padded = [v.ljust(col_widths[i]) for i, v in enumerate(vals)]
            return "| " + " | ".join(padded) + " |"

        separator = "|-" + "-|-".join(["-" * w for w in col_widths]) + "-|"
        lines = [format_row(headers), separator]
        for r in rows:
            lines.append(format_row(r))

        return "\n".join(lines)

    @classmethod
    def generate_comparison_dict(
        cls, disclosures: List["ComparativeBenchmarkDisclosure"]
    ) -> List[Dict[str, Any]]:
        """Return disclosures as list of dictionaries."""
        return [d.model_dump() for d in disclosures]
