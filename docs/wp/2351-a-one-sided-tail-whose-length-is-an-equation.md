# WP-2351 — a one-sided tail convolved onto the line, its length an equation

Milestone: unscheduled · Status: ✅ 2026-12-16 — the reporter's kernel tests pass on 1.14.0 with Pawley; FCJ at equal apertures is the circles kernel, so none is built (PR #2311)
Track: Candidates — named on a use case, not yet on a measurement
Depends on: 2324 soft (the box convolution's seam, PR #2025); 2155 soft (a table in the extent)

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
- [x] Circles: run the reporter's fit test (C2) with FCJ in the axial role and the
      exponential tail beside it. Build circles only if FCJ misses; record the numbers.
      *(2026-12-16: FCJ does not miss, so none is built. At S/L = H/L = A/(2R) the FCJ
      density is √(E/x) − 1; `test_fcj_at_equal_apertures_is_the_circles_kernel`.)*
- [x] Theory-tab equation, `help.py`, `_audit` rows, a `features.py` flag, and
      VALIDATION.md's *not yet validated*. *(2026-12-15: `theory/profiles.md` § One-sided
      tail, five labelled equations; `features.exponential_tail`; help and audit rows were
      already in from the kernel's session.)*
- [x] Run the reporter's harness locally (C1-C3), its data left where it is, and record
      the numbers in the handover. *(2026-12-16: all 16 pass with Pawley and two edits to
      the harness's fit code; counts only, since its data are private.)*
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
- [x] `rietx compare`: a `+ one-sided tail` variant in `viz/compare.py`'s `VARIANTS` and its
      field-by-field row in `tests/test_compare_ui.py` (root CLAUDE.md: a row whenever a new
      correction lands). *(Filed 2026-12-15 by the handover's code review.)*
      *(2026-12-16: `tail`, a constant `tail_extent = m0` seeded at minus the instrument's
      Gaussian FWHM at mid-range and freed in an appended stage; never seeded at 0, where
      the tail's column is the zero shift's. `_REPORT_PATHS` gains
      `instrument.peak_equations.` so the record shows m0. Measured: corundum m0 =
      −0.456(11)°, Rwp 0.1436 → 0.1159, at 322-339 s against 2 s; NAC −0.0057(7)°, 12-19 s
      against 4 s. Row: `test_tail_variant_declares_a_constant_extent_off_zero_and_frees_it_late`.)*
- [x] Pawley: a reflection generated only because its tail reaches into the range is marked
      `off_data` (`forward.py`, `on_data` tests the line position alone) and takes the
      off-data ridge though its tail lies on the data. Decide whether `on_data` reads the
      line's support, pos to pos + m, as the generation window does, and how that sits with
      `REFLECTION_MARGIN_DEG` lines. *(Filed 2026-12-15 by the handover's code review.)*
      *Decided 2026-12-16, measured (`docs/wp/2351-measure/ridge_reach.py`, output in its
      docstring): `on_data` stays the drawn-position test, so a tail-reached line is a
      margin line. A tailed corundum line cut 0.05-0.5° off the data comes back within
      0.73 esd of its whole-range intensity, with 56 % of its tail on the data at the
      nearest cut; the ridge does no harm there. A fluorite line, its phase's strongest
      in range, is biased 24-500 esd low once cut, **with or without a tail**: the
      ridge's width is the phase's largest on-data intensity, which falls when that line
      leaves. That pre-existing bias is outside this WP and went to WP-2228's
      `### Inherited`, the range-end reflection's owner.
      Reading the support would repair the *tailed* case: the same tailed fluorite line
      with the ridge off stays within 1.22 esd at every cut (that arm lifts the ridge for
      every off-data line, so it approximates support-reading; support-reading itself
      was not run). It would not repair the untailed case, which has no support to read.
      Kept the convention because one fix to the ridge's width (WP-2228) covers both;
      the generality judge called this weak (2026-12-16 entry), and the
      `PAWLEY_OFF_DATA_RIDGED` row, the `PAWLEY_OFF_DATA_LAMBDA` row and the help entry
      now say a tail-reached line is ridged by choice. No rule added.*
- [x] Lift the width census's tail decline: compare the census against
      `CompiledModel.peak_fwhm(..., tail=)`, the tailed line's FWHM, once `indexing.peaks.width_census`
      is confirmed to read an asymmetric line's half-height width. *(Filed 2026-12-15 by the
      handover's generality review, item 5; the help entry lists the decline until then.)*
      *(2026-12-16: confirmed — `scipy.signal.peak_widths` finds each half-height crossing
      on its own side, and on the lab state the census over the tailed FWHM held at
      1.13-1.17 for m = 0 to −0.6° (0 is the Kα2 and FCJ excess every untailed fit shows),
      where over the untailed law it drifted to 2.18, and 3.6 at −1.2°. Lifted:
      `_width_census_diagnostics` reads `peak_fwhm(..., tail=)` at the census lines through
      `CompiledModel._tail_extent_at`, which the generation window now reads too; pinned by
      `test_the_width_census_reads_the_tailed_lines_width`.)*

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

### 2026-12-16 (2nd session) — the reporter's tests pass, and no circles kernel is needed

The lab that asked for the tail can now fit its three standards in rietx about as well as
it does in TOPAS. All of its tests for this request pass on the released 1.14.0, once the
fits use Pawley. The second kernel it asked for, "circles", turned out to be a shape rietx
already draws: the axial-divergence model with its two apertures set equal. So nothing more
is built, and the TOPAS guide now says how to write it. With Le Bail, the method the lab's
own script uses, one standard still stalls in the false minimum WP-2352 recorded.

*Done.* The equivalence. FCJ's overlap weight at s = h = a is the triangle 2a − ξ, and the
offset goes as ξ², so the density is √(E/x) − 1 with E = −½·(180/π)·(2a)²/tan 2θ. A test
compares it with a direct quadrature of the kernel on synthetic peaks. The switching guide
gains `circles_conv` and `exp_conv_const` rows, and `docs/practice.md`'s rietx row, which
still said "none", is brought up to date.

*Measured* (v1.14.0's source, `[dev]` venv, Python 3.12.10, darwin/arm64).
- The equivalence at a = 0.036: 5.5e-4 of the peak height at 25° 2θ, 6e-5 at 40, 65, 115
  and 140°. A symmetric line misses by 0.15-0.60.
- The reporter's harness: C1 7 of 7, with the four axial rows drawn by FCJ; C2 3 of 3; C3
  6 of 6, in 157 s for the nine fit tests. Two edits to its frozen `fits.py` were needed.
  It holds both FCJ apertures, so they were freed as one tied parameter, and
  `mode="lebail"` became `"pawley"`.
- The harness unedited (Le Bail, apertures held at the starting value): C1 passes, C2 2 of
  3. C3 was stopped after three of its six cases, of which one failed on the sample height.
  Letting the apertures refine fixes that one. The C2 failure persists from a third Le Bail
  start, which lands further off, and Pawley passes it from both of the harness's starts,
  so it is the partition and not the tail.
- Cost: one tailed fit took about 25 s with Pawley and 170 s with Le Bail.

No fitted value is quoted, because the lab's data are private. The adapter, the two-edit
diff and the logs are on the maintainer's machine.

*Not validated.* The three standards are development data for this term, and the tests
compare with TOPAS and with certified cells the fit can reach without a tail. The term
stays *not yet validated*.

*Review.* `/code-review high --fix` found two wording faults, both fixed: this entry called
the Le Bail starts identical, and a sentence in `docs/practice.md` still said only TOPAS
draws the tail. The generality judge was not dispatched: no heuristic was added.

*Gotcha.* `tests/test_manual.py` allows its manual build 300 s. Under `-n auto` on a loaded
machine (load average 36) it ran out, and 22 tests errored. The same build passed alone in
231 s, and a direct `sphinx -E -W` build was clean.

*Settled by Claude.* No circles kernel, under the task's own rule ("only if FCJ misses").
The alternative was an alias for TOPAS's keyword, which Rule 5 refuses.

*Skill.* None: what the keyword maps to is a lookup in the switching guide.

Next: nothing here. The tail's speed, a compiled kernel, went to WP-2324's
`### Inherited`, beside the box's.

### 2026-12-16 — the tail is offered in `rietx compare`, and the width check now runs under one

The tail can now be tried on any of the comparison standards with one click. On the
lab corundum pattern it lands at −0.46° and takes Rwp from 0.144 to 0.116. On the
synchrotron NAC pattern it is a few thousandths of a degree. It is slow: minutes where
the plain fit takes seconds. The check that compares measured peak widths with the
model's widths used to switch itself off under a tail. It now compares the tailed
line's own width, which is what it measures. One open question was settled by
measurement and needed no code. A Pawley line whose tail alone reaches the data keeps
the treatment of a line just past the range end, which costs nothing when its phase's
strongest line stays on the data. When the cut line is that strongest line, Pawley
mis-fits it badly, tail or no tail; switching off the treatment would rescue the tailed
case only. That older bias went to WP-2228, whose fix covers both. The generality judge
called this decision weak, and the records now say a tail-reached line is restrained by
choice.

- *Done.*
  - `tail` variant in `viz/compare.py`: a constant `m0`, seeded at minus the declared
    Gaussian FWHM at mid-range and freed in an appended stage. `_REPORT_PATHS` reports
    instrument peak-equation coefficients, so the panel shows m0.
  - Width census: under a tail, `_width_census_diagnostics` reads
    `peak_fwhm(..., tail=)` at the census lines, through the new
    `CompiledModel._tail_extent_at`, which `generation_window` now shares. The help
    entry, the docstring, `tailed_fwhm`'s reader list and `theory/tail.md` follow.
  - Pawley `on_data`: decided, and commented at the line in `compile_model`.
- *Measured* (`[dev,jax,torch]`, Linux x86-64, 4 CPUs, other fits running beside each).
  - Compare variant, two runs each:
    - corundum: m0 = −0.456(11)°, Rwp 0.1436 → 0.1159; zero −0.075 → −0.053(30);
      displacement 0.0075 → −0.042(47); cell a moves 1.2 esd; 322-339 s against 2 s.
    - NAC: m0 = −0.0057(7)°, Rwp 0.09288 → 0.09185; 12-19 s against 4 s.
    - No correlation with m0 flagged on either.
  - Census over model FWHM on the lab state, m = 0, −0.1, −0.3, −0.6°:
    - tailed: 1.130, 1.127, 1.157, 1.168;
    - untailed: 1.130, 1.231, 1.614, 2.184; 3.6 at −1.2°.
  - Pawley ridge: `docs/wp/2351-measure/ridge_reach.py`, every arm's table in its
    docstring.
  - Tests: +3 by construction, one tail test and one compare test over two standards,
    all passing.
    - `test_exponential_tail.py`, `test_help.py`, `test_skill.py` and the
      `PEAK_WIDTH_LAW_MISMATCH` files: 524 passed.
    - `test_extra_components.py`, `test_tof_refine.py`, `test_validation_matrix.py`:
      1511 passed.
    - `test_compare_ui.py` fast selection: 64 passed. `test_docs_consistency.py`: 64
      passed, 1 skipped.
    - The fast suite was not run here: on this 4-CPU container it does not finish
      inside a session (the 2026-12-15 entry). CI's matrix is the gate, and
      `added_test_times` reads its junit once the PR is ready.
    - The full suite was not run either: no golden moves. The census change acts only
      on a tailed fit, and the variant only when chosen.
- *Review* (`/code-review high --fix`): no important finding, nothing changed.
- *Gotchas.*
  - Never seed a tail coefficient at 0 beside a free zero. To first order the tail's
    column is a constant shift's, so the start is singular.
  - A tail at −4× the drawn one does not trip the width check. The tailed FWHM grows by
    about 0.1·|m|, so the test's firing case declares a tail a hundredth of the drawn
    one instead.
- *Forward.* WP-2228 `### Inherited`: the ridge's width collapses when a phase's
  strongest line leaves the data, and a line still flagged on the data at a 0.15° cut
  lands at 40 (3.1) against 1612.
- *Generality.* (judge's sections below)

  The judge's sections, 2026-12-16, unedited apart from indentation:

  **Width-census decline lifted (`refine._width_census_diagnostics` under an instrument
  `tail_extent`): holds.** The case for acting is stronger: the check now compares the
  measured widths with the width the model actually draws, where before it skipped tailed
  fits without a word. It changes what a warning compares (`PEAK_WIDTH_LAW_MISMATCH`, whose
  code row is maintainer-approved and still `unaudited`), and its threshold
  `WIDTH_MISMATCH_RATIO` = 3 is a warning's threshold, a trigger area. So it goes to the
  maintainer whatever the verdict, and this `holds` approves nothing.
  1. What it decides: clear. The code matches the docstring (`refine.py:15346-15361`). A
     tailed fit can now draw the warning; before, the check never ran on one.
  2. Kind: none given, a small finding. The compared width is kind 1, arithmetic: the FWHM
     of the drawn line, asserted to 1e-9. The warning still reports its ratio and stops.
     The code row is `unaudited` and on `UNAUDITED_BASELINE`, so there is no `ambiguity`
     field to check.
  3. Case against acting: none found. Gaps: the 1.13-1.17 sweep is quoted only in WP prose,
     and no committed script reproduces it. Only m = −1.2° is pinned by a test, and only a
     constant tail with m < 0 was measured.
  4. Case for acting: strong. Against the untailed law, a long tail would fire the warning
     falsely (measured/untailed > 3 at −1.2°). The test shows the check bites: a tail of
     m0/100 fires it.
  5. Tier: tier 1 for the statistic, not stated. The threshold is unchanged and
     `unaudited`. No program among the seven runs such a census inside a refinement. It
     applies to every fit that declares a tail, with no switch, so its kind and tier belong
     on the `PEAK_WIDTH_LAW_MISMATCH` row when that is audited.
  6. Families: one, the LaB6 lab state drawn by rietx (seed 5), development data. It
     verifies and validates nothing, which is acceptable for a statistic that is correct by
     arithmetic.
  7. Record: holds. The help text matches the code.

  Would change the verdict: a tailed pattern (an angle-dependent tail, m > 0, or a real
  specimen) where census over tailed FWHM leaves the band from 1/3 to 3, or a committed
  script for the 0 to −0.6° sweep that fails to reproduce 1.13-1.17.

  **Compare variant seed (`_with_tail`, m0 at −Γ_G at mid-range): holds.** The case for
  the seed is stronger: a zero start sits on a singular point, and the seed is stated on
  the page. Its sign has not been tested against a specimen whose tail lies above the
  line. No row exists or is required (`viz` is in `NOT_WALKED`), so the verdict is advisory.
  - Kind: acceptable. The magnitude is a solver's start. The sign picks a side, kind 2 in
    nature, but it is declared.
  - Case against: weak. Above 90° 2θ the axial asymmetry points high-angle. Whether a fit
    crosses zero was not measured. Corundum costs 322-339 s against 2 s, flagged "Slow".
  - Case for: strong. At m = 0, ∂Ω/∂m is a shift's column (`theory/tail.md` 114-118).
  - Tier: no row needed. A pre-existing gap: `NOT_WALKED["viz"]`'s stated reason omits the
    comparison-variant seeds that move fitted values (6° hump, µR = 0.5, R = 1000 mm, now
    m0).

  Would change the verdict: a standard where a +Γ_G seed reaches a lower χ², or where the
  −Γ_G seed lands on the other side of zero.

  **Pawley `on_data` stays a drawn-position test: weak.** The author's own measurement makes
  the case for acting stronger than the WP said. On a tail-reached line that is its phase's
  strongest, the ridge biases it by 24-420 esd, while the ridge-off arm stays within 1.22
  esd on that same line. The recorded claims about the ridge were false for tailed fits.
  - Kind: none given, a finding. A tail-reached line has a data column, so ridging it is a
    choice resting on a measurement, not arithmetic, and the `PAWLEY_OFF_DATA_RIDGED` row
    (tier 1, ambiguity 1) overclaimed.
  - Case against acting: present. TOPAS (inferred) and FullProf keep such a reflection as an
    ordinary peak with a free intensity; GSAS-II and RIETAN-FP do not generate it. The help
    text's "the value and its esd come from the restraint and not from the data" is untrue
    at 56 % on the data.
  - Case for acting: stronger than stated. "Reading the support would only move the
    tail-reached line out of the ridge; it would not repair the case the ridge biases" holds
    only for the untailed arm. The ridge-off arm lifts the ridge for every off-data line, so
    it only approximates support-reading, which was not run. For the convention: corundum
    stays within 0.73 esd, and one fix to the ridge's width would cover both.
  - Tier: rows out of date. `PAWLEY_OFF_DATA_LAMBDA` (tier 3, checked 2026-12-04) said
    "Failing case: none measured", and `ridge_reach.py` now measures exactly that case.
  - Families: thin. One synthetic family, one tail length, one line per arm, development
    data, self-consistent reference.
  - Record: partial. The message overstates its claim for tail-reached lines.

  Would change the verdict to holds: support-reading measured directly on the tailed
  fluorite arm and found no better than the ridge, or WP-2228's fix bringing that arm
  within about 2 esd. Either one, plus the two rows brought up to date.

  *Author:* Took the record half. The WP's sentence is corrected. Both rows' evidence
  (`PAWLEY_OFF_DATA_RIDGED`: a tail-reached line has a data column and is ridged by choice;
  `PAWLEY_OFF_DATA_LAMBDA`: the failing case is now measured, filed to WP-2228) and the
  help entry now say so. `PAWLEY_OFF_DATA_LAMBDA`'s `approved`/`approved_by` fields are
  untouched: its checked approval stood on "none measured", so re-weighing it is the
  maintainer's. The behaviour is left as it was: one ridge-width fix (WP-2228) covers the
  tailed and untailed cases, where support-reading would cover only the first.

Next, in order:
1. Circles (C2) and the reporter's harness (C1-C3). Both are maintainer-local, and the
   only items left. C2 decides whether an axial "circles" kernel is built at all, so it
   comes first.
2. Then close the WP.

### 2026-12-15 (2nd session) — the tail refines on every backend and is counted at its own width

The tail can now be refined and trusted. Each coefficient of its length equation takes an
exact derivative, the jax and torch backends agree with it, a saved instrument profile keeps
it frozen and a hold keeps it fixed, and a staged fit recovers a planted tail to within
3 esd. The Pawley overlap grouping and the observation count no longer treat a tailed line
as Γ + |m| wide, which overstated its width up to five times and merged resolved pairs; they
read the convolved line's own FWHM. What is still unknown is whether any of this cures the
reporter's three circles (C1-C3): the harness and its data sit on the maintainer's machine,
so the WP stays open on that, plus two small follow-ups the review found.

*Done.*
- Exact column for a tail coefficient (`least_squares._tail_equation_column`): intensity ×
  ∂m/∂c × ∂Ω/∂m off the `d_tail` plane and the expression's own gradient (tables included),
  declining beside a magnetic family. Mutation-checked.
- Writers: `.prm`/`.instprm` say the tail was not written; the TOPAS and FullProf writers
  refuse it. Save and hold verified by test.
- jax: the scaled E₁'s 130-term series and 200-step Lentz fraction unrolled under jit into
  8 s / 1.1 GB per call site and OOM-killed the `families_tail` row. A `fori_loop` backend op
  (jax: `jax.lax`; numpy and torch: the python loop, numpy bit-identical, its early exit kept)
  cut it to 0.2 s / 0.33 GB. `families_tail` is cut at 40° with one reflection on each kernel
  branch; jax 30 s / 1.6 GB there, 60 s / 2.7 GB at 60° (each call site compiles its own).
- Theory: the tail is its own page, `theory/tail.md` (four H2s, all claimed by the
  `exponential_tail` feature). In `profiles.md` it put the built twin over the 50 000-char
  page cap. Its window sentence was wrong (said the tail's side; the code widens |m| each way)
  and now matches the code. `VALIDATION.md`: not yet validated.
- Generality (i)/(ii): `profiles.tail.tailed_fwhm` (maximum as the slope's root, crossings by
  Illinois regula falsi; 1e-9 asserted, 1.6e-13 measured) feeds the compile's grouping,
  `pawley_layout_at` (a third site restating Γ + |m|) and `_reflection_peaks`' ±2·FWHM
  interval, centred on the position as the measurement script measured it. The untailed path
  never calls it (the no-tail test poisons it).
- Generality (iii), *settled for you* (blind decision-check; options: an info code on every
  declining fit, a result field, a help sentence, nothing; the checker added "remove the
  box/tail declines" and the refinement adopted). Adopted the checker's pick, which rested on a
  fact the author missed (the skill listed one decline of six): the `PEAK_WIDTH_LAW_MISMATCH`
  help entry names all six declines, the skill's partial sentence is cut, the docstring matches.
- Planted-tail test: two stages from a quarter of the planted coefficients, both within 3 esd,
  GoF 1.03, PNGs in `tests/output/`.

*Review (`/code-review high --fix`).* Fixed: the schema contract's 0.63 note for the new
target; one accuracy figure quoted two ways. Declined: windows under a free tail grow only by
the uniform slack, so an extent that grows a lot mid-stage is clipped until recompile — the
earlier judge held this ("uniform slack under a free tail"), and the closing stage recompiles
at the answer (WP-2002). Filed as tasks: a `rietx compare` variant; Pawley's off-data ridge on
a line generated because its tail reaches in.

*Measured* ([dev,jax,torch] venv, Linux x86-64):
- The local fast suite did not finish: stopped at its 30-minute limit at 12 % (about 2,400
  tests, one skip, no failure) on this 4-CPU container, so the fast count is CI's, from
  `gh pr ready`. Added tests, `--collect-only` against `origin/main`: `test_exponential_tail`
  102 → 139, `test_cross_backend` 442 → 450, `test_backend_conformance` 66 → 70, so +49, none
  `slow`; the fast selection's passed+skipped should move by exactly 49.
- Touched-area runs, all green: the manual, validation, tail, audit, Pawley, support and box
  files 1784 passed; the tof, tail and conformance files 212 passed, 22 skipped (torch-mps);
  `test_cross_backend -k tail` 8 passed (jax 30 s, torch 16 s); skill and help 239 passed;
  sphinx `-W` clean; ruff clean; reader output unchanged against the merge-base. The full
  suite did not run: the tail is opt-in and the numpy E₁ is bit-identical, so no measured
  number can move, and at this machine's rate it would not finish.
- Lanes: `jax-e1-loop` est 30, 54 requests, +$2.76 saved; `generality-width` est 25, 72
  requests, 1 main edit after (the page split), +$1.04. Actual/estimated 2.34; trial row
  appended to `process.md` (+$3.80, +13 % of the session).
- Selective-policy replay row: 300K-450K, 2 sessions, change −19 %. The tool read 0 kept
  items; two were kept (`jacobian-column ~20`, `width-census-decline ~8`, the second on a line
  shared with a lane decision), so the trial row says 2.

*Generality.*
  The generality judge's sections, unedited (dispatched on the branch diff at `32b768db9`):

  > **`rietx.model.profiles.tail._FWHM_BRACKET_TOL` (constant, tier 1, 1e-12) — holds.** The case for is stronger: a numerical setting with an asserted bar about seven orders finer than either consumer can resolve, whose one gap is a range of tail lengths the test does not reach. (1) Decides how precisely a tailed line's FWHM is computed; decides no outcome. (2) Kind 1, arithmetic. (3) None found. (4) Confirmed: the consumers compare widths that differ by 5-12 % (`grouping_width.py` table), and the asserted bar is 1e-9 relative. (5) `test_tailed_fwhm_is_the_lines_half_width` covers η ∈ {0, ½, 1} × m/Γ ∈ {±0.1, ±2, ±10} at 1e-9; **gap:** tier 1 asks for the bar over every input it claims to handle, the docstring sets no upper limit on |m|/Γ, and the Pawley test runs a 9° tail (|m|/Γ ≫ 10) asserting only self-consistency. The search is bracketed, so convergence holds by construction; the risk is low. (6)-(7) n/a. Would change the verdict: a brute-force comparison failing 1e-9 at |m|/Γ ≈ 100.
  >
  > **`rietx.model.profiles.tail._FWHM_MAX_STEPS` (constant, tier invariant, 200) — weak.** The case that it never fires is stronger, but the invariant class's own requirement is missing: no test asserts the margin, the 35/15 step counts are not reproducible from the tree, and a firing would be silent. (1) A runaway guard on `_illinois` and the crossing search's doublings. (3) A firing would return an unconverged FWHM with no word, feeding the Pawley grouping and the Altomare interval; low stakes. (4) Margin 200/35 ≈ 5.7×; the doubling half is invariant by construction, the Illinois half's margin is a measurement. (5) `generality.md` § Answer-invariant efficiency asks for an invariance test that also asserts the margin; none exists. (7) None. Would change the verdict: a test that counts steps over the stated grid and asserts the margin, or a committed script reproducing 35/15; a warning or count on reaching the cap would close (7).
  >
  > **Pawley overlap grouping reads `tailed_fwhm(Γ, η, m)` instead of Γ + |m| — holds.** It carries the grouping rule's own stated criterion over to a tailed line, measured; the rule it replaces grouped resolved pairs (pinned by a test); since WP-2062 the grouping moves no fitted value, only which groups `PAWLEY_OVERLAP_UNRESOLVED` names. (2) Kind 1 for the width; no new free factor; the 0.5 keeps its own tier. (3) No program groups by width (`docs/practice.md`: GSAS-II ties only symmetry-equivalent or |Δd|/d < 1e-4 pairs, TOPAS not determined, BGMN none), so no dissent on which width exists to cite. One limit: 2·Δ* differs from the tailed FWHM by up to 11 % (η = 1, |m| = 10Γ), widening with |m| at η = 1 and unmeasured beyond, in the direction of grouping more; the code comment said "within 5 %" and dropped the 11 %. (4) Strong: at |m| = 10Γ, 2Δ*/Γ is 2.04-2.19 against 11 for Γ + |m|. Would change the verdict: a tailed pattern where the new width leaves unnamed a pair whose split the covariance discards. Fix in passing: the comment should carry the 11 %.
  >
  > **Altomare interval under a tail: pos ± 2·(tailed FWHM) — holds.** It reads the paper's FWHM as the line's own, and the area check shows the new interval holds about the share the paper's interval holds of an untailed line. (1) Sets the span a reflection counts over in `effective_observations`, which gates nothing. (2) Kind 1, a cited formula (Altomare 1995 §2(b)); α still unaudited. (3) The tail beyond the interval is intensity the reflection owns (7 % at η = 0, |m| = 10Γ); two reflections whose tails reach each other read as less overlapped, raising the count, the less conservative direction; no pattern-level measurement given. (4) Strong: 0.93-0.90 at η = 0-0.5 against 1.00/0.92 untailed, 0.895 against 0.844 at η = 1; the old rule held 0.96-1.00. (5) Tier 2 by citation. Would change the verdict: a tailed pattern where the new interval moves the count across an `OBS_PER_PARAMETER_*` band the old one did not.
  >
  > **Width census declines, listed in the `PEAK_WIDTH_LAW_MISMATCH` help entry — weak.** The case for recording the decline in the result is stronger than help prose alone: the help text is complete and matches the code, but is read only by someone who saw the code fire, and a declined check leaves no field, so the code's absence still reads as "widths fine". (3) "No code" holds: a diagnostic on every tailed fit is the noise *Attention is a cost* forbids. (4) Rule 4 / WP-1076: an empty state that reads as an answer is the failure; the clause-1 shape for a statistic is a record field. The cut skill line was the one place an agent was told about any decline. And `peak_fwhm(..., tail=)`, built in this branch, gives the modelled side the tailed line's FWHM, so the tail decline looks liftable now (not confirmed that `width_census` reads an asymmetric line's half-height width). (7) None. Would change the verdict: a result field saying whether the check ran or why not, with the help keyed to it; or lifting the tail decline.

  *Author's answers.* `_FWHM_BRACKET_TOL`: the brute-force check now runs at |m|/Γ = ±100 too (`26fbaeaa6`). `_FWHM_MAX_STEPS`: `test_tailed_fwhm_never_meets_its_step_cap` cuts the cap to a fifth (40) and asserts every width bit-identical over η ∈ {0, ½, 1} × |m|/Γ ∈ ±[1e-3, 100]; at 30 they differ, so it bites. Grouping: the comment carries the 11 %. Width census: the field was one of the blind check's options and lost on the 2026-10-23 ruling, so this stays the maintainer's to read; lifting the tail decline is filed as a task.

*Gotchas.*
- cheary1992 and golub1969 DOIs in `references.bib` were written from memory; doi.org is off
  this environment's allow-list, so they are unverified.
- `faddeeva_w` (Weideman, ~30 unrolled Horner steps) has the same shape the E₁ had; jax was
  within budget without converting it. Converting it would let `families_tail` go back to 60°.
- `tailed_fwhm` costs about 0.3 s a stage for 5000 reflections, paid only where a tail is
  declared.
- The session-start hook flagged WP-1918, 1947, 1950, 2006 and 2073 for repair; not repaired
  here (WP-1918 had commits today, so likely a live session). A v1.13.0 release-owed note was
  showing too.

*Next.* (1) Run the reporter's harness locally (C1-C3) on the maintainer's machine, with FCJ in
the axial role for C2; that ticks Circles and the harness item and decides whether the WP
closes. (2) The Pawley ridge task: decide whether `on_data` reads the line's support, since it
moves which reflections get the ridge. (3) The `rietx compare` variant.

*CI, after the PR went ready.* The `lint` job's Vale step failed on three words of
`theory/tail.md` (Cheary, convolving, untruncated), red since the Theory commit and unseen while
the PR was a draft; they are in `docs/vale/terms.txt` now and the accept list regenerated. Vale
3.24.0 at CI's checksum, CI's command: 0 errors in 166 files (the committed list: 3). The next
run's one failure, in two shards, was `test_code_references`: the exact column's docstring
cited `tail_extents` unqualified; qualified. Every other job green, `fast jax` included.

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
