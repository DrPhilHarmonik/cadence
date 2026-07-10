"""Tasks screen: add tasks and act on the selected row (complete / reopen /
cancel / delete). The table is keyboard-driven; row-action bindings fire when
the DataTable has focus (they don't interfere with typing in the inputs)."""
from datetime import datetime

from textual.app import ComposeResult
from textual.binding import Binding
from textual.widgets import Header, Footer, Static, Button, Select, Input, DataTable
from textual.containers import Container, Horizontal

import tasks as tasks_mod
import journal
import models
from screens.common import DismissableScreen, PALETTE

COLOR = PALETTE["tasks"]

STATUS_MARK = {"todo": "○", "done": "✓", "cancelled": "✗"}
PRIORITY_MARK = {"high": "↑", "normal": "·", "low": "↓"}


class TasksScreen(DismissableScreen):
    BINDINGS = [
        Binding("escape", "dismiss_screen", "Back"),
        Binding("c", "complete", "Complete"),
        Binding("o", "reopen", "Reopen"),
        Binding("x", "cancel_task", "Cancel"),
        Binding("d", "delete", "Delete"),
        Binding("v", "toggle_done", "Show/hide done"),
    ]

    show_done = False

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Static(f"[bold {COLOR}]Tasks[/]", id="task-title"),
            Horizontal(
                Input(placeholder="New task title", id="new-title"),
                Input(placeholder="Due YYYY-MM-DD (optional)", id="new-due"),
                Select(
                    [(p.capitalize(), p) for p in tasks_mod.PRIORITIES],
                    value=tasks_mod.DEFAULT_PRIORITY,
                    id="new-priority",
                    allow_blank=False,
                ),
                Button("Add", id="btn-add", variant="success"),
                id="task-add-row",
                classes="action-row",
            ),
            Static("", id="task-status-msg"),
            DataTable(id="task-table"),
            id="tasks",
        )
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#task-table", DataTable)
        table.add_columns(" ", "Pri", "Title", "Due", "Status")
        table.cursor_type = "row"
        self.row_task_ids: list[int] = []
        self.refresh_table()

    def refresh_table(self) -> None:
        table = self.query_one("#task-table", DataTable)
        table.clear()
        self.row_task_ids = []
        rows = tasks_mod.list_tasks(include_done=self.show_done)
        today = datetime.now().date()
        for task in rows:
            due = models.parse_ts(task["due_ts"])
            if due is None:
                due_text = "—"
            else:
                overdue = task["status"] == "todo" and due.date() < today
                label = due.strftime("%b %d")
                due_text = f"[red]{label}[/]" if overdue else label
            table.add_row(
                STATUS_MARK.get(task["status"], "?"),
                PRIORITY_MARK.get(task["priority"], "·"),
                task["title"],
                due_text,
                task["status"],
            )
            self.row_task_ids.append(task["id"])

    def _set_msg(self, text: str) -> None:
        self.query_one("#task-status-msg", Static).update(text)

    def _selected_id(self) -> int | None:
        table = self.query_one("#task-table", DataTable)
        if not self.row_task_ids or table.cursor_row is None:
            return None
        if 0 <= table.cursor_row < len(self.row_task_ids):
            return self.row_task_ids[table.cursor_row]
        return None

    # --- add ---

    def action_add(self) -> None:
        title = self.query_one("#new-title", Input).value.strip()
        if not title:
            self._set_msg("[red]Enter a task title.[/]")
            return
        due_raw = self.query_one("#new-due", Input).value.strip()
        due = None
        if due_raw:
            due = models.parse_ts(due_raw)
            if due is None:
                self._set_msg("[red]Due date must be YYYY-MM-DD.[/]")
                return
        priority = self.query_one("#new-priority", Select).value
        tasks_mod.add_task(title, due_ts=due, priority=priority)
        self.query_one("#new-title", Input).value = ""
        self.query_one("#new-due", Input).value = ""
        self._set_msg(f"[{COLOR}]Added.[/]")
        self.refresh_table()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id in ("new-title", "new-due"):
            self.action_add()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-add":
            self.action_add()

    # --- row actions ---

    def _act_on_selected(self, fn, done_msg: str) -> None:
        task_id = self._selected_id()
        if task_id is None:
            self._set_msg("[red]Select a task first.[/]")
            return
        fn(task_id)
        self._set_msg(done_msg)
        self.refresh_table()

    def action_complete(self) -> None:
        task_id = self._selected_id()
        if task_id is None:
            self._set_msg("[red]Select a task first.[/]")
            return
        tasks_mod.complete_task(task_id)
        msg = f"[{COLOR}]Completed.[/]"
        if journal.autolog_enabled():
            task = tasks_mod.get_task(task_id)
            if task and journal.log_task_done(task)["written"]:
                msg += " [dim](journaled)[/]"
        self._set_msg(msg)
        self.refresh_table()

    def action_reopen(self) -> None:
        self._act_on_selected(tasks_mod.reopen_task, "Reopened.")

    def action_cancel_task(self) -> None:
        self._act_on_selected(tasks_mod.cancel_task, "Cancelled.")

    def action_delete(self) -> None:
        self._act_on_selected(tasks_mod.delete_task, "Deleted.")

    def action_toggle_done(self) -> None:
        self.show_done = not self.show_done
        state = "showing" if self.show_done else "hiding"
        self._set_msg(f"[dim]Now {state} done/cancelled.[/]")
        self.refresh_table()
