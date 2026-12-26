# WP-2424 — An automatic divergence slit is a fact the fit can be told

Milestone: unscheduled · Status: 🔄 2026-12-26
Track: The specimen is not an angle, and the neutron follow-through
Depends on: 0508 (shipped, the flat-plate factor whose seam this uses)
Priority: P2 2026-12-26 — a common laboratory setting that turns Biso negative without a word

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

## Tasks

- [x] The readers name the slit a file states (`PATTERN_AUTOMATIC_DIVERGENCE_SLIT`)
- [ ] The correction, declared on the instrument's geometry

## Acceptance

`.venv/bin/python -m pytest tests/test_divergence_slit.py tests/test_cross_backend.py`

## Handover log

- **2026-12-26** — created, and the readers' half built. `.xrdml`, `.brml`, `.uxd`, `.udf` and pdCIF
  report an automatic slit and change no value.
  - *Settled by Claude under Rule 1's third kind.* The reader does not correct the intensities. A
    scan that the vendor's program converted to a fixed slit can still state the slit it was
    measured with, so the file cannot say which it holds.
