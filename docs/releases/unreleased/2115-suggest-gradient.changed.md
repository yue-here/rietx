- `ParameterCandidate.gradient` is the slope of χ² with the free parameters re-solved, the χ² the
  candidate's `gain` is read on. It held them where they were, so after `set_values` it could point
  the other way from the gain, and a width its floor stops read as one that wants to grow. After a
  fit the two agree in sign.
