# WP-2017 group F: auto_background's pick near its triggers, re-run 2026-12-23

Run at `a0bc017b9`, Linux x86_64, Python 3.12.14, numpy 2.5.3, rietx-kernels 1.5.0, 2 workers, compiled tier on, one kernel thread.  Written by `group_f.py summary`; patterns and arms in its docstring.

Shipped triggers: `HUMP_TRIGGER` 0.05, `AIR_SCATTER_TRIGGER` 0.3.

| Pattern | Arm | hump score | air gain | knot step | air term | Rwp | evaluations | status | model shift vs pick (row) | background | reference | air code |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| si640c | pick | 0.0991 | 0.0669 | 3 | False | 0.0874401 | 127 | converged | — | — | λ -11.05 ppm from XND | yes |
| si640c | knot_flip | 0.0991 | 0.0669 | 8 | False | 0.1037923 | 132 | converged | 4.03 (`phases.0.lor_size`) | 144 | λ -11.41 ppm from XND | yes |
| si640c | air_flip | 0.0991 | 0.0669 | 3 | True | 0.0882155 | 121 | converged | 0.563 (`phases.0.lor_size`) | 26.2 | λ -11.01 ppm from XND | no |
| si640c | both_flip | 0.0991 | 0.0669 | 8 | True | 0.0975593 | 132 | converged | 2.19 (`phases.0.lor_strain`) | 187 | λ -11.20 ppm from XND | no |
| si640c | noise | 0.0991 | 0.0669 | 3 | False | 0.0874401 | 127 | converged | 2.87e-06 (`instrument.source.lines.0.wavelength`) | 1.96e-08 | λ -11.05 ppm from XND | yes |
| si640c | blank | — | — | — | — | 0.0734200 | 130 | converged | 0.877 (`phases.0.lor_size`) | 630 | λ -10.86 ppm from XND | no |
| cpd-1a | pick | 0.251 | 0.817 | 3 | True | 0.1420507 | 135 | converged | — | — | corundum +0.11, zincite -0.71, fluorite +0.61 wt % | no |
| cpd-1a | knot_flip | 0.251 | 0.817 | 8 | True | 0.1433817 | 135 | converged | 0.762 (`phases.2.lor_size`) | 20.6 | corundum +0.12, zincite -0.74, fluorite +0.63 wt % | no |
| cpd-1a | air_flip | 0.251 | 0.817 | 3 | False | 0.1438372 | 135 | converged | 0.299 (`phases.2.lor_size`) | 23.3 | corundum +0.13, zincite -0.71, fluorite +0.58 wt % | yes |
| cpd-1a | both_flip | 0.251 | 0.817 | 8 | False | 0.1588496 | 133 | converged | 2.14 (`phases.2.lor_size`) | 29.5 | corundum +0.14, zincite -0.74, fluorite +0.60 wt % | yes |
| cpd-1a | noise | 0.251 | 0.817 | 3 | True | 0.1420507 | 135 | converged | 1.53e-05 (`instrument.geometry.axial_sl`) | 5.52e-07 | corundum +0.11, zincite -0.71, fluorite +0.61 wt % | no |
| cpd-1b | pick | 0.356 | 0.45 | 3 | True | 0.1281139 | 160 | converged | — | — | corundum +0.12, zincite -0.15, fluorite +0.03 wt % | no |
| cpd-1b | knot_flip | 0.356 | 0.45 | 8 | True | 0.1283554 | 162 | converged | 0.173 (`phases.2.scale`) | 13.9 | corundum +0.11, zincite -0.15, fluorite +0.04 wt % | no |
| cpd-1b | air_flip | 0.356 | 0.45 | 3 | False | 0.1290118 | 160 | converged | 0.101 (`phases.2.scale`) | 17.8 | corundum +0.12, zincite -0.15, fluorite +0.03 wt % | yes |
| cpd-1b | both_flip | 0.356 | 0.45 | 8 | False | 0.1358050 | 162 | converged | 0.595 (`phases.1.scale`) | 21.1 | corundum +0.10, zincite -0.13, fluorite +0.03 wt % | yes |
| cpd-1b | noise | 0.356 | 0.45 | 3 | True | 0.1281139 | 160 | converged | 1.44e-06 (`phases.0.cell.a`) | 7.88e-08 | corundum +0.12, zincite -0.15, fluorite +0.03 wt % | no |
| cpd-1c | pick | 0.246 | 0.245 | 3 | False | 0.0944817 | 117 | converged | — | — | corundum +0.76, zincite -1.02, fluorite +0.28 wt % | yes |
| cpd-1c | knot_flip | 0.246 | 0.245 | 8 | False | 0.1005224 | 117 | converged | 1.66 (`instrument.geometry.axial_sl`) | 46.3 | corundum +0.89, zincite -1.21, fluorite +0.33 wt % | yes |
| cpd-1c | air_flip | 0.246 | 0.245 | 3 | True | 0.0941213 | 117 | converged | 0.0561 (`phases.0.scale`) | 14.8 | corundum +0.74, zincite -1.01, fluorite +0.28 wt % | no |
| cpd-1c | both_flip | 0.246 | 0.245 | 8 | True | 0.0964947 | 117 | converged | 1.5 (`instrument.geometry.axial_sl`) | 56.1 | corundum +0.85, zincite -1.17, fluorite +0.33 wt % | no |
| cpd-1c | noise | 0.246 | 0.245 | 3 | False | 0.0944817 | 117 | converged | 9.05e-06 (`instrument.geometry.sample_displacement`) | 1.6e-06 | corundum +0.76, zincite -1.02, fluorite +0.28 wt % | yes |
| cpd-1d | pick | 0.192 | 0.64 | 3 | True | 0.1136347 | 124 | converged | — | — | corundum +1.48, zincite -4.03, fluorite +2.55 wt % | no |
| cpd-1d | knot_flip | 0.192 | 0.64 | 8 | True | 0.1138912 | 123 | converged | 0.807 (`phases.2.lor_size`) | 15.6 | corundum +1.53, zincite -4.01, fluorite +2.49 wt % | no |
| cpd-1d | air_flip | 0.192 | 0.64 | 3 | False | 0.1144288 | 121 | converged | 0.144 (`phases.0.scale`) | 18.9 | corundum +1.50, zincite -4.04, fluorite +2.54 wt % | yes |
| cpd-1d | both_flip | 0.192 | 0.64 | 8 | False | 0.1223058 | 233 | converged | 1.46 (`phases.2.lor_size`) | 22.6 | corundum +1.55, zincite -3.98, fluorite +2.43 wt % | yes |
| cpd-1d | noise | 0.192 | 0.64 | 3 | True | 0.1136347 | 124 | converged | 1.01e-06 (`phases.2.cell.a`) | 3.94e-08 | corundum +1.48, zincite -4.03, fluorite +2.55 wt % | no |
| cpd-1e | pick | 0.208 | 0.6 | 3 | True | 0.1140335 | 157 | converged | — | — | corundum +2.21, zincite -2.50, fluorite +0.30 wt % | no |
| cpd-1e | knot_flip | 0.208 | 0.6 | 8 | True | 0.1142429 | 145 | converged | 0.532 (`phases.2.lor_size`) | 16.3 | corundum +2.23, zincite -2.49, fluorite +0.27 wt % | no |
| cpd-1e | air_flip | 0.208 | 0.6 | 3 | False | 0.1148233 | 146 | converged | 0.0842 (`phases.0.scale`) | 18.7 | corundum +2.21, zincite -2.51, fluorite +0.30 wt % | yes |
| cpd-1e | both_flip | 0.208 | 0.6 | 8 | False | 0.1221430 | 144 | converged | 1.1 (`phases.2.lor_size`) | 23 | corundum +2.25, zincite -2.47, fluorite +0.23 wt % | yes |
| cpd-1e | noise | 0.208 | 0.6 | 3 | True | 0.1140335 | 157 | converged | 3.94e-06 (`instrument.profile.v`) | 2.72e-07 | corundum +2.21, zincite -2.50, fluorite +0.30 wt % | no |
| cpd-1f | pick | 0.215 | 0.431 | 3 | True | 0.0996552 | 148 | converged | — | — | corundum +2.85, zincite -4.85, fluorite +2.00 wt % | no |
| cpd-1f | knot_flip | 0.215 | 0.431 | 8 | True | 0.1006493 | 126 | converged | 0.928 (`phases.2.lor_strain`) | 14.8 | corundum +2.95, zincite -4.92, fluorite +1.97 wt % | no |
| cpd-1f | air_flip | 0.215 | 0.431 | 3 | False | 0.1003322 | 138 | converged | 0.112 (`phases.0.scale`) | 18.1 | corundum +2.87, zincite -4.87, fluorite +2.00 wt % | yes |
| cpd-1f | both_flip | 0.215 | 0.431 | 8 | False | 0.1066723 | 127 | converged | 1.16 (`phases.0.scale`) | 20.8 | corundum +2.99, zincite -4.94, fluorite +1.95 wt % | yes |
| cpd-1f | noise | 0.215 | 0.431 | 3 | True | 0.0996552 | 148 | converged | 1.08e-06 (`instrument.geometry.axial_sl`) | 6.97e-08 | corundum +2.85, zincite -4.85, fluorite +2.00 wt % | no |
| cpd-1g | pick | 0.201 | 0.526 | 3 | True | 0.1083373 | 131 | converged | — | — | corundum +2.15, zincite -3.97, fluorite +1.82 wt % | no |
| cpd-1g | knot_flip | 0.201 | 0.526 | 8 | True | 0.1087520 | 134 | converged | 0.59 (`phases.2.lor_size`) | 13.6 | corundum +2.21, zincite -3.96, fluorite +1.75 wt % | no |
| cpd-1g | air_flip | 0.201 | 0.526 | 3 | False | 0.1090363 | 130 | converged | 0.099 (`phases.0.scale`) | 18.1 | corundum +2.16, zincite -3.98, fluorite +1.82 wt % | yes |
| cpd-1g | both_flip | 0.201 | 0.526 | 8 | False | 0.1159124 | 132 | converged | 1.26 (`phases.2.lor_size`) | 20.1 | corundum +2.25, zincite -3.94, fluorite +1.70 wt % | yes |
| cpd-1g | noise | 0.201 | 0.526 | 3 | True | 0.1083373 | 131 | converged | 1.25e-06 (`instrument.geometry.sample_displacement`) | 1.28e-07 | corundum +2.15, zincite -3.97, fluorite +1.82 wt % | no |
| cpd-1h | pick | 0.208 | 0.537 | 3 | True | 0.1108077 | 137 | converged | — | — | corundum +2.01, zincite -3.85, fluorite +1.84 wt % | no |
| cpd-1h | knot_flip | 0.208 | 0.537 | 8 | True | 0.1110650 | 153 | converged | 0.56 (`phases.1.scale`) | 15.3 | corundum +2.03, zincite -3.82, fluorite +1.80 wt % | no |
| cpd-1h | air_flip | 0.208 | 0.537 | 3 | False | 0.1115291 | 138 | converged | 0.145 (`phases.0.lor_size`) | 18.1 | corundum +2.02, zincite -3.86, fluorite +1.83 wt % | yes |
| cpd-1h | both_flip | 0.208 | 0.537 | 8 | False | 0.1182457 | 135 | converged | 1.02 (`phases.2.lor_size`) | 21.7 | corundum +2.07, zincite -3.81, fluorite +1.74 wt % | yes |
| cpd-1h | noise | 0.208 | 0.537 | 3 | True | 0.1108077 | 137 | converged | 4.68e-06 (`instrument.geometry.sample_displacement`) | 2.55e-07 | corundum +2.01, zincite -3.85, fluorite +1.84 wt % | no |

Si SRM 640c, each arm against the measured-blank arm on λ, zero and Biso (plain esd over the larger esd):

- pick: wavelength 0.429, zero_shift 0.422, biso 0.324
- knot_flip: wavelength 1.06, zero_shift 1.21, biso 3.05
- air_flip: wavelength 0.322, zero_shift 0.288, biso 0.126
- both_flip: wavelength 0.69, zero_shift 0.732, biso 1.6
- noise: wavelength 0.429, zero_shift 0.422, biso 0.324
