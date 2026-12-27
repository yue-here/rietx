# WP-2017 group Q, measured, re-run 2026-12-23

Raw: `group_q.jsonl`, 58 rows; head `a0bc017b9`, Linux x86_64, Python 3.12.14, numpy 2.5.3, kernels 1.5.0.

## Refused

- ('lebail', 'pbso4'): FileNotFoundError: durham-topas/pbso4 not on this machine

## Q1, the synthetic (truth La 0.355, B 0.276 Å²)

| arm | La Biso | (La − truth)/esd | B Biso | (B − truth)/esd | a (Å) | bkg/truth 26-30° | worst absorption | Rwp | evals | noise twin, worst plain esd |
|---|---|---|---|---|---|---|---|---|---|---|
| cheb | 0.3778(0.0132) | 1.72 | 0.2783(0.0862) | 0.03 | 4.156800(6.9e-06) | 0.974 | 0.012 phases.0.atoms.0.biso | 0.06080 | 71 | 4.2e-07 phases.0.cell.a |
| ps1 | 0.3693(0.0146) | 0.98 | 0.2564(0.0952) | -0.21 | 4.156800(7.7e-06) | 0.895 | 0.011 phases.0.atoms.0.biso | 0.06720 | 72 | 3.1e-07 phases.0.cell.a |
| ps001 | 0.3728(0.0130) | 1.37 | 0.2747(0.0844) | -0.01 | 4.156800(6.7e-06) | 0.995 | 0.015 phases.0.atoms.1.biso | 0.05921 | 71 | 4.7e-07 instrument.geometry.sample_displacement |
| snip3 | 0.4746(0.0137) | 8.70 | 0.2978(0.0850) | 0.26 | 4.156799(6.8e-06) | 0.988 | 0.011 phases.0.atoms.0.biso | 0.05971 | 77 | 4.4e-07 phases.0.cell.a |
| snip6 | 0.4368(0.0136) | 6.02 | 0.3243(0.0868) | 0.56 | 4.156799(6.9e-06) | 0.991 | 0.009 phases.0.atoms.0.biso | 0.06115 | 73 | 5.3e-07 phases.0.cell.a |
| truth | 0.3735(0.0128) | 1.44 | 0.2669(0.0835) | -0.11 | 4.156799(6.7e-06) | 1.000 | 0.010 phases.0.atoms.0.biso | 0.05934 | 70 | 6.1e-07 phases.0.cell.a |

