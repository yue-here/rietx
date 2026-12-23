# WP-2343 — disordered pore content as a model term, for the solve cost and the fit

Milestone: unscheduled · Status: ✅ 2026-12-23 — form A built: the manual section and the skill paragraph name the route (PR #2163), and the difference-map step names `rx.fourier_maps` (PR #2134)
Track: Data and metadata in, a structure out
Depends on: — (1997 soft: the solve cost the term would also enter)

## Goal

A porous solid's disordered guests or solvent have a term with few
parameters that enters both the Rietveld model and the direct-space solve
cost. It refines to zero within its esd on a guest-free pattern, and recovers a
known guest density on a simulated framework.

## Context

From issue #2072 (mustachefeeling, 2026-12-07), a proposal with three
candidate forms and no code. The reporter will survey the literature first and
read no other program's source.

**Checked against the tree at `be05e4760`.** No model term carries pore
content. The report already names its signature: Layer 1's pore-proxy
scenario reads a low-angle intensity deficit as possible "un-modelled
scattering contents (guest or pore species, …)" (`report/layer1.py`), and
`solve/chemistry.py` documents a composition gate that tolerates "a framework
with its pore contents left out". So the report says the term is missing, and
this WP would let the fit model it.

**The forms the issue compares:**
- (a) pseudo-atoms or smeared density at chosen pore centres, with refined
  occupancy and a large isotropic displacement. Recalled as common practice
  in powder work on MOFs and zeolites (not checked).
- (b) a solvent-mask correction: the structure factor of a uniform density
  filling the voids the framework leaves, with a scale and a smearing B. The
  single-crystal origin is van der Sluis & Spek (1990), *Acta Cryst.* A46,
  194-201 (BYPASS, later PLATON's SQUEEZE). PLATON is closed: paper only.
  cctbx's masks are BSD-licensed, to confirm at the start.
- (c) a broad background component tied to a pore length scale, for content
  that is not periodic at all. It would be an `Instrument.extra_components`
  member (root CLAUDE.md: an additive non-Bragg term is a member, never a new
  field), whose six-clause contract applies.

**What a new topic owes** (DESIGN-RULES.md Rule 4): a test that verifies it
lands with the code; an independent measurement named before the code is
written, or the topic recorded not yet validated; its equation in the manual's
Theory tab with its source; its off state reproducing every earlier number.

**Open questions from the issue**, to settle under the decision funnel:
the form; whether the void is recomputed from the current model during a
search (the cost then moves as the search moves) or fixed from a declared
framework; how the term enters the Pawley floor comparison, and how the guest
electron count is reported with its esd. A new model term is new physics on
the main refinement surface, so the chosen form comes to Yue as a brief.

### Inherited

## Non-goals

- Ordered guests, which are atoms or rigid bodies like any other.
- Total scattering or a PDF treatment of the pore contents (v2+, #192).

## Tasks

- [x] Practice survey: TOPAS, GSAS-II, FullProf and the literature on guest
      and solvent density in powder refinement, and the single-crystal mask
      methods; into `docs/practice.md`
- [x] A brief to Yue choosing the form, with the survey and a measurement on
      a simulated framework
- [x] ~~The term in the forward model, its Jacobian columns and a
      `test_cross_backend.py` row; the off state reproduces every number~~ —
      **dropped under form A (2026-12-10)**: the content is an ordinary atom
- [x] ~~The term in the solve cost, with the Pawley floor comparison settled~~ —
      **dropped under form A**: a pore centre on a fixed position already
      enters the cost as held content; the free-coordinate case is WP-1997's
      (its `### Inherited`), and the Pawley floor needs no change (2026-12-09)
- [x] ~~Tests: a simulated framework with a known guest density recovers the
      framework atoms and the guest scale; the null arm~~ — **dropped under
      form A**: no new code to verify
- [x] ~~The equation in the manual's Theory tab with its `*Source:*` line~~ —
      **dropped under form A**: no new equation
- [x] Manual: a paragraph on the route (scale from high angles, a difference
      map, a partly occupied large-B atom), citing McCusker et al. (1999) § 6
- [x] Skill: a concise row naming the route. The Layer 1 pointer is dropped
      (2026-11-04 ruling, per the 2026-12-10 entry)
- [x] After PR #2134 (WP-1901) merges: name `rx.fourier_maps` as the map
      step in the manual paragraph and the skill row (done inside PR #2134, 2026-12-23)

## Acceptance

Superseded in part 2026-12-10, under form A: the arms and the validation
row belonged to a new term. The manual builds clean, and the skill and docs
tests pass.

```sh
.venv/bin/python -m sphinx -W -q -b html docs/docs docs/docs/_build/html
.venv/bin/python -m pytest tests/test_manual.py tests/test_manual_api.py tests/test_skill.py tests/test_docs_consistency.py
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #2072. van der Sluis, P. & Spek, A. L. (1990), *Acta Cryst.* A46, 194-201.
- `report/layer1.py` (the pore-proxy scenario), WP-1997 (the solve cost).

## Handover log

- **2026-12-10 (build)** — form A built: the manual and the skill name the route. PR #2163.

  A user or an agent who meets disordered guests or solvent in a framework's pores now finds
  what to do. The manual explains why the content belongs in the structure factor rather than
  the background, and gives McCusker et al.'s order of work: the scale from the high-angle
  reflections, a difference map, then a partly occupied atom with a large Biso. It warns that
  the guest's electron count depends on that Biso, and no esd includes the error. No model
  code changed. The difference-map step names no rietx function yet, because `rx.fourier_maps`
  arrives with PR #2134.

  *Done.* Manual: `docs/docs/concepts/parameters.md` § Disordered content in the pores of a
  framework (cites `mccusker1999` §6 for the recipe, §7 for the scale-occupancy-B
  correlation), a row in `concepts/report.md`'s symptom table, the concepts index line. Skill:
  one paragraph under `references/judging.md` § "§4b — the worked example that stops at GoF
  2.97", where the report's "un-modelled scattering contents" example already sits, so an
  agent grepping that phrase lands on it. +465 B, 1161 B left under the budget. Copies
  re-synced. Tasks for a new model term struck as dropped under form A; Acceptance rewritten
  for a docs change. The Layer 1 pointer was not built (2026-11-04 ruling).

  *Citation check.* McCusker et al. (1999) read through paper-reader (Zotero `YWSBLSIS`,
  born-digital text): §6, "Completing the structural model", says the low-angle intensities
  of a zeolite are "particularly sensitive to the presence or absence of nonframework
  species", to take the scale from the high-angle reflections and hold it, and to locate the
  missing atoms with a difference Fourier map. §7 says scale, occupancy and thermal parameters
  are highly correlated. §6 does not itself say "large B". That part rests on the programs'
  practice in `docs/practice.md`, so the manual attributes only the order of work to the paper.

  *Measured* (rietx `[dev]`, darwin/arm64): sphinx `-W` build clean; `test_manual.py`, `test_manual_api.py`, `test_skill*.py`, `test_docs_consistency.py` and `test_gui_manual.py` 402 passed, 1 skipped, rerun on the final tree; ruff clean; Vale as CI runs it, 0 errors, and 0 warnings on the three changed pages; `tests.reader_output` exit 0, unchanged. No test added and no code changed, so no fast or full suite ran.

  *Generality* (the `generality-review` judge on the skill paragraph, condensed). Verdict
  `weak`: the route holds at tier 2 (McCusker §6 and the programs' practice), but the row held
  the scale with `ref.hold` and never released it, and "start at a symmetry-fixed cage centre"
  had no source beyond this WP's own simulation (Rule 3). Both taken: the row now says to
  `ref.unhold` the scale once every guest site is in, and the cage-centre start is gone from
  the row and the manual. Its third point, that the map step names no call, is the open task
  below. It could not confirm §7 from the survey. §7's sentence was read in the paper here
  (p. 11 of the PDF: "The scale, the occupancy parameters and the thermal parameters are
  highly correlated with one another").

  *Settled by Claude.* (1) The manual section goes in `concepts/parameters.md`, beside Humps,
  and not in a guide. A guide needs a script in `examples/guides/` that runs, and form A adds
  no code to run. The page already contrasts Bragg content with the background. (2) The
  manual quotes no number from the 2026-12-09 simulation, since nothing on the tree reproduces
  it. It states the mechanism and the citation. Alternative: quote the 273(9) against 200
  electrons. (3) The skill paragraph extends §4b's worked example and adds no routing row to
  `SKILL.md`, whose body is over its budget. The example already carries the phrase the report
  prints.

  *Gotchas.* WP-1997's `### Inherited` note from 2026-12-09 still says the pore-centre case
  "waits on Yue's choice of form". The answer is form A. It was not edited here, because
  PR #2108 rewrites that section and the edit would conflict. Update it once #2108 merges.

  Next: once PR #2134 (WP-1901) merges, name `rx.fourier_maps` as the map step in the manual
  section and the skill paragraph, linking its reference page; that is the last open task.
  Then the WP closes.

- **2026-12-10** — the form is settled: option A (a ghostshift runner's decision-funnel pass,
  no code). Settled by Claude under Rule 5 *Direction* ("nothing is built before a case
  needs it") and *Practice*: every program offers a partly occupied large-B atom (McCusker
  et al. 1999, § 6), and no real pattern yet separates A from the smeared sphere. A puts
  nothing new on the model surface, so the routing to Yue in the 2026-12-09 entry was
  Claude's and not a ruling. A blind `decision-check` agreed (clear call). It added two facts
  the next session must carry. First, A's map step uses `fourier_maps`, reachable only as
  `rietx.solve.fourier` until WP-1901 (PR #2134) makes it public, so the manual paragraph
  waits on that PR or names the module. Second, the standing ruling of 2026-11-04 removes a
  warning read off the residual that suggests an opt-in correction. So the Layer 1 pointer
  in the plan above is dropped, and the route lives in a concise skill row and the manual.
  The smeared sphere comes back to Yue when a real guest-loaded pattern with an independent
  loading shows the atom's count missing and the sphere's landing. Next: the skill row and
  the manual paragraph.

- **2026-12-09** — survey and measurement done; the form waits on Yue (brief below). PR #2127.

  The survey and a simulated framework now answer what the form choice turns on. Every
  program models disordered pore content in the structure factor, and the form all of them
  offer is a partly occupied atom with a large B, which rietx can already do. No powder
  program offers a solvent mask, and no powder paper read uses one or a smeared-sphere
  scatterer for a guest. On a simulated zeolite, leaving the guest out of a full-range fit
  makes it unusable (scale 5× low, every framework B negative). Excluding the low angles
  rescues most of it but leaves one framework O 4-5 esd off. Each form recovers the guest's
  electron count only to within −15 % to +81 %, while its esd claims 3-6 %. No model code was
  written: the form decides it.

  **Brief for Yue: the form of the pore-content term**

  1. *The decision.* Which form, if any, rietx builds for disordered guests or solvent in a
     framework's pores. It goes to you because it is new physics on the main refinement
     surface, it would put a new kind of scatterer and its name on that surface, and the
     WP routes the form to you.
  2. *Why it matters.* A MOF or zeolite holds water or solvent in its cages, disordered from
     cell to cell. Averaged over the crystal, that content is a smooth cloud of electron
     density centred in each cage. It repeats with the lattice, so it adds to every Bragg
     reflection's structure factor. A smooth cloud scatters mostly at low angle, where it
     partly cancels the framework's own scattering. A fit that leaves it out sees low-angle
     peaks too strong and must distort something else. Measured on a simulated pure-silica
     LTA zeolite (Cu Kα, 4-90° 2θ, 200 guest electrons in the large cage), a framework-only
     fit over the whole range lands with the scale at 0.19 of its true value, the Si B at
     −5.4 Å² (true 0.8) and GoF 12. Today's workaround excludes 2θ < 15°. It brings the scale
     within 4 % and the B values within their esds, but GoF stays 2.3 and one O coordinate
     sits 4 esd off (0.044 Å). With water in both cages GoF is 4.4 and one O is 5 esd off
     (0.15 Å). A user of porous materials sees a plausible framework with a few positions
     quietly wrong, and no guest count. Importance: moderate. It touches only porous
     frameworks, and the workaround exists (P3).
  3. *Aim.* My reading: the framework's geometry comes out unbiased, and the user gets a guest
     electron count to compare with TGA or an isotherm. For an agent, Layer 1 already reports
     "un-modelled scattering contents (guest or pore species)" and needs a next call to name.
  4. *Options.* Dropped: a background term (settled below; it cannot change Bragg
     intensities) and GSAS-II's Babinet correction (its own help limits it to protein
     solvent).
     - **A. Nothing new in the model.** Document the route that exists. A difference Fourier
       map (`rietx.solve.fourier.fourier_maps`, WP-1901) shows where the density is. An O
       atom on that site with free occupancy and a large B models it. Measured: GoF 2.7, the
       framework within 3.4 esd, and a guest count of 273 ± 9 electrons against 200 (+37 %).
       With water in both cages, two such atoms give 415 against 240 (+73 %). Cost: a skill
       row and a manual paragraph. Fully reversible. In a search, a `FreeSite` on a position with no free coordinate
       is held (`solve/moves.py:262`). So a pore centre on such a position (the cage
       centres in LTA are) already enters the solve cost as fixed content, at the occupancy
       and B the caller declares. A centre with a free coordinate would move.
     - **B. A smeared-sphere scatterer.** A new scatterer kind: n electrons spread uniformly
       over a sphere of radius R, placed on a site, with form factor
       n·3(sin x − x cos x)/x³, x = 4πR·sinθ/λ. n is linear, so its esd is exact. FullProf
       (`SPHS`), GSAS-II (spinning rigid body, its L = 0 shell) and FOX (`ScatteringPowerSphere`)
       each ship an equivalent. Measured on the structure factors below 40° 2θ: misfit 0.20
       against the Gaussian atom's 0.34, and a count 13 % low against 44 % high. That edge
       is partly built in, because the simulated guest is itself a set of balls. Cost: a
       scatterer kind through the structure factor, its Jacobian columns, a cross-backend
       row, a Theory page and a help entry. It enters the solve cost as a fixed term. Cheap
       to remove before a release.
     - **C. A flat solvent mask.** Uniform density k filling the voids the framework leaves,
       smeared by B. Standard in macromolecular refinement (cctbx, every MX program); no
       powder program offers it. Measured: the count depends on the probe radius that
       defines the void, 245, 287 and 362 electrons at 1.4, 1.2 and 1.0 Å (true 200). It
       also fills cages the guest does not occupy. Cost: the largest. A gridded mask and its
       transform, plus a rule for when a search recomputes it (cctbx recomputes after a
       0.1 Å mean shift; no search code computes a mask).
  5. *Practice* (`docs/practice.md` § Disordered guest or solvent in a framework's pores,
     checked source or manual unless marked). Every program offers A. McCusker et al.
     (1999, § 6) give the zeolite recipe: set the scale from high angles, read the low-angle
     misfit in a difference map, add partly occupied sites. MOF gas-loading work locates the
     guest and refines it as atoms or a rigid body (Carrington et al. 2014, read through a
     summary). B exists in three programs, each documented for rotating molecules and
     fullerenes; no powder guest paper read uses it. C is macromolecular and single-crystal
     practice and has not moved to powder work. No source reports a guest count with an esd.
  6. *Recommendation.* A now, and B when a real pattern needs it. A lean. The crux is
     whether a Gaussian atom's shape error matters on real guests. Practice says people
     refine real guests with atoms, several where one is not enough. My measured advantage
     for B comes from a simulated guest built in B's own shape, so it cannot settle the
     crux. C loses on two counts: no powder practice, and a count that moves 48 % with a
     probe radius nobody measures. What would flip me to B: a real guest-loaded pattern with
     an independent loading (TGA or an isotherm) where the atom's count misses and the
     sphere's lands. Whatever the form, the report should say the count depends on the
     form, since the spread between forms is more than ten times the esd.

  *Done.* Claimed (draft PR). Survey: three agents (Rietveld programs; solve codes and
  macromolecular masks; powder literature) into `docs/practice.md`, with GSAS-II's Babinet
  lines and help text checked at their lines by the lead. Measurement scripts in the
  runner's scratch, not committed: `lta_sim.py` (fits), `fcompare.py` (structure-factor
  shapes), `summ.py`.

  *Measured* (rietx `[dev]`, darwin/arm64, 2026-12-09). Framework: pure-silica LTA,
  Pm-3m, a = 11.867 Å, Si-O 1.59-1.60 Å. Guest: 150 random O sites in a 3.9 Å ball at
  the large-cage centre, ×48 by symmetry, B 20 Å², 200 electrons; the "both" case adds
  40 electrons in a 1.5 Å ball in the small cage. Poisson counts, strongest peak ~3.5×10⁴.
  | Fit | GoF | scale/true | Si B (0.8) | worst framework coordinate | guest electrons |
  |---|---|---|---|---|---|
  | framework, full range | 12.1 | 0.19 | −5.4 | 1.6 esd | — |
  | framework, 2θ ≥ 15° | 2.31 | 1.04 | 0.97(15) | 4.2 esd | — |
  | + O pseudo-atom, occ and B free | 2.73 | 0.98 | 0.65(18) | 3.4 esd | 273(9) vs 200 |
  | + pseudo-atom, B held at 300 | 3.44 | 0.88 | 0.11(22) | 2.2 esd | 201(3) vs 200 |
  | both cages, 2θ ≥ 15° | 4.39 | 0.98 | 0.67(32) | 5.2 esd | — |
  | both cages, two pseudo-atoms | 2.54 | 1.07 | 1.21(18) | 2.8 esd | 415 vs 240 |
  Guest-free pattern: every framework parameter matches the framework-only fit. With the
  pseudo-atom's B free its occupancy is 0.35 ± 12 (2.8 ± 96 electrons) and B 1746 ± 19000 Å².
  With B held at 300 Å² it is 0.23 ± 0.27 electrons. The guest's rms structure factor is 0.53
  of the framework's below 15° and 0.08 above. Structure-factor fits below 40° (misfit is
  the rms difference over the rms guest F): Gaussian atom 0.34, sphere 0.20, mask 0.26-0.40
  over probe 1.4-1.0 Å; both cages 0.29, 0.18, 0.45-0.51.

  Gates: fast suite 17371 passed, 497 skipped, 31 xfailed (`[dev]`, darwin/arm64, beside other
  sessions' suites, so its 16 min wall is not a timing); `test_docs_consistency.py` 64 passed, 1
  skipped; ruff clean; Vale 0 errors. This branch adds no test.

  *Settled by Claude* (blind-checked; see the PR). (1) The null arm, "refines to zero within
  its esd", runs with the form's width held. With it free the arm passes with a 96-electron
  esd, which tests nothing (measurement; Hartmann et al. 2011 on fixed guest ADPs). The checker
  added two points, both taken: keep the all-free run as a second assertion that the fit
  reports the degeneracy (its esd, or `FLAT_DIRECTION`), and give the held width a source and
  a `Chosen:` tag. It is a test protocol. Whether users get the width held belongs to the form.
  (2) A background term is dropped from the form choice. It cannot move relative Bragg
  intensities, the signature the issue names, and GSAS-II and FullProf both keep it as a
  separate background term for amorphous content. A broad non-Bragg component already
  exists as the `hump` member of `Instrument.extra_components`, so (c) needs no WP now. (3) The Pawley floor needs no change. It is the minimum over free
  per-reflection intensities, so it already holds whatever the guest scatters, and a
  Bragg-type term changes only χ²(F) above it (`solve/cost.py`'s docstring).

  *Gotchas.* The fixed-B row recovers 201 electrons only because 300 Å² happens to suit
  this guest. Holding B makes the count as good as the guess, so the count's error comes
  from the width parameter, in every form. Mike's
  fork has a branch `wp2072-srm660c-cert-quotes`: that is WP-2072, unrelated to issue
  #2072. `fourier_maps` is reachable only as `rietx.solve.fourier.fourier_maps` and is not
  in the manual.

  Next: Yue picks A, B or C. Under A, the WP shrinks to a skill row naming the route, a
  manual paragraph, and the Layer 1 scenario's suggestion pointing at it; the solve half
  is the case of a pore centre with a free coordinate, noted in WP-1997's `### Inherited`. Under B or C,
  the remaining tasks stand as written, starting with the forward-model task.
- **2026-12-08** — created, from the 2026-12-08 issue triage (issue #2072).
  Checked against the tree at `be05e4760`: no model term carries pore content;
  Layer 1's pore-proxy scenario and the solver's composition gate both name
  the gap. No open WP owns it: WP-1997's tasks are the solver's machinery, and
  no other open WP adds a scattering term for disordered content. Next: the
  survey.

- **2026-12-23 (close)** — the map step names `rx.fourier_maps`. Done inside PR #2134, so Yue reviews no second PR: `docs/docs/concepts/parameters.md` step 2 names the call and links the reference page, and the `references/judging.md` paragraph names it. A time-of-flight bank is not covered: `fourier_maps` reads `structure_intensity_partition`, which refuses a bank on main, and the reference page already says so. When a bank works, that one line of the page changes.
