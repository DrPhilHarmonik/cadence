from datetime import datetime, timedelta

import pytest

import db
import fasting


@pytest.fixture
def store(monkeypatch, tmp_path):
    monkeypatch.setenv("CADENCE_DB_PATH", str(tmp_path / "cadence.db"))
    db.init_db()


def test_target_hours_for_presets_and_custom():
    assert fasting.target_hours_for("16:8") == 16
    assert fasting.target_hours_for("OMAD") == 23
    assert fasting.target_hours_for("Custom", 14) == 14
    with pytest.raises(ValueError):
        fasting.target_hours_for("Custom")  # missing hours
    with pytest.raises(ValueError):
        fasting.target_hours_for("Custom", -3)  # non-positive


def test_start_and_active_and_single_active_guard(store):
    t0 = datetime(2026, 7, 9, 20, 0, 0)
    fid = fasting.start_fast("16:8", start_ts=t0)
    active = fasting.active_fast()
    assert active["id"] == fid
    assert active["target_hours"] == 16
    assert active["protocol"] == "16:8"
    with pytest.raises(ValueError):
        fasting.start_fast("18:6", start_ts=t0 + timedelta(hours=1))


def test_status_progress_and_completion(store):
    t0 = datetime(2026, 7, 9, 20, 0, 0)
    fid = fasting.start_fast("16:8", start_ts=t0)
    fast = fasting.active_fast()

    mid = fasting.fast_status(fast, now=t0 + timedelta(hours=8))
    assert mid["ongoing"] is True
    assert mid["elapsed_seconds"] == 8 * 3600
    assert mid["remaining_seconds"] == 8 * 3600
    assert mid["percent"] == pytest.approx(50.0)
    assert mid["complete"] is False

    done = fasting.fast_status(fast, now=t0 + timedelta(hours=17))
    assert done["complete"] is True
    assert done["remaining_seconds"] == 0
    assert done["percent"] == 100.0
    assert done["overtime_seconds"] == pytest.approx(3600)


def test_end_fast_uses_recorded_end_for_status(store):
    t0 = datetime(2026, 7, 9, 20, 0, 0)
    fasting.start_fast("16:8", start_ts=t0)
    ended = fasting.end_fast(end_ts=t0 + timedelta(hours=16, minutes=30))
    assert ended["end_ts"] is not None
    assert fasting.active_fast() is None
    # Status of a finished fast is frozen at its end, ignoring `now`.
    status = fasting.fast_status(ended, now=t0 + timedelta(days=5))
    assert status["ongoing"] is False
    assert status["elapsed_seconds"] == pytest.approx(16.5 * 3600)
    assert status["complete"] is True


def test_end_fast_with_nothing_active_returns_none(store):
    assert fasting.end_fast() is None


def test_current_streak_counts_consecutive_qualifying_days(store):
    now = datetime(2026, 7, 9, 12, 0, 0)
    # Completed 16h fasts on Jul 6, 7, 8 (each started the prior evening,
    # here simplified to a same-day 16h+ window). Gap before that.
    for day in (6, 7, 8):
        start = datetime(2026, 7, day, 4, 0, 0)
        fid = fasting.start_fast("16:8", start_ts=start)
        fasting.end_fast(fid, end_ts=start + timedelta(hours=16, minutes=1))
    # A fast on Jul 3 that did NOT reach target should not extend the streak.
    fid = fasting.start_fast("16:8", start_ts=datetime(2026, 7, 3, 4, 0, 0))
    fasting.end_fast(fid, end_ts=datetime(2026, 7, 3, 12, 0, 0))  # only 8h

    # Today (Jul 9) has no fast yet, so streak anchors at Jul 8 and runs 8,7,6.
    assert fasting.current_streak(now=now) == 3


def test_current_streak_zero_when_no_completed_fasts(store):
    now = datetime(2026, 7, 9, 12, 0, 0)
    fid = fasting.start_fast("16:8", start_ts=datetime(2026, 7, 8, 20, 0, 0))
    # ongoing, only 16h in but not ended; still counts as complete once past
    # target — so end it short to keep it incomplete.
    fasting.end_fast(fid, end_ts=datetime(2026, 7, 9, 2, 0, 0))  # 6h
    assert fasting.current_streak(now=now) == 0
