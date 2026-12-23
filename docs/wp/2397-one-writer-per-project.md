# WP-2397 — one writer per project

Milestone: agent-access · Status: ✅ 2026-12-20 — a second writer is refused before any work, and opening writes nothing; PR #2411
Depends on: —

## Goal

A project says who is writing it. A second window or script is told so in plain words before it
does any work, and no step is ever lost without a message.

## Context

Row C of [WP-2390](2390-an-agent-offers-its-work-to-an-open-window.md) § Follow-ons, and rule 1
of [agent-access](../milestones/agent-access.md): "Two processes that write one `.rex` lose a
step without a message. Everyone else watches or offers." The maintainer, 2026-12-19, opened
the milestone with "Can we also begin work on the agent-GUI interface?". Its acceptance row 4
asks that no step of either side is lost.

### The loss, measured

On `6b265c676`, macOS arm64, with real processes on a shipped example.

| Pairing | Steps written | Steps after a reload | Said |
|---|---|---|---|
| window and window, two edits each | 5 | 3 | nothing |
| window (2 edits) and script (edit, then fit) | 10 | 8 | nothing |
| script and script, each an edit and a fit | 15 | 8 | nothing |
| two tabs of one window | 4 | 4 | nothing to say: both tabs show one session |

Each process numbered its next step by its own count, so the log held one id twice and a reload
kept the later line. In the third row a whole fit went. `project.json` was lost the same way: one
script set 20-90°, the other 30-80°, and the last save stood alone.

After the build the same probe gives 3, 3, 8 and 4 steps, each once, and every refused write
raised before it did anything.

### The survey

