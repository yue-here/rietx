# WP-2324 — A constant-wavelength line the pseudo-Voigt cannot draw: a flat top and an empirical asymmetry, measured first and refined only on a standard

Milestone: unscheduled · Status: 🔄 2026-12-15 — the box term's machinery is on main (PR #2025) and its four calls are settled (2026-12-15 entry); the compiled box kernels, the code, the structured fields, the CW calibration plan and the Bérar–Baldinozzi term remain
Track: The specimen is not an angle, and the neutron follow-through
Depends on: 2056 soft (its diagnostic, merged in PR #1493, is the low-angle half's first rung)
Priority: P3 2026-12-01 — a workaround covers it: the misfit shows in the residual and the asymmetry is held at 0 by protocol; no number is silently wrong that a held term would fix, and the cost to coordinates is unmeasured

## Goal

On constant-wavelength neutron data, a residual code names the lines whose top is flatter
than any pseudo-Voigt, with each line's box width and its esd. Two opt-in instrument terms
exist beside FCJ, each refinable only in a calibration fit on a standard and held on a
sample fit: a pseudo-Voigt convolved with a centred box of width b(θ), and the
Bérar–Baldinozzi asymmetry. Off, every earlier number is reproduced bit for bit.

## Context

Two issues by mustachefeeling, filed separately, combined here because they share the
seam (an instrument line-shape term in `model/profiles/`), the fixture (the HRPT NAC
standard) and the decision of how an instrument term is kept off a sample fit.

**#1913 (2026-11-30): a flat top.** On two public standards the high-angle lines are flatter
on top than any pseudo-Voigt: HRPT (SINQ) NAC at 1.886 Å, and BT-1 (NIST) Al₂O₃ SRM 1976a at
2.078 Å, with a third at HB-2A (GSAS-II tutorials, Cr₂WO₆). Window fits outside rietx earn
a box (ΔBIC ≥ 10, b > 3 esd) on 8 NAC lines at 126-158° and 6 Al₂O₃ lines at 81-147°, with
b about equal to the pseudo-Voigt FWHM (0.98-1.17). The width follows b = β(tan θ − t₀),
held at b ≥ 0: β 0.360(4)° and onset 80(2)° on NAC, β 0.620(15)° and onset 18(3)° on Al₂O₃.
A pure wavelength band (b ∝ tan θ) is rejected on both. Negative arm (rietx's own model
plus noise) earns no box; a planted box is recovered within 0.02°. A two-line doublet at
b/2 fits about as well, and the data do not choose between box and doublet. On NAC rietx's
χ²/point is 9.3-10.9 at 126°, 149° and 158° against a median of 1.8; freeing both
Lorentzian terms drives x and y to ±0.18 under `HIGH_CORRELATION` and closes no window.
These numbers are the reporter's, measured outside rietx, and are not reproduced here.

The proposal's order: the code first (`PEAK_FLAT_TOP_UNMODELLED`, Rule 1's third kind:
whether the flat top is the instrument's or the sample's needs a standard measured in the
same setting), then the term. The term's lock: β and t₀ refine only in a declared
calibration fit on a standard with its cell held; `save_instrument_profile` stores them with
their setting; on a sample fit a plan that frees either raises before any work, unless an
override names the parameter and a reason, which every report then prints. The closed
form is the difference of the pseudo-Voigt's cumulative function at ±b/2 over b (erf for
the Gaussian part, arctan for the Lorentzian part), with analytic derivatives.

**#1499 (2026-11-09): the Bérar–Baldinozzi asymmetry, WP-2056's remainder.** WP-2056's
point 2, the info code `LOW_ANGLE_ASYMMETRY_UNCALIBRATED`, is in PR #1493 (open). Point 1
is an opt-in term multiplying the profile by
1 + [P₁F_a(z) + P₂F_b(z)]/tan θ + [P₃F_a(z) + P₄F_b(z)]/tan 2θ, with F_a, F_b odd in
z = (2θ − 2θ_k)/FWHM, so area is kept and no long tail is drawn (Bérar & Baldinozzi 1993,
*J. Appl. Cryst.* 26, 128-129; take F_a and F_b from the paper before coding). Motivation:
on Ba₂FeSbSe₅ at 1.5 K one tied FCJ ratio draws a tail the 9.35° magnetic line lacks, so the
protocol holds the asymmetry at 0. #1913 adds that one FCJ ratio cannot follow NAC's
asymmetry at 51-61° either (split pseudo-Voigt wins by ΔBIC +56 to +101 there; freeing S/L
and H/L apart gives `FLAT_DIRECTION`). #1499 also carries two asks from #1493's review: the
per-line shifts as structured fields on the finding rather than message text, and ranking
the three asymmetry treatments on the lowest line's FWHM, η and centroid (Rule 1's second
kind) rather than leaving the comparison to a skill recipe.

**Practice.** `docs/practice.md` § Axial divergence quadrature: MAUD and EasyDiffraction
use an empirical or Bérar–Baldinozzi asymmetry; GSAS-II, RIETAN-FP and FullProf use FCJ.
TOPAS offers `hat`, a box convolution whose width takes an equation (practice.md, the
parametric table, Tech. Ref. Table 2-3). Whether FullProf also offers Bérar–Baldinozzi
through its asymmetry parameters is recall, not checked.

