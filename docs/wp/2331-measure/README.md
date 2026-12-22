# WP-2331: the `.instprm` width terms against GSAS-II 5.8.4

Measured 2026-12-08 on macOS arm64, rietx at the WP branch's base
(`d53513d9b`), GSAS-II 5.8.4 from `rietx-bench/tools/gsas2`. GSAS-II is run
through its scripting API and never read.

## What runs

- `g2sim.py` simulates one bank in GSAS-II: LaB6 (`tests/data/nist_srm660c_100a.cif`),
  9000 to 32000 µs, 20 000 points, d from 0.91 to 2.94 Å, 21 reflections at
  18 distinct positions. The phase's sample broadening is switched off (size
  10⁶ µm, mustrain 0), so the only Lorentzian width left is the
  instrument's. It saves the calculated pattern and GSAS-II's own reflection
  list, which carries each reflection's position, σ², γ, α and β.
- `compare.py` evaluates rietx's laws and `back_to_back_pseudovoigt` at
  the same reflections and fits one intensity per position by linear least
  squares. It prints the widths against GSAS-II's list and the worst
  residual over the pattern as a fraction of the tallest peak.
- `laws.py` fits the d-law of a key's contribution to one column of the
  reflection list, as the difference from the baseline divided by the key's
  value.
- `run.sh <out-dir>` runs all of it: the baseline `base.instprm`, then each
  of `X`, `Y`, `Z`, `beta-q` and `sig-q` alone at two values.

## The numbers

The baseline (#1067's W10 gate): position, σ², α and β agree with GSAS-II's
reflection list to 0 relative difference. The pattern agrees to
**2.2e-4** of the tallest peak, under the 1e-3 bar.

| key, value | GSAS-II's γ against the candidate law | worst residual / peak height |
| --- | --- | --- |
| `X` 2, 10 | γ = X·d, to 8.6e-6 µs | 8.0e-4, **3.3e-3** |
| `Y` 2, 10 | γ = Y·d², to 8.6e-6 µs | **2.2e-3**, **3.1e-3** |
| `Z` 2, 10 | γ = Z, to 8.6e-6 µs | 3.0e-4, **1.5e-3** |

The 8.6e-6 µs is GSAS-II's own size term at 10⁶ µm, which the candidate law
leaves out. So `Z`, `X` and `Y` are exactly rietx's `gam0`, `gam1` and
`gam2`, in µs, µs/Å and µs/Å².

Four of the six profile comparisons miss the 1e-3 bar, though the widths
agree exactly. The worst point is always on the rising edge, 0.27 to 0.29 of
the combined FWHM Γ before the pulse junction. The residual grows with the
Lorentzian share η. Three probes find no cause on rietx's side that a spelling
change would remove (`probe_lorentz_sign.py`, `probe_blend_widths.py`, `probe_free_eta.py`, each run on `X_10.npz` and `Y_10.npz`):

- The manual's printed Lorentzian argument `p = −αΔT + iαγ/2` raises the
  worst residual to 2.0e-2 and 2.5e-2. The other three ways of giving each
  half of the blend σ or σ_Γ and γ or Γ raise it to between 6.6e-2 and 1.7e-1.
- Fitting each half's weight freely, so η is unconstrained, leaves the worst
  residual at 3.3e-3 and 3.2e-3. The fitted η sit within 0.01 of TCH's except
  at overlapped positions.

So rietx's function-3 shape and GSAS-II's differ by up to about 3e-3 of peak
height wherever γ is a large share of the width. That difference is the
bank profile's, not the keys'. It applies to any γ, including `gam-0`,
`gam-1` and `gam-2` read from a GSAS iparm today.

`probe_exact_convolution.py` convolves the pulse with the TCH pseudo-Voigt
numerically, at the widths of the worst reflection (d = 2.939 Å at X = 10,
Γ = 85.9 µs, η = 0.42). rietx's analytic shape agrees with it to **3.6e-8**
of peak height. So rietx computes function 3 exactly under its own reading of
the manual (the combined-Γ blend, `model/profiles/tof.py` decision 2), and GSAS-II computes a function up to 3.3e-3 away from it. No exact
implementation of that reading can meet the 1e-3 bar against GSAS-II on a profile this
Lorentzian.

| key, value | column | law | max relative misfit |
| --- | --- | --- | --- |
| `beta-q` 0.1, 0.5 | β (1/µs) | β += beta-q / d² | 2.7e-16 |
| `sig-q` 1, 5 | σ² (µs²) | σ² += sig-q · d | 2.0e-14 |

rietx's bank profile has β = β₀ + β₁/d⁴ and σ² = sig0 + sig1·d² + sig2·d⁴.
Neither has a slot for the measured term.
