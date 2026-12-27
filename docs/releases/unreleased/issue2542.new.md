- **`solve_magnetic` says how far the rival models differ in the channels left out of the fit** (#2542).
  `MagneticTrial.from_leader` compares each class's calculated phase intensity with the leading class's, as a σ-weighted squared difference in the channels left out and in the fitted ones, and names the reflections with the largest differences left out.
  Excluded regions and channels outside `two_theta_limits` both count, and the printed solution shows the numbers when anything was left out.
  They rank nothing, and a small number does not show that a cut was harmless.
