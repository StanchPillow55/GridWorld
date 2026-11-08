import logging
from typing import Any, List, Optional, Tuple

from backend.app.controllers.base import BaseController
from backend.app.controllers.llm_client import LLMJsonClient
from backend.app.schemas import (
    ActionProposal,
    ActionType,
    CandidateAction,
    ProposalRoundRecord
)

logger = logging.getLogger(__name__)


class DirectLLMController(BaseController):
    """
    Controller 4: Direct LLM Controller.
    Single-shot action selection from candidate action catalog without simulation feedback or refinement.
    Tracks model calls, tokens, latency, and estimated cost.
    Strictly 0 simulation calls.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        ollama_url: Optional[str] = None
    ):
        super().__init__(name="Direct LLM Controller (Single-Shot)", controller_type="direct_llm")
        self.client = LLMJsonClient(api_key=api_key, model_name=model_name, ollama_url=ollama_url)
        self.model_name = self.client.openai_model if self.client.api_key else self.client.ollama_model
        self.unknown_action_detected: bool = False

    def reset(self):
        super().reset()
        self.unknown_action_detected = False

    def _call_model(self, prompt: str) -> Optional[dict]:
        messages = [
            {
                "role": "system",
                "content": (
                    "You are an autonomous electrical grid operator. "
                    "Select exactly ONE action_id from the candidate actions. "
                    "Output JSON only: {\"action_id\": \"A...\", \"rationale\": \"...\"}"
                ),
            },
            {"role": "user", "content": prompt},
        ]
        return self.client.complete_json(messages, self.resource_usage)

    def act(
        self,
        observation: Any,
        candidates: List[CandidateAction],
        adapter: Any,
        step_idx: int = 1
    ) -> Tuple[ActionProposal, List[ProposalRoundRecord]]:
        import numpy as np

        self.unknown_action_detected = False
        max_rho = float(np.max(observation.rho))
        mean_rho = float(np.mean(observation.rho))
        worst_line = int(np.argmax(observation.rho))

        catalog_desc = "\n".join([f"- {c.action_id}: {c.description}" for c in candidates])
        prompt = (
            f"Step: {step_idx}\n"
            f"Current Grid Telemetry:\n"
            f"- Peak line loading (rho): {max_rho:.3f} (Worst line: #{worst_line})\n"
            f"- Mean line loading: {mean_rho:.3f}\n"
            f"Available Candidate Actions:\n"
            f"{catalog_desc}\n\n"
            "Select the best action_id to protect grid resilience. Return JSON only: {\"action_id\": \"A...\", \"rationale\": \"...\"}"
        )

        model_resp = self._call_model(prompt)

        if model_resp and "action_id" in model_resp:
            action_id = str(model_resp.get("action_id", "")).strip().upper()
            rationale = str(model_resp.get("rationale", "Direct LLM decision."))
            matched = next((c for c in candidates if c.action_id.upper() == action_id), None)
            if matched is not None:
                self.fallback_used = False
                self.unknown_action_detected = False
                return ActionProposal(
                    action_id=matched.action_id,
                    action_type=matched.action_type,
                    target_id=matched.target_id,
                    target_bus=matched.target_bus,
                    redispatch_val=matched.redispatch_val,
                    rationale=f"[Direct LLM: {self.client.last_provider}:{self.client.last_model}] {rationale}"
                ), []

            self.fallback_used = False
            self.unknown_action_detected = True
            logger.warning("Rejected direct-LLM action_id %r; it is not in the candidate catalog", action_id)
            return ActionProposal(
                action_id="INVALID",
                action_type=ActionType.NOOP,
                target_id=None,
                target_bus=None,
                redispatch_val=None,
                rationale=(
                    f"[Rejected output] Unrecognized candidate ID '{action_id or '<empty>'}'. "
                    "Malformed LLM action rejected; executed safe physical NOOP."
                ),
            ), []

        self.fallback_used = True
        self.unknown_action_detected = False
        return ActionProposal(
            action_id="A0",
            action_type=ActionType.NOOP,
            rationale="[Fallback - Offline Mode] Model endpoint unreachable; defaulting to passive monitoring (labeled as fallback)."
        ), []
