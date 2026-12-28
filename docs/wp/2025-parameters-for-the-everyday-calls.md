# WP-2025 — Parameters for the everyday calls

Milestone: unscheduled · Status: 🔄 2026-12-28 — claimed by @yue-here
Track: The repo's own process
Depends on: 2024 (the format, the renderer, the gate and the page split)
Priority: P3 2026-11-16 — WP-2024's format, gate and page split are in its PR #1622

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
- [ ] Peaks and indexing (4 calls, 34 parameters)
- [ ] Export and plots (8 calls, 39 parameters)
- [ ] `UNDOCUMENTED_PARAMETERS` holds no everyday-page entry; the page(s) under `PAGE_CHAR_CAP`;
  the manual builds `-W`
- [ ] Skill: none expected (the index stays signature-only, WP-2024); re-check at close

## Acceptance

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_reference_pages.py tests/test_manual.py tests/test_manual_api.py tests/test_help.py
.venv/bin/python -m sphinx -W -q -b html docs/docs docs/docs/_build/html
.venv/bin/python -m ruff check src tests examples
```

## References

- numpydoc, *Style guide*, numpydoc.readthedocs.io/en/latest/format.html.

## Handover log

- **2026-10-23** — created with 2024, 2026 and 2027, one split of one ask; no open WP owns
  argument descriptions (WP-2024's creation entry says why).
