- `Refinement.check_rigid_bodies` no longer warns `RIGID_BODY_MISFIT` (WP-2018). The warning fired
  below p = 0.001 and above ΔBIC = 10, two limits rietx chose. Read `p_value`, `delta_bic` and
  `deviations` on each row of `check_rigid_bodies(data).rows`: a small p with a positive ΔBIC favours
  the released atoms, and is a reason to check the template against its source. The `alpha` and
  `bic_threshold` keywords, `BodyMisfitRow.fires`, `MISFIT_ALPHA` and `MISFIT_BIC` are removed. For
  the old test on a row whose two refits converged, write
  `row.p_value is not None and row.p_value < 1e-3 and row.delta_bic > 10`.
  `f_statistic` and `p_value` are now `None` where the test has no degrees of freedom. They were 0
  and 1.
