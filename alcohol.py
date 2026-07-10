"""Alcohol moderation: log drinks in standard-drink units and track a rolling
7-day total against a weekly cap, plus a dry-day streak.

A "standard drink" is the US definition (~14g pure alcohol ≈ 12oz 5% beer,
5oz 12% wine, 1.5oz spirits). Presets carry a typical std-drink value; the
user can always log a custom amount. All time math takes an injectable `now`
for deterministic tests.
"""
from datetime import datetime, timedelta

import db
import models

# label -> typical standard-drink count. "Custom" carries none (caller
# supplies std_drinks). Ordered for the picker.
DRINK_PRESETS: list[tuple[str, float | None]] = [
    ("Beer (12oz)", 1.0),
    ("Pint (16oz)", 1.3),
    ("Wine (5oz)", 1.0),
    ("Cocktail", 1.5),
    ("Shot (1.5oz)", 1.0),
    ("Custom", None),
]

PRESET_UNITS = {label: units for label, units in DRINK_PRESETS if units is not None}
DEFAULT_KIND = "Beer (12oz)"
ROLLING_DAYS = 7
# Cap the dry-day count so a brand-new store (no drinks ever logged) reports a
# bounded "365+" rather than an unbounded walk back through empty history.
DRY_STREAK_CAP = 365


def _now(now: datetime | None) -> datetime:
    return now or datetime.now()


def std_drinks_for(kind: str, custom_units: float | None = None) -> float:
    """Resolve a drink label to its standard-drink count."""
    units = PRESET_UNITS.get(kind)
    if units is not None:
        return float(units)
    if custom_units is None:
        raise ValueError(f"drink {kind!r} requires an explicit std_drinks value")
    if custom_units <= 0:
        raise ValueError("std_drinks must be positive")
    return float(custom_units)


def log_drink(
    kind: str = DEFAULT_KIND,
    custom_units: float | None = None,
    ts: datetime | None = None,
    notes: str = "",
) -> int:
    units = std_drinks_for(kind, custom_units)
    when = _now(ts)
    with db.get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO drinks (ts, kind, std_drinks, notes, created_at) VALUES (?,?,?,?,?)",
            (models.fmt_ts(when), kind, units, notes, db.now()),
        )
        return cur.lastrowid


def delete_drink(drink_id: int) -> None:
    with db.get_conn() as conn:
        conn.execute("DELETE FROM drinks WHERE id=?", (drink_id,))


def list_drinks(limit: int = 30) -> list[dict]:
    with db.get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM drinks ORDER BY ts DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


def rolling_total(days: int = ROLLING_DAYS, now: datetime | None = None) -> float:
    """Sum of standard drinks within the last `days` (a rolling window ending
    at `now`)."""
    cutoff = _now(now) - timedelta(days=days)
    with db.get_conn() as conn:
        row = conn.execute(
            "SELECT COALESCE(SUM(std_drinks), 0) AS total FROM drinks WHERE ts >= ?",
            (models.fmt_ts(cutoff),),
        ).fetchone()
    return float(row["total"])


def weekly_status(cap: float | None = None, now: datetime | None = None) -> dict:
    """Rolling 7-day total vs the weekly cap (defaults to the stored goal)."""
    if cap is None:
        cap = float(db.get_setting("weekly_alcohol_cap"))
    total = rolling_total(ROLLING_DAYS, now=now)
    remaining = cap - total
    return {
        "total": total,
        "cap": cap,
        "remaining": remaining,
        "over": total > cap,
        "percent": (total / cap * 100) if cap else 0.0,
    }


def _drink_dates(now: datetime | None = None, lookback_days: int = 400) -> set:
    cutoff = _now(now) - timedelta(days=lookback_days)
    dates = set()
    with db.get_conn() as conn:
        rows = conn.execute(
            "SELECT ts FROM drinks WHERE ts >= ?", (models.fmt_ts(cutoff),)
        ).fetchall()
    for row in rows:
        parsed = models.parse_ts(row["ts"])
        if parsed:
            dates.add(parsed.date())
    return dates


def dry_streak(now: datetime | None = None) -> int:
    """Consecutive alcohol-free days counting back from today. A drink logged
    today makes the streak 0."""
    today = _now(now).date()
    drink_dates = _drink_dates(now=now)
    streak = 0
    day = today
    while day not in drink_dates and streak < DRY_STREAK_CAP:
        streak += 1
        day -= timedelta(days=1)
    return streak


def dry_streak_label(now: datetime | None = None) -> str:
    """Dry streak as a display string; the capped value shows as e.g. '365+'."""
    streak = dry_streak(now=now)
    return f"{streak}+" if streak >= DRY_STREAK_CAP else str(streak)
