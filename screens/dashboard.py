"""Home screen: today at a glance.

Phase 1 renders the shell (title + a card per domain). Later phases fill each
card with live content (current fast, weekly alcohol standing, tasks due
today, agenda) and wire the bindings to detail screens.
"""
from textual.app import ComposeResult
from textual.binding import Binding
from textual.widgets import Header, Footer, Static
from textual.containers import Container
from textual.screen import Screen

from screens.common import PALETTE, ACCENT

# (domain key, heading, placeholder body) — order defines the grid layout.
CARDS = [
    ("fasting", "Fasting", "No active fast"),
    ("alcohol", "Alcohol", "This week: --"),
    ("tasks", "Tasks", "Nothing due"),
    ("calendar", "Agenda", "Not synced"),
    ("journal", "Journal", "No recent entries"),
    ("settings", "Settings", "Goals & sync"),
]


class Dashboard(Screen):
    BINDINGS = [
        Binding("f", "noop", "Fasting"),
        Binding("a", "noop", "Alcohol"),
        Binding("t", "noop", "Tasks"),
        Binding("c", "noop", "Calendar"),
        Binding("s", "noop", "Settings"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Static("", id="title"),
            Container(id="cards"),
            id="dashboard",
        )
        yield Footer()

    async def on_mount(self) -> None:
        await self.refresh_cards()

    async def on_screen_resume(self) -> None:
        await self.refresh_cards()

    async def refresh_cards(self) -> None:
        self.query_one("#title", Static).update(
            f"[bold {ACCENT}]Cadence[/]  --  today at a glance"
        )
        cards = self.query_one("#cards", Container)
        await cards.remove_children()
        widgets = []
        for key, heading, body in CARDS:
            color = PALETTE[key]
            widget = Static(
                f"[bold {color}]{heading}[/]\n{body}",
                id=f"card-{key}",
                classes="card",
            )
            widgets.append(widget)
        await cards.mount(*widgets)
        for widget in widgets:
            widget.styles.border = ("solid", PALETTE[widget.id[5:]])

    def action_noop(self) -> None:
        """Placeholder until detail screens land in later phases."""
        self.app.bell()
