# WP-2361 — a bank's Gaussian variance has a face where its columns are defined (TOF analytic columns, R1b)

Milestone: unscheduled · Status: ⬜
Track: The specimen is not an angle, and the neutron follow-through
Depends on: 2360 (the σ² slot and the clamp-consistent partials); #2140 (decision 3)
Priority: P3 2026-12-09 — a fit that frees a bank's sig terms can land on σ²(d) = 0, where the model is flat and the σ² columns are zero (a wrong-column row on a path few fits run); waits on WP-2360

## Goal

`tof_sigma_sq_inequalities` holds σ²(d) ≥ 1e-8 µs², the profile's own σ floor of 1e-4 µs, in place of today's
σ²(d) ≥ 0. A validator refuses a stored profile that starts below it, and the bound has an `_audit` row.

## Context

Rung R1b of issue #2140, decision 3.

- **Today.** `tof_sigma_sq_inequalities` (`optimize/least_squares.py:3295`) holds σ²(d) = sig0 + sig1·d² + sig2·d⁴
  ≥ 0 inside the step. The profile clamps σ at `_MIN_SIGMA_US = 1e-4` µs (`profiles/tof.py:119`). So on
  σ²(d) ∈ [0, 1e-8] µs² the model is flat in σ², and its σ² columns, FD and analytic alike, are zero or
  undefined. A central-difference reference there disagrees with itself by 22 % (measured on a synthetic bank,
  #2140). The default LM driver lands a value exactly on its bound, and a WISH bank 5 fit had sig1 at 0.
- **The invariant this meets.** WP-1938's rule (root `CLAUDE.md` § Invariants): a bound must be a value where the
  model and its columns are defined. A new parameter with a clamp at its bound needs a real floor plus a validator,
  and a bound on a combination is a `LinearInequality`, never a box. The X-ray twin is Γ_G² ≥ 1e-8.
- **What WP-2360 already did.** It made the partials consistent with the clamp. That is necessary but not sufficient,
  since columns on the clamped side are still zero.
- **Rule tiers.** Arithmetic (first kind): the face sits where the profile's own floor already is. No competent
  refiner would want a fit to stop on a flat direction. The number is the model's, not ours. `_audit` row:
  physics tier, with this WP named.

### Inherited

## Non-goals

- The γ inequality (`tof_gamma_inequalities`), which has no clamp.
- Changing the clamp itself.

## Tasks

- [ ] `tof_sigma_sq_inequalities`: σ²(d) ≥ 1e-8 µs² at every reflection's d, the floor taken from
      `_MIN_SIGMA_US` (one authority).
- [ ] A validator on `ProfileTOF` naming a stored σ²(d) below the face, and what a fit does with it.
- [ ] `_audit` row for the face.
- [ ] Tests (below). Skill: the `references/tof.md` width-floor row, if one exists, names the face.

## Acceptance

- A bank declared with sig0 = sig1 = sig2 = 0 and σ² free gives defined, non-zero σ² columns. This must fail on
  today's ≥ 0 row (the positive arm).
- A fit that never touches the floor is bit-identical.
- Any golden that moves is reported in esd.

```sh
.venv/bin/python -m pytest tests/test_tof_refine.py tests/test_audit_table.py -q
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #2140 (decision 3); WP-1938's bound rule (root `CLAUDE.md`).

## Handover log

- **2026-12-09** — created from issue #2140 (rung R1b). Yue agreed to WP files for this track (via Michael,
  2026-12-09). It amends WP-2146's σ² row (merged), so it is a new WP rather than a fold into a closed one.
