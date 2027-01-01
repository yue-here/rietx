- **A series records each constraint it dropped.** `SeriesEntry.dropped` lists the ties and
  restraints a pattern was fitted without, because `prepare` or `constrain` removed what they
  named or because symmetry sets the tied parameter on that pattern. Before, only a Python warning said so, and it did not name the pattern.
