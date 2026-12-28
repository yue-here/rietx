# WP-2424 — An automatic divergence slit is a fact the fit can be told

Milestone: unscheduled · Status: ✅ 2026-12-27 — the readers name the slit a file states, and `Geometry.divergence_slit` corrects a fit told of it; Yue answered the names and the rule on 2026-12-26
Track: The specimen is not an angle, and the neutron follow-through
Depends on: 0508 (shipped, the flat-plate factor whose seam this uses)

## Goal

A scan measured with an automatic (variable, θ-compensating) divergence slit is named as one when it
is read. A Rietveld fit can be told of the slit and then gives the Biso and the phase fractions a
fixed-slit scan of the same specimen gives.

## Context

The sixth hunt for wrong numbers (2026-12-26, its item D1) found that rietx says nothing about the
slit. The slit opens with angle to keep an irradiated length L constant. At a fixed slit of
divergence α the beam covers αR/sin θ, so the intensity of the automatic scan is the fixed scan's
times sin θ. Fitted as a fixed-slit scan, the pattern is weak at low angle, and Biso falls to make
the model weak there too.

**What the files state** is in `docs/docs/reference/pattern-files.md` § An automatic divergence slit.
Read on five public scans: three `.xrdml`, one `.brml` and one `.uxd`. Two gaps stay open. No Rigaku
file measured with an automatic slit was found, so `.ras` and `.rasx` say nothing. A Bruker RAW 4 file
has a "Divergence Slit" drive record whose meaning no public document gives.

**What the literature says.**
- *International Tables* C, §2.3.1: a θ-compensating slit (Jenkins & Paolini 1974) keeps the
  irradiated length "about the same at all angles". "The observed intensities must be corrected to
  obtain the relative intensities and the angular dependence of the aberrations is different".
- McCusker *et al.* (1999), *J. Appl. Cryst.* **32**, 36, p. 37: such a slit defocuses progressively
  with angle, its opening must be reproducible to 1 %, and its use "for a Rietveld refinement is not
  recommended".
- Cheary, Coelho & Cline (2004), *J. Res. NIST* **109**, 1, §4.3: the flat-specimen error of a fixed
  illumination length Q is widest at 2θ = 90°. Q = 20 mm needs an opening of 4° there, which most
  slits cannot reach.

**What the programs do** is in `docs/practice.md` § An automatic divergence slit. TOPAS, MAUD, BGMN
and WinMProf multiply the calculated peaks. HighScore, and Profex for a FullProf file, convert the
data. GSAS-II and FullProf have no term that a search found.

**The design.** `Geometry.divergence_slit` is `"fixed"` (default, multiplies nothing) or
`"automatic"`, which multiplies every calculated Bragg intensity by sin θ on the seam that holds the
flat-plate factor. Its page is `docs/docs/theory/corrections.md` § An automatic divergence slit,
which says what stays outside: the peak shape, the slit's largest opening and the background.

**Converting the data instead** was compared and not built. It gives the same fit where σ is
converted too: GoF 1.010 both ways on the synthetic scan, and every Biso within 0.01 esd. Where the
converted file keeps no σ, the Poisson fallback weighs it wrongly, and GoF reads 1.51. The converted
intensities are not counts, so no later step can tell.

**Not built.**
- The correction is not switched on by a file's own statement (§ Handover log).
- The GUI's instrument panel has no control for the field. It shows no wrong value.
- The TOPAS, FullProf, `.prm` and `.instprm` writers refuse the setting or say that it is lost.
  A TOPAS file could state it exactly. That needs a run of TOPAS to check.
- The TOPAS `.inp` reader reports `Variable_Divergence` as not mapped and does not set the field.
- The `.xrdml` 2.1 `<divergenceCorrections>` are named in the report where the slit is automatic.
  They are not applied. No real file that holds them was found.

**Measured on a real pair.** A. Le Bail's page on NAC measured one Na2Ca3Al2F14 specimen on a Bruker D8 with
both slits (https://www.cristal.org/powdif/low_fwhm_and_rp.html, files `nac-test-2.uxd` and
`nac-test-5.uxd`; no licence is stated, so neither file is in the repository). The reference is a
single-crystal refinement (Courbion & Férey 1988, *J. Solid State Chem.* 76, 426), six B values of
0.60 to 2.16 Å². Both fits ran the same plan over 15-139° 2θ.

