import db
import config


def test_init_creates_all_tables(monkeypatch, tmp_path):
    monkeypatch.setenv("CADENCE_DB_PATH", str(tmp_path / "cadence.db"))
    db.init_db()
    with db.get_conn() as conn:
        names = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
    assert {"fasts", "drinks", "tasks", "cal_events", "settings"} <= names


def test_settings_default_and_override(monkeypatch, tmp_path):
    monkeypatch.setenv("CADENCE_DB_PATH", str(tmp_path / "cadence.db"))
    db.init_db()

    # Falls back to config defaults when unset.
    assert db.get_setting("weekly_alcohol_cap") == config.DEFAULT_SETTINGS["weekly_alcohol_cap"]
    assert db.get_setting("does_not_exist") is None
    assert db.get_setting("does_not_exist", "fallback") == "fallback"

    db.set_setting("weekly_alcohol_cap", "10")
    assert db.get_setting("weekly_alcohol_cap") == "10"

    # Upsert replaces rather than duplicating.
    db.set_setting("weekly_alcohol_cap", "12")
    assert db.get_setting("weekly_alcohol_cap") == "12"

    merged = db.all_settings()
    assert merged["weekly_alcohol_cap"] == "12"
    assert merged["fasting_protocol"] == config.DEFAULT_SETTINGS["fasting_protocol"]


def test_reset_clears_rows(monkeypatch, tmp_path):
    monkeypatch.setenv("CADENCE_DB_PATH", str(tmp_path / "cadence.db"))
    db.init_db()
    db.set_setting("k", "v")
    db.reset_db()
    assert db.get_setting("k") is None
