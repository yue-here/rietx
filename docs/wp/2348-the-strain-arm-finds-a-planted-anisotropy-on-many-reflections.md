# WP-2348 — the strain arm finds a planted anisotropy on many reflections

Milestone: unscheduled · Status: ✅ 2026-12-23 — the arm names a planted direction or no pair at every range measured, and its step limits are audited (PRs #2123 and #2586)
Track: What fires, and what stays silent
Depends on: —

## Goal

The FitReport's Stephens strain arm (`report/strain.py`) finds a planted
anisotropic broadening on a pattern of one to two thousand reflections, naming
the planted direction broadest. Where its own extraction is unphysical it
says so, and it never reports r² = 0 with a broadest and a narrowest
direction as if it had measured an isotropic specimen.

## Context

From issue #2105 (mustachefeeling, 2026-12-08), found while measuring #2104
(the same arm's cost, folded into WP-1335).

**What the arm does.** `analyse_strain` asks whether a specimen's widths
depend on direction, before anyone adds a Stephens block. Step 1,
`_strain_errors`, extracts a per-reflection change in the Lorentzian strain
width, ΔΛ, by four damped Gauss-Newton steps. Each step solves the weighted
residual against two columns per group of degenerate reflections, an
amplitude column and a width column, in one dense `lapack.lstsq` with
`rcond=1e-6`. Step 2 fits the Laue-allowed Stephens patterns to the extracted
widths and scores r² against the isotropic fit alone. `detected` needs
r² ≥ `STRAIN_MIN_R2` (0.5) and a broadest-to-narrowest ratio of at least
`STRAIN_MIN_ANISOTROPY`. The ratio is capped at 10⁶.

**The issue's measurement.** COD 1542181 (Ba₂SiO₄, Pnma) simulated at
0.4137 Å, FWHM about 0.009°, Poisson noise. The truth carries an isotropic
Stephens block with s400 × 4, so h00 lines are about twice as broad. The
fitted model has no Stephens block. Expected: h00 broadest, 0k0 narrowest
(s040 is the smallest coefficient), ratio about 2.

| fitted model, range | reflections used | r² | ratio | broadest | narrowest |
|---|---|---|---|---|---|
| profile held at truth, 1.5-20° | 162 | 0.36 | 2.71 | (2 0 0) | (0 6 0) |
| profile held at truth, 1.5-50° | 1 931 | 0.00 | 10⁶ cap | (4 8 0) | **(2 0 0)** |
| U V W X Y free, 1.5-20° | 165 | 0.00 | 10⁶ cap | (2 0 0) | (1 3 0) |
| U V W X Y free, 1.5-30° | 501 | 0.00 | 10⁶ cap | (5 1 4) | (0 2 1) |
| U V W X Y free, 1.5-50° | 1 847 | 0.00 | 10⁶ cap | (2 0 0) | (0 2 1) |

`detected` is False on every row. The data carry the anisotropy: on the 50°
pattern a refined Stephens block takes Rwp from 7.44 % to 5.42 % (truth
3.51 %) and returns s400 = 1780 ± 51 against 2306 true. The reporter compared
the extracted ΔΛ with the planted share of each reflection's strain. Their
Spearman correlation falls from 0.63 to 0.36 to 0.03 as the range grows to
20°, 30° and 50° with the profile free. Every case has a tail of large
negative ΔΛ (−88 to −139), which are unphysical widths.

**Reproduced at `2ad1d9234`**, on a substitute because COD was unreachable
from the triage's sandbox: `tests/data/gsas2_bt1_lamno3.cif` (LaMnO₃, Pnma,
243 Å³) through the issue's synthesis, `[dev]` venv, darwin arm64.
`docs/wp/2348-probe/planted.py` is the script.

| fitted model, range | reflections used | r² | ratio | broadest | narrowest |
|---|---|---|---|---|---|
| profile held, 1.5-20° | 87 | 0.23 | 2.2 | (2 0 0) | (2 0 4) |
| profile free, 1.5-20° | 89 | 0 | 10⁶ cap | (2 0 0) | (1 2 1) |
| profile held, 1.5-50° | 1 059 | 0 | 2.5 | (1 9 5) | (0 0 2) |
| profile free, 1.5-50° | 1 036 | 0 | 10⁶ cap | (2 0 0) | (0 2 0) |

`separable` is True and `detected` False on every row. The same pattern:
the planted direction is named on the small pattern and lost on the large
one, and a free profile sends the ratio to the cap.

**Two failures, as the reporter reads them.**
1. *The extracted widths lose the signal as the reflection count grows.* #2104
   found the design's column norms spanning about ten decades (3e-7 to 1e4),
   because amplitude and width columns sit on different scales. `rcond=1e-6`
   is relative to the largest singular value, so which directions the cut
   removes depends on that scaling. The spectrum has no gap at the cut (254
   of 4 282 eigenvalues of AᵀA under 1e-12 of the largest, the count per
   decade rising smoothly). So the cut acts as a regularisation, and the
   negative tail may come from it. The package already equilibrates before
   a cut elsewhere: root CLAUDE.md's invariant "the normal matrix is
   equilibrated before inversion" (Jacobi scaling, van der Sluis 1969), for
   the same reason. Not yet tried: equilibrating the columns, or holding the
   amplitude columns.
2. *The verdict step reports r² = 0 and the cap where the widths still track
   the truth* (ρ = 0.63, profile free, 20°). The cap means the fitted
   template reached zero or below at a quotable reflection. With the profile
   free, U went to −5e-4 and W to its floor, so the arm reads widths off an
   unphysical profile. The result reads as "measured, isotropic", with
   `separable=True`, which the planted case contradicts.

**Siblings.** WP-2004's `### Inherited` (from WP-2002, 2026-10-23) already
records the 10⁶ cap on CPD corundum at r² 0.079: a zero denominator has no
ratio, so `None`, or the field withheld unless `detected`, is the honest empty
state. It is the same lines, so it is done here and ticked there.

**What is tested today.** `tests/test_stephens.py`'s
`test_layer1_reports_the_width_direction_before_anyone_models_it` plants
anisotropy on brucite, P-3m1, a small cell. No test plants it on a pattern
of a thousand reflections or more.

**Rules that bear.**
- Root CLAUDE.md: the FitReport must never return a confident wrong
  singleton. DESIGN-RULES Rule 4, *a new output*: an unmeasured value is
  `None`, never a default that reads as an answer.
- An abstention that fires on a tuned threshold is a thresholded verdict
  over fit metrics, Yue's trigger of 2026-11-16 (`docs/rulings.md`
  § Triggers): expect a field the caller reads. An abstention resting on
  physics (a negative width is not a width) is not tuned, and is settled
  under Rule 1's first kind.
