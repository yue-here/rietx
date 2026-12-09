- **A time-of-flight bank's reflection table, its file and its refinement CIF are written** (WP-2328, #1985).
  `Refinement.reflection_table()`, `write_reflection_table()` and `write_cif()` raised `AttributeError` after every converged bank fit.
  A bank's row is one reflection placed by `ReflectionRow.tof`, its flight time in µs, with `wavelength` and `two_theta` `None`; its file takes a `tof` column where a scan's has `line`, `wavelength` and `two_theta`.
  The CIF's `_refln` loop holds each reflection's d and |F|², as for a scan.
  `RefinementResult.plot()` with no `x_axis` now draws a result on its own abscissa, so the bare call draws a bank against flight time instead of raising; a scan's default is 2θ as before.
