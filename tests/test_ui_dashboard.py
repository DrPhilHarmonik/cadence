import asyncio

import db
from app import CadenceApp
from screens.dashboard import CARDS


def test_dashboard_boots_and_shows_cards(monkeypatch, tmp_path):
    monkeypatch.setenv("CADENCE_DB_PATH", str(tmp_path / "cadence.db"))
    db.init_db()

    async def scenario():
        app = CadenceApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            for key, _heading, _body in CARDS:
                assert app.screen.query_one(f"#card-{key}")

    asyncio.run(scenario())
