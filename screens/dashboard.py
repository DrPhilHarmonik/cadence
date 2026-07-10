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

import fasting
import alcohol
import tasks as tasks_mod
import journal
import gcal
import models
from screens.common import PALETTE, ACCENT

# (domain key, heading) — order defines the grid layout. Bodies are computed
# live by _card_body().
CARDS = [
    ("fasting", "Fasting"),
    ("alcohol", "Alcohol"),
    ("tasks", "Tasks"),
    ("calendar", "Agenda"),
    ("journal", "Journal"),
    ("settings", "Settings"),
]


def _fasting_body() -> str:
    active = fasting.active_fast()
    streak = fasting.current_streak()
    if active is None:
        return f"No active fast\n[dim]Streak: {streak}d[/]"
    status = fasting.fast_status(active)
    elapsed = models.fmt_duration(status["elapsed_seconds"])
    if status["complete"]:
        second = f"[{PALETTE['tasks']}]target reached[/]"
    else:
        second = f"{models.fmt_duration(status['remaining_seconds'])} left"
    return f"{active['protocol']}  {elapsed}\n{second}  ·  {status['percent']:.0f}%"


def _alcohol_body() -> str:
    status = alcohol.weekly_status()
    streak = alcohol.dry_streak_label()
    standing = "over cap" if status["over"] else f"{status['remaining']:g} left"
    color = PALETTE["alcohol"] if status["over"] else PALETTE["tasks"]
    return (
        f"7d: {status['total']:g}/{status['cap']:g}  [{color}]{standing}[/]\n"
        f"[dim]Dry streak: {streak}d[/]"
    )


def _tasks_body() -> str:
    due = tasks_mod.due_today()
    open_count = len(tasks_mod.list_tasks(status="todo"))
    if not due:
        return f"Nothing due today\n[dim]{open_count} open[/]"
    top = due[0]["title"]
    if len(top) > 22:
        top = top[:21] + "…"
    more = f" (+{len(due) - 1})" if len(due) > 1 else ""
    return f"[{PALETTE['alcohol']}]{len(due)} due today{more}[/]\n{top}"


def _journal_body() -> str:
    entries = journal.read_recent(days=7, limit=5)
    if not entries:
        return "No recent entries\n[dim]press j[/]"
    last = entries[0]["title"]
    if len(last) > 22:
        last = last[:21] + "…"
    return f"{len(entries)} in last 7d\n{last}"


def _calendar_body() -> str:
    if not gcal.credentials_present():
        return "Not set up\n[dim]press c[/]"
    items = gcal.agenda(days=7)
    if not items:
        return "Nothing upcoming\n[dim]press c to sync[/]"
    top = items[0]
    label = top["label"]
    if len(label) > 20:
        label = label[:19] + "…"
    return f"Next: {gcal.format_when(top)}\n{label}"


def _card_body(key: str) -> str:
    if key == "fasting":
        return _fasting_body()
    if key == "alcohol":
        return _alcohol_body()
    if key == "tasks":
        return _tasks_body()
    if key == "journal":
        return _journal_body()
    if key == "calendar":
        return _calendar_body()
    return {
        "settings": "Goals & sync",
    }[key]


class Dashboard(Screen):
    BINDINGS = [
        Binding("f", "fasting", "Fasting"),
        Binding("a", "alcohol", "Alcohol"),
        Binding("t", "tasks", "Tasks"),
        Binding("c", "calendar", "Calendar"),
        Binding("j", "journal", "Journal"),
        Binding("s", "settings", "Settings"),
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
        for key, heading in CARDS:
            color = PALETTE[key]
            widget = Static(
                f"[bold {color}]{heading}[/]\n{_card_body(key)}",
                id=f"card-{key}",
                classes="card",
            )
            widgets.append(widget)
        await cards.mount(*widgets)
        for widget in widgets:
            widget.styles.border = ("solid", PALETTE[widget.id[5:]])

    def on_click(self, event) -> None:
        """Route a click on a dashboard card to its screen, so the app is
        usable by mouse as well as the keyboard bindings."""
        widget = getattr(event, "widget", None)
        while widget is not None:
            widget_id = getattr(widget, "id", None) or ""
            if widget_id.startswith("card-"):
                action = getattr(self, f"action_{widget_id[len('card-'):]}", None)
                if action:
                    action()
                return
            widget = widget.parent

    def action_fasting(self) -> None:
        from screens.fasting import FastingScreen
        self.app.push_screen(FastingScreen())

    def action_alcohol(self) -> None:
        from screens.alcohol import AlcoholScreen
        self.app.push_screen(AlcoholScreen())

    def action_tasks(self) -> None:
        from screens.tasks import TasksScreen
        self.app.push_screen(TasksScreen())

    def action_journal(self) -> None:
        from screens.journal import JournalScreen
        self.app.push_screen(JournalScreen())

    def action_calendar(self) -> None:
        from screens.calendar import CalendarScreen
        self.app.push_screen(CalendarScreen())

    def action_settings(self) -> None:
        from screens.settings import SettingsScreen
        self.app.push_screen(SettingsScreen())
