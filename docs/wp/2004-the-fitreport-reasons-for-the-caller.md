# WP-2004 — The FitReport reasons for the caller: its gates, actions and thresholds

Milestone: generality · Status: 🔄 2026-12-25 — Mike's answers on a bank's list are recorded; the three briefs are answered; three suggestions and sixteen limits are gone, the nine gates stay, and 13 constants wait for a measurement or a fix (`2004-batch/rows.json` says which)
Track: The audits
Depends on: 2002, 2003
Priority: P2 2026-12-20 — the inventory is in `2004-batch/`; the tiering and the batch to the maintainer are next, and the version bump waits on this WP's own demotions

## Goal

Every gate, action kind, template and threshold in `src/rietx/report/` is in the audit
table with a tier. The four Layer-1 gates and the share-based maturity are either evidenced
on three families or demoted to numbers the report states. `THRESHOLDS_VERSION` is bumped
once, here, carrying 2003's width-growth rulings too.

## Context

The rule is `../milestones/generality.md` § The rule. This WP applies it to `report/`
(`layer0.py` 266 lines, `layer1.py` 517, `layer2.py` 1 250, `body_misfit.py`,
`background.py`, `identifiability.py`, `localisation.py`, `strain.py`, `texture.py`,
`magnetic.py`, `satellites.py`, `schemas.py`) and to `optimize/statistics.py`'s report-facing
constants.

