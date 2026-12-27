- **`rietx.report.compare_freed` raises `ValueError` for two fits that cut their peaks differently** (#2648).
  A closing stage on one of two fits moves the difference of their χ² by about 22 with nothing added to the model. With it on
  the fuller fit alone, ΔBIC favoured a parameter that is truly zero in 11 of 12 simulated pairs. The error ends in
  the `run_stage` call that solves the looser fit again on the tighter cut. To avoid it on a branch of a fit with
  a closing stage, pass `window_area_tol=ref.result_.stages[-1].window_area_tol` to the branch's `run_stage`.
