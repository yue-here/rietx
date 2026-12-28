- `magnetic_supercell(nuclear_group="parent")` is much faster on a large child cell (#2282). NiO in its
  2a, 2b, 2c cell took 221 s and now takes 4.4 s on the same machine, with the same result.
  `MagneticGroup.transformed` gains the same speed.
