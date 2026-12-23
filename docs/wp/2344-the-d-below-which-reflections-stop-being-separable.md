# WP-2344 — the d below which reflections stop being separable, reported beside an extraction

Milestone: unscheduled · Status: ✅ 2026-12-23 — a fit's observation count is split by d into ten shells (PR #2116)
Track: Render what the fit already knows
Depends on: — (1997 soft: the `SolveCost` it would also report on)

## Goal

A Pawley or Le Bail result and a `SolveCost` carry, per pattern, a table of
how separable the reflections are in bins of d. It never cuts data, and no
fitted number changes.

## Context

From issue #2078 (mustachefeeling, 2026-12-07), a proposal with no code.

**Checked against the tree at `be05e4760`.** Nothing reports where overlap
sets in. `SolveCost.from_pawley` (`solve/cost.py`) and the cost's `records`
exist where the issue names them.

**The package already computes the literature's statistic.**
`optimize.statistics.effective_observations` is Altomare et al. (1995),
*J. Appl. Cryst.* 28, 738-744: per reflection, the fraction of its area on
which it is the strongest of the reflections overlapping it (1 alone, 0 for
the weaker of an exactly coincident pair), summed to `M_ind` and reported as
`RefinementResult`'s `n_effective_observations`. The issue proposes a new
statistic instead: per reflection, the count of distinct neighbours within
half the local FWHM, binned by d, with coincidences counted apart. Rule 5's
*Conflicts* clause says a number follows the literature's term, so the first
choice is the Altomare per-reflection fraction binned by d, the issue's count
a departure that must name what the fraction gets wrong. Exact coincidences
are where the two differ: Altomare counts the weaker of a coincident pair as
0, and the issue excludes them, since no resolution separates them.

**A thresholded summary is a trigger.** The issue's single "separable d" is
the largest d at which a bin's mean crosses a threshold (a mean neighbour
count of one). A verdict on a tuned threshold over a fit quantity goes to Yue
(`docs/rulings.md` § Triggers, 2026-11-16), and his expectation is a field the
caller reads. So the per-bin table is the output, and any single d comes to
him with the threshold's source.

