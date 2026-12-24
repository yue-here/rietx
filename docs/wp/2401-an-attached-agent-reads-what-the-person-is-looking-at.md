# WP-2401 — an attached agent reads what the person is looking at

Milestone: agent-access · Status: ✅ 2026-12-23 — `attach().view`; the window says what an agent sees, and the person can withhold it
Depends on: WP-2398 ✅ (the agent panel, PR #2413)

## Goal

An agent attached to an open window knows which range of the pattern and which row the person
has in view or selected, without the person typing a number, and without the person sending a
note first.

## Context

**Source.** Row A of WP-2390 § Follow-ons, filed when WP-2390 closed (2026-12-20). The
milestone is [agent-access](../milestones/agent-access.md). Its session 3 reads "What is this
peak?", met when "the agent knows which range or row the person means without being told a
number, answers from the fit on the screen, and changes nothing". Piece 3 of its order, "See and
point", names this work.

**What WP-2390 measured.** In its trial (2026-12-19) no agent could see the zoom the person
spoke of. One asked the server for `/api/state`, which does not exist. WP-2390 § The facts: what
the person has zoomed or selected is in the page alone.

**What WP-2398 built, and what it leaves** (checked on `87bb88cb1`). A note from the person
carries `Reply.two_theta`: the 2θ range in view when it was sent, or `None` at full zoom. That
covers a range the person sends with words, in the window's own box. Two things are left:

- **The selection.** A note carries no row: a selected peak, atom, parameter or point.
- **A read without a note.** `print(live)` and `AttachedGui` say nothing of the current view. An
  agent the person asked in a terminal, beside the window, cannot see what they are looking at.

**The seams** (read on `ac75008a5`): `src/rietx/gui/attached.py` (`AttachedGui`, its `__str__`),
`src/rietx/gui/session.py` (`GuiSession`), the route table in `src/rietx/gui/server.py`, and the
page under `gui/src/next/`. The page already holds the zoom and the selections. The server holds
neither.

**Rules that bind it.** The view is the page's state and changes nothing in the project, so it is
held in the server's memory and never written to `project.json` or the history. A route added
here is covered by the manual's route partition (`tests/test_gui_manual.py`). Milestone rule 2:
the agent reads it through the Python API, never through a second API.

**Tier.** No threshold, flag or automatic action. The page waits 300 ms after the last change
before it reports (`VIEW_SETTLE_MS`). That number is new judgement, borrowed from the Text tab's
wait. Any value a person cannot out-type would do.

### What was built

| Piece | Where |
|---|---|
| the page's report of what shows | `onScreen` and its effect in `gui/src/next/Frame.svelte`; `selectedPaths()` in the Params, Structure and Background panels |
| the route, for a page alone, and open in a `--watch` window | `POST /api/agent/view`, `GuiSession.agent_view` |
| the last report, in memory | `AgentDesk.view`, answered by `GET /api/agent/wait_for_reply?look=1`, the read that marks an agent attached |
| the line and its × on the status bar | `seesText` in `gui/src/next/agent.ts`, drawn by `Frame.svelte` from the server's answer to the report |
| withholding | `AgentDesk.shows`, on the server; `withhold` in the route; `View.withheld` |
| the switch | the Agent box in Settings, `agent_view` in the state directory's `settings.json`; `View.turned_off` |
| the read | `AttachedGui.view`, a `View` or `None`, and one line of `print(live)` |

### Settled by Claude

Checked blind by a `decision-check` agent (2026-12-23), which picked the same except where the
row says so.

| Call | Grounds | The alternative |
|---|---|---|
| Report what is on screen alone | "this" means what the person sees | the last selection, wherever it was made |
| The selections: picked values, atom, background point, picked peak, series pattern | each names something `attach()` can look up | the indexing candidate too, which `AttachedGui` cannot read. The check leaned to adding the history step being compared, since `result()` does not read it. Left out until a trial shows the mistake |
| Report always, attached or not | the first agent read is what marks an agent attached, so it would find nothing | only while attached |
| A `--watch` window accepts the report | it changes nothing in the project | refuse it |
| The page withdraws its view as it closes, and only its own | an unmeasured value is `None` (Rule 4) | keep the last one with its age |
| An atom row stays selected while the person is in another application | `gui/STYLE.md` clears a selection on Esc, × or a click elsewhere. Every other selection already stayed | leave it, and the agent never sees an atom |
| `selected_peak` and `pattern_label` | two blind Sonnet readers misread `peak` and `pattern`, the second as a `PatternData` | the short names |
| `two_theta`, though both readers asked for `two_theta_range` | `Reply.two_theta` has that name for the same thing | rename both |
| A note still carries no selection | this file's Non-goals leave the note box out, and the box would need new words on screen | **The check disagreed**: an agent reads a note after the view has moved. It goes to the maintainer (WP-2402 § Inherited) |

### What the person sees, and how they withhold it

This file asked the maintainer whether the window must say that an agent can see the view, or
offer a switch. Yue answered on 2026-12-23: "Check practice. Surely agentic IDEs and such have
established practice on this."

The survey, made by the shift's lead that day (`docs/practice.md` § Telling an agent what the
person is looking at): Claude Code's VS Code extension sends the selection by default, shows a
line count in the prompt box, drops one selection with an X, and has two settings that turn it off
for good. Its page was read again before it was cited. Zed and Copilot attach a selection by the
user's own act. Cursor's forum asks for an off switch. No shared term for the whole was found.

