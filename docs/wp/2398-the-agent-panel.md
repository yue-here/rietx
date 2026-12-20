# WP-2398 — the agent panel

Milestone: agent-access · Status: 🔄 2026-12-20 — the server and Python side built, the page next
Depends on: 2392; 2397 soft (one writer per project merges first)

## Goal

A person and their agent work from one list in the window's right panel. It shows the person's
notes, the agent's proposals and each side's work in time order. The person accepts, declines and
writes notes there. The agent's fit is drawn as it runs in its copy.

## Context

Ruled on 2026-12-19, in the maintainer's words, in
[agent-access](../milestones/agent-access.md) § The panel, § What a prototype changed and
§ Settled by Claude. That record is the design and this file does not repeat it. It builds on
[2390](2390-an-agent-offers-its-work-to-an-open-window.md) (`attach`, `copy_project`, `propose`)
and [2392](2392-approval-and-auto-modes.md) (the two modes). A throwaway prototype is on branch
`mvp-agent-panel`. It never merges, and no commit is taken from it.

| Piece | Where |
|---|---|
| notes, answers, the wait, the agent's state and rows | `src/rietx/gui/agent.py:AgentDesk`, `GuiSession.agent_note`, `.agent_wait`, `.agent_working`, `.agent_no_proposal` |
| the history as turns | `src/rietx/gui/agent.py:turns`, in `GET /api/history` |
| the fit in a copy | `src/rietx/gui/runreader.py:RunReader`, `GuiSession.agent_copies`, `.agent_live`, `.agent_stop` |
| what an agent calls | `src/rietx/gui/attached.py` |
| who made a step, and which call | `RefinementTree._marks`, `RefinementTree._one_call` |

### How it works

- **Marks.** Every verb reaches the project through `GuiSession._need_project`, which sets
  `RefinementTree._marks`. Each step the window commits then carries `made_by: person`. The steps of
  one `fit` or `run_stage` carry `call`, the id of the first of them, written by the library. Both
  are `notes` keys. `notes` is left out of the comparison that finds a copy's steps in the
  person's history.
- **Order.** A step's time is kept to the second, so a note records how many steps there were when
  it was written, and takes its place by that.
- **Settings.** A proposal names the settings it offers. The step's notes hold both values. A move
  in the history that takes a proposal applies its values. A move that leaves it puts the person's
  back, unless they have changed the setting since. So Go back, ⌘Z and Make current all agree.
- **The agent's fit.** The window makes one private temporary folder, and `copy_project()` puts
  the copy there. The window reads the record each fit writes, in that folder alone.

### The run reader and WP-2391

`RunReader.look()` is the part of WP-2391's `WatchSession._look_at_runs` that does not depend on
that class. That branch (PR #2381, on hold) can build one over its project's `live` folder in
place of `_runs`, `_open` and `_look_at_runs`. Two behaviours differ. It re-reads a run until it has
ended once, where that class also re-reads the run it shows. Its first look answers with every run
in the folder, where that class tells of the newest. `_tell`, which reads the event log, stays there.

### Settled by Claude

| Call | Grounds | The alternative |
|---|---|---|
| `propose` names the settings it offers, in `settings=[...]` | the ruling refuses a difference that is not offered, so offering has to be said; Rule 4, *A new API*, has the refusal name the argument | offer every difference |
| copies sit in a temporary folder made by this window | a copy was in the temporary folder before, which the system empties; nothing of ours deletes an agent's work | the state directory, which would need a rule for deleting them |
| a restarted window does not follow the copies of the one before | the agent attaches again, and an old copy can still be proposed | keep the folder between windows |
| a wait lasts at most 120 s a call, 100 by default | the ruling; a coding agent's shell ends a command at about two minutes | a wait that repeats by itself |
| a person's move off a current proposal is told to the agent as `went_back`, whichever control made it | WP-2392 already records it so | tell it only for Go back |
| the window marks a step when a verb reaches the project | one place, so a new verb cannot forget it | a mark in each verb |

## Non-goals

The explorer, the Claude Desktop extension, a key on the routes, series and batch, and anything
that shows the agent's replies (rule 5).

## Tasks

- [x] Titles, marks, turns, settings in a proposal, notes, answers, the wait, the rows
- [x] The run reader, the agent's fit and Stop, server side
- [ ] The page: the Agent tab, its rows and note box, Accept, Decline and Compare in it
- [ ] The proposal's curve in a colour with its difference, the agent's live curve, the zoom to where
      the fits differ most
- [ ] The skill and the manual, the survey in `docs/practice.md` where it adds something
- [ ] A trial with a real agent, and the questions for the maintainer

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_agent_panel.py tests/test_gui_agent_modes.py tests/test_gui_attach.py tests/test_gui_agent_browser.py
```

## Handover log

- **2026-12-20 (handoff)** — branch `wp2398-the-agent-panel`, no PR yet. The window's server and the
  Python calls for the panel are built, and the page is not. An agent can now title its proposal, offer
  a changed range, exclusion or mode with it, say what it is doing, and wait for the person's notes and
  answers. Nothing of that shows in the window yet, whose top bar still has the notice of WP-2392.

  *Done.* Tasks 1 and 2. `gui/src` is untouched. The manual's Power page has the calls and routes.

  *Measured.* `[dev]` venv with playwright, macOS arm64, under load from other sessions. The GUI server,
  attach, agent, manual, docs, project, sequential, runs, telemetry, audit and history files, fast
  selection: 1052 passed, 2 skipped, 1 failed. The failure pinned a step's notes exactly and the new
  marks joined them. It is updated and passes. **The whole fast selection has not run**: other
  sessions held the machine. `tests/test_gui_agent_browser.py`
  passes on today's page with the required title added. The other browser files were not run.

  *Gotchas.* `Proposal.settings` was `settings_differ`. A step's `label` is the reason alone now. Every
  fit in a project writes one more note, `call`, so a test that pins `notes` whole sees it. A wait
  whose caller was killed leaves its notes unread. The end of an agent's fit becomes a row only when
  the page asks `GET /api/agent/live`, so the page polls it while an agent is attached. A window
  served on a project that Python holds in the same process marks that Python's steps as the person's.

  *Next.* The page, tasks 3 and 4, then the skill, the trial and the questions on names.

- **2026-12-20** — created. WP-2390's follow-on rows name this work and no open WP owned it.
