- `PATTERN_DEAD_CHANNELS` now names a gap of any length. A gap between detector modules that a file
  fills with 0, -1 or -2 at a small σ was missed above 1° of 2θ, or named by its first few points. The
  check still needs the file's own σ. `rietx.background.dead_channels` loses its `max_run_deg` argument.
