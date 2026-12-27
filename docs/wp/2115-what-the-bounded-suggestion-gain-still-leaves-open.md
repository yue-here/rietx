# WP-2115 — what the bounded suggestion gain still leaves open

Milestone: unscheduled · Status: ✅ 2026-12-26 — the five items, the two timings and the `summary` sentence are settled; closes issue #1392
Track: What fires, and what stays silent
Depends on: 1998 (closed 2026-12-22; its PR #1383 landed the bounded gain these questions are about)

## Goal

`Refinement.suggest`'s bounded score agrees with what a stage would do in the four places it can still
differ, or each difference is ruled and written down.

## Context

**Source.** Issue #1392, from WP-1998's review and generality check. PR #1383 makes `suggest` score each
held parameter by the gain it can reach inside its bounds, and makes `SuggestionResult.best_or_none`
return `None` when ΔBIC refuses the top group. That PR merged on 2026-12-22,
and every function named below is on main at `d3ee6cddd`. None of the four is measured.

1. **A floored partner is dropped before grouping.** A candidate enters a group only if its own
   one-parameter bounded gain clears the noise floor. A parameter on its floor that cannot help alone, but
   could move inward to compensate for a collinear partner, is dropped before the tie test runs. So the
   group's joint bounded solve (BVLS) never sees it. No test covers this. (`build_suggestion`, the
   `survivors` filter.)
2. **A bounded group is still charged for every member.** `CandidateGroup.delta_bic` charges `len(members)`
   parameters. When the bounded solve leaves a member on its bound with zero step, the group reaches what
   fewer parameters reach, and it pays ln N_eff more per pinned member (about 6.9 at N_eff = 1001). Whether
   a freed parameter that stays on its bound counts toward k is a model-selection question. Practice has
   not been read for it, so read it before ruling (`_predicted_delta_bic`, `_bounded_group`).
   WP-2350 (2026-12-22) made the unbounded form common: a tie now takes in a twin the free parameters
   absorb, and pays for two where the data see one direction. NAC's CaF₂ occupancies are +4.3 each
   alone and −1.5 as a pair, and freeing either realised +1.1.
3. **The group shortcut and the unbounded gain solve slightly different problems.** `_bounded_group` checks
   whether the minimum-norm step lies inside the box, using every member's projected column.
   `one_parameter_gains` computes the unbounded joint gain after dropping columns it finds absorbed. On a
   near-identity tie the two can disagree about which columns take part. `min(gain, reach)` keeps the
   reported gain from going above the unbounded one, but the bounded solve can run when it is not needed,
   or be skipped when it is.
4. **`gradient` and `bound_limited` can disagree on direction.** `bound_limited` comes from the sign of the
   step with the free block re-solved. `ParameterCandidate.gradient` is the unprojected 2·Jᵀr. Where the free
   block has not converged, the two can have opposite signs. One option is a projected-gradient field beside
   `gradient`. That field is reader output, so it goes to the maintainer before merge.

5. **`top_n` cuts groups without saying so** (from WP-2350, 2026-12-22). The default is 5. On NAC, 29
   candidates are scored and 13 are in a list, because 16 of 21 groups were cut. Only `n_evaluated` shows
   it, by subtraction. The convention is `build_report`'s: its `top_n` stores `n_regions_total`, and its
   summary says what the rest carry (`report/layer0.py`). So count the cut groups in `summary`. A field's
   name, if one is added, is the maintainer's.

