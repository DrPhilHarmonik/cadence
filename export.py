"""Full-fidelity JSON backup and restore of the Cadence store.

Dumps every table verbatim so a backup round-trips exactly (including gcal
event links and settings). Restore replaces existing data by default.
"""
import json
from pathlib import Path

import db

TABLES = ["fasts", "drinks", "tasks", "cal_events", "settings"]
BACKUP_VERSION = 1


def export_backup(path: str) -> int:
    """Write a JSON backup of all tables. Returns the total row count."""
    data = {"version": BACKUP_VERSION, "tables": {}}
    with db.get_conn() as conn:
        for table in TABLES:
            rows = [dict(r) for r in conn.execute(f"SELECT * FROM {table}").fetchall()]
            data["tables"][table] = rows
    Path(path).expanduser().write_text(json.dumps(data, indent=2))
    return sum(len(rows) for rows in data["tables"].values())


def import_backup(path: str, replace: bool = True) -> dict[str, int]:
    """Load a JSON backup. With replace=True (default) the existing rows in
    each backed-up table are cleared first. Returns per-table restored counts."""
    data = json.loads(Path(path).expanduser().read_text())
    tables = data.get("tables", {})
    counts = {}
    with db.get_conn() as conn:
        if replace:
            for table in TABLES:
                conn.execute(f"DELETE FROM {table}")
        for table in TABLES:
            rows = tables.get(table, [])
            counts[table] = len(rows)
            if not rows:
                continue
            cols = list(rows[0].keys())
            col_list = ", ".join(cols)
            placeholders = ", ".join("?" for _ in cols)
            conn.executemany(
                f"INSERT OR REPLACE INTO {table} ({col_list}) VALUES ({placeholders})",
                [[row.get(col) for col in cols] for row in rows],
            )
    return counts
