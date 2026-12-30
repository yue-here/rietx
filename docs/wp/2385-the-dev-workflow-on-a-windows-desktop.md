# WP-2385 — the development workflow on a Windows desktop

Milestone: unscheduled · Status: 🔄 2026-12-30 — the workflow and both test suites run on Windows, every script writes LF, the remove hook takes a tree from inside it, and a tree with a live session reads held; one desktop-app archive is left to check by hand, and three Windows behaviours of the GUI and `rietx watch` wait to be reconciled with the GUI swap (WP-2378)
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

### Found by the browser tests

Measured 2026-12-18 on the same desktop, serial runs, Chromium 160 headless shell. One was
a defect and is fixed here: `rietx watch`'s events route sent the log's inode as a JSON
number, an NTFS file id passes 2^53, the page echoed a rounded id, and every poll read a
reset from offset 0, so the console never showed a log's newest lines. The rest are the
GUI's own behaviour on Windows. They are visual or unverified, so they wait on the
maintainer, and their tests stay red:

- **The run button widens 8 px on the first edit** (15 rows of `test_gui_layout_browser.py`).
  `.refine { min-width: 19ch }` (`gui/src/panels/ActionBar.svelte`) holds "Refine ⌘⏎" in
  Segoe UI but not "Apply and refine ⌘⏎", so Revert and Apply shift left.
- **The graph title row grows 2 px when Rwp and GoF appear** (`.gtitle` in `App.svelte`):
  Consolas' line box is 19.80 px against the sans title's 18.84 px.
- **Today's page labels the run shortcut ⌘⏎ on Windows** (`ActionBar.svelte`, hard-coded);
  the key handler takes Ctrl+Enter and the /next page already writes Ctrl.
- **The watch list's floor overflows the "run" heading by 1 px** (`test_watch_browser.py`'s
  drag-floor test): the 71ch floor leaves 5ch, enough in Menlo, 0.8 px short in Consolas.
- **The /next chart's noisy-band markers ink 0.476 of the band** against the test's 0.5
  (`test_rxplot_browser.py`): 1-px crosses antialias thinner on Windows.
- **A tab close sends no recovery write** (`test_gui_recovery_browser.py`): `pagehide`
  fires, the keepalive fetch never arrives. Not checked in a headed Chrome.

*2026-12-25: no row above is red any more, in the full Chromium the tests now drive here.*

The tier of each rule this WP adds: none. It changes tooling and tests, and adds no flag,
threshold or automatic action to the package.

### Inherited

None open.

## Non-goals

- Live-session detection *on* Windows. No supported call reads another process's cwd there,
  and Claude Code's `~/.claude/sessions/<pid>.json` records no cwd. This WP makes the probe
  say it could not look. *Superseded in part 2026-12-20:* the session files of Claude Code
  2.1.353 do carry a `cwd`, so detection became a task below; done 2026-12-30.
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
- [x] The browser tests (`tests/*_browser.py`, never run by CI) pass on Windows, or each failure that is the GUI's
  own behaviour there is named for the maintainer: tests now read the clipboard by line, press `ControlOrMeta`, read
  the page's own modifier glyph, date fixture logs apart and pin Menlo metrics only on a Mac; `rietx watch` sends the
  log's inode as a string; the rest is § Found by the browser tests
- [x] The desktop app starts a session on Windows: the two worktree hooks, which the app runs itself through no
  POSIX shell, name their script relative to the root instead of through `$CLAUDE_PROJECT_DIR` (both take the
  exec form since 2026-12-20, task below)
- [x] A parallel run starts one BLAS thread per test worker, as it already does for the compiled kernels: 24
  workers each starting 24 OpenBLAS threads made the fast suite's slowest files run 10-20x their CI time
- [x] Archiving a session on Windows removes its worktree: the remove hook retries for 20 s, and once git has
  dropped its record of a tree under `.claude/worktrees/` it deletes the directory itself. *Superseded in part
  2026-12-20:* in the app it never did. The hook read the tree from the payload's `cwd`, which the app sets to
  the main checkout, so it asked git to remove the main checkout, and git refused
- [x] The worktree hooks work wherever each host starts them (two review findings on PRs #2373 and #2374, both real
  for `WorktreeRemove`): both take the exec form with `${CLAUDE_PROJECT_DIR}`, so a folder inside the tree cannot
  lose the script; the remove hook reads `worktree_path`, moves to the main checkout before deleting, so its own
  process no longer holds the tree on Windows, and does not wait on a parent that started it inside the tree
- [x] The remove hook removes a tree from inside it whichever parent started it there (the 2026-12-20 nightly
  failed two remove-hook tests on Windows): CPython's venv launcher, like Git Bash, keeps the folder it started in
  until the hook exits, so a hook started inside the tree hands what is left to a detached copy of itself, started
  from the main checkout, which retries once those parents have gone
- [x] The jax rows run on Windows: `conftest.py` turns jax's on-disk compilation cache off there, since writing an
  entry overflows the interpreter's stack and kills the process
- [x] Every script in the repository writes LF, not only the six fixed first: the validation page, the deferred API
  list, the release notes, the alarm pin, the Vale vocabulary, the form-factor table and the theme's stylesheet among
  them; the fixture-generator guard now reads every committed script outside `src/`, `examples/` and `docs/wp/`
- [x] Every script a bare `python3` runs keeps LF on Python 3.9, the Mac's own (§ Inherited): eight writes in seven
  scripts write bytes instead of `write_text(newline=)`, which 3.9 lacks. They are the Stop hook's nudge stamp, the
  claim file, the WP index and its merge driver, the issue-review backlog, the GUI build's vendor and build-info
  steps, and the Lite wheel builder's `pyproject.toml` patch. `test_portability.py` fails on syntax, a keyword
  or a module newer than 3.9 in those scripts: `.claude/`, `gui/scripts/`, and any script a committed file says
  to run as `python3 <path>.py`
