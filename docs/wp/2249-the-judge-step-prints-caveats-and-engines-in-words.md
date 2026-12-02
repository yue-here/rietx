# WP-2249 — the Judge step prints caveats and engines in words, from `rietx.help`

Milestone: gui-overhaul · Status: 🔄 2026-12-02 — claimed by the ghostshift runner gui-judge-words
Depends on: —
Priority: P3 2026-12-02 — a view over what the fit already knows: the code words are readable to an expert, and the manual's table translates them

## Goal

The Judge step of the peaks-and-indexing workflow at `/next` prints a candidate's caveats and the
engines that found it in written words ("figures of merit disagree", "trial and error"), where it
prints the code's names today ("fom panel disagrees", "trial_error"). The words live in
`rietx.help`, in two new arms the GUI reads from `GET /api/help`.

## Context

WP-2240 built the workflow and left this as item 2 of its look (its § Handover log, sixth
session): "The build shows the code's words … The prototype has written words … Written words
need a `rietx.help` arm, since names are described there and nowhere else." The milestone record
keeps the line in `docs/milestones/gui-overhaul.md` § Owed to the port. No open WP owns it, so
this one is filed. WP-2329 (absent lines as tick indices) is the nearest open WP, and it owns a
different seam.

Measured on `origin/main` c7fc24447 at 1440 × 900, by real clicks at `/next` on the synthetic
LaB₆ pattern the GUI browser tests use, cubic only. The Judge step printed "fom panel reduced"
under Grade, "dichotomy, svd, trial_error" under Found by, and "Grade medium: fom panel reduced"
beside Adopt. The Index step's engine toggles read `dichotomy`, `svd` and `trial_error`, the same
class one step earlier.

**The words.** The design prototype words all fourteen caveats (`IndexCaveat` in
`schemas/indexing.py`) and all three registered engines. Each is taken as written, with three
exceptions, each awaiting Yue's look. The prototype gives `indexed_fraction_low` and
`indexed_lines_low` the same words, "explains too few lines". The first refutes a cell and the
second only caps its grade, so one wording would hide which of the two fired. The prototype's two
"Le Bail" words name a mode, and the check is a Pawley fit by default since WP-2011. The Judge
step heads the section with the mode the check ran in ("Pawley check"), so a caveat saying "Le
Bail" under it contradicts the heading. The candidates say "whole-pattern" instead.

| Name | Words | Source |
|---|---|---|
| `engines_disagree` | engines disagree | prototype |
| `geometric_ambiguity` | another cell fits as well | prototype |
| `fom_panel_disagrees` | figures of merit disagree | prototype |
| `fom_panel_reduced` | too few lines for the usual figures | prototype |
| `not_validated` | not checked by a whole-pattern fit | **candidate, awaiting Yue's look**: the prototype's "Le Bail" made mode-neutral, since the check is a Pawley fit by default (WP-2011) |
| `validation_failed` | whole-pattern check failed | **candidate, awaiting Yue's look**: the prototype's "Le Bail" made mode-neutral, since the check is a Pawley fit by default (WP-2011) |
| `predicted_but_absent` | predicts lines the data lack | prototype |
| `indexed_fraction_low` | explains too little intensity | **candidate, awaiting Yue's look** |
| `indexed_lines_low` | explains too few lines | prototype |
| `search_incomplete` | search stopped early | prototype |
| `shift_allowance_assumed` | zero shift assumed | prototype |
| `bravais_ambiguous` | lattice symmetry unclear | prototype |
| `volume_unphysical` | volume the data cannot support | prototype |
| `supercell_refuted` | a smaller cell explains it | prototype |
| `dichotomy` | dichotomy | prototype |
| `svd` | SVD | prototype |
| `trial_error` | trial and error | prototype |

**Where the words live.** `rietx.help` is the one home for what a name is (root CLAUDE.md
§ Conventions). Each arm is crossed against its live vocabulary both ways by `tests/test_help.py`,
and `GET /api/help` serves the whole registry, so no new route is needed. The precedent is
WP-2240's `cell_relations` arm. The words go in `HelpEntry.label`, the field for "the short words
a chip carries where the name itself would not read". `gui/src/lib/help.ts`'s `labelFor` draws
it and falls back to the name. The label test holds chip labels to three words. The caveat words
run to seven, so the caveat arm takes its own word cap. The engine arm projects the engine
registry's own descriptions (`indexing.engines.engine_descriptions`), as `plan_help` projects
`PLAN_INFO`, so no description is written twice.

**Files.** `src/rietx/help.py`, `tests/test_help.py`, `docs/reference_pages.py` (the generated
reference page), `docs/docs/reference/settings.md` (prints the registry's arm list),
`gui/src/lib/help.ts`, `tests/test_gui_help.py` and its corpus `tests/data/gui/help_keys.json`,
`gui/src/next/Candidates.svelte`, the committed dist, and the Judge browser test in
`tests/test_gui_layout_browser.py`.

**Tier.** No flag, threshold or automatic action is added. The words are presentation.

## Non-goals

- Layout or styling. The words replace text in place. A caveat that opens its explanation on a
  click, as the prototype's hover title did, is an affordance change for Yue's look.
- Today's Peaks panel (`gui/src/panels/Peaks.svelte`) prints the same names as chips. It retires
  when the rebuild swaps in, and its chips are capped at three words, which the caveat words
  exceed.
- The printed `str(IndexingResult)` and the diagnostics keep the names: a reader there holds the
  API, where the name is the handle.

## Tasks

- [x] 1. `rietx.help` gains `indexing_caveats` (one entry per `IndexCaveat`, with the words as
  `label`, the manual's confidence-gate table as `description`) and `indexing_engines` (projected
  from the engine registry). Both reach `help_registry()`, the generated reference page and the
  GUI's corpus keys, and `tests/test_help.py` crosses each against its vocabulary both ways.
- [x] 2. `next/Candidates.svelte` prints the labels: the caveat list under Grade, the grade line
  beside Adopt, Found by, and the Index step's engine toggles. The dist is rebuilt.
- [x] 3. The Judge browser test asserts the words, and the indexing GUI browser tests pass locally.
- [x] Skill: none. An agent reads `confidence_caveats` and `found_by` as names through the API,
  and the reference row it needs is already the manual's table.

## Acceptance

The Judge step prints no underscore and no caveat name on the synthetic LaB₆ run, by real clicks.

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_help.py tests/test_gui_help.py
.venv/bin/python -m pytest -n 2 --dist loadgroup tests/test_gui_layout_browser.py -k judge
npm --prefix gui test && npm --prefix gui run check
```

## References

The design prototype's caveat and engine words (the GUI workshop, round 11). The confidence gate's
table, `docs/docs/reference/indexing.md` § The confidence gate.

## Handover log

- **2026-12-02** — created. No open WP owns the words: WP-2240 is closed with the item in its
  look, and the milestone record's § Owed to the port names no WP for it. The premise was checked
  by real clicks at `/next` on c7fc24447 (§ Context).
