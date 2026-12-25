- A bond, angle, tether, anti-bump, planarity or torsion restraint names its atoms by site label:
  `BondRestraint(atom_i="P3", atom_j="O5", target=1.54, sigma=0.01)`. A number there, the atom's place
  in the list, raises where the restraint is built and says where to find the label.
  `anti_bump_restraints(atoms=...)` and the pairs `stale_anti_bump_pairs` returns are labels too, and
  so is `RestraintRow.atoms` in a new result. `ValueRestraint.path` has not changed.
- `Refinement.edit` refuses a change that takes away the label of an atom such a restraint names and
  brings in a new atom at once, since it cannot tell a rename from a removal. Make one change per edit. A plain rename
  takes the restraint with it, and a warning says so.
