- The trial-and-error indexing engine draws its base lines from the first (free cell parameters + 4)
  lines, where it drew from at least eight (#1059). Monoclinic and triclinic searches are unchanged. A
  default search of 36 made orthorhombic lists found the true cell on 20, against 13, where the time
  limit cut both, and on 23 against 22 on a quieter machine.
  On the shipped fluorapatite pattern the first cell's a moves from 9.3746 to 9.3743 Å and its c from
  6.8895 to 6.8898 Å. The cell with c doubled moves from rank 9 to rank 3 there, and no longer carries
  `supercell_refuted`, so it grades `medium` where it graded `low`.
  This engine no longer finds some flat cells, such as a primitive tetragonal 10 × 10 × 2.9 Å one,
  and the other two engines still do.
