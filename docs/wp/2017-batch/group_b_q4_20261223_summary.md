# WP-2017 group B, Q4: `BVLS_MAX_COLUMNS` on three Pawley fits, re-run 2026-12-23

Rows: 9 fits, head `a0bc017b966811de20043ffb482c9db17fdcbd45`, Linux x86_64, numpy 2.5.3, rietx-kernels 1.5.0.  Written by `group_b_q4.py summary`; the raw rows are not committed.

Columns: the constant; the largest LM solve's column count and the path it took; solves by path; Rwp; evaluations; status; the largest shift of any row against `shipped` in plain esd over the larger esd, and of the background rows apart.

| family | arm | constant | largest solve | its path | BVLS / PCG solves | Rwp | evals | status | shift vs shipped | bkg shift |
|---|---|---|---|---|---|---|---|---|---|---|
| fap | shipped | 128 | 220 | pcg | 0 / 37 | 0.078564 | 35 | converged | — | — |
| fap | noise | 128 | 220 | pcg | 0 / 37 | 0.078564 | 35 | converged | 2.49e-07 phases.0.cell.a | 1.05e-08 |
| fap | flip | 220 | 220 | bvls | 37 / 0 | 0.078564 | 35 | converged | 4.85e-08 instrument.geometry.sample_displacement | 2.65e-08 |
| nac | shipped | 128 | 76 | bvls | 26 / 0 | 0.075572 | 28 | converged | — | — |
| nac | noise | 128 | 76 | bvls | 26 / 0 | 0.075572 | 28 | converged | 2.5e-06 phases.0.cell.a | 3.06e-09 |
| nac | flip | 75 | 76 | pcg | 23 / 4 | 0.075572 | 29 | converged | 0.0167 instrument.profile.y | 0.00136 |
| cpd1a | shipped | 128 | 122 | bvls | 107 / 0 | 0.174275 | 110 | converged | — | — |
| cpd1a | noise | 128 | 122 | bvls | 107 / 0 | 0.174275 | 110 | converged | 1.05e-06 phases.0.cell.c | 2.88e-08 |
| cpd1a | flip | 121 | 122 | pcg | 90 / 18 | 0.174274 | 111 | converged | 0.0633 phases.0.cell.c | 0.00202 |

## References

- fap shipped: a_gsas 9.372627(0.000031) vs 9.371724; c_gsas 6.886573(0.000031) vs 6.885867
- fap flip: a_gsas 9.372627(0.000031) vs 9.371724; c_gsas 6.886573(0.000031) vs 6.885867
- nac shipped: a_nac 10.251211(0.000004) vs 10.251; a_caf2 5.464572(0.000006) vs 5.4631
- nac flip: a_nac 10.251211(0.000004) vs 10.251; a_caf2 5.464572(0.000006) vs 5.4631

## Codes

- cpd1a shipped: DISPERSION_NEGLECTED, PAWLEY_OFF_DATA_RIDGED, PAWLEY_OVERLAP_UNRESOLVED, SPACE_GROUP_SETTING_ASSUMED
- fap shipped: DISPERSION_NEGLECTED, FLOOR_HIT, PATTERN_UNDERSAMPLED, PAWLEY_OFF_DATA_RIDGED, PAWLEY_OVERLAP_UNRESOLVED, RESOLUTION_NOT_POSITIVE
- fap noise: DISPERSION_NEGLECTED, FLOOR_HIT, PATTERN_UNDERSAMPLED, PAWLEY_OFF_DATA_RIDGED, PAWLEY_OVERLAP_UNRESOLVED, RESOLUTION_NOT_POSITIVE
- nac shipped: CAPILLARY_OFFSET_UNAVAILABLE, PAWLEY_OFF_DATA_RIDGED
- nac noise: CAPILLARY_OFFSET_UNAVAILABLE, PAWLEY_OFF_DATA_RIDGED
- cpd1a noise: DISPERSION_NEGLECTED, PAWLEY_OFF_DATA_RIDGED, PAWLEY_OVERLAP_UNRESOLVED, SPACE_GROUP_SETTING_ASSUMED
- nac flip: CAPILLARY_OFFSET_UNAVAILABLE, PAWLEY_OFF_DATA_RIDGED
- fap flip: DISPERSION_NEGLECTED, FLOOR_HIT, PATTERN_UNDERSAMPLED, PAWLEY_OFF_DATA_RIDGED, PAWLEY_OVERLAP_UNRESOLVED, RESOLUTION_NOT_POSITIVE
- cpd1a flip: DISPERSION_NEGLECTED, PAWLEY_OFF_DATA_RIDGED, PAWLEY_OVERLAP_UNRESOLVED, SPACE_GROUP_SETTING_ASSUMED
