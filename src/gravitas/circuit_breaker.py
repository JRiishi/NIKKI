from typing import Dict, Any, Optional
from src.gravitas.ledger import FailureLedger

class CircuitBreakerError(Exception):
    """Raised when an exact failure retry or excessive loop is blocked."""
    pass

class CircuitBreaker:
    """
    Invariant 4 & Recovery Protocol: Circuit Breaker.
    Monitors execution loops, blocks byte-identical failed retries,
    and forces strategy mutation when failures repeat.
    """

    def __init__(self, failure_ledger: FailureLedger, max_repeats_before_diagnose: int = 2, max_cycles: int = 3):
        self.ledger = failure_ledger
        self.max_repeats = max_repeats_before_diagnose
        self.max_cycles = max_cycles
        self.tripped = False
        self.trip_reason: Optional[str] = None

    def guard_action(self, task_id: str, action: str, target: str, error_context: str = "") -> None:
        """
        Check before an action executes whether it is an exact retry of a recorded failure.
        """
        if self.tripped:
            raise CircuitBreakerError(f"Circuit breaker TRIPPED: {self.trip_reason}. User input or replan required.")

        # Check for exact failure retry
        if self.ledger.is_exact_retry(action, target, error_context):
            raise CircuitBreakerError(
                f"Blocked exact retry of failed action on '{target}'. "
                f"Gravitas Invariant 4 requires diagnosis or a mutated strategy before retrying."
            )

        # Check repeat failure count on this task
        task_failures = self.ledger.count_failures_for_task(task_id)
        if task_failures >= self.max_cycles:
            self.tripped = True
            self.trip_reason = f"Task [{task_id}] exceeded {self.max_cycles} verification/execution failure cycles."
            raise CircuitBreakerError(self.trip_reason)

    def should_force_diagnosis(self, task_id: str) -> bool:
        """Return True if repeated failure requires explicit root-cause diagnosis mode."""
        return self.ledger.count_failures_for_task(task_id) >= self.max_repeats

