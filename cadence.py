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
        print(f"Synced {count} event(s).")
        return 0

    print(f"Unknown command: {args.command}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(run_cli(build_parser().parse_args()))
