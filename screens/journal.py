"""Journal screen: read-only view of recent `jrnl` entries.

Cadence writes habit events to jrnl (see journal.py); this surfaces the last
several entries so the journal stays the durable record you can glance at
here. Entries are pulled live via `jrnl --format json`.
"""
from textual.app import ComposeResult
from textual.binding import Binding
from textual.widgets import Header, Footer, Static, DataTable

import journal
from screens.common import DismissableScreen, PALETTE

COLOR = PALETTE["journal"]


class JournalScreen(DismissableScreen):
    BINDINGS = [
        Binding("escape", "dismiss_screen", "Back"),
        Binding("r", "reload", "Reload"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        from textual.containers import Container
        yield Container(
            Static(f"[bold {COLOR}]Journal[/]  [dim](recent jrnl entries)[/]", id="jrnl-title"),
            Static("", id="jrnl-status-msg"),
            DataTable(id="jrnl-table"),
            id="journal",
        )
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#jrnl-table", DataTable)
        table.add_columns("Date", "Time", "Entry", "Tags")
        table.cursor_type = "row"
        self.reload()

    def action_reload(self) -> None:
        self.reload()

    def reload(self) -> None:
        table = self.query_one("#jrnl-table", DataTable)
        table.clear()
        entries = journal.read_recent(days=14, limit=25)
        if not entries:
            self.query_one("#jrnl-status-msg", Static).update(
                "[dim]No recent entries (or jrnl is unavailable).[/]"
            )
            return
        self.query_one("#jrnl-status-msg", Static).update(
            f"[dim]{len(entries)} entr{'y' if len(entries) == 1 else 'ies'} "
            f"in the last 14 days[/]"
        )
        for entry in entries:
            title = entry["title"]
            if len(title) > 60:
                title = title[:59] + "…"
            tags = " ".join(entry["tags"]) if entry["tags"] else ""
            table.add_row(entry["date"], entry["time"], title, tags)