- [x] Windows sessions read as live or dormant in `wp_claim.py status`, not `unknown`: the scan reads Claude Code's own
  session files, whose `cwd` follows `EnterWorktree` (measured 2026-12-30), and a session it cannot place keeps every
  empty tree at `unknown`
- [x] The slow test that failed only on Windows (`test_distortion_block_machinery.py`, the restarted fit's
  collinearity at seed 16) passes there: Mike's PR #2527 dropped that number, which rounding alone moves, and kept
  the test's exact assertion
- [ ] The GUI's Windows behaviour (§ Found by the browser tests) is fixed as the maintainer rules, each a visual
  call; the three in today's page close with WP-2378's swap if it deletes that page first. The maintainer ruled 2026-12-18 that all six wait until the GUI swap's session has reconciled them with its own work; none is ruled before then
- [x] The browser rows that failed now and then on this machine pass (2026-12-23): of four causes two were
  the page's, one the test's, and one the port a server was given
- [x] Tests (unit/property; acceptance if this WP carries it) + obs/calc/diff PNGs to `tests/output/` — no refinement is touched, so no PNG
- [x] Skill: none — nothing here reaches an agent driving rietx

## Acceptance

`npm --prefix gui test` green on Windows; the fast selection on Windows fails nothing a Mac
run passes; a fresh `EnterWorktree` on Windows reports `[dev] venv built`.

## References

- Python 3.13 "What's new": `time.monotonic()` uses the high-resolution performance counter on Windows.
- Node.js `url.fileURLToPath`.
- Claude Code hooks reference (code.claude.com/docs/en/hooks, read 2026-12-20): exec and shell form, path
  placeholders, `WorktreeRemove` input.

## Handover log

### 2026-12-30 — a tree with a live session reads held on Windows

`/wp-start` can now say on this Windows desktop which worktrees somebody is sitting in and which are free. Until
today it said "unknown" for every one. The start-of-session report also names another session in the same tree there,
and making a worktree for a WP somebody holds is refused, as on a Mac. Where a running session cannot be placed, no
empty tree is called free, on any platform. The slow test that failed only on Windows is settled too: Mike's
PR #2527 dropped the number it compared, and it passes here. A ghostshift runner did this. PR: #2740, merged the same day as `26e0354e31`. Next: archive one
desktop-app session and check its folder goes, a step no tool here can drive. The GUI's Windows behaviours stay open
(below).

- *Main before this*: `status` answered "unknown", not `dormant`; that false answer went on 2026-12-18.
- *Done*: `.claude/hooks/windows_probe.py` (standard library only) lists the machine's processes through documented
  kernel32 calls and reads `<config dir>/sessions/<pid>.json`, the file Claude Code keeps for each running session. It
  looks in `CLAUDE_CONFIG_DIR` and every `~/.claude*`, since this desktop has three. A file counts only if its
  `procStart` is the live process's creation time. A `claude.exe` with no such file, that is not the desktop app, a
  session's own helper or a Remote Control server with a session, is a session in an unknown folder, and every tree
  not held then reads "unknown: claude pid N is running in a folder this scan cannot read".
- *Siblings fixed*: (1) on macOS and Linux, a session whose folder `lsof` could not give was dropped, so its tree read
  `dormant`; it now counts as unplaced while it still runs. Where `lsof` answers nothing changes. (2) The start hook
  waited for its payload with `select`, which on Windows takes only sockets, so the payload was never read and the
  report was about the folder the hook started in. In the desktop app that is the main checkout. (3) A `git status`
  that gave no answer printed "clean"; it prints "uncommitted changes unknown".
- *Measured* (Windows 11, Claude Code 2.1.358, Store Python 3.10 as `python3`):
  - The open fact of 2026-12-20: an own `claude -p` session in a throwaway repository, its file polled every 0.3 s.
    The `cwd` moved to the worktree on `EnterWorktree`, back on `ExitWorktree`, and the file went at exit.
  - This desktop's six live sessions were all placed, three config directories, 17 `claude.exe` processes.
  - End to end, an own session in a tree `wp9001-x`: `dormant` before, "held by pid" during, `dormant` after. The
    create hook's check refused WP-9001 while it ran. The start hook inside it did not report its own session. With
    its config directory hidden from the scan, the tree read "unknown".
  - Cost: one scan 25-42 ms over 7 runs, two in the start hook. The whole start hook, five runs each, interleaved:
    1.88-1.95 s before, 1.89-2.00 s after, nearly all of it git. `claude agents --json`, the documented listing of
    the same sessions, takes 0.22-0.24 s for one config directory.
  - The slow test, seeds 16, 17, 18 and 39: 4 passed, 51 s (`[dev]`, Python 3.12, Windows 11).
  - Tests (`[dev]`, Python 3.12, Windows 11, `-n 4`): `test_workflow_hooks.py`, `test_portability.py`,
    `test_docs_consistency.py`, and `test_private_terms.py`: 279 passed, 2 skipped. 17 cases added, none slow. Lint as CI runs it: ruff 0, format 0, Vale 0 errors, every delta
    check 0. The fast suite is CI's, dispatched on this branch. No measured number of the package can move, so no
    full suite.
- *Review* (`/code-review high --fix`): four findings, two fixed. A `node.exe` session whose file names no folder
  was dropped; it is kept as unplaced. The refusal's `release` line printed a bare Windows path, which Git Bash
  strips of its backslashes; it is quoted. Declined, both failing towards "unknown": (a) `rg` in a session's Bash
  tool is `claude.exe` too, so a scan taken while one runs says "unknown" once. Its command line looks like a
  session's, and clearing every process below a session would hide a nested one with its own config directory. (b) An idle Remote Control
  server hosting no session reads as unplaced. Only its command line tells, 0.53-0.70 s through PowerShell, and both
  servers here host one.
- *Settled by Claude* under the decision funnel, checked blind by a fresh agent: (1) the session files over `claude agents --json`.
  The checker leaned to the documented command unless it cost more than the start hook's 0.25 s or could not be found
  from the desktop app. Three directories at once took 0.21-0.28 s, the whole budget, and the app installs no
  `claude` command here, so by its own condition the files win. A renamed field would read "unknown". (2)
  `dormant` only when every session is placed, over never or always saying it; the checker agreed. (3) the same rule
  on macOS and Linux, over recording the gap; it agreed, asking for the check that the process still runs, which was in.
