# WP-2347 — a cost grows no faster than its problem: the audit, the fixes it hands off, and a bench that shows a session at size

Milestone: unscheduled · Status: ✅ 2026-12-08 — the audit has owners (WP-1335, 2349, 2355, 2356), each fix lands with its own guard, and the bench times a session up a ladder of sizes; no level is set and nothing guards against a new site
Track: A large cell
Depends on: —

## Goal

Three things are true when this WP is done.

- A3, A4 and A5 + A6 each have an owner WP that names its guard, in the form
  § The guard, site by site gives. A1 and A2 already have one (WP-1335).
- The bench times a whole session (table, fit, report, verbs) on a ladder of
  sizes, and prints it for the person fixing a cost to read before and after.
- `tests/CLAUDE.md` carries the rule for how a size-dependent cost is tested.

No fix is built here. Closing this WP guards nothing: each guard lands with
its fix.

## Context

**Why.** The maintainer found that the report's strain extraction grows as n²
and takes orders of magnitude longer than the fit on a large cell (2026-12-08).
A rietx user had already reported slowdowns on one (WP-2317). Nothing in the
suite sees this class of defect. The fast tier runs small cells, where an n²
term costs milliseconds. The bench (`examples/bench_refinement.py`) times
`fit` alone, at one size per case, so it reports neither a report's cost nor
any cost's growth. This WP's 2026-12-08 audit found about 30 such sites
(§ The inventory below, measured in the first handover entry). Six of them
reach minutes, hours or out-of-memory at realistic sizes on paths every fit
or every edit takes.

**What the work is for.** The fit is the only wait a user chose, and a larger
problem is expected to fit more slowly. Two waits nobody chose: bookkeeping
that makes a person wait (a verb, a read, a history view), and work the
package adds on its own that costs more than the fit it describes.
DESIGN-RULES Rule 1 prices every default on "a fit costs seconds", so a cost
nobody sees undoes the arithmetic the defaults rest on. An exponent above 1 is
how most of the audit's findings came about, but it is not what a user meets.
A2 is a constant (its windows cover 38 % of the pattern), and A3 is a count
that grows (one rebuild per free path) times a constant that is large with a
rigid body (352 ms a rebuild).

**Where the unchosen wait is** (measured 2026-12-08, second handover entry).
Inside a staged fit of the large cell the solve is 62 to 88 % of the wall
time. The guards are under 3 %, the result build with its geometry table 3 to
7 %, and 6 to 23 % belongs to no part that was timed. The waits the audit
found are outside the fit: `report()` (0.8 to 35 s against a 0.5 to 10 s
fit; 112 s against 4.1 s on WP-1335's case), a verb (2.3 s, or 82 s with
three rigid bodies) and a read (29 s).

**The constraint.** `tests/CLAUDE.md` § Budgets in tests: a wall-clock budget
in a test is a runaway guard, never a timer, and a time ratio is still a load
sensor under `-n auto`. The audit measured this directly. One 2250 × 424
`gelsd` took 0.06 to 0.07 s single-threaded on an idle box and 4.9 to 5.6 s
at default OpenBLAS threading beside other work. The end-to-end probe's
`report()` times under load were non-monotonic in size (13.2, 10.0, 139, 83 s
at 12, 24, 48, 96 atoms) and orderly when idle. So no test in this WP, or in
a fix it hands off, times a cost. The one clock the rule admits is a runaway
ceiling several times a test's serial time.

**What practice does** (`docs/practice.md` § What a run costs, surveyed
2026-12-08 for this WP; each claim's mark is there, and several rows are
search excerpts, not pages read).

- A timed benchmark is parameterised by size, run on a schedule or on demand,
  and read by a person (asv, as NumPy, SciPy and pandas run it). None of the
  three fails a pull request on one.
- Where a number is trusted it is a count. An operation's growth is stated as
  an upper bound on a count (the C++ library, per function) and tested by
  counting against the formula (libc++, one test file read).
- A slope fitted over several sizes is a profiler's report (Goldsmith et al.
  2007; Google Benchmark). As a test assertion it was found in two small
  packages.
- A program reports its own time. The refinement programs read print a
  total, and GSAS-II splits it by part behind a debug switch. The simulation
  codes print a table by part with every run, and GROMACS prints what no part
  claimed.
- Unasked work at the end of a fit is what the last normal matrix gives. A
  refit or a walk of the structure is a separate call. No program surveyed
  runs a default diagnostic pass like rietx's, so none sets a level for one.

**What rietx already has** (read 2026-12-08).

- *Its own time, per stage.* Every event carries `t`, and `rietx events`
  (`history/aggregate.py`: `RunSummary.fit_seconds`, `StageTiming`) prints
  seconds and evaluations per stage and per fit from the log, with the share
  `fit_end.stage_report_seconds` records. It has nothing for a `report()`
  called on its own, a verb or a read, no split inside a stage, and no span
  for the work between the last `stage_end` and `fit_end`.
- *Count tests for a cost.* `tests/test_report_cost.py` (WP-1335) wraps
  `optimize.lapack.lstsq` and asserts on the calls and their operand shapes
  (`_counting_lstsq`). `tests/test_scalar_memo.py` counts memo hits. This is
  the form a fix's guard takes where the fix changes a count.
- *A level for one kind of charge.* A near-constant per-stage charge is
  judged against 5 % of the shortest fit (WP-1413, root `CLAUDE.md`). It was
  written for telemetry's charge.

**The guard, site by site.** A count test lands with a fix where the fix
changes something a test can count: an upper bound on calls to one named
function, or on an operand's shape, written as a formula of a size with its
reason, and wrapped where the module under test looks the name up. The row is
run once against the unfixed tree and fails there, and the fix's handover
entry says so (`tests/CLAUDE.md` § Guards that go quiet). Read against the
code on 2026-12-08, the form fits A1, A2, A3, A5 and half of A4. The rest
take a ceiling.

| site | what a test counts | the bound | what the count cannot see |
|---|---|---|---|
| A1 | the operand width of each `lapack.lstsq` call in `_strain_errors` (`_counting_lstsq`) | columns ≤ 2 × the largest overlap cluster; today 2 × the phase's reflections | — |
| A2 | Σ window points, frozen at compile (`ph.win[..., 1] - ph.win[..., 0]`, which the bench's `_shape` already reads) | ≤ k × Σ FWHM in points at the closing tolerance, k set by WP-1335's Rule 5 answer | nothing until that answer exists |
| A3 | calls to `ParameterTable._rebuild` during one `parameters()` | no term in the number of free paths; today p + c (`refine.py:5485-5488` calls `set_vary([p], True)` per path) | a rebuild's own seconds with a rigid body: `_rebuild_derived` adds sparse rows one at a time, and no call count shows it |
| A4, reflections | the rotations `generate_reflections` images per block, through a helper lifted out in a commit of its own, so the row fails before the dedup lands | ≤ the distinct members of Rᵀ ∪ −Rᵀ; today every operation of the group, twice | — |
| A4, orbits | nothing: `site_orbit`'s coset loop calls only numpy ufuncs, and vectorising it changes no call count | a runaway ceiling on a large orbit set (§ Decisions, 3) | a slowdown smaller than the ceiling's margin |
| A5 | calls to `lapack.lstsq` in one `exchangeability_scan` | ≤ 1 at any number of held candidates; today one per candidate | — |
| A6 | nothing: a sorted generator over all pairs and a Python double loop, with the same output after the fix | a runaway ceiling at p in the thousands (§ Decisions, 3) | a slowdown smaller than the ceiling's margin |

- A1's fix rewrites an existing row:
  `test_a_phase_above_the_floor_still_takes_every_gauss_newton_step` selects
  full-height solves, so it pins the shape the fix removes.
- What makes a count unstable, to be kept out of a row: Python-level call
  totals over anything that evaluates a model (the compiled tier submits one
  call per pool chunk, split on the worker count), a function imported by
  name elsewhere (patch it where it is looked up), and
  `crystallography/symmetry.py`'s process-wide `lru_cache`s (clear them in
  the row).
