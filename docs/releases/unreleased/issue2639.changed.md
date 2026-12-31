- `subgroups.maximal` lists the subgroups of a parent whose origin sits on an odd multiple of 1/24 (#2639).
  Before, it raised a `RuntimeError` ending "this is a bug" for such a parent given as an operation list.
  The subgroups of every tabulated setting are unchanged.
