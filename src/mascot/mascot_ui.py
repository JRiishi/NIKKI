import os
import time
import threading
from enum import Enum
from typing import Optional, Dict, Any, List, Tuple
from rich import box
from rich.console import Console
from rich.live import Live
from rich.panel import Panel
from rich.rule import Rule
from rich.style import Style
from rich.table import Table
from rich.text import Text


class MascotState(str, Enum):
    SITTING = "sitting"
    THINKING = "thinking"
    WORKING = "working"
    SUCCESS = "success"


# ---------------------------------------------------------------------------
# OpenCode-Inspired Dark Palette & Pixel Art Color Map
# ---------------------------------------------------------------------------
UI_BORDER = "#30363D"
UI_BORDER_SUCCESS = "#2EA043"
UI_BORDER_WARN = "#D29922"
UI_TEXT = "#E6EDF3"
UI_SUBTEXT = "#8B949E"
UI_MUTED = "#6E7681"
UI_GOLD = "#E5A952"
UI_MINT = "#7CE38B"
UI_ROSE = "#F38BA8"
UI_PILL_BG = "#21262D"

SPINNER_FRAMES = ("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")

PIXEL_PALETTE: Dict[str, Optional[str]] = {
    ".": None,          # Transparent (inherits terminal background)
    "k": "#111318",     # Crisp pixel outline
    "g": "#A6E33D",     # Sprout lime green
    "G": "#6FB324",     # Sprout leaf shadow
    "y": "#D9FF7A",     # Sprout glow / highlight
    "p": "#DDA04B",     # Potato warm golden tan
    "P": "#F2C173",     # Potato top highlight
    "s": "#A86927",     # Potato shadow & freckles
    "e": "#12141B",     # Eyes & mouth outline
    "c": "#F27A9B",     # Rosy pink cheeks
    "t": "#EE637F",     # Happy tongue pink
    "h": "#232630",     # Hoodie & headphone dark charcoal
    "H": "#353A4A",     # Hoodie fold / earcup pad
    "m": "#8B949E",     # Metallic headphone rim
    "w": "#F0F6FC",     # Crisp white (</>, <N>, >_)
    "L": "#44495C",     # Laptop lid slate
    "l": "#2A2E3B",     # Laptop base shadow
    "b": "#161B22",     # Speech bubble fill
    "B": "#6E7681",     # Speech bubble border
    "x": "#7CE38B",     # Mint code / terminal pulse
    "z": "#79C0FF",     # Soft cyan code glint
    "a": "#E5A952",     # Warm amber glint
}


def compile_pixel_sprite(grid: List[str]) -> Text:
    """
    Compiles a 2D pixel grid (even number of rows) into a half-block Rich Text
    renderable. Every character ('▀', '▄', '█', ' ') is strictly 1 column wide,
    guaranteeing zero alignment drift across Windows Terminal, PowerShell, and Unix TTYs.
    """
    if not grid:
        return Text("")
    width = len(grid[0])
    for idx, row in enumerate(grid):
        if len(row) != width:
            raise ValueError(f"Pixel grid row {idx} has width {len(row)}, expected {width}.")

    renderable = Text(no_wrap=True)
    for y in range(0, len(grid), 2):
        top_row = grid[y]
        bot_row = grid[y + 1] if (y + 1) < len(grid) else "." * width
        for x in range(width):
            c_top = PIXEL_PALETTE[top_row[x]]
            c_bot = PIXEL_PALETTE[bot_row[x]]
            if c_top is None and c_bot is None:
                renderable.append(" ")
            elif c_top is None and c_bot is not None:
                renderable.append("▄", style=Style(color=c_bot))
            elif c_top is not None and c_bot is None:
                renderable.append("▀", style=Style(color=c_top))
            elif c_top == c_bot:
                renderable.append("█", style=Style(color=c_top))
            else:
                renderable.append("▀", style=Style(color=c_top, bgcolor=c_bot))
        if y + 2 < len(grid):
            renderable.append("\n")
    return renderable


