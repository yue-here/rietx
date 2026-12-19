# WP-2360 — a time-of-flight bank's derivative bases, with named peak slots (TOF analytic columns, R1)

Milestone: unscheduled · Status: ⬜
Track: The specimen is not an angle, and the neutron follow-through
Depends on: #2018 (one time-of-flight PR at a time); #2140 (decisions 1, 2, 3 and 4); 2351 soft (the numpy `scaled_exp1` split, merged in #2278)
Priority: P3 2026-12-09 — was P2 (the shared input #193's solve cost, partition and Pawley refusals and the analytic bank columns all wait on); down a rung: waits on #2018 and on #2140's rulings

## Goal

`CompiledTOFModel.derivative_bases` returns Ω and one plane per named shape slot for GSAS types 1 and 3. The
slots are ∂Ω/∂pos, ∂Ω/∂α, ∂Ω/∂β and ∂Ω/∂σ², plus ∂Ω/∂γ for type 3. All come from one expansion, with the value
bit-identical to the forward, on the padded `BatchLayout`. The peak tuple's slots are named on both arms.
`analytic_jacobian` stays `False`: this WP builds the bases and their consumers' seam, not the columns.

## Context

Rung R1 of issue #2140. The architecture paragraph there is the design. In short: the X-ray arm's
`derivative_bases`, chained through per-reflection scalars, with a per-kind `value_and_partials` seam that #1067's
W1 later registers.

- **What exists.** `profiles/tof.py` ships `back_to_back_gaussian_derivs`, `_lorentz_derivs` and
  `back_to_back_pseudovoigt_derivs`, tested against central differences in `tests/test_profile_tof.py`. Nothing
  else calls them. Their value equals the forward Ω bit for bit on every POLARIS phase array measured
  (`max|H − Ω| = 0`), and computed with Ω they cost 1.04–1.12× Ω alone. `CompiledTOFModel.derivative_bases`
  raises (`forward_tof.py:1115`).
- **The slot trap (Rule 5 *Convention*).** A bank's `phase_peaks` returns `(pos, α, β, σ, γ, intensity)`
  (`forward_tof.py:858`). The X-ray chain gathers positions 0..3 as position, two widths and intensity
  (`least_squares.py:1732–1735`). Reused positionally, it would read σ as the intensity, every bank column would
  come back wrong, and nothing would raise. About twenty call sites read `phase_peaks` positionally
  (`report/satellites.py:121` unpacks a four-tuple). A convention that lets the likeliest mistake pass in silence is
  a convention found wrong, so the slots are named everywhere in one change. `_peak_chain_at` then iterates the
  model's declared slots, so the X-ray sums stay bit-identical. It also passes `component=`, which a bank's
  `phase_peaks` does not take, and that is handled here.
- **σ² as the Gaussian slot** (#2140 decision 2). The d-laws are linear in σ², so a forward difference of
  `phase_peaks` is exact in it. The σ slot carries the √'s secant error (2.2e-7–2.5e-7 on the sig columns against
  < 1e-9 elsewhere) and an unbounded slope as σ² → 0. `phase_peaks` computes σ = √max(var, 0) today
  (`forward_tof.py:738`).
- **γ = 0** (#2140 decision 3). `back_to_back_pseudovoigt_derivs` refuses it, saying a one-sided limit "no source
  gives" (`profiles/tof.py:567–571`). The closed form's right-hand limit is finite and matches a one-sided
  difference to 2e-8. A free γ coefficient at 0 compiles to type 3, so the refusal is reachable from a fit. The
  limit replaces it, and the docstring's reason is corrected.
- **The σ clamp.** The forward clamps σ at 1e-4 µs (`profiles/tof.py:119`, `_gauss_parts` at `:381`), but the
  `*_derivs` use the unclamped σ (`:428`). They are made consistent here. The face that keeps a fit off the clamp
  is WP-2361.
- **Layout** (#2140 decision 4). Padded `BatchLayout` planes, so `accumulate_planes`, the Pawley block and the report
  read one shape on both arms. Measured pad R·w_max / Σ width: 1.00–1.50× on five POLARIS banks and WISH bank 4.
  The kernel loops only each row's own width, as `bases_sym` does.
- **Consumers.** `SolveCost.from_model`, `structure_intensity_partition` and the Pawley block read
  `derivative_bases` (our comment on #193, 2026-12-07). Each consumer None-checks a kind that declares no
  partials.
- **The kind seam.** A pulse kind supplies `slots` and `value_and_partials`, or declares none and stays on
  whole-model FD. Types 1 and 3 are written here, and W1 of #1067 registers the seam.
- **Rule tiers.** Physics only: the partials follow from VD82 and TCH87. The γ = 0 limit and the slot naming are
  arithmetic and convention, with no new judgement and no default.
- **Prototype.** `proto/tof_analytic/b_kind_chain.py` (kind objects, bases, chain, on a synthetic bank) and
  `measure_bank.py` (the bank chain on POLARIS) on the fork branch `proto/tof-analytic-20261209`. Its layout is
  flat and its slots positional. Both depart from this design.

### Inherited

## Non-goals

- `analytic_jacobian = True` and the columns (WP-2362). Atom columns (WP-2363). Kernels (WP-2364).
- The σ² face (WP-2361).
- Kinds beyond types 1 and 3, and α as a rate or a time constant (#1067's W1, #2140 decision 8).

## Tasks

- [ ] Named slots on `phase_peaks` and `PhasePlanes`, both arms; every positional reader moved in this change. The
      X-ray Jacobians and every golden are bit-identical.
- [ ] `profiles/tof.py`: σ² partials (∂/∂σ² = ∂/∂σ / 2σ); the γ = 0 right-hand limit in place of the refusal; the
      partials made consistent with the σ clamp.
- [ ] A per-kind `slots` / `value_and_partials` for types 1 and 3.
- [ ] `CompiledTOFModel.derivative_bases`: Ω and the slot planes on the padded layout, from one expansion.
- [ ] `_peak_chain_at` iterates declared slots and handles a bank's `phase_peaks` signature; consumers None-check.
- [ ] Tests (below). Skill: none until the columns land (WP-2362); the bases are internal.

## Acceptance

- Ω from the bases is bit-identical to the forward on every TOF test bank.
- Each plane is within 1e-7 of Σ|terms| of a five-point central difference, on a grid including γ = 0 and σ² at the
  floor. Positive arm: a flipped Lorentzian sign must fail.
- Exchange symmetry ∂/∂α(dt; α, β) = ∂/∂β(−dt; β, α).
- Σ I·Ω scattered equals `evaluate` bit for bit (#193's row), with a positive arm on a CW pattern.
- Off state: every TOF golden bit-identical. The X-ray Jacobians are bit-identical across the slot refactor.

```sh
.venv/bin/python -m pytest tests/test_profile_tof.py tests/test_tof_refine.py tests/test_batched_forward.py -q
.venv/bin/python -m pytest tests/test_cross_backend.py -q
.venv/bin/python -m ruff check src tests examples
```

## References

- Von Dreele, R. B., Jorgensen, J. D. & Windsor, C. G. (1982). *J. Appl. Cryst.* **15**, 581–589. https://doi.org/10.1107/S0021889882012722
- Thompson, P., Cox, D. E. & Hastings, J. B. (1987). *J. Appl. Cryst.* **20**, 79–83. https://doi.org/10.1107/S0021889887087090
- Issue #2140; #193 (the three refusals the bases unblock); #1067 (the kind registry).

## Handover log

- **2026-12-09** — created from issue #2140 (rung R1). Yue agreed to WP files for this track (via Michael,
  2026-12-09). No open WP owns the bases: WP-2328 is T-2/T-3's follow-ups and WP-2318 the absorption factor.
