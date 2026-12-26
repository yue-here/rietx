# WP-2017, 2026-12-26: starts far from the answer

Written by `pass_20261226_hard.py summary`; its docstring says what a start is.
A cell is the largest move of a row that is no background coefficient, in plain
esd, against the shipped constants from the same start; `reach` says the fit lands
on the family's answer, `miss` that it does not, and Rwp follows a miss.

| Number | Value | lab6 1.01 | lab6 1.03 | fap 1.01 | fap 1.03 | cpd1a 1.01 | cpd1a 1.03 | nac 1.01 | nac 1.03 | cpd1a zircon |
|---|---|---|---|---|---|---|---|---|---|---|
| `shipped` | None | miss 0.8616, 8 ev | miss 0.8614, 107 ev | reach 0.0925, 102 ev | reach 0.0925, 88 ev | reach 0.1671, 244 ev | miss 0.2766, 1140 ev | reach 0.0932, 570 ev | miss 0.8085, 516 ev | miss 0.1625, 191 ev |
| `noise` | None | miss 0, 1.00x, 0.8616 | miss 0.067, 0.79x, 0.8614 | reach 1.2e-07, 1.00x | reach 1.5e-07, 1.00x | reach 2e-06, 1.00x | miss 0.14, 0.93x, 0.2765 | reach 2.1e-06, 1.00x | miss 4.2, 0.93x, 0.8087 | miss 0.012, 1.05x, 0.1625 |
| `optimize.lm.FTOL` | 5e-10 | miss same | miss 0.00035, 1.42x, 0.8614 | reach same | reach same | reach same | miss same | reach same | miss same | miss same |
| `optimize.lm.FTOL` | 2e-09 | miss same | miss 0.00053, 0.93x, 0.8614 | reach same | reach same | reach same | miss same | reach same | miss same | miss same |
| `optimize.lm.FTOL` | 1e-08 | miss same | miss 0.00035, 0.62x, 0.8614 | reach same | reach same | reach same | miss same | reach same | miss same | miss same |
| `optimize.lm._CONVERGED_RUNS` | 2 | miss same | miss 2e+02, 2.93x, 0.8616 | reach 0.00014, 0.96x | reach 0.00089, 0.95x | reach 0.0028, 0.97x | miss 79, 0.51x, 0.3381 | reach 1.5e-05, 0.99x | miss 44, 0.36x, 0.8109 | miss 0.25, 1.50x, 0.1626 |
| `optimize.lm._CONVERGED_RUNS` | 6 | miss same | miss 0.064, 1.21x, 0.8614 | reach 5e-05, 1.06x | reach 0.0001, 1.15x | reach 0.0024, 1.09x | miss 0.33, 0.92x, 0.2765 | reach 5.4e-06, 1.02x | miss 52, 1.21x, 0.8112 | miss 0.014, 1.55x, 0.1625 |
| `optimize.lm.SLOW_DESCENT_ESD` | 0.5 | miss same | miss same | reach same | reach same | reach same | miss 0.037, 1.08x, 0.2765 | reach same | miss same | miss same |
| `optimize.lm.SLOW_DESCENT_ESD` | 2.0 | miss same | miss same | reach same | reach same | reach same | miss 0.027, 0.81x, 0.2766 | reach same | miss same | miss same |
| `optimize.lm._SLOW_DESCENT_WINDOW` | 50 | miss same | miss 0.0005, 0.97x, 0.8614 | reach same | reach same | reach same | miss 0.027, 0.96x, 0.2766 | reach same | miss same | miss same |
| `optimize.lm._SLOW_DESCENT_WINDOW` | 200 | miss same | miss same | reach same | reach same | reach same | miss 0.024, 1.05x, 0.2766 | reach same | miss same | miss same |
| `optimize.lm._SLOW_DESCENT_HORIZON` | 150 | miss same | miss same | reach same | reach same | reach same | miss 0.046, 0.89x, 0.2766 | reach same | miss same | miss same |
| `optimize.lm._SLOW_DESCENT_HORIZON` | 600 | miss same | miss same | reach same | reach same | reach same | miss 0.037, 1.08x, 0.2765 | reach same | miss same | miss same |
| `optimize.lm._CURVATURE_GATE` | 50.0 | miss same | miss same | reach same | reach same | reach same | miss same | reach same | miss same | miss same |
| `optimize.lm._CURVATURE_GATE` | 200.0 | miss same | miss same | reach same | reach same | reach same | miss same | reach same | miss same | miss same |
| `optimize.lm._LAMBDA_FAIL_FACTOR` | 5.0 | miss same | miss 3.8e+02, 2.84x, 0.8616 | reach same | reach 2e-07, 0.99x | reach same | miss 1, 0.74x, 0.2737 | reach same | miss 9.8, 0.36x, 0.8027 | miss 0.0037, 0.99x, 0.1625 |
| `optimize.lm._LAMBDA_FAIL_FACTOR` | 20.0 | miss same | miss 3.6e+02, 3.57x, 0.8616 | reach same | reach 1.6e-07, 1.02x | reach same | miss 96, 0.38x, 0.1672 | reach same | miss 47, 1.09x, 0.8102 | miss 0.0031, 1.08x, 0.1625 |
| `optimize.lm._LAMBDA_FAIL_FLOOR` | 0.05 | miss same | miss 28, 2.14x, 0.9567 | reach same | reach 2e-07, 0.99x | reach same | miss 1.2, 0.69x, 0.2736 | reach same | miss 31, 1.11x, 0.7945 | miss 0.0037, 1.07x, 0.1625 |
| `optimize.lm._LAMBDA_FAIL_FLOOR` | 0.2 | miss same | miss 9.9e+03, 4.08x, 0.8616 | reach same | reach 1.6e-07, 1.02x | reach same | miss 0.99, 0.72x, 0.8161 | reach same | miss 39, 0.89x, 0.7902 | miss 0.0084, 1.09x, 0.1625 |
| `optimize.lm._M_HI` | 5.0 | miss same | miss 0.052, 0.71x, 0.8614 | reach same | reach same | reach same | miss 1.4e+02, 0.54x, 0.3066 | reach same | miss 0.25, 1.00x, 0.8084 | miss 0.00064, 1.01x, 0.1625 |
| `optimize.lm._M_HI` | 20.0 | miss same | miss same | reach same | reach same | reach same | miss 0.31, 0.74x, 0.2770 | reach same | miss same | miss same |
| `optimize.lm._M_LO` | 0.2 | miss same | miss same | reach same | reach 1.7e-07, 1.01x | reach same | miss same | reach 4.7e-08, 1.00x | miss 2.9, 0.99x, 0.8090 | miss same |
| `optimize.lm._M_LO` | 0.8 | miss same | miss 0.13, 1.38x, 0.8614 | reach same | reach 2.7e-07, 0.98x | reach 0.001, 1.01x | miss 0.94, 0.59x, 0.2737 | reach 3.8e-08, 1.00x | miss 22, 0.99x, 0.8063 | miss 0.0027, 1.08x, 0.1625 |
| `optimize.lm._Q_TRIGGER` | 3 | miss same | miss same | reach same | reach same | reach same | miss same | reach same | miss same | miss same |
| `optimize.lm._Q_TRIGGER` | 10 | miss same | miss same | reach same | reach same | reach same | miss same | reach same | miss same | miss same |
| `optimize.lm._Q_WINDOW` | 5 | miss same | miss same | reach same | reach same | reach same | miss same | reach same | miss same | miss same |
| `optimize.lm._Q_WINDOW` | 20 | miss same | miss same | reach same | reach same | reach same | miss same | reach same | miss same | miss same |
| `optimize.lm._POLISH_FEASIBLE` | 5e-11 | miss same | miss same | reach same | reach same | reach same | miss same | reach same | miss same | miss same |
| `optimize.lm._POLISH_FEASIBLE` | 2e-10 | miss same | miss same | reach same | reach same | reach same | miss same | reach same | miss same | miss same |
| `optimize.lm._POLISH_STATIONARY` | 5e-09 | miss same | miss same | reach same | reach same | reach same | miss same | reach same | miss same | miss same |
| `optimize.lm._POLISH_STATIONARY` | 2e-08 | miss same | miss same | reach same | reach same | reach same | miss same | reach same | miss same | miss same |
| `model.forward.WINDOW_MOVE_FWHM` | 1.5 | miss same | miss 0.023, 0.71x, 0.8614 | reach 0.0014, 1.00x | reach 0.005, 1.07x | reach 1.6e-06, 1.00x | miss 0.75, 0.65x, 0.2737 | reach 0.00067, 0.92x | miss 2.8, 1.13x, 0.8065 | miss 0.001, 0.98x, 0.1625 |
| `model.forward.WINDOW_MOVE_FWHM` | 6.0 | miss same | miss 31, 2.72x, 1.1578 | reach 0.0022, 1.00x | reach 0.0014, 0.94x | reach 2.1e-06, 1.01x | miss 43, 0.85x, 0.3182 | reach 0.00016, 1.02x | miss 21, 1.08x, 0.8093 | miss 0.05, 1.21x, 0.1625 |
| `optimize.least_squares.TIED_BOUND_MARGIN` | 5e-10 | miss same | miss same | reach same | reach same | reach same | miss same | reach same | miss same | miss same |
| `optimize.least_squares.TIED_BOUND_MARGIN` | 2e-09 | miss same | miss same | reach same | reach same | reach same | miss same | reach same | miss same | miss same |
| `params.vector.CELL_SAFETY_FRACTION` | 0.075 | miss same | miss same | reach same | reach same | reach same | miss same | reach same | miss same | miss same |
| `params.vector.CELL_SAFETY_FRACTION` | 0.3 | miss same | miss same | reach same | reach same | reach same | miss same | reach same | miss same | miss same |
| `params.vector.CELL_SAFETY_ANGLE_DEG` | 3.0 | miss same | miss same | reach same | reach same | reach same | miss same | reach same | miss same | miss same |
| `params.vector.CELL_SAFETY_ANGLE_DEG` | 12.0 | miss same | miss same | reach same | reach same | reach same | miss same | reach same | miss same | miss same |
| `params.vector.CELL_SAFETY_PAD_A` | 0.025 | miss same | miss same | reach same | reach same | reach same | miss same | reach same | miss same | miss same |
| `params.vector.CELL_SAFETY_PAD_A` | 0.1 | miss same | miss same | reach same | reach same | reach same | miss same | reach same | miss same | miss same |
| `schemas.plan.INTERMEDIATE_FTOL` | 5e-07 | miss same | miss same | reach same | reach same | reach same | miss same | reach 1.1e-07, 1.03x | miss 45, 1.17x, 0.8102 | miss same |
| `schemas.plan.INTERMEDIATE_FTOL` | 2e-06 | miss same | miss same | reach same | reach same | reach same | miss same | reach 1.1e-06, 0.41x | miss 11, 1.02x, 0.8059 | miss same |
| `schemas.plan.INTERMEDIATE_FTOL` | 1e-09 | miss same | miss same | reach same | reach same | reach same | miss same | reach 5.3e-06, 1.28x | miss 35, 1.66x, 0.8065 | miss same |
| `schemas.plan.PHASE_SUPPORT_SIGMA` | 1.5 | miss same | miss same | reach same | reach same | reach same | miss 0.69, 0.86x, 0.2647 | reach same | miss same | miss same |
| `schemas.plan.PHASE_SUPPORT_SIGMA` | 6.0 | miss same | miss same | reach same | reach same | reach same | miss 1.1, 0.73x, 0.2736 | reach same | miss same | miss 1, 0.75x, 0.1626 |