- A change to `StrainAnalysis` fields or their reading is reader output,
  settled in the PR with a blind check (§ Delegations, 2026-11-22).
- `_GAUSS_NEWTON_ITERATIONS` and `_QUOTABLE_WEIGHT_FRAC` have audit rows
  (`rietx._audit`); a changed or new constant changes its row, and goes to the
  `generality-review` agent at handover.

**Order with WP-1335.** WP-1335 owns the same solve's cost (#2104). Make the
solve right here first. A faster solve there is checked against this WP's
fixture.

## Non-goals

- The solve's cost (WP-1335, #2104), beyond what equilibrating it changes.
- Acting on a finding: suggesting a Stephens block stays the Layer-2
  strategy veto's call.

## Tasks

- [x] A planted-anisotropy fixture at one to two thousand reflections. COD
      1542181 is public domain, so a fixture may carry its coordinates with
      the id cited; the LaMnO₃ substitute is already in `tests/data`. Mark it
      slow if its report costs more than a few seconds.
      *Done:* `tests/test_strain_arm_planted.py`, LaMnO₃ at 20°, 30° and 50°
      (87 to 1 175 reflections), profile held and free; the 50° rows are slow.
- [x] Find why the extracted ΔΛ lose the planted direction as the range
      grows. Measure equilibrated columns and held amplitude columns against
      today's solve, by the rank correlation of ΔΛ with the planted share at
      20°, 30° and 50°.
      *Done:* the steps diverged and Y held the strain (handover entry).
- [x] The verdict step: what the arm reports when its own ΔΛ are unphysical,
      or the fitted template reaches zero at a quotable reflection. Include
      the 10⁶ cap's empty state (WP-2004's item) and tick it there.
      *Done:* read with Y where the phase's own width reaches zero, else no
      ratio and no pair; ticked in WP-2004.
