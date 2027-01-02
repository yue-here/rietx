# WP-2435 — A restraint names its symmetry image by the group's own operation

Milestone: unscheduled · Status: ✅ 2026-12-31 — a restraint names its image by the CIF code and keeps its contact (PR #2748, merge `a391a40a74`); a fixed Biso stays fixed as a tensor, and a structure saved alone opens with a warning (PR #2761)
Track: What fires, and what stays silent
Depends on: —

## Goal

A bond, angle or anti-bump restraint keeps the contact it was written for after its atom lands on a
special position, on every later fit, edit and reopening. A stored project from before the change
opens with the same contacts, or names the restraint whose contact it cannot tell.

## Context

**The defect (#2719, reproduced at `4240f87aa2`, Windows, `[dev]`, to the issue's digits).** `op_index` is a
place in the atom's own list of images, `PhaseSites.ops`, one operation per distinct image. The list
is shorter on a special position. In the issue's `C 1 2/c 1` cell, O1 is written as two half atoms and
lands on the twofold axis in the first fit. The user restates its occupancy to 1, as
`SITE_MULTIPLICITY_KEPT` suggests, and refits. The Mn-O1 bond held at 2.122 Å goes to 3.898 Å and Rwp from
0.0009 to 0.4840, with no message about the restraint. It goes wrong in both directions: a number from the
long list read in the short one, and rows rebuilt by `anti_bump_restraints` on the short list
read in the long one. `Refinement.edit` refuses a re-pointed `op_index` (WP-2140), but
`twins.restraint_images_moved` skips an atom whose coordinates did not change.

**Measured by the reporter** (a prototype on `4240f87aa2`, 294 simulated structures in 8 groups; not re-run
here). After the occupancy is restated, 120 of 1332 rows hold a wrong contact in silence and 711 raise.
With `op_index` counting the group's operation list, both are 0. The prototype adds 58 lines and removes 68.

**What rietx does elsewhere.** Its geometry table prints each image as the CIF code `n_pqr`
(`model/geometry.py`, `_symop_index` and `_symmetry_code`), n being the place in the group's list. `GeometryRequest`
(`schemas/results.py`) takes the same code as input, `("C1", "2_655")`. A restraint counts the
short list instead, so an operation number copied from the table into a restraint is wrong on a special position today.

**Practice.** CIF names an image by `n_pqr` in a restraint too (`templ_attr.cif`, `site_symmetry`; `cif_restr.dic`,
`_restr_distance.site_symmetry_1`). GSAS-II's `searchBondRestr` stores the operator's number in the group's list with a
centring part, an inversion part and a cell shift (`GSASIImath.py`, `GSASIIspc.GenAtom`; read at `dba7ffb13a`, concepts only).
SHELXL's `EQIV` states the operation itself (manual, through a search summary). TOPAS takes a site name and an
equivalent-position number; its reading on a special position was not checked.

**Code to touch.** `schemas/structure.py` (`BondRestraint`, `AngleRestraint` and the other imaged kinds),
`model/restraints.py` (`_resolve_image` and the anti-bump builder), `crystallography/twins.py`
(`restraint_images_moved`), `model/geometry.py`, `report/body_misfit.py`, `refine.py`, and the read step beside
`schemas/migrate.py`'s label step (schema 0.64).

**Kind and tier.** What the number means is convention (Rule 5), so it adds no heuristic. A stored number whose list cannot be
told is an open input. It is surfaced and named, and never guessed (Rule 1).

## Ruling

**Yue, 2026-12-30: the CIF code**, option 1 below. A restraint names its image by the code `"2_655"`, counted in the group's list,
and `op_index` raises, naming the new form. The question was his because a stored format changes and a field scientists
type is renamed. Still open for the build: a shift past four cells has no code (`SYMMETRY_CODE_MAX_SHIFT`). The options he was given:

1. *The group's list, written as the CIF code* `"2_655"`, with `op_index` raising and naming the new form. Every script
   that sets `op_index` is edited once. A shift past four cells has no code (`SYMMETRY_CODE_MAX_SHIFT`) and needs an answer.
2. *The group's list, under the name `op_index`* (the reporter's proposal). Scripts run unedited. A number written for an atom
   already on a special position can change meaning in silence: 43 % of such numbers by the reporter's count, 51 % by
   a coarser one here (4063 of 7943 over 230 settings).
3. *Keep the number, store which list it counts, and refuse when the list changes.* An error replaces the wrong contact, and the
   user works out the new number.
4. *Nothing.*

1 and 2 need the read step. The structure is stored beside the number, so it translates exactly, except a number written
before its atom landed. Dropped: storing the image as a position, since after a later move of 0.1 to 1.5 Å another image was
nearest in 62 % of the reporter's cases.

The recommendation was 1. The group's list was a clear call and the new spelling a lean, under the ruling of 2026-11-23 ("Rename, with
refusal"). The blind check of 2026-12-30 picked the same and added option 1 to a list that lacked it.

**Yue, 2026-12-31: a fixed Biso stays fixed as a tensor.** Asked whether a tensor switched on for an atom whose Biso a
person fixed should start fixed, he answered yes. It extends his ruling of 2026-12-05, that the package never
frees what a person fixed ([rulings.md](../rulings.md) § Defaults and bounds).

**Settled by Claude, at Yue's word on 2026-12-31: a structure saved alone opens with a warning.** He left the choice to
Claude's judgement. A `Structure` JSON from 1.15 or earlier has no history beside it, so a number that fits two images cannot be
settled. The build had refused it. It opens on the image an earlier release fitted, and a Python warning names the
restraint, the codes and the choice. The ground is his ruling of 2026-11-03, "old files must always open". The alternative was to keep the refusal, as
Mike's first review of the question said to. It never guesses, but the file then opens only after its JSON is edited by hand.

**Settled by Claude on Yue's criterion of 2027-01-02: new Stephens terms stay left to the plan.** Asked whether they should
start fixed where a person had fixed `lor_strain`, he leaned to "the option least confusing for agents". That is today's behaviour. An
agent adds the block with `StephensStrain.isotropic(ppm, cell, vary=None)`, whose docstring says the plan frees it, and passes
`vary=False` there to hold it. `Phase._one_strain_model` tells it to set `lor_strain.vary=False` first, so that fix is a step of the
recipe. Starting the terms fixed would make the documented recipe refine nothing. It adds no code. The alternatives are in
the 2027-01-02 entry below.

## Non-goals

- The nearest-image default, a restraint that names no image. It is unchanged.
- How a site keeps its count after a landing (WP-2052, WP-2418).

## Tasks

- [x] Yue's answer on the form (§ Ruling), 2026-12-30.
- [x] The restraint kinds take the CIF code and `op_index` raises, naming it. `_resolve_image` and the anti-bump builder count the group's operation list. The edit refusal stays for a
      changed group or operation list.
- [x] The read step for stored documents, naming each restraint whose list cannot be told.
- [x] Tests: the issue's script; the short-to-long case with `anti_bump_restraints`; a stored document from
      1.14.0 with an image on a special position; the translated contacts equal to the old ones. Obs/calc/diff PNGs to `tests/output/`.
- [x] Manual: `guides/restrain.md` and `reference/parameter-table.md` say what the number counts.
- [x] Skill: the `HISTORY_RESTRAINT_IMAGE_UNSTATED` row of `references/diagnostics-reading.md` states the new form, or none if it does not change.

## Acceptance

The issue's script holds Mn-O1 at 2.122 Å on both fits, with Rwp 0.0009. Every stored restraint in the test
documents opens on its old contact or is named.

```sh
.venv/bin/python -m pytest tests/test_restraints.py tests/test_restraint_renumbering.py
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #2719, with the reporter's proposal and counts.
- COMCIFS, `templ_attr.cif` (vendored in `tests/data/cif_dictionaries/`) and `cif_restr.dic`: the `n_pqr` symmetry code.

## Handover log

- **2027-01-02** — follow-up 6 below is built (branch `small-fixes-0102b`). A tensor read from a TOPAS file leaves its Biso to the plan
  when it is switched off, where the Biso came back looking fixed by a person. The CIF and Jana readers already wrote it so, and no
  other reader builds a tensor.
  - *No fit moves.* With the tensor on, three plans on a two-atom synthetic pattern gave the same free rows, holds, values, esds, Rwp and
    messages from a Biso at `False` and at `None`.
  - *Settled by Claude under the ruling of 2026-12-31, with a blind check that picked the same:* the recipe in `help.py` changes a Biso
    only where it is set to refine (`None if atom.biso.vary else atom.biso.vary`), as the GUI's switch does. A plain `None`, which the
    follow-up proposed, would release a Biso a person had fixed when the recipe runs inside an edit. Writing nothing was the smaller
    option; the printed line would then raise on a refined Biso.
  - `Atom`'s refusal of a tensor beside a refined Biso says `biso.vary=None`. `Phase._one_strain_model` still says
    `lor_strain.vary=False`, since the 2027-01-02 settlement above rests on it.

- **2027-01-02** — follow-up 7 below, a fixed isotropic strain replaced by a Stephens block, was looked at and not built. It waited on Yue; settled the same day (§ Ruling).
  - *Why it is his.* `docs/rulings.md` says a ruling applies to the case it was given for, and widening one goes to him. The
    answer of 2026-12-31 names Biso and its tensor. A blind `decision-check` sent the call to him on that ground.
  - *Where the pairs differ.* The GUI writes the fixed Biso into the tensor, so the fix holds the same displacement. A
    `lor_strain` fixed at 0 has no block to match, since S = 0 is no legal start for a fit. The GUI starts S at 1000 ppm
    of ΔM/M. Held there, it widens every peak by 0.057°·tanθ, a width nobody chose.
  - *Options.* (1) S arrives fixed, as the tensor does. (2) S arrives fixed only where it draws the fixed width, so a
    `lor_strain` fixed at 0 is left to the plan. (3) As now: declaring the block releases the strain, and the
    plan refines S. The checker leaned to fixing S.
  - *Today, on `main` at `84373d005b`.* After `set_vary("phases.0.lor_strain", False)` or `hold`, which is the same call, an edit that adds the
    block leaves each S at `None`. `sample_refine` and `series_sample_refine` then free it. An `.rxt` document cannot add the block.
  - *The advice to change with (1) or (2).* `Phase._one_strain_model` refuses the block beside a free `lor_strain` and says to set
    `lor_strain.vary=False`. Followed in a step of its own, that would fix S too. `None` passes the same check.
  - *The way back.* Taking the block off returns `lor_strain` as it was left, and the checker picked that.

- **2027-01-02** — the warning of a structure saved alone gives, per restraint, what it measures with each copy it could mean, and its
  target where it has one (Yue, on PR #2748). The values are shown and nothing is chosen by them: on step n0002 the angle's 90° target is
  nearer the copy it was not written for. 288 named restraints open in 0.06 s on a Mac.
- **2027-01-02** — three follow-ups from Yue's review of PR #2748 (1 to 3 in the list of 2026-12-31), merged with PR #2761.
  - *A saved fit that already held the wrong contact* opened with no note. `HISTORY_OTHER_IMAGE_RESTRAINED` now names each such
    restraint while its atoms stand where that fit put them, with both codes, the value at each and the step to fit again from. Which list
    a fit counted is that release's rule (`stored_images.settle`). For 1.11 to 1.14 it matters whether two stages were one call: a
    `refit_key` note ends a call, a stage inside a plan records the plan's own 1e-6 `ftol` or its movement slack, and the closing stage has
    its name (1.11 and 1.12 recorded the closing window tolerance on every `run_stage`, so that alone tells nothing). Where none is there it says
    "may have". A call stopped part way and run again reads as one call, with no note. A restraint taken out or changed since is
    named too, and a later fit of the cell alone does not end the note, since the atoms stand where the wrong contact pulled them. At a
    merge each coordinate is followed to the parent it came from. On
    1.14.0's own history a fit from the step named meets the restraint (Rwp 0.0009), and one from the saved coordinates stops at 0.467.
  - *The GUI* answered a limit set beside a named row with a list of validation errors. It gives the note's sentence.
  - *A shift of -5* has the code digit 0. It was read and never written; now it is both (-5 to 4).
  - *Left:* `replay` leaves a named row out with no message.

- **2026-12-31** — closed. PR #2748 (Mike's, merged as `a391a40a74`) made a restraint name its symmetry copy by the CIF code. PR #2761 adds
  the two answers Yue gave today. A displacement a person fixed stays fixed when it turns from Biso into a tensor or back, where the plan used to refine
  the tensor. A structure file saved without its history opens where a restraint's copy is in doubt, and says which copy it took.
  - *The fix.* `twins.carry_displacement_fix`, run by `Refinement.edit` (the GUI's switch goes through it) and after a series' `prepare`
    hook. It compares the working model with the new one, so a structure built or changed in place in Python is not a switch, and the recipe's
    own `biso.vary = False` is not read as a person's fix. Reading a CIF is left alone. An edit that sets the new form to refine wins.
  - *Settled by Claude, with a blind check.* A tensor with any movable component fixed gives a fixed Biso (`combined_setting`'s rule; the
    alternative was all of them). A Biso fixed before its tensor comes back left to the plan if the tensor was set to refine since, and fixed if the
    tensor was only returned to the plan. I had kept it fixed in both; the check pointed out that `True` can only be the person's own release.
  - *The structure read alone.* Release 1.15.0 was run on 60 synthetic files: O1 beside, landed on and exactly on the axis, each number 0-8 and a shift with no
    number. Where a number fits two copies, the copy taken is the one 1.15.0 compiled. **1.15.0 itself refused a shift with no number**
    (WP-2425); releases up to 1.14 ignored the shift and fitted the nearest copy, so that is what opens. A shift past four cells and a number past
    the group's list have no code to open on and stay refused. The channel is `UserWarning`, as `crystallography/standards.py` and `bodies.py` use; no
    diagnostic code or audit row was added.
  - *Code review.* Four findings, all taken: a flag on a component symmetry holds at zero, an edit that also changes the group, `POST /api/project/new`
    dropping the warning, and three passages that still said such a file is refused. Two of those are other PRs' release notes and are left to the lead.
  - *Checks.* Fast suite, Windows, `[dev]`, before the last merge of `main`: 29644 passed, 666 skipped, 30 xfailed. The added tests took
    2.2 s there. The full suite did not run. `tests.audit_delta` and `tests.reader_output` report no change, so no judge was sent.
  - *Follow-ups, none built.* (1) A note for a saved fit that already held the wrong contact. (2) The GUI gives many validation errors on a named row
    where one is meant. (3) The `1_055` shift: a digit 0 is read as −5, though the writer stops at −4. (4) The release-note sentences in
    `2719.files-that-change.md` and `2528.files-that-change.md` that say a lone structure is refused. (5) Wording of the
    `HISTORY_RESTRAINT_IMAGE_UNSTATED` audit row. (6) The TOPAS reader and the recipe in `help.py` write `biso.vary = False` beside a tensor though
    nobody fixed it, so switching that tensor off leaves a fixed Biso; `None` would do. (7) An isotropic strain a person fixed is replaced by a Stephens
    block left to the plan, the same question for another pair, and Yue has not been asked.
  - *Next:* nothing in this WP.
- **2026-12-30** — merged with `main`, which has #2734 and #2528, after Yue's review of PR #2748. The closing search no longer
  takes the fit's own images (`sites=`), and the "settle first" advice is gone; it tries every operation and measures a landed atom on the
  position itself. Schema 0.65 was `Phase.modulation`'s already, so the codes share it. A build between 1.15.0 and
  this one wrote image numbers at 0.65; the old fields' names tell those files apart, not the version.
  - *Opening an old history.* Each site's list is worked out once: 100 steps of 288 rows open in 1.1 s, from 2.9 s (`main` 0.7 s).
  - *A restraint typed again after a landing* (Yue's second pass). A bond replaced by one for another contact can repeat the number
    in its old place, and it opened on the old contact with no message. A restraint now keeps the old code only where its target or
    distance limit is unchanged too; otherwise it is named. A change of `sigma` or `weight` keeps the code. A plane has no
    target, so one typed again with the same atoms and numbers still reads as the old one.
  - *An atom set exactly on a position* that an earlier step had it beside keeps both readings when its restraint list is edited later.
    The reader had looked only at the step itself, and read the number in the short list with no message.
  - *Next:* review.
- **2026-12-30** — built. A restraint now keeps its contact when an atom lands on a special position, since it names the
  copy by the code the geometry table prints. The issue's script holds Mn-O1 at 2.122 Å with Rwp 0.0009 on both fits (`main`: 3.898 Å
  and 0.4840 on the second), and rows from `anti_bump_restraints` hold in the other direction too.
  - *Fields.* `symmetry_j` on a bond and an anti-bump row, `symmetry_i` and `symmetry_k` on an angle, `symmetries` on a plane and a torsion.
    The old fields raise and name the code. `src/rietx/_symcode.py` is the one reader and writer of a code.
  - *Stored documents* (`crystallography/stored_images.py`, schema 0.65). A number is read in the list that the structure beside it gives.
    Where the atom landed during the history, the step before settles it: a step that begins with that step's whole list holds the same
    rows. Any other row on the landed atom fits both lists and is named by `HISTORY_RESTRAINT_IMAGE_UNSTATED`, with both codes.
    That includes rows that `anti_bump_restraints` built after a landing, whose numbers can repeat an old row's and mean another image:
    a build lists each contact once, so it never keeps the old list whole.
  - *A shift past four cells* is refused in new input, since CIF has no code for one. A stored one opens and is named. In 5877 database
    structures none of the 4.4 million contacts under 4 Å needs one.
  - *Test documents.* No stored document held an image number before, so `tests/data/stored_1_14_0_restraint_images/`, written by release 1.14.0,
    covers every kind: 13 of its 14 numbered images are translated to the contact 1.14.0 reported, and one is named.
  - *Next:* review. #2734 (issue #2720) meets this change in `model/restraints.py`. With both, its `sites=` arguments and the "settle
    first" advice are not needed; its measuring of a landed atom on the position itself still is.
- **2026-12-30** — created, from the 2026-12-30 issue triage (issue #2719). Checked against the tree at
  `4240f87aa2`: the issue's script reproduces to its digits, and `op_index` is read from the atom's own list. No open WP owns
  it: WP-2121 and WP-2140, which made restraints follow their atoms, are closed and left this case named and unbuilt; WP-2418 owns how many
  atoms a site counts for; WP-2429 (PR #2685) owns references to phases. Next: Yue's answer.
- **2026-12-30** — Yue ruled the form: the CIF code (§ Ruling). Posted on #2719, where the reporter had offered the pull request with
  the read step and was asked to go ahead. Nothing is built. Next: that pull request, or tasks 2 onward here if none comes.
