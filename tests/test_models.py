from datetime import datetime, date

import models


def test_parse_ts_roundtrip():
    dt = datetime(2026, 7, 9, 8, 30, 0)
    assert models.parse_ts(models.fmt_ts(dt)) == dt


def test_parse_ts_handles_none_and_garbage():
    assert models.parse_ts(None) is None
    assert models.parse_ts("") is None
    assert models.parse_ts("not-a-timestamp") is None


def test_fmt_duration():
    assert models.fmt_duration(0) == "0h 00m"
    assert models.fmt_duration(3600) == "1h 00m"
    assert models.fmt_duration(3600 + 5 * 60) == "1h 05m"
    assert models.fmt_duration(-100) == "0h 00m"


def test_day_bounds_spans_one_day():
    start, end = models.day_bounds(date(2026, 7, 9))
    assert start == datetime(2026, 7, 9, 0, 0, 0)
    assert end == datetime(2026, 7, 10, 0, 0, 0)
    assert (end - start).days == 1
