# WP-2356 — the identifiability screens cost one factorisation and one pass over the pairs

Milestone: unscheduled · Status: 🔄 2026-12-09 — claimed by @yue-here (ghostshift runner)
Track: A large cell
Depends on: —
Priority: P3 2026-12-08 — a cost-only item with no user at the wall: measured on synthetic sizes, and under 3 % of a staged fit on the bench's large cell at 117 free paths

## Goal

The exchangeability scan solves for all its held candidates in one
least-squares call, and the two correlation listings read the pairs with
array operations. Each lands with its guard, and every finding, row and
order is as it was.

## Context

**The defects** (WP-2347's audit, sites A5 and A6, measured 2026-12-08).

- *A5, the scan.* `optimize/identifiability.py::exchangeability_scan` runs
  at every fit's answer stage (`strategy/staged.py::check_guards` with
  `scan_exchangeability=True`). After `block_projection_r2` has projected
  every candidate onto the fitted span, the loop calls
  `lapack.lstsq(Jf, Jt[:, t_cand[i]], rcond=None)` once per held candidate
  for the partner loadings. Each call factorises the same N × p `Jf` again.
- *A6, the listings.* `identifiability.top_correlations` builds a Python
  tuple for every one of the p(p−1)/2 pairs and sorts them all to return the
  worst `k`. `staged._correlation_findings` walks the same pairs in a Python
  double loop to threshold them. Both run at every stage of every fit, and
  on a joint fit at p in the thousands (`joint.py`, the two call sites of
  those names).

**Measured** (repo `.venv` `[dev]`, Python 3.12, Linux x86_64, 4 cores,
single-threaded BLAS, one run each, synthetic inputs).

- A5: N = 50 000, p = 300. 0.87 s per candidate; ten candidates took 8.7 s in
  the loop against 0.97 s as one multi-right-hand-side solve.
- A6: `top_correlations` took 0.045, 1.18 and 13.3 s at p = 200, 1 000 and
  3 000. `_correlation_findings` took 0.005, 0.145 and 1.13 s.
- In a real staged fit of the bench's large cell (117 free paths) all of
  `check_guards` is 1 to 3 % of the wall time (WP-2347's second handover
  entry). The cost is at joint-fit sizes, which that measurement did not
  reach.

**The fix.**

1. *A5.* One `lapack.lstsq(Jf, Jt[:, cols])` with every surviving
   candidate's column as a right-hand side, then the same loading and
   partner arithmetic per column. `lstsq` with a matrix right-hand side
   solves each column against one factorisation, so β is the same to
   rounding. `block_projection_r2` has already taken a QR of the same
   matrix; reusing it (β = R⁻¹Qᵀc) saves the last factorisation too, and is
   worth it only if that function can hand its factors out without changing
   what it returns to its other callers.
2. *A6, `top_correlations`.* `np.triu_indices(n, 1)`, a finite mask, then
   `np.argpartition` for the worst `k` and a sort of those `k` alone. **The
   order of ties is part of the output**: today's `sorted` is stable, so
   equal |ρ| come out in (i, j) order, and |ρ| = 1.000 pairs are common.
   Sort the kept candidates on (−|ρ|, i, j), and take every pair tied with
   the k-th before cutting, or a tie at the cut returns a different pair.
3. *A6, `_correlation_findings`.* One mask `abs(corr) > threshold` over the
   upper triangle and `np.nonzero`, which returns row-major order, the
   order the double loop appends in. A `nan` pair fails the comparison in
   both forms. The `FLAT_DIRECTION_RHO` findings are a second mask over the
   same indices.

**The guards** (WP-2347 § The guard, site by site, and § Decisions, 3;
restated).

- *A5: a count.* Calls to `lapack.lstsq` during one `exchangeability_scan`,
  read with the wrapper `tests/test_report_cost.py::_counting_lstsq` uses
  (it patches `optimize.lapack.lstsq`, where the module looks the name up).
  The bound is at most one call at any number of held candidates. Today it
  is one per candidate. Run the row on the unfixed tree, where it fails, and
  say so (`tests/CLAUDE.md` § Guards that go quiet).
- *A6: a runaway ceiling.* The fix changes no call count and no output, so
  nothing can be counted. The row runs `top_correlations` and
  `_correlation_findings` on a random symmetric matrix at p = 3 000 under a
  wall-clock ceiling several times the fixed serial time and well under the
  unfixed one (13.3 s and 1.13 s before the fix). Before landing it, compare
  its serial time with the ceiling: if the ceiling is not several times
  larger the row is a load sensor (`tests/CLAUDE.md` § Budgets in tests).
  Run it once on the unfixed tree, where it fails.

**A third item rides along as a note, not a task.** D·JᵀJ·D is built and
`eigh`'d three times a stage: in the covariance (`statistics.py`, through
`equilibrated_eigen`), in `statistics.resolved_correlation` and in
`identifiability.soft_modes` (WP-2347 Tier C, read off the code and not
timed). `EquilibratedEigen` already exists to carry one decomposition
between callers. Take it up here only if a profile of a large joint fit
shows the three `eigh` calls; otherwise say in the closing entry that it was
left.

**Rule tiers.** A speed change under DESIGN-RULES Rule 5 *Arithmetic
accuracy*. A5 regroups arithmetic (one factorisation in place of k), so its
loadings agree to rounding and are verified at fixed parameters; a loading
that sat within rounding of `EXCHANGE_MIN_LOADING` could gain or lose a
partner, so the equality check compares the partner sets on the acceptance
fits and reports any that moved. A6 moves no number and no order.

### Inherited

(none)

## Non-goals

- What the listings report. WP-1460 groups a degeneracy's pairs into one
  finding and will rewrite `_correlation_findings`; WP-1990 puts the whole
  correlation matrix on the result. This WP changes neither the findings nor
  their fields.
- `_joint_answer_significance` and `_joint_scale_esds` (WP-2347 B2).
- A level for what the guards may cost (WP-2347 § Decisions, 2: none is
  set).

## Tasks

- [ ] The A5 count row, failing, then the one multi-right-hand-side solve.
  Partner sets compared on the acceptance fits.
- [ ] The A6 ceiling row, failing, then `top_correlations` with the tie
  order kept. A test with several |ρ| = 1 pairs at the cut.
- [ ] `_correlation_findings` as masks, with the finding lists equal in
  content and order on the fast suite's fits.
- [ ] Tests: the two guard rows, the tie test, the equality checks. Quote
  the fast selection's count move (+N) and the ceiling row's serial seconds.
- [ ] Skill: none. No call an agent makes changes.

## Acceptance

- Both guard rows pass, and the handover entry says each failed on the
  unfixed tree.
- `top_correlations` returns the same pairs in the same order as the sorted
  form on a matrix with ties at the cut.

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- WP-2347 (the audit, the guard's form, § Decisions 2 and 3) and its
  handover entries (the measurements above).
- WP-1063 (the exchange clause), WP-1056 (the listing measured once),
  WP-2028 (the joint fit's guards), WP-2050 (a `nan` pair), WP-1460 and
  WP-1990 (the listings' content).
- `tests/test_report_cost.py::_counting_lstsq` (the pattern for a count row).

## Handover log

- **2026-12-08** — created from WP-2347 task 1. No open WP owns the cost:
  WP-1460 and WP-1990 own what the listings say, and WP-1460 carries a line
  in its `### Inherited` pointing here.
