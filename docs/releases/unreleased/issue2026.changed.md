- `displacive_statement` states a child of a centred parent in a cell smaller than the
  parent's conventional one, such as a P2₁/n double perovskite on its Fm-3m aristotype
  (|det P| = ½). It raised "the parent lattice vectors in the child cell miscount; this is a
  bug", while `mode_amplitudes` took the same input. The integer vectors the parent
  operations are combined with now count h = |det P| × the order of P's columns modulo ℤ³
  classes, every class reached, and with the parent's centring translations they reach
  |det P| × (lattice points per conventional cell) parent lattice points, the count now
  checked. Every child that was stated before is stated identically (issue #2026).
