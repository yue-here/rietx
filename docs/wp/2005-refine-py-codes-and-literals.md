# WP-2005 — `refine.py`'s codes and its inline literals

Milestone: generality · Status: 🔄 2027-01-01 — #1830's part is done: the stop message prints every pass's Rwp and no field is added; 2026-12-23: rulings dated, 6 codes removed here and 2 by PR #2312, 4 to info; 2026-12-24: 6 more removed, 13 names left, 4 of them codes, listed in the handover entries
Track: The audits
Depends on: 2002
Priority: P3 2026-10-23 — 2002 closed, its last item touching no code here; codes, not actions; a verdict here is a flag the caller reads, and the workaround is to read past it

## Goal

Each of the 61 diagnostic codes raised in `src/rietx/refine.py` is in the audit table with
a tier, and each inline literal that gates one (about 30) is either a named constant in the
table or recorded as tier 1. A tier-3 verdict that fails either ground is demoted: its
`level` drops to `info`, or, where the threshold was its trigger, the code becomes an
`info` record with no threshold (the record § Demotion).

## Context

The rule is `../milestones/generality.md` § The rule. 2002 owns the *actions* in this file
and lands first; this WP owns the codes, which are what an agent reads.

`refine.py` is 9 587 lines and raises 61 codes (`grep -o 'code="[A-Z0-9_]*"'`, 2026-10-18).
Each has an explanation in `rietx.help.DIAGNOSTIC_HELP` (WP-1985) and a `level`. The
open's count found about 30 inline numeric literals in comparisons, two named by the
second review: `< 0.7` in the flat-plate thickness test (`ABSORPTION_PLATE_THICKNESS`,
~line 6819) and `>= 2.0` further down (~line 8467). An inline literal is invisible to
2001's tripwire, which walks module-level constants, so this WP lifts each that gates a
verdict into a named constant with its value in the table, or records why it is tier 1 (a
count, a dimension, a physical limit).

*Superseded in part, 2026-11-09 (part 1, at `5ae35232c`):* `refine.py` is 12 241 lines and
raises 69 codes, so with the five below the WP covers 74. Of 34 numeric literals in the
raising functions and the same-file functions they call, 5 are thresholds, 4 of them in
`refine.py`: the two above (now ~lines 8889 and 10696), the two-FWHM edge of the low-angle
region (~10672) and the half of sin θ_min that sets `ROUGHNESS_OUTSIDE_REGIME`'s info band
(~11905). The other 29 are units, arithmetic, counts, listing caps and numerical floors.
`2005-batch/README.md` has the counts and what the walk cannot see.

**Five codes no seam names come here too**, since each is raised beside a fit rather than
in a reader or a report: `BACKGROUND_ORDER_AT_CAP` (`background/select.py`),
`BRINDLEY_OUTSIDE_REGIME` and `MICROABSORPTION_SKIPPED` (`optimize/qpa.py`),
`DECLARED_RANGE_RESTORED` and `DECLARED_RANGE_NOT_RESTORED` (`schemas/migrate.py`). The
four in `strategy/` are 2002's.

**Families.** The size-flag thresholds are calibrated on one 1 213-record archive (~line
9069): many files, one population, one family. Count by lab, instrument and material.

**What the caller reads.** Every code carries an explanation (WP-1985), and under
DESIGN.md § Rules, 3 that explanation is what teaches the reader, agent or person. 70 of
the tree's codes are not mentioned in the agent skill, and under the skill's role (the
record § Decisions) that is no defect. Whether the skill routes a code is no evidence for
its tier.

### Inherited

- **2026-12-26, from a trial on public series (branch `real-series-fixes`): `PEAK_WIDTH_LAW_MISMATCH`
  on noise picks.** An operando coin cell (Zenodo 21443806, 162 patterns over 3.5°) fires the code on
  145 of 162 patterns that are fitted well. `d2f6ca3f4f` left out picks with no width
  and `f4e1621700` made the finding say how many lines it measured. What is left is a pick on noise that has a
  width. WP-2004's clash table has the same code on 30 simulated patterns whose widths are right.

- **2026-12-24, from a trial with fresh agents: two suggestions point away from the cause.** Three
  agents with only the manual and the skill were asked to limit a copper cell edge at 3.6215 Å.
  Both cases were run again on `main` at `652a88196` (synthetic Cu, first line at 43.2°, FWHM
  0.09°, true edge 3.6250 Å).
  - *`PHASE_UNCONSTRAINED` when the starting cell is off.* Starts from 3.614 to 3.634 Å reach
    3.62500 at Rwp 0.127. Starts of 3.600, 3.612 and 3.638 Å, 0.36 % off or more, put the first
    line 0.16° or more from its peak. The scale then reads 2.5σ, the cell is held, the status is
    `converged` and Rwp is 0.438. The suggestion is to take the phase out or seed its scale off the
    floor. All three agents met this and had to find the cell themselves. Neither the message nor
    the suggestion names a start that misses the peaks. The help entry does, in its last sentence. A
    third clause in the suggestion, to check the calculated line positions against the peaks, needs
    no threshold. Telling this case from a blank frame does need one, and that is
    [2003](2003-the-chain-actions.md)'s entry of 2026-12-09.
  - *`BOUND_HIT` on a limit the caller set.* With `cell.a.max = 3.6215` the edge ends on the limit
    and Rwp is 0.418, against 0.127 without it. The suggestion reads "Widen the bound or fix the
    parameter." The first undoes what the caller asked for, and the second changes nothing. The
    fact to state is that the data pull the value past the limit, so the limit and the data
    disagree. The help entry says the data were pushing further. An Rwp comparison is no evidence here
    (`docs/rulings.md` § Triggers), and the residual cosine the code already carries is enough.
  - *Dropped:* the agents' skill said a starting cell within about 1 % is enough. This WP had
    replaced that row on `main` in `972216c6d`.
  - *Built 2026-12-24, `BOUND_HIT`, settled by Claude under `docs/rulings.md` § Delegations and not
    ruled by Yue.* The message names the limit and which way the fit would take the value. The
    suggestion says when to keep the limit, when to widen it, and for a declared peak when to remove
    it. It no longer offers "fix the parameter", which changes no value. The residual cosine stays in
    `Diagnostic.value` and leaves the sentence, because a negative number beside "higher" read as a
    contradiction. *The alternative:* also print a first-order estimate of how far past the limit the
    fit would go. It was within 1.2 % of a refit on synthetic LaB6 at three limits, and 55 % too far
    (0.0054 Å against 0.0035 Å) on synthetic Cu with its first line partly missed. The message could
    not say which case it was in, and a refit without the limit measures the distance. A blind check
    picked the same content and corrected the wording: "the fit", since restraints count too, and no
    direction for a tied value.
  - *Built 2026-12-24, `PHASE_UNCONSTRAINED`, settled by Claude on the same grounds and not ruled by
    Yue.* The suggestion now opens with a check, before it says to take the phase out: compare
    `result.ticks` with the peaks, since a wrong starting cell or zero shift reads the same as an
    absent phase. The order matters, because taking the phase out first would discard one that is
    there. Only the ordinary branch carries it. The help entry said the phase was absent or out of
    range, which ruled this case out, and it is corrected. No threshold was added. *The
    alternative:* say it in the help entry, the manual and the skill alone. A blind check picked the
    clause and its place as a clear call.
  - *Judged on stack 14, 2026-12-24* (`generality-review`): both suggestions' audit rows were weak in their
    words and are rewritten. *Open:* the judge reads the printed "If they agree, take the phase out" as
    ambiguous. It does not say whose lines are compared, and an absent phase has no peaks at its own
    lines, so a reader who compares that phase alone sees them disagree.

  PR #2268 rewrites `PHASE_UNCONSTRAINED`'s message and leaves both suggestions as they are.

- **2026-12-23, ruled by Yue: the field is named `air_scatter_chi2_share`.** Claude proposed
  keeping the name on PR #2136 and Yue answered "Go with your call". *Grounds of the proposal:*
  `air_scatter` is what rietx calls the background term, and `chi2_share` is the report's word for
  a fraction of χ². It names `RefinementResult.air_scatter_chi2_share` and the same field on
  `PatternResult`.
- **2026-12-23, from [1942](1942-a-soft-restraint-on-a-sum-across-phases.md) at its close (PR #1642):
  two pieces on declared restraints.** (1) In Le Bail and Pawley mode a declared restraint is
  dropped without a word, a phase's own rows and `Structure.restraints` alike (`model/forward.py`,
  the `"rietveld"` test before the rows are built). A dropped ratio row changes the answer, so the
  review asked for one diagnostic over the whole class. (2) `LINEAR_RESTRAINT_STALE` prints both
  occupancies to four figures, so a move under 1 in 10⁴ reads as "0.5 -> 0.5". A refined cell volume
  moves the same coefficient and is never reported. Its docstring says so without saying why that is
  small enough to ignore. *Both pieces done 2026-12-24; the cell-volume sentence is open.*