**Checked against the tree at `adc4fcd79`.** `ProfileTCHZ.shape` is `"tchz_pv"` or
`"voigt"`; no box or Bérar–Baldinozzi term exists under `model/profiles/`;
`LOW_ANGLE_ASYMMETRY_UNCALIBRATED` is not on main (it is #1493's); the calibrate → save →
load → sample workflow exists for lab data and has no constant-wavelength neutron plan.

**Tiers.** The code's bars (ΔBIC 10, 3 esd, a signal bar) are new judgement, set by the
reporter on NAC, Al₂O₃ and HB-2A, all now development data; each needs an `_audit` row. The
terms are physics with a cited form and ship *not yet validated*: no independent
measurement of an instrument's true line shape is held.

### Inherited

- **2026-12-22, from the issue triage:** the width-row issue that the 2026-12-15 entry says is
  owed is filed as #2473. It is placed in WP-2084's `### Inherited`, so no reminder is due on
  #2025. A box freed on NAC still ends with Γ_G² under zero near 149° until that WP decides.

- **2026-12-21, from [2056](2056-a-low-angle-asymmetry-cw-neutron-cannot-calibrate.md) (closed):
  two changes to `LOW_ANGLE_ASYMMETRY_UNCALIBRATED` left owed by PR #2227.** Michael's
  follow-ups to #1493 merged on 2026-12-20, and WP-2056 is closed, so this work package holds
  them beside its own task on the warning's structured fields. (1) Ruled by Michael on the PR,
  2026-12-15, and not built: lines of different phases within `VALIDITY_RADIUS_FWHM` of each
  other count as one line, whose magnetic fraction decides. Today the warning turns on which of
  two such lines sorts first, so a nuclear line 1e-5° above a magnetic one anchors it and the
  same line 1e-5° below silences it. Michael said this comes as his own follow-up PR. (2) Not
  ruled: whether `report/magnetic.py`'s `_solve_shifts` should fall back to one line at a time
  on a conditioning criterion. Today the fallback depends on rounding, so at a 1e-5° gap it
  falls back on macOS and keeps the joint solve on Linux, and the test asserts only what holds
  on both. A criterion adds a threshold and an audit row; Michael left the call to the
  maintainer.

- **2026-12-17, from [2374](2374-the-agent-written-tests-measured.md) (the planted-error
  measurement of the agent-written tests): the box windows, a shift equation's column and
  the tail's root-finder each have results no fast test checks (PR #2025, #2278, #2286).**
  WP-2351, which wrote the tail and the shift-equation change, is closed. This work package
  owns the box and holds the tail's other note, so all three are filed here. WP-2374 planted
  small errors, one at a time, in the lines PR #2025, PR #2278 and PR #2286 wrote and ran
  every fast test that executes each line. Each error below changes a result or a message,
  and no test fails. These are missing tests: no defect was found in the code. The judge's
  reading of each, and the test that would catch it, are in
  `2374-measure/rulings/rulings-*.json` under the fault id (the five in `tail.py` were ruled
  by WP-2374's first session and have rows in `2374-measure/results/stage1-faults.json`
  only). Line numbers are those of `4e4e190eb`. Checked on main at `28b7054f2` (2026-12-17):
  every faulted line is still there and none is caught by a test changed since (how:
  WP-2374's handover entry of that date).
  - Window sizing with the box live (`model/forward.py`: `window_sizing`, 2025-03 and -04;
    `compile_model`'s `_size_family`, 2025-06; medium confidence on two). The compile adds
    half the box width to each window half-width and `window_sizing` repeats the rule. The
    half can become 0.505, the `+` a `-`, or the term can be dropped when the box is on, and
    nothing fails: the box fits are checked for recovery within 3 esd and for
    `loss < WINDOW_AREA_TOL`. Broad high-angle lines then lose tail intensity. Missing: with
    the box live, `window_sizing` at the compile's values reproduces `CompiledPhase.win`
    exactly, the box twin of the check in `tests/test_window_slack.py`.
  - `peak_equation_partials` (`model/forward.py`, 2278-03, medium confidence). No test frees
    a phase `shift` peak-equation coefficient beside a live box or tail. Its analytic column
    must also carry the box width or tail extent read at the drawn position, and a short
    column changes the esd. Missing: that model in the comparison
    `test_every_analytic_column_matches_fd_with_the_box_live` makes, and its tail twin.
  - `_illinois` (`model/profiles/tail.py` line 380; 2286-01, -05, -12). No test drives the
    root-finder into its bisection fallback, `0.5 * (a + b)`, so three errors on that line
    pass.
  - `tailed_fwhm` (same file, lines 437 and 452; 2286-11, -16). It is tested at one Γ, so a
    bracket tolerance of `tol/Γ` in place of `tol·Γ` passes. The tolerance is far under any
    test's at that Γ either way. Missing: a width at a much smaller Γ, held to the same
    relative tolerance.

- **2026-12-16, from WP-2351 (closed, PR #2311): a compiled tail kernel belongs with the
  compiled box kernels.** The compiled tier declines a live tail to numpy as it does a box.
  A residual on a lab pattern takes 0.6-0.9 s with a tail against 3 ms without, and one
  Pawley fit with a tail took about 25 s. `model/profiles/tail.py` holds the closed form and
  its small-extent series. Both kernels would ship in one `rietx-kernels` minor release, so
  build them together, or say here why not.

- **2026-12-15, from WP-2351 (branch `claude/vigilant-rubin-djxgua`).** Two box gaps found
  while threading the exponential tail through the same seams. (1) Fixed there, not here:
  `CompiledModel.instrument_equation_partials` gave an instrument `shift` coefficient an
  exact column carrying ∂pos only, but the box width reads tanθ at the drawn position, so
  with `box_b ≠ 0` that column was short with no error raised; it now declines its exact
  form under a live box (and a tail), as `peak_equation_partials` already did for a phase
  shift. No cross-backend config combines a box with an instrument equation, so add one.
  (2) Fixed there too: `report/magnetic.py` `_line_profile` called `_reflection_profile`
  without `box=`, so a live box on a magnetic phase raised `_need_box`'s AssertionError
  there (loud, not silent); it now passes the box and WP-2351's `tail=` beside it. No test
  yet drives the magnetic report with a live box, so add one.

- **2026-12-08, from WP-2338 (PR #2092): the HRPT NAC fixture reads directly once that PR
  merges.** `read_pattern` claims PSI's `.dat` as `fullprof_ins8` and returns the counts with
  the file's own σ, `lambda` as `wavelength` metadata. The NAC8 file is not vendorable (PSI's
  terms are non-commercial), and WP-2338 never read the real file, so the first session that
  reads it here checks it reads to 3220 points, 3.55-164.5°, and says so in WP-2338's log.
- **2026-12-05, from the issue triage (#2019): the HRPT NAC fixture has no reader yet.**
  `read_pattern` refuses PSI's HRPT `.dat` layout (a counts block, then a σ block) by name at
  `e40199d9f`. WP-2338 files the reader. Until it lands, this WP's NAC fixture needs a
  conversion by hand, and once it lands the fixture reads directly with the file's σ.
- **2026-12-06, from the issue triage (#2027, PR #2055): the box kernels land here, in two PRs.**
  Mike's fork branch `wp2324-box-kernel` adds four box kernels to `rietx-kernels` 1.6.0
  and the caller that uses them. They land under this WP, as 1.5.0 landed under WP-1548
  (PRs #1557 and #1554). The crate PR goes first: version 1.6.0, `kernels.yml`, and the
  raw-kernel tests, which skip on a 1.5 wheel. After `kernels-v1.6.0` is tagged and
  published, the caller PR raises `KERNEL_FLOOR` to 1.6 and the pin to `>=1.6,<2`, since
  `docs/RELEASING.md` § The kernel wheel raises the floor when rietx starts calling a new
  kernel. The tag and the `pypi` approval are the maintainer's. The platforms the branch
  has not built (Linux aarch64, Windows, macOS x86-64) are the crate PR's own `kernels.yml`
  matrix, which builds and tests all five wheels before any tag, so they need no WP of
  their own. A red `test macos-x86_64` job is WP-1987's open defect until shown otherwise.
  `kernels.yml` asserts that each earlier kernel set is present, so its tests cannot skip
  on a wheel; the box kernels need the same line. Neither PR opens before #2025 merges.
  Checked against the tree at `a3caf756b`: the crate is 1.5.0, `KERNEL_FLOOR = "1.5"`, and
  no box kernel is in `kernels/src/`.
  Mike's five calls, each settled by Claude on 2026-12-06 and checked blind:
  (1) `erf` and `erfc` come from the `libm` crate, under the compiled tier's rule 3 (one
  stated bound asserted on every wheel, the reason SLEEF was ported); the platform C
  library differs per platform and scipy's capsule ties the wheel to scipy's internals.
  (2) Rows under the small-box switch are computed in Rust too, under rule 4 (one path
  per process, never per call); a per-row numpy fallback splits finer than a call.
  (3) The two-PR order above, under the floor rule; the one-PR 1.4.0 shape would run box
  fits on numpy under a 1.5 wheel without saying so.
  (4) The five-term scatter stays on `np.bincount`: all of `accumulate_planes` is 0.056 s
  of a profiled 1.8 s box fit, and both paths are bit-identical. A fix need not be a major
  bump, since a new N-term kernel is a minor; it waits for a fit where the time matters.
  (5) The 1.6.0 wheel ships a notices file covering every crate it links statically
  (`libm`, pyo3, rust-numpy and their run-time dependencies) through `license-files`, as
  `sleef.LICENSE` is shipped. The MIT notice condition reaches a binary copy, and the
  1.0-1.5 wheels already omitted pyo3's and rust-numpy's, so the class is fixed at once.
  The runner-up was `libm`'s notice alone.
  Found on the way, and reproduced at `a3caf756b`:
  `tests/test_docs_consistency.py::test_a_path_is_judged_by_what_a_commit_holds_never_the_disk`
  asserts that `kernels/target` does not exist. `kernels/README.md`'s build creates it, so
  the test fails in every checkout that built the crate, while CI never builds it there.
  The crate PR's session meets it first, so the fix is its: plant the directory-only rule's
  absent path in the test instead of asking the disk.

## Non-goals

- Turning either term on by default, or any automatic action on a high χ².
- The X-ray polarisation form inside Sabine extinction (#1905's out-of-scope note).
- TOF line shapes (the back-to-back profile is #1548's).

## Tasks

- [ ] Reproduce the flat-top window statistic on the NAC and SRM 1976a BT-1 patterns from
      this tree, with the negative and planted arms; record the numbers here.
- [ ] `PEAK_FLAT_TOP_UNMODELLED`: per isolated line ΔBIC and b with esd, the tan θ trend,
      reported whether or not it fires; `_audit` rows for its bars; help and skill rows.
- [x] Decide with the maintainer, before the terms: the width law (absolute b = β(tan θ − t₀),
      or a fraction of the Gaussian FWHM); box only, or box and doublet ranked in the
      calibration fit; and the sample-fit lock (raise with a named override, or raise with
      none). Record each as `Decided YYYY-MM-DD`. Decided 2026-12-15 (settled by Claude,
      checked blind; agreed in the maintainer's posted review of #2025 on 2026-12-07): the
      absolute law; box only; no lock. Grounds in the 2026-12-15 entry.
- [x] The box term: closed form, analytic derivatives, a `test_cross_backend.py` config,
      `help.py` entries, the Theory tab's equation; bit-identical at b = 0. (2026-12-04:
      `model/profiles/box.py`, `ProfileTCHZ.box_a`/`box_b`, config `families_box`,
      theory § Monochromator box; no lock, no code, no plan — see the handover.)
- [ ] A constant-wavelength neutron calibration plan beside `lab_calibrate`.
- [ ] The Bérar–Baldinozzi term (#1499 item 1), the same gates as the box, P = 0 bit-identical.
- [ ] After #1493 merges: structured fields on `LOW_ANGLE_ASYMMETRY_UNCALIBRATED` (#1499 item 2).
- [ ] Tests: off-state bit-identity; closed forms against numerical convolution; analytic
      Jacobian against finite differences; freeing a term on a sample fit raises. (The
      box's first three are in `tests/test_monochromator_box.py`, 2026-12-04. There is no
      lock, so there is no sample-fit refusal to test: settled 2026-12-15.)
- [ ] Skill: the code's row in `references/diagnostics.md` and a routing line for the
      calibration route; say at handover if none is needed.

## Acceptance

`.venv/bin/python -m pytest tests/test_cross_backend.py -k box` and the new term tests pass;
the fast suite's counts move by exactly the tests added; every existing golden unchanged.

## References

- Issues #1913, #1499; WP-2056 (PR #1493).
- Bérar, J.-F. & Baldinozzi, G. (1993). *J. Appl. Cryst.* 26, 128-129.
- Albinati, A. & Willis, B. T. M. (2006). *International Tables for Crystallography* Vol. C, ch. 8.6.
- Thompson, P., Cox, D. E. & Hastings, J. B. (1987). *J. Appl. Cryst.* 20, 79-83.

## Handover log

- **2026-12-15** — a correction to the 2026-12-13 entry, in a bookkeeping PR (#2255) written by
  a ghostshift runner; it changes no code. That entry said the four calls proposed on
  2026-12-04 still waited on the maintainer. None of them does. The first three were agreed
  in the maintainer's posted review of #2025 on 2026-12-07 ("Yue sees these as settled
  calls"), and he merged #2025 on 2026-12-13 with them in it. The fourth was already answered
  by his ruling of 2026-10-23. A Claude settlement inside a review is evidence, not a ruling,
  so calls 1-3 went through the decision funnel's blind check on 2026-12-15, and the checker
  agreed with each pick. The decision task is ticked. The WP stays open for the tasks below.
  - **Call 1, the width law: settled by Claude under measurement, the derivation and
    practice, checked blind.** The width is absolute, b = |box_a + box_b·tan θ| in degrees
    2θ. On NAC one law reproduces the separate per-line box fits to 0.01-0.03°. The law is
    derived from Bragg's law at the monochromator, with the tan θ / tan θ_M coupling from
    Caglioti, Paoletti & Ricci (1958). TOPAS's `hat` convolution also takes a width written
    as an equation. Alternative weighed: a width as a fraction of the Gaussian FWHM.
  - **Call 2, box only: settled by Claude under DESIGN-RULES Rule 5 *Direction*, checked
    blind.** Nothing is built before a case needs it. The two-line doublet at b/2 fits about
    as well, and no user case asks for it, so it stays a named alternative in the docs.
    Alternative weighed: build the doublet and rank both in the calibration fit.
  - **Call 3, no sample-fit lock: settled by Claude under Rule 1's unanimity gate and the
    2026-12-05 and 2026-12-06 rulings, checked blind.** A refiner with no standard measured
    at the same setting refines instrument terms on the sample, so a refusal is not an action
    every competent refiner would take. The 2026-12-05 ruling (the package never frees what
    someone fixed) and the 2026-12-06 one (a loaded calibration holds its terms, built by
    WP-2365) leave only the caller's own explicit request to free the box. Alternatives
    weighed: refuse with a named override, or refuse with none. So the sample-fit refusal
    test in the Tests task is moot.
  - **Call 4, the box trading with U: settled by the maintainer's ruling of 2026-10-23**, as
    the audit row `ProfileTCHZ:u` records. The physical condition Γ_G² ≥ ε is held by the
    default solver and guarded under TRF by `RESOLUTION_NOT_POSITIVE`. A box changes nothing
    in that.
  - **Owed by Mike, not a decision.** Review round 2 of #2025 (2026-12-13) asked him to file
    the width-row gap as its own issue: the solver's Γ_G² rows sit only at reflection
    positions, and a row is dropped when the cell has moved it. A search of issues created
    since 2026-12-13 for `gaussian_width_inequalities` or `RESOLUTION_NOT_POSITIVE` finds
    none. The next issue batch can remind him on #2025.
  - **Next**, in order: (1) the kernel crate PR, then its caller PR, by Mike on his branch
    `wp2324-box-kernel` (issue #2027). (2) `PEAK_FLAT_TOP_UNMODELLED`. (3) Structured fields
    on `LOW_ANGLE_ASYMMETRY_UNCALIBRATED`, which depends on nothing else. (4) The CW-neutron
    calibration plan, which frees the box on a standard and holds it on a sample, then the
    Bérar–Baldinozzi term.
- **2026-12-13** — PR #2025 merged, as merge commit `a38968482` (head `395ccfcfa`). Close-out
  entry, PR #2214, written by a ghostshift runner; it records the merge and changes no code.
  The box term is now on main. A refiner can give a constant-wavelength instrument a
  flat-topped line shape, refine its two coefficients on a standard and hold them on a sample.
  One defect was found and fixed on the way in. Main's new batched Jacobian builder dropped
  the box width from the cell and width columns, so with a box live the analytic cell column
  disagreed with finite differences by 3.7e-05. Everything else the WP promised beyond the machinery is still to do,
  so the WP stays open.
  - **The defect.** PR #2202 (WP-1945, merge `60f209a67`) batched the peak-chain columns. Its
    builder carries four per-peak scalars per column (intensity, position, width, mixing)
    and had no slot for the box width. Merging main into the branch (`edc9de998`)
    turned CI run 49141490508 red on two tests, on every leg:
    `test_monochromator_box.py::test_every_analytic_column_matches_fd_with_the_box_live`
    (`phases.0.cell.a` analytic against FD, 3.71e-05) and
    `test_cross_backend.py::test_every_fd_column_meets_a_converged_oracle[families_box]`
    (`phases.0.cell.a` 1.09e-03 from the truth against a 1e-03 bar). The branch head before
    that merge, `66206350d`, lacks `60f209a67` and was green. Mike's `2fd0f219b` adds the fifth
    scalar to `_batched_chain_columns`: the box width read at the column-batched positions,
    differenced against `pp.d_box` like the other three planes. A new test,
    `test_the_batched_cell_and_width_columns_carry_the_box`, holds the batched columns to the
    per-column bytes; its commit says it fails on the old code (not re-run here). CI on
    `2fd0f219b` (run 49143781449) was green.
  - **What else landed after the 2026-12-07 entry.** `54f98bb9d`, a docstring only:
    `ParameterTable.commit` lists the box sign flip beside its other chart moves, and its ±1
    return names it. Then merges of main. Mike's merges at `66206350d`, `204cb6a0d` and
    `4d82d08f7` rebuilt the committed GUI dist from the merged sources; `e5964ef41` kept both
    0.63 schema notes, #2058's first. The shift's `0cd159ada` resolved conflicts in the three
    dist files alone (`git show --remerge-diff` lists only `app.js`, `next.js` and
    `build-info.json`), rebuilt with node v24.22.1. `395ccfcfa` is a clean merge with no
    resolution of its own. Nothing else in the PR lacks an entry above.
  - **Measured.** CI run 49175591163 and the GUI frontend run were green on `395ccfcfa`. On
    merged main `a38968482` (darwin/arm64, CPython 3.12.10, a `[dev]` venv without jax or
    torch, one run): `tests/test_monochromator_box.py` and `tests/test_cross_backend.py -k box`
    gave 83 passed, 4 skipped. `test_monochromator_box` collects 79. The 4 skips are the
    cross-backend box rows of jax and torch, which this venv lacks.
  - **Unblocked by this merge.** (1) The compiled box kernels (the 2026-12-06 Inherited note,
    issue #2027): the crate PR for `rietx-kernels` 1.6.0 may now open, then the caller PR.
    (2) WP-2351's exponential-tail kernel, which waited on this seam; a note is in its
    `### Inherited`. Already unblocked before this entry: PR #1493 merged on 2026-12-06
    (`8748de49d`). Checked at `a38968482`: `LOW_ANGLE_ASYMMETRY_UNCALIBRATED` still reports its
    per-line shifts only in message text (`report/magnetic.py`, `low_angle_asymmetry_findings`),
    so the structured-fields task is open and can start.
  - *(Wrong, corrected by the 2026-12-15 entry: all four were settled.)*
    **Still waiting on the maintainer**, unchanged since the 2026-12-04 entry: the width law,
    box only or box and doublet, the sample-fit lock, and the box/U trade. No ruling is
    recorded in this file or in `docs/rulings.md`.
  - **Next**, in order: (1) the maintainer's rulings above, since they decide how the
    calibration plan frees the box. (2) The kernel crate PR, then its caller PR, by Mike on
    his branch `wp2324-box-kernel`. (3) `PEAK_FLAT_TOP_UNMODELLED`. (4) Structured fields on
    `LOW_ANGLE_ASYMMETRY_UNCALIBRATED`, which depends on nothing else. (5) The CW-neutron
    calibration plan, then the lock if ruled, then the Bérar–Baldinozzi term.
- **2026-12-01** — created, from the 2026-12-01 issue triage (issues #1913, #1499). Checked
  against the tree at `adc4fcd79`: no flat-topped or Bérar–Baldinozzi term exists, and
  `LOW_ANGLE_ASYMMETRY_UNCALIBRATED` is only in PR #1493. No open WP owns the work: WP-2056
  closes with #1493 and names the asymmetry term as left over; WP-2012 owns the two FCJ
  ratios' interchangeability, not a new shape; WP-2074's residual rows were ruled on demand
  only and name no line-shape term. Combined because the two terms share the seam, the NAC
  fixture and the lock decision.
- **2026-12-04** — the box term's machinery, branch `wp2324-monochromator-box`.
  A refiner can now give a constant-wavelength instrument a flat-topped line shape: the
  pseudo-Voigt convolved with a box whose width follows one angle law per instrument,
  b = |box_a + box_b·tan θ|, refined on a standard and held on samples like U V W. On the
  public NAC calibration pattern the one law reproduces the box widths separate per-window
  fits had found (0.42/0.39, 0.75/0.75, 1.02/1.01, 1.59/1.57° at 126, 142, 149, 158°); that
  agreement is the evidence, and the χ² (2.30 to 1.79 with two parameters) only follows it.
  On the BT-1 corundum standard it helps too, with a different focusing angle, as the
  physics expects.
  Nothing yet *tells* a refiner the box is needed (no code), nothing stops it being freed on
  a sample (no lock), and the box trades with U enough to push the Gaussian width to zero
  near 149° on NAC: what to do about that is a question for the maintainer.
  No code, no lock, no calibration plan, no Bérar–Baldinozzi term, no doublet: each stays a
  task above.
  - **Built.** `model/profiles/box.py`: Ω_b = [C(x + b/2) − C(x − b/2)]/b over the
    pseudo-Voigt's cumulative function, the Lorentzian difference by atan2 and the Gaussian
    one by erf/erfc without cancellation, and the four partials (x, Γ, η, b) in closed
    form. Below `BOX_SERIES_RATIO` = 0.05 Γ the box mean is a five-point Gauss–Legendre sum
    written as pV plus node differences, so b = 0 gives pV exactly. erf and erfc joined the
    backend vocabulary (numpy, jax, torch). `ProfileTCHZ.box_a`/`box_b` are opt-in
    `Parameter | None`; the per-reflection width b = |box_a + box_b·tan θ| is read at the
    drawn position (`CompiledModel.box_widths`) and the peak chain differences it against a
    ∂Ω/∂b plane, so the box columns and the box's coupling into zero, cell, λ and the
    specimen offsets are analytic. Off (undeclared, or declared at 0 and held) the compile
    takes the earlier path: residual and Jacobian `array_equal` to it.
  - **Refusals.** `shape="voigt"` beside a live box; freeing the box from box_a = box_b = 0
    (a centred box is even in b, so every box column is exactly zero there: the
    `_collect_microstrain` precedent); a bare number for either coefficient; a declared box
    on a flight-time bank; FullProf and TOPAS writers on a live box. The .prm and .instprm
    writers say "not written" rather than refusing.
  - **Windows.** Half-width + b/2 at the compile values; a stage freeing a coefficient
    adds it as one more movement family (`_MOVE_SHAPES` "box_a" shape 1, "box_b" shape
    tan θ) under the existing `WINDOW_MOVE_FWHM` = 3 rule and its 0.3° cap. No new constant.
  - **Planted recovery** (synthetic LaB₆, CW neutron 1.5 Å, 10-160°, truth 0.8/−0.47, start
    0.1/0.0, one stage): 0.7985(26)/−0.4690(30), window loss 0.0021. Negative arm: both
    within 3 esd of 0, widest box under 0.05°. The esd near zero is not meaningful
    (∂Ω/∂b → 0): a "b > 3 esd" bar for the code would need a profile-likelihood reading.
  - **Proposed, for the maintainer** (not decided): the law is |box_a + box_b·tan θ|, which
    holds the sharp-monochromator, mosaic, wavelength-band and constant-box cases as special
    values (the derivation is in the Theory tab); box only, the doublet left as a ranked
    alternative for the calibration fit; the sample-fit lock deferred, since a competent
    refiner with no same-setting standard refines instrument terms on the sample (Rule 1).
  - **Not yet validated**: no independent measurement of an instrument's line shape is held.
  - **No floor on box_a.** (a, b) and (−a, −b) draw the same width, so a floor at box_a ≥ 0
    loses no law, but it is a trap: on the NAC calibration a start at (0.1, 0) walked to
    the floor and stopped at (0, +0.223), χ² 2.118, because reaching the other
    representative means passing through a = 0 with b > 0. With both signs open, starts
    (0.1, 0), (0, 0.1) and (0, −0.1) all reach χ² 1.789. Both coefficients now carry the
    width ceiling either way; `test_a_law_and_its_mirror_draw_the_same_pattern` holds the
    identity. The synthetic fits did not reproduce the trap, so the evidence is this
    real-data run, not a test.
  - **Real data** (public files, all three now development data in Rule 2's sense: the
    NAC fit chose the sign rule above; the tree at `e21fe6c6f`; the NAC recipe is the CaF₂
    calibration's stages plus a final stage freeing box_a and box_b from (0.1, 0)):

    | pattern | arm | χ² | Rwp % | ΔBIC vs off | box_a | box_b | b = 0 at 2θ |
    |---|---|---|---|---|---|---|---|
    | NAC (PSI, Ge 511) | off | 2.300 | 7.28 | — | — | — | — |
    | | box | 1.789 | 6.42 | −1590 | −0.332(22) | 0.367(7) | 84.3° |
    | | box freed with U V W | 1.789 | 6.42 | −1591 | 0.332(22) | −0.367(7) | 84.3° |
    | SRM 1976a (BT-1, Ge 311) | off | 1.568 | 10.05 | — | — | — | — |
    | | box | 1.348 | 9.31 | −671 | −0.113(28) | 0.624(22) | 20.6° |
    | Cr₂WO₆ 150 K (HB-2A) | off | 2.361 | 9.72 | — | — | — | — |
    | | box | 2.265 | 9.51 | −163 | −0.437(90) | 0.636(57) | 68.9° |

    The NAC widths the law gives at the four high-angle windows (0.39, 0.75, 1.01, 1.57° at
    126, 142, 149, 158°) match the separate per-window box fits (0.42, 0.75, 1.02, 1.59°),
    and the window χ²/pt there falls from 9.9/4.9/10.9/9.3 to 5.7/1.5/2.8/1.3. The two
    instruments' zeros differ (84° and 21°): one law per instrument, refined on its
    standard, which the two-parameter form allows. **What the maintainer should see:** the
    box trades with U (NAC: U 0.090 → 0.016, ρ(U, V) −0.991), and the Gaussian Caglioti
    width then reaches zero near 149° (`RESOLUTION_NOT_POSITIVE`: 8 points at −8e-6 deg²,
    144 points on the route that frees the box with U V W). Freeing box_a alone (a constant
    box) returns to b = 0 with no gain; the esd it prints there (≈ 250) is the
    meaningless-near-zero esd above.
  - **Measured** (the fast selection, `-m "not slow" -n 8 --dist loadgroup`, a Linux x86_64
    workstation, CPython 3.12.14 venv with `[dev,jax]`, no torch; one run's figures):
    on `9a010bff5`, the final tree, 17034 passed, 310 skipped, 31 xfailed, 0 failed, 332 s,
    peak 27.0 GB. The first run, on `e21fe6c6f`, failed 3 (the feature registry did not
    claim the box, and one test read text without `encoding=`), fixed in `064305c3c`.
    Collect-only against `a9ecb289f`: +74 at `e21fe6c6f`, exactly the added tests
    (test_monochromator_box 65, test_cross_backend 8 box rows, test_help 1), and the
    review fixes add 5 more; no new skip. `test_cross_backend.py -k box`: 6 passed and 2
    torch rows skipped there, 8 passed on the Mac (arm64, `[dev,jax,torch]`). The 26
    added test functions cost 4.0 s together (`tests.added_test_times`, that run's
    junit), the slowest 2.9 s; none joins the slow tail.
  - **Review** (an independent Opus reviewer, read-only, in place of `/code-review`, whose
    runner writes into the session's own checkout). Sound: the closed form and its five
    outputs against 140-digit mpmath (worst 1.2e-14 relative in Ω, 1.9e-10 in ∂Ω/∂b),
    the off state, ties and variables onto the box, every analytic column against FD with
    the box live, the backends. Fixed, each with a test: a compile with no moving claim
    (the report's twin, the GUI preview) drew a box declared at 0 and held, so a voigt
    model holding one raised in its report; a wildcard glob freed a box at (0, 0) and the
    plan died mid-run (now declined like λ under a free cell; a literal still reaches the
    refusal, at the stage that names it, as unknown literals are reported at theirs);
    `PEAK_WIDTH_LAW_MISMATCH` fired on a correct box model (declines under a live box);
    Pawley overlap groups and M_ind's intervals ignored b (now Γ + b, and b/2 each side).
    Declined, left as stated: the box costs ~50× in the forward and ~35× in the bases
    (both branches evaluated per point, the compiled kernels off; correct, a speed WP if a
    box fit ever matters for time); `instrument_fwhm_deg`, the satellite and magnetic
    resolution checks, the Layer-1 validity radius and the exporters' width columns read
    Γ without b (each a diagnostic's scale, not a fitted number); declared extra peaks are
    drawn without the box (their widths are free); a flight-time compile refuses a box
    declared at 0 and held (broader than needed, harmless).
  - **Generality** (generality-review, 2026-12-04; pasted unedited but for its `###` headings, set
    bold so the session-start scan cannot read them as entries). Author's answer on (c): fixing
    the sign after each fit is proposed to the maintainer in the PR, not built.

    **`rietx.model.profiles.box.BOX_SERIES_RATIO` (tier 1, 0.05)**
    **holds.** The case for keeping it is stronger: it is a numerical setting (how accurately rietx computes, not what it decides), and tests hold its error under stated bars.

    | Q | Author's answer | Found | Verdict |
    |---|---|---|---|
    | 1 Decides | Where the box mean switches from closed form to quadrature | Below 0.05 Γ, a 5-point Gauss–Legendre sum is used (Γ = FWHM). Nothing about the answer is chosen | — |
    | 2 Kind | Arithmetic (row `evidence`) | A tier-1 numerical setting, not an ambiguity | agrees |
    | 3 Against | — | none found | — |
    | 4 For | "switch moves no value by more than either branch's own error" | `test_closed_form_is_the_box_mean_of_the_pseudo_voigt` checks ratios 1e-6 to 5 against quadrature, both sides of the switch, η 0/0.5/1, within 1e-11. `test_the_small_box_switch_is_continuous` checks Ω within 1e-14 and ∂Ω/∂b within 1e-10 at the switch. Γ is fixed at 0.8, but the form depends only on x/Γ and b/Γ | holds |
    | 5 Tier | 1 | Meets tier 1's "a test shows its error under a stated bar". The quoted 40-digit figures (2e-12, 4e-13) were "measured when the switch was set" (test docstrings), and no test reruns them. The row's citation of the test file for them overstates | holds |
    | 7 Record | — | None needed (not an action) | — |

    Would change: a b/Γ or η where the asserted bars fail.

    **`BOX_GL_ORDER` (tier 1, 5)**
    **holds.** Exactness to degree 9 is a theorem, and the same tests cover the shipped pair (order, switch). The "three points need 3e-3" claim only explains why 3 was not chosen and is not tested. Would change: as above.

    **`_GL_T`, `_GL_W`, `_GAUSS_Z` (tier 1)**
    **holds.** These are exact arithmetic, and I checked each by hand:
    - nodes √(5∓2√(10/7))/3 = 0.538469 and 0.906180;
    - weights (322±13√70)/1800 = 0.239314 and 0.118463, which leave a centre weight of 0.284446 = 128/450, so the five sum to 1;
    - 2√ln2 = 1.665109, the right erf argument for a Gaussian parameterised by its FWHM.

    Cases 3 and 4: none found. Would change: nothing short of a transcription error.

    **`ProfileTCHZ:box_a`, `ProfileTCHZ:box_b` (tier caller, None)**
    **holds for the `None` default.** Condition 1 is met. The bounds a declared coefficient takes are a separate question; see (c).

    | Q | Author's answer | Found | Verdict |
    |---|---|---|---|
    | 1 Decides | "off until the caller declares a coefficient by name" | `None` registers no parameter. Grep 2026-12-04: no plan in `strategy/` and no reader declares it, and no preset frees `instrument.profile.*`. `test_off_state_is_bit_identical` covers the off state | holds |
    | 2 Kind | ambiguity=1 | Agrees | holds |
    | 3 Against | — | none found. Every one of the seven programs ships the box off; TOPAS `hat` is opt-in (practice.md, not checked here) | — |
    | 4 For | — | Turning it on would be an action on a high χ², which the WP's non-goals exclude | — |
    | 5 Tier | caller | Condition 2: once declared, the value comes from the caller. The ±180 bounds are package numbers used once the switch is on, so the generality rule tiers them separately. `BOX_BOUNDS` is a dict the constant walk cannot see, has no row of its own, and inherits `TCHZ_CEILING_DEG`'s tier 3 (the widths' 180° ceiling) | holds; the bounds are judged under (c) |
    | 7 Record | — | `box_in_use`; the writers that refuse or say "not written" | holds |

    Would change: a default path (a plan, a reader, the GUI) that declares a coefficient.

    **(a) Window growth: box_a/box_b as movement families under `WINDOW_MOVE_FWHM`**
    `WINDOW_MOVE_FWHM` is the per-stage movement allowance, 3 FWHM, capped at 0.3°.

    **holds.** The case for it is stronger: no new constant, and the bound on a stage's movement is the existing re-solve (`StageResult.window_refit_loss`), not the allowance.
    - **Q1:** it decides how wide a frozen window is while the box grows.
    - **Q3, against:** the 3 FWHM was measured on *position* shifts on four lab and synchrotron protocols. Box *width* growth is new, and no measurement of it in FWHM is given (**none given**). On NAC the edge moves about 0.7° at 158°, past the 0.3° cap.
      - The rule sizes only a stage that a later stage refits.
      - The WP's NAC recipe frees the box in the last stage, so this sizing never ran on real data.
    - **Q4, for:** the edge moves by Δb/2 with shape 1 or tan θ, which is correct physics. The synthetic planted run lost 0.0021 of the window. An under-sized window costs one re-solve, never a wrong answer.
    - **Q5:** this is speed, under the Arithmetic-accuracy direction in the design rules.
    - **Q7:** `window_refit_loss`.

    Would change: a plan that sizes a box stage on real CW neutron data and reports how often it re-solves.

    **(b) Refusal to free the box from box_a = box_b = 0**
    **holds.** This is kind 1, decided by physics: Ω_b is even in b, so every box column is exactly zero and no step can leave it.
    - **Q3, against:** none found. The alternative, seeding automatically, would be the package choosing a value.
    - **Q4, for:**
      - it raises before any work;
      - it names the fix (`Parameter(value=0.1, vary=True)`);
      - it follows the `_collect_microstrain` precedent;
      - it is tested by `test_freeing_the_box_from_zero_is_refused`;
      - it uses `moving_paths`, so a tied box is caught.
    - **Notes:**
      - `Stage.seed` cannot seed it, because box_a has no floor at or above 0, so only the caller's own edit fixes it. The message already says so.
      - The test is exact equality. A start at 1e-12 passes and stalls in the same flat direction, and so does a fit that lands at b ≈ 0 (the handover's esd ≈ 250). No code reports either; that lies outside this item.

    Would change: a dissenting program that refines a hat width from zero by default.

    **(c) Bounds ±`TCHZ_CEILING_DEG` on both coefficients, no floor on box_a**
    **holds.**
    - **Ceiling:** it inherits a tier-3 constant the maintainer approved, kept for TRF's step scaling and never reached. The largest fitted |coefficient| is 0.64. For box_b the unit is degrees per unit tan θ, so "the widths' own ceiling" is reused rather than derived. That is harmless while it is never reached.
    - **No floor, case for:** the mirror identity, (a, b) and (−a, −b) drawing the same pattern bit for bit, is tested (`test_a_law_and_its_mirror_draw_the_same_pattern`).
      - In one NAC run, a floor trapped the fit at χ² 2.118 against 1.789. That is one run on development data, and no test reproduces it, as the author says.
    - **No floor, case against:** the reported signs depend on the route (NAC: −0.332/0.367 against 0.332/−0.367). This is stated in `help.py`, but a series trajectory or a stored profile could read it as a change.
      - Fixing the sign after the fit, rather than flooring it, was not considered.

    Would change: a reader of the stored coefficients that compares signs across fits, or a test that reproduces the floor trap.
  - **Next**, in order: (1) the maintainer rules on the three proposals above and on the
    box/U trade (accept the zero-width Gaussian at one angle as physics, or bound Γ_G² away
    from it while the box is free); that ruling decides whether the calibration plan frees
    the box with U V W or after them. (2) `PEAK_FLAT_TOP_UNMODELLED`, whose ΔBIC column
    these runs already measure per pattern. (3) The CW-neutron calibration plan, then the
    lock if ruled. A `rietx compare` row waits for a CW-neutron standard in its registry.
- **2026-12-07** — review round 1 (the maintainer's review of #2025 at `07cad585a`).
  - **One stored sign.** A commit after a stage that frees `box_a` flips both coefficients
    when `box_a` ended below zero (`ParameterTable._canonicalise_box_sign`), so a saved
    profile and a series trajectory carry the derivation's form, box_a = w >= 0. A negative
    `box_a` the caller held, or a pair whose `box_b` the caller held, is left alone; at
    `box_a` = 0 the rule is silent. The no-floor reasoning above stands for the path a
    stage takes; the sign is fixed after the stage, never as a bound.
  - **A source for the tan θ / tan θ_M coupling:** Caglioti, Paoletti & Ricci (1958) in the
    module docstring and the Theory section, with the flat-topped case stated as derived here.
  - **`rietx compare`:** no row for the box while the registry holds no constant-wavelength
    neutron standard; the row is added with the first one.
- **2026-12-04** — the box kernel takes one branch per element on numpy, and the lint check is green.
  A box fit is about four times faster, and no number changes.
  - **Built** (`0d2acc676`). `model/profiles/box.py` evaluated both of its branches at every point and selected:
    the closed form and the five-point quadrature, and inside the closed form three spellings of the Gaussian
    difference. Both choices are known before any transcendental is taken. The small-box switch reads Γ and b, one
    number per reflection, so a batched call sends each row to one branch. The Gaussian difference is folded onto
    |x|, which makes the two tails one expression, and numpy takes erfc on the tail elements and erf on the centre
    ones, each gathered by boolean index. The closed-form partials read the pseudo-Voigt at the box's two edges
    through `pseudo_voigt_basis`. The mask form stays as the traced backends' path, and as numpy's wherever the
    switch is not one value per leading row.
  - **Verified.** Each element sees the expression the masks would have selected, on the same operands. Against the
    kernel at `bb55fbb39`, all five outputs are `array_equal` on numpy (288k elements over seven broadcast shapes,
    with zero boxes, rows a part in 1e6 either side of the switch, and 134 per-reflection scalar calls), on jax and
    on torch. Two tests hold it: `test_one_branch_per_row_is_the_mask_form_bit_for_bit` (the symmetric and the
    FCJ-bucket shapes, the row form asked for directly so the comparison cannot pass by both sides taking the mask)
    and `test_a_switch_that_is_not_per_row_takes_the_mask`. The 140-digit check and the constants' measured errors
    in the entry above therefore stand as written.
  - **Measured** (darwin/arm64, `[dev,jax,torch]`, one run each, 1-min load about 3). The kernel alone: 5.1× faster
    in the forward and 5.3× in the derivative bases (110 → 22 and 190 → 36 ns a point; the plain pseudo-Voigt in
    numpy is 4.8 and 11.3). The NAC calibration with the box freed, nine stages: 18.3 s → 4.5 s, with χ², Rwp,
    box_a, box_b and their esds the same to the last printed digit; the same fit without the box is 0.6 s. This
    replaces the entry above's "~50× in the forward and ~35× in the bases", which was the first kernel.
  - **Lint** (`ab4ff3cc2`). The `lint` job failed at `bb55fbb39` on eleven Vale spelling errors: the two help
    entries named `box_a`, `box_b` and `save_instrument_profile` outside backticks, and "collimator", "collimated"
    and "convolves" were in no list. Identifiers are in backticks, the three words are in `docs/vale/terms.txt`, and
    the accept list is regenerated. Vale over the manual and the tutorials: 0 errors.
  - **Counts** (the fast selection, `-m "not slow" -n 8 --dist loadgroup`, a Linux x86_64 workstation, CPython
    3.12.14 venv with `[dev,jax]`, no torch; one run's figures, on `ab4ff3cc2`): 17037 passed, 310 skipped,
    31 xfailed, 0 failed, 422 s, peak 25.9 GB: the 17034 of the entry above plus exactly the 3 added cases, no
    new skip. The 22 touched and guard files with `test_cross_backend.py -k box` ran first (2152 passed, 57
    skipped, 2 xfailed; box rows 6 passed, 2 torch rows skipped).
    `test_monochromator_box` is 73 (the 70 above plus the 3 one-branch cases); no other file's count moves.
  - **A crash on Python 3.11, fixed** (the commit after `19c7851ca`). `0d2acc676` selected the erfc and erf
    elements through the ufuncs' own `where=`. The `fast py3.11 1/4` job segfaulted in it: scipy 1.17.1, the
    newest scipy a 3.11 install resolves to, returns wrong values from its special functions under `where=` and
    corrupts memory (reproduced on darwin/arm64 with numpy 2.4.6 on erf, erfc, i0e and gammaln; numpy's own
    ufuncs are right, and scipy 1.18.1 is right). The elements are now gathered and scattered by boolean index,
    which is correct on both and bit-identical to the mask form on both. Under numpy 2.4.6 and scipy 1.17.1 the
    kernel of `19c7851ca` dies in `tests/test_monochromator_box.py` and the fixed one passes its 73 cases. The
    package holds no other masked call into `scipy.special`. The index form costs 9-10 % of the kernel against
    the `where=` form (interleaved, one process), so the timings above are that much optimistic: back to back on
    a loaded machine the NAC fit was 4.7× and 5.0× faster than with the first kernel (29.4 s → 6.3 s and
    48.1 s → 9.6 s at a 1-min load of 7 to 8), and the kernel 4.4× in the forward and 5.3× in the bases. The
    workstation counts above are `ab4ff3cc2`'s; this commit was run on the box, cross-backend box, golden and
    audit files in both environments, and CI ran the selection on it.
  - **Next:** compiled kernels for the box. The remaining cost is that a live box declines the compiled tier. A
    scratch Rust loop over the same closed form, outside this branch, ran the NAC fit in 2.4 s at 8 threads. It
    needs `erf`, `erfc` and `atan2` held to a stated bound on every wheel, which the crate does not carry yet.
