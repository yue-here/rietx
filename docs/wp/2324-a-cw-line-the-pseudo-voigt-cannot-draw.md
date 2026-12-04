# WP-2324 — A constant-wavelength line the pseudo-Voigt cannot draw: a flat top and an empirical asymmetry, measured first and refined only on a standard

Milestone: unscheduled · Status: 🔄 2026-12-04
Track: The specimen is not an angle, and the neutron follow-through
Depends on: 2056 soft (its diagnostic, in PR #1493, is the low-angle half's first rung)
Priority: P3 2026-12-01 — a workaround covers it: the misfit shows in the residual and the asymmetry is held at 0 by protocol; no number is silently wrong that a held term would fix, and the cost to coordinates is unmeasured

## Goal

On constant-wavelength neutron data, a residual code names the lines whose top is flatter
than any pseudo-Voigt, with each line's box width and its esd. Two opt-in instrument terms
exist beside FCJ, each refinable only in a calibration fit on a standard and held on a
sample fit: a pseudo-Voigt convolved with a centred box of width b(θ), and the
Bérar–Baldinozzi asymmetry. Off, every earlier number is reproduced bit for bit.

## Context

Two issues by mustachefeeling, filed separately, combined here because they share the
seam (an instrument line-shape term in `model/profiles/`), the fixture (the HRPT NAC
standard) and the decision of how an instrument term is kept off a sample fit.

**#1913 (2026-11-30): a flat top.** On two public standards the high-angle lines are flatter
on top than any pseudo-Voigt: HRPT (SINQ) NAC at 1.886 Å, and BT-1 (NIST) Al₂O₃ SRM 1976a at
2.078 Å, with a third at HB-2A (GSAS-II tutorials, Cr₂WO₆). Window fits outside rietx earn
a box (ΔBIC ≥ 10, b > 3 esd) on 8 NAC lines at 126-158° and 6 Al₂O₃ lines at 81-147°, with
b about equal to the pseudo-Voigt FWHM (0.98-1.17). The width follows b = β(tan θ − t₀),
held at b ≥ 0: β 0.360(4)° and onset 80(2)° on NAC, β 0.620(15)° and onset 18(3)° on Al₂O₃.
A pure wavelength band (b ∝ tan θ) is rejected on both. Negative arm (rietx's own model
plus noise) earns no box; a planted box is recovered within 0.02°. A two-line doublet at
b/2 fits about as well, and the data do not choose between box and doublet. On NAC rietx's
χ²/point is 9.3-10.9 at 126°, 149° and 158° against a median of 1.8; freeing both
Lorentzian terms drives x and y to ±0.18 under `HIGH_CORRELATION` and closes no window.
These numbers are the reporter's, measured outside rietx, and are not reproduced here.

The proposal's order: the code first (`PEAK_FLAT_TOP_UNMODELLED`, Rule 1's third kind:
whether the flat top is the instrument's or the sample's needs a standard measured in the
same setting), then the term. The term's lock: β and t₀ refine only in a declared
calibration fit on a standard with its cell held; `save_instrument_profile` stores them with
their setting; on a sample fit a plan that frees either raises before any work, unless an
override names the parameter and a reason, which every report then prints. The closed
form is the difference of the pseudo-Voigt's cumulative function at ±b/2 over b (erf for
the Gaussian part, arctan for the Lorentzian part), with analytic derivatives.

**#1499 (2026-11-09): the Bérar–Baldinozzi asymmetry, WP-2056's remainder.** WP-2056's
point 2, the info code `LOW_ANGLE_ASYMMETRY_UNCALIBRATED`, is in PR #1493 (open). Point 1
is an opt-in term multiplying the profile by
1 + [P₁F_a(z) + P₂F_b(z)]/tan θ + [P₃F_a(z) + P₄F_b(z)]/tan 2θ, with F_a, F_b odd in
z = (2θ − 2θ_k)/FWHM, so area is kept and no long tail is drawn (Bérar & Baldinozzi 1993,
*J. Appl. Cryst.* 26, 128-129; take F_a and F_b from the paper before coding). Motivation:
on Ba₂FeSbSe₅ at 1.5 K one tied FCJ ratio draws a tail the 9.35° magnetic line lacks, so the
protocol holds the asymmetry at 0. #1913 adds that one FCJ ratio cannot follow NAC's
asymmetry at 51-61° either (split pseudo-Voigt wins by ΔBIC +56 to +101 there; freeing S/L
and H/L apart gives `FLAT_DIRECTION`). #1499 also carries two asks from #1493's review: the
per-line shifts as structured fields on the finding rather than message text, and ranking
the three asymmetry treatments on the lowest line's FWHM, η and centroid (Rule 1's second
kind) rather than leaving the comparison to a skill recipe.

