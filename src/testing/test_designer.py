import json
import re
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

from src.service.model_service import LocalModelService
from src.memory.working_memory import TaskNode

TEST_DESIGNER_SYSTEM_PROMPT = """You are the Principal QA & Test Architect for an Autonomous AI Software Engineer.
Your mission is to design a comprehensive Quality & Test Specification for a software project BEFORE implementation begins.

You must analyze the user objective and planned architecture, identifying:
1. Quality Aspects: Overarching engineering disciplines that the code must embody while being written (e.g. Input Validation, Boundary Safety, State Consistency, Error Handling & Recovery).
2. Critical Edge Cases & Boundary Conditions: Hidden failure modes, off-by-one errors, empty inputs, type mismatches, out-of-bounds access, invalid states, corrupted inputs.
3. Concrete Test Cases: Specific unit and functional test scenarios with exact Given-When-Then criteria that must be satisfied.
4. Target Test Files: Recommended test files to create (e.g. tests/test_board.py, tests/test_game.py).

RULES FOR TEST SPECIFICATIONS:
1. Strict Specification Fidelity: Test scenarios must precisely reflect the user's objective and constraints. Do not invent arbitrary transformations or assertions that contradict the prompt (e.g., if asked to remove non-alphanumeric characters, non-alphanumerics must be stripped, not converted into separators).
2. Exception Assertions: When testing exceptions, verify the exception class (e.g., pytest.raises(TypeError)) without locking down exact message strings unless an exact message was explicitly specified.
3. Realistic Given-When-Then: Keep inputs and expected outputs clear, verifiable, and logically sound.

Respond with ONLY a valid JSON object matching this schema:
{
  "summary": "High-level testing strategy and quality focus.",
  "quality_aspects": [
    {
      "name": "Input Validation & Defensive Boundaries",
      "description": "Ensure all inputs and function parameters are validated before state mutations.",
      "checklist": [
        "Validate move indices are within acceptable bounds",
        "Handle non-integer strings and empty inputs gracefully without unhandled exceptions",
        "Prevent invalid state mutations (e.g., move on occupied cell)"
      ]
    },
    {
      "name": "State Consistency & Win/Draw Detection",
      "description": "Ensure state invariants are maintained through all transitions.",
      "checklist": [
        "Detect horizontal, vertical, and diagonal winning lines accurately",
        "Recognize full-board draw states without false positives",
        "Ensure board state immutability during evaluation/simulation"
      ]
    }
  ],
  "edge_cases": [
    "Move on already occupied position must be rejected without altering state",
    "Non-numeric user input in CLI prompts must trigger retry rather than crash",
    "Empty or missing save files must be created or handled with defaults"
  ],
  "test_cases": [
    {
      "id": "TC-01",
      "name": "test_occupied_cell_move_rejected",
      "target_module": "board.py",
      "category": "edge_case",
      "description": "Playing in an occupied cell must return False and not modify board.",
      "given": "Board with cell 0 containing 'X'",
      "when": "Attempting to make move at cell 0",
      "then": "Returns False and cell 0 remains 'X'"
    },
    {
      "id": "TC-02",
      "name": "test_boundary_out_of_bounds_move",
      "target_module": "board.py",
      "category": "boundary",
      "description": "Moves outside board boundaries must be rejected.",
      "given": "Standard empty board",
      "when": "Attempting move at negative index or > max index",
      "then": "Returns False or raises ValueError"
    }
  ],
  "recommended_test_files": [
    "tests/test_board.py",
    "tests/test_game.py"
  ]
}
Do not include any conversational text outside the JSON object.
"""

class QualityAspect(BaseModel):
    name: str
    description: str = ""
    checklist: List[str] = Field(default_factory=list)

class TestCaseSpec(BaseModel):
    __test__ = False
    id: str = "TC-01"
    name: str
    target_module: str = "main.py"
    category: str = "functional"  # functional, boundary, edge_case, error_handling
    description: str = ""
    given: str = ""
    when: str = ""
    then: str = ""

