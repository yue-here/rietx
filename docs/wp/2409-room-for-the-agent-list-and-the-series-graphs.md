# WP-2409 — room for the agent list and the series graphs, and an agent that has gone

Milestone: agent-access · Status: ✅ 2026-12-21 — items 1a, 1b, 3 and 4 merged (PRs #2445, #2446); item 2 is WP-2411
Depends on: 2408 soft (found in the same trial)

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
   `attach()` never chooses a watched folder of runs, which holds no project:
   `attach(<that folder>)` raises `NO_PROJECT`. A watch window over a project still counts,
   since WP-2391 built that on purpose: a script reads a watched project, and its `propose` is
   refused with the `WATCHING` code, naming the one writer. So `attach(project=<a watched .rex>)`
   does not refuse. Beside a person's window on the same project the person's window is chosen,
   as both show the same data and only it takes a proposal. A watch window on another project
   is another reading, so a bare `attach()` still raises `SEVERAL_OPEN` (Rule 1: an open choice
   is surfaced). Every list of windows names a watch window as watching.

**The ruling, 2026-12-21.** The maintainer, answering a decision brief from the session that
ran the trial (relayed to this session): "Go with your leans". What he approved, in the brief's
words: (1a) a short window shows one pane at a time: when the frame is stacked and too short for
both, the top bar's graphs and model toggles act as a switch, the height threshold computed from
the floors already declared; vertical tab rails and icon-only tabs rejected. (1b) The status bar
names a waiting proposal whose row is out of view, widening STYLE.md's "the Agent tab is off
screen" rule; sticking the row to the list's edge and a minimum list height rejected. (3) The
head keeps its words and adds their age after about a minute ("Agent is working · last heard
6 min ago"), with no "may have stopped" state; the page computes the age from `since`, and the
server row carries no clock (WP-1427). The brief's precedents: Claude Desktop and Material for
1a; Jupyter's "unknown", GitHub Actions' "lost communication" and MCP tasks' `lastUpdatedAt`
for 3. The approval covers those three designs. What this session infers beyond them is marked
"inferred" in `gui/STYLE.md` and in the handover entry.

## Non-goals

The defects WP-2408 fixed.

## Tasks

- [x] Item 1: measure the list at the sizes the layout tests use, and put the designs to the
      maintainer (ruled 2026-12-21, below)
- [x] Item 1a: a stacked window too short for both panes shows one, the top-bar toggles acting as
      a switch; the height threshold computed from the declared floors
- [x] Item 1b: the status bar names a waiting proposal whose row is scrolled out of view
- [x] Item 2: the series split under `--watch` — moved to
      [WP-2411](2411-a-series-graphs-get-the-width-they-need.md) at the maintainer's request, 2026-12-21
- [x] Item 3: the head keeps its words and adds their age after about a minute
- [x] Each built item has a browser test that measures ink against room at 800×800 (Console
      closed and open) and 800×1135, and the maintainer has seen pictures before merge
- [x] Correct items 1 and 2's measurements: the list's heights by window size, and the
      series split at 1228×900
- [x] Item 4: `attach()` passes over a `--watch` window and names it as watching, with a test
      in `tests/test_gui_attach.py`

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_agent_browser.py tests/test_gui_layout_browser.py tests/test_gui_watching_series.py tests/test_gui_attach.py
```

## Handover log

- **2026-12-21** (the close) — The Agent list keeps a whole row at every window size, and its head says
  how old its words are. The maintainer saw the pictures and answered "Approve as built", and PR #2446
  merged. The series graphs' width is its own piece of work now, WP-2411, as the maintainer asked.
  Next: nothing here.
- **2026-12-21** (the build) — The three designs the maintainer approved on 2026-12-21 are
  built, in PR #2446, and wait for his look at the pictures before merge. A stacked window too
  short for both panes now shows one, and the top bar's toggles switch between them. At
  800 × 800 with the Console open the Agent list no longer shrinks to 47 px: the graphs show,
  and the status bar names the waiting proposal. A waiting row scrolled out of the list is
  named there too. After a minute without news the head says how old its words are. Item 2,
  the series split under `--watch`, is not covered by the ruling and is untouched.
  - *Done.* Item 1a (`lib/resize.ts:frameShort`, `MODEL_MIN_HEIGHT_BY_DENSITY`, Frame's
    `short`/`shortPick`), item 1b (AgentPanel measures each waiting row's buttons against the
    list; Frame's `agentHidden`), item 3 (`agent.ts:heardAge`, a 5 s page clock). STYLE.md
    § Layout and panels has the three rules, tagged with the ruling and what is inferred.
    Built by two lanes; this session read both diffs and committed them.
  - *Review page.* https://github.com/yue-here/rietx-review/blob/096bb262e6274122a7ecfdfde89853687072169c/2409/README.md
    Before (`main`) and after, whole windows, at 800 × 800 (Console shut and open), 800 × 1135
    and 968 × 1135, plus the switch and the out-of-view case.
  - *Inferred, shown on the page for his eye.* The graphs show first in a short window (the
    model is the side panel, as for width, WP-2231). The person's last pick while short is
    kept. The model's height floor is measured at the narrowest stacked width: 405 px at the
    default density, so a wide stacked window switches about 110 px earlier than it must. The
    floor also holds outside the short case, so 800 × 800 with the Console shut splits 330 /
    405 px where it split 367 / 367. The age is added to "working" and "read" only, in whole
    minutes then hours. A comma joins it, under the 2026-12-09 rule against centre dots: the
    brief's example had a dot. A click on the out-of-view words scrolls the row into view.
  - *Found, not fixed.* At 800 px the status bar cuts its findings count to "indi" whenever
    the agent's words show: `.run` takes up to 50 % and `.offered` up to 45 %. `main` does the
    same with the Agent tab off screen; this branch shows the words more often. It is a layout
    choice, put to the maintainer as question 2 on the page (lean: the agent's words give way).
  - *Measured.* `[dev]` venv plus playwright, macOS arm64, after rebasing onto main at #2445's
    merge: the WP's acceptance browser files plus `test_gui_dist.py` and
    `test_gui_style_guide.py`, 94 passed (68 before the build in the three acceptance files);
    vitest 1237 passed; svelte-check clean. Fast suite on the same tree: 19556 passed, 569
    skipped, 31 xfailed, 1 failed, in 27 min beside no other suite. The failure was
    `test_no_control_on_the_rebuilt_page_moves_the_layout[700]`: a Plan-tab control's 3 s
    scroll timeout. Run alone it passes (both widths, 2 passed), and it passed in the
    94-test browser run above, so it is load. The five added cases cost 7.4 s locally, the
    agent file 5.9 s of it. Main moved between this run and #2445's, so no exact delta.
  - *Next.* The maintainer looks at the page. Then build his answer to question 2 if he picks
    A or B, decide item 2's fate (question 3), and merge #2446.

- **2026-12-21** — An agent can now find the person's window while a
  `rietx gui --watch` window is open beside it. Before this, `attach()` counted a watch window
  as an open project and refused with "several windows match". It now passes over a watch
  window, and every list of open windows it prints marks one as watching. Items 1 and 2 now
  carry the right numbers. The agent list is short only in a stacked window with the console
  open, where it falls to 47 px. Nothing visual was designed or settled.
  - *Done.* `GET /api/version` carries `watching`: `None` in `GuiSession.version`, `"project"`
    or `"folder"` in `WatchSession.version`, beside `taken_over`. `attach()` drops watched
    folders of runs, and drops a watch window whose project a person's window also shows. Naming
    a watched folder raises `NO_PROJECT`. With only watched folders recorded, the `NO_OPEN_GUI`
    message lists them under "Watching only". One sentence in the manual
    (`reference/gui-power.md` § An agent beside the window). WP-2405's `### Inherited` got a
    note, since a listing verb reads the same records.
  - *Revised twice mid-session.* The first version never chose a watch window and refused a
    project open only there, under a new code `ONLY_WATCHED`. The fast suite then failed
    `test_gui_watching.py::test_a_script_reads_a_watching_window_and_cannot_propose_to_it`:
    WP-2391 lets a script attach to a watch window and read it, and refuses only its `propose`.
    My premise that every verb fails there was wrong: `copy_project(into=...)` and the reads
    work. The second version made a watch window the fallback where no person's window matched.
    The second blind check picked differently, on Rule 1's written paragraph: a bare `attach()`
    with a person's window on A and a watch window on B leaves a choice open, and rietx surfaces
    one (`SEVERAL_OPEN`) rather than taking the likelier reading. A competent caller can mean B,
    such as a second agent asked to look at what the first is fitting. The checker's written
    ground decides under the funnel, so that is what landed. No new error code remains.
  - *Settled by Claude, blind-checked twice* (`docs/rulings.md` funnel step 3). (1) A field on
    `/api/version`, rather than a second `/api/project` call or the path's shape: the path
    cannot tell `--watch some.rex` from `some.rex`, and `taken_over` is the convention (Rule 5).
    The first checker picked the same; it had read the implementation while checking premises,
    and said so. (2) Which windows count, as above: the second checker's pick (e), adopted. It
    read item 4's Context, which then stated the fallback design, and said so.
  - *Measured.* Reproduced first with two real processes on one state folder
    (`rietx gui some.rex --port 8741 --machine`, `rietx gui --watch runs --port 8742
    --machine`). After the first fix, `attach()` returned `some.rex`. The new test fails when
    either rule is removed, the folder filter or the same-project preference (checked). Item 1's table and item 2's widths were
    measured by the session that started this one, and are quoted as given.
  - *Counts.* Fast suite on the final tree, `[dev]` venv, macOS arm64: 19217 passed, 590
    skipped, 31 xfailed, 16 min. The run before the second revision had 1 failed and 19216
    passed with the same 590 skipped, so passed+skipped is 19807 in both, the one added test
    included. Whether another session's suite ran beside them was not checked. The added test
    took 1.09 s locally.
  - *Gotcha.* In one process, every served window writes the same record `<pid>.json`, so the
    test copies each watch window's record out under its own name before serving the next.
  - *Review.* `/code-review high --fix` found nothing.
  - *Next.* Items 1-3 wait on the maintainer, with pictures. Start with item 1's table: the 47 px
    and 147 px rows are the cases a design must fix.

- **2026-12-20** — filed from the WP-2408 trial. Nothing is built.
