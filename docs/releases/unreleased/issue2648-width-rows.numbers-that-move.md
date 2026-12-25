- **A refit from a fit's own answer keeps a Gaussian width that sits on its floor** (#2648, WP-2084). rietx holds
  each reflection's Gaussian width variance at or above 1e-8 deg². Where the cell moved during a stage, a width on that floor began
  the next stage a hair under it, and nothing held it from then on. With `closing_window_tol=1e-3`,
  four refits of SRM 660c in a row each lowered χ², by 330 in all, and U, V and W slid by up to 3 esd. The stage
  now starts back on the floor, and the refits stay within 0.02 esd. Only a fit with a width
  on the floor changes. At the default settings the CPD round-robin mixtures move by 0.02 esd or less one by one and
  by up to 0.32 esd in a warm series. SRM 660c and fluorapatite are unchanged to the last bit.
