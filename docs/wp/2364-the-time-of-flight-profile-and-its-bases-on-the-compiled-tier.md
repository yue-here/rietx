# WP-2364 — the time-of-flight profile and its bases on the compiled tier (TOF analytic columns, R3)

Milestone: unscheduled · Status: ⬜
Track: The specimen is not an angle, and the neutron follow-through
Depends on: 2360 (the bases the kernel reproduces), 2362 (the columns it is timed on); #2140 (decision 5, the type-3 bar)
Priority: P3 2026-12-09 — a cost-only rung: a five-bank POLARIS Jacobian takes 0.96–1.02 s on one thread (0.35 s on eight) against 4.5–7.3 s in numpy; waits on WP-2360, WP-2362 and the bar

## Goal

Rust kernels `tof_omega` (Ω) and `tof_bases` (Ω and the slot planes) for GSAS types 1 and 3, and a scatter wider
than four terms under a new name, on the compiled tier's four rules. Type 1 is bit-identical to numpy. Type 3 is
within the bound #2140's decision 5 sets.

## Context

Rung R3 of issue #2140.

- **The tier's rules** (root `CLAUDE.md`, `model/compiled.py`). (1) The numpy path stays the oracle and the fallback,
  and `RIETX_COMPILED=0` keeps it exercised. (2) A serial row-range loop that releases the GIL, split on estimated
  work. (3) A stated bar: transcendentals to a bound, associations as written. (4) One path per process.
- **What type 3 needs.** e^z·E₁(z) in complex arithmetic needs `ln`, `atan2`, `sin`, `cos` and `hypot`, four
  transcendentals new to the model kernels. erfcx on the imaginary axis is real arithmetic (Weideman N = 32). Two
  independent transcriptions (prototype branch `proto/tof-analytic-20261209`, `kernels/src/tof.rs` and
  `tof_pv.rs`) both land 32–38 % bit-equal to numpy on Ω and ≤ 1.6e-13 of each plane's maximum. numpy's own complex
  multiply and log are not their textbook form, so the bit is out of reach without porting them. The numpy
  `scaled_exp1` is itself 2.1e-13 from a 30-digit reference.
- **The bar** (#2140 decision 5). The measure is Σ|terms| per plane (`compiled.py:84–86` states it for bases). It is
  set from one measurement owed (#2140 M3): every plane on POLARIS banks 2 and 4 and on a 500-set grid, with the bar
  at ten times the worst element. The alternative is respelling the numpy oracle in real arithmetic, which brings
  back the bit and re-pins every type-3 golden once.
- **Split.** `_spread` splits rows evenly (`compiled.py:453`), and a bank's rows differ in width by two orders. The
  split follows window points. `_NS_PER_ELEMENT` rows: about 190–280 ns a point for type 3 and about 90 for type 1,
  against 1.8–6.5 ns for the CW kernels.
- **ABI and version.** Adding kernels is a minor release, so `KERNEL_ABI` stays 1 and `accum`'s signature is not
  changed: a six-term scatter is a new name. `KERNEL_FLOOR` rises to the minor that adds them. A
  `wp2324-box-kernel` branch already takes 1.6.0, so this is 1.7.0 or later.
- **Measured** (prototype, darwin/arm64, against `main`'s numpy before WP-2351's `scaled_exp1` split, #2278). Type 3,
  the largest POLARIS bank-4 phase: 6.4–6.6× serial, 33× on 8 threads (faithful spelling). Type 1, WISH bank 4:
  0.8–0.9× serial, 3.7–4.1× on 8 threads, bit-identical. A five-bank chained Jacobian on kernel planes takes
  0.96–1.02 s on one thread and 0.35–0.36 s on eight. With that split in (WP-2351, on `main`), numpy's type-3 Ω is
  about 2.5× faster (measured on the prototype's split), and the margin shrinks by that much.
- **Rule tiers.** No new judgement: a speed setting verified at fixed parameters (Rule 5 *Arithmetic accuracy*).

### Inherited

## Non-goals

- A fused bases-plus-scatter kernel. Windows overlap, so rows cannot be split without changing the order of
  additions, which would make the output depend on the thread count.
- Kinds beyond types 1 and 3 (#1067: each lands numpy first).

## Tasks

- [ ] `kernels/src/tof.rs`: `tof_omega`, `tof_bases` for types 1 and 3, row range, GIL released; registered in
      `KERNEL_NAMES`.
- [ ] A six-term scatter under a new name.
- [ ] `compiled.py`: entry points that decline for a kind, a K or a layout they were not written for;
      `_NS_PER_ELEMENT` rows; a split on window points.
- [ ] The Σ|terms| measurement (#2140 M3) and the bar in `compiled.py`'s rule-3 list.
- [ ] Crate minor release and `KERNEL_FLOOR` (with the maintainer, `RELEASING.md`).
- [ ] Skill: none. The tier is invisible above `compile_model`.

## Acceptance

- Type 1 is bit-identical to numpy on every wheel.
- Type 3 is within the bar in Σ|terms| on every wheel.
- Threaded output equals serial to the bit.
- The whole fit stays within the tier's two runaway bars (θ in esd, the curve in σ).
- `RIETX_COMPILED=0` reproduces WP-2362 bit for bit.

```sh
.venv/bin/python -m pytest tests/test_compiled_kernels.py tests/test_tof_refine.py -q
RIETX_COMPILED=0 .venv/bin/python -m pytest tests/test_tof_refine.py -q
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #2140 and its prototype branch.
- Weideman, J. A. C. (1994). Computation of the complex error function. *SIAM J. Numer. Anal.* **31**, 1497–1518.
  https://doi.org/10.1137/0731077 (the erfcx rational form `faddeeva.py` already cites)

## Handover log

- **2026-12-09** — created from issue #2140 (rung R3). Yue agreed to WP files for this track (via Michael,
  2026-12-09). No open WP owns TOF kernels; WP-2324's box kernels are a separate crate addition.
