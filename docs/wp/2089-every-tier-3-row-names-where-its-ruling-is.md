# WP-2089 — Every tier-3 audit row names where its ruling is recorded

Milestone: generality · Status: ✅ 2026-12-02 — 41 tier-3 rows given a direct pointer to their ruling, 32 in PR #1892 and the TOF track's 9 in PR #PRNUM; no CI check
Track: The audits
Depends on: 2002

## Goal

Every tier-3 row in `src/rietx/_audit.py` names a WP, an issue or a `docs/` path where its
ruling is recorded. A reader reaches the ruling from the row without knowing which batch a
label such as "B12" belongs to.

## Context

Issue #1629 item 1 asked whether every tier-3 row must name where its alternatives are
recorded, as a check in `tests/test_audit_table.py` with a shrink-only baseline. Yue asked on
2026-11-29 whether the rows are traceable now. The trace, on `origin/main` `f8ebb95b0`:

- 177 tier-3 rows. 49 name no `WP-NNNN`. 32 name no WP, no `#NNN` and no `docs/…md` path.
- All 32 are traceable by hand. 27 cite a WP-2002 batch label (B2, B4, B9, B10, B12) or a
  "sixth/seventh/eighth round" with a ruling date, and that date picks one section of
  `docs/wp/2002-batch/rulings.md`. Three cite `2003-batch/batch.md` § C2 or C9 without the
  `docs/wp/` prefix. Two carry their argument inline (`site_classes.MAX_SITE_ASSIGNMENTS`,
  `indexing.dichotomy.MAX_HARVEST`), and their approvals sit in WP-1997 and WP-1924.
- None of the 27 names WP-2002. A bare grep of a label returns 10-30 files, and WP-1975 has
  unrelated `### B2.` and `### B4.` headings. Three rows cannot be found by their own name,
  because the ruling abbreviates it (`_SETTLE_RUNS`, `_XTOL`, `_N_FWHM`).

The tier of each rule this WP adds: none. It edits the `grounds` text of existing rows and
changes no tier, value or approval.

## Non-goals

- A CI check that every tier-3 row carries a pointer. The trace found no row it would fix, so
  a shrink-only baseline would freeze rows that are already traceable. It would also add a
  requirement to what `docs/milestones/generality.md` § The rule says a tier-3 row carries,
  which amends a ruling.
- The 17 tier-3 rows that cite an issue or a `docs/` path but no WP. Each is traceable through
  what it cites.
- The other `2003-batch/…` citations without the `docs/wp/` prefix (30, in rows that already
  carry another pointer or are not tier 3). Prefixing them re-wraps each line for no gain in reach.

## Tasks

- [x] Each of the 27 WP-2002 rows ends its `grounds` with `Ruling:` (or `Rulings:`) `WP-2002,
  docs/wp/2002-batch/rulings.md` and the dated section(s) that hold its ruling.
- [x] The three WP-2003 rows cite `WP-2003, docs/wp/2003-batch/batch.md`.
- [x] The two inline rows name the WP that approved them.
- [x] `TCHZ_CEILING_DEG`'s tier checked against the sixth round's Q7 ruling.
- [x] Tests: `tests/test_audit_table.py` and `tests/test_docs_consistency.py`; no new test.
- [x] Skill: none. The edit changes no name, code or value an agent driving rietx reads.

## Acceptance

`.venv/bin/python -m pytest tests/test_audit_table.py tests/test_docs_consistency.py` passes,
and a count of tier-3 rows whose `grounds` and `evidence` name no `WP-NNNN`, `#NNN` or
`docs/…md` returns 0.

## References

- Issue #1629 (closed 2026-11-29), item 1.
- WP-1448's handover log, 2026-11-28 and 2026-11-29 entries.
- `docs/wp/2002-batch/rulings.md`, `docs/wp/2003-batch/batch.md`.

## Handover log

### 2026-12-02 — the TOF track's tier-3 rows point at their ruling (PR #PRNUM)

