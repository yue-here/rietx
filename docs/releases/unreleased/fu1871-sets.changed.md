- `satellite_positions` takes `harmonics` as a set (`{1, 2}`), which its docstring calls the
  declared set of |m|; a set was read as one item and refused. A one-value set of `lambdas`
  (`{0.691}`) is that value there and in `little_group_on_line`, where it raised a bare
  `TypeError`. A set of two or more λ, one for each free direction, is refused with a message
  naming `q.free`'s order, since a set cannot say which value belongs to which free direction
  (#1871's follow-up).
