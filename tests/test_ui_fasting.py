import asyncio

import db
import fasting
from app import CadenceApp


def test_fasting_screen_start_and_end_flow(monkeypatch, tmp_path):
    monkeypatch.setenv("CADENCE_DB_PATH", str(tmp_path / "cadence.db"))
    db.init_db()

    async def scenario():
        app = CadenceApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await pilot.press("f")            # open Fasting screen
            await pilot.pause()
            assert app.screen.query_one("#fasting")

            app.screen.action_start()          # start with default 16:8
            await pilot.pause()
            assert fasting.active_fast() is not None

            app.screen.action_end()            # end it
            await pilot.pause()
            assert fasting.active_fast() is None

    asyncio.run(scenario())


def test_fasting_screen_custom_requires_hours(monkeypatch, tmp_path):
    monkeypatch.setenv("CADENCE_DB_PATH", str(tmp_path / "cadence.db"))
    db.init_db()

    async def scenario():
        app = CadenceApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await pilot.press("f")
            await pilot.pause()
            from textual.widgets import Select
            app.screen.query_one("#protocol", Select).value = "Custom"
            app.screen.action_start()          # no hours entered
            await pilot.pause()
            # Nothing started; an error message is shown.
            assert fasting.active_fast() is None

    asyncio.run(scenario())