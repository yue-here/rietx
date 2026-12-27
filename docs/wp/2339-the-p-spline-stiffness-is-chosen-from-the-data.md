# WP-2339 — the P-spline background's stiffness is chosen from the data

Milestone: unscheduled · Status: ⬜
Track: What fires, and what stays silent
Depends on: — (1542 soft: the same `auto_background` call and its seed default)
Priority: P4 2026-12-06 — was P3 under WP-1931: no task can start until a criterion exists that does not read profile misfit as background (the 2026-10-11 ruling); a criterion proposed with its source lifts it

## Goal

The co-refined P-spline's stiffness λ is chosen from the data by a stated
criterion that does not read profile misfit as background, with the effective
degrees of freedom reported beside it.

## Context

Moved from WP-1931 on 2026-12-06. That WP's order-scan half shipped
(`BACKGROUND_ORDER_AT_CAP`, PR #871; `BACKGROUND_SMOOTHING_AT_FLEXIBLE_END`,
PR #1368), and it closed with this half parked by the maintainer's ruling of
2026-10-11. The text below is WP-1931's, moved whole, so this file is the one
place the parked work lives. Its task numbers are WP-1931's, and that WP's
tasks 2-6 are tasks 2-6 here.

**The P-spline today.** `auto_background(kind="pspline")` never calls a
selector. It builds `BackgroundPSpline.for_range(…)` at
`lambda_smooth=PSPLINE_LAMBDA_SMOOTH` (1.0; `background/auto.py:179`), and λ is
weighed against the data at compile (root CLAUDE.md, the background clause;
WP-1454). A smoothing strength must not be readable as a wavelength, since λ is
the package's wavelength symbol (the maintainer, 2026-10-11).

**The proposal** (issue #833, item 1):

1. `select_pspline_lambda(data, …)`: λ by REML on the penalised linear
   problem at the Le Bail stage, where the background competes only with free
   intensities. The second-difference penalty is the random-effects
   precision, so in the Gaussian linear case the criterion is exact and needs
   one eigendecomposition of the penalty in the data metric.
   `FitReport.background` carries tr(H), the effective degrees of freedom.

**Prior art.** Inside the field, GSAS, GSAS-II, TOPAS and FullProf all leave
the background order to the user. Outside it, a smooth nuisance curve is a
penalised spline with its smoothing parameter chosen by REML or marginal
likelihood (Wood 2011); Reiss & Ogden (2009) show REML under-smooths less
often than GCV (Craven & Wahba 1979, the classical fallback); the penalised
fit's Bayesian covariance has whole-curve coverage (Marra & Wood 2012).
**Licensing:** mgcv, the reference implementation of Wood's method, is
GPL, so this is built from the papers only.

**What a session must square first.** WP-1454 made λ a number weighed
against the data (√(λ·m)/σ̄, frozen at compile), and WP-1055 measures the
too-flexible side as `BACKGROUND_ABSORPTION`. A data-chosen λ changes what
every P-spline fit frees by default, so `FitReport.background`'s absorption
table on the acceptance suites is read before and after. Choosing λ at the Le
Bail stage and then holding it through the Rietveld stages is a protocol
claim the proposal makes and has not measured.

### The ruling and the measurements behind it (from WP-1931)

The three entries below arrived as `### Inherited` and all still hold. The
second records the maintainer's ruling of 2026-10-11 (commit `24850ea95`):
tasks 2-6 wait for a criterion that does not read profile misfit as
background. Tasks 7 and 8 are outside that ruling.

- **2026-10-11, from the issue triage (#833): task 1 is in PR #871, and the
  reporter measured task 2, which undercuts the selector and this WP's
  acceptance.** PR #871 (open, 2026-10-10) adds `BACKGROUND_ORDER_AT_CAP`
  with its manual and skill rows. The reporter's comment of 2026-10-10 is a
  spike on `33fe516e`, no code proposed. They ran exact Gaussian REML (Wood
  2011 § 2 eq. 4) on the Le Bail stage's linear problem, checked against a
  dense evaluation on a 300-point synthetic. λ is `lambda_smooth` (default 1).
  - **Standards: interior, and reading misfit as background.** Si 640c and
    LaB₆ 660a at auto and 1° knots: REML λ 1.8e-5 to 1.3e-3, tr(H) at the
    coefficient count, φ̂ 1.3 and 3.1-3.3. Misfit-free replicates of the same
    problem give φ̂ 1.0 and λ 1.9e-3 to 2.1e-2: 6-350× above REML on the
    real data, and still 50-540× below the default.
  - **WP-1055's fixture: the right answer is the edge.** Its true background
    is flat, which is in the penalty's null space. At the generating profile
    REML runs to λ ≥ 2.6e12 and Biso lands at 0.688(194) and 0.685(964)
    against 0.5. With the profile fitted beside a 1° spline the Le Bail stage
    degenerates first (Rwp 0.21, five `BOUND_HIT`), and REML follows it to
    1.9e-4, where Biso B goes to −0.185 with `BACKGROUND_ABSORPTION`.
  - **This WP's acceptance cannot tell the arms apart.** "Interior" fails on
    the fixture exactly where REML is right. "Biso within 2 esd of 0.5" is met
    by λ = 0 too, since B's esd is 1.15. `worst_absorption` separates them,
    0.46 against 0.08.
  - Not measured: a Le Bail-stage λ carried through the Rietveld stages.

  Whether tasks 3-4 go ahead, and on which criterion, is the maintainer's
  call. Not reproduced here. Checked against the tree at 7d9be3cb:
  `select_pspline_lambda` does not exist under `src/`, and
  `BACKGROUND_ORDER_AT_CAP` exists only on PR #871's branch.

- **Decided 2026-10-11 (#833): the REML selector is parked.** Task 1
  (`BACKGROUND_ORDER_AT_CAP`, PR #871) goes ahead on its own. Tasks 3-4
  (`select_pspline_lambda` and its default) wait until a criterion exists that
  does not read profile misfit as background. The reporter's measurement above
  is the reason: on both standards REML makes the background more flexible
  than the default, which is the harm `BACKGROUND_ABSORPTION` guards. When the
  work resumes, the acceptance is rewritten around `worst_absorption`, the one
  measure that separated the arms (0.46 against 0.08). The maintainer also
  noted that λ is the package's wavelength symbol. So any new name, message or
  document for the smoothing strength must not be readable as a wavelength.
  `lambda_smooth` (WP-1454) is the existing case.

- 2026-10-31, from the issue triage (issue #833): a case for the parked
  selector's acceptance, with no profile misfit at all (reporter, 2026-10-29,
  synthetic, no code proposed). Two families come from rietx's own forward
  model, with the truth's profile equal to the model's. One is a cubic
  perovskite on a capillary with a 4-term Chebyshev background. The other is
  rutile in Bragg-Brentano with Kα1+Kα2. Each has 20 seeds.
  `auto_background(data, seed=True)` leaves an edge error of a few tenths of a
  percent of the background. It alternates in sign within the first 15° and
  returns at the top end. A truth-form Chebyshev control shows none. A
  coherent-residual scan (#1215) fires on 17/20 and 20/20 with the auto
  P-spline, and on 0/20 with the control. `AIR_SCATTER_UNDECLARED` fires on
  clean rutile on 20/20 with the P-spline and 0/20 with the control. The
  error's significance grows with counts (9.0σ to 25.5σ at 10× counts), while
  its size stays near +0.8 %. The reporter suggests that the selector's
  acceptance include the error in the first and last ~15° against a truth-form
  control, read with `worst_absorption`. No threshold is proposed. Checked
  against the tree at d87c8cc91: `auto_background` exists
  (`background/auto.py:92`) and the REML tasks are unticked. The figures were
  not re-run. They come from one source, the same forward model.

### Inherited

- **2026-12-26, from hunt 13: the default P-spline against a Chebyshev on 24 deposits of the COD.** Each
  pattern was fitted twice by the same recipe, with `auto_background(kind='chebyshev')` (9 to 16 terms) and with
  `kind='pspline'` at its default λ = 1. The spline's Rwp is higher by more than 0.005 in eight and lower
  by that much in one.

  | COD | Chebyshev | P-spline | published |
  |---|---|---|---|
  | 7043162 | 0.020 | 0.080 | 0.025 |
  | 2242869 | 0.148 | 0.183 | 0.125 |
  | 2242872 | 0.078 | 0.100 | 0.050 |
  | 2022377 | 0.084 | 0.104 | 0.076 |
  | 4000724 | 0.111 | 0.128 | 0.079 |
  | 4341500 | 0.069 | 0.076 | 0.036 |
  | 4000894 | 0.066 | 0.072 | 0.067 |

  (The eighth, 2300558, is a bad fit both ways, from a cause of its own.) In 7043162 the background is a
  straight line under a hump, its B values move by 10 Å², and that of calcium by 47 esd. In 4000894 the B of
  iron and sodium move by 3.7 and 3.5 esd. The report lists the regions, abstains, and does not name the
  background. Neither choice fits 2240592, whose hump at 18 to 24° leaves Rwp at 0.18 against 0.060. The
  Chebyshev scan stopped at 9 terms there. The authors who state a count used 9 to 36. This is evidence for the
  goal. It proposes no criterion, so the parking stands.

- **2026-12-20, from the issue triage (#833): three of the reporter's later
  comments are recorded nowhere, and none has a reply.** Not re-run here.
  (a) 2026-11-12 17:30: the absolute `worst_absorption` level follows peak
  breadth rather than background error (a truth-form background reads 0.23
  at X = 0.3° and fires at X = 1.0°), and knot spacing mattered more than λ
  (1° knots sent a Biso negative, 3° knots at λ = 0.01 fitted the hump with
  χ² 0.99-1.04). Proposed: state the stiffness as the narrowest background
  feature in peak FWHM and derive knots and λ from it; make the absorption
  flag relative to a two-term fit; meanwhile a skill rule, `lambda_smooth=0.01`
  at knots of 3° or wider under a broad hump. (b) 2026-11-12 17:30: the order
  scan returns its cap because the mask leaves peak tails, and the 11-BM Si
  640c and NAC files have positively correlated noise (lag-1 −0.56 against
  white noise's −0.67), which floors the Durbin-Watson statistic at 0.44.
  Proposed: widen the mask by a FWHM multiple and report the fraction kept;
  check the noise before trusting the DW stop. (c) 2026-11-16: a relative
  flag's denominator moves with non-background misfit (on SRM 1976a the ratio
  goes 1.64 to 2.03 between polarisation K = 1.0 and 0.5), so: report the
  ratio and the denominator's χ² with no threshold, or keep a threshold with
  a fixed reference form and a floor? The 2026-11-12 15:24 comment was
  withdrawn by its author. These change a background default and a report
  verdict, so they wait on the maintainer with this WP's parking. Checked at
  `286820c77`.

- **From WP-2368, 2026-12-11.** In Pawley, the esd of the `auto_background` P-spline from the
  data rows alone (penalty rows left out) reads 7.5 to 29 % of the background at the end of three
  real overlapped patterns (PbSO₄ X-ray and neutron, Ba₂FeSbSe₅), against 1.4 to 4.6 %
  for a Chebyshev of 6 or 13 terms. The data do not fix the P-spline there; its penalty does.
  `docs/wp/2368-probe/real_patterns.txt`.

## Non-goals

- The Chebyshev order scan and its cap report: WP-1931, shipped.
- The seed default (#725, #833 item 3): WP-1542.
- Changing the arPLS mask or `select_arpls_lambda`.

## Tasks

- [ ] A criterion that does not read profile misfit as background, proposed
      with its source and put to the maintainer before any build (the
      2026-10-11 ruling's gate). REML alone fails it on both standards (Context).
- [ ] Measure REML's λ on Si640c, LaB₆ 660a and WP-1055's fixture before
      building the selector: interior or not, tr(H), and Biso on the fixture.
- [ ] `select_pspline_lambda`, with its reference in the docstring, and the
      decision whether `auto_background` calls it by default (the
      maintainer's).
- [ ] tr(H) on `FitReport.background`.
- [ ] Tests, and the acceptance suites' `BACKGROUND_ABSORPTION` table before
      and after, with obs/calc/diff PNGs to `tests/output/`.
- [ ] Skill: the new code's `references/judging.md` row; a SKILL.md line only
      if the default changes.

## Acceptance

Rewritten when the work resumes, around `worst_absorption`, the one measure
that separated the arms (0.46 against 0.08; the 2026-10-11 ruling). WP-1931's
draft, kept for the record, cannot tell the arms apart (Context): "The selected
λ is interior on both standards and on WP-1055's fixture, whose Biso lands
within 2 esd of 0.5 at that λ. Replicate coverage on the two standards does not
move."

```sh
.venv/bin/python -m pytest tests/test_background_auto.py tests/test_auto_background_seed.py -n auto --dist loadgroup
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #833; #725 (WP-1542).
- WP-1055 (`FitReport.background`, the over-flexible fixture), WP-1454 (λ
  against the data), WP-1309.
- Wood, S. N. (2011). *J. R. Statist. Soc.* B 73, 3-36,
  doi:10.1111/j.1467-9868.2010.00749.x.
- Reiss, P. T. & Ogden, R. T. (2009). *J. R. Statist. Soc.* B 71, 505-523,
  doi:10.1111/j.1467-9868.2008.00695.x.
- Marra, G. & Wood, S. N. (2012). *Scand. J. Statist.* 39, 53-74,
  doi:10.1111/j.1467-9469.2011.00760.x.
- Craven, P. & Wahba, G. (1979). *Numer. Math.* 31, 377-403.

## Handover log

- **2026-12-06** — filed by the ghostshift close-only runner (PR #2053), when
  WP-1931 closed with its tasks 2-6 parked. The template puts what a closed WP
  did not cover in a new WP, and no open WP owns the P-spline's λ: 1460 is
  about a declared air term beside the spline, 2074 reads the spline's residual
  without choosing λ, and 1454 and 1055 are closed. Context, tasks and
  references are WP-1931's, moved whole; nothing was re-measured.
  Next: nothing until a criterion is proposed. The first task says what
  unblocks the rest.
