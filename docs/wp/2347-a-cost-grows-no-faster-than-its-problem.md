# WP-2347 — a cost grows no faster than its problem: a run that says where its time went, a bound that is counted, and the audit behind both

Milestone: unscheduled · Status: 🔄 2026-12-08 — audit done; plan revised the same day after a practice survey (second handover entry); nothing built
Track: A large cell
Depends on: —
Priority: P2 2026-12-08 — a scoping WP with a named user: the maintainer met the report's growth on a large cell and asked for a guard (2026-12-08); WP-1335 and the fix WPs task 6 files read its table and its bounds

## Goal

Three things exist when this WP is done.

- Every fit and every report records where its time went: seconds by part of
  the work, the counts beside them, and the remainder no part claimed.
- Each operation on a short named list declares an upper bound on a count,
  with its reason, and a fast-tier test counts and asserts it.
- The bench runs a whole session (read, build, fit, report, verbs) on a ladder
  of sizes and prints the same table for a person to read.

The audit's inventory (§ Context) is handed to fix WPs. No fix is built here,
and no level is set on what a part may cost (§ What is not decided here).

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
how most of the audit's findings came about. It is not what a user meets, and
two of the six worst are constants: A2's windows cover 38 % of the pattern,
and A3's rigid-body table rebuild takes 352 ms. So the instruments below are
aimed at the wait, on the user's own run. The count is how a cost that was
fixed stays fixed.

**The constraint.** `tests/CLAUDE.md` § Budgets in tests: a wall-clock budget
in a test is a runaway guard, never a timer, and a time ratio is still a load
sensor under `-n auto`. The 2026-12-08 audit measured this directly. On a
loaded 4-core box, one 2250 × 424 `gelsd` took 4.9 s under default OpenBLAS
threading and 0.08 s with `OPENBLAS_NUM_THREADS=1`. The same probe's
end-to-end `report()` times under load were non-monotonic in size (13.2, 10.0,
139, 83 s at 12, 24, 48, 96 atoms) and orderly when idle. So no test in this
WP asserts on a second.

**What practice does** (`docs/practice.md` § What a run costs, surveyed
2026-12-08 for this WP; each claim's mark is there).

- A program reports its own time. LAMMPS and GROMACS print a table by part of
  the work with every run, with counts beside the seconds, and GROMACS adds a
  "Rest" row for time no counter claimed. PETSc prints time and operation
  counts per stage. Among the Rietveld programs only GSAS-II splits its time,
  behind a debug switch.
- A timed benchmark is read by a person. NumPy, SciPy and pandas track timings
  and none fails a pull request on one.
- Where a number decides, it is a count: SQLite's cachegrind cycles, the Rust
  compiler's instruction counts.
- An operation's growth is stated as an upper bound on a count (the C++
  library, per function) and tested by counting (libc++ asserts
  `compared <= n * logn`). A slope fitted over several sizes is a profiler's
  report (Goldsmith et al. 2007; Google Benchmark). As a test assertion it was
  found only in two small packages.
- Unasked work at the end of a fit is what the last normal matrix gives:
  esds, R factors, a correlation list. A refit is requested. No program
  surveyed runs a default diagnostic pass like rietx's, so none sets a level
  for one.

**The design: three instruments.** The first finds a cost on a user's own run.
The second keeps a fixed cost fixed. The third shows growth before a user
meets it.

*1. The run's timing table.*

- **What.** One row per part of the work: seconds, calls, and the counts the
  part already holds (residual evaluations, Jacobians, factorisations). For a
  fit the parts are: compile, each stage's solve (the stage span exists),
  guards, covariance and esds, profile intervals, history commit, recording.
  For a report: the reading-model compile, Layer 0, Layer 1's bases, strain,
  the texture screen, background, microstructure, Layer 2. Task 1 fixes the
  lists by profiling, not from this paragraph. The part names are one closed
  tuple in one module, so a new part is one edit (`model/rows.BLOCK_ORDER` is
  the pattern).
- **The remainder.** Total minus the sum of the parts is its own row. A part
  that did not run is absent, and one that could not be timed is `None`,
  never 0 (DESIGN-RULES Rule 4).
