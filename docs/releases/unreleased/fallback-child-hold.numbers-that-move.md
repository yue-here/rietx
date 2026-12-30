- `solve_magnetic` on a class the parent's group cannot state (for example a
  class-lowering propagation vector): each trial's ΔBIC, moduli and child Biso move,
  since the child cell and per-copy Biso no longer refine. On Ba₂FeSbSe₅ at 1.5 K (G4.1)
  the winner's two Fe orbits read 5.65 and 0.01 μ_B before. They now fold into one pair,
  and its quadrature sum, 5.44(18) μ_B, is the measured number: 3.85(13) μ_B each if the
  two are equal, which the data do not say.
- `solve_magnetic` can name another class, or none. A P-1 class whose two moduli had no
  esd could not pass the support test, and can now win. A class named before may now come
  back as one of several tied classes, with the verdict `"abstained"` and no winner: on
  one nuclear model, a class and a P-1 class nested in it can fit equally well.
- `solve_magnetic(tie_to_parent=True)` on a supercell in which each parent atom has one
  child atom (for example I 4/m m m at k = (1/2, 1/2, 0)): the child cell is now held, as
  the option says. It refined before, because the hold was applied only where there were
  Biso to tie. ΔBIC and moments move accordingly.
- `solve_magnetic` with a `plan=` that frees the lattice strain of a tied child
  (`phases.*.parent_cell.strain.*`, which `*cell*` matches): the strain is now held with
  the cell. It moved the cell before under `tie_to_parent=True`.
