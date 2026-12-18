# WP-2243: the series workflow at `/next`

Review pictures for [WP-2243](../2243-the-series-workflow.md), tasks 10, 9, 7a and 13. Each
picture is the rebuilt page at `/next`, 1440 × 900 at one device pixel per CSS pixel, on
simulated LaB6 patterns. The light theme is drawn under each item. The dark theme is in the
fold at the end. Only task 10 asks a question. Tasks 9, 7a and 13 were ruled, and their
pictures stay below as the record. Task 8a's rounds are on [their own page](task8a/README.md).

## What to decide

Task 10 adds a table, "Refined in each pattern", to the Patterns step. It lists the groups
each pattern of the series refines: LaB6's scale and cell, the background, the zero shift
and the profile. Every group starts ticked, so a default GUI series runs as the library's
does. An unticked group is held on every pattern at the value the series starts from. A blind
check agreed on the rest of the task and sent these two affordances to your look.

1. **A group the project's plan never frees: no row, or a disabled row?** (a) As built, the
   group has no row. (b) The group shows as a disabled row, as Q4 chose for Open in
   Refinement when the pattern is not the project's own. The plan in this picture frees all
   five groups, so every row shows under either option.
   Lean: (a), because a row there would be a box that changes nothing on any pattern.

2. **The heading's tooltip.** The prototype's tooltip on the heading said "the rest keep the
   first fit's values". Series rule 1 makes that false: a parameter in no group refines as
   the plan frees it. (a) As built, the heading has no tooltip, and the Series ? box's
   Patterns item carries the corrected sentence: "Untick a group under Refined in each
   pattern to hold it on every pattern at the value the series starts from; the rest refine
   as the plan frees them." (b) The corrected sentence also becomes the heading's tooltip.
   `help.test.ts` holds authored tooltips to a budget that only shrinks, so (b) costs a cut
   elsewhere.
   Lean: (a), because the ? box already says it and (b) needs that cut.

   | As built, both questions |
   |---|
   | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-10-refined-light.png" width="840"> |

   Taken 2026-12-07 by `shots10.py` in the runner's scratch directory, on five patterns of
   the LaB6 ramp with their temperatures typed in.

## Tasks 9 and 7a: the First fit step and the shared zoom

The GUI ran a project of five simulated LaB6 patterns (`tests/test_sequential.py`'s ramp)
through `rietx.gui.GuiSession`, and every state was reached by clicks in chromium. Taken
2026-12-01 on macOS (arm64) with the chromium that `tests/test_watch_browser.py` finds,
against the dist this branch commits, with `RIETX_STATE_DIR` pointed at a temporary
directory. The script is `shots.py` in the runner's scratch directory.

- `gui-1-patterns`: the Patterns step with five files, their temperatures typed in,
  and the axis named. First fit is the filled button and Run series is outlined beside it.

  <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-1-patterns-light.png" width="720">

- `gui-2-first-fit`: the First fit step before the fit. It names the pattern, the
  model, the plan, the 2θ range and what the fit starts from.

  <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-2-first-fit-light.png" width="720">

- `gui-2-first-fit-running`: the same step while the fit runs. The fit was slowed by
  4 s so the status line and the gauge could be pictured.

  <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-2-first-fit-running-light.png" width="720">

- `gui-2-first-fit-done`: the step after the fit. Run series is now the filled
  button, beside Fit again and Open in Refinement.

  <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-2-first-fit-done-light.png" width="720">

- `gui-3-run-from-first-fit`: the Run step after a series started from the fit. The
  first row's Started from reads "first fit".

  <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-3-run-from-first-fit-light.png" width="720">

- `gui-2-first-fit-stale`: the First fit step after the Order was set to Last to
  first. The walk now starts at ramp4, so the fit of ramp0 no longer seeds the series.
  Open in Refinement is disabled, because ramp4 is not the project's own pattern. Its
  title, which a screenshot does not show, reads "ramp4 is not this project's pattern".

  <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-2-first-fit-stale-light.png" width="720">

- `gui-4-zoom-map` then `gui-4-zoom-pattern`: a drag across the Map zooms it
  to about 10.5-14.5° 2θ, and the Pattern tab then opens at the same zoom.

  | Map | Pattern |
  |---|---|
  | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-4-zoom-map-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-4-zoom-pattern-light.png" width="420"> |

## Task 13: the four steps and both graphs

A second project, taken 2026-12-02 the same way. Its ten patterns are a simulated cell ramp
of LaB6's atoms in P m m m, with b 0.04 % and c 0.08 % longer than a, so the three lengths
share one Trends panel. Each file carries a TEMP line in its heading, 300-525 K. The seventh
file was written at twice the step and the ninth stops at 18° 2θ. The script is
`lane13_shots.py` in the runner's scratch directory.

- `gui-5-patterns-agreement`: the Patterns step with the ten files. Each temperature
  came from its file's heading. Two warning lines name the range and the step the files
  disagree on, and More settings is open on the quoted 2θ range and excluded regions.

  <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-5-patterns-agreement-light.png" width="720">

- `gui-6-run-both`: the Run step after a Both run. The second walk's Rwp sits beside the
  first, followed by the largest walk gap at that pattern: under 0.1 esd for the first eight,
  then 26.9 and 163.0 esd at 500 and 525 K.

  <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-6-run-both-light.png" width="720">

- `gui-7-results`: the Results step with Save table… in its foot.

  <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-7-results-light.png" width="720">

- `gui-8-trends` then `gui-8-trends-lines`: Trends with a, b and c in one panel,
  Lines off and then on, against the pattern index. Redrawn 2026-12-03 after Q5 and Q6:
  b and c take the page's own blue and green, and each line stops short of its markers
  (the earlier pictures are `task8a/q5-before-*` and `q6-before-*`). With Lines on, the
  second walk's dashed line crosses the first between patterns 9 and 10. The two walks
  disagree there on which length is a and which is b, which is the 163 esd gap.

  | Lines off | Lines on |
  |---|---|
  | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-8-trends-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-8-trends-lines-light.png" width="420"> |

- `gui-9-map`: the Map of the observed counts. The ninth row is blank past 18°.

  <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-9-map-light.png" width="720">

<details>
<summary>Dark theme</summary>

| | |
|---|---|
| `gui-10-refined`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-10-refined-dark.png" width="420"> | |
| `gui-1-patterns`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-1-patterns-dark.png" width="420"> | `gui-2-first-fit`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-2-first-fit-dark.png" width="420"> |
| `gui-2-first-fit-running`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-2-first-fit-running-dark.png" width="420"> | `gui-2-first-fit-done`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-2-first-fit-done-dark.png" width="420"> |
| `gui-3-run-from-first-fit`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-3-run-from-first-fit-dark.png" width="420"> | `gui-2-first-fit-stale`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-2-first-fit-stale-dark.png" width="420"> |
| `gui-4-zoom-map`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-4-zoom-map-dark.png" width="420"> | `gui-4-zoom-pattern`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-4-zoom-pattern-dark.png" width="420"> |
| `gui-5-patterns-agreement`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-5-patterns-agreement-dark.png" width="420"> | `gui-6-run-both`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-6-run-both-dark.png" width="420"> |
| `gui-7-results`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-7-results-dark.png" width="420"> | `gui-8-trends`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-8-trends-dark.png" width="420"> |
| `gui-8-trends-lines`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-8-trends-lines-dark.png" width="420"> | `gui-9-map`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/gui-9-map-dark.png" width="420"> |

</details>
