# WP-2329 — the candidate check's absent lines as tick indices, and an overrule the refits keep

Milestone: gui-overhaul · Status: ✅ 2026-12-02 — both served (PR #1943); a failed check reports `None` and the Indexing step reads the stored overrule (PR #1966)
Depends on: —

## Goal

The candidate-ticks route says which of its ticks are the lines the candidate
check found absent, by index into the ticks it serves. A line a person ticked
"use for indexing" over the picker's flags stays usable through every later
edit, and the stored peak list records which flags the person overruled.

## Context

### Where this comes from

Both are leftovers of the gui-overhaul design rounds, listed in
`docs/milestones/gui-overhaul.md` § Owed to the port and in WP-2124's and
WP-2240's non-goals. No open WP owns the seam: WP-2124, WP-2130 and WP-2240
are closed, and the open gui-overhaul WPs (2211, 2227, 2231, 2243, 2245, 2246)
touch the history table, the run view, the plan and text tabs, the series
workflow, the graph axis and the style guard.

### (a) The absent lines arrive in their own frame

`GET /api/index/ticks?candidate=N` (`GuiSession.index_ticks`,
`src/rietx/gui/session.py`) serves where a candidate's lines fall: one
`generate_reflections` call per emission line over the measured range, in the
candidate's lattice group, shifted by the candidate's own
`shift_coefficient × shift_template`. Arrays `two_theta`, `hkl` and `line` are
parallel, sorted by 2θ and thinned by rank past `MAX_CANDIDATE_TICKS`.

The candidate check's absent lines are
`LeBailValidation.predicted_but_absent_two_theta`
(`src/rietx/schemas/indexing.py`), written by `validate_by_lebail`
(`src/rietx/indexing/workflow.py`). Since thresholds 1.12 they come from the
line screen (`src/rietx/indexing/screen.py`, `LineScreen.absent_two_theta`):
predicted positions **merged** at the resolution, each represented by one hkl
(`LineScreen.hkl`, the first member's), and shifted by the screen's own common
shift. Without a peak list they come from `absent_reflections` against the
validation fit's background, one per reflection row. Either way the positions
are in a frame of their own: on fluorapatite they sit 0.011-0.012° from the
candidate's ticks (workshop round 11). The workshop prototype paired each with
its nearest tick within 0.05°, which root CLAUDE.md § Conventions forbids ("a
position is not a key: pair by index or not at all").

The pairing is therefore built where the positions are. The validation
records each absent line's hkl beside its position, and the ticks route marks
the primary line's tick in that reflection's Laue orbit of the lattice group.
An orbit is an identity in both enumerations: the screen enumerates hkl one
per Friedel pair and keeps one per exact coincidence, `generate_reflections`
keeps one per Laue orbit, and both use the lattice group
(`indexing.fom.lattice_group`). A merged line is marked at its representative
reflection, one tick per absent line, as the prototype drew it.

### (b) An overrule is forgotten, and the next refit undoes it

`gui/peaks.py` `set_flags(..., use_for_indexing=True)` removes every flag in
`PEAK_UNUSABLE_FLAGS` from a peak. That is the person overruling the picker. A
later refit of the peak's group rebuilds its flags from the fit
(`peaks_of_group`, then `_spliced`'s ghost, Kα2, duplicate and weak-line
marks), and nothing carries the overrule across it. The module's own rule
says it must: "a fitter must not overrule the person correcting it"
(WP-1027; `excluded` and `origin` are carried by component identity through
`_Carry`).

Measured on `origin/main` `feff1a731` (`FAP.XRA`, the GSAS-II tutorial
pattern, picked with defaults; 186 lines): of 12 lines overruled one after
another, a refit of each line's own group put an unusable flag back on 10
(`duplicate_line` 9, `unresolved_split` 1, `position_unmeasured` 1). The two
`fit_failed` lines stayed usable. The line silently returns to "not used".

The same holds for the `.rxt` peaks block, whose flag edits arrive as
`set_flags(..., flags=[...])`: a flag a person deletes there returns at the
next refit of its group.

### The tier of each rule this WP adds

None. (a) records the hkl the screen already holds and pairs by index. (b)
carries a person's decision across a refit, as WP-1027's rule already does for
`excluded`.

## Non-goals

- How the page draws an absent line. WP-2240's look (its § Handover log,
  question 1) asks how a chosen cell's lines are drawn, and the prototype's
  red absent marks (round 11d) wait on it. Plot marks in a GUI step go to the
  maintainer drawn (WP-2240 § Rulings). This WP serves the indices only.
- Lattice relations named in rietx, and the indexing result kept across a
  restart: their own lines in the milestone's § Owed to the port.

## Tasks

- [x] 1. `LeBailValidation.predicted_but_absent_hkl`: each absent line's hkl, paired by index with `predicted_but_absent_two_theta`, written on both of `validate_by_lebail`'s paths; `None` on a record that predates it or a failed check. Schema note under 0.63.
- [x] 2. `index_ticks` serves `absent`: indices into its own arrays of the primary-line ticks in an absent line's Laue orbit; `None` when the candidate carries no check or the check recorded no hkl. Test: positions 0.3° off and hkl given as other Laue equivalents still mark exactly the right ticks. Measured end to end on the Si synthetic (`tests/test_indexing_screen.py`'s `si`): 138 of 138 absent lines over four candidates (cF, cP 2a₀, hR, tI) each mark exactly one tick, the largest gap between a marked tick and its check position 0.0034°.
- [x] 3. The overrule is kept: `set_flags` records the machine flags a person removes (either verb), the refits never put one back on that component, and a person listing one again withdraws it. Stored per component in `peaks.json`'s group state beside `from_reseed`, served on each payload row as `overruled`. Tests: an overrule survives its own group's counted refit and another group's refit (fails on `main`: `duplicate_line` returns and the line is unusable); the `flags` form (an `.rxt` flag edit) is served as `overruled` and kept off through a refit; a group state stored without the key loads, and one nobody overruled is written without it. Measured on `FAP.XRA` (12 lines overruled one after another, each followed by another group's refit and a fresh refit of its own): no component holds a flag it overruled, against 10 of 12 lines back to unusable on `main`.
- [x] Tests: `test_gui_manual.py` and `test_manual_api.py` pass; no route is added or renamed. The ticks route gained `absent` and each peaks row `overruled`; the field is documented on the indexing evidence page, since the indexing reference sits at its 50 000-character twin cap.
- [x] Skill: none. The skill drives the python API and names neither absent field; `predicted_but_absent_hkl` sits beside the positions in the generated reference.
- [x] 4. A failed check measures nothing, so it says so: `LeBailValidation`'s absent and unmatched counts and positions are `None` on a check that did not run, never `0` and `[]`, which read as "checked, none absent". Every reader handles `None` (the summary line, the evidence row, the plot, the GUI's candidate panel). Schema note under 0.63. Test: `test_a_failed_check_reports_nothing_measured` drives the failed path and asks each reader; the Judge step's vitest shows a failed check as "The whole-pattern fit failed, so nothing was checked." where it read "Infinity %" and "0 of 0".
- [x] 5. `/next`'s Indexing step reads each row's served `overruled` in place of its own per-session map, for the "used by you over …" note and the count of a person's edits. Checked in a real browser with real clicks: `test_an_overrule_note_is_read_off_the_stored_list` ticks a flagged line, sees the note, reloads the page and sees it again; on the previous bundle the note is gone after the reload.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_peaks.py tests/test_gui_server.py tests/test_gui_manual.py tests/test_indexing_screen.py tests/test_indexing_core.py -n auto --dist loadgroup
.venv/bin/python -m ruff check src tests examples
```

## References

- WP-1027 (the GUI peak picker; the overrule act and the carry rule).
- WP-2124 (the GUI port's server defects; these two were its non-goals).
- WP-2240 (the peaks-and-indexing workflow at `/next`; its look's question 1).
- de Wolff (1968), *J. Appl. Cryst.* **1**, 108 (the screen's window).

## Handover log

### 2026-12-02 — the two follow-ups landed; the WP closes

A candidate check whose whole-pattern fit fails now says it measured nothing.
Before, its record read "0 absent lines, 0 unexplained peaks", the same as a
check that ran and found the cell clean, and the GUI showed "Infinity %" and
"0 of 0" for it. Now its counts and position lists are `None`, the printed
summary says "Pawley check failed", the plot says "not checked", both GUI
candidate tables show a dash, and the Judge panel says the fit failed and why.
Separately, the Indexing step's "used by you over …" note now comes from the
stored peak list, so it survives a reload, an undo and a restart. It used to
vanish while the server still held the overrule.

**Done.** Task 4 (e4db168f4): `LeBailValidation.predicted_but_absent`,
`unmatched_observed`, `predicted_but_absent_two_theta` and
`unmatched_observed_two_theta` are optional with a `None` default, which the
failed path writes; the pairing validator refuses hkl without positions. Every
reader handles `None`: `IndexingResult.__str__`, `viz.indexing.plot_validation`
and its title, `candidate_diagnostics` (`or 0` where it compares), the evidence
row (passes `None` through), `gui/src/lib/peaks.ts` `absentOf`/`absentText`, the
Index table, the Judge panel and the old Peaks panel. Schema note "Also in
0.63" in `docs/contracts/schema.md`; release note `wp2329.code-to-check.md`;
the evidence page says how to read a failed record. Task 5 (18639e1d3):
`Indexing.svelte` drops its map; `note()` and `edits` read `row.overruled`.
One behaviour moved with it: a line ticked, unticked and ticked again shows the
note again, since the stored overrule outlives the untick, where the map had
dropped it.

**Review.** A blind reader-output check (a fresh subagent given the diff)
kept every added line and asked for two changes, both made (92c73d309): the
failed check's plot title no longer prints `Rwp=inf`, and the Judge line says
where the reason is. It also asked for `rwp` itself to be `None` on a failed
check; declined, see Not generalised. `/code-review high --fix` made four fixes
(17b0febf0): the Judge panel prints the check's own diagnostics under a failed
check, since `INDEX_VALIDATION_FAILED` rides on the check and not on the
cell's notes; the overrule note names only stored flags that left the line out
(a `.rxt` edit also records an informational flag it removed); a pre-0.63
failed record (status failed, counts 0) reads as not run in the summary line
and the plot; the plot legend falls back to the count when no positions were
recorded. Declined its fifth: `candidate_evidence` still writes
`validated=True` and `lebail_rwp=inf` for a failed check (pre-existing; same
ground as `rwp`).

**Measured.** Fast selection on the tree merged with `origin/main` (7abd76d8d), `[dev]` venv plus playwright 1.65.3, darwin/arm64, under the machine's suite lock: 1 failed, 16 779 passed, 468 skipped, 31 xfailed in 18 min 20 s. The failure is `test_structure3d_browser.py::test_the_viewer_draws_the_structure_and_asks_for_no_plotly` (a WebGL draw read 0 ink under load, a file this branch does not touch); it passed alone, 8 of 8. Every `tests/*_browser.py` run alone on the final dist: 79 passed (the seven GUI files) and 123 passed (compare, html, rxplot, structure3d, watch). vitest 73 files, 1104 tests passed before the review fixes; svelte-check 0 errors, 0 warnings. Vale 0 errors; ruff clean. Added tests (local junit, one run): the browser overrule test 9.07 s, the failed-check test 0.79 s. `test_acceptance_indexing.py` was not run: no engine path changed.

**Next.** Nothing in this WP. How the page draws an absent tick stays in
`docs/milestones/gui-overhaul.md` § Owed to the port, waiting on the
maintainer's look. Whether a failed check's `rwp` becomes `None` too is the
one point the blind check and this session read differently; it goes to the
maintainer's release read of the reader diff.

**Settled here.** (1) The schema change takes an "Also in 0.63" line, not a
version bump: 0.63 is unreleased, `common.SCHEMA_VERSION`'s comment says each
change before the next release adds its line under the bumped number, and
0.63's first entry made the same `[]` → `None` change to
`RefinementResult.two_theta`. No stored format moves beyond 0.63's: nothing
persists an `IndexingResult` in a project, a record written before still loads,
and 1.13.0 already refuses every 0.63 record. (2) The class was fixed, not the
one field: both counts and both lists, since each read as an answer on the
failed path. (3) The GUI's failed-check sentence reuses the panel's existing
muted line, the form "Not checked by a whole-pattern fit." already takes.

**Not generalised.** A failed check still writes `n_reflections=0` and
`rwp=inf`. `n_reflections` is required, and `inf` is a documented sentinel that
cannot be mistaken for a fit; both GUI tables now hide the Rwp of a check that
counted nothing. A record written before 0.63 keeps 0 and `[]` on a failed
check; the evidence page says to read `status` first.

### 2026-12-01 — both served; the stored overrule is a format change for the maintainer

The GUI can now say exactly which of a candidate's tick marks are the lines the
candidate check found missing. Before, the check gave positions in its own
frame, about 0.01° off the ticks, and a page could only guess the nearest tick.
Each missing line now carries its reflection, and the ticks route names the
tick by that reflection. Separately, a person who ticks "use" on a line the
picker had flagged no longer loses that decision at the next refit: on the
fluorapatite pattern a refit used to put the flag back on 10 of 12 such lines.
The overrule is now stored with the peak list. That storage adds a key to a
project file, which the maintainer ruled on below.

**Ruling: `peaks.json` carries the overrule. Option A, as built; ruled by Yue 2026-12-01.**

Grounds: `gui/textdoc.py`'s written rule that an added key is not a
`FORMAT_VERSION` bump; GSAS-II 5.8.4 stores its index peak list's per-peak
"use" choice in the `.gpx` project; rietx's few users are in direct contact.
The cost accepted: an older rietx fails to load a peak list carrying the key.
The question as it was put follows.

*Question for the maintainer: may `peaks.json` carry the overrule?*

1. *The decision.* Whether the stored peak list gains a per-line record of the
   flags a person overruled. Trigger: a stored-format change.
2. *Why it matters.* When a person ticks "use" on a line the picker flagged
   (as a duplicate, say), rietx removes the flag. Each later edit refits the
   line's group and recomputes its flags from the fit, so the flag came back
   and the line was silently "not used" again (10 of 12 lines on `FAP.XRA`).
   To keep the decision across edits, rietx has to remember it between them,
   and the edits reload the peak list from `peaks.json` each time. The record
   also lets the page say "used by you over: duplicate line" after a restart.
   Moderate: it costs a person repeated re-ticking, and moves no fitted number.
3. *Aim.* A GUI user's hand corrections to the peak list stick, as WP-1027's
   rule already promises for an excluded line.
4. *Options.*
   - (A) As built: each group's state in `peaks.json` gains `overruled`, one
     list per line, written only where a person overruled something. A list
     nobody overruled is byte-identical in shape to today's. An older rietx
     opening a project that has one fails on the peak list with a bare
     `TypeError` rather than a named refusal. Undone by reverting one commit.
   - (B) A, plus `PEAKS_FORMAT_VERSION` "2" and a named refusal of a newer
     version. Older builds do not read the version, so this protects only
     builds after this one. About ten lines.
   - (C) Keep the overrule in the running session only. No format change; it
     survives refits but not a restart, and it is a second record beside
     `peaks.json`.
   - (D) Do nothing: revert the third item. The refits keep undoing overrules.
   - Dropped: a field on the library's `ObservedPeak`, since the overrule is
     an act of the GUI's editor and the python API would carry it empty.
5. *Practice.* Recall, not checked this session: GSAS-II keeps its indexing
   peak list's per-peak "use" flags in the project file, so a person's choice
   persists. No program surveyed in `docs/practice.md` was checked for an
   overrule record.
6. *Recommendation.* (A), a lean. The crux is the cost of the format change,
   and it falls to A because the key appears only once a person overrules a
   line, and rietx's few users are in direct contact (an older build is a
   reinstall away). B would win if old project folders circulate between
   machines with different rietx versions.

**Done.** Items 1-3 and the review fixes, as ticked. Item 1 bumps the schema to
0.63 (first change since 1.13.0 shipped 0.62); open PR #1941 bumps to 0.63 too,
so whichever merges second keeps the number and turns its note into an
"Also in 0.63" line. `/code-review high --fix` made two fixes (8c668677c): the
manual's entry for the new field, which three manual tests had caught, and
`from_reseed` stored in ascending 2θ in `pick()` and `_absorb`, the order
`_components` reads it back in (the same defect the overrule list had while
written; a component crossing its neighbour put the reseed provenance on the
wrong line). Three findings declined: a merged absent line marks only its first
member's tick (the field records one hkl per line by design, as the
prototype's one mark per line); a flag a person typed and then deleted is
held off like a machine flag (no per-flag provenance exists; the docstring
now says so); `peaks.json`'s format version (the question above).

**Measured.** End to end on the Si synthetic of `tests/test_indexing_screen.py`:
138 of 138 absent lines over four candidates (cF, cP 2a₀, hR, tI) mark exactly
one tick each; largest gap between a marked tick and its check position
0.0034°. Overrule on `FAP.XRA` (whole pattern, 186 lines; 12 overruled one
after another, each followed by a refit of another group and a fresh refit of
its own): on `main` `feff1a731` 10 of 12 regain an unusable flag; on this
branch no line carries a flag it overruled. Eleven of the twelve records
survive; the twelfth is lost in a fresh refit of a group whose two components
sit at one 2θ (64.33°), where `_refit_fresh`'s carry mapping treats re-seeded
components as new. That mapping carries `excluded` and `origin` the same way;
not generalised here. Fast suite on the merged tree (`[dev]` venv,
darwin/arm64, run alone under the serial lock): 2 failed, 16 506 passed, 475 skipped, 30 xfailed in 8 min 43 s. Added tests: four
(three in `test_gui_peaks.py`; the validator test in `test_indexing_screen.py`,
plus assertions added to an existing one there), 0.68 s together. The two
failures were both this branch's: `test_tof_refine.py` pins the schema number
(moved to 0.63), and the twin of `reference/indexing.md` passed its 50 000-
character cap with the new row (main sits about 26 characters under it), so the
field moved to `indexing-evidence.md` beside the other `LeBailValidation` fields
documented there (58deb7622). Both reran alone: 85 passed.

**Settled here.** `absent` marks the primary emission line only, since the
check judged lines at the primary wavelength; `None` means not checked, never
"nothing absent". The overrule record is the GUI's own state in `peaks.json`
beside `from_reseed`, not a library field. Each was settled under root
CLAUDE.md's pairing rule and WP-1076's honest-empty-state rule.

**Next.** (1) Answered: option A, as built (the ruling above). (2) The visual question stays
WP-2240's: how the page draws an absent tick. (3) The Indexing step at
`/next` reads each row's `overruled` in place of its own per-session map, a
`gui/src` change for the piece that next edits that step.

**Follow-up, not fixed here.** A failed Le Bail check leaves
`LeBailValidation.predicted_but_absent_two_theta` at `[]`, which reads as
"checked, none absent" although no check ran (WP-1076's honest-empty-state
rule). The new `predicted_but_absent_hkl` is `None` there, the honest form.
The defect predates #1943; it needs `None` on the failed path and a schema line.

- **2026-12-01** — ruling recorded and PR #1943 synced with `main` by a ghostshift runner. Yue ruled option A as built: `peaks.json` carries `overruled` with no format-version bump. The merge kept main's schema 0.63 (#1941's time-of-flight note) and turned this branch's note into an "Also in 0.63 (WP-2329, …)" line; the two pins name WP-2329 in the same number. The manual's entry now says a merged line carries its first member's hkl.
- **2026-12-01** — filed by a ghostshift runner from `docs/milestones/gui-overhaul.md` § Owed to the port. No open WP owns either seam (checked: the open gui-overhaul WPs and their tasks; open PRs #1935, #1936 and #1939 edit other parts of the GUI). Both premises re-checked on `feff1a731`: `index_ticks` serves no absent marks and `LeBailValidation` carries positions only; the overrule probe above. One WP for both: same route file, same workflow, same tests.
