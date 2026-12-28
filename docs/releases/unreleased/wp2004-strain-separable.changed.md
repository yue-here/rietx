- `StrainAnalysis.separable` is removed (WP-2004). It was True where `gram_condition`, the field beside it, was at
  most 1000, a number with no source, and False on a row where nothing was read. `gram_condition` stays: where it is
  large, the single Stephens coefficients are not worth quoting, and the ratio and the directions stand.
  A stored report that has the field still opens. The GUI's Report tab no longer prints "its patterns unresolved".
