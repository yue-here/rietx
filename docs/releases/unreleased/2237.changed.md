- **`TOPAS_TOF_FLAG_HELD` names each refined argument once** (#1548 follow-up).
  Coefficients derived from the same macro arguments share one entry, so a `TOF_PV` whose width and Lorentzian fraction feed both σ₁ and γ₁ reads "sig1 and gam1 from" the two names, where it listed them three times.
