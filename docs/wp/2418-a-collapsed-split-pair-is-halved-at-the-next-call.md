# WP-2418 — a collapsed split pair is halved again at the next call

Milestone: unscheduled · Status: 🔄 2026-12-30 — every call after a fit and every file it writes keeps its site counts, and a rigid body keeps its pose and freedoms; a magnetic moment that lands on a special position still loses its fit
Track: What fires, and what stays silent
Depends on: —
Priority: P3 2026-12-28 — what is left needs a magnetic atom that a fit lands on a symmetry element, or a full-occupancy body that a fit carries onto its own image

## Goal

An atom that a fit refined as one of a split pair keeps its site count in the next call on the
same `Refinement`, and in a replay of its history node.

## Context

Moved from [2053](2053-a-split-site-the-data-cannot-tell-says-so.md) § Context, which had it from
WP-2052. It describes the tree before the 2026-12-24 session; the entry of that date says which
callers are left.

A fit keeps each site's orbit split from start to answer (WP-2052). Between calls the split is
decided afresh from the stored coordinates. A half-occupied pair that has collapsed onto its
mirror is then read as one atom on the mirror, and its scattering is halved. The callers are a
second `run_stage`, the next pattern of a series, `replay`, `predict()` on a new grid,
`suggest()`'s probe and the CIF writer's `_multiplicities`. `SITE_MULTIPLICITY_KEPT` says so at
the end of every call. The split-site test reads the fit's own split
(`orbit_split_of(refinement._model)`), so it is not affected.

### Inherited

- **2026-12-24, from WP-1990: `replay` and a return keep the split with no stored field.** They read it from the step
  the fit started from (`refine._fitted_sites`), so the last task below needs no format change. The calls after a
  return read the same counts (`Refinement._settle_split`).
- **2026-12-24, from WP-1990: `fit` can raise after it has converged.** An atom with `vary=True` coordinates that lands
  on a fully fixed position is refused by the closing table build. Fixed 2026-12-26 (`Refinement._settle_landed_sites`).

## Non-goals

- The split within one call (WP-2052) and the split-site test (WP-2053).

## Tasks

- [x] Reproduce it: a collapsed pair, a second `run_stage`, the halved count.
- [x] Keep the answer's split on the `Refinement` until an edit or a checkout.
- [x] Run every refit made after a fit under the settings that fit ended on (#2607, folded in here
      2026-12-24).
- [x] Carry the recorded free set to the new DOF numbering when a site lands on a special position.
      On the toy's mirror `dof.1` changes from y to z, and `_record_free_paths` writes the fit's old
      names after `_write_back` has carried them. So the next stage frees a z the caller had held.
      Older than the 2026-12-24 work, and it needs a DOF freed by name, not by `dof.*`.
- [x] A joint fit's leave-one-out refits (`JointRefinement._leave_one_out`, opt-in) start from the
      answer, where a coordinate's step is zero again, and the shift is read against the fit's
      whole step. A coordinate three patterns agree on reads 26 to 28 joint esds. The same call
      passes the fit's DOF names to refits that number a collapsed site afresh. Read an anchored
      row's shift from zero, and its name through `numbering_moves`.
- [x] Record it on the history node, so that `replay` keeps it. Not needed: WP-1990 reads it from
      the earlier steps, and a checkout now brings it back for the calls after it.
- [x] `JointRefinement.refit(result=)` on a fresh object starts a rigid body from the orientation and
      torsion angles it was built with, and not from the result's: those rows read 0 after every
      commit, and the result carries no orientation. Found by reading on 2026-12-24, not measured.
      Fixed 2026-12-28: the pose is read back from the atoms' rows (`JointRefinement`'s `_write_restart`).
- [x] `fit` returns its result where an atom with `vary=True` coordinates ends on a fully fixed position.
- [x] The same for an anisotropic tensor (2026-12-26: kept as fitted, `twins.keep_landed_tensors`). An atom that lands on a mirror carrying a small U12 the mirror forbids
      (O1 of the toy from y = 0.262, U12 = 1e-4 Å²) makes `fit` raise after it has converged. A U12 of 3e-4 Å² stops
      the atom short, so the window is narrow. A table built from the working models has to read such a site where
      the fit began (`ParameterTable(site_positions=)`), in `_freeze_answer`, `_table_for`, `_prepare_table` and the
      report's veto. Snapping the tensor instead would change the answer.

- [x] An edit, a series' next pattern and a second `JointRefinement.fit` keep the count of a site they leave alone.
- [x] (2026-12-28: kept as its fit began, `twins.keep_body_sites`.) A disordered rigid body that lands on a symmetry element makes `fit` raise `RIGID_BODY_NOT_INVARIANT` after it
      has converged. Two cases, both reproduced (2026-12-26 entry). One of its atoms lands on a mirror its origin is not
      on: the refusal's reason, that the next stage counts twice the images, no longer holds for a kept count. Or its
      origin lands there: its rotation then has one parameter in place of three, so the block has to be built as the fit
      began. Or `fit` returns its result with a finding, and the next call refuses, which covers both cases.
- [ ] The same for a magnetic moment the position forbids to one atom. `Phase`'s own validator refuses it, so a saved
      history would not open either. Mike's area.
- [ ] `fit` raises `RIGID_BODY_IMAGE_OVERLAP` after it has converged where it carries a full-occupancy body near its own
      image (found 2026-12-28: O1 of a two-atom body from y = 0.34 to 0.30, 0.77 Å from its image across y = 1/4).
      Returning the result has to say that the overlap is counted twice. That is a new finding, so it needs a ruling
      first.

