- **A joint fit refines preferred orientation per pattern** (WP-2003). `refine_joint` and
  `JointRefinement` used one March-Dollase r, or one set of spherical-harmonics
  coefficients, for every pattern. Each pattern now has its own, because the same powder
  sits differently in different holders. The rows are
  `pattern.0.phases.0.preferred_orientation.r` and `pattern.1.phases.0.preferred_orientation.r`
  (and `pattern.0.phases.0.texture.c2_0`), so a script that reads the bare
  `phases.0.preferred_orientation.r` raises `KeyError`, and `refit(result=)` refuses a joint
  result saved with the shared row. For patterns taken on one mount, pool the orientation
  with `declare=rx.Declaration(shared=["phases.*.preferred_orientation.*", "phases.*.texture.*"])`,
  which gives the 1.14 fit. On a synthetic calcite pair, a flat plate at r = 0.80 and a
  capillary at 1.05, the shared r put the two scales off by +2.6 and −1.7 %. A starting
  structure per pattern may now differ in its orientation axis, or leave the correction out.
