"""Google Calendar sync: OAuth, pull events into the local cache, and push
fasts / tasks out as events.

Auth uses our own OAuth flow (google-auth-oauthlib). The user supplies a
Desktop OAuth client at config.CREDENTIALS_PATH; we cache the token at
config.TOKEN_PATH and refresh it automatically.

The pull/push functions accept an optional `service` (a googleapiclient
Calendar resource). When omitted they build a real one; tests inject a fake,
so all the caching and event-body logic is exercised without any network.
"""
import json
from datetime import datetime, timedelta, timezone

import db
import models
import config
import tasks as tasks_mod


def explain_api_error(exc: Exception) -> str:
    """Turn a Google API error into a short, actionable message. Recognizes the
    common 'API not enabled' case and points at the enable page."""
    try:
        from googleapiclient.errors import HttpError
    except ImportError:
        return str(exc)
    if not isinstance(exc, HttpError):
        return str(exc)
    status = getattr(exc, "status_code", None) or getattr(getattr(exc, "resp", None), "status", "")
    message, reason = str(exc), ""
    try:
        data = json.loads(exc.content.decode())
        error = data.get("error", {})
        message = error.get("message", message)
        errors = error.get("errors") or []
        if errors:
            reason = errors[0].get("reason", "")
    except (ValueError, AttributeError):
        pass
    if reason == "accessNotConfigured":
        return (
            "the Google Calendar API isn't enabled for this project. Enable it at "
            "https://console.cloud.google.com/apis/library/calendar-json.googleapis.com "
            "then retry (it can take a minute to propagate)."
        )
    if status in (401, 403) and reason in ("authError", "unauthorized"):
        return "authorization expired or was revoked. Run `cadence auth` again."
    return f"{status} {reason}: {message}".strip(": ").strip()


# --- Auth ---

def _save_token(creds) -> None:
    config.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    config.TOKEN_PATH.write_text(creds.to_json())


def load_credentials():
    """Return valid cached credentials (refreshing if needed), or None.

    A missing, malformed, or unrefreshable token file is treated as simply
    'not authorized' rather than an error, so a corrupt token can never brick
    the Calendar screen — the user just re-runs `cadence auth`."""
    if not config.TOKEN_PATH.exists():
        return None
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from google.auth.exceptions import GoogleAuthError

    try:
        creds = Credentials.from_authorized_user_file(str(config.TOKEN_PATH), config.GCAL_SCOPES)
    except (ValueError, KeyError, OSError):
        return None
    if creds and creds.valid:
        return creds
    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
        except GoogleAuthError:
            return None
        _save_token(creds)
        return creds
    return None


def authenticate(interactive: bool = True):
    """Get usable credentials. If none are cached and interactive is True, run
    the browser OAuth flow (needs config.CREDENTIALS_PATH). Returns creds or
    None (when non-interactive and not yet authorized)."""
    creds = load_credentials()
    if creds:
        return creds
    if not interactive:
        return None
    if not config.CREDENTIALS_PATH.exists():
        raise FileNotFoundError(
            f"Missing {config.CREDENTIALS_PATH}. Create a Google Cloud OAuth "
            f"'Desktop' client and save its credentials.json there."
        )
    from google_auth_oauthlib.flow import InstalledAppFlow

    flow = InstalledAppFlow.from_client_secrets_file(
        str(config.CREDENTIALS_PATH), config.GCAL_SCOPES
    )
    creds = flow.run_local_server(port=0)
    _save_token(creds)
    return creds


def is_authorized() -> bool:
    return load_credentials() is not None


def credentials_present() -> bool:
    """Whether the user has at least dropped in credentials.json."""
    return config.CREDENTIALS_PATH.exists() or config.TOKEN_PATH.exists()


def get_service(creds=None):
    """Build a Calendar API service, or None if not authorized."""
    creds = creds or authenticate(interactive=False)
    if creds is None:
        return None
    from googleapiclient.discovery import build
    return build("calendar", "v3", credentials=creds, cache_discovery=False)


# --- Pull (calendar -> local cache) ---

def _parse_event(raw: dict, calendar_id: str) -> dict | None:
    gcal_id = raw.get("id")
    if not gcal_id:
        return None
    start = raw.get("start", {})
    end = raw.get("end", {})
    all_day = "date" in start
    return {
        "gcal_id": gcal_id,
        "calendar_id": calendar_id,
        "summary": raw.get("summary", "(no title)"),
        "start_ts": start.get("dateTime") or start.get("date"),
        "end_ts": end.get("dateTime") or end.get("date"),
        "all_day": 1 if all_day else 0,
    }


def cache_events(items: list[dict], calendar_id: str) -> int:
    """Replace the cached events for one calendar with the given items. The
    full-window replace keeps the cache in step with the source (dropping
    events that were since deleted/cancelled). Returns the cached count."""
    rows = [r for r in (_parse_event(it, calendar_id) for it in items) if r]
    synced_at = db.now()
    with db.get_conn() as conn:
        conn.execute("DELETE FROM cal_events WHERE calendar_id=?", (calendar_id,))
        conn.executemany(
            "INSERT OR REPLACE INTO cal_events "
            "(gcal_id, calendar_id, summary, start_ts, end_ts, all_day, synced_at) "
            "VALUES (:gcal_id, :calendar_id, :summary, :start_ts, :end_ts, :all_day, :synced_at)",
            [{**r, "synced_at": synced_at} for r in rows],
        )
    return len(rows)


