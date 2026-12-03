# NIKKI Changelog & Development Record

All notable changes, fixes, refactorings, and test records for the NIKKI project.

---

## [1.3.1] - 2026-12-03

### Standalone Global CLI & Per-Workspace Isolation
- Added `pyproject.toml` exposing the global `nikki` CLI command (`nikki = "cli:run_cli"`), installable via `pip install -e . --no-build-isolation --no-deps`.
- Added `--cwd` / `-C` and `--version` / `-V` flags in `cli.py` so NIKKI can launch inside any directory or target directory.
- Added workspace-isolated SQLite memory persistence (`get_workspace_db_path()` in `src/memory/state_db.py`) stored under `~/.nikki/workspaces/`, keeping user project directories free of `.db` files and preventing cross-project memory leakage.
- Updated `config/settings.py` `.env` resolution to search workspace `.env`, `~/.nikki/.env`, and NIKKI install `.env` so `GROQ_API_KEY` and model configuration work in any folder.
- Updated `InteractiveSession`, `AgentOrchestrator`, and `SmartPlanner` to inject active working directory snapshots (`get_workspace_snapshot()`) and generate files directly relative to the active folder.
- Hardened `RunTestsTool` (`sys.executable`, conditional `--ignore` flags) and `VerificationLayer` (skip git tools when not in a git repo; inspect non-git workspace files cleanly).
- Hardened `OllamaAdapter` & `ensure_ollama_running()` (`src/adapters/ollama_adapter.py`) to catch HTTP 404 model-not-found errors cleanly, auto-mount `OLLAMA_MODELS` on a dedicated `127.0.0.1:11435` daemon when `11434` belongs to another model store, and fall back to available local models if needed.
- Added `tests/test_standalone_cli.py` covering isolated workspace DBs and external non-git execution/verification.

### Terminal UI Overhaul (OpenCode Aesthetic + TrueColor Pixel Art)
- Replaced emoji/ASCII-mixed mascot frames (which suffered from double-width emoji alignment drift on Windows Terminal) with a `32×26` TrueColor Unicode half-block pixel-art renderer (`compile_pixel_sprite` in `src/mascot/mascot_ui.py`), faithful to Nikki's official pixel art (green sprout, `</>` laptop, `<N>` hoodie, headphones, rosy cheeks, sitting feet, `>_` speech bubble).
- Redesigned `render_banner`, `render_mascot_snapshot`, `LiveMascot`, `print_health_dashboard`, prompts, and Markdown response layout in `cli.py` and `src/mascot/mascot_ui.py` to match the restrained dark slate/amber/mint OpenCode TUI style.
- Updated `tests/test_mascot_ui.py` to verify strict 32-column uniform pixel rendering across all 4 mascot states and animations.

---

## [1.3.0] - 2026-11-19

### Features Implemented
- **Official Mascot Animated Terminal UI & Live HUD (`src/mascot/`):**
  - Designed and implemented full visual mascot engine featuring **Nikki the Potato Sprout Coder** (`🌱` sprout, `[</>]` headphones, `<N>` hoodie, laptop with `</>`, sitting feet, `[ >_ ]` speech bubble).
  - Implemented 4 distinct character states:
    1. `SITTING`: Studio welcome banner (`render_banner()`) displaying Nikki resting with specs and command hints.
    2. `THINKING`: 4 FPS non-blocking animation with pulsating sprout, blinking eyes, and cycling terminal dots (`>_ .` -> `>_ ..` -> `>_ ...` -> `>_ 💡`).
    3. `WORKING`: Animated rapid typing with clacking keys (`*clack*`, `*type*`, `*speed*`), streaming code screens (`0101`, `λ=>`, `def()`), and real-time HUD displaying Active Task, Current Tool (`write_file`, `run_tests`, `git_diff`), Target File Path, Recent Actions Log, Elapsed Timer, Gravitas Status, and Groq 300+ tok/s indicator.
    4. `SUCCESS`: Celebratory victory snapshot (`🌟 🌱 🌟`, `PASS`, `✨ DONE ✨`) persisting in the terminal after verified execution.
  - Connected `LiveMascot` into `cli.py`, `AgentOrchestrator`, and `ToolRegistry` via real-time progress event callbacks.
- **Root-Cause Investigation & Tool Stability Fixes:**
  - Resolved `regex_search` crash by adding missing `import os` in `src/tools/code_search_tools.py`.
  - Hardened `git_diff`, `git_status`, `git_commit` in `src/tools/git_tools.py` with safe `(res.stdout or "").strip()` and `(res.stderr or "").strip()` guards against `NoneType.strip()`.
  - Hardened `RunTestsTool` against `NoneType.strip()` in `src/tools/test_tools.py`.
  - Added workspace subdirectory isolation invariant in `CoderWorker` to prevent polluting root `src/` when target project is in a subdirectory (e.g. `tic_tac_toe/`).
  - Added `SetCellResult` in `tic_tac_toe/src/board.py` that behaves as both boolean and `(success, message)` tuple, and added game draw detection.
  - Implemented full test suites for `tic_tac_toe` (`test_board.py`, `test_player.py`, `test_game.py`) achieving 22/22 passing tests.