- **2026-12-20, from WP-2004 (PR #2436): the report's background-absorption threshold takes the guard's ruling.** `report.schemas.BACKGROUND_ABSORPTION_NOTABLE` is set equal to `staged.BACKGROUND_ABSORPTION_GUARD` with no factor, so it inherits the guard's tier and stays unaudited until this WP's ruling on the guard (`2005-batch/rulings.md`, the `BACKGROUND_ABSORPTION` row). It decides the report's background sentence and its `decrease_background_flexibility` suggestion, so the three-family measurement covers that use too. When the guard's row is tiered, give the report's row the same tier and evidence in the same change.
- **2026-12-20, from WP-2004 (PR #2406): the two bands under `DATA_SUPPORT_LOW` and the step band under `PATTERN_UNDERSAMPLED` are tier 2, read in McCusker et al. (1999).** `OBS_PER_PARAMETER_MIN` (3) and `_PREFERRED` (5) quote § 9 (p. 12 of the PDF), `EFFECTIVE_OBS_ALPHA` (2) quotes Altomare et al. (1995) § 2(b), and `STEPS_PER_FWHM_MIN` quotes § 2 (p. 2). So this WP's class C proposal for `DATA_SUPPORT_LOW` now has its constants tiered. The generality judge raised one case against the warning, not the numbers: `DataSupport` counts reflections only, with no restraint rows, so a heavily restrained molecular fit that is well determined below 3 per parameter still gets the warning. That is the code row's question.
- **2026-11-19, from WP-2017 groups E and F (PR #1577, Q11): `AIR_SCATTER_UNDECLARED` fired where
  declaring the term moved nothing, and its row is still `unaudited`.** The groups fitted Si SRM
  640c, cpd-1a and qarr corundum, and cpd-1c with the air term off and on. The code fired on
  every arm with the term off and on none with it on, including the shipped pick on Si SRM 640c
  and on cpd-1c, where declaring the term moved the answer 4e-6 and 0.049 esd. Its thresholds
  are owed a measurement as one of this WP's codes. **Flag:** it has the shape of
  `EXTINCTION_UNDECLARED`, a warning that a term was not declared, read off the residual,
  which the maintainer removed on 2026-11-04 (WP-1944, ruling 3: findable through the
  documentation, never detected from the residual; `342daf5ed`). Read that ruling before
  re-measuring. Routed by the maintainer's walk on #1577 (comment 6963408737), settled under the
  WP-filing rule.
- **From WP-2075 (2026-11-09, PR #1480): `RefinementResult.fit_range` exists on that branch**,
  so the `LOW_ANGLE_UNMODELLED` retext can point at it once #1480 merges. A "below" span
  (`fit_range.outside[*]`, `kind == "below"`) carries `count_share`, `level_ratio_at_cut`
  and `level_ratio_far`; `summary()` prints `fit range: … of the file's …` beside
  `excluded:`. Nothing in WP-2075 touched the code, its message or its `suggestion=` site.

- **From WP-2003 (2026-11-02, fifth session, PR #1310): every `error`-level code now drives a
  chain action.** Batch C2 question 5 landed `schemas.sequential._rejected`: a kept attempt
  that diverged *or carries any diagnostic at level `error`* escalates the series ladder and,
  still rejected after its last rung, is quarantined (seeds no successor, joins no median, makes
  no step). So each error-level code's threshold is now a trigger of a default series action,
  not only a message: `MODEL_FAR_FROM_DATA_RWP` (0.8, `refine.py:9684`, tier 3 on its own row)
  above all, which is what restored the path guide's 800 K rescue and quarantines tut05-broken's
  scan12. When this WP tiers a code's level or threshold, say in its row that lowering it to
  `warning` or moving the threshold changes what a series carries. *(Dated 2026-12-24: PR #1577 removes the
  0.8 bar. The code now fires where the fit is no better than the background alone, by Hamilton's test at
  `MODEL_FAR_FROM_DATA_ALPHA` = 0.05. Its two rows say so, and the chain action is as above.
  Later that day the code was removed; the chain asks the test itself, `schemas.sequential._passed_over`.)*
- **From WP-2037 (2026-10-24, second session, PR #1145): this WP's codes are the view's loudest, so their responses decide how quiet it gets.** Over the eight `rietx compare` standards' fits (darwin/arm64), `HIGH_CORRELATION` is 44 % of all warning rows, `FLAT_DIRECTION` takes the running total to 69 % and `FLOOR_HIT` to 87 %. On cpd-1a under `qpa`, 49 of 57 warnings still print in full, 24 of them `HIGH_CORRELATION` and 22 `FLAT_DIRECTION`, because a code still on `_audit.RESPONSE_BASELINE` stays a warning under every purpose. Giving each a response (and its `where`-derived purposes) is what quiets the view; each one given `response="warning"` adds its pair to `tests/silence.py` (`FLOOR_HIT` has one). `rx.diagnostics_summary` and `python -m tests.suite_alarms` re-measure the numbers.
- **From WP-2002 (2026-10-21, 4th session): tier 2 names seven programs.** `docs/milestones/generality.md` § The rule's tier 2 now reads "by default in an established Rietveld program": GSAS-II, FullProf, TOPAS, RIETAN-FP, BGMN, MAUD and EasyDiffraction, the list rietx-bench runs (the maintainer's instruction). A row resting on a program default names the programs it checked and what each does; a program doing otherwise by default is a dissenter, one without the feature is neither. What each does on peak windows, staging, roughness starts, width limits, dispersion, solver, mode and background seed is in `docs/practice.md`; where each program's manual or source sits is in the maintainer's memory (`foreign-code-sources-on-disk`), and rietx-bench's `tools/` holds BGMN, MAUD, RIETAN-FP and EasyDiffraction's environment beside GSAS-II and FullProf.
- **From WP-2002 (2026-10-20, PR #1050): `OCCUPANCY_ABOVE_ONE` is new** (`refine._occupancy_flag_diagnostics`, a warning when a refined occupancy exceeds 1, from the B9 ruling). With no significance gate it fires on counting noise about half the time on a freely refined full site (synthetic LaB6, 1.032 ± 0.025). Whether to gate it is with the maintainer; the message quotes the distance above 1 in esds.
- **From WP-2002 (2026-10-20, PR #1050): `HUMP_MIN_WIDTH_MULT` is a diagnostic threshold** (it gates `HUMP_TOO_NARROW`; it also floors a hump's width in the extinction screen, `indexing/extinction.py:737`), so it belongs with the other diagnostic-only constants handed here (B13). The suggestions of `SIZE_UNUSUALLY_SMALL` and `STRAIN_UNUSUALLY_LARGE` said a finite `Parameter.max` silences them; neither reads `max`, and both now say the flag changes nothing in the fit.
- **From WP-2002 (2026-10-19, PR #1050).** 2002's batch class B13 proposes handing 34 constants to this WP, pending the maintainer's ruling. Each is the threshold of a code raised in `refine.py` and gates no action. The list with each code is `2002-batch/batch.md` § The B13 hand-off table, and each row's provenance is in `2002-batch/inventory.json`. If WPs 2005-2007 are cancelled at the gate after 2004, these rows need another home.

- 2026-10-31, from the issue triage (issue #1215): `AIR_SCATTER_UNDECLARED`
  fires on clean data whose background is too stiff at the low edge. On a
  synthetic rutile Bragg–Brentano family (Cu Kα1 + Kα2, rietx's own forward
  model, no air scatter in the truth) it fires on 20/20 clean patterns under
  `auto_background`'s P-spline and on 0/20 under the truth's own 4-term
  Chebyshev: the 1/(2θ) column removes χ² because the spline cannot follow the
  low edge (#833's comment, WP-1931). The issue proposes a message that names
  the measurement ("a 1/(2θ)-shaped low-edge residual removes X % of χ²") and
  lists a background too stiff at the edge beside air scatter, and applies the
  unanimity test to the suggestion: a refiner whose spline is stiff at the
  edge would not declare air scatter. Checked against the tree at d87c8cc91:
  the code is raised at `refine.py:9715`; `AIR_SCATTER_UNDECLARED` and
  `AIR_SCATTER_UNDECLARED.suggestion` are both untiered in `_audit.ROWS`
  (lines 547, 4067) and on the baselines (4354-4355); its two constants
  `AIR_SCATTER_UNDECLARED_FRACTION` 0.005 and `_SCORE` 25.0 are rows
  2867-2868. The 20/20 count is the issue's, not re-run here. This bears on
  the code's tier and its suggestion row when this WP tiers it.

- 2026-10-31, from the issue triage (issue #1219): `LOW_ANGLE_UNMODELLED`'s
  suggestion has a dissenter and erases its own evidence. Shown a low-angle
  excess, competent refiners act three ways (model air scatter; cut a
  beam-stop tail; model and keep a real diffuse component), and the help entry
  already says the package does not choose between them. On a synthetic family
  with a planted low-angle rise (cubic perovskite capillary, rise 20× the mean
  background at 5°, 3° decay), the code fired on 12/12 fits cut at 9-16° and
  suggested "Raise the pattern's lower limit to 22.6°"; cut at 22°, it fell
  silent on 3/3, χ²_red read 0.98-1.00, and 42 % of the file's counts lay
  below the cut with nothing reporting it. WP-1517's row 6 records the same
  steer from an agent round: the agent cut past a strong line and nothing said
  so. The issue proposes keeping the statistic and message, dropping the
  `suggestion=`, adding the signed residual over the first 1°, and pointing at
  a new `result.fit_range` (the new WP); the help entry loses its "Raise the
  lower limit … or add the air-scatter term" sentence the same way. Checked
  against the tree at d87c8cc91: the suggestion is built at `refine.py` ~9636
  as quoted; `LOW_ANGLE_UNMODELLED` (`_audit.py:739`) and
  `LOW_ANGLE_UNMODELLED.suggestion` (4171) are untiered; the help text at
  `help.py` ~3037 carries the "Raise the lower limit" sentence. The 12/12 and
  3/3 counts are the issue's, not re-run here. The retext is a `suggestion=`
  site, so it goes in this WP's batch to the maintainer.
- **2026-11-25, from the issue triage (issue #1830): the Le Bail stop record should state the
  rise it rejected.** On a real neutron pattern Mike's second Le Bail pass raised Rwp from
  28.6 % to 45.2 %. Pass 1 was kept and `usable` stayed True, under the same
  `LEBAIL_ALTERNATION_STOPPED` warning a 0.004-point rise gets. He offers three options: an
  error past a ratio, the rise as a number a caller can threshold, or no change. Checked
  against the tree at `21c574dc6`: `refine._lebail_stop_diagnostic` makes a non-monotone stop
  a `warning` with `value` = the kept pass's Rwp, and the per-pass Rwp only in the message.
  `2005-batch/rulings.md` already settles this code as one `info` record naming why the passes
  stopped (2026-11-22, checked blind). **Decided 2026-11-25** (settled by Claude under the
  maintainer's rulings of 2026-11-03 and 2026-11-16, "a field, and the caller decides", and
  WP-2003 C1's sibling, where a series Rwp fence acts by no default and its ratio rides on
  `SeriesEntry.rwp_over_median`): the error threshold is declined, because its evidence is an
  Rwp comparison. When this WP writes the `info` record, the record carries the rejected
  pass's Rwp beside the kept one's as numbers, so a caller who wants Mike's gate writes it.
  The kept pass is still the best one the alternation visited. If issue #1828 retires Le Bail
  as a user mode (WP-2062), this applies wherever the alternation stays.

## Non-goals

- The holds, releases, seeds and bound tests: 2002.
- Codes raised elsewhere: `report/` 2004; `io/`, `crystallography/`, `gui/` 2006;
  `indexing/` 2007; `sequential.py` and `multi.py` 2003; `strategy/` 2002. The five
  named above are the whole remainder.
- Rewriting an explanation's text (1985's voice stays); only `level`, the threshold and
  whether the code exists.

## Tasks

- [x] Inventory: the 61 codes with raise site, `level`, the threshold or condition, the
      explanation's claim, the kind of ambiguity its verdict has (DESIGN.md § Rules, 1),
      and how many tests touch it. 74 codes on 2026-11-09: `2005-batch/inventory.json`.
- [x] The inline literals: each lifted to a named constant (table row with value) or
      recorded tier 1 with the reason. The 29 tier-1 literals are recorded with their
      reasons in `2005-batch/judgements.json`; the 4 thresholds in `refine.py` wait for
      their tiers, since a new constant enters the table tiered. The fifth threshold
      refuses a Chebyshev scan in `background/select.py` and gates no code, so it stays.
      *2026-11-17:* 32 tier-1 literals now (three new counts in `_owner_words`). Each of
      the 4 thresholds waits on its code's ruling in `2005-batch/batch.md`, since a code
      that goes takes its literal with it.
      *2026-12-09:* the `0.7` went with `ABSORPTION_PLATE_THICKNESS`. Left: the 2σ channel
      test and the two-FWHM edge go with `LOW_ANGLE_UNMODELLED`'s removal, and the half of
      sin θ_min becomes `ROUGHNESS_PAST_TURNOVER`'s line in the split.
      *2026-12-24:* all four are settled. The 2σ test went with `LOW_ANGLE_UNMODELLED`
      (`692a0a61d`), the edge is the audited constant `LOW_ANGLE_EDGE_FWHM` (`f8411a04c`), and
      the half of sin θ_min gates `ROUGHNESS_PAST_TURNOVER`, a tier-1 row (`dcd179cc3`).
- [ ] Tier each code per part, with evidence and families. *2026-11-17:* 44 of 75 tiered
      (33 this session); the other 31 need a ruling (`2005-batch/batch.md`).
      *2026-12-09:* of the 75, 6 removed and 51 of the other 69 tiered; 18 left, each
      itemised in the handover entry.
- [x] The batch to the maintainer; rulings dated into the table. *2026-11-17:* written,
      `2005-batch/batch.md`; no ruling yet. *2026-12-09:* all 31 ruled (`2005-batch/rulings.md`,
      Mike's of 2026-11-25 added); each landed row carries its ruling's date, and the three
      magnetic rows carry Mike's while they wait for his removal PR.
- [ ] Approved demotions: `level` to `info`, or, where the threshold was the trigger, the
      code replaced by an `info` record with no threshold that states the number (the
      record § Demotion); the explanation's observation sentence updated where the verdict
      went; the release notes staged for every removed or renamed code.
      *2026-12-09:* 6 removed and 4 to `info` (`2136.code-to-check.md`); the splits, the two
      fields and the measure-first rows are itemised in the handover entry.
- [x] Goldens re-pinned only if no further from reference (a code change moves no number;
      a lifted literal must not either, pinned by a bit-identity check before and after).
      *2026-12-09:* no golden moved; the SRM 660c probe is bit-identical before and after.
- [ ] Tests; the fast count moved by exactly the tests added.
- [x] Skill: none here. A code that keeps a verdict is explained by its
      `DIAGNOSTIC_HELP` entry (DESIGN.md § Rules, 3). List each skill row that names a
      demoted code, for 2008 (the record § Decisions, the skill's role).

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_audit_table.py tests/test_help.py -q
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- `docs/milestones/generality.md`; WP-1985; WP-1076 (a declared name is a claim).

## Handover log

- **2027-01-01, later** — #1830's part is closed with no new field (ghostshift runner, branch `issue1552-lebail-clip`). The stop message already
  prints every pass's Rwp, the rejected one included, and `value` holds the kept one. Settled by Claude under the maintainer's 2026-12-12 delegation on Le Bail,
  in place of the 2026-11-25 wording "as numbers". A public field for one caller's gate is not worth its name. The entry below asked the maintainer for that
  name, and nothing waits on them now. #1830 itself is still open on GitHub.

- **2027-01-01** — #1830's record, read again on branch `issue1552-lebail-clip` (ghostshift runner). No code changed. A person who reads
  the Le Bail stop message sees every pass's Rwp, the rejected one included. A program still cannot read the rejected one without
  parsing that text.

  *Checked.* `refine._lebail_stop_diagnostic` prints "Rwp % per pass: 28.600, 45.200" and puts the kept pass's Rwp in `value`.
  `Diagnostic` has one number, and no result field or history note holds the other. The decision of 2026-11-25 asks for both "as numbers", so the
  message alone does not meet it. Meeting it needs a new public field, and a new public name is the maintainer's.

  *Next.* The maintainer names the field or says the message is enough. A list of every pass's Rwp on the result would serve both.

- **2026-12-26, names** — Yue, on the new names: "looks reasonable but double check for agent ambiguity first". Three fresh agents read the names alone, and Claude
  chose these replacements from what they misread. No release had the old ones, so nothing migrates. Entries below keep them.
  - `RESTRAINTS_NOT_APPLIED` is now `RESTRAINTS_NOT_APPLIED_OUTSIDE_RIETVELD`.
  - `RESTRAINT_ON_REFINED_PATH_NOT_APPLIED` is now `RESTRAINED_PATH_REFINED_OUTSIDE_RIETVELD`.
- **2026-12-26, R_Bragg is ruled** — Yue: "yes", to "Should R_Bragg skip a reflection whose peak was hardly fitted?". He was told that
  the half FWHM is our own number, that NAC goes from 5.7 to 3.6 %, that R_F follows it and that no fit changes.

- **2026-12-25 (hunt 4)** — R_Bragg and R_F leave out a reflection of which only a tail was fitted (ghostshift runner, branch
  `hunt4-fixes-1225`). A perfect simulated NaCl read R_B 0.10 whole and 0.45 with its (420) peak excluded, since the tail's
  noise was divided by the tail's small share. `statistics.primary_line_measured` keeps a reflection where a fitted channel lies
  within half a FWHM of its primary line, the Fourier maps' rule, moved from `solve/fourier.py`. Joint fits, the CIF, the series table and
  the GUI read the same field.
  *Measured, before → after (reflections):* 11-BM NAC 0.0569 (129) → 0.0359 (121), 11-BM LaB6 0.0417 (148) → 0.0343 (146), fluorapatite
  0.0512 (329) → 0.0492 (325), round-robin corundum 0.0443 (64) → 0.0440 (63); SRM 660c, zincite, fluorite, brucite and NAC's
  CaF2 do not move. No test pinned a value that moved.
  *The cut-off, R_B at half, one and three FWHM:* NAC 0.036 at each, fluorapatite 0.049 at each, corundum 0.044, 0.043, 0.042, SRM 660c
  0.034, 0.029, 0.029. One and three halve SRM 660c's list, which is measured in segments. That shows the half matters little. It does
  not validate it.
  *Provisionally settled by Claude* under Rule 5 *Convention* and the 2026-11-22 delegation. The blind check settled it too. The
  generality review found the action sound and **sends it to Yue**, since a default moves a quoted number and the half FWHM carries no
  approval of his. (Approved 2026-12-26, the entry above.) Alternatives: the centre inside a fitted channel (no number of ours), or a count of the reflections left out. GSAS-II keeps a reflection with one fitted point, RIETAN-FP drops one whose profile passes the end, and FullProf's
  is opt-in (`docs/practice.md`). The entry below declined the same half for a Le Bail table's row: a blank there takes a
  number from its reader, and here it takes a noise term from a sum.

- **2026-12-25** — A Le Bail line the data cover in part (ghostshift runner, branch `partly-covered-1225`, on stack 14). Settled by
  Claude: the number stays, and the export page and `ReflectionRow` say how poor it can be. The record, with the sweep, is in
  `2005-batch/rulings.md`.
  *Why 5943 for 1067:* the partition already divides by the share of the line on fitted points, and it settles. Without noise it
  returns the whole pattern's intensity to 1 %, down to 0.03 % of a line (`tests/test_pawley.py` holds it on an isolated one). The
  counting noise is divided by the same share.
  *Turned down here:* leaving the cell empty where no line has a fitted point within half a FWHM of its centre. The blind check
  preferred it. It is a limit of rietx's own on what a reader is shown, so it waits for the maintainer.

- **2026-12-24** — A dropped restraint is named, and a message that a value moved prints two numbers that differ (ghostshift
  runner, branch `messages-1224`). Both settled by Claude with a blind check.
  *The dropped rows:* one finding a fit for the class, a phase's rows and `Structure.restraints` alike, in single, joint and
  mixed fits. It is `RESTRAINTS_NOT_APPLIED` (`info`) while no dropped row names a parameter the fit moved, and
  `RESTRAINT_ON_REFINED_PATH_NOT_APPLIED` (a warning) where one does. Two codes, since the audit table holds a code to one level
  (`test_a_response_is_the_level_every_raise_site_passes`), as the FullProf limits pair does. The first pick was `info` always; the check's reason decided it, that level is the response the reader owes (ruled 2026-10-23) and a row on a
  refined cell edge changes the answer. Warning on every bond row under a free cell was turned down: the coordinates are fixed
  and mean nothing there. No existing code carries it; the name follows the `*_NOT_APPLIED` family.
  *A premise corrected:* the entry above says a dropped ratio row changes the answer. In a whole Le Bail or Pawley fit the scales
  and occupancies it names are fixed, so it does not. A row on a cell edge or a width does.
  *Open, no owner:* whether a value, sum or formula row should act in these modes. `ExpressionRestraint`'s own docstring example
  holds a cell edge. It would move converged fits, so it needs its own WP and may be the maintainer's (a default for every user).
  *The `generality-review` judge* agreed with both rows and found that a joint fit read its last stage only, so a cell an earlier
  stage refined and a later one fixed gave the `info` code. Fixed, with a test. It also notes that the ruled grounds of
  `RefinementResult.instrument_at_defaults` name three facts and the field now lists a fourth, the radius (WP-2369); the evidence
  says so, and the grounds and their date are unchanged.
  *Digits:* `_display.moved` prints both values at today's digits, and adds more only while they read alike. A torsion now counts
  as turned past 1e-12, the occupancy test's bound, so rounding alone cannot print fifteen digits.

- **2026-12-24** — `MODEL_FAR_FROM_DATA` removed and its number put on the result, on branch
  `wp2005-no-far-from-data-error` from `main` (ghostshift runner, unattended).
  *Ruling:* Yue, 2026-12-24, on whether the lost fits need words as well as the number: "Number is enough if I'm
  right in thinking this level of mistake is hard to miss by callers". The error therefore goes, which supersedes the
  rulings of 2026-11-17 (the error) and 2026-11-22 (its tier). He ruled nothing else here but the name
  `rwp_without_phases`: "Go with your leans on the two we discussed", this name being one of the two.
  *Approved by Yue, 2026-12-24:* "Option 1 for the series". A frame whose fit is no better than its background alone is
  retried, and then starts no other frame. The audit rows `SeriesEntry.carried` and
  `report.layer2._BACKGROUND_TEST_ALPHA` carry that date.
  *Settled by Claude:* the test counts N/f² observations, and the field that records the act is named `carried`. The name
  was put to Yue and not answered. It sits near two unrelated ones, the series' `carry=` argument and `on_error="carry"`.
  *Done:* `Statistics.rwp_without_phases`, the Rwp of the background refitted with no phase, for a single fit
  and per pattern of a joint one. It prints beside Rwp, on the same line, wherever a result prints its Rwp: `summary()`,
  `print(result)`, a series' pattern rows and the last fit of `print(refinement)`. This departs from the ruling of
  2026-11-21, that a removed verdict leaves its number in a field and prints nowhere new, on his condition that the
  mistake is hard to miss. `usable` no longer reads `False` on a fit at that Rwp. A refinement now
  raises no `error` diagnostic, so `usable` equals `status == "converged"`, and its docstring, the manual and
  the skill say so. A series retries a frame no better than its background, carries nothing on from it and
  records it; it no longer calls the frame unrecovered. The re-fit's fallback and the GUI's series seed use the
  same test.
  *The structure solver's refusal is dropped*, settled by Claude on the ruling above and Rule 1. The cost reads an
  extraction's cell, profile and background and solves its own intensities. On a synthetic phase of 36σ, two draws of
  two, the Le Bail partition ends above the background alone with the cell right to 0.1 %, and the cost still ranks the
  true structure above all 200 shuffles of its |F|². `main` refused both. `SolveCost.records["extraction"]` holds the
  two Rwp. A wrong cell is no longer refused either: NAC 3 % off reads 29 beside 0.88, and at 11σ to 18σ the Le Bail
  cell had walked 0.9 to 7 % off in all six draws.
  *Measured at `108e78b5a`, development data throughout.* The error fired on 219 of 348 lost fits. Of the
  others, 12 converged with no sign that the phase was absent. At N/f² the test fails 30 of 30 wrong single phases on
  six laboratory patterns, against 18 to 20 at N, and none of 179 right or recovered fits. Eleven series at five
  noise draws hold 260 frames with a phase: 236 end right, 224 with no retry, and 229 to 233 where an empty
  frame may seed the next one. Either count gives the same 236; N/f² also passes over two half-captured frames.
  *Also settled by Claude:* no p-value field, since the two Rwp are the statistic. `Diagnostic.view` stays, which Yue
  approved on 2026-11-18 (WP-1133); no code uses it now.
  *Known mistake.* A right phase over a background held 5 % off has f = 27, so a series retries that frame and
  seeds nothing from it. It takes a phase faint beside the misfit: three LaB₆ ramps over a background held 5 % low (40
  counts, 2000 counts, and 2000 counts with the phase 20 times weaker) carried all seven frames at either count.
  *Gates* (Windows 11, Python 3.12, `[dev]`, `main` at `18f6499fa` merged in): the fast suite, 23669 passed, 634
  skipped, 3 failed. One failure was the audit test of the two rows, which had no date then. The other two are `test_gui_dist.py`'s, because `gui/src`
  changed and `main` builds the dist. The solve tests with their slow rows, 290 passed; the slow series and family rows,
  15 passed. Before the last three changes, vitest 1311 passed. Ruff clean, Vale 0 errors. `tests.reader_output` within
  its budget. The tutorials' text outputs gained the printed pair alone; notebook 05 was rebuilt from its failed-pattern
  cells on. There, on Windows, the pattern after the 2 % jump ends at Rwp 0.91 on `main` and here alike, where the
  committed output recovers it at 0.04. That output is kept, and the cause is not known.
  *Left:* nothing of Yue's. The scripts in `docs/wp/2017-batch/` import a spy this change removed, and run
  at the commits they name.

- **2026-12-24** — `roughness_depression` renamed to `roughness_intensity_decrease`, on branch
  `rename-roughness-intensity-decrease` from stack 9 (ghostshift runner, unattended; *2026-12-24:* merged in PR #2612).
  *Ruling:* Yue, 2026-12-24, on the brief of three names: "Check for confusion and adherence to
  literature terms then go with your leans". `low_angle_residual` and `StrainAnalysis.narrowest_over_esd` stay.
  *The word, settled by Claude under that instruction:* the lead's lean was to drop "depression", which reads as
  a dip in the surface, for `roughness_intensity_loss`. The check then chose "decrease". Pitschke et al. (1993)
  and the later paper on microabsorption corrections in Rietveld analysis both write of a "decrease" of
  intensity in their abstracts. The core CIF dictionary uses the word for falling intensities. rietx's
  `window_loss` already means intensity its profile windows drop.
  *Done:* the field on `RefinementResult`, `PatternResult` and `SeriesEntry`, with its helper, help keys, audit
  rows, manual, skill index and unreleased notes. The help text defines it as a decrease. The theory page
  keeps its prose.
  *Old name:* no release tag and no commit of `main` holds it, so there is no alias and no migration. A
  history file never held the field and opens as before. A result or series saved from the stack's
  development build carries the old key and is refused, naming it; run the fit again. The GUI opens such a project
  and says the last series answer could not be read; the patterns stay listed.
  *Gates* (Windows 11, Python 3.12, `[dev]`, `-n 2`): the files naming the field and the tree-wide ones, fast
  selection, 1379 passed, 1 skipped, 1 failed. The failure is stack 9's own, the same on `8c11c698c`: the built
  bibliography page is 50199 characters, over its 50000 cap (`test_manual.py`). Slow rows of
  `test_surface_roughness.py`, `test_sequential.py` and `test_schemas.py`: 9 passed, 1 xpassed. Ruff clean, Vale
  0 errors. `tests.reader_output`: only the stack's two known lines against `main`. Not run: the whole suite.
- **2026-12-24** — the species-fallback survey, on branch `wp2005-species-fallback` from
  `wp2005-refine-py-next` (ghostshift runner, unattended; *2026-12-24:* merged in PR #2612).
  *Done:* two surveys in `docs/practice.md`: § "An ion missing from the X-ray table", and § "A background
  peak that narrows onto a line", for the maintainer's decision on `HUMP_TOO_NARROW`. The suggestion of
  `SPECIES_FALLBACK_NEUTRAL` is tier 1. It names a tabulated ion only where one lies between the neutral
  atom and the ion asked for, and gives the neutral spelling that ends the warning. The help text said
  every reflection is off by the electron-count fraction, which holds at zero angle alone.
  *For the maintainer, answered 2026-12-24:* "Ions: I think 1. Presumably careful qpa work will check the ions used".
  Option 1 keeps the neutral atom and the warning; the row is tier 2 with that date, and `summary("qpa")` shows it as a
  warning. What was asked: the fallback the code reports is the package's own act.
  FullProf, TOPAS, CrysFML and cctbx refuse the ion; GSAS-II and MAUD take the neutral atom. Both checks
  said the call is his (CONTRIBUTING.md § A heuristic needs its tier) and that keeping it with the warning is
  probably right. Recommended: keep, tier 2, dated.
  *Settled by Claude, 2026-12-24* under his delegation of diagnostic text: the suggestion. A blind check
  picked the same rule and added the neutral spelling. The `generality-review` agent failed a first text
  that called the neutral atom "the closest it holds" where no ion lies between: false for W⁵⁺ (W⁶⁺ is
  tabulated). That sentence is gone. The alternative was no suggestion.
  *Measured* (development data): neutral for ion moves a Biso by at most 1.1 esd (CPD zincite and zircon, NAC
  at 11-BM), a scale by at most 3.6 %, NAC's Ca occupancy by 1.8 esd, and a CPD-1h fraction by 0.7 wt%.
  Rwp moves by up to 0.5 points either way. S⁶⁺ and C⁴⁺ could not be measured.
  *Note:* writing the ion the suggestion names also changes the magnetic form factor of a site with a
  moment, which matters in a joint fit with a neutron pattern. The suggestion does not say so.
  *Gates:* Windows 11, Python 3.12, `[dev]`, `-n 2`: the touched, tree-walking and reader-facing test files, fast
  selection, 2302 passed, 1 skipped, 2 xfailed, 1 failed. The failure came from the base: `test_skill_claims.py`
  still quoted the skill's "within ~1 %", which 972216c6d removed. Its line is deleted. After that and two
  wording edits, six of those files again: 266 passed, 1 skipped. Ruff clean, Vale 0 errors, after a `max_iter`
  the base had left bare in the help text. Not run: the slow rows, the whole suite, the browser tests.
  *Left, 13 names:* the ones below less the suggestion.
- **2026-12-24** — the 58 names of `refine.py` still unaudited, sorted on branch `wp2005-refine-py-next`
  (ghostshift runner, unattended; *2026-12-24:* merged in PR #2601). It sits on the stack that carries PR
  #2136 and on WP-2004's `wp2004-limits-to-numbers`.
  *Done:*
  - Three splits. `DATA_SUPPORT_LOW` (under 3) and `DATA_SUPPORT_BELOW_PREFERRED` (3 to 5);
    `NEUTRON_RESONANT_ABSORBER` and `NEUTRON_STRONG_ABSORBER`; `ROUGHNESS_OUTSIDE_REGIME` and
    `ROUGHNESS_PAST_TURNOVER`. `ROUGHNESS_UNCONSTRAINED` keeps its exact case, and
    `RefinementResult.roughness_intensity_decrease` holds the number its 1 % line read.
  - Six codes removed: `BACKGROUND_ABSORPTION`, `ROUGHNESS_ABSORPTION`, `FROZEN_COMPILE_STALE`,
    `SIZE_UNUSUALLY_SMALL`, `STRAIN_UNUSUALLY_LARGE` and `LOW_ANGLE_UNMODELLED`. The last one's reading
    is `RefinementResult.low_angle_residual`; the roughness R² is `Identifiability.roughness_absorption`.
  - A series entry carries its pattern's `restraints`, `absorption`, `microstructure`,
    `air_scatter_chi2_share`, `roughness_intensity_decrease` and `low_angle_residual`. That closes the
    2026-12-23 entry's known gap.
  - The suggestions tiered or reworded, with their measurements in `2005-batch/rulings.md`.
  - Two defects fixed on the way. A stored report holding a verdict WP-2004 removed would not open
    (`ExchangeFinding.exchangeable`, `abstained_kind="resolution_limited"`). A fit of a time-of-flight bank
    with Cd, Eu, Gd, Sm or Yb in the structure raised `AttributeError` in the resonant-absorber check.
  *Settled by Claude, 2026-12-24*, each with its measurement and alternative in the last table of
  `2005-batch/rulings.md`. A fresh agent judged the batch blind. Where it differed, its pick was taken for
  two suggestions, and the calls on `PAWLEY_OVERLAP_UNRESOLVED` and `HUMP_TOO_NARROW` went to the maintainer.
  The `generality-review` agent failed one row, the dead-channel window, which is back on the baseline.
  *Hump measurement*, one hump planted in four patterns (fitted width over the instrumental FWHM, warnings):
  real hump of 30 to 150 widths, right within 1 %, 0 of 24; real feature of 5 or 8, 0 of 12; of 3, fitted
  2.9 to 3.0, 6 of 6; an unmodelled line on three lab patterns, 1.0 to 2.0, 24 of 24; the same on a
  synchrotron pattern, 18, 0 of 8, since a hump's width floor is 0.1°.
  *Left, 14 names:* for the maintainer `PATTERN_DEAD_CHANNELS`, its suggestion and three constants (the constants
  *approved 2026-12-24, "Approve dead channels"*),
  `PAWLEY_OVERLAP_UNRESOLVED`, its suggestion and `PAWLEY_UNRESOLVED_REL`, `HUMP_TOO_NARROW`, its suggestion
  and `HUMP_MIN_WIDTH_MULT` (its time-of-flight half is Mike's); for Mike `MAGNETIC_TICK_PURITY`; and
  `SPECIES_FALLBACK_NEUTRAL` with its suggestion, which need a survey of what GSAS-II, RIETAN-FP, BGMN, MAUD
  and EasyDiffraction do with an ion missing from their tables.
  *Notes:*
  - Mike's open #2533 reads `PAWLEY_UNRESOLVED_REL` (0.3) twice more, for the lines past the data in a
    time-of-flight bank's Pawley fit: whether such a line's intensity starts the next stage, and whether a
    group of only such lines is reported as an overlap or as off the data. It must widen the row when it lands.
  - For Mike: on a bank `NEUTRON_RESONANT_ABSORBER` is reported without a wavelength, and
    `NEUTRON_STRONG_ABSORBER` stays silent because a bank refuses µR.
  - A joint fit's agreement on its last stage's own windows is per pattern only in the `stage_end` event.
  - `STEPHENS_STRAIN_NOT_POSITIVE` still advises comparing a few starts. The restarts measured for
    `CONSTRAINT_ACTIVE` ran the default driver, so they do not settle that advice under `solver="trf"`.
  *Gates* (Windows 11, Python 3.12, `[dev]`, other suites running): the touched, tree-walking and
  reader-facing test files, fast selection, 3922 passed, 9 skipped (one new test failed on its own import
  in that run and passed alone after the fix); the slow rows of the touched files, `test_suite_alarms.py`
  among them, 37 passed, 2 skipped, 1 xfailed, 1 xpassed. The eight comparison standards return the same Rwp,
  parameters, codes and summary bit for bit against the merge base. `tests.reader_output`: two lines change
  against `main`, WP-2004's exchange sentence and the restart advice. `tests.audit_delta`: 0 new at
  `unaudited`. Ruff clean, Vale 0 errors on the manual pages it touches. Not run: the whole suite, the browser tests, the darwin goldens
  (they skip here), and a jax or torch environment.
  *Next:* the maintainer's answers on the three briefs, then the species-fallback survey.
- **2026-12-23** — PR #2136 synced onto `main` `3567b5ee9` on our branch `wp2005-sync-c4aacd`, about 60
  PRs after its last merge (ghostshift runner, unattended; no commit was pushed to Mike's branch).
  Every fix of the two reviews is in. Yue ruled the field's name, under `### Inherited`.
  *What `main` had changed under it:*
  - PR #2312 removed the two magnetic codes and their threshold, so the three rows that carried
    Mike's ruling meanwhile are gone, and the 2026-12-09 entry's magnetic line is done.
  - WP-1942's `LinearRestraint` reported through `RESTRAINT_TENSION`. The code goes there too, as
    1942's closing entry foresaw. Its tests, page and release note read the row's
    `deviation_over_sigma`, and `LINEAR_RESTRAINT_STALE` stays.
  - WP-1532's band refusal said that no `DISPERSION_NEGLECTED` follows outside 3-70 keV. This PR
    makes it speak there, which is [1925](1925-anomalous-scattering-above-70-kev.md)'s task 4, so the
    refusal's text and its test changed with it and that task is ticked.
  - `THRESHOLDS_VERSION` 1.27 → 1.28 as landed, where the PR had shared 1.17.
  *Settled by Claude, 2026-12-23:*
  1. `RESTRAINT_TENSION` goes for a linear row as well. *Grounds:* the 2026-11-22 settlement removes
     the code for its threshold, which a linear row shares. *Alternative:* keep it for linear rows.
  2. `DISPERSION_NEGLECTED` speaks outside the table's band. *Grounds:* 1925's task 4 asks for it
     whichever table is chosen, and `main`'s test named the change it was waiting for. *Alternative:*
     stay silent there until 1925 lands.
  *Known gap:* in a series, a pattern's `restraints`, `absorption` and `air_scatter_chi2_share` are on
  `SequentialRefinement.results_[i]` and not on `SeriesEntry`, so `rx.refine_sequential`, which returns
  the `SeriesResult` alone, no longer says that a restraint is strained.
  *Left:* 58 names of `refine.py`'s on `UNAUDITED_BASELINE`: 16 codes, 31 `.suggestion` rows, 10
  constants and one default. *Next:* `ROUGHNESS_UNCONSTRAINED` to a field and the three splits, in one PR.
  *Gates* (Windows 11, Python 3.12, `[dev]`, other suites running): the 91 touched, tree-walking and
  reader-facing test files, fast selection 5996 passed, 9 skipped, 2 xfailed; the slow tests of the
  touched files 34 passed, 1 xfailed, `test_suite_alarms.py` among them. GUI vitest 1296 passed,
  svelte-check clean. `tests.reader_output`: unchanged, exit 0. `tests.audit_delta`: 0 new at
  `unaudited`. Ruff clean, Vale 0 errors on the manual pages it touches. Not run: the whole suite,
  the browser tests, and a jax or torch environment.
- **2026-12-22** — PR #2136 brought up to `main` `8322d47b8`, with a defect review of the merged
  tree. Two lines of the 2026-12-09 entry no longer hold, by Yue's review of 2026-12-12:
  `RESOLUTION_UNCONSTRAINED` is tier 1, with its one-half in the tier-3 row
  `RESOLUTION_LORENTZIAN_MAJORITY`, and the air-scatter χ² share is kept, as
  `RefinementResult.air_scatter_chi2_share` (its name still waits on Yue).
  The review's fixes: the share read up to 1.88, because its numerator held the spline's penalty
  and its denominator did not, and it is now read on the data rows; a joint fit dropped the
  absorption record the two flat-plate codes were read from, and it is now
  `PatternResult.absorption`, with `PatternResult.air_scatter_chi2_share` beside it;
  `DISPERSION_NEGLECTED` left out an element on its absorption edge,
  and now names it; `tests/data/suite_alarms.json` is re-pinned.
  *Merge*: `main` had reworked how a joint fit reports a shared restraint (#1492). Its held-value
  reading is kept; `summarise_restraints(keep=)` went with `RESTRAINT_TENSION`, its only caller.

- **2026-12-09** — the rulings dated into the table and the first approved demotions, in PR
  #2136 (ghostshift runner, unattended). Six codes are gone, four warnings are `info`, and
  three tier-3 rows carry their approval dates. Of the WP's 75 codes, 51 are tiered, 6 removed
  and 18 left; each of the 18 is below with why. No fitted number moved: the SRM 660c probe
  (Rietveld, and with `dispersion=None`) returns the same 24 parameters and Rwp bit for bit
  before and after, and `tests.reader_output` is unchanged.
  *Done*: (1) Rulings dated: `MODEL_FAR_FROM_DATA` and `PHASE_UNCONSTRAINED` at tier 3,
  approved 2026-11-22; `RESOLUTION_UNCONSTRAINED` tier 2 (McCusker et al. 1999 § 5);
  `ABSORPTION_MU_R_OUT_OF_RANGE` and `BRINDLEY_OUTSIDE_REGIME` to tier 1 under Question E;
  Mike's ruling of 2026-11-25 on #1075 quoted in `2005-batch/rulings.md` and in the evidence
  of the three magnetic rows it names. (2) Removed with their thresholds, help entries, skill
  rows and tests: `AIR_SCATTER_UNDECLARED` (+`_FRACTION`, `_SCORE`), `HARMONIC_FRACTION` and
  `HARMONIC_ABSENT` (+`HARMONIC_ABSENT_FRAC`, `HARMONIC_IMPLAUSIBLE_FRAC`; `HARMONIC_HELD`
  stays), `RESTRAINT_TENSION` (+`RESTRAINT_TENSION_SIGMA`; the row's `deviation_over_sigma`
  carries it), `ABSORPTION_THICKNESS_MATTERS` and `ABSORPTION_PLATE_THICKNESS`
  (+`FLAT_PLATE_BIAS_MIN`, the inline 0.7; `result.absorption` carries both numbers).
  `tests/test_air_scatter_undeclared.py` is deleted. (3) To `info`: `BISO_UNUSUALLY_LARGE`
  (tier 1 under Question E, `LINDEMANN_RHO` keeping its tier-2 row), `EXTRA_PEAK_ON_REFLECTION` (tier 1, Question E on
  `LAYER0_MATCH_TOL_DEG`), `DISPERSION_NEGLECTED` (tier 1, one record with no threshold,
  `value` the largest change; `DISPERSION_NEGLECT_FRAC` and `_SEVERE` removed),
  `LEBAIL_ALTERNATION_STOPPED` (tier 1, one level for every stop reason; #1830's rejected-pass
  Rwp is in the message beside the kept one). `THRESHOLDS_VERSION` 1.16 → 1.17, noted in
  `docs/contracts/report-thresholds.md`; release fragment `2136.code-to-check.md`.
  *Measured*: (1) `FROZEN_COMPILE_STALE`'s gap re-measured: the relative χ² gap
  between the frozen and the fresh compile, computed as `_frozen_compile_diagnostics` does,
  over 151 compiles in eight files (`-m "slow or not slow"`, serial, `[dev]` venv, darwin
  arm64, Python 3.12.13). Median 1.3e-5, maximum 1.65e-2; 24 above 1e-3, 5 above 5e-3, 1
  above `FROZEN_COMPILE_CHI2_REL` (1e-2). Per file, the maximum: si640c 6.3e-6, FAP 1.3e-5,
  QPA round robin 5.9e-5, series preset ramp 7.8e-4, absent phase 1.2e-3, Stephens brucite
  2.8e-3 (2.5e-3 in the 2026-09-23 comment), held phase 8.2e-3, and the one past the bar,
  `test_result_reproduces_itself`'s fixture fit, 1.65e-2. The QPA round robin's 1.3-2.1e-2 of
  2026-09-23 came from a chain this file does not run, so that family is not re-measured;
  the row stays unaudited until it is. (2) `SPECIES_FALLBACK_NEUTRAL`'s survey (an X-ray ion
  absent from the form-factor table): FullProf 8.20, run black-box, stops on Fe⁵⁺ with
  "Scattering coefficients NOT FOUND" and no refinement, while the controls La³⁺ and Fe³⁺
  run; the TOPAS v6 Technical Reference (§ 10.13, pp. 92-93) does not say; GSAS-II,
  RIETAN-FP, BGMN, MAUD and EasyDiffraction are not checked (no install or manual here).
  One program refuses where rietx substitutes the neutral atom and says so, so the row stays
  unaudited until the survey is complete.
  *Left, and why*:
  - `HIGH_CORRELATION`: Yue deferred it to WP-2008.
  - `SIZE_UNUSUALLY_SMALL`, `STRAIN_UNUSUALLY_LARGE`: they land after Michael's PR #1477.
  - `MAGNETIC_WIDTH_MOVED_MOMENT`, `STAGE_FREES_MAGNETIC_WIDTH_WITH_MOMENT`,
    `MAGNETIC_WIDTH_MOMENT_SHIFT_SIGMA` and the rung field: Mike sends the wording with his
    removal PR; the rows carry his ruling meanwhile.
  - `LOW_ANGLE_UNMODELLED` to a field: it needs `result.fit_range`, which PR #1480 builds.
  - From the generality judge, for the maintainer: a separate warning code for the Le Bail
    stop at the pass cap and a numeric per-pass Rwp field; the χ² share a 1/(2θ) term would
    remove, kept as a field in place of `AIR_SCATTER_UNDECLARED`; a help sentence for
    `intensity_fraction_of_optimal`; the boundary of `RESOLUTION_UNCONSTRAINED` at tier 3.
  - `ROUGHNESS_UNCONSTRAINED` to a field, and the three splits (`NEUTRON_RESONANT_ABSORBER` /
    `NEUTRON_STRONG_ABSORBER`, `ROUGHNESS_OUTSIDE_REGIME` / `ROUGHNESS_PAST_TURNOVER`,
    `DATA_SUPPORT_LOW` / `DATA_SUPPORT_BELOW_PREFERRED`): each adds a code or a field with its
    help, audit and skill rows; kept out so this PR stays one coherent change (removals and
    demotions). The next session lands them as one PR.
  - Measure first, per the rulings: `BACKGROUND_ABSORPTION`, `ROUGHNESS_ABSORPTION`,
    `HUMP_TOO_NARROW`, `PATTERN_DEAD_CHANNELS`, `PAWLEY_OVERLAP_UNRESOLVED`,
    `PATTERN_UNDERSAMPLED` (three-family measurements), `FROZEN_COMPILE_STALE` and
    `SPECIES_FALLBACK_NEUTRAL` (measured below, not yet enough to tier).
  *Skill rows naming a demoted code, for WP-2008*: `SKILL.md` l. 102 (extra peak,
  `EXTRA_PEAK_ON_REFLECTION`); `references/diagnostics.md` rows for
  `EXTRA_PEAK_ON_REFLECTION`, `BISO_UNUSUALLY_LARGE`, `DISPERSION_NEGLECTED` and
  `LEBAIL_ALTERNATION_STOPPED` (its "(info at a fixed point, else warning)" is now wrong);
  `references/surprises.md` l. 123 (hematite "a `warning` at Co Kα", now `info` at both), l.
  395 and l. 510. The rows of the six removed codes are already deleted here, in all three
  copies, because they named codes that no longer exist.
  *Gotchas*: `AIR_SCATTER_TRIGGER`'s approved tier-3 evidence now says the removed code
  reported until 2026-12-09; PR #1577 edits neighbouring rows of `_audit.py`, so expect a
  textual conflict there.
  *Gates* (my runs): fast selection on pearl (linux, `~/venvs/rietx-py312`, tree at the merged
  head, `-m "not slow" -n 8 --dist loadgroup`): 17 582 passed, 323 skipped, 31 xfailed, 0 failed, peak 25.9 GB. The branch adds no test; it deletes `test_air_scatter_undeclared.py` (8 functions), one planarity test and one `test_diagnostic_views` case, and the merge brought origin/main's own. The first run, at `ce271015a`, failed
  two tests that quoted `EXTRA_PEAK_ON_REFLECTION` at warning (the holder guide's output and
  `test_extra_components`); both fixed in `2e88d9e60`, 115 passed on the Mac. Targeted Mac
  runs (worktree `.venv` `[dev]`, darwin arm64, `-m "slow or not slow"`, serial): 77, 62, 53
  and 342 passed. `tests.reader_output`: unchanged, exit 0. `tests.audit_delta`: 0 added, 13
  changed, 19 deleted, 0 new at `unaudited`. ruff clean. Vale 3.24.0 (CI's pinned tarball,
  sha256 checked, run on pearl because the Mac has neither Vale nor Homebrew): 0 errors, 306
  warnings, none on a line this branch wrote.
  *Generality* (the judge, general-purpose on Opus following `.claude/agents/generality-review.md`,
  over the branch diff; its verdicts and would-change lines, summarised):
  - `BISO_UNUSUALLY_LARGE`: **weak**. `info` holds, but tier 2 contradicts Question E.
    *Author*: fixed on this branch. The row is tier 1, and `LINDEMANN_RHO` keeps its tier-2 row.
  - `EXTRA_PEAK_ON_REFLECTION`: **holds**. Tier 1 under Question E, and the against case is stronger.
    Would change: a declared peak on a reflection that moved a weight fraction by more than its esd.
  - `DISPERSION_NEGLECTED`, with its two thresholds deleted: **holds**. The caller switched the
    correction off by name; the 2 % rests on one family (WP-0504), and the 5 % was never
    measured.
  - `LEBAIL_ALTERNATION_STOPPED`: **weak**. For the stop at the pass cap, keeping the warning
    has the stronger case: the plan did not reach what it asked, and `LEBAIL_CYCLES_AT_CAP` and
    `STAGE_MAX_ITER` are warnings. The per-pass Rwp sits only in the message, not in a field.
    *Author*: one `info` level was the 2026-11-22 ruling as written. A separate cap code and a
    numeric per-pass field are for the maintainer, and are itemised under Left.
  - `MODEL_FAR_FROM_DATA`, `PHASE_UNCONSTRAINED` (tier 3, ruled 2026-11-22): **holds**. The
    judge checked by hand that a mean of 1 count per step gives Rwp = 0.77.
    Would change: a real low-count series on disk that this code quarantines.
  - `RESOLUTION_UNCONSTRAINED`: **weak** on the boundary. The rule "Lorentzian FWHM > Gaussian
    FWHM at most points" is one reading of McCusker's "predominantly"; the η reading differs
    between 0.5 and 0.68. *Author*: tier 2 is the ruling; tiering the boundary at 3 is the
    maintainer's listed alternative.
  - `ABSORPTION_MU_R_OUT_OF_RANGE`, `BRINDLEY_OUTSIDE_REGIME` (tier 2 → 1): **holds**.
  - The evidence-only edits (three magnetic rows, `AIR_SCATTER_TRIGGER`): **holds**. Each
    record matches its source; the trigger's approval did not rest on the after-fit report.
  - Deleted `AIR_SCATTER_UNDECLARED` and its two thresholds: **weak**. Dropping the warning
    holds, but § Demotion asks for the statistic to stay as a field: the χ² share a 1/(2θ) term
    would remove. *Author*: not kept here. That field is for the maintainer, itemised under Left.
  - Deleted `HARMONIC_*`, `RESTRAINT_TENSION`, `ABSORPTION_THICKNESS_MATTERS`,
    `ABSORPTION_PLATE_THICKNESS` and their thresholds: **holds**. Each number is on the
    result. One gap the judge found: `intensity_fraction_of_optimal` has no help sentence.
  *Design rules*:
  - § Demotion (a threshold deciding whether a code fires goes; the number stays in a
    field): applied to the six removals and to `DISPERSION_NEGLECTED`.
  - Question E (a code stating a tiered threshold's outcome is tier 1): applied to
    `EXTRA_PEAK_ON_REFLECTION`, and to `ABSORPTION_MU_R_OUT_OF_RANGE` and
    `BRINDLEY_OUTSIDE_REGIME` as re-tiers.
  - A response equals the raise site's level, and two consequences make two codes, never a
    threshold between levels: `DISPERSION_NEGLECTED` and `LEBAIL_ALTERNATION_STOPPED` lose
    theirs.
  - A new correction ships with a record field, never an Rwp comparison: upheld, since
    `restraints.rows[i].deviation_over_sigma` and `result.absorption` carry the removed codes'
    numbers.

- **2026-11-21** — the batch's 31 codes answered, docs only (ghostshift runner, unattended, a
  rulings job). The maintainer asked for the clear calls to be ruled and only the hard ones
  brought to him. `2005-batch/rulings.md` holds the answers. Nine are settled by Claude, most
  of them by sending a tier-3 threshold back for its three-family measurement before
  approval. Nineteen wait on him as one-line consent lines, because each changes what a
  reader receives or needs a tier-3 approval. `HIGH_CORRELATION` has a full brief, because
  the agent skill's body rule 7 tells an agent to act at 0.98 and the record's judgement
  ground says a warning needs every refiner to act. The two magnetic codes are Mike's, with a
  question drafted for #1075. Nothing is approved, and no `src/`, `tests/` or `_audit.py` line
  changed.
  *Settled for the next session*: Questions E and F (`rulings.md`). Two premises in
  `batch.md` were wrong. McCusker et al. (1999) is in the maintainer's Zotero library, and §§
  2 and 9 confirm 5 steps per FWHM and 3 and 5 observations per parameter. Under
  `ROUGHNESS_OUTSIDE_REGIME`, half of sin θ_min is the turnover of Pitschke's u(1 − u), so it
  is not rietx's own number.
  *Measured*: a correct model of flat Poisson data reads Rwp above `MODEL_FAR_FROM_DATA_RWP`
  (0.8) below about 0.65 counts per step under √max(y,1) weights (numpy simulation, 2-4 × 10⁵
  draws per point).
  Next: the maintainer answers the 19 consent lines and the `HIGH_CORRELATION` brief, and
  approves posting the question to Mike. Then the next session lands what he approves, runs
  the measurements the settled rows ask for, and tiers the rows they free.

- **2026-11-17** — part 2, the tiers, in PR #1638 (ghostshift runner, unattended).
  Ruled by Yue, 2026-11-16 (decision walk): run 2005-2007 now under the gate as written.
  44 of this WP's 75 codes now carry a tier in the audit table, 33 of them from this session.
  Each of the 33 reports an act or a fact: a declared correction that could not run, a
  negative variance, a zero column, a sum of scales at zero, a value on a limit. The other 31
  need the maintainer, and `2005-batch/batch.md` sorts them by the gate's two questions. Asked
  first whether the package should make the call at all, 12 of the 75 fail (16 %): a named,
  competent refiner would quote the number anyway, so the warning should go and the number
  stay. Nothing a reader receives has changed yet, and no code was demoted, lifted or split.
  *Done*: 30 code rows at tier 1, 2 at tier 2 (`ABSORPTION_MU_R_OUT_OF_RANGE`,
  `BRINDLEY_OUTSIDE_REGIME`), 1 caller (`HOLD_BLOCKED_PLAN`, matching its action row); 23
  suggestion rows; responses for eight `info` codes. `batch.md` holds classes A (12 fail Q1),
  B (9 pass Q1, threshold to approve or measure), C (4 with a threshold between two levels),
  D (2 magnetic, for Mike) and E (4 whose tier waits on a convention or another row), plus
  questions A-F. The inventory is re-collated (75 codes; the new `PARENT_STRAIN_HELD` and
  three `_owner_words` counts added to `judgements.json`). WP-2004's `### Inherited` names
  the two of its rows that hold a code of this WP.
  *Settled by Claude, 2026-11-17*, most important first:
  1. A code stating a tiered threshold's outcome takes tier 1 for its own part, the threshold
     keeping its row (`BOUND_HIT`, `FLOOR_HIT`, `BACKGROUND_ORDER_AT_CAP`). Grounds: the
     `STAGE_SLOW_DESCENT` row, and the thresholds' approved rows say they report through these
     codes. Alternative: inherit the threshold's tier 3. The general rule is Question E.
  2. Warning responses withdrawn. Grounds: `tests/test_silence.py` needs a silence pair for
     each, and the reader-output ruling may reach them (Question F). Alternative: build 23
     pairs here.
  3. `RESOLUTION_NOT_POSITIVE` keeps no response. Grounds: the reader-output rule; it would
     change the standard fit's line from "warning under every purpose" to "microstructure,
     calibration".
  4. `ABSORPTION_ESTIMATE_UNAVAILABLE` and `MICROABSORPTION_SKIPPED` at tier 1, not caller.
     Grounds: the record's caller test (the package decides to skip), and the caller tier is
     no catchall (ruled 2026-10-21). Alternative: caller, since both inputs are opt-in.
  5. `HOLD_BLOCKED_PLAN` at caller. Grounds: `StageResult.blocked_by_hold`'s caller row; the
     package's one `hold()` call sits under an opt-in flag (`strategy/magnetic.py:1369`).
  *Measured* (darwin arm64, `.venv` `[dev]`, Python 3.12): fast selection (`-m "not slow"`, `-n auto` through the Mac suite lock): 14 681 passed, 433 skipped, 32 xfailed, 4 errors in 642 s. The 4 errors are `tests/test_gui_dist.py`'s wheel build failing a DNS lookup of pypi.org for hatchling, a network fault; the same four passed on this session's first run (14 684 passed, 1 failed: the silence-pair test, since fixed). The branch adds no test, and 14 685 tests ran both times.
  `tests.reader_output`: unchanged (exit 0). `tests.audit_delta`: exit 0. CI's lint steps as
  CI runs them: ruff clean, `ruff format --check examples/tutorials` clean, Vale 0 errors.
  *Review*: `/code-review` was not run. The diff's only code is table data, and a ghostshift
  runner cannot point the command at its worktree. The generality judge read every row
  instead. Its findings were all taken, in commit `984c6c56b`: six rows went back to the
  batch (class E, and `DATA_SUPPORT_LOW` and `LEBAIL_ALTERNATION_STOPPED` to class C),
  `WAVELENGTH_CALIBRATION`'s sentence stopped asking for an act, `PAWLEY_OFF_DATA_RIDGED` lost
  its response, `STAGE_MAX_ITER.suggestion` went back to unaudited, and `HOLD_BLOCKED_PLAN`
  names the magnetic call. Its report also found the silence-pair gap, which the first fast
  run confirmed (1 failed, `test_every_code_declared_a_warning_has_a_silence_pair`).
  *Generality* (the judge's verdicts in short; the report is in the session):
  `BOUND_HIT`, `FLOOR_HIT`, `BACKGROUND_ORDER_AT_CAP` hold; `MODEL_FAR_FROM_DATA` and
  `PHASE_UNCONSTRAINED` fail as tier 1 (the `CELL_RUNAWAY` shape applies; author: agreed,
  reverted to the batch); `PAWLEY_OFF_DATA_RIDGED`, `LEBAIL_ALTERNATION_STOPPED`,
  `SPECIES_FALLBACK_NEUTRAL`, `WAVELENGTH_CALIBRATION`, `PATTERN_UNDERSAMPLED` and
  `STAGE_MAX_ITER.suggestion` weak (each fixed or reverted as above); the two tier-2 citations
  and `DATA_SUPPORT_LOW` hold, the last conditionally; the other tier-1 rows and suggestions
  hold. The silence-pair finding "fails on the test, by reading" (author: the responses were
  withdrawn).
  *Not done, on purpose*: `### Inherited` is not pruned, since PR #1480 (WP-2075) still adds
  an entry there. No demotion, split or lift: each changes what a reader receives or waits on
  its code's ruling. `generality.md` is untouched (another branch records the ruling).
  *Gotchas*: a warning or error response needs a silence pair in `tests/silence.py`. A
  response also moves `summary()` for every fit that raises the code, which one probe fit
  cannot show. `rows.py` and `rows2.py` in the runner's scratch dir generated the rows; they
  are not in the tree.
  Next: the maintainer answers questions A-F in `2005-batch/batch.md`, and Mike class D. Then,
  in order: land the approved demotions with their help sentences and release notes; split
  the class-C codes; lift any surviving inline literal with a bit-identity check; give the 23
  warnings their responses with a silence pair each, if Question F allows.

- **2026-11-09** — part 1, the inventory, in PR #1486 (ghostshift runner, unattended).
  WP-2005 now has a measured inventory of what it audits, built from the tree by a script
  rather than counted by hand. It covers 74 codes, not 61. It also shows that the "about 30"
  inline literals were mostly units and arithmetic: only four literals in `refine.py` gate a
  verdict or its suggestion. So lifting literals into named constants is a four-row job, and
  the WP's weight is in tiering 64 unaudited codes. The inventory's first reading puts 59 of
  the 74 verdicts in the kind the data settle (an act recorded, a fact of the arithmetic, a
  published range), 4 in the kind the data can rank, and 11 in the kind the data cannot settle.
  Those 15 are where demotions would come from. Nothing was tiered, lifted or demoted.
  *Question for the maintainer*: the milestone puts a gate after 2004 (generality.md § The
  order: the maintainer decides on 2002–2004's counts whether 2005 to 2007 run). WP-2004 is
  still ⬜, so this session stopped at part 1, as WP-2006's part 1 did. Should part 2 (the tiers,
  the four lifts, the batch) wait for that gate, or go ahead now?
  *Done*: `docs/wp/2005-batch/` after `2006-batch/`. `collate_inventory.py` derives raise sites,
  levels, guarding conditions, the named constants each raising function and its same-file helpers read
  (with tier and value), the explanation's first sentence, the code's audit rows and the tests naming it.
  `judgements.json` holds the hand-written part: condition and kind of ambiguity per code,
  role per literal. The script refuses a code or literal with no judgement, a judgement for one
  that is gone, and a text cut short. The Context's 2026-10-18 counts are superseded in place,
  dated. Task 1 is ticked. On task 2, the 29 tier-1 literals are recorded with reasons; the 4
  thresholds are left, since a new constant in `refine.py` enters the table tiered
  (`tests/audit_delta.py`).
  *Measured* (at `5ae35232c`, darwin arm64, `.venv` `[dev]`, Python 3.12): 69 codes in
  `refine.py` (12 241 lines) plus the WP's five, at 78 raise sites; 64 codes `unaudited`, 8 tier
  1, 2 tier 3. 39 named constants read by a raising function or a helper it calls: 21 unaudited, 10
  tier 3, 4 tier 2, 3 tier 1, 1 invariant. Literals: 12 unit, 8 arithmetic, 3 count, 3 listing cap, 3 numerical floor, 5
  threshold. The four gating ones are `0.7` (`ABSORPTION_PLATE_THICKNESS`, ~8889), the 2σ
  channel test (`LOW_ANGLE_UNMODELLED`'s suggestion, ~10696), the two-FWHM low-angle edge
  (~10672) and the half of sin θ_min (`ROUGHNESS_OUTSIDE_REGIME`'s info band, ~11905). The fifth
  refuses a Chebyshev scan in `background/select.py`. Fast selection
  (`-m "not slow"`, `-n 2` through the Mac test gate, pearl not answering): 14 341 passed,
  415 skipped, 32 xfailed in 992 s, on `48acd5cd0`; the branch adds no test, and the review's
  fixes after it touched only `docs/wp/` (`tests/test_docs_consistency.py` 25 passed after them).
  *Review*: an Opus subagent reviewed the branch diff in place of `/code-review`, which cannot be
  pointed at a worktree from a ghostshift runner. It reproduced `inventory.json` byte for byte
  and re-derived every count. Its five should-fix findings were all taken (commit `cf2fa9d6e`):
  the walk now lists early-exit guards, resolves re-exported and attribute-read constants, reads
  helpers' constants and counts tests reaching a code through a same-file helper; one count in
  the README was wrong (ten, not four); `ABSORPTION_PLATE_THICKNESS` moved to kind 1 beside
  `ABSORPTION_THICKNESS_MATTERS`. Of its nits, five condition texts were corrected and the
  README's limits gained three; none was declined.
  *Not done, on purpose*: the WP's `### Inherited` was not pruned (wp-start step 5), because
  PR #1480 (WP-2075) adds an entry there and a prune would conflict with it. No tier, no
  `_audit` row, no `src/` change. No generality judge: the branch adds no row and no heuristic.
  *Gotchas*: guard codes take their thresholds from `strategy/staged.py` and `schemas/plan.py`,
  and `PATTERN_DEAD_CHANNELS` from `background/diagnostics.py`. The inventory's `note` names
  them, but `constants_read` sees only names read in the raising function's own file, one call
  deep. The kinds
  are this session's reading for part 2 to check, not rulings. Ten, every code already tiered, copy
  the ambiguity their audit row carries.
  Next: the maintainer's answer to the gate question. If part 2 goes ahead: tier each code per
  part (statistic, threshold, action) with families, starting with the 15 kind-2 and kind-3
  codes and the B13 constants they read. Then lift the four thresholds with their rows, pinned
  bit-identical before and after, and send the batch.

- **2026-10-18** — created, from the milestone's opening session, split out of 2002 on the
  second review's finding that one WP over 9 587 lines of actions *and* codes is too big
  for one session.
