# WP-2437 — a project opens on its last fit

Milestone: agent-access · Status: ✅ 2026-12-31
Depends on: —

## Goal

A project opened in the window shows its last fit: the calculated curve, the difference and the
Rwp. No fit has to be run first.

## Context

**Today.** `GuiSession.project_open` (`src/rietx/gui/session.py`) adopts the project and computes
no curve, because a history step stores values and never curves. The page draws the data alone. The
panels that need a result get `NO_RESULT`, in `_why_no_answer`'s words: "the curve of step n0007's
fit is not on hand, since a step keeps none. Run a fit first".

WP-2406 solved this for a move inside one project. `history_checkout` moves the head and calls
`_draw_head`, which computes the head's curve at its stored values. Its log left opening aside:
"Opening a project draws no curve either. That is not this WP's, and nobody has asked for it."
WP-2438 makes opening a single click, so each switch would lose the fit on screen.

**Measured 2026-12-30**, Windows 11, rietx 1.15.0, compiled kernels on:

| Project | Points | Opening today | Drawing the last fit adds |
|---|---|---|---|
| fluorapatite, one phase, lab | FAP.XRA | 39-54 ms | 164-170 ms, and 468 ms the first time in a process |
| NAC, 11-BM | 59 498 | 240 ms | 239 ms |

A mixture of several phases was not timed.

**The seams.**

- `_draw_head` already holds the cases that draw no curve: no phases, and a Le Bail or Pawley step
  with no recorded intensities. It swallows the model's own `ValueError` and `RuntimeError`, so a
  project that cannot be drawn still opens.
- `_draw_head` passes `covariance=False`. The esds are found later, by `_find_esds`, when something
  states one (WP-1990). Opening keeps that.
