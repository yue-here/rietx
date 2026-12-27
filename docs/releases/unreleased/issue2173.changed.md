- The refusal for too many reflections names a third cause, a large cell fitted to a high resolution, and the
  way on: cut the range with `PatternData.crop` or `excluded_regions` (#2173). On a time-of-flight bank it gives
  the flight time the range starts at beside d_min, where it printed a wavelength and a 2θ no one had set.
- In a fit, that refusal gives the number to type: the flight time to start the range at, or the 2θ to end it
  at. Where no narrower range would fit, it says so and names the cell as the likely fault (#2173).
- On a time-of-flight bank, the warning that capillary absorption is beyond its published range
  (`ABSORPTION_MU_R_OUT_OF_RANGE`) names the flight time to end the fitted range at. It offers a shorter
  range only where one helps (#2173).
