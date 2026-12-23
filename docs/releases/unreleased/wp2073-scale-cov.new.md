- **A fit's scale covariance travels with its fractions, and a held width says which hold kept it** (WP-2073, the follow-ups on #1477).
  `QuantitativePhaseAnalysis.scale_cov` is the covariance of the scales the fractions were formed from, rows named by `scale_cov_paths`, in the shape `Refinement.qpa` takes: `ref.qpa(data, scale_cov=result.qpa.scale_cov)` at the fit's values gives the fit's own esds, correlations included.
  The fields are additive and default to `None`, under schema 0.64.
  When `STRAIN_UNUSUALLY_LARGE` or `SIZE_UNUSUALLY_SMALL` reads "held at", the suggestion now names the one hold that kept the path, as the fit's records show it: the answer stage's hold, your `Refinement.hold`, a plan that never freed it, or a plan that refined it and then fixed it.
