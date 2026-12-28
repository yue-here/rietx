# WP-2117 — a recipe ties the axial pair instead of holding H/L

Milestone: unscheduled · Status: ⬜
Track: What fires, and what stays silent
Depends on: 2012 (PR #1422 lands the hold this replaces)
Priority: P4 2026-11-05 — was P3: nothing can start, because no committed recipe flags axial divergence, and the evidence below needs one; it lifts when such a file is found

## Goal

A PowderLine (GSAS-II) recipe that flags `SH/L` for refinement frees one number, as GSAS-II does: `axial_hl`
tied to `axial_sl`, so a refined combined value compares directly with the one GSAS-II refines.

## Context

**Source.** Issue #1426. A recipe states axial divergence as one combined `SH/L` with one refine flag. rietx
models it as two ratios, `axial_sl` and `axial_hl`, and the FCJ profile is exactly symmetric under their swap.
So freeing both lets a fit report either assignment.

**What PR #1422 does.** `read_recipe` splits `SH/L` evenly, and where the recipe flags it, frees only
`axial_sl`, holding `axial_hl` at its half. `RECIPE_CONVENTION_ASSUMED` says which ratio was freed. No committed
recipe flags `axial_divergence`, so no fixture's fit moved. On main at `541f0daf7`, `io/recipe.py` lines 647-662
still set both ratios and apply the flag to both. The tie is the follow-up that PR files.

**Why the tie is the more proper model.** It is GSAS-II's own model: one combined number moving as a whole. The
generality judge rated the hold "weak" against the tie on WP-2012 for that reason. `io/CLAUDE.md` § Project writers
prefers freeing over holding where a flag is narrower than the model. Under the hold the refined combined value is
`axial_sl + SH/L / 2`, part refined and part frozen at the recipe's start. Under the tie it is `2 · axial_sl`.

**What it needs.**
- **A tie channel on `Recipe`.** `Recipe` carries `plan`, `limits` and `diagnostics`, and `RefinementPlan` has no tie
  field, so the reader cannot hand a tie to the caller. `Refinement.tie_equal` exists. The missing piece is a field
  the reader can fill and `Recipe`'s documented call sequence applies, or a plan-level tie.
- **The FCJ corner.** A tied pair stays on s = h for the whole fit, where the FCJ quadrature is non-differentiable
  across the diagonal (`docs/docs/theory/method.md` § The FCJ corner at s = h). Along the diagonal the profile depends
  on one variable. Check the tied direction's analytic column against a finite difference there first. An exact
  check is needed, so read the root CLAUDE.md on a branch's oracle.
- **Evidence between the two models.** Fit one recipe with the flag set under the hold and under the tie, and compare
  each with GSAS-II's own refined `SH/L` for that recipe. That needs a recipe file that flags axial divergence, and
  none is committed.

**What changes when it lands:** the `RECIPE_CONVENTION_ASSUMED` text, its `help.py` entry, the recipe reference chapter,
the convention row in `tests/data/README.md`, and WP-2012's four tests in `tests/test_recipe.py`. The skill row in
`docs/skill/rietx/references/diagnostics-projects.md` and `help.py` do not contradict each other today (the issue checks
this). When the tie lands, the row's second sentence should say what the flag frees.

**Tier.** Adopting the program's own model is named practice: tier 2, GSAS-II, checked against its output.

### Inherited

- **2026-12-28, from WP-1460 (#2229, open): a stuck axial pair and an equal one read the same.** The pattern is symmetric in
  S/L and H/L, so a stage that frees both from equal values stays on S/L = H/L, and `FLAT_DIRECTION` fires as it does where the
  two truly are equal. Reproduced on the issue's rutile at `c00d000f8d` (Windows, `[dev]`), planted at 0.05 and 0.01: from 0.03 and 0.03 it ends at
  0.03322 twice at Rwp 0.1125; from 0.035 and 0.025 it ends at 0.04997 and 0.00995 at Rwp 0.0438. The message already says to refit
  from unequal values first, and the lab presets tie the pair (WP-2012). The issue measured what tells them apart: with the sum held,
  χ² falls on both sides of the line at the trap and rises at a true equal pair. A probe would fire on a threshold over χ², so
  `docs/rulings.md` § Triggers applies. Near the line the esds are also too small (3.4 to 3.6 esd off in one seed).

- **2026-12-23, from WP-2012.** A plan can now carry the tie. `Stage.tie_axial_ratios="auto"` ties
  H/L to S/L before the stage solves, joins the refinement's own ties and is recorded in
  `StageResult.tied`. It fires only where H/L is 0, so a recipe's H/L at half of `SH/L`
  counts as declared and keeps the hold. A recipe needs a third value that ties whatever H/L
  holds; `schemas.plan.check_tie_axial_ratios` refuses it today and names `tie_equal`. The
  maintainer named the option on 2026-12-23. The tied fits measured there converge at s = h, and the tied
  column is the whole-model finite difference, so no analytic column runs on the diagonal.

## Non-goals

- The lab presets, which free S/L alone at a declared slit height (the 2026-11-01 ruling).

## Tasks

- [ ] Find or write a recipe that flags axial divergence, with GSAS-II's own refined `SH/L` for it.
- [ ] Check the tied direction's column at s = h.
- [ ] The tie channel on `Recipe`, applied by its documented call sequence.
- [ ] `read_recipe` ties the pair, and the texts above follow.
- [ ] Tests: the four WP-2012 tests, and the comparison with GSAS-II.
- [ ] Skill: the `RECIPE_CONVENTION_ASSUMED` row's second sentence.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_recipe.py tests/test_cross_backend.py
```

## References

- Issue #1426; WP-2012; PR #1422.
- Finger, L. W., Cox, D. E. & Jephcoat, A. P. (1994). *J. Appl. Cryst.* 27, 892-900.

## Handover log

- **2026-11-05** — created, from the 2026-11-05 issue triage (issue #1426). Checked against the tree at `541f0daf7` and PR #1422's WP file: `Recipe` has no tie field, and no committed recipe was found to flag axial divergence, as the issue says; no open WP owns it: WP-2012 closes in #1422. Next: a recipe file; nothing else can start.
