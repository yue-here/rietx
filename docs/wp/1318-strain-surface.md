# WP-1318 — the Stephens strain surface, rendered

Milestone: unscheduled · Status: ✅ 2026-12-23 — the figure is drawn (`rx.viz.plot_strain_surface`, PR #1620), its look accepted by Yue, and `annotate=False` leaves its line of text out; the GUI view is WP-2234, the esd band WP-1990
Track: Render what the fit already knows
Depends on: —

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

**The sphere sampler exists** (folded from `### Inherited`, 2026-11-16):
[WP-1960](1960-spherical-harmonics-texture.md) landed first, so the
directions come from `crystallography.spherical_harmonics.sphere_points`,
the sampler its texture surface and positivity guard already use, never a
second one.

**2026-11-17, from WP-1946 (closed 🛑):** a negative lobe can reach the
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
- **Not spherical-harmonics texture** — WP-1960's (shipped, no longer
  fenced; superseded in part 2026-11-16); same family of directional plots,
  different model, not this WP.
- **Not new strain physics, thresholds, or guards** — the cone guard and
  conventions stand as shipped.

## Tasks

- [x] The projection: directional FWHM surface evaluated through
      `crystallography/stephens.py`'s own sum; negative regions rendered as
      unphysical, not clipped. (`stephens.directional_sigma2`, the hkl along a
      unit direction at M = 1 Å⁻² fed to `sigma2_m`; `stephens.reciprocal_frame`
      the Cartesian frame.)
- [x] The `viz/` figure in house figure style; the GUI home decided and, if
      taken, wired to the existing 3-D path with vitest coverage.
      (`rx.viz.plot_strain_surface`, `viz/strain.py`. GUI home **not taken**
      2026-11-16: the GUI frontend is being rebuilt under Yue's claims, so it
      goes to the leftovers issue.)
- [x] Manual: a short section beside the Stephens material, figure pair via
      `make_figures.py`; glossary/help anchors if any new public name
      appears. (`theory/microstructure.md` § The strain surface, equation
      `ms-surface`; `make_figures.strain_surface` draws the pair from the
      acceptance file's brucite TRF fit. No parameter, flag or setting is
      new, so `help.py` has nothing to describe.)
- [x] Tests: surface values pinned against the module's scalar evaluation
      on a corpus case (the brucite/corundum cone-count fixtures exist);
      PNGs to `tests/output/` and looked at. (`tests/test_strain_surface.py`,
      10 test functions, 18 fast items; the refined pin rides on the brucite TRF fixture in
      `test_acceptance_stephens.py`, slow.)

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_strain_surface.py tests/test_acceptance_stephens.py   # first module is new, this WP's
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

The bar: on a refined Stephens fixture the surface's values equal the
module's σ²(M) evaluation direction for direction; an isotropic block draws
a sphere; a deliberately non-positive block shows its unphysical region and
its share of directions in one line under the figure.

The shipping PR comments on issue #197 saying its strain half landed —
#197 stays open for the fenced Fourier-maps half.

## References

- Issue #197 (the strain-surface half; GSAS-II parity target).
- Stephens, P. W. (1999), *J. Appl. Cryst.* **32**, 281 — the model whose
  conventions the renderer quotes.
- Root CLAUDE.md § anisotropic strain — the three load-bearing conventions
  restated above.

## Handover log

