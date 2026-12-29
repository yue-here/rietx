# WP-2425 — A fact the file or the call states is not contradicted in silence

Milestone: unscheduled · Status: 🔄 2026-12-29 — three items left, each waits on the maintainer
Track: The specimen is not an angle, and the neutron follow-through
Depends on: 2424 (the reader that names a slit, and the note a declared fact settles)
Priority: P2 2026-12-26 — common laboratory optics that move Biso with a good fit

## Goal

Where the caller or the file states a fact that changes intensities or peak positions, and the fit
used a value rietx supplied that disagrees, the result says so and gives the number to type.

## Context

The seventh hunt for wrong numbers (2026-12-26) simulated ordinary laboratory facts and fitted them
as a user would. The specimen was corundum 91.2, rutile 1.49 and NaCl 7.36 wt% at Cu Kα, 20-120°,
with Al Biso 0.30 and O 0.35 Å². The plan was `mccusker_structural`.

| fact | what rietx supplied | measured |
|---|---|---|
| lab Kα1 capillary, typed as `debye_scherrer(1.5406)` | K = 0.99, a synchrotron's | Al 1.25(3) at GoF 1.39; over 15-80°, 1.97(2) at GoF 1.061 |
| graphite monochromator after the specimen | K = 0.5 | Al 0.127(10), GoF 1.075 against 1.047 |
| the same on NIST SRM 660c, 20-100° | K = 0.5 | La B 0.26 against 0.49(10) with K set |
| Ge (111) before the specimen | K = 0.5 | Al 0.12(1) |
| 2θ scan at 1, 3 and 10° incidence, thick plate | the symmetric model | Al 0.25, 0.19, −0.15; GoF 1.05, 1.06, 1.31 |
| 1° slit, R = 240 mm, 20 mm specimen | nothing | gypsum 4.57(9) for 5.71 wt%; 3.89(11) at 15 mm |
| dead time, strongest line losing 2, 10, 25 % | nothing | Al 0.26, 0.18, −0.01 |
| Co data under the Cu preset | the caller's wavelength | Rwp 0.80, no code naming the wavelength |

`docs/wp/1047-vendor-pattern-formats.md` § Non-goals fences seeding the polarisation from vendor
metadata. Nothing here seeds a fit. The import wizard fills in a form the person sees.

### Inherited

- **2026-12-29, found here.** A capillary radius given through `Refinement.edit` gets no µR. The estimate is made once, when
  the `Refinement` is built, and again only where that one failed. On synthetic LaB₆ at 1.5406 Å, a radius of 0.05 mm
  declared at the start gives µR 3.41. Declared by an edit it gives `result.absorption` = `None`, and no code says so.
  A radius changed by an edit from 0.05 to 0.5 mm keeps 3.41. A fix moves fitted Biso and scales. The plate's µt goes
  through the same function and was not run, nor was the GUI's instrument form.

## Tasks

- [x] `POLARIZATION_DEFAULT_CONTRADICTED`: K held at 0.99 or 0.5 against the wavelength,
      `Source.kbeta` or the file's optics. pdCIF now states its monochromator, and an `.xrdml`
      graphite reflection its angle.
- [x] `PATTERN_FIXED_INCIDENCE`: a reader names a scan of 2θ alone.
- [x] `WAVELENGTH_DIFFERS_FROM_FILE`; `sampleMode` in the wizard's proposal; the temperature from
      pdCIF and `.xrdml`.
- [x] The import wizard fills its `2θ monochromator` box from the file.
- [x] The manual: 2θ₀ = 2·asin(R·δ/L) for an overfilled specimen, and dead time.
- [x] A restraint's translation with no operation is refused, and a stored one is named
      (`HISTORY_RESTRAINT_IMAGE_UNSTATED`).
