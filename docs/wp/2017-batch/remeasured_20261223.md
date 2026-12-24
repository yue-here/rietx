# WP-2017: the November groups run again on 2026-12-23

The groups below were measured on 2026-11-16 and 17, and `main` has moved since. Each was run again with its own script on `b72e862db` (`main` at `a46df2922` merged in; group M on `7f0d63f35`), Linux x86_64, numpy 2.5.3, rietx-kernels 1.5.0. The `group_*_summary.md` files stay as the November record. This file lists the numbers an audit row quoted that read differently, and since 2026-12-24 the rows' evidence quotes this file's. Shifts are in plain esd.

**No conclusion changes.** Group O is repeated in part only. Groups B, C, F and Q have their own `*_20261223_summary.md` files.

| Group | What a row quotes | November | 2026-12-23 |
|---|---|---|---|
| E | `XTOL` 1e-8 on Si SRM 640c | 0.0049, at 0.90× the evaluations | 0.00032, at 0.94× |
| E | `BOUND_HIT_ESD_FRAC`, largest gap | 5.7e-5 (174× under) | 6.7e-5 (149× under) |
| E | `BOUND_HIT_COS_MIN`, free optima, ftol 1e-6 and 1e-9 | 1.6e-7 at most | 2.2e-7 at most |
| E | the same at ftol 1e-4 | 5.7e-5, under the 1e-4 threshold | 1.1e-4, over it in 1 of 5 |
| E | the same at ftol 1e-3 | over it in 3 of 5 | over it in 4 of 5 |
| G | cpd-1a corundum, scale over esd | 8.7 | 9.1 |
| G | cpd-1a with zircon, largest shift of the arms without the hold | 0.206 (zircon's scale) | 0.185 (the same row) |
| J | FAP Le Bail against Rietveld | 1.93σ low | 1.84σ low |
| J | SRM 1976a Le Bail against Rietveld | 2.84σ low | 2.78σ low |
| L | `SOLVE_K_TRIALS` on Ba₂FeSbSe₅: ΔBIC of the winner and of the runner-up k | 143.9 and 47.9 | 147.9 and 122.9 |
| L | the same: wall time of one k trial against two | 0.21× | 0.29× |
| M | `BISO_SEED`, no closing stage | FAP 0.119, LaB₆ 0.199 | FAP 0.150, LaB₆ 0.184 |
| M | `BISO_SEED`, behind it (FAP, NAC, LaB₆) | 0.0093 at most | 0.038 at most |
| M | `HARMONIC_WEIGHT_SEED`, behind the closing stage | 0.015 at most | 0.019 at most |
| M | the same without it | 0.26 to 1.44 | 0.26 to 1.44 |
| N | `FLOOR_SEED_DEG`, esd of cpd-1a's zero widths at ×1 and ÷10 | 51 and 4.26 | 218 and 19.2 |
| N | the same at ×10 | 511 | no esd: `COVARIANCE_DIRECTION_DISCARDED` |
| O | `PARAMETER_INTERVAL_XTOL` at 1e-2, largest shift of an end | 0.0026 | 0.0052 (cpd-1a's zincite scale) |
| P | `AXIAL_SIZING_FLOOR`, no closing stage, 0.05 against 0.02 | FAP 0.516, cpd-1a 0.349, LaB₆ 0.210 | 0.517, 0.325, 0.229 |
| P | the same, 0.01 against 0.02 | FAP 0.158, cpd-1a 0.269 | 0.198, 0.061 |
| P | the same behind the closing stage, FAP and cpd-1a | 0.0095 at most | FAP 0.027, cpd-1a 0.113 |
| P | `REFLECTION_MARGIN_DEG`, a polish at 5 or 20° | 0.057 at most | 0.061 at most |
| R | `width_twins_held`, rows other than widths, hold removed | LaB₆ 9.73, cpd-1a 4.35, NAC 0.96, CuCr₂O₄ 0.17 | 9.55, 3.88, 0.87, 0.08 |
| R | cpd-1a weight fractions, held (wt %) | 1.717 / 3.354 / 94.928 | 1.677 / 3.378 / 94.945 |
| R | cpd-1a `y`, held | 0.060 | 0.069 |

- **`STAGE_WINDOWS_STALE` (group P).** The shipped rule is as silent as it was: from cells 3 % too large, LaB₆, NAC and cpd-1a all miss their answers with no warning. The cases around it have gone.
  - Under the schedule from before WP-2045, the round-robin chain no longer runs away: cpd-1b's warm fit ends at `axial_sl` 0.0010, where November's reached 554.
  - Read on every stage at 1×, the rule would now report cpd-1a alone (its `profile` stage loses 43 times its fraction). In November it also reported LaB₆, NAC and the chain, and FAP, which reaches its answer.
- **Group L.** All 24 arms keep the pick and every class's ranking, and none reached the walk past a refused k. The runner-up k on Ba₂FeSbSe₅ is now much closer to the winner. We have not traced why.
- **Group O is repeated in part.** On cpd-1a every arm of the five interval constants was run, and no end moves by more than 0.0052. On the Pnma set and FAP only the reference setting was run. It gives November's intervals. The fraction grid (`FRACTION_PROFILE_*`) was not run again.
- **NAC from a cell 3 % too large** now ends at Rwp 0.802 (0.139 in November), a wrong answer with no `MODEL_FAR_FROM_DATA`. The Rwp bar this PR removes would have flagged it.
- **Group I** repeats: the zero shift and cell moves agree with November's to 1 ppm on the flat plates.
- **Group M's script** needed two repairs. Its synthetic corundum left `b` untied from `a`, which is now refused, and its plan did not ask for a closing stage, which a hand-built plan no longer gets by default. Without the second repair both of its arms ran without the stage.
