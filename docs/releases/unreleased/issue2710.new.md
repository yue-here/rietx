- The report of a joint fit gives the esd of a moment sum the data determine, as the report of a
  single fit does. This covers the combined moment of two sites a powder cannot tell apart and
  the moment of a position two magnetic atoms share. Before, `JointRefinement.report` left
  both without an esd, and left out the sum of the two sites. In a fit of many patterns one
  sum can still be missing, where both moments keep a large esd of their own. No fitted value
  or parameter esd moves.
