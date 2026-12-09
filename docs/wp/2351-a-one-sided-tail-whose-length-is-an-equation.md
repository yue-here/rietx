# WP-2351 — a one-sided tail convolved onto the line, its length an equation

Milestone: unscheduled · Status: 🔄 2026-12-09 — claimed by @yue-here (ghostshift runner)
Track: Candidates — named on a use case, not yet on a measurement
Depends on: 2324 soft (the box convolution's seam, PR #2025); 2155 soft (a table in the extent)
Priority: P3 2026-12-08 — the reporter finds cell, displacement and size unaffected, so the symmetric profile is a workaround; the intensity case is unmeasured and the fence decision comes first

## Goal

An instrument can carry an opt-in exponential tail. The line is convolved with a one-sided,
truncated exponential whose signed length is an expression in the angle and refinable
coefficients. Off, every earlier number is reproduced bit for bit. An axial "circles"
kernel follows only if FCJ (the Finger-Cox-Jephcoat axial-divergence model rietx has)
cannot do its job on the measured case.

## Context

**Where it comes from.** The same outside request as WP-2155, received 2026-12-08, from a
lab fitting flat samples on an area-detector diffractometer (Cu Kα). Its data are not for
redistribution, so tests here use synthetic patterns. The harness location is in the
maintainer's memory (`lab-request-2026-12-tables-kernels`).

**The reporter's case.** On three NIST standards (Si 640g, Al₂O₃ 1976c, LaB₆ 660c), TOPAS 8
with TCHZ plus an exponential (footprint) and a circles (axial) kernel reaches an Rwp 2.5 to
2.6 times lower than rietx with TCHZ plus FCJ. FCJ's S/L refines to about 0 on their
geometry. They report that lattice parameters, sample displacement and a known crystallite
size come out equally accurate with and without the kernels. The value they claim is in
weak reflections beside strong ones, the intensities of overlapping reflections, and
residuals that can be read.

**Rule 4 decides the evidence.** An Rwp comparison is never the evidence for a new
correction (`docs/DESIGN-RULES.md` Rule 4). The claim that would count is a bias in what a
user reads: partitioned intensities of overlapping reflections, Biso, scale and so phase
fractions. Nobody has measured it. The first build task measures it on a synthetic
pattern drawn with a tail and fitted without one, in esd. If nothing moves past its esd,
the WP stops there.

**Two fences stand in the way, and lifting them is the maintainer's call.**
- WP-2107's Non-goals list "a convolution by equation" (`hat`, `exp_conv_const`,
  `circles_conv` and others). A scoping session wrote that line on 2026-11-04 (commit
  `73736b001`) with no reason recorded. It is not a maintainer ruling.
- WP-1926's Non-goals put the transparency *shape* (Cheary & Coelho 1992) behind the FPA
  fence (`docs/DESIGN.md` § FPA fence). That note says transparency was to ship as a
  diagnostic first (predicted breadth against the FWHM). The exponential tail is the
  transparency and footprint shape, so this WP lifts part of that fence.
- What has changed since: WP-2324's box term (PR #2025, open) convolves the pseudo-Voigt
  with a centred box whose width follows an angle law. It is the first kernel convolved
  onto the line, and it lands the seam this WP needs.

