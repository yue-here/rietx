# WP-2416 — An emission line with its own f′ and f″ has its own structure factor

Milestone: unscheduled · Status: 🔄 2026-12-23 — built and verified; PR open
Track: What fires, and what stays silent
Depends on: 2006 soft (PR #2524 edits the refusal and the audit row this removes)

## Goal

A source with a declared Kβ line fits every element whose f′ and f″ are tabulated at its lines,
with the scattering each line has. A Cu Kα fit that ran before keeps its bits.

## Context

**Source.** A measurement by a ghostshift runner on WP-2006's audit (2026-12-22), handed to this
session by the shift lead. No open WP owns emission-line scattering: WP-2006 owned the number
only, and WP-0507 (closed) the doublets.

**The defect.** rietx shared one |F|² across a source's emission lines.
`crystallography/dispersion.resolve` refused the source when an element's f′ or f″ differed
between line 0 and another line by more than 1 % of Z. Declaring Cu Kβ tripped it for 67 of the
96 elements from Li to Cf, the transition metals among them. Le Bail and Pawley, which use no
|F|², were refused too.

**Measured before the build** (simulated Cu patterns with Kβ at 14 % of the doublet, fitted with
one shared |F|²). The scale is off by up to 3.5 % (CuO, 14 esd) and a metal Biso by up to
5.6 esd (NiO). Cells stay within 1 esd. A structure factor per line recovers the truth.

**Practice.** GSAS-II takes one f′, f″ pair per histogram, at one wavelength, and FullProf's `nam`
line states one pair per species (checked (source) and (manual), WP-2006 and
`io/projects/fullprof.py`). TOPAS takes one pair per atom at the pattern's wavelength (recall).
None refuses. BGMN reads one table per tube file. RIETAN-FP, MAUD and EasyDiffraction were not
checked.

### The calls

Each was put to a blind `decision-check` agent before the build. It sent none to the maintainer.

- **A line gets its own |F|² past 0.5 % of Z, and the refusal goes.** *Settled by Claude
  2026-12-23 under Rule 5, arithmetic accuracy, checked blind.* Below the cut-off the shared
  |F|² costs at most 0.4 % of a scale, so at most 0.1 wt % of a phase fraction, and 0.015 Å² of
  a Biso. Passed over: 1 %, which keeps every Kα fit's bits and doubles the bias; 0.25 %; share
  and warn. A structure factor on every line always is the exact answer. It adds 9 % to the
  Jacobian of an ordinary Cu doublet (48.1 to 52.5 ms on cpd-2, 34 columns).
- **Open, for Yue: should Kα1 and Kα2 stop sharing altogether?** The generality judge found that
  the cut-off costs more, in esd, than the 0.1 esd the closing stage is held to. At 10⁴ counts in
  the strongest peak the scale of Gd₂O₃ moves by 0.9 esd on Cu Kα, CoO and NiO by 0.6, CeO₂ by
  0.1, and ZrO₂ on Mo Kα by 1.4. The bias does not shrink as counts grow. Exact is one constant
  (`LINE_SHARE_TOL = 0`) and costs the 9 %. It moves the answer of every Kα doublet fit, which is
  a changed default, so it is Yue's. This WP ships 0.5 %, which moves no Cu fit.
- **Le Bail, Pawley and *hkl* phases look up no f′ at all.** Their intensities are not computed
  from atoms.
- **An override stays one pair for every line.** A pair per line would change a stored format.
  Ni held at one pair across Cu Kα and Kβ is wrong in |f|² by 36 %, so the manual says it.
- **The pairs used are recorded** on `Radiation.dispersion`, per phase, line and species. No
  printed table or report shows them.
- **X-ray harmonics stay refused.** The reason given was the shared |F|², which is gone, so the
  message now names the plain `EmissionLine` that works. Lifting the refusal waits for a case.
- **The structure search still scores with line 0's f′** (`solve/moves.py`). It ranks candidates,
  and the Rietveld fit after it uses each line's own.

### What the brief had wrong

It said no Kα doublet splits at 0.5 %. That holds for the Cu doublet. Eight doublets of other
anodes that fitted before now split: V, Cs and La at Cr Kα; Pr and Pm at Fe Kα; Y and U at Mo Kα;
U at Ag Kα. Those fits move towards the exact answer, by at most 0.8 % of a scale and 0.03 Å² of
a Biso. Four doublets that were refused now fit: Eu at Co, Ho at Cu, and Rn and Np at Mo; Eu at
Cu, At at Mo, and Ru and Pu at Ag stay refused, because a line sits inside an edge step of the
table.

It also asked whether the near-edge warning covers a second line. No such warning exists on any
path: `dispersion.near_edge` has no caller, and PR #2524 removes its constant. Cu Kβ lies 74 eV
below the Cu K edge. The Theory page says so, and no warning was built.

## Non-goals

A pair per line in `Dispersion.overrides`; a near-edge warning; X-ray harmonic orders; a
per-line f′ in the structure search.

## Tasks

- [x] The rule: `resolve_lines`, and one |F|² per split line through the forward model, its
      derivatives, the solve cost and the reflection table
- [x] The record on `Radiation`, and a FullProf write that says what it cannot state
- [x] Tests: the cut-off's bound, the one-line oracle, central differences, jax and torch, a fit
      of a simulated truth, and Kα fits held to the bit
- [x] The audit row, the Theory equation, the manual, the schema and release notes

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_line_dispersion.py tests/test_dispersion.py
.venv/bin/python -m pytest tests/test_cross_backend.py -k line_dispersion   # with [jax,torch]
```

Residual and Jacobian bytes of every bundled standard on Cu Kα, and of the single-line ones, equal
`main`'s.

## References

Cromer & Liberman (1970, 1981); Kissel & Pratt (1990). Line wavelengths: NIST SRD 128.

## Handover log

- **2026-12-23** — (written at the close of the session)
