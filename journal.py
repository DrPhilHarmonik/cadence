"""jrnl integration: write tagged habit events to the user's journal and read
recent entries back.

Writes shell out to `jrnl` (which loads its own config, so we never hardcode
the journal path). Every Cadence entry carries the `@cadence` tag plus a
domain tag (`#fasting`, `#alcohol`, `#task`). Reads use `jrnl --format json`.

Set CADENCE_JOURNAL_DISABLED=1 to make every write/read a no-op — the test
suite does this globally so auto-logging never touches the real journal.
"""
import os
import json
import subprocess
from datetime import date, timedelta

import db
import models

APP_TAG = "@cadence"
FASTING_TAG = "#fasting"
ALCOHOL_TAG = "#alcohol"
TASK_TAG = "#task"

_TIMEOUT = 15


def _disabled() -> bool:
    return os.environ.get("CADENCE_JOURNAL_DISABLED") == "1"


def autolog_enabled() -> bool:
    """Whether habit events are automatically journaled (settings-controlled)."""
    return db.get_setting("journal_autolog", "1") == "1"


def compose_entry(message: str, tags: list[str]) -> str:
    """Join a message with its tags into a single jrnl entry line."""
    tag_str = " ".join(tags)
    return f"{message.strip()} {tag_str}".strip()


def write(text: str, tags: list[str] | None = None) -> dict:
    """Write one entry to jrnl. Always appends @cadence. Returns a result dict
    with `written` (bool), the composed `entry`, and a `reason` when skipped.
    Never raises for the ordinary failure modes (jrnl missing, non-zero exit,
    disabled) — callers treat journaling as best-effort."""
    tags = list(tags or [])
    if APP_TAG not in tags:
        tags.append(APP_TAG)
    entry = compose_entry(text, tags)
    if _disabled():
        return {"written": False, "reason": "disabled", "entry": entry}
    try:
        subprocess.run(["jrnl", entry], check=True, capture_output=True, timeout=_TIMEOUT)
        return {"written": True, "reason": "", "entry": entry}
    except FileNotFoundError:
        return {"written": False, "reason": "jrnl-not-found", "entry": entry}
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        return {"written": False, "reason": f"jrnl-error: {exc}", "entry": entry}


# --- Domain event helpers ---

def log_fast_break(fast: dict, status: dict) -> dict:
    duration = models.fmt_duration(status["elapsed_seconds"])
    outcome = "hit target" if status["complete"] else "ended early"
    message = f"Broke {fast['protocol']} fast after {duration} ({outcome})."
    return write(message, [FASTING_TAG])


def log_drink(drink: dict) -> dict:
    message = f"Logged {drink['kind']} ({drink['std_drinks']:g} std drinks)."
    return write(message, [ALCOHOL_TAG])


def log_task_done(task: dict) -> dict:
    message = f"Completed task: {task['title']}."
    return write(message, [TASK_TAG])


# --- Reading ---

def read_recent(days: int = 7, limit: int = 10) -> list[dict]:
    """Recent journal entries (most recent first) as normalized dicts:
    {date, time, title, tags}. Returns [] if disabled, jrnl is missing, or the
    output can't be parsed."""
    if _disabled():
        return []
    since = (date.today() - timedelta(days=days)).isoformat()
    try:
        proc = subprocess.run(
            ["jrnl", "-from", since, "--format", "json"],
            capture_output=True, text=True, timeout=_TIMEOUT,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return []
    return parse_entries(proc.stdout, limit=limit)


def parse_entries(json_text: str, limit: int = 10) -> list[dict]:
    """Parse `jrnl --format json` output into normalized, newest-first dicts."""
    try:
        data = json.loads(json_text)
    except (json.JSONDecodeError, TypeError):
        return []
    entries = []
    for raw in data.get("entries", []):
        entries.append({
            "date": raw.get("date", ""),
            "time": raw.get("time", ""),
            "title": raw.get("title", ""),
            "tags": raw.get("tags", []),
        })
    entries.sort(key=lambda e: (e["date"], e["time"]), reverse=True)
    return entries[:limit]
