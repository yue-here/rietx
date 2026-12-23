# WP-1318 — the Stephens strain surface, rendered

Milestone: unscheduled · Status: ⬜
Track: Render what the fit already knows
Depends on: —
Priority: P3 2026-09-23 — a view over coefficients already refined

## Goal

A fitted anisotropic-microstrain block renders as a directional strain
surface — the broadening magnitude over crystallographic directions, the 3-D
surface plot GSAS-II offers — from coefficients rietx already refines. Pure
visualization of an already-modelled quantity; no new physics.

## Context

From issue #197's second half, which the issue itself splits off as the
quick win (its first half, Fourier/difference maps, is fenced — see
Non-goals).

**Everything upstream ships.** The Stephens (1999) model landed as WP-0503
(`crystallography/stephens.py`); coefficients refine as
`phases.i.microstrain.dof.k`; `capabilities()` reports
`features.stephens_strain`. A 3-D rendering path exists
(`src/rietx/gui/structure3d.py` and the GUI's viewer). What is missing is
only the projection: evaluate the directional broadening over the unit
sphere of hkl directions and draw the surface.

**The conventions are load-bearing and already stated in the module** — the
renderer quotes them, never re-derives: √Σ·d²·10⁻⁶ is the **FWHM** (not σ)
of the ΔM/M distribution; the coefficients are in 10⁻¹² Å⁻⁴; they multiply
the **literal** monomials, where other codes fold symmetry multiplicities
in. So the surface's values come from the module's own evaluation of
σ²(M) — a renderer with its own copy of the sum is exactly the second
authority the house rules forbid.

**Read a negative lobe honestly.** σ²(M) ≥ 0 is a cone; a direction where
the fitted form dips negative is what `STEPHENS_STRAIN_NOT_POSITIVE`
already reports (or the lm-solver constraint prevents). The surface should
show such a region as what it is — not clip it silently — because the
picture is precisely where a user will first see an unphysical block.

**Two rendering homes, decided in-WP**: a `viz/` function producing the
house-style figure (committed light/dark pair if it enters the manual, via
`make_figures.py` — the one authority for how manual figures are drawn),
and/or the GUI 3-D view. On esds: coefficient esds exist, so a confidence
band on the surface is derivable via the covariance (the
`model/geometry.py` J·Cov·Jᵀ precedent) — include it only if the
propagation is done properly, absent otherwise, never a diagonal shortcut.

### Inherited

- **2026-10-14, from WP-1960's filing:** spherical-harmonics texture left the
  v2 fence that day as [WP-1960](1960-spherical-harmonics-texture.md), so the
  Non-goals bullet's "fenced design" is stale. It stays a non-goal here. Its
  pole-figure render evaluates a function over the same sphere of hkl
  directions, so whichever WP lands second reuses the first's sampler rather
  than building another. WP-1960's positivity guard samples that sphere too.
- **2026-10-15, from WP-1960:** WP-1960 landed first. The sampler is
  `crystallography.spherical_harmonics.sphere_points`, and the texture
  surface is `TextureBasis.evaluate` on those directions, which
  `CompiledModel.texture_summary` already calls. A strain render reuses the
  sampler.
- **2026-11-17, from WP-1946 (closed 🛑):** a negative lobe can reach the
  picture under the default driver too. LM's cone rows and
  `STEPHENS_STRAIN_NOT_POSITIVE` both read the fitted reflections only, so
  Context's "or the lm-solver constraint prevents" holds at those
  reflections and not between them. At LM's answer on round-robin brucite
  the quartic is negative on about 18 % of directions sampled uniformly in
  reciprocal space (about 30 % Gaussian in index space; 2026-11-30), none of
  them a fitted reflection, and no diagnostic says so. Its hk0 reflections
  carry no strain width at all (S400, S310, S220, S130 and S040 sit at 0), so
  a render shows them as a ring of zero width on the edge, not inside the
  lobe. The render is then the first place a user sees it, so draw it as the
  Context asks. How it was measured
  is in WP-1946's handover entry of that date.

## Non-goals

- **Not Fourier or difference-Fourier maps** — v2+ fence (the McCusker
  audit's entry; the consumer is structure completion, fenced beside
  structure solution). Issue #197 holds that half.
- **Not spherical-harmonics texture** — issue #131's fenced design; same
  family of directional plots, different model, not this WP.
- **Not new strain physics, thresholds, or guards** — the cone guard and
  conventions stand as shipped.

## Tasks

- [ ] The projection: directional FWHM surface evaluated through
      `crystallography/stephens.py`'s own sum; negative regions rendered as
      unphysical, not clipped.
- [ ] The `viz/` figure in house figure style; the GUI home decided and, if
      taken, wired to the existing 3-D path with vitest coverage.
- [ ] Manual: a short section beside the Stephens material, figure pair via
      `make_figures.py`; glossary/help anchors if any new public name
      appears.
- [ ] Tests: surface values pinned against the module's scalar evaluation
      on a corpus case (the brucite/corundum cone-count fixtures exist);
      PNGs to `tests/output/` and looked at.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_strain_surface.py tests/test_acceptance_stephens.py   # first module is new, this WP's
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

The bar: on a refined Stephens fixture the surface's values equal the
module's σ²(M) evaluation direction for direction; an isotropic block draws
a sphere; a deliberately non-positive block shows its unphysical region and
the existing guard's finding beside it.

The shipping PR comments on issue #197 saying its strain half landed —
#197 stays open for the fenced Fourier-maps half.

## References

- Issue #197 (the strain-surface half; GSAS-II parity target).
- Stephens, P. W. (1999), *J. Appl. Cryst.* **32**, 281 — the model whose
  conventions the renderer quotes.
- Root CLAUDE.md § anisotropic strain — the three load-bearing conventions
  restated above.

## Handover log

- **2026-12-20** — Mike's PR #2260 merged on 2026-12-20 as `971c9934b`, after review.
  It pays the prose half of the 2026-11-17 `### Inherited` finding from WP-1946. Three
  texts said the default LM solver holds the strain cone (σ²(M) ≥ 0) without saying
  where. Each now says the solver and `STEPHENS_STRAIN_NOT_POSITIVE` read the fitted
  reflections only. So σ² can still go negative between them, and coefficients carried
  to other hkl, as a strain-surface render does, can leave the cone with no warning.
  The finding's other half is this WP's own: the render shows such a region rather
  than clipping it. No task here landed, so the Status stays ⬜. Post-merge bookkeeping
  by a ghostshift runner, close-only PR #2438.
  - *Done.* Three commits of 2026-12-15, one per text. `0e6d7a064`: the `help.py`
    entry for `phases.*.microstrain.dof.*`. `a91e5b483`: the skill's `abstention.md`
    row for `STEPHENS_STRAIN_NOT_POSITIVE`, in all three copies. `acb4a9651`: the root
    `CLAUDE.md` Stephens clause, paid for by tighter wording in the same clause with
    no rule removed. All three now agree with `theory/microstructure.md` § The
    positivity cone, the seed and the guard. No code path, default, diagnostic text or
    audit row changed. The review checked the claim against `strain_cone_inequalities`
    (`optimize/least_squares.py`) and `GuardFinding.nonpositive_strain`
    (`strategy/staged.py`), which both read the same fitted set.
  - *Measured by the review* (Windows 11, CPython 3.12, the review bench's `[dev,jax]`
    venv, merged tree `43e609130`). Fast suite: 19229 passed, 369 skipped, 31 xfailed,
    0 failed. Slow suite: 1034 passed and 1 failed, the known Windows-only
    `test_distortion_block_machinery.py::...covariance[16]`. `tests.reader_output`,
    `tests.rulebook_limits` and `tests.skill_caps` exited 0. This entry's PR ran only
    the docs checks.
  - *Gotcha.* Mike's open PR #1620 builds this WP's render and rewrites this file's
    Status line, `### Inherited` and handover log. This entry is the only edit here,
    so #1620 meets one conflict, at the top of this log, where both add an entry. Keep
    both, newest first. Context's "or the lm-solver constraint prevents" still needs the
    qualifier the 2026-11-17 note gives, and #1620's rewrite of that note carries it.
  - *Next.* #1620's review and merge, which would close this WP.

- **2026-09-01** — created, from issue #197's strain half (2026-09-01
  triage). Settled: values come from the module's own evaluation; first
  open decision is the rendering home (viz figure, GUI view, or both).
