"""Present so pytest inserts the project root on sys.path, making the flat
modules (db, fasting, alcohol, ...) importable from tests/ whether invoked
as `pytest` or `python -m pytest`."""
import os

import pytest


@pytest.fixture(autouse=True)
def _no_real_journal():
    """Hard stop: no test may shell out to the real `jrnl`. journal.write()
    and journal.read_recent() honor CADENCE_JOURNAL_DISABLED and become
    no-ops, so auto-logging wired into screen actions never touches the
    user's journal. Tests that specifically exercise the jrnl argv unset this
    within their own scope."""
    os.environ["CADENCE_JOURNAL_DISABLED"] = "1"
    yield
    os.environ.pop("CADENCE_JOURNAL_DISABLED", None)
