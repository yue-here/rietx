# WP-2376 — a series saved with its project

Milestone: gui-overhaul · Status: ✅ 2026-12-19 — a GUI series and its last answer survive closing the project, in a `series/` folder beside `project.json`; PRs #2307 and #2317; the skill needs no row
Depends on: 2243 soft (the workflow that stages and shows a series)

## Goal

A series survives closing the project. Reopening a project brings back the list of patterns
with their coordinates, the walk's settings and the numerical results. The curves are not
stored: they are recomputed when a pattern or the Map is shown.

## Context

Yue ruled on 2026-12-16, in chat: "save without curves", since "the computational cost of
recomputing the codes is actually not that high and will save a lot of storage for the
users." WP-2243 Q10 carries the question's history. The swap of the new page for the old does
not wait for this: today's GUI loses a series the same way.

**What is lost now.** A GUI series lives in session memory. Measured 2026-12-03: after a run, a
closed and reopened project stages no patterns and serves `NO_SERIES_RESULT`, and the run's
only trace in the `.rex` directory is its telemetry record.

**What the ruling rests on.** Measured 2026-12-16 on three patterns of the CuCr₂O₄ ramp
(`tests/data/seqrefine_cucr2o4`, 12 799 points, two phases; arm64 macOS, `[dev]`, load 11):

| | per pattern |
|---|---|
| a warm fit, both walks' cost | 5.7 s |
| `refine.replay` of the pattern's last node | 0.10 s |
| the replayed curve against the fit's, largest difference | 0 exactly, Rwp too |
| a full result as JSON, curves included | 0.92 MB |
| the numerical answer (`SeriesResult`, both walks) | 0.026 MB |
| the pattern file | 0.42 MB |

So 200 such patterns store about 90 MB, nearly all of it the data files, and the Map's first
draw of all 200 costs about 20 s of recomputing on one thread. That first draw needs a progress
state or a cache, and is this WP's to design.

**Practice.** GSAS-II 5.8.4 stores the curves: each histogram in the `.gpx` holds x, observed,
weight, calculated, background and difference (`GSASIIstrIO.py`, `data[0][1][1] =
histogram['Data']`, checked (source)). FullProf writes a `.prf` of them per pattern and makes
it optional on the sequential command line (`docs/practice.md`, checked (docs)). rietx already
departs from that for a single fit, where a history node stores state and never curves
(root CLAUDE.md § Conventions), so this follows the package's own convention (Rule 5).

**What the format must hold.**
- The pattern files, copied byte for byte with their reader call, as `DataRef` does for the
  project's own pattern. A file of several scans is stored once and named by several members
  (WP-2243 Q12).
- Each member's coordinate and label, the axis name, the order, the carried globs and the held
  groups.
- The `SeriesResult`, and per pattern the state a replay needs. `SequentialRefinement` keeps
  per-pattern trees only under `history=True`. A Le Bail or Pawley member also needs its
  extracted intensities (`ReflectionState`), since they are path-dependent and cannot be
  recomputed from the parameters.
- Whether the saved answer is stale against the list, which the page shows as "Changed since
  this run".

**The tier of each rule this WP adds** (WP-2014): no threshold or automatic action is planned.

## Questions for the maintainer

- ~~The layout inside the `.rex` directory and its version.~~ Ruled 2026-12-17: option B,
  in Yue's word "B" (relayed by the shift lead). The layout is § The stored format,
  proposed (task 1), with its four details as stated there.
- ~~Where the recompute's count goes (review page question 4).~~ Ruled 2026-12-17, in Yue's
  words: "Status bar is the right place." The count leaves the Map title for the status bar,
  in a running series' form.
- ~~Where the saved-series note goes, and its words (review page question 5).~~ Ruled
  2026-12-17, in Yue's words: "Whatever your lean is for the position, but this text is very
  difficult to parse. Can you write it in a much clearer way? use much fewer clauses than you
  currently do. It's easier to read short sentences than long sentences with lots of
  clauses." The note sits above the Patterns list (option B, the lean), in sentences of one
  clause each. Every message this WP adds follows the same rule.
