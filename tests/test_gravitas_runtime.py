import os
import tempfile
import unittest
from src.gravitas import (
    GravitasRuntime,
    TaskContract,
    ContractMode,
    CriterionStatus,
    AcceptanceCriterion,
    CircuitBreakerError,
    ScopeViolationError,
    ActionLockError
)
from src.tools.registry import ToolRegistry

class TestGravitasRuntime(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.workspace = self.temp_dir.name
        self.sample_file = os.path.join(self.workspace, "app.py")
        with open(self.sample_file, "w", encoding="utf-8") as f:
            f.write("def hello():\n    return 'world'\n")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_01_invariant_1_scoped_reconnaissance_grounding(self):
        """Invariant 1: Ground before mutating. File reads capture hashes, grounding is tracked."""
        runtime = GravitasRuntime()

        # Before reading, sample_file is on disk but not in read records
        self.assertFalse(runtime.recon.is_grounded(self.sample_file))

        # Record a read
        runtime.before_read(self.sample_file, total_lines=2)
        self.assertTrue(runtime.recon.is_grounded(self.sample_file))

        # Modifying disk content externally makes prior read stale
        with open(self.sample_file, "a", encoding="utf-8") as f:
            f.write("# comment\n")
        self.assertFalse(runtime.recon.is_grounded(self.sample_file))

    def test_02_invariant_2_scope_boundary_enforcement(self):
        """Invariant 2: Stay in declared scope. Writes outside allowed_write_scope are blocked."""
        allowed_path = os.path.join(self.workspace, "allowed.py")
        disallowed_path = os.path.join(self.workspace, "secret.py")

        contract = TaskContract(
            session_id="test-scope",
            objective="Scoped fix",
            allowed_write_scope=[allowed_path]
        )
        runtime = GravitasRuntime(contract=contract)

        # Allowed path passes scope check
        runtime.before_write(allowed_path)

        # Disallowed path raises ScopeViolationError
        with self.assertRaises(ScopeViolationError):
            runtime.before_write(disallowed_path)

    def test_03_action_lock_in_read_only_mode(self):
        """Action lock: Read-only modes block file writes at hook level."""
        contract = TaskContract(
            session_id="test-plan-only",
            objective="Plan only",
            mode=ContractMode.PLAN
        )
        runtime = GravitasRuntime(contract=contract)

        with self.assertRaises(ActionLockError):
            runtime.before_write(self.sample_file)

    def test_04_invariant_3_completion_needs_fresh_evidence(self):
        """Invariant 3: Evidence predating the latest file mutation is stale and cannot satisfy completion."""
        runtime = GravitasRuntime()
        c = AcceptanceCriterion(
            id="AC-1",
            description="Function hello returns world",
            target_module=self.sample_file,
            validator="test_runner"
        )
        contract = TaskContract(
            session_id="test-evidence",
            objective="Verify fresh evidence",
            acceptance_criteria=[c]
        )
        runtime.set_contract(contract)

        # 1. Record validator pass before mutation
        runtime.record_validator_result("test_runner", "1 passed", passed=True, criterion_id="AC-1")
        self.assertTrue(runtime.evidence.is_criterion_freshly_verified("AC-1", target_module=self.sample_file))

        # 2. File is mutated!
        runtime.after_write(self.sample_file)

        # 3. Evidence is now STALE!
        self.assertFalse(runtime.evidence.is_criterion_freshly_verified("AC-1", target_module=self.sample_file))
        verdict = runtime.evaluate_verdict()
        self.assertFalse(verdict.passed)
        self.assertIn("STALE", verdict.criteria_matrix["AC-1"])

        # 4. Re-running validator after mutation restores freshness
        runtime.record_validator_result("test_runner", "1 passed (fresh)", passed=True, criterion_id="AC-1")
        self.assertTrue(runtime.evidence.is_criterion_freshly_verified("AC-1", target_module=self.sample_file))
        verdict2 = runtime.evaluate_verdict()
        self.assertTrue(verdict2.passed)

    def test_05_invariant_4_circuit_breaker_anti_loop(self):
        """Invariant 4: Never exact-retry a failure. CircuitBreaker blocks byte-identical failed retries."""
        runtime = GravitasRuntime()

        task_id = "task-fix-bug"
        action = "patch_file"
        target = "utils.py"
        error_reason = "TypeError: cannot unpack non-iterable"

        # Record initial failure
        runtime.record_failure(task_id, action, target, error_reason)

        # Guard action: attempting the exact same failed action throws CircuitBreakerError
        with self.assertRaises(CircuitBreakerError):
            runtime.circuit_breaker.guard_action(task_id, action, target, error_reason)

        # A mutated strategy (different action/target/error) is permitted
        runtime.circuit_breaker.guard_action(task_id, "write_file", target, "clean rewrite")

    def test_06_tool_registry_integration(self):
        """Test ToolRegistry natively enforces Gravitas invariants during execution."""
        contract = TaskContract(
            session_id="registry-test",
            objective="Testing tool registry",
            allowed_write_scope=[self.workspace]
        )
        runtime = GravitasRuntime(contract=contract)
        registry = ToolRegistry(gravitas_runtime=runtime)

        # Writing to an unread existing file triggers automatic grounding or succeeds
        res = registry.execute("write_file", path=self.sample_file, content="def hello(): return 'nikki'\n")
        self.assertTrue(res.success)
        self.assertTrue(runtime.recon.is_grounded(self.sample_file))

    def test_07_invariants_5_and_6_verdict_format(self):
        """Invariants 5 & 6: Satisfy contract & emit unambiguous Gravitas VERDICT."""
        runtime = GravitasRuntime()
        c1 = AcceptanceCriterion(id="AC-1", description="Feature works", validator="test_runner")
        c2 = AcceptanceCriterion(id="AC-2", description="Lint is clean", validator="run_lint")
        contract = TaskContract(
            session_id="verdict-test",
            objective="Produce verdict",
            acceptance_criteria=[c1, c2]
        )
        runtime.set_contract(contract)

        # Initially PENDING -> VERDICT: FAIL
        v1 = runtime.evaluate_verdict()
        self.assertFalse(v1.passed)
        self.assertIn("VERDICT: FAIL", v1.verdict_text)

        # Satisfy both criteria with fresh passes -> VERDICT: PASS
        runtime.record_validator_result("test_runner", "test output passed", passed=True, criterion_id="AC-1")
        runtime.record_validator_result("run_lint", "lint clean", passed=True, criterion_id="AC-2")

        v2 = runtime.evaluate_verdict()
        self.assertTrue(v2.passed)
        self.assertIn("VERDICT: PASS", v2.verdict_text)

if __name__ == "__main__":
    unittest.main()