### Files Created & Modified
- `src/mascot/mascot_ui.py` — Complete mascot frames, `LiveMascot` thread-safe context manager, banner and snapshot renderers.
- `src/mascot/__init__.py` — Mascot module exports.
- `tests/test_mascot_ui.py` — 5 unit tests for mascot rendering and lifecycle.
- `src/tools/code_search_tools.py` — Added missing `import os`.
- `src/tools/git_tools.py` — Guarded `subprocess.run` stdout/stderr against `None`.
- `src/tools/test_tools.py` — Guarded stdout/stderr against `None`.
- `src/workers/coder_worker.py` — Enforced workspace subdirectory path consistency rule.
- `cli.py` — Integrated interactive thinking mascot, live autonomous coding HUD, and persistent success celebration snapshot.
- `tic_tac_toe/` — Completed all modules (`main.py`, `README.md`, `requirements.txt`, `board.py`, `game.py`, `player.py`, `ui.py`, and 22 tests).
- `docs/ARCHITECTURE.md` — Added Section 8 documenting the Animated Mascot Terminal UI & HUD Engine.

---

## [1.2.0] - 2026-11-14

### Features Implemented
- **Groq Cloud Coding Brain (`GroqAdapter`):** Integrated Groq's high-speed inference engine (`llama-3.3-70b-versatile`) as the primary coding and architecture brain, delivering 300+ tokens/second. Configured with resilient dual-mode fallback: seamlessly defaults to local Ollama (`qwen3.5:9b`) when `GROQ_API_KEY` is unset or when running fully offline.
- **End-to-End Groq Architectural Routing:** Connected Groq directly into `InteractiveSession` discovery and blueprint formulation (`get_primary_coding_model()`), replacing hardcoded local Qwen calls. Groq now powers conversational discovery, task planning, quality specification, code synthesis, and semantic verification with zero VRAM overhead.
- **Advanced Prompt Engineering for Llama 3.3 70B & Qwen 9B:**
  - `InteractiveSession`: Enforced structured `PROJECT BLUEPRINT` schema (directory tree, module responsibilities, quality aspects, test scenarios) and standardized approval gating.
  - `SmartPlanner`: Enforced strict topological staging (Foundation -> UI/Application -> Tests/Verification), explicit file path targets, and verifiable acceptance criteria.
  - `CoderWorker`: Enforced reconnaissance-before-mutation, 100% complete implementations (zero placeholders/TODOs), direct execution import compatibility, and defensive boundary guarding.
  - `VerificationLayer`: Transformed into an adversarial code reviewer checking boundary edge cases, input validation, execution integrity, and Gravitas contract fulfillment.
- **Gravitas Engineering Reliability Runtime (`src/gravitas/`):** Natively incorporated the 6 Gravitas engineering invariants directly into NIKKI's runtime:
  1. *Invariant 1 (Scoped Reconnaissance):* Enforces grounding before mutating—tracks file content hashes (SHA-256) so edits never operate on assumed or ungrounded file state.
  2. *Invariant 2 (Scope Boundary Enforcement):* Strictly confines file write and patch operations to `allowed_write_scope`, guarding against unauthorized file mutations.
  3. *Invariant 3 (Evidence-Backed Verification):* Invalidates stale validator passes whenever target files are mutated, requiring fresh post-mutation proof for task completion.
  4. *Invariant 4 (Adaptive Recovery & Anti-Loop Circuit Breaker):* Blocks byte-identical retries of failed actions via `FailureLedger` and `CircuitBreaker`, forcing root-cause diagnosis or strategy mutation.
  5. *Invariant 5 (Contract Satisfaction):* Tracks acceptance criteria matrices (`PENDING`, `SUPPORTED`, `PASS`, `FAIL`) gated by fresh verified proof.
  6. *Invariant 6 (Honest Verification Reporting):* Standardizes verification outputs into strict, unambiguous `VERDICT: PASS` or `VERDICT: FAIL -- [reason]` results.
- **Repository Cleanliness & `.gitignore` Hardening:** Hardened `.gitignore` to protect personal and local harness artifacts (`.agents/`, `.gravitas/`, `skills-lock.json`, `love-valley*`, `*.zip`, `.env`) while explicitly tracking internal test architecture modules (`!src/testing/test_*.py`).

