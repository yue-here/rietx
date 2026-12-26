- **Two fits that rietx compares are read on one set of peak windows** (#2648). A fit cuts each peak
  where 2 % of its area is left. A refit moved that cut by a channel, and χ² moved by up to 6 with
  nothing added to the model. `compare_freed`, and the comparison `predict_then_verify`,
  `distortion_block_tests` and the rigid-body check carry, now read the restricted fit's χ² on the fuller fit's
  windows. Their χ² for the restricted fit and their ΔBIC can move by a few units.
- `profile_interval` runs its refits on the fit's own windows. The ends for a peak width moved by 0.4 to 0.7 esd
  (rms) on simulated patterns, towards the value ± 1.96 esd that a well-determined width should give. It takes about a third
  fewer refits there, and `fit_is_minimum` no longer reads `False` on a converged fit for this reason.
- Two fits share windows only where both ended on the same cut. A closing stage on one of the two moves the
  difference of their χ² by about 22 with nothing added to the model, enough to favour a parameter that is truly zero, and
  `compare_freed` cannot remove it. Give both plans one `closing_window_tol`. Where such a pair comes out of order,
  `COMPARISON_UNCONVERGED` now names the two cuts and this remedy.
- A fit's own χ², Rwp, values and esds do not change. A fit with a magnetic width is read on its own windows, as
  before. Moments without a magnetic width share windows like any other fit. To compare two fits by hand, give both plans `closing_window_tol=1e-3`.
