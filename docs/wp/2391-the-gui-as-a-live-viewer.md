# WP-2391 — the GUI as a live viewer of what an agent is refining

Milestone: agent-access · Status: ✅ 2026-12-20 — a project, a run or a series watched in the ordinary window, its look and name ruled; PR #2381
Depends on: —

## Goal

`rietx gui --watch PROJECT` opens the ordinary window on a project another process is
refining. The graph, parameters, history, console and report follow each stage as it lands.
The window changes nothing in the project. `rietx gui --watch FOLDER` follows the newest run
recorded in a folder, and draws a series on the Series workflow's own graphs.

## Context

The maintainer, 2026-12-19: "One useful feature that I feel I could build in first is just to
have the GUI serve as what is currently done by rietx watch, i.e. have a mode where we disable
the refinement functionality and just have it as a live viewer for what agentic refinement is
doing in a project."

This is piece 1 of [agent-access](../milestones/agent-access.md) and its acceptance row 1.

Files: `src/rietx/gui/watching.py` (the session), `Project.open(read_only=True)`,
`gui/src/next/WatchBar.svelte` and the `watching` branches of `Frame.svelte`.

### What is on disk, and when

Measured on 2026-12-19 on the fluorapatite example (5753 points) and the 11-BM one (59 498).

- A stage's node is in `history.jsonl` when the stage ends. The same moment `live/<run>/`
  gains a snapshot. Between stages the run's `events.jsonl` is flushed five times a second.
- `Project.open` appended 143 bytes to the history each time. Two processes that write one
  project repeat node ids and lose steps, without a message.
- Reading the log again costs 5 to 7 ms at seven nodes. A read-only open costs 22 ms and
  124 ms, most of it the pattern. Recomputing a node's curve costs 130 ms and 104 ms.
- A fit's last node, recomputed, gives the fit's own Rwp, GoF, curve and esds, bit for bit. One
  intermediate stage gave 4.84 % where the stage had recorded 4.49 %, so the window shows the
  recorded statistics of every fitted step. The covariance is in the other process and no node keeps it. So the report has no correlations, and
  distances, volumes and fractions have no esd.

### Practice

Surveyed 2026-12-19. Sources are in [practice.md](../practice.md) § Watching a refinement
another process runs.

- **One writer, many readers.** HDF5 calls it SWMR and refuses a write from a reader.
- **Following stops when the person looks elsewhere, and one control brings it back.** Live
  Share, Grafana and Figma agree. New lines still arrive meanwhile.
- **A window that cannot edit says so once, in its frame.** Editors mark the title.

### The decisions

1. *The project on disk is the only channel.* The agent does nothing to be watched, so any
   script can be. A message between the processes would need the agent's help.
2. *The server refuses by exclusion.* Every route that is not a `GET` is refused unless
   `watching.LOOKING` lists it. A route added later is refused until someone decides.
3. *One writer, the agent.* Stop writes the request file `rietx watch` writes, into the run's
   own directory.
4. *The shown node and the live node are two facts.* The page's `head` is the shown node, so
   every panel re-reads as it does after a fit. History's head is the agent's.
5. *An answer is made from one read of the project.* The follower puts a new object in place at
   any moment, so each answering thread keeps the one it started with (`_one_read`).
6. *A report and its curve are recomputed from the node*, through `replay`. Nothing is asked of
   the agent, and an older node answers the same way.

### Answered by the maintainer, 2026-12-20

He answered the four questions on the review page with "Yes to all", taking each lean as it was put
to him:

1. **A series writes each pattern's values and curves beside its run record.** The cost he saw, on
   a chain of one-stage fits, the shortest there is:

   | | 5753 points | 59 498 points |
   |---|---|---|
   | Time per pattern | 7 ms, 1.6 % of the fit | 25 ms, 5.1 % of the fit |
   | Disk, 100 patterns | 17 MB | 10 MB |
   | Disk, 1000 patterns | 170 MB | 100 MB |

   The other choice was values without curves, which leaves Pattern and Map empty.
2. **A series inside a project records its values and no curves**, as his ruling of 2026-12-16
   (WP-2376, "save without curves") was read to cover this record too.
