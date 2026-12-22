- Under the default LM driver, a Stephens strain block that starts a stage
  outside the physical cone is now moved onto the isotropic ray before the
  stage solves, at the stage's `strain_seed` (1000 ppm where it names none).
  `StageResult.strain_start_moved` keeps the values it held when the stage
  first moved it, and `seeded` the values written. Before, the driver fitted such a block with no cone for the
  whole plan, and nothing but `STEPHENS_STRAIN_NOT_POSITIVE` showed it: on
  round-robin brucite 19 of 43 reflections ended outside. A joint fit moves a
  shared block on pattern 0's ray. `solver="trf"` moves nothing. The
  `STEPHENS_STRAIN_NOT_POSITIVE` suggestion no longer says to restart the
  block by hand under LM.
