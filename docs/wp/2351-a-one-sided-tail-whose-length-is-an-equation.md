# WP-2351 — a one-sided tail convolved onto the line, its length an equation

Milestone: unscheduled · Status: 🔄 2026-12-15 — exact Jacobian, save/hold, Theory page and the generality task done (PR #2286); the reporter's harness C1-C3 (maintainer-local), a `rietx compare` variant and Pawley's ridge on tail-reached lines remain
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
WP-2155. Its table call merged in PR #2147 (2026-12-11): an extent written as a peak
equation can read `F(two_theta)` from `Instrument.tables`, with exact coefficient
derivatives on every backend; the table names still wait on the maintainer, and until
they are settled F can be an inlined hat sum. *(Folded from `### Inherited` 2026-12-15.)*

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

Scripts and tables in `docs/wp/2351-measure/` (`results.txt`, every row reproduced by the
committed scripts); synthetic data only, `[dev]` venv, darwin/arm64. A three-phase mixture
(corundum, zincite at 2.3 wt %, fluorite) on a Cu Kα Bragg-Brentano preset, 10-130° 2θ in
0.02° steps, peaks near 20 000 counts. The line was convolved numerically with the truncated
exponential above, each point spreading its intensity over its own tail so the area is kept,
then fitted without one. Every fit starts from the drawn values, so a bias here is the offset
of the minimum nearest the truth. Five tails: m = −0.1, −0.3 and −0.6° (constant),
−0.5·sin 2θ (transparency-like) and −0.175/sin θ (footprint-like, about the reporter's b·F
range). The m = −0.6° tail raises Rwp from 4.4 % to 11.7 %, the reporter's 2.5-fold ratio,
so it is the realistic size. Three runs, each with all five tails: `mccusker_structural` at
noise seeds 11 and 12, and `lab_bragg_brentano` at seed 11. Each number below is a fit's
offset from the drawn truth in that fit's own esd, unless it is a percentage. The esds carry
the Bérar-Lelann inflation, which the tail raises from 1.15 to as much as 2.8.

- **Weight fractions: no bias.** Every phase within 1.1 esd of the untailed fit, in all
  three runs; the 2.3 wt % trace phase included.
- **Biso: no bias.** Every site within 1.4 esd in the tailed fits (`mccusker_structural`);
  the untailed fit itself sits up to 1.7 esd off by noise alone.
- **Scale: biased only when Biso is held.** With Biso free, within 1.5 esd (up to −4.4 %
  under the largest tail). Under `lab_bragg_brentano`, which holds Biso, the scales rise
  3-7 % for the m = −0.3° and larger tails and 1-2 % for the footprint-like one, up to
  7 esd. All three phases rise within 1.6 % of each other, so the fractions do not move.
- **Cell: biased only when the shift model lacks the tail's angle shape.** The tail moves
  each line's centroid. Zero alone absorbs a constant tail (cells within 2.5 esd) but not
  an angle-dependent one. Under the sin 2θ and 1/sin θ tails, corundum's and fluorite's
  cells sit 6.4-14.5 esd off, and zincite's up to 2.8 esd. Freeing the displacement as
  well (`lab_bragg_brentano`) brings every cell within 2.1 esd.
- **Pawley intensities: a weak line just below a strong one moves.** 80 reflections at
  20-130°, seed 11. Isolated ones stay within 2.4 esd, overlapped pairs (closer than 0.15°)
  within 2.1. Of the 7 weak lines within 0.6° below a line five times stronger, 1 or 2 move
  by 3.4-3.5 esd under the constant tails, and none under the footprint-like one.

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

- [x] Decide with the maintainer: lift WP-2107's convolution non-goal and WP-1926's
      transparency-shape fence for the exponential tail. Record as `Decided YYYY-MM-DD`.
      *Decided 2026-12-11 (maintainer): lift it for the exponential tail only, option (a).*
- [x] Measure the intensity case (Rule 4): a synthetic pattern with overlapping
      reflections, drawn with a tail and fitted without one. Record the bias in
      partitioned intensities, Biso and phase fraction, each in its esd. Stop here if none
      exceeds its esd.
- [x] Survey practice for one-sided kernels in GSAS-II, FullProf and the others in
      `docs/practice.md`; save it there. (2026-12-09: TOPAS and GSAS-II; FullProf's
      manual not read, left as "not checked" in the table.)
- [x] Decide the spelling with the maintainer: an instrument peak-equation target for the
      extent (`INSTRUMENT_TARGETS` takes `shift` only today), or a field beside the box's
      `box_a`/`box_b`. Record it.
      *Decided 2026-12-15 (maintainer): the equation form, "Go with the equation form" —
      the extent is an instrument peak-equation target, not a field beside `box_a`/`box_b`.*
- [x] The exponential kernel after PR #2025 merges: value and partials, unit area, the
      cumulants against `m`'s analytic ones, continuity through 0, window growth, every
      emission line, and combined with FCJ. *(2026-12-15: `model/profiles/tail.py`; the
      instrument target `tail_extent` through the forward model.)*
- [x] Forward model and Jacobian: an analytic column for each coefficient in the extent, a
      `tests/test_cross_backend.py` config, and the refusals the box carries (Voigt shape,
      TOF bank, writers).
      *(2026-12-15: the exact column is `least_squares._tail_equation_column`, declining
      beside a magnetic family; the `families_tail` config cut at 40° with every analytic
      family free and one reflection on each branch. Its jax row OOMed until the scaled E₁'s
      330 unrolled steps became a `fori_loop` backend op (jit 8 s/1.1 GB → 0.2 s/0.33 GB);
      jax costs 30 s/1.6 GB at 40°, 60 s/2.7 GB at 60°, as each call site compiles its own.)*
- [x] Save and hold: `save_instrument_profile` keeps the term, and `Refinement.hold` fixes
      its coefficients. *(2026-12-15: both already held — the profile dumps every peak
      equation and the loader freezes each coefficient; pinned by two tests.)*
- [ ] Circles: run the reporter's fit test (C2) with FCJ in the axial role and the
      exponential tail beside it. Build circles only if FCJ misses; record the numbers.
- [x] Theory-tab equation, `help.py`, `_audit` rows, a `features.py` flag, and
      VALIDATION.md's *not yet validated*. *(2026-12-15: `theory/profiles.md` § One-sided
      tail, five labelled equations; `features.exponential_tail`; help and audit rows were
      already in from the kernel's session.)*
- [ ] Run the reporter's harness locally (C1-C3), its data left where it is, and record
      the numbers in the handover.
- [x] Tests: off-state bit-identity, the kernel against numerical convolution, analytic
      Jacobian against finite differences; obs/calc/diff PNGs to `tests/output/`.
      *(2026-12-15: off state `test_no_tail_equation_runs_no_tail_code`; kernel
      `test_the_kernel_is_the_convolution`; columns the `…match_fd…` rows and
      `test_a_tail_coefficient_takes_the_exact_column`; PNGs from
      `test_a_planted_tail_is_recovered`, both coefficients within 3 esd.)*
- [x] Skill: a reference row for the term, or "none" and why. *(2026-12-15: none. What the
      term is, its sign, its refusals and that no preset frees it are in
      `help.py`'s `instrument.peak_equations.*.*` entry, the cheapest place that holds
      them (WP-1338); it adds no diagnostic code, and no trap or practice with a source
      outside rietx's own runs. The box has no row either.)*
- [x] Generality review 2026-12-15, three choices with no evidence yet (judge's verdicts in
      the 2026-12-15 entry): (i) Pawley overlap grouping takes Γ + |m| as the box takes
      Γ + b, but a tailed line's FWHM grows by about 0.1·|m|, so at m = −0.6° pairs 0.35°
      apart are grouped — measure against the convolved line's FWHM and pick the width the
      grouping should read; (ii) the observation census widens Altomare's interval by the
      full |m| (rietx's own extension, tier 3 by provenance, not tier 1) — the same
      measurement decides it; (iii) the width census declines silently under a tail —
      record that it declined (a field or a note).
      *Measured 2026-12-15 (`docs/wp/2351-measure/grouping_width.py`, output in its
      docstring): the separation at which two tailed lines' columns overlap as much as two
      pseudo-Voigts' do at the rule's 0.5·FWHM is half the tailed line's own FWHM, to 5 %
      (11 % at η = 1, |m| = 10Γ); Γ + |m| overstates it 1.5-5 times. And ±2 times the
      tailed FWHM holds about the area Altomare's interval holds of an untailed line,
      where the full-|m| widening holds more (0.96 against 0.84 at η = 1). So (i) and (ii)
      read the convolved line's FWHM; what remains is building it.*
      *(iii) settled 2026-12-15 (blind-checked; the checker's pick, adopted for a fact the
      author missed: the skill listed one decline of six): the `PEAK_WIDTH_LAW_MISMATCH` help
      entry names every case where the check does not run on a refinement, the skill's
      partial list is cut, and the docstring is brought up to the code. No code, no field:
      the declines are fixed by the declared model and tell no fit from another (ruling
      2026-10-23).*
      *(i) and (ii) done 2026-12-15: `profiles.tail.tailed_fwhm` (numerical, 1e-9 asserted,
      1.6e-13 measured) is the width the compile's grouping, `pawley_layout_at` (a third
      site restating Γ + |m|) and `_reflection_peaks`' ±2·FWHM interval read. The Theory
      section moved to its own page, `theory/tail.md`: it had put `profiles.md`'s built
      twin over the 50 000-character page cap.*
- [ ] `rietx compare`: a `+ one-sided tail` variant in `viz/compare.py`'s `VARIANTS` and its
      field-by-field row in `tests/test_compare_ui.py` (root CLAUDE.md: a row whenever a new
      correction lands). *(Filed 2026-12-15 by the handover's code review.)*
- [ ] Pawley: a reflection generated only because its tail reaches into the range is marked
      `off_data` (`forward.py`, `on_data` tests the line position alone) and takes the
      off-data ridge though its tail lies on the data. Decide whether `on_data` reads the
      line's support, pos to pos + m, as the generation window does, and how that sits with
      `REFLECTION_MARGIN_DEG` lines. *(Filed 2026-12-15 by the handover's code review.)*
- [ ] Lift the width census's tail decline: compare the census against
      `CompiledModel.peak_fwhm(..., tail=)`, the tailed line's FWHM, once `indexing.peaks.width_census`
      is confirmed to read an asymmetric line's half-height width. *(Filed 2026-12-15 by the
      handover's generality review, item 5; the help entry lists the decline until then.)*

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

- **2026-12-15** — The tail is now drawn. An instrument can declare a `tail_extent` peak
  equation, and every line is convolved with a one-sided exponential truncated at 0.001,
  whose signed length is that equation read at the line's own angle. That is the spelling
  the maintainer ruled on 2026-12-15 ("Go with the equation form"). The kernel agrees with a
  40-digit numerical convolution to 1e-14 in value and 4e-11 in its extent derivative, and
  it passes through zero continuously. At zero its column is a shift's (−0.144 × the
  position column), so a tail first moves a line and only then changes its shape. The cost
  is speed: a residual with a tail is 0.6-0.9 s on the lab test pattern against 3 ms
  without, because its Lorentzian half needs a complex exponential integral at every point.
  A fit with a tail is workable but slow until a compiled kernel exists. Nothing is measured
  against data yet: no fit with the term has been run, and the reporter's harness was not run.

  *Done.* The spelling task (ruled) and the kernel task, ticked.
  (1) `model/profiles/tail.py`: closed form from the one-sided halves of `profiles/tof.py`'s
  back-to-back pair (erfcx, scaled E₁, on the backend op set, so every backend draws it); a
  six-point Gauss rule of the kernel's own weight below 0.15 FWHM, exact at m = 0, signed,
  needing no mirror; one spelling for forward and basis. (2) A lane put the target through
  the forward model: schema (`INSTRUMENT_TARGETS`, `INSTRUMENT_ONLY_TARGETS`), the compile's
  dispatch on each instrument equation's target (it kept only the last one before),
  `tail_extents` per emission line at the drawn 2θ, FCJ ∘ tail as FCJ ∘ box, windows +|m|,
  Pawley grouping Γ + |m|, the censuses, Le Bail, the peak chain's fifth slot (scalar and
  batched), and refusals (box beside a tail, Voigt shape, a phase-level tail, a flight-time
  bank). (3) `scaled_exp1` on numpy now takes each element's branch only and leaves the
  continued fraction at its own convergence step, `array_equal` to the mask form, so the
  TOF profile is unchanged and the tail is 3-5× cheaper. (4) Review fixes: the magnetic
  report's line profile now passes `box=`/`tail=` (both crashed it), and `generation_window`
  widens by the extent, so a line beyond the range whose tail reaches in is generated.
  (5) `instrument_equation_partials` now declines its exact (∂pos-only) column under a live
  box as well as a tail: with `box_b ≠ 0` the box width moves with the drawn angle, so that
  column was short with no error raised (a WP-2324 gap, noted in its `### Inherited`).
  (6) `/wp-start` step 4b gained one line: in a cloud session that step is the user's
  explicit request for the draft PR (ruled 2026-12-15 by the maintainer). Draft PR #2278.

  *Measured.* `[dev]` venv, linux, 4 cores. Kernel vs 40-digit convolution, and the branch
  crossing behind `TAIL_SERIES_RATIO`: `docs/wp/2351-measure/kernel_switch.py`, output in
  its docstring (∂Ω/∂m: closed form 8.7e-12 at 0.1Γ and 4.3e-11 at 0.15Γ; rule 2.2e-14,
  2.8e-12 and 6.5e-11 at 0.1, 0.15, 0.2Γ). Speed: `pv_tail_derivs` on 40k points 0.27 s →
  0.05-0.09 s after (3); lab-pattern residual and Jacobian 0.60/0.63 s (m = −0.3°) and
  0.87/1.09 s (m = −0.6°) against 0.003/0.016 s without a tail, compiled tier on.
  Fast suite: 18514 passed, 577 skipped, 31 xfailed, 0 failed, 56 min, no other suite
  running. The branch adds 105 fast tests (102 in `tests/test_exponential_tail.py`, 3 in
  `tests/test_peak_equations.py`); main's count is CI's, so the exact delta is checked there,
  not here. Added cost (local junit): 15.8 s over 32 added test functions, the largest
  `test_unit_area` 3.0 s over 12 cases; none joins the slow tail. *Not run:* the full suite
  (over two hours on this 4-core machine; the off state runs no tail code, pinned by
  `test_no_tail_equation_runs_no_tail_code`, and the E₁ change is bit-identical; the box +
  instrument-shift decline is the one path that can move a fit, and no golden carries it).
  Lanes: `session_usage.py lanes` — one lane, forward-model, estimated 45, ran 104 requests
  (2.31×), saved +$3.41 (+19 % of the session); trial row appended to
  `docs/milestones/process.md` § Lanes within a WP; selective-policy baseline: 1 session in
  0-300K, change +0 %.

  *Review.* `/code-review high --fix`: four findings, two fixed with a test each that fails
  before the fix (the magnetic report, the generation window), one docstring fixed, one
  declined as this WP's open item (the Theory-tab equation).

  *Generality* (judge's verdicts, condensed; the full report is in the session). All eight
  `_audit` rows **hold**: `TAIL_TRUNCATION` tier 2 is strong (TOPAS's TOF stack in
  `tests/data/tof/topas_stack/` shows the 1e-3 truncation, and the sign convention matches);
  `TAIL_SERIES_RATIO` held with a provenance gap, the 40-digit measurement not in the tree —
  answered by committing `kernel_switch.py`. Second-trigger items: window growth by |m|,
  uniform slack under a free tail, live-when-declared, the four refusals (weak dissent on the
  phase level: a phase-specific one-sided broadening; refusal kept, liftable without moving a
  number) and the generation window **hold**. The census widening by the full |m| and the
  silent width-census decline are **weak**; the judge also flagged, unasked, that Pawley
  grouping by Γ + |m| overstates a tailed line's FWHM (≈0.1·|m| is its growth). Author's
  answer: all three filed as one task above, to be measured, not argued.

  *Gotchas.* A tail equation evaluating to 0 still runs the tail code (and the basis
  spelling of pV, 1-2 ulp from the forward one); "off" means no `tail_extent` declared.
  `tests/test_exponential_tail.py`'s model checks cut the pattern at 50° (`FD_HI`) for speed.
  `report/magnetic.py` had never been driven with a live box; it is now, with a tail.

  Next, in order: (1) the exact Jacobian column for a tail coefficient (∂m/∂c from the
  expression's gradient times `d_tail`) and its `tests/test_cross_backend.py` config — the
  scalar chain's FD-of-extent column already matches FD, so this is speed and the jax/torch
  rows; (2) the Theory-tab equation (`docs/docs/theory/profiles.md`, beside the box), owed
  before the PR merges; (3) the generality task's measurement (Pawley grouping and census
  width against a tailed line's FWHM); (4) save/hold and the writers' refusal; (5) the
  reporter's harness C1-C3, then circles only if C2 fails with FCJ. A compiled kernel for the
  tail is the speed fix, and it is a wheel release of its own (root CLAUDE.md, compiled tier).

- **2026-12-13** — recorded by a bookkeeping PR (#2217). PR #2025, the box seam the build
  waited on, merged on 2026-12-13 (`a38968482`); `model/profiles/box.py` is on `main`, and
  WP-2324's `### Inherited` note above says what a new per-peak scalar needs beside it. Also
  merged since the last entry: WP-2155's table call (PR #2147, 2026-12-11), so its
  `### Inherited` note's "not yet merged" is stale; its names still wait on the maintainer.
  Checked at `a38968482`: `INSTRUMENT_TARGETS` is still `{"shift"}`, and the box is spelled
  as the fields `box_a` and `box_b`. Next: the spelling question in Tasks, for the
  maintainer, since it names a term on the instrument's public surface and fixes its
  stored form. Then the exponential kernel.

- **2026-12-11** — **Ruled (a) by the maintainer: "(a) Lift for the tail".** The FPA
  fence opens for the opt-in exponential tail alone; the rest of the FPA stack and the
  circles kernel stay fenced (`docs/DESIGN.md` § FPA fence, a dated line added). The
  build waits on PR #2025, then the spelling question in Tasks.

  *Measured before the ruling* (synthetic, `[dev]`, darwin/arm64; the committed
  `pawley.py` with the 0.5°·sin 2θ tail in place of the m = −0.3° one, at seeds 11 and
  12; seed 11's m = −0.6° row reproduced the committed table exactly). Pawley
  intensities, shift in the tailed fit's esd:

  | Tail | Weak below strong | Overlapped |
  |---|---|---|
  | −0.5·sin 2θ, seed 11 | max 5.9, 2 of 7 past 3 | max 3.6, 1 of 7 |
  | −0.5·sin 2θ, seed 12 | max 5.7, 2 of 9 past 3 | max 3.4, 1 of 6 |
  | −0.6 constant, seed 12 | max 3.1, 1 of 9 | max 1.8 |
  | −0.175/sin θ, seed 12 | max 1.0 | max 0.8 |

  So the bias with no remedy in rietx appears on a physical shape, transparency, and
  repeats across two seeds. The footprint shape the reporter's instrument has biases
  nothing measured. An exponential transparency profile decays over sin 2θ/(2µR)
  radians, so a 0.5° extent at 0.001 is µ near 1.7 mm⁻¹ at R = 240 mm, an organic
  specimen's range (a session estimate, not a citation).

- **2026-12-09** — Measured the intensity case and stopped before building, because the
  fence is the maintainer's to lift. PR #2149. A one-sided tail that rietx does not draw
  leaves phase fractions and Biso inside their esds, so the reporter's "accuracy is not
  affected" holds for those. It does move three things past their esds: a weak line just
  below a strong one in a Pawley fit (3.4-3.5 esd), an absolute scale when Biso is held
  (up to 7 %), and the cells when only the zero shift is free and the tail length varies
  with angle (up to 14.5 esd). rietx already has a remedy for the last two. Nothing short
  of the tail fixes the first. Numbers in Context § Measured; nothing was built.

  *Done.* The intensity measurement (`docs/wp/2351-measure/`, synthetic only) and the
  practice survey (`docs/practice.md` § A one-sided tail on a constant-wavelength line).
  *Review.* `/code-review high --fix` found six things. Three WP-text fixes were applied
  (coverage named, the cell range corrected, C2 and circles glossed). It also found that
  the first drawing script lost or gained area where the tail length varied with angle
  (up to 2.3 % at 12° under the 1/sin θ tail). I fixed it (each point now spreads over its
  own tail) and reran every fit from the committed scripts; no conclusion moved. Its
  missing scale percentages are now in `results.txt`, and the fits' start at the truth is
  stated in Context.
  *Measured.* `[dev]` venv, darwin/arm64. Three Rietveld runs of six fits each and four
  Pawley fits; each fit 10-60 s. The reporter's harness, run locally with its adapter
  untouched: the C0 baseline passes, and every C1-C3 test is xfail, as nothing is built.
  `tests.reader_output`: exit 0, unchanged against main. *Not run.* The fast suite: this
  branch changes no code and no test (docs and a measurement directory). *Gotchas.*
  PR #2025 (the box seam) is still open, so the build would wait on it anyway. PR #2147
  (WP-2155, tables) is open too; nothing here uses either.

  **For the maintainer: lift the fence for the exponential tail, or park this WP?**

  1. *The decision.* Whether rietx may draw one fundamental-parameters shape, the
     exponential tail, ahead of the rest of that approach. Trigger: it amends a locked
     decision (`docs/DESIGN.md` § FPA fence, which WP-1926 cites), so it changes the
     project's direction.
  2. *Why it matters.* A flat specimen gives each line a one-sided low-angle tail. X-rays
     penetrate the sample, and the beam's footprint spreads over it. rietx draws a
     symmetric line (plus FCJ, the Finger-Cox-Jephcoat axial asymmetry) and only moves its
     position for transparency and displacement. TOPAS convolves the line with a truncated
     exponential whose length is an equation. The outside lab fits three NIST standards
     that way and gets an Rwp 2.5 times lower. Rwp is not evidence here (Rule 4), so I drew
     the tail onto synthetic patterns and fitted without it. A tail the size of theirs
     leaves phase fractions and Biso inside 1.5 esd. A weak line within 0.6° below a line
     five times stronger gains up to 3.5 esd in a Pawley fit, 1-2 of 7 such lines. Those
     extracted intensities are what structure solution reads. The other two biases have
     remedies a user already holds. Importance: moderate.
  3. *Aim.* I read this as serving TOPAS users who bring a calibrated instrument model
     (your 2026-11-03 direction for parametric work: machinery first for expert
     builders), and the accuracy of weak extracted intensities. It does not serve phase
     fractions or cells, which are fine without it.
  4. *Options.* (a) Lift the fence for the exponential tail only, and build this WP as
     filed after #2025 merges. Opt-in; off reproduces every number bit for bit; reversible.
     Several sessions: kernel, Jacobian, Theory-tab equation, harness. The lab's C2 test (their
     harness's fit test, which refits their standards with the tail) becomes reachable.
     A circles kernel (TOPAS's axial convolution) waits on FCJ failing C2. (b) Park: keep the fence, keep
     this measurement, close or leave unscheduled. Users keep the symmetric profile, which
     the reporter accepts for cells and sizes, and the weak-line bias stays unmodelled and
     unflagged. (c) Ship the diagnostic the fence note planned first: the transparency
     breadth predicted from µ against the FWHM. It warns but fixes nothing, and it needs
     µ, which a footprint tail does not have. Dropped: the full FPA stack (a milestone of
     its own, the WP's non-goal).
  5. *Practice.* TOPAS draws the tail (`exp_conv_const`, Technical Reference, as filed;
     not re-read). GSAS-II 5.8.4 does not on a monochromatic line; it models the
     transparency shift only and keeps exponentials for pink beam (checked, source).
     FullProf: not checked. So (a) follows TOPAS, and (b) follows GSAS-II.
  6. *Recommendation.* Lean (a). The crux is whether a 3.5-esd bias on a few weak lines,
     plus porting a TOPAS-calibrated instrument, is worth one convolution kernel against a
     locked fence. That is a value judgement. (b) loses on it because the weak-line bias
     is the only one with no remedy in rietx, and the seam (#2025) makes the kernel cheap.
     It flips to (b) if #2025 does not merge, or if you want the FPA fence opened only as
     a whole.

  The spelling question (Tasks: a peak-equation target or fields beside the box) follows
  the fence and is not asked yet.

  Next: the maintainer's ruling on the fence, recorded as `Decided YYYY-MM-DD` on the
  first task. On (a), wait for #2025, then the spelling question, then the kernel. On (b),
  close this WP as 🛑 with the measurement as its record.

- **2026-12-08** — Filed from an outside request, at the maintainer's word ("File both").
  No open WP owns it: WP-2324 owns a centred box for constant-wavelength neutron data, and
  WP-2012 owns FCJ's two ratios. Neither adds a one-sided kernel. Checked against the tree
  at `2ad1d9234`: `model/profiles/` has no box or exponential kernel, and PR #2025 is open.
  Next: the maintainer's decision on the fences, then the intensity measurement.
