# WP-1313 — the GUI dist belongs to main

Milestone: unscheduled · Status: ✅ 2026-12-14 — main owns the GUI dist; the interim `.gitattributes` line is gone
Track: The repo's own process
Depends on: — (the token, environment and switch are the maintainer's to set, § By hand; no branch-protection change)

## Goal

`src/rietx/gui/static` is fresh on `main` and only on `main`: a post-merge
workflow rebuilds and commits it there, the PR-side `build, diff, test` check
turns advisory (still reporting whether the bundle changed), and concurrent
GUI branches stop conflicting on bundler output. Releases are unaffected —
the wheel builds from a tag on main.

## Context

This is the deferred half of the maintainer's own ruling on issue #159:
"the interim lands now, the larger change is deferred. … The larger change —
dist as main's artifact, post-merge rebuild, PR check advisory — is not being
taken up in this pass. **It needs a WP**: it puts a workflow with write
access on a protected `main`, and the branch-protection settings are the
maintainer's to change by hand."

**Why the dist is committed at all** rules out "don't commit build output":
`pyproject.toml` ships `src/rietx/gui/static` inside the wheel, so
`pip install rietx` gives a working GUI with no node toolchain.

**The measured cost.** PR #118 paid four review round-trips to the same two
files (`assets/app.js`, `build-info.json`) with nothing in its code half
changing. Any two branches touching `gui/src/**` conflict by construction,
and the cost scales with the square of concurrent GUI work — v1.2's GUI
milestone had five PRs each invalidating every open GUI branch.

**Where the risk actually sits** (the maintainer's measurement, which
strengthened the case): `build-info.json` is six lines, so two edits share a
hunk and git conflicts loudly — that is *not* the dangerous case. The
dangerous case is `assets/app.js`, where two branches editing different
regions **auto-merge with no conflict at all** (measured with edits 115
lines apart in the 131-line, 280 kB bundle — both present in the result).
The failure mode is the pair together: the hash conflicts and is resolved by
taking a side, while the bundle beside it has already been spliced from two
builds — a dist that satisfies the freshness gate and corresponds to no
tree. The merged `.gitattributes` interim (`-merge -diff`, issue #163)
does not cover the silent case. The change also makes the guarantee
*stronger*: today each branch's dist is the build of that branch in
isolation, and merge order decides which bundle lands.

**The design, as ruled:** a post-merge job on main runs
`npm --prefix gui ci && npm --prefix gui run build` and commits any
difference; the PR check keeps building and diffing but reports instead of
failing; branches carry their `gui/src/**` changes and not the bundle. The
one hard part is the write path onto protected main — a workflow token (or
app) allowed to push, which interacts with the protection rules only the
maintainer can edit. The WP's deliverable therefore includes a short written
instruction for the by-hand half, not an automation of it.

### Findings, checked against the tree on 2026-12-12

The inherited entries were folded here on 2026-12-12 (from WP-1506, 1438, 1461,
1462 and 1986). Each claim below was checked against `origin/main` at 5be8fbe31.

- **Branch protection requires `lint` and `ci-ok` only** (read with
  `gh api repos/yue-here/rietx/branches/main/protection`), with
  `enforce_admins` off and no pull-request or push restriction. So `gui.yml`'s
  `build, diff, test` was never a required check. What blocks a pull request
  with a stale dist is `tests/test_gui_dist.py` in the fast suite, which
  `ci-ok` summarises. Making the PR side advisory therefore means that test,
  not only `gui.yml`.
- **A direct push to main must carry the required statuses, unless the pusher
  is an admin.** GitHub's "About protected branches" says admins are exempt by
  default, and `enforce_admins` is off here. `GITHUB_TOKEN` is not an admin,
  so the default workflow token is refused (GH006). No branch-protection
  setting lets an app or a deploy key skip a required check under classic
  protection; a ruleset's bypass list could. Hence the write path below needs
  a secret, and no protection change.
- **A push made with `GITHUB_TOKEN` starts no workflow; one made with a
  personal access token or an app token does** (GitHub, "Triggering a
  workflow"). So the bot's push runs `ci.yml` on main, which cancels the
  merge commit's run in flight, and runs `gui.yml` once more. That run finds
  nothing to commit and stops, so it cannot loop.
- **The digest covers every file under `gui/src`, tests included, and the
  whole of `src/rietx/viz/static`** (`gui/scripts/build_info.py`, asserted by
  `test_the_sources_the_digest_covers_are_the_ones_that_matter`). A test-only
  edit therefore makes main commit a new `build-info.json` and nothing else.
  That commit is kept: one six-line file, and narrowing the digest would undo
  WP-1425's reason for covering tests.
- **The build writes two committed outputs**: the dist under
  `src/rietx/gui/static` and the vendored uPlot and svgcanvas copies under
  `src/rietx/viz/static` (`gui/scripts/vendor.py`, WP-1461). The rebuild
  commits both. `rxplot.mjs` in the second directory is source, so a branch
  still commits its own edits there. `test_the_vendored_chart_library_is_the_pinned_release`
  goes advisory with the digest test, since a dependabot pin bump now leaves
  the copies to main.
- **A release cannot ship a stale dist.** `docs/RELEASING.md` step 4 requires
  the nightly green on the tagged commit, and the nightly runs
  `test_gui_dist.py`, where a stale dist fails.
- **Dropped as stale**: the screenshot churn (the rebuild regenerates no
  screenshot) and the three.js allow-list question (WP-1462 closed it).

## Non-goals

- **Not the `.gitattributes` interim** — merged (issue #163); it stays until
  the switch is on and is removed by this WP then.
- **Not touching how the wheel is built** — `docs/RELEASING.md`'s rule
  stands: the workflow builds from the tag; nothing here changes a release
  artefact.
- **Not GUI code or `gui/CLAUDE.md`'s session rules beyond the freshness
  clause** — one rule moves (freshness is main's obligation, not the
  branch's); nothing else.

## Tasks

- [x] The post-merge workflow: rebuild, diff, commit-if-changed on main;
      idempotent, and a no-op commit is never created.
- [x] The PR check turns advisory: still builds, still reports "bundle
      would change: yes/no", never blocks; the useful signal survives.
- [x] `gui/CLAUDE.md` and the Commands block's rebuild line updated to say
      whose obligation freshness now is.
- [x] Remove the interim `.gitattributes` entry once the maintainer has
      turned the switch on (§ By hand, step 3). Until then branches still
      commit bundles, and the entry is what stops two builds splicing.
- [x] The by-hand instruction: exactly which branch-protection settings the
      maintainer must change, written next to the workflow file; land the
      workflow disabled-or-inert until that is done.
- [x] Tests where they can exist (workflow lint/dry-run; the check's
      advisory output asserted in CI config review) + a full local
      `npm --prefix gui ci && npm --prefix gui run build` proving the
      committed dist reproduces.

## By hand

The workflow landed inert. The repository variable `GUI_DIST_PUBLISH` is the
switch, and `.github/workflows/gui.yml`'s header is the authority for the
steps. They are copied here so the maintainer can act from this file.

1. Create a fine-grained personal access token as the repository's admin
   (github.com/settings/personal-access-tokens/new): resource owner
   yue-here, repository access "Only select repositories" set to rietx,
   repository permission Contents: Read and write, the longest expiry offered.
   Main requires `lint` and `ci-ok`. A commit pushed straight to main carries
   neither, and only an admin may push past them (`enforce_admins` is off).
   No branch-protection setting changes.
2. Create the environment and give it the token, so that only a job running
   on a protected branch (today, main alone) can read it:
   ```sh
   gh api -X PUT repos/yue-here/rietx/environments/gui-dist \
     --input - <<< '{"deployment_branch_policy":{"protected_branches":true,"custom_branch_policies":false}}'
   gh secret set GUI_DIST_TOKEN --env gui-dist --repo yue-here/rietx   # prompts for the token
   ```
3. Turn the switch on and run the workflow once:
   ```sh
   gh variable set GUI_DIST_PUBLISH --body on --repo yue-here/rietx
   gh workflow run gui.yml --ref main --repo yue-here/rietx
   ```
   The `publish` job then reports that main's dist is current, or pushes one
   commit, "Rebuild the GUI dist from main". If its push is refused with
   GH006, the fine-grained token did not carry the admin's bypass. Replace it
   with a classic token with the `repo` scope, by step 2's second command.

To turn it off, `gh variable delete GUI_DIST_PUBLISH --repo yue-here/rietx`.
A branch then rebuilds the dist itself again, and the checks fail on a stale
one.

## Acceptance

```sh
npm --prefix gui ci && npm --prefix gui run build && git diff --exit-code src/rietx/gui/static
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
```

The bar: after a merge to main touching `gui/src/**`, main's dist is the
build of main's tree (not of any branch's), the PR check reports without
blocking, and two concurrent GUI branches merge with no conflict in
`src/rietx/gui/static`.

The shipping PR carries `Closes #159`.

## References

- Issue #159 — the proposal, the maintainer's ruling, and both measurements
  (the four round-trips; the silent `app.js` auto-merge).
- Issue #163 (merged) — the interim this replaces.
- `docs/RELEASING.md` — why the wheel path is untouched.

## Handover log

- **2026-12-14** — The WP is closed. Main now owns the GUI dist. Yue turned
  the switch on today and ran the workflow on main, and it went green. So a
  branch that edits the GUI no longer commits a bundle, and main rebuilds
  after the merge. The interim `.gitattributes` line that refused to merge
  the dist is removed, as the WP planned. One thing stays unmeasured: the
  first run found main's dist already current and pushed nothing, so nobody
  has yet seen the token push past main's required checks.

  *Done.* The `src/rietx/gui/static/** -merge -diff` line and its comment
  left `.gitattributes`. `gui.yml`'s header no longer promises the removal.
  Its turn-off note now says to restore the line, since with the switch off
  two branches' bundles can again merge into one `app.js` without a
  conflict. Nothing in `tests/`, `.claude/` or `src/` read the line.

  *Measured.* Run 49258134482 (workflow_dispatch on main at `bb88db7`,
  2026-12-14): `build` passed, its dist tests included. `publish` found the
  token in the `gui-dist` environment, rebuilt, and printed "Main's dist is
  already the build of main (bb88db7)". It made no commit. No local suite
  ran: the change is one attribute line and a YAML comment, and neither can
  move a measured number.

  *Gotchas.* The push path waits for the first merge that changes a GUI
  source. If that run's `publish` fails with GH006, the fine-grained token
  lacks the admin's bypass. `gui.yml`'s header step 3 names the fix: a
  classic token with the `repo` scope.

  *Next.* Watch `gui.yml`'s `publish` job on the first merge that touches
  `gui/src/**`. A green run there that pushes "Rebuild the GUI dist from
  main" is the last unmeasured claim. A red one needs Yue to swap the token.

- **2026-12-12** — Main can now own the GUI dist, behind one switch the
  maintainer turns on. Once the repository variable `GUI_DIST_PUBLISH` is on,
  `gui.yml` rebuilds main after each merge touching the GUI and commits any
  difference, and a branch carries GUI sources without the bundle. Nothing
  changes for any pull request until then, because the switch moves the
  pull-request checks and the rebuild together. Turning it on needs a token,
  an environment and the variable (§ By hand), and no branch-protection
  change: main requires only `lint` and `ci-ok`, and an admin's push is exempt
  from both. PR #2195. (Ghostshift runner, team shift MacBook-Air-9db21f.)

  *Done.* `gui.yml`: the `publish` job (main only, after `build`, skipped on
  its own commit, three tries if main moves) and the `build` job's report
  "Bundle would change: yes/no", failing only while the switch is off; `build`
  also runs `tests/test_gui_dist.py` on the branch's own fresh build. `ci.yml`
  sets `RIETX_STALE_DIST=skip` once the switch is on, and then
  `test_gui_dist.py` skips its three freshness tests and four content tests
  on a stale dist (the content tests would otherwise read main's older build
  against the branch's expectations). Unset, a stale dist fails, so the
  nightly, which gates a release, fails on a stale main. Rulebooks:
  `gui/CLAUDE.md`, root `CLAUDE.md`'s Commands line, `CONTRIBUTING.md`, the
  pr-review skill, `dependabot.yml`. The `.gitattributes` `-merge` interim
  stays until the switch is on (open task).

  *Measured* ([dev] venv, macOS arm64, node v24.22.1).
  `npm --prefix gui ci && npm --prefix gui run build` on this tree reproduces
  the committed dist and vendored copies byte for byte. `test_gui_dist.py`:
  fresh 17 passed; stale under the default 2 failed, 15 passed; stale under
  `skip` 11 passed, 6 skipped. vitest 1185 passed. Fast selection: 17 827 passed, 536 skipped, 31 xfailed in 9 min 21 s; it
  ran while the review's fixes landed, so `test_gui_dist.py` was rerun on the
  final tree (the counts above). The added test costs milliseconds, so no
  junit timing was taken.
  CI lint steps (ruff, format, skill caps and surface, audit delta, code
  references, rulebook limits, Vale 0 errors) clean. +1 test
  (`test_a_stale_dist_fails_unless_it_is_mains_to_rebuild`).

  *Review.* `/code-review high --fix` found four; three landed (`publish`
  waits for `build`; `publish` skips the run its own commit starts, so a
  build that stopped reproducing its bytes cannot commit in a loop; the
  content tests skip on main's stale build under `skip`). The fourth, keep the
  `-merge` interim, landed by the blind check below.

  *Settled by Claude* (checked blind by the `decision-check` agent, which
  agreed on all but call 5, where its reason decided):
  1. Write path: a fine-grained admin token in a `gui-dist` environment
     limited to protected branches, under GitHub's admin exemption and
     python-semantic-release's documented practice. Alternatives: a GitHub App
     with a ruleset bypass (needs a protection migration), a classic `repo`
     token (kept as the written fallback if the fine-grained one is refused),
     a bot pull request (a human merge per GUI merge).
  2. One variable activates both halves, so the pull-request checks never
     relax while main does not rebuild. Alternative: relax at merge.
  3. The bot commit runs CI (no `[skip ci]`), so main's merged bundle is
     tested the same hour. It cancels the merge commit's in-flight `ci.yml`
     run. Alternative: `[skip ci]`, tested next morning.
  4. A test-only `gui/src` edit makes main commit a new `build-info.json`;
     kept, since WP-1425 covers tests on purpose and the commit is six lines.
  5. The `-merge` interim stays until the switch is on. I had removed it;
     the checker's fact decided: while the switch is off branches still
     commit bundles, and a spliced `app.js` beside a matching hash passes
     every freshness check, so a release cut in that window could ship one.
  6. `RIETX_STALE_DIST` defaults to `fail` (a guard fails loud by default).
  7. `gui.yml`'s advisory job runs the dist tests on the branch's build
     (+1-2 min, GUI pull requests only), keeping the pre-merge structural
     checks.
  The checker also judged the freshness tests' skip within issue #159's
  ruling: it is the same digest comparison as `gui.yml`'s, and it is the
  check that actually blocks a pull request.

  *Gotchas.* The auto-mode classifier refused `uvx actionlint` twice
  ("Undermining Oversight"), so the workflows were checked by
  `yaml.safe_load` only. That the fine-grained token carries the admin's
  exemption is not measured; step 3's first run measures it, with the
  classic-token fallback written.

  *Next.* The maintainer: § By hand, steps 1-3. Then one session: remove the
  `.gitattributes` interim, tick the last task, and close the WP with
  `Closes #159`. Until then this PR does not close #159.

- **2026-11-17** — Settled by Claude 2026-11-17 under this WP's own Depends line: the WP is
  runnable now. Only the branch-protection toggles are Yue's, and they come last, after the
  workflow lands inert with its by-hand instruction (task 4). The alternative was to hold
  the WP until Yue flips them. Recorded from Part C item 12 of the 2026-11-17 decisions
  batch (Ghostshift runner, no code changed).

- **2026-09-01** — created, from issue #159 (2026-09-01 triage; the ruling
  that deferred it is quoted in Context). Settled: the design as ruled;
  first open item is the write-path mechanism onto protected main, which
  decides how the by-hand instruction reads.
