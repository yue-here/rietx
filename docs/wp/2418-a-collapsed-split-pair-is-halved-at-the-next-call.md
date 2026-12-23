# WP-2418 — a collapsed split pair is halved again at the next call

Milestone: unscheduled · Status: ⬜
Track: What fires, and what stays silent
Depends on: —
Priority: P3 2026-12-23 — a wrong site count that `SITE_MULTIPLICITY_KEPT` already reports, on the few fits where a split pair collapses onto its special position

## Goal

An atom that a fit refined as one of a split pair keeps its site count in the next call on the
same `Refinement`, and in a replay of its history node.

## Context

Moved from [2053](2053-a-split-site-the-data-cannot-tell-says-so.md) § Context, which had it from
WP-2052. Still true at 2026-12-20.

A fit keeps each site's orbit split from start to answer (WP-2052). Between calls the split is
decided afresh from the stored coordinates. A half-occupied pair that has collapsed onto its
mirror is then read as one atom on the mirror, and its scattering is halved. The callers are a
second `run_stage`, the next pattern of a series, `replay`, `predict()` on a new grid,
`suggest()`'s probe and the CIF writer's `_multiplicities`. `SITE_MULTIPLICITY_KEPT` says so at
the end of every call. The split-site test reads the fit's own split
(`orbit_split_of(refinement._model)`), so it is not affected.

## Non-goals

- The split within one call (WP-2052) and the split-site test (WP-2053).

## Tasks

- [ ] Reproduce it: a collapsed pair, a second `run_stage`, the halved count.
- [ ] Keep the answer's split on the `Refinement` until an edit or a checkout.
- [ ] Yue's: record it on the history node, so that `replay` keeps it. This is a stored-format
      change.

## Acceptance

A second `run_stage` with nothing freed after a collapse returns the same Rwp.

## References

- WP-2052, WP-2053, issue #1088.

## Handover log

- **2026-12-23** — Filed when WP-2053 closed (PR #2558, ghostshift runner). No open WP owns the
  split between calls: a search of the open files for `SITE_MULTIPLICITY_KEPT` and the orbit split
  found only WP-2053, whose own question is answered. Nothing was built or re-measured.