# ---------------------------------------------------------------------------
# Official Mascot Pixel Grids (32 cols x 26 rows = 32x13 terminal cells)
# Features: 2-leaf green sprout, dark </> headphones, rosy cheeks, <N> hoodie,
#           laptop with </>, golden sitting feet, floating >_ terminal bubble.
# ---------------------------------------------------------------------------

def _build_frame(
    *,
    sprout_top: str = ".......ygG.....Ggy..............",
    sprout_mid: str = ".......gGGg...gGGg..............",
    bubble_r2: str = "........gGGgggGGg........BBBBBB.",
    bubble_r3: str = "..........kGGk..........BbbbbbbB",
    bubble_r4: str = ".......kkmmmmmmkk.......BbwbbbbB",
    bubble_r5: str = ".....kkHHppppppHHkk.....BbbwbbbB",
    bubble_r6: str = "....kHmPppPssPppPmHk....BbwbbwwB",
    bubble_r7: str = "...kHmPpppppppppppPmHk..BbbbbbbB",
    bubble_r8: str = "..kmHkpPppPppPppPppkHmk..BBBBBB.",
    face_r9: str = "pppepppppeppp",
    face_r10: str = "ppepepppepepp",
    face_r11: str = "pccppeeeppccp",
    face_r12: str = "pccppeteppccp",
    laptop_glyph: str = "w",
    paw_pose: str = "rest",
    bubble_tail: str = "B",
    keyboard_glow: str = "l",
) -> List[str]:
    """Assemble a verified 32x26 pixel grid for any Nikki animation frame."""
    # Laptop </> lid (cols 11..23 -> 13 chars)
    g = laptop_glyph
    lap_r17 = "kLLLLLLLLLLLk"
    lap_r18 = f"kLL{g}LLL{g}L{g}LLk"
    lap_r19 = f"kL{g}LLL{g}LLL{g}Lk"
    lap_r20 = f"kLL{g}L{g}LLL{g}LLk"
    lap_r21 = f"k{keyboard_glow * 11}k"

    # Left hoodie sleeve + crisp 4x4 pixel N emblem + typing/resting paw (cols 0..10 -> 11 chars)
    if paw_pose == "left_up":
        arm_r16 = ".kHwHHwhhhm"
        arm_r17 = ".kHwwHwhPPm"
        arm_r18 = ".kHwHwwhPPm"
        arm_r19 = ".kHwHHwhhhm"
        arm_r20 = "..kHhhhhhhk"
    elif paw_pose == "right_up":
        arm_r16 = ".kHwHHwhhhm"
        arm_r17 = ".kHwwHwhhhm"
        arm_r18 = ".kHwHwwhhhm"
        arm_r19 = ".kHwHHwhPPm"
        arm_r20 = "..kHhhhPPkm"
    else:  # rest
        arm_r16 = ".kHwHHwhhhm"
        arm_r17 = ".kHwwHwhhhm"
        arm_r18 = ".kHwHwwhhhm"
        arm_r19 = ".kHwHHwhPPm"
        arm_r20 = "..kHhhhPPkm"

    if paw_pose == "right_up":
        r18_line = f"{arm_r18}{lap_r18[:-1]}kPPk....."
        r19_line = f"{arm_r19}{lap_r19[:-1]}kpk......"
    else:
        r18_line = f"{arm_r18}{lap_r18}........"
        r19_line = f"{arm_r19}{lap_r19}........"

    grid = [
        sprout_top,                                                  # 00
        sprout_mid,                                                  # 01
        bubble_r2,                                                   # 02
        bubble_r3,                                                   # 03
        bubble_r4,                                                   # 04
        bubble_r5,                                                   # 05
        bubble_r6,                                                   # 06
        bubble_r7,                                                   # 07
        bubble_r8,                                                   # 08
        f".kmHHk{face_r9}kHHmk{bubble_tail}.......",                  # 09
        f".kHwHk{face_r10}kHwHk........",                            # 10
        f".kHwHk{face_r11}kHwHk........",                            # 11
        f".kmHHk{face_r12}kHHmk........",                            # 12
        "..kmHkkpppppppppppkkHmk.........",                          # 13
        "...kkHhhhhhhhhhhhhhhHkk.........",                          # 14
        "..kHHhhhHhhmhhHhhhhhhHkk........",                          # 15
        f"{arm_r16}kkkkkkkkkkkkk.......",                            # 16
        f"{arm_r17}{lap_r17}........",                               # 17
        r18_line[:32],                                               # 18
        r19_line[:32],                                               # 19
        f"{arm_r20}{lap_r20}........",                               # 20
        f"..kHhhhhhkk{lap_r21}........",                               # 21
        "...kkkhhhkkkkkkkkkkkkkkkk.......",                          # 22
        ".....kpppppppssppppppk..........",                          # 23
        "......kPPpk......kPPpk..........",                          # 24
        "......kkkk........kkkk..........",                          # 25
    ]

    # Normalize edge length when right paw taps
    fixed = []
    for row in grid:
        if len(row) < 32:
            row = row + "." * (32 - len(row))
        elif len(row) > 32:
            row = row[:32]
        fixed.append(row)
    return fixed


