- **`MomentRow.supported` and `MomentRow.pair_supported` are `None` when nothing
  tested them.** A modulus with no esd (held, or not in the covariance) carried
  `supported=False`, which reads as a measured
  absence, though `MomentEvidence.supported` was already `None` for it. A
  degenerate pair whose quadrature sum had no esd read `pair_supported=True`, so
  a class could pass `solve_magnetic`'s support gate on a sum nothing had
  measured. Both are now `None`: the class gains no support from that row, and the
  trial table prints "(not tested)" for it. Code that treats `supported is False`
  as "not supported", or `pair_supported is True` as "supported", should handle
  `None` as untested. A row whose esd exists gives the same verdict as before.
