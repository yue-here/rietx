# WP-2075 — The result records its fit range, and what lies outside it

Milestone: unscheduled · Status: 🔄 2026-12-26 — nothing is left to build unless ruled: DW and the esd factor per fitted run, whose numbers are on #1481 (item 5)
Track: What fires, and what stays silent
Depends on: — (2005 soft: `LOW_ANGLE_UNMODELLED`'s retext points at this field)
Priority: P3 2026-10-31 — a fact the result says less about than it could: the caller chose the cut, but after it nothing in the result says a cut happened or what it removed (42 % of the counts on the issue's planted case, 22.5 % on SRM 1976a)

## Goal

A `RefinementResult` says which part of its file it fitted: the file's range, the limits asked
for and applied, the excluded regions, and the counts on each side. Beside it, a short set of
facts about what lies outside each cut: its share of the counts, its level and slope against
the fitted range, the largest peak-like feature there, and any reflection straddling a range end.

## Context

**Source.** Issue #1219 (mustachefeeling, 2026-10-29), the first of a series of report-only
proposals (#1215-#1218).

**Checked against the tree at d87c8cc91.**
- `RefinementResult` (`schemas/results.py`) has no limits, excluded-region or file-range field.
  The fitted channels are on it (`two_theta`), so the fitted ends can be read off; nothing else.
- The history node does carry the limits (`schemas/history.py:295`,
  `RefinementState.two_theta_limits`), and `project.json` the excluded regions (WP-1033). The
  result alone, as dumped by `model_dump(mode="json")`, carries neither.
- `Refinement.summary()` prints `excluded:` (`refine.py:6362`) and no limits.
- The pdCIF writer (`io/cif/powder.py:172-181`) writes `_pd_meas_2theta_range_*` and
  `_pd_proc_2theta_range_*`, but only when handed the pattern.
- The recipe reader already names a `fit_range` (`io/recipe.py:207`, `payload.fit_range`).
- The whole-pattern DW (`optimize/statistics.py:998`) and the Bérar–Lelann factor (`:1003`,
  `berar_lelann_factor`) run over the fitted array as one sequence, so a channel below an
  excluded band is paired with the first above it. `report/background._pooled_durbin_watson`
  already drops such pairs for the background mask.

**Why the record matters** (the issue's measurement, not re-run). Synthetic cubic perovskite,
capillary, a planted low-angle rise (20× mean background at 5°, 3° decay), cut at 9-22°, three
seeds each. Cut at 9-16°: `LOW_ANGLE_UNMODELLED` fires 12/12 and suggests raising the limit to
22.6°. Cut at 22°: silent 3/3, χ²_red 0.98-1.00, the multi-scale residual scan under its null;
42 % of the file's counts lie below the cut and nothing says so. A limit at the centre of the
last reflection: χ²_red 1.00, half of (420) outside, nothing says so. On public data: SRM 1976a
(limits 20-118.6° of a file starting at 5.50°) has 22.5 % of its counts below 20°, level 2.8× the
in-range median; 11-BM LaB6 660a (2-60° of 0.50-67.0°) has 4.0 % outside and an 11.6σ feature at
62.8° above the upper limit. WP-1517's row 6 saw the same from an agent: it cut past a strong
line and nothing reported it.

**Prior art.** pdCIF separates measured and processed ranges and records excluded regions as
text; rietx's writer follows it. GSAS-II, FullProf and TOPAS keep limits and exclusions in the
project or input file, not in a fit-quality report (the issue's recall; not re-read in triage).
None reports what the cut removed, as far as checked.

**Tiers and rules.** Chunk 1 restates the caller's own act: tier `caller`, a new
`_audit.ROWS` row. Chunk 2 computes facts with no null and no threshold, gated on nothing:
Rule 1's third kind. Its reporting windows (1° at a cut, 3 FWHM for a straddling reflection,
the running-minimum width for "peak-like") are tier 3 and need the maintainer's dated approval.
`fit()` is the only place the full `PatternData` is at hand (`report()` holds no pattern), so
chunk 2 is computed there.

**Decisions for the maintainer.**
- A new `RefinementResult` field is a stored-format change (`SCHEMA_VERSION`).
- Whether `fit_range` shares one type with `ProjectDoc.two_theta_limits` and the recipe's
  `fit_range` (the issue's question 1).
- Task 5 moves every esd on a fit with an excluded region (f multiplies every esd); goldens
  move. Only if wanted.

### Ruled 2026-12-22: a mask over reflections raises no diagnostic (#2488)

mustachefeeling reported an agent that masked sample-environment lines it could have fitted. The
mask took half the channels and half of a reflection that separates two magnetic models, and no
diagnostic changed. The brief to Yue offered four answers: print the number of reflections inside
the cuts on `summary()`'s excluded line, add a warning, require a reason for each region, or do
nothing. His ruling: "this is not something we need to address imo, this is an agent judgement
question". So none of the three is built, and the non-goal below ("any new diagnostic code")
stands. Issue #2488 is closed as not planned, with a public reply.

The ruling did not cover the issue's option 3, a comparison of magnetic models that reports how
much the rivals differ inside the excluded channels. That is mustachefeeling's to decide, and to
open as its own issue.

*Measured at `d3ee6cddd`* (macOS arm64, `[dev]`) on `gsas2_bt1_lamno3_50K.gsas`, the nuclear fit of
`test_acceptance_magnetic_lamno3.py`. The issue does not give its eleven 6° cuts, so these are
eleven of our own (22-28° and every 11.6° after).

| | test's own cut | with eleven 6° cuts | limits 6-70° |
|---|---|---|---|
| channels fitted of 3296 | 2984 | 1654 | 1264 |
| file's counts outside | 12.9 % | 54.9 % | 59.5 % |
| reflections listed inside the cuts | 0 | 205 | 0 |
| reflections listed past the range ends | 8 | 8 | 4 |
| `usable`; diagnostics naming an exclusion | True; none | True; none | True; none |

The first two columns carry the same six diagnostics. `fit_range` lists the reflections inside
each cut, and `summary()` prints the excluded regions and the share of counts.

*A reflection inside a cut does not separate a bad mask from a good one.*
`test_acceptance_extra_peaks.py` masks two holder lines on LaB6. The masks cover (111) and (200),
18.9 % of the counts, and that file's docstring puts the cell 0.6 ppm from the clean fit's. A
warning would fire there too. It would also miss a cut made by `two_theta_limits`: past a range end
the record lists only the reflections the model generated (4 here), which is #1481 item 2.

*Practice.* The powder CIF dictionary defines `_pd_proc.info_excluded_regions` as the excluded
regions "along with a justification of why the data points were not used"
(`tests/data/cif_dictionaries/cif_pd.dic`). rietx's writer gives the regions and no reason. How
TOPAS, GSAS-II and FullProf treat a reason was not checked.

### Plan for the window keywords (2026-12-25)

*The ruling (2026-12-12, #2174):* "`two_theta_limits` on a 2θ scan, `tof_limits` on a
time-of-flight bank (µs), `d_limits` on any pattern. `two_theta_limits` on a bank is refused
before any work, and the refusal names the other two. Scan projects keep their stored field; a
bank's stored state moves its µs window to the new field."

*One authority.* `schemas.pattern.fit_window` takes the pattern, the instrument and the three
keywords, refuses or converts, and returns the window on the pattern's own axis. That is the axis
`PatternData.excluded_regions` and `crop` already use on a bank. Everything below a call carries
`limits` on that axis, and asks for no unit.

| Where the range is carried | What it holds now |
|---|---|
| `Refinement.fit`, `run_stage`, `suggest`, `refine` | all three keywords |
| `JointRefinement.fit`, `refit`, `refine_joint` | all three; a pair is every pattern's, a list has one entry per pattern |
| `Refinement.evaluate`, `SequentialRefinement.fit`, `refine_sequential` | `two_theta_limits` and `d_limits`; each refuses every bank |
| `Project.fit`, `Project.run_stage` | what `fit` takes; a window in the call replaces the project's for that run |
| `plot_result`, `RefinementResult.plot` | `two_theta_limits` and `tof_limits`; a result holds no calibration to convert Å with |
| `RefinementState` (history) | `two_theta_limits` or `tof_limits`; an old bank state is read with its µs moved |
| `ProjectDoc`, `Project.create`, the `.rxt` document, the GUI's routes and panels | unchanged, degrees: a project refuses a bank |
| `FitRange.limits_requested` | degrees 2θ, and for `d_limits` the degrees they became |
| `reflection_table`, `auto_background`, peak picking, indexing, extinction, `plot_pattern` | unchanged: 2θ only, each refuses a bank, and most hold no wavelength |

*What a caller sees.* Two windows for one pattern: refused, both named. Inverted or empty: refused
in `check_interval`'s words. Outside the pattern: refused at the call, with the pattern's range in
the keyword's unit. The other axis's keyword: refused, with the two that fit and the pattern's
range. A window that reaches the pattern and keeps fewer than 10 channels: the compiler's refusal,
as before.

*Settled by Claude, checked blind (2026-12-25).* The checker was given the options without a pick.

- `d_limits` on a scan is Bragg's law at the primary wavelength, with no zero shift: it is how the
  package already writes the d of a measured channel (`_pd_proc_d_spacing`), and with the zero in
  it a repeated fit would cut other channels once the zero had refined. GSAS-II's conversion
  (`G2lattice.Pos2dsp`) takes the zero off, so a competent refiner can disagree. The difference is
  each edge moved by the zero shift. On a bank it is the calibration, TZERO included, so there a
  repeated fit does convert again at the refined values.
- What is stored after `d_limits` is the window it became. The Å typed are not stored.
- A figure's window changes too (Rule 5, *Convention*): it read µs under `two_theta_limits`.
- A lower limit under λ/2 leaves the scan's high-angle end open. d ≤ 0 is refused.
- One pair in degrees, or in µs, over patterns on both axes stays refused.
- A series turns `d_limits` into degrees once, with the instrument it was built with.

### Inherited

- **2026-12-11, from the issue triage: #2174, an axis-neutral name for `two_theta_limits`.**
  On a time-of-flight bank `two_theta_limits` holds flight times in µs, as built; Mike ruled
  that on PR #2135 (item 5), and his PR #2175 (merged 2026-12-23) documents it and makes both
  empty-window refusals name the unit. The rename is the open question. Options on the issue: (a) keep
  the name, documented per axis; (c) add `limits=` in the pattern's own abscissa unit, keep
  `two_theta_limits` as a deprecated alias on a scan, and migrate the stored field. Mike's
  addendum (2026-12-10) proposes instead a window realised as channels once at fit start,
  the request and the realised edges both recorded (this WP's `fit_range`), typed on the
  pattern's own axis or in d, with `two_theta_limits` refused on a bank; the spelling
  (unit-named keywords such as `tof_limits`/`d_limits`, or one keyword with a stated unit)
  left open. **Checked against the tree at `1306c65ac`:** the name is in 33 files under
  `src/rietx/` (247 lines) and 32 lines of `gui/src`; two stored fields carry it,
  `RefinementState.two_theta_limits` (`schemas/history.py`) and `ProjectDoc.two_theta_limits`
  (`schemas/project.py`). Two axis-neutral spellings exist inside the package already: the
  recipe reader's `limits` (`io/recipe.py`) and the bank compiler's `tof_limits=` keyword
  in µs (`model/forward_tof.py`, `compile_tof_model`), which `refine.py` fills from
  `two_theta_limits`. **Why here:** the issue asks for the name before
  `fit_range` lands, so the field is not migrated twice, and this WP's open decision on
  whether `fit_range` shares one type with `ProjectDoc.two_theta_limits` is the same seam.
  The name is a public API name and a stored-field migration, so it is Yue's; held for him
  in the 2026-12-11 triage batch. The axis-neutral window that T-5's joint fit (#2018) needs
  is the case that makes it urgent.
- **2026-12-02, from the issue triage (#1481): this WP's follow-ups, in PR #1480's
  copy of this file.** Mike's issue lists what PR #1480 leaves: `signal_cutoffs` where
  the caller ran it (a design call), reflections past a range end (2 listed against
  about 40 on 11-BM LaB6 above 60°), `fit_range` on joint and replayed results, three
  review notes, and item 5, Durbin-Watson and Bérar-Lelann per contiguous fitted run.
  Item 5 is measured on the issue (2026-11-25, `bacb7d58b`): per-run factors only lower
  esds, by 0 to 1.3 % on SRM 1976a and SRM 660c, and d moves 0 to −1.1 %, every arm
  below Hill-Flack's Q. Its two questions (build the per-run form; does a data seam
  break a run) wait on the maintainer. PR #1480 keeps this WP 🔄 and its status line
  names #1481. Checked against the tree at `e63ea4931`: `RefinementResult` has no
  `fit_range` yet, so none of the items can start before #1480 merges.

## Non-goals

- `LOW_ANGLE_UNMODELLED`'s suggestion and help text: WP-2005 (a `suggestion=` site, in its
  batch).
- Any new diagnostic code, threshold or change to what is fitted (kept by the ruling of
  2026-12-22, § Context).
- The residual-structure rows at a cut's edge (#1215): the residual-structure WP.

## Tasks

- [x] `RefinementResult.fit_range`: file range and point count, limits requested and applied,
      excluded regions declared and applied, counts in the file and in the fitted channels.
      JSON round-trip; `_audit` row at tier `caller`; `SCHEMA_VERSION` as ruled. (2026-11-09:
      `schemas.results.FitRange`, built by `report.fit_range.fit_range_record` in `_fit_pass`;
      the schema rule is WP-1117's, so it joins 0.62, the version in flight since v1.12 shipped
      0.61; `tests/test_fit_range.py`.)
- [x] `summary()`'s protocol block prints one line from it (in place of, or beside,
      `excluded:`, as ruled). (2026-11-09: beside it, the reversible choice, until ruled;
      `FitRange.line()`; the NAC termination golden gains the line.)
- [x] Chunk 2 facts, computed in `fit()`, on `fit_range` or a sibling field: per excluded band
      and range end, the share of counts outside, level and slope ratio against the in-range
      median, the largest peak-like feature beyond, the fitted background's slope at the edge,
      reflections predicted in excluded bands, reflections within 3 FWHM of a range end with
      the fraction of profile outside, and `signal_cutoffs` where the caller ran it.
      (2026-11-09: on `fit_range.outside`, one `OutsideSpan` per unfitted stretch,
      `report.fit_range.describe_outside`; "peak-like" is the excess over
      `background_envelope`, whose window is already ruled, so no third window; the two
      reporting windows `CUT_WINDOW_DEG` and `STRADDLE_FWHM` enter at tier 3 awaiting approval.
      Not done: `signal_cutoffs`, since `fit()` has no channel that says the caller ran it — to
      the follow-up issue.)
- [x] The pdCIF writer reads the range from the result when no pattern is handed.
      (2026-11-09: `io/cif/powder.py`, the measured count and range and the unfitted
      stretches from `fit_range`; no `_inc`, the grid not being at hand.)
- [x] The reflections past a range end (#1481 item 2). `OutsideSpan.reflections` stops at the model's
      generation margin (`REFLECTION_MARGIN_DEG`): 2 listed on 11-BM LaB6 660a above 60°, where 40 lie.
      (2026-12-26: the list stays, its three descriptions say what its length is not, and they name
      `reflection_table(two_theta_limits=)`, which lists them all.)
- [ ] Optional, only if ruled: DW and the Bérar–Lelann factor per contiguous fitted run, as
      `_pooled_durbin_watson` already does; goldens re-pinned under the root rule.
- [x] Tests: the issue's C7 cut at 22° and C8 limit at the (420) centre; a fit with no limits
      prints equal ranges; SRM 1976a and 11-BM LaB6 660a with their acceptance limits.
      (2026-11-09: `tests/test_fit_range.py` — C7 at all five cuts, C8 at 0 and −0.5 FWHM;
      one row each in `test_acceptance_srm1976a_texture.py` and `test_acceptance_capillary.py`
      on the suites' own fits.)
- [x] Skill: the reference row for `fit_range` if an agent reads it to judge a cut; else none.
      (2026-11-09: none. `summary()` prints the range line, and the package's own output is
      the cheapest place that holds it, WP-1338.)
- [x] The fit window's unit-named keywords, as ruled 2026-12-12 (#2174): `two_theta_limits` on a
      2θ scan, `tof_limits` on a time-of-flight bank (µs), `d_limits` on any pattern.
      `two_theta_limits` on a bank is refused before any work, naming the other two. Scan
      projects keep their stored field; a bank's stored state moves its µs window to the new
      field. Tests for the refusal and both migrations.

## Acceptance

C7 at every cut reports the excluded band's share and level; C8 at 0 and −0.5 FWHM reports the
straddling reflection; a clean uncut fit reports file range = fitted range and nothing else;
the field round-trips through JSON.

```sh
.venv/bin/python -m pytest tests/test_result_rows.py tests/test_summary_deliverables.py -n auto --dist loadgroup
.venv/bin/python -m ruff check src tests examples
```

## References

pdCIF dictionary (`_pd_meas_2theta_range_*`, `_pd_proc_2theta_range_*`,
`_pd_proc_info_excluded_regions`); Durbin & Watson 1950/1951; Bérar & Lelann 1991, J. Appl.
Cryst. 24, 1. Issue #1219; WP-1517 row 6; WP-1033 (the fitted mask).

## Handover log

- **2026-12-26 (the reflections past a range end)** — The result still lists only the reflections a cut
  touches, and now says so. A ghostshift runner, branch `leftovers-1226`.
  - *What a reader took.* Nothing prints the list, so only a reader of the object sees it. The manual warned
    about an empty list and not about a short one, and the help entry named no reach at all, so 2 read as the
    number of lines above 60°. `reflections_searched` beside it did say 60.0 to 60.5°.
  - *Settled by Claude, on a blind check's pick.* The docstring, the manual and the help entry say the length is
    no count, and name the call that lists the whole stretch with intensities:
    `ref.reflection_table(two_theta_limits=(lo, hi))`, held by a test. The other choice was to list the
    stretch in every result. It needs a second compile over the file on every cut fit (54 to 141 ms, on fits of
    1.8 to 10.6 s, other runners on the machine), which can refuse where a table ends before the file does. On lab
    fluorapatite fitted 20-60° of 15-130° it lists 542 where 4 are listed, 86 kB on a result of 248 kB, and nearly
    every row says that all of the line is outside.
  - #1481 item 2 can be answered with that call. The comment is not posted.
  - *Gates:* in WP-2115's entry of the same day.
  *Next:* task 5 only if ruled.

- **2026-12-26** — looked at for closing and kept open, docs only, by a ghostshift runner on `closing-1226`. The entry
  below names #1481 item 2 as next, and no box held it, so it is a task now. `signal_cutoffs` (item 1) needs a design
  call and stays on the issue.
  *Next:* that task. Task 5 only if ruled.

- **2026-12-25** (joint and replayed results, #1481 item 3) — Each pattern of a joint fit now says
  which part of its file it fitted, and so does a replayed step. A ghostshift runner, on branch
  `joint-range-1225`.
  - `PatternResult.fit_range` is the single fit's record under the single fit's name, on the class
    that holds a joint result's other per-pattern facts. The joint top level stays `None`, as
    `sigma_rule` and `absorption` do. `for_pattern` carries it, and a CIF written from a joint
    result with no pattern states the measured range.
  - A joint fit of one pattern gives the single fit's record to 1e-6, reflections and spans
    included (`tests/test_joint_fit_range.py`).
  - `rx.replay` gives the record of the fit that made the step, by the check the GUI's redrawn step
    already used: the step's R_exp must come out of the channels drawn. It is `None` on an edit
    node, and on a step older than `RefinementState.excluded_regions` whose channels differ now.
  - A bank has none in a joint fit, as alone: the record's fields are in degrees 2θ. A record in µs
    needs new field names, and time of flight is Mike's.
  - *Gates* (Windows, Python 3.12, `[dev]`, other runners on the machine): joint, result, replay, history,
    exporter, GUI server and tree-wide files, all rows: 5036 passed, 4 skipped, and one page over its size cap.
    With the page cut, the manual, docs and new test files: 222 passed, 1 skipped, strict build included. On the base,
    9 of the 10 new tests fail. `tests.reader_output` prints the same as the base. No full suite ran.
  *Next:* #1481 items 1 and 2, and task 5 only if ruled.
- **2026-12-25** — The fit range now has one keyword per unit, as ruled on 2026-12-12 (#2174).
  A time-of-flight bank takes `tof_limits` in µs, any pattern takes `d_limits` in Å, and
  `two_theta_limits` on a bank is refused before any work with the other two named. A ghostshift
  runner, on branch `fit-limits-1225`. The plan above has the entry points and the calls settled.
  - An old history of a bank opens with its µs moved to `RefinementState.tof_limits`, and replays
    the same channels to the bit (`tests/test_fit_window.py`). `project.json` is unchanged, since a
    project holds no bank. The key is under schema 0.64, which no release carries yet.
  - A fit by `d_limits` equals the fit by the degrees they become, bit for bit.
  - The generality reviewer read the audit rows: the seven defaults hold. Its text fixes, and a
    refusal of `d_limits` wholly under λ/2, are in.
  - A range outside the pattern is now refused at the call on a scan too, with the pattern's range.
  - Open for Mike: whether a joint fit of a scan and a bank should take one pair of each keyword.
    It is refused today, and a list with `None` does the job.
  - Open for the maintainer, minor: the Å typed are not stored, only the range they became. A
    stored request needs a new field name.
  *Next:* task 5 only if ruled.
- **2026-12-23** — On a time-of-flight bank, the documentation of the fit window now says it is in
  µs, and an empty window is refused with its unit and range named. Mike's PR #2175 merged on
  2026-12-23 through #2561. No behaviour moved. The keyword task stays open: `two_theta_limits`
  still holds flight times on a bank until `tof_limits` and `d_limits` exist (ruled 2026-12-12), and
  issue #2174 stays open with it. Entry from that merge round, docs only (PR #2567).
  *Next:* the keyword task, then task 5 only if ruled.

- **2026-12-23** — the tests WP-2374 found missing for the fit-range record are written, by a
  ghostshift runner (PR #2557, tests only). The numbers this record gives for what lies outside
  a cut are now checked against answers worked out by hand: the share of a reflection beyond the
  cut, each stretch's level, the range searched for reflections, and the percentage in the
  summary line. Nothing was found wrong in the code.
  *Done.* The note's 14 planted errors in `report/fit_range.py` and its one in
  `FitRange.line()` were planted again on main at `8ca0f1d03`. All 15 still passed
  `tests/test_fit_range.py`, and each now fails a test there. `fraction_outside` is compared
  with the numerical integral of `pseudo_voigt`, the line the model draws, at η = 0, 0.3 and 1
  to 1e-10. The levels, the searched range, `excluded_applied` and the percentage are read on a
  pattern of flat steps, with no fit. The note is taken out of `### Inherited`.
  *Next:* unchanged. Task 5 waits on a ruling, and the window keywords (#2174) are to build.

- **2026-12-22** — Yue ruled on issue #2488, recorded by a ghostshift runner in PR #2518, docs only.
  A fit whose masks hide many reflections will go on saying nothing about it, because whether a
  mask is right is a judgement for whoever drives the fit. The ruling, its options and the
  measurements are in § Context; the inbox entry that held them is gone. No task was added or
  removed. Next: unchanged, the 2026-12-15 entry's list.
- **2026-12-15** — the follow-ups from the maintainer's last two reviews of PR #1480 (round 3,
  2026-12-07; round 4, 2026-12-12), recorded after the merge of 2026-12-13, docs only.
  Two facts were missing from this log. A time-of-flight bank's fit records no fit range: the
  record is in degrees 2θ, a bank's cuts are in microseconds, and the empty record is the honest
  answer until the record has a bank's own axis. And the record ships in 1.14 at schema 0.63,
  not at 0.62 as task 1's note and the 2026-11-09 entry say (1.13.0 shipped 0.62 without it).
  Of the 2026-11-09 entry's four questions, three are answered; task 5 and the keyword task are
  what is left.

  *Done on PR #1480, recorded here.*
  - `Refinement._attach_fit_range` returns before building the record when the pattern has no
    2θ axis, so `RefinementResult.fit_range` is `None` on a bank's fit (merge `4318b9473`).
    Before the guard every bank fit raised `ValueError` from `PatternData.tt()` once #1548's
    banks reached the branch. `test_a_time_of_flight_bank_records_no_fit_range`
    (`tests/test_fit_range.py`) fails on the unguarded code with that error.
  - The help entry, `docs/docs/reference/fit-range.md` and the `FitRange` docstring name a
    bank's fit among the `None` cases, and say 0.63 (`09e2fdb12`). `docs/contracts/schema.md`
    lists the field under 0.63.

  *The 2026-11-09 questions* (the maintainer's notes on PR #1480 of 2026-11-17, read in his
  round-3 review):
  - (a) answered 2026-11-17 and 2026-11-22 (the 2026-11-25 entry).
  - (b) the `fit range:` line stays beside `excluded:`, accepted 2026-11-17.
  - (c) plain `(lo, hi)` tuples, as `schemas/project.py` uses, settled 2026-11-17.
  - (d) task 5 went to #1481 as a measure-first item on 2026-11-17 (measured 2026-11-25, see
    `### Inherited`). It stays unticked, built only if ruled.

  Next:
  1. The keyword task, and with it the question the maintainer's round 4 attached to it: once
     `d_limits` exists, a caller on a 2θ scan can ask for the window in Å, while
     `FitRange.limits_requested` is documented in degrees 2θ. The task should say what the field
     holds then. 1.14.0 shipped on 2026-12-16 with `FitRange` at schema 0.63, so the field is
     now stored in saved results, and a rename or a change to its unit is a change to a shipped
     field. A rename moves the schema number, and a result saved at 0.63 must still load with
     its old key read under the new name, as `results._fold_renamed` does for earlier renames.
     Whether to rename it is the maintainer's question and stays open.
     The addendum on #2174 asks that the request and the realised edges both be recorded, which
     this record's `limits_requested` and `limits_applied` already are on a scan.
  2. Then the record on a bank. With `tof_limits` in place, a bank's window has a stated unit,
     so `fit_range` could be recorded on the bank's own axis rather than left `None` (#1481).
  3. Task 5, only if ruled.

- **2026-12-12** — Yue's ruling on #2174, recorded on his word, docs only. The fit window
  takes option (c), unit-named keywords: `two_theta_limits` on a 2θ scan, `tof_limits` on a
  time-of-flight bank (µs), `d_limits` on any pattern. `two_theta_limits` on a bank is refused
  before any work, and the refusal names the other two. Scan projects keep their stored field;
  a bank's stored state moves its µs window to the new field. His reason: for an agent it is
  the less nuanced shape. The keyword states its numbers' unit, a wrong keyword is refused at
  the call with the fix named, and a stored window reads without looking up the pattern's
  axis. Rejected: (a) keep `two_theta_limits` everywhere; (b) one axis-neutral `limits=` in the
  pattern's unit. The build is the last task. Next: that task, beside `fit_range`, so the
  stored window is migrated once.

- **2026-11-25** — review fixes (the maintainer's review of 2026-11-24, PR #1480).
  - `summary()` prints the `fit range:` line only where `fit_range.outside` is non-empty. An
    uncut fit, or one that lost only σ ≤ 0 channels, prints none.
  - `OutsideSpan.reflections` is `None` where no reflection list was read, and a list wherever
    `fit` or `run_stage` read one.
  - The two acceptance rows are tiered `identity` and `characterisation`.
  - A test now holds the spans, the fitted channels and the σ ≤ 0 channels to a partition of the
    file.
  - Question (a) is answered: `CUT_WINDOW_DEG` was approved 2026-11-17 and `STRADDLE_FWHM`
    2026-11-22. So `test_an_audited_row_carries_its_evidence` is green, and the 2026-11-09
    Gotcha and its first Next step are done. Questions (b) to (d) and task 5 still wait.

- **2026-11-09** — ghostshift runner, PR #1480; follow-ups in issue #1481.
  A fit's result now says which part of its file it fitted. It records the file's range, the limits
  and excluded regions as asked and as applied, and the counts on each side. For every stretch the
  fit left out, it also records that stretch's share of the counts, its level and slope against the
  fitted range, its largest excess over the background envelope, and the reflections the model put in
  it or across its edge. `summary()` prints one line from it. The pdCIF writer reads it when no pattern
  is handed. The issue's cases come out as #1219 measured them. On family A cut at 22°, 44 % of the
  counts lie below the cut, at 1.3× the in-range median at the cut and 20× at the file's start. A
  limit at the (420) centre puts 47 % of that reflection outside. SRM 1976a has 22.5 % below 20°.
  11-BM LaB6 660a has an 11.6σ feature at 62.8°. Nothing reads any of it to decide anything.

  *Done.* `schemas.results.FitRange` / `OutsideSpan` / `ReflectionOutside` (schema 0.62, WP-1117's
  rule, beside the other 0.62 entries); `report/fit_range.py` (`fit_range_record`, chunk 1;
  `describe_outside` + `model_reflections`, chunk 2); `Refinement._attach_fit_range`, called by
  `fit`'s pass and by `run_stage` (the review found `run_stage` dropped the record); the summary line
  beside `excluded:`; `io/cif/powder.py`; `_audit` rows: `RefinementResult.fit_range` (action,
  `caller`), `report.fit_range.CUT_WINDOW_DEG` = 1.0 and `STRADDLE_FWHM` = 3.0 (tier 3, `grounds`
  written, `approved` absent). The record also carries the two widths it was read with
  (`cut_window_deg`, `straddle_fwhm`), from the generality review's finding 7. "Peak-like" is the
  excess over `background_envelope`, whose window is already ruled, so it adds no third window.
  WP-2005's `### Inherited` names the field for its retext. Nothing of `LOW_ANGLE_UNMODELLED` changed.

  *Measured* (arm64 Mac, `[dev]` venv). The lane's own family-A pattern (perovskite from
  `tests/planted_series.py`, capillary, λ 1.5406 Å, 5-130° at 0.01°, seed 7) gives these below-span
  values per cut:

  | Cut | Share | At cut | Far | Slope (/°) |
  |---|---|---|---|---|
  | 9° | 0.268 | 7.89 | 19.35 | 0.271 |
  | 11° | 0.323 | 4.71 | 19.41 | 0.245 |
  | 13° | 0.358 | 3.05 | 19.48 | 0.182 |
  | 16° | 0.392 | 1.92 | 19.55 | 0.100 |
  | 22° | 0.437 | 1.32 | 19.69 | 0.053 |

  - C8: `fraction_outside` of (420) is 0.471 at its centre and 0.862 at −0.5 FWHM.
  - SRM 1976a: share 0.225, at the cut 2.80×, far 5.71×, slope at the cut −0.013/° (flat to falling; not asserted).
  - LaB6 660a: below share 0.0097; above share 0.030, peak 11.6σ at 62.82°, 2 reflections listed.
  - Cost: 20 000 reflections across 6 spans on a 72 500-channel file take 0.05 s (review probe).

  Tests:
  - `tests/test_fit_range.py`: 16 tests.
  - `tests/test_exporters.py`: +1.
  - One row each in `test_acceptance_srm1976a_texture.py` and `test_acceptance_capillary.py` (slow).
  - Fast selection, arm64 Mac, `[dev]`, through `serial.py` and `testslot.sh` (alone, `-n 4`) at
    f1713917a: 5 failed, 14355 passed, 415 skipped, 32 xfailed in 10:13.
    - One failure is red by design (Gotchas).
    - The other four were this branch's misses, fixed in cbc6af89b and re-run file by file green:
      the help entry, the API partition, the stale skill API index, and the validation-matrix
      rows for the two acceptance tests. The API partition is now met by a § Fit range section in
      `reference/result.md`. Deferring the names failed once main's `DEFERRED_CEILING` fell to 36.
    - No `main` baseline was measured, so the added-test delta is CI's to read.
    - The full selection did not run. The workstation was not answering, and only the two acceptance rows
      above could move, run on their own: 1 passed each.
  - After merging origin/main at 2026-11-09T01:2xZ, the touched selection was re-run: 1111 passed,
    1 failed (the red-by-design row). The selection was `test_fit_range`, `test_exporters`,
    `test_audit_table`, `test_help`, `test_manual_api`, `test_skill`, `test_skill_cli`,
    `test_validation_matrix` and `test_docs_consistency`. The manual builds under `-W`.
  - CI lint, run locally: ruff, `tests.skill_caps`, `tests.skill_surface` and `tests.audit_delta`
    all exit 0 (3 rows added, 0 new at `unaudited`). Vale shows 0 errors. `tests.reader_output`
    exits 0.

  Lanes: one, `lane: tests C7 C8 SRM LaB6 ~25` (22 tool uses). `session_usage.py lanes` found no lane
  dispatch in this session's transcript, so no trial row went to `process.md`.

  *Review.* `/code-review` could not be pointed at this worktree from a ghostshift runner, so an Opus
  subagent reviewed the branch diff. It found:
  - (1) a cut-free result without its pattern lost `_pd_meas_2theta_range_inc`: fixed.
  - (2) `run_stage` dropped the record: fixed.
  - (3) `reflections_searched` is approximate: documented.
  - (4) `_pd_meas_number_of_points` may exceed the loop's rows: documented.
  - (7) ratios on a non-positive reference: now `None`.
  - (8) declared peaks are not listed: documented.
  - Declined: (5) and (6). These were to carry channel indices from chunk 1 to chunk 2 and to share
    `_runs` with `io/cif/powder.py`. Both are simplifications with no effect on behaviour.

  *Generality* (the judge's verdicts, condensed; its full tables are in the PR body):
  - `RefinementResult.fit_range` **holds** at `caller`.
  - `CUT_WINDOW_DEG` **weak**. It found no failure case, and a fixed 1° is a fraction of a FWHM on
    11-BM but 1-3 FWHM on a broad neutron or nanocrystalline pattern, where one reflection's flank sets
    the level and slope. It was also not on the record; it now is.
  - `STRADDLE_FWHM` **holds**, and could move to tier 1 once the cap is recorded (done) and a
    completeness test exists. It noted the listing ignores intensity; that went to #1481.
  - "Peak-like" **fails as worded**. The raw envelope is biased low, and the largest of N channels
    reads several σ on a featureless span. The docstring now says it is a location, not a detection.
    The debiased envelope went to #1481.

  *Gotchas.*
  - `test_audit_table.py::test_an_audited_row_carries_its_evidence` is red by design until the
    maintainer writes `approved` on the two tier-3 rows. Never revert them to `unaudited`.
  - Past a range end, the model generates reflections only within `REFLECTION_MARGIN_DEG`, so an
    empty list there means nothing further out (#1481 item 2).

  *Questions for the maintainer* (also in the PR body):
  - (a) The dated approval, or a retier, for `CUT_WINDOW_DEG` and `STRADDLE_FWHM`. (Answered:
    `CUT_WINDOW_DEG` approved 2026-11-17, `STRADDLE_FWHM` 2026-11-22.)
  - (b) Should the summary line replace `excluded:`? It now sits beside it.
  - (c) Should `fit_range` share one type with `ProjectDoc.two_theta_limits` and the recipe's
    `fit_range`? It now uses plain tuples (#1219 question 1).
  - (d) Task 5, DW and the Bérar-Lelann factor per contiguous fitted run, moves every esd on a fit
    with an excluded region. It is not built, as the WP says, only if ruled.

  Next: the maintainer's rulings, in this order:
  1. (a), which turns the one red test green.
  2. (b) and (c), each a small edit.
  3. Task 5, only if ruled, with goldens re-pinned.

  Then #1481's items. Item 2 (reflections over the whole span) is the cheapest, and the one an agent
  judging a cut would most miss.

- **2026-10-31** — created from the issue triage (#1219). No open WP owns a fit-range record:
  WP-1033 (✅) made limits and exclusions selectable and owns `project.fitted_mask`; WP-1517 (⬜)
  measures steers and names this case without a home; WP-2005 takes only the
  `LOW_ANGLE_UNMODELLED` retext.