- [x] Tests, each saving its obs/calc/difference PNGs: the planted direction
      named broadest, or the arm abstaining with its reason; never r² = 0
      beside a confident pair. The brucite test and
      `tests/test_report_cost.py`'s bit-identity oracles stay green, or move
      for a stated reason.
- [x] Skill: none expected. If the reading of `report.strain` changes, its
      row in `references/judging.md`.
      *Done:* no skill row reads the ratio; the fields' reading is in
      `docs/docs/reference/report.md`.
- [x] The trust-region factors and the shared-step cap: named constants with audit rows.
      *Done:* `_STEP_BROADEN_FWHM`, `_STEP_NARROW_FWHM`, `_STEP_AMPLITUDE` and
      `_SHARED_STEPS_MAX`, measured by `docs/wp/2348-probe/step_limits.py`.

## Acceptance

The planted fixture names h00 broadest, or abstains with its reason, at every
range the issue measured.

```sh
.venv/bin/python -m pytest tests/test_stephens.py tests/test_report_cost.py -q
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- Issues #2105 and #2104. Stephens (1999), *J. Appl. Cryst.* 32, 281-289.
- van der Sluis (1969), *Numer. Math.* 14, 14-23, on equilibration before a
  cut.
- `report/strain.py` (the arm), WP-1335 (its cost), WP-2004 (the 10⁶ cap).

## Handover log

- **2026-12-24** — WP-2004 replaced the per-reflection extraction with fits of three width models
  (branch `wp2004-screen-defects`). The step limits of the entry below went with it, and so did their
  audit rows and the three tests that reached them. The new solver's constants have their own rows.
  The planted h00 rows pass on the new arm. On the 48 runs below it names the planted axis in 47
  and no wrong one, against 28 (the table is in WP-2004's entry of this date).

- **2026-12-23 (2nd entry)** — The fixed limits inside the directional-strain reading are now
  named, measured and recorded, and this file closes. Each limit is needed: without them the
  reading finds the planted direction in 3 of 48 simulated runs, and with them in 28. The other
  20 runs name no direction, and none names a wrong one. That is mostly one structure's success:
  26 of 28 runs on LaMnO₃, 2 of 12 on fluorapatite, none of 8 on acridine. No limit is a number
  another program uses, and the record says so. No reading moved. PR #2586 merged on 2026-12-24
  through #2598.

  *Done.* The inline literals in `report/strain.py` are `_STEP_BROADEN_FWHM` (1.0),
  `_STEP_NARROW_FWHM` (0.5), `_STEP_AMPLITUDE` (0.5) and `_SHARED_STEPS_MAX` (4, which had
  borrowed `_GAUSS_NEWTON_ITERATIONS`). Each has a tier-3 row in `rietx._audit`. The help entries
  of `StrainAnalysis.anisotropy` and `.detected` say that no ratio does not mean an isotropic
  specimen, and `.anisotropy`'s names the three structures the limits were measured on.
  `docs/practice.md` § How far one iteration may move a parameter gained TOPAS's width limits,
  read from its Technical Reference. Three fast tests reach each limit.

  *Measured* (`[dev]` venv, Windows 11, Python 3.12.16; `docs/wp/2348-probe/step_limits.py`).
  ΔΛ, weights and report rows are bit-identical to main's on 15 fits: LaMnO₃ at 20°, 30° and
  50°, fluorapatite, YBa₂Cu₃O₇ and acridine, each with the profile free and held, the brucite
  injection, and CPD brucite and corundum. Of 48 planted runs, the planted axis was named in:

  | limit | tighter | live | looser | none |
  |---|---|---|---|---|
  | broaden, 1 FWHM | 26 at 0.5, and 4 wrong | 28 | 28 at 2 | 29 |
  | narrow, 0.5 FWHM | 34 at 0.25, and 1 reversed | 28 | 21 at 0.75 | 16 |
  | amplitude, 0.5 | 18 at 0.25 | 28 | 33 at 0.75 | 17, and 1 wrong |
  | shared steps, 4 | 27 at 1, 28 at 2 | 28 | 28 at 8 | — |

  At 50° (one seed) narrow 0.25 and amplitude 0.75 also read a higher r² than the live values.

  *Gates.* `[dev]` venv, Windows 11, Python 3.12.16. The fast suite passed on this work over main
  05b436ec1, with 21 313 passed, 632 skipped and 36 xfailed. Main then moved to 3567b5ee9. On that
  merged tree the strain, Stephens and report-cost files passed, slow rows included (344 passed,
  2 xfailed). So did the audit, help, manual, skill and docs files (668 passed, 1 skipped). CI's lint
  steps pass, Vale with no errors, and `tests.reader_output` exits 0. The full fast suite was not
  repeated on the merged tree, because this branch goes next into a combined pull request whose
  tree gets the fast and slow suites. Three tests were added. The longest,
  `test_without_its_trust_region_the_extraction_runs_away`, took 11-17 s in two loaded runs. It
  stays in the fast tier as the only check there that each step limit does any work on a pattern.

  *Gotchas.* The reading on an overlapped pattern does not settle with more per-reflection
  steps, so `_GAUSS_NEWTON_ITERATIONS` cannot take the tier-1 route WP-2004 planned (its
  `### Inherited`). From a fit 10 to 30 times too broad the arm named a reversed pair, with
  `detected` False. The shared steps stop once the width step is free, even where the amplitude
  is still clipped; `/code-review` raised it, and it is unchanged from PR #2123.

  *Review.* `/code-review high --fix` made 8 findings. Seven were taken: comments, a direct test
  of `_bounded`, each limit lifted alone, and the TOPAS sentence. The eighth is the last gotcha.

  *Settled by Claude*, checked blind, both picks agreed.
  1. The values stay, under Rule 2 (development data). The alternative is narrow 0.25 or
     amplitude 0.75, which scored better on these runs and would then have been chosen by them.
     The check called it a lean. It found that the rows called all three values inherited. Only
     the amplitude's was, and the width limits were new on 2026-12-09, so their rows now say so.
  2. The help sentences, under `generality.md` § The rule, "Where three families do not exist",
     over no text or the counts themselves. The check had two sentences corrected: overlap was
     never isolated as the cause, and all three structures are named.

  *Generality.* The judge read the rows twice. The first reading held `_SHARED_STEPS_MAX` and
  sent the other three back over a misread TOPAS limit. The second, on the corrected rows,
  is below. Its missing clauses were then added, and the two premise corrections above came
  after it.

  (Excerpt: each row's repeated "no threshold" line and restated counts are left out.)

  > **All four rows are `holds`. None of the four constants sets the threshold of a warning or an automatic action.** I re-added every count from `s1`-`s4`, `h0`, `h2` and `h4`, and read the 50° values from `f1`, `f2`, `g1` and `g2`. No number in the rows is wrong. I ran nothing.
  >
  > `_STEP_AMPLITUDE` (0.5, tier 3): **`holds`.** The case for a limit is stronger. The case for 0.5 over 0.75 is only "not tuned on these runs", and the row now says so.
  > - **Wrong statements:** none.
  > - **Left out, worth a clause:** at 50° with the profile free, `detected` is False at 0.5 and True at 0.75 (`g1.log`). That is the plainest cost of keeping 0.5, and "a higher r2" does not show it.
  > - **Weak evidence, not wrong:** corundum is a thin silent control. It names no pair because a width reached zero, which also silences patterns that do have a planted axis.
  > - **Would change the verdict:** a run at 0.5 that names a wrong axis, or an independent dataset with a known direction where 0.5 is silent and 0.75 is right.
  >
  > `_STEP_BROADEN_FWHM` (1.0, tier 3): **`holds`.** Tier 3 is the right tier.
  > - **Wrong statements:** none.
  > - **Left out, worth a clause:** the 50° runs give only the result for 0.5. A limit of 2 was mixed there. "On the 48 runs" would be exact.
  > - **Would change the verdict:** a pattern where the limit of 1 names a wrong axis and a looser one does not.
  >
  > `_STEP_NARROW_FWHM` (0.5, tier 3): **`holds`.** This limit has the strongest evidence of the three. It is also the value with the strongest competitor, 0.25, and the row now says so and says why it was not taken.
  > - **Wrong statements:** none.
  > - **Left out, worth a clause:** at 50° with the profile free, `detected` is True at 0.25 and False at 0.5 (`g1.log`).
  > - **For whoever revisits this:** 0.25 beat 0.5 on the 48 runs and on both 50° patterns, with one reversed pair against it. If a dataset not used here becomes available, test this value first.
  > - **Would change the verdict:** 0.25 naming the axis more often on data outside these runs, with no reversed pair.
  >
  > `_SHARED_STEPS_MAX` (4, tier 3): **`holds`, unchanged.** The code repeats a shared step only when the width step was held, never for the amplitude alone.
  > - **Small imprecision:** "two on the planted 50 deg pattern" is the profile-held case. The free case needed one.
  > - **Would change the verdict:** as before, an ordinary converged fit that reaches 4 shared steps and reads differently at 8.

  *Next*: nothing here. WP-1335 makes the solve cheaper against this WP's fixture. WP-2004 holds
  the arm's remaining untiered numbers, and a dataset not used here would test narrow 0.25 first.
  The combined pull request that takes this branch gets the slow suite; none was started here.

- **2026-12-23** — Merged with main again, after PR #2312 and the 23 pull requests of #2561.
  Every conflict was two additions side by side, or a line one side had removed. The
  thresholds version is 1.21, since main took 1.18 and 1.19 and #2312 took 1.20. No number
  the arm reports was meant to move, and the planted-strain tests pass unchanged.

  *Next*: the trust-region factors and the shared-step cap become audited constants, then
  this file closes.

- **2026-12-22** — A strain ratio now says what its instrument width means. The arm
  sometimes adds the instrument's Lorentzian tanθ width, Y, to the specimen's. If this fit
  refined Y, Y holds the specimen's strain. If Y was held from a standard, it is
  instrument width alone and the ratio is only a lower bound. A new field tells the two
  apart. The branch is also merged with main, two weeks on.

  **Ruled by Yue 2026-12-22 ("go on all")**, option (c) of the question below: keep the
  reading with Y added and its flag `instrument_y_included`, and add a field on
  `StrainAnalysis` saying whether Y was refined in this fit or held. A Y refined on the
  specimen's own pattern contains the specimen's strain. A Y held from a standard is
  instrument width alone, so the ratio read with it is a lower bound.

  *Done.* `StrainAnalysis.instrument_y_refined: bool | None`. `Refinement._fitted_y`
  keeps the value the last stage that refined Y left, and `JointRefinement._fitted_y` one
  per pattern (`refine._refined_y` decides it, from the stage's values and
  `moving_paths`, so a tied Y counts). The report compares it with the Y it reads. It
  therefore stays True when a later stage fixes Y or the width-twin hold takes it, and in
  a `run_stage` continuing the fit. It turns False when another value is written over Y.
  `None` is a report built without the record. The field, `instrument_y_included` and
  the rest of the type have entries in `rietx.help`. `StrainAnalysis` joins
  `_audit.RECORD_SCHEMAS`, and `instrument_y_included` has its action row, approved
  2026-12-22. Thresholds 1.19, since main's 1.17 is #2455's and open PR #2312 takes 1.18.

  *A correction to the question below.* It gave CPD brucite as the case of a held Y
  (0.142, ratio 2.39). That Y is held only from the `sample_broadening` stage on. The same
  fit's `profile` stage refined it, on the specimen's own pattern, so it holds strain, and
  the new field reads True. The ruling stands, and its held case now has a fixture of its
  own: brucite strained along c alone, on an instrument whose Y is known. The true ratio is
  unbounded and the arm reads 5.6, which is (0.229 + Y)/Y at Y = 0.05.

  *Limit.* The record is the refinement object's. A Y refined on this specimen by
  another object and carried in held reads False. The docstring and the help entry say so.

  *Settled by Claude* under the naming convention of the neighbouring fields.
  `instrument_y_refined`, beside `instrument_y_included`, over `instrument_y_held` (a
  hold is a caller's declaration or a stage's, and a Y no plan named is neither) and
  `instrument_y_free` (the last stage's state, which a later fix would turn). A field set
  on every row, over one set only where Y was added. The provenance of Y's value, over
  the last result's stage list, which a `run_stage` after the fit would empty.

  *Generality.* The judge was not run again. It read this heuristic on 2026-12-09 (item 3
  below), and Yue ruled on its finding.

  *Measured* on the tree merged with main at 156d1d46a (`[dev]` venv, Windows 11, Python
  3.12.16). Both tables of 2026-12-09 were read again for this branch, and all six rows
  repeat in ρ, r², ratio, directions and count (for example 50° free: ρ 0.81, r² 0.35, ratio
  2.39, 1 154 reflections). CPD brucite reads 2.40 against 2.39. `instrument_y_refined` is
  True on the three free rows and False on the three held ones.

  Next: lift the trust-region factors and the shared-step cap to audited constants
  (*Generality*, items 1 and 2 below), then close.

- **2026-12-09** — work landed, PR #2123; one question waits on Yue (below). The strain arm now finds the planted
  direction on a pattern of a thousand reflections, or says it cannot. Two
  things were wrong. The arm's own solve diverged: a step could move a
  reflection's width by ten thousand times that width, and from a fit that
  never refined a strain the per-reflection steps wandered before the common
  part had landed. And the default plan refines the instrument's Lorentzian Y,
  never a phase's `lor_strain`, so Y held the specimen's strain while the arm
  read the phase's own share, half of it negative. The arm now reads the
  whole tanθ width, Y included, where the phase's own width reaches zero, and
  says so; where a zero remains it reports no ratio and no pair.

  *Done.* `report/strain.py`: shared steps (one Λ and one amplitude for the
  phase) run until one lands inside every group's trust region, at most four;
  every step at most halves or doubles a peak's width and never takes its
  Lorentzian width below zero (`_bounded`). The verdict (`_read`,
  `_zero_width`): a quotable reflection asking for, or fitted to, a zero width
  leaves no ratio; with Y > 0 the arm re-reads with Y first.
  `StrainAnalysis.anisotropy` is `float | None` (was `float = 1.0`, and 10⁶ at a
  zero), and `StrainAnalysis.instrument_y_included` is new. WP-2004's item is
  ticked there. `tests/test_strain_arm_planted.py` is the fixture.
  `tests/test_acceptance_stephens.py`'s brucite bar moved from "> 3" to "> 2
  with Y": the old 10⁶ passed it. `tests/test_report_cost.py` counts the shared
  two-column solves beside the four per-reflection ones.

  *Measured* (`[dev]` venv, darwin arm64; LaMnO₃ substitute, issue #2105's
  synthesis). Spearman ρ of the extracted ΔΛ against the truth minus the
  fitted width, over the quotable reflections:

  | range, profile | today | equilibrated | amplitudes held | this branch |
  |---|---|---|---|---|
| 20°, free | 0.93 | 0.93 | 0.96 | 0.93 |
  | 20°, held | 0.78 | 0.76 | 0.83 | 0.83 |
  | 30°, free | 0.85 | 0.85 | 0.90 | 0.89 |
  | 30°, held | 0.56 | 0.56 | 0.70 | 0.63 |
  | 50°, free | 0.39 | 0.26 | 0.62 | 0.81 |
  | 50°, held | 0.26 | 0.33 | 0.48 | 0.67 |

  Today's ΔΛ reached −21 at 30° held and −200 at 50° free (−2·10¹⁰ equilibrated) against a truth
  spread of 0.012; equilibrating the columns made it worse (−617 at 50° held).
  Held amplitudes score best on ρ, and were not taken: a per-reflection
  intensity error (texture, a wrong structure) would then read as a width.
  The arm, after:

  | range, profile | reflections used | r² | ratio | broadest | narrowest | with Y | detected |
  |---|---|---|---|---|---|---|---|
  | 20°, free | 89 | 0.93 | 2.22 | (2 0 0) | (0 2 2) | yes | yes |
  | 20°, held | 87 | 0.33 | 1.96 | (2 0 0) | (1 0 3) | no | no |
  | 30°, free | 275 | 0.71 | 2.72 | (2 0 0) | (0 0 2) | yes | yes |
  | 30°, held | 271 | 0.24 | 2.13 | (2 0 0) | (1 0 3) | no | no |
  | 50°, free | 1 154 | 0.35 | 2.39 | (2 0 0) | (0 0 2) | yes | no |
  | 50°, held | 1 146 | 0.04 | 1.50 | (2 0 0) | (0 6 0) | no | no |

  The truth's ratio is 2.0 at every pair named. Brucite's injection test reads
  3.47 against 3.46, as before. CPD brucite with its out-of-cone block reads
  2.39 with Y (0.142, held); CPD corundum reads no ratio (one quotable width
  still zero with Y), r² 0.12, not detected. The arm took 59-72 s at 50°
  under load; WP-1335 owns that cost and has the fixture (its `### Inherited`).

  *Gotchas.* A fixed count of shared steps was fixture-tuned: one step named
  (2 3 0) broadest and (2 0 0) narrowest at 50° held, two did not. The
  stopping rule (land inside the trust region) replaced the count and needs no
  constant. The 50°-held row still names a pair at r² 0.04; see *Settled*.

  *Settled* (blind decision check agreed with every pick; reader-output
  delegation of 2026-11-22). C1: where the phase's own width reaches zero, read
  with Y added and flag it, over always adding Y (moves every calibrated
  reading towards 1) and abstaining only (silences the arm on the default
  plan). C2: `None` for an unmeasured ratio, pair, `r2` and `gram_condition`
  (Rule 4), over a cap or withholding unless `detected` (a tuned-threshold
  withholding, the 2026-11-16 trigger's area). C3: trust region plus shared
  steps, over equilibration (measured worse) and held amplitudes (an intensity
  error would read as width). C4: the pair stays beside a low `r2` with
  `detected` False, over withholding it. C5: `instrument_y_included: bool |
  None`, over a two-member Literal. `/code-review high` added the thresholds
  bump to 1.17 and the None-state wording; its finding that a shared-only
  round should count as a reading was declined (those widths are isotropic by
  construction), as was its window-truncation finding (pre-existing, the
  forward model's window sizing).

  **Question for Yue** (the decision check routes it to you: an automatic
  action's audit row is yours, `docs/rulings.md` § Triggers, 2026-11-22). The
  Y fallback fires on any positive Y, held or refined. Its reason holds for a
  refined Y (the default plan); on a calibrated, held Y it counts instrument
  width as specimen strain, so the ratio is a lower bound. CPD brucite (Y 0.142,
  held) reads 2.39 that way, where the phase-only reading had a zero width and
  no ratio. Choices: (a) keep it as landed, documented as a lower bound;
  (b) gate it on Y having been refined, which needs the stage record passed
  into the arm, and abstain on a held Y; (c) record why it fired as a field.
  Recommendation (a), a lean: it never names a wrong direction, and (b)
  turns every calibrated-instrument fit with a zero-strain direction into
  no reading. `StrainAnalysis` is not in `_audit.RECORD_SCHEMAS`, so no
  action row exists; adding one is part of the same question.

  *Generality* (`generality-review`, excerpt of its verdicts). 1, trust
  region: **holds**; floor tier 1, the factors 0.5 and 1 tier 3 under the
  solver-constant clause, inline so no row carries them yet; would change on
  an ablation where the arm still names h00 with the region off. 2, shared
  steps: **weak**; the ordering follows rietx's isotropic-seed convention, the
  cap of four reuses the unaudited `_GAUSS_NEWTON_ITERATIONS`, and neither
  the shared-step count nor its cost is recorded. 3, Y fallback: **weak**;
  strong on the free-Y path, but the trigger is wider than its reason (a held
  Y), "the directions are the same" is not tested, and a zero-width
  abstention leaves `detected` False on a directional specimen. Author: 3 is
  the question above; 1 and 2's constants wait on Yue's answer, since lifting
  them to rows is the same batch.

  Next: Yue's answer to the question above; then lift the trust-region
  factors and the shared-step cap to audited constants and close. WP-1335
  measures its faster solve against the fixture.

- **2026-12-08** — created, from the 2026-12-08 issue triage (issue #2105).
  Checked against the tree at `2ad1d9234`: `_strain_errors` solves with
  `rcond=1e-6` on unequilibrated columns, `analyse_strain` caps the ratio at
  10⁶ and reports `separable` from the Gram alone, and the issue's failure
  reproduces on a LaMnO₃ substitute (the table above). No open WP owns it:
  WP-1335 owns the arm's cost and not its answer, and WP-2004 tiers the
  report's thresholds and holds only the cap. #2104's cost is folded into
  WP-1335 instead of here, because cost and correctness carry different
  priorities and the correctness comes first. Next: the fixture.
