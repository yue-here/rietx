- **A message that a value moved prints two numbers that differ** (WP-2005).
  `LINEAR_RESTRAINT_STALE` could print an occupancy as `0.5 -> 0.5`, and `RESTRAINT_BODY_CONTACTS_UNCHECKED` a torsion the same way. Both now add digits until the two numbers differ.