**What the report decides.** Root CLAUDE.md's invariant "the FitReport must never return a
confident wrong singleton" is right and stays. Its four gates are the question: resolvability
on the scale-normalised Gram, a 0.4·FWHM validity radius, local-χ²_red significance, and
share-based global maturity. `report/schemas.py` carries 18 `ActionKind` members, 4
`GateCode`s, 3 `AbstentionKind`s, and `THRESHOLDS_VERSION = "1.12"` (~line 270; *1.16 on 2026-12-20, and the 1.15 bump already carried 2003's two removals, so the bump this WP owes carries its own demotions only*) over a
block of constants, some of which (`WIDTH_GROWTH_*` in `sequential.py`) belong to 2003's
seam. ΔBIC's effective sample size N/f² (~lines 255–262) is rietx's own under a cited
statistic: tier the statistic 2 and the threshold on its own evidence.

**The suggestions are the report's ranking.** DESIGN.md's purpose has the report say what
was refined, how well, and what to look at next. Rule 1's second kind ranks alternatives
with their evidence and picks none. The report's suggestions are already a ranking
(`schemas.py`: "active suggestions, ranked as the report ranked them, capped"). So this WP
tiers the ranking's order and its caps, and the purpose settles whether the report
suggests at all.

**The report runs fits.** `layer2.py` (~lines 1098, 1216) and `body_misfit.py` (~line 184)
run rival fits through `fit(telemetry=False)`, which runs `_run_stage` and its holds. That
is why this waits on 2002: a gate measured against a rival fit that a hold has since
stopped altering is a different gate.

**Three screens with thresholds that are quoted, not tuned**, per root CLAUDE.md:
`background_absorption`'s R², `effective_observations`' two bands (Altomare 1995),
`background.diagnostics`' five-to-ten steps per FWHM (McCusker 1999). Tier 2 if the paper
sets the band; check the paper, since "quoted from the papers" is a claim the open could
not confirm for most constants (about 8 of 127 cite one in their comment block).

**What a demotion looks like here.** A Layer-1 statement that fails a gate today is
withheld. Demoted, the report states the number and the gate's reading ("validity radius
0.4·FWHM; this template sits at 0.7"), with what to look at next where the reading names
it (DESIGN.md § Rules, 3), and lets the caller decide. That is Rule 1's third kind, and it
is also what the v1.3 eval found agents use: seven of eight stopped on a stated criterion.
So a demotion that removes a *stated* criterion is contested by definition and goes through
`tests/eval_report_agent` before it lands (the record § A contested demotion; the spend
is approved per session). A poor result sends the explanation back for work and one more
round; the demotion lands either way.

**Fences with open WPs.** WP-1341 (a joint fit has no report) is in flight and owns the
report's *shape* for a joint fit; this WP touches no joint-fit code and no
`multi.py` reader. WP-1133 (a diagnostic names its view) adds a field to `Diagnostic`;
no conflict, but both touch `schemas/common.py`, so merge main before the schema commit.
WP-1339 (where the improvement lives) and 1335 (the report costs more than the fit) are
open under the same track; neither tiers a gate.

### Inherited

- **2026-12-28, from WP-1460: Layer 2 gives a false reason for a missing esd.** `COVARIANCE_DIRECTION_DISCARDED` is not
  reported where the discarded direction is one pair that a `FLAT_DIRECTION` finding already holds. `report/layer2.py`'s
  `t_reason` reads the missing esd's reason off that code alone. So for such a pair it falls through to "the data carry no
  gradient in this column", which is false: the data move both, and cannot tell them apart. Read in the code, not run. Two
  ways out: read `FLAT_DIRECTION` there too, or always report the discarded direction.

- **2026-12-26, from hunt 13: a texture the caller did not declare is seen before the atoms are freed, and
  the final report no longer says it.** Seven COD deposits whose intensities a March-Dollase r explains were
  fitted from the published structure with no `preferred_orientation`, by the structural recipe (Pawley for
  the profile, then `mccusker_structural`). The texture screen was read with the atoms held, and again after
  the plan had refined them.

  | COD | Rwp, no r → r (published) | atoms held: top axis, R², detected | atoms refined |
  |---|---|---|---|
  | 7714351 | 0.291 → 0.112 (0.113) | (001), 0.93, yes | 0.44, **no** |
  | 4343088 | 0.201 → 0.108 (0.096) | (100), 0.85, yes | 0.60, yes, no axis named |
  | 2242869 | 0.175 → 0.148 (0.125) | (100), 0.70, yes | 0.36, **no** |
  | 2300734 | 0.132 → 0.103 (0.079) | (101), 0.89, yes; (001) is third, 0.80 | 0.44, **no** |
  | 4341500 | 0.216 → 0.069 (0.036) | (001), 0.85, **no** | 0.59, **no** |
  | 2022377 | 0.094 → 0.084 (0.076) | (111), 0.55, **no** | 0.18, **no** |
  | 7712660 | 0.046 → 0.035 (0.036) | (10−1), 0.60, **no** | 0.35, **no** |

  The atoms take up the texture. In 7714351 one oxygen ends 1.5 Å from its place with B = 24 Å², and
  the actions offered are axial asymmetry and the profile widths. With r refined it is back within 1.6 of
  the published esds. Three deposits state their axis (2242869, 4341500, 2022377), and it ranks first in all
  three with the atoms held. Three state a March-Dollase correction without its axis. 2300734 states none,
  and r was refined there along (001), the one its own intensity table shows. The first four carry the action
  in `stage_reports` up to the cell stage, so `references/history.md`'s "a rung that names a cause the final
  report does not" is this case, behind a flag that is off. The last three miss `TEXTURE_DELTA_BIC`. A few strong lines hold the weight: from the printed
  ΔBIC, the effective count is about 5 of 76 reflections in 4341500 and about 8 of 510 in 2022377. Seven
  other deposits were read the same way (five state no texture, one says nothing, one states r = 0.97), and
  none was detected.

  *Options.* (a) `report()` also scores the texture at the coordinates the fit began from, with the scale
  refitted, and gives the action from there, naming that state. It has the same test and no new number.
  (b) The default plan keeps each stage's texture entry and the final report repeats one that has gone.
  (c) A skill line: read `report.texture` with the atoms held before freeing them. (d) Nothing.
  *Lean:* (a). A rough start raised no false alarm: five of the seven other deposits, their coordinates displaced at
  random by 0.1 and by 0.3 Å (standard deviation, scaled by a; four seeds each), gave none in 40 fits. It costs
  power instead. 7714351 is detected in one of its eight displaced starts, so the action helps a user whose structure is
  nearly right. *(Dated 2026-12-27: that count was of larger displacements than stated. The trial scaled each by a,
  so 0.1 Å along the 21 Å c axis was 0.35 Å. In true Å it is detected in 8 of 8 starts up to 0.1 Å and in 4 of 9 from 0.2
  to 0.5 Å. Built, and taken out the same day on Yue's word: the entries of that date.)* The three missed throughout are a separate question, about the threshold.

- **From WP-2348 (2026-12-23): `strain._GAUSS_NEWTON_ITERATIONS` fails the tier-1 route
  `2004-batch/rows.json` gives it.** *(Dated 2026-12-24: answered. The constant and the step
  limits went with the extraction; this file's entry of that date, under "The strain screen", has the new solver.)* That route asks for a test that the error of four steps
  stays under a stated bar. On overlapped patterns the reading does not settle with more
  steps. On 48 simulated runs with a planted axis (LaMnO₃, fluorapatite, acridine;
  `docs/wp/2348-probe/step_limits.py`), 3, 4, 6, 8 and 16 steps named it in 24, 28, 29, 28 and
  22. The rest named none, and none named a wrong axis. On one of the easier patterns (LaMnO₃ to
  20°, profile held) sixteen steps lost the axis in 5 of 8 noise seeds where four lost none. So the value is rietx's own (tier 3), and four is no worse than the others
  tried. WP-2348 tiered the extraction's step limits and left this row and
  `_QUOTABLE_WEIGHT_FRAC` here. If a dataset with a known strain direction arrives, test
  `_STEP_NARROW_FWHM` = 0.25 first: it beat 0.5 on these runs, 34 against 28. The extraction also holds inline numbers the table cannot
  see: `rcond=1e-6` in the per-reflection solve (WP-1335 replaces that solve),
  the 1e-6 step of its width derivative, `min_weight_frac` = 1e-6, and the quarter of the
  median that floors a weight in `_read`.

- **2026-12-22, from the issue triage (#2456, a bug): the wrong-cell suggestion prints a fitted
  offset as a lower bound, and it is not one.** `reindex_or_recheck_cell` (`layer2.py`,
  `reindex_action`) counts the misfitting regions that fail `outside_validity_radius` and prints
  "the worst measures ≥N×FWHM — a lower bound". On the reporter's held neutron pattern, whose cell
  was right, N was 57032587. It came from two regions at 156-162° that fail `gram_condition` as
  well, with a position coefficient of 6.9e7 ± 3e8.
  *Checked against the tree at cd0d18090* (Windows, `[dev]`) with planted errors on
  the LaB₆ fixture of `tests/test_fitreport_layers.py`:

  | planted | misfitting | far | far and ill-conditioned | fitted above the true offset, well- / ill-conditioned |
  |---|---|---|---|---|
  | cell × 1.004 | 15 | 8 | 6 | 0 of 2 / 0 of 6 |
  | cell × 1.002 | 15 | 12 | 8 | not read |
  | cell × 1.001 | 15 | 10 | 7 | 3 of 3 / 7 of 7 |
  | zero 0.05° | 15 | 10 | 6 | 3 of 4 / 6 of 6 |
  | zero 0.1° | 15 | 13 | 8 | 3 of 5 / 6 of 8 |

  The issue offers two fixes. Leaving the ill-conditioned regions out of the count would silence
  the suggestion in all five rows, where the planted error is real. Counting them and quoting the
  well-conditioned regions alone still prints a false bound: at cell × 1.001 those three read 0.98,
  1.99 and 3.73 FWHM where the truth is 0.65, 0.73 and 0.80. The docstring's saturation (0.03°
  fitted for 0.18°) holds on the × 1.004 row only.
  **Settled by Claude 2026-12-22** under the 2026-11-22 delegation on report text, checked blind
  (the picks agreed): the count stays as it is and the sentence prints no offset. It says how many
  regions have a *fitted* offset beyond 0.4·FWHM. Each region's coefficient, esd and gate failures
  are already on `report.attribution`. The alternatives were the issue's two. The same change
  corrects the claim in `reindex_action`'s docstring and in the skill row
  `references/abstention.md` § `outside_validity_radius` ("the offset is a lower bound"), with its
  two copies. `abstention_flavour` (`layer1.py`) prints no number and shares the count, so it stays.
  **Not fixed by this:** the reporter's right-cell fit still gets the suggestion. That is a false
  firing of the count rule, and it is evidence for class G of this WP's batch
  (`REINDEX_MIN_FAR_FRACTION`, `REINDEX_MIN_FAR_REGIONS`), which goes to the maintainer. PR #2455
  (open) edits the same function's `alternatives`, so build on it.
  *Superseded 2026-12-23:* the maintainer dropped the suggestion itself ("Drop both").

- **2026-12-19, from [2392](2392-approval-and-auto-modes.md) (an agent trial): three places the
  report slowed an agent.** The summary says "81 observed peak(s) match no reflection", and most
  of those rows are points on one broad hump near 5° 2θ. The lines that named the missing phase
  were buried among them, and both agents ran their own peak search. `rx.report.compare_freed`
  given two results raises `AttributeError: 'RefinementResult' object has no attribute 'result_'`,
  where it wants refinements (*refused by name since 2026-12-24*). `UnmatchedPeak.flank` is `None` on `unmatched_calc` rows, and skill
  rule 10 writes `flank.on_flank` without saying so.
- *(Done 2026-12-24, the eleventh entry.)* **2026-12-04, from WP-2334 (a pattern with no counts is refused by name): a
  Layer-0 region with no counts reports a local Rwp of 0.0.** `report/layer0.py`
  (`build_layer0`, the `local_rwp = ... if denom > 0 else 0.0` line) gives a region
  whose channels all hold zero counts `Region.local_rwp = 0.0`, which reads as a
  perfect local fit about a number nothing measured (WP-1076's class). WP-2334 made
  the whole-pattern case unreachable by refusing the pattern at every fitting door;
  a zero-count region inside a valid pattern (a detector gap written as zeros) still
  reaches it. The honest value is `None`. It changes `Region.local_rwp`'s type (a
  `SCHEMA_VERSION` note), `viz/plots.py`'s `{region.local_rwp:.3f}`, and the two GUI
  panels that format it (`gui/src/next/Report.svelte`, `gui/src/panels/Report.svelte`,
  `gui/src/lib/report.ts`, plus a rebuilt dist), so it was not folded into 2334.
- **2026-11-28, from the issue triage (#1849, a docs proposal): two report texts
  name no class of lines drawn narrower than it is.** Text only; no code path
  changes. Checked at `02341ffdb`. (1) `help.py` § `UnmatchedPeak.flank` (`:6839`)
  says "Four causes leave such a shoulder", and so do `docs/docs/concepts/report.md:32`
  and the `flank.on_flank` row of `docs/skill/rietx/references/abstention.md`. The
  reporter proposes a fifth: one class of lines broader than the profile draws it
  (magnetic satellites from a short correlation length, Rodríguez-Carvajal 1993,
  *Physica B* 192, 55-69, pp. 59-60; one hkl class under anisotropic size). Its
  signature is a lobe on both sides of each line of that class and on no other
  line, which tells it from a foreign line. The issue carries a proposed sentence.
  "Four" becomes "Five" in all three places in one change (Rule 5). The skill row's
  new clause is tagged `(Hypothesis: …)` with the paper as its source, since no rietx
  run has measured it. (2) `layer2.py:855-857`'s `increase_background_flexibility`
  rationale names an amorphous hump and an un-modelled broad phase as what a bent
  background hides. Line tails broader than the drawn profile do the same between
  peak clusters. The same two-item list is in the comment above
  `BACKGROUND_INCREASE_CAP` (`layer2.py:771`) and in
  `docs/skill/rietx/references/diagnostics.md:142`. Settled by Claude under Rule 3
  (feedback teaches, source outside rietx's runs): take both, in the report-text pass
  of this WP's tasks. The reporter's per-row "lobe on the opposite side" flag and a
  satellite width outside Rietveld are not part of it (#1065, #1089 hold those).
  2026-12-12: the text half landed ahead of the WP, PR #1917 (`89fbf7437`; both items; the WP's other tasks stay open).
- **2026-11-17, from WP-2005 (part 2, PR #1638): two of this WP's rows hold a `refine.py`
  code's tier.** `DATA_SUPPORT_LOW` fires on `optimize.statistics.OBS_PER_PARAMETER_MIN` and
  `_PREFERRED`, which quote McCusker et al. (1999) § 9 verbatim and are unaudited here. WP-2005
  proposes tier 2 for the code once those two rows are tiered (`docs/wp/2005-batch/batch.md`,
  class C). `MAGNETIC_WIDTH_MOVED_MOMENT` fires on `report.schemas.MAGNETIC_WIDTH_MOMENT_SHIFT_SIGMA`
  (class D, Mike's to rule).
- **2026-11-05, from the issue triage (issue #1411, item 9): three codes hang on the 3σ cut.**
  When this WP rules `MOMENT_SUPPORT_SIGMA`, the codes `SEQUENTIAL_MOMENT_ONSET`,
  `SEQUENTIAL_MOMENT_ONSET_UNRESOLVED` and `MOMENT_UNSUPPORTED` reopen with it.
  `SEQUENTIAL_MOMENT_HOLD` reads the same constant (`sequential.py`). The ruling is on the
  magnetic path, so it is Michael's under #1075.
  *Added 2026-12-28 by WP-2003 at its close:* he ruled the cut on 2026-12-27 (#1059, "The numbers all stay"). The rows of
  `SEQUENTIAL_MOMENT_ONSET_UNRESOLVED` and `SEQUENTIAL_MOMENT_HOLD` in `rietx._audit` still say they reopen with that ruling. Whether it
  settles their tiers is his to say. It is the last item open on issue #1411. WP-2003 also expected the bracket row,
  `SEQUENTIAL_MOMENT_ONSET`, to become a field and one summary line once the cut was ruled (its 2026-12-14 entry). That is not
  built, and the stored format is Yue's.
- **From WP-2054 (2026-11-05, PR #1430, issue #1106): a noise-only t on `BasisCoefficient`, an ask that is yours to answer.** Issue #1106 stays open for it, and it is a public report field, so what a reader gets goes to the maintainer. The reporter's comment of 2026-10-29 (no code, no threshold) fits the residual per peak region on the model's own net line P and its derivatives P′, P″, P‴, each with a counting-noise t not divided by the serial-correlation factor f. The terms roll up as a coherent z, an incoherent χ² and an rms t. Synthetic, from rietx's own forward model: axial asymmetry 0.02 with FCJ off, which Layer 1 read as position (rms t 4.6-5.0), shows shift rms 5.9-6.6 and odd rms 3.4-3.8 in 3 of 3. A 5 % high-angle second line, silent in Layer 1, shows odd rms 2.83-3.51. The null over 20 clean fits has the largest per-term rms at 1.32. Dividing by f biases the null low and eats the signal: the second line falls to 1.99-2.17 against 1.18. On four public patterns with FCJ refined every term reads far above N(0,1), and the odd term is one-signed on SRM 1976a (coherent z +31.5) and FAP (+16.3) with no net sign on SRM 660c (+0.5). So an always-present odd column would report something on most lab fits. The ask: a `t_noise` field beside `stderr` and `significant`, the per-term roll-ups printed ungated on both maturity branches, and `significant` untouched until this WP rules on the gates. It costs about 1.6 ms in `report()`, plus one extra run per additive fixed component, which reads a blank mismatch (2e-4 in d gives 3/3, its control 0/3). The reporter recommends the Layer 1 seat over a Layer 0 field, and states the tiers: the statistic tier 2 (Rao 1948 score test, Ramsey 1969, Turin 1960), the null tier 1, the region rule (4 % of peak height, at least 6 points) tier 3, and a BH q per region that never gates. Checked at d87c8cc91: `BasisCoefficient` carries `kind`, `value`, `stderr`, `significant`, `share`, and no noise-only t. WP-2054 took direction (b), which needed none of this.

- **From WP-1977 (2026-11-02, PR #1295, reworked to Yue's ruling of 2026-11-01): `build_report`'s `min_peak_sigma` (5.0) now sets two more levels, and Layer 2 reads them.** Layer 0 records on every `unmatched_obs` row whether the observed curve rises from it into a drawn peak (`UnmatchedPeak.flank`, measured by `report/layer0.on_drawn_flank`), using that same 5σ twice: the drawn apex's prominence and the deepest observed dip that still counts as unresolved. No row leaves the list. `layer2.layer0_actions` no longer counts a row with `flank.on_flank` toward `add_impurity_phase`, so the dip level decides which rows can buy that call. The default is at no declared seat, so the audit table cannot see it; tier it with the detection level when this WP seats `build_report`. On the twelve QPA round-robin fits and SRM 660c, 66 of 116 rows are on a flank, and the call left cpd-1b and SRM 660c with the apertures at 0. `THRESHOLDS_VERSION` went 1.13 → 1.14 for the new field and the withheld call. A bump this WP owes starts from 1.14.
- **From WP-1977's generality reviews (2026-11-01 and 2026-11-02, PR #1295).** The first review rated the drop of flank rows weak (kind 2 read as kind 1, no record), and Yue's ruling replaced it with the evidence field. The second review's tiers are in WP-1977's last handover entry; tier the flank test and its two 5σ levels here. The first judge also rated `EXTRA_PEAK_ON_REFLECTION`'s 0.08° window weak, unmeasured on both sides; its proposed check is a declared peak 1-3 FWHM from a strong unresolved reflection, reading whether the peak's area trades against the phase scale.
- **From WP-2003 (2026-10-26, fourth session): three sequential thresholds were removed under your version number.** `DISCONTINUITY_FACTOR` (5.0), `DISCONTINUITY_SIGMA` (3.0) and `MIN_POINTS_FOR_DISCONTINUITY` (5) went with `SEQUENTIAL_DISCONTINUITY` (2003's batch C4; the statistic is now `SeriesResult.steps`, no threshold). None is quoted by name in `report/schemas.py`'s `THRESHOLDS_VERSION` history, but the 1.9 bump treated the sequential `WIDTH_GROWTH_*` constants as covered, and every `SeriesResult.provenance` stamps `report_thresholds_version`. Nothing was bumped in 2003: fold the removal into the one bump this WP owes with the width-growth ruling, and name it in that bump's history line.
- **2026-11-17, from WP-2081: the two items below are landed, and no width-growth field was added.** The maintainer ruled `SEQUENTIAL_WIDTH_GROWTH` removed on 2026-11-16 (`docs/milestones/series.md` § Ruled after the open), on the grounds that the width trajectory and each pattern's GoF are already on the result. That ruling supersedes C7's record field and issue #1212's proposal for it. WP-2081 removed the code, its suggestion and the three constants, and bumped `THRESHOLDS_VERSION` to 1.15 with a history line naming both this removal and 2003's `SEQUENTIAL_DISCONTINUITY` one. This WP still owes its own bump for the rest of its inventory.
- **From WP-2003 (2026-10-26, third session, PR #1169): the width-growth ruling is yours to land, under the one `THRESHOLDS_VERSION` bump.** Ruled 2026-10-26 (`2003-batch/batch.md` C7; the maintainer delegated the rulings to the session's judgement against DESIGN.md § Rules): `SEQUENTIAL_WIDTH_GROWTH` and its suggestion are removed and the statistic becomes a record field with no threshold, since its three tier-3 constants (`WIDTH_GROWTH_FACTOR`, `WIDTH_GROWTH_GOF_FACTOR`, `WIDTH_GROWTH_SIGMA`, `sequential.py:281`, `:299`, `:305`) decide whether the code exists, on one real family (silent on CPD; fired on #451's soak, its width planted). The field carries each pattern's `rung` (clash X6: an escalated pattern's width step is a cold fit's). `_WIDTH_SUFFIXES` is tier 1, no row. Nothing was bumped in 2003; the rows in `2003-batch/rows.json` carry the ruling and name this WP. Separately, WP-2037's ask that `SeriesResult.summary` become a declared seat was not taken up in 2003.
- **From WP-2037 (2026-10-24, second session, PR #1145): a seat of yours, and the suite's alarm numbers.** `rietx.refine.Refinement.summary` is now a declared default seat owned by this WP (`_audit.DEFAULT_SEATS`), its five defaults rowed by 2037: `levels` caller-tier, `deliverable`/`plot`/`plan`/`report` answer-invariant (`tests/test_termination_view.py::test_summary_leaves_the_result_as_it_found_it`). `plan=None` skips the plan-stage veto (the free-path veto stands) and ignores the plan the last `fit()` ran (`Refinement._last_plan`, which the same summary prints as the protocol run), so a suggestion for a parameter an earlier stage freed can print as active; whether `None` should mean `_last_plan` is this WP's report decision. The generality judge also asked that `RefinementResult.summary` (and, for 2003, `SeriesResult.summary`) become declared seats: their `deliverable=`/`levels=` defaults are unseated though `print(result)` is the more-read path. `tests/suite_alarms.py` pins the eight `rietx compare` standards' firing table (`tests/data/suite_alarms.json`, written darwin/arm64, a prompt never a verdict); a retier here that moves a code's firing re-pins it with `python -m tests.suite_alarms --write`.
- **From WP-2037 (2026-10-24, first session): the response column is installed; fill it as each code is tiered.** `rietx._audit.Row` has `response` (the level the reader owes; `tests/test_audit_table.py` holds it equal to every raise site's literal `level=`), `responds` (one sentence; a `warning`'s must name a result number or a plan outcome, `rietx.purposes.RESULT_NUMBERS`/`PLAN_OUTCOMES`) and `scope` (the purposes a code with no `where` bears on, or `("all",)`). Filling a row means deleting its line from `RESPONSE_BASELINE` (253 at landing). Four rows are filled as the worked example: `FLOOR_HIT`, `PATTERN_UNDERSAMPLED` (scope `qpa, structure, microstructure, calibration`), `RESOLUTION_UNCONSTRAINED`, `SITE_SNAPPED_TO_SPECIAL_POSITION`, all with their tiers left unaudited. **20 codes raise at more than one level or at a computed one**, and 8 more through a helper `docs/reference_pages.diagnostic_index` cannot read (the list is in `test_audit_table.py`'s level test docstring); each takes a response only once split into two codes, since a level is never a threshold. WPs 2005-2007 inherit the same column. The silence-fixture registry is 2037's next item and not yet built.
- **From WP-2037 (2026-10-23, at filing): `FLOOR_HIT` on a freed extinction is a plan question, and every code this WP tiers also takes a response.** The skill's worked default on FAP (`examples/skill_worked_default.py`, `mccusker_structural`, a lab powder) frees `phases.0.extinction` and reports `FLOOR_HIT` on it at ρ = +0.057, a warning about a parameter the plan had no reason to free; whether the plan frees extinction on a Bragg-Brentano powder is this WP's to rule, not a level question. And once 2037 lands, `_audit.Row.response` (`warning`/`error`/`info`, one sentence on what the reader does) and `Row.scope` (for a code with no `where`) are filled here for each code as it is tiered, with a silence fixture per warning code; the meta-tests are 2037's.

- **From WP-2002 (2026-10-23, 9th session, PR #1113): an infinite anisotropy is quoted as 10⁶.** `report.strain` divides the broadest fitted strain width by the narrowest (`strain.py` ~390) and caps the ratio at 1e6 (~399). With WP-2002's width twin hold the instrument keeps its stage-start Y, so on CPD corundum one reflection's specimen width clips to zero and `StrainAnalysis.anisotropy` reads 1000000.0 at r² 0.079, `detected` False. The GUI shows the ratio only when `detected`, so no user saw it; `tests/test_acceptance_stephens.py` dropped its `< 6` bar, which had ridden the flat split since WP-1930. An undetected fit's ratio is noise, and a zero denominator has no ratio: `None` there, or the field withheld unless `detected`, is the honest empty state. Also: `docs/docs/reference/refinement.md` rendered at 49 9xx of its 50 000 characters after this session added `StageResult.width_twins_held` (a few table rows were tightened to fit), so the split the 8th session asked for is now owed before any further row.
  *2026-12-08, from the issue triage (#2105):* the cap's empty state moves to WP-2348, which
  reworks the same lines of `analyse_strain`'s verdict step on a planted-anisotropy fixture.
  Tick it here when WP-2348 lands; the reference-page split above stays here.
  *2026-12-09, WP-2348:* done. A zero width along a quotable direction now leaves
  `StrainAnalysis.anisotropy` and both hkl fields `None`, and the 10⁶ cap is gone.
  Where the zero came from a refined Y holding the specimen's strain, the arm reads
  the whole tanθ width instead (`instrument_y_included`).

- **From WP-2002 (2026-10-23, 8th session, PR #1113): two loose ends of the review.** (1) `docs/docs/reference/refinement.md`'s § Held parameters describes the start-of-stage hold and the release, never the collapse restore that `StageResult.collapsed` now records; three sentences there pushed the built twin to 50 279 characters, over `tests/test_manual.py`'s 50 000 cap, so the page needs splitting before the collapse can be explained on it. (2) `strategy.suggest.SUGGEST_SEED_ROUGHNESS` and `SUGGEST_SEED_STEPHENS` are aliases of `strategy.staged.ROUGHNESS_SEED` and `STRAIN_SEED_PPM` since B14's lift, yet keep rows of their own: the roughness one on `UNAUDITED_BASELINE`, the Stephens one at tier 3 repeating its source's evidence. They seed a suggestion's verify probe, whose own start was never measured; tier them as the probe's, or fold each into its source's row.
- **From WP-2002 (2026-10-23, 8th session, PR #1113): 2002's rows settled.** The holds the report's rival fits run are settled; `StageResult.collapsed` now tells a collapse restore from a start-of-stage hold, which `PHASE_UNCONSTRAINED`'s message could use. This WP still waits on 2003.

- **2026-10-23, from [1341](1341-a-joint-fit-has-no-report.md) (closed): the joint report's open work is now WP-2028's.** This WP's fence (Context, "Fences with open WPs") and its Non-goals row "The joint-fit report: 1341" name a WP that closed today. What 1341 left open, the joint fit's guards reading every histogram's table, a hold made in some patterns, WP-1523's test on the joint path and fit-level findings beside their histogram, is [2028](2028-a-joint-fits-guards-see-every-histogram.md)'s. 2028 carries the tier-3 and `THRESHOLDS_VERSION` rule this WP sent 1341 on 2026-10-18. The fence stands with 2028 in 1341's place.
- **From WP-2002 (2026-10-22, 6th session, PR #1085): the report reads two models.** `report._reading_models` takes Layer 1's misfit from a model at the closing stage's precision and the shapes it is fitted with (the derivative bases, and the windows the texture screen shares a point's misfit over) from a twin at `WINDOW_AREA_TOL`, compiling whichever the caller's model is not (4-19 ms against a 0.24-1.57 s report). `build_report` takes `instrument=` beside `structure=` for it, and without both reads the one model as before. It is a heuristic of this WP's subsystem with no table row (an ordering of two compiles, keyed on `CompiledModel.window_area_tol`). Measured while choosing it: shapes at the closing precision read an impurity as texture (0.35) and lost zero shift from displacement (the closing FCJ rule's asymmetry column beside 90°, |cos| 0.9986 with position); a misfit at the declared precision sent a displaced specimen to axial asymmetry (that rule leaves 5.6e-3 of a peak's maximum). Every report before WP-2002 read a declared-precision model against real data, so the second misreading was latent on real fits, unmeasured.
  *7th session (2026-10-22).* `build_report` now refuses a non-Pawley `model=` without `structure=` and `instrument=` (`TypeError` naming them), so the one-model reading is gone. A fit run with `closing_window_tol=None` keeps its misfit read at the closing precision: on the fluorapatite and cpd-1a fitted that way, both readings printed the same report, passed the same regions with the same leading shape and suggested nothing (WP-2002 `rulings.md` § Ninth round). The two-model reading is still a heuristic of this WP's subsystem with no table row.

- **From WP-2002 (2026-10-21, 4th session): tier 2 names seven programs.** `docs/milestones/generality.md` § The rule's tier 2 now reads "by default in an established Rietveld program": GSAS-II, FullProf, TOPAS, RIETAN-FP, BGMN, MAUD and EasyDiffraction, the list rietx-bench runs (the maintainer's instruction). A row resting on a program default names the programs it checked and what each does; a program doing otherwise by default is a dissenter, one without the feature is neither. What each does on peak windows, staging, roughness starts, width limits, dispersion, solver, mode and background seed is in `docs/practice.md`; where each program's manual or source sits is in the maintainer's memory (`foreign-code-sources-on-disk`), and rietx-bench's `tools/` holds BGMN, MAUD, RIETAN-FP and EasyDiffraction's environment beside GSAS-II and FullProf.
- **From WP-2002 (2026-10-20, PR #1050): `Statistics.esd_inflation` is not the factor the esds carry.** It re-measures the Bérar-Lelann f at the result's own compile, while the esds carry the f of the solve's last residual (now `LSQOutcome.esd_inflation`; on any row it is `RefinedParameter.stderr / stderr_uncorrected`). Measured 2026-10-20: 0.07 % apart on NAC Rietveld, 0.75 % on NAC Le Bail, 4 % on a joint fit weighted 1:4. Two readers treat it as the applied factor: the CIF exporter (`io/exporters.py:458-461`, "multiplied by") and `examples/srm660c_lab.py:96`. Making the statistic the solve's factor moves the profile-interval cut and `solve_magnetic`'s N/f² count slightly; the maintainer has not ruled.
- **From WP-2002 (2026-10-20, PR #1050): `report.layer2.predict_then_verify` runs on `_trial()`.** It used `branch()`; the change keeps a rival fit from paying the automatic moment-angle interval, and the trial leaves no history node.
- **From WP-2001 (2026-10-19, PR #1047).** The table is `src/rietx/_audit.py`; this WP's rows are the ones `_audit.WALKED` and `_audit.DEFAULT_SEATS` map to 2004, plus the codes and suggestion rows of its subsystem. Auditing a row means giving it a tier and evidence in place and deleting its line from `UNAUDITED_BASELINE`; `tests/test_audit_table.py` fails until both are done. The walk sees module-level numbers and tuples of numbers only, so a number held in a dict, list or array is audited here by hand: `report.texture._R_GRID` is one.

- **From WP-2002 (2026-10-19, PR #1050).** 2002's batch class B13 proposes handing 15 rows to this WP, pending the maintainer's ruling: seven `background.diagnostics` constants that feed `diagnose()`'s fields and no code (`COVERAGE_*`, `CUTOFF_*` except `CUTOFF_MIN_DEG`), the four `optimize.identifiability` report caps, `refine.MAGNETIC_TICK_PURITY` (its comment at `refine.py` ~768 disagrees with its code at ~7020), and `optimize.statistics.EFFECTIVE_OBS_ALPHA`, `OBS_PER_PARAMETER_MIN` and `OBS_PER_PARAMETER_PREFERRED`. The table: `2002-batch/batch.md` § The B13 hand-off table.

- 2026-10-31, from the issue triage (issue #1212): the width-growth record
  field C7 asks for has the blind spot of the code it replaces. On a synthetic
  chain where a vanishing minor phase broadens into an unmodelled broad
  component (LaB6 plus a cubic perovskite whose lines sit within 0.3 % of
  LaB6's, the issue's script), its `lor_strain` grows from 0.041(7) to
  4.53(2.29), 110×, while GoF rises 1.00 → 2.98 and its fraction climbs to
  18.8 wt % against a truth of 0. `SEQUENTIAL_WIDTH_GROWTH` stays silent
  because the growth test asks for more than 3 combined esds (4.49 < 3 ×
  2.29), and a runaway width is a flat direction whose esd grows with it. A
  slightly weaker phase at the start also fails the reference test (value >
  3σ), and the trajectory is then not judged at all. Checked against the tree
  at d87c8cc91 (`[dev]`, macOS arm64): the issue's script reproduces its table
  to the printed digits, and the series codes are
  `SEQUENTIAL_PERSISTENT_FINDING`, `SEQUENTIAL_RESEED`,
  `SEQUENTIAL_RWP_OUTLIER`, with no width-growth finding. Both tests are in
  `sequential._width_growth_diagnostics` (~line 2671: the reference's
  `value[k] > WIDTH_GROWTH_SIGMA * sd[k]`, the growth's `grown >
  WIDTH_GROWTH_SIGMA * combined`). The issue proposes, for this WP's field:
  take the reference as the first finite positive width and record whether it
  was measured, rather than skipping an unmeasured one; carry the width ratio
  and the GoF ratio as the primary columns, and the growth in esds as a
  secondary column with the note that a runaway width's esd grows with it. It
  reports that WP-1465's survey has no existing series pass GoF 1.14 against
  its first pattern, so relaxing the reference should move nothing on the
  suite; that needs a re-count on the tree. It also measured three default
  width bounds (physical limits, the flag thresholds as bounds, a ±10 % band
  per pattern) and agrees with 2003's B9 ruling that none should be a default:
  each either misses the case or clips a real 2-3 nm phase.

- 2026-10-31, from the issue triage (issue #1215): the issue asks for no
  change to `too_stiff` beyond printing the analytic null beside the
  off-region pair (text only, carried by the new residual-structure WP). It
  measured `too_stiff` silent on a hump of 0.1, 0.3 and 0.6 × mean background
  and firing at 1.2 × on a synthetic capillary family, where the fitted
  background's bulge above its own hull read 2.3 / 9.8 / 41 / 82 %. Not re-run
  here.

- **2026-12-22, from WP-1998 at its close (found by WP-2102, 2026-11-05): Layer 2 can suggest a
  parameter the intensity mode force-fixes.** `layer2.py` offers `refine_scale`
  (`phases.*.scale`) and `refine_biso` (`phases.*.atoms.*.biso`) from an intensity trend, and
  nothing in `report/` reads the mode's holds. In a Le Bail or Pawley fit both paths are held, so
  freeing either moves nothing. On 2026-11-05 a Le Bail fit of `two_patterns[0]`
  (`tests/test_multi_histogram.py`, Rwp 0.042) offered both. At `d3ee6cddd` that fit offers
  neither, and nor did eleven variants of its plan and mode, so a test has to plant the trend. It
  is the sibling of the displacement task below, which is keyed by geometry.
  *Fixed 2026-12-24:* neither is emitted, nor named as an alternative, where the mode fixes it in every phase.

## Non-goals

- The holds the rival fits run: 2002.
- The width-growth thresholds' *rulings*: 2003 measures, this WP bumps the version.
- The joint-fit report: 1341.
- `Diagnostic` codes raised outside `report/` (`refine.py`'s 61): 2005.
- A new Layer-1 template or a new action kind.

## Tasks

- [x] Inventory: one row per gate, action kind, abstention kind, template and constant
      under `THRESHOLDS_VERSION`, with what it withholds or asserts and what the caller
      sees without it.
- [ ] Tier each row per part; for the three quoted screens, open the paper and record
      whether it sets the band or the band is ours.
- [x] Register and run the `eval_report_agent` round for the contested demotions: waived by the
      maintainer on 2026-12-23 ("3, skip it").
- [x] The twelve limits behind sentences (`CONTENTS_*`, `LEBAIL_GAP_NOTABLE`, the exchange pair,
      `RIVAL_DECISIVE_MIN_CHI2_RATIO`, `RESOLUTION_LIMITED_*`, `COLLECT_DATA_CONFIDENCE`) become
      numbers, and `HIGH_CORRELATION` becomes `info` (its brief's option (a), `2005-batch/rulings.md`).
- [x] The suggestions `reindex_or_recheck_cell` and `increase_background_flexibility` are gone
      ("Drop both", 2026-12-23), and the nine Layer-1 limits are dated ("Stay silent").
- [x] An impurity suggested on noise: a hump under a stiff background raises the residual, noise on it
      clears the 5σ peak floor in 146 places, and `add_impurity_phase` reads 0.90 on a specimen with no
      impurity (`test_stiff_background_reports_the_misfit_between_the_peaks`). The suggestion is gone and
      the 146 rows are 3 (ruled 2026-12-24, that date's fourth entry).
- [x] The clash table: gates that read the same misfit, the background screen against the
      Layer-0 peak-cluster regions (WP-1055), abstention against maturity (entry of 2026-12-24, third).
- [ ] The batch to the maintainer, each brief opening with its stakes line (the record
      § The rule, 2026-10-20); rulings dated into the table.
- [ ] Approved demotions; the `THRESHOLDS_VERSION` bump once, with 2003's rulings folded
      in; the eval fixtures that pin the version updated in the same commit.
- [ ] Goldens re-pinned only if no further from reference; the FAP report golden and the
      slow NAC golden regenerated once, on the final tree.
- [x] A refused `allow` is reported, never dropped (ruled by the maintainer 2026-10-24,
      `docs/milestones/generality.md` § The rule, clause 4). A caller's `levels=` map keeps
      errors unlowerable, but today an `allow` on a diagnostic raised as an error is ignored
      in silence. `schemas.results.diagnostic_view` gives that row `override=None`, and
      `_diagnostic_header` counts only the rows a map set. Report it in the diagnostics
      header beside "N set by levels=" (for example "1 allow refused: an error stays an
      error"), in the three `summary()` methods and in `usable_under`'s docstring. A test
      covers an `allow` on `MODEL_FAR_FROM_DATA`. The low-count case that makes this matter
      (Rwp > 0.8 on a well-fitted pattern averaging under about 1.6 counts a channel,
      inferred) is that code's threshold, which WP-2005 owns. *(Dated 2026-12-24: the low-count case is
      gone. PR #1577 replaced the 0.8 bar, and no correct Rietveld fit at 0.05 to 1 counts a channel is flagged. What
      can still be flagged is a correct but weak phase in Pawley or Le Bail.)*
- [ ] Tests + PNGs; the fast count moved by exactly the tests added.
- [x] `layer2.py`'s impurity-cap action (~713) and `reindex_or_recheck_cell` (~1022) name
      `refine_sample_displacement` among their alternatives on every geometry, a parameter
      force-fixed outside Bragg-Brentano (found by the inventory, 2026-12-20). Key them by
      geometry as `_POSITION_ACTIONS_BY_GEOMETRY` is, once Mike's PR #2248 (same file) lands.
- [x] The batch summary's half of task 8: `diagnostics_summary` counted a refused word as
      "set by levels=" and said nothing of the refusal. The new public field is
      `DiagnosticsSummary.refused: dict[str, str]`, code to refused word (Yue, 2026-12-22,
      "go on all", on option (a) of the 2026-12-20 entry's question).
- [x] #2456: `reindex_or_recheck_cell` prints no fitted offset; the "lower bound" claim goes from
      the docstring and the skill row (Inherited, 2026-12-22). A test plants one ill-conditioned
      far region and reads the sentence.
- [x] The report's Le Bail gap is measured on a settled partition, and `LEBAIL_GAP_CYCLES` is
      removed (2026-12-23, from the inventory's route: a stated-bar test on a heavily
      overlapped pattern, which the five cycles failed).
- [x] Three of the four items under "Defects found, not fixed" in the 2026-12-23 (latest) entry: the
      strain screen's unconverged solve, the texture axis at the grid's end, and the planted-texture
      measurement (2026-12-24).
- [x] The fourth: the match window in line widths. Gone instead: the report lists every residual
      peak and matches none (2026-12-24, eighth, part two). Branch `wp2004-match-window` is superseded.
- [x] The strain verdict's three limits (`STRAIN_MIN_R2`, `STRAIN_MIN_ANISOTROPY`,
      `STRAIN_MIN_REFLECTIONS`): removed with `StrainAnalysis.detected` (the 2026-12-24 entry, eighth).
- [x] The impurity rows (`IMPURITY_*`, `SHIFT_*`): gone with their suggestion (ruled 2026-12-24, that
      date's fifth entry).
- [x] `EXCHANGE_MIN_LOADING` and `SOFT_MODE_MIN_LOADING` (2026-12-24, fourth). Deciding off every
      loading was refuted: it names partners that supply nothing, and it leaves no mode out of any
      pattern's view. Both floors stay, tier 3.
- [ ] Skill: none here. List each `references/judging.md` (5 546 words) and
      `diagnostics-reading.md` row that names a demoted gate, for 2008 (DESIGN.md § Rules,
      3; the record § Decisions, the skill's role).

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_audit_table.py -q          # no report/ row at unaudited
.venv/bin/python -m pytest tests/test_fitreport_layers.py tests/test_report*.py tests/test_localisation.py tests/test_body_misfit.py -q
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m pytest -n auto --dist loadgroup                # once, final tree
```

The handover carries the eval round's cells (registered first, reported split where
split) and the version bump's diff.

## References

- `docs/milestones/generality.md`; WP-1055, 1069, 1071, 1072, 1076, 1118 (the gates'
  history); 1303 (the v1.3 eval); 1985 (the explanations).
- Altomare, A. et al. (1995). J. Appl. Cryst. 28, 738–744; McCusker, L. B. et al. (1999).
  J. Appl. Cryst. 32, 36–50; Kass & Raftery (1995); Schwarz (1978).

## Handover log

### 2026-12-27 (last of the day) — the preferred-orientation suggestion is taken out (ghostshift runner)

**Ruled by Yue, 2026-12-27:** drop, asked whether to keep the suggestion to refine preferred orientation or to drop it "if rietx should never suggest a correction the user hasn't turned on". It applies his ruling of 2026-11-04 (WP-1944) to this suggestion and covers no other.

- `refine_preferred_orientation` leaves `ActionKind`, and `texture_actions` goes. A stored report that holds it opens without it.
- `FitReport.texture` keeps every field, and the limits it reads stay, since `detected` and the ranking read all of them.
- A stage report no longer computes the texture. It has no field for it, and only the suggestion carried it there.
- An abstained report now suggests nothing, because this was the one suggestion that did not rest on Layer 1.
- A phase that declares the block with r fixed loses the line too, and in the GUI the Apply button that freed r. `FitReport.texture` still shows what remains beyond that r.

**Next.** WP-1974's third task, a suggestion that names a harmonic order, was not part of the question.

### 2026-12-27 (night) — the line with the three largest atom shifts is taken out (ghostshift runner)

Settled by Claude through the decision funnel, checked blind.
`summary(deliverable="structure")` no longer prints the line, and `geometry.atom_shifts` goes with it.
Grounds: the number does not tell one fit from another.
Four of 14 sound deposits read 1 to 2 Å, from a hydrogen or a split site.
The history tree's `diff(a, b)` already gives the change of each coordinate.
The entries below keep the measurements.

### 2026-12-27 — numbers nothing read, and the score on a suggestion, taken out (ghostshift runner)

Yue, 2026-12-27, of the list of judgements rietx could drop: "10-13: drop them."

- **10.** `rx.diagnose` loses `coverage_regions` (with `CoverageRegion`, `COVERAGE_INFLATION_THRESHOLD` and `COVERAGE_SMOOTH_DEG`), `n_peaks`, `peak_density_per_deg`, `peak_fraction` and `noise_sigma_median`; `FitReport.cumulative_chi2_breakpoints` and the code `EXTRA_PEAK_ON_REFLECTION` go too. Nothing in rietx read any of them, so no computation was kept in private. `counting_coverage` returns the plateau alone. `LAYER0_MATCH_TOL_DEG` has one reader left, the indexing count (Mike's).
- **11.** `SuggestedAction.confidence` goes, with its caps and discounts. The list follows `TrendAnalysis.misfit_share`; within a trend the best-fitting shape is first, and `refine_profile_widths` stays after the sample terms. Settled by Claude: "listed apart" is the end of the one list, with no new field, because the share is already on `FitReport.trends` and in each trend's rationale. Alternatives: a `chi2_share` field on the action, or a second list. The closed-loop test now refuses an action whose trend is not separable, where it read the 0.3 cap.

### 2026-12-27 (last) — the texture reading at the starting atoms and the shifts' field are taken out (ghostshift runner, batch 30)

**Taken out on Yue's word, 2026-12-27:** "where did this come from? my lean is against". Nobody had asked for the check. An agent
built it after one published pattern, COD 7714351, where the refined atoms hid a texture. What went: `FitReport.texture_at_start`,
the suggestion read from it, and `build_report(start_values=)`. `FitReport.atom_shifts` and `AtomShift` went with it, an agent's
addition too. The line that prints the three largest atom shifts stays. The two entries below keep the measurements.

### 2026-12-27 (later) — the atom shifts are a field (ghostshift runner, branch `ahead-1227`)

*(Taken out the same day: the entry above.)* One commit, which reverts alone. `FitReport.atom_shifts` lists
one `AtomShift` (`phase_index`, `atom`, `shift` in Å, `stderr`) per refined atom, largest first, from `geometry.atom_shifts`.
`Refinement.report()` fills it, and the printed line reads its three largest, so the summary's text does not change.

**Settled by Claude, checked by a second agent** (which could see the code): a refined atom that did not move is a row of 0 with no
esd, since without it the atom would look unrefined. `None` means that no start is known, and `[]` that no atom was refined.

**Not generalised.** A joint fit's report and a series entry know no start and hold `None`.

### 2026-12-27 — the atoms' shift is printed, and the texture is read where they began (ghostshift runner, branch `texture-at-start-1227`, on `hunt13-1226`)

Answers the hunt 13 item under § Inherited. Two parts, and the second, fc079e2b09, reverts alone.

**1. The structure summary prints the three largest atom shifts** from the coordinates the fits began from, in Å with
esds (`geometry.atom_shifts`). No field, no limit. **Settled by Claude as a printed number under the 2026-11-22
delegation, checked blind.** The blind check would also put the number in a result field. That was built and taken out the same day.
No existing code speaks of a shift, a bond length or a contact: on COD 7714351 the oxygen ends 1.72 Å from another oxygen
and what prints is about negative Biso, polarisation, axial divergence and widths.

**2. `FitReport.texture_at_start`, taken out the same day (the first entry of this date)** (a new field name, and a limit firing a suggestion in one more
place). The same check and limits, with the atoms' coordinates put back and all else at the answer, on a phase that
declares no texture. Fits with no texture in the model:

| Fits | n | detected at the answer | added at the start |
|---|---|---|---|
| 7 textured deposits, starts up to 0.1 Å off | 56 | 8 | 15 |
| the same, 0.2 to 0.5 Å off | 63 | 9 | 4 |
| 14 deposits with no texture, 0 to 0.5 Å off | 238 | 0 | 0 |
| simulated, March r 0.5 to 1.4, eight structures | 768 | 230 | 230 |
| simulated, r = 1, with model errors and rough starts | 192 | 0 | 0 |
| the package's standards, brucite's undeclared texture among them | 8 | 0 | 0 (fluorite has no atom to move) |

The simulated rows also put the starting Biso back, which the shipped check does not. On the deposits the two detect
equally often (25 fits each), and the Biso names an axis more often (9 against 3).

Following it: on the four detected deposits Rwp falls to 0.100-0.148 (from 0.131-0.291), and the worst heavy atom goes from
0.13-1.47 Å off the published place to 0.04-0.33 Å. Of the 230 simulated cases 207 had an atom more than 0.1 Å off. With r freed
after the atoms, the preset's order, 98 stay off from the first start and 119 from the end. With r freed first, 33 do.
That is evidence for `ahead-texture-order`. Goodness of fit rose in one refit of the 690.

**Not generalised.** A joint fit's report and a series entry read no start. A reopened project has no record of one, so both
parts are absent there. 2022377, 4341500 and 7712660 are missed either way: the limit's question, still open.

### 2026-12-26 (hunt 10, L1) — `suggest()` ranks the polarisation fraction and does not pick it (ghostshift runner, branch `feedback-ranking-1226`, its last commit)

K is fixed by the beam optics, and a wrong Biso, absorption or roughness raises the same gain on it. Where K is in the leading
group, `best_or_none()` is now `None`, and the sentence says to set K from the optics, fix it and ask again. **Settled by Claude
under DESIGN-RULES Rule 1 and "never a confident wrong singleton", checked blind.** The commit, 50e687c755, reverts alone.
Right / wrong / no pick, the plant being the truth:

| Fits | K a candidate, as before | K not a candidate | K ranked, no pick (built) |
|---|---|---|---|
| Biso wrong, 12 simulated and 73 public | 46 / 27 / 12 | 72 / 7 / 6 | 46 / 5 / 34 |
| its imitators, 38 simulated | 3 / 18 / 17 | 0 / 22 / 16 | 0 / 4 / 34 |

Rerun on 2026-12-27 with the entry below taken out: the last two columns came back the same on the imitators, and the built one
has the same 46 right and 5 wrong where Biso is wrong. The 3 right picks lost are fits whose planted error was K. The blind `decision-check` chose the built form over taking K out,
as a lean, because taking it out names Biso where the cause is absorption or K. `generality-review`: it holds. The wavelength and
the emission-line weights are instrument facts too and were not generalised to.

### 2026-12-26 (hunt 10, L2 and the seven) — a wrong Biso is named after the scale has refined (ghostshift runner, branch `feedback-ranking-1226`, on `hunt10-1226`)

*Taken out on 2026-12-27, a proposal, by Claude.* Nobody asked for it, and it also fires on 17 of 19 fits whose cause is something
else. `refine_biso` reads as before this entry. The share in `suggest()`'s sentence stays.

**The written design is changed for one template.** v0.2 (`f53f8daea2`) fitted every angular template alone through the
origin, since a joint fit gave a 0.02° zero as a 1.8° constant cancelled by a −1.8° cosθ. That is the position family,
correlated above 0.98. For intensities a free phase scale takes the mean of the errors, so what a wrong Biso leaves crosses
zero mid-range and a line through the origin cannot follow it. `sin2_over_lambda2` is now fitted beside a constant where a
scale of any phase was free, from four regions so that two are spare as before (|r| about 0.9). With every scale held it
is fitted alone, as before: always fitting the pair ranked `refine_biso` over `refine_scale` where only a held scale was wrong.

`refine_biso` offered with Biso held; the plant is the truth. Of 114 simulated cases, 40 are hunt 10's and 74 are
new, written before any fit. The public patterns are development data (no SRM 1979, no sealed file). The two cases not in the
table are hunt 10's controls, whose Biso starts 0.15 to 0.2 off; one is now named:

| Cause | Fits | Before | After |
|---|---|---|---|
| simulated, Biso wrong | 12 | 1 | 12 |
| public, every Biso set wrong (+1, +3 Å² or to 0.02) | 73 | 20 | 34 (30 abstain) |
| absorption, thin plate, roughness, overspill, polarisation, extinction | 19 | 3 | 17 |
| other causes | 37 | 3 | 3 (each a true Biso error of 0.15 to 0.2 in the start) |
| simulated, right | 44 | 0 | 0 |
| public, at its own answer | 25 | 1 | 0 |

Half the slope gives the planted Biso error within about 35 %. The imitators cannot be told apart, so the suggestion names them,
its confidence stops at 0.3, the cap an inseparable trend already had, and it gives the implied error in Å². The
printed unit, Å⁻²·rel, was wrong. *(2026-12-27: the suggestion was taken out, and the unit is corrected on its own in batch 30. The error is
dimensionless and sin²θ/λ² is in Å⁻², so the slope is in Å².)* The harness of `2017-batch/pass_20261226_report.py`, which holds the scale, still
reads 28 abstained, 36 of 70 listed, 23 first and 118 others, so the audit rows quoting it stand.

**The seven other misleading first suggestions** (wrong element twice, missing atom, tetragonal cell, doubled cell, undeclared
texture twice) have one thing in common: the cause is no parameter of the model, so `suggest()` can only lead with the nearest
held one. Repaired: its sentence gives the gain as a share of χ², 4 to 16 % in five of them. Not repaired:
- no share separates them. The two wrong elements read 17 and 44 %, against 17 to 80 % where the leader was the cause;
- `suggest(report=…)` does not say that the report's own leading action (texture) matches no candidate. Its docstring calls
  that an expected disagreement;
- `suggest()` gives a leader on a report that abstained as immature (the tetragonal cell).

**Settled by Claude**, checked blind (`decision-check`): the constant only beside a free scale, with the cap and the named
causes (alternative: drop the action and keep the trend); the share printed with no threshold (alternative: withhold a small
one). The brief given to the checker labelled the union of the first two rows, 85 fits, as public patterns.
`generality-review`: both hold. Its wording fixes are in, and `separability_ratio` keeps comparing residuals.

### 2026-12-26 (hunt 8) — the residual-peak line says how far the peak is from a reflection (ghostshift runner, branch `hunt89-fixes`)

The line ends `…, 39.0 FWHM from the nearest reflection`, from `ResidualPeak.reflection_offset_fwhm`. Settled by
Claude, blind-checked. `background.off_region_chi2_reduced` was asked for on the `qpa` summary too, beside the
absorption row. It was built and taken out: the between-peaks sentence was removed this week, and the ruling of
2026-11-21 says a removed verdict leaves its number in a field and prints nowhere new.

### 2026-12-25 (hunt 4) — a suggestion is "already refined" only where the fit refined its rows (ghostshift runner, branch `hunt4-fixes-1225`, on batch 20)

`report(plan=…)` matched a suggestion's globs against the plan's. So a textured corundum with no
`preferred_orientation` block (Rwp 0.34, 0.06 with one) was told its texture was already refined, and the
skill's worked default passes the plan. `layer2._veto_by_rows` now asks the fit's own rows: every row the
suggestion can move has to exist and have been free, or tied to a free one. `apply_strategy_veto` keeps
its behaviour for a caller with no models. A joint report counts the shared rows too. Where the fit refined some
rows and held others itself, the reason says it held them (the generality review found that case).

**Ruled 2026-12-26: a row a person fixed keeps its suggestion.** Yue answered "show", to "Should the report still suggest
refining a parameter that you fixed?", after asking for it in clearer terms. It is shown, and it says that the caller fixed the
parameter. Until then this waited on him: the suggestion stays active, and its rationale names the row and
`set_vary(path, None)`, as the shift lead asked. The ruling of 2026-11-10 (WP-2208 decision 5) says "only a hold
silences a suggestion", and since WP-2341 a hold is `vary=False`. The blind check leaned the other way: withhold it,
with `vetoed_by` giving that true reason. Settled by Claude, blind-checked: the existence and was-free test.

Also on the branch: a command given a wrong path (`html`, `watch`, `compare --data`, `skill --install`) refuses in one line,
exit 2. The live view's legend names each phase (`snapshot.json`'s `ticks` are keyed by name). The two background refusals name
`two_theta_limits`.

**Not coded, for Yue.** `write_topas_inp` drops a March-Dollase block and names it only in `diagnostics=`. A refusal or a
warning would be new to every such call.

### 2026-12-25 (zero area) — a declared peak can end at zero area with no diagnostic (ghostshift runner, branch `zero-area-1225`, on stack 16)

A declared peak over empty background can end a fit with an area of exactly 0 and no `FLOOR_HIT`. No code
changed. The records that said `FLOOR_HIT` always fires there are corrected. WP-2369's holder guide found the case.

- *Why.* A step lands the area on 0 while the peak's shape also moves. At the new shape the data would raise
  the area by 0.003 to 0.09 of its esd. That is under the 0.1 esd at which the solver stops, so the fit ends there.
  The bound test asks whether the limit held the value down (WP-1434). It did not, so `at_bound` False is right.
- *What the user sees.* The area reads 0 with an esd, and the centre, width and shape have none.
- *How often.* Synthetic LaB6, one peak, 800 fits: 324 ended at exactly 0, and 22 of those had no diagnostic.
  Another 399 ended above 0 by less than one esd, and those have never had a code on the area.
- *Siblings.* Two overlapping peaks: 14 silent of 206 at zero. An atom that is not there, with its occupancy, B and
  coordinate free: 2 of 29. A hump: 0 of 57. An absent phase is never silent at zero (0 of 47), since `PHASE_UNCONSTRAINED` reads
  its support and not its floor.
- *Settled by Claude, checked blind: no new diagnostic.* The rows already carry the fact (Rule 4, and the ruling of 2026-10-23
  that a diagnostic fires only where it tells one fit from another). A code would reach 22 of those 421 fits
  and split them by where the last step landed.
  *Alternatives.* The old code's rule back, for the zeros `FLOOR_HIT` misses. A wider `FLOOR_HIT`, whose help says that the data
  push the value lower. Both are the maintainer's to make. The solver not stopping there was measured and dropped: the 22 fits took 3 to 49 evaluations in
  their last stage instead of 2 or 3, and fitted noise (one area 0.24 ± 9.6e5). Six lab standards did not move.
- *Seen, not changed.* `profile_interval` on such an area takes the two-sided threshold, so its upper limit is a
  little larger than on a floor that `at_bound` reports.
- *Data.* Synthetic, and one start of nine on GSAS-II's fluorapatite. The guide's start moves to 60.1° on `ahead-offset-presets`.
- *Gates* (Windows x86-64, py3.12 `[dev]`, no full suite): docs, audit, manual, skill, extra-peak and bound files, 1167 passed, 2 skipped. CI's lints pass and `tests.reader_output` is unchanged against stack 16.


### 2026-12-25 (strain stop) — the strain check stops later, for about the same wait (ghostshift runner, branch `partly-covered-1225`, on stack 14)

The strain check fits three width models and compares their χ². Two private stops end those fits. Both are tighter now, and forming
the normal matrix is faster, which pays for most of it. Settled by Claude under *Arithmetic accuracy* (DESIGN-RULES Rule 5).
All data are development data: 167 patterns, 171 phases, Windows, one BLAS thread, a PC busy with other runs.

- **An analytic width slope does not pay.** The note of the tenth entry expected it to save up to half. The kernel that returns a peak with its derivatives
  takes 1.4 to 3.3 times as long as the second drawing the forward difference needs (nine patterns, 4.6 ms against 1.7 on acridine).
  The slope is also only 1 to 2 % of the check's time on acridine, 6 to 8 % on fluorapatite and LaMnO₃, and about a quarter on the
  standards. The forward difference agrees with the kernel to 2e-5 of the largest slope. It stays.
- **The normal matrix is what costs on a dense pattern**, and its block length was wrong for narrow windows. A block is now as long as the phase's median
  peak window and never under 512 points (it was 2048). Acridine's matrix takes 27 ms where it took 55. r2 moved by at most 3e-9.
  A phase with no line in range made the first version raise from `Refinement.report()`; `generality-review` found it, and a test holds it now.
- **The stops**, `_GAIN_TOL` 0.1 → 0.02 and `_GAIN_SHARE` 0.005 → 0.0005, against stops at least 200 times tighter with 1000 or 3000 steps (all settled but one):

| `_GAIN_TOL`, `_GAIN_SHARE` | r2 off by at most | r2 off by over 0.01 | ratio off by over 0.1 esd | trial patterns | seconds |
|---|---|---|---|---|---|
| 0.1, 0.005, as before | 0.087 | 29 | 22 | 2 541 | 111 (92 with the new blocks) |
| 0.1, 0.0005 | 0.075 | 21 | 22 | 3 306 | 122 |
| **0.02, 0.0005** | 0.052 | 19 | 6 | 3 510 | 128 |
| 0.001, none | 0.047 | 1 | 0 | 9 775 | 351 |

  The esd is that of the narrowest width. On the eight standards as fitted the check takes 3.3 s in all where it took 2.5. `delta_bic` crosses 10 on none. Where it is under 250 it was off by up to 65 and is off by up to 1.9.
- **Left: slow solves.** r2 is still over 0.01 high on 5 of 64 LaMnO₃ patterns, two by 0.041 and 0.047. On 14 of 26 simulated acridine patterns it is too, and noise alone moves it by about 0.02 from one seed to the next. The fit creeps there: a few
  widths the data hardly hold grow toward 80 to 100°, each step gaining a little. Reaching the minimum took up to 1 100 trial
  patterns on the 15 where it was counted, against 21 to 73 now. Three other damping schedules did not help: they drew 27 to 81 % more on acridine, and one left r2 0.103 high.

### 2026-12-25 (fourth) — stack 14 takes the message codes, and a blank inside an excluded region (ghostshift runner, `stack/2026-12-24-c4aacd-14`)

Merges stack 13 (#2640, #2642), `messages-1225` and `mike-answers-1225` into stack 14. No merge changes a number a fit refines.

**The writers' notes had changed on both sides.** WP-1911 had them name rigid bodies, peak equations and `"pawley"`/`"extracted"`
intensities. The message branch had given them levels, an off-state test and responses. Both are kept. An `.instprm` and a `.prm` no longer
name a refine flag, since neither file ever holds one. `EXPORT_FIELD_NOT_WRITTEN`, `TOPAS_FIELD_NOT_WRITTEN` and
`GSAS2_CIF_FIELD_NOT_WRITTEN` declare `("all",)` as their scope: a note on `phases.0.intensities` read as info for a caller who quotes a
weight fraction, though the other program computes that phase from atoms the fit did not use. `EXPORT_SETTING_CHANGED` had the same
fault on a dropped capillary absorption and declares it too.

**An intensity inside an excluded region is blank**, the gap the entry below left. The rule and what it was measured on are in
[2005-batch/rulings.md](2005-batch/rulings.md) § The fit codes' responses. `CompiledPhase.unmeasured` is the mask.
`Refinement.extracted_phase` had put Pawley's start value into its |F|² table for such a line, and leaves it out now. `generality-review`
read the merged rows and this change. It found that a phase holding such a table printed 0 for the lines the table lacks, which are blank
now, and corrected five sentences.

**Seen and left.** A line whose centre is excluded and whose flank is fitted keeps its number. Under Le Bail nothing says how poor it is
(5943 where the whole pattern gives 1065). *(Traced and swept 2026-12-25: it is counting noise over a tiny share of the line. The number stays, and the
export page says how poor it can be: `2005-batch/rulings.md`, "A Le Bail line the data cover in part".)* The other entry left below, a held scale that its fraction's row does not name, is fixed by #2640.

### 2026-12-25 — Mike's answers on the bank's list, and the clause they asked for (ghostshift runner, branch `mike-answers-1225`, on stack 14)

**Ruled by Mike on issue #2584, 2026-12-25**, on the three points of the eleventh entry below.
- *A bank's list keeps the rule that a peak stands clear on both its sides.* Mike ran the branch on 20 measured banks from five instruments. On the two published sets
  (POWGEN Mn₃O₄, 2 banks; WISH MnNdMnSbO₆, 5 banks, Edinburgh DataShare 1408) it lists 1885 of the 2009 planted foreign lines that height alone finds. Every lost line but one
  sat beside a strong misfit, and each stays inside a listed region. Of the real magnetic lines, low-temperature data against the paramagnetic model, it lists 41 of 41 on WISH
  and 65 of 66 on POWGEN. `main` listed 1433 planted lines, and 6 and 31 magnetic ones. `LAYER0_PEAK_SIGMA`'s audit row has it.
- *A report built from the result alone is right, with one more clause.* On those two sets its name differs from the full report's on 4 of 263 rows. Where lines crowd or phases
  overlap it differs more often and can name the other phase. `abstained_reason` now says that the name goes by flight time and can be another one. The manual says so too.
- *No migration for old files.* Mike holds none. A constant-wavelength report a development build saved since 15 December holds `tof_unmatched` as an empty list, and is refused too.

**Ruled by Mike on issue #1059, 2026-12-25:** the indexing validation's count keeps asking for the height alone. WP-2007 § Rulings has it, with the count's 0.08°.

### 2026-12-25 (third) — the two halves together, and the judge's second pass (ghostshift runner, branch `messages-1225`)

Merges `responses-io-1225` into `responses-fit-1225`. `RESPONSE_BASELINE` ends at 57 names, 128 less the 33 and the 38 that left it.
`tests/data/suite_alarms.json` did not move when written again.

**A warning that names only a hump or an extra peak** reads as a warning for fractions, structures and series, since the fit branch
changed the purposes. Checked on `RECIPE_BACKGROUND_PEAK_DEGENERATE`, `RECIPE_FLAG_DROPPED`, `TOPAS_FIELD_NOT_WRITTEN`, `FLOOR_HIT` and
`EXTRA_PEAK_ON_REFLECTION`. `RECIPE_FLAG_DROPPED` had named the background too, to get that effect. It names the hump alone now.
Under magnetic moments all of them stay info until Michael answers the question in the fit codes' entry.

**An intensity the data never measured is blank**, in Pawley and in Le Bail (settled by Claude,
[2005-batch/rulings.md](2005-batch/rulings.md) § The fit codes' responses). A Le Bail row showed its flat start there, 214 against a median of 67.
The compile already knew which reflections these are, in both modes. A merged group off the data has an infinite esd as well.

**`generality-review` read the 28 rows corrected after its first pass, and the blank.** 18 held, four of them with a word corrected, and the other ten are rewritten. Three of the
corrections change what a reader sees:
- `GSAS2_GPX_SEQUENTIAL_NOT_READ` said GSAS-II writes a sequential answer to one table alone. It writes each pattern's phase fraction, widths and
  background to the histogram too, which rietx does read. Only the cells and coordinates are the start model's. The message says so now.
- `RECIPE_FLAG_DROPPED` fired where a recipe flags a size and not its `LG_eta`. The reference then frees one parameter and so does rietx.
  It is silent there. At an interior share rietx frees two, which nothing said, and `RECIPE_FLAG_TRANSLATED` now does.
- `RECIPE_SCALE_RESEEDED` fired on every recipe, the fault of the removed scale codes. But a scale the recipe holds fixed is replaced as well and is never
  refined. So it warns there and is silent elsewhere. Settled by Claude on the judge's reading; removing it everywhere was the alternative.
  Both bundled recipes flag every scale, so how often a real one holds a scale is unknown.

**Seen and left.**
- A reflection inside an excluded region keeps a number no point measured, in both modes. It read 215 on the fluorapatite, the flat start.
  Under Pawley its history esd is infinite already. No code names it, so blanking it needs one of its own.
- A scale held by the caller's own `vary=False` gets an ordinary weight fraction, and `PhaseQuantity.conditional_on` does not name it
  (`refine._phase_conditions` skips every scale path). Read in the code and not measured.

**Gates** (Windows, `[dev]` venv). The fast files of both branches with the tree-wide, docs, audit and silence files: 9018 passed, 5 skipped,
3 xfailed. The slow rows of the report, alarm, absent-phase, Le Bail, history, recipe and FAP files: 47 passed, 214 deselected, 2 xfailed, 42 warnings.
vitest 1325 passed. Ruff, the audit delta, the skill and rulebook caps, Vale and the manual under `-W` are clean.
`tests.reader_output` shows one changed line, `RESOLUTION_NOT_POSITIVE` from every purpose to microstructure and calibration, which is the fit
codes' own change. The full suite did not run. The GUI browser tests did not run, since this venv has no playwright.

### 2026-12-25 — every reader, importer and writer code says what its reader does (ghostshift runner, branch `responses-io-1225`, on stack 14)

Of the codes with no response, 38 are raised by a file reader, an importer or a writer. 36 now declare one and 2 are gone, which takes the
list from 128 to 90. A third code went with those two, and two are new.
Settled by Claude under generality.md's attention rule, in three batches with a blind check each. The checks agreed with every pick but
one: I would have folded lost restraints into the constraint code, and the check split them out, because no field of the model holds a restraint's target.

| what changed | codes |
|---|---|
| removed, info | `GSAS2_GPX_`, `GSAS_EXP_` and `JANA_SCALE_NOT_COMPARABLE` |
| warning to info | `FULLPROF_`, `TOPAS_`, `GSAS_EXP_` and `GSAS2_CIF_SPECIES_WRITTEN_NEUTRAL`, `GSAS2_CIF_RHOMBOHEDRAL_RESTATED`, `GSAS2_INSTPRM_VALUE_FLOORED`, `GSAS2_GPX_ITEM_NOT_READ`, `GSAS_EXP_HISTOGRAM_NOT_READ`, `RECIPE_SCHEMA_UNTESTED`, `DECLARED_RANGE_RESTORED` |
| new, warning | `GSAS2_GPX_RESTRAINT_NOT_CARRIED`, `GSAS2_GPX_SEQUENTIAL_NOT_READ` |
| fires less, still a warning | `TOPAS_FEATURES_NOT_IMPORTED`, `RAS_ATTENUATOR_PRESENT`, `GSAS2_GPX_TEXTURE_NOT_CARRIED`, `GSAS2_CIF_FIELD_NOT_WRITTEN`, the `.prm` and `.instprm` writers' field codes |

**Codes that fired on ordinary files, before and after**, on the bundled files.
- `TOPAS_FEATURES_NOT_IMPORTED`: 5 of 7 `.inp`, now 1. Every TOPAS file states a peak shape, and rietx fits its own.
- The `SCALE_NOT_COMPARABLE` codes: 4 of the 4 `.gpx` and `.EXP` phases that build, now none.
- `RAS_ATTENUATOR_PRESENT`: 1 of 121 patterns, now none. Its attenuator is constant, which only scales the pattern.
- `RECIPE_FLAG_DROPPED` still fires on both bundled recipes. Both ask for a parameter rietx does not refine, so both are true.

**Defects fixed on the way.** `FULLPROF_ORIGIN_CHOICE` said the occupancy check accepted the origin on a one-site phase, where the check
tests nothing. `GSAS2_CIF_FIELD_NOT_WRITTEN` fired for a March r of 1 and an all-zero texture (WP-1911's list). The restraint line fired
on a project whose restraint page had only been opened. `DECLARED_RANGE_RESTORED`'s info branch could not be reached.

**From the review of the table rows.** The judge asked whether an unread sequential fit is harmless. It is not: GSAS-II's `SeqRefine`
never writes a refined cell or coordinate to the phases, so those rietx reads are the start model. That line now has a warning of its own.
The judge also found that a code leaving `RESPONSE_BASELINE` starts to be weighed by its `where`. `GSAS2_INSTPRM_VALUE_DEFAULTED` named
`instrument.profile` whatever was missing, so a missing zero read as info under a cell. It now names each parameter.
The `where` of the other warnings was checked the same way, and `RECIPE_FLAG_DROPPED`'s background peak was the one other case.

**Seen and left.** No purpose in `rietx.purposes` lists `instrument.extra_components.*`, so a warning naming only a hump or an extra peak
reads as info under every purpose but a series, though a hump trades with the background a scale is read against. The fit codes own it.
`RECIPE_SCALE_RESEEDED` has the fault of the removed scale codes. It already had a response, so it is not in this job.
The magnetic import codes (`*_PHASE_MAGNETIC`, `CIF_MAGNETIC_*`, `FULLPROF_MAGNETIC_PHASE_OMITTED`, `TOPAS_MOMENT_G_HELD`) and
`GSAS_IPARM_PROFILE_DECLINED` wait for Michael, and `PATTERN_DEAD_CHANNELS` for Yue. No threshold was added, and no number a reader returns moved.

### 2026-12-25 — what a reader does on seeing each fit code (ghostshift runner, branch `responses-fit-1225`)

Base: stack 14 (`dd97a2071`). Windows, `[dev]`, loaded PC. All data is development data.

**What it does.** 33 codes a fit raises had no declared response. 30 declare one now, and three went. No code's raised
level changed. The settled table, with what was measured and the alternatives, is
[2005-batch/rulings.md](2005-batch/rulings.md) § The fit codes' responses. `RESPONSE_BASELINE` goes from 128 to 95 names. What is
left of the fit codes is `HUMP_TOO_NARROW` (Mike's, time of flight) and `PATTERN_DEAD_CHANNELS`. The readers' and
importers' codes are another branch's (`responses-io-1225`).

**How often each changed code fires**, over 225 distinct fits (the acceptance suites and the example scripts), before and after:

| Code | Before | After |
|---|---|---|
| `EXTRA_PEAK_NO_INTENSITY` | 1 | gone; `FLOOR_HIT` fires there (not on every zero area: § Handover log, zero area) |
| `FLAT_DIRECTION` | 48 | 43 |
| `STAGE_MAX_ITER`, `COVARIANCE_UNAVAILABLE`, `ROUGHNESS_UNCONSTRAINED` | 0 | 0 |
| every other code of the batch | | the same |

`PHASE_UNCONSTRAINED`, `ORIGIN_NOT_FIXED` and most of the rest fired in none of them, so their silence pairs
(`tests/silence.py`, 27 new) are the evidence that they fire at all.

**What a caller who names a purpose sees.** On the eight standards (`tests/data/suite_alarms.json`) the warnings per fit fall from 3.3 to
1.1 for fractions and for structures, 3.1 to 1.0 for a cell and 2.9 to 0.8 for phase identification. A code with no
response counted under every purpose. The SRM 660c printout changes in one line: `RESOLUTION_NOT_POSITIVE` reads "warning under
microstructure, calibration", where it read "under every purpose".

**`PHASE_UNCONSTRAINED`'s advice** said "if they agree, take the phase out" without saying whose lines. It now says to look near
the phase's own tick marks for peaks that no other phase explains. Peaks beside the ticks mean the cell or the zero shift is off.
None mean the phase is absent or too weak.

**Two reviews changed the result.** Both blind checks chose a warning for `PAWLEY_OFF_DATA_RIDGED`. Their brief did not say
that `extracted_phase` and the Fourier maps leave those intensities out, which `generality-review` found, so it stays info (the third entry of this day blanks them). The
same review found that `STAGE_MAX_ITER` went silent where a plan's `turn_off` keeps an earlier stage's value.
`refine._answer_stages` now names those stages too.

**A question for Mike.** A declared hump or extra peak now bears on fractions and structures. Should it bear on magnetic moments too
(`purposes.PURPOSES["magnetic"]`)? The list was left alone. A distortion's `parent_cell.strain` belongs to no purpose either.

**Gates** (Windows, `[dev]`, at most six processes): the fast files that name a changed code or the diagnostics list,
3 968 passed and 6 failed. The six pinned the old text or the old firing, were rewritten, and pass (807 with the rows the review's
corrections touch). The docs, tree-wide, GUI-server and compare files pass (1 810 and 993). The acceptance suites except indexing and
the acridine row pass (165), and the slow report, absent-phase, planted-series and alarm rows pass (26). Ruff is clean, the audit
delta lists the rows, Vale has no error and the printout is within its budget. The full suite did not run. On the final tree the 3 968 were
not run again as a set.

### 2026-12-24 (twelfth) — a result handed to a function that reruns fits is refused by name (ghostshift runner, branch `messages-1224`)

`compare_freed`, `compare_rivals`, `predict_then_verify` and `rigid_body_misfit` take a fitted `Refinement`. Given the
`RefinementResult` that `fit` returns, each raised `AttributeError: ... 'result_'`. They now raise `TypeError` at the call, naming
the function, the argument and the fix, through `refine.require_refinement`, which `fourier_maps` already did for itself and now
shares. A result cannot be honoured: the value a parameter was held at is in the refinement's table only.
Settled by Claude, with a blind check: refuse, and fix the class at once (Rule 4, § *A new API*). `solve_magnetic` and
`distortion_block_tests` open with the same bare read and are left as they are, because both areas are Michael's.

Layer 2 no longer suggests a scale or a Biso the intensity mode fixes in every phase (`suggest_actions(fixed_by_mode=)`, read per
phase through `mode_fixed_path`, so an extracted-|F|² phase keeps its scale). The trend stays on the report. No fit in the suite
leaves such a trend, so the tests plant one. Settled by Claude, with a blind check that agreed: it is the case of a width at its
floor, a parameter that cannot give what the trend asks. A veto would say the plan covers it, which is untrue.

### 2026-12-24 (eleventh) — a bank lists its residual peaks as a scan does (ghostshift runner, branch `tof-peaks-1224`, on stack 13)

**Ruled by Mike on issue #2584, 2026-12-24.** A bank's list takes the form of a scan's: `tof_residual_peaks`, with the signed height, the nearest reflection
and the distance to it in drawn widths. `tof_unmatched`, `kind` and `match_tol_us` are gone. None of the three was in a release.

**Done.**
- `summary(report=build_report(result))` and `plot_for_vlm(result)` printed a list that never ran as zero. A report built from the result alone now lists the same
  peaks at the same heights as `Refinement.report()`. The top of a drawn line is not on the result, so `reflection_tof` and `reflection_offset_fwhm` are `None` there and no region is cut.
- `Region.local_rwp` and `TOFRegion.local_rwp` are `None` where every count in the region is zero. They read 0.0. The montage prints "no counts" and the GUI a dash.

**Measured, on synthetic banks alone.** The tree holds no measured bank, so this says nothing about a real one.
- Both sides against height alone, on a broad misfit with no foreign line: 4-8 rows a pattern against 220-360.
- Planted foreign lines over 8σ, found by height and then by both sides: 434 and 412. The same bank with symmetric lines gives 527 and 510. A bank with a slow decay gives
  342 and 309, and its symmetric twin 452 and 427. The lines lost sit 1.5-2 widths from a stronger misfit, and each keeps its region.
  So the rule costs a bank 5-10 % and a symmetric twin 3-6 %. The line shape makes it somewhat dearer and does not make it wrong.
- The reflection named without the model is the one named with it on 97-99 % of rows.

**Settled by Claude, checked blind in one batch of eight with the step calls of WP-2003.**
- A bank's list asks a peak to stand clear on both its sides, as a scan's does (one reader for both reports). Mike's words name the form and not this rule, so it goes to them with the losses above.
  A scan lost 1 planted line of 416 by the same rule (Rule 5, *Convention*).
- Without the model the row names the reflection nearest in flight time, and the unmeasured position and distance are `None` (Rule 4). Also for Mike.
- No region is cut without the model. Mike's floor under a region is in drawn widths, which the result does not hold.
- A report a development build stored under `tof_unmatched` is refused. A migration was written and removed: the checker leaned against code for a shape no release wrote. Mike may hold such a file, so the draft asks.
- `plot_for_vlm`'s title keys only what is drawn. The checker found the second half, the key to marks on a fit with none.
- "no counts" in the montage's title and a dash in the GUI, the page's sign for a missing number.

**Gates** (Windows, `[dev]`, five workers, other runners beside them), for this entry and WP-2003's of the same day. The slow report and bank rows with the CuCr₂O₄ ramp: 975 passed, 9 skipped, 1 xfailed.
The touched, tree-wide and docs fast files: 2 359 passed, 12 skipped. Vitest: 1 325 passed. Not run: the full suite. `tests.reader_output` is unchanged against stack 13.

**Judged on stack 14** (`generality-review`, on the three audit rows this entry and WP-2003's reworded). `VALIDITY_RADIUS_FWHM` holds. The other two were found weak in their words and
were rewritten as it asked: `SeriesResult.steps` now dates the combined esd and names its one family, and `LAYER0_PEAK_SIGMA` says that the approval covers the scan alone, since the bar on a bank waits for Mike.

*Next*: Mike's answer to the draft, which the lead holds. The GUI's bank rows are WP-2328's task.

### 2026-12-24 (tenth) — a report draws nothing twice (ghostshift runner, branch `report-cost`, on `wp2004-numbers-no-cutoff`)

No number of a report moved. 63 captured fits were reported on the tree before (`2e31b5fc7`) and after, and all 279 744 fields are
the same bits (development data; Windows, one thread). A one-ulp change to one field was caught by the same comparison.

What was done twice, and is not now:

- The report evaluates one model at one state up to four times. The profiles of that state are now drawn once and held while the
  arms run (`forward._holding_planes`). The hold compares every input, so another state is drawn afresh.
- The texture arm drew a width slope and fits no width. It also worked out each axis's angles again for every r.
- A Le Bail partition cycle gathered its data, and masked channels where none was dark, on every pass.
- **A stage trajectory's rung ran the strain and satellite arms, and `StageReport` has no field for either.** They are skipped.
- `star(k)` reduced the same arm once per operation. This is `representation/irreps.py`, shared with the magnetic code, in a commit of its own.

Reflection profiles drawn per report:

| Fit | before | after | a stage rung, after |
|---|---|---|---|
| SRM 660c, Rietveld | 1 020 | 780 | 180 |
| NAC 11-BM, two phases | 2 428 | 1 874 | 408 |
| cpd-1a, three phases | 18 310 | 17 422 | 666 |
| LaMnO3, magnetic | 14 404 | 13 296 | 831 |
| Cr2WO6, magnetic | 1 271 | 1 209 | 93 |
| SRM 660c, Pawley | 60 | 60 | 60 |

Processor time, the least of seven alternating runs on a busy PC: a full report is 2 to 30 % cheaper, and a rung costs 54 to 93 % less than
it did. The full report went from 0.27 to 0.19 s on SRM 660c, 0.50 to 0.44 on NAC, 6.56 to 6.41 on the first cpd-1a stage and 3.52 to
2.92 on fluorapatite. **A full report is still dear**: 6 to 20 % of the fit on the first two, and more than the fit on one short LaMnO3 fit.

**Left, and each would change a number or needs a call:**

- The strain arm is about three quarters of what remains on the slow fits. Half of its drawing is the forward difference for the
  width slope. An analytic slope would save up to that half, and would move the fitted widths in their last digits.
  *(Measured 2026-12-25: it would cost more, not less. See § 2026-12-25 (strain stop).)*
- `_Drawn.normal` took 1.3 s on 24 OpenBLAS threads and 0.06 s on one, on a PC busy with other suites. It is a machine effect, not measured idle.
  *(Measured and cured 2026-12-24, WP-1335 § Handover log: OpenBLAS's threaded `syrk`.)*

### 2026-12-24 (ninth) — `diagnose` names no end of the range (ghostshift runner, stack 12)

Yue, 2026-12-24: "Do we need to judge edge collapse?", then "I feel we should drop this". `signal_cutoffs`, `SignalCutoff`,
`PatternDiagnostics.signal_cutoffs` and five of the six `CUTOFF_*` constants are removed from the package, the manual, the tutorials,
the tests and the audit table. A refiner chooses the range from the plot. The six limits were rietx's own, and at high energy,
where one degree covers much more of the pattern, they also missed shadows. A stored `PatternDiagnostics` opens without the field.

- The two guides and the template tutorial say to plot the pattern first and to choose the range from the plot. They keep the
  warning that every other field is measured over the whole range handed in.
- **The sixth, `CUTOFF_MIN_DEG`, stays for `dead_channels` and waits for Yue.** It is the longest run that check reports, 1°, and
  so it sets when the warning `PATTERN_DEAD_CHANNELS` fires. The lead asked for a name of its own, `DEAD_RUN_MAX_DEG`. The gate
  refuses a new name without a tier, and tier 3 needs an approval. `generality-review` found that the approval is his to give,
  since the constant sets the threshold of a warning, and "Approve dead channels" did not name it. So the old name stays
  `unaudited`, as on `main`, until he answers. The rename is one replacement. The function's logic is untouched.
- **What the 1° does** (`dead_channels` on the 61 bundled patterns with a σ column, development data). They give the same 31 runs at
  every limit from 0.3 to 3°. Runs of about 3 counts were planted where the local median is 1 000 counts or more, on scans of 20° or
  longer, about 80 for each width:

  | Planted run | limit 1° | limit 2° | limit 3° |
  |---|---|---|---|
  | 0.2, 0.6 and 0.9° | all found whole | all found whole | all found whole but one |
  | 1.2° | none | all found whole | all found whole |
  | 1.6° | 55 of 81 in pieces | 53 of 80 in pieces, 1 whole | 50 of 81 in pieces, 1 whole |
  | 2.0° | 59 of 81 in pieces | 60 of 81 in pieces | 56 of 81 in pieces |
  | 2.5° | 64 of 81 in pieces | 71 of 81 in pieces | 66 of 81 in pieces |

  A gap of 1.2° is left out by the limit alone, and no field says so. A longer one is often named in part, and a caller who excludes
  only that part keeps the rest in the fit. Branch `dead-gap-long` measures this case.
  *Measured again with that branch merged (stack 13):* the table is the same, since these runs count. A gap filled with one value
  at or below zero is now named whole at any length (WP-2337).
- **The skill has no line on plotting the pattern before the first fit.** The line needs a source outside rietx. McCusker et al. 1999
  ask for a look at the difference plot during the refinement and at the background fit, and say nothing on the raw pattern.
  `docs/practice.md` has only the programs' views of a raw series. A text search of the 83 papers held on Rietveld refinement found none.

### 2026-12-24 (eighth) — the strain reading and the residual peaks give numbers and no verdict (ghostshift runner, branch `wp2004-numbers-no-cutoff`)

On 2026-12-24 Yue asked of another cut-off in the report "Is this a call we need to make?" The shift lead settled this one
**by Claude under the 2026-11-16 ruling** (docs/rulings.md § Triggers): a verdict drawn from a tuned threshold becomes a
field, and demoting one is not brought. The branch starts from `wp2004-last-rows` and takes in `wp2004-strain-verdict`,
whose statistic stays and whose yes or no does not.

- **`StrainAnalysis.detected` is removed**, with `STRAIN_MIN_R2`, `STRAIN_MIN_ANISOTROPY`, `STRAIN_MIN_REFLECTIONS` and
  `STRAIN_DELTA_BIC`, the bar that was to replace them. `anisotropy`, `r2`, `n_reflections_used` and the new `delta_bic` stay.
  Nothing but the Report tab read the verdict. `THRESHOLDS_VERSION` 1.36. A stored report opens without the field.
- **The Report tab's Advanced section** prints one line per phase whose width fits settled: the broadest and narrowest
  directions with their ratio, R², ΔBIC and the reflection count. Its three terms open the help entries. No word says directional.
- The unaudited baseline is 172.

**What `delta_bic` was measured to do** (development data, Windows; moved here from the removed row). It counts each d-spacing's
width once and reads the scatter about the Stephens patterns as never under the pattern's own χ² per point.

| Fits | `delta_bic` ≥ 10 | the old limits |
|---|---|---|
| 2 600 simulated isotropic patterns of few lines | 1 | 104 |
| 1 600 with a direction planted on 9 to 11 lines | 845 | 1 338 |
| 5 standards' model patterns with counting noise, ratio 1 / 1.1 / 1.2 / 1.4 / 2 / 4 | 0 of 15 / 13 of 24 / 22 of 24 / 24 of 24 / 18 of 18 / 18 of 18 | 2 of 24 at 1.2 |
| the same with each pattern's own misfit kept | 0 of 5 / 0 of 8 / 3 of 8 / 5 of 8 / 5 of 6 / 5 of 6 | 1 of 5 at ratio 1 |
| 168 with a wrong zero or cell | 7 | 14 |
| 356 with another fault | 11 | 21 |

Hamilton's test stood beside it on all of these and changed none. It mattered at one d-spacing more than the patterns only.
There noise alone reaches 10 in 0.5 % of phases at six patterns, 3 % at nine and 9 % at fifteen, and in under 0.1 % with two or more to spare
(4 million draws a cell). The help entry and the manual say so.

**Settled by Claude, checked blind 2026-12-24** (`decision-check`, five calls, the same pick on each):
- The tab prints the line for every settled phase, in the collapsed section the old line was in. The alternatives were no line,
  under the 2026-11-21 ruling's "prints nowhere new", or a line above some ΔBIC, which rebuilds the limit. The checker read
  "nowhere new" as the place, and the place existed (a lean).
- A row whose fits ran out of steps keeps its numbers beside `settled` False and prints nothing. No fit has been seen to do it.
- `delta_bic` is reported where noise alone can reach 10, and its help says where. The alternatives were `None` there, a p-value, or a
  new count of d-spacings. The checker noted that `n_reflections_used` is that count in the low classes, where it matters.
- The six-reflection floor goes. One d-spacing more than the patterns is the first that can disagree with them.
- `STRAIN_WIDTH_SIGMA` stays: a ratio over a width not told from zero has no upper limit.

`generality-review` held the three removals, the field and four of the five rows. It called `_GAIN_TOL`'s text weak, since one sentence
contradicted the next, so the stops were tightened again on this tree over 32 patterns: `delta_bic` moves by at most 1.8 where it is over 30
and 0.05 under, and every fit settles. It would have sent the Report tab's line to Yue. `docs/rulings.md`
(2026-11-21, "prints nowhere new") settles it: the tab printed a strain line before, for a detected phase, so the numbers replace that line.
They now print for a settled phase that was not detected too: `main` prints no strain line on the NAC fit, and this branch prints two.

**Gates of the strain part** (Windows, `[dev]`, two workers, other suites running). The touched and tree-wide fast files: 3543 passed, 2 skipped, 1 failed. The failure was the generated
validation page, edited while they ran. Fifteen of those files run again on the final tree: 2131 passed, 1 skipped. The slow report rows: 25 passed, 1 failed.
`test_n1_window_ties_and_no_reachable_state_is_quiet` finds no exchange row for a held parameter, and it fails the same way on
`main` at `3295e46ee`, without this branch. Vitest: 1311 passed. `tests.reader_output` is unchanged. The full suite did not run.

**Part two: the residual peaks.** Yue asked of the 0.08° match window "Is this a call we need to make?", then answered "Your call on E. Yes
on the question, but double check your reasoning first". So this part is **settled by Claude at Yue's word**. It starts from
`wp2004-peak-list-ruled`, merged here, and stays in thresholds 1.37.

- **`FitReport.unmatched` is `FitReport.residual_peaks`**: every residual peak that stands 5σ from zero and beyond the residual beside it, above
  the calculated curve and below, largest first. The name is the one the satellite evidence already counts by (`n_residual_peaks`). Each
  row names the nearest reflection and its distance in that reflection's drawn FWHM. `match_tol_deg` and `match_tol_us` are gone.
- **The precedent is SHELXL**, whose difference-map list holds both signs sorted on absolute height, with the nearest atoms and distances, and judges
  none (`docs/practice.md`, the manual read 2026-12-24).
- **The holder guide's 17σ steel line is listed again.** It lies 0.03° from a Kα2 tick, so the window called it matched. The guide shows its row.
- On the eight standards of `rietx compare` the list goes from 219 rows to 370, 186 of them above the curve. NAC, fitted as `rietx compare` does, goes from 86 to 115, and its report
  from 137 to 170 kB. No other field of those eight reports moved. A NAC Pawley fit without CaF₂ has the three CaF₂ lines on top, each over 100σ.
- **No indexing answer moved.** `indexing/workflow.py` counts by its old rule in its own function, and the positions are identical on the eight.
  `EXTRA_PEAK_ON_REFLECTION` and the satellite search keep their code.
- A stored report opens with its old rows, signed by their kind and with no reflection named. `report.unmatched` raises and names the new field.

**Settled by Claude, checked blind 2026-12-24** (`decision-check`, nine calls):
- One list with a signed height, no cap, the same 5σ rule for a dip, the nearest reflection by 2θ, `flank` kept, and `match_tol_deg` removed outright.
  The alternatives were two lists, a cap of 20 as SHELXL has, a dip per tick, nearest by widths, and a deprecation. The checker picked the same.
  It called nearest-by-2θ a lean: a sharp line can be named where a broad one of another phase explains the residual.
- **Its fact changed one pick.** A declared extra peak can be the nearest line, under `"(extra)"` with no hkl. It was left out at first, and a residual
  on a holder line then read as far from every line.
- The summary's count of peaks on a drawn flank goes. Yue ruled that sentence on 2026-11-02, and it qualified "match no reflection", which is gone.
- The old stage counts read `None` from a stored rung, since they counted by another rule.
- **One pick differs in judgement.** `summary(deliverable="phase_id")` keeps its count line, now "residual peaks above the calculated curve". The checker leans to
  dropping it, since the report's own sentence above it carries the number. It stays because the lead asked for the counts where the old ones printed.

**Waits on someone:**
- **Yue, the look before the merge:** the Report tab's table and grey badge, with the names. The marks `plot_for_vlm` draws under the
  baseline are approved ("Go for 1-3", item 1, 2026-12-24); full-height lines covered the NAC pattern, 68 of them. The `LAYER0_PEAK_SIGMA` row keeps his date for the 5σ above the curve. Its use on the dips is
  settled by Claude and waits for his approval of the PR.
- *(Answered 2026-12-24: Mike ruled the same form for a bank, built in the eleventh entry.)* **Mike, the bank's half.** The question is on issue #2584 (2026-12-24). So stack 12 restores the bank's list as `main` has it: `tof_unmatched`,
  `TOFUnmatchedPeak` with `kind` and `match_tol_us`, the window of 0.4 FWHM, and the summary's count of observed peaks that match no reflection. If Mike agrees, the
  change is the bank half of commit `81bc9b507`'s branch: one list of every residual peak, with the nearest reflection and its distance. The stage counts
  `n_positive_residual_peaks` and `n_negative_residual_peaks` read the bank's two kinds meanwhile, and `plot_for_vlm` marks the unmatched peaks under the baseline.

`generality-review` asked for four changes, all made: the skill's phase-ID row no longer looks only far from a reflection, a report stored before 1.37 gives
no stage counts, the row says the dips were counted and not tested on a planted fault, and an empty list no longer says "clear" on a bank. `LAYER0_MATCH_TOL_DEG` stays
unaudited. Its two readers left are Mike's indexing count and the `EXTRA_PEAK_ON_REFLECTION` note, so its value is owed by whoever audits those.

**Gates of part two** (Windows, `[dev]`, two workers), on the tree with the region fix of `wp2004-peak-list-ruled` (`f1b4fe6a0`) merged in. The touched and tree-wide
fast files: 3 624 passed, 10 skipped, 2 xfailed and 1 failed, the tutorial of a sequential fit, whose kernel died. It passes alone. The slow rows: 55 passed and 1 failed,
`test_n1_window_ties_and_no_reachable_state_is_quiet` again. Vitest, before the merge: 1 312 passed. The regions and the off-region numbers equal `main`'s on the eight
standards and on brucite as the GUI fits it. `tests.reader_output` changes one line: the SRM 660c printout reads 34 residual peaks, where the branch before it read 6 with no reflection and `main` 12.

Three rows of the Report tab's browser files failed and 66 passed, on a scratch build of the page. `test_every_row_of_the_section_is_reached[fresh]` ran into a timeout and passes alone.
`test_no_control_on_the_rebuilt_page_moves_the_layout` tried to press the strain line's help terms inside the closed Advanced section, at both widths. The sweep counted a
control in a closed section as shown. It now asks the browser whether the control is visible, and both widths pass. The committed build of the page is not rebuilt here, and the
full suite did not run.

**Open: misfit below the curve gets no region of its own.** The regions are cut around the ticks and the residual maxima over 5σ, as on `main`.
The shift lead left it so on 2026-12-24, and Layer 1 has to be measured before it is weighed again. The numbers so far, on saved fits
(development data, Windows; eight standards, and brucite twice):

- *Seeding the dips over 5σ too* raises the χ² inside regions by 1 to 4 points on seven fits, from 60 to 70 % on the LaB₆ capillary and from 19 to 28 % on
  fluorite. Of the 15 regions the report keeps, only fluorite's gain rows with no reflection, eight at 0.5 to 1.4 % of χ² each.
- It moves the off-region χ² and Durbin-Watson on every fit, and it can move Layer 1, which reads each region. That was not measured.
- *Broad misfit under 5σ stays outside either way.* Humps 2° wide were planted on zincite's calculated pattern with counting noise, where no reflection is near:

| Hump | A region covers its centre | χ² per point outside the regions | Durbin-Watson outside |
|---|---|---|---|
| none | no | 0.99 | 2.00 |
| +3σ | no | 1.04 | 1.89 |
| -3σ | no | 1.11 | 1.79 |
| -8σ | no | 1.78 | 1.11 |

  A hump that no region holds shows in the off-region numbers alone.

**Next.** `TextureAnalysis.detected` is left alone. It drives `refine_preferred_orientation`, so treating it alike removes that suggestion.

### 2026-12-24 (seventh) — four calls that were never the package's to make (ghostshift runner, branch `wp2004-our-call`)

Base: stack 11 (`7b58ac4d4`). Windows, `[dev]`, loaded PC. Every data set below is development data.

**Overlapped Pawley intensities.** `PAWLEY_OVERLAP_UNRESOLVED`, its suggestion and its 30 % limit are gone.
`RefinementResult.overlap_groups` lists every group, with the summed intensity and that sum's esd over the whole covariance.
`PatternResult` and `SeriesEntry` carry it too.

**A narrow background hump.** `HUMP_TOO_NARROW` no longer fires on an angle scan. `RefinementResult.hump_width_ratios` gives each
hump's width over the instrument's. A real feature three widths wide and a hump that settled on an impurity line give the same
ratio, so the ratio alone names neither. A time-of-flight bank keeps the warning, which is Mike's to judge.

**A phase with a cell and no atoms.** Every picture draws the bare cell, decided once in `gui/structure3d.build`. No colour, type or
layout rule changed. Yue approved the rest on 2026-12-24 ("Go for 1-3", item 2), built in the stack that carries this entry: no
`Atoms` box in the colour key, no row for the placeholder in Parameters, and the note "No atoms", which is never cut. `Add atom…`
stays on the phase's menu, and the first atom added takes the placeholder's place. That last part is settled by Claude: appended
beside it, the hidden carbon would have become a real one. The preview leaves the phase out of the
curve (`gui-preview-cell-only`, WP-2358), and its title line now reads "Phase 'corundum' has no atoms". Five other sentences that
held a bare phase name quote it the same way.

**An ion with no X-ray table** keeps the neutral atom and its warning. Yue approved it on 2026-12-24.

**The dead-channel window, measured and not changed.** `DEAD_LEVEL_WINDOW_DEG` is 3°. The answer is the same from 1° to 5° on
27 D1B patterns (24 measured, 3 with a planted pair) and on about 30 others with a σ column, none of which gives a false report.
At 0.5° the dead pair is missed on 22 of the 24. From 6° the low-angle pair in the beam-stop shadow is reported too, and it is dead.
Planted runs of 0.5 to 0.9° are found in 0 of 12 at 1° and in 12 of 12 from 1.5°. So 3° sits inside a plateau from 1.5° to 5°.

**Settled by Claude, 2026-12-24, checked blind.** Both demotions rest on the 2026-11-16 entry of `docs/rulings.md` ("Demoting such a
verdict to a field is not brought") and Rule 1. That replaces "Yue's, still open" for these two in the fourth entry below, and the
line in WP-2005 that sent them to the maintainer. The bare cell rests on Rule 5, *Convention*: the CIF export, the bond table and
the phase fractions already leave the placeholder out. The ion rests on Rule 1's last paragraph.

**For the maintainer, answered 2026-12-24:** the name `hump_width_ratios` is approved ("Go for 1-3", item 3). The dead-channel limits
are approved ("Approve dead channels"), and so is the ion's row ("Ions: I think 1. Presumably careful qpa work will check the ions
used").

**For #2533** (Mike's, one-bank Pawley). It uses `PAWLEY_UNRESOLVED_REL` in `_undetermined_columns` and `_starts_a_stage`, in the
manual and in one row. That constant is gone, so the PR needs one of its own. It edits the removed diagnostic and the hump row of
`tof.md`, and one of its tests asserts the removed code. Its bank would fill `overlap_groups` as it stands.

`generality-review` read the rows. Both new ones hold at tier 1. Three texts were corrected: the grouping constant also decides
whether the last Pawley stage is solved again, a hump's ratio is `None` under an instrument width of 0.001°, and four comments
still called the hump check a scan's. It asked for a line in the report naming each field. None was added, since the
2026-11-21 entry of `docs/rulings.md` has a removed verdict print nowhere new.

**Gates** (Windows, `[dev]`, 12 workers): the fast suite, 23 696 passed, 634 skipped, 44 xfailed and 4 failed. Two are
`test_gui_dist.py`, since the GUI's build is left to main. Two were `reference/result.md` over its 50 000 characters. Its two new
sections moved to `derived.md` and `instrument.md`, and the manual, help and validation files then pass (1 556). The 14 slow Pawley
rows pass. GUI vitest 1 312 passed, svelte-check clean. Browser rows with a local build: the 3D viewer 15 passed; the title
line, menus and Agent tab 39 passed and 2 failed. Those two wait for the page to lose focus, and fail the same with the
committed build. The manual builds with `-W`, Vale has no error, and the reader's printout is the same as on stack 11.

### 2026-12-24 (sixth, while batching, ghostshift runner) — the strain screen's second stop is looser than its row said

`r2` is the share of a pattern's width misfit that one anisotropic strain explains. The screen stops the fit
under its divisor once one more step is predicted to gain little (`_GAIN_SHARE`). The row said that held r2
to 0.005 of itself. It does not, because the last step's gain is not all that is left.
`generality-review` pointed at the acridine pattern below that went from 0.578 to 0.589.

| `_GAIN_SHARE` | r2 too high by at most | fits over 0.01 | `detected` changed | trial patterns drawn |
|---|---|---|---|---|
| **0.005**, as merged in PR #2612 | 0.060 | 16 | 0 | 2 104 |
| 0.002 | 0.060 | 13 | 0 | 2 328 |
| 0.0005 | 0.020 | 5 | 0 | 2 667 |
| 0, no such stop | the reference | the reference | the reference | 3 457 |

142 fits: the eight standards, 24 patterns made from four of them, 110 simulated of LaMnO₃, fluorapatite and
acridine. Development data, Windows. The row now says this. The value stays for the moment.

*(Done 2026-12-25, with `_GAIN_TOL` at 0.02 beside it: § 2026-12-25 (strain stop). It also answers the open item below.)*

**To do: `_GAIN_SHARE` to 0.0005.** Claude's pick under *Arithmetic accuracy*, since r2 is read to two decimals. It was
built and taken back on the same day: `tests/audit_delta.py` passes a changed number only on an approval dated after
the last one, which is 2026-12-24 too. So it can land from 2026-12-25 with a new date, a line in
`docs/contracts/report-thresholds.md` (r2 can fall by up to 0.054) and a run of the slow strain rows. No `detected` moved
on the 142.

**Open: the other stop on acridine.** `_GAIN_TOL` ends both width fits. On 26 simulated acridine patterns r2 reads up to
0.078 higher than with both stops 100 times tighter, 0.067 of it from `_GAIN_TOL`. 23 of those tighter fits reach the cap of 100 steps
(`_MAX_STEPS`), so the minimum itself is not known. A run with a higher cap would settle whether 0.1 is
tight enough there. The row says so.

### 2026-12-24 (fifth) — the impurity suggestion is gone, and a listed peak stands clear (ghostshift runner, branch `wp2004-peak-list-ruled`)

Base: stack 10 (`7d15549ef`). It carries two of the three commits' subjects on `wp2004-peak-floor`, squashed. All data below are
development data; Windows, `[dev]`, loaded PC.

**Ruled by the maintainer, 2026-12-24: "H. 2 Drop it I. 1."**
- *H, option 2:* the report no longer suggests `add_impurity_phase`. The list of unexplained peaks stays. A version that added a line
  naming both causes, a foreign phase and a wrong cell, was on offer and not taken, so no such line is written.
- *I, option 1:* a residual peak must stand 5σ above the residual beside it as well as above zero.

**The grounds for H.** Faults were planted in six standards, on calculated patterns with counting noise and on the measured ones.

| planted | fits | suggested | named a planted line |
|---|---|---|---|
| foreign lines, 10σ or more | 102 | 96 | 95 |
| foreign lines, 6σ | 34 | 15 | 6 |
| zero 0.2 to 2 FWHM or cell 0.1 to 0.4 % off, no foreign line | 60 | 49 | none there |
| width, occupancy or background wrong | 60 | 16 | none there |
| as fitted | 12 | 3 | |

With it went `reindex_or_recheck_cell` (named only among its alternatives), four limits (`IMPURITY_*`, `SHIFT_*`),
`TextureAnalysis.caveat`, the texture cap and `FitReport.unidentified_phase`. That field landed on `main` the day before for #349 and was never released.
A stored report that names a removed kind opens without it. `THRESHOLDS_VERSION` 1.36.

**What I changes.** The stiff-background LaB₆ pattern goes from 146 rows to 3. The eight `rietx compare` standards go from 186 to 36.
The 11-BM NAC Pawley fit without CaF₂ goes from 84 to 6, and five of the six are the CaF₂ lines. Of 416 planted
lines the old rule found, one is lost. On a simulated hump of 1 200 channels noise still passes in about 6 places, where height
alone lists 194.

**Found while landing it: a foreign line can drop out.** In the sample-holder guide a synthetic steel line, 17σ high, sits at 44.65°. Its Kα1
image is within 0.08° of a tick and counts as matched. The report used to list its Kα2 image at 44.78°. That image does not
stand clear of the Kα1 one, so the line is now in no list. Its place is still the pattern's worst region, and the guide now shows that.

**The regions keep the old rule.** They are cut around the ticks and every residual maximum over 5σ. The first version cut them
around the listed peaks, so the misfit of a peak left out could lie in no region: the regions then held 85 % of brucite's χ² for 92 %, and 3 to 4
points less on NAC, SRM 660c, corundum, fluorite and zincite. They now equal `main`'s, every field, on the eight standards and on brucite as the GUI fits
it. Misfit under 5σ or below the curve with no tick near it is still in no region, as on `main`.
With that fix the fast tests of the touched and tree-wide files read 2 610 passed, 9 skipped, 1 xfailed (Windows, `[dev]`, two workers).

**Indexing keeps its old count.** `indexing/workflow.py` builds the same list for `PawleyValidation.unmatched_observed`, a number no
gate or rank reads. The 27 validations the fast indexing tests run do not move. On real patterns they do:
on SRM 660c the certified cell goes from 17 to 10 and its two supercells from 27 and 30 to 12 each; on corundum 34 goes to 21 and 61
to 28; on zincite 8 to 4 (16 validations in the slow rows of those three, every one changed; brucite and zircon were not run).
So the validation passes `stands_clear=False`, and no indexing answer moves. A question to Mike is drafted, not posted. The satellite
search and a time-of-flight bank ask for the height alone too, as before.

**Not in it.** The branch's strain verdict and the two loading floors belong to `wp2004-last-rows`, which measures them again. The 0.08°
match window (`wp2004-match-window`) is not ruled: the maintainer asked what it is for. `LAYER0_MATCH_TOL_DEG` is untouched, so it can
land on top as one commit.

**Settled by Claude:** `build_layer0`'s new argument is named `stands_clear`. It is off the main surface (`build_report` does not take
it), and the alternative was SciPy's `prominence`. `docs/rulings.md` gets no line: its 2026-11-21 entry already says a removed verdict
leaves its number in a field.

`generality-review` read the rows: tier 3 for `LAYER0_PEAK_SIGMA`, with edits to its text, all made. The four removed limits survive nowhere.

**Gates** (Windows, `[dev]`, three workers): the fast tests of the 222 files that name the report, the audit table, the docs or the
schemas, 10 880 passed, 219 skipped, 37 xfailed and 9 failed. Seven were stale calls and one malformed tag, fixed, and their files pass
again (2 041 passed with the indexing, skill and docs files). The other two are `test_gui_dist.py`, since the GUI's build is left to main.
Slow rows: the report loop, the stiff background and SRM 660c 17 passed, the eight weighed mixtures 8 passed, the agent-eval landing states
8 passed and 1 failed. That one (`test_n1_window_ties_and_no_reachable_state_is_quiet`) fails the same way on `7d15549ef`. Examples 39
passed. GUI vitest 1 311 passed. The manual builds with `-W`, and Vale has no error. The SRM 660c printout reads 6 unmatched peaks for
12. The rows of the slow indexing suite other than the three named were not run.

### 2026-12-24 (fourth) — the last rows that are neither Mike's nor waiting (ghostshift runner, branch `wp2004-last-rows`)

Seven of the 179 unaudited rows were left to settle, and not about 30. Four are settled here, so the baseline is 175. The
other three are the strain verdict's limits. Their replacement is built and measured on branch
`wp2004-strain-verdict`, on top of this one, and it waits for Yue (172 with it). Everything below is development data,
measured on Windows with `[dev]`.

| Row | What it decides | Verdict |
|---|---|---|
| `EXCHANGE_MIN_LOADING` (0.05) | which fitted path is named as the partner of a held one, and which rows the cell printout has | kept, tier 3. With no floor, five of eight standards name the zero or displacement as the partner of a width it supplies nothing of |
| `SOFT_MODE_MIN_LOADING` (0.1) | which paths of a soft combination are listed, and so which combinations a pattern's view of a joint fit keeps | kept, tier 3 |
| `_QUOTABLE_WEIGHT_FRAC` (0.01) | which directions the strain screen may name | kept, tier 3. Without it 14 of 350 ratios are lost and three planted at 4 read 1.6 to 2.3 |
| `STRAIN_MAX_GRAM_CONDITION` (1000) | `StrainAnalysis.separable` | both removed; `gram_condition` is the number. `THRESHOLDS_VERSION` 1.35 |

**A test that patches a default argument's constant tests nothing.** `soft_modes(..., min_loading=SOFT_MODE_MIN_LOADING)`
binds the value at import. Branch `wp2004-report-rows-rest` patched the module's name and read "the views keep the same
modes at 0.03, 0.1 and 0.3". Patched where it is bound, 8 of 145 joint fits keep more modes at 0.03 and 3 keep fewer at 0.3.
The row says so, and the new test patches the default.

**Set aside.** Every other row on the list belongs to someone else:
- Mike's: every indexing, peak-fit and magnetic row. Four look otherwise by name. `OFF_REGION_CHI2_RED_HIGH` and
  `OFF_REGION_DW_LOW` are read only by a time-of-flight bank's sentence (`layer0.py`).
  `io.projects.fullprof._OCCUPANCY_RTOL` is read only in `magnetic_reading`. `TOP_CORRELATIONS_K` caps the list that the
  moment-pair evidence searches (`report/__init__.py`, `sequential.py`), so a pair at |ρ| ≥ 0.95 that ranks sixth is missed.
- Yue's, still open: the overlapped Pawley intensities, the narrow hump, dead channels, the ionic species and the two CIF
  numbers. `CUTOFF_MIN_DEG` (1.0°) is also `dead_channels`' `max_run_deg`. *His dead-channel
  answer did not name it, so the ninth entry leaves its row waiting.*
- `wp2004-peak-list-ruled`'s: `IMPURITY_*`, `SHIFT_*` and `LAYER0_MATCH_TOL_DEG` (the match window is still open).

**Settled by Claude, checked blind 2026-12-24** (tier-3 rows on the judge's `holds`; a report field under the delegation of
2026-11-22):
- Both loading floors stay. The alternative was to list every loading.
- The naming floor stays. The checker leaned the same way and asked for the run without it, which is in the table above. Its third
  option, extremes only among widths 3 esds from zero, would name a wider one as the narrowest.
- `separable` goes. The alternative was the unsourced 1000 at tier 3.

`generality-review` held three rows and called the exchange floor weak for want of a failing case, which it now has.

**The strain verdict** (branch `wp2004-strain-verdict`, one commit and its fix). `detected` asks a ΔBIC of 10 with Hamilton's test in
place of an r² of 0.5, a ratio of 1.3 and six reflections, as the texture screen does. The blind checker sent it to Yue under
the trigger of 2026-11-16. The judge read no trigger, since no action or warning reads the field. The stricter reading stands.
**It is the strain part of `wp2004-report-rows-rest`**, with one change: the scatter the evidence is read against is never under the
pattern's own noise. So that branch owes only its impurity part, which `wp2004-peak-list-ruled` lands.

**Gates** (Windows, `[dev]`): the 47 fast files that name the report, the audit table, the docs or the skill, 3 523 passed and 2 skipped
here, 3 529 and 2 on `wp2004-strain-verdict`. The slow Stephens rows passed on both, 7. On that branch GUI vitest passed 54 in three files,
and svelte-check found nothing. Ruff, Vale (0 errors) and CI's lint checks passed. **One slow row fails, and it fails the same
way on the base** (`29f5f95b2`): `test_the_standards_fire_what_the_pin_says` counts one warning fewer over the eight
standards. The change that dropped it came in with the merged branches, and its re-pin is owed there.
`test_gui_dist.py` was not run, since the GUI's build is left to main.

### 2026-12-24 (third) — the clash table: which statements of a report read one misfit (ghostshift runner, branch `wp2004-clash-table`)

*2026-12-24:* merged in PR #2615.

One known fault at a time was planted in the eight `rietx compare` standards, in the measured pattern and in a noise-only
simulation of it, and refitted twice without the cure: **760 reports**, 33 pairs of statements counted (`2004-batch/`,
`clash_plant.py` and `clash_table.py`; Windows, `[dev]`, development data). The sizes were 0.05, 0.2 and 1 FWHM for a wrong
zero or cell, and two for most others. Biso was not planted on brucite, where it passes the bound. A wrong scale was not planted,
since every refit frees it.

| Pair | Reports | Outcome |
|---|---|---|
| `unmatched_calc` "too little intensity" / the position or width trend | 62 % of 42 288 rows sit on a line with ≥ 90 % of its intensity, 11 % on one with < 50 % | **Clash, fixed**: the text says the observed curve falls below the calculated one |
| a region's `gates_passed` / Layer 1 abstains | 176 | **Clash, fixed**: the text called `gates_passed` the only field to branch on. With the zero 1 FWHM off, 14 of 14 passing regions' readings were near 0.38 of the shift |
| a sample width suggested for lines drawn too broad / that width at 0 | 39 | **Clash, fixed**: not suggested; 0 on the changed tree |
| impurity suggested / none planted | 232 of 696 (54 of 64 with one planted) | Clash. **Fixed** the same day: the suggestion is gone (the fourth entry) |
| strong peaks left out as a shift / no position suggestion | 97 of 113 | Clash, **fixed** with it |
| texture detected / impurity suggested | 16 | Hedged by `caveat`; both went with the suggestion |
| `unmatched_obs` "no reflection" / the satellite arm "on a reflection" | 1 858 of 18 780 rows | Clash: 0.08° against 0.4 FWHM. `wp2004-match-window` changes the 0.08°; the satellite radius is Mike's |
| strain detected / none planted, simulated | 10, all brucite | Two strong lines carry that pattern. The same report names the zero or width. Recorded for the strain verdict's brief |
| background off the peaks (χ² ≥ 3, d < 1) / Layer 0's peaks | 191 | No clash. Peak tails give the same numbers as a stiff background, and both are printed without a verdict |
| background off the peaks / background absorbing ≥ 0.3 | 3 | No clash: the stiff and the free failure speak apart |
| immature by Rwp / ≥ 40 % of the misfit readable | 53 | The maturity limits stay (2026-12-23); the text fix covers it |
| abstained / texture, strain or gap ≥ 1.5 speaks | 68 | By design: a direction is a cause of immaturity |
| gap ≥ 1.5 / a position or width suggestion above 0.25 | 3 | No clash |
| gap ≤ 1.1 / an intensity suggestion above 0.25 | 4 | No clash. 38 at any confidence |
| two position suggestions / called separable | 23 of 106 | Four of 21 short refits named the wrong one of zero and cell at ≥ 0.5. The separability limit stays (2026-12-23) |
| size or strain / the instrument's widths | 161 | One trend, repeated by design and named as alternatives |
| asymmetry suggested / none planted, simulated | 13 | A fixed 0.5 for a displaced line's shape. Recorded, not changed |
| `PEAK_WIDTH_LAW_MISMATCH` / widths right, simulated | 30 | Outside `report/`: on brucite the census measured 0.046° for lines drawn 0.223° wide. WP-2005's |
| texture / Biso or scale; Biso / scale; GoF² / χ²; trend / microstructure separable; `expected_delta_chi2`; `MODEL_FAR_FROM_DATA` / immature | 0 each | No clash |

The other pairs are in `clash_counts.json`. The report was silent in 74 reports with Layer 1 on and a GoF of 1.3 or more, mostly
under a stiff background, a wrong occupancy or a wrong Biso. Its numbers move there and nothing more is printed (ruled 2026-11-21).

**What moved.** On the re-run, 41 active suggestions in 39 reports are gone, and every other suggestion and confidence is
identical. `THRESHOLDS_VERSION` 1.34. No row changed in the audit table, and no threshold moved.

**Settled by Claude, checked blind 2026-12-24** (reader text and reader output, delegated 2026-11-22):
- The `unmatched_calc` text says what the code measures. The alternative was a new observed-over-calculated field, which no case asks for.
- `abstained_reason` is read before `gates_passed`. The alternative was a gate code that fails every region, which reports a failure nobody measured.
- The width suggestion is not emitted. Claude's first pick kept it, marked inactive. The checker preferred the asymmetry
  suggestion's rule in the same function (a parameter at 0 asked for less), and that stands.
- The peaks left out as a shift are recorded and not rebuilt. Both went with the suggestion
  (the fourth entry).
- Strain's false detections on brucite are a count for that same brief. If `detected` stays, "measures the specimen, not the
  residual" is false under a wrong zero or width, and is owed a correction.

**Where it meets the waiting branches.** `wp2004-match-window` gains conflicts in `report.md`, `help.py`, `layer0.py` and
`schemas.py`: keep this text and that branch's radius. `wp2004-peak-floor` gains one in `concepts/report.md`.
`wp2004-report-rows-rest` gains none: every file it conflicts in conflicted with stack 9 already.

**Gates** (Windows, `[dev]`): fast tests of every file naming the report, the docs or the GUI, 19 160 passed, 545 skipped,
43 xfailed and 2 failed. Both failures are `test_gui_dist.py`, since the GUI's build is left to main (`GUI_DIST_PUBLISH`); with a local build that file passes, 17. Slow report
rows 4 passed, SRM 660c 6 passed, alarms 9 passed and 1 xfailed, GUI vitest 1 312 passed. The LaB₆ printout loses one line, a
suggestion at confidence 0.10 to free a strain that is already 0.

### 2026-12-24 (second) — what the report's screens cost (ghostshift runner, first commit of `wp2004-report-rows-rest`)

The strain and texture screens take about a third of the time they did. A plain fit never paid it.
`Refinement.report()` does, and so do `fit(stage_reports=True)` and the GUI's Report tab. Run in turn on one PC, both screens
together fell from 0.21 to 0.10 s on fluorite and from 3.50 to 1.33 s on fluorapatite (development data; Windows). The aim of
5 % of the shortest fit is **not reached**: on fluorite, whose fit takes 1.4 s, the screens take 9 % of it. `r2` moved by at
most 0.0053 over 28 patterns, and no verdict moved.

*Merged in the c4aacd stack:* the solve that survives a peak whose columns underflow, from the entry below, now
works on a copy of the matrix, because the width fits and the texture screen share it. A test holds that. The width
esds of the entry below are read off that shared matrix too. Read again after the merge, on the same fits: on the
eight standards r2 moved by at most 0.0013, and the ratios and the narrowest width over its esd agree to four digits. On one
simulated acridine pattern r2 went from 0.578 to 0.589. The row of
`_GAIN_SHARE` is the one `generality-review` asked for, tier 3.

**Not in it.** The branch's other commits remove the impurity suggestion (ruled the same day, the fourth entry) and the limits of
the strain verdict (branch `wp2004-last-rows`).
*2026-12-24:* this entry's commit is on `main`, in PR #2612.

### 2026-12-24 — the report's screens: a verdict that no longer follows its solver (ghostshift runner, branch `wp2004-screen-defects`)

*2026-12-24:* merged in PR #2601, all but the match window below.

Base: stack 7 (`3d8978820`). All standards below are development data; Windows, `[dev]`, loaded PC.

**The strain screen.** *Reproduced* on CPD brucite as `rietx compare` fits it. The old arm's r² read 0.81, 0.54,
0.33, 0.28 and 0.22 at 4, 8, 16, 32 and 128 steps, and `detected` was True up to 8. *Cause*: it
extracted a width per reflection first. Two peaks at one position do not determine a width each, so those
widths never settled, and four steps with a clip on each acted as the regulariser. *Fix*: the pattern itself is
fitted three ways, each to its minimum: one Λ, the Laue-allowed Stephens patterns with σ²(M) ≥ 0 held, and
a Λ per d-spacing. r² is the second's gain over the third's. A χ² at its minimum is well determined
where the widths are not. A stop 100 times tighter moves r² by at most 0.002 over 28 patterns.

| pattern as fitted | r² old → new | ratio old → new | detected |
|---|---|---|---|
| SRM 660c | 0.06 → 0.11 | 1.1 | no |
| corundum | 0.17 → 0.01 | none → 1.73 | no |
| zincite | 0.42 → 0.15 | 1.60 → 1.42 | no |
| fluorite | 0.46 → 0.43 | 1.27 | no |
| brucite | 0.81 → 0.47 | 3.20 → 1.87 | yes → no |
| NAC, CaF₂ in it | 0.00, 0.40 → 0.01, 0.42 | 1.07, 2.89 | no |
| LaB₆ capillary | 0.02 → 0.15 | 1.47 | no |
| fluorapatite | 0.02 | 1.08 | no |

*Planted*: a directional strain drawn into four measured patterns, their own misfit and noise kept, widest
over narrowest 1.4 to 3.5, twenty cases. Detected 18 (old 12), ratio within 36 % of the planted one
(old: off by up to 79 %). The two missed are cubic, planted at 1.39 and 1.41. The four isotropic controls
stay silent. On brucite the isotropic control is detected. Its own strain is directional (WP-0601),
so it is no control.

*Simulated patterns, on main's own fixture* (2026-12-24, at the merge with main 7881f553a). WP-2348 had
scored the old arm on 48 simulated runs, one axis planted twice as broad (`2348-probe/step_limits.py`,
seeds from 0). Both arms read the same fits (`2004-batch/strain_arms.py`):

| structure | runs | old: axis named, `detected` | new: axis named, `detected` | ratio over the true one, new |
|---|---|---|---|---|
| LaMnO₃, to 20° and 30° | 28 | 26, 12 | 28, 28 | 0.99 to 1.27 |
| fluorapatite | 12 | 2, 0 | 12, 12 | 1.02 to 1.50 |
| acridine | 8 | 0, 0 | 7, 7 | 1.47 to 14.1 |

Neither names a wrong axis. On acridine the direction is right and the ratio is not: the narrowest
fitted width sits near zero, so the quotient is large. The next paragraph answers it.

*A ratio only between widths the data see* (2026-12-24, branch `strain-ratio-esd`). Every fitted width now has an
esd, from the normal matrix of the Stephens fit, scaled and inverted as the package's own is. A width under 3 of its
esds (`STRAIN_WIDTH_SIGMA`, equal to `PHASE_SUPPORT_SIGMA`, WP-1523's number for an unseen phase) is not named. The ratio needs both.
`StrainAnalysis.narrowest_over_esd` carries the number.

| patterns | axis right, before → after | `detected` | ratio quoted | ratio over the true one |
|---|---|---|---|---|
| LaMnO₃, 28 | 28 → 28 | 28 → 28 | 28 → 28 | 0.99 to 1.27, unchanged |
| fluorapatite, 12 | 12 → 12 | 12 → 12 | 12 → 12 | 1.02 to 1.50, unchanged |
| acridine, 8 | 7 → 8 | 7 → 8 | 7 → 1 | 1.47 to 14.1 → 1.47 |
| the 20 planted in measured patterns | 19 → 19 | 18 → 18 | 20 → 20 | 0.86 to 1.36, unchanged |
| the 75 planted textures, 90 rows | no strain planted | 0 → 0 | 83 → 69 | no strain planted |
| the eight standards, 9 phases | no known axis | 0 → 0 | 9 → 8 (corundum, 1.73) | no known ratio |

Settled by Claude, each checked blind by the `decision-check` agent on 2026-12-24:
- *`detected` without a ratio* holds the broadest width over the upper end of the narrowest's 3 esds to the existing
  `STRAIN_MIN_ANISOTROPY`. Grounds: both numbers were there, and an unmeasured ratio must not read as isotropic
  (Rule 4). On 1 400 isotropic patterns with few reflections it calls 93 directional. The old code called 118, and r²
  and settling alone call 126. Asking 3 esds of the difference as well calls 70 and is a second kind of verdict. The checker agreed, as a lean.
- *A width of exactly zero follows the same rule*, so the broadest is named beside it. It named nothing before. Agreed.
- *That least ratio is not reported.* The checker leaned towards a field for it. It was built and measured: it read
  "at least 2.5" to "at least 4.8" on four acridine patterns planted at 2, and "at least 32" on a fluorapatite one planted at 3.4.
  A bound that is wrong is worse than none.

*What the esd does not cover.* It is the width fit's own, with the instrument's widths and the background held. On weaker
strain with the profile refined, ratios with the narrowest width at 5 to 38 esds still read 1.7 to 5.6 times too large.
The help entry of `anisotropy` says so.

*Tried and dropped: 3 esds of the width's square* (2026-12-24). It asks 6 of the width's own, because a pattern near
zero answers in proportion to a Lorentzian width and not to its square. On 1 400 isotropic patterns of 8 to 11 lines it lowers the false
`detected` from 93 to 36, and on 2 000 with an axis planted the right ones from 1 736 to 1 545.

*The width over its esd, against a refit with the width held at zero* (2026-12-24, 28 phases with the narrowest width at
3 to 13 of its esds). The root of the rise in χ² over χ²_red is what the ratio should equal. Its median is 0.86 of it, from 0.42
to 2.0. In five of the 28 the root is under 3, so there the esd is somewhat small. The square's ratio is half
the width's by its definition, and lies further off.

*Left as it is.* The arm folds the instrument's Y in only where a width is exactly zero. A width that is not zero and not
seen could ask the same. It would change which column is read, so it needs its own measurement.

*Cost.* The esd adds 0.01 to 0.15 s a phase. On LaMnO₃ the whole screen takes 40 CPU seconds and 248 MB at 1 175
reflections, and 64 and 693 MB at 2 097 (one BLAS thread, loaded PC; 33 and 249 MB, 69 and 690 MB before). Its
matrices are reflections by reflections, so #2104's gigabytes do not arise here.

*The replay of the 48.* Those runs chose no number here. The first replay did not finish: with the profile held, a peak past the end of the acridine pattern
left a column whose square underflowed, the step was NaN, and `_solve` raised its damping without
end. Such a column is now exactly zero, and a step that is not a number ends the solve with
`settled` False (`test_a_peak_whose_column_underflows_does_not_stop_the_solve`). The other 44 runs
read the same before and after. `optimize/lm.py` and `blocked.py` equilibrate the same way for the
refinement itself. Their loops are bounded, so they cannot hang, and they are left as they are.

*Met on the way*: (1 0 1) and (1 0 -1) coincide in a trigonal class, and left apart the block gave one all the
width and the other none. They now share one width, the intensity-weighted mean of their variances.

**The texture axis, and the three `TEXTURE_MIN_*` rows.** *Reproduced* with 75 planted textures: five standards,
three axes each, r 0.5, 0.7, 0.85, 1.2 and 1.6, each refitted with the standard's own plan and no texture.

| standard | detected, old → new | wrong axis given, old → new | right axis named, new | planted axis listed, new |
|---|---|---|---|---|
| corundum | 13 → 13 | 3 → 0 | 8 | 5 |
| SRM 660c | 10 → 8 | 0 → 0 | 6 | 2 |
| fluorite | 8 → 5 | 2 → 0 | 2 | 3 |
| zincite | 14 → 13 | 4 → 0 | 6 | 7 |
| NAC | 6 → 10 | 1 → 0 | 5 | 5 |
| all | 51 → 49 | 10 → 0 | 27 | 22 |

*Cause*: platy along one axis resembles needles along another, and the arm always gave its best scorer. The score was
read off intensities partitioned under overlap, weighted by area and not by σ, on a grid of r. *Fix*: every
trial is an exact solve on the pattern's χ², r is solved for, and the ranking is kept. An axis is named where the
next trails by 10 in ΔBIC (Schwarz 1978; Kass & Raftery 1995). The count is Kish's effective number of peak
heights. With the plain count, zincite planted on (1 0 1) at r 0.7 was named (1 0 2).
*Detection* asks that lead over no texture too. Without it the pore fixture of WP-1057, whose misfit is
missing contents, read as texture at r² 0.53.

*Real texture*: CPD brucite is platy along (0 0 1). There a March r on (0 0 1) refines to 0.656(9) and
GoF falls from 7.2 to 2.8. The old arm called texture and named (2 0 -1). The new one calls none: about
two strong lines carry that pattern. It lists (0 0 1) among 17 axes. **This is a loss**: a true detection with a wrong axis
became silence with a ranking. Zincite as measured shows the same limit from the other side. r on (1 0 0) refines to 0.956(5)
and on (0 0 1) to 1.023(3), and each lowers GoF from 1.55 to 1.50.

*The limits*: `TEXTURE_MIN_REFLECTIONS` is arithmetic and now counts heights, coincident lines once.
`TEXTURE_MIN_STRENGTH` was planted at r 0.97 to 0.995 with counting noise alone: the phase scale moves by at most
0.4 %. `TEXTURE_MIN_R2` is **removed**: it changed no verdict on the 75, nor on 30 states
with one atom's occupancy cut. The effective count is at most 26 on those (more was not measured), where the evidence bar already asks an r² of
0.4 or more. A range end also decides now: an axis whose r still improves at 0.25 or 4 is listed and never named. Cost per
phase 0.07 to 0.65 s, against 0.06 to 1.03 s.

**The match window: built, not merged, a question for Yue.** The code is on branch `wp2004-match-window`. *Reproduced* with lines planted at 300 random places in each pattern, 30σ high and as wide
as the line nearest. The share each window hides:

| standard | lines per FWHM | 0.08° | 0.4 FWHM | 0.85 | 1 |
|---|---|---|---|---|---|
| SRM 660c | 0.031 | 0.07 | 0.02 | 0.05 | 0.08 |
| corundum | 0.211 | 0.14 | 0.14 | 0.29 | 0.32 |
| zincite | 0.076 | 0.08 | 0.04 | 0.12 | 0.14 |
| fluorite | 0.042 | 0.04 | 0.05 | 0.08 | 0.08 |
| brucite | 0.173 | 0.08 | 0.13 | 0.20 | 0.22 |
| fluorapatite | 0.373 | 0.40 | 0.19 | 0.43 | 0.48 |
| NAC, 11-BM | 0.016 | 0.40 | 0.00 | 0.01 | 0.01 |
| LaB₆ capillary, 11-BM | 0.022 | 0.26 | 0.01 | 0.03 | 0.03 |

The rate follows 1 − exp(−2wn), w the window in FWHM and n the lines per FWHM. *Cause*: an angle cannot follow the
peak width. *Proposed*: 0.85 of the FWHM the fit drew at the line, which is Sparrow's (1916) limit for two equal
Gaussians. `UnmatchedPeak.match_tol_deg` records it.

*Why not the 0.4 of the time-of-flight bank and the satellite arm.* A misplaced line leaves its lobes at 0.42 FWHM, so
0.4 lists them all. With the zero 0.1 to 0.7 FWHM off in seven of these standards and nothing foreign planted, 28
fits, the report counted 204 foreign peaks at 0.4, 102 at 0.85, 76 at 1 and 41 at 0.08°. At 0.4 the wrong-cell
test (`test_wrong_cell_alternatives_belong_to_the_geometry`) also lost the zero and offset alternatives.

*Why it waits.* CONTRIBUTING.md § A heuristic needs its tier sends two things to him: a value that alters what a
default does for every user, and the threshold of a warning. The first is this window. The second is
`EXTRA_PEAK_ON_REFLECTION`, which reads the same 0.08° and keeps it on the branch too. At 0.4 FWHM the holder guide's peak, 0.041° from a line, would lose the warning; at
0.85 it keeps it.

*As fitted*, `unmatched_obs` / `unmatched_calc`, 0.08° → 0.85 FWHM: 660c 12/17 → 13/16, corundum 12/8 → 12/12,
zincite 8/2 → 8/5, fluorite 5/1 → 5/3, brucite 87/5 → 18/9, fluorapatite 6/9 → 7/11, NAC 50/84 → 109/35, LaB₆
capillary 7/56 → 37/25. That is `rietx compare`'s NAC plan. The manual and the release note quote
`examples/nac_11bm.py`, 53/85 → 115/34. The rows added on NAC all sit on a drawn flank. The impurity suggestion goes on brucite (0.3)
and stands on NAC (0.4) and the capillary (0.5).

**What it would cost** (task added). On the 11-BM LaB₆ pattern with the zero 0.1 FWHM (0.0014°) off, the
impurity suggestion rises from 0.5 to 0.9. The rows behind it stand 1 to 2.6 FWHM off strong lines, in tails the old
window hid. Layer 2 reads a position error only in the 15 regions Layer 1 attributes, and most of these rows lie in others.

**Other windows that are not in line widths, left as they are**:
- `SHIFT_PAIR_WINDOW_DEG` (1.0°) pairs a displaced line with its partner. A cell error moves a line by an angle
  that has nothing to do with its width, so a width is no better unit. It is still 180 FWHM on 11-BM.
- `SHIFT_TICK_PROXIMITY_FWHM` reads the pattern's median width and not the local one.
- The region padding in `layer2._impurity_evidence` has a 0.05° floor, 9 FWHM on 11-BM.
- The region gap, max(20 steps, 0.15°), sets how regions are cut and matches nothing.
- `build_layer0(result)` without a model keeps 0.08°. `viz.plots.plot_for_vlm` and the indexing validation
  (`indexing/workflow.py`, Mike's area) call it so.
- The time-of-flight bank and the satellite arm keep 0.4 FWHM (Mike's area). The lobe argument applies to a bank too.

**Checked.** The `decision-check` agent agreed on all six calls (strain method, texture naming, texture detection, match
window, the new field, the GUI's text). It was only partly blind: its searches met four of the picks. The
`generality-review` agent refused two rows. The match window is tier 3 and needs Yue's date. `TEXTURE_MIN_R2` had no case of its own, so it went. It also asked for the
edits now in seven other rows. It noted that `min_weight_frac` changed meaning in both arms: a share of the largest
height over its esd in the texture arm, and of the largest intensity in the strain arm.

### 2026-12-23 (part B) — twelve limits become numbers, `HIGH_CORRELATION` becomes `info` (ghostshift runner, branch `wp2004-limits-to-numbers`)

On brief 3's answer ("skip it", the entry below). The branch stands on `wp2004-rulings-1223`.
*2026-12-24:* merged in PR #2601.

**What a reader sees.** `tests.reader_output` on the SRM 660c fit loses one summary line: "Fitted
`instrument.geometry.sample_displacement` = -0.0791559 stands 67σ from 0 but is exchangeable with the held
`instrument.zero_shift` (R² = 0.9988) …". The fit holds the zero and frees the
displacement, as NIST's protocol does, so the line cast doubt on a right fit.
- *Exchange:* the summary no longer says that a fitted parameter is exchangeable with a held one.
  `r2` and `partner_significance` say it, and `compare_rivals` gives the χ² ratio with no 10 % bar.
- *Le Bail gap and contents:* the summary quotes neither. `lebail_gap.ratio` and the per-region intensity
  coefficients hold both.
- *Abstention:* `resolution_limited` reads `unreadable`. The broad-peak case still shows itself: every
  misfitting region fails the Gram condition, and five fail nothing else at a median local R² of 0.957.
- *`collect_better_data`* is gone, since that abstention was its one writer.
- *`HIGH_CORRELATION`* is `info` with no suggestion. On the eight standards the warnings per fit fall
  from 8.0 to 3.75 under `qpa` (`tests/data/suite_alarms.json`, re-pinned on Windows; no other code moved).

**Done.** Twelve constants and the two `REINDEX_MIN_FAR_*` are deleted with their readers. A stored
`Statistics.identifiability_clause` is dropped at read. `THRESHOLDS_VERSION` is 1.29.

**The agent evaluation.** No round was run. No answer key moves, because each rests on a χ² ratio or a
planted truth. The landing states are now checked on the numbers, and the notes behind the keys say the
physics. The placement arm `report_stat` is retired with its projection, and archived rounds still
re-grade (`PROTOCOL.md`, amendment of this date).

**Tests deleted**, because what they pinned is gone: the shape check of the exchange sentence, three
tests of the sentence beside the statistics, one of `collect_better_data`, and four of the placement
projection. A test that a stored sentence opens and is dropped, and one that the retired arm is refused,
are new. The harness phrase that quoted the live sentence is now held to `PROTOCOL.md`.

**Settled by Claude**, checked blind (`decision-check`, four calls, all agreed):
1. `HIGH_CORRELATION` stays a code at `info`, as its brief's option (a) said. Alternative: delete the
   code, by the general rule of § Demotion. His specific answer outranks the general rule.
2. `Statistics.identifiability_clause` goes, and an old file opens without it. Alternative: keep the
   field at `None`, which is a name with no writer.
3. `ExchangeFinding.exchangeable` goes, and the skill names no replacement bar. Alternative: keep the
   boolean, which is the two limits under another name.
4. The `resolution_limited` kind goes with its three limits. Alternative: keep the kind, which needs them.

**Read by the `generality-review` agent.** The removals, the demotion and the abstention kind hold.
Corrected on its findings: `STAGE_SLOW_DESCENT` sent a reader to a suggestion `HIGH_CORRELATION` no longer
has; two rows left out counter-evidence or named a removed limit; stale wording in
`optimize/identifiability.py` and the help.

**Open.** `CORRELATION_GUARD` (0.98) is WP-2005's and stays `unaudited`.

### 2026-12-23 (last) — the three briefs answered: two suggestions dropped, nine gates kept (ghostshift runner, branch `wp2004-rulings-1223`)

**Ruled by Yue 2026-12-23**, on the three briefs of the entry below: "1. Drop both. 2. Stay silent.
3, skip it."
1. The fit report stops suggesting `reindex_or_recheck_cell` and `increase_background_flexibility`. The
   numbers behind them stay, and re-indexing stays a named alternative of `add_impurity_phase`. #2456 is met: the
   suggestion that counted ill-conditioned regions is gone, and no fitted offset is quoted.
2. The nine limits that keep the report silent stay. No behaviour changes.
3. The agent run is waived for the twelve limits behind sentences and for `HIGH_CORRELATION`, whose run was
   deferred on 2026-11-22. Both follow on branch `wp2004-limits-to-numbers`.

**What a reader sees.** `tests.reader_output` (SRM 660c) is unchanged. On fluorite as fitted the list is
empty, where the wrong-cell suggestion was its one entry. On 11-BM NAC it loses the background entry
(0.355) and keeps the impurity one.
An abstained report with no strong unmatched peak no longer names the cell. How many regions sit past the
validity radius is on no field, so a reader counts the gate failures on `report.attribution`.

**Done.** `reindex_action`, `note_background_crosstalk` and `BACKGROUND_INCREASE_CAP` are deleted. Both kinds stay
in `ActionKind` as alternatives. `REINDEX_MIN_FAR_*` now only sorts an abstention, and `OFF_REGION_*` only
switches on a time-of-flight bank's sentence, which is Mike's. The nine limits are tier 3, dated.
`THRESHOLDS_VERSION` is 1.27, since stack 7 takes 1.26.

**Settled by Claude**, checked blind: the impurity suggestion loses its remark that "the background is also
under-flexible here", which read the same two thresholds. Ground: a removed verdict leaves its number in a
field and prints nowhere new (2026-11-21). Alternative: name `increase_background_flexibility` on every
impurity suggestion. The cost is a task above: on a hump, noise is still suggested as an impurity.

**Read by the `generality-review` agent.** The removals and three rows hold. Six rows are corrected on its
findings: a test the fits did not make, a reader left out, and the validity radius, which an isolated
Gaussian line never trips however far it moved (the linear fit reads at most 0.36 FWHM).

### 2026-12-23 (latest) — the thresholds that were left, sorted (ghostshift runner, branch `wp2004-gates-settled`)

Every constant this WP still had at `unaudited` now has a route in `2004-batch/rows.json`: 8 settled
here, 26 in three briefs to the maintainer, 17 that need a measurement or a fix first, 10 of Mike's and
one of WP-2005's. No refined number moves.

**Done.**
- #2456: the wrong-cell suggestion prints no fitted offset.
- `SUGGEST_SEED_ROUGHNESS` and `SUGGEST_SEED_STEPHENS` are gone. `suggest()` reads the plan's own two seeds.
- A scan's summary has no sentence on misfit between the peak regions. `THRESHOLDS_VERSION` is 1.26 as
  landed, after WP-2018's 1.25.
- `COVERAGE_*` (2) and five `CUTOFF_*` are at tier 3, report only.
- `MISFIT_ALPHA`, `MISFIT_BIC` and `RIGID_BODY_MISFIT` are removed on WP-2018's branch, not here.

**What a reader sees.** `tests.reader_output` (the SRM 660c fit) is unchanged. On 11-BM NAC the
summary loses two lines: "Between the peak regions the residual is systematic (χ²_red=2.5 over 12275
channels, Durbin-Watson d=0.40 where 2 is uncorrelated)." and "No region entry covers this misfit."
`tests/data/nac_termination_golden.txt` was edited by hand to match, and its slow test passes on stack 7.

**Measured** (Windows, Python 3.12, `[dev]`, a loaded PC; development data). One error at a time was
planted, without a refit, in five converged standards (CPD corundum, fluorite and zincite, NIST SRM 660c,
11-BM NAC): 80 fits, and the 5 as fitted.

| Position reading, planted shift | regions passing the gates, wrong | failing, wrong |
|---|---|---|
| 0.05-0.2 FWHM | 33 % of 180 | 82 % of 99 |
| 0.6 FWHM | 49 % of 68 | 85 % of 79 |
| 2 FWHM | 100 % of 68 | 94 % of 65 |

"Wrong" is off by more than half the shift, or 0.05 FWHM if larger. The fit's own misfit is in it.

| Report abstained as | fits | true cause listed (first) | with the four gates and the Rwp bar open |
|---|---|---|---|
| immature | 23 | 12 (4) of 2.4 actions | 12 (3) of 6.5 |
| unreadable | 8 | 0 of 1.8 | 8 (2) of 5.8 |

Opening the explained-fraction bar alone lists the cause in 4 of those 8, first in one.

- *Wrong-cell suggestion:* on 14 of 45 fits with the cell and zero right (first in 8), and on 5 of 10
  whose cell was off by 0.6 or 2 FWHM.
- *Stiff-background suggestion:* first on corundum, fluorite and zincite when only the size was wrong. A hump of half the
  median background made it appear on zincite and SRM 660c alone.

**Defects found, not fixed** (task added):
- **The Stephens strain screen has not converged after its four Gauss-Newton steps.** On CPD brucite
  `ref.report()` gives r² 0.81, ratio 3.2 and `detected=True`. At 40 steps it gives 0.25, 1.8 and `False`.
  Fluorite, zincite, NAC and both LaB₆ patterns agree to 0.001. The GUI prints a sentence from this flag.
  The six strain rows wait on it.
- **The texture suggestion can name a wrong axis as if it were resolved.** Brucite is platy on (001). The
  report names (2,0,−1) at r = 4.0, the end of the search grid, and says to use that axis.
- **`LAYER0_MATCH_TOL_DEG` is an angle.** Its 0.08° is about half a FWHM on the lab standards and 15 on 11-BM
  NAC, where a foreign line that far from a reflection counts as matched. The time-of-flight arm uses 0.4 FWHM.
  Put it in line widths, then measure the impurity thresholds again. `EXTRA_PEAK_ON_REFLECTION` reads it too.
- The three `TEXTURE_MIN_*` rows: plant March textures and read them through `build_report`. This session's
  probe used other peak windows (r² 0.17 against the report's 0.05 on corundum), so its numbers are not
  quoted. The rows also need an injected case for the reflection count and one for the strength.

**Settled by Claude**, checked blind (`decision-check`, eleven calls):
- The between-peaks sentence goes, on the ruling of 2026-11-16 (a summary line on a tuned threshold).
  Alternative: keep it at tier 3. The bank's sentence stays, since time of flight is Mike's.
- The seven report-only settings stay. Alternative: bring them to the maintainer.
- Both seed aliases go. This session had leaned to keep them at tier 3, and the checker's ground was better.
- The strain and impurity rows are held for the defects above. Alternative: tier them now.
- The checker would have removed the two suggestions without asking. They went to the maintainer, because the shift's
  brief sends every change to a default report there unless a ruling names it.

**Generality.** The `generality-review` judge: the seven report-only rows hold once corrected, and the
corrections are in. Both removals hold. The three texture rows did not hold, and went back to `unaudited`.

**Tests.** Fast files touched, on this tree or an earlier commit of the branch: `test_background_auto`,
`test_fitreport_layers`, `test_capabilities`, `test_audit_table`, `test_suggest`, `test_skill`,
`test_flank_lobes`, `test_docs_consistency`, `test_portability`, and one test of `test_tof_refine`. All passed. No
suite and no slow row was run.

### 2026-12-23 (3rd) — the gap's early stop is tested by what ends it

`test_the_gap_stops_within_its_bound_where_peaks_crowd[0.85]` failed on GitHub's Linux (run 51412945224):
172 cycles against a bar of 0.8 × 210. The ratio was 0.07 % off the settled one, against a bound of 0.5 %.
On Windows the counts are 162 of 240, and 157 of 227 at `occ` 1.0, so the saving depends on the machine. The
test now holds the bound, and that the partition ended while the stops of a Le Bail stage were not yet
met. No other test of the partition bars a saving in cycles.

### 2026-12-23 (later) — the Le Bail gap stops once its ratio has settled (ghostshift runner, PR #2563)

The entry below ran the comparison until every free peak height had settled. That took 187-250 s on
a pattern of 2 900 reflections, longer than the rest of the report (123 s). The report prints one
ratio from it, to two decimals at most. It now stops once that ratio has settled, in 26-39 % of the
time, and the ratio was within 0.5 % of the settled value on every pattern traced.

**Done.**
- `CompiledModel.lebail_update(misfit_tol=...)` stops a partition on its Rwp. Only the report's gap
  asks for it, so no Le Bail fit moves.
- `report.schemas.LEBAIL_GAP_TOL` = 0.001 and `model.forward.LEBAIL_MISFIT_STREAK` = 3, each with an
  audit row. The cap and `settled=False` at the cap are unchanged.

**The rule.** The solve already computes how much its next full step would lower χ² (the Newton
decrement). Half of that over χ² is the relative fall in Rwp still to come. The partition stops when
this is under 0.1 % for three iterations running. A small step is never read as convergence: on the
2 903-reflection pattern the ratio stayed 75-78 % low for 45 iterations of tiny steps, and the
prediction stayed at 50-59 % throughout.

**Measured** (2026-12-23, Windows, Python 3.12, `[dev]`, a loaded PC). 504 partitions, from final fits
and from the report at each stage, were run on until the solve could move no further:

| Pattern | Reflections | Settled ratio | Stopped, off by | Time to a stage's stop → now |
|---|---|---|---|---|
| Standards and round robin, 251 states | 18-329 | – | at most 0.035 % | 105 → 99 s in all |
| simulated, true structure | 294 | 1.045 | 0.000 % | 0.5 → 0.5 s |
| simulated, one occupancy 15 % off | 294 | 1.928 | −0.016 % | 0.5 → 0.4 s |
| simulated, true structure | 1 091 | 1.145 | −0.044 % | 25 → 15 s |
| simulated, one occupancy 15 % off | 1 091 | 6.037 | −0.074 % | 23 → 16 s |
| simulated, true structure | 2 904 | 1.361 | −0.44 % | 250 → 66 s |
| simulated, one occupancy 15 % off | 2 903 | 10.60 | −0.33 % | 187 → 73 s |
| simulated, true structure | 4 003 | 1.508 | −0.42 % | 316 → 105 s |
| simulated, one occupancy 15 % off | 4 003 | 13.23 | −0.38 % | 274 → 133 s |

- *What a tighter setting buys.* At 0.02 % and three iterations the worst case is still 0.39 % low.
- *One iteration is not enough.* It stopped the 4 003-reflection pattern 1.7 % low.
- *A rigorous bound* on the distance left (the dual of the same convex problem) reads 12 to over
  1 000 times too large at 294 reflections, so it would save nothing.
- *The 1.5 sentence.* One simulated fit of 46 sits at 1.50004 and stops just under 1.5.
- **A true structure can cross 1.5.** The 4 003-reflection one settles at 1.51, which corrects the
  entry below ("no fit with its true structure crosses 1.5"). The likely cause is that free heights
  outnumber the 3 500 points and fit noise. `LEBAIL_GAP_NOTABLE` is in the batch to the
  maintainer, and this belongs beside it.

**Settled by Claude 2026-12-23**, under DESIGN-RULES Rule 5 *Arithmetic accuracy*: the stop, over the
alternatives above and over leaving a Le Bail stage's own.

**Generality** (the judge's verdicts). `LEBAIL_GAP_TOL`: **holds**. `LEBAIL_MISFIT_STREAK`: **holds**,
though two iterations would do. The changed evidence of `StageSpec:lebail_tol`: **holds**. It asked
for a two-sided error, for the choice and check patterns to be told apart, and for no claim of a
bound. *Author:* all done.

**Tests** (Windows, `[dev]`). One fast test and two slow rows added. Nine touched files, fast: 528
passed, 1 skipped, and one red on a statistic not set as mathematics in the theory page; fixed, and
the manual, audit and docs files re-run at 148 passed, 1 skipped. Slow report and Le Bail rows: 16
passed. The whole suite was not run on this change.

### 2026-12-23 — the Le Bail gap reads a settled partition (ghostshift runner, PR #2563)

The report compares a structural fit with a fit whose peak heights are free, to say whether the
structure is what is wrong. The free heights were worked out in five passes, which is too few where
peaks overlap, so the comparison understated a wrong structure. It now runs until the heights stop
changing. On a simulated pattern with one site's occupancy 15 % off, the ratio goes from 1.17 to 1.93
and the report now says that the intensities are the problem. The price is a slower report: 2 s more
on fluorapatite.

**Done.**
- `report/layer0.lebail_gap` takes `Stage.lebail_cycles` and `Stage.lebail_tol` as its cap and stop.
  `LEBAIL_GAP_CYCLES` is gone, with its audit row.
- `LeBailGap.settled` and `StageReport.lebail_gap_settled` read `False` where the cap was met.
- `THRESHOLDS_VERSION` is 1.23 as landed.
- `diagnostics-reading.md` is 2 bytes under its budget, from 49 over. No row changed.

**Measured** (2026-12-23, Windows, Python 3.12, `[dev]`, other sessions running, so the times rank
and do not time). The ratio at 5 cycles, then settled:

| Pattern | Reflections | At 5 | Settled (cycles) | Gap's time | Fit |
|---|---|---|---|---|---|
| SRM 660c | 30 | 1.088 | 1.088 (5) | 0.03 s | 1.7 s |
| corundum | 64 | 0.997 | 1.011 (14) | 0.4 s | 2.0 s |
| fluorapatite | 329 | 0.980 | 1.058 (22) | 1.9 s | 5.1 s |
| 11-BM NAC | 140 | 1.163 | 1.163 (8) | 0.3 s | 2.2 s |
| BT-1 LaMnO₃ | 296 | 1.167 | 1.267 (102) | 0.3 s | 1.5 s |
| issue #740's pattern | 76 | 0.257 | 1.018 (31) | 0.01 s | 0.5 s |
| cpd-1a | 111 | 0.549 | 0.634 (23) | 1.2 s | 5.2 s |
| cpd-1c | 111 | 0.821 | 0.943 (28) | 1.7 s | 6.8 s |
| simulated, P2₁2₁2₁, true structure | 1 106 | 0.297 | 1.131 (210) | 7 s | 2.5 s |
| the same, one atom missing | 1 106 | 3.716 | 6.613 (259) | 3 s | 2.7 s |

- *Light, medium and heavy overlap*, simulated: 5 cycles read 0-31 %, 13-51 % and 3-54 % low.
- *The sentence at 1.5.* It appears on 7 of 36 simulated fits with one occupancy 5, 15 or 30 % off,
  and goes from none. On the standards, the round-robin patterns, the simulated cells with an atom
  removed and 333 stage rungs it neither appears nor goes. No fit with its true structure crosses
  1.5; the largest settled ratio is 1.27.
- *The cap.* The dearest partition ran 362 cycles of 25 000, and none was cut.
- *The rest of the report costs more.* At 1 106 reflections it takes 43-63 s without the settled gap
  (WP-1335's ground). A low cap would fail there: 0.83 at 50 cycles, 0.93 at 100, 1.13 settled.
- *On main* the two new ratio tests fail.

**Settled by Claude 2026-12-23**, blind-checked by a fresh reviewer.
- *The stop is a Le Bail stage's own*, under DESIGN-RULES Rule 5 *Convention* and *Arithmetic
  accuracy*, and the Le Bail delegation of 2026-12-12. Alternatives: a looser 1e-3, 3-5× cheaper and
  39 % low on #740's pattern; a fixed 20 or 60 cycles, still 18 % and 7 % low on one overlapped
  pattern; a stop on the ratio's change, which reads a crawl as convergence. The reviewer agreed.
- *A cut partition shows in a field and prints nothing*, under Rule 5 *Direction* (nothing is built
  before a case needs it). The draft had a summary sentence and a printed note; the reviewer's
  pick replaced them.
- *The corrected number lands now*, with the 1.5 sentence and its threshold untouched. Whether that
  sentence stays is in the batch to the maintainer. He should know that it speaks on more fits.

**Review.** `/code-review high --fix` changed nothing and raised two points. *Cost:* the settled gap
can outlast a fit on thousands of reflections (it timed 80-131 s at 2 920). Declined as a change
here, since the rest of the report costs more at that size (166 s at about 2 500 reflections), and
the release note now gives the range. *Cancel:* a stop request waits for a stage report to end. That
was so before, and is filed in WP-1335 with a cheaper Newton step.

**Generality** (the judge's verdicts). `LEBAIL_GAP_CYCLES`, deleted: **holds**, the case for removal
is stronger; the release note understated the cost. `StageSpec:lebail_tol`, evidence extended:
**holds**; name the domain of "within 1e-4", and mention the gap in the cap's row. *Author:* all
three done. It also read that a state with no numbers returns `settled=True`; that state has no
ratio to trust, and `test_a_gap_at_a_state_with_no_numbers_ends` pins only that it ends.

**Also read: the nightly's "1 xpassed"** (run 51257676105). It is
`test_qarr_pure_phases_cannot_constrain_roughness[corundum]`, filed in WP-2017.

**Tests.** Whole fast suite before the last sync: 20 324 passed, 619 skipped, 31 xfailed (Windows,
`[dev]`, 23 min, no red). Three tests added, 14 s as run there (9.3 s, 4.6 s, 0.1 s); the time is a
294-reflection fit and its reports. After merging main at 9b436537f (#2464, so the new fixture names
its plan), the report, Le Bail, audit, skill, manual and docs files: 651 passed, 1 skipped. Slow
report and Le Bail rows before that sync: 25 passed. The reader's printout is unchanged.

Next: (1) the shift lead starts the slow suite on the branch after its sync; (2) the stated-bar tests
for `texture._EQUIV_REF_R` and `strain._GAUSS_NEWTON_ITERATIONS`; (3) the batch to the maintainer.

### 2026-12-23 — five constants settled, and what each other one waits for (ghostshift runner, PR #2555)

The report's summary no longer says that a combination of parameters is "unconstrained". The number
that switched the sentence on was set between two readings of one LaB₆ pattern. The three softest
combinations stay on the result, and the help says how to read them. No fit result moved.

**Done.** `UNAUDITED_BASELINE` goes from 435 to 430, and this WP's own part of it from 63 to 58
(magnetic rows apart).
- *Removed, no result depended on it:* `BACKGROUND_ABSORPTION_NOTABLE`, a second name for the stage
  guard's number, whose row is WP-2005's and still unaudited. `TEXTURE_IMPURITY_MARGIN`: a texture
  suggestion is now capped at the impurity suggestion's confidence, and the stable sort lists the
  impurity first.
- *Demoted to its field:* `SOFT_MODE_NOTABLE_EIGENVALUE`, with its sentence in `summary` and
  `identifiability_clause`.
- *Tier 1, with a test:* `_EQUIV_REF_R` (the same axis pairs merge at every r tried from 0.2 to 3, on
  every Laue class) and `SOFT_MODES_K` (a listing cap).

`THRESHOLDS_VERSION` is 1.18. Open PRs #2523, #2543, #2253 and #2312 plan the same number, so whoever
lands later takes the next one.

**Found: five Le Bail cycles are too few on an overlapped pattern.** `LeBailGap.ratio` compares the
Rietveld Rwp with a Le Bail partition's, and a large one says the intensities are at fault. On LaB₆
(23 reflections) five cycles are converged. On a simulated 447-reflection monoclinic cell with one atom
missing the ratio reads 10.8, 6.4 and 3.4 at 5 cycles, for Lorentzian size widths of 0, 0.1 and 0.5°,
and 15.9, 11.0 and 6.9 at 60. With no atom missing it reads 0.69, 0.58 and 0.47 against 1.03, 1.01 and
0.96. So it understates the gap. The value was left alone, because changing it moves a reported number.
It needs its own change: stop on convergence, or a count that meets a stated bar.

**Left, and what settles each** (per row in `rows.json`):
- `CONTENTS_*` (4) and `LEBAIL_GAP_NOTABLE`: demote after an agent round, since an episode's expected
  answer rests on their sentences. The exchange clause's three and `RESOLUTION_LIMITED_*` (3) with
  `COLLECT_DATA_CONFIDENCE` state a stopping rule, so they need the round too.
- `MISFIT_ALPHA`, `MISFIT_BIC`, `RIGID_BODY_MISFIT` and its suggestion: removed 2026-12-23 on the
  branch `wp2018-rigid-body-misfit-field` (WP-2018's log), which follows #2523.
- `SUGGEST_*` (3): tiered in open PR #2492. `STRAIN_*` (4), `_QUOTABLE_WEIGHT_FRAC` and
  `_GAUSS_NEWTON_ITERATIONS`: open PR #2123 rewrites that fit.
- `SOFT_MODE_MIN_LOADING`: `RefinementResult.for_pattern` keeps or drops a mode by its listed loadings,
  so the floor decides a joint fit's view. `EXCHANGE_MIN_LOADING` decides which partner an exchange
  names. `TOP_CORRELATIONS_K` decides which moment pairs fold, which is Mike's.
- The other 31: the Layer-1 gates, maturity, the wrong-cell counts, the detection floors, the
  confidences and the eight `background.diagnostics` cut-offs. Each is the maintainer's to keep or
  demote, or needs a known truth on three families.

**Settled by Claude, blind-checked** (`decision-check`, 2026-12-23, four calls; three picks agreed, and
the checker's was taken on the fourth):
the soft-mode sentence goes (alternative: keep it at tier 3 for approval); the texture cap ties
(alternatives: keep 0.05, or no cap); the contents and Le Bail sentences wait for the agent round
(alternative: remove them now); the rigid-body demotion waits for #2523 (alternative: now, which
this session had planned until the check; the checker calls its pick a lean). The checker
asked for the soft modes' meaning in `rietx.help`, which was added, and proposed one round shared with
the one owed for `HIGH_CORRELATION`.

**Generality.** The `generality-review` judge, 2026-12-23: `_EQUIV_REF_R` holds; the three removals
hold; `SOFT_MODES_K` and `SOFT_MODE_MIN_LOADING` weak. On its reasons the loading floor went back to
`unaudited`, `SOFT_MODES_K` gained a zero-column test and a limit to the whole fit, and `_EQUIV_REF_R`'s
row names the range tried and the pairs a short scan merges. It was not run again on the reworded rows.

**Measured** (`[dev]`, win32, worktree venv, Python 3.12): the fast suite gave 3 failed, 20332
passed, 619 skipped and 31 xfailed in 28 min, before the last three edits. Two failures were main's stale
GUI build, cleared by merging main's rebuild. The third was this WP's: a time-of-flight test
(`test_the_layer_clause_joins_a_summary_that_ends_a_sentence`) needed the removed sentence to end its
summary, and now supplies one itself. That is Mike's area, so he should see the edit. The files touched
since pass on a re-run, and the whole suite was not run again. The slow rows of the report loop, texture,
SRM 660c, NAC and FAP tests pass (22). `tests.reader_output` exits 0, because no sample printout held the
sentence. The branch nightly was not started: the shift lead starts it.

**Question for the maintainer:** approve the cost of one agent round (`tests/eval_report_agent`) for the
sentences above, shared with `HIGH_CORRELATION`'s. It unblocks 12 names here.

Next: (1) the Le Bail cycle count; (2) the rigid-body demotion after #2523; (3) the agent round; (4) the
batch to the maintainer for the gates.

### 2026-12-22 (later) — a batch names the word it refused

A script that sums diagnostics over many fits, and tries to quiet one that a fit raised as an
error, is now told that the word was refused. The printed header says "1 allow refused: an error
stays an error", as a single fit's summary does. Before, the header counted that code as one the
caller had set.

**Done.** `DiagnosticsSummary.refused` (`report/batch.py`), code to the refused word, filled from
`DiagnosticRow.refused`; `results._refused_text`, the one clause both headers print. Two tests
added and two extended; the manual's field table; a release note.

**Settled by Claude 2026-12-22**, under DESIGN-RULES Rule 5 *Convention* (the row's own meaning):
a code raised as an error in one fit and as a warning in another is counted as set and named as
refused, since the map did both. Alternative: count it as refused alone, which hides that some rows
moved. The header counts codes, as "N code(s) set by levels=" does; `summary()` counts rows.

### 2026-12-22 — a wrong cell's alternatives belong to the geometry measured (ghostshift runner, PR #2455)

When a fit looks like it has the wrong cell, the report also names the calibration errors that
would look the same. It named a flat-plate one, sample displacement, whatever the instrument,
and outside Bragg-Brentano that parameter is locked. The report now names the errors the
declared geometry has. A capillary fit with no goniometer radius could already be told to
refine an offset that was locked, with no reason given; the suggestion now says which number
opens it. No fit result and no threshold moved.

**Done.** `report/layer2.py`: `_shift_alternatives(geometry)` reads the non-cell rows of
`_POSITION_ACTIONS_BY_GEOMETRY`, and `reindex_action` and the capped branch of `layer0_actions`
use it. Both take `geometry=None` (the Bragg-Brentano map, as `suggest_actions` does), and
`build_report` passes the model's on the abstained and the mature branch. The lists after the
zero shift are now: `bragg_brentano`, displacement and transparency; `debye_scherrer`, the two
capillary offsets; `flat_plate_transmission` and `unstated`, nothing more.
`suggest_actions(capillary_offsets_held=)` adds the radius clause to a `refine_capillary_offset_*`
rationale. `THRESHOLDS_VERSION` is 1.17. Its note also records #2248's change to an
`alternatives` list, which no version carried. The bump this WP owes for its own demotions is
still owed. The manual's `report.md`, the skill's indexing reference and a release note follow.

**The sibling, measured.** On the displaced-capillary simulation after the scale and zero
stages, the report's two highest active suggestions are the along-beam (0.30) and across-beam
(0.14) offsets, the same with and without a radius. Without one, both are locked.

**Settled by Claude, blind-checked** (`decision-check`, 2026-12-21), under the 2026-11-22
delegation on what a reader receives. The picks agreed on three calls: a capillary with a
radius lists both offsets; the held offset keeps its action and gains a clause; the rationale's
"zero/displacement error" stays, since a displaced specimen is a physical cause on any geometry.
They differed on two, and the checker's were adopted on facts this session had missed:
- A capillary with no radius still lists the offsets. This session's pick was the zero shift
  alone. The manual defines `alternatives` as kinds the same evidence supports, not as what is
  free now, and `CAPILLARY_OFFSET_UNAVAILABLE` already names the radius on the result.
- Bragg-Brentano also lists transparency. This session's pick was to leave that list as it was.
  A light-element specimen can shift a line by about 0.13° (the checker's arithmetic, µ = 1 mm⁻¹,
  R = 217.5 mm), past the 0.4·FWHM radius of a 0.1° peak.

**Left alone.** `held_because` tells a capillary's locked offset it is "structurally fixed by
symmetry or by the model", which points at no fix; that wording is every held row's, so it is
not this task's. `indexing.workflow`'s validation fit already falls back to the zero shift
outside Bragg-Brentano, and `SHIFT_CAUSE`'s messages are indexing's, which is Mike's. The
exchangeability scan skips locked paths. Not edited, on the shift lead's instruction:
`predict_then_verify`, `_rival_trial` and `compare_rivals`, which the WP-2341 session (PR #2129)
owns. A read of them found no sibling.

**Measured.** Fast suite on this branch before the merge of main `d62432353` (`[dev]`, darwin
arm64, worktree venv, under ghostshift's serial lock): 19 240 passed, 590 skipped, 31 xfailed and
1 failed, in 27:54. The failure is
`test_gui_watching.py::test_the_window_follows_each_stage_of_another_process_and_adds_nothing`,
which polls another process and saw 3 history steps where it wants more than 3. Its file passed
alone three times afterwards (29 passed each), and this branch edits nothing under `gui/`, so it reads as a poll
that a loaded machine starved (inferred). Seven cases were added (5 and 2), 4 s in all; the base
was not run, so the +7 is off the diff. The slow selection was not run: no fit changes. `tests.reader_output` is unchanged, since its standard fit fires neither
action. `audit_delta` finds no row changed, and no unlisted heuristic was added, so no generality
judge was dispatched. CI's lint steps, Vale included, pass here.

**Review.** `/code-review high --fix` found one defect, a stale generated API index still at 1.16,
now regenerated. Of the three open PRs on `layer2.py`, #2267 and #2129 merge with this branch
cleanly. #1642 conflicts only in the generated `api.md` and its two copies: regenerate them.

Next, unchanged from the 2026-12-20 third session: (1) the stated-bar tests for the three
numerical settings; (2) the clash table; (3) the batch to the maintainer; (4) the eval round for
the contested demotions, after the spend is approved.

### 2026-12-20 (latest) — PR #2248 merged as `3da5828e3` (post-merge bookkeeping, close-only PR #2440)

Mike's PR #2248 merged on 2026-12-20 as `3da5828e3`, after this shift's review and one
full-suite gate on the five PRs merged together that day. It is the follow-up the review
of PR #1917 asked for in this WP's report-text pass. That review found the stiff-background
rationale named line tails as a cause but gave no way to tell tails from a hump, with only
`add_impurity_phase` among the alternatives. No task here is ticked by it, so the Status is
unchanged.

*Done.* Three files. (1) The `increase_background_flexibility` rationale (`report/layer2.py`,
`background_actions`) adds one clause: a misfit that decays away from each line on both sides
is line tails, and points at the Lorentzian width the sample size and strain terms carry. A
hump is broad and ignores where the lines are. (2) `alternatives` is now
`["add_impurity_phase", "refine_sample_size_broadening", "refine_sample_strain_broadening"]`.
The sample kinds are listed, not `refine_profile_widths`, because instrument and sample
Lorentzian widths add and `refine_profile_widths` frees the Gaussian U, V, W only. Both kinds
are listed because tails alone cannot say whether the excess goes as 1/cos θ or tan θ. The
action still picks none of them (Rule 1, kind 2), and its confidence and the 0.6 cap
(`BACKGROUND_INCREASE_CAP`) are unchanged. The comment above the cap names the two kinds.
(3) `test_stiff_background_reports_the_misfit_between_the_peaks` asserts the clause and the
exact list; it fails on the base. Release note `wp2004-tails.changed.md`. The skill sentence
an early round carried was dropped in round 2, so the skill is unchanged. No audit row moved,
and `tests.reader_output` is unchanged (its standard fit does not fire the action).

*Review.* Two rounds (pullrequestreview-6427741488 at `600791d00`; round 2 at `b87448ff4`, no
findings). *Gate*: the five PRs stacked as `225853c66` on main `e2dbf130e` (macOS arm64,
`[dev]` venv): lint clean; fast selection 19110 passed, 589 skipped, 31 xfailed; slow
selection 1036 passed, 34 skipped, 19 xfailed, 1 xpassed. This entry's PR ran only the docs
checks.

*Unblocked.* The displacement-alternative task waited on #2248 because both edit
`report/layer2.py`. That wait is over. Three open PRs still touch `layer2.py`
(PRs #1642, #2129 and #2267), so the task's PR reads them first.

*Gotcha.* PR #2436 also added an entry at the top of this log and rewrote the Status line. It
merged first, and its entry follows this one: this entry was written after #2248 merged,
and the entry of #2436 before.

*Next.* The 2026-12-20 entry's list, unchanged, with the displacement-alternative task now free
to start.

### 2026-12-20 (third session) — the report's 76 unaudited constants each have a proposed tier; three are in the table (ghostshift runner, PR #2436)

Each number the report decides on without a recorded source now has a proposed tier and the evidence behind it, in `2004-batch/rows.json`. Three are plain enough to enter the audit table now at tier 1: a unit conversion in the strain screen, the tolerance at which two reflections count as one position, and the five-suggestion cap on a stage report, which a new test shows keeps the top of the ranking and counts the rest. No value changed. Most of the others are rietx's own choices measured on one family, the LaB₆ fixtures, so they cannot be kept without the maintainer's approval or a demotion: that is the batch this WP still owes. Ten are magnetic and are Mike's to tier.

**Done.**
- Tier 1 in `_audit.py`: `report.strain._C` (the Stephens width's unit factor), `report.localisation.SPLIT_TOLERANCE_DEG` (a coincidence floor), `report.schemas.TRAJECTORY_MAX_ACTIONS` (a cap on a listing that counts what it drops; pinned by `tests/test_report_apply.py::test_a_trajectory_rung_keeps_the_ranked_head_and_counts_the_rest` at 0, 4, 5, 6 and 9 active suggestions). Their three names left `UNAUDITED_BASELINE`.
- `2004-batch/rows.json`, one entry per constant, with its class and where it goes. The counts by class:
  - 18 Layer-1 gates, maturity and abstention thresholds (G), 19 screens and summary-sentence thresholds (S), 5 suggestion confidences and caps (K), 5 thresholds of a warning or of the suggestion list (W), and 8 `background.diagnostics` field thresholds (B). All are tier 3 and go to the maintainer. G and S fall under his trigger of 2026-11-16 (thresholded verdicts over residuals). W sets a warning's threshold.
  - 5 numerical settings and listing caps (N): `LEBAIL_GAP_CYCLES`, `strain._GAUSS_NEWTON_ITERATIONS`, `texture._EQUIV_REF_R`, `identifiability.SOFT_MODES_K` and `TOP_CORRELATIONS_K`. Each goes to tier 1 once the test or omitted count the row names lands, and stays unaudited until then.
  - 2 display floors (D), tier 3. 1 inherited row (I): `BACKGROUND_ABSORPTION_NOTABLE` takes `BACKGROUND_ABSORPTION_GUARD`'s tier, and that row is WP-2005's (noted in its Inherited).
  - 10 magnetic rows (M), not tiered.
- Two quoted sources were read for this, with the paper-reader. Hill & Flack (1987, p. 1 of the PDF) test the Durbin-Watson d against Q, which depends on N and P. They set no fixed d, so `OFF_REGION_DW_LOW`'s 1.0 is rietx's own. Prince (2004, § Correlation) gives |ρ| > 0.95 as the point where reparameterising a correlated pair is worthwhile. `EXCHANGEABLE_MIN_R2` reads that as a projection R² of 0.90 onto a span, which is rietx's reading. Kass & Raftery (1995), Hamilton (1965) and Rao (1948) are not held on this machine. Their rows quote them as the code does and say so.

**Settled by Claude, blind-checked** (`decision-check`, 2026-12-20; the brief is the runner's scratch, not committed). The checker picked as this session did on 7 of 11 calls: the two tier-1 rows, the two rows with a quoted source kept at tier 3, `MISFIT_*` at tier 3 as a warning's threshold (not the caller class), the inherited row, and the magnetic rows left to Mike. On the inherited row it found a stale premise: `BACKGROUND_ABSORPTION_GUARD` is WP-2005's row, not WP-2002's (`2002-batch/batch.md:977`). The picks differed on four, and three of the checker's were adopted:
- `_EQUIV_REF_R`, `LEBAIL_GAP_CYCLES` and `_GAUSS_NEWTON_ITERATIONS` go to tier 1 through a stated-bar test, not to tier 3. B10 is their route, and a value that fails its bar goes to the maintainer.
- `SOFT_MODES_K` and `TOP_CORRELATIONS_K` go to tier 1 once an omitted count is on the record. That count is a new public field, whose name is the maintainer's.
- *2026-12-22, WP-2350: `SUGGEST_GROUP_R2` (tier 2), `SUGGEST_MIN_GAIN` and `SUGGEST_ABSORPTION_MAX`
  (tier 3, the judge's approval) are in the table and leave this batch.*
- `SUGGEST_MIN_GAIN` differs only in routing. The checker sent it to the generality judge, a close call, since it gates a ranked list and not a warning. A difference in judgement goes to the maintainer, so it stays in his batch beside its two siblings.

**Findings for Mike** (magnetic; not posted). The checker found that the top-five correlation list is the only covariance kept after the fit. So the moment-pair test (`MOMENT_PAIR_RHO_MIN`) misses a pair with |ρ| ≥ 0.95 that ranks sixth or lower (`report/magnetic.py:80-84`). The ten magnetic rows' tiers are his under the 2026-12-20 ruling. Mike's #2312 edits the same table.

**Measured.** Fast suite on the final tree (`[dev]`, darwin arm64, worktree venv, run under ghostshift's serial lock after a 1 106 s wait): 19 085 passed, 589 skipped, 31 xfailed in about 9.5 min, no failure. One test was added, parametrised to 5 cases, so passed+skipped should be 5 above the base; the base was not measured here, so that is read off the diff, not off two runs. `tests.added_test_times`: the 5 cases take under 0.01 s together, and `tests/test_report_apply.py` gains under 0.01 s. Main then moved by 27 files (to `071899ebd`) and was merged in; the counts are the branch's before that merge, and CI's matrix runs the merged tree. `test_docs_consistency` and `test_audit_table` pass on the merged tree.

**Generality.** The `generality-review` judge read the three rows and the three baseline removals on 2026-12-20: every one **holds**. `_C`: a unit conversion with nothing to decide; it notes the value is a second copy of `stephens._DEG_PER_RAD*1e-6`, a convention point, not a tier one. `SPLIT_TOLERANCE_DEG`: about six orders of magnitude above the rounding of a tick and three below any resolved width; a real distortion under 1e-6° reads unsplit, its `spread` still stated; it would change if a consumer turned `splits` into a warning or an action. `TRAJECTORY_MAX_ACTIONS`: both halves of the cap clause are now asserted; it would change if a consumer acted on a rung's actions without reading `n_actions_omitted`. On `rows.json` it found no proposal plainly mis-tiered, and asked that `_EQUIV_REF_R`, which decides a merge, be read against the search-heuristic clause's exclusion for merges when its row is written (now in its entry). Tier-1 rows carry no approval date.

**Review.** `/code-review high --fix` on the branch: it judged every finding a nit and fixed nothing. The judge's side note on `_C` (import the forward model's constant rather than copy it) is left: it is the same value, and the task changed no code. The CI lint steps passed locally against `origin/main`: ruff, `audit_delta` (three rows retiered, three baseline names removed), `skill_caps`, `code_references --delta`, `rulebook_limits`, `reader_output` (unchanged, exit 0) and its `--cap`, and Vale over the regenerated manual and tutorial prose (0 errors, 335 warnings, none new to this branch). `skill_surface` lists six `references/magnetic.md` rows to re-read; none names a value this branch changed.

**Fences.** No line of `report/layer2.py` was edited (Mike's #2248), and no magnetic row was touched (#2312). Task 225, the displacement alternative keyed by geometry, still waits on #2248.

Next: (1) the stated-bar tests for the three numerical settings, with a heavily overlapped pattern for the Le Bail gap, then their rows at tier 1; (2) the clash table (task 4); (3) the batch to the maintainer (task 5), built from `rows.json`'s classes G, S, K, W and B, each brief opening with its stakes line; the omitted-count field name and the batch summary's refused-word field name go with it; (4) the eval round for the contested demotions, after the spend is approved.

### 2026-12-20 (later) — the decision funnel (ghostshift runner, docs only, PR #2432)

The batch summary's field (task 8's second half) was re-checked: `DiagnosticsSummary` on main
(`report/batch.py:72`) still has no field for a refused word, and its header still counts one as
"set by levels=". It stays with Yue, as a new public name with no standard term (2026-12-02);
the brief is unchanged and held with the shift's batch. One call this WP's inventory marks was
settled: Mike's #2312 puts both magnetic-width rungs in `RefinementResult.magnetic_width_rungs`.
*Settled by Claude under the 2026-11-22 delegation* (result fields are settled in their PR with
a blind check), on Mike's ruling of 2026-11-25 on #1075 ("keep both rungs in a result field with
no verdict") and the convention that per-fit technique fields sit on `RefinementResult`
(`distortion_totals`, `cell_volumes`); a blind `decision-check` agent agreed, a clear call.
Alternatives: the magnetic report object; a method computing it on demand; no field. The PR's
deletion of two shipped codes goes to Yue as a deletion.

### 2026-12-20 — the inventory, a refused allow reported, four quoted thresholds read in their papers (ghostshift runner, PR #2406)

The report's decisions are now listed in one place. `2004-batch/` holds 205 items, each saying what the report states or holds back because of it and what a caller would see without it. A caller who passes `levels=` to `summary()` and tries to quiet an error is now told the word was refused, where before it was ignored in silence. Four numbers the report quotes from the literature were read in the papers and are tier 2: the observation-to-parameter band of 3 and 5, the shift/esd bar of 0.1, and the overlap interval of 2 FWHM behind the effective observation count. Nothing was demoted, so `THRESHOLDS_VERSION` stays 1.16. The background-absorption bar of R² 0.25 has no paper behind it: it is rietx's own, and goes to its tier-3 trial.

**Done.**
- Task 1, the inventory: `2004-batch/` (README, `collate_inventory.py`, `judgements.json`, `inventory.json`). 37 vocabulary items with no audit row, 126 audit rows (76 constants still `unaudited`), 36 numbers the table cannot see, 6 orderings. The README lists which thresholds the report already prints beside their verdict and which flip a verdict silently. The judgements were written by a lane. Ten were read here, and three checked against their code lines; all three held.
- Task 8: `DiagnosticRow.refused` carries an `allow` or `warn` the view refused on an error; the diagnostics header adds "1 allow refused: an error stays an error"; `usable_under`'s and the summaries' docstrings, the manual's `reference/result.md` and a release note say so. `warn` is reported too: settled by Claude under `docs/rulings.md` (a reported defect's siblings are fixed), blind-checked. `schemas/sequential.py`'s `SeriesResult.summary` docstring was left alone (WP-2003's file); it prints through the same header.
- Task 2, in part: `EFFECTIVE_OBS_ALPHA` (Altomare et al. 1995 § 2(b), pp. 4 and 6 of the PDF), `MAX_SHIFT_CONVERGED` (McCusker et al. 1999 § 7, p. 11), `OBS_PER_PARAMETER_MIN`/`_PREFERRED` (§ 9, p. 12) at tier 2; `STEPS_PER_FWHM_MIN`/`_MAX`'s evidence now quotes § 2, p. 2. Of the three screens the Context names, the paper sets two bands (the observation count's and the step size's); the background-absorption R² is rietx's own (LaB₆ fixtures, WP-1055).
- `MAX_SHIFT_CONVERGED` has no reader in `src/`: its comment said it set a report sentence's level, and now says the tests hold the last stage's stop equal to it.

**Measured** (`[dev]`, darwin arm64, worktree venv, other shifts' suites running beside it). Fast suite on the final tree: 18 924 passed, 583 skipped, 31 xfailed in 16 min, no failure (the base's count was not measured here, so the +1 is read off the diff, not off two runs); the added test takes under 0.01 s. One test added (`test_a_refused_allow_is_reported_never_dropped`). The lane's cost could not be measured: `session_usage.py` reads `~/.claude/projects`, and this runner's transcript is a subagent's under another config directory.

**Findings, not acted on** (detail in `2004-batch/README.md`): the displacement alternative on every geometry (now a task; waits on #2248); `report/satellites.py:102-105`'s comment misses `strategy/magnetic.py`'s read of `_FWHM_FALLBACK_DEG` (magnetic, Mike's); an unreachable branch at `report/layer1.py:551`; three unreached defaults; three values spelled twice; `build_report(top_n=15)` bounds every Layer-1 gate and fraction, not only the listing.

**Open PRs and fences.** Mike's #2248 edits `layer2.py`'s stiff-background alternatives and #2312 removes `MAGNETIC_WIDTH_MOVED_MOMENT` with its threshold; the inventory marks both items. Issue #1106 (the noise-only t on `BasisCoefficient`, under Inherited) stays this WP's; another shift's issue triage claimed it on 2026-12-20, so this branch does not touch it. Nothing of WP-2003's was edited.

**Generality.** The `generality-review` judge read the six rows and the four baseline removals on 2026-12-20: every one **holds**. `EFFECTIVE_OBS_ALPHA`: the paper chose 2 and tested 4 against it; the case against, that 2 counts a little high, is the paper's own and is in the manual. `MAX_SHIFT_CONVERGED`: McCusker § 7, checkCIF and RIETAN-FP's manual agree on 0.1; nothing in `src/` decides on it (the judge's finding that `docs/practice.md` still said otherwise is fixed on this branch). `OBS_PER_PARAMETER_MIN`/`_PREFERRED` and `STEPS_PER_FWHM_MIN`: the values hold, and the judge flags that each sets where a warning or info fires (`DATA_SUPPORT_LOW`, `PATTERN_UNDERSAMPLED`), the maintainer's trigger area, whose code rows are WP-2005's. It also notes a case against the warning, not the number: a heavily restrained molecular fit can be well determined below 3 reflections per parameter, since the count has no restraint rows (for WP-2005). `STEPS_PER_FWHM_MAX` is read by nothing. Tier-2 constants carry no approval date, so nothing here is approved by the judge; the maintainer reads the rows.

**Question for the maintainer: the name of the batch summary's refused-word field.**
1. *Source.* This session's `/code-review` of the branch, on task 8 (your ruling of 2026-10-24).
2. *The decision.* What to call a new public field on `DiagnosticsSummary`, the batch tally of diagnostics; new public names are yours.
3. *Why it matters.* `diagnostics_summary(results, levels=…)` counts diagnostics over many fits. Its header says "N code(s) set by levels=" and counts a code whose `allow` was refused as one the map set, and nothing says it was refused: the silence your ruling removes from `summary()`. A batch pipeline that quiets an error sees it still counted as an error with no reason. Minor.
4. *Aim.* An honest report to a pipeline caller, the one most likely to pass a `levels=` map.
5. *Options.* (a) `DiagnosticsSummary.refused: dict[str, str]`, code to the refused word, the same name as the row's field; the header prints "1 allow refused: an error stays an error" as `summary()` does. (b) `n_refused: int`, a count only. (c) Do nothing: the batch header keeps miscounting. Each is a small reversible change.
6. *Practice.* Compilers that take allow/warn/deny levels diagnose a level they cannot apply (recall, not checked). No Rietveld program has the feature.
7. *Recommendation.* (a), a lean: the crux is whether a pipeline needs to know which code was refused, and a count cannot say. (b) would flip it only if you want the batch view to stay counts-only.

Next: (1) the maintainer names the field, then the batch half lands with a test; (2) task 2's tiers for the 76 unaudited constants, starting with the thresholds the README lists as withheld silently; (3) the clash table; (4) the batch, then the eval round after its spend is approved.

- **2026-12-12** — Mike's PR #1917 merged on 2026-12-12 as `89fbf7437`, and issue #1849 closed with it. It is the text half of the #1849 entry under Inherited, landed ahead of the WP. A flank shoulder now has a fifth listed cause: a class of lines drawn narrower than it is, with Rodríguez-Carvajal (1993) as the published case. That cause is in the help entry, the manual's report page and the skill's `abstention.md` row, tagged there as a hypothesis. The stiff-background action now names line tails broader than the drawn profile as a third thing a bent background hides. That text is in the `increase_background_flexibility` rationale, the comment above `BACKGROUND_INCREASE_CAP` and the skill's `diagnostics.md`. No code path, field, default or diagnostic changed. The PR wrote no handover entry, so this is the record. The Inherited line dated the landing 2026-11-30; it now carries the merge date and sha. No task is ticked and the Status stays ⬜, because the inventory has not started. Post-merge bookkeeping by a ghostshift runner, PR #2193. Next: task 1, the inventory, once WP-2003's demotions land (the Priority line's condition).

- **2026-10-18** — created, from the milestone's opening session. 1341, 1339, 1335 and
  1133 are open under the report; none tiers a gate, and the fences above say what each
  owns.
