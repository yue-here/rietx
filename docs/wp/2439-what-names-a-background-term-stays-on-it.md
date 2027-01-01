# WP-2439 — What names a background term stays on that term

Milestone: unscheduled · Status: ✅ 2027-01-01 — a tie, a restraint or a fitted value stays on its background term or component through an edit, a series and a merge, or the change is refused (PR #2771)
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
restraint. 79 of the 102 cases in `tests/test_entry_references.py` fail there.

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

**A series hands values by object and content where `prepare` ran** (`twins.HookedEntries`). A component `prepare` puts in
the place of another gives the next pattern nothing. The maps run from the previous pattern back to the declared
instrument, so a hook that acts on one pattern alone leaves the next one's start right. After `constrain` the rule is
the one a tie follows, because `edit` stores copies and a component whose flag changed is then a new object.

**A history step can hold a list change and a fit together**, where the list was changed in place. The fit moved every
value, so no content matches. Such an entry keeps its number if the list did not get shorter (`refitted`).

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
- A component put in front in place and then fitted, in one recorded step, with no tie or restraint on any. A later
  `merge` or `cherry_pick` reads each by its number, as before, because the record holds nothing that tells them apart.
  Recording the change as its own step would tell them. Nobody asked for that step.
- A fixed curve of the same kind with other data keeps what names its `scale`.

### Settled by Claude

Under Design Rules 1 and 5 and WP-2429's approved rule. A blind `decision-check`, given the options and no pick, chose the
same on calls 1, 2, 3 and 5. Call 4 changed after it. Most important first.

1. **A list changed in place refuses.** Alternative: renumber with a warning.
2. **Another kind of background drops what named the old one, with a warning.** The old term is known to be gone. This is
   what an edit to placed points already did. Alternatives: refuse, or keep the number between the two kinds that use
   Chebyshev polynomials. The second is another quantity, since one of them is a correction on a blank.
3. **A P-spline's coefficient follows its cubic.** Alternative: refuse where the cubic went. The check would
   also drop a tie where one knot is moved and the count stays. Here it stays, as it does on a placed point that is moved.
4. **A series hands no value by place where `prepare` ran, and says nothing.** WP-2429's fourth call. After `constrain` a
   component changed where it stands keeps its value. The check chose object and content alone for both, and had not
   seen that a `constrain` which only fixes a position, through `edit`, then lost the warm start that main carries.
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

- **2027-01-01** — a tie or a restraint on a background term or an extra component now stays on the one it was given
  for. Before, changing the kind of background, or adding a hump in front of another, could move the constraint to a
  different quantity without a word. In a series, a hump that one pattern added passed its position to another hump of
  the next pattern. Now each follows its own, or is dropped with a warning where the term went. A change made in place
  that moved a constrained entry is refused. The work is closed (PR #2771).

  *Measured* (Windows 11, `[dev]`, Python 3.12, no jax). 79 of the 102 cases in the new test file fail on `67e44106ab`, and
  all pass here. Fast suite, with main at `9b475d1c1b` merged in: 30116 passed, 668 skipped, 30 xfailed, 1 failed in 19 min. The failure is `test_gui_server.py::test_no_frame_names_an_opened_project_before_its_curve`. It passes alone, five runs of five, and on main. It waits on
  `OPEN_WAIT`, a wall-clock limit, so a loaded machine can fail it. The 102 cases took 16 s in that run. `tests.reader_output`:
  unchanged, exit 0. Slow rows were not run here. The full slow suite is started on the branch after the last push.

  *Review.* `/code-review high --fix` found five defects. It fixed three. A glob over the background was dropped from a picked step. A
  Chebyshev term or the air term taken out in place passed without a word. A neutron source builds its lines afresh, so a
  harmonic was not recognised. Two were fixed by hand: the warm start lost after a `constrain` that edits, and a merge that
  lost a branch's values after a component was appended in place and fitted.

  *Generality*, by the `generality-review` agent. No row of the table changes. The refusal after a change in place and the
  drop in `edit`: `holds`. Three were `weak`.
  - A series' values. `prepare` putting another component in the same place still passed its position on, against
    WP-2429's fourth call. Fixed after the verdict, with a test.
  - An entry kept by number where one step grew the list and fitted. Main does the same. A merge step no longer counts as
    such a step. The judge would also match kind and label first, and warn. Not done, and recorded in § Not generalised.
  - A series' dropped tie is only a python warning. It does not name the pattern, and the saved result does not hold it. A
    new diagnostic code is the maintainer's to approve.

  *Next.* Nothing in this WP. Three proposals wait on the maintainer: whether a run's free set drops the terms of a
  replaced background, whether a series' result records a tie it dropped, and whether a list changed in place is recorded
  as its own history step.
