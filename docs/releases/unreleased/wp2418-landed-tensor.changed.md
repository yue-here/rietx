- A fit that carries a split atom onto a special position returns its result where the atom's anisotropic
  tensor has a component the position forbids to one atom, such as U12 on a mirror (WP-2418). Before,
  `fit` raised after it had converged. The tensor is kept as fitted, later stages hold that component,
  and `SITE_MULTIPLICITY_KEPT` gives the tensor and the one a single atom there would have. A tensor you
  state on such a position is still refused. Restating the site as one atom replaces the tensor with the
  position's own, and a warning names both.
