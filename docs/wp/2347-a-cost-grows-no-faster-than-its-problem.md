# WP-2347 — a cost grows no faster than its problem: the scaling guard, and the audit it starts from

Milestone: unscheduled · Status: 🔄 2026-12-08 — audit done (handover entry), guard not built
Track: A large cell
Depends on: —
Priority: P2 2026-12-08 — a scoping WP others wait on: the six Tier A fixes below each want this WP's guard row before they land, and the maintainer asked for the guard (2026-12-08)

## Goal

Every entry point whose cost depends on a problem size (atoms, reflections,
points, free parameters, history nodes, patterns) has a fast-tier test row.
Each row asserts that the cost grows no faster than the exponent it declares.
The cost is measured by a deterministic proxy, never a clock. Today's
violations land as strict `xfail` rows, so each fix flips one.

## Context

**Why.** The maintainer found that the report's strain extraction grows as n²
and takes orders of magnitude longer than the fit on a large cell (2026-12-08).
A rietx user had already reported slowdowns on one (WP-2317). Nothing in the
suite sees this class of defect. The fast tier runs small cells, where an n²
term costs milliseconds. The bench (`examples/bench_refinement.py`) measures
one size per case, so it reports a cost and never its growth. This WP's
2026-12-08 audit found about 30 such sites (§ The inventory below, measured in
the handover entry). Six of them reach minutes, hours or out-of-memory at
realistic sizes on paths every fit or every edit takes.

**The constraint the design starts from.** `tests/CLAUDE.md` § Budgets in
tests: a wall-clock budget in a test is a runaway guard, never a timer, and a
time ratio is still a load sensor under `-n auto`. The 2026-12-08 audit
measured this directly. On a loaded 4-core box, one 2250 × 424 `gelsd` took
4.9 s under default OpenBLAS threading and 0.08 s with
`OPENBLAS_NUM_THREADS=1`. The same probe's end-to-end `report()` times under
load were non-monotonic in size (13.2, 10.0, 139, 83 s at 12, 24, 48, 96
atoms) and orderly when idle. So the guard measures **counts**, not seconds.

**The guard: three deterministic proxies, an exponent, and a declared bound.**

