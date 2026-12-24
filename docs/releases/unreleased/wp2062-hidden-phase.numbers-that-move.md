- **`PhaseQuantity.support_sigma` falls for a phase whose lines a Pawley phase covers** (WP-2062).
  In a Rietveld fit with one phase fitted by Pawley (`Phase.intensities="pawley"`, new in 1.14.0), the
  reading now lets the Pawley intensities move with the other phase's scale, refined or not. They can draw
  any line they cover, so the reading falls with the overlap. A phase with every line in the clear keeps it (279σ).
  One seen only on its weak clear lines goes from 146σ to 12.7σ. One wholly covered usually reads under 3σ,
  in the specimen or not. Its cell and its other structural parameters are then held, and
  `PHASE_UNCONSTRAINED` says the data cannot show whether it is there. 1.14.0 read such an absent phase at
  up to 320σ with its scale refined. Fits with no Pawley phase, and fits wholly by Pawley, are unchanged.