Strongest peak 20000 counts; seed FWHM 0.0480°, half-window 7 points (#1569: 7); FWHM off the cheb fit 2.56 points; cheb background BackgroundChebyshev n=16.

Other count levels and Poisson draws (plain arms only):

| peak | seed | arm | peak counts | La Biso | (La − truth)/esd | B Biso | (B − truth)/esd | bkg/truth 26-30° | worst absorption |
|---|---|---|---|---|---|---|---|---|---|
| 2000 | 20261112 | cheb | 2000 | 0.4033(0.0816) | 0.59 | 0.0000(0.3986) | -0.69 | 0.972 | 0.022 |
| 2000 | 20261112 | snip3 | 2000 | 0.5554(0.0873) | 2.30 | 0.0000(0.3895) | -0.71 | 0.992 | 0.016 |
| 2000 | 20261112 | truth | 2000 | 0.3552(0.0780) | 0.00 | 0.0000(0.3856) | -0.72 | 0.997 | 0.020 |
| 20000 | 20261113 | cheb | 20000 | 0.3768(0.0131) | 1.66 | 0.1798(0.0844) | -1.14 | 0.975 | 0.012 |
| 20000 | 20261113 | snip3 | 20000 | 0.4632(0.0137) | 7.87 | 0.1843(0.0836) | -1.10 | 0.989 | 0.011 |
| 20000 | 20261113 | truth | 20000 | 0.3716(0.0127) | 1.30 | 0.1798(0.0819) | -1.17 | 1.001 | 0.010 |
| 20000 | 20261114 | cheb | 20000 | 0.3302(0.0130) | -1.91 | 0.1731(0.0839) | -1.23 | 0.975 | 0.012 |
| 20000 | 20261114 | snip3 | 20000 | 0.4154(0.0136) | 4.44 | 0.2482(0.0842) | -0.33 | 0.998 | 0.011 |
| 20000 | 20261114 | truth | 20000 | 0.3267(0.0126) | -2.25 | 0.1682(0.0810) | -1.33 | 1.000 | 0.010 |
| 200000 | 20261112 | cheb | 200000 | 0.3554(0.0036) | 0.11 | 0.2783(0.0258) | 0.09 | 0.992 | 0.006 |
| 200000 | 20261112 | snip3 | 200000 | 0.3890(0.0042) | 8.02 | 0.2801(0.0296) | 0.14 | 0.956 | 0.024 |
| 200000 | 20261112 | truth | 200000 | 0.3551(0.0035) | 0.02 | 0.2750(0.0250) | -0.04 | 1.024 | 0.005 |

## Q1, real patterns in Rietveld (no truth: direction only)

### srm1976a

FWHM 8.47 points, half-window 23. Rwp cheb 0.11421, snip3 0.10975; GOF 2.177 / 2.091; worst absorption 0.062 phases.0.atoms.0.biso / 0.141 phases.0.atoms.0.biso; codes added ['HIGH_CORRELATION'], dropped [].

| row | cheb | snip3 | Δ / larger esd |
|---|---|---|---|
| `phases.0.atoms.0.biso` | 0.992548(0.018) | 1.27196(0.02) | +14.01 |
| `phases.0.atoms.1.biso` | 0.962696(0.027) | 1.31388(0.029) | +12.15 |

Noise twin of cheb: worst 3.3e-07 plain esd (instrument.geometry.sample_transparency).

Noise twin of snip3: worst 4e-07 plain esd (instrument.geometry.sample_displacement).

### fap

FWHM 6.79 points, half-window 10. Rwp cheb 0.09283, snip3 0.09752; GOF 1.658 / 1.741; worst absorption 0.199 phases.0.atoms.2.biso / 0.272 phases.0.atoms.1.biso; codes added ['BACKGROUND_ABSORPTION'], dropped [].

| row | cheb | snip3 | Δ / larger esd |
|---|---|---|---|
| `phases.0.cell.a` | 9.37251(4.1e-05) | 9.37285(4.1e-05) | +8.31 |
| `phases.0.cell.b` | 9.37251(4.1e-05) | 9.37285(4.1e-05) | +8.31 |
| `phases.0.cell.c` | 6.88644(3.8e-05) | 6.88666(3.9e-05) | +5.69 |
| `phases.0.atoms.0.biso` | 0.374215(0.025) | 0.846485(0.033) | +14.38 |
| `phases.0.atoms.1.biso` | 0.249848(0.02) | 0.732421(0.027) | +18.08 |
| `phases.0.atoms.2.biso` | 0.245343(0.028) | 0.725626(0.036) | +13.37 |
| `phases.0.atoms.3.biso` | 1.16029(0.099) | 1.34387(0.11) | +1.61 |
| `phases.0.atoms.4.biso` | 0.346956(0.071) | 0.775502(0.085) | +5.03 |
| `phases.0.atoms.5.biso` | 0.600557(0.075) | 1.06603(0.091) | +5.11 |
| `phases.0.atoms.6.biso` | 0.513847(0.05) | 0.830966(0.059) | +5.33 |

Noise twin of cheb: worst 1.9e-07 plain esd (phases.0.cell.a).

Noise twin of snip3: worst 2.1e-07 plain esd (phases.0.cell.a).

## Q1, real patterns in Le Bail (no truth: direction only)

### corundum726

FWHM 11.46 points, half-window 24. Rwp cheb 0.14441, snip3 0.14761; GOF 1.892 / 1.933; worst absorption —  / — ; codes added ['FROZEN_COMPILE_STALE'], dropped [].

| row | cheb | snip3 | Δ / larger esd |
|---|---|---|---|
| `phases.0.cell.a` | 4.75821(8.8e-05) | 4.75823(8.9e-05) | +0.24 |
| `phases.0.cell.b` | 4.75821(8.8e-05) | 4.75823(8.9e-05) | +0.24 |
| `phases.0.cell.c` | 12.9894(0.0003) | 12.9894(0.0003) | -0.05 |
| `instrument.profile.u` | 0.00522133(0.0075) | -0.00303961(0.0074) | -1.11 |
| `instrument.profile.v` | 0.000453684(0.0078) | 0.0156908(0.0077) | +1.97 |
| `instrument.profile.w` | 0.016554(0.0019) | 0.014724(0.0019) | -0.97 |
| `instrument.profile.x` | 0.0192033(0.0029) | 0.0203756(0.0028) | +0.41 |
| `instrument.profile.y` | 0.0559566(0.0071) | 0.0282302(0.007) | -3.92 |

Noise twin of cheb: worst 6.3e-06 plain esd (phases.0.cell.a).

Noise twin of snip3: worst 1.4e-05 plain esd (phases.0.cell.a).

## Q2, `LEBAIL_CONVERGED_REL` (5 passes)

| family | arm | worst plain esd vs shipped | Rwp | evals | codes | stop / pair |
|---|---|---|---|---|---|---|
| lab6cbn | shipped | 0  | 0.136333 | 62 | LEBAIL_ALTERNATION_STOPPED | The Le Bail alternation stopped at the first pass that did not lower Rwp. Pass 1 of 2 was kept (Rwp % per pass: 13.633, 13.670). |
| lab6cbn | 1e-3 | 0  | 0.136333 | 62 | LEBAIL_ALTERNATION_STOPPED | The Le Bail alternation stopped at the first pass that did not lower Rwp. Pass 1 of 2 was kept (Rwp % per pass: 13.633, 13.670). |
| lab6cbn | 1e-5 | 0  | 0.136333 | 62 | LEBAIL_ALTERNATION_STOPPED | The Le Bail alternation stopped at the first pass that did not lower Rwp. Pass 1 of 2 was kept (Rwp % per pass: 13.633, 13.670). |
| lab6cbn | noise | 1.3e-06 phases.0.cell.a | 0.136333 | 62 | LEBAIL_ALTERNATION_STOPPED | The Le Bail alternation stopped at the first pass that did not lower Rwp. Pass 1 of 2 was kept (Rwp % per pass: 13.633, 13.670). |
| fap | shipped | 0  | 0.088688 | 15 | LEBAIL_ALTERNATION_STOPPED | The Le Bail alternation reached the cap of 5 passes with Rwp still falling. Pass 5 of 5 was kept (Rwp % per pass: 10.555, 9.651, 9.290, 9.038, 8.869). |
| fap | 1e-3 | 0  | 0.088688 | 15 | LEBAIL_ALTERNATION_STOPPED | The Le Bail alternation reached the cap of 5 passes with Rwp still falling. Pass 5 of 5 was kept (Rwp % per pass: 10.555, 9.651, 9.290, 9.038, 8.869). |
| fap | 1e-5 | 0  | 0.088688 | 15 | LEBAIL_ALTERNATION_STOPPED | The Le Bail alternation reached the cap of 5 passes with Rwp still falling. Pass 5 of 5 was kept (Rwp % per pass: 10.555, 9.651, 9.290, 9.038, 8.869). |
| fap | noise | 1.7e-07 phases.0.cell.a | 0.088688 | 15 | LEBAIL_ALTERNATION_STOPPED | The Le Bail alternation reached the cap of 5 passes with Rwp still falling. Pass 5 of 5 was kept (Rwp % per pass: 10.555, 9.651, 9.290, 9.038, 8.869). |
| cpd1a | shipped | 0  | 0.256860 | 274 | LEBAIL_ALTERNATION_STOPPED | The Le Bail alternation stopped at the first pass that did not lower Rwp. Pass 1 of 2 was kept (Rwp % per pass: 25.686, 26.786). |
| cpd1a | 1e-3 | 0  | 0.256860 | 274 | LEBAIL_ALTERNATION_STOPPED | The Le Bail alternation stopped at the first pass that did not lower Rwp. Pass 1 of 2 was kept (Rwp % per pass: 25.686, 26.786). |
| cpd1a | 1e-5 | 0  | 0.256860 | 274 | LEBAIL_ALTERNATION_STOPPED | The Le Bail alternation stopped at the first pass that did not lower Rwp. Pass 1 of 2 was kept (Rwp % per pass: 25.686, 26.786). |
| cpd1a | noise | 6.2e-07 phases.0.cell.a | 0.256860 | 274 | LEBAIL_ALTERNATION_STOPPED | The Le Bail alternation stopped at the first pass that did not lower Rwp. Pass 1 of 2 was kept (Rwp % per pass: 25.686, 26.786). |

## Q2, `StageSpec:lebail_tol`

| family | arm | worst plain esd vs shipped | Rwp | evals | codes | stop / pair |
|---|---|---|---|---|---|---|
| lab6cbn | shipped | 0  | 0.136333 | 62 |  |  |
| lab6cbn | 1e-6 | 0  | 0.136333 | 62 |  |  |
| lab6cbn | 1e-9 | 0  | 0.136333 | 62 |  |  |
| lab6cbn | noise | 1.3e-06 phases.0.cell.a | 0.136333 | 62 |  |  |
| fap | shipped | 0  | 0.105547 | 32 |  | 506 share 1.0000 |
| fap | 1e-6 | 0  | 0.105547 | 32 |  | 506 share 1.0000 |
| fap | 1e-9 | 0  | 0.105547 | 32 |  | 506 share 1.0000 |
| fap | noise | 1.6e-07 phases.0.cell.a | 0.105547 | 32 |  | 506 share 1.0000 |
| cpd1a | shipped | 0  | 0.256860 | 274 |  |  |
| cpd1a | 1e-6 | 0  | 0.256860 | 274 |  |  |
| cpd1a | 1e-9 | 0  | 0.256860 | 274 |  |  |
| cpd1a | noise | 6.2e-07 phases.0.cell.a | 0.256860 | 274 |  |  |

## Q2, `LEBAIL_GAP_CYCLES` (Rietveld protocol, gap read at 5, 2, 20)

| family | twin | ratio at 5 | at 2 | at 20 | n_cycles echoed | Rwp |
|---|---|---|---|---|---|---|
| cpd1a | plain | 0.5487 | 0.5338 | 0.6297 | [5, 2, 20] | 0.16256 |
| cpd1a | noise | 0.5487 | 0.5338 | 0.6297 | [5, 2, 20] | 0.16256 |
| fap | plain | 0.9796 | 0.7635 | 1.0517 | [5, 2, 20] | 0.09283 |
| fap | noise | 0.9796 | 0.7635 | 1.0517 | [5, 2, 20] | 0.09283 |
| lab6cbn | plain | 0.9785 | 0.9784 | 0.9785 | [5, 2, 20] | 0.16866 |
| lab6cbn | noise | 0.9785 | 0.9784 | 0.9785 | [5, 2, 20] | 0.16866 |

