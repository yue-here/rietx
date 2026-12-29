- **`phase_agreement.n_reflections` counts a reflection the atoms cancel in** (WP-2018).
  It counted where the calculated intensity was a rounding above 0 and not where it was exactly 0.
  A distorted perovskite read 515 or 516 for starts 1e-14 apart, and a magnetic one 67 or 76 of 86.
  Every reflection measured on its primary line now counts, as the manual says.
  `r_bragg` and `r_f` do not change, since such a reflection adds nothing to either sum.
