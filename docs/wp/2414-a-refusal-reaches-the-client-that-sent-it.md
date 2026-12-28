# WP-2414 — a refusal reaches the client that sent it

Milestone: unscheduled · Status: ✅ 2026-12-22 — the three local servers close in stages, so a refusal is read; PR #2472
Track: What fires, and what stays silent
Depends on: —

## Goal

A client of `rietx gui`, `rietx watch` or `rietx compare` reads the answer the server wrote, whether
or not the server read the request's body first. A client that leaves early prints nothing in the
terminal.

## Context

**Source.** `tests/test_gui_watching.py::test_every_route_that_writes_is_refused_and_the_rest_write_nothing`
fails on plain `main` on the Windows desktop, alone, with WinError 10053 (a review of other PRs,
2026-12-22). WP-2385 and WP-2397 each met one such failure and read it as load.

**The defect.** Some requests are answered before their body is read: a path with no route, a page on
another site, a route only the person may use, a route `rietx gui --watch` refuses, a method no
server has, an upload over `MAX_UPLOAD_BYTES`. The socket was then closed with the body unread or
still on its way. (`rietx watch` reads up to 64 KiB first, so only a larger body or an unsupported
method met it there.) TCP answers unread bytes with a reset, and on Windows a reset throws away the
answer the client has not read yet.

**Practice.** RFC 9112 § 9.6 describes it: close the write side, read until the client closes, then
close. nginx calls it a lingering close, on by default, with 5 s without a byte and 30 s in all
(`lingering_timeout`, `lingering_time`; docs read 2026-12-22). nginx waits only where it judges more data
may come; rietx waits after any request that declared a body, so no route has to say what it read. Python's `http.server` does only the
first half.

**The seam.** `src/rietx/_http.py`, a mixin the three handlers share. A test finds every
`HTTPRequestHandler` subclass in the package and fails on one without it.

## Non-goals

The seed-16 collinearity test on Windows, which is WP-2385's task and Mike's call. This WP's
measurement of it is in WP-1419's `### Inherited`.

## Tasks

