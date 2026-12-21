# WP-2407 — a log that holds one step number twice says so

Milestone: agent-access · Status: 🔄 2026-12-21 — claimed by @yue-here
Depends on: —
Priority: P3 2026-12-20 — the loss is old and silent, but nothing writes such a log since WP-2397 and nobody has reported one

## Goal

Opening a project whose `history.jsonl` holds one step number twice says which steps the reload
left out, where it now keeps the later line without a word.

## Context

**Source.** Found by Claude while building [WP-2397](2397-one-writer-per-project.md) (2026-12-20),
which stops two programs from writing such a log. Logs an earlier rietx wrote that way stay on
disk. No open WP owns reading them: WP-2390, where this was first a row, has closed.

**What happens today.** Two programs shared a project and each numbered its next step by its own
count. `RefinementTree.load` (`src/rietx/history/tree.py`) puts each node in a dictionary by its id,
so the later line replaces the earlier one, and the id stands twice in `tree.order`. The earlier
step's record is still in the file. Its children may name a parent that is now the other program's
step.

**The ambiguity.** The package can say that an id stands twice and what each line holds. It
cannot say which program's step the person wants, so it reports (Design rule 1, third kind).
Whether the earlier step should also be readable under another name is open, and the design
settles it. A stored file is never rewritten at a read (WP-2397).

## Non-goals

- Preventing such logs (WP-2397).
- Merging the two programs' steps as branches.

## Tasks

- [ ] Write such a log with the pairings WP-2397 measured, and record what a reload shows
- [ ] A diagnostic on load that names each id held twice and the step left out
- [ ] Its help entry, audit row and skill row, and the manual's `reference/history.md`
- [ ] A test on a log with one clash and on one with a whole branch of them

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_history.py tests/test_project.py tests/test_audit_table.py tests/test_skill.py
```

## Handover log

- **2026-12-20** — filed while WP-2397 closed. Nothing is built. Next: the first task.