**Definitions** (degrees 2θ; x is the offset from the reflection's position).

```
exponential:  K(x) ∝ exp(ln(0.001) · x / m)   for x between 0 and m, else 0
              m is signed; m < 0 gives a tail to low angles; at x = m the kernel is 0.001 of its value at 0
circles:      K(x) ∝ √(E / x) − 1             for x between 0 and E, else 0
              E < 0 below 2θ = 90°, E > 0 above, E = 0 at 90° (no kernel)
```

Both have unit area, and their vertex (x = 0) sits at the reflection position, as in
TOPAS. The circles cumulants are E/6, 7E²/180 and (1/28 − 1/30 + 1/108)·E³. The reporter's
test extents are m = ln(0.001)·k·b·F(2θ), with b refinable (mm) and F a table of 2θ, and
E = −0.5·(180/π)·(A/173)²/tan(2θ), with A refinable (mm). F is why this depends softly on
WP-2155. Until 2155 lands, F can be an inlined hat sum.

**The seam, from PR #2025.** `model/profiles/box.py` writes the box as a difference of the
pseudo-Voigt's cumulative function, with closed-form partials and a small-width series so
that b = 0 is the pseudo-Voigt exactly. The width is one number per reflection, read at the
drawn position (`CompiledModel.box_widths`). Frozen windows grow by b/2 at compile. The
compiled Rust kernels decline a live box to numpy. The writers say "not written". This WP
copies that structure. The new part is an extent read from an expression rather than a
fixed two-coefficient law.

**Closed form or quadrature.** Exponential ⊗ Gaussian is the exponentially modified
Gaussian (an erfc term); truncation at m adds a second term. Exponential ⊗ Lorentzian
needs the exponential integral of a complex argument. Circles has no closed form with
either. FCJ is the precedent for a quadrature whose node count is frozen per stage
(`model/profiles/fcj.py`). Choose per kernel, and state the choice in the Theory tab.

**Through zero.** The extent may pass through 0, where the kernel becomes the identity. It
must do so continuously and without NaN. Check whether the columns vanish there, as the
box's do (Ω even in b), before deciding whether freeing from 0 is refused.

**Tiers and validation.** The kernel shapes are physics with a cited form. The 0.001
truncation is TOPAS's convention (named practice) and takes an `_audit` row. No
independent measurement of an instrument's true line shape is held, so the term ships
*not yet validated*. The reporter's cross-calibration test (refined cells against the NIST
certificates) runs on development data.

**Licensing.** TOPAS is closed: its manual and papers only.

**Practice.** TOPAS offers `exp_conv_const` and `circles_conv` with equation-valued extents
(Technical Reference). GSAS-II 5.8.4 draws no tail on a monochromatic line; it models only
the shift transparency causes, and keeps rise and decay exponentials for its pink-beam
types (checked (source), `docs/practice.md` § A one-sided tail on a constant-wavelength
line). FullProf: not checked.

### Measured: the intensity case (2026-12-09)

Scripts and tables in `docs/wp/2351-measure/` (`results.txt`); synthetic data only, `[dev]`
venv, darwin/arm64. A three-phase mixture (corundum, zincite at 2.3 wt %, fluorite) on a
Cu Kα Bragg-Brentano preset, 10-130° 2θ in 0.02° steps, peaks near 20 000 counts. The line
was convolved numerically with the truncated exponential above, then fitted without one.
Five tails: m = −0.1, −0.3 and −0.6° (constant), −0.5·sin 2θ (transparency-like) and
−0.175/sin θ (footprint-like, about the reporter's b·F range). The m = −0.6° tail raises Rwp
from 4.4 % to 11.7 %, the reporter's 2.5-fold ratio, so it is the realistic size. Each
number below is a fit's offset from the drawn truth in that fit's own esd. The esds carry
the Bérar-Lelann inflation, which the tail raises from 1.15 to as much as 2.9.

- **Weight fractions: no bias.** Every phase within 1.1 esd of the untailed fit, in all
  five tails, two plans and two noise seeds; the 2.3 wt % trace phase included.
- **Biso: no bias.** Every site within 1.5 esd in the tailed fits (`mccusker_structural`,
  seeds 11 and 12); the untailed fit itself sits up to 1.7 esd off by noise alone.
- **Scale: biased only when Biso is held.** With Biso free, within 1.5 esd. Under
  `lab_bragg_brentano`, which holds Biso, every phase's scale rises by up to 7 % (up to
  7 esd) for the tails from m = −0.3° up. It rises by about the same factor for each
  phase, so the fractions do not move.
- **Cell: biased only when the shift model lacks the tail's angle shape.** The tail moves
  each line's centroid. Zero alone absorbs a constant tail (cells within 2.5 esd) but not
  an angle-dependent one: 9-14 esd under the sin 2θ and 1/sin θ tails. Freeing the
  displacement as well (`lab_bragg_brentano`) brings every cell within 2.1 esd.
