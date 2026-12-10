- On a time-of-flight bank, `two_theta_limits` is a window in µs, and the
  manual and the `fit`, `run_stage`, `suggest` and `plot` docstrings now say
  so. A window holding no channel there (limits written in degrees) is refused
  with a message naming the unit and the bank's first and last channel. A
  scan's messages are unchanged.
