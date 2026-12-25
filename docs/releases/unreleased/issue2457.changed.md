- `solve_magnetic` now says when k = 0 went untested. Where residual peaks sit on nuclear lines and a
  stray peak sends the k step to the satellite ranking, or to no candidate, `k_reason` counts them.
  They are a nuclear misfit or a k = 0 structure, and `k=(0, 0, 0)` tests it (#2457).
