import json
import logging
from typing import Any, List, Optional, Tuple
import numpy as np

from backend.app.controllers.base import BaseController
from backend.app.controllers.llm_client import LLMJsonClient
from backend.app.controllers.selection import better_forecast
from backend.app.schemas import (
    ActionProposal,
    ActionType,
    CandidateAction,
    ProposalRoundRecord
)

logger = logging.getLogger(__name__)


class RefinementLLMController(BaseController):
    """
    Controller 5: LLM Controller with Online Simulation Feedback & Refinement.
    Implements the instrumented Propose -> Simulate -> Evaluate -> Revise loop:
    1. LLM proposes candidate action from catalog.
    2. Grid2Op simulates forecasted effect (obs.simulate(action, time_step=1)).
    3. Independent evaluator scores physical outcome.
    4. If congested or divergent, LLM receives structured feedback and revises up to max_rounds (default: 3).
    5. Highest-ranked evaluated proposal is executed.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        ollama_url: Optional[str] = None,
        max_rounds: int = 3,
        overload_threshold: float = 0.90
    ):
        super().__init__(name="Simulation-Guided Refinement LLM", controller_type="refinement_llm")
        self.client = LLMJsonClient(api_key=api_key, model_name=model_name, ollama_url=ollama_url)
        self.model_name = self.client.openai_model if self.client.api_key else self.client.ollama_model
        self.max_rounds = max_rounds
        self.overload_threshold = overload_threshold
        self.unknown_action_detected: bool = False

    def reset(self):
        super().reset()
        self.unknown_action_detected = False

    def _call_model(self, messages: List[dict]) -> Optional[dict]:
        return self.client.complete_json(messages, self.resource_usage)

    def act(
        self,
        observation: Any,
        candidates: List[CandidateAction],
        adapter: Any,
        step_idx: int = 1
    ) -> Tuple[ActionProposal, List[ProposalRoundRecord]]:
        self.unknown_action_detected = False
        current_max_rho = float(np.max(observation.rho))
        mean_rho = float(np.mean(observation.rho))
        worst_line = int(np.argmax(observation.rho))
        candidates_by_id = {c.action_id.upper(): c for c in candidates}

        catalog_desc = "\n".join([f"- {c.action_id}: {c.description}" for c in candidates])

        system_prompt = (
            "You are an autonomous electrical grid operator. "
            "You will propose actions, receive simulation forecast feedback, and revise your decisions if needed. "
            "Output JSON only: {\"action_id\": \"A...\", \"rationale\": \"...\"}"
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": (
                    f"Step {step_idx}: Current telemetry: Peak line rho = {current_max_rho:.3f} (Worst line: #{worst_line}), "
                    f"Mean rho = {mean_rho:.3f}.\n"
                    f"Candidate Actions:\n{catalog_desc}\n\n"
                    "Propose your initial action_id."
                )
            }
        ]

        round_records: List[ProposalRoundRecord] = []
        best_candidate = candidates[0]
        best_index: Optional[int] = None
        best_rho: Optional[float] = None
        best_done = True
        rejected_output = False

        # Attempt online refinement loop up to max_rounds
        for round_num in range(1, self.max_rounds + 1):
            model_resp = self._call_model(messages)

            # If model is unavailable, run structured offline refinement fallback
            if not model_resp or "action_id" not in model_resp:
                self.fallback_used = True
                self.unknown_action_detected = False
                return self._offline_refinement_policy(
                    observation=observation,
                    candidates=candidates,
                    adapter=adapter,
                    step_idx=step_idx
                )

            proposed_id = str(model_resp.get("action_id", "")).strip().upper()
            rationale = str(model_resp.get("rationale", "Proposed by LLM."))
            candidate = candidates_by_id.get(proposed_id)
            if candidate is None:
                rejected_output = True
                logger.warning("Rejected refinement action_id %r; it is not in the candidate catalog", proposed_id)
                round_records.append(
                    ProposalRoundRecord(
                        round_index=round_num,
                        action_id=proposed_id or "<empty>",
                        action_type=ActionType.NOOP,
                        rationale=rationale,
                        simulated_max_rho=999.0,
                        simulated_done=True,
                        feedback=(
                            f"Rejected: action_id {proposed_id or '<empty>'} is not in the candidate catalog. "
                            "No substitute action was simulated."
                        ),
                        selected=False,
                    )
                )
                if round_num < self.max_rounds:
                    messages.append({"role": "assistant", "content": json.dumps({"action_id": proposed_id, "rationale": rationale})})
                    messages.append({
                        "role": "user",
                        "content": (
                            f"action_id {proposed_id or '<empty>'} is not in the catalog. "
                            "Reply with one of the listed action_id values."
                        ),
                    })
                continue

            self.fallback_used = False

            # Simulate forecasted effect
            self.resource_usage.simulation_calls += 1
            proposal = ActionProposal(
                action_id=candidate.action_id,
                action_type=candidate.action_type,
                target_id=candidate.target_id,
                target_bus=candidate.target_bus,
                redispatch_val=candidate.redispatch_val,
                rationale=rationale
            )
            g2op_action, is_valid = adapter.create_grid2op_action(proposal)

            sim_max_rho = 999.0
            sim_done = True
            feedback = ""

            if is_valid:
                try:
                    sim_obs, sim_r, sim_done, sim_info = observation.simulate(g2op_action, time_step=1)
                    if sim_obs is not None:
                        sim_max_rho = float(np.max(sim_obs.rho))
                        if sim_done:
                            feedback = f"Simulation feedback: Action {proposed_id} causes grid collapse/blackout! Revise immediately."
                        elif sim_max_rho >= 1.0:
                            feedback = f"Simulation feedback: Action {proposed_id} leaves thermal overload (peak rho: {sim_max_rho:.3f} >= 1.0). Revise proposal."
                        elif sim_max_rho > current_max_rho and current_max_rho >= self.overload_threshold:
                            feedback = f"Simulation feedback: Action {proposed_id} increases congestion to {sim_max_rho:.3f} (worse than current {current_max_rho:.3f}). Revise proposal."
                        else:
                            feedback = f"Simulation feedback: Action {proposed_id} safe and effective (forecast peak rho: {sim_max_rho:.3f}). Accepted."
                    else:
                        feedback = f"Simulation feedback: Action {proposed_id} diverged numerical solver."
                except Exception as e:
                    feedback = f"Simulation feedback: Exception {str(e)}."
            else:
                feedback = f"Action {proposed_id} is illegal in current state."

            if better_forecast(sim_max_rho, sim_done, best_rho, best_done):
                best_rho = sim_max_rho
                best_done = False
                best_candidate = candidate
                best_index = round_num - 1

            round_record = ProposalRoundRecord(
                round_index=round_num,
                action_id=candidate.action_id,
                action_type=candidate.action_type,
                target_id=candidate.target_id,
                rationale=rationale,
                simulated_max_rho=round(sim_max_rho, 4) if sim_max_rho < 900 else 999.0,
                simulated_done=sim_done,
                feedback=feedback,
                selected=False
            )
            round_records.append(round_record)

            # Stop early only when this round is the best surviving forecast and is under the threshold.
            if best_index == len(round_records) - 1 and sim_max_rho < self.overload_threshold and not sim_done:
                break

            # If another round is allowed, append feedback to conversation
            if round_num < self.max_rounds:
                messages.append({"role": "assistant", "content": json.dumps({"action_id": proposed_id, "rationale": rationale})})
                messages.append({
                    "role": "user",
                    "content": f"{feedback}\nPlease evaluate alternative options from the catalog and provide a revised action_id."
                })

        if best_index is not None and 0 <= best_index < len(round_records):
            self.fallback_used = False
            self.unknown_action_detected = False
            round_records[best_index].selected = True
            projected = f"{best_rho:.3f}"
            decision = (
                f"[Refinement LLM: {self.client.last_provider}:{self.client.last_model}] "
                f"Selected {best_candidate.action_id} after {len(round_records)} refinement rounds "
                f"(lowest surviving forecast peak rho: {projected})."
            )
        elif rejected_output:
            self.fallback_used = False
            self.unknown_action_detected = True
            decision = (
                "[Rejected output] No returned action_id was in the candidate catalog. "
                "Invalid identifiers were not replaced with other catalog actions. Executed do-nothing."
            )
            return ActionProposal(
                action_id="INVALID",
                action_type=ActionType.NOOP,
                target_id=None,
                target_bus=None,
                redispatch_val=None,
                rationale=decision,
            ), round_records
        else:
            self.fallback_used = False
            self.unknown_action_detected = False
            decision = (
                f"[Refinement LLM: {self.client.last_provider}:{self.client.last_model}] "
                f"Selected {best_candidate.action_id} after {len(round_records)} refinement rounds "
                "(no surviving forecast)."
            )

        chosen_proposal = ActionProposal(
            action_id=best_candidate.action_id,
            action_type=best_candidate.action_type,
            target_id=best_candidate.target_id,
            target_bus=best_candidate.target_bus,
            redispatch_val=best_candidate.redispatch_val,
            rationale=decision,
        )
        return chosen_proposal, round_records

    def _offline_refinement_policy(
        self,
        observation: Any,
        candidates: List[CandidateAction],
        adapter: Any,
        step_idx: int
    ) -> Tuple[ActionProposal, List[ProposalRoundRecord]]:
        """
        Deterministic emulation of the 3-round Propose -> Simulate -> Evaluate -> Revise loop
        used when external LLM endpoints are unreachable, with explicit fallback labeling.
        """
        current_max_rho = float(np.max(observation.rho))
        round_records: List[ProposalRoundRecord] = []
        best_candidate = candidates[0]
        best_index: Optional[int] = None
        best_rho: Optional[float] = None
        best_done = True

        test_queue = []
        if current_max_rho >= self.overload_threshold:
            if len(candidates) > 1:
                test_queue.append(candidates[1])
            if len(candidates) > 4:
                test_queue.append(candidates[4])
            elif len(candidates) > 2:
                test_queue.append(candidates[2])
            if len(candidates) > 2 and candidates[2] not in test_queue:
                test_queue.append(candidates[2])
            elif len(candidates) > 3 and candidates[3] not in test_queue:
                test_queue.append(candidates[3])
        else:
            test_queue.append(candidates[0])
            if len(candidates) > 1:
                test_queue.append(candidates[1])

        for r_idx, cand in enumerate(test_queue[:self.max_rounds]):
            self.resource_usage.simulation_calls += 1
            prop = ActionProposal(
                action_id=cand.action_id,
                action_type=cand.action_type,
                target_id=cand.target_id,
                target_bus=cand.target_bus,
                redispatch_val=cand.redispatch_val,
                rationale=cand.description
            )
            g2op_act, is_valid = adapter.create_grid2op_action(prop)

            sim_max_rho = 999.0
            sim_done = True
            feedback = ""

            if is_valid:
                try:
                    sim_obs, _, sim_done, _ = observation.simulate(g2op_act, time_step=1)
                    if sim_obs is not None:
                        sim_max_rho = float(np.max(sim_obs.rho))
                        if sim_done:
                            feedback = f"Simulation feedback: {cand.action_id} causes blackout. Rejected."
                        elif sim_max_rho >= 1.0:
                            feedback = f"Simulation feedback: {cand.action_id} leaves severe overload (rho: {sim_max_rho:.3f}). Rejected, revising."
                        else:
                            feedback = f"Simulation feedback: {cand.action_id} relieves overload (rho: {sim_max_rho:.3f}). Accepted."
                except Exception as e:
                    feedback = f"Simulation exception: {e}"

            if better_forecast(sim_max_rho, sim_done, best_rho, best_done):
                best_rho = sim_max_rho
                best_done = False
                best_candidate = cand
                best_index = len(round_records)

            round_records.append(
                ProposalRoundRecord(
                    round_index=r_idx + 1,
                    action_id=cand.action_id,
                    action_type=cand.action_type,
                    target_id=cand.target_id,
                    rationale=cand.description,
                    simulated_max_rho=round(sim_max_rho, 4) if sim_max_rho < 900 else 999.0,
                    simulated_done=sim_done,
                    feedback=feedback,
                    selected=False
                )
            )

            if best_index == len(round_records) - 1 and not sim_done and sim_max_rho < self.overload_threshold:
                break

        if best_index is not None and 0 <= best_index < len(round_records):
            round_records[best_index].selected = True
            projected = f"{best_rho:.3f}"
        else:
            projected = "none"

        chosen = ActionProposal(
            action_id=best_candidate.action_id,
            action_type=best_candidate.action_type,
            target_id=best_candidate.target_id,
            target_bus=best_candidate.target_bus,
            redispatch_val=best_candidate.redispatch_val,
            rationale=(
                "[Simulation-Guided Refinement - Offline Fallback] "
                f"Selected {best_candidate.action_id} after {len(round_records)} evaluation rounds "
                f"(lowest surviving forecast peak rho: {projected})."
            )
        )
        return chosen, round_records
