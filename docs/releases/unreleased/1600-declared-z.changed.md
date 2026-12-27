- **A written CIF states the formula units you declared** (#1600). With `Phase.formula_units` set,
  `_cell_formula_units_Z`, `_chemical_formula_sum` and `_chemical_formula_weight` follow it, as
  `result.qpa` already did. La0.6Sr0.4FeO3 declared with 4 units now writes Z 4 and
  `Fe La0.6 O3 Sr0.4`, where it wrote Z 1 and the content of the whole cell. A phase that declares
  none is written as before.
