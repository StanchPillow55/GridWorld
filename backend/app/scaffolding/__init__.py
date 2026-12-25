"""GridWorld Research Scaffolding Layer.

Approved near-term research scaffolding components:
1. contracts: Extensible simulator and controller adapter contracts.
2. budgeting: Fair controller benchmarking with explicit operational and compute budgets.
3. adversarial: Automated adversarial scenario discovery quarantined to DEV split.
4. history: Cross-experiment strategy revision and trajectory failure repository.
"""

from backend.app.scaffolding.contracts.adapters import (
    SimulatorAdapterContract,
    GridControllerContract,
    Grid2OpSimulatorAdapter,
    GridControllerAdapter,
)
from backend.app.scaffolding.budgeting.budgets import (
    ControllerBudgetConfig,
    BudgetExceededError,
    BudgetEnforcementStatus,
    BudgetEnforcedControllerWrapper,
)
from backend.app.scaffolding.budgeting.disclosure import (
    ComparativeBenchmarkDisclosure,
)
from backend.app.scaffolding.adversarial.quarantine import (
    ScenarioQuarantineEnforcer,
)
from backend.app.scaffolding.adversarial.discovery import (
    AdversarialSearchParameters,
    AdversarialDiscoveryResult,
    AdversarialScenarioDiscoveryProtocol,
    AdversarialScenarioDiscovery,
)
from backend.app.scaffolding.history.repository import (
    HistoryFilter,
    FailureDiagnosis,
    ExperimentHistoryProtocol,
    ExperimentHistoryRepository,
)
from backend.app.scaffolding.history.revision import (
    StrategyRevisionPlan,
    StrategyRevisionInterface,
    StrategyRevisionEngine,
)

__all__ = [
    "SimulatorAdapterContract",
    "GridControllerContract",
    "Grid2OpSimulatorAdapter",
    "GridControllerAdapter",
    "ControllerBudgetConfig",
    "BudgetExceededError",
    "BudgetEnforcementStatus",
    "BudgetEnforcedControllerWrapper",
    "ComparativeBenchmarkDisclosure",
    "ScenarioQuarantineEnforcer",
    "AdversarialSearchParameters",
    "AdversarialDiscoveryResult",
    "AdversarialScenarioDiscoveryProtocol",
    "AdversarialScenarioDiscovery",
    "HistoryFilter",
    "FailureDiagnosis",
    "ExperimentHistoryProtocol",
    "ExperimentHistoryRepository",
    "StrategyRevisionPlan",
    "StrategyRevisionInterface",
    "StrategyRevisionEngine",
]