The place is Yue's too. The review page asked where the line goes, and Yue answered "Status bar"
(2026-12-23), so it stays as built. Yue was told that the fields `withheld` and `turned_off` keep
their names unless Yue objects.

The rest is settled by Claude under that practice. The alternative was a plain line and no switch.

1. While an agent is attached, the window says in a few words what the agent sees now.
2. An × there withholds that until the person selects something else.
3. A box in Settings turns it off for good. It is ticked by default. The agent's read then says
   that the person turned it off, and never looks like an empty selection.
4. The name `view` stays.

Withholding is the server's work: a withheld value reaches the agent by no route.
`test_no_route_an_agent_can_call_tells_what_is_withheld` walks every one.

Settled by Claude while building it. A `decision-check` agent picked the same in all seven it was
given. Its searches had shown it the built choice in five, so only the second row and the row on
stored values were checked blind. It would bring two to the maintainer, the line's place and the two
field names. Both are answered above.

| Call | Grounds | The alternative |
|---|---|---|
| The line is on the status bar, which Yue then chose | a selection in Parameters is on screen only while the Agent tab is not, and a `--watch` window has no Agent tab | the Agent tab's head, beside the sign that an agent is attached |
| It says what the server answered, never what the page sent | a line that disagreed with the agent's read would be worse than none | build it from the page's own state |
| Each field is withheld by itself, until it holds a different value | Claude Code's X: the count returns when the person selects different text. Leaving a tab and coming back is no new choice | any change shows everything again |
| The graph's name is not withheld by the × | it is no selection, and the setting covers it | withhold it too |
| Off also takes the 2θ range out of a note | the box says the range is not seen | the note keeps its range |
| `GET /api/agent` no longer carries the view | it marks no agent attached, so a read there would not raise the line | mark on that route, which the page itself calls |
| A stored value other than `true` means off, and a choice that cannot be written holds until the window closes | the error must fall on the private side | on |
| The fields `withheld` and `turned_off` | they say it in the line's and the setting's own words | one `status` word |

**Limits.** The setting and the × hold for a program that uses the routes. One that forges a
browser's `Origin`, or edits `settings.json`, can turn it back on, as with the other routes that
are the person's. A withheld peak is known by its 2θ, so fitting the peaks again can show it. A
zoom on the Map replaces a withheld zoom of the pattern. A note sent before the × keeps its range.

### For the maintainer

- The names of the class `View`, its other five fields and the route `POST /api/agent/view`.

## Non-goals

