- `PATTERN_DEAD_CHANNELS` now names a gap of any length that a file fills with one value at or below
  zero at a small σ, such as 0 or -1 between detector modules. Above 1° of 2θ such a gap was missed,
  or named by its first few points. The check still needs the file's own σ.
- `PATTERN_DEAD_CHANNELS` names fewer stray pieces of a wide shadowed stretch that still counted now
  and then. Its estimate of the background there stopped after six rounds, and now runs until it
  settles. A dead cell under 1° and an empty gap are named as before.
