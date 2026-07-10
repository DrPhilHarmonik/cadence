"""Fasting screen: start/stop a fast and watch a live timer.

The summary refreshes on a 1s interval so elapsed/remaining tick in real
time while a fast is active.
"""
from textual.app import ComposeResult
from textual.binding import Binding
from textual.widgets import Header, Footer, Static, Button, Select, Input, DataTable
from textual.containers import Container, Horizontal

import fasting
import journal
import models
from screens.common import DismissableScreen, PALETTE, text_bar

COLOR = PALETTE["fasting"]


class FastingScreen(DismissableScreen):
    BINDINGS = [
        Binding("escape", "dismiss_screen", "Back"),
        Binding("s", "start", "Start"),
        Binding("e", "end", "End"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Static(f"[bold {COLOR}]Intermittent Fasting[/]", id="fast-title"),
            Static("", id="fast-summary"),
            Horizontal(
                Select(
                    [(label, label) for label, _ in fasting.PROTOCOLS],
                    value=fasting.DEFAULT_PROTOCOL,
                    id="protocol",
                    allow_blank=False,
                ),
                Input(placeholder="hours (Custom)", id="custom-hours", type="number"),
                Button("Start Fast", id="btn-start", variant="success"),
                Button("End Fast", id="btn-end", variant="warning"),
                id="fast-actions",
                classes="action-row",
            ),
            Static("", id="fast-status-msg"),
            Static(f"[bold {COLOR}]Recent fasts[/]", id="fast-history-title"),
            DataTable(id="fast-history"),
            id="fasting",
        )
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#fast-history", DataTable)
        table.add_columns("Started", "Protocol", "Duration", "Target", "Done")
        table.cursor_type = "row"
        self.refresh_summary()
        self.refresh_history()
        # Live tick for the elapsed/remaining timer.
        self.set_interval(1.0, self.refresh_summary)

    def refresh_summary(self) -> None:
        summary = self.query_one("#fast-summary", Static)
        active = fasting.active_fast()
        streak = fasting.current_streak()
        streak_line = f"\n[dim]Streak: {streak} day(s) hitting target[/]"
        if active is None:
            summary.update(
                f"[dim]No active fast.[/] Pick a protocol and press "
                f"[b]Start[/].{streak_line}"
            )
            return
        status = fasting.fast_status(active)
        elapsed = models.fmt_duration(status["elapsed_seconds"])
        remaining = models.fmt_duration(status["remaining_seconds"])
        bar = text_bar(status["percent"], color=COLOR)
        if status["complete"]:
            tail = f"[b {PALETTE['tasks']}]Target reached[/] (+{models.fmt_duration(status['overtime_seconds'])})"
        else:
            tail = f"{remaining} remaining"
        summary.update(
            f"[b]{active['protocol']}[/]  target {active['target_hours']:g}h\n"
            f"{bar}\n"
            f"Elapsed [b]{elapsed}[/]  ·  {tail}{streak_line}"
        )

    def refresh_history(self) -> None:
        table = self.query_one("#fast-history", DataTable)
        table.clear()
        for fast in fasting.list_fasts(limit=20):
            status = fasting.fast_status(fast)
            start = models.parse_ts(fast["start_ts"])
            started = start.strftime("%b %d %H:%M") if start else "?"
            duration = models.fmt_duration(status["elapsed_seconds"])
            done = "✓" if status["complete"] else ("…" if status["ongoing"] else "✗")
            table.add_row(
                started, fast["protocol"], duration, f"{fast['target_hours']:g}h", done
            )

    def _set_msg(self, text: str) -> None:
        self.query_one("#fast-status-msg", Static).update(text)

    def action_start(self) -> None:
        protocol = self.query_one("#protocol", Select).value
        custom_raw = self.query_one("#custom-hours", Input).value.strip()
        custom_hours = None
        if protocol == "Custom":
            if not custom_raw:
                self._set_msg("[red]Enter a target in hours for a Custom fast.[/]")
                return
            try:
                custom_hours = float(custom_raw)
            except ValueError:
                self._set_msg("[red]Custom hours must be a number.[/]")
                return
        try:
            fasting.start_fast(protocol, custom_hours=custom_hours)
        except ValueError as exc:
            self._set_msg(f"[red]{exc}[/]")
            return
        self._set_msg(f"[{PALETTE['tasks']}]Fast started.[/]")
        self.refresh_summary()
        self.refresh_history()

    def action_end(self) -> None:
        ended = fasting.end_fast()
        if ended is None:
            self._set_msg("[red]No active fast to end.[/]")
            return
        status = fasting.fast_status(ended)
        msg = (
            f"[{PALETTE['tasks']}]Fast ended[/] after "
            f"{models.fmt_duration(status['elapsed_seconds'])}."
        )
        if journal.autolog_enabled():
            result = journal.log_fast_break(ended, status)
            if result["written"]:
                msg += " [dim](journaled)[/]"
        self._set_msg(msg)
        self.refresh_summary()
        self.refresh_history()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-start":
            self.action_start()
        elif event.button.id == "btn-end":
            self.action_end()