- ~~(Q1) Keep `run.json`'s `first_fit` flag?~~ Ruled 2026-12-17, in Yue's words: "Q1: A".
  The flag stays, as built. Without it a reopened answer could not say whether the walk's
  first pattern started from the First fit's models.
- ~~(Q2) Keep refusing to write over a `series.json` of another major version?~~ Ruled
  2026-12-17, in Yue's words: "Q2: A". The refusal stays, as built: an older build never
  writes over a newer series, and staging a new one there is refused with `SERIES_FOREIGN`.

## The stored format, proposed (task 1)

**Source.** This WP's task 1 and its question above. Claude filed the WP on 2026-12-16 in
WP-2243's session, on Yue's ruling "save without curves". A ghostshift runner (Claude, working
unattended) wrote this proposal the same day.

**The decision.** Where a saved series sits inside the project folder, and how its format is
versioned. It comes to Yue because it is a stored-format change.

**Why it matters.** A series in the GUI is a list of pattern files, each with a label and a
coordinate such as a temperature. Beside the list sit the walk's settings and, after a run,
the answer. (The walk is the chain of fits: each pattern starts from the previous pattern's
refined values. "Both ways" runs the chain a second time in reverse, as a check.) Today all
of this lives in the GUI's memory, and closing the project loses it. A rerun of 200 patterns
costs about 20 minutes of fitting (5.7 s a pattern, the Context's table).

The layout decides three things a user sees. The first is whether an older rietx can still
open the project's single-pattern work once a series is saved in it. The second is whether a
Python user or an agent can read the saved answer without the GUI. The third is whether a
crash during a save can damage what was there before. Importance: moderate. Everyone who
holds a `.rex` project is in direct contact with Yue, so a wrong choice costs a migration and
no lost archive.

How the project folder holds its facts today (`src/rietx/project.py` and
`src/rietx/schemas/project.py`, read on this tree):

| File | What it holds | Written by |
|---|---|---|
| `project.json` | the next run's settings (plan, mode, 2θ limits, excluded regions, indexing controls, the GUI's own keys) and the reference to the one pattern file | `Project.save` |
| the pattern file | the bytes as measured | `Project.create` |
| `history.jsonl` | the model state at every fitting step, appended as each step runs | each verb as it runs |
| `peaks.json` | the GUI's picked peak list, with its own `format_version: "1"` and the pattern's fingerprint | the GUI's peak module, `gui/peaks.py` |
| `live/`, `exports/` | run telemetry, exported tables | runs, export verbs |

The reference to a pattern file (`DataRef`) carries the file name, the sha256 of its bytes, a
digest of the parsed numbers, and the reader and options it was read with. Two rules govern
`project.json`. It holds settings and the data reference, and its module docstring says "The
model state is not here". And `Project.open` validates it against a schema that refuses an
unknown key, then checks only the major version.

The library already stores a series' per-pattern history as a folder.
`SequentialRefinement(history=<folder>)` writes `<label>.jsonl` per pattern, `<label>.backward.jsonl`
for the reverse walk, and one more file per restart of a failed fit (`sequential.py`,
`_history_spec`). It refuses a folder that already holds such logs, so a rerun needs a fresh
folder. These logs already carry each Le Bail and Pawley member's extracted intensities
(`ReflectionState` in every node), so a replay of such a member needs nothing more.

What one pattern costs on disk, measured 2026-12-16 on three frames of the CuCr₂O₄ ramp
(`tests/data/seqrefine_cucr2o4`, OH_19, OH_22, OH_24), the default plan, walked both ways
(arm64 macOS, worktree `.venv` `[dev]`, script in the runner's scratch folder):

| Per pattern | kB |
|---|---|
| the pattern file | 420 |
| its history log, reported walk | 25 (72 for the first pattern, fitted from scratch) |
| its history log, reverse walk | 25 to 72 |
| its share of the series answer (`SeriesResult`), reported walk | 27 (82 for all three) |
| its share of the reverse walk's answer | 11 (33 for all three) |

So a saved series costs about 0.5 MB a pattern, four-fifths of it the data file. 200 patterns
store about 100 MB.

**Aim.** A person runs a temperature ramp in the GUI, closes the laptop and finds the series
and its answer the next day. A Python user or an agent reads the same answer with library
calls. An older rietx handed the project still opens its single-pattern work.

**Options.** Three were dropped. Putting the series patterns in `project.json`'s `patterns`
list was dropped because that list is the seam for a joint fit, and `Project.open` refuses more
than one entry by design. One archive file per series was dropped because the project is a
folder so that history can be appended safely during a crash (`project.py` docstring). Storing
the list and settings without the answer was dropped because Yue's ruling keeps the numerical
results.

*Option 0. Do nothing.* The series stays in memory. Nothing to build. A user loses minutes to
half an hour of fitting at every close. WP-1317's typed annotations (a transition temperature,
a beam dump) stay without a home, since the milestone deferred them until a series is saved.

