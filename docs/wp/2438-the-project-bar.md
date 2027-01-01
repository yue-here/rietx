# WP-2438 — the project bar

Milestone: agent-access · Status: ✅ 2026-12-31
Depends on: 2437

## Goal

A collapsible bar at the window's left lists the projects in a folder, with the state of each. One
click opens one. Under a project are the agent's working copies and the project's files.

## Context

The maintainer, 2026-12-30: "my initial thought is a collapsable left bar, which is consistent with
modern IDE design. perhaps tabs (above or left) for individual projects." Of an explorer, on
2026-12-19: "what they want to see is an overview of the project. But sometimes that's grounded by
knowing what's happening to the files." The milestone's record adds that the explorer "does not
organise the person's folder" (`docs/milestones/agent-access.md` § Many patterns).

In an IDE the left bar lists files, because a file is what one opens. In rietx one opens a project,
so the bar lists projects. The survey is `docs/practice.md` § A list of projects beside the work.

### The design

```
┌──────────────────────────────────────────────────────────────────┐
│ [▤] [◧] Refinement ▾   FAp_1100C ▾                       [⚙] [◨] │
├──────────────────┬───────────────────┬───────────────────────────┤
│ Projects       + │ Pattern  Peaks …  │ Parameters  Interactive … │
│                  │                   │                           │
│ Apatite tray     │                   │                           │
│ › FAp_900C 9.41 %│                   │                           │
│ ⌄ FAp_1100C 8.95%│      graphs       │          model            │
│    Strain… 3/5   │                   │                           │
│    › Files       │                   │                           │
│ › FAp_Sr10 not … │                   │                           │
│                  │                   │                           │
│ Elsewhere        │                   │                           │
│ › LaB6     6.20 %│                   │                           │
└──────────────────┴───────────────────┴───────────────────────────┘
```

1. **The button** is the first thing in the top bar, a folder icon left of the graphs toggle. It
   never moves. `+` in the bar's head opens New project.
2. **The rows.** Every `.rex` directly inside the listed folder, in name order with numbers read as
   numbers (`900C` before `1000C`). Below them, under `Elsewhere`, the recent projects from other
   folders. The open project's row carries the current mark. No number is coloured, and nothing sorts
   by Rwp, since Rwp across different patterns ranks nothing.
3. **One line a project**: the name, and at the right one state, the first of these that holds.

   | State | When |
   |---|---|
   | `Not found` | a recent project whose folder has moved |
   | `fitting 2/6` | a fit is running on it: the stage and the count |
   | `In use` | another program writes it (`_writer.other_writer`) |
   | `agent 3/5` | while folded, an agent is fitting a copy of it; `agent 2 fits` for several (2026-12-31) |
   | `1 offer waits` | an agent's proposal in its history has no answer |
   | `8.95 %` | the Rwp of the head's fit |
   | `not fitted` | none of these |

   The hover gives the folder, the phases and when it was opened. A head edited after its fit shows
   the last fit's Rwp, and the hover says so.
4. **Under a project**, folded until opened: the agent's copies, each with its title and progress,
   then `Files`, folded too. Files are the pattern, the exports and a saved series' patterns. The
   package's own files are left out (`project.json`, `history.jsonl`, `peaks.json`, `live/`, locks). A
   click on a file shows it in the platform's file manager. Two levels, and no more.
5. **The width.** The bar docks where it, the graphs' floor and the model's opening width all fit.
   Below that a bar left open hides, and comes back when there is room. A click or the shortcut
   floats it there over the graphs. It closes on a pick, Esc or the button, and moves nothing
   underneath (2026-12-31). The one-column window follows the same rule.
6. **Hover.** While the bar is closed, resting the pointer on its button floats the panel, at every
   window width. It stays while the pointer is on the button or the panel. It closes when the pointer
   leaves both, on Esc, or on a pick. Nothing underneath moves. A click on the button keeps the
   panel where it fits, and elsewhere floats it until it is put away.
7. **Its state.** Closed at first launch. Open or closed is kept with the person's settings, and
   changes only where the bar can dock. A panel that floats is not kept.

Measured on the real page at the default density, 2026-12-30, with a 236 px bar:

