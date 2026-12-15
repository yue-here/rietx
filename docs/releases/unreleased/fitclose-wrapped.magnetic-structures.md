- A child refined on mode amplitudes that converges with some atoms a lattice translation
  from the structure its amplitudes describe now reports that structure's distortion
  totals. `RefinementResult.distortion_totals` decomposes the fitted structure as
  `mode_amplitudes` decomposes a child, so `a_tau`, `esd`, `t2` and
  `largest_displacement` no longer read block norms of 9 to 49 Å off a crystal whose atoms
  moved under 0.5 Å. One `info`, `DISTORTION_LATTICE_SHIFTED`, names each translated atom,
  and its suggestion writes the decomposed amplitudes back with `set_values`. Every other
  landing reports exactly what it did before.
