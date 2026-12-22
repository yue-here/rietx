- `satellite_positions` reads a λ given as a 0-d array (`np.loadtxt` on a file of one number)
  as the number it holds, as `little_group_on_line` did; it was refused. A refused `lambdas`
  now names its first fault in every call that reads λ: the type of a value, then whether it
  is finite, then the number of values, then a set's missing order (WP-1993's follow-ups).
