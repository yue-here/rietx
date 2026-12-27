- **A powder CIF's raw counts are divided by its beam monitor** (WP-2418).
  `_pd_meas_counts_total` beside a `_pd_meas_counts_monitor` or `_pd_meas_intensity_monitor` that changes along the
  scan is now divided by each point's monitor count, σ included, and multiplied by the median one.
  `PATTERN_COUNTS_DIVIDED_BY_MONITOR` says so. Such a scan was fitted undivided, so its fit moves. The end of a
  scan with a position-sensitive detector, which fewer detector positions reach, no longer reads low.
  A `_pd_meas_intensity_monitor` beside a varying counting time may be a rate, so it is reported and not used.
