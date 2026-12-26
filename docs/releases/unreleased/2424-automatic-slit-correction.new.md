- **A Rietveld fit can be told that the scan used an automatic divergence slit** (WP-2424).
  `instrument.geometry.divergence_slit = "automatic"` multiplies every calculated Bragg intensity by sin θ, the factor TOPAS calls `Variable_Divergence_Intensity`. The data keep their counts and their σ. The default `"fixed"` changes no fit, and rietx never sets the field from a file.
