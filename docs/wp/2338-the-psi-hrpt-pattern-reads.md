# WP-2338 — The PSI HRPT pattern reads: a counts block, then a σ block

Milestone: unscheduled · Status: 🔄 2026-12-08 — claimed by ghostshift runner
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
- [ ] The reader: one module under `io/formats/`, its `PATTERN_FORMATS` position argued above
      `fullprof_ins0`, the 2n count refused by name, `lambda` and `T` into metadata.
- [ ] Tests: the real or synthetic fixture in `test_readers_robust.py`, a 2n-mismatch refusal,
      a file with and without the trailing `key=value` lines; obs plot of the read pattern to
      `tests/output/`.
- [ ] Skill: none expected, since `read_pattern` dispatches on content and the refusal names
      the cause; say so or add the row.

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

- **2026-12-05** — created, from the 2026-12-05 issue triage (issue #2019). Checked against
  the tree at `e40199d9f`: a synthetic file of the reported layout is claimed by
  `fullprof_ins0` and refused by name, with and without the trailing `key=value` lines, so the
  report's 1.13.0 symptom (a misleading 2θ-direction error) is gone on `main` and the file
  still cannot be read. No open WP owns it: WP-2309 (🔄, the FullProf `Ins = 0` reader)
  fences other `Ins` values out in its Non-goals, and WP-2324 shares only the fixture. Next:
  the fixture licence.
