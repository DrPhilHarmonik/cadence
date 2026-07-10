"""Settings screen: edit goals and sync preferences stored in the settings
table. Loads current values on mount and writes them back on save."""
from textual.app import ComposeResult
from textual.binding import Binding
from textual.widgets import Header, Footer, Static, Button, Select, Input, Switch, Label
from textual.containers import Container, Horizontal

import db
import fasting
from screens.common import DismissableScreen, PALETTE

COLOR = PALETTE["settings"]


class SettingsScreen(DismissableScreen):
    BINDINGS = [
        Binding("escape", "dismiss_screen", "Back"),
        Binding("ctrl+s", "save", "Save"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Static(f"[bold {COLOR}]Settings[/]  [dim](goals & sync)[/]", id="set-title"),
            Horizontal(Label("Fasting protocol"), Select(
                [(label, label) for label, _ in fasting.PROTOCOLS],
                id="set-protocol", allow_blank=False,
            ), classes="set-row"),
            Horizontal(Label("Fasting target (h)"),
                       Input(id="set-target", type="number"), classes="set-row"),
            Horizontal(Label("Weekly alcohol cap"),
                       Input(id="set-cap", type="number"), classes="set-row"),
            Horizontal(Label("Calendar sync window (days)"),
                       Input(id="set-window", type="number"), classes="set-row"),
            Horizontal(Label("Primary calendar id"),
                       Input(id="set-calendar"), classes="set-row"),
            Horizontal(Label("Auto-log habits to jrnl"),
                       Switch(id="set-autolog"), classes="set-row"),
            Static("", id="set-status-msg"),
            Horizontal(
                Button("Save", id="btn-save", variant="success"),
                classes="action-row",
            ),
            id="settings",
        )
        yield Footer()

    def on_mount(self) -> None:
        s = db.all_settings()
        self.query_one("#set-protocol", Select).value = s["fasting_protocol"]
        self.query_one("#set-target", Input).value = s["fasting_target_hours"]
        self.query_one("#set-cap", Input).value = s["weekly_alcohol_cap"]
        self.query_one("#set-window", Input).value = s["sync_window_days"]
        self.query_one("#set-calendar", Input).value = s["primary_calendar_id"]
        self.query_one("#set-autolog", Switch).value = s["journal_autolog"] == "1"

    def _set_msg(self, text: str) -> None:
        self.query_one("#set-status-msg", Static).update(text)

    def action_save(self) -> None:
        protocol = self.query_one("#set-protocol", Select).value
        target = self.query_one("#set-target", Input).value.strip()
        cap = self.query_one("#set-cap", Input).value.strip()
        window = self.query_one("#set-window", Input).value.strip()
        calendar = self.query_one("#set-calendar", Input).value.strip() or "primary"
        autolog = self.query_one("#set-autolog", Switch).value

        # Validate the numeric fields before writing anything.
        for label, raw, positive in (
            ("Fasting target", target, True),
            ("Weekly alcohol cap", cap, False),
            ("Sync window", window, True),
        ):
            try:
                value = float(raw)
            except ValueError:
                self._set_msg(f"[red]{label} must be a number.[/]")
                return
            if positive and value <= 0:
                self._set_msg(f"[red]{label} must be greater than 0.[/]")
                return
            if not positive and value < 0:
                self._set_msg(f"[red]{label} must not be negative.[/]")
                return

        # If a preset protocol is chosen, keep the target in sync with it.
        if protocol in fasting.PROTOCOL_HOURS:
            target = str(fasting.PROTOCOL_HOURS[protocol])

        db.set_setting("fasting_protocol", protocol)
        db.set_setting("fasting_target_hours", target)
        db.set_setting("weekly_alcohol_cap", cap)
        db.set_setting("sync_window_days", str(int(float(window))))
        db.set_setting("primary_calendar_id", calendar)
        db.set_setting("journal_autolog", "1" if autolog else "0")
        self.query_one("#set-target", Input).value = target
        self._set_msg(f"[{PALETTE['tasks']}]Saved.[/]")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-save":
            self.action_save()
