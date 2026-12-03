<div align="center">

<br />

<img src="assets/nikki-avatar.png" alt="NIKKI — Potato Sprout Coder Mascot" width="170" />

# NIKKI

*She reads your folder. She plans the DAG. She writes, tests, and proves it works.*

<p>
  <img src="https://img.shields.io/badge/release-v1.3.1-0d1117?style=flat-square&labelColor=161b22&color=E5A952" alt="Release v1.3.1" />
  <img src="https://img.shields.io/badge/brain-Groq_70B_%7C_Qwen_9B-0d1117?style=flat-square&labelColor=161b22&color=79C0FF" alt="Hybrid Brain" />
  <img src="https://img.shields.io/badge/router-Laya_~29ms_CUDA-0d1117?style=flat-square&labelColor=161b22&color=7CE38B" alt="Laya Router" />
  <img src="https://img.shields.io/badge/guards-6_Gravitas_Invariants-0d1117?style=flat-square&labelColor=161b22&color=8B949E" alt="Gravitas Runtime" />
  <img src="https://img.shields.io/badge/license-MIT-0d1117?style=flat-square&labelColor=161b22&color=30363D" alt="MIT License" />
</p>

<br />

<img src="assets/hero-card.png" alt="NIKKI 1.3 — Autonomous coding that proves its own work" width="100%" />

<br /><br />

**NIKKI 1.3:** global standalone CLI · per-workspace SQLite memory · 6 Gravitas runtime invariants.  
~29 ms neural task routing · 63.4 tok/s local Qwen 9B · 300+ tok/s with Groq Cloud.  
Runs 100% offline on a single GPU, or cloud-accelerated from any directory.

