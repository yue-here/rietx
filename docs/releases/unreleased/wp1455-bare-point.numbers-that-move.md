- **A number in a TOPAS `.inp` may end at its point, as in `1.e-3`** (WP-1455).
  `scale 1.e-3` read as 1.0 with no word, and so did a cell, a coordinate, an occupancy, a B, a wavelength or a `prm` written that way. They now read as written. A number inside an equation was already right.
  A value written `` 5.` `` lost the refine flag its backtick states, `max 5.` set no limit, and `LP_Factor(26.)` was not read. A `bkg` list ended at its first such number. All four now read.
