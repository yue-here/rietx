# WP-1522 — the GUI says what reading the project repaired

Milestone: unscheduled · Status: ✅ 2026-12-12 — both Report tabs list what reading the project repaired, and /next's status bar counts it before a fit; server half #1616, GUI half #2194
Track: Render what the fit already knows
Depends on: — (1321 landed the history channel this shows)

## Goal

Opening a project in `rietx gui` shows what the readers repaired or assumed on
that open — the pattern reader's `Project.data_diagnostics` and the history
reader's `Project.history_diagnostics` — where a person sees it before the next
fit, so a repair that changes how that fit moves is never invisible there.

## Context

Filed from WP-1321's review (2026-09-29). Both lists are built by
`Project.open` and held in memory only (a deterministic function of the files
and the release, so storing them would be a second authority; `project.py`'s
comments). The GUI server's `project_open` (`src/rietx/gui/session.py`)
discards both, so:

- `DECLARED_RANGE_RESTORED` (warning): a parameter a release before 0.35
  left unbounded gets its declared range and transform back on open, and a
  phase scale passed as a bare `Parameter` now refines under softplus from
  zero. The next fit walks a different path and nothing on screen says why.
- `DECLARED_RANGE_NOT_RESTORED` (warning): a parameter left unbounded because
  a stored value lies outside its declared range. The person should give it a
  range before fitting, and cannot learn that it needs one.
- `HISTORY_EARLIER_TREE_SKIPPED` (warning, WP-2031): a `history.jsonl` a
  release before 1.11 doubled loads its last tree and skips each earlier one.
  The GUI then resumes from the last run, and nothing on screen says the file
  holds another.
- The pattern reader's own repairs (`PATTERN_SCAN_REVERSED`,
  `PATTERN_ROWS_DROPPED`, `PATTERN_INTENSITY_SCALED`, …) have never reached
  the GUI either.

Root CLAUDE.md's rule is that a reader may repair a file only where it can say
that it did. The readers do say it, on their channel; this WP carries the
saying to the one surface that opens projects for people. `gui/CLAUDE.md`
holds the server contract and the panel rules; read it first.

## Non-goals

- New repairs, or changing what either reader reports.
- Persisting the lists in `project.json` (the reason above).

## Tasks

- [x] The route that opens a project carries both lists, as `Diagnostic`
      dumps, and `test_gui_manual.py`'s route partition is kept whole.
      (2026-11-16: on `project_doc`, so `GET /api/project` after a reload
      says it too; no route added, so the partition is unchanged.)
- [x] A panel or the existing diagnostics surface shows them on open,
      warning level first, with the code, the message and the `where`.
      (2026-12-12: the existing surface, the Report tab, on both pages: a
      "Diagnostics on open" section above the fit's own diagnostics, shown
      with or without a fit. At `/next` the status bar's findings count adds
      the read's errors and warnings, so it shows on open. `lib/report.ts`'s
      `readDiagnostics` and `countFindings`.)
- [x] Tests: a project whose log predates schema 0.35 (the aging helper in
      `tests/test_project.py`) opens in the server with both codes reported.
      (`test_open_says_what_the_readers_repaired`: a reversed scan plus a log
      aged to 0.16, `DECLARED_RANGE_RESTORED` and `_NOT_RESTORED`.)
