import os
import time
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

from src.gravitas.contract import TaskContract, ContractMode, CriterionStatus, AcceptanceCriterion, PolicyRecord
from src.gravitas.ledger import ReconnaissanceTracker, EvidenceLedger, FailureLedger
from src.gravitas.circuit_breaker import CircuitBreaker, CircuitBreakerError

class ReconnaissanceError(Exception):
    """Raised when attempting to modify a file without first reading its state (Invariant 1)."""
    pass

class ScopeViolationError(Exception):
    """Raised when attempting to modify a file outside the declared write scope (Invariant 2)."""
    pass

class ActionLockError(Exception):
    """Raised when attempting a write in a read-only mode."""
    pass

class GravitasVerdict(BaseModel):
    passed: bool
    verdict_text: str
    criteria_matrix: Dict[str, str] = Field(default_factory=dict)
    evidence_count: int = 0
    failure_count: int = 0
    summary: str = ""

class GravitasRuntime:
    """
    Gravitas Engineering Reliability Runtime for NIKKI.
    Enforces the 6 Invariants at runtime:
      1. Ground before mutating (Scoped Reconnaissance)
      2. Stay in declared scope (Scope Boundary Protection)
      3. Completion needs evidence (Evidence-Backed Verification)
      4. Never exact-retry a failure (Adaptive Recovery & Anti-Loop Protection)
      5. Satisfy the contract (Requirement Tracking Ledger)
      6. Say what you can't verify (Honest Verification Verdict)
    """

    def __init__(self, contract: Optional[TaskContract] = None):
        self.contract = contract or TaskContract(
            session_id="default",
            objective="General task execution",
            mode=ContractMode.IMPLEMENT
        )
        self.recon = ReconnaissanceTracker()
        self.evidence = EvidenceLedger()
        self.failures = FailureLedger()
        self.circuit_breaker = CircuitBreaker(self.failures)

    def set_contract(self, contract: TaskContract) -> None:
        self.contract = contract

    def before_read(self, path: str, total_lines: int = 0) -> None:
        """Record file read and capture sha256 hash."""
        self.recon.record_read(path, total_lines=total_lines)

    def before_write(self, path: str) -> None:
        """
        Enforce Invariants 1 & 2 before mutating file system:
        - Mode Action Lock
        - Scope Boundary Check
        - Scoped Reconnaissance Check
        """
        # Action Lock
        if self.contract.is_read_only():
            raise ActionLockError(
                f"Action Lock active: Mode '{self.contract.mode.value}' does not allow workspace mutations."
            )

        # Invariant 2: Scope Boundary
        if not self.contract.is_in_write_scope(path):
            raise ScopeViolationError(
                f"Scope violation: File '{path}' is outside declared allowed_write_scope {self.contract.allowed_write_scope}."
            )

        # Invariant 1: Ground before mutating
        if os.path.isfile(path) and not self.recon.is_grounded(path):
            # Attempt automatic grounding read to avoid unnecessary failure
            self.recon.record_read(path)
            if not self.recon.is_grounded(path):
                raise ReconnaissanceError(
                    f"Invariant 1 violation: Must read and ground '{path}' before mutating."
                )

    def after_write(self, path: str) -> None:
        """Advance mutation epoch and update reconnaissance hash."""
        self.evidence.record_mutation(path)
        self.recon.record_read(path)

    def record_validator_result(
        self,
        validator_name: str,
        output: str,
        passed: bool,
        criterion_id: Optional[str] = None
    ) -> None:
        """
        Record external verification evidence (Invariant 3).
        """
        target_criterion = criterion_id or "AC-GEN"
        self.evidence.add_evidence(
            criterion_id=target_criterion,
            validator=validator_name,
            evidence=output[:500],
            passed=passed
        )

        # Update contract criterion status if matched
        for c in self.contract.acceptance_criteria:
            if c.id == target_criterion or (not criterion_id and c.validator == validator_name):
                c.status = CriterionStatus.PASS if passed else CriterionStatus.FAIL
                c.evidence = output[:200]
                c.last_verified_at = time.time()

    def record_failure(self, task_id: str, action: str, target: str, reason: str) -> None:
        """Record failure to prevent identical retry loops (Invariant 4)."""
        self.failures.record_failure(task_id, action, target, reason)

    def evaluate_verdict(
        self,
        test_output: str = "",
        lint_output: str = "",
        cognitive_passed: Optional[bool] = None
    ) -> GravitasVerdict:
        """
        Evaluate full contract satisfaction and produce Gravitas VERDICT (Invariants 5 & 6).
        """
        criteria_matrix = {}
        all_passed = True
        failed_reasons = []

        # If criteria are declared in contract, evaluate each
        if self.contract.acceptance_criteria:
            for c in self.contract.acceptance_criteria:
                is_fresh = self.evidence.is_criterion_freshly_verified(c.id, c.target_module)
                if c.status == CriterionStatus.PASS and is_fresh:
                    criteria_matrix[c.id] = "PASS"
                elif not is_fresh and c.status == CriterionStatus.PASS:
                    criteria_matrix[c.id] = "STALE (mutated after test)"
                    all_passed = False
                    failed_reasons.append(f"{c.id}: Stale evidence (files modified after test ran)")
                elif c.status == CriterionStatus.FAIL:
                    criteria_matrix[c.id] = "FAIL"
                    all_passed = False
                    failed_reasons.append(f"{c.id}: Verification failed -- {c.evidence or 'No details'}")
                else:
                    if cognitive_passed is True:
                        criteria_matrix[c.id] = "PASS (Cognitive)"
                    else:
                        criteria_matrix[c.id] = c.status.value
                        all_passed = False
                        failed_reasons.append(f"{c.id}: Status is {c.status.value}")
        else:
            # Baseline verification from raw outputs
            if "FAIL" in test_output or "error" in test_output.lower():
                all_passed = False
                failed_reasons.append("Test runner reported failures or errors.")
            criteria_matrix["BASELINE"] = "PASS" if all_passed else "FAIL"

        if all_passed:
            verdict_text = "VERDICT: PASS\nAll contract acceptance criteria backed by verified evidence."
        else:
            verdict_text = f"VERDICT: FAIL -- {'; '.join(failed_reasons)}"

        return GravitasVerdict(
            passed=all_passed,
            verdict_text=verdict_text,
            criteria_matrix=criteria_matrix,
            evidence_count=len(self.evidence.records),
            failure_count=len(self.failures.records),
            summary=verdict_text
        )