*Option A. A `series` key inside `project.json`.* The member files sit in a `series/` folder,
and `project.json` names them, with the settings and the paths to the answer. Example, cut to
the new key:

```json
{
  "format_version": "1.8",
  "patterns": [{"filename": "OH_00.fxye", "...": "..."}],
  "series": {
    "members": [
      {"label": "OH_19", "x": 98.89,
       "data": {"filename": "series/data/OH_19.fxye",
                "sha256": "73f4fac7…", "fingerprint": "3199625a…",
                "reader": "gsas", "options": {}, "n_points": 12799,
                "two_theta_range": [0.5, 26.096], "has_sigma": true}},
      {"label": "OH_22", "x": 111.43, "data": {"filename": "series/data/OH_22.fxye", "...": "..."}}
    ],
    "x_label": "T (K)", "carry": ["*"], "refit": "single", "direction": "both", "held": [],
    "answer": "series/answer"
  }
}
```

What changes: one document holds every setting, and the project format moves to 1.8. What an
older rietx does: it refuses the whole project. Measured on this tree, `Project.open` on such
a file raises `ValidationError … series: Extra inputs are not permitted`. The single-pattern
work is locked out too until the user upgrades. A rerun rewrites `project.json`. Cost: a
schema field and a format bump. It can be undone by a migration.

*Option B. A `series/` folder with its own document, as the peak list has.* `project.json` does
not change.

```
my_ramp.rex/
    project.json                 unchanged
    OH_00.fxye                   the project's own pattern
    history.jsonl                unchanged
    peaks.json
    series/
        series.json              the list and the walk's settings for the next run
        data/
            OH_19.fxye           each member's file, byte for byte
            OH_22.fxye
        answer/                  the last run, replaced whole by the next
            run.json             what that run used: members, settings, plan, mode, limits
            result.json          the reported walk's answer (SeriesResult)
            result.backward.json the reverse walk's answer, when the run went both ways
            history/             the library's own layout, unchanged
                OH_19.jsonl
                OH_19.backward.jsonl
                OH_22.jsonl
                OH_22.backward.jsonl
    live/
    exports/
```

`series.json`:

```json
{
  "format_version": "1",
  "members": [
    {"label": "OH_19", "x": 98.89,
     "data": {"filename": "data/OH_19.fxye",
              "sha256": "73f4fac7…", "fingerprint": "3199625a…",
              "reader": "gsas", "options": {}, "n_points": 12799,
              "two_theta_range": [0.5, 26.096], "has_sigma": true}},
    {"label": "OH_22", "x": 111.43, "data": {"filename": "data/OH_22.fxye", "...": "..."}}
  ],
  "x_label": "T (K)",
  "carry": ["*"],
  "refit": "single",
  "direction": "both",
  "held": []
}
```

Each member's `data` is the project's own `DataRef`, with the same fields. A file of several
scans is stored once and named by several members, and `options: {"scan": "2"}` tells them
apart (WP-2243 Q12). `run.json` has the same shape, plus the plan, mode, 2θ limits and excluded
regions the run used. "Changed since this run" compares `series.json` with `run.json`. That
split is `project.json`'s own reasoning: the settings say what the next run will use, and the
record says what a past run used. A rerun writes `answer.new/` and renames it over `answer/`,
so a crash leaves the previous answer whole. `result.json` is the library's
`SeriesResult` as JSON, so Python reads it with `SeriesResult.model_validate_json`, with no GUI.

