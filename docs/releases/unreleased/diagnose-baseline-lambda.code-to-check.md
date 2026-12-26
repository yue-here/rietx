- **`PatternDiagnostics.baseline_lambda` is removed**, and `rx.diagnose` no longer takes `baseline_lambda=`. The field
  held the stiffness of an arPLS baseline, and nothing in rietx read it. Choosing it took nine tenths of the time
  `diagnose` ran: 0.14 of 0.15 s on SRM 660c, and 1.2 of 1.3 s on the 11-BM NAC pattern. `auto_background` calls
  `diagnose`, so it is faster by the same time. For the number itself, call
  `rietx.background.select_arpls_lambda(data).selected`. Every other field is unchanged, and a saved
  `PatternDiagnostics` still opens.
