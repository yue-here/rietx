# WP-2370 — The design rules say a thing once

Milestone: unscheduled · Status: ✅ 2026-12-15 — three passages said twice left the design rules, 338 bytes (#2249)
Track: The repo's own process
Depends on: —

## Goal

`docs/DESIGN-RULES.md` states each obligation in one place. A sentence that repeats
another sentence of the same file, or that repeats what `tests/validation_matrix.py`
computes, is gone, and no rule means anything different.

## Context

The maintainer asked on 2026-12-14 what could be cut from the design rules, and on
2026-12-15 said "draft the cut". The offer he answered was the duplicates only: "one
sentence said twice".

Measured at `8627f7915`, by paragraph and by citations in `docs/wp/`:

| Rule | Bytes | Citations |
|---|---|---|
| 1 Decisions | 2 635 | 252 |
| 2 Verification and validation | 4 351 | 85 |
| 3 Feedback teaches | 674 | 56 |
| 4 Design tests | 1 914 | 208 |
| 5 Choosing a design | 2 895 | 207 |

Four pairs looked like duplicates. Drafting and the review kept three cuts and put two
sentences back:

- Cut. Rule 2 named which tiers of the validation matrix verify and which validate, in
  two places. `validates()` and `verifies()` compute it, and the tier descriptions
  define `characterisation`. One sentence now points at the file.
- Cut. Rule 4's test for a new default walked kinds 2 and 3 again. Rule 1 says both,
  and the test cites Rule 1. Kind 1's sentence stays: naming the dissenting refiner is
  an obligation Rule 1 does not state.
- Kept. Rule 4's "Where none exists, the topic is recorded not yet validated." The
  reviewer found that Rule 4's only pointer is to Rule 2's verification gate, so a
  reader with no independent measurement would not reach the recording duty.
- Kept. Rule 3's last sentence, on a rule whose only evidence is rietx's own test data.
  `tests/test_suite_alarms.py` cites it for a diagnostic's level, a wider use than the
  skill-row test in Rule 4.

## Non-goals

- The history and evidence sentences in Rules 2 and 5 (the dated "Written" line, the
  18-esd case, the sealed-data mechanics). The maintainer was offered them as possible
  cuts and did not ask for them.
- Any change to the root `CLAUDE.md`. Its measurement is in the handover log.

## Tasks

- [x] The three cuts, and one sentence pointing Rule 2 at `tests/validation_matrix.py`.
- [x] A fresh agent reviews the diff blind, twice (ruling of 2026-11-27).
- [x] The budget re-pinned at the landed bytes, with its diary entry.
- [x] The maintainer reads the diff (2026-12-15: "land the cut").

## Acceptance

```sh
.venv/bin/python -m tests.rulebook_limits
.venv/bin/python -m pytest tests/test_docs_consistency.py
```

## Handover log

- **2026-12-15** — The design rules are 338 bytes shorter and mean what they meant. Three
  passages that repeated another sentence of the same file, or repeated what the
  validation table's own code computes, are gone. The first estimate was about 1 100
  bytes. Two of the four suspected pairs turned out to carry something of their own, and
  they stay. The maintainer read the diff and said "land the cut". PR #2249.
  - *Done.* `docs/DESIGN-RULES.md` 13 666 -> 13 328 B (51 words). The budget row is
    `(13_328, 15_328)`, with a caps-diary entry.
  - *The review.* A fresh Opus agent got the diff and the maintainer's words, never the
    drafter's reasons (ruling of 2026-11-27). First pass: restore Rule 4's "not yet
    validated" sentence, and the added sentence was wrong for `prediction`, which the
    code settles per row. Second pass: one row both verifies and validates (tiers
    `certificate`, `identity`, `ceiling`), so the sentence reads "whether each verifies,
    validates, both or neither".
  - *Step 6.* `/code-review` did not run. The only `.py` change is two integers in the
    budget row, and `python -m tests.rulebook_limits` and the ceiling test read them.
  - *Step 7.* The one added rulebook sentence is a pointer to a file, with no incident
    or count in it. No audit row, no heuristic, no declared name, no test added.
  - *Measured.* `tests/test_docs_consistency.py`: 64 passed, 1 skipped. Fast selection:
    18 242 passed, 576 skipped, 31 xfailed. Both `[dev]` venv, darwin/arm64, with two research subagents and no other
    suite running. The full selection did not run: nothing here can move a measured number.
  - *Also ruled this session, recorded here only.* On 2026-12-14 the maintainer weighed a
    design rule for ease of agent use and dropped it ("let's drop it for now"). Three of
    its four drafted sentences restated Rules 1, 4 and 5. WP-2119's settlement, no
    separate agents test, stands.
  - *The root `CLAUDE.md`, a record.* 77 572 B and 914 lines at `8627f7915`. Sections:
    Commands 3 783, Data flow 11 507, Invariants 23 655, Conventions 28 719, Roadmap
    8 759. Of the last 400 merged pull requests (since 2026-11-23), 183 touched the
    numerical core, 131 only docs and process files, 44 only tests or examples, 40 only
    readers, indexing, viewers or the GUI server. Reading a file two folders below a
    nested `CLAUDE.md` loaded it (`src/rietx/gui/static/` loaded `src/rietx/gui/`'s).
    The readers' and the GUI's rulebooks are 48 932 and 44 900 characters, above the
    40 000 that Claude Code's memory page gives for an on-demand file on a 200K window.
  - *The practice survey.* What the vendors, the papers and ten large projects do with a
    file every session loads is `docs/practice.md` § An instruction file every agent
    session loads, with the rietx measurements under it.
  - *Next.* Nothing in this WP. Whether rules leave the root `CLAUDE.md` is with the
    maintainer, who was given three options on 2026-12-15 and had not chosen. Leave it.
    Or move the rules for changing the numerical core to one `src/rietx/CLAUDE.md`,
    which loads on the first read of any source file, so the root keeps commands,
    process and the rules any change can break (about 27 kB by the drafter's unchecked
    estimate). Or split them by folder. The drafter leaned to the second. A yes files
    its own WP, which starts from the record above and from the practice section.
