# WP-2309 — FullProf's free-format pattern reads, and a misread names its cause

Milestone: unscheduled · Status: ✅ 2026-12-06 — every task merged in PR #2037; both open calls settled by Claude (a count mismatch is refused; σ = √y stays, and the derived-σ label is WP-2337's class fix)
Track: The formats a lab still has
Depends on: — (2304 soft: its routing carries a reader's notes into the fit)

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
- [x] Tests: `test_readers.py` cases for the format, (a) and (b); the fixture in
      `test_readers_robust.py`; `tests.reader_output` reviewed, since reader output changes.
- [x] Manual: the formats table in the readers reference page; `ATTRIBUTION.md` § Format
      specifications row. Also the `io/CLAUDE.md` § Per format row.
- [x] Skill: none expected. A refusal names its own cause, and the format list is generated.
      (a′)'s new code took its row in `references/diagnostics-reading.md`.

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

- **2026-12-06** — closed (ghostshift close-only runner, PR #XXXX). Nothing in the reader
  changes. The two calls the 2026-12-05 entry left for Yue were settled that evening by the
  shift lead, and a fresh Opus reviewer, given each call's evidence without the pick, chose
  the same. So FullProf's `Ins = 0` files read as PR #2037 merged them, and the σ label is
  carried by WP-2337 for every reader that computes σ.

  *Settled by Claude* (each could have gone the other way; checked blind on 2026-12-05):
  1. Question 1, a value count that disagrees with the count line: **refused**, as built.
     Settled by Claude under DESIGN-RULES Rule 1's last paragraph, which surfaces or refuses
     an input that leaves a choice open. A wrong step and another layout produce the same
     disagreement, and the reader cannot tell them apart. The alternative was to read the
     stated count and warn, as FullProf does. Measured on 12-05, that reads FullProf's own
     `Ins = 1` example and two `.spr` files as wrong patterns. The cost is one FullProf
     example, `rutana.dat`, which a user reads after editing its end angle.
  2. Question 2, a σ the reader computed reads as "σ from file": **kept as built** (option
     a). Settled by Claude under the standing rule to fix a defect's class: `uxd` and five
     other readers already return a computed σ under the same label, so one reader's
     exception would split the class. The class fix is WP-2337 (filed 2026-12-05, PR
     #2042). Its stored-format option, a flag on the pattern saying σ was derived, stays a
     call for Yue there. The alternative was σ `None` here (option b), which weights each
     file's final zero count at σ = 1 and lets one point dominate χ².

  *Gates.* `tests/test_docs_consistency.py` and the WP index, on this branch (counts in the
  PR). No code moved, so no suite ran.

  Next: none here. WP-2337 owns the label, and WP-2338 (PSI HRPT files) reads beside this
  reader.

- **2026-12-05** — the `Ins = 0` reader, and ruling (a′), land in PR #2037 (ghostshift runner).
  FullProf's free-format count files now read. The file from issue #1834 and both deposit
  files read with FullProf's own point counts, and so do eleven of FullProf 8.20's example
  files. A file whose value count disagrees with its count line is refused, naming both
  counts; that costs one FullProf example (`rutana.dat`). A wide text file whose first three
  columns read as a scan reads on, and now says that it took column 3 as σ and did not read
  the rest, as Yue ruled on 2026-12-01 ("warn and read for now"). Two calls wait for Yue,
  below.

  *Done.* Licence: the Mendeley deposit is CC BY 4.0; three files vendored with their rows in
  `tests/data/README.md`. The format's fact table (manual, FullProf 8.20 run as a black box,
  deposit files, reader) is `tests/data/README.md` § FullProf `Ins = 0` pattern files. The
  reader `io/formats/fullprof_ins0.py`, registered directly above `xy`. (a′):
  `PATTERN_COLUMNS_IGNORED` (warning, `value` = row width), with help, audit, silence-pair and
  skill rows. Manual row and format note, `ATTRIBUTION.md` row, `io/CLAUDE.md` row.
  `_MIN_POINTS` audited (the module joins `_audit.WALKED`).

  *Measured.* Corpus sweep, 1274 files (tests/data, examples, docs, src/rietx/data,
  ~/rietx-local-data, rietx-bench/data, FullProf 8.20's Examples): 20 change reader. 14 now
  read (the 3 fixtures, 11 FullProf examples); 6 are refused, each refused before as well
  (`rutana.dat`, `rutana_tch.pcr`, `lamn_san.spr`, `lamn_pm.spr`, `napht-5k.hkl`,
  `sr-ox.dat`). No file that read before changes. FullProf 8.20 weights this format
  `var = y` (R_exp halves at 4× counts) and gives a count of 0 or below no weight.
  `tests.reader_output`: exit 0, unchanged (the LaB6 fit reads an `.xye`). Fast suite:
  16883 passed, 480 skipped, 31 xfailed, 1 failed, on main merged in (54581b62d), arm64 `[dev]` venv, macOS, 9 min 25 s. The failure was this branch's own: a docstring cited `imports/G2pwd_FP.py`, which `test_code_references.py` cannot resolve; reworded, and that file then passes. The 10 added tests cost 0.08 s together (one local run)..

  *Review.* The generality judge (sections below, unedited) found that my first take on
  WinPLOTR's "Sigmas will not be rigourously right" line, withholding σ, fitted MAB_200K's
  final zero count at full weight against ~15 000-count neighbours. Reverted: σ stays √y, as
  FullProf and GSAS-II weight it, and the line is reported (`PATTERN_INTENSITY_SCALED`). It
  also found the sniff's step gate (rtol 1e-6) let a column printed to four places through;
  the gate now works at the printed precision. `/code-review high --fix` fixed four: a sniff
  crash on a row opening with `nan` or an overflowing count line, repeated low counts taken
  for an abscissa, a refused wide read still reporting columns read, and stale audit line
  references. Declined, each a design call recorded here: a jittery-x two-column file under
  a three-number header line is now refused (none in the corpus); a file of exactly three
  counts a line falls to `xy`; commas in the count line are not sniffed; a trailing Ctrl-Z is
  refused; no `axis=` option for a flight-time `Ins = 0` file.

  *Settled by Claude* (each could have gone the other way):
  1. σ = √y returned explicitly, so a count ≤ 0 leaves the fit as in FullProf, under
     practice (FullProf 8.20 measured, GSAS-II `G2pwd_FP.py`). Alternative: σ `None`.
     Consequence is question 2 below.
  2. WinPLOTR's sigma line reported, σ kept, under practice (both programs ignore it).
     Alternative: withhold σ (tried; the zero count then dominates χ²).
  3. Format name `fullprof_ins0`, FullProf's own term, under Rule 5 (the field's term).
  4. Registry position directly above `xy`, under io/CLAUDE.md (dispatch order is behaviour;
     the loosest sniff bar `xy`'s).
  5. `WAVE (A):` not recorded as a wavelength, under measurement (1.5406 Å written into
     files measured at 2.436 Å).
  6. The sniff ignores commas, under io/CLAUDE.md § decimal commas (a `10,5` file reaches
     `xy`, which refuses it by name).
  7. The code name `PATTERN_COLUMNS_IGNORED`, after its sibling `PATTERN_ROWS_DROPPED`. It is
     a diagnostic code, not the GUI, top-level API or a preset.
  8. `MAB_100K.dat` vendored as well, for the bare-LF case.

  *Question for Yue 1: a value count that disagrees with the count line.* Trigger: a new
  ambiguous-input case on a reader (docs/rulings.md). The count line states the 2θ range and
  step; the file then lists the counts. FullProf reads the count line's number of values and
  ignores any extra; GSAS-II reads until 2θ reaches the end angle. The reader refuses any
  disagreement and names both numbers. Options: (1) refuse, as now: FullProf's own
  `rutana.dat` (7901 stated, 8001 held) is refused, and the user edits the end angle;
  (2) read the stated number and warn: measured, this reads FullProf's `Ins = 1` example
  and two `.spr` files as garbage patterns, since nothing in the file says it is `Ins = 0`.
  Too few values are refused either way, as FullProf refuses them. Lean: refuse, a clear
  call, because a wrong step and another layout produce the same disagreement and a silent
  misread costs more than one edit.

  *Question for Yue 2: a σ the reader computed reads as "σ from file".* Trigger: it reads
  into the rule "`weighted` is `DataRef.has_sigma` (σ measured, not σ present)" a case the
  text does not cover. The reader returns σ = √y so that a count of zero drops out of the fit,
  as FullProf does; seven of the deposit's nine files end in a 0. So `has_sigma` is true and
  the GUI says "σ from file", and read_pattern's not-counts check (which looks only at a file
  with no σ) is skipped. Options: (a) keep as is; (b) σ `None`, so the GUI is right and a zero
  count is fitted at σ = 1, one point dominating χ²; (c) a flag on the pattern saying σ was
  derived, read by `has_sigma` and the not-counts check, which also covers `uxd`'s σ from cps
  (a stored-format change, a WP of its own). Lean: (a) now and (c) as a follow-up WP.

  *Generality.* The judge's verdicts, summarised by item (no `fails`), with the author's answer
  after each that is not *holds*.

  1. `PATTERN_COLUMNS_IGNORED` (code): **holds**. It reports an action the maintainer ruled on
     and names the program that disagrees (GSAS-II 5.8.4 `G2pwd_xye.py:107-117` refuses a row
     of other than 2 or 3 values; `docs/practice.md:712` says GSAS-II "ignores columns past the
     third", which describes its reader function, not its file check, so practice.md is
     incomplete). Caveat: an esd grows with y and a weight 1/y shrinks, so the data could
     partly test column 3; no test reads PowderLine's `fit_profile.txt`.
  2. `PATTERN_COLUMNS_IGNORED.suggestion`: **holds**. Minor: it names only a re-export;
     σ = 1/√w and dropping σ are cheaper routes left unnamed.
  3. `PATTERN_INTENSITY_SCALED`, the seventh site: **weak**. Withholding σ gave MAB_200K's
     final zero count σ = 1, about 2×10⁸ of χ² against ~900 from the rest, with no warning;
     FullProf and GSAS-II both weight the format 1/y and ignore the line.
     *Author:* agreed and reverted; σ stays √y and the line is reported only.
  4. `PATTERN_INTENSITY_SCALED.suggestion` (6 → 7): **holds**. Minor: "the original file in
     counts" may not exist (the header names a summed, monitor-normalised `.xy`).
     *Author:* the suggestion now says "Read the original file if you have it".
  5. The sniff: **weak**. The 1e-6 step tolerance assumed full-precision printing (a column at
     0.0167113° printed to four places was claimed, then refused); the gates are tier 3; no
     corpus count of files taken from `xy`.
     *Author:* the gate now works at the printed precision (tested); the sweep of 1274 files
     finds no file `xy` read before that this sniff now claims.
  6. Registry position above `xy`: **holds**.
  7. The count gate: **holds**. The departure from both programs is named; FullProf's flag
     page gives NPTS = (Tf−Ti)/step + 1, the same count as the `+ 1.5` truncation.
  8. σ = √y with zero weight at y ≤ 0: **weak**. The weights match FullProf and GSAS-II
     (TOPAS weights 1/max(Y, 1); whether TOPAS reads `Ins = 0` not checked), but the record
     says σ came from the file (`has_sigma`), and `PATTERN_INTENSITY_NOT_COUNTS` is skipped.
     *Author:* brought to Yue as question 2.
  9. WinPLOTR's line withholds σ: **weak**, the same site as 3. *Author:* reverted, as 3.
  10. `_MIN_POINTS = 4`: **holds** on the value; the module was not walked.
      *Author:* the module joins `_audit.WALKED` and the constant has a tier-1 row.

  Next: Yue's two answers. Then, if (c), file the derived-σ WP; if the count call reverses,
  the reader reads the stated count and warns.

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
