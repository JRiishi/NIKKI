import json
import re
from typing import Dict, Any, List, Optional
from src.service.model_service import LocalModelService
from src.memory.working_memory import TaskNode

PLANNER_SYSTEM_PROMPT = """You are the Senior Software Architecture Planner for an Autonomous AI Coding Agent.
Given a developer's objective and codebase context, decompose the goal into a minimal, logical Directed Acyclic Graph (DAG) of 2 to 5 actionable engineering tasks.

ARCHITECTURAL PRINCIPLES:
1. Strict Topological Staging:
   - Phase 1 (Foundation): Data models, utility helpers, core domain logic, state managers (no dependencies).
   - Phase 2 (Application/UI): CLI interface, orchestration, API/UI views (depends on Phase 1).
   - Phase 3 (Verification & Tests): Integration test suite, test runner execution, and verification (depends on Phase 2).
2. Explicit File Targets:
   - Every task description MUST explicitly name the exact target file path(s) to create or edit (e.g. 'Create src/board.py implementing...').
3. Verifiable Acceptance Criteria:
   - Provide concrete, testable criteria for each task (e.g. 'Class Board handles 3x3 grid; rejects occupied positions; zero syntax errors').
4. Acyclic & High Cohesion:
   - Dependencies must strictly refer to prior task IDs. No cyclic dependencies.
5. Standard Execution Paths & Workspace Relativity:
   - Target files must be structured so they can run directly without import errors.
   - Always place files relative to the active Workspace Directory shown in Project Context (e.g. `main.py`, `src/...`, `tests/...`) unless the user explicitly asks to create a named subdirectory.

OUTPUT FORMAT:
Return ONLY a valid JSON object matching this schema with no markdown fences, no conversational prose:
{
  "tasks": [
    {
      "id": "task_1",
      "title": "Implement core domain models",
      "description": "Create 'src/game.py' containing the Game and Board classes.",
      "dependencies": [],
      "acceptance_criteria": "Board state correctly tracks moves and evaluates wins/draws."
    },
    {
      "id": "task_2",
      "title": "Implement user interface and game loop",
      "description": "Create 'src/main.py' handling player inputs and terminal rendering.",
      "dependencies": ["task_1"],
      "acceptance_criteria": "CLI accepts player inputs and loops until game over."
    },
    {
      "id": "task_3",
      "title": "Implement unit and edge case tests",
      "description": "Create 'tests/test_game.py' covering wins, draws, and invalid moves.",
      "dependencies": ["task_2"],
      "acceptance_criteria": "All unit tests pass with pytest."
    }
  ]
}
"""

class SmartPlanner:
    """
    Decomposes user objectives into structured Task DAGs using Qwen 3.5 9B.
    Includes deterministic fallback extraction for reliable execution.
    """

    def __init__(self, model_service: LocalModelService):
        self.service = model_service

    def create_plan(
        self,
        goal: str,
        project_context: str = "",
        category: str = "general"
    ) -> List[TaskNode]:
        prompt = f"""Developer Objective:
{goal}

Category: {category}

Project Context:
{project_context or 'No prior project memory.'}

Decompose this into a minimal task DAG now."""

        model_key = self.service.get_primary_coding_model()
        response = self.service.generate_text(
            model_key=model_key,
            prompt=prompt,
            system=PLANNER_SYSTEM_PROMPT,
            temperature=0.1
        )

        raw_text = response.get("response", "")
        tasks = self._parse_tasks(raw_text, goal)
        return tasks

    def _parse_tasks(self, text: str, goal: str) -> List[TaskNode]:
        """Robustly extract and validate task nodes from LLM output."""
        # 1. Try direct JSON parsing or regex extraction
        json_match = re.search(r"\{[\s\S]*\}", text)
        if json_match:
            try:
                data = json.loads(json_match.group(0))
                raw_tasks = data.get("tasks", [])
                if raw_tasks:
                    nodes = []
                    for t in raw_tasks:
                        nodes.append(TaskNode(
                            id=t.get("id", f"task_{len(nodes)+1}"),
                            title=t.get("title", "Engineering subtask"),
                            description=t.get("description", ""),
                            dependencies=t.get("dependencies", []),
                            inputs={"criteria": t.get("acceptance_criteria", "")}
                        ))
                    return nodes
            except Exception:
                pass

        # 2. Deterministic Fallback DAG
        return [
            TaskNode(
                id="task_1",
                title="Inspect codebase and locate relevant files",
                description=f"Search workspace for files relevant to: {goal}",
                dependencies=[]
            ),
            TaskNode(
                id="task_2",
                title="Execute code modifications or solution",
                description=f"Implement required changes for: {goal}",
                dependencies=["task_1"]
            ),
            TaskNode(
                id="task_3",
                title="Verify and run tests",
                description="Run linting and tests to ensure no regressions.",
                dependencies=["task_2"]
            )
        ]

