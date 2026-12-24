- The writers for TOPAS, FullProf, GSAS and GSAS-II now name, in `diagnostics=`, what they used to
  leave out without a word (WP-1911): restraints, rigid bodies, refine flags the file does not
  state, and a peak equation where the file is still written. `write_topas_inp` and
  `write_gsas2_phase_cif` also name a phase whose `Phase.intensities` is `"pawley"` or
  `"extracted"`. `write_topas_inp(instrument=...)` without `pattern=` names each instrument term it
  leaves out, and a comment at the top of the file lists what it never holds.
- `write_topas_inp(pattern=...)` names the sec θ intensity factor of a flat plate in transmission,
  which the file does not state, and gives its size over your range. A refinement in TOPAS without
  it returns displacement parameters that are too low, by about 0.9 Å² over 10° to 120° with Cu Kα.
