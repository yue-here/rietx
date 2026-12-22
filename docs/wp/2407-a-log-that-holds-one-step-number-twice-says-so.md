# WP-2407 — a log that holds one step number twice says so

Milestone: agent-access · Status: ✅ 2026-12-22 — a load names each step it left out, and holds each number once; PR #2453
Depends on: —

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

**What a reload showed, measured** (2026-12-21, macOS arm64). The logs were written by the release
before WP-2397 (`6b265c676`), with two programs that each opened a log of two steps. Main
`0a8093768` read them. It said nothing in any row.

| Pairing | Steps written | `len(tree)` | Steps it could reach | Lines `print(tree)` drew |
|---|---|---|---|---|
| one edit each | 4 | 4 | 3 | 5 |
| window and window, two edits each | 6 | 6 | 4 | 9 |
| window (two edits) and script (edit, then fit) | 7 | 7 | 5 | 13 |
| script and script, each an edit and a fit | 8 | 8 | 5 | 17 |
| twelve edits each | 26 | 26 | 14 | 8193 |

The id stood twice in `tree.order`, so `children` listed the step twice under its parent, and each
clash doubled everything drawn below it.

### What was built

- **`HISTORY_CLASHING_STEP_SKIPPED`**, a warning, once per log. It lists each step left out with its
  line. Its `value` is how many. Its suggestion names the lines to delete from a copy to read them.
- **Each number once in `tree.order`**, where it first came, so a parent stands before its child. A
  new step is numbered one past the highest held. The plain count would reuse a number in a log
  an earlier release went on from.
- **The load's repairs read the kept steps in that order.** A recorded action is renumbered from its
  parent's merge, and a kept line can come after its child's.

The later line still loads. The file's last step is always the later line of its number, so the
history resumes at the last step written.

### Open

- **Whether a step left out should be readable under another name.** Not settled here. Today a
  person deletes the kept lines from a copy and loads it. That copy can itself mix the two
  programs' steps, silently, where one program wrote past the other. A person who needs a lost
  step is the case that would reopen it.

## Non-goals

- Preventing such logs (WP-2397).
- Merging the two programs' steps as branches.

## Tasks

- [x] Write such a log with the pairings WP-2397 measured, and record what a reload shows
- [x] A diagnostic on load that names each id held twice and the step left out
- [x] Its help entry, audit row and skill row, and the manual's `reference/history.md`
- [x] A test on a log with one clash and on one with a whole branch of them

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_history.py tests/test_project.py tests/test_audit_table.py tests/test_skill.py
```

## Handover log

- **2026-12-22** — closed in PR #2453. Opening a history that two windows or scripts wrote at once
  now says which steps were left out and where they still are in the file. Before, one of each
  clashing pair disappeared without a word, and printing such a history could draw thousands of
  repeated lines. Nothing in the file is changed or lost by opening it. No new log can be written
  this way since WP-2397, so this helps only files made by earlier versions.

  *Settled by Claude*, checked blind by the `decision-check` agent, which picked the same four:
  1. Each number stands once in `tree.order`, at its first place. The alternative left it twice and
     only added the warning. Ground: `order` is documented as commit order, and a parent must
     stand before its child.
  2. One warning per log listing every step. The alternative was one per number. Ground: the
     2026-10-23 ruling that attention is a cost, and Rule 4 (the next call without a rerun).
  3. Two identical lines say nothing, against an info note. The `generality-review` agent rated the
     silence `weak`: an identical pair can be the trace of a step an old `save` dropped. No line
     holds that step, so a note could name nothing. The docstring says so.
  4. `save` onto the log's own path still drops the steps left out, and the manual says so. The
     alternative copies them aside first, as a half-written last line is. Ground: Rule 5, nothing
     is built before a case needs it. A lean; a reported loss would flip it, for a skipped earlier
     tree too.

  Not checked by that agent: which step loads. `docs/rulings.md` (2026-12-22) keeps for the
  maintainer a new ambiguous-input case where a reader picks a reading. Every release has loaded the
  later line, so this work adds the report and picks nothing new, under his 2026-11-03 ruling that
  an old file opens with a diagnostic naming what was skipped. The PR says so, for him to overrule.

  *Generality.* Its verdicts, shortened. `HISTORY_CLASHING_STEP_SKIPPED`: holds. It asked for the
  2026-11-03 ruling in the row and a sentence on tags in the help entry, and both are in. The later
  line and the single place in `order`: holds. The new step's number: holds. `.suggestion`: weak,
  because the copy can mix the two programs. Answer: the help entry and the manual now say it, and a
  test follows the recipe on a log where one program overtakes the other.

  *Review.* `/code-review high --fix` found two defects in the first version, both fixed with a test:
  a step's recorded action kept its old direction numbers where its parent's kept line came later,
  and a stored NaN made two identical lines read as a clash.

  *Measured.* The fast suite gave 19,241 passed, 590 skipped, 31 xfailed and no failure (`[dev]`
  venv, macOS arm64, Python 3.12), on main at `0a8093768` with this branch's code. The six added
  tests, plus one silence row, took 0.9 s in that run. The full suite did not run: no fitted
  number can move.

  *Also fixed.* `reference/history.md` still said `Project.open` adds a line. WP-2397 ended that.

  *Lanes.* None. *Next:* nothing here. The open question is in § Open.
- **2026-12-20** — filed while WP-2397 closed. Nothing is built. Next: the first task.