- **Pawley intensities: a weak line just below a strong one moves.** 80 reflections at
  20-130°. Isolated ones stay within 2.3 esd, overlapped pairs (closer than 0.15°) within
  2.1. Of the 7 weak lines within 0.6° below a line five times stronger, 1 or 2 move by
  3.4-3.5 esd under the constant tails, and none under the footprint-like one.

So the Rule 4 stop condition does not fire cleanly. Phase fractions and Biso are safe. An
absolute scale, a cell under a zero-only shift model, and a weak line below a strong one
move past their esds. Each of the first two already has a remedy in rietx (free Biso; free
the displacement or the transparency shift). The third has none short of the tail.

## Non-goals

- A kernel for the smear a sample displacement causes. The reporter finds a Gaussian width
  tied to the displacement with `Refinement.tie` sufficient.
- Changes to FCJ or to TCHZ; the full FPA stack; `user_defined_convolution`.
- Turning the tail on by default, or any automatic action.

## Tasks

- [ ] Decide with the maintainer: lift WP-2107's convolution non-goal and WP-1926's
      transparency-shape fence for the exponential tail. Record as `Decided YYYY-MM-DD`.
- [x] Measure the intensity case (Rule 4): a synthetic pattern with overlapping
      reflections, drawn with a tail and fitted without one. Record the bias in
      partitioned intensities, Biso and phase fraction, each in its esd. Stop here if none
      exceeds its esd.
- [x] Survey practice for one-sided kernels in GSAS-II, FullProf and the others in
      `docs/practice.md`; save it there. (2026-12-09: TOPAS and GSAS-II; FullProf's
      manual not read, left as "not checked" in the table.)
- [ ] Decide the spelling with the maintainer: an instrument peak-equation target for the
      extent (`INSTRUMENT_TARGETS` takes `shift` only today), or a field beside the box's
      `box_a`/`box_b`. Record it.
- [ ] The exponential kernel after PR #2025 merges: value and partials, unit area, the
      cumulants against `m`'s analytic ones, continuity through 0, window growth, every
      emission line, and combined with FCJ.
- [ ] Forward model and Jacobian: an analytic column for each coefficient in the extent, a
      `tests/test_cross_backend.py` config, and the refusals the box carries (Voigt shape,
      TOF bank, writers).
- [ ] Save and hold: `save_instrument_profile` keeps the term, and `Refinement.hold` fixes
      its coefficients.
- [ ] Circles: run the reporter's fit test (C2) with FCJ in the axial role and the
      exponential tail beside it. Build circles only if FCJ misses; record the numbers.
- [ ] Theory-tab equation, `help.py`, `_audit` rows, a `features.py` flag, and
      VALIDATION.md's *not yet validated*.
- [ ] Run the reporter's harness locally (C1-C3), its data left where it is, and record
      the numbers in the handover.
- [ ] Tests: off-state bit-identity, the kernel against numerical convolution, analytic
      Jacobian against finite differences; obs/calc/diff PNGs to `tests/output/`.
- [ ] Skill: a reference row for the term, or "none" and why.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_cross_backend.py -k tail -q
.venv/bin/python -m ruff check src tests examples
```

Every existing golden is unchanged, and the fast suite's counts move by exactly the tests
added. The reporter's harness, run locally, shows C1 and C2 as XPASS, and C3 too once
WP-2155 lands.

## References

- Cheary, R. W. & Coelho, A. A. (1992). *J. Appl. Cryst.* 25, 109-121.
- Finger, L. W., Cox, D. E. & Jephcoat, A. P. (1994). *J. Appl. Cryst.* 27, 892-900.
- TOPAS Technical Reference v8, the convolution keywords.
- WP-2324 and PR #2025 (the box seam); WP-2107 and WP-1926 (the fences); WP-2012 (FCJ's
  ratios).

## Handover log

- **2026-12-08** — Filed from an outside request, at the maintainer's word ("File both").
  No open WP owns it: WP-2324 owns a centred box for constant-wavelength neutron data, and
  WP-2012 owns FCJ's two ratios. Neither adds a one-sided kernel. Checked against the tree
  at `2ad1d9234`: `model/profiles/` has no box or exponential kernel, and PR #2025 is open.
  Next: the maintainer's decision on the fences, then the intensity measurement.