- Each fix writes its counter beside its test. A helper is extracted when two
  rows share one.

**The bench: a session at size.**

- `examples/bench_refinement.py --session` times one session per single-fit
  case from outside, call by call: build the `Refinement` and call
  `parameters()`, `fit`, `report()`, `parameters()` again, one `set_vary`,
  `summary()`. A series case refuses the mode by name. It follows the bench's
  rules: repeats with min and max, interleaved arms, a stamped header, no
  production code changed.
- `--sweep` runs the same over a ladder and prints seconds per call per size.
  One ladder exists to build on: the large cell at 2θ max 50, 70, 90 and 120°
  (`_bigcell` takes `two_theta_max`; cases exist at 90 and 120). It is a real
  structure, as the bench requires (the maintainer, 2026-11-27: "Don't use
  your randomly generated ones"), so the P1 random-atom probe
  (`docs/wp/2347-probe/size_sweep.py`) stays a probe.
- A `Setup` holds built models, so a CIF read is not a session call. A4's
  fix WP times its own read.
- *What the ladder covers.* Its axis is reflections and points at 117 free
  paths: A1, A2 and the report against the fit. A3's axis (free paths, rigid
  bodies), A4's (the group's order) and A5 + A6's (held candidates, free
  paths in the thousands) join when those fix WPs write a ladder for their
  before and after. A cost off every axis is found as these were, by a user
  or a profile. A study of performance bugs puts about two thirds needing an
  input with special features (Jin et al. 2012, a search excerpt).
- *When it is run* (§ Decisions, 4). Each fix WP runs it before and after, on
  one machine, alone and idle with single-threaded BLAS, and quotes both in
  its handover. Nothing asserts on its seconds and nothing runs it on a
  schedule.
- `tests/test_bench_refinement.py` checks that the two modes build and print
  on the cheapest case.

**Decisions** (settled by Claude 2026-12-08 under `docs/rulings.md` step 3,
each checked blind; the options weighed and where the two picks differed are
in the second handover entry).

1. *A verb or a read has no bar in seconds.* Its guard is a relation: the
   table builds a verb makes have no term in the number of free paths. Each
   fix goes to the inventory's "achievable" column, which for A3 includes
   the derived block's single sparse product, the part that lowers a
   rigid-body rebuild. Seconds are read on the bench. No test may assert a
   second, the bench's numbers do not compare across machines (its rule 3),
   and the sources for a number are a search excerpt (Nielsen 1993) and a bar
   rietx adopted for a GUI drag (RAIL).
2. *Unasked work gets no general level.* Each audited site is held at its
   own target (A1 and A2 in WP-1335, A5, A6). WP-1413's 5 % does not extend:
   on `nac` the guards (6.7 %) and the geometry table (7.4 %) already exceed
   it while growing linearly, and WP-1413's own record found it unreachable
   there. A ratio to the fit is a load sensor whose denominator moves with
   convergence. The profile intervals are outside any level: the maintainer
   ruled that they stay automatic (`docs/wp/2002-batch/rulings.md`), and they
   run on the magnetic path. `report()`'s cost stays WP-1335's.
3. *A fix that changes no count is guarded by a runaway ceiling.* For A4's
   orbit loop and for A6, the row runs the function on a large input under a
   wall-clock ceiling several times its fixed serial time and well under its
   unfixed one (`site_orbit` 2.7 ms against 67-150 ms an atom;
   `top_correlations` 13.3 s at p = 3000 before the fix), which is the
   budget `tests/CLAUDE.md` § Budgets in tests admits. Counting Python line
   events (`sys.monitoring`) needs Python 3.12, and CI's fast leg runs 3.11.
