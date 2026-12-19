# WP-2362 — analytic Jacobian columns on a time-of-flight bank (TOF analytic columns, R2)

Milestone: unscheduled · Status: ⬜
Track: The specimen is not an angle, and the neutron follow-through
Depends on: 2360, 2361; #2140 (decision 6, the type-3 cross-backend row)
Priority: P3 2026-12-09 — was P2 (every bank fit pays whole-model FD: 67–104 s a five-bank POLARIS Jacobian, 14–15× more than chained columns); down a rung: waits on WP-2360 and WP-2361

## Goal

A bank whose kind declares partials gets analytic Jacobian columns through the X-ray scalar chain. That covers
profile and d-law terms, calibration (DIFC, DIFA, DIFB, TZERO), cell, size and strain, scale, extinction and
absorption, humps, and ties through C. Spectrum coefficients take their own exact branch or are declared FD. A kind
with no partials, and atoms until WP-2363, stay on finite differences.

## Context

Rung R2 of issue #2140.

- **The chain.** Each column is the per-reflection forward difference of `phase_peaks`, contracted with
  WP-2360's planes and scattered once per phase, as the X-ray `_peak_chain_column` does. Every d-law, the
  calibration, the cell and ties through C are reached without a hand-written derivative. Measured on five public
  POLARIS banks (scratch prototype, `main` at `96cd174eb`): one Jacobian takes 4.54 s against FD's 67.4 s
  (14.8×), and 7.05–7.34 s against 104.4 s in another session. The cell columns sit 3e-7–4e-6 from a central
  difference, against FD's 3e-5–5e-4.
- **What `_make_jacobian` must change for a bank**, each checked on `main` (#2140):
  - `analytic_jacobian = True` for kinds with partials (`forward_tof.py:486` is `False` today);
    `scalar_chain_supported` declares the reach (WP-1070's gate).
  - The per-channel spectrum × width factor is applied after the phase sum (`forward_tof.py:977–992`), so it
    multiplies every Bragg column.
  - The hump branch sits behind the TOF gate and calls `hump_partials(model.tt, …)` (`least_squares.py:3040`),
    which raises on a bank (`model.tt`). It moves above the gate and onto `model.grid`.
  - A bank has no `structural_grad_supported`, so the structural branch is guarded.
  - The scatter is widened to six terms in numpy (`compiled.MAX_TERMS = 4` stays for the compiled scatter until
    WP-2364).
- **The joint fit** inherits per-model columns. On #2018's head `_multi_closures` calls `_jacobian_for` per model,
  so nothing joint-specific is needed.
- **The cross-backend rule.** `test_cross_backend.py` has no TOF rows, and root `CLAUDE.md` says its configs "must
  grow whenever a new derivative path does". Type 1 and γ ≡ 0 get rows against jax. Type 3 needs no exemption:
  #2140 decision 6 was closed by #2286, which runs `scaled_exp1` through the backend `fori_loop` op. Its row runs on
  a bank cut to about one reflection per branch (on the full bank a Linux trace peaked at 9.3 GB for `jvp` and
  17.4 GB for `make_jax_jacobian`). This work package settles the `tzero` column's 2.5e-8 disagreement (window
  effect or reference limit) before it sets that row's tolerance.
- **Oracle.** A Richardson central difference, never FD (WP-1121).
- **Rule 5 *Arithmetic accuracy*.** Exact columns change no model, but they move every converged bank fit in its
  last digits, as on the CW arm. Bank goldens re-pin in this change, each move reported in esd.
- **Rule tiers.** No new judgement and no default: a derivative path whose off state is the instance's
  `analytic_jacobian = False`.

### Inherited

## Non-goals

- Atom columns through ∂|F|² (WP-2363). Kernels (WP-2364).
- Kinds beyond types 1 and 3 (#1067).
- Changing the iteration count or the solver. M1 (#2140) measures whether exact columns change it.

## Tasks

- [ ] `analytic_jacobian` and `scalar_chain_supported` on `CompiledTOFModel`, per kind.
- [ ] The per-channel factor on every Bragg column; the six-term numpy scatter.
- [ ] Humps above the TOF gate on `model.grid`; the structural branch guarded; spectrum coefficients exact or
      declared FD.
- [ ] `test_cross_backend.py` TOF rows: type 1, type 3 with γ ≡ 0, and type 3 per #2140 decision 6.
- [ ] Bank goldens re-pinned, each move in esd in the handover.
- [ ] Timing row: #2018's joint Jacobian chained against FD, and its confirming refit's iteration count against
      FD's (#2140 M1).
- [ ] Skill: the `references/tof.md` row on bank fit cost names analytic columns and which families stay FD.

## Acceptance

- Every column family is within 1e-6 of a Richardson central difference on a synthetic bank carrying ITYP ≠ 0,
  `intensity_basis="counts"`, a hump and a cross-phase tie, and on one public POLARIS bank.
- The WP-1070 gate test with a tie past the branch.
- The off state (`analytic_jacobian = False` on the instance) reproduces every earlier column bit for bit.

```sh
.venv/bin/python -m pytest tests/test_tof_refine.py tests/test_cross_backend.py -q
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #2140; #2018 (the joint fit whose cost is the case); #193 (the fence).

## Handover log

- **2026-12-09** — created from issue #2140 (rung R2). Yue agreed to WP files for this track (via Michael,
  2026-12-09). No open WP owns bank Jacobian columns.