- The note box and the range a note carries (WP-2398).
- Anything the agent does with the view. It reads, and the person still decides.
- Sending the view to anything other than an attached agent on the same machine.

## Tasks

- [x] Re-read WP-2398 as merged. Strike from this file whatever it built.
- [x] The page tells the server the 2θ range in view and the current selection. The server keeps
      the last report in memory.
- [x] `AttachedGui` returns it, and `print(live)` says it in one line.
- [x] Tests: a route test, and a browser test that zooms and selects with real clicks and reads
      the result from Python.
- [x] A trial: an Opus agent with the skill is asked "What is this peak?" with the person zoomed
      on one peak. Record whether it names the peak without asking for a number.
- [x] Skill: the routing paragraph on an open window names the new field (§ 9d.11).
- [x] The manual's Power page and the route partition.

## Acceptance

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_gui_attach.py tests/test_gui_server.py tests/test_gui_manual.py tests/test_skill.py
npm --prefix gui test
```

The trial row is met as milestone session 3 states it.

## Handover log

- **2026-12-23 (fourth session)** — Yue chose the status bar for the line that says what an agent
  sees, so it stays as built. PR #2537 is ready for its merge.

  *Done.* The answer is in § What the person sees, and how they withhold it, and in `gui/STYLE.md`.
  It concerns this WP's own screen, so `docs/rulings.md` has no entry for it. Main was merged in at
  `3567b5ee9`. The one conflict was the release record, where both sides' sections are kept.

  *Also in the PR, as its own commit.* A branch run of `nightly.yml` no longer fails two tests of
  `tests/test_gui_dist.py` because the built page in git is older than `gui/`. Main rebuilds that
  page after a merge, and a branch never carries one (WP-1313). `ci.yml` already skipped those tests.
  A whole nightly on main still fails on a stale page, since it is the release gate
  (`docs/RELEASING.md` step 4) and `release.yml` has no check of its own.

  *Measured* (`[dev]` venv plus playwright, macOS arm64, Python 3.12, on the merged tree with the
  page built locally): the
  fast suite, browser tests included, 22 442 passed, 590 skipped and 36 xfailed. Vitest 1306
  passed; `svelte-check` 0 errors; CI's lint steps clean, with Vale at 0 errors.

  *Next.* The merge. PR #2575 (History in the right-hand panel, WP-2417) sits on this branch. The
  two follow-ons stay in WP-2402 § Inherited.

- **2026-12-23 (third session)** — The window now says what an attached agent sees, and the
  person can keep it back for the moment or for good. PR #2537, still a draft.

  *Done.* § What the person sees, and how they withhold it. Main was merged in first
  (`0fea9f3af`). The pictures are on a [review page](https://github.com/yue-here/rietx-review/blob/9188382edb32f4461b64b4ac334cb61dd098e79d/2401/README.md), which asks one question.

  *A fault found on the way, also on main.* With an agent attached to a series, coming back from
  the Map to the Pattern graph raised a page error. A graph just rebuilt has no axis ends, and the
  note box printed them. `Pattern.svelte` now reports no range until it has one.
  `test_a_first_fit_starts_the_series_and_the_map_shares_its_zoom` failed before the fix.

  *Measured* (`[dev]` venv plus playwright, macOS arm64, Python 3.12, on a Mac at
  load 30 to 90): the browser files that touch the panel and the status bar, with the GUI server
  and agent files, 595 passed, 11 skipped and 3 failed. Each of the 3 passed when run alone; one
  needed its waits corrected. Vitest 1300 passed with its 5 s limit raised to 40 s;
  `svelte-check` 0 errors; CI's lint steps clean; `reader_output` unchanged. The fast suite, on
  `14df1db13` with playwright installed: 21 683 passed, 590 skipped, 36 xfailed and 1 failed. The
  failure was this session's: a script's request to a route of the person's was refused after its
  body was read, so a bad body got 400 and not 403. It is refused before the body again. The five
  server and agent files that cover it then passed (135), and the suite was not run again.

  *Gotchas.* The page reports nothing until it has read the settings, or a window opened with the
  box unticked would send one view. The × and the words prevent the mouse press's default, since
  an atom row drops its selection when focus leaves it.

  *Next.* The lead's slow run, then the merge. The two follow-ons stay in WP-2402 § Inherited.

- **2026-12-23 (second session)** — The branch now holds main at `95fc17323`, and the one fix that had no test has two.
  Nothing a person or an agent sees changed.

  *Done.* Two browser tests in `tests/test_gui_agent_browser.py`. In the first a person picks a
  value of a new atom and undoes the atom. In the second an agent in Auto removes the selected
  atom while the person is in another window. Each fails when its own guard in `selectedPaths()`
  (`gui/src/next/Params.svelte`) is taken out, and both guards are needed. An undo in a focused
  page clears the atom row by itself, so the first test alone says nothing about the atom.

  *Measured* (`[dev]` venv plus playwright, macOS arm64, Python 3.12, on the merged tree): the
  GUI, watch, manual, API-surface, skill and docs files, browser files included, 1547 passed and
  12 skipped; vitest 1282 passed; `svelte-check` 0 errors; CI's lint steps clean;
  `reader_output` unchanged. The fast suite was not run on this tree.

  *Next.* PR #2537 stays a draft until the maintainer answers § For the maintainer and the
  note's selection in WP-2402 § Inherited.

- **2026-12-23** — A person can now zoom to a peak or click a row, turn to their agent and ask
  "what is this peak?" without a number. The agent reads which graph is up, the 2θ range and what
  is selected. It learns nothing about a tab the person has left, and it cannot move anything.
  In the trial an agent that was told nothing of this named the peak at its first look.

  *Done.* All seven tasks, in draft PR #2537. The survey is in `docs/practice.md` § Telling an agent what the
  person is looking at.

  *Measured.* The trial: Opus, with the skill, the fluorapatite example zoomed by a real drag to
  25.49-26.29°, one run. Asked "What is this peak?", it answered (0 0 2) at 25.82°, d 3.443 Å,
  with the Kα2 shoulder. It asked for no number and left the project at the same step. It found
  `live.view` from § 9d.11 and from `print(live)`. It ran before `peak` and `pattern` were
  renamed. Gates (`[dev]` venv, macOS arm64, Python 3.12): the fast
  suite 19 996 passed, 580 skipped and 31 xfailed on the branch before main was merged in.
  On the merged tree (`b8232a77a`): the GUI, watch, manual and skill files, browser files included,
  1537 passed and 12 skipped; vitest 1276 passed; `svelte-check` 0 errors; CI's lint steps clean;
  `reader_output` unchanged. The fast suite was not run again there. This WP adds 16 Python cases,
  2 of them browser tests that skip without playwright, and 3 page tests. The browser tests take
  5 and 10 s, once, on this machine.

  *Review.* `/code-review high --fix` found four faults, all fixed: closing one of two tabs
  withdrew the other's view, a hidden tab could overwrite it, a path an undo had removed was
  still reported, and the Map's marked pattern was not named. No test covered the third until the
  entry above.

  *Security, read by hand.* The route sits behind the key check, asks for a browser's `Origin`
  as the other person's routes do, checks each field's type and refuses unknown ones. The report
  is in memory, and a project change drops it. A program holding the key can forge it, and that
  program could already read and change everything.

  *Gotchas.* Chromium under playwright pretends every page has focus. The browser test turns
  that off (`Emulation.setFocusEmulationEnabled`), or the atom row's fault cannot be seen. A
  browser that crashes withdraws nothing, so its last view stays.

  *Next.* The maintainer's two questions above. Two follow-ons are in WP-2402 § Inherited: a
  note's selection, and a `--watch` window whose `print(live)` names another step than the one
  shown.

- **2026-12-20** — created from WP-2390 § Follow-ons row A, by a ghostshift runner closing
  WP-2390. WP-2398 owns the part of the row a note carries. That WP is claimed by another shift,
  so nothing was written into it, and the remainder is filed here. Next: the first task, once
  #2413 merges.
