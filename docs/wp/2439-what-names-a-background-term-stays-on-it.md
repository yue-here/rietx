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

## Design

Measured on `67e44106ab`. "Each kind" is a tie as target and as source, a linear and a formula restraint, and a value
restraint. 65 of the 84 cases in `tests/test_entry_references.py` fail there.

| The change | Before | Now |
|---|---|---|
| `edit`: a background of another kind, both with `c` terms | every kind on the new term of that number, no word | dropped with a warning |
| `edit`: the same, to or from placed points | dropped with a warning | the same |
| `edit`: a P-spline knot added or removed | every kind stays on the number | follows its cubic, or is dropped with a cubic that went |
| in place, then `fit`, `run_stage`, `edit` or a verb: another kind, a point or a component put in front, a list reordered | every kind on another entry, no word | refused |
| series started from a fit: `prepare` adds or removes a point or a component | the tie stays on the number | follows its entry |
| the same series, a restraint | follows on the first pattern, then lands on the added hump on the second | follows on each |
| series: `prepare` puts a hump at 12° in front of one at 20° | the 20° hump starts the next pattern at 12° | each starts from its own |
| `merge`: one branch put a hump in front, the other raised the old one | the height went to the new hump | goes to its own |
| `merge`: one branch replaced the background | the old coefficients went into the new one | none do |
| `cherry_pick` of a stage on a term or a component | freed what has its number now | frees its own, or is left out with a warning |

**What tells an entry** (`twins.instrument_moves`). A P-spline's coefficient is told by the five knots under its cubic.
A Chebyshev coefficient is told by its order, which is its number. A component is the same object first and then the
same content. The rest is WP-2382's rule.

**In place, the objects tell.** `Refinement._lists_known` holds the lists as the constraints were declared on them, and
`_settle_phases` compares. This is WP-2429's mechanism for phases.

**A series hands values by object and content** (`twins.HookedEntries`). The maps run from the previous pattern back to
the declared instrument, so a hook that acts on one pattern alone leaves the next one's start right.

### Not generalised

- The free set keeps a background's `c` terms by number, as before. Nobody declared it. A Chebyshev of five terms
  replaced by a spline of seven leaves the last two unfreed in a `run_stage` that frees no background. The blind check
  would drop the old terms from the set, and that changes what a run continues with where nothing was declared. It is
  left for the maintainer.
- A phase's own lists (peak equations, rigid bodies, distortion modes) changed in place, and their values in a series or a
  merge. A tie on one does follow in a series now. Bodies are WP-1811's.
- A series' trajectory of a component is read by its number, so a pattern where `prepare` added one in front reports
  the added one there.
- A March-Dollase coefficient given another axis keeps its tie. The edit changed the phase it stands on, and not a list.
- A fixed curve of the same kind with other data keeps what names its `scale`.

### Settled by Claude

Under Design Rules 1 and 5 and WP-2429's approved rule. A blind `decision-check`, given the options and no pick, chose the
same on each. Most important first.

1. **A list changed in place refuses.** Alternative: renumber with a warning.
2. **Another kind of background drops what named the old one, with a warning.** The old term is known to be gone. This is
   what an edit to placed points already did. Alternatives: refuse, or keep the number between the two kinds that use
   Chebyshev polynomials. The second is another quantity, since one of them is a correction on a blank.
3. **A P-spline's coefficient follows its cubic.** Alternative: refuse where the cubic went. The check would
   also drop a tie where one knot is moved and the count stays. Here it stays, as it does on a placed point that is moved.
4. **A series never hands a value by place, and says nothing.** WP-2429's fourth call.
5. **A series drops a started tie where `prepare` replaces the background.** Alternative: refuse the series.

## Tasks

- [x] Reproduce each gap, for each kind of reference and each call.
- [x] `edit`: a background of another kind, and a P-spline whose knots change.
- [x] The instrument's lists changed in place.
- [x] A series: the ties it was started with, and the values one pattern hands the next.
- [x] `merge` and `cherry_pick`.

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
