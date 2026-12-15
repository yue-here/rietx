- **A Niggli-reduced cell meets the Niggli conditions on an oblique input too**
  (#2243). `reduce_cell` returned a cell breaking them where gemmi's running G6 vector
  drifted from the exact image (β and γ swapped on a B = C near tie) or gemmi stopped
  at its 100-iteration limit (a 41 × 51 Å cell for a 3 × 5 Å one). It now reduces the
  image again until the conditions hold, so the reduced cell behind dedup, the Bravais
  screen and `standard_setting`'s rule 3 can change on such an input. Where the first
  image already met the conditions the answer is bit-identical.
