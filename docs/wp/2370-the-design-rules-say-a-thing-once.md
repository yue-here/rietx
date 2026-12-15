# WP-2370 — The design rules say a thing once

Milestone: unscheduled · Status: 🔄 2026-12-15 — the cut is drafted and reviewed; the maintainer has not read the diff
Track: The repo's own process
Depends on: —
Priority: P4 2026-12-15 — 338 bytes of a file every session loads; nothing reads wrong while it waits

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
- [ ] The maintainer reads the diff.

## Acceptance

```sh
.venv/bin/python -m tests.rulebook_limits
.venv/bin/python -m pytest tests/test_docs_consistency.py
```

## Handover log

- **2026-12-15** — Drafted, reviewed, not yet read by the maintainer. Branch
  `rietx-agentic-usage-rule-472779`, no PR yet.
  - *Done.* `docs/DESIGN-RULES.md` 13 666 -> 13 328 B (338 B, 51 words). The budget row is
    `(13_328, 15_328)`. `tests/test_docs_consistency.py`: 64 passed, 1 skipped, `[dev]`
    venv, darwin/arm64.
  - *The review.* A fresh Opus agent got the diff and the maintainer's words. First pass:
    restore the Rule 4 sentence, and the added sentence was wrong for `prediction`, which
    the code settles per row. Second pass: a row can both verify and validate (the row
    with tiers `certificate`, `identity` and `ceiling`), so the sentence now reads
    "whether each verifies, validates, both or neither".
  - *Smaller than estimated.* The estimate given to the maintainer was about 1 100 B.
    Two of the four pairs each carried something of their own.
  - *The root `CLAUDE.md`, measured only.* 77 572 B. Sections: Commands 3 783, Data flow
    11 507, Invariants 23 655, Conventions 28 719, Roadmap 8 759. Of the last 400 merged
    pull requests (since 2026-11-23), 183 touched the numerical core, 131 touched only
    docs and process files, 44 only tests or examples, 40 only readers, indexing, viewers
    or the GUI server. WP-2009's content pass stopped at 77 188 B "where the next cut
    would have been a rule", so the lever left is where a rule loads. The maintainer has
    the options; nothing is decided.
  - *Next.* The maintainer's read of the diff, then `/wp-handover`.
