- Projects, histories and `.rxt` files that name an atom by its place open with the label in that place,
  and refit to the same numbers. The `.rxt` header reads `rxt 2`. An `rxt 1` file is still read, against
  the atoms of the open project. Its preset name and its Le Bail passes mean what they did in 1.14, so a file you
  did not edit changes nothing in the plan. A stored pattern whose digits and wildcards mix (`atoms.1*`) becomes one
  name for each atom it reached. One that reached no atom only because places stood there (`atoms.O*`) is left
  out, and `HISTORY_ATOM_REFERENCES_KEPT` names it. An older rietx cannot read what this one writes.
