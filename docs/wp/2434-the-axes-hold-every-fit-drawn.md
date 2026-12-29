# WP-2434 — the axes hold every fit drawn over the last one

Milestone: gui-overhaul · Status: 🔄 2026-12-29 — opened
Depends on: —

## Goal

With Compare on, the Pattern and Peaks graphs show both fits and both residuals whole. A
running fit drawn live is held the same way.

## Context

Yue tested the GUI on 2026-12-28 and wrote:

> Compare mode should scale to both patterns—currently both pattern and residual are cut off
> sometimes

A check of main the same day reproduced it on both graphs. Each y range was read from the data
and the last fit only, and the compared fit was painted over it afterwards:

- Pattern: `next/pattern.ts` (`mainRange`, `setCompared`), and uPlot's own range in the residual
  pane.
- Peaks: `lib/peakwin.ts` (`windowRange`), and the residual strip in `next/Peaks.svelte`.

**Rules.**

- Both y axes hold every fit drawn over the last one: a compared step, and an agent's running
  fit. Hiding one by its key takes it out of the range too, as uPlot does for the model's own
  curves.
- A range the person zoomed is kept (`gui/STYLE.md` § Interaction).
- A preview while a slider moves keeps the last fit's scale (Yue, 2026-11-07). With Compare on,
  that scale is the one both fits share.
- Leaving Compare gives the last fit's own range back.
- Tier: none of this adds a heuristic.

**A person's own running fit is not drawn live today.** Its curve arrives when it ends. A later
build that draws it through `live` gets the same range.

**Found beside it, and not fixed: `Peak shape alone` drops the compared fit without a word.** That
view draws each fit over its own background. `Overlay` in `next/history.ts` carries no
background, so `Peaks.svelte` skips the other fit. The compared step's payload has the
background (`y_background`), so the repair is to keep it on `Overlay` and `Drawn`, draw
`netCurve` of the two, and widen `shapeRange`. The agent's running fit sends none, and needs a
field on the server.

## Non-goals

- The Background and Series graphs (PR #2697, PR #2693). Neither draws a compared fit.
- `rietx compare` and `rietx watch`.

## Tasks

- [ ] Both axes hold a compared fit and a running one, on Pattern and on Peaks
- [ ] Two quick clicks on the peak picker add two peaks (left out of WP-2431)
- [ ] Tests with real clicks that fail on the code before
- [ ] `Peak shape alone` draws the compared fit, or says that it does not
- [x] Skill: none. No verb, field or code an agent calls changed

## Acceptance

`tests/test_gui_compare_axes_browser.py` passes, and fails on main:

```sh
.venv/bin/python -m pytest tests/test_gui_compare_axes_browser.py --dist loadgroup
npm --prefix gui test && npm --prefix gui run check
```

## Handover log

- **2026-12-29** — created. No open WP owns it. 2211, 2398 and 2417 built Compare and the live
  fit and are closed, and 2378 (open) holds the swap's screenshots alone.
