import asyncio

import db
from app import CadenceApp


def test_clicking_a_card_opens_its_screen(monkeypatch, tmp_path):
    monkeypatch.setenv("CADENCE_DB_PATH", str(tmp_path / "cadence.db"))
    db.init_db()

    async def scenario():
        app = CadenceApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await pilot.click("#card-tasks")   # mouse click, not a key binding
            await pilot.pause()
            assert app.screen.query_one("#tasks")

    asyncio.run(scenario())
