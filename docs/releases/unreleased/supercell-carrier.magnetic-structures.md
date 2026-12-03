- `magnetic_supercell` carries every block of the parent phase that the child can state
  exactly and refuses the rest by name. It dropped extinction, preferred orientation,
  Stephens strain and the parent's bounds, so the child with its moments at zero computed
  a different pattern from its parent's. The child now carries extinction, particle
  radius, sample broadening, preferred orientation (the axis restated on the child's
  cell), the Stephens coefficients (restated exactly on the child's axes), occupancy and
  Biso bounds, disorder labels, and cell bounds where they map. It refuses texture, rigid
  bodies, restraints, peak equations, distortion modes, a magnetic statement already on
  the parent, extracted intensities and coordinate bounds, each with what to do instead,
  and still refuses anisotropic ADPs. `solve_magnetic` reports such a refusal on every
  trial and does not raise. The carrier is
  `rietx.crystallography.carrier.carry_blocks`.