- [x] Manual: `using/gui-guide.md` (or the chapter the panel belongs to).
      (2026-11-16: the route half is in `reference/gui-power.md`'s project
      row; the panel's chapter goes with the panel. 2026-12-12: a paragraph
      in `reference/gui-guide.md` § Report, true of both pages' Report tab.)
- [x] Skill: none expected (an agent reads the lists off `Project`), say so.
      (2026-11-16: none; the change is a GUI wire field, no agent verb.)

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_server.py tests/test_gui_manual.py
npm --prefix gui test && npm --prefix gui run check
.venv/bin/python -m ruff check src tests examples
```

## References

- WP-1321 — the history and instrument-profile readers' repair, and the
  review finding this is filed from.
- Issue #204 and #209 — the defect the repair answers.

## Handover log

- **2026-12-12** — Opening a project in `rietx gui` now shows what reading it
  repaired or assumed. Both pages' Report tabs open with a "Diagnostics on
  open" section above the fit's own diagnostics, there before any fit. At
  `/next` the status bar's findings count includes the read's errors and
  warnings, so an old log whose parameter ranges were restored opens reading
  "2 findings" instead of nothing. The rows fold exactly as the fit's rows do.
  Yue ruled the two visual questions on 2026-12-12 with "your lean". Two
  ghostshift runners did the work: the first filled its context and paused,
  and the second finished it. PR #2194.
  - *Ruled 2026-12-12* (Yue, in the shift lead's session, "your lean"): Q1,
    the status bar counts the read's errors and warnings before any fit
    (option A, built). Q2, the section is named "Diagnostics on open" and sits
    at the top of the Report tab, above "Fit diagnostics". The review page
    `docs/wp/1522-screenshots/README.md` records both, with re-shot pictures of
    what was built.
  - *Done:* `lib/report.ts` gains `readDiagnostics` (both read lists, errors
    first, minus any note the fit's own list already holds) and
    `countFindings`. `next/Report.svelte` and `panels/Report.svelte` draw the
    section. `next/Frame.svelte` adds the read's findings to the status bar
    count. `project_doc` stamps `full` and `warning_under` on both read lists
    through `diagnostic_view`, the filter the result's rows use
    (`session._view_fields`, shared with the report route). Manual:
    `reference/gui-guide.md` § Report, one paragraph for both sections.
  - *Settled by Claude* (a blind decision-check reviewed C1-C6 in the first
    runner's session; C6 went to Yue and is ruled above):
    C1, both pages get the section, under the WP's goal ("`rietx gui`", which
    serves both); the alternative was `/next` alone.
    C2, the Report tab is the surface, under the WP's task ("the existing
    diagnostics surface"); the alternative was a new panel.
    C3, read rows fold by the server's view, under the convention that every
    renderer calls `diagnostic_view` (ruling 2026-10-23, WP-2247 row 166); the
    alternative was every row open.
    C4, rows sort errors first in the fit list's order (`orderDiagnostics`),
    by convention.
    C5, info rows are listed and not counted, under the 2026-11-11 ruling that
    the count is errors and warnings.
    C7, a pattern-reader note the fit has carried into its own diagnostics
    (`refine._reader_diagnostics`) shows once, in the fit's list, after a fit.
    Found by `/code-review`: it was listed and counted twice. Grounds: one
    authority per fact. The alternative was to keep it in the read list and
    hide it from the fit's.
  - *Review:* `/code-review high --fix origin/main..HEAD` found two important
    defects and fixed both (commit "a reader note the fit carried is shown and
    counted once"): the double listing (C7), and on today's page a long read
    list pushing the fit's report out of the panel (the block now shrinks and
    scrolls). I verified the first claim against `refine._reader_diagnostics`.
    The layout fix changed no pixel of today's page with three rows.
  - *Measured* (Mac arm64, worktree `.venv` `[dev]` plus playwright 1.66,
    node v24.22.1, on the branch merged with `origin/main`): fast suite
    (`-m "not slow" -n auto`, through the shift's serialiser) 18048 passed,
    524 skipped, 31 xfailed, 0 failed, 10:42 beside other sessions; playwright
    puts the browser files in that selection. The first run, before the last
    two fixes, failed the page cap and the review page's heading; both now
    pass. vitest 1195 passed (77 files); svelte-check 520 files, 0 errors.
    Every `tests/*_browser.py` (13 files) with `test_gui_manual.py`,
    `test_gui_server.py` and `test_docs_consistency.py`, `-n 4`: 501 passed,
    1 skipped. ruff clean, `ruff format --check examples/tutorials` clean,
    Vale 0 errors (no warning on the changed lines). No Python test was added
    this session (`tests.added_test_times`: 0); the vitest cases grew by one.
  - *Gotchas:* `reference/gui-guide.md` sat at 49 999 of the manual's 50 000-
    character page cap on main. To fit, the Report section's two diagnostics
    paragraphs became one, and the Python names moved out (they are in
    `reference/gui-power.md`'s project row). The page is still within a few
    dozen characters of the cap, so the next addition to it splits the page.
    A ruled review page opens with `## No open question`, or
    `test_docs_consistency.py` fails it.
  - *Reader output:* `python -m tests.reader_output` exit 0, unchanged. No
    field added to a result or report type.
  - *Generality:* no row, threshold, default or automatic action added; the
    judge was not dispatched.
  - *Skill:* none. An agent reads the lists off `Project`.
  - *Next:* none. The WP is closed.
- **2026-11-16** — The GUI server now hands over what reading a project
  repaired: a reversed scan, a declared range restored to an old log, or one
  left off because a stored value lies outside it now reaches the browser
  with every open and every reload, where before it stopped in memory on the
  server. Nothing on screen shows it yet: the panel is the frontend's, and
  the frontend is being rebuilt under the maintainer's claims on WPs 2202 and
  2216, so this session (a ghostshift runner) touched no `gui/src`. Server
  half in PR #1616.
  - *Premise checked* against `origin/main` `bc77a934e`: `project_open` and
    `project_doc` dropped both lists, as filed.
  - *Done:* `project_doc` carries `data_diagnostics` and
    `history_diagnostics` as `Diagnostic` dumps in the readers' order (the
    ordering, warning first, is the panel's job). On the document rather
    than on the open route's answer alone, so `GET /api/project` after a
    reload says the same; create, rename and move return it too (rename and
    move keep the same `Project`, so the lists carry over). No route added,
    so `test_gui_manual.py`'s partition is untouched. The project row of
    `docs/docs/reference/gui-power.md` names both fields.
  - *Test:* `test_open_says_what_the_readers_repaired` opens a clean project
    (both lists empty), then a reversed-scan copy whose log is aged to schema
    0.16 with a bare phase scale and an occupancy of -2.0: one
    `PATTERN_SCAN_REVERSED`, `DECLARED_RANGE_RESTORED` on `phases.0.scale`,
    `DECLARED_RANGE_NOT_RESTORED` on `phases.0.atoms.1.occ`. Aged to 0.34
    the occupancy is a choice and is not reported (`Atom` inherited at 0.17),
    so 0.16 is what puts both codes in one log. Made to fail once by emptying
    the history list (`assert set() == …`).
  - *Measured* (Mac arm64, worktree `.venv` `[dev]`): `test_gui_server.py`
    188 passed, `test_gui_manual.py` 10 passed, `test_audit_table.py` 23
    passed, serial; ruff clean. Workstation canary (5 files, `-n 4`): 284 passed.
    Fast suite (`-m "not slow" -n 4`, Mac arm64, `[dev]`, on c8af8de5f;
    the workstation run lost it twice to memory pressure from other
    sessions' suites, so it ran on the Mac): 14687 passed, 432 skipped,
    32 xfailed, 0 failed, 15:54 beside other sessions. The added test costs
    0.10 s (`tests.added_test_times`), +1 over the fast selection.
  - *Review:* a read-only review agent found nothing (callers of
    `project_doc`, non-finite `value` through the server's JSON writer, no
    key-set assertion on the document in tests or `gui/src`).
  - *Reader output:* `python -m tests.reader_output` exit 0, unchanged.
  - *Generality:* no row, threshold, default or action added; the judge was
    not dispatched.
  - *Next:* the panel task and the manual chapter, in the rebuilt frontend
    once WPs 2202/2216 land: read `data_diagnostics` and
    `history_diagnostics` off the project document on open, warning first,
    with code, message and `where`, then the chapter that panel belongs to.
- **2026-09-29** — filed from WP-1321's review; no code touched.
