- A `.inp` that `write_topas_inp` makes of a textured phase, or of a source with an f′ and f″ you
  chose, now computes other intensities in TOPAS (WP-1911). They are the ones rietx computes. A
  phase read from a `.inp` with that equation now carries its preferred orientation, so a fit of it starts
  from other intensities.
- In a `.inp` written with `free=`, an extinction or a magnetic-only width that is tied to another
  phase's is now written as that tie. It used to be written as a held number of its own.
