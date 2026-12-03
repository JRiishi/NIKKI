"""
Gravitas Engineering Reliability Runtime for NIKKI.
Provides model-agnostic verification rigor, scoped reconnaissance,
contract enforcement, and adaptive loop recovery.
"""

from src.gravitas.contract import (
    TaskContract,
    ContractMode,
    CriterionStatus,
    AcceptanceCriterion,
    PolicyRecord
)
from src.gravitas.ledger import (
    ReconnaissanceTracker,
    EvidenceLedger,
    FailureLedger,
    EvidenceRecord,
    FailureRecord
)
from src.gravitas.circuit_breaker import (
    CircuitBreaker,
    CircuitBreakerError
)
from src.gravitas.runtime import (
    GravitasRuntime,
    GravitasVerdict,
    ReconnaissanceError,
    ScopeViolationError,
    ActionLockError
)

__all__ = [
    "TaskContract",
    "ContractMode",
    "CriterionStatus",
    "AcceptanceCriterion",
    "PolicyRecord",
    "ReconnaissanceTracker",
    "EvidenceLedger",
    "FailureLedger",
    "EvidenceRecord",
    "FailureRecord",
    "CircuitBreaker",
    "CircuitBreakerError",
    "GravitasRuntime",
    "GravitasVerdict",
    "ReconnaissanceError",
    "ScopeViolationError",
    "ActionLockError"
]

