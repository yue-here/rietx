# WP-2318 — a time-of-flight bank refines its absorption factor

Milestone: unscheduled · Status: 🔄 2026-12-22 — built by the reporter on his fork (`feat/tof-absorption-factor`); #2018, which his PR waited on, has merged, and his PR is not open yet; no runner builds it
Track: The specimen is not an angle, and the neutron follow-through
Depends on: #1548 (merged 2026-12-01, `bf76c1009`)
Priority: P2 2026-12-08 — a bank fit can bias Biso and occupancies with nothing to free (a P2 row, a path few fits run); the work is the reporter's PR to review once it opens, never a runner's build

## Goal

A time-of-flight bank can refine one sample absorption factor, µR per ångström,
applied at each reflection's own wavelength through rietx's one cylinder
function. It is off by default, and a constant-wavelength fit refuses it.

## Context

Issue #1867 (mustachefeeling) proposes it and carries a WP draft. The reporter
is building it on `feat/tof-absorption-factor`, a branch of their fork cut from
PR #1548's head, and opens the PR only after #1548 merges (their comment,
2026-11-27). The bank itself (`model/forward_tof.py`) arrived on `main` with
#1548, merged 2026-12-01 as `bf76c1009`.

**On `main` since #1548** (written at its head `78c27cf36`; each statement
below re-checked at the merge `bf76c1009` on 2026-12-01).

- `forward_tof._absorption_terms` returns `(a, b)` with µR(λ) = a·λ + b from the
  composition and `geometry.capillary_radius_mm`, frozen at stage compile.
- `CompiledTOFModel.absorption` applies `model.absorption.cylinder_absorption`
  (Rouse et al. 1970) per reflection, at the bank's fixed angle.
- `geometry.mu_r` and `geometry.mu_t` are refused. Nothing is refinable.
- `report/tof.py` emits `SPECIMEN_ABSORPTION_TOF` and
  `ABSORPTION_MU_R_OUT_OF_RANGE`; their help entries, audit rows and the rows in
  `docs/skill/rietx/references/tof.md` say the correction is computed.

