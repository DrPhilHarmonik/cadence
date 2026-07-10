"""Paths and default settings (goals) for Cadence.

Settings are stored per-key in the SQLite `settings` table (see db.py);
this module owns their defaults and the filesystem locations Cadence uses.
"""
import os
from pathlib import Path

APP_NAME = "cadence"

CONFIG_DIR = Path(os.environ.get("CADENCE_CONFIG_DIR", Path.home() / ".config" / APP_NAME))
DEFAULT_DB_PATH = CONFIG_DIR / "cadence.db"

# Google Calendar OAuth artifacts (Phase 6). credentials.json is supplied by
# the user (Google Cloud OAuth "Desktop" client); token.json is written by us
# after the first successful auth and refreshed automatically thereafter.
CREDENTIALS_PATH = CONFIG_DIR / "credentials.json"
TOKEN_PATH = CONFIG_DIR / "token.json"

GCAL_SCOPES = ["https://www.googleapis.com/auth/calendar"]

# Goal defaults. Any of these can be overridden per-user via the settings
# table; db.get_setting() falls back to these when a key is unset.
DEFAULT_SETTINGS = {
    "fasting_protocol": "16:8",       # label of the default protocol preset
    "fasting_target_hours": "16",     # fasting-window length in hours
    "weekly_alcohol_cap": "7",        # standard drinks per rolling 7 days
    "sync_window_days": "30",         # how far ahead to pull calendar events
    "primary_calendar_id": "primary", # calendar to push fasts/tasks into
    "journal_autolog": "1",           # auto-write habit events to jrnl ("1"/"0")
}
