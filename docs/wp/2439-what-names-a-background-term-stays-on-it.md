# WP-2439 — What names a background term stays on that term

Milestone: unscheduled · Status: 🔄 2027-01-01 — claimed by @yue-here
Track: What fires, and what stays silent
Depends on: 2429 (the rule for phases, which this extends), 2382 (the rule for a list entry in `edit`)

## Goal

A tie or a restraint on a term of the background, or on an extra component, stays on the term it was given for
when the background changes kind, when the list is changed in place, and when a series' `prepare` renumbers it.
Where rietx cannot tell which term that is, it stops and says so.

## Context

- **Where it came from.** Two runners of the 2026-12-30 ghostshift reported it while closing WP-2429, which lists the
  series half under § Not generalised. Nobody has reported it from a real refinement.
- **The mechanism.** A background term is named by its number. `c3` is the fourth Chebyshev polynomial, or the
  fourth cubic of a P-spline, by the background's kind. An extra component is named by its place in the list.
- **The rulings.** Yue, 2026-12-31: phases, series and history steps follow the rule of 2026-12-28, "make it robust
  for the future" (PR #2685). The rule for a list entry in `edit` is WP-2382's.
- **The tier of each rule this WP adds.** None. A tie read onto its own term is arithmetic, and a refusal is Design
  Rule 1's "an input that leaves a choice open is surfaced". No threshold is added.

## Tasks

- [ ] Reproduce each gap, for each kind of reference and each call.
- [ ] `edit`: a background of another kind, and a P-spline whose knots change.
- [ ] The instrument's lists changed in place.
- [ ] A series: the ties it was started with, and the values one pattern hands the next.
- [ ] `merge` and `cherry_pick`.

## Non-goals

- A rigid body in a series, a merge or a picked step: WP-1811.
- A distortion mode's value in a series.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_entry_references.py tests/test_entry_renumbering.py tests/test_phase_references.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
```

## References

- [WP-2429](2429-what-names-a-phase-stays-on-it.md) § Design: the rule, and what stops now.
- [WP-2382](2382-a-background-drawn-through-points-the-user-places.md), `twins.entry_moves`.

## Handover log
