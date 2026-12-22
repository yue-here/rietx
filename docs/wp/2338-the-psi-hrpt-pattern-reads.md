# WP-2338 — The PSI HRPT pattern reads: a counts block, then a σ block

Milestone: unscheduled · Status: 🔄 2026-12-08 — the reader landed (PR #2092) and Yue kept its three refusals; the real NAC8 file is still to read once
Track: The formats a lab still has
Depends on: — (2309 soft: its `fullprof_ins0` reader claims the same header shape and refuses these files today)
Priority: P3 2026-12-05 — a reader with one asker; the file is refused by name today, so no pattern is read wrong, and the workaround is a parser by hand

## Goal

`read_pattern` reads the `.dat` file PSI's HRPT diffractometer hands every user: a title line,
a `lambda=` line, one line of 2θ start, step, end and monitor, then n counts ten to a line,
then n σ values ten to a line, then `key=value` lines. It returns 2θ, counts and the file's σ,
and records the wavelength and temperature as metadata. A file whose numbers do not come to
exactly 2n is refused by name.

## Context

**The report (issue #2019, 2026-12-04, from Mike).** rietx 1.13.0 takes the count rows for 2θ
and raises "2θ does not run in one direction", which sends the user to their scan rather than
to the reader. The public file is the calibration standard on PSI's HRPT data-refinement page,
`hrpt_n_NAC8_rtsch_new_zero_xy_1p04_0p106_1p89_HI.dat` (NAC at 1.886 Å, 2022). The reporter's
layout, read off that file:

```
line 1   title             HRPT, <sample>, …, a4=3.550{2}_corr_last5deg
line 2   lambda=  1.88600, T= 298.998, dT=  0.121, Date='2022-05-03 11:32:46'
line 3   2θ_start step 2θ_end monitor, sample="…"      e.g. 3.550   0.050 164.500 12000000.
then     n counts, 10 per row          n = (2θ_end − 2θ_start)/step + 1 = 3220
then     n σ values, 10 per row
then     key=value metadata lines (Filelist=, Numor=, a4=, radcol='rc1', calibration=…)
```

Exactly 6440 numbers precede the first `key=value` line in that file. The FullProf PCR shipped
with it reads the file with `Ins = 8`.

**Checked at `e40199d9f`** on a synthetic file of that layout (3220 + 3220 values, written by
a scratch script, not vendored). Since WP-2309's `fullprof_ins0` reader landed (PR #2037), the
file is claimed by `fullprof_ins0` and refused with a message naming the cause. With the
trailing `key=value` lines it says line 648 "is not a row of numbers" and that a file in
another of FullProf's layouts "(Ins other than 0) is not read by this build". Without them it
says the count line gives 3220 points and the file holds 6440 values. Neither reads the
pattern wrong, and neither reads it.

**Design facts to settle before the parser** (`src/rietx/io/CLAUDE.md` § Adding a format is
the procedure):

- The fixture's licence, per file, first. PSI publishes the NAC8 file for download; whether it
  may be vendored is not checked here. If it may not, the test strategy changes, and what the
  real file established goes in `tests/data/README.md` anyway.
- The spec table. FullProf is closed, so the format's facts come from Rodríguez-Carvajal's
  manual (*An Introduction to the Program FullProf 2000*, LLB, July 2001), the source
  WP-2309 and `ATTRIBUTION.md` already cite for `Ins = 0` and `Ins = 10`, and from the real
  file. Confirm from the manual what `Ins = 8` names and whether its σ block is σ or a
  variance. GSAS-II 5.8.4 ships no importer for this layout (its `imports/G2pwd_*.py` list,
  checked 2026-12-05), so there is no second reader to compare against.
- What claims the file. A content test: line 2 starts `lambda=`, line 3 holds start, step and
  end giving an integer n, and exactly 2n numbers follow before the first `key=value` line.
  The reader sits above `fullprof_ins0` in `PATTERN_FORMATS`, since that reader claims the
  same start-step-end line and would refuse the file first.
- σ is the file's, so `DataRef.has_sigma` is true and no Poisson fallback is taken. Whether
  the σ block can be read as measured σ is a reader-output question for WP-2337's rule (a σ
  a reader computed says so), if the manual or the file says the beamline derived it.
- `lambda` and `T` are recorded in `PatternData.metadata`, "recorded, never used"
  (`io/CLAUDE.md` § Metadata). The format gives no wavelength esd and no instrument model, so
  the reader invents neither.
- The `fullprof_ins0` refusal's sentence on other `Ins` values may then name this reader.

**Shared fixture.** WP-2324 (#1913, a line shape the pseudo-Voigt cannot draw) uses the same
NAC file, so this reader lets that WP read its fixture directly.

**Reader output.** A new reader adds reader-output lines, which `/wp-handover` routes to the
maintainer's per-release reading (`python -m tests.reader_output`).

### Inherited

- **2026-12-20, from [2394](2394-the-hdf5-readers-follow-ups.md) (the NeXus reader's
  follow-ups): the HRPT reader records a wavelength and no `probe`.** The import
  wizard's `suggest_instrument` (`src/rietx/gui/imports.py`) declines to pre-fill an
  X-ray instrument only when `metadata["probe"] == "neutron"`, and pre-fills a
  Debye-Scherrer X-ray instrument at any other stated wavelength. `fullprof_ins8`
  records `wavelength` (`io/formats/fullprof_ins8.py`, the `pattern_data` call) and no
  `probe`, so an HRPT file, a neutron pattern, gets an X-ray pre-fill. WP-2394 fixed the
  same gap in the NeXus reader by reading `NXsource/probe`. Whether an `Ins = 8` file
  states its probe, or the format itself establishes neutrons, is this WP's to answer
  from the FullProf manual before recording one. Found by WP-2394's blind decision check.

## Non-goals

- Other FullProf `Ins` values, and PSI's other instruments, unless the manual shows one
  layout covers them and a real file of each is held.
- An instrument model or a wavelength esd from the file: the format carries neither.
- WP-2324's line-shape terms.

## Tasks

- [x] The fixture licence of the NAC8 file; vendor it or record what it established in
      `tests/data/README.md`.
- [x] The spec table from the FullProf manual and the file, in `tests/data/README.md`, and
      the `ATTRIBUTION.md` § Format specifications row.
- [x] The reader: one module under `io/formats/`, its `PATTERN_FORMATS` position argued above
      `fullprof_ins0`, the 2n count refused by name, `lambda` and `T` into metadata.
- [x] Tests: the real or synthetic fixture in `test_readers_robust.py`, a 2n-mismatch refusal,
      a file with and without the trailing `key=value` lines; obs plot of the read pattern to
      `tests/output/`.
- [x] Skill: none expected, since `read_pattern` dispatches on content and the refusal names
      the cause; say so or add the row.
- [x] The three ambiguous-input cases placed: Yue kept all three refusals (2026-12-08).
- [ ] Read the real NAC8 file once, from a session allowed to download it, and record its
      point count, range, first values and footer.

## Acceptance

The NAC8 file (or its synthetic stand-in, if it cannot be vendored) reads to 3220 points from
3.55° to 164.5° with the file's σ, and a file one value short is refused naming both counts.

```sh
.venv/bin/python -m pytest tests/test_readers.py tests/test_readers_robust.py -q
.venv/bin/python -m tests.reader_output
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #2019 (Mike, 2026-12-04).
- J. Rodríguez-Carvajal, *An Introduction to the Program FullProf 2000*, LLB, July 2001 (the
  `Ins` values).
- PSI HRPT data-refinement page: the NAC8 standard and its PCR.
- WP-2309 (`fullprof_ins0`), WP-2337 (a σ a reader computed), WP-2324 (the same fixture).

## Handover log

- **2026-12-08** — (ghostshift runner) Yue placed the three ambiguous-input cases; PR #2092.

  *Ruling.* Yue, 2026-12-08, on the three cases in the entry below: "Go with your lean". So
  all three stay refusals: one block of counts with no σ under a `lambda=` line, a value
  straddling an 8-character column boundary, and 2n values off the rows of ten with the σ
  block on a new line. He added that the `gsas` ESD reader's silent by-column read is later
  brought into line as a refusal. WP-2353 owns that change, filed from the same ruling, which
  `docs/rulings.md` § Names and stored files records. The open question is answered. Nothing
  in the code changed.

  *Next.* (a) The NAC8 read, as in the entry below. (b) WP-2324 reads its fixture with this
  reader. (c) WP-2353 matches the `gsas` ESD reader to this reader's column refusal.

- **2026-12-08** — `read_pattern` now reads the `.dat` file PSI's HRPT diffractometer
  writes (FullProf's `Ins = 8`): the counts, the file's own σ, and the wavelength and
  temperature as metadata. A user with HRPT data no longer needs a parser by hand, and
  WP-2324 can read its NAC fixture directly. The real NAC8 file was not read: PSI's terms
  allow non-commercial use only, so it is not vendored, and this unattended session did not
  download it. Every fact comes from the FullProf manual, PSI's page and `.pcr`, and the
  layout issue #2019 read off the file. Three refusals of ambiguous input wait on Yue's
  placement (below); each is a refusal now, the conservative form.

  *Done.* Licence checked and recorded (`tests/data/README.md` § PSI HRPT pattern files,
  with the spec table); `ATTRIBUTION.md` § Format specifications row; reader
  `io/formats/fullprof_ins8.py`, registered directly above `fullprof_ins0`; the
  `fullprof_ins0` refusal names it; manual `reference/pattern-files.md` table, order list
  and note; a clause on `io/CLAUDE.md`'s `fullprof_ins0` row (the file is at its byte budget, so two evidence clauses were cut to pay for it); `_audit.py` walks the module (two tier-1 format
  rows, `FIELD_CHARS` 8 and `FIELDS_PER_ROW` 10). Tests in `test_readers.py` (3220 points
  3.55-164.5° with σ, with and without the `key=value` footer; one value short or over
  refused naming both counts; fused full fields read by column; a row out of columns, a
  straddling token, a σ block run on from a short line refused; λ and T without commas; an
  xye file under a `lambda=` line stays `xy`; one block refused naming the Ins = 0 shape)
  and a synthetic arm plus a non-finite arm in `test_readers_robust.py`. Skill: none, since
  `read_pattern` dispatches on content and every refusal names its cause. Obs plot of the
  synthetic read: `tests/output/wp2338_fullprof_ins8_obs.png` (looked at: 3220 points,
  counts and σ distinct).

  *Review.* `/code-review high --fix` found three important and six minor issues and fixed
  eight of them in one commit: the sniff stole a three-column xye file under a `lambda=`
  line (now it needs line 4 to hold min(10, npts) values); a token straddling a column
  boundary read as two wrong numbers (now refused); line 2 without commas lost λ and T; a
  one-block file now names the Ins = 0 shape; a BOM in the title; message wording; the
  manual's `Ins = 10` mention. The ninth (walk the module in `_audit.py`) landed as its own
  commit. The blind decision check then picked "ignore everything after the data" for a
  row of numbers after the footer (FullProf's reading, and `xy`'s rule that a footer
  cannot be a lost point), over the author's refusal, because a numeric line in the real
  trailer would refuse the only real file. Adopted.

  *Settled by Claude* (checked blind by `decision-check`; settled by Claude under the grounds named): not vendoring NAC8 (root
  CLAUDE.md § Licensing); the name `fullprof_ins8` (PSI's own "format #8 for Fullprof" and
  the sibling `fullprof_ins0`, Rule 5); `T` as `temperature_k` (SINQ records kelvin, the
  file's 298.998 is its room-temperature run, and `xy` reads FullProf's `TEMP` the same
  way); ignoring the lines after the σ block (above).

  *For Yue* (docs/rulings.md, 2026-11-28: each new ambiguous-input case on a non-magnetic
  reader goes to him; answered 2026-12-08, all three stay refusals, entry above). Each is a
  refusal now, naming the line or the counts:
  (1) a `lambda=` file holding one block of counts and no σ: refuse, or read as Ins = 0 with
  σ = √y, or read with σ withheld and `PATTERN_INTENSITY_SCALED`; (2) a value that
  straddles an 8-character column boundary: refuse, or read by column as FullProf does
  (the `gsas` ESD reader reads it by column silently, so a refusal here makes that a
  sibling to change too); (3) exactly 2n values not on rows of ten with the σ block on a
  new line: refuse, or read the values in order. No real file of any of the three shapes
  is known.

  *Generality* (`generality-review`, unedited verdicts): FIELD_CHARS holds; FIELDS_PER_ROW
  holds; WALKED entry holds; the inline 1.005 holds; dispatch order holds (a DMC file
  would show whether "and DMC" in the title is earned); the column refusal holds; the
  one-block refusal holds (it could name the direct `read_fullprof_ins0` call).

  *Measured* (`.venv` `[dev]`, macOS arm64, load ~65): fast selection on this branch with `main` merged in (`1728e1856`): 17337 passed, 497 skipped, 31 xfailed, one run of 10-20 min. The run before the last fix had 1 failure, `test_portability`'s newline check on a test's append handle, fixed in `001d4aea8`. The 12 added test functions cost 0.13 s together (local junit), plus the parametrised `fullprof_ins8` arms in `test_readers_robust.py`. Reader output:
  `python -m tests.reader_output` exit 0, unchanged against `be05e4760`.

  Next: (a) Yue places the three cases above; (b) a session allowed to download the NAC8
  zip registers it in `tests/local_data.py` by URL and sha256, reads it once, and records
  its point count, range, first values and footer here; that confirms the 8-character
  columns and whether the footer holds a numeric line; (c) WP-2324 reads its fixture with
  this reader.
- **2026-12-05** — created, from the 2026-12-05 issue triage (issue #2019). Checked against
  the tree at `e40199d9f`: a synthetic file of the reported layout is claimed by
  `fullprof_ins0` and refused by name, with and without the trailing `key=value` lines, so the
  report's 1.13.0 symptom (a misleading 2θ-direction error) is gone on `main` and the file
  still cannot be read. No open WP owns it: WP-2309 (🔄, the FullProf `Ins = 0` reader)
  fences other `Ins` values out in its Non-goals, and WP-2324 shares only the fixture. Next:
  the fixture licence.
