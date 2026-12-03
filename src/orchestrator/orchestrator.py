import time
from typing import Dict, Any, Optional, List, Callable
from pydantic import BaseModel

from config.settings import get_workspace_snapshot
from src.service.model_service import LocalModelService
from src.memory.state_db import StateDatabase
from src.memory.working_memory import WorkingMemory, TaskNode
from src.memory.project_memory import ProjectMemory
from src.memory.execution_history import ExecutionHistory
from src.memory.retriever import ContextRetriever
from src.tools.registry import ToolRegistry, PermissionGate, AutonomyMode
from src.gateway.request_gateway import RequestGateway, ValidatedRequest
from src.planner.smart_planner import SmartPlanner
from src.router.laya_engine import LayaRouterEngine
from src.workers.deterministic_worker import DeterministicWorker
from src.workers.fast_worker import FastWorker
from src.workers.coder_worker import CoderWorker
from src.verifier.verification_layer import VerificationLayer, VerificationReport
from src.testing.test_designer import TestDesigner, TestSpecification
from src.gravitas import (
    GravitasRuntime,
    TaskContract,
    AcceptanceCriterion,
    ContractMode,
    GravitasVerdict,
    CircuitBreakerError
)

class OrchestrationResult(BaseModel):
    session_id: str
    goal: str
    status: str # COMPLETED, FAILED, REJECTED
    tasks_completed: int
    tasks_failed: int
    total_tool_calls: int
    verification: Optional[VerificationReport] = None
    test_specification: Optional[TestSpecification] = None
    gravitas_verdict: Optional[GravitasVerdict] = None
    final_response: str = ""
    elapsed_seconds: float = 0.0

