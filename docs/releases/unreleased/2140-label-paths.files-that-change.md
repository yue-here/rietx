- Projects, histories and `.rxt` files that name an atom by its place open with the label in that place,
  and refit to the same numbers. The `.rxt` header reads `rxt 2`. An `rxt 1` file is still read, against
  the atoms of the open project. A file you did not edit changes nothing when it is applied: its Le Bail passes,
  its `@` marks and its `held` words mean what they did in 1.14. The one exception is a plan that numbers atoms, in a
  file saved before the atom list was reordered. Its numbers are read against the list you have open. A stored pattern whose digits and wildcards mix (`atoms.1*`) becomes one
  name for each atom it reached. One that reached no atom only because places stood there (`atoms.O*`) is left
  out, and `HISTORY_ATOM_REFERENCES_KEPT` names it. An older rietx cannot read what this one writes.
