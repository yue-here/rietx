# WP-1911 — the foreign writers state what the other program reads: the setting, the scale, the free set

Milestone: unscheduled · Status: 🔄 2026-12-26 — every foreign writer names or refuses what its file leaves out (#2582, PR #2628), every project reader names what an import leaves out, and a TOPAS file carries a texture; C-f (the magCIF parent record) is PR #2224, a draft until WP-1918's I-c; Parts B-D wait on the maintainer's decisions
Track: Coming from another code
Depends on: — (#713 soft: the P1 restatement Part D builds on)
Priority: P3 2026-12-01 — was P2: #1853's silent wrong file is fixed by PR #1930; the rest waits on the maintainer's decisions

## Goal

A file written by `write_topas_inp`, `write_fullprof_pcr`, `write_gsas_exp`
or `write_gsas2_phase_cif` is checked against how the program it is for reads
it, not only against rietx's own reader. It states the crystal rietx fitted or
refuses by name, it says what scale it states, and it can free what the fit
freed. The `.pcr` refusals that exist only because a convention was never
measured are measured and lifted, and a magnetic phase has a route to TOPAS
beyond a hand-written P1 list.

## Context

### Why one WP: the round trip cannot see any of this

`src/rietx/io/CLAUDE.md` § Project writers: "A writer is its own reader's
inverse and its acceptance is the **round trip**". Every writer here passes
it. WP-1527 (closed 2026-10-04) found the first fact the round trip cannot
see: GSAS-II read `7Li` as hydrogen while rietx read its own file back
correctly. It answered with an **oracle**: a test that reads the written file
by the other program's *measured* rule, held first to the measurement table
it implements (`tests/test_projects_fullprof.py`,
`test_the_fullprof_oracle_reproduces_the_measured_lookup`). Five issues from
one contributor (mustachefeeling), all filed 2026-10-05 from an exporter
benchmark that ran TOPAS 6, FullProf.2k 8.50 and GSAS-II 5.6.3 as black
boxes, are that gap for four more facts: the setting (#716), the scale and
the free set (#722), the terms the `.pcr` writer refuses (#723), and the
magnetic route (#721, with #715's loop). The rulebook rule this WP adds is
WP-1527's oracle, generalised: for each fact two programs can read
differently, the writer's test reads it the target's way.

### The shared primitive: a phase restated in another setting

No structure-level setting change exists at `32ef5a6`: only
`MagneticGroup.transformed` (`crystallography/magnetic/operators.py:534`,
group level) and the superspace one. Three parts need the same thing: Part A
(write an `R … :R` phase as its hexagonal-axes equivalent), Part C item 4
(origin choice 1 restated as choice 2) and Part D (a magnetic phase at its BNS
standard setting). It is an exact change of basis applied to the cell, the
coordinates, an anisotropic U (a tensor, transformed on both sides, which is
where root CLAUDE.md's Rᵀ-versus-R clause bites), a moment (an axial vector)
and the operators; a Stephens block or restraints are refused, as PR #713's
`restate_phase_in_p1` refuses them. That clause's trap applies here too: every
count passes under the wrong action, so the test is `predict()` on the
restated phase against the original (PR #713 reports 1e-12 that way for P1),
never a multiplicity or a DOF count.
The obverse hexagonal ↔ rhombohedral matrix is *International Tables* A,
Table 5.1.3.1.

### Part A — the setting (#716, a bug)

A `.pcr` has no axis or origin suffix. `write_fullprof_pcr` writes `R -3 c`
beside a rhombohedral cell (a = b = c, α = β = γ) because its own reader
picks `:R` from that metric (`normalize_space_group`, `fullprof.py:1038`,
`_is_rhombohedral_metric` at `:1016`). That rule was written to "close a gap"
(`tests/test_projects_fullprof.py:1833`; every corpus R phase is hexagonal),
never measured against FullProf, and
`test_write_fullprof_pcr_round_trips_both_r_lattice_axis_choices` pins it.

*Measured by the reporter* (FullProf.2k 8.50, `.out`): the phase `R -3 c:R`,
a = 5.4226 Å, α = 55.2757° comes out as `Direct cell parameters: 5.4226
5.4226 5.4226 90 90 120`, V = 138.087 Å³, a different crystal; `R -3 c R`,
`R -3 c :R`, `R -3 c :H` and `R -3 c H` are each "illegal". GSAS-II 5.6.3's
`add_phase` refuses `write_gsas2_phase_cif`'s file: "Numbers of symmetry
elements from input (12) does not match GSAS-II's list (36)". TOPAS 6 accepts
`space_group "R -3 c:R"` with the rhombohedral cell (12 positions).

*Checked at `32ef5a6`* with the reporter's script (Fe³⁺ 12c at x = 0.1448,
O²⁻ 18e at (0.9407, 0.5593, 0.25)): the `.pcr` states `R -3 c` and
`5.4226 5.4226 5.4226 55.2757 55.2757 55.2757`, no diagnostic. The GSAS-II CIF
states `_symmetry_space_group_name_H-M 'R -3 c'` (the tag GSAS-II's importer
reads first, per ATTRIBUTION.md's GSAS-II CIF row), `_space_group_name_H-M_alt
'R -3 c:R'` and 12 operator rows, with an info `GSAS2_CIF_SETTING_IN_OPERATORS`
that explains it as an origin-choice disagreement, which this is not. rietx
reads both back as `R -3 c:R`. The reporter's 138.087 Å³ is exactly
a³ · sin 120° for a = 5.4226 (the rhombohedral cell is 100.369 Å³, the
hexagonal cell of the same lattice 301.106), so FullProf kept the edges and
imposed the hexagonal angles. The `.EXP` writer writes `SG SYM  R -3 c:R` (and
`F d -3 m:2` for an origin choice); its docstring's "the `:2`/`:R` suffix
travels and no refusal is owed" (`gsas.py:1852`) rests on rietx's reader only,
and no GSAS-I run has checked it.

The reader rule meets the same question from the other side: FullProf reads a
bare R symbol on hexagonal axes and forces the angles, so a `.pcr` stating
a = b = c, α = β = γ ≠ 90 beside a bare R symbol is, to FullProf, a symbol and
a cell that contradict. Root CLAUDE.md's rule for that case is refusal (a
symmetry-fixed angle disagreeing with its symmetry is refused, not
normalised). The maintainer ruled the other way on 2026-11-03: read on the
cell's axes and report it (the Tasks list has the ruling).

### Part B — the scale and the free set (#722)

Every writer writes `Phase.scale` verbatim (`topas.py:4550`;
`fullprof.py:3620`) and each `Parameter.vary` as stored. The TOPAS and `.pcr`
*readers* read the scale verbatim too (`topas.py:4222`, `fullprof.py:2858`),
while the GSAS `.EXP` and `.gpx` readers drop it as not comparable
(`GSAS_EXP_SCALE_NOT_COMPARABLE`, `GSAS2_GPX_SCALE_NOT_COMPARABLE`) and
`read_recipe` reseeds it (`RECIPE_SCALE_RESEEDED`: GSAS-II 3.77e-2 against
TOPAS 2.61e-6 on one specimen). Four formats, three stances.

*Measured by the reporter*, zero cycles against `predict()` on the same
points: program scale / rietx scale = 0.01 (TOPAS, neutron), 1/K with K the
polarization constant (TOPAS, X-ray), 0.005 ± 0.2 % over four cases
(FullProf, neutron), ≈ 1.00 (FullProf, X-ray). A cold start 100-200× off
drove one TOPAS refinement to a negative B on Fe and B = 14.6 Å² on Sb, and
one FullProf refinement to NaN. These are not reproduced here; nothing the
issue measured is a tolerance until a committed program output produces it.
The precedent for committing one is
`tests/data/topas_moment_basis_A_mono3_mag_hkl.txt`: TOPAS output for an input
of ours, numbers only, with its `tests/data/README.md` row.

*The flags, checked at `32ef5a6`*: a plan **replaces** the vary flags per
stage (WP-1208), and `Refinement.fitted_structure` returns `self.structure`
(`refine.py:5033`), whose flags are the input's. On the synthetic LaB₆ of
`tests/test_refine_synthetic.py` under `mccusker_default` (converged),
`result.parameters` lists 14 free paths (cell a/b/c, scale, `atoms.1.x`, zero,
u v w x y, c0-c2), `fitted_structure` keeps the input's flags (atoms held,
`cell.a` free, scale held), and the written `.inp` carries one `@` and 16 `!`.
`ref.parameters()` reports the scale free: the free set lives in the table and
the result, not on the models. The skill's `references/api.md` says each
writer gives "a file whose refine flags reproduce the `Structure`'s `vary`
exactly", which is true and is the gap.

The reporter's options: (1) document each constant, measured; (2) opt-in
`write_*(…, scale="program" | "rietx", free=result_or_paths)`, the X-ray or
neutron choice needing `instrument=` as `write_fullprof_pcr` already takes;
(3) change `fitted_structure` to carry the last stage's free set. Recommended
by the reporter: 1 now, 2 as the fix, not 3. **Decision: the maintainer's.**
Freeing a narrower-flag format follows the rulebook: "a flag narrower than the
model merges free, and the group is named".

### Part C — the `.pcr` refusals (#723)

`write_fullprof_pcr` refuses by name, at `32ef5a6`: a non-zero zero shift and
sample displacement, transparency and both capillary offsets
(`_refuse_dropped_instrument`, `fullprof.py:3119`), absorption, roughness,
extra components, a polarization other than 0.5 (`:3172`), a λ/2 line
through the `harmonics` refusal (`:3080`), extinction (`:3449`), March–Dollase
(`:3455`), an occupancy other than 1 (`:3510`), and origin choice 1 through
the setting check (`:3557-3577`). The writer's own reason: "their sign and
unit conventions against rietx's are not measured, and a guessed mapping moves
every peak or rescales every intensity". So each item is a FullProf
measurement first, then a few lines. A partial occupancy is refused by the
*reader* too (`occupancy_factor` refuses a partial `Occ`), so that item
changes both halves. On the synthetic LaB₆ fit above,
`write_fullprof_pcr(fitted_structure, instrument=fitted_instrument)` refused
at the zero shift (0.00798°): the first item shows on the smallest real case.

The reporter's order: (1) `Zero`, `SyCos`, `Occ`; (2) `Cthm`/`Rpolarz` and
`Lambda2` + `Ratio`; (3) extinction and March–Dollase with FullProf's
conventions measured; (4) origin choice 1, the largest and least useful,
last. The reporter does not list transparency, the capillary offsets,
absorption, roughness or extra components; whether they join is open.

### Part D — the magnetic route beyond P1 (#721, #715)

A magnetic phase reaches no foreign program at `32ef5a6` except as a magCIF
(`Structure.to_cif`, which drops the parent k). The FullProf, GSAS and GSAS-II
writers refuse one by design (`crystallography/symmetry.py:103`,
`refuse_magnetic_phase`; #470, measured on GSAS-II 5.6.3), and stay refused.
`write_topas_inp` writes `mag_space_group <BNS>` only when the phase's
operators are that number's standard setting, and `_magnetic_group_line`
(`topas.py:4332`) refuses a propagation vector, a parent k, an unnamed group,
a non-standard setting, a nuclear group larger than the family group, and a
moment ion other than the species. The repo's Cr₂WO₆ magCIF fixture
(`tests/test_magcif.py`, tier 1, index 2) stops at the non-standard-setting
refusal (BNS 58.395) under both `nuclear_group="auto"` and `"file"`.

PR #713 (fork, open; #709) adds `restate_phase_in_p1` and
`write_topas_inp(p1_expand=True)`, which writes `mag_space_group 1.1` and
holds every parameter, the ties that made copies one parameter having no
written form. #721 proposes, after it: (2) the structure-level transform
above; (3) ties in the TOPAS writer, a `prm` per tied group from
`Refinement._ties` and `crystallography.magnetic.supercell.anti_translation_ties`,
flags from the free set (Part B); (4) the reader keeping those equation forms
as ties instead of fixed literals. Items 5 (a `.out` read back loses
`mly = -mFe / b;`) and 6 (flags on forbidden components, #714, PR #720) were
not checked here.

**#715, checked at `32ef5a6`.** The family-group refusal (`topas.py:4428`)
said "a magCIF read with nuclear_group='file' does this"; followed, it loops.
Reproduced: `to_cif` → `from_cif(nuclear_group="file")` gives `P n m a`, two
atoms, no diagnostic, and the same refusal. Cause: `Structure.to_cif` writes
`_symmetry_space_group_name_H-M` (`crystallography/cif.py:634`), gemmi
resolves it, and `structure_from_cif` derives the nuclear group through
`magcif.resolve_nuclear_symmetry`, where `nuclear_group` acts, only inside
`if sg is None:` (`cif.py:335`). So on rietx's own magCIF the option is
ignored for all three values, with no diagnostic, and `"parent"` does not
raise, though `Structure.from_cif` says the choice is "reported either way".
With that tag renamed `_parent_space_group.name_H-M_alt` (MAGNDATA's
spelling), `"file"` gives `P 1 21/c 1` with the same two sites (Fe 4 images
where `P n m a` gave 8), and `write_topas_inp` accepts it: a different
crystal. PR #731 (fork, open) rewrites the message to stop naming the loop
and pins it; it adds no route. A second question the loop raises: the
refusal tests group equality while its message claims orbit loss, and on a
tier-1 phase read from a magCIF the orbits are equal by construction
(`magcif._orbit_mismatch`). Whether the test should be orbits is open.

### Licensing

TOPAS and FullProf are closed: black-box measurement and their manuals only,
no code. GSAS-II may be read as specification only (ATTRIBUTION.md's GSAS-II
rows: royalty-free, grant-back, no code ported), which covers its `SpcGroup`
grammar for a rhombohedral-axes spelling and its CIF importer's tag order. A
measured constant is committed as program output for an input of ours, with
a `tests/data/README.md` row.

### Inherited

- **2026-12-24, from the issue triage in PR #2595 (#2582), corrected the same day: `write_fullprof_pcr` writes a
  fitted background as a flat line held at height 10, and a Python caller is not told.**
  *Built 2026-12-24: `EXPORT_FIELD_NOT_WRITTEN` (§ Handover log).* Checked at
  `0b6208092` (Windows, `[dev]`): a Chebyshev fit at about 240 counts writes `5.0 10.0 0.0` and
  `155.0 10.0 0.0`, with `diagnostics` empty. The third number is the codeword, and 0 holds the point.
  So FullProf does not refine this background: it stays flat at 10 until the user frees or replaces
  it. The entry as first filed said FullProf refines its own, which is wrong, and the writer's
  docstring still reads that way ("the receiving program's to refine"). A manual background's
  points are written, so only the other kinds are lost. The GUI's export dialog lists the loss
  (WP-2378).
  *Settled by Claude, checked by a blind decision-check, 2026-12-24:* one new warning code, recorded
  at any `strict` as `FULLPROF_LIMITS_NOT_WRITTEN` is, and fired only when an instrument is given and
  its background is not manual. It names the flat line held at 10 and says to set a background in
  FullProf. No refusal: nearly every fit has a Chebyshev background, so one would stop the default
  export. Writing the fitted curve as points is a possible later feature, since it needs the
  pattern's 2θ range.
  *Siblings:* `write_gsas2_instprm` stays silent on the background, which no `.instprm` holds
  (WP-2006 § Rulings 9; pinned by
  `test_gsas2_instprm.py::test_the_written_file_says_what_it_could_not_state`). For `write_gsas_exp`,
  the lost phase scale and background are already fixed text in `io/projects/gsas.py::from_structure`'s
  docstring. Its sample broadening, preferred orientation, texture and extinction are not: only the
  export dialog hears of them (`export_loss.record`). A diagnostic should name each one that differs
  from its off state.

- **2026-12-22, from the issue triage (#2458, a message defect): the reader's refusal of a
  non-zero `ZERO` names no way through, and one of its reasons is false.** `read_gsas_prm` refuses
  a non-zero `ICONS` `ZERO` and stops there. *Checked against the tree at cd0d18090*:
  `tests/data/gsas2_bt1_cu311.inst` and `tests/data/mg090.Cu311.inst` both hold 0.04, and with
  `profile_set=3` both reach the refusal. The message says "no real file in this corpus has a
  non-zero value", which those two files contradict (the 2026-10-10 entry below already named the
  first). With `ZERO` edited to 0 and the columns kept, the first file reads, and
  `instrument.zero_shift.value` then takes the offset in degrees.
  **Settled by Claude 2026-12-22** under the 2026-11-22 delegation on diagnostic text, checked
  blind (the picks agreed): reword the refusal, and add no keyword. The keyword would be a new
  public name for one assignment, and step 4 below (the GSAS-I run) would retire it. The message
  gives both readings in degrees from the file's own value: 0.04 is 0.0004° as centidegrees, which
  is how GSAS-II's importer reads the field, or 0.04° if it was written in degrees. It says GSAS's
  own reading is not measured. Then the way through: set `ZERO` to 0 in the file, keeping the
  columns, read it, and set or free `instrument.zero_shift` (the reader returns it held). The
  sibling refusal in `io/recipe.py` (`_read_zero_shift`) already ends this way. The pointer to
  `io/recipe.py` leaves the user's message.
  The same change corrects the false sentence in `instrument_profile.py` (the docstrings of
  `read_gsas_prm` and `write_gsas_prm`, and the writer's own refusal) and in
  `tests/test_gsas_prm.py::test_nonzero_zero_point_is_refused`. It also settles two manual pages
  that disagree: `reference/foreign-models.md` states that GSAS writes this field in centidegrees,
  while `reference/instrument-files.md` says GSAS has not confirmed it. Open PRs #2192, #2129 and
  #1622 edit `instrument_profile.py` too. *Done 2026-12-22, PR #2481.*

- **2026-12-16, from WP-2375: a Lorentzian width that goes negative is
  written into a `.pcr` and a TOPAS input unchecked, and what either program
  does with it is not measured.** Since WP-2002 `instrument.profile.y` has no
  floor, so a fit can end on an (x, y) pair whose width X/cosθ + Y·tanθ is
  negative above some 2θ past the fitted range
  (`caglioti.lorentzian_negative_above` gives that 2θ). rietx's GSAS readers
  refuse such a pair, and WP-2375 made the `.prm` and `.instprm` writers
  refuse it too. `fullprof._widths` (LINE 27's X and Y) and
  `topas_input._profile_items` write it as it stands. No rietx reader reads
  an instrument profile out of a `.pcr` or an `.inp`, so no round trip shows
  it and the io rulebook's "refuse what the reader refuses" does not reach
  it. It is this WP's kind of fact: how the target reads the file. GSAS-II
  clamps the width at a floor. FullProf's and TOPAS's behaviour needs a
  black-box run. Until one exists, the writers could report the pair
  (the 2θ where the width turns negative) in their diagnostics.
- **2026-11-17, from [1455](1455-a-topas-tchz-profile-reads-in.md): the
  reader half of #732 reads the macro only.** `topas.to_instrument` reads a
  `TCHZ_Peak_Type(…)` call and the secondary radius (`Rs`, `Radius(r)`) into an
  `Instrument`, mapping the six slots by position as TOPAS 6 computes them
  (measured, fixtures `tests/data/topas_tchz_nacl_xray_run1[01]*`). It does not
  read back the `peak_type pv` + `pv_fwhm`/`pv_lor` equations this writer
  emits, so an instrument does not yet round-trip through a `.inp`; that read
  is this WP's, if a round trip is still wanted. The writer's `Rp R Rs R` line
  now reads back as `goniometer_radius_mm` = R.
- **2026-11-28, from the issue triage (#1853, a bug): with no `free=`, the
  TOPAS writer frees what the parameter table ties or force-fixes.** The
  default path, `stored_free_paths` (`io/projects/topas_refined.py:188`), reads
  each row's own `Parameter.vary` and never builds a `ParameterTable`. So
  ties and locks never reach the file. Reproduced at `02341ffdb` on a
  synthetic `P 4/m b m` cell (a = 5.55, c = 3.93) with `from_structure`. With
  `a.vary` and `c.vary` set, the file writes `a @ 5.55`, `b ! 5.55` and
  `c @ 3.93`. TOPAS imposes no Laue-class tie from `space_group`, so it
  refines a with b held: a cell that stops being tetragonal. With all six
  flags set, the file writes `al @ 90`, `be @ 90` and `ga @ 90`.
  `diagnostics` stays empty in both arms. The reporter's third row (x free on
  a fully fixed 2a site, written `x @ 0.0`) was not re-run here. The `free=`
  path already rederives the ties from the table (`_result_rows`), so the
  default path is the one route that neither ties nor says it did not. The
  reporter offers two fixes. One builds the stored-flags rows through one
  `ParameterTable`, as `_result_rows` does, and refuses a fixed site asked
  to vary, as the table does. The other keeps the flags and emits a
  diagnostic per row the table ties or fixes. The first follows *Convention*
  (Rule 5: the writer's other routes already tie), and the change to a
  written file is the header note's to state. It is a Part B task. The
  `.pcr` writer's stored-flags path (`fullprof.py`, Part B's other half) asks
  the same question and should be checked in the same change. Priority
  re-rated P3 → P2: a silent wrong file on a path few fits run. *Done
  2026-12-01, PR #1930: both writers read `stored_rows`.*
- **2026-10-24, from [2044](2044-the-sabine-laue-factor-is-continuous.md):
  two facts for C3 and the TOPAS writer.** FullProf's powder extinction is one
  empirical parameter (`Extinc`, the SHELX-style form), with no Laue and Bragg
  split. `Ext-Model` is single-crystal only. So a `.pcr` cannot carry rietx's
  Sabine factor, and C3 decides between refusing a non-zero extinction and
  writing the nearest empirical term with the difference reported
  (`docs/practice.md` § Extinction, checked in the FullProf manual). The TOPAS
  writer's `scale_pks` now spells rietx's e^(−x)·[I₀ + I₁] as Abramowitz &
  Stegun's polynomials, within 3.6e-8, since TOPAS has no Bessel function. It
  has not been run in TOPAS: the TOPAS 6 oracle at extinction 20 still
  matches, but that case keeps x small.
- **2026-10-23, from [1326](1326-satellites-without-a-moment.md)'s close
  (originally WP-1328, 2026-10-03): `Structure.to_cif` writes no k for a
  nuclear phase.** A phase with `Phase.propagation_vector` set carries
  satellites, but the CIF written from it says nothing of k, although magCIF
  has `_parent_propagation_vector.kxkykz`. #567's review left that as a design
  choice, and the writers' refusals point at the JSON instead. C-f writes the
  same tag from `MagneticSymmetry.propagation_vector_parent`, so the nuclear
  phase's k is a second source for one tag, and C-f is where to decide
  whether it writes. The other half of 1328's note stays a standing choice
  and is not forwarded: `fullprof.to_structure` drops a nuclear phase's `Nvk`,
  because FullProf's nuclear k and rietx's are not the same model.
  *Answered by C-f, 2026-12-14: it does not write.* `cif_mag.dic` defines
  `_parent_propagation_vector.kxkykz` as a fundamental *magnetic* propagation
  vector of the parent, and a nuclear phase's satellite k is neither; a
  moment model refuses `Phase.propagation_vector`, so the parent record is
  the tag's one source (Rule 5, *Conflicts*: a meaning follows the IUCr
  dictionary). The JSON stays the export that keeps a nuclear k.
- **2026-10-17, from [1996](1996-the-switching-tab-says-only-what-its-tests-show.md):
  FullProf applies the Laue-class cell constraints itself, and it runs on this
  machine.** `~/Code/rietx-bench/tools/fullprof/files/fp2k` (FullProf.2k 8.20,
  February 2025, x86_64 under Rosetta), run as `fp2k <stem>` in a directory
  holding `<stem>.pcr` and an `Ins=0` `<stem>.dat`, with `FULLPROF` set to the
  binary's directory. On fluorapatite written by `write_fullprof_pcr` with
  codewords `41 0 51 0 0 0` it printed `Cell constraints according to Laue
  symmetry: 6/m` and rewrote them `41 41 51 0 0 41`, so a held b in a
  hexagonal file is safe. The manual (Line 11-4) still says CF must equal CA
  and CB, so the program, not its manual, is the reference for #761's restated
  hexagonal cell.
- **2026-10-09, from [1319](1319-structure-interchange.md): #756's C-f is this
  WP's.** The maintainer split issue #756's CIF writer module across three WPs:
  1319 takes the registry, the number rule and the structure block (C-a to C-c),
  [1933](1933-the-cif-module-beyond-the-structure-block.md) takes the pattern
  block, the multi-block layout and the validation hook, and C-f comes here
  because Part D already writes `_parent_space_group.name_H-M_alt`. C-f, as #756
  § 2.3 and the reporter's comment of 2026-10-06 state it: write
  `_parent_space_group.name_H-M_alt`, `_parent_space_group.child_transform_Pp_abc`
  and `_parent_propagation_vector.kxkykz` whenever
  `MagneticSymmetry.propagation_vector_parent` is set; always write the nuclear
  group's `_space_group_symop` loop; keep the nuclear `_space_group_name_H-M_alt`
  beside the magnetic loops; add `cif_mag.dic` to 1319's registry test (1319
  vendors it into `tests/data/`). Acceptance: `test_magcif.py:997`'s assertion that
  the parent k is lost is inverted, and the `write_magcifs` docstring
  (`strategy/magnetic.py:673-676`), which says the parent is kept, becomes true.
  It depends on 1319's C-a and C-c, and on #757's I-b fixing the parent record's
  field names. The structure block it extends drops the deprecated
  `_symmetry_space_group_name_H-M` (1319's decision 3), and the GSAS-II phase
  CIF dropped it too on 2026-12-28 (1933's C-g).
  *Built 2026-12-14, PR #2224, a draft until WP-1918's I-c lands.*

- **2026-10-08, from the issue triage (issue #732): a whole TOPAS input, the
  Chebyshev domain, and the GSAS-I `ZERO` unit.** The issue lists the eleven
  edits an agent made by hand to every exported `.inp` in a 20-case benchmark.
  It proposes four steps in order: `write_topas_inp(instrument=, pattern=)`
  writing a file TOPAS runs as it stands; the Chebyshev fit domain stored on
  the background model; `read_topas_inp(...).to_instrument()`; and the GSAS-I
  `ZERO` unit once a GSAS-I run can measure it. This WP owns the writer half,
  because a whole input is Part B's writer carried from the `str` to the file.
  *Checked against the tree at 5d1f5f67*:
  - `write_topas_inp` takes `instrument=` already (PR #770), and on `main`
    it uses it only to pick the scale convention for `scale="topas"`. No
    `pattern=` exists. No data file, `lam`, `LP_Factor`, `th2_offset`,
    `bkg`, peak type, `exclude` or extinction line is written
    (`topas.py:4689-4707`).
  - `BackgroundChebyshev` stores coefficients only. The domain is the
    compiled grid's own `tt.min()`/`tt.max()`
    (`background/models.py:88`), so a coefficient list read alone cannot be
    evaluated on the range it was fitted on.
  - `write_gsas_prm` still refuses a non-zero `zero_shift`
    (`instrument_profile.py:1043`). WP-1118 closed with that unit open, and
    no open WP measures it.
  - `to_structure` builds no `Instrument` (its docstring says so). WP-1455
    (⬜) owns that reader half, for `TCHZ_Peak_Type`; the same issue is noted
    there.

  **PR #815 (fork, open, head f1ef0462) implements step 1** and claims WP-1911.
  It writes `pattern=` as a `<stem>.xye` from the first to the last fitted
  point, `lam`, `neutron_data`, `LP_Factor`, a `th2_offset` equation for
  zero and displacement, `bkg` for a Chebyshev, the P-spline as `fit_obj`
  basis functions with `penalty` rows, `peak_type pv` with rietx's width laws
  as `pv_fwhm`/`pv_lor`, `Finger_et_al`, Sabine extinction as `scale_pks`,
  and interior `exclude` ranges. That covers the issue's items 1-6, 10 and
  11; #770 already covered item 8. Two items stay out: a March-Dollase
  preferred orientation (named, not written) and the hkl-table output (item
  7, not mentioned in the PR). The PR's design differs from the issue in two
  places, and both agree with what the issue wanted. It writes the P-spline
  exactly where the issue proposed refusing it or refitting a Chebyshev, on a
  measurement (refitted, TOPAS reached Rwp 4.30 % against rietx's 4.73 %).
  And it writes no `TCHZ_Peak_Type`, so no letters need swapping. It refuses
  `shape="voigt"`, a Stephens block, absorption, capillary offsets,
  transparency, a λ/n harmonic and extra components by name. Its fixtures are
  TOPAS 6 zero-cycle `Y_calc` for synthetic NaCl inputs (2.2e-3 to 2.6e-3 of
  the peak). Its Ba₂FeSbSe₅ end-to-end run is cited (Maier et al. 2021,
  *Phys. Rev. B* 103, 054115) and no file of it is committed. It lands
  `api.md` at exactly `API_INDEX_MAX_BYTES` (39 700) by shortening a
  docstring, so #808's split decision is in its path.

  What this leaves here: steps 2 and 4 as tasks, with no PR yet. Step 2 is
  smaller after #815, whose `.xye` puts the series on its own range. It
  still matters for a coefficient list written or read without its pattern.
  Step 4 waits for a GSAS-I run, with the precedent of #755's FullProf `Zero`
  (measured as a black box, and its output still uncommitted).

- **2026-10-05, from the issue triage (issues #706, #707, #714, #709): four
  more TOPAS-writer defects, each in an open PR from the reporter's fork.**
  None has a fix on `main`. All four are in this WP's family: the writer's
  only check is rietx's own round trip.
  - #706 (PR #710): a site within `SITE_TOL` of a special position is
    written with its stored digits (`x ! 0.3333 y ! 0.6667` on ZnO's 2b),
    which TOPAS reads as general. *Checked at `32ef5a6`*: those digits
    generate 6 positions at 1e-9 under the group, against rietx's 2.
    TOPAS's own count (12, the reporter's) was not run here.
  - #707 (PR #710): origin choice 1 is written `F d -3 m:1`, which TOPAS 6
    stops on, and rietx reads it back silently. *Checked at `32ef5a6`* on
    Si. The PR writes TOPAS's `S` suffix, measured by the reporter over all
    33 groups with an origin choice.
  - #714 (PR #720): every moment component takes the moment's refine flag,
    so MnF₂ writes `mlx @ 0.0 mly @ 0.0 mlz @ …` where the allowed basis at
    2a is `[[0,0,1]]`, and TOPAS stops. *Checked at `32ef5a6`*. The PR
    flags only components in `MagneticGroup.allowed_moment_basis`. By its
    own "Not covered", a coupled basis row such as (1, 1, 0) still flags all
    three. Part D's ties task owns that.
  - #709 (PR #713): there is no P1 restatement, so a k ≠ 0 child (Pbcm,
    k = (½, 0, 0)) is refused by name. *Checked at `32ef5a6`*. The PR adds
    `restate_phase_in_p1`/`restate_in_p1` and `write_topas_inp(p1_expand=)`,
    and Part D builds on it.

  Whether `p1_expand=` earns the `API_INDEX_MAX_BYTES` raise the PR makes
  is the PR review's question, not this WP's.

- **2026-10-10, from WP-1543: a real file now reaches the GSAS-I `ZERO`
  refusal, and GSAS-II's importer reads that field as centidegrees.**
  `read_gsas_prm(..., profile_set=3)` reads GSAS-II's tutorial
  `tests/data/gsas2_bt1_cu311.inst` as far as `ICONS`, whose `ZERO` is
  0.04, and refuses there. GSAS-II's `GSASIIfiles.SetPowderInstParms`
  divides that field by 100. That is a second reader's convention rather
  than the format's own reference output, so it corroborates and does not
  settle the unit. Settling it makes this file the first real `.prm` to read
  past `ZERO`. WP-1327's LaMnO₃ acceptance still seeds its widths by hand
  for this reason.

- **2026-10-11, from the issue triage (#732, #761): three asks this file
  names have no task line.** The 2026-10-08 #732 entry leaves "steps 2 and 4
  as tasks", but § Tasks has neither: step 2 is the Chebyshev domain stored
  on the background model, step 4 the GSAS-I `ZERO` unit. #761 (2026-10-06,
  no thread answer yet) is named only in the 2026-10-06 handover. It asks
  that `write_fullprof_pcr` and the GSAS-II phase CIF write the restated
  hexagonal `a` and `c` free where the rhombohedral cell was free, with
  coordinates still held. It carries one decision for the maintainer: a
  caller who freed a_r with α_r held moved a_h and c_h at a fixed ratio,
  which neither program can state, and the reporter would keep both held and
  say so. Checked against the tree at 7d9be3cb: `BackgroundChebyshev`
  (`schemas/instrument.py:1068`) still holds only `kind` and `coefficients`,
  the domain being the grid's (`background/models.py:88`), and the GSAS-II phase CIF writes
  no refine flags at all (`io/projects/gsas2.py:1750`, `:1988`), so #761's
  freeing applies to the `.pcr` writer alone and needs the free set to reach
  it (#722's Part B, unlanded for FullProf).
- **2026-10-13, from the issue triage (#723, #761, #732, after PR #912
  merged 2026-10-12).** Three replies and one gap. **#723** (2026-10-12): the
  reporter's answer to the decision's second half is yes: sample
  transparency, both capillary offsets, absorption, surface roughness and
  extra components join Part C after the eight, under the same rule (each a
  FullProf sign-and-unit measurement before it is code, refused by name
  until then), and partial `Occ` is one task with reader and writer halves,
  as C1 says. The decision is still the maintainer's; taken, it adds a C5
  task. **#761** (2026-10-12): yes to both readings of the 2026-10-11 entry.
  Free the restated hexagonal a and c in the `.pcr` writer only, once Part B
  gives it `free=`; the GSAS-II half is a rewording of
  `GSAS2_CIF_RHOMBOHEDRAL_RESTATED`; with a_r free and α_r held, hold a_h
  and c_h and name the fixed c/a in `FULLPROF_RHOMBOHEDRAL_RESTATED`;
  coordinates stay held. It wants a Part B task line. **#732**: PR #912
  carries the whole input to magnetic P1 phases, but besides steps 2 and 4
  (the 2026-10-11 entry), the issue's item 7 (the hkl table) and item 9
  (March-Dollase named but not written) have no TOPAS task line either.
  **#721**: #912 lands item 3 for the P 1 route. Items 2 (a structure-level
  setting transform), 4 (the reader does not read `mlx = …;` back,
  `tests/test_topas_refined.py:345` is a strict xfail, and no test reads the
  P1 equations back) and 5 stay with Part D, whose "ties in the TOPAS writer"
  task is half landed by #912.

## Non-goals

- Magnetic writers for FullProf, GSAS and GSAS-II: none of those programs
  reads the moments back (#470), so the refusal stays.
- Profile-term conversions already mapped (TCHZ, U V W), except as WP-1543
  finds for the GSAS Gaussian width, which is that WP's.
- The TOPAS reader's own silences: WP-1530.
- A `.pcr` anisotropic displacement (the β_ij convention `to_structure`
  declines to assume) and the Bragg-peak shape terms FullProf has and rietx
  does not.
- Changing what `fitted_structure` means (#722 option 3), unless the
  maintainer chooses it.
- Incommensurate and modulated structures (§ v2+).

## Tasks

Part A first: it is the one silent wrong answer, and its refusal half can
land alone before the transform exists.

- [x] **Decision (maintainer):** for a rhombohedral-axes phase, refuse by
      name in the `.pcr` and GSAS-II writers, or write the hexagonal-axes
      equivalent. Recommended: refuse now, restate once the transform lands.
      *Decided 2026-10-06: restate, through PR #733, which brings the
      transform.*
- [x] A: `.pcr` writer refuses (or restates) an `R … :R` phase; the `:R` arm
      of `test_write_fullprof_pcr_round_trips_both_r_lattice_axis_choices`
      inverted; an oracle test with FullProf's measured rule (a bare R symbol
      is hexagonal axes with α = β = 90°, γ = 120° imposed; a suffix is
      illegal), held first to the reporter's table.
      *Restated by PR #733, arm inverted there; the oracle is
      `_fullprof_r_cell` (2026-11-03), and it fails on the pre-#733 writer.*
- [x] A: GSAS-II phase CIF: read GSAS-II's `SpcGroup` grammar (spec only) for
      a rhombohedral-axes spelling, measure it by black box, or refuse; fix
      `GSAS2_CIF_SETTING_IN_OPERATORS`' message, which calls an axis choice an
      origin choice.
      *PR #733 restates the phase. 2026-11-03, measured on GSAS-II 5.8.4's
      `SpcGroup` as a black box: a bare R symbol is hexagonal axes (three
      centrings), as in gemmi, and `R -3 c R` or `R -3 c:R` is rhombohedral.
      So an R phase no longer raises the setting note, which now fires only
      for an origin choice.*
- [ ] A: `.EXP`: measure what GSAS-I reads for `R -3 c:R` and `F d -3 m:2`;
      refuse what it does not, and correct `gsas.py:1852`'s claim.
      *2026-11-03: the claim is corrected (now `gsas.py:1868`, "not
      measured"). The measurement waits on a GSAS-I run, which this machine
      has no binary for, so the task stays open.*
- [x] A: `.pcr` reader: a bare R symbol beside a = b = c, α = β = γ ≠ 90 is
      refused as a contradiction (root CLAUDE.md's angle rule), or kept with
      a written reason.
      *Ruling (Yue, 2026-11-03): "favour correctness. there should be very few
      if any old rietx .pcr users. I think read but notify makes sense." So
      the reader keeps building the phase on rhombohedral axes from the cell,
      as `read_small_structure` does for a CIF, and `to_structure` reports
      `FULLPROF_RHOMBOHEDRAL_AXES_ASSUMED` (warning). The message names the
      bare symbol, the setting read, the cell that decided it, and FullProf's
      hexagonal reading. The axes case left `FULLPROF_ORIGIN_CHOICE`, which
      now covers the origin choice alone.*
- [ ] The shared transform: a `Phase` restated by an exact change of basis
      (cell, coordinates, U, moments, operators), refusing a Stephens block or
      restraints; tested by `predict()` agreement, never by a count
- [ ] **Decision (maintainer):** #722's options 1/2/3, and whether the TOPAS
      and `.pcr` readers take the same constants
- [ ] B: the scale constants measured and committed (TOPAS and FullProf,
      neutron and X-ray, an input of ours each), a test holding rietx's
      intensity against each; stated in each writer's docstring and
      `docs/manual/using/files.md`
- [ ] B: `free=` (a `RefinementResult` or paths) and `scale=` on the writers,
      if decided; a narrower flag merges free and is named
- [ ] B (#761): the `.pcr` writer frees the restated hexagonal a and c where
      the rhombohedral cell was free, coordinates held; with a_r free and
      α_r held, a_h and c_h stay held and `FULLPROF_RHOMBOHEDRAL_RESTATED`
      names the fixed c/a; `GSAS2_CIF_RHOMBOHEDRAL_RESTATED` is reworded.
      *Decided 2026-10-13 (the maintainer, through the issue triage),* both
      readings as the reporter agreed them; it waits on the `free=` task above.
- [ ] **Decision (maintainer):** #723 as one package in the reporter's order,
      and whether the unlisted refusals join
- [ ] C1: `Zero`, `SyCos`, `Occ` (reader and writer), each sign and unit
      measured against FullProf first
- [ ] C2: `Cthm`/`Rpolarz` and `Lambda2` + `Ratio`
- [ ] C3: extinction and March–Dollase, FullProf's conventions measured
- [ ] C4: origin choice 1, through the shared transform (restated as choice
      2), or explicit operators if FullProf's operator input is measured
- [ ] C5 (#723): sample transparency, both capillary offsets, absorption,
      surface roughness and extra components, after the eight and under the
      same rule: each a FullProf sign-and-unit measurement before it is code,
      refused by name until then. *Decided 2026-10-13 (the maintainer,
      through the issue triage):* the unlisted refusals join, as the reporter
      answered; the package's order is still the decision task's.
- [ ] **Decision (maintainer):** #721's items 2-4, and their order, after
      PR #713 lands
- [ ] D: `nuclear_group` on rietx's own magCIF: either `to_cif` writes
      `_parent_space_group.name_H-M_alt` for a magnetic phase, or
      `structure_from_cif` says when the option cannot act (`"parent"` raises
      or reports)
- [x] D: the family-group refusal tests what its message claims (orbits), or
      the message says groups.
      *2026-11-03: the test stays the groups. The message now counts each
      site's positions under both groups and names the sites the magnetic
      operators split ("'Fe1' (4 of 8)"). Where none is split it says so,
      and names the site symmetry as what would differ. Lifting the refusal
      where no orbit splits would change the model TOPAS refines, so it is
      not done.*
- [ ] D: a non-standard BNS setting restated at its standard one through the
      transform, so `mag_space_group N` can be written
- [ ] D: ties in the TOPAS writer (`prm` per tied group), and the reader
      keeping the forms the writer emits, if decided
- [x] #1853: with no `free=`, the TOPAS and `.pcr` writers read the stored
      flags through one `ParameterTable` *(2026-12-01, PR #1930)*
- [x] `src/rietx/io/CLAUDE.md` § Project writers: the oracle rule, stated as
      a rule (no findings) *(2026-11-03)*
- [ ] #732 step 2: the Chebyshev fit domain stored on `BackgroundChebyshev`,
      so a coefficient list read or written without its pattern can be
      evaluated (a stored-format change, so the maintainer's)
- [ ] #732 step 4: the GSAS-I `ZERO` unit, once a GSAS-I run can measure it
      (`write_gsas_prm` refuses a non-zero `zero_shift` until then)
- [x] #2458: the refusal of a non-zero `ZERO` gives both readings and the way through, and the
      false "no real file" sentence goes (Inherited, 2026-12-22). The test follows the message on
      `gsas2_bt1_cu311.inst` with `profile_set=3`. *(2026-12-22, PR #2481)*
- [x] #2582: `write_fullprof_pcr` names the background it replaces and `write_gsas_exp` the
      sample broadening, preferred orientation, texture and extinction it leaves out, at either
      `strict`; both name a phase fitted without a structure *(2026-12-24)*
- [x] What the other writers still drop without a word (the first 2026-12-24 entry has the
      measurement): a phase's or an instrument's peak equations in every foreign writer, the
      restraints everywhere but the GSAS-II phase CIF, an instrument's refine flags, an instrument
      passed to `write_topas_inp` with no `pattern=`, and a phase marked `"pawley"` or
      `"extracted"` in `write_topas_inp` and `write_gsas2_phase_cif` *(2026-12-24, PR #2628)*
- [ ] **Question for the maintainer:** should `write_topas_inp(pattern=)` refuse a flat plate in
      transmission at the default, or name its sec θ factor and write, as it does now? The second
      2026-12-24 entry has the numbers.
- [ ] A width or a shift peak equation written into TOPAS (`lor_fwhm`, `gauss_fwhm`,
      `th2_offset`) rather than refused. It needs a TOPAS run, and the same run measures an
      absorption and a sec θ factor there.
- [ ] #732 item 7: the TOPAS writer's hkl-table output
- [x] #732 item 9: a March-Dollase preferred orientation in a TOPAS file, written and read back,
      with a spherical-harmonics texture and a chosen f′ and f″ written *(2026-12-26)*
- [ ] One TOPAS run at zero iterations of a phase with r = 0.6, a phase with a texture and an f′/f″
      pair, and the first phase again with `PO(0.6, …)`, against rietx's pattern: nothing the 2026-12-26 entry writes has been run in TOPAS
- [ ] Tests: per writer and per fact, an oracle reading the written file the
      target's way, held to its measurement table first
- [ ] Skill: `references/api.md`'s "All four formats write back" passage
      (what a written file's flags and scale are), `references/magnetic.md`'s
      "Exporting" row, and a `references/diagnostics-projects.md` row per new
      code; `rietx skill --install . --copy` to sync
- [ ] The 1.7.0 notes for every default a decision changes

## Acceptance

- #716's phase is refused by name by the `.pcr` and GSAS-II writers, or
  written on hexagonal axes, and an oracle test with FullProf's measured rule
  fails on `32ef5a6`'s writer.
- #715's loop does not loop: following any refusal's advice either writes
  the file or reaches a different refusal.
- Each scale constant the WP states is pinned against a committed program
  output, never a quoted number.
- Each lifted `.pcr` refusal round-trips through rietx and through an oracle
  of FullProf's measured reading.

```sh
.venv/bin/python -m pytest tests/test_projects_fullprof.py tests/test_projects_topas.py tests/test_projects_gsas.py tests/test_projects_gsas2.py tests/test_writers_refuse_magnetic.py tests/test_magcif.py -n auto --dist loadgroup
.venv/bin/python -m pytest tests/test_manual.py tests/test_manual_api.py tests/test_skill.py tests/test_docs_consistency.py -n auto --dist loadgroup
.venv/bin/python -m ruff check src tests examples
```

## References

- Issues #715, #716, #721, #722, #723 (mustachefeeling, 2026-10-05); PRs
  #731 (#715's message), #713 (#709's P1 restatement), #720 (#714's moment
  flags), #710 (#706/#707, TOPAS origin choice 1 and special positions), all
  open from the fork on 2026-10-05.
- [1527](1527-foreign-files-spell-a-species-as-the-program-does.md): the
  oracle pattern. [1543](1543-a-gsas-gaussian-width-is-a-variance.md): the
  same contract for one GSAS width constant. [1118](1118-foreign-model-files.md)
  and [1328](1328-magnetic-interchange.md): the writers and the magnetic
  writer this extends.
- *International Tables for Crystallography* Vol. A (2005), Table 5.1.3.1: the
  hexagonal ↔ rhombohedral (obverse) transformation.
- Rodríguez-Carvajal, J. (1993). *Physica B* **192**, 55-69, and the FullProf
  manual: the `.pcr` fields named here. TOPAS Technical Reference: the `str`
  keywords (specification only, per ATTRIBUTION.md).

## Handover log

- **2026-12-27, second entry** (ghostshift runner, branch `hunt14-fixes-1227`) — what another program's file says of
  its instrument now reaches the user, for four of the gaps the entry below left.
  **What it means:** someone who refits a finished refinement in rietx starts from its beam, its widths and its zero,
  or is told which number to type in.
  - *Polarisation.* A file's K is named where an `Instrument` preset sets another one at that wavelength, to the
    third decimal (Yue, 2026-12-27: "Yes to all of the smaller ones", this comparison among
    them). `topas.to_instrument` now sets K from `LP_Factor`, as the FullProf call did. The conventions
    were checked on numbers: FullProf K = 1/(1 + Cthm) under `Ilo` 0, GSAS-II `Polariz.` = K at `Azimuth` 0, TOPAS
    K = 1/(1 + cos²c), GSAS `POLA` = K at `IPOLA` 0. They reproduce FullProf's `CORR` to 3e-5 and GSAS-II's `Icorr` to 4e-4. A GSAS `IPOLA` away from 0, a GSAS-II azimuth and a Jana
    polarisation are named in the file's own words with no K. The rule that left K out was Claude's (`4bdfd02fb3`, `54b200e642`).
  - *`Asy1` to `Asy4`.* `fullprof.to_instrument` reads the file without them, and a warning says how far they move
    the top of a peak at each end of the range. The formula follows FullProf's own PbSO₄ curve to 0.03 %. The manual's
    printed F_b does not, and F_b = (4z² − 3)·F_a does. 20 public patterns that were refused now read.
  - *`phase=`.* The advice says every phase takes the chosen width, and names `lor_size` and `lor_strain` for a
    broader phase's own.
  - *TOPAS.* A `str` with a space group, a cell and no `phase_name` is read as `phase N`, with
    `TOPAS_PHASE_UNNAMED`. No shift held a claim on it. Of 315 `.inp` files on disk, one changed.
  - *GSAS-II's isotropic size and microstrain* go on `lor_size` and `lor_strain`. They were dropped without a
    message. The widths equal 137 stored reflection lists to 0.08 %. A size in a time-of-flight histogram, and one size
    at two wavelengths, are named with the reason.
  - *`gsas2.to_instrument`, a new public name, in a commit of its own on top.* It builds the instrument of one
    constant-wavelength histogram, by the `.instprm` reader's conversions. `Shift`, the surface roughness and a capillary's
    `Absorption` go on the geometry. Seven published projects differ from GSAS-II's stored curves by 2.1 to 5.0 % at the
    file's `SH/L`, and by 0.5 to 1.8 % with both axial terms multiplied by 1.59. Two of them hold `SurfRoughA` at
    1000, which strengthens the low angles; without the pair they differ by 12.3 and 16.3 %. It is carried, and
    `GSAS2_GPX_ROUGHNESS_UNPHYSICAL` says to refit without it. On the projects on disk, the
    refusals are the time-of-flight banks, 36 detector slices with an azimuth, 3 with a `Z` and GSAS-II's own PbSO₄
    X-ray histogram, whose Gaussian width goes negative above 74.6°, inside its range. GSAS-II draws those peaks
    with no Gaussian part, and `read_gsas2_instprm` reads the same numbers. The refusal follows
    `fullprof.to_instrument`'s rule (WP-2326). **The name is ruled:** Yue, 2026-12-27: "Yes to all of the smaller ones", this name among them.
  - *Settled by Claude, with the blind check's pick.* (1) K is named where it differs, with a rounding tolerance
    alone: the check's pick, over a threshold of 0.03. (2) The `Asy` file is read, the term left out: the check's
    pick. It also asked the warning to name `axial_sl` and `axial_hl`. That part was measured on PbSO₄ against
    FullProf's cell and not followed. The cell is about 300 ppm off with the zero held, 14 to 71 ppm with the zero
    refined, and about 700 ppm with the axial terms refined too (on FullProf's calculated curve 300, 24 to 51 and 580 ppm). So the warning names the zero, and says to refine
    the axial terms on a standard. The check would have flipped to an opt-in argument at one esd: a is
    2.2 of rietx's esd off with the zero refined, b is 0.5 and c 1.5. (3) The unnamed `str` under a made name: the check's pick.
  - *The audit review* (the read-only `generality-review` agent) found nothing at the wrong tier. It asked for
    corrected wording in five rows and for the time-of-flight and two-wavelength cases above, and got them. It also
    says the three-decimal comparison of K is a number of ours that decides a warning, so Yue should see it. It
    follows the digits a file writes. A looser one hides a real difference, and a tighter one fires on rounding.
  - *Left.* **Neutron files of Mn₂AlB₂ at 1.6 to 200 K** keep a peak offset of 0.07 to 0.08° at the file's values,
    with or without the asymmetry, where the 298 K file has none. It needs a FullProf run.
  - *Left.* **GSAS-II's capillary displacement changed between versions.** The positions stored in 11 projects follow
    half the shift `DisplaceX` and `DisplaceY` state, and one saved by version 5802 follows the whole of it. A `.gpx`
    does not say which rule wrote it, so the two stay named and unconverted. No project on disk has a
    `Transparency`, or a size or strain with a Lorentzian share other than 1.
  - *Left.* `test_audit_table.py::test_an_audited_row_carries_its_evidence` fails on `AXIAL_START_TAIL_FWHM`, a tier 3
    row with no dated approval. It fails the same way on the base commit.

- **2026-12-27** (ghostshift runner, branch `hunt14-1227`, commits prefixed WP-1118) — forty-one public projects
  were opened as a stranger would open them, and four kinds of file that were refused now read.
  **What it means:** someone who brings a finished GSAS, GSAS-II or FullProf refinement gets it open more often.
  Where every term is carried, rietx draws the curve that program drew.
  - *The projects.* 5 GSAS `.EXP`, 16 GSAS-II `.gpx`, 11 FullProf `.pcr` and 9 TOPAS `.inp`, all openly
    licensed. None is committed. Phase scales and a background were solved, and every other value stood
    at the file's.
  - *Refused, and now read.* A `.EXP` with an unused default profile set of an unknown function (5 of 5). A
    `.pcr` phase with two elements on one site (4 of 40 public nuclear phases). A `.gpx` saved by the packaged
    GSAS-II (7 of 7). An `.instprm` with a negative `SH/L` (1), which GSAS-II draws as 0.002.
  - *The curve.* Seven GSAS-II laboratory projects differ from the stored curve by 0.4 to 1.8 % (unweighted R)
    once `SH/L` is multiplied by 1.59 and the named surface roughness is declared. At the file's `SH/L` the
    five with no roughness differ by 2.1 to 4.3 %. GSAS-II's axial sum has one point on broad peaks, and the note now says so.
    The four-phase X-ray `.pcr` stores no curve. With each phase's own width its weight fractions are 68.6(9), 2.6(4),
    6.1(6) and 22.7(8) %, where FullProf has 67.9, 2.6, 6.2 and 23.3. Rwp is 16.9 %, where FullProf states 18.8 %.
  - *The fit.* Three of those `.gpx` were refitted from the file's answer. Every cell, strain and displacement
    stays within 2 of rietx's esd, and Rwp is 0.06 to 0.15 points below GSAS-II's.
  - *Left, for Yue.* **The polarisation a file states is not named.** A TOPAS file with `LP_Factor(90)` states
    K = 1, and a laboratory instrument here has K = 0.5. At K = 0.5 the fit gives B = -0.63(12) Å², and at
    K = 1 it gives 1.13(11), where TOPAS has 1.12(5). No message says so, since `import_loss` leaves out what nearly every
    file states. The manual's TOPAS table has the conversion. Lean: name K where it differs from 0.5, for
    every format, in `IMPORT_FIELD_NOT_CARRIED`.
  - *Left, a message.* `fullprof.to_instrument` refuses phases of different X and Y and says to pass `phase=`. That call
    then puts one phase's width on every phase and says nothing. On the file above it moves the main phase to
    71.7 %. The other phases need `lor_strain` and `lor_size` of their own, and a difference can be negative.
  - *Left, for Yue.* `fullprof.to_instrument` refuses Asy1 to Asy4 away from zero (13 of about 40 public files). A `.gpx`
    has no route to an `Instrument`. A TOPAS `str` with no `phase_name` is refused, with the right remedy. A
    constant Lorentzian width `Z` is refused, and three public `.gpx` state one at 0.036 centidegrees.

- **2026-12-26, names** — Yue, on the new names: "looks reasonable but double check for agent ambiguity first". Three fresh agents read the names alone, and Claude
  chose these replacements from what they misread. No release had the old ones, so nothing migrates. Entries below keep them.
  - `IMPORT_SETTING_NOT_CARRIED` is now `IMPORT_FIELD_NOT_CARRIED`.
  - `Gsas2Phase.phase_texture_order` is now `Gsas2Phase.harmonic_texture_order`.
  - `IMPORT_CORRECTION_NOT_CARRIED` and `refine_commands` stand.

- **2026-12-26, third entry** (ghostshift runner, branch `gsas-corrections-1226`) — a structure built
  from a `.gpx` carries its March-Dollase ratio, extinction and Stephens strain.
  **What it means:** someone who opens a GSAS-II refinement of a textured or strained sample starts from
  the intensities and widths GSAS-II computed, where they had a warning and three numbers to type in.
  - *The measurement.* GSAS-II 5.12.0's functions were run on sixteen Laue settings with 62
    reflections each (`tests/data/make_gsas2_corrections.py`, golden `gsas2_corrections.json`).
    March-Dollase agrees to 1.5e-14 at r = 0.4 and 2.5, with the same r. Stephens strain agrees to 9e-16
    once each coefficient is multiplied by GSAS-II's integer. The extinction coefficient is the same
    number. The factor agrees to 2e-8 below x = 0.25 and differs by up to 1.2 % near x = 2, because
    GSAS-II truncates the Laue series (WP-2044).
  - *Not measured on a real project.* No public tutorial `.gpx` has a ratio other than 1, an extinction
    or a generalized strain, so the evidence is the functions and not a fit.
  - *Not carried, and named with the reason:* values that differ between histograms, a time-of-flight
    pair, a strain whose Lorentzian share is not 1, and the two defective terms below. Absorption and
    roughness are the same numbers as `Geometry.mu_r` and `RoughnessSuortti`, and a `Structure` has no
    place for them. rietx's cylinder absorption is another fit (up to 1.6 % at µR ≤ 1).
  - *Defects found in GSAS-II, recorded here and in the manual only.* `GSASIIspc.MustrainCoeff` writes
    `l*k**3` twice and leaves out `h*k**3` in S310 on rhombohedral axes. Its S301 for −31m is `4*l*h**3`
    alone. Neither is the same for equivalent reflections. Its strain coefficients also mean twice the
    spread in d on a time-of-flight bank as on a constant-wavelength one.
  - *Two defects of ours, fixed.* The warning named an absorption on a Bragg-Brentano histogram and a
    roughness on a Debye-Scherrer one, where GSAS-II applies neither. A pair's harmonic texture was built
    under a phase-wide `SH Texture`, where GSAS-II reads no pair's entry.
  - *The writers are unchanged.* GSAS-II's CIF importer reads no preferred orientation, extinction or
    strain, and an `.instprm` holds no absorption or roughness. The manual says what to type.
  - *The `.EXP` warning stays.* LAUR 86-748 p. 136 prints rietx's function, then a second form for an axis
    along the beam. Which record field chooses is not established. GSAS-II's `.EXP` importer reads only
    the harmonic records. Every public `.EXP` found has a ratio of 1. One `.EXP` with another ratio and its
    computed pattern would settle it.
  - *Settled by Claude, checked by a blind decision-check:* the rules above. The check asked for an info
    that the strain coefficients were converted, as the texture has. None was added, because the
    conversion is exact in every geometry rietx carries it to, as Uiso to B is. The texture's holds under
    one geometry only.
  - *For Mike:* whether a time-of-flight pair's extinction and strain should be carried. Both are named,
    as before.

- **2026-12-26** (ghostshift runner, branch `import-loss-1226`) — each project reader and the CIF
  reader now name what the built structure lacks.
  **What it means:** someone who opens a GSAS, GSAS-II, FullProf, TOPAS or Jana refinement is
  told that its intensities used a preferred orientation, an extinction or an absorption that the
  structure does not have. Before, the term stayed on the parsed model, and rietx computed other
  intensities from the same atoms without a word.
  - *The check.* `tests/test_import_loss.py` and its FullProf and TOPAS twins sort every record,
    key and parsed field into carried, named, refused or silent with a written reason. Each field's
    row is measured: the test plants another value and looks for a change in the built objects or
    the notes. A key nobody sorted, in a file of the repository or in a user's, is named.
  - *Counts of parsed fields* (carried, named, refused, silent): GSAS 14, 16, 7, 56; GSAS-II 20,
    21, 4, 43; Jana 11, 9, 10, 17; FullProf 16, 13, 8, 30; TOPAS 29, 2, 11, 41.
  - *Two codes*, from `io/projects/import_loss.py`. `IMPORT_CORRECTION_NOT_CARRIED` (warning) is a
    term of the file's intensities. `IMPORT_SETTING_NOT_CARRIED` (info) is an unusual setting or an
    unknown record.
  - *Settled by Claude, checked by a blind decision-check and the generality review:* the info
    names only what is unusual in a file. The first version also listed the wavelength, widths,
    range, scale and refine flags, and so fired on nearly every file. The ruling of 2026-10-23 says
    a diagnostic fires only where it tells one fit from another. Those values stay on the model.
  - *Settled the same way:* a March-Dollase ratio in a `.EXP` or a `.gpx` is named and not carried,
    because no output of either program here measures whether rietx's r is that ratio or its
    inverse. One GSAS-II run would settle it. A rigid body in a `.gpx` goes under the constraints'
    code, since its atoms are read. A CIF's preferred orientation and extinction are an info, since
    they belong to the authors' specimen. Its counted hydrogens without coordinates are a warning.
  - *Left to the maintainer:* whether a modulated `.gpx` phase, a `.pcr` with `In`/`Fin` on an atom
    and one with `Irf = -1` should be refused. Each builds today, now with a warning.
  - *TOPAS also changes what it builds, once.* The sites of a `dummy_str` after a `str` joined the
    phase above it. The Technical Reference makes the two siblings (§ 5.1), so the reader now stops
    the phase there. A build without `constraints=` counts the ties it leaves out.
  - *Not established:* what FullProf's `2nd-muR` and its `Ilo` values past 3 do, and what a
    `dummy_str` adds to TOPAS's calculated pattern. The table of TOPAS file-level keywords comes from
    an older manual, so a newer keyword may show as unknown.
- **2026-12-26** (ghostshift runner, branch `topas-po-1226`) — A TOPAS file now carries a phase's
  preferred orientation and texture, so TOPAS can compute the intensities rietx does. Before this, a
  plain `write_topas_inp` left both out, and only a caller who passed `diagnostics=[]` was told.
  - *March-Dollase, written.* `scale_pks` holds the equation of the Technical Reference (version 5,
    § 11.5.4, p. 142) over `str_hkl_angle`, in every kind of file. The sum over equivalent planes is
    spelled out with `Mi` and `M`, because the manual does not say in words that `Multiplicities_Sum`
    divides by M. The `PO` macro is not used, because its r is not defined in words either. An
    independent evaluator agrees with rietx's factor to 1e-10 on seven crystal systems.
  - *March-Dollase, read.* `TopasPhase.preferred_orientation` comes from an equation equal to
    March-Dollase's by value, at two values of its name. `PO(…)` is reported as before. The manual
    does not say whether its argument is r or 1/r, and a foreign number is measured against the
    program's own output, never adopted from its prose (root CLAUDE.md § Conventions). The blind
    check sent it to the maintainer, since a reader would be picking a reading. The code that reads
    the macro, with its tests, is the parent of the commit "WP-1911: the PO macro stays reported".
  - *Texture, written with `instrument=`.* It is rietx's own series, as polynomials in `H K L`. The
    coefficients are for the written cell. The reader reports it and does not take it back.
  - *f′ and f″.* A pair in `Dispersion.overrides`, and `dispersion=None`, are written as
    `f0_f1_f11_atom`. rietx's own table is still not written. The `.prm` and `.instprm` writers name
    a chosen pair.
  - *A sibling defect.* A term the TOPAS writer always names (extinction, a magnetic-only width, r)
    lost its tie under `free=` and was written as a held number. It is now an equation.
  - *The table.* `tests/test_export_loss.py` sorts every field of `Phase`, `Atom` and `Instrument`
    for each writer: written, refused, named, or silent with a reason. A new field fails there until
    somebody sorts it. No row is silent about a term that moves the pattern, except where no file of
    that format can hold it for any model. "Named" still means a call without `diagnostics=` is not
    told. That is the maintainer's to change, since a call that works today would raise.
  - *Settled by Claude with a blind check:* March-Dollase as the equation with its sum spelled out;
    an equation read by value; the texture as rietx's series; only a chosen f′ and f″ written; the
    `.prm` and `.instprm` note; the tie as an equation. The check leaned to `Multiplicities_Sum` for
    the first, unless the manual prints the loop. It does (Table 3.1, p. 16). The check also asked
    for a diagnostic where a free cell meets a texture. The file's header says it instead, since the
    effect is a tenth of a coefficient's esd and the row would fire on every textured export.
  - *Not generalised.* rietx's model holds one March axis, so two directions with a fraction have
    nothing to write.
  - Next: the TOPAS run in § Tasks, with one file that uses `PO(…)`.

- **2026-12-24** (C-f, PR #2224, review round; still a draft until WP-1918's I-c). A supercell's
  magCIF now names the parent setting its child transform is stated in. A parent typed as a bare
  `P 4/n m m` was written bare, beside a transform in origin choice 1, and a program that takes the
  bare symbol as choice 2 puts atoms off the parent's orbit.
  - Done:
    - `magnetic_supercell` records the setting it used (`P 4/n m m:1`) for a bare symbol with two
      settings. A symbol with one setting, or one that names its setting, is kept as typed. A
      project saved before this holds the bare symbol and still writes it bare.
    - A k component with a trailing newline, or with a digit outside ASCII, is refused like any
      other that is not a number. Before, the first split the loop row and the second wrote a file
      gemmi cannot open.
  - Measured, on synthetic parents read back with gemmi's operations: with the bare symbol taken as
    choice 2, 24 of 36 child atoms are off the orbit for `P 4/n m m` at k = (0, 0, ½), 16 of 20 for
    `P n n n` at (½, 0, 0), and 172 of 200 for `F d -3 m` at k = 0. With the setting written, every
    O of 372 synthetic supercells (28 spellings of a parent symbol, 7 k, both `nuclear_group` values) is on its
    parent's orbit.
    - The manual, `Structure.to_cif` and the release notes now say that rietx refuses the file of a
      magnetic supercell on reading.
  - Next: unchanged, I-c first. What I-c needs from this writer is in the PR body.

- **2026-12-24, second entry** (ghostshift runner, PR #2628) — A model that rietx writes for another
  program can hold things the file cannot. Each writer now either refuses such a model or says what
  the file lacks. Before this, a file could leave out a peak-shape equation, the restraints, an
  absorption correction or the refine flags, and the user was not told. A file that would make the
  other program compute a different pattern is refused unless the caller asks for it. A loss that
  leaves the pattern alone is named. The GUI's export always asks for the file, so it still writes
  every one and shows the list first.
  - Done, one decision per kind of loss (settled by Claude with a blind check on 2026-12-24, under
    the defaults the maintainer accepted on 2026-12-18, WP-2378):
    - *Peak equations.* TOPAS with `instrument=` and FullProf refuse one, and name it under
      `strict=False` (`EXPORT_SETTING_CHANGED`). The `.EXP`, the GSAS-II CIF, the `.prm`, the
      `.instprm` and a TOPAS `str` name it under their own codes. `tail_extent` is the peak tail,
      which each writer already refused or named.
    - *Restraints and rigid bodies* are named at either `strict` by TOPAS, FullProf, the `.EXP`
      and the CIF, those across phases included.
    - *Refine flags.* TOPAS writes the stored flags of the instrument and of the sample widths,
      as its docstring and its file header said it did. It names any it cannot write, such as a
      wavelength's. `p1_expand=True` with nothing beside it writes every copy held and names them.
      FullProf gives codewords to the structure alone and names the rest.
    - *`write_topas_inp(instrument=)` without `pattern=`* names each instrument term away from its
      off state. One comment line in the file says what it never holds.
    - *A phase marked `"pawley"` or `"extracted"`* is named by TOPAS and the GSAS-II CIF too.
  - The absorption rietx works out by itself (left open by WP-2378's 2026-12-17 entry). On main,
    run at 6499e8f8a, TOPAS refuses a stated `mu_r` or `mu_t` at the default, and it wrote an
    implied one without a word. FullProf refuses both. An absorption is implied in two ways. The
    user typed `capillary_radius_mm` or `thickness_mm`, which are empty in every preset and in the
    GUI's wizard. Or the geometry is `flat_plate_transmission`, whose sec θ factor is always on.
    - *A typed radius or thickness* now follows the stated one and is refused. The message names
      the setting that switches the correction off, and `strict=False`. Size: NAC at 1.54 Å in a
      capillary of radius 0.25 mm differs by 0.49 of the tallest peak after the best single scale;
      at 0.41 Å and 0.4 mm by 0.0001. Fluorapatite on a flat plate 0.05 mm thick, 0.009.
    - *A transmission plate* is refused too, stated absorption or not (below). rietx has no switch
      for its factor, so the message gives the size over the fitted range and `strict=False` alone.
      With `strict=False` the file is written and `EXPORT_SETTING_CHANGED` gives the size. Checked by a run:
      the GUI's export still writes such a project, with that note.
    - No example, tutorial, GUI example project or case in `tests/topas_export_cases.py` uses a
      radius, a thickness or a transmission plate, so none of them changes from written to refused.
    - A `mu_r` of 0 means no correction, and TOPAS refused it on main. It is written now.
  - **A transmission plate is refused at the default: settled by Claude under the 2026-12-18 ruling.**
    Yue accepted that day that a file which would state a different pattern is refused at the default
    (WP-2378). FullProf's writer already refuses this model, and the generality judge failed the
    exception an earlier state of this PR made. *The alternative* is to write the file with a warning.
    Its case: a refusal stops every default export of that geometry, which worked before, and the user has nothing
    to switch off in rietx. It loses because `strict=False` is the way on, and because a caller who passes
    no `diagnostics=` would see no warning. The size, as the pattern with the factor against the
    pattern without it (`Kα1` alone, no background):

    | Structure | Radiation, 2θ | sec θ, last over first | Largest difference after the best scale, of the tallest peak | Common shift of B that stands in for the factor | What is left after it |
    |---|---|---|---|---|---|
    | NAC | Cu, 10-120° | 1.99 | 0.066 | −0.87 Å² | 0.017 |
    | NAC | Cu, 10-80° | 1.30 | 0.044 | −0.69 Å² | 0.003 |
    | NAC | Mo, 5-60° | 1.15 | 0.009 | −0.13 Å² | 0.0003 |
    | Fluorapatite | Cu, 10-120° | 1.99 | 0.038 | −0.90 Å² | 0.009 |
    | Fluorapatite | Cu, 10-80° | 1.30 | 0.018 | −0.73 Å² | 0.002 |
    | Fluorapatite | Mo, 5-60° | 1.15 | 0.004 | −0.14 Å² | 0.0002 |

    So a refinement in TOPAS fits about as well, and every displacement parameter comes out low by
    about the shift in the table. Writing the factor into TOPAS would end the refusal. It needs a
    TOPAS run.
  - Measured:
    - Bytes, this branch against main c6972defa, Windows 11, Python 3.12. 582 writes over
      44 structures (18 CIFs in `tests/data` and 26 edited test models), each alone and with three
      instruments, and the four TOPAS cases of `tests/topas_export_cases.py`. 462 were written by both, and 351 of those are identical.
      The other 111 are TOPAS files with `instrument=` and no `pattern=`, and they differ only by
      the new header line. Both sides refuse the other 120, with the same text. No model that main
      wrote is refused here, since none of these declares an equation or an absorption.
    - Bytes again, one stored flag freed at a time on fluorapatite, 70 writes. Apart from that
      header line, a TOPAS file changes only where the freed flag was written held on main: a
      sample width, W, X, the zero shift, the displacement, S/L or a background coefficient. The
      `.pcr` never changes, and names the flag.
  - Gotchas: `flags_left_out` compares the parameter table's free rows with the names the writer
    recorded (`RefinedSet.carriers`), so a new way to write a free parameter records its name
    there, or the note names a flag the file states. No false row was found on the
    fluorapatite fit, with a named variable driving an oxygen B, with `tie_equal`, a free oblique
    moment, tetragonal ties, a P-spline background with everything free, or P 1 copies.
  - Not done: writing a peak equation, an absorption or the sec θ factor in TOPAS's own terms.
  - Review: `/code-review high` found six defects in the notes and all six are fixed. Five were
    free flags that a `.pcr` or a TOPAS note passed over or named wrongly: beside a lost
    absorption, on a phase restated from rhombohedral axes, with more than two emission lines, on
    an anisotropic site or a harmonic, and where one term is tied to another. The sixth is a partly
    held Chebyshev background, which TOPAS refines whole under its one `bkg` flag. The stored flags
    now reach that line, so the writer names the held coefficients (`export_loss.background_freed`).
  - Messages: `tests.reader_output` exits 0, since it runs no writer. A fresh subagent read all 47
    new texts without this session's reading. It would remove none. Taken from it: a flag note no
    longer says the file holds a value it may not hold, a refused peak equation is no longer
    advised to drop `instrument=`, which fails beside `pattern=`, and a rigid body's note says its
    atoms can be freed. Declined: merging the notes of a file without `pattern=` into one, since
    one note per term was settled on 2026-12-24 and the GUI lists them so; and rewording shared
    phrases that main already prints.
  - *Generality.* The `generality-review` judge read the 14 rows added or changed, and the two
    rules the table cannot see. All 14 rows hold. Four needed a corrected sentence or a citation,
    now made, and the measurement one of them cites is the table above. The two rules go to the
    maintainer whatever the verdict. Its sections on those two follow, unedited; the 14 tables that
    hold are not pasted.

    > **When an absorption correction counts as in use, and so refuses the TOPAS export**
    > (`export_loss.absorption_in_use`, `topas_input.instrument_items`)
    >
    > **weak; goes to the maintainer whatever my verdict.** The case for acting is stronger on the
    > physics, but the rule refuses two kinds of model where the pattern would not differ, and the
    > maintainer's open question on it has no recorded answer that I found.
    >
    > It sets when a default write is refused, which is an automatic action.
    >
    > | Question | Author's answer (where) | What I found | Verdict |
    > |---|---|---|---|
    > | 1. What it decides | "stated or implied, since the pattern changes either way" (`topas_input.py:777`) | At the default `strict=True`, a capillary radius or a plate thickness alone now stops the export. Before, WP-2378 named an inferred absorption only under `strict=False`. | a new default refusal |
    > | 2. Ambiguity | none given | First kind: whether rietx applies the correction is a fact of the model. | n/a |
    > | 3. Case against | none given | (i) A radius or thickness is declared, but rietx cannot estimate µ (an absorption edge, a missing element, an energy outside the tables). It then leaves the correction off, so file and rietx agree. (ii) A Bragg-Brentano specimen so thick that 1 − exp(−2µt/sinθ) equals 1. In both, the refusal's "the file would compute a different pattern" is false. Also, neglected capillary absorption is taken up exactly by scale and Biso, so some refiners would export anyway. | real but narrow |
    > | 4. Case for | "differs from the same model without one by 0.49 of its largest peak, after the best single scale" (`topas_input.py:778`, NAC, 0.25 mm radius, 1.54 Å) | A large effect, and it would bias Biso in silence. The FullProf writer already uses this function, so the writers now agree. A stated `mu_r = 0` is correctly accepted. The refusal names the setting to clear, and `strict=False`. | stronger |
    > | 5. Tier | none given | 1 by physics. The rule matches `CompiledModel._absorption` (`model/forward.py:2226`) except in cases (i) and (ii). | mostly holds |
    > | 6. Families | NAC, one pattern | A size check in rietx arithmetic. The 0.49 is in a code comment and not yet in the WP. | citation owed |
    > | 7. Record | the raised error, or `EXPORT_SETTING_CHANGED` under `strict=False` | Yes. | holds |
    >
    > The open question: WP-2378 (`docs/wp/2378-the-gui-swap.md:1531-1543`) held this change back
    > because "Under the default that change would refuse such a file", and joined it to the
    > maintainer's question on defaults. The ruling of 2026-12-18 accepted `strict` and the
    > writers' defaults as then built. I found no ruling on inferred absorption.
    >
    > Evidence that would change the verdict: a recorded ruling, plus either a test of whether the
    > correction really acts, or a message that says "may" in cases (i) and (ii).

    Author: the refusal is settled by Claude (the shift lead, 2026-12-24) under the 2026-12-18
    defaults, which refuse a file that computes a different pattern. The message now says "can
    compute", which covers (i) and (ii).

    > **Writing a transmission plate with no stated absorption with a warning, not a refusal**
    > (`export_loss.plate_factor_alone`, `topas._plate_diagnostics`)
    >
    > **fails; goes to the maintainer whatever my verdict.** The case against is stronger: rietx's
    > FullProf writer refuses the same model at the same default, and the reason given does not
    > account for `strict=False`.
    >
    > | Question | Author's answer (where) | What I found | Verdict |
    > |---|---|---|---|
    > | 1. What it decides | "that geometry cannot switch it off, so refusing it would refuse every such export" (`topas.py:6762`) | It writes a file whose pattern differs from rietx's, at the default setting. | an exception to `strict` |
    > | 2. Ambiguity | none given | First kind: the factor always acts in rietx. | n/a |
    > | 3. Case against | none given | The FullProf writer refuses this model under `strict=True` (`fullprof.py:5180-5267`), and WP-2378 records the GSAS-II writers refusing a transmission geometry. Design Rule 5 (*Convention*) asks a departure to state its reason in the WP; none is there yet. `strict=False` already exists as the way to export. A caller who passes no `diagnostics=` gets only a comment in the `.inp`. The effect is large: the factor changes intensity by 1.99 times across 10-120°, about 0.9 Å² in B. | stronger |
    > | 4. Case for | "`plate_factor_words` gives the caller the size instead" (`topas_input.py:783`) | Fair points: the user has nothing to clear in rietx; the default used to write this file with no warning, so it is now better than before; and the size is given over the fitted range. The cost of refusing is one extra call with `strict=False, diagnostics=[]`. | real but smaller |
    > | 5. Tier | ITC C Table 6.3.3.1 (3a), in the `TOPAS_FIELD_NOT_WRITTEN` row | The factor is tier 1. The choice to warn rather than refuse has no source. | none given |
    > | 6. Families | NAC and fluorapatite | Rietx arithmetic, a size only. | n/a |
    > | 7. Record | `TOPAS_FIELD_NOT_WRITTEN` | Yes, if a list is passed. The export dialog calls it "Absorption correction", though no absorption is stated; "Plate volume factor" would be truer. | minor |
    >
    > Two ways to settle it: refuse here under `strict=True`, as FullProf does, with `strict=False`
    > as the way out; or make the FullProf writer warn too, and record why in WP-1911. Both change
    > a default for transmission users, so the choice is the maintainer's.
    >
    > Evidence that would change the verdict: a maintainer's ruling for the exception, or both
    > writers treating the model alike with the reason in the WP.

    Author: changed after this verdict. The writer now refuses the model at its default, the first
    of the judge's two ways, and `topas._plate_diagnostics` is gone.
  - Tests (Windows 11, Python 3.12, `[dev]`, main c6972defa merged): the 37 test files of the
    writers, their readers, help, audit table, skill, manual and GUI file menu, slow rows
    included, 3316 passed, 1 skipped, 4 xfailed. Ruff, Vale, the audit, skill, rulebook and
    printout limits and a fresh `sphinx -W` build pass.
    Fast selection at a9a224c03, the last commit that touches code: 24103 passed, 642 skipped,
    44 xfailed. Main's own count was not measured. The 18 tests added take 3.4 s in all.
    After the plate's refusal, with main a0a97dea8 merged: the export-loss, TOPAS, FullProf,
    help, audit-table, skill, manual, docs-consistency, portability and GUI file-menu tests, slow rows included,
    gave 2482 passed, 1 skipped and 3 xfailed. Ruff, Vale, the audit and printout checks and a fresh
    `sphinx -W` build pass. The fast and the slow suite were not run again after it.
  - Next: Parts B to D's decisions as before.

- **2026-12-24** (ghostshift runner, #2582 only, PR #2611). A FullProf file written from a fit
  does not hold the fitted background. It holds two points at height 10 that FullProf does not
  refine, and until now only the GUI's export window said so. The writer now tells a Python caller
  too, whether or not it is asked to be strict. The GSAS experiment file does the same for a
  phase's sample broadening, preferred orientation, texture and extinction. Both name a phase
  whose peak intensities rietx refines or holds without its atoms, since the file states the atoms
  as if the fit had used them. No
  written file changes, and nothing is refused that was not refused before.
  - Done:
    - One new warning code, `EXPORT_FIELD_NOT_WRITTEN`, raised by one helper,
      `export_loss.not_written`, that both writers call. It says what the file does not state, what
      stands in its place, whether that is held, and what to do in the other program.
    - `.pcr`: named when `instrument=` is given and its background is not a manual one. FullProf
      has forms for a fitted background (`Nba` 0, -3 and -5), and this writer does not translate
      one into them. The advice is to set a background in FullProf. Freeing the two heights is not
      offered, because it gives one straight line.
    - Without `instrument=` the same two points are written and nothing is said. The call gave no
      background to lose, the docstring says the widths and radiation are placeholders too, and a
      warning would fire on every such call. *Settled by Claude under Rule 1's "attention is a
      cost"; the alternative was to warn there too.*
    - `.EXP`: one note per file, naming each of the four terms that is away from its off state, by
      phase, with its value where it is one number, so a width of 1e-9 and one of 0.3 read
      differently. Three phases with two widths each make a message of 366 characters. A texture
      gets its own reason: GSAS keeps it on the phase, in `CRS<phase>  OD` records
      ([EXPGUI's `readexp.tcl`](https://github.com/ccdc-opensource/dash/blob/5f72b6f6e078/expcli/readexp.tcl),
      revision 1.2, `ODF*-get` and `-set`), and the other three with a histogram
      (`tests/data/FAP.EXP`'s `HAP` records). A stored `lor_strain` under a Stephens block is not
      named, since rietx ignores it. The GUI's list reads the same rows, so a texture or a Stephens
      block whose coefficients are all 0 left that list.
    - Both writers: one note for the phases marked `"pawley"` and one for those marked
      `"extracted"` (`export_loss.intensities_not_written`), since the file states atoms the fit
      did not use. The advice differs. A `"pawley"` phase can be fitted without a structure in the
      other program too. An `"extracted"` phase holds measured intensities and refines the scale to
      reach a weight fraction, so FullProf's counterpart is `Jbt = 3` with `Irf = 2`
      (`docs/practice.md` § A structure-free phase beside a structural one). No GSAS counterpart
      was found, though GSAS-I was not surveyed for one, and the note says a structure-free fit
      there gives no meaningful weight fraction. The held table is |F|², with the multiplicity,
      Lorentz-polarisation, absorption and roughness divided out (`Refinement.extracted_phase`).
      Which form a `Jbt = 3` file expects is not checked. A
      phase fitted under `mode="pawley"` or `"lebail"` stays silent, because the `Structure` does
      not record the mode. A phase with only the placeholder atom needs no note. Measured at
      0cbabb6eb, one fitted by Pawley or Le Bail went out as a carbon atom at the origin with
      nothing said. WP-2358 (PR #2601) then made all four writers refuse it, measured at 652a88196.
    - The docstring sentence that called the background "the receiving program's to refine" is
      gone, because the file holds it.
    - `tests/test_export_loss.py` sorts every field of `Phase`, for each of the two writers, into
      written, named, refused or silent with a reason, and measures each row on the file and the
      diagnostics. A new field fails until somebody sorts it.
    - Audit rows, help entry, skill row, two manual pages, release note and a silence pair.
  - Measured: 11 ways of calling eight writers (the six foreign ones, `Structure.to_cif` and
    `save_instrument_profile`), against 29 features of a structure and 23 of an instrument, changed
    one at a time, at both `strict` values. A feature is dropped without a word when the bytes and
    the diagnostics both stay the same.
    - `write_gsas2_phase_cif`, `write_gsas_prm`, `write_gsas2_instprm` and the TOPAS writer name
      what they lose under their own codes (`GSAS2_CIF_FIELD_NOT_WRITTEN` and its siblings).
      Those codes keep their names here: renaming a published code is a break nobody asked for.
    - What a format never holds for any model stays silent, as WP-2006 § Rulings 9 has it: the
      phase scale and refine flags in a phase CIF, the background in an `.instprm` and a `.prm`.
    - `to_cif` and `save_instrument_profile` have no diagnostics channel, so they can name nothing.
      Neither was given one.
    - The probe did not cover a rigid body, a table or stored extracted intensities (the field
      table does, for the FullProf and GSAS writers), nor a λ/n harmonic,
      a magnetic phase, or a parameter's bounds apart from its refine flag. The writers of results
      (`write_refinement_cif`, the reflection, fraction and recipe tables) were not probed.
  - Found and not built, since #2582's settlement does not cover them:
    - **A phase's peak equation** (`Phase.peak_equations`, such as a Lorentzian width written as an
      equation) is dropped without a word by TOPAS, FullProf, GSAS and GSAS-II's CIF. So is an
      instrument's `shift` equation, by TOPAS, FullProf, the `.prm` and the `.instprm`. The other
      program then computes other peak widths or positions. An instrument's `tail_extent` equation
      is refused or named. This is the one that matters, and it probably wants a refusal under
      `strict=True`, as the peak tail gets.
    - **Restraints** (a phase's and the structure's) are named only by the GSAS-II CIF. A rigid
      body's atoms are written where the body puts them, and its constraint is dropped without a
      word by the FullProf and GSAS writers.
    - **A phase marked `"pawley"` or `"extracted"` with atoms of its own** goes out from
      `write_topas_inp` and `write_gsas2_phase_cif` with no word about its fitted intensities.
    - **`write_topas_inp(instrument=)` with no `pattern=`** reads the instrument for the scale and
      the extinction, and drops its zero shift, displacement, background and axial divergence
      without a word.
    - **An instrument's refine flags** are dropped without a word by `write_topas_inp` when no
      `free=` is given and by `write_fullprof_pcr`, which also holds a freed occupancy. The `.prm`
      and `.instprm` writers name theirs.
    - `GSAS2_CIF_FIELD_NOT_WRITTEN` also fires for a preferred orientation at r = 1 and a texture
      whose coefficients are all 0, where nothing is lost. Fixed 2026-12-25 (WP-2004).
  - Review: `/code-review high` found one defect, a stale GUI help-key fixture, now fixed. The
    generality judge and an independent check then passed the code and found wrong words: a false
    reason and poor advice for the FullProf background, and a false place for GSAS's texture. The
    entry above states the corrected version. A second look by the judge, at 7ddc0a0ca, passed four of
    the five rows. It found that an `"extracted"` phase got a `"pawley"` phase's advice, and that
    the manual's advice to change `Nba` alone would break a positional file. Both are corrected, and
    the judge then passed the split row. An independent code review of the same commit found no bug.
  - Tests (Windows 11, Python 3.12, `[dev]`), targeted files only, no fast or full selection, on
    main 2b8bb31a3: 1438 passed, 1 skipped, 3 xfailed over 20 files (the FullProf and GSAS writers
    and their readers, the GUI file menu, the audit table, help, skill and manual). The slow
    rows of those files were not run. 174 writes over every field of `Phase` match 7f019b824 byte
    for byte. `tests.reader_output` exits 0; it runs no writer. Ruff clean, Vale 0 errors.
  - Next: the maintainer's decisions on Parts B to D. Writing the fitted background itself is a
    possible later feature. FullProf takes points, or a Chebyshev series (`Nba = -5`), and either
    needs the pattern's 2θ range, which the writer is not given.

- **2026-12-22** (ghostshift runner, #2458 only, PR #2481). A GSAS instrument file whose zero
  offset is not zero is still refused, and the refusal now tells the user what to do. It gives the
  two offsets the number could mean, a factor of 100 apart. Then it says to set the field to 0 in
  the file, read it, and state or refine the offset in rietx. The old text also claimed that no
  real file holds such a value, and two files in this repository do. What GSAS itself means by the
  number is still not known.
  - Done:
    - `_read_icons`' message; the docstrings of `read_gsas_prm`, `_read_icons` and
      `from_instrument`, and the writer's own refusal; the clause in `src/rietx/io/CLAUDE.md`; the
      `tests/data/README.md` row; `reference/instrument-files.md` and `reference/foreign-models.md`,
      which now agree that GSAS has not confirmed centidegrees; a release note.
    - The test follows the message on both files that hold 0.04 (`gsas2_bt1_cu311.inst`,
      `mg090.Cu311.inst`) with `profile_set=3`: refused, field set to 0, read, and an offset of
      0.0004 moves every calculated line by +0.0004°.
    - The sign: GSAS-II's importer divides the field by 100 (`GSASIIfiles.py:251`) and its
      `GSASIIlattice.py` adds `Zero` to the calculated 2θ, the way rietx adds `zero_shift`. Both
      were read from GSAS-II's main branch today. GSAS's own sign is not measured, like its unit.
  - Siblings, not changed:
    - `io/recipe.py` (`_read_zero_shift`) already ends with a way through, and its claim that no
      committed recipe holds a non-zero `Zero` was not rechecked.
    - `write_fullprof_pcr`'s refusal of a non-zero zero shift says the writer "does not map it" and
      to set it to 0. `write_zero_shift=True` does map it, and the message does not name it. It is
      a writer's message with a different fault, so it waits for its own change.
    - The `IPOLA` refusal in `read_gsas_prm` names no way through either. It is another quantity,
      and what a non-zero one means is not established, so there is no true way through to name.
    - `GsasHistogram.zero`, which a `.EXP` gives, is reported in the file's own number, and
      `reference/foreign-models.md` states no unit for it.
  - Review: `/code-review` ran at `low`, not the skill's `high`, to save quota on a message change.
    It returned no result, so it counts as no review. The diff was then read once by its author.
  - Measured (worktree `[dev]` venv, Windows 11, Python 3.12, merged with main at the PR's
    merge commit): fast selection 19375 passed, 618
    skipped, 31 xfailed, 0 failed. One test of one case became one of two cases, so the branch adds
    one pass and no skip. The base count was not run.
    The two cases take 0.05 s together. `tests.reader_output` exits 0. Ruff clean, Vale 0 errors, Sphinx `-W` clean. The full
    selection did not run, since no computed number changes.
  - Next: the maintainer's decisions on Parts B to D. Step 4 of #732, a GSAS run that measures the
    `ZERO` unit, would let the reader take the value and retire this refusal.

- **2026-12-14** (C-f, PR #2224; a draft until WP-1918's I-c) — A magCIF rietx
  writes now states the parent a magnetic phase holds: its space group, the
  child transform and every k. Before, `MagneticSymmetry.parent` was read
  (WP-1918 I-b) and dropped on the way out, so a supercell phase went out as
  a k = 0 structure in its own cell and its k survived only in the JSON.
  - Done:
    - `magcif.write_magnetic_block` writes `_parent_space_group.name_H-M_alt`
      and `.child_transform_Pp_abc` as the record holds them, and every k in
      a `_parent_propagation_vector` loop keyed `k1` … in the record's order,
      a loop even for one k (`_parent_items`). A k is written `[kx ky kz]`,
      cif_mag.dic's list form and its own example's, with no component
      reduced; a component that is not a number is refused before anything
      is written. A `None` field is left out.
    - `WRITTEN_TAGS` and the registry carry the four tags (`.id` Key/Word,
      `.kxkykz` Describe/Real); `cif_mag.dic` was already in the registry
      test's dictionaries (1319). The nuclear group's symbol and operation
      loop were already written (1319's structure block).
    - The `write_magcifs` docstring ("the parent k where there is one") is
      now true; the TOPAS writer's parent-k refusal names the magCIF as an
      export that keeps k.
    - Tests: the round-trip comparisons now include `parent`
      (`_without_parent` gone); comparisons of files stating one structure
      against different parent statements use `_built`. The I-b pin is
      inverted (`test_the_parent_record_is_read_as_stated_and_written_back`).
      A supercell phase's file is checked through `read_parent` on the block;
      the read-back with parent and k is a strict xfail on `MagCifError`
      until I-c lifts the supercell refusal.
  - Gotcha: the file's magic line is `#\#CIF_1.1`, and CIF 1.1 reserves `[`
    at the start of an unquoted value, so the bracketed k is CIF2 syntax in
    a CIF 1.1 file, as MAGNDATA's own files are. gemmi splits it into three
    tokens, which is why the reader takes k off the raw text. Quoting it
    (`'[0 0 1/2]'`) would be valid CIF 1.1 and is read by rietx, but the
    dictionary's form is what every magCIF producer writes and so what other
    readers take; the maintainer's call if they prefer the quoted form.
  - Measured: `test_magcif`, `test_cif_registry`, `test_projects_topas`,
    `test_magnetic_supercell`, `test_magnetic_supercell_carrier`: 1088
    passed, 1 xfailed (Mac arm64, Python 3.12, `.venv-test`).
  - Next: rebase over I-c when it merges, drop the xfail marker (strict, so
    it fails until removed) and mark ready.

- **2026-12-01 (2nd session)** (ghostshift runner, #1853 item only, PR
  #1930). A TOPAS or FullProf file written from a structure's stored refine
  flags now refines what a rietx fit of the same flags would refine. Before,
  each flag was written alone. A tetragonal cell with `a` and `c` flagged
  came out with `b` held, so TOPAS, which takes no cell tie from the space
  group, refined it into an orthorhombic cell. A flagged 90° angle was
  written free, and a flagged atom on a fully fixed site was written free.
  Nothing said so. Now `b` follows `a`, a fixed angle is held, and the fixed
  site is refused, in both writers. A TOPAS file whose flags `@` and `!`
  cannot state uses the named form instead. FullProf applies the cell's Laue
  constraints itself (measured on 8.20, the switching page), so for the
  `.pcr` the cell half restates what FullProf does; the site half matters
  only if FullProf does not constrain special positions itself, which is
  not measured.
  - Done:
    - `topas_refined.stored_rows` (replacing `stored_free_paths`) reads the
      flags through one `ParameterTable`; both TOPAS routes and the `.pcr`
      codewords read it. A tied `.pcr` value shares its source's parameter
      number, the tie's coefficient as multiplier (`fullprof._codeword`).
    - The TOPAS plain form is kept where the table agrees with it
      (`topas._flags_misstate_the_table`); otherwise the named form, so
      PbSO4's flagged `y` on the mirror is now `y ! 0.25` beside `x S2_x`.
    - Two pins follow: the cubic `.pcr` round trip reads `b`, `c` back
      refined, and `test_site_twin_merged`'s hand edit targets the new form.
    - Four `.pcr` tests for the issue's rows plus a 4h site; all four fail
      on the pre-fix writer. `docs/docs/reference/foreign-writers.md`,
      `docs/docs/switching/fullprof.md` (its quoted `.pcr` cell line is now
      `41.0 41.0 51.0`, `examples/switching.py` asserting it) and the `.pcr`
      writer's docstring say what the codewords state.
    - Not changed, outside this item's fence: the agent skill's
      `references/api-io.md` says a written file's flags "reproduce the
      `Structure`'s `vary` exactly". A symmetry-tied flag now does not. The
      skill's live draft PR #1927 owns that file; a later skill edit should
      say the flags are read through the space group.
  - Review: `/code-review high --fix` found one real defect and fixed it
    (`8218e4ef5`): an (x, x, z) site with only `z` flagged wrote `x` and `y`
    refined, since a DOF was held only when one row followed it. It also
    moved the `.pcr` rows after the propagation-vector refusal. It flagged
    that a flagged sample width now refines on the `scale=` route too, with
    its bounds, where before neither route wrote it; that is the `free=`
    route's behaviour, now pinned by a test. Declined, with reasons: a flag on
    a tied row whose source is held is dropped without a diagnostic (a rietx
    fit drops it the same way and says nothing either); the plain TOPAS
    writer raises the table's refusals only when some flag is set (a
    structure the table refuses is one rietx cannot fit); with
    `floating_origin="hold"` the table's origin hold can land on a DOF the
    flags already hold, leaving the origin free (needs a table change,
    outside this item).
  - Measured (worktree `[dev]` venv, macOS arm64): fast selection at
    `8218e4ef5`, 16140 passed, 468 skipped, 30 xfailed, 4 failed. Three are
    the known spgrep 0.9.0 failures (`…_survive_a_process_that_imported_spgrep`,
    fixed on main by PR #1929). The fourth was this branch's: the switching
    example asserted the old `.pcr` cell line, fixed in `1c37ca489`; then
    `test_manual_api`, `test_manual`, `test_examples`,
    `test_projects_fullprof`, `test_topas_refined` and
    `test_docs_consistency` gave 464 passed, 1 skipped, 1 xfailed. The
    branch adds 12 tests (16 cases), 0.08 s together in that run. The base
    count was not run. `tests.reader_output` exits 0. Ruff clean; Vale 0
    errors (its warnings on `foreign-writers.md` are on lines not written
    here).
  - Not needed in the GSAS `.EXP`/`.gpx` writers: GSAS states one flag per
    cell and one per site's coordinates, each meaning "refine as symmetry
    permits" (`foreign-writers.md` § GSAS).
  - Next: the #1853 item closes when the PR merges. Parts B-D still wait on
    the maintainer's decisions (#722, #723, #721).
- **2026-12-01** (ghostshift runner, paused on quota; #1853 item only, branch
  `wp1911-topas-stored-free-paths`, no PR yet). Landed `798a6f5b1`: with no
  `free=`, the TOPAS writer reads the stored flags through one
  `ParameterTable` (`topas_refined.stored_rows`, replacing
  `stored_free_paths`). A tetragonal `b` is written under `a`'s name, a
  flagged symmetry-fixed angle is held, and a flagged fixed site is refused,
  on both the plain and the `scale=` route. The plain `@`/`!` form is kept
  where it states the table's reading (`topas._flags_misstate_the_table`).
  A general position's unflagged `y` stays held beside a free `x`, and the
  moment rule (modulus only) is kept. Tests added in
  `tests/test_topas_refined.py`; TOPAS writer tests 747 passed (worktree
  `[dev]` venv, macOS arm64). WIP `3e4a161fb`: the `.pcr` codewords read the
  same rows (a tied row shares its source's parameter number, multiplier =
  the tie's coefficient). **Next:** two tests still expect the old flags.
  `test_projects_fullprof.py::test_write_fullprof_pcr_round_trips_a_multi_phase_structure`
  needs the cubic `b`/`c` read back free, as `test_projects_topas.py` now
  does. `test_site_twins_merged.py::test_a_topas_file_with_the_site_off_the_mirror_reads_four_sulfur`
  pins TOPAS text that now differs: check it. Then add `.pcr` tests for the
  three #1853 rows, run the fast suite through `serial.py`,
  `tests.reader_output`, CI lint with Vale, and `/wp-handover`. Not
  generalised: the GSAS `.EXP`/`.gpx` writers (GSAS-II imposes site and
  cell symmetry itself, recall, not checked); the plain path's widths and
  Stephens block keep their own flags.
- **2026-11-03** — Part A's remaining reader and writer items are done, and
  the `.pcr` reader now says when it reads a file differently from FullProf.
  A test now reads a written R phase the way FullProf does, and it fails on
  the writer before PR #733. A `.pcr` with a bare R symbol beside a
  rhombohedral cell still reads on rhombohedral axes, and it now carries a
  warning that FullProf would refine the same file as a hexagonal cell. Yue
  ruled that direction on 2026-11-03. The TOPAS writer refuses a tie group
  whose members disagree, which its own reader would refuse. The magnetic
  family-group refusal now counts what each site loses. Part B, C and D's
  decisions and the GSAS-I measurement are untouched. PR #1370 (ghostshift
  runner, one session across a pause).
  - Done:
    - FullProf oracle `_fullprof_r_cell` (`tests/test_projects_fullprof.py`),
      held to the reporter's table first, mutation-checked against the
      pre-#733 writer.
    - `GSAS2_CIF_SETTING_IN_OPERATORS` no longer fires for an R axis
      choice: GSAS-II 5.8.4's `SpcGroup`, run as a black box, reads a bare R
      symbol on hexagonal axes, as gemmi does.
    - The TOPAS writer refuses a `tie_equal` group stated at two values
      (`topas_refined.render_slots`, at the reader's 1e-6 bar);
      `docs/docs/reference/foreign-writers.md` says so.
    - The `.EXP` writer's docstring says the setting suffix is not measured
      (`gsas.py` ~1868); the GSAS-I measurement task stays open.
    - The family-group refusal counts each site's positions under both
      groups and names the split sites, or says none is split.
    - `src/rietx/io/CLAUDE.md` § Project writers states the oracle rule.
    - Ruling (Yue, 2026-11-03), "read but notify": `to_structure` reports
      `FULLPROF_RHOMBOHEDRAL_AXES_ASSUMED` (warning) for a bare R symbol read
      on rhombohedral axes from the cell. `FULLPROF_ORIGIN_CHOICE` now covers
      the origin choice alone. Audit row tier 3 approved 2026-11-03, help
      entry, skill row, GUI help-key fixture.
  - Review: `/code-review high --fix` ran before the pause and landed two
    fixes (887e996bc). Declined: reusing `cell_volume` in the oracle, since
    an oracle shares nothing with the package. The fast suite then found two
    reds this branch caused, both fixed in 9d3b9346f: a warning code needs a
    silence pair (`tests/silence.py`), and the oracle rule took
    `src/rietx/io/CLAUDE.md` seven lines over its 565-line cap.
  - Measured: fast suite on the final tree (macOS arm64, `[dev]`, run alone through
    the serial lock): 13626 passed, 319 skipped, 34 xfailed. An earlier run
    on the tree before 9d3b9346f had 2 failed and 13623 passed; the one
    passed+skipped added since is the new silence pair. The branch adds 11
    cases (8 functions, 10 cases, plus that pair); no main baseline was
    measured here.
    `tests.added_test_times` (local junit, this run): 0.20 s over the 8
    added functions, none in the slow tail.
    `python -m tests.reader_output`: unchanged against the merge-base
    (e7f04f02a). `tests.audit_delta`: 1 added, 0 new at unaudited.
  - Generality (the judge's sections, condensed; its full tables are in
    the PR body):
    - `FULLPROF_RHOMBOHEDRAL_AXES_ASSUMED` (added code row: tier 3,
      ambiguity 1, response `warning`, approved 2026-11-03). **Verdict:
      weak.** The evidence for acting is stronger: reading the file on the
      axes its cell states keeps the crystal the file's author meant, and the
      maintainer ruled for it. The row's weakness is in what it certifies. It
      labels the ambiguity kind 1 (every competent refiner would act the same
      way), yet its own `evidence` names the opposite reading as FullProf's
      practice. It also never states a mechanical ground (which families of
      data the firing rule was checked on). Questions 1, 4, 5 and 7 hold;
      question 2 "disagrees with its own evidence" (one argument could carry
      kind 1: FullProf's reading is a parser rule, and it produces a different
      crystal, not an alternative reading of this one; the row does not make
      that argument); question 3 "real, and partly answered by the warning"
      (GSAS-II 5.8.4 and gemmi also read a bare R as hexagonal, so no measured
      program takes the cell's word for a bare symbol); question 6 "missing"
      (two synthetic `.pcr` phases; the rare-feature clause asks `grounds` and
      the help text to name the one family). Evidence that would change the
      verdict: a sentence in `grounds` explaining why FullProf's reading and
      the refusal rule are not competent dissents, or `ambiguity` changed;
      plus a stated family count, or the rare-feature wording in `grounds`
      and the help entry.
      *Author: `grounds` now says why it is kind 1 (FullProf's rule imposes
      other angles, and the refusal was ruled against) and that it was tested
      on two synthetic R -3 c phases only (79f821f79). The help entry is left
      without test-coverage wording, since it is text a user reads.*
    - `topas_ties.SHARED_NAME_RTOL = 1e-6` (a module-level number added under
      `io`, which `NOT_WALKED` declares out of the audit walk). **Verdict:
      fails**, as a claim that no number there decides anything. The number
      decides whether rietx's TOPAS reader refuses a file, and now also
      whether the writer refuses a structure; `NOT_WALKED["io"]`'s reason
      ("byte offsets, field widths, unit factors and size caps") does not
      describe a refusal threshold. The value looks sound: unchanged from the
      two inline literals it replaces, and on the writer side the margin is
      large. No file has tested the bar. Evidence that would change the
      verdict: `topas_ties.py` and `topas_refined.py` added to `WALKED` with a
      row, or a `NOT_WALKED` reason that covers a refusal threshold.
      *Author: the hoist was an optional tidy, so it is reverted (6d682876c)
      and the two inline literals are back. The finding stands for whoever
      next widens the walk: a refusal threshold sits in an unwalked `io`
      file.*
  - Next: the maintainer's decision on #722's options (Part B), which the
    `free=` task and #761 wait on; then #723's package order (Part C); then
    #721's items 2-4 (Part D). The `.EXP` measurement waits on a GSAS-I
    binary.

- **2026-10-12** — a P 1 file now refines as the model does. PR #912 (head
  `2c31b2c5`) merged as `a8960f79` after two rounds. It is #721's proposed
  item 3 for the P 1 route, entry 4 of #732, and the showcase rows M1, M2, M5
  and M10.
  *Done.* `write_topas_inp(p1_expand=True)` beside `free=`, `scale=`,
  `instrument=` or `pattern=` writes every copy of a site as an equation over
  the parameter it copies. That lifts #815's refusal of the combination.
  `p1_expand="auto"` restates only a phase whose magnetic group TOPAS cannot
  name (a k ≠ 0 supercell, an untabulated family group, a non-standard
  setting), and reports `TOPAS_PHASE_RESTATED_IN_P1`. A bare `"auto"` with no
  such phase writes the plain form. `p1_expand` accepts only `False`, `True`
  and `"auto"`. A whole input with `instrument=` writes a magnetic-only width
  as two `str`, the nuclear part and a `mag_only` magnetic part. That lifts
  #815's other refusal.
  *Gotchas.* The two-`str` split is refused when extinction is non-zero or
  free. rietx applies one Sabine factor, from the summed |F|², to both
  components, and TOPAS computes `scale_pks` from one `str`'s own A01..B11.
  `_GroupIdentityRefusal` separates the refusals P 1 answers from the two it
  does not: a magnetic group with no site moment, and a phase's own
  propagation vector. The P 1 expansion now exists twice, in `topas_input.py`
  (`_image_maps`, `_aniso_image_matrix`) and in
  `crystallography/magnetic/p1.py`. Labels were the first drift between them,
  fixed by `_p1_labels` copying `_unique`'s rule. One shared expansion is a
  follow-up on the PR. This entry also corrects the PR's 1.9.0 note, which
  compared against 1.7.0 where 1.8.0 is the base.
  *Gate:* stacked with #903 on `main` `a7e71bf7` as `d41a7932`, macOS arm64,
  `[dev,jax]`, nothing else running: fast 9357 passed, 113 skipped, 2 xfailed;
  `-m slow` 306 passed, 14 skipped. `main` after both merges (`a8960f79`) is
  content-identical to that tree.
  *Next:* the maintainer decision on the rest of #721: item 2's setting
  transform, and item 4 against what #771 landed.

- **2026-10-08 (2nd session)** — the whole TOPAS input now writes an X-ray
  extinction. PR #839 (head `fb34a211`) merged as `3b9aad52`.
  *Done.* The refusal #815 shipped is gone, because a TOPAS 6 run measured the unit
  it was waiting for. On `case_nacl_xray` at extinction 20, TOPAS's
  `A01^2 + B01^2 + A11^2 + B11^2` is rietx's |F|² in electrons² (1.0008 per
  reflection on average), so the X-ray `scale_pks` term carries factor 1. The
  neutron term keeps its 100. `tests/data/topas_export_nacl_xray_ext20_ycalc.txt`
  is the new oracle (README row checked: size, sha256, CRLF). Re-measured here on
  the merged tree, `predict()` misses it by 2.6e-3 of rietx's peak, against 0.243
  at extinction 0 and 3.75 with the neutron factor. The PR also moves every TOPAS
  citation to the printed v6 Technical Reference by section and page (§ 9 for the
  magnetic keywords, which earlier text called § 13). Nothing now cites a macro body,
  and `ATTRIBUTION.md` names the web page only for what v6 lacks.
  *Gotchas.* The term uses the first emission line's λ for every line, while
  rietx's forward model passes each line its own. Kα₂'s x is 0.5 % larger, inside
  the 2.6e-3 match, and the docstring says so. Part B's "state what the other
  program reads" may want it recorded rather than only documented. The
  `_extinction_items` docstring's "misses by 0.79" is the same factor-100 miss over
  TOPAS's peak, where the test's 3.7 is over rietx's. Both were raised as
  follow-ups on the PR.
  *Gate:* stacked with #841 on `main` `63af9e1b` as `5c82b0c2`, macOS arm64,
  `[dev,jax]`: fast 8944 passed, 109 skipped, 1 xfailed, 1 failed (the
  `test_indexing_reduce` reduction-map row, failing on `main` alone); `-m slow`
  290 passed, 14 skipped.

- **2026-10-08** — `write_topas_inp` can now write a whole input TOPAS runs as it
  stands, from #732's `### Inherited` item. PR #815 (head `49225d22`) merged as
  `4f64a0e6` after two rounds.
  *Done.* `instrument=` and `pattern=` write the data beside the file as
  `<stem>.xye`, the wavelength, `neutron_data`, `LP_Factor`, zero and
  displacement, the background (a P-spline as `fit_obj` pieces), the TCHZ widths
  as `pv_fwhm`/`pv_lor`, FCJ as `Finger_et_al` and Sabine extinction as
  `scale_pks`. Three TOPAS 6 Y_calc files back it. Round 1 asked for five things,
  all done: journals on the physics, an X-ray extinction refused by name (its unit
  is unmeasured; the ×100 is the neutron conversion measured on
  `case_nacl_neutron`), the `TOPAS_FIELD_NOT_WRITTEN` row split into its two
  cases, `Dispersion()` declared on `case_nacl_xray` (on 2.4e-3 against off
  4.4e-2), and a refused `xdd` name holding a quote or line break.
  *Gate:* stacked with the run's other merges (#829, #825, #809, #754, #749, #815)
  on `main` `a3f9140a` as `166d362e`, macOS 26.6.2 arm64, `[dev,jax]`. The full
  suite, fast and slow together, gave 9231 passed, 116 skipped, 1 xfailed and 2
  failed. Both failures also fail on `main` alone on that machine: `toy_anomalous`
  (#760, which open PR #828 fixes) and a hypothesis counterexample in
  `test_indexing_reduce.py`. `main` after the merges is content-identical to that
  tree.
  *Gotchas.* `api.md` sat at its cap on `main`, so the PR cut `write_topas_inp`'s
  summary line to "Write.". The next PR adding a verb meets the same cap. #732's
  reader half is WP-1455's.
  *Next:* #721's decision, as before.

- **2026-10-07 (2nd session)** — Two more of this WP's PRs merged from the
  reporter's fork. They were gated together on a four-PR stack replayed onto
  `main` at `57aa2c1` (stack `5af37056`, Linux, 4 cores, `[dev,jax]`):
  - ruff is clean;
  - the fast suite gave 8795 passed, 118 skipped and 1 xfailed;
  - the slow tier, run in two halves, gave 287 passed, 9 skipped and 1 failed.
    `test_pair_diagnostic_class.py::test_every_pair_on_a_solution_names_a_class_whose_rows_carry_it`
    fails identically on bare `main`.

  After the last merge, `main` at `9a3955b` is content-identical to the gated
  tree.
  - PR #770 (#722) as `9a3955b`. `write_topas_inp(free=, scale=, instrument=)`
    writes the fit's free set and ties:
    - a free parameter goes under a name derived from its path;
    - a `tie_equal` group is one shared name;
    - any other affine tie is an equation over its source, with `prm` where no
      written value carries the source;
    - finite bounds are written as `min`/`max`.

    `free=` takes a `Refinement` (ties included), a `RefinementResult` or a
    list of paths. For a result, the symmetry ties are rederived from the
    structure's own table and written from their source, and a user tie's
    copy is written as its own parameter. `scale="topas"` writes × 100 for
    neutrons, held by `topas_export_nacl_neutron_ycalc.txt`. It writes × K
    for X-rays, which is the Technical Reference's definition with no TOPAS
    output in the tree yet. Without the new keywords the file is byte for byte
    what 1.6.0 wrote. Without `free=`, the stored flags are written.
  - This is Part B's writer half for TOPAS only. The B tasks stay unticked:
    the `.pcr`, `.EXP` and GSAS-II writers take neither keyword, and the
    FullProf constants and the X-ray TOPAS constant are not committed.
    `test_a_free_moment_is_read_back` is a strict xfail with
    `raises=TopasInpError`. It still xfails with #771 on `main`, because
    #771's reader does not read `mlx = …;`. The marker flips when that read
    lands.
  - Gotcha, checked in review: a result's coordinate DOFs are steps from the
    fit's start. Written beside a fitted structure, they still read back to
    the fitted coordinates exactly, under both `free=ref` and
    `free=ref.result_`. That was probed on a displaced Pnma, so there is no
    double count.
  - PR #755 (#723 item 1) as `0ce4b9a`. `write_fullprof_pcr(...,
    write_zero_shift=True)` writes `instrument.zero_shift` as `Zero`, with
    its codeword held. The default still refuses a non-zero zero shift, and
    the default file is pinned byte for byte. The convention (degrees 2θ,
    rietx's sign) was measured by the contributor against FullProf 8.20 as a
    black box. That run's output is not committed, so the tree holds the sign
    only in prose. C1 stays unticked: `SyCos` and `Occ` remain.
  - Next: the maintainer decision on #721's items 2-4. #723's package
    decision is still open, beyond its first item.

- **2026-10-07** — Two more of this WP's PRs merged from the reporter's fork.
  Gated together on a nine-PR stack replayed onto `main` at `f99fab05` (stack
  `16a95cef`, macOS arm64, `[dev,jax]`). The whole suite gave 8912 passed, 113
  skipped and 2 failed. Both failures fail identically on bare `main`: the
  `toy_anomalous` golden (#760) and
  `test_the_reduction_map_takes_a_to_f_where_the_reduction_does`. After the
  last merge, `main` at `a65dca1a` is content-identical to the gated tree.
  - PR #771 (#721 item 4, #722's reader half) as `712367bb`.
    `to_structure(constraints=TopasConstraints())` reads a TOPAS file's shared
    names and affine equations back as ties, and `apply_ties` declares them. A
    held path lands in `constraints.skipped` instead of aborting the call. A
    name stated at two values is refused, moment components included, to 1e-6
    of the larger value with no absolute floor, since a TOPAS scale sits near
    1e-6. `to_structure(scale="rietx")` converts TOPAS's scale. A `"<name>
    magnetic part"` `str` merges back into its phase where it equals the
    nuclear `str`, and `read_topas_inp` no longer lists that `mag_only` as
    refused. This is the reader half of Part D's ties task and Part B's scale;
    the writer half is #770.
  - PR #782 (#781) as `a075740e`. `write_topas_inp`'s `str` states the size
    and strain widths and the Stephens block as `lor_fwhm`/`gauss_fwhm`
    equations. TOPAS's `Y_calc` agrees with rietx to 2e-3 of the peak, against
    3e-2 for the isotropic block. `TOPAS_FIELD_NOT_WRITTEN` names the
    magnetic-only widths, extinction and preferred orientation, each by its
    parameter-table path. The size widths are written in degrees, so they hold
    only at the file's one wavelength.
  - Still open from the same fork. #770 (Part B, `free=` and `scale=`) answers
    round 2, including the symmetry-tied rows, and conflicts with #771 and
    #782; a rebase is requested. Its X-ray `× K` constant and the moment
    equations' radians are not yet checked against a TOPAS run. #755 (C1's
    zero shift) is a draft.
  - Next: the maintainer decision on #721's items 2-4.

- **2026-10-06 (2nd session)** — Three more of this WP's inherited
  fixes merged from the reporter's fork. Gated together on a seven-PR stack replayed onto `main` at `7c8a0316` (stack `ee39adb9`, macOS arm64, `[dev,jax]`). The fast suite gave 8523 passed, 103 skipped and 2 failed. Both failures fail identically on bare `main`: the `toy_anomalous` golden (#760) and a hypothesis case in `test_indexing_reduce.py`. The whole slow tier gave 291 passed and 12 skipped. After the last merge, `main` at `0cbb1b70` is content-identical to the gated tree.
  - PR #710 (#706, #707) as `e99cc10b`. `write_topas_inp` writes origin
    choice 1 as TOPAS's `S` suffix (`Fd-3mS`). It writes a site within 1e-4
    of a special position on that position, so TOPAS generates the atoms
    rietx computes with. The stored coordinate is unchanged.
  - PR #733 (#716) as `0063397d`. `write_fullprof_pcr` and
    `write_gsas2_phase_cif` restate an `R … :R` phase in hexagonal axes,
    through `crystallography.symmetry.restate_in_hexagonal_axes`, which cites
    ITA Vol. A Part 5. The scale is divided by 9, and
    `FULLPROF_RHOMBOHEDRAL_RESTATED` and `GSAS2_CIF_RHOMBOHEDRAL_RESTATED`
    report the restatement. This is Part A's writer half for those two
    formats. The transform covers rhombohedral to hexagonal only, so the
    general shared-transform task stays open. The A tasks stay unticked
    until each is checked against its wording; the `.EXP` and `.pcr`-reader
    tasks are untouched. #761 is the follow-up: write the hexagonal cell
    free while the coordinates stay held.
  - PR #713 (#709) as `f75f6b89`. `restate_phase_in_p1` and
    `write_topas_inp(p1_expand=True)` write a phase as its cell's atom list
    in `P 1`, with every flag held. That unblocks the maintainer decision on
    #721's items 2-4, which waited for this PR. One gotcha: the expansion
    uses the unsnapped coordinates. On 83 MAGNDATA entries that lights
    absent rows at ≤ 4.5e-4 of the pattern maximum (the contributor's
    measurement). #710's snap does not reach the P1 path, since nothing is
    special in `P 1`.
  - Still open from the same fork. #770 (Part B, `free=` and `scale=`) is
    reviewed at round 2. Its blocker is that a result's symmetry-tied rows
    are written as free parameters, so a cubic `b` and `c` refine
    independently in TOPAS. It also needs a rebase over #713. #771 (Part D,
    the TOPAS reader's ties and the magnetic-part merge) is reviewed at
    round 2 with four items and needs a rebase over #710. #755 (C1's zero
    shift) is a draft.
  - Next: the maintainer decision on #721's items 2-4.

- **2026-10-06** — Two of this WP's inherited TOPAS-writer fixes merged
  from the reporter's fork, gated together on a six-PR stack (macOS arm64,
  `[dev,jax]`, full suite 8724 passed, 110 skipped, 1 failed on a golden
  that fails on bare `main` on that machine too).
  - PR #720 (#714) as `68792ad1`. A moment component outside
    `allowed_moment_basis` at the site is written `!`, so TOPAS no longer
    stops on a component with no derivative. The basis is asked at the
    stored coordinates with `SITE_TOL`, the tolerance #710's snap uses, so
    the two agree once #710 lands. A coupled basis row such as (1, 1, 0)
    still flags all three components. Part D's ties task owns that.
  - PR #731 (#715) as `7ad82745`. The family-group refusal no longer names
    `nuclear_group='file'` as its remedy, which looped. Part D's
    `nuclear_group` task is untouched by it.
  - Still open from the same fork: #710 (#706, #707), reviewed clean and
    waiting on a rebase over #720; #713 (#709), held on the
    `API_INDEX_MAX_BYTES` raise; #733 (#716), reviewed with one citation to
    add. #733 *restates* a rhombohedral-axes phase, so it takes the
    Part A decision below in the direction this WP did not recommend. The
    maintainer accepted restating the same day, because #733 brings the
    transform the recommendation was waiting for (comment on #733).

- **2026-10-05** — created, from the 2026-10-05 issue triage (issues #715,
  #716, #721, #722, #723). Checked against the tree at 32ef5a6: #715's loop
  reproduced, caused by `nuclear_group` being a no-op on rietx's own magCIF
  (`cif.py:335`); #716's `.pcr` and GSAS-II files written as the reporter
  says, round trip passing; #722's flags reproduced on synthetic LaB₆ (14
  free, one `@`), constants not measurable here; #723's eight refusals
  present, plus five more; #721's refusals as listed and no structure-level
  transform. No open WP owns it: 1118, 1328 and 1527 are closed; 1530 is the
  TOPAS reader's silences; 1543 is one GSAS width constant; 1319 (checkCIF,
  an XYZ reader, and since today #711/#712's CIF-reader repairs) fences out
  "model exporters to other Rietveld codes"; 1455 is a TOPAS profile reader;
  1327's non-goals send interchange to 1328. One WP rather than five because the five share a cause
  (the round trip is the writers' only acceptance) and a primitive (the
  setting transform serves #716, #721 and #723). Next: the maintainer's
  Part A decision, then Part A's refusal as its own PR.
