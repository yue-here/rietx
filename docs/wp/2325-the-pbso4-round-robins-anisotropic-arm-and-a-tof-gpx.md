# WP-2325 — The PbSO₄ round robin's anisotropic arm, and a time-of-flight histogram in a `.gpx`

Milestone: unscheduled · Status: 🔄 2026-12-23 — Table 9 arm, private-reader tests and reader gaps done; the time-of-flight histogram is left
Track: Coming from another code
Depends on: 1943 (PR #1482: the round-robin fixture and the `gsas2_gpx` pattern reader)
Priority: P3 2026-12-23 — what is left is a time-of-flight reader nobody is waiting for, and its calls are Mike's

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
   convention came first, because Hill defines no exponent and whether an
   off-diagonal β carries the factor 2 of the 2hkβ₁₂ term decides every off-diagonal
   row. *Superseded in part, 2026-12-23:* the issue and this file said the vendored
   `tests/data/gsas2_pbso4.gpx` holds GSAS-II's anisotropic fit. It does not. `XU` is
   the refine flag, and all five sites are isotropic, so the file states no U_ij. The
   convention is settled from Table 9's own source instead (§ Findings), and GSAS-II
   was run on the pattern as the cross-check. Rule 2: Table 9 is a spread of
   refinements, so the arm characterises against other codes. The single-crystal value
   is printed beside it, with both uncertainties and the difference, and validates
   nothing: Rule 2's validation asks whether the model matches the specimen, and Miyake et
   al. measured another crystal. Settled by Claude under Rule 2.
2. **Time-of-flight histograms.** The new reader refuses a `PNT` histogram by name. Its data
   tree stores a flight-time abscissa whose unit has not been measured against GSAS-II's
   own output, and `src/rietx/io/CLAUDE.md` forbids adopting it from prose (root CLAUDE.md:
   a foreign format's unit is measured against that format's own reference output).
   `tests/data/gsas2_mn3o4_setting.gpx` holds two POWGEN `PNT` histograms, the fixture.
   Whether a TOF pattern can then be fitted is #1548's (merged 2026-12-01), not this WP's.
3. **Private-reader tests.** `tests/test_extinction_gate.py` and `tests/test_readers.py`
   unpickled `gsas2_pbso4.gpx` through `_read_tree` to reach the X-ray histogram, which
   `rx.read_pattern(path, scan=1)` returns with the file's σ. Done 2026-12-23.

Checked against the tree at `adc4fcd79`: both `.gpx` fixtures are on main; the round-robin
JSON and `gsas2_gpx` are not (they are #1482's); both tests call `_read_tree`.

Tiers: none new. The convention is physics with a source; the unit is a measurement.

**No `rietx compare` standard for this case, for now** (settled by Claude 2026-12-15, checked
blind; it came from WP-1943's inherited note). `rietx compare` shows where a new correction
acts on one reference fit. This case's reference is a spread of eighteen laboratories'
parameters, and no correction under test is measured on PbSO₄. Ask again when one is: that
change, not this WP's Table 9 arm, is what would need the panel.

## Findings

**The β convention (2026-12-23).** β_ij = 2π²a*ᵢa*ⱼU_ij on every component, off-diagonal
ones included, with no extra factor of 2. Hill's Table 9 gives the single-crystal values
of Miyake et al. (1978), *Am. Mineral.* 63, 506-510. All 22 are Miyake's Table 2 with the
axes permuted (P b n m to P n m a) and no other change. Miyake prints the exponent as
exp[−(β₁₁h² + β₂₂k² + β₃₃l² + 2β₁₂hk + 2β₁₃hl + 2β₂₃kl)] (p. 507, footnote 1).

**Table 9's signs belong to other sites than Table 7's (2026-12-23).** Table 7 moves S,
O1, O2 and O3 by ½ − x, −y, ½ + z from Miyake's sites, which reverses β₁₃ and β₂₃.
Table 9 prints them unreversed. At Table 7's sites the five single-crystal values change
sign, and all five then agree in sign with the participants' weighted mean. Hill reports
"occasional sign reversal" (p. 607) without a cause. Two equivalent sites in use among
the participants would produce it. That cause is an inference: he prints no
participant's sites.

**The β against Table 9 (2026-12-23, darwin/arm64, `[dev]`).** Each arm is the round
robin's gated neutron protocol with every atom anisotropic.

| arm | Rwp / GoF | inside | outside, and by how much |
|---|---|---|---|
| rietx, no axial term (declared before any fit) | 3.23 % / 1.67 | 18 of 22 | Pb β₁₁ +0.00015, S β₁₁ +0.00004, S β₂₂ +0.00036, O3 β₁₃ +0.00009 (0.04 to 0.4 esd) |
| rietx, axial model freed (seen second) | 2.24 % / 1.16 | 22 of 22 | none; nearest end Pb β₁₃, 0.00004 inside |
| GSAS-II 5.8.4, the project's own flags | 3.11 % / — | 11 of 22 | six low O diagonals, Pb β₁₁ and β₁₃, S β₂₂, β₃₃ and β₁₃ |
| GSAS-II 5.8.4, flags matched to the axial arm | 3.04 % / — | 21 of 22 | Pb β₁₃ −0.0007(3) against 0.0003 |

GSAS-II's off-diagonal β take the signs and sizes of rietx's under the same 2π²a*ᵢa*ⱼ
factor. Doubling that factor would put O1 and O2 β₁₃ and O3 β₂₃ far outside. The 18 of 22
of issue #875 reproduces. Without the axial term the residual is the low-angle foot of
the peaks between 30° and 50°. GSAS-II's Rwp stays above rietx's with the flags
matched. The cause was not looked for. `2325-probe/gsas2_anisotropic.py` is the GSAS-II
run.

## Non-goals

- Fitting a TOF bank (#1548, the TOF track).
- Any change to the X-ray round-robin gate WP-1943 lands.

## Tasks

- [x] The β convention, settled diagonal and off-diagonal before any assertion.
      *Done 2026-12-23* from Miyake et al. (1978), the source of Table 9's single-crystal
      column (§ Findings); the `.gpx` named here holds no U_ij.
- [x] The Table 9 arm: each neutron β_ij against Hill's range and weighted mean, with the
      single-crystal value and the fit's esd beside each; a row outside reported, not hidden.
      *Done 2026-12-23:* `test_the_anisotropic_betas_against_table9`, two arms (§ Findings).
- [ ] The `PNT` histogram's abscissa unit measured on `gsas2_mn3o4_setting.gpx` against
      GSAS-II's own output; then read it as `PatternData.tof`, or keep the refusal and say why.
- [x] The two tests read through `rx.read_pattern(..., scan=)`. *Done 2026-12-23:* the
      arrays and σ are equal to the old ones bit for bit. The one test that needs GSAS-II's own
      calculated pattern and background takes them from `gsas2.powder_items`.
- [x] The six uncaught faults WP-2374 planted in the `gsas2_gpx` reader (its note here,
      2026-12-17). *Done 2026-12-23:* PR #2233 had already covered the title (1482-03,
      -06). New assertions cover a refined wavelength (-07), a zero-weight run at the scan's first
      point (-05), σ at an empty zero-weight channel (-04) and the scan numbers in the
      refusal (-01). Each of the six, planted again, now fails exactly one test. No defect
      was found.
- [x] Tests; the fast count moves by exactly the tests added. *2026-12-23:* 7 fast tests
      and 2 slow cases, for the parts landed.
- [x] Skill: none expected (an acceptance arm and a reader unit); say so at handover.
      *2026-12-23:* none for the parts landed.

## Acceptance

The round-robin acceptance file WP-1943 lands and `tests/test_readers.py -k gpx` pass, with
the Table 9 arm reporting each β's distance from its reference.

## References

- Issues #1485, #875; WP-1943 (PR #1482).
- Hill, R. J. (1992). *J. Appl. Cryst.* 25, 589-610.
- Miyake, M., Minato, I., Morikawa, H. & Iwai, S. (1978). *Am. Mineral.* 63, 506-510.

## Handover log

- **2026-12-23** — by a ghostshift runner (PR #2540). Hill's PbSO₄ round robin now tests
  rietx's anisotropic displacements, and what the published β_ij mean is settled. On the
  neutron pattern, 18 of the 22 values fall inside the range six participants reported. The
  four others miss by less than half of the fit's own esd. With the peaks' low-angle foot
  modelled physically, all 22 fall inside. The file that issue #1485 named as the arbiter
  holds no anisotropic fit, so the convention comes from the paper Hill took his
  single-crystal values from. The time-of-flight histogram is left.

  *Done.* The convention (§ Findings), with five tests in
  `tests/test_round_robin_pbso4_tables.py` and Miyake's Table 2 added to the fixture. The two
  arms of `test_the_anisotropic_betas_against_table9`, one row in the validation matrix. The
  two `_read_tree` tests. WP-2374's six uncaught faults, whose note was consumed here:
  two were already covered since PR #2233, four gained an assertion. The code review
  found one crash, in the envelope test this session had converted, and it is fixed.

  *Measured* (darwin/arm64, `[dev]`, other shifts running). The table in § Findings.
  Against the single-crystal values, moved to Table 7's sites, the axial arm agrees in sign
  on 21 of 22, the other being O3 β₁₂, −0.001(2) against +0.0009(2). The one clear
  difference is Pb β₂₂, 0.0187(5) against 0.0166(3), as Hill's own weighted mean of 0.0187
  shows. The O values agree only because the single-crystal esds are large (0.001 to
  0.008).
  Tests: the ten touched and gate files with their slow rows, 2 286 passed and 2 skipped;
  the fast suite once, 19 730 passed, 592 skipped, 31 xfailed. It gains 7 tests, 0.02 s
  together, and the slow round-robin file gains 2 cases. The full slow suite did not run
  (WP-2413).

  *Gotchas.* `XU` in a `.gpx` is a refine flag and says nothing on isotropy; `adp` does. Any
  comparison of an off-diagonal β needs the site as well as the axes, since an equivalent
  site can reverse its sign. GSAS-II's scripting interface has no setter for the
  isotropic/anisotropic switch, so the probe writes the atom record.

  *Settled by Claude, checked blind; both picks agreed.*
  - Both arms are asserted against Table 9's range, and the declared arm's four misses are a
    named set. Grounds: the bar stays the table's (Rule 2), and the arm fixed before any fit
    stays visible. Alternatives: the declared arm alone, or as an expected failure.
  - The single-crystal value is printed and never asserted, and the matrix row stays a
    characterisation. Settled by Claude under DESIGN-RULES Rule 2. The kind of reference
    value decides what a check is. A validation asks whether the model matches the specimen,
    against an independent measurement of it, and Miyake et al. measured another crystal.
    The mismatch is printed with both uncertainties, as Rule 2 asks of a validation.
    Rule 2 does not name the case of a second crystal, so this is Claude's reading of it.
    *Corrected the same day:* this entry first cited the maintainer's ruling of 2026-12-08
    (WP-2308), which was about space groups and does not say this. Alternative: assert
    three combined esds, near vacuous for O.

  *Not done, on purpose.* Hill's cause for the sign reversals stays an inference. Why GSAS-II's
  Rwp stays at 3.0 % with the flags matched was not looked for. `docs/wp/2368-probe/` still
  calls `_read_tree`: it is a closed record. No skill row: nothing here changes how rietx is
  driven.

  **Next:** the `PNT` histogram's abscissa unit, on `gsas2_mn3o4_setting.gpx`. The call on
  reading it is Mike's (2026-12-09 ruling), so ask on #1485 before building.

- **2026-12-15** — bookkeeping in PR #2255, written by a ghostshift runner; no task started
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
