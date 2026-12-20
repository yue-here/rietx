# WP-2390 — an agent offers its work to an open window

Milestone: agent-access · Status: ✅ 2026-12-20 — attach, copy_project and propose shipped (PR #2376); the follow-on rows filed as WP-2397 and WP-2401 to WP-2406 (PR #2425)
Depends on: 2391 soft (the viewer ships first)

## Goal

A person has a project open in `rietx gui`. Their coding agent finds that window, reads the fit
on its screen, works on a copy with the whole Python API, and offers the result back as a
branch of the person's history. The person compares it and takes it or leaves it.

## Context

The maintainer, 2026-12-19: "Can we also begin work on the agent-GUI interface?" The milestone
is [agent-access](../milestones/agent-access.md). It holds the sessions every choice here
answers to, the order of the pieces and the rules. The survey is
[practice.md § A script or an agent beside an open window](../practice.md#a-script-or-an-agent-beside-an-open-window).

His rulings that bear on it:

- **2026-11-06.** Agent access accepted in outline: Python attached to the live session, a few
  command-line verbs, and a `propose` that a person accepts. Chat stays outside the app. No
  sign-in to Anthropic through it. (Given in a session; recorded here.)
- **2026-12-19, "this mcp is allowed"**, on the Claude Desktop extension, described to him as "a
  small add-on for people who don't use Python, and it lets Claude press a few buttons in the
  rietx window they have open". Recorded in the milestone's rule 6 and
  [DESIGN.md](../DESIGN.md) as the one exception to having no MCP server.
- **2026-12-19, the names.** Asked "Use attach, AttachedGui and propose?", he answered "Yes, use
  those". The object `attach` returns was called `OpenProject`. That reads as the verb "open a
  project" and as what `Project.open()` returns, so an agent would try to refine on it.
  `GuiSession` is the server's own class. (Given in a session; recorded here.)
- **2026-12-19, two modes.** "I think there should be the option of the branch or directly. My
  inspiration on this would be current coding agents which have auto mode versus approval mode."
  WP-2392 builds it. The reading of it is in the milestone record's rule 3. (Given in a
  session; recorded here.)
- **2026-12-19, the viewer first**, quoted in the milestone record. It is WP-2391.

### The facts

Measured on `318b7f101`, macOS arm64, on the fluorapatite example, unless a line says "read".

- **Two writers lose a step and say nothing.** Two `Project.open` calls on one `.rex`, one edit
  in the first and two in the second, both numbered their next step `n0007`
  (`RefinementTree.add` numbers by count). The log then held ten steps under nine ids, and a
  reload kept the second writer's `n0007`. `store._locked` guards one append, never a session.
  Two GUI windows on one project do the same today.
- **There is no read-only open.** `Project.open` ends in a checkout, which appends 143 bytes.
- **A half-written last line stops a load** with `malformed history record`.
- **Memory holds what the disk does not** (read): the last `RefinementResult` with its curves, so
  a reopened project has no report until it is fitted; the indexing answer; the extinction
  screen; the undo of peak edits; the event ring. Edits typed and not applied are in the page
  and in the recovery copy (`GET /api/recovery`). What the person has zoomed or selected is in
  the page alone.
- **While a run is in flight** every verb that edits or compiles answers 409 `RUN_IN_FLIGHT`
  (`GuiSession._require_idle`). Reads of the result, the parameters and the history go on.
- **The history does not say who made a step.** Neither `HistoryNode` nor `NodeAction` has an
  author. `HistoryNode.notes` is an open dict of strings, which `Refinement.fit` already writes.
- **The server asks for no key** (read). It listens on 127.0.0.1 and refuses a request whose
  `Host`, `Origin` or `Referer` is not a local name, which stops a web page and DNS rebinding
  (a hostile site's name made to point at this machine). Any program on the machine, under any
  account, may call every route.
- **History already draws a branch**, and offers Compare and Make current on each step. The page
  re-reads the history when the head moves, so a branch added beside it waits for a reload.

## The design

1. **`attach()` finds the window.** `rietx gui` writes `<state dir>/servers/<pid>.json`, readable by
   its owner alone. `attach()` asks each recorded address for its version, skips what does not
   answer, and lists what is open when it cannot choose.
2. **It reads what is on the screen**: `result()` and `report()` return the classes a Python
   caller gets, and `print(live)` says where the project stands, whether the person has typed
   edits that are not applied, and what became of earlier offers.
3. **`copy_project()` returns a real `Project`** in another folder. So the agent has every verb
   rietx has, under names it knows, and 409 never meets it. A refining verb asked of the
   attached window itself raises, and the message shows the same call on a copy. The verbs are
   read off `Refinement` and `Project`, so the refusal cannot fall behind them.
4. **`propose(copy, why)` sends the copy's folder.** The window's process reads the copy's log and
   appends the missing steps under its own numbers, where the copy branched. The head stays.
   `why` is the branch's note, which History prints today. The answer's `status` is `waiting`,
   the one state there is until WP-2392 adds the mode that accepts.

What was weighed:

| Option | Why not |
|---|---|
| a Python object that sends each verb to the window | about a hundred verbs to wrap and keep equal; the agent's trials land in the person's history; each is refused while the other side runs |
| code sent to run inside the window's process, as marimo does | an agent's mistake takes the person's session with it, and the threads share one model |
| both open the same folder | loses steps, measured above |
| the agent edits the working state, with undo | the survey's sources split on it; here an offer costs the person one click and an edit costs them their place. It stays open for "refine this while I watch", where the agent owns the project and the window follows (2391) |
| an MCP server for coding agents | ruled out 2026-10-18. The extension is for people without Python |

### Settled by Claude

Checked blind by `decision-check` on 2026-12-19. It picked the same option on all nine calls. It
also found four faults in how they were built, marked *(check)* below, and those are repaired.

| Call | Grounds | The alternative |
|---|---|---|
| an offer is a branch of the history, and no new kind of state | DESIGN-RULES Rule 5, *Convention*; the survey's dislike of a pending state held apart | a separate list of offers |
| the route takes the copy's folder, never the steps' content | WP-1303, "paths, never inline payloads" | the steps as JSON |
| an offer is refused while the window runs a fit, in words that do not suggest stopping it *(check: the standard 409 message says "cancel it", and an agent could)* | the run moves the head of the same history; refusing is the convention, and the copy keeps the work | queue it until the run ends |
| the whole line of steps comes, abandoned tries do not | every action is recorded, and the person may stop at an earlier step | one squashed step, or the copy's whole tree |
| two `notes` keys say a step was offered; the copy's path is on every step *(check: only the last was marked)* | a field on the step is a stored-format change, which goes to the maintainer | an `author` field, row B |
| a step fitted over another range, mode or exclusion is accepted, and the note, the answer and its Rwp line say so *(check: a range given to one fit, or an exclusion not saved, passed unsaid)* | Rule 1: report the difference and let the person decide | refuse it, or change the person's settings |
| no key on the new routes | they reach nothing the open routes do not; Rule 5, a convention is changed everywhere at once | row D, every route at once |
| no command-line verbs yet, kept as row F *(check: they were accepted 2026-11-06 and no row held them)* | Rule 5, nothing is built before a case needs it. The trial is no evidence, since the paragraph the agents read shows Python alone | `rietx gui --list` |
| the extension comes last | it needs the key (row D), and its user has no terminal and so depends on the page showing the offer (row B) | straight after the viewer |

Three more were put to the maintainer with the names, and he did not correct them. They were not
in the blind check.

| Call | Grounds | The alternative |
|---|---|---|
| `copy()` is `copy_project()` | it says what is copied, and `copy` on a python object means the object | `copy()` |
| a refining verb on the attached window raises and shows the call on a copy | Rule 4, *A new API*: the likeliest misuse is named and refused before any work | python's own missing-attribute message |
| `propose`'s answer says `status`, and `waiting` is its one value | an agent reads whether its work was taken; a value no code writes is not declared | declare `accepted` now |

## The trial

Opus agents, each playing a scientist's coding agent, with the skill and a Python. The project
is the shipped NAC pattern with its CaF₂ impurity phase left out, so the right answer is known.
Each had one sentence from the scientist and no mention of `attach`.

| Session | Calls | Time | First sight of the fit | Outcome |
|---|---|---|---|---|
| "I'm stuck", window open | 33 | 218 s | 3 s | found CaF₂, tried six models in copies, offered four steps; Rwp 13.97 → 8.51 %; the person's step unmoved |
| "I'm stuck", the folder and plain Python | 25 | 276 s | 47 s, after a refit | found CaF₂, Rwp 7.17 %; handed back a whole second project, with no way into the person's history |
| "What is this peak near 12.3°?", window open | 13 | 139 s | 13 s | CaF₂ (220), shown by seven lines on one cell; the project's files unchanged by checksum |
| "I took your step and went on, take it further", the first window again | 6 | 323 s | not timed | named the person's own step as theirs, repaired a negative Biso with a hold, offered seven more steps; Rwp 7.88 → 7.31 %; the person's step unmoved |

One run of each, with three agents; the last row is the first agent again, after this session had
taken the first offer, set the range to 2–34° and refitted as the person would. So the times say only that an attached
agent sees a fit without refitting it.

What they reached for, and what changed:

- All went from the skill's routing table to the paragraph on an open window, and `attach()` then
  `print(live)` worked on the first call each time. None opened the person's folder.
- **The person's next fit undid part of the offer.** Their plan frees every Biso, and CaF₂'s went to
  −0.70 Å², as the first agent had warned. The skill paragraph now says to hold what was fixed
  on purpose. The second offer carried a hold, and the plan rerun on a copy of it kept the value.
- **An offered step lost its notes**, which a later fit reads to choose one stage or the plan. It
  was seen in the trial's history; they are carried now.
- The agent given only a folder tried `attach()` first. Its refusal now says to work in a copy.
- The fourth session had to work out from `project.json` that the person had changed the range.
  `print(live)` now says the mode, the range and the exclusions.
- **No agent could see the zoom** the person spoke of. One asked the server for `/api/state`,
  which does not exist. Row A.
- **The offer is hard to find in the window**: History is behind the status bar, the branch is
  drawn as a plain continuation, and the long reason ran off the edge. Row B.

### Seen on the way, not this WP's

- `report.unmatched` listed 162 rows, dozens of them on one background hump near 5°, and buried
  the six lines that mattered. Two agents wrote their own peak list.
- `ref.report()` on a reopened project refuses until a fit adds a step, `evaluate()` included.
- A Pawley phase beside a Rietveld one reads `PHASE_UNCONSTRAINED` at 0σ though its lines are strong.
- Preferred orientation on a cubic phase returns r = 1 with an esd of 1e14 and no warning.
- `compare_freed` given results fails on a missing attribute rather than naming what it takes.

## Non-goals

The viewer (2391), any change to the page, the extension, a key on the routes, a series.

## Tasks

- [x] The facts, the survey and the sessions
- [x] `attach`, `result`, `report`, `copy_project`, `propose`, the two routes and the record, with tests
- [x] The trial and what it changed
- [x] The milestone record, its ROADMAP entry, the extension's ruling
- [x] The maintainer's answer to the brief, and the names
- [x] File the rows of § Follow-ons, each into an open WP first where one owns it

## Follow-ons

Each row is filed as the WP its first cell names (2026-12-20). The two modes and the notice are WP-2392, so row B keeps the name of who made a step.

| Row | What it builds | After |
|---|---|---|
| A (filed as WP-2401; the part a note carries is WP-2398, draft PR #2413) | the page tells the server what the person has zoomed and selected; `attach()` carries it | the GUI pieces in flight |
| B (filed as WP-2402; WP-2398, draft PR #2413, marks the person's steps) | a step names who made it (stored format, so the maintainer's), and the notice then says which agent proposes | 2392 |
| C (filed as WP-2397) | one writer, enforced: a project says who is writing it, a second writer is refused or opens to watch, and an agent hands over to a person. It repairs the silent loss two windows cause today | 2391 |
| D (filed as WP-2403) | one check in front of every route: a token from the private record, carried by the page's own address | — |
| E (filed as WP-2404) | the Claude Desktop extension. Accepted when session 5 of the milestone holds: an agent doing a Python task in the desktop app's Code tab, extension installed, does not call it. Headless runs gave 0 calls in 5 with the present wording; the Code tab is untested. Windows is untested too | B, D |
| G (filed as WP-2406) | Make current and ⌘Z redraw the fit of the step they land on, as Accept and Go back do since WP-2392 (about 130 ms on the fluorapatite example). Both can land on a step that only edited a value, whose curve is not a "Last fit", so the graph needs a word for it. The maintainer accepted it as a separate change (2026-12-19) | — |
| F (filed as WP-2405) | the command-line verbs accepted on 2026-11-06, such as listing the open windows | a person or an agent that works without Python asks for one |
| H | reading a log that holds one step number twice says so, naming the step each reload leaves out. An older rietx wrote such logs when two programs shared a project (WP-2397). Nobody has reported one, and the loss is silent | — |

## Acceptance

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_gui_attach.py tests/test_gui_server.py tests/test_gui_manual.py tests/test_skill.py tests/test_docs_consistency.py
```

## Handover log

- **2026-12-20** — PR #2425, by a ghostshift runner. This WP is closed. What a coding agent can
  do with an open window shipped in PR #2376. Every piece left is now a WP of its own, so the
  milestone record points at work a session can start, never at this file's table. Two of the
  rows are already being built on another shift's draft PRs: one writer per project, and the
  part of "what the person is looking at" and "who made a step" that the agent panel covers.

  *Done.* One commit per row. Row C was already WP-2397 (draft PR #2411, claimed by another
  shift), which builds the whole row. The edit to its table row matches #2411's own, so the two
  merge clean there. Rows A and B are partly built by WP-2398 (draft PR #2413, also claimed by
  another shift). A note from the person carries the 2θ range in view, and the window marks the
  person's steps with a `made_by` note. Nothing was written into WP-2398. The parts it leaves are
  WP-2401 (the selection, and a read of the view without a note) and WP-2402 (which agent
  proposed, and the stored-record call), each depending on it. Rows D, E, F and G had no owner
  among the open WPs: WP-2403 (a key on every route), WP-2404 (the extension), WP-2405 (the
  command-line verbs) and WP-2406 (Make current and ⌘Z redraw the fit, under gui-overhaul). The
  milestone record's piece table and its two mentions of rows A and C point at the new WPs.
  The narrative is in `docs/milestones/v1.15.md`.

  *The maintainer's calls, left open in the filed WPs.* How a step's author is stored (WP-2402,
  a stored-format change). Buttons or Python through the app's interpreter for the extension
  (WP-2404, the milestone record's open choice). Whether a bare address typed in a browser still
  reaches the window once routes need a key (WP-2403, a change every GUI user meets). The names
  of new public calls and verbs, and the graph's word for a curve that is not a fit (WP-2401,
  WP-2405, WP-2406).

  *Settled by Claude*, under the fold-first rule of `docs/wp/TEMPLATE.md` and the priority
  rubric there. A general-purpose Opus agent following `.claude/agents/decision-check.md` checked
  the six calls without the picks and chose the same on each. It noted the worktree already showed
  the picks, so its agreement may be anchored.

  | Call | Grounds | The alternative |
  |---|---|---|
  | rows A and B: the parts WP-2398 leaves are new WPs that depend on it | WP-2398 is another shift's claim, so nothing is written into it; the template never parks a row in a closed WP | keep this WP open until #2413 merges |
  | A and B are two WPs, D and E are two | each pair lands apart, with its own dependency and its own open call | one WP per pair |
  | row G sits under gui-overhaul | Make current and ⌘Z are that milestone's, and its acceptance row 6 asks what a graph calls a curve | agent-access, where the row arose |
  | row F is a WP at P4 | a closed WP is no place to fold a later request; P3 down a rung, as nothing starts until someone asks | a line in the milestone record |
  | row C's cell matches #2411's own edit | the smallest conflict, and a pointer that survives either merge order | name the PR, or leave it |

  The check found two facts, both adopted. WP-2404 depended hard on WP-2402, but the extension's
  user needs the window to show the offer (WP-2398), and the agent's name only helps. It is now
  2403 and 2398 hard, 2402 soft. And the index drops a dependency whose WP file is not on main, so
  WP-2401, WP-2402 and WP-2404 also name #2413 to show the wait. Its view that a new `notes` key
  may not change the stored format at all is written into WP-2402 as one of the options, and the
  call stays the maintainer's there, as row B said.

  *Gotchas.* Draft PR #2411 (and #2413, which carries it) adds an eighth row to this file's
  table, a second "G": reading a log that holds one step number twice says so. This WP is
  closed now, so `closed_wp_writes.py` will report that row at #2411's handover, and it needs a
  home of its own there. #2411 and #2413 also edit the milestone record's piece table, which
  this PR edits too. Expect a small conflict in whichever merges second.

  *Next.* None here. WP-2403 can start now. WP-2401 and WP-2402 start when #2413 merges.

- **2026-12-19** — The maintainer has settled both questions, so nothing in PR #2376 waits on him.
  An agent works on a copy and proposes, and WP-2392 gives the person a choice between approving
  each proposal and letting them through. What `attach` returns is now named for the window it
  found, so an agent does not take it for a project to refine on. If one tries, the error shows
  the call on a copy.

  *Done.* `OpenProject` is `AttachedGui`, `copy()` is `copy_project()`, `Proposal.status`, the
  refusal (`AttachedGui.__getattr__`), both rulings. The entry below keeps the old names.

  *Measured.* `[dev]` venv, macOS arm64, main at `b3325c217` merged in: every `tests/test_gui_*` file with the
  docs, manual, skill, portability and audit files gave 960 passed and 14 skipped. The browser files
  skip there, since `[dev]` has no playwright. With playwright 1.66.1 installed, those files and the
  attach and GUI-manual ones gave 172 passed and none skipped. CI's lint steps pass. One test was added, 17 in `tests/test_gui_attach.py` now.

  *Next.* File the rows of § Follow-ons, C first: it repairs a step lost when two windows hold
  one project. The trial was run on the old names, so nothing yet shows an agent reading the new
  ones.

- **2026-12-19** — PR #2376. A coding agent can now find the project a person has open, read the fit on
  their screen, work on a copy and put its steps in the person's history as a branch, with the
  person's own fit unmoved. In four trial sessions on a pattern with a known missing phase it
  worked on the first call each time, where plain Python on a copied folder left the person with
  a second project and no way to bring the steps across. The page does not yet announce an offer,
  and the agent cannot see what the person has zoomed. All of it is provisional and waits on the
  maintainer's answer to the direction and the names.

  *Done.* `src/rietx/gui/attached.py` (`attach`, `OpenProject`, `Proposal`, `AttachError`, the
  private record `serve` writes), `GuiSession.history_propose` and `result_whole` with their two
  routes, `tests/test_gui_attach.py`, skill § 9d.11, the practice survey, the milestone record and
  its ROADMAP entry, the extension's ruling. No open WP owned agent access (gui-overhaul names it
  as its second step and files none), so this one was filed.

  *Measured.* Fast selection, `[dev]` venv, macOS arm64, before main moved to `c48a3b386`: 18816
  passed, 578 skipped, 31 xfailed, one error. The error was a manual build that passed its time
  limit on a loaded machine; that test passed when rerun with the manual files
  (132 passed; the 2 skipped were browser files, for want of playwright). The 16 added tests cost 51 s in that loaded run. The full selection did
  not run, since nothing here reaches a fit.

  *Review.* `/code-review high --fix` reported fourteen findings and all were fixed, thirteen of
  them in the code. The ones a user would have met: a window started with a relative path gave
  `copy()` a folder that was not there; a second offer from one copy added the first one again;
  a full path could match a namesake elsewhere; an unwritable state directory stopped the GUI
  starting; a proxy setting hid the window. Two races (an edit applied during an offer, a step
  committed during `attach`) are closed by reading and have no test.

  *Gotchas.* A step is matched to the person's by its whole record, so anything that rewrites a
  step on load breaks the match, and the offer is then refused. A step the same copy offered
  before is matched by its content, since it was added under a new id. `_AFTER_COMMIT` lists what may
  change after a commit. `tree.add` takes no notes, and a checkout reads two of them. The module
  is `attached.py` because the function would shadow `attach.py`.

  *Next.* (1) The maintainer answers the brief: the direction and the three names. (2) WP-2391,
  the viewer, which goes first. (3) File rows A and B once the GUI pieces in flight have merged,
  and C and D whenever a session is free: C repairs a loss two open windows can cause today.
