- Reading another program's refinement now names what the structure lacks, in `diagnostics=`
  (WP-1911, WP-1314). `IMPORT_CORRECTION_NOT_CARRIED` (warning) names a term that changed the
  file's intensities. In a GSAS `.EXP` that is a March-Dollase ratio, an extinction, an absorption
  or a radiation-damage term. In a GSAS-II `.gpx` it is also a roughness, a Babinet correction, a
  Flack parameter, twins, a modulated structure or a texture fitted to all histograms. In a
  FullProf `.pcr` it is `muR`, a Lorentz-polarisation factor of another geometry (`Ilo`), the
  low-angle factor of `Sent0`, a subset of operators applied to one atom (`In`, `Fin`), the
  satellites of a propagation vector and `Irf = -1`.
  `IMPORT_SETTING_NOT_CARRIED` (info) names an excluded region, an anisotropic broadening, a phase
  the fit did not use, and any record or key the reader does not know. `structure_from_cif` warns
  of hydrogens the file counts without positions, and names a preferred orientation and an
  extinction coefficient. A rigid body in a `.gpx` is named with the constraints.
  `read_gsas_prm` names a record it does not know, as `GSAS_PRM_FIELD_DROPPED`. These notes
  change no structure.
- `read_topas_inp` looks for terms outside a phase and inside the file's own macros too (WP-1911).
  A `scale_pks`, a penalty, a capillary correction, an automatic divergence slit or a
  scattering-factor override stated there now raises `TOPAS_FEATURES_NOT_IMPORTED`. A build names blocks it does not read (`hkl_Is`, `xo_Is`,
  `d_Is`, `dummy_str`), excluded regions, unusual weightings, peaks of no phase, words the reader
  does not know, and constraints when you pass no `constraints=`. `to_tof_refinement` now passes on
  the reports of the structure it builds.
