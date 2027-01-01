- **A series records each tie and restraint it dropped.** `SeriesEntry.ties_and_restraints_dropped`
  lists the ones a pattern was fitted without, because `prepare` or `constrain` removed what they
  named or because symmetry sets the tied parameter on that pattern. Before, only a Python warning
  said so, and it did not name the pattern.
