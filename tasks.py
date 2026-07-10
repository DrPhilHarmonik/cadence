"""Tasks: a self-contained to-do store with due dates, priorities, and status.

Status is one of todo / done / cancelled. Due dates are optional and stored
as ISO strings (date or datetime). `gcal_event_id` links a task to a pushed
Google Calendar event (Phase 6). Time math takes an injectable `now`.
"""
from datetime import datetime, date

import db
import models

PRIORITIES = ["low", "normal", "high"]
DEFAULT_PRIORITY = "normal"
STATUSES = ["todo", "done", "cancelled"]

# For sorting: high first, then normal, then low.
_PRIORITY_RANK = {"high": 0, "normal": 1, "low": 2}


def _now(now: datetime | None) -> datetime:
    return now or datetime.now()


def add_task(
    title: str,
    notes: str = "",
    due_ts: datetime | date | None = None,
    priority: str = DEFAULT_PRIORITY,
) -> int:
    title = title.strip()
    if not title:
        raise ValueError("task title must not be empty")
    if priority not in PRIORITIES:
        raise ValueError(f"unknown priority {priority!r}")
    due = _due_to_str(due_ts)
    with db.get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO tasks (title, notes, due_ts, priority, status, created_at) "
            "VALUES (?,?,?,?, 'todo', ?)",
            (title, notes, due, priority, db.now()),
        )
        return cur.lastrowid


def _due_to_str(due_ts) -> str | None:
    if due_ts is None:
        return None
    if isinstance(due_ts, datetime):
        return models.fmt_ts(due_ts)
    if isinstance(due_ts, date):
        return due_ts.isoformat()
    return str(due_ts)


def get_task(task_id: int) -> dict | None:
    with db.get_conn() as conn:
        row = conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    return dict(row) if row else None


def update_task(task_id: int, **fields) -> None:
    """Update an arbitrary subset of columns. Validates priority/status and
    normalizes a `due_ts` datetime/date to a string."""
    allowed = {"title", "notes", "due_ts", "priority", "status", "gcal_event_id"}
    updates = {}
    for key, value in fields.items():
        if key not in allowed:
            raise ValueError(f"cannot update field {key!r}")
        if key == "priority" and value not in PRIORITIES:
            raise ValueError(f"unknown priority {value!r}")
        if key == "status" and value not in STATUSES:
            raise ValueError(f"unknown status {value!r}")
        if key == "due_ts":
            value = _due_to_str(value)
        updates[key] = value
    if not updates:
        return
    assignments = ", ".join(f"{key}=?" for key in updates)
    params = list(updates.values()) + [task_id]
    with db.get_conn() as conn:
        conn.execute(f"UPDATE tasks SET {assignments} WHERE id=?", params)


def complete_task(task_id: int, when: datetime | None = None) -> None:
    with db.get_conn() as conn:
        conn.execute(
            "UPDATE tasks SET status='done', completed_at=? WHERE id=?",
            (models.fmt_ts(_now(when)), task_id),
        )


def reopen_task(task_id: int) -> None:
    with db.get_conn() as conn:
        conn.execute(
            "UPDATE tasks SET status='todo', completed_at=NULL WHERE id=?", (task_id,)
        )


def cancel_task(task_id: int) -> None:
    with db.get_conn() as conn:
        conn.execute("UPDATE tasks SET status='cancelled' WHERE id=?", (task_id,))


def delete_task(task_id: int) -> None:
    with db.get_conn() as conn:
        conn.execute("DELETE FROM tasks WHERE id=?", (task_id,))


def list_tasks(status: str | None = None, include_done: bool = True) -> list[dict]:
    """Tasks ordered by priority then due date (undated last), newest id as
    tiebreak. `status` filters to one status; `include_done` (when no explicit
    status) drops done/cancelled if False."""
    sql = "SELECT * FROM tasks"
    params: list = []
    if status is not None:
        sql += " WHERE status=?"
        params.append(status)
    elif not include_done:
        sql += " WHERE status='todo'"
    with db.get_conn() as conn:
        rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
    rows.sort(key=_sort_key)
    return rows


def _sort_key(task: dict):
    rank = _PRIORITY_RANK.get(task["priority"], 1)
    # Undated tasks sort after dated ones within the same priority.
    due = task["due_ts"] or "9999-12-31"
    return (rank, due, task["id"])


def due_today(now: datetime | None = None) -> list[dict]:
    """Open (todo) tasks due on or before today — i.e. today's plus overdue."""
    today = _now(now).date()
    result = []
    for task in list_tasks(status="todo"):
        # Bare date strings ("2026-07-09") and full datetimes both parse.
        due = models.parse_ts(task["due_ts"])
        if due is None:
            continue
        if due.date() <= today:
            result.append(task)
    return result


def counts() -> dict[str, int]:
    with db.get_conn() as conn:
        rows = conn.execute(
            "SELECT status, COUNT(*) AS c FROM tasks GROUP BY status"
        ).fetchall()
    return {row["status"]: row["c"] for row in rows}
