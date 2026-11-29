# WP-2089 — Every tier-3 audit row names where its ruling is recorded

Milestone: generality · Status: ✅ 2026-11-29 — 32 tier-3 rows given a direct pointer to their ruling; no CI check; PR #1892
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

*Next.* None for this WP.
