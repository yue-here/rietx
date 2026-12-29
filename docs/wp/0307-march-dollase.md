# WP-0307 — March-Dollase preferred orientation

Milestone: v0.3 · Status: ✅ 2026-07-23
Depends on: —

## Goal

Refinable single-axis preferred-orientation correction (March-Dollase) as an
intensity multiplier per reflection, with the geometry convention documented
by physics rather than by sign.

## Context

March-Dollase multiplies each reflection's intensity by

    P_hkl = (1/M) Σ_ops [ r²·cos²α + sin²α / r ]^(−3/2)

with α the angle between the preferred-orientation axis and the reflection's
scattering vector, r the refinable March coefficient, and the sum over the
reflection's symmetry-equivalent orbit — reuse the frozen orbit/multiplicity
machinery in
[`crystallography/symmetry.py`](../../src/rietx/crystallography/symmetry.py)
rather than recomputing equivalents. **Reciprocal-space symmetry action is
Rᵀ**; this matters for the orbit on non-cubic cells (the comment in
symmetry.py explains why).

Convention trap to document in the docstring: r < 1 and r > 1 correspond to
platy versus needle habit *depending on whether the geometry is reflection or
transmission* — the correction is not sign-symmetric across geometry. Follow
the package rule and document it **by physics** (which habit, which geometry),
not by letter. Codes disagree here; a reader must be able to tell what our r
means without running an experiment.

Placement: a per-phase optional PO block in
[`schemas/structure.py`](../../src/rietx/schemas/structure.py) with the axis
as integer hkl indices and `r` as a refinable `Parameter`. r must be bounded
positive — use the softplus transform already used for widths and scales
(`params/transforms.py`), since hard lower bounds stall TRF.

The Jacobian column is analytic: P_hkl is a smooth closed form in r, and the
per-reflection intensity chain in
[`model/forward.py`](../../src/rietx/model/forward.py) is exactly where the
existing scalar-derivative chaining happens. Add it there, not as FD.

Correlation warning worth surfacing: PO correlates strongly with occupancies
and with ADPs (all three scale intensities in Q-dependent ways). The FitReport
Layer 1 already does hkl-grouped intensity analysis with an
axis-angle→March-Dollase template — check whether refining r resolves what
Layer 1 was pointing at, and keep the correlation guards live.

## Non-goals

- Spherical-harmonics texture (Von Dreele 1997) — v2 fence; March-Dollase is
  the single-axis approximation and should say so.
- Multi-axis / two-component PO models.

## Tasks

- [x] Per-phase PO block (axis hkl + refinable r, softplus-bounded) in the
      structure schema; JSON round-trip test
- [x] `P_hkl` over frozen symmetry orbits in the intensity chain; docstring
      documenting the habit/geometry convention by physics
- [x] Analytic ∂P/∂r column chained into the Jacobian; FD agreement test
- [x] Staged-plan slot (PO turns on late, with/after the intensity terms)
- [x] Tests: r = 1 is exactly the no-correction case (identity check); a
      synthetic PO injection is recovered within esds; correlation with
      occ/Biso surfaced by the existing guards
- [x] Confirm the FitReport Layer-1 March-Dollase template points at the
      injected axis on the synthetic case

## Acceptance

r = 1 reproduces the uncorrected pattern to machine precision; a synthetic
March-Dollase injection is recovered within esds and the Layer-1 hkl-grouped
analysis identifies the correct axis.

```sh
.venv/bin/python -m pytest tests/test_preferred_orientation.py -q
```

## References

- Dollase (1986) J. Appl. Cryst. 19, 267 — March model in Rietveld refinement.
- March (1932) Z. Krist. 81, 285 — the original distribution.

## Handover log

