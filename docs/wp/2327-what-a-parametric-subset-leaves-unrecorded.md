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

### Inherited

## Non-goals

- Any change to how a condition resolves (WP-1965's).
- A joint fit's history (none is kept).

## Tasks

- [ ] Items 3-6: a `Decided` line each, under the rules named above.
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
