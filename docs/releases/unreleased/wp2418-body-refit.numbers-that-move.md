- `JointRefinement.refit(data, result=saved)` on a fresh object starts a rigid body at the saved fit's orientation and torsion angles.
  It started from the ones the object was built with, because a result's rotation and torsion rows read zero.
  A body started 10° off jumped by up to 0.47 Å, and one held in the new object stayed there: a joint fit of Rwp 0.011 came back converged at 0.74.
- A joint fit with a body's turn, origin or cell declared per pattern reports each pattern's atoms, as `pattern.1.phases.0.atoms.C1.x`.
  It reported pattern 0's coordinates under the shared name, for every pattern.
