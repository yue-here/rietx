# WP-2417 — History in the right-hand panel, and an offer accepted after all

Milestone: agent-access · Status: ✅ 2026-12-28 — one History tab in the right-hand panel, with Timeline, Graph and Table, and an answered offer can still be accepted (PR #2593)
Depends on: 2401

## Goal

A person reads, compares and returns to any step without hunting for a button. An offer they
turned down can still be accepted, and one they accepted and left is not called declined.

## Context

**Source.** The maintainer used `rietx gui` with an agent on 2026-12-23 and wrote:

> Some points of friction I found. One is that once I declined a proposal, it was very difficult
> to go back and re-accept it. Also, I think the history panel should be moved out of console and
> into the right panel. It's very difficult to use at the moment. The buttons at the right also
> seem to move horizontally as the text gets longer. Ideally, they should be locked to visible and
> the comments should be wrapped. have a think about the UI UX, put yourself in the shoes of a user.

A Claude session reproduced each point on a copy of his project.

| What he met | What the session saw |
|---|---|
| No way back to an offer | He had accepted it and gone back to his own fit. Go back wrote `declined` over `accepted`, and a declined row had no button |
| Buttons that move | One long agent note widened the whole list. In a 1440 px window every row's Compare stood at x = 2011 and Restore at 2092 |
| Rwp | the Graph view showed none in reach, since the note had pushed it out too |

His chat with the agent shows the order. He accepted the offer, went back about a minute later,
and some minutes later wanted the same fit again. So a Go back is often a look at the other fit,
and one press has to return to the offer. The agent's second offer of the same fit was refused,
and it sent him to find the step in History. WP-2404's branch (PR #2550) changes that refusal: an
old offer goes back to waiting under its own step number, with a new title and reason. This
branch's page shows such a row as waiting, without the reason given to the old answer.

No open WP owned this. WP-2402 is who made an offer, WP-2404 the extension, and WP-2398, which
built the Agent tab, is closed.

### The maintainer's ruling on one tab or two

The first build had two tabs, History and Agent. The maintainer saw pictures of it, and of a
prototype with one tab. He answered on 2026-12-23:

> I like the idea that the user can access both the graph and the agent mode maybe the history tab
> just has the kind of narrative mode as the default, but also has a toggle for graph and table
> mode. One of my concerns is that with lots of backtracking, the graph mode becomes unwieldy.
> Otherwise, I could also envisage a kind of hybrid mode where the conversation is overlaid onto a
> coarser-grained version of the graph. Is there any good practice in the area of this type of
> history tree? I'm thinking of things like design or CAD software, for example.

So there is one tab, History, with three views. The Graph is his hybrid. The practice he asked for
is in `docs/practice.md` § Showing a history with many branches.

### What was built

- **One tab, History, last in the right-hand panel.** The Agent tab is gone. A dot on History's
  label says an agent is attached, and a number counts the offers that wait. The agent's status
  line, the Approval or Auto menu and the note box show only while an agent is attached.
- **Timeline**, the default: runs, edits, offers and notes in time order. A run is one row and
  opens to its steps.
- **Graph**: the same rows and buttons, with a dot for each row and lines between them. The way to
  the current fit is drawn whole. Every other try folds into one row under the step it left, which
  says "3 other tries from here, 10 steps, lowest Rwp 8.71 %". A branch with a waiting offer, or
  with a note or name the person gave a step, stays drawn. One button opens or folds them all.
- **Table**: a row for each step, sorted by a click on a heading. An opened row has the buttons
  of an offer that waits.
- **The choice of view is a setting of the person's.** A row that is open stays open and in sight
  when the view changes, and a fold that holds it opens.
- **A row's words wrap and its right end does not move.** Rwp, Compare and Restore stand in one
  place in every row. A note runs under its step in at most three lines. Where the tab is narrow,
  the two buttons take a second line at the same right edge.
- **A click opens a row in place**, with its whole note, its facts, and Compare values… as a
  button. It was in a right-click menu only.
- **Restore goes back to a step whole**, on every row and the first one too. WP-2140 made it so on
  main, by the maintainer's rulings of 2026-12-24 and 2026-12-26, and dropped Make current.
- **An offer keeps Compare and Accept** after a decline or a Go back. Once the person's fit has
  moved on, a line says: "Accepting goes to this proposal's own fit. Your later steps stay in
  History." The agent reads the new answer from `wait_for_reply()`.
- **An offer accepted and then left reads "you left it"**. Go back no longer writes an answer,
  so the step keeps `accepted`, and the words come from where the person stands. The stored
  format and `Proposal.status` are unchanged. `print(attach())` says "was current, and they left it".
- **A note written in the window is marked as the person's** (`noted_by` in the step's notes). An
  edit's label is the window's own words, so without the mark the Graph could not tell a branch the
  person had noted.

