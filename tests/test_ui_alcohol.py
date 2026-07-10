import asyncio

import db
import alcohol
from app import CadenceApp


def test_alcohol_screen_log_flow(monkeypatch, tmp_path):
    monkeypatch.setenv("CADENCE_DB_PATH", str(tmp_path / "cadence.db"))
    db.init_db()

    async def scenario():
        app = CadenceApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await pilot.press("a")            # open Alcohol screen
            await pilot.pause()
            assert app.screen.query_one("#alcohol")

            app.screen.action_log()            # log default Beer
            await pilot.pause()
            assert alcohol.rolling_total() == 1.0

    asyncio.run(scenario())


def test_alcohol_screen_custom_requires_units(monkeypatch, tmp_path):
    monkeypatch.setenv("CADENCE_DB_PATH", str(tmp_path / "cadence.db"))
    db.init_db()

    async def scenario():
        app = CadenceApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await pilot.press("a")
            await pilot.pause()
            from textual.widgets import Select
            app.screen.query_one("#kind", Select).value = "Custom"
            app.screen.action_log()            # no units entered
            await pilot.pause()
            assert alcohol.rolling_total() == 0.0

    asyncio.run(scenario())