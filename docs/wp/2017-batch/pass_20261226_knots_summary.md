# WP-2017, 2026-12-26: 3 deg knots, 8 deg knots and a measured blank

Written by `pass_20261226_knots.py summary`; its docstring says what each part is.

## Against the measured blank

The largest move from the blank fit, in plain esd (the larger of the two), of a row
that is no background coefficient; beside it the largest that is no profile term.

| Pattern | Score | Shipped step | Step | Largest | Largest, no profile term | Rwp |
|---|---|---|---|---|---|---|
| si640c | 0.0991 | 3 | 1.5 | 0.43 source.lines.0.wavelength | 0.43 source.lines.0.wavelength | 0.0791 |
| si640c | 0.0991 | 3 | 3 | 0.82 phases.0.lor_size | 0.82 phases.0.lor_size | 0.0878 |
| si640c | 0.0991 | 3 | 5 | 2.36 phases.0.lor_size | 2.36 phases.0.lor_size | 0.0934 |
| si640c | 0.0991 | 3 | 8 | 4.46 phases.0.lor_size | 4.46 phases.0.lor_size | 0.1039 |
| lab6_cbn | 0.0276 | 8 | 1.5 | 0.29 phases.0.scale | 0.29 phases.0.scale | 0.1688 |
| lab6_cbn | 0.0276 | 8 | 3 | 0.34 profile.y | 0.21 phases.1.atoms.N1.biso | 0.1696 |
| lab6_cbn | 0.0276 | 8 | 5 | 0.75 profile.y | 0.36 phases.1.atoms.B1.biso | 0.1708 |
| lab6_cbn | 0.0276 | 8 | 8 | 1.44 profile.y | 0.59 phases.0.atoms.La1.biso | 0.1721 |
| lab6_660a | 0.0299 | 8 | 1.5 | 2.07 profile.x | 0.58 phases.0.atoms.La.biso | 0.0869 |
| lab6_660a | 0.0299 | 8 | 3 | 1.16 profile.y | 0.25 phases.0.atoms.La.biso | 0.0874 |
| lab6_660a | 0.0299 | 8 | 5 | 0.96 profile.x | 0.46 phases.0.atoms.La.biso | 0.0881 |
| lab6_660a | 0.0299 | 8 | 8 | 5.05 profile.x | 1.91 phases.0.atoms.La.biso | 0.0902 |
| nac | 0.0491 | 8 | 1.5 | 0.99 profile.y | 0.60 phases.1.atoms.F.biso | 0.0895 |
| nac | 0.0491 | 8 | 3 | 0.67 profile.x | 0.63 phases.0.atoms.F1.biso | 0.0929 |
| nac | 0.0491 | 8 | 5 | 2.02 profile.y | 1.07 phases.0.atoms.F1.biso | 0.0942 |
| nac | 0.0491 | 8 | 8 | 2.07 profile.y | 1.17 phases.0.atoms.F1.biso | 0.0946 |

## Planted truth, five seeds

Mean over the seeds of (fitted - true) / plain esd.

| Crystallite, nm | Background | Score | Shipped step | Step | scale | size | Zn Biso | O Biso |
|---|---|---|---|---|---|---|---|---|
| 3 | flat | 0.813 | 3 | 3 | -0.9 | -0.0 | -0.9 | +0.3 |
| 3 | flat | 0.813 | 3 | 8 | -0.5 | -0.8 | +0.5 | +0.4 |
| 3 | hump | 0.804 | 3 | 3 | +7.4 | +6.1 | +0.1 | -2.7 |
| 3 | hump | 0.804 | 3 | 8 | +27.1 | +14.2 | +12.0 | +3.9 |
| 6 | flat | 0.626 | 3 | 3 | -0.7 | +0.5 | -1.0 | +0.6 |
| 6 | flat | 0.626 | 3 | 8 | -0.7 | +1.0 | -1.6 | +0.2 |
| 6 | hump | 0.592 | 3 | 3 | +6.3 | +5.2 | +1.0 | -1.3 |
| 6 | hump | 0.592 | 3 | 8 | +22.7 | +13.5 | +8.6 | +2.6 |
| 12 | flat | 0.285 | 3 | 3 | -0.6 | +0.0 | -0.7 | +0.8 |
| 12 | flat | 0.285 | 3 | 8 | -1.6 | -1.1 | -0.6 | +0.6 |
| 12 | hump | 0.312 | 3 | 3 | +5.3 | +4.5 | +1.6 | -0.3 |
| 12 | hump | 0.312 | 3 | 8 | +20.3 | +14.2 | +8.4 | +2.3 |
| 50 | flat | 0.040 | 8 | 3 | -0.7 | -0.9 | -0.4 | +0.8 |
| 50 | flat | 0.040 | 8 | 8 | -0.6 | -0.8 | -0.4 | +0.8 |
| 50 | hump | 0.115 | 3 | 3 | +2.3 | +2.2 | +0.8 | +0.1 |
| 50 | hump | 0.115 | 3 | 8 | +12.1 | +11.1 | +4.8 | +1.8 |
