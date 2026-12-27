- **The table of a series has a row for a pattern that failed** (WP-2243). `to_table()` and `write_csv()`
  left it out, so a temperature that would not fit read as one never measured. Its status is `failed` and
  its other numbers are blank, so a table can hold more rows than `entries`. The coordinate is
  `SeriesFailure.x`, which is new.
- **The GUI's `Save table…` holds what the Results step plots** (WP-2243). The weight fractions with their
  esds and R_Bragg follow the columns it already had.
