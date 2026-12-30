- **A series can skip its moment intervals.** `refine_sequential(..., moment_intervals=False)`, or the
  same argument of `SequentialRefinement.fit`, skips the profile interval of each moment whose angle
  ended at a direction the pattern is even about. They take most of such a series' time, so this is
  for trying out a plan. No value, esd or support verdict changes, and `MOMENT_ANGLE_STATIONARY`
  says on each pattern that no interval was computed. The default still computes them. (#1075)
