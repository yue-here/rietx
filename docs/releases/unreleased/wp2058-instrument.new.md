- **A FullProf `.pcr`'s instrument and its joint refinement can be built** (WP-2058).
  `rietx.io.projects.fullprof.to_instrument` reads the wavelengths, zero shift, polarisation and
  `Npr = 7` widths into an instrument you pass, and holds each. FullProf's X and Y come back
  exchanged, as rietx names them. The widths are the instrument's and the sample's together, so a
  crystallite size refined from there means nothing.
  `rietx.io.projects.fullprof.to_joint` builds what `refine_joint` takes from a multi-pattern
  (`NPATT`) file: the structures, the instruments, which cells to refine per pattern, and the
  `W_PAT` weights. A phase the file leaves out of a pattern has a scale of 0 there, held. The
  names `to_joint` and `FullProfJoint` may change before the release.