**Not a cutoff.** A default d_min for the solve comes only if a measurement
shows the solve degrades when low-d data are kept (the issue's own fence).

## Non-goals

- A d_min default or any data cut.
- The indexing path's own separability codes (`PEAK_NOT_SEPARABLE` and kin).

## Tasks

- [x] The per-reflection Altomare fraction exposed beside `M_ind`, and binned
      by d; or, if it fails the issue's acceptance, the measured reason to depart
- [x] The table on a Pawley and a Le Bail result and on a `SolveCost`
- [x] Tests: the table equals a brute-force computation over the reflection
      list on a public pattern; a simulated small cell with narrow peaks shows
      no overlap in any bin; every fitted number is identical with and without
      the report
- [x] Skill: a reference row naming the field, for judging a solve or an
      extraction. *Replaced 2026-12-22* by the help entry `RefinementResult.data_support`

## Acceptance

The issue's three acceptance arms pass as tests.

```sh
.venv/bin/python -m pytest tests/test_data_support.py -q
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #2078. Altomare, A., Cascarano, G., Giacovazzo, C., Guagliardi, A.,
  Moliterni, A. G. G., Burla, M. C. & Polidori, G. (1995), *J. Appl. Cryst.*
  28, 738-744.
- WP-1071 (the observation count), WP-1997 (the solve cost).

## Handover log

- **2026-12-23** — Closed. PR #2116 merged as `b8232a77a`. PR #2123's branch carries this
  entry, since that PR was the next of ours to land. Nothing is open. A per-phase table and a
  column from the geometric overlap groups wait for a case that needs them.

- **2026-12-22 (2nd session)** — The overlap-corrected count of a Le Bail or Pawley fit was
  decided by rounding wherever two reflections share one position with equal intensity. Such a
  pair now counts once. The table's numbers no longer change from one machine to another.

  *Cause of the changed NAC numbers* (the entry below left it unknown). NAC is Laue class m-3,
  where (hkl) and (khl) coincide. 35 such groups hold 106 of its 121 reflections in 2-24°. An
  extraction starts them equal and the data cannot separate them, so the strict comparison
  called either both of them highest (27 groups, equal to the last bit) or one of them. Moving
  the start cell by 1e-9 took Le Bail's total from 102.5 to 96.6 and single shells by up to 0.3,
  at the same Rwp. A Rietveld fit has no such tie there and read 50.0.

  *Done*: `_TIE_RTOL` (1e-6, tier 1). A channel belongs to the first reflection within it of the
  highest profile. Le Bail, Pawley and Rietveld now all read 50.00 on NAC, the number of
  distinct lines, from every start tried. The Le Bail shells' mean fractions are 0.77, 0.50,
  0.50, 0.33, 0.42, 0.33, 0.42, 0.25, 0.33, 0.25; the two older rows of numbers are void. One
  reflection of twelve can still change shell, where a coincident pair straddles a boundary.

  *Settled by Claude* under the field's own description ("an exactly coincident pair counts 1
  between them") and Altomare et al. (1995), Fig. 1: the pair is one observation. WP-1071's
  docstring named the exact tie as an exception that no real cubic cell meets; extractions do.
  The alternative was to keep the strict comparison and document the noise.

- **2026-12-22** — Nothing is open on this work any more. The table that splits a fit's
  observation count by d keeps its row type's name, `DataSupportShell`, and the branch is
  merged with main.

  **Ruled by Yue 2026-12-22 ("go on all")**: the class name `DataSupportShell` stays.

  *Done.* The merge. Its conflicts were two additions side by side in all but one place. Main's
  audit row for the Altomare interval (tier 2, WP-2004) replaces the unaudited one this
  branch carried. The schema note moves from 0.63 to 0.64, and the call of 2026-12-20 is
  carried out: `_effective_fractions`, `_effective_shells` and `_DATA_SUPPORT_SHELLS` are
  private.

  Two consequences of the merge needed a choice. Main's monochromator box and exponential
  tail (WP-2324, WP-2351) give each line of a census entry a fourth element, and this branch
  gives the entry its d. Git joined the two without a conflict, and the brute-force test and
  main's tail test then unpacked the wrong count. Both read the joined shape now, so the
  shells carry a box or a tail as the total does. The paragraph in the skill's
  `judging.md` is out: the file had 44 bytes left under its budget and the paragraph took
  569. *Settled by Claude* under WP-1338's placement rule, that guidance goes in the
  package's own output where that holds it: the help entry `RefinementResult.data_support`
  says how to read the shells. The alternative was to cut 525 bytes of other sessions' rows.

  *Measured* on the merged tree (`[dev]` venv, Windows 11, Python 3.12.16). On NAC (2-24°,
  121 reflections) the Le Bail shells' mean fractions run 1.00, 1.00, 1.00, 0.58, 0.79, 0.80,
  0.79, 0.67, 0.83, 1.00, and the Pawley ones 0.92, 0.67, 0.92, 0.75, 0.91, 0.55, 0.62, 0.83,
  0.67, 0.67. These differ from the entry of 2026-12-09. The merge did not move them: the
  branch before it gives the same values here, to every digit printed. The older values came
  from a Mac, by a run whose script was not kept, so the cause is not known.

  *Gates* (`[dev]` venv, Windows 11, Python 3.12.16). Fast suite: 19 477 passed, 618 skipped,
  31 xfailed, 2 failed. Both failures were one page: main and this branch together took
  `reference/result.md` 379 characters over its 50 000 cap. The section on the shells is
  rewritten in 724 characters, and the manual, reference-page and data-support tests then
  gave 186 passed.

  *Next*: close this file once PR #2116 merges.

- **2026-12-20** — the decision funnel on PR #2116 (a ghostshift runner, docs only, PR #2432).
  The three helpers behind `DataSupport.shells` become private:
  `optimize.statistics.effective_fractions`, `effective_shells` and the constant
  `DATA_SUPPORT_SHELLS` (which keeps its audit row, as private constants do). *Settled by
  Claude under DESIGN-RULES Rule 5, Direction* ("nothing is built before a case needs it"): no
  caller outside the package uses them, and private helpers are the module's shape (for
  example `_effective_from_census`). A blind `decision-check` agent picked the same, a clear
  call. Alternatives: keep all three public (each name then needs Yue's ruling, 2026-12-02);
  keep only the constant public. *Still with Yue:* the class name `DataSupportShell`. On the
  rebase the schema note moves from 0.63 to 0.64, since 1.14.0 shipped 0.63.

- **2026-12-10** — the decision funnel's pass over the six names (a ghostshift runner, no code).
  Settled by Claude under Rule 5 *Conflicts*: `DataSupport.shells`, `d_res_low`,
  `d_res_high` and `SolveCost.shells` keep their names. "Shell" is the IUCr core
  dictionary's term (`REFLNS_SHELL`), so the trigger for a name with no standard term fails
  there, and `SolveCost` sits in an unexported module as a copy of the field. A blind
  `decision-check` agreed (clear call).

  **Still Yue's**, by the checker's routing, adopted because `docs/rulings.md` § Delegations
  sends "any other public API name with no standard term" to him: the class
  `DataSupportShell`, and the public helpers `effective_fractions`, `effective_shells` and
  `DATA_SUPPORT_SHELLS`. Options: keep them public under these names, or make the three
  helpers private, which removes their names from the question. The checker leans to
  private under Rule 5 *Direction*, since no caller needs them yet. The judge's skill-row
  wording finding is already fixed on this branch.

- **2026-12-09** — every task landed; PR #2116. Each fit's observation count
  now comes split by d. The reflections are cut into ten shells of equal
  count, largest d first, and each shell carries its reflection count and its
  share of the overlap-corrected count (Altomare 1995). Where the second falls
  behind the first, the shell's reflections share their intensity with
  stronger neighbours. A Pawley or Le Bail result carries the table, and so
  does a `SolveCost` built from one. Nothing is cut and no fitted number
  moves. The table is not a clean "separable d": on NAC its shells go up and
  down, because the fraction compares intensities as well as positions.

  *Done.* `optimize.statistics.effective_fractions` (each measured
  reflection's term of M_ind, with its d) and `effective_shells` (the
  binning); `DataSupport.shells`, a list of `DataSupportShell` (`d_res_low`,
  `d_res_high`, `n_unique_reflections`, `n_effective_observations`), built by
  `data_support` for every compiled fit; `SolveCost.shells`, a copy of the
  extraction's table. M_ind is summed in the order it always was, so it is the
  same float. `DATA_SUPPORT_SHELLS` = 10 has an audit row at tier 1 (the cap
  clause). Schema note "Also in 0.63 (WP-2344)". Manual: `reference/result.md`
  § Where in d the overlap sets in. Skill: a paragraph in `judging.md` § "§2
  rule 4 — Pawley". Practice: `docs/practice.md` § Where overlap sets in, by d
  (GSAS-II source, the IUCr core dictionary, recall for the rest).

  *The first task's question, measured.* The WP asked for the Altomare
  fraction unless it failed the issue's acceptance. It passes all three arms
  as tests, with one narrowing: the "no overlap" arm holds on a cell with no
  exact coincidence. On LaB6 with sharp peaks, a shell holding (300)/(221)
  reads 1 of 2 at any resolution, because Altomare counts the weaker of a
  coincident pair as 0. The test uses an orthorhombic cell (P mmm, 3.1, 4.3,
  5.7 Å, w 1e-5, λ 0.4 Å, 2-15°), where all ten shells read exactly 1. The
  issue's own statistic counts coincidences apart. That is the one place the
  two differ in kind. The second is intensity: on 11-BM NAC (2-24°, 121
  reflections) the Le Bail shells' mean fractions run 0.92, 1.00, 0.83, 0.58,
  0.67, 0.63, 0.62, 0.75, 0.46, 0.92, and the Pawley ones 0.92, 0.67, 0.79,
  0.75, 0.91, 0.59, 0.75, 0.63, 0.75, 0.50. The issue's count is
  geometric and would not move between the two. The package's own geometric
  rule, `PAWLEY_OVERLAP_FWHM_FRAC` (0.5 FWHM, tier 3), is the issue's
  criterion, and a column built from `_overlap_groups` would carry it without
  a new threshold. Not built: no case needs it yet. Cost of the shells: 1-3 ms
  on these patterns.

  *Settled by Claude, checked blind* (decision-check agent, given the evidence
  without the picks; it agreed on all five, noting it could read the picks in
  the tree). A: the Altomare fraction over the issue's neighbour count, under
  Rule 5 *Practice* and *Conflicts* (McCusker §9 names it). B: ten
  equal-count shells, over equal width in d or 1/d³, so every shell's mean
  rests on one count and the fine shells fall where overlap starts. C: the
  solve carries the extraction's table, every phase pooled, over a per-phase
  recompute (a close call; flips if a multi-phase extraction feeds a solve). D:
  every mode's `DataSupport` carries it, since every mode already carries
  M_ind. E: no single "separable d", under the 2026-11-16 trigger (a
  thresholded summary is a field the caller reads).

  *Names for Yue* (working names; an invented public name outside the
  series and joint calls is his, `docs/rulings.md` § Delegations). The shell
  limits follow the IUCr core dictionary (`_reflns_shell.d_res_low`,
  `d_res_high`), and the two counts follow `DataSupport`'s own fields, so those
  four are settled on Rule 5 and convention. Undecided: the field
  `DataSupport.shells`, the class `DataSupportShell`, the functions
  `effective_fractions` and `effective_shells`, the constant
  `DATA_SUPPORT_SHELLS`, and `SolveCost.shells`.

  The brief. *The decision:* whether these six names stand. They are
  public names with no standard term, the trigger for names on the user
  surface. *Why it matters:* a user reads the table as
  `result.data_support.shells[k]`, and a rename after a release is a break
  ("Rename, with refusal", 2026-11-23). Minor. *Aim:* a name that a
  crystallographer reads correctly at first sight. *Options:* (a) keep them.
  "Shell" is the IUCr core dictionary's word for the category ("reflections
  divided into shells bounded by d resolution limits"), and the functions
  extend `effective_observations`, whose terms and binning they are. (b)
  `ReflectionShell` for the class, after the dictionary's `REFLNS_SHELL`
  category. That name hides that it holds counts rather than reflections.
  (c) `overlap_shells` or `overlap_by_d` for the field, which says what is
  read and drops the dictionary's word. Every option is a rename before any
  release, so each can be undone at no cost. *Practice:* no powder program
  checked reports such a table (`docs/practice.md` § Where overlap sets in,
  by d); single-crystal merging tables say "resolution shell" (recall).
  *Recommendation:* (a), a lean. The crux is the dictionary's word against a
  self-describing one. The dictionary wins under Rule 5 *Conflicts*, and
  (c)'s gain is small beside a field already inside `data_support`. A
  reader who took a shell for a solid-angle or coordination shell would flip
  it.

  *Review.* `/code-review high --fix` made three fixes (a refusal for a shell
  count under 1 or mismatched arrays; a copy of the shells on the cost; one
  xdist group for the NAC-extraction tests) and flagged two it left: the
  per-phase shells (call C above), and a pre-existing `None` format in
  `refine.py`'s summary line (`n_effective_observations:.0f` when no
  reflection was measured), outside this diff and not fixed here.

  *Generality.*

  Condensed from the `generality-review` judge's report, its verdicts and reasons kept.

  **`rietx.optimize.statistics.DATA_SUPPORT_SHELLS` (constant, value 10, tier 1): holds.** The case that the number decides nothing has the stronger evidence. It cuts no data, nothing in `src` reads a shell to decide anything, and a test shows that every reflection lands in a shell.

  | Question | Author's answer, with where it is | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | Row evidence: "the number sets how finely d is read and gates nothing". Docstring: "A report's resolution, never a threshold: nothing reads a shell to decide anything." | It sets how many rows the new `DataSupport.shells` table has, and how finely a reader can place the d at which overlap sets in. Outside the magnetic module's unrelated `refl.shells`, the only readers are the schema, `SolveCost.shells` (a copy) and the manual's substitution. No code, warning or action reads it. | agrees |
  | 2. Ambiguity kind | No `ambiguity` field; constant rows do not require one. | A report setting. If one had to be named, kind 3: `effective_shells`' docstring says "the d at which the mean fraction falls is the reader's to read". | consistent |
  | 3. Case against | none given | (a) Equal-count bins move with every pattern; a series comparison might want fixed edges. (b) Ten may be coarse. (c) No override reaches a fit's result; rebinning needs a compiled model and two functions the manual does not document. None loses information the stated shell limits hide. | minor; no dissent on an action |
  | 4. Case for | "partition every measured reflection at any count, their counts adding to DataSupport's two counts (NAC and LaB6)"; practice.md: "a reading resolution, not a threshold". | Confirmed. One overstatement: the LaB6 test never checks that the shells add up to DataSupport's totals; only the NAC tests do. | strong |
  | 5. Tier and source | Tier 1 under the cap clause (generality.md § The rule, 2026-10-21). | The clause's conditions are met: the report is complete, nothing lies outside it, and each shell states its d limits. If read narrowly, the fallback is tier 3 with this `holds` as the approval (`approved_by="checked"`). Not a warning or action threshold. | holds |
  | 6. Families / benchmark | Not a search heuristic; a completeness test, not three families. | NAC (development data), synthetic LaB6 and orthorhombic cells. None needed for a tier-1 report setting. | n/a |
  | 7. Record that it fired | none given | `len(DataSupport.shells)` is its value; each shell reports its limits; the manual prints it. | adequate |

  What would change the verdict: a reader that branches on a shell's value (a warning, a cut, or a summary d against a threshold).

  **Shell ordering and boundaries (stable sort by descending d, `np.array_split`): holds.** An arithmetic convention for splitting a sorted list. One case matters: a coincident pair straddling a boundary puts the weaker reflection's 0 in whichever shell the order gives it. The docstring states the straddle; no test builds one (the LaB6 test passes only because none occurs on its data). What would change the verdict: a consumer that reads one shell alone, such as a "first shell below 1" summary.

  **Skill row "Where an extraction's reflections overlap" (`judging.md` § "§2 rule 4 — Pawley"): weak.** The row names real fields and a trap from outside rietx's runs (Altomare 1995). One sentence, "the extraction could not split those intensities", states a verdict the statistic does not support and the manual avoids: the fraction counts area under a stronger neighbour's profile, and is exact as "could not split" only for a perfect coincidence. `help.py`'s "is where reflections stop being separable" makes the same claim. What would change the verdict: reword to what the count says, for example "its reflections share their intensity with stronger neighbours, and fewer of them are independent observations", with the same change in `help.py`.

  *Author's answer to the weak row:* reworded in the skill row and in `help.py` as the judge proposed (commit `31ac013a5`).

  *Measured.* Fast selection on the tree with `origin/main` merged in (`f20f1aade`)
  plus the TOF fix: 17 343 passed, 497 skipped, 31 xfailed, `[dev]` venv,
  darwin arm64, about 10 min, alone under ghostshift's suite lock. The
  added tests cost 3.67 s over 7 cases (`tests.added_test_times`, local),
  the NAC extraction pair 1.76 s of it. The full selection did not run:
  M_ind is the same float and the shells feed nothing, so no measured
  number can move. `tests.reader_output`: exit 0, unchanged.

  *Gotcha, found by the fast suite.* The census first read the cell
  through `CompiledModel._phase_cell`, which a time-of-flight model does
  not have, so every bank fit raised in `data_support` (30 TOF tests
  failed or errored). It now reads `values` by name, as `phase_peaks`
  does (`4c2a9c651`).

  Next: Yue rules on the names. Then, only if a case appears, a per-phase
  table for a multi-phase solve, or a geometric column from `_overlap_groups`.

- **2026-12-08** — created, from the 2026-12-08 issue triage (issue #2078).
  Checked against the tree at `be05e4760`: no surface reports where overlap
  sets in, and `effective_observations` already holds the Altomare (1995)
  per-reflection fraction this would bin. No open WP owns it: WP-1071, which
  built the count, is closed, and WP-1997's tasks are the solver's machinery.
  Next: the first task, measured against the issue's brute-force count.
