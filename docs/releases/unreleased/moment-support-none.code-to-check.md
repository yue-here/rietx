- **`MomentRow.supported` and `MomentRow.pair_supported` are `None` when nothing
  tested them.** A modulus with no esd (held, or not in the covariance) carried
  `supported=False`, which reads as a measured
  absence, though `MomentEvidence.supported` was already `None` for it. A
  degenerate pair whose quadrature sum had no esd read `pair_supported=True`, so
  a class could pass `solve_magnetic`'s support gate on a sum nothing had
  measured. Both are now `None`: the class gains no support from that row, and the
  trial table prints "(not tested)" for it. Code that tests `supported is False`,
  or `not row.supported`, for "the data do not support this moment" should handle
  `None` as untested. A NaN modulus or esd is `None` too, in
  `MomentEvidence.supported` as well, where it read `True`.
- **`solve_magnetic`'s "nothing to solve" sentence claims nothing about a moment
  it did not test.** With a `plan=` that freed no moment, every modulus stayed at
  its starting value and the sentence still said each was at its floor and the
  pattern looked unmagnetised. It now says that no moment was tested, and that the
  plan freed none. The verdict and the ranking are unchanged.
