- **A reflection the fit never measured has no intensity in the reflection table** (WP-2005). After a Pawley or a Le
  Bail fit, `ReflectionRow.intensity` and `relative_intensity` are `None` where no emission line of the reflection is
  centred between the ends of the data, or no fitted point lies under any of its lines, as inside an excluded region.
  The written table leaves the cells empty too. They held a number no point
  measured: a Pawley restraint's, or Le Bail's start value. In the history, a Pawley fit's `ReflectionState.stderr` is
  infinite for them, and the intensity stays, because a restored fit starts from it. Code that sums or sorts the column
  must skip `None`. `PAWLEY_OFF_DATA_RIDGED` still names those past the ends of the data.
- `Refinement.extracted_phase` leaves a reflection inside an excluded region out of its table (WP-2005). The table held
  Pawley's start value for it. A later fit whose data reaches the top of that peak is refused, naming it. A phase that holds such a
  table has no `f_squared` and no `intensity` for a reflection the table lacks, where the reflection table read 0.
