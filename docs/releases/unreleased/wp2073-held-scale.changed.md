- **A weight fraction says when its scale was not refined** (WP-2073).
  `PhaseQuantity.conditional_on` now lists the phase's own scale where the fit did not refine
  it: you held it, set `vary=False`, or ran a plan that never freed it. 1.14.0 left it out, so
  the list read `[]` beside a fraction computed from the value you typed. A scale on a bound is
  listed too. A scale tied to a refined one is not. The `#` caveat in the QPA table and
  `QPATrajectory.conditional_on` follow, and the caveat no longer names a phase that has no
  fraction. No fraction and no esd changes.
