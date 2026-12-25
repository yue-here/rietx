- **A recipe read without anomalous scattering now warns** (WP-1925). `read_recipe` turns the correction
  off for every element where the table has no value for one of them, as on an absorption edge.
  `RECIPE_DISPERSION_DECLINED` said so at `info`. It is a `warning`, since the weight fractions and Biso
  are biased while the fit can look good: 5.2 wt% for a true 10.8 on a synthetic iron and NiO pattern at
  the iron K edge. The message gives the line that restores the correction. No fit changes.
