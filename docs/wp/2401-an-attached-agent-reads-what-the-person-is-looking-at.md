# WP-2401 — an attached agent reads what the person is looking at

Milestone: agent-access · Status: 🔄 2026-12-23 — claimed by @yue-here (ghostshift)
Depends on: WP-2398, on draft PR #2413 (the agent panel)
Priority: P3 2026-12-20 — was P2, a piece the milestone was opened for (its session 3); down a rung while WP-2398, which owns the same files, is unmerged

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

**What WP-2398 builds, and what it leaves.** WP-2398 (the agent panel, draft PR #2413, claimed by
another shift on 2026-12-20) gives a note from the person a `two_theta` field: the 2θ range in
view when the note was sent, or `None` at full zoom (`attached.py`'s note class on that branch).
That covers a range the person sends with words. It leaves two things, which are this WP:

- **The selection.** A note carries no row: a selected reflection, peak, phase, atom or
  parameter. Session 3 says "range or row".
- **A read without a note.** `print(live)` and `AttachedGui` say nothing of the current view. An
  agent the person asked in a terminal, beside the window, cannot see what they are looking at.

Check both against WP-2398 as merged before starting. That PR may have grown since this was
written.

**The seams** (read on `ac75008a5`): `src/rietx/gui/attached.py` (`AttachedGui`, its `__str__`),
`src/rietx/gui/session.py` (`GuiSession`), the route table in `src/rietx/gui/server.py`, and the
page under `gui/src/next/`. The page already holds the zoom and the selections. The server holds
neither.

**Rules that bind it.** The view is the page's state and changes nothing in the project, so it is
held in the server's memory and never written to `project.json` or the history. A route added
here is covered by the manual's route partition (`tests/test_gui_manual.py`). Milestone rule 2:
the agent reads it through the Python API, never through a second API.

**Open calls, to go through the decision funnel when built** (`docs/rulings.md`). Which
selections count as "a row" (the five above, or fewer). Whether the page reports every zoom step
or only when it settles. The name of the field or method on `AttachedGui`. A public API name
with no standard term goes to the maintainer (`docs/rulings.md`, the entry of 2026-11-23 and
his confirmation of 2026-12-02).

**Tier.** No threshold, flag or automatic action is planned. If the "settles" rule above takes a
debounce time, that number is new judgement and is recorded as such.

## Non-goals

- The note box and the range a note carries (WP-2398).
- Anything the agent does with the view. It reads, and the person still decides.
- Sending the view to anything other than an attached agent on the same machine.

## Tasks

- [ ] Re-read WP-2398 as merged. Strike from this file whatever it built.
- [ ] The page tells the server the 2θ range in view and the current selection. The server keeps
      the last report in memory.
- [ ] `AttachedGui` returns it, and `print(live)` says it in one line.
- [ ] Tests: a route test, and a browser test that zooms and selects with real clicks and reads
      the result from Python.
- [ ] A trial: an Opus agent with the skill is asked "What is this peak?" with the person zoomed
      on one peak. Record whether it names the peak without asking for a number.
- [ ] Skill: the routing paragraph on an open window names the new field (§ 9d.11).
- [ ] The manual's Power page and the route partition.

## Acceptance

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_gui_attach.py tests/test_gui_server.py tests/test_gui_manual.py tests/test_skill.py
npm --prefix gui test
```

The trial row is met as milestone session 3 states it.

## Handover log

- **2026-12-20** — created from WP-2390 § Follow-ons row A, by a ghostshift runner closing
  WP-2390. WP-2398 owns the part of the row a note carries. That WP is claimed by another shift,
  so nothing was written into it, and the remainder is filed here. Next: the first task, once
  #2413 merges.