### Files Created & Modified
- `src/adapters/groq_adapter.py` — High-speed Groq API adapter with standard generation/chat schemas.
- `src/gravitas/contract.py` — `TaskContract`, `AcceptanceCriterion`, `CriterionStatus`, and `PolicyRecord`.
- `src/gravitas/ledger.py` — `ReconnaissanceTracker`, `EvidenceLedger`, and `FailureLedger`.
- `src/gravitas/circuit_breaker.py` — Anti-loop and repeated failure circuit breaker.
- `src/gravitas/runtime.py` — Central `GravitasRuntime` orchestrator for the 6 Invariants.
- `src/gravitas/__init__.py` — Package export interface.
- `tests/test_groq_adapter.py` — 4 unit tests for Groq adapter, client availability, and fallback routing.
- `tests/test_gravitas_runtime.py` — 7 unit tests verifying the 6 Invariants, scope checks, and circuit breakers.
- `config/settings.py` — Added `groq_api_key`, `groq_model`, and `groq_primary` model specification.
- `src/service/model_service.py` — Added Groq adapter registration and automatic fallback dispatch.
- `src/tools/registry.py` — Intercepted `execute` with Gravitas pre-write and post-execution invariant hooks.
- `src/orchestrator/orchestrator.py` — Bound session task contracts, circuit breakers, and Gravitas verdicts into FSM lifecycle.
- `.env.example` — Added documentation for `GROQ_API_KEY` and `GROQ_MODEL`.
- `.gitignore` — Added rules for `.agents/`, `skills-lock.json`, and trial project archives.

---

## [1.0.0] - 2026-11-11

### Features Implemented
- **100% Offline Local Inference:** Configured Ollama with `qwen3.5:9b` (Q4_K_M) and `qwen3.5:2b` (Q8_0) on `D:\AI_Models\Ollama`, and Convai Laya on `D:\AI_Models\Laya\typed-decisions` on `cuda:0`.
- **System 1 Neural Router (Laya Engine):** Replaced all Python keyword heuristics with 100% neural decision embeddings evaluated in ~29ms latency.
- **Interactive Discovery Studio (CLI REPL):** Implemented `InteractiveSession` with multi-turn requirements discussion, architectural consensus, structured `PROJECT BLUEPRINT` proposals, and one-approval execution gate.
- **Autonomous Lifecycle Orchestrator:** Implemented `AgentOrchestrator` managing the FSM DAG lifecycle, task execution, tool dispatch, memory updates, retry escalation, and two-tier verification.
- **Two-Tier Verification Gate:** Implemented deterministic AST linting and unit test execution (Tier 1) alongside cognitive semantic code review via Qwen 9B (Tier 2).
- **Persistent ACID SQLite Memory:** Unified `WorkingMemory`, `ProjectMemory`, `ExecutionHistory`, and `ContextRetriever` backed by `.agent_state.db`.
- **Automatic Headless Daemon Management:** Added `ensure_ollama_running()` to automatically resurrect the background Ollama daemon process if stopped.
- **Cross-Platform Tool Suite:** Enhanced `RunCommandTool` to natively handle Windows directory creation (`mkdir` / `mkdir -p`) via `os.makedirs`, and updated `GitDiffTool` pathspec quoting for Windows.

---

### Files Created, Modified, and Deleted

#### Created
- `config/settings.py` — Application configuration, VRAM limits, and model specifications.
- `src/adapters/base.py` — Base adapter interface.
- `src/adapters/ollama_adapter.py` — Ollama REST client with automatic headless daemon startup.
- `src/adapters/laya_adapter.py` — PyTorch CUDA Laya typed-decisions adapter.
- `src/service/model_service.py` — Central model manager and VRAM monitor.
- `src/memory/state_db.py` — SQLite backing store with composite PKs and upsert support.
- `src/memory/working_memory.py` — Task DAG state machine.
- `src/memory/project_memory.py` — Workspace file tree scanner with SHA-256 staleness tracking.
- `src/memory/execution_history.py` — Tool execution tracing and audit logging.
- `src/memory/retriever.py` — Context window assembler for subtasks.
- `src/gateway/request_gateway.py` — Prompt validation, sanitization, and category inference.
- `src/gateway/interactive_session.py` — Discovery REPL assistant with approval gating.
- `src/planner/smart_planner.py` — Qwen 9B DAG task planner.
- `src/router/laya_engine.py` — Convai Laya neural decision engine.
- `src/workers/base.py` — Worker base class and result schema.
- `src/workers/deterministic_worker.py` — Zero-LLM deterministic worker (Ponytail Principle).
- `src/workers/fast_worker.py` — Lightweight Qwen 2B worker.
- `src/workers/coder_worker.py` — Qwen 9B ReAct coding worker with tool-calling protocol.
- `src/verifier/verification_layer.py` — Two-tier verification gate with targeted diff isolation.
- `src/tools/base.py`, `registry.py`, `file_tools.py`, `terminal_tools.py`, `test_tools.py`, `git_tools.py`, `code_search_tools.py` — Tool suite and permission gate.
- `cli.py` — Interactive discovery REPL and autonomous one-shot CLI.
- `tests/` — 18 unit and integration tests.
- `docs/ARCHITECTURE.md` — Full system architecture documentation.
- `docs/DATA_FLOW.md` — End-to-end data flow and sequence diagrams.
- `docs/MODULE_GUIDE.md` — Comprehensive module and file guide.
- `docs/DECISIONS.md` — Architectural Decision Records (ADRs) and tradeoffs.
- `docs/CHANGELOG.md` — Change log and test verification records.

