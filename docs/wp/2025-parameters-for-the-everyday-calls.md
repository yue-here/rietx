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
- **What is left** (counted 2026-10-23 on `main` 96078e25; the Refinement section excluded):
  | Section | Calls | Parameters | Already with a paragraph |
  |---|---|---|---|
  | Reading data | 12 | 43 | 13 |
  | Results | 6 | 8 | 1 |
  | Fit report | 4 | 20 | 2 |
  | Series, history, projects | 11 | 53 | 5 |
  | Peaks and indexing | 4 | 34 | 7 |
  | Export and plots | 8 | 40 | 9 |
  | **Total** | **45** | **198** | **37** |

  Plus the constructors of the classes on the page drawn with a signature. "With a paragraph"
  means the docstring already has one opening on the name (` ``name`` — …`): that one is a
  conversion, and the rest are written from the code.
- **An entry is checked against the code, never inferred from the name.** Read the body and the
  callee it forwards to; where a default's meaning lives in another module (a `None` that
  derives something), say what it derives. A sentence found stale on the way goes to WP-2013's
  list, not fixed in passing.
- **help.py owns parameters, stage fields, reader options and preset fields** (root CLAUDE.md
  § Conventions). `read_pattern`'s `**options`, `load_instrument_profile`, the series calls'
  stage arguments: link the help entry or generate from it, per WP-2024's rule; never restate.
- **The Series calls are a known tangle**: `refine_sequential` forwards most of its keywords
  per pattern, and `events=`/`cancel=` are per pattern (root CLAUDE.md § Data flow, Series).
  Describe what the *series* does with each, which is not always what `fit` does.
- Size: about two sessions; split by section if one runs long. Each section is one commit.
- Tier: documentation only.

### Inherited

- **From WP-2024: the everyday page is already three pages** (made in PR #1622 on 2026-12-12,
  along the plan below), so this WP starts at its first section. *The measurement behind the
  plan, 2026-11-16, before the split:* with the Refinement
  section written, `api.md`'s generated body is 46 904 characters and its built twin
  (`reference/api.html.md`, which `test_every_page_has_a_twin_that_keeps_the_contract` holds to
  `PAGE_CHAR_CAP`) 49 676, **324 under the cap**. The 78
  Refinement entries cost about 146 characters each in the body; at that rate the 214 everyday
  arguments left in `docs/undocumented_parameters.py` add about 31 000, so the written page is
  about 77 000, two pages at the least. Per section, the body now and with its entries at that
  rate: Reading data 2 816 → 9 100; Model objects 6 928 (fields, WP-2027's); Refinement 16 840;
  Results 7 619 → 8 900; Fit report 4 374 → 6 100; Series, history, projects 3 963 → 15 100;
  Peaks and indexing 1 531 → 6 500; Export and plots 1 963 → 7 800. **Plan: three pages along
  the sections' order**, since two would leave the second at about 44 000 before WP-2027 adds a
  description per field: (1) Reading data, Model objects, Refinement (~33 000); (2) Results, Fit
  report, Series, history, projects (~30 000); (3) Peaks and indexing, Export and plots
  (~14 000). `api_tiers()` keeps one "Everyday calls" tier and `_api_body` takes a section range
  per page; `api.md` keeps its URL as page (1), so only names moving to pages (2) and (3) change
  address, and Python-domain cross-references follow them; a `RETIRED` entry in
  `docs/docs_versions.py` is owed only for a page URL that goes away, which this plan has none
  of. The contents and `llms.txt` order follow the toctree.
- **From WP-2024: the gate and the format.** `tests/test_reference_pages.py`'s
  `test_every_argument_on_the_api_pages_has_an_entry_or_a_baseline_line` fails until each
  entry's baseline line is deleted in the same commit; the CONTRIBUTING.md section has the
  format. Two shapes found in the pilot: prose after the Parameters section needs a `Notes`
  heading or it reads as arguments (`build_report`'s did, fixed there), and a description is
  one paragraph with no literal block. The count above (45 calls, 198 parameters) is from
  2026-10-23; the baseline is the live one (214 everyday lines on 2026-11-16).
- **From WP-2008 (2026-12-23): five of the eleven Series calls left the everyday page.**
  `refine_sequential`, `SequentialRefinement`, `refine_joint`, `JointRefinement` and its
  `report`, with the four `SeriesResult` methods counted under Results, are on the techniques
  page now, so WP-2026 writes them. The section here is "History, projects". Recount both
  tables before starting.

## Non-goals

- Model and dataclass fields on this page (`RefinementResult`, `PatternData` and the other 34):
  WP-2027.
- The techniques page: WP-2026.

## Tasks

- [ ] Reading data (12 calls, 43 parameters)
- [ ] Results and Fit report (10 calls, 28 parameters)
- [ ] Series, history, projects (11 calls, 53 parameters)
- [ ] Peaks and indexing (4 calls, 34 parameters)
- [ ] Export and plots (8 calls, 40 parameters)
- [ ] The constructors drawn with a signature on the page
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
