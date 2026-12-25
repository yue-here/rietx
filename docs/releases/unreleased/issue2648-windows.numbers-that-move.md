- **Two fits that rietx compares are read on one set of peak windows** (#2648). A fit cuts each peak
  where 2 % of its area is left. A refit moved that cut by a channel, and χ² moved by up to 6 with
  nothing added to the model. `compare_freed`, and the comparison `predict_then_verify`,
  `distortion_block_tests` and the rigid-body check carry, now read the restricted fit's χ² on the fuller fit's
  windows. Their χ² for the restricted fit and their ΔBIC can move by a few units.
- `profile_interval` runs its refits on the fit's own windows. The ends for a peak width moved by 0.4 to 0.7 esd
  (rms) on simulated patterns, towards the value ± 1.96 esd that a well-determined width should give. It takes about a third
  fewer refits there, and `fit_is_minimum` no longer reads `False` on a converged fit for this reason.
- A fit's own χ², Rwp, values and esds do not change, and a fit with a magnetic phase is read on
  its own windows, as before. To compare two fits by hand, give both plans `closing_window_tol=1e-3`.
