# WP-2409 — room for the agent list and the series graphs, and an agent that has gone

Milestone: agent-access · Status: 🔄 2026-12-20 — item 4 fixed and items 1-2 re-measured (PR #2445); items 1-3 wait on the maintainer's visual ruling
Depends on: 2408 soft (found in the same trial)
Priority: P3 2026-12-20 — each costs a person a drag or a wrong reading, never a number; the maintainer put the list height to a later session

## Goal

The agent tab's list shows a whole proposal row at an ordinary window size. A watched series'
graphs get the width a pattern needs. The tab's head stops saying an agent is working once it
cannot know that.

## Context

**Source.** The trial of [WP-2408](2408-what-a-first-trial-of-the-agent-tab-found.md), 2026-12-20.
Each item changes what the page looks like, so each design goes to the maintainer with pictures
(his standing ruling: visual questions are his).

1. **The agent list is too short.** Its height depends on the window and on whether the
   console is open. Measured 2026-12-20 on merged main, the fap example with one waiting
   proposal and four other rows, in headless Chromium:

   | Window (px) | Layout | Console | List height |
   |---|---|---|---|
   | 968×1135 | side by side | closed | 815 px |
   | 968×1135 | side by side | open | 615 px |
   | 800×1135 | stacked | closed | 314 px |
   | 800×800 | stacked | closed | 147 px |
   | 800×800 | stacked | open | 47 px |
   | 1280×720 | side by side | open | 235 px |

   Below about 850 px wide the frame stacks the graphs above the panels (`frameStacks` in
   `gui/src/next/Frame.svelte`). In the 47 px case one row shows, and the waiting proposal and
   its Accept button are scrolled out of sight. A waiting proposal's row with its three buttons
   needs about 90 px. The note box and the Refine bar below take the rest. The maintainer,
   2026-12-20: "it's very narrow. flag it for improvement in a later session."
   *(Superseded in part 2026-12-20: this item first said the list got 57 px in a window 968 px
   wide and 1135 px tall. That size gives 815 px with the console closed.)*
2. **A watched series' graphs are a narrow column.** Under `rietx gui --watch` on a series, in a
   window 1228×900 px, the Pattern, Trends and Map graphs got about 440 px and the run table about
   780 px, with nothing stored in the page's settings, so this is the default split. The Trends
   key covered the Rwp plot's title, and the phase plot's title was cut to "LaB6 …".
   *(Superseded in part 2026-12-20: this item first said about 290 px and 900 px, measured in a
   narrower pane.)*
3. **An agent that has gone still reads as working.** An agent script that called
   `live.working(...)` and then crashed left the head at "Agent is working" for the 45 s it was watched, and nothing
   in the window would change it. `AgentDesk.state()` says what the window was last told, by
   design, and the head shows no time. The agent is a person's coding assistant, which runs many
   short scripts, so a script's process ending is not the agent ending. What the head should say
   after a long silence is a question for the maintainer.

4. **`attach()` counted a watch window as an open project.** With `rietx gui some.rex` and
   `rietx gui --watch some_runs_folder` open on one state folder, `attach()` with no project
   raised "several rietx windows match" and listed the runs folder as a project (measured on
   main after PR #2444). A watch window records its folder under the same `project` key, and
   `/api/version` said nothing else about it. Fixed here: `/api/version` carries `watching`,
   `None` in a window a person works in and `"project"` or `"folder"` in a watch window.
   `attach()` chooses a person's window first. It falls back to a watch window over a project
   only where no other window matches, since WP-2391 built that on purpose: a script reads a
   watched project, and its `propose` is refused with the `WATCHING` code, naming the one
   writer. So `attach(project=<a watched .rex>)` does not refuse. A watched folder of runs holds
   no project and is never chosen: `attach(<that folder>)` raises `NO_PROJECT`. Every list of
   windows names a watch window as watching.

## Non-goals

The defects WP-2408 fixed.

## Tasks

- [ ] Item 1: measure the list at the sizes the layout tests use, and put two designs to the
      maintainer with pictures
- [ ] Item 2: the same for the series split under `--watch`, and the Series workflow beside it
- [ ] Item 3: put the question to the maintainer, with what each answer would show
- [ ] Build what he rules, with browser tests that measure ink against room
- [x] Correct items 1 and 2's measurements: the list's heights by window size, and the
      series split at 1228×900
- [x] Item 4: `attach()` passes over a `--watch` window and names it as watching, with a test
      in `tests/test_gui_attach.py`

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_agent_browser.py tests/test_gui_layout_browser.py tests/test_gui_watching_series.py tests/test_gui_attach.py
```

## Handover log

- **2026-12-20** (second session) — An agent can now find the person's window while a
  `rietx gui --watch` window is open beside it. Before this, `attach()` counted a watch window
  as an open project and refused with "several windows match". It now passes over a watch
  window, and every list of open windows it prints marks one as watching. Items 1 and 2 now
  carry the right numbers. The agent list is short only in a stacked window with the console
  open, where it falls to 47 px. Nothing visual was designed or settled.
  - *Done.* `GET /api/version` carries `watching`: `None` in `GuiSession.version`, `"project"`
    or `"folder"` in `WatchSession.version`, beside `taken_over`. `attach()` chooses a person's
    window first and a watched project only where nothing else matches. A watched runs folder
    is never chosen (`NO_PROJECT`). With only watch windows recorded and none readable, the
    `NO_OPEN_GUI` message lists them under "Watching only". One sentence in the manual
    (`reference/gui-power.md` § An agent beside the window). WP-2405's `### Inherited` got a
    note, since a listing verb reads the same records.
  - *Revised mid-session.* The first version refused a project open only in a watch window,
    under a new code `ONLY_WATCHED`. The fast suite then failed
    `test_gui_watching.py::test_a_script_reads_a_watching_window_and_cannot_propose_to_it`:
    WP-2391 lets a script attach to a watch window and read it, and refuses only its
    `propose`. My premise that every verb fails there was wrong: `copy_project(into=...)` and the
    reads work. That WP-2391 choice was a session's, not a ruling, so it counts as evidence.
    It is coherent, so it stays, and a watch window became the fallback. No new code remains.
  - *Settled by Claude, blind-checked* (`docs/rulings.md` funnel step 3). (1) A field on
    `/api/version`, rather than a second `/api/project` call or the path's shape: the path
    cannot tell `--watch some.rex` from `some.rex`, and `taken_over` is the convention (Rule 5).
    The checker picked the same; it had read the implementation while checking premises, and
    said so. (2) A watched project is the fallback, and a watched runs folder raises
    `NO_PROJECT`. The first check weighed a refusal on a wrong premise, so this call was checked
    again; see *Second check*.
  - *Measured.* Reproduced first with two real processes on one state folder
    (`rietx gui some.rex --port 8741 --machine`, `rietx gui --watch runs --port 8742
    --machine`). After the first fix, `attach()` returned `some.rex`. The new test fails when the
    preference is removed (checked). Item 1's table and item 2's widths were
    measured by the session that started this one, and are quoted as given.
  - *Gotcha.* In one process, every served window writes the same record `<pid>.json`, so the
    test copies each watch window's record out under its own name before serving the next.
  - *Review.* `/code-review high --fix` found nothing.
  - *Next.* Items 1-3 wait on the maintainer, with pictures. Start with item 1's table: the 47 px
    and 147 px rows are the cases a design must fix.

- **2026-12-20** — filed from the WP-2408 trial. Nothing is built.
