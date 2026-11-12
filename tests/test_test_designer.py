import unittest
from src.service.model_service import LocalModelService
from src.memory.working_memory import TaskNode
from src.testing.test_designer import TestDesigner, TestSpecification, TestCaseSpec, QualityAspect

class TestTestDesigner(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.service = LocalModelService()
        cls.designer = TestDesigner(model_service=cls.service)

    def test_01_deterministic_fallback_generation(self):
        """Test zero-LLM deterministic fallback adheres to Ponytail Principle."""
        goal = "Build a Tic-Tac-Toe game in Python with Minimax AI."
        spec = self.designer._deterministic_fallback(goal)

        self.assertIsInstance(spec, TestSpecification)
        self.assertGreaterEqual(len(spec.quality_aspects), 2)
        self.assertGreaterEqual(len(spec.test_cases), 3)
        self.assertGreaterEqual(len(spec.edge_cases), 2)

        # Check domain-specific edge cases for Tic-Tac-Toe
        edge_case_str = " ".join(spec.edge_cases).lower()
        self.assertIn("occupied", edge_case_str)
        self.assertIn("draw", edge_case_str)

    def test_02_enrich_tasks_injects_spec_and_ensures_test_task(self):
        """Test that tasks are enriched with test criteria and an explicit test task is appended if missing."""
        spec = self.designer._deterministic_fallback("Build a markdown parser")
        initial_tasks = [
            TaskNode(id="task_1", title="Analyze syntax", description="Study markdown rules"),
            TaskNode(id="task_2", title="Implement parser", description="Build token converter")
        ]

        enriched = self.designer.enrich_tasks(initial_tasks, spec)

        # Each original task should receive test_spec
        for t in enriched[:2]:
            self.assertIn("test_spec", t.inputs)
            self.assertIn("quality aspects", t.inputs.get("criteria", "").lower())

        # Should have appended a dedicated test verification task
        self.assertEqual(len(enriched), 3)
        self.assertEqual(enriched[-1].id, "task_3")
        self.assertIn("test", enriched[-1].title.lower())
        self.assertEqual(enriched[-1].dependencies, ["task_1", "task_2"])

    def test_03_format_context_block(self):
        """Test markdown context block generation for worker prompts."""
        spec = TestSpecification(
            summary="Test strategy for string utility.",
            quality_aspects=[
                QualityAspect(
                    name="Input Validation",
                    description="Validate non-empty strings",
                    checklist=["Reject null input", "Trim whitespace"]
                )
            ],
            edge_cases=["Empty string", "Unicode characters"],
            test_cases=[
                TestCaseSpec(
                    id="TC-01",
                    name="test_empty_string_rejection",
                    target_module="utils.py",
                    category="boundary",
                    description="Empty string returns default",
                    given="Empty string ''",
                    when="Function is called",
                    then="Returns empty or default"
                )
            ],
            recommended_test_files=["tests/test_utils.py"]
        )

        block = spec.format_context_block()
        self.assertIn("Testing Strategy Summary", block)
        self.assertIn("Input Validation", block)
        self.assertIn("Reject null input", block)
        self.assertIn("TC-01", block)
        self.assertIn("tests/test_utils.py", block)

    def test_04_design_test_specification_generation(self):
        """Test full synthesis of TestSpecification (LLM with deterministic fallback)."""
        goal = "Create a safe math evaluator that parses arithmetic expressions (+, -, *, /) and rejects divide by zero."
        spec = self.designer.design_test_specification(goal)

        self.assertIsNotNone(spec)
        self.assertIsInstance(spec, TestSpecification)
        self.assertGreaterEqual(len(spec.quality_aspects), 1)
        self.assertGreaterEqual(len(spec.test_cases), 1)

if __name__ == "__main__":
    unittest.main()

