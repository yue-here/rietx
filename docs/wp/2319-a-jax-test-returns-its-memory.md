# WP-2319 — a jax test returns its memory when it ends

Milestone: unscheduled · Status: ✅ 2026-12-12 — closed by PR #1928: after each jax case the suite frees jax's caches and, on glibc, the freed pages; the jax job's peak memory on CI's Linux runner halved (12 to 6 GiB), counts identical
Track: The repo's own process
Depends on: —

## Goal

After each test that reached jax, `tests/conftest.py` frees the compiled
executables and returns the freed pages to the OS, so the fast suite's peak
memory at `-n 8` on Linux falls from about 26 GB to about 14 GB with the same
pass, skip and xfail counts.

## Context

Issue #1847 (mustachefeeling, 2026-11-25), a proposal with measurements.

**What holds the memory.** `make_jax_jacobian` jits a new closure per call,
and jit embeds the model's arrays in the compiled executable (the module
docstring of `backend/jax_backend.py` says so). Those executables stay
referenced until `jax.clear_caches()`. Freed, glibc keeps the pages, so the
resident size barely moves until `malloc_trim(0)` returns them. The reporter
measured that either half alone does almost nothing.

**The reporter's numbers** (commit `0e79e455f`, a 32-core Linux workstation
under WSL2, glibc 2.43, Python 3.12.14, jax/jaxlib 0.11.2, fast suite at
`-n 8 --dist loadgroup`, 15909 passed, 291 skipped and 30 xfailed in every
arm). They are the reporter's and are not reproduced on this tree:

| after each jax test | suite peak RSS | worst worker at end | wall |
|---|---|---|---|
| nothing (today) | 26.2 GB | 5.0 GB | not comparable |
| `gc.collect()` + `malloc_trim(0)` | 25.2 GB | 5.1 GB | 314 s |
| `gc.collect()` + `jax.clear_caches()` + `gc.collect()` + `malloc_trim(0)` | 14.2 GB | 1.9 GB | 327 s |

"A jax test" was every test in `test_backend_jax.py` plus the `[jax…]`
parametrisations of `test_cross_backend.py`, 92 tests. Those 92 left 16.3 GB
behind across 8 workers; `test_jacobian_matches_analytic[jax-toy_body]` alone
left 4.5 GB. The other ~16 100 tests left about 0.7 GB a worker. The wall
cost is about 4 %, small because conftest note 2's persistent compile cache
(`tests/.jax_cache`) turns each recompile into a disk read. On an arm64 Mac
the same sequence, with `malloc_zone_pressure_relief` in place of the trim,
moved the end RSS by about 0.2 GB (4.3 → 4.1 GB), so the gain is a glibc one.

**The shape.** An autouse fixture beside conftest note 3's figure autoclose,
which closes figures only when pyplot was imported, so the tests that never
plot pay nothing. This one acts only when the test reached jax. Two keys are
on offer: `"jax" in sys.modules` plus the item, or `tests/jax_cases.reaches`,
the reader CI's `--jax-cases` selection already uses (conftest note 5). The
second is one authority for "reached jax" and is the convention to take.
After the test: `jax.clear_caches()`, `gc.collect()`, then `malloc_trim(0)`
through `ctypes.CDLL("libc.so.6")`, guarded to Linux and wrapped so a
non-glibc libc (musl) skips it. A `gc.collect()` after every test would cost
more than it saves.

Checked against the tree at `02341ffdb`: nothing under `tests/` or `src/`
calls `clear_caches` or `malloc_trim`; conftest notes 2, 3 and 5 are as the
issue describes them.

No source module changes. The tier of the one rule added (when to free) is
none: it is test hygiene, not a heuristic in the package.

## Non-goals

- Changing `make_jax_jacobian`'s per-call jit. That is a speed question for
  the jax backend, and the closures are what the agreement matrix tests.
- Sizing CI's `-n` or its runners. That follows the measurement here.

## Tasks

- [x] Measure the baseline first on this tree: the fast suite's peak RSS on
      Linux at the `-n` a developer uses and on CI's `--jax-cases` job, with
      counts. If CI's jax job peaks well inside its runner's memory, say so
      and keep the change for local runs only.
- [x] The autouse fixture in `tests/conftest.py`, keyed on
      `tests/jax_cases.reaches`, with its note in the module docstring.
- [x] Tests: the fast suite's counts unchanged (passed + skipped + xfailed,
      exactly), and the peak RSS before and after on Linux, quoted with venv
      and platform.
- [x] Skill: none. Test hygiene changes nothing an agent driving rietx does.

## Acceptance

