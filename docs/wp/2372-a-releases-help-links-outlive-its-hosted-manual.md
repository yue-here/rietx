# WP-2372 — A release's help links outlive its hosted manual

Milestone: unscheduled · Status: 🔄 2026-12-15 — claimed by @yue-here (ghostshift runner)
Track: The repo's own process
Depends on: —
Priority: P3 2026-12-15 — no link breaks yet: v1.10's are the first, once v1.16 ships; going to `/docs/stable/` by hand is the workaround

## Goal

A help link printed by any release since v1.10 keeps reaching a manual page after the site stops
hosting that release's minor. Today it returns GitHub Pages' 404.

## Context

- Since WP-1986's 9th session (2026-10-22), every help link a release prints, and the GUI's
  `docs_url`, is built on `rietx._about.docs_base(version)`:
  `<DOCS_URL>/docs/<docs_version(version)>`, where a release `1.10.2` reads `1.10`. Every
  `help.py` anchor is relative to that root. A release cut after v1.9 links `/docs/<minor>/`,
  never a redirect stub.
- `docs/docs_versions.py` assembles the site's `/docs/` on each Pages deploy. It keeps the
  newest release of each of the last `KEEP_MINORS = 6` minors, each at `docs/X.Y/`. A minor
  outside those six is simply not fetched, and nothing is written at its old address. So once
  v1.16 ships, every help link in an installed v1.10 404s. One version of the tree measured
  7.4 MB on 2026-10-16, so the cap is a convenience, not Pages' 1 GB limit.
- The script already writes two kinds of redirect stub, so the fix has a shape in the tree:
  `RETIRED` sends each page of the retired old manual (`docs/manual/`) to its new page, with a
  script that carries the `#fragment` over (WP-1979, WP-1986's 13th session), and `RENAMED`
  writes a stub inside each hosted tree at a page that moved. `tests/test_docs_versions.py`
  holds both.
- Options a session would weigh, none chosen here: (a) a stub tree at each pruned minor's
  address (`docs/X.Y/<page>.html` to the same page under `stable/`), written from stable's page
  list; (b) one site-root `404.html`, which GitHub Pages serves for any missing path, whose
  script maps `/docs/X.Y/<path>` to `/docs/stable/<path>`; (c) stop pruning. Check GitHub
  Pages' documented custom-404 behaviour before choosing (b). A page that stable no longer
  holds needs `RENAMED`'s answer too.
- Source: WP-1986's 9th-session review declined it and left it for the maintainer; the
  2026-12-15 close filed it here. The same review's two other findings were declined as
  harmless and are recorded there (a `.postN` or `+local` build links `dev`; `kept_releases`
  parses tags beside `docs_version`).

## Non-goals

- The two harmless findings above.
- Redirect rows for the 240 retired-manual headings that no new page holds (declined at
  WP-1986's close: nothing is known to link them).

## Tasks

- [x] Choose among the options above, with what GitHub Pages documents, and build it in
      `docs/docs_versions.py`. Chose (a), a stub tree at each retired minor's address
      (`retired_minors`, `assemble(..., retired)`); grounds in the handover entry.
- [x] Tests in `tests/test_docs_versions.py`: an address under a pruned minor reaches the
      same page under `stable/`, fragment kept; a page stable lacks goes where `RENAMED` says,
      or to stable's root.
- [ ] Skill: none expected, since an agent reads the manual through the address the package
      prints; say so at handover.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_docs_versions.py
```

## Handover log

- **2026-12-15** — created by the WP-1986 close-out (a ghostshift runner's bookkeeping PR,
  #2255). No open WP owns `docs/docs_versions.py`: WP-2024 touches it only for a renamed URL,
  and WP-2062 only names `RENAMED`. Next: the first task.
