"""Intermittent fasting: start/stop fasts and compute status against a target.

A "fast" is a row in the `fasts` table with a start, an optional end (NULL
while ongoing), and a target window length in hours. Only one fast may be
active at a time. All time math takes an injectable `now` so status is
deterministic under test.
"""
from datetime import datetime, timedelta

import db
import models

# label -> fasting-window hours. "Custom" carries no fixed length; the caller
# supplies target_hours. Ordered for display in the protocol picker.
PROTOCOLS: list[tuple[str, float | None]] = [
    ("16:8", 16),
    ("18:6", 18),
    ("20:4", 20),
    ("OMAD", 23),
    ("Custom", None),
]

PROTOCOL_HOURS = {label: hours for label, hours in PROTOCOLS if hours is not None}
DEFAULT_PROTOCOL = "16:8"


def _now(now: datetime | None) -> datetime:
    return now or datetime.now()


def target_hours_for(protocol: str, custom_hours: float | None = None) -> float:
    """Resolve a protocol label to its window length in hours.

    "Custom" (or any unknown label) requires custom_hours; presets ignore it.
    """
    hours = PROTOCOL_HOURS.get(protocol)
    if hours is not None:
        return float(hours)
    if custom_hours is None:
        raise ValueError(f"protocol {protocol!r} requires an explicit target_hours")
    if custom_hours <= 0:
        raise ValueError("target_hours must be positive")
    return float(custom_hours)


def active_fast() -> dict | None:
    """The currently ongoing fast (end_ts IS NULL), or None."""
    with db.get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM fasts WHERE end_ts IS NULL ORDER BY start_ts DESC LIMIT 1"
        ).fetchone()
    return dict(row) if row else None


def start_fast(
    protocol: str = DEFAULT_PROTOCOL,
    custom_hours: float | None = None,
    start_ts: datetime | None = None,
    notes: str = "",
) -> int:
    """Begin a fast. Raises if one is already active."""
    if active_fast() is not None:
        raise ValueError("a fast is already active; end it before starting another")
    target = target_hours_for(protocol, custom_hours)
    start = _now(start_ts)
    with db.get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO fasts (start_ts, end_ts, target_hours, protocol, notes, created_at) "
            "VALUES (?, NULL, ?, ?, ?, ?)",
            (models.fmt_ts(start), target, protocol, notes, db.now()),
        )
        return cur.lastrowid


def end_fast(fast_id: int | None = None, end_ts: datetime | None = None) -> dict | None:
    """End a fast (the active one if fast_id is None). Returns the ended row,
    or None if there was nothing to end."""
    if fast_id is None:
        current = active_fast()
        if current is None:
            return None
        fast_id = current["id"]
    end = _now(end_ts)
    with db.get_conn() as conn:
        conn.execute("UPDATE fasts SET end_ts=? WHERE id=?", (models.fmt_ts(end), fast_id))
        row = conn.execute("SELECT * FROM fasts WHERE id=?", (fast_id,)).fetchone()
    return dict(row) if row else None


def delete_fast(fast_id: int) -> None:
    with db.get_conn() as conn:
        conn.execute("DELETE FROM fasts WHERE id=?", (fast_id,))


def list_fasts(limit: int = 30) -> list[dict]:
    with db.get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM fasts ORDER BY start_ts DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


def fast_status(fast: dict, now: datetime | None = None) -> dict:
    """Progress of a fast against its target.

    For an ongoing fast, elapsed runs to `now`; for a finished one, to its
    recorded end. `complete` means the target window was reached.
    """
    start = models.parse_ts(fast["start_ts"])
    end = models.parse_ts(fast["end_ts"])
    ongoing = end is None
    reference = _now(now) if ongoing else end
    elapsed = max(0.0, (reference - start).total_seconds())
    target_seconds = float(fast["target_hours"]) * 3600
    remaining = max(0.0, target_seconds - elapsed)
    percent = min(100.0, elapsed / target_seconds * 100) if target_seconds else 100.0
    return {
        "ongoing": ongoing,
        "elapsed_seconds": elapsed,
        "remaining_seconds": remaining,
        "target_seconds": target_seconds,
        "percent": percent,
        "complete": elapsed >= target_seconds,
        "overtime_seconds": max(0.0, elapsed - target_seconds),
    }


def current_streak(now: datetime | None = None) -> int:
    """Consecutive days (counting back from today) with at least one fast that
    reached its target. A day with no qualifying fast breaks the streak; if
    today has none yet, the streak still counts through yesterday."""
    today = _now(now).date()
    qualifying_days = set()
    for fast in list_fasts(limit=365):
        status = fast_status(fast, now=now)
        if status["complete"]:
            start = models.parse_ts(fast["start_ts"])
            if start:
                qualifying_days.add(start.date())
    if not qualifying_days:
        return 0
    # Allow the streak to be "current" if today isn't logged yet: anchor at
    # today if today qualifies, otherwise at yesterday.
    anchor = today if today in qualifying_days else today - timedelta(days=1)
    streak = 0
    day = anchor
    while day in qualifying_days:
        streak += 1
        day -= timedelta(days=1)
    return streak
