# WP-2359 — a bank's `scaled_exp1` evaluates each branch only on its own elements (TOF analytic columns, R0)

Milestone: unscheduled · Status: ⬜
Track: The specimen is not an angle, and the neutron follow-through
Depends on: #2140 (decision 7: an exception to one time-of-flight PR at a time; without it, #2018 first)
Priority: P3 2026-12-09 — was P2 (a bit-identical 2.5× on every type-3 bank evaluation and FD Jacobian, with #2018's refits waiting on it); down a rung: waits on the ruling in #2140, or on #2018 merging

## Goal

The numpy path of `profiles.tof.scaled_exp1` runs the power series only on the elements inside its wedge and the
continued fraction only on the rest. The result is bit-identical to today's `where` form, and a type-3 bank's
evaluation and FD Jacobian take about 2.5× less time. No number moves and no golden re-pins.

## Context

Rung R0 of issue #2140 (analytic Jacobian columns for time-of-flight banks). It is the only rung that is a pure
speed change and needs nothing else from the issue.

- **Where the time goes.** On a type-3 bank, Ω is 93–99 % of one evaluation and its Lorentzian half is 85–94 %.
  That half is two `scaled_exp1` calls per window point (`back_to_back_lorentzian`). Today `scaled_exp1` evaluates
  both branches on every element and selects with `where`. The 130-term series runs on every element, though only
  3–27 % of a bank's elements lie in the wedge (`|z| + Re z ≤ 8`, `|z| ≤ 60`). The Lentz loop then runs until the
  slowest element converges.
- **Why it is bit-identical.** Each element sees the same operations in the same order. The series runs on its own
  `z` (the `where` form feeds the same value through `zs`), and the fraction freezes each element once its own
  `|Δ − 1|` is below the tolerance (the `where` form does too). Only the elements that were thrown away stop being
  computed.
- **The traced backends keep the `where` form.** jax and torch need it for their gradients, and the function already
  branches on `numpy_backend` (`profiles/tof.py`, `scaled_exp1`). The split runs only on numpy.
- **Measured** (#2140's table; prototype `_scaled_exp1_split` and `proto/tof_analytic/bench_scaled_exp1.py` on the
  fork branch `proto/tof-analytic-20261209`, darwin/arm64, `main` at `96cd174eb`). `scaled_exp1` alone is
  2.4–3.6× faster on three POLARIS phases' window arrays and a synthetic set. `model.evaluate` is 2.5–2.8× faster and
  an FD Jacobian on POLARIS bank 1 2.5× faster. Every output is bit-identical, and the positive arm (one wedge
  element routed to the fraction) breaks the identity. Linux x86-64 was not measured. The numpy SIMD routines for
  complex `exp`, `log` and division may round differently per platform, but each element's arithmetic is the same
  in both forms on a given platform, so the identity is expected to hold there too. CI is where it is shown.
- **Rule tiers.** No rule is added. It is a speed change under Rule 5 *Arithmetic accuracy*: it regroups nothing,
  so it is verified at fixed parameters by bit identity.
- **The fence.** One time-of-flight PR at a time (ruled on #193, 2026-11-11). This WP opens beside #2018 only if
  #2140's decision 7 grants the exception. Otherwise it waits for #2018.

### Inherited

## Non-goals

- The derivative bases and analytic columns (WP-2360, WP-2362).
- Any Rust kernel (WP-2364).
- The 1e-4 Lorentzian window tolerance, the other lever on type-3 cost. It changes the model's arithmetic and needs
  its own measurement in esd (#2140, M5).

## Tasks

- [ ] `profiles/tof.py`: the numpy branch of `scaled_exp1` delegates to a split helper. Docstring: why it is
      bit-identical, and that the traced backends keep the `where` form.
- [ ] Tests: bit identity of `scaled_exp1` against a verbatim copy of the `where` form on synthetic arguments
      spanning both branches and the wedge edge, scalar and 0-d input included. A positive arm: a variant routing
      one wedge element to the fraction must differ. Bit identity of `model.evaluate` and of one FD Jacobian on a
      synthetic type-3 bank, with the change on and off.
- [ ] A timing row in this file's handover (POLARIS bank arrays or the synthetic bank, min–max).
- [ ] Skill: none. No call, output or default changes.

## Acceptance

`scaled_exp1`, `evaluate` and an FD Jacobian are bit-identical with and without the change, on every CI platform.
The positive arm fails as it should. Every TOF golden passes unchanged.

```sh
.venv/bin/python -m pytest tests/test_profile_tof.py tests/test_tof_refine.py -q
.venv/bin/python -m ruff check src tests examples
```

## References

- Abramowitz, M. & Stegun, I. A. (1964). *Handbook of Mathematical Functions*, 5.1.11 and 5.1.22. NBS Applied
  Mathematics Series 55. No DOI.
- Thompson, I. J. & Barnett, A. R. (1986). *J. Comput. Phys.* **64**, 490–509. https://doi.org/10.1016/0021-9991(86)90046-X
- Issue #2140 and its prototype branch (`proto/tof-analytic-20261209` on the fork).

## Handover log

- **2026-12-09** — created from issue #2140 (rung R0). Yue agreed to WP files for this track (via Michael,
  2026-12-09). No open WP owns this: WP-2328 carries T-2/T-3's follow-ups and no speed change.
