# WP-1925 — anomalous scattering above 70 keV

Milestone: unscheduled · Status: ✅ 2026-12-25 — f′ and f″ reach 200 keV, computed from EPDL2025 cross sections; not yet validated
Track: Candidates — named on a use case, not yet on a measurement
Depends on: — (1532 soft: it words the `dispersion = None` workaround in the skill, and this WP removes the need for it above 70 keV)
Priority: P3 2026-10-08 — a workaround covers it: `Source.dispersion = None` declines the correction; the refusal is loud and the named user (a high-energy synchrotron beamline) has one line to type. The workaround is itself unflagged above 70 keV (see Context), which is why the first task is a measurement and the row is not P4

## Goal

A refinement at a photon energy above 70 keV (λ below 0.177 Å) gets f′ and f″
from a table that covers it, or the refusal names the workaround, and the
choice between the two is made on a measurement of what the correction is worth
there.

## Context

From issue #792 (AlemSnyder, 2026-10-06): the tabulated anomalous scattering
factors stop at 70 keV and many synchrotrons run above 130 keV.

`src/rietx/data/f1f2_CromerLiberman.dat` is the DABAX Cromer-Liberman file
trimmed to 3-70 keV. The header says 70 keV is the upper limit of the original
tabulation, so the limit is the source's and not a trim we chose.
`dispersion.dispersion` raises `ValueError` outside the band
(`crystallography/dispersion.py:181-193`): "wavelength ... (E = 130.000 keV) is
outside the tabulated 3-70 keV band for Si".

The reason for the source is in WP-0504 § Data source. Cromer-Liberman is the
crystallographic reference (International Tables Vol. C, GSAS-II), so a
disagreement with another code is attributable. DABAX's `f1f2_Chantler.dat`
must not be bundled (licence purchased by ESRF, NIST SRD 66). WP-0504 also
notes that xraydb carries a CC0 data dedication for its Chantler tables and
was left out for its sqlalchemy dependency, not its licence; whether those
tables can be extracted and bundled the way `mu_McMaster.dat` was is the open
question here.

**The workaround is silent above 70 keV.** `_dispersion_diagnostics`
(`refine.py:7010`) sizes the neglected correction with the same
`dispersion()` lookup and skips an element whose lookup raises, so at 130 keV
with `Source.dispersion = None` a fit returns no `DISPERSION_NEGLECTED` at all
(measured 2026-10-08, 5d1f5f67: diagnostics `CAPILLARY_OFFSET_UNAVAILABLE`,
`PATTERN_UNDERSAMPLED`). Whatever the table decision is, this diagnostic has
to say something for a wavelength the table does not cover, or the refusal
that was loud becomes a decline that is quiet.

What a replacement table must also supply: the absorption edges above 70 keV.
`dispersion.resolve` refuses a line pair that straddles an edge, and K edges
of Z >= 74 (W 69.5, Pt 78.4, Au 80.7, Pb 88.0, Bi 90.5, U 115.6 keV) fall in
the new range (edge energies quoted from memory; check them against
`dispersion.edges` or McMaster before relying on them).

`data/mu_McMaster.dat` already covers 2-120 keV with a photoelectric column,
and WP-0504's optical-theorem cross-check ties f″ to it
(σ_photo = 2·r_e·λ·f″, agreeing with Cromer-Liberman to 0.04-5 % at Cu Kα).
That gives f″ to 120 keV from a file already shipped. It gives no f′ and stops
short of 130 keV, so it is a partial answer.

### Inherited

