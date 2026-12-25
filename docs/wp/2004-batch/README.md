# WP-2004 batch

What this folder is: WP-2004's task 1, the inventory of what the FitReport decides for its
caller, and task 2's proposed tiers (`rows.json`), and the clash table's counts. The batch to the maintainer
is the WP's later task.

| File | What it is |
|---|---|
| `inventory.json` | One item per gate, action kind, abstention kind, basis kind and Layer-1 template the report emits; per audit-table row the WP owns (the report's constants, codes, suggestion sites and `Refinement.summary` defaults, `optimize.statistics`' report-facing constants, `schemas/results.py`'s and `schemas/suggest.py`'s constants, and the 16 rows WP-2002's batch class B13 handed over); per number the table cannot see (a numeric default of a report function no declared seat holds, a literal compared against inside `report/`, the texture grid); and six orderings. Each item says what it withholds or asserts and what a caller would see without it, with its tier, where it is defined, who reads it, and any open PR that changes it. |
| `judgements.json` | The only hand-written input: the two texts per item, and for an unseen number its role. The script stops on an item with none, on a judgement the tree no longer has, and on a text cut short. |
| `rows.json` | Task 2: a proposed tier, with its source, for each of the 76 constants the inventory found unaudited. `applied` marks the three now in the table. `class` and `route` say where each of the rest goes: the maintainer's batch, Mike, or tier 1 once a named test or count lands. Values are unchanged. |
| `clash_plant.py` | Plants one known fault at a time in the eight `rietx compare` standards, refits without the cure, and keeps every statement of the report: `clash_plant.py <standard> <folder>`. |
| `clash_table.py` | Counts, over those reports, each pair of statements that read one misfit: `clash_table.py <folder>`. |
| `clash_counts.json` | Its output on the tree before the fixes (`46e98e48f`), 760 reports. |
| `collate_inventory.py` | Derives the rest from the tree. Run it with `.venv/bin/python docs/wp/2004-batch/collate_inventory.py`; `--skeleton` prints the item ids. |

The action rows keyed on `StageResult`, `RefinementResult` and `Statistics` record fields are
WP-2002's and already tiered there, so they are not listed (settled by Claude, blind-checked
2026-12-20: the walk's ownership comment governs constants, and the task names its scope).

## The counts, at `8c1a4f237` (2026-12-20)

- **205 items.** 37 are vocabulary with no audit row: 4 gates, 18 action kinds, 3 abstention
  kinds, 5 basis kinds and 7 templates (5 position shapes, 2 width shapes). Every one has an
  emitter in `src/`. The basis kind `mixing` is fitted, printed and counted in the R² and
  condition-number gates, but no trend or action reads it.
- **126 audit rows**: 95 constants (76 at `unaudited`), 12 codes raised in `report/` (4
  `unaudited`), 12 suggestion rows (3 `unaudited`), 5 seated defaults and 2 report-owned action
  rows. `THRESHOLDS_VERSION` is 1.16.
- **36 numbers the table cannot see**: 22 numeric defaults of unseated report functions, 13
  compared literals and the texture ratio grid. By role: 14 thresholds, 7 numerical floors, 5
  counts, 4 listing caps, 3 solver settings and 3 arithmetic. The cap with the widest reach is
  `build_report(top_n=15)`. Layer 1 attributes only the regions it keeps, so it bounds the
  gates, the trends, the maturity fractions and the reindex counts, not only the listing.
- **6 orderings**: two sorts of the actions by confidence (the second, in `_stamped`, makes
  the first decide only ties), the region sort by χ² share, the two-model reading, the flank
  test and the rival fits.

## What a demotion would change

A threshold the report already prints beside its verdict loses little when demoted. These are:
the three gate thresholds quoted in a gate failure's message (`MIN_REGION_R2`,
`MAX_GRAM_CONDITION`, `VALIDITY_RADIUS_FWHM`); the two maturity thresholds quoted in the
abstention reason; every per-region number; the separability ratio; the texture and strain fits'
numbers; the background screen's table; the exchange and soft-mode numbers; and the
observation/parameter band.

A threshold that flips a verdict with no number beside it is withheld silently. These are:
`MIN_REGION_CHI2_RED` (the message gives χ²_red but not 1.5); `MATURITY_MIN_MISFIT_SHARE`;
`IMPURITY_SIGMA` (peaks between 5σ and 8σ are listed but not counted, without a word);
the texture and strain detection floors (`detected=False` carries no reason); the four
`CONTENTS_*` thresholds (the clause is absent); `LEBAIL_GAP_NOTABLE`; the three
`RESOLUTION_LIMITED_*` thresholds (the abstention reads `unreadable` instead); the
coefficient-significance and separability flags; `LAYER0_MATCH_TOL_DEG`; `min_peak_sigma`; the
40° asymmetry cut; the three-region floor of the trend fit; and every confidence cap or fixed
confidence, which shows only as the resulting confidence.

## Findings the inventory turned up

Each was checked at its line on 2026-12-20.

- `optimize.statistics.MAX_SHIFT_CONVERGED` has no reader in `src/`. Its comment said it sets
  the level of a report sentence. The comment and its audit row now say what reads it: the
  tests, which hold the last stage's stop equal to it.
- `report/layer2.py:713-714` and `:1022` name `refine_sample_displacement` among the
  alternatives on every geometry. The geometry-keyed action map keeps displacement to
  Bragg-Brentano, and the parameter is force-fixed elsewhere. Not fixed here: Mike's open PR
  #2248 edits `layer2.py`.
- `report/satellites.py:102-105` says only the satellite match radius reads
  `_FWHM_FALLBACK_DEG`. `strategy/magnetic.py:859-871` reads it too, for magnetic channel
  selection.
- `report/layer1.py:551`: the `len(pts) <= 2` branch is unreachable after the `len(pts) < 3`
  branch at `:542`.
- Unreached defaults: `released_arm`'s `bond_sigma`/`angle_sigma` (both callers pass them;
  0.02 and 2.0 are written three times), `_strain_errors(min_reflections=0)`, and
  `_order_screen`'s defaults with `_ORDER_RANK_TOL`, which only tests reach.
- Values spelled twice: `build_layer0`'s `top_n` and `min_peak_sigma` copy `build_report`'s,
  and `apply.stage_for(max_iter=100)` copies `StageSpec`'s default.
- None of the eight `background.diagnostics` constants B13 handed over cites a paper: two cite a
  NIST BT-1 pattern and six cite three private neutron scans. The background-absorption R² bar
  (0.25, shared by the stage guard and the report) cites rietx's own LaB₆ fixtures.
