- **A time-of-flight bank's starting model can be looked at without a fit** (WP-2328).
  `Refinement.evaluate(data)` and `Refinement.reflection_table(data)` refused a bank's pattern. They now return what they return for a scan.
  Both take `tof_limits`, in µs. On a bank, `two_theta_limits` is refused, as `fit` refuses it.
  After a stage that declares `Stage.window_slack_deg` on a refinement built with `history=False`, `Refinement.predict(data)` on a bank dropped that slack. It now draws the fit's own curve.
