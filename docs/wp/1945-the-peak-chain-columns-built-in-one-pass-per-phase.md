# WP-1945 — the peak-chain columns of a Jacobian built in one pass per phase

Milestone: unscheduled · Status: 🔄 2026-12-20 — every task landed, bit-identical (PR #2202); settled to close at the measured gain (fit 1.06-1.12× against the 1.2× this WP set), so a close-only pass is next
Track: Candidates — named on a use case, not yet on a measurement
Depends on: 1938 soft (it rewrites `decode` and the FD step that tasks 3-5 batch; task 1 needs nothing)
Priority: P3 2026-12-12 — cost only, no user at the wall: the batch landed bit-identical at 1.06-1.12× on the fit, short of the 1.2× this WP set; WP-2314's acceptance measurement no longer waits on it

## Goal

A Jacobian builds its peak-chain columns in one pass per phase over every
column that touches the phase. `CompiledModel.phase_peaks` takes a leading
column axis, and today's one-column call is the K = 1 case of it. Every column
stays bit-identical, so no golden moves, and the trigger and cpd-1a fits get
at least 1.2× faster.

## Context

### The seam

`optimize/least_squares.py::_make_jacobian` builds a Jacobian column by
column. A column whose path `model.scalar_chain_supported` claims goes to
`_peak_chain_column`, which does all of this once per column:

1. θ_c + h (`fd_step`), then one full `table.decode`.
2. For each phase `_affected_phases` names, one `phase_peaks` call at the
   perturbed values.
3. Four `BatchLayout.gather`s (position, w₁, w₂, intensity onto the rows),
   the finite-difference coefficients, `_require_basis`.
4. One `accumulate_planes` scatter, which is the kernel tier's `accum`.

`phase_peaks` (`model/forward.py`) builds its per-reflection blocks through
`_memo`, each keyed on the scalars it reads: `cell` (d and 2θ per line),
`f2` (|F|²), `aniso`, `pos`, `widths`, `lp`, `abs`. Then it assembles the
intensity once per emission line. Which blocks a column rebuilds depends on
its family:

| family | paths | rebuilds |
|---|---|---|
| width | `instrument.profile.{u,v,w,x,y}`, `phases.N.{gauss,lor}_{size,strain}` | `widths` |
| position shift | `instrument.zero_shift`, `instrument.geometry.sample_{displacement,transparency}` | `pos` |
| cell | `phases.N.cell.*` | everything downstream of d |
| Biso | `phases.N.atoms.M.biso` | `f2` |
| line weight | `instrument.source.lines.N.weight` | the intensity only |

### Why the seam costs what it does

WP-1121 § Findings 4 measured the regime. The blocks run over 98-282
reflections a phase, and a `phase_peaks` call in which every memo slot hits
still costs 562 ns per reflection. The cost is numpy dispatch, which neither
fusion nor threading reaches: WP-1115's compiled tier bought 1.03× here
against 2× and 11× on the plane seams. 1121 named the lever ("fewer, larger
numpy calls") and no WP took it. This WP is that lever.

The probes this section names lived in `1945-prototype/`, deleted once
[examples/bench_batched_columns.py](../../examples/bench_batched_columns.py)
replaced them (task 9). `git show eb3fca424:docs/wp/1945-prototype/<probe>.py`
reads one.

### Measured shares, 2026-10-11

One timer around `_peak_chain_column` and one around the scatter inside it
(`shareprobe.py`), two fits a case after a warm
one.

| | trigger | cpd-1a | nac |
|---|---|---|---|
| fit, loaded machine | 6.8-7.2 s | 2.7-2.8 s | 0.62 s |
| peak-chain columns in the fit | 5151 | 3446 | 214 |
| their work, scatter excluded | 36.3-36.6 % | 39.6-40.0 % | 12.2 % |
| their scatter | 0.17-0.18 s | 0.06-0.07 s | 0.006 s |

The whole-fit seam split (`examples/bench_compiled_kernel.py --seams`) put
the perturbed `phase_peaks` alone at 27-28 % of trigger, 29 % of cpd-1a and
10 % of nac.

### The prototype, 2026-10-11

`batchprobe.py` runs inside a real fit. At every
10th Jacobian (every 2nd on nac) it replays the fit's own peak-chain columns
two ways, interleaved three times, best of three each:

- **A, shipped**: `_peak_chain_column` once per column, the memo primed at
  the expansion point as `derivative_bases` leaves it.
- **B, batched**: one decode for every column (`table._C @ P + d`, the same
  CSR product `decode` makes, with one perturbed entry per column), then per
  phase one block build over a leading column axis for the width,
  position-shift and cell families. The cell family's |F|² is
  `structure_factors_squared` over hkl tiled K times. Every other family takes
  A's per-column call.

The scatter stays one kernel call per column in both arms and is excluded
from both times.

| | trigger | cpd-1a | nac |
|---|---|---|---|
| Jacobians sampled | 17 of 183 | 22 of 222 | 15 of 36 |
| columns compared | 514 | 356 | 110 |
| A → B | 0.233 → 0.099 s | 0.110 → 0.041 s | 0.031 → 0.028 s |
| ratio | **2.36×** (twice) | **2.67×** | 1.12× |
| largest \|A − B\| / max\|A\| | 0 | 0 | 0 |
| fit speedup, 1 / (1 − s·(1 − 1/r)) | **1.27×** | **1.33×** | 1.01× |
| ceiling if the column work were free | 1.57× | 1.66× | 1.14× |

By family on trigger:

| family | columns | A | B | ratio |
|---|---|---|---|---|
| width | 279 | 0.113 s | 0.025 s | 4.6× |
| position shift | 34 | 0.024 s | 0.005 s | 4.5× |
| cell | 160 | 0.080 s | 0.048 s | 1.7× |
| Biso and line weight, per column in both | 41 | 0.017 s | 0.018 s | — |

Four things the numbers say:

- **Every column was bit-identical**, 980 of 980, the cell family included,
  although its d comes from `einsum("ni,kij,nj->kn")` where `d_spacings`
  uses `einsum("ni,ij,nj->n")`. The builders already broadcast over a leading
  axis (`_width_block`, `_position_shift_deg`, `two_theta_deg`,
  `lorentz_polarization`, `structure_factors_squared` on tiled hkl), which is
  why the prototype is about 150 lines over them.
- **Half the batched cell time is |F|²** (0.025 of 0.048 s), and the
  prototype recomputes the orbit sums once per column. They do not depend on
  the cell. Sharing them across a batch would take trigger's columns from
  2.36× toward 3.2× (an estimate: the |F|² share set to zero).
- **A batch of one loses.** nac's cubic cell gives one column per group, and
  batching it cost 2× (0.005 → 0.010 s). Its unbatched columns, Biso among
  them, are 42 % of its column work.
- **The prototype refused**, and fell back per column on, every phase
  carrying preferred orientation, extinction, a magnetic split or a nuclear
  mask, or Le Bail or Pawley mode, every cell column whose `affected` is not
  its own phase, and any table with derived rows. Two things it did not
  handle at all: it skips surface roughness in the cell family's intensity,
  and it passes the expansion point's `aniso` to a cell column, which is
  wrong for a Stephens phase (Λ depends on d). The cell columns'
  bit-identity on all three cases says none of them carries either.

### The scalar memo never looks past two entries

`_memo`'s lookup compares `held[0]` and `held[1]` and nothing else, whatever
`_MEMO_DEPTH` is. Both the lookup and the docstring's claim that "depth 8 was
measured to build exactly the same 35 596 blocks as depth 2" landed in one
commit (08f09ad4, WP-1121). Under that lookup the measurement could not have
come out any other way.

It costs real rebuilds. A phase with two or more cell columns pushes the
expansion point out of a two-deep slot, so the next column of that phase
rebuilds every block at the expansion point. `missprobe.py`
prints it on trigger: at `phases.1.lor_size`, after `cell.a` and `cell.c`, the
slot holds the two perturbed cells and no third entry. Counted with
`colprobe.py`:

| trigger, in the columns | shipped (depth 2) | lookup scans, depth 4 | lookup scans, depth 8 |
|---|---|---|---|
| `lor_size` columns rebuilding cell and \|F\|² | 402 of 536 | 134 | 0 |
| `zero_shift` phase calls rebuilding widths | 557 of 676 | 503 | 119 |
| block-build seconds, all columns | 1.438 | 1.296 | 1.239 |

On cpd-1a the column block builds go 0.520 → 0.441 s at depth 8. That is
about 3 % of each fit. It is bit-neutral by the memo's own rule: a hit returns
the array a rebuild would build. Depth 4 still misses on trigger's
monoclinic phase, which has four cell columns, and still rebuilds widths in
503 `zero_shift` phase calls. So any depth is a tuning constant again, and
pinning the expansion point's entry would not be one. The batched path removes these
rebuilds from the columns it covers, so its 2.36× and this 3 % overlap.

### Design rules, decided at filing

1. **One authority.** `phase_peaks` gains the column axis, and the
   one-column call becomes K = 1 of it. A separate batched twin would be a
   second builder of the per-reflection chain, the miss the root CLAUDE.md
   names after WP-1103, and every later correction would have to land twice.
2. **Bit-identity per family is the bar.** Goldens do not move. The cell
   family's `einsum` is held to `d_spacings` by test, as is the batched
   decode to K decodes. Both agreed on every column measured, and nothing
   here shows why, so a test is what holds them. *(Built 2026-12-12: each
   cell column's d is its own `d_spacings` call, so no `einsum` needs
   holding; the batched decode is held by test.)*
3. **A group of one column takes the plain path.**
4. **Numpy only.** jax and torch build their Jacobians by autodiff
   (`_jacobian_for`) and never reach `_peak_chain_column`. `phase_peaks` is
   still traced code there, so its behaviour without a column axis does not
   change, and `tests/test_cross_backend.py` and the backend conformance
   suite stay green.
5. **Expansion-point blocks come from the memo, perturbed blocks never enter
   it.** A (K, n) block keyed on K perturbed vectors is the leak `_memo`'s
   docstring warns about, and its keys must stay plain floats.
6. **Every refused correction is covered or routed per column** by a named
   predicate, each with its own bit-identity case: the refusals and the two
   omissions in the prototype section above, plus wavelength columns
   (`cell_key` carries λ).
7. **The scatter stays one kernel call per column.** A two-dimensional `accum`
   is kernel work, owned by [1940](1940-the-kernel-tier-in-a-wheel.md)'s
   crate: 0.17 s of trigger.
8. **The invariants hold by construction**: no hkl list, window or node count
   changes (frozen-per-stage discreteness), and each column keeps its
   `_affected_phases` and `_require_basis` checks (an analytic branch claims
   what one name reaches).

### WP-1938 lands first

[1938](1938-every-parameter-refined-in-its-own-units.md) (PR #883) refines
in physical units, so `decode` loses its softplus and logit steps and the
default driver becomes LM. The batched decode follows whichever `decode` is
on main. 1938 also moves evaluation counts (1292 → 1065 residual evaluations
over twelve acceptance fits), so the shares above are re-measured after it
merges and before task 4. Task 1 touches neither file's hot path and can go
first.

### Inherited

- **2026-12-17, from [2374](2374-the-agent-written-tests-measured.md) (the planted-error
  measurement of the agent-written tests): `structure_factors_squared_columns` with an empty
  `PhaseSites` is reached by no test.** WP-2374 planted small errors, one at a time, in the
  lines PR #2202 wrote and ran every fast test that executes each line. Each error below
  changes a result or a message, and no test fails. These are missing tests: no defect was
  found in the code. The judge's reading of each, and the test that would catch it, are in
  `2374-measure/rulings/rulings-*.json` under the fault id. Line numbers are those of
  `4e4e190eb`. Checked on main at `28b7054f2` (2026-12-17): every faulted line is still
  there and none is caught by a test changed since (how: WP-2374's handover entry of that
  date).
  - `structure_factors_squared_columns` (`crystallography/structure_factor.py`, 2202-01 and
    -02, one change; medium confidence). The early return for `sites.n_asym == 0` can be
    inverted. No fit reaches it, so through a fit only speed changes. A direct call with an
    empty `PhaseSites` then raises where it should return zeros. WP-2374 counted it real
    under its protocol and noted that it reads as equivalent through any fit. Missing: the
    call the ruling gives, asserting a (2, 1) array of zeros, in
    `tests/test_batched_columns.py`.

- **2026-12-13, from WP-2314's acceptance measurement (PR #2211): PR #2202's effect,
  interleaved.** On `bigcell-structural`, main just before PR #2202 (2f563411e) against the
  merge (60f209a67), three runs each on one Mac: one Jacobian of the 117-column stage
  18.0-19.0 ms against 15.4-16.3 ms, of the 16-column profile stage 10.4-11.0 ms against
  8.0-8.7 ms. The fit ran 4.03-4.18 s against 3.86-3.96 s, with identical Rwp. WP-2314's
  entry of that date has the table.
- **2026-12-05, from WP-2314 (PR #2040): a batch of one-term columns over one
  phase's Ω has a scatter that keeps every bit.** `forward.accumulate_columns`
  takes a (columns, rows) block of coefficients and returns one pattern
  column per row, each bit-equal to the one-column `accumulate_planes`; the
  compiled tier runs the columns across the kernel pool. On
  `bigcell-structural` it cut the site columns' accumulation from 0.32 s to
  0.10 s of the fit. A one-pass-per-phase batch of peak-chain columns could
  use it where each column is one term. The four-term columns
  (`_peak_chain_column`'s intensity, position, width and mixing planes)
  cannot: the kernel adds a row's terms in turn at each point, so summing
  four one-term columns regroups the sums. Keeping their bits needs the
  same pool split over the existing four-term call.

- **2026-12-04, from WP-2314 angles 5-6: each |F|² the cell columns rebuild
  is now cheaper, with no number moved.** The structure
  factor builds every site's orbit images in one exponential and f₀ once
  per species (`structure_factor._site_block`, PR #2000), bit-identical on
  the numpy path. On `bigcell-structural` one call went from 10.4 ms to
  8.0 ms in a timed loop on a loaded machine. Under cProfile, which
  weighs the per-site python overhead the change removed, the 542 calls
  went from 7.0 s to 1.9 s. The entry below therefore overstates what sharing |F|²
  across the cell columns would now save: re-profile before sizing that
  task.
- **2026-11-28, from WP-2314 angle 2: most of the cell columns' cost is
  their structure factor.** On `bigcell-structural` (one cProfile run,
  darwin arm64, loaded machine, shares only) each cell column's
  `phase_peaks` rebuilt the whole |F|² at its perturbed d: 589 `_total_f2`
  calls, about 3 s of a 13 s profiled fit, and nearly nine tenths of every
  `_orbit_terms` call in it. So this WP's cell task gains most where it
  shares |F|² across the batch's cell columns. WP-2314's angles 5-7 would
  make each of those calls cheaper instead, with re-pinned goldens.
- **2026-11-28, from WP-2314 angle 4: the cell columns are now the largest
  peak-chain cost on a large structural fit.** A coordinate column whose
  reach crosses atoms (a co-sited tie, a named variable, a distortion-mode
  amplitude) now takes the analytic `least_squares._site_column`, as Biso
  and occupancy did after angle 3. On `bigcell-structural` (darwin arm64,
  one timed run per arm, quiet machine) that took the tied coordinate
  columns from 3.8 s of 7.3 s of Jacobians to 0.55 s of 3.9 s. The cell
  columns cost 1.26 s on both arms, about a third of what is left. So this
  WP's |F|² task is now the cell half alone, and it is the next large cost
  on that case.
- **2026-11-28, from WP-2314 angle 3: Biso and occupancy have left the peak
  chain.** In Rietveld mode a Biso or occupancy column is now analytic, built
  from the structure-factor cache (`least_squares._site_scalar_column`), when
  every path it moves is a Biso or occupancy row of one phase. So the "Biso
  columns batched" half of this WP's open |F|² task has no Biso column left
  to batch, except one whose tie reaches something else (a cell, a
  coordinate, a derived row) or a phase carrying a moment. Those still take
  the peak chain. The cell half of the task is unchanged. Re-scope that task
  before starting it.
- **2026-11-27, from WP-2314 (filed under WP-2317): the structural columns'
  structure factor has an owner now.**
  - On a 40-atom phase, `_structural_column` rebuilds A once per coordinate
    column, n_asym `_orbit_terms` per column. Each Biso/occupancy column this
    WP's FD chain builds pays a whole-phase |F|². WP-2317 probe 1 puts every
    `_peak_chain_column` (Biso, occupancy, cell and the rest alike) at 16.2 s of
    a 72 s Jacobian, against 53.5 s for the coordinate columns.
  - WP-2314 owns the per-evaluation structure-factor cache, an analytic or
    incremental Biso/occupancy branch, and everything that reassociates. This
    WP's task "|F|² orbit sums shared across a batch's cell columns, and Biso
    columns batched" keeps the bit-identical batch inside the one-pass design.
  - Read WP-2314's Tasks before starting that task: if its cache lands first,
    the batch may read the cache instead of building its own.

## Non-goals

- A compiled per-reflection chain. 1121 § Findings 6 declined it: it would
  recompile physics that has one authority today.
- The two-dimensional scatter (design rule 7).
- [1122](1122-compiled-peaks-buffer.md)'s element-volume lever, deferred to
  FPA.
- Any change that moves a column's bits. A faster |F|² that reassociates (a
  rank-one Biso update, say) is a different WP with a re-pin.

## Tasks

- [x] The memo looks up every entry it holds, and the expansion point stops
      being evictable by a run of columns: a pinned entry, or a depth with the
      measurement that sizes it. Correct `_memo`'s docstring (the depth-8
      claim, and the "earlier Jacobian" reading of the gap to an unbounded
      cache). Extend `tests/test_scalar_memo.py` with a phase of two cell
      columns that must hit at the expansion point. Bit-neutral, asserted as
      1121 asserted it: nfev, njev and Rwp unchanged on the four bench cases.
- [x] The A/B harness lands as `examples/bench_batched_columns.py` from
      `1945-prototype/batchprobe.py`, its arm B calling the package once
      task 4 lands.
- [x] One decode for every column of a Jacobian: one CSR product, bit-equal
      to K decodes, on whichever `decode` 1938 left.
- [x] `phase_peaks` takes a column axis, width and position-shift families
      first; K = 1 is today's call, a group of one takes it.
- [x] The cell family: d over a batch of reciprocal metrics, 2θ, positions,
      widths, |F|² on tiled hkl, Lp, absorption and the intensity assembly.
- [x] Each refused correction covered or routed per column (design rule 6).
- [x] Measured first, kept only if bit-identical: |F|² orbit sums shared
      across a batch's cell columns, and Biso columns batched.
- [x] Tests: `tests/test_batched_columns.py`, every family's batched column
      equal to the per-column one bit for bit on the trigger, cpd-1a and nac
      fixtures, plus one phase per refused correction. No golden is touched.
- [x] Delete `1945-prototype/` once the bench replaces it, and point this
      file's Context at the bench.
- [x] Skill: none. No number an agent reads moves.

## Acceptance

Bit-identity, gated:

```sh
.venv/bin/python -m pytest tests/test_batched_columns.py tests/test_scalar_memo.py tests/test_cross_backend.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

Speed, reported and never gated (root CLAUDE.md: wall clock is a range):

```sh
.venv/bin/python examples/bench_batched_columns.py "$PWD" trigger 10
.venv/bin/python examples/bench_batched_columns.py "$PWD" cpd-1a 10
.venv/bin/python examples/bench_refinement.py --cases trigger,cpd-1a,nac --repeats 5
```

The column work at least 2× faster on trigger and cpd-1a. Run back to back
with main's tree, trigger and cpd-1a at least 1.2× faster, and nac inside
main's own range.

## References

- [1121](1121-per-reflection-cost.md) § Findings 4-6: the dispatch-bound
  regime, the lever, and the memo this WP corrects.
- [1115](1115-compiled-kernel-spike.md): the compiled tier, 1.03× on this
  seam.
- [1940](1940-the-kernel-tier-in-a-wheel.md): the kernels, and the scatter.
- [1938](1938-every-parameter-refined-in-its-own-units.md): `decode` in
  physical units.

## Handover log

### 2026-12-20 — settled: close at the measured gain (ghostshift runner, decision-funnel batch)

The open question was whether to close this WP short of its speed target or keep it open to
find the rest of the column cost. The 2026-12-12 entry left it to the maintainer. No trigger
sends it there: the 1.2× target was set by the Claude session that filed this WP, and the
maintainer's 2026-11-27 speed instruction was given for the large-cell track only. No user
waits on it, and every column is bit-identical, so the answer changes nothing a user sees.

- **Settled by Claude under the decision funnel's step 3 (`docs/rulings.md`), checked
  blind.** Close at the measured gain, with the shortfall stated in the closing entry. The
  blind checker picked the same, as a clear call. Grounds: rietx closes a WP below its own
  speed target with the gap recorded (WP-1121, WP-1404), and the design ethos files no WP for
  a cost nobody has located. Alternatives weighed: keep the WP open to hunt the remaining
  column cost; close and file a new WP for it.
- The closing entry carries the profiling step from the 2026-12-12 entry as its Next, so a
  later session can reopen the work if a user reports the wait.
- **Next:** a close-only pass (narrative to the release record, ✅, index).

### 2026-12-12 — tasks 2-10: width, shift and cell columns built per phase in one pass (PR #2202)

A Jacobian now builds its width, position-shift and cell columns together.
It decodes them once and calls `phase_peaks` at most twice per phase. Each
column used to decode and call once on its own. Every column is the same
bytes as before, at every Jacobian of the trigger, cpd-1a and nac fits, so no
golden and no fitted number moves. The cell columns also share their
structure factor's orbit sums, which read no d-spacing. The fit is 1.07×
faster on trigger, 1.06-1.12× on cpd-1a and unchanged on nac. This WP's
acceptance asked for 1.2× on the fit and 2× on the column work, so it stays
open. The peak-chain columns alone gain 1.37× on trigger, 1.58× on
`bigcell-structural` and nothing on cpd-1a. A ghostshift runner did this work.
Task 7's Biso half has nothing left to batch, since WP-2314 made those
columns analytic. Task 10 needed no skill change.

*Done.*

- **One decode.** `least_squares._batched_decode` forms C·[θ + h_k e_k]ₖ
  over only the rows the batch moves, row for row the CSR product `decode`
  makes per column. A test holds the bytes.
- **`phase_peaks` takes a column axis.** `forward.ColumnBatch` is a dict
  whose varied entries are (K, 1) arrays. While a memo key is computed, a
  read of a varied entry raises `_BatchedRead`. That block is then built for
  all K columns and never stored. Every other block is the pinned expansion
  point from task 1.
- **Cell columns.** Each column's d is its own `d_spacings` call, stacked.
  `structure_factor.structure_factors_squared_columns` builds the orbit sums
  once and each column's amplitudes at its own d. A phase with an
  anisotropic site takes one structure factor per column instead.
- **Two batches per phase.** The code review found that one cell column in a
  batch made every cell-keyed block an array. That rebuilt |F|² for the
  width and shift columns beside it (29 builds against 5 on the fixture).
  The columns moving a phase's cell now take their own batch.
  `test_a_cell_column_leaves_the_others_on_the_memo` counts the builds.
- **Refusals are named** in `_batch_admits`: derived rows, an instrument
  shift equation, peak equations, a magnetic family on a phase reached, and
  for a cell column March-Dollase, texture, evaluated extinction or a
  moment. Each routes per column and has a case in
  `test_the_refused_corrections_route_per_column`.
- **The scatter stays one call per column** (design rule 7).
- `examples/bench_batched_columns.py` is the A/B bench. The prototype
  directory is deleted; `git show eb3fca424:docs/wp/1945-prototype/<probe>.py`
  reads one.
- `_COLUMN_BATCH_MIN = 2` has an `invariant` row in `rietx._audit`. The
  generality judge held it. It held `_batch_admits` too, as a dispatch
  between byte-equal paths.

*Measured* on darwin arm64, python 3.12.10, numpy 2.5.5, `[dev]` venv. Each
run held the ghostshift suite lock on a shared machine (load average 25-31).

- **Fit wall**, `bench_refinement.py --cases trigger,cpd-1a,nac --repeats 3`,
  main (0e7584db7) and this branch alternated three times, best-of-3 ranges:

  | case | main | branch |
  |---|---|---|
  | trigger | 2.48-2.57 s | 2.32-2.41 s |
  | cpd-1a | 1.14-1.18 s | 1.03-1.12 s |
  | nac | 0.31-0.34 s | 0.30-0.31 s |

- **Peak-chain columns alone**, `bench_batched_columns.py`, every 5th
  Jacobian of the fit, per column (A) against batched (B) interleaved, best
  of 3: trigger 1.36-1.37× (two runs), `bigcell-structural` 1.58× (one run),
  cpd-1a 1.01-1.02×, nac 0.68×. Every sampled Jacobian was byte-equal to the
  fit's own. On nac most batches hold two or three columns, too few to repay
  the batch's fixed cost. Its fit wall did not move. A cProfile of nac's
  widest batch (seven columns) shows B 10 % faster.
- **Fast selection**: 17853 passed, 536 skipped, 31 xfailed, no failures
  (`-n auto --dist loadgroup -m "not slow"`, same venv and platform). The 10
  added fast tests take 0.81 s together. The slow whole-fit byte test passed
  on trigger, cpd-1a and nac.
- **Mutations**: scaling the batched gather or the shared-orbit d by
  (1 + 1e-15) fails the tests.

*Gotchas.*

- In `_memo`, a build inside the `except _BatchedRead` ran before the
  `finally` reset the keying flag, so the build raised too. The handler now
  sets the key to `None`, and the block is built after the `try`.
- `cell_key` turned a varied cell entry into a `float` outside the keying
  window. It raises `_BatchedRead("cell")` itself now.

*Next.*

- The speed acceptance is not met. Before more batching, profile where
  cpd-1a's column time goes, since its batch gains 1.01× there. The
  candidates are the per-column scatter (design rule 7 keeps it one call per
  column) and the derivative bases, which this WP did not touch. If the rest
  is the scatter, WP-2314's `accumulate_columns` keeps the bits only for
  one-term columns (see Inherited), so a four-term pool split is the route.
  Closing at the measured gain instead would be the maintainer's call, since
  the targets are this WP's own.
- WP-2314's acceptance measurement can run, since the cell columns are
  batched.
- The generality judge noted that a per-phase correction added to
  `phase_peaks` later is admitted by default. A builder that reduces across
  the whole array would then mix columns silently. A check listing the
  corrections a compiled phase carries would close it, failing on one
  `_batch_admits` does not name. Not built: no such correction exists now.
- Not batched: a cell column on a phase with March-Dollase, texture,
  evaluated extinction or a moment. Each needs its builder held to the
  column axis, with its own byte case.

*Settled by Claude* (each one a reviewer could take the other way).

1. Cell columns take their own batch per phase, under a measurement: 29
   against 5 |F|² builds on the fixture. The alternative was one batch per
   phase, which the review measured slower than per column.
2. `_COLUMN_BATCH_MIN` stays 2, although nac's two- and three-column batches
   lose at the column level. The ground is the measurement that nac's fit
   wall did not move. The alternative was a larger minimum, tuned on one
   dataset.
3. Task 7's Biso half is ticked as having nothing to batch, under WP-2314's
   record that those columns are analytic now. The alternative was leaving
   it open.

### 2026-11-16 — task 1: the memo pins the expansion point (PR #1603)

The scalar memo now keeps the point a Jacobian expands around, so a run of
columns can no longer push it out. The lookup also checks every key it holds,
not just the newest two. Nothing a fit returns moved, to the bit, on the four
bench cases. The memo builds 15-18 % fewer blocks on cpd-1a, cpd-2 and
trigger. On trigger, the 129 `lor_size` columns that rebuilt the cell block
and |F|² at the expansion point now rebuild none of it. This is a cost-only
change: the fit's wall clock stayed inside its run-to-run range, and no
speedup is claimed. Task 1 ran in its own PR, as the filing session asked.
Tasks 2-9 are untouched.

*Done.* Three changes in `model/forward.py`:

- **A pin per slot.** Each memo slot is a `_MemoSlot`: a `pin` plus a
  `recent` trail, still capped at `_MEMO_DEPTH = 2`.
- **`derivative_bases` sets the pin.** It runs its `phase_peaks` calls under
  `_pinning_expansion_point()`, a private `ContextVar` scope. The entry each
  lookup returns there becomes the pin. Only the next expansion point replaces
  it. If that entry is already on the trail, which is the case for an accepted
  step, it moves to the pin without a rebuild.
- **The lookup scans the whole trail,** most recent first.

The `_memo` docstring is rewritten: the depth-8 claim is gone, and the
"earlier Jacobian" reading of the gap to an unbounded cache is corrected. Four
tests in `tests/test_scalar_memo.py` replace "a third state evicts":

- two cell columns cannot evict the expansion point (its builders are
  counted, and positions are checked by object identity);
- the next expansion point takes the pin;
- the lookup finds the fourth key of four;
- the trail is bounded.

Positive arm: with `_pinning_expansion_point` swapped for a `nullcontext`,
the two pin tests fail. A read-only review subagent found no bug. Its one code
nit, an unused `_MemoSlot.__len__`, is removed (baa7d8e9f). It noted that
`test_the_memo_is_allocated_and_actually_used` depends on running first in
its module. That predates this change, it is safe under loadgroup today, and
I left it.

*Measured.* The replay script is
`replay.py`, committed with the review fix-ups on
2026-11-16. Rerun then on nac, it reproduced this branch's record field for
field (1752 builds). The logs are in the runner's scratch, not the repo. The
replay used `examples/bench_refinement.py`'s setups for nac,
cpd-1a, cpd-2 and trigger, with counters wrapped around `_make_residual` and
`_make_jacobian`. Main bc77a934e and this branch were run on the worktree's
`[dev]` venv, darwin/arm64, python 3.12, in place.

- **Bit-identity:** Rwp, status, residual and Jacobian evaluation counts,
  each stage's `n_iterations` and every refined value (as `float.hex`) are
  identical between main and the branch, at a trail depth of 1, 2 and 8.
  The counts are 53/48, 188/172, 284/258 and 90/82.
- **Block builds:**

  | case | main | branch |
  |---|---|---|
  | nac | 1818 | 1752 |
  | cpd-1a | 12042 | 10082 |
  | cpd-2 | 28040 | 23117 |
  | trigger | 11428 | 9724 |

  On trigger, depth 1, 2 and 8 build 9732, 9724 and 9631 blocks, so the
  trail stays at 2.
- **`colprobe.py` on trigger,** two runs per arm: `lor_size` columns
  rebuilding the cell block go from 129 of 172 to 0, and `zero_shift` width
  rebuilds from 183 to 0. Block-build seconds inside the columns:

  | case | main | branch |
  |---|---|---|
  | trigger | 0.386 s | 0.306-0.334 s |
  | cpd-1a | 0.197-0.223 s | 0.158-0.168 s |

- **Gates:**
  - ruff is clean;
  - `tests/test_scalar_memo.py` has 12 tests, 3 net new (4 written, 1
    of them replacing an old test);
  - workstation canary (`-n 4`, Linux x86_64, venv `rietx-py312`, tree 7ce7646cc):
    276 passed, 117 skipped, 4 xfailed;
  - workstation fast suite (`-m "not slow" -n 8 --dist loadgroup`, tree baa7d8e9f;
    origin/main had not moved, so this is the merged tree): 14853 passed, 280 skipped, 32 xfailed, 0 failed in 374 s (6.0 GB, 714 % on 8 cores). Main bc77a934e reads 14850 passed / 280 skipped / 32 xfailed in the other runs logged on that tree today, so passed+skipped moved by +3, exactly the net new tests. The four new tests cost 0.01 s together (`tests.added_test_times` on this run's junit);
  - `tests.reader_output` exits 0, unchanged.
- **Generality:** not triggered. `_audit.py` is untouched, and `_MEMO_DEPTH`'s
  row keeps its value and its tier ("invariant", since a hit is bit-equal).
  A pin adds no heuristic.

*Gotchas.*

- `1945-prototype/missprobe.py` reads a slot as a list and no longer runs
  against the new `_MemoSlot`.
- `colprobe.py` and `batchprobe.py` do not read slots directly. `colprobe.py`
  ran for the numbers above.
- Task 9 deletes the directory.

*Next.* Task 2, the A/B harness as `examples/bench_batched_columns.py`.
Before it, re-measure § Context's shares on main. Since 1938 the evaluation
counts are far lower: trigger's cold fit builds 82 Jacobians here, against
183 at filing. This task also removed the
expansion-point rebuilds that part of the prototype's 2.36× was recovering.
Then take tasks 3-8 in order.

### 2026-10-11 — filed from a sizing session

A session sized every speed lever left outside the kernels. This one is the
largest that nobody owns. On trigger and cpd-1a a third of the fit goes to
rebuilding per-reflection scalars once per Jacobian column, at a cost set by
numpy call overhead. A prototype built them once per phase across all of a
Jacobian's columns and reproduced every column bit for bit at 2.4-2.7×,
which projects to 1.27× and 1.33× on the two fits. The same session found
that the scalar memo has never compared more than two entries, so the
measurement its docstring cites for its depth could not have shown a
difference. Fixing that alone recovers about 3 % and moves no number.

*Why a new WP.* No open WP owns the column loop.
[1122](1122-compiled-peaks-buffer.md) is 🛑 and attacks element volume.
[1938](1938-every-parameter-refined-in-its-own-units.md) rewrites `decode`
and the driver, not the loop. [1940](1940-the-kernel-tier-in-a-wheel.md)
owns the kernels and the scatter. The memo fix shares this seam and fixture,
so it is task 1 here and not a WP of its own.

*Measured.* Every number in § Context. The worktree's `[dev]` venv,
darwin/arm64 (Apple M4), python 3.12.14, numpy 2.5.4, scipy 1.18.1,
rietx-kernels 1.2.0, `src` at b7df6a10. Another session's test suite loaded
the machine through most runs (load average 5-61), so the absolute seconds
are high. The ratios come from arms interleaved in one process, and the
trigger ratio held at 2.36× across two runs. The probes are in
`1945-prototype/`, each run from the repo root as
`.venv/bin/python docs/wp/1945-prototype/<probe>.py "$PWD" <case>`.
`colprobe.py` takes `MEMO_DEPTH=` and `MEMO_SCAN=1` from the environment.

*Next.* Task 1 on its own PR, since it needs nothing. Then wait for 1938 to
merge, re-measure the shares, and take tasks 2-8 in order.