- **Where it lives.** On `fit_end`'s data, beside `stage_report_seconds`
  (WP-1335's precedent: a new field on an existing kind moves no
  `EVENT_SCHEMA_VERSION`), and on an attribute beside the result for a caller
  with no stream. A report's table rides beside the report. Neither goes
  inside `RefinementResult`, `FitReport` or a history node: a companion rides
  beside an answer (WP-1303), and an answer that carries a clock no longer
  equals its own replay. No `status.json` or `/api/runs` row takes one either,
  since a row carrying a clock can never be told it has not changed (WP-1427).
- **Its own cost.** A per-stage charge is judged on the shortest fit
  (WP-1413). The timers are measured on `nac`, interleaved, with the bench,
  and the number goes in the handover entry.
- **Its kind.** A new output that reports a number and stops (Rule 1's third
  kind): whether a slow part matters depends on the user's case. No diagnostic
  code fires on it in this WP. An agent can write its next call from it, for
  example one `report()` in place of `stage_reports=True`.
- **Verification** (Rule 2). The parts and the remainder sum to the total
  exactly. Each count equals the one the record already carries
  (`StageResult.n_iterations`).

*2. A declared bound, counted.*

- **The form is libc++'s.** A row names an operation, what is counted, the
  bound as a function of a size, and the reason. Example: "`parameters()`
  builds the table once, at any number of free paths: a verb changes flags,
  not the table's shape."