A reader can again go from every tier-3 row of the audit table to the ruling that set its
tier. The TOF track (PR #1548) added nine tier-3 rows after this WP's first pass, and none
named where its tier was approved. All nine approvals were found, and all sit in #1548's own
conversation. No WP or `docs/` record holds them.

*Done.* Each row's `grounds` now ends with a `Ruling:` pointer. No tier, value, evidence or
approval changed.
- Eight rows point at the maintainer's tier-3 approvals of 2026-11-17 on #1548
  (issuecomment-6963317985): `forward_tof.TOF_WINDOW_AREA_TOL`, `TAIL_EFOLDS`,
  `WINDOW_MIN_US`, `WINDOW_SLACK_FRAC`, `plan.INTERMEDIATE_LORENTZ_WINDOW_TOL`, its two plan
  and stage defaults, and `StageResult.lorentz_window_tol`. The same comment names each of
  them.
- `topas_tof._D_SAMPLE_RANGE` points at #1548's review round 3 of 2026-11-25
  (pullrequestreview-6055554267), item 2. There the generality judge agreed with tier 3, and
  the row took `approved_by="checked"`. The pointer also names the rule that makes a judge's
  agreement the approval on a constant (`docs/milestones/generality.md`, WP-2238).
- `topas_tof._TAIL_EFOLDS` already cited #1548, but only round 2's item 4, which asked for
  the import. Its pointer now names the 2026-11-17 approvals its tier inherits and round 3's
  item 3, where it took `approved_by="checked"`.
- Rows left without a pointer: none.

*Measured* (darwin arm64, worktree `.venv` `[dev]`, Python 3.12). Tier-3 rows whose `grounds`
and `evidence` name no `WP-NNNN`, `#NNN` or `docs/…md`: 9 before, 0 after, of 192.
`tests.audit_delta`: 0 added, 0 renamed, 10 changed (the nine and `_TAIL_EFOLDS`), 0 deleted,
0 new at `unaudited`.
`tests/test_audit_table.py` and `tests/test_docs_consistency.py`: 79 passed, 1 skipped. Ruff
clean. The fast and full selections did not run: the change is `grounds` text, which no test
reads beyond the audit table.

*Review.* `/code-review high --fix` gave three findings, all nits, and two were fixed. `topas_tof._TAIL_EFOLDS` cited only #1548's round-2 request for the import, so it now points at its approvals too; the count above missed it because a bare `#1548` satisfies the pattern. The `_D_SAMPLE_RANGE` pointer named a review by Claude and the judge as the ruling, so it now also names the rule that makes the judge's agreement the approval. The third, the `#PRNUM` placeholders, was filled when the PR opened.

*Generality.* (the `generality-review` judge, one round; each verdict as the judge wrote it, its per-question tables not reproduced, since every row's questions 1, 2, 6 and 7 read "not re-judged"):
- TOF_WINDOW_AREA_TOL and TAIL_EFOLDS: **holds.** "The pointer lands on the comment that approves both constants at tier 3." Wording gap: the comment approves "under the rare-feature clause, because accuracy decides it", while the row's grounds say "Tier 3 under B10 option 2". "A reader who follows the pointer finds a different reason, with the same tier." Author: left as it is, because this follow-up adds pointers and changes no other grounds text; a session re-auditing the row can align the reason.
- WINDOW_MIN_US and WINDOW_SLACK_FRAC: **holds.** "The values, tier, date and ground all match."
- INTERMEDIATE_LORENTZ_WINDOW_TOL, its plan and stage defaults, and StageResult.lorentz_window_tol: **holds.** "The coarse Lorentzian schedule stays on by default. So the package decides the schedule, and tier 3 is right for both defaults. `caller` would be the catchall misuse."
- _D_SAMPLE_RANGE: **holds.** "The cited review item states the judge's agreement with tier 3", and the grounds carry the rewording that item asked for.
- All nine: the pointers lead to GitHub, since no `docs/wp` or `docs/milestones` file holds these approvals (WP-1927's log says T-2/T-3 had no WP of its own). "Wanting one is a durability question, not a defect in these rows."
No row's `approved` or `approved_by` was written: every row already carried a dated approval.
Round 2, on the two rows the review changed:
- _D_SAMPLE_RANGE: **holds.** "The new clause quotes the rule correctly."
- _TAIL_EFOLDS: **holds.** "Both halves of the pointer land on the record that holds them." Not checked by the judge: the row's earlier "#1548 round-2 item 4" citation, which bears on no tier or approval.

*Records written elsewhere.* None. This entry is a correction to this closed WP's own record
and asks for no work.

*Next.* None for this WP. A tier-3 row added later still needs its pointer written by hand,
since no test requires one (this WP's Non-goals).

### 2026-11-29 — filed and closed: 32 rows point at their ruling

A reader of the audit table can now go from any tier-3 row straight to the ruling that set
its tier. Before, 27 rows named only a batch label such as "B12", and finding the ruling
meant knowing the label was WP-2002's. Yue asked whether the rows were traceable. They were,
so no CI check was added. A check would only have frozen rows that are fine.

No open WP owns audit-row upkeep. WP-1448 is closed, WP-2017 measures thresholds and is held
by PR #1577, and WP-2238 is held by a dormant worktree. So this WP was filed.

*Done.*
- 29 rows end their `grounds` with a pointer: 27 to `docs/wp/2002-batch/rulings.md` and its
  dated sections, 2 to the WP whose log holds the approval (WP-1997, WP-1924). The two inline
  rows' `grounds` became a parenthesised string so the pointer could follow.
- 3 rows now cite `WP-2003, docs/wp/2003-batch/batch.md`.
- The code review found two pointer gaps of the same kind. `WINDOW_AREA_TOL` cites a
  2026-10-22 ruling held in `rulings.md` § Ninth round, which its pointer now names. The four
  `ProfileTCHZ` coefficient rows (`u`, `v`, `x`, `y`) cite a 2026-10-23 ruling that
  `rulings.md` does not hold. It is in WP-2002's handover log, 8th session, and each row now
  points there.
- Count after: 177 tier-3 rows, 15 name no WP, 0 name no WP, issue or `docs/` path.
- `TCHZ_CEILING_DEG` stays tier 3. The sixth round's Q7 ruling (`rulings.md` § Sixth round's
  answers) is "(a)", the option of a ceiling at the 2θ axis width, and it states no tier.
  WP-2002's sixth-session entry recorded the author's first tier, 1. The generality judge
  in the same session called it weak, as a solver-path setting resting on one TRF fit, and
  the author retiered it to 3 (commit `1f58008b6`, noted under the judge's verdict). The row
  matches the last record.

*Decided 2026-11-29 (settled by Claude under the trace measurement and `generality.md`
§ The rule, at Yue's request to check traceability):* a one-off pointer edit instead of a CI check with a shrink-only baseline. Grounds: the trace found all
32 rows traceable, so the baseline would hold only rows that need no fix, and a check would
amend the rule in `generality.md` § The rule. Alternative not taken: the shrink-only check
from the issue. A blind reviewer preferred the one-off edit (close call) and saw the test as
optional.

*Records written elsewhere.* WP-1448's log gains a 2026-11-29 entry closing the #1629
question it held. That WP is closed, and the entry is a correction to its own record, which
`closed_wp_writes.py` allows; it asks for no work. WP-2003's Inherited entry for #1590 records
option 1 (`steps` keeps a row per parameter, `verify_steps=k` counts distinct pattern pairs),
settled by Claude under DESIGN-RULES Rule 5 and Rule 4 at Yue's request. The code change is
not built here, because PR #1410 holds WP-2003.

*Measured* (darwin arm64, worktree `.venv` `[dev]`). `tests/test_audit_table.py` and
`tests/test_docs_consistency.py`: 80 passed. `tests.audit_delta`: 0 added, 0 renamed, 32
changed (the first commit; the review rounds touched 5 more rows), 0 deleted, 0 new at
`unaudited`. `tests.reader_output`: unchanged. Ruff, vale, the reference-page bodies and the
tutorial prose build are clean. The fast and full selections did not run: the change is
`grounds` text, which no test reads beyond the audit table, and no test was added.

*Review.* `/code-review high --fix` found two pointer gaps of the kind this WP closes (above)
and one marker that named a request in place of grounds, all fixed. Declined: quoting
"§ Seventh round" and "§ Eighth round" in full, since each prefix finds one heading.

*Generality* (the `generality-review` judge, two rounds; each verdict as the judge wrote it,
its per-question tables not reproduced, since every row's questions 1-4, 6 and 7 read
"unchanged" or "not re-judged"):
- SEQUENTIAL_UNRECOVERED, SeriesEntry.rung, carry_hkl_intensities: **holds.** "Right file.
  The label lands on the brief, and the ruling sits about 150 lines above it."
- Statistics.esd_inflation: **holds.**
- The six B12 rows: **holds.** "A reader checking that a row was in B12 needs batch.md § B12."
- PACKING_FRACTION: **weak** in round 1, "the row's own ruling does not" appear in the cited
  section. Author: the pointer now also names `batch.md` § B9. Round 2: **holds.**
- The six bccg and blocked solver constants: **holds.**
- The six width-grid and profile-walk settings: **holds.**
- WINDOW_AREA_TOL: **holds**; round 2 confirmed § Ninth round.
- The four FCJ rows: **holds.**
- ProfileTCHZ:w: **holds.** ProfileTCHZ:u, v, x, y (round 2 only): **holds.**
- TCHZ_CEILING_DEG: "**weak as a pointer. Tier 3 is the tier the records support.**" Author:
  the pointer now names B10's section and the retier record. Round 2: **holds.**
- MAX_SITE_ASSIGNMENTS: **weak**, the pointer's date read as the log entry's. Author: it now
  names the 2026-10-23 entry. Round 2: **holds as a pointer.** "No record names who approved
  it, while the row's `approved_by` defaults to 'maintainer'." Left open, see *Next*.
- MAX_HARVEST: **weak** on its record, pointer **holds.** WP-1924's task line says "tier 3
  approved" without "by the maintainer", where its sibling cap's line says it, and the grounds
  call bethanechol's 7 000-leaf harvest "finished", which WP-1924's judge left open. Author:
  both predate this WP and are outside a pointer edit; see *Next*.
No row's `approved` or `approved_by` was rewritten: every row already carried a dated
approval, and this WP changes only where the row points.

*Next.* None for this WP. Two record gaps it found and left: who approved
`MAX_SITE_ASSIGNMENTS` (2026-10-21) and `MAX_HARVEST` (2026-10-31), whose rows default
`approved_by` to the maintainer while their records name no approver, and whether
bethanechol's harvest finished. The owners are WP-1997 (closed) and WP-1924; a session
re-auditing either row asks Yue or re-measures.

2026-12-02, steward on PR #1892: merged `main` at `f315b1311`. The milestone entry moved from
v1.13 to v1.14, since 1.13.0 was cut before this PR merged, and WP-2003 took main's text, which
already records #1590. Nine tier-3 rows that the TOF track (PR #1548) added since carry no WP,
issue or `docs/` pointer; no test requires one, so this PR leaves them.
