# WP-2394 — The NeXus/HDF5 reader's follow-ups: one group of several, a rate's σ, metadata, the legacy axis, a raw run refused

Milestone: unscheduled · Status: 🔄 2026-12-26 — a raw spallation run is refused by name; the group option's name and a time or pressure key wait on the maintainer
Track: One file, many patterns
Depends on: —
Priority: P3 2026-12-19 — carried from WP-1316 at its close: no user is waiting; each task is a file the reader refuses by name today, a value it leaves out, or a test it lacks

## Goal

The NeXus/HDF5 reader reads what its first slice refuses or reads only in part: one named
group among several, a rate with the counting time the file states, the wavelength and other
series coordinates, and the legacy `@axis` attribute. A raw spallation run is refused by a
message that names it, and the reader's untested results gain tests.

## Context

Filed 2026-12-19 when WP-1316 closed. WP-1316 shipped the NeXus/HDF5 reader
(`src/rietx/io/formats/hdf5.py`; PR #1607, in 1.14.0) and its Poisson self-check (PR
#2356). No other open WP owns that reader: `grep -rlE "NXdata|NXmonitor|hdf5|HDF5|NeXus"
docs/wp/` finds only closed ones. WP-1316's Context still holds and is not repeated here:
the authority tiers (a declared `NXdata` trusted, a searched axis always warned), the axis
rule, the σ tiers, the extra, and fixtures synthesized, never vendored.

WP-1316's open items were filed as three WPs, split by what each waits on (the fold-and-
combine rule: combine what shares a seam, split what carries a different dependency):
WP-2394 holds the reader work that can start now, WP-2395 the Mantid bank, which waits on
PR #2328, and WP-2396 the archive count, which waits on the maintainer's files. Every task here touches
`io/formats/hdf5.py`, `tests/test_reader_hdf5.py` and the fixture writer `tests/writers_hdf5.py`.

**Issue #1618** (Mike, 2026-12-02) lists the first slice's seven follow-ups. Item 1 shipped in
#2356, item 5 (a time-of-flight axis) is open PR #2328 (WP-2395 records it), item 7 is
WP-2396. Items 2, 3, 4 and 6 are tasks here. The issue's words:

- 2. "A file with two `NXdata` groups and no `@default` is refused, and so is a search that
  finds more than one block/axis pair. No reader option names a group or dataset yet.
  `block=` (pdCIF's) is one candidate."
- 3. "A non-integral block withholds σ (`PATTERN_INTENSITY_SCALED`). An `NXmonitor` or a
  counting time stated in the file is never read, so a rate with a known time is not
  converted to √(y·t)/t."
- 4. "The wavelength (`NXmonochromator/wavelength`, Å only) is not surfaced. Only a
  temperature in kelvin becomes `temperature_k`; other series coordinates (time, pressure)
  appear only in `list_scans` labels."
- 6. "The legacy `@axis=N` attribute on axis datasets (NeXus before `@axes` on the group) is
  not read. Such a file falls to the search tier."

**Who decides.** A new reader keyword (task 1) is a new API name, the maintainer's.
Time-of-flight calls are Mike's (docs/rulings.md, 2026-12-09), and the raw-run refusal's
wording is one: WP-1316's 2026-12-13 entry, a Claude session's, had sent it to the
maintainer. WP-2146 points here for that refusal.

### Inherited

Moved verbatim from WP-1316's `### Inherited` when it closed on 2026-12-19. "This WP"
in it meant WP-1316, the reader's owner until then.

- **2026-12-17, from [2374](2374-the-agent-written-tests-measured.md) (the planted-error
  measurement of the agent-written tests): the HDF5 reader of PR #1607 has two results no
  fast test checks, and two messages.** WP-2374 planted small errors, one at a time, in the
  lines PR #1607 wrote and ran every fast test that executes each line. Each error below
  changes a result or a message, and no test fails. These are missing tests: no defect was
  found in the code. The judge's reading of each, and the test that would catch it, are in
  `2374-measure/rulings/rulings-*.json` under the fault id. Line numbers are those of
  `4e4e190eb`. Checked on main at `28b7054f2` (2026-12-17): every faulted line is still
  there and none is caught by a test changed since (how: WP-2374's handover entry of that
  date).
  - `_span` (`io/formats/hdf5.py`, 1607-04, -05): which found axis the search accepts as 2θ.
    The test is a span over 5°. `hi + lo` for `hi - lo` passes, because the one narrow-span
    test uses 0.5 to 3.0, whose sum is under 5 too. An undeclared file whose axis runs from
    10 to 12 is then read as 2θ, where it should be refused as "Q or a narrow 2θ window".
    Missing: a bare block with `linspace(10, 12)` asserting the refusal; and a block with a
    2θ axis and a short 1-D line `linspace(0.6, 1.2)`, asserting it reads.
  - Message text (1607-02, -03). The singular in the `two_theta_indices` refusal, and the
    scan numbers in the out-of-range `scan=` refusal on the three-scan reel ("numbered 0 to
    2").

- **2026-11-17, from the issue triage round (issue #1446).** Decided
  2026-11-16 by the maintainer: raw time-of-flight reduction (per-pixel event
  or histogram NeXus, vanadium, empty can, grouping) is out of scope. WP-2146
  carries the named refusal of a raw `.nxs` and the "focus with Mantid" how-to.
  When this reader lands, a raw spallation run must still be refused by that
  message. Recognising one needs the NeXus structure (an `NXevent_data` group,
  or per-pixel detector data without a focused `NXdata`), which only h5py can
  read, so the distinction lives here once h5py is present.

- **2026-12-22, PR #2439's third question is settled: a square block declared with the
  legacy `@axis=N` attribute is refused, and the error names the `@axes` fix.** Settled by
  Claude under Yue's ruling of that day ("settle the ones you can and narrow the ruling";
  WP-2006 § Inherited, `docs/rulings.md` § Triggers). Main reads no file declared this way,
  so the refusal is a PR's to settle. The alternatives were to read N by the NeXus manual's
  count, or by the 1-based count other writers use, each with a warning. Either can return a
  transposed set of patterns. A blind check picked the same: Rule 1 leaves an open choice to
  the caller, and `io/formats/hdf5.py` already refuses a short `@axes` list for this reason.
  **PR #2439 checks two things before it merges.** The refusal fires only where neither the
  group nor the signal has a usable `@axes`, since such a file reads today. The message
  gives both dimensions and says `@axes` lists the slowest first. The PR's first two
  questions, a keyword and a metadata key, are names and stay Yue's.

## Non-goals

- WP-1316's fences stand: not detector-image HDF, not general HDF5 ingestion, not Q → 2θ
  conversion, not NXcanSAS, not writing.
- Raw time-of-flight reduction (ruled out of scope 2026-11-16, #1446): only its refusal is here.
- The flight-time axis and the Mantid bank: PR #2328 and WP-2395. The archive count: WP-2396.

## Tasks

- [ ] A reader option that names one of several `NXdata` groups or found block/axis pairs
      (#1618 item 2). The keyword's name goes to the maintainer.
- [x] A rate's σ from an `NXmonitor` or a counting time the file states, √(y·t)/t (#1618
      item 3). *Done 2026-12-20: `hdf5._count_time` reads an NXmonitor or NXdetector
      `count_time` in the block's NXentry, with a unit of time, scalar or one per scan;
      several must agree. `base.sigma_by_arithmetic` still measures it: used only where
      every y·t is whole. Not read: a per-point time, and a monitor's `integral` (a
      normalisation by monitor counts usually carries a constant too). Sibling fixed:
      `_norm` dropped the µ sign, so an axis in µs read as 2θ; it is now refused as a
      flight time. The no-time reason in `PATTERN_INTENSITY_SCALED` is now the format's
      own (`no_time=`): the Rigaku "scan speed" text had reached hdf5, udf and Bruker
      files too.*
- [ ] The wavelength and other series coordinates as metadata, only where the format names
      them (#1618 item 4; WP-1110 item 17's rule). *Wavelength done 2026-12-20:
      `hdf5._wavelength`, an NXmonochromator `wavelength` in Å into the existing
      `wavelength` key, scalar or per scan, never converted. Open: a time or pressure
      coordinate has no `METADATA_KEYS` entry, and a new key is a new public name, the
      maintainer's (handover entry of 2026-12-20).*
- [x] The legacy `@axis=N` attribute read as a declaration (#1618 item 6). *Done 2026-12-20:
      `hdf5._legacy_axes`. The number marks an axis and its length picks the dimension,
      since the manual counts N from the fastest-varying dimension and others from the
      first; a square block is refused. `@primary=1` picks between two scales on one N.*
- [x] A raw spallation run refused by a message that names it (#1446, `### Inherited`
      2026-11-17). (2026-12-26: `hdf5._raw_run`.)
- [x] Every spelling of µs follows one rule (`usec` and `microsec` were left out by PR #2328).
- [x] The tests WP-2374 found missing (`### Inherited` 2026-12-17). *Done 2026-12-20:
      four assertions in `tests/test_reader_hdf5.py`, each failing with its fault planted
      (1607-02 to -05).*

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_reader_hdf5.py tests/test_readers_robust.py tests/test_capabilities.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

The bar: each task's file shape has a synthetic fixture from `tests/writers_hdf5.py` that
reads, or is refused naming what it holds. Issue #1618 closes with the last of WP-2394, WP-2395 and WP-2396 to land (item 5 with
PR #2328): that PR carries Closes #1618.

## References

- WP-1316 — the reader, its Context and its handover log.
- Issues #1618 (the follow-ups) and #1446 (raw runs).
- The NeXus format standard (NXdata, NXmonitor, NXmonochromator) — https://www.nexusformat.org.

## Handover log

- **2026-12-26** — a raw spallation run is refused by name, by a ghostshift runner on `closing-1226`. No PR.
  *Done:* `hdf5._raw_run` finds an `NXevent_data` group, or an NXdetector or NXdata group whose counts have three
  or more dimensions beside a flight-time axis. The refusal names what it found and says to focus the run with
  Mantid and read the bank `SaveGSS` writes. It comes only where both tiers found no pattern, so a file
  that read before still reads. A group that declares a signal and holds an axis the reader knows is refused
  for its own fault. Links that
  open nothing are passed over. Tests: three layouts and two controls, each file written by
  `writers_hdf5.write_raw_spallation` from the NeXus class definitions. No real raw file was at hand.
  *Settled by Claude:* the wording, from the draft of 2026-12-20, which had waited on Mike since. It says "raw
  detector data" where the draft said "raw time-of-flight data", because an `NXevent_data` group alone does not
  say the source was pulsed. A blind check agreed on building it and on the
  words, and asks that Mike be told on #1446. That comment is not posted.
  *Open:* the reader option for one of several groups and the metadata key, both names for the maintainer.

- **2026-12-23** — a ghostshift lead, PR #2568. An axis whose unit is written `usec` or
  `microsec` is now refused under a name that is no flight time, as `us` already was. Before,
  values within 180 were read as 2θ in degrees, with a warning, or silently under a 2θ name.
  *Settled by Claude* under Yue's delegation of the same day (a clear-cut time-of-flight
  question) and DESIGN-RULES Rule 1: the unit does not say what was timed, however it is spelled.
  The alternative was the old reading with its warning. *Sibling:* in a file that declares no
  axis, a time in µs no longer counts as a named axis, so a dataset named for 2θ is read
  beside it. With `us` that file was refused. *Not changed:* a `count_time` in `usec` is still
  not used, which costs a σ and misreads nothing. *Next:* the three open tasks, unchanged.

- **2026-12-20** — a ghostshift runner, PR #2439. The NeXus/HDF5 reader now reads three
  kinds of file it used to refuse or read in part. A file that declares its axes the
  pre-2014 way (`@axis=N` on each axis) reads. A rate gets a σ where the file states its
  counting time. The wavelength and the radiation the file states are recorded, so the
  GUI's import form no longer proposes an X-ray instrument for a neutron file. The four
  results WP-2374 found untested now have tests. Two tasks need a name from the
  maintainer and one a wording from Mike, so the WP stays open.

  *Done:*
  - The WP-2374 tests: a found axis 10-12 wide is refused; a 0.6-1.2 line beside a 2θ
    axis is no Q axis; the singular in the short-`@axes` refusal; "numbered 0 to 2" on a
    scan past a three-scan reel. Each fails with its fault planted (1607-02 to -05).
  - Legacy `@axis=N` (`hdf5._legacy_axes`, the last arm after group and signal `@axes`).
    The NeXus manual ("Rules for Storing Data Items") counts N from the fastest-varying
    dimension, the last in C order; other writers count 1-based from the first. So N only
    marks the axes, each axis's length picks its dimension, and a square block is
    refused naming the `@axes` fix. `@primary=1` picks between two scales on one N. The
    issue said such a file "falls to the search tier"; it was refused at the declared
    tier ("declares a signal and no axis"), checked on main at `071899ebd`.
  - A rate's σ (`hdf5._count_time`): an NXmonitor or NXdetector `count_time` in the
    block's NXentry, with a unit of time, scalar or one per scan; several must agree.
    `base.sigma_by_arithmetic` still measures it, so it is used only where every y·t is
    whole. `sigma_by_arithmetic` takes a `no_time=` reason: the Rigaku "no scan speed"
    text had reached hdf5, udf and Bruker files, and a stated time now reads "s per
    point" in every format (the Rigaku test pin moved with it).
  - The µ sign: `_norm` dropped it, so "µs" normalised to "s". An axis in µs read as an
    assumed 2θ and a `count_time` in µs would have read as seconds. µ and μ now map to
    `u`; `µrad` joins the radian units; the dead `"µs"` key is gone.
  - Metadata: an NXmonochromator `wavelength` in Å (never converted) and an NXsource
    `probe` (from `/code-review`) into the existing `wavelength` and `probe` keys.
  - Manual (`reference/pattern-files.md`), the module docstring and a release-note
    fragment (`wp2394.new.md`) follow each. `io/CLAUDE.md`'s hdf5 row is unchanged: the
    rulebook sits at its byte budget (`tests.rulebook_limits`), and the docstring holds
    the detail.

  *Review:* `/code-review high --fix` found two, both fixed: a neutron file would get an
  X-ray pre-fill from its wavelength (the `probe` key), and `µrad` read as 2θ after the µ
  change. Nothing declined.

  *Settled by Claude, checked blind (decision-check):*
  - Legacy `@axis`: the length decides, a square block refused. Alternatives: the
    manual's count literally, a 1-based count from the first dimension, or refusing every
    legacy file. The checker picked the same; it routes the square refusal to the
    maintainer (question 3).
  - A rate's counting time: `count_time` of NXmonitor/NXdetector, scalar or per scan,
    measured by arithmetic. Settled by Claude under `io/CLAUDE.md` § σ. Not read: a
    per-point time and a monitor `integral` (a monitor normalisation usually carries a
    constant the arithmetic cannot recover). Alternatives: adding either, or nothing.
  - The wavelength in Å only, never converted, with `probe` beside it. Settled by Claude
    under `METADATA_KEYS`' "as the file states it" and the gpx reader's precedent. The
    `probe` half is the checker's pick, adopted for a fact the first draft missed: the
    import wizard reads `wavelength`. Alternative: also converting nm and keV.
  - The no-time reason per format, and "per point". Settled by Claude under the
    reader-output delegation (`docs/rulings.md`, 2026-11-22); "per point" is the checker's.
  - The µ fix. Settled by Claude: the refusal of a flight-time axis is already written
    (`io/CLAUDE.md` hdf5 row, #1548), so it is no new time-of-flight call.

  *Measured:* `[dev]` venv, darwin arm64. Fast selection on the final code tree: 19128
  passed, 589 skipped, 31 xfailed. `tests/test_reader_hdf5.py` went from 67 to 97 cases
  (20 functions, 0.28 s together by `tests.added_test_times`, local junit). The full
  selection did not run: nothing here moves a fitted number. `tests.reader_output`
  unchanged; CI's lint steps, `tests.audit_delta` and `tests.rulebook_limits` pass.

  *Forward references:* WP-2338 (the HRPT reader records a wavelength and no `probe`,
  so an HRPT file gets the X-ray pre-fill); WP-2395 (PR #2328 edits the same unit
  vocabulary, and must see a µs axis after this change).

  *Generality:* the judge was not dispatched. The audit table is unchanged
  (`tests.audit_delta`), and nothing added is a threshold: each rule reads a NeXus field
  and withholds or refuses where the file is ambiguous. The one comparison of two
  counting times is `math.isclose` at its library default.

  *Questions for the maintainer:*
  1. Task 1's keyword: a reader option naming one of several `NXdata` groups, or one of
     the search tier's block/axis pairs. pdCIF's `block=` is the existing option that
     selects one of several things in a file; `scan=` selects a row of the one chosen.
     Lean: reuse `block=`, taking the group's path, since a caller already knows it from
     pdCIF and the refusal can list the paths. A new name (`group=`, `entry=`) would be
     NeXus's own word.
  2. A series coordinate other than a temperature (time, pressure) has no
     `METADATA_KEYS` entry, so it reaches only the `list_scans` labels. A new key is a
     new public name. Lean: one key holding the coordinate as the file names it,
     `series_coordinate`, "<name> = <value> <units>", rather than a key per quantity.
  3. A square reel declared with legacy `@axis` is refused, since the two ways of
     counting N put 2θ on different dimensions (DESIGN-RULES Rule 1; a new
     ambiguous-input case on a non-magnetic reader is yours, `docs/rulings.md`). Lean:
     keep the refusal, which names the `@axes` fix.

  *Question for Mike* (time-of-flight calls, `docs/rulings.md` 2026-12-09): the wording
  of the raw spallation-run refusal (#1446). Draft: "<file> holds raw time-of-flight
  data (an NXevent_data group, or per-pixel detector counts with no focused NXdata).
  rietx reads focused banks: focus the run with Mantid, save each bank with SaveGSS or
  as FXYE, and read that file." Not built; it lands once the wording is ruled.

  *2026-12-22: question 3 settled, and this PR carries a stack* (a ghostshift runner). The
  square block stays refused, under Yue's ruling of that day ("settle the ones you can and
  narrow the ruling"). Two checks: a file whose group or signal has `@axes` never reaches the
  refusal (`test_a_square_reel_with_axes_beside_the_legacy_attribute_reads`), and the message
  now gives the block's shape and says `@axes` lists the slowest-varying dimension first. A
  second `decision-check` picked that wording. PR #2439 also merges the heads of #2401
  (WP-2058), #2265 (WP-2373), #2258 (WP-2369), #2389 (WP-2072) and #2387 (WP-2384), so one
  merge lands all six.

  *Next:* answers to questions 1 and 2 and Mike's wording, then task 1 and the series key, each a small change
  in `hdf5.py` beside its tests; the raw-run refusal once Mike rules the wording.

- **2026-12-19** — filed at WP-1316's close (a ghostshift runner, PR #2399). No open WP
  owns the HDF5 reader, so nothing could fold: `grep -rlE "NXdata|NXmonitor|hdf5|HDF5|NeXus"
  docs/wp/` finds WP-1316 and three closed WPs. The split into WP-2394, 2395 and 2396 was
  settled by Claude under the fold-and-combine rule and checked blind; the checker added
  the split by dependency.
  WP-1316's #1618 inherited entry became the issue quotes and four tasks here; its #1446 and
  WP-2374 entries moved here verbatim.
  *Next:* the WP-2374 tests and the legacy `@axis` attribute need no one's call and can start
  now. The group option needs its keyword's name from the maintainer, and the raw-run
  refusal its wording from Mike.