4. *The ladder is run by the fix WPs, before and after, and by nobody on a
   schedule.* A table from another machine or another day's load is not
   comparable (the bench's rule 3), a shared CI runner is not a benchmarking
   machine (asv; pandas; astropy), and a release step is the maintainer's
   process to change. So the ladder shows a fix at size. It does not find
   the next cost. Put to the maintainer on 2026-12-08 with a release-cut run
   on his own machine as the one option left, he answered: "I think it's
   fine without the Guard." Nothing guards against a new site.
5. *The package gains no timing split and no report total now.* `rietx
   events` takes a fit's cost as `fit_start` to `fit_end`, so the total a
   user reads already holds what no stage span claims. A seconds field would
   be the only nondeterministic value in a `FitReport`, and
   `Refinement.report` takes no `events=`. Build a split by part into the
   event stream and `rietx events` (one clock, disjoint parts, a measured
   rest, `stage_report_seconds` keeping its meaning) when a user's log cannot
   say where their time went, or when the ladder shows one part needing a
   profile twice. The 6 to 23 % of a fit that no timed part claimed is the
   first thing such a split would be asked about.

**The inventory (2026-12-08 audit).** Ranked by who pays and how badly. "R"
marks a finding read off the code and not timed. Every timing is a single run
on the platform named in the first handover entry. The fix sketches are the
auditors', and none is built.

*Tier A: minutes, hours or out-of-memory at a realistic large size, on
common paths.*

| # | where | cost as written → achievable | who pays | owner |
|---|---|---|---|---|
| A1 | `report/strain.py:190 _strain_errors` | 4 dense `gelsd` on an npts × 2·n_refl design per phase: O(npts·n_refl²) time, about 3·npts·2·n_refl·8 B memory → overlap-cluster solves, or banded or sparse QR | every `report()`, ×stages under `stage_reports=True` | WP-1335 (folded 2026-12-08) |
| A2 | `model/forward.py:381 window_fwhm_mult` at `schemas.plan.CLOSING_WINDOW_TOL = 1e-3` | a pure Lorentzian window of ±318 FWHM (k = 1/(π·tol)), a mean window of roughly 38 % of the pattern: O(n_refl·n_points) → an O(FWHM) core plus an analytic or coarse-grid far tail | every report (`report/__init__.py:249 _reading_models` compiles a closing twin), `predict()`, simulation, `seed_phase_scales`, a closing stage | WP-1335 (folded 2026-12-08), WP-2222 is the closing stage's default |
| A3 | `refine.py:5469 _prepare_table(restore=True)` frees one path per `set_vary` call; `params/vector.py:4468 set_vary` and `:4526 _glob_reaches` fnmatch literal paths; `:3315 _rebuild_derived` adds sparse rows one at a time | O(p·E) fnmatch plus p rebuilds per verb → one `set_vary(paths)` reporting per-path hits, a literal-path dict lookup, and one sparse matmul for the derived block | every `parameters()`, `set_vary`, `set_values`, `tie*`, `hold`/`unhold`, `add_parameter`, `run_stage` and GUI read; `replay` (`refine.py` ~14613); `MultiParameterTable.set_vary` per pattern | WP-2355 (filed 2026-12-08) |
| A4 | `crystallography/symmetry.py:1175 site_orbit` step 4, a Python O(\|G\|·m) coset loop; `:1905 generate_reflections` images all 192 operations of an F group (48 distinct) plus the ± stack | per atom, many times per CIF read, table build and compile → a vectorised \|G\|×\|G\| periodic compare (`wyckoff.stabilizer_rotations` should call `_snapped_stabilizer`); `np.unique(concat(Rᵀ, −Rᵀ))` before the einsum, as `lattice_coincidences` already does | every CIF read, `ParameterTable` build and stage compile in a high-symmetry group | WP-2349 (filed 2026-12-08) |
| A5 | `optimize/identifiability.py:221 exchangeability_scan` | one `lstsq(Jf, col)` per held candidate, re-factorising the same N×p `Jf` that `block_projection_r2` has just taken a QR of → one multi-RHS solve, or β = R⁻¹Qᵀc | every fit's answer stage (`check_guards(scan_exchangeability=True)`) | WP-2356 (filed 2026-12-08) |
| A6 | `identifiability.py:110 top_correlations` (every p²/2 pair as a Python tuple, fully sorted); `strategy/staged.py:2781 _correlation_findings` (a Python double loop) | O(p² log p) in Python, every stage → `np.triu_indices` + `argpartition` + a vectorised threshold mask | every stage of every fit; joint fits at p in the thousands (`joint.py` ~3553, ~3771) | WP-2356 (filed 2026-12-08) |

*Tier B: seconds to minutes, on narrower paths.*

| # | where | cost → achievable | owner |
|---|---|---|---|
| B1 | `forward.py:3813 texture_intensity_grad`, called per column | bypasses the `_memo` f2 slot and rebuilds the whole harmonic matrix K per column: n_tex·(SF + N·n_tex) → SF + N·n_tex | done 2026-12-26 |
| B2 | `joint.py:652 _joint_answer_significance` | rederives the same column set per (pattern, phase): O(H²·p) per stage → memoise per phase. `:616 _joint_scale_esds` builds dense n×n corr and covariance for diagonal blocks (R) | — |
| B3 | `model/geometry.py:551 _sigmas` | `einsum("ra,ab,rb->r")` with `optimize=False` is a naive C loop, ×3-4 per kind: O(n_atoms³) → `((g@cov)*g).sum(1)` or each row's ≤18 nonzeros. Not bit-identical (summation order) | done 2026-12-26 |
| B4 | `geometry.py:268 _neighbours` / `:181 _shell` | n_asym² pairs × m ops × 125 shifts (27 suffice after centring) → expand the images once, then a cKDTree or cell list | done 2026-12-26 |
| B5 | `gui/structure3d.py:1274 _bonds`, `:1526 _polyhedra` | dense n×n×27 translations; `owner.index` in a loop → periodic cKDTree | — |
| B6 | `crystallography/magnetic/supercell.py:951 _partition_into_child_orbits` (also ~1038, 1069, 1133, 1725) | O(N²) Python → a dict keyed by the rounded wrapped position | a line in WP-1327's Inherited (2026-12-08) |
| B7 | `crystallography/twins.py:952 applied_twin_merges`; `cif.py:598 _sites_listed_twice` | uncached `site_orbit` per (merge, atom); gemmi per op per same-species pair → one cached orbit per atom through `structure_from_cif`, and a vectorised image compare | — |
| B8 | `magnetic/isotropy.py` ~2335 `_standard_child`; `representation/distortion.py` ~569, 586, 1751, 2025 | O(\|ops\|·N²), O(\|G\|·N³) worst case; a dense 3N×3N action per operation (R) → hashed permutations, and each action as (perm, 3×3 block) | — |
| B9 | `forward_tof.py` (~486 `analytic_jacobian = False`, ~1106) | whole-model FD per column with no memo in `phase_peaks`: p·(SF + all windows) → the CW arm's `_memo` first (R) | a line in WP-2328's Inherited (2026-12-08) |
| B10 | `history/tree.py:475 children()`, called per node by `:580 summary`, `__str__` and `gui/session.py:4353 tree_payload` | O(N²) in nodes, on every `/api/history` request → one parent→children dict per call; an ETag on the route | done 2026-12-26 |
| B11 | `schemas/sequential.py:1146 SeriesResult.trajectory` | `next(...)` scan per entry: O(N·p) per path, O(N·p²) through `_series_steps`, `_direction_gaps`, `moved_paths`, `to_table` and `gui/series.py` ~496 → a per-entry `{path: row}` index | — |
| B12 | `forward.py` ~1097, the Le Bail Newton partition | dense Hessian: O(n_refl²) memory and O(n_refl³) time → banded Cholesky | already WP-2316 |
| B13 | `optimize/least_squares.py` ~2835, the dense Pawley Jacobian | about 1 GB at 61 000 × 2 230 | already WP-2315 / WP-2317 |

*Tier C: constant factors, or linear with a large constant.* The Le Bail
`_partition_terms` (`forward.py:4330`) and `structure_intensity_partition`
(`:4374`) rebuild Ω per (line, reflection) in Python, 3-4× the batched path;
`cycle` uses `np.add.at`, not `bincount` (WP-2316 already measures both). D·JᵀJ·D is
built and `eigh`'d three times a stage: in the covariance, in
`statistics.resolved_correlation` and in `identifiability.soft_modes`; one
`EquilibratedEigen` could serve all three. Restraint partials are a dense
rows × n_entries matrix multiplied by a dense `C.toarray()` per Jacobian
(`least_squares.py` ~3065-3111, `restraints.py` ~689). `local_jacobian` is
built two or three times per Jacobian when there is a derived block.
`entry_reach`'s derived-block arm (`vector.py:4760`) loops over every entry.
`table.decode` builds a full string dict per FD or peak-chain column.
`set_tie` rebuilds once per tie. Region masks are full length per region
(`report/layer0.py` ~391, `report/background.py` ~103). `report/satellites.py`
builds peaks × positions outer arrays. `reflection_orbits` takes a Python set
per hkl, and `lattice_coincidences` a `flatnonzero` per group (`symmetry.py`
1802, 1823). The TOPAS reader counts newlines from 0 per STR call. Torch
`window_add` copies y per reflection. `derivative_bases` runs twice per report,
and each rung recompiles twice (`_twin`).

*Checked and clean (2026-12-08).*
- **Parameters.** C is sparse CSR, and `decode` is sparse C·θ + d.
  `moving_paths` and `column_reach` are O(nnz).
- **Matrices.** The joint Jacobian is blocked (WP-1325). No n_points² matrix
  exists anywhere.
- **History.** A commit is an O(1) append, and checkout and restore are
  O(model).
- **Telemetry.** `status.json` and `snapshot.json` are bounded or O(n_points)
  per stage. `tail_events`, `discover` and `read_run` are bounded or cached.
- **Already linear.** `effective_observations` and `count_unique_reflections`
  (WP-1071 moved them off quadratic).
- **Vectorised.** The tick builders, plots and `decimation_index`.
- **Small.** `BatchLayout` padding is 1.18-1.29× on bigcell. The background
  modules are small or banded.
- **Budgeted.** Indexing's n² is documented and budgeted (WP-1924).

**Rule tiers.** This WP adds no physics, no default and no output. A count
row's bound is a statement about an algorithm, either intrinsic (the textbook
count) or the target its fix met, and its reason says which. Every fix the
inventory hands off is a speed change under DESIGN-RULES Rule 5 *Arithmetic
accuracy*. It leaves the model as it was. One that only regroups arithmetic is
verified at fixed parameters, with its goldens re-pinned in the same change
(B3, A1's cluster split). One that moves a number (A2's tail truncation)
answers to Rule 5 in WP-1335, which owns it. Two were checked bit-identical on
2026-12-08: A4's reflection dedup (same `hkl` and `multiplicity`) and A3's
single `set_vary` call (same free set).

## Non-goals

- The fixes themselves, beyond filing or folding them (task 1).
- A level in seconds, or as a share of the fit, for a verb, a read or the
  package's unasked work (§ Decisions, 1 and 2).
- A split of time inside a fit or a report, or a recorded total for a
  `report()` (§ Decisions, 5, with the conditions that reopen it).
- A scheduled bench run, in CI or at a release (§ Decisions, 4).
- A fitted exponent, a memory proxy, a flop ledger or a line-event counter.
- A diagnostic code that fires on a slow part.
- The large-cell solver costs WP-2314, WP-2315, WP-2316 and WP-2317 own.
- Indexing's search, which is combinatorial by design and budgeted.
- BLAS thread oversubscription. A pool of fits is `docs/practice.md` § Inner
  threads in a process pool and the skill's batch page. A limit around the
  report's own solves is WP-1335's.

