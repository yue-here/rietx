- **`PhaseQuantity.support_sigma` falls for a phase whose lines a Pawley phase covers** (WP-2062).
  In a Rietveld fit with one phase fitted by Pawley (`Phase.intensities="pawley"`, new in 1.14.0), the
  reading now lets the Pawley intensities move with the other phase's scale, refined or not. They can draw
  any line they cover, so the reading falls with the overlap. A phase with every line in the clear keeps it (279σ).
  One seen only on its weak clear lines goes from 146σ to 12.7σ. One wholly covered usually reads under 3σ,
  in the specimen or not. Its cell and its other structural parameters are then held, and
  `PHASE_UNCONSTRAINED` says the data cannot show whether it is there. 1.14.0 read such an absent phase at
  up to 320σ with its scale refined. Two limits remain, both where you hold the scale of a phase that is not
  there. If it draws 93 % or more of what the Pawley phase draws, about half of whole-plan fits still call it
  present (1.14.0: all of them). A fit of such a phase also solves up to
  twice in each stage, and in the worst case measured, on real data, it took 54 s against 4 s. Fits with no Pawley phase, and fits wholly by Pawley, are unchanged.
