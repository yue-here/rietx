# WP-2017 group A: `lm.FTOL`'s tighter side on synthetic cases

Written by `group_a_ftol_synthetic.py summary` from 20 held-out noise draws per case (100-119); draws 0-9 tuned the cases and are not counted.  Distances in plain esd.  `acts`: shipped and 1e-10 both end on `ftol_runs`, 1e-10 after more iterations, and the move is past the noise arm.  `reaches`: shipped ends on `ftol_runs`, 1e-10 not on `exhausted_fp64`, the move past 0.1 and past 10x the noise arm, and 1e-10 nearer the minimum.  `agrees`: shipped within 0.1 of 1e-10.  Bars, registered before these draws ran: R acts and agrees on 18 of 20; P reaches on 18 of 20; C has 1e-8 past 0.1 and shipped within it on 18 of 20.

| case | arm | termination (count) | iterations | d to 1e-10 | d to minimum |
|---|---|---|---|---|---|
| R | 1e-8 | ftol_runs 20 | 29-29 | 0.00071-0.0011 | 0.00071-0.0011 |
| R | shipped | ftol_runs 20 | 31-31 | 0.00023-0.00047 | 0.00023-0.00047 |
| R | 1e-10 | exhausted_fp64 1, ftol_runs 19 | 32-34 | 0-0 | 0-0 |
| R | ref | exhausted_fp64 20 | 32-34 | 0-0 | 0-0 |
| R | noise | ftol_runs 20 | 31-31 | 0.00023-0.00047 | 0.00023-0.00047 |
| R | shift | shift_over_esd 20 | 20-20 | 0.039-0.051 | 0.039-0.051 |
| P | 1e-8 | ftol_runs 20 | 12-12 | 1.9-1.9 | 2.1-2.1 |
| P | shipped | ftol_runs 20 | 50-50 | 0.46-0.46 | 0.67-0.67 |
| P | 1e-10 | ftol_runs 20 | 88-88 | 0-0 | 0.21-0.21 |
| P | ref | slow_descent 20 | 101-101 | 0.069-0.069 | 0.14-0.14 |
| P | noise | ftol_runs 20 | 50-50 | 0.46-0.46 | 0.67-0.67 |
| P | shift | shift_over_esd 20 | 1-1 | 2.8-2.8 | 3-3 |
| C | 1e-8 | ftol_runs 20 | 24-24 | 0.24-0.24 | 0.27-0.27 |
| C | shipped | ftol_runs 20 | 35-35 | 0.057-0.057 | 0.083-0.083 |
| C | 1e-10 | ftol_runs 20 | 46-46 | 0-0 | 0.026-0.026 |
| C | ref | exhausted_fp64 20 | 61-61 | 0.021-0.021 | 0.0054-0.0054 |
| C | noise | ftol_runs 20 | 35-35 | 0.057-0.057 | 0.083-0.083 |
| C | shift | shift_over_esd 20 | 12-12 | 0.92-0.92 | 0.94-0.94 |

| case | acts | reaches | agrees | 1e-8 past 0.1 from the minimum | shipped within 0.1 of it |
|---|---|---|---|---|---|
| R | 19/20 | 0/20 | 20/20 | 0/20 | 20/20 |
| P | 20/20 | 20/20 | 0/20 | 20/20 | 0/20 |
| C | 20/20 | 0/20 | 20/20 | 20/20 | 20/20 |

How the gap grows with the row count, rho 0.9, draw 100:

| rows | shipped to 1e-10 | 1e-8 to 1e-10 | shipped termination | 1e-10 termination |
|---|---|---|---|---|
| 1e+04 | 0.0106 | 0.0443 | ftol_runs | ftol_runs |
| 1e+05 | 0.0338 | 0.142 | ftol_runs | ftol_runs |
| 1e+06 | 0.108 | 0.451 | ftol_runs | ftol_runs |

Diagnostics on R's shipped fits (level, code: fits): none.

Reading.  R is the case the 2026-11-17 ruling asked for: on a rietx fit that reaches its answer, 1e-10 reads (it ends on `ftol_runs` one to three iterations after 1e-9 rather than on the fp64 floor) and moves no refined number by a tenth of the bar.  P and C are the measure's positive arm: where the contraction is slow and the rows many, the shipped stop is short of the tighter one by more than the bar (P), and the same residual separates 1e-8 from 1e-9 (C).  How far 1e-9 stops short grows as the square root of the row count at a fixed contraction, so at the row counts of a single powder pattern (1e4 to 1e5) it is a few hundredths of an esd even at rho 0.9.

The `shift` arm is the shipped endpoint since WP-2317 R6: the shift test stops each case before `FTOL` is read.  On R it stops 0.039-0.051 plain esd from the minimum.  On the contraction it reads the undamped Gauss-Newton step, which is (1 - rho) of the distance when the left-out term lowers the curvature, so it stops 0.94 esd off at rho 0.9 (C) and at the start, 3 esd off, at rho 0.97 (P).  Recorded, not acted on here.
