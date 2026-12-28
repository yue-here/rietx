# WP-2384 — A frozen one-fit script runs in CI on Linux and Windows

Milestone: unscheduled · Status: ✅ 2026-12-25 — the nightly `frozen` job is green on Linux and Windows (PR #2439), and with the hook removed it fails on both for the missing package data (run 51750274163)
Track: Candidates — named on a use case, not yet on a measurement
Depends on: —

## Goal

A scheduled CI job freezes a one-fit script with the PyInstaller hook rietx ships, on Linux and on Windows. It fails when the frozen fit loses the compiled kernels, stamps the wrong version or records its run outside the configured root.

## Context

**Source.** Issue #1651 (mustachefeeling, 2026-11-17), the follow-up PR #1644 filed. The 2026-12-07 issue triage folded it into WP-1950 as that WP's task "or a follow-up WP's" once #1644 merged. #1644 merged on 2026-12-15 (`6b509134b`) and shipped in 1.14.0. WP-1950 closed on 2026-12-17 and this WP took the issue over.

**What exists** (checked at `6c39c8298`). rietx ships a PyInstaller hook through the `pyinstaller40` entry point (`pyproject.toml`: `hook-dirs = "rietx.__pyinstaller:get_hook_dirs"`; the hook is `src/rietx/__pyinstaller/hook-rietx.py`). It collects the package's data files and submodules, names `rietx_kernels` as a hidden import and copies the dist-info metadata. `tests/test_pyinstaller_hook.py` checks only what needs no PyInstaller: the entry point resolves and the hook asks for those four things. An application sets the run root once with `RIETX_RUNS_DIR` or `rietx.runs.set_root` (WP-1950).

**The one real freeze** (WP-1950's 2026-11-17 entry: macOS arm64, CPython 3.12, PyInstaller 6.22.3, onedir, rietx built as a wheel into a clean venv). The hook arm ran a one-fit script on the compiled tier, stamped the installed version and wrote one run directory under the configured root, nothing in the working directory; 120 MB. The control, frozen from a `main` without the hook, raised `ModuleNotFoundError: No module named 'rietx.data'` and stamped `0.0.0+dev`. The kernels loaded in the control too, because PyInstaller follows the function-level `import rietx_kernels`.

**What #1651 asks.** A job that installs the built wheel and PyInstaller, freezes `one_fit.py`, runs it from an empty working directory with `RIETX_RUNS_DIR` set, and asserts three things: `rietx.model.compiled.unavailable()` is `None`; `provenance.package_version` equals the installed metadata; exactly one run directory sits under the root and the working directory stays empty. The same on Windows, where `rietx_kernels` is an abi3 `.pyd` and the run lock takes the Windows path. The issue suggests `nightly.yml` over `ci.yml`, since a freeze takes a few minutes and about 120 MB.

**The seam.** `nightly.yml` already has a `windows-latest` job (around line 124) and Linux jobs. CI runs no GUI browser tests, and a freeze needs none.

## Non-goals

- A macOS freeze in CI (done once by hand; add it only if the job is cheap there).
- `pyinstaller-hooks-contrib` (WP-1950's prior art: the other route, needing a PR elsewhere).
- The CPU-affinity question WP-1950 left in its Context.

## Tasks

- [x] A script under `tests/` (outside the wheel) that builds the one-fit inputs from package data, fits, and prints the three facts as JSON. It runs unfrozen in the fast suite, so its logic is tested on every PR.
- [x] A `nightly.yml` job, Linux and Windows: build the wheel, install it and PyInstaller into a clean venv, freeze the script, run it from an empty directory with `RIETX_RUNS_DIR` set, and assert the three facts.
- [x] The job's first green run on both platforms, its wall time and bundle size recorded in the handover entry. (2026-12-22, nightly run 51064963561.)
- [x] The acceptance's control run: the `frozen` job red on both platforms on a branch whose `pyproject.toml` has no `pyinstaller40` entry point. (2026-12-25, run 51750274163.)
- [x] Skill: none expected, since an agent driving rietx does not freeze it (as WP-1950 said on 2026-11-17). Confirmed 2026-12-19: this WP adds a script under `tests/` and a CI job, and no public name.

## Acceptance

The nightly's freeze job is green on Linux and Windows, and fails when the hook is removed (one run on a branch with the entry point deleted).

```sh
gh run list --workflow nightly.yml --limit 1
.venv/bin/python -m pytest tests/test_pyinstaller_hook.py
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #1651; PR #1644; WP-1950.
- PyInstaller documentation, *Understanding PyInstaller Hooks* and *Run-time Information*.

## Handover log

- **2026-12-25** — the control run, and the WP closes. The nightly job that freezes a fit was
  run once with rietx's PyInstaller hook taken out, and it failed on Linux and on Windows for
  that reason. So the job can fail, and a hook that stops working will turn the nightly red.
  - *Measured.* Run 51750274163, dispatched on the throwaway branch `frozen-control-1225` at
    `74d53fb0b`: `main` at `4b5beef1d`, less the `pyinstaller40` entry point in
    `pyproject.toml` and every other job in `nightly.yml`. PyInstaller 6.22.3 and rietx
    1.15.0.dev0, as in the green run of 2026-12-22. The wheel, the install and the freeze
    succeeded on both, and only the step "Run the frozen fit from an empty directory" failed.

    | | Linux x86_64 (job 159981356563) | Windows AMD64 (job 159981356333) |
    |---|---|---|
    | the error | `ModuleNotFoundError: No module named 'rietx.data'` | the same |
    | the warning before it | `no installed distribution named 'rietx': results will be stamped '0.0.0+dev'` | the same |
    | exit code | 1 | 1 |
    | job, wall | 47 s | 101 s |
    | bundle (`du -sh`) | 213M | 176M |

    Both lines are what the controls made by hand showed on macOS (WP-1950) and Windows (the
    2026-12-19 entry). The unchanged nightly passed on `main` the day before (run 51589206562).
  - *Not shown.* The run stops at the missing data, before the fit. So the checks on the
    kernels and on the run directory have still failed only in the unit test of `judge()`.
  - *Next.* None here. Issue #1651 closes with the PR that lands this entry. The branch
    `frozen-control-1225` is never merged and can be deleted.
- **2026-12-22** — the job's first run in CI, recorded by a ghostshift runner in PR #2518. The scheduled nightly on `main` froze the one-fit script on Linux and on Windows, and both frozen fits passed all three checks. The hook rietx ships is therefore tested every night on the two platforms nobody had checked in CI. The WP stays open for one run: nothing in CI has yet shown that the job fails when the hook is missing, which the acceptance asks for.
  - *Measured.* Nightly run 51064963561 (schedule, `main` at `8322d47b8`, 2026-12-22 13:06 UTC), PyInstaller 6.22.3, `rietx-kernels` 1.5.0, rietx 1.15.0.dev0. In both, the kernels loaded and were enabled, the stamped version was the installed one, one run directory sat under the root, the working directory was empty, and the fit converged at Rwp 0.09283, the number of both freezes made by hand.

    | | Linux x86_64 (job 157670555648) | Windows AMD64 (job 157670555417) |
    |---|---|---|
    | CPython | 3.13.18 | 3.13.17 |
    | job, wall | 61 s | 113 s |
    | the freeze step | 41 s | 65 s |
    | the fit | 3.0 s | 3.7 s |
    | bundle (`du -sh`) | 221M | 183M |

    The nightly as a whole was red that day, on the Windows fast suite and the macOS job. Neither is this WP's. No earlier scheduled run has the `frozen` job, which reached `main` that morning with PR #2439.
  - *Next.* The control run. Delete the `pyinstaller40` entry point from `pyproject.toml` on a throwaway branch, dispatch `nightly.yml` there, and expect `frozen` red on both platforms. `frozen` runs only at the default scope, which starts every other nightly job too, so delete those jobs on that branch first. Windows and macOS have the control by hand (the 2026-12-19 entry and WP-1950); Linux has none. Then close this WP, and issue #1651 with it.
- **2026-12-19** — the script and the nightly job landed, in PR #2387 (a ghostshift runner). A nightly job now freezes one fit with the PyInstaller hook rietx ships, on Linux and on Windows, and fails unless the frozen fit ran on the compiled kernels, stamped the installed version and recorded its run under the configured root with the working directory left empty. The same freeze, run by hand on Windows, passes with the hook and fails without it, as WP-1950's macOS freeze did. What is left is the job's first run in CI, which needs a manual dispatch of `nightly.yml` that a runner may not make.
  - *Done.* `tests/frozen_fit.py` builds the `fap` standard's inputs from the package data, fits them with a plain `Refinement`, and prints the three facts as JSON. It exits 0 when all hold, 1 when any fails, 2 without `RIETX_RUNS_DIR`. It imports only rietx and the standard library, since the freeze carries nothing else. The kernels fact asks `compiled.enabled()` as well as `compiled.unavailable()`, because a tier that loaded but is switched off still fits on the numpy path. The version fact compares against `--expect-version`, which the job reads from the build venv, so the frozen process does not judge itself. Three tests in `tests/test_pyinstaller_hook.py`: one subprocess fit unfrozen, the verdict failing each fact, and the refusal without a root. `nightly.yml` gains a `frozen` job (ubuntu-latest, windows-latest, CPython 3.13, PyInstaller unpinned and its version logged, 30 min timeout). `nightly.yml`'s header names it. `tests/CLAUDE.md` does not, because the sentence took the file past its size budget.
  - *Measured, the freeze* (Windows 11, Ryzen 3900X, CPython 3.12, PyInstaller 6.22.3, rietx 1.15.0.dev0 built as a wheel into a clean venv, onedir; scratch scripts, not committed). Hook arm, from an empty directory with `RIETX_RUNS_DIR` set: exit 0; kernels loaded and enabled; stamped `1.15.0.dev0` as expected; one run directory under the root, the working directory empty; `converged`, Rwp 0.09283 (WP-1950's macOS number); 193 MB; wheel build 2 s, install 4 s, freeze 114 s, run 11 s of which the fit 3.6 s. One PyInstaller warning, outside rietx (scipy's `_cdflib` hidden import). Control arm, the same script frozen from a wheel built with the `pyinstaller40` entry point deleted: exit 1, `ModuleNotFoundError: No module named 'rietx.data'` before the fit, and the version warning naming `0.0.0+dev`; 184 MB.
  - *Measured, unfrozen* (same machine, `[dev]` venv, CPython 3.12): the script's fit 5.3 s on the compiled tier and 60 s under `RIETX_COMPILED=0`, which is why the fast tests judge a failing verdict with `judge()` and never by running the numpy path.
  - *Measured, tests* (same machine, `[dev]` venv, CPython 3.12, through ghostshift's serial queue, alone): the fast selection 18825 passed, 607 skipped, 31 xfailed in 14 min, on the tree before the WP-file entry. This branch adds 3 tests, so passed+skipped should sit 3 above `main`'s on the same machine; no local baseline was run (`tests/CLAUDE.md` § Running). Added-test cost from that run's junit file: 9.7 s for the subprocess fit, 0.01 s for the other two. The subprocess test joins the fast tier's tail and is not `slow` because the WP asks for the script's logic to run on every PR, and one fit on the compiled tier is the cheapest way to run it as a fresh process sees it. `python -m tests.reader_output` exit 0 (unchanged). CI's lint steps, run locally: ruff, ruff format on the tutorials, `skill_caps`, `skill_surface`, `audit_delta`, `code_references --delta` and `rulebook_limits` exit 0; Vale 0 errors and 331 warnings, none on a line this branch wrote (it touches no page).
  - *Review.* `/code-review high --fix` found one problem: the sentence this branch added to `tests/CLAUDE.md` took the file 119 B past its rulebook budget, which would have failed `lint`. Taken back out in c6b06ae40.
  - *Settled by Claude.* PyInstaller unpinned in the job, on the job's purpose: it should break when a PyInstaller an application would install today breaks the hook. The alternative, a pin, gives a steadier nightly and misses that. CPython 3.13 in the job, as the nightly's other Windows and Linux jobs use.
  - **Lands through PR #2439** (2026-12-22, a ghostshift runner): #2387's head is merged into #2439's branch with five others, and merging #2439 merges it.
  - *Next.* (1) Dispatch `nightly.yml` once on `main` after the merge (the maintainer, or a session allowed to dispatch), and record the `frozen` job's wall time and bundle size per platform here, ticking task 3. (2) The acceptance's control run: one dispatch on a throwaway branch with the entry point deleted from `pyproject.toml`, expecting the `frozen` job red on both platforms. The Windows half of it is above, by hand. (3) Close the WP and issue #1651 once both runs are in.
- **2026-12-17** — created, from WP-1950's close (a ghostshift runner). No open WP owns #1651: a search of `docs/wp/` for PyInstaller and #1651 finds only WP-1950. Checked against the tree at `6c39c8298`: the entry point, the hook and `tests/test_pyinstaller_hook.py` are on `main`, and no workflow freezes anything. Next: the first task, since the script must run unfrozen before a job can freeze it.