**Practice.** `docs/practice.md` § Axial divergence quadrature: MAUD and EasyDiffraction
use an empirical or Bérar–Baldinozzi asymmetry; GSAS-II, RIETAN-FP and FullProf use FCJ.
TOPAS offers `hat`, a box convolution whose width takes an equation (practice.md, the
parametric table, Tech. Ref. Table 2-3). Whether FullProf also offers Bérar–Baldinozzi
through its asymmetry parameters is recall, not checked.

**Checked against the tree at `adc4fcd79`.** `ProfileTCHZ.shape` is `"tchz_pv"` or
`"voigt"`; no box or Bérar–Baldinozzi term exists under `model/profiles/`;
`LOW_ANGLE_ASYMMETRY_UNCALIBRATED` is not on main (it is #1493's); the calibrate → save →
load → sample workflow exists for lab data and has no constant-wavelength neutron plan.

**Tiers.** The code's bars (ΔBIC 10, 3 esd, a signal bar) are new judgement, set by the
reporter on NAC, Al₂O₃ and HB-2A, all now development data; each needs an `_audit` row. The
terms are physics with a cited form and ship *not yet validated*: no independent
measurement of an instrument's true line shape is held.

### Inherited

## Non-goals

- Turning either term on by default, or any automatic action on a high χ².
- The X-ray polarisation form inside Sabine extinction (#1905's out-of-scope note).
- TOF line shapes (the back-to-back profile is #1548's).

## Tasks

- [ ] Reproduce the flat-top window statistic on the NAC and SRM 1976a BT-1 patterns from
      this tree, with the negative and planted arms; record the numbers here.
- [ ] `PEAK_FLAT_TOP_UNMODELLED`: per isolated line ΔBIC and b with esd, the tan θ trend,
      reported whether or not it fires; `_audit` rows for its bars; help and skill rows.
- [ ] Decide with the maintainer, before the terms: the width law (absolute b = β(tan θ − t₀),
      or a fraction of the Gaussian FWHM); box only, or box and doublet ranked in the
      calibration fit; and the sample-fit lock (raise with a named override, or raise with
      none). Record each as `Decided YYYY-MM-DD`. *Proposed 2026-12-04, not decided:* see
      the handover entry of that date.
- [x] The box term: closed form, analytic derivatives, a `test_cross_backend.py` config,
      `help.py` entries, the Theory tab's equation; bit-identical at b = 0. (2026-12-04:
      `model/profiles/box.py`, `ProfileTCHZ.box_a`/`box_b`, config `families_box`,
      theory § Monochromator box; no lock, no code, no plan — see the handover.)
- [ ] A constant-wavelength neutron calibration plan beside `lab_calibrate`.
- [ ] The Bérar–Baldinozzi term (#1499 item 1), the same gates as the box, P = 0 bit-identical.
- [ ] After #1493 merges: structured fields on `LOW_ANGLE_ASYMMETRY_UNCALIBRATED` (#1499 item 2).
- [ ] Tests: off-state bit-identity; closed forms against numerical convolution; analytic
      Jacobian against finite differences; freeing a term on a sample fit raises. (The
      box's first three are in `tests/test_monochromator_box.py`, 2026-12-04; the
      sample-fit refusal waits for the lock decision.)
- [ ] Skill: the code's row in `references/diagnostics.md` and a routing line for the
      calibration route; say at handover if none is needed.

## Acceptance

`.venv/bin/python -m pytest tests/test_cross_backend.py -k box` and the new term tests pass;
the fast suite's counts move by exactly the tests added; every existing golden unchanged.

## References

- Issues #1913, #1499; WP-2056 (PR #1493).
- Bérar, J.-F. & Baldinozzi, G. (1993). *J. Appl. Cryst.* 26, 128-129.
- Albinati, A. & Willis, B. T. M. (2006). *International Tables for Crystallography* Vol. C, ch. 8.6.
- Thompson, P., Cox, D. E. & Hastings, J. B. (1987). *J. Appl. Cryst.* 20, 79-83.

## Handover log

- **2026-12-01** — created, from the 2026-12-01 issue triage (issues #1913, #1499). Checked
  against the tree at `adc4fcd79`: no flat-topped or Bérar–Baldinozzi term exists, and
  `LOW_ANGLE_ASYMMETRY_UNCALIBRATED` is only in PR #1493. No open WP owns the work: WP-2056
  closes with #1493 and names the asymmetry term as left over; WP-2012 owns the two FCJ
  ratios' interchangeability, not a new shape; WP-2074's residual rows were ruled on demand
  only and name no line-shape term. Combined because the two terms share the seam, the NAC
  fixture and the lock decision.
- **2026-12-04** — the box term's machinery, branch `wp2324-monochromator-box`. No code, no
  lock, no calibration plan, no Bérar–Baldinozzi term, no doublet: each stays a task above.
  - **Built.** `model/profiles/box.py`: Ω_b = [C(x + b/2) − C(x − b/2)]/b over the
    pseudo-Voigt's cumulative function, the Lorentzian difference by atan2 and the Gaussian
    one by erf/erfc without cancellation, and the four partials (x, Γ, η, b) in closed
    form. Below `BOX_SERIES_RATIO` = 0.05 Γ the box mean is a five-point Gauss–Legendre sum
    written as pV plus node differences, so b = 0 gives pV exactly. erf and erfc joined the
    backend vocabulary (numpy, jax, torch). `ProfileTCHZ.box_a`/`box_b` are opt-in
    `Parameter | None`; the per-reflection width b = |box_a + box_b·tan θ| is read at the
    drawn position (`CompiledModel.box_widths`) and the peak chain differences it against a
    ∂Ω/∂b plane, so the box columns and the box's coupling into zero, cell, λ and the
    specimen offsets are analytic. Off (undeclared, or declared at 0 and held) the compile
    takes the earlier path: residual and Jacobian `array_equal` to it.
  - **Refusals.** `shape="voigt"` beside a live box; freeing the box from box_a = box_b = 0
    (a centred box is even in b, so every box column is exactly zero there: the
    `_collect_microstrain` precedent); a bare number for either coefficient; a declared box
    on a flight-time bank; FullProf and TOPAS writers on a live box. The .prm and .instprm
    writers say "not written" rather than refusing.
  - **Windows.** Half-width + b/2 at the compile values; a stage freeing a coefficient
    adds it as one more movement family (`_MOVE_SHAPES` "box_a" shape 1, "box_b" shape
    tan θ) under the existing `WINDOW_MOVE_FWHM` = 3 rule and its 0.3° cap. No new constant.
  - **Planted recovery** (synthetic LaB₆, CW neutron 1.5 Å, 10-160°, truth 0.8/−0.47, start
    0.1/0.0, one stage): 0.7985(26)/−0.4690(30), window loss 0.0021. Negative arm: both
    within 3 esd of 0, widest box under 0.05°. The esd near zero is not meaningful
    (∂Ω/∂b → 0): a "b > 3 esd" bar for the code would need a profile-likelihood reading.
  - **Proposed, for the maintainer** (not decided): the law is |box_a + box_b·tan θ|, which
    holds the sharp-monochromator, mosaic, wavelength-band and constant-box cases as special
    values (the derivation is in the Theory tab); box only, the doublet left as a ranked
    alternative for the calibration fit; the sample-fit lock deferred, since a competent
    refiner with no same-setting standard refines instrument terms on the sample (Rule 1).
  - **Not yet validated**: no independent measurement of an instrument's line shape is held.
