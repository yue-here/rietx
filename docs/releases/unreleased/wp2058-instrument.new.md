- **A FullProf `.pcr`'s instrument and its joint refinement can be built** (WP-2058).
  `rietx.io.projects.fullprof.to_instrument` reads the wavelengths, zero shift, polarisation and
  `Npr = 7` widths into an instrument you pass, and holds each. FullProf's X and Y come back
  exchanged, as rietx names them. The widths are the instrument's and the sample's together, so a
  crystallite size refined from there means nothing.
  `phase=` chooses whose widths they are, and every phase then takes them, so choose the narrowest
  phase and give a broader one its own on `lor_size` and `lor_strain`. On a published four-phase
  pattern one width for all gives the main phase 71.7 % by weight, against 68.6 % with a width each
  and FullProf's 67.9 %. A width that goes negative is refused only inside the range the file fits.
  The empirical asymmetry `Asy1` to `Asy4` is left out, since rietx has none, and
  `FULLPROF_INSTRUMENT_TERM_NOT_REPRODUCED` warns with how far it moves the file's own peaks: on
  eight public files 0 to 0.11° at 2θ = 20° and at most 0.06° at 40°. Refine
  `instrument.zero_shift` beside the cell afterwards.
  `rietx.io.projects.fullprof.to_joint_refinement` builds what `refine_joint` takes from a multi-pattern
  (`NPATT`) file: the structures, the instruments, which cells to refine per pattern, and the
  `W_PAT` weights. A phase the file leaves out of a pattern has a scale of 0 there, held.
