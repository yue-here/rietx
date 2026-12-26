# WP-2017, 2026-12-26: the numbers behind a chosen background

Written by `pass_20261226_background.py summary`; its docstring says what an arm is.
The shift is the largest move of a row that is no background coefficient, in plain
esd, against the shipped pick. An arm identical to the shipped one to the bit is
left out and counted under the table.

| Number | Value | Kind | Family | Pick | Shift | Rwp | Against a measurement |
|---|---|---|---|---|---|---|---|
| `shipped` | None | pspline | lab6 | 3° + air | 0  | 0.0871 | a +24.9 ppm |
| `shipped` | None | pspline | fap | 3° + air | 0  | 0.0878 |  |
| `shipped` | None | pspline | cpd1a | 3° + air | 0  | 0.1438 | corundum +0.07, zincite -0.74, fluorite +0.67 wt % |
| `shipped` | None | pspline | nac | 8° | 0  | 0.0946 |  |
| `shipped` | None | pspline | si640c | 3° | 0  | 0.0878 | against the measured blank λ -0.45, zero +0.46, Biso -0.23, size -0.81 esd |
| `shipped` | None | chebyshev | lab6 | order 10 | 0  | 0.0871 | a +24.8 ppm |
| `shipped` | None | chebyshev | fap | order 16 | 0  | 0.0880 |  |
| `shipped` | None | chebyshev | cpd1a | order 16 | 0  | 0.1449 | corundum +0.05, zincite -0.74, fluorite +0.69 wt % |
| `shipped` | None | chebyshev | nac | order 16 | 0  | 0.0858 |  |
| `shipped` | None | chebyshev | si640c | order 16 | 0  | 0.0706 | against the measured blank λ -0.41, zero +0.37, Biso +0.64, size +1.09 esd |
| `noise` | None | pspline | lab6 | 3° + air | 7.1e-07 phases.0.cell.a | 0.0871 | a +24.9 ppm |
| `noise` | None | pspline | fap | 3° + air | 2.1e-07 phases.0.cell.a | 0.0878 |  |
| `noise` | None | pspline | cpd1a | 3° + air | 8.4e-06 profile.v | 0.1438 | corundum +0.07, zincite -0.74, fluorite +0.67 wt % |
| `noise` | None | pspline | nac | 8° | 2.2e-06 phases.0.cell.a | 0.0946 |  |
| `noise` | None | pspline | si640c | 3° | 3.2e-06 source.lines.0.wavelength | 0.0878 | against the measured blank λ -0.45, zero +0.46, Biso -0.23, size -0.81 esd |
| `noise` | None | chebyshev | lab6 | order 10 | 5.5e-07 phases.0.cell.a | 0.0871 | a +24.8 ppm |
| `noise` | None | chebyshev | fap | order 16 | 1.8e-07 phases.0.cell.a | 0.0880 |  |
| `noise` | None | chebyshev | cpd1a | order 16 | 9.5e-06 profile.v | 0.1449 | corundum +0.05, zincite -0.74, fluorite +0.69 wt % |
| `noise` | None | chebyshev | nac | order 16 | 2.4e-06 phases.0.cell.a | 0.0858 |  |
| `noise` | None | chebyshev | si640c | order 16 | 3.2e-06 source.lines.0.wavelength | 0.0706 | against the measured blank λ -0.41, zero +0.37, Biso +0.64, size +1.09 esd |
| `blank` | None | pspline | si640c |  | 0.81 phases.0.lor_size | 0.0734 | against the measured blank λ +0.00, zero +0.00, Biso +0.00, size +0.00 esd |
| `background.auto.HUMP_TRIGGER` | 0.025 | pspline | nac | 3° | 1.5 profile.y | 0.0929 |  |
| `background.auto.HUMP_TRIGGER` | 0.1 | pspline | lab6 | 8° + air | 0.37 profile.y | 0.0874 | a +25.0 ppm |
| `background.auto.HUMP_TRIGGER` | 0.1 | pspline | si640c | 8° | 3.8 phases.0.lor_size | 0.1039 | against the measured blank λ -1.06, zero +1.21, Biso -2.79, size -4.46 esd |
| `background.auto._KNOT_STEP_HUMPY_DEG` | 1.5 | pspline | lab6 | 1.5° + air | 0.48 profile.y | 0.0868 | a +24.8 ppm |
| `background.auto._KNOT_STEP_HUMPY_DEG` | 1.5 | pspline | fap | 1.5° + air | 1.6 phases.0.atoms.CA2.biso | 0.0871 |  |
| `background.auto._KNOT_STEP_HUMPY_DEG` | 1.5 | pspline | cpd1a | 1.5° + air | 0.51 phases.0.atoms.O.biso | 0.1429 | corundum +0.02, zincite -0.74, fluorite +0.72 wt % |
| `background.auto._KNOT_STEP_HUMPY_DEG` | 1.5 | pspline | si640c | 1.5° | 1 phases.0.lor_strain | 0.0791 | against the measured blank λ -0.47, zero +0.47, Biso +0.26, size -0.21 esd |
| `background.auto._KNOT_STEP_HUMPY_DEG` | 6.0 | pspline | lab6 | 6° + air | 0.31 phases.0.atoms.B.biso | 0.0873 | a +25.0 ppm |
| `background.auto._KNOT_STEP_HUMPY_DEG` | 6.0 | pspline | fap | 6° + air | 0.74 phases.0.atoms.CA2.biso | 0.0885 |  |
| `background.auto._KNOT_STEP_HUMPY_DEG` | 6.0 | pspline | cpd1a | 6° + air | 0.54 phases.1.scale | 0.1454 | corundum +0.08, zincite -0.77, fluorite +0.69 wt % |
| `background.auto._KNOT_STEP_HUMPY_DEG` | 6.0 | pspline | si640c | 6° | 2.6 phases.0.lor_size | 0.0976 | against the measured blank λ -0.90, zero +1.00, Biso -1.87, size -3.32 esd |
| `background.auto._KNOT_STEP_SMOOTH_DEG` | 4.0 | pspline | nac | 4° | 0.53 profile.y | 0.0937 |  |
| `background.auto._KNOT_STEP_SMOOTH_DEG` | 16.0 | pspline | nac | 16° | 2.8 profile.x | 0.0946 |  |
| `background.auto.AIR_SCATTER_TRIGGER` | 0.6 | pspline | lab6 | 3° | 0.038 profile.x | 0.0871 | a +24.9 ppm |
| `background.diagnostics.AIR_GAIN_CHEBYSHEV_TERMS` | 2 | pspline | nac | 3° | 1.5 profile.y | 0.0929 |  |
| `background.diagnostics.AIR_GAIN_CHEBYSHEV_TERMS` | 8 | pspline | lab6 | 8° | 0.29 phases.0.atoms.B.biso | 0.0874 | a +25.0 ppm |
| `background.diagnostics.AIR_GAIN_CHEBYSHEV_TERMS` | 8 | pspline | fap | 3° | 0.53 phases.0.lor_size | 0.0884 |  |
| `background.diagnostics.AIR_GAIN_CHEBYSHEV_TERMS` | 8 | pspline | cpd1a | 3° | 0.19 phases.2.lor_size | 0.1456 | corundum +0.09, zincite -0.74, fluorite +0.65 wt % |
| `background.diagnostics.ENVELOPE_WINDOW_DEG` | 1.5 | pspline | nac | 3° | 1.5 profile.y | 0.0929 |  |
| `background.diagnostics.ENVELOPE_WINDOW_DEG` | 6.0 | pspline | lab6 | 8° | 0.29 phases.0.atoms.B.biso | 0.0874 | a +25.0 ppm |
| `background.diagnostics.ENVELOPE_WINDOW_DEG` | 6.0 | pspline | si640c | 3° + air | 0.52 phases.0.lor_size | 0.0885 | against the measured blank λ -0.35, zero +0.33, Biso -0.05, size -0.28 esd |
| `background.diagnostics.ENVELOPE_QUANTILE` | 5.0 | pspline | lab6 | 8° + air | 0.37 profile.y | 0.0874 | a +25.0 ppm |
| `background.diagnostics.ENVELOPE_QUANTILE` | 20.0 | pspline | nac | 3° | 1.5 profile.y | 0.0929 |  |
| `schemas.instrument.PSPLINE_LAMBDA_SMOOTH` | 0.5 | pspline | lab6 | 3° + air | 0.099 phases.0.atoms.B.biso | 0.0870 | a +24.9 ppm |
| `schemas.instrument.PSPLINE_LAMBDA_SMOOTH` | 0.5 | pspline | fap | 3° + air | 0.29 phases.0.atoms.CA2.biso | 0.0877 |  |
| `schemas.instrument.PSPLINE_LAMBDA_SMOOTH` | 0.5 | pspline | cpd1a | 3° + air | 0.17 phases.0.atoms.O.biso | 0.1436 | corundum +0.08, zincite -0.73, fluorite +0.65 wt % |
| `schemas.instrument.PSPLINE_LAMBDA_SMOOTH` | 0.5 | pspline | nac | 8° | 0.15 phases.0.scale | 0.0943 |  |
| `schemas.instrument.PSPLINE_LAMBDA_SMOOTH` | 0.5 | pspline | si640c | 3° | 0.39 phases.0.lor_size | 0.0863 | against the measured blank λ -0.38, zero +0.36, Biso -0.02, size -0.44 esd |
| `schemas.instrument.PSPLINE_LAMBDA_SMOOTH` | 2.0 | pspline | lab6 | 3° + air | 0.099 phases.0.atoms.B.biso | 0.0871 | a +24.9 ppm |
| `schemas.instrument.PSPLINE_LAMBDA_SMOOTH` | 2.0 | pspline | fap | 3° + air | 0.22 phases.0.atoms.CA2.biso | 0.0880 |  |
| `schemas.instrument.PSPLINE_LAMBDA_SMOOTH` | 2.0 | pspline | cpd1a | 3° + air | 0.1 phases.1.scale | 0.1441 | corundum +0.07, zincite -0.75, fluorite +0.68 wt % |
| `schemas.instrument.PSPLINE_LAMBDA_SMOOTH` | 2.0 | pspline | nac | 8° | 0.2 phases.0.scale | 0.0950 |  |
| `schemas.instrument.PSPLINE_LAMBDA_SMOOTH` | 2.0 | pspline | si640c | 3° | 0.59 phases.0.lor_size | 0.0897 | against the measured blank λ -0.57, zero +0.60, Biso -0.56, size -1.39 esd |
| `background.select.PEAK_MASK_SIGMA` | 6.0 | chebyshev | fap | order 15 | 0.048 phases.0.atoms.CA1.biso | 0.0880 |  |
| `background.select.CHEBYSHEV_MAX_ORDER` | 8 | chebyshev | lab6 | order 8 | 0.31 profile.y | 0.0872 | a +24.9 ppm |
| `background.select.CHEBYSHEV_MAX_ORDER` | 8 | chebyshev | fap | order 8 | 0.75 phases.0.lor_size | 0.0886 |  |
| `background.select.CHEBYSHEV_MAX_ORDER` | 8 | chebyshev | cpd1a | order 8 | 0.86 phases.1.atoms.Zn.biso | 0.1489 | corundum +0.05, zincite -0.77, fluorite +0.72 wt % |
| `background.select.CHEBYSHEV_MAX_ORDER` | 8 | chebyshev | nac | order 8 | 1.3 profile.y | 0.0899 |  |
| `background.select.CHEBYSHEV_MAX_ORDER` | 8 | chebyshev | si640c | order 8 | 1.9 phases.0.lor_strain | 0.0855 | against the measured blank λ -0.31, zero +0.28, Biso +0.23, size -0.32 esd |
| `background.select.CHEBYSHEV_MAX_ORDER` | 32 | chebyshev | lab6 | order 30 | 3 phases.0.atoms.La.biso | 0.0859 | a +24.7 ppm |
| `background.select.CHEBYSHEV_MAX_ORDER` | 32 | chebyshev | fap | order 32 | 2.4 phases.0.atoms.CA2.biso | 0.0872 |  |
| `background.select.CHEBYSHEV_MAX_ORDER` | 32 | chebyshev | cpd1a | order 32 | 0.85 phases.0.atoms.O.biso | 0.1434 | corundum +0.17, zincite -0.71, fluorite +0.54 wt % |
| `background.select.CHEBYSHEV_MAX_ORDER` | 32 | chebyshev | nac | order 29 | 0.77 phases.0.atoms.Na1.biso | 0.0848 |  |
| `background.select.CHEBYSHEV_MAX_ORDER` | 32 | chebyshev | si640c | order 32 | 1.5 phases.0.lor_strain | 0.0676 | against the measured blank λ -0.39, zero +0.35, Biso +1.53, size +2.19 esd |
| `background.select.DW_STOP` | 0.9 | chebyshev | cpd1a | order 6 | 2.1 phases.0.scale | 0.1671 | corundum +0.41, zincite -0.71, fluorite +0.30 wt % |