## Tasks

- [x] **1. Hand off the inventory** (2026-12-08).
  - A1 and A2 are folded into WP-1335.
  - A3 is WP-2355, A4 is WP-2349, and A5 + A6 are WP-2356, which carries
    Tier C's triple `eigh` as a note. Each restates its row of § The guard,
    site by site. WP-2355 and WP-2349 each write the ladder their before and
    after needs.
  - WP-2341 and WP-1460 rewrite two of the same functions for other reasons.
    Each carries an `### Inherited` line pointing at the fix WP.
  - B6 and B9 are a line each in the `### Inherited` of WP-1327 and WP-2328.
  - B12 and Tier C's Le Bail items need nothing: WP-2316 already records the
    dense Hessian and measures `_partition_terms` and `np.add.at`.
  - The rest of Tier B and Tier C stays in this file's inventory, unfiled,
    until a user or a profile shows one. Say so on each when it moves.
- [x] **2. The bench's `--session` and `--sweep`** (2026-12-08)
  (`examples/bench_refinement.py`: `Setup`, `_bigcell`, `_run_once`, `main`'s
  argument parser). The ladder is a registry of `(key, size, build)` rows
  beside `CASES`, with the large cell at 2θ max 50, 70, 90 and 120° as its
  first entry. Structure tests in `tests/test_bench_refinement.py`, on the
  cheapest case only: both modes build and print, and a series case refuses
  `--session` by name.
- [x] **3. Run the ladder once** (2026-12-08; the table is in the handover entry), alone on an idle machine with
  single-threaded BLAS, and record the table in the handover entry with its
  platform and venv. Name there each call whose seconds grow faster than its
  fit's.
- [x] **4. The rule** (2026-12-08). One line in `tests/CLAUDE.md` § Budgets in tests: a
  fix for a size-dependent cost lands with a count against a declared bound
  where it changes a count, and otherwise with a runaway ceiling several
  times the serial time; either is shown failing on the unfixed tree; this
  WP is the pointer.
- [x] Tests: task 2's structure tests (five; the counts are in the handover entry). Quote the fast selection's count move
  (+N) and the added tests' seconds (`python -m tests.added_test_times`).
- [x] Skill: none. No call an agent makes changes, and the bench is a
  developer's tool.

## Acceptance

- A3, A4 and A5 + A6 each have an owner WP whose text carries its guard row,
  and the index shows them. WP-1327 and WP-2328 carry their line. (Met
  2026-12-08: WP-2355, WP-2349, WP-2356.)
- `bench_refinement.py --session --sweep --cases bigcell-structural` prints
  seconds per call per size for the large-cell ladder, and one idle run's
  table is in a handover entry.