**On `main`.** `Geometry.mu_r` is a plain float and never a `Parameter`: at one
wavelength a free µR is exactly a combination of scale and Biso
(`schemas/instrument.py`, `Geometry`'s docstring). A negative `mu_r` is refused,
and `_capillary_fields_need_debye_scherrer` limits it to a capillary. On a bank
the angle is fixed and λ varies, so a free factor is no longer that combination.

**The reported evidence is private.** On a vanadium-normalised bank dataset the
obs/calc ratio of single lines falls towards long d, in the Si standard as much
as in the sample. A black-box TOPAS run with one λ-linear attenuation removed the
trend. Not reproduced here: the data is not held.

**The sign (measured 2026-11-27, `main` at `172ce1c97`).** A vanadium spectrum
left uncorrected for its own absorption puts 1/A_V(λ) into the normalised data,
so the net factor is A_specimen/A_V. With `linear_attenuation_neutron` and
`cylinder_absorption`, radius 0.3 cm for both, a solid V rod (cell 27.6 Å³, 2
atoms) against Si powder at packing 0.6, 2θ = 90°, λ from 0.5 to 3.5 Å: µR_V runs
0.142 to 0.326, µR_Si 0.020 to 0.022, A_Si/A_V 1.22 to 1.62. The slope of
ln(A_Si/A_V) is +0.095 per Å, which this factor reproduces only at about
−0.06 Å⁻¹. The reported *falling* trend has the opposite sign, so that cause does
not produce it. `cylinder_absorption` evaluates at µR = −0.1 (1.188) and refuses
nothing.

### Decisions

- Decided 2026-11-27 (maintainer, approving the triage batch): this is its own PR
  after #1548 merges, one time-of-flight PR open at a time. The reporter chooses
  its order against T-5, the joint fit over several banks (#193). It left
  ROADMAP § v2+ that day.
- Design, answered on #1867 2026-11-27, settled by Claude under DESIGN-RULES
  Rules 4 and 5 and the 2026-11-23 delegation of API naming:
  1. The field is `instrument.geometry.mu_r_per_angstrom`, a refinable
     `Parameter`, default `None` (off). It follows `mu_r`; A_B is one program's
     symbol.
  2. It sits on `Geometry`, beside `mu_r` and `capillary_radius_mm`.
  3. The cylinder function stays Rouse.
  4. Declaring it together with `capillary_radius_mm` raises. Declaring it on a
     constant-wavelength pattern raises.
- Proposed on the thread, settled by Claude under the measurement above, and open
  to the reporter's answer: the field may go negative, and the report says a
  negative value is a net factor and not a specimen's µR. The question put to the
  reporter is which cause applies to their dataset (material in the specimen's
  beam only, or an over-corrected vanadium). Read the thread before Task 1.

**Comment:** https://github.com/yue-here/rietx/issues/1867#issuecomment-7224678689

### Rules this adds

The physics is the cylinder factor above with µ ∝ λ (the 1/v law). A negative
value lies outside Rouse's fitted 0 ≤ µR ≤ 1 and has no stated error, so what the
range diagnostic says about it is new judgement. No default and no automatic
action. No independent measurement of µR on a bank dataset is held, so the topic
ships **not yet validated**.

### Inherited

- **2026-12-27, from the issue triage (#1467, item 1): no measured neutron µR is held, so the absorption
  estimate is verified and not validated.** WP-1132 checked the estimate against a hand value from the same table
  (µR = 0.135045). A constant-wavelength capillary fit cannot supply a measured one, since µR trades exactly with
  scale and Biso. What would close it is a data set whose µR, or whose can radius, density and composition, was
  measured apart from the fit. #1867, this WP's issue, names #1467 as the place for it. Whether to look for one is
  the maintainer's. Item 2 of #1467 landed as `capabilities().radiations[].absorption_estimable` (PR #1611). Item 3,
  a refusal that reads how far λ sits from a resonance, is on ROADMAP § v2+ with rung T-4.
- **2026-12-01, from PR #1548's reviews (round 5 item 1).**
  `Instrument.tof_neutron_bank(mu_r=…)` accepts a value that every fit then
  refuses at compile. Checked at `bf76c1009`: `mu_r=0.3` constructs. Refusing
  it at construction says so earlier, and the refusal can name this WP's new
  field. It belongs with Task 1's refusals, in the same PR.

## Non-goals

- GSAS's Lobanov and alte da Veiga cylinder fit.
- A flat specimen on a bank.
- A joint fit over banks (T-5) and the magnetic term (T-6).
- Reading or reducing vanadium data: raw reduction is out of scope, ruled
  2026-11-16 (ROADMAP § v2+).
- A refinable µR at constant wavelength.

## Tasks

- [ ] The field and its refusals, each raising before any work and naming the fix:
      constant wavelength, the radius declared beside it, and a non-capillary
      specimen. #1548's refusal of `mu_r` on a bank names the new field.
- [ ] `forward_tof`: the factor is read per evaluation, enters the parameter table
      and gets its Jacobian column, with a `tests/test_cross_backend.py` row for
      each backend the bank then supports.
- [ ] Report the value with its esd and µR at both ends of the window; word the
      negative case.
- [ ] Audit row, help entry, `capabilities()` feature, and the manual's
      absorption equation with its source.
- [ ] Tests: off state bit-identical; with a = k the factor equals
      `cylinder_absorption(2θ_bank, k·λ)`; analytic column against central
      differences; a synthetic Si bank recovers a known factor and Biso, and fails
      without the factor; the refusals.
- [ ] Test: free the incident-spectrum coefficients (fixed by default) beside the
      factor and pin what the fit reports, since both are smooth in λ.
- [ ] Cross-code record: the same synthetic bank in TOPAS as a black box, nothing
      read.
- [ ] obs/calc/diff PNGs to `tests/output/`.
- [ ] Skill: update the two rows in `references/tof.md` that call the correction
      computed and not refinable, and add the field.

## Acceptance

A synthetic bank with a known factor recovers it and Biso within their esds, the
same bank without the factor shows the long-d misfit, and both misuses raise.

```sh
.venv/bin/python -m pytest tests/test_tof_absorption.py tests/test_cross_backend.py tests/test_help.py tests/test_audit_table.py
.venv/bin/python -m ruff check src tests examples
```

## References

- Rouse, Cooper, York & Chakera (1970), *Acta Cryst.* A26, 682.
- Larson & Von Dreele (2004), LAUR 86-748, GSAS Technical Manual, p. 134, as
  quoted in #1867. The issue's two quotations were **not checked** on 2026-11-27:
  the manual is not held and two online copies could not be read.

## Handover log

- **2026-12-22** — PR #2018, the joint fit over several banks, merged at 19:43 UTC as `6d442fb57`.
  The reporter's PR for this WP waited on it, and no such PR is open yet. Next: unchanged, review
  his PR when it opens. Recorded by a ghostshift runner in PR #2518.
- **2026-12-08 (second)** — the entry below reached `main` by the rulings PR, docs-only.
  Settled by Claude under the root CLAUDE.md's rule that a contributor's fork branch is
  invisible to `wp_claim.py`, so only an edit on `main` stops the next runner from building
  a finished WP (one was sent on 2026-12-08). Checked blind by the `decision-check` agent,
  which agreed (a lean). The alternative was to let the branch ride until the reporter's PR
  opens. Status and Priority now say the work is his.

- **2026-12-08** — a ghostshift runner was sent to build this WP and stopped
  before writing code, because the reporter has already built it. Checked at
  `main` `be05e4760`. The fork branch `mustachefeeling/rietx:feat/tof-absorption-factor`
  holds five commits on top of #1548's pre-merge head (last `725c3a4f1`,
  2026-11-29). They cover every task here: the field, its Jacobian, the report
  and its negative-value wording, help, audit, `capabilities()`, the theory
  section, the skill rows, a GUI print format, a 449-line
  `tests/test_tof_absorption_factor.py`, the freed-spectrum pin, and a TOPAS v6
  cross-code record under `tests/data/tof/topas_absorption_factor/`. On #1867
  (2026-11-29) the reporter wrote that the PR comes after the WP is filed. The
  2026-11-27 ruling allows one time-of-flight PR open at a time, and T-5 (#2018)
  is open, so the PR waits on it. A second build here would duplicate that
  branch. Two items are open on the thread and unanswered. (1) The reporter asks
  whether the `SPECIMEN_ABSORPTION_TOF` line should name the incident-spectrum
  coefficients freed beside the factor, since pairwise correlations cannot show
  why its esd grew (8.8e-4 freed against 6.5e-6 held). That is a reader-output
  change and a ToF design call. (2) Their dataset's net factor comes from a
  vanadium can around the specimen and a bare vanadium rod, so they read A_B as
  a net factor of the histogram. Next: no runner takes this WP. Review the
  reporter's PR when it opens, after #2018.
- **2026-12-01** — PR #1548 merged (`bf76c1009`), so the bank this WP extends
  is on `main` and nothing blocks the work. Priority back up to P2, the rung
  the rubric gives it; it went down a rung on 2026-11-27 only to wait for
  #1548. Context's statements about the code, written at #1548's head, hold at
  the merge: `_absorption_terms`, `CompiledTOFModel.absorption`, the refusal of
  a scalar `mu_r` and `mu_t` at compile, and the two report codes. Next: the
  reporter's PR, in the order they choose against T-5, after the size-unit PR
  ([2328](2328-the-tof-bank-fit-t2-t3-follow-ups.md)).
- **2026-11-27** — created, from the 2026-11-27 issue triage (issue #1867). A
  bank fit has no way yet to refine an absorption trend in wavelength, and this
  file schedules one after PR #1548. Checked against the tree at `172ce1c97` and
  #1548's head `78c27cf36`: the issue's statements about the code hold; the sign
  measurement is in Context; no open WP owns it: 2146 is the ISIS iparm reader and
  2056 and 2070 are constant-wavelength neutron work. Next: wait for #1548, and
  read the reporter's reply on the sign.
