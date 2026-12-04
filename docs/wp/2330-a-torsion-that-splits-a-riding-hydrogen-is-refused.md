# WP-2330 — a torsion that splits a riding hydrogen from its parent is refused

Milestone: unscheduled · Status: ✅ 2026-12-04 — the split is refused at build, naming the parent's riding group as the fix (PR #2007)
Track: What fires, and what stays silent
Depends on: — (1814 soft: a Z-matrix body's torsions, PR #1665)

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

- **2026-12-04** — closed (ghostshift runner, PR #2007). A rigid body can no
  longer hold a torsion that turns a riding hydrogen's parent without the
  hydrogen, or the reverse. Before, such a body built and the CIF wrote the
  hydrogen `R`/`calc` 3.21 Å from its carbon. Now building it raises, and the
  message names the torsion, the hydrogen, its parent and the two fixes. One
  edge case went the other way from this file's plan: a parent on the
  torsion's axis is accepted, because that is the methyl rotor and the turn
  keeps every C–H length.

  *Done.* `RigidBody._riding_kept_by_torsions` (`schemas/structure.py`),
  called from `_consistent`: for each (H, parent) from `riding_parents`
  (lazy import, no cycle) and each torsion, refuse when exactly one is in
  `moves` and neither is on the axis. The fix names the parent's whole riding
  group (from `/code-review`: naming one H sent a methyl's user round three
  times). A body whose every atom rides is refused before `riding_parents`
  is called, with or without torsions. `set_riding_lengths` validates its
  copy, so it refuses the split too. Tests in `tests/test_rigid_body.py`: the
  refusal both ways plus the builder path; the positive arm parametrised over
  "parent and H turn together" and "methyl rotor, parent on the axis", each
  turned 120° keeping C–H at 0.96 Å to 1e-12 while the H moves; the
  all-riding refusal. Removing the call turns two of the four red; dropping
  the axis skip turns the rotor arm red. WP-1814 `### Inherited` carries the
  Z-matrix case (PR #1665 open and conflicting today; its `riding_parents`
  answers a Z body by the H line's `b`, so the check reaches Z bodies with no
  edit). The manual's riding paragraph (`theory/parameterisation.md`) gains
  two sentences. No skill row names bodies with torsions and riding H.

  *Measured.* Fast selection (`-m "not slow"`, `[dev]` venv, cpython 3.12
  arm64, macOS 26, tree 882708123 = origin/main 8a7542bd1 + this branch):
  16670 passed, 480 skipped, 31 xfailed, 608 s. This branch adds 4 test
  cases (3 functions, one parametrised over 2), all passing and none
  skipped; the base was not run. The added tests take 0.01 s together
  (`tests.added_test_times`, local junit). Full suite not run: the change
  is a refusal at build and moves no measured number. After merging
  origin/main (11 commits, none in these files), the body, riding, torsion,
  docs-consistency and params-surface files: 281 passed, 1 skipped.

  *Siblings, and what was not generalised.* Every other path to a body goes
  through `RigidBody` validation (`add_body` and `body_from_atoms` through
  `Phase.model_validate`, `set_riding_lengths` through `model_validate`, a
  history or `.rxt` read through the schema). The general "a moved set crosses
  no bond but its axis" check stays with WP-1816, which needs declared bonds.
  A rotation about an axis through the H itself is accepted by the same
  distance argument. Two torsions with identical axis and angle that split a
  pair between them are refused, though their sum would keep it.

  *Settled calls.* (1) Parent on the axis accepted, amending this file's
  edge-case line: geometry (a rotation about a line through P keeps |PH|) and
  practice (SHELXL `AFIX 137` rotating methyl, written riding). (2) An
  all-riding body refused outright: `set_riding_lengths` already refuses to
  build one, and no atom can be a parent. (3) A project whose history holds
  such a body now fails to open: the body was writing wrong numbers, and
  rietx's users are few and in direct contact (memory). (4) No diagnostic
  code: the sibling refusals in `_consistent` raise plain `ValueError`, so
  the audit table gains no row and the generality judge was not triggered.

  *Reader output.* `tests.reader_output` exit 0, unchanged.

  Next: none in this WP. When PR #1665 merges, WP-1814's inherited entry adds
  a Z-matrix case to the test pair.
- **2026-12-03** — created, from the 2026-12-03 issue triage (issue #1986).
  Checked against the tree at `81eb1425f`: the validator compares no torsion
  with `riding`, and the parent is inferred by `riding_parents`, not
  declared. No open WP owns it: WP-1816 stores declared bonds for the anti-bump
  builder (P3, a different seam), WP-1814 is the Z-matrix internals, and
  WP-1810, which made riding hydrogens, is closed. Next: the refusal and its
  two tests.
