- `solve_magnetic` on a class the parent's group cannot state (for example a
  class-lowering propagation vector): each trial's ΔBIC, moduli and child Biso move,
  since the child cell and per-copy Biso no longer refine. On Ba₂FeSbSe₅ at 1.5 K (G4.1)
  the winner's two Fe orbits read 5.65 and 0.01 μ_B before. They now fold into one pair
  whose root mean square, 3.85(12) μ_B, is the measured number. A P-1 class whose two
  moduli had no esd was gated out as unsupported, and can now win.
- `solve_magnetic(tie_to_parent=True)` on a supercell in which each parent atom has one
  child atom (for example P 4/m m m at k = (1/2, 1/2, 0)): the child cell is now held, as
  the option says. It refined before, because the hold was applied only where there were
  Biso to tie. ΔBIC and moments move accordingly.
