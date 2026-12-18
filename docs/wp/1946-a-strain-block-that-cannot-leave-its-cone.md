# WP-1946 — a strain block that cannot leave its cone

Milestone: unscheduled · Status: 🛑 2026-11-17 — no sum-of-squares form reaches the bar: brucite's physical optimum sits on the cone's edge
Track: What fires, and what stays silent
Depends on: 1938 (LM the default driver, and the measurement below); 1467 (the clamp's messages; closed 2026-11-02)

## Goal

The Stephens block refines through a form whose σ²(hkl) cannot be negative,
so no fit reaches the cone's edge. On round-robin brucite, five starts 1e-14
apart reach one answer under the default driver.

## Context

**Why** (WP-1938, 2026-10-11; macOS arm64, `[dev]`). LM holds σ²(hkl) ≥ 0 at
every reflection as a linear inequality (`least_squares.strain_cone_inequalities`),
and since WP-1938's D8 its step solves that inequality exactly. On brucite with
the block (`tests/test_acceptance_stephens.py`'s plan), 6 of 43 reflections
end exactly on the edge, σ² = 0. The width goes as √σ², so its slope from
inside is infinite there. Lifting any of the six raises the cost at every step
size, as √h: +0.0032 at 1e-6, +0.10 at 1e-3, +3.3 at 1. So each edge point is
a genuine minimum in that direction. The columns are forward differences
(`least_squares._peak_chain_column`). For an edge reflection a step in a
coefficient either enters the cone and reads the √ secant, about 1/√h, or
leaves it and reads exactly 0. LM then stalls `exhausted_fp64`. All five
starts end with the same six reflections on the edge, at costs up to 4e-5
apart: χ²_red 7.7177-7.7202.

**A floor was measured and declined.** Holding σ² ≥ ε²·M² (a minimum strain ε
for every reflection) makes the edge smooth. At ε = 1 ppm every stage ends
`ftol_runs` and five starts agree, χ²_red 7.74062688-7.74062689. That is 0.3 %
worse than the stall points. At 0.1 ppm and 0.01 ppm the stall returns, at
7.6999-7.7008 and 7.7359-7.7362. The basin moves with the floor's value, so
the floor would be a tuned constant. WP-1938 closed the stall as a recorded
exception instead (its D9).

**Prior art** (a survey on 2026-10-11). No code or paper found keeps σ² ≥ 0
during refinement.

- GSAS-II 5.8.4: `GSASIIstrMath.GetSampleSigGam` takes `np.sqrt(Sum)` with no
  guard (:3265), so a negative sum gives NaN. `GetSampleSigGamDerv` carries the
  1/(2√Sum) slope unguarded.
- TOPAS has no Stephens model of its own. Community macros compute
  `Sqrt(Max(mhkl,0))`, which is rietx's mask (`stephens.strain_width_deg`).
- FullProf's manual does not discuss a negative σ².
- Stephens (1999) derives σ² from a covariance matrix of the metric, which is
  non-negative by construction. The 15 grouped S_HKL that every code refines
  lose that guarantee.
- No diffraction paper was found that parameterises the quartic to stay
  non-negative. No source was found for a Cholesky form of anisotropic ADPs
  either.

**The idea.** Hilbert (1888) proved that every non-negative ternary quartic
form is a sum of three squares of quadratic forms. With v = (h², k², l², kl,
hl, hk), σ²(hkl) = ‖Lᵀv‖² for a 6×3 matrix L. That is 18 numbers less the
3 of a rotation of L's columns, which leaves 15, the dimension of ternary
quartics. (The count is the survey's, unchecked.) The isotropic seed
S = ε²·[M²] is rank one in this form. M = vᵀg with g = (G\*₁₁, G\*₂₂, G\*₃₃,
2G\*₂₃, 2G\*₁₃, 2G\*₁₂), so L's first column is ε·g and the others are zero.

**Open questions, in the order they could kill the idea.**

1. Symmetry. Each Laue class allows a subspace of S_HKL, derived from the
   operators (`crystallography/stephens.py`). The form must reach every
   non-negative member of that subspace and nothing outside it. Averaging the
   Gram form over the group is one route. It needs a proof per class, or a
   measured counter-example.
2. The rotation. L's 3-dimensional rotational freedom gives the solver flat
   directions. Fix it, e.g. a lower-triangular L, and check that this loses no
   member of the cone.
3. The corner at zero. A reflection whose width is exactly zero needs Lᵀv = 0.
   The width ‖Lᵀv‖ then has a V-shaped corner with finite slopes, where √σ²
   had an infinite one. Measure whether LM converges there before relying on it.
4. Reporting. S_HKL stay the quoted coefficients, derived from L. Their esds go
   through the whole covariance, as `model/geometry.py` does for a derived
   quantity (root CLAUDE.md).

**Licensing.** GSAS-II for concepts only. TOPAS through its manual only.

**A joint fit never seeds the block** (WP-1467's close, carried from WP-2002,
PR #1113; still true on 2026-11-17 at `7b761b54d`).
`MultiHistogramRefinement.fit`'s stage loop calls `seed_floored` alone
(`multi.py` ~2030), never `seed_stephens`, so a joint fit through
`lab_sample_refine` starts a freed all-zero block at S ≡ 0, where the width's
square root has unbounded slope, and nothing says so. A joint fit also holds
no cone under either driver. **Fixed since by WP-2239 (#1781, closed
2026-11-22):** the joint fit's stage loop (`JointRefinement.fit` in `joint.py`
since WP-2305) now calls `seed_stephens`, and a joint stage seeds and
holds the block as a single fit does; issue #1663 is closed. The paragraph is dated and was true when written; it is kept for the
measurements. Fixing the seed moves joint fits that seed a
block. On brucite (`[dev]`, macOS arm64) the start barely matters under LM
(χ²_red 7.8939-7.8945 from 1000 ppm, 800 ppm and the isotropic fit's 29 ppm,
all 0 of 43 reflections outside the cone) and matters under TRF
(7.7965-7.9267, 19-23 of 43 outside); measured by WP-1467.

## Non-goals

- TRF's guard (`STEPHENS_STRAIN_NOT_POSITIVE`) and the clamp's messages:
  WP-1467.
- Rendering the strain surface: WP-1318.
- Anisotropic size broadening, which brucite's platelets may carry instead.

## Tasks

- [x] Symmetry: show the group-averaged Gram form reaches each Laue class's
      non-negative cone, or find the class where it fails. Write the map
      L → S_HKL per class. *Done 2026-11-17: it reaches every class's cone,
      by one argument for all classes, with S = R̄·π(L·Lᵀ) the map for each
      (R̄ the group average from the operators). The trapezoidal map carries
      flat directions in every class but -1, and the invariant Gram form in
      every class (1 to 6, triclinic included). Proof and map in the docstring of
      `examples/probe_stephens_sos.py`, per-class counts from its `--classes`.*
- [x] Prototype on brucite outside the package: five starts 1e-14 apart under
      LM with no cone inequality. Compare χ²_red and its spread with WP-1938's
      7.7177-7.7202 and with TRF's 7.636 outside the cone. *Done 2026-11-17, re-measured 2026-11-30
      (`examples/probe_stephens_sos.py --forms …`). Those two references have
      moved twice. On main `1be51bedf` (merged; WP-2315 and WP-2317 rewrote
      parts of the LM driver) LM gives 7.874052 with spread 2.7e-9, and TRF
      7.792268-7.806620 (1.8e-3). No form that leaves its seed comes near the
      1e-9 bar: 2.7e-2 for the general form from a turned seed and 2.9e-4 for
      a four-parameter -3m1 form. The general form seeded along c* reads
      1.7e-9 only because it never moves. The default now meets the bar by
      itself, so the forms are judged by what they cost where the cone binds,
      not against a failing default. Numbers in the handover entry.*
- [x] Decide from the prototype: adopt it, or close 🛑 with the numbers.
      *Closed 🛑 2026-11-17: the 2026-11-17 handover entry has the numbers.*
- [ ] ~~If adopted: the parameter rows and their seed, S_HKL reported with
      full-covariance esds, the manual's Part 2 equation with its `*Source:*`
      line, a `test_cross_backend.py` config for the new derivative path, and
      tests plus obs/calc/diff PNGs to `tests/output/`.~~ **Not adopted.**
- [ ] ~~Skill: the `STEPHENS_STRAIN_NOT_POSITIVE` and `CONSTRAINT_ACTIVE` rows,
      if the default driver no longer builds a cone.~~ **Not reached**: the
      default driver still builds its cone.

## Acceptance

Brucite + Stephens, five starts 1e-14 apart under the default driver: χ²_red
spread under 1e-9, the bar of WP-1938's grid, with no cone inequality built.

```sh
.venv/bin/python examples/probe_driver_grid.py --fits brucite_aniso
.venv/bin/python -m ruff check src tests examples
```

## References

- Stephens, P. W. (1999). *J. Appl. Cryst.* 32, 281-289.
- Popa, N. C. (1998). *J. Appl. Cryst.* 31, 176-180.
- Hilbert, D. (1888). Über die Darstellung definiter Formen als Summe von
  Formenquadraten. *Math. Ann.* 32, 342-350.
- Pfister, A. & Scheiderer, C. (2010). An elementary proof of Hilbert's
  theorem on ternary quartics. arXiv:1009.3144.
- Coelho, A. A. TOPAS-Academic V5 Technical Reference, §4.2 and §7.23.

## Handover log

- **2026-12-07** — PR #1662 merged (a ghostshift runner, close-only PR #2065). The close
  is now on `main`: the probe `examples/probe_stephens_sos.py`, the manual's sentence that
  the cone holds only at the fitted reflections, and the narrative in the v1.14 record.
  The verdict did not change between the close and the merge. The numbers did, and the
  2026-11-17 entry already carries the 2026-11-30 ones. The session-start hook noted
  post-close commits with no entry of their own, so the reconstruction below lists them.
  *Done.* Merged on 2026-12-07 as `6c4376398`. The WP stays 🛑; nothing here asks for
  work.

- **2026-12-06** — (reconstructed post hoc) PR #1662's four commits after the close,
  all Mike's, all docs or the probe. `5106c8232` (2026-11-29, review round 1): the
  Context paragraph on a joint fit that never seeds the block is marked fixed by WP-2239
  (#1781), in the WP, the 2026-11-17 entry's Next line and the v1.13 record; the probe
  cites Hilbert's journal. `164236efe` (2026-11-30): every number re-measured on the
  branch merged with `main` `1be51bedf` (the table and the lobe paragraph in the
  2026-11-17 entry), the narrative moved from the v1.13 record to v1.14, and WP-1318's
  note revised. `a7bd1be1b` (2026-11-30): the probe names its text encoding, for
  `test_portability`. `254f20186` (2026-12-06): `--forms` runs on the merged tree, the
  WP-2317 bullet, answered, leaves Context, the joint-fit class is named as
  `JointRefinement.fit` in `joint.py`, and the v1.14 record dates its numbers. The commits
  edited the 2026-11-17 entry in place rather than adding one; the diffs do not say why.

- **2026-11-17** — closed 🛑. Writing the strain variance as a sum of squares
  does reach every Laue class's physical set, and one argument proves it for all
  classes at once. It fails as a refinement on brucite, for two reasons. Both
  general maps (a lower-trapezoidal L, or an invariant Gram matrix) have
  directions that move nothing: the trapezoidal one in every class but the
  triclinic one, the Gram form in every class. And
  brucite's best physical answer sits on the edge of the
  set, where a sum-of-squares form loses its derivative, so the cone's edge
  comes back through the parametrisation. Five starts 1e-14 apart that leave
  their seed spread by 1.8e-4 and 2.8e-2 against the 1e-9 bar (2026-11-17,
  `7b761b54d`; re-measured 2026-11-30 below). The search also found that the
  default driver's cone holds only at the fitted reflections. Its brucite answer
  is negative between them, on about 18 % of directions sampled uniformly in
  reciprocal space (re-measured 2026-11-30; 1 % on the 2026-11-17 tree), and the
  manual now says so.

  *Done.* Inherited pruned on arrival. The platform split (WP-1930) is answered
  without a second platform: on macOS alone, five starts 1e-14 apart put TRF's
  brucite Rwp anywhere in 0.18042-0.18184. That is rounding choosing between
  minima (the 1e-14 rule). `docs/VALIDATION.md` already quotes the current
  values. The joint-fit seed finding is folded into Context and filed as
  yue-here/rietx#1663, since it outlives this WP. New
  `examples/probe_stephens_sos.py`, outside the package, holds the symmetry
  argument (docstring), the per-class table (`--classes`) and the brucite forms
  (`--forms`). Manual `theory/microstructure.md` § The positivity cone now
  says that the LM rows and the guard read the fitted reflections only. WP-1318
  inherits that finding, since a render is where a negative lobe would show.
  PR #1662.

  *Symmetry* (task 1). S(L) = R̄·π(L·Lᵀ), with R̄ the group average of the
  monomial action and π the Gram-to-quartic map. Its image is a class's
  non-negative cone, exactly. Each π(L·Lᵀ)∘g is non-negative, so their average
  is, and it is invariant. Conversely, an invariant non-negative quartic is a
  sum of three squares (Hilbert), and R̄ fixes it. So no per-class proof is
  needed, and the map is the same expression in every class. Measured per class
  (`--classes`): the Jacobian has rank m at a random L in all twelve
  representatives, the image is in the allowed span (≤ 6e-16) and is
  non-negative. Flat directions (directions that move nothing) number
  15 − m for a lower-trapezoidal L, so 0 for -1 and up to 13 for cubic. For a
  Gram matrix restricted to the invariant family (c parameters) they number
  c − m, between 1 and 6, never 0, triclinic included. That count is in the
  Gram matrix's coordinates (the c parameters of Q), not in L's.

  *Measured, 2026-11-30* (macOS arm64, `[dev]`, `src` at the branch merged with
  main `1be51bedf`, `rietx` imported from this worktree; brucite + block, five
  starts 1e-14 apart, LM, cone rows off for the forms):

  | form | χ²_red | spread | note |
  |---|---|---|---|
  | default LM, cone rows on | 7.874052 | 2.7e-9, values within 4.6e-6 esd | Rwp 0.18123 |
  | default TRF | 7.792268-7.806620 | 1.8e-3 | Rwp 0.18029-0.18046 |
  | general form, seed axis along c* | 9.532084 | 1.7e-9 | never leaves the seed: stage `converged`, reason `no_descent`, no parameter moves |
  | general form, turned seed frame | 7.894281-8.109478 | 2.7e-2 | four starts stop at 8.109 with the strain stage at `max_iter`; the fifth at 7.894 |
  | -3m1 form, 4 parameters | 7.882581-7.884890 | 2.9e-4 | c, d near 0; `biso` at `max_iter` in four starts |

  The default driver now lands inside the 1e-9 bar by itself: WP-2315 and
  WP-2317 rewrote parts of the LM driver and its stop rule since the first
  measurement (2026-11-17, `7b761b54d`: LM 7.888124-7.894550, spread 8.1e-4;
  TRF 7.803376-7.926666, 1.6e-2; turned seed 7.910398-7.911858, 1.8e-4; -3m1
  form 7.903063-8.126565, 2.8e-2). That comparison no longer says the default
  fails the bar. The verdict rests on the cost of the never-negative answer
  and on the edge: the best, the -3m1 form's 7.882581, is +0.0085 (0.11 %) over
  the default's.

  Every start of every form reports `FLAT_DIRECTION` and `HIGH_CORRELATION`.
  The axis-seeded general form has five columns with no true derivative at the
  seed, where the group average cancels it. They read as rounding noise, about
  1e-8 of the others. The step's column equilibration promotes that noise to
  full directions, so every trial step fails. The four-parameter -3m1 form is
  p = (a·r² + b·z²)² + |c·E₁ + d·E₂|². It reaches 200 random members of the
  -3m1 cone to 3e-16, so its own reach is not the problem. Away from c = d = 0
  its Jacobian has full rank, so it has no flat direction of its own. On
  brucite c and d stay near 0 and a ≈ 74, b ≈ −2050 in all five starts
  (2026-11-30; on 2026-11-17 the fifth start stopped at a = 47.4, b = −2159,
  χ²_red 8.127 and alone made that day's 2.8e-2 spread). So the best
  non-negative quartic is the rank-one (a·r² + b·z²)², which is zero on a real
  cone of directions (|z|/r ≈ 0.19).
  At that point c's and d's columns vanish, and the form gives LM no regular
  minimum there.

  *Why the edge defeats every form, not only these.* Take any smooth form f
  whose image lies in the cone, and a fit that ends where f(θ*) is on the
  cone's boundary. A supporting functional ℓ (ℓ ≥ 0 on the cone, ℓ(f(θ*)) = 0)
  makes ℓ∘f minimal at θ*, so ℓ·Df(θ*) = 0: the Jacobian's range misses the
  outward normal. The minimum in θ is then held only by the curvature term
  Gauss-Newton drops, so LM sees a flat direction where the cost curves
  upward. The default driver cannot use any never-negative form where the cone
  binds, in every Laue class. That is the scope of the close (the maintainer's
  round-2 review of #1662, re-derived).

  *The default's answer outside the cone* (2026-11-30; `--lobe` on the grid's
  lm row). At the first start's LM answer σ² is negative on 17.7 % of 200 000
  directions drawn uniformly on the sphere in reciprocal space (17.8 % of four
  million) and on 29.5 % of 200 000 directions Gaussian in hkl index space,
  down to −1.4e3 in the units of S with hkl in 1/Å. The measure matters: for
  this hexagonal cell the two fractions differ by 1.7, and uniform in
  reciprocal space is the one a reader will assume. S400, S310, S220, S130 and
  S040 sit at 0, so every hk0 reflection carries no strain width, on the
  cone's edge and not inside the lobe; a render shows them as a ring of zero
  width. Among integer hkl up to ±8 the first negative reflection, by falling
  d, is (2 2 1) at d = 0.777 Å (σ² = −2.1e3). The maintainer found every
  reflection of the fitted 15-60° range non-negative; this run did not
  re-count the 43 fitted reflections. On 2026-11-17 the same sampling gave
  0.96-1.38 % at `7b761b54d`, so the lobe grew with the driver change. The
  best never-negative answer costs +0.0085 in χ²_red (0.11 %) over the
  default's.

  *Gotchas.* A seed where a column has no true derivative puts an exactly flat
  column into LM, and the equilibration turns its noise into a direction. Any future nonlinear block
  seeded at a symmetric point meets the same trap.

  *Review.* `/code-review` was not run (it edits the main checkout); a
  read-only review agent read the branch instead. It found no bug and no
  error in the algebra, and checked every quoted number against the probe's
  output. It found three overstated claims (the seed's zero slots, "no form
  comes near the bar", "every form has flat directions") and nine nits, all
  applied: wording, an unused symbol, a `--forms` name check, and a note that
  the probe's recorded `STEPHENS_STRAIN_NOT_POSITIVE` reads L as S.

  *Generality.* No flag, threshold, default or automatic action is added. The
  probe is outside the package, and the manual edit corrects a sentence. No
  `_audit.py` row; the judge was not dispatched.

  *Inherited, answered (2026-11-30).* The Inherited bullet from WP-2317 says
  this WP is how a large-cell user gets back the cone's 2.4 times cost. It is
  not: WP-2317's 2026-11-30 (3rd session) entry (PR #1922) measured the
  sum-of-squares forms on the user's two 41° fits and on the cone gate's
  changed fits, and they are slower or worse there too (one fit level, the
  other 2.1 times slower; three fits end worse, two stall). WP-2317's
  option C therefore reduces to keeping the cone on. Pointer: that entry.

  *Next.* None for this WP. yue-here/rietx#1663 (a joint fit never seeds the
  block) was the one leftover; it was fixed by WP-2239 (#1781, closed
  2026-11-22) and #1663 is closed. A per-class flat-free form, as for -1 or a cubic
  two-ray sum, was not tried: brucite's optimum on the cone's edge would defeat
  it the same way.

- **2026-10-11** — created from WP-1938's decision D9: the maintainer chose
  a recorded exception there and this WP for the formulation. No open WP owns a
  reparameterisation of the block: 1467 owns the clamp's messages, 1318 a
  rendering.
