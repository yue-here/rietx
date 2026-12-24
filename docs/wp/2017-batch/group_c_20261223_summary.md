# WP-2017 group C: the seven `bccg` constants on Pawley fits, re-run 2026-12-23

Run at `099a91e68`, Linux x86_64, Python 3.12.14, numpy 2.5.3, rietx-kernels 1.5.0, 2 workers, compiled tier on, one kernel thread.  Written by `group_c.py summary`; arms and reads in its docstring.

## Each family's shipped fit

| Family | Pawley columns | Rwp | evaluations | stages converged | `projected_cg` calls (largest n) | `bccg.solve` calls | noise arm, plain esd (background) |
|---|---|---|---|---|---|---|---|
| fap | 206 | 0.0785642 | 35 | 5/5 | 37 (220) | 0 | 2.49e-07 (1.05e-08) |
| nac | 62 | 0.0755715 | 28 | 5/5 | 0 (0) | 0 | 2.5e-06 (3.06e-09) |
| cpd1a | 105 | 0.1742748 | 110 | 5/5 | 0 (0) | 0 | 1.05e-06 (2.88e-08) |

## Each arm against its family's shipped fit

Plain esd over the larger of the two arms' esds (`_shift`); `unreached` is bit-identical rows, Rwp and evaluations.  Reference: the arm's distance from the family's reference, shipped's in brackets, in the reference's unit.