- [x] The cause measured on unchanged `main`, by a socket client and in chromium
- [x] `LingeringClose` in the three servers
- [x] A client that left is passed over on Windows as on POSIX
- [x] Tests (`tests/test_http_close.py`) — no refinement is touched, so no PNG
- [x] Skill: none — `attach()`'s refusals now arrive with the words the skill already describes

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_http_close.py tests/test_gui_watching.py
```

Both pass on Windows, and the first fails there with the mixin taken out.

## References

- RFC 9112 (2022), *HTTP/1.1*, § 9.6 Tear-down.
- nginx, `ngx_http_core_module`: `lingering_close`, `lingering_time`, `lingering_timeout`.

## Handover log

### 2026-12-22 (2nd session) — the servers close in stages

When one of the three local servers refuses a request, the person or script that sent it now reads why.
Before, on Windows, the refusal could be lost on the way: uploading a file over the 64 MB limit showed
"Failed to fetch" every time, and a refused script was told the window did not answer. Two earlier
sessions had put a test that failed this way down to a loaded machine; it was a defect. A second Windows failure, in the
distortion-mode tests, turned out to be rounding, and what to do about it is Mike's to decide. A
ghostshift runner did this. PR: #2472. Next: review and merge. This WP closes here. The question on seed 16 goes to Mike on #1075 once the maintainer approves the post.

- *Measured* (Windows 11, Python 3.12.16, `[dev]`), before and after:

  | Client | Unchanged `main` | This branch |
  |---|---|---|
  | socket, body sent 10 ms after the header, five kinds of refusal × three sizes | 60 of 60 lost, each | 0 of 60, each |
  | the same, body sent at once, 1 MB | 27 to 54 of 60 lost | 0 of 60 |
  | socket, 64 MB + 10 B upload | 5 of 5 lost | 5 of 5 read the 413 |
  | a route that reads its body (the control) | 0 of 60 lost | 0 of 60 |
  | chromium `fetch`, 1 MB to a missing route | 7 of 20 "Failed to fetch" | 0 of 20 |
  | chromium `fetch`, 64 MB + 10 B upload | 2 of 2 "Failed to fetch" | 2 of 2 read the 413 |
  | a client that left before its answer | 10 of 10 print a traceback | 0 of 10 |
  | the reported test, alone | 2 of 3 failed | 6 of 6 passed |

  The wait adds nothing a client sees: chromium's time per small refused request was 1.8 ms before and 1.5 ms after.
- *Fail on purpose*: with the mixin's two methods disabled, 9 of the 11 new tests fail on Windows (the
  other two are the source scan and the quiet client). Not run on Linux or macOS.
- *Tests.* The fast selection, through the suite lock, on `main` at `07cca8ee6` merged in: 19303 passed, 940 skipped, 31
  xfailed, 0 failed, 14:21 at `-n auto`. The 940 count 343 browser rows, which found no browser. They ran apart, with playwright 1.66.1
  (`tests/*_browser.py`, `-n 8`): 10 failed, 336 passed, 10 skipped (Firefox). Nine of the ten fail the same way, run
  alone, on an unchanged `main` snapshot and here. The tenth,
  `test_gui_layout_browser.py::test_an_atoms_name_is_typed_in_its_row_and_its_uij_folds`, measures ink and passes
  alone on both. This branch adds 11 cases; no count was taken on the base. The full selection did not run: no
  measured number moves.
  The 4 added tests (11 cases) cost 3.17 s in that run, all in `tests/test_http_close.py`: 2.62 s is the eight refusals,
  which each sleep three times 0.1 s so the server has answered before the body goes.
- *The nine red browser tests on Windows.* WP-2385 § Found by the browser tests holds three (the watch list's
  floor, the noisy band's ink, the recovery write a closing tab never sends). Six are recorded nowhere else:
  `test_gui_in_use_browser.py::test_take_over_and_take_back` (two sizes) and `::test_a_fit_in_a_script_offers_no_take_over`
  expect the wording of the platforms that can tell whether a writer is alive, where Windows says it cannot
  (WP-2397); `test_gui_bottom_panel_browser.py::test_words_controls_and_icons_line_up_in_every_bar[compact]`
  and `test_gui_agent_browser.py::test_the_tabs_words_keep_one_baseline_in_every_row[compact]` measure
  baselines; `test_gui_undo_browser.py::test_undo_takes_a_run_made_in_the_page_back_in_one_step` saw its run make
  no history step, cause not looked for. WP-2378's `### Inherited` now names all six, with the two polling tests below.
- *Siblings.* WP-2397's `test_gui_agent_modes.py::test_a_script_is_refused_the_persons_routes_and_a_page_is_not`
  met the same error once, on a person-only route; the same fix covers it. Every handler in the package has the mixin, held by a test.
- *Seed 16* (WP-2385's task): measured, nothing in the test changed. The numbers and three options are in
  WP-1419's `### Inherited`. WP-2385's file was not edited, because PR #2447 is open on it.
- *Not this cause, left alone.* Two watching tests fail now and then on Windows because they poll another
  process and miss a step that ends between two looks:
  `test_gui_watching_series.py::test_the_stage_counted_and_the_stage_drawn_are_each_named` (under load) and
  `test_gui_watching.py::test_the_window_follows_each_stage_of_another_process_and_adds_nothing` (alone,
  1 of 8 runs on unchanged `main` and 1 of 4 here). Neither opens a connection.
- *Review* (`/code-review high --fix`): one finding, fixed. The client-left test slept where it could wait
  on an event.
- *Settled by Claude* under design rule 5 (*Practice*) and the rule that a defect's siblings are fixed with
  it; a blind `decision-check` agent agreed on each. It had seen two names from the branch by accident,
  so it was not fully blind on (1) and (3). (1) Wait after any request that declared a body, over
  tracking what each route read, or reading the whole body before refusing it. (2) nginx's limits, over
  shorter ones of ours. (3) The traceback fix in this WP, for all three servers. (4) Seed 16 recorded for
  Mike, over a wider band now.
- *Generality* (`generality-review`): all three items hold: `_http.py` in `NOT_WALKED`, the two limits, and the
  always-on wait. It asked for the counts above and the sentence on nginx's rule, both added, and noted
  that no test covers the 30 s total.
- *A reader's output* is unchanged (`tests.reader_output` exit 0).

- **2026-12-22** — Filed and claimed. No open WP owned the servers' close: WP-2385 owns this machine's
  workflow, and its file is in PR #2447.
