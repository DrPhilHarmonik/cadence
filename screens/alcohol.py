"""Alcohol screen: log drinks and watch the rolling 7-day total vs the cap."""
from textual.app import ComposeResult
from textual.binding import Binding
from textual.widgets import Header, Footer, Static, Button, Select, Input, DataTable
from textual.containers import Container, Horizontal

import alcohol
import journal
import models
from screens.common import DismissableScreen, PALETTE, text_bar

COLOR = PALETTE["alcohol"]


class AlcoholScreen(DismissableScreen):
    BINDINGS = [
        Binding("escape", "dismiss_screen", "Back"),
        Binding("l", "log", "Log drink"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Static(f"[bold {COLOR}]Alcohol Moderation[/]", id="alc-title"),
            Static("", id="alc-summary"),
            Horizontal(
                Select(
                    [(label, label) for label, _ in alcohol.DRINK_PRESETS],
                    value=alcohol.DEFAULT_KIND,
                    id="kind",
                    allow_blank=False,
                ),
                Input(placeholder="units (Custom)", id="custom-units", type="number"),
                Button("Log Drink", id="btn-log", variant="warning"),
                id="alc-actions",
                classes="action-row",
            ),
            Static("", id="alc-status-msg"),
            Static(f"[bold {COLOR}]Recent drinks[/]", id="alc-history-title"),
            DataTable(id="alc-history"),
            id="alcohol",
        )
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#alc-history", DataTable)
        table.add_columns("When", "Drink", "Std")
        table.cursor_type = "row"
        self.refresh_summary()
        self.refresh_history()

    def refresh_summary(self) -> None:
        status = alcohol.weekly_status()
        streak = alcohol.dry_streak_label()
        bar = text_bar(status["percent"], color=COLOR)
        if status["over"]:
            standing = f"[b {PALETTE['alcohol']}]Over cap[/] by {abs(status['remaining']):g}"
        else:
            standing = f"[{PALETTE['tasks']}]{status['remaining']:g} left[/] under cap"
        self.query_one("#alc-summary", Static).update(
            f"Rolling 7 days: [b]{status['total']:g}[/] / {status['cap']:g} std drinks\n"
            f"{bar}\n"
            f"{standing}  ·  [dim]Dry streak: {streak} day(s)[/]"
        )

    def refresh_history(self) -> None:
        table = self.query_one("#alc-history", DataTable)
        table.clear()
        for drink in alcohol.list_drinks(limit=20):
            ts = models.parse_ts(drink["ts"])
            when = ts.strftime("%b %d %H:%M") if ts else "?"
            table.add_row(when, drink["kind"], f"{drink['std_drinks']:g}")

    def _set_msg(self, text: str) -> None:
        self.query_one("#alc-status-msg", Static).update(text)

    def action_log(self) -> None:
        kind = self.query_one("#kind", Select).value
        custom_raw = self.query_one("#custom-units", Input).value.strip()
        custom_units = None
        if kind == "Custom":
            if not custom_raw:
                self._set_msg("[red]Enter standard-drink units for a Custom drink.[/]")
                return
            try:
                custom_units = float(custom_raw)
            except ValueError:
                self._set_msg("[red]Units must be a number.[/]")
                return
        try:
            drink_id = alcohol.log_drink(kind, custom_units=custom_units)
        except ValueError as exc:
            self._set_msg(f"[red]{exc}[/]")
            return
        msg = f"[{PALETTE['tasks']}]Logged {kind}.[/]"
        if journal.autolog_enabled():
            drink = next((d for d in alcohol.list_drinks(limit=1) if d["id"] == drink_id), None)
            if drink and journal.log_drink(drink)["written"]:
                msg += " [dim](journaled)[/]"
        self._set_msg(msg)
        self.refresh_summary()
        self.refresh_history()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-log":
            self.action_log()
