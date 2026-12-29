- **`rx.auto_background` no longer takes `diagnostics=`, `wavelength=` or `source=`,** because it no longer calls
  `rx.diagnose`. A call that passes one raises Python's `TypeError`. Delete them from the call. `BackgroundChoice` loses `amorphous_hump_score`, `hump_trigger`,
  `air_scatter_gain`, `air_scatter_trigger` and `air_scatter`, and `PatternDiagnostics` loses `amorphous_hump_score` and
  `air_scatter_gain`. `choice.background.air_scatter` is `None`. A record saved by 1.14 still opens.
