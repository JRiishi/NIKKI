import os
import sys
import warnings
import argparse
from pathlib import Path
from rich import box
from rich.console import Console
from rich.markdown import Markdown
from rich.padding import Padding
from rich.panel import Panel
from rich.rule import Rule
from rich.table import Table
from rich.text import Text

# Ensure workspace in path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from config.settings import config
from src.orchestrator.orchestrator import AgentOrchestrator
from src.service.model_service import LocalModelService
from src.gateway.interactive_session import InteractiveSession
from src.adapters.ollama_adapter import ensure_ollama_running
from src.mascot import LiveMascot, render_banner, render_mascot_snapshot, MascotState
from src.mascot.mascot_ui import (
    UI_BORDER,
    UI_GOLD,
    UI_MINT,
    UI_MUTED,
    UI_ROSE,
    UI_SUBTEXT,
    UI_TEXT,
)

# Keep terminal UI free of noisy third-party transformer calibration warnings
warnings.filterwarnings("ignore", category=RuntimeWarning, module="laya")

console = Console()


def _active_brain_labels(service: LocalModelService):
    if service.is_groq_active():
        short_model = config.groq_model.replace("-versatile", "")
        return (
            f"groq · {short_model} (fast)",
            f"groq · {short_model}",
        )
    return (
        "ollama · qwen3.5:9b · offline",
        "ollama · qwen3.5:9b",
    )


def print_health_dashboard(service: LocalModelService):
    """Render an OpenCode-styled system diagnostics table."""
    hc = service.health_check()

    table = Table(
        box=box.SIMPLE_HEAD,
        border_style=UI_BORDER,
        header_style=f"bold {UI_MUTED}",
        padding=(0, 2),
        show_edge=False,
    )
    table.add_column("component", style=UI_TEXT, no_wrap=True)
    table.add_column("status", no_wrap=True)
    table.add_column("details", style=UI_SUBTEXT)

    for name, data in hc["models"].items():
        st = data.get("status", "unknown")
        loaded = data.get("loaded", False)
        latency = data.get("inference_latency_ms")
        lat_str = f"{latency:.0f}ms" if isinstance(latency, (int, float)) else "idle"
        is_ok = st in ("healthy", "ready", "online", "loaded", "available") or loaded
        dot_color = UI_MINT if is_ok else UI_MUTED
        status_text = Text(f"● {st}", style=dot_color)
        det = f"loaded={loaded}  ·  latency={lat_str}"
        table.add_row(name, status_text, det)

    vram = hc["vram"]
    footer = Text()
    footer.append("vram ", style=UI_MUTED)
    footer.append(f"{vram['used_mb']} / {vram['total_mb']} MB ({vram['utilization_pct']}%)", style=UI_TEXT)
    footer.append("   ·   mode ", style=UI_MUTED)
    footer.append("offline" if hc["offline_mode"] else "hybrid", style=UI_GOLD)

    wrapper = Table.grid(padding=(0, 0))
    wrapper.add_column()
    wrapper.add_row(Text("system diagnostics", style=f"bold {UI_TEXT}"))
    wrapper.add_row(Rule(style=UI_BORDER))
    wrapper.add_row(table)
    wrapper.add_row(Rule(style=UI_BORDER))
    wrapper.add_row(footer)

    console.print(Panel(wrapper, box=box.ROUNDED, border_style=UI_BORDER, padding=(1, 2), expand=False))


def _print_execution_outcome(result, console_obj: Console):
    """Render clean completion mascot card followed by formatted markdown summary."""
    metrics = [
        ("tasks", f"{result.tasks_completed} completed / {result.tasks_failed} failed"),
        ("tools", f"{result.total_tool_calls} calls"),
        ("duration", f"{result.elapsed_seconds:.2f}s"),
    ]
    if result.verification:
        verdict = "PASS" if result.verification.passed else "FAIL"
        metrics.append(("score", f"{result.verification.review_score:.2f} ({verdict})"))

    if result.status == "COMPLETED":
        console_obj.print(render_mascot_snapshot(
            MascotState.SUCCESS,
            title="Execution verified",
            subtitle="All tasks completed with Gravitas evidence verification.",
            metrics=metrics,
        ))
    else:
        console_obj.print(render_mascot_snapshot(
            MascotState.THINKING,
            title="Execution requires review",
            subtitle="Review the verification feedback below to continue.",
            metrics=metrics,
        ))

    console_obj.print(Padding(Markdown(result.final_response), (1, 2)))


