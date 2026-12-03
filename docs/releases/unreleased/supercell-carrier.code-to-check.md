- `magnetic_supercell` now raises on a parent phase carrying texture, rigid bodies,
  restraints, peak equations, distortion modes, extracted intensities, a magnetic moment,
  finite coordinate bounds or an anisotropic ADP, where it used to drop them silently.
  Remove the block on the parent, build the child, then state it on the child.