# 1. Default Sitting Pose
SITTING_GRID = _build_frame()
SITTING_FRAME = compile_pixel_sprite(SITTING_GRID)

# 2. Thinking Animation Frames (Sprout pulses, eyes blink, bubble >_ dots cycle)
THINKING_GRIDS = [
    _build_frame(
        face_r9="pppeeppppeepp",
        face_r10="pppeeppppeepp",
        face_r11="pccpppeepppcp",
        face_r12="pccpppppppccp",
        bubble_r4=".......kkmmmmmmkk.......BbwbbbbB",
        bubble_r5=".....kkHHppppppHHkk.....BbbwbbbB",
        bubble_r6="....kHmPppPssPppPmHk....BbwbbxbB",
    ),
    _build_frame(
        sprout_top=".....yygG.....Ggyy..............",
        sprout_mid="......ygGG...GGgy...............",
        face_r9="ppppppppppppp",
        face_r10="ppeeepppeeepp",
        face_r11="pccpppeepppcp",
        face_r12="pccpppppppccp",
        bubble_r4=".......kkmmmmmmkk.......BbwbbbbB",
        bubble_r5=".....kkHHppppppHHkk.....BbbwbbbB",
        bubble_r6="....kHmPppPssPppPmHk....BbwbbxxB",
    ),
    _build_frame(
        sprout_top="....y.ygG.....Ggy.y.............",
        sprout_mid="......ygGG...GGgy...............",
        face_r9="pppeeppppeepp",
        face_r10="pppeeppppeepp",
        face_r11="pccpppeepppcp",
        face_r12="pccpppeteppccp"[:13],
        bubble_r4=".......kkmmmmmmkk.......BbwbbbbB",
        bubble_r5=".....kkHHppppppHHkk.....BbbwxbxB",
        bubble_r6="....kHmPppPssPppPmHk....BbwxbxbB",
    ),
    _build_frame(
        sprout_top=".......yyg...gyy................",
        sprout_mid=".......ygg...ggy................",
        face_r9="pppeeppppeepp",
        face_r10="pppeeppppeepp",
        face_r11="pccppeeeppccp",
        face_r12="pccppeteppccp",
        bubble_r4=".......kkmmmmmmkk.......BbwxwbbB",
        bubble_r5=".....kkHHppppppHHkk.....BbxwxwbB",
        bubble_r6="....kHmPppPssPppPmHk....BbbwxbbB",
    ),
]
THINKING_FRAMES = [compile_pixel_sprite(g) for g in THINKING_GRIDS]

