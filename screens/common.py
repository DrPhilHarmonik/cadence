"""Shared screen helpers and the Cadence color palette."""
from textual.screen import Screen

# One accent color per domain, reused for card borders and section titles so
# each area of the app keeps a consistent visual identity.
PALETTE = {
    "fasting":  "#89ddff",
    "alcohol":  "#f78c6c",
    "tasks":    "#c3e88d",
    "calendar": "#c792ea",
    "journal":  "#ffcb6b",
    "settings": "#b2ccd6",
}

ACCENT = "#c792ea"


def text_bar(percent: float, width: int = 30, color: str = ACCENT) -> str:
    """A rich-markup progress bar, e.g. '[####------] 40%'. Clamped 0..100."""
    percent = max(0.0, min(100.0, percent))
    filled = round(width * percent / 100)
    bar = "█" * filled + "░" * (width - filled)
    return f"[{color}]{bar}[/] {percent:.0f}%"


class DismissableScreen(Screen):
    """Screen base providing 'Escape to go back' via dismiss().

    dismiss() (unlike pop_screen()) invokes any callback the caller
    registered with push_screen(..., callback=...), so screens whose caller
    needs to refresh on return should use this rather than pop_screen().
    """

    def action_dismiss_screen(self) -> None:
        self.dismiss()
