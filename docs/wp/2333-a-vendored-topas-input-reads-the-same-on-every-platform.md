# WP-2333 — a vendored TOPAS input reads the same on every platform

Milestone: unscheduled · Status: ✅ 2026-12-04 — the regenerated TOPAS input is compared in text and to 1e-13 in its numbers
Track: The repo's own process
Depends on: —

## Goal

`tests/test_tof_topas_synthetic.py::test_the_vendored_input_is_what_this_tree_writes`
passes on Windows as well as macOS and Linux, and still fails when the writer
changes anything TOPAS could see.

## Context

**What broke.** The nightly workflow on `main` was red on 2026-12-02 and
2026-12-03 (runs 46780437168, 47045321821) in one job only, the Windows fast
suite, on two tests: `test_the_vendored_input_is_what_this_tree_writes[type1]`
and `[type3]`. The test regenerates the `.inp` that
`rietx.io.projects.topas_tof.from_tof` writes for the synthetic bank in
`tests/data/tof/topas_synthetic/` and compared it byte for byte with the
vendored file, the input TOPAS v6 ran on 2026-10-01. Commit 2596915f4 fixed
the line endings, the first Windows difference. What remains is two numbers
per file: Windows writes `scale ! 176.7766952966369` and
`scale ! 84.8528137423857` where the vendored file has `176.77669529663686`
and `84.85281374238569`.

**Why.** The writer converts each phase scale as S·sin θ_bank/0.01 and writes
it with `repr`, all 17 significant digits. The bank is at 2θ = 90°, so the
value passes through `math.sin(math.radians(45.0))`, which calls the
platform's C library. The true sine of that double is
0.70710678118654750275…. macOS and Linux return the correctly rounded
0.7071067811865475. Windows' C runtime returns 0.7071067811865476, one ulp
higher and 0.63 ulp from the true value. Feeding the higher value through the
same arithmetic on macOS reproduces Windows' two numbers to every digit. So
the difference is the platform's libm, not `repr` and not the writer's code.

**Where the fix goes.** The writer cannot make its text platform-stable
without either rounding (which still flips a digit at a rounding boundary)
or rewriting the vendored file, which would then no longer be the input TOPAS
ran (its SHA-256 is in the fixture's README). The test's claim is that the
vendored input is the model this tree writes, so that the curve comparison is
not of a stale writer. A last-bit difference does not change that model. So
the test compares the text outside the numbers exactly and each number to
1e-13 relative. That is about 600 ulp at the two scales, room for a short
chain of libm steps, and ten orders below the 1.5e-3 bar the curves are held
to. The project's one other precedent, `tests/test_backend_shim.py`'s bit-identity goldens, stays
exact and pins a platform instead. Its job differs: it must see a refactor
move one ulp, where this test must see a stale writer.

The tier of each rule this WP adds: none. It changes a test and a fixture
README.

## Non-goals

- Making `from_tof`'s text identical across platforms. No contract asks for
  it, and TOPAS reads the numbers.
- The latent siblings listed in the handover entry. They are green on every
  platform today.

## Tasks

- [x] The regeneration test compares text exactly and numbers to `INP_REL_TOL` (1e-13 relative); a test plants Windows' sin(45°) on any platform (passes) and a 1e-12 move of a scale (fails); the fixture README says why
- [x] Skill: none. No agent driving rietx sees a test fixture.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_tof_topas_synthetic.py -n auto --dist loadgroup
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

The nightly's Windows fast-suite job passes on `main` after the merge.

## References

- Nightly runs 46780437168 (2026-12-02) and 47045321821 (2026-12-03), job
  "fast suite (Windows)".
- `tests/data/tof/topas_synthetic/README.md` (the fixture's provenance).

## Handover log

- **2026-12-04** — renumbered from WP-2330, which #2004 filed on `main`
  first (the rigid-body torsion validator). This branch's earlier commit
  messages still say WP-2330; they were not rewritten, since the branch is
  pushed and merged with `main`, never force-pushed.
- **2026-12-04** — closed (PR #2006). The Windows nightly failed because
  Windows' C library returns sin(45°) one ulp higher than macOS's and Linux's,
  and the TOPAS writer prints all 17 digits of a scale computed from it. The
  test that checks the vendored TOPAS input is this tree's now compares the
  text exactly and each number to 1e-13 relative, so a platform's last digit
  no longer fails it and any change TOPAS could see still does. Nothing in the
  package changed. Next: the lead may dispatch the nightly on this branch
  (`nightly.yml` has a `workflow_dispatch` trigger, so `gh workflow run
  nightly.yml --ref fix-nightly-windows-topas-tof` works); it was not
  dispatched here.
  - *Done*: `_inp_mismatch` and `INP_REL_TOL` in
    `tests/test_tof_topas_synthetic.py`; a new test plants Windows'
    sin(45°) = 0.7071067811865476 on any platform (the writer then writes
    windows-latest's digits, and the input agrees) and a 1e-12 move of a scale
    (fails); the fixture README says why. The true sine of
    `math.radians(45.0)` is 0.70710678118654750275 (60-digit Taylor sum), so
    macOS/Linux sit 0.37 ulp from it and Windows 0.63 ulp.
  - *Review* (`/code-review high --fix`): no correctness bug. Applied:
    `zip(strict=True)` on the number lists, since a literal `#` in a future
    `.inp` would read as a placeholder; the Chosen tag on `INP_REL_TOL`;
    "~600 ulp at these two scales" (was ~450, which used a 2⁻⁵² ulp); the
    Priority wording. Declined: an `abs_tol` for a number whose true value is
    zero, since no such number is written today.
  - *Measured* (`.venv` `[dev]`, macOS arm64, on `main` c6560a076 merged in):
    fast selection 16661 passed, 480 skipped, 31 xfailed; this branch adds
    one test (0.04 s, junit). `tests/test_tof_topas_synthetic.py` 9 passed.
    CI's lint steps clean (Vale: 0 errors). Reader output unchanged.
  - *Siblings, not changed*: no other test compares a vendored file across
    platforms with a transcendental upstream.
    `test_d1b_co3o4_quench.py`'s byte comparison is byte operations only;
    `test_magcif.py`, `test_topas_p1_ties.py` and `test_projects_topas.py`
    (~line 4857) compare two writes from one process. Two hold a writer's
    `repr` of a libm result as a 16-17 digit string and are green on Windows
    today: `test_projects_topas.py::test_the_written_width_lines_are_the_ones_topas_ran`
    (the Stephens Λ through the reciprocal metric) and `test_gsas_prm.py`'s
    `GSAS_PRM_VALUE_NARROWED` message (through `math.log(2)`). If either goes
    red on a platform, the fix is the same comparator.
  - *Generality*: no heuristic added and `_audit.py` untouched, so no judge.
- **2026-12-03** — created. No open WP owns this. The fixture came in with
  PR #1548, the bank fit (commit f52f5174e), whose record is WP-1927's
  2026-12-01 entry, and WP-1927 is closed. WP-2328 holds that PR's review
  follow-ups, but it is P2 and its items are with the contributor, while this
  is a red check on `main` that lands alone, so it is filed apart.
