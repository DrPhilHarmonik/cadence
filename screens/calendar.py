"""Calendar screen: a merged agenda of Google Calendar events and due tasks,
with actions to sync (pull) and push open tasks out as events.

Sync/push shell out to the Google API synchronously; both are guarded so an
unauthorized or offline state shows a helpful message instead of crashing.
"""
from textual.app import ComposeResult
from textual.binding import Binding
from textual.widgets import Header, Footer, Static, DataTable
from textual.containers import Container

import gcal
import db
import tasks as tasks_mod
from screens.common import DismissableScreen, PALETTE

COLOR = PALETTE["calendar"]

KIND_MARK = {"event": "📅", "task": "☑"}


class CalendarScreen(DismissableScreen):
    BINDINGS = [
        Binding("escape", "dismiss_screen", "Back"),
        Binding("y", "sync", "Sync"),
        Binding("p", "push_tasks", "Push tasks"),
        Binding("r", "reload", "Reload"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Static(f"[bold {COLOR}]Calendar[/]  [dim](agenda)[/]", id="cal-title"),
            Static("", id="cal-status-msg"),
            DataTable(id="cal-table"),
            id="calendar",
        )
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#cal-table", DataTable)
        table.add_columns(" ", "When", "Item")
        table.cursor_type = "row"
        self.reload()

    def _status(self) -> str:
        if not gcal.credentials_present():
            return (
                "[yellow]Google Calendar not set up.[/] Drop a Desktop OAuth "
                "credentials.json in ~/.config/cadence/, then run [b]cadence auth[/]."
            )
        if not gcal.is_authorized():
            return "[yellow]Not authorized yet[/] — run [b]cadence auth[/] once."
        synced = gcal.last_synced()
        synced_txt = f"last synced {synced}" if synced else "not synced yet — press [b]y[/]"
        return f"[dim]Authorized · {synced_txt}[/]"

    def reload(self) -> None:
        self.query_one("#cal-status-msg", Static).update(self._status())
        table = self.query_one("#cal-table", DataTable)
        table.clear()
        for item in gcal.agenda(days=int(db.get_setting("sync_window_days"))):
            label = item["label"]
            if len(label) > 60:
                label = label[:59] + "…"
            color = COLOR if item["kind"] == "event" else PALETTE["tasks"]
            table.add_row(
                KIND_MARK.get(item["kind"], "?"),
                gcal.format_when(item),
                f"[{color}]{label}[/]",
            )

    def action_reload(self) -> None:
        self.reload()

    def action_sync(self) -> None:
        try:
            count = gcal.pull_events()
        except FileNotFoundError as exc:
            self.query_one("#cal-status-msg", Static).update(f"[red]{exc}[/]")
            return
        except Exception as exc:  # network / auth / API errors are non-fatal here
            self.query_one("#cal-status-msg", Static).update(
                f"[red]Sync failed: {gcal.explain_api_error(exc)}[/]"
            )
            return
        self.query_one("#cal-status-msg", Static).update(
            f"[{PALETTE['tasks']}]Synced {count} event(s).[/]"
        )
        self.reload()

    def action_push_tasks(self) -> None:
        due_tasks = [t for t in tasks_mod.list_tasks(status="todo") if t["due_ts"]]
        if not due_tasks:
            self.query_one("#cal-status-msg", Static).update(
                "[dim]No due-dated open tasks to push.[/]"
            )
            return
        service = gcal.get_service()
        if service is None:
            self.query_one("#cal-status-msg", Static).update(
                "[yellow]Not authorized — run `cadence auth` first.[/]"
            )
            return
        pushed = 0
        try:
            for task in due_tasks:
                gcal.push_task(task, service=service)
                pushed += 1
        except Exception as exc:
            self.query_one("#cal-status-msg", Static).update(
                f"[red]Pushed {pushed}, then failed: {exc}[/]"
            )
            return
        self.query_one("#cal-status-msg", Static).update(
            f"[{PALETTE['tasks']}]Pushed {pushed} task(s) to the calendar.[/]"
        )
        self.reload()