class AgentOrchestrator:
    """
    Autonomous Software Engineering Agent Orchestrator.
    Owns the full execution lifecycle, task DAG state machine, model dispatch,
    memory synchronization, permission gating, and verification loops.
    """

    def __init__(
        self,
        model_service: Optional[LocalModelService] = None,
        db: Optional[StateDatabase] = None,
        autonomy_mode: str = AutonomyMode.FULL_AUTONOMOUS,
        max_task_retries: int = 2
    ):
        self.service = model_service or LocalModelService()
        self.db = db or StateDatabase()
        self.gateway = RequestGateway()
        self.planner = SmartPlanner(self.service)
        self.test_designer = TestDesigner(self.service)
        self.router = LayaRouterEngine(self.service)
        self.gate = PermissionGate(mode=autonomy_mode)
        self.gravitas = GravitasRuntime()
        self.max_retries = max_task_retries

    def run(
        self,
        user_request: str,
        session_id: Optional[str] = None,
        on_progress: Optional[Callable[[str, str, Dict[str, Any]], None]] = None
    ) -> OrchestrationResult:
        t_start = time.perf_counter()

        # 1. Request Gateway: Validation & Sanitization
        if on_progress:
            on_progress("planning", "Validating & sanitizing developer objective...")
        validated: ValidatedRequest = self.gateway.validate_and_route(user_request, session_id=session_id)
        sid = validated.session_id

        # 2. Shared Memory Initialization
        wm = WorkingMemory(self.db, session_id=sid)
        wm.initialize_session(goal=validated.sanitized_prompt, metadata=validated.metadata)
        pm = ProjectMemory(self.db)
        eh = ExecutionHistory(self.db, session_id=sid)
        retriever = ContextRetriever(working_memory=wm, project_memory=pm, execution_history=eh)

        # 3. Tool Registry Setup with Gravitas Runtime Invariants Enforcement
        tools = ToolRegistry(
            execution_history=eh,
            permission_gate=self.gate,
            gravitas_runtime=self.gravitas,
            progress_callback=on_progress
        )

        # 4. Workers Pool
        workers = {
            "deterministic_worker": DeterministicWorker(tool_registry=tools),
            "fast_worker_2b": FastWorker(tool_registry=tools, model_service=self.service),
            "coder_worker_9b": CoderWorker(tool_registry=tools, model_service=self.service)
        }

        # 5. Smart Planner (Groq / Qwen 3.5 9B)
        if on_progress:
            on_progress("planning", "SmartPlanner decomposing goal into dependency DAG...")
        ws_snapshot = get_workspace_snapshot()
        raw_project_context = pm.get_summary_context()
        project_context = f"{ws_snapshot}\n\n{raw_project_context}"
        task_nodes: List[TaskNode] = self.planner.create_plan(
            goal=validated.sanitized_prompt,
            project_context=project_context,
            category=validated.inferred_category
        )

        # 5b. Test & Quality Specification Layer (TestDesigner) + Gravitas Task Contract
        if on_progress:
            on_progress("designing_tests", "TestDesigner architecting quality aspects & edge cases...")
        test_spec: TestSpecification = self.test_designer.design_test_specification(
            goal=validated.sanitized_prompt,
            task_nodes=task_nodes,
            project_context=project_context
        )
        task_nodes = self.test_designer.enrich_tasks(task_nodes, test_spec)
        wm.test_specification = test_spec.format_context_block()
        wm.set_task_graph(task_nodes)

        # Establish Gravitas Task Contract for the session
        contract_criteria = [
            AcceptanceCriterion(
                id=tc.id,
                description=f"{tc.name}: {tc.description}",
                target_module=tc.target_module,
                validator="run_tests"
            )
            for tc in test_spec.test_cases
        ]
        contract = TaskContract(
            session_id=sid,
            objective=validated.sanitized_prompt,
            mode=ContractMode.IMPLEMENT,
            acceptance_criteria=contract_criteria
        )
        self.gravitas.set_contract(contract)

        # 6. Execution Loop (FSM)
        total_tool_calls = 0
        task_retry_counts: Dict[str, int] = {}

        while True:
            task = wm.get_next_runnable_task()
            if not task:
                break

            wm.update_task_status(task.id, status="IN_PROGRESS")
            if on_progress:
                on_progress("task_start", f"[{task.id}] {task.title}", {"task_id": task.id, "title": task.title})

            # Route task via Laya System 1 Decision Engine
            # If task failed and was escalated on retry, preserve escalation to coder_worker_9b
            if task_retry_counts.get(task.id, 0) > 0 and task.assigned_to == "coder_worker_9b":
                assigned_worker_key = "coder_worker_9b"
            else:
                if on_progress:
                    on_progress("routing", f"Laya evaluating decision head for: {task.title}")
                routing_decision = self.router.route_task(task)
                assigned_worker_key = routing_decision["assigned_to"]
                task.assigned_to = assigned_worker_key

            worker = workers.get(assigned_worker_key, workers["coder_worker_9b"])
            if on_progress:
                on_progress("executing", f"Worker '{assigned_worker_key}' executing: {task.title}")

            # Retrieve bounded task context
            task_context = retriever.get_task_context(task.id)

            # Circuit Breaker Guard (Gravitas Invariant 4)
            try:
                self.gravitas.circuit_breaker.guard_action(task.id, "execute_task", task.title)
            except CircuitBreakerError as cbe:
                wm.update_task_status(task.id, status="FAILED", error=str(cbe))
                break

            # Worker Execution
            exec_result = worker.execute(task, task_context)
            total_tool_calls += exec_result.tool_calls_made

            if exec_result.success:
                wm.update_task_status(
                    task.id,
                    status="COMPLETED",
                    outputs={"result": exec_result.output, "worker": assigned_worker_key}
                )
            else:
                self.gravitas.record_failure(
                    task_id=task.id,
                    action="execute_task",
                    target=task.title,
                    reason=exec_result.error or "Task execution failure"
                )
                retries = task_retry_counts.get(task.id, 0)
                if retries < self.max_retries:
                    task_retry_counts[task.id] = retries + 1
                    # On first retry, escalate to coder_worker_9b regardless of original routing
                    if retries == 0 and assigned_worker_key != "coder_worker_9b":
                        task.assigned_to = "coder_worker_9b"
                    wm.update_task_status(task.id, status="PENDING", error=exec_result.error)
                else:
                    wm.update_task_status(task.id, status="FAILED", error=exec_result.error)
                    break

        # 7. Verification Layer & Gravitas Verdict Evaluation
        if on_progress:
            on_progress("verifying", "Running verification layer & Gravitas evidence analysis...")
        verifier = VerificationLayer(tool_registry=tools, model_service=self.service)
        completed_tasks = [t for t in wm.tasks.values() if t.status == "COMPLETED"]
        failed_tasks = [t for t in wm.tasks.values() if t.status == "FAILED"]

        task_summary = f"{len(completed_tasks)}/{len(wm.tasks)} tasks completed."
        verif_report = verifier.verify_execution(
            goal=validated.sanitized_prompt,
            task_summary=task_summary,
            acceptance_criteria="Working implementation satisfying user prompt and quality specifications.",
            test_target=None,
            test_spec_summary=test_spec.format_context_block()
        )

        # Gravitas Strict Evidence-Backed Verdict (Invariants 5 & 6)
        gravitas_verdict = self.gravitas.evaluate_verdict(
            test_output=verif_report.feedback,
            cognitive_passed=verif_report.passed
        )

        overall_status = "COMPLETED" if (len(failed_tasks) == 0 and verif_report.passed and gravitas_verdict.passed) else "FAILED"
        self.db.update_session_status(sid, overall_status)

        elapsed = time.perf_counter() - t_start

        files_str = ", ".join(f"`{f}`" for f in verif_report.files_inspected) if verif_report.files_inspected else "None"
        aspects_str = ", ".join(a.name for a in test_spec.quality_aspects[:3])
        tc_names = [tc.name for tc in test_spec.test_cases[:3]]
        tc_str = f"{len(test_spec.test_cases)} ({', '.join(tc_names)}...)" if tc_names else f"{len(test_spec.test_cases)}"
        verdict_summary_line = gravitas_verdict.verdict_text.splitlines()[0]

        final_response = (
            f"### Execution Summary for Session [{sid}]\n"
            f"- **Status:** {overall_status}\n"
            f"- **Goal:** {validated.sanitized_prompt}\n"
            f"- **Gravitas Verdict:** {verdict_summary_line}\n"
            f"- **Evidence Ledger:** {gravitas_verdict.evidence_count} proofs verified, {gravitas_verdict.failure_count} failures mitigated\n"
            f"- **Quality Aspects Formulated:** {len(test_spec.quality_aspects)} ({aspects_str})\n"
            f"- **Test Cases Designed:** {tc_str}\n"
            f"- **Tasks Completed:** {len(completed_tasks)}/{len(wm.tasks)}\n"
            f"- **Files Created / Verified:** {files_str}\n"
            f"- **Tool Invocations:** {total_tool_calls}\n"
            f"- **Verification Score:** {verif_report.review_score:.2f} ({'PASSED' if verif_report.passed else 'FAILED'})\n"
            f"- **Feedback:** {verif_report.feedback}\n"
            f"- **Execution Duration:** {elapsed:.2f}s\n"
        )

        return OrchestrationResult(
            session_id=sid,
            goal=validated.sanitized_prompt,
            status=overall_status,
            tasks_completed=len(completed_tasks),
            tasks_failed=len(failed_tasks),
            total_tool_calls=total_tool_calls,
            verification=verif_report,
            test_specification=test_spec,
            gravitas_verdict=gravitas_verdict,
            final_response=final_response,
            elapsed_seconds=round(elapsed, 2)
        )

