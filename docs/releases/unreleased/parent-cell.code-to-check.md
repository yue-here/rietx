- **A stated parent cell is read one way: the group's metric imposed inside the parameter table's band, refused past it.**
  `isotropy.candidates(cell=)` used the lattice it was given unchecked, so a P n m a lattice with γ = 90° − 1e-8 rad gave 186 absences where the group gives 204, and a hexagonal lattice typed to nine decimals gave 754 for 774, with no word.
  It now reads `cell=` as `distortion_candidates` reads a parent phase's cell (`metric.read_stated_cell`): a group named by a symbol has its ties and fixed angles imposed within `SYMMETRY_LENGTH_RTOL` and `SYMMETRY_ANGLE_TOL_DEG`, as its parameter table reads it, and a group stated by an operation list has the Reynolds average over its operations imposed, accepted and refused at the drift its symbol is.
  The move is recorded on `CandidateSet.cell_reading` and `DistortionCandidate.parent_cell_reading`.
  Code that passed a placeholder of another crystal system (a `diag(5, 6, 7)` lattice under a tetragonal group) now gets a `ValueError` naming `cell=`.
  A parent stated by an operation list, refused past 1e-9 (relative) on the distortion path before, is accepted to the band its symbol is.
  `isotropy.structure_factors`, which every absence count passes through, refuses a reflection list whose lattice the candidate's operations do not keep past round-off (`metric.METRIC_ROUNDOFF`); build it on `candidate_set.lattice`.