- `tests/CLAUDE.md` carries the rule.
- Until the fix WPs land, no Tier A site is guarded. This WP closing does not
  mean one is. Nothing here finds a new cost off the ladder's axis: that
  still takes a user or a profile.

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m pytest tests/test_bench_refinement.py tests/test_docs_consistency.py
.venv/bin/python examples/bench_refinement.py --session --sweep --cases bigcell-structural   # minutes: alone, idle, by hand
.venv/bin/python -m ruff check src tests examples
```

## References

- `docs/practice.md` § What a run costs: unasked work, reported time, and a
  cost that grows (the survey this plan rests on).
- `docs/rulings.md` (the decision funnel the § Decisions went through).
- `tests/CLAUDE.md` § Budgets in tests and § Guards that go quiet instead of
  red.
- `tests/test_report_cost.py` (the count-test form), `history/aggregate.py`
  (`rietx events`).
- WP-1335 (the report's cost), WP-1413 (the 5 % budget for a per-stage
  charge, and why it was not met on `nac`), WP-2222 (the closing stage),
  WP-2314 to WP-2317 (the large cell).
- Probes in `docs/wp/2347-probe/`: `strain_scale.py` (A1), `size_sweep.py`
  (end to end, random P1 cells) and `unasked_share.py` (a fit's time by
  part).

## Handover log

### 2026-12-26 (2nd session) — `fit_peaks` takes a third of the time, and the waits before a first cell are measured (ghostshift runner)

`fit_peaks` was slow in a few solves only. Where a minimum has a component at zero intensity, or a
width or position on its limit, scipy's TRF creeps towards the limit and never lands. On the FAP
pattern 9 of 173 solves ran out of their budget of 600 to 1 000 evaluations, and those nine used about half
of the 13 800. Their lines came back as `fit_failed`. A second solver now finishes such a solve.

*Measured* (Windows 11, Ryzen 3900X, one BLAS thread, processor seconds, median of three; eleven
public patterns; the positions named to `fit_peaks` are the ones `pick_peaks` found).

| pattern | lines | `fit_peaks` before | after | `pick_peaks` before | after |
|---|---|---|---|---|---|
| FAP, laboratory doublet, dense | 186 | 21.4 | 3.5 | 7.1 | 2.6 |
| zircon, laboratory | 78 | 4.2 | 1.1 | 2.4 | 1.6 |
| NAC, 11-BM, sharp | 296 | 3.1 | 1.8 | 2.6 | 2.3 |
| brucite, laboratory, broad | 43 | 2.8 | 0.5 | 1.8 | 1.0 |
| CuCr2O4, 11-BM | 53 | 1.4 | 0.5 | 1.3 | 0.8 |
| CPD-1a mixture | 37 | 1.2 | 0.4 | 0.4 | 0.3 |
| LaB6 660a, 11-BM, 132 992 points | 133 | 0.8 | 0.6 | 1.0 | 0.8 |
| fluorite, few lines | 18 | 0.7 | 0.2 | 0.1 | 0.1 |
| corundum | 59 | 0.5 | 0.4 | 0.6 | 0.4 |
| SRM 660c, laboratory | 37 | 0.4 | 0.2 | 2.1 | 0.7 |
| zincite | 34 | 0.2 | 0.2 | 0.2 | 0.2 |

Evaluations in `fit_peaks`: 13 800 to 6 823 on FAP, 6 058 to 2 582 on zircon, 7 526 to 5 279 on NAC.
A synthetic pattern of 40 lines 0.22° apart took 2.6 s and takes 1.0. The 9 to 13 s this file quoted
came from a pattern it does not name, so that figure was not reproduced.

*What was done* (`indexing/peakfit.py`).

- `_solve` gives TRF 100 evaluations, then hands its point to `optimize/lm.minimize`, which lands on
  a limit exactly. This applies to positions a caller names (`fit_peaks`, the GUI's peak editor) and
  to the trial behind `unnamed_neighbour`. Over 1 897 solves, each one TRF finishes late comes out
  within 0.05 esd. Starting with the second solver was tried and refused: 37 solves ended in a worse
  minimum.
- The profiles of a group are drawn by the compiled kernels in one call, and the numpy loop stays as
  the oracle. This is what makes `pick_peaks` faster.
- Two components that land on one position now carry infinite esds. The covariance had cut the
  direction that splits them and returned small ones. *Replaced at the merge into batch 26:* the test is
  `statistics.discarded_directions`, the one a refinement uses, so no distance of ours decides it.

*What moved.* Every `pick_peaks` line keeps its flags and moves by less than 0.002 esd. In
`fit_peaks`, a line whose solve had finished keeps position and intensity to 0.001 esd and its esds to
4 %, with these exceptions to "the same flags":

- All 33 lines that were `fit_failed` (20 on FAP, 9 zircon, 2 NAC, 2 brucite) now have an answer. Six became usable.
- Four strong NAC lines gained `unnamed_neighbour`. Their window fits at χ² 22 to 78, and one more
  component brings it to 2.5 to 16. By eye each is one line. The component stands half a width below it,
  so it is that line's own tail, and the flag's help now says that it can be.
- One zircon component at 104.26° became usable at I/σ 1.9 and ±75°. It shares its window with a dead component,
  and the covariance of the two is singular to rounding. *Repaired at the merge into batch 26:* it reads
  `position_unmeasured` again. Over 21 public patterns the repair takes 8 of 2 696 usable lines out, with esds of
  25 to 143°, or 24 to 1 160 widths. The next largest is 1.25 widths. No `pick_peaks` line changes.
- The six others were looked at on the pattern. FAP 83.62° and zircon 62.74° are shoulders, and FAP 42.16° is a
  line. NAC 41.640° and 41.644° split one visible line, and say `unresolved_shoulder`. Zircon 67.64 ± 0.03° sits on a
  flank where the counts do not show it, at I/σ 1.9.
- The esds of FAP's 39.98° line shrank, by 7 % in position and 16 % in intensity. Its neighbour has
  zero intensity, and stopped at another meaningless position.

*Added at the merge into batch 26.* `generality-review` moved both new constants from tier 1 to tier 3. The stop was then varied on 21
public patterns. At 1e-10 no line changes between usable and not, and the largest move is 0.0019 esd. At 1e-8 five usable
`fit_peaks` lines are lost. At 1e-14 one is gained, at I/σ 1.2.
Tutorial 03 now prints its orthorhombic cell as 4.96, 5.74, 7.97 Å, where it was 7.97, 4.96, 5.74. The lattice, volume and
esds are the same. So the order in which the search returns axes follows changes in the peak positions of under 0.002 esd.

*Left for the indexing owner.* The same hand-over inside `pick_peaks` would save up to 2.6 s more, on FAP. It
changes the list: four more usable lines on NAC, each a strong line's axial tail 0.0025 to 0.003°
low. Not built.

*The next two waits.* Seconds before the first cell of `index_pattern`, on corundum: 0.5 for the shift
screen (0.65 before), 1.1 to the first ungraded cells, 4.4 to the first graded list (cubic, wrong),
9.7 to the true hexagonal cell, ungraded, and 19 to it graded (21 before). On cubic LaB6 the
graded true cell comes at 3.3. Three repairs took the tenth off, with every bit kept
(`pairs.pair_shift_template`, `qspace.design_matrix`, `qspace.cell_from_af`).
`python -m tests.unit_replay` gives the same digest before and after for all 13 engine units of
corundum and a synthetic monoclinic list.
`read_pattern` takes 0.3 s on the 5.7 MB file and `auto_background` took 2.1 s, now 1.6: `arpls`
built one constant matrix at every pass (same bits).

*Gates* (Windows, `[dev]`). `tests/test_acceptance_indexing.py` 45 passed. Peak, indexing, GUI peak
and background files with their slow rows: 1 358 passed, 1 skipped. No full suite was run.

*Left, with seconds.*

- `search_svd` takes 3 s of the 4.4 before a cubic list, and 5.5 s of the hexagonal step, whatever the
  other two engines found. Changing the order of the engines is an indexing decision.
- In the hexagonal step the dichotomy's leaf refinements (`_accept`) take 5 s. No function holds more
  than 6 % of the time, so a further gain needs a kernel and not a repair.
- `arpls` solves a symmetric system with a general banded solver. A Cholesky one is 1.8 times faster.
  It moves the baseline by up to 8e-4 of itself at λ = 1e10, since the system is that badly conditioned.
- `pick_peaks` on corundum returns a line at 150.088°, outside the 5-150° pattern, and `fit_peaks`
  then refuses that position by name.

### 2026-12-26 — seven costs that grew faster than their problem, found by a sweep of sizes (ghostshift runner)

A sweep of one size at a time, on synthetic patterns, found seven places that did more work than
their problem asks. Each is repaired and has a test that counts calls (`tests/test_cost_growth.py`).
This file stays the inventory: B1, B3, B4 and B10 are done here, and B11 no longer costs anything
that shows (150 patterns, every trajectory, under 0.02 s).

*Measured* (Windows 11, Ryzen 3900X, `[dev]`, Python 3.12, one BLAS thread, processor seconds, the
better of two runs; three runs above 8 s are single. Other work ran on the machine).

| what | size | before | after |
|---|---|---|---|
| report of one phase | 412 / 834 / 1 653 reflections | 2.5 / 11 / 51 | 2.4 / 7.8 / 34 |
| geometry table with esds | 100 atoms, P-1, all free | 3.1 | 2.0 |
| the fit of that structure, three steps | 100 atoms | 6.1 | 4.1 |
| `evaluate` | 10 phases, 7 878 reflections | 2.9 | 1.5 |
| peak search | 178 / 100 peaks | 4.3 / 6.3 | 3.5 / 4.3 |
| history sent to the GUI | 2 000 steps | 0.36 | 0.02 |
| `print(ref.history)` | 2 000 steps | 0.25 | under 0.02 |
| one Jacobian of 44 texture coefficients | 1 653 reflections, 30 atoms | 0.27 | 0.02 |

*What each did, and what moved.*

- *Bond search* (B4, `model/geometry._neighbours`). It placed every atom's images again for each
  atom it searched around. They are placed once. The rows and their order are the same bits.
- *Variances* (B3, `lapack.quadratic_forms`). numpy runs a product of three operands as one plain
  loop. The geometry esds, the background band and the joint fit's esds now make two BLAS products.
  Over 26 953 numbers from five space groups and a fit, only esds moved, by at most 1.9e-15 of
  themselves. The bound is in the docstring and the test holds it.
- *Peak fit* (`indexing/peakfit._GroupModel._shapes`). The Jacobian drew again the profiles the
  residual at the same point had drawn. Same bits (2 884 numbers).
- *Observed intensities* (`forward.structure_intensity_partition`). One Python call per reflection
  and line became the planes the fit drew. It agrees to 1e-15.
- *Strain screen* (`report/strain._as_solved`). WP-1335 has the entry.
- *Texture columns* (B1). Each coefficient's column rebuilt the whole harmonic matrix and |F|². Both
  go through the model's memo. Same bits.
- *History* (B10). `children()` walks the tree, and two readers called it once a step.

*Macs.* The bit-pinned goldens run only there. The regrouped sums could move the last digits of a
geometry esd, a background band, a joint esd, an observed intensity (so R_Bragg and R_F) and a
strain-screen number. No golden path in `tests/test_backend_shim.py` was run here.
The peak fit, the texture columns, the bond search and the history cannot move.

*Grows badly and left.*

- A Pawley fit whose peaks overlap completely took 1.0 s at 412 reflections, 10 s at 834 and 460 s at
  1 653 (three-step plan, Lorentzian width 0.1°, 4 000 points, under the profiler). At 1 653, 394 s
  was conjugate-gradient steps through a factor of a singular block: 27 280 of them, about 81 a face, where a
  sound block needs one or two. The solve then spends its whole budget
  (`bccg._PCG_BUDGET_PER_VARIABLE`, two products a variable). A shorter walk is a change of stop, so
  it is left for WP-2315's solver. *Repaired the same day: WP-2315's 10th session.*
- The Le Bail gap in the report takes 86 s for 10 phases with 7 878 reflections, on 4 000 points. It
  needs 507 cycles, and each factors a dense matrix. WP-1335 has the open task. The cause was read later that day:
  about 90 plain cycles, then 414 Newton steps in which `forward._newton_partition`'s free set falls from 7 849
  reflections to 1 243 a few at a time. The factorisations are 68 s of its 146 s (busy machine).
  It is the face-by-face walk WP-2315 replaced for Pawley.
- `fit_peaks` still takes 9 to 13 s for 40 peaks: scipy's TRF runs over 300 iterations at its 1e-12
  stop. A looser stop is a tolerance change. *Repaired the same day: the entry above.*
- A joint fit holds its Jacobian dense up to 256 MiB, by WP-2355's own switch. At 30 patterns that
  is 104 MB, held three times at the answer.
- Everything else grew no faster than its size: compile, residual, Jacobian and opening a project
  (1 000 steps, 1.8 s), up to 60 000 points, 151 free parameters, 8 emission lines and a series of
  150 patterns.

### 2026-12-13 — post-close record (bookkeeping PR #2217)

A correction to this closed WP's own record: after the 2026-12-08 close, `347404169` (2026-12-09) renumbered the two fix WPs filed here, 2353 to 2355 and 2354 to 2356, because `main` had taken both numbers, and cut `tests/CLAUDE.md`'s rule to a one-sentence pointer to § The guard to fit the rulebook size budget. No work is asked here.

### 2026-12-08 (2nd session) — the plan revised after a practice survey, two clean reviews and a blind check: each fix lands with its own guard, the bench shows a session at size, and no level is set

The first plan built an exponent harness and made every fix wait for it. This
one is smaller. Each of the six worst sites is guarded by a test that lands
with its fix: a count where the fix changes a count, and a generous
wall-clock ceiling where it does not. The bench gains a mode that times a
whole session over a ladder of sizes, for the person fixing a cost to read
before and after. No level is set for what a verb or the package's own
unasked work may cost, and the package gains no timing of its own. What this
plan does not do is find the next such cost: off the ladder's axis that still
takes a user or a profile.

*Done.*
- Surveyed practice and wrote `docs/practice.md` § What a run costs (five
  agents; the quotes the conclusions rest on re-read by the lead; rows not
  reached are marked search excerpt). Three sentences that said more than
  their rows were corrected after the second review.
- Rewrote Goal, Context, Non-goals, Tasks and Acceptance three times. The
  inventory, the clean list and the first entry's measurements stand as
  written.
- Updated WP-1335's Inherited entry twice: its guard bullet named this WP's
  old exponent row, and its opening still said this WP builds the row.
- Added `docs/wp/2347-probe/unasked_share.py`.
- No package code changed.

*Measured.* Repo `.venv` `[dev]`, Python 3.12, Linux x86_64, 4 cores, the
compiled tier on, idle (load average under 1), `OPENBLAS_NUM_THREADS=1`, one
timed fit per case after one warm-up (`unasked_share.py`). Each part is
charged its own seconds, so the parts are disjoint, and "rest" is what no
timed part claims. bigcell is the bench's `bigcell-structural` case at the
2θ max shown.

| case | free | fit | solve | stage compile | guards | result build | geometry table | rest |
|---|---|---|---|---|---|---|---|---|
| `nac` | 24 | 0.88 s | 38.0 % | 24.1 % | 6.7 % | 3.6 % | 7.4 % | 20.3 % |
| bigcell 50° | 117 | 14.81 s | 88.4 % | 1.4 % | 1.1 % | 0.4 % | 2.8 % | 6.0 % |
| bigcell 70° | 117 | 7.37 s | 67.4 % | 5.0 % | 2.7 % | 1.4 % | 5.1 % | 18.4 % |
| bigcell 90° | 117 | 10.73 s | 68.1 % | 5.0 % | 2.7 % | 2.5 % | 4.0 % | 17.9 % |
| bigcell 120° | 117 | 14.12 s | 61.7 % | 6.4 % | 2.8 % | 2.6 % | 3.2 % | 23.3 % |

- Inside a fit at these sizes the unasked parts are small. The waits the
  audit found are outside it: the report, a verb, a read.
- The rest is 0.88, 1.35, 1.92 and 3.29 s on the large cell and grows with
  size. Nothing here says what it is. Table preparation per stage (A3's
  path) is a candidate, unmeasured.
- The profile intervals read 0 s in every row: none of these fits has a
  stationary moment angle.
- The 50° fit is slower than the 70° one. Its solve took longer; the
  iteration counts were not compared.

*The first clean review* read the first rewrite, which had three instruments:
an always-on timing table by part of the work, a shared counting helper, and
the ladder. It would not approve it. Taken: `rietx events` already times a
fit by stage, so a second table on a second clock breaks Rule 5 *Convention*;
the table's "sum identity" verified nothing; a generic count of Python-level
calls is unstable, and rows on operations already within bound cannot fail;
"equal at two sizes" was this session's invention, not libc++'s form;
Acceptance passed with no site guarded. Declined: splitting this file into
three WPs.

*The second clean review* read the second rewrite and would not approve it
either. Taken:
- The count form fits A1, A3 and A5 only as written. A4's orbit loop and A6
  call no named function whose count the fix changes. A2 does have a count,
  the window-point total. § The guard, site by site replaces the claim of
  six count tests.
- The example bound "`parameters()` rebuilds the table at most once" was
  false on any tree. The bound is "no term in the number of free paths".
- A1's fix must rewrite an existing row that pins the full-height solve.
- The second level question was not a question, and nothing measured its
  subject. It is now measured (above) and settled (§ Decisions, 2).
- The first level question was leading and its "largest case" undefined. It
  is settled (§ Decisions, 1).
- The unasked-work list left out the geometry table that every result build
  runs.
- The P1 ladder is random atoms, and the bench carries the maintainer's
  instruction against them. Only the large-cell ladder moves in. A `Setup` holds built models, so a CIF read is
  not a session call.
- "No user has yet been unable to find a cost" was contradicted by this
  file's own Why. § Decisions, 5 now rests on what `rietx events` already
  totals.
- The 0.08 s single-threaded figure "under load" had no source. The log's
  figures are 0.06 to 0.07 s idle and 4.9 to 5.6 s under load at default
  threading.
- The proposed DESIGN-RULES line is dropped. It was a third question with no
  acceptance.
Declined: deleting Tier B, Tier C and the clean list. This file is the
audit's only record, and task 1 hands its rows on from here.

*Settled for you* (`docs/rulings.md` step 3; the `decision-check` agent saw
each call's evidence and options and never the author's pick. The
maintainer's own instructions file was not available to either, so routing
went by `docs/rulings.md` § Triggers alone).

| call | options weighed | author | checker | settled |
|---|---|---|---|---|
| 1. a verb's level | a bar in seconds at a named case; a relation held by a count; both; none | the relation | the relation (a lean) | the relation |
| 2. unasked work's level | WP-1413's 5 % extended; a fixed number of Jacobian-sized operations per part; `report()` ≤ the fit; no general level, a count per audited site; move the passes off the default path | no general level | no general level (a lean) | no general level |
| 3. a fix that changes no count | a line-event count; a helper built to be counted; a runaway ceiling; no row | no row | a runaway ceiling (a lean) | the ceiling |
| 4. who runs the ladder | the fix WPs; plus the release cut; plus a nightly job; plus a handover prompt | plus the release cut | the fix WPs (close to clear) | the fix WPs |
| 5. the package's own timing | a split by part now; a total for `report()` now; the bench only, with conditions | the bench only | the bench only (a lean) | the bench only |

- Call 3 went to the checker on two facts the author had missed. This file
  said no test asserts on a second, which is stricter than the rule it
  cited: `tests/CLAUDE.md` admits a budget several times the serial time.
  And `sys.monitoring` is absent on Python 3.11, which CI's fast leg runs.
- Call 4 went to the checker on three. The bench's rule 3 forbids comparing
  a table with one from another machine. A release step is the maintainer's
  process. A shared runner is not a benchmarking machine, by the practice
  this WP cites.
- On call 2 the checker added a fact: the profile intervals are a ruled
  default (`docs/wp/2002-batch/rulings.md`, "stays automatic at 20-32 refits
  an angle"), so no level may bind them.

*Corrected on the way.*
- The first entry's gotcha "suggestion rungs refit" is wrong:
  `report.build_report` takes no data, and the report's refits
  (`predict_then_verify`, `compare_rivals`) are calls a caller makes.
- `docs/practice.md`'s rietx row first said rietx had no view of its own
  time. It has `rietx events`; the row now says so.
- This session did not read `docs/rulings.md` until the second review. The
  second rewrite's "two questions for the maintainer" should have gone
  through the funnel first.

*Task 1, the same session.* Filed WP-2355 (A3, P2), WP-2349 (A4, P3) and
WP-2356 (A5 + A6, P3) after reading the Goal and Tasks of every open WP a
`grep` put near them. None owns a cost. WP-2341 rewrites `_prepare_table`'s
restore and the verbs, and WP-1460 rewrites `_correlation_findings`, each
for what the thing means; each now carries an Inherited line. A4's
reflection row changed on the way: a helper that exists only after the fix
cannot fail on the unfixed tree, so the helper is lifted out first in a
commit of its own.

*Tasks 2 to 4, the same session.*
- `examples/bench_refinement.py --session` and `--sweep`, with `LADDERS`,
  `Rung`, `Session` and `_session_once`. `_bigcell_structural` takes its 2θ
  max. Five structure tests in `tests/test_bench_refinement.py`; the one real
  session runs a two-iteration plan (1.8 s serial). Shown failing once: with
  the `summary` call removed, `test_a_session_times_every_call_it_names`
  went red.
- The rule is one sentence in `tests/CLAUDE.md` § Budgets in tests, pointing
  at § The guard, site by site.
- The fast selection, before the review's fixes: 17 327 passed, 510 skipped,
  31 xfailed, none failed (repo `.venv` `[dev]`, Python 3.12, Linux x86_64, 4
  cores, `-n auto`, nothing else mid-suite). `tests/test_bench_refinement.py`
  had gone from 15 tests to 20, so +5 passed. The review then added five more
  cases to that file (one test, and one parametrised over four), which ran in
  the file alone: 25 passed. The whole fast selection was not run again
  after them; CI's matrix on the pull request is that run. The ten cases add
  2.01 s serial over the file (`tests.added_test_times`, local junit, this
  box), 1.73 s of it the one real session; none joins the slow tail.
- The full selection did not run. The branch changes no file under `src/`,
  so no measured number can move.

*Review* (`/code-review high --fix`, on the branch's diff). Six findings, all
fixed, none declined.
- `--session` with no `--cases` ran four cases and stopped at the first
  series case. Every case is now built before any is timed: a series case
  nobody named is skipped with a line, and a named one is refused before any
  session runs.
- `--configs` and `--profile` beside `--session` were ignored without a
  word. They are refused by name.
- `--repeats 0` ended in a traceback, in the fit table too (older than this
  branch). It is refused.
- Three small ones: a skipped case's line was padded to the wrong column,
  `size_sweep.py` with no argument raised `IndexError`, and a stray blank
  line.

*Renumbered at the handover.* The table-rebuild WP was filed as 2348 and the
screens WP as 2350. By the handover `main` held another WP-2348 and an open
pull request (#2109) another WP-2350, so they became WP-2353 and WP-2354.
Before the merge `main` gained its own WP-2353 and WP-2354, so they are
WP-2355 and WP-2356, here and in every file that cites them. This branch's
commits before each renumbering name the old numbers.

*Audit of what the session declared.* One rulebook sentence, in
`tests/CLAUDE.md` § Budgets in tests: the rule and this WP as the pointer.
It was a 492-byte paragraph until CI's rulebook-size check refused it
(budget 17 707 bytes, the file then 18 199). § The guard, site by site
already carried its content, so the paragraph became a sentence, and
the file's opening pointer to the v1.0 diary went too, which the root
`CLAUDE.md` and § Budgets in tests both give. No physics, no result field, no diagnostic code, nothing in the
skill. The generality judge was not dispatched: `src/rietx/_audit.py` is
untouched and the branch adds no heuristic to the package.

*The ladder* (`--session --sweep --cases bigcell-structural`, three repeats
interleaved, the same platform and venv as above, idle at the start,
`OPENBLAS_NUM_THREADS=1`; seconds as min-max; 117 free paths at every rung).

| 2θ max | points | table | fit | `report()` | `parameters()` | `set_vary` | `summary()` |
|---|---|---|---|---|---|---|---|
| 50° | 2 250 | 0.33-0.43 | 14.21-15.01 | 0.49-0.57 | 0.07-0.08 | 0.06-0.06 | 0.92-0.96 |
| 70° | 3 250 | 0.33-0.46 | 6.42-7.46 | 2.49-2.88 | 0.07-0.07 | 0.06-0.06 | 2.60-2.94 |
| 90° | 4 250 | 0.33-0.34 | 9.67-10.28 | 9.71-11.09 | 0.08-0.11 | 0.06-0.08 | 10.35-12.13 |
| 120° | 5 750 | 0.32-0.45 | 12.28-13.08 | 41.30-45.06 | 0.07-0.09 | 0.06-0.06 | 46.47-49.30 |

- `report()` grows faster than the fit: it passes the fit at 90° and is more
  than three times it at 120°. That is A1 and A2, WP-1335's.
- `summary()` costs a report again, since it builds its own unless handed
  one (`summary(report=)`, issue #251).
- The table, `parameters()` and `set_vary` are flat on this axis. A3 grows
  with free paths and rigid bodies, which WP-2355's ladder will vary.
- The fit is slowest at 50°, as in the by-part table above. Not looked into.

*The maintainer's word on the guard* (2026-12-08): "I think it's fine
without the Guard." No mechanism watches for a new site, and none is owed.

*Next.* This WP is closed. In order:
1. WP-2355 (a verb rebuilds the table a fixed number of times). It is the
   only site a user meets on every verb, and its guard is a call count that
   needs no ladder.
2. WP-1335's report cost, which the ladder above shows passing the fit at
   90°. Its window question needs its Rule 5 answer first.
3. WP-2349 and WP-2356, in either order.
A fix off the ladder's axis (free paths, rigid bodies, phases) adds the
ladder its before and after needs.

### 2026-12-08 — filed from a whole-package scaling audit; the guard is designed, not built

rietx has about 30 places where a cost grows faster than the problem it
serves, and nothing in the suite would notice a new one. Six of them reach
minutes, hours or out-of-memory at sizes users already run:

- the report's strain extraction (its solves n_refl^2.6);
- the report's peak windows (about 38 % of the pattern each);
- a table rebuild per free parameter on every edit (82 s per edit with three
  rigid bodies);
- symmetry orbits in a Python double loop (25 s of a 29 s CIF read);
- one least-squares solve per held parameter, on every fit;
- an all-pairs Python sort of the correlation matrix, every stage.

None of the six needs new physics, and two of the fixes were checked to give
bit-identical answers. The guard has to count work rather than time it, since
under load the same probe's timings stopped ordering by size.

No open WP owned the guard: WP-1335 owns the report's cost, and WP-2314 to
WP-2317 own the large-cell solver. So this WP is new, and the two report-path
findings were folded into WP-1335. WP-2316 already held the Le Bail ones.

*Done.*
- Audited `src/rietx/` in five read-only passes (model/backend,
  optimize/params, the report path, orchestration/history,
  crystallography/io/gui). Each finding was read in the code and most were
  timed. The ranked inventory is § Context.
- Folded A1 and A2 into WP-1335's `### Inherited`. WP-2316 already records
  the Le Bail items (B12, Tier C), so nothing went there.
