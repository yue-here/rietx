# WP-2348 — resonant contrast: f′ and f″ refined per pattern, per element or per site

Milestone: unscheduled · Status: ⬜
Track: Candidates — named on a use case, not yet on a measurement
Depends on: —
Priority: P3 2026-12-08 — named on a use case with no measurement yet; `Dispersion.overrides` covers the element-wise case with fixed values, and nothing covers per-site or per-valence contrast

## Goal

A joint fit of patterns taken at several energies around an absorption edge
refines f′ (and, where the data can measure it, f″) per pattern, for one
element or for a declared group of sites, while occupancies and the rest of
the structure stay shared. The cation distribution or valence contrast this
measures comes back with esds. Each pattern's specimen absorption is right for
its energy, or a diagnostic says it is not. With no resonant term declared,
every number reproduces bit for bit.

## Context

**Why this WP exists.** On 2026-12-08 a session was asked whether rietx can
analyse resonant scattering: a joint fit of patterns at several wavelengths,
with absorption corrections. The answer checked against the tree at
`2ad1d923` was "partly". The joint fit, per-wavelength f′/f″ and per-pattern
absorption all exist. f′/f″ are never refined, and nothing can give two sites
of one element different values. The session was then asked to scope the
missing part.

**What a fence says.** WP-0504 (closed) listed "Refining f′/f″
(resonant/MAD powder contrast, valence-state determination)" as a non-goal and
a **v2 fence**. ROADMAP's § v2+ list does not carry it, and § v2+ says no WP
files are written behind the fence. This file exists because it was asked
for. Lifting the fence is the maintainer's ruling, so it is task 2's first
question, and no code lands before that ruling.

**What exists (read at `2ad1d923`):**
- `JointRefinement` / `refine_joint` (`src/rietx/joint.py`): one structure,
  one `Instrument` per pattern. By default an `instrument.` path or a `.scale`
  is fitted per pattern and everything else is shared (`Declaration`,
  WP-2300). A pattern's λ refines only when the cell is shared with a pattern
  whose λ is held; the refusal names the count ("2 of 2 wavelengths are free;
  hold one", `docs/docs/reference/joint.md` § Wavelength refinement). That rule
  is the convention this WP's identifiability rule should copy (Rule 5,
  *Convention*).
- `Source.dispersion: Dispersion | None` (`schemas/instrument.py`, class
  `Dispersion`). `table="cromer_liberman"` (Cromer-Liberman with the
  Kissel-Pratt correction, `crystallography/dispersion.py`). `overrides:
  dict[element, (f′, f″)]` gives **fixed** values per **element**, and an
  override also lifts the edge-interval refusal for that element. Each
  pattern's `Source` carries its own overrides, so measured values per energy
  are possible today.
- `f_anom` is resolved once per phase at stage compile (`model/forward.py`
  near line 5884, `resolve_dispersion([a.species …])`) onto
  `PhaseSites.f_anom`. That is a complex array **with one entry per
  asymmetric-unit atom** (`crystallography/structure_factor.py`, line 102).
  So the structure factor can already take per-site values. Only the lookup is
  per element, and ions resolve to their element.
- The structure factor returns the Friedel average ⟨|F|²⟩ = |A|² + |B|²,
  with A summed over f₀ + f′ and B over f″. B ≡ 0 recovers |F|² bit for bit,
  and that constrains the association order in `_orbit_terms` (root
  CLAUDE.md, anomalous scattering).
- A free λ does **not** reach f_anom, by declaration (`model/forward.py` near
  line 3964). That is right for ppm calibration far from an edge. Near an edge
  f′ moves by electrons over ~10 eV, so energy calibration matters there; see
  below.
- One |F|² is shared across a source's emission lines, guarded by
  `dispersion.LINE_DISPERSION_TOL` = 1 % of Z. Near an edge, a lab Kα1/Kα2
  pair fails that guard, so in practice this WP serves single-line
  (synchrotron) sources. Per-line |F|² stays a non-goal.
- Absorption: `Geometry.mu_r` (capillary, Rouse 1970) and `Geometry.mu_t`
  (flat plate, ITC 6.3.3). Each is resolved per pattern from composition by
  `refine._resolve_specimen_absorption` at that pattern's λ (McMaster table,
  `crystallography/attenuation.py`), or declared. Neither is refinable. WP-0504
  kept µ on McMaster rather than deriving it from f″: f″ gives photoabsorption
  only, while µ needs the total cross-section. That fence stands.