An offer that was left before this change still reads "declined", because its answer was
overwritten in the project's log. It has its Accept button all the same.

### The Graph on a history with a lot of backtracking

`tests/gui_heavy_history.py` makes one: 60 steps, 12 branches of which 2 are nested, 5 offers of
which 2 wait, 3 notes, and 2 fits of the agent's that it did not offer. Its Rwp values are invented.

| View | Rows | Lanes |
|---|---|---|
| Timeline | 34 (29 runs, edits and offers, 3 notes, 2 fits not offered) | |
| Graph, folded | 21 with a dot, of which 3 are folds, and 5 notes and lines under them | 3 |
| Graph, unfolded | 29 with a dot, 3 fold rows and the same 5 | 3 |
| Table | 60 | |

The lanes stay few because a try is drawn directly under the row it left, where a git graph puts it
in order of time. A lane then lasts only as long as its own try, so the count follows how deep the
tries nest. The buttons are whole and nothing scrolls sideways at 1440 px and at the
narrowest window, 382 px.

### Siblings of the moving buttons

Each list was given 400 characters of text in every row, with one unbroken word of 90, at 1440
and 382 px.

| List | Result |
|---|---|
| History, in its three views | fixed here |
| File menu › Open recent | a long project name ran out of both sides of a narrow window. Fixed: the name is cut, and the tooltip gives the whole path |
| Report, Console, recent projects on the start page | hold still |
| Series Results, and the series' file lists | read in the stylesheet only: their name columns are cut and never widen the table |
| Parameters, a phase's band | the space-group button follows the phase's name. Left as it is, because it belongs to the name, and the band's own buttons hold still |

### A first walk through it

A plan run, two offers, one accepted and one declined, a changed mind, three fits compared, a
return to an earlier one, and a second run.

| Where a person had to hunt | Now |
|---|---|
| Make current was in a right-click menu only | Restore does its work, in every row (WP-2140) |
| An answered offer had no buttons | fixed |
| Restore put its values into Parameters as pending edits, on a tab out of sight | Restore goes back to the step at once (WP-2140) |
| A long history opened at its first step, with the current one out of view | it opens at the current step, and follows it while it is in view |
| The Agent tab gave a run's title, History its steps, and neither named the other | one tab |
| Compare holds two fits, so three are compared by switching between them | **open**: the Table, sorted by Rwp, is all that shows three at once |
| "Not refined. No stage of the plan frees …, which is ticked" is cut off in the status bar after a return to a step whose ticks the plan does not free | **open**: seen at 1440 px, where the way out is the part that is cut |

### The maintainer's ruling on the views

