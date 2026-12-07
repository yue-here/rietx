- `displacive_statement` states a child of a centred parent in a cell smaller than the
  parent's conventional one, such as a P2₁/n double perovskite on its Fm-3m aristotype
  (|det P| = ½). It raised "the parent lattice vectors in the child cell miscount; this is a
  bug", while `mode_amplitudes` took the same input. The integer vectors the parent
  operations are combined with now count h = |det P| × the order of P's columns modulo ℤ³
  classes, every class reached, and with the parent's centring translations they reach
  |det P| × (lattice points per conventional cell) parent lattice points, the count now
  checked. Every child that was stated before is stated identically (issue #2026).
- A transform P whose entries are decimal approximations of thirds or sixths (0.666667 for
  2/3) is refused at once, with a message naming the exact fraction. The walks that count the
  hidden parent lattice vectors close only on a rational P; on such a P the centred-parent count above
  would not return, where main raised the miscount error. The test is `_format_transform`'s: an entry further than 1e-9 from a fraction with
  denominator up to 96.
