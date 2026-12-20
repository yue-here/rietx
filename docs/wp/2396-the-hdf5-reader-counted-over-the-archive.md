# WP-2396 — The HDF5 reader counted over the maintainer's archive

Milestone: unscheduled · Status: ⬜
Track: One file, many patterns
Depends on: —
Priority: P3 2026-12-19 — the reader's discriminators and the self-check's threshold rest on development data; the count needs the maintainer's local files

## Goal

A count over the maintainer's archive of about 1290 HDF5 files says how many in-situ reels
the reader reads right, how many files that are not reels it refuses, and what the Poisson
self-check reads on real reels.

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
PR #2328, and WP-2396 the archive count, which waits on the maintainer's files.

**Issue #1618's item 7:** "The discriminators come from the maintainer's prototype. No count yet says how many archive reels read correctly and how many non-reels are refused."

The span floors that decide which dataset the search takes as the axis are tier 3, from the
maintainer's prototype on this archive, one family by lab (WP-1316's Context). The self-check
(`PATTERN_SUB_POISSON`, threshold 0.25) was measured on 26 whole-count files under
`tests/data`, none of them HDF5. Its generality review (WP-1316's 2026-12-18 entry) found
nothing real testing the 0.25 to 0.56 band where the threshold decides. The files may not
ship: only counts and facts go in `tests/data/README.md`.

## Non-goals

- Changing a threshold: a count that argues for a new value goes to the maintainer as a brief.

## Tasks

- [ ] Run `read_pattern` over the archive and count: reels read, reels misread (with why),
      files refused, files refused wrongly, and each scan's self-check ratio. Needs the
      maintainer's local files; the script stays local, the counts go in the handover entry.

## Acceptance

The counts in the handover entry, each with the file family it came from, and any misread
filed as a task in WP-2394. Issue #1618 closes with the last of WP-2394, WP-2395 and WP-2396 to land (item 5 with
PR #2328): that PR carries Closes #1618.

## References

- Issue #1618 item 7, issue #135 (the archive's facts).
- WP-1316 — the discriminators and the self-check's measurements.

## Handover log

- **2026-12-19** — filed at WP-1316's close (a ghostshift runner, PR #2399). No open WP
  owns the HDF5 reader, so nothing could fold: `grep -rlE "NXdata|NXmonitor|hdf5|HDF5|NeXus"
  docs/wp/` finds WP-1316 and three closed WPs. The split into WP-2394, 2395 and 2396 was
  settled by Claude under the fold-and-combine rule and checked blind; the checker added
  the split by dependency.
  *Next:* ask the maintainer for the archive (or for a run on their machine) and count.
