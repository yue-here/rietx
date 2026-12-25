- **The phase-fraction table and `qpa_trajectory` carry what the result already held** (WP-2073,
  #1653). `write_qpa_table` appends the mole fractions with their esds, the esd a calibrated cell
  mass adds, the calibration's record and the atoms per unit cell. `QPATrajectory` has the same per
  point, with the fractions in percent. The older columns keep their places, and a value the fit does
  not have is an empty cell. A `#` line says that the fractions are correlated, and one says why no
  mole fraction per formula unit is given.
