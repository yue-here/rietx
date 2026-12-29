- **`DataSupport.n_effective_observations` moves where a pattern has lines of no intensity** (WP-2018).
  An extraction can put a line on 0, a phase can be absent, and atoms can leave a superlattice line empty.
  Such a line counted as one whole observation when its intensity was exactly 0, whatever stood over it, and as none when a rounding left 1e-29 there.
  All of them now count as lines of one equal, vanishing height: nothing under a stronger line, and by position and width among themselves, as Altomare et al. (1995) share out any overlap.
  In 971 fits of the test suite the count moved in 48: from 226 to 165 for a Le Bail extraction of a weak phase, from 64 to 50 for a fit with an absent phase, and from 437 or 441 to 443 for a strained perovskite.
  `effective_observations_per_parameter`, the effective counts in `DataSupport.shells` and the summary's data-support line move with it.
  `DATA_SUPPORT_LOW` (under 3 a parameter) and `DATA_SUPPORT_BELOW_PREFERRED` (under 5) read the ratio, so a structure refined beside an absent phase can now raise one. That level changed in 0 of the 971 fits.
  A pattern where every line has intensity counts as before.
