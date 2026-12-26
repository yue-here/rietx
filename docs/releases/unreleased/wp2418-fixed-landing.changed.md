- A fit that carries an atom set to refine onto a position its symmetry fixes returns its result (WP-2418).
  Before, `fit` raised after it had converged, and `run_stage` and `refine_joint` returned a result whose report raised.
  The atom's coordinates have `vary` unset afterwards, and `SITE_DOFS_RENUMBERED` names the atom.
