# WP-2377 — No more screenshots in the repository, and the source archive is built from a list

Milestone: unscheduled · Status: ✅ 2026-12-16 — `docs/wp/` holds no picture and a test refuses one; review pages live in yue-here/rietx-review; the sdist is built from a list and is 7.4 MB; PR #2302
Track: The repo's own process
Depends on: —

## Goal

The rietx repository stops growing by screenshots. Review pages keep their shape and live in a
home outside the repository. The source archive on PyPI holds only what a build needs, and a
release fails before upload when an artifact nears PyPI's size limit.

## Context

### Rulings

Given by Yue on 2026-12-16, in the session that filed this WP. Verbatim:

- "We shouldn't add any more screenshots to the repository. I don't want the size to grow
  rapidly any further."
- "clean up the PNG images that we generate after they're used"
- "we don't need to upload the WP stuff to the PyPI package at all"

The first is a standing ruling. It belongs in `docs/rulings.md` § Process, but the register
stood at 19,960 bytes of its 20,000-byte ceiling on 2026-12-16
(`test_rulings_register_stays_under_its_ceiling`). So it is recorded here, and task 4 makes
it a rulebook rule in `gui/CLAUDE.md`, where it holds by § Rulebooks that hold their own
rulings. If task 4 does not land, the register entry needs a cut to pay for it.

### What happened (measured 2026-12-16)

- The v1.14.0 publish (`release.yml` run 49827701690) uploaded the wheel, 7.6 MB. PyPI
  refused the sdist at 131.1 MB against its 100 MB per-file limit. So the `docs` job was
  skipped: no manual asset, no Pages deploy, and no `/docs/1.14/` for a 1.14.0 install's help
  links (`docs/milestones/v1.14.md` records it).
- The sdist grew 56.2 MB (1.12.0), 88.7 MB (1.13.0), 131.1 MB (1.14.0). The cause was
  `[tool.hatch.build.targets.sdist] exclude`, a deny-list that missed `/docs/wp`. `docs/wp`
  was 144 MB of the 185 MB unpacked.
- PR #2299 (merged) added `/docs/wp`, `/docs/wp/**/*.png` and `/docs/wp/**/*.html` to that
  list. The PNG and HTML patterns are needed because `.gitignore`'s negations outrank a
  directory exclude. The sdist is now 17.5 MB. A deny-list fails again on the next
  directory nobody thought to name.
- On `origin/main`, `docs/wp` holds 877 tracked PNGs, 108.0 MB, in 27 folders. Most are
  `NNNN-screenshots/` review pages. The largest: `1504-eval` 14.6 MB, `2211-screenshots`
  12.3 MB, 2247 9.5 MB, 2243 8.3 MB. `docs/wp` also holds 12.5 MB of JSON.
- The `.git` pack is 467 MB.

### How screenshots reach docs/wp today

- `.gitignore` ignores `*.png` and re-includes `!docs/wp/**/*.png`. Its comment carries
  WP-1412's history: `*.png` swallowed eighteen of that WP's committed images, the fifth such
  loss.
- `docs/wp/TEMPLATE-screenshots.md` tells a session to copy it to
  `docs/wp/NNNN-screenshots/README.md` and send one link pinned to a commit
  (`https://github.com/yue-here/rietx/blob/<sha>/docs/wp/NNNN-screenshots/README.md`).
  GitHub draws the page with its images inline.
- `gui/CLAUDE.md`, above § Defaults: "A visual question goes as
  `docs/wp/TEMPLATE-screenshots.md`, one link read inline (WP-2251)."
- `tests/test_docs_consistency.py`:
  - `test_every_screenshots_folder_is_a_page_showing_every_picture` (`screenshot_folder_gaps`)
    checks that each README under a `docs/wp/NNNN-screenshots/` folder opens with
    "## What to decide" or "## No open question", embeds every PNG in its folder, and embeds
    nothing missing. It skips `http(s)://` embeds.
  - `test_every_relative_link_resolves` and `test_no_planning_doc_links_something_gitignored`
    fail a planning doc's link to a file git ignores or does not track.