| Window | Bar | Graphs | Atom table |
|---|---|---|---|
| 1440 | closed | 597 | whole |
| 1440 | docked | 382, the floor | whole |
| 1280 | docked | 382 | 661 of 791 px shown |
| 1280 | floating | 487, partly covered | whole |
| 1920 | docked | 841 | whole |

So the docking width at that density is 236 + 382 + 785 = 1403 px. Compute it from
`gui/src/lib/resize.ts`'s floors and `MODEL_DEFAULT`, never write it down.

### Ruled

The maintainer, 2026-12-30, on the review page "Project bar options" (an artifact private to the
maintainer's account): "go with your leans. extra note: hovering over the button should float the
project panel, like the hover over in claude desktop."

1. **Placement**: the bar as above. A strip of project tabs, and the same list dropping from the
   project's name, were the alternatives.
2. **One line for each project.** The alternative was a second line naming the phases.
3. **The shortcut is ⇧⌘E**, VS Code's key for its Explorer, and ⌘B stays with the graphs. The blind
   check had picked ⌘B for the bar.
4. **Hover floats the panel** (item 6 of the design).

The maintainer, 2026-12-31, on pictures of the three parts, paraphrased:

5. **A bar left open hides where it cannot dock**, at the start too, and comes back by itself. The kept
   choice stays. Hover, a click and the shortcut still float it.
6. **A row's tooltip stands right of the bar**, level with its row, and over no other row.
7. **A folded project says that an agent is fitting a copy of it**, as `agent 3/5`, after `In use` and
   before a waiting offer.
8. **A copy's long title stays cut**, with the whole in the tooltip.
9. **A watching window leaves the model out of the docking width**, so its list docks at 1280 px.
10. **A run nobody named goes by its start time** in place of the folder's name, to the second.

### Settled

Settled by Claude on 2026-12-30 under the grounds named, checked blind by a fresh agent. Record a
reversal here.

| Call | Grounds | The alternative |
|---|---|---|
| Name order | opening a project moves it to the head of the recent list, so recency order would move the rows under the pointer (`gui/STYLE.md` principle 4). The checker agreed | most recent first |
| The open project's folder, then recents | no set-up, and it shows projects the recent list cannot. The checker agreed | recents alone; a folder the person picks |
| A click in the bar keeps the listed folder. File > Open, Open recent, New and a launch change it | the checker's: otherwise a click under Elsewhere replaces the whole list | the list follows every open |
| Hover opens after the tooltip's delay (`lib/tooltip.ts:TIP_DELAY_MS`), and a short grace covers the way from the button to the panel | a pointer crossing the top bar must not open it, and WCAG 2.1 § 1.4.13 asks that hovered content can be reached and dismissed (recall). Not checked blind | open at once |
| Hover is for a mouse. Focus alone does not open the panel, and Enter or the shortcut does | hover styles apply only where the device hovers (`gui/STYLE.md` § Components), and a person tabbing past should not meet a panel. Not checked blind | open on focus too |
| The panel takes the place of the button's tooltip | both would open at one spot. The tooltip still shows while the bar is docked. Not checked blind | both |
| One click opens | the start screen and Open recent do this, and so does VS Code. Unapplied edits come back from the recovery copy | a double click |
| A run greys the other rows, with the reason on hover | the File menu and the start screen do this today. The first draft offered a second window instead, and the checker's convention argument won | a second window |
| Floating below the docking width (replaced by ruling 5: a bar left open hides there, and floats only when called up) | the atom table is fully visible by default (`gui/STYLE.md`). The maintainer took it with the placement | docked at every width, as in VS Code |
| No bar on the start screen | it lists the recent projects already | the bar there too |
| No rename, move or delete | a project another program writes may not be moved, and a delete is destructive. File does the first two for the open project | a file manager |
| No filter box | no case needs one yet | a filter above the rows |

### The seams

- **The listing** is one new `GET` route over a `GuiSession` method. It takes no path from the
  request. The session holds the listed folder, which is the parent of a project it opened. A
  project outside the home folder can be opened today while `/api/fs` refuses its folder, so
  `_browsable_folder` is not the gate here. Do not walk into subfolders.
- **Each row's Rwp and offers** come from its `history.jsonl`. Reading one of 8-10 steps (78-94 kB)
  took 1.2-1.8 ms. Cache each row on the files it reflects, as `runs.read_run(cache=)` does. A file
  that does not read gives a row with no state, never a failed listing. Reading takes no claim and
  writes nothing.
- **The poll** runs while the bar is open and carries an `ETag`, so no row holds a field computed
  from the clock (WP-1427).
- **Running fits** come from `runs.discover`, `runs.project_of` and `runs.liveness_of`.
- **An agent's copies** live in a temporary folder this window made (`GuiSession._copies`), and
  `_agent_reset` forgets it when another project opens. With one-click switching a person would click
  away from a running agent and come back to nothing. The session keeps each project's folder and
  desk while the window lives. Check first what `agents_project` tells an agent whose project is no
  longer the open one.
- **Opening** is `project_open`, with its 409 while a run is in flight and its `PROJECT_IN_USE`
  question. `Frame.svelte`'s `open()`, `opened()` and `offerRecovery()` are reused whole.
- **Showing a file**: `project_reveal` takes no path today. A new argument is checked by membership
  in the listing the session last served, never sanitised (`gui/CLAUDE.md` § Server and wire).
- **The row menu** (⋯ and right click) is the start screen's: Open, Remove from list, Locate…, and
  Show in File Explorer under its platform's name (`lib/filemenu.ts:revealLabel`).
- **A new route** is documented or excluded in `tests/test_gui_manual.py`, and a `POST` is refused in
  a watching window unless `watching.LOOKING` lists it.
- **House rules**: `Row pick` register, a tooltip on every control, icons in `lib/icons.ts`, the
  shortcut in `lib/keys.ts`, the rows in the palette through `lib/palette.ts:menuCommands`. The tree
  follows WAI-ARIA's tree view pattern for its keys.

The tier of what this adds: display choices of the page. None acts on a fit or reaches a result.

## Non-goals

- **Several projects live in one window**, and so project tabs. The run, the undo list, the event
  stream, the agent's desk and the writer's claim are each one for a session.
- A second window from the bar. Build it when the maintainer says he wants two projects live at once.
- Organising the person's folder, and any view of files outside a project.
- Comparing projects: a table of cells or fractions across them is the series' and batch's work.

## Tasks

Each part is a pull request of its own that leaves the window usable.

- [x] **A.** The bar, its rows and states, opening a project, docked, floating and on hover
- [x] **B.** Under a project: the agent's copies kept across a switch, and Files
- [x] **C.** In a `rietx gui --watch FOLDER` window the bar lists that folder's runs, and a pick shows
      one. A batch has no view today. The window stops following on a pick and offers Back to live
      (`gui/STYLE.md`). `show` picks a history step only, so picking a run is new server work
- [x] With each part: `gui/STYLE.md` § Layout and panels (the top bar's order), the manual's
      `gui-guide.md`, `gui-menus.md` and `gui-power.md`, and a review page before the close. The
      pictures went to the maintainer directly on 2026-12-31 and he answered, so no page was made
- [x] With each part: tests below, plus a timing of the listing on 200 projects of 50 steps each
- [x] Skill: none for A and B. Part C: 9d.2's line on `rietx gui --watch` now names the list. The
      advice to name runs with `label=` still holds, and matters more with a list

## Acceptance

Browser tests use real clicks (`tests/test_gui_project_bar_browser.py`, new). They skip in CI, so
run them by hand and quote the counts.

1. In a folder of three projects and one recent from elsewhere, the rows, order and states match the
   table above. Opening each by a click leaves the rows where they were.
2. An unapplied edit is offered back on returning to its project.
3. At the docking width the atom table is whole. One pixel below, the bar floats and no panel's box
   changes when it opens. A pick and Esc each close it.
4. Resting the pointer on the button floats the panel, and no panel's box changes. The pointer
   reaches a row and a click opens it. Leaving closes it. A pointer crossing the button without
   resting opens nothing. A click keeps the panel after the pointer leaves.
5. While a fit runs, the other rows are greyed, focusable and say why.
6. A broken `history.jsonl`, a moved project and a project outside the home folder each list without
   an error.
7. The listing changes no file, and an unchanged folder answers the poll with a 304.
8. Part B: a fit running in an agent's copy shows under its project after a switch away and back.

```sh
.venv/bin/python -m pytest tests/test_gui_server.py tests/test_gui_manual.py tests/test_gui_project_bar_browser.py tests/test_gui_layout_browser.py tests/test_gui_agent_browser.py
npm --prefix gui test && npm --prefix gui run check
.venv/bin/python -m ruff check src tests examples
```

## References

`docs/practice.md` § A list of projects beside the work.

## Handover log

- **2026-12-31 (the six answers)** — closed. The maintainer looked at the three parts and answered the
  six open looks (§ Ruled, 5 to 10). They are in PR [#2763](https://github.com/yue-here/rietx/pull/2763).

  The bar no longer covers a graph unless the person calls it up. Its tooltips no longer cover the next
  row. A folded project shows that an agent is at work in it. In a watching window the list stands beside
  the graph on a 1280 px screen, and runs nobody named can be told apart.

  *Done.* The kept choice and the called-up panel are two states in `Frame.svelte` (`barOpen`,
  `barCalled`), and a click or a pick in a narrow window changes only the second. `lib/tooltip.ts`
  places a tooltip clear of the whole column marked `data-tip-side`, and wraps it into the room right of
  it. `watching.py:_called` tells a name the recorder made up from one given with `label=`. A
  `label=` equal to the folder's own name reads as none, and inside a project so does any label ending in
  `.rex`, since a renamed project's older runs carry its old name. A long name is cut to its first
  letters, then the time, and never the state. The tooltip has the whole.

  *Checks.* Windows 11, Ryzen 9 3900X, venv `[dev]` with playwright, on main `1525a9e54e` merged in.
  Browser suites on the built page 581 passed, 10 skipped. The other GUI suites with runs, docs, help, manual, skill
  and portability 1602 passed, 9 skipped. vitest 1545, svelte-check and ruff clean. No measured number can move. The
  built page is not in the branch. Part B's CI had failed on one test: `gui-guide.md` was 5 characters
  over its 50 000. The bar's section is cut in both parts, and the page has little room for the next one.

  *Review.* `/code-review high` on the diff of the six answers gave eight findings, all fixed: the
  Locate dialog went with a bar that hid, a renamed project's old runs read as named, a run with no
  `meta.json` lost its label, the day's change at midnight left yesterday's runs undated, the keyboard's
  place was lost on widening, a called-up bar came back after Close, a long time cut the name and pushed
  out the state, and milliseconds showed in a tooltip. The midnight change has no test.

  *Settled by Claude*, checked blind:

  | Call | Grounds | The alternative |
  |---|---|---|
  | Several copies fitting: `agent 2 fits` | the checker's, and `3 offers wait` counts the same way. The author's pick was the newest copy's count, which hides the others | `agent 3/5` of the newest |
  | A click, a pick or Esc in a narrow window leaves the kept choice as it was | ruling 5. The checker agreed | the click saves open and closing saves closed, as before |
  | A run nobody named inside a project says `FAp, 14:02:10`, and a long project name is cut before the time | the project says which specimen, and the folder's name says nothing. The checker agreed, and asked for the cut and for runs of one second to differ: they show milliseconds | the time alone |
  | While a series is on screen the watching window needs 1088 px to dock, and 618 px for a fit | ruling 9 rests on there being no model pane, and a series has its table there. A lean, which the checker shared. It would show him this one: between those widths the bar hides as the view goes to a series | 618 px always; 1088 px always |

  *Not among the six answers*, so both stay as built: `Remove from list` only under Elsewhere and on a
  project that moved (part A's second question), and the order and words of the run rows (part C's first).

  *Next*: nothing here. `rietx watch` misses the newest runs of a folder past 500 (part C's entry), and
  no WP owns that.

- **2026-12-31 (part C)** — part C is done, in PR [#2763](https://github.com/yue-here/rietx/pull/2763), stacked on #2762. The code of this WP is
  complete. It stays open for the review page and the maintainer's look at the three parts.

  A person watching a batch can now see every run of it, where each one stands, and look back at a
  finished one while the rest go on. Before this, a window on a folder showed the newest run and had
  no way to another. A pick holds until `Back to live`, and the bar at the top counts the runs that
  started since. The window still writes nothing and starts nothing.

  *Done.* `GET /api/watch/runs` over `WatchSession.run_list`. `POST /api/watch/show` takes `run`.
  `RunReader.every` finds the runs, so the list and the following read one set of folders. The page's
  words are `next/runbar.ts`, drawn by part A's `ProjectBar.svelte`. The window hears the events of
  every run in the folder, each with its run's id, and shows those of one. `/api/cancel` takes the id
  of the run the person was asked about, and refuses if another is on screen by then.

  *Not `runs.discover`*, which the job named. It takes a folder holding a `meta.json` for a single run
  and then lists none of its runs. It also stops at 500 runs, and the names sort so that the ones kept
  are the oldest. `rietx watch` lists with it, so past 500 it misses the newest runs. That is not
  fixed here, and no WP owns it. *(Both fixed 2026-12-31: WP-1427's handover log.)*

  *A sibling fixed.* The command palette, the export dialog and the recovery dialog took the keyboard
  only when nothing else had it (Svelte's `autofocus`). Opened by key from a row of the bar, the
  palette left what was typed to the row. `lib/focus.ts:takeFocus` gives all three the keyboard, and
  gives it back when they close.

  *Measured.* Windows 11, Ryzen 9 3900X, venv `[dev]` with playwright, finished records, one run of each:

  | Folder | Opening the window | The list, asked again | The 0.5 s look |
  |---|---|---|---|
  | 300 runs | 2.9 s | 0.07 s | 4 ms |
  | 1000 runs | 9.7 s | 0.22 s | 11 ms |
  | 200 projects of 2 runs | not timed | 0.11 s | 27 ms |

  Opening reads every record once, and that is most of its time.

  *Checks.* Same machine and venv. Browser suites on the built page 570 passed, 10 skipped. The other GUI suites
  with runs, docs, help, manual, skill and portability 1595 passed, 9 skipped. vitest 1542 passed, and
  svelte-check clean. New tests: 12 of the server (2 s together), 9 browser cases that CI skips, with a
  real batch fitting in another process, 7 vitest. No fast or full suite was run here: CI runs the
  first, and no measured number can move. The slow suite's trigger does not apply, since only
  `src/rietx/gui` changed. The built page is not in the branch.

  *Review.* `/code-review high --fix` found two faults, both fixed with a test each: the stray
  `meta.json` above, and old runs told in the Console as new when the run on screen was deleted.

  *Settled by Claude*, checked blind:

  | Call | Grounds | The alternative |
  |---|---|---|
  | Newest first. A run that starts while the pointer is on the list waits until it leaves, and a scrolled list keeps its place | `rietx watch` lists so, and no row may move under the pointer (`gui/STYLE.md` principle 4). The holding is the checker's | oldest first; name order, as the projects |
  | The folder's own runs, its `.rietx/runs/`, and those of the projects directly inside it, and the window follows the same ones | a batch that saves projects would show an empty list. The checker agreed | the first two alone; every folder below |
  | `Stop` stops the run on screen, and the question names it by id | following can move on while the question is up. The checker agreed | the newest run always |
  | A click on the run being followed stays with it | a click says "this one". The checker agreed | do nothing |
  | `fitting 2/6`, `stopping`, `stopped`, `failed`, `unfinished`, `finished`, and blank where unknown | part A's words where they exist. A series gives its number of patterns, since its last Rwp is one pattern's | `abandoned` and `cancelled`, as `rietx watch` says |
  | The newest 500, with those still going and the one on screen, and a line counting the rest | `runs.MAX_RUNS`. The checker agreed | no limit |

  Not checked blind: the bar's open or closed setting and its shortcut are shared with the project bar.
  A window on one watched project has no bar.

  *Waits on the maintainer*, for the review page, beside parts A and B's four. All are looks:

  1. The rows' order and words above.
  2. At 1280 px the list floats over the graph. A folder's single fit has no model panel, so there is
     room to dock it. The one docking rule of the design was kept.
  3. Runs that nobody named all show their folder's name. Only the tooltip's start time tells them apart.

  *Next*: the review page with the seven questions. Then close.

- **2026-12-31 (part B)** — part B is done, in PR [#2762](https://github.com/yue-here/rietx/pull/2762),
  stacked on #2759. Part C is open.

  A person can now look at another project while their agent works, and come back to find its running
  fit, its rows and their notes where they were. Before this, one click in the bar made the window
  forget the agent. Under each project the bar lists the copies the agent works in, with how far a fit
  has got, and the project's own files. A click on a copy goes to the agent's work, and a click on a
  file shows it in the file manager.

  *What an agent was told after a switch* (the check § The seams asked for first). Every call but one was
  refused with 409 `OTHER_PROJECT`, so nothing of it reached the other project. Its fit runs in its own
  process and went on. Three things were wrong:

  1. The refusal said "attach() again to see what it has". That gives the agent the other project,
     and its next copy is of that one.
  2. `propose` named no project. It was refused by comparing the two histories, and a copy the person
     had saved of the first project shares its first steps. The offer landed there.
  3. The window forgot the copies' folder, the notes and the rows, so a fit still running was shown
     nowhere on return. A wait that ended because of the switch marked a note as read and gave it to nobody.

  *Done.* The desk (`gui/agent.py:AgentDesk`) holds the copies, and `GuiSession._desks` keeps it for each
  project left, matched on return by the history's header, so a project made anew in the same folder is
  another one. `propose` names its project in the address, which an older window ignores. The refusal
  now says that the copy is safe, that the fit goes on and that the person has to open the project
  again. `GET /api/projects` gives each row its `copies`, and its `files` where `?files=` names the row.
  `project_reveal` takes what those listings gave and nothing else. The page's tree is
  `next/projectbar.ts:treeRows`.

  *Roles.* Part A's `tree`, `group` and `treeitem` fit. The rows are drawn flat, so each now says its
  `aria-level`, `aria-posinset` and `aria-setsize`. Right unfolds and then goes in. Left folds and then
  goes out.

  *Measured.* Windows 11, Ryzen 9 3900X, venv `[dev]` with playwright. 200 projects of 50 steps, one of
  them with 20 copies and its files asked for, two runs: the first listing took 4.0 and 4.4 s, a poll with
  nothing new 0.06 to 0.07 s, one after a project changed 0.08 s. The answer is 70 kB.

  *Checks.* Same machine and venv. Browser suites on the built page 561 passed, 10 skipped. The other
  GUI suites with docs, help, manual and portability 1288 passed, 1 skipped. vitest 1535 passed, and
  svelte-check clean. The 18 tests that parts A and B add to the two server files take 11 s here. No fast or full
  suite was run here: CI runs the first, and no measured number can move. Reader output is unchanged.
  The slow suite's trigger does not apply, since only `src/rietx/gui` changed. The built page is not in the branch.

  *Review.* `/code-review high --fix` found two faults, both fixed. A project renamed while open refused its
  agent's proposals (`AgentDesk.was_at`). A switch in the middle of a stop or a proposal could reach the
  other project's agent. The stop has a test, and the proposal half has none.

  *Settled by Claude*, checked blind. The checker agreed on each:

  | Call | Grounds | The alternative |
  |---|---|---|
  | A click on a copy opens its project with History up | the live curve, Stop and Accept are there. A copy is the agent's scratch, and a fit in it holds it | show its folder, as a file's row does; open the copy itself |
  | Every copy that still exists is listed, oldest first | an answered copy is not a finished one, since an agent can propose from it again, and no row moves or goes | only those with a fit running |
  | The desk is kept over File > Close too, with the mode back at Approval | Close says nothing is lost, and the agent's fit goes on | drop it at Close, as before |
  | What is unfolded is kept while the page lives, and not in a setting | `gui/STYLE.md`: a disclosure keeps its state. A panel's fold is a view choice (WP-2123) | keep it with the person's settings |

  Not checked blind: a copy's row gives `3/5` without the word, as § The design draws it. A file's row says
  `pattern`, `export` or `series` at its right.

  *Waits on the maintainer*, for the review page, beside part A's two:

  1. While a project is folded, its row does not say that a fit runs in an agent's copy of it. The design
     gives `fitting 2/6` to a fit on the project itself. The person sees the other only after unfolding.
  2. A copy's title has room for about 14 letters in a 236 px bar. The tooltip gives the whole.

  *Gotchas.* A copy made with `copy_project(into=...)` is outside the window's folder, so the bar does not
  list it, and the window never drew its fits either. A project renamed on disk while another is open
  loses its desk. Exports in a folder inside `exports/` are not listed.

  *Next*: the review page with part A's and these questions, then part C.

- **2026-12-31** — part A is done, in PR [#2759](https://github.com/yue-here/rietx/pull/2759). Parts B
  and C are open.

  A person with a folder of projects can now see them all in the window, read where each one stands,
  and open another with one click. The list shows the last Rwp, a fit in progress, a waiting offer or
  a project in use, for projects this window has never opened. It stands beside the graphs in a wide
  window and floats over them in a narrow one. Resting the pointer on its button floats it at any
  width.

  *Done.* `GET /api/projects` over `GuiSession.projects`, whose rows `gui/projectlist.py` reads from
  each folder's own files and keeps until those files change. `next/ProjectBar.svelte` draws them, with
  its words, keys and docking width in `next/projectbar.ts`. `from_list` on `project_open` leaves the
  listed folder as it is. A row has no arrow yet, because nothing is under it before part B.

  *Measured.* Windows 11, Ryzen 9 3900X, venv `[dev]`, two runs. 200 projects of 50 steps (0.48 MB of
  history and five run records each):
  the first listing took 3.0 to 3.6 s, a poll with nothing new 0.06 s, and one after a project changed
  0.07 to 0.11 s. The answer is 60 kB.

  *Checks.* The bar's browser tests: 15 passed. Every GUI browser file, built page, `-n 6`: 424 passed, 10
  skipped. The other GUI files with the writer, portability, docs and help tests: 1267 passed, 5 skipped,
  and two failures that are fixed and pass (a style-guide marker, a line ending). vitest 1531,
  svelte-check and ruff clean. New tests: 11 of the server (10 s together, one run), 15 browser cases
  that CI skips, 15 vitest. The fast suite and the full suite did not run here: CI runs the first, and
  no measured number can move.

  *Review.* `/code-review high --fix` gave nine findings. Four were the bar's, and are fixed: a letter
  no row begins with reached the window's shortcuts (`r` refines); Esc in a text field closed the bar and
  left the edit open; ticking a refine box made the tooltip say the model had changed; and a refusal
  stayed after the project opened. Five were WP-2437's code. Its own review had found four of them.
  The fifth is left for that WP's owner: a refine box ticked while a late curve is still being
  computed drops the curve until the next fit.

  *Settled by Claude*, checked blind:

  | Call | Grounds | The alternative |
  |---|---|---|
  | A click on a second row while the first is still opening opens the second next | the last click is the one meant, and a browser test lost it. The checker agreed | ignore it |
  | A window on a scratch copy lists the original's folder, and the copy under Elsewhere, whose tooltip names the original | the original is not open, and the temporary folder holds one project. The checker agreed | mark the original as open |
  | A click elsewhere leaves a kept, floating bar open | the design names a pick and Esc. The checker agreed, as a lean | close it, as a menu does |

  *Waits on the maintainer*, for the review page:

  1. A bar kept open in a wide window floats over the graphs when the window is narrowed, and again
     when the GUI starts in a narrow one. This is the design as written, with one stored state. The
     checker leaned to hiding it there and showing it again when the window widens.
  2. `Remove from list` is offered on a row under Elsewhere and on one that has moved. The start screen
     offers it on every row. A project in the listed folder would stay listed after it.

  *Gotchas.* At exactly the docking width (1403 px) the example's atom table shows every number, and
  7 px of its right padding are outside the panel. The same is so today without a bar at 1167 px.
  `*_browser.py` skips in CI and needs playwright in the venv and a built page. The built page is not
  in this branch. A test that finds the graphs toggle by its place counts one button more.

  *Next*: the maintainer's two answers above on a review page. Then part B, which starts by checking
  what `agents_project` tells an agent whose project is no longer the open one (§ The seams).

- **2026-12-30** — created, from a design round the maintainer asked for. A person with a folder of
  projects can now be shown what a bar for them looks like, what it costs in width, and what three
  choices were theirs. *Done*: three layouts drawn on the real page, the widths and opening times
  measured, practice read, twelve smaller calls checked blind. *Not done*: no code. Whether a person
  often wants two projects live at once is unknown, and it decides tabs. No open WP owned the
  explorer: the milestone's record said it "has no part yet". The
  maintainer answered the same day (§ Ruled) and added the hover. *Next*: WP-2437, then part A.