#### Modified
- `src/orchestrator/orchestrator.py` — Added worker escalation preservation on retries (`task.assigned_to = "coder_worker_9b"`).
- `src/verifier/verification_layer.py` — Replaced recursive workspace file dump with targeted project file discovery (handling untracked directories and filenames in goal).
- `src/gateway/interactive_session.py` — Standardized approval reply to `"✓ Plan approved!..."` and prevented premature blueprint triggering while asking clarifying questions.
- `src/tools/git_tools.py` — Fixed Windows pathspec quoting in `git diff`.
- `src/tools/terminal_tools.py` — Added cross-platform `mkdir` / `mkdir -p` interception.
- `src/workers/coder_worker.py` — Increased `max_iterations` to 8 and enhanced system prompt instructions regarding directory creation.
- `cli.py` — Fixed `AttributeError: 'OrchestrationResult' object has no attribute 'total_tasks'` by summing `tasks_completed + tasks_failed`.
- `.gitignore` — Untracked `.vscode/` and temporary test files.

#### Deleted / Cleaned Up
- Removed stray `tictactoe/` folder created in root during early pipeline iterations.
- Untracked stray `.pyc` and `__pycache__` artifacts from git index.

---

### Dependencies Introduced
- `pydantic>=2.0.0` — Strict data validation and schema serialization.
- `requests>=2.31.0` — HTTP communication with local Ollama daemon.
- `torch>=2.4.0` — CUDA runtime for local Laya decision model.
- `transformers>=4.40.0` — Offline tokenizer and model weights loader.
- `laya>=0.1.0` — Typed-decisions model inference.
- `rich>=13.0.0` — Rich terminal rendering for CLI tables, panels, and syntax highlighting.
- `pytest>=7.4.0` — Local test runner.

---

### Test Suite Execution & Results

```text
Ran 18 tests in 224.302s

OK (18 passed, 0 failed)
```

| Test File | Test Case | Target Tested | Status |
|---|---|---|---|
| `test_config_and_service.py` | `test_01_settings_load` | Configuration loading & defaults | PASSED |
| `test_config_and_service.py` | `test_02_model_service_health` | Model health & Ollama ping | PASSED |
| `test_config_and_service.py` | `test_03_vram_limit_enforcement` | VRAM tracking & limits | PASSED |
| `test_database_and_memory.py` | `test_01_db_schema_and_session` | SQLite schema & session creation | PASSED |
| `test_database_and_memory.py` | `test_02_working_memory_dag` | Task DAG state machine & FSM | PASSED |
| `test_database_and_memory.py` | `test_03_project_memory_and_hashes` | File hashing & staleness | PASSED |
| `test_database_and_memory.py` | `test_04_execution_history_logging` | Tool execution audit logging | PASSED |
| `test_interactive_session.py` | `test_01_greeting_does_not_trigger_execution` | Greeting non-execution | PASSED |
| `test_interactive_session.py` | `test_02_approval_without_discussion_is_rejected` | Empty session approval rejection | PASSED |
| `test_interactive_session.py` | `test_03_discussion_and_approval_flow` | Conversational discovery & approval | PASSED |
| `test_routing_and_planner.py` | `test_01_smart_planner_dag_generation` | Qwen 9B DAG generation | PASSED |
| `test_routing_and_planner.py` | `test_02_laya_router_decision_on_test_task` | Laya routing on test tasks | PASSED |
| `test_routing_and_planner.py` | `test_03_laya_router_decision_head` | Laya criteria selection | PASSED |
| `test_tools_and_permissions.py` | `test_01_file_tools` | Read, write, patch, list tools | PASSED |
| `test_tools_and_permissions.py` | `test_02_permission_gate_tiers` | Safety tiers & permission modes | PASSED |
| `test_workers_and_verification.py`| `test_01_deterministic_worker_execution` | Zero-LLM deterministic execution | PASSED |
| `test_workers_and_verification.py`| `test_02_verification_layer_pipeline` | Two-tier verification pipeline | PASSED |
| `test_end_to_end_agent.py` | `test_01_orchestrator_execution_lifecycle` | End-to-end autonomous lifecycle | PASSED |
