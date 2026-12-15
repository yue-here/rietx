# WP-1926 — the exact Voigt is a supported shape: its cost, its width, its exports and its bound

Milestone: unscheduled · Status: 🔄 2026-12-15 — every task but the kernel landed; the kernel stays deferred until the compare readings show the shape in use, the maintainer's 2026-10-08 condition
Track: Candidates — named on a use case, not yet on a measurement
Depends on: — (PR #815 soft: the TOPAS whole-input writer the TOPAS task extends)
Priority: P4 2026-12-15 — was P3: only the compiled kernel is left, and nothing in it can start until the compare readings show `shape="voigt"` in use (the 2026-10-08 condition)

## Goal

`shape="voigt"` runs on the compiled tier, reports an exact FWHM, and each
writer states it or refuses it by name. The manual quotes the pattern-level
bias of the TCH pseudo-Voigt beside the shape bounds it already quotes. The
default stays the TCH pseudo-Voigt.

## Context

Issue #790 (mustachefeeling, 2026-10-06) is a design question with
measurements. rietx makes one approximate step in its profile: the
Thompson-Cox-Hastings pseudo-Voigt that turns Γ_G and Γ_L into Γ and η
(`model/profiles/pseudovoigt.py`). The exact Gaussian ⊗ Lorentzian exists as
`shape="voigt"` (WP-0405, Faddeeva `w(z)` in `model/profiles/faddeeva.py`).
Both shapes consume the same component FWHMs, so switching never touches the
parameter table. The issue recommends keeping `tchz_pv` the default and
making `voigt` first-class as an opt-in.

**What the issue measured** (at 7e9489ad, synthetic, not reproduced here):
the pV departs from the Voigt by up to 1.27 % of the peak height near
Γ_L/Γ_G ≈ 0.9. A pattern made with `voigt` and refined with `tchz_pv` lands
`lor_size` within -1.4 % to +0.2 % with the instrument held. With U, V, W, X
and Y free too, Y drops 18 % and U rises 7 % at an Rwp of 0.08 % on
noise-free data. TOPAS's `str`-level `lor_fwhm` (PR #782) sits 2.0e-3 of the
peak from rietx's pV and 4.3e-3 from its Voigt. TOPAS's own convolution onto
a PV peak type is a pseudo-Voigt approximation too (Technical Reference
§ 5.6). Its `more_accurate_Voigt` improves on it about 100×.

**Checked against the tree at 5d1f5f67:**

- *Derivatives and backends: covered.* `tests/test_cross_backend.py` carries
  the `families_voigt` row, and `tests/test_voigt.py` holds the Faddeeva
  accuracy, the limits, the analytic-against-FD Jacobian and the FCJ
  composition.
- *The shape bound: quoted and tested.* `MANUAL_FWHM_ERROR_PCT` = 0.43,
  `MANUAL_SHAPE_ERROR_PCT` = 1.3 and `MANUAL_CENTRE_ERROR_PCT` = 0.25
  (`tests/test_voigt.py:340-342`) hold `docs/manual/profiles.md`'s numbers.
  The pattern-level bias is not in the manual.
- *The compiled tier: declined.* `model/compiled.py` declines a `voigt` model
  and the numpy path runs (its docstring, line 25). Measured with
  `CompiledModel.evaluate` on a cubic Pm-3m cell at a = 14 Å, 10-140° at
  0.02° (6500 points), the lab instrument of `tests/test_lab_instrument.py`,
  macOS arm64, `[dev]`, load average 34-40: pV compiled 0.52-0.66 ms, pV
  numpy 1.3-1.8 ms, Voigt 4.2-10.6 ms. That is 8-16× the pV kernel and 3-6×
  numpy pV, two runs each, min and median. The Voigt answer is
  bit-identical with the tier on and off. The issue's own numbers are 12×
  and 5× on a 5500-point case.
- *The FWHM: the TCH quintic.* `CompiledModel.peak_fwhm` under `voigt`
  inverts (σ, γ) to the component FWHMs exactly and then applies the TCH
  quintic (`model/forward.py:1462`). It is evaluate-only and never in the
  residual. Olivero & Longbothum (1977) is 0.02 % by the issue's account.
  *Superseded in part 2026-11-16:* `peak_fwhm` under `voigt` now applies
  Olivero & Longbothum (`profiles.voigt.voigt_fwhm`, measured 0.024 % worst);
  `peak_gamma_eta` keeps the quintic for window sizing and FCJ node counts.
- *The compare row: present, unread.* `viz/compare.py` registers a `voigt`
  variant ("+ true Voigt peak shape"), and `tests/test_compare_ui.py`
  asserts every variant is reachable. No reading of it on the standards is
  recorded in `docs/milestones/` or the manual.
- *The writers: three of four already decide.* `write_fullprof_pcr` refuses
  a non-`tchz_pv` profile by name (`fullprof.py:3270`). `write_gsas_prm`
  and the `.instprm` writer write the widths and name the shape change in
  their diagnostic (`instrument_profile.py:1018`, `:1759`). On `main`,
  `write_topas_inp` states no profile. PR #815's whole input refuses
  `voigt` by name.

**Where the time goes in a kernel.** A new kernel is serial
`njit(cache=True, nogil=True)` over a row range on the shared pool, never
`prange`. Its equivalence bar is 1e-13 relative where it calls `exp`
(root CLAUDE.md, the compiled tier). The numpy Voigt stays the oracle, and
`RIETX_COMPILED=0` must still exercise it.

**Licensing.** TOPAS is closed: its Technical Reference and black-box runs
only. Weideman (1994) and Olivero & Longbothum (1977) are papers.

**The compiled tier is the `rietx-kernels` Rust crate now** (folded from
`### Inherited` on 2026-11-16; WP-1940, closed). `_kernels_numba.py` is gone
and `kernels/src/` holds one module per kernel family (`fcj.rs`,
`raster.rs`, …), so a Voigt kernel takes a module of its own, ships as a
minor kernel release and raises rietx's pin floor to it (`docs/RELEASING.md`
§ The kernel wheel). Its bar is `compiled.py`'s rule 3: 1e-13 relative where
it calls the C library's transcendental; a ulp bound asserted on every wheel
where it carries its own, as the FCJ `exp` does
(`test_the_fcj_exponential_holds_its_stated_bound`), plus a slow whole-fit
guard comparing the two paths.

