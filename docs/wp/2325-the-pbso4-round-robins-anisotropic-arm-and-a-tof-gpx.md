# WP-2325 — The PbSO₄ round robin's anisotropic arm, and a time-of-flight histogram in a `.gpx`

Milestone: unscheduled · Status: ⬜
Track: Coming from another code
Depends on: 1943 (PR #1482: the round-robin fixture and the `gsas2_gpx` pattern reader)
Priority: P3 2026-12-13 — the rubric's P3 (a reader nobody is waiting for, a validation arm the case does not need); was P4 while #1482 was open, and WP-1943 merged it as `7d6ce811a`

## Goal

A test asserts each neutron β_ij of the PbSO₄ round robin against Hill's Table 9, in a
convention checked against GSAS-II's own anisotropic fit. A `PNT` (time-of-flight)
histogram in a `.gpx` reads as a pattern in a unit measured against GSAS-II's output, or is
refused by name. No test reaches a `.gpx` array through the private `_read_tree`.

## Context

Issue #1485 (mustachefeeling, 2026-11-09), what WP-1943 leaves. WP-1943 (PR #1482, merged 2026-12-13 as `7d6ce811a`)
lands the IUCr CPD PbSO₄ round robin (Hill 1992, *J. Appl. Cryst.* 25, 589-610) as an
acceptance case, with a `.gpx` pattern reader (`gsas2_gpx`, `scan=` picks the histogram).
None of the three items blocks that case.

1. **Table 9's anisotropic neutron arm.** The fixture
   `tests/data/hill1992_pbso4_round_robin.json` (in #1482) holds, per neutron β_ij, its
   range, weighted mean, σ_ext, σ_int and ℜ over six anisotropic refinements, with the
   single-crystal value. No test asserts against it. Issue #875 measured 18 of 22 β inside
   the range at `bdaa7b62`; that is the filer's number and is not reproduced here. The
   convention comes first: Hill writes β_ij = 2π²a*ᵢa*ⱼU_ij, Table 9's caption prints Å² for
   a dimensionless quantity, and whether an off-diagonal β carries the factor 2 of the
   exponent's 2hkβ₁₂ term decides every off-diagonal row. The vendored
   `tests/data/gsas2_pbso4.gpx` holds GSAS-II's anisotropic fit of the same data (every site
   refining `XU`), a black-box oracle for the convention. Rule 2: Table 9 is a spread of
   refinements, so the arm verifies against other codes under their protocol; the
   single-crystal value is the independent measurement and is reported beside it.
2. **Time-of-flight histograms.** The new reader refuses a `PNT` histogram by name. Its data
   tree stores a flight-time abscissa whose unit has not been measured against GSAS-II's
   own output, and `src/rietx/io/CLAUDE.md` forbids adopting it from prose (root CLAUDE.md:
   a foreign format's unit is measured against that format's own reference output).
   `tests/data/gsas2_mn3o4_setting.gpx` holds two POWGEN `PNT` histograms, the fixture.
   Whether a TOF pattern can then be fitted is #1548's (merged 2026-12-01), not this WP's.
3. **Private-reader tests.** `tests/test_extinction_gate.py` and `tests/test_readers.py`
   unpickle `gsas2_pbso4.gpx` through `_read_tree` to reach the X-ray histogram;
   `rx.read_pattern(path, scan=1)` returns it with the file's σ once #1482 merges.

Checked against the tree at `adc4fcd79`: both `.gpx` fixtures are on main; the round-robin
JSON and `gsas2_gpx` are not (they are #1482's); both tests call `_read_tree`.

Tiers: none new. The convention is physics with a source; the unit is a measurement.

**No `rietx compare` standard for this case, for now** (settled by Claude 2026-12-15, checked
blind; it came from WP-1943's inherited note). `rietx compare` shows where a new correction
acts on one reference fit. This case's reference is a spread of eighteen laboratories'
parameters, and no correction under test is measured on PbSO₄. Ask again when one is: that
change, not this WP's Table 9 arm, is what would need the panel.

## Non-goals

- Fitting a TOF bank (#1548, the TOF track).
- Any change to the X-ray round-robin gate WP-1943 lands.

## Tasks

- [ ] The β convention, settled against `gsas2_pbso4.gpx`'s own U_ij and β, diagonal and
      off-diagonal, before any assertion.
- [ ] The Table 9 arm: each neutron β_ij against Hill's range and weighted mean, with the
      single-crystal value and the fit's esd beside each; a row outside reported, not hidden.
- [ ] The `PNT` histogram's abscissa unit measured on `gsas2_mn3o4_setting.gpx` against
      GSAS-II's own output; then read it as `PatternData.tof`, or keep the refusal and say why.
- [ ] The two tests read through `rx.read_pattern(..., scan=)`.
- [ ] Tests; the fast count moves by exactly the tests added.
- [ ] Skill: none expected (an acceptance arm and a reader unit); say so at handover.

## Acceptance

The round-robin acceptance file WP-1943 lands and `tests/test_readers.py -k gpx` pass, with
the Table 9 arm reporting each β's distance from its reference.

## References

- Issues #1485, #875; WP-1943 (PR #1482).
- Hill, R. J. (1992). *J. Appl. Cryst.* 25, 589-610.

## Handover log

- **2026-12-15** — bookkeeping in PR #PRNUM, written by a ghostshift runner; no task started
  and no code changed. WP-1943 left a question here for the maintainer: should the PbSO₄
  round robin also be a `rietx compare` standard? It no longer waits on him. It is settled as
  "not now", and is asked again when a correction is measured on PbSO₄ (Context).
  - **Settled by Claude under DESIGN-RULES Rule 5 *Direction* and the purpose of `rietx
    compare`, checked blind.** Nothing is built before a case needs it. The compare panel
    localises where a correction acts on one reference fit, and this case's reference is a
    parameter envelope. The registry holds 8 standards; `tests/` has 22 files named for acceptance, so an
    acceptance case is not by that fact a standard. Alternative weighed: add the standard now.
  - The consumed `### Inherited` note is folded into Context and the section removed.
  - **Next:** the first task, the β convention, unchanged.

- **2026-12-01** — created, from the 2026-12-01 issue triage (issue #1485). Checked against
  the tree at `adc4fcd79`: the fixtures and the `_read_tree` tests as above. No open WP owns
  it: WP-1943 closes ✅ with #1482 and names these three as left over; no open WP reads a
  `.gpx` TOF histogram or asserts Table 9.