| scan | field | Rwp | mean B − reference (Å²) | rms (Å²) |
|---|---|---|---|---|
| fixed slit | `fixed` | 0.125 | −0.02 | 0.12 |
| automatic, 6 mm | `automatic` | 0.138 | −0.10 | 0.22 |
| automatic, 6 mm | `fixed` | 0.180 | −2.41, all six negative | 2.44 |

The esds are 0.08 to 0.42 Å². One specimen and one diffractometer are the whole domain. The matrix
holds the topic as not yet validated, since no test in the repository makes this comparison.

## Tasks

- [x] The readers name the slit a file states (`PATTERN_AUTOMATIC_DIVERGENCE_SLIT`)
- [x] The correction, declared on the instrument's geometry

## Acceptance

`.venv/bin/python -m pytest tests/test_divergence_slit.py tests/test_cross_backend.py`

## Handover log

- **2026-12-27, closed** (PR #2658, docs only, by a ghostshift runner) — a scan measured with an automatic divergence slit is
  named as one when it is read, and a fit told of the slit gives the Biso a fixed-slit scan gives. Both tasks are
  on `main`, and the questions this WP asked Yue were answered on 2026-12-26.
  - *Checked* at `c00d000f8d`: `PATTERN_MEASURED_WITH_AUTOMATIC_SLIT`, `PATTERN_COUNTS_DIVIDED_BY_TIME` and
    `Geometry.divergence_slit` are the names in `src/`, and the old two appear in no source file.
    `tests/test_divergence_slit.py` passes (Windows 11, Python 3.12, `[dev]`).
  - *Not built*, listed in § Context: a GUI control, the TOPAS writer and reader, and `.xrdml`'s `<divergenceCorrections>`.
    None has an owner, since no user has asked and no real file for the last was found.
  - *Next.* Nothing here.

- **2026-12-26, names** — Yue, on the new names: "looks reasonable but double check for agent ambiguity first". Three fresh agents read the names alone, and Claude
  chose these replacements from what they misread. No release had the old ones, so nothing migrates. Entries below keep them.
  - `PATTERN_AUTOMATIC_DIVERGENCE_SLIT` is now `PATTERN_MEASURED_WITH_AUTOMATIC_SLIT`. The old name could mean that rietx had applied one.
  - `PATTERN_COUNT_TIME_APPLIED` is now `PATTERN_COUNTS_DIVIDED_BY_TIME`.
  - *The rest is ruled.* Yue, the same day: "yes", to "May rietx warn about an automatic divergence slit, and leave the setting
    to the user?". So the reader reports the slit, and `Geometry.divergence_slit` with its two values stands.

- **2026-12-26** — created, and the readers' half built. `.xrdml`, `.brml`, `.uxd`, `.udf` and pdCIF
  report an automatic slit and change no value.
  - *Settled by Claude under Rule 1's third kind.* The reader does not correct the intensities. A
    scan that the vendor's program converted to a fixed slit can still state the slit it was
    measured with, so the file cannot say which it holds. Schema 2.1 of `.xrdml` documents its
    `<counts>` as not yet corrected, which settles that element alone.
- **2026-12-26, later** — the correction built: `Geometry.divergence_slit`. *Verified* against the slit's geometry
  solved without approximation, against differences and the traced backends
  (`test_cross_backend.py`, `automatic_slit`), and by recovery: planted Biso 0.5 comes back at
  0.47 to 0.70(14), where the undeclared slit gives −2.1 to −2.8.
  - *Settled by Claude*, each checked blind (`decision-check`). The correction is a declared field on
    the calculated peaks, against converting the data (practice: four programs of five). A saved
    instrument profile keeps the field, since the slit is optics, against clearing it. The foreign
    writers refuse it or name it lost (the 2026-12-18 strict default), against writing TOPAS's
    `scale_pks` unchecked. Rule 1's third kind decides that the reader does not set the field.
  - The reader's warning stays on every fit's result until the field is set
    (`refine._reader_note_settled`). The refinement CIF states `_pd_instr_cons_illum_flag yes`.
  - *Next.* Yue approves or renames the field, its two values and the two new codes
    (`PATTERN_AUTOMATIC_DIVERGENCE_SLIT`, `PATTERN_COUNT_TIME_APPLIED`), and says whether a file's
    own statement should set the field. (Answered 2026-12-26, the entry above.)
