"""Present so pytest inserts the project root on sys.path, making the flat
modules (db, fasting, alcohol, ...) importable from tests/ whether invoked
as `pytest` or `python -m pytest`."""
