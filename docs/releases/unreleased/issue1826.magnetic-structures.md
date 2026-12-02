- `magnetic_supercell` builds a child cell of any size. It refused one 18 or more parent
  cells long on one axis ("found 17 integer lattice cosets"), so a one-axis commensurate
  approximant of an incommensurate k such as Ca₂CoN₂'s `23a,b,c` at k = (13/23, 0, 0) could
  not be stated. `lattice_cosets` now tests a class exactly and completes any class its
  search does not reach from the group itself. Every child cell that built before comes out
  identical, atom for atom and in order (issue #1826).
