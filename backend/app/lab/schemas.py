from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class BudgetVector(BaseModel):
    """
    Disaggregated 4-vector computational resource accounting.
    Forecast calls and LLM tokens are strictly separated and never summed into a single composite metric.
    """
    simulation_calls: int = Field(0, description="Number of AC/DC power-flow forecast lookaheads executed.")
    model_calls: int = Field(0, description="Number of LLM inference invocations.")
    prompt_tokens: int = Field(0, description="Total prompt tokens consumed across model calls.")
    completion_tokens: int = Field(0, description="Total completion tokens generated across model calls.")
    wall_time_ms: float = Field(0.0, description="Total wall-clock execution latency in milliseconds.")


class StudyStatus(str, Enum):
    INITIALIZED = "initialized"
    DISCOVERY_RUNNING = "discovery_running"
    DISCOVERY_CLOSED = "discovery_closed"
    DIAGNOSIS_CLOSED = "diagnosis_closed"
    VALIDATION_CLOSED = "validation_closed"
    COMPLETED = "completed"
    FAILED = "failed"


class StudyOutcome(str, Enum):
    POSITIVE_INTERVENTION = "positive_intervention"
    EXOGENOUS_COLLAPSE = "exogenous_collapse"
    UNEXPLAINED_BY_SINGLE_ACTION = "unexplained_by_single_action"
    NEGATIVE_RESULT = "negative_result"
    NOTHING_LEFT_TO_TEST = "nothing_left_to_test"


class DiscoveryRow(BaseModel):
    """Result of evaluating a single disturbance attack candidate during discovery."""
    attack_index: int = Field(..., description="Index of the attack trial (e.g. line_id).")
    line_id: int = Field(..., description="Target transmission line forced offline.")
    injection_step: int = Field(2, description="Timestep at which disturbance occurred.")
    planner_survival_steps: int = Field(..., description="Steps survived by target planner.")
    planner_survived: bool = Field(..., description="Whether target planner survived the full horizon.")
    planner_peak_rho: float = Field(..., description="Peak transmission line loading under planner.")
    noop_survival_steps: int = Field(..., description="Steps survived by Do-Nothing triviality baseline.")
    noop_survived: bool = Field(..., description="Whether Do-Nothing survived the full horizon.")
    noop_peak_rho: float = Field(..., description="Peak transmission line loading under Do-Nothing.")
    classification: str = Field(
        ...,
        description=(
            "non_trivial_failure only when the planner fails before the horizon and do-nothing "
            "survives the whole horizon; outage_sufficient when do-nothing fails at the injection "
            "step; planner_survived when the planner finishes the horizon; "
            "both_failed_distinct_horizons when both fail on different timings; error when a run failed."
        ),
    )
    replay_divergence: float = Field(0.0, description="Max divergence observed in fresh environment re-execution.")
    resource_vector: BudgetVector = Field(default_factory=BudgetVector)
    action_summary: List[str] = Field(default_factory=list, description="Sequence of actions executed by planner.")


class DiscoverySpaceConfig(BaseModel):
    """Pre-registered boundary configuration for the discovery disturbance space."""
    space_id: str
    domain: str = "grid2op.l2rpn_case14_sandbox"
    env_name: str = "l2rpn_case14_sandbox"
    chronic_id: int = 1
    seed: int = 42
    horizon: int = 10
    injection_step: int = 2
    candidate_lines: List[int] = Field(default_factory=lambda: list(range(20)))
    target_controller: str = "simulation_planner"
    baseline_controller: str = "noop"
    budgets: Dict[str, int] = Field(default_factory=lambda: {"forecast_budget": 5, "catalog_cap": 8})
    description: str = ""


