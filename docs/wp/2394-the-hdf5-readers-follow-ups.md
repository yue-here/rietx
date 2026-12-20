# WP-2394 — The NeXus/HDF5 reader's follow-ups: one group of several, a rate's σ, metadata, the legacy axis, a raw run refused

Milestone: unscheduled · Status: 🔄 2026-12-20 — claimed by @yue-here (ghostshift runner)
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
- [ ] A raw spallation run refused by a message that names it (#1446, `### Inherited`
      2026-11-17).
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
