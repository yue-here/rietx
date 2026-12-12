# WP-1313 — the GUI dist belongs to main

Milestone: unscheduled · Status: 🔄 2026-12-12 — claimed by ghostshift MacBook-Air-9db21f
Track: The repo's own process
Depends on: — (the branch-protection toggles are the maintainer's to flip by hand)
Priority: P4 2026-09-23 — CI bookkeeping; a merge conflict on bundler output is the whole cost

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
- [ ] Remove the interim `.gitattributes` entry once the maintainer has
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

- **2026-11-17** — Settled by Claude 2026-11-17 under this WP's own Depends line: the WP is
  runnable now. Only the branch-protection toggles are Yue's, and they come last, after the
  workflow lands inert with its by-hand instruction (task 4). The alternative was to hold
  the WP until Yue flips them. Recorded from Part C item 12 of the 2026-11-17 decisions
  batch (Ghostshift runner, no code changed).

- **2026-09-01** — created, from issue #159 (2026-09-01 triage; the ruling
  that deferred it is quoted in Context). Settled: the design as ruled;
  first open item is the write-path mechanism onto protected main, which
  decides how the by-hand instruction reads.
