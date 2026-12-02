# WP-2328 — the time-of-flight bank fit's T-2/T-3 follow-ups: the size unit, and what the reviews left

Milestone: unscheduled · Status: ⬜
Track: The specimen is not an angle, and the neutron follow-through
Depends on: — (#1548, merged 2026-12-01: the bank fit these come from)
Priority: P2 2026-12-01 — a crystallite size carried from a scan to a bank is read about 88 times too wide and nothing flags it (a wrong number nothing flags, on a path few fits run); the size unit is owed before the 1.14.0 cut

## Goal

A crystallite size cannot cross between a constant-wavelength scan and a
time-of-flight bank in the wrong unit without a refusal. The smaller follow-ups
the PR #1548 reviews listed are done or recorded as declined.

## Context

PR #1548 (mustachefeeling, merged 2026-12-01 as `bf76c1009`) made one bank
refine: T-2/T-3 of issue #193. No WP owned the cut; WP-1927's 2026-12-01 entry
is its record. Its eight review rounds ended with a follow-up list that none of
its commits carried. No open WP owned those items: WP-1927 and WP-2032 are
closed, WP-2318 is the absorption factor, WP-2061 fences bank widths out
(its AS-4), and WP-2146 is the ISIS iparm reader. So they are combined here,
since all touch the bank fit's surface and the contributor holds them as PRs
off `main`. The one refusal of `mu_r` went to WP-2318, which owns `mu_r` on a
bank.

**The size unit.** On a bank, `phases.N.lor_size` holds K/L in Å⁻¹ and
`gauss_size` its square, because a white beam states no λ (the skill's
`references/tof.md` says so). On a scan they hold degrees of 2θ. A `Structure`
carried from a scan to a bank is read about 88 times too wide, and nothing
warns. The diagnosis is the contributor's, confirmed in review round 4. The fix
changes what a bank's `Structure` stores, so its diff goes to the maintainer,
as review round 2's question 12 did. Round 4 settled that it comes as its own
PR, before the next release is cut, so the first release that ships bank fits
ships the guard. The contributor confirmed on 2026-12-01 that it opens soon
after #1548. One time-of-flight PR is open at a time (ruled 2026-11-11), and
this one goes first.

**Checked against the tree at `bf76c1009`.**
- `Instrument.tof_neutron_bank(..., mu_r=0.3)` constructs. The fit refuses it
  later, at compile (`model/forward_tof.py`, `_require(geom.mu_r in (None,
  0.0), …)`).
- `Refinement._visual_check_line` (`refine.py`) ends `summary()` with "… to
  draw these regions" on every fit, a bank included.
- `SPECIMEN_ABSORPTION_TOF`'s suggestion opens "nothing to do"
  (`report/tof.py`). The undeclared-basis refusal says "a true 0.5" twice
  (`schemas/pattern.py`).
- `TOFSource` has no `lines`, `primary_wavelength` or `wavelength_parameters`.
  The `neutron_tof` arm of `capabilities()` is a hand-written sentence.
- `docs/skill/make_api_index.py`'s `TECHNIQUE_FIELDS` names no `PatternData`
  field, so `PatternData.tof` renders in `api.md`. WP-1920's decision of
  2026-10-11 sends it to `api-tof.md`.

**Unmeasured, from review round 4** (no task; the contributor looks here first
if a bank fit raises). A stage freeing the cell beside γ holds γ(d) ≥ 0 only to
first order, so the closing compile could refuse a fit whose data pull γ
negative over part of the range. α(d) and β(d) carry neither a bound nor a row,
and the compile refuses either at or below `_MIN_RATE`. No test has data that
pull `alpha1` down.

### Inherited

- **2026-12-02, from WP-2132: `reference/instrument.md` has 16 characters to spare.** Its built Markdown twin measured 49 984 characters on 2026-12-02, against the page contract's 50 000 (`tests/test_manual.py`, `PAGE_CHAR_CAP`). The task that adds text there fails that test unless it trims the page or splits it. The cap counts the built twin, rendered equations included, so measure it after a build.

## Non-goals

- The joint fit over several banks (T-5) and the magnetic term on a bank (T-6).
- A refinable absorption factor on a bank (WP-2318), and refusing `mu_r` at
  construction (folded there).
- Size or strain anisotropy on a bank (WP-2061's AS-4).

## Tasks

- [ ] **The size unit, before the 1.14.0 cut.** A scan's degrees are refused on
      a bank, by name, before any work. The stored-format change goes to the
      maintainer with its own diff. Help entry, audit row and the skill's
      `references/tof.md` row move with it.
- [ ] The hump-width guard run on a bank in µs, against the FWHM from σ(d) and
      γ(d) at the hump's position, with a warning when a bank's hump keeps the
      5.0 default (review round 5 item 4, round 6 item 2).
- [ ] `summary()` on a bank: no "to draw these regions" line, since a bank has
      none (round 5 item 2).
- [ ] Three text trims (round 4 item 3, round 5 item 3):
      `SPECIMEN_ABSORPTION_TOF`'s suggestion without "nothing to do";
      `TOPAS_TOF_FLAG_HELD` naming `TOF_PV`'s two arguments once; the
      undeclared-basis refusal stating the Biso figure once. Each is reader
      output (`tests.reader_output`).
- [ ] "where it needs giving" back into `reference/instrument.md`'s hump-width
      row if the page gains room (round 6 item 1). Declining it is an answer.
- [ ] From WP-1927 § What T-1 leaves for T-2: `TOFSource.lines`,
      `primary_wavelength` and `wavelength_parameters` as properties that refuse
      by name; the `neutron_tof` capabilities note read from a registry rather
      than written by hand; `PatternData.tof` through `TECHNIQUE_FIELDS` into
      `api-tof.md`.

## Acceptance

A `Structure` whose size came from a scan is refused on a bank, naming the
unit, and each other task is ticked or declined with its reason.

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m tests.reader_output
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #193; PR #1548 and its review rounds 2 to 8.
- WP-1927 (T-1 and the T-2/T-3 record), WP-1920 (the API index placement),
  WP-2318 (absorption on a bank).

## Handover log

- **2026-12-01** — created, from the bookkeeping after PR #1548 merged. No open
  WP owns these follow-ups: 1927 and 2032 are closed, 2318 is the absorption
  factor (it took the `mu_r` refusal), 2061 fences bank widths out, and 2146 is
  a reader. Each premise was checked against `bf76c1009` (Context). The
  contributor holds the work as PRs off `main`, the size-unit PR first. Next:
  review that PR when it opens.
