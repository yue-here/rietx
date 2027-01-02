- Code that reads `geometric_ambiguity`, `validation_failed` or `fom_panel_disagrees` from
  `confidence_caveats`: the first two now have a narrower meaning beside `ambiguity_unchecked`
  and `validation_raised`, and the third no longer refutes. Code that keeps every cell graded
  `medium` will keep more cells. Code that reads `confidence` from a streamed
  `consensus:<system>` unit no longer finds it (#1059).
