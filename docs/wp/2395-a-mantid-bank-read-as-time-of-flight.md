# WP-2395 — One bank of a Mantid NeXus workspace read as a time-of-flight pattern

Milestone: unscheduled · Status: ⬜
Track: One file, many patterns
Depends on: #2328 (Mike's flight-time axis in the HDF5 reader)
Priority: P3 2026-12-19 — a proposal (#2329) with no user waiting on it; it cannot start before PR #2328 merges

## Goal

`read_pattern` reads one bank of a Mantid `SaveNexusProcessed` file as a time-of-flight
pattern, and refuses a file of several banks with none named, listing them.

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

**Issue #1618's item 5** (a time-of-flight axis with a declared unit) is open PR #2328
(Mike's). Nothing on GitHub links that PR to #1618: the PR names no issue. If #2328 closes
unmerged, item 5 becomes this WP's first task, since the bank reads on it.

**Who decides.** The bank's choices are time-of-flight calls, Mike's (docs/rulings.md,
2026-12-09), except the several-bank refusal, which DESIGN-RULES Rule 1 already settles.

### Inherited

Moved verbatim from WP-1316's `### Inherited` when it closed on 2026-12-19. "This WP"
in it meant WP-1316, the reader's owner until then.

- **2026-12-20, from [2394](2394-the-hdf5-readers-follow-ups.md): the HDF5 reader's unit
  normalisation changed under the flight-time vocabulary.** `hdf5._norm` used to drop
  the µ sign, so a `µs` unit read as `s` and an axis in µs was not recognised as a flight
  time; it now maps µ (U+00B5) and μ (U+03BC) to `u`, so `µs` matches `_OTHER_UNITS`'
  `us` entry and the axis is refused as a flight time, and `µrad` joins the radian units.
  The literal `"µs"` key, which no normalised string could match, is gone. PR #2328 edits
  the same vocabulary to read a flight-time axis: rebase it over WP-2394's PR and check
  that a `µs` axis reaches its new branch.

- **2026-12-19, from the issue triage (#2329, a proposal): read one bank of a Mantid
  `SaveNexusProcessed` workspace as a time-of-flight pattern.** This WP owns the reader
  (`io/formats/hdf5.py`). It builds on PR #2328 (open, Mike's), which reads a declared
  flight-time axis in µs from a standard `NXdata` group with the basis from the signal's
  `@units`; on `main` a flight-time axis is still refused. Such a file stops at one of four
  points: N+1 bin edges against N counts; Mantid's fastest-first `@axes` order; one
  `mantid_workspace_N` entry per bank; and a basis stated by a `distribution` flag on the
  axis rather than a unit. Checked at `46aab583f` (Windows, `[dev]`, h5py) on a synthetic
  file of that layout (values (1, 4610), `axis1` 4611 points in `TOF`, `axis2` 1 point): one
  bank is refused at the first point ("declares 'axis1' (4611 points) as the axis of
  dimension 0 of 'values', which has 1 — the declaration contradicts itself"), three banks
  at the third, the refusal naming the three entries. **Proposed:** bin edges become
  centres, the convention stated and carried in provenance, and the edges kept where given
  so the bin width is exact (the reporter's comment of 2026-12-18); `@axes` read in Mantid's
  order only when the file's structure says it is a Mantid workspace; one bank per call,
  several with none named refused listing them; `distribution="1"` a declared density
  basis, `"0"` counts, neither left unknown. Instrument parameters and raw event data stay
  out (#618, #1447, #1446), and the layout is read from the NeXus documentation and the
  files, never Mantid's source. **Who decides:** the several-bank refusal is DESIGN-RULES
  Rule 1's multi-scan form, already ruled; the rest are time-of-flight calls, Mike's
  (rulings 2026-12-09). The acceptance needs a real focused file whose licence lets it be
  vendored, or the synthetic arm with the real file's facts in `tests/data/README.md`; the
  issue names a focused HRPD file but not its source. Waits on PR #2328's merge.

## Non-goals

- Mantid instrument parameters and raw event data (#618, #1447, #1446).
- The reader's other follow-ups: WP-2394.

## Tasks

- [ ] One bank of a Mantid `SaveNexusProcessed` workspace read as a time-of-flight pattern,
      by the proposal in `### Inherited` (#2329), each of its choices put to Mike.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_reader_hdf5.py tests/test_readers_robust.py tests/test_capabilities.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

The bar: the synthetic file of the `### Inherited` layout reads one bank with its bin
centres and edges, and three banks with none named are refused listing them. Issue #1618 closes with the last of WP-2394, WP-2395 and WP-2396 to land (item 5 with
PR #2328): that PR carries Closes #1618.

## References

- Issue #2329 (the proposal), #1618 item 5, PR #2328.
- WP-1316 — the reader.

## Handover log

- **2026-12-19** — filed at WP-1316's close (a ghostshift runner, PR #2399). No open WP
  owns the HDF5 reader, so nothing could fold: `grep -rlE "NXdata|NXmonitor|hdf5|HDF5|NeXus"
  docs/wp/` finds WP-1316 and three closed WPs. The split into WP-2394, 2395 and 2396 was
  settled by Claude under the fold-and-combine rule and checked blind; the checker added
  the split by dependency.
  WP-1316's #2329 inherited entry moved here verbatim. Item 5 of #1618 is recorded here
  because this WP needs it.
  *Next:* wait for PR #2328 to merge; then build the bank reading, putting each choice to Mike.
