- **W, `gauss_size` and `gauss_strain` print no esd where all three are refined** (#2715). Only their combined width
  is measured: lower W and every strain by one amount, raise every size by it, and no peak changes. The esd printed
  before was rounding. On the round-robin mixture `cpd-1a` it was 634 deg² for each of them, and the CIF said
  `W=0(630)`. It now says `W=0.006476… (su unknown)`, and `COVARIANCE_DIRECTION_DISCARDED` names the parameters.
  A Gaussian size or strain that stood on zero loses its 95 % bound with it: that bound was read off the same esd.
  Hold W at a calibrated value to measure the sizes and strains. No refined value and no other esd changes.
