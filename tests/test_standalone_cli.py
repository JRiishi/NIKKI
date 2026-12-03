import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

from config.settings import get_workspace_snapshot
from src.memory.state_db import StateDatabase, get_workspace_db_path
from src.tools.registry import ToolRegistry
from src.verifier.verification_layer import VerificationLayer


class TestStandaloneWorkspaceExecution(unittest.TestCase):

    def setUp(self):
        self.orig_cwd = os.getcwd()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.ws_path = Path(self.temp_dir.name).resolve()

    def tearDown(self):
        os.chdir(self.orig_cwd)
        self.temp_dir.cleanup()

    def test_01_isolated_workspace_db_path(self):
        """Each workspace gets an isolated DB in ~/.nikki/workspaces without dirtying the project folder."""
        other_dir = self.ws_path / "app_b"
        other_dir.mkdir()
        db_a = get_workspace_db_path(self.ws_path)
        db_b = get_workspace_db_path(other_dir)
        self.assertNotEqual(db_a, db_b)
        self.assertIn(".nikki", db_a.parts)
        self.assertNotEqual(db_a.parent, self.ws_path)

    def test_02_tools_and_tests_run_inside_external_non_git_folder(self):
        """Tools, pytest runner, and verifier work cleanly in an arbitrary non-git external folder."""
        os.chdir(self.ws_path)
        snapshot = get_workspace_snapshot()
        self.assertIn("(empty directory)", snapshot)

        db_file = self.ws_path / ".test_isolated.db"
        db = StateDatabase(db_file)
        tools = ToolRegistry()

        # Write a module and test inside the external folder
        res_src = tools.execute(
            "write_file",
            path="calc.py",
            content="def add(a: int, b: int) -> int:\n    return a + b\n",
        )
        self.assertTrue(res_src.success)
        self.assertTrue((self.ws_path / "calc.py").is_file())

        res_test = tools.execute(
            "write_file",
            path="test_calc.py",
            content="from calc import add\n\ndef test_add():\n    assert add(2, 3) == 5\n",
        )
        self.assertTrue(res_test.success)

        # Run tests directly in external folder (no benchmarks/ or tests/ dir)
        res_run = tools.execute("run_tests", test_target="test_calc.py")
        self.assertTrue(res_run.success, f"pytest failed: {res_run.error}")

        # Verify VerificationLayer handles non-git external folders without spurious git failures
        mock_service = MagicMock()
        mock_service.get_primary_coding_model.return_value = "groq_primary"
        mock_service.generate_text.return_value = {
            "response": '{"passed": true, "score": 0.95, "feedback": "Verified.", "suggested_fix": null}'
        }
        verifier = VerificationLayer(tool_registry=tools, model_service=mock_service)
        report = verifier.verify_execution(
            goal="Create calc.py and test_calc.py",
            task_summary="Created calc.py and test_calc.py",
            test_target="test_calc.py",
        )
        self.assertTrue(report.passed)
        self.assertIn("calc.py", report.files_inspected)
        self.assertIn("test_calc.py", report.files_inspected)


if __name__ == "__main__":
    unittest.main()
