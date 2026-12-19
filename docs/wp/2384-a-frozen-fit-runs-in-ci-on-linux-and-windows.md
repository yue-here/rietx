# WP-2384 — A frozen one-fit script runs in CI on Linux and Windows

Milestone: unscheduled · Status: 🔄 2026-12-19 — claimed by @yue-here (ghostshift runner)
Track: Candidates — named on a use case, not yet on a measurement
Depends on: —
Priority: P3 2026-12-17 — the shipped PyInstaller hook was checked once, by hand on macOS; a hook that breaks on Linux or Windows would reach an embedding application unflagged, but no user has reported one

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
- [ ] A `nightly.yml` job, Linux and Windows: build the wheel, install it and PyInstaller into a clean venv, freeze the script, run it from an empty directory with `RIETX_RUNS_DIR` set, and assert the three facts.
- [ ] The job's first green run on both platforms, its wall time and bundle size recorded in the handover entry.
- [ ] Skill: none expected, since an agent driving rietx does not freeze it (as WP-1950 said on 2026-11-17).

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

- **2026-12-17** — created, from WP-1950's close (a ghostshift runner). No open WP owns #1651: a search of `docs/wp/` for PyInstaller and #1651 finds only WP-1950. Checked against the tree at `6c39c8298`: the entry point, the hook and `tests/test_pyinstaller_hook.py` are on `main`, and no workflow freezes anything. Next: the first task, since the script must run unfrozen before a job can freeze it.