# 3. Working / Coding Animation Frames (Typing paws, glowing laptop code, pulsing sprout)
WORKING_GRIDS = [
    _build_frame(
        face_r9="pppeeppppeepp",
        face_r10="pppeeppppeepp",
        face_r11="pccppeeeppccp",
        face_r12="pccppeteppccp",
        laptop_glyph="x",
        paw_pose="left_up",
        keyboard_glow="x",
        bubble_r6="....kHmPppPssPppPmHk....BbwbbxxB",
    ),
    _build_frame(
        sprout_top="......ygG.....Ggy...............",
        face_r9="pppeeppppeepp",
        face_r10="pppeeppppeepp",
        face_r11="pccppeeeppccp",
        face_r12="pccppeteppccp",
        laptop_glyph="z",
        paw_pose="right_up",
        keyboard_glow="z",
        bubble_r6="....kHmPppPssPppPmHk....BbwbbzzB",
    ),
    _build_frame(
        sprout_top="....y..ygG...Ggy..y.............",
        face_r9="pppepppppeppp",
        face_r10="ppepepppepepp",
        face_r11="pccppeeeppccp",
        face_r12="pccppeteppccp",
        laptop_glyph="w",
        paw_pose="left_up",
        keyboard_glow="a",
        bubble_r6="....kHmPppPssPppPmHk....BbwbbwwB",
    ),
    _build_frame(
        sprout_top=".......yyG...Gyy................",
        face_r9="pppeeppppeepp",
        face_r10="pppeeppppeepp",
        face_r11="pccppeeeppccp",
        face_r12="pccppeteppccp",
        laptop_glyph="a",
        paw_pose="right_up",
        keyboard_glow="x",
        bubble_r6="....kHmPppPssPppPmHk....BbwbbxxB",
    ),
]
WORKING_FRAMES = [compile_pixel_sprite(g) for g in WORKING_GRIDS]

# 4. Success / Verification Passing Pose
SUCCESS_GRID = _build_frame(
    sprout_top="...y...ygG...Ggy...y............",
    sprout_mid=".y.....gGGg.gGGg.....y..........",
    face_r9="pppewppppewpp",
    face_r10="pppeeppppeepp",
    face_r11="pccppeeeppccp",
    face_r12="pccppeteppccp",
    laptop_glyph="x",
    keyboard_glow="x",
    bubble_r4=".......kkmmmmmmkk.......BbbbbxbB",
    bubble_r5=".....kkHHppppppHHkk.....BbxbbxbB",
    bubble_r6="....kHmPppPssPppPmHk....BbbxxbbB",
)
SUCCESS_FRAME = compile_pixel_sprite(SUCCESS_GRID)


# ---------------------------------------------------------------------------
# Tool Badge Formatting Helpers
# ---------------------------------------------------------------------------

_TOOL_LABELS = {
    "write_file": "write",
    "read_file": "read",
    "patch_file": "edit",
    "list_dir": "list",
    "run_tests": "test",
    "run_lint": "lint",
    "run_command": "shell",
    "git_status": "git",
    "git_diff": "diff",
    "git_commit": "commit",
    "regex_search": "search",
    "symbol_search": "symbols",
}


def _short_tool(tool_name: str) -> str:
    return _TOOL_LABELS.get(tool_name, tool_name or "step")


def _truncate_middle(text: str, max_len: int = 44) -> str:
    if len(text) <= max_len:
        return text
    keep = (max_len - 3) // 2
    return f"{text[:keep]}...{text[-keep:]}"


# ---------------------------------------------------------------------------
# OpenCode-Style Studio Banner & Snapshot Cards
# ---------------------------------------------------------------------------

