- **`solve_magnetic` refuses a `plan=` that fits no moment.** Such a plan left every
  moment at its starting value, and the answer was "nothing to solve", on a pattern
  with a real moment too. It now raises `ValueError` before any fit and names the path
  to free, `phases.*.atoms.*.moment.dof*`. A plan that fits a moment in some candidate
  classes and none in others is refused too, and the message names those classes. A
  plan that holds some of a class's moments and frees the rest still runs, and so does
  every call without `plan=`.
- **`solve_magnetic` answers `"abstained"` when no moment came back with an esd.** It
  answered `"nothing to solve"`, which is a statement about the specimen, though
  nothing had been tested. Where only some moments have no esd, the sentence counts
  them and no longer says that the pattern looks unmagnetised.
- **`MomentRow.supported` and `MomentRow.pair_supported` are `None` when nothing
  tested them.** A modulus with no esd (held, or not in the covariance) carried
  `supported=False`, which reads as a measured absence, though
  `MomentEvidence.supported` was already `None` for it. A degenerate pair whose
  quadrature sum had no esd read `pair_supported=True`, so a class could pass
  `solve_magnetic`'s support gate on a sum nothing had measured. Both are now `None`:
  the class gains no support from that row, and the trial table prints "(not tested)"
  for it. Code that tests `supported is False`, or `not row.supported`, for "the data
  do not support this moment" should handle `None` as untested. A NaN modulus or esd
  is `None` too, in `MomentEvidence.supported` as well, where it read `True`.