def run_interactive_chat(service: LocalModelService, session_id: str = None):
    """
    Interactive discovery & planning REPL.
    Engages in dialogue to refine requirements, synthesize architecture,
    and requires explicit developer approval before initiating autonomous execution.
    """
    brain_desc, model_tag = _active_brain_labels(service)
    console.print()
    console.print(render_banner(brain=brain_desc, workspace=os.getcwd()))

    session = InteractiveSession(model_service=service, session_id=session_id)
    orchestrator = AgentOrchestrator(model_service=service)

    while True:
        try:
            user_input = console.input(f"\n[bold {UI_GOLD}]❯ [/bold {UI_GOLD}]").strip()
        except (KeyboardInterrupt, EOFError):
            console.print(f"\n[{UI_MUTED}]session ended.[/{UI_MUTED}]")
            break

        if not user_input:
            continue

        lower_input = user_input.lower()
        if lower_input in ("exit", "quit", "q"):
            console.print(f"[{UI_MUTED}]session ended.[/{UI_MUTED}]")
            break

        if lower_input in ("health", "--health"):
            print_health_dashboard(service)
            continue

        if lower_input in ("clear", "cls"):
            console.clear()
            console.print(render_banner(brain=brain_desc, workspace=os.getcwd()))
            continue

        # Process user message with animated Thinking Mascot
        with LiveMascot(
            console,
            mode=MascotState.THINKING,
            title="Thinking...",
            model_label=model_tag,
        ):
            reply, approved_goal = session.handle_message(user_input)

        if approved_goal is not None:
            console.print(
                f"\n[bold {UI_MINT}]✓[/bold {UI_MINT}] [bold {UI_TEXT}]Plan approved[/bold {UI_TEXT}]"
                f"  [{UI_MUTED}]launching autonomous pipeline[/{UI_MUTED}]\n"
            )

            with LiveMascot(
                console,
                mode=MascotState.WORKING,
                title="Executing...",
                goal=approved_goal,
                model_label=model_tag,
            ) as live_mascot:
                result = orchestrator.run(
                    approved_goal,
                    session_id=session.session_id,
                    on_progress=live_mascot.on_progress,
                )

            session.record_execution_result(
                status=result.status,
                tasks_completed=result.tasks_completed,
                total_tasks=result.tasks_completed + result.tasks_failed,
                feedback=result.verification.feedback if result.verification else "",
                files=result.verification.files_inspected if result.verification else [],
            )

            _print_execution_outcome(result, console)
        else:
            console.print(
                f"\n[bold {UI_GOLD}]●[/bold {UI_GOLD}] [bold {UI_TEXT}]nikki[/bold {UI_TEXT}]"
                f"  [{UI_MUTED}]{model_tag}[/{UI_MUTED}]\n"
            )
            console.print(Padding(Markdown(reply), (0, 2)))


def run_cli():
    parser = argparse.ArgumentParser(
        prog="nikki",
        description="NIKKI — Autonomous AI Software Engineering Agent",
    )
    parser.add_argument("prompt", nargs="*", help="Goal or task description for the agent.")
    parser.add_argument("--cwd", "-C", type=str, default=None, help="Target workspace directory (defaults to current folder).")
    parser.add_argument("--session", "-s", type=str, default=None, help="Session ID to create or resume.")
    parser.add_argument("--health", action="store_true", help="Check local models and runtime health.")
    parser.add_argument("--yes", "-y", action="store_true", help="Auto-approve execution without interactive confirmation.")
    parser.add_argument("--version", "-V", action="version", version="nikki 1.3.1")
    args = parser.parse_args()

    if args.cwd:
        target_dir = Path(args.cwd).expanduser().resolve()
        if not target_dir.exists():
            target_dir.mkdir(parents=True, exist_ok=True)
        elif not target_dir.is_dir():
            console.print(f"[bold {UI_ROSE}]error:[/bold {UI_ROSE}] '{target_dir}' is not a directory.")
            sys.exit(1)
        os.chdir(target_dir)

    ensure_ollama_running()
    service = LocalModelService()

    if args.health:
        print_health_dashboard(service)
        return

    user_prompt = " ".join(args.prompt).strip()

    if not user_prompt:
        run_interactive_chat(service, session_id=args.session)
        return

    _, model_tag = _active_brain_labels(service)
    console.print(
        Panel(
            Text(user_prompt, style=UI_TEXT),
            title=f"[{UI_MUTED}]proposed goal[/{UI_MUTED}]",
            title_align="left",
            box=box.ROUNDED,
            border_style=UI_BORDER,
            padding=(0, 2),
            expand=False,
        )
    )

    if not args.yes:
        try:
            choice = console.input(
                f"[bold {UI_GOLD}]❯ [/bold {UI_GOLD}][{UI_SUBTEXT}]approve execution? [Y/n]: [/{UI_SUBTEXT}]"
            ).strip().lower()
        except (KeyboardInterrupt, EOFError):
            console.print(f"\n[{UI_MUTED}]execution cancelled.[/{UI_MUTED}]")
            return

        if choice in ("n", "no", "cancel"):
            console.print(f"[{UI_MUTED}]switching to interactive studio...[/{UI_MUTED}]")
            run_interactive_chat(service, session_id=args.session)
            return

    console.print(
        f"\n[bold {UI_MINT}]✓[/bold {UI_MINT}] [bold {UI_TEXT}]Approved[/bold {UI_TEXT}]"
        f"  [{UI_MUTED}]starting autonomous execution[/{UI_MUTED}]\n"
    )
    orchestrator = AgentOrchestrator(model_service=service)
    with LiveMascot(
        console,
        mode=MascotState.WORKING,
        title="Executing...",
        goal=user_prompt,
        model_label=model_tag,
    ) as live_mascot:
        result = orchestrator.run(
            user_prompt,
            session_id=args.session,
            on_progress=live_mascot.on_progress,
        )

    _print_execution_outcome(result, console)


if __name__ == "__main__":
    run_cli()