What an older rietx does: it opens the project and ignores the folder. Measured on this tree
with an unknown `series/` folder present, `Project.open` succeeds, and the single-pattern work
is unchanged. The older GUI shows no series, as today, and its save rewrites only
`project.json`. Two cases go the other way. A rietx meeting a `series.json` of a newer major
version opens the rest of the project and refuses the series, naming both versions. A
`result.json` written by another rietx that no longer validates keeps the list and reports the
answer unreadable, asking for a rerun. A rerun costs minutes and loses no input.

Versioning inside B: `series.json` carries its own `format_version`, starting at "1", as
`peaks.json` does, and the project format stays 1.7. The alternative is to bump the project
format to 1.8 as well. Nothing `Project.open` reads changes, and the peak list set the
precedent without a bump, so this proposal keeps 1.7. Cost of B: one more document with its own
version, and a module to load and save it (task 2). It can be undone by deleting the folder.

Under either option, WP-1317's annotations would be one more list in the series settings.
Whether they become a library field or stay in the GUI is WP-1317's own question, and this
format leaves it open. Neither option stores the curves (the ruling), the first pattern's
trial fit before a run (about 6 s to redo), or the Map's cache of read files.

**Practice.**

- GSAS-II 5.8.4 keeps one project file, the `.gpx`, a sequence of pickled tree items. A
  sequential run writes a "Sequential results" item into that same file (`GSASIIstrIO.py`
  lines 733 and 878). Per histogram it holds the varied values, their esds, the covariance
  matrix and the parameter dictionary (`GSASIIstrMain.py` lines 1107-1113), and each histogram
  carries its data and calculated curves in the same file. Checked (source). This is the
  nearest to A: one file with the series inside.
- FullProf's cyclic mode rewrites the `.pcr` after each pattern, appends to the `.sum` file,
  and writes a `.prf` of curves per pattern on request (`docs/practice.md` § Sequential
  refinement; inferred from manual excerpts). Results are separate files beside the input,
  nearest to B.
- TOPAS has no series mode. A series stores whatever the user's `out` statements write
  (`docs/practice.md`, inferred).
- Outside diffraction, a tool that keeps its own state in a project usually gives it a
  subfolder that other tools pass over: Jupyter's `.ipynb_checkpoints/`, an editor's
  `.vscode/`. Recall, not searched.
- rietx itself: `peaks.json` is a GUI-owned document beside `project.json` with its own version,
  and the library's history folder is the layout B reuses.

B departs from GSAS-II's single file because a rietx project is a folder by design.

**Recommendation.** Option B, with `series.json` versioned on its own from "1". Clear call.
The crux is whether an older rietx can still open a project's single-pattern work once a
series is saved in it. Under A it cannot (measured: a validation error). Under B it can
(measured: it opens). B also keeps `project.json` to settings, follows the peak list's
precedent, and stores the library's own history layout unchanged. A's one advantage is one
document for every setting, and no user sees that. Run through Yue's usual sequence: the
purpose favours B (old work stays open); rietx convention favours B (`peaks.json`); agents
read the answer equally under both; GSAS-II leans to A, and a rietx project is a folder;
practice outside diffraction favours B; the smallest build is a tie. The pick would flip if a
series should become a project's main content, a project with no single pattern of its own.
That is the joint-fit seam in `project.json`'s `patterns` list, and the layout question would
reopen there.

## Tasks

- [x] 1. The format, proposed with one written example, to Yue.
- [x] 2. Write and read it; the series staged and answered again after a reopen.
- [x] 3. Curves recomputed on demand for Pattern, and for the Map with a visible wait.
- [x] 4. A round trip on a Rietveld, a Le Bail and a Pawley series, each replayed curve against
  the fit's own.
- [x] 5. The manual's GUI chapter and the compatibility page.
- [x] Skill: none expected; re-check if the Python API gains a verb for it. Re-checked
  2026-12-19: it gained none.

