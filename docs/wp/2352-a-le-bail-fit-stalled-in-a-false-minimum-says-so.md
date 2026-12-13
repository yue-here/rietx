# WP-2352 — a Le Bail fit stalled in a false minimum reaches the right one or says so

Milestone: unscheduled · Status: ✅ 2026-12-13 — ruled D: Le Bail unchanged; the skill and the manual steer a structure-free fit to Pawley, and tests hold the stall and Pawley's escape (PR #2207)
Track: What fires, and what stays silent
Depends on: 2062 soft (Pawley as the structure-free default shrinks who meets this)

## Goal

From a start the package documents, a Le Bail fit either reaches the minimum a Gaussian
start reaches, or its result says it did not: `usable == False` or an error-level
diagnostic naming the cause.

## Context

**Where it comes from.** An outside request, received 2026-12-08, from a lab fitting flat
samples on an area-detector diffractometer (Cu Kα). It came with an acceptance harness and
measured patterns; the data are not for redistribution, so tests here use synthetic data.
The harness location is in the maintainer's memory (`lab-request-2026-12-tables-kernels`).
Its tests A0-A2 are this WP's.

**The failure, reproduced on this tree** (`2ad1d9234`, macOS arm64). A NIST SRM 660c LaB₆
pattern, cell held, a measured blank held under 10 Chebyshev terms, a three-stage plan
(scale and background; W; the other profile terms), `plan.lebail_passes = 8`:

| Run | Profile start | Free | Rwp / A0 | `usable` |
|---|---|---|---|---|
| A0 | the better of two Gaussian starts (Lorentzian 0) | U V W Y | 1.00 | True |
| A1 | U = V = 0, W = (0.6H)², X = 0.6H: SKILL.md §1's seeding rule | U V W X Y | 6.0 | True |
| A2 | A0's refined profile, held from the first cycle | none | 9.0 | True |

