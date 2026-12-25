- `reduce_cell` raises `ValueError` when the cell's six numbers no longer fix a lattice in
  float64 (#2283): its volume is not finite and positive, or the reduction comes back as a
  cell whose volume is not. It returned the cell unreduced, or one thousands of Å long, or on
  some oblique cells the right one, with nothing said to tell them apart. `standard_setting` raises `ValueError` naming the re-set to try,
  `change_basis(phase, P)` with P printed, where it said "this is a bug" or gave gemmi's
  "Impossible angle". On a triclinic phase whose cell the Niggli step can no longer reduce, it
  raises `ValueError` naming that step and a fix, where it returned a wrong cell with nothing
  said: for one re-set, 0.17 Å off on x86-64 and unreduced, thousands of Å long, on macOS
  arm64.
