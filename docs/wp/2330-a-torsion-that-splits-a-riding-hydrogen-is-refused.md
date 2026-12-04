# WP-2330 — a torsion that splits a riding hydrogen from its parent is refused

Milestone: unscheduled · Status: 🔄 2026-12-04 — claimed by @yue-here (ghostshift runner)
Track: What fires, and what stays silent
Depends on: — (1814 soft: a Z-matrix body's torsions, PR #1665)
Priority: P2 2026-12-03 — a body torsion that turns a riding hydrogen's parent and not the hydrogen writes a 3.21 Å C–H flagged `calc` in the CIF, and nothing fires (a wrong number nothing flags, on a path few fits run)

## Goal

A `RigidBody` whose torsion moves a riding hydrogen's parent but not the
hydrogen, or the hydrogen but not its parent, is refused when the body is
built, naming the torsion, the hydrogen, its parent and both fixes.

## Context

From issue #1986 (mustachefeeling, 2026-12-03). **Checked against the tree at
`81eb1425f`.**

- `schemas.structure.RigidBody._consistent` (`schemas/structure.py`, the
  `@model_validator` after the fields) checks that `riding` atoms are body
  atoms, and that each torsion's `moves` are body atoms off its axis. Nothing
  compares a torsion's `moves` with `riding`.
- A riding hydrogen's parent is **not declared**. `RigidBody.riding` is a
  list of labels. `crystallography.riding.riding_parents(body)` finds each
  parent as the nearest template atom that is not itself riding
  (`_nearest_parent`), the one rule `set_riding_lengths` also uses. The
  issue's "the riding declaration names the parent" is therefore an
  inference from the template, and the refusal names the parent that rule
  found.
- The reporter's case: at a 120° twist the C–H distance reads 3.21 Å, and the
  refinement CIF writes the hydrogen `R`/`calc` (WP-1810's flag), so the file
  claims a geometry the model does not hold. Not re-run here.

**The kind of the refusal (DESIGN-RULES.md Rule 4, *A new API*).** "The
mistake is removed where Rule 1's first kind allows. Otherwise a literal the
call cannot honour raises before any work, naming the argument and the fix."
Adding the hydrogen to `moves` silently would rest on a parent the package
inferred from distances, so it is not an action every refiner would take
unseen. The refusal is the reporter's proposal too: the user learns which
atoms the torsion turns. Settled 2026-12-03 by Claude under Rule 4.

**Where the check lives.** `riding_parents` reads only the template, so it can
run inside the validator. If importing `crystallography.riding` from
`schemas/structure.py` makes a cycle, the check goes where the body is built
(`crystallography.bodies.add_body`, `body_from_atoms`) and at
`ParameterTable` build, never at a call site.

**Siblings.** The general form is "a torsion's moved set crosses no bond but
its axis", which needs the body's declared bonds (WP-1816). This WP takes the
case the package can already see. A Z-matrix body's torsions (WP-1814,
PR #1665) meet the same check once they land.

### Inherited

## Non-goals

- The general bond-crossing check (WP-1816's bonds).
- Perceiving bonds or parents from distances beyond what `riding_parents`
  already does.

## Tasks

- [x] The refusal: a torsion whose `moves` holds a riding hydrogen's parent
      and not the hydrogen, or the reverse, raises `ValueError` naming the
      body, the torsion, the hydrogen, its parent and both fixes (add the
      hydrogen to `moves`, or take the parent out).
- [x] The edge cases, each refused or accepted by name: a parent that is an
      axis atom (it never moves, so its hydrogen must stay out of `moves`), and
      a body whose every atom rides (`riding_parents` raises there, so the
      validator handles it before calling it).
      *Superseded in part 2026-12-04: a parent on the axis is **accepted** with
      its H in `moves`. A turn about a line through a point keeps every
      distance to that point, so C–H holds, and that is the methyl rotor
      (SHELXL's rotating `AFIX 137` group, written `R`/`calc`). The rule is
      "a torsion parts the pair when it turns exactly one and neither is on
      its axis". A body whose every atom rides is refused outright, with or
      without torsions: no atom is left to be a parent, and
      `set_riding_lengths` already refuses to build one.*
- [x] Tests in `tests/test_rigid_body.py`: the split is refused; the positive
      arm builds the same body with the hydrogen in `moves`, turns it 120°,
      and keeps C–H at its riding length.
- [x] A Z-matrix body's torsions under the same check, if PR #1665 has
      merged; otherwise an `### Inherited` entry in WP-1814.
      *PR #1665 is open (conflicting) on 2026-12-04, so WP-1814 carries the
      entry. Its `riding_parents` answers a Z-matrix body by the H line's `b`,
      so the check reaches Z bodies with no edit here.*
- [x] Skill: none, unless a reference row names building a body with
      torsions and riding hydrogens; the refusal's text is the guidance.
      *No skill row names that (grep of `docs/skill/rietx/`). The manual's
      riding paragraph (`theory/parameterisation.md`) gains two sentences.*

## Acceptance

The split is refused with both fixes named, and the positive arm keeps the
riding length after a turn.

```sh
.venv/bin/python -m pytest tests/test_rigid_body.py -q
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #1986. WP-1810 (riding hydrogens, the CIF flag), WP-1805 (the body),
  WP-1816 (declared bonds), WP-1814 (Z-matrix torsions).

## Handover log

- **2026-12-03** — created, from the 2026-12-03 issue triage (issue #1986).
  Checked against the tree at `81eb1425f`: the validator compares no torsion
  with `riding`, and the parent is inferred by `riding_parents`, not
  declared. No open WP owns it: WP-1816 stores declared bonds for the anti-bump
  builder (P3, a different seam), WP-1814 is the Z-matrix internals, and
  WP-1810, which made riding hydrogens, is closed. Next: the refusal and its
  two tests.
