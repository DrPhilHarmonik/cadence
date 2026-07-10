import asyncio

import db
from app import CadenceApp


def test_settings_screen_loads_and_saves(monkeypatch, tmp_path):
    monkeypatch.setenv("CADENCE_DB_PATH", str(tmp_path / "cadence.db"))
    db.init_db()

    async def scenario():
        app = CadenceApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await pilot.press("s")             # open Settings
            await pilot.pause()
            assert app.screen.query_one("#settings")

            # Change the weekly cap and autolog, then save.
            app.screen.query_one("#set-cap").value = "9"
            app.screen.query_one("#set-autolog").value = False
            app.screen.action_save()
            await pilot.pause()
            assert db.get_setting("weekly_alcohol_cap") == "9"
            assert db.get_setting("journal_autolog") == "0"

    asyncio.run(scenario())


def test_settings_rejects_bad_number(monkeypatch, tmp_path):
    monkeypatch.setenv("CADENCE_DB_PATH", str(tmp_path / "cadence.db"))
    db.init_db()

    async def scenario():
        app = CadenceApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await pilot.press("s")
            await pilot.pause()
            app.screen.query_one("#set-target").value = "abc"
            app.screen.action_save()
            await pilot.pause()
            # Unchanged from default because validation failed.
            assert db.get_setting("fasting_target_hours") == "16"

    asyncio.run(scenario())