- [x] `intensity_fraction_of_optimal` is `None` where no µt is known or it is 0.
- [x] `ABSORPTION_ESTIMATE_UNAVAILABLE` says that a plate in transmission kept its sec θ.
- [x] `mu_r_source` survives a replay, a branch, a checkout and a reopened project.
- [ ] A specimen length and the overflow term sin θ/sin θ₀ below 2θ₀ (FullProf's `Sent0`;
      Dinnebier & Scardi 2023, eq 52-53). Waits on the maintainer.
- [ ] A term for fixed incidence: 2 sin β/(sin α + sin β) with β = 2θ − α, and its displacement
      form (Rowles & Buckley 2017, *J. Appl. Cryst.* 50, 240). Waits on the maintainer.
- [ ] Whether rietx sets K itself. It amends WP-1047's fence and a default. Waits on the maintainer.

## Decisions

Settled by Claude under `docs/rulings.md` § Delegations (what a reader receives), 2026-12-26, with
a blind `decision-check` on eight calls. It agreed on seven. The names of the three codes are the
maintainer's.

- **A typed wavelength is a tube's within 1e-4.** Printed spellings lie within 70 ppm and a
  calibrated 1.5401 Å lies 320 ppm off. A typed 1.54 is missed. Alternative: the wizard's 5e-4.
- **A Kα1-only preset left at K = 0.5 warns**, `flat_plate_transmission`'s own default included.
  The checker leaned the same way and named a changed default as the alternative.
- **An example crystal is named only where it moves K by 0.03**, so Mo and Ag are silent. An angle
  the file states is always reported.
- **The wavelength comparison needs a tube's line on both sides.** `generality-review` failed a 1 %
  cut on two tuned beams, and on the second pass a tuned beam against a tube's, since any value
  there is a choice. The two anodes are now compared by name. Cost: a synchrotron pattern under a
  tube preset is not named. Alternative: keep that case with the maintainer's approval of the 1 %.
- **A monochromator at K = 0.5 is named only at a tube's line.** The second pass found that a beam
  tuned to 1.2 Å was told graphite's K, by a formula for an unpolarised source. Alternative: name
  it without a number.
- **A pdCIF tag is taken from another block only where the file holds one pattern.** The checker
  changed this call: with two patterns the other block's crystal may belong to the second.
- **Two crystals in the beam give no angle**, and a file that says `Capillary` draws no
  fixed-incidence note. Both came from the checker.
- A pdCIF's wavelength still stays out of `metadata`, because the wizard's proposal would change.

Settled by Claude on 2026-12-29, each with a `decision-check`. It read the worktree, so it was not blind.

- **A stored restraint with an unread translation loads as stored, and the next fit and edit refuse.** Grounds: the
  2026-11-03 ruling that old files always open, Rule 1 on an input that leaves a choice open, and the bare moment ion's
  precedent. Alternative: load it with the translation removed, which picks the nearest image for the caller.
- **It has a warning code of its own**, on `generality.md`'s clause that two consequences are two codes. The first draft reused
  `HISTORY_ATOM_REFERENCES_KEPT`, an `info`. The generality judge failed that, since this restraint did fit and moved
  coordinates a reader can quote. The `decision-check` would have kept the `info` code with a fuller message.
  **The code's name is the maintainer's**, as the three above are.
- **Views of such a step still draw** (`replay`, `predict`, `qpa`, `report`, the GUI preview), with the image the fit took.
  Alternative: refuse them all, as a bare moment ion does.
- **A plate declared with µt = 0 gives `None` too**, since a plate that absorbs nothing has no best thickness. The
  alternative is the formula's 0.0.
- **The source of a stored µR is worked out and not stored.** Alternative: a new stored field, which is exact and is the
  maintainer's. The cost is that a caller who typed rietx's own estimate reads `given` at the fit and `estimated` at its
  replay.

## Acceptance

`.venv/bin/python -m pytest tests/test_stated_facts.py tests/test_beam_optics.py tests/test_unique_labels.py tests/test_absorption.py tests/test_flat_plate.py`

## Handover log

