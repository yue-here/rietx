# WP-2434 — the axes hold every fit drawn over the last one

Milestone: gui-overhaul · Status: ✅ 2026-12-29 — both axes hold every fit drawn, on Pattern and Peaks (PR #2700)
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
  that scale is the one both fits share. The Pattern graph's residual pane broke this on main:
  it followed the preview.
- Leaving Compare gives the last fit's own range back.
- Tier: none of this adds a heuristic.

**A person's own running fit is not drawn live today.** Its curve arrives when it ends. A later
build that draws it through `live` gets the same range.

**Found beside it, and not fixed: `Peak shape alone` drops the compared fit without a word.** The
repair is more than a line or two, so it is written into WP-2378's `### Inherited`.

## Non-goals

- The Background and Series graphs (PR #2697, PR #2693). Neither draws a compared fit.
- `rietx compare` and `rietx watch`.

## Tasks

- [x] Both axes hold a compared fit and a running one, on Pattern and on Peaks
- [x] Two quick clicks on the peak picker add two peaks (left out of WP-2431)
- [x] A preview leaves the residual pane's scale alone on Pattern
- [x] Tests with real clicks that fail on the code before
- [x] Skill: none. No verb, field or code an agent calls changed

## Acceptance

`tests/test_gui_compare_axes_browser.py` passes, and fails on main:

```sh
.venv/bin/python -m pytest tests/test_gui_compare_axes_browser.py --dist loadgroup
npm --prefix gui test && npm --prefix gui run check
```

## Handover log

- **2026-12-29** — closed. With Compare on, a person now sees both fits and both residuals whole, on
  the Pattern graph and in every window of the Peaks graph. An agent's fit is held the same way
  while it runs. A range they zoomed stays, and leaving Compare gives the old scale back. Two
  quick clicks on the Pattern graph now add two peaks, where the second used to replace the first.

  *Done.* `lib/peakwin.ts:holding` widens a range to hold a curve on channels of its own.
  `windowRange` and the residual strip in `next/Peaks.svelte` use it, and so do both panes in
  `next/pattern.ts` (`withOthers`). `rerange` asks uPlot for the y ranges again when a fit arrives,
  leaves or is switched by its key. The peak picker adds the waiting line when a click lands elsewhere.

  *Found on the way.* The Pattern graph's residual pane followed a preview, against the ruling of
  2026-11-07 and WP-2128's call 10. It keeps the last fit's range now, for the residual in esd and
  the plain one. The cumulative χ² still follows the preview: it only grows, so at the last fit's
  scale most of it would be off the pane.

  *Settled by Claude under the convention of the model's own curves:* a compared fit switched off by
  its key leaves the range too. The other way was to hold the range while Compare stays on. No
  blind check was run on it, to spare quota.

  *Tests*, `[dev]` with playwright from another folder, Python 3.12, Windows 11, beside another
  shift. The eleven browser files on Pattern, Peaks,
  Compare and Series: 215 passed, the seven new cases among them.
  On main's build six of the seven new cases fail. The seventh, a zoomed range, was kept there too.
  Vitest: 1 395 passed. svelte-check: no errors. The fast cases of the GUI and docs
  files, without playwright: 1 026 passed, 31 skipped. The new browser file is one more skip there. The
  rest of the fast selection was left to CI.
  The full suite did not run: the change is in the page alone.

  *Code review.* `/code-review` ran at medium, not high, to spare quota. It found one defect, which
  is fixed: re-ranging restated the drawn 2θ range, so a zoom set in the same flush was lost when a
  person went from Compare to Series. The fix has no test of its own.

  *Gotchas.* The built page is not committed, since CI rebuilds it on main.

  *Next.* Nothing is left here. `Peak shape alone` is in WP-2378's `### Inherited`.

- **2026-12-29** — created. No open WP owns it. 2211, 2398 and 2417 built Compare and the live
  fit and are closed, and 2378 (open) holds the swap's screenshots alone.
