# WP-2323 — spglib's raise-mode guards outlive spgrep

Milestone: unscheduled · Status: ✅ 2026-12-01 — the raise-mode guard tests enter the mode through spglib's env var
Track: The repo's own process
Depends on: —

## Goal

The three tests that guard rietx's spglib refusals against spglib's raise mode
enter that mode the way it is still entered, and pass on spgrep 0.9.0. The
comments that justify the guards name the hazard as it now stands.

## Context

**What broke.** spgrep 0.9.0 reached PyPI 2026-11-30 22:58 UTC. Its release
notes list "refactor: remove the spglib dependency" (spglib/spgrep#396): it
searches symmetry with moyopy instead. Importing spgrep no longer imports
spglib, so it no longer sets `spglib.error.OLD_ERROR_HANDLING = False`. Three
tests asserted that it did, as the precondition of their probe, and fail with
"spgrep no longer flips the flag" (CI run 46564578143, PR #1928, on 3.11 and
3.14; reproduced locally on `main`'s tree with spgrep 0.9.0):

- `tests/test_wyckoff.py::test_the_site_constraints_refusal_survives_a_process_that_imported_spgrep`
- `tests/test_indexing_reduce.py::test_the_spglib_fallbacks_survive_a_process_that_imported_spgrep`
- `tests/test_magnetic_operators.py::test_the_magnetic_group_refusal_survives_a_process_that_imported_spgrep`

**Why the guards stay.** spglib declines a cell it cannot solve in two ways:
it returns `None` in its legacy mode and raises `SpglibError` in its raise
mode. rietx's four refusal sites catch both (`wyckoff.SPGLIB_REFUSALS`,
`indexing.reduce.SPGLIB_REFUSALS`, `magnetic.isotropy.IDENTIFY_REFUSALS`,
the `try` in `magnetic.operators.magnetic_group`). spgrep was one way into
raise mode, and not the only one. spglib 2.8.0 reads the mode on every call
from `SPGLIB_OLD_ERROR_HANDLING` in the environment before the attribute
(`spglib/error.py`, `_check_OLD_ERROR_HANDLING`), so a user's shell can set
it and no in-process reset undoes it. spglib's own docstring announces raise
mode as the only mode in 3.0. So the guards are live, and the tests must keep
reaching them.

**Why not a version-conditional skip.** spgrep 0.9.0 requires Python ≥ 3.11,
the same floor as rietx, so every CI environment installs it. A skip would
leave all four guards untested everywhere.

**The new way in.** The env var is the documented, process-wide switch and is
read per call, so a test can set it with `monkeypatch.setenv` in-process. No
subprocess is needed: the subprocess existed only because the old trigger was
an import. Each probe first shows the raw spglib call raising in that mode,
so the test fails loudly if spglib ever stops honouring the variable.

The tier of each rule this WP adds: none. It changes tests and comments only.

## Non-goals

- Moving rietx from spglib to moyopy: WP-1452.
- Moving rietx to spglib's raise mode as its own default.

## Tasks

- [x] The three probes enter raise mode through `SPGLIB_OLD_ERROR_HANDLING=0`, assert the raw spglib call raises there, and drop spgrep
- [x] Comments naming spgrep as the cause (the four guard sites, `tests/conftest.py`'s fixture, `test_magnetic_isotropy.py`'s twin, the `[dev]` comment in `pyproject.toml`) say what changed in 0.9.0
- [x] Skill: none. No agent driving rietx sees this.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_wyckoff.py tests/test_indexing_reduce.py tests/test_magnetic_operators.py tests/test_magnetic_isotropy.py -n auto --dist loadgroup
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- spgrep v0.9.0 release notes, https://github.com/spglib/spgrep/releases/tag/v0.9.0
- spglib 2.8.0, `spglib/error.py` (the mode switch and its deprecation note)

## Handover log

- **2026-12-01** — closed (PR #1929). spgrep 0.9.0 replaced spglib with moyopy, so
  importing it no longer switches spglib into raise mode, and three tests that
  relied on that switch failed on every branch. The guards those tests protect
  are still needed: spglib reads the mode from `SPGLIB_OLD_ERROR_HANDLING` on
  every call, and its 3.0 makes raise mode the only mode. The tests now enter
  raise mode through that variable, in-process, and no longer need spgrep.
  *Done*: a `spglib_raise_mode` fixture in `tests/conftest.py` sets the
  variable with `monkeypatch` and first shows a raw spglib call raising; the
  three tests use it, renamed `..._survives_spglibs_raise_mode`. The comments
  at the four guard sites, the conftest reset fixture, the isotropy twin's
  docstring and the `[dev]` comment in `pyproject.toml` now name every route
  into the mode. `/code-review high --fix` found one overlong docstring line,
  fixed. *Measured*: each guard mutated once (`SPGLIB_REFUSALS = ()` in
  `wyckoff.py` and `reduce.py`, the `except` in `magnetic_group` swapped for
  another exception): all three tests went red with the raw
  `SpglibCppError: spacegroup search failed`, and back to green restored. The
  fixture with the variable set to `1` fails with its own message. Fast
  suite, `[dev]`, darwin/arm64, alone on the machine: 16128 passed, 468
  skipped, 30 xfailed, about 10 min. passed+skipped did not move by the
  three renamed tests, which replace three that failed. *Not generalised*:
  seven more sites catch `SpglibError` with no raise-mode test (`cif.py:472`,
  `magcif.py:1197`, `subgroups.py:677,1365`, `distortion.py:596`,
  `isotropy.py:1993,2382`); that note went to WP-1452's Inherited, since its
  port rewrites every one of them. *Next*:
  none here.
- **2026-12-01** — created. No open WP owns this: WP-1452 is the moyopy
  migration and WP-1418 the magnetic engine; neither covers a red required
  check from a dev dependency's release.
