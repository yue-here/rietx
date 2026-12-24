# WP-2072 — The Le Bail and Pawley cell, validated against the SRM 660c certificate

Milestone: unscheduled · Status: 🔄 2026-12-19 — test and matrix rows landed (PR #2389); Sirota check open (paper not held)
Track: The fit has no reference
Depends on: 2010 (the feature registry and the `reference_kind` join, PR #1266); 2015 soft (the shipped presets pass the bar only once the declared geometry picks the offset)
Priority: P3 2026-12-19 — only the Sirota check is left, and it waits on the paper

## Goal

The validation matrix carries a row that compares the Le Bail and Pawley cells from the
NIST SRM 660c certification pattern with the certificate, under the NIST protocol, and
reports the mismatch in Å and ppm beside the certificate's uncertainty and the fit's esd.
The tree's quotations of the certificate's uncertainty are correct.

## Context

**Source.** Issue #1259 (2026-10-31, @mustachefeeling), a follow-up WP-2010's task list
names ("references for data already in the tree: a Le Bail cell against the SRM 660c and
676a certificates"). Under #1051's Rule 2, a certificate is an independent measurement,
so a `prediction` claim against it with `reference_kind = "independent_measurement"`
validates (WP-2010's `validates()`, landing in PR #1266).

**The reference.** NIST SRM 660c certificate (issue 29 October 2015), page 1:
a = 0.415 682 6 nm ± 0.000 008 nm at 22.5 °C, expanded uncertainty k = 2, that is
4.156826 Å ± 0.00008 Å (19 ppm). Read from the certificate PDF by the triage on
2026-10-31. Corrected to the scan's 20.85 °C: 4.156780 Å, the value
`tests/test_acceptance_srm660c.py` already uses (`A_REFERENCE`). The reporter derived
the 11 ppm correction from the CIF's own cell and the certificate's (α = 6.7e-6 K⁻¹),
not from Sirota et al. (1998), which the certificate cites; check it against Sirota.
*Checked in part, 2026-11-16:* the arithmetic holds. 4.156826 → 4.156780 Å over
22.5 → 20.85 °C is 11.07 ppm, an α of 6.71e-6 K⁻¹, and 4.156826 × (1 − 6.7e-6 × 1.65)
= 4.156780 Å. The data block's CIF records `_cell_length_a 4.156780` at
`_pd_spec_temperature 20.85` (`tests/data/nist_srm660c_100a.cif` lines 65 and 98),
so the value is NIST's own, as stated. The comparison with Sirota's LaB6 a(T) is
**not checked**: the paper is not held. The likely match on Crossref is Sirota,
Novikov, Vinokurov & Paderno, Phys. Solid State 40(11), 1856-1858 (1998),
doi:10.1134/1.1130671, to be confirmed against the certificate's reference list, which
our note on the certificate does not transcribe. It is on a contributor's fetch list.

**Measured by the reporter** (main `44de0f62a`; not re-run in triage):

| mode, plan | a (Å) | Δ vs 4.156780 | esd (Å) | Rwp |
|---|---|---|---|---|
| Pawley, zero held 0, displacement and axial freed | 4.156878 | +23.6 ppm | 1.6e-5 | 7.90 % |
| Le Bail, same plan | 4.156881 | +24.2 ppm | 1.6e-5 | 7.96 % |
| Pawley, `pawley_default` (zero freed) | 4.157067 | +69 ppm | 1.5e-5 | 9.27 % |
| Le Bail, `profile_only` (zero freed) | 4.157065 | +69 ppm | 1.6e-5 | 9.50 % |

A positive arm: scaling both Cu Kα wavelengths by 1 ± 1e-4 moves the cell ±100 ppm with
Rwp unchanged to 1e-9. Why the presets miss is #1233, folded into WP-2015.

**The bar.** 50 ppm (2e-4 Å), the interim bar `tests/test_acceptance_srm660c.py` already
sets for a non-FPA pseudo-Voigt fit. It is not the certificate's 19 ppm; the remaining
+24 ppm is the non-FPA systematic that test's docstring names (FPA is fenced to v2).

**Limits the row states.** The counts are the ones NIST certified the cell from, so this
tests rietx's extraction against NIST's FPA analysis of one dataset, not an independent
specimen. λ is held on the Hölzer scale and the zero at 0 (the instrument is
angle-calibrated), so λ is not calibrated on this pattern. The pattern was used in
development.

**SRM 676a is out.** NIST publishes no raw 676a pattern, and `qarr/corundum.prn` is
already documented as a corundum specimen, not as 676a (`tests/data/README.md`,
`test_acceptance_srm676a.py`'s docstring). Nothing to change there.

**A quotation error, settled under the certificate.** The tree writes the certificate as
"4.156826(8) Å" and "±8e-6": parenthesis notation puts the 8 in the last digit, 8e-6 Å,
ten times smaller than the certificate's ±0.00008 Å. Sites at `d87c8cc91`:
`tests/data/README.md` lines 132 and 785; `tests/test_acceptance_srm660c.py` lines 16
and 27; `tests/test_acceptance_indexing.py` line 191. The correct spelling is
4.15683(8) Å, or 4.156826 ± 0.00008 Å (k = 2).
*Superseded in part, 2026-11-16:* at `bc77a934e` the five sites sat at
`tests/data/README.md` lines 134 and 787, and the census missed three more of the same
error: `tests/validation_matrix.py` lines 509 and 3096 ("+-8e-6", rendered into
`docs/VALIDATION.md`) and `docs/docs/switching/validation.md` line 197
("±8×10<sup>−6</sup> Å"). All eight are corrected. Dated records (WP-1001's log,
`docs/milestones/v0.2.md` line 30) keep the old wording as history.

**Tier.** A comparison with an independent measurement; no heuristic, no `_audit` row.

## Non-goals

- SRM 676a (no pattern of the certified material on a calibrated instrument).
- Making the shipped presets pass the bar: WP-2015.
- A certificate-grade (19 ppm) claim: needs FPA, fenced to v2.

## Tasks

- [x] Correct the five quotations of the certificate's uncertainty (eight, see Context).
- [ ] Check the temperature correction against Sirota et al. (1998); record the value.
      Arithmetic and the CIF checked 2026-11-16 (Context); Sirota is not held, so open.
- [x] The test: both modes under the NIST protocol within 50 ppm of 4.156780 Å; Pawley
      and Le Bail agree within the esd; the λ × (1 ± 1e-4) positive arm fails the bar
      and the null arm passes. Shares the `srm660c` xdist group. obs/calc/diff PNGs to
      `tests/output/`. *Done 2026-12-19:* the band is the Rietveld test's 2e-4 Å
      (48 ppm); the arms run in both modes.
- [x] The validation-matrix row (`tests/validation_matrix.py`): `prediction`,
      `reference_kind="independent_measurement"`, the Le Bail/Pawley feature, dataset
      state `development`, mismatch in Å and ppm with the k = 2 uncertainty and the esd
      beside it, and the limits above; `docs/VALIDATION.md` regenerated.
      *Done 2026-12-19, as a `certificate` row, not `prediction`:* the cell was
      measured before this row was written, and `certificate` is the tier the
      Rietveld row on the same counts carries. Both validate. The arms are a second,
      `identity` row.
- [x] Skill: none. The validation state is the matrix's own output.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_validation_matrix.py -q
.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_acceptance_srm660c.py
.venv/bin/python -m ruff check src tests examples
```

## References

- NIST Certificate of Analysis, SRM 660c (29 October 2015),
  https://tsapps.nist.gov/srmext/certificates/660c.pdf, pages 1 and 3-4.
- Black, D. R. et al. (2020). Powder Diffraction 35(1), 17-22,
  doi:10.1017/S0885715620000068 (the certification).
- Cline, J. P. et al. (2015). J. Res. NIST 120, 173, doi:10.6028/jres.120.013 (the
  instrument).
- Sirota, N. N. et al. (1998), cited by the certificate for LaB6's expansion; likely
  Phys. Solid State 40(11), 1856-1858, doi:10.1134/1.1130671 (not held, not confirmed).

## Handover log

- **2026-12-19** — tasks 3, 4 and 5 (a ghostshift runner), PR #2389. The Le Bail and
  Pawley cells from NIST's own SRM 660c certification counts now have an acceptance
  test and a validation-matrix row. Both land about 25 ppm above NIST's 20.85 °C cell,
  inside the 48 ppm interim band the Rietveld test uses and about 6 ppm outside the
  certificate's 19 ppm (k = 2). The two modes agree with each other to a fifth of an
  esd. A wavelength scaled by 1 ± 1e-4 moves either cell 100 ppm and out of the band,
  so the band can fail. The validation page now reads the Le Bail and Pawley feature as
  validated on development data. Only the Sirota check is left, and it waits on the
  paper.
  *Done.* `tests/test_acceptance_srm660c.py`: `_nist_extraction_plan` (the NIST plan
  less its Biso stage), a module fixture fitting both modes once, and two tests: the
  cell against the certificate with the modes' agreement, and the λ arms
  (parametrised by mode, three cases). Both sit in the module's `srm660c` xdist group.
  Six PNGs to `tests/output/srm660c_{pawley,lebail}_{fit,lowangle,highangle}.png`,
  looked at: both fits follow the peaks; the (100) at 21.4° shows the known low-angle
  asymmetry misfit, and the high-angle doublet is fitted. `tests/validation_matrix.py`:
  two rows, `docs/VALIDATION.md` regenerated. WP-2306's `### Inherited` has a note on
  the tier choice.
  *Settled by Claude under the matrix's own tier rules.* Task 4 asked for a `prediction`
  row with `reference_kind="independent_measurement"`. It landed as a `certificate` row
  (with `own_result` and `ceiling`), the tier the Rietveld row on the same counts
  carries. A `prediction` is a number written down before the measurement, and the
  reporter measured this cell first. `test_the_predictions_that_verify_rather_than_validate`
  also enumerates the validating predictions as the set the 2026-10-31 retier ruled.
  Both tiers validate, so the feature's state is the same either way. The λ arms are a
  separate `identity` row.
  *Measured* (`[dev]` venv, Python 3.12.16, win32 x86-64, main `7bc07e112`): Pawley
  a = 4.156882(11) Å, +1.02e-4 Å = +24.6 ppm, Rwp 7.90 %; Le Bail 4.156885(11) Å,
  +25.2 ppm, Rwp 7.96 %; 2.4e-6 Å apart, 0.21 esd. The reporter's +23.6/+24.2 ppm
  (main `44de0f62a`) were with esds 1.6e-5 Å; this plan's are 1.1e-5. The λ arms:
  Pawley +124.6/−75.4 ppm, ratio off the scale by 4e-14, Rwp by 1e-12; Le Bail
  +125.2/−74.8 ppm, 5e-11 and 4e-7 (its iterated intensities are path dependent).
  Each fit takes about a second. Fast selection (`-m "not slow"`, through
  ghostshift's serial lock, nothing else running): 18870 passed, 607 skipped,
  31 xfailed, 13.5 min. The branch adds 16 fast cases, all in
  `tests/test_validation_matrix.py` (1360 → 1376 collected, the guards' rows for the two
  new claims); the 3 new acceptance cases are `slow`, so the fast tier gains no
  test time. The full suite did not run: the change is test-only and moves no number a
  user gets. The acceptance file (`-n auto --dist loadgroup`): 6 passed, 34 s.
  *Review.* `/code-review high --fix` found nothing important and changed nothing.
  *Gotchas.* On Windows, `python -m tests.validation_matrix` writes
  `docs/VALIDATION.md` with CRLF; the guard reads it in text mode and passes, but the
  diff is the whole file. Convert to LF before committing. `grep -c $'\r'` in Git Bash
  did not see the CRs; `file` did.
  **Lands through PR #2439** (2026-12-22, a ghostshift runner): #2389's head is merged into #2439's branch with five others, and merging #2439 merges it.
  *Next:* (1) get Sirota et al. (1998), confirm it against the certificate's reference
  list, record LaB6's α near 21.7 °C and tick task 2; that closes the WP. (2) The
  shipped presets still miss on this tree: `pawley_default` and `profile_only` free the
  zero and hold the displacement, and land at +69.0 and +69.2 ppm (Rwp 9.95 % and
  11.32 %), as the reporter found. That is WP-2015's question, a non-goal here.

- **2026-11-16** — tasks 1 and 2 (a ghostshift runner), PR #1595. The tree now quotes
  the SRM 660c certificate's uncertainty correctly: ±0.00008 Å (19 ppm, k = 2), where
  eight places had it ten times smaller. Every sentence built on it still holds: rietx's
  +24 ppm is outside both the old and the true band, and no test asserts the number.
  The 22.5 → 20.85 °C correction is arithmetically sound and is NIST's own value in the
  data block's CIF, but nobody has compared it with Sirota (1998), because we do not
  hold that paper. Tasks 3 and 4 still wait on WP-2010 (PR #1266).
  *Done.* Task 1: `tests/data/README.md` (2), `tests/test_acceptance_srm660c.py` (2),
  `tests/test_acceptance_indexing.py` (1), and three the census missed:
  `tests/validation_matrix.py` (2, so `docs/VALIDATION.md` regenerated) and
  `docs/docs/switching/validation.md` (1). Context's site list is marked superseded in
  part. Task 2: arithmetic and CIF recorded in Context. The task stays unticked.
  *Checked.* The certificate value is from our paper note on the certificate (p. 1,
  "0.415 682 6 nm +/- 0.000 008 nm (k = 2)"), read from the PDF's text layer on
  2026-10-31. No parse of the PDF is held. Sirota (1998) is NOT CHECKED: not held. The
  Crossref match is doi:10.1134/1.1130671 (Sirota, Novikov, Vinokurov, Paderno, Phys.
  Solid State 40, 1856). It is unconfirmed as the certificate's reference, and it is on
  a contributor's fetch list. The DOIs of Black et al. (2020) and Cline et al. (2015)
  resolve to the titles and authors the References give (Crossref, 2026-11-16).
  *Measured* (darwin arm64, `[dev]`, Python 3.12): `tests/test_validation_matrix.py`
  775 passed (dot count); `tests/test_docs_consistency.py` green; ruff clean; the two
  edited acceptance files collect; Vale 0 errors; `tests.reader_output` exit 0,
  unchanged. No test added, and no number a test asserts moved, so neither the fast
  nor the full selection ran locally; CI's matrix is the gate.
  *Review.* A read-only reviewer found nothing in the diff (units, string joins, the
  regenerated page, remaining sites). It noted, outside this diff, that the +24 ppm is
  against the 20.85 °C recompute while the 19 ppm band is the certificate's at 22.5 °C.
  The comparison is like for like only through the correction task 2 leaves open.
  *Gotchas.* PR #1266 renders the same matrix reference string into new places in
  `docs/VALIDATION.md`. Whichever of #1266 and #1595 merges second must regenerate that
  page (`.venv/bin/python tests/validation_matrix.py`). Nothing was written into WP-2010,
  to keep clear of #1266. PR #1583 (WP-2084) touches none of these files.
  *Next:* (1) get Sirota (1998), confirm it against the certificate's reference list,
  and tick task 2 with LaB6's α near 21.7 °C from the paper. (2) Once #1266 merges,
  tasks 3 and 4.

- **2026-10-31** — created by the issue triage from #1259. WP-2010 (every feature names
  what verifies and validates it) lists this as a follow-up to file, and PR #1266, which
  completes WP-2010, names #1259 as filed and does not implement it; folding into a WP
  whose closing PR is in review would widen that PR. WP-2015 owns why the presets miss
  (#1233) and is a soft dependency.