**The TOPAS refusal is in code and pinned by no test** (folded from
`### Inherited` on 2026-11-16; the 2026-10-11 issue triage of #790).
`io/projects/topas_input.py:373-379` refuses any `profile.shape` other than
`tchz_pv` by name; checked against the tree at bc77a934, no test in
`test_topas_whole_input.py` or `test_projects_topas.py` passes
`shape="voigt"`, so the TOPAS task reduces to that test.

## Non-goals

- Fundamental parameters, and the transparency *shape* (Cheary & Coelho
  1992). Both sit behind the v2+ FPA fence (DESIGN.md, locked decisions).
- A hybrid with exact sample terms over a TCH instrument (#790 option d).
  The approximation lives in the Gaussian ⊗ Lorentzian seam itself.
- `indexing/peakfit.py`'s single-peak shape. The issue notes a -10 % Γ_L
  bias there; it is indexing's to decide once a kernel exists.

## Tasks

- [x] **Decided 2026-10-08 (maintainer), on #790's three questions.** (1) The
      TCH pseudo-Voigt stays the default. (2) The TOPAS writer refuses a
      `voigt` model by name until a TOPAS run measures `more_accurate_Voigt`.
      (3) The kernel pair is deferred until the compare readings show the
      shape in use.
- [x] Manual: § Thompson-Cox-Hastings pseudo-Voigt gains the pattern-level
      bias, measured here on a committed synthetic case, with test constants
      beside the three it has (2026-12-10: § What the approximation costs a
      refinement; `test_tch_pattern_bias_on_a_voigt_pattern_is_the_size_the_manual_quotes`)
- [x] Read the `voigt` compare variant on srm660c, srm676a, lab6_cbn and nac,
      and record the cumulative Δχ² panel in the handover (2026-12-10, on
      `srm660c`, `corundum` (the IUCr CPD round-robin corundum),
      `lab6_capillary` and `nac`; no `lab6_cbn` standard exists in
      `viz/compare.py`)
- [x] `peak_fwhm` under `voigt` by Olivero & Longbothum (1977); window sizing
      and `fcj_node_count` keep the quintic. A test against a bisected
      Faddeeva FWHM — `profiles.voigt.voigt_fwhm`, 0.024 % worst
      (`MANUAL_OLIVERO_FWHM_ERROR_PCT`), equation `prof-voigt-fwhm` in the
      manual, audit row `_OLIVERO_FWHM` at tier 2 (2026-11-16)
- [ ] Deferred until the compare readings show the shape in use: the kernel pair (symmetric and FCJ, forward and bases) in
      a `kernels/src/` module of its own, dispatched in `compiled.py`, held
      to rule 3's bar by `tests/test_compiled_kernels.py`'s pattern
- [x] The TOPAS whole-input writer refuses a `voigt` model by name, after
      #815 — in code; what is left is the test (2026-12-10:
      `test_an_exact_voigt_is_refused_by_name`, checked to fail with the
      refusal removed)
- [x] Tests + obs/calc/diff PNGs to `tests/output/` for the compare readings
      (2026-12-10: `docs/wp/1926-batch/voigt_compare_reading.py`, a reading that
      asserts nothing, so not a collected test)
- [x] Skill: none expected; a `references/` row only if the default moves or
      a writer gains a diagnostic code (2026-12-10: neither happened, no row)

## Acceptance

`shape="voigt"` evaluates on the compiled tier within its stated bar of the
numpy Voigt, or the WP records the decision not to build one. Its FWHM
matches a bisected Faddeeva FWHM to the bound the test states. Every writer
states the shape or refuses it by name.

```sh
.venv/bin/python -m pytest tests/test_voigt.py tests/test_compiled_kernels.py tests/test_cross_backend.py tests/test_compare_ui.py tests/test_manual.py -n auto --dist loadgroup
.venv/bin/python -m ruff check src tests examples
```

## References

- Thompson, P., Cox, D. E. & Hastings, J. B. (1987). *J. Appl. Cryst.* **20**, 79-83.
- Olivero, J. J. & Longbothum, R. L. (1977). *J. Quant. Spectrosc. Radiat. Transfer* **17**, 233-236.
- Weideman, J. A. C. (1994). *SIAM J. Numer. Anal.* **31**, 1497-1518.
- Coelho, A. A. TOPAS Technical Reference, § 5.6 (`more_accurate_Voigt`).
- WP-0405 (the Faddeeva Voigt), WP-1115 (the compiled tier), WP-1122 (the
  peaks buffer and the FPA fence).

## Handover log

- **2026-12-15** — bookkeeping in PR #PRNUM, written by a ghostshift runner; it changes no
  code. The 2026-12-10 entry asked the maintainer what "in use" means in his 2026-10-08
  condition for the Voigt kernel. That question no longer needs him: the WP stays open with
  the kernel task deferred on his own words, "until the compare readings show the shape in
  use", and nothing here decides what those words mean. The WP's other tasks are done.
  - **Keep the WP open, the kernel deferred: settled by Claude on the blind checker's pick,
    2026-12-15.** The author picked closing on the acceptance's second branch ("record the
    decision not to build one"), since both readings of the condition keep the kernel
    deferred. The checker picked keeping it open, for a reason the author missed: closing
    records a decision not to build, and so reads into the 2026-10-08 ruling a meaning its
    text does not state, which is the maintainer's own trigger. Keeping it open reads
    nothing into it. Under `docs/rulings.md` step 3 a fact the author missed decides, so the
    checker's pick is adopted and both are recorded. Alternatives weighed: close the WP
    (the author's pick), or build the kernel now.
  - **Re-rated P3 to P4** under `docs/wp/TEMPLATE.md`'s rubric: nothing in the WP can start
    until its condition is met.
  - **Next:** none until the compare readings show `shape="voigt"` in use. Then the kernel
    pair is the last task (a `kernels/src/` module held to rule 3's bar). Nothing measures
    use yet.

- **2026-12-10** — ghostshift runner (team shift 9db21f), PR #2167. The manual
  now says what the default peak shape costs a whole refinement, not only a
  single peak. On a synthetic LaB6 pattern drawn with the exact Voigt, the
  default pseudo-Voigt puts the Lorentzian size width 1.4 % low with the
  instrument held, and a calibrated X 5.8 % low. Both are 2-2.5 esd at 10⁴
  counts in the strongest line and still 2.5 esd at 10⁶, while the cell and
  the Biso stay inside one esd. On three of four real standards the exact Voigt lowers
  χ² by 2.6-13 %, and the gain sits on the peaks (between peaks 1-7 % of it).
  On SRM 660c it raises χ² by 4.9 %. On all three standards that refine X it
  moves X by +7 %, the sign and size the synthetic case predicts. The TOPAS
  writer's refusal of a Voigt model is now held by a test. The kernel stays
  deferred: whether these readings meet the 2026-10-08 condition is a question
  for Yue (below).

  *Done.* § What the approximation costs a refinement in
  `docs/docs/theory/profiles.md`, held both ways by
  `test_tch_pattern_bias_on_a_voigt_pattern_is_the_size_the_manual_quotes`
  (four cases, table `MANUAL_PATTERN_BIAS` beside the three shape bounds).
  `test_an_exact_voigt_is_refused_by_name` in
  `tests/test_topas_whole_input.py`, checked to fail with the refusal removed.
  `docs/wp/1926-batch/voigt_compare_reading.py` refits each standard under
  `rietx compare`'s protocol with and without the Voigt, prints the Δχ²
  localisation and parameter moves as JSON, and writes obs/calc/diff PNGs to
  `tests/output/`.

  *Measured: the pattern-level bias* (macOS arm64, `[dev]`). Pseudo-Voigt
  answer minus Voigt answer, both under one plan at the default peak cut, on
  one Poisson draw (seed 1926) weighted by σ = √max(y, 1); esd from the TCH
  fit:

  | case | quantity | 10⁴ counts | 10⁶ counts |
  |---|---|---|---|
  | instrument held | `lor_size` | -1.38 % (-2.07 esd) | -2.84 % (-2.64 esd) |
  | | scale | +0.54 % (+1.61) | +0.07 % (+0.11) |
  | | cell a, Biso La, Biso B | +0.17, +0.06, +0.01 esd | +0.06, -0.18, -0.00 esd |
  | U, V, W, X, Y free, cell held | X | -5.77 % (-2.52) | -7.86 % (-2.52) |
  | | W | +5.77 % (+0.92) | +10.3 % (+0.94) |
  | | Y | 0 → +0.0032° (+1.66) | 0 → +0.0024° (+1.07) |
  | | Biso La | -0.0090 Å² (-0.62) | -0.0054 Å² (-0.25) |
  | | scale | +0.35 % (+1.02) | +0.03 % (+0.05) |

  Reduced χ² of the TCH fit: 1.00 at 10⁴ counts, 14-15 at 10⁶. The test holds
  each quoted bias to 5 % of its printed value, each esd count to 15 %, and
  each "unmoved" row under its bound. The four cases cost 0.8-2.1 s each
  locally; they stay in the fast tier beside the sibling tests that hold the
  manual's other three TCH numbers, so a peak-chain change that moves these
  fails in its own PR.

  *Review fix.* The first draft measured on a noise-free pattern, where the
  fit's reduced χ² was 0.015 and every esd came out about eight times too
  small. It quoted 9-14 esd and said an esd shrinks as one over the square
  root of the counts. `/code-review` found both wrong by refitting at 10⁶
  counts. The test now draws Poisson noise and quotes both count levels.

  *Measured: the compare readings* (`baseline` against `voigt`; shares of Δχ²
  by channel class, from the baseline's Bragg signal over σ: core over half
  the local peak, flank the rest of the peak, between under 3σ; shifts in the
  baseline's esd; same macOS arm64 `[dev]` venv, two runs, the machine loaded
  by other runners, load average 60-90):

  | standard | Δχ² (voigt - TCH) | core / flank / between | largest moves | fit time TCH / Voigt |
  |---|---|---|---|---|
  | srm660c | +926 (+4.9 %) | 0.05 / 0.91 / 0.04 | X +7.0 % (0.95), Y -15 % (0.78), W -30 % (0.54) | 0.7-3.1 / 3.8-20 s |
  | corundum (round robin) | -490 (-2.6 %) | 0.28 / 0.71 / 0.01 | none over 0.6 esd | 0.7-2.3 / 15-48 s |
  | lab6_capillary | -31 578 (-13 %) | 0.50 / 0.43 / 0.07 | X +7.6 % (5.2), W -5.6 % (2.6), Y -19 % (1.4), Biso La +0.005 Å² (1.1) | 1.6-8.3 / 3.0-14.6 s |
  | nac | -14 682 (-5.4 %) | 0.30 / 0.72 / -0.01 | X +7.1 % (0.97), W -5.4 % (0.52) | 0.6-2.3 / 1.2-6.4 s |

  The cumulative Δχ² rises or falls on the peaks and stays flat between them
  on every standard. On lab6_capillary 56 % of it falls in 7.8-13.6° 2θ, the
  strongest low-angle lines. The Voigt fit costs 1.8-22× the TCH fit.
  Mechanism not measured: why SRM 660c alone fits worse under the Voigt.

  *Gotchas.* A synthetic pattern drawn at `compile_model`'s default cut is
  not what a fit at the plan's cut reproduces, so draw it at a tight window
  (1e-6 here). Drawn that way, the Voigt refit itself misses the truth at the
  default 2 % cut, noise-free: `lor_size` -0.40 %, Biso B -2.0 %,
  scale -0.11 %. That is the cut WP-2222 ruled sufficient on TOPAS's practice,
  and it cancels in the pseudo-Voigt-minus-Voigt difference the manual
  quotes. The WP names `srm676a` and `lab6_cbn`; the registry's keys are
  `corundum` and `lab6_capillary`.

  *Gates* (macOS arm64, `[dev]`, other runners' suites on the machine). Fast
  suite on the tree before the last fix: 17 597 passed, 497 skipped, 31
  xfailed, 2 failed in 11 min 18 s. The two failures were
  `test_validation_matrix.py`'s partition of Theory headings, which the new
  manual heading broke; it now joins the profile feature in
  `src/rietx/features.py`, and that file then gave 1280 passed. Ruff and
  CI's Vale step clean (no warning on the new lines).
  `tests.reader_output` exits 0, unchanged. No audit-table row and no
  heuristic in the package was added, so no generality review.

  *Settled by Claude* (checked blind by one `decision-check` agent, given the
  evidence and options without the author's picks):

  - **The bias is the pseudo-Voigt answer minus the Voigt answer under one
    plan**, settled by Claude under the measurement above: it cancels the
    default cut's own bias, which TCH-minus-truth would fold in. The checker
    picked the same. Alternative: TCH minus truth, or both fits at a 1e-3
    closing window.
  - **The test runs in the fast tier**, settled by Claude under
    `tests/CLAUDE.md` § Budgets in tests and the sibling tests' tier. The
    checker picked the same (lean). Alternative: `@pytest.mark.slow`, seen
    only in the nightly.
  - **The four standards are `srm660c`, `corundum`, `lab6_capillary` and
    `nac`**, settled by Claude under the registry's contents. `corundum` is the IUCr CPD
    round-robin corundum, which the WP called `srm676a`. `lab6_cbn` is an
    acceptance suite with no compare standard, and `lab6_capillary` is the same beamline and compound. The
    checker picked the same. Alternative: build a `lab6_cbn` standard first.
  - **The compare reading lives in `docs/wp/1926-batch/`**, the checker's pick
    adopted: the author had put it under `tests/`, and the checker found the
    convention the author missed (one-off WP measurements sit in
    `docs/wp/NNNN-batch/`, about 55 of them). Alternative: a slow pytest.
  - **The compare page's `voigt` description now says cores and flanks**,
    settled by Claude under the measurement (lab6_capillary's cores carry 50 %
    of the Δχ²) and the 2026-11-22 delegation for text a reader receives. The
    checker raised it. Alternative: leave "concentrated in the peak flanks".

  *For Yue* (the checker's route too: it reads a meaning into his ruling).
  The 2026-10-08 decision defers the Voigt kernel "until the compare readings
  show the shape in use". The readings above show the shape matters on real
  data on one standard in four by more than one esd (the 11-BM LaB6
  capillary's X, 5.2 esd), and nothing measures whether anyone uses
  `shape="voigt"`. Does "in use" mean "matters on real data", "people use it",
  or neither? Under either reading the evidence points to keeping the kernel
  deferred. The alternative the acceptance allows is to record the decision
  not to build one and close the WP.

  *(Superseded 2026-12-15: settled without his answer, see that entry.)*
  Next: Yue's answer on the kernel condition. If the readings meet it, the
  kernel pair is the WP's last task (a `kernels/src/` module, rule 3's bar);
  if not, the WP records the decision not to build one and closes on its
  acceptance's second branch.

- **2026-11-24** — maintainer's post-merge entry, PR #1818. Mike's PR #1605
  merged on 2026-11-24 as `7b4ed1d45`. A peak drawn with the exact Voigt now
  reports its Olivero & Longbothum width on main. The default shape is
  untouched. Six tasks stay open, so the WP does too.

  - **Round 2 of review** (head `66cb4bde6`). Round 1 (2026-11-17, at
    `0477bb98`) had no findings. The one commit since set this file's Status
    and regenerated the index, and `wp_index.py --check` agreed with it.
  - **What ran before the merge.** The review stacked #1604, #1605, #1494 and
    #1266 onto main `00f9c6bc3` in merge order. The full suite on that stack
    (macOS arm64, Python 3.12, `[dev,jax]`, nothing else running) gave
    16 867 passed, 272 skipped, 52 xfailed and 0 failed. On main `c368ca3ba`
    the same stack merged clean, and the targeted suites gave 1440 passed.
  - **The tier of `_OLIVERO_FWHM` is settled at 2.** The 2026-11-16 entry left
    it open for the maintainer. Settled by Claude under Rule 5's convention:
    the same job sits at tier 2 in `pseudovoigt._TCH_GAMMA`, `_TCH_ETA` and
    Rouse et al.'s `absorption._A1`.. `_B2`. Each is an empirical closed form
    for a quantity rietx could compute, with an in-repo test of its error.
    The PR's reviewer recommended tier 2, and the generality judge found it
    holds there. A blind check, given the evidence without the pick, also
    chose tier 2. The judge called tier 1 defensible, and that is the
    alternative. Neither tier changes behaviour, and tier 2 needs no
    `approved` field.
  - **Still unread:** `olivero1977` itself (FETCH row 381). The coefficients
    are checked by measurement only, as the 2026-11-16 entry says.

  Next: the manual's pattern-level bias (the first open task), then the
  `voigt` compare readings on the four standards. Those readings decide
  whether the deferred kernel pair is worth building.

- **2026-11-16** — review fix-ups, PR #1605. The manual now says the Olivero
  width is what a Voigt *model* peak reports (`CompiledModel.peak_fwhm`), and
  that the indexing peak list (`indexing/peakfit.py`, `_fit_at`) still reports
  the TCH Γ under `shape="voigt"` on purpose, for comparability. The three
  "~1 %" comments on the quintic (`forward.py` `compile_model` and
  `window_sizing`, `peakfit.py` `_fit_at`) now give the measured 0.43 %.
  *Provenance:* `olivero1977` is not held (FETCH row 381, no open copy), so
  nobody here has read the paper's statement of the coefficients or its stated
  accuracy. They are checked by our own measurement only: the test's
  121-point sweep, and the reviewer's independent SciPy `voigt_profile`
  sweep (4001 ratios, 1e-4..1e4, worst 0.02367 % at Γ_L/Γ_G = 0.290).
  *Open for Yue:* the tier of `_OLIVERO_FWHM`. The row says tier 2; the
  reviewer recommends keeping tier 2, the same kind as
  `pseudovoigt._TCH_GAMMA`/`_TCH_ETA` and Rouse et al.'s `absorption._A1.._B2`
  (an empirical closed form fitted to a quantity rietx computes exactly, with
  an in-repo test of its error). Neither tier changes any behaviour.

- **2026-11-16** — ghostshift runner, one task, PR #1605. A peak drawn with
  the exact Voigt now reports its own width: the number the diagnostics, the
  observation count and the magnetic reports read is within 0.024 % of the
  true Voigt FWHM, where it was up to 0.43 % off through the pseudo-Voigt's
  formula. Nothing changes for the default shape, and the windows and FCJ
  sizing a Voigt fit uses are unchanged too, so no fitted value can move.
  *Done:* `profiles.voigt.voigt_fwhm` (Olivero & Longbothum), used by
  `CompiledModel.peak_fwhm` under `"voigt"`; `peak_gamma_eta` keeps the
  quintic. Manual equation `prof-voigt-fwhm` with bib `olivero1977` (Crossref
  and OpenAlex agree; the paper is not held, FETCH row 381). Audit row
  `_OLIVERO_FWHM`, tier 2. `### Inherited` folded into Context and Tasks: the
  kernel task now points at `kernels/src/` (the Rust crate), and the TOPAS
  task is the missing test only (`topas_input.py:373-379` refuses).
  *Measured:* 121 log-spaced Γ_L/Γ_G in 1e-3..1e3 plus both limits against a
  bisected Faddeeva FWHM: Olivero 0.0237 % worst at 0.28, TCH 0.432 % at
  0.45; Gaussian limit exact, Lorentzian +3.1e-6. Fast suite on a Linux workstation (`[dev]` venv, Linux x86_64 under WSL,
  commit 12f6336cc, `-m "not slow" -n 8`, shared with another job at load 15-27):
  14852 passed / 280 skipped / 32 xfailed / 0 failed, 1002 s. The two added tests
  cost 0.21 s together in that run's junit; they are the only tests added, so the
  count should be the merge-base's +2 (not measured on it). Canary (test_voigt, audit_table,
  help, low_angle_region, derivative_bases_batched, `-n 4`): 104 passed. The
  full selection was not run: under `"tchz_pv"` the change is bit-identical
  (pinned), and no slow test reads a Voigt peak width.
  reader_output exit 0 (unchanged against bc77a934e).
  *Review:* a read-only review subagent found no defect; two notes applied
  (the manual's reader list gained the magnetic-only region;
  `instrument_fwhm_deg` says it stays on the quintic, so the width
  diagnostic compares Olivero phase widths with a quintic instrument scale,
  up to 0.43 % apart, which sets a scale and nothing else). Not applied: the
  old "~1 %" comment at `forward.py` `compile_model`'s quintic (0.43 %
  measured), out of this diff.
  *Generality:* two items, both **holds** (judge's sections, unedited):

  #### `rietx.model.profiles.voigt._OLIVERO_FWHM` (constant, tier 2, value (0.5346, 0.2166))

  **Verdict: holds.** The case for it is stronger. It decides nothing. It is a closed-form approximation to a number the package could compute exactly. It applies only under a shape the caller chose. Its error is measured in this repository across the whole mixing range. The case against found nothing.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides that the caller did not ask for | "the reported FWHM of shape='voigt' only, never window sizing" (row `evidence`, `_audit.py`) | It picks no action. `CompiledModel.peak_fwhm` reaches it only when `self.shape == "voigt"`, which is opt-in; the default `tchz_pv` path is unchanged, and `test_peak_fwhm_under_voigt_is_olivero_and_window_sizing_keeps_the_quintic` pins that bit for bit. Under voigt the reported width moves by at most about 0.4 % (from the TCH quintic's 0.43 % error to 0.024 %). That width feeds the existing thresholds in `refine.py:10859` (the low-angle diagnostic), `refine.py:11918` (the width census), `optimize/statistics.py:1364` (the observation count), the satellite and magnetic reports, and `strategy/magnetic.py:749`. Those thresholds have their own rows, and this change only makes their input more accurate. | holds |
  | 2. Rule 1's kind, and the row's `ambiguity` | none given (a constant row needs no `ambiguity` field, per the `Row` docstring) | No ambiguity of any of the three kinds. The exact Voigt FWHM is a definite number; the coefficients only approximate it. | holds |
  | 3. Case against | — | none found. A refiner who wanted the exact width could bisect the Faddeeva function. At 0.024 %, no width-based diagnostic level could plausibly change. | none found |
  | 4. Case for | "measured within 0.024 % of the bisected Faddeeva FWHM over the whole mixing range" (row `evidence`); manual equation `prof-voigt-fwhm` | Confirmed in the diff: `test_olivero_reproduces_the_voigt_fwhm_to_the_bound_the_manual_quotes` sweeps 121 ratios Γ_L/Γ_G (Lorentzian over Gaussian width) from 1e-3 to 1e3, plus both pure limits. It asserts the 0.024 % ceiling, a floor at half of it, and that the worst case falls at a ratio between 0.2 and 0.4. Keeping the TCH quintic instead leaves the reported width off the shape actually evaluated by up to 0.43 %. | holds |
  | 5. Tier and source | Tier 2: Olivero & Longbothum (1977), JQSRT 17, 233 (docstring, `references.bib`) | A tier-2 citation that tested the formula. I did not check what the seven programs report as a Voigt FWHM by default: `docs/practice.md` has no entry on it, and I do not recall it reliably. Arguably this is tier 1 under the numerical-setting clause, since it controls how accurately rietx computes a number, not what it decides, and a test bounds its error over every input it claims. Either tier keeps it. | holds (tier 1 also defensible; maintainer's call) |
  | 6. Unrelated dataset families | none given (none needed) | No dataset is involved. The reference is the exact Faddeeva computation, so the test is verification by arithmetic identity, not validation. | n/a |
  | 7. Record field or code that says it fired | none given | No field is needed for an approximation that takes no action. The shape choice is already on the instrument profile (`profile.shape`). | holds |

  Evidence that would change the verdict: a consumer that sets an action's threshold from `peak_fwhm` in a way that is sensitive at the 0.4 % level, or a program default that reports a different Voigt width and that rietx output is meant to match.

  #### Second trigger: heuristics the table cannot see

  **Verdict: holds.** No unseen heuristic was added. The case against found nothing.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides that the caller did not ask for | `peak_gamma_eta` keeps the quintic for window sizing and FCJ node counts (the quadrature node counts for the axial-divergence correction), while `peak_fwhm` uses Olivero; "decided 2026-10-08" (`forward.py` docstring; manual; WP checklist) | The `if self.shape == "voigt"` branch in `peak_fwhm` dispatches on a shape the caller named. It is not an ordering or fallback chain the package chooses. Window sizing under voigt is unchanged from before the diff (bit-identical, pinned by test). So no action, threshold or default moved, and nothing new is always-on. The inline literals are `2.0 *` (half-width to full width) and `GAUSS_FWHM_TO_SIGMA`, both arithmetic. No skill prose was added. | holds |
  | 2. Kind of ambiguity | — | None; this is pure arithmetic. | holds |
  | 3. Case against | — | none found | none found |
  | 4. Case for | "one sizing rule keeps a `"voigt"` fit's windows those of the same `"tchz_pv"` fit" (manual, `profiles.md`) | Sound. The sizing is frozen per stage and approximate by design, and it is already governed by existing sizing rows. | holds |
  | 5. Tier or source of the decision | maintainer, 2026-10-08 (dispatch) | Partly on record. The WP's "Decided 2026-10-08 (maintainer)" item names only #790's three questions: TCH stays the default, TOPAS refuses voigt, the kernels wait. The split between the reported width and the sizing width is in the checklist task written when the WP was created that day ("window sizing and `fcj_node_count` keep the quintic"), not in that decided item. | weak provenance, no effect on the verdict |
  | 6. Dataset families | — | n/a | n/a |
  | 7. Record field or code | — | None is needed: nothing fires. | holds |

  Evidence that would change the verdict: a later consumer that reads `peak_gamma_eta`'s Γ as a reported width under voigt, or a sizing rule that diverges between the two shapes.

  Author's answer: no `fails`. On item 5 of the first section, tier 2 is kept as written; tier 1 is the maintainer's call.

  *Next:* the manual's pattern-level bias on a committed synthetic case
  (first, since it is self-contained); then the TOPAS refusal test (one
  `pytest.raises` passing `shape="voigt"` to `write_topas_inp`); then the
  compare readings on srm660c, srm676a, lab6_cbn and nac, which decide
  whether the deferred kernel pair is wanted.

- **2026-10-08** — created, from the 2026-10-08 issue triage (issue #790).
  Checked against the tree at 5d1f5f67: the Voigt has a cross-backend row, a
  compare variant and three writers that decide; it has no compiled kernel
  (8-16× the pV kernel, measured above), no exact FWHM, no TOPAS statement
  and no pattern-level bound in the manual. No open WP owns it: WP-1521 is
  the compiled tier's reporting, WP-1911 the writers' setting, scale and
  free set, and WP-1122 (🛑) the peaks buffer. Decided 2026-10-08: TCH stays the
  default, TOPAS refuses by name, the kernel pair waits. *Next:* the manual's
  pattern-level bound on a committed synthetic case.
