- A λ is read only if it is an int, a `Fraction`, a float or a numpy integer or float, alone
  or in a sequence such as a list or a 1-d numpy array. `little_group_on_line`,
  `extended_little_group_on_line` and `line_irreps` now raise a `TypeError` on a λ of any
  other type; 1.14.0 converted it, so `"0.3"` was 0.3 and `True` was 1.0. This includes a 0-d
  array such as `np.array(0.3)`, which `np.loadtxt` returns for a file of one number, a
  `Decimal`, and a number of another library (jax, sympy). Write `float(x)`, or a `Fraction`
  for a commensurate value. `satellite_positions` already refused most of these; it now also
  refuses a sympy or mpmath number and a `timedelta64`, which it read (WP-1993's follow-ups).