[The review page](https://github.com/yue-here/rietx-review/blob/ae5401c9a007b03dd879b4396a75cc6f21ea26b4/2417/README.md)
asked whether the folded Graph can be read, and whether Timeline, Graph and Table are the right
names. He answered on 2026-12-28: "history tab is fine". Claude reads that as a yes to both.

### Two faults the maintainer met on 2026-12-28

He tried the add-on with a project of his own, and sent a picture.

| What he saw | Cause | Now |
|---|---|---|
| His notes stood above two checks the agent had made before them | A check adds no step. With no step between a note and a check, every note went above every check | Notes and the agent's rows carry one shared count, `seq`, and stand in the order they happened, in Timeline and Graph. The Table shows neither |
| The line said "Agent has read your note" over a note still marked `sent` | The state was of the last thing the agent read | The state is `read` only while no newer note waits |

The messages live in the window's memory only, so no stored format changes. Fits the agent made one
after another under one name are still one row, which stands where the first of them does.

He also asked for other words than "Agent is not listening", which say when a note is picked up. The
line is now "Agent checks notes when you message it". The wording is Claude's, at his request. It
takes two lines at 382 px, at all three text sizes.

## Settled by Claude

| Call | Grounds | The alternative |
|---|---|---|
| All the tries that left one step, and lead nowhere kept, fold into one row | the lead's brief gives "3 tries from here"; one row for each try would leave the length he was worried about | a fold for each try |
| A fold says "lowest Rwp", where the brief said "best" | `gui/STYLE.md`: the window calls no fit better or worse, and the lowest Rwp is not always the best model | "best 9.05 %" |
| A try is drawn under the row it left, out of time order | it holds the lanes at three; the Timeline has the order of time | git order, whose lanes grow with every return |
| A branch that folds because the person moved stays open until they fold it | nothing the person is looking at goes by itself (`gui/STYLE.md` principle 4) | fold it at once |
| A lone step that would fold is drawn itself | a fold of one row saves no room | fold it anyway |
| History is the last tab, with key ⌃9 | its label grows when an offer waits, and a tab after it moved 16 px (WP-2392's test) | keep it before a fixed tab |
| The Approval or Auto menu shows only while an agent is attached | it stands on the agent's line, which the brief gives an attached agent only. The command palette has both always | always at the head |
| The panel's least height is 393 px, from 369 | measured as WP-2409 did: one waiting row with its buttons, the note box and the action bar whole at the narrowest window | the old height, which cuts the row |
| A row's details open under it. This replaces the 440 px pane beside the list that he ruled on 2026-12-01 (WP-2211) for the wide bottom panel | the right panel has no room for both, and a run opens to its steps this way (Rule 5, *Convention*) | keep the pane, over the list |
| The value comparison takes the list's place unless the tab is 1100 px wide | his ruling of 2026-12-02, that a list squeezed beside it was "completely pointless" | open it in a dialog |
| "you left it" | it is what `print(attach())` already said | "accepted earlier" |
| Accept keeps its name on an answered offer | it does what Accept does | "Accept after all" |
| A new answer clears the reason given with the old one | the agent reads the two together | keep both |

## Non-goals

Comparing three fits at once. The status bar's cut.

## Tasks

- [x] History as a tab of the right-hand panel, with every route to it
- [x] Rwp and the buttons fixed at a row's right end, and the note wrapped; the sibling lists probed
- [x] Accept on a declined offer and on one left; the honest words
- [x] The walk, with its small finds fixed
- [x] The one-tab prototype, drawn and kept out of the branch
- [x] The maintainer's answer on one tab or two
- [x] One History tab with Timeline, Graph and Table, tried on a history of 60 steps
- [x] The maintainer's word on the three names
- [x] Notes and checks in the order they happened, and a line that speaks of the newest note
- [x] Main's Restore, kept settings and printed calls brought into the one tab

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_history_browser.py tests/test_gui_heavy_history.py tests/test_gui_agent_browser.py tests/test_gui_agent_modes.py tests/test_gui_agent_panel.py tests/test_gui_manual.py
npm --prefix gui test && npm --prefix gui run check
```

## Handover log

- **2026-12-28 (closed)** — The History tab is in main, and nothing is left to build here. PR #2593 merged
  on 2026-12-28 at 01:24 UTC. This closes the file (PR #PRNUM).

  *Checked.* Every task is ticked, main holds the merge, and the maintainer approved the tab the same
  day. The two rows marked **open** in § A first walk through it are non-goals here. The status bar's
  cut line went to [2378](2378-the-gui-swap.md)'s mailbox. Three fits side by side was asked for by
  nobody, and the Table sorted by Rwp shows them.

  *Next.* None.

- **2026-12-28 (ready)** — The maintainer has approved the tab, and two faults he met in it are fixed.
  PR #2593 is ready to merge. It replaces #2575, and #2537 is already in main.

  *Done.* Main at `fab5fd156` is merged in. What main gained in the same files is kept: a Restore that
  goes back to a step whole, the settings an answer keeps, and the printed calls. Notes and checks
  stand in the order they happened, and the agent's line speaks of the newest note, in new words.
  The manual's four pictures of History are retaken, since the first row has a Restore now.

  *Measured* (`[dev]` venv plus playwright, Windows x86-64, Python 3.12, with another session's suite
  on the machine for part of it): vitest 1385 passed; `svelte-check` 0 errors; the GUI's other Python
  files with the audit, docs, manual and portability files, 1190 passed and 1 skipped; the browser files that reach History, the agent, undo or proposals, 257 passed, 10 skipped and 5 failed. The 5 were three cases of the old Restore and a missing import in the tests, and with those fixed the six files concerned gave 79 passed.
  The manual built with warnings as errors. No full suite has run.

  *Gotchas.* Two messages with no step between them are ordered by `seq`, never by `id`: a note's `id` is
  its place in the list the agent reads from, and a row's is counted apart. A fit of the agent's that
  has ended is given its row before a note is sent, or the row would come after the note. The state `away` can
  follow `waiting` by a few seconds (`WAIT_GRACE`), so a browser test of the new words waits for it.

  *Not done.* The status bar's cut, and comparing three fits at once (§ A first walk through it).

  *Next.* The merge.

- **2026-12-23 (one tab)** — History is one tab with three views, on the maintainer's answer. The work
  is in draft PR #2593, which replaces #2575, holds its commits and sits on #2537.

  *Done.* The tab, the three views, the folding, the heavy history, the manual with its pictures
  retaken, the practice survey, and the pictures on [the review page](https://github.com/yue-here/rietx-review/blob/ae5401c9a007b03dd879b4396a75cc6f21ea26b4/2417/README.md).

  *Measured* (`[dev]` venv plus playwright, macOS arm64, Python 3.12, on the tree with main at
  `3567b5ee9` and #2537 at `2ae7eeb8e`): vitest 1316 passed; `svelte-check` 0 errors; the manual built
  with warnings as errors; CI's ruff, Vale, skill, table and rulebook steps clean. The fast
  suite, browser files included, ran on `2daa363c5`: 22 460 passed, 590 skipped, 36 expected failures
  and 6 failures. Four were this branch's and are fixed: the guide's page was over its length cap,
  which counts twice, a script wrote text without `newline=`, and a server test did not know `noted_by`.
  Two were cases that time the page. Both passed alone, at a load average of 25. The four files
  concerned were run again after the fixes, and no full suite has run.

  *Gotchas.* A person's view of History is kept in the settings, so a browser test that presses each
  control on a fresh page has to clear `history_view` between pages. The step-level lane layout in
  `gui/src/lib/history.ts` had no reader left and is removed. `next/historyGraph.ts` draws the lines.

  *Next.* The maintainer's word on the three names.

- **2026-12-23 (handover)** — A person can read, compare and return to a step from the panel beside
  the fit, and an offer they turned down is one press from being theirs. The work is in draft PR #2575,
  which sits on #2537.

  *Done.* The first five tasks. The one-tab prototype was built in a scratch copy of `gui/` and is
  in no commit.

  *Measured* (`[dev]` venv plus playwright, macOS arm64, Python 3.12, on the tree with #2537's head
  `be5654860` merged in): vitest 1305 passed; `svelte-check` 0 errors; the GUI's 25 browser files, with one
  failure, a wall-clock case that passed when run again (below); the manual built with warnings as errors; CI's ruff, Vale, skill
  and table steps clean. This WP adds 9 browser cases in `tests/test_gui_history_browser.py`
  and 2 cases in `tests/test_gui_agent_modes.py`. The browser cases skip without playwright.

  The fast suite, browser files included, ran on `7f57d0fbd`: 21 701 passed, 590 skipped, 36 expected
  failures and 3 failures. One was `gui/STYLE.md` naming a pixel width, fixed here. One was the
  late-body refusal that #2537's final head `0d4989d73` fixes. One was a dialog that took over 5 s to open
  under load. All three pass on the tree with that head merged in, where the attach, agent, server and
  History files also gave 448 passed and 1 skipped. No full suite has run on that tree.

  Later that evening #2537's final head `2ae7eeb8e` was merged in, and main at `3567b5ee9` with it.
  On that tree the 24 files where the branches meet gave 736 passed, 11 skipped and 2 failed, at a load
  average of 30. Both failures waited for a file dialog that New project opens. Both passed
  alone, and again in a run of their whole files. Vitest 1311 passed; `svelte-check` 0 errors. The fast
  suite was not run again.

  *Gotchas.* A branch leaves the built page out of its commits, so build it before a browser test
  (`npm --prefix gui run build`). `test_a_run_too_fast_to_see_is_held_and_then_answered` needs 480 ms
  between two frames, and it read 466 ms while other suites ran on the same machine.

  *For WP-2404's branch (#2550).* An offer made again has to blank `proposal_answer` and
  `proposal_reason`, and the page then shows it waiting. History shows the title under a row while
  the step's `label` equals its `proposed` note, so the new reason goes to both. This branch did
  not touch `history_propose`. In `attached.py` it changed two comments and no text an agent receives.

  *Next.* The maintainer's answer on one tab or two.

- **2026-12-23** — filed by a ghostshift runner from the maintainer's own trial of the window with an
  agent. No open WP owned the Agent tab's rows or History's place.
