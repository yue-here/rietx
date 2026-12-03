# WP-2251 — the review page is the project's way to send a visual question

Milestone: gui-overhaul · Status: 🔄 2026-12-03 — claimed by @yue-here (a ghostshift runner)
Depends on: —
Priority: P4 2026-12-03 — bookkeeping: a process check and a template, changing no number and no decision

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

- **2026-12-03** — created by a ghostshift runner. No open WP owns a process convention for
  the GUI's review pictures: WP-2214, whose § How the maintainer reviews it would extend, is
  closed, and WP-2246 closes in PR #1974.
