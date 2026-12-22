# WP-2251 — the review page is the project's way to send a visual question

Milestone: gui-overhaul · Status: ✅ 2026-12-03 — closed: the review page has a template and a check (PR #1975)
Depends on: —

## Goal

A WP that brings the maintainer a visual question sends one link: its screenshots README on
GitHub, pinned to a commit, with the pictures drawn inline. A template gives the page its
shape, and a test holds every such page to its folder.

## Context

- **The ruling.** The maintainer asked on 2026-12-02 for "something that is very token
  efficient, but also passes the images to me in a way that I don't have to open the folder
  in the terminal … a consistent system that we use every time". The answer is the WP's
  `docs/wp/NNNN-screenshots/README.md`, which GitHub renders with its images inline, linked
  as `https://github.com/yue-here/rietx/blob/<sha>/docs/wp/NNNN-screenshots/README.md`. The
  same day's alternative was a 21 MB base64 HTML page in a session's scratch directory, heavy,
  readable only in that one session, and gone with the scratch.
- **The page's shape.** `## What to decide` first: numbered questions in plain words, each
  with its options and a lean. Per question, a two-column table (Before | After, or A | B) of
  light-theme crops at about 2×. Dark crops and whole windows under a `<details>` fold. Every
  PNG in the folder embedded. Synthetic or public data only. WP-2246's
  `2246-screenshots/README.md` is the first page in this shape.
- **What the pieces are.** (a) A check in `tests/test_docs_consistency.py`: a screenshots
  README holding `## What to decide` embeds every PNG in its folder, and each picture it
  embeds exists. The existing link check sees a markdown image link but not `<img src>`, which a
  table needs to set a width. (b) `docs/wp/TEMPLATE-screenshots.md`, beside `TEMPLATE.md`,
  which a runner copies. (c) A pointer in `gui/CLAUDE.md`, paid for by a cut, since that
  rulebook sits at its size budget and a check is preferred to prose.
- **The tier of each rule this WP adds.** None reaches the package: the check is over the
  repository's own planning documents.
- The twelve existing screenshot folders (2200 to 2244) hold no `## What to decide` and are
  not converted.

## Non-goals

- Converting the twelve existing screenshot folders.
- Any change to the GUI or to what a fit prints.

## Tasks

- [x] The check and its planted-failure case in `tests/test_docs_consistency.py`.
- [x] `docs/wp/TEMPLATE-screenshots.md`.
- [x] The pointer in `gui/CLAUDE.md`, paid for by a cut, or none. One sentence in the
      opening, paid for by two cuts: the opening's "Sections follow the files a session
      edits." and § The manual's sentence on the `*.png` negation, which
      `tests/test_gui_manual.py` and `tests/test_docs_consistency.py` still assert. The
      rulebook's size is unchanged, 44,965 bytes.
- [x] Skill: none. The convention is for sessions changing the GUI, not for an agent driving
      rietx.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_docs_consistency.py
.venv/bin/python -m tests.rulebook_limits
```

## References

- The maintainer's request of 2026-12-02, relayed by the shift lead.
- `docs/wp/2246-screenshots/README.md`, the first page in this shape.

## Handover log

- **2026-12-08** — the check now reads every screenshots folder, by a ghostshift runner
  (PR #2118). A
  page without `## What to decide` had escaped it, and the maintainer found two such pages
  hard to read. Every README under `docs/wp/NNNN-screenshots/`, subfolders included, now
  opens with `## What to decide` or `## No open question`, and embeds every PNG in its
  tree. A folder with pictures and no README fails. The twelve folders this WP left as
  non-goals were converted to record pages, their pictures embedded by file name. Folders
  not named `-screenshots` (`1412-theme-survey`, `1461`/`1462` spike shots,
  `1504-eval`, `1548-measure/pairs`) stay outside the check: they hold measurement output,
  and their WPs are closed.
- **2026-12-03** — closed, PR #1975 (branch `wp2251-review-page-convention`), by a ghostshift
  runner. A visual question now reaches the maintainer one way. A runner copies a template into
  the WP's screenshots folder, fills it, and sends one link pinned to a commit, and GitHub draws
  the pictures inline. A test refuses a review page that leaves a picture of its folder out, or
  embeds one that is not there. The two pages written the same day, WP-2249's and WP-2250's, pass
  it on their branches. No existing folder was converted.
  - *Done*: the check and two planted cases in `tests/test_docs_consistency.py` (a picture left
    out and one missing; an embed read as GitHub draws it, with a query, a title, `%20`, a
    comment and a fenced block); `docs/wp/TEMPLATE-screenshots.md`; one sentence in
    `gui/CLAUDE.md`, paid for by two cuts (44,965 bytes, unchanged). `/code-review high --fix`
    applied seven nits and declined two. The corpus of review pages is empty on `main` until a
    page merges, so the check has nothing to read there yet. The check reads pictures on disk,
    not the files git tracks, so an untracked PNG fails it locally. The narrative moved to the
    v1.14 record; the Priority line deleted.
  - *Measured* (`[dev]` venv plus playwright 1.65.3, darwin/arm64, after merging `main`):
    `test_docs_consistency` 60 passed and 1 skipped; `test_vale` 21 passed; ruff,
    `rulebook_limits` and `skill_caps` clean; CI's Vale steps 0 errors; `tests.reader_output`
    unchanged against b31bda1ee. No `gui/src` change, so no vitest or browser run.

Next: none in this WP. A page lands on `main` with the first of #1970, #1971 or #1974 to merge,
and from then the check has a corpus.
- **2026-12-03** — created by a ghostshift runner. No open WP owns a process convention for
  the GUI's review pictures: WP-2214, whose § How the maintainer reviews it would extend, is
  closed, and WP-2246 closes in PR #1974.
