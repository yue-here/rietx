- `write_gsas2_phase_cif` writes U where it wrote B, and no longer writes the space-group symbol under
  `_symmetry_space_group_name_H-M`, a tag the CIF dictionary retired in 2003.
  `_space_group_name_H-M_alt` now holds the symbol without its `:1` or `:2`. The Hall symbol, the
  space-group number and the crystal system are added, and the operations are numbered. GSAS-II reads
  the same phase from the new file, checked on its importer over 557 space-group settings (WP-1933).
