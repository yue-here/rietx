- Reading another program's refinement now names what the structure leaves out, in
  `diagnostics=` (WP-1911, WP-1314). `IMPORT_CORRECTION_NOT_CARRIED` (warning) names a term that
  changed the file's intensities and that the structure lacks. In a GSAS `.EXP` that is a
  March-Dollase ratio, an extinction, an absorption or a radiation-damage term. In a GSAS-II `.gpx`
  it is also a roughness, a Babinet correction, a Flack parameter, twins, a rigid body, a modulated
  structure or a texture fitted to all histograms. `IMPORT_SETTING_NOT_CARRIED` (info) lists the
  wavelengths, widths, shifts, fitted range and refine flags with the file's values, and any record
  or key the reader does not know. `structure_from_cif` names hydrogens the file counts without
  positions, a preferred orientation and an extinction coefficient. `read_gsas_prm` names a record
  it does not know, as `GSAS_PRM_FIELD_DROPPED`. The structures built are unchanged.
