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
    return parser


def run_cli(args: argparse.Namespace) -> int:
    if args.command in (None, "tui"):
        from app import main
        db.init_db()
        main()
        return 0
    # Unknown command: argparse already errored for truly invalid input;
    # this guards any command wired but not yet handled.
    print(f"Unknown command: {args.command}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(run_cli(build_parser().parse_args()))