The fast suite's counts are identical before and after, and its peak RSS on
Linux falls, both quoted with venv and platform in the handover.

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m pytest tests/test_backend_jax.py tests/test_cross_backend.py
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #1847, with the reporter's probe described there (per-test RSS from
  `/proc/self/status`, peak after resetting VmHWM through
  `/proc/self/clear_refs`).
- glibc `malloc_trim(3)`; jax `jax.clear_caches`.

## Handover log

- **2026-12-12** — On GitHub's Linux runner the fixture halves the jax job's
  peak memory. The job's cases peaked at 12 GiB of the runner's 15 without it
  and at 6 GiB with it, in two runs of each, with the same pass and skip
  counts. Wall clock did not move outside the spread between runs. The
  fixture now runs only where glibc's `malloc_trim` exists, so on a Mac it
  does nothing and costs nothing. The WP closes with PR #1928.

  *Done.* Merged `origin/main` (clean; `41299cdd0`). Narrowed the cleanup to
  glibc (`c084b6227`), the addition the 2026-12-04 funnel pass took from its
  blind checker: `_release_jax_memory` now stands down unless the cached
  `_malloc_trim()` finds `ctypes.CDLL("libc.so.6").malloc_trim`, before it
  even asks `jax_cases.reaches`. Note 7 says so. Then the funnel pass's one CI
  run: a temporary job in `ci.yml` (`bb66565c5`, `0cd73415d`, reverted in
  `8c44f3903`). A workflow file new on a branch did not fire on push, so the
  job went into `ci.yml`, where a draft's `pull_request` run starts it beside
  lint.

  *Measured* (CI run 49010402130 on `0cd73415d`: ubuntu-latest, 4 vCPU,
  15 GiB, glibc 2.43; `uv venv --python 3.13`, `[dev,jax]`; the fast jax
  job's command verbatim, `-n auto` being 2 workers there; "before" is
  `tests/conftest.py` from `main` at `eb3fca424`, so only the fixture
  differs; each arm on its own runner with a cold jax compile cache, as the
  job runs; peak is the summed RSS of the pytest process tree, sampled every
  0.5 s by `ps`):

  | arm | run | counts | peak tree RSS | largest one process | wall |
  |---|---|---|---|---|---|
  | before | 1 | 237 passed, 21 skipped | 12.09 GiB | 6.17 GiB | 838 s |
  | before | 2 | 237 passed, 21 skipped | 11.84 GiB | 6.53 GiB | 597 s |
  | after | 1 | 237 passed, 21 skipped | 5.98 GiB | 3.43 GiB | 588 s |
  | after | 2 | 237 passed, 21 skipped | 5.97 GiB | 3.47 GiB | 757 s |

  The halving holds in both runs and the two arms do not overlap. The wall
  clock spreads 600 to 840 s inside one arm, so the recompile cost after
  each `clear_caches()` is not visible at this sample size. Task 1's clause
  "if CI's jax job peaks well inside its runner, keep it local" does not
  apply: without the fixture the job used 80 % of the runner's memory. The
  reporter's workstation figure at `-n 8` (26 to 14 GB) is not re-measured;
  CI's fast legs install no jax, so the jax job is the one Linux place the
  fixture acts in CI.

  *Fast suite on this Mac* (final tree, merged with `main` at `eb3fca424`;
  worktree venv `[dev,jax]`, CPython 3.12.10 arm64, jax 0.12.1; macOS 26,
  `-n auto`, under the shared suite lock): 18066 passed, 316 skipped, 31 xfailed, none failed. Off glibc the
  fixture returns at once, so these counts are `main`'s by construction.

  *Gates.* `ruff check src tests examples` clean; CI's lint steps run
  locally (ruff format, `vale sync`, `write_bodies`, `build.py --prose`,
  Vale: 0 errors; skill caps, skill surface, audit delta, code references,
  rulebook limits, reader-output cap all exit 0). `tests.reader_output`
  exits 0. `tests/test_jax_cases.py`: 50 passed, 1 skipped. Audit table
  untouched and no package heuristic added, so no generality judge.
  `/code-review` not run: the code change is 15 lines of test hygiene, and
  the lead's PR review is the review.

  Next: none in this WP. If the PR merges, the jax job's memory headroom on
  CI goes from 3 GiB to 9 GiB.