- **2026-12-23, from [2005](2005-refine-py-codes-and-literals.md) (PR #2136): the workaround is no longer silent above 70 keV.** `DISPERSION_NEGLECTED` names every element the table holds no value for, with `value = None`, and `OUT_OF_BAND_ESCAPE` says so. This closes task 4 and supersedes § Context's "silent above 70 keV" and the 2026-11-16 note's silence. The table itself is still this WP's.
- **2026-11-16, from [1532](1532-the-skill-passages-a-driving-agent-needed.md): the refusal now names the workaround.** `dispersion.dispersion`'s out-of-band `ValueError` ends on `OUT_OF_BAND_ESCAPE`, which names `instrument.source.dispersion = None` and the overrides, and says that no `DISPERSION_NEGLECTED` then sizes the neglect (the silence above; `test_the_out_of_band_refusal_names_the_way_out` pins it, so the clause changes when this WP makes the diagnostic speak). The "If declining, the `ValueError` also names `Source.dispersion = None`" clause of the task above is therefore done whichever way this WP decides; a table extended past 70 keV moves only the band the message quotes. `io/recipe.py` and `io/projects/fullprof.py` strip the suffix with `str.removesuffix`, the recipe because it has already declined and FullProf because its writer refuses `dispersion = None`: a new caller that re-quotes the error decides the same. The skill carries no separate row (1532's placement table, row 3).
- **2026-11-03, from [2013](2013-stale-text-in-the-code-the-manual-move-found.md) (its owed question 5) and the maintainer's ruling of 2026-11-02.** The ruling is in § Tasks (task 2). The case that raised it is the PowderLine recipe reader at 74.5 keV (λ 0.16642 Å). There the table refuses every element, and `io/recipe.py` (`_decline_dispersion_off_table`) declines dispersion for the whole model with `RECIPE_DISPERSION_DECLINED` at `info`. For W, whose K edge is 69.5 keV, that drops an f″ of about 3 e at 5 keV above the edge. That figure is the lead's estimate from W's photoabsorption cross-section, not a measurement; this tree's table gives W f′ −4.06 e and f″ 0.64 e at 69 keV, below the edge. Many high-energy beamlines run at 60-100 keV, so the band matters well below #792's 130 keV. Two facts measured 2026-11-03 (macOS arm64, worktree venv `[dev]`, tree `27a58e102`), by a probe outside the tree. (1) **`Dispersion.overrides` already carries a fit above the band, but only when every element is overridden.** On LaB6 at 74.5 keV, `compile_model` refuses with no overrides (naming La), refuses with La alone overridden (naming B, whose f′ and f″ are near zero there), and compiles and fits with both. An override skips the lookup per element in `dispersion.resolve`, and one element left to the table refuses the whole model. (2) **Licences, checked 2026-11-03.** NIST's FFAST page states SRD 66 is "© 1995, 1996, 2001 copyright by the U.S. Secretary of Commerce … All rights reserved", so the Chantler tables are not a public-domain US-government work. xraydb's LICENSE places "the database files, data sources, and documentation files" under CC0 "unless otherwise stated", and also says "some of the datasets here do not have clear statements of copyright or license". So xraydb's CC0 does not clear the Chantler data it repackages. Not checked: xraylib (BSD-3) and the provenance of its anomalous factors, and the Elam, Ravel and Sieber (2002) tables. Until this WP lands, the recipe reader's decline and its message stay as they are (the ruling).

## Non-goals

- A Chantler table taken from DABAX or NIST (licence, above).
- Resonant scattering near an edge (`Dispersion.overrides` already takes
  measured pairs).
- Changing the 3-70 keV numbers: every pinned number there stays bit-identical.

## Tasks

- [x] Measure what the correction is worth above 70 keV, before choosing a
      source: the same pattern predicted with `dispersion = None` against an
      independent f′/f″ (gemmi's `cromer_liberman` for f″ as WP-0504 used it,
      and the Kissel-Pratt (1990) high-energy limit that FPRIME 3F applies) at
      80, 100 and 130 keV, for Si, Fe, Pb and U. At 60 keV Si the maximum
      intensity moves by 0.04 % between the default and `None` (2026-10-08,
      Debye-Scherrer, 5d1f5f67); the heavy elements are the question.
      *Done 2026-12-25*: § What the correction is worth.
- [x] Decide the source. **Ruled by the maintainer 2026-11-02: extend the
      table past 70 keV from a permissively licensed source**, so declining
      above 70 keV with a better message is no longer an option. The choice
      left is which source, recorded with task 1's numbers and a licence
      checked per file: the optical-theorem f″ from McMaster (to 120 keV)
      plus an analytic f′, xraylib, the Elam tables, or another. xraydb's
      Chantler extract is out unless NIST's terms are cleared (Inherited,
      2026-11-03). *Done 2026-12-25*: § The source.
- [x] If a table is added: bundle it with an ATTRIBUTION.md entry and a header
      stating its status (the wheel rule in root CLAUDE.md § Licensing), extend
      the band, keep the 3-70 keV rows bit-identical, and keep the edge guard.
