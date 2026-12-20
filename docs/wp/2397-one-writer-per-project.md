# WP-2397 — one writer per project

Milestone: agent-access · Status: 🔄 2026-12-20 — built and tested; the draft PR waits for the maintainer's eye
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

### Settled for the maintainer to see

Each of these is settled by Claude under the ground named.

- **`Project.open` always opens, and the first write raises.** The maintainer's to confirm: it
  is question 1 of the review page. Ground: every editor surveyed lets a reader read, and every
  library surveyed returns an error on the write.
- **A script holds a project only during a fit.** An idle notebook would otherwise shut a window
  out for a day. Emacs takes its lock at the first change, and SQLite for a transaction.
- **A script cannot take over.** The person at the window does not see it coming. The message
  sends the script to `attach()` and a copy (rule 1: "Everyone else watches or offers").
- **No take-over while a fit runs there.** It would lose the fit.
- **Another computer's claim is never cleared unasked.** No program in the survey does it.
- **A torn last line is repaired at the next write, never at the read.** So opening a project
  changes nothing, and the cut bytes are on disk before the log is shortened.
- **`head` is recorded only when it moves.** `Project.open` used to append a line naming the step
  the log already ended on. The format is unchanged and old logs read as before.

## Non-goals

- Merging two writers' steps as branches. A refusal that names the other side is enough for now.
- Repairing logs that already hold one id twice. Filing it waits for somebody who has one.
- Writing across computers at once. No surveyed program solves it.
- The agent panel and `propose` (WP-2398), and the live viewer (WP-2391, PR #2381).

## Tasks

- [x] Reproduce the loss in each pairing
- [x] Survey, into `docs/practice.md`
- [x] The length check, the claim, and the repair of a torn last line
- [ ] The window: the dialog, "In use" in the recent list, "Not saving" in the status bar
- [ ] Tests with a real second process (`tests/test_one_writer.py`, `tests/test_gui_in_use_browser.py`)
- [ ] The manual, the help text, the audit rows, the skill row
- [ ] Measure the cost on one short fit
- [ ] A trial with a coding agent and a person's clicks

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_one_writer.py tests/test_gui_in_use_browser.py tests/test_history.py tests/test_project.py tests/test_gui_server.py
```

## Handover log
