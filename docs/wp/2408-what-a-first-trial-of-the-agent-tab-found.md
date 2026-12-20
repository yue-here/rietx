# WP-2408 — what a first trial of the agent tab and the live viewer found

Milestone: agent-access · Status: 🔄 2026-12-20 — the six defects fixed with tests; the handover is next
Depends on: —

## Goal

The defects found by driving the agent tab, `attach()` and `rietx gui --watch` by hand on public
examples are fixed, each with a test that failed before the fix.

## Context

**Source.** The maintainer asked on 2026-12-20 to "test out the new agent mode for the rietx gui",
then to try a series run and `--watch`, and flagged the dark-mode zoom box himself. A Claude session
played the person in the browser and the agent from Python, on the fluorapatite example and on the
seven synthetic LaB6 patterns of `examples/guides/_lab6_ramp.py` (repeated to 42 and 140 patterns).
No open WP owned these. WP-2390, WP-2391 and WP-2392 are closed, and WP-2398's pull request (#2413)
merged the same day with nobody holding its claim.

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
- [ ] The handover

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_watching_series.py tests/test_gui_attach.py tests/test_gui_agent_panel.py tests/test_gui_browser.py
npm --prefix gui test && npm --prefix gui run check
```

## Handover log

- **2026-12-20** — filed and fixed in one session: no open WP owned these defects (see Source).
  The six fixes and their tests are on this branch. Next: the handover.
