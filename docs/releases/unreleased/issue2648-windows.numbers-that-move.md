- **Two fits that rietx compares are read on one set of peak windows** (#2648). A fit cuts each peak
  where 2 % of its area is left, at the widths its last stage started from. A refit moved that cut by a channel,
  and χ² moved by up to 6 with nothing added to the model. `compare_freed` now reads the
  restricted fit's χ² on the fuller fit's windows, so `chi2_restricted` and `delta_bic` can move by a
  few units. The refits of `profile_interval`, `profile_fraction`, `compare_rivals`,
  `predict_then_verify` and `distortion_block_tests` take the windows of the fit they are read against.
  A fit with a magnetic phase is compared as before.
- The ends of a `profile_interval` on a peak width moved by 0.4 to 0.7 esd (rms) on simulated patterns, towards the value ± 1.96 esd on a
  well-determined width. The interval takes about a third fewer refits there, and `fit_is_minimum` no longer reads `False`
  on a converged fit for this reason.
- A fit's own χ², Rwp, values and esds do not change. To compare two fits by hand, give both plans
  `closing_window_tol=1e-3`.