**Also noted, with no behaviour change.** `SuggestionResult.summary` does not name a lower group that ΔBIC
admits. (`Refinement.summary()`'s `next:` line did. WP-2350 replaced it with a count on 2026-12-09 and
removed the count on 2026-12-22, by the maintainer's rulings.) `one_parameter_gains` and `block_projection_r2` each
rebuild the free block's QR. `_scaled` duplicates `statistics._column_in_range` so that it can return the
scale factor.

**Tier.** Item 2's rule, if it changes, is a model-selection choice, so it names its source or its measured
families. Items 1, 3 and 4 are arithmetic. Item 5 is a count.

## Non-goals

- A new suggestion family, or what `suggest` proposes beyond its current candidates.

## Tasks

- [x] A test for item 1: a floored partner collinear with a helpful parameter, showing whether the group's gain is short of a real stage's.
- [x] Item 2: read what practice charges a parameter at a bound, and rule whether a pinned member counts toward k.
- [x] Item 3: one set of columns for the shortcut and the gain.
- [x] Item 4: construct the sign disagreement, then decide on a projected-gradient field.
- [x] Item 5: `SuggestionResult.summary` counts the groups `top_n` cut.
- [x] The two efficiency points, each with a timing, and the `summary` sentence. (2026-12-26: one QR of the
      free block; one function for the scaled column; no sentence added.)
- [x] Skill: none. No neighbour landed, and no skill row reads `gradient`.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_suggest.py
.venv/bin/python -m tests.reader_output    # exit 0, or the change goes to the maintainer
```

## References

- Issue #1392; WP-1998; Stark, P. B. & Parker, R. L. (1995). *Comput. Stat.* 10, 129-141 (BVLS).

## Handover log

- **2026-12-26 (closed)** — `suggest` factors the free parameters' columns once. Its sentence stays as it
  is. By a ghostshift runner, branch `leftovers-1226`.

  *The QR.* `build_suggestion` factored the free block for the gains, for the absorption, for itself and
  again for each tie. `one_parameter_gains` and `block_projection_r2` now take that basis (`basis=`), and no
  number moves by a bit (`test_build_factors_the_free_block_once`). *Measured* (Windows 11, Ryzen 3900X, Python
  3.12, `[dev]`, seven calls each, the machine at 93-100 % load with three other runners, so read the ranges):

  | Fit | Rows × columns, free | `suggest` before → after | scoring part before → after |
  |---|---|---|---|
  | fluorapatite, lab | 5 751 × 51, 34 | 349-423 → 229-351 ms | 98-127 → 32-64 ms |
  | LaB₆, 11-BM | 116 001 × 28, 18 | 6.6-7.6 → 6.0-7.3 s | 1.19-1.76 → 0.59-1.10 s |

  The rest of a call is the Jacobian. *`_scaled`* took 0.6 to 1.0 ms on the first fit and 7 to 23 ms on the
  second, so it is no cost. It is now `statistics._scaled_column`, and `_column_in_range` reads it.

  *The sentence: nothing added.* Settled by Claude, and a blind check picked the same. The line of
  `Refinement.summary()` that it was compared with is gone, by the maintainer's rulings on WP-2350.
  The sentence is true as printed: it speaks of the leader alone. `groups` lists every lower group with its
  own `delta_bic`, and the manual says such a group is not promoted. The other choice was to append a count of the
  lower groups ΔBIC admits. The ruling of 2026-12-22 was given on `Refinement.summary()`, so it is support
  here and not the ground.

  *Gates* (branch `leftovers-1226`, three changes together; Windows, Python 3.12, `[dev]`, other runners on the
  machine): the touched files, all rows, with the docs, manual, skill and audit files: 562 passed, 1 skipped, and 840
  passed, 2 skipped, 24 xfailed. ruff and Vale: 0 errors. `tests.reader_output` prints the same as the base
  `575ae43a26`. No full suite ran.

  *Next:* none.

- **2026-12-25 (items 2 and 4)** — A tie is still charged for every member, and `gradient` now
  points the way its own row's gain does. By a ghostshift runner, branch `leftovers-1225`. Both calls
  are settled by Claude, with a blind check agreeing.

  *Item 2, no change to the number.* A member its bound stops counts toward k. The ground is Rule 5,
  Convention: the prediction is documented as comparable with `compare_freed`, which charges what the
  fuller model states and says that this errs towards the restricted one. Leaving the member out
  would make the prediction about ln N_eff (roughly 7) kinder than the refit it predicts. *Practice:*
  lmfit charges every varied parameter, bounded or not (`minimizer.py`, read). lme4 takes the model's
  own count (recall). Lai & Gao (2023, *Mathematics* 11, 2130) say the regular BIC picks under-fitted
  mixed models where a variance is zero, and propose a fractional count from a chi-bar-squared
  mixture. A tie is a list of alternatives, and each member carries its own ΔBIC at k = 1.

  *Item 4, a change to the number and no new name.* After a fit no sign disagreed, over 15 to 26
  candidates on three plans of the test fixture. With the scale then set 10 esd high, 9 of 21 did:
  `lor_size`, stopped by its floor, had a `gradient` that said it wants to grow. All were under the
  noise floor or absorbed. `gradient` is now the slope with the free parameters re-solved, as
  every other number on the row is read. The premise that this goes to the maintainer is stale: since
  2026-11-22 a change to a result field is settled in its PR, and only a new name is his. The
  runner-up kept 2·Jᵀr and said so in the manual.

  *Left alone.* A free parameter sitting on its bound is re-solved as if it could pass it. With
  `lor_size` free on its floor and the peaks too broad, `instrument.profile.x` reads as absorbed.
  A stage holds that width too (`INSTRUMENT_WIDTH_HELD`), so the answer matches what a stage does. No
  other pair was tried.

  *Next:* the two timings and the `summary` sentence.

- **2026-12-25** — `suggest` now says how many groups it cut, and the gain of a tie no longer depends on
  the units of its members. The question about a parameter left out of a tie because it sits on its bound
  is answered: leaving it out is right. By a ghostshift runner, branch `fractions-1225`.

  *Item 1, no change to the code.* `q` wants to grow. `p` is on its floor with nearly the opposite column,
  so alone it could only help by going below the floor. A group is a list of alternatives ("free one"), and
  freeing `p` alone gains nothing, so it is no alternative. `q`'s gain equals a stage freeing `q` to 1e-8.
  A stage freeing both gains more, 0.1 to 30 % in six synthetic mixes, and the next call with `q` free scores
  exactly that difference for `p`. `p` is listed in `bound_limited` meanwhile, and the manual's row says to ask
  again. Where every member sits on its bound and faces out, the joint gain is zero too, since that point is
  the bounded problem's minimum.

  *Item 3, a defect.* The unbounded joint gain solved least squares on the columns in their own units, and
  the bounded one on unit-norm columns. Least squares cuts its rank relative to the largest column, so on
  400 rows a pair 1e13 apart in size was read as one parameter: the pair gained 726 where one member alone
  gained 892 and the pair 1683. The cut grows with the rows, so about 1e11 on a long pattern. Both
  now read one set of unit-norm columns (`statistics._group_columns`). On five states of the test fixture,
  43 groups, no membership changed and no gain moved by more than 4e-15 of itself.

  *Item 5.* The summary's tail reads "16 lower group(s) past top_n", only where some were cut. No field.

  *Next:* item 2 (read what practice charges a parameter at its bound), item 4 (a field name, the
  maintainer's), the two timings.
- **2026-11-05** — created, from the 2026-11-05 issue triage (issue #1392). Checked against PR #1383's WP file and `strategy/suggest.py` at `541f0daf7`: the issue's four questions are about code that lands with that PR, so they were read, not run; no open WP owns it: WP-1998 closes in #1383, and WP-2004 owns the report's thresholds and not `suggest`. Next: item 1's test, since it is the only one that could show a short gain.
