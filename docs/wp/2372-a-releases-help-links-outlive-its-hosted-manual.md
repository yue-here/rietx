# WP-2372 — A release's help links outlive its hosted manual

Milestone: unscheduled · Status: ✅ 2026-12-15 — a retired minor's address keeps a redirect page per manual page, into stable (PR #2266)
Track: The repo's own process
Depends on: —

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
- [x] Skill: none expected, since an agent reads the manual through the address the package
      prints; say so at handover. None: the skill names no versioned address.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_docs_versions.py
```

## Handover log

- **2026-12-15** — closed (a ghostshift runner, PR #2266). A help link an installed rietx
  prints keeps working after the website stops hosting that release's manual. Each released
  minor from v1.10 on that the site does not host now gets a redirect page at every manual
  page's old address, into the same page of the newest release's manual, with the section
  anchor carried over. Nothing is deleted and nothing changes until a minor is pruned: v1.10
  is first, when v1.16 ships. Keeping every release's manual instead is ruled out by size.

  *Done.* `docs_versions.retired_minors(releases, kept)`: every non-draft, non-prerelease
  `vX.Y.Z` minor from `FIRST_VERSIONED = (1, 10)` on that `kept` lacks, so a minor whose asset
  never reached its release, or was deleted early (`docs/RELEASING.md`), is covered too.
  `assemble(..., retired)` writes `docs/<minor>/<page>.html` for every page a hosted release
  tree holds (stable plus each kept minor, less `_static/`) and each `RENAMED` old name. The
  target is the page under `stable/` (`dev/` before any release has a tree): the `RENAMED`
  new name first, else the page, else the front page. A `MOVED_ANCHORS` row filed under the
  old-tree page whose `RETIRED` successor is that page is tried first, as the old tree's
  stubs do. A stub always lands on a real page, so none can loop, and `assemble` refuses a
  retired name that is hosted, `dev`, `stable` or not `X.Y`. `main()` now reads the releases
  API past its first page of 100. Four new tests, nine cases, in `tests/test_docs_versions.py` (43 there,
  from 34); `docs/RELEASING.md` and `docs/landing/README.md` say the pruned address stubs.
  `/code-review high --fix` found six: three nits fixed (a renamed page's moved headings, a
  stale paging comment, an annotation), three recorded below.

  *Measured* (macOS arm64, `[dev]` venv). The four release trees v1.10.0 to v1.13.0 hold 125
  to 139 HTML pages each and unpack to 29.7 to 31.9 MB (13.6 MB as an asset); stable lacks
  none of v1.10's pages. So the six-minor site is about 255 MB of Pages' documented 1 GB
  published-site limit, and keeping every minor would reach it near 31 trees, about ten
  months at this year's two to three minors a month. A real assembly (`main()` against the
  live releases API, `KEEP_MINORS` set to 3 so v1.10 retires as it will at v1.16, the assets
  read from `gh release download` since urllib truncated them on this machine twice) wrote
  138 stubs, 68 kB, at `/docs/1.10/`. All 124 of v1.10's pages reach the same page under
  stable, and all 52 of v1.10's help links (`help.py` anchors at the tag) land on a page
  holding their heading; one of them, `theory/estimation.html#convergence`, through
  `MOVED_ANCHORS`. Fast selection on the branch before main was merged in: 18340 passed,
  564 skipped, 31 xfailed in 604 s on a loaded machine, nine of the passes this WP's cases;
  they took 0.90 s together. No full suite: the change moves no measured number.

  *Settled.* Option (a) over (b), a site-root `404.html` whose script maps the path: GitHub
  serves that page with HTTP status 404, so an agent's fetch tool reports a failure where a
  stub returns a page naming its target, and a reader without scripts gets nothing. Option
  (c), stop pruning, fails the 1 GB limit above. `KEEP_MINORS` stays 6: the stubs are
  needed at any value below "all".

  *Not generalised.* (1) A page deleted without a `RENAMED` row, once no hosted tree holds it,
  gets no stub and 404s under a retired minor; listing a retired tree's pages means
  downloading its 13.6 MB asset on every deploy, and none of v1.10's pages is missing from
  stable today. The guard is the existing rule that a moved page gets a `RENAMED` row. (2) A
  page that falls back to the front page keeps the reader's fragment, which a browser
  ignores. (3) A retired minor's `.html.md` markdown copies and `llms.txt` get no stub: the
  package prints only `.html` addresses.

  Next: none. A follow-up only if a manual page is ever deleted outright, which (1) covers.

- **2026-12-15** — created by the WP-1986 close-out (a ghostshift runner's bookkeeping PR,
  #2255). No open WP owns `docs/docs_versions.py`: WP-2024 touches it only for a renamed URL,
  and WP-2062 only names `RENAMED`. Next: the first task.
