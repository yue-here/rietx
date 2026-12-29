# WP-2007 — Indexing: its codes, constants and gates

Milestone: generality · Status: 🔄 2026-12-28 — Mike's rulings 3, 6, 7 and 10 of 27 December built; ruling 5 is his session's; 65 audit rows stay open, most his to answer (reply drafted, not posted); the benchmark is owed; #2465 and #2525 are open
Track: The audits
Depends on: 2001
Priority: P3 2026-10-19 — 2001 closed, so nothing blocks it; provisional by declaration, so a verdict here already carries a caveat; several sessions

## Goal

Indexing's 48 diagnostic codes and 76 module-level constants are in the audit table with
a tier, its grading and gating rules sorted by the same rule, and the graded benchmark
run once on the final tree with its ranking unchanged or improved.

## Context

The rule is `../milestones/generality.md` § The rule. `src/rietx/indexing/CLAUDE.md`
(340 lines) auto-loads with the subtree and is the dossier; this file does not restate it.

**Why its own WP.** 16 000 lines, 48 codes, 76 constants the open's count had not
included, an hour-long benchmark (`python -m tests.bethanechol_benchmark`, run alone) and
a rule in root CLAUDE.md: run `tests/test_acceptance_indexing.py` before closing anything
that touches an engine, because a ranking regression once sat under 115 green fast tests
(WP-1030).

**What the ethos already says here.** "Never a confident singleton": `IndexingResult` has
no `.cell`, only a gated `best_or_none()`; the extinction symbol is what a powder
measures, and `determine_extinction_symbol` returns ranked classes each carrying a list.
Memory `agent-first-design-thesis`: gates report evidence, never refuse (fluorite indexed
at −5 ppm after a refusal). DESIGN.md § Rules, 1 names indexing and extinction symbols as
its examples of the second kind: the package enumerates the hypotheses, scores each with
its evidence and presents the ranking. So the questions this WP asks are narrower than
the others': which of the grading thresholds (the figure of merit bands, the `quick` preset's budgets,
the shortlist's cut) are de Wolff's and Smith–Snyder's, which are the engines' own
published defaults, and which are rietx's; and whether any gate still *refuses* rather
than reports.

**Families.** The acceptance suite's datasets and `tests/indexing_gallery.py`'s `DATASETS`
/ `TRUTHS` are the families; count by lab, instrument and material. The benchmark is a
ranking over one population and is the regression gate, not a family.

### Inherited

- **2026-12-28, from WP-2025: `index_pattern`'s `two_theta_limits` does not reach the peak picking.** With
  `peaks=None` the call picks from `data` and `instrument` over the whole pattern, and the range bounds only the
  Pawley fits that check the candidates. A limit set to leave out bad data therefore still indexes the peaks
  inside it, and nothing says so. The docstring now says it and gives the way round
  (`peaks=pick_peaks(data, instrument, two_theta_limits=...)`). Passing the range on would make the two agree.
  Read in the code at 27c321a3, no run made.
