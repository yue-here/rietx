# WP-2391 — the GUI as a live viewer of what an agent is refining

Milestone: gui-overhaul · Status: 🔄 2026-12-19 — built; the screens and the option's name wait for the maintainer
Depends on: —; 2390 soft (the agent-access record this moves to)

## Goal

`rietx gui --watch PROJECT` opens the ordinary window on a project another process is
refining. The graph, parameters, history, console and report follow each stage as it lands.
The window changes nothing in the project.

## Context

The maintainer, 2026-12-19: "One useful feature that I feel I could build in first is just to
have the GUI serve as what is currently done by rietx watch, i.e. have a mode where we disable
the refinement functionality and just have it as a live viewer for what agentic refinement is
doing in a project."

This is the first piece of the agent-access milestone. Its record is on the branch of WP-2390
(pull request #2376) and was not on main when this file was written. So the file sits under
gui-overhaul, and it moves there when that record merges.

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
- A recomputed node gives the fit's own Rwp, GoF, curve and esds, bit for bit. The covariance
  is in the other process and no node keeps it. So the report has no correlations, and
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

## Fences

- A fit with no project is not shown. It records a curve and statistics and no model, so the
  Parameters, History and Report tabs would be empty. `rietx watch` shows it.
- `rietx watch` is unchanged. Retiring it is the maintainer's decision.
- A series is not shown. Its patterns are in no project's history.

## Tasks

- [x] `Project.open(read_only=True)`, and a log read while it is being written.
- [x] The watching session, its refusals and its verbs.
- [x] The page.
- [x] Browser tests with a second process; the manual; practice.
- [x] Review pictures and the open questions.
- [ ] The maintainer's eye on the screens and the option's name, then the close.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_watching.py tests/test_gui_watching_browser.py
```

## Handover log
