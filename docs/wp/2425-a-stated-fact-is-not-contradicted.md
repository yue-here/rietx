# WP-2425 — A fact the file or the call states is not contradicted in silence

Milestone: unscheduled · Status: 🔄 2026-12-26
Track: The specimen is not an angle, and the neutron follow-through
Depends on: 2424 (the reader that names a slit, and the note a declared fact settles)
Priority: P2 2026-12-26 — common laboratory optics that move Biso with a good fit

## Goal

Where the caller or the file states a fact that changes intensities or peak positions, and the fit
used a value rietx supplied that disagrees, the result says so and gives the number to type.

## Context

The seventh hunt for wrong numbers (2026-12-26) simulated ordinary laboratory facts and fitted them
as a user would. Each row is one mechanism: a constant the package fills in, compared with nothing.

## Tasks

- [x] The polarisation K against the wavelength, the declared optics and the file's

## Acceptance

`.venv/bin/python -m pytest tests/test_stated_facts.py tests/test_beam_optics.py`

## Handover log

- **2026-12-26** — created.
