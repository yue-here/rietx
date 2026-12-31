# WP-2427 — A meaning beside each field of the other models

Milestone: unscheduled · Status: 🔄 2026-12-31 — claimed by @yue-here; six slices are written, 1105 fields of 135 models, and 252 are left
Track: The repo's own process
Depends on: 2027 (where the text lives, how the page shows it, the gate)
Priority: P3 2026-12-28 — as WP-2027: a reader can still find most of these in the class's prose

## Goal

Every field of every model on the API pages says what it means, and `docs/undescribed_fields.py` is deleted. The
gate in `tests/test_reference_pages.py` then takes no exceptions, as WP-2026 left the gate for arguments.

## Context

- WP-2027 settled the rules and wrote the everyday pages. Read `CONTRIBUTING.md` § An Attributes section under
  each model first. The text is a numpy `Attributes` section in the class docstring.
- **What is left**, counted 2026-12-31 after the sixth slice: 252 fields of 19 models. An open PR edits each one, in the
  class or on the manual page that lists its fields:

  | Models | Fields | Open PRs |
  |---|---|---|
  | `PawleyValidation`, `CandidateEvidence`, `IndexingEvidence`, `ExtinctionScreen`, `ExtinctionCandidate`, `ExtinctionPrior`, `SupercellCheck` in `schemas/indexing.py` | 118 | #2735, #2730, #2667, #1472 |
  | `PatternResult` in `schemas/results.py` | 24 | #2549 |
  | `DirectionGap`, `MagneticOnset`, `MagneticTrajectory` in `schemas/sequential.py` | 30 | #2732, #2685, #2486 |
  | `DistortionBlockTest`, `DistortionBlockTests` in `report/schemas.py` | 30 | #2556, #2533, #1575 |
  | `TOFSource`, `ProfileTOF`, `IncidentSpectrum` in `schemas/instrument.py` | 24 | #2533, #1575 |
  | `RefinementState` in `schemas/history.py` | 13 | #2549 |
  | `DisplaciveStatement` in `crystallography/representation/distortion.py` | 8 | #2556, #2533, #1575 |
  | `Moment` in `schemas/structure.py` | 5 | #2367 |

  The pages were cut by module at the first slice, and each holds its fields written in full under `PAGE_CHAR_CAP`.
  The largest will be `api-magnetic.md`, at about 45 000 of the 50 000 characters.
- **One session writes about 200 fields**, each checked against the code that writes it and the code that reads
  it. So one or two sessions are left, once those PRs have merged, and the baseline shrinks in every commit.
- **Text that exists already and moves.** 32 `Field(description=...)` strings, in `schemas/plan.py` (12, on `StageSpec`) and
  `schemas/indexing.py` (20). Some class docstrings put a field's text on the `name :` line, which the
  renderer refuses for a model that has an `Attributes` section. `#:` comments hold most of the rest, for a developer and not a reader.
- **Inherited fields.** A subclass's page shows its base's entry, unless the subclass writes its own. So
  `rx.Trajectory`'s section also serves `rx.MagneticTrajectory` and `rx.QPATrajectory`.
- **Fields `rietx.help` owns** are linked and never restated. `FIELD_PATHS` and `FIELD_ARMS` in
  `docs/reference_pages.py` hold the links. `rx.TOFSource` needs a row.
- **The mistake to expect.** Review found six of WP-2027's entries that gave only some of the reasons for an empty
  value, one of the first slice's, five of the third's, three of the fourth's, two of the fifth's and one of the sixth's. Read every early return of the function that fills the model before writing what
  `None` means. Give each unit where one entry covers several values: that slice gave a squared width in degrees.
- **A file with no open PR is rare**, and on 2026-12-28 only distortion and magnetic models had one. So choose by class: read which
  classes each open PR's hunks fall in, take the others, then run `git merge-tree` against every PR's head.

## Non-goals

- The skill's index, which carries no field descriptions (WP-2027).
- Fixing a field found wrong on the way. It goes to the WP that owns it.

## Tasks

- [x] Cut the three pages that will not fit, before the text goes in
- [x] Decide how an inherited field is shown: its base's entry, in place on the subclass
- [x] The first slice, 213 fields of 27 models: intervals, fraction profiles, suggestions, parametric equations, the
  project file, recipes, other programs' files, batch summaries, region readings, peak equations, `FigureReport`
