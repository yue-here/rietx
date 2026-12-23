# WP-2392 — the person chooses whether an agent's proposal waits for them

Milestone: agent-access · Status: ✅ 2026-12-19 — the mode menu, the notice and the answers an agent reads, PR #2383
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

**The blind check** (`decision-check`, 2026-12-19; it had met some of the picks in code comments).
It agreed with every row above and widened one: an undo counts as leaving a proposal, as Go back
does. Where it differed, the call went to him, below.

### Answered by the maintainer, 2026-12-19

The five questions went to him with a suggested answer each. He took them together, in answer to
one message that also asked about the usage limit, so each is recorded as *accepted as suggested* and
none is a quoted ruling.

1. The menu and the notice stay in the top bar for now. The panel (`agent-access.md` § The panel)
   moves Accept and Decline later.
2. The `Agent` menu always shows.
3. The words stay: Approval, Auto, "Agent proposes", "Agent's fit is current", Accept, Decline, Go
   back. So do the names `proposal_mode` and `waiting_because`.
4. A proposal the window took has the status `current`. It was `accepted`, which reads as if a
   person had agreed. The note in the history keeps `accepted` and `declined`.
5. Redrawing the fit after Make current or ⌘Z is a separate change, WP-2390 § Follow-ons row G.

The window calls the proposer "Agent". Nothing tells it more, and a step that names its author is a
stored-format change (WP-2390 row B).

## Non-goals

A key on the routes (row D), an author on a step, what the person has zoomed (row A), and
approving part of a proposal: the person may make an earlier step current in History.

## Tasks

- [x] The mode, the answers and the fallbacks in the server, with tests
- [x] `Proposal.status` and `waiting_because`, `AttachedGui.proposal_mode`
- [x] The control and the notice on the page, with browser tests
- [x] The manual, the practice survey, the skill row
- [x] An agent trial in each mode
- [x] The maintainer's answers, the marks made once, the bar's new alignment, then the close

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_agent_modes.py tests/test_gui_agent_browser.py tests/test_gui_attach.py
```

## Handover log

- **2026-12-19 (3rd session)** — PR #2383, closed. The maintainer took the five suggested answers, so a
  person can let their agent's fits through or approve each one, and nothing here waits on him. An
  agent now hears once what became of a proposal. Before, the window announced the same acceptance again at
  every later move to that fit, which a trial of the agent panel had shown.

  *Done.* `history_checkout` marks and announces only a proposal not yet accepted. The fix is the one on the
  throwaway branch `mvp-agent-panel` (`ab43e9b40`), taken by hand. Its siblings were checked in one test: a second Decline
  is refused, and undo, redo and a reopen add no answer. `Proposal.status` is `current` where it was
  `accepted`, and `print(attach())` says `current`, or that the person left it. The menu follows the bar's
  alignment rule (WP-2387), and a browser test holds it in three states at three densities. That test fails when one
  word is moved by 1 px.

  *Measured.* `[dev]` venv with playwright 1.66.1, macOS arm64, main at `eb8824b9a` merged in. All 24 browser
  files with the GUI, manual, skill, docs, history, portability and audit files gave 1378 passed and 1 skipped. The
  skip is the docs check of a release file that holds no bullet yet. vitest gave 1191 passed, svelte-check no errors, Ruff
  and Vale no errors. The full suite is left to CI. `/code-review` was not run again: the session's code change is one
  filter, a renamed status, a printed word and a chevron's path.

  *Gotchas.* WP-2391's PR #2381 now lands after this one, so it resolves the three conflicts named below.

  *Next.* WP-2390 row C, one writer for a project, then the panel (`agent-access.md` § The order).

- **2026-12-19 (2nd session)** — PR #2383, a draft. A person can now choose, in the window, whether their agent's
  proposals wait for them or become their fit at once. The window says when one lands, why, and how
  Rwp changed, and one click accepts it, declines it or goes back. Two agents that had never seen
  the feature used it correctly, one in each mode, and each told its scientist truthfully whose fit
  was on screen. The maintainer has not seen the screens.

  *Done.* Server: `GuiSession.agent`, `agent_mode`, `agent_answer`, `history_propose`'s status,
  three routes, of which two refuse a script. Python: `proposal_mode`, `status`,
  `waiting_because`. Page: `gui/src/next/AgentBar.svelte` and `agent.ts`, and one `overlay` helper
  that History's Compare and the notice share. Docs: gui-menus § An agent's proposals, gui-power
  § An agent beside the window, the practice survey, skill § 9d.11. WP-2390 row B keeps only the
  name of who made a step.

  *The trial.* Two fresh Opus agents had the skill and the manual. Each was given the public
  Na2Ca3Al2F14 pattern, with its CaF2 left out of the model, in an open window. `attach`,
  `copy_project` and `propose` each worked on the first call, and neither agent opened the person's folder.

  | Window | Request | What it did |
  |---|---|---|
  | approval | "try something, and give me what you find" | one proposal, Rwp 13.97 to 9.09 %. It told the person that the fit waits and that theirs had not moved |
  | auto | "show me each improvement as you get it" | five proposals, 13.97 to 5.30 %, all taken. The window showed one notice that counted five. It told the person about Go back and ⌘Z |

  It changed three things. `propose`'s docstring says that `node` is the step the copy stands at,
  since a side trial had moved one copy's. It asks for one sentence of `why`, since both wrote a
  paragraph. The manual shows the Python calls, since neither agent found them there by name.

  *Review.* `/code-review high --fix` found seven faults, all fixed. A person would have met two:
  the graph stayed on the old fit when auto took a proposal while another waited, and a Le Bail
  step with no recorded intensities drew a false Rwp of 312 %.

  *Measured.* `[dev]` venv with playwright 1.66.1, macOS arm64, main at `46aab583f` merged in. All 24 browser
  files with the GUI, manual, skill, docs, history, portability and audit files gave 1363 passed,
  1 skipped and 2 failed. Both failures were the layout test reading the open menu as a moved
  control. The menu now sits in the control's own box, and the layout, agent, attach and dist files
  then gave 108 passed. vitest gave 1191 passed. Ruff, Vale (no errors) and the manual build pass. The full suite is
  left to CI. Both trials and the pictures are from this branch, and the dist is not committed.

  *Gotchas.* `Refinement._recompute_answer` came from WP-2391's open branch, and here it also
  checks that the head has not moved. Whichever lands second keeps the check. Frame.svelte and
  History.svelte conflict with that branch too: the menu belongs in its `{:else}` arm, since a
  watching window has nothing to answer. If the recovery copy cannot be written, auto does not know
  about unapplied edits. The page at 375 px was 7 px too wide before this and still is.

  *Next.* The maintainer looks at the screens and answers § Open. Then merge, before or after
  WP-2391. The trial's side findings went to WP-2062 and WP-2004.

- **2026-12-19** — created. No open WP owned the two modes: 2390 names this number for them.
