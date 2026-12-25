- **`chi2_ordered` allows the fuller fit of a nested pair 2 in χ², as documented** (#2648). It
  compared half of χ² with the margin, so a fuller fit could end 4 above the fit it contains without
  `COMPARISON_UNCONVERGED`. A pair still between 2 and 4 out of order now carries it, magnetic fits included. No fitted number moves.