## Acceptance

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_gui_series_store.py tests/test_gui_server.py tests/test_gui_series_trace.py tests/test_project.py
.venv/bin/python -m pytest tests/test_gui_series_browser.py   # local: CI runs no browser test
```

## Handover log

- **2026-12-19** — closed (a ghostshift runner, close-only batch, PR #2386). Every task had
  landed in PR #2317, which merged on 2026-12-17, and the maintainer had answered every
  question. The one line left was the skill re-check, and the Python API gained no verb for a
  saved series, so the skill needs no row. This close changes only the records. The narrative
  moved to the v1.15 record.

  *Done.* The skill line re-checked on `origin/main` at `46aab583f`. `series_store` is the
  GUI's own module: `rietx.gui` does not export it, nor does the top level, and no commit has
  touched it, `sequential.py`, `project.py` or `rietx/__init__.py` since #2317 merged. A
  Python user reads a saved answer with a verb that already existed,
  `SeriesResult.model_validate_json` on `series/answer/result.json`. Status set to ✅ and the
  `Priority:` line removed. The WP had no `### Inherited` section. WP-1317's `Priority:` line
  is re-rated, since its annotations now have the saved series to live in.

  *Next:* none here. A stored-format addition to `series.json`, such as WP-1317's annotations,
  bumps its `format_version` and goes to the maintainer.

- **2026-12-17** — Yue's rulings on the review page's questions 4 and 5, in PR #2317 (a
  ghostshift runner). The recompute's count is in the status bar now. The saved-series note
  sits above the Patterns list in short sentences.
  *Done.* `lib/statusbar.ts:recomputeWords` words the count as a running series does:
  "Recomputing fits (5/13)". `SeriesMap.svelte` hands it up through `onrecompute`, null once
  no fit is pending or the graph goes. `Frame.svelte` shows it in the run slot while no run
  is in flight, and the Map title keeps its own text. `series_store.StoredSeriesRefused`
  now carries one sentence saying why, about "it". `GuiSession._series_restore` puts it
  between "could not be read" and what was left open. A newer and an older version get their
  own words, and no format number is shown. The other new messages were rewritten in the
  same way: the label refusals, the reader-change refusal, `SERIES_FOREIGN`, the save
  failures and the replay failure. `gui/STYLE.md` takes both rules.
  *Measured* (arm64 macOS, worktree `.venv` `[dev]` plus playwright, load average about 75).
  vitest, full run: 1253 of 1259 passed. The six failures were in files this change does not
  touch (`App.test.ts`, `menus.test.ts`, `projectSwitch.test.ts`, `structure3d.test.ts`), five
  of them 5 s timeouts. Those files passed alone with a 30 s timeout (21 and 275 tests). After
  the last merge of main, the touched files' vitests passed (77). svelte-check 0 errors. ruff
  clean. vale 0 errors. Reader output unchanged. `test_gui_series_store.py`,
  `test_gui_series_trace.py`, `test_gui_dist.py` (`RIETX_STALE_DIST=skip`),
  `test_gui_manual.py` and `test_docs_consistency.py`: 108 passed, 7 skipped.
  `test_gui_series_browser.py` on a local, uncommitted dist build: 14 passed.
  *Settled here.* (1) The note has four sentences, one more than the brief's two or three.
  It must state four facts, and joining any two needs a second clause. (2) A missing or
  unreadable format version is worded as a damaged file. Its refusal still blocks writes,
  since Q2 is open. (3) The status-bar rule in `gui/STYLE.md` is widened, marked inferred,
  to any background work.
  *Rulings recorded.* Yue answered the two stored-format questions on 2026-12-17, relayed by
  the shift lead, in his words: "Q1: A Q2: A". `run.json` keeps its `first_fit` flag. An
  older build keeps refusing to write over a series of another major version. Both were
  already built that way, so no code changed.
  Next: close the WP once the PR merges (the skill line needs nothing, since the Python API
  gained no verb).
