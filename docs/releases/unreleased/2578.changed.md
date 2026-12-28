- `refine_joint(..., staged=False)` now frees everything at once, as `JointRefinement.fit(..., staged=False)` does.
  It accepted the argument and ran the plan in stages (#2562).
