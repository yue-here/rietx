# WP-2327 — What a parametric equation over a subset leaves unrecorded: the patterns it took, an events line, and the detectors inside it

Milestone: unscheduled · Status: ✅ 2026-12-08 — items 1-6 decided, item 3 built (PR #2090)
Track: Render what the fit already knows
Depends on: 1965 (PR #1619: a parametric equation declared by condition and glob)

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

Settled by Claude under the rule named, then checked blind by the `decision-check` agent
(2026-12-08), which saw each call's evidence and options but not the author's pick. Where
the two picks differed on a fact the author had missed, the checker's pick stands and both
are recorded. Where they differed only in judgement, the call goes to the maintainer.

1. **Item 3 — Decided: record the subset.** `RefinedParametricEquation.patterns` lists the
   pattern indices the equation applies to, in the order passed; its length is the size.
   It is written for every equation with a target, not only a `where=` one. It is `None`
   for an intermediate (it has no subset of its own) and for a result written before the
   field. Under Rule 4, *A new output*: the coordinate table is not stored on the result,
   so without the field the subset cannot be recovered. The name is
   `ParametricEquation.patterns`'s, the field a caller passes back to freeze the subset
   (Rule 5, *Convention*). No separate size field: `len(patterns)` gives it, and
   `ParametricFormTest.n_subset` already prints it. The checker agreed. The new stored
   field went to the maintainer as a reader-output change, and he answered "I don't care"
   (2026-12-08), so Claude's call stands: the field is added, as the blind check agreed.
2. **Item 4 — Decided: the refusal stands.** A pattern with no value in a column the
   condition reads leaves its membership open. Rule 1's last paragraph (ruled 2026-11-21)
   surfaces such an input and never settles it by the commoner reading, as SQL and pandas
   do. The message already names the fix ("give it a value"), so it does not change. The
   checker agreed.
3. **Item 5 — Decided: the refusal stands, and its message names both routes.** A glob
   under an expression is ambiguous between one value over the group and a curve per path.
   Rule 1's last paragraph refuses it. Rule 4's *A new API* asks the refusal to name the fix
   for each reading. The old text, "Declare one expression per path", misleads the second
   reader: two expressions naming the same variables share one column, so following it
   literally gives every path one value. The new text says to give each path's expression
   its own variable names for a curve per path, and the same expression for one value over
   the group. The checker agreed and supplied the misreading.
4. **Item 6 — Decided: the whole-glob refusal stands (the checker's pick; the author's was
   to skip and record).** The checker named a convention the author had missed:
   `MultiParameterTable._expand_globs` skips a matched path only when it is tied, locked or
   held, and refuses the glob for any other reason, because such a path "is one the caller
   may have meant to drive". A refiner fitting size against temperature over two
   wavelengths wants the size driven, so Rule 1's unanimity gate fails for a skip. Recording
   a new class of skip would also widen the 2026-11-17 ruling on which skips are recorded.
   The message already names the glob and says to narrow it.
5. **Item 2 — Decided: nothing new printed (the checker's pick; the author's was a line
   giving the largest step inside each subset).** The checker named a ruling the author had
   not applied: a removed verdict leaves its number in a field and prints nowhere new
   (`docs/rulings.md`, 2026-11-21). No series detector fires any more: WP-2003 replaced
   `discontinuities` with `SeriesResult.steps`, which calls no step a jump. Item 3's field
   and `SeriesStep.indices` let a caller filter the steps to a subset in one line, and the
   form test, which already prints, is the check built for "does this subset follow one
   curve". The other three detectors are left out for the reasons in the superseded note
   above.
6. **Item 1 — Decided: no `rietx events` line per equation (settled by Claude, 2026-12-08,
   checked blind).** The first author picked the line and its checker picked nothing, and the
   call was first brought to the maintainer. A second pass found rulings the first author had
   not applied. A number is a record field (`docs/rulings.md`, 2026-10-23). Too much
   information is as bad as not enough (2026-11-21). On 2026-11-03 the maintainer reversed a
   summary line that restated metrics the reader already inspects. The line would repeat a
   verdict that `str(result)` in the run directory and item 3's `patterns` field already
   give. A ruling the author missed makes the author adopt the checker's pick (the funnel's
   "by reason" rule, `docs/rulings.md` § Process, 2026-12-04), so nothing is built. A second
   `decision-check` agent, given the evidence without the pick, agreed and called it clear.
   It noted that a printed form verdict could also meet the 2026-11-16 summary-line trigger.
   The alternative was to build it, about an hour, since Mike asked for it in #977.

## Non-goals

- Any change to how a condition resolves (WP-1965's).
- A joint fit's history (none is kept).

## Tasks

- [x] Items 3-6: a `Decided` line each, under the rules named above.
- [x] The subset and its size on `RefinedParametricEquation`, written where the table
      resolves it.
- [x] Whether a detector fired inside each subset, read off the series' own records.
      Decided to print nothing new (decision 5): `patterns` and `SeriesStep.indices` filter
      the steps to a subset.
- [x] The `rietx events` line per equation, pairing events in file order. Decided to
      build nothing (decision 6): `str(result)` and `patterns` already carry it.
- [x] The refusal messages of items 5 and 6 as decided. Item 6's stands unchanged
      (decision 4).
- [x] Tests; the fast count moves by exactly the tests added.
- [x] Skill: the new field's row in the parametric reference, or none and why. None:
      the manual's field table carries it beside `span` and `covariance`, which have no
      skill row either, and an agent reaches it through `parametric_equations`, which
      the generated `api.md` already lists. It names no trap.

## Acceptance

A stored joint-fit result read back without re-resolving names each equation's patterns.
The second clause, that `rietx events` on a parametric run prints one line per equation, was
dropped by decision 6.

## References

- Issues #1621, #977 (comments), #926, #902; WP-1325, WP-1965 (PR #1619).

## Handover log

- **2026-12-08** — (ghostshift runner) item 1 settled, the field confirmed, WP closed. PR #2090.

  The maintainer answered "I don't care" on the new stored field
  `RefinedParametricEquation.patterns`, so Claude's call to add it stands (decision 1). Item 1,
  a `rietx events` line per equation, was settled by Claude as nothing built, on rulings the
  first pass had missed, and a fresh blind check agreed (decision 6). Every task is ticked.

  *Done.* Decisions 1 and 6 recorded; the last task ticked; the acceptance's events clause
  dropped; `main` (`1adfa04ab`) merged in. The merge was clean. GitHub had reported the PR
  conflicting on the generated WP index alone, which its servers cannot merge. The schema
  line stays under 0.63: main is still at 0.63 and 1.14 has not shipped, so the change takes
  a line under the unreleased number and no re-bump.

- **2026-12-08** — (ghostshift runner) items 3-6 decided, item 3 built, item 5's message
  rewritten; item 1 waits on the maintainer. PR #2090.

  A stored joint-fit result now says which patterns each parametric equation applied to, so
  a reader no longer needs the coordinate table to see what a `where=` condition took, and
  can pass the list back to freeze that subset. The refusal of an expression on a glob
  target now names a working declaration for each of its two readings; the old text, if
  followed, silently gave every path one value. Items 4 and 6 keep their refusals, and
  item 2 prints nothing new: a blind check named a code convention and a ruling the first
  picks had missed. Item 1, a `rietx events` line per equation, is a judgement call between
  two reasonable picks and waits on the maintainer; nothing is built for it.

  *Done.* `RefinedParametricEquation.patterns` (schema 0.63 line, manual field row),
  written by `params.parametric.parametric_equation` and both expression branches of
  `JointRefinement._parametric_equations`; `None` for an intermediate. The expression-glob
  refusal in `schemas/parametric.py` names both routes. A stale comment in
  `MultiParameterTable._expand_globs` (the joint fit has had `tie` and `hold` since
  WP-2103) corrected. Decisions 1-6 above, checked blind by `decision-check`.

  *Measured.* Fast selection (`-m "not slow"`), `[dev]` venv, Python 3.12, macOS arm64:
  17318 passed, 497 skipped, 31 xfailed and 1 failed in 980.85 s on `033b42b14`. The
  failure was this branch's: its manual row put `reference/parametric.html.md` 208
  characters over the 50 000 cap. `a16430080` cut the page's opening list of its own
  sections and three wordy rows, and the twin test then passed (1 passed). The branch adds
  three fast tests, two functions and one parametrised row: the touched file collects 177
  fast tests at the merge-base and 180 here, and no other test file changed. Added-test
  cost, local junit, the same machine: 2.87 s for the stored-result fit, 0.03 s for the
  route test. The full selection was not run: no measured number can move, since the
  field is written beside values that are unchanged and the message is a refusal's text.

  *Reader output.* `python -m tests.reader_output` exit 0, the printed text unchanged. The one
  addition is the field `RefinedParametricEquation.patterns` in a joint fit's result;
  the generated `api*.md` files do not list that type's fields and did not change. The
  blind check picked adding it (call A) without seeing the author's pick.

  *Review.* `/code-review high --fix` found one thing and its fix is `f5719b1e7`: passing
  the list back freezes the subset only with `where=None` beside it, since `model_copy`
  does not validate and a leftover `where` still decides membership. Docstring and
  manual row say so. Not generalised: a `model_copy` that leaves both `where` and
  `patterns` set on any declaration is a sibling, and `subset_of` reading `where` first
  is WP-1965's resolution rule, a non-goal here.

  *Generality.* Not dispatched: the branch adds no heuristic and does not touch
  `_audit.py`.

  *Decision for the maintainer (item 1, decision 6).*
  Brought because the author's and the blind checker's picks differ in judgement only
  (`docs/rulings.md` funnel, step 3), and the line would change what `rietx events` prints.

    1. *The decision.* Whether `rietx events` prints one line per parametric equation of a
       joint fit, giving the number of patterns it applied to and its form verdict.
    2. *Why it matters.* A fit writes an event log as it runs; `rietx events` reads that log
       afterwards and prints one summary per run: fits, stages, seconds, how each solve
       ended, which paths were held, first and last Rwp. Mike asked in #977 for a line per
       equation there. Today the log holds nothing about equations. The run directory beside
       it already holds the printed result, which gives each tested equation's verdict "over
       k of n patterns". Chosen badly, either every parametric run's summary carries lines a
       reader skips, or a batch user opens each run's result to find a rejected form. Minor.
    3. *Aim.* Expert builders running many joint fits, who read summaries rather than results.
    4. *Options.* (a) Build it: the end-of-fit event carries each equation's name, target,
       pattern list and verdict, and `rietx events` prints, per equation per fit,
       `  parametric a: phases.0.cell.a over 3 of 5 patterns, form not rejected`. About an
       hour; undone by deleting the line. (b) Do nothing: the result in the run directory and
       the new `patterns` field already answer it. Dropped: a detector column, since no
       series detector writes an event.
    5. *Practice.* Not checked: no other program has an equivalent of the event log that I
       know of (recall only).
    6. *Recommendation.* Close call, lean (a). The crux is whether a batch user reads
       `rietx events` rather than each result; that is an unobserved guess about use. Mike
       asked for it as a user of joint fits, which leans (a). His saying he reads results,
       not the events summary, would flip it to (b).

  *Next.* If the maintainer picks the events line: `fit_end` in `JointRefinement.fit`
  carries `parametric=[{equation, target, patterns, form_rejected}]` (open `data`, no
  `EVENT_SCHEMA_VERSION` bump); `history.aggregate._summarize_run` collects them per
  `fit_end` in file order into a `RunSummary` field; `RunSummary.__str__` prints one line per
  equation; tests in `tests/test_events_aggregator.py`. If he picks nothing, tick the item
  as decided and close the WP.

- **2026-12-01** — created, from the 2026-12-01 issue triage (issue #1621). Checked against
  the tree at `adc4fcd79`: as in Context. No open WP owns it: WP-1965 closes ✅ with #1619
  and names these six as left over; WP-2300 declares series parameters, not a parametric
  subset's record; WP-2106 fits a trajectory, not a subset.
