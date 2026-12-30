# WP-2025 — Parameters for the everyday calls

Milestone: unscheduled · Status: ✅ 2026-12-28 — every argument on the three everyday API pages has an entry (PR #2665)
Track: The repo's own process
Depends on: 2024 (the format, the renderer, the gate and the page split)

## Goal

Every argument of every call on the manual's everyday API page has a numpy-style Parameters
entry, rendered under its signature. WP-2024's shrink-only baseline holds no everyday
argument when this closes.

## Context

- Second of four WPs (2024-2027) splitting the maintainer's 2026-10-23 ask: a description per
  argument on the API pages. WP-2024 settles everything to decide (numpy style, the type line,
  the register, the parser, the `:param:` rendering, the drift gate `UNDOCUMENTED_PARAMETERS`,
  the split of the everyday page under `tests/test_manual.py`'s `PAGE_CHAR_CAP` = 50 000) and
  writes the **Refinement** section. Read its `CONTRIBUTING.md` section before writing an
  entry. This WP is the writing, nothing else.
- **What was left at the start** (recounted 2026-12-28 on `main` 27c321a3 with the baseline;
  the 2026-10-23 count was 45 calls and 198 parameters):
  | Section | Calls | Parameters |
  |---|---|---|
  | Reading data | 11 | 39 |
  | Results | 0 | 0 |
  | Fit report | 4 | 11 |
  | History, projects | 8 | 31 |
  | Peaks and indexing | 4 | 34 |
  | Export and plots | 8 | 39 |
  | **Total** | **35** | **154** |

  The one constructor on these pages drawn with a signature and lacking entries is `Project`,
  counted under History, projects. `refine_sequential`, the joint calls and the `SeriesResult`
  methods are on the techniques page (WP-2008) and are WP-2026's.
- **An entry is checked against the code, never inferred from the name.** Read the body and the
  callee it forwards to; where a default's meaning lives in another module (a `None` that
  derives something), say what it derives. A docstring sentence found
  wrong in a call being documented is corrected here.
- **help.py owns parameters, stage fields, reader options and preset fields** (root CLAUDE.md
  § Conventions). `read_pattern`'s `**options`, `load_instrument_profile`, the series calls'
  stage arguments: link the help entry or generate from it, per WP-2024's rule; never restate.
- Size: about two sessions; split by section if one runs long. Each section is one commit.
- Tier: documentation only.

## Non-goals

- Model and dataclass fields on this page (`RefinementResult`, `PatternData` and the other 34):
  WP-2027.
- The techniques page: WP-2026.

## Tasks

- [x] Reading data (11 calls, 39 parameters)
- [x] Fit report (4 calls, 11 parameters)
- [x] History, projects, with `Project`'s constructor (8 calls, 31 parameters)
- [x] Peaks and indexing (4 calls, 34 parameters)
- [x] Export and plots (8 calls, 39 parameters)
- [x] `UNDOCUMENTED_PARAMETERS` holds no everyday-page entry; the page(s) under `PAGE_CHAR_CAP`;
  the manual builds `-W`
- [x] Skill: none expected (the index stays signature-only, WP-2024); re-check at close

## Acceptance

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_reference_pages.py tests/test_manual.py tests/test_manual_api.py tests/test_help.py
.venv/bin/python -m sphinx -W -q -b html docs/docs docs/docs/_build/html
.venv/bin/python -m ruff check src tests examples
```

## References

- numpydoc, *Style guide*, numpydoc.readthedocs.io/en/latest/format.html.

## Handover log

- **2026-12-28** — Closed in PR #2665. A reader of the manual's everyday API pages now finds one to
  three plain sentences under every argument of every call. That was 154 arguments of 35 calls. Writing them
  showed two statements in the docstrings that were wrong, and one place where the indexing call does less
  than its argument's name suggests.

  *Done.* One commit per section, each taking its lines out of the baseline, which fell from 390 to 236.
  No line of an everyday call is left.
  - *Docstrings corrected.* `read_pattern` said its `scan` option was still to come. It exists.
    `Refinement.cherry_pick` said a series uses it. Nothing in the package does.
  - *Filed.* `index_pattern`'s `two_theta_limits` bounds the validation fits and not the peak picking
    (WP-2007 § Inherited). The entry says so and gives the way round.
  - *Page openings.* They no longer say the entries are only partly written. The results page no longer claims the series
    calls, which are on the techniques page. Its title still does (WP-2008 § Inherited).
  - *Moved.* The note on what the series calls do with a forwarded argument went to WP-2026, which has them.

  *Measured* (Windows, `[dev]`, Python 3.12).
  - The syntax trees of the 19 changed modules, docstrings removed, equal those of `main` at 27c321a3.
    No count or number of the suite can move, so the fast and full selections were not run.
  - The nine test files of the gate: 516 passed, 1 skipped. No test was added.
  - The manual builds with `-W`, and the three pages stay under the 50 000-character cap.
  - The skill's generated index files came out unchanged.

  *Review.* `/code-review high --fix` found two entries that said too little, and both are corrected.
  `shift_from_pairs` still acts on the repeat search without the weak lines when `quality` is given.
  `build_report`'s `top_n` limits what Layer 1 reads, so it can change the suggestions. The indexing page's table had the
  first gap too.

  *Gotchas.* A section that follows the entries needs a heading, so the older prose sits under `Notes`.
  An argument that only passes to another call hides its meaning there: read that call too.

  Next: WP-2026 takes the 236 lines left, all outside the everyday pages. WP-2027 then does the fields.
- **2026-10-23** — created with 2024, 2026 and 2027, one split of one ask; no open WP owns
  argument descriptions (WP-2024's creation entry says why).
