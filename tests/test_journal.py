import json
import subprocess

import pytest

import db
import journal


@pytest.fixture
def store(monkeypatch, tmp_path):
    monkeypatch.setenv("CADENCE_DB_PATH", str(tmp_path / "cadence.db"))
    db.init_db()


def test_compose_entry_joins_message_and_tags():
    assert journal.compose_entry("Hello", ["#fasting", "@cadence"]) == "Hello #fasting @cadence"


def test_write_disabled_is_noop_and_reports_entry(store):
    # The autouse conftest fixture keeps CADENCE_JOURNAL_DISABLED=1.
    result = journal.write("Broke fast", ["#fasting"])
    assert result["written"] is False
    assert result["reason"] == "disabled"
    assert result["entry"] == "Broke fast #fasting @cadence"


def test_write_shells_out_with_correct_argv(monkeypatch, store):
    # Exercise the real subprocess path with a mock, so we assert the exact
    # jrnl invocation without touching the user's journal.
    monkeypatch.delenv("CADENCE_JOURNAL_DISABLED", raising=False)
    calls = {}

    def fake_run(argv, **kwargs):
        calls["argv"] = argv
        calls["kwargs"] = kwargs
        return subprocess.CompletedProcess(argv, 0, b"", b"")

    monkeypatch.setattr(subprocess, "run", fake_run)
    result = journal.write("Logged Beer (12oz) (1 std drinks).", ["#alcohol"])

    assert result["written"] is True
    assert calls["argv"] == ["jrnl", "Logged Beer (12oz) (1 std drinks). #alcohol @cadence"]
    assert calls["kwargs"]["check"] is True


def test_write_handles_missing_jrnl(monkeypatch, store):
    monkeypatch.delenv("CADENCE_JOURNAL_DISABLED", raising=False)

    def boom(*a, **k):
        raise FileNotFoundError()

    monkeypatch.setattr(subprocess, "run", boom)
    result = journal.write("x", ["#task"])
    assert result["written"] is False
    assert result["reason"] == "jrnl-not-found"


def test_domain_helpers_build_expected_entries(monkeypatch, store):
    monkeypatch.delenv("CADENCE_JOURNAL_DISABLED", raising=False)
    captured = []
    monkeypatch.setattr(
        subprocess, "run",
        lambda argv, **k: captured.append(argv) or subprocess.CompletedProcess(argv, 0, b"", b""),
    )

    journal.log_fast_break(
        {"protocol": "16:8"}, {"elapsed_seconds": 16.5 * 3600, "complete": True}
    )
    journal.log_drink({"kind": "Cocktail", "std_drinks": 1.5})
    journal.log_task_done({"title": "Ship it"})

    entries = [c[1] for c in captured]
    assert entries[0] == "Broke 16:8 fast after 16h 30m (hit target). #fasting @cadence"
    assert entries[1] == "Logged Cocktail (1.5 std drinks). #alcohol @cadence"
    assert entries[2] == "Completed task: Ship it. #task @cadence"


def test_parse_entries_normalizes_and_sorts_newest_first():
    payload = json.dumps({
        "entries": [
            {"date": "2026-07-08", "time": "09:00", "title": "Older", "tags": ["#task"]},
            {"date": "2026-07-09", "time": "20:15", "title": "Newer", "tags": ["#fasting"]},
        ]
    })
    parsed = journal.parse_entries(payload)
    assert [e["title"] for e in parsed] == ["Newer", "Older"]
    assert parsed[0]["tags"] == ["#fasting"]


def test_parse_entries_bad_json_returns_empty():
    assert journal.parse_entries("not json") == []
    assert journal.parse_entries("") == []