def render_banner(
    brain: str = "groq · llama-3.3-70b (fast)",
    router: str = "laya · system-1 (~29ms cuda)",
    runtime: str = "gravitas · 6 invariants",
    workspace: Optional[str] = None,
) -> Panel:
    """
    Render the OpenCode-inspired NIKKI Studio Welcome Card featuring
    Nikki the Potato Sprout Coder in her resting pixel pose.
    """
    cwd = workspace or os.getcwd()
    cwd_display = _truncate_middle(cwd, 30)

    header = Text()
    header.append("nikki", style=f"bold {UI_TEXT}")
    header.append("  v1.3", style=UI_GOLD)
    header.append("  autonomous engineer", style=UI_SUBTEXT)

    spec_table = Table.grid(padding=(0, 1))
    spec_table.add_column(style=UI_MUTED, no_wrap=True, width=8)
    spec_table.add_column()
    spec_table.add_row("brain", Text(brain, style=UI_TEXT))
    spec_table.add_row("router", Text(router, style=UI_SUBTEXT))
    spec_table.add_row("guard", Text(runtime, style=UI_SUBTEXT))
    spec_table.add_row("cwd", Text(cwd_display, style=UI_MUTED))

    hints = Text()
    hints.append("approve", style=f"bold {UI_MINT}")
    hints.append(" · ", style=UI_MUTED)
    hints.append("health", style=f"bold {UI_GOLD}")
    hints.append(" · ", style=UI_MUTED)
    hints.append("clear", style=UI_SUBTEXT)
    hints.append(" · ", style=UI_MUTED)
    hints.append("exit", style=UI_SUBTEXT)

    right_col = Table.grid(padding=(0, 0))
    right_col.add_column(min_width=38)
    right_col.add_row(header)
    right_col.add_row(Rule(style=UI_BORDER))
    right_col.add_row(spec_table)
    right_col.add_row(Rule(style=UI_BORDER))
    right_col.add_row(hints)

    layout = Table.grid(padding=(0, 2))
    layout.add_column(justify="left", vertical="middle", width=32, no_wrap=True)
    layout.add_column(vertical="middle")
    layout.add_row(SITTING_FRAME, right_col)

    return Panel(
        layout,
        box=box.ROUNDED,
        border_style=UI_BORDER,
        padding=(1, 2),
        expand=False,
    )


def render_mascot_snapshot(
    state: MascotState,
    title: str = "",
    subtitle: str = "",
    metrics: Optional[List[Tuple[str, str]]] = None,
) -> Panel:
    """Render a crisp OpenCode-style snapshot card of Nikki in the requested state."""
    art = SITTING_FRAME
    badge_text = "idle"
    badge_color = UI_SUBTEXT
    border = UI_BORDER

    if state == MascotState.THINKING:
        art = THINKING_FRAMES[0]
        badge_text = "review"
        badge_color = UI_GOLD
        border = UI_BORDER_WARN
    elif state == MascotState.WORKING:
        art = WORKING_FRAMES[0]
        badge_text = "active"
        badge_color = UI_GOLD
    elif state == MascotState.SUCCESS:
        art = SUCCESS_FRAME
        badge_text = "passed"
        badge_color = UI_MINT
        border = UI_BORDER_SUCCESS

    heading = Text()
    heading.append("● ", style=f"bold {badge_color}")
    heading.append(title or "nikki", style=f"bold {UI_TEXT}")
    heading.append(f"  [{badge_text}]", style=badge_color)

    right_col = Table.grid(padding=(0, 0))
    right_col.add_column(min_width=38)
    right_col.add_row(heading)

    if subtitle:
        right_col.add_row(Text(subtitle, style=UI_SUBTEXT))

    if metrics:
        right_col.add_row(Rule(style=UI_BORDER))
        mt = Table.grid(padding=(0, 2))
        mt.add_column(style=UI_MUTED, no_wrap=True)
        mt.add_column(style=UI_TEXT)
        for k, v in metrics:
            mt.add_row(k, v)
        right_col.add_row(mt)

    layout = Table.grid(padding=(0, 2))
    layout.add_column(justify="left", vertical="middle", width=32, no_wrap=True)
    layout.add_column(vertical="middle")
    layout.add_row(art, right_col)

    return Panel(
        layout,
        box=box.ROUNDED,
        border_style=border,
        padding=(1, 2),
        expand=False,
    )


# ---------------------------------------------------------------------------
# Live Animated Terminal HUD (4 FPS Non-Blocking)
# ---------------------------------------------------------------------------

