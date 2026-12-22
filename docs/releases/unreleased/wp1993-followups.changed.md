- `little_group_on_line`, `extended_little_group_on_line` and `line_irreps` refuse a λ that is
  not a real number (a string such as `"0.3"`, a bool, a mapping), naming the call, as
  `satellite_positions` does; they read `"0.3"` as 0.3 and `True` as 1.0. A set of λ with more
  values than the line has free parameters is refused for the count in all five calls that read
  λ; it was refused because a set has no order, and the tuple that message asked for was then
  refused for its count (WP-1993's follow-ups).
