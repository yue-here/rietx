- `Structure.from_cif` reports `SPACE_GROUP_SETTING_ASSUMED` for a bare symbol of a
  group with two origin choices (`F d -3 m`, `P n n n`, `I 41/a m d` and the 21 others)
  when the file states no operator loop and no Hall symbol, as a symbol typed into a
  `Phase` already did. Such a file is still read in origin choice 2. It was silent before,
  at read and at fit, even when the coordinates were origin choice 1.
