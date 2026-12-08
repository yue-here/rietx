# WP-2350 — The audit rows WP-2002 handed to nobody

Milestone: generality · Status: 🔄 2026-12-08 — claimed by a ghostshift runner
Track: The audits
Depends on: 2002

## Goal

The fifteen rows of `rietx._audit` that WP-2002's walk reached and its hand-off table passed
to no other WP are tiered, each with its evidence, and leave `UNAUDITED_BASELINE`. No value
and no default moves.

## Context

**Why these rows have no owner.** Every row on `UNAUDITED_BASELINE` (552 on 2026-12-08)
belongs to a seam WP through `_audit.WALKED`, except these. Their files are walked under
2002 (`schemas/`, `optimize/`, `strategy/`, `joint.py` via its codes), 2002 is closed, and
its B13 hand-off table (`docs/wp/2002-batch/batch.md` § The B13 hand-off table) sends none of
them on. `WALKED`'s comment names WP-2004 for `schemas/results.py` and `schemas/suggest.py`,
but WP-2004's file covers `report/` and `optimize/statistics.py` and names none of these
rows. Two rows wait on a design question WP-2002 recorded
(`docs/wp/2002-batch/waiting.md` § B8 and B9).

**The rows.**

1. The correlation display cap: `rietx.schemas.results.HIGH_CORRELATION_MAX` (10), the codes
   `HIGH_CORRELATION_OMITTED` and `FLAT_DIRECTION_OMITTED`, and the suggestion
   `rietx.schemas.results._cap_one_code.suggestion`.
2. Two suggestions under codes already tiered 1: `DECLARED_RANGE_RESTORED.suggestion`
   (`schemas/migrate.py`) and `MICROABSORPTION_SKIPPED.suggestion` (`optimize/qpa.py`).
3. The parametric codes `PARAMETRIC_FORM_REJECTED` and `PARAMETRIC_TARGET_UNSEEN` and their
   suggestions (`joint.py`). Open PR #2090 (WP-2327) touches neither, checked 2026-12-08.
4. The suggestion probe's three gates in `schemas/suggest.py`: `SUGGEST_MIN_GAIN` (9.0),
   `SUGGEST_ABSORPTION_MAX` (0.95), `SUGGEST_GROUP_R2` (0.95). Mike's open PR #1383
   (WP-1998) changes the statistic two of them gate: `gain` becomes the gain the bounds let
   a parameter reach, and a `bound_limited` list reads the same two constants. It changes
   neither value nor `_audit.py`. `strategy.suggest.SUGGEST_SEED_ROUGHNESS` stays WP-2004's.
5. The extra-component width floors `rietx.schemas.instrument.EXTRA_PEAK_FWHM_MIN` (0.005°)
   and `HUMP_FWHM_MIN` (0.1°).

**The tier of each rule this WP adds.** None: it tiers existing rows and changes no value.
A tier-3 constant or suggestion row is approved by the `generality-review` judge's
agreement (`approved_by="checked"`, ruled 2026-11-22). A tier-3 row a competent reviewer
could tier otherwise goes through `docs/rulings.md`'s blind `decision-check`.

## Non-goals

- Changing any value or default, or the width floors' design (the per-stage freeze below).
- Rows owned by WPs 2003-2007, anything under `indexing/`, `report/`, `refine.py` or
  `crystallography/`, and `SUGGEST_SEED_ROUGHNESS`.

## Tasks

- [x] Group 1: the correlation display cap and its two codes and suggestion.
- [x] Group 2: the migration and microabsorption suggestions.
- [x] Group 3: the parametric codes and suggestions.
- [ ] Group 4: the suggestion gates, measured on three families at their protocols' answers.
- [ ] Group 5: the width floors, tiered as they stand; the per-stage freeze recorded as an
      open item.
- [ ] Skill: none expected; no output changes.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_audit_table.py -q
.venv/bin/python tests/audit_delta.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
```

## Handover log

- **2026-12-08** — filed by the audit-residue ghostshift runner. No open WP owns these rows
  (the hand-off table above sends them nowhere, and WP-2004's file names none of them).