| Constant | Arm | Family | Rwp | evaluations (× shipped) | model | background | unreached | `solve` calls | reference |
|---|---|---|---|---|---|---|---|---|---|
| `_PCG_TOL` | 0.1 | fap | 0.0785768 | 43 (1.23) | 1.34 | 0.122 | no | 0 | a_gsas 9.02e-04 (9.03e-04); c_gsas 7.04e-04 (7.06e-04) |
| `_PCG_TOL` | 0.1 | nac | 0.0755715 | 28 (1.00) | 0 | 0 | yes | 0 | a_nac 2.11e-04 (2.11e-04); a_caf2 1.47e-03 (1.47e-03) |
| `_PCG_TOL` | 0.1 | cpd1a | 0.1742748 | 110 (1.00) | 0 | 0 | yes | 0 | — |
| `_PCG_TOL` | 0.0001 | fap | 0.0785642 | 36 (1.03) | 7.21e-08 | 4.1e-09 | no | 0 | a_gsas 9.03e-04 (9.03e-04); c_gsas 7.06e-04 (7.06e-04) |
| `_PCG_TOL` | 0.0001 | nac | 0.0755715 | 28 (1.00) | 0 | 0 | yes | 0 | a_nac 2.11e-04 (2.11e-04); a_caf2 1.47e-03 (1.47e-03) |
| `_PCG_TOL` | 0.0001 | cpd1a | 0.1742748 | 110 (1.00) | 0 | 0 | yes | 0 | — |
| `_PCG_TOL` | 1e-08 | fap | 0.0785642 | 35 (1.00) | 0 | 0 | yes | 0 | a_gsas 9.03e-04 (9.03e-04); c_gsas 7.06e-04 (7.06e-04) |
| `_PCG_TOL` | 1e-08 | nac | 0.0755715 | 28 (1.00) | 0 | 0 | yes | 0 | a_nac 2.11e-04 (2.11e-04); a_caf2 1.47e-03 (1.47e-03) |
| `_PCG_TOL` | 1e-08 | cpd1a | 0.1742748 | 110 (1.00) | 0 | 0 | yes | 0 | — |
| `_PCG_TOL` | 1e-12 | fap | 0.0785642 | 35 (1.00) | 0 | 0 | yes | 0 | a_gsas 9.03e-04 (9.03e-04); c_gsas 7.06e-04 (7.06e-04) |
| `_PCG_TOL` | 1e-12 | nac | 0.0755715 | 28 (1.00) | 0 | 0 | yes | 0 | a_nac 2.11e-04 (2.11e-04); a_caf2 1.47e-03 (1.47e-03) |
| `_PCG_TOL` | 1e-12 | cpd1a | 0.1742748 | 110 (1.00) | 0 | 0 | yes | 0 | — |
| `_PCG_BUDGET_PER_VARIABLE` | 1 | fap | 0.0785642 | 35 (1.00) | 0 | 0 | yes | 0 | a_gsas 9.03e-04 (9.03e-04); c_gsas 7.06e-04 (7.06e-04) |
| `_PCG_BUDGET_PER_VARIABLE` | 1 | nac | 0.0755715 | 28 (1.00) | 0 | 0 | yes | 0 | a_nac 2.11e-04 (2.11e-04); a_caf2 1.47e-03 (1.47e-03) |
| `_PCG_BUDGET_PER_VARIABLE` | 1 | cpd1a | 0.1742748 | 110 (1.00) | 0 | 0 | yes | 0 | — |
| `_PCG_BUDGET_PER_VARIABLE` | 4 | fap | 0.0785642 | 35 (1.00) | 0 | 0 | yes | 0 | a_gsas 9.03e-04 (9.03e-04); c_gsas 7.06e-04 (7.06e-04) |
| `_PCG_BUDGET_PER_VARIABLE` | 4 | nac | 0.0755715 | 28 (1.00) | 0 | 0 | yes | 0 | a_nac 2.11e-04 (2.11e-04); a_caf2 1.47e-03 (1.47e-03) |
| `_PCG_BUDGET_PER_VARIABLE` | 4 | cpd1a | 0.1742748 | 110 (1.00) | 0 | 0 | yes | 0 | — |
| `_CAUCHY_ARMIJO` | 1e-05 | fap | 0.0785642 | 35 (1.00) | 0 | 0 | yes | 0 | a_gsas 9.03e-04 (9.03e-04); c_gsas 7.06e-04 (7.06e-04) |
| `_CAUCHY_ARMIJO` | 1e-05 | nac | 0.0755715 | 28 (1.00) | 0 | 0 | yes | 0 | a_nac 2.11e-04 (2.11e-04); a_caf2 1.47e-03 (1.47e-03) |
| `_CAUCHY_ARMIJO` | 1e-05 | cpd1a | 0.1742748 | 110 (1.00) | 0 | 0 | yes | 0 | — |
| `_CAUCHY_ARMIJO` | 0.001 | fap | 0.0785642 | 35 (1.00) | 0 | 0 | yes | 0 | a_gsas 9.03e-04 (9.03e-04); c_gsas 7.06e-04 (7.06e-04) |
| `_CAUCHY_ARMIJO` | 0.001 | nac | 0.0755715 | 28 (1.00) | 0 | 0 | yes | 0 | a_nac 2.11e-04 (2.11e-04); a_caf2 1.47e-03 (1.47e-03) |
| `_CAUCHY_ARMIJO` | 0.001 | cpd1a | 0.1742748 | 110 (1.00) | 0 | 0 | yes | 0 | — |
| `_CONVERGED_FRACTION` | 1e-05 | fap | 0.0785642 | 35 (1.00) | 0 | 0 | yes | 0 | a_gsas 9.03e-04 (9.03e-04); c_gsas 7.06e-04 (7.06e-04) |
| `_CONVERGED_FRACTION` | 1e-05 | nac | 0.0755715 | 28 (1.00) | 0 | 0 | yes | 0 | a_nac 2.11e-04 (2.11e-04); a_caf2 1.47e-03 (1.47e-03) |
| `_CONVERGED_FRACTION` | 1e-05 | cpd1a | 0.1742748 | 110 (1.00) | 0 | 0 | yes | 0 | — |
| `_CONVERGED_FRACTION` | 0.001 | fap | 0.0785642 | 35 (1.00) | 0 | 0 | yes | 0 | a_gsas 9.03e-04 (9.03e-04); c_gsas 7.06e-04 (7.06e-04) |
| `_CONVERGED_FRACTION` | 0.001 | nac | 0.0755715 | 28 (1.00) | 0 | 0 | yes | 0 | a_nac 2.11e-04 (2.11e-04); a_caf2 1.47e-03 (1.47e-03) |
| `_CONVERGED_FRACTION` | 0.001 | cpd1a | 0.1742748 | 110 (1.00) | 0 | 0 | yes | 0 | — |
| `_CONVERGED_RUNS` | 2 | fap | 0.0785642 | 35 (1.00) | 0 | 0 | yes | 0 | a_gsas 9.03e-04 (9.03e-04); c_gsas 7.06e-04 (7.06e-04) |
| `_CONVERGED_RUNS` | 2 | nac | 0.0755715 | 28 (1.00) | 0 | 0 | yes | 0 | a_nac 2.11e-04 (2.11e-04); a_caf2 1.47e-03 (1.47e-03) |
| `_CONVERGED_RUNS` | 2 | cpd1a | 0.1742748 | 110 (1.00) | 0 | 0 | yes | 0 | — |
| `_CONVERGED_RUNS` | 5 | fap | 0.0785642 | 35 (1.00) | 0 | 0 | yes | 0 | a_gsas 9.03e-04 (9.03e-04); c_gsas 7.06e-04 (7.06e-04) |
| `_CONVERGED_RUNS` | 5 | nac | 0.0755715 | 28 (1.00) | 0 | 0 | yes | 0 | a_nac 2.11e-04 (2.11e-04); a_caf2 1.47e-03 (1.47e-03) |
| `_CONVERGED_RUNS` | 5 | cpd1a | 0.1742748 | 110 (1.00) | 0 | 0 | yes | 0 | — |
| `_SMALL_FACTOR` | 100 | fap | 0.0785642 | 35 (1.00) | 0 | 0 | yes | 0 | a_gsas 9.03e-04 (9.03e-04); c_gsas 7.06e-04 (7.06e-04) |
| `_SMALL_FACTOR` | 100 | nac | 0.0755715 | 28 (1.00) | 0 | 0 | yes | 0 | a_nac 2.11e-04 (2.11e-04); a_caf2 1.47e-03 (1.47e-03) |
| `_SMALL_FACTOR` | 100 | cpd1a | 0.1742748 | 110 (1.00) | 0 | 0 | yes | 0 | — |
| `_SMALL_FACTOR` | 400 | fap | 0.0785642 | 35 (1.00) | 0 | 0 | yes | 0 | a_gsas 9.03e-04 (9.03e-04); c_gsas 7.06e-04 (7.06e-04) |
| `_SMALL_FACTOR` | 400 | nac | 0.0755715 | 28 (1.00) | 0 | 0 | yes | 0 | a_nac 2.11e-04 (2.11e-04); a_caf2 1.47e-03 (1.47e-03) |
| `_SMALL_FACTOR` | 400 | cpd1a | 0.1742748 | 110 (1.00) | 0 | 0 | yes | 0 | — |
| `_SMALL_RUNS` | 3 | fap | 0.0785642 | 35 (1.00) | 0 | 0 | yes | 0 | a_gsas 9.03e-04 (9.03e-04); c_gsas 7.06e-04 (7.06e-04) |
| `_SMALL_RUNS` | 3 | nac | 0.0755715 | 28 (1.00) | 0 | 0 | yes | 0 | a_nac 2.11e-04 (2.11e-04); a_caf2 1.47e-03 (1.47e-03) |
| `_SMALL_RUNS` | 3 | cpd1a | 0.1742748 | 110 (1.00) | 0 | 0 | yes | 0 | — |
| `_SMALL_RUNS` | 12 | fap | 0.0785642 | 35 (1.00) | 0 | 0 | yes | 0 | a_gsas 9.03e-04 (9.03e-04); c_gsas 7.06e-04 (7.06e-04) |
| `_SMALL_RUNS` | 12 | nac | 0.0755715 | 28 (1.00) | 0 | 0 | yes | 0 | a_nac 2.11e-04 (2.11e-04); a_caf2 1.47e-03 (1.47e-03) |
| `_SMALL_RUNS` | 12 | cpd1a | 0.1742748 | 110 (1.00) | 0 | 0 | yes | 0 | — |

Spy positive arm: 54 of 54 fits counted the extra `bccg.solve` call.