- [x] The refinement CIF and the GUI's exports to other programs keep the fitted content of such a site (#2716,
      2026-12-30, `crystallography/one_atom.py`), and an atom renamed in place keeps its count (#2723).
- [x] A step is read right after atoms or phases were added, removed, reordered or restated in `ref.structure`
      (2026-12-30, `refine._sites_before`).

## Acceptance

A second `run_stage` with nothing freed after a collapse returns the same Rwp.

## References

- WP-2052, WP-2053, issues #1088 and #2607.

## Handover log

### 2026-12-30 (second) — a step is read by its atoms and not by their places

Ghostshift runner, branch `wp2418-atom-reorder`, on top of `issue2716-landed-atom`. It mends the fault the entry below
left.

An atom or a phase added, removed or reordered in `ref.structure` between two fits no longer spoils the history. The
next fit was right. Its replay was not, and neither was a fit after a return to it. Nothing was said.

*What it takes.* A half-occupied atom that a fit left on a special position, and then a list changed in the structure
itself. One appended atom is enough. The manual says that such a change goes into the next fit and that no step
records it (reference/figures.md), so a script or an agent can do this. The GUI and `Project` make every change through
`Refinement.edit`, and `edit` was right but for one case: a rename in the same edit as another change to the list.
A history
read back from its file is wrong and mended in the same way.

*Measured* (Windows, `[dev]`, Python 3.12, the toy of this WP, noise-free). Each row is an Rwp, and the fit's own is
7e-10 in the first four rows and 0.0009 in the last two. The columns before are the tree of the entry below, but for
the rigid body's row, which is `main`.

| changed between two fits | replay before | return and refit before | both now |
|---|---|---|---|
| atoms reversed, one added or one removed, in place | 0.24 | 0.18 | the fit's |
| two phases exchanged in place | 0.23 | 0.17 | the fit's |
| a phase added in place | 0.24 | 0.18, and `report()` raised | the fit's |
| O1 renamed and the atoms reversed, in one `edit` | 0.24 | 0.18 | the fit's |
| a landed rigid body, a phase removed in place | raised | raised | the fit's |
| O1 set on the mirror at occupancy 1 in place, then one stage | 0.67 | 0.22 | the fit's |

The last row changes no list. The step before had O1 off the mirror, so the replay counted a whole atom twice.
`report()` raised with a phase removed too.

*The cause.* `_fitted_sites` walks back from a step to the one its fit began from, and looked at the same place in each
list. A step now finds its atoms in the one before (`_sites_before`): the identical site first, then the label, then the
last one left of its species. `_labelled_as` is gone, since that covers a rename too. Where no earlier step's count
gives back the recorded Rwp, the count of the coordinates themselves is tried before the site is called unsure. That
costs one more evaluation in the replay of such a step, 80 ms for 71.

*Stored by an atom's place, checked*: ties, holds, refine settings, free paths, esds and stored values are under
the label, so they follow it. Restraints and rigid bodies name labels. A phase is still a number. A tie on a phase that
moved in place stays on the number, and PR #2685 refuses that. It is not touched here.

*Settled by Claude* (Rule 5 *Convention*: a live call already gives a count to the atom that stands at the site):

- **The match is made when the step is read.** Nothing new is stored, warned of or refused. The alternative is a history
  step for a change made in place, which would record what is still lost: the values a fit began from. Nobody has asked
  for it.

*Not done.* A history opened with no pattern cannot check an Rwp, so an atom set on its position in place is still
counted as the step before has it.

*Gates*: the 15 files on site counts, landed bodies, history and replay gave 411 passed and 1 skipped, slow rows
included. The nine new tests fail on the source of `78674736f1`. Ruff, the lint modules and the document checks are clean
(322 passed). The fast suite runs on GitHub, and the PR says how it ended.

### 2026-12-30 — the files keep the fitted content, and a rename keeps the count

Ghostshift runner, branch `issue2716-landed-atom`. The issues are #2716, #2723 and #2724, all from Mike's sweep.

A refinement CIF now holds the composition the fit had where a split atom ended on its special position. Before, the
file of a LaMnO₃ fit said La₂Mn₂O₅. The GUI's exports to TOPAS, FullProf, GSAS-II and GSAS lost the same atoms and
now keep them. An atom renamed in `ref.structure` between two fits keeps its count. In a series, a limit that a fit
ended past follows a phase that the `prepare` hook moves.

*Measured* on each issue's own reproducer (Windows, `[dev]`, Python 3.12):

| case | before | now |
|---|---|---|
| CIF formula, Z, density (g cm⁻³) | La₂Mn₂O₅, 2, 6.352 | LaMnO₃, 4, 6.569 |
| CIF read back, scale refitted: Rwp (the fit's is 0.0009) | 0.242 | 0.0009 |
| refit after an in-place rename: Rwp | 0.238 | 0.0006 |
| replay of that refit: Rwp | 0.241 | 0.0006 |
| patterns of four past the limit that say so, a phase inserted first | 1 of 2 | 2 of 2 |

*Settled by Claude* (blind check 2026-12-30, an agent given the evidence and no pick):

- **The CIF states one atom on the position** at the occupancy that keeps the content, under Rule 5 *Convention*
  (`_not_held` already states a substitution in the special details). Mike proposed this form. The alternative was
  8 positions with a negative disorder group, which powder programs count from the coordinates and so halve.
- **An occupancy above 1 is written, with a sentence.** Mike proposed a refusal. A pair truly at 1/2 refines to 0.5003
  as often as to 0.4997, so a refusal would lose the whole file of about half of the good fits. The writer already
  writes a refined 1.2. The alternative is the refusal.
- **A tensor the position forbids is written as its average** over the site group, with both tensors named, as a
  restated site already gets it (2026-12-26). Mike proposed a refusal here too.
- **A coordinate the position fixes has no su**, where the file said `0.250(51)`. A distance or an angle to the site has
  none either, since its fitted su holds that coordinate's. The alternative is to compute the su again without that
  coordinate, which needs the covariance at the writer.
- **`Structure.to_cif` and the other python writers still count from the coordinates.** They take a structure, which
  holds no count, and a new `Refinement` reads the same structure the same way. `SITE_MULTIPLICITY_KEPT` says so. The
  alternative is a mark on the atom that only writers read.
- **A count goes to the atom that stands at the site**, whatever its name. The alternative is to refuse the next fit, as
  a tie to an atom renamed in place is refused. That refusal is for a statement that would be lost, and nothing is here.

*Not done, found on the way*: atoms put in another order in `ref.structure` between two fits. The next fit is right. Its
replay, and a fit after a return to it, pair the atoms by place: Rwp 0.54 and 0.40 on the toy. The same on `main`.

### 2026-12-28 — a rigid body keeps its fit

Ghostshift runner, branch `wp2418-rigid-body-keeps-its-fit`, PR #2677.

A joint fit restarted from a saved result now puts a rigid body where that result left it. Before, the body went back
to the pose the new object was built with, and its atoms jumped by up to 0.47 Å for a start 10° off. A disordered body
that a fit lands on a mirror now keeps its result and goes on refining. Before, `fit` raised with the answer in hand, or
the next call dropped the body's tilt without a finding. What is left of this WP is the magnetic moment, which is Mike's.

*Measured* (Windows, `[dev]`, Python 3.12, simulated patterns).

A C₆Br body, Cu and Mo patterns, `JointRefinement.refit(result=)` on a fresh object:

| built off by | atoms jumped (max, Å) | the fit's Rwp | restart began at | body held, refit ended at | now |
|---|---|---|---|---|---|
| 3° | 0.14 | 0.0111 | 0.22 | 0.21 | 0.0111 |
| 10° | 0.47 | 0.0111 | 1.19 | 0.74 | 0.0111 |
| 20° | 0.94 | 0.0111 | 2.58 | 0.89 | 0.0111 |
| a torsion by 30° | 0.62 | 0.0156 | 0.56 | 0.50 | 0.0156 |

A free body walked back to the same answer, so only a held one ended wrong.

The toy of this WP with a half-occupied two-atom body, 6 free parameters:

| what ended on the mirror | after it | before | now |
|---|---|---|---|
| one atom, the origin 0.1 off | `fit` and every later call | raised | 0.00095 |
| the origin, the atoms 0.05 off | free parameters in the next call | 4 | 6 |
| the same | the next pattern, body moved 0.002 in y and tilted | 0.071 | 0.038 |

The 0.038 is a local minimum: a body stated 1.5e-4 off the mirror ends there too.

After one of these fits, the cell length a set 0.1 % longer and then set back:

| what ended on the mirror | before | now |
|---|---|---|
| one atom | every call raised, also with a set back | 6 free, Rwp back at 0.00095 |
| the origin | 3 pose freedoms of the fit's 5 | 5, Rwp back at 0.00091 |

*Done.*
- A result's rotation and torsion rows are steps and read zero, so the pose is read back from its atoms' rows
  (`RigidBodyBlock.pose_at`, `ParameterTable.turn_bodies_onto`, `joint._write_restart`). A single fit has no
  `refit(result=)`. Its restart reads the structure, which holds the pose, and a series carries that record. Rows that
  this body cannot reach to 1e-6 Å are refused.
- A sibling found on the way: with a turn, origin or cell declared per pattern, the joint result gave pattern 0's body
  atoms under the shared name. Each pattern's are rows of their own now (`_own_what_follows_a_pattern_row`).
- A landed body is marked privately with the origin its fit began from (`BodyOrigin._began_at`,
  `twins.keep_body_sites`), and a table reads the body's site symmetry there. An edit carries the mark where it leaves
  the body alone, and so does a series. A history step finds the start in the steps before it (`_body_sites_began`): the
  step's esds name the directions its fit had. A new object, a changed occupancy and a changed group read the body as a
  statement, as before.
- `SITE_MULTIPLICITY_KEPT` says for a body's atom that a new `Refinement` refuses it, and its suggestion names the body.

- A body whose own pose, occupancies and group are unchanged is the same body, so a cell set later leaves its mark, its
  atoms' site counts and their tensors (`twins.same_body`, `follow_the_cell`, `refine._counts_follow_bodies`). They were
  matched on the atoms' fractions, which a cell edit moves.
- `/code-review high --fix` had seven findings and fixed six: a new joint fit counted a landed atom at half, a
  methyl-like torsion could not be read back, a saved history lost the start of a fit of some directions, a body that
  landed whole kept its tilt when counted afresh, an edit brought in another fit's mark, and a series paired torsions by
  place. The seventh is the cell above. The agent was stopped in its second look, so its tests were read line by line.
  Each of its fixes, and each part of the cell's, was then taken out alone in a copy. At least one test fails for each,
  after five tests were added or extended where none did.
- The fast suite found one more: an edit that drops an atom a body names stopped on a `KeyError`. It is refused again.

*Settled by Claude*, under Rule 5 Convention and this WP's own precedent for a tensor. The `decision-check` agent was
given the four options blind and picked the same, a clear call with no trigger.
- A landed body is kept as its fit began. The alternatives were to lift the refusal alone, to return the result and
  refuse the next call, and to do nothing. The crux is that a tilted body's dropped directions change the curve to first
  order. A lone split atom's do not, so its rule was not the one to copy.
- A cell set after a landing leaves the body. The alternatives were to refuse the edit, and to end the kept state with a
  warning. A body is stated in Å, and the manual already named the body's own edits as what ends it. A second
  `decision-check` picked the same, a clear call. It was not blind: it had read the commit's title.
- The origin landing gets no finding, since the counts and the curve are unchanged.
- The pose is read from the atoms' rows. A new result field was the alternative, and it would not help a saved result.

*Found and left.*
- A body at full occupancy that a fit carries near its own image raises `RIGID_BODY_IMAGE_OVERLAP` after it has
  converged. Reproduced: O1 of a two-atom body from y = 0.34 to 0.30, 0.77 Å from its image. Keeping the result needs a
  finding that says the overlap is counted twice, and no ruling asks for one. It is a task above, and nothing is built.
- The anti-bump list and the released arm of `check_rigid_bodies` read a body's site from its stored origin
  (`model.restraints._site_group`). After an origin lands they take the mirror image as part of the same molecule. PR
  #2187 is open on that file.
- A series whose fit frees the shift along y alone, saved and loaded, cannot tell a landed origin from one a caller set
  there. Its second pattern reads 3 pose freedoms after a load, for 5. In memory it keeps them.

*Generality* (the `generality-review` agent, before the last two commits).
- `SITE_MULTIPLICITY_KEPT`: weak, for its advice. It left out the occupancy a body's atom needs on the position. Done
  since, with its audit row.
- `keep_body_sites`: weak, because nothing records that it fired where the origin lands. It found no dissenting refiner.
  The blind check had judged that no finding is needed there. A finding would be a new warning, so it is left as a
  proposal.
- The refusal in `turn_bodies_onto`: holds. Its message now names the held rows a result lacks, and the constant's row
  names this use.

*Gates* (Windows, `[dev]`, Python 3.12). The fast suite on the final tree gives 28345 passed, 655
skipped and 30 xfailed. The two new test files hold 49 cases, and they take about 90 s of worker time in all.

Vale gives 0 errors, ruff and CI's other lint steps pass, and `python -m tests.reader_output` exits 0. The full suite and
the slow tests did not run. The `slow` dispatch is not a runner's.

*Next.* The magnetic moment (Mike's), then the overlap task.

### 2026-12-26 (later) — two rulings

- *The warning on a tensor the fit moved.* Yue: "12a, it's fine". A caller's displacement tensor that the site's symmetry forbids is an
  error, and one a fit left when both halves of a split atom landed on a mirror warns. He asked whether the sentence has to
  stand at the top level of the rulebook, and it does not: `twins.keep_landed_tensors`' docstring holds it. The clause in the root `CLAUDE.md` is
  still there, since a runner does not edit that file. The cut is handed to the shift lead as a patch.

### 2026-12-26 (fixed positions) — what a fit left on a special position survives a tensor, an edit, a series and a joint refit

Ghostshift runner, branch `fixed-positions-1226`, on `stack/2026-12-26-c4aacd-24`. An atom refined as a split pair can
stop on its mirror. Four things then lost the fit's result or halved the pair, and all four now keep it.

*Measured* (Windows, `[dev]`, Python 3.12, simulated neutron patterns, Rwp).

| what follows the collapse | before | after |
|---|---|---|
| `fit` with U12 = 1e-4 Å² on the pair | raised after converging | 0.00089, tensor as fitted |
| an edit that changes nothing, then any call | 0.24 | 0.00089 |
| a second `JointRefinement.fit` | 0.238 | 0.00089 |
| the next pattern of a series, same data | 0.175, B negative | 0.0046, as the first |
| the next pattern of a series, with the tensor | warm start lost | 0.00089, warm |

The tensor was tried by use: `fit`, `run_stage`, a joint fit, a series, a checkout, a replay, the file opened again, an
edit from JSON, the `.rxt` document and the GUI's structure edits. All give the fit's Rwp.

*Done.*
- The fitted tensor is marked privately on the working model (`AnisoU._landed_at`), and the table carries the part the
  position forbids as a constant. Nothing is stored: a return marks it again from the step. `SITE_MULTIPLICITY_KEPT`
  names the tensor and the one a single atom there would take. A tensor a caller states there is refused as before.
- A site's count can change with its coordinates, its occupancy and its phase's group, and with nothing else.
  `Refinement.edit` keeps the count of every other site, through a rename and a reorder, and so does a return to an
  edit's step. Eleven kinds of edit are tested, eight that keep and three that end it.
- A series hands the count on where the site stands where the last fit left it. That pattern's history opens with the
  coordinates before the collapse and a `set_value` step to the warm start, so its replay counts as its fit did.
- A series also wrote one position's tensor numbers under another's names, U13 into U12. `_values_onto` renumbers them.
- A pdCIF with a beam monitor that changes along the scan was read with no message. It now gets
  `PATTERN_INTENSITY_SCALED`, and its counts stay as they were. The test file follows the dictionary's items for a scan
  with a position-sensitive detector. Positions given as channels or distances are refused naming which.
- `report.strain._BLOCK_POINTS` had already been moved from tier 1 to `invariant` (WP-2004, `70e1ac530e`).

*Settled by Claude, under Rule 5 Convention and the grounds given.* A checker picked the same on all seven. It had seen
this branch's code for four of them (the tensor, the restated site, the edit, the monitor), so only the series, the
joint fit and the bodies were blind.
- The tensor is kept, because it is the fit's answer and the root `CLAUDE.md` has a tensor raise and
  not be symmetrised. The alternative was the mirror's average, said aloud, as `merge_site_twins` does for a site that
  becomes one atom.
- A site restated as one atom takes the average, with a warning that names both tensors. The alternative was a refusal.
  A Python warning is what the verbs have: `edit` and `set_values` return no diagnostics.
- An edit keeps the count of a site it leaves alone, since it says nothing new of the site. GSAS-II also
  rewrites a multiplicity only when its atom is edited (`docs/practice.md`). The alternative was to end the counts of
  the edited phase.
- A changing monitor is reported and not divided out. This departs from the counting time, which is divided
  out: dividing changes numbers read today, needs a new public code, and no real file is held to check it. A real file
  reopens it.
  *2026-12-26, the maintainer reversed it:* "yes", to "The same for a CIF's beam-monitor column". Raw counts with no σ
  are divided by the point's monitor count and multiplied by the median one, under
  `PATTERN_COUNTS_DIVIDED_BY_MONITOR`. An intensity not defined as counts, counts beside a σ, and a scan with a point
  that states no monitor are reported as before. The monitor's own counting noise is not added to σ (settled by
  Claude; the message gives the monitor's range). No real file is held.
  Two cases were not put to him, both found by the `generality-review` agent. The dictionary gives
  `_pd_meas_intensity_monitor` to values that are not counts, so beside a varying counting time it may be a rate. It is
  then reported and not divided by, unless the beam is steady under either reading (settled by Claude, Rule 1, kind 3).
  And a monitor that counts less than the detector puts its own noise in the pattern even under a steady beam. The
  silence rule cannot see that, since a third of the points pass 1σ by chance. The manual and the audit row say so.

*Siblings found and left*, each a fit whose answer the next build refuses. The bodies: an atom O1 (½ occupied, y from
0.262) in a two-atom body, true y ¼; and the same body tilted across the mirror with its midpoint landing on it. The
moment: a second Mn at (½ + 1e-5, ½, ¼) in MnF₂ with a component along a. The three are in § Tasks. A Stephens strain
block fitted to data with no strain ends near zero and is fine.

*Judged.* The `generality-review` agent read four audit rows. `_BLOCK_POINTS` holds, and its test now asserts that the
grid is cut. The other three (this code, `PATTERN_INTENSITY_SCALED`, `sequential._HELD_TOL`) got its wording. It also
found that a rate, or counts with their own σ, beside a time that varies would have been told to correct twice. Fixed.

*Gates*, two processes, under load. Fast selection of 63 test files: green, after two failures were fixed (a skill
file 20 B over its budget, and the audit's count of suggestion sites). Slow rows of the series, joint, history, tensor
and reader files: 36 passed. `test_cross_backend.py`: 256 passed, 303 skipped (no jax or torch). The lints and Vale are
clean, and `tests.reader_output` prints the same as the base. The whole suite was not run.

### 2026-12-26 (hunt 9) — a fit that lands an atom on a fixed position keeps its answer (ghostshift runner, branch `hunt89-fixes`)

`fit` raised after it converged where a `vary=True` atom ended on a position that fixes it, and `run_stage` and
`refine_joint` returned a result whose report raised. The flag is now unset, `SITE_DOFS_RENUMBERED` says so, and a
later stage that moves the atom off gets it back. Settled by Claude, blind-checked: `None` and not `False`, because
`False` is a person's hold (WP-2341). The check found the tree had written `False`. `fix_special_positions` still
writes `False`, since its caller asks for that. A stated fixed site with `vary=True` is refused before the fit, as before.
Open: the same landing with an anisotropic tensor (§ Tasks).

- **2026-12-25, the merge of #2640 and #2642 with WP-1990's history work** (PR #2626, ghostshift runner). No clash of
  behaviour was found. #2640 puts a scale the fit did not refine on its phase's row. A step drawn again puts the same
  scales there as its fit, on eleven cases: a scale held, set not to vary, left out of the plan, tied, on a bound, or
  driven by a variable. The joint shifts of #2642 read tables that this branch builds as `main` does.
  - Gates, Windows, Python 3.12, `[dev]`, under load: 193 test files, fast selection: 10681 passed, 30 skipped, 7
    xfailed, 2 failed. Both failures are `test_gui_dist.py`: this branch does not carry the rebuilt window. Slow rows:
    17 passed. The whole suite was not run.

### 2026-12-25 — ghostshift runner, PR #2642.

A joint fit can be repeated without each pattern in turn, to see which pattern pulls the shared
answer. For an atom's position the reported pull was wrong: three patterns that agreed were each
reported as pulling a boron atom by some 27 standard deviations. For a rigid body's rotation or
a torsion the reported pull was always zero, so a pattern that did disagree went unseen. Both now
equal the difference between the fitted structures. The same zero stood in the comparison of two
nested fits, where a clearly needed torsion was given no significance, and that is fixed too.

*Done.*
- `joint._shift_from_answer` reads each kind of row from the joint answer. A site DOF or a body
  origin's is already the shift, since a refit begins at the answer. A body's turn and a torsion's
  twist come from the body's record, through the new `ParameterTable.turns_since`. A dihedral and a
  moment angle are compared modulo a turn. Any other row is a difference, as before.
- The refits take the free set in the numbering they use (`numbering_moves`). A direction the landed
  site no longer has is named in the row, with no shift.
- `compare_freed` and `predict_then_verify` read a freed turn or twist the same way.

*Measured* (Windows, `[dev]`, Python 3.12, simulated patterns, shifts in joint esds).
- Three patterns of one specimen, B's x started 0.0057 off:

  | left out | before | after |
  |---|---|---|
  | 0 | +27.1 | under 0.18 |
  | 1 | +27.8 | +0.78 |
  | 2 | +26.1 | −0.91 |

- Two patterns whose models differ, against a plain fit of the kept pattern from the first start,
  compared by coordinate, orientation and angle:

  | row | before | after | independent fit |
  |---|---|---|---|
  | B's x | +19, +14 | +2.7, −2.6 | +2.66, −2.61 |
  | cell edge | +24.4, −24.5 | +24.4, −24.5 | +24.37, −24.49 |
  | body origin, x | −103, −143 | +20.0, −20.3 | +20.00, −20.34 |
  | body turn, 2nd axis | 0, 0 | +15.9, −17.0 | +15.87, −16.96 |
  | torsion | 0, 0 | +26.9, −27.0 | +26.95, −26.98 |

- An oxygen that lands on a mirror, x and y freed by name: x read −70 with y's old name freeing z.
  It now reads ±0.5, and z stays put.
- `compare_freed` on a torsion freed at 27° that landed at 30°: t read 0.0 beside a ΔBIC of +635, and
  reads 75 now.
- Final code, before main at 5d53abe52 was merged in: fast suite 24164 passed, 643 skipped, 44
  expected failures, 11 of them this session's new cases and no new skip. Slow rows of 23 gate files:
  25 passed. No acceptance value moved. `tests.reader_output`: no change. The new cases cost 11 s of
  the fast run, and every one fails on main or on the first draft.
- After the merge: the new file, `test_compare_freed.py` and `test_docs_consistency.py` pass.
- Vale did not run here (its Microsoft style is not installed). No page it reads changed.

- `/code-review high --fix` found three, all fixed: a refit's constructor merges a site stopped just
  beside a mirror onto it, so the numbering is now read off the refit's own tables; a linear body's
  turn included the turn about its own axis, which moves no atom; and a direction coupled with
  another was called fixed.

*Siblings checked, already right.* A named variable driving a coordinate, or any tie of the caller's:
`leave_one_out=True` refuses both before any work. A series' `direction="both"`, its steps and its
discontinuity test skip relative rows and turns and read the coordinates. `compare_rivals` compares
χ² alone. `compare_freed` already read a coordinate through its x, y, z. A warm refit is judged on
the fit's statistics. The GUI's disagreement column and run summary skip relative rows.

*Left on purpose.*
- The GUI's run summary quotes the largest shift, and a Z-matrix dihedral that crosses ±180° would
  read there as a whole turn. Read, not measured.
- A refit reads a coordinate's shift at two figures in its message, as before. `value` has it whole.
- Where the special position couples two directions, such as (x, x, z), the refit frees the pair and
  the row says no shift is read for either. Their one shift would need an esd for the pair.

*Next.* Yue's decision on the stored field. The `refit(result=)` task needs a place for a body's
orientation in a result, so it belongs with that decision.

- **2026-12-24, the merge of the free set (#2637) with WP-1990's history work** (PR #2626, ghostshift runner). A step now
  keeps its free set under the names its own coordinates give. A step drawn again has its fit's rows, and read those
  names as the fit's. On the split pair with x and y freed by name, or y and z, going back to the step drew other rows
  than the fit had: z lost its esd, and y was not there.
  - `_in_fit_numbering` reads the free set and the user ties back into the fit's names before the step is drawn. A
    direction the mirror fixes is on no stored list. It is found by its esd, which the step keeps under the fit's name.
  - `ParameterTable.numbered_from` follows `site_positions`, so `profile_interval` follows z after a return as it does
    after the fit.
  - A second fault, older than both, in the same function: after a return an interval's refits freed what the fit had
    held. For an absent phase's scale the upper end read 2.7e-5 for 1.8e-5, and `fit_is_minimum` was false. They now
    hold it.
  - `cherry_pick`, the next stage and `evaluate` needed no change on either side of the move.
  - A step written before #2637 whose fit freed some of a site's coordinates by name still reads one of them wrongly.
  - Gates, Windows, Python 3.12, `[dev]`, under load: 185 test files, fast selection: 10454 passed, 30 skipped, 7
    xfailed, 2 failed. Both failures are `test_gui_dist.py`: this branch does not carry the rebuilt window. Slow rows of
    the history, refit and interval files: 16 passed. The whole suite was not run.
- **2026-12-24, a count the history cannot tell** (stack 13, PR #2632, ghostshift runner). Going back to a step
  and fitting on could use another number of atoms than a redraw of that step, with nothing said. It is now said once.
  - Where earlier steps give several site counts and none gives back the step's recorded Rwp, `replay` draws the
    nearest count and the next call takes the coordinates' own. On the split pair a replay drew 12 O per cell and the
    next `run_stage` fitted 10. `report()` and the CIF already refused such a step.
  - `Refinement._settle_split` now gives one `UserWarning` per return. It names the step, the site and both counts, and
    says how to state a split pair. A site changed since the return is not named, nor is one where the two agree.
  - Settled by Claude, blind check agreed: a step gone back to keeps its fit's site counts, and this one silent case
    gets a message. The channel is `checkout`'s own for a step with no regions on record. `SITE_MULTIPLICITY_KEPT` would
    say a count was kept, and here none is. No code, threshold or stored field is new.
  - *What ends a kept count today*, measured on the collapsed pair and again after a return to each step. `set_vary` on
    the site's B or its coordinates, a hold, a tie on the site, and a new value for its B, another atom's
    occupancy or the cell all keep 8 positions. A new occupancy for the site gives 4. **So did any `edit`** until 2026-12-26, one that
    changes nothing and one of the instrument alone included. That is wider than "a coordinate or occupancy of that
    site". It is documented, and was not changed.
  - *Left.* A branch that holds no pattern cannot tell the counts apart, so `predict` there takes the coordinates' count
    with no message until a fit gives it one. In the window the warning reaches the server's log alone.
- **2026-12-24, the merge with WP-1990's history work** (PR #2626, ghostshift runner). Git merged the two in `refine.py`
  without a conflict, and together they were wrong. A return drew a step at its fit's 12 O per cell, and every call
  after it counted 10. On the split pair with noise, `evaluate` read Rwp 24.5 % for the step's 3.7 %. The refits of an
  interval read χ² 1.2e5 for 2918, so it had no end.
  - `Refinement._settle_split` now gives the calls after a return the counts the step is drawn at. It covers `checkout`,
    `branch`, `from_node` and a reopened project, whether or not `report()` ran first. The interval equals the one
    measured before the return.
  - `_fitted_sites` looked back over stage steps alone. A call keeps the count over a step that only frees, holds or
    sets a parameter, so `replay` of the next stage would have read 10. It now looks back to the last change of model.
  - Settled by Claude on Yue's ruling of 2026-12-24, that going back fully restores the previous state: a checkout
    keeps the count. The entry below dropped it because no step recorded it. An edit still drops it.
  - A site is counted afresh where earlier steps give several counts and the pattern does not tell which, and where
    the return merged the atom onto its position.
  - Excluded regions, 2θ range, window slack and `intermediate_ftol` needed no change: in a project, the interval of a
    step returned to is the one measured before, to 1e-9.
  - Gates, Windows, Python 3.12, `[dev]`, under load: the history, refit, interval, series, joint, project, GUI server,
    manual, skill and tree-wide files, fast selection: 8150 passed, 15 skipped, 6 xfailed, 1 failed. The failure, a
    timing case of `test_gui_agent_modes.py`, passes with its file run alone (28 passed). Slow rows of eight history,
    interval and series files: 12 passed. The whole suite was not run.

### 2026-12-24 (2nd session) — ghostshift runner, PR #2637.

A site that moves onto a mirror has fewer ways to move, so its coordinates are numbered afresh. The
fit kept the old numbers. If y and x had been freed by name and z held, the next stage, a refit or
a checkout then freed z. Each stored name now follows its direction, and a direction the mirror
fixes is dropped. Nothing changes for a fit whose sites stay where their symmetry was, or for a
plan that frees coordinates by pattern (`dof.*`), except that a warning about vanished parameters
is gone.

*Done.*
- `ParameterTable.numbered_from` keeps the coordinates a table was numbered from. A fit solves every
  stage on one table, so `_write_back` carried the registers once and `_record_free_paths` then
  wrote the table's names over them. `Refinement._in_model_numbering` reads the names through the
  existing carry (`carry_constraints`).
- Siblings fixed, all by the same reading:
  - the support hold a fit leaves for the next call (`_held`);
  - a stage's node, whose `turn_on` and `turn_off` now read its parent's numbering, the rule a
    loaded log already assumed;
  - `cherry_pick`, which reads that action into the numbering it runs from and says what it dropped
    (`SITE_DOFS_RENUMBERED`);
  - `profile_interval`. z's row is `dof.2` in the result and `dof.1` in a refit.
- `/code-review high --fix` found five. Four are fixed: a hold taken in the stage that lands the
  site was carried twice and lost (`_write_back_stage`); a held row was carried to the interval's
  refits by the rule for free rows; a cherry-pick onto a model with an atom added or removed read
  the old atom numbers; and the window's plan panel lost the Rwp of a stage recorded under the new
  names (`GuiSession._same_globs`). The fifth is declined, below.
- Siblings checked by reading and already right: the refine settings behind `hold`, which sit on the atom;
  user ties, which `_write_back` carries; a checkout, which restores the node's own set; `suggest`,
  `split_site_tests` and the other refits, which read the recorded set; a series' carry, which
  copies coordinates and re-declares ties; the fit report, whose table is built from the answer.

*Measured* (Windows, `[dev]`, Python 3.12, the WP's toy with O1 landing on the mirror).
- Coordinate rows free in the next stage, after the fit freed these by name:

  | freed | before | after |
  |---|---|---|
  | y | z | none |
  | x, y | x, z | x |
  | y, z | z, with a warning that a parameter vanished | z |
  | x, y, z | x, z, with that warning | x, z |

- The interval of z on noisy data: refused as "not in the model now" before, and −1.96, +1.96 esd
  now. y's row was profiled as z before, and both sides stopped on `"error"`. It is now refused with
  the reason.
- Cost: reading the renumbering takes 0.4 ms on 4 atoms, 2 ms on 24 and 16 ms on 200, two or three
  times a stage where every atom moved, and nothing where none did.
- The nine new tests fail on main or on the first draft.
- Final code, before #2636 was merged in: fast suite 24142 passed, 643 skipped, 44 expected failures.
  Slow rows of 26 gate files: 43 passed, 3 expected failures. No acceptance value moved.
  `tests.reader_output`: no change. The nine added test cases cost 5 s of the fast run.
- Vale did not run here (its Microsoft style is not installed). No page it reads changed.

*Left on purpose.*
- The leave-one-out refits, the new task above. The fault in the shift does not need a collapse.
- A recorded stage that frees x by name, where the position couples x to a y an earlier stage had
  freed, records neither, so a cherry-pick of that one stage leaves the coordinate fixed. The free
  set after it is right. The review's fix added a case to the record and to the panel for a plan
  nobody has written.
- A node written before this change keeps the names it stored. Nothing in it says which numbering
  they are in.
- Two names for one direction remain in one result: its rows and `StageResult.freed` keep the
  numbering the fit started with, as each row's step is measured from that start.

*Next.* The leave-one-out task, then Yue's decision on the stored field.

- **2026-12-24** — ghostshift runner, PR #2629.
  A profile interval compares refits with the fit they follow, and the refits ran on other peak
  windows, another restraint weight or another σ whenever the plan had set one. The difference was
  read as the parameter's, so an interval could be seven times too wide and a zero shift of 0 could
  be accepted. Both are fixed for every refit made after a fit. Two older faults in the same calls
  went with it: a collapsed split pair no longer loses half its scattering in the next call, and a
  coordinate's interval is now measured from the fitted position. A default plan's refits run as
  they did before.

  *Done.*
  - `strategy.staged.refit_stage` builds a refit's stage from the last stage run, and
    `REFIT_CARRIES` lists the fields it takes. `Refinement._run_refit` runs it on a trial under the
    plan's settings. σ comes from the fit (`_weigh_as_fitted`), since a measured blank's share of it
    is frozen at the scale a stage starts from.
  - Callers changed: `profile_interval` (the automatic ones too), `profile_fraction`, the co-sited
    support refits, `predict_then_verify`, `compare_rivals`, `split_site_tests`, `suggest`'s probe,
    the held-parameter shift probe, `evaluate` and a joint fit's leave-one-out refits.
  - Checked and already right: the closing stage, a warm refit, `JointRefinement.refit`,
    cherry-pick, and a series' verify steps.
  - `Refinement._answer_split` keeps the fit's site counts until an edit or a checkout. An atom whose
    coordinates or occupancy changed is counted afresh.
  - `_walk` in `parameter_interval.py` writes a site DOF or a body increment as the step from where
    the trial stands. Every table build rederives those rows to zero, so an absolute value added the
    fit's own step, and each earlier probe's, again.

  - `/code-review high --fix` found six more. Five are fixed, and the last is the new task above: with
    z held and y freed by name, the interval of the collapsed atom's B now reads ±2.5 esd with
    `fit_is_minimum` `False`, where it used to stop on `"error"`. After a checkout and `report()`, a refit
    ran under the settings of whichever fit the object made last, and now runs under the recorded
    step's. The fit's σ was kept for any pattern with the same counts, and is now kept only where the
    esds agree too. `qpa`, the distances and the ranged `reflection_table` counted a collapsed site
    afresh, as did the GUI's slider preview. The count was also lost where `fit` restores a better
    Le Bail pass or undoes a rejected warm refit.

  *Measured* (Windows, `[dev]`, Python 3.12, simulated patterns).
  - The issue's pattern, LaB6 and Si, 1e5 counts in the strongest channel. The 95 % interval of the
    LaB6 cell edge, in esds, and ΔBIC of a zero shift whose true value is 0:

    | last stage's slack | interval before | after | ΔBIC before | after |
    |---|---|---|---|---|
    | 0.1° | −14.53, +14.51 | −1.97, +1.98 | +224 (accepted) | −7 (declined) |
    | 0.2° | −11.14, +11.13 | −1.98, +1.98 | +117 (accepted) | −7 (declined) |
    | 0.5° | no ends | −1.96, +1.65 | −215 | −7 (declined) |

  - χ² of each refit at the fit's own answer equals the fit's to 1e-12, for five callers and nine
    settings (`tests/test_refit_settings.py`). The ends agree with the covariance's ±1.96 esd to
    4 %, and an independent fit with the cell edge fixed at each end finds χ² up by the threshold
    to 5 %.
  - A collapsed split pair (noise-free): the next `run_stage` read Rwp 0.175 with 10 O per cell. It
    now reads the fit's 7.2e-10 with 12.
  - A refined oxygen coordinate had no interval (both sides `"error"`) and now reads −1.96, +1.96
    esd. A rigid body's origin read −0.95, +2.00 and a torsion −1.00, +1.00, each with
    `"threshold"` on both sides. Both now read −1.96, +1.96.
  - Leaving one of three patterns of one specimen out of a joint fit with a closing stage: the
    largest shift was 4.7 to 5.5 joint esds and is now 0.3 to 0.6.
  - Nine mutations of the new code each fail at least one new test.
  - Fast suite on the final tree, main at c6972defa merged: 24132 passed, 644 skipped, 44 expected
    failures. After it only a docstring, a test's bound and these texts changed. One new skip: the
    doubled-esd test on the measured blank, whose own share of σ does not double. Slow rows of 18 gate files: 132 passed,
    11 skipped, 6 expected failures, so no acceptance value moved. `tests.reader_output`: no change.
  - The 22 added tests cost 53 s in that run, most of it nine settings of one simulated pattern.

  *Settled by Claude*, each checked blind by the `decision-check` agent, which picked the same.
  - `evaluate` measures the model as the fit did, on the grounds of its own docstring and of
    `predict`, which already does. The alternative was to leave the default windows. Only a plan
    with a closing stage, a slack or a restraint weight sees a difference.
  - The coordinate interval was fixed here and not filed apart, since it is the same function and a
    wrong number.
  - A changed coordinate or occupancy recounts that atom. Otherwise the diagnostic's own remedy,
    one atom at occupancy 1 on the mirror, would hold twice the atoms. The cost: an occupancy
    nudged from 0.50 to 0.45 recounts a pair still meant as split.

  *Generality* (the judge's verdicts; its two wording faults and the GUI preview's recount were
  fixed after it). `SITE_MULTIPLICITY_KEPT`: holds. `refit_stage` and `REFIT_CARRIES`: holds, tier 1.
  `Refinement._split_now`: weak. It asked for a full atom that collapses and for a message when an
  occupancy edit changes the count.
  - Answer: a full atom did not collapse. Started at y = 0.27 and at 0.262 it stops at 0.2563, where
    its doubled scattering holds it off the mirror, before and after this change. The count is kept
    whatever the occupancy, as GSAS-II keeps its own. The message now names an occupancy change.

  *Gotchas.*
  - The +1.65 at 0.5° is a window step. One peak's 2 % window loses one channel when the refit
    recompiles at the pinned cell, and χ² steps by 1.8 against a threshold of 6.2. With
    `closing_window_tol=1e-3` the ends are −1.96 and +1.96. Not fixed: it is the default windows'
    accuracy on strong data.
  - After a collapse, the refits stay on the mirror, where the split has no gradient. The low end of
    that atom's B is then −1.41 of its esd, where refits started off the mirror put it near −1.7.
  - A pinned row can change how many quadrature nodes a peak's axial asymmetry gets, since the pin
    leaves the moving set. Measured with S/L and H/L pinned: under 0.001 in a χ² of 4460.

  *Left on purpose.*
  - `report/distortion.py` and `strategy/magnetic.py` build their reference refits with a bare stage
    too. Mike has a fork branch for each, and they read the same `_answer_stage` attribute.
  - `report/body_misfit.py` compares two refits only with each other. Indexing, extinction and the
    workflow runs have protocols of their own.
  - A series' next pattern, `replay`, a checkout and the CIF writer still count a collapsed site
    afresh, which is the last task. (*Since the merge above, `replay` and a checkout do not.*) A joint fit decides its split at each call, and its message says
    so. A fit with a Pawley phase beside Rietveld ones keeps the count and reports no finding, since
    its closing compile is skipped.
  - A joint fit does not read `Stage.window_slack_deg` and does not say so. No refusal was added.

  *Next.* The free-set task, which needs the slow suite since every fit records that set. Then Yue
  decides the last task, a stored field on the history node. (*No longer needed, see above.*)
- **2026-12-23** — Filed when WP-2053 closed (PR #2558, ghostshift runner). No open WP owns the
  split between calls: a search of the open files for `SITE_MULTIPLICITY_KEPT` and the orbit split
  found only WP-2053, whose own question is answered. Nothing was built or re-measured.