H is the median FWHM of the 12 strongest `rx.pick_peaks` peaks. A1 ends with Y about seven
times A0's and W on its floor. A2 is the documented route `lab_calibrate` →
`save_instrument_profile` → `load_instrument_profile` with the profile held. Both bad fits
carry `LEBAIL_ALTERNATION_STOPPED` and no error-level code. The reporter sees the same on a
Si pattern (A1's start about 1.3 times the reference Rwp).

**Pawley does not stall** (measured 2026-12-08, same tree, the harness's protocol with
`mode="pawley"`). From the same three starts Pawley reaches 1.00, 0.99 and 1.00 of its own
A0. So the false minimum belongs to the Le Bail alternation: intensities extracted from
the observed pattern between solves, not solved jointly with the background.

**The reporter's hypothesis, untraced.** Strong Lorentzian tails at the first extraction
let the extracted intensities take up the pedestal under the tails. The Chebyshev terms
then settle too low and the alternation stops. Supporting: A2 reaches A0's Rwp when its
background starts from A0's fitted coefficients. Seeding only the constant term with the
5th percentile of (pattern − scaled blank), as the harness does, is not enough.

**A ruling stands next to this.** WP-1542 (a Le Bail background left at its seed, ✅) put
the question "should the Le Bail path carry a finding for a background that stayed too
low?" to the maintainer as Q1. Ruled 2026-11-03: no finding, because none of three
fit-based statistics separated a hump fit from a benign pedestal fit. Its stated reopening
conditions: a statistic that separates the two on real patterns, or WP-2062 putting Le
Bail back on a default path. This WP is not that question. Its evidence is a second fit
of the same model on the same data reaching a far lower χ², not a statistic of the
background's shape. Whether that difference takes it outside Q1 is the maintainer's to
say before any finding is built.

**What the fixes would be** (the reporter's three, for judgement):
1. Establish the background with a Gaussian stand-in profile, or with a Pawley partition,
   before the first Le Bail extraction. This changes what every Le Bail fit does.
2. Detect the stall: extracted intensity far from every reflection, or a background below
   y_obs between reflections. WP-1542's measurements say such statistics have not
   separated cases before.
3. After the fit, compare with a cheap rival fit (a Gaussian start, or Pawley) and flag or
   take the clearly lower χ². A lower χ² of the same model on the same data is a better
   minimum by definition. That may make taking it Rule 1's first kind. It is not Rule 4's
   forbidden Rwp comparison, which judges a correction across two models. Say so in the
   brief and let a blind review test it.

**Kinds and tiers.** Option 1 is a new default, so it needs Rule 4's test for one, a named
dissenter or none, and the maintainer's decision. Option 3's "clearly" is a new threshold
(tier 3) unless it is stated as a χ² test with a cited level. Every threshold takes an
`_audit` row.

**Seams.** `refine.py`: the Le Bail pass loop and `_lebail_stop_diagnostic` (WP-1323,
`LEBAIL_CONVERGED_REL`); `CompiledModel.lebail_update` (`model/forward.py`). `usable` is
`RefinementResult.usable` (`schemas/results.py`): converged and no error-level diagnostic.
The request puts changing that meaning for imprecise fits at the right minimum out of
scope, and so does this WP. Existing tests: `tests/test_lebail_alternation.py`,
`tests/test_lebail_background_hump.py`, `tests/test_lebail_cycles.py`.

## Non-goals

- What `usable` means for a fit that is imprecise but at the right minimum.
- SKILL.md §1's seeding rule. It may change too, but the reporter's A2 start is not the
  skill's, so a skill change cannot replace the fix. Route a skill edit through WP-2008.
- Pawley's behaviour: it reached the reference from every start measured here.

## Tasks

- [x] Reproduce on a synthetic fixture the tree can hold: narrow lines on a pedestal and a
      held blank, Le Bail from a Lorentzian-heavy start and from a held profile. Record
      Rwp per pass, the background at each pass, and the extracted intensity where no
      reflection lies. *`tests/test_lebail_false_minimum.py`; the lines had to be broad
      and Lorentzian-rich, as on the reporter's pattern, before it reproduced (2026-12-09
      entry).*
- [x] Trace the mechanism: confirm or refute the reporter's hypothesis on the fixture.
      *Confirmed (2026-12-09 entry): the tails take the pedestal. Far from every
      reflection the excess is 1 % of the background.*
- [x] Measure options 1 and 3 on the fixture and on the reporter's A1 and A2, run
      locally: Rwp against A0, the extra cost in fit time, and every golden that moves.
      *Measured 2026-12-09, all but the goldens, which need the built option. Ruled D
      builds neither, so no golden moves.*
- [x] Bring the choice to the maintainer: a decision brief on options 1-3 and doing
      nothing (2062 moves the default to Pawley), with how it sits beside WP-1542's Q1
      ruling. Record the ruling here. *Ruled 2026-12-11: D (2026-12-11 entry).*
- [x] Build the ruled option: the skill (through WP-2008's caps) and the manual steer a
      user with Lorentzian-rich lab data to Pawley. No Le Bail code changes. Decide the
      two strict-`xfail` goal tests, which no fix will now flip. *SKILL.md §2 and the
      manual's § Le Bail passes; the goal tests became the two Pawley tests (2026-12-13
      entry).*
- [x] Regression tests on the synthetic fixture, with obs/calc/diff PNGs to
      `tests/output/`. *Pawley from the skill start and from a held profile, fast tier,
      `lebail_false_minimum_pawley_*.png`.*
- [x] Run the reporter's harness locally: `pytest -m "today or falseminimum" -rxX` shows
      A1 and A2 as XPASS and `today` still passing; record the numbers. *Superseded by
      ruling D: A1 and A2 stay XFAIL. 2026-12-13, macOS arm64, this tree's `[dev]`
      venv: 7 passed, 2 xfailed, as filed.*
- [x] Skill: the diagnostic's row in `references/diagnostics.md` if one is added, or
      "none" and why. *None: no diagnostic is added, and `LEBAIL_ALTERNATION_STOPPED`'s
      row already says to fit Pawley.*

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_lebail_alternation.py tests/test_lebail_background_hump.py tests/test_lebail_false_minimum.py -q
.venv/bin/python -m ruff check src tests examples
```

Plus the reporter's harness, run locally: A1's Rwp ≤ 1.10 × A0's and A2's ≤ 1.05 × A0's,
or each `usable == False`.

## References

- WP-1323 (the Le Bail stop rule), WP-1542 (a background left at its seed; Q1 and Q2
  rulings of 2026-11-03), WP-2062 (Pawley as the structure-free default).
- Le Bail, A., Duroy, H. & Fourquet, J. L. (1988). *Mat. Res. Bull.* 23, 447-452.
- The outside request of 2026-12-08, held locally (see Context).

## Handover log

- **2026-12-13** — The ruled option is built, and the WP closes. An agent reading the
  skill, or a person reading the manual, is now told to fit a structure-free pattern by
  Pawley, and the manual shows why: on lab data with broad Lorentzian peaks, a Le Bail fit
  can stop far from its minimum and still call itself usable. Le Bail itself is unchanged.
  The figures the manual quotes are held by tests on the synthetic fixture, Le Bail's stall
  and Pawley's escape alike. The reporter's own A1 and A2 stay failing, so the answer to
  the lab names Pawley. PR #2207.

  *Done.* SKILL.md §2's Pawley paragraph gains two sentences: prefer Pawley to Le Bail, and
  the trap, sourced to the lab's NIST SRM 660c pattern (body 16 686 → 16 847 B of its
  17 000 B budget; the unsourced-claims count unchanged). The manual's
  `reference/refinement.md` § Le Bail passes gains a paragraph and a three-row table on the
  stall and a line to use `mode="pawley"`; `start/first-fit.md` points there. In
  `tests/test_lebail_false_minimum.py` the two strict-`xfail` goal tests and their slow
  reference fit are gone. In their place: Pawley from the skill's start and from a held
  profile, each against Pawley's own Gaussian start (bars 1.10 and 1.05), and one Le Bail
  test that the stall persists with `usable` True (bars 10× and 3×). All fast tier.
  PNGs: `tests/output/lebail_false_minimum_{pawley,lebail}_*.png`; the Pawley fits draw a
  flat difference curve. WP-2062's `### Inherited` names the two new texts for its
  rewording.

  *Measured* (macOS arm64, `[dev]`, 2026-12-13, Rwp over the same mode's Gaussian start):
  Le Bail 34.2× and 7.17×, Pawley 0.993× and 0.998×, each Pawley fit about 0.1 s. Pawley's
  reference Rwp is 0.00463 against the true model's 0.00453. The test file runs in 6-26 s
  serially on a shared machine; the "about 50 s" the old docstring gave is gone with the
  slow tests. Reporter's harness (`today or falseminimum`): 7 passed, 2 xfailed, as filed.
  Fast suite on main merged in (`[dev]`, macOS arm64, other runners active, 9.5 min):
  17896 passed, 548 skipped, 31 xfailed, 4 failed. The four were this branch's: the
  skill's new "660c" needed a `NOT_CLAIMS` row in `test_skill_claims.py`, and the two
  committed skill copies needed `rietx skill --install . --copy`. After both, those four
  files plus the skill, docs-consistency and fixture tests: 313 passed, 1 skipped. The
  branch adds three fast tests (4.3 s together in that run); the two removed goal tests
  were `slow`.

  *Settled by Claude* (Le Bail calls are Claude's since 2026-12-12; the steer itself rests
  on ruling D and Rule 5's *Structure-free fitting*). A blind `decision-check` ran on all
  three.
  1. The goal tests' fate. Options: delete; record the stall plus Pawley regressions;
     keep `xfail`; Pawley regressions only. The checker picked Pawley-only, on the manual
     page's convention (its other measured Le Bail table has no pinning test) and on the
     cost of "about 50 s" of slow fits. `/code-review` then found the stall the docs quote
     had no test, and measured the Le Bail fits at under a second each, so the cost premise
     was stale. Settled by Claude under that measurement and the manual's own claim that
     the test file holds the figures: the stall is recorded by a fast test, beside the
     Pawley regressions.
  2. Where the skill steer goes: SKILL.md §2's Pawley paragraph, the place a
     structure-free mode is chosen. A `surprises.md` row is read too late, and doing
     nothing leaves the default single pass, which emits no diagnostic, unsteered. The
     checker agreed, and caught that "SRM 660c" alone does not match the source regex;
     "NIST SRM 660c" does.
  3. The diagnostics-row task: none, since no diagnostic is added and
     `LEBAIL_ALTERNATION_STOPPED`'s row already says to fit Pawley. The checker agreed.

  *Review* (`/code-review high --fix`, six findings). Fixed: the stall's missing test
  (call 1); the manual's table lead-in gave Pawley passes; the harness count named no
  platform; the acceptance command now runs the fixture file. Left to this entry: the
  stale status and the missing entry. Declined: that the skill sentence breaks Rule 3. Its
  source is an outside lab's measured pattern, and the direction is Rule 5's.

  *Generality* (the `generality-review` judge, 2026-12-13). Its verdicts and evidence,
  shortened by the author where marked; nothing in a verdict is changed.

  **1. SKILL.md §2, Pawley paragraph.** **Verdict: holds.** The case for the steer is stronger. Three things support it: the maintainer's ruling D (2026-12-11), the ruled direction of DESIGN-RULES Rule 5 ("Pawley is the structure-free method rietx leads with"), and the default of TOPAS and BGMN. The trap was measured on an outside lab's real pattern and reproduced synthetically, with its mechanism traced. The case against is real but has no measurement behind it. No measured case shows Le Bail doing better.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides that the caller did not ask for | "Where the skill steer goes: SKILL.md §2's Pawley paragraph, the place a structure-free mode is chosen" (handover call 2) | Nothing in code decides. `mode` stays an explicit argument, and its default is `rietveld`. Every agent reads SKILL.md whole, so the steer sets which structure-free mode an agent picks. The second sentence states a trap: `usable` can be True on a fit 6-9× above the minimum. | Stated correctly |
  | 2. Kind of ambiguity | **none given** as a kind | The trap is a measured fact. The choice of method is not Rule 1's first kind, because practice divides (row 3). The line is advice, not an action, and the caller still names the mode, so the unanimity gate does not bind it. Skill prose is outside what the audit table can see. | none given; harmless here because nothing is automated |
  | 3. Case against acting | "Declined: that the skill sentence breaks Rule 3" (handover, Review) | Dissenters by default steer, from `docs/practice.md` § Structure-free fitting: FullProf offers Le Bail only; RIETAN-FP steers Le Bail first; MAUD's help says Le Bail first, then Pawley; GSAS-II defaults to neither. Le Bail (2005) says two round robins could not show either method better; Kariuki et al. (1999) found it faster for testing many cell hypotheses. WP-2368 measured Pawley's background falling on crowded synthetic patterns, high-angle intensities +240 % to +5607 % of truth with `usable` True. The unconditional "Prefer" sends an agent into that regime. Le Bail on those crowded cases: not measured. | Real but weak: no measured case where Le Bail does better |
  | 4. Case for acting | "D, steer to Pawley" (2026-12-11 entry) | On the reporter's pattern A1 and A2 reach 6.0× and 9.0× at 8 passes; A2 stops at a fixed point of 3.4× after 100 passes. On the fixture at the default single pass, 34× and 38×, and no diagnostic fires. An emulation of practice's once-per-cycle extraction still stalls on the real pattern. The stall belongs to the method. | Strong |
  | 5. Tier and source | **none given** (no row) | Tier 2. TOPAS defaults to Pawley (Technical Reference v5 §8, p.84, per practice.md); BGMN's structure-free mode is Pawley-type. The dissenters in row 3 leave it at tier 2. Rule 5 is a second ground. | Tier 2, supported |
  | 6. Families and reference | "(a lab NIST SRM 660c pattern)" | One real family (one Cu Kα area-detector flat-plate instrument) and one synthetic fixture (development data). The row claims existence ("can stop"), and one reproducible case plus the traced mechanism is enough for that. "NIST" names the specimen, not a source for the practice; TOPAS's default could be named. | Adequate for "can"; the source token is weak |
  | 7. Field or code that says it fired | "None: no diagnostic is added" (WP task list) | The advice fires nothing. `LEBAIL_ALTERNATION_STOPPED` fires only when `lebail_passes` > 1, as `info` at a fixed point. At the default single pass nothing fires. | No package-side record of the trap; ruling D accepts that |

  What would change the verdict: a measurement on the same data where Le Bail gives a lower χ² or a more accurate answer than Pawley. One candidate is WP-2368's crowded patterns run under `mode="lebail"`.

  **2. Manual, § Le Bail passes and the first-fit pointer.** **Verdict: holds.** Its scope matches the ruling's own text, and every figure it quotes is held by a test. One gap: the table leaves out the default single pass, which is the silent case. (Rows 1, 2, 4-7 as item 1; the conditional scope matches ruling D. Row 3: the table quotes eight passes only; at the default `lebail_passes = 1` the fixture reaches 34× and 38× and no code fires.)

  **3. Test bars.** **Verdict: holds.** None of the bars belongs in the audit table. The Le Bail test is Rule 2's `characterisation` tier; the Pawley tests verify a claim the manual makes against rietx's own output. One weakness: the Pawley claim is checked against another Pawley start, not against the fixture's known truth (measured 0.00463 against the true model's 0.00453, not asserted).

  *Author's answers.* Item 1's crowding point is filed in WP-2368's `### Inherited`, where the crowded fixtures are. Item 2's gap is answered by the paragraph's first sentences, which say the stall needs no warning to happen; the single-pass figures stay in the 2026-12-09 entry. Item 3's weakness is left: the reference sits 2 % above the true model's Rwp, measured once here.

  *Gotchas.* The Goal and the Acceptance's harness clause still state the Le Bail goal the
  ruling gave up. They stay as filed, the record of what was asked.

  *Next.* None for this WP. WP-2062 rewords the two texts when Pawley becomes the
  structure-free default.

- **2026-12-11** — **Ruled D by the maintainer: "D, steer to Pawley".** Le Bail keeps the
  established programs' behaviour and gets no rival fit or warm-up. The docs send a user
  with Lorentzian-rich lab data to Pawley, which reached the reference from every start.
  The brief was re-presented first, because the 2026-12-09 brief missed Rule 5's
  *Structure-free fitting* clause (ruled 2026-11-27): Le Bail follows the established
  programs' practice, and every surveyed program re-extracts once per least-squares cycle.

  *Measured before the ruling* (macOS arm64, `[dev]`, one run each, Rwp over the
  Gaussian start's). Practice's schedule, emulated with existing settings (every stage at
  `max_iter` 1 or 3, up to 300 or 100 passes):

  | Run | Today, 8 passes | One iteration a pass | Three a pass |
  |---|---|---|---|
  | Fixture, skill start | 34× | 1.00× | 1.00× |
  | Fixture, profile held | 7.2× | 1.02× | 1.02× |
  | Reporter's A1 | 6.0× | 5.8× | 6.0× |
  | Reporter's A2 | 9.0× (3.5× at 100 passes) | 3.5× | 3.5× |

  So on real data the stall is a fixed point of the method, which the 2026-11-29 record
  in WP-2316 names as practice's target too. Running GSAS-II on the fixture was not done.
  On the reporter's pattern with the cell freed, the stalled fits' cell errors against
  the certificate stay inside the reporter's own TOPAS figure (values kept with the data,
  which are not for redistribution). The cell barely suffers. The widths and the
  extracted intensities carry the error. Probes are outside the tree with the data.

  *Next.* The steer in the skill and manual. Then the goal tests: they stay strict
  `xfail` only while a fix could flip them, so they become a record of the stall or go.
  The reporter's A1 and A2 will stay XFAIL, and the answer to the lab names Pawley.

- **2026-12-09** — The stall now reproduces on synthetic data in the tree, and its
  cause is traced. A Le Bail fit whose background starts low hands the missing counts to
  the reflections at its first extraction. Broad Lorentzian tails let the reflections hold
  them. The alternation then raises the background slowly, and on the reporter's pattern
  it stops short for good. Two fixes reach the reference on both the fixture and the
  reporter's pattern. Both change what every Le Bail fit does, so the choice goes to the
  maintainer (brief below). No fix is built. Draft PR #2145 carries the fixture.

  *Done.* `tests/test_lebail_false_minimum.py`: a LaB₆-like pattern, Cu Kα₁,₂, 25-122°
  at 0.095°, broad lines (U 0.01, W 0.03, Y 0.25), tallest peak seven times the median
  background, a blank held at 1/6 under 10 Chebyshev terms, the constant seeded at the
  5th percentile. The reporter's plan and eight passes. Two goal tests are strict
  `xfail`. Two passing tests pin the mechanism. PNGs go to
  `tests/output/lebail_false_minimum_*.png`. In them the skill-start fit draws every
  low-angle peak as a broad Lorentzian hump over a background far below the data. The
  held fit overdraws the first peak of its 95-122° zoom.

  *Measured* (macOS arm64, `[dev]`, Rwp over the Gaussian start's; times are walls on a
  machine shared with other runners):

  | Run | Fixture | Reporter's pattern |
  |---|---|---|
  | A1, skill start, 8 passes | 34× | 6.0× |
  | A2, held widths, 8 passes | 7.2× | 9.0× |
  | A2, 100 passes | 1.02× | 3.4× (a fixed point) |
  | A2 on a Gaussian truth of the same width | 1.00× | — |
  | A1 / A2, Gaussian stand-in background first | 1.00× / 1.04× | 1.00× / 1.03× |
  | A1 / A2, Pawley background first | 1.00× / 0.95× | 1.15× / 0.99× |
  | A1 / A2 at one pass (the default), baseline | 34× / 38× | not run |
  | A1 / A2 at one pass, stand-in first | 2.4× / 1.7× | not run |

  The stand-in is one Le Bail run of the first stage at a pure Gaussian of the measured
  peak width (W = H², U = V = X = Y = 0), whose background becomes the real fit's start.
  The Pawley route is the same first stage run as a Pawley fit at the start widths. The
  stand-in route's wall was 1.4-3.4 times the baseline's, mostly because the baseline A1
  quits at pass 2 or 3 and the good route runs all eight. The Pawley route was 0.3-3.5
  times. The reporter's harness on this tree: `today` 7 passed, A1 and A2 XFAIL, as filed.
  Fast suite (`[dev]`, macOS arm64, other runners active): 17562 passed, 497 skipped, 31
  xfailed, 10.8 min. The two fast tests added here took 1.5 s together.

  *The trace.* After pass 1 of the held fit the background is 9 % low on average and the
  reflections carry 1.9 times the true Bragg counts. The excess spreads along the tails in
  proportion. Far from every reflection the fitted Bragg curve is 1.8 times the true one,
  but that is 1.0 % of the background, against the truth's 0.5 % and the reference fit's
  0.4 %. Almost all the excess sits under the peaks. Each pass closes a third to a half of the background's gap, and the fixture
  reaches the truth after about 32 passes. On the reporter's pattern the passes slow to a
  stop at 3.4 times the reference. On a Gaussian truth of the same width the held fit
  reaches the reference within eight passes, so the tails are what let the reflections
  take the pedestal.
  At the default single pass the bad fits carry no alternation diagnostic at all, since
  `LEBAIL_ALTERNATION_STOPPED` is written only when `lebail_passes` is above 1.

  *For the maintainer: how should a Le Bail fit reach the right minimum from a poor
  start?* Sent to you because both working fixes change what every Le Bail fit does.

  Why it matters. Le Bail sets each reflection's intensity by sharing out the observed
  counts above the background, then refines the background and widths with those
  intensities held, and repeats. If the background starts low, the first share-out gives
  the reflections counts that belong to the background. Broad Lorentzian peaks can hold
  them without looking wrong in their tails. The background then has little left to fit
  and rises slowly. A user who starts from the skill's width rule, or who holds a profile
  calibrated on a standard (the documented route), gets a fit six to nine times worse than
  a Gaussian start reaches, with `usable` True. The plot shows it plainly. Le Bail is
  leaving the default path (WP-2062), so it reaches fewer fits each month. Moderate.

  Aim. The answer a caller gets from a documented start is the minimum, or it says it is
  not. That serves a user fitting a lab pattern with Lorentzian peaks, and an agent that
  reads `usable` before the plot.

  Options. Dropped: the reporter's option 2, a detector. WP-1542's Q1 ruling refused a
  finding on a low background without a statistic that separates the cases on real
  patterns. Of the reporter's two statistics, intensity far from every reflection is
  1.0 % of the background on the stalled fixture fit and 0.4 % on the reference: a small
  difference on one synthetic pattern. A background below the data between reflections was not
  measured. It would reopen Q1 only if it separated stalled from converged fits on real
  patterns.
  - *A, a Gaussian stand-in first* (the reporter's option 1). Before the first
    extraction, run the first stage once at a Gaussian of the start widths' FWHM and
    start the real fit from its background. Reaches 1.00-1.04× on all four runs at eight
    passes. Every Le Bail fit's numbers move, including fits that were fine. A warm
    refit whose background is already right would have it moved and moved back. It
    costs about one extra first stage. Reversible.
  - *B, a rival fit, keeping the lower χ²* (the reporter's option 3). Run the fit as
    today and again from the stand-in background, with the caller's holds, and answer
    with the lower χ². Record which won. Reaches what A reaches, and is never worse than
    today by construction. A golden moves only where the rival wins. It roughly doubles
    every Le Bail fit's cost. Reversible.
  - *C, a Pawley background first* (the reporter's option 1 in Pawley form). Cheap, but
    misses the reporter's A1 (1.15× against the 1.10× bar), so it does not meet the
    goal.
  - *D, nothing.* WP-2062 moves structure-free fitting to Pawley, which reached the
    reference from all three starts (2026-12-08 entry). The skill row for
    `LEBAIL_ALTERNATION_STOPPED` already says to fit Pawley under its warning. But the
    default single pass says nothing, and a held calibrated profile is the documented
    route.

  Practice (from `docs/practice.md` § Structure-free fitting and recall; not run on this
  case). GSAS-II, FullProf, TOPAS and RIETAN-FP re-extract once per least-squares cycle
  and start the background from zero, a constant or the user's numbers. None runs a
  stand-in or a rival fit. Whether they stall on this pattern was not checked. WP-1542's
  Q2 ruling kept a package-chosen background start off the default for that reason (a
  dissenter is named). A is a package-chosen start, so Q2's principle weighs
  against it. B honours the caller's start and ranks two answers of one model on
  one data set by χ². The alternation already keeps its lowest-Rwp pass, so B
  extends a rule rietx has. It is not Rule 4's forbidden Rwp comparison, which judges a
  correction across two models.

  Recommendation: B, a lean. The crux is whether doubling a Le Bail fit's cost is
  worth fixing a path WP-2062 is retiring. It falls for B because the failure is
  silent and the documented routes walk into it. A loses on Q2's principle and on
  moving fits that were fine. Doing nothing would win if WP-2062 lands before any user
  meets this. Seeing GSAS-II or FullProf stall the same way on the fixture would not flip
  the pick. It would make D easier to defend.

  *Settled for the maintainer.* The reporter's option 2 is dropped from the brief under
  WP-1542's Q1 ruling, settled by Claude under that ruling. The goal tests land now as
  strict `xfail` and do not pin today's bad numbers, so the fix flips them without
  rewriting them (settled by Claude under convention: fifteen test files use the form).
  A blind `decision-check` agreed with both. It corrected the first call's grounds: the
  measurement covers only one of the reporter's two statistics, so Q1 carries the call
  alone, and the dropped line now says so. It also asked for `raises=AssertionError` on
  the strict marks, so a crash cannot pass as the expected failure. Both adopted.

  *Review* (`/code-review high --fix`, six findings). Fixed: the claim that no excess
  lands away from the reflections (the mechanism test now asserts the 1.8× there, and the
  trace above is corrected); dispersion declared in the fixture; the peak picker given each
  pattern's own profile; the Gaussian claim softened to the eight passes the test runs.
  The goal tests and their reference fit (about 50 s serially, under load) moved to
  `slow`, since only the fix can change their answer. Declined: widening the two
  mechanism bars. They sit on fits of fixed Poisson draws, so only the solver's stopping
  point moves them, and the nightly Linux run will show it if it does.

  *Next.* The ruling. Then task 5 builds it: the rival or the stand-in in
  `_fit_lebail_alternation` and the single-pass path in `refine.py`, an `_audit` row, a
  field recording which run won, the reader-output check, and the goldens re-pinned in
  the same change. Then the strict `xfail` marks come off, and the harness runs again.

- **2026-12-08** — Filed from an outside request, at the maintainer's word ("Yes, file
  A"). No open WP owns it: WP-1542, which owned a low Le Bail background, is closed, and
  WP-2316 owns the partition's cost, not its minimum. Reproduced on `2ad1d9234` (table
  above), and measured that Pawley reaches the reference from the same starts. Next: the
  synthetic fixture and the trace.
