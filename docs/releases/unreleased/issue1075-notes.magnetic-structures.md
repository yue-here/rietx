- `summary(deliverable="magnetic")` now reads a warning on a declared hump or extra peak
  (`instrument.extra_components.*`) as a warning, where it printed a note. Such a component
  takes counts under a magnetic line as the background does. The usual ones are `BOUND_HIT`
  and `FLOOR_HIT`. (#1075)
- **A move in the history keeps two findings on a moment.** `PLAN_FREES_NO_MOMENT` is stored
  on the last step of a fit, so a step written by an earlier release has none.
  `MAGNETIC_SITE_CHARGE_NOT_STATED` is read again from the step's model, on an old project
  too, and `Refinement.run_stage` now gives it as `fit` does. (#1075)