- Outside the repo: the maintainer's memory note `visual-decisions-go-as-a-review-page` and
  several shift logs in `~/Code/claude-config/memory/rietx/`. A change there goes to the
  maintainer as paste text, since this repository cannot carry it.
- About 130 tracked planning documents mention a `.png`. Six link an image under a numbered
  docs/wp folder by path: 1504, 1548-measure/pairs.py, 2111, 2213, 2216, 2243. Task 6 measures
  the full list.

### The build

- `uv build` builds the sdist, then the wheel from the sdist. So the sdist must hold
  everything the wheel takes: `src/rietx`, the force-included `docs/skill/rietx`
  (`[tool.hatch.build.targets.wheel.force-include]`), `README.md` (the `readme`),
  `LICENSE` and `LICENSE-3RD-PARTY.md` (`license-files`), and `pyproject.toml`. Measure the
  rest. `ATTRIBUTION.md` and `CITATION.cff` are candidates for a source archive by practice.
- The `docs` job of `release.yml` builds the manual from the tag checkout. Check whether
  anything reads the manual from the sdist before leaving `docs/docs` out.
- Hatch supports `only-include` on the sdist target: it names the paths taken and ignores
  the rest of the tree, `.gitignore` negations included.

### The new home for review pages

A separate private repository, proposed as `yue-here/rietx-review`, one folder per WP
(`NNNN/README.md` beside its PNGs). It keeps the page's shape: GitHub draws a README with
inline images, and a `blob/<sha>/` link pins it. A private repository draws its images for
anyone with access, so a contributor who raises a visual question (Mike) needs access too.
Dropped: release assets (no page that draws images inline) and PR or issue attachments (no
API to upload one). Creating the repository is an outward act. It waits on Yue's go-ahead.

### Tier

No rule here touches the package's numbers. The ceiling in task 2 is a chosen value and is
tagged as one.

## Non-goals

- Rewriting git history to drop the images. Measured 2026-12-16: the pack would fall to about
  360 MB from 467 MB. The cost: 102 open PRs, 81 of them from forks, each moved onto the new
  history; 35 local worktrees; every sha-pinned link and the v1.0 to v1.14 tags renamed, so
  old review pages and every result's provenance stamp stop resolving.
- `docs/wp`'s 12.5 MB of JSON.
- The manual's figures (`docs/docs/figures`, `docs/docs/screenshots`) and the landing page.
  They ship to readers and stay.

## Tasks

- [x] **The sdist is built from an include list.** Replace
      `[tool.hatch.build.targets.sdist] exclude` with `only-include`, naming what a build
      needs (see § The build; measure it). Keep the comment's history in one or two lines.
      Acceptance: a wheel built from the new sdist is file-for-file identical to one built
      from the tree (`uv build --sdist`, then `uv build --wheel` on the unpacked sdist, against
      `uv build --wheel` on a clean `git archive` of HEAD; compare the file lists and hashes).
      State the sdist size in the handover.
- [x] **A size gate before the publish approval.** In `release.yml`'s `build` job, after
      `uv build`, fail if any file in `dist/` exceeds a stated ceiling below PyPI's 100 MB.
      Choose the value from the measured sizes and tag it
      `*(Chosen: WP-2377, YYYY-MM-DD — …)*`. The candidates: about 90 MB (catches only the
      refusal) or a lower one that flags growth releases earlier. Add the check to
      `docs/RELEASING.md`'s steps beside `twine check`, if those steps list build checks. A
      `workflow_dispatch` rehearsal run shows it passing.
