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

Two more, settled on 2027-01-01 (shift calls F4 and F5) and built that day.

6. **A background that replaces another is free as one block.** What the last stage left free (the free set) went on by
   term number, so a Chebyshev of five terms replaced by a spline of seven left two terms fixed in the next `run_stage`. Ground: Design
   Rule 5, *Intent*. A background is one curve, and no refiner frees five sevenths of it.
   - Of another kind, the whole new background is free where any row of the old one was.
   - A Chebyshev or a P-spline that gains terms frees them where every old term was free, a fixed or a tied one aside.
   - A point added to placed points waits for a stage, as WP-2382 built it.
   - A term fixed by its own setting stays fixed (ruling of 2026-12-05).
   - The scale of a measured blank is not freed this way, and does not free a background that replaces the blank. It
     multiplies a measurement and is no term of the curve (the generality judge's finding).
   - The GUI's instrument route fixes the new terms its caller left unset, all of them. It would have fixed only
     those the old background had a name for.
   Alternative: drop the old terms from the free set, which leaves the next run with a fixed background.
7. **A series records each constraint it dropped**, as `SeriesEntry.ties_and_restraints_dropped`. Ground: Design
   Rule 1, every action is recorded. No diagnostic code.
   **The name is Yue's ruling of 2027-01-01**, over `constraints_dropped` and `dropped`. Crystallography separates
   constraints from restraints and the list holds both. `dropped` on a pattern's entry could read as the pattern
   being dropped.

## Tasks

- [x] Reproduce each gap, for each kind of reference and each call.
- [x] `edit`: a background of another kind, and a P-spline whose knots change.
- [x] The instrument's lists changed in place.
- [x] A series: the ties it was started with, and the values one pattern hands the next.
- [x] `merge` and `cherry_pick`.
- [x] A background that replaces another is free as one block.
- [x] A series entry lists the constraints its pattern dropped.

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

- **2027-01-01 (second session)** — two gaps this WP had left are closed. A run that goes on after the background was replaced
  now refines all of the new background. Before, it could refine five of its seven terms. And a saved series now says,
  pattern by pattern, which ties and restraints it was fitted without. Before, a Python warning said so once and named no pattern.

  *Settled by Claude*: § Settled by Claude, 6 and 7.

  *Measured* (Windows 11, `[dev]` with the compiled kernels, Python 3.12.16, no jax or torch). Fast suite: 30165 passed,
  668 skipped, 30 xfailed. The new tests were first run against main's source: 28 of them failed. `tests.reader_output` is unchanged.

  *Which numbers move.* A fit with a plan that frees the background is unchanged, and every preset does. A
  `run_stage` that follows a swapped or lengthened background and frees none itself has more free terms, so its values move.
  Measured on the 11-BM NAC pattern, 2-24°: `mccusker_default` with five Chebyshev terms, then seven terms and a stage that
  frees the scale. Rwp went from 14.043 % on main to 13.854 %. The cell moved by 0.003 esd and the scale by 0.04 esd.

  *Review.* `/code-review` at high found seven points, and all are fixed. The main ones: a free term that went is named again on a
  checkout, a fixed P-spline coefficient follows its knots, and the series field lists a tie that a special position took. The
  seventh was the GUI route in § Settled, 6.

  *Generality*, by the `generality-review` agent. The series field and the merge warning hold. The free block was weak on a measured
  blank's scale, which is now left out of it.

  *Ruled.* Yue named the series field (§ Settled, 7).

  *Next.* Nothing in this WP. One proposal waits on the maintainer: whether a list changed in place is recorded as its
  own history step.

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
