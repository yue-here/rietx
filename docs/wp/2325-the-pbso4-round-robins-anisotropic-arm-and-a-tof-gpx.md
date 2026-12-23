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
   convention came first, because Hill defines no exponent and whether an
   off-diagonal β carries the factor 2 of the 2hkβ₁₂ term decides every off-diagonal
   row. *Superseded in part, 2026-12-23:* the issue and this file said the vendored
   `tests/data/gsas2_pbso4.gpx` holds GSAS-II's anisotropic fit. It does not. `XU` is
   the refine flag, and all five sites are isotropic, so the file states no U_ij. The
   convention is settled from Table 9's own source instead (§ Findings), and GSAS-II
   was run on the pattern as the cross-check. Rule 2: Table 9 is a spread of
   refinements, so the arm characterises against other codes. The single-crystal value
   is printed beside it as another specimen's value: under the 2026-12-08 ruling (WP-2308)
   a result from another specimen is no independent measurement, so it validates nothing.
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

### Inherited

- **2026-12-17, from [2374](2374-the-agent-written-tests-measured.md) (the planted-error
  measurement of the agent-written tests): the `gsas2_gpx` reader of PR #1482 has four
  results no fast test checks, and one message.** WP-1943, which built the reader, is
  closed. This work package extends the reader, so the gaps are filed here. WP-2374 planted
  small errors, one at a time, in the lines PR #1482 wrote and ran every fast test that
  executes each line. Each error below changes a result or a message, and no test fails.
  These are missing tests: no defect was found in the code. The judge's reading of each, and
  the test that would catch it, are in `2374-measure/rulings/rulings-*.json` under the fault
  id. Line numbers are those of `4e4e190eb`. Checked on main at `28b7054f2` (2026-12-17):
  every faulted line is still there and none is caught by a test changed since (how:
  WP-2374's handover entry of that date).
  - The histogram's title (1482-03 and -06, one effect). `read_gpx_pattern` reads
    `histTitle` from the payload. With either guard negated the title is the GSAS-II tree
    name, and no test fails: the PbSO₄ fixture's `histTitle` is empty and no test asserts a
    title. Missing: a `.gpx` whose payload carries `histTitle`, asserting
    `metadata["title"]`, or that the PbSO₄ pattern carries no title.
  - A refined wavelength (1482-07). A GSAS-II instrument entry is
    `[original, current, refine flag]` and `_instrument_value` takes the current value. With
    the comparison flipped it takes the original. Every fixture writes the two equal.
    Missing: `Lam: [1.54, 1.5406, True]` reading as 1.5406.
  - `excluded_runs` (`io/formats/base.py`, 1482-05; the pdCIF reader shares it). No test has
    a zero-weight run that starts at the scan's first point. With `-` for `+` the region's
    lower edge sits half the scan span below the data, at -42.5° on a scan from 5° to 100°.
    The masked channels do not change. Missing: `mask[0]` true, such as
    `tt = [10.0, 10.1, 10.2, 10.4]` expecting `[(9.95, 10.05)]`.
  - σ at a zero-weight point holding under one count (1482-04, medium confidence).
    `sqrt(max(y, 1))` can become `sqrt(max(y, 1.01))`. The point is excluded by default, so
    only `PatternData.sigma` differs there, by 0.5 %.
  - Message text (1482-01). The scan numbers in the `scan=` refusal ("numbered 0 to 1") are
    not asserted.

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
- [ ] The two tests read through `rx.read_pattern(..., scan=)`.
- [ ] Tests; the fast count moves by exactly the tests added.
- [ ] Skill: none expected (an acceptance arm and a reader unit); say so at handover.

## Acceptance

The round-robin acceptance file WP-1943 lands and `tests/test_readers.py -k gpx` pass, with
the Table 9 arm reporting each β's distance from its reference.

## References

- Issues #1485, #875; WP-1943 (PR #1482).
- Hill, R. J. (1992). *J. Appl. Cryst.* 25, 589-610.
- Miyake, M., Minato, I., Morikawa, H. & Iwai, S. (1978). *Am. Mineral.* 63, 506-510.

## Handover log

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