**The physics, and the design questions it raises.**
1. *Identifiability.* f′ of element X enters as occ·(f₀(s) + f′), and f₀
   falls with s while f′ does not. In one pattern f′ is separable from
   occupancy and scale only through that s-dependence, which is weak. Across
   energies, with the occupancy shared, the *difference* in f′ between
   energies is what is measured. So at least one pattern's term must be held
   (a table value far from the edge, or a measured one), exactly as one λ is
   held. Whether a fit that frees every pattern's term is **refused** at the
   call (the λ rule's shape) or **reported** through the flat-direction
   machinery (`FLAT_DIRECTION`, an esd of `None`) is for the brief. The
   recommendation is refusal, since the λ rule is the convention and the
   failure is certain rather than data-dependent.
2. *f″ is weakly measured.* It enters only through |B|², so its gradient
   scales with f″ itself. Below the edge it is small and nearly flat. The
   brief decides whether f″ is free beside f′ or held at the table/override
   by default with an opt-in. Kramers-Kronig pairing of f′ and f″ across the
   energy set is a non-goal.
3. *Key: element or site.* Valence contrast (Attfield 1990's case: Fe²⁺ and
   Fe³⁺ on different sites, at an energy between their edges) needs two keys
   for one element. Options: (a) a resonant-group label on `Atom` (default:
   the element), keyed in the instrument-side table; (b) keys by atom label.
   The parameter is a property of (key, energy). Energy belongs to the
   instrument, so the recommended home is the instrument side, e.g.
   `instrument.source.dispersion.terms.<key>.f1` / `.f2`. That path is fitted
   per pattern by default in a joint fit, which is the right default. A key
   naming no site in the structure is refused (Rule 4, *A new API*). The path
   needs no brackets (fnmatch).
4. *Energy calibration.* Near an edge an error of a few eV moves the
   tabulated f′ by electrons. A refined term absorbs that error into its own
   value, so the term is quoted at the declared energy and the report says
   so. A refined λ must still not feed f_anom, which keeps the
   frozen-per-stage contract for discreteness. A refined f′ is a continuous
   column, not discreteness, so that invariant is untouched.
5. *Absorption across the edge.* µ of the absorbing element jumps at the edge
   (Fe K: f″ 0.47 → 3.95 e across the interval, `dispersion.py` docstring,
   and photoabsorption follows f″ by the optical theorem). The McMaster
   estimate is a free-atom table, wrong within tens of eV of the edge, where
   the true µ is the compound's XANES. Proposed: when a pattern's energy lies
   within `dispersion.near_edge`'s window of a key's element and its µR/µt was
   *estimated* rather than declared, the pattern carries a diagnostic naming
   the element, the edge and the declared-µ fix. Kind 3 (Rule 1): the package
   cannot know the specimen's near-edge µ, so it reports and stops. Above the
   edge the specimen fluoresces. Per-pattern background absorbs that, and the
   manual section should say so.

**Seams this touches.** A new derivative path: f_anom becomes θ-derived for
the keys with a term and stays frozen for the rest. That means a new
analytic Jacobian branch with its reach declared (`_column_extras`, root
CLAUDE.md, the invariant on what one parameter name reaches), the traced twin
in `backend/traced.py`, and a new config in `tests/test_cross_backend.py`,
families tied included. First check whether the compiled tier
(`model/compiled.py`, `kernels/`) computes |F|². The 2026-12-08 grep found no
`f_anom` there. If it does compute |F|², a kernel change is a minor wheel
release (compiled rule 2). Also: new names in `help.py` (crossed both ways by
`tests/test_help.py`), `_audit` rows for any new code or default, and a
derived `capabilities()` flag.

**Rule tiers** ([generality § The rule](../milestones/generality.md#the-rule)).
Physics: the Friedel average, the optical theorem, f₀'s s-dependence against
f′'s constancy. Named practice: resonant powder diffraction (Attfield 1990;
Hodeau et al. 2001). New judgement: the identifiability refusal (proposed as
convention, from the λ rule), and the near-edge absorption diagnostic's
window, which reuses `dispersion.near_edge` and adds no number.

**Validation.** No independent measurement is in the tree, and none is named
yet. A candidate is a published resonant powder study with deposited
patterns at several energies, where the cation distribution was measured by
another probe (Mössbauer for Fe valence, for example). The survey (task 1)
looks for one. Until one is named, the topic ships *not yet validated* in
`tests/validation_matrix.py`, and its tests verify (Rule 2): synthetic
recovery, FD against analytic, off state bit for bit, backends agreeing.

**Licensing.** GSAS-II: read its licence before reading any code. FullProf,
TOPAS and Jana are closed: manuals and papers only.

### Inherited

## Non-goals

- Kramers-Kronig derivation of f′ from a measured XANES/µ scan (DIFFKK,
  Cross et al. 1998). The caller brings the values, or refines them.
- DAFS (diffraction anomalous fine structure: per-reflection energy scans).
  That is a different experiment.
- Re-sourcing µ from f″ (WP-0504's physics fence stands), and refinable µR or
  µt (exactly or nearly singular, root CLAUDE.md, absorption).
- Per-emission-line |F|² for a lab source near an edge.
- Anisotropic (tensor) near-edge scattering and forbidden reflections
  (Templeton scattering).
- Anomalous factors above 70 keV ([1925](1925-anomalous-scattering-above-70-kev.md)
  owns that, and its own non-goals hand resonant work elsewhere).
- Neutron resonances (TOF, v2+, #193 rung T-4).

## Tasks

- [ ] Practice survey into `docs/practice.md`: how GSAS-II, FullProf, TOPAS
      and Jana let f′/f″ refine (per atom type, per site, per histogram), what
      they hold by default, and how the resonant powder literature constrains
      the fit (energies chosen, which term is held). Include a search for a
      public multi-energy dataset with an independent cation-distribution
      measurement.
- [ ] A brief to Yue: lift 0504's v2 fence for this or not; the key (resonant
      group or atom label); the parameter's home; f″ free or held by default;
      the identifiability rule (refuse or report). Add a measurement on
      synthetic patterns: occupancy esd against the number of energies and
      their distance from the edge.
- [ ] Schema: the per-key refinable f′/f″ `Parameter`s at the chosen home.
      An empty default, so every earlier file loads unchanged. `help.py`
      entries, `_audit` rows, a derived `capabilities()` flag, the misuse call
      refused with its fix.
- [ ] Forward: f_anom built from θ for keyed sites, frozen for the rest. Numpy
      path, traced twin, compiled tier confirmed or extended. The edge refusal
      is lifted for a key with a term, as an override lifts it today.
- [ ] Jacobian branch with declared reach, against an exact oracle (|F|² is
      quadratic in f′, so check the 100 % step bar and say which applies), and
      a `test_cross_backend.py` config, tied families included.
- [ ] Joint fit: per-pattern by default; the identifiability rule; the
      near-edge absorption diagnostic on the pattern that raised it (the
      placement rule of `reference/joint.md` § Diagnostic placement).
- [ ] Tests: synthetic two-site, three-energy patterns recover the shared
      occupancy and each Δf′ within 2 esd; the off state reproduces every
      golden bit for bit; a fit freeing every pattern's term is refused or
      reported as ruled; a key naming no site is refused.
- [ ] Manual: the Theory tab equation (⟨|F|²⟩ with refined f′, f″) with its
      `*Source:*` line; a "Resonant contrast" section in
      `docs/docs/reference/joint.md`; a worked script under `examples/`.
- [ ] `tests/validation_matrix.py` row: *not yet validated*, unless the survey
      names a dataset.
- [ ] Skill: a reference row for the new term (its path and the hold-one rule),
      and the near-edge diagnostic's row.

## Acceptance

Synthetic recovery and the off-state identity pass. The cross-backend matrix
carries the new branch. The manual builds with the new equation.

```sh
.venv/bin/python -m pytest tests/test_cross_backend.py -q
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m sphinx -W -q -b html docs/docs docs/docs/_build/html
.venv/bin/python -m ruff check src tests examples
```

## References

Recalled, not yet checked against the papers (the survey confirms each):
- Attfield, J. P. (1990), *Nature* 343, 46-49: valence and cation
  distributions by resonant powder X-ray diffraction.
- Hodeau, J.-L. et al. (2001), *Chem. Rev.* 101, 1843-1867: resonant
  diffraction.
- Cross, J. O. et al. (1998), *Phys. Rev. B* 58, 11215: DIFFKK
  (Kramers-Kronig from measured absorption).

In the tree: Cromer & Liberman via FPRIME, with Kissel & Pratt (1990)
(`crystallography/dispersion.py`); Rouse (1970) and ITC Table 6.3.3.1
(`model/absorption.py`); WP-0504 (the dispersion default and its fences).

## Handover log

- **2026-12-08** — created on request, after a session found rietx answers
  resonant scattering only partly (checked at `2ad1d923`). Joint fit across
  wavelengths, per-wavelength f′/f″ and per-pattern absorption exist. f′/f″
  are never refined and are keyed per element. No open WP owns it:
  [1925](1925-anomalous-scattering-above-70-kev.md) is the only open
  dispersion WP, and its non-goals exclude resonant work. Issue search
  ("resonant", "anomalous", "dispersion") found only #792 (→1925), #1467 and
  #193 (neutron). WP-2347 was taken by an open PR, so this is 2348. Next: the
  practice survey, then the brief, whose first question is lifting 0504's
  fence.
