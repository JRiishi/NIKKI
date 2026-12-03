# NIKKI Architecture Documentation

## 1. System Overview

NIKKI is an autonomous software engineering agent designed for high-performance offline local inference on Windows 11 hardware (tested on NVIDIA GeForce RTX 5060 Ti 16GB VRAM, Intel Core i7-14700K, 32GB RAM) with optional cloud acceleration via Groq.

### Hybrid Inference Architecture:
- **Cloud Acceleration (Groq API):** When `GROQ_API_KEY` is present in `.env`, Groq powers the primary coding brain (`llama-3.3-70b-versatile`) at 300+ tokens/second for lightning-fast planning, coding synthesis, and semantic verification.
- **Primary Local LLM (9B):** `qwen3.5:9b` via Ollama (`127.0.0.1:11434`), loaded in 4-bit quantization (`Q4_K_M`, ~6.6GB VRAM). Serves as the robust offline primary brain when working completely disconnected or if cloud APIs are disabled.
- **Lightweight LLM (2B):** `qwen3.5:2b` via Ollama (`127.0.0.1:11434`), loaded in 8-bit quantization (`Q8_0`, ~2.7GB VRAM). Used for fast summaries, quick transforms, and light edits.
- **System 1 Neural Router:** `convaiinnovations/laya` (typed-decisions head, ~850MB FP16) loaded directly onto PyTorch CUDA (`cuda:0`). Evaluates criteria embeddings in ~29ms latency to select the optimal execution worker.
- **Deterministic Execution (Zero-LLM):** Following the *Ponytail Principle*, mechanical operations (AST linting, test suite execution, git commands, and file operations) are performed deterministically without wasting model tokens.
- **Gravitas Reliability Runtime:** Runtime enforcement of the 6 Invariants ensuring scoped reconnaissance (ground before mutating), scope boundary protection, fresh evidence-backed verification, and anti-loop circuit breaking.

---

## 2. High-Level Architecture Diagram

```mermaid
flowchart TD
    User([Developer / User]) <--> CLI[cli.py: Interactive REPL / One-Shot CLI]
    
    subgraph Gateway ["1. Discovery & Gateway"]
        CLI --> IS[InteractiveSession: Groq / Qwen Discovery & Architecture Consensus]
        IS -->|User Approves| RG[RequestGateway: Prompt Sanitization & Categorization]
    end

    subgraph Memory ["Persistence & Memory (ACID SQLite)"]
        SDB[(StateDatabase: .agent_state.db)]
        WM[WorkingMemory: Session FSM & Task DAG] <--> SDB
        PM[ProjectMemory: SHA-256 Code Hash & Summary] <--> SDB
        EH[ExecutionHistory: Tool Traces & Audit Logs] <--> SDB
        CR[ContextRetriever: Bounded Context Assembly] --> WM
        CR --> PM
        CR --> EH
    end

    subgraph Planning ["2. Strategic Planning and Test Specification"]
        RG --> AO[AgentOrchestrator: State Machine Lifecycle Owner]
        AO --> SP[SmartPlanner: Groq / Qwen Task Decomposition into DAG]
        SP --> TD[TestDesigner: Quality Aspects, Edge Cases and Test Scenarios]
        TD --> WM
    end

    subgraph Routing ["3. System 1 Neural Dispatch"]
        AO --> LRE[LayaRouterEngine: convaiinnovations/laya on PyTorch CUDA]
        LRE -->|~29ms Neural Choice| WP[Worker Pool]
    end

    subgraph Workers ["4. Worker Pool"]
        WP --> DW[DeterministicWorker: Zero-LLM Lint/Tests/Git]
        WP --> FW[FastWorker: Qwen 2B Edits/Summaries]
        WP --> CW[CoderWorker: Groq / Qwen ReAct Synthesis Loop]
    end

    subgraph Security ["5. Tool Execution & Safety"]
        DW & FW & CW --> PG[PermissionGate: Safety Tier Enforcement]
        PG --> TR[ToolRegistry: Local Workspace Tools]
        TR --> TRACES[Execution History Logging] --> SDB
    end

    subgraph Verification ["6. Two-Tier Verification Gate"]
        AO --> VL[VerificationLayer]
        VL -->|Tier 1: AST Lint & Pytest| TR
        VL -->|Tier 2: Groq / Qwen Semantic Review| Q9B[Groq Llama 3.3 70B / Qwen 9B Reviewer]
        VL -->|Verdict: Pass / Fail| AO
    end

    AO -->|Final Result & Execution Summary| CLI
```

---

## 3. Major Modules and Responsibilities

