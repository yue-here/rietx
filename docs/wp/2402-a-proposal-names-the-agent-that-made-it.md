# WP-2402 — a proposal names the agent that made it

Milestone: agent-access · Status: ⬜
Depends on: WP-2398, on draft PR #2413 (the agent panel)
Priority: P3 2026-12-20 — was P2, a piece the milestone was opened for; down a rung while it waits on the maintainer's call on the stored record and on WP-2398

## Goal

A step in a project's history says who made it, and the window's notice of a proposal says
which agent proposed it, such as "Claude Code" rather than "Agent".

## Context

**Source.** Row B of WP-2390 § Follow-ons, filed when WP-2390 closed (2026-12-20). Row B read:
"a step names who made it (stored format, so the maintainer's), and the notice then says which
agent proposes". The milestone is [agent-access](../milestones/agent-access.md), piece 3.
WP-2392 § Answered by the maintainer, 2026-12-19, ends: "The window calls the proposer
'Agent'. Nothing tells it more, and a step that names its author is a stored-format change".

**What the tree has** (read on `ac75008a5`). Neither `HistoryNode` nor `NodeAction` has an
author. `HistoryNode.notes` is an open dict of strings. A proposal's steps carry two `notes` keys
that say they were offered, and the copy's path (WP-2390 § Settled by Claude).

**What WP-2398 builds, and what it leaves.** WP-2398 (the agent panel, draft PR #2413, claimed by
another shift on 2026-12-20) marks each step the window commits with the `notes` key
`made_by: person`, and the page labels steps You and Agent. It does not record which agent made
a proposal, and the notice still says "Agent". Check this against WP-2398 as merged before
starting.

**The maintainer's call, still open.** How the record of who made a step is stored is a
stored-format question, and a stored-format change is his (his instructions, "Bring a call to
me only when"). WP-2390's row B said so. The milestone record's § Settled by Claude chose a
`notes` key on 2026-12-19, because an older rietx then still opens the project. That
settlement is Claude's. It is evidence for the call, and it is not his ruling. WP-2392 added
keys to `notes` on the same reading, and a blind check of this filing (2026-12-20) doubted that a
new key in an open dict changes the stored format at all. Row B and the brief that filed this WP
both call it his, so this WP brings him the call before building the stored part, with that
reading as one of the options. The options a brief would weigh:

- a `notes` key, as WP-2398 does for `made_by`;
- a typed field on the step, which an older rietx refuses to read;
- no stored name: the agent's name lives in the window's memory and is lost on reload.

The wording on screen (the notice, a History row) is visual, and visual questions go to him
too (`docs/rulings.md` § Triggers, 2026-11-06).

**Where the name comes from** is also open. `propose()` could take it as an argument, or
`attach()` could read it from the environment the coding agent runs in. Measure which agents
expose a name before choosing.

**Tier.** No threshold or automatic action. Reading an agent's name from its environment would
be a guess of the third kind (DESIGN-RULES Rule 1) if two agents could set the same variable.

### Inherited

- **From WP-2401 (2026-12-23), a question for the maintainer.** A note from the window's box
  carries the 2θ range and no selection. An agent that reads it late finds `attach().view` has
  moved on. The option is a `selected` on `Reply`, holding what was on screen at sending, with
  words in the box's "Goes with" line. Those words are visual, so they are his.
  Practice: in Claude Code's VS Code extension a queued message keeps the selection it had when
  sent ([guide](https://code.claude.com/docs/en/vs-code-guide.md), read 2026-12-23). A selection
  on a note would obey the × and the Settings box, as the note's range does.
- *(done 2026-12-26)* `print(attach())` on a `rietx gui --watch` window showing an older step
  named the other program's newest step beside the shown step's fit. Reproduced, then fixed:
  `head` is the step shown, the printout names the newest one on its own line, and
  `copy_project()` starts at the step shown.

## Non-goals

- Marking the person's steps (WP-2398).
- Signing or authenticating a name. A name an agent gives is a label, and the route key is
  WP-2403.

## Tasks

- [ ] Re-read WP-2398 as merged. Strike from this file whatever it built.
- [ ] Survey: which coding agents expose their own name to a process they start (Claude Code,
      Codex, Cursor and others), and how. Record it in `docs/practice.md`.
- [ ] Bring the maintainer the stored-record call as a brief, with the survey. Record his ruling
      here and in `docs/rulings.md` if it is standing.
- [ ] Build what he rules: the name on the proposal, the step's record and the notice.
- [ ] Tests: a proposal with a name, one without, and an older project read back.
- [ ] Skill: the paragraph on an open window says how to give the name (§ 9d.11).

## Acceptance

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_gui_attach.py tests/test_history.py tests/test_project.py tests/test_skill.py
npm --prefix gui test
```

## Handover log

- **2026-12-20** — created from WP-2390 § Follow-ons row B, by a ghostshift runner closing
  WP-2390. WP-2398 marks the person's steps. That WP is claimed by another shift, so nothing was
  written into it, and the remainder is filed here. The stored record is the maintainer's call
  and was not settled. Next: the survey, then the brief.
- **2026-12-26** (`closing-1226`, a ghostshift runner). The second inherited item only. The WP's
  own tasks are untouched and wait on the maintainer's stored-record call.
  `tests/test_gui_watching.py::test_a_script_is_told_the_step_a_watching_window_shows` failed on
  `n0005` for `n0001` before the fix. The window's own `GET /api/history` still answers the other
  program's head, which the page needs.