- **2026-12-29** — A restraint now acts on the atom its author named, or is refused. Before, a bond, tether, anti-bump or
  angle restraint given a shift of whole cells and no symmetry operation dropped the shift, and pulled on the nearest copy
  of the atom without a word. Three statements about specimen absorption are now true as well. No fitted number moves
  unless a fit held such a restraint.
  - *Done.* The four items WP-2427 filed, one commit each, then the review's fixes and the new code.
  - *Siblings.* Planarity and torsion restraints refused the input when built, and dropped it when `model_copy` made the
    copy. All six kinds are now asked at construction, at an edit, in a series' `prepare` hook and where a stage compiles.
    Nothing else in the package takes a translation beside an atom's name: rigid bodies place atoms by coordinate, `geometry()` works out
    its images, and the GUI, the `.rxt` text and the CIF reader build only restraints with no image. `body_misfit` and
    `anti_bump_restraints` always state the operation.
  - *Evidence that no other fit moves.* The one restraint in the repository with an unread translation was a test's own
    fixture in `tests/test_unique_labels.py`, and it is now `op_index_k=0`. `tests.reader_output` is unchanged.
  - *Review.* `/code-review high --fix` found five faults, all fixed: views of a stored step that raised, two ways the
    estimate's source was lost, and two manual pages over a check.
  - *Not done.* `evaluate()` and `suggest()` refuse a stored restraint like that, since they answer as a fit does.
    `JointRefinement` given an instrument an earlier fit filled in reads `given`, as documented.
  - *Next:* the edit gap in § Inherited, since it moves numbers. The three open tasks wait on the maintainer.

  *Generality.*
  `HISTORY_ATOM_REFERENCES_KEPT`: **weak** (question 3 fails). "A restraint naming a missing atom never fitted. A dropped
  translation did fit, pulled to the nearest image, not the one stated. … two consequences are two codes. … Would change
  it: a separate `warning` for the dropped translation, or a reason why those stored coordinates need no recheck."
  Author: done as `HISTORY_RESTRAINT_IMAGE_UNSTATED`, and the old row is as it was.

  `_step_mu_estimate`: **weak** (question 3 fails). "A match shows the number equals the estimate, not that the user did
  not type it. … Would change it: the source stored on each new step … Otherwise, a test that fits with
  `mu_r=estimate_mu_r(...)`, and docstring wording that admits the match." Author: the test and the wording are in.

  Refusal of a translation with no `op_index`: **holds.** "The old behaviour restrained a different bond in silence. …
  Would change it: an established program, or rietx's own documentation, that gives a translation without an operation one
  settled meaning."

  `HISTORY_RESTRAINT_IMAGE_UNSTATED`, judged after it was written: **holds**, with two corrections, both made. An angle
  with both translations unread was named twice. "To `fails`, a head that dropped the restraint without refitting, whose
  coordinates still came from the biased fit": the note now also reads the last fit above the head, and the row says why
  an earlier step is silent. Its `.suggestion`: **holds.**
- **2026-12-26, names** — Yue, on the new names: "looks reasonable but double check for agent ambiguity first". Three fresh agents read the names alone, and Claude
  chose these replacements from what they misread. No release had the old ones, so nothing migrates. Entries below keep them.
  - `PATTERN_FIXED_INCIDENCE` is now `PATTERN_SCAN_AT_FIXED_INCIDENCE`.
  - `POLARIZATION_DEFAULT_CONTRADICTED` and `WAVELENGTH_DIFFERS_FROM_FILE` stand.

- **2026-12-26** — created, and every built item landed in one session.
  Newly firing on the repository's own files: `PATTERN_FIXED_INCIDENCE` on `rigaku_powder.rasx`
  (ω fixed at 10°) and on `panalytical_mesh.xrdml`. The LaB6 printout is unchanged.
  - *Gap:* the wizard's capillary form takes one wavelength and no anode, so a tube capillary's
    doublet cannot be proposed there. *Closed 2026-12-28 by WP-2369 (PR #2678).*
  - *Gap:* no real `.ras`, `.brml` or `.raw` that states a monochromator after the specimen is
    held, so those readers say nothing of one.
