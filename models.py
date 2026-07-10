"""Shared constants and datetime helpers used across Cadence domains.

Timestamps are stored as naive local ISO strings (see db.now()). These
helpers centralize parsing/formatting so fasting, alcohol, tasks, and the
calendar cache all agree on the format.
"""
from datetime import datetime, date, timedelta

ISO_SECONDS = "%Y-%m-%dT%H:%M:%S"


def parse_ts(value: str | None) -> datetime | None:
    """Parse a stored ISO timestamp back to a naive datetime, or None."""
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def fmt_ts(dt: datetime) -> str:
    """Format a datetime the way db.now() does (second resolution)."""
    return dt.replace(microsecond=0).isoformat()


def fmt_duration(seconds: float) -> str:
    """Human 'Hh Mm' duration from a raw seconds count (negatives clamp to 0)."""
    seconds = max(0, int(seconds))
    hours, rem = divmod(seconds, 3600)
    minutes = rem // 60
    return f"{hours}h {minutes:02d}m"


def day_bounds(d: date) -> tuple[datetime, datetime]:
    """[start, end) datetimes spanning a single calendar day."""
    start = datetime(d.year, d.month, d.day)
    return start, start + timedelta(days=1)
