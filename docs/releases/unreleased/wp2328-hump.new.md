- **A hump on a time-of-flight bank is checked against the bank's own width** (WP-2328, #1548 review follow-ups).
  `HUMP_TOO_NARROW` now runs on a bank in µs: a declared hump narrower than `HUMP_MIN_WIDTH_MULT` (4) times the bank's instrument FWHM at its flight time, the back-to-back peak with no sample width, is reported as it is on a scan.
  A bank's hump given no width keeps the 5.0 default, read as 5 µs, and is reported too, with a message saying the width is the default and a suggestion to give it.
