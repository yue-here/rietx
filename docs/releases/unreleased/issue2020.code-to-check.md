- **`DistortionTotal.driving` is `DistortionTotal.primary`** (#2020), the word `IrrepModes.primary` uses for the same test: whether a displacement inside the block alone has the child's own group.
  The old attribute is refused: reading `.driving` raises an error naming `primary`.
  A result file written by 1.13.0 reopens with its `driving` key read as `primary`, as a `driving=` keyword is, since the two cannot be told apart; 1.13.0 refuses a result this release writes.
  `DistortionCandidate.driving`, the irrep a candidate was built from, keeps its name.
  No number moves.
