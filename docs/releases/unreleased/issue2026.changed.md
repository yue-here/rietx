- `displacive_statement` states a child of a centred parent in a cell smaller than the
  parent's conventional one, such as a P2₁/n double perovskite on its Fm-3m aristotype
  (|det P| = ½). It raised "the parent lattice vectors in the child cell miscount; this is a
  bug", while `mode_amplitudes` took the same input. The integer vectors the parent
  operations are combined with now count h = |det P| × the order of P's columns modulo ℤ³
  classes, every class reached, and with the parent's centring translations they reach
  |det P| × (lattice points per conventional cell) parent lattice points, the count now
  checked. Every child that was stated before is stated identically (issue #2026).
- A transform P within 1e-6 of a rational matrix (denominators up to 96) is read as that
  matrix, so 0.666667 for 2/3 is read as thirds. The walks that count the hidden parent lattice
  vectors close only on a rational P, and on a decimal approximation they would not return, where
  main raised the miscount error. A P further than 1e-6 from such a matrix is refused at once, with
  a message naming the exact fraction to write.
