import asyncio
from datetime import date

import db
import gcal
import tasks as tasks_mod
from app import CadenceApp


def test_calendar_screen_shows_setup_hint_when_unconfigured(monkeypatch, tmp_path):
    monkeypatch.setenv("CADENCE_DB_PATH", str(tmp_path / "cadence.db"))
    # Point OAuth artifact paths at an empty dir so credentials_present() is False.
    monkeypatch.setenv("CADENCE_CONFIG_DIR", str(tmp_path / "cfg"))
    import importlib
    import config
    importlib.reload(config)
    db.init_db()

    async def scenario():
        app = CadenceApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await pilot.press("c")
            await pilot.pause()
            assert app.screen.query_one("#calendar")
            assert "not set up" in app.screen._status().lower()

    asyncio.run(scenario())
    importlib.reload(config)  # restore default paths for other tests


def test_calendar_agenda_merges_cached_events_and_tasks(monkeypatch, tmp_path):
    monkeypatch.setenv("CADENCE_DB_PATH", str(tmp_path / "cadence.db"))
    db.init_db()
    gcal.cache_events(
        [{"id": "e1", "summary": "Dentist", "start": {"date": "2026-07-10"},
          "end": {"date": "2026-07-11"}}],
        "primary",
    )
    tasks_mod.add_task("File taxes", due_ts=date(2026, 7, 9))

    async def scenario():
        app = CadenceApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await pilot.press("c")
            await pilot.pause()
            table = app.screen.query_one("#cal-table")
            # Both the event and the due task appear, task (Jul 9) before event (Jul 10).
            assert table.row_count == 2

    asyncio.run(scenario())
