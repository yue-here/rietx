- `MAGNETIC_WIDTH_MOVED_MOMENT` and `STAGE_FREES_MAGNETIC_WIDTH_WITH_MOMENT` are removed, with
  `report.schemas.MAGNETIC_WIDTH_MOMENT_SHIFT_SIGMA` (#1075). A fit no longer warns when releasing a
  magnetic width moved the moment by more than an esd, or when one stage frees a width beside the moment
  it first frees: the shift measures how strongly the width correlates with the moment, not whether the
  width is real. Both fits stay on the result, with no verdict: `RefinementResult.magnetic_width_rungs`
  holds, per moment (tied moments share a row), |m| and its esd with the widths held and with them free, Δ|m|, the widths and any
  other parameter free since the held fit and not in it, and is `None` when the plan never fitted the moment with the widths
  held. `MAGNETIC_WIDTH_UNMEASURED` no longer advises holding the width or quoting the released moment.
  `capabilities().schema_version` is 0.64 and `report_thresholds_version` 1.18.