- Committed two probes under `docs/wp/2347-probe/`.
- No code changed.
- `/code-review high --fix` found six findings, all applied.
  - Two were important. First, `report()` hands the strain extraction the
    fit's own model, at 2e-2, so its design is 3-5 % nonzero there and the
    cluster split does not wait on A2. My first draft had that order
    backwards, in WP-1335's fold and in the gotcha below. Second, the
    end-to-end exponent is about 1.8, not 2.2.
  - Four were nits: `size_sweep.py`'s reflection count, ±318 FWHM as a
    half-width multiple, the 0.002° step behind 57 500 points, and the
    70-90× ratio.
  - Declined: none.
- Re-rated WP-1335 from P3 to P2. Its row was "cost only, no user at the
  wall", and the maintainer has now met the wall.

*Measured.* Repo `.venv` `[dev]`, Python 3.12.3, Linux x86_64, 4 cores, the
compiled tier on, one run each. The figures say which were idle (load average
under 1.5) and which ran beside the audit's other probes (load average about
9).

- **A1, `analyse_strain` alone on bigcell**, idle, `OPENBLAS_NUM_THREADS=1`
  (`strain_scale.py 50 70 90 120`):

  | 2θ max | npts | n_refl | `analyse_strain` | each `gelsd` | design shape | nonzero |
  |---|---|---|---|---|---|---|
  | 50° | 2 250 | 212 | 1.57 s | 0.06-0.07 s | 2250 × 424 | 43-58 % |
  | 70° | 3 250 | 482 | 4.35 s | 0.43-0.50 s | 3250 × 964 | — |
  | 90° | 4 250 | 886 | 14.18 s | 2.2-2.4 s | 4250 × 1772 | — |
  | 120° | 5 750 | 1 568 | 54.53 s | 10.8-11.5 s | 5750 × 3136 | 25-33 % |

  - That is about n_refl^1.8 over the whole range and n_refl^2.4 over its
    last step, with the solves near n_refl^2.6.
  - The probe compiles by hand, so at `compile_model`'s own default,
    `CLOSING_WINDOW_TOL = 1e-3`. `report()` hands `analyse_strain` the fit's
    model, at `WINDOW_AREA_TOL = 2e-2` without a closing stage: rechecked
    2026-12-08 at 50° and 90°, the solves cost the same (0.06-0.07 s and
    2.0-2.6 s) and the design is 5 % and 3 % nonzero.
  - Default threading, idle: 1.30 s and 9.97 s at 50° and 90°, so threading
    helps about 1.4× when the box is free.
  - The same 50° solve under load took 4.9-5.6 s per `gelsd` at default
    threading, 70-90× the idle single-threaded one.
  - Extrapolated to 50 000 points × 5 000 reflections: a 4 GB design that
    likely runs out of memory, otherwise about 75 min per solve. Not run.
