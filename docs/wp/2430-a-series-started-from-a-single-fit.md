# WP-2430 — a series started from a single fit keeps what the fit was told

Milestone: gui-overhaul · Status: ✅ 2026-12-29 — the window's series and a Python one both keep what the fit was told; PRs #2693 and #2705
Depends on: 1441 (the `constrain` hook a series re-declares ties with), 2243 (the workflow)

## Goal

A series run in the window fits every pattern under the ties, the named variables and the
fixed values of the project's own fit. The Series page says what the series starts from, it
lists what the run frees, and the graph shows the last finished fit while the run goes on.

## Context

Yue tested the window on 2026-12-28 and wrote two notes:

> Interaction between single fits and series is unclear (confirmation that single fit is brought into series?)

> The fit pattern should persist on screen during series fitting—at the moment only the raw data can be seen and it immediately shifts to the next data after the fit is done

The first note led to a defect. `GuiSession.run` built the series and the First fit from the
project's `Structure` and `Instrument` alone. A tie lives on `Refinement._ties` and a named
variable on `Refinement._variables`, and neither is in the models. On `seqrefine_cucr2o4`, a
CuO scale tied to 0.1 of the CuCr₂O₄ scale came back at 0.156, 0.168 and 0.170 of it on the
first three patterns, with no diagnostic.

Seams: `gui/session.py` (`run`, kinds `series_first` and `series`; `series`), `gui/series.py`
(`refined_groups`), `gui/src/next/Series.svelte`, `seriespattern.ts`, `seriesrun.ts`. The
library's half is `SequentialRefinement.fit(constrain=(index, ref))` (WP-1441): it is called
once per fit, ladder rungs and `verify_steps` refits included, before a variable's value is
carried.

No threshold or automatic action is added. `refine_sequential`'s `instrument` gained a default of
`None` in task 7, which `rietx._audit` records as the caller's.

### What a series takes from the project's fit

Every fact on a `Refinement` or a `RefinementState` that is not in the two models:

| Fact | Before | Now |
|---|---|---|
| Ties, formulas included (`_ties`) | dropped, no word | declared on every pattern and on the First fit |
| Named variables, their limits and their fixed or refined setting (`_variables`) | dropped, no word | declared before the ties, then carried by value under `carry` |
| Fixed values (`Parameter.vary`, WP-2341) | on the models, so carried | the same; verified on every pattern |
| Restraints, a manual background, a phase's held intensities | on the models, so carried | the same |
| Plan, mode, 2θ limits, excluded regions | read from `project.json` | the same |
| The site count of a split pair that has collapsed onto its special position (`_answer_split`, WP-2418) | dropped: the atom counted at half | declared where the start still stands on that site |
| The wavelength the file stated (`_declared_wavelengths`), which `WAVELENGTH_CALIBRATION` measures from | the refined one | the project's |
| Le Bail and Pawley intensities of the last fit (`reflections`) | not taken | not taken: pattern 1 extracts its own, as a first fit of it does. A starting value only |
| `free_paths` | not taken | not taken: a plan replaces them, as in a single fit |

**The Python call had the same loss.** `SequentialRefinement(ref.structure, ref.instrument)`
and `refine_sequential` take two models and cannot see the `Refinement` they came from. A
script that ties two scales, fits, and then starts a series from the fitted models loses the
tie unless it passes `constrain=`. Since task 7 both also take the `Refinement` itself.

## Non-goals

- The scrubber and trace annotations are WP-1317's.

## Tasks

- [x] 1. Ties and variables reach the First fit and every pattern of a series, with the siblings above.
- [x] 2. "Refined in each pattern" lists what the run frees, and a tied group says what it follows.
- [x] 3. The graph keeps the last finished fit while following a run.
- [x] 4. Patterns and First fit say what the series starts from.
- [x] Tests, with each new one failing on the code before.
- [x] 7. `SequentialRefinement(ref)` and `refine_sequential(patterns, ref)` start from a finished
  fit, and the window's series goes through the same call.
- [x] Skill: none. The loss was in the window; the skill's series file already teaches `constrain`.

## Rulings

- **What the graph shows while a run goes on. Settled by Claude under Yue's note of
  2026-12-28** (the second note above). The graph keeps the last finished fit, its data, its
  curve and its difference under its own pattern's name, until the next fit lands. The table
  still marks the pattern being fitted. The alternative was the next pattern's data under the
  old curve, which draws one pattern's fit over another's counts.