class TestSpecification(BaseModel):
    __test__ = False
    summary: str = "Comprehensive quality and verification plan."
    quality_aspects: List[QualityAspect] = Field(default_factory=list)
    edge_cases: List[str] = Field(default_factory=list)
    test_cases: List[TestCaseSpec] = Field(default_factory=list)
    recommended_test_files: List[str] = Field(default_factory=list)

    def format_context_block(self) -> str:
        """Format test specification as a high-density Markdown prompt block."""
        lines = [
            f"**Testing Strategy Summary:** {self.summary}\n",
            "### 1. Quality Aspects to Cover During Implementation:"
        ]
        for qa in self.quality_aspects:
            lines.append(f"- **{qa.name}**: {qa.description}")
            for item in qa.checklist:
                lines.append(f"  * {item}")

        if self.edge_cases:
            lines.append("\n### 2. Critical Edge Cases to Guard Against:")
            for idx, ec in enumerate(self.edge_cases, 1):
                lines.append(f"{idx}. {ec}")

        if self.test_cases:
            lines.append("\n### 3. Concrete Test Scenarios to Satisfy:")
            for tc in self.test_cases[:8]:  # Keep bounded to prevent context bloat
                lines.append(
                    f"- `[{tc.id}][{tc.category.upper()}]` **{tc.name}** (`{tc.target_module}`): {tc.description}\n"
                    f"  * Given: {tc.given}\n"
                    f"  * When: {tc.when}\n"
                    f"  * Then: {tc.then}"
                )

        if self.recommended_test_files:
            lines.append(f"\n### 4. Target Test Files: {', '.join(f'`{f}`' for f in self.recommended_test_files)}")

        return "\n".join(lines)


