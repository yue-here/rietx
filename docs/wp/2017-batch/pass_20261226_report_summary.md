# WP-2017, 2026-12-26: the report's gates and the K-beta screen

Written by `pass_20261226_report.py summary`; its docstring says what is counted.

## Gates

| Number | Value | Abstains | Cause listed | first | Others listed | Reports whose list changed |
|---|---|---|---|---|---|---|
| `shipped` | None | 28 of 75 | 36 of 70 | 23 | 118 | 0 |
| `report.schemas.VALIDITY_RADIUS_FWHM` | 0.8 | 24 of 75 | 38 of 70 | 23 | 128 | 6 |
| `report.schemas.MIN_REGION_R2` | 0.25 | 27 of 75 | 37 of 70 | 27 | 123 | 11 |
| `report.schemas.VALIDITY_RADIUS_FWHM` | 0.2 | 37 of 75 | 29 of 70 | 17 | 90 | 16 |
| `report.schemas.MIN_REGION_R2` | 0.75 | 35 of 75 | 30 of 70 | 21 | 89 | 15 |
| `report.schemas.MIN_REGION_CHI2_RED` | 0.75 | 28 of 75 | 36 of 70 | 23 | 118 | 0 |
| `report.schemas.MIN_REGION_CHI2_RED` | 3.0 | 26 of 75 | 38 of 70 | 24 | 119 | 4 |
| `report.schemas.MAX_GRAM_CONDITION` | 20000.0 | 28 of 75 | 36 of 70 | 23 | 118 | 0 |
| `report.schemas.MAX_GRAM_CONDITION` | 5000.0 | 28 of 75 | 36 of 70 | 23 | 118 | 1 |
| `report.schemas.MIN_COEF_SIGNIFICANCE` | 6.0 | 28 of 75 | 28 of 70 | 19 | 53 | 39 |
| `report.schemas.MIN_COEF_SIGNIFICANCE` | 1.5 | 28 of 75 | 37 of 70 | 21 | 193 | 31 |
| `report.schemas.SEPARABILITY_MIN_SS_RATIO` | 1.0 | 28 of 75 | 36 of 70 | 22 | 118 | 6 |
| `report.schemas.SEPARABILITY_MIN_SS_RATIO` | 4.0 | 28 of 75 | 36 of 70 | 23 | 118 | 1 |
| `report.schemas.MATURITY_MAX_RWP` | 0.175 | 50 of 75 | 24 of 70 | 15 | 65 | 19 |
| `report.schemas.MATURITY_MIN_MISFIT_SHARE` | 0.1 | 30 of 75 | 36 of 70 | 23 | 118 | 0 |
| `report.schemas.MATURITY_MAX_RWP` | 0.7 | 17 of 75 | 45 of 70 | 28 | 155 | 11 |
| `report.schemas.MATURITY_MIN_MISFIT_SHARE` | 0.4 | 25 of 75 | 37 of 70 | 24 | 119 | 1 |
| `report.schemas.MATURITY_MIN_EXPLAINED_FRACTION` | 0.2 | 26 of 75 | 36 of 70 | 23 | 118 | 0 |
| `report.schemas.MATURITY_MIN_EXPLAINED_FRACTION` | 0.8 | 45 of 75 | 26 of 70 | 17 | 82 | 14 |

## Ghosts

| Number | Value | Made-up wavelength, most parents | Real K-beta, most | Leak 0.10, least | Leak 0.14, least | Leak 0.14 found, of 18 |
|---|---|---|---|---|---|---|
| `shipped` | None | 5 | 2 | 7 | 6 | 18 |
| `background.diagnostics.GHOST_TOL_DEG` | 0.075 | 4 | 1 | 7 | 6 | 18 |
| `background.diagnostics.GHOST_TOL_DEG` | 0.3 | 6 | 3 | 7 | 6 | 18 |
| `background.diagnostics.GHOST_MATCH_K` | 1.5 | 5 | 2 | 7 | 6 | 18 |
| `background.diagnostics.GHOST_MATCH_K` | 6.0 | 4 | 2 | 7 | 6 | 18 |
| `background.diagnostics.GHOST_N_PARENTS` | 4 | 4 | 2 | 3 | 3 | 0 |
| `background.diagnostics.GHOST_N_PARENTS` | 16 | 8 | 3 | 13 | 13 | 18 |
| `background.diagnostics.GHOST_RATIO_RANGE` | [0.0025, 0.25] | 5 | 2 | 7 | 6 | 18 |
| `background.diagnostics.GHOST_RATIO_RANGE` | [0.01, 0.25] | 5 | 2 | 7 | 6 | 18 |
| `background.diagnostics.GHOST_RATIO_TOL` | 1.0 | 1 | 1 | 5 | 6 | 18 |
| `background.diagnostics.GHOST_RATIO_TOL` | 4.0 | 5 | 2 | 7 | 6 | 18 |
| `background.diagnostics.GHOST_ESD_MAX_DEG` | 0.075 | 5 | 2 | 7 | 6 | 18 |
| `background.diagnostics.GHOST_ESD_MAX_DEG` | 0.3 | 5 | 2 | 7 | 6 | 18 |

The made-up wavelength is at or over the bar of 5 on these patterns, read from the same run:

- As shipped: FAP alone (184 lines), with 5. FAP alone too wherever the table says 5, at a `GHOST_TOL_DEG` of 0.15.
- `GHOST_TOL_DEG` 0.3: cpd-1h 5, cpd-4 6, magnetite 5 and FAP 5.
- `GHOST_N_PARENTS` 16: cpd-1b, cpd-1c, cpd-1f and cpd-2 with 5, cpd-4 with 6 and FAP with 8.
