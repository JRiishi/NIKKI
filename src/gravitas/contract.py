from enum import Enum
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

class ContractMode(str, Enum):
    ANSWER = "answer"
    RESEARCH = "research"
    PLAN = "plan"
    REVIEW = "review"
    DEBUG = "debug"
    IMPLEMENT = "implement"
    MIGRATION = "migration"
    SECURITY_REVIEW = "security-review"

class CriterionStatus(str, Enum):
    PENDING = "PENDING"
    SUPPORTED = "SUPPORTED"
    PASS = "PASS"
    FAIL = "FAIL"
    BLOCKED = "BLOCKED"
    UNVERIFIABLE = "UNVERIFIABLE"

class AcceptanceCriterion(BaseModel):
    id: str
    description: str
    status: CriterionStatus = CriterionStatus.PENDING
    target_module: Optional[str] = None
    validator: Optional[str] = None
    evidence: Optional[str] = None
    last_verified_at: Optional[float] = None

class PolicyRecord(BaseModel):
    planning: str = "compact"  # direct | compact | deep | replan
    context_depth: str = "dependency"
    verification_depth: str = "impact"  # targeted | impact | suite | full
    delegation: str = "none"
    reason_codes: List[str] = Field(default_factory=list)

class TaskContract(BaseModel):
    """
    Gravitas Task Contract: Machine-readable declaration established at task start.
    Defines the mode, objective, acceptance criteria, scope boundaries, and policy profile.
    """
    session_id: str
    objective: str
    mode: ContractMode = ContractMode.IMPLEMENT
    acceptance_criteria: List[AcceptanceCriterion] = Field(default_factory=list)
    non_goals: List[str] = Field(default_factory=list)
    risk: str = "medium"  # low | medium | high
    budget: str = "balanced"  # lean | balanced | deep
    allowed_write_scope: List[str] = Field(default_factory=list)
    verification_depth: str = "targeted"  # targeted | impact | suite | full
    policy: PolicyRecord = Field(default_factory=PolicyRecord)

    def is_in_write_scope(self, file_path: str) -> bool:
        """Check if file_path is permitted by allowed_write_scope."""
        if not self.allowed_write_scope:
            return True  # If unconstrained, allow writes within workspace

        import os
        norm_target = os.path.normpath(file_path).replace("\\", "/")
        for allowed in self.allowed_write_scope:
            norm_allowed = os.path.normpath(allowed).replace("\\", "/")
            if norm_target == norm_allowed or norm_target.startswith(norm_allowed.rstrip("/") + "/"):
                return True
        return False

    def is_read_only(self) -> bool:
        """Action lock: read-only modes disallow workspace mutations."""
        return self.mode in (
            ContractMode.ANSWER,
            ContractMode.RESEARCH,
            ContractMode.PLAN,
            ContractMode.REVIEW,
            ContractMode.SECURITY_REVIEW
        )