class CounterfactualResult(BaseModel):
    """Trajectory intervention: replace one committed action and evaluate physical impact."""
    step: int = Field(..., description="Timestep where action substitution occurred.")
    original_action_id: str = Field(..., description="Action originally executed by the controller.")
    substituted_action_id: str = Field(..., description="Candidate action swapped in at this step.")
    original_survival_steps: int
    substituted_survival_steps: int
    original_peak_rho: float
    substituted_peak_rho: float
    delta_rho: float = Field(..., description="substituted_peak_rho - original_peak_rho")
    outcome: str = Field(
        ...,
        description="One of: 'causal_candidate', 'unexplained_by_single_action', 'exogenous_collapse'."
    )
    is_positive_control: bool = Field(False, description="Whether this evaluation is a known baseline control (e.g. Chronic 3 Line 7).")
    later_actions_invalid: int = Field(0, description="Recorded actions that were physically illegal after the substitution.")
    survival_changed: bool = Field(False, description="True when survival steps or the survived flag changed. Independent of the loading delta.")


class SandboxPolicyResult(BaseModel):
    """Policy intervention: force candidate action once, then allow controller to resume."""
    step: int
    forced_action_id: str
    survival_steps: int
    survived: bool
    peak_rho: float
    resource_vector: BudgetVector = Field(default_factory=BudgetVector)
    accepted: bool = Field(..., description="True if policy intervention maintains or improves survival without regressions.")
    rejection_reason: Optional[str] = None


class ScoreboardEntry(BaseModel):
    """Paired evaluation row on the sealed manifest under pre-registered budgets."""
    controller_name: str
    matched: bool = Field(..., description="True if running under identical candidate catalogs and forecast caps.")
    scenario_id: str
    chronic_id: int
    survived: bool
    survival_steps: int
    max_steps: int = 10
    peak_rho: float
    resource_vector: BudgetVector = Field(default_factory=BudgetVector)


class ResourceFourVector(BaseModel):
    """Forecasts, model calls, tokens, and wall time, kept as four separate numbers."""
    forecasts: int = 0
    model_calls: int = 0
    tokens: int = 0
    wall_time_ms: float = 0.0


class SealedComparisonRow(BaseModel):
    """One sealed manifest row: unpatched planner, do-nothing control, and classification."""
    scenario_id: str
    chronic_id: int
    line_id: int
    injection_step: int
    seed: int
    horizon: int
    planner_survived: bool
    planner_survival_steps: int
    planner_peak_rho: float
    noop_survived: bool
    noop_survival_steps: int
    noop_peak_rho: float
    classification: str
    planner_resources: ResourceFourVector = Field(default_factory=ResourceFourVector)
    noop_resources: ResourceFourVector = Field(default_factory=ResourceFourVector)
    planner_error: Optional[str] = None
    noop_error: Optional[str] = None
    direct_llm_included: bool = False
    direct_llm_survived: Optional[bool] = None
    direct_llm_survival_steps: Optional[int] = None
    direct_llm_peak_rho: Optional[float] = None
    direct_llm_resources: Optional[ResourceFourVector] = None
    direct_llm_fallback_used: Optional[bool] = None
    direct_llm_note: Optional[str] = None


class Level2Record(BaseModel):
    """One Level 2 acquisition and revision decision. It does not contain sealed rows."""
    acquisition: str
    revision: str
    forecast_cap: int
    prior_forecast_cap: int
    prompt_hash: str
    prior_prompt_hash: str
    trial_line_id: Optional[int] = None
    reason: str
    prior: Optional[str] = None
    epistemic_uncertainty: Optional[str] = None
    memory: Optional[str] = None
    resources: Optional[ResourceFourVector] = None
    live_adaptive_discovery: Optional[str] = None


class StudyNote(BaseModel):
    """Final auditable research artifact summarizing a complete discovery laboratory study."""
    study_id: str
    domain: str = "grid2op.l2rpn_case14_sandbox"
    created_at: str
    git_commit: str
    discovery_space_id: str
    sealed_manifest_hash: str
    status: StudyStatus
    outcome: Optional[StudyOutcome] = None
    reported_case: Optional[DiscoveryRow] = None
    counterfactual: Optional[CounterfactualResult] = None
    sandbox_patch: Optional[SandboxPolicyResult] = None
    scoreboard: List[ScoreboardEntry] = Field(default_factory=list)
    sealed_table: List[SealedComparisonRow] = Field(default_factory=list)
    level2: Optional[Level2Record] = None
    limitations: str = Field(
        "Simulation environment is a quasi-steady AC/DC power-flow on a 14-bus test grid. "
        "Findings evaluate algorithmic lookahead resilience, not utility operational security."
    )
