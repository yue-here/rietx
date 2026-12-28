- `DiagnosticsSummary.refused` names each code whose `allow` or `warn` in `levels=` was refused,
  with the word (WP-2004). An error stays an error, and the printed header of
  `rx.diagnostics_summary` now says so, as `summary()` does. The header no longer counts such a
  code as set by `levels=`.
