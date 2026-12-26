- `superspace.constraints.allowed_waves` gives the Fourier waves a (magnetic) superspace group
  allows on a site: for a harmonic n ≥ 1 and a moment, a displacement or an occupation, the free
  (cos, sin) coefficients of the site and every orbit member's coefficients as a map of them. A
  site written in another setting than the group is refused unless a transformation is given.
  `representation.wave_candidates.candidate_groups` lists the groups the small irreps on a line of
  q give and picks none. Where a group splits a site's orbit, each split orbit has its position,
  multiplicity and free-parameter count, beside the total. An irrep that cannot be built is named
  with the reason, and the list then says it is incomplete. In both functions a symbol such as
  `P 4/n m m`, which has two origin choices, is read in the first, with a warning that gives each
  site's multiplicity under both. A site just off a special position, such as (0.333, 0.667, z), is
  not moved there, with a warning. No forward model uses them yet.
