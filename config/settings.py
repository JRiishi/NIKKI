import os
from pathlib import Path
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional

# Base directories (install root vs active user workspace)
BASE_DIR = Path(__file__).resolve().parent.parent

try:
    from dotenv import load_dotenv
    # Load workspace .env first (without overriding shell env), then user ~/.nikki/.env, then install .env
    for _env_candidate in (
        Path.cwd() / ".env",
        Path.home() / ".nikki" / ".env",
        BASE_DIR / ".env",
    ):
        if _env_candidate.is_file():
            load_dotenv(_env_candidate, override=False)
except ImportError:
    pass

DEFAULT_MODELS_DIR = Path(os.environ.get("MODELS_DIR", r"D:\AI_Models"))
DEFAULT_OLLAMA_DIR = DEFAULT_MODELS_DIR / "Ollama"
DEFAULT_LAYA_DIR = DEFAULT_MODELS_DIR / "Laya" / "typed-decisions"


def get_workspace_dir() -> Path:
    """Return the active project workspace directory (current working directory)."""
    return Path.cwd().resolve()


def get_workspace_snapshot(workspace: Optional[Path] = None, max_items: int = 35) -> str:
    """Return a concise summary of the active working directory and its top-level contents."""
    ws = (workspace or Path.cwd()).resolve()
    skip = {".git", "__pycache__", ".venv", "venv", "node_modules", ".pytest_cache", ".gemini"}
    try:
        items = []
        for entry in sorted(ws.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
            if entry.name in skip:
                continue
            items.append(f"{entry.name}/" if entry.is_dir() else entry.name)
            if len(items) >= max_items:
                break
        listing = ", ".join(items) if items else "(empty directory)"
        return f"Workspace Directory: {ws}\nTop-level Contents: {listing}"
    except Exception:
        return f"Workspace Directory: {ws}"

class ModelSpec(BaseModel):
    name: str
    runtime: str = "ollama"  # ollama | laya_native | groq
    model_id: str
    local_path: Optional[str] = None
    quantization: str = "Q4_K_M"
    context_length: int = 8192
    temperature: float = 0.2
    vram_budget_mb: int = 6000
    description: str = ""

class SystemConfig(BaseModel):
    ollama_host: str = Field(default_factory=lambda: os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434"))
    groq_api_key: Optional[str] = Field(default_factory=lambda: os.environ.get("GROQ_API_KEY"))
    groq_model: str = Field(default_factory=lambda: os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile"))
    models_dir: Path = DEFAULT_MODELS_DIR
    ollama_dir: Path = DEFAULT_OLLAMA_DIR
    laya_dir: Path = DEFAULT_LAYA_DIR
    offline_mode: bool = Field(default_factory=lambda: os.environ.get("OFFLINE_MODE", "true").lower() in ("1", "true"))
    device: str = "cuda:0"
    max_concurrent_models: int = 2
    vram_threshold_mb: int = 14000  # RTX 5060 Ti 16GB total; keep headroom

    models: Dict[str, ModelSpec] = {
        "groq_primary": ModelSpec(
            name="groq_primary",
            runtime="groq",
            model_id=os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile"),
            quantization="Cloud FP16",
            context_length=32768,
            temperature=0.2,
            vram_budget_mb=0,
            description="Ultra-fast cloud coding engine (300+ tok/s) via Groq API. Powers primary code synthesis and architecture."
        ),
        "qwen_primary": ModelSpec(
            name="qwen_primary",
            runtime="ollama",
            model_id=os.environ.get("PRIMARY_MODEL_ID", "qwen3.5:9b"),
            quantization="Q4_K_M (4-bit)",
            context_length=int(os.environ.get("PRIMARY_CONTEXT_LENGTH", "8192")),
            temperature=0.2,
            vram_budget_mb=6200,
            description="Stronger model for complex reasoning, architecture planning, code comprehension, and debugging."
        ),
        "qwen_lightweight": ModelSpec(
            name="qwen_lightweight",
            runtime="ollama",
            model_id=os.environ.get("LIGHTWEIGHT_MODEL_ID", "qwen3.5:2b"),
            quantization="Q4_K_M (4-bit)",
            context_length=int(os.environ.get("LIGHTWEIGHT_CONTEXT_LENGTH", "4096")),
            temperature=0.1,
            vram_budget_mb=2000,
            description="Lightweight model for quick triage, classification, light parsing, and fast response loops."
        ),
        "laya_decision": ModelSpec(
            name="laya_decision",
            runtime="laya_native",
            model_id="convaiinnovations/laya",
            local_path=str(DEFAULT_LAYA_DIR),
            quantization="fp16",
            context_length=512,
            temperature=1.0,
            vram_budget_mb=1000,
            description="Specialized non-autoregressive System 1 decision engine for deterministic routing and typed choices."
        )
    }

config = SystemConfig()