| proxy | how | what it catches |
|---|---|---|
| Python call count | a `sys.setprofile` counter (or cProfile's total), around the call | Python-level loops: A3, A4 `site_orbit`, A6, B6, B7, B10, B11 |
| peak allocation | `tracemalloc` peak over the call. numpy registers its buffers: an n×n float64 reads 2.0 MB at n = 500 and 8.0 MB at n = 1000 (checked 2026-12-08) | dense matrices: A1's design, A2's windows, B5, B8 |
| dense-factorisation flops | a test-only shim over the `np.linalg`, `scipy.linalg` and `rietx.optimize.lapack` entry points that records each call's operand shapes and sums the textbook count (m·n² for `lstsq`/QR, n³ for `eigh`/`cholesky`) | BLAS-level work whose memory stays linear: A1, A5, the triple `eigh` (Tier C) |

Each is identical across runs on one tree, so a row can assert on it under any
load. A row runs one entry point at three sizes (k, 2k, 4k). It fits the
log-log slope of each proxy and asserts the slope is at most the bound it
declares. The row also names the bound's reason: "linear in reflections", or
"the covariance is p³: intrinsic". An intrinsic cost then reads as declared,
never as missed, in the spirit of `_audit`'s "every number has an owner".
Sizes stay small, with seconds per row, because the exponent is what is under
test. So the rows belong in the fast tier. The shapes are synthetic builders:
a P1 cell with N atoms and V = 12·N Å³ (`docs/wp/2347-probe/size_sweep.py`),
the bench's `_bigcell_*` builders at several 2θ limits, a generated history
tree, and a generated `SeriesResult`.

**What a proxy cannot see, stated so it is not over-read.** A pure numpy op
looped O(n) times over O(n) arrays shows as linear calls and linear peak
memory, but costs n² time. Only total bytes allocated would show it, and
`tracemalloc` gives a peak, not a sum. Counting allocations through
`tracemalloc` snapshots per call is the candidate. Decide in task 1 whether
it is cheap enough, or name the gap in the harness docstring.

**The inventory (2026-12-08 audit).** Ranked by who pays and how badly. "R"
marks a finding read off the code and not timed. Every timing is a single run
on the platform named in the handover entry. The fix sketches are the
auditors', and none is built.

*Tier A: minutes, hours or out-of-memory at a realistic large size, on
common paths.*

| # | where | cost as written → achievable | who pays | owner |
|---|---|---|---|---|
| A1 | `report/strain.py:190 _strain_errors` | 4 dense `gelsd` on an npts × 2·n_refl design per phase: O(npts·n_refl²) time, about 3·npts·2·n_refl·8 B memory → overlap-cluster solves, or banded or sparse QR | every `report()`, ×stages under `stage_reports=True` | WP-1335 (folded 2026-12-08) |
| A2 | `model/forward.py:381 window_fwhm_mult` at `schemas.plan.CLOSING_WINDOW_TOL = 1e-3` | a pure Lorentzian window of ±318 FWHM (k = 1/(π·tol)), a mean window of roughly 38 % of the pattern: O(n_refl·n_points) → an O(FWHM) core plus an analytic or coarse-grid far tail | every report (`report/__init__.py:249 _reading_models` compiles a closing twin), `predict()`, simulation, `seed_phase_scales`, a closing stage | WP-1335 (folded 2026-12-08), WP-2222 is the closing stage's default |
| A3 | `refine.py:5469 _prepare_table(restore=True)` frees one path per `set_vary` call; `params/vector.py:4468 set_vary` and `:4526 _glob_reaches` fnmatch literal paths; `:3315 _rebuild_derived` adds sparse rows one at a time | O(p·E) fnmatch plus p rebuilds per verb → one `set_vary(paths)` reporting per-path hits, a literal-path dict lookup, and one sparse matmul for the derived block | every `parameters()`, `set_vary`, `set_values`, `tie*`, `hold`/`unhold`, `add_parameter`, `run_stage` and GUI read; `replay` (`refine.py` ~14613); `MultiParameterTable.set_vary` per pattern | this WP's task 4 |
| A4 | `crystallography/symmetry.py:1175 site_orbit` step 4, a Python O(\|G\|·m) coset loop; `:1905 generate_reflections` images all 192 operations of an F group (48 distinct) plus the ± stack | per atom, many times per CIF read, table build and compile → a vectorised \|G\|×\|G\| periodic compare (`wyckoff.stabilizer_rotations` should call `_snapped_stabilizer`); `np.unique(concat(Rᵀ, −Rᵀ))` before the einsum, as `lattice_coincidences` already does | every CIF read, `ParameterTable` build and stage compile in a high-symmetry group | this WP's task 4 |
| A5 | `optimize/identifiability.py:221 exchangeability_scan` | one `lstsq(Jf, col)` per held candidate, re-factorising the same N×p `Jf` that `block_projection_r2` has just taken a QR of → one multi-RHS solve, or β = R⁻¹Qᵀc | every fit's answer stage (`check_guards(scan_exchangeability=True)`) | this WP's task 4 |
| A6 | `identifiability.py:110 top_correlations` (every p²/2 pair as a Python tuple, fully sorted); `strategy/staged.py:2781 _correlation_findings` (a Python double loop) | O(p² log p) in Python, every stage → `np.triu_indices` + `argpartition` + a vectorised threshold mask | every stage of every fit; joint fits at p in the thousands (`joint.py` ~3553, ~3771) | this WP's task 4 |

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

**Rule tiers.** The guard adds no physics and no default. Each row's declared
exponent is a statement about an algorithm, either intrinsic (the textbook
count) or a target the fix must meet, and its reason says which. No action
rietx takes changes, so Rule 1's kinds do not apply. Every fix the inventory
hands off is a speed change under DESIGN-RULES Rule 5 *Arithmetic accuracy*.
It leaves the model as it was. One that only regroups arithmetic is verified
at fixed parameters, with its goldens re-pinned in the same change (B3, A1's
cluster split). One that moves a number (A2's tail truncation) needs the
maintainer's ruling first. Two were checked bit-identical on 2026-12-08: A4's
reflection dedup (same `hkl` and `multiplicity`) and A3's single `set_vary`
call (same free set).

### Inherited

(none)

## Non-goals

- The fixes themselves, beyond filing or folding them (task 4). Each fix
  lands under its owner's WP, with this WP's row flipped from `xfail` there.
- The large-cell solver costs WP-2314, WP-2315, WP-2316 and WP-2317 own.
- Indexing's search, which is combinatorial by design and budgeted.
- Any wall-clock assertion (§ Context).
- BLAS thread oversubscription (the 60× above). It is an environment effect,
  not an algorithm's. Where it is written down (a `threadpoolctl` limit around
  the report's solves, or a skill row) is task 4's to place.

## Tasks

- [ ] **1. The harness, `tests/scaling.py`.**
  - `measure(fn) -> Cost(calls, peak_bytes, flops)` and
    `assert_exponent(build, sizes, proxy=, max_exponent=, reason=)`, with the
    flop shim installed and removed around the call.
  - Self-tests: an n² builder reads about 2 on each proxy that sees it, and a
    linear one about 1; two runs give identical proxies; the shim restores
    every name it patched (`test_bench_refinement.py`'s scaffold test is the
    precedent).
  - Decide the total-bytes question (§ Context).
- [ ] **2. The rows, `tests/test_scaling.py`.** One row per Tier A entry point:
  `structure_from_cif` + `compile_model` + `ParameterTable` (atoms, and an Fm-3m
  group), `generate_reflections` (d_min), `report()` (reflections × points),
  `parameters()` and `set_vary` (free paths, with and without a rigid body),
  `exchangeability_scan` (held candidates), and `check_guards` (p). Each
  current violator is `xfail(strict=True)`, naming its fix's owner. Tier B rows
  where a builder is cheap: `RefinementTree.summary()` (nodes),
  `SeriesResult.trajectory` (patterns × paths), `geometry()` (atoms),
  `structure3d.build` (drawn atoms).
- [ ] **3. The rule.** One line in `tests/CLAUDE.md` § Budgets in tests: a
  size-dependent cost is guarded by an exponent on a deterministic proxy,
  never by seconds, with this WP as the pointer. A `--sweep` mode for
  `examples/bench_refinement.py` (time against size per phase) is optional,
  so a speed WP can quote an exponent.
- [ ] **4. Hand off the inventory.**
  - A1 and A2 are folded into WP-1335 (2026-12-08).
  - B12 and Tier C's Le Bail items need nothing: WP-2316 already records the
    dense Hessian and measures `_partition_terms` and `np.add.at`.
  - File, or fold after a `grep -rln` for an owner: A3 (table rebuild), A4
    (symmetry), A5 + A6 + Tier C's triple `eigh` (identifiability), then Tier B
    by module. Each new WP cites its row from task 2.
- [ ] Tests: the harness self-tests and the rows above. Quote the fast
  selection's count move (+N) and the added tests' seconds
  (`python -m tests.added_test_times`).
- [ ] Skill: none expected. The guard is internal, and no fix changes a call
  an agent makes. Revisit if task 4 places the BLAS-threading note in the
  skill, which it may, since its source (OpenBLAS's own threading guidance)
  is outside rietx.

## Acceptance

`tests/test_scaling.py` runs in the fast tier. Every row either passes at its
declared exponent or is a strict `xfail` naming its owner. The harness
self-tests show the proxies identical across two runs.

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m pytest tests/test_scaling.py
.venv/bin/python -m ruff check src tests examples
```

## References

- `tests/CLAUDE.md` § Budgets in tests: why seconds are not the measure.
- WP-1335 (the report's cost), WP-2222 (the closing stage), WP-2314 to WP-2317
  (the large cell).
- Probes: `docs/wp/2347-probe/strain_scale.py` (A1) and `size_sweep.py`
  (end to end).

## Handover log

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
