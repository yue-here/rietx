# WP-2309 — FullProf's free-format pattern reads, and a misread names its cause

Milestone: unscheduled · Status: 🔄 2026-12-05 — claimed by @yue-here (ghostshift runner): licence, spec table, the `Ins = 0` reader and (a′)
Track: The formats a lab still has
Depends on: — (2304 soft: its routing carries a reader's notes into the fit)
Priority: P3 2026-11-25 — a reader nobody else is waiting for; the reporter converts the file by hand, and the two refusals name the wrong cause rather than passing a wrong pattern

## Goal

`read_pattern` reads a FullProf `Ins = 0` pattern (WinPLOTR's "INSTRM_0"): `!` comment lines,
one line of 2θ start, step and end, then counts ten to a line. A file the readers cannot read
is refused with a message that names what was found, never a binary format list or a
concatenated-range story.

## Context

**The report (issue #1834, 2026-11-24, from Mike).** Two public NPD files in this format,
`NPD/200 K/MAB_200K.dat` and `NPD/1.6 K/MAB_1p6K.dat` in the Mendeley Data deposit
doi:10.17632/btb6s33sxp.1 (Potashnikov et al., *J. Magn. Magn. Mater.* 2019,
doi:10.1016/j.jmmm.2018.09.078), are refused, and the refusal names the wrong cause either
way. Three asks: (a) the xy format should not claim a block whose rows hold ten numbers; (b) a
NUL inside a `!` comment line of an otherwise text file is not "binary", so name the bytes and
the line; (c) whether this format is in scope as a reader.

**Reproduced at `21c574dc6`** on a synthetic file of the same layout (a `!` title, a
`! Initial format:` line, `10.000 0.050 29.950`, 400 counts ten to a line):

- With a NUL in the `! Initial format:` comment, which WinPLOTR leaves there:
  `ValueError: … is not a powder pattern this build can read (it looks binary). Supported:
  Bruker/Siemens DIFFRAC binary …`. The cause is `base.looks_binary` (`io/formats/base.py:758`):
  any NUL in the first 4 kB, unless behind a BOM.
- Without it, `xy` claims the file. Its column-count rule (`formats/xy.py`, `read_xy`'s
  docstring) takes the most common count as the file's, so the ten-number rows become the
  data and their first two numbers read as (2θ, y). `base.ascending` then refuses: "2θ does
  not run in one direction — it goes 1000° → 996° at point 0. Concatenating, sorting or
  separating such ranges are three different measurements …". No range was concatenated.

**Scope (c). Decided 2026-11-25** (settled by Claude under WP-1047's purpose, "read the files
labs actually have", and practice): in scope. GSAS-II 5.8.4 ships an importer for it,
`imports/G2pwd_FP.py`, "FullProf 1-10 column .dat powder data file", which skips `!`, `#`
and `'` comment lines and expects a start, step, stop card. FullProf is closed, so the format's
facts come from Rodríguez-Carvajal's manual (*An Introduction to the Program FullProf 2000*,
LLB, July 2001), the same source `ATTRIBUTION.md` already cites for `XYDATA` (`Ins = 10`), and
from the real files. `src/rietx/io/CLAUDE.md` § Adding a format is the procedure: a fixture
licence checked per file first (the Mendeley deposit's licence is not checked here), spec
facts into a table, one module, a `PATTERN_FORMATS` position argued above `xy`.

**Facts to settle against the manual and the files before writing the parser.** Whether the
count line can hold fewer than ten values at its end, and what a short last line means; whether
the format allows an esd block (the issue says counts and no esd, so σ is the Poisson fallback
and the reader says the values are counts); whether a temperature or a monitor sits in the
header; and the NUL. GSAS-II's validator treats a non-ASCII or NUL line as an error only past
the third line.

**The two refusals.** The new reader removes both symptoms for this format and neither for the
next one, so each refusal is fixed in its own right:
- (a) `xy` reading a row of more than three numbers as (x, y[, σ]) is reading a layout it does
  not know. Refuse, naming the column count found and the line.
- (b) `looks_binary`'s NUL test is the guard that keeps a Bruker binary from becoming a
  `UnicodeDecodeError` (its docstring). A NUL on a `!` line of a file whose other bytes decode
  as text is a different case. At the least the refusal names the byte offset and the line it
  sits on. Whether such a file reads on with the byte reported is § What a reader may repair's
  question: a report, not a contradiction, so reading on with a diagnostic is the likely answer.

**Sibling WPs.** WP-1952 (🔄) owns `read_xy`'s report of what it skipped. Item (a) touches the
same function, so whichever lands second rebases. WP-2304 (open PR #1842) routes a reader's
diagnostics into the fit, so a note this reader emits reaches `RefinementResult.diagnostics`
once that lands.

Tier of what this WP adds: physics and the format's own statement, tier 1; the refusals record
what was found. Two refusal wordings are rietx's own rules, tier 3 by the generality judge
(handover 2026-12-01): the "text apart from its NULs" test (a line break and no other control
byte) and the width refusal's gate (more than three numbers a row, a first column past 180°).
Both choose only which cause a refusal names. Every such file is refused either way.

## Non-goals

- `fullprof.magnetic_reading(model, 1)` raising `AttributeError: 'int' object has no
  attribute 'isy'` (the same issue's smaller report). **Decided 2026-11-25** (settled by Claude
  under Python practice): the signature types `phase` as `FullProfPhase`, and the package does
  not check argument types beyond its choice arguments (WP-2302 owns those).
- Other FullProf `Ins` values. `Ins = 10` (`XYDATA`) is read by `xy` already.

## Tasks

- [x] The fixture licence of the two Mendeley files, per file; vendor or record in
      `tests/data/README.md` per § Adding a format step 1. The deposit states CC BY 4.0 for
      every file. Three files are vendored byte for byte in `tests/data/fullprof_ins0/`
      (the two reported, plus `MAB_100K.dat`, whose header holds a bare LF).
- [x] The spec table: the manual's `Ins = 0` description against the two files.
      `tests/data/README.md` § FullProf `Ins = 0` pattern files, which also holds FullProf
      8.20's reading of 19 variants of one file.
- [x] `formats/fullprof_ins0.py` (or the name the table suggests), placed above `xy` with the
      reason; `capabilities()` and `READER_OPTIONS` follow by their meta-tests. Directly above
      `xy`: its sniff is the loosest of the readers' bar `xy`'s, so every stronger one answers
      first.
- [x] (a) `xy` refuses a block of more than three numbers a row, naming the count and the line,
      where the first column passes 180° and the read fails (`xy._too_wide`).
- [x] (a′) A file of more than three numbers a row whose first three columns *do* read as a scan
      reads on, with a diagnostic saying the extra columns were ignored and column 3 was taken
      as σ. Ruled 2026-12-01 (handover, *Ruling*): "warn and read for now". Landed as
      `PATTERN_COLUMNS_IGNORED` (`xy._columns_ignored`), a warning whose `value` is the row width.
- [x] (b) The NUL refusal names the offset and the line (`base.binary_note`, both terminal
      refusals: `identify_format` and `identify_project_format`).
- [x] (b′) Read on and report where the rest of the file is text, if the table supports it.
      The table supports it for this format alone: FullProf skips any header line, NULs and
      all, so the `Ins = 0` reader reads the NUL-bearing deposit files and says nothing of a
      header line, as of any comment. Every other format keeps (b)'s refusal.
- [ ] Tests: `test_readers.py` cases for the format, (a) and (b); the fixture in
      `test_readers_robust.py`; `tests.reader_output` reviewed, since reader output changes.
- [x] Manual: the formats table in the readers reference page; `ATTRIBUTION.md` § Format
      specifications row. Also the `io/CLAUDE.md` § Per format row.
- [ ] Skill: none expected. A refusal names its own cause, and the format list is generated.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_readers.py tests/test_readers_robust.py -q
.venv/bin/python -m tests.reader_output
.venv/bin/python -m ruff check src tests examples
```

Both deposit files read with the 2θ range their count line states, and the two synthetic
refusal cases name the column count and the NUL's line.

## References

- J. Rodríguez-Carvajal, *An Introduction to the Program FullProf 2000*, Laboratoire Léon
  Brillouin, version July 2001 (the `Ins` values).
- Potashnikov et al., *J. Magn. Magn. Mater.* (2019), doi:10.1016/j.jmmm.2018.09.078; data
  doi:10.17632/btb6s33sxp.1.
- GSAS-II 5.8.4, `GSASII/imports/G2pwd_FP.py` (practice; spec facts only).

## Handover log

- **2026-12-01, round 2** — the blind reader-output check of PR #1933 found five problems in
  the new refusals; this round fixes four of them in #1933 (ghostshift runner,
  MacBook-Air-c4aacd). A NUL past column 59 of a long line used to fall out of the quoted line;
  the quote now keeps the NUL in view. The caution that a run of NULs may mark a cut-off write
  used to fire on any two NULs; it now needs two side by side. The project door
  (`identify_project_format`) used to tell a text file with a NUL to delete it, though its
  sniffs read past a NUL and the same refusal came back after deleting it; that door now says
  nothing of such a NUL (`binary_note(..., nul_closes=False)`). Its UTF-16 note keeps the
  remedy and drops the sentence on what a NUL means. The `read_xy` docstring now names the
  width refusal. Successful reads are unchanged.

  *Measured* (arm64 `[dev]` venv, macOS, on `f9d9cd224` plus this round). Reader test files
  (`test_readers`, `test_readers_robust`, `test_projects_registry`, `test_d1b_co3o4_quench`):
  530 passed, 1 skipped, against 527 and 1 before this round: the 3 added tests, no new skip.
  Fast selection: 16197 passed, 468 skipped, 30 xfailed; the rise from 16154 also holds the
  tests `main` brought in through the update-branch merge. `tests.reader_output`: exit 0.
  ruff clean; Vale as CI runs it, 0 errors.

  *Open items* (from the same check, not in #1933):
  - A text file holding a NUL and another control byte, such as a DOS Ctrl-Z (`\x1a`) at the
    end of a small file, is still called binary, and only the NULs are named. Name the control
    byte, or treat a final `\x1a` as text.
  - In `xy._too_wide`'s gate, `hi = arr[:, 0].max()` runs before `finite_rows`, so an `inf`
    in column 1 alone sets the width verdict. Take the maximum over finite values. Also,
    `read_xy`'s own 180° check covers only a wide falling column; a rising wide column, or a
    narrow file past 180°, still returns from `read_xy` called directly and is refused only by
    `read_pattern`.

- **2026-12-01** — items (a) and (b) land in PR #1933 (ghostshift runner, MacBook-Air-c4aacd).
  A FullProf file of counts ten to a line is now refused for what it is. With WinPLOTR's stray
  NUL in a comment line, the refusal names the NUL's offset and line and no longer calls the
  file binary. Without the NUL, it says the rows hold ten numbers and the first column reaches
  1000°, where it used to tell the reader about concatenated ranges. Every file that read before
  still reads the same. Whether a wide file that does read should go on reading in silence is
  the open question below.

  *Done.* `base.binary_note` writes both terminal refusals' binary clause (`identify_format`,
  `identify_project_format`). It names the NUL count and the first offset, and where the head
  breaks into lines with no other control byte it shows the NUL's line instead of "it looks
  binary". Unmarked UTF-16 is named as such. A run of NULs adds a caution that the write may
  have been cut off. `xy._too_wide` replaces the refusal when the usual row holds more than three
  numbers, the axis is 2θ and the first column passes 180°: a failed order or schema check, or a
  falling first column that would be refused past 180° next. A rising wide column past 180°
  keeps `read_pattern`'s refusal and its `axis='tof'` and centidegree hints. Manual:
  `reference/pattern-files.md` and `reference/foreign-files.md`. WP-1952's Inherited carries the
  `read_xy` rebase note.

  *Measured.* (arm64 `[dev]` venv, macOS.) Corpus: tests/data, examples, docs, src/rietx/data and
  the local data root. `xy` claims 418 files whose usual row is wider than three numbers. The 106
  that read before give identical arrays and diagnostics after (compared run against run). 15 of
  the 312 refusals now name the width. The rest are text files with a first column inside
  0-180° and keep their own message. Of 30 files whose head holds a NUL, 29 keep "it looks
  binary". The other is `tests/data/gsas2_bt1_lamno3_50K.gsas`, a GSAS file with a NUL in its
  title, which its own reader claims first. Reader test files (`test_readers`,
  `test_readers_robust`, `test_projects_registry`, `test_d1b_co3o4_quench`): 527 passed, 1 skipped, against 518 and 1 before the branch: the 9 added cases (8 tests), no new skip.
  Fast selection, on the final tree: 16154 passed, 468 skipped, 30 xfailed; the added tests take 0.03 s together. `tests.reader_output`: exit 0, unchanged. The full suite did not
  run: only refusal text changed, and no measured number can move.

  *Review.* `/code-review high --fix` found seven problems and fixed five (commit 548cc5258):
  a stitched four-column 2θ scan was blamed on its width, a rising column past 180° lost its
  `axis='tof'` hint, unmarked UTF-16 was told to delete its NULs, lone-CR line ends were not
  counted, and the wording said the reader reads only two or three columns. It declined two:
  which wide files to refuse is (a′), and the exactly-4096-byte wording needs the file size.

  *Generality.* The judge (generality-review) returned: item 1, the text-apart-from-NULs test,
  **weak** (tier 3, not 1; one synthetic family; multi-NUL advice untested). Answer: tier line
  corrected; multi-NUL caution and test added (a11da73cd). Item 2, unmarked UTF-16, **holds**.
  Item 3, the width gate, **weak** (tier 3; direction decides between width and unit; the
  message claimed an unknown layout though wider files do read). Answer: tier line corrected;
  the message now offers counts-per-line or another unit and keeps the `axis='tof'` hint. Item 4,
  the 60-character quote cut, **holds**. Not done: the two deposit files were not run (licence
  unchecked, so not fetched).

  *Gotchas.* `read_xy` called directly on a wide file whose first column falls from above 180°
  used to return the reversed points, and now raises. Through `read_pattern` that file was
  already refused, so no front-door read changed.

  *Question for Yue, (a′).* A file whose rows hold more than three numbers is read by its first
  three columns, as 2θ, intensity and σ, with no word said. Two real files in the repository
  read that way today. The ILL D1B spreadsheet export `d1b_co3o4_quench/300q-1p5K_1.dat` reads
  correctly, and its test pins that. PowderLine's `fit_profile.txt` reads its third column, a
  weight (1/y), as σ, so its σ is wrong by about y^1.5. GSAS-II's xye importer refuses any row
  of other than two or three values. Rule 1 says a new case asks which form fits it. Options:
  refuse (the D1B export and its test change, and the user re-exports three columns); warn and
  read on (a diagnostic naming the width and the columns taken); or leave it silent. Lean:
  refuse, as GSAS-II does, since a third column that is not σ fits the wrong weights in silence.

  *Ruling (Yue, 2026-12-01), (a′):* "warn and read for now". The checklist item above carries
  it: read on, and add a diagnostic saying the extra columns were ignored and column 3 was taken
  as σ. It lands in a later PR, since it changes what a successful read returns.

  Next: (a′) as ruled, in a later PR. Then the fixture licence of the two deposit files, the spec table,
  and the reader, which decides (b′).

- **2026-11-25** — created, from the 2026-11-25 issue triage (issue #1834). Checked against the
  tree at `21c574dc6`: both refusals reproduced on a synthetic file of the layout; no reader in
  `PATTERN_FORMATS` claims the format. No open WP owns it: WP-1952 owns `read_xy`'s skip
  report and no new format; WP-2146 owns the ISIS iparm files; the formats track holds no
  FullProf pattern reader. Next: the fixture licence, then the spec table.
