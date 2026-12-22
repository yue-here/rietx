# WP-2232 — A size near no broadening is quoted as a bound

Milestone: unscheduled · Status: ✅ 2026-12-09 — a size or strain the data cannot tell from no broadening prints as a one-sided 95 % bound, read off the esd with no refit (PR #2114)
Track: What fires, and what stays silent
Depends on: 2060 soft (the profile interval and its one-sided cut)

## Goal

A crystallite size or microstrain derived from a width coefficient near zero is reported with an
interval that covers. Where the data cannot exclude no broadening, a size reads as a lower bound
and a strain as an upper bound, never as value ± esd.

## Context

**Where it came from.** The maintainer's best-practice review of the width parametrisation
(2026-11-21, the session behind PR #1743). rietx refines sample broadening as coefficients that
enter the peak shape linearly: `gauss_size` and `gauss_strain` in deg² of Gaussian variance,
`lor_size` and `lor_strain` in deg of Lorentzian FWHM, all bounded at 0. FullProf, RIETAN-FP and
BGMN do the same (`docs/practice.md` § What a refined parameter is). The survey found the
parametrisation sound and kept it. This WP is the one gap it found.

**The mechanism.** `model/microstructure.py:_reading` converts a coefficient to a size or a strain
after the fit. It returns `at_zero` when the coefficient sits on its floor (line 85). Above the
floor it returns value ± a one-parameter esd (line 97): σ_c/c for a FWHM coefficient and
σ_v/(2v) for a variance, since the FWHM is √v. That linear propagation is exact for a derived
quantity of one parameter near its value. It fails near zero. As c or v approaches 0, the relative
esd grows without limit. The true interval is one-sided: a size's upper end can be infinite, and a
strain's lower end is 0. So a coefficient one or two esd above its floor gives a symmetric ± that
reaches into sizes the data exclude and hides the open end.

**What already exists.** `Refinement.profile_interval` (`refine.py:4885`,
`strategy/parameter_interval.py:399`) pins a value, refits the rest and walks until Δχ² crosses
its cut. It carries the one-sided ½χ²₀ + ½χ²₁ cut of Self & Liang (1987) for a parameter bounded
at its null value (`parameter_interval.py:7-26`). A profile interval on the coefficient maps
through the monotone conversion L = Kλ/c to an interval on the size, with no further refits.
Today it runs automatically only for moment angles (WP-1929, WP-2060).

**The caution from WP-2060.** Its coverage table measured the profile interval on a width,
`profile.y` with W 30 % too large: 0.74 against a nominal 0.95, where the Wald interval covered
1.00. So under a misspecified model the profile on a width can mislead, which is why WP-2060
left widths with the flag alone. This WP must measure coverage on width coefficients before
choosing a rule, on a correct and on a misspecified model.

**Practice.** GSAS-II refines size and mustrain directly and reads their esds off the refined
variable (`GSASIIstrIO.py:3530-3549`). TOPAS propagates a dependent parameter's esd through the
full covariance (Technical Reference §2.17). Neither reports a bound near no broadening (checked
in #1743's survey). Outside diffraction, MINUIT's MINOS and lme4's profiling are the standard
intervals near a boundary, and a variance at 0 is tested with the χ̄² mixture (Self & Liang 1987;
Stram & Lee 1994).

## Non-goals

- Changing the parametrisation. The coefficients stay (#1743's survey).
- ~~A coefficient on its floor. It already reads `at_zero`.~~ Superseded 2026-12-08 by the
  ruling: a floored coefficient with an esd carries the bound too, and still reads `at_zero`.
- The moment and aperture cases. WP-2060 and WP-1955 own them.

## Tasks

- [x] Coverage probe, registered before it runs: a synthetic family with known size near the
      instrument's resolution, and one with known strain near 0, at N ≥ 200 Poisson replicates per
      cell. Compare the delta-method interval, the profile interval on the coefficient mapped to
      size, and the one-sided bound from the χ̄² cut. Run each on a correct model and on one with
      the instrument width misstated by 30 %, as WP-2060's width cell did. — *2026-12-08, table in
      that day's entry.*
- [x] Measure on real data: SRM 660c and 11-BM NAC with size and strain freed, printing each
      derived size, its esd and the profile interval. — *2026-12-08, same entry.*
- [x] Choose the rule by its kind (DESIGN.md § Rules 1 and 4) from the probe. The maintainer
      approves any new default and the reader-output change. — *2026-12-08: the brief is in that
      day's entry. Ruled the same day: option (d), no refits (second 2026-12-08 entry).*
- [x] Implement the chosen rule in `microstructure.py`. Where the width coefficient
      c < 1.645 σ_c, a size prints as size ≥ Kλ/(c + 1.645 σ_c) and a strain as its matching
      upper bound, in place of value ± esd. The value and esd stay in their fields. No refit.
      — *2026-12-08 (third): `MicrostructureTerm.lower`/`.upper`, `BOUND_QUANTILE`.*
- [x] `help.py`, the manual's microstructure page, the skill's reference row, an `_audit` row for
      any threshold, and the reader-output diff (`python -m tests.reader_output`). — *2026-12-08
      (third); the standard fit's printout is unchanged, so the diff is the WP's own fits.*

## Acceptance

On the coverage family, the reported interval covers at the nominal level within its binomial
band on the correct model, and the misspecified cell's coverage is stated beside it. A size whose
coefficient interval reaches 0 prints as a lower bound.

```sh
.venv/bin/python -m pytest tests/test_microstructure.py
.venv/bin/python -m ruff check src tests examples
```

## References

- Langford, J. I. & Wilson, A. J. C. (1978). *J. Appl. Cryst.* 11, 102-113 (the Scherrer constant
  per width measure; 0.90 for the FWHM as a first approximation, size as the cube root of the
  crystallite volume).
- Self, S. G. & Liang, K.-Y. (1987). *J. Am. Statist. Assoc.* 82, 605-610.
- Stram, D. O. & Lee, J. W. (1994). *Biometrics* 50, 1171-1177.
- WP-2060 (the profile interval's coverage table and its width caution).

## Handover log

- **2026-12-09 (second)** — Yue asked why SRM 660c reads so large: "That doesn't seem right."
  It is not 660c's size. NIST's certificate (29 October 2015, p. 1, an information value)
  gives a volume-weighted domain size of about 0.8 µm and no strain. Variant B below fits the
  instrument to this LaB₆ pattern with no size term, so X takes the LaB₆'s own broadening.
  The size freed after it measures what is left, which is nothing: ≥ 42352 Å.
  *Measured* (darwin arm64, `[dev]`, this branch, `nist_srm660c_100a.cif`): with the size held
  at 0.8 µm while the instrument is calibrated, X falls from 0.0280° to 0.0183°, Rwp goes from
  8.692 % to 8.682 %, and the size freed afterwards reads 8110(920) Å. That last number returns
  the value that was put in, so it checks the arithmetic and is no measurement of 660c. The fit
  cannot tell the two splits apart, because X and `lor_size` have one shape in angle.
  *Changed:* the Theory page gains this case beside the calibration caveat. The calibration
  guide said 660c has no broadening of its own, which the certificate contradicts; it now
  gives the size and what it costs a sample (1/L_read = 1/L − 1/0.8 µm: 4 % at 300 Å, 14 %
  at 1000 Å). Whether a calibration preset should hold the standard's certified size is
  WP-2358's choice 3, which assumed that the SRM 660 series has none.
- **2026-12-09** — PR #2114 merged with main, and the WP closes. The one conflict was two
  paragraphs added at the same place in `docs/contracts/schema.md`; both stay. Every task is
  done. The Gaussian pair's bound has not been probed for coverage, as the entry below says.

- **2026-12-08 (third)** — (PR #2114) the ruling is built. A size or strain whose width the data
  cannot tell from zero now prints as a one-sided bound in place of value ± esd. On SRM 660c with
  the sample widths freed over the instrument fit, LaB6's size read `0(1600000000) Å` and now
  reads `≥ 42352 Å`. The bound is read off the esd, so a fit costs exactly what it did: a test
  counts the solves and forward evaluations with the rule on and off and finds them equal. A
  well-measured width prints exactly as before, and the standard fit `tests.reader_output` runs
  is unchanged, since it frees no sample width. Nothing a caller already reads moved except the
  Gaussian/Lorentzian agreement ratio, which is now `None` beside a bound.
  - *Done.* `MicrostructureTerm.lower` (a size's bound, Å) and `.upper` (a strain's), `None` where
    no bound applies; `model.microstructure.BOUND_QUANTILE` = Φ⁻¹(`PARAMETER_INTERVAL_LEVEL`)
    = 1.6449, used as the cut and as the limit. The Gaussian pair is tested and bounded on the
    stored variance, the bound's FWHM being √(v + zσ_v). A floored coefficient keeps `at_zero`
    and gains the bound at c = 0 where it has an esd; with no esd it reads as before. The
    display prints `≥`/`≤` and the bound (`_display.microstructure_sections`). Manual: theory
    § A width the data cannot tell from zero (eq `ms-width-bound`, Self & Liang 1987), derived.md
    rows and a section, schema contract note (0.63), help text, the skill's judging row, the
    feature map. Audit: `BOUND_QUANTILE` tier 2 (it inherits the 95 % level), and
    `RefinementResult.microstructure` moved from `OTHER_RECORD_FIELDS` to an action row, tier 3,
    ambiguity 1, approved 2026-12-08 by the maintainer's ruling.
  - *Measured* (macOS arm64, `[dev]`, this branch merged with `origin/main` at e71629648). Printout
    before and after, same fits (`~/.cache/ghostshift/rietx/wp-2232/impl/reader_diff.txt`):

    | fit | term | before | after |
    |---|---|---|---|
    | synthetic LaB6, no size broadening (the new test's fixture) | lor_size | 190000(160000) Å | ≥ 81689 Å |
    | SRM 660c, widths freed over the instrument fit | lor_size | 0(1600000000) Å | ≥ 42352 Å |
    | same | lor_strain | `at_zero` | ≤ 2.26e-05, `at_zero` |
    | NAC, same, NAC phase | lor_size | `at_zero` | ≥ 141884 Å, `at_zero` |
    | NAC, same, CaF2 | lor_size | 10400(6300) Å | ≥ 5187 Å |

    The esd bound is looser than the first entry's profile bound wherever both exist (SRM 660c
    size ≥ 4.2 µm against ≥ 12.9 µm; strain ≤ 2.3e-5 against ≤ 6.1e-6). NAC's CaF2 size, at
    c/σ_c = 1.64, reads as a bound where the profile excluded no broadening (0.75-13.9 µm). Fast
    selection and added-test costs: see the PR body (one run, this machine).
  - *Settled* (blind decision check agreed on A-D, and differed on E, whose pick was adopted):
    A, the field names `lower`/`upper` on `MicrostructureTerm`: rietx's interval-end convention
    (`ParameterInterval.lower/.upper`) and the head word of the literature's "lower/upper
    confidence bound"; `bound` and `limit` already mean a box limit here. B, the Gaussian pair on
    the stored variance: that is the refined column, and a FWHM esd diverges at v = 0. C, the level
    reused from `PARAMETER_INTERVAL_LEVEL` (the `FORM_TEST_LEVEL` precedent), so one 95 % is spelled
    once. D, a floored coefficient read at c = 0, so the driver cannot change the reading. E, the
    agreement ratio `None` beside a bound, as beside `at_zero` (checker's pick; the tree first left
    it).
  - *Generality* (judge's verdicts, abridged to their headlines; the author's answer follows each).
    `BOUND_QUANTILE`: "**weak.** … Tier 1 contradicts the rule's inheritance clause: the parent
    constant is tier 2 … Evidence that would change the verdict: retier to 2, on the inherited level
    plus the Self & Liang citation, with the maintainer's 2026-12-08 approval carried by an action
    row." *Answer:* retiered to 2, and the action row added. The bound rule: "**weak.** … the table
    … keeps `RefinementResult.microstructure` in `OTHER_RECORD_FIELDS`, which is the claim that this
    field reports no automatic action … move [it] to an action row … tier 3, ambiguity 1, with
    grounds naming option (d), approved "2026-12-08", maintainer. Its evidence should state the
    0.910 size coverage, the NAC B CaF2 case and the unprobed Gaussian pair." *Answer:* done as
    written. The judge also noted the dissent: no diffraction program prints a bound, and 3σ is
    rietx's own other significance convention; both are in the row's evidence or here.
  - *Review.* `/code-review high --fix` found five: three applied (a floored row bounded at c = 0,
    the schema note, 1.645 and 2.71 as manual substitutions), two declined: the agreement ratio
    (later adopted from the decision check) and a seed-pinned value check in the end-to-end test,
    kept because it covers the unfloored case the rule exists for.
  - *Not generalised.* The Gaussian pair's bound is unprobed (coverage unknown). The probe's size
    coverage, 0.910, sits under its band; the maintainer ruled knowing it.
  - *Gotchas.* `from rietx import refine` is the function; the module for a monkeypatch is
    `importlib.import_module("rietx.refine")`. Build a test pattern before patching
    `CompiledModel.evaluate`, or its evaluation is counted.

  Next: the maintainer's merge of PR #2114. Then close the WP (its tasks are ticked), or probe the
  Gaussian pair's coverage first if he wants it measured.

- **2026-12-08 (second)** — the maintainer ruled the brief: option (d). His words on the
  options: "The one thing we don't want to do is spend more time in a fit on this." So
  options (b) and (c), whose bound comes from a pinned refit and a profile scan, are out.
  Then, on the decision list: "Accept both". Recorded by the rulings PR (ghostshift runner);
  another runner builds it, so no code changed here.

  *The rule to build.* Where the width coefficient c < 1.645 σ_c, print a one-sided bound read
  off the esd alone, in place of value ± esd: size ≥ Kλ/(c + 1.645 σ_c), with K = 0.9, and
  strain ≤ (π/360)·(c + 1.645 σ_c). The value and its esd stay in their fields, and the bound
  rides beside them. No refit runs. Measured coverage on the registered probe (first
  2026-12-08 entry): 95.0 % for the strain and 91.0 % for the size, against a target of 95 %
  and a binomial band of 92-98 %. So the size bound sits just under the band. With the
  instrument's width 30 % too large, every rule misses, and (d) reads the floored coefficient
  as a bound.

  Next: task 4, then task 5 (help, the manual's microstructure page, the skill's row, an
  `_audit` row for the 1.645 one-sided cut, and the reader-output diff).

- **2026-12-08** — (PR #2094) the probe and the real-data measurement ran, and the rule now waits
  on the maintainer. On a correct model, today's value ± esd already covers the truth about as often
  as it claims (94 % for a size, 97.5 % for a strain). The defect is its shape. In a third of
  replicates the ± reaches negative sizes, and it never shows that the upper end is open. On
  SRM 660c, with sample widths freed over the instrument fit, today's output reads LaB6's size as
  1.07 mm ± 163 mm, where the data say only "at least 15 µm". The registered bound rule covers at
  the nominal level on both cells (0.950 size, 0.945 strain). A cheaper bound read off the esd
  alone covers only 0.910 on the size, below the band. With the instrument's width set 30 % too
  large, every rule misses in every replicate, the bound included. No code changed: task 3 is
  the maintainer's, and the brief below is written for him.
  - *Measured, probe* (macOS arm64, `[dev]`, `d333e88d9` plus this branch's docs commits; the
    registration below; machine load ~95 on 10 cores, so times are upper ends). N = 200 a cell,
    all 800 fits `converged`, no errors, a plot per fit. Coverage at 95 %, binomial band
    0.920-0.980:

    | cell | delta (± 1.96 esd) | profile as shipped | (c) bound rule | (d) esd-only bound, unregistered | reads as a bound under (c) |
    |---|---|---|---|---|---|
    | size, correct | 0.940 | 0.980 | **0.950** | 0.910 | 59 of 200 |
    | strain, correct | 0.975 | 0.965 | **0.945** | 0.950 | 62 of 200 |
    | size, instrument 30 % wide | 0.000 | 0.000 | 0.000 | 1.000 | 200 of 200 |
    | strain, instrument 30 % wide | 0.000 | 0.000 | 0.000 | 1.000 | 200 of 200 |

    (d) was added after the registration and is labelled so: where c < 1.645 σ_c, report
    c ≤ c + 1.645 σ_c, with no refits. The size truth is L = 7.94 µm (the registration's 7.99 was
    a rounding slip); the strain truth is Δd/d = 2.18e-5. In the correct cells the delta interval's
    lower end is ≤ 0 in 73 (size) and 86 (strain) of 200 replicates, and the 95 % profile reaches
    c = 0 in 80 and 86. Five size replicates the bound rule reads as bounds, today's print beside
    the bound: 167 ± 1680 µm (≥ 9.1 µm), 18.7 ± 21.4 µm (≥ 7.0), 14.0 ± 11.8 µm (≥ 5.9),
    11.9 ± 8.4 µm (≥ 5.4), 10.8 ± 7.0 µm (≥ 5.1). Under (c) every replicate whose coefficient
    reads as a bound had c ≤ 1.77 σ_c; none above. The fitted size coefficient lies above its
    truth in 114 of 200 replicates. In the misspecified cells the coefficient sits on its floor
    in every replicate, so today's print is `at_zero` and the bound reads size ≥ 164 µm (median;
    truth 7.94 µm) and strain ≤ 1.15e-6 (truth 2.18e-5). The Wald interval on the coefficient
    covers there only because the marginal esd at the floor is wide. Cost: a fit took a median
    0.31 s; both profiles took a median 11 s and 50 refits on the correct cells, and one
    one-sided profile 3.2 s and 12 refits on the floored rows.
  - *Measured, real data* (same venv and platform). Two variants from each shipped example's
    answer (`examples/srm660c_lab.py`'s protocol, `examples/nac_11bm.py`'s Rietveld fit), each
    freeing `lor_size` and `lor_strain` per phase. A: instrument X = Y = 0, U V W freed, so the
    sample pair carries the whole Lorentzian width. B: the instrument held where the example's
    fit left it, the pair freed on top. Readings below are today's value ± esd, then the 95 %
    profile interval mapped through the conversion.

    | data, variant, phase | term | c / σ_c | today | profile 95 % | data exclude 0 at 2.71? |
    |---|---|---|---|---|---|
    | SRM 660c A, LaB6 | size | 14.8 | 0.284 ± 0.019 µm | 0.238-0.385 µm | yes |
    | SRM 660c A, LaB6 | strain | 5.8 | 1.32e-4 ± 0.23e-4 | 0.75e-4-2.22e-4 | yes |
    | SRM 660c B, LaB6 | size | 0.007 | 1.07 mm ± 163 mm | ≥ 12.9 µm (≥ 15.2 µm one-sided) | no |
    | SRM 660c B, LaB6 | strain | 0 (floor) | `at_zero` | ≤ 6.1e-6 | no |
    | NAC A, NAC | size | 14.3 | 1.08 ± 0.08 µm | 0.95-1.25 µm | yes |
    | NAC A, NAC | strain | 4.1 | 4.6e-5 ± 1.1e-5 | 2.4e-5-6.9e-5 | yes |
    | NAC A, CaF2 | size | 3.7 | 0.46 ± 0.13 µm | 0.40-0.95 µm | yes |
    | NAC A, CaF2 | strain | 0 (floor) | `at_zero` | ≤ 1.6e-4 | no |
    | NAC B, NAC | size | 0 (floor) | `at_zero` | ≥ 56 µm | no |
    | NAC B, NAC | strain | 0 (floor) | `at_zero` | ≤ 3.2e-6 | no |
    | NAC B, CaF2 | size | 1.6 | 1.04 ± 0.63 µm | 0.75-13.9 µm | yes |
    | NAC B, CaF2 | strain | 0 (floor) | `at_zero` | ≤ 1.3e-4 | no |

    Rwp and GoF: SRM 660c 0.0869 and 1.88 in all three fits; NAC 0.0933 and 3.54 (example),
    0.0886 and 3.36 (A and B). A profile walk took 4-46 s and 10-54 refits. NAC B's CaF2 size is
    the asymmetric case: the esd test would call it a bound (c/σ_c = 1.64), while the profile
    excludes no broadening and gives 0.75-13.9 µm, against today's 1.04 ± 0.63 µm.
  - *Gotchas.* On SRM 660c variant A both profile walks found a χ² below the fit's
    (`fit_is_minimum = False`): one stage from X = Y = 0 stopped short of the minimum. That
    variant is an exact reparameterisation of the instrument's X and Y, so Rwp cannot move;
    only its esds and intervals are affected. `plot_result` leaves its figure open, and a loop of
    200 fits warned of 20 open figures; the probe closes them. Probe, real-data scripts, logs and
    plots: maintainer-local `~/.cache/ghostshift/rietx/wp-2232/` (`probe/analyse.py` prints the
    table; `real/table.py` the second). The Gaussian pair (`gauss_size`, `gauss_strain`) was not
    probed; a variance coefficient's bound maps through √v and is untested.
  - *Decision for the maintainer: how a near-zero size or strain prints.*
    1. **The decision.** When the data cannot tell a sample width from zero, should rietx keep
       printing value ± esd, print a one-sided bound found by refits, or print the number and
       flag it? It comes to you on three triggers: it changes what every fit that frees a
       sample width prints, it fires on a threshold over the fit (the 2026-11-16 trigger), and
       this WP names you as approver.
    2. **Why it matters.** rietx refines each sample width as a coefficient c, the width in
       degrees that a size or a strain adds to each peak. After the fit it converts c to a size,
       L = Kλ/c with K = 0.9 (a FWHM Scherrer constant), and to a strain, Δd/d = (π/360)·c. The
       esd comes from the slope of that conversion at the fitted c. That is accurate when c sits
       many esds above zero. Within about two esds of zero, a size is one over a small noisy
       number. It then swings by orders of magnitude between replicates, and its esd exceeds the
       value. A user sees "LaB6 size 1.07 mm ± 163 mm" on SRM 660c, where the data say "at least
       15 µm, no upper limit". An agent can read 167 µm from a specimen of 7.9 µm as a
       measurement. Coverage is not the defect: today's ± covers the truth at about 95 %. The
       defect is a symmetric range for a quantity whose upper end is open. It reaches every
       well-crystallised specimen with widths freed: in this family, 30 % of fits whose truth
       lay two esds above zero. Importance: moderate.
    3. **Aim.** That a number quoted from a fit means what it says, for users who refine size
       and strain on well-crystallised samples and for agents reading result fields. This is
       Rule 4's output test: an unmeasurable value is absent, never a default that reads as an
       answer.
    4. **Options.**
       - (a) *Do nothing.* Free. A coefficient on its floor reads `at_zero`; any other prints
         value ± esd, including 1.07 mm ± 163 mm.
       - (b) *A bound in place of the ± where the data cannot exclude zero* (the registered rule).
         Refit with c pinned at 0. Where χ² rises by less than 2.71·χ²_red·f² (the χ̄² cut of
         Self & Liang 1987; f is the esd inflation), print size ≥ L_min or strain ≤ ε_max from
         the one-sided profile end, and no esd. Otherwise print value ± esd as now. The record
         keeps value and esd in their fields and adds the bound. Measured coverage 0.950 (size)
         and 0.945 (strain), inside the band. Cost: one pinned refit per freed width, plus about
         12 refits when it fires (3 s on the probe's 0.3 s fits; 4-10 s on SRM 660c and NAC). It also replaces
         `at_zero` on a floored coefficient with a number, such as "size ≥ 56 µm" for NAC above
         its instrument fit. Reversible: a print change and one field.
       - (c) *The same bound as a field, printed beside value ± esd.* Same cost and coverage. It
         follows your 2026-11-16 guidance ("expect a field, and the caller decides"). It keeps
         the 163 mm esd on screen beside the bound.
       - (d) *A bound from the esd alone, no refits.* Where c < 1.645 σ_c, print the bound
         c + 1.645 σ_c. Free. Coverage 0.950 (strain) but 0.910 (size), below the band, because
         the profile in size is not symmetric. It fails this WP's acceptance.
       - (e) *Flag and point.* Keep value ± esd, mark the term when c < 1.645 σ_c, and point at
         `profile_interval` for the bound (what WP-2060 left widths with). Free. The misleading
         number still prints first.
       Dropped: Feldman-Cousins unified intervals (exact coverage, but a Monte Carlo per fit) and
       a Bayesian posterior (needs a prior on the size, which nobody holds).

       **Every option fails on a wrong instrument.** With the instrument's width set 30 % too
       large, the coefficient sat on its floor in 200 of 200 replicates. Today that prints
       `at_zero`, which claims no broadening at all. Under (b) it prints size ≥ 164 µm against a
       truth of 7.94 µm. The bound is the weaker of the two wrong claims, and it is still
       conditional on the instrument calibration, as the module docstring's Scherrer caveat
       already says.
    5. **Practice.** No diffraction program reports a bound near no broadening
       (`docs/practice.md` § What a refined parameter is, checked from source and manuals):
       GSAS-II reads the esd off its refined size, TOPAS propagates through the full covariance,
       FullProf's size table carries no esd, and BGMN prints an esd without saying how. TOPAS
       caps `CS_L` at 10 000 nm, so a near-zero width there reads as the cap. Outside
       diffraction the practice is settled: a quantity near a boundary is quoted as a one-sided
       limit (particle physics' upper limits, Feldman & Cousins 1998), and a variance at zero is
       tested with the χ̄² mixture (Self & Liang 1987; Stram & Lee 1994). That is recall, apart
       from the two papers the profile interval already cites. rietx's own `profile_interval`
       already gives this bound on request (WP-1929, WP-2060). So (b) departs from diffraction
       practice and follows statistics.
    6. **Recommendation.** (b), a lean. The crux is whether the printed reading should be one
       the data support or one users of other programs expect. Accuracy decides it: (b) prints
       a statement that covers at 95 % and removes "1.07 mm ± 163 mm". (e) is free but leaves
       that number as the first thing read, and (d) under-covers. (c) loses to (b) on your
       2026-11-21 ruling that too much information is as bad as too little: the bound and the
       163 mm esd would print together. The cost is a pinned refit per freed width on every
       fit. It flips to (e) if that cost is too high on your real fits: four widths a phase on a
       two-phase fit is eight extra refits, plus about twelve for each width that reads as a
       bound. It would also flip if you read "≥ 164 µm" on a miscalibrated instrument as worse
       than today's `at_zero`.
  - *Next.* (1) The maintainer picks an option. (2) Under (b) or (c): implement in
    `microstructure.py` (the test refit needs the `Refinement`, so the bound is computed in
    `refine.py` beside `attach_stationary_intervals` and handed to `microstructure_table`), add
    an `_audit` row for the 2.71 cut (literature tier), probe the Gaussian pair, then tasks 4-5.
    Under (e): one field and a suggestion row. Under (a): close as no-go with this table.
- **2026-12-08 (registration)** — the coverage probe, registered before its first replicate
  ran. Premises checked against `d333e88d9`: `_reading` still returns value ± one-parameter esd
  above the floor (now `microstructure.py:91-108`), no surface reads a near-zero width as a
  bound, and `profile_interval` is at `refine.py:5294`, `parameter_interval.py:403`.
  - *Family.* LaB6 (`tests.test_schemas.make_lab6`), Cu Kα1 1.5406 Å, Debye-Scherrer,
    15-90° 2θ at 0.01°, scale 2e-4, Chebyshev background (60, −8, 2), Poisson counts. Instrument
    U = V = X = 0, W = 4e-3 deg² (Gaussian FWHM 0.063°), Y = 0.02°. Two cells of truth, each
    one coefficient alone: `lor_size` = 1.0e-3° (L = 7.99 µm, about 2 esd above the floor in a
    pilot) and `lor_strain` = 2.5e-3° (Δd/d = 2.2e-5, about 2 esd). The fit frees scale,
    background and that one coefficient (seed 1e-3); the cell is held at truth.
  - *Models.* Correct: the fit's instrument is the truth's. Misspecified: the fit's instrument
    FWHM is 30 % too large (W × 1.69, Y × 1.3), so the sample term must give width back.
  - *Replicates.* N = 200 per cell, seeds 1000-1199 (size) and 2000-2199 (strain), the same
    patterns under both models. Four cells.
  - *Rules compared, all at 95 %.* (a) Delta: value ± 1.96 × the reported esd, as
    `MicrostructureTerm` gives it; a row reading `at_zero` has no interval and counts as a
    miss, reported beside the count. (b) Profile: `Refinement.profile_interval` as shipped
    (two-sided at Δχ² 3.84·χ²_red·f², one-sided at 2.71 on a floored row), mapped to the size
    through L = Kλ/c. (c) Bound: where the data cannot exclude no broadening (a floored row, or
    the 90 % two-sided profile's lower side reaching 0, i.e. Δχ²(c = 0) < 2.71·χ²_red·f², the χ̄²
    cut of Self & Liang), report c ≤ the one-sided upper end (Δχ² 2.71), so a size ≥ Kλ/c_up and
    a strain ≤ its value there; elsewhere report (b).
  - *Read.* Coverage of the truth per rule and cell, with its 95 % binomial band
    (0.92-0.98 at N = 200), and the fraction of replicates where (c) reads as a bound. The
    acceptance cell is (c) on the correct model; the misspecified cells are stated beside it.
  - *Probe.* Maintainer-local, `~/.cache/ghostshift/rietx/wp-2232/probe/` (`family.py`
    sha256 `1f15b37f33ca…`, `run.py` `93d84d70d65b…`), a plot per replicate under `plots/`.
- **2026-11-21** — created from the maintainer's review of the width parametrisation
  (PR #1743). No open WP owns a derived size or strain near zero: WP-2060, now closed, left
  widths with the flag alone after its width coverage cell, and WP-2061 owns the hkl-dependent
  size shape, not its interval.