- **2026-12-23** — closed. Yue accepted the figure, so a fitted Stephens strain block can be
  looked at from one call. A person whose caption already says what the red region is can now
  leave rietx's own sentence off the figure. Nothing else about the figure moves: the default
  picture is the same pixels as before.
  - *Ruled by Yue, 2026-12-23, on the figure's look and the text under it:* "1 looks good.
    Note, if this is a function that just draws the figure, there should be the option to draw
    it without the comment. Further note, our figure generation API should have internal
    consistency. I haven't worked on this yet, so have a think about that." "1" is the figure
    in this PR, its axis lines dotted over the surface included. The same day he answered "yes
    on any clear calls" to the brief on one shared set of figure rules, and "go on both" to the
    name `annotate`. The shared rules are a work package of their own, on branch
    `figure-rules-wp`.
  - *Done* (a ghostshift runner, on branch `wp1318-strain-surface-annotate`, which is #1620's
    head `31149f1ad` with these commits on top): `annotate: bool = True` on
    `plot_strain_surface`. `False` leaves the sentence out, with the strip of page that held
    it. The page is 0.64 in shorter, and no longer widens for the sentence. The red region, the
    axis labels, the colour bar and a caller's `title=` stay. A string there is refused, and
    the message points to `title=`. The docstring, the theory chapter, the release fragment and
    the v1.15 record describe the option.
  - *Measured* (Windows 11, Python 3.12, `[dev]`): the default figure's canvas equals the one
    #1620's code draws, pixel for pixel, for a block inside the cone and one outside it, in both
    styles and at 11 and 16 pt. So the committed manual pair is not redrawn.
    `tests/test_strain_surface.py` and `tests/test_acceptance_stephens.py`, slow rows
    included: 57 passed. Two tests are new. Just before the string refusal was
    added, the docs, manual, skill, portability and validation-matrix files gave 1846 passed and
    1 skipped with them, fast rows only. `tests.reader_output` exits 0,
    `tests.audit_delta` lists no row, ruff and Vale are clean. The whole fast suite waits for
    the sync onto `main`.
  - *Looked at:* the brucite TRF fit drawn both ways. A saved PNG is cropped to its ink box, and
    the 3-D axes' own box reaches almost as low as the sentence. So the saved file loses only
    14 px of 843. The blank band under the surface that remains is the axes' box, which has
    to hold a reciprocal axis pointing down.
  - *Corrected:* WP-2340 said matplotlib draws "the guard's one-line message". The line gives
    the red region's share of directions. WP-1990's and WP-2234's notes that the figure was not
    on `main` are brought up to date.
  - *Review:* `/code-review` was not run. The code added here is one flag, read against its
    diff by its author, and #1620 itself was reviewed over five rounds.
  - *Skill:* none. The generated API index does not list `plot_strain_surface`, so its copies
    are unchanged.
  - *Next:* nothing here. Issue #197 stays open for its Fourier-map half, and a comment there
    saying that the strain half landed is the maintainer's.

- **2026-12-23** — review of PR #1620, round 5. The maintainer had ruled on the figure
  on 2026-12-07: the matplotlib drawing stays for now, a better renderer is later work, and
  the text under it is one line. `plot_strain_surface` now takes no `diagnostics`; the line
  gives the red region's share of directions and nothing else, and `phase=` beside a bare
  `Phase` is refused. The committed pair is redrawn. Entries below that describe the longer
  note, or the argument, describe earlier heads of the PR.

- **2026-12-23** — a review of the figure's text and inputs (PR #1620).
  The values were right in every Laue class; what the figure told a reader was
  not. The task stays 🔄: the figure's look is still Yue's to accept.
  - *Checked:* the allowed terms of 16 settings of the 11 Laue classes against Stephens'
    Table 1, the surface's symmetry under each group, and the values against a reciprocal
    basis built from cross products of the direct one, all to 2e-15.
  - *Fixed:* a bare `Phase` beside `diagnostics` quoted phase 0's finding whatever phase it
    was, so it now needs `phase=`. An index out of range, a sampling under 15 directions, a
    non-finite coefficient and a block outside the phase's symmetry are refused by name. A
    negative region between the sampled directions (cubic, S220 = -1.0001·S400) was drawn as
    physical; it is searched for and drawn. The note gives the red region's largest radius,
    names every other code the fit reported for the block, and no longer runs off the page
    in a caller's own `savefig`. The bar reads ΔM/M = 2Δd/d. An axis ending over the surface
    is dotted across it, since its label named the lobe beneath.
  - *Measured:* on the brucite TRF fit no direction is more than 0.2 esd below zero or 2 esd
    above it (the fit's own covariance propagated, 20000 directions; compiled kernels on and
    off, darwin/arm64), and the red share moves from 58 % to 52 % between the two. The
    manual now says so beside the example. The committed pair is redrawn on that build.
    `test_strain_surface.py` is 25 test functions, 51 items (from 10 and 18).
  - *Next:* #1624's band is what would put that sentence on the figure itself.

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

