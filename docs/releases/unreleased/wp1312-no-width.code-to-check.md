- `Instrument.constant_wavelength_neutron(fwhm_deg=...)` refuses a negative width, which it used to take as a positive one.
  `StephensStrain.isotropic` refuses a negative, infinite or nan strain for the same reason. Zero, nan and infinity were
  refused for `fwhm_deg` already, and a width of `ProfileTCHZ.coarse` outside its range too: those errors now name the argument.
