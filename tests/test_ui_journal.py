import asyncio

import db
from app import CadenceApp


def test_journal_screen_opens_empty_when_disabled(monkeypatch, tmp_path):
    # Journal is globally disabled in tests, so read_recent() returns [] and
    # the screen shows its empty-state message without shelling out.
    monkeypatch.setenv("CADENCE_DB_PATH", str(tmp_path / "cadence.db"))
    db.init_db()

    async def scenario():
        app = CadenceApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await pilot.press("j")
            await pilot.pause()
            assert app.screen.query_one("#journal")
            from textual.widgets import DataTable
            assert app.screen.query_one("#jrnl-table", DataTable).row_count == 0

    asyncio.run(scenario())
