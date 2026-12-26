- **A CIF with no type symbols has its species read off the atom labels in every form the CIF
  dictionary allows.** `Fe3+` gave a species `Fe3_`, and `C1A` and `O(1)` gave themselves, so the
  fit stopped at a species it could not look up. They now read as Fe3+, C and O, with
  `CIF_SPECIES_NORMALISED`.
