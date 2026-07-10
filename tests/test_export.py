from datetime import datetime, date

import pytest

import db
import export
import fasting
import alcohol
import tasks as tasks_mod


@pytest.fixture
def store(monkeypatch, tmp_path):
    monkeypatch.setenv("CADENCE_DB_PATH", str(tmp_path / "cadence.db"))
    db.init_db()


def _seed():
    fid = fasting.start_fast("16:8", start_ts=datetime(2026, 7, 9, 20, 0, 0))
    fasting.end_fast(fid, end_ts=datetime(2026, 7, 10, 12, 0, 0))
    alcohol.log_drink("Cocktail", ts=datetime(2026, 7, 9, 21, 0, 0))
    tasks_mod.add_task("Ship it", due_ts=date(2026, 7, 12), priority="high")
    db.set_setting("weekly_alcohol_cap", "5")


def test_backup_then_restore_roundtrips(store, tmp_path):
    _seed()
    path = tmp_path / "backup.json"
    total = export.export_backup(str(path))
    assert total >= 4  # fast + drink + task + at least one setting

    # Wipe, then restore.
    db.reset_db()
    assert fasting.list_fasts() == []
    counts = export.import_backup(str(path))

    assert counts["fasts"] == 1
    assert counts["drinks"] == 1
    assert counts["tasks"] == 1
    assert fasting.list_fasts()[0]["protocol"] == "16:8"
    assert alcohol.rolling_total(now=datetime(2026, 7, 10, 0, 0, 0)) == 1.5
    assert tasks_mod.list_tasks()[0]["title"] == "Ship it"
    assert db.get_setting("weekly_alcohol_cap") == "5"


def test_restore_merge_keeps_existing(store, tmp_path):
    tasks_mod.add_task("Original")
    path = tmp_path / "b.json"
    export.export_backup(str(path))

    # Add a second task, then merge-restore the (one-task) backup.
    tasks_mod.add_task("Added later")
    export.import_backup(str(path), replace=False)

    titles = {t["title"] for t in tasks_mod.list_tasks()}
    assert titles == {"Original", "Added later"}