- *Not generalised*: a subagent's tree (`agent-<id>`) with no ghostshift claim reads `dormant` while its agent works,
  on every platform, since the agent has no process of its own (WP-2077's limit). A Claude Code run as `node.exe`
  that writes no session file is not seen. A hook that gates a command and finds no git lets the command through by
  design (`worktree_only.py`, `private_terms.py`, `handover_owed.py`), so none was changed.
- *Left alone*: the GUI's and `rietx watch`'s Windows behaviours (§ Found by the browser tests) wait on WP-2378,
  another shift's. That section's note of 2026-12-25 says none of their tests is red any more.

### 2026-12-25 — the browser tests drive the full browser on Windows

Two rows of `test_gui_agent_browser.py` failed on every run here, the page being right. Both put another window in
front and wait for the page to lose the focus. Playwright's default browser is its headless shell, where every page
keeps the focus for good: `document.hasFocus()` stayed true in four orders of the same steps. In the full Chromium
beside it in the cache the focus goes, as on the Mac.

- *The cause.* The tests take their browser from `chromium_path()` in `make_screenshots.py`. It looked only in the
  Mac's and Linux's cache folders, found none, and left the choice to playwright. It now looks in Windows' own, and
  knows the folder newer Linux builds use.
- *Measured.* Each row passed 20 of 20 in the full browser, and both failed in the shell on the same tree and page.
- *Reach.* Every browser test on this desktop now drives the full browser. All 32 files ran once: 391 passed,
  10 skipped (no Firefox here) and 1 failed. The rows § Found by the browser tests lists as red passed. The
  recovery one passes in the shell too. The page was the day's built copy, not rebuilt from this branch, which
  changes nothing under `gui/`.
- *The one failure was the test's.* `test_a_pawley_band_leaves_with_a_pending_hold_and_returns` compares painted
  pixels exactly. In the full browser the first count was 209870 and every later one with the band 210025. With the
  GPU canvas off, all counts agree, so the row now turns it off. It then passed 11 of 11.

Next: the open tasks above, unchanged.

### 2026-12-23 — the browser rows that failed now and then

Browser tests failed now and then on this machine, and CI runs no browser. Two of the causes were the page's:
a user could meet both. Next: the open tasks above, unchanged.

- *The run's words* (`test_gui_refine_browser.py`, three rows; the page). WP-2341 made Refine ticked a fit with
  no stage name, so the slot said "starting" until the server answered, and the hold of half a second (WP-2389)
  counted for that word. The words a test waits for were up for 500 ms less the answer's latency: 465 ms,
  measured 325 to 470. A timer's resolution had no part in it. Two worse effects came with an answer later than
  half a second: the last run's result came back as if it were the new one, and Run plan said "Running" after
  a press on Refine ticked. `Frame.svelte` now keeps what was asked for (`asked`) until the answer. A refusal
  also gives way to a run from elsewhere that ended between two frames, a sibling found by reading.
- *The plan menu's keyboard* (`test_gui_plan_menu_browser.py`; the page). A menu opened before
  `GET /api/plans` had answered put the focus on "Save as new plan…", the plans then arrived above it, and Tab
  led out of the menu. `Menu.svelte` moves the focus to the first row as rows arrive, until the person
  presses something. It is the one menu, so the action bar's plan list has it too.
- *The button's colour* (the test). The pointer rested on Run plan, whose hover is a deeper tint.
- *The port* (the package). This Windows hands out ports 1024 to 15000 (`netsh int ipv4 show dynamicport tcp`;
  the default starts at 49152), and Chrome opens no page on 17 of them. `_http.LocalServer`, the class behind
  `rietx gui`, `watch` and `compare`, passes them over when asked for any free port. The browser tests' own
  servers are that class now, and a test holds them to it. `rietx compare --port 0` printed and opened port 0. A port
  the caller names is kept, refused or not.
- *The layout sweep at 700 px* (`test_gui_layout_browser.py`; the test). It listed a panel's controls before the
  panel's data had arrived, pressed 19 where it wants over 100, and failed. Without a load it still missed 18
  controls of the Report and 5 of the Structure graph. It also pressed a control by its
  place in the list, which moved when more rows arrived. It now does both once the page's requests are answered.
- *Not here*: a nightly that fails on a stale GUI build is PR #2537's.
- *Measured* (Windows 11, Python 3.12, `[dev]` + playwright), failures out of runs. Before, alone: the held
  words 9 of 11, the skipped tick 6 of 11, the colours 9 of 11, the plan menu on nac 2 of 11 and on fap 1 of 10.
  Before, beside a load of two to four busy processes: 4 of 6, 5 of 6, 4 of 5, 2 of 5 and 0 of 5. After: 0 of 10
  alone and 0 of 5 beside the load, for each. Other sessions' suites ran throughout. All the browser files once:
  380 passed, 10 skipped, and the 700 px sweep above, which passes since.
- *Settled by Claude*: the changed words are WP-2389's own, restored, so no new design was brought.


### 2026-12-22 — the detached copy stays (PR #2447)

The question the 2026-12-21 entry left for the maintainer is settled, and no code changed. PR #2447 merges as built:
a hook started inside the tree hands what is left to a detached copy of itself. Main was merged into the branch.
Next: archive one desktop-app session and check its folder goes, the liveness decision, then Mike on seed 16.

- *Settled by Claude* under the documented contract of Claude Code's `WorktreeRemove` hook
  (https://code.claude.com/docs/en/hooks.md): "if the worktree's directory is still there, remove it yourself, because
  Claude Code doesn't fall back to git". The cleanup by the CLI measured on 2026-12-20 is one measurement of
  undocumented behaviour.
- *Blind check*: a decision-check agent first leaned to a test-only fix, since no real `python3` was known to hold the
  folder. One fact moved it to this pick, as a clear call: python.org's install manager ships a `python3` that
  starts the interpreter with `CreateProcess` and waits (python/pymanager `_msbuild.py:279`, `_launch.cpp:109,133`). That
  source was read, not run. The 2026-12-21 checker, which preferred the test-only change, was not shown the
  documented contract.
- *Alternatives*: a test-only fix with the assertion kept, a test-only fix relying on the CLI, or skipping the two tests.

### 2026-12-21 — the remove hook outlasts any parent that started it inside the tree

The 2026-12-20 nightly failed two remove-hook tests on Windows, the first nightly after PR #2422. The cause is
not a timer. CI's venv `python.exe` is CPython's venv launcher, a parent process that keeps the folder it was
started in until the real interpreter exits. A hook started inside the tree makes one attempt only, since no
wait inside it can outlast such a parent, and that attempt failed. The hook now hands what is left to a detached
copy of itself, started from the main checkout, which deletes the folder once the parents have exited. A ghostshift
runner did this. PR: #2447. Next: the maintainer answers the one question below (keep the detached copy, or
revert to a test-only fix). Then the earlier next steps stand: archive one desktop-app session and check its
folder goes, the liveness decision, then Mike on seed 16.

- *Source*: the nightly run 50618335714 (2026-12-20), job "fast suite (Windows)":
  `test_the_remove_hook_as_configured_runs_from_a_folder_inside_the_tree[main]` and `[tree]`, "failed to delete
  …/wp9001: Permission denied". The same run's macOS job failed one timing test,
  `test_report_cost.py::test_the_correlation_listings_run_in_array_time_at_joint_fit_size` (1.03 s against 1.0);
  not this WP's, left alone.
- *Measured* (Windows 11, this desktop, 2026-12-21):
  - CI made its venv with uv 0.14.0 over the runner's python.org CPython 3.13.17 (job log), so its `python.exe`
    is the venv launcher. Locally a stdlib `python -m venv` over uv's CPython 3.13.18 has the same launcher, and
    the two tests fail exactly as on CI (2 failed, 4 passed). This worktree's uv 3.12 venv (a copied
    interpreter), a uv 3.13 venv (uv's own launcher) and the Store `python3` start no holding parent, and pass.
  - A probe started each interpreter in `tree/sub`, its child moving out at once: the stdlib launcher keeps the
    folder (WinError 32, the folder is in use); the other two do not.
  - Fail on purpose: the old hook against the new tests fails the strengthened parent test on every venv
    (folder kept after 30 s) and both CI tests under the launcher. The new test for a `claude -w` run fails
    against the first commit's hook, whose copy ran the tree's own deleted script.
  - End to end: through the Store `python3` under a parent sitting in the tree, the old hook kept the folder for
    40 s and printed "Permission denied"; the new one returned in 0.42 s and the folder was gone at 0.72 s. Under
    a node host that exits as soon as the hook returns (libuv, as the CLI and the app use), with the launcher as
    `python3`, the folder was gone 1.26 s after the start.
  - Tests (`[dev]`, Python 3.12.16, Windows 11): the fast selection through the suite lock, on the first commit,
    1 failed, 19204 passed, 618 skipped, 31 xfailed, 16:10, with my own probes running beside it. The failure,
    `test_gui_watching.py::test_every_route_that_writes_is_refused_and_the_rest_write_nothing`, was a
    `ConnectionAbortedError` under that load; it passes alone (29 s). The second commit touched only the hook and its
    test file, which reran with three neighbours after it: `test_workflow_hooks.py`, `test_portability.py`,
    `test_docs_consistency.py`, `test_private_terms.py`, 252 passed, 2 skipped (`-n 4`), one more than before the
    commit, the one added test. It takes 1.43 s locally, as it waits for a parent and a detached copy. Under the
    stdlib launcher venv the seven remove-hook tests pass (7 passed). Full suite not run: no measured number moves.
- *Done*: `worktree_remove.py`. Started inside the tree, the hook makes one attempt. If the folder stays and git's
  record of it has gone, it starts a detached copy (`--finish`) from the main checkout, with its streams on the
  null device, leaving the host's job where the job allows. The copy runs from the source read at start, since
  under `claude -w` the script is the tree's own and git deletes it. It takes an interpreter outside the tree. It
  only deletes a folder under `.claude/worktrees/` that git no longer lists, for up to 20 s, and stops if git lists
  the path again. A tree outside `.claude/worktrees/` gets no copy and keeps the "still there" message. Tests: the
  parent-held test and the CI pair now wait for the folder to go (a runaway guard of 30 s); one new test runs
  the tree's own copy of the hook.
- *Review* (`/code-review high`, review only, six findings): five fixed in the second commit (the deleted script,
  an interpreter inside the tree, a tree outside `.claude/worktrees/`, the host's job object, a tree made again
  at the same path, which the copy would have force-removed through git). Declined: "a parent holding the tree
  past 20 s defeats the copy", since the 2026-12-20 entry measured the CLI removing a tree from inside it in
  0.4 s, so the CLI holds nothing.
- *Settled by Claude* under the decision funnel, checked blind by a fresh agent:
  (2) the copy fails silently, over a log file nobody reads or a "handed off" line (the 2026-11-21 ruling on
  attention); the checker agreed. (3) finding 6 declined, as above; the checker agreed.
- *Question for the maintainer* (call 1, a judgement difference): the checker leaned the other way. Its pick: change
  only the test, starting the hook with the base interpreter, and stop asserting that the folder goes, because the
  CLI was measured on 2026-12-20 removing the empty folder git left once the hook exited, so no production run on
  record has kept a folder; "nothing is built before a case needs it" (design rule 5). This session's pick: the
  detached copy, because the CLI's cleanup is undocumented and was measured once, at the tree's root and not from
  a folder inside it, and because without the copy a launcher-`python3` user still sees a false "still there"
  message. The copy is two commits on this branch; reverting them and taking the checker's test change is a small
  diff either way.
- *Not generalised*: the in-hook 20 s retry for a hook started outside the tree is unchanged, since a holder there
  is not the hook's parent and a copy would wait no better. The create hook needs nothing: it deletes no folder.

### 2026-12-20 (3rd session) — scripts a bare python3 runs keep LF on Python 3.9

The LF fix of the 2026-12-20 entry broke the Mac. Its `python3` is the system's 3.9.6, and the keyword that fix
used arrived in 3.10. On the Mac the WP index's merge driver fell back to a plain text merge, the GUI build stopped,
and the Stop hook raised. Eight writes in seven scripts now write bytes, which keeps LF on Windows and runs on 3.9.
A new test fails on anything newer than 3.9 in the scripts a bare `python3` runs. Before, no test could see this,
because the venv and CI run 3.11 or later. A ghostshift runner did this. PR: #2433. Next: unchanged from the
entries below. The maintainer decides on the partial liveness probe, then its measurement, then Mike rules on
seed 16.

- *Done*: `write_bytes(text.encode("utf-8"))` at `handover_owed.py:168`, `wp_claim.py:220`, `wp_index.py:467` and
  `:489`, `issue-review/backlog.py:520`, `gui/scripts/vendor.py:114`, `gui/scripts/build_info.py:115` and
  `docs/lite/build_wheels.py:155`. The last one was missing from both earlier lists. `test_portability.py` adds
  `test_a_bare_python3_script_runs_on_macos_own_python` and its can-fail twin. It scans `.claude/`, `gui/scripts/`
  and every script a committed file says to run as `python3 <path>.py`, which today makes 18 scripts. It fails on
  syntax newer than 3.9 (`ast.parse(feature_version=(3, 9))`), on `write_text`/`read_text(newline=)`,
  `zip(strict=)` and `dataclass(slots=, kw_only=)`, and on `import tomllib`. The older script rule's message now
  says that such a script writes bytes.
- *Measured*: under `/usr/bin/python3` 3.9.6 and the worktree venv's 3.12.10 (macOS arm64), each changed write
  ran on a scratch copy. That covered the stamp, the claim file, the index regenerated and merged, vendor with stand-in
  packages, build_info, the backlog for real on issue #920, and the wheel builder's write line. Every file was
  LF and nonempty under both. The regenerated index matched the committed one byte for byte, and build-info was
  identical across the two versions. The old spelling under 3.9 raises `TypeError: write_text() got an
  unexpected keyword argument 'newline'`. All 18 scripts load under 3.9 (`runpy`, module level). Fast
  selection, `[dev]`, `-n auto`, through the suite lock, after it waited 361 s for another suite: 2 failed,
  19032 passed, 589 skipped, 31 xfailed, 12:42. Both failures are `test_gui_dist.py`'s freshness tests. They
  fail because `gui/scripts/` feeds the dist's source hash, and CI skips them (`RIETX_STALE_DIST=skip`) since
  main rebuilds the dist after a merge. Added tests: 1.10 s and 1.02 s. Lint as CI runs it: ruff 0, format 0,
  Vale 0 errors, every delta check 0. `tests.reader_output`: exit 0, unchanged.
- *Review* (`/code-review high --fix`): no finding.
- *Settled by Claude* under the decision funnel, checked blind by a fresh agent: (1) bytes over an
  `open(..., newline="\n")` handle or a helper, since a hook must stay stdlib-only and one line suffices; (2) a
  derived scope over two fixed trees, since the wheel builder is named only in a README and a workflow; (3) the
  syntax, keyword and module checks over the `newline=` check alone, which closes the class rather than the
  instance. The checker leaned this way too. (4) `tools/magnetic_form_factors/` left alone: it needs numpy,
  so it never runs under 3.9. On (5), recording, this session first added a "done" line above the § Inherited
  entry. The checker cited the 2026-11-21 ruling, which says to replace prose before adding it, and that fact
  moved the pick to the checker's: no new line. The ticked task records the fix, and the next `/wp-start`
  deletes the stale entry, with PR #2432's addendum to it in view. Editing that entry here would conflict with
  #2432.
- *Not generalised*: the guard cannot see a PEP 604 union evaluated at run time. All 18 scripts import
  `from __future__ import annotations`, so none evaluates one today. `src/`, `tests/` and `docs/` scripts run
  in the venv (3.11 or later), so their `newline=` stays.

### 2026-12-20 (2nd session) — the worktree hooks work wherever each host starts them

Archiving a session in the desktop app had never removed its worktree, despite the 2026-12-19 entry. The
remove hook read the tree from the wrong payload field, which in the app names the main checkout, so it
asked git to remove the main checkout and git refused. That is fixed, along with the two review findings
this session was sent to check. Both were real for the remove hook. Removing a tree from the terminal on
Windows now takes 0.4 s instead of 21 s, and it also works after the session has moved into a folder inside
the tree. A ghostshift runner did this. PR: #2422. Next: the maintainer archives one desktop-app session and
checks that its folder under `.claude/worktrees/` is gone, which is the one step no tool here could drive.
The earlier next steps stand: the liveness decision, then its measurement, then Mike on seed 16.

- *Source*: a `/code-review` pass aimed by mistake at the merged PRs #2373 and #2374 raised two findings,
  unverified: (1) the worktree hooks name their script relative to the working directory and fail from a
  subfolder; (2) on Windows the remove hook's retry cannot succeed while its own process sits in the tree.
- *Measured* (Windows 11, CLI 2.1.353 through `claude -p` on Haiku, in a throwaway repo under the runner's
  scratch with logging hooks; no rietx tree was touched):
  - `WorktreeCreate` ran from the project root every time, even after the PowerShell tool had moved the
    session into a subfolder. A session started in a subfolder loads no repo-root settings, so no hook runs.
  - `WorktreeRemove` ran in the session's directory: the tree, or `tree/sub` after a PowerShell
    `Set-Location`. Its payload has `worktree_path`, and `cwd` is that same directory. From `tree/sub`, the
    relative command failed ("can't open file", exit 2), and Claude Code kept the tree. So finding 1 is real
    for remove. The repo's cd gate covers the Bash tool only.
  - Shell form from inside the tree: `git worktree remove --force` failed with "Permission denied", even after
    the hook had moved its own process out. Its Git Bash parent still sat in the tree. The old hook spun all
    20 s (21.3 s in all), and then the CLI removed the empty folder git had left. So finding 2 is real.
    Exec form plus the move: removed first time, 0.42 s and 0.38 s, from the tree and from `tree/sub`.
  - The desktop app's code (19.39161.4.0, read from its bundle): both hooks run with the main checkout as
    directory, `CLAUDE_PROJECT_DIR` and payload `cwd`. The remove payload carries `worktree_path`. Shell
    form goes through `cmd.exe /d /s /c`. Exec form substitutes `${CLAUDE_PROJECT_DIR}` in `command` and
    `args` and spawns with no shell, quoting each argument. A node emulation of that spawn removed a tree
    held by another process 1.5 s after the holder exited. An emulated exec-form create printed its path.
  - Tests: `test_workflow_hooks.py`, `test_portability.py`, `test_docs_consistency.py` and
    `test_private_terms.py`: 248 passed, 2 skipped (`[dev]`, Python 3.12.16, `-n 4`). The 7 remove-hook
    tests took 4.6 s together. The new tests fail on the old code: the app-shaped payload (5 failed), the
    inner-folder run on the old settings (2), the inner-folder run without the move ("Permission denied"),
    and the parent-held start without the no-wait rule (20.8 s). Fast selection through the suite lock on
    the first commit (3 tests added there): 18935 passed, 608 skipped, 31 xfailed, 0 failed, 12:54. The
    second commit adds 1 test and touches only `.claude/` and that test file, which reran after it. Lint as
    CI runs it: ruff 0, Vale 0 errors. `tests.reader_output`: exit 0, unchanged.
- *Done*: both worktree hooks take the exec form, `"command": "python3"` with
  `"args": ["${CLAUDE_PROJECT_DIR}/.claude/hooks/…"]`. The remove hook reads `worktree_path` alone. It finds
  the main checkout as the first tree git lists, which still holds under `claude -w`, where
  `CLAUDE_PROJECT_DIR` is the tree. It moves there before deleting, and it skips the 20 s wait when it
  started inside the tree. The settings test now allows the placeholder only in `args`. `docs/practice.md`
  records the hosts' behaviour, superseding its 12-18 line in part.
- *Review* (`/code-review high`, review only): three findings. (a) A path with a space would split under
  `cmd.exe`: declined, since exec form never reaches `cmd.exe` and the app quotes each argument. (b) The new
  test swapped in the base interpreter, so it never started the hook through a parent that sits in the tree:
  fixed. The test now runs the configured argument list, and a second test starts it through such a parent.
  (c) A tree made inside a `claude -w` tree gets no fallback delete: not fixed. The create hook takes its
  root from `CLAUDE_PROJECT_DIR`, the outer tree there. Changing that is outside these findings, and whether
  `EnterWorktree` runs inside a worktree session at all was not checked.
- *Settled by Claude* under the decision funnel, each checked blind by a fresh agent: (A) the exec form for
  the remove hook, over a `python3 -c` bootstrap or a PowerShell cd gate, because the hooks reference documents it
  for a path placeholder and only it drops the parent that held the tree; (B) the exec form for the create hook too, over
  keeping its relative path. The checker leaned this way: the reference promises no start directory, so a
  root measured today is no guarantee. Adopted, so no call differs. (C) `worktree_path` alone, over falling
  back to `cwd`, which in the app names the main checkout; (D) the main checkout read from git, over
  `CLAUDE_PROJECT_DIR`, which is the tree itself under `claude -w`.
- *Not generalised*: `### Inherited` (Python 3.9's `newline=`) is still true and stays; another runner
  was active on this WP. The six GUI findings wait on the maintainer, untouched.
- *Gotchas*: `claude -p "<prompt>" --allowedTools "A,B"` takes the prompt first; after the flag it is read as
  a tool name. A probe that writes its log inside the tree it removes keeps the folder, because the folder
  is no longer empty.

- **2026-12-20** — The jax test rows now run on Windows, and every script in the repository writes
  committed files with LF endings. Before, any jax test on this desktop killed its process when jax
  wrote its on-disk compilation cache. And regenerating the validation page here rewrote every line of
  it with Windows line endings. Two Windows findings stay open with their evidence: session liveness in
  the claim tool, and one slow test's number. A ghostshift runner did this from the 2026-12-19 health
  check. PR: #2409. Next: the maintainer decides whether to build the partial liveness probe before
  the measurement (below); then that measurement; Mike rules on seed 16's tolerance.
  - *Done*: `conftest.py` sets `JAX_ENABLE_COMPILATION_CACHE=false` on Windows only; Linux and macOS keep
    the cache. 68 text writes in 27 scripts pass `newline="\n"` (the validation page, the deferred API
    list, release notes, the alarm pin, the Vale accept list, the form-factor table, eval harnesses,
    hooks' state files, site builders). `python -m rietx.viz.theme` reconfigures stdout to UTF-8 and LF.
    The static newline guard in `test_portability.py` now reads every committed script outside `src/`,
    `examples/` and `docs/wp/` and test modules, where it read `tests/data/` alone.
  - *Not generalised*: `src/` writes a user's files, so the platform ending stays theirs. `examples/` is
    teaching code writing to temp dirs. `docs/wp/` holds about 150 such writes in frozen measurement
    scripts of past WPs. The CR guard on the committed tree still covers all three.
  - *Measured* (Windows 11, Ryzen 3900X, Python 3.12.16). The crash is in `executable.serialize()`, the
    first step of jax 0.12.1's cache write. Before the fix, `test_cross_backend -k
    "test_jacobian_matches_analytic and jax"` serially died after 3 tests ("Windows fatal exception:
    stack overflow", exit 127). The base `python.exe` reserves a 2,000,000-byte stack (its PE header).
    The same selection run in a thread with a 64 MB stack passed about 31 tests and wrote 27 cache
    entries with no overflow (stopped early). With the fix, the same selection in a scratch `[dev,jax]` venv (jax 0.12.1) passed 86, skipped 8, with no crash and no cache entry written, 10:44 serially. The `--jax-cases -n auto` run was queued on the suite lock behind five other suites and was stopped there when the machine ran low on memory, so it did not run.
    Fast selection, `[dev]`, `-n auto` through the suite lock: 18898 passed, 608 skipped, 31 xfailed, 0 failed, 13:55, other sessions' small selections running beside it. One test was renamed and widened and none added, so passed+skipped does not move for this branch. `validation_matrix` and
    `api_surface --write-deferred` now leave their committed outputs byte-identical. The theme's output
    matches `gui/src/tokens.css` with `PYTHONUTF8=0`. The widened guard takes 0.67 s and failed on
    purpose with one write reverted. Lint as CI runs it: ruff 0, format 0, Vale 0 errors.
    `tests.reader_output`: exit 0, unchanged.
  - *Review* (`/code-review high --fix`): one finding, fixed. Without UTF-8 mode a redirected stdout on
    Windows encodes cp1252, so the theme's em dashes came out as single bytes.
  - *Settled by Claude* under the decision funnel, each checked blind by a fresh agent who agreed:
    (a) the jax switch, on the measured 86-passed configuration, over leaving the cache directory unset;
    (b) the cause recorded in `conftest.py`'s docstring, not `docs/practice.md`, which surveys programs'
    defaults; (c) the whole-scope guard over a list of generator modules, since which scripts write a
    committed file cannot be read off the code; (e) seed 16 recorded, not fixed, since its assertion is
    Mike's. On (d), liveness, the checker leaned to a partial build where this session recorded a task.
    That differs in judgement only, so it goes to the maintainer.
  - *Gotchas*: a nested `read_text(...)` on the same line as a `write_text` must not get `newline=`;
    `Path.read_text(newline=)` exists only from Python 3.13. The scratch jax venv and the 27 cache
    entries are outside the tree or ignored.

- **2026-12-19** — Archiving a session on Windows now removes its worktree. A test session
  started from the app proved the create hook fix through the app itself, but archiving it left
  the worktree folder behind while the app's log said "Removed". The app removes the tree while
  the session's shell still sits in it, and Windows will not delete a directory a live process
  uses. The remove hook now retries, and it deletes the directory itself once git has given up on
  it.
  - *Done*: `worktree_remove.py` retries for up to 20 s (`RETRY_SECONDS`, under the hook's 60 s
    timeout). While git still lists the tree it runs `git worktree remove --force`. Once git has
    unlisted it, the hook deletes the directory, but only for a path git listed under
    `.claude/worktrees/` when the hook started. A path git never listed is left alone and
    reported. Three tests in `test_workflow_hooks.py`: an ordinary removal keeps the branch, a
    folder git never listed survives, and (Windows only) a tree held by a running process goes
    once the process exits.
  - *Measured*: reproduced with a process sitting in a fresh worktree. `git worktree remove
    --force` exited 255 with "failed to delete …: Permission denied", git no longer listed the tree,
    and a second call exited 128 with "is not a working tree". So a plain retry of git cannot
    work. The app's log of the archive: removal at 10:27:26, the session's shell exited at
    10:27:27. Against the old hook the Windows test fails with that "Permission denied"; against
    the new one it passes. `tests/test_workflow_hooks.py` from Git Bash: 141 passed, 1 skipped
    (`[dev]` + playwright, Python 3.12.16, Windows 11). From PowerShell one older test fails
    because it calls `sh`, which is on the path only under Git Bash.
  - *Gotchas*: the hook prints its failures and exits 0 by design, and the app logs "Removed
    hook-based worktree" whatever happened. Check the folder, not the log.
  - Next: the GUI findings, as the entry below says.

- **2026-12-19** — The desktop app can now start a rietx session on Windows, and the fast suite
  runs here in about 15 minutes instead of 51. The app runs the two worktree hooks itself,
  with no shell to expand `$CLAUDE_PROJECT_DIR`, so every session start had failed. The slow
  suite was not the antivirus: the maintainer's Defender exclusions moved it from 52 to 51.5
  minutes. It was numpy's BLAS starting 24 threads in each of the 24 test workers. One BLAS
  thread per worker, the rule the suite already applied to the compiled kernels, cut three of
  the slowest files from 53.8 to 19.5 minutes and the whole fast run to 15.5. Failures fell from 27
  to 3, and the three left are recorded GUI findings that wait on the GUI swap. Next: once this
  merges and the main checkout pulls, start one session from the desktop app to confirm the
  hook fix there; then the three findings follow WP-2378's reconciliation.
  - *Done*: the WorktreeCreate and WorktreeRemove commands name their script relative to the
    root (`python3 .claude/hooks/worktree_create.py`), with a test that neither carries a `$`
    or `%` and that the script exists; `docs/practice.md` records why. `conftest.pytest_configure`
    sets `OPENBLAS_NUM_THREADS`, `OMP_NUM_THREADS` and `MKL_NUM_THREADS` to 1 in the controller
    of a parallel run. Setting them in the worker is too late: a plugin has loaded numpy before
    the worker reads `conftest.py`. A ctypes probe of both OpenBLAS copies (numpy's 64-bit,
    scipy's 32-bit) read 24 threads per worker before and 1 after; a serial run keeps 24.
    `test_the_folder_list_draws_rows_not_boxes` waits for the home listing before counting
    rows and reads either path separator; it failed alone on Windows, so not a load effect.
  - *Review* (by hand on a 25-line diff): one point, kept as is. The relative hook path holds
    only while the hook starts at the repository root. A session whose working directory had
    moved into a subfolder would fail loudly with Python's "can't open file", and
    `no_top_level_cd.py` already refuses that move.
  - *Measured* (Windows 11, Ryzen 3900X 12 cores / 24 threads, worktree `.venv` `[dev]` +
    playwright, Python 3.12.16, `-n auto` = 24 workers, nothing else running). Fast selection
    after the Defender exclusions, before the thread change: 27 failed, 18981 passed, 589
    skipped, 31 xfailed, 1 error, 51:30. Summed test time 595 min; against CI's Linux junit on
    the 19322 shared cases, 519 min here against 77 there, led by `test_magnetic_isotropy`
    (112 min against 5.5). `test_extinction_prior` alone: 59 s at default threads, 53 s at one,
    both CI's figure, so the slowdown was load. Three slowest files in parallel
    (`test_magnetic_isotropy`, `_extinction_prior`, `_extinction_margin`, 319 passed): 53:46 at
    default threads, 19:31 at one BLAS thread. Fast selection on the final tree: 4 failed,
    19006 passed, 589 skipped, 31 xfailed, 15:31. Passed+skipped moved +25 against the first
    run: 1 added test, 23 failures that now pass, and the error's test. Of the 4, the folder
    list is fixed since (8 passed serially); the other 3 are § Found by the browser tests'
    watch heading, /next band and recovery write. The 15 layout rows pass, so main's swap
    removed those three findings. Added test: 0.00 s. Full suite not run: no measured number
    can move.
  - *Gotchas*: the Defender exclusions cannot be read back without an admin shell.
    `OPENBLAS_NUM_THREADS` set inside a worker reaches the environment but not the library.

- **2026-12-18** — A maintainer on Windows can now start a session, get a worktree whose venv
  is built, and run the hooks, the GUI's vitest and the browser tests without failures that
  come from the platform alone. Two fixes reach users as well as developers. `rietx watch` on
  Windows never showed a large log's newest lines, because the page rounded the log's file id
  and every poll restarted the read. And an indexing time budget read a clock too coarse for
  its smallest setting. What remains is how the GUI looks on Windows: six behaviours, listed
  in § Found by the browser tests, each a visual call for the maintainer. Next: the maintainer
  rules on those six. Three of them sit in today's page and close with WP-2378's swap if it
  lands first, so rule on the other three first (the watch heading, the /next chart's markers,
  the tab-close recovery write, which needs a headed Chrome check before any fix).
  - *Done*: the venv command takes `--python .venv` everywhere it is written; every hook writes
    UTF-8; the session scan reports "unknown" rather than `dormant` where `ps` cannot list
    sessions, and `/wp-start` says to ask; GUI vitest reads files through `fileURLToPath` and
    dates through the formatter; `engines.Budget` and `Progress` read `perf_counter`, fakes
    too; browser tests read the clipboard by line, press `ControlOrMeta`, read the page's
    modifier glyph, and pin Menlo metrics only on a Mac; `rietx watch` sends the inode as a
    string; `session_usage.py` finds project directories by Claude Code's slug (any
    non-alphanumeric is `-`); the six scripts that write committed text (the WP and API
    indexes, reference pages, GUI build and vendor records, shard times) write LF, and a test
    fails on committed text outside the data folders carrying a CR.
  - *Review* (`/code-review high --fix`): one finding fixed. This branch's own index
    regeneration had committed CRLF, 1028 lines, since `.gitattributes` turns conversion off.
    One skipped, outside the diff: the documented `python -m rietx.viz.theme >
    gui/src/tokens.css` writes CRLF through a Windows stdout (UTF-16 under PowerShell); the new
    test catches it before a commit, and an output-path argument would fix it.
  - *Measured* (Windows 11, Ryzen 3900X, worktree `.venv` `[dev]` + playwright, Python
    3.12.16): GUI vitest 85 files, 1314 passed; svelte-check 0 errors. Hooks and portability
    157 passed, 1 skipped; watch app and runs 139 passed, 8 skipped; usage 12 passed. Browser
    files, serial, after all fixes: inventory, switch and watch 69 passed, 2 failed (the watch
    heading at `test_watch_browser.py:1256`, and inventory `[plan]`, which failed 2 of 4 runs
    and is WP-2378's row 104). Before the browser fixes all browser files serially: 23
    failed, 227 passed. Fast selection on the final tree bar the faster CR guard, `-n auto`,
    nothing else running: 48 failed, 18862 passed, 585 skipped, 31 xfailed, 1 error, 52 min.
    Against the first run's 18830 + 585, passed+skipped moved +32: 8 added tests plus
    browser tests that now pass. Of the 48, 42 are browser tests: 11 inventory sections and
    the recovery file timing out at 30 s under twelve workers (they pass serially), 15 layout
    rows and the watch heading (§ Found by the browser tests), rxplot's band and one 3D-view
    row. The other 6: `test_gui_dist` ×2 (by design on a branch), `test_merge_replay` ×2 (Git
    2.35), and two guide scripts, which pass alone (29 passed, 9 min). The error is the
    manual-build fixture, which passes alone. Added tests' seconds under that load: the CR
    guard 24.1 s before it moved to `git grep` (4.3 s serial after), the ANSI-pipe report 7.4 s,
    every other added test under 1.5 s; per file, `test_portability.py` 31.8 s. Full suite not
    run: a tooling-and-test WP whose one `src` change (the watch route's inode type) moves no
    measured number.
  - *Lanes*: one, `browser-tests-on-windows ~40`, 137 requests (3.42× its estimate), lane
    $9.03, main $4.23, saved $1.30 (+5 % of the session). It died once on the usage limit and
    was resumed by `SendMessage`. Selective policy on this machine's 2 sessions: +22 %.
  - *Gotchas*: Git for Windows 2.35.1 here lacks `merge-tree --write-tree`, so
    `tests/merge_replay.py`'s two tests fail until it is upgraded, and the installer refuses
    while any Claude session's bash runs. `test_gui_dist` fails on any branch by design
    (`GUI_DIST_PUBLISH=on`). Hooks run under the Store's Python 3.10 as `python3`.

- **2026-12-17** — created. No open WP owns Windows tooling: every Windows row in the index is
  closed (1439, 2036, 2143, 2241).