3. **The option is `--watch`**, for a project or a folder.
4. **The watching window's top bar is tinted and starts with an eye and the word Watching.**

Put to him on the same page and not corrected, so these are no rulings of his: a click on an older
step stops following and `Back to live` follows again; `Open a working copy` stays in the top bar;
a running series shows the pattern being fitted.

## Fences

- A fit with no project shows its name, its state and its last curve. It records no model, so the
  Parameters, History and Report tabs are absent. A joint fit records no curve.
- A batch has no view. The window shows its newest run ([agent-access](../milestones/agent-access.md)
  § Many patterns).
- Nothing here sets up or steers a series, and there is no note box.
- `rietx watch` is unchanged. Retiring it is the maintainer's decision.

## Tasks

- [x] `Project.open(read_only=True)`, and a log read while it is being written.
- [x] The watching session, its refusals and its verbs.
- [x] The page.
- [x] Browser tests with a second process; the manual; practice.
- [x] Review pictures and the open questions.
- [x] One shared run reader and no claim on the project, after WP-2397 and WP-2398.
- [x] A series on the Series graphs, a run with no view, and the drawn stage named.
- [x] The maintainer's eye on the screens, the option's name and the series files, then the close.

Follow-ons, not for this WP: a note from this window to the agent about a many-pattern run, a view
of a batch as a list, a curve in a joint fit's record, and a failed fit's message in its record.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_watching.py tests/test_gui_watching_series.py \
    tests/test_gui_watching_browser.py
