- On a time-of-flight bank the fit range is now `tof_limits=(low, high)`, in µs. `two_theta_limits`,
  which used to hold those µs, raises `ValueError` on a bank before any work, and the message names
  `tof_limits` and `d_limits`. This holds for `fit`, `run_stage`, `suggest`, `refine`, a joint fit
  and `RefinementResult.plot`. In a joint fit of a scan and a bank, give each keyword a list with
  `None` for the other's patterns. A range that lies outside the pattern, on a scan too, is refused
  at the call with the pattern's own range; it was refused later, as "fewer than 10 points remain".