- [x] *Done 2026-12-23 by WP-2005 (PR #2136), with WP-1532's half on the `ValueError`.* Either way: `_dispersion_diagnostics` says "off, and not sizeable at
      this wavelength" for an element outside the table, instead of skipping
      it. If declining, the `ValueError` also names `Source.dispersion = None`,
      so the person who hits it at 130 keV is not sent to the source.
- [x] Tests (unit/property; the 70 keV boundary both sides; an edge inside the
      new range is refused) + obs/calc/diff PNGs to `tests/output/` if a
      fixture is fitted.
- [x] Skill: the routing or reference row an agent driving rietx needs from
      this WP, or "none" and why (1532 owns the workaround wording).
      *Done*: the `RECIPE_DISPERSION_DECLINED` row is rewritten. No other row is owed, since the refusal
      names its own way out.

## The source

Each candidate's licence was read in its own file or on its publisher's page on 2026-12-25. Differences are over
Z = 3-98 and leave out 3 % in energy around an edge. "Kissel" is the S-matrix calculation of Kissel (2000), the
reference above 70 keV. Its file states no licence, so it is quoted in a test and not shipped.

| candidate | licence, as stated | range | against Cromer-Liberman, 5-70 keV | above 70 keV, against Kissel | verdict |
|---|---|---|---|---|---|
| EPDL2025 photoelectric cross section, turned into f″ and f′ here | "The EPICS library is provided under the terms of the Creative Commons license", linked to CC BY 4.0 (<https://nuclear.llnl.gov/EPICS/>) | all | per-element worst: median 0.052 e in f′, 2.8 % in f″ | f″ ≤ 1.1 %; f′ ≤ 0.23 e to U | **taken** |
| EPDL2025's own f′ and f″ | the same | all | f″ off by up to 59 % | not pursued | misses its own cross section |
| `gemmi.cromer_liberman` | MPL-2.0 | Z ≤ 92 | the same numbers | f″ ≤ 2.9 %; f′ wrong by tens of electrons and more from Z = 79 (Pb at 100 keV: −32.8, Kissel −1.67) | breaks at the K edges |
| EPDL97 through DABAX | the repository is MIT; the file states none | all | not compared | f″ ≤ 1.8 %, f′ ≤ 0.071 e | licence |
| Kissel's tables through DABAX | none stated | all | not compared | the reference | licence |
| Sasaki, KEK Report 88-14 | none; asks for citation | 4-124 keV | relativistic term uncorrected | breaks near the heavy K edges | licence |
| Windt/Henke through DABAX | none stated | to 100 keV | not compared | not compared | licence |
| Brennan-Cowan through DABAX | the file states none | to 70 keV | not compared | none | range |
| McMaster (shipped for absorption) | as shipped | to 120 keV | f″ only | f″ only, and no Z 84, 85, 87-89, 91, 93 | no f′ |
| xraylib | BSD | all | not compared | its f′ and f″ are EPDL97's | a repackaging |
| Elam, Ravel & Sieber through XrayDB | CC0 "unless otherwise stated", and "some … do not have clear statements" | all | cross sections only | needs the same integral | licence less clear than EPDL2025's |

f″ is the optical theorem on the cross section. f′ is its Kramers-Kronig integral, subtracted once at 70 keV, where
the constant is the shipped Cromer-Liberman value. Both sides therefore carry the Kissel & Pratt (1990) high-energy
limit that the shipped table has, E_tot/mc² with coefficient 1 where Cromer and Liberman had 5/3. Method, input
hash and checks: `tools/anomalous_high_energy/README.md`.

**The join.** f′ has no step for any element. f″ of the two sources differs at 70 keV by at most 0.050 e (Cf), and by
0.032 at U and 0.019 at Pb. The first grid interval takes it up. On |f|² at low angle that offset is 1.3e-5 at U. A PbO
pattern does not step (`test_a_lead_oxide_pattern_does_not_step_across_70_kev`). No row at or below 70 keV changed.

**The range.** 3 to 200 keV. Past it the refusal names `dispersion = None` and the overrides, as before. Twenty-four
elements have a K edge between 70 and 200 keV (Re 71.7 keV to Cf about 135). A wavelength within 0.2 % of one is
refused, and an override lifts that. The guard between emission lines needs no change: since WP-2416 it is 0.5 % of Z.

**The check.** In `tests/test_dispersion_high_energy.py`: Kissel's values for a sample of elements from 80 to 150 keV
(worst 0.098 e in f′, U at 150 keV; 0.005 e in f″), GSAS-II's printed values at 74.5 keV for La, W and Mn, and
McMaster's cross sections to 120 keV (worst 3.5 %). All are calculations or compilations, so they verify. The range is recorded *not yet
validated* in `tests/validation_matrix.py`.

## What the correction is worth

Change in |f|² at sinθ/λ = 0 when f′ and f″ are applied:

| | 80 keV | 100 keV | 130 keV |
|---|---|---|---|
| Si | −0.11 % | −0.14 % | −0.17 % |
| Fe | +0.02 % | −0.14 % | −0.27 % |
| Pb | −5.4 % | −3.7 % | −1.9 % |
| U | −3.6 % | −4.9 % | −4.2 % |

On the committed PowderLine cathode recipe (74.5 keV, tungsten in the second phase) the correction raises that
phase's scale 6 % and moves the ratio of the two scales from 4.85 to 4.67. TOPAS's ratio is 4.51. Rwp goes from 7.328 % to
7.291 %, and each cell parameter moves by under 0.1 esd.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_dispersion.py tests/test_acceptance_dispersion.py
.venv/bin/python -m ruff check src tests examples
```

A model at 130 keV either predicts with a stated f′/f″ or raises a message that
names the workaround, and the 3-70 keV tests are unchanged.

## References

- Cromer, D. T. & Liberman, D. (1970), J. Chem. Phys. 53, 1891; Cromer (1983),
  J. Appl. Cryst. 16, 437.
- Kissel, L. & Pratt, R. H. (1990), Acta Cryst. A46, 170-175.
- Chantler, C. T. (1995), J. Phys. Chem. Ref. Data 24, 71 (read before any
  claim is made about its range).
- Kissel, L. (2000), Radiat. Phys. Chem. 59, 185-200; Kissel, L., Zhou, B., Roy, S. C., Sen Gupta, S. K. &
  Pratt, R. H. (1995), Acta Cryst. A51, 271-288.
- WP-0504 (the table decision), WP-0305 (McMaster), WP-1532 (skill wording).

## Handover log

- **2026-12-25** — f′ and f″ reach 200 keV, on branch `dispersion-high-1225` off
  `stack/2026-12-25-c4aacd-16`, by a ghostshift runner. The ghostshift lead opens the PR.

  *Done.* `data/f1f2_EPDL2025_high.dat` (136 kB; the wheel goes from 8 243 353 to 8 290 728 bytes) is read
  after the Cromer-Liberman file, and every consumer goes through the same lookup. The recipe reader no longer
  switches the correction off at 74.5 keV. A CIF names which table its f′ and f″ came from.

  *Settled by Claude, checked blind by a `decision-check` agent, which reached the same three picks. The check was not
  fully blind: it met the generator script in the tree.*
  1. f′ above 70 keV is rietx's own calculation and not a published table. *Grounds:* the ruling of 2026-11-02 asks for
     a permissive source, and no permissive table of f′ passed the comparison above. *Alternative:* EPDL97 through
     DABAX, once its owners state a licence.
  2. The table stops at 200 keV. *Grounds:* it covers the beamlines in #792. *Alternative:* the cross sections reach
     further.
  3. `Dispersion.table` keeps its one word, `"cromer_liberman"`, for the joined table. *Grounds:* a new word would make every
     stored model that uses the old one refuse above 70 keV. *Alternative:* a second member.

  *Generality review* (`RECIPE_DISPERSION_DECLINED`): the row's evidence and advice were corrected and a test added.

  *Open, for the maintainer.* A recipe whose wavelength falls on one element's absorption edge loses the correction for every
  element, at `info`, where a direct fit refuses. The behaviour is older than this WP, and the ruling of 2026-11-02 held it
  until now. It covers 0.4 % of energy around each edge. The choices are to refuse as a direct fit does, or to keep it.

  *Next.* A measured pattern above 80 keV of a weighed mixture with a heavy element would validate the range.

- **2026-11-03** — the maintainer ruled the direction: the table is extended
  past 70 keV from a permissively licensed source, and the recipe reader's
  decline stays unchanged until then. WP-2013 asked for a new WP, and this
  one already owns the work, so the ruling was folded here rather than filed
  twice. Task 2 now carries the ruling. The Inherited note carries the
  74.5 keV recipe case and two findings: `Dispersion.overrides` already gets
  a fit past the band when every element is overridden, and NIST's Chantler
  tables are copyrighted, so xraydb's CC0 does not clear them. Recorded in
  PR #1369, a ghostshift runner's branch carrying the 2026-11-02 rulings.

  *Next.* Task 1 is unchanged and comes first: measure what the correction is
  worth at 80, 100 and 130 keV. Then pick a source among the permissive ones.

- **2026-10-08** — created, from the 2026-10-08 issue triage (issue #792).
  Checked against the tree at 5d1f5f67: a Si model at 71 and 130 keV
  (Debye-Scherrer, `repro-792.py`) raises "outside the tabulated 3-70 keV
  band"; at 60 and 69 keV it predicts; with `Source.dispersion = None` all
  four energies predict, with no `DISPERSION_NEGLECTED` at 130 keV (the one
  silence). No open WP owns it: WP-1532 words
  the 70 keV workaround in the skill and does not touch the table, and
  WP-0504 shipped the table with 70 keV as the source's limit.