class TestDesigner:
    __test__ = False
    """
    Test & Quality Specification Layer.
    Analyzes project goals, discovers failure modes, boundary conditions,
    and formulates structured test specifications before code generation begins.
    In accordance with the Ponytail Principle, includes a deterministic fallback generator.
    """

    def __init__(self, model_service: LocalModelService):
        self.service = model_service

    def design_test_specification(
        self,
        goal: str,
        task_nodes: Optional[List[TaskNode]] = None,
        project_context: str = ""
    ) -> TestSpecification:
        """
        Synthesize a structured TestSpecification using Qwen 9B with deterministic fallback.
        """
        tasks_summary = ""
        if task_nodes:
            tasks_summary = "\n".join(
                f"- Task [{t.id}]: {t.title} -> {t.description}"
                for t in task_nodes
            )

        prompt = f"""DEVELOPER OBJECTIVE:
{goal}

PLANNED ARCHITECTURE TASKS:
{tasks_summary or 'Standard modular implementation.'}

PROJECT CONTEXT:
{project_context or 'No prior project conventions.'}

Design the complete Quality Aspects, Edge Cases, and Concrete Test Cases for this application now."""

        try:
            model_key = self.service.get_primary_coding_model()
            resp = self.service.generate_text(
                model_key=model_key,
                prompt=prompt,
                system=TEST_DESIGNER_SYSTEM_PROMPT,
                temperature=0.1
            )
            raw_text = resp.get("response", "").strip()
            spec = self._parse_json_spec(raw_text, goal, task_nodes)
            return spec
        except Exception:
            return self._deterministic_fallback(goal, task_nodes)

    def enrich_tasks(self, tasks: List[TaskNode], spec: TestSpecification) -> List[TaskNode]:
        """
        Enrich each task node in the DAG with relevant quality aspects,
        test cases, and edge-case acceptance criteria.
        Ensures at least one explicit test-execution task exists in the DAG.
        """
        spec_context = spec.format_context_block()

        # 1. Inject test specification into task inputs and criteria
        for task in tasks:
            task.inputs["test_spec"] = spec_context
            existing_crit = task.inputs.get("criteria", "")
            aspect_names = [a.name for a in spec.quality_aspects]
            if aspect_names:
                aspects_note = f" Must defensively satisfy quality aspects: {', '.join(aspect_names)}."
                task.inputs["criteria"] = (existing_crit + aspects_note).strip()

        # 2. Check if a dedicated unit test task exists
        has_test_task = any(
            "test" in t.title.lower() or "test" in t.description.lower()
            for t in tasks
        )

        if not has_test_task and tasks:
            # Append an explicit test implementation & execution task
            test_files_str = ", ".join(spec.recommended_test_files) if spec.recommended_test_files else "tests/test_app.py"
            last_task_ids = [t.id for t in tasks]
            test_task = TaskNode(
                id=f"task_{len(tasks) + 1}",
                title="Implement and Verify Unit Test Suite",
                description=(
                    f"Create unit tests in {test_files_str} covering the designed functional scenarios, "
                    f"boundary conditions, and edge cases. Run tests to verify 100% pass rate."
                ),
                dependencies=last_task_ids,
                assigned_to="coder_worker_9b",
                inputs={
                    "criteria": "All unit tests written, executed via test runner, and passing with 0 errors.",
                    "test_spec": spec_context
                }
            )
            tasks.append(test_task)

        return tasks

    def _parse_json_spec(
        self,
        text: str,
        goal: str,
        task_nodes: Optional[List[TaskNode]] = None
    ) -> TestSpecification:
        """Parse JSON response from Qwen 9B into a validated TestSpecification."""
        candidate = None
        match = re.search(r"```json\s*(\{[\s\S]*?\})\s*```", text)
        if match:
            candidate = match.group(1)
        else:
            m = re.search(r"(\{[\s\S]*\})", text)
            if m:
                candidate = m.group(1)

        if candidate:
            try:
                data = json.loads(candidate, strict=False)
                
                # Parse Quality Aspects
                raw_aspects = data.get("quality_aspects", [])
                aspects = [
                    QualityAspect(
                        name=qa.get("name", "Quality Aspect"),
                        description=qa.get("description", ""),
                        checklist=qa.get("checklist", [])
                    )
                    for qa in raw_aspects if isinstance(qa, dict)
                ]

                # Parse Test Cases
                raw_cases = data.get("test_cases", [])
                cases = [
                    TestCaseSpec(
                        id=tc.get("id", f"TC-{idx+1:02d}"),
                        name=tc.get("name", f"test_case_{idx+1}"),
                        target_module=tc.get("target_module", "main.py"),
                        category=tc.get("category", "functional"),
                        description=tc.get("description", ""),
                        given=tc.get("given", ""),
                        when=tc.get("when", ""),
                        then=tc.get("then", "")
                    )
                    for idx, tc in enumerate(raw_cases) if isinstance(tc, dict)
                ]

                edge_cases = data.get("edge_cases", [])
                rec_files = data.get("recommended_test_files", [])

                if aspects or cases:
                    return TestSpecification(
                        summary=data.get("summary", "Systematic quality and test specification."),
                        quality_aspects=aspects,
                        edge_cases=edge_cases,
                        test_cases=cases,
                        recommended_test_files=rec_files
                    )
            except Exception:
                pass

        return self._deterministic_fallback(goal, task_nodes)

    def _deterministic_fallback(
        self,
        goal: str,
        task_nodes: Optional[List[TaskNode]] = None
    ) -> TestSpecification:
        """Deterministic zero-LLM test specification generator adhering to Ponytail Principle."""
        goal_lower = goal.lower()

        # 1. Quality Aspects
        aspects = [
            QualityAspect(
                name="Input Validation & Boundary Checking",
                description="Guard all public entrypoints against out-of-bounds, invalid types, or malformed inputs.",
                checklist=[
                    "Validate user/function inputs against boundary conditions before state mutation",
                    "Handle non-string / non-integer inputs without unhandled exceptions",
                    "Return clear boolean or exception feedback on invalid actions"
                ]
            ),
            QualityAspect(
                name="State Consistency & Invariants",
                description="Maintain consistent internal state across all operations.",
                checklist=[
                    "Ensure state transitions are deterministic and preserve invariants",
                    "Ensure terminal conditions (win, draw, completion, exit) are accurately recognized",
                    "Prevent state pollution between successive game rounds or requests"
                ]
            ),
            QualityAspect(
                name="Error Recovery & Fault Tolerance",
                description="Ensure application gracefully recovers from unexpected inputs or file missing states.",
                checklist=[
                    "Handle missing files or corrupted config with sensible defaults",
                    "Catch KeyboardInterrupt and EOF gracefully in CLI loops",
                    "Provide helpful error messages to guide user recovery"
                ]
            )
        ]

        # 2. Edge Cases tailored by domain keywords
        edge_cases = [
            "Empty or null inputs passed to primary functions",
            "Boundary input values at minimum and maximum limits",
            "Attempts to repeat or overwrite existing state"
        ]

        if "game" in goal_lower or "tic" in goal_lower:
            edge_cases.extend([
                "Attempting to make a move on an already occupied cell",
                "Full board without 3-in-a-row evaluates to draw, not win",
                "AI Minimax algorithm chooses immediate winning move over delaying",
                "AI Minimax algorithm blocks opponent's immediate winning move"
            ])
        elif "cli" in goal_lower or "terminal" in goal_lower:
            edge_cases.extend([
                "Non-numeric string entered where integer index is expected",
                "Empty string or whitespace-only input entered at prompts",
                "Ctrl+C / EOF signal terminates cleanly without stack traces"
            ])

        # 3. Test Cases
        test_cases = [
            TestCaseSpec(
                id="TC-01",
                name="test_valid_initial_state",
                target_module="core.py",
                category="functional",
                description="Initial state is properly formatted and empty.",
                given="A freshly initialized instance",
                when="State is inspected",
                then="State matches expected default schema"
            ),
            TestCaseSpec(
                id="TC-02",
                name="test_invalid_input_rejection",
                target_module="core.py",
                category="boundary",
                description="Out-of-bounds inputs are safely rejected.",
                given="An initialized application state",
                when="An invalid or out-of-bounds input is submitted",
                then="Operation returns False or error indicator without altering state"
            ),
            TestCaseSpec(
                id="TC-03",
                name="test_state_mutation_and_invariants",
                target_module="core.py",
                category="functional",
                description="Valid actions properly update state and maintain invariants.",
                given="Valid state",
                when="A valid action is executed",
                then="State updates correctly and triggers appropriate notifications"
            )
        ]

        if "game" in goal_lower or "tic" in goal_lower:
            test_cases.append(
                TestCaseSpec(
                    id="TC-04",
                    name="test_occupied_cell_move_rejected",
                    target_module="board.py",
                    category="edge_case",
                    description="Move on occupied cell returns False.",
                    given="Board with position already taken",
                    when="Player attempts to place mark at same position",
                    then="Move rejected and board remains unchanged"
                )
            )
            test_cases.append(
                TestCaseSpec(
                    id="TC-05",
                    name="test_win_and_draw_detection",
                    target_module="game.py",
                    category="functional",
                    description="Winning patterns and full board draws are detected.",
                    given="Board with winning line",
                    when="check_winner is evaluated",
                    then="Winner symbol returned"
                )
            )

        # 4. Recommended Test Files
        rec_files = ["tests/test_core.py"]
        if "game" in goal_lower or "tic" in goal_lower:
            rec_files = ["tests/test_board.py", "tests/test_game.py", "tests/test_ai.py"]

        return TestSpecification(
            summary=f"Automated quality specification covering boundaries, state transitions, and error handling for: {goal[:80]}",
            quality_aspects=aspects,
            edge_cases=edge_cases,
            test_cases=test_cases,
            recommended_test_files=rec_files
        )

