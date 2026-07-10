#!/usr/bin/env python3
"""Cadence - CLI + TUI calendar / task / habit tracker.

With no arguments, launches the TUI. Subcommands provide scriptable access
to the same store (populated across later phases).
"""
import argparse
import os
import sys

# Run from the project dir so the flat modules import regardless of cwd.
os.chdir(os.path.dirname(os.path.abspath(__file__)))

import db


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cadence", description="Calendar / task / habit tracker")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("tui", help="Launch the TUI (default when no command given)")
    sub.add_parser("auth", help="Authorize Google Calendar (opens a browser once)")
    sync = sub.add_parser("sync", help="Pull upcoming Google Calendar events into the local cache")
    sync.add_argument("--days", type=int, default=None, help="Sync window in days")
    backup = sub.add_parser("backup", help="Write a full JSON backup of the store")
    backup.add_argument("path", help="Destination .json file")
    restore = sub.add_parser("restore", help="Restore the store from a JSON backup")
    restore.add_argument("path", help="Backup .json file to load")
    restore.add_argument("--merge", action="store_true",
                         help="Merge into existing data instead of replacing it")
    return parser


def run_cli(args: argparse.Namespace) -> int:
    if args.command in (None, "tui"):
        from app import main
        db.init_db()
        main()
        return 0

    if args.command == "auth":
        import gcal
        try:
            creds = gcal.authenticate(interactive=True)
        except FileNotFoundError as exc:
            print(exc, file=sys.stderr)
            return 1
        print("Authorized." if creds else "Authorization failed.")
        return 0 if creds else 1

    if args.command == "sync":
        import gcal
        db.init_db()
        try:
            count = gcal.pull_events(days=args.days)
        except (RuntimeError, FileNotFoundError) as exc:
            print(exc, file=sys.stderr)
            return 1
        except Exception as exc:  # Google API / network errors -> clean message
            print(f"Sync failed: {gcal.explain_api_error(exc)}", file=sys.stderr)
            return 1
        print(f"Synced {count} event(s).")
        return 0

    if args.command == "backup":
        import export
        db.init_db()
        total = export.export_backup(args.path)
        print(f"Backed up {total} row(s) to {args.path}")
        return 0

    if args.command == "restore":
        import export
        db.init_db()
        try:
            counts = export.import_backup(args.path, replace=not args.merge)
        except (OSError, ValueError) as exc:
            print(f"Restore failed: {exc}", file=sys.stderr)
            return 1
        summary = ", ".join(f"{table}: {n}" for table, n in counts.items())
        print(f"Restored ({summary})")
        return 0

    print(f"Unknown command: {args.command}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(run_cli(build_parser().parse_args()))
