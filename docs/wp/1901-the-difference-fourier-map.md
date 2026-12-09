# WP-1901 — the difference-Fourier map: a missing atom shows as a peak

Milestone: structure-solution · Status: 🔄 2026-12-09 — claimed by @mustachefeeling (ghostshift runner): the public entry point, its Theory equation and its audit rows
Depends on: —
Priority: P3 2026-09-30 — a view over what a converged fit already knows, and the first user-visible rung of the structure-solution milestone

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
  merge are ours (3), measured on 11-BM NAC alone and untested beyond it;
  the merge leaves a count, `FourierMap.n_merged`. No threshold is applied.

### Inherited

- **2026-10-02, from the issue triage (issue #653): the GUI panel this WP
  fences out has a written proposal.** It draws the maps this WP computes in
  the structure viewer and in `render_structure`: ΔF isosurfaces at ±nσ with
  a slider in σ units, the peak list as linked markers, a slice plane, the
  structure's own extent rules, and the map's caveats on screen (model bias,
  d_min and completeness, negative nuclear density being real for negative-b
  species). The package computes the mesh and the browser draws triangles,
  per WP-1015's rule; mesh against a ~1 MB 64³ grid is to be measured. It is
  **not this WP's scope**, and nothing here changes. It reaches this WP in one
  place: the map's grid, σ and peak list are the inputs the panel would read,
  so keep them a public return rather than a private intermediate. File the
  panel as its own WP when this one closes, from #653's text.

## Non-goals

- Charge flipping, direct space, the cost function (WP-1902 and later).
- A GUI panel, a skill reference, a capabilities flag.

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
- [ ] The Theory equation: the synthesis and the ΔF coefficients in
  `docs/docs/theory/fourier.md`, with the feature-registry row

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_fourier_map.py -q
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #562, #197; WP-1515; `docs/DESIGN.md` § Structure fence revised.

## Handover log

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
