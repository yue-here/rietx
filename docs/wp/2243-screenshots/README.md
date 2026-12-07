# WP-2243: the First fit step and the shared zoom

Review pictures for `../2243-the-series-workflow.md`, tasks 9 and 7a. Each picture is the
rebuilt page at `/next`, 1440 × 900 at one device pixel per CSS pixel, light and dark.

- `gui-1-patterns-*.png`: the Patterns step with five files, their temperatures typed in,
  and the axis named. First fit is the filled button and Run series is outlined beside it.
- `gui-2-first-fit-*.png`: the First fit step before the fit. It names the pattern, the
  model, the plan, the 2θ range and what the fit starts from.
- `gui-2-first-fit-running-*.png`: the same step while the fit runs. The fit was slowed by
  4 s so the status line and the gauge could be pictured.
- `gui-2-first-fit-done-*.png`: the step after the fit. Run series is now the filled
  button, beside Fit again and Open in Refinement.
- `gui-3-run-from-first-fit-*.png`: the Run step after a series started from the fit. The
  first row's Started from reads "first fit".
- `gui-2-first-fit-stale-*.png`: the First fit step after the Order was set to Last to
  first. The walk now starts at ramp4, so the fit of ramp0 no longer seeds the series.
  Open in Refinement is disabled, because ramp4 is not the project's own pattern. Its
  title, which a screenshot does not show, reads "ramp4 is not this project's pattern".
- `gui-4-zoom-map-*.png` then `gui-4-zoom-pattern-*.png`: a drag across the Map zooms it
  to about 10.5-14.5° 2θ, and the Pattern tab then opens at the same zoom.

The GUI ran a project of five simulated LaB6 patterns (`tests/test_sequential.py`'s ramp)
through `rietx.gui.GuiSession`, and every state was reached by clicks in chromium. Taken
2026-12-01 on macOS (arm64) with the chromium that `tests/test_watch_browser.py` finds,
against the dist this branch commits, with `RIETX_STATE_DIR` pointed at a temporary
directory. The script is `shots.py` in the runner's scratch directory.

## Task 13: the four steps and both graphs

A second project, taken 2026-12-02 the same way. Its ten patterns are a simulated cell ramp
of LaB6's atoms in P m m m, with b 0.04 % and c 0.08 % longer than a, so the three lengths
share one Trends panel. Each file carries a TEMP line in its heading, 300-525 K. The seventh
file was written at twice the step and the ninth stops at 18° 2θ. The script is
`lane13_shots.py` in the runner's scratch directory.

- `gui-5-patterns-agreement-*.png`: the Patterns step with the ten files. Each temperature
  came from its file's heading. Two warning lines name the range and the step the files
  disagree on, and More settings is open on the quoted 2θ range and excluded regions.
- `gui-6-run-both-*.png`: the Run step after a Both run. The second walk's Rwp sits beside the
  first, followed by the largest walk gap at that pattern: under 0.1 esd for the first eight,
  then 26.9 and 163.0 esd at 500 and 525 K.
- `gui-7-results-*.png`: the Results step with Save table… in its foot.
- `gui-8-trends-*.png` then `gui-8-trends-lines-*.png`: Trends with a, b and c in one panel,
  Lines off and then on, against the pattern index. Redrawn 2026-12-03 after Q5 and Q6:
  b and c take the page's own blue and green, and each line stops short of its markers
  (the earlier pictures are `task8a/q5-before-*` and `q6-before-*`). With Lines on, the
  second walk's dashed line crosses the first between patterns 9 and 10. The two walks
  disagree there on which length is a and which is b, which is the 163 esd gap.
- `gui-9-map-*.png`: the Map of the observed counts. The ninth row is blank past 18°.

## Task 10: what each pattern refines

Taken 2026-12-07 the same way as the first section, by `shots10.py` in the runner's scratch
directory, on five patterns of the LaB6 ramp with their temperatures typed in.

- `gui-10-refined-*.png`: the Patterns step under "Refined in each pattern": LaB6's scale
  and cell, the background, the zero shift and the profile, every one ticked, which is the
  series call's default. An unticked group is held on every pattern at the value the
  series starts from. The step lists only groups the project's plan frees.

Two things to look at, both affordances the blind check sent to this review:

- A group the project's plan never frees has no row. The plan in these pictures frees all
  five, so every row shows. The alternative is a disabled row, as Q4 chose for Open in
  Refinement.
- The heading carries no tooltip. The prototype's tooltip said "the rest keep the first
  fit's values", which series rule 1 makes false for a parameter in no group. A corrected
  sentence sits in the Series ? box's Patterns item instead.
