# Contributing to NIKKI

Contributions that improve reliability, local inference efficiency, test coverage, or terminal UX are welcome.

## Development Setup

1. Clone the repository and install in editable mode:
   ```bash
   pip install -e . --no-build-isolation --no-deps
   ```
2. Copy `.env.example` to `.env` and configure your local model paths or optional `GROQ_API_KEY`.
3. Run the fast unit & runtime test suites:
   ```bash
   python -m pytest tests/test_standalone_cli.py tests/test_mascot_ui.py tests/test_groq_adapter.py tests/test_gravitas_runtime.py tests/test_tools.py tests/test_memory.py -v
   ```

## Engineering Guidelines

- **Keep offline mode intact:** Any new feature must continue working when `OFFLINE_MODE=true` with local Ollama and Laya.
- **Respect Gravitas invariants:** Do not bypass reconnaissance grounding (`before_write`), scope checks, or fresh evidence gates.
- **Verify with tests:** Include targeted tests in `tests/` for every new tool, runtime guard, or UI state.