Identical to the shipped pick to the bit:

- `background.auto.HUMP_TRIGGER` at 0.025: lab6, fap, cpd1a, si640c
- `background.auto.HUMP_TRIGGER` at 0.1: fap, cpd1a, nac
- `background.auto._KNOT_STEP_HUMPY_DEG` at 1.5: nac
- `background.auto._KNOT_STEP_HUMPY_DEG` at 6.0: nac
- `background.auto._KNOT_STEP_SMOOTH_DEG` at 4.0: lab6, fap, cpd1a, si640c
- `background.auto._KNOT_STEP_SMOOTH_DEG` at 16.0: lab6, fap, cpd1a, si640c
- `background.auto.AIR_SCATTER_TRIGGER` at 0.15: lab6, fap, cpd1a, nac, si640c
- `background.auto.AIR_SCATTER_TRIGGER` at 0.6: fap, cpd1a, nac, si640c
- `background.diagnostics.AIR_GAIN_CHEBYSHEV_TERMS` at 2: lab6, fap, cpd1a, si640c
- `background.diagnostics.AIR_GAIN_CHEBYSHEV_TERMS` at 8: nac, si640c
- `background.diagnostics.ENVELOPE_WINDOW_DEG` at 1.5: lab6, fap, cpd1a, si640c
- `background.diagnostics.ENVELOPE_WINDOW_DEG` at 6.0: fap, cpd1a, nac
- `background.diagnostics.ENVELOPE_QUANTILE` at 5.0: fap, cpd1a, nac, si640c
- `background.diagnostics.ENVELOPE_QUANTILE` at 20.0: lab6, fap, cpd1a, si640c
- `background.select.PEAK_MASK_SIGMA` at 1.5: lab6, fap, cpd1a, nac, si640c
- `background.select.PEAK_MASK_SIGMA` at 6.0: lab6, cpd1a, nac, si640c
- `background.select.PEAK_MASK_BASELINE_LAMBDA` at 5000000.0: lab6, fap, cpd1a, nac, si640c
- `background.select.PEAK_MASK_BASELINE_LAMBDA` at 20000000.0: lab6, fap, cpd1a, nac, si640c
- `background.select.DW_STOP` at 0.9: lab6, fap, nac, si640c
- `background.select.DW_STOP` at 3.6: lab6, fap, cpd1a, nac, si640c
