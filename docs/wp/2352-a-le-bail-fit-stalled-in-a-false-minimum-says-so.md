# WP-2352 — a Le Bail fit stalled in a false minimum reaches the right one or says so

Milestone: unscheduled · Status: 🔄 2026-12-09 — claimed by a ghostshift runner
Track: What fires, and what stays silent
Depends on: 2062 soft (Pawley as the structure-free default shrinks who meets this)
Priority: P2 2026-12-08 — a fit six to nine times worse than the reference comes back `usable`, on two documented starts; Le Bail is leaving the default path (2062), so it is a path fewer fits run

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
      *Confirmed in part (2026-12-09 entry): the tails take the pedestal, but nothing
      lands where no reflection lies.*
- [ ] Measure options 1 and 3 on the fixture and on the reporter's A1 and A2, run
      locally: Rwp against A0, the extra cost in fit time, and every golden that moves.
- [ ] Bring the choice to the maintainer: a decision brief on options 1-3 and doing
      nothing (2062 moves the default to Pawley), with how it sits beside WP-1542's Q1
      ruling. Record the ruling here.
- [ ] Build the ruled option, its `_audit` rows, `help.py` and skill rows, and the
      reader-output check if Le Bail numbers move.
- [ ] Regression tests on the synthetic fixture, with obs/calc/diff PNGs to
      `tests/output/`.
- [ ] Run the reporter's harness locally: `pytest -m "today or falseminimum" -rxX` shows
      A1 and A2 as XPASS and `today` still passing; record the numbers.
- [ ] Skill: the diagnostic's row in `references/diagnostics.md` if one is added, or
      "none" and why.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_lebail_alternation.py tests/test_lebail_background_hump.py -q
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

- **2026-12-08** — Filed from an outside request, at the maintainer's word ("Yes, file
  A"). No open WP owns it: WP-1542, which owned a low Le Bail background, is closed, and
  WP-2316 owns the partition's cost, not its minimum. Reproduced on `2ad1d9234` (table
  above), and measured that Pawley reaches the reference from the same starts. Next: the
  synthetic fixture and the trace.
