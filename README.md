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
cadence                    # launch the TUI (dashboard)
cadence auth               # authorize Google Calendar (browser, one time)
cadence sync [--days N]    # pull upcoming calendar events into the cache
cadence backup out.json    # full JSON backup of the store
cadence restore out.json   # restore (add --merge to keep existing rows)
```

Inside the TUI, the dashboard keys jump to each area: `f` fasting, `a` alcohol,
`t` tasks, `c` calendar, `j` journal, `s` settings. Data lives in
`~/.config/cadence/cadence.db`.

### Google Calendar setup (one time)

1. In Google Cloud Console, create an OAuth **Desktop** client and download
   its `credentials.json`.
2. Put it at `~/.config/cadence/credentials.json`.
3. Run `cadence auth` — a browser opens once; the token is cached and
   refreshed automatically afterward.

Everything except calendar sync works with no Google setup.

### Shell integration (optional)

Cadence writes habit events to `jrnl` automatically (toggle in Settings), so it
already feeds your journal. To fold it into your existing `daystart` / `dayend`
routines, add lines like:

```sh
# in daystart: pull the day's agenda
cadence sync --days 1

# in dayend: snapshot a backup next to your journal
cadence backup "$HOME/.local/share/cadence/backup-$(date +%F).json"
```

## Development

`python -m pytest` runs the suite. See `CLAUDE.md` for conventions and the
TUI visual-pass discipline, and `ROADMAP.md` for the phased build plan.
