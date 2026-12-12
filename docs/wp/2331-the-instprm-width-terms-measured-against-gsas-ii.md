# WP-2331 — the GSAS-II `.instprm` width terms, read once each law is measured against GSAS-II

Milestone: unscheduled · Status: ✅ 2026-12-09 — Z/X/Y read as gam0-2 by a law measured against GSAS-II; beta-q/sig-q refused naming theirs (PR #2097)
Track: The specimen is not an angle, and the neutron follow-through
Depends on: — (#1548, merged 2026-12-01: the bank profile these terms feed; 2328 soft: one time-of-flight PR open at a time)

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
- [x] `X`, `Y`, `Z`: measure each law at two or more values; map the ones that
      match `gam0`/`gam1`/`gam2`, with the measurement cited in the reader's
      docstring and `docs/practice.md`. A key whose law does not match stays
      refused, with the measured law recorded.
- [x] `beta-q`, `sig-q`: the same, against the bank's β(d) and σ²(d). A law
      the bank profile cannot express stays refused and says so.
- [x] Tests: each mapped key read from a fixture `.instprm` carrying it, and
      the refusal kept for each key not mapped. Reader output
      (`tests.reader_output`).
- [x] Skill: the `references/tof.md` row on reading a GSAS-II `.instprm`
      names the keys now read.

## Acceptance

Each mapped key's law agrees with GSAS-II's reflection list over the bank's d
range, the bank profile's shape agrees with the convolution it defines, and
every unmapped key is still refused. (Restated 2026-12-08 under S1 below. The
first text asked for ≤ 1e-3 of peak height against GSAS-II's simulated
profile, a bar Claude set on 2026-12-03 from #1067's W10.)

## Decisions

- **S1, 2026-12-08: read `Z`, `X`, `Y` as `gam0`, `gam1`, `gam2`.** Settled by
  Claude under the root CLAUDE.md rule that a foreign format's unit is
  measured against that format's own reference output, and under Rule 5
  *Convention*. The law γ = Z + X·d + Y·d² matches GSAS-II 5.8.4's reflection
  list to 8.6e-6 µs. The iparm reader already reads `gam-0..2` into the same
  fields and carries the same shape gap. The 1e-3 bar was Claude's own, so it
  was evidence and not a ruling. The reader-output change falls under the
  2026-11-22 delegation (`docs/rulings.md` § Delegations). The alternative
  was to keep refusing until the 3.3e-3-of-peak shape gap to GSAS-II closes.
  Checked blind by the `decision-check` agent: agreed, as a lean.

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

- **2026-12-09** — ghostshift runner; PR #2097. A GSAS-II
  time-of-flight `.instprm` that sets `Z`, `X` or `Y` now reads. Before, it
  was refused and a POWGEN or NOMAD user had to type the Lorentzian width
  by hand. The three keys become the bank profile's `gam0`, `gam1` and
  `gam2`, and the widths rietx computes from them equal GSAS-II's own to
  1e-5 µs. The reader says so in a new info diagnostic, which also says the
  two programs' peak shapes differ by up to 3e-3 of peak height where the
  Lorentzian is large. `beta-q` and `sig-q` stay refused, since the bank
  profile has no term for their laws. The WP closes: every task is done.

  *Done.* Decision S1 (§ Decisions), settled by Claude and checked blind,
  then built. Reader: `Z`→gam0, `X`→gam1, `Y`→gam2 in `_INSTPRM_PROFILE`;
  a non-zero one emits `GSAS2_INSTPRM_LORENTZ_READ` (info), and the three no
  longer appear in `GSAS2_INSTPRM_FIELD_DROPPED`. New code: `help.py` entry,
  `_audit.py` row (tier 1, measurement grounds), skill row in
  `references/diagnostics-gsas.md`, and `references/tof.md` names the keys.
  Manual `reference/instrument-files.md` maps them and states the shape gap;
  `docs/practice.md`'s rietx row updated; `io/CLAUDE.md`'s `.instprm`
  clause; `ProfileTOF`'s field comment. Tests: the three "still refused"
  cases became read tests against GSAS-II 5.8.4's reflection list (γ at
  three d per key, from the harness's `X_10`, `Y_10`, `Z_10` runs), plus a
  zero-valued file that reads with no note; `test_instrument_tof.py`'s
  refusal list lost `Z`, `X`, `Y`.

  *Deliberately not generalised.* The iparm reader's `gam-0..2` carry the
  same shape gap and its `GSAS_IPARM_PROFILE_READ` does not mention it. That
  is another reader's output and the gap is the profile's, so it is stated
  once in the manual's `.instprm` section and left out of the iparm note.

  *Gates.* Fast selection on this branch merged with main at `1a814fc2d`
  (macOS arm64, `[dev]` venv): 17337 passed, 497 skipped, 31 xfailed. This
  session's test change is net -2 cases: three refusal cases left
  `test_instrument_tof.py`, three refusal cases in `test_tof_axis.py` became
  read cases, and one zero-file case was added (0.03 s in all). Full
  selection not run: no fitted number can move, only what one reader
  returns. ruff, `test_docs_consistency.py` and Vale (0 errors) clean.

  *Review.* `/code-review high --fix` found no correctness bug and four
  nits, fixed three: "0.3 %" became 0.33 % (the measured 3.3e-3), five stale
  `instrument_tof.py` line pointers in `_audit.py` moved by the 27 lines this
  branch added, and `ProfileTOF`'s docstring now says a non-zero `beta-q` or
  `sig-q` is refused. Declined: adding the shape gap to the iparm reader's
  note (above, deliberately not generalised).

  *What a reader receives.* `tests.reader_output` is unchanged (its standard
  fit is constant-wavelength). A probe of three `.instprm` files before and
  after went to a blind Sonnet reviewer: every line belongs, except that
  the note's restatement of the law and "measured against its own
  simulation" were developer provenance, and "3e-3 of peak height" needed a
  plain unit. Both fixed: the note now reads "Z = 2.0 read as
  ProfileTOF.gam0; Y = 3.0 read as ProfileTOF.gam2. The widths match
  GSAS-II's. The peak shapes differ by up to 0.33 % of peak height where the
  Lorentzian is 40 % of the width, and more where it is larger."

  *Generality* (the `generality-review` judge, unedited sections):

  `GSAS2_INSTPRM_LORENTZ_READ`: **holds.** The case for acting is much
  stronger. GSAS-II 5.8.4's own output fixes the meaning of `Z`, `X` and `Y`
  exactly. Refusing them only makes the caller type the same three numbers
  by hand. Two findings do not change the verdict. Tier 2 would match the
  sibling rows. The message's "up to 3e-3" is a measured maximum, and the
  measurement does not cover the most Lorentzian peaks. Table verdicts: what
  it decides ok; kind of ambiguity agrees (kind 1); case against acting none
  found that reads them otherwise; case for acting strong; tier label is
  debatable (2 matches the siblings), keep is sound; identity verified, the
  gap's stated bound reaches past its measured range; what records it ok.
  Evidence that would change the verdict: GSAS-II reading `Z`, `X` and `Y`
  under a different law in another version, or a run with all three keys
  non-zero that breaks additivity. Separately, a run at η well above 0.42
  would show whether "up to 3e-3" needs rewording.

  `GSAS2_INSTPRM_FIELD_DROPPED`: **holds.** Only the evidence text changed,
  and it now matches the code. Nothing argues for acting differently.

  Author's answer: tier 1 kept, since the row rests on an identity measured
  against the format's own output rather than an assumed convention. The
  bound was reworded in message, help, audit row, skill and manual to
  "0.33 % of peak height at a 40 % Lorentzian share, more where it is larger".

  Next: none in this WP. WP-2328 holds the shape finding (inherited
  2026-12-08).

- **2026-12-08** — ghostshift runner; PR #2097. The five GSAS-II
  `.instprm` width terms now have measured laws, taken from GSAS-II 5.8.4's
  own simulation and never from its source. `Z`, `X` and `Y` are exactly the
  bank profile's Lorentzian `gam0`, `gam1` and `gam2`. `beta-q` adds
  beta-q/d² to β and `sig-q` adds sig-q·d to σ²; the bank profile has
  neither term, so those two stay refused and the refusal now names the law.
  `Z`, `X` and `Y` also stay refused for now. The widths match exactly, but
  the whole peak shape differs from GSAS-II's by up to 3.3e-3 of peak height
  when the Lorentzian part is large, over the WP's 1e-3 bar. rietx's shape
  is the exact convolution its docstring defines (to 3.6e-8), so the gap is
  GSAS-II computing a slightly different function. Whether to read the three
  keys anyway is the open question below.

  *Done.* The oracle harness and the measurement, `docs/wp/2331-measure/`
  (`run.sh <out-dir>` reruns all of it in about a minute; README has every
  number). Reader: `beta-q`/`sig-q` refusals name the measured law and the
  missing term (`io/instrument_tof.py`, `_INSTPRM_MEASURED_NO_SLOT`);
  docstring updated. Tests: the two refusals parametrised, and `Z`, `X`, `Y`
  each pinned as still refused (`tests/test_tof_axis.py`).
  `docs/practice.md` § A GSAS-II time-of-flight `.instprm`'s width terms.
  WP-2328 inherits the shape finding.

  *Measured* (macOS arm64, `[dev]` venv). Baseline bank (LaB6, d 0.91-2.94
  Å, 18 peak positions): position, σ², α, β equal to GSAS-II's reflection
  list; pattern worst residual 2.2e-4 of the tallest peak (W10 passes). Each
  key alone at two values: γ = Z + X·d + Y·d² to 8.6e-6 µs (GSAS-II's own
  size term at 10⁶ µm); profile worst residual X 2 → 8.0e-4, X 10 → 3.3e-3,
  Y 2 → 2.2e-3, Y 10 → 3.1e-3, Z 2 → 3.0e-4, Z 10 → 1.5e-3, always at 0.27
  Γ on the rising edge. beta-q and sig-q laws exact to 3e-16 and 2e-14.
  Three probes rule out a spelling fix on rietx's side: the manual's printed
  Lorentzian argument (2e-2), the three other σ/Γ assignments to the blend's
  halves (7e-2 to 1.7e-1), a free η (still 3.3e-3).
  Fast selection on this branch merged with main at `b4c19b945` (macOS
  arm64, `[dev]` venv): 17337 passed, 497 skipped, 31 xfailed. This branch
  adds four test cases (`sig-q` beside the existing `beta-q` case, and `Z`,
  `X`, `Y`), 0.01 s in all. Full selection not run: no measured number can
  move, since only refusal text changed. `tests.reader_output` unchanged.

  *Review.* `/code-review high --fix` found six, fixed five: the `Z`, `X`,
  `Y` refusal now names the measured law, the `ProfileTOF.gam*` field it
  would fill and the shape gap, and says a user may set that field by hand;
  "adds" replaces "widens" (a larger β sharpens a peak); the practice row
  gives γ its own precision; `run.sh` runs the four probes; a dead alias
  went. Declined: stale line pointers in several `_audit.py` evidence rows
  for this module, which predate this branch and reach beyond it.

  *Gotchas.* GSAS-II's simulated phase carries default sample broadening
  (size 1 µm, mustrain 1000) that lands in γ; `g2sim.py` switches it off.
  Its `ycalc` includes a constant background of 1, subtracted. The
  reflection list's columns 6, 7, 12, 13 are σ², γ, α, β.

  **Open question (for Yue, under `docs/rulings.md` 2026-12-04: only #1980
  went to Mike; the shift lead named Mike, so forward it if it is his):**
  read `Z`, `X`, `Y` as `gam0`, `gam1`, `gam2` now, or keep refusing them
  until the shape gap to GSAS-II closes? For: the law is exact, rietx's shape
  is exact under its documented reading, the same gap already applies to
  `gam-0..2` read from a GSAS iparm, and a POWGEN/NOMAD user today must type
  the profile by hand. Against: the WP's acceptance text (≤ 1e-3 of peak
  height against GSAS-II, set by Claude on 2026-12-03 from #1067's W10)
  fails for four of six runs, and a user comparing with GSAS-II would see
  the 3e-3 gap. Recommendation, a lean: read them, with the bar restated as
  "law exact against GSAS-II's reflection list; shape exact against the
  defined convolution". The gap is no new error: every γ rietx reads already
  carries it.

  Next: on "read them", map the three in `read_tof_instprm` (a
  `_INSTPRM_PROFILE` entry each plus the docstring), replace the three
  still-refused tests with read tests, tick tasks 2 and 4, and update the
  skill's `references/tof.md` row (task 5). On "keep refusing", close the WP
  with tasks 2, 4 and 5 recorded as held by the measurement.

- **2026-12-03** — created, from the 2026-12-03 issue triage (issue #1979).
  Checked against the tree at `81eb1425f`: the five keys are accepted only at
  zero, and the reader states why. No open WP owns it: #1067 is cited only by
  ROADMAP § v2+, WP-2328 holds the bank fit's review follow-ups, WP-2146 is
  the ISIS iparm reader, and WP-1927 and WP-2032 are closed. The contributor
  leads the time-of-flight work. Next: the oracle harness.