- **2026-12-17** — tasks 2-5, in PR #2317 (a ghostshift runner). A series staged in the GUI
  now survives closing its project. Opening the project brings back the patterns with their
  labels and coordinates, the walk's settings and the last run's answer. Each pattern's curves
  are recomputed from its saved history log, and on Rietveld, Le Bail and Pawley series the
  recomputed curve equals the fit's own exactly. An older rietx still opens such a project,
  because nothing in `project.json` changed. Two stored-format details went beyond the ruled
  proposal and wait on Yue (below).
  *Done.* `src/rietx/gui/series_store.py` writes and reads the `series/` folder as ruled
  (`SERIES_FORMAT_VERSION = "1"`): `series.json` on every series PUT, each member file copied
  once per distinct sha256 under its own name (numbered on a clash), the run's logs written
  into `answer.new/history` and swapped in as `answer/` once `run.json` (written last),
  `result.json` and `result.backward.json` are there. A crash mid-swap leaves `answer.old`,
  which the next read puts back. A file no document names is pruned. On open,
  `GuiSession._series_restore` registers the member files in place (`UploadStore.adopt`), checks
  each sha256, and checks the fingerprint on a member's first read
  (`SERIES_READER_CHANGED` on a mismatch). A saved run has no runner, so `_series_fit` replays
  each entry's kept node (`refine.replay`) against the file read with the run's own excluded
  regions, and `_series_tree` loads its log by ladder suffix. The Map replays for
  `series.MAP_REPLAY_SECONDS` (1 s) per answer, at least one fit, and counts the rest in the
  header's `pending`; the page asks again until none is and its title reads "Recomputing fits
  k of N…". `GET /api/series` gains `changed_since_run` (the staged list and walk against the
  run's, by `series.walk_key`, so it holds across a reopen; `None` with no run) and
  `saved_note` (why the saved series did not come back, or `None`). A series of another major
  version is left on disk and every write is refused with `SERIES_FOREIGN`. A label is
  refused where it cannot name its own log: '/', '\', NUL and Windows' `: * ? " < > |`, over
  200 bytes, a rung or walk suffix (`a.cold`), or a case-only twin. The manual's Series
  section, the project pages and the compatibility page say all this; `gui/CLAUDE.md`'s
  Series rule now names the folder.
  *Review.* `/code-review high --fix` found nine; all fixed in cc957b8ce (a second run start
  emptied the running series' logs before its 409; a File-menu move lost the saved series'
  paths; labels that collide as file names; a disk error failing the open; the pattern view
  raising on a fit that does not replay; the page overriding the server's "changed"; a log
  read outside its folder).
  *Measured* (arm64 macOS, worktree `.venv` `[dev]`, other runners active). Acceptance selection
  (`test_gui_series_store.py`, `test_gui_server.py`, `test_gui_series_trace.py`,
  `test_project.py`, `-n 4`): 293 passed. The new file: 15 tests (the round trip ×3 modes,
  the label refusal ×5). Every `tests/*_browser.py` with playwright installed and a local,
  uncommitted dist build: 221 passed, including the new
  `test_a_reopened_project_brings_back_its_series_and_redraws_its_fits`. vitest 1217 tests,
  1216 passed in the full run; the one failure (`App.test.ts`, the text pane's typed buffer,
  untouched here) passed alone. svelte-check 0 errors. Reader output unchanged.
  Fast suite (`-m "not slow"`, through the machine's serial queue, playwright not installed, load
  average about 60): 4 failed, 18663 passed, 571 skipped, 31 xfailed, 1 error. Two failures were
  this branch's and are fixed after it: a comment citing `series/series.json` as a path, and the GUI
  guide over its 50 000-character cap (main stood 11 under it, so the Series paragraph there is now
  three lines and the detail is in the project reference page); both checks then passed (95 passed,
  1 skipped with `test_gui_manual.py` and `test_docs_consistency.py`). The two `test_gui_dist.py`
  failures are the uncommitted dist, which `GUI_DIST_PUBLISH` leaves to main. The error is a manual
  build timing out at 300 s under that load. Not counted against a baseline, since none was taken.
  The added tests took 81 s in one xdist group under that load (the round trip 31 s for its three
  modes); they stay in the fast tier as this WP's acceptance.
  *Gotchas.* `GUI_DIST_PUBLISH` is on, so the dist is not committed; a browser check of this
  branch needs `npm --prefix gui run build` first. The browser tests need playwright in the venv,
  which also adds them to the fast suite's count.
  *Settled here (a reviewer could have gone the other way).* (1) A colon in a label is refused,
  so a time label "12:30" must be written "12-30"; the alternative was to allow it and fail the
  run on Windows. (2) One map answer replays for 1 s; shorter answers cost more full-map
  transfers (about 20 MB each at 200 patterns). (3) An empty list with the default walk writes
  no folder, so looking at the panel changes no project.
  *Questions for Yue* (stored-format details the proposal did not settle; each is built as
  described, and either answer is a small change). (Q1) `run.json` carries a `first_fit` flag,
  whether the walk's first pattern started from the First fit's models; dropped, a reopened
  answer could not say so. Keep it? (Q2) A `series.json` of another major version is never
  written over: the older build refuses to stage a new series in that project. The alternative
  lets a newly staged series replace it. Keep the refusal? *Visual, for a review page:* the
  Map title's "Recomputing fits k of N…" beside the pattern name, and the saved-series note as a
  warning line above the Patterns step's error line.
  *Fixed after a screenshot review.* A refused saved list left its readable answer loaded, so the Pattern graph drew
  the last run's fit; `_series_restore` now leaves the answer unread too, as with no series (tests in both series files).
  Next: Yue's answers to Q1 and Q2 and the two visual items; then close the WP (the skill line
  needs nothing, since the Python API gained no verb).
