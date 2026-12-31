# WP-2328 — the time-of-flight bank fit's T-2/T-3 follow-ups: the size unit, and what the reviews left

Milestone: unscheduled · Status: 🔄 2026-12-30 — a starting model, its background and its fractions can be read on a bank with no fit, and the report's misfit regions hold a line's flanks (Mike's ruling); open: the hump's stored unit (Yue's), the GUI's Report tab on a bank, the `TOFSource` refusals, and what the review of #2545 left
Track: The specimen is not an angle, and the neutron follow-through
Depends on: — (#1548, merged 2026-12-01: the bank fit these come from)
Priority: P2 2026-12-25 — a silent wrong number on a path few fits run: a curve beside an excluded region (#2594)

## Goal

A crystallite size cannot cross between a constant-wavelength scan and a
time-of-flight bank in the wrong unit without a refusal. The smaller follow-ups
the PR #1548 reviews listed are done or recorded as declined.

## Context

PR #1548 (mustachefeeling, merged 2026-12-01 as `bf76c1009`) made one bank
refine: T-2/T-3 of issue #193. No WP owned the cut; WP-1927's 2026-12-01 entry
is its record. Its eight review rounds ended with a follow-up list that none of
its commits carried. No open WP owned those items: WP-1927 and WP-2032 are
closed, WP-2318 is the absorption factor, WP-2061 fences bank widths out
(its AS-4), and WP-2146 is the ISIS iparm reader. So they are combined here,
since all touch the bank fit's surface and the contributor holds them as PRs
off `main`. The one refusal of `mu_r` went to WP-2318, which owns `mu_r` on a
bank.

**The size unit.** On a bank, `phases.N.lor_size` holds K/L in Å⁻¹ and
`gauss_size` its square, because a white beam states no λ (the skill's
`references/tof.md` says so). On a scan they hold degrees of 2θ. A `Structure`
carried from a scan to a bank is read about 88 times too wide, and nothing
warns. The diagnosis is the contributor's, confirmed in review round 4. The fix
changes what a bank's `Structure` stores, so its diff goes to the maintainer,
as review round 2's question 12 did. Round 4 settled that it comes as its own
PR, before the next release is cut, so the first release that ships bank fits
ships the guard. The contributor confirmed on 2026-12-01 that it opens soon
after #1548. One time-of-flight PR is open at a time (ruled 2026-11-11), and
this one goes first.

**Checked against the tree at `bf76c1009`.**
- `Instrument.tof_neutron_bank(..., mu_r=0.3)` constructs. The fit refuses it
  later, at compile (`model/forward_tof.py`, `_require(geom.mu_r in (None,
  0.0), …)`).
- `Refinement._visual_check_line` (`refine.py`) ends `summary()` with "… to
  draw these regions" on every fit, a bank included.
- `SPECIMEN_ABSORPTION_TOF`'s suggestion opens "nothing to do"
  (`report/tof.py`). The undeclared-basis refusal says "a true 0.5" twice
  (`schemas/pattern.py`).
- `TOFSource` has no `lines`, `primary_wavelength` or `wavelength_parameters`.
  The `neutron_tof` arm of `capabilities()` is a hand-written sentence.
- `docs/skill/make_api_index.py`'s `TECHNIQUE_FIELDS` names no `PatternData`
  field, so `PatternData.tof` renders in `api.md`. WP-1920's decision of
  2026-10-11 sends it to `api-tof.md`.

**Unmeasured, from review round 4** (no task; the contributor looks here first
if a bank fit raises). A stage freeing the cell beside γ holds γ(d) ≥ 0 only to
first order, so the closing compile could refuse a fit whose data pull γ
negative over part of the range. α(d) and β(d) carry neither a bound nor a row,
and the compile refuses either at or below `_MIN_RATE`. No test has data that
pull `alpha1` down.

### Inherited

- **2026-12-27, from the issue triage (#362): the live view calls a bank's flight times degrees.** The accessor #362 asked for landed with
  T-2/T-3, so `viz/snapshot.py` reads `model.grid` and a bank fit writes its snapshot. Run at `c00d000f8d` on
  `tests/test_tof_refine.py`'s silicon bank, `snapshot.json` held 8000 to 45000 µs under the key `two_theta`, with
  nothing naming the axis. The chart module then labels the axis "2θ (°)" (`viz/static/rxplot.mjs`) and a tick's text ends in "°"
  (`watch/static/watch-core.mjs`, `tickText`); both read, not looked at in a browser. No test writes a bank's snapshot. A comment there
  says that `CompiledTOFModel` has no `sigma_measured`, which it now has. The numbers are right and
  only the words are wrong. How the axis is named is Mike's (time of flight).
- **2026-12-24, from the issue triage in PR #2595: four time-of-flight issues, all reproduced.** Checked at `0b6208092` (Windows, `[dev]`),
  each with its issue's own script. All four are Mike's area, and he filed them.
  - **#2594, a silent wrong curve.** `predict(result.tof)` is wrong beside an excluded region on a
    counts bank: off by 72.0 at 21989 µs, where the calculated intensity is 64.0. `result.y_calc` and
    `predict()` are right. `compile_tof_model` takes the channel widths from the grid it is passed, so
    the gap reads as a wide channel. *First half, no decision needed:* where every grid point is a
    channel of the last fit's pattern, take the widths from that fit. *Second half:* refusing a bare
    grid with a gap needs a limit on how uneven a grid may be, and turns away grids accepted today.
    Mike's call. He plans the first half after his open PRs.
  - **#2587, a silent wrong width.** `read_topas_inp` reads `prm w = 3 D_spacing;: 4.5` as the constant
    4.5, so a width proportional to d becomes flat (σ₀ 2.759 and σ₁ 0, against 0 and 1.226 without the
    printed value). In `_read_bank` the `names` map prefers the value over the equation. The issue's fix
    is to keep the equation wherever it reaches `D_spacing`. No real file seen has the pattern. The task
    below for PR #2237's review has the neighbouring case, `start_X = Xm;: 1000`, and one session does both.
    *2026-12-30, issue triage, run at `4240f87aa2`:* this case is fixed on main by PR #2618. Both spellings now read
    σ₁ 1.226 and σ₀ 0. One case is left, and it is silent. Two phases of a bank each declare a `local` of one name, one at 3d and
    one at 6d, and both read the first phase's: σ₁ is 1.226, or 4.905 with the phases in the other order. A bank here has one
    profile, so it cannot hold both. Mike's branch `fix/topas-tof-laws-on-main` (`604b474862`, no pull request yet)
    refuses such a file by name ("per-phase profile"; run). The issue stays open for it. Time of flight is his, so no decision is needed here.
    *2026-12-30:* that branch is now a pull request on 1.15.0. It closes #2587 when it lands (§ Handover log).
  - **#2583 and #2584** are the two halves of the task below for PR #2253's review. #2583 here: finding
    the line tops takes 2.36 s against 0.81 s for one evaluation (9194 lines, 1162 outside the data).
    #2584 here: `ref.report()` counts 25 unmatched peaks, and `summary(report=build_report(result))`
    prints 0. `plot_for_vlm(result)` promises dotted lines and draws none.

- **2026-12-20, from the issue triage (#193, #1982): Mike's 2026-12-07 order
  for the bank's structure-free route is recorded nowhere.** On #1982 Mike
  ruled that Pawley on a bank goes after T-5 and before T-6; ROADMAP § v2+
  says only "a rung after T-5". His #193 comment of the same day orders the
  route: (1) the bank model's derivative bases, (2)
  `structure_intensity_partition` on a bank, (3) Pawley, then Le Bail, (4) a
  `SolveCost` from a bank. Step 1 overlaps R1 of draft PR #2141; no WP owns
  steps 2 and 3; step 4 meets WP-2345 (#2075, a bank read as X-ray). On
  `main` a bank still refuses Le Bail and Pawley (`model/forward_tof.py:1244-1250`)
  and `structure_intensity_partition` raises (`:1125-1140`). Not a task here,
  as this WP's #1982 line says; recorded so the rung's WP starts from the
  order. Checked at `286820c77`.

- **2026-12-14, from WP-1955 task 11 (PR #2221): a traced γ column at γ = 0
  is the Gaussian's.** On a bank with γ freed at 0, jax's γ column is 0 and
  numpy's difference is not (rel-L2 1.0, `tests/test_tof_refine.py`'s
  synthetic Si bank at σ² = 0; other σ not measured). The traced path
  selects the Gaussian shape where γ = 0, so its derivative there is the
  Gaussian's, and `back_to_back_pseudovoigt_derivs` refuses a γ derivative
  at 0 for the same reason. Whether a freed γ starting on 0 needs a seed, as
  σ's floor does, is this WP's call. The same PR fixed jax's NaN at σ² = 0
  (`forward_tof.py`, a clamp before a √), with no value changed.

- **2026-12-11, from the issue triage: #2140, analytic Jacobian columns on a bank, in Mike's
  draft PR #2141.** The proposal answers the 2026-12-08 WP-2347 line below (a bank's Jacobian
  is a whole-model finite difference per column). It gives a bank the constant-wavelength
  arm's derivative form: per-reflection unit profiles and their partials from one
  expansion, then chained columns, then compiled kernels. Rungs R0 (`scaled_exp1` evaluates
  each branch only on its own elements, bit-identical), R1 (a bank's derivative bases with
  named peak-tuple slots), R1b (a σ² face at the profile's floor), R2 (analytic columns,
  numpy), R2b (atom columns) and R3 (kernels on the compiled tier). Draft PR #2141 files them
  as WP-2359 to WP-2364; R4 onward stays with #1067's pulse-kind registry. **Checked against
  the tree at `1306c65ac`:** `CompiledTOFModel.analytic_jacobian` is `False` and its
  `derivative_bases` raises (`model/forward_tof.py`); `back_to_back_gaussian_derivs`,
  `_lorentz_derivs` and `back_to_back_pseudovoigt_derivs` (`model/profiles/tof.py`) are
  called only by `tests/test_profile_tof.py`. The timings (67-104 s per five-bank FD
  Jacobian, 4.5-7.3 s chained on numpy planes) are the reporter's, on his fork's prototype
  branch, not re-run. No open WP on `main` owns the work, so nothing is filed here: the WP
  numbers are #2141's. The issue's eight decisions are time-of-flight calls, Mike's since
  2026-12-09 (`docs/rulings.md` § Triggers). Two reach past that by Claude's reading, and
  are in the 2026-12-11 triage batch: R3's new `rietx-kernels` minor release (a release, so
  Yue's), and decision 7, which asks to open R0 beside #2018 as an exception to Yue's
  2026-11-11 one-TOF-PR-at-a-time order (ROADMAP § v2+).
- **2026-12-09, from WP-2331: a GSAS-II `.instprm` with a non-zero `beta-q` or `sig-q` is still
  refused.** #1979 stays open for these two. WP-2331 measured both laws against GSAS-II 5.8.4's own
  output: `beta-q` adds beta-q/d² to β, and `sig-q` adds sig-q·d to σ². `ProfileTOF` has no term for
  either. Whether and how to add them is Mike's call. Yue, 2026-12-09: "Send future time of flight
  calls to Mike." The diff of any new stored field goes to Yue (`docs/rulings.md` § Triggers). The
  issue says the real POWGEN and NOMAD files seen set at least one of the five keys, without saying
  which. *Settled by Claude* (the fold-first rule, `docs/wp/TEMPLATE.md`), checked
  blind: a clear call. The alternative was to close the issue with WP-2331.
- **2026-12-08, from WP-2347: a bank fit's Jacobian is a whole-model finite
  difference per column.** WP-2347's scaling audit (inventory row B9, read off
  the code and not timed) notes that `model/forward_tof.py` sets
  `analytic_jacobian = False` and that `phase_peaks` keeps no memo, so one
  Jacobian costs p structure-factor and window evaluations. The
  constant-wavelength arm's `_memo` is the first step. Nothing is filed for
  it.
- **2026-12-08, from WP-2331: the bank's function-3 shape and GSAS-II's differ by up to 3.3e-3 of peak height once γ is a large share of the width.** Every width (position, σ², α, β, γ) agrees with GSAS-II 5.8.4's own reflection list exactly; the gap is the shape, worst at 0.27 Γ on the rising edge, and it grows with η. `back_to_back_pseudovoigt` agrees with a numerical pulse ⊗ TCH pseudo-Voigt convolution to 3.6e-8, so rietx computes its combined-Γ reading exactly. A cross-code check of a Lorentzian-rich bank against GSAS-II should expect this gap rather than read it as a defect (`docs/wp/2331-measure/README.md`).
- **2026-12-02, from WP-2132: `reference/instrument.md` has 16 characters to spare.** Its built Markdown twin measured 49 984 characters on 2026-12-02, against the page contract's 50 000 (`tests/test_manual.py`, `PAGE_CHAR_CAP`). The task that adds text there fails that test unless it trims the page or splits it. The cap counts the built twin, rendered equations included, so measure it after a build.
- **2026-12-03, from the issue triage: #1978, Layer 0 on a bank.** The
  report abstains from the residual-peak census and the region list on a
  bank, by design (`report/layer0.py`, `TOF_LAYER0_ABSTENTION`): `Region`
  and `UnmatchedPeak` name their positions `two_theta*`, and
  `match_tol_deg` (0.08) is far too tight in µs. Checked at `81eb1425f`. The
  issue's option (a) builds the census in the fit's own abscissa; (b) waits
  for the multi-bank fit (T-5). Either field shape for (a), new fields or a
  renamed pair, changes `FitReport`, a stored format, so the choice is held
  for the maintainer (the 2026-12-03 triage batch). It sits beside this WP's
  `summary()` task, which removes the line pointing at regions a bank does
  not have. *Ruled 2026-12-04:* "go" on option (a). The task below builds it.
- **2026-12-03, from the issue triage: #1982, Pawley and Le Bail on a bank.**
  A bank refuses both by name, so a bank user has no structure-free route.
  Where Pawley on a bank enters the rung order ruled 2026-11-11 (T-2/T-3,
  then T-5, then T-6) amends that ruling, so it is held for the maintainer
  (the 2026-12-03 triage batch). Not a task here: the answer names the rung
  that owns it. *Ruled 2026-12-04:* "go" on option (a), a new rung after T-5.
  ROADMAP § v2+ records the amended order.
- **2026-12-08, from the issue triage: #2074, a free TOF rise rate walks to a
  switched-off exponential with no code.** The reporter's case: a five-bank GEM
  joint fit (private data) in which bank 6's `alpha1` reached 129 770 ± 1.1e11
  with every stage `converged`. His follow-ups of 2026-12-07 correct the case
  (bank 2 walked in the base fit too), give a reproducer on `main`, explain the
  mechanism (the back-to-back pair's centroid sits 1/β − 1/α after the flight
  time, so a held, wrong TZERO pushes 1/α to its floor at zero, which in α is
  infinity), and **withdraw both proposals**: a `CELL_RUNAWAY`-style reset (a
  competent refiner fixes the calibration instead, and the hold raised χ² from
  2.19 to 3.35), and a general "moved by orders of magnitude and esd ≫ value"
  flag (it fired on 18 ordinary rows across 7 of the 8 comparison standards).
  His question 2 he answered himself: `COVARIANCE_DIRECTION_DISCARDED` drops
  only numerically singular directions (`PINV_RCOND`), so not firing was right.
  Reproduced at `be05e4760`: `alpha1` 1.2e6 ± 1.7e11, χ² 2.2, no code. The one
  action he left is a help sentence on `profile_tof.alpha*`/`beta*` (the rates
  also move the peak, so refine them against a held calibration), open as his
  PR #2080, which he says does not close the issue. It stays open: the
  2026-10-20 ruling (`docs/rulings.md`, "loudly report degeneracies") leaves a
  report of this degeneracy owed. Any thresholded flag for it meets the
  2026-11-16 trigger (thresholded verdicts over fit metrics go to Yue), and its
  design is a time-of-flight call, also Yue's. His last datum bears on the
  unmeasured note in Context above: in that fit's `profile` stage the first
  trial step put `alpha1` below zero on three banks (−2.3, −1.2, −0.24); the
  step was rejected on cost, so nothing is built on it alone.
- **2026-12-08, from the second issue triage of the day: #2091, Stephens
  anisotropic strain on a bank.** A proposal with no code. Not a task here:
  this WP's non-goals put strain anisotropy on a bank out, and the work is a
  rung of #193 like #1982, so ROADMAP § v2+ names it beside the rung order.
  Recorded here because this is the open bank-fit WP a rung's session reads.
  **Checked against the tree at `9b9880b64`:** `compile_tof_model` refuses a
  phase whose `microstrain` is set (`model/forward_tof.py`), and the refusal
  names #193. `sample_broadening_terms` reads `lor_strain` on a bank through the
  constant-wavelength arm's own `microstrain_width`, so the two arms share one
  strain column with one meaning; `strain_width_deg` returns Λ(hkl) in the
  units of `lor_strain`. The S_HKL coefficients name neither λ nor 2θ, so one
  block could be shared between a scan and a bank without the size unit's
  conversion. **The proposal:** feed `microstrain_width(Λ(hkl))` to
  `tof_sample_gamma` per reflection, where `strain_l` goes per phase today; the
  Laue-allowed basis, the positivity cone, `STEPHENS_STRAIN_NOT_POSITIVE`,
  `Stage.strain_seed` and the lock on `lor_strain` carry over unchanged.
  Verification: one block gives the same Δd/d(hkl) on a scan and a bank at a
  few hkl (an exact identity); a block on the isotropic ray reproduces the
  isotropic bank fit; a public bank whose widths depend on hkl as the
  real-data arm (the reporter offers to find one). The motivating case is a
  joint fit of one specimen on both probes after T-5 (#2018), on private data.
  **The reporter's two questions, neither ruled here.** (1) Where the width
  enters on a bank: the per-reflection Lorentzian, or the Gaussian σ² (the
  `sig` coefficients) that the refusal's own text names. The constant-wavelength
  arm adds Λ(hkl)·tanθ to the Lorentzian FWHM, and the joint case shares one
  block across both arms. Rule 5 *Convention* and the root CLAUDE.md's
  Stephens invariant (a block locks `lor_strain` and replaces it, and on a
  bank `lor_strain` feeds the Lorentzian γ) both point to the Lorentzian; a
  Gaussian form would give one column two meanings. Practice is not surveyed
  (GSAS-II carries a Gaussian-Lorentzian mixing coefficient on its
  microstrain, by recall). The session that cuts the rung settles it under
  the funnel, and the refusal's `sig` wording goes with the rung. (2) The order: the reporter
  suggests after T-5 and T-6, one time-of-flight PR at a time, and is not
  asking to schedule it now. Placing it amends the rung order Yue ruled on
  2026-11-11 (and amended for #1982 on 2026-12-04), so it goes to him when the
  rung is asked for. **A sibling on the same seam:** WP-2061's AS-4 (size
  anisotropy on a bank, from #1065) also needs a per-reflection width on a
  bank where `tof_sample_gamma` takes one per phase today. The session that
  cuts either rung reads the other.

## Non-goals

- The joint fit over several banks (T-5) and the magnetic term on a bank (T-6).
- A refinable absorption factor on a bank (WP-2318), and refusing `mu_r` at
  construction (folded there).
- Size or strain anisotropy on a bank (WP-2061's AS-4).

## Tasks

- [x] **A two-phase bank fit returns its result (#2073, Inherited 2026-12-08).**
      `_qpa_intensity_factor_diagnostics` reads the 2θ range only once a
      measured phase carries an `intensity_factor` equation. The second
      branch needs no new decision: `compile_tof_model` already refuses any
      peak equation on a bank phase by name (WP-2107's refusal), so no bank
      phase reaches the read. *(The fix landed in PR #2018, `e1d312834`. PR
      #2107 checks the fractions against the generating scales, for one bank
      and for a joint fit of two.)*
- [x] **The size unit, before the 1.14.0 cut.** A scan's degrees are refused on
      a bank, by name, before any work. The stored-format change goes to the
      maintainer with its own diff. Help entry, audit row and the skill's
      `references/tof.md` row move with it.
      *(PR #1942, merged 2026-12-04 as `b84ce8c6c`: a bank stores `1/A` and
      `1/A^2`, and each arm refuses a non-zero size in the other's unit,
      naming the conversion. The refusal is a raise, so no code or audit row.)*
- [x] The hump-width guard run on a bank in µs, against the FWHM from σ(d) and
      γ(d) at the hump's position, with a warning when a bank's hump keeps the
      5.0 default (review round 5 item 4, round 6 item 2). *Ruled 2026-12-05
      (Yue), on PR #2016*, verbatim: "post any drafts, accept any clear
      calls". The bar `HUMP_MIN_WIDTH_MULT` (a hump under 4 instrument FWHMs
      is a peak) was measured on one constant-wavelength pattern (NIST BT-1,
      WP-1102). It applies on a bank as built. The `HUMP_TOO_NARROW` help
      entry says the bar is unmeasured on a bank. The shift lead brought it
      as a clear call, because time-of-flight design calls stay Yue's
      (`docs/rulings.md` § Triggers, 2026-12-04).
      *(PR #2016, merged 2026-12-07 as `71a3bcbb7`.)*
- [ ] A bank hump's stored unit. On a bank a `HumpComponent`'s `position` and
      `fwhm` are µs, but the stored `Parameter.unit` still reads `"deg"` on
      both (Mike's flag in PR #2016's description). PR #1942's write-back for
      the sizes does not transfer: it relabels only a zero, and a hump's
      position and width are never zero. *Ruled 2026-12-10 (Mike), on PR
      #2107:* the unit is `us` on both, the spelling `tzero` uses. He names
      three parts. A bank hump saved before the version bump is relabelled
      from `deg` to `us` at read, since every one holds µs. A hump that meets a
      `neutron_tof` source takes `us`. After the bump a `deg` hump on a bank is
      refused, telling the caller to give it in µs. **The stored-format half
      waits on Yue**, whose trigger it is. Mike will later propose `1/A`, a
      hump in Q, as a second legal unit; nothing here waits for it.
- [x] `summary()` on a bank: no "to draw these regions" line, since a bank has
      none (round 5 item 2). *(Moot since PR #2253, 2026-12-23: a bank now has regions, the
      summary names them, and `plot_for_vlm` draws them, so the line is true and stays.)*
- [x] Three text trims (round 4 item 3, round 5 item 3):
      `SPECIMEN_ABSORPTION_TOF`'s suggestion without "nothing to do";
      `TOPAS_TOF_FLAG_HELD` naming `TOF_PV`'s two arguments once; the
      undeclared-basis refusal stating the Biso figure once. Each is reader
      output (`tests.reader_output`).
      *(The first and third landed in PR #1940. Its author could not find
      the `TOPAS_TOF_FLAG_HELD` repeat; it was the parenthesis, which named
      both arguments again for each of σ₁ and γ₁. Done 2026-12-08 here: the
      coefficients are grouped by the names they follow, so each name
      appears once.)*
- [x] "where it needs giving" back into `reference/instrument.md`'s hump-width
      row if the page gains room (round 6 item 1). Declining it is an answer.
      *(Declined 2026-12-08: the page's built twin measured 49 980 characters
      at `1f9ea5d0c`, 20 under the 50 000 cap, and ", where it needs giving"
      is 23. The `fwhm` help entry already says "give it"; `test_a_humps_units_are_stated_for_a_bank` pins it.)*
- [ ] From WP-1927 § What T-1 leaves for T-2: `TOFSource.lines`,
      `primary_wavelength` and `wavelength_parameters` as properties that refuse
      by name; the `neutron_tof` capabilities note read from a registry rather
      than written by hand; `PatternData.tof` through `TECHNIQUE_FIELDS` into
      `api-tof.md`.
- [x] A bank fit's reflection table and refinement CIF (#1985, Inherited
      2026-12-03): one row per reflection in the bank's own terms, and
      `result.plot()`'s default axis follows the result's abscissa. A test
      runs each post-fit verb on a fitted bank.
      *(2026-12-09, this WP's second PR: `ReflectionRow.tof`, a bank's own
      CSV columns, and `plot_result(x_axis=None)` reading `result.axis`.)*
- [x] `Refinement.evaluate(data)` and `reflection_table(data)` on a bank's
      pattern, with no fit. Both refused it by name (`require_two_theta`).
      A fit's own empty stage already evaluates a bank, so the door was what
      was left. *(Found 2026-12-22, PR #2135; built 2026-12-25.)*
- [x] `Refinement.background(data)` and `qpa(data)` on a bank's pattern, through the same door.
      `profile_fraction` and `split_site_tests` stay refused. *(2026-12-25.)*
- [x] The `ESD` basis (#1980, Inherited 2026-12-03), in the form Mike picks
      (Yue's ruling of 2026-12-04). Reader output (`tests.reader_output`).
      *(PR #2079, Mike's: an `ESD` record states no basis.)*
- [x] The design record's three TOF-fence sentences point at ROADMAP § v2+'s
      amendments (#1981, Inherited 2026-12-03).
      *(2026-12-08: DESIGN.md § Scope discipline and its magnetic-fence entry,
      and `milestones/magnetic.md`'s scope paragraph, each name the rungs as
      cut one at a time and point at ROADMAP § v2+.)*
- [x] Layer 0 on a bank (#1978, Inherited 2026-12-03), built now (ruled
      2026-12-04). The census and the region list run in the fit's own
      abscissa. The matching tolerance is read in units of the local FWHM.
      `FitReport` gains additive fields, so every saved report stays valid.
      Acceptance from #1978: a two-phase synthetic bank whose minor phase's
      strongest line is left out of the model is reported unmatched at its
      flight time. Mike's to build, with the rest of the track.
      *(PR #2253, merged 2026-12-23.)*
- [x] A floor under a bank's region width: 2 drawn FWHM each side of a line, in its own PR with
      its own audit row, comparing gaps of 10, 20 and 40 channels. Ruled by Mike on PR #2253,
      2026-12-23. On a fine grid a region could be narrower than the line in it. *(Built
      2026-12-25, compared on synthetic banks. Mike's 14 fitted banks were not run again.)*
- [ ] The GUI's Report tab reads a bank's regions and peaks. `gui/src/next/Report.svelte` reads
      `regions` and `residual_peaks`, which stay empty on a bank. The tab would show the summary's
      count with no rows under it. Read `tof_regions` and `tof_residual_peaks` in µs. A row's click
      frames the window on the graph, so it needs the graph's axis in µs too. How it looks is
      Yue's (`docs/rulings.md` § Triggers, visual questions).
- [x] What PR #2253's review left. `_drawn_lines` evaluates every reflection's whole profile,
      those outside the range included: 3.6 s for 9275 reflections, against 1.2 s for one
      evaluation of the pattern, on every `report()` (#2583). *(The other half, #2584, landed
      2026-12-24: a report built from the result alone lists its peaks. WP-2004's log.)*
- [x] What PR #2237's review left, both on the TOPAS reader and both silent. A `for xdds` loop
      hides the range of a dataset it cannot reach, so a law is not checked there. An end written
      `start_X = Xm;: 1000` reads as no end, where TOPAS printed 1000. A law holding an `Exp` or
      `Ln` where the file's end cannot be evaluated is refused (ruled by Mike, 2026-12-23).
- [x] The hkl-grid refusal on a bank (#2173, folded 2026-12-11). It was built
      twice (the entries of 2026-12-25 and 2026-12-24), and the first is kept:
      `symmetry._refuse_large_grid` holds the one message, and a bank is refused in its own
      flight times. It says a large cell fitted to a high resolution meets the limit too,
      and names the narrower range that clears it. The two refusals in
      `crystallography/satellites.py` carry the same text. The limit stays at 3 × 10⁷, as
      settled at triage, and its audit row names the bank case.
- [x] The wording PR #2545's review left. The comment above `_COUNTS_CORE` (`io/formats/base.py`)
      called the divisor a scalar, which the PR's own measurement contradicts. The message said
      `W(T)` and never said it is the channel width (the GSAS, NeXus and `.xy` readers share it).
- [ ] The rest of what PR #2545's review left. `Total counts` is a count and nothing more, and is
      left open. *Open with Mike:* `Counts per microAmp.hour` in a file whose NeXus
      `@distribution` is 0.

## Acceptance

A `Structure` whose size came from a scan is refused on a bank, naming the
unit, and each other task is ticked or declined with its reason.

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m tests.reader_output
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #193; PR #1548 and its review rounds 2 to 8.
- WP-1927 (T-1 and the T-2/T-3 record), WP-1920 (the API index placement),
  WP-2318 (absorption on a bank).

## Handover log

- **2026-12-30** — A TOPAS time-of-flight file no longer loses part of a peak-shape equation in
  silence in three more cases. (1) TOPAS computes a width, a rate, a fraction or a position for each
  reflection, and the reader still took some of those equations as the one number TOPAS had
  written after them. Those in `D_spacing` alone now read as the equation. Those in another name
  of the reflections are refused, as is any such law in a macro's argument. (2) Two phases of a bank that give one `local` name
  different laws are refused as `per-phase profile`. The first law was read for both. (3) Where the
  file gives `start_X` or `finish_X` in a form the reader cannot settle, a law that holds an `Exp`,
  `Ln`, `Abs` or the like of `D_spacing` is refused, and the message asks for the end as a number.
  Closes #2587.
  - *What was left.* PR #2618 read the case in the title of issue #2587 as its equation. Not reached
    were the two phases, a name with no space before it (`3D_spacing`), a macro's argument, the names
    `Xo`, `Th`, `H`, `K`, `L` and `M`, a name from `str_hkl_angle` or `spherical_harmonics_hkl`, the
    macro `Multiplicities_Sum`, a macro that stands for `D_spacing`, and a name computed from a law
    named by its own keyword (`pv_fwhm q = 3 D_spacing;`). A macro with arguments that holds such a
    law is refused, whether a `prm` or the width itself calls it. The range refusal is the last task
    PR #2237's review left.
  - *Phases.* Each phase now reads its own `local`, and shares every `prm` and `existing_prm` of
    the dataset. An edit of one dataset's `local` no longer reaches another dataset's.
  - *Which names.* Technical Reference version 9, § 2.18: Table 2-3 lists the keywords that may
    take H, K, L, M, Xo, Th and D_spacing (`pv_fwhm`, `pv_lor`, `pk_xo` and `exp_conv_const` among
    them), and TOPAS refuses a parameter declared under a reserved name.
  - *Ruled by Mike, 2026-12-23.* Refuse a law that can bend where the range does not read, and read
    in the same change the two forms of an end that good files may carry: the value TOPAS writes
    after an equation, and a range a `for xdds` loop states for the datasets it reaches. No
    threshold is added. A value written inside a loop or a macro is not read, because it is one
    number for several datasets. The range is read before any loop is expanded, so this holds for
    every loop (found by Yue's review of PR #2744).
  - *Measured.* On `main` at 1.15.0 (`fdb4a08421`) and here, over 4,969 different `.inp` and
    `.out` files (665 time-of-flight banks), no value moves, no file or bank is newly refused, and
    none states an end that does not read. Of 1200 random files whose laws are worked out
    separately (1593 banks), `main` reads 127 wrong and gives one law to 19 pairs of phases that
    differ. Here 4 are wrong, all as on `main`: the `existing_prm` in the next item. For the range
    refusal, 400 random laws of rietx's own form with both ends unreadable: none refused. The same
    with an `Exp` term planted at 0.05 Å: all 400 refused, where `main` reads them all in silence.
  - *Left as it was.* An `extra_X_left` or `extra_X_right` that does not read counts as TOPAS's
    0.5. A macro with arguments is not opened, even where it states the end as a plain number. A
    dataset or phase whose own `local q = If(…);` does not evaluate still takes another's `q`, with
    `TOPAS_VALUE_UNSETTLED`. A name a dataset states and its phase states again is read from the
    dataset, with the same warning. A `prm` that a macro declares in one dataset is not known to
    another, and an `existing_prm` in the later one does not reach the earlier. A `prm` law that
    rests on a phase's `local` takes the value of a `local` of that name in the dataset that uses it.
  - *Next:* the open boxes in § Tasks.

- **2026-12-28** — A person whose flight-time file does not say what a channel holds is now told, in the message
  itself, that the two readings differ by the channel width. It used to say `W(T)` and leave the reader to
  guess. Nothing is read, fitted or refused differently. PR #2690, a ghostshift runner.
  *Done.* "The channel width W(T)" in the messages of the GSAS, NeXus and `.xy` readers, and "the flight time T"
  in the GSAS one. The help entry and two rows of the agent skill say it too. The comment above `_COUNTS_CORE`
  no longer calls the divisor a scalar.
  *Settled by Claude* under Rule 5, *Convention*: `schemas/pattern.py`'s refusal, which the reader meets next,
  already says "the channel width W(T)". The `decision-check` agent picked the same, with the change already
  in the tree, so its agreement is weak evidence. Saying that the slope is there only where the width grows
  would be physics, so it is Mike's and was not done.
  *Measured* (Windows x86-64, `[dev]`, Python 3.12): the nine files on readers, help, skill and docs gave 1152 passed, 1 skipped.
  `python -m tests.reader_output` exits 0, since its fit is constant-wavelength.
  *Next:* the open boxes in § Tasks. What is left of #2545's review waits on Mike.

- **2026-12-26, second entry** — The refusal of a reflection list too large to hold now gives the start that
  would fit, or says that none does. Mike asked for it on #2173 (2026-12-26 22:57Z) with two conditions: the
  number uses the same margin before the range, so a pattern cropped there passes, and where no start inside
  the range would fit the message says so and prints no time. Branch `tof-earliest-1226`, a ghostshift runner.
  *The number.* `Start the range at 2775 µs or later, with the same end`, for a 40 Å cell on a bank whose
  range starts at 2000 µs. `symmetry._refuse_large_range` searches whole µs with the refusal's own test, so
  nothing is enumerated and the refusal takes 2 ms. With several phases it is the start they all fit, and the
  cell named is the one that needs the latest. The latest start tried keeps the 10 channels a fit needs.
  *One index to spare.* The printed start leaves room for one more index on each axis, 0.7 % of this cell. At
  the exact limit a cell that grew by a few parts in 10⁴ would be refused at the next stage, after the first
  had run. So the number is a little later than the earliest that passes, and the message says "or later" and
  never "earliest". A range too short to leave the room is given the exact start. Settled by Claude under
  Mike's first condition. The alternative is the exact start.
  *No start fits.* `No later start that keeps 10 channels of the fitted range makes the list short enough, so
  the cell is the likely fault: it is collapsed or mis-scaled. Otherwise the bank's DIFC, DIFA or TZERO is
  wrong.` A range that ends before the pattern does adds a third cause, `or the range ends too early: at 2100
  µs, where the pattern runs to 19995 µs`, since a sound 40 Å cell is refused there. The cause "a large cell
  is being fitted to a high resolution" is left out there, since its cure is the narrower range.
  *The angle scan* has the same two messages in 2θ: `End the range at 2θ = 71.71° or lower` for a 200 Å cell
  with Cu Kα, to 0.01°. The end allows for the zero, the geometry's shift and the wider index range of a
  propagation vector. A phase with its own shift equation can be refused twice, since its list is generated
  again past the shift, and the second message gives the lower end. `generate_reflections` called with no
  pattern, the structure search included, keeps its own words.
  *What the limit does not say.* It bounds memory. At 2775 µs the 40 Å cell lists 324 000 reflections and one
  compile took 99 s on this machine, so a range that passes can still be a slow fit.
  *Generality review:* the audit row stands at its tier, and the spare index needs none. The third cause,
  "with the same end" (the margin before the range grows with its end) and the shift equation are its
  findings.
  *Gates* (Windows x86-64, py3.12 `[dev]`, no full suite): the grid, satellite, series-policy and flight-time
  test files with the tree-wide checks, fast rows, 523 passed and 1 skipped, then nine of those files again on
  the final text, 351 passed and 1 skipped. ruff passes, and the standard fit prints what it did before.

- **2026-12-26** — The refusal of a reflection list too large to hold now gives a time-of-flight user the
  number to change: the flight time their range starts at, beside d_min. Mike asked for it on #2173
  (answer of 2026-12-26), since `PatternData.crop` and `excluded_regions` take µs there. A structure
  search has no bank and keeps d_min alone. Branch `tof-refusal-1226`, a ghostshift runner.
  *The words.* `d_min=0.184 Å (t=2000 µs on this bank, less 160 µs for a peak that starts before the
  range)`. The compile lists reflections a little before the range, here to 1840 µs, and d_min is there.
  The time printed is the range's start, because that is what `crop` takes: a longer pattern cropped at
  1840 µs is refused at a smaller d_min, and one cropped at 2000 µs at the same one. Tested with DIFA,
  DIFB and the zero set. A joint fit already said which pattern, and the time is that bank's.
  *The same fault elsewhere.* One: the warning that a capillary's µR is past the range of its published
  correction told a bank's user to shorten the range, with no time. It now names the time, tested the
  same way. It made that offer to a specimen past the limit at both ends, where no shorter range helps,
  and no longer does, nor where the shorter range would keep under the 10 channels a fit needs.
  *Left as they are.* The refusals of a negative width or rate (`compile_tof_model`), of a negative sig2
  (`io/instrument_tof.py`) and of a TOPAS law that departs from rietx's (`io/projects/topas_tof.py`) print
  a d, but the fix is a coefficient or an equation, both written in d. `d_limits` on a bank whose flight
  time does not rise with d has no time to give. The refusals of a window outside the pattern, and of a
  calibration that gives no increasing d, already give both units. "Widen the fitted range" for a phase with
  no line in it prints no position. The structure search and the Fourier map take no bank. In reverse,
  no scan's message prints a d and asks for degrees without giving them.
  *Asked of Mike:* whether the message should also give the earliest start that would fit. Yes: the entry above.
  *Generality review:* the warning's suggestion row holds at tier 1. The 10-channel condition and the
  row's wording are its findings.
  *Gates* (Windows x86-64, py3.12 `[dev]`, no full suite): the files that name the flight-time model, slow rows
  included, and the tree-wide checks: 1575 passed, 9 skipped. CI's lints pass, and the standard fit's printout
  equals the base's.

- **2026-12-25, second entry** — Two more calls serve a time-of-flight bank, and a bank's report now
  gives each line a region wide enough to hold it (branch `tof-small-1225`, a ghostshift runner).
  *The calls.* `Refinement.background(data)` and `qpa(data)` ask what `evaluate` asks and take the
  three range keywords. At a fit's answer they equal the fit's own numbers to the bit, for both
  intensity bases and on a limited range. A bank states no wavelength, so the correction for
  absorption between grains stays `None` with its reason, as in the fit.
  *One number moved, on a scan too.* `qpa(data)` now reads the last fit's range when none is given.
  It read the whole pattern, so a phase with no line in the fitted range got a fraction from its
  untouched scale, where the fit gave `None`. *Settled by Claude* under Rule 5, *Convention*
  (`evaluate`, `reflection_table` and `suggest` do this). The alternative was to keep the whole
  pattern as the default. Checked by a second reader when the branches met (stack 18), who
  agreed and named no trigger. The check was partly blind: a search had shown the reader one line of
  the code. Its reasons: `evaluate(data).qpa` already leaves the phase out, and the fit's own
  `scale_cov` block has no row for it, so the whole pattern refuses that block. Two tests hold both. `background(data)` keeps it, since it evaluates the grid it is given, as
  `predict` does; the manual says to pass the range.
  *The regions.* `TOF_REGION_REACH_FWHM = 2.0`, Mike's ruling on PR #2253. A residual peak has no
  drawn width, so it takes that of the line nearest it, as its distance to that line is counted
  (*settled by Claude*; the alternative was the channel count alone, which cuts a foreign line's
  flanks off). Two regions whose reaches meet are one. The angle scan's code was not touched.
  *The comparison,* on synthetic banks with 2 to 26 channels per FWHM, each with the right model and
  with a phase left out (audit row, `docs/contracts/report-thresholds.md`). With the reach, gaps of
  10, 20 and 40 channels cut the same regions from about 20 channels per FWHM up. At 2 channels per
  FWHM they cut 26, 16 and 8, and nothing measured prefers 20 to 10. 20 stays, as ruled.
  With a phase left out at 8 channels per FWHM, the reduced χ² outside the regions falls from 11.6 to 1.3.
  A crowded pattern pays: with a 12 Å primitive cubic cell, 67 regions become 28 and the largest
  holds 26 % of χ² where it held 14 %.
  *For Mike:* (1) the 14 banks behind the first row are not on this machine, so the comparison Mike
  asked for on them is still owed. (2) Is the nearest line's width right for a residual peak?
  *Generality review:* both rows were reworded on its findings, and the reach of 1 and 3 FWHM and
  the crowded cell were measured at its request.
  Gates (Windows x86-64, py3.12 `[dev]`, no full suite): the time-of-flight, report, quantification and
  background files, slow rows included, and the tree-wide checks: 5261 passed, 11 skipped, 1 expected
  failure. The whole report of the LaB₆ angle scan is byte-identical to the base's. CI's lints pass and
  the manual builds.

- **2026-12-25** — A starting model on a time-of-flight bank can now be looked at without fitting
  it. `Refinement.evaluate(data)` and `reflection_table(data)` refused a bank's pattern, and now
  give what they give on a scan (branch `tof-evaluate-1225`, a ghostshift runner).
  *How.* Both ask for a matched pair and a stated `intensity_basis`, as `fit` does, and run the
  empty stage a fit already ran on a bank. Both take `tof_limits`.
  *Checked.* At a fit's answer the curve, σ, the ticks, the rows and every statistic that does
  not count the free parameters are equal, to the bit. That holds with and without a history, for both bases, a limited range,
  an excluded region, a Lorentzian profile, a declared window slack, and absorption with extinction.
  *One number moved.* With `history=False` and a last stage declaring `window_slack_deg`,
  `predict(data)` dropped the slack and missed `y_calc` by up to 0.0064 counts. It no longer does.
  *Still refused on a bank:* `background(data)`, `qpa(data)` (served by the next entry), and `reflection_table` over a range
  with no pattern. The joint fit has no `evaluate` for a scan or a bank.
  Gates (Windows x86-64, py3.12 `[dev]`, no full suite): the time-of-flight files, the files that read an
  evaluation, a table, a report or a suggestion, slow rows included, and the tree-wide checks: 4352 passed,
  11 skipped. CI's lints pass and the manual builds.

- **2026-12-25** — A time-of-flight fit refused for too many reflections now says so in flight
  times. The message printed a wavelength and a 2θ the user never set, and advised changing them.
  Every such refusal also says now that a large cell fitted to a high resolution can be the cause,
  and names `PatternData.crop` and `excluded_regions` as the way on. That is #2173, words only: the
  limit and what is refused are the same.
  - `symmetry._refuse_large_grid` holds the one message for the reflection list, the reciprocal
    lattice and the satellites. `compile_tof_model` asks it first, in the bank's words.
    `solve/workflow.py` also passes a stand-in λ, after a fit at the same cell and range has
    already listed its reflections, so it cannot be the first to refuse. It is left alone.
  - The audit row's evidence said that no data reach the limit. It now names #2173's 30 Å cell.
  - Tests in `tests/test_robustness_external.py`: a refused bank with no λ, 2θ or "wavelength" in
    the message, which compiles once cropped, and the new cause and fix on the three other lists.
  - *Next:* the unticked tasks above. Branch `small-fixes-b-1225`, no PR of its own.
- **2026-12-25** — `report()` on a time-of-flight bank no longer spends most of its time finding where
  each drawn line is highest (#2583, #2253's follow-up 1). The numbers do not change. It read each
  line's profile at 201 points. It now reads every tenth, then the ones beside the highest: 40.
  - *Exact.* The profile has one maximum, so the coarse grid brackets it. The positions, tops and
    widths are the same floats on the issue's case (9194 lines, 1190 with their centre outside
    the data), the two synthetic TOPAS banks, 22 reports of `test_tof_refine.py`, and
    48 000 random shapes (α and β 1e-4 to 32 µs⁻¹, σ 0.1 to 1000 µs, γ 1e-3 to 1000 µs).
    The issue's report is the same JSON. The new test holds the synthetic banks to it.
  - *Measured* on the issue's case (Windows 11, `[dev]` venv, Python 3.12, loaded machine): one
    evaluation 0.66 s, the tops 2.21 s before and 0.30 s after. A whole `report()` took 1.47 s before
    and 0.26 s after, in a second run.
  - *A line outside the data keeps its top.* Skipping such lines was the issue's other suggestion, and
    is not done. A residual peak at an end of the data can be nearest to a line whose centre is
    past it, and the report names that line and its top. They are one line in eight there.
  - *Siblings.* None: the other readers of a drawn profile in `report/`, `strategy/` and
    `optimize/statistics.py` run on the frozen windows, which are empty for a line off the data.
- **2026-12-24** — ghostshift runner, PR #2627 (WP-1816's branch, own commit). The refusal of a
  reflection list too large to hold no longer prints a wavelength and an angle that a
  time-of-flight user never set, and it says how to get past it.
  *Done.* The #2173 task, ticked. `symmetry._grid_reach` leaves the pair out at 2θ_max = 180°, where
  d_min is λ/2 and the pair repeats it. `HKL_GRID_FIX` carries the causes and the narrower
  range to all three refusals. A bank of a 30 Å cell reaching 0.19 Å is refused without
  "λ=", and compiles once cropped. *Superseded 2026-12-26, where the branches met:*
  `_refuse_large_grid` of the 2026-12-25 entry does the same and gives the flight times, so
  `_grid_reach` and its test went. *Open with Mike:* the wording on a bank. *Next.* The two P2 wrong numbers, #2594 and #2587.
- **2026-12-23** — A time-of-flight bank's report now says where the fit is wrong. It lists the
  peaks no reflection explains and the regions that hold the misfit, in µs. Before, it declined
  to. That closes the Layer 0 task. Four more follow-ups of the bank fit merged from outside the
  same day, and the joint fit over several banks (PR #2018) the day before. Entry from the
  2026-12-23 merge round, docs only (PR #2567).
  - *PR #2253, Layer 0 on a bank (#1978).* `FitReport.tof_regions` and `tof_unmatched`, additive.
    A residual peak belongs to a line within 0.4 of that line's drawn width. `summary()` names the
    worst regions in µs. `TOF_REGION_GAP_CHANNELS` (20) is approved by Mike, 2026-12-23. The
    acceptance test is `test_a_bank_reports_a_phase_left_out_unmatched_at_its_flight_time`.
  - *PR #2237.* A bank generates a phase's reflections from the phase's own operation list. A law
    in a TOPAS file is compared over the whole flight-time range the file states, and refused by
    name where it departs from rietx's (Mike's ruling, 2026-12-22).
  - *PR #2520, on #2018.* A `DIFC` or a cell that moves only through a tie is no longer read as
    held. So two `DIFC`s that both move are refused, as two free ones already were.
  - *PR #2545.* A count divided by anything but the channel width (`Counts per microAmp.hour`)
    leaves the basis unset with a warning, and the fit stops until the caller states it (ruled by
    Mike).
  - *PR #2515.* Ruling and round numbers are gone from the sources and tests. No behaviour moved.
  - *PR #2175* is [2075](2075-the-result-records-its-fit-range-and-what-lies-outside-it.md)'s: the
    fit window's docs and refusals say µs on a bank.
  - *Not done.* The unticked tasks above, five of them new today. PRs #2107 and #2135 merged
    the same day and have the two entries below.
  - *Next:* the region floor Mike ruled, in its own PR. Then the tasks #2107 and #2135 leave.

- **2026-12-22** — PR #2107 taken over from a closed shift (ghostshift runner) and brought up
  to date with `main`. A fit of a time-of-flight bank with two or more phases already returns
  its weight fractions on `main`: PR #2018 met the same failure and fixed it. This PR now adds
  the tests that the fractions are right, for one bank and for a joint fit of two banks. It
  also shortens one TOPAS import warning and updates the design record's sentences about time
  of flight. The unit a bank hump is stored in has Mike's ruling, and the change to saved
  files waits on Yue.
  *#2073 on `main`.* It does not reproduce at `bd170509d`. PR #2018's `e1d312834` made the same
  change to `_qpa_intensity_factor_diagnostics`, so `refine.py` is `main`'s and this PR no
  longer touches it. `main`'s test asked only that two fractions exist.
  `test_a_two_phase_bank_builds_its_result` now checks them against the generating scales, and
  this PR's own copy of that test is dropped.
  *The joint fit.* `joint.py` builds each bank's fractions through `refine._quantify_phases`,
  so the one fix covers it. `test_a_two_phase_joint_fit_returns_each_banks_weight_fractions`
  pins it: two banks of one mixture, with absolute scales a factor of 2 apart, each return the
  generating fractions within 5e-3. Reading the 2θ range early again fails both tests with
  the issue's `ValueError`.
  *Mike's rulings* (PR #2107, 2026-12-10). (1) `TOPAS_TOF_FLAG_HELD` naming each argument once:
  "as built". (2) A bank hump's unit: "`us` on both `position` and `fwhm`", held at 10:58 and
  confirmed at 12:51, "`us` stands for every bank hump already saved". The task above carries his
  three migration points. He left the stored-format half with the maintainer. It is not built.
  *Also ticked.* The `ESD` basis (#1980) landed as Mike's PR #2079.
  *Measured.* Fast suite on `b49417681` (this branch merged with `main` `4b132fb21`), `[dev]` venv,
  darwin arm64, Python 3.12.10: 19629 passed, 590 skipped, 31 xfailed. The bank, joint-bank,
  TOPAS import and QPA files, slow rows included, pass on that tree. `tests.reader_output` exits
  0 and CI's lint steps are clean. `/code-review` was not run again: the takeover adds tests and
  prose, and takes `refine.py` from `main`.
  *Next.* Yue's word on the hump's stored unit (the task above). Then PR #2135, the post-fit
  verbs. Layer 0 on a bank is Mike's open PR #2253.

- **2026-12-22** — PR #2135 taken over from a closed shift (ghostshift runner) and brought up
  to date with `main`. After a time-of-flight bank fit a user can list the reflections, write
  them to a file, write the refinement CIF and call `plot()` with no arguments. On `main` all
  four still raise. Each bank of a joint fit gains the same bare plot, and a CIF that says
  neutron.
  *#1985 on `main`.* It reproduces at `bd170509d`: `reflection_table()`,
  `write_reflection_table()` and `write_cif()` raise the issue's `AttributeError`, and
  `result.plot()` raises `ValueError`.
  *Mike's rulings* (PR #2135, 2026-12-10), on the five calls of the 2026-12-09 entry. Calls 1 to
  4 are "as built". Call 5, `two_theta_limits` in µs on a bank: "keep the behaviour, and make
  it taught", in his own PR #2175. The axis-neutral keyword is a public rename he brings to
  Yue as an issue. So no call on this PR is open.
  *The joint fit* (PR #2018, merged since). `JointRefinement` has no reflection table and no
  `write_cif` for a scan or a bank, so nothing raises there. A bank's view,
  `result.for_pattern(h)`, had the same two defects as a single fit: its bare `plot()` raised,
  and `write_refinement_cif` on it said x-ray. The fixes cover both.
  `test_each_banks_view_plots_and_writes_its_cif` and
  `test_each_pattern_of_a_mixed_fit_plots_on_its_own_axis` pin that, and both fail on `main`.
  *Conflicts.* `reflection_table` gained a pattern argument on `main` (WP-1947). That form
  refuses a bank's pattern by name, as `Refinement.evaluate` does, and the docstring now says
  so. Lifting both is a new task below. The CIF writer keeps `main`'s "?" for an unstated
  geometry. `ReflectionRow` is a dataclass that no stored document holds, so the new field
  moves no schema version.
  *Measured.* Fast suite on `9fa7fb259` (this branch merged with `main` `4b132fb21`), `[dev]` venv,
  darwin arm64, Python 3.12.10: 19632 passed, 590 skipped, 31 xfailed. The 32 bank, joint,
  exporter, recipe, figure, QPA and manual test files, slow rows included, ran before that
  merge: 1271 passed, 9 skipped. `tests.reader_output` exits 0 and CI's lint steps are clean.
  `/code-review` was not run again: the takeover adds tests, one docstring sentence and prose.
  *Next.* This PR and #2107 both add entries here, so whichever merges second keeps both. Then
  the `TOFSource` refusals and the `api-tof.md` placement.

- **2026-12-11** — a ruling recorded, docs only, by a cloud session. **Ruled by Yue,
  2026-12-11: "mike approves"**, asked whether the twelve tier-3 audit rows of PR #2018 (the
  joint fit over time-of-flight banks: the four `BANK_*` codes and the constants in
  `report/tof_banks.py`) take Yue's dated approval or Mike's. So the dated `approved` on a
  time-of-flight row of `rietx._audit` is Mike's, as on a distortion-mode row, even on a row his
  own PR adds. `docs/rulings.md` carries it beside the 2026-12-09 ruling.
- **2026-12-09** — PR #2135, this WP's second PR (the first, #2107, waits on
  Yue's answer about the bank hump's unit). After a time-of-flight bank fit, a
  user can now list its reflections, write them to a file, and write a
  refinement CIF. Before, all three raised after every converged bank fit
  (#1985). Each reflection is one row in the bank's own terms: its flight
  time, with no wavelength or 2θ. A bare `result.plot()` now draws a bank on
  its flight-time axis instead of refusing. The bank's CIF now says neutron;
  it would have said x-ray. Five of the calls behind this go to Yue as one
  batch of clear calls (below).
  *Done.* `ea2534561`: `ReflectionRow.tof` (µs), with `wavelength` and
  `two_theta` `None` on a bank and `line` 0; `CompiledTOFModel._nuclear_f2`,
  the one |F|² call `phase_peaks` now makes too; a bank's file is written under
  `BANK_REFLECTION_COLUMNS`; `plot_result(x_axis=None)` reads `result.axis`.
  The test runs every post-fit verb on the fitted synthetic bank and checks
  |F|² against diamond's closed form (32b²T² on all-odd hkl, 64b²T² on
  h+k+l = 4n, b = 4.1491 fm), the intensity against
  scale·m·|F|²·d⁴·sin θ_bank, the flight times against the tick list, and the
  CIF's `_refln` loop against the rows. The unfixed tree raised the issue's
  `AttributeError` on all three verbs and `ValueError` on the bare plot
  (probe, all other verbs ran). `1ee0e059e`: the review's fixes (below).
  Manual: `reference/exports.md` gains the `tof` row and the bank paragraph,
  `reference/figures.md` the default. Release note
  `docs/releases/unreleased/2135.changed.md`. The Status line is left as
  #2107 writes it, so the two PRs do not both edit it.
  *Review.* `/code-review high --fix` found five. Fixed: the CIF's probe and
  scattering-factor source tested `neutron_cw` alone, so a bank's file said
  x-ray; `write_recipe_tables` wrote two files on a bank before its refusal
  (now refuses first); mixed bank and scan rows half-wrote a file (now
  refused before opening it); `Refinement.reflection_table`'s docstring.
  Declined: `plot(two_theta_limits=)` on a bank windows flight times in µs
  while its name and the manual say degrees (call 5 below). The other
  `neutron_cw`-only checks (`topas_input.py`, `fullprof.py`,
  `topas_refined.py`, `solve/moves.py`) were checked: the TOPAS and FullProf
  writers refuse a bank by name first, and the others are not reached on a
  bank.
  *For Yue: five clear calls, one batch* (`docs/rulings.md` § Triggers,
  2026-12-04: other time-of-flight calls go to Yue even when clear). Each was
  blind-checked, and the checker made the same pick on 1-4.
  (1) A bank row is `ReflectionRow` with `tof` set and `wavelength`/
  `two_theta` `None`, as `RefinementResult` carries `two_theta`/`tof`.
  Rejected: a second row type; µs in `two_theta`.
  (2) A bank's file has its own columns, `tof` where a scan has `line`,
  `wavelength`, `two_theta`; every other column kept, since Pawley (#1982)
  and the magnetic term (T-6) will fill `merged_group` and `component` on a
  bank. Rejected: one column set, which adds an empty column to every scan's
  file.
  (3) A bank row's `intensity` is the per-reflection factor
  scale·m·|F|²·L·absorption·extinction, without the incident spectrum and
  channel width, which the model applies per channel. GSAS divides the
  observed counts by both (I_o = I'_o/W·I_i), so its reflection intensities
  are in this space. Rejected: both factors evaluated at the peak, an
  approximation.
  (4) `plot()`'s `x_axis` defaults to the result's own axis; a scan's default
  is 2θ as before. Rejected: keep the refusal.
  (5) `two_theta_limits` on a bank: left as it is and recorded here. `fit`,
  `run_stage` and `suggest` already take it in µs on a bank (`refine.py`'s
  deferred rename), so the plot matches the fit and only the manual's
  "degrees" is wrong (`reference/figures.md`, `reference/history.md`). The
  checker leans to documenting µs on a bank everywhere, with leaving it the
  runner-up. Not done here: it reaches beyond #1985.
  *Settled by Claude:* the CIF's probe on a bank is neutron (a defect; no
  alternative a refiner would take).
  *Measured.* `tests.reader_output` exits 0 (the standard scan fit's text is
  unchanged). Fast suite on `1ee0e059e` (origin/main `403444d17` plus this
  branch), `[dev]` venv, darwin/arm64, alone through the serial queue: 17410
  passed, 497 skipped, 31 xfailed. Two tests added, 0.02 s together. Full
  suite not run: no measured number moves.
  *Next.* Yue's word on the batch above, and on #2107's hump unit. Then the
  `TOFSource` refusals and `api-tof.md` placement; the `ESD` basis is Mike's
  form; Layer 0 on a bank is Mike's to build.

- **2026-12-08** — A Rietveld fit of a time-of-flight bank with two or more
  phases now returns its result with the weight fractions filled; before, every
  such fit converged and then raised while its result was built (#2073). Three
  smaller follow-ups are done or answered: a TOPAS import warning names each
  refined argument once, the design record no longer reads as fencing the bank
  fit it already ships (#1981), and the manual's hump-width row stays as it is
  because the page has no room. One task waits on Yue: the unit a bank hump's
  position and width are stored in. The rest of the list is larger work.
  *Done.* `4792b4545`: `_qpa_intensity_factor_diagnostics` reads the 2θ range
  only once a measured phase carries an `intensity_factor` equation; a test
  fits two silicon phases on the synthetic bank and checks the fractions against
  the generating scales (W₀ = S₀V₀/(S₀V₀ + S₁V₁), within 5e-3; measured 0.6382
  against 0.6389, GoF 1.02, plot looked at), and it failed on the unfixed tree
  with the issue's `ValueError`. `fa096c295` and `51a97a8af`: `TOPAS_TOF_FLAG_HELD`
  groups the held coefficients by the names they follow, so TOF_PV's two
  refined arguments appear once instead of three times. `1f9ea5d0c`: DESIGN.md's
  two fence sentences and `milestones/magnetic.md`'s scope paragraph point at
  ROADMAP § v2+'s dated amendments. `cb3713d62`: the manual row declined (the
  `reference/instrument.md` twin measured 49 980 characters, 20 under the cap;
  the phrase is 23). The `summary()` task and two of the three trims were
  already done by PR #1940 (2026-12-01), before this WP was filed; ticked with
  that note. Inherited entries for #2073 and #1981 removed, both now ticked
  tasks.
  *The class of #2073.* Every other `model.tt`, `tt_min`, `tt_max` and
  wavelength read in `refine.py`'s result build already skips a bank
  (`_is_tof`) or sits behind a feature a bank refuses. A probe fitted two and
  three phases (one absent, held) with cell and Biso stages and ran `summary`,
  `report`, `str(result)`, `write_qpa_table`, `parameters`, `geometry`,
  `predict` and `plot(x_axis="tof")`: all run. `reflection_table` still raises
  (#1985, this WP's own task, not touched here), and `profile_fraction`
  refuses a bank by name, on purpose. Not generalised: no `_is_tof` skip in the
  QPA finding, because a later rung that lets a bank evaluate a peak equation
  should meet the read and decide it, rather than find the finding silently
  absent (the code review's third finding, declined for that reason).
  *Settled by Claude* (blind-checked; the checker agreed on all three).
  (1) #2073's second branch, a bank phase carrying `intensity_factor`: no
  decision is left, because `compile_tof_model` refuses any peak equation on a
  bank by name before any work (WP-2107's refusal); the test makes that call.
  The triage's "goes to Yue" rested on a premise the tree does not hold.
  (2) The `TOPAS_TOF_FLAG_HELD` wording, under the reader-output delegation of
  2026-11-22; the checker's wording nit was taken.
  *Review.* `/code-review high --fix` found three nits: a name set met in two
  orders made two groups (fixed), an absence assertion that could not fail
  (removed), and the missing `_is_tof` skip above (declined).
  *Measured.* Fast suite on `ab1fc1e94` (before the wording-only
  `51a97a8af`; its file's 50 tests re-run after), `[dev]` venv, darwin/arm64,
  alone on the machine through the serial queue: 17336 passed, 497 skipped,
  31 xfailed. One test added: 0.36 s. `tests.reader_output` exits 0 (the
  standard constant-wavelength fit is unchanged). Full suite not run: no
  measured number moves.
  *For Yue: the bank hump's stored unit.* On a bank a hump's `position` and
  `fwhm` are in µs, but their stored `Parameter.unit` says `"deg"`, the schema
  default. The task said to write µs back "the same way" as PR #1942 did for the
  crystallite size. That mechanism does not transfer: the size write-back
  relabels only a value that was zero, and leaves a non-zero size in the wrong
  unit for the fit to refuse, while a hump's position and width are never
  zero. So it needs a new design (set µs where a bank's hump is registered and
  write it back whatever the value, or refuse a `"deg"` hump on a bank, which
  would refuse every bank hump saved so far). It changes what a saved bank
  instrument stores, and it widens the 2026-11-26 size ruling, so it goes to
  Yue (`docs/rulings.md` § Triggers: other time-of-flight calls; a ruling
  applies to its own case). Not built.
  *Next.* Yue's answer on the hump unit, then the post-fit verbs on a bank
  (#1985: the reflection table, the refinement CIF and `plot()`'s default
  axis), then the `TOFSource` refusals and the `api-tof.md` placement. The
  `ESD` basis is Mike's form; Layer 0 on a bank is Mike's to build.

- **2026-12-07** — PRs #1942 and #2016 merged from outside (a ghostshift runner,
  close-only PR #2065). The first two follow-ups of the bank fit are on `main`. A
  crystallite size carried from a scan to a bank was read about 88 times too wide; now a
  bank stores its size as K/L in Å⁻¹, and a size stored in the other geometry's unit is
  refused with the conversion named. The 1.14.0 cut no longer waits on this WP. A
  background hump on a bank is now checked for width in µs against the bank's own
  instrument peak, so a hump left at the 5.0 default width (5 µs) is reported as
  `HUMP_TOO_NARROW`, and `BACKGROUND_PEAK_WIDTH_UNAVAILABLE` is retired.
  *Done.* #1942 merged on 2026-12-04 as `b84ce8c6c`. Its commits: `dfeb68314` (the guard),
  `96dfd10ab` and `f78a74e0e` (2026-12-01, the skill row and the release fragment), and
  `8cdbcedff` with `ca38f125b` (2026-12-03, review round 1: each arm registers its own
  unit, and `compile_model` reads the shared longest-wavelength helper). #2016 merged on 2026-12-07
  as `71a3bcbb7`. Its commits: `07741e9f1` (2026-12-02, the guard), `3d33f60a8`
  (2026-12-05, a narrowed bank hump is not sent to a Layer 0 that abstains on a bank),
  `74be28665` and `aec341a60` (2026-12-06, `GuardFinding.bank` documented, and `None`
  where no writer asked). Tasks 1 and 2 ticked; Status set to 🔄; Priority P2 → P3,
  since its P2 reason was the size unit. Checked on the tree:
  `model.forward.size_unit_refusal`, `CompiledTOFModel.instrument_fwhm_us`, the
  `references/tof.md` row naming `1/A`, and no `BACKGROUND_PEAK_WIDTH_UNAVAILABLE` in
  `src/`. The session-start hook flagged this WP because neither merge had an entry. Not
  run here.
  *Next.* The bank hump's stored unit (`µs` written back as #1942 writes the size unit),
  then the smaller items in task order. Layer 0 on a bank is Mike's to build.

- **2026-12-05** — One ruling and one new task. Yue accepted the shift
  lead's clear calls ("post any drafts, accept any clear calls"). On PR
  #2016 that keeps the 4× hump-width bar on a bank as built, with the help
  entry saying it is unmeasured there (the hump-width task). The task list
  gains the bank hump's stored unit, which Mike flagged on #2016. No task was
  started here.

- **2026-12-04** — Three rulings from the 2026-12-03 triage batch. Yue
  answered "go" on #1978's option (a): the census on a bank is built now, as
  the Layer 0 task. He answered "go" on #1982's option (a): Pawley on a bank
  is a new rung after T-5, recorded in ROADMAP § v2+. He sent #1980 to Mike,
  since the reader is a time-of-flight one. That routing covers #1980 alone
  (`docs/rulings.md` § Triggers). Mike (mustachefeeling) holds the track as
  PRs off his fork, so the Layer 0 task is his to build. No task was started.

- **2026-12-01** — created, from the bookkeeping after PR #1548 merged. No open
  WP owns these follow-ups: 1927 and 2032 are closed, 2318 is the absorption
  factor (it took the `mu_r` refusal), 2061 fences bank widths out, and 2146 is
  a reader. Each premise was checked against `bf76c1009` (Context). The
  contributor holds the work as PRs off `main`, the size-unit PR first. Next:
  review that PR when it opens.