- **2026-12-27, from the issue triage (#2650, a bug in two parts): one search does return both C lattices, and a centred
  prior cell is listed as P.** Mike has a fix with tests on his fork (`fix/index-cc-merge-prior`) and asks that nobody
  start on it. Both parts reproduce at `c00d000f8d` (Windows, `[dev]`).
  1. *Two C lattices in one row.* This is the 2026-12-25 entry below, whose open question it answers. On 30 exact
     lines of an F cell, 5.5 × 7.2 × 9.1 Å, `dichotomy` holds C 5.5, 7.2, 9.1 Å, and `svd` and `trial_error` hold
     C 9.1, 7.2, 5.5 Å. The first row names all three engines, so its `found_by` counts an agreement that is not there.
     The reporter finds such a row in 12 of 20 default searches on F and I lattices. The true lattice
     was first in each (not re-run).
  2. *A prior without its letter.* `prior_cells` takes no centring. The check keeps the first letter that indexes
     the most lines, and P is tried first. So the C cell 5.1, 7.9, 11.3 Å given as a prior comes back as P, at twice the
     volume per lattice point, with `prior` among its finders. Mike's branch lists every letter that indexes the
     lines and picks none.
- **2026-12-27, from the issue triage (#1468, items 2 and 3; item 1 landed in PR #1612): two readings WP-1956 left when it closed.** *Both
  are Mike's.*
  1. A pair with few extra lines is refuted on about half the draws. `SupercellEvidence.verdict` says
     "refuted" where `n_seen <= n_extra * p0`. With `n_extra * p0` under 1, one chance hit blocks it. On the
     tetragonal fixture of `tests/test_indexing_screen.py` the split read `refuted` on 4 of 8 seeds (the reporter's
     count on PR #941). No wrong cell is promoted. The inequality is unchanged at `c00d000f8d`.
  2. `fom_panel_disagrees` could compare lattices instead of cells. It was ruled to stay on 2026-11-07 (#916),
     because the tolerance was safe only between 7e-4 and 2e-3. The revisit is due when a comparison has a margin of 10×.
- **2026-12-25, from PR #2645 (listed there under "Not changed"): two C lattices on the same axes
  merge into one row.** Duplicate removal compares the metrics of two candidates with one letter,
  and a metric does not show which face is centred. So C 5.1, 7.9, 11.3 Å and C 7.9, 11.3, 5.1 Å
  count as one lattice. The row keeps one of the two cells, and an engine that found the other
  is counted as agreeing with it.
  *Reproduced on this tree* (`engines.dedup_groups`, exact simulated lines): that pair,
  C 5.1, 7.9, 11.3 with C 5.1, 11.3, 7.9 Å, and monoclinic C 9.0, 5.7, 10.4 with C 10.4, 5.7, 9.0 Å at
  β = 95° each come back as one group. Their lines are up to 0.008 to 0.016 Å⁻² apart in 1/d².
  Whether one search ever returns both was not measured.
  *A likely fix.* `reduce.same_face_centred_lattice`, which PR #2645 added, tells such a pair apart.
  `engines._dedup_admits` asks it only where the two letters differ. Asking it for C with C costs a
  test per pair, in the pass whose cost [2415](2415-duplicate-removal-costs-more-than-the-search.md)
  is about, and it can move a unit's digest. No issue is open for it.

- **2026-12-17, from [1924](1924-a-monoclinic-search-inside-its-ceiling.md) (closed): two
  dichotomy caps with no benchmark row, and an acceptance nobody has judged.**
  (1) `dichotomy.MAX_HARVEST` (20 000 accepted leaves a unit) and `dichotomy.MAX_GRID_BYTES`
  (1 GiB of survivor lists a grid stage) carry tier 3 and `approved="2026-10-31"`. That date has
  only WP-1924's handover lines behind it. WP-2238 (2026-11-29) placed both under
  `generality.md` § The rule's "A search heuristic closes on a benchmark", so the generality
  judge's `holds` can approve them in place of the maintainer once each has a benchmark row.
  Neither has one yet. Each needs: how often the cap fires on cases with known cells, what it
  saves, a synthetic case that reaches it, and held-out cases if the benchmark chose the
  value. The evidence so far: `MAX_HARVEST` is about three times the largest finished harvest
  measured (a bethanechol unit's 7 000 leaves), and `MAX_GRID_BYTES` holds #780's monoclinic
  grid at about a third of the cap. WP-2066 (closed) found `MAX_GRID_BYTES` stopping 5 of 11
  monoclinic #780 grids before they reached a truth leaf: a firing on a known cell that the
  row must count. *2026-12-19:* `trial_error.MAX_SEEN` (tier 3, approved 2026-11-17) is a third
  cap of this shape and owes the same row (`2007-batch/README.md`, after the counts).
  (2) Issue #780's orthorhombic acceptance. On the reporter's private 276-line pattern (a
  triclinic truth), dichotomy's orthorhombic unit accepted 6 402 distinct lattices in 300 s.
  Their best M₂₀ was 6.18, against 2243 for the truth. Whether that acceptance is too loose was
  left as the maintainer's judgement (WP-1924 § Unbounded routes, 2026-10-31), and it is what
  keeps #780 open. The acceptance rests on `SearchSpec.miss_budget` and
  `dichotomy.ACCEPT_SPACING_FRAC`. The pattern is private and was not re-run.

- **2026-12-03, from WP-2249 task 4: the two volume refutations and the 15 Å³ floor.** WP-2249
  split `volume_unphysical` into `volume_too_small` and `volume_too_large`, keeping both
  refuting. CI's audit check made the two new codes enter tiered, and the generality judge
  (WP-2249's handover, *Generality*) found `INDEX_VOLUME_TOO_SMALL` fails and
  `INDEX_VOLUME_TOO_LARGE` weak. Small side: `engines.DEFAULT_MIN_VOLUME`'s docstring calls a
  cell under 15 Å³ smaller than one atom, but primitive cells of fcc and bcc metals hold one
  atom in about 11-12 Å³ (Cu 3.615³/4, Fe 2.866³/2, arithmetic), and a simple-hexagonal Si
  phase near 16 GPa holds one in about 13 Å³ (recall, unchecked). The caveat tests the fixed
  15 Å³, never the caller's lowered `min_volume`, so it refutes every cell the caller lowered
  the floor to find. Unmeasured: whether a default search finds an fcc metal at all, since
  each engine floors its own fit volume. Large side: by `quality.volume_envelope`'s own
  reading, Smith's estimate is 1.40·p times the true volume, so 1.5 times it refutes a true
  cell whenever fewer than about half the possible lines were picked. Both rows need this
  WP's tier pass, and the floor's row its grounds. Yue's call on whether each side refutes or
  caps is asked in WP-2249's handover.
  **Ruled by Yue, 2026-12-03 (on #1999): B, both cap.** A volume caveat lowers the candidate's
  grade and no longer refutes it, so both leave `INDEX_REFUTING_CAVEATS`. The small side's label
  "cell too small for one atom" is wrong for real one-atom cells under 15 Å³ (bcc Fe, fcc Cu),
  so the follow-up brings Yue a corrected label with the change.
  *Built 2026-12-05 by WP-2249 task 5 (PR #2038):* both rows now cap and carry this ruling as
  `grounds` at tier 3, approved 2026-12-03. Still this WP's: the 15 Å³ floor's own row
  (`DEFAULT_MIN_VOLUME`, unaudited) and the 1.5 slack's (`VOLUME_ENVELOPE_SLACK`, unaudited),
  and whether the small side should test the caller's `min_volume` rather than the fixed 15 Å³.
  *2026-12-19:* `DEFAULT_MIN_VOLUME`'s comment (`indexing/engines.py`) now says the floor is not
  physical, as the ruling's grounds do; the caller's-`min_volume` question rides on
  `INDEX_VOLUME_TOO_SMALL`'s judgement. WP-2249's generality judge also named a refuter that would be tier 1: the declared formula
  not fitting (`formula_units` under 1), which catches the wrong 8.33 Å³ cell WP-2249 measured
  on a synthetic iron list. Whether to build it waits on Yue's answer in WP-2249's handover.

- **2026-12-01, from the issue triage (#1496, WP-2113's follow-up): four unmeasured cases
  behind `LeBailValidation.background_terms`.** WP-2113 (PR #1472, mustachefeeling, open)
  sizes the indexing validation fit's Chebyshev background from the data
  (`select_chebyshev_order`, never fewer terms than declared), and records the order on
  `LeBailValidation.background_terms`, a tier-3 action row. Its evidence is one synthetic
  family: forward-modelled silicon under a steep background, `unmatched_observed` 72 → 0,
  six planted narrow impurity lines kept. The scan returns its cap of 16 on most of the
  known-cell corpus. The generality review named four cases where 16 terms beside free
  Pawley intensities could hide what the count exists to report, none measured: a broad
  impurity line (FWHM ≥ 1°) on steep and flat silicon; an amorphous hump 5-10° wide; a
  narrow 5-10° window under 16 terms; and a cell 1 % off (synthetic LaB6) on a steep
  background. Each is `validate_by_lebail(..., size_background=True)` against `False` on
  synthetic data with a known answer, recording the order, `unmatched_observed`, the
  planted lines kept and `status`. They are the evidence this WP's tier pass needs for that
  row beyond one family. Checked against the tree at `adc4fcd79`: `background_terms` and
  `size_background` are not on main yet; they arrive with #1472. The row's dated approval,
  which #1472's CI waits on, is that PR's review call.

- **2026-11-08, from the issue triage (#1374; in PR #1373, WP-1924's close): the share rule under a declared ceiling, decided 2026-11-17.** Under `total_budget_seconds`, each (engine × system) unit runs until its own `budget_seconds` or the deadline. A caller who raises `budget_seconds` to the ceiling lets the first unfinished unit hold the whole run: on #780's list over all seven systems, svd's orthorhombic unit does, and the run never reaches the monoclinic truth. The 30 s default (`indexing/engines.py:296`) under `quick`'s 120 s (`:2345`) is not affected. The issue's table (15 synthetic rows, `4099cbd07`) finds a third of the ceiling per engine, or the 30 s slice, never worse than a unit budget at the ceiling. It ranks three options: (1) `min(budget_seconds, T_search / n_engines)`, (2) `min(budget_seconds, DEFAULT_BUDGET_SECONDS)` under a ceiling, (3) no change, plus a sentence in `INDEX_BUDGET_EXHAUSTED` saying one unit held the ceiling. It recommends 1 with 3's sentence, and leaves per engine against a share of the remaining time open. **Decided 2026-11-17:** the maintainer accepted option 1 with option 3's sentence (the decisions-walk note on #1373). Each (engine × system) unit is capped at `min(budget_seconds, T / n_engines)`, and `INDEX_BUDGET_EXHAUSTED` gains one sentence; the bethanechol benchmark runs alone before that change merges. That settles the "per engine against a share of the remaining time" question too. PR #1373 closes WP-1924 and names #1374 as the maintainer's, with no WP owning it; its claim agrees with the issue. Option 1 is a tier-3 scheduling rule, so it gets its row here beside `DEFAULT_BUDGET_SECONDS` and `QUICK_TOTAL_BUDGET_SECONDS`, and this WP's alone-run of the benchmark covers the check #1374 says WP-1924 still owes: a default-mode `tests.bethanechol_benchmark` against the 2026-10-13 score of −6, since trial_error now honours its budget between the solutions of one base. Checked against the tree at `63d7c120a`: `workflow.run_units` (`indexing/workflow.py:995`) and both constants are where the issue says; the timing table was not re-run (CPU-hours, and the benchmark must run alone). *2026-12-19:* option 1 is built (`indexing/workflow.py:977`, `unit_share`) and #1374 is closed; the alone-run of the benchmark stays with task 7.

- **2026-11-02, from [2013](2013-stale-text-in-the-code-the-manual-move-found.md) (closed).**
  Two follow-ups to the WP-1986 entry below. (1) WP-2013 rewrote the *capping* comments in
  `indexing/consensus.py`, `indexing/workflow.py` and `src/rietx/indexing/CLAUDE.md` to say what
  the code does: an unenumerated ambiguity writes `geometric_ambiguity`, which refutes, so every
  streamed `consensus:<system>` grade is `low`. If the ruling here is to cap instead, those words
  change back with the code. (2) `index_pattern` emits no `PEAK_SIGMA_ASSUMED` for a
  `PeakList.from_positions` list. Only `indexing.diagnostics.peak_diagnostics` emits it, and only
  the GUI's peak editor and `pick_peaks` call that, on lists that are not positions. Whether
  `index_pattern` should name the assumed σ is a code question for this WP.

- **2026-10-27, from WP-2011: the indexer's validation fit is Pawley, and no row
  records its mode.** `rietx.indexing.workflow.VALIDATION_MODE` (`"pawley"`) is a
  module string, so the walk cannot see it; `LeBailValidation.mode` records it per
  candidate. The generality review of that branch rated the switch *holds* (tier 2 on
  `docs/practice.md`'s survey: TOPAS defaults to Pawley) and put its seat here: record
  it in the evidence of `rietx.indexing.workflow.index_pattern:validate` when this WP
  audits that row, unless the maintainer brings the indexing schemas into
  `RECORD_SCHEMAS`. The three tier-3 Pawley constants' ground ("opt-in Pawley mode")
  no longer holds on `index_pattern`'s path, and `PAWLEY_OVERLAP_FWHM_FRAC` was already
  read by the peak picker (WP-2011 § Tasks holds the ruling owed). *2026-12-27:* the row names the mode.

- **From WP-2002 (2026-10-21, 4th session): tier 2 names seven programs.** `docs/milestones/generality.md` § The rule's tier 2 now reads "by default in an established Rietveld program": GSAS-II, FullProf, TOPAS, RIETAN-FP, BGMN, MAUD and EasyDiffraction, the list rietx-bench runs (the maintainer's instruction). A row resting on a program default names the programs it checked and what each does; a program doing otherwise by default is a dissenter, one without the feature is neither. *2026-12-22:* for indexing the list also holds DICVOL, ITO, TREOR and McMaille (§ Rulings, 2). What each does on peak windows, staging, roughness starts, width limits, dispersion, solver, mode and background seed is in `docs/wp/2002-batch/practice.md`; where each program's manual or source sits is in the maintainer's memory (`foreign-code-sources-on-disk`), and rietx-bench's `tools/` holds BGMN, MAUD, RIETAN-FP and EasyDiffraction's environment beside GSAS-II and FullProf.
- **From WP-2001 (2026-10-19, PR #1047).** The table is `src/rietx/_audit.py`; this WP's rows are the ones `_audit.WALKED` and `_audit.DEFAULT_SEATS` map to 2007, plus the codes and suggestion rows of its subsystem. Auditing a row means giving it a tier and evidence in place and deleting its line from `UNAUDITED_BASELINE`; `tests/test_audit_table.py` fails until both are done. The walk sees module-level numbers and tuples of numbers only, so a number held in a dict, list or array is audited here by hand: `indexing.engines.SEARCH_PRESETS` holds the `quick` 120 s budget that way.
- **From WP-2001's generality judge (2026-10-19).** `index_pattern`'s `preset=None` resolves to `DEFAULT_SEARCH_PRESET = "quick"`, a string the walk drops (numbers only), so WP-1042's default has a row only as the `None` it starts from. `SearchSpec` is now a seat, since `spec=None` resolves to it.
- **From [2014](2014-a-heuristic-meets-the-judge-on-every-path.md) (2026-10-20, PR #1070): this WP owns `src/rietx/solve/`** (direct-space structure solution), the maintainer's ruling, and `"solve": 2007` is in `WALKED`. Outside PRs add rows here already tiered, since CI's `tests/audit_delta.py` fails a new name entered at `unaudited`. *2026-12-19:* PR #1016 merged with other constants than the six it first named; every solve number and default the walk sees is in the inventory.

- **From WP-1986 (2026-10-22, PR #1099), writing the indexing reference.** Two gate behaviours to rule on while tiering. (1) A candidate the ambiguity search never reached gets `geometric_ambiguity` (`indexing/consensus.py:627-632`), a refuting caveat, so under a binding whole-run ceiling every unreached candidate grades `low`; seven comments in `consensus.py`/`workflow.py` call that case *capping*, and `src/rietx/indexing/CLAUDE.md` § The scheduler says the streamed lists treat it as capping. Which is meant decides the wording WP-2013 fixes. (2) `VALIDATION_RESERVE_FRACTION` (`indexing/engines.py:2293-2309`) is there so the first click's shortlist arrives validated, and a default `index_pattern` on the bundled fluorapatite (2026-10-22, Linux `[dev]`, 130.7 s) validated none of its 12 candidates; the default qarr corundum run (121.3 s) entered four systems and ranked the certified R cell first.

- 2026-10-26 issue triage: #1059 is the outside contributor's (mustachefeeling) claim on this WP. It starts after the gate ruling and after their open indexing PRs land, and runs `tests.bethanechol_benchmark` alone before and after. Checked against the tree at c0e32ab29: status ⬜, nothing started.
- **2026-11-28, from the issue triage (issue #1629, WP-1448's follow-ups).** `indexing.fom`'s ⟨ΔQ⟩
  floor (the median σ(Q), `fom.py` ~352-380) is "this package's own" and has no row and no record
  of what was rejected. Settled by Claude 2026-11-28 under WP-1448's rule ("inventing a record for
  them would be the failure this WP describes"): a record and a tag are written when the value is
  next chosen, never reconstructed after the fact.

## Rulings

**2026-12-22, Yue, in chat**, on questions (2), (9) and (10) of the 2026-11-16 entry: "1. remove it.
the value judgment is clearly weighted to No, imo. 2. A 3. A but make sure agentic callers can
use/unuse it correctly."

1. *The single-cell verdict goes.* The ranked list, grades and reasons stay. `rietx index` exits 0
   when it lists any candidate and 1 when it lists none. `best_or_none()` stays for a caller who asks.
   The GUI's space-group screen is treated the same way.
2. *Indexing programs count as established practice (tier 2), for indexing only:* DICVOL, ITO, TREOR
   and McMaille, where the program makes the same choice and its manual or source has been read.
   McMaille's impurity allowance is not covered: it is part of a score there and a pass mark here.
3. *The ghost-line exclusion stays*, with the condition quoted above. Domain: tested only on copper
   lab data; detection proven only on simulated leaks.

**2026-12-23, Mike, on [#1059](https://github.com/yue-here/rietx/issues/1059#issuecomment-7981787511)**,
on the nine questions of the 2026-12-22 entry. The code changes are his to build, in the order he
gives: 1, 2, 3 and 6 together; then #2525 and the time-limit message, after #2465; then the texts of 7
and 9; then 8; then 4.

1. An ambiguity question nobody asked caps under its own caveat. It does not refute.
2. A validation fit that raises caps under its own name. When every fit raised, the result does not
   read as validated.
3. `fom_panel_disagrees` caps.
4. Coarse lines are searched and capped. Four lines are searched in cubic only, and fewer are refused.
   *Built 2026-12-24. The bar's value, 1e-3, stays, and its row stays open (2026-12-25, below).*
5. The `quick` budgets hold at tier 3 once #2525 is fixed. The ranking order stays, and each cell records
   which engines never finished its system. *The record is built 2026-12-24.*
6. `MIN_AGREEMENT` stays 2, at tier 3, provisional until #2476. *Entered 2026-12-23.*
7. `index_pattern` says once, under one code, that σ was assumed. The sentence "All σ values were
   assumed" then leaves `PEAK_POSITION_PRECISION`, which has no other reason to fire since 2026-12-23.
   *Built 2026-12-24; that code is now answer 4's coarse-line warning.*
8. The weak-line retry is approved at tier 3, not 2, and keeps the list it replaced.
   `INDEX_WEAK_LINE_RETRY`'s row still says 2, and moves with that change.
9. A lowered `min_volume` does not silence `INDEX_VOLUME_TOO_SMALL`. *Built 2026-12-24.*

Open: whether a confirmed Kβ or tungsten leak also removes the copies of weaker reflections (#2522).

**2026-12-25, Mike, on #1059**, on three later questions.

1. *The coarse-line bar stays at a median σ(Q)/Q of 1e-3, and its audit row stays open.* The cap changed none
   of 232 grades in Mike's runs. It is taken up again when a real list holds a correct cell at `medium` by
   `position_precision_low` alone. The five readings of answer 4 and 7 in the 2026-12-24 entry are what Mike
   meant, and both names stay.
2. *`PawleyValidation.unmatched_observed` counts by height alone.* The fit report's second condition, that a
   peak stands clear on both its sides, does not reach it.
3. *Its 0.08° scales with wavelength, never above 0.08°*, inside `_unmatched_observed` and not in
   `LAYER0_MATCH_TOL_DEG`. It stays a printed number that no gate, caveat or rank reads. Mike asked for a
   count on broad peaks at Mo or Ag Kα as well. *Counted 2026-12-25: it misleads there on one kind of pattern
   (the entry of that date).* **Settled 2026-12-25, 21:59Z, by Claude on Mike's behalf:** scale it, and never
   under half the line's predicted width. *Built 2026-12-26.*

**2026-12-26, Mike, on [#1059](https://github.com/yue-here/rietx/issues/1059)**, on the 155 open rows and
two questions about σ. The answer is yes to every proposal but eight, and it dates no row: Mike does that row by row.
What follows is what binds. The evidence is in each row.

1. *Kept against the proposal:* `VOLUME_ENVELOPE_SLACK` 1.5, `PEAK_ALIAS_RATIO_RANGE`, `TRIM_RETRY` 1,
   `PAIR_NULL_REPLICATES` 200, `shift_template=None`, and `PAIR_REFUTE_K_FRACTION` 0.6 with its use in adopting
   a shift law. The word "refuted" goes and each law's count is reported.
2. *`INDEX_BRAVAIS_AMBIGUOUS` stays and prints the obliquity.* It also caps the grade, so dropping it is a
   second decision. spglib is asked at one esd.
3. *`_OCCUPANCY_RTOL` takes the nuclear occupancy check's rule*: warn past the printed digits, refuse from 0.5 %.
4. *Gone:* the picker's separation and width-scale numbers, `PAIR_MAX_P`, the width quartile (now the median),
   and both ends of the validation slack. Its 6° without an upper angle has its own name.
5. *Waiting on something named:* `MOMENT_PAIR_DEGENERATE` reads the whole matrix after PR #1475, and checks its
   sum first. The asymmetry and axial-tail messages go once the number on each line has its field.
6. *0.95 (`MOMENT_PAIR_RHO_MIN`) and 0.01 (`PEAK_FDR_Q`) are not literature numbers* until someone has read the source.
7. *A time budget of 0 is refused*, and the message names `preset="full"`.
8. *σ on a picked position stays the counting error*, and the manual says what it leaves out. A term for the
   line shape reopens on a second public laboratory list that gains a rank from it.
9. *A lattice near a higher symmetry keeps today's width* (`UNCANCELLABLE_METRIC_RTOL`).

*Built 2026-12-26 on `mike-answers-1059`, all but 5.*

**2026-12-27, Mike, on [#1059](https://github.com/yue-here/rietx/issues/1059#issuecomment-8122799902)**, on the eight
groups of the 2026-12-26 list, the choices made while building, and the questions beside them.

1. *Yes to all eight groups except the rows he names, and "the numbers all stay".* He asked for the `grounds` before the
   date, and for any row back whose grounds would claim more than its evidence. *Entered 2026-12-27.*
2. *Left open by name:* `MAX_RELATIVE_SIGMA_Q`, `ABSENT_SIGMA`, `MAGNETIC_TICK_PURITY`, `SOLVE_D_MIN`, `_FWHM_FALLBACK_DEG`,
   `SHIFT_ALLOWANCE_K_ESD`, `MAX_GRID_CELLS`, `MAX_ASSIGN_PER_BASE`, `CLASSIFY_RTOL`, `CLASSIFY_ATOL_DEG`,
   `MAX_PRIOR_INDEX`, `PRIOR_DRIFT_MAX`. A made-up case that reaches each of the middle five would close it.
3. *All seven building choices stay.* `preset="full"` keeps its 30 s a unit. `budget_seconds=float("inf")` is the way to ask
   for no limit, so the refusal of a budget of 0 names the wrong call (it quotes ruling 7 of 2026-12-26). *Built 2026-12-27:*
   it names `preset="full"` beside it, since the default preset still stops the run at 120 s.
4. *The three changes on `hunt11-1226`: yes.* The reduced triclinic cell's docstring names the edition of *International
   Tables* A it quotes (2016, § 3.1.1.4). *Not on main 2026-12-27:* that docstring is on `hunt11-1226`, which has no PR.
5. *The extinction screen refutes at a one-sided level of 0.00135/n* for n positions tested, 3.9 σ for 30. The test for an
   empty window stays at 3 σ. *Mike's to build* ("We will build it as a follow-up", PR #2649, 2026-12-26).
6. *Lines only the larger cell indexes* are counted on the result, and no verdict reads the count. *Built 2026-12-27:*
   `SupercellCheck.n_indexed_beyond_parent`.
7. *Observed lines the extinction screen's cell leaves out* are a count and not a warning, under the name and tolerance of
   `unmatched_observed`. *Built 2026-12-27:* `ExtinctionScreen.unmatched_observed`.
8. *The 120 s and the order of systems stay.* Glycine's behaviour at `z=(1, 8)` is expected.
9. *Option B on the position error needs two more public lists*, since the X'Pert list's rank 5 came from the clock.
10. *#2526:* hand the ambiguity sweep `absence_window`, as the ranking is, and nothing else. *Built 2026-12-27.*
    It also gives 5 of 68 true cells a false partner at 0.4139 Å. That question is back with Mike (§ Tasks).

## Non-goals

- Engine changes, a new engine, the narrowing and prior-counting items parked in ROADMAP
  (1046 § 4).
- `IndexingEvidence` and the two unreached companions: 2006's table rules on them.
- The extinction screen's use of `_run_stage`: 2002.

## Tasks

- [x] Inventory: 48 codes and 76 constants with raise site, condition, what it grades or
      gates, and the dataset it was measured on (the dossier names most). *2026-11-16:* 50 codes
      and 188 module-level numbers (163 the walk sees), plus the 32 defaults, in
      [`2007-batch/inventory.json`](2007-batch/README.md), generated by its `collate_inventory.py`.
      *Refreshed 2026-12-19 at `4d5bea8b5`:* 53 codes, 195 numbers (169 the walk sees) and 53
      defaults at eight seats; 32 new items judged, `INDEX_VOLUME_UNPHYSICAL` dropped.
- [ ] Tier each per part; de Wolff (1968) M₂₀, Smith & Snyder (1979) F_N and each engine's
      published defaults are tier 2; the rest on evidence. The `quick` preset is a
      default, and its budgets (`QUICK_TOTAL_BUDGET_SECONDS`, `DEFAULT_BUDGET_SECONDS`)
      decide what the shortlist can contain, so they are not answer-invariant: state the
      preset's kind under DESIGN.md § Rules, 1 and tier the budgets like any constant.
      Rule 1's token clause is the case for a bounded first search; the case against is a
      cell the bound leaves off the list. *2026-11-16:* proposed for every code (per part),
      constant and default in `2007-batch/judgements.json`; entered in `_audit.py` with the
      rulings (task 5), since no tier moves before the batch. *2026-12-22:* 41 rows entered
      whose tier follows from ruling 2, a paper, arithmetic or the caller; 119 constants, 19
      defaults and 43 codes stay `unaudited`. *2026-12-23:* 104 more names cleared; 85 constants,
      21 codes, 12 defaults and 3 suggestions stay, each with a `settles` line in `judgements.json`.
- [x] `best_or_none()`: a first-kind pick on a second-kind ranking (the record § A pick
      on top of a ranking). Confirm no default path calls it, and tier its gate as the
      margin that makes the top candidate unanimous. *2026-11-16:* not confirmed: five
      default paths call the cell gate and one user-requested GUI route the extinction
      gate, all presenting or reporting, none applying (`2007-batch/README.md` § Task 3); the gate's rule proposed tier 1 over the grade.
      *2026-12-22:* confirmed by removal (ruling 1): nothing under `src/` calls either gate.
- [x] The clash table: grading × gating × the `best_or_none` gate. *2026-11-16:* eleven
      clashes, K1-K11, in [`2007-batch/clashes.md`](2007-batch/clashes.md), each with its question.
- [ ] The batch to the maintainer; rulings dated into the table. *2026-12-22:* Yue's three are
      in; Mike's nine are open on #1059. *2026-12-23:* Mike's nine are ruled (§ Rulings).
- [ ] Approved demotions; a gate that refused now reports. *2026-12-23:*
      `INDEX_IMPURITY_LINES` and `INDEX_CELL_SYSTEMATIC_UNQUANTIFIED` withdrawn to fields,
      `PEAK_POSITION_PRECISION` narrowed. *2026-12-24:* answer 4 is built, so only a list under four lines is refused.
      Answers 1 to 3 are on Mike's branch.
- [ ] The validation count's tolerance at short wavelength (ruling 3 of 2026-12-25). It waits for Mike's
      choice between three forms, which the 2026-12-25 entry gives.
- [ ] Two C lattices on the same axes stay two rows (§ Inherited, 2026-12-25). The call is Mike's.
- [x] Mike's yes of 2026-12-27 in the audit table, with grounds. *2026-12-27:* 83 rows dated, 65 still open; `DEDUP_VOLUME_RTOL` and `BASE_POOL_MIN` went back to him.
- [x] Mike's rulings 3, 6, 7 and 10 of 2026-12-27. *2026-12-27:* built, #2526 with a test that failed before.
- [ ] Ruling 5 of 2026-12-27, the refutation level that counts the positions tested. Mike's session builds it (PR #2649).
- [ ] The wider window's false partners at short wavelength (ruling 10, found by `/code-review` on 2026-12-28). Mike's call:
      leave it, or judge the partner's extra lines at one peak width and keep the wide window for the cell's own lines.
- [ ] Ruling 4's edition goes into the docstring when `hunt11-1226` lands: "*ITA* A (2016) § 3.1.1.4", where it says § 9.3.
- [ ] A search whose *retry* the clock cut still reads as complete (`search_svd`'s trimmed second pass). Whether it should
      is Mike's, with #2465 and #2525.
- [ ] `tests/test_acceptance_indexing.py` green and the benchmark run once alone on the
      final tree, its ranking recorded against the last nightly's.
- [ ] Tests; the fast count moved by exactly the tests added.
- [ ] Skill: `references/diagnostics-indexing.md` (4 277 words) rows re-tagged per the
      table.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_audit_table.py -q          # no indexing/ row at unaudited
.venv/bin/python -m pytest tests/test_acceptance_indexing.py -q
.venv/bin/python -m tests.bethanechol_benchmark                  # alone; ranking vs the nightly
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
```

## References

- `docs/milestones/generality.md`; `src/rietx/indexing/CLAUDE.md`; WP-1030, 1037–1042,
  1046.
- de Wolff, P. M. (1968). J. Appl. Cryst. 1, 108–113; Smith, G. S. & Snyder, R. L. (1979).
  J. Appl. Cryst. 12, 60–65.

## Handover log

### 2026-12-28 — four of Mike's rulings of 27 December built (ghostshift runner, PR #2667, branch `wp2007-rulings-of-27-december`)

A cell can have a rival with exactly the same lines, and no powder pattern can choose between the two. The package looks
for such rivals and was missing real ones, because it compared a fitted cell with the lines more strictly than the ranking
does. LaB6's cubic cell and a tetragonal cell of half its volume are the case: the smaller cell now says it has a rival.
A reader also gets two new counts of lines a cell leaves out. A run can now be asked for with no time limit in every place
that takes a time.

*Done.*
- Ruling 10 (#2526): the sweep for lattices with the same lines matches in `absence_window`. The test failed before.
- Rulings 6 and 7: `SupercellCheck.n_indexed_beyond_parent` and `ExtinctionScreen.unmatched_observed`. Nothing reads either.
- Ruling 3: the refusal of a budget of 0 names `budget_seconds=float("inf")` and `preset="full"`. Its sibling:
  `total_budget_seconds=inf` raised on `nan` when a pattern was there to validate on, and now runs.
- Ruling 4: the monoclinic sentence of `conventional_setting` names its edition (2002, § 9.3). The sentence he meant is on
  `hunt11-1226`.

*Not built.* Ruling 5. Mike's session wrote on PR #2649 that it builds it, and WP-1910 says the same. No branch shows on his fork yet.

*What #2526 moves* in `tests/test_acceptance_indexing.py`, over 25 searches and 80 candidate cells: only LaB6 changes. Its two
tetragonal rivals gain a cubic partner, so `geometric_ambiguity`, and both were `low` already. No other candidate had a
partner before or has one now. The order cannot move, since this search runs after the ranking.
One pin moved: `test_the_isospectral_rival_is_ranked_beside_the_truth` asserted that the rival lacks the caveat and said
it ought to have it. It now asserts the caveat.
On synthetic lists the window finds the cubic partner of a half-volume cell 4.6e-4 off on 37 of 42, where σ alone found none.
Its cost is new to the ruling. Of 68 true cells of all seven systems it gives none a false partner with Cu Kα, and five at
0.4139 Å. σ alone gave none (`2007-batch/README.md` § The ambiguity window). A true cell with a false partner grades `low`.

*Measured* (Windows desktop, `[dev]`).
- `tests/test_acceptance_indexing.py`: 44 passed, 2 skipped (corundum, where the per-unit time limit stopped one engine, so the order is not read). Run with main at `fab5fd156a`; the later merge of main touches no indexing file.
- Fast suite on the same tree: 28 226 passed, 653 skipped, 30 xfailed, 2 failed. Both failures are fixed since: a manual page over its size limit, and a missing row for the new acceptance test in `tests/validation_matrix.py`.
- After merging main at `3750989564`: the manual, docs, audit, help, skill, extinction and indexing files without slow rows: 3 107 passed, 3 skipped, 1 failed (that page, 10 characters over). It passes after a second trim.
- Three tests are new, 4.5 s together. `python -m tests.reader_output`: unchanged. Ruff clean. Vale: 0 errors.

*Calls settled by Claude,* checked by a fresh subagent that had seen the picks in the tree, so not fully blind. It agreed with both.
1. The refusal names `preset="full"` beside Mike's `inf`. With `inf` alone the default preset still stops the run at 120 s.
2. The name `n_indexed_beyond_parent`, a lean. He gave none, so the PR asks him.

*Review.* `/code-review high` found one fault, the false partners above, on a tetragonal cell 0.5 % from cubic at 0.4139 Å.
It reproduces. It is not fixed, since the ruling says "nothing else": it is an open task and a question in the PR.

*Generality.* No row is new and no tier moved. The judge: `MATCH_SIGMA` and the two counts hold. The slack row was weak,
since the new measurement cannot test the slack, and the row now says so. The wider window was weak on evidence: it asked for false partners
on low-symmetry cells, and the 68 cells give the counts, on simulated lists. Three more rows name the window or the new count as it asked.

*Next.* Mike's answer on the false partners comes before the merge. Then the two open tasks above that wait on Mike: ruling 5 and `hunt11-1226`. Then the benchmark, run alone on the
final tree. The slow suite was not started on this branch; the shift lead starts it after a sync.

### 2026-12-27 — Mike's yes dated into the audit table; svd stops claiming a search its clock cut (ghostshift runner, PR #2660, branch `wp2007-mikes-indexing-answers`)

83 of indexing's and the picker's numbers and messages now say why they are what they are, with Mike's approval and what
would go wrong if they moved. 65 rows stay open. One bug goes: a search that ran out of time on its last volume step told the
reader it had looked everywhere. No number moved, so a search that finishes returns what it returned before.

*Done.*
- `search_svd` returns `False` for a system when the clock stops its last volume step, with a test that failed before. PR #2465
  carries the same change and a test of the same name, so whichever lands second drops its copy.
- The other engines return "not finished" wherever they read the clock. One path is left: see the second open task.
- 83 rows dated, each with `grounds`. 13 open rows say what was tried and why they wait.
- The explanations of `MAGNETIC_WIDTH_UNMEASURED` and `MAGNETIC_WIDTH_UNMODELLED` name what they were tried on, as the rule
  for a rare feature asks (`../milestones/generality.md` § The rule).

*Sent back to Mike.* `DEDUP_VOLUME_RTOL`: nothing has ever moved with it. `BASE_POOL_MIN`: the pool is
`max(n_dof + 4, BASE_POOL_MIN)`, so it does nothing on a monoclinic list. The four monoclinic lists and the test of its size
never tested it, no orthorhombic list was tried, and the comment above it still gives that reason.

*Open, and named by neither list:* `INDEX_INLIER_RETRY`, `HUMP_TOO_NARROW` with its suggestion, `SearchSpec:max_volume` and
`SearchSpec:shift_allowance_deg`. Each repeats a number Mike has dated. The draft asks him.

*Measured* (Windows desktop, `[dev]`).
- `tests/test_acceptance_indexing.py`: 45 passed, run on the svd fix and the first draft of the rows.
- Fast suite, before the last merge of main: 28 260 passed, 655 skipped, 30 xfailed. One test is new and nothing is newly skipped by it.
- `tests/test_indexing_engines.py` with its slow rows: 118 passed.
- The new test takes about 20 s here, two whole hexagonal searches. A cubic list takes 3 s and passes without the fix, so it was not used.
- On main at `0828dc9949` merged in: the audit, docs, help, portability and indexing files without slow rows, 1 133 passed, 1 skipped.
- `python -m tests.reader_output`: unchanged. The slow suite was not started on the branch, by the shift's rule.

*Calls settled by Claude,* checked by a fresh subagent that found the picks already in the tree, so not fully blind. It agreed with all four.
1. The six rows of "the rest of that list" are dated under his yes. For three of them that is a lean.
2. The five rows above stay open, since his yes names neither them nor their group (`docs/rulings.md`).
3. A row he said yes to goes back where nothing has moved with it. He asked for that.
4. The cut *retry* in `search_svd` is left alone. A budget that stopped it after 1 or 36 of its 37 trials still read as complete,
   and `svd.py` also skips the retry without a word when the clock is spent. Both turn on what `search_complete` means.

*Review.* `/code-review high` found one fault, the `BASE_POOL_MIN` row, which is the row sent back.

*Generality* (the judge read the first draft of 84 rows: 6 fail, 23 weak, 55 hold). Every row it named was reworded from the code.
It then read the six again and four of the weak ones: all ten hold. It has not reread the other 19.

- `fails`, all on the text of the grounds and none on the number: `WIDTH_MISMATCH_RATIO` (it also sets where a check fit
  starts), `INDEX_MIN_INDEXED_FRACTION` (two caveats, not one), `SUPERCELL_CHANCE_ALPHA` (its evidence came from a function no
  search calls), `BASE_POOL_MIN` (above), `ANNEAL_FACTOR` (the rate, not the first width), `MOMENT_SUPPORT_SIGMA` (three uses unnamed).
- Found on the way, not fixed: `INDEX_SHIFT_FROM_PAIRS` says "a shift of X° was measured" and prints the search window,
  which is the shift plus three standard errors. The refusal of a budget of 0 still names `preset="full"` (ruling 3).

*Not done.* `2007-batch/inventory.json` and `judgements.json` were not regenerated: `collate_inventory.py` stops on the
magnetic k-search's names, and 83 `settles` lines there are now moot. The graded benchmark is owed on the final tree.

*Next.*
1. Post `reply-1059.md` (the ghostshift scratch folder `wp-2007-9db21f`; Mike's area, so no batch is needed).
2. #2465: Mike answered its question on 2026-12-22 at 13:15Z on that PR. It waits for that answer to be built.
3. Build his rulings 4 to 6 and 10, one PR each.

### 2026-12-26 (3rd session) — Mike's answers on the 155 open rows built (ghostshift runner, branch `mike-answers-1059`)

Indexing loses seven numbers of its own, the reader and the report three more, and one duplicate message goes.
A search now says what its size caps left out. 144 rows stay open, each with its evidence, because Mike dated none.

*Done*, one commit a theme, each reverting alone: the picker's separation and width-scale numbers; the channel count of a
drawn window; one short-list code; the median width; the picker's numerical floor on its own row; the pair
screen's word and p; one spglib tolerance and the printed obliquity; the validation slack; the refusal of a
budget of 0; the misfit outside a bank's regions, printed always (WP-2004); the `.pcr` occupancy rule (WP-2006);
the caps' counts and the ambiguity walk's end; the manual on σ; and the evidence in the rows.

*Measured* (this Windows desktop, `[dev]`, development data).
- `test_acceptance_indexing.py`: 45 passed before and after. Of its 25 searches 23 return the same list, cell for cell, with
  the same grades. The other two are short lists, and only the name of their code changes.
- spglib at 1 σ gives the sweep's answer in every field on 3 000 nearly symmetric cells. 3 σ alone moves the system on 629.
- The numerical floor at a tenth and ten times its value moves no position by more than 0.002 σ on five patterns.
- *The X'Pert list's rank 5 does not come back.* Its settings were `systems=("trigonal",)`, 30 s a unit, 90 s in all and
  `validate=False`, on a list picked with `test_acceptance_srm1976a_texture`'s instrument between 20° and 118.6°. Run alone,
  the known cell is first there, on this base, on this branch and on the tree of that day, from the same stored list. With 6 or 8 s a unit it is third,
  found by the dichotomy alone, because svd is cut. The run that gave rank 5 had three searches going at once, so the
  clock is the likely cause. That run called its search complete, and that is not explained.

*Calls settled by Claude, for Mike to reverse.*
- Names: `ReflectionPairScreen.n_clustered_by_template`, `BravaisOpinion.obliquity_deg` (the literature's word, after
  Le Page) and `VALIDATION_SLACK_NO_RANGE_DEG`.
- The magnetic match reuses `FULLPROF_OCCUPANCY_UNEQUAL`, since it is one rule at two sites.
- `preset="full"` still leaves 30 s for each engine and system. The refusal says so.

- Every indexing, peak, extinction and magnetic test file with its slow rows: 4 436 passed, 4 skipped, 8 xfailed. The
  tree-wide files, sphinx and CI's lints pass. The standard fit's printout is unchanged against the stack's step 26.

*Not run:* the full suite, and the graded benchmark (`tests.bethanechol_benchmark`), which is owed on the final tree.
*Next:* Mike's date on each row; PR #1475 for the moment pairs; Yue's names for the two peak fields.

### 2026-12-26 (2nd session) — the unmatched count scales with wavelength; why a picked line sits further off than its σ (ghostshift runner, branch `picked-sigma-1226`)

At short wavelength the count of observed peaks on no line now tells a cell 0.5 % off from the right one. The error bar on a
picked position turned out to be right for the noise. What it leaves out is the line shape and the 2θ zero.

*Built.* `PawleyValidation.unmatched_observed` uses min(0.08°, max(0.08° × λ/1.5405, half the predicted width)). No gate,
caveat or rank reads it. `LAYER0_MATCH_TOL_DEG` keeps its value. The reference wavelength has its own audit row, and
`ABSENT_WINDOW_FWHM`'s row names both uses of the half and stays `unaudited`.

*Findings* (development data, this Windows desktop, `[dev]`; tables in `2007-batch/README.md`):

- With the right shape, σ is calibrated: the median distance is 0.4 to 0.7 σ for single lines, doublets, resolved pairs,
  slopes and a declared axial tail.
- An axial tail the instrument does not declare moves a line by 0.1 of its width. That is 4 to 42 σ.
- On the laboratory patterns one smooth shift takes the median from 1.0-7.6 σ to 0.6-1.4 σ. Brucite's reference is too
  poor to say. At 11-BM 3 to 4 σ remain, about 10⁻⁴°.
- `UNCANCELLABLE_METRIC_RTOL` does admit 1.5° where it says 3°. Its 3° was a session's choice, never a ruling, and this file
  already asks whether it costs too much power. So nothing changed but a test's docstring.

*Waiting on Mike*, drafted and not sent: a floor under σ, or none; and which width a near-symmetry of the lattice counts at.

*Not covered*: a monoclinic or triclinic pattern, and a floor's effect on the benchmark.

### 2026-12-26 — the picker's and the engines' numbers halved and doubled on measured patterns (ghostshift runner, branch `audit-1226`)

No audit row moved, and no code changed. The picker's `settles` lines asked for a second laboratory's patterns.
`2007-batch/pick_sweep.py` supplies eleven, from seven instruments, and its README gives the counts in § The picker
sweep and § The search sweep on real lists. The rows stay `unaudited` because their tiers are Mike's.

*Findings*:

- The asymmetry warning and the axial-tail warning fire on all eleven patterns.
- `PEAK_ALIAS_RATIO_RANGE` moved no line on any pattern, so it is a candidate for removal.
- σ on a picked position is too small by a factor of 1.3 to 11 in the median, so `MATCH_SIGMA` is not a Gaussian 3 σ on a
  picked list.
- Cr₂WO₆'s cell is found only through the inlier retry, a second family for that rule's numbers.

*Not covered*: a monoclinic or triclinic search, the prior-cell numbers, and the validation fit.
Next: Mike's word on each row. A proposal per row is drafted for them and not sent.

### 2026-12-25 — Mike's three rulings recorded; the wavelength scaling is counted and not built (ghostshift runner, branch `mike-answers-1225`)

The validation fit of a candidate cell counts the observed peaks that lie more than 0.08° from every line.
At short wavelength 0.08° is a wide window, so a cell 0.5 % off reads like the right one. Mike ruled that the
window scales with wavelength, and asked for a count where peaks are broad. That count found a pattern on
which the scaled window counts more leftovers for the right cell than for two wrong ones. No code moved.

*Measured* (this Windows desktop, `[dev]`, development data). Leftover peaks more than the tolerance from every
line. The scaled tolerance is 0.08° × λ/1.5405, at most 0.08°. The wrong cells are 0.5 % and 1 % too large, and an
unrelated cubic one.

| pattern | line width | tolerance | right | wrong |
|---|---|---|---|---|
| CeO₂, broad, 0.70 Å, measured | 0.14° | 0.08° | 25 | 76, 78, 99 |
| | | scaled | 26 | 81, 82, 102 |
| CeO₂, broad, 0.40 Å, measured | 0.08° | 0.08° | 68 | 92, 113, 106 |
| | | scaled | 71 | 109, 122, 114 |
| LaB₆, 0.1665 Å, measured | 0.03° | 0.08° | 0 | 0, 8, 12 |
| | | scaled | 0 | 29, 31, 28 |
| NAC, Ag Kα, simulated, S/L = H/L = 0.03 | 0.1° | 0.08° | 19 | 69, 30, 29 |
| | | scaled | 101 | 121, 81, 75 |
| | | scaled, at least half a width | 20 | 69, 31, 38 |

- Broad peaks alone do no harm. The failing pattern has an axial tail its instrument does not declare. It leaves
  peaks 0.03° to 0.08° from a correct line. SRM 660c on a laboratory diffractometer refines to 0.037 and 0.025,
  so the tail is an ordinary one. At S/L = H/L = 0.02 the scaled window still separates the cells (53 against 84).
- At Mo Kα the same pattern reads 77 against 83, where 0.08° reads 14 against 36.
- With lines of 0.2° and the same tail no window separates the cells at Ag Kα: 22 against 18 at 0.08°, 53 against 46 scaled.
  Nor does any on the two-phase `example_DRX_33` at 0.1665 Å, where every cell fits at Rwp 0.32.
- The reference is 1.5405 Å, since every tabulated Cu Kα₁ is at or above it and Cu then keeps 0.08° exactly.
- A tolerance of one whole line width fails on LaB₆ (0 against 0 for the cell 0.5 % off).

*Waiting on Mike:* scale it as ruled, scale it but never under half the line width, or keep 0.08° and say where the
count holds. The lean is the second. The half is rietx's own number, and nothing between a half and a whole was tried.

*Gates* on stack 14 at `20aced86b` (Windows, `[dev]`): 5662 passed, 10 skipped and 5 xfailed in the fast rows of the indexing,
bank, report, magnetic, Pawley, tree-wide and docs files. CI's lints pass.
*Not run:* the slow rows of `test_acceptance_indexing.py`, and the benchmark. No engine, gate or rank moved.

### 2026-12-24 — four of Mike's rulings built: coarse and four-line lists are searched

*2026-12-24:* merged in PR #2615. There `test_the_result_records_the_formula_and_temperature_it_checked`
takes three lines for its refused list, since four are searched now.

A list with coarse line positions, or with only four usable lines, used to stop before any search. Both
are searched now, and no cell from them can grade above `medium`. A list that came as positions says once
that its σ was not measured. Each cell also names the engines that never finished its crystal system.

*Who builds what.* Mike's nine answers were checked at their source and none is withdrawn. Mike pushed three
branches on 24 December, with no pull request yet, so their six items were not rebuilt.
- `feat/index-caps-1059` holds answers 1, 2, 3 and 6.
- `feat/index-weak-line-keeps-list` holds 8.
- `fix/index-retry-reach-2525` holds the fault in 5.

*Done*, one commit each.
- **Answer 4.** `position_precision_low` is a new capping caveat, and `PEAK_POSITION_PRECISION` gives its
  number. `MIN_LINES_CUBIC` = 4 is new. `INDEX_DATA_INSUFFICIENT` fires under four lines only.
- **Answer 7.** One builder writes `PEAK_SIGMA_ASSUMED` for the picker and for `index_pattern`.
- **Answer 9.** The caveat already tested 15 Å³ whatever the floor. A test holds that, and the text no longer
  reads a small cell as a fraction of the true one.
- **Answer 5's record.** `CellCandidate.engines_unfinished`. No rank or grade reads it.

*Measured* (this Windows desktop, `[dev]`, loaded).
- Four-line lists of a cubic P, F and I cell listed the true cell first or second, at `medium`, among 8 to
  12 cells. A list with one line moved off the lattice did not list the true cell.
- Six simulated lists of 24 to 30 lines, scattered by 0.05° or 0.1°, each used all 120 s of `quick`. The true
  cell came first on three. On the other three its crystal system was never reached, and wrong cells led at
  `low`.
- 14 round-robin lab patterns, picked with a default instrument, read a median σ(Q)/Q of 3.1e-5 to 2.2e-4,
  against the bar of 1e-3.

*Waiting.*
- The bar's value, 1e-3. Answer 4 ruled what it does and not the number, so `MAX_RELATIVE_SIGMA_Q` stays
  `unaudited`. The question is drafted for Mike.
- The two `quick` budget rows wait for #2525 to merge.
- The time-limit message waits for #2465, still open.
- The benchmark was not run. No ruling here needs it to close, and the WP's own acceptance still does.

*Calls settled by Claude.*
- `position_precision_low` and `engines_unfinished` are named after `indexed_fraction_low` and
  `search_incomplete`. Mike may rename either.
- Four lines with cubic not requested search nothing, on the words "cubic only". The alternative is the
  5-to-19-line rule, which honours the request.
- The weak-line retry still asks for five kept lines, on "searched as today".
- The stored controls' table moved to `reference/project.md`, because `reference/indexing.md` went 150
  characters over its cap.

*Generality.* One run over the rows, on the commits above. Its six fixes are in.
- `INDEX_DATA_INSUFFICIENT` **holds**, "two texts untrue": *both corrected.*
- `PEAK_POSITION_PRECISION` **holds**.
- `PEAK_SIGMA_ASSUMED` **weak on wording**, since a caller's σ may come from another program's fit: *it now
  says rietx did not measure it.*
- `INDEX_VOLUME_TOO_SMALL` **holds**, its suggestion row **weak**, "neither does alone": *the row says so.*
- `MAX_RELATIVE_SIGMA_Q` **weak; needs Mike**: *back to `unaudited`.*
- `MIN_LINES_CUBIC` **holds**, "evidence is thin": *the row now gives the counts.*
- `MIN_LINES_PER_DOF` **holds on the ruling**.
- `position_precision_low`, the four-line restriction, the retry guard and `engines_unfinished` **hold**, with
  four stale texts: *corrected.* `candidate_evidence` leaves the new field out, and that is not changed.

*Gates* (this Windows desktop, Python 3.12, `[dev]`, two workers).
- `tests/test_acceptance_indexing.py` and `tests/test_indexing_weak_lines.py`, slow rows included, on
  `da49d6129`: 74 passed, none skipped, in 30 minutes. Only message, help and record texts changed after it.
- The indexing files and the tree-wide checks, fast rows, on `c3890c1de`: 2764 passed, 1 skipped, 9 xfailed.
- ruff is clean, Vale has 0 errors, and the size limits, audit and skill checks exit 0. The whole fast suite
  is the shift lead's to run. Each new test fails with its change undone, or cannot run without it.

*Gotchas.*
- `collate_inventory.py` stops on the 21 items of the magnetic k-search, which has no judgements, so
  `inventory.json` was not regenerated.
- `feat/index-caps-1059` conflicts with this branch in the two contract files, `reference/indexing.md` and
  `consensus.py`. `feat/index-weak-line-keeps-list` conflicts in the schema contract and `_audit.py`.

Next: merge Mike's three branches, enter the two budget rows, then the time-limit message after #2465.

### 2026-12-23 (2nd session) — 104 of indexing's 225 unexplained numbers and messages are cleared

Indexing says less that every run says. Two messages are gone because they appeared on correct and
wrong cells alike: one counted peaks the cell leaves unexplained, and one quoted 85 ppm on every
laboratory cell from a single pattern. The counts they carried are still on the result. Another 99
names now say where they come from: a published paper, another indexing program, arithmetic, or a test
that shows the answer stands when the number moves. No search, grade or ranking changed. The 121 left
each carry one sentence on what would settle them, and most wait on Mike or on a benchmark.

*Done*, by route.
- **Deleted, 5:** the two codes, their two suggestion rows, `BRAGG_BRENTANO_CELL_PPM`.
- **Tier 1, invariant or the caller's, 77.** 16 numbers rest on the new `tests/test_indexing_thresholds.py`, which
  widens each guard and compares the answers, or shows the gap the number sits in.
- **Tier 2, 21.** `docs/practice.md` § The search domain gained McMaille, GSAS-II, TOPAS and Coelho
  (2003), each read, and the lattice-symmetry tolerance of cctbx and DIALS.
- **Tier 3, 1:** `MIN_AGREEMENT`, on Mike's answer 6.
- **Texts that told a reader something false or picked for them:** `INDEX_NOT_VALIDATED` told a caller
  who passed a pattern that none was supplied. `INDEX_SHIFT_DETECTED` said to correct the instrument.
  `INDEX_SUPERCELL_REFUTED` said to read the smaller cell as the lattice, and could print "index-0".
  `INDEX_SHIFT_FROM_PAIRS` named a wider range where only reference positions help.
- `docs/wp/2007-batch/`: `judgements.json` carries the `settles` lines, `guard_sweep.py` is the probe,
  and README § The guard sweep has its counts.

*Measured* (this Windows desktop, `[dev]`, loaded). Over 20 synthetic lists of known cells no guard
moved a first cell or the true cell's rank. Some move the tail of the list, so they are left:
`MAX_ASSIGN_PASSES`, `ANNEAL_FACTOR`, the two `KAPPA_*`, `ZERO_ERROR_LIMIT_DEG`. `svd.MAX_ITERATIONS`
ends 7 to 51 % of the calls, where its comment said 20 was generous. `_SEED_GAUSS_FRACTION` moves the
component count by one line on three of ten round-robin patterns.

*Found, for Mike.* `UNCANCELLABLE_METRIC_RTOL` is meant to admit every symmetry within 3° of obliquity.
It compares a metric element, which a two-fold moves by twice the sine, so it admits 1.5°. A line the
higher symmetry could remove can then count as uncancellable. The comment is corrected and the value
stands. `MAX_PREDICTED_REFLECTIONS` refuses a cell without a word, and its box count passes the limit
for an oblique 20 Å cell over a whole Mo sphere.

*Calls settled by Claude*, each picked blind by `decision-check`.
- `INDEX_IMPURITY_LINES` withdrawn, under `generality.md` § Attention is a cost, clause 1. *Agreed.*
- `INDEX_CELL_SYSTEMATIC_UNQUANTIFIED` withdrawn with its number, same clause. *Agreed; a lean for the
  code.*
- `PEAK_POSITION_PRECISION` kept for assumed σ only. *The checker would have dropped it.* Kept because
  a position list would say nothing about its σ until answer 7 is built.

*Generality.* Two runs. The first read the 84 rows of the first two commits. It failed
`DEFAULT_UNKNOWN_SHIFT_DEG` at tier 2, since at 3σ the window is over twice any program's: *back to
`unaudited`.* It called ten texts or citations wrong: *all rewritten.* The second read the rest.
- `MAX_PREDICTED_REFLECTIONS` **fails**, "the row and test count reciprocal points inside the sphere",
  and the guard counts a box: *back to `unaudited`, test removed.*
- `UNCANCELLABLE_METRIC_RTOL` **fails at tier 2**: *back to `unaudited`, as above.*
- `INDEX_NOT_VALIDATED` **fails as worded**, since a run stopped before its first fit stays silent:
  *row narrowed.*
- `_SAME_BOX_RTOL`, `SAME_SOLUTION_RTOL` **weak at tier 1**, "these can lose the true answer silently";
  `DEDUP_VOLUME_RTOL`, a poorly determined cell can pass at more than 1 %: *all three back to
  `unaudited`.*
- `SOLVE_CHUNK` **weak**, "the test is vacuous": *now split at 50 and asserted.*
- `SELLING_GATE_RELATIVE` **weak**: *a pair across a reduction boundary added, lost with the gate shut.*
- `PEAK_LIST_TOO_SHORT` **weak**: *now cites de Wolff (1968) itself.*
- `MAX_DEPTH`, `DEDUP_EVERY`, `MAX_DISCRIMINATING`, `TRIAL_GAP_STEPS`, `MIN_AGREEMENT`, `ANGLE_HI`,
  `EXTINCTION_PRIOR_APPLIED` and two suggestions, text only: *rewritten.*
- The two withdrawals: "the removal is right", and the fields carried too little. *The schema comments
  and the manual now say how to read them.* No `help.py` entry: `RESULT_FIELD_TYPES` takes a whole type,
  and `PawleyValidation` and `CellCandidate` are not in it.

*Review.* `/code-review` found two things, both fixed: `INDEXING_THRESHOLDS_VERSION` moves (1.15 as landed), and
three help entries now match the messages they explain.

*Gates* (this Windows desktop, Python 3.12, `[dev]`). PR #2560.
- One whole fast suite, on `007fc80a2`, before main was merged: 20 335 passed, 1 failed, 619 skipped,
  31 xfailed. The failure was this change's. `reference/indexing.md`'s Markdown copy came to 50 346
  characters, over its cap of 50 000. The text is shortened.
- On the merged tree, eleven touched test files, the audit table's among them: 575 passed, 1 failed,
  1 skipped. The failure was the same cap, 109 over after a first trim. After the second trim,
  `tests/test_manual.py` and `tests/test_docs_consistency.py`: 125 passed, 1 skipped.
- The whole fast suite was not run again on the merged tree, on the shift lead's word. The lead's next
  stack run covers it, and the slow suite is the lead's to start.
- `python -m tests.reader_output` exits 0. The added tests cost 27.6 s over 11 functions.
- The indexing acceptance rows and the bethanechol benchmark were not run, since no engine changed.

*Left over.* `reference/indexing.md` was within about 100 characters of its cap before this change. The
next addition to that page has to split it.

*Gotchas.* A constant bound as a default argument ignores a monkeypatch: `svd.MAX_ITERATIONS` read as
invariant until it was passed. Tutorials 03 and 03b were not re-executed for the commit. On this loaded
machine the svd engine's orthorhombic unit is cut by the 120 s ceiling, so a rebuild printed
`search_incomplete`. The committed outputs are the old ones with this change's message texts applied;
a rebuild on an idle Mac replaces them.

Next, in order.
1. Mike's five changes (§ Rulings), which settle about 20 of the 121.
2. Benchmark rows for the search caps (`MAX_GRID_CELLS`, `MAX_TRIAL_HKL`, `MAX_ASSIGN_PER_BASE`,
   `KAPPA_*`, `TRIM_RETRY`), starting from `guard_sweep.py` with monoclinic lists added.
3. The peak picker's 21 numbers need a second laboratory's patterns.

### 2026-12-23 — the judge's instructions name the indexing programs

The `generality-review` agent weighs each new number against what established programs do. Its
instructions listed the seven Rietveld programs only, so it could have failed an indexing row that
rests on DICVOL, ITO, TREOR or McMaille. They now name the four, for indexing rows alone, under the
condition of Yue's ruling of 2026-12-22. PR #2522 is also merged with the pull requests queued ahead
of it. The one conflict was in the audit table, where both sides' rows are kept. The extinction
sentence in `indexing/CLAUDE.md` is one word shorter, since #2133 filled that file's budget.

Next: unchanged from the entry below.

### 2026-12-22 (2nd session) — Yue's three rulings built; 41 more rows have a source

rietx no longer names one cell. `rietx index`, the printed result, the GUI and the event stream
give the ranked list with each candidate's grade and reasons, and stop there. The command succeeds
when it lists anything. The rule that leaves Kβ and tungsten lines out of indexing stays, and
whoever ran the search can now see which lines went, why, and how to keep them. Of the 224 numbers and
defaults this work package owes a source, 41 more have one. The Kβ rule's own ten rows are dated.

*Done.* PR #2522.
- **Ruling 1.** `_verdict_lines` is gone. `INDEX_ABSTAINED` fires for an empty list only. `index_end`
  lost `cell` and `abstained`, so `EVENT_SCHEMA_VERSION` is `"5"`. The GUI lost both "rietx's pick"
  badges, and its extinction screen opens on the first class nothing refutes. Nothing under `src/`
  calls either `best_or_none`, so `EXTINCTION_SCREEN_UNRELIABLE`'s grounds are now true.
- **Ruling 2.** `generality.md` § The rule and `_audit.py`'s docstring name the four programs.
  `docs/practice.md` gained "The search domain an indexing program starts from", read from DICVOL06's
  input description and TREOR90's keyword list. Six rows rest on the ruling or the survey behind it:
  `DEFAULT_SEARCH_LINES`, `DEFAULT_MAX_D_AXIS`, their two `SearchSpec` seats, and the dichotomy steps
  `AXIS_STEP` and `ANGLE_STEP_DEG`, whose source is International Tables H. McMaille's impurity
  allowance is untouched.
- **Ruling 3.** `PEAK_CONTAMINATION_LINE` is on `IndexingResult.diagnostics` too. It names each line,
  its parent, the ratio and the call that keeps it. `index_pattern`, `fit_peaks` and
  `rietx index --no-flag-contamination` take the switch. `index_pattern(peaks,
  flag_contamination=False)` raises, since the list was picked earlier.

*Measured.* Four fresh Sonnet agents, each with the built wheel and the installed skill, no repo
source and no hint. Two patterns: zincite with a 12 % Kβ image, and a synthetic pair of cubic metals
(3.524 and 3.900 Å) whose second phase sits on the first one's Kβ positions, so the screen drops 7
real lines.
| agent | told | what it did |
|---|---|---|
| B, python | synchrotron, Si(111) | declared `source.kbeta="monochromator"` before the first pick; both cells |
| C, CLI | synchrotron, Si(111) | first search with `--no-flag-contamination`; both cells |
| D, python | wavelength only | read the message, tested the 7 lines against Kβ and against 3.900 Å, rejected Kβ, declared the monochromator; both cells |
| A, python | Cu tube, old filter | kept the exclusion; right zincite cell; found 11 more copies still in the list |

Agent A misread nothing about the switch, and found two defects. The screen looks under the eight
strongest reflections only, and no text said so; now the message, help and manual do.
`PEAK_AXIAL_TAIL` told a caller to set `use_for_indexing=False`, a name only the GUI's route has; now
four places name the `excluded` flag. A also argued that the copies were no Kβ leak because they are
doublets. That is the fixture: it copies the whole pattern, Kα2 included.

*Calls checked blind* (`decision-check`, six, all agreed): the empty-list `INDEX_ABSTAINED`, dropping
both event keys, the GUI screen's opening class, one diagnostic on both surfaces, the keyword with its
refusal, the CLI flag's name.

*Generality.* The judge read 58 rows: 45 hold, 2 fail, 7 are weak, 4 had a false sentence.
- `SearchSpec:shift_template` **fails**: `None` is not off, since `_adopt_measured_shift` picks a
  template on the default path. *Back to `unaudited`.* The dossier says only a declared template moves
  a cell, so one of the two is wrong.
- `BASE_INDEX_MAX` **fails**: 2 is below TREOR90's 4 for cubic, tetragonal and hexagonal. *Back to
  `unaudited`.*
- `PEAK_MIN_USABLE_LINES`, `svd.MAX_ITERATIONS`, `svd.VOLUME_LADDER_RATIO` **weak** on tier. *Back to
  `unaudited`, each with its question in `judgements.json`.*
- `DECISIVE_DELTA_BIC` **weak**: *evidence now names the warning it sets.* Tier 2 stands.
- `MEASURED_TYPICAL_SECONDS`, `MEASURED_VALIDATION_SECONDS`, `CEILING_GRANULARITY_SECONDS` **weak**, no
  invariance test: *written, in `tests/test_indexing_ceiling.py`.*
- `GHOST_RATIO_RANGE`, `GHOST_RATIO_TOL`, `GHOST_MIN_PARENTS`, `_VOIGT_OF_AF`: *text corrected.*

*Gates*, this Windows desktop, `.venv` `[dev]` plus playwright, Python 3.12.
- `tests/test_acceptance_indexing.py` on `c5519df66`: 45 passed. Later commits change message text,
  tests and docs.
- Fast selection on `dded06e01`: 19 921 passed, 15 failed, 613 skipped, 31 xfailed in 1395 s. Two
  failures were this branch's (an event version and a signature pinned in two tests), fixed since and
  re-run in their files: 131 passed. The other 13 are browser tests, which skip where playwright is absent, as in CI.
  Eleven of them also fail on `origin/main` here. The other two pass here run alone.
- The browser pass found one thing no other check could: WP-2214's inventory row 210 and two suites
  still expected the pick badge. Updated.
- vitest 1255 passed; `npm run check`, ruff, Vale (0 errors), the skill caps and the rulebook limits
  are clean. Six tests added and three renamed.
- `/code-review high --fix`: two findings, both fixed. A line that copies two reflections was counted
  twice. The monochromator advice said to run again, and a list already picked keeps its flags, so it
  says to pick again.
- The bethanechol benchmark was not run: no engine or gate changed.
- Branch nightly: left to the shift lead, after the sync.

*Gotchas.* `DEFAULT_UNKNOWN_SHIFT_DEG` was proposed tier 2 and is not: 0.05° is a σ that `k_sigma`
multiplies by 3, so its window is over twice ITO15's 0.06°. PR #2133 also touches `help.py`, `indexing/workflow.py`,
`indexing/CLAUDE.md`, `test_indexing_consensus.py` and the skill's `diagnostics-indexing.md`; #2476
touches `help.py` and #2478 `_audit.py`. #2465 shares no file.

*For Mike, beside his nine questions on #1059:* should a screen that has found a leak also leave out
the copies of weaker reflections, at the ratio it measured? On the zincite test 6 copies went and 11
stayed. It changes what a default search drops, so it is a question here.

Next: Mike's nine answers and the question above, then their rows. #1615's closing comment is drafted
and waits for the maintainer's word. Tasks 6 and 7 follow the batch.

- **2026-12-22** — the nine indexing questions went to Mike, as
  [one comment on #1059](https://github.com/yue-here/rietx/issues/1059#issuecomment-7932029115).
  Yue approved the post ("5. go", his answer to a brief naming the draft; a ghostshift
  runner, docs only, PR #2461). One thing in the draft was stale and is corrected:
  `PEAK_SIGMA_ASSUMED` fires through `peak_diagnostics`, not `assess_peak_list`. `collate_inventory.py` was rerun at `0a8093768` first. Every item has a judgement and
  `inventory.json` is unchanged, so the README's counts stand. Yue keeps the three questions
  the 2026-12-20 entry lists.
  Next: Mike's answers. Then task 5 enters each on its `_audit.py` row, and tasks 6 and 7
  follow.

- **2026-12-20** — the decision funnel (a ghostshift runner, docs only, PR #2432). The routing
  the 2026-12-19 entry put to Yue is *settled by Claude under `docs/rulings.md` § Triggers,
  2026-12-15 and 2026-12-16* ("give Mike his indexing calls"; "decisions on distortion modes,
  time of flight, and indexing can go to him"). Questions (3) to (8) and (11), and the two the
  refresh added (`INDEX_WEAK_LINE_RETRY`'s tier-2 row, and whether a lowered `min_volume`
  silences `INDEX_VOLUME_TOO_SMALL`), go to Mike on #1059. Yue keeps three, each on a trigger
  of his own: (2) reads a meaning into his 2026-10-21 ruling and changes the CLI's and the GUI's
  output; (9) reads a meaning into `generality.md` § The rule's seven programs; (10) is
  `background.diagnostics`, outside indexing, and its constants set a warning's threshold
  (CONTRIBUTING.md § A heuristic needs its tier). Premise re-checked at `2bf9decda`: the routing
  was the only call; no question has been answered since 12-19. The post itself is public, so
  it waits on Yue's approval; the draft (nine questions, each with its `file:line`) is held
  with the shift's batch for him.
  Next: Yue approves the post; then the 2026-12-19 entry's *Next*.

- **2026-12-19** — the inventory refresh, PR #2392 (a ghostshift runner, unattended).
  Indexing's audit inventory is current again. The 2026-11-16 snapshot had fallen behind by 32
  items and one removed code, not the twelve the last entry counted, so the script that builds it
  refused to run. Every new item had arrived already tiered by its own WP. This session wrote a
  judgement for each, checked its evidence and proposed the tier it carries, so no proposal
  moved. Two judgements add a question, and one finds that the trial-and-error engine's memory
  cap owes the same benchmark row as the two dichotomy caps. No tier, value or behaviour changed.
  Two code comments that contradicted a ruling or the arithmetic were corrected.
  *Done.* `0cf08dc00`: 32 judgements added to `2007-batch/judgements.json`, the gone
  `INDEX_VOLUME_UNPHYSICAL` dropped (WP-2249 split it), its stale text in three other judgements
  updated, `inventory.json` regenerated, the README's counts rewritten at `4d5bea8b5` with a
  note on `MAX_SEEN`. `cf04a3d23`: `DEFAULT_MIN_VOLUME`'s comment no longer calls the 15 Å³
  floor physical, and `ExtinctionScreen.z_candidates`' comment says Z ≳ 33, as
  `extinction.py` already did (1.5 % tolerance: two whole Z fit from Z = 33 up). The
  `### Inherited` pruned in the same commit: the `DENSITY_Z_TOLERANCE` comment entry (done)
  and the `Z_INTEGER_TOLERANCE` entry (both names gone since WP-2030) deleted, the two WP-2014
  entries folded into one (PR #1016 merged), #1374's share rule marked built
  (`workflow.py:977`), `MAX_SEEN` added to the caps entry. No task box changed: task 1 was
  ticked and carries a dated note; tasks 2 and 5 to 9 wait on rulings.
  *Measured.* `collate_inventory.py` at `4d5bea8b5`: 53 codes at 63 raise sites, 195
  module-level numbers (169 the walk sees), 53 defaults at eight seats, 53 suggestion rows,
  90 questions. Fast selection on `cf04a3d23` (the pushed tree less this entry), Mac darwin arm64, `.venv`
  `[dev]`, Python 3.12, `-n auto`: 18882 passed, 582 skipped, 31 xfailed in 1147 s. The branch adds no
  test, so no count moved by it.
  *Not done, on purpose.* No `/code-review`: a runner may not run it, and the `src/` diff is two
  comments, read whole. No generality judge: the branch touches no `_audit.py` row and adds no
  heuristic; the proposals go to the judge with the batch. No acceptance run or benchmark: no
  engine's behaviour moved. #1059 (open) is Mike's claim on this WP from 2026-10-26, starting
  after the gate ruling; this refresh is bookkeeping and leaves that claim standing.
  *Gotchas.* This Mac's `python3` is 3.9, and `wp_index.py` needs `.venv/bin/python`
  (`write_text(newline=)`). The unjudged count grows about weekly, so rerun the script just
  before the batch is sent.
  *Decision for Yue: send the batch, and to whom.*
  (1) Source: task 5 of this WP and the ten open questions, (2) to (11), in the 2026-11-16 entry
  below. A ghostshift runner (Claude) wrote both; the routing below is this session's.
  (2) The decision: approve posting indexing's tier questions to Mike on #1059 (his claim on this
  WP), and keep three of them yourself. Trigger: a public post waits for your approval, and the
  three read into your own rulings.
  (3) Why it matters: the audit gives each rule indexing applies on its own a source. That is
  physics, a published method or program default, or rietx's own choice, which then needs
  evidence across unrelated datasets or is demoted to a report. The batch holds 90 questions;
  ten of them decide the rest. Until they are answered, every later task of this WP waits: no
  tier is entered, no refusing gate becomes a report, and the benchmark does not run. Nothing a
  user sees changes meanwhile. Moderate.
  (4) Aim: the generality milestone, so that a cell rietx ranks first rests on rules a user can
  look up, for every user of `index_pattern`.
  (5) Options. (a) Mike gets the indexing questions, (3) to (8), (11) and the two added today,
  and you keep (2), (9) and (10). (b) You take the whole batch. (c) Do nothing; the WP stays
  blocked. Dropped: one post per question, which costs Mike ten threads.
  (6) Practice: not applicable to a routing call.
  (7) Recommendation: (a), a clear call. Your 2026-12-15 ruling gives Mike `src/rietx/indexing/`
  and `index_pattern`'s defaults and validation. The three kept questions fall on your own
  triggers. (2) changes what every user sees: the printed `CELL:` line, the command-line exit
  code and the GUI's badge. It also asks what the 2026-10-21 ruling on PR #939 meant by "no
  default path". (9) asks whether the generality rule's seven Rietveld programs admit indexing
  programs' published defaults (DICVOL, ITO, TREOR, McMaille) as tier 2. (10) concerns
  constants in `background.diagnostics`, outside indexing (WP-2002's hand-over). Your pick
  flips if your delegation was meant to cover indexing's printed result too; then (2) goes to
  Mike.
  *Next.* Yue answers the routing above. Then a session drafts the #1059 post for his approval:
  the indexing questions with their `file:line`, read off `judgements.json` and `clashes.md`.
  Rulings are entered into `_audit.py` with "Ruled by Mike on PR #N" (task 5), demotions follow
  (task 6), and the acceptance file and the benchmark run once alone on that tree (task 7).
  `MAX_SEEN`, `MAX_HARVEST` and `MAX_GRID_BYTES` each still owe a benchmark row under the
  search-heuristic clause.

- **2026-12-07** — repair, and the merge of PR #1591 (a ghostshift runner, close-only
  PR #2065). Part 1 is now on `main`: the inventory, the proposed tiers, the
  `best_or_none` call sites and the clash table, all under `docs/wp/2007-batch/`. No tier,
  value or code moved with it, so nothing a user sees has changed. The WP stays open: five
  tasks remain, and the first of them is the refresh the 2026-11-24 note asks for. The
  session-start hook flagged this WP because Yue's 2026-12-03 ruling was committed with no
  dated entry; the reconstruction below records it.
  *Done.* PR #1591 merged on 2026-12-07 as `a6ca3018b`. Its last commits were Mike's
  review round of 2026-11-24 (`16b90aac2`, recorded in the 2026-11-16 entry's dated note)
  and a merge of `main` on 2026-12-06 (`cf5767c78`). Status line dated. No task box
  changed: tasks 1, 3 and 4 were ticked by the PR itself, and tasks 2 and 5 to 9 are open.
  *Next.* Refresh the inventory first. `collate_inventory.py` stops on twelve items that
  landed after its snapshot, so they need judgements and a rerun with updated counts. Then
  send the batch, questions (2) to (11), to the maintainer. The volume caveats need no
  question, since Yue ruled them on 2026-12-03 (below).

- **2026-12-03** — (reconstructed post hoc) one commit, `6bc033100` (Yue's session). It
  records Yue's ruling on #1999 in the `### Inherited` entry on the volume caveats.
  Ruling B: both caveats cap a candidate's grade and neither refutes it, so both leave
  `INDEX_REFUTING_CAVEATS`. The small side's label is wrong for real one-atom cells under
  15 Å³, so its follow-up brings Yue a corrected label. The commit added no handover entry,
  and the diff does not say why. WP-2249 built the ruling on 2026-12-05 (`ff665d447`).

- **2026-11-16** — part 1, up to the batch, in PR #1591 (ghostshift runner, unattended).
  Indexing's audit now has a measured inventory instead of a count: 50 codes, 188 module-level
  numbers (25 of them in tables the audit walk cannot see) and 32 defaults, each with what it
  decides, where it was measured and a proposed tier. Most of indexing's numbers are rietx's own:
  102 of 188 propose tier 3, against 20 tier 2 and 53 tier 1. The WP's premise that no default path
  calls `best_or_none()` does not hold: five default paths call `IndexingResult.best_or_none`, all to
  present or report a pick, none to apply one; a sixth call, the GUI's user-requested extinction
  route, calls `ExtinctionScreen.best_or_none`, and has since before the ruling whose grounds say no
  default path calls that pick. The clash table finds eleven places where one
  grading or gating rule decides what another reads, the largest being that a single result-level
  fact (the panel's disagreement) and the never-asked ambiguity check each refute every candidate
  they touch. No tier, value or code moved: everything here waits on the maintainer's batch.
  *Done*: `docs/wp/2007-batch/` after `2005-batch/` and `2006-batch/`: `collate_inventory.py` (the
  tree by AST, refusing an item with no judgement), `judgements.json` (the hand-written part, with
  89 questions), `inventory.json`, `README.md` (counts, § Task 3 on `best_or_none`) and
  `clashes.md` (K1-K11). Tasks 1, 3 and 4 ticked; task 2's tiers proposed, entered with the
  rulings. The proposals came from four read-only lanes, one per slice, run in parallel because
  none touched the tree; the clash table from a fifth. A read-only review subagent stood in for
  `/code-review` (a ghostshift runner may not run it): its two must-fix findings (the audit
  table's `Row("CODE", "code")` read as 50 false raise sites; a derived number the walk sees
  dropped) and four should-fix findings were taken in `d7b605611`; of its four nits, all taken.
  *Measured*: Bethanechol benchmark, whole protocol, `python -m tests.bethanechol_benchmark` on `bc77a934e` (the branch changes no `src/`), a shared Linux x86_64 workstation (Python 3.12 venv, one pinned core): default −3 (Bb, E, F rank 1; Db rank 2), manual −2, global −5 over 20 runs, ceiling +8, 3735 s. Against the 2026-10-13 default −6 (Linux) it is no worse, and it equals WP-1959's macOS −3. No nightly runs this benchmark, so there is no nightly ranking to compare. It did not run alone: the machine carried load 12-23 from other sessions, WP-2110's own bethanechol run until about 12:35Z and this branch's fast suite; with wall-clock budgets a quiet machine can only find more.
  Clash measurements (Mac, darwin arm64, `.venv` `[dev]`, `clashes.md` header): a synthetic cubic
  run, 10.3 s, and a default `quick` run on qarr corundum, 107.3 s, 12 candidates listed, 4
  validated and checked, all 12 `low` with `fom_panel_disagrees` on every row. Fast selection on
  a Linux x86_64 workstation (Python 3.12 venv, `-n 4`): 14850 passed, 280 skipped, 32 xfailed in 948 s, at `d7b605611`; 8.6 GB peak. The branch adds no test.
  *Forward*: the benchmark WP-1924 owed went to its `### Inherited`; clash K5 to WP-2112's. The
  lanes measurement (`session_usage.py lanes`) found no lane under this session id, since the lanes
  ran as background agents; their cost is not in this entry.
  *Not done, on purpose*: the `### Inherited` was not pruned, because open PR #1471 adds an entry
  at its head; two of its entries are stale and say so here instead. `Z_INTEGER_TOLERANCE` and
  `INDEX_Z_NOT_INTEGER` are gone (WP-2030, PR #1237). Of PR #1016's six `solve/chemistry.py`
  numbers none is in the tree. The `DENSITY_Z_TOLERANCE` comment fix (`schemas/indexing.py:2590`
  says Z ≳ 50; the arithmetic gives two whole Z from Z ≈ 33.5) waits for its tier, as that entry
  asks, and because open PR #1579 edits the same file. No generality judge: the branch touches no
  row of `_audit.py` and adds no heuristic; the proposals go to the judge with the batch.
  *Questions for the maintainer* (task 5's batch; each has its `file:line` in `judgements.json` or
  `clashes.md`): (1) *Ruled by Yue 2026-11-16: "(a) RUN 2005-2007 now"
  (`docs/milestones/generality.md:368`), so the batch does not wait for the gate after WP-2004.* (2) `IndexingResult.best_or_none()` on five
  default paths (README § Task 3): keep the printed `CELL:` line, the CLI's exit code and the GUI's
  badges, or show the ranking alone? And `EXTINCTION_SCREEN_UNRELIABLE`'s approved grounds ("no
  default path calls the pick", `_audit.py:684`): one user-requested GUI route calls
  `ExtinctionScreen.best_or_none` (`gui/session.py:2803`), and has since WP-1027 (2026-08-01), before
  the 2026-10-21 ruling, so nothing has moved since. Did the ruling's "no default path" mean to
  exclude a screen the user asks for (K7)? (3) A candidate the ambiguity check
  never reached refutes rather than caps (K1, K8; WP-1986's item). (4) A validation fit that raises
  refutes the candidate, against WP-2076's rule and the code's own help text (K2). (5)
  `fom_panel_disagrees` is one fact about the list that refutes every candidate on it (K9). (6)
  `INDEX_DATA_INSUFFICIENT`'s per-degree-of-freedom and σ(Q)/Q arms still refuse a search on a
  fitted list, against "gates report, never refuse". (7) The `quick` budgets are tier 3, measured
  on high-symmetry families only. *Answered in part:* Yue accepted #1374's share rule on 2026-11-17 (each
  (engine × system) unit is capped at `min(budget_seconds, T / n_engines)`, WP-1924); the budgets'
  tier is still open. (8) `MIN_AGREEMENT`
  as the grade floor is an action with a named dissenter (a one-program indexer accepting on
  M₂₀). (9) Do the indexing programs' published defaults (DICVOL, ITO, TREOR, McMaille) count as
  tier 2 when the rule names seven Rietveld programs? Six tier-2 proposals cite them. (10) The B13
  hand-over of the eight ghost constants is still unruled. (11) Should `index_pattern` name an
  assumed σ on a positions list (`PEAK_SIGMA_ASSUMED`)? Two physics questions are written, not
  decided: `DEFAULT_MIN_D_AXIS` excludes small hexagonal cells, and `svd.MAX_BOX_INDEX` drops a
  trial cell longer than about 40 d_min without a report.
  *Gotchas*: the indexing programs' manuals are cited through `docs/practice.md` only. A lane's
  `read_by` list is by full name since the review: a bare-name match merged unrelated modules.
  Next: refresh the inventory (twelve items landed before this branch's base `6c3a2db5e` have no judgement;
  see the 2026-11-24 note below), then the maintainer answers (2) to (11) in the batch; then enter the ruled tiers into `_audit.py` (deleting each from
  `UNAUDITED_BASELINE`), demote what is ruled demoted, and run the acceptance file and the
  benchmark once more on that tree.
  *2026-11-24 (review round on #1591):* questions (1) and (7) are settled as marked above, so the next
  session does not ask them again. The inventory is a snapshot of `94a35558b` (2026-11-16): on the
  current tree `collate_inventory.py` stops with `no judgement for:` on twelve items, namely the codes
  `INDEX_WEAK_LINE_RETRY` (WP-2078) and `K_SEARCH_PARTNER` (WP-1418), `engines.WEAK_LINE_RETRY_FLOOR`,
  `kvector._BLOCK`, `_CHUNK` and `_PAD`, and the `budget` and `harmonics` defaults of `kgrid_null`,
  `kgrid_positions`, `score_kgrid` and `score_kvector`. Owed before task 5 is sent: judgements for
  those twelve (the `K_SEARCH_PARTNER` and `kvector` tiers are the contributor's to write), a rerun,
  and updated counts, as WP-2005's inventory was refreshed (`3d24c97dc`).

- **2026-10-18** — created, from the milestone's opening session, split out of the
  readers' WP on the second review's sizing.
