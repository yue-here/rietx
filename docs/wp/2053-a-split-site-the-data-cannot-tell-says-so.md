# WP-2053 — a split site the data cannot tell from one elongated atom says so

Milestone: unscheduled · Status: 🔄 2026-12-22 — the on-demand test is on `main` (PR #2412); the opt-in refit comparison is settled as not built; one manual sentence and the history-node half remain
Track: What fires, and what stays silent
Depends on: 2052 soft (#1088's WP: the stage compile halved a collapsed split pair, which corrupted this WP's d = 0 arm; fixed within one call by PR #1307)
Priority: P3 2026-10-26 — a diagnostic that would say more than the fit does today, with nothing wrong in the numbers; its first task is the maintainer's ruling on the reporter's two questions

## Goal

When a site is a split pair closer than the pattern can resolve, or one atom with a strongly
prolate ADP on a special position, the result says that the data cannot choose between the
two descriptions, with the predicted Δχ² between them and the upper bound on a static split.
The model is never changed.

## Context

Issue #1010 (mustachefeeling, 2026-10-16; revised in its comment of 2026-10-21 after reading
the full texts).

**The silence.** Between two images of one site rietx has two edges: below
`cif.TWIN_DISTANCE` = 0.02 Å the site is merged onto its special position (#765; every route
once WP-1991 lands), and at 0.20 Å or more with occupancies summing to at most 1 it is a split
site (the closest split in the MAGNDATA sweep, `cif.py:327`). In between nothing fires. One
atom on a special position with a strongly prolate U gets no comment either.

**Why a fixed distance cannot decide it.** A pair at ±d/2 and one atom whose U along d is
larger by d²/4 share first and second moments (Bachmann & Schulz 1984). Per reflection of
spacing D along d the site's amplitude ratio differs from 1 by cos x − exp(−x²/2) ≈ −x⁴/12,
x = πd/D (checked in triage). In intensity, d = 0.1 Å gives −2.9 % at D = 0.5 Å and −0.17 %
at D = 1 Å; d = 0.2 Å gives −54 % and −2.9 %. The split's derivative is zero at d = 0 (the
structure factor is even in d), so the (d², U∥) information matrix is singular there and the
Hamilton F test and ΔBIC do not apply.

**The reporter's probe** (main at 05ac4bac, not re-run in triage; no script posted): Pnma
toy, CW neutron 1.5 Å, d_min 0.78 Å, white Poisson noise, three seeds. The two models became
distinguishable at about 0.4·d_min (Δχ² +7.7 to +33.7 at d = 0.30 Å; −6.6 to +2.7 at 0.20 Å).
Inside the split model d/σ(d) is not an identifiability test: an unsplit site returned
d = 0.045 ± 0.015 Å. Two of three seeds at d = 0 were hit by #1088.

**What the literature adds** (from the issue comment; the reporter read the full texts):
two minima invisible to the covariance (Kwei et al. 1993, BaTiO₃), so a profile over d or
several starts; the models are not nested, so Williams-Kloot λ (Prince & Spiegelman, ITC C
8.4) beside a parametric bootstrap; "indistinguishable with Bragg data" as a second verdict
(Keen & Goodwin 2015; Shoemaker et al. 2010); ordinary ADPs never show the absence of
disorder (Senn et al. 2016); report both models and choose neither.

**Already the tree's state.** No occupancy taper in `Refinement`: `gui/symmetry.py::_collisions`
declines TOPAS's `occ_merge`. A solved structure should reach `Refinement` with every atom on
its exact Wyckoff position (for WP-1515's solver).

**Seams.** `solve/cost.py`'s structure-factor quadratic form (`chi2`, `chi2_batch`,
`from_model`) may give the predicted Δχ² for one extra structure-factor evaluation per
candidate site; untested. `optimize.statistics` holds the existing Hamilton test.

**Tier.** The statistic is arithmetic (physics). The verdict bands are new judgement, measured
on one synthetic family: they enter `rietx._audit` at tier 3 naming that family, never at
`unaudited` (CI's `tests/audit_delta.py` fails a new name there; the issue comment proposes
`unaudited`, which the tree refuses). A report finding is of the kind "report the number with
its meaning" (DESIGN § Rules, 1).

