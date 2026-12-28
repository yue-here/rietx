- A bond, angle, tether, anti-bump, planarity or torsion restraint names its atoms by site label:
  `BondRestraint(atom_i="P3", atom_j="O5", target=1.54, sigma=0.01)`. A number there, the atom's place
  in the list, raises where the restraint is built and says where to find the label.
  `anti_bump_restraints(atoms=...)` and the pairs `stale_anti_bump_pairs` returns are labels too, and
  so is `RestraintRow.atoms` in a new result.
- In `Refinement.edit`, a renamed atom takes its restraints and ties with it, and a warning says so. This holds
  whatever else the edit adds, removes or moves, as long as the atom keeps everything but its label and no other atom takes the old one.
- `Refinement.edit` refuses a change that takes away an atom a restraint or a tie names and brings in an atom that is
  not that one unchanged, since it cannot tell a rename from a removal. Make one change per edit.
  Start each one from a copy of `ref.structure`, since a structure kept from before the fit holds other values.
- `Refinement.fit` and `run_stage` refuse a tie on an atom that is no longer in `ref.structure`. The fit ran without
  the tie before, with a warning. Release it with `untie`.
