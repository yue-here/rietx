- **A fit says when the pattern file names another X-ray tube** (WP-2425).
  `WAVELENGTH_DIFFERS_FROM_FILE` warns where the file's wavelength or anode is one tube's Kα and the instrument has another's, such as a cobalt pattern under a copper preset. The fit still uses yours. A synchrotron wavelength on either side is not compared.
- **An `.xrdml` file's specimen mount and temperature are read, and a pdCIF's temperature and monochromator** (WP-2425).
  `metadata["temperature_k"]` now holds the mean of `nonAmbientPoints` and `_diffrn_ambient_temperature`, as it does for the other formats that state one. `metadata["sample_mode"]` holds `sampleMode`, and the GUI's import wizard proposes the transmission geometry for a file that says `Transmission`.
- **The import wizard fills in a monochromator's angle the file gives** (WP-2425).
  The `2θ monochromator` box takes it, and the project then starts with the polarisation K that angle implies. Before, the wizard recorded the monochromator and left K at 0.5, an unpolarised beam's.
