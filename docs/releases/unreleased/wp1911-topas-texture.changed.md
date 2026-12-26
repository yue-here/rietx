- **A TOPAS input written by rietx states a preferred orientation and a texture** (WP-1911).
  `write_topas_inp` writes a March-Dollase correction in every file, and a spherical-harmonics
  texture with `instrument=`. Each used to be left out, so TOPAS computed the intensities of an
  untextured powder. `diagnostics=[]` named the loss, and a call without it said nothing. An f′ and
  f″ given in `Dispersion.overrides`, and `source.dispersion = None`, are written too. The file
  uses the Technical Reference's equations and has not been run in TOPAS.
- `read_topas_inp` reads a March-Dollase correction into `Phase.preferred_orientation`, from
  `PO(…)`, `Preferred_Orientation(…)` or the equation written out. It used to report one and drop it.
- `write_gsas_prm` and `write_gsas2_instprm` name an f′ and f″ you chose in `diagnostics=`, since
  neither file can hold one.
