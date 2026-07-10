# Cadence — project instructions

CLI + TUI calendar / task / habit tracker. Textual TUI over a SQLite store,
with Google Calendar sync and `jrnl` integration. Flat-module layout modeled
on the `d_m` project.

## Layout

- `cadence.py` — argparse CLI entry (symlinked as `~/.local/bin/cadence`);
  runs from its own dir so flat modules import regardless of cwd.
- `app.py` — `CadenceApp(App)`; inits the DB and pushes the Dashboard.
- `db.py` — connection + schema + settings. Set `CADENCE_DB_PATH` to point at
  a different database (tests do this via a tmp path).
- `config.py` — filesystem paths and default settings (goals).
- `models.py` — shared timestamp/duration helpers (naive local ISO strings).
- Domain modules: `fasting.py`, `alcohol.py`, `tasks.py`, `gcal.py`,
  `journal.py`, `export.py` — each owns its own CRUD over `db.get_conn()`.
- `screens/` — Textual screens; `cadence.tcss` — styles.
- `dev/tui_screenshot.py` — SVG→PNG helper for visual passes.

## Testing

- Run `python -m pytest` (or `pytest`; a root `conftest.py` puts the project
  on `sys.path` for both). Report the count, e.g. "8/8 passing".
- Tests point the store at a tmp DB with
  `monkeypatch.setenv("CADENCE_DB_PATH", str(tmp_path / "cadence.db"))`.
- Async UI tests follow the d_m pattern: a sync `test_*` wraps an inner
  `async def scenario()` driven with `app.run_test()` and `asyncio.run(...)`.
  Do NOT add a pytest-asyncio dependency.

## TUI review passes (same discipline as d_m)

Automated tests drive screens via `pilot.press()` / `action_*()`, which
exercises logic but bypasses rendering. Whenever a change touches a screen's
`compose()`/CSS, do a visual pass before calling it done:

1. Boot headless via `app.run_test(size=(120, 40))`, navigate, and
   `app.save_screenshot(".../NN_screen.svg")`.
2. Convert with `from dev.tui_screenshot import svg_to_png; svg_to_png(path)`
   and `Read` the PNG.
3. Check each widget: right type for the value (Select vs Switch vs Input),
   sensible size/placement, label matches behavior. Fix clear bugs; flag
   subjective layout calls rather than silently redesigning.

Known Textual sharp edges to respect (learned in d_m):
- Use `Horizontal`, not `Container`, for side-by-side button rows.
- Every `ListView` needs its own `background`/`border` CSS.
- `remove_children()` / `mount()` must be `await`ed (the method must be
  `async`), or a resume that re-renders raises `DuplicateIds`.

## Integrations

- **jrnl** (v4.2.1): write with `subprocess.run(["jrnl", text])`, tags
  `#fasting #alcohol #task @cadence`; read with `jrnl --format json`. jrnl
  loads its own config; never hardcode the journal path.
- **Google Calendar**: own OAuth flow (`google-auth-oauthlib`). User supplies
  `~/.config/cadence/credentials.json` (Desktop OAuth client); token cached at
  `~/.config/cadence/token.json`. Scope `.../auth/calendar` (read+write).
