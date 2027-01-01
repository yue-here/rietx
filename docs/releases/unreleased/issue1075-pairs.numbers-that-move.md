- `identifiability.correlation` and `top_correlations` give no ρ for a magnetic moment that has no
  esd either, as for every other parameter. The solver's ρ for such a pair said nothing about the data.
  The magnetic report now finds two moments that the powder measures only together from the
  covariance, so it still gives their quadrature sum, also where five other pairs filled
  `top_correlations`. No refined value and no esd moves. (#1075, by Michael Gaultois)
