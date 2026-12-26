- **`HUMP_TOO_NARROW` no longer runs on an angle-scanned pattern** (WP-2004). It warned about every declared
  background hump narrower than four instrument peak widths, a limit of rietx's own, and a real feature can be three
  widths wide. `RefinementResult.hump_width_ratios` now holds each hump's fitted width divided by the instrument's at
  its position, keyed by its `fwhm` path, and rietx passes no verdict on it. A joint fit has the table per pattern, on
  `patterns[h].hump_width_ratios`, and a series per entry. Code that looks for the code on a scan finds nothing: read
  the ratio, since a hump near 1 may sit on a line of an undeclared phase. A time-of-flight bank still warns.
  `GuardFinding.narrow_hump` takes no `bank` argument.
