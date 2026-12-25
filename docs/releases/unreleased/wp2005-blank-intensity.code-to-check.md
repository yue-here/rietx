- **A reflection the fit never measured has no intensity in the reflection table** (WP-2005). After a Pawley or a Le
  Bail fit, `ReflectionRow.intensity` and `relative_intensity` are `None` where no emission line of the reflection is
  centred between the ends of the data, and the written table leaves the cells empty. They held a number no point
  measured: a Pawley restraint's, or Le Bail's start value. In the history, a Pawley fit's `ReflectionState.stderr` is
  infinite for them, and the intensity stays, because a restored fit starts from it. Code that sums or sorts the column
  must skip `None`. `PAWLEY_OFF_DATA_RIDGED` still names them.
