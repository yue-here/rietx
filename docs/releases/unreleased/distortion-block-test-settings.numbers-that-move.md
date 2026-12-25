- **`distortion_block_tests` refits with the settings of the fit it is compared with.**
  Its refits took only the convergence test from your fit. A fit with a wider
  `window_slack_deg`, or with `closing_window_tol`, has its χ² read on wider peak
  windows, and ΔBIC counted the difference as the held block's. On three simulated
  SrTiO₃ neutron patterns with no octahedral tilt, ΔBIC for the tilt was 59 to 106 with
  `mccusker_structural` and `closing_window_tol=1e-3`, and 9 to 38 with
  `window_slack_deg=0.5` in the plan. It is now −7.4 to −7.8 with either, the
  charge of one parameter. Run the test again if your fit set either, or freed a magnetic
  width, which turns `closing_window_tol` on. The refits now also
  take the fit's `restraint_weight_scale`, `correlation_guard` and `phase_support_sigma`.
  A fit that leaves the settings at their defaults gives the same numbers as before.
