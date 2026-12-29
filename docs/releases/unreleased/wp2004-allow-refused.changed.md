- A `levels=` map that tries to lower a diagnostic raised as an error is now reported (WP-2004).
  `summary()` still keeps the error, and its diagnostics header now says so, for example
  "1 allow refused: an error stays an error". The word was ignored in silence before.
  `DiagnosticRow.refused` carries it. Over a batch, `rx.diagnostics_summary` prints the same, names
  each code in `DiagnosticsSummary.refused`, and no longer counts it as set by `levels=`.
