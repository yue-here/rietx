# WP-2385 — the development workflow on a Windows desktop

Milestone: unscheduled · Status: 🔄 2026-12-17 — claimed by @yue-here
Track: The repo's own process
Depends on: —

## Goal

A maintainer on a Windows desktop can start a session, get a worktree with a working venv,
and run both test suites without failures that come from the platform alone.

## Context

Found on 2026-12-17 on a Windows 11 desktop (Git for Windows 2.35.1, Store Python 3.10 as
`python3`, uv 0.13.17, node 24.18). CI's nightly Windows leg runs the Python suite, so the
library itself is green there; what breaks is what CI never runs on Windows: the `.claude/`
hooks, the GUI's vitest, and one clock assumption the nightly's runner happens to satisfy.

- **The worktree venv is never installed.** `session_start.VENV_FIX` installs into
  `--python .venv/bin/python`. A Windows venv keeps its interpreter at
  `.venv\Scripts\python.exe`, so uv refuses the path, and `WorktreeCreate` leaves an empty
  venv. `uv pip install --python .venv` takes the venv directory on every OS.
- **The SessionStart report crashes.** Hooks print `⚠` and `—`; a piped stdout on Windows is
  cp1252, so `print` raises `UnicodeEncodeError` and the report is replaced by one line.
- **Three GUI test files read files through `new URL(...).pathname`**, which on Windows is
  `/C:/...` and resolves to `C:\C:\...`. `fileURLToPath` is node's supported conversion.
- **`App.test.ts` pins a US date format** while the component formats in the machine's
  locale (`10 Nov 2026, 9:05 am` on an en-GB desktop).
- **`Deadline` reads `time.monotonic`**, whose resolution on Windows before Python 3.13 is the
  15.6 ms system tick, so `Deadline(1e-9)` is not yet expired when read back at once.
- **Live sessions are found with `ps` and `lsof`**, absent on Windows. `live_sessions()`
  returns an empty list, so a tree another session sits in reads `dormant`, an answer nobody
  measured.

The tier of each rule this WP adds: none. It changes tooling and tests, and adds no flag,
threshold or automatic action to the package.

## Non-goals

- Live-session detection *on* Windows. No supported call reads another process's cwd there,
  and Claude Code's `~/.claude/sessions/<pid>.json` records no cwd. This WP makes the probe
  say it could not look.
- Upgrading the machine's Git (2.38+ is needed by `tests/merge_replay.py`'s
  `merge-tree --write-tree`); that is the machine's, not the repo's.
- The parallel-load failures seen once (three `test_examples.py` guide scripts and the
  manual build under `-n auto`), which pass alone; re-measure after the Defender exclusion.

## Tasks

- [x] `VENV_FIX` and the root CLAUDE.md setup line install with `--python .venv`; the venv check reads `Lib/site-packages` and drive-letter paths too
- [x] Hooks write UTF-8 whatever the console's code page
- [x] GUI tests read files through `fileURLToPath` (a jsdom test strips `/@fs/` before a drive letter); `App.test.ts` takes its expected date from the formatter
- [x] `Deadline` reads a clock fine enough for its smallest budget (`Budget` takes `perf_counter`)
- [x] The live-session probe reports "could not look" where `ps` is absent, never `dormant`
- [ ] The browser tests (`tests/*_browser.py`, never run by CI) pass on Windows, or each failure that is the GUI's
  own behaviour there is named for the maintainer: clipboard `\r\n` and `ControlOrMeta` shortcuts done
- [ ] Tests (unit/property; acceptance if this WP carries it) + obs/calc/diff PNGs to `tests/output/` — no refinement is touched, so no PNG
- [ ] Skill: none — nothing here reaches an agent driving rietx

## Acceptance

`npm --prefix gui test` green on Windows; the fast selection on Windows fails nothing a Mac
run passes; a fresh `EnterWorktree` on Windows reports `[dev] venv built`.

## References

- Python 3.13 "What's new": `time.monotonic()` uses the high-resolution performance counter on Windows.
- Node.js `url.fileURLToPath`.

## Handover log

- **2026-12-17** — created. No open WP owns Windows tooling: every Windows row in the index is
  closed (1439, 2036, 2143, 2241).
