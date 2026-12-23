- On a time-of-flight bank, `two_theta_limits` is a window in µs, and the
  manual and the `fit`, `run_stage`, `suggest` and `plot` docstrings now say
  so. A window that misses the bank altogether (limits written in degrees) is
  refused with a message naming the unit and the bank's first and last channel.
  A window in µs that holds too few channels, and a scan's window, are refused
  as before.