[Quick Start](#quick-start) · [Numbers](#numbers) · [Gravitas Invariants](#before--after) · [Terminal UI](#terminal-ui) · [Architecture](docs/ARCHITECTURE.md)

</div>

---

Most AI coding tools guess, overwrite blindly, and declare victory before running a single test.

**NIKKI does not.**

You open a terminal inside any project folder and run `nikki`. She inspects the directory, proposes a structured `PROJECT BLUEPRINT`, waits for your approval, decomposes the work into a dependency DAG, triages every task in **~29 ms** with Convai Laya on CUDA, writes code under **6 Gravitas runtime invariants**, executes tests, and refuses to report `PASS` unless fresh post-mutation evidence proves it.

---

## Quick Start

Install NIKKI once in editable mode to register the global `nikki` command:

```powershell
git clone https://github.com/JRiishi/NIKKI.git
cd NIKKI
pip install -e . --no-build-isolation --no-deps
```

Then run `nikki` inside **any directory** on your machine:

```bash
# Start interactive discovery & blueprint studio in the current folder
cd path/to/your/project
nikki

# Target a specific folder explicitly
nikki --cwd path/to/your/project "Build a CLI expense tracker with pytest coverage"

# Run one-shot autonomous mode directly
nikki "Create src/math_utils.py with fibonacci(n) and verify with unit tests."

# Inspect local models, Groq readiness, Laya CUDA latency, and VRAM
nikki --health
```

> **Cloud Brain (Optional):** Add `GROQ_API_KEY=gsk_...` to `.env` or `~/.nikki/.env` to switch the primary coding brain to **Groq (`llama-3.3-70b-versatile`)** at 300+ tok/s. Leave it unset to stay **100% offline** on local Ollama (`qwen3.5:9b` + `qwen3.5:2b`) + CUDA Laya.

---

## Numbers

Measured locally on an NVIDIA GeForce RTX 5060 Ti (16 GB VRAM), Intel Core i7-14700K, 32 GB RAM ([`benchmarks/benchmark_results.json`](benchmarks/benchmark_results.json)):

| Component | Role | Measured Performance | Runtime |
|---|---|---|---|
| **Convai Laya** | System-1 non-autoregressive task triage | **29.0 ms** warm (`71.5 ms` run 3) | PyTorch `cuda:0` (FP16) |
| **Qwen 3.5 9B** | Offline primary planner, coder & reviewer | **63.4 tok/s** decode · **993.5 tok/s** prefill | Local Ollama (`Q4_K_M`) |
| **Qwen 3.5 2B** | Fast triage & lightweight transforms | **128.3 tok/s** decode | Local Ollama (`Q4_K_M`) |
| **Groq Llama 3.3 70B** | Cloud primary brain *(when `GROQ_API_KEY` set)* | **300+ tok/s** | Groq Cloud API |

All verification checks are deterministic and backed by automated test suites across standalone workspace execution, pixel mascot UI, Groq adapter fallback, Gravitas invariants, tools, memory, and offline Laya/Ollama connectivity.

---

## Before / after

<div align="center">
  <img src="assets/before-after.png" alt="Without Gravitas vs NIKKI + Gravitas Runtime" width="100%" />
</div>

<br />

NIKKI treats code generation as an untrusted proposal until the runtime proves it:

1. **Ground Before Mutating:** Existing files are read and SHA-256 hashed before any edit is permitted.
2. **Scope Boundary Protection:** Writes outside declared task scope are blocked before touching disk.
3. **Fresh Evidence Only:** Any mutation advances the epoch and invalidates prior test passes—stale passes cannot pass verification.
4. **Anti-Loop Circuit Breaker:** `FailureLedger` blocks byte-identical retries of failed commands, forcing strategy escalation instead of spinning.
5. **Requirement Ledger:** Every acceptance criterion is tracked (`PENDING`, `PASS`, `FAIL`) in a machine-readable contract.
6. **Honest Verdicts:** Every execution ends with an unambiguous `VERDICT: PASS` or `VERDICT: FAIL -- [reason]`.

---

## Terminal UI

<div align="center">
  <img src="assets/tui-card.png" alt="NIKKI Pixel Mascot OpenCode-Style Terminal UI" width="100%" />
</div>

<br />

Rendered in the terminal using **32×26 TrueColor Unicode half-block pixel art** (`▀`, `▄`, `█`) for strict 1-column alignment with zero wide-emoji drift across Windows Terminal, PowerShell, and Unix TTYs:

- **Sitting:** Studio welcome card showing active brain, Laya router, Gravitas guard status, and active working directory.
- **Thinking:** 4 FPS blinking sprite, glowing sprout, and cycling terminal bubble dots while refining blueprints.
- **Working:** Live typing animation paired with an active task bar, tool pill (`read`, `write`, `edit`, `test`, `diff`), timeline, and elapsed timer.
- **Verified:** Completion snapshot summarizing tasks completed, tool count, duration, and Gravitas verdict.

---

## How It Works Under the Hood

| Subsystem | Module | Responsibility |
|---|---|---|
| **Discovery & Gateway** | [`src/gateway/`](src/gateway/) | Multi-turn blueprint negotiation, approval gating, input sanitization |
| **Planner & Test Architect** | [`src/planner/`](src/planner/), [`src/testing/`](src/testing/) | Topological task DAG + edge-case & test specifications prior to coding |
| **System-1 Neural Router** | [`src/router/`](src/router/) | ~29 ms CUDA routing across `deterministic`, `fast_worker`, and `coder_worker` |
| **Gravitas Runtime** | [`src/gravitas/`](src/gravitas/) | Pre-write grounding, scope locks, epoch tracking, and anti-loop circuit breakers |
| **Isolated Memory** | [`src/memory/`](src/memory/) | Per-workspace SQLite stores in `~/.nikki/workspaces/` (zero `.db` clutter in user repos) |
| **Permissioned Tools** | [`src/tools/`](src/tools/) | Tier-gated file I/O, AST linting, `pytest` runner, regex/symbol search, git, and shell |
| **Verification Gate** | [`src/verifier/`](src/verifier/) | Tier-1 deterministic tests + Tier-2 semantic review (works in git and non-git folders) |

---

## Documentation

- [Architecture Overview](docs/ARCHITECTURE.md) — subsystem breakdown, Gravitas invariants, and TUI specs
- [Data & Control Flow](docs/DATA_FLOW.md) — end-to-end execution lifecycle and memory boundaries
- [Changelog](docs/CHANGELOG.md) — release history and engineering fixes
- [Contributing](CONTRIBUTING.md) · [MIT License](LICENSE)
