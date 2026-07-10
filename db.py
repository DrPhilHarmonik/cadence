"""SQLite storage for Cadence.

Owns the connection, schema, and the key/value settings table. Domain CRUD
(fasts, drinks, tasks, calendar cache) lives in the respective domain modules
(fasting.py, alcohol.py, tasks.py, gcal.py), all of which go through
get_conn() here. Set CADENCE_DB_PATH to point at a different database (tests
use a tmp path via this env var, mirroring the d_m project's convention).
"""
import sqlite3
import os
from pathlib import Path
from datetime import datetime

import config


def db_path() -> Path:
    configured = os.environ.get("CADENCE_DB_PATH")
    if configured:
        return Path(configured).expanduser()
    return config.DEFAULT_DB_PATH


def set_db_path(path: str) -> None:
    """Switch the active database at runtime."""
    os.environ["CADENCE_DB_PATH"] = str(path)


def get_conn() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS fasts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                start_ts TEXT NOT NULL,
                end_ts TEXT,
                target_hours REAL NOT NULL,
                protocol TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                gcal_event_id TEXT,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS drinks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                kind TEXT NOT NULL DEFAULT '',
                std_drinks REAL NOT NULL DEFAULT 1,
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                notes TEXT NOT NULL DEFAULT '',
                due_ts TEXT,
                priority TEXT NOT NULL DEFAULT 'normal',
                status TEXT NOT NULL DEFAULT 'todo',
                gcal_event_id TEXT,
                created_at TEXT NOT NULL,
                completed_at TEXT
            );
            CREATE TABLE IF NOT EXISTS cal_events (
                gcal_id TEXT PRIMARY KEY,
                calendar_id TEXT NOT NULL DEFAULT 'primary',
                summary TEXT NOT NULL DEFAULT '',
                start_ts TEXT,
                end_ts TEXT,
                all_day INTEGER NOT NULL DEFAULT 0,
                synced_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_fasts_start ON fasts(start_ts);
            CREATE INDEX IF NOT EXISTS idx_drinks_ts ON drinks(ts);
            CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
            CREATE INDEX IF NOT EXISTS idx_tasks_due ON tasks(due_ts);
            CREATE INDEX IF NOT EXISTS idx_cal_start ON cal_events(start_ts);
        """)


def reset_db() -> None:
    with get_conn() as conn:
        for table in ("fasts", "drinks", "tasks", "cal_events", "settings"):
            conn.execute(f"DELETE FROM {table}")


def now() -> str:
    """Local, naive, second-resolution ISO timestamp (matches d_m)."""
    return datetime.now().isoformat(timespec="seconds")


# --- Settings (goals) ---

def get_setting(key: str, default: str | None = None) -> str | None:
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    if row is not None:
        return row["value"]
    if default is not None:
        return default
    return config.DEFAULT_SETTINGS.get(key)


def set_setting(key: str, value: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, str(value)),
        )


def all_settings() -> dict[str, str]:
    """Effective settings: defaults overlaid with any stored overrides."""
    merged = dict(config.DEFAULT_SETTINGS)
    with get_conn() as conn:
        for row in conn.execute("SELECT key, value FROM settings").fetchall():
            merged[row["key"]] = row["value"]
    return merged
