# WP-2417 — History in the right-hand panel, and an offer accepted after all

Milestone: agent-access · Status: 🔄 2026-12-23 — built and in review; one question is the maintainer's (§ For the maintainer)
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

### What was built

- **History is a tab of the right-hand panel**, between Text and Agent. Console and Report stay
  below. The palette, the shortcuts, the `?` note and the project's old panel state follow.
- **A row's words wrap and its right end does not move.** Rwp, Compare and Restore stand in one
  place in every row. A note runs under its step in at most three lines. Where the tab is under
  460 px wide, the two buttons take a second line at the same right edge.
- **A click opens a row in place**, with its whole note, its facts, and Make current and
  Compare values… as buttons. Both were in a right-click menu only.
- **An offer keeps Compare and Accept** after a decline or a Go back. Once the person's fit has
  moved on, a line says: "Accepting goes to this proposal's own fit. Your later steps stay in
  History." The agent reads the new answer from `wait_for_reply()`.
- **An offer accepted and then left reads "you left it"**. Go back no longer writes an answer,
  so the step keeps `accepted`, and the words come from where the person stands. The stored
  format and `Proposal.status` are unchanged. `print(attach())` says "was current, and they left it".

An offer that was left before this change still reads "declined", because its answer was
overwritten in the project's log. It has its Accept button all the same.

### Siblings of the moving buttons

Each list was given 400 characters of text in every row, with one unbroken word of 90, at 1440
and 382 px.

| List | Result |
|---|---|
| History, Graph and Table | fixed here |
| File menu › Open recent | a long project name ran out of both sides of a narrow window. Fixed: the name is cut, and the tooltip gives the whole path |
| Agent rows, Report, Console, recent projects on the start page | hold still |
| Series Results, and the series' file lists | read in the stylesheet only: their name columns are cut and never widen the table |
| Parameters, a phase's band | the space-group button follows the phase's name. Left as it is, because it belongs to the name, and the band's own buttons hold still |

### A first walk through it

A plan run, two offers, one accepted and one declined, a changed mind, three fits compared, a
return to an earlier one, and a second run.

| Where a person had to hunt | Now |
|---|---|
| Make current was in a right-click menu only | a button in the opened row |
| An answered offer had no buttons | fixed |
| Restore puts its values into Parameters as pending edits, on a tab out of sight | the list says how many edits wait and that Apply or Refine sets them |
| A long history opened at its first step, with the current one out of view | it opens at the current step, and follows it while it is in view |
| The Agent tab gives a turn's title, History its steps, and neither names the other | **open**: the one-tab question below |
| Compare holds two fits, so three are compared by switching between them | **open**: a list of Rwp is all that shows three at once |
| "Not refined. No stage of the plan frees …, which is ticked" is cut off in the status bar after a return to a step whose ticks the plan does not free | **open**: seen at 1440 px, where the way out is the part that is cut |
| Compare and Restore stand side by side, and only the tooltip says that Restore changes nothing yet | **open**: Restore is the first GUI's word |

## For the maintainer

**Two tabs, or one?** Built: History and Agent are two tabs. Drawn as a working prototype, and
not in this branch: one tab whose time-ordered list is the history. Runs, edits, offers and notes
are its rows, each opens to its steps, and each row and step has Compare and Restore. The agent's
status line and note box show only while an agent is attached. The prototype draws no branch lanes.
Pictures of today, the built version and the one-tab version are in `yue-here/rietx-review`,
folder `2417`.

## Settled by Claude

| Call | Grounds | The alternative |
|---|---|---|
| A row's details open under it. This replaces the 440 px pane beside the list that he ruled on 2026-12-01 (WP-2211) for the wide bottom panel | the right panel has no room for both, and the Agent tab opens its rows this way (Rule 5, *Convention*) | keep the pane, over the list |
| The value comparison takes the list's place unless the tab is 1100 px wide | his ruling of 2026-12-02, that a list squeezed beside it was "completely pointless" | open it in a dialog |
| Agent stays the last tab, so its key becomes ⌃0 and History takes ⌃9 | Agent's tab grows when an offer waits, and a tab after it moved 16 px (WP-2392's test) | History last, with room reserved for the count |
| "you left it" | it is what `print(attach())` already said | "accepted earlier" |
| Accept keeps its name on an answered offer | it does what Accept does | "Accept after all" |
| A new answer clears the reason given with the old one | the agent reads the two together | keep both |

## Non-goals

The one-tab version (§ For the maintainer). Comparing three fits at once. The status bar's cut.

## Tasks

- [x] History as a tab of the right-hand panel, with every route to it
- [x] Rwp and the buttons fixed at a row's right end, and the note wrapped; the sibling lists probed
- [x] Accept on a declined offer and on one left; the honest words
- [x] The walk, with its small finds fixed
- [x] The one-tab prototype, drawn and kept out of the branch
- [ ] The maintainer's answer on one tab or two

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_history_browser.py tests/test_gui_agent_browser.py tests/test_gui_agent_modes.py tests/test_gui_agent_panel.py tests/test_gui_manual.py
npm --prefix gui test && npm --prefix gui run check
```

## Handover log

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
