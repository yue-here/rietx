- **A cell search asked for A or B centring reports the lattice as C, with the axes that go with it** (#2635).
  It used to print the C axes under the letter A or B, and that pair missed the lines the cell was found from. The ambiguity, supercell and Pawley checks read the same pair.
- **A monoclinic I cell is reported with the shortest a and c that keep the centring, and β obtuse** (#2635).
  The I cell 9.0, 5.7, 10.4 Å, β = 95° could come back as 21.93, 5.7, 10.4 Å, β = 155.87°.
- **A monoclinic search asked for I and C lists each lattice once, as C** (#2635).
  It could list one lattice under both letters, with the engines that found it split between the two and a lower grade for each.
  The default search is unchanged.
