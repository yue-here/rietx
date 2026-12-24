- **A fit whose Gaussian width reaches zero at some reflection no longer stops early** (WP-2317).
  Such a fit could freeze short of its minimum and still read `converged`. Most fits do not change. Of 351 test
  fits, 11 move a parameter by more than 0.1 of its reported esd, by 0.6 at most, in the axial
  ratio and the widths above all. No cell, Biso or scale moves by 0.1 esd.
  A fit started with its cell 2 % low finds its peaks slightly less often: 324 of 400 simulated patterns against 338.
- **A Gaussian size, strain, U or W that rests on that zero reports no esd and no 95 % bound**
  (WP-2317). The old number came from the solver's own floor: a zincite size printed as at least 39 Å
  is at least 2000 Å when refitted. `CONSTRAINT_ACTIVE` names each such row, and
  `Refinement.profile_interval(data, path)` gives its 95 % range.
- **`Refinement.profile_interval` answers for an anisotropic strain coefficient with no esd** (WP-2317).
  It used to refuse, saying the data do not see the coefficient.
