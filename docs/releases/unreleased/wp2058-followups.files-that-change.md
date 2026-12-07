- `write_fullprof_pcr` writes a bound on a free lattice parameter or on a free
  `Biso`, as an `Nre` hard limit on that parameter's codeword, so a `.pcr` written
  from a bounded `Structure` now has `Nre` above 0 and one limit line per bound
  after the phases. FullProf holds the parameter inside the limit, and
  `to_structure` reads the same bound back. 1.13.0 wrote `Nre = 0` and dropped
  every bound, including the ones its own `.pcr` reader had set. A bound no limit
  can carry is named by the new info code `FULLPROF_LIMITS_NOT_WRITTEN`.
