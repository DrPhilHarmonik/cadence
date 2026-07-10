# Cadence — Roadmap

Phased build. Each phase ends with a green `pytest` run and, for any screen
change, a TUI visual pass (see CLAUDE.md). Commit per phase.

## Phase 1 — Scaffold ✅

- Project skeleton: `db.py` (schema for fasts / drinks / tasks / cal_events /
  settings + settings CRUD), `config.py`, `models.py`, `cadence.py` entry,
  `CadenceApp` + placeholder Dashboard, `cadence.tcss`.
- `requirements.txt`, `pyproject.toml`, root `conftest.py`, dev screenshot
  helper. Symlinked `~/.local/bin/cadence`.
- Tests: DB/settings, model helpers, dashboard boot. **8/8 passing.**

## Phase 2 — Intermittent fasting ✅

- `fasting.py`: start/stop a fast, elapsed/remaining vs target, protocol
  presets (16:8 / 18:6 / 20:4 / OMAD / custom), completion %, day streak.
- Fasting screen with a live-updating 1s timer + history table; live
  dashboard fast card. **17/17 passing.**

## Phase 3 — Alcohol moderation ✅

- `alcohol.py`: log drinks in standard-drink units (presets + custom), rolling
  7-day total vs weekly cap, dry-day streak, over/under-cap status.
- Alcohol screen + inline log + history; live dashboard alcohol card.
  **25/25 passing.**

## Phase 4 — Tasks ✅

- `tasks.py`: CRUD, due dates, priority, status (todo/done/cancelled),
  priority+due sorting, due-today/overdue query.
- Tasks screen (add + row actions: complete/reopen/cancel/delete, show-done
  toggle, overdue highlighting); dashboard "due today" card. **34/34 passing.**

## Phase 5 — jrnl integration ✅

- `journal.py`: write tagged habit events to `jrnl` (`@cadence` + domain tag),
  read recent entries via `jrnl --format json` (validated against jrnl
  v4.2.1). Auto-logs fast-break / drink-log / task-complete (settings
  toggle `journal_autolog`); Journal screen + dashboard card. Tests globally
  block real jrnl writes via `CADENCE_JOURNAL_DISABLED`. **42/42 passing.**

## Phase 6 — Google Calendar sync ✅

- `gcal.py`: own OAuth (`cadence auth`), pull events into `cal_events` cache
  (paginated, per-calendar replace), push tasks (all-day) / fasts (timed) as
  events with id-based insert-or-update. Corrupt token reads as unauthorized.
- `agenda()` merges cached events + due tasks; Calendar screen (sync / push /
  reload), `cadence sync` CLI, dashboard agenda card. **51/51 passing.**

## Phase 7 — Polish ✅

- Settings screen for goals & sync (protocol, target, cap, window, calendar,
  autolog toggle) with validation; JSON backup/restore (`export.py` +
  `cadence backup`/`restore`); `daystart`/`dayend` hook docs in README (not
  auto-applied); full TUI visual pass across all screens. **55/55 passing.**