**Practice.** None of TOPAS, GSAS-II or FullProf offers a split-versus-ADP report, as recalled
in triage (not checked). FullProf and TOPAS v6 have no built-in anharmonic ADPs (checked by
the reporter); Jana2020 has Gram-Charlier terms to sixth order (Petříček et al. 2023). Add the
row to `docs/practice.md` once checked.

**Between calls** (folded from WP-2052's Inherited entry of 2026-11-01, still true at
2026-12-20). A fit keeps each site's orbit split from start to answer, so the d = 0 arm runs.
Between calls the split is decided afresh from the stored coordinates, so a collapsed split
pair is halved again at the next call: a second `run_stage`, the next pattern of a series,
`replay`, `predict()` on a new grid, `suggest()`'s probe and the CIF writer's
`_multiplicities`. `SITE_MULTIPLICITY_KEPT` says so at the end of every call. The fix is to
keep the answer's split on the `Refinement` until an edit or a checkout, and to record it on
the history node for `replay`. The node half is a stored-format change, so it is the
maintainer's, and the 2026-11-17 ruling did not cover it. The split-site test reads the
fit's own split (`orbit_split_of(refinement._model)`), so it is not affected.

## Non-goals

- Anharmonic (Gram-Charlier) ADPs.
- Choosing or changing the model.
- An occupancy taper (`occ_merge`, FOX's DOC) in `Refinement`.
- The sub-0.02 Å merge (WP-1991) and the stage-compile multiplicity (#1088's WP).

## Tasks

- [x] The ruling: whether the diagnostic exists and where it lives (report finding at the
  answer, validation on request, or nothing), and whether the opt-in two-model comparison
  is wanted. Record it as `Decided YYYY-MM-DD: …`.
  Decided 2026-11-17: on demand, with no verdict band (handover log).
- [x] Reproduce the reporter's probe as a committed script, with a positive arm (split) and a
  negative arm (single atom), after #1088's fix. `tests/split_site_probe.py`.
- [x] The diagnostic as ruled: predicted Δχ² against the moment-matched alternative at the
  current profile, the verdict word, and the 2√(U∥ − U⊥) bound; its audit row at tier 3.
  `Refinement.split_site_tests` → `rietx.report.SplitSiteTest` (`report/split_site.py`).
  The 2026-11-17 ruling drops the verdict word, and with it the audit row: the verb adds no
  diagnostic code, default, action field or walked constant (generality-review at handover).
- [ ] ~~If ruled in: the opt-in comparison (two fits, a profile over d, a parametric bootstrap
  with a positive arm, Williams-Kloot λ, bond-valence sums, the alternatives named).~~
  **Not built**, settled by Claude 2026-12-22 (handover log). A named case that the test and an
  ordinary refit cannot answer reopens it.
- [ ] One sentence in `docs/docs/reference/comparison.md`, beside "To compare them by a refit,
  fit `SplitSiteTest.alternative` yourself": repeat that refit from several separations,
  because the two descriptions can each hold a stable minimum at nearly equal χ² (Kwei et al.
  1993, BaTiO₃) and a prediction from one linearised step cannot see the second.
- [x] Tests: both arms, plus a site outside the zone that stays silent.
  `tests/test_split_site_tests.py`.
- [x] Skill: the reference row for the new code. `references/surprises.md` §8.31 (judging.md
  had 59 B of budget left).

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_split_site_tests.py -q
.venv/bin/python -m pytest tests/test_audit_table.py -q
.venv/bin/python -m ruff check src tests examples
```

## References

- Bachmann, R. & Schulz, H. (1984). *Acta Cryst.* A40, 668-675.
- Hamilton, W. C. (1965). *Acta Cryst.* 18, 502-510.
- Kwei, G. H. et al. (1993). *J. Phys. Chem.* 97, 2368-2377.
- Prince, E. & Spiegelman, C. H. (2006). *ITC* Vol. C, ch. 8.4.
- Keen, D. A. & Goodwin, A. L. (2015). *Nature* 521, 303-309.
- Senn, M. S. et al. (2016). *Phys. Rev. Lett.* 116, 207602.
- Shoemaker, D. P. et al. (2010). *Phys. Rev. B* 81, 144113.
- Kuhs, W. F. (1992). *Acta Cryst.* A48, 80-98.
- Favre-Nicolin, V. & Černý, R. (2002). *J. Appl. Cryst.* 35, 734-743.
- The full list is in issue #1010 and its comment.

## Handover log

- **2026-12-22** — The two-fit comparison of a split site will not be built as a verb. A caller
  who wants it already has the pieces: `SplitSiteTest.alternative` is the other description
  ready to fit, and `Refinement.profile_interval` profiles a coordinate. What they lack is a
  warning to start that refit from several separations, and that becomes one manual sentence.
  This entry is a decision-funnel pass (PR #2468, ghostshift runner, docs only); no code changed.
  - **Settled by Claude under DESIGN-RULES Rule 5 *Direction*** ("nothing is built before a case
    needs it"): task 4 is struck. No user or dataset has asked for the verb. It rests also on
    the 2026-11-17 ruling's shape, a test on demand whose numbers the caller reads, though
    that ruling left this task open by name. A blind `decision-check` agent picked no verb plus
    the one sentence. The runner's own pick was no verb and no sentence, and the checker's was
    adopted, since the second minimum is a sourced trap that the prediction cannot see.
    Alternatives: build the six-part verb; keep the task waiting. That Yue had to rule it was
    this file's label and no written trigger: not building it adds no public name and moves no
    default or stored format.
  - *Limit of the evidence.* The prediction agreed with the refit to within 1.5 in χ² on 48 rows
    of one synthetic family. No measured pattern has tested it.
  - *Still the maintainer's.* Keeping a split on the history node (§ Context) is a stored-format
    change.
  *Next.* The manual sentence. The history-node question then needs its own home, and this WP
  and issue #1010 can close.

- **2026-12-21** — The split-site test is on `main`. PR #2412 merged at 00:43 UTC as
  `514b7aaf0`, with the name Yue kept on 12-20, so a caller can now run it from a released
  tree. This entry records the merge and changes nothing else (ghostshift runner, close-only
  PR #2448). The WP stays in flight: task 4, the opt-in two-fit comparison, waits on a
  ruling, and so does the history-node half of § Context. Issue #1010 stays open with the WP,
  since this file does not say the merge closes it.
  *Next.* Yue rules task 4 in or out. Out closes the WP and its issue; in makes task 4 the
  build.

- **2026-12-20** — A refinement can now be asked, after a fit, whether the pattern can tell
  each disordered site from the other way of describing it: a pair of half atoms, or one atom
  with a stretched displacement ellipsoid. The answer is the χ² a refit of the other
  description would reach, predicted in seconds without refitting, with the largest split the
  ellipsoid allows beside it. It never says which description is right, as ruled on 11-17.
  On the reporter's toy the two were told apart at 0.30 Å and not at 0.20 Å, and the
  prediction matched each real refit to within 1.5 in χ². One question waits on Yue: the
  method's name (below). Ghostshift runner, PR #2412, left in draft until he answers.

  *Done.* `Refinement.split_site_tests(data, *, sites=None)` → list of
  `rietx.report.SplitSiteTest` (`report/split_site.py`, `report/schemas.py`). A site held as a
  split pair (two or more own images closer than d_min, at most one atom between them) is
  compared with one anisotropic atom carrying the cluster's second moment; an anisotropic atom
  whose major axis its site symmetry reverses is compared with isotropic halves at ±d/2,
  d = 2√(U∥ − U⊥). Δχ² = bounded one-step min of the alternative minus the same for the fit
  (theory/intensities.md eq `int-split-delta`). Refused before any work: no fit, a non-Rietveld
  fit, a Pawley phase, a structure edited since the fit. Manual: comparison.md § A split site
  against one elongated atom, theory/intensities.md § A split site or one elongated atom
  (Bachmann & Schulz 1984, Senn et al. 2016 added to the bib). Skill: surprises.md §8.31
  (judging.md had 59 B of budget). Probe columns "from M1"/"from M0a" print the prediction.
  Tests: `tests/test_split_site_tests.py`, 14 (both arms, close pairs at d = 0 and 0.1 Å,
  silent sites and the `sites=` warning, the refusals, the moment match in a hexagonal
  cluster of three, a β = 105° pair and an elongated atom, the occupancy gate, an atom on −1).

  *Measured* (Windows 11, `[dev]`, Python 3.12). Probe, noise-free and seeds 0-2: split arm
  at 0.30 Å refit Δχ² +24.4/+32.1/+14.3/+25.4, predicted +23.3/+30.7/+13.1/+24.2; at 0.20 Å
  every |Δχ²| < 2.5. Single arm at 0.30 Å refit −14.1/−10.8/−21.1/−13.9, predicted from the
  elongated fit +14.5/+11.2/+21.7/+14.0 (sign: positive favours what the model holds). The
  fit's own step and the bounds changed no row by more than 0.1. Moment match: quadrupling d
  multiplies the largest pattern difference by 205-240 for a pair (fourth order) and 61 for
  three thirds about a 3-fold axis (a third moment no harmonic atom carries). Fast suite: see
  the PR body.

  *Review.* /code-review high --fix: fixed the Pawley refusal, ties on the site, held paths;
  the stepped baseline, bounded step and occupancy gate followed. Decision check (blind):
  calls 2-6 agree with the picks below; call 1 (the name) is routed to Yue, adopted.
  Generality review: items 1-6 `weak`, 7 `holds`. Answered: the structure-changed fallback
  now raises; docs state the d_min argument, the −1 case and the uniaxial limit; the skill
  row names `lambda_` and `bound`; the probe's U⊥ matches. Declined: a `d_min=` override and
  a count of skipped sites (built before a case needs them); a gate on how prolate an atom
  is (the 11-17 ruling forbids a band); `SplitSiteTest` in `RECORD_SCHEMAS` (it reports no
  action). Occupancy slack is the reader's `cif.OCCUPANCY_TOLERANCE` (0.01) by convention,
  judged `weak` for refined occupancies; a freed pair past 0.505 each gets no row, and a
  `sites=` call says why.

  *Settled by Claude* (decision-check agreed): the pairing (isotropic halves; free
  anisotropic halves absorb the signal, measured), the bounded two-sided step (refit
  contradicts "predicted"; an unstepped alternative overstates 5-10×), the occupancy
  slack, the skill row's file, and no verdict word or audit row (the ruling dropped the
  bands; no code, default, action field or walked constant is added).

  *Question for Yue.* The method's name. `Refinement.split_site_tests`, following
  `distortion_block_tests` (rows, no verdict); `check_` is taken by verbs that warn. "Split
  site" is the field's term, but the test has no standard name, and the API-naming
  delegation covers only the series names. Lean: keep `split_site_tests`. *Answered.*

  *Ruled by Yue 2026-12-20:* keep `Refinement.split_site_tests`, the name following its
  sibling `distortion_block_tests` ("go", answering "keep `Refinement.split_site_tests`, or
  give another"). Nothing is renamed; PR #2412 is marked ready.

  *Next.* Review and merge PR #2412. Task 4 (the opt-in refit comparison) and the history-node half
  of the Context stay unruled; the WP closes when Yue rules task 4 out or in.

- **2026-11-17** — Ruled by Yue 2026-11-17: the split-site test runs on demand only, with
  no verdict band. Nothing fires at the answer. The test reports the predicted Δχ² and the
  2√(U∥ − U⊥) bound, and the caller reads them. Ground: Yue's earlier rule for a diagnostic
  of this kind, "a field, and the caller decides". Recorded from Part B item 44 of the
  2026-11-17 decisions batch (Ghostshift runner, no code changed). Task 1 is ticked. Task 3
  now reads without its verdict word. Two questions were not part of this ruling: the
  opt-in two-model comparison (task 4), and the stored-format half of keeping a split on
  the history node (Context). Next: task 2, the reporter's probe as a committed script.

- **2026-10-26** — created, from the 2026-10-26 issue triage (issue #1010). Checked against
  the tree at c0e32ab29: nothing fires between `TWIN_DISTANCE` (0.02 Å) and the 0.20 Å split
  edge, there are no anharmonic ADPs, `occ_merge` is already declined, and the fourth-order
  formula and its intensity table check. No open WP owns it: WP-1991 owns the merge below
  0.02 Å, WP-1447 owns per-pattern thresholds with no split-site content, and WP-1468 treats
  split sites only for drawing. Next: the maintainer's ruling (first task).
