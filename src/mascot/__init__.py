"""
NIKKI Mascot & Terminal UI Package.
Provides the official animated Nikki Potato Sprout Coder mascot and real-time HUD.
"""

from src.mascot.mascot_ui import (
    LiveMascot,
    render_banner,
    render_mascot_snapshot,
    MascotState
)

__all__ = [
    "LiveMascot",
    "render_banner",
    "render_mascot_snapshot",
    "MascotState"
]