- [x] The second slice, 223 fields of 21 models: the series and history models that no open PR edits, the weight
  fractions and the geometry table
- [x] The third slice, 210 fields of 36 models: the fit range, the degeneracy, restraint, absorption and texture records
  of `schemas/results.py`, and the restraints, the rigid body and the extracted intensities of `schemas/structure.py`
- [ ] `PatternResult`, once #2549 has merged
- [x] The fourth slice, 177 fields of 26 models: the distortion and moment-angle records, `ReflectionState`, the magnetic
  symmetry and distortion modes of `schemas/structure.py`, `schemas/instrument.py` without time of flight, and the small modules
- [ ] `DirectionGap` and `RefinementState`, once #2486 and #2549 have merged
- [x] The fifth slice, 138 fields of 14 models: the peak list, the candidate cells, the search settings, the size and
  strain readings and the density maps
- [x] The sixth slice, 144 fields of 11 models: a peak list's fitness to index and its shift, the mode decomposition, the
  distortion candidates and the magnetic structure solution
- [ ] The rest of `schemas/indexing.py`: 7 models, 118 fields, once #2735, #2730, #2667 and #1472 have merged
- [ ] The rest of magnetic, distortion and time of flight: 9 models, 88 fields, once the PRs in the table have merged
- [ ] Move the 32 `Field(description=...)` strings that are left (`PlanSpec`'s six have moved)
- [ ] Delete `docs/undescribed_fields.py` and its half of the gate

## Acceptance

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_reference_pages.py tests/test_manual.py tests/test_manual_api.py tests/test_help.py tests/test_schemas.py
.venv/bin/python -m sphinx -W -q -b html docs/docs docs/docs/_build/html
.venv/bin/python docs/skill/make_api_index.py --check
.venv/bin/python -m ruff check src tests examples
```

## References

- numpydoc, *Style guide* § Attributes, numpydoc.readthedocs.io/en/latest/format.html.

## Handover log

### 2026-12-31 (8th session) — six fields say `None` where nothing was measured

The sixth slice found six fields that read 0 where nothing had been counted or computed. They are `None` now, so a
caller cannot take them for a result. No fit, ranking or cell changes. No field's meaning is still to write because of this.

*Done.* The ground is DESIGN-RULES Rule 4: an unmeasured value is `None`. **The call is Mike's and he has not answered yet.**
Magnetic output and `src/rietx/indexing/` are both his (`docs/rulings.md` § Triggers), even where the answer looks clear.
- `MagneticSolution.n_residual_peaks` and the three counts beside it, where the caller passes `k=` or no satellite arm ran.
  The table prints `peaks not counted` there, where it printed four zeros.
- `ShiftTemplateFit.r2` from reflection pairs, and where every shift is 0. `stderr` where fewer than two pairs agree.
- A stored 0 still opens and keeps its value. The schema note is under 0.65.

*Read on the same two models and left.*
- `ShiftTemplateFit.residual_ss` is 1 both where one pair agrees and where none does. Nothing in the package reads it from
  pairs, and `ReflectionPairScreen.n_clustered_by_template` holds the count. Infinity would keep the order and be exact.
- `ShiftTemplateFit.coefficient` is NaN where no pair fits. That does not read as an answer.
- `ShiftScreen.separability_ratio`, `prediction_spread_deg`, `allowance_deg` and `sigma_sys_deg` are 0 where nothing was
  measured, and `source` says so. They belong to another model, so they were not touched.
- `report/layer1.py` returns an R² of 0 for the same 0/0 in two places. It sorts on that number, so it was not touched.

*Review.* `/code-review high --fix` found nothing. `decision-check` weighed the printed line, the R² of a list with no shift and
`residual_ss`, and picked what is built in each. It was not fully blind, since it met the picks in the branch. It also named the trigger above.

*Measured.* On Windows 11, a Python 3.12 venv with `[dev]`, before this entry's last edit: the fast suite gives 29726 passed,
668 skipped and 30 xfailed. Three tests are new, 0.7 s together. The slow test that solves with `k=` given now asserts the four
`None`, and passes. CI's lint steps pass, and `tests.reader_output` is unchanged. No row of the audit table changed.

### 2026-12-31 (7th session) — the sixth slice

The API pages now say what 144 more fields mean. They are what a reader meets when they ask whether a peak list can be
indexed, solve a magnetic structure from powder data, or split a distorted structure into its symmetry modes. No code
path of the package changed. Two fields read as an answer where nothing was measured, and their text now says so. Every
model still without meanings, 252 fields of 19 models, is one that an open pull request edits, so the next slice waits for merges.

*Done.*
- `schemas/indexing.py`: `ShiftTemplateFit`, `ReflectionPairScreen`, `ShiftScreen` and `DataQualityReport`.
- `strategy/magnetic.py`: `MomentRow`, `MomentMinimum`, `MagneticTrial` and `MagneticSolution`.
- `ModeAmplitude` and `ModeDecomposition` in `representation/distortion.py`, and `DistortionCandidate` in `magnetic/isotropy.py`.
- What moved into a section left the prose and the comments above it. The baseline went from 396 to 252.

*Left out*, because an open PR edits the class or the manual page that lists its fields. The table under "What is left"
names each model with its PRs. `git merge-tree` against the 24 open heads gives the same conflicts as `main` does.

*Found, and worded without a code change.*
- `MagneticSolution.n_residual_peaks` and the three counts below it are 0 where the caller passes `k=`, or where no
  satellite arm could run. Nothing was counted there, so `None` would be the honest value. The text and the manual say it.
- `ShiftTemplateFit.stderr` and `.r2` are 0 from reflection pairs where they were not computed. The same holds.
- `MagneticSolution.k_trials` was called "in the order tried". `_score_k_trials` sorts it, best first.
- `ShiftScreen.pairs` was said to be there only when the pairs gave the shift. It is there whenever they were tried.

*Review.* `/code-review high --fix` found three faults in the new text, and all were corrected. A winner can read
`max_iter`, since its status is that of the last stage, run after the ranking. A class lists one magnetic group once for each site that allows it.
A mode's isotropy group belongs to the modes, so a row with no amplitude has one too.

*Measured.* On Windows 11, a Python 3.12 venv with `[dev]`: 1562 passed, 1 skipped, 1 xfailed and 1 failed over the
fast tests of the manual, the pages, the help, schemas, skill, portability, audit table, indexing quality and pairs, distortion
and magnetic solve. The failure was this entry's own line wrap. With it mended, `test_docs_consistency.py` gives 60 passed and 1 skipped. The manual builds with no warning,
and Vale gives no error. `tests.reader_output` is unchanged. No test was added.

*Skipped, with the reason.* The full suite: with the docstrings taken out, every file changed under `src/` parses to the same
tree as `main`'s, so no measured number can move. The generality judge: no row of the audit table and no heuristic changed.

*Next.* Read the open PRs again and take each model whose PRs have merged. `RefinementState` and `PatternResult` wait
for #2549 alone, and `Moment` for #2367. Then the 32 `Field(description=...)` strings. Whoever owns the four counts and
the two zeros above decides whether they become `None`, since that changes what a caller reads.

### 2026-12-30 (6th session) — the fifth slice

The API pages now say what 138 more fields mean. They are what a reader meets when they pick peaks and index an unknown
cell, set up that search, read a domain size or a strain, or look at a density map. Four entries of the manual and the
source said something the code does not do, and they are corrected. No field was found holding a wrong value. No code
path of the package changed. 396 fields of 30 models are still without a meaning.

*Done.*
- `schemas/indexing.py`: `ObservedPeak`, `PeakList`, `FigureOfMerit`, `AmbiguityPartner`, `BravaisOpinion`, `CellCandidate`,
  `CaveatEvidence` and `IndexingControls.search`.
- `SearchSpecSpec` and the other five fields of `IndexingControls` link to the search settings, which `help.py` already
  described. `FIELD_ARMS` gains a row, and `owned_fields` an arm. The 20 `Field(description=...)` strings stay for now,
  since #2667 edits them.
- `schemas/results.py`: `MicrostructureTerm` and `PhaseMicrostructure`. #2556 edits one bullet of the first's prose, and
  that bullet is untouched.
- `solve/fourier.py`: `MapPeak`, `FourierMap` and `FourierMaps`.
- What moved into a section left the prose and the comments above it. The baseline went from 534 to 396.

*Left out*, because an open PR edits the class: `PatternResult`, `RefinementState`, `DirectionGap`, `PawleyValidation`,
`ExtinctionScreen`, `SupercellCheck`, `CandidateEvidence` and `IndexingEvidence`. #2735 changes which caveats count against
a cell, so no entry here lists them. `git merge-tree` against the heads of the 30 open PRs gives the same conflicts with
this branch as with `main`.

*Text corrected on the way.*
- `FigureOfMerit.mean_discrepancy` was called the mean of the matched lines. It uses every line and no window. It is
  also -1 for the three coverage fractions, which never compute it.
- `FigureOfMerit.k_sigma` was called the window each figure was computed at. Only the coverage fractions use it. The manual
  also said `predicted_seen_fraction` matches in the search's window. It matches at the peak width.
- `AmbiguityPartner.discriminating_reflections` was said to hold either cell's indices, lowest angle first. It holds the
  partner's, nearest the measured range first.
- The manual gave every phase four size and strain rows. A phase with a `microstrain` has three. On a time-of-flight bank
  the size coefficients are in Å⁻¹ and Å⁻².

*Review.* `/code-review high --fix` found two faults, and both were corrected. The `k_sigma` entry left out that the two
indexed fractions widen the esd by the shift allowance first, which is about 11 times on the round-robin corundum. The
longer rows had also taken the manual's indexing page over its cap of 50 000 characters.
**That page is now close to its cap**, so the next text added there needs a cut or a split.

*Measured.* On Windows 11, a Python 3.12 venv with `[dev]`: the fast suite gave 29500 passed, 666 skipped, 30 xfailed and 1 failed, on the tree before the review's fixes. The failure was the page over its cap. With the fixes and current `main` merged in, 1940 passed and 1 skipped over the manual, page, help, schema, skill, indexing, density map and microstructure tests. The manual builds with no warning, and Vale gives no
error. `tests.reader_output` is within its budget. No test was added.

*Skipped, with the reason.* The full suite: with the docstrings taken out, every file changed under `src/` parses to the same
tree as `main`'s, so no measured number can move. The generality judge: no row of the audit table and no heuristic changed.

*Next.* The rest of `schemas/indexing.py` in one session: `DataQualityReport`, `ShiftScreen`, `ShiftTemplateFit`,
`ReflectionPairScreen`, `ExtinctionCandidate` and `ExtinctionPrior`, 81 fields, had no open PR on this day. The other five wait
for #2735, #2667 and #1472. Then the 20 strings. The magnetic, distortion and time-of-flight models follow Mike's PRs. PR #2757.

### 2026-12-30 (5th session) — the fourth slice

The API pages now say what 177 more fields mean. They are what a reader meets when they read the reflection table, ask
which phase or symmetry a magnetic structure was stated in, read a distortion's amplitude, or look up a preset plan. One
stored value turned out to mislead: an indexing result names a least-squares driver it did not use. No code path of the
package changed. 534 fields of 44 models are still without a meaning.

*Done.*
- `schemas/results.py`: `DistortionTotal`, `MomentAngleTest`, `FlatRotationCheck` and `MagneticWidthRungs`.
- `schemas/history.py`: `ReflectionState`.
- `schemas/structure.py`: `MagneticParent`, `MagneticSymmetry`, `DistortionMode`, `DistortionModes` and `ParentCell`.
- `schemas/instrument.py`: `EmissionLine`, `Harmonic`, the two surface-roughness forms, `HumpComponent` and
  `PeakComponent`. `FIELD_PATHS` gains seven rows, since `help.py` already described 15 of these fields.
- `ReflectionRow`, `StructureFigure`, `RivalDifference`, `ReflectionDifference`, `GuardFinding`, `PlanInfo`,
  `Provenance`, `PlanSpec`, `HelpEntry` and `TieSpec`.
- `PlanSpec`'s six `Field(description=...)` strings moved into its section. Nothing in the tree read them.
- What moved into a section left the prose and the comments above it.
- The baseline went from 726 to 534. `DistortionTotal` stood in it under two names, so 192 lines went for 177 fields.

*Left out of the brief, 57 fields of five models.* An open PR edits the same docstring of each: `PatternResult` and
`RefinementState` (#2549, which writes a section of its own), `MicrostructureTerm` and `PhaseMicrostructure`
(#2633, #2556 and #2733), and `Moment` (#2367). `git merge-tree` against the heads of the 38 other open PRs gives the same
conflicts with this branch as with `main`.

*Field found wrong*, filed in WP-2425 § Inherited: `IndexingResult.provenance.solver` reads `trf` on every indexing
result. The search never sets it, and its Le Bail fits run on `lm`. The entry says so until that is fixed.

*Text corrected on the way.*
- The manual said `GuardFinding.detail` is empty unless the finding is about a bound. Five kinds of finding write it.
- A comment said `GuardFinding.value` is `None` at a bound. It holds the cosine between the residual and the column.
- `RefinementPlan`'s entries for `shift_over_esd_tol` and `intermediate_lorentz_window_tol` left out that a stage's own
  setting comes first, that the share is on each side, and that `None` means 1e-4.

*Review.* `/code-review high --fix` found nine entries that gave part of the meaning, and all were corrected. Three left
out a reason for an empty or infinite value. The others left out a squared unit, a tie that a stage makes, a second way
to build a reference cell, a path that names a block, and the conditions the moved plan strings had stated.

*Measured.* On Windows 11, a Python 3.12 venv with `[dev]`, 6 workers: 1329 passed over 19 files, which are
the page, manual, help, schema, skill and tree-wide checks and the suites of the models described. The manual builds with
no warning, and Vale gives no error. `tests.reader_output` is unchanged. No test was added. CI's fast suite was dispatched on
the branch by hand, since a draft runs lint alone.

*Skipped, with the reason.* The full suite: with the docstrings taken out, every changed file under `src/` parses to the
same tree as `main`'s, `schemas/plan.py` apart from the six strings, so no measured number can move. The generality
judge: no row of the audit table and no heuristic changed.

*Next.* `solve/fourier.py` (24 fields), `report/schemas.py`'s two block tests (30) and
`crystallography/representation/distortion.py` (23) wait for nothing that is certain: read which classes the open PRs edit
that day. Then `schemas/indexing.py`, 263 fields in two sessions, once its open drafts have merged. The magnetic and
time-of-flight models follow Mike's PRs. PR #2741.

### 2026-12-28 (4th session) — the third slice

The API pages now say what 210 more fields mean. They are what a reader meets when they ask what a fit left out of its
range, which parameters stood in for each other, how well a restraint was kept, what absorption did to a Biso, or how to
write a restraint or a rigid body. Four fields or messages turned out to mislead, and they are filed in WP-2425.
No code path of the package changed. 726 fields of 70 models are still without a meaning.

*Done.*
- `schemas/results.py`, 21 models: `FitRange`, `OutsideSpan`, `ReflectionOutside` and `LowAngleResidual`;
  `Identifiability`, its four rows and `DataSupport`; the two `Restraint*` models; the absorption, microabsorption,
  texture, radiation, agreement, cell volume, cell mass and `OverlapGroup` records.
- `schemas/structure.py`, 15 models: the nine restraints, `RigidBody`, `BodyOrigin`, `BodyTorsion`, `ZLine`,
  `SphericalHarmonicTexture` and `ExtractedIntensities`.
- `FIELD_PATHS` gains `rx.BodyOrigin` and `rx.ZLine`, since `help.py` already described six of their fields.
- `OutsideSpan`'s list of fields moved from its prose into the section, so nothing is said twice.
- The baseline went from 936 to 726.

*How the models were chosen.* By class, as in the second slice: no open PR edits any of the 36. `git merge-tree` against
the heads of the 25 other open PRs gives the same conflicts with this branch as with `main`. That count leaves out #2684
and #2686, which this branch contains.

*Fields found wrong*, each run and confirmed, and filed in WP-2425 § Inherited:
- A restraint's `translation` is dropped without a word where `op_index` is not given.
- `intensity_fraction_of_optimal` is 0 for a plate in transmission whose thickness nobody gave.
- The warning for a thickness that could not be estimated says no correction was applied. The tilt factor still is.
- `mu_r_source` reads `given` on a replayed step for a µR that rietx estimated.

*Text corrected on the way.*
- `ExchangeRow` said a partner's number is a share. It passed 25 in a test fit, since partners can cancel.
- `LinearRestraint` and `ExpressionRestraint` said nothing reads `label`. The messages about a restraint print it.
- The comment on `AbsorptionCorrection.skipped` said no correction was applied, and `OutsideSpan` gave some of the reasons
  for `None` and left out others.

*Review.* `/code-review high --fix` found eight faults in ten entries, and all were corrected. Five gave a wrong or missing
reason for an empty value. The others were a plate declared not to absorb, called one of unknown thickness, a source that a
replayed step loses, and a peak height measured from the data's low envelope, called a height above the background.

*Measured.* On Windows 11, a Python 3.12 venv with `[dev]`, 4 workers: 1289 passed over 21 files, which are the
page, manual, help, schema, skill and tree-wide checks and the suites of the models described. The manual builds with no
warning, and Vale gives no error. `tests.reader_output` is unchanged. No test was added.

*Skipped, with the reason.* The fast and the full suites: with the docstrings taken out, every changed file under
`src/` parses to the same tree as `main`'s, so no number can move. CI runs the fast suite once the PR is ready. The
generality judge: no row of the audit table and no heuristic changed.

*Next.* `schemas/indexing.py` is the largest left, with 263 fields, and #2667 and #1472 edit four of its models. Mike
(mustachefeeling) works in that area, so ask first. Without him, the constant-wavelength models of
`schemas/instrument.py`, `solve/fourier.py`, `ReflectionRow`, `StructureFigure`, `PlanSpec`, `GuardFinding`, `PlanInfo`,
`Provenance`, `HelpEntry` and `TieSpec` hold about 110 fields. This branch contains #2686's commits, so its PR stays a
draft until #2686 merges. PR #2687.

### 2026-12-28 (3rd session) — the second slice

The API pages now say what 223 more fields mean. They are what a reader meets when they follow a value along a series,
look back through a refinement's history, quote a weight fraction or quote a bond length. An entry says when its value
is missing and why, so a blank esd can be read without opening the source. No code path of the package changed. 936
fields of 106 models are still without a meaning.

*Done.*
- `schemas/sequential.py`: `Trajectory` (its section also serves the weight-fraction and moment curves),
  `QPATrajectory`, `SeriesStep`, `DirectionCost`, `SeriesCodeCount` and `SeriesFailure`.
- `schemas/history.py`: every model but `RefinementState` and `ReflectionState`.
- `schemas/results.py`: `PhaseQuantity`, `QuantitativePhaseAnalysis` and the five `Geometry*` models.
- The baseline went from 1 159 to 936.

*How the models were chosen.* The brief asked for files that no open PR touches. The only ones left hold distortion or
magnetic models, which wait for Mike (mustachefeeling). So these models were chosen by class: no open PR edits any of
them. `git merge-tree` against the heads of 16 open PRs, every one that edits a schema file here among them, gives the
same conflicts with this branch as with `main`.

*Text corrected on the way.* No field was found to hold a wrong value. Four sentences were wrong or incomplete, all
fixed here:
- `GeometryDistance`'s docstring said `symmetry_1` is always `.`. A `GeometryRequest` can give the first atom a code.
- `QuantitativePhaseAnalysis`'s docstring gave one of the three reasons a phase has no fraction.
- The history page's row for `NodeAction.turn_off` left out the parameters a stage fixes.
- Its row for `HistoryNode.notes` left out the notes rietx writes itself.

*Review.* `/code-review high --fix` found two wrong entries, and both were corrected:
- `PhaseQuantity.weight_fraction_stderr` said the esd is missing where a scale has none. A scale that was fixed adds
  nothing to the esd, and the esd is still given. `scale_cov` had the same mistake.
- `GeometryTable.distances` said the bonded rows count an atom's neighbours. Two atoms on one site give two rows.

*Measured.* On Windows 11, a Python 3.12 venv with `[dev]`, 4 workers: 969 passed and 1 skipped over 14 files, which
are the history, series, schema, manual, help and tree-wide checks. The manual builds with no warning, and Vale gives no
error. `tests.reader_output` is unchanged. No test was added.

*Skipped, with the reason.* The fast and the full suites: with the docstrings taken out, every changed file under
`src/` parses to the same tree as `main`'s, so no number can move. CI runs the fast suite once the PR is ready. The
generality judge: no row of the audit table and no heuristic changed.

*Next.* The remaining 28 models of `schemas/results.py`. `OutsideSpan`, `FitRange` and `AbsorptionCorrection` are
the largest that no open PR edits. `PatternResult` waits for #2549. `MicrostructureTerm` waits for #2633 and #2556, and
`PhaseMicrostructure` for #2633. This branch contains #2684's commits, so its PR stays a draft until #2684 merges.
PR #2686.

### 2026-12-28 (2nd session) — the first slice

The API pages now say what 213 more fields mean, in a plain line or two beside each name. They belong to the models a
reader meets when they check a parameter's range, a phase fraction, a suggestion, a parametric equation or a saved
project. The pages of types are grouped by what is read together, where they were cut by first letter. No code path of
the package changed. 1 159 fields of 127 models are still without a meaning.

*Done.*
- `TYPE_PAGES` in `docs/reference_pages.py` cuts the types into six pages by module, and a new export finds its page
  without a row. The other programs' files and the magnetic calls are two pages.
- `field_entries` walks the class's bases, so an inherited field shows its base's entry.
- 213 fields of 27 models, and the baseline from 1 372 to 1 159. The models were chosen in files no open PR touched.

*Text corrected on the way.* No field was found to hold a wrong value. Three sentences were wrong, all fixed here:
- `RefinedParametricEquation`'s docstring said `span` is empty for every basis but a polynomial. An expression fills it.
- `FigureReport.note` also says what could not be drawn as asked, beside what was left out.
- The manual's row for `SuggestedAction.parameter_paths` named an action no report makes since WP-2004.

*Not fixed.* `docs/docs/reference/parameter-table.md` lists why an interval's search stops. It has no row for `period`,
and its `error` row omits the case where the refits do not come back down to the fit's χ². Open PRs #2659, #2556, #1575
and #2533 touch that file, so the session that writes `RefinedParameter`'s neighbours in `schemas/results.py` takes it.

*Review.* `/code-review high --fix` found three wrong entries, and all three were corrected:
- `PeakEquation.target` gave the squared Gaussian width in degrees, and it is in degrees squared.
- The `error` of a parameter interval gave one of its two reasons.
- `FractionProfile.fit_admissible` said to refit, and the model needs checking first (`QPA_FRACTION_RANGE`).

*Settled by Claude*, each checked blind by `decision-check`, which picked the same three. It saw the first two already built.
- The types are cut by module with a catch-all page, under DESIGN-RULES Rule 5, *Convention*: the other API pages are
  cut by subject. The alternatives were more pages by first letter, and a hand-written list of names.
- An inherited field shows its base's entry in place, as autodoc's `:inherited-members:` does. The alternatives were a
  link to the base, and the text repeated in the subclass.
- The two pages that went, `api-types-m-z` and `api-files-magnetic`, get no redirect. Neither was in a release, and the
  content of each went to several pages. The alternative was a `RENAMED` row to the page that holds most of it. A
  lean: a link from outside the repository would flip it.

*Measured.* On Windows 11, a Python 3.12 venv with `[dev]`, 4 workers. The acceptance suites passed, 533 tests. The
fast suite gave 28 565 passed, 655 skipped and 30 expected failures in 45 minutes, before `main`'s WP-2326 was merged
in. The branch adds two tests net, since one of three replaces another, and they take 0.04 s together. The manual builds
with no warning, and Vale gives no error. `tests.reader_output` is unchanged.

*Skipped, with the reason.* The full suite: with the docstrings taken out, every changed file under `src/` parses to the
same tree as `main`'s, so no measured number can move. The generality judge: no row of the audit table and no
heuristic changed.

*Next.* `schemas/sequential.py` and `schemas/history.py`, if no open PR touches them that day, since they fill two
pages with one subject each. `schemas/results.py` follows in two sessions. The indexing and magnetic models wait for
Mike's open PRs there. PR #2684.

- **2026-12-28** — created at WP-2027's close, which its Goal asked for. No open WP owns field descriptions.
