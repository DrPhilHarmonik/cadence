# Cadence

A terminal calendar / task / habit tracker. One dashboard for today at a
glance — Google Calendar agenda, tasks due, current fast, weekly alcohol
standing — with habit events logged back to your `jrnl` journal.

## Features

- **Intermittent fasting** — start/stop fasts against a protocol (16:8, 18:6,
  OMAD, custom); live elapsed/remaining timer and streaks.
- **Alcohol moderation** — log standard drinks, track a rolling 7-day total
  against a weekly cap, and count dry-day streaks.
- **Tasks** — a self-contained to-do list with due dates and priorities.
- **Google Calendar sync** — pull your agenda in; push fasting windows and
  due-dated tasks back out.
- **jrnl integration** — habit events are written to your journal with tags
  (`#fasting`, `#alcohol`, `#task`, `@cadence`); recent entries show on the
  dashboard.

## Install

```sh
pip install -r requirements.txt
ln -s "$PWD/cadence.py" ~/.local/bin/cadence   # already done on this machine
```

## Usage

```sh
cadence          # launch the TUI
```

Data lives in `~/.config/cadence/cadence.db`. Google Calendar needs a one-time
setup (Phase 6): drop a Desktop OAuth client `credentials.json` in
`~/.config/cadence/`, then run `cadence auth`.

## Development

`python -m pytest` runs the suite. See `CLAUDE.md` for conventions and the
TUI visual-pass discipline, and `ROADMAP.md` for the phased build plan.
