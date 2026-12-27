- **The fit report gives four readings as numbers and no longer as a verdict** (WP-2004).
  The limits behind the verdicts were set on rietx's own test patterns.
  - `ExchangeFinding.exchangeable`, `rietx.report.is_exchangeable`, `rietx.report.identifiability_clause` and `Statistics.identifiability_clause` are gone.
    Read `r2` and `partner_significance` on `report.identifiability.exchanges`.
    A stored result that carries the sentence still opens, without it.
  - `rietx.report.RIVAL_DECISIVE_MIN_CHI2_RATIO` is gone. `compare_rivals` still returns `chi2_ratio`.
  - The summary no longer quotes the Le Bail gap or says that the scattering contents look incomplete.
    `report.lebail_gap.ratio` and the intensity coefficients on `report.attribution` hold both readings.
  - `report.abstained_kind` is `"immature"` or `"unreadable"`. What read `"resolution_limited"` reads `"unreadable"`, and `gate_failures` on each region says why.
    The suggestion `collect_better_data` is gone with it.
  - The functions behind the last two are gone from `rietx.report`: `contents_signature`, `abstention_flavour` and `resolution_limited_action`.
