# WP-2392 — the person chooses whether an agent's proposal waits for them

Milestone: agent-access · Status: 🔄 2026-12-19 — the design is settled and being built; the screens wait for the maintainer
Depends on: 2391 soft (the viewer draws the same top bar, and has no proposal to answer)

## Goal

The person sets, in the window, whether an agent's proposal waits for them or becomes their fit
at once. The window says when a proposal lands, what it changed, and how to answer it or go back.
The agent reads the mode and is told what became of its proposal. It cannot set the mode.

## Context

The maintainer, 2026-12-19: "I think there should be the option of the branch or directly. My
inspiration on this would be current coding agents which have auto mode versus approval mode."
Rule 3 of [agent-access](../milestones/agent-access.md) is the reading of it. This WP builds on
[2390](2390-an-agent-offers-its-work-to-an-open-window.md), whose `propose` adds a branch and
whose page says nothing when one lands. It builds the notice of that WP's row B.

Files: `GuiSession.agent`, `.agent_mode`, `.agent_answer` and `.history_propose` in
`src/rietx/gui/session.py`; `PERSON_ROUTES` in `server.py`; `Proposal` and `AttachedGui` in
`attached.py`; `gui/src/next/AgentBar.svelte`.

### Practice

Surveyed 2026-12-19 from each product's own pages:
[practice.md § Approving an agent's changes](../practice.md#approving-an-agents-changes-or-letting-them-through).

### Settled by Claude

| Call | Grounds | The alternative |
|---|---|---|
| The mode belongs to the open project in this window, and is approval each time a project opens | practice differs, and no two products agree; a window nobody is watching must not move a fit by a choice forgotten last week | kept with the project, as Claude Code's desktop app keeps it per folder |
| Auto takes a proposal only when its steps start from the step the person is at | a coding agent's edit is refused when the file changed since it was read; git calls it a fast-forward. Otherwise the person's newer fit would leave the screen | take any proposal |
| Unapplied edits are read from the recovery copy. In auto the page writes it at the first edit, where it otherwise waits half a second | one authority for what is typed and not applied (WP-2209) | a second report from the page |
| A proposal made while a fit runs waits for the fit, up to a minute, and then asks the person, in either mode. A longer fit refuses it as before | the run numbers its steps in the same history, so nothing can be added beside it; one call then does the job | refuse at once, and have the agent try again |
| Decline deletes nothing. It writes `declined` in the branch's notes, and the branch stays in History | the history only grows; `notes` is an open dict, so no stored format changes | remove the branch, or hide it |
| A proposal built on one the person declined or left, by Go back or ⌘Z, asks, in auto too | the person has said no to part of it, and auto would bring it back seconds after the undo | take it, since they chose auto |
| Switching to auto takes nothing that is already waiting | the choice is about what comes next; the notice still has Accept | accept the waiting one |
| One notice, changed in place. In auto it counts the proposals taken since the person last acted, and Go back returns to their own step | Copilot and Codex show several changes as one summary with one undo. ⌘Z still takes back one at a time | a notice for each |
| Accept leaves the same notice with Go back that auto leaves, until the person's next step or × | one state to learn; ⌘Z cannot return to a step the branch did not start from | no notice after Accept |
| An accepted fit is recomputed, so its curve and report are on screen | a checkout leaves an empty graph, and the person is deciding whether to keep what they see | leave the graph empty until a fit, as Make current does today |
| The two routes that decide answer a page and refuse a script | an agent that reads the source could call them by mistake. It is no lock: a program can pretend to be a page until every route has a key (row D) | no guard before row D |

The window calls the proposer "Agent". Nothing tells it more, and a step that names its author is a
stored-format change (WP-2390 row B).

## Non-goals

A key on the routes (row D), an author on a step, what the person has zoomed (row A), and
approving part of a proposal: the person may make an earlier step current in History.

## Tasks

- [x] The mode, the answers and the fallbacks in the server, with tests
- [x] `Proposal.status` and `waiting_because`, `AttachedGui.proposal_mode`
- [x] The control and the notice on the page, with browser tests
- [ ] The manual, the practice survey, the skill row
- [ ] An agent trial in each mode
- [ ] The maintainer's eye on the screens, then the close

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_agent_modes.py tests/test_gui_agent_browser.py tests/test_gui_attach.py
```

## Handover log

- **2026-12-19** — created. No open WP owned the two modes: 2390 names this number for them.