- **2026-07-22** — created from the ROADMAP split; not started.
- **2026-07-23** — **done.** Shipped `model/preferred_orientation.py`
  (`march_dollase_factors` / `_and_dr`, orbit-averaged P_hkl over a flat
  `orbit_layout`; identity at r=1 to machine precision; convention documented
  by physics — reflection geometry r<1 ⇒ platy with axis=plate normal, sense
  flips in transmission). Orbits frozen at stage compile via a new
  `symmetry.reflection_orbits` (orbit size == multiplicity, tested); the angles
  follow the cell through G*. P folded into `phase_peaks` **base** (ahead of the
  extinction multiply — both commute; extinction's x still uses raw |F|²) and,
  critically, into `_structural_intensity_grad` so the analytic coordinate/ADP
  columns carry P (hidden-Jacobian guard — they miss by ~25% at r=0.75
  otherwise; tested with PO+coords+ADP+extinction all live vs full-model FD).
  r is `phases.i.preferred_orientation.r` (softplus, default 1.0/vary=False);
  its analytic ∂P/∂r column (`po_intensity_grad` → `_po_column`, routed by
  `_PO_PATH` before the generic scalar-chain) matches FD to ~1e-6. Staged slot
  `preferred_orientation` sits after `biso`, before `extinction` in
  `mccusker_structural`.
  - **Layer-1 axis diagnostic** (`report/texture.py`, `analyse_texture` →
    `FitReport.texture`, computed *before* the maturity gate since texture is a
    common cause of immaturity). It extracts a per-reflection multiplicative
    correction (Le Bail-style partition of the residual, overlap-deconvolved by
    calc share) and grid-searches (axis, r) with a **free positive scale**,
    scoring by the fraction of intensity-misfit variation the March model
    explains. Two traps found & handled: (1) in high-symmetry crystals
    ⟨cos²α⟩ ≡ 1/3 for every reflection, so the *linear* template is useless —
    the full nonlinear P(r) is required, and `_equivalent` compares full P
    patterns, not ⟨cos²⟩; (2) a negative scale fits the anti-pattern (wrong r's
    mirror), so s>0 is enforced. On rutile (tetragonal — clean c-axis signal;
    cubic LaB6 barely shows single-axis PO, which is *why* it's not used) it
    nails [001] at r_est=0.500, R²=0.999 from an uncorrected fit; recovery of a
    free r gives 0.5004±0.0004, Rwp 0.62→0.08.
  - Gotchas for the next session: texture detection needs a *converged non-PO
    fit* to give a clean residual (a crude single-scale match leaves
    profile/background junk that caps R² ~0.35). Cubic single-axis PO is
    genuinely weak/ambiguous — don't tune the thresholds to force it, it's
    physics. `analyse_texture` is Rietveld-only (Le Bail/Pawley intensities are
    empirical). No Layer-2 `ActionKind` was added (the vocabulary is versioned;
    out of scope) — the diagnostic reports the axis, acting on it is left to a
    future WP if wanted.
- Acceptance: `.venv/bin/python -m pytest tests/test_preferred_orientation.py -q`
  → 19 passed; full suite green; ruff clean.
- **2026-12-29** — a cubic phase needs a start away from r = 1, and the help, the schema, the texture guide and the skill
  now say so (ghostshift runner, branch `night-1228-trials`). The orbit mean of P₂ is zero in a cubic class,
  so the pattern is stationary at r = 1 and a fit from the default ends at 1.0000 with an esd near 1e13 and no
  diagnostic. Simulated NaCl, axis (1 1 1), made at r = 1.8: GoF 1.89 from 1, 1.03 and r 1.8007(52) from 1.1, and 1.64 in the
  other basin from 0.9. The report's `march_coefficient` started r in the right basin for r = 0.6, 0.8, 1.3 and
  1.8. On COD 2300380's calculated curve r goes from 1 to 1.54 and Rwp from 0.081 to 0.053. A test pins both halves.
  *Not done:* a stage that takes that start itself (settled in the second round below).
- **2026-12-29 (second round)** — the fit says that r cannot move (same runner and branch, draft PR #2703).
  In a cubic phase with r at 1, `FLAT_DIRECTION` names r alone, its esd is `None`, and the advice gives the start.
  It was 1.0000 with an esd near 1e13 and no finding.
  The test is an exact count of the invariant symmetric tensors of the group (`march_flat_at_one`), equal to
  "cubic" in every setting gemmi lists. Where it holds and r is 1 to the last bit of the factor, the column's data rows are written as zeros
  (`least_squares.flat_march_columns`), the rule an origin's slide already had. A joint fit and a variable driving r
  inherit it. *Settled by Claude*: a new code was the alternative, and `FLAT_DIRECTION` already means "the data do not fix this".
  jax and torch are not installed here, so their rows did not run; the zeros are written after either returns.
  *Measured for the default, in scratch.* The start was scored on the declared axis after `mccusker_structural` with r at 1.
  NaCl was about 54 wt % and Fe about 7 of a mixture with untextured Si, Cu Kα₁, 2e4 counts at the peak, axes (1 1 1) and (1 0 0), three noise draws each.

  | made at r | right side | r stays 1 | wrong side | wt % moved from the fit at r = 1 |
  |---|---|---|---|---|
  | 0.6, 1.8 | 24 of 24 | 0 | 0 | NaCl 5 to 13, Fe 0.2 to 3.2 |
  | 0.8, 1.2, NaCl | 11 of 12 | 0 | 1 | 0.7 to 1.7 |
  | 0.8, 1.2, Fe | 7 of 12 | 0 | 5 | 0.3 at most |
  | 0.9 to 1.1 | 15 of 48 | 13 | 20 | 0.4 at most |
  | 1 (NaCl, 8 draws) | none to be on | 8 of 16 | none | 0.1 at most |

  On the untextured specimen r moved by 0.07 at most and 2.5 of its esds at most, and Rwp by 0.002 percentage points.
  A wrong side is a tie the data cannot break: near r = 1 the pattern depends on (r − 1)² alone.

  *No stage takes the start by itself. Settled by Claude after a blind check, on the table above.* For a mild texture the
  data do not tell the two sides apart: iron was right in 7 of 12, and one specimen made at 0.8 was fitted at 1.36(5). That is
  Rule 1's second kind, so the package ranks and the caller picks. The checker first picked the automatic start and
  withdrew it on these numbers. The strongest argument against: at a strong texture the start was right in 24 of 24, and a caller
  who ignores the message keeps an NaCl fraction 5 to 13 wt % off. The advice therefore asks for a fit from *each* side of 1, with the report's
  `march_coefficient` as the first start, since one start alone passes on the same wrong side.
