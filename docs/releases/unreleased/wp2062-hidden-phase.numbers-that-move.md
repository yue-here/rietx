- **A phase hidden under a Pawley phase's lines no longer reads as present** (WP-2062).
  In a Rietveld fit with one phase fitted by Pawley, `PhaseQuantity.support_sigma` now lets the
  Pawley intensities move with the other phase's scale. They can draw any line they cover, so a phase
  wholly under Pawley lines reads under 3σ whether or not it is in the specimen. Its cell and its
  other structural parameters are then held, and `PHASE_UNCONSTRAINED` says the data cannot show whether it is there.
  Such a phase read up to 88σ on simulated patterns that did not contain it. A phase with lines in the clear
  keeps its reading (CaF₂ beside Pawley Na₂Ca₃Al₂F₁₄, 11-BM: 586σ). Fits with no Pawley phase, and fits
  wholly by Pawley, are unchanged.