class LiveMascot:
    """
    Live Animated Terminal Mascot HUD.
    Runs a lightweight background thread (4 FPS) to animate Nikki's pixel sprite
    alongside a clean OpenCode-style progress timeline and active tool stream.
    """

    def __init__(
        self,
        console: Console,
        mode: MascotState = MascotState.WORKING,
        title: str = "Nikki is working...",
        goal: str = "",
        model_label: str = "groq · llama-3.3-70b",
    ):
        self.console = console
        self.mode = mode
        self.title = title
        self.goal = goal
        self.model_label = model_label
        self.active_task = "Analyzing requirements..."
        self.current_tool = ""
        self.target_file = ""
        self.recent_events: List[str] = []
        self._timeline: List[Tuple[str, str, str]] = []  # (status: ok|err|run, tool, target)
        self.tool_call_count = 0
        self.t_start = time.time()
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._live: Optional[Live] = None
        self._lock = threading.Lock()

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()

    def start(self):
        """Start the live animated display."""
        with self._lock:
            self._running = True
            panel = self._render_panel(0)
            self._live = Live(panel, console=self.console, refresh_per_second=4, transient=True)
            self._live.start()
            self._thread = threading.Thread(target=self._animation_loop, daemon=True)
            self._thread.start()

    def stop(self):
        """Stop the animation cleanly."""
        with self._lock:
            self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        if self._live:
            try:
                self._live.stop()
            except Exception:
                pass
            self._live = None

    def update_task(self, task_title: str):
        """Update the active task displayed in the HUD."""
        with self._lock:
            self.active_task = task_title

    def update_action(self, tool_name: str, target: str = "", status: str = "ACTIVE"):
        """Update the active tool call and target file being modified or tested."""
        with self._lock:
            self.current_tool = tool_name
            self.target_file = target
            if tool_name:
                item = f"{tool_name}: {target}" if target else tool_name
                self.recent_events.append(item)
                if len(self.recent_events) > 5:
                    self.recent_events = self.recent_events[-5:]
                self._timeline.append(("run", _short_tool(tool_name), target))
                if len(self._timeline) > 5:
                    self._timeline = self._timeline[-5:]

    def record_event(self, event_text: str):
        """Record a plain event into the running activity log."""
        with self._lock:
            self.recent_events.append(event_text)
            if len(self.recent_events) > 5:
                self.recent_events = self.recent_events[-5:]

    def on_progress(self, event_type: str, message: str, metadata: Optional[Dict[str, Any]] = None):
        """Universal event listener compatible with AgentOrchestrator and ToolRegistry."""
        with self._lock:
            if event_type in ("task_start", "executing"):
                self.active_task = message
            elif event_type in ("planning", "designing_tests", "routing", "verifying"):
                self.active_task = message
                self.current_tool = event_type
                self.target_file = ""
            elif event_type == "tool_call":
                tool = metadata.get("tool_name", "") if metadata else ""
                target = metadata.get("target", "") if metadata else ""
                self.current_tool = tool
                self.target_file = target
                self.tool_call_count += 1
                item = f"{tool}: {target}" if target else tool
                self.recent_events.append(item)
                if len(self.recent_events) > 5:
                    self.recent_events = self.recent_events[-5:]
                self._timeline.append(("run", _short_tool(tool), target))
                if len(self._timeline) > 5:
                    self._timeline = self._timeline[-5:]
            elif event_type == "tool_done":
                tool = metadata.get("tool_name", "") if metadata else ""
                target = metadata.get("target", "") if metadata else ""
                ok = metadata.get("success", True) if metadata else True
                item = f"{tool}: {target}" if target else tool
                self.recent_events.append(item)
                if len(self.recent_events) > 5:
                    self.recent_events = self.recent_events[-5:]
                status_tag = "ok" if ok else "err"
                # Update matching running entry if last item matches, else append
                if self._timeline and self._timeline[-1][0] == "run" and self._timeline[-1][1] == _short_tool(tool):
                    self._timeline[-1] = (status_tag, _short_tool(tool), target)
                else:
                    self._timeline.append((status_tag, _short_tool(tool), target))
                if len(self._timeline) > 5:
                    self._timeline = self._timeline[-5:]

    def _render_panel(self, frame_idx: int) -> Panel:
        """Compose the clean 2-column OpenCode-style live HUD panel."""
        elapsed = time.time() - self.t_start
        mins = int(elapsed // 60)
        secs = elapsed % 60
        elapsed_str = f"{mins:02d}:{secs:04.1f}s" if mins else f"{secs:.1f}s"
        spinner = SPINNER_FRAMES[frame_idx % len(SPINNER_FRAMES)]

        if self.mode == MascotState.THINKING:
            art = THINKING_FRAMES[frame_idx % len(THINKING_FRAMES)]
            phase_label = "Thinking"
            phase_color = UI_GOLD
        elif self.mode == MascotState.SUCCESS:
            art = SUCCESS_FRAME
            phase_label = "Completed"
            phase_color = UI_MINT
        else:
            art = WORKING_FRAMES[frame_idx % len(WORKING_FRAMES)]
            phase_label = "Executing"
            phase_color = UI_MINT

        # Header line
        header = Text()
        header.append(f"{spinner} ", style=f"bold {phase_color}")
        header.append(phase_label, style=f"bold {UI_TEXT}")
        header.append(f"  {elapsed_str}", style=UI_MUTED)

        # Active Task
        task_line = Text()
        task_line.append(_truncate_middle(self.active_task, 40), style=UI_SUBTEXT if self.mode == MascotState.THINKING else UI_TEXT)

        right_col = Table.grid(padding=(0, 0))
        right_col.add_column(min_width=38)
        right_col.add_row(header)
        right_col.add_row(task_line)

        if self.current_tool and self.mode != MascotState.THINKING:
            tool_row = Text()
            tool_row.append(f" {_short_tool(self.current_tool)} ", style=f"bold {UI_GOLD} on {UI_PILL_BG}")
            if self.target_file:
                tool_row.append(f"  {_truncate_middle(self.target_file, 30)}", style=UI_SUBTEXT)
            right_col.add_row(Text(""))
            right_col.add_row(tool_row)

        if self._timeline:
            right_col.add_row(Rule(style=UI_BORDER))
            tl = Table.grid(padding=(0, 1))
            tl.add_column(width=2, no_wrap=True)
            tl.add_column(width=7, no_wrap=True)
            tl.add_column()
            for status_tag, tname, target in self._timeline[-4:]:
                if status_tag == "ok":
                    mark = Text("✓", style=f"bold {UI_MINT}")
                    name_style = UI_SUBTEXT
                elif status_tag == "err":
                    mark = Text("✗", style=f"bold {UI_ROSE}")
                    name_style = UI_ROSE
                else:
                    mark = Text("●", style=f"bold {UI_GOLD}")
                    name_style = UI_TEXT
                tl.add_row(
                    mark,
                    Text(tname, style=name_style),
                    Text(_truncate_middle(target, 28), style=UI_MUTED),
                )
            right_col.add_row(tl)

        # Subtle metadata footer
        right_col.add_row(Rule(style=UI_BORDER))
        footer = Text()
        footer.append(_truncate_middle(self.model_label, 22), style=UI_MUTED)
        footer.append(" · gravitas", style=UI_MUTED)
        if self.tool_call_count:
            footer.append(f" · {self.tool_call_count} tools", style=UI_MUTED)
        right_col.add_row(footer)

        layout = Table.grid(padding=(0, 2))
        layout.add_column(justify="left", vertical="middle", width=32, no_wrap=True)
        layout.add_column(vertical="middle")
        layout.add_row(art, right_col)

        return Panel(
            layout,
            box=box.ROUNDED,
            border_style=UI_BORDER,
            padding=(1, 2),
            expand=False,
        )

    def _animation_loop(self):
        """Background thread cycling frames at 4 FPS."""
        frame = 0
        while True:
            with self._lock:
                if not self._running:
                    break
                live = self._live
            if live:
                try:
                    live.update(self._render_panel(frame))
                except Exception:
                    pass
            frame += 1
            time.sleep(0.25)
