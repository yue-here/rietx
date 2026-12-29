- **`phase_agreement.n_reflections` leaves out a reflection the atoms cancel in** (WP-2018).
  Such a reflection computes to exactly 0 or to about 1e-33 of the strongest, and it counted only in the second case.
  A distorted perovskite read 515 or 516 for starts 1e-14 apart, and a magnetic fit 88, 89 or 90.
  `r_bragg` and `r_f` do not change, since such a reflection adds nothing to either sum.
