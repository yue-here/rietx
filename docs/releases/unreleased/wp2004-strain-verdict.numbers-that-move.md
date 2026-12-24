- **The report's directional-strain verdict weighs evidence** (WP-2004). `StrainAnalysis.detected` asked three
  unsourced limits: half of the width variation explained, a broadest-to-narrowest ratio of 1.3, and six reflections.
  It now asks whether the evidence for a Stephens block over one isotropic width is very strong: a difference of 10 in the
  Bayesian information criterion (Kass & Raftery 1995), with Hamilton's (1965) test agreeing.
  `StrainAnalysis.delta_bic` is new and carries that number. On 2 600 simulated isotropic patterns with few lines, it
  calls 1 directional where the limits called 104. A planted ratio of 1.2 is found in 22 of 24 simulated patterns,
  where the limits found 2. On 9 to 11 lines it misses more weak strain: 845 of 1 600, against 1 338.
  A wrong zero or cell can still read as direction (7 of 168 fits, against 14). Among the eight standards of
  `rietx compare`, `detected` changes on the 11-BM LaB₆ capillary pattern alone, to True, at a ratio of 1.47.
