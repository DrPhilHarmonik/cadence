from datetime import datetime, timedelta

import pytest

import db
import alcohol


@pytest.fixture
def store(monkeypatch, tmp_path):
    monkeypatch.setenv("CADENCE_DB_PATH", str(tmp_path / "cadence.db"))
    db.init_db()


def test_std_drinks_for_presets_and_custom():
    assert alcohol.std_drinks_for("Wine (5oz)") == 1.0
    assert alcohol.std_drinks_for("Cocktail") == 1.5
    assert alcohol.std_drinks_for("Custom", 2.5) == 2.5
    with pytest.raises(ValueError):
        alcohol.std_drinks_for("Custom")
    with pytest.raises(ValueError):
        alcohol.std_drinks_for("Custom", 0)


def test_rolling_total_respects_window(store):
    now = datetime(2026, 7, 9, 20, 0, 0)
    alcohol.log_drink("Cocktail", ts=now - timedelta(days=1))      # 1.5, in window
    alcohol.log_drink("Beer (12oz)", ts=now - timedelta(days=3))    # 1.0, in window
    alcohol.log_drink("Beer (12oz)", ts=now - timedelta(days=8))    # 1.0, OUT of 7d window
    assert alcohol.rolling_total(7, now=now) == pytest.approx(2.5)


def test_weekly_status_over_and_under_cap(store):
    now = datetime(2026, 7, 9, 20, 0, 0)
    db.set_setting("weekly_alcohol_cap", "3")
    alcohol.log_drink("Cocktail", ts=now - timedelta(hours=2))      # 1.5
    under = alcohol.weekly_status(now=now)
    assert under["total"] == pytest.approx(1.5)
    assert under["cap"] == 3.0
    assert under["remaining"] == pytest.approx(1.5)
    assert under["over"] is False

    alcohol.log_drink("Custom", custom_units=2.0, ts=now - timedelta(hours=1))
    over = alcohol.weekly_status(now=now)
    assert over["total"] == pytest.approx(3.5)
    assert over["over"] is True
    assert over["remaining"] == pytest.approx(-0.5)


def test_dry_streak_counts_back_from_today(store):
    now = datetime(2026, 7, 9, 20, 0, 0)
    # Last drink was Jul 6 -> dry on 9, 8, 7 = 3 days.
    alcohol.log_drink("Beer (12oz)", ts=datetime(2026, 7, 6, 21, 0, 0))
    assert alcohol.dry_streak(now=now) == 3


def test_dry_streak_zero_when_drank_today(store):
    now = datetime(2026, 7, 9, 20, 0, 0)
    alcohol.log_drink("Wine (5oz)", ts=datetime(2026, 7, 9, 12, 0, 0))
    assert alcohol.dry_streak(now=now) == 0


def test_dry_streak_with_empty_history_is_bounded(store):
    now = datetime(2026, 7, 9, 20, 0, 0)
    streak = alcohol.dry_streak(now=now)
    assert streak == alcohol.DRY_STREAK_CAP
    assert alcohol.dry_streak_label(now=now) == f"{alcohol.DRY_STREAK_CAP}+"