- **2026-11-16** — closed (ghostshift runner, PR #1620). A fitted Stephens
  block can now be looked at: one call draws its strain broadening over every
  direction of reciprocal space, from the same sum the width law uses, with
  any direction outside the physical cone drawn in red at its true size and
  the guard's finding printed under it. On the brucite acceptance fit under
  TRF the picture shows what that file's assertions say in words: the c*
  lobes broaden to about 2000 ppm while half the sphere, around the basal
  plane, is outside the cone. Nothing about the fit changes; the GUI view and
  a propagated confidence band are not built and wait in #1624.
  - *Done:* `crystallography.stephens.directional_sigma2` (σ²(M)/M² at the
    unit-M hkl B⁻¹u, i.e. `sigma2_m` itself) and `reciprocal_frame` (B, the
    transposed Cholesky factor of G*, a* along x); `viz/strain.py`
    `plot_strain_surface(structure, diagnostics=None, *, phase=0, …)`,
    lazily exported from `rx.viz`, sampling with WP-1960's `sphere_points`;
    `tests/test_strain_surface.py` (16 fast); one slow test on the brucite
    TRF fixture in `test_acceptance_stephens.py` (its xdist group, no new
    fit); theory section `microstructure.md` § The strain surface, equation
    `ms-surface`; `make_figures.strain_surface` and the committed pair.
  - *Decided:* the GUI home is not taken (the GUI frontend is being rebuilt
    under Yue's claims) and the band is absent, because a result carries no
    S_HKL covariance block to propagate and a diagonal one is wrong both ways;
    both are #1624. "Below zero" on the sphere is the guard's
    `STEPHENS_CONE_TOL` applied to σ²/M², so no new threshold; a facet
    touching such a direction is drawn red, so the region is never smaller
    than it is. No flag, threshold or automatic action is added, so there is
    no tier to state and `_audit.py` is untouched.
  - *Measured:* fast suite (`-m "not slow" -n 4 --dist loadgroup`) on the
    final tree b763c2051, darwin/arm64, `[dev]`: 14707 passed, 432 skipped,
    32 xfailed, 0 failed, in 18 min under load from other sessions (the
    Linux workstation was memory-saturated, so it ran on the Mac). The same
    suite on that workstation at 8e7d144d5 (Linux x86_64, Python 3.12,
    `[dev,jax]`) gave 1 failed, 14865 passed, 280 skipped, 32 xfailed in
    697 s: the new slow test had no row in `tests/validation_matrix.py`,
    added in b763c2051 (tier identity, `starts=4` from the fixture's own
    sweep) with `docs/VALIDATION.md` regenerated; `test_validation_matrix.py`
    780 passed. Slow selection (`test_strain_surface` +
    `test_acceptance_stephens`, `-m ""`) on the workstation: 22 passed in
    10 s. The 8 added fast tests cost 2.1 s together
    (`tests.added_test_times`, Mac junit). `python -m tests.reader_output`
    exit 0, unchanged; ruff clean; Vale 0 errors.
  - *Review:* a read-only review agent found the silent-guard note claimed
    the region lay between reflections (false for an all-negative block),
    the refined pin could not catch a wrong frame (m cancelled), the note's
    colour broke the notebook dark copy, two wordings, and the colourbar
    shown with no physical facet; all fixed in 3fc87cffd. Its remaining
    point, that the notebook's dark copy keeps the light red for the
    shaded facets, is declined: the dark copy is drawn from the light
    figure by colour mapping, and a shaded facet's colour is no role colour.
  - *Second review (PR #1620):* the colourbar test keyed on vertices while
    a facet is red when any vertex is, so the l⁴-only brucite block
    (s004 = −1e6) drew an all-red surface beside a bar; the scale and the
    bar now follow the facets drawn in it, and the committed pair is
    redrawn (bar top 2118 → 2116 ppm). Two tests added: the bar's presence
    (`fig.axes`), which fails on the old code, and a block 1e-10 below the
    cone's face, which fails with `STEPHENS_CONE_TOL` forced to 0 (both
    checked by hand), so 10 test functions, 18 items. The guard floors its scale at
    1.0 and the figure does not; the docstring says so, and whether to
    mirror the floor is left to Yue. The release record's refined pin is
    1e-10, not 1e-12.
  - *Gotchas:* the hull's simplices come in either winding, and matplotlib's
    shading reads the normal, so they are turned outward or the surface draws
    as a checkerboard. Poly3DCollection with `shade=True` needs explicit
    edge colours. A per-value 1e-12 bar fails on Linux at a near-zero
    direction; the bar is relative to the largest value.
  - *Next:* the shipping PR was to comment on #197 that its strain half
    landed (it stays open for the fenced Fourier half); a ghostshift runner
    may not comment, so that is the maintainer's. Then #1624 when the GUI
    rebuild settles.

- **2026-09-01** — created, from issue #197's strain half (2026-09-01
  triage). Settled: values come from the module's own evaluation; first
  open decision is the rendering home (viz figure, GUI view, or both).
