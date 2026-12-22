- `little_group_on_line`, `extended_little_group_on_line` and `line_irreps` now raise on a λ
  that is not a finite real number: a string such as `"0.3"`, a bool, a `Decimal`, nan, inf,
  or an array item that is not plain numpy (masked, with a unit, or from jax). 1.14.0 read
  `"0.3"` as 0.3 and `True` as 1.0, and returned a group for nan. Pass a `Fraction` for a
  commensurate value or a float; `satellite_positions` already asked for this (WP-1993's
  follow-ups).