- **A Python series can start from a finished fit. Yue, 2026-12-29: "A for python series".**
  Option A was that `SequentialRefinement` and `refine_sequential` also take the `Refinement`
  that ran the fit. The alternative was to leave the call as it was.
- **An `instrument` beside a `Refinement` is refused. Settled by Claude under Design Rule 4**
  (a literal the call cannot honour raises before any work, naming the fix). The `Refinement`
  has an instrument, so a second one would be dropped or would replace the fitted one with no
  word.
- **`constrain=` beside a `Refinement` composes. Settled by Claude under the same rule.** The
  fit's ties, variables and holds are declared first on each fit, then the caller's hook runs.
  A hook that declares one of them again raises the verb's own refusal, with a note that says
  where the first came from. No tie is lost without a word. The alternative was to refuse the
  pair, which would leave no way to add a tie that depends on the pattern.
- **The words of "Starts from" and the longer "Refined in each pattern" list are approved.**
  Yue, 2026-12-29, on the pictures of five pull requests, #2693 among them: "go to 100% of
  weekly, merge all 5".

## Left open


- **Trends still draws nothing until the run ends.** It reads the finished `SeriesResult`.
  Drawing each fit as it lands needs the server to answer with a partial record, and the
  page to hold a record that grows. That was judged too large for this WP. A watched series
  already reads its landed fits (`readLanded`, WP-2391), which is the shape to copy. WP-1317
  holds it now (§ Inherited, 2026-12-29).

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_server.py tests/test_gui_series_browser.py -n 6 --dist loadgroup
npm --prefix gui test && npm --prefix gui run check
```

A tie of two scales holds its ratio in the First fit and on both patterns of a two-pattern
series. In a three-pattern run watched in a browser, the graph holds a calculated curve from
the first landing to the end.

## References

WP-1441 (issue #376), WP-2243 task 9 and 10, WP-2341, WP-2418.

## Handover log

- **2026-12-29 (PR #2705)** — A script can now start a series from the fit it has just made,
  and every tie, named variable and fixed value of that fit holds on every pattern. Before, a
  script that passed the fitted models lost its ties with no word, as the window did until
  #2693. A project that holds a series also opens on the Series page. This WP closes.

  *Done.* `SequentialRefinement(ref)` and `refine_sequential(patterns, ref)`.
  `sequential._constraints_of` moved there from `gui/series.py`, and the window's run goes through
  the same call. The two-model call is unchanged. The likeliest wrong first calls (`ref.fit()`'s
  result, a second instrument, a structure alone) raise `TypeError` naming the fix. `project_doc`
  carries `has_series`, and `Frame.svelte:openOn` chooses the workflow (the ruling is in WP-2433).

  *Not taken from the fit*, as in the window: the last fit's Le Bail and Pawley intensities, its
  plan, its free set, its `backend` and its `solver`.

  *Verified.* `tests/test_series_from_refinement.py`: a tie holds on every pattern in both
  directions, on a forced cold rung and on a `verify_steps` refit, and it changes the answer
  against the two-model call. The GUI's tie tests pass through the moved function.

  *Measured.* Windows 11, Python 3.12, `[dev]` plus playwright, 6 workers, before the merge with
  main at `57e58d15d0`: the fast suite with every browser file gave 29,264 passed, 637 skipped, 30
  `test_gui_settings_browser.py::test_density_and_numbers_move_the_page_and_are_kept` failed there once
  and passed alone 4 times of 4. After merging main at `3fb71e3994`, the files this change can reach:
  7464 passed, 6 skipped, 6 xfailed, 1 failed. The failure, in both runs, is
  `test_gui_panel_width_browser.py::test_the_table_stays_whole_through_anisotropic_atoms_and_a_refinement`,
  by 2 px (817 against 815). It fails on main too, in 5 runs of 12. Under pytest it failed more often
  here, 14 of 15, and nothing found says why. The cause is a web font that arrives after the atom
  table is first measured: with the fonts held back both pages open at 804 px, with them loaded
  both at 843 px. In 24 plain openings of each page, main's gave 843 every time and this branch's
  23 times, the other having one font still loading. The phase name is not the cause, being
  `fluorapatite` on both trees. Both faults are in WP-2378's `### Inherited`.
  Vitest: 1429 passed. The 12 added
  tests take 20 s in one run, 13 s of it in `test_series_from_refinement.py`. The full suite did not
  run here: no fit path changed, and the slow suite was started on the branch.

  *Settled by Claude, checked blind.* § Rulings, and WP-2433 § Settled 5. The `decision-check`
  agent agreed on refusing the instrument, on composing `constrain=`, on the step Patterns and on
  opening Series where a saved series does not read. It proposed that the next project without a
  series brings back the workflow the person was in, where the first version went to Refinement.
  That was adopted.

  *Review.* `/code-review high --fix` found four faults. Two were fixed here: the Console printed a
  call to the moved function, and a second series project opened on the last one's step. A GSAS or
  TOPAS refusal of a long phase name now says to set `phase.name`. The fourth, a name respelled
  by `to_cif`, is in WP-1933's `### Inherited`.

  *Generality* (the `generality-review` agent, on `refine_sequential:instrument`): "**holds**:
  acting is the stronger side." It named two stale sentences, both corrected.

  *Gotchas.* Browser tests that open a project with a saved series now start on Series.
  `test_gui_fonts_browser.py::test_the_background_canvas_draws_its_numbers_again_in_the_pages_face`
  fails on this PC with `main`'s own page source too, so it is not this branch's.

  *Left.* Trends draws nothing until a run ends: WP-1317's `### Inherited`.

  Next: the PR merges. This WP was P1 for a silent wrong answer, so a release is owed at once
  (`docs/RELEASING.md` § When).