def pull_events(service=None, days: int | None = None, calendar_id: str | None = None,
                now: datetime | None = None) -> int:
    """Pull upcoming events from the calendar into the local cache."""
    calendar_id = calendar_id or db.get_setting("primary_calendar_id")
    if days is None:
        days = int(db.get_setting("sync_window_days"))
    service = service or get_service()
    if service is None:
        raise RuntimeError("Not authorized. Run `cadence auth` first.")
    start = now or datetime.now(timezone.utc)
    time_min = start.isoformat()
    time_max = (start + timedelta(days=days)).isoformat()

    items: list[dict] = []
    page_token = None
    while True:
        resp = service.events().list(
            calendarId=calendar_id, timeMin=time_min, timeMax=time_max,
            singleEvents=True, orderBy="startTime", pageToken=page_token,
        ).execute()
        items.extend(resp.get("items", []))
        page_token = resp.get("nextPageToken")
        if not page_token:
            break
    return cache_events(items, calendar_id)


def cached_events(limit: int = 100) -> list[dict]:
    with db.get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM cal_events ORDER BY start_ts LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


def last_synced() -> str | None:
    with db.get_conn() as conn:
        row = conn.execute("SELECT MAX(synced_at) AS s FROM cal_events").fetchone()
    return row["s"] if row else None


def agenda(days: int = 7, now: datetime | None = None) -> list[dict]:
    """Merged, time-sorted upcoming agenda: cached calendar events plus open
    tasks that have a due date, out to `days` ahead. Overdue tasks sort first.
    Each item: {kind: 'event'|'task', dt, all_day, label, gcal_id/task_id}."""
    now_dt = now or datetime.now()
    horizon = now_dt.date() + timedelta(days=days)
    items: list[dict] = []
    for event in cached_events(limit=200):
        start = models.parse_ts(event["start_ts"])
        if start is None or start.date() > horizon:
            continue
        items.append({
            "kind": "event", "dt": start, "sort": event["start_ts"],
            "all_day": bool(event["all_day"]), "label": event["summary"],
            "gcal_id": event["gcal_id"],
        })
    for task in tasks_mod.list_tasks(status="todo"):
        due = models.parse_ts(task["due_ts"])
        if due is None or due.date() > horizon:
            continue
        items.append({
            "kind": "task", "dt": due, "sort": task["due_ts"],
            "all_day": True, "label": task["title"], "task_id": task["id"],
        })
    items.sort(key=lambda i: i["sort"])
    return items


def format_when(item: dict) -> str:
    """Short 'when' label for an agenda item."""
    if item["all_day"]:
        return item["dt"].strftime("%b %d")
    return item["dt"].strftime("%b %d %H:%M")


# --- Push (local -> calendar) ---

def event_body_for_task(task: dict) -> dict:
    """All-day event on the task's due date. Raises if the task has no due."""
    due = task.get("due_ts")
    parsed = models.parse_ts(due)
    if parsed is None:
        raise ValueError("task has no due date to schedule")
    day = parsed.date().isoformat()
    return {
        "summary": f"[task] {task['title']}",
        "description": task.get("notes", "") + "\n\n(via Cadence)",
        "start": {"date": day},
        "end": {"date": day},
    }


def event_body_for_fast(fast: dict) -> dict:
    """Timed event spanning the fasting window. Uses offset-aware datetimes so
    Google doesn't require a separate timeZone field."""
    start = models.parse_ts(fast["start_ts"])
    if start is None:
        raise ValueError("fast has no start time")
    end_dt = models.parse_ts(fast["end_ts"]) or (
        start + timedelta(hours=float(fast["target_hours"]))
    )
    return {
        "summary": f"Fasting ({fast['protocol']})",
        "description": "(via Cadence)",
        "start": {"dateTime": start.astimezone().isoformat()},
        "end": {"dateTime": end_dt.astimezone().isoformat()},
    }


def _upsert_event(service, body: dict, existing_id: str | None, calendar_id: str) -> dict:
    events = service.events()
    if existing_id:
        return events.update(calendarId=calendar_id, eventId=existing_id, body=body).execute()
    return events.insert(calendarId=calendar_id, body=body).execute()


def push_task(task: dict, service=None, calendar_id: str | None = None) -> dict:
    """Create or update a calendar event for a task, storing its event id."""
    calendar_id = calendar_id or db.get_setting("primary_calendar_id")
    service = service or get_service()
    if service is None:
        raise RuntimeError("Not authorized. Run `cadence auth` first.")
    body = event_body_for_task(task)
    event = _upsert_event(service, body, task.get("gcal_event_id"), calendar_id)
    if not task.get("gcal_event_id"):
        tasks_mod.update_task(task["id"], gcal_event_id=event["id"])
    return event


def push_fast(fast: dict, service=None, calendar_id: str | None = None) -> dict:
    """Create or update a calendar event for a fasting window, storing its id."""
    calendar_id = calendar_id or db.get_setting("primary_calendar_id")
    service = service or get_service()
    if service is None:
        raise RuntimeError("Not authorized. Run `cadence auth` first.")
    body = event_body_for_fast(fast)
    event = _upsert_event(service, body, fast.get("gcal_event_id"), calendar_id)
    if not fast.get("gcal_event_id"):
        with db.get_conn() as conn:
            conn.execute(
                "UPDATE fasts SET gcal_event_id=? WHERE id=?", (event["id"], fast["id"])
            )
    return event
