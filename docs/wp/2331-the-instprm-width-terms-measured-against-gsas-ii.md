# WP-2331 — the GSAS-II `.instprm` width terms, read once each law is measured against GSAS-II

Milestone: unscheduled · Status: 🔄 2026-12-08 — claimed by @yue-here (ghostshift runner)
Track: The specimen is not an angle, and the neutron follow-through
Depends on: — (#1548, merged 2026-12-01: the bank profile these terms feed; 2328 soft: one time-of-flight PR open at a time)
Priority: P3 2026-12-03 — a real POWGEN or NOMAD `.instprm` setting `X`, `Y`, `Z`, `beta-q` or `sig-q` is refused by name; the refusal is right, and a user can still fit by declaring the profile by hand

## Goal

The GSAS-II time-of-flight `.instprm` reader maps `X`, `Y` and `Z`, then
`beta-q` and `sig-q`, onto the bank profile, each only after its d-law has
been measured against GSAS-II's own simulation. A term not yet measured is
still refused by name.

## Context

From issue #1979 (mustachefeeling, 2026-12-03), which asks whether `X`, `Y`
and `Z` must wait for the black-box measurement that #1067 plans as its W10
("a known back-to-back `.instprm` round-trips through GSAS-II's simulation to
≤ 1e-3 before any unknown key is tried").

**Checked against the tree at `81eb1425f`.** `io/instrument_tof.py` accepts
`beta-q`, `sig-q`, `Z`, `X` and `Y` only at exactly zero
(`_INSTPRM_ZERO_ONLY`) and refuses any other value. Its module docstring
gives the reason: GSAS-II's published documentation names these keys but not
their d-laws, and nothing on the time-of-flight path was written from another
program's source (`ATTRIBUTION.md`). The bank profile has a Lorentzian FWHM
polynomial `gam0 + gam1·d + gam2·d²` in µs (`schemas/instrument.py`,
`ProfileTOF`; `model/profiles/tof.py`, `tof_gamma`), which is where `X`, `Y`
and `Z` would land if their laws match it.

**Settled 2026-12-03 by Claude, under the root CLAUDE.md convention** "a
foreign format's unit is measured against that format's own reference output,
never adopted from its prose". The issue's option (a), reading `X`, `Y`, `Z`
now, is taken only with that measurement, and so is (b). Until a term's law is
measured, option (c) stands for it: the refusal, which the reader already
documents. The order is the issue's: `X`, `Y`, `Z` first, since real files set
them most and they map onto an existing polynomial.

**The measurement.** For each key, a `.instprm` with that key alone non-zero
is simulated by GSAS-II on a one-phase bank. rietx fits or evaluates the same
bank with the candidate mapping, and the two profiles agree to the W10 bar
(≤ 1e-3 of peak height) across the bank's d range, at two or more values of
the key, so a d-law and a coefficient cannot trade. The GSAS-II install is
maintainer-local (GSAS-II 5.8.4 with its environment beside the bench repo).
GSAS-II is BSD-licensed, but this path keeps its rule of using no other
program's source: GSAS-II is run, not read.

**Reader output.** A file that read before reads the same. A file that was
refused now reads, with each mapped key reported as a mapping rather than
dropped. That changes what a reader receives, so it is settled in its PR with
a blind check (`docs/rulings.md` § Delegations, 2026-11-22).

### Inherited

## Non-goals

- The pulse-shape registry #1067 proposes (W1 to W9). This WP takes only the
  measurement W10 names, for the keys a real file sets.
- Other facilities' parameter files (WP-2146, the ISIS iparm).
- Size and strain on a bank (WP-2061's AS-4).

## Tasks

- [x] The oracle harness: a known back-to-back `.instprm` round-trips through
      GSAS-II's simulation and rietx's forward model to ≤ 1e-3 of peak height,
      before any unknown key is tried (#1067's W10 gate). Saved under
      `docs/wp/2331-measure/`.
- [ ] `X`, `Y`, `Z`: measure each law at two or more values; map the ones that
      match `gam0`/`gam1`/`gam2`, with the measurement cited in the reader's
      docstring and `docs/practice.md`. A key whose law does not match stays
      refused, with the measured law recorded.
- [x] `beta-q`, `sig-q`: the same, against the bank's β(d) and σ²(d). A law
      the bank profile cannot express stays refused and says so.
- [ ] Tests: each mapped key read from a fixture `.instprm` carrying it, and
      the refusal kept for each key not mapped. Reader output
      (`tests.reader_output`).
- [ ] Skill: the `references/tof.md` row on reading a GSAS-II `.instprm`
      names the keys now read.

## Acceptance

Each mapped key's profile agrees with GSAS-II's simulation to ≤ 1e-3 of peak
height over the bank's d range, and every unmapped key is still refused.

```sh
.venv/bin/python -m pytest tests/test_tof_axis.py -q
.venv/bin/python -m tests.reader_output
.venv/bin/python -m ruff check src tests examples
```

## References

- Issues #1979 and #1067 (W10). Larson & Von Dreele (2004), *GSAS*, LAUR
  86-748 (`larson2004`), for profile function 3's terms.
- WP-1927 (the T-1 readers), WP-2328 (the bank fit's follow-ups).

## Handover log

- **2026-12-03** — created, from the 2026-12-03 issue triage (issue #1979).
  Checked against the tree at `81eb1425f`: the five keys are accepted only at
  zero, and the reader states why. No open WP owns it: #1067 is cited only by
  ROADMAP § v2+, WP-2328 holds the bank fit's review follow-ups, WP-2146 is
  the ISIS iparm reader, and WP-1927 and WP-2032 are closed. The contributor
  leads the time-of-flight work. Next: the oracle harness.
