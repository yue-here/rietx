# WP-2398 — the agent panel

Milestone: agent-access · Status: ✅ 2026-12-20 — the Agent tab, its notes, proposals and the agent's live fit; PR #2413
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
| notes, answers, the wait, the agent's state and rows | `src/rietx/gui/agent.py:AgentDesk`, `GuiSession.agent_note`, `.agent_wait_for_reply`, `.agent_working`, `.agent_finish_without_proposal` |
| the history as turns | `src/rietx/gui/agent.py:turns`, in `GET /api/history` |
| the Agent tab | `gui/src/next/AgentPanel.svelte`, its words and order in `gui/src/next/agent.ts` |
| the overlaid fit and the zoom to the largest difference | `gui/src/next/pattern.ts` (`setCompared`, `overlaid`), `gui/src/next/compare.ts`, `gui/src/next/Peaks.svelte` |
| the notice while the tab is off screen | `gui/src/next/Frame.svelte`, the status bar's `.offered` button |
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

### Ruled by the maintainer on the built panel

On 2026-12-20 he answered the five questions put to him with pictures: "your leans on the agent panel."
So each recommendation stands. The proposed fit is violet. It lies over the last fit. Console and
Report stay in the bottom panel. The mode menu sits at the head of the Agent tab. In the script's
calls, `wait` became `wait_for_reply`, `no_proposal` became `finish_without_proposal`, and `settings`
on `propose` and `Proposal` became `project_settings`. `working`, `Reply`, `unread` and `title` stay.
Nothing had shipped, so no old name is kept.

### Settled by Claude

| Call | Grounds | The alternative |
|---|---|---|
| `AttachedGui.settings` became `project_settings` too | it holds the same three settings, its keys are what `propose(project_settings=[...])` takes, and the window has settings of its own, such as the theme | keep `settings` there |
| the two routes took the new names | a route here carries its call's name | leave the routes |
| `propose` names the settings it offers, in `project_settings=[...]` | the ruling refuses a difference that is not offered, so offering has to be said; Rule 4, *A new API*, has the refusal name the argument | offer every difference |
| copies sit in a temporary folder made by this window | a copy was in the temporary folder before, which the system empties; nothing of ours deletes an agent's work | the state directory, which would need a rule for deleting them |
| a restarted window does not follow the copies of the one before | the agent attaches again, and an old copy can still be proposed | keep the folder between windows |
| a wait lasts at most 120 s a call, 100 by default | the ruling; a coding agent's shell ends a command at about two minutes | a wait that repeats by itself |
| a person's move off a current proposal is told to the agent as `went_back`, whichever control made it | WP-2392 already records it so | tell it only for Go back |
| the window marks a step when a verb reaches the project | one place, so a new verb cannot forget it | a mark in each verb |
| a step the person accepted is theirs, so Go back from a later fit auto took stops there | the trial: going back dropped an excluded range they had accepted and marked it declined | back to the last step they made themselves |
| auto asks while the agent has something unread (`WAITING["unread"]`) | the trial's agent proposed the fit the person had just stopped, over a note that said so | refuse the proposal, which loses the agent's work |
| Stop also reaches the agent as a `stopped` reply | in the trial the request came after the fit's last evaluation, and the agent heard nothing | the exception alone |
| a name in `project_settings=` whose value is the same in both is refused | `copy.excluded_regions = [...]` sets nothing and raises nothing, and a script written from the names alone has that line | offer it in silence |
| a fit that ended under a `working` title keeps the title | the trial's agent named seven tries and closed none, and the row read "7 fits" | ask the agent to close each |
| one drawing for a compared step and a proposal, solid; the fit that still runs is the same colour, dashed | both are another fit over the same data, and a dash already means unfinished in the preview | a colour each |
| a proposal is said on the status bar while the tab is off screen, and counted on the tab | the report's findings are said there and open their tab the same way | the top bar, where it took the title's room |
| Largest difference sits under the plot's key | the title line has no room, and a control that arrives may move nothing (`gui/STYLE.md`, principle 4); the preview's choice sits there too | the title line |
| a setting they changed while a proposal waited is what Go back returns | undo restores the state just before the act | the value as it was when the agent proposed |
| a proposal's row names a changed method by phase, in the Parameters panel's words, whether the agent set the mode or marked the phase | WP-2393's switch is where the person reads it | `Mode Pawley` |
| `mode="pawley"` over phases already marked Pawley is no difference | it is one fit under two spellings | ask the agent to offer the mode |
| the step that puts an old mode into the model says so, and an undo over it brings the mode back | a Pawley fit was shown as Rietveld after switching and undoing twice | leave it, as before for old projects |
| an agent's call raises once the window has another project open | step ids repeat between projects, and an empty list from `wait` already means that the time passed | serve the new project |
| the manual has a page for the tab | `gui-guide.md` is 200 bytes under its cap | a section in the guide |

A fresh agent checked eight of these on 2026-12-20 without being shown the picks: Go back, the
unread note, Stop, the refused setting, the kept titles, the setting changed while waiting, the
other project and the manual page. It chose the same each time. It also found that `result()`
and `report()` did not check the project, which is fixed. The drawing, the status bar and the
place of Largest difference are visual, so they go to the maintainer with the pictures.

## Non-goals

