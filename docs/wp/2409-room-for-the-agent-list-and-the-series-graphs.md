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

1. **The agent list is too short.** In a window 968 px wide and 1135 px tall, the list got 57 px of
   height. A waiting proposal's row with its three buttons needs about 90 px, so its title was cut
   off under the tab's head. The note box and the Refine bar below take the rest. The maintainer,
   2026-12-20: "it's very narrow. flag it for improvement in a later session."
2. **A watched series' graphs are a narrow column.** Under `rietx gui --watch` on a series, in a
   window 1228 px wide, the Pattern, Trends and Map graphs got about 290 px and the run table about
   900 px, with nothing stored in the page's settings, so this is the default split. The Trends key
   covered the Rwp plot's title, and the phase plot's title was cut to "LaB6 …".
3. **An agent that has gone still reads as working.** An agent script that called
   `live.working(...)` and then crashed left the head at "Agent is working" for the 45 s it was watched, and nothing
   in the window would change it. `AgentDesk.state()` says what the window was last told, by
   design, and the head shows no time. The agent is a person's coding assistant, which runs many
   short scripts, so a script's process ending is not the agent ending. What the head should say
   after a long silence is a question for the maintainer.

## Non-goals

The defects WP-2408 fixed.

## Tasks

- [ ] Item 1: measure the list at the sizes the layout tests use, and put two designs to the
      maintainer with pictures
- [ ] Item 2: the same for the series split under `--watch`, and the Series workflow beside it
- [ ] Item 3: put the question to the maintainer, with what each answer would show
- [ ] Build what he rules, with browser tests that measure ink against room

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_agent_browser.py tests/test_gui_layout_browser.py tests/test_gui_watching_series.py
```

## Handover log

- **2026-12-20** — filed from the WP-2408 trial. Nothing is built.
