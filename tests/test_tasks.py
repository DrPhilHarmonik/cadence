from datetime import datetime, date, timedelta

import pytest

import db
import tasks


@pytest.fixture
def store(monkeypatch, tmp_path):
    monkeypatch.setenv("CADENCE_DB_PATH", str(tmp_path / "cadence.db"))
    db.init_db()


def test_add_and_get(store):
    tid = tasks.add_task("Write report", notes="Q3", priority="high")
    task = tasks.get_task(tid)
    assert task["title"] == "Write report"
    assert task["priority"] == "high"
    assert task["status"] == "todo"


def test_add_rejects_empty_title_and_bad_priority(store):
    with pytest.raises(ValueError):
        tasks.add_task("   ")
    with pytest.raises(ValueError):
        tasks.add_task("x", priority="urgent")


def test_complete_reopen_cancel(store):
    tid = tasks.add_task("Ship it")
    tasks.complete_task(tid, when=datetime(2026, 7, 9, 10, 0, 0))
    done = tasks.get_task(tid)
    assert done["status"] == "done"
    assert done["completed_at"] is not None

    tasks.reopen_task(tid)
    assert tasks.get_task(tid)["status"] == "todo"
    assert tasks.get_task(tid)["completed_at"] is None

    tasks.cancel_task(tid)
    assert tasks.get_task(tid)["status"] == "cancelled"


def test_update_validates_and_normalizes_due(store):
    tid = tasks.add_task("Plan")
    tasks.update_task(tid, due_ts=date(2026, 7, 15), priority="low", title="Plan v2")
    task = tasks.get_task(tid)
    assert task["due_ts"] == "2026-07-15"
    assert task["priority"] == "low"
    assert task["title"] == "Plan v2"
    with pytest.raises(ValueError):
        tasks.update_task(tid, status="bogus")
    with pytest.raises(ValueError):
        tasks.update_task(tid, unknown_field="x")


def test_list_sorted_by_priority_then_due(store):
    tasks.add_task("low undated", priority="low")
    tasks.add_task("high later", priority="high", due_ts=date(2026, 7, 20))
    tasks.add_task("high sooner", priority="high", due_ts=date(2026, 7, 10))
    titles = [t["title"] for t in tasks.list_tasks()]
    assert titles[:2] == ["high sooner", "high later"]
    assert titles[-1] == "low undated"


def test_list_include_done_toggle(store):
    a = tasks.add_task("open")
    b = tasks.add_task("closed")
    tasks.complete_task(b)
    open_only = [t["title"] for t in tasks.list_tasks(include_done=False)]
    assert open_only == ["open"]
    assert set(t["title"] for t in tasks.list_tasks()) == {"open", "closed"}


def test_due_today_includes_overdue_open_tasks(store):
    now = datetime(2026, 7, 9, 9, 0, 0)
    tasks.add_task("today", due_ts=date(2026, 7, 9))
    tasks.add_task("overdue", due_ts=date(2026, 7, 5))
    tasks.add_task("future", due_ts=date(2026, 7, 20))
    tasks.add_task("undated")
    done = tasks.add_task("done today", due_ts=date(2026, 7, 9))
    tasks.complete_task(done)

    titles = {t["title"] for t in tasks.due_today(now=now)}
    assert titles == {"today", "overdue"}
