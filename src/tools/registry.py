import time
from typing import Dict, Any, List, Optional, Callable
from src.tools.base import BaseTool, ToolResult, PermissionTier
from src.tools.file_tools import ReadFileTool, WriteFileTool, PatchFileTool, ListDirTool
from src.tools.terminal_tools import RunCommandTool
from src.tools.test_tools import RunTestsTool, RunLintTool
from src.tools.git_tools import GitStatusTool, GitDiffTool, GitCommitTool
from src.tools.code_search_tools import RegexSearchTool, SymbolSearchTool
from src.memory.execution_history import ExecutionHistory
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from src.gravitas.runtime import GravitasRuntime

class AutonomyMode:
    FULL_AUTONOMOUS = "FULL_AUTONOMOUS"   # Can execute SAFE_READ and WORKSPACE_WRITE automatically; gates DANGEROUS_SYSTEM
    SUPERVISED = "SUPERVISED"             # Gates WORKSPACE_WRITE and DANGEROUS_SYSTEM

class PermissionGate:
    """
    Enforces architectural safety rules.
    Verifies tool execution permissions based on tool tier and system autonomy level.
    """

    def __init__(self, mode: str = AutonomyMode.FULL_AUTONOMOUS):
        self.mode = mode
        self.approvals_given: int = 0
        self.approval_callback: Optional[Callable[[str, Dict[str, Any]], bool]] = None

    def check_permission(self, tool: BaseTool, kwargs: Dict[str, Any]) -> bool:
        if tool.permission_tier == PermissionTier.SAFE_READ:
            return True

        if self.mode == AutonomyMode.FULL_AUTONOMOUS:
            if tool.permission_tier == PermissionTier.WORKSPACE_WRITE:
                return True
            # DANGEROUS_SYSTEM (arbitrary terminal execution) requires validation/callback
            if self.approval_callback:
                return self.approval_callback(tool.name, kwargs)
            return True

        if self.mode == AutonomyMode.SUPERVISED:
            if self.approval_callback:
                return self.approval_callback(tool.name, kwargs)
            return False

        return False

class ToolRegistry:
    """
    Central repository of available agent tools.
    Manages schemas, permission checks, execution profiling, and history logging.
    """

    def __init__(
        self,
        execution_history: Optional[ExecutionHistory] = None,
        permission_gate: Optional[PermissionGate] = None,
        gravitas_runtime: Optional['GravitasRuntime'] = None,
        progress_callback: Optional[Callable[[str, str, Dict[str, Any]], None]] = None
    ):
        self.tools: Dict[str, BaseTool] = {}
        self.history = execution_history
        self.gate = permission_gate or PermissionGate()
        self.gravitas = gravitas_runtime
        self.progress_callback = progress_callback
        self._register_default_tools()

    def _register_default_tools(self) -> None:
        defaults = [
            ReadFileTool(),
            WriteFileTool(),
            PatchFileTool(),
            ListDirTool(),
            RunCommandTool(),
            RunTestsTool(),
            RunLintTool(),
            GitStatusTool(),
            GitDiffTool(),
            GitCommitTool(),
            RegexSearchTool(),
            SymbolSearchTool()
        ]
        for t in defaults:
            self.register(t)

    def register(self, tool: BaseTool) -> None:
        self.tools[tool.name] = tool

    def get_tool(self, name: str) -> Optional[BaseTool]:
        return self.tools.get(name)

    def list_tools(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": t.name,
                "description": t.description,
                "permission_tier": t.permission_tier.value,
                "schema": t.get_schema()
            }
            for t in self.tools.values()
        ]

    def get_schemas_prompt(self) -> str:
        """Render JSON schemas for LLM system prompt."""
        lines = ["Available Tools:"]
        for t in self.tools.values():
            lines.append(f"- {t.name}: {t.description}")
            lines.append(f"  Schema: {t.get_schema().get('properties', {})}")
        return "\n".join(lines)

    def execute(self, tool_name: str, task_id: Optional[str] = None, **kwargs) -> ToolResult:
        tool = self.get_tool(tool_name)
        if not tool:
            return ToolResult(success=False, error=f"Tool '{tool_name}' not found.")

        # Normalize argument aliases across model variations (e.g. file_path -> path)
        if "file_path" in kwargs and "path" not in kwargs:
            kwargs["path"] = kwargs.pop("file_path")
        elif "filepath" in kwargs and "path" not in kwargs:
            kwargs["path"] = kwargs.pop("filepath")
        elif "filename" in kwargs and "path" not in kwargs:
            kwargs["path"] = kwargs.pop("filename")

        # Gravitas Runtime Pre-execution Checks (Invariants 1 & 2)
        if self.gravitas:
            try:
                if tool_name in ("write_file", "patch_file"):
                    path = kwargs.get("path")
                    if path:
                        self.gravitas.before_write(path)
            except Exception as e:
                err = f"Gravitas Invariant Enforcement Blocked '{tool_name}': {e}"
                if self.history:
                    self.history.record_tool_call(tool_name, kwargs, None, "ERROR", 0.0, task_id)
                return ToolResult(success=False, error=err)

        # Permission verification
        if not self.gate.check_permission(tool, kwargs):
            err = f"Permission denied for tool '{tool_name}' under tier '{tool.permission_tier.value}'."
            if self.history:
                self.history.record_tool_call(tool_name, kwargs, None, "ERROR", 0.0, task_id)
            return ToolResult(success=False, error=err)

        # Notify live UI progress
        target = kwargs.get("path") or kwargs.get("command") or kwargs.get("test_target") or kwargs.get("file_path") or ""
        if self.progress_callback:
            try:
                self.progress_callback("tool_call", tool_name, {"tool_name": tool_name, "target": str(target)})
            except Exception:
                pass

        t0 = time.perf_counter()
        result = tool.execute(**kwargs)
        elapsed = (time.perf_counter() - t0) * 1000

        if self.progress_callback:
            try:
                self.progress_callback("tool_done", tool_name, {"tool_name": tool_name, "target": str(target), "success": result.success})
            except Exception:
                pass

        # Gravitas Runtime Post-execution Recording (Invariants 1, 3, 4)
        if self.gravitas:
            if result.success:
                if tool_name in ("write_file", "patch_file"):
                    path = kwargs.get("path")
                    if path:
                        self.gravitas.after_write(path)
                elif tool_name == "read_file":
                    path = kwargs.get("path")
                    total_lines = result.output.get("total_lines", 0) if isinstance(result.output, dict) else 0
                    if path:
                        self.gravitas.before_read(path, total_lines)
                elif tool_name in ("run_tests", "run_lint"):
                    self.gravitas.record_validator_result(
                        validator_name=tool_name,
                        output=str(result.output)[:500],
                        passed=result.success
                    )
            else:
                path = kwargs.get("path") or kwargs.get("target") or "system"
                self.gravitas.record_failure(
                    task_id=task_id or "general",
                    action=tool_name,
                    target=str(path),
                    reason=result.error or "Tool failure"
                )

        # Log into execution history
        if self.history:
            status = "SUCCESS" if result.success else "ERROR"
            output_or_error = result.output if result.success else result.error
            self.history.record_tool_call(tool_name, kwargs, output_or_error, status, elapsed, task_id)

        return result

