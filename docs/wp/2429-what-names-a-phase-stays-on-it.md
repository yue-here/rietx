# WP-2429 — What names a phase stays on that phase

Milestone: unscheduled · Status: ✅ 2026-12-31 — a constraint, a fitted value or a recorded intensity stays on its phase through any change of the list; one that does not say which phase is meant is refused (PR #2685)
Track: What fires, and what stays silent
Depends on: 2140 (the rule for atoms, which this extends)

## Goal

A tie, a restraint, a fitted value or a recorded intensity stays on the phase it was given for, through every
way the phase list can change. Where rietx cannot tell which phase that is, it stops and says so.

## Context

- **Where it came from.** WP-2140 (PR #2681) closed this gap for atoms and listed four that stayed open: phases,
  a phase taken out of the list in place, a label another atom takes, and values matched by place in a series
  and in the history.
- **The ruling.** Yue, 2026-12-28, was asked on PR #2681 whether `edit()`, `fit()` and `run_stage()` should stop where
  rietx cannot tell which atom a tie or a restraint belongs to. The answer: "Atom labels: make it robust for the future, don't
  worry about any existing fits". Yue spoke of atoms. Doing the same for phases, series and history steps was
  Claude's decision, on Design Rule 1, that an open choice is surfaced. **Yue approved it on 2026-12-31**, with the
  refusals of § What stops now.
- **The mechanism.** A path numbers its phase (`phases.1.lor_size`), so it is on another phase once the list changes.

## Design

**One rule for atoms and phases** (`twins._same_items`). An item under the name it had is that item. An item under
a new name is the old one renamed where it alone holds exactly what the old one held, the name apart. Two missing
or two arrived items with the same contents name neither.

Measured on `d3301a10a8`, with a reference on phase B of a model A, B. "Each kind" is a tie as target, as source or as
a formula, a linear and a formula restraint, and a value restraint held by either phase.

| The change | Before | Now |
|---|---|---|
| `edit`: B renamed beside a phase added or removed | dropped with a warning; a value restraint of B's own landed on A | follows, with a warning where the number changed |
| `edit`: C, under a new name, where B stood | every kind on C, no word | refused |
| `edit`: B gone and C elsewhere | dropped with a warning | refused |
| `edit`: B removed, nothing added | dropped with a warning; a value restraint held by A stayed on `phases.1`, which was gone | dropped with a warning |
| `edit`: a bare cell where B stood, as Adopt puts it | every kind on the cell, no word | dropped with a warning |
| in place, then `fit`, `run_stage` or `edit`: insert, reorder, replace | every kind on another phase, no word | refused |
| in place: the last phase removed | a tie skipped with a warning, and the fit ran | refused |
| in place: B renamed or changed where it stands | follows | follows |
| Le Bail or Pawley intensities of an earlier step, then a phase put in front | A's intensities started the new phase | each starts its own phase |
| series: `prepare` renames N1 to X9 and replaces O1 by F1 | N1 took F1's occupancy, 0.95 for 0.80, on the next pattern | N1 takes X9's |
| series: `prepare` replaces B by D | B took D's cell, 5.0 for 3.6 Å | B keeps its own |
| `merge`: one branch replaced B by C, the other moved B's scale | C took it | C keeps its own |
| `cherry_pick` of a stage on B, where C stands now | it freed C | the path is left out, with a warning |

**In place, the phase object tells.** `Refinement` remembers which phase object each number was
(`_phases_known`). `_settle_phases` compares at `fit`, `run_stage`, `edit` and every verb that records a step, since a
checkout takes a recorded step as right. A restraint written since the
change is read as written.

**A series asks for the object first** (`twins.value_moves`), then the contents, then the label. A value belongs to
an atom and not to its label.

**A fit's esds are no part of what an item holds** (`twins.contents`). A fit's own step stores none and the working model
does, so an atom renamed straight after a fit read as another atom. `merge` and `cherry_pick` then left out its values and
its stage. A distortion-mode record, an extra component and an emission line are told by the same function. Between two history steps a phase is also told
without its restraints, since the edit that renamed it had renumbered or dropped them by the time its step was written.

**A merge and a picked step walk the history** (`refine._paths_since`), so a rename is matched at the step that
made it, before a fit moved the values.

**A name another one took.** O5 renamed while O4 takes the label O5: a reference stays with the label (Yue,
2026-11-09). A warning now says it is on another atom. The same holds for a phase's name.
The warning needs O5 to be otherwise unchanged. An edit that also changes it leaves nothing to say where it went.

### What stops now

With a tie or a restraint on phase B, each of these went through before.

- An edit that renames B and also changes it.
- An edit that puts another model where B stood, under a new name.
- An edit that removes B and adds a phase.
- An edit that renames B and appends an unchanged copy of it.
- An edit that renames B on a structure kept from before a fit.
- `edit`, `fit`, `run_stage` and every verb that records a step, after phases were inserted ahead of B, reordered, replaced or removed in
  `ref.structure` itself.
- A series whose `prepare` replaces a phase a restraint names, or renames and changes it. The same for a tie of the
  `Refinement` a series is started from (WP-2430, on main since 12-29), which is refused at the start where that
  fit's own phase list was changed in place.

With nothing declared on B, each still goes through. So do a rename, a phase added, removed or
moved in an edit, a model swapped under the same name, a bare cell in a model's place, the GUI's rename and add, a CIF
added as another phase, and a project opened again (`tests/test_phase_references.py`).

### Not generalised

- A joint fit takes its structure once and has no edit.
- `ref.structure` replaced by a copy and then reordered, where two phases share a name: the objects are new
  and the names are alike, so nothing tells which moved. Two phases of one name are rare.
- A series' trajectories match a phase by its name alone, as WP-1991 built them, so a phase `prepare` renames is
  a phase of its own there.
- The free set and a site's count still follow the place where the list keeps its length. Both are read again: the
  count at the site's coordinates, the free set by the next plan.

- What places an atom's site count again (`refine._phases_before`, `_sites_before`, WP-2418) still pairs by place where a name
  is gone. The count is then read at the coordinates.
- A rigid body in `merge`, `cherry_pick`, `diff` and the GUI's stage ticks is WP-1811's (issue #2725).
- A tie a series takes from a `Refinement` follows its atom and phase. One on a list entry (a background point, an extra
  component) that `prepare` renumbers does not follow it.

### Settled by Claude

Yue approved the widening and the refusals on 2026-12-31, which covers 1, 2 and 4. The rest stand as settled. A blind `decision-check` picked the same option on all seven. Most important first.

1. **A phase list changed in place refuses, and is not followed.** Ground: Design Rule 1, and what a tie on an
   atom lost in place already does. The object says where each phase went, so following is possible for a tie. A
   restraint on a path is part of the structure being changed, and the caller may have corrected it already.
   Alternative: renumber with a warning. The checker called this the closest of the seven.
2. **An edit that takes a named phase away and brings another in is refused.** Ground: the atom rule and Design Rule 1.
   Alternative: drop the constraint with a warning, which is kinder to a swap of one impurity model for another.
3. **A name another atom or phase took gives a warning.** Ground: Design Rule 4, and the edit already names each
   constraint that followed or was dropped. Alternative: silence, or a refusal, which Yue's 2026-11-09 ruling excludes.
4. **A series never matches by place, and says nothing where a new atom starts from the declared values.**
   Ground: a start value should not change the answer. Alternative: raise.
5. **A merge follows names through each step.** Alternative: compare the two end states by name, which loses the values of a
   phase renamed on one branch. Since 2027-01-01 a merge names the values it leaves out in a Python warning.
6. **Recorded intensities and the free set follow in silence.** Nobody declared them.
7. **A new WP, not WP-2140 reopened.** Ground: `TEMPLATE.md`, "what a closed WP's fix did not cover is a new WP".

## Tasks

- [x] Reproduce each gap, for each kind of reference and each call.
- [x] One rule for atoms and phases, in `edit`.
- [x] The phase list changed in place.
- [x] A series, `merge` and `cherry_pick` stop matching by place.
- [x] The warning for a name another one took.

## Non-goals

- A key for a phase in place of its number. A path stays `phases.0`.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_phase_references.py tests/test_restraint_renumbering.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
```

## References

- [WP-2140](2140-every-atom-is-named-by-its-unique-label.md) § Design: which old atom a new one is.
- [WP-1991](1991-a-site-and-its-own-image-are-one-atom.md), which matched phases by name.

## Handover log

- **2027-01-02** — a merge of two history branches no longer records a model that the next call refuses. One branch
  makes a phase cubic, the other changes its `b`. `Refinement.merge` now raises a `ValueError` that names both steps and
  gives the reason. The refinement and its history file stay exactly as they were. The same check covers a displacement
  tensor the site symmetry forbids. A value past the preferred side's limit raised before too, but with `prefer="theirs"` the
  history had already moved to the other step. A merge that worked before gives the same model, warnings and step.

  *Settled by Claude* under CLAUDE.md § Invariants (WP-1035): a whole-model swap is checked by building its table, and
  `edit` already refuses this way. The merged model is built on a copy first, so nothing has to be undone. Alternative: repair
  the model, by dropping `b` or lowering the symmetry. That is the caller's choice, so the message gives two ways on: prefer
  the other side, or set the wanted values on this one.

  *What the refusal costs.* One branch raises the symmetry and the other refines its cell lengths: that merge stops each
  time the lengths differ by more than the table's 1e-5. It never gave a usable model before.

  *The siblings*, each run on such a step. `cherry_pick` and `replay` raise before anything is recorded. `branch` and
  `checkout` go to a step as it was recorded, and the next call raises. The GUI has no merge. None of them makes such
  a step, so none is changed. A history file that holds one still opens: loading sets `b` to `a` and says so
  (`HISTORY_CELL_TIE_CORRECTED`, WP-2150). One difference stays: a forbidden tensor in such a step is accepted after a
  checkout, since a checkout takes a recorded tensor as a fit's answer (`keep_landed_tensors`, WP-2418).

  *Measured* (Windows 11, `[dev]`, Python 3.12, no jax). Fast suite: 30200 passed, 668 skipped, 31 xfailed, none failed.
  One test was replaced by six, and all six fail on `1e7892a2dd`. `tests.reader_output`: unchanged. `/code-review high`:
  no findings. The slow suite was not run.

  *Next.* Nothing in this WP.

- **2027-01-02** — a merge of two history branches now also names a value that a tie takes back. One branch ties a
  parameter to another, the other branch changes its value, and the merge prefers the first. The value was written onto
  the tied parameter, and the next call wrote the tie's over it. The Python warning of 2027-01-01 now names the path.
  The merged model is the same as before, and a series says nothing, since it runs no merge.

  *Settled by Claude* under Design Rule 1 (an act is recorded) and the blind check of 2027-01-01 (shift call F3), which chose
  a Python warning and no new diagnostic code. Only a value the merge took from the other branch is named, and only where the
  tie gives another value. Where both branches tie alike, or the tied displacement leaves a merged coordinate where it is,
  nothing is said. Alternative: name every tied path the other branch changed.

  *Found, not fixed.* A merge can write a model that no later call accepts. One branch makes a phase cubic, the other
  changes its `b`, and the merge records `a` = 3.6 and `b` = 3.7. The merge raises nothing, and the next call raises a
  `ValueError` that names `b`. `tests/test_phase_references.py` holds the case.

  *Next.* Nothing in this WP.

- **2027-01-01** — a merge of two history branches now says which values it leaves out. Before, a phase or a
  background that only one branch had took the other branch's changes with it, and nothing said so. The merged model is
  the same as before. A series still says nothing where a new atom starts from the declared values.

  *Settled by Claude* under Design Rule 1 (an act is recorded) and the blind check of 2027-01-01 (shift call F3): a Python
  warning, and no new diagnostic code. The series half stays silent under item 4 above, which Yue approved on
  2026-12-31. The warning names only what the other branch changed or added since the two parted, since a value nobody
  moved was not lost. A phase that is wholly absent reads `phases.1.* ('Si')`, because one phase has a row per cell length and
  coordinate, and its number is the other branch's. Alternative: name every value with no place on the preferred side.

  *Not done.* A value merged onto a parameter that the preferred side ties is still overwritten by the tie at the next
  table build, without a word.

  *Next.* Nothing in this WP.

- **2026-12-28** — a tie or a restraint now stays on the phase it was given for. Before, putting another
  phase in its place, or changing the list of phases, could move the constraint to a different phase without a word. A
  phase can be renamed while others are added or removed. Where rietx cannot tell which phase is meant, it stops and says
  what to do. Some edits that went through before stop there now (§ What stops now). A series, a merge and a step picked
  from another branch no longer mix up two atoms or phases that share a place in the list. The work is closed (PR #2685).

  *Where it is filed.* No open WP owns this. WP-1991 and WP-2140 are closed, and `TEMPLATE.md` sends what a closed WP's fix
  did not cover to a new one.

  *Measured* (Windows 11, `[dev]`, Python 3.12, no jax). Fast suite: 28772 passed, 655 skipped, 30 xfailed and 3 failed, on the branch before main moved to `38a14247cb`. The three were documentation checks (a stale name in a docstring, a page over its size cap). They are fixed and pass. With `38a14247cb` merged in, the related files, the documentation checks and the files that merge touches: 1963 passed, 2 skipped. The full fast suite was not repeated there.
  Related slow rows: 128 passed, 10 xfailed, none failed, in 19 files, before that merge. `tests.reader_output`: unchanged, exit 0. Main's own count was not measured here. The full slow
  suite is started on the branch after the last push.

  *Cost.* An edit of one value, on two phases of 300 atoms each with a tie between them: 0.30-0.40 s, against 0.25-0.38 s before.
  The check in `fit`, `run_stage` and each verb takes 5 µs where nothing moved.

  *Review.* `/code-review high --fix` found five defects, all fixed. A verb such as `set_values` recorded a step
  with a constraint on the wrong phase, and a checkout then took that step as right. A phase `prepare` adds lost its recorded intensities
  between patterns. The refusal's advice on a restraint did not work. A `constrain` that edits the
  structure put one phase's cell on another, on main too. An atom under a removed atom's label was read as that atom in a series and
  in `cherry_pick`.

  *Generality*, by the `generality-review` agent, on the tree before those five fixes. No row of the table changes. Renaming by
  contents, the refusal in `edit` and the warning for a taken name: `holds`. The refusal after a change in place:
  `weak`, for the verbs that did not ask. Answer: fixed, by the first of the five. `predict` needs no check, since it reads values and no
  tie. The series and the merge: `weak`, since neither says what it leaves out. Answer: not added. Nobody asked
  for the message, and it goes to the maintainer as a proposal.

- **2026-12-31** — Yue approved the rule for phases, series and history steps, with its refusals. The branch now holds today's main,
  and the work is closed (PR #2685).

  *A fault found and fixed.* An atom or a phase renamed straight after a fit was taken for another one, so a later merge left
  out its values and a picked step did not free it. Reproduced on two phases fitted for scale and Biso. The esd was the
  only difference between the two records.

  *What main had gained that still matched by place*, each fixed with a test that fails without it. A series started
  from a finished fit put its tie on whatever phase stood in the tied one's place. The list of moments a series starts at the
  floor named another phase's atom. A displacement fixed by a person stayed fixed on another model's atom in the same
  place; it now follows its atom through a new name too. A symmetry code in an old history was read from another
  phase, and not from the same phase under a new name.

  *Review.* A fresh agent read the merge against both parents and found nothing lost. It found one older fault, now fixed with a
  test: where the edit that renamed a phase also rewrote that phase's own restraint, a later merge or picked step took it for another phase.

  *Settled by Claude*, and a blind `decision-check` picked the same on both. A series started from a fit refuses where `prepare` replaces a tied phase, and where that fit's phase list was
  changed in place. Ground: the approved list names both cases for a tie, "a series whose `prepare` replaces B" and "then a
  fit". Alternative: drop the tie with a warning. And a fixed displacement is paired by all an atom holds except the
  displacement, since the change of form is the change being made. Ground: the rulings of 2026-12-05 and 12-31, that a fix holds.
  Alternative: exact contents, which loses the fix where one edit renames the atom too.

  *Measured* (Windows 11, `[dev]`, Python 3.12, no jax). Fast suite at `2db858cac9` (main as of `534f4ba3c5`): 29947 passed, 668 skipped,
  30 xfailed and 1 failed, a manual page 100 characters over its size cap, now shortened. Slow rows on ties, restraints, series and history, in 21
  files on the same tree: 103 passed, 11 skipped (8 for want of jax or torch), 4 xfailed, none failed. Main then moved to `6af08191dc`
  and was merged in with no conflict: the related files and the documentation checks were run again there (1828 passed, 1 skipped, and the same page 31 characters over, cut again and passing), the full
  fast suite was not. `tests.reader_output`: unchanged. The full slow suite is started on the branch after the last push.

  *Next:* nothing in this WP. Rigid bodies in a merge or a picked step are WP-1811's.
