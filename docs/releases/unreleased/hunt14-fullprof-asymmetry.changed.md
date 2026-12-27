- **A FullProf file with an empirical asymmetry gives an instrument** (WP-1911).
  `fullprof.to_instrument` refused every `.pcr` whose `Asy1` to `Asy4` are not 0. It now leaves the
  term out, since rietx has none, and warns with how far it moves the file's own peaks
  (`FULLPROF_INSTRUMENT_TERM_NOT_REPRODUCED`). On eight public files that is 0 to 0.11° at 2θ = 20°
  and at most 0.06° at 40°. Refine `instrument.zero_shift` beside the cell afterwards.
