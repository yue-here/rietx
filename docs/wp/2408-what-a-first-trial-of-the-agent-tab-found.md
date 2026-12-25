# WP-2408 — what a first trial of the agent tab and the live viewer found

Milestone: agent-access · Status: ✅ 2026-12-20 — six defects of the agent tab, attach() and the live viewer fixed with tests
Depends on: —

## Goal

The defects found by driving the agent tab, `attach()` and `rietx gui --watch` by hand on public
examples are fixed, each with a test that failed before the fix.

## Context

**Source.** The maintainer asked on 2026-12-20 to "test out the new agent mode for the rietx gui",
then to try a series run and `--watch`, and flagged the dark-mode zoom box himself. A Claude session
played the person in the browser and the agent from Python, on the fluorapatite example and on the
seven synthetic LaB6 patterns of `examples/guides/_lab6_ramp.py` (repeated to 42 and 140 patterns).
WP-2390, WP-2391 and WP-2392 are closed. WP-2398's header still said in progress, but its pull
request (#2413) had merged that day with every task ticked, so this handover closed it. Its
non-goals exclude series, so defect 1 was never its, and defect 2 is general GUI chrome.

What worked is not repeated here: attach, the report, the copy, both modes, Compare and its zoom,
Decline and Go back with a reason, notes with their range, a fit with no proposal, and a watched
series' four views and its Stop.

### The defects

| # | What a user saw | Cause | Fix |
|---|---|---|---|
| 1 | A watched series froze at "Fitting p003, 4 of 140" with "Not read: JSONDecodeError", and `GET /api/series` answered 500 until the window was restarted | `SeriesFiles.look()` keeps its read offset in the object. The polling thread and a request thread looked at once, both added the same line, and every later look began mid-line | a lock inside `SeriesFiles.look()`, so no caller can forget it |
| 2 | On the dark theme a drag over a chart drew no box (reported by the maintainer, in Firefox) | uPlot's stylesheet fills the box black at 7 %; the GUI never overrode it, where `watch.css` and `compare.css` do | the same fill, the theme's ink at 10 %, in `gui/src/app.css` |
| 3 | `attach()` said "no rietx window has a project open" while one was open | the window was started with `--state-dir`, and the message did not say where it had looked | the message names the folder and `attach(state_dir=...)` |
| 4 | Printed after `wait_for_reply()` brought a decline, the attached window still said `proposed n0015 (waiting)` | its fields are read once, as its docstring says, and its printout did not | the first line says it is as `attach()` read it |
| 5 | After a Decline the tab's head said "Agent has read your note" | the state `read` did not say what was read | `heard` beside the state: note, answer or both |
| 6 | A note's range reached the agent as `(30.94, 32.739999999999995)` | a zoom's ends are pixel arithmetic | rounded to a thousandth of a degree where the note is stored |

`RunReader.look()` has the shape of defect 1 and was checked: each of its callers holds a lock (the
session's `_cond`, the watcher's `_reading`), so it is unchanged.

A seventh finding was withdrawn. The browser tool named the `Compare` and `Go back…` buttons by
their `title`. Chromium, asked through playwright, names a titled button by its text (`Show all`,
whose title is "Show the whole pattern"), so the page is right.

### Found here, owned elsewhere

- **An agent's `set_vary` before `p.fit()` did nothing, and it proposed the worse fit.** In its copy
  the agent held displacement at 0 and freed zero shift, then called `p.fit()`. The project's staged
  plan sets which rows are free at each stage, so zero shift never refined, and the proposal went
  from Rwp 9.25 % to 15.06 % with nothing said. This is the trap
  [WP-2341](2341-a-parameter-is-refined-fixed-or-left-to-the-plan.md) removes, and its part A is
  PR #2129. The example in `attached.py`'s docstring frees `lor_size`, which the default plan frees
  anyway, so it does not show the trap.
- **Layout and the agent's liveness:** [WP-2409](2409-room-for-the-agent-list-and-the-series-graphs.md).

## Non-goals

The trap above (WP-2341). The layout and the dead-agent question (WP-2409).

## Tasks

- [x] Defect 1, with a test that holds two looks at the file's open with a barrier; it fails
      without the lock
- [x] Defect 2, with a browser test on each theme that holds a drag and measures the box's
      contrast against the plot (old fill: 1.17 light, 1.02 dark; new: about 1.24 and 1.30)
- [x] Defects 3 to 6, each with an assertion in the existing tests
- [x] The handover

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_watching_series.py tests/test_gui_attach.py tests/test_gui_agent_panel.py tests/test_gui_browser.py
npm --prefix gui test && npm --prefix gui run check
```

## Handover log

- **2026-12-20 (handover)** — An agent can now be watched and answered without the window misleading
  either side. A long series in `rietx gui --watch` no longer freezes the window, a drag shows its
  box on the dark theme, and the agent is told where `attach()` looked and that its printout is a
  snapshot. The person is told whether the agent read a note or their answer. The trial also showed,
  with numbers, the trap WP-2341 removes: an agent's `set_vary` before `fit()` did nothing, and it
  proposed a fit 6 points of Rwp worse without a word.

  *Done.* All six defects and their tests; the review's one accepted finding, below; WP-2398 closed.

  *Review.* `/code-review high --fix` accepted one finding and fixed it: rounding a note's range had
  turned a malformed `two_theta` (a string, a `null`, three numbers) into a 500. It is now refused by
  name, with a test.

  *Measured.* macOS arm64, Python 3.12, this worktree's `[dev]` venv with playwright 1.66.1 added, so
  the browser tests ran instead of skipping, and the counts do not compare with a run without it.
  Fast selection, before the encoding fix and the review fix: 19533 passed, 569 skipped, 31 xfailed,
  1 failed (`test_portability.py`'s encoding check, on the new test's wrapper; fixed and run alone).
  Touched GUI, attach, agent, manual and server files: 420 passed. vitest 1230 passed, svelte-check
  no errors, ruff clean. Added tests, from one local junit run: the dark and light drag test 8.17 s
  over 2 cases, the series race 0.71 s, the head's wording 0.00 s. The drag test sits in a browser
  file, which CI does not run, so it joins no fast tail.

  *Settled by Claude, checked blind* (`decision-check`, 2026-12-20; it picked the same in all five).
  The lock sits inside the series reader, since four request routes reach it and the watcher's own
  lock is held through a project open. The run reader is left as it is, since every caller already
  holds a lock. A note's range is rounded where the server stores it, as tick positions are. The
  attached window's printout says it was read once, rather than re-reading (a display reads fields).
  New WPs rather than a fold, after closing WP-2398, whose tasks were done.

  *Gotchas.* zsh does not split a command held in a variable (`G="git -C …"; $G add` fails); write
  the script to a file. A test that wraps `open` must pass the mode literally, or the encoding check
  in `test_portability.py` cannot see it is binary.

  Next: none here. WP-2409 waits on the maintainer's eye. WP-2341's part A, PR #2129, conflicts with
  main and is claimed by the 9db21f ghostshift, whose shift log says it closed at 18:45Z.

- **2026-12-20** — filed and fixed in one session: no open WP owned these defects (see Source).
  The six fixes and their tests are on this branch. Next: the handover.