- **End to end** (`size_sweep.py`): P1, V = 12·N Å³, 4 250 points, one stage
  of four iterations freeing scale, background, coordinates and Biso. Idle:

  | N atoms | free | fit | `report()` |
  |---|---|---|---|
  | 12 | 91 | 0.51 s | 0.80 s |
  | 24 | 175 | 1.24 s | 2.03 s |
  | 48 | 343 | 3.10 s | 6.72 s |
  | 96 | 679 | 10.07 s | 34.79 s |

  - From 12 to 96 atoms, the report's exponent is about 1.8 and the fit's
    about 1.4. The report grows from 1.6× to 3.5× the fit.
  - The fit is capped at four iterations, so the ratio itself means little;
    the two exponents are the reading.
  - Under load the report column read 13.2, 10.0, 139 and 83 s: the
    non-monotonic series that rules out clocks in § Context.
- **A2:** bigcell at 2θ ≤ 120°, 57 500 points (a 0.002° step, not the
  bench builder's 0.02°). One `evaluate` took 0.55 s and
  54 MB at tolerance 2e-2, and 5.8 s and 665 MB at 1e-3. The mean window was 3 %
  of the pattern at 2e-2 and 38 % at 1e-3. `derivative_bases` at 5 750 points
  took 0.88-1.13 s against 0.06 s.
- **A3:** the `parameters()` cost.
  - cod_1567181 duplicated k times: 0.25, 0.79 and 2.25 s at 182, 351 and 689
    free paths. cProfile put 6.15 of 6.56 s in 690 `set_vary` calls.
  - Nb₁₈W₁₆O₉₃ with four phases (714 free): 2.3 s.
  - Acridine with one rigid body (77 free): 13.2 s. With three (199 free):
    82 s. A rebuild alone takes 154 and 352 ms there, against 0.3-1.75 ms
    without a body.
  - One `set_vary(paths, True)` call gives the same free set: 30 ms against
    127 ms at 182.
- **A4:** a synthetic 40-atom Fm-3m CIF.
  - `structure_from_cif` took 29 s, 25 s of it in 198 `site_orbit` calls.
  - `compile_model` took 8.3 s (6 s in `site_orbit`). A `ParameterTable`
    build took 3.9 s.
  - A vectorised orbit gives the same multiplicity in 2.7 ms against
    67-150 ms per atom.
  - Deduplicated rotations: Fm-3m at a = 25 went from 1.27 to 0.27 s, and
    Fd-3m at λ = 0.4 from 3.26 to 0.77 s, with bit-identical `hkl` and
    multiplicity.
- **A5:** synthetic, N = 50 000, p = 300, single-threaded. 0.87 s per
  candidate; ten candidates took 8.7 s in the loop against 0.97 s as one
  multi-RHS solve.
- **A6:** `top_correlations` 0.045, 1.18 and 13.3 s at p = 200, 1 000 and
  3 000 (another pass read 0.07 s at 300 and 1.9 s at 1 600).
  `_correlation_findings` took 0.005, 0.145 and 1.13 s.
- **B2:** column derivation alone takes 4.7 s at H = 300, n = 3 020.
- **B3:** at 200 atoms and 15 000 rows, 8.1 s against 0.25 s for the BLAS
  form. The 43-site real cell's `geometry()` took 0.66 s.
- **B5:** `_bonds` took 3.7 s at 1 440 atoms and 5.6 s at about 1 900.
- **B6:** 0.57, 2.0 and 6.2 s at 240, 480 and 960 entries.
- **B7:** 18.9 s and 3.7 s at 40 Fm-3m atoms.
- **B10:** about 5 s at 4 000 nodes.
- **B11:** 0.54 s for all paths at N = 200, p = 400.
- **B1:** 373 ms per Jacobian at texture order 8-12.
- **Unmeasured** (marked R in the inventory): B8, B9, the dense half of B2,
  and Tier C's restraint and region items.
- **Proxy check:** `tracemalloc` read a numpy n×n float64 at exactly 2.0 MB
  and 8.0 MB for n = 500 and 1 000. numpy registers its buffers, so the
  peak-allocation proxy sees them.

*Gotchas.*
- A timing taken beside anything else is not a scaling measurement. Set
  `OPENBLAS_NUM_THREADS=1` for any probe of a dense solve, or the thread pool
  measures the box.
- A1's design is 25-58 % nonzero only at 1e-3, where the probe compiles.
  `report()` passes `analyse_strain` the fit's own model, not
  `_reading_models`' 1e-3 twin, so after a plan without a closing stage the
  design is 3-5 % nonzero and the dense `gelsd` is the whole cost. A1's
  cluster split therefore needs no A2 first; A2 is the misfit twin's cost.
- `report()` cost depends on the data as well as on size: suggestion rungs
  refit. A report row must use a fixed seed and a fixed plan, or its call
  count moves with the rungs taken.
- The probe scripts the auditors used beyond the two committed ones lived in
  a session scratchpad and are gone. The fix sketches here are theirs,
  checked against the code but not built.

*Next.* Build task 1, the harness, with its self-tests. Then build task 2's
Tier A rows as strict `xfail`s, because each Tier A fix wants its row first.
A3 and A4 are the cheapest high-value fixes (one call, one dedup), and both
showed equal output on 2026-12-08. They should be the first fix WPs task 4
files.
