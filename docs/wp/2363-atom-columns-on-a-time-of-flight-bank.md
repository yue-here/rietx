# WP-2363 — atom columns on a time-of-flight bank (TOF analytic columns, R2b)

Milestone: unscheduled · Status: ⬜
Track: The specimen is not an angle, and the neutron follow-through
Depends on: 2362
Priority: P3 2026-12-09 — atom columns on a bank stay as accurate as FD and cost one |F|² per column until this lands (a cost-only row); waits on WP-2362

## Goal

A bank's atom columns (xyz DOFs, Biso, occupancies, Uᵢⱼ) come from ∂|F|²/∂p through the radiation-blind
`structural_f2_grads`, times the bank's intensity factors, instead of a scalar forward difference of |F|².

## Context

Rung R2b of issue #2140.

- **Today, after WP-2362.** Atom columns chain through Ω like every other family, but their per-reflection scalar
  is a forward difference of |F|², so they are no more exact than FD (1.9e-5 of the column norm on WISH bank 4).
  Every column also recomputes |F|² in `phase_peaks`, which on a single-phase type-1 bank is most of the chained
  Jacobian's time (6.5× chained against FD, 13.4× without it, WISH bank 4 with 18 atom columns).
- **The machinery.** `CompiledModel.structural_f2_grads` (WP-2314) is radiation-blind. `CompiledTOFModel` does not
  expose it. The bank's intensity carries the TOF Lorentz factor (d⁴), absorption and extinction, so
  ∂I/∂p = ∂|F|²/∂p × those factors, plus the extinction factor's own |F|² dependence.
- **Rule tiers.** Physics only.

### Inherited

## Non-goals

- Magnetic atom columns on a bank (T-6, #193).

## Tasks

- [ ] Expose `structural_f2_grads` on `CompiledTOFModel` and route the atom families through it, with the bank's
      intensity factors.
- [ ] Extinction: ∂I/∂F² ≠ I/F² handled.
- [ ] A cross-backend row for bank atom columns.
- [ ] Skill: none beyond WP-2362's row.

## Acceptance

As WP-2362: within 1e-6 of a Richardson central difference, plus a planted extinction-on case where ∂I/∂F² ≠ I/F²
and a cross-backend row. The off state reproduces WP-2362's columns bit for bit.

```sh
.venv/bin/python -m pytest tests/test_tof_refine.py tests/test_cross_backend.py -q
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #2140.

## Handover log

- **2026-12-09** — created from issue #2140 (rung R2b). Yue agreed to WP files for this track (via Michael,
  2026-12-09). Kept apart from WP-2362 so the columns land without the structural path.