| Module | Files | Primary Responsibility |
|---|---|---|
| **Configuration** | `config/settings.py` | Pydantic v2 application configuration, VRAM limits, model paths (`D:\AI_Models\`), timeout constants, and directory resolutions. |
| **Model Adapters** | `src/adapters/` | Hardware-aware wrappers around local runtimes: `OllamaAdapter` (HTTP REST client with automatic headless daemon resurrection) and `LayaAdapter` (PyTorch CUDA FP16 embedding/decision engine). |
| **Model Service** | `src/service/model_service.py` | Central local model manager, VRAM safety monitor, unified `generate_text()`, `chat()`, and `laya_decide()` dispatcher. |
| **Interactive Gateway** | `src/gateway/` | `InteractiveSession`: Conversational discovery assistant (Groq Llama 3.3 70B / Qwen 9B) asking clarifying questions, drafting blueprints, and enforcing explicit user approval gating.<br>`RequestGateway`: Input validation, prompt sanitization, security checks, and task category inference. |
| **Memory & Storage** | `src/memory/` | `StateDatabase`: SQLite backend with composite primary keys and ACID guarantees.<br>`WorkingMemory`: Task DAG state machine (`PENDING`, `IN_PROGRESS`, `COMPLETED`, `FAILED`).<br>`ProjectMemory`: File structure caching with SHA-256 staleness checking.<br>`ExecutionHistory`: Comprehensive tool audit log.<br>`ContextRetriever`: Assembles bounded context windows per subtask. |
| **Planner** | `src/planner/smart_planner.py` | Prompts primary coding brain (Groq / Qwen 9B) with current workspace context to generate a structured dependency DAG (`List[TaskNode]`) formatted in strict JSON. |
| **Neural Router** | `src/router/laya_engine.py` | Evaluates task titles and criteria against worker semantic profiles using Convai Laya typed decisions (~29ms). Zero Python keyword bypasses. |
| **Workers** | `src/workers/` | `DeterministicWorker`: Ponytail principle implementation for test runs, AST linting, and git inspection.<br>`FastWorker`: Qwen 2B (~128 tok/s) for minor transforms.<br>`CoderWorker`: Groq Llama 3.3 70B / Qwen 9B multi-turn ReAct loop (up to 8 iterations) with tool-calling JSON protocol. |
| **Tools & Permissions** | `src/tools/` | `ToolRegistry`: Manages `read_file`, `write_file`, `patch_file`, `list_dir`, `run_command`, `run_tests`, `run_lint`, `git_status`, `git_diff`, `regex_search`, `symbol_search`.<br>`PermissionGate`: Tiers actions (`SAFE_READ`, `WORKSPACE_WRITE`, `DANGEROUS_SYSTEM`) with approval modes. |
| **Verification Gate** | `src/verifier/verification_layer.py` | Two-tier gate: (1) Deterministic AST & unit test execution, and (2) Cognitive code review with Groq Llama 3.3 70B / Qwen 9B analyzing targeted diffs and created project files. |
| **Orchestrator** | `src/orchestrator/orchestrator.py` | State machine driver owning the full lifecycle, managing retry escalation to `coder_worker_9b`, logging traces, and computing final execution summaries. |
| **CLI Studio** | `cli.py` | Rich terminal interface supporting interactive architectural chat, one-shot autonomous execution, and `--health` infrastructure inspection. |

---

## 4. Module Dependencies

```mermaid
graph LR
    cli[cli.py] --> src_gateway[src/gateway]
    cli --> src_orchestrator[src/orchestrator]
    cli --> src_service[src/service]

    src_orchestrator --> src_gateway
    src_orchestrator --> src_planner[src/planner]
    src_orchestrator --> src_router[src/router]
    src_orchestrator --> src_workers[src/workers]
    src_orchestrator --> src_verifier[src/verifier]
    src_orchestrator --> src_memory[src/memory]
    src_orchestrator --> src_tools[src/tools]

    src_workers --> src_tools
    src_workers --> src_service
    src_workers --> src_memory

    src_planner --> src_service
    src_router --> src_service
    src_verifier --> src_tools
    src_verifier --> src_service

    src_service --> src_adapters[src/adapters]
    src_adapters --> config[config/settings.py]
```

---

## 6. Gravitas Reliability Runtime

NIKKI embeds the Gravitas reliability protocol into its core execution loop to prevent model hallucinations, circular retry loops, ungrounded writes, and false claims of success:

### The 6 Invariants Enforced at Runtime:
1. **Invariant 1: Ground Before Mutating (Scoped Reconnaissance)**
   - Before any file is modified via `write_file` or `patch_file`, NIKKI verifies that the file has been read in the current session and that its current on-disk SHA-256 hash matches the recorded read.
   - Prevents blind overwrites and acting on assumed or obsolete file state.
2. **Invariant 2: Stay in Declared Scope (Scope Boundary Enforcement)**
   - When a `TaskContract` defines `allowed_write_scope`, any file write or patch outside that whitelist is blocked before reaching the filesystem.
3. **Invariant 3: Completion Needs Evidence (Evidence-Backed Verification)**
   - Any validator pass recorded prior to a file mutation is automatically invalidated and marked `STALE`.
   - Task completion requires fresh post-mutation proof from an actual validator (test runner, linter, or compiler).
4. **Invariant 4: Never Exact-Retry a Failure (Anti-Loop Circuit Breaker)**
   - All failures are fingerprinted `(task_id, action, target, error)` and logged in `FailureLedger`.
   - The `CircuitBreaker` blocks identical retries, forcing root-cause diagnosis or strategy mutation. Repeated failures trip the circuit breaker and escalate to human review or replanning.
5. **Invariant 5: Satisfy the Contract (Requirement Tracking Ledger)**
   - Acceptance criteria are tracked in a machine-readable matrix (`PENDING`, `SUPPORTED`, `PASS`, `FAIL`).
6. **Invariant 6: Honest Verification Reporting (Say What You Can't Verify)**
   - Every verification output concludes with an unambiguous verdict:
     `VERDICT: PASS` or `VERDICT: FAIL -- [specific reason and failing output]`.

---

## 7. Entry Points and Execution Flow

### 1. Interactive Discovery Studio (Default)
```bash
python cli.py
```
- Launches `InteractiveSession` REPL powered by Rich formatting.
- User chats freely with NIKKI (Qwen 9B) to refine requirements and design.
- NIKKI asks clarifying questions and proposes a formal `PROJECT BLUEPRINT`.
- When user approves (`approve` / `start`), `cli.py` invokes `orchestrator.run(approved_goal)`.
- Live pipeline runs, updates SQLite state, and injects execution summary back into chat memory.

### 2. Autonomous One-Shot Mode
```bash
python cli.py "Create a python module src/string_utils.py with a function slugify"
```
- Bypasses discovery chat and runs `orchestrator.run(goal)` directly under `FULL_AUTONOMOUS` mode.
- Prints rich status tables, tool execution statistics, and verification verdict.

### 3. Infrastructure Health Check
```bash
python cli.py --health
```
- Pings Ollama daemon on `127.0.0.1:11434` (auto-starts daemon if stopped).
- Verifies `qwen3.5:9b` and `qwen3.5:2b` model availability.
- Measures Laya FP16 decision latency on `cuda:0`.
- Measures total VRAM consumption via PyTorch CUDA.

---

## 8. Animated Mascot Terminal UI & OpenCode-Inspired HUD

NIKKI features a minimal, high-contrast Terminal UI modeled after modern developer TUIs (OpenCode aesthetic) using TrueColor Unicode half-block pixel art (`▀`, `▄`, `█`) via `rich`—guaranteeing strict 1-column monospace alignment with zero wide-emoji drift across Windows Terminal, PowerShell, and Unix TTYs.

### TrueColor Pixel Mascot (`32×26` Resolution)
- **Sprout:** Two-leaf lime-green pixel sprout on top of Nikki's head, pulsing and shimmering during cognitive cycles.
- **Headphones:** Dark over-ear headphones with metallic rims and crisp white pixel accents.
- **Potato Face & Expressions:** Golden-tan shaded potato silhouette with rosy pink cheeks, happy arcs, blinking frames, focused coding eyes, and joyful success glints.
- **Attire & Laptop:** Dark charcoal hoodie with pixel `N` sleeve emblem and angled slate laptop displaying pixel `</>` that glows mint/cyan/amber during execution.
- **Terminal Speech Bubble:** Floating dark pixel speech bubble displaying `>_` in rest state, pulsing mint dots while thinking, and a mint checkmark `✓` upon verification.

### Interactive States & Lifecycle
| Mascot State | Invocation Point | Visual Behavior & Terminal Display |
|---|---|---|
| `SITTING` | REPL Welcome Card | Resting pixel pose alongside minimalist `nikki v1.3` studio card (`brain`, `router`, `guard`, `cwd`, command hints). |
| `THINKING` | Message Processing | 4 FPS non-blocking animation: blinking eyes, glowing sprout tips, cycling bubble pulse, and braille spinner (`⠋ Thinking`). |
| `WORKING` | Autonomous Execution | Animated typing paws and glowing laptop `</>` coupled with a clean activity timeline (`✓`/`●`/`✗`), tool badge pill, target path, elapsed timer, and footer telemetry. |
| `SUCCESS` | Verification Passing | Joyful pixel pose with mint `✓` bubble alongside clean completion metrics and formatted Markdown execution report. |