- **2026-12-17** — ruling. Yue chose option B on 2026-12-17, relayed by the shift lead, in his
  word: "B". A saved series lives in a `series/` folder in the project: `series.json` holds the
  members as `DataRef`s and the walk's settings, with its own `format_version` "1" as
  `peaks.json` has; `data/` holds the files byte for byte; `answer/` holds `run.json`,
  `result.json`, `result.backward.json` and the library's per-pattern history folder, replaced
  whole on each rerun. `project.json` stays at format 1.7. The lead's recommendation of B covers
  the four details as § The stored format, proposed (task 1) states them. Tasks 2-5 start
  from here (a ghostshift runner).
- **2026-12-16** — task 1, the format proposal, in PR #2307 (a ghostshift runner; docs only).
  A saved series can now be ruled on with numbers in hand. The proposal puts it in its own
  `series/` folder inside the project, with its own versioned document, beside the files the
  project already has. A key inside `project.json` would lock an older rietx out of the whole
  project, and that was measured. No code or schema changed.
  *Done.* § The stored format, proposed (task 1): the brief in Yue's decision order, an example
  of the stored form for options A and B, and what an older rietx does under each.
  *Measured* (arm64 macOS, worktree `.venv` `[dev]`; scripts in the runner's scratch folder,
  not committed). Three CuCr₂O₄ frames, default plan, both walks, 43 s: per-pattern history
  log 25 kB (72 kB for the cold first pattern), `SeriesResult` 82 kB for three, the reverse
  walk's 33 kB, pattern files 420 kB each. `Project.open` on this tree opens a project holding
  an unknown `series/` folder, and raises `ValidationError … series: Extra inputs are not
  permitted` on an unknown `series` key in `project.json`.
  *Details inside option B that Yue's answer also covers* (each is part of the stored format,
  so none was settled alone). (1) A member file keeps its own name in `series/data/`, numbered
  on a clash, one copy per distinct sha256; the alternative is naming files by their hash.
  (2) The reverse walk's history logs are kept, as the library writes them; the GUI reads only
  the reported walk's, so dropping them would save 25-72 kB a pattern. (3) A separate
  `run.json` records what the last run used, so "Changed since this run" is a field-by-field
  comparison; the alternative is a digest of the list stored with the answer. (4) The first
  pattern's trial fit before a run is not stored (about 6 s to redo).
  *Inherited from WP-1317 through the milestone:* its typed annotations wait on a saved
  series. Under either option they would be one more list in the series settings, and
  WP-1317's own question (library field or GUI only) stays open.
  *Question for Yue.* Should a saved series live in a `series/` folder in the project, with
  its own `series.json` versioned from "1" as the peak list is, the member files copied in,
  and the last run's answer in `series/answer/`, replaced whole by each rerun (option B)? An
  older rietx then opens the project and shows no series. Or as a `series` key in
  `project.json` (option A), which an older rietx refuses to open at all? Recommended: B.
  Next: on Yue's answer, task 2 (write and read the chosen form; the GUI's series run passes
  the library a history folder in place of in-memory trees), then tasks 3-5.
- **2026-12-16** — filed from WP-2243's session on Yue's ruling. No open WP owns it: WP-2243
  listed saving as a non-goal, and the milestone's record defers external annotations until it
  lands. Curves and sizes measured on the tree at `2e2ceb3a7`.
