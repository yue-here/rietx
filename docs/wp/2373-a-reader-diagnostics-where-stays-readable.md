# WP-2373 — A reader diagnostic's `where` is as long as a reader can use

Milestone: unscheduled · Status: ✅ 2026-12-15 — option B: `where` names the three runs or lines its message names, in all five builders (PR #2265)
Track: What fires, and what stays silent
Depends on: — (2337 soft: it rewrites the messages of two of the same builders)

## Goal

The four reader builders that name points by runs (`PATTERN_INTENSITY_NOT_COUNTS`,
`PATTERN_SIGMA_NONPOSITIVE`, `PATTERN_ROWS_DROPPED` and the two `line N` lists in
`io/formats/xy.py`) hand back a `where` whose length a reader can use, chosen once for all
four. A printed result stays readable on any file.

## Context

**The report** (issue #2241, from the review of PR #1659). Each builder names the first
three runs in the message and counts the rest, but `where` lists every run as a `lo-hi` span.
`_point_runs` (`io/formats/base.py`) builds the spans for three of them; `io/readers.py`
formats them for the σ ≤ 0 and not-counts codes, and `xy.py` lists `line N` for the rows it
skipped. Two things carry the full list further:

1. `PATTERN_INTENSITY_NOT_COUNTS` is in neither `refine._FIT_OWNED_READER_CODES` nor
   `_LOSSLESS_READER_CODES`, so `_reader_diagnostics` copies it onto every
   `RefinementResult` fitted on the file, and onto each pattern of a joint fit.
2. `Diagnostic.__str__` (`schemas/common.py`) prints `where` as one `at:` line, and
   `_display.diagnostic_lines` wraps only the prose, so the line prints whole in text and
   notebook views.

**Measured by the reporter** (main `bb88db734`; 2967 patterns that `read_pattern` opens among
the tracked fixtures and the public datasets held; then each 2θ pattern of at least 500 points
re-written as two columns with its 30th percentile subtracted and no σ):

| case | firings | `where` entries: median / p90 / max | over 1000 | one diagnostic: JSON bytes max, `str()` chars max |
|---|---|---|---|---|
| `PATTERN_SIGMA_NONPOSITIVE`, files as read | 1357 | 5 / 37 / 61 | 0 | 1 852 / 1 734 |
| `PATTERN_ROWS_DROPPED`, files as read | 4 | 1 / 2 / 2 | 0 | 402 / 345 |
| `PATTERN_INTENSITY_NOT_COUNTS`, files as read | 8 | 1 / 466 / 1540 | 1 | 25 191 / 23 593 |
| `PATTERN_INTENSITY_NOT_COUNTS`, background subtracted | 1538 | 84 / 207 / 12 814 | 33 | 204 096 / 191 223 |

**Reproduced 2026-12-15** at `619a3033d` (darwin/arm64, worktree venv `[dev]`) for the
table's maximum: `tests/data/11BM_LaB6_660a.fxye` read, its 30th percentile subtracted,
written as two columns and read back gives one `PATTERN_INTENSITY_NOT_COUNTS` with 12 814
`where` entries, `str()` 191 213 characters, JSON 204 086 bytes, message 261 characters.

**The options the issue sets out** (the call is the first task):

- **A. Keep it.** `where` stays complete; the cost is the table's last row, in every
  serialized result and every printed view.
- **B. `where` names what the message names**: the first three spans, the count staying in
  `value`, in all four builders together. The σ ≤ 0 and not-counts sets can be recomputed
  exactly from the `PatternData` (`sigma <= 0`; `0 < y < 1` or `y < 0`), and the help entry
  can say how. Dropped rows are gone from the pattern, but their lists run to two entries in
  every file held. The reporter recommends B: each code's next call is the same whatever the
  positions (`nonpositive_sigma='poisson'`, supplying σ, or re-exporting).
- **C. Keep `where` complete and cap the printed `at:` line** in `Diagnostic.__str__`. The
  printed views shorten for every code; the serialized result keeps its length.

What bears on the call: the 2026-10-23 ruling that attention is a cost and the 2026-11-21 one
that "too much information is as bad as not enough" (`docs/rulings.md` § Attention and what a
reader receives); Rule 5's *Convention*, that a convention found wrong is changed everywhere in
one change, which is why the four builders move together; and Rule 4's *new output* test,
that an agent can write its next call without a rerun. Under the 2026-11-22 ruling a change
to what a reader receives is settled in its PR with a blind check, and Yue reads the diff at
release. Option C changes every code's printed form, so its blind check covers every code that
can carry a long `where`, never these four alone.

**Siblings, not generalised.** Most `where=[… for …]` lists in `src/` name atoms, paths or
banks and are bounded by the model's size. `indexing/diagnostics.py` lists peaks by 2θ,
bounded by the peak count; not measured here. The four above are the ones whose length
scales with the number of points.

## Decision

**B, settled by Claude under the 2026-11-22 delegation** (`docs/rulings.md` § Delegations:
a change to what a reader receives is settled in its PR with a blind check). `where` names
the runs or lines its message names, `io.formats.base.NAMED_RUNS` = 3 of them, in all five
builders (three codes; the "four" above counted the xy reader's two lists as one). The
message still counts the rest, and `value` still counts every point or row.

Grounds, measured 2026-12-15 at `62476021f` (darwin/arm64, worktree venv `[dev]`):

- **Where the list travels.** The NIST SRM 660c lab pattern that `tests/reader_output.py`
  fits, with its 30th percentile subtracted and read back as two columns, gives 242 spans
  and a 4 213-character diagnostic. That note reaches `RefinementResult.diagnostics` and is
  most of the 4 829-character `str(result)`. History nodes carry no reader note. The
  consumers of `where`: `Diagnostic.__str__` prints it whole; the GUI's `Report.svelte`
  joins it whole, while `History.svelte` already shows three and "…";
  `sequential._code_counts` makes one `SeriesResult.code_counts` row per entry.
- **Why not C.** The one integration surface is `model_dump(mode="json")` (root CLAUDE.md),
  and a printed cap leaves about 204 kB in it per result, the GUI report and the series
  tally as they were. B bounds the list at its source, so every consumer is bounded at once.
- **Practice** (recall, not checked against the documentation this session). clang and
  rustc cap notes at the source and count the rest ("and N others"; clang
  `-ftemplate-backtrace-limit`). numpy's `threshold` and pytest's assertion truncation
  elide at print and keep the data. The two are split. The second suits a value the reader
  needs whole, and no next call here depends on a position: each code's suggestion is the
  same wherever the points lie.
- **Recovery.** The σ ≤ 0 and not-counts points are recomputed exactly from the
  `PatternData`, and the help entries now say how. A dropped row is gone from the pattern,
  so its help entry points to the file. The reporter's survey found at most two dropped-row
  entries in any file held.

**Blind check** (`decision-check` agent, given the evidence and options A-C without the
pick): **B, as a lean.** It added option D, `where` naming only the column at fault
(`intensity`, `sigma` or the axis), with the positions in the message alone. D wins on the
series tally: one row, "68 of 68", where B gives up to three rows per pattern. D also costs
a rebuilt test in `refine._reader_note_settled`, which tells the σ ≤ 0 forms apart by
`where == ["sigma"]`. Its crux, a judgement: is a reader code's `where` a locator (B) or a
tag naming a column (D)? B is the smaller change. B's weakness: three entries look
complete, and only the message says "and N more". The checker found no trigger that sends
the call to the maintainer. Both picks agree, so the call is settled.

**Settled for you** (for the PR): B over D. A reviewer could prefer D for the series tally.

## Non-goals

- What σ source the two `io/readers.py` messages name (WP-2337).
- The pdCIF half of the xy reader's skipped-line reporting (WP-1952).

## Tasks

- [x] Settle A, B or C, under the 2026-11-22 ruling, with the blind check on the evidence.
      B, § Decision.
- [x] Build it in the four builders (or `Diagnostic.__str__` for C), with the help entries of
      the four codes saying how to recover a position the list no longer carries.
      `_point_runs` returns the named entries; xy's two lists slice to `NAMED_RUNS`; audit row
      `NAMED_RUNS` at `invariant`.
- [x] Tests: a background-subtracted fixture of a few hundred points pins the `where` length
      (or the printed line's) for each code; `python -m tests.reader_output` diff in the PR.
      `test_readers_robust.py::test_a_long_where_names_what_the_message_names`, five builders.
- [x] Skill: none expected. The diagnostics and `help.py` are the package's own output
      (WP-1338). The review found one skill row saying `where` gave every run; it now says
      the first three.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_readers.py -n auto --dist loadgroup
.venv/bin/python -m tests.reader_output
```

## References

Issue #2241; the review of PR #1659 ("a question for both codes together").

## Handover log

- **2026-12-15** — closed, by a ghostshift runner. A printed or serialized result fitted on a
  background-subtracted file no longer carries thousands of 2θ spans. The three reader codes
  that name points by runs now list in `where` the same three runs their message names, and
  count the rest in the message. The call was B, settled under the 2026-11-22 delegation;
  the blind check agreed as a lean and offered one alternative a reviewer could prefer
  (§ Decision). The series tally still makes a row per span, which is now WP-2003's.
  - *Done*: `_point_runs` returns the named `where` entries and `NAMED_RUNS` (3) sets the
    count; the xy reader's two line lists slice to it. Help entries say how to recover the
    rest (and name flight time on a TOF pattern). The skill row and the manual's xy
    paragraph say "the first three". Release note `docs/releases/unreleased/2265.changed.md`.
  - *Measured* (worktree venv `[dev]`, darwin/arm64): 11-BM LaB6 660a, 30th percentile
    subtracted: `where` 12 814 → 3, `str()` 191 204 → 498 characters, JSON 204 077 → 560
    bytes. The 660c lab pattern treated the same way and fitted with `reader_output`'s plan:
    `str(result)` 4 829 → 1 112 characters. `python -m tests.reader_output`: exit 0,
    unchanged (the standard fit fires none of these codes). Fast selection: 18 350 passed, 564 skipped, 31 xfailed on this branch merged with main at `b4925b5aa` (worktree venv `[dev]`, darwin/arm64); one test added, 0.02 s locally.
  - *Generality*: the judge found the row `weak` at `invariant`, because `where` and the
    series tally change with the cap. Relabelled tier 1 under the cap clause, with both tests
    cited, which the judge said then holds. Author: accepted.
  - *Code review* (`/code-review high --fix`): five fixes, all taken. The stale skill row and
    manual sentence, the `Chosen` tag, the test now checks the message's span text in order,
    and flight time in two help entries.
  - *Not generalised*: lists of atoms, paths and banks are bounded by the model;
    `indexing/diagnostics.py` lists peaks, bounded by the peak count; the background screens'
    regions are a record, not a `where`. WP-2337 rewrites two of these messages; it now calls
    `_point_runs` for named entries, not spans.
  - *Forward*: WP-2003 `### Inherited`, the series tally keyed on a reader span.
  - **Lands through PR #2439** (2026-12-22, a ghostshift runner): #2265's head is merged into #2439's branch with five others, and merging #2439 merges it. The milestone paragraph moved from v1.14's record to v1.15's, since 1.14.0 shipped without this change.
  - Next: none here.

- **2026-12-15** — created, from the 2026-12-15 issue triage (issue #2241). Checked against
  the tree at `619a3033d`: `_point_runs`, the `io/readers.py` and `xy.py` builders,
  `_FIT_OWNED_READER_CODES` and `Diagnostic.__str__` are as the issue describes, and the
  12 814-span case reproduces (Context). No open WP owns it: WP-2337 rewrites two of these
  builders' messages for a different reason (which σ source they name) and WP-1952's open
  task is the pdCIF naming; the call spans all four builders, so it is filed once here.
