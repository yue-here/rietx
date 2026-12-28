- **A time-of-flight bank's starting model can be looked at without a fit** (WP-2328).
  `Refinement.evaluate(data)`, `Refinement.reflection_table(data)`, `Refinement.background(data)` and `Refinement.qpa(data)` refused a bank's pattern. They now return what they return for a scan.
  All four take `tof_limits`, in µs. On a bank, `two_theta_limits` is refused, as `fit` refuses it.
  `background` and `qpa` take `two_theta_limits` and `d_limits` too.
- **`Refinement.qpa(data)` reads the last fit's range, on a scan too** (WP-2328).
  After a fit on a range, it counted every phase with a line anywhere in the pattern. So a phase the fit could not see got a fraction from its starting scale. Pass a range to count another.
- **`Refinement.predict(data)` on a time-of-flight bank draws the fit's own curve** (WP-2328).
  It dropped the extra window width of a stage that declares `Stage.window_slack_deg`, on a refinement built with `history=False`.
