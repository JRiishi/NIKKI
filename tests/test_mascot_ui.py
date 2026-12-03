import unittest
from rich.console import Console
from rich.panel import Panel
from rich.text import Text

from src.mascot.mascot_ui import (
    LiveMascot,
    render_banner,
    render_mascot_snapshot,
    compile_pixel_sprite,
    MascotState,
    SITTING_GRID,
    SITTING_FRAME,
    THINKING_GRIDS,
    THINKING_FRAMES,
    WORKING_GRIDS,
    WORKING_FRAMES,
    SUCCESS_GRID,
    SUCCESS_FRAME,
)


class TestMascotUI(unittest.TestCase):

    def setUp(self):
        self.console = Console(quiet=True)

    def test_01_pixel_grids_uniform_and_compiled(self):
        """Verify all pixel grids have exact 32x26 geometry and compile to Rich Text."""
        all_grids = [SITTING_GRID] + THINKING_GRIDS + WORKING_GRIDS + [SUCCESS_GRID]
        for grid in all_grids:
            self.assertEqual(len(grid), 26)
            for row in grid:
                self.assertEqual(len(row), 32)

        self.assertIsInstance(SITTING_FRAME, Text)
        self.assertGreaterEqual(len(THINKING_FRAMES), 3)
        self.assertGreaterEqual(len(WORKING_FRAMES), 3)
        self.assertIsInstance(SUCCESS_FRAME, Text)

        # Ensure every rendered line has consistent 32-cell width (zero wide-emoji drift)
        for frame in [SITTING_FRAME] + THINKING_FRAMES + WORKING_FRAMES + [SUCCESS_FRAME]:
            lines = frame.plain.split("\n")
            self.assertEqual(len(lines), 13)
            for line in lines:
                self.assertEqual(len(line), 32)

    def test_02_compile_pixel_sprite_rejects_ragged_grid(self):
        with self.assertRaises(ValueError):
            compile_pixel_sprite(["....", ".."])

    def test_03_render_banner(self):
        """Verify render_banner produces a clean OpenCode-style Panel."""
        panel = render_banner()
        self.assertIsInstance(panel, Panel)
        buf = Console(width=110, record=True)
        buf.print(panel)
        out = buf.export_text()
        self.assertIn("nikki", out)
        self.assertIn("brain", out)
        self.assertIn("router", out)
        self.assertIn("guard", out)
        self.assertIn("gravitas", out)

    def test_04_render_snapshots(self):
        """Verify render_mascot_snapshot for each MascotState."""
        for state in [MascotState.SITTING, MascotState.THINKING, MascotState.WORKING, MascotState.SUCCESS]:
            panel = render_mascot_snapshot(
                state,
                title="Test State",
                subtitle="Subtext",
                metrics=[("tasks", "4 / 4")],
            )
            self.assertIsInstance(panel, Panel)

    def test_05_live_mascot_lifecycle_and_progress(self):
        """Test LiveMascot context manager, event handlers, and OpenCode HUD composition."""
        live_mascot = LiveMascot(
            console=self.console,
            mode=MascotState.WORKING,
            title="Unit Test Runner",
            goal="Test Goal",
        )

        with live_mascot:
            live_mascot.on_progress("planning", "Decomposing task...")
            self.assertEqual(live_mascot.active_task, "Decomposing task...")

            live_mascot.on_progress("task_start", "Implement logic")
            self.assertEqual(live_mascot.active_task, "Implement logic")

            live_mascot.on_progress("tool_call", "write_file", {"tool_name": "write_file", "target": "src/test.py"})
            self.assertEqual(live_mascot.current_tool, "write_file")
            self.assertEqual(live_mascot.target_file, "src/test.py")
            self.assertEqual(live_mascot.tool_call_count, 1)

            live_mascot.on_progress("tool_done", "write_file", {"tool_name": "write_file", "target": "src/test.py", "success": True})

            panel = live_mascot._render_panel(frame_idx=0)
            self.assertIsInstance(panel, Panel)
            panel_next = live_mascot._render_panel(frame_idx=1)
            self.assertIsInstance(panel_next, Panel)

    def test_06_thinking_mascot_lifecycle(self):
        """Test LiveMascot in thinking mode."""
        live_mascot = LiveMascot(
            console=self.console,
            mode=MascotState.THINKING,
            title="Thinking...",
        )
        with live_mascot:
            panel = live_mascot._render_panel(frame_idx=2)
            self.assertIsInstance(panel, Panel)


if __name__ == "__main__":
    unittest.main()
