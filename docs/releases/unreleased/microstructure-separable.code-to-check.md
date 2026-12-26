- **`PhaseMicrostructure.separable` and `PhaseMicrostructure.size_strain_collinearity` are removed.** They sat beside a
  crystallite size and a strain, and described the width misfit the fit had left over. On a calculated pattern where
  only the size was refined, the size came out 18 % low, and neither field said so. Refine the size and the strain
  together, then read the esd of each and their pair in `RefinementResult.identifiability.top_correlations`. The
  leftover widths' own verdict is still in the report's list of trends, as `separable` and
  `max_template_collinearity` on the `"width"` entry of `FitReport.trends`. A stored result or report that has the
  two fields still opens.
