- `isotropy.analyse` no longer raises `ValueError: einstein sum subscripts string contains
  too many subscripts` when the Farkas dual's ascent overflows on a pair of candidates
  (issue #2256; seen on `P n m a` 4c at (1e-6, ¼, ½ − 2e-6), k = 0, d_min 1.5 Å). The
  draw gets no certificate and goes on to its remaining restarts, as it does when nothing
  can be solved. Every input that returned before returns the same verdicts.
