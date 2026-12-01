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
