# WP-2371 — The diagnostics index is a list of links

Milestone: unscheduled · Status: ✅ 2026-12-15 — the index is a bare list of linked codes, 27 620 characters at 318 codes (PR #2252)
Track: The repo's own process
Depends on: —

## Goal

The manual's index of diagnostic codes (`reference/diagnostics.md`) is an alphabetical list
with one link per code and nothing else per row. It stays under the page contract's
50 000-character cap for months of new codes, and the cap itself is unchanged.

## Context

- **The page.** `docs/docs/reference/diagnostics.md` is a short committed page whose last line
  includes a generated body, `docs/docs/_generated/diagnostics.md`. The body is written by
  `diagnostic_page()` in `docs/reference_pages.py` (registered in `BODIES`). Before this WP
  it was a three-column table: the code linked to its section, the code's title from
  `rietx.help.explain`, and the title of the page that explains it.
- **The cap.** `PAGE_CHAR_CAP = 50_000` in `tests/test_manual.py`, held by
  `test_every_page_of_the_new_tree_keeps_the_page_contract`, which measures a page with each
  generated body it includes in place. WP-1975 § F8 set it so that an agent fetching a page
  is not truncated.
- **Measured 2026-12-15 on `8627f7915`.** 318 codes. The page as rendered is 48 346
  characters, so the next few codes break the cap; each contributor PR above adds codes. A
  bare list of links measures 25 589 characters of body, about 27 600 for the page. At the
  recent rate of about 35 new codes a month (about 80 characters each), that is roughly eight
  months of headroom.
- **What else reads the table.** Nothing. The per-code sections, and so every link into an
  anchor, live on the ten `diagnostics-<area>.md` pages, which this WP does not touch. The
  committed page already lists those ten pages with a line each, so the dropped Page column
  repeated it. The code's title stays on its section. `test_reference_pages.py` checks links
  into the area pages, not into the index. The agent skill's `references/diagnostics.md` is a
  different file.
- **The tier of each rule this WP adds.** None: no flag, threshold, default or automatic
  action. A page layout.

### Rulings

- **2026-12-15, Yue (the maintainer).** Keep the 50 000-character cap. Replace the table with
  a bare alphabetical list of linked codes, built as a small PR from `main`. His reading: a
  reader finds a code by searching the page or by asking an agent, and nobody scans the list.
  Given on Claude's brief of options A (drop the Page column), B (split the table) and D (the
  bare list), which recommended A and was asked for the field's practice; he accepted D.
  Practice in that brief: Rust's error index is a bare list of codes; Pylint and ESLint print
  compact grouped lines; mypy has no index; Ruff keeps one long table. Recorded in the
  maintainer's decision log for 2026-12-14, item 6.

## Non-goals

- Changing the cap, or how the contract measures a page.
- The area pages, their sections or which page files a code.
- Answering the three contributor PRs. The shift that runs them tells each one.

## Tasks

- [x] `diagnostic_page()` writes the bare list; the committed page's answer sentence says what the list is
- [x] Tests: the index holds one link per code, in order, into the page that files it; the page contract passes
- [x] Skill: none. The skill does not read the index page, and no name an agent calls changes.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_manual.py tests/test_reference_pages.py
.venv/bin/python -m sphinx -W -q -b html docs/docs docs/docs/_build/html
```

## References

- The Rust compiler's error index, <https://doc.rust-lang.org/error_codes/error-index.html>: one
  link per code.

## Handover log

- **2026-12-15** — The manual's diagnostics index is now one link per code and nothing
  else, as the maintainer ruled. It measures 27 620 characters against 48 346 for the table,
  so the three contributor PRs that add codes (#2018, #1912, #2103) fit under the 50 000 cap,
  with room for about eight months of new codes at the recent rate. Each code's title and
  explanation stay on its area page, and the cap is unchanged. Next: the ghostshift that runs
  those PRs tells each contributor; nothing else waits here.
  - *Done.* `diagnostic_page()` writes the list; the index page's answer sentence and an
    "All codes" heading say what it is. The review pass (`/code-review high --fix`) found
    eleven sibling sentences on the ten area pages and the Reference landing page that still
    promised a table or each code's name, and fixed them. It also found that the new test's
    page check compared the generator with itself; the test now checks the line shape, the
    order and the anchor, and a second test holds the index page's hand-written list of areas
    equal to `DIAGNOSTIC_GROUPS`' titles, which lost their only reader with the table. Declined:
    nothing.
  - *Measured* (this worktree's `[dev]` venv, macOS arm64). Fast selection: 18 309 passed,
    564 skipped, 31 xfailed; two tests added, and no base run to diff against.
    `tests/test_manual.py` + `tests/test_reference_pages.py`: 101 passed before the review
    fixes. Sphinx `-W` build clean. Vale: no alert on a touched page.
    On main merged in at `759ed937c`: the same two files plus `tests/test_docs_consistency.py`,
    166 passed, 1 skipped, and the page is still 27 620 characters at 318 codes.
    `tests.reader_output`: exit 0, unchanged. Added-test cost, local junit: 6.67 s for
    `test_the_index_is_one_link_per_code_in_order` (two walks of the source tree for the code
    index), 0.00 s for the other.
  - *Gotchas.* The page contract measures a page with its generated body in place
    (`tests/test_manual.py::_as_rendered`), so a body's size is checked through the page that
    includes it.
  - No open WP owns the index page: WP-1981, which built it, and WP-1985, which wrote the
    explanations, are closed, and the open WP-1986 moves guides and theory.
- **2026-12-15** — created.
