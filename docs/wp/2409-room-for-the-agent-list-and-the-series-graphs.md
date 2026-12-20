# WP-2409 — room for the agent list and the series graphs, and an agent that has gone

Milestone: agent-access · Status: 🔄 2026-12-20 — claimed by @yue-here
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
   `attach()` chooses only among windows a person works in, and every list of windows names a
   watch window as watching. `attach(project=<a watched .rex>)` refuses too, with the code
   `ONLY_WATCHED`. A watch window refuses every verb but its looking routes, so `copy_project`,
   `propose` and `working` would each raise after attaching. The program a watch window follows
   is the project's writer, so an agent works in a copy of the folder instead. Where the same
   project is also open in an ordinary window, that window is chosen.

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

- **2026-12-20** — filed from the WP-2408 trial. Nothing is built.
