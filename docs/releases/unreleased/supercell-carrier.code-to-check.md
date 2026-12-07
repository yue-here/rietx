- `magnetic_supercell` now raises on a parent phase carrying texture, rigid bodies,
  restraints, peak equations, distortion modes, structure-free or extracted intensities,
  a magnetic moment, a `parent_cell` or finite coordinate bounds, where it used to drop
  them silently. Remove the block on the parent, build the child, then state it on the
  child.
