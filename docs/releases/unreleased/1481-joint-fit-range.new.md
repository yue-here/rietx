- A joint fit says which part of each file it fitted. `PatternResult.fit_range` holds the record a
  single fit has on `RefinementResult.fit_range`: the file's range, the limits and excluded regions
  as asked and as applied, and what each cut left out. `RefinementResult.for_pattern` carries it,
  and a CIF written from a joint result with no pattern states the measured range. `rx.replay`
  gives the record of the fit that made the step. A time-of-flight bank still has none (#1481).
