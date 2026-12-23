- `Structure.from_cif` reads a bare symbol of a group with two origin choices
  (`F d -3 m`, `P n n n`, `I 41/a m d` and the 21 others) in origin choice 1 when
  neither the file's operator loop nor its Hall symbol fixes the origin (both absent, a
  `?` placeholder, or an entry the reader cannot use), as a symbol typed into a `Phase`
  already was, and reports `SPACE_GROUP_SETTING_ASSUMED` with the cell contents each
  origin implies. Such a file was read in origin choice 2 before, silently at read and
  at fit. A file in origin choice 2 coordinates now needs its setting stated: an
  operator loop, a Hall symbol or a symbol such as `'F d -3 m:2'`, in either H-M tag.
