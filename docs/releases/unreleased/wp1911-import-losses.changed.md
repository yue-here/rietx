- Reading another program's refinement now names what the structure lacks, in `diagnostics=`
  (WP-1911, WP-1314). `IMPORT_CORRECTION_NOT_CARRIED` (warning) names a term that changed the
  file's intensities. In a GSAS `.EXP` that is a March-Dollase ratio, an extinction, an absorption
  or a radiation-damage term. In a GSAS-II `.gpx` it is also a roughness, a Babinet correction, a
  Flack parameter, twins, a modulated structure or a texture fitted to all histograms.
  `IMPORT_SETTING_NOT_CARRIED` (info) names an excluded region, an anisotropic broadening, a phase
  the fit did not use, and any record or key the reader does not know. `structure_from_cif` warns
  of hydrogens the file counts without positions, and names a preferred orientation and an
  extinction coefficient. A rigid body in a `.gpx` is named with the constraints.
  `read_gsas_prm` names a record it does not know, as `GSAS_PRM_FIELD_DROPPED`. The structures
  built are unchanged.
