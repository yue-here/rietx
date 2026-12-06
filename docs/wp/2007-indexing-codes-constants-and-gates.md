# WP-2007 — Indexing: its codes, constants and gates

Milestone: generality · Status: ⬜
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
  `DEFAULT_MIN_VOLUME`'s comment (`indexing/engines.py`) still calls a sub-15 Å³ cell "smaller
  than a single atom's exclusion volume"; the new grounds contradict it, so its row fixes it.
  WP-2249's generality judge also named a refuter that would be tier 1: the declared formula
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

- **2026-11-08, from the issue triage (#1374; in PR #1373, WP-1924's close): the share rule under a declared ceiling, decided 2026-11-17.** Under `total_budget_seconds`, each (engine × system) unit runs until its own `budget_seconds` or the deadline. A caller who raises `budget_seconds` to the ceiling lets the first unfinished unit hold the whole run: on #780's list over all seven systems, svd's orthorhombic unit does, and the run never reaches the monoclinic truth. The 30 s default (`indexing/engines.py:296`) under `quick`'s 120 s (`:2345`) is not affected. The issue's table (15 synthetic rows, `4099cbd07`) finds a third of the ceiling per engine, or the 30 s slice, never worse than a unit budget at the ceiling. It ranks three options: (1) `min(budget_seconds, T_search / n_engines)`, (2) `min(budget_seconds, DEFAULT_BUDGET_SECONDS)` under a ceiling, (3) no change, plus a sentence in `INDEX_BUDGET_EXHAUSTED` saying one unit held the ceiling. It recommends 1 with 3's sentence, and leaves per engine against a share of the remaining time open. **Decided 2026-11-17:** the maintainer accepted option 1 with option 3's sentence (the decisions-walk note on #1373). Each (engine × system) unit is capped at `min(budget_seconds, T / n_engines)`, and `INDEX_BUDGET_EXHAUSTED` gains one sentence; the bethanechol benchmark runs alone before that change merges. That settles the "per engine against a share of the remaining time" question too. PR #1373 closes WP-1924 and names #1374 as the maintainer's, with no WP owning it; its claim agrees with the issue. Option 1 is a tier-3 scheduling rule, so it gets its row here beside `DEFAULT_BUDGET_SECONDS` and `QUICK_TOTAL_BUDGET_SECONDS`, and this WP's alone-run of the benchmark covers the check #1374 says WP-1924 still owes: a default-mode `tests.bethanechol_benchmark` against the 2026-10-13 score of −6, since trial_error now honours its budget between the solutions of one base. Checked against the tree at `63d7c120a`: `workflow.run_units` (`indexing/workflow.py:995`) and both constants are where the issue says; the timing table was not re-run (CPU-hours, and the benchmark must run alone).

- **2026-11-02, from [2033](2033-a-declared-z-filters-the-extinction-class.md) (closed):
  a stale comment on `DENSITY_Z_TOLERANCE`'s consequence.** The `z_candidates` field
  comment on `ExtinctionScreen` (`schemas/indexing.py`, about line 2547) says two whole Z
  fit a measured density at Z ≳ 50. The cited 1.5 % tolerance gives two from Z ≈ 33 up
  (WP-2033's 2026-10-31 entry). Correct the number when this WP tiers that constant.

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
  read by the peak picker (WP-2011 § Tasks holds the ruling owed).

- **2026-10-23, from [1510](1510-what-the-chemist-knows-reaches-the-search.md) (closed):
  `Z_INTEGER_TOLERANCE` and `INDEX_Z_NOT_INTEGER` (`_audit.py:1155`, `:625`) rest on a
  volume that misses inorganic cells.** On fluorapatite's true cell the implied Z is 1.14, so
  the code fires on the right answer. The window misses 7 of 9 known cells measured
  (WP-2030's table). Hofmann's citation reaches organic and metal-organic crystals only.
  [2030](2030-a-formulas-volume-window-fits-inorganic-cells.md) owns the rule.
- **From WP-2002 (2026-10-21, 4th session): tier 2 names seven programs.** `docs/milestones/generality.md` § The rule's tier 2 now reads "by default in an established Rietveld program": GSAS-II, FullProf, TOPAS, RIETAN-FP, BGMN, MAUD and EasyDiffraction, the list rietx-bench runs (the maintainer's instruction). A row resting on a program default names the programs it checked and what each does; a program doing otherwise by default is a dissenter, one without the feature is neither. What each does on peak windows, staging, roughness starts, width limits, dispersion, solver, mode and background seed is in `docs/wp/2002-batch/practice.md`; where each program's manual or source sits is in the maintainer's memory (`foreign-code-sources-on-disk`), and rietx-bench's `tools/` holds BGMN, MAUD, RIETAN-FP and EasyDiffraction's environment beside GSAS-II and FullProf.
- **From WP-2001 (2026-10-19, PR #1047).** The table is `src/rietx/_audit.py`; this WP's rows are the ones `_audit.WALKED` and `_audit.DEFAULT_SEATS` map to 2007, plus the codes and suggestion rows of its subsystem. Auditing a row means giving it a tier and evidence in place and deleting its line from `UNAUDITED_BASELINE`; `tests/test_audit_table.py` fails until both are done. The walk sees module-level numbers and tuples of numbers only, so a number held in a dict, list or array is audited here by hand: `indexing.engines.SEARCH_PRESETS` holds the `quick` 120 s budget that way.
- **From WP-2001's generality judge (2026-10-19).** `index_pattern`'s `preset=None` resolves to `DEFAULT_SEARCH_PRESET = "quick"`, a string the walk drops (numbers only), so WP-1042's default has a row only as the `None` it starts from. `SearchSpec` is now a seat, since `spec=None` resolves to it.
- **From [2014](2014-a-heuristic-meets-the-judge-on-every-path.md)'s filing (2026-10-20): this WP owns `src/rietx/solve/`** (direct-space structure solution), the maintainer's ruling. It holds two module-level numbers today (`solve/cost.py`), and open PR #1016 adds `solve/chemistry.py` with six: `CLASH_FRACTION = 0.8`, `CLASH_SIGMA_ANG = 0.1`, `PRIOR_SHARE_MAX = 0.25`, `DEFAULT_CN = 6`, `INVENTORY_TOL = 0.05`, `PEAK_COUNTS = 1e4`. 2014 adds `"solve": 2007` to `WALKED`; until then these numbers are outside the table. The twelve open outside PRs touching the table (2014 § Context lists them) add indexing rows of their own, tiered at `/pr-review` before they merge, so some of this WP's rows arrive already ruled.
- **From [2014](2014-a-heuristic-meets-the-judge-on-every-path.md)'s close (2026-10-20, PR #1070).** `"solve": 2007` is in `WALKED`, and `solve/cost.py`'s `NAMED_REFLECTIONS = 5` and `NUISANCE_RCOND = 1e-12` entered at `unaudited` on the baseline: they are this WP's to tier. PR #1016's six `solve/chemistry.py` constants now trip `tests/test_audit_table.py` once it rebases, and CI's new `tests/audit_delta.py` step fails any of them entered at `unaudited`, so they arrive through `/pr-review` step 6b with proposed tiers.

- **From WP-2002 (2026-10-19, PR #1050).** 2002's batch class B13 proposes handing 9 `background.diagnostics` constants to this WP, pending the maintainer's ruling: the seven `GHOST_*`, `_ANODE_MATCH_TOL` and `_KBETA`. `flag_ghosts` drops a flagged line from `PeakList.usable()` (`indexing/pick.py` ~55, 96, 191), which is an action, so their tiers are this WP's.
- **From WP-1986 (2026-10-22, PR #1099), writing the indexing reference.** Two gate behaviours to rule on while tiering. (1) A candidate the ambiguity search never reached gets `geometric_ambiguity` (`indexing/consensus.py:627-632`), a refuting caveat, so under a binding whole-run ceiling every unreached candidate grades `low`; seven comments in `consensus.py`/`workflow.py` call that case *capping*, and `src/rietx/indexing/CLAUDE.md` § The scheduler says the streamed lists treat it as capping. Which is meant decides the wording WP-2013 fixes. (2) `VALIDATION_RESERVE_FRACTION` (`indexing/engines.py:2293-2309`) is there so the first click's shortlist arrives validated, and a default `index_pattern` on the bundled fluorapatite (2026-10-22, Linux `[dev]`, 130.7 s) validated none of its 12 candidates; the default qarr corundum run (121.3 s) entered four systems and ranked the certified R cell first.

- 2026-10-26 issue triage: #1059 is the outside contributor's (mustachefeeling) claim on this WP. It starts after the gate ruling and after their open indexing PRs land, and runs `tests.bethanechol_benchmark` alone before and after. Checked against the tree at c0e32ab29: status ⬜, nothing started.
- **2026-11-28, from the issue triage (issue #1629, WP-1448's follow-ups): two choices with no
  record of their alternatives.** Checked against the tree at `300853e90`. (1)
  `background.diagnostics.GHOST_RATIO_TOL` is still `unaudited`, and B13 above hands it here.
  Its 1.3/1.5/2.0/3.0 sweep is written only in its docstring. When its row is tiered, the
  row's `evidence` carries that sweep. A `*(Chosen: …)*` tag (root CLAUDE.md, WP-1448) may
  then point at the record of that day. (2) `indexing.fom`'s ⟨ΔQ⟩ floor (the median σ(Q),
  `fom.py` ~352-380) is "this package's own" and has no row and no record of what was
  rejected. Settled by Claude 2026-11-28 under WP-1448's rule ("inventing a record for them
  would be the failure this WP describes"): a record and a tag are written when the value is
  next chosen, never reconstructed after the fact.

## Non-goals

- Engine changes, a new engine, the narrowing and prior-counting items parked in ROADMAP
  (1046 § 4).
- `IndexingEvidence` and the two unreached companions: 2006's table rules on them.
- The extinction screen's use of `_run_stage`: 2002.

## Tasks

- [ ] Inventory: 48 codes and 76 constants with raise site, condition, what it grades or
      gates, and the dataset it was measured on (the dossier names most).
- [ ] Tier each per part; de Wolff (1968) M₂₀, Smith & Snyder (1979) F_N and each engine's
      published defaults are tier 2; the rest on evidence. The `quick` preset is a
      default, and its budgets (`QUICK_TOTAL_BUDGET_SECONDS`, `DEFAULT_BUDGET_SECONDS`)
      decide what the shortlist can contain, so they are not answer-invariant: state the
      preset's kind under DESIGN.md § Rules, 1 and tier the budgets like any constant.
      Rule 1's token clause is the case for a bounded first search; the case against is a
      cell the bound leaves off the list.
- [ ] `best_or_none()`: a first-kind pick on a second-kind ranking (the record § A pick
      on top of a ranking). Confirm no default path calls it, and tier its gate as the
      margin that makes the top candidate unanimous.
- [ ] The clash table: grading × gating × the `best_or_none` gate.
- [ ] The batch to the maintainer; rulings dated into the table.
- [ ] Approved demotions; a gate that refused now reports.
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

- **2026-10-18** — created, from the milestone's opening session, split out of the
  readers' WP on the second review's sizing.
