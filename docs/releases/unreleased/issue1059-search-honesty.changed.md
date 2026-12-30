- A crystal system whose second `svd` try ran out of time, or had none left to start, is reported as
  not searched to the end (#1059). `EngineResult.search_complete` said that it was, and
  `INDEX_SEARCH_INCOMPLETE` did not name it.
- `INDEX_SHIFT_FROM_PAIRS` prints the 2θ shift with its sign and standard error, and the search window
  beside it (#1059). It printed the window as the shift. A shift smaller than three of its standard
  errors now reads `No shift was found`.