- **What is counted** is a named primitive (table builds, `site_orbit` calls,
  factorisations of one Jacobian), or the Python-level calls inside the
  operation where the loop itself is the defect. Where the cost sits inside
  one library call (A1's dense solve), the counted quantity is that call's
  operand shape, recorded by wrapping the one entry point the module uses.
- **The assertion is exact where it can be.** A count that is constant in the
  size is asserted equal at two sizes. One that is affine is asserted to have
  equal first differences at three equally spaced sizes. Neither needs a
  constant of ours. Only where an upper bound is all that holds does the row
  write a constant, with its reason.
- **No fitted slope, no memory proxy, no flop ledger.** The first draft of
  this WP had all three. Practice asserts counts against a formula. A slope
  fitted at fast-tier sizes cannot see a quadratic term until it dominates
  the proxy, and its margin would be a number chosen by eye. § Non-goals says
  when to revisit.
- **A row lands with its fix**, green, in the fix's own PR. The rows this WP
  writes itself (task 3) are for operations the audit found already within
  bound (§ Checked and clean), so the helper is proved on passing rows and the
  clean list is pinned.
- **Precedent in the tree:** `tests/test_scalar_memo.py`'s counted memo, and
  the bench's `_counting` scaffold with its put-back test
  (`tests/test_bench_refinement.py`).

*3. The bench's session ladder.*

- `examples/bench_refinement.py --session` prints instrument 1's table for
  one session per case: read the structure, build the table, fit, `report()`,
  `parameters()`, one `set_vary`, `summary()`.
- `--sweep` prints the same over a ladder of sizes: bigcell at 2θ max 50, 70,
  90 and 120°; the P1 cell with N atoms (`docs/wp/2347-probe/size_sweep.py`);
  a rigid-body case; an F-centred case.
- The bench reads the run's own table and times nothing for itself, so the
  bench and a user's run cannot disagree about what a part is.
- It is read by a person. Nothing asserts on its seconds.
  `tests/test_bench_refinement.py` checks that the new modes build and print.

**What is not decided here: the level.** How much a verb or a default check
may cost is the maintainer's to rule, with task 5's table in hand. The two
questions, and what is known:

- *Bookkeeping.* Usability practice gives 0.1 s for a response to feel instant
  (Nielsen 1993; Google's RAIL, both in `docs/practice.md`). The question is
  whether that is the bar for a verb at the ladder's largest case.
- *Work the package adds on its own.* Practice sets no level. What the tree
  does today (read 2026-12-08): the report's refits are on request
  (`report.layer2.predict_then_verify`, `compare_rivals`);
  `stage_reports` is off by default; `attach_stationary_intervals` refits by
  default, but only for an angle the answer stage left out of its covariance.
  Unasked and not a refit: each stage's guards, the answer stage's
  exchangeability scan, the covariance. `report()` is a call, but it is the
  default reading path (`summary()`, the skill, the GUI) and one call bundles
  every analysis.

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
| A3 | `refine.py:5469 _prepare_table(restore=True)` frees one path per `set_vary` call; `params/vector.py:4468 set_vary` and `:4526 _glob_reaches` fnmatch literal paths; `:3315 _rebuild_derived` adds sparse rows one at a time | O(p·E) fnmatch plus p rebuilds per verb → one `set_vary(paths)` reporting per-path hits, a literal-path dict lookup, and one sparse matmul for the derived block | every `parameters()`, `set_vary`, `set_values`, `tie*`, `hold`/`unhold`, `add_parameter`, `run_stage` and GUI read; `replay` (`refine.py` ~14613); `MultiParameterTable.set_vary` per pattern | this WP's task 6 |
| A4 | `crystallography/symmetry.py:1175 site_orbit` step 4, a Python O(\|G\|·m) coset loop; `:1905 generate_reflections` images all 192 operations of an F group (48 distinct) plus the ± stack | per atom, many times per CIF read, table build and compile → a vectorised \|G\|×\|G\| periodic compare (`wyckoff.stabilizer_rotations` should call `_snapped_stabilizer`); `np.unique(concat(Rᵀ, −Rᵀ))` before the einsum, as `lattice_coincidences` already does | every CIF read, `ParameterTable` build and stage compile in a high-symmetry group | this WP's task 6 |
| A5 | `optimize/identifiability.py:221 exchangeability_scan` | one `lstsq(Jf, col)` per held candidate, re-factorising the same N×p `Jf` that `block_projection_r2` has just taken a QR of → one multi-RHS solve, or β = R⁻¹Qᵀc | every fit's answer stage (`check_guards(scan_exchangeability=True)`) | this WP's task 6 |
| A6 | `identifiability.py:110 top_correlations` (every p²/2 pair as a Python tuple, fully sorted); `strategy/staged.py:2781 _correlation_findings` (a Python double loop) | O(p² log p) in Python, every stage → `np.triu_indices` + `argpartition` + a vectorised threshold mask | every stage of every fit; joint fits at p in the thousands (`joint.py` ~3553, ~3771) | this WP's task 6 |

*Tier B: seconds to minutes, on narrower paths.*

| # | where | cost → achievable | owner |
|---|---|---|---|
| B1 | `forward.py:3813 texture_intensity_grad`, called per column | bypasses the `_memo` f2 slot and rebuilds the whole harmonic matrix K per column: n_tex·(SF + N·n_tex) → SF + N·n_tex | — |
| B2 | `joint.py:652 _joint_answer_significance` | rederives the same column set per (pattern, phase): O(H²·p) per stage → memoise per phase. `:616 _joint_scale_esds` builds dense n×n corr and covariance for diagonal blocks (R) | — |
| B3 | `model/geometry.py:551 _sigmas` | `einsum("ra,ab,rb->r")` with `optimize=False` is a naive C loop, ×3-4 per kind: O(n_atoms³) → `((g@cov)*g).sum(1)` or each row's ≤18 nonzeros. Not bit-identical (summation order) | — |
| B4 | `geometry.py:268 _neighbours` / `:181 _shell` | n_asym² pairs × m ops × 125 shifts (27 suffice after centring) → expand the images once, then a cKDTree or cell list | — |
| B5 | `gui/structure3d.py:1274 _bonds`, `:1526 _polyhedra` | dense n×n×27 translations; `owner.index` in a loop → periodic cKDTree | — |
| B6 | `crystallography/magnetic/supercell.py:951 _partition_into_child_orbits` (also ~1038, 1069, 1133, 1725) | O(N²) Python → a dict keyed by the rounded wrapped position | WP-1327's subsystem; not named there |
| B7 | `crystallography/twins.py:952 applied_twin_merges`; `cif.py:598 _sites_listed_twice` | uncached `site_orbit` per (merge, atom); gemmi per op per same-species pair → one cached orbit per atom through `structure_from_cif`, and a vectorised image compare | — |
| B8 | `magnetic/isotropy.py` ~2335 `_standard_child`; `representation/distortion.py` ~569, 586, 1751, 2025 | O(\|ops\|·N²), O(\|G\|·N³) worst case; a dense 3N×3N action per operation (R) → hashed permutations, and each action as (perm, 3×3 block) | — |
| B9 | `forward_tof.py` (~486 `analytic_jacobian = False`, ~1106) | whole-model FD per column with no memo in `phase_peaks`: p·(SF + all windows) → the CW arm's `_memo` first (R) | WP-2328's area; not named there |
| B10 | `history/tree.py:475 children()`, called per node by `:580 summary`, `__str__` and `gui/session.py:4353 tree_payload` | O(N²) in nodes, on every `/api/history` request → one parent→children dict per call; an ETag on the route | — |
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
**Rule tiers.** Instrument 1 is a new output of Rule 1's third kind: it
reports seconds and counts and takes no action. Instruments 2 and 3 add no
physics and no default. Each row's declared bound is a statement about an
algorithm, either intrinsic (the textbook count) or the target its fix met,
and its reason says which. Every fix the inventory hands off is a speed
change under DESIGN-RULES Rule 5 *Arithmetic accuracy*. It leaves the model
as it was. One that only regroups arithmetic is verified at fixed parameters,
with its goldens re-pinned in the same change (B3, A1's cluster split). One
that moves a number (A2's tail truncation) needs the maintainer's ruling
first. Two were checked bit-identical on 2026-12-08: A4's reflection dedup
(same `hkl` and `multiplicity`) and A3's single `set_vary` call (same free
set).

### Inherited

(none)

## Non-goals

- The fixes themselves, beyond filing or folding them (task 6). Each lands
  under its owner's WP with its own count row.
- A level on any cost, and a diagnostic code that fires on a slow part
  (§ What is not decided here).
- A fitted exponent, a memory proxy or a flop ledger. Revisit only if a
  regression gets past both a count row and the ladder, and record it here.
- Any wall-clock assertion (§ The constraint).
- The large-cell solver costs WP-2314, WP-2315, WP-2316 and WP-2317 own.
- Indexing's search, which is combinatorial by design and budgeted.
- BLAS thread oversubscription. A pool of fits is `docs/practice.md` § Inner
  threads in a process pool and the skill's batch page. A limit around the
  report's own solves is WP-1335's.

## Tasks

- [ ] **1. A fit's timing table.**
  - Profile `fit()` on `nac` and on bigcell to fix the part list, then time
    each part and the total, and emit the table on `fit_end` and on an
    attribute beside the result.
  - Tests: the sum identity; each count against the record's own; a cancelled
    fit and an internal trial (`telemetry=False`) behave as their events do
    today.
  - Measure the timers' cost on `nac`, interleaved, against WP-1413's budget.
- [ ] **2. A report's timing table**, the same way, one row per layer and per
  analysis. A `fit(stage_reports=True)` keeps `stage_report_seconds` as the
  sum of its rungs' totals.
- [ ] **3. The counting helper and the first rows.**
  - `tests/counting.py`: count calls to a named primitive, count Python-level
    calls inside an operation, record the operand shapes of one wrapped entry
    point. Each puts back what it patched.
  - Self-tests: two runs give identical counts; a deliberately quadratic toy
    fails its row with the message the row promises (`tests/CLAUDE.md`
    § Guards that go quiet).
  - `tests/test_cost_bounds.py`: rows for what the audit found within bound,
    from § Checked and clean: `decode`, `moving_paths` and `column_reach`, a
    history commit, `tail_events`.
- [ ] **4. The bench's `--session` and `--sweep`**, reading the tables of
  tasks 1 and 2, with the structure tests.
- [ ] **5. Measure, then ask.** Run the ladder alone on an idle machine and
  record the table in the handover entry. Put § What is not decided here to
  the maintainer with those numbers.
- [ ] **6. Hand off the inventory.** This does not wait for tasks 1 to 5.
  - A1 and A2 are folded into WP-1335 (2026-12-08).
  - B12 and Tier C's Le Bail items need nothing: WP-2316 already records the
    dense Hessian and measures `_partition_terms` and `np.add.at`.
  - File, or fold after a `grep -rln` for an owner: A3 (table rebuild), A4
    (symmetry), A5 + A6 + Tier C's triple `eigh` (identifiability), then
    Tier B by module. A3 and A4 first: both gave equal output on 2026-12-08.
  - Each fix WP names its row: the operation, what is counted, the bound and
    the reason. Tier B and C items with no measured user wait for task 5's
    table to show them.
- [ ] **7. The rule.** One line in `tests/CLAUDE.md` § Budgets in tests: a
  cost that depends on a size is guarded by a count against a declared bound,
  never by seconds, with this WP as the pointer. A design-test line in
  DESIGN-RULES Rule 4 (a new per-fit or per-verb cost says what it is charged
  against) is proposed to the maintainer with task 5, not written here.
- [ ] Tests: as listed per task. Quote the fast selection's count move (+N)
  and the added tests' seconds (`python -m tests.added_test_times`).
- [ ] Manual and skill: the two attributes are public, so
  `tests/test_manual_api.py` fails until each is documented or deferred, and
  the events page takes the new `fit_end` field. The skill takes one
  reference row keyed by the attribute's name.

## Acceptance

- A fit's and a report's parts and remainder sum to the total, exactly, in a
  fast-tier test.
- The timers' cost on `nac` is in the handover entry, measured interleaved.
- `tests/test_cost_bounds.py` runs in the fast tier, and its helper's
  self-tests include the row that fails on purpose.
- `bench_refinement.py --session --sweep` prints the table for the four
  ladders.
- The maintainer has the ladder's table and the two level questions.

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m pytest tests/test_cost_bounds.py tests/test_bench_refinement.py
.venv/bin/python examples/bench_refinement.py --session --sweep
.venv/bin/python -m ruff check src tests examples
```

## References

- `docs/practice.md` § What a run costs: unasked work, reported time, and a
  cost that grows (the survey this plan rests on).
- `tests/CLAUDE.md` § Budgets in tests: why seconds are not the measure.
- WP-1335 (the report's cost), WP-1413 (a per-stage charge is judged on the
  shortest fit), WP-2222 (the closing stage), WP-2314 to WP-2317 (the large
  cell).
- Probes: `docs/wp/2347-probe/strain_scale.py` (A1) and `size_sweep.py`
  (end to end).

## Handover log

### 2026-12-08 (2nd session) — the plan revised after a practice survey: the run reports its time, a bound is counted, the level waits for a ruling

The first plan guarded an exponent. This one aims at what a user meets, a
wait nobody chose, and takes its three instruments from what established
software does. A run prints where its time went. A fixed cost is pinned by a
count against a declared bound. The bench shows growth on a ladder of sizes
for a person to read. How much a verb or a default check may cost is left to
the maintainer, to rule once the ladder has numbers.

*Done.*
- Surveyed practice and wrote `docs/practice.md` § What a run costs (five
  agents; the quotes the conclusions rest on re-read by the lead; rows not
  reached are marked search excerpt).
- Rewrote Goal, Context's design, Non-goals, Tasks and Acceptance. The
  inventory, the clean list and the first entry's measurements stand as
  written.
- Updated WP-1335's Inherited entry: its last bullet named this WP's old
  exponent row.
- No code changed.

*What changed from the first plan, and why.*
- The three-proxy slope harness is gone. Practice asserts a count against a
  formula; a fitted slope is a profiler's report.
- "Every entry point has a row" became a short named list. The C++ library
  bounds named functions, and a universal claim could not be met.
- The fixes no longer wait for a row to exist first. A row lands with its fix.
- The run's own timing table is new, and first. The audit found the report's
  cost by hand; a table by part of the work would have shown it on the first
  large fit, and it shows constants an exponent cannot.

*Corrected on the way.* An earlier reading in this session had the report's
suggestion checks refitting by default. They do not:
`predict_then_verify` and `compare_rivals` are calls a caller makes. The one
default refit found is `attach_stationary_intervals`, for an angle left out of
the covariance. The first entry's gotcha "suggestion rungs refit" was not
re-checked against this.

*Next.* Task 6's A3 and A4 fix WPs can be filed at once. Task 1 is the first
build.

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
