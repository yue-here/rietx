- **A GSAS bank of `ESD` records no longer declares `intensity_basis='counts'` by its layout** (#1980).
  An `ESD` record's (intensity, esd) pairs can hold a density as well as a count, so the reader now treats the layout as it treats `FXYE`: the basis comes from a `TIME_MAP` bintype or a `SaveGSS` bin-width header when the file has one, and is `None` otherwise.
  A 2θ `ESD` bank now reads with `intensity_basis` `None` instead of `'counts'`; a 2θ fit does not use the field, so no number moves.
  A flight-time `ESD` bank is a `TIME_MAP` one, which still declares counts.
  Code that reads `pattern.intensity_basis` off a 2θ `ESD` bank gets `None`: declare `'counts'` where you know the bank holds them.
