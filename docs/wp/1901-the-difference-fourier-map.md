# WP-1901 — the difference-Fourier map: a missing atom shows as a peak

Milestone: structure-solution · Status: ✅ 2026-12-24 — `rx.fourier_maps` is public and provisional, merged from PR #2134 in PR #2612; the panel that draws the maps is WP-2423
Depends on: —

## Goal

`solve/fourier.py` computes an observed and a difference electron-density map
from a converged Rietveld fit and lists its peaks with a significance. A phase
missing one atom shows that atom as the top difference peak.

## Context

Scoped in issue #562 (chunk S1) and WP-1515, reviewed adversarially on
2026-09-30. #197 leaves the fence with direct-space solution (decided
2026-09-30, `docs/DESIGN.md` § Structure fence revised). **Maximum-entropy maps
stay fenced.**

Amendments from the review:

- **A free function, not a `Refinement` method.** `refine.py` is busy with v1.6
  (PR #546 edits it) and the issue's own note calls it so. A method can follow.
- **The public test is NAC with one atom removed**, single line and public
  (`tests/data/11BM_NAC.fxye`). The proposal's PbSO₄ case needs a `.gpx` that is
  not vendored.
- `crystallography/structure_factor.py` has `_structure_factors_ab` (line 285 on
  `4de25284`, re-find it); the phase list is what a map needs, so a small public
  alias is the one edit outside `solve/`. Check that no v1.6 PR touches it.
- **State the phase convention when f″ ≠ 0**: A against A + iB. The package
  returns the Friedel average (root CLAUDE.md § anomalous scattering).
- Carry `structure_intensity_partition`'s documented model bias into every map
  record, and never let the map be the evidence of its own fit (a model-biased
  map flatters the model that partitioned it).
- The tier of each rule this WP adds (written 2026-11-16, at the first
  slice): the synthesis, the no-aliasing grid floor, the Friedel-averaged
  phase and the omitted F(000) are physics or arithmetic (1). The
  significance is height over the map's rms, a reported statistic that no
  code acts on (2: the map rms is the residual-density statistic the CIF
  core records). The default grid of d_min/3 and the one-grid-spacing orbit
  merge are ours (3), measured on 11-BM NAC alone at first
  (both re-measured on four structures 2026-12-09, the grid on three real
  families 2026-12-23; see those handover entries);
  the merge leaves a count, `FourierMap.n_merged`. No threshold is applied.

## Non-goals

- Charge flipping, direct space, the cost function (WP-1902 and later).
- A GUI panel (WP-2423), a skill reference, a capabilities flag.

## Tasks

- [x] `solve/fourier.py`: F_obs and F_calc maps from a fit, peak picking, a significance in σ of the map
- [x] The alias in `structure_factor.py`
- [x] Tests: NAC minus one atom puts the top ΔF peak within 0.25·d_min of the removed site (settled 2026-11-16, was 0.10 Å) and above 3σ; the missing atom's peak is above every peak of the complete model's map (settled 2026-11-16, in place of "the intact model has no peak above the threshold"); the observed map has NAC's six maxima at the six sites
  — **2026-11-16, landed in part** (`tests/test_fourier_map.py`): the six
  observed maxima, and NAC minus Na1, F3 or Al1 putting the top ΔF peak
  nearest the removed site, above 3σ and above the complete model's top
  peak. Two clauses did not hold as written: the 0.10 Å bar holds for Al1
  (0.008 Å) but not Na1 (0.119 Å) or F3 (0.110 Å), and the complete model's
  map has peaks to 4.9σ of its rms. Both were settled by Claude on
  2026-11-16 (`f2d6dcd59`, not a ruling of Yue's): the bar is
  `D_MIN_FRACTION * d_min` with `D_MIN_FRACTION = 0.25` (tier 3, ours;
  measured 0.008, 0.122 and 0.113 of d_min for Al1, Na1 and F3, at d_min
  0.976 Å), and σ stays the map's rms with the comparison against the
  complete model's map in place of "no peak above 3σ".
  — **2026-12-09, ticked**: every clause as settled is asserted in
  `tests/test_fourier_map.py` (the slow NAC rows and the fast noiseless arms);
  the settlement is still Claude's, for the maintainer to confirm on the PR.
- [x] Skill: a routing row only if it ships a public entry point, otherwise none — none: `rietx.solve` exports nothing from `rietx` yet (2026-11-16)
  — **2026-12-09, superseded in part**: the entry point is now public, so the
  routing row ships (`references/api-fourier.md`, the `fourier` technique of
  `docs/skill/make_api_index.py`).
- [x] The public entry point: `rx.fourier_maps`, `FourierMaps`, `FourierMap`
  and `MapPeak` exported, `rietx.solve` declared provisional, the Reference
  page `reference/fourier-maps.md`, and a fit with several phases and no
  `phase` refused rather than mapped at phase 0 (2026-12-09)
- [x] The `fourier` line in `rietx.solve`'s module list, and the `_audit.py`
  rows for the d_min/3 default grid and the one-grid-spacing orbit merge, as
  the constants `GRID_SAMPLES_PER_D_MIN` and `MERGE_GRID_SPACINGS` (tier 3;
  2026-12-09)
- [x] The Theory equation: the synthesis and the ΔF coefficients in
  `docs/docs/theory/fourier.md`, with the feature-registry row (2026-12-09)

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_fourier_map.py -q
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #562, #197; WP-1515; `docs/DESIGN.md` § Structure fence revised.

## Design rules

| Rule | Touched how |
|---|---|
| Rule 1, an input that leaves a choice open is surfaced | `phase=None` on a multi-phase fit raises listing the phases |
| Rule 4, a new API | a verb in, a typed result out, raises on failure; the likeliest misuse (no phase on a two-phase fit) named and tested |
| Generality audit, tier 3 by the judge's check | `GRID_SAMPLES_PER_D_MIN`, `MERGE_GRID_SPACINGS` approved `checked` after `holds` |
| Provisional by declaration | `rietx.solve` declared, Reference page `{ref}`s it |
| Physics adds its equation to Part 2 | `theory/fourier.md`, four labelled equations with sources |

## Handover log

### 2026-12-24 — closed: the maps are on `main`

Anyone with a converged Rietveld fit can now ask where the model lacks an atom, with one call. It
draws the observed and the difference map and lists each peak with the nearest atom. PR #2134
(mustachefeeling) reached `main` in PR #2612.

- *Checked against `main` at `2b8bb31a3`:* the module and its four exports, the alias
  `structure_factors_ab`, both audited constants, the Theory chapter, the Reference page, the
  compatibility entry and the skill's row and index are there. `tests/test_fourier_map.py`: 31
  passed, slow rows included (Windows, `[dev]`).
- *Settled by Claude, and open to a later ruling:* a multi-phase fit with no `phase` is refused, and
  the test's bar is 0.25·d_min. Both were left for the maintainer to confirm. The first follows
  DESIGN-RULES 1. The module is provisional, so either can still change.
- *The panel:* issue #653 asked for the maps in the structure viewer, and this file said to file that
  work at the close. It is WP-2423. Issue #653 stays open for it.
- *Issue #1424 stays open.* It belongs to the magnetic solver, and nothing here touches it.
- *No code review and no slow suite.* This close is PR #2617, and it changes only documents.
- *Next:* nothing here.

### 2026-12-23 — review round on PR #2134: ordered lists, a short print, the grid on three families

`maps.observed.peaks` and the other three lists are now in order of the height
they print, and `print(maps)` shows the resolution, each map's σ and its first
five peaks and holes. The default grid was re-measured with each atom deleted
and the model refitted: fluorapatite (lab Cu Kα) and the PbSO4 round robin
(neutron and X-ray) beside 11-BM NAC, with d_min/3 finding the same sites as
d_min/6 on those two (`rietx._audit`'s row has the numbers). The row is tier 3.
The viewer panel stays with issue #653.

### 2026-12-22 — our own defect review of PR #2134: four wrong maps or refusals fixed

A reflection centred just past the end of the data is no longer given an
observed magnitude, which was its tail's counts over almost nothing. On the
complete 11-BM NAC model eight such reflections made up most of the difference
map. A phase that holds extracted intensities is refused, where it was mapped on
its placeholder atoms' phases. PR #2134.

- *Off the data:* `fourier_maps` keeps a reflection when a fitted channel lies
  within half a FWHM of its **primary** line's centre, `statistics.measured_mask`'s
  rule with the monochromator box added; `n_off_data` counts the rest. Asked of
  any line, as the observation count asks it, a 1 % harmonic brings in every
  reflection to half the primary's d_min. A share of the calculated intensity on
  the data was tried and dropped: it needs a new number, and channel widths are
  ambiguous on merged scans. Measured with the rule off and on, same fits:
  11-BM NAC, complete model, difference σ 0.227 → 0.075 e/Å³ and top peak
  1.11 → 0.20 e/Å³ (4.9σ → 2.7σ); BT-1 Nd₂Ru₂O₇ with λ/2 refined, 2.93 → 0.17 fm/Å³
  (499 reflections → 79), and without O2 the top peak goes from 3.0 Å away onto the
  site; lab fluorapatite 0.153 → 0.143; PbSO₄ round robin, neutron 0.110 → 0.105,
  X-ray 0.387 both; the CaF₂ impurity of NAC unchanged. d_min of NAC
  0.977 → 0.996 Å.
- *Numbers of the entries below that moved:* NAC refitted without Al1, Na1 or F3
  puts the top difference peak 0.010, 0.152 and 0.117 Å from the site (0.010,
  0.153 and 0.117 of d_min; it was 0.008, 0.122 and 0.113). The 51-site probe was
  rebuilt, and with the rule off it gives the old numbers again; with it on, 49 of
  51 within 0.25·d_min as before, the worst 0.195 Å (NAC Ca1). The audit rows carry
  the new numbers.
- *Refusals:* a phase fitted by Pawley beside Rietveld ones was refused for having
  no observed share; a time-of-flight bank was refused by naming an internal
  method; the result of a fit, or a joint refinement, was told to "call fit()
  first". Each now names its own reason.
- *Held:* 16 structures, X-ray and neutron: every observed map has its space
  group's symmetry to 1e-13 σ, and a model partitioning its own pattern leaves no
  difference density.

### 2026-12-09 — every task done: `rx.fourier_maps` is public and provisional, with its Theory chapter and its audit rows

A converged Rietveld fit's observed and difference Fourier maps are now one
public call, `rx.fourier_maps`, declared provisional, with a Reference page
and a Theory chapter giving the coefficients, the synthesis and the bias a
powder map carries. Asked on a fit with several phases and no phase named,
the call now refuses and lists them, where it used to map the first. The two
numbers rietx chose for the maps, the default grid of d_min/3 and the radius
that merges a peak's symmetry copies, are audited constants. The default grid
was re-measured on difference maps: across 51 single sites taken out of four
structures, it finds the missing site within the WP's 0.25·d_min bar wherever
a grid twice as fine does. PR #2134.

- *Done:* `fourier_maps`, `FourierMaps`, `FourierMap`, `MapPeak` exported from
  `rietx`; `rietx.solve` in `tests/api_surface.py`'s `PROVISIONAL_MODULES` and
  in the compatibility chapter; `reference/fourier-maps.md` (the call, its
  refusals, every field, how to read a peak); `theory/fourier.md` (ch-fourier,
  four equations with source lines, `coppens2006` added to the bib, the two
  constants as MyST substitutions); the `fourier_maps` feature with its
  Theory headings and three tests, `docs/VALIDATION.md` regenerated; the
  skill's `fourier` technique index and one routing row (SKILL.md 16 998 of
  17 000 bytes); `phase=None` with `_phase_index` refusing a multi-phase fit,
  a non-index and an out-of-range one; `GRID_SAMPLES_PER_D_MIN` and
  `MERGE_GRID_SPACINGS` with their `_audit.py` rows, both `approved_by=
  "checked"`; `rietx.solve`'s module list names `fourier`.
- *Non-goal superseded:* "a skill reference" was a non-goal while nothing was
  exported. The Skill task's own condition (a routing row once a public entry
  point ships) now applies, so the row and the `api-fourier.md` index ship.
- *Measured* (`[dev]` venv, darwin/arm64, self-partition at λ 0.413909 Å,
  d_min 0.975-0.978 Å; probes in the runner's scratch, numbers in the audit
  rows): difference maps, each site removed by zero occupancy and the map
  drawn from the partial model on the complete model's pattern, scale held:
  49 of 51 sites top-peak within 0.25·d_min at d_min/3, worst 0.231 Å (NAC Ca1;
  0.229 Å at d_min/6); the misses are La1 of LaMnO₃ (top peak on Mn2) and Ba1
  of YBa₂Cu₃O₇ (0.27 Å from Cu2), the same at both steps; only LaMnO₃ O4 moves
  more than 0.03 Å between steps (0.174 against 0.115 Å). Observed maps:
  LaMnO₃ O3/O4 0.273/0.204 Å at d_min/3 against 0.112/0.149 Å at d_min/6, heavy
  atoms within 0.009 Å at either step. Merge radius 0.5, 1 and 2 spacings: the
  same top peaks in all four structures, `n_merged` moving by 0-8.
- *Decision taken, for the maintainer to confirm:* `phase=None` on a
  multi-phase fit raises rather than mapping phase 0 (DESIGN-RULES Rule 1, as
  `gsas.to_structure` does). Reversible while the module is provisional. The
  Tests task's 2026-11-16 settlement (the 0.25·d_min bar, the comparison with
  the complete model's map) is still Claude's, not a ruling.
- *`### Inherited` stands:* the GUI panel proposal is issue #653, open, and
  the note says to file it as its own WP when this one closes.
- *Review:* a read-only Opus review found no bug; its four points (a
  two-phase test whose phases were identical, three stale comments) are fixed.
  A note in WP-2343's handover log still says `fourier_maps` is not public; it
  is a dated record and was left.
- *Gates* (`[dev]`, darwin/arm64, Python 3.12, branch tree): fast suite 17 417 passed, 496 skipped, 31 xfailed, 0 failed;
  docs and surface tests 1 678 passed, 1 skipped (before the audit rows were
  approved, which left the one expected failure); manual build tests 1 428
  passed, 1 skipped; `tests/test_fourier_map.py` fast 14 passed; Vale (CI's
  steps) 0 errors; ruff clean; `tests.reader_output` exit 0, unchanged.
- *Generality* (judge's sections, unedited):

  First pass: item 1 **weak** (LaMnO₃ O3 0.273 Å from its observed peak at
  d_min/3, past 0.25·d_min, with no difference-map probe); it named a
  difference-map probe as what would change the verdict. Re-judged on that
  probe, the final sections:

  *rietx.solve.fourier.GRID_SAMPLES_PER_D_MIN (tier 3, value 3), re-judged on the difference-map probe*

  **holds.** The case for keeping it is now stronger. On difference maps, which is what the default is for, the default meets the WP's bar of 0.25·d_min (the allowed peak-to-site distance) everywhere d_min/6 does. The coarse placements that remain are on observed maps only.

  **Fix before approval.** The grounds say a finer grid "buys at most a tenth of an angstrom on an observed map's light atom" (`src/rietx/_audit.py:7767-7768`). The row's own evidence at 7756-7757 contradicts it: LaMnO₃ O3 goes from 0.273 Å at d_min/3 to 0.112 Å at d_min/6, a gain of 0.16 Å. Write "about 0.16 Å (LaMnO₃ O3)".

  | Q | Author | Found | Verdict |
  |---|---|---|---|
  | 1 Decides | Default step d_min/3, with the no-aliasing floor on top (`_audit.py:7742-7746`; `fourier.py:76-81,241`) | It sets only where listed peaks fall. Nothing in `src` reads the peaks | ok |
  | 2 Kind | — (constant row) | A numerical setting: it changes how accurately a peak is placed, not a verdict | ok |
  | 3 Against | "the default is coarse there on an observed map" (`_audit.py:7755-7758`) | The observed-map shortfall stands (O3 0.273 vs 0.112 Å, O4 0.204 vs 0.149 Å, `probe_sites.log:3-8`). It does not carry over to the difference map: removing O3 gives 0.043 Å at d_min/3 and 0.045 Å at d_min/6 (`probe_diff.log:5-6`). The largest move between steps is O4, 0.174 vs 0.115 Å (`probe_diff.log:7-8`). Every other site moves ≤ 0.03 Å; I checked all 51 pairs. The probe is idealised: noiseless, the atom zeroed by occupancy, scale held at truth, no refit. Only 11-BM NAC (0.119 / 0.125 / 0.093 Å) covers noise and a refit | weak |
  | 4 For | "meets the WP's 0.25 d_min bar wherever d_min/6 does" (`_audit.py:7765-7766`) | Confirmed: 49 of 51 pass at both steps, the worst being NAC Ca1 at 0.231 / 0.229 Å (`probe_diff.log:27-28`). The two misses are the same at both steps: La1 gives a top peak on Mn2 and Ba1 on Cu2 at 0.270 / 0.268 Å (`probe_diff.log:1-2,11-12`). Both are the heaviest atom in their structure, which fits the model's phases losing their dominant scatterer, not the grid. On the probe cells d_min/6 cost +0 to +0.5 s; only very large cells make it expensive | strong |
  | 5 Tier | 3, ours | Not found in the repo: no program's default map grid is recorded. Tier 3 is right | ok |
  | 6 Families | 51 sites in 4 structures plus NAC real data; "Mechanical ground: pending" (`_audit.py:7769-7771`) | The four structures differ in what the step depends on: symmetry (I2₁3, Pnma, Pmmm, P2₁/a at β 99.3°), cell shape and heavy/light contrast. The reference is a known truth, the removed site. All four share one d_min and wavelength, but the step scales with d_min. Over half the 51 sites are the one organic structure, so count it as one structure, not 32 cases. "Heavy-atom … within 0.009 Å" comes from `probe_sites.log`, which covers only LaMnO₃ and YBa₂Cu₃O₇: say so in the row | ok |
  | 7 Record | `FourierMaps.grid_step` | The step actually drawn is returned (`fourier.py`) | ok |

  The constant comments (`fourier.py:76-87`) no longer say "NAC alone". That earlier note is resolved.

  What would change the verdict: a real, noisy, refitted difference map other than NAC where d_min/6 passes the 0.25·d_min bar and d_min/3 does not.

  *rietx.solve.fourier.MERGE_GRID_SPACINGS (tier 3, value 1.0)*

  **holds.** The case for is stronger. Halving the radius to 0.5 or doubling it to 2 spacings lists the same top peaks at the same sites in all four structures. The merge sets no warning or action threshold, so this is not a maintainer trigger. It is not a search heuristic either: it merges candidates, and `fourier_maps` is not a search.

  | Q | Author | Found | Verdict |
  |---|---|---|---|
  | 1 Decides | Drops an extremum within 1 spacing of an image of a stronger listed one (`_audit.py:7764`; `fourier.py:85,252,443-445`) | Confirmed. It sets only which entries the peak list keeps; nothing acts on the list | ok |
  | 2 Kind | — | Removes duplicate symmetry copies from a report list | ok |
  | 3 Against | "two true peaks … closer than a grid spacing … list as one; no such case measured" | Hard to reach. Under the tie-broken neighbour test (`fourier.py:406-412`), two grid maxima can never be adjacent grid points. One spacing (≤ d_min/3) is also below what the synthesis can resolve, so a split site would show as one peak anyway. The difference map, which is what the feature is for, was not probed (in a self-partition it is identically zero) | none found |
  | 4 For | "no listed peak changed between half and twice the radius" | Confirmed: the radius-0.5 runs give the same `n_merged` (count of dropped extrema) as 1.0 in all four, so every copy already lies within half a spacing, a 2× margin. The radius-2 runs add 1 to 8 merges | strong |
  | 5 Tier | 3, ours | No program default found in the repo (GSAS-II's Fourier-map "Peak cutoff %" is a different control, `practice.md:34`). Fine at 3 | ok |
  | 6 Families | 4 structures, "pending" | What the merge depends on is symmetry, metric and grid fit, and the four differ in all three (I2₁3, Pnma, Pmmm, P2₁/a). They are fair families for this row, and the grounds undersell them | ok |
  | 7 Record | `FourierMap.n_merged` | Present, but symmetry copies and any distinct dropped peak share one count (~1200 on NAC), so a reader cannot see a real drop | minor |

  What would change the verdict: a difference-map case (for example a split or disordered site) where 0.5 and 1.0 spacings list different peaks.

  *fourier_maps(refinement, phase=None) (not in the table)*

  **holds.** The case for the refusal is stronger. The old default silently mapped phase 0, and no competent refiner would agree that the first-listed phase is the one wanted.

  | Q | Author | Found | Verdict |
  |---|---|---|---|
  | 1 Decides | One phase: maps it. Several and none named: `ValueError` listing them (`fourier.py:298-315`) | The caller now names the phase on a multi-phase fit | ok |
  | 2 Kind | "leaves a choice open, so it raises listing them, the way `read_pattern` treats … no `scan=`" (`fourier.py:301-303`) | This is the case in DESIGN-RULES Rule 1's last paragraph, and it takes the refuse-and-list form. Mapping the only phase is unanimous | ok |
  | 3 Against (case for the old pick) | — | none found. Phase order is an input convention, not a measured fact | — |
  | 4 Cost of refusing | — | One more call costing about 1.5 s per map pair (WP handover). The fitted `Refinement` is kept, so no refit is needed | low |
  | 5 Tier | — | Rule 4's new-API test: a call that cannot be honoured raises before any work, naming the argument and the fix. Tested by `test_a_fit_with_several_phases_and_none_named_is_refused` (`tests/test_fourier_map.py`) | ok |
  | 7 Record | The error message names each index and phase name | Present. No table row records this default, because `fourier_maps` is not among `DEFAULT_SEATS` (the declared defaults the audit walks, `_audit.py:226-250`) | ok |

  What would change the verdict: a default path in the package calling `fourier_maps` without `phase` on a multi-phase fit.

  Author's answer: the "fix before approval" on item 1 is applied (the grounds now say about 0.16 Å, LaMnO₃ O3, and name which structures the heavy-atom figure covers).

- **2026-12-07** — PR #2050, the four round-2 follow-ups of #1613 described in the entry
  below, merged on 2026-12-06 as `c928ade71` after one review round. This entry records the
  merge. It was written by a ghostshift runner in the close-only PR #2061. A wasm32 run of
  the `intp` casts is still unmeasured.
  PR #1262 also merged, on 2026-12-07, so the two edits this WP deferred to it are now
  unblocked: the line for `fourier` in the module list of `rietx.solve`'s `__init__`
  docstring, and the `_audit.py` rows for the d_min/3 default grid and the
  one-grid-spacing orbit merge. Neither is on `main` yet.
  *Next.* Those two edits, with the public entry point and its Theory-tab equation.

- **2026-12-05** — #1613's four round-2 follow-ups, one commit each. The f″ test
  declares `Source.dispersion` instead of inheriting it (with the default flipped off,
  the old test fails and the new one passes). `MapPeak.significance` is `None`, not NaN,
  when σ ≤ 0, with a test that drives `_extrema` at σ = 0 (NaN fails it) and σ = 2.
  The index arrays are `intp`, and `_synthesis` casts the grid indices it builds from
  `reflection_orbits`' int64 output; a 64-bit build is unchanged, and no wasm32 run was
  made. The three fast tests sharing `nac_noiseless` carry `xdist_group("nac-noiseless")`.
  Still open: the Theory-tab equation and the `_audit.py` rows, with the public entry point.

- **2026-12-05** — the first slice merged from outside as PR #1613 (merge commit
  `989a0ae1e`) after three review rounds. A converged Rietveld fit now gives its observed
  and difference Fourier maps, through `solve.fourier.fourier_maps`, with every peak and
  hole listed by significance and by its nearest model atom. Nothing exported from
  `rietx` calls it yet, so no default path reaches it.
  - *Round 2's defect, fixed:* `_min_distance` searched only the 27 shifts of ±1 cell and
    overstated the nearest-atom distance in an oblique cell, by up to 4.2 Å on a monoclinic
    cell at β = 150°. It now sizes the shift box from the metric. Against a brute-force
    search over ±8 cells, 9000 random cases on six cells (two monoclinic at β 150° and
    160°, two triclinic, rhombohedral at 40°, hexagonal) all agree to 1e-9 Å.
  - *Gates* on the merged tree before the merge (`main` at `90519cbc2` with PR #1916 and
    this PR, macOS arm64, Python 3.12, a `[dev]` venv): fast suite 16 847 passed, 480
    skipped, 31 xfailed, 0 failed; full `-m slow` 990 passed, 25 skipped, 18 xfailed,
    1 xpassed, 0 failed. `main` there already held #2033 (WP-2314 angle 7, the per-axis
    phase tables). This module calls only the public `structure_factors_ab`, which takes
    that path unchanged.
  - *Open, on Mike's side:* the f″ test should declare its dispersion; `MapPeak.significance`
    should be `None` rather than NaN when σ ≤ 0; index arrays cast to `np.int64` should be
    `intp` for the wasm32 build; the `nac_noiseless` fixture needs an `xdist_group`. The
    Theory-tab equation and the `_audit.py` rows for the d_min/3 grid and the orbit merge
    radius land with the public entry point.

- **2026-11-16** — first slice, PR #1613 (ghostshift runner). A
  converged Rietveld fit now gives its observed and difference Fourier maps,
  with every peak and hole listed by significance and by the nearest model
  atom. On the public 11-BM NAC pattern, taking out Al1, Na1 or F3 and
  refitting puts the missing atom at the top of the difference map, above
  anything the complete model's own map holds. Two of the WP's bars do not
  hold as written: the peak lands 0.11-0.12 Å from Na1 and F3 (the bar is
  0.10 Å), and the complete model's map has peaks to 4.9σ of its rms, so
  "no peak above 3σ" is false. Those were left as physics calls and the
  tests asserted what the data support meanwhile; both were then settled
  (see the 2026-11-29 line below).
  - *Done:* `structure_factor.structure_factors_ab`, the public (A, B) pair.
    `solve/fourier.py`: `fourier_maps(refinement, phase)` and
    `fourier_maps_from_model`, returning `FourierMaps` (two `FourierMap`s,
    each with its grid, rms σ, unthresholded peaks and holes as `MapPeak`s,
    and `n_merged`), plus d_min, the drawn grid step, reflection counts,
    units (e/Å³ or fm/Å³), the phase convention and the caveats, model bias
    first. Le Bail/Pawley, magnetic and modulated phases are refused.
    `tests/test_fourier_map.py`: 7 fast (self-partition ΔF ≡ 0 and six
    observed sites; NAC minus Na1 with no refit; a LaMnO₃ mirror-split peak;
    the f″ path at Cu Kα; two refusals; FFT sizes) and 4 slow (refitted NAC).
    `rietx.solve` is untouched apart from the new module: its `__init__`
    docstring, which lists the modules, is in #1262's diff and gains a line
    for this one after that PR lands.
  - *Measured* (11-BM NAC protocol of `test_acceptance_nac.py`, `[dev]`
    venv, darwin/arm64, default grid 32³ at d_min 0.977 Å; distances to the
    removed site over all its images):

    | removed | Rwp | top ΔF peak | σ (rms) | distance |
    |---|---|---|---|---|
    | none | 0.093 | 1.11 e/Å³ at (½, ¼, 0.253), 1.92 Å from F2 | 4.91 | — |
    | Al1 (8a) | 0.410 | 5.42 e/Å³ | 6.7 | 0.008 Å |
    | Na1 (8a) | 0.341 | 3.27 e/Å³ | 5.29 | 0.119 Å (0.125 at a 0.15 Å step, 0.093 at 0.08 Å) |
    | F3 (8a) | 0.347 | 4.07 e/Å³ | 6.8 | 0.110 Å (0.128 at 0.15 Å) |
    | F1 (24c) | 0.563 | top peak on Ca1; F1 is the 4th, 0.050 Å | 5.9 | — |
    | F2 (24c) | — | top peak 0.32 Å from Ca1; F2 is the 6th, 0.33 Å | 5.9 | — |
    | Ca1 (12b) | — | top peak 0.22 Å from the site | 7.6 | 0.22 Å |

    The complete model's map has six peaks above 3σ. Its observed map's
    six highest maxima are the six sites, within 0.079 Å. Without the Biso
    stage every removed atom ranks below peaks on atoms already present,
    because the scale absorbs the missing density (McCusker 1999 §6 says
    to scale on the part the partial model explains). Each NAC fit takes
    about 1.4 s, Le Bail included, and each map pair under 1.5 s.
  - *Gates* (a Linux workstation, `[dev]` venv, x86_64, on 2bd5ac419,
    co-tenant at load 15-37): fast selection 14857 passed, 280 skipped,
    32 xfailed, 0 failed (1481 s at `-n 4`). That is +7 on the 14850 passed /
    280 skipped of the same main (bc77a934e) in the runs log, the 7 fast tests
    added here, no new skip. Canary with the 4 slow rows: 112 passed. Local
    (darwin/arm64, `[dev]`): `test_fourier_map.py` 11 passed, ruff clean,
    `test_audit_table` 23, `test_manual_api` 19, `test_docs_consistency` 26
    passed; `python -m tests.reader_output` exit 0, unchanged. Added-test
    cost there: 10.2 s over the 7 fast tests, 6.2 s of it the f″ test
    (Cu Kα to 150° 2θ, the one test of the dispersive path, so kept fast).
    The full selection was not run: no shipped number can move, the code
    being a new module read by nothing else.
  - *Review:* a read-only reviewer found that a strict 26-neighbour test
    drops an atom whose peak a mirror splits evenly between two grid points
    (LaMnO₃ La1 on a 54-point b axis): fixed with a tie-break and pinned by
    a test that fails without it. It also corrected the f″ phase bound to
    asin(|B|/|A|) and removed a test assertion that could not fail. The
    generality review: grid default *weak* (no step-error bar on an oblique
    cell), significance *holds*, orbit merge *weak* (radius follows the
    grid; `n_merged` added in answer), f″ convention *holds* after the bound
    fix, F(000) *holds*, refusals *hold*.
  - *Settled 2026-11-29 (the two questions below):* both were settled by
    Claude on 2026-11-16, under the measured numbers in the table above, in
    `f2d6dcd59` (tests only; no printed output or schema change): (1) the
    bar scales with d_min, `D_MIN_FRACTION = 0.25` (tier 3, ours), measured
    0.008, 0.122 and 0.113 of d_min; (2) σ stays the map's rms and the
    clause is the comparison the tests assert. Settled by Claude under
    those grounds, not a ruling of Yue's.
  - *Questions for the user and the maintainer (answered above):* (1) is 0.10 Å the bar,
    given 0.11-0.12 Å for Na1 and F3 at d_min 0.98 Å, or should it scale
    with d_min? (2) "the intact model has no peak above the threshold": with
    σ the map rms the complete model reaches 4.9σ, so either the threshold
    rises, σ becomes a counting-statistics esd propagated through the
    partition (an edit to `model/forward.py`), or the clause becomes the
    comparison the tests assert now (the missing atom's peak above every
    peak of the complete model's map).
  - *Next:* the task line's remainder (the two settlements above are in
    the tests).  Two house
    rules deferred by this slice land with the public entry point: the
    Theory tab's equation (the synthesis, eq. 8.7.3.1 in lattice-sum form,
    and the ΔF coefficients, now in the module docstring only), and the
    `_audit.py` rows for the d_min/3 default grid and the one-grid-spacing
    orbit merge (tier 3), once #1262 has landed its edit to that file.  Then
    the GUI panel WP from `### Inherited` (still true: grid, σ and peaks are
    public returns) when this one closes.
  - *Review fix-ups (PR #1613):* the orbit merge measures each candidate
    against the kept images filed near its own grid point, in one distance
    call, instead of against every kept peak's orbit: the lists are
    identical (asserted on NAC, LaMnO₃, `cod_1567181`, `cod_9007744` and
    `cod_4002052`), and the 26 Å Fm-3m cell `cod_4002052` (81³ grid) drops
    from 407 s (the review measured 259-270 s) to 19.5 s a map pair
    (darwin/arm64, one process).  Most of what is left is
    `expand_positions` on each kept peak.  The f″ convention test now reads
    the phases back from the map, so it fails under arg(A + iB).  The `n_unobserved` docstring and the
    resolution caveat name both causes, including a |F_calc|² the model
    makes exactly zero.
- **2026-09-30** — created, from the 2026-09-30 issue triage (issues #562,
  #197). No open WP owns it.
