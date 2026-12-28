# auto_background with one spacing and no air term, against the pick (2026-12-27)

Yue, 2026-12-27: "10-13: drop them." Item 12 is `auto_background`'s two picks: 3° or 8° knots on `HUMP_TRIGGER`, and
the 1/(2θ) term on `AIR_SCATTER_TRIGGER`. The default is now a knot every 3° and no air term. It replaces two
rulings that kept the pick: 2026-10-20 (`docs/wp/2002-batch/rulings.md`) and 2026-11-16 (decision 9, group F).

Measured by Claude on Windows before the change: 18 patterns with a protocol in the tree, the protocol's background
replaced, every fit converged. All of it is development data. Shifts are against the old pick, in textbook esds.

- 15 of 18 fits move. Biso moves by at most 1.72 (11-BM LaB6 660a in a capillary), a weight fraction by at most 0.10
  esd or 0.023 wt %, and FAP's Lorentzian size by 0.71.
- `FLAT_DIRECTION` goes from FAP and from SRM 660c, where the air term was the flat direction.
- The hump score was over its trigger on 92 of 97 patterns, so 3° was already nearly constant. The air score was over
  its trigger on 38 of 97.

| Reference value | old pick | 3°, air always | 3°, air never |
|---|---|---|---|
| CPD 1a to 1h, weighed; rms error, wt % | 2.239 | 2.239 | 2.245 |
| SRM 660c cell, Å | 4.156883 | 4.156883 | 4.156883 |

Against the fit under the measured empty capillary, 11-BM; largest row outside the background, then Biso:

| Pattern | old pick | 3°, air always | 3°, air never |
|---|---|---|---|
| Si SRM 640c | 0.88, 0.32 | 0.32, 0.13 | 0.88, 0.32 |
| LaB6 with cubic BN | 1.68, 0.51 | 0.39, 0.19 | 0.34, 0.21 |
| NAC (blank from another beamtime) | 2.13, 1.18 | 0.59, 0.59 | 0.62, 0.62 |
| LaB6 660a, 2 to 49.9° (blank from another beamtime) | 5.53, 2.11 | 2.34, 0.63 | 1.71, 0.43 |

## Pinned numbers that moved with it

| Number | before | after | Reference value |
|---|---|---|---|
| fluorapatite extinction screen, ΔBIC of `P - c -` | +3540.6 | +3547.7 | none; refuted both times |
| `P - - c` | +4958.3 | +4901.8 | none; refuted both times |
| `P - c c` | +6878.4 | +6837.7 | none; refuted both times |
| `P 31 - -` and `P 61 - -` | +10609.8 | +10551.6 | none; refuted both times |

The screen's prefit starts from `auto_background`. The order of the classes and the two kept ones are the same.

`tests/test_lebail_background_hump.py` compares its widths with a pattern without a hump, a simulated neutron one.
That arm took 8° knots, and now declares them. At 3° its Lorentzian Y reads 0.053 against 0.030, both ± 0.014, with 0
simulated. Over eight noise draws the two spacings agree: a mean Y of 0.033 and 0.029 in a Le Bail fit, 0.001 and
0.001 in a Pawley fit, −0.003 and −0.003 in a Rietveld fit.

Not tested: measured neutron data, and Bragg peaks broad enough for 3° knots to follow. The four blanks are one instrument.
No pattern was found on which 8° is better.
