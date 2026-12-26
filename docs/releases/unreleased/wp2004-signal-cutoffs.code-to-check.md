- **`rietx.diagnose` no longer names where a pattern's signal ends** (WP-2004). `PatternDiagnostics.signal_cutoffs`,
  the class `SignalCutoff` and the function `rietx.background.diagnostics.signal_cutoffs` are gone, with five
  of the six `CUTOFF_*` limits behind them. Plot the pattern with `data.plot()` and choose the range from the plot. The six limits
  were rietx's own, and at high energy, where one degree covers much more of the pattern, they missed shadows. Every
  other field is still measured over the whole range you pass, so call `diagnose` again on `data.crop(lo, hi)`. A saved
  `PatternDiagnostics` still opens. No fit result changes. `dead_channels` still reports runs shorter than 1° 2θ, and
  that limit keeps the name `CUTOFF_MIN_DEG`.
