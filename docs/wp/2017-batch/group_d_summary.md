# Group D: the blocked joint solve, forced each way

Measured 2026-12-20 by `group_d.py` in this directory, on branch `wp2017-one-group` cut
from `origin/main` at `a9c8dc2bb`. Platform macOS arm64, worktree `[dev]` venv, rietx
1.15.0.dev0, compiled tier on. Each family ran alone through the machine's suite lock.

## What the constant does

`blocked.DENSE_JACOBIAN_MAX_BYTES` (256 MiB) decides how a joint solve holds its
Jacobian. Below it the stacked matrix is assembled dense. Above it each pattern keeps its
own block, and the step's normal matrix is scattered block by block. Only joint fits read
it, so this WP's table named the wrong families: the four single-pattern protocol fits
never reach it. The three joint families below were chosen before any arm ran.

## Families and references

| Family | Patterns | Free columns | Dense Jacobian | Reference |
|---|---|---|---|---|
| `pbso4`: IUCr PbSO4 round robin, X-ray and neutron jointly | 2 | 46 | 8 598 × 46, 3.0 MiB | Hill's back-calculated neutron wavelength band, 1.91083-1.91290 Å |
| `cucr2o4`: APS 11-BM CuCr2O4 ramp, 98.9-134.0 K, zero and profile shared | 4 | 74 | 51 196 × 74, 28.9 MiB | the transition near 130 K (b - c per frame); development data |
| `lab6_ramp`: synthetic LaB6 ramp, parametric line on a(T) | 10 | 48 | 42 000 × 48, 15.4 MiB | the simulated slope, 2.0783e-5 Å/K |

All three sit below the cut, so the shipped constant runs them dense. The blocked arm is
what the same fit runs above it.

## Results

Bar: 0.1 plain esd over the larger of the two arms' esds, background rows read apart.
Control: the layout each final solve recorded, `dense` and `blocked` on every family.

| Family | Worst structural row | Worst background row | Worst esd ratio | Rwp, relative | Evaluations each way | Diagnostics |
|---|---|---|---|---|---|---|
| `pbso4` | 5.0e-8 esd, neutron zero | 2.4e-9 esd | 7.0e-9 | 2.4e-13 | 97 | same: `BACKGROUND_ABSORPTION` |
| `cucr2o4` | 7.1e-8 esd, profile U | 9.6e-10 esd | 1.5e-6 | 2.5e-12 | 286 | same: `FLAT_DIRECTION`, `HIGH_CORRELATION`, `STAGE_SLOW_DESCENT` |
| `lab6_ramp` | 2.9e-5 esd, profile V | 2.6e-7 esd | 1.4e-7 | 3.4e-12 | 56 | same: none |

Every free row that carries an esd in one arm carries one in the other. Every fit
converged.

## Distance from each reference, both arms

- `pbso4`: λ_N = 1.912524(52) Å in both arms, inside Hill's band.
- `cucr2o4`: b - c reads 4.65e-3, 2.50e-3, -9.6e-7 and 8.1e-7 Å at 98.9, 111.4, 122.7 and
  134.0 K in both arms. The split closes between 111 and 123 K, where the sequential
  preset's test puts it. The joint fit reads Rwp 0.227. Its figures show a low-angle
  feature near 1.5° that no model term covers, and the misfit at the 10° split peak.
  The comparison is between two arithmetic routes of one fit, so neither affects it.
- `lab6_ramp`: slope 2.07808e-5 ± 2.2e-9 Å/K in both arms, 1.02 esd below the truth. The
  slow test's note puts one noise draw at -1.04 to +0.32 esd over five seeds.

## Verdict

One answer on three families, the largest shift 2.9e-5 esd against a bar of 0.1. Wall
time was within noise either way here (0.6-17.8 s a fit); the blocked layout pays only
past the cut, which `docs/wp/1325-measure/scaling_results.txt` measured. The row moves to
`invariant` with two tests bounding it at 0.01 esd: the synthetic library in
`tests/test_parametric_series.py` and the PbSO4 joint pair in
`tests/test_acceptance_pbso4_round_robin.py`.

## Where the claim stops

The two layouts compute the same normal equations, so the refined values agree to
rounding. The covariance differs in one place. The blocked path applies the
pseudo-inverse cut per block, so a direction near the cut can be discarded by one
layout and kept by the other. On the PbSO4 pair the smallest eigenvalue of the
equilibrated normal matrix sits 5.0e11 times above the cut, and the slow test asserts
a margin of 1e6. Past the shipped cut, WP-1325's synthetic 70-pattern library (1.10 GiB
dense, 704 columns) read 1.6e-8 esd between the layouts on its coefficients
(`docs/wp/1325-measure/scaling_results.txt`). No real fit that large was run.

Figures: `tests/output/group_d_<family>_<layout>_h<k>.png`, first and last pattern of
each family (not committed).
