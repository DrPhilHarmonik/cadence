from datetime import date, datetime, timedelta

import pytest

import db
import gcal
import tasks as tasks_mod
import fasting


@pytest.fixture
def store(monkeypatch, tmp_path):
    monkeypatch.setenv("CADENCE_DB_PATH", str(tmp_path / "cadence.db"))
    db.init_db()


# --- Fake Google Calendar service ---
#
# Mimics service.events().list(...).execute() / insert(...).execute() /
# update(...).execute() enough to drive gcal.py without any network.

class _Req:
    def __init__(self, result):
        self._result = result

    def execute(self):
        return self._result


class FakeEvents:
    def __init__(self, list_pages):
        self._list_pages = list_pages
        self.inserted = []
        self.updated = []
        self._next_id = 1

    def list(self, **kwargs):
        # Serve pages keyed by pageToken (None -> first page).
        page = self._list_pages[kwargs.get("pageToken")]
        return _Req(page)

    def insert(self, calendarId, body):
        event_id = f"evt-{self._next_id}"
        self._next_id += 1
        record = {"calendarId": calendarId, "body": body, "id": event_id}
        self.inserted.append(record)
        return _Req({**body, "id": event_id})

    def update(self, calendarId, eventId, body):
        record = {"calendarId": calendarId, "eventId": eventId, "body": body}
        self.updated.append(record)
        return _Req({**body, "id": eventId})


class FakeService:
    def __init__(self, list_pages=None):
        self._events = FakeEvents(list_pages or {None: {"items": []}})

    def events(self):
        return self._events


def test_load_credentials_tolerates_corrupt_token(monkeypatch, tmp_path):
    # A malformed token file must read as "not authorized", not raise.
    import importlib
    import config
    monkeypatch.setenv("CADENCE_CONFIG_DIR", str(tmp_path / "cfg"))
    importlib.reload(config)
    config.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    config.TOKEN_PATH.write_text("{}")  # missing required OAuth fields
    try:
        assert gcal.load_credentials() is None
        assert gcal.is_authorized() is False
        assert gcal.credentials_present() is True
    finally:
        importlib.reload(config)


def test_parse_event_timed_and_all_day():
    timed = gcal._parse_event(
        {"id": "a", "summary": "Sync", "start": {"dateTime": "2026-07-09T20:00:00-07:00"},
         "end": {"dateTime": "2026-07-09T21:00:00-07:00"}}, "primary")
    assert timed["all_day"] == 0
    assert timed["start_ts"] == "2026-07-09T20:00:00-07:00"

    allday = gcal._parse_event(
        {"id": "b", "summary": "Holiday", "start": {"date": "2026-07-10"},
         "end": {"date": "2026-07-11"}}, "primary")
    assert allday["all_day"] == 1
    assert allday["start_ts"] == "2026-07-10"

    assert gcal._parse_event({"summary": "no id"}, "primary") is None


def test_cache_events_replaces_per_calendar(store):
    first = [{"id": "x", "summary": "One", "start": {"date": "2026-07-09"}, "end": {"date": "2026-07-10"}}]
    assert gcal.cache_events(first, "primary") == 1
    assert len(gcal.cached_events()) == 1

    # A later pull with a different set replaces the calendar's cache.
    second = [
        {"id": "y", "summary": "Two", "start": {"date": "2026-07-11"}, "end": {"date": "2026-07-12"}},
        {"id": "z", "summary": "Three", "start": {"date": "2026-07-12"}, "end": {"date": "2026-07-13"}},
    ]
    assert gcal.cache_events(second, "primary") == 2
    summaries = {e["summary"] for e in gcal.cached_events()}
    assert summaries == {"Two", "Three"}


def test_pull_events_paginates_and_caches(store):
    pages = {
        None: {"items": [{"id": "1", "summary": "A", "start": {"date": "2026-07-09"}, "end": {"date": "2026-07-10"}}],
               "nextPageToken": "p2"},
        "p2": {"items": [{"id": "2", "summary": "B", "start": {"date": "2026-07-10"}, "end": {"date": "2026-07-11"}}]},
    }
    service = FakeService(pages)
    count = gcal.pull_events(service=service, days=30, calendar_id="primary",
                             now=datetime(2026, 7, 9, tzinfo=None).replace().astimezone())
    assert count == 2
    assert {e["gcal_id"] for e in gcal.cached_events()} == {"1", "2"}


def test_event_body_for_task_all_day(store):
    tid = tasks_mod.add_task("Pay rent", due_ts=date(2026, 7, 15))
    body = gcal.event_body_for_task(tasks_mod.get_task(tid))
    assert body["start"] == {"date": "2026-07-15"}
    assert body["end"] == {"date": "2026-07-15"}
    assert body["summary"] == "[task] Pay rent"

    undated = tasks_mod.get_task(tasks_mod.add_task("no due"))
    with pytest.raises(ValueError):
        gcal.event_body_for_task(undated)


def test_push_task_inserts_then_updates_and_stores_id(store):
    tid = tasks_mod.add_task("Pay rent", due_ts=date(2026, 7, 15))
    service = FakeService()

    gcal.push_task(tasks_mod.get_task(tid), service=service, calendar_id="primary")
    stored = tasks_mod.get_task(tid)
    assert stored["gcal_event_id"] == "evt-1"
    assert len(service.events().inserted) == 1

    # Pushing again updates the existing event rather than inserting a new one.
    gcal.push_task(stored, service=service, calendar_id="primary")
    assert len(service.events().inserted) == 1
    assert service.events().updated[0]["eventId"] == "evt-1"


def test_push_fast_builds_timed_body_and_stores_id(store):
    fid = fasting.start_fast("16:8", start_ts=datetime(2026, 7, 9, 20, 0, 0))
    fasting.end_fast(fid, end_ts=datetime(2026, 7, 10, 12, 0, 0))
    fast = fasting.list_fasts(limit=1)[0]
    service = FakeService()

    event = gcal.push_fast(fast, service=service, calendar_id="primary")
    body = service.events().inserted[0]["body"]
    assert body["summary"] == "Fasting (16:8)"
    assert "dateTime" in body["start"] and "dateTime" in body["end"]
    # id persisted back onto the fast row
    assert fasting.list_fasts(limit=1)[0]["gcal_event_id"] == event["id"]


def test_explain_api_error_recognizes_api_not_enabled():
    from googleapiclient.errors import HttpError

    class _Resp:
        status = 403
        reason = "Forbidden"

    content = (
        b'{"error": {"code": 403, "message": "Google Calendar API has not been used...",'
        b' "errors": [{"reason": "accessNotConfigured", "domain": "usageLimits"}]}}'
    )
    err = HttpError(_Resp(), content)
    msg = gcal.explain_api_error(err)
    assert "isn't enabled" in msg
    assert "calendar-json.googleapis.com" in msg


def test_explain_api_error_passthrough_for_non_http():
    assert gcal.explain_api_error(ValueError("boom")) == "boom"
