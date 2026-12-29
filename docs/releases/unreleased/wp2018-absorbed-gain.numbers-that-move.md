- **`suggest` gives a candidate the free set already holds a gain of 0** (WP-2018).
  A width such as `phases.0.gauss_size`, with the instrument's widths free, leaves about 1e-6 of its column outside them, and that is the column's own error.
  Its `gain` read 0 to 6 by the last digit of a start value, and above the noise floor it could have joined a listed candidate as a tie, so that `best_or_none` returned `None`.
  `gain`, `gain_unbounded` and `gradient` are now 0 there, and the candidate stays in `non_separable`.
  The cut is √n of the column's own error, n being that column and the free ones, a Pawley fit's intensities left out.
  `SeriesEntry.held_shift_over_esd` is `None` for the same columns.
