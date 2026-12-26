- **A powder CIF that states its 2θ as a constant-step range now reads.** The dictionary lets
  `_pd_meas_2theta_range_min`, `_max` and `_inc` (and the same under `_pd_proc`) stand in for the
  2θ column. The number of intensities has to fit the range or the file is refused, giving both.
  A powder CIF with no 2θ is refused by what it has instead: times of flight, d-spacings or Q.
- **A powder CIF with a 2θ column and fewer points than it states says so** with
  `PATTERN_FEWER_POINTS_THAN_DECLARED`.