- **2026-12-28 (PR #2693)** — A series run in the window now fits every pattern under the
  ties, named variables and fixed values of the fit it starts from. Before this, a phase scale
  a user had tied was refined freely in every pattern and nothing said so, so the phase
  fractions of such a series were wrong. The Series page now says what it starts from, lists
  what the run refines, and keeps the last finished fit on the graph while the next pattern is
  fitted. A series started from a Python script still loses the ties without a word.

  *Done.* `series.constraints_of` is the one place that knows what a fit was told outside its
  two models. A new fact of that kind on `Refinement` is added there. `refined_groups` reads
  the plan's own answer (`plan_resolve`), and `starts_from` is counted by `_series_start`.
  In the page, `graphed` is what the Pattern graph draws and `drawn` is what the tables, Trends
  and the Map mark. `RunProgress.landed` sets `graphed` once the run has moved on from a fit,
  so a fit about to be tried again never shows.

  *Measured* (Windows, `[dev]` venv). CuO scale over CuCr₂O₄ scale, tied at 0.1, on
  `seqrefine_cucr2o4`: 0.156, 0.168 and 0.170 before, 0.1 on every pattern and in the First fit
  after. On the old code the new ratio test and the new browser test both
  fail. Fast suite before the second merge of main: 28609 passed, 655 skipped, 1 failed. The
  failure was `test_gui_echo.py`, which wants each Console line under its known opening; the
  line was changed and the file passes. On the merged tree, the GUI, series, manual and docs
  files with the Series browser file: 1251 passed, 1 skipped. Seven browser files: 145 passed. Vitest: 1402
  passed. Twelve tests were added in Python, 9.9 s for the eleven that run without a browser;
  the twelfth is a skip where playwright is missing, as in CI.

  *Review.* `/code-review high --fix` found three faults and fixed them: ↑ ↓ on Trends and the
  Map stepped from the graph's pattern during a run; a second walk's fit with no first-walk
  curve blanked the graph; and two background humps shared one row name.

  *Gotchas.* The site count of a collapsed split pair is declared through the member's own
  `_sites_began`. Without it, a pattern's log replays the atom at half count. An atom a
  rigid body places is left out of that, so its log may replay at half count (not tested).

  *Not done.* Trends draws at the end of a run (§ Open). A saved series' `run.json` does not
  list the ties; each pattern's own log does.

  Next: Yue answers § Open. The words are a one-line change in `seriesfirst.ts` (`startText`,
  `keepsText`). Then this WP closes, and as a P1 for a silent wrong answer it owes a release.
- **2026-12-28** — created. No open WP owned it: 2411, 2243, 2376 and 1441 are closed, and
  1317 (open) covers the trace and its annotations alone.