The explorer, the Claude Desktop extension, a key on the routes, series and batch, and anything
that shows the agent's replies (rule 5).

## Tasks

- [x] Titles, marks, turns, settings in a proposal, notes, answers, the wait, the rows
- [x] The run reader, the agent's fit and Stop, server side
- [x] The page: the Agent tab, its rows and note box, Accept, Decline and Compare in it
- [x] The proposal's curve in a colour with its difference, the agent's live curve, the zoom to where
      the fits differ most
- [x] The skill and the manual
- [x] A trial with a real agent, in both modes
- [x] `Project` refuses an assignment such as `p.excluded_regions = [...]`, naming the verb, once
      WP-2397 has merged (it has `project.py` open). `propose(project_settings=...)` catches only an agent
      that names the setting. Done on WP-2391's branch (PR #2381)
- [x] The maintainer's answers: the colour, over or under, the bottom panel, the mode menu's place, the names

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_agent_panel.py tests/test_gui_agent_modes.py tests/test_gui_attach.py tests/test_gui_agent_browser.py
npm --prefix gui test
```

## Handover log

- **2026-12-20 (closed)** — PR #2413 merged at 12:18Z with every task ticked, and its header still
  said in progress. WP-2408's handover closed it and wrote its paragraph in the v1.15 record. A first
  trial of the merged tab found six defects, fixed in WP-2408; the panel's layout went to WP-2409.

- **2026-12-20 (names)** — PR #2413, still a draft. The maintainer ruled on the look and the names
  (§ Ruled by the maintainer on the built panel), and the names are changed in the code, the skill, the
  manual and the tests. The newest WP-2397 branch and main are merged in.

  *Measured.* macOS arm64, Python 3.12, `[dev]` venv with playwright. `tests/test_gui_agent_browser.py`:
  15 passed. The same Python selection as the entry below: 3122 passed, 2 skipped, 1 failed. The
  failure was a Windows line-ending guard from main meeting `tests/silence.py` of WP-2397's branch. That
  branch has since fixed it, and `test_portability.py` passes on the tree pushed. The other browser files were not run
  again, since `gui/src` did not change. The whole fast selection is left to a CI run started by hand on
  the draft.

  *Gotchas.* The feed's row kind is still `no_proposal`, and the steps' note is still `proposed_settings`.
  Both are internal.

- **2026-12-20** — branch `wp2398-the-agent-panel`, draft PR #2413. The window's right panel has an
  Agent tab. It lists the person's notes, the agent's proposals and both sides' fits in time order. The
  person compares, accepts or declines there, gives a reason, writes a note and stops the agent's fit.
  The proposed fit is drawn in violet over theirs, with its difference curve. The agent's fit is drawn
  dashed while it runs. The branch has WP-2397's branch merged in, so PR #2411 merges first.

  *Done.* Every task but the last two. A proposal that changes how a phase is fitted agrees with the
  Parameters panel's Rietveld and Pawley switch (WP-2393): accepting and going back set it, and the row
  says `Fits by Pawley`. A window that has stopped writing its project, which is
  WP-2397's case, refuses a proposal and says that the agent's copy is safe.

  *Measured.* macOS arm64, Python 3.12, `[dev]` venv with playwright, on the tree merged with main and
  WP-2397. vitest: 1223 passed. svelte-check: no errors. Every `tests/*_browser.py`: 302 passed. The GUI,
  history, project, one-writer, sequential, runs, telemetry, audit, watch, skill, manual and docs tests,
  without the slow ones: 3123 passed, 2 skipped. **The whole fast selection has not run.** Other suites
  held the machine, so it is left to CI, which runs it once the PR is marked ready.
  `tests.reader_output` is unchanged.

  *The trial.* An Opus agent with the skill refined the fluorapatite example, and a scripted person used
  real clicks in both modes. It met a decline with a reason, a note with a range that became an offered
  exclusion, a step auto took, a Go back with a reason, a Stop, and a decline with no reason, after which
  it waited. What broke is fixed, and the reasons are in § Settled by Claude:

  - Go back undid an excluded range the person had accepted;
  - a Stop after the fit's last evaluation reached nobody;
  - the agent proposed over a note it had not read;
  - seven named tries were shown as one row, "7 fits";
  - `help()` did not say what the fields of `Proposal` and `Reply` hold.

  Seen and left: an agent cannot withdraw a proposal, and "Agent has read your note" stays up after the
  agent has finished. Three findings about the library are in WP-1913.

  *Review.* One fresh Opus reviewer read the diff, in place of `/code-review`, whose test runs would have
  gone round the shift's one-suite lock. It found ten things and all were fixed. The largest: a two-stage
  proposal lost its settings on its first stage, and an agent attached to a project that had been closed
  went on talking to the next one. Declined: a Go back button on a proposal made current through
  History, since ⌘Z and History serve it.

  *Gotchas.* `proposed_settings` is also on the window's own step that marks every phase Pawley
  in place of an old mode. `GuiSession.history_checkout` follows a proposal's settings before it looks at the mode,
  because the settings record what the person had. `propose` refuses in its own words, since the window's
  "open it again" would send an agent to the person's folder. A browser test needs
  `npm --prefix gui run build` first, with the venv's python on `PATH`.

  *Next.* The refusal in `Project` (§ Tasks), once PR #2411 has merged.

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
