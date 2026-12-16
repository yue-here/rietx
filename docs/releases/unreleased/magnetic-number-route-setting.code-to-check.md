- A magnetic group typed as a number now raises for nine orthorhombic groups: BNS 16.3, 27.80,
  32.137, 34.158, 35.167, 37.182, 42.221, 43.226 and 44.231, by their BNS, OG or UNI number.
  spglib's database serves them with two axes exchanged (b and c for 16.3, a and b for the others)
  against the published reference setting, the one the symbol reads in (Campbell et al. 2022,
  *Acta Cryst.* A**78**, 99, supporting information Table S3). A moment given on the crystal axes
  is a different magnetic structure in the two, and both are symmetries of the same nuclear
  structure, so no later check tells them apart. Through 1.14.0 a number resolved to the
  database's setting. The message prints both operator lists and the call that gives each: with
  `g = magnetic_group("27.80")`, the database setting is `g` and the published one is
  `g.transformed("b,a,c;0,0,0")` (`"a,c,b;0,0,0"` for 16.3), passed as
  `MagneticSymmetry(operations=..., centerings=...)` from `xyz_strings()`. A TOPAS `.inp` whose
  `mag_space_group` is one of the nine is refused the same way, and takes the operator list
  through `to_structure(magnetic_symmetry=...)`. A magCIF is read by its own operator loops, and
  a saved structure or project keeps its operator list, so neither is affected; one saved from
  a number keeps the database's setting.
