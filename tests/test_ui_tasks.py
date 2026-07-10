import asyncio

import db
import tasks as tasks_mod
from app import CadenceApp


def test_tasks_screen_add_and_complete(monkeypatch, tmp_path):
    monkeypatch.setenv("CADENCE_DB_PATH", str(tmp_path / "cadence.db"))
    db.init_db()

    async def scenario():
        app = CadenceApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await pilot.press("t")             # open Tasks screen
            await pilot.pause()
            assert app.screen.query_one("#tasks")

            app.screen.query_one("#new-title").value = "Buy milk"
            app.screen.action_add()
            await pilot.pause()
            open_tasks = tasks_mod.list_tasks(status="todo")
            assert [t["title"] for t in open_tasks] == ["Buy milk"]

            # Select the row and complete it.
            app.screen.query_one("#task-table").move_cursor(row=0)
            app.screen.action_complete()
            await pilot.pause()
            assert tasks_mod.get_task(open_tasks[0]["id"])["status"] == "done"

    asyncio.run(scenario())


def test_tasks_screen_rejects_bad_due(monkeypatch, tmp_path):
    monkeypatch.setenv("CADENCE_DB_PATH", str(tmp_path / "cadence.db"))
    db.init_db()

    async def scenario():
        app = CadenceApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await pilot.press("t")
            await pilot.pause()
            app.screen.query_one("#new-title").value = "Bad due"
            app.screen.query_one("#new-due").value = "not-a-date"
            app.screen.action_add()
            await pilot.pause()
            assert tasks_mod.list_tasks() == []

    asyncio.run(scenario())