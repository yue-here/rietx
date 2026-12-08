# WP-2327 — What a parametric equation over a subset leaves unrecorded: the patterns it took, an events line, and the detectors inside it

Milestone: unscheduled · Status: 🔄 2026-12-08 — claimed by @yue-here (ghostshift runner)
Track: Render what the fit already knows
Depends on: 1965 (PR #1619: a parametric equation declared by condition and glob)
Priority: P4 2026-12-01 — P3 by the rubric (a view over what the fit already knows; re-resolving the condition is the workaround), one rung down: the record items wait on #1619 and four review points wait on a ruling

## Goal

A stored joint-fit result says, for each parametric equation, which patterns its condition
selected and how many; `rietx events` prints one line per equation; and each equation
reports whether a series detector fired inside its subset. The four review points of
WP-1965 each carry a recorded decision.

## Context

Issue #1621 (mustachefeeling, 2026-11-16), what WP-1965 leaves. WP-1965 (PR #1619, open)
declares a parametric equation by condition (`where=`) and glob target; its four tasks land
there and its file goes ✅ with the PR.

**Carried from WP-1325, through WP-1965's Inherited:**

1. **A `rietx events` line per parametric equation of a joint fit**: the subset size, the
   form verdict, and whether a detector fired inside the subset. Raised in PR #977's
   comments. A joint fit keeps no history but has emitted events since #926, and
   `rietx events` (`history.aggregate.summarize_events`) shipped in #902. Two rules: pair
   events in file order, never by `(series_index, series_pass)`, since indices recur on
   reseeds and restarted segments; and a segmented chain's summed fit time is not its wall
   time (700 s against 148 s on one chain, as reported, not re-measured).
2. **Beside each equation, whether any detector fired inside its subset**:
   `SeriesResult.discontinuities`, `moved_paths`, the `MagneticOnset` bracket,
   `split_localisation`. The cheap first step proposed in the same comments.

**From WP-1965's generality review, not acted on:**

3. No record field lists the patterns a `where=` condition selected.
   `MultiParameterTable.parametric[i].patterns` holds the subset, but
   `RefinedParametricEquation` (`schemas/parametric.py`) carries neither it nor its size, so
   a stored result cannot show which patterns a condition took without re-resolving it.
4. A pattern with no value for a column a condition reads is refused, not excluded. SQL
   `WHERE` and pandas leave such a row out silently; refusing is the cautious reading, and
   the other would need a record of what was excluded.
5. An expression equation refuses a glob target, since its variables are shared and every
   matched path would take one value. One Biso for a group of atoms is served by ties, but
   the refusal names only "one expression per path", not that route.
6. A glob member caught by a size-across-wavelengths refusal refuses the whole glob (e.g.
   `phases.0.*` over two wavelengths, on `lor_size`); the message names the glob and says to
   narrow it. Skipping such a path, as tied, locked and held paths are skipped, is possible.

Items 3 and 5 follow written rules: Rule 4 (*A new output*: an agent can write the next call
from it without a rerun) and *A new API* (a refusal names the fix). Item 4 is Rule 1's last
paragraph: an input that leaves a choice open is surfaced, never settled silently, so the
refusal stands unless the exclusion is recorded. Item 6 is *A new API*'s "a pattern skips
the rows it cannot change without a word when it changed others", which favours the skip.
The session working this WP records each as `Decided`, or brings the one a reviewer could
take the other way to the maintainer.

Checked against the tree at `adc4fcd79`: `RefinedParametricEquation` exists without a subset
field; `summarize_events` exists; `where=` is not on main (it is #1619's).

*Superseded in part, 2026-12-08* (checked at `be05e4760`): #1619 has merged, so `where=` is on
main. `SeriesResult.discontinuities` no longer exists. WP-2003 replaced it with
`SeriesResult.steps`, which calls no step a jump and carries each step's size in esds. Of item
2's other three detectors, `moved_paths` ranks paths over the whole series and returns no
pattern range; the `MagneticOnset` bracket is computed on demand by
`SeriesResult.magnetic_trajectory()` and is on the magnetic path, which is Mike's; and
`split_localisation` compares two single fits and is no record of a series. The joint fit's
`fit_end` event carries no per-equation field yet, and no detector emits an event.

### Decisions

Each settled by Claude under the rule named, checked blind by the `decision-check` agent
(handover entry of 2026-12-08).

1. **Item 3 — Decided: record the subset.** `RefinedParametricEquation.patterns` lists the
   pattern indices the equation applies to, in the order passed; its length is the size.
   `None` for an intermediate (it has no subset of its own) and for a result written before
   the field. Under Rule 4, *A new output*. The name is `ParametricEquation.patterns`'s, the
   field a caller passes back to freeze the subset (Rule 5, *Convention*), so it adds no new
   name to the surface.
2. **Item 4 — Decided: the refusal stands.** A pattern with no value in a column the
   condition reads leaves its membership open. Rule 1's last paragraph (ruled 2026-11-21)
   surfaces such an input and never settles it by the commoner reading, as SQL and pandas
   do. The message already names the fix ("give it a value"), so it does not change.
3. **Item 5 — Decided: the refusal stands, and its message names both routes.** A glob
   under an expression is ambiguous between one value over the group and a curve per path.
   Rule 1's last paragraph refuses it. Rule 4's *A new API* asks the refusal to name the fix
   for each reading: the same expression on each path (the variables are shared, so the
   paths stay equal), or a linear basis, whose glob gives each path its own coefficients.
4. **Item 6 — Decided: skip the member and record the skip.** Rule 4's *A new API*: a
   pattern skips the rows it cannot change when it changed others. The caller cannot foresee
   this skip, so it stays on `GlobExpansion.skipped` and prints through the existing
   `PARAMETRIC_GLOB_SKIPPED` info line (the maintainer's ruling on #1619, 2026-11-17). A
   glob that matches only such paths is still refused, as `expand_glob` refuses any glob
   that drives nothing. A bare target on a size path keeps its refusal.
5. **Item 2's scope — Decided: read `SeriesResult.steps` alone.** It is the one detector
   stored on the series with a pattern pair, so "inside a subset" has a meaning there. The
   line gives the largest step inside the subset, in esds, and no verdict: thresholded
   verdicts over fit metrics are a trigger (`docs/rulings.md`, 2026-11-16), and WP-2003
   removed the step threshold. It prints in the `deliverable="series"` view beside the
   functional-form row, the view a caller asks for. The three detectors left out are named
   in the superseded note above.
6. **Item 1's content — Decided: subset size and form verdict; no detector column.** An
   event log holds no detector output, since every series detector is computed from the
   `SeriesResult` after the run. The joint fit's `fit_end` carries each equation's subset
   and verdict in its open `data` dict, so `EVENT_SCHEMA_VERSION` does not move.
   `rietx events` prints one line per equation of each joint fit, fits in file order. The
   second rule from #977 (a chain's summed fit time is not its wall time) already holds:
   the run line prints both.

### Inherited

## Non-goals

- Any change to how a condition resolves (WP-1965's).
- A joint fit's history (none is kept).

## Tasks

- [x] Items 3-6: a `Decided` line each, under the rules named above.
- [ ] The subset and its size on `RefinedParametricEquation`, written where the table
      resolves it.
- [ ] Whether a detector fired inside each subset, read off the series' own records.
- [ ] The `rietx events` line per equation, pairing events in file order.
- [ ] The refusal messages of items 5 and 6 as decided.
- [ ] Tests; the fast count moves by exactly the tests added.
- [ ] Skill: the new field's row in the parametric reference, or none and why.

## Acceptance

A stored joint-fit result read back without re-resolving names each equation's patterns,
and `rietx events` on a parametric run prints one line per equation.

## References

- Issues #1621, #977 (comments), #926, #902; WP-1325, WP-1965 (PR #1619).

## Handover log

- **2026-12-01** — created, from the 2026-12-01 issue triage (issue #1621). Checked against
  the tree at `adc4fcd79`: as in Context. No open WP owns it: WP-1965 closes ✅ with #1619
  and names these six as left over; WP-2300 declares series parameters, not a parametric
  subset's record; WP-2106 fits a trajectory, not a subset.
