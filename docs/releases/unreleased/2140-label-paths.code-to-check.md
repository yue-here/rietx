- **A parameter's name holds the atom's label, where it held the atom's place in the list** (WP-2140).
  Biso of fluorapatite's fourth atom was `phases.0.atoms.3.biso` and is `phases.0.atoms.F4.biso`.
  Reordering, adding or removing atoms no longer changes which atom a name means. No fit moves.
  What to change in a script:

  1. Write `phases.0.atoms.F4.biso` for `phases.0.atoms.3.biso`, in each call, plan, tie, hold and
     `ValueRestraint` path. `[a.label for a in structure.phases[0].atoms]` lists the labels in order.
  2. A pattern over every atom, such as `phases.*.atoms.*.biso`, needs no change.

  3. A pattern that mixes digits and wildcards (`atoms.1*`, `atoms.[0-3]`) matches labels now. Write one name for each atom.

  A name that still counts is refused before any work, and the message gives the name to write.
  A pattern as in 3 is not refused. Where it matches no atom, the fit reports it as `STAGE_PATH_UNKNOWN`.
  Every output that names a parameter spells it the new way: `Refinement.parameters()`,
  `RefinementResult.parameters`, a diagnostic's `where`, the report and the exported tables.
  A `ParametricEquation` over a pattern of atoms names each member the same way (`B_F4_biso`, once `B_3_biso`).
  A `RefinementResult` or `SeriesResult` saved before keeps its own names.
  Renaming an atom changes its names, and a plan you saved keeps the old one. A stage that names it, or
  a pattern over it such as `phases.0.atoms.F4.dof.*`, refines nothing there and `STAGE_PATH_UNKNOWN` says so.
  A label assigned in place (`phase.atoms[3].label = "F1"`) that repeats another is refused at the next call.
