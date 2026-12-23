- A CIF that lists one atom twice, the second time with rounded coordinates, is now read
  as one atom in a cell of any size (WP-2006). The two sites count as one when they agree to
  0.005 of a cell edge on every axis, the rounding of a coordinate typed to two decimals.
  The limit was 0.02 Å, so in a 20 Å cell both copies were kept and the atom scattered twice.
  `CIF_SITE_LISTED_TWICE` names the copy that is dropped. Copies that differ in occupancy or
  displacement are refused, and split sites are left alone, as before. The constant
  `rietx.crystallography.symmetry.TWIN_DISTANCE` is now `DUPLICATE_COORD_TOL`.
