# WP-2437 — a project opens on its last fit

Milestone: agent-access · Status: ⬜
Depends on: —
Priority: P3 2026-12-30 — P2 by its row (2438 needs it), down one: it waits on the maintainer's answer to § Waiting, whose yes makes it P2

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

### Waiting on the maintainer

Should opening a project draw its last fit? It changes what opening does for every person who uses
the window. The recommendation is yes, on WP-2406's ruling that a move draws the fit it lands on. A
no closes this WP, and WP-2438 then ships with the data alone after each switch.

## Non-goals

- Storing curves in the project. History keeps state and never curves (root `CLAUDE.md`).
- A series' frames, and the watching window.
- `Project.open` in Python, which computes nothing.

## Tasks

- [ ] `project_open` draws the head after `_adopt`, under the session's lock, so no state frame
      names a head whose curve is not ready
- [ ] Time it on every built example and on one mixture of three or more phases. Where a project
      takes over 1 s (the limit for an unbroken train of thought, Nielsen 1993), open the project
      first and draw the curve after, with the status bar saying so
- [ ] The page: the graph's title, the Rwp and the Report on open, and `Current values` where the head
      was edited after its fit
- [ ] Tests: the server cases below, and a browser test with real clicks
- [ ] The manual: `docs/docs/reference/gui-guide.md` or whichever page says to run a fit after opening
- [ ] Skill: none, since an agent does not open projects through the window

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

- **2026-12-30** — created, from the design round for the project bar (WP-2438). A reopened project
  shows its data and no fit, and a switcher would do that on every click. No open WP owned it:
  WP-2406 is closed and fenced it out. *Next*: the maintainer's answer to § Waiting, then the first
  task.