- A head no fit gave is named `Current values`, never `Last fit` (`gui/STYLE.md` § Layout and
  panels; `/api/result`'s `fitted`). `Refinement._cannot_write` still decides what may be exported.
- `reopen_last` goes through `project_open`, so a launch draws too.
- `_adopt` restores a saved series after the project. `openOn` in `gui/src/next/Frame.svelte` opens
  such a project on the Series workflow. Its frames are recomputed by the series' own code.
- `WatchSession` (`src/rietx/gui/watching.py`) reads curves from the run's record. It is not touched.

**Kind of ambiguity** ([DESIGN-RULES § Rules](../DESIGN-RULES.md#rules), 1): the first kind. The
curve is a function of values already stored. Nothing is fitted, no step is added and no file is
written. No new threshold.

### Ruled

The maintainer, 2026-12-30, asked whether opening a project should draw its last fit, with yes as
the recommendation: "go with your leans". It changes what opening does for every person who uses
the window.

## Non-goals

- Storing curves in the project. History keeps state and never curves (root `CLAUDE.md`).
- A series' frames, and the watching window.
- `Project.open` in Python, which computes nothing.

## Tasks

- [x] `project_open` draws the head after `_adopt`, under the session's lock, so no state frame
      names a head whose curve is not ready
- [x] Time it on every built example and on one mixture of three or more phases. Where a project
      takes over 1 s (the limit for an unbroken train of thought, Nielsen 1993), open the project
      first and draw the curve after, with the status bar saying so
- [x] The page: the graph's title, the Rwp and the Report on open, and `Current values` where the head
      was edited after its fit
- [x] Tests: the server cases below, and a browser test with real clicks
- [x] The manual: `docs/docs/reference/gui-guide.md` or whichever page says to run a fit after opening
- [x] Skill: none, since an agent does not open projects through the window

## Acceptance

1. A fitted project closed and opened again draws the same curve as before the close, to the last
   digit the curves route sends, and shows the same Rwp.
2. A project whose head is an edit opens titled `Current values`, and an export that states an esd
   is refused, as after a move in History.
3. A project with no phases, one never fitted, and one whose model does not compile each open with
   the data alone and no error.
4. Opening writes nothing: `history.jsonl` and `project.json` are byte-identical after it.

```sh
.venv/bin/python -m pytest tests/test_gui_server.py tests/test_gui_start_browser.py
npm --prefix gui test && npm --prefix gui run check
.venv/bin/python -m ruff check src tests examples
```

## References

- WP-2406 (the redraw), WP-1990 (the esds found later).
- Nielsen, J. (1993). *Usability Engineering*, ch. 5: 0.1, 1 and 10 s response limits (recall).

## Handover log

- **2026-12-31** — done, in PR [#2758](https://github.com/yue-here/rietx/pull/2758).

  Opening a fitted project in the window now shows its last fit: the calculated curve, the
  difference, the Rwp and the esds. No fit has to be run first. Projects of one
  to four phases opened in about a second or less. Where the
  curve takes longer, the project opens on its data and the curve follows, with the status bar
  saying so.

  *Done.* `project_open` ends in `_draw_opened`, which computes the head's curve on a daemon thread
  and waits for it until `OPEN_WAIT` (1 s, Nielsen 1993) after the open began. The lock is held
  meanwhile, so no state frame comes first. Past that the project document carries
  `drawing: true`, and `/api/result` and `/api/textdoc` wait for the curve. The page's `drawLate`
  then loads the fit, the esds and the report. `reopen_last` and `rietx gui PROJECT` draw too,
  since both go through `project_open`. The manual, `gui/STYLE.md` and `gui/CLAUDE.md` say so.

  *Measured.* Windows 11, Ryzen 9 3900X, Python venv `[dev]`, compiled kernels on, rietx
  1.16.0.dev0. The whole of `project_open`, curve included, first in the process and then five
  more times. One run of each.

  | Project | Points | Phases | First open | Later opens |
  |---|---|---|---|---|
  | fluorapatite, lab | 5 750 | 1 | 310 ms | 170-234 ms |
  | NAC example | 22 003 | 2 | 513 ms | 387-451 ms |
  | CuCr2O4, a series example's pattern | 12 799 | 2 | 479 ms | 234-310 ms |
  | CPD-1a, round-robin mixture | 7 251 | 3 | 715 ms | 504-596 ms |
  | CPD-2, round-robin mixture | 7 251 | 4 | 929 ms | 722-1102 ms, two of five past 1 s |
  | NAC at 11-BM with three phases added, made up | 59 498 | 5 | 1007 ms, curve at 1145 ms | 998-1058 ms, four of five past 1 s |
  | Nb18W16O93 cell, simulated | 5 600 | 1 | 841 ms | 659-737 ms |
  | H-Nb2O5 cell, simulated | 5 600 | 1 | 974 ms | 778-867 ms |

  A project past 1 s opens at 1 s and its curve comes after. A slower computer meets that more
  often, so the late path is not a rarity. An earlier run on the same machine read up to 14 % lower.

  *Checks.* Same machine and venv, with playwright added. Every `*_browser.py` file, before main was
  merged in: 519 passed, 10 skipped, 1 failed. The failure was a focus check on the page that asks for
  the key, which this work does not touch, and it passed when run again. After the merge, that file
  and the six others nearest the change or the merge: 88 passed. Page tests on the merged tree: 1516
  passed, no type errors. The manual builds with warnings as errors. With the drawing taken out, nine
  of the new server tests fail. The seven files
  the later tick fix reaches: 79 passed. Fast suite on the final code, main merged in, browser files
  included: 30 182 passed, 642 skipped, 30 expected failures. The 14 added tests cost 24 s there,
  the longest 7.7 s in a file CI skips. The slow suite was not run, since only `src/rietx/gui`
  changed in the package.

  *Review.* `/code-review high --fix` gave ten findings, and nine are fixed. The ones that mattered:
  a request could wait on a curve the window had left; an edit could be paired with the old curve;
  an indexing run dropped the curve for good; the esds and the report did not load again when a
  late curve came; and text typed in the Text tab was refused as stale. Five of the fixes have no
  test of their own: the edit race, a wrong project's result on the page, quitting on Ctrl-C, the
  copy of the excluded regions, and the report's reload. One finding is declined. The drawing
  thread silences python warnings through `warnings.catch_warnings()`, which is process-wide. An
  edit made while a late curve is computed could lose its console sentence. Holding
  `_WARNINGS_STATE` for the whole computation would make that edit wait instead. `_find_esds` has
  the same block today, so a fix belongs to both.

  *Found after the review*, by the reviewer of the pull request stacked on this one, and reproduced. A
  refine box ticked while a late curve was computed dropped that curve until the next fit, since the
  tick makes a history step and the late path read every new step as an edit. A tick or a padlock
  moves no value, so `_only_ticked` now lets the curve through, under the new step's id. Two server
  cases and a browser test with real clicks fail without it. On the page, `drawLate` also reloads the
  esds where something else showed the result first. That half has no test of its own.

  *Settled by Claude*, checked by a fresh agent that could see the code, so not fully blind:

  | Call | Grounds | The alternative |
  |---|---|---|
  | A defect that breaks the curve is named in the refusal, and the project opens | the checker's: "a step keeps none. Run a fit first" is false for a defect. The first version dropped the exception | drop it; refuse the open |
  | The Text tab waits for a late curve | its token covers the esds, so an edit on the earlier text would be refused. The checker agreed | answer without esds |
  | A project draws where any of its steps was fitted | going to an unfitted step in History draws it too (WP-2406). The checker agreed | only where the head descends from a fit |
  | "Recomputing the curve" in the status bar | "Recomputing fits" stands in that slot already. The checker agreed | "Drawing the last fit" |

  *Gotchas.* The project opened can be drawn after its open returned, so a new reader of the answer
  calls `_await_drawing` first. The built page is not in this branch: main's bot rebuilds it.
  `*_browser.py` skips in CI and needs playwright in the venv and a built page.

  *Next.* Nothing here. WP-2438 (the project bar) builds on this and has its own pull request.

- **2026-12-30** — created, from the design round for the project bar (WP-2438). A reopened project
  shows its data and no fit, and a switcher would do that on every click. No open WP owned it:
  WP-2406 is closed and fenced it out. The maintainer ruled yes the same
  day. *Next*: the first task.
