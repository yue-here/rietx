- **A cell search asked for A or B centring reports the lattice as C, with the axes that go with it** (#2635).
  It used to print the C axes under the letter A or B, and that pair missed the lines the cell was found from. The ambiguity, supercell and Pawley checks read the same pair.
  A search that names neither letter is unchanged.
