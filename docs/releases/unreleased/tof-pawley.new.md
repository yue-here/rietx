- **Pawley on a time-of-flight bank** (issue #1982).
  `Refinement.fit(data, mode="pawley")` refines one free intensity per reflection of a bank with its cell, calibration, peak shape and background, with the esds, merged coincidences and overlap reports a 2θ scan's Pawley fit has.
  An intensity is the peak's area before the incident spectrum and the channel width multiply it.
  A reflection past the end of the data whose intensity the data do not determine is left out of the reflection list, and `PAWLEY_OFF_DATA_UNDETERMINED` names it with its value and esd.
  Refused by name: Le Bail on a bank, a Pawley phase beside Rietveld phases, and a joint Pawley fit holding a bank.
  A joint Pawley fit holding a bank raised `ValueError` before and raises `NotImplementedError` now.
  The incident spectrum's coefficients are held under Pawley, as the phase scale is.
- **A Rietveld fit of a bank reports R(Bragg) and R(F) per phase** (issue #193), on `RefinementResult.phase_agreement` and on each bank's `PatternResult.phase_agreement` in a joint fit.
  Both lists were empty on a bank before, because the observed-intensity partition was not written there.