[practice.md § A second writer](../practice.md#a-second-writer).

### The design

Two layers, because neither covers the other's cases.

1. **The log's length, checked at each append** (`history/store.py:LogEnd`). A
   `RefinementTree` remembers where the log ended when it last read or wrote it. An append to a
   log of another length raises. It needs no lock and no claim, so it holds on Windows, in a
   browser's Python, in a synced folder, and against an older rietx. `Project.save` does the
   same with the bytes of `project.json`. The step reaches the disk before the tree in memory.
2. **A claim, taken before the work** (`_writer.py`, the file `writer.lock` in the project's
   folder). It names the program, the computer, the person and the time. A window holds one while
   the project is open. `fit` and `run_stage` hold one while they run. A single edit takes none
   and asks whether another program has one.

Whether a claim still stands follows `runs.liveness_of`: the flock'd file first, then the process
id. Time never decides, so a laptop that slept keeps what it held.

| Case | What happens |
|---|---|
| The writer crashed or was killed | the kernel dropped its lock; the next writer replaces the claim without a word |
| The Mac slept | the process is still there, so the claim stands |
| A fit, and a program that ignores claims writes meanwhile | the next stage's write raises, so the fit returns nothing; the stages already written stay |
| Synced or shared folder | the lock and the process id mean nothing here; the claim is respected, the message says how to remove it, and a window offers Take over |
| Windows | no flock, so a process that is gone is cleared by its id; one whose id is in use is "cannot tell", with the way out, because ids are used again |
| A browser's Python | no flock and one process id for everything; a claim with our own id that this process did not make is stale |
| `--scratch`, `copy_project()`, a copy made by hand | free: the claim names the folder it was made in |
| `rietx watch`, with or without `--read-only` | writes nothing into the project and takes no claim |
| A script that only reads | `Project.open` writes nothing now, and never raises for this |

### Answered by the maintainer, 2026-12-20

- **`Project.open` always opens and says nothing, and the first write raises.** He was shown this as
  the lead's lean and a warning at the open as the blind checker's pick, and answered: "your lean
  sounds reasonable. did we check the practice on this?" Practice: every editor surveyed lets a
  reader read. SQLite and git refuse at the write. HDF5 refuses at the open, and it refuses a reader
  too while a writer has the file, so it is the precedent for the option not taken, raising at
  the open. No library surveyed warns at the open.

Put to him the same day and not corrected, so these are no rulings of his: the name
`ProjectInUseError`; "Go to that window" as the main button; the words "In use" and "Not saving".

### Settled by Claude

Each is settled under the ground named. The `decision-check` agent saw the options without the
picks and agreed on all of these.

- **A script holds a project only during a fit.** An idle notebook would otherwise shut a window
  out for a day. Emacs takes its lock at the first change, and SQLite for a transaction.
- **A script cannot take over.** The person at the window does not see it coming. The message
  sends the script to `attach()` and a copy (rule 1: "Everyone else watches or offers").
- **No take-over while a fit runs there.** It would lose the fit.
- **Another computer's claim is never cleared unasked.** No program in the survey does it.
- **A torn last line is repaired at the next write, never at the read.** So opening a project
  changes nothing, and the cut bytes are on disk before the log is shortened.
- **A bare `rietx gui` asks too** when another window has the last project. The likeliest cause is a
  window left behind by a closed tab. VS Code brings the open window forward.
- **`head` is recorded only when it moves.** `Project.open` used to append a line naming the step
  the log already ended on. The format is unchanged and old logs read as before.

## Non-goals

- Merging two writers' steps as branches. A refusal that names the other side is enough for now.
- Reporting logs that already hold one id twice. It is WP-2407.
- Stopping the other program's fit from the dialog. Go to that window has its Stop.
- Writing across computers at once. No surveyed program solves it.
- The agent panel and `propose` (WP-2398), and the live viewer (WP-2391, PR #2381).

## Tasks

- [x] Reproduce the loss in each pairing
- [x] Survey, into `docs/practice.md`
- [x] The length check, the claim, and the repair of a torn last line
- [x] The window: the dialog, "In use" in the recent list, "Not saving" in the status bar
- [x] Tests with a real second process (`tests/test_one_writer.py`, `tests/test_gui_in_use_browser.py`)
- [x] The manual, the help text, the audit rows, the skill row
- [x] Measure the cost on one short fit
- [x] A trial with a coding agent and a person's clicks

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_one_writer.py tests/test_gui_in_use_browser.py tests/test_history.py tests/test_project.py tests/test_gui_server.py
```

## Handover log

- **2026-12-20 (post-close, Windows; PR #2441)** — a correction to this WP's own record, so the WP
  stays closed. Three tests that pass on Linux failed on Windows. One was a real defect: on Windows a
  program reading a run's files, such as the window's agent panel, could make the fit's recorder stop
  recording for the rest of the run, so the live view of an agent's fit froze. That is fixed. The
  other two were tests written for POSIX. On Windows a window still offers Take over while a script
  fits the project, as § The design's Windows row says, so clicking it stops that fit.

  *Done.* Windows refuses to rename a file over one another process has open, and the recorder gave
  up at the first refusal. The run's status, its snapshot, the stop request and the theme's
  `settings.json` now rename through `_writer._once_closed`, as the claim did already. These are the
  files another process polls. The other renames in the package are left alone: `project.json` is read
  once at open and at save, and the window's own stores are read only by the window. The test helper
  `Other` reports the interpreter's process id, since a venv's `python.exe` on Windows is a launcher
  whose child is the interpreter, and it waits for that child to die after a kill. The take-over test
  now asserts per platform and is renamed
  `test_a_window_offers_take_over_only_where_no_fit_is_known_to_run`. `docs/practice.md` § A second
  writer has the Windows note.

  *Measured* (Windows 11, Python 3.12, `[dev]` venv, scripts in the runner's scratch folder). With a
  reader polling as fast as it could, 153 of 244 renames tried once failed with "access denied", and
  0 of 136 failed when tried 20 times 10 ms apart. The child's `os.getpid()` differed from the parent's
  `Popen.pid` and named the launcher as its parent. Killing the launcher ended the interpreter. The new
  test `test_a_viewer_reading_a_file_does_not_stop_its_writer` failed on Windows before the fix with
  the same `PermissionError`. The fast suite on the final tree, run alone
  through the machine's suite lock at `-n 8`, gave 19,085 passed, 616 skipped, 31 xfailed and 1 failed
  in about 15 minutes. The failure was `test_gui_agent_modes.py::test_a_script_is_refused_the_persons_routes_and_a_page_is_not[route3]`,
  a connection the server aborted under load (WinError 10053). It passed 3 times of 3 alone and touches
  no file this entry changed. The two tests new by name cost 2.2 s together (`tests.added_test_times`).

  *Settled by Claude*, each checked by a `decision-check` agent that agreed. The checker read the
  branch's diff while checking premises, so it was not fully blind. (1) The Take over on Windows is the
  documented behaviour, not a defect, under § The design's Windows row. Treating a live process id as
  "running" instead would hide Take over from a person whose claim was left by a dead program whose id
  Windows had reused, and they would wait for a program that never finishes. Making Windows exact
  needs an OS lock there (`msvcrt.locking`), which WP-1439 fenced as a feature of its own. (2) The
  retry goes through `_once_closed` unchanged rather than through a new helper, so PR #2381's change
  to its retries reaches all five files. (3) This entry, not a reopened status or a new WP.

  *Review.* `/code-review high` found two things. The killed launcher's interpreter dies a moment after
  the launcher, so `Other.kill` now waits for it. It also asked that a window refuse Take over while a
  script's live claim stands on Windows. That was declined, for the reason in (1).

  *Not done here.* The window's "in use" dialog says "A refinement is running there" only for another
  window's claim (`gui/src/next/inuse.ts`). On Windows it therefore does not tell a person that Take
  over stops a script's fit. The GUI's source was out of this PR's scope.

### 2026-12-20 — the claim, the length check, the window, two trials; draft PR #2411

Two rietx programs that write one project no longer lose each other's steps. A window, a script or
an agent that comes second is told who has the project and since when, before it does any work, and
can read it, work in a copy or, from a window, take over. A crash never locks anybody out. What it
costs is that a script which fits while a window has the same project open now stops with an error,
where it used to lose steps without one. That choice is the maintainer's to confirm.

*Done.* The two layers of § The design, the repair of a torn last line, the window's dialog and
marks, the manual, `docs/practice.md` § A second writer.

*Measured* (macOS arm64, Python 3.12, a busy laptop). The pairings are in § The loss, measured.
Taking and letting go of a claim costs 0.55 ms a fit, and the check costs 0.15 ms a step, against
17.7 ms, the budget for the shortest fit.

*Checked* on the tree merged with the Pawley switch and the space-group dialog (#2408, #2405), in the
`[dev]` venv, macOS arm64, Python 3.12. The 67 targeted files, the 25 GUI and watch browser files
among them, gave 1,975 passed, 3 skipped and 1 failed. vitest passed 1,217, svelte-check found no
error, ruff is clean and vale has no error. **The fast suite was left to CI on #2411**: the machine's
suite lock never came free. CI runs only `lint` on a draft, so the suite starts when #2411 is marked
ready, and nobody may merge before it is green. Its last local run, on an earlier tree, gave 19,250
passed and 3 failed, all three fixed since. The failure in the targeted files is
`test_new_project_asks_for_the_pattern_once_in_one_box`, and it is older than this WP: with the page's
CPU slowed four times, the click on the pattern box opens no file chooser in 3 of 12 tries here and 6 of
12 on main. A person on a slow machine would click twice. The phase's method switch on the new title
line was clicked in three windows. One that lost its project asks again and writes nothing. The one
that holds it writes one step. A scratch copy opened while a script fits (what `rietx watch` opens)
switches, and the original keeps its log.

*The trials.* An Opus agent with the skill, told only "get a good Rietveld fit in that project",
worked against the built window on the fluorapatite example. It read the claim file, found
`attach`, worked in a copy and proposed. Told next to write straight in, with the browser tab closed,
it met the refusal at its first fit and went on from the message alone. Real clicks then accepted
its step, took the project over in a second window, refined there, and took it back. 18 steps, each
once. What broke, all fixed here:

- the message did not say that a closed tab leaves the project open, nor show `propose`;
- `checkout` of an old step is refused while "reading still works", so the message and the docstring
  now name `history[node].state`;
- a Refine in a window that lost its project was refused in the Console alone; the dialog comes back;
- Take over was missing from that dialog when a fit had been running at the moment of the loss;
- a bare `rietx gui` showed the start screen with no word.

Not fixed, and not this WP's: `print(result)` after `run_stage` loses the σ source and the plan line
that `fit` gives, and `report.unmatched` listed 13 `unmatched_calc` rows on strong real peaks of a
good one-phase fit.

*Review.* `/code-review high` found fourteen things, and thirteen were fixed in `536071807`. The
fourteenth was this entry. Three touch `gui/attached.py`, which WP-2398 is also editing: `attach`
passes over a window whose project was taken, and `copy_project` leaves the claim out.

*Generality* (the `generality-review` agent, shortened to its verdicts). `HISTORY_LAST_LINE_SKIPPED`:
weak, because an incomplete copy leaves the same tail and more than one record may be missing; the
message, help and row now say so. Its suggestion: holds. `NOT_WALKED["_writer.py"]`: holds. Whether a
claim stands: failed where only a process id can be asked, because ids are used again; such a claim is
now "cannot tell", with the way out. The length check and the torn-line rule: hold; "holds in every
folder" was narrowed, and the survey's sentence on SQLite and RocksDB corrected.

*Gotchas.* A new writer of `history.jsonl` goes through `RefinementTree._append`. A probe that commits
trial steps runs inside `fraction_profile.head_restored`, which holds the project. `build.py` of the
GUI dist needs the venv's python first on `PATH`.

*Next.* WP-2398 merges after this.

- **2026-12-20 (close)** — the maintainer answered question 1 (§ Answered by the maintainer), and the
  WP closes. One claim was wrong and is corrected here and in `docs/practice.md`: HDF5 refuses at the
  open, not at the write, and its file-locking page says that "no other process can open" a file
  that is open for ordinary writing. Logs that already hold one number twice went to WP-2407, since
  WP-2390 closed meanwhile. The release notes are staged as `2411.code-to-check.md` and
  `2411.new.md`. On the tree merged with main again,
  the 67 targeted files gave 1,975 passed, 3 skipped and 1 failed (`[dev]` venv, macOS arm64,
  Python 3.12). The failure was `tests/silence.py` writing a file without `newline=`, which a check new
  on main refuses, and it is fixed. vitest passed 1,217. The fast suite runs in CI from here, now
  that #2411 is marked ready.

- **2026-12-22 (after the close): a take-over could be lost.** `test_take_over_and_take_back` failed
  at times on "Not saving" staying. The label was right: the server had answered the take-over with
  a 200 and lost the project again 2 ms later. A window looked at the claim and wrote in two steps,
  and a take-over could land between them. The loser then wrote its claim back over the new one
  (`_writer.check` read the file twice), or saved settings the winner had already read, which stopped
  the winner as "changed". Two servers passing one project back and forth, without a browser: 1 bad
  take-over in 548, and 306 in 683 with the loser saving settings meanwhile. After the fix, 0 in 964.
  The look and the write are now one turn (`_writer.turn`, a lock on the project's folder), which the
  claim, `Project.save` and `RefinementTree._append` share. Windows has no lock for a folder, so there
  only the double read is closed. One page defect hid it: the late answer to Take over closed the newer
  question saying the project was lost again (`Frame.svelte:open`).
