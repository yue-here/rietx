# WP-2329 — the candidate check's absent lines as tick indices, and an overrule the refits keep

Milestone: gui-overhaul · Status: 🔄 2026-12-01 — claimed by @yue-here (ghostshift runner)
Depends on: —
Priority: P3 2026-12-01 — two server defects under the indexing workflow at `/next`; a person can work around both (match by eye, re-tick a line), and neither moves a fitted number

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
- The page reading the stored overrule. `/next`'s Indexing step keeps its own
  per-session map of overruled flags (`gui/src/next/Indexing.svelte`,
  `overruled`) for its "used by you over …" note. Reading each row's
  `overruled` instead is a `gui/src` change with a rebuilt dist, left for the
  piece that next edits that step.

## Tasks

- [x] 1. `LeBailValidation.predicted_but_absent_hkl`: each absent line's hkl, paired by index with `predicted_but_absent_two_theta`, written on both of `validate_by_lebail`'s paths; `None` on a record that predates it or a failed check. Schema note under 0.63.
- [x] 2. `index_ticks` serves `absent`: indices into its own arrays of the primary-line ticks in an absent line's Laue orbit; `None` when the candidate carries no check or the check recorded no hkl. Test: positions 0.3° off and hkl given as other Laue equivalents still mark exactly the right ticks. Measured end to end on the Si synthetic (`tests/test_indexing_screen.py`'s `si`): 138 of 138 absent lines over four candidates (cF, cP 2a₀, hR, tI) each mark exactly one tick, the largest gap between a marked tick and its check position 0.0034°.
- [x] 3. The overrule is kept: `set_flags` records the machine flags a person removes (either verb), the refits never put one back on that component, and a person listing one again withdraws it. Stored per component in `peaks.json`'s group state beside `from_reseed`, served on each payload row as `overruled`. Tests: an overrule survives its own group's counted refit and another group's refit (fails on `main`: `duplicate_line` returns and the line is unusable); the `flags` form (an `.rxt` flag edit) is served as `overruled` and kept off through a refit; a group state stored without the key loads, and one nobody overruled is written without it. Measured on `FAP.XRA` (12 lines overruled one after another, each followed by another group's refit and a fresh refit of its own): no component holds a flag it overruled, against 10 of 12 lines back to unusable on `main`.
- [ ] Tests: `test_gui_manual.py` and `test_manual_api.py` pass; no route is added or renamed.
- [ ] Skill: none expected. The skill drives the python API; `predicted_but_absent_hkl` is a field an agent reads beside the positions it already reads.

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

- **2026-12-01** — filed by a ghostshift runner from `docs/milestones/gui-overhaul.md` § Owed to the port. No open WP owns either seam (checked: the open gui-overhaul WPs and their tasks; open PRs #1935, #1936 and #1939 edit other parts of the GUI). Both premises re-checked on `feff1a731`: `index_ticks` serves no absent marks and `LeBailValidation` carries positions only; the overrule probe above. One WP for both: same route file, same workflow, same tests.