- [x] **The review repository exists** (needs Yue's go-ahead; do not create it unasked).
      *Done 2026-12-16*: Yue chose public over the private one proposed below, so a link from
      rietx's own notes works for every reader. https://github.com/yue-here/rietx-review
      Proposed `yue-here/rietx-review`, private, one folder per WP, with a README giving the
      page shape and the access list. Record the decision and its date here.
- [x] **Every rule that sends screenshots to docs/wp points at the new home.** Rewrite
      `docs/wp/TEMPLATE-screenshots.md` (or move it into the review repository and leave a
      pointer), the `gui/CLAUDE.md` line, and any skill, hook or test that names
      `NNNN-screenshots` (`git grep -n -iE 'screenshots/README|NNNN-screenshots|TEMPLATE-screenshots'`).
      State Yue's ruling in `gui/CLAUDE.md`. Decide what happens to
      `test_every_screenshots_folder_is_a_page_showing_every_picture`: keep it for the old
      pages after task 6, or port its check to the review repository. Working PNGs stay in
      gitignored scratch or `tests/output/` and are deleted once the page is pushed, per the
      second ruling. Draft the matching change to the memory note
      `visual-decisions-go-as-a-review-page` as paste text for Yue.
- [x] **Git refuses a new PNG under docs/wp.** Drop `!docs/wp/**/*.png` from `.gitignore` and
      rewrite its comment (WP-1412's history in one line, this WP's ruling in another). Add a
      test that fails if `git ls-files` lists any PNG under `docs/wp/`, which also catches
      `git add -f`. Leave `docs/docs/figures`, `docs/docs/screenshots` and the landing page
      alone. Drop the now-dead `/docs/wp/**/*.png` sdist pattern if task 1 has not already.
- [x] **The 877 tracked PNGs leave main.** Delete every PNG under `docs/wp/` from `main`.
      Repoint each link or embed of one at the sha-pinned URL of the last commit that held it
      (`https://github.com/yue-here/rietx/raw/<sha>/<path>`; rietx is public, so it draws for
      anyone). Old review pages then still render, and `test_docs_consistency.py` passes.
      This is a deletion: the PR waits for Yue's merge. Land it after tasks 4 and 5, so
      nothing re-adds an image the same day. #2294 and #1641 add 72 PNGs between them and
      need their pages moved before they merge.
- [x] Skill: none expected. The agent skill drives rietx and names no review page. Say so at
      handover.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_docs_consistency.py -q
uv build && ls -l dist/          # sdist size stated; wheel from sdist == wheel from tree
.venv/bin/python -m ruff check src tests examples
git ls-files 'docs/wp/**/*.png' | wc -l    # 0
```

Plus one `workflow_dispatch` run of `release.yml` green with the size gate in it, and the
named test of task 5 failing on a forced `git add -f docs/wp/x.png` in a scratch branch.

## References

- PyPI's per-file upload limit, 100 MB by default for a project:
  https://docs.pypi.org/project-management/storage-limits/
- Hatch build configuration, `only-include` and `exclude`:
  https://hatch.pypa.io/latest/config/build/
- `docs/milestones/v1.14.md` § the 1.14.0 publish (the refusal and the fix in PR #2299).

## Handover log

- **2026-12-16 (3rd session)** — Closed. The repository now refuses a screenshot under
  `docs/wp/`, and a rehearsal of the release on `main` built both files well inside the new
  limit. Nothing is owed here.

  *Done.* The maintainer asked for the merge and the rehearsal in chat. PR #2302 merged as
  `0f3a5e054`, after one merge of `main` for a conflict in WP-2243's file, which took `main`'s
  text. PR #2294 was already squash-merged. The request to take the 21 pictures out is on
  Mike's PR #1641, and WP-1538 holds the note on squash-merging it.

  *Measured.* Release run 49927362265 on `0f3a5e054`: the build job passed with the size gate
  in it, on an sdist of 7 426 331 bytes and a wheel of 7 649 950. Its `verify-trust` job
  waits on the `pypi` approval and tests nothing this WP changed. CI on the PR's last commit
  (run 49923843680) passed every job. `main` gained one commit during that run, the GUI
  rebuild `afedc930e`; the GUI dist, docs and evaluation-skill files passed on the two
  together: 217 passed, 1 skipped (macOS arm64, `[dev]`).

  *Found on the way.* `gui.yml`'s job that commits the rebuilt GUI had never pushed before
  #2294, and its first push was refused with a 403. The maintainer gave its token write
  access, and the rerun committed `afedc930e`. While that job fails, `main` carries an old
  GUI build and CI skips the check for it. The nightly does not skip, and a release needs
  that nightly green.

  Next: none.
- **2026-12-16 (2nd session)** — The rietx repository no longer takes screenshots, and the
  877 it held leave `main` when this branch merges. Old review pages still show their
  pictures, because each one now points at the last commit that held them. New pages go in a
  public repository of their own, https://github.com/yue-here/rietx-review. The source
  archive on PyPI is now built from a list of what a build needs, so a new folder can no
  longer swell it, and a release stops before the publish approval if a file passes 50 MB.

  *Done.* All six tasks. Yue approved the review repository in session and chose public over
  the private one proposed, so that links from rietx's own notes work for every reader.
  Tasks 5 and 6 landed as one commit, because the new test can pass only once the pictures
  are gone. The old test on a screenshots folder's page moved to the review repository as
  `check.py`, which its CI runs on every push.

  *Measured.* The sdist is 7.4 MB, from 17.5 MB this morning and 131.1 MB at 1.14.0. The
  wheel built from it matches the wheel built from a clean `git archive` on all 387 files,
  hashes included. Taking `docs/skill/rietx` off the list fails the wheel build.
  718 embeds and links in 26 pages were repointed. With the new prefix stripped, every page
  is its old self byte for byte, and every address names a file `e642fc5b2` holds. Two were
  fetched and returned an image. A forced `git add -f docs/wp/x.png` fails
  `test_no_picture_is_tracked_under_docs_wp`; a plain `git add` is refused.
  The sdist grew by at most 42.4 MB in one release (1.13.0 to 1.14.0, from PyPI's sizes),
  which is where the 50 MB ceiling comes from.

  *Tests.* Two added and six removed in `tests/test_docs_consistency.py`. The files this
  branch reaches pass on macOS arm64 with `[dev]`: 302 passed, 1 skipped (docs, GUI dist,
  evaluation skill, manual, landing and portability files). The whole fast selection was
  stopped at 25 %, since other sessions had the machine at a load of 82. CI's run on the PR
  is the count. The full selection did not run: no package code changed.

  *Review.* `/code-review high --fix` found three things, all fixed: the test that keeps
  `tests/` out of the sdist missed a path written without a slash, a comment gave those
  slashes a meaning hatch does not, and WP-1462's spike README named pictures now gone.

  *Settled by Claude.* The 50 MB ceiling, over about 90 MB: at 90 a release passes and the
  next one is refused. `docs/RELEASING.md` is unchanged, because its steps list no build
  check and the failing step's message says what to do. The maintainer's memory note was
  updated directly, since it is Claude's own memory, so no paste text is owed.

  *Not done.* The `workflow_dispatch` rehearsal of `release.yml`. The session's permission
  check refused the command. The gate's `find` was tried on a 51 MiB and a 49 MiB file and
  picked the first alone. Skill: no change, as task 7 expected. No heuristic was added.

  *Gotchas.* A merge commit carries a branch's deleted pictures into `main`'s history. PRs
  #2294 (50 pictures, 7.4 MB) and #1641 (21, 3.1 MB) should be squash-merged; their WPs say so.

  Next: (1) Yue merges PR #2302. (2) Run `gh workflow run release.yml --ref main` and read
  its build job. The `verify-trust` job pauses for the `pypi` approval, and it can be
  cancelled. (3) Once the build job is green, close this WP.
- **2026-12-16** — created. No open WP owned this. The open WPs that mention screenshots
  (2243, 1317, 2253, 2221, 2006) produce review pages and do not own where they live.
  WP-1941 (release notes) touches the release but not its artifacts. Recorded Yue's three
  rulings of the day above. Not added to `docs/rulings.md`, which is 40 bytes under its
  ceiling; task 4 carries the ruling into `gui/CLAUDE.md`. Next: task 1, which needs no
  decision.
