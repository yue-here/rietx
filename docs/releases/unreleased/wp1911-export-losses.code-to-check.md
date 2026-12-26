- `write_topas_inp` with `instrument=`, and `write_fullprof_pcr`, now refuse a model that declares a
  peak equation (WP-1911). `write_topas_inp` with `instrument=` and `pattern=` also refuses a
  capillary with `capillary_radius_mm` and a plate with `thickness_mm`, since rietx works out an
  absorption correction from each. It refused only a stated `mu_r` or `mu_t` before. It also refuses
  every flat plate in transmission, since rietx multiplies the intensities there by sec θ and the
  file does not state that factor. A refinement in TOPAS without it returns displacement parameters
  that are too low, by about 0.9 Å² over 10° to 120° with Cu Kα. Each of these used to
  write a file that computes a different pattern. Pass `strict=False` with `diagnostics=[]` to write
  the file and receive the list of what it lacks. The GUI's export already does.
