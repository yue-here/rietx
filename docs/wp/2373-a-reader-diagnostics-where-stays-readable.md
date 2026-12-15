# WP-2373 — A reader diagnostic's `where` is as long as a reader can use

Milestone: unscheduled · Status: 🔄 2026-12-15 — claimed by @yue-here (ghostshift runner)
Track: What fires, and what stays silent
Depends on: — (2337 soft: it rewrites the messages of two of the same builders)
Priority: P3 2026-12-15 — no fitted number moves; on a background-subtracted export one finding carries about 200 kB into every serialized result and a 191 000-character `at:` line into every printed view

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

## Non-goals

- What σ source the two `io/readers.py` messages name (WP-2337).
- The pdCIF half of the xy reader's skipped-line reporting (WP-1952).

## Tasks

- [ ] Settle A, B or C, under the 2026-11-22 ruling, with the blind check on the evidence.
- [ ] Build it in the four builders (or `Diagnostic.__str__` for C), with the help entries of
      the four codes saying how to recover a position the list no longer carries.
- [ ] Tests: a background-subtracted fixture of a few hundred points pins the `where` length
      (or the printed line's) for each code; `python -m tests.reader_output` diff in the PR.
- [ ] Skill: none expected. The diagnostics and `help.py` are the package's own output
      (WP-1338).

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_readers.py -n auto --dist loadgroup
.venv/bin/python -m tests.reader_output
```

## References

Issue #2241; the review of PR #1659 ("a question for both codes together").

## Handover log

- **2026-12-15** — created, from the 2026-12-15 issue triage (issue #2241). Checked against
  the tree at `619a3033d`: `_point_runs`, the `io/readers.py` and `xy.py` builders,
  `_FIT_OWNED_READER_CODES` and `Diagnostic.__str__` are as the issue describes, and the
  12 814-span case reproduces (Context). No open WP owns it: WP-2337 rewrites two of these
  builders' messages for a different reason (which σ source they name) and WP-1952's open
  task is the pdCIF naming; the call spans all four builders, so it is filed once here.