```

## Handover log

### 2026-12-20 (2nd session) — the maintainer's answers recorded, main merged; closed (PR #2381)

The four open questions are answered, so the work package closes as built. A series keeps its
curves beside its run record, a series in a project keeps none, the option is `--watch`, and the
watching window keeps its tinted bar. An older rietx was shown to read a folder this branch wrote,
which until now was a claim with no test behind it.

*Done.*
- The answers are recorded above, in [agent-access](../milestones/agent-access.md) and in
  `gui/STYLE.md`. The PR body no longer says it waits.
- Merged `origin/main` at `a46b496b0`. Two conflicts, in `runs.py` and `viz/snapshot.py`, where
  WP-2397 had wrapped the same three renames in `_writer._once_closed`. This branch's
  `runs._replace` calls `_once_closed`, so the three places keep `_replace`. No judgement was needed.

*Measured.* rietx 1.14.0 from PyPI, in a scratch venv (macOS arm64, Python 3.12), read series run
folders this branch wrote:
- `runs.discover`, `liveness_of`, `tail_events` and `job_summary` gave the same answer with the
  series files present and with them deleted: 58 events, no bad line, state done.
- `rietx watch` 1.14.0 listed the run and served its events and snapshot. Its page drew the fit
  with no error other than its own missing `favicon.ico`, which it shows without these files too.
- On a series still running, its page drew pattern 3 of 4. Its stop button stopped it: the series
  returned 3 entries with `SEQUENTIAL_CANCELLED`, recorded as stopped by `rietx watch`.
- Its `prune` sized the run at 715 716 bytes, the folder's true size, kept it while young and
  removed it once aged.

Gates on the merged tree (macOS arm64, `[dev]` with playwright, the page built locally and left out
of the commits): every `tests/*browser*.py`, 316 passed; the GUI, runs, telemetry, series,
sequential, project, history and one-writer files, 3156 passed, 2 skipped, 3 xfailed; the docs,
manual, skill, rulebook, tutorial and audit files, 519 passed, 1 skipped; the manual's `-W` build;
vitest 1230; svelte-check 0 errors. CI's lint steps, run here: ruff, the tutorials' format, vale (0
errors), the skill and rulebook limits, the skill and audit deltas, code references and the
printout budget all pass.

**Next.** None in this work package. The follow-ons listed under Tasks wait for a case.

### 2026-12-20 — a series can be watched; the questions wait for the maintainer (PR #2381, a draft)

A person can now open one window on the folder an agent works in and see a series there: which file
is where in the order and at what axis value, each fit as it lands, the trends and the map. All of
it stays when the series ends, is stopped or crashes. Before this the window showed projects alone.

*Done.*
- The window reads runs through `gui/runreader.py`, the one reader, and opens a project somebody
  else holds. Its refusal and the "In use" message share a sentence.
- `viz/series_files.py`: what a series adds to its run's folder. The record held the last stage's
  curve and each fit's Rwp, and lacked every pattern's curve, values, axis value and file name.
  `RunRecorder.write_series` writes them behind the recorder's latch.
- `gui/watchedseries.py` answers the Series routes from those files, so the graphs are the ones an
  editing window has. `Series.svelte` takes `watch` and then only shows.
- The status bar names the drawn stage where it is not the one running: "cell (3/5), showing stage
  2". A run counts a stage as it starts, and its curve lands as it ends.
- A menu with no tick keeps no column for one, and a browser test holds both bars to one baseline.
- `refine_sequential(telemetry=False)` left a run folder for each pattern. It now leaves none. This
  was older than the WP.
- `project.excluded_regions = [...]`, and the same for the project's other settings, raises and
  names the way (left open in WP-2398). `project.doc.excluded_regions = ...` still reaches the saved
  settings and not the pattern in hand: only `set_excluded_regions` does both.

*Measured* (macOS arm64, `[dev]` with playwright, a loaded machine), on a chain of one-stage fits,
the shortest there is: the files cost 7 ms a pattern at 5753 points, 1.6 % of the fit, and 25 ms at
59 498 points, 5.1 %. They take 168 kB and 99 kB a pattern, so a hundred patterns take 10 to 17 MB
and a thousand 100 to 170 MB, against the 1 GiB at which old runs are removed.

The full browser set passes, 190 tests; vitest 1230; svelte-check, ruff and vale have no error.
CI's run of the fast selection found one fault of the window's own on Linux: a project removed
and made again within a second kept the older one's shown step. `WatchSession._gone` ends that.

*Gotchas.*
- A stopped series returns, so its run is recorded as done. The window reads
  `SEQUENTIAL_CANCELLED` and calls it stopped.
- The Map reads a decimated row along the line through its kept channels, where the editing window
  averages every channel of a cell.

**Next.** The maintainer answers the questions on the review page: the option's name, the tint, and
the files a series adds. Then close this WP.

### 2026-12-19 — built; the screens wait for the maintainer (PR #2381, a draft)

A person can now open the GUI on a project an agent is refining and see each step arrive in the
same panels they use themselves. They can look back at an earlier step, stop the fit, or open a
copy to try something. The project holds nothing the agent did not write. Until now any look
through Python or the GUI added a line to the project's history, and an ordinary window on a
fitted project drew no fitted curve.

*Done.*
- `Project.open(read_only=True)`, `rietx gui --watch PROJECT`, `gui/watching.py:WatchSession`.
- The page: `WatchBar.svelte`, `watch.ts`, and the `watching` branches of `Frame.svelte`.
  `busy` covers watching, so every gate on an edit closes. What only reads waits on `running`.
- `guides/watch.md`, `reference/cli.md`, `gui-power.md`, the skill's `watching.md`, `STYLE.md`,
  `practice.md`.
- Merged with main twice, the second time at `8b088c85d` (WP-2386 to 2390). `Frame.svelte` was
  the one real conflict, in seven places. `Show` takes a maximised panel down, as `Compare` does. The status
  bar's line after a run says "Last fit finished", its Rwp and its time, because a record on disk
  holds no shifts and no Rwp from before the run.
- A script that attaches to a watching window (WP-2390) reads it. Its `propose` is refused, and
  the message says the process refining the project is the one writer.

*Review.* A fresh Opus reader read the diff, in place of `/code-review`. It found nine faults and
all nine are fixed. The four a person would have met:
- A step landing while the shown one was recomputed could leave the report empty for good.
- The window kept to an older run once a project held more than 500.
- Only the newest run was told, so short fits in a row left gaps in the Console.
- New settings saved by the agent did not reach the page until the next step.

A second fresh Opus reader read the whole diff with both merges. It found no route that writes to
the project, and nine more faults. All nine are fixed. The Console time and the last have no test:
- A model the agent had edited since its fit was drawn as "Last fit". It is now "Current values" (the word ruled by Yue, 2026-12-22, WP-2406).
- A step's Rwp moved when the agent changed the excluded regions, and an intermediate step's
  differed from its own History row. Both now show the recorded number, and the graph says
  "fitted over other channels" as an ordinary window does.
- With two scripts fitting at once, the window followed the newer run and lost Stop for the older.
- `Open a working copy` failed for good on a project whose writer died in the middle of a line.
  `server.scratch_copy` leaves that half line out of the copy, for `rietx watch` too.
- The Console stamped an old run with the present time.
- A history file cut short and put back told its edits twice.
- A reader's probe could cost a starting run its lock (`runs.py`, older than this WP). The
  recorder now asks five times, 2 ms apart.
- In an ordinary window a refused undo turned the running stage's name red.

Not fixed, and older than this WP: after a death in mid-line the project itself opens for nobody
who writes until that line is removed. The watching window and a working copy read it.

A third reader took the core files. It found no fault in an ordinary fit, and six points, all real:
- *A record and its newline were two writes* past 8 kB, so a copy or a death between them left a
  log whose next step ran on from the last. `append_record` now makes one write, and
  `scratch_copy` adds a missing newline.
- *Windows refuses to replace a file a reader has open.* A watcher's read could make the agent's
  `Project.save` raise, or end its recording. `runs._replace` retries for half a second, for
  `project.json`, `status.json`, `snapshot.json`, a stop request, the peak list and the series
  documents. Tested on macOS with a played refusal. It has not been run on Windows.
- `Project.open(read_only=True).refinement.fit(...)` ran, and recorded under the working
  directory. It and `run_stage` now raise as the project's own verbs do, and name the copy to take.
- `replay`'s dropped-tie warning named rietx's line. It names the caller's again.
- The route-table test opened the real file manager, and twelve allowed routes answered it with an
  error. Three now answer. The other nine are listed with their reason: eight need a run or an
  upload this window refuses to start, and Stop has its own test, that it writes one file.
- The one-read test checked no report and landed no step. It now compares four whole answers.

*Names.* Everything drawn from an older step is called by its number: the Pattern graph's title,
key and readout, and the Background, Structure and Peaks titles.
The Background graph's chips read "Held terms" there, for "Hold at last fit". The status bar then says
"Newest fit finished", since it is about the other process's last run.

*Measured* (macOS arm64, `[dev]` with playwright):
- vitest 1192 passed, svelte-check clean. Ruff, vale and the `-W` manual build are clean.
- On the final merge: every `tests/test_gui_*browser.py`, the server, attach, manual, skill,
  portability and audit tests. 821 passed and 1 failed, a size budget of the skill, since met.
- After the second review: those files with the history, project, run and telemetry tests, 933
  passed and 1 skipped. Vitest, svelte-check and ruff are clean again.
- After the third, the fast selection: 19156 passed, 564 skipped, 31 xfailed and 1 failed, in
  21.5 min. The failure was real: the Background graph still said "Hold at last fit" beside an
  older step. It passes since, and the GUI browser set was run again on that tree.
- Row 244 of `test_gui_inventory_browser.py`'s `keys` section failed once on the merge before,
  passed alone, and passed in this run. WP-2389 records it as older.
- One vitest case, "the range measured by its effect", hit its 5 s limit once in a
  loaded run. It passes in 0.4 s on a quiet machine. The test and its module are main's, unchanged.
- Fast selection, before the second merge: 19126 passed, 564 skipped, 31 xfailed and 1 failed, in
  14.5 min. The failure asked for this entry. Of the new test cases, nine came after it, eight of them with the second review.
  No slow suite ran, since no number a fit gives is meant to move.

*Declined.* A run begun in the half second before the first look at a project with no runs is
told only if it is the newest.

*Gotchas.*
- Two tabs on one `--watch` server share the shown step. Two servers are independent.
- The GUI's browser tests run in no CI job.

*Open, for a later work package.* A failed fit's message is in no record, so the window says
"Last fit failed" and no more. `runs.RunStatus` is where it would go.

**Next.** The maintainer answers the questions on the review page: the option's name, the tint,
staying on an older step, Stop, and the working copy. Then close this WP and write the record
in the release in flight.
