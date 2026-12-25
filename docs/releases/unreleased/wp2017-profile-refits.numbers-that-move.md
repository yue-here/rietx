- **A fraction profile keeps what the fit held, and its refits stop sooner** (WP-2017).
  `Refinement.profile_fraction` pins a phase's width and refits the rest.
  Where the fit held the instrument's Lorentzian Y because every phase's strain was free, pinning one strain used to free Y again, and Y went negative and cancelled the pinned width.
  On the round-robin mixture cpd-1a, zincite's and fluorite's profiles then found a χ² 94 below the fit and read `fit_admissible=False`.
  They now read `True`.
  A refit also stops once the fraction is within 0.01 of its esd, or once its χ² cannot come under the cut, and the point's `status` is then `chi2_out_of_reach`.
  Refits that could not change the reported range are no longer made.
  On cpd-1a zincite's profile takes 12 minutes where it took 43, and corundum's 27 where it took 39.
  On two synthetic mixtures and the manual's NAC + CaF₂ example the range's ends move by at most 0.01 esd.
  cpd-1a's corundum has several minima at one width, so its range depends on where each refit stops. It still reads `fit_admissible=False`.
  `Refinement.profile_interval` refits stop on the same test, and an end moves by about a thousandth of an esd.