- **2026-12-01** — The fixture is in, in PR #1928. After each fast case
  that reaches jax, the suite now clears jax's caches, collects, and on
  glibc returns the freed pages. The fast suite's counts are identical with
  and without it. Its point is Linux memory, and nobody has measured that on
  this tree yet: the numbers here are from an arm64 Mac, where the fixture
  moves peak memory by no more than run-to-run noise, as the reporter found
  there too. Merging it is safe for counts and costs the jax cases about 40 s
  on a Mac. Whether it pays is still the Linux measurement.

  *Done.* `tests/conftest.py` note 7 and the autouse `_free_jax_memory`,
  which calls `_release_jax_memory(item)`: it stands down unless jax is in
  `sys.modules` and `tests/jax_cases.reaches(item)`, then runs
  `jax.clear_caches()`, `gc.collect()` and, on Linux only, `malloc_trim(0)`
  through `ctypes.CDLL("libc.so.6")` (an `OSError` or `AttributeError`, as on
  musl, skips it). No source module changed. Skill task: none, as planned.
  Tier of the rule added (when to free): none, test hygiene. The generality
  judge was not dispatched, since the audit table is untouched and no
  package heuristic was added.

  *Gotcha, now fixed.* The first version named jax inside the fixture's own
  body. Rule (b) of `tests/jax_cases.py` reads the code of every fixture a
  case requests, and an autouse fixture is requested by every case. So every
  case "reached jax": the cleanup ran after all ~16 600 fast cases (fast
  suite 28 min instead of 12 on this Mac) and `--jax-cases` selected the
  whole tier. `test_jax_cases.py::test_a_real_collection_keeps_the_jax_rows_and_leaves_the_rest`
  caught it. The jax-naming body now lives in a helper the rule does not
  read, and its docstring says why. The selection is back to 226 fast cases
  in 11 files.

  *Measured* (arm64 macOS 26, 10 cores, 16 GB; worktree venv `[dev,jax]`,
  CPython 3.12.10 aarch64, jax 0.12.1; `-n auto` = 10 workers; one shared
  warm jax compile cache; "before" is this tree with main's `conftest.py`
  swapped in, so only the fixture differs; peak is the summed RSS of the
  pytest process tree sampled every 0.5 s by `ps`, one run each):

  | selection | arm | counts | peak tree RSS | largest one process | wall |
  |---|---|---|---|---|---|
  | fast `-m "not slow"` | before | 3 failed, 16330 passed, 275 skipped, 30 xfailed | 6.36 GB | 2.14 GB | 787 s |
  | fast `-m "not slow"` | after | 3 failed, 16330 passed, 275 skipped, 30 xfailed | 7.07 GB | 2.46 GB | 717 s |
  | `--jax-cases` | before | 209 passed, 17 skipped | 7.46 GB | 1.44 GB | 109 s |
  | `--jax-cases` | after | 209 passed, 17 skipped | 6.61 GB | 1.87 GB | 150 s |

  The two arms' peaks move in opposite directions in the two selections, so
  on macOS the fixture's effect is inside the noise of one run. The
  `--jax-cases` rows include the acceptance's `test_backend_jax.py` and
  `test_cross_backend.py`. The 41 s added to the jax selection is the
  recompiles after each `clear_caches()`, read back from the disk cache. The
  fast run adds no tests (`tests.added_test_times`: 0 added). The three
  failures are the same in both arms and are not this WP's: the
  `…_survive_a_process_that_imported_spgrep` tests in
  `test_indexing_reduce.py`, `test_magnetic_operators.py` and
  `test_wyckoff.py` fail with "spgrep no longer flips the flag" on this venv
  (spgrep 0.9.0, spglib 2.8.0), while main's CI was green on `1be51bedf`.
  A newer spgrep release is the likely cause; unchecked.

  *Review.* `/code-review` was not run: the shift had under 2 % of its weekly
  quota left and the diff is 45 lines of test hygiene whose one real bug the
  suite already caught. The lead's PR review is the review.

  Next: (1) measure the fast suite's peak RSS on Linux before and after, the
  reporter's probe or a `ps` sampler over the process tree, at the `-n` a
  developer uses; the reporter (issue #1847) has the workstation. (2) If
  Linux shows the drop, tick tasks 1 and 3 and close. If CI's `[dev,jax]`
  job peaks well inside its runner, say so and keep the fixture anyway, since
  it is free outside the jax cases.

- **2026-11-28** — created, from the 2026-11-28 issue triage (issue #1847).
  Checked against the tree at `02341ffdb`: no `clear_caches` or `malloc_trim`
  anywhere under `tests/` or `src/`, and conftest's notes 2, 3 and 5 hold as
  quoted. No open WP owns it: WP-2036 (the nightly legs) owns a full suite
  that finishes, not its memory, and no other open WP touches `conftest.py`'s
  hygiene. Next: the baseline task, since CI's own numbers decide whether
  this is worth a fixture there.
