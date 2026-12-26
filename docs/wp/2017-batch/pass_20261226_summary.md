# WP-2017, 2026-12-26: each number halved and doubled on one tree

Written by `pass_20261226.py summary`; its docstring says what an arm, a fit and a
shift are.  A cell is the largest move of a row that is no background coefficient,
in plain esd, and names the row where it is over 0.1.  `same` is bit-identical rows
and evaluations.  A code that comes or goes stands in brackets.

| Number | Value | R lab6 | R fap | R cpd1a | R nac | P fap | P cpd1a | P nac |
|---|---|---|---|---|---|---|---|---|
| `noise` | None | 5e-07 | 1.7e-07 | 7e-06 | 2e-06 | 2.5e-07 | 4.6e-07 | 2.5e-06 |
| `model.forward.AXIAL_SIZING_FLOOR` | 0.01 | same | **0.2** geometry.axial_sl | 0.061 | same | same | same | same |
| `model.forward.AXIAL_SIZING_FLOOR` | 0.04 | **0.12** profile.x | **0.27** p0.scale | **0.13** p0.scale | same | 0.086 | same | same |
| `model.forward.AXIAL_SL_START` | 0.01 | same | same | 0.0006 | same | same | same | same |
| `model.forward.AXIAL_SL_START` | 0.04 | same | same | 0.057 | same | same | same | same |
| `model.forward.AXIAL_HL_START` | 0.005 | same | same | same | same | same | same | same |
| `model.forward.AXIAL_HL_START` | 0.04 | same | same | same | same | same | same | same |
| `model.forward.AXIAL_NODE_STEP` | 1.5e-06 | 3.3e-08 | 5.1e-08 | 3.1e-06 | same | same | same | same |
| `model.forward.AXIAL_NODE_STEP` | 6e-06 | 7.2e-08 | 6.5e-08 | 6.3e-06 | same | same | same | same |
| `model.forward.REFLECTION_MARGIN_DEG` | 0.25 | same | 0.0073 | same | same | 0.061 | same | 2.8e-08 |
| `model.forward.REFLECTION_MARGIN_DEG` | 1.0 | same | 0.0048 | same | same | 0.051 | same | 1.3e-08 |
| `model.forward.WINDOW_AREA_TOL` | 0.01 | **0.19** profile.x | **0.93** p0.lor_size | **1** p0.scale | 0.079 | **0.21** profile.y | **1.9** p0.cell.c | 0.092 |
| `model.forward.WINDOW_AREA_TOL` | 0.04 | **2** profile.x | **0.89** p0.lor_size | **0.54** p0.scale | 0.058 | **0.28** profile.y (RESOLUTION_NOT_POSITIVE) | **2.8** p0.cell.c (CONSTRAINT_ACTIVE) | 0.071 |
| `model.forward.WINDOW_MIN_DEG` | 0.15 | **0.63** profile.x | **0.27** p0.lor_size | **0.16** p0.scale | **0.57** profile.x | **0.11** profile.y (RESOLUTION_NOT_POSITIVE) | **2.4** p0.cell.a | **0.77** profile.x |
| `model.forward.WINDOW_MIN_DEG` | 0.6 | **0.29** profile.x | **0.41** p0.scale | **0.46** p0.cell.c | **0.23** profile.x | **0.14** profile.y | **2.3** p0.cell.c | **0.29** profile.x |
| `model.forward.WINDOW_MOVE_FWHM` | 1.5 | 0.048 | 0.0014 | 2.7e-06 | 0.00067 | 1.5e-05 | 0.064 | 0.0028 |
| `model.forward.WINDOW_MOVE_FWHM` | 6.0 | 0.017 | 0.0022 | 3.7e-06 | 0.00016 | 8.9e-07 | **0.32** p0.cell.c | 0.0097 |
| `model.forward.HKL_INTENSITY_START_FLOOR` | 0.5 |  |  |  |  | same | same | same |
| `model.forward.HKL_INTENSITY_START_FLOOR` | 2.0 |  |  |  |  | same | same | same |
| `model.forward.PAWLEY_OVERLAP_FWHM_FRAC` | 0.25 |  |  |  |  | 0.03 | same | same |
| `model.forward.PAWLEY_OVERLAP_FWHM_FRAC` | 1.0 |  |  |  |  | same | **1.2** p0.cell.a | same |
| `model.forward.PAWLEY_OFF_DATA_LAMBDA` | 0.5 |  |  |  |  | 0.00014 | **1.2** p0.cell.c | 3.7e-08 |
| `model.forward.PAWLEY_OFF_DATA_LAMBDA` | 2.0 |  |  |  |  | 0.00029 | **1.4** p0.cell.c | 1.3e-08 |
| `model.forward.PAWLEY_OFF_DATA_SCALE_FLOOR` | 0.5 |  |  |  |  | same | same | same |
| `model.forward.PAWLEY_OFF_DATA_SCALE_FLOOR` | 2.0 |  |  |  |  | same | same | same |
| `model.profiles.fcj.NODES_PER_FWHM` | 3.0 | **0.35** profile.w | **0.29** geometry.axial_sl | 0.00079 | same | **0.27** profile.w (RESOLUTION_NOT_POSITIVE) | same | same |
| `model.profiles.fcj.NODES_PER_FWHM` | 12.0 | 0.038 | 0.0084 | 0.047 | same | 0.014 | same | same |
| `model.profiles.fcj.MIN_NODES` | 4 | same | same | same | same | same | same | same |
| `model.profiles.fcj.MIN_NODES` | 16 | 0.039 | 0.01 | 0.046 | same | 0.016 | same | same |
| `model.profiles.fcj.MAX_NODES` | 32 | 0.05 | same | same | same | same | same | same |
| `model.profiles.fcj.MAX_NODES` | 128 | same | same | same | same | same | same | same |
| `model.profiles.fcj.SKIP_EXTENT_FWHM_RATIO` | 0.01 | same | 0.017 | 0.013 | same | 0.031 | same | same |
| `model.profiles.fcj.SKIP_EXTENT_FWHM_RATIO` | 0.04 | 0.011 | 0.026 | **0.31** geometry.sample_displacement | same | 0.07 | same | same |
| `model.profiles.caglioti._MIN_GAMMA_G2` | 5e-09 | 0.03 | same | 2.4e-06 | same | same | same | same |
| `model.profiles.caglioti._MIN_GAMMA_G2` | 2e-08 | 0.0083 | same | 3.8e-06 | same | same | same | same |
| `optimize.lm.FTOL` | 5e-10 | same | same | same | same | same | same | same |
| `optimize.lm.FTOL` | 2e-09 | same | same | same | same | same | same | same |
| `optimize.lm.FTOL` | 1e-08 | same | same | same | same | same | same | same |
| `optimize.lm._CONVERGED_RUNS` | 2 | 0.039 | 0.00014 | 0.0028 | 1.4e-05 | 4.7e-08 | 0.00067 | 0.00013 |
| `optimize.lm._CONVERGED_RUNS` | 6 | 0.00014 | 5e-05 | 0.0024 | 5.4e-06 | 4.9e-08 | 0.00085 | 1.8e-05 |
| `optimize.lm.SLOW_DESCENT_ESD` | 0.5 | same | same | same | same | same | same | same |
| `optimize.lm.SLOW_DESCENT_ESD` | 2.0 | same | same | same | same | same | same | same |
| `optimize.lm._SLOW_DESCENT_WINDOW` | 50 | same | same | same | same | same | same | same |
| `optimize.lm._SLOW_DESCENT_WINDOW` | 200 | same | same | same | same | same | same | same |
| `optimize.lm._SLOW_DESCENT_HORIZON` | 150 | same | same | same | same | same | same | same |
| `optimize.lm._SLOW_DESCENT_HORIZON` | 600 | same | same | same | same | same | same | same |
| `optimize.lm._CURVATURE_GATE` | 50.0 | same | same | same | same | same | same | same |
| `optimize.lm._CURVATURE_GATE` | 200.0 | same | same | same | same | same | same | same |
| `optimize.lm._LAMBDA_FAIL_FACTOR` | 5.0 | same | same | same | same | same | same | same |
| `optimize.lm._LAMBDA_FAIL_FACTOR` | 20.0 | same | same | same | same | same | same | same |
| `optimize.lm._LAMBDA_FAIL_FLOOR` | 0.05 | same | same | same | same | same | same | same |
| `optimize.lm._LAMBDA_FAIL_FLOOR` | 0.2 | same | same | same | same | same | same | same |
| `optimize.lm._M_HI` | 5.0 | same | same | same | same | same | same | same |
| `optimize.lm._M_HI` | 20.0 | same | same | same | same | same | same | same |
| `optimize.lm._M_LO` | 0.2 | same | same | same | same | same | same | same |
| `optimize.lm._M_LO` | 0.8 | 0.025 | same | 0.001 | same | 0.00087 | 1.8e-05 | same |
| `optimize.lm._Q_TRIGGER` | 3 | same | 6.1e-08 | same | same | same | same | same |
| `optimize.lm._Q_TRIGGER` | 10 | same | same | same | same | same | same | same |
| `optimize.lm._Q_WINDOW` | 5 | same | same | same | same | same | same | same |
| `optimize.lm._Q_WINDOW` | 20 | same | same | same | same | same | same | same |
| `optimize.lm._POLISH_FEASIBLE` | 5e-11 | same | same | same | same | same | same | same |
| `optimize.lm._POLISH_FEASIBLE` | 2e-10 | same | same | same | same | same | same | same |
| `optimize.lm._POLISH_STATIONARY` | 5e-09 | same | same | same | same | same | same | same |
| `optimize.lm._POLISH_STATIONARY` | 2e-08 | same | same | same | same | same | same | same |
| `optimize.lm.BVLS_MAX_COLUMNS` | 64 |  |  |  |  | same | 0.063 | 0.017 |
| `optimize.lm.BVLS_MAX_COLUMNS` | 256 |  |  |  |  | 3.5e-08 | same | same |
| `optimize.least_squares.FD_STEP` | 5e-07 | 0.017 | 3.4e-06 | 2.5e-05 | 5.7e-07 | 2.3e-06 | 5e-06 | 1.5e-06 |
| `optimize.least_squares.FD_STEP` | 2e-06 | 0.026 | 6.5e-06 | 3.1e-05 | 1.1e-06 | 4.4e-06 | 1e-05 | 3e-06 |
| `optimize.least_squares.TIED_BOUND_MARGIN` | 5e-10 | same | same | same | same |  |  |  |
| `optimize.least_squares.TIED_BOUND_MARGIN` | 2e-09 | same | same | same | same |  |  |  |
| `optimize.least_squares.PAWLEY_SPARSE_DENSITY` | 0.025 |  |  |  |  | 6.4e-08 | same | same |
| `optimize.least_squares.PAWLEY_SPARSE_DENSITY` | 0.1 |  |  |  |  | same | same | same |
| `optimize.bccg._PCG_TOL` | 5e-11 |  |  |  |  | same | same | same |
| `optimize.bccg._PCG_TOL` | 2e-10 |  |  |  |  | same | same | same |
| `optimize.bccg._PCG_BUDGET_PER_VARIABLE` | 1 |  |  |  |  | same | same | same |
| `optimize.bccg._PCG_BUDGET_PER_VARIABLE` | 4 |  |  |  |  | same | same | same |
| `optimize.bccg._CAUCHY_ARMIJO` | 5e-05 |  |  |  |  | same | same | same |
| `optimize.bccg._CAUCHY_ARMIJO` | 0.0002 |  |  |  |  | same | same | same |
| `optimize.statistics.FD_COLUMN_ERROR` | 0.5 | same | same | same | same | same | same | same |
| `optimize.statistics.FD_COLUMN_ERROR` | 2.0 | same | same | same | same | same | same | same |
| `params.vector.CELL_SAFETY_FRACTION` | 0.075 | same | same | same | same | same | same | same |
| `params.vector.CELL_SAFETY_FRACTION` | 0.3 | same | same | same | same | same | same | same |
| `params.vector.CELL_SAFETY_ANGLE_DEG` | 3.0 | same | same | same | same | same | same | same |
| `params.vector.CELL_SAFETY_ANGLE_DEG` | 12.0 | same | same | same | same | same | same | same |
| `params.vector.CELL_SAFETY_PAD_A` | 0.025 | same | same | same | same | same | same | same |
| `params.vector.CELL_SAFETY_PAD_A` | 0.1 | same | same | same | same | same | same | same |
| `params.vector.FLOOR_SEED_DEG` | 0.0005 | 5.4e-08 | same | 1.1e-06 | 2.9e-08 | 5e-08 | 8e-06 | 4.1e-08 |
| `params.vector.FLOOR_SEED_DEG` | 0.002 | 4.5e-08 | same | 2.5e-06 | 4.1e-08 | 6e-08 | 8.6e-07 | 5.1e-08 |
| `params.vector.FLOOR_SEED_UM2` | 0.0005 | same | same | same | same | same | same | same |
| `params.vector.FLOOR_SEED_UM2` | 0.002 | same | same | same | same | same | same | same |
| `schemas.plan.INTERMEDIATE_FTOL` | 5e-07 | same | same | same | same | 6.1e-08 | 0.00031 | same |
| `schemas.plan.INTERMEDIATE_FTOL` | 2e-06 | same | same | same | same | 5.1e-08 | 0.00057 | 2.6e-05 |
| `schemas.plan.INTERMEDIATE_FTOL` | 1e-09 | same | same | same | 5.4e-06 | 6.4e-08 | 0.002 | 1.8e-05 |
| `schemas.plan.PHASE_SUPPORT_SIGMA` | 1.5 | same | same | same | same |  |  |  |
| `schemas.plan.PHASE_SUPPORT_SIGMA` | 6.0 | same | same | same | same |  |  |  |
| `schemas.structure.BISO_SEED` | 0.25 | same | same | same | same |  |  |  |
| `schemas.structure.BISO_SEED` | 1.0 | same | same | same | same |  |  |  |
| `strategy.staged.BOUND_HIT_COS_MIN` | 5e-05 | same | same | same | same |  |  |  |
| `strategy.staged.BOUND_HIT_COS_MIN` | 0.0002 | same | same | same | same |  |  |  |
| `strategy.staged.BOUND_HIT_ESD_FRAC` | 0.005 | same | same | same | same |  |  |  |
| `strategy.staged.BOUND_HIT_ESD_FRAC` | 0.02 | same | same | same | same |  |  |  |
| `schemas.instrument.TCHZ_CEILING_DEG` | 90.0 | same | same | same | same |  |  |  |
| `schemas.instrument.TCHZ_CEILING_DEG` | 360.0 | same | same | same | same |  |  |  |
