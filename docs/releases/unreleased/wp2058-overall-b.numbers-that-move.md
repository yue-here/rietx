- A FullProf `.pcr` phase that states an overall B (`Bov`) other than 0 is read with it added
  to every atom's B, as FullProf adds it (WP-2058). It used to be dropped without a word, so
  each B came back too low by it. `FULLPROF_OVERALL_B_ADDED_TO_ATOMS` gives the value. A phase read
  with magnetic moments gets the sum too. A file is refused where its nuclear and magnetic
  phases give one site different values of `Biso` + `Bov`. Before, it was refused where the two
  `Biso` differed, and two `Bov` that differed passed without a word.
