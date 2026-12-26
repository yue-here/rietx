# 7g. The project and recipe readers: what an imported file does not carry

Load it when you read another program's *project* file — a TOPAS `.inp` or a FullProf `.pcr` — or its *recipe* file — a PowderLine recipe — and a `Diagnostic` came with it.

*A reference file of the `rietx` skill. The body it belongs to is [`SKILL.md`](../SKILL.md); section numbers are the ones the body cites.*

These are the codes of `rietx.io.projects` — one module per foreign format,
governed by WP-1118 — and of the PowderLine recipe reader. They are a different
channel from every other family in §7, but not because none of them ever
appears on `result.diagnostics`. The criterion that separates them is
**whose file you are reading**: another program's project or recipe file — a TOPAS `.inp`,
a FullProf `.pcr`, a PowderLine recipe — against your own data and structure
files, which every fit reads whether or not another program was ever involved.
Those own-file codes are in §7i,
[`diagnostics-reading.md`](diagnostics-reading.md) (WP-1415).
A project reader emits its codes at *import*, into a list you pass in
(`read_topas_inp(..., diagnostics=[])`,
`rietx.io.projects.fullprof.to_structure(..., diagnostics=[])`); the recipe
reader emits its own at the read (`read_recipe`, `Recipe.diagnostics`). If you
do not pass a list the finding for a project import is still on the model —
`model.coverage.reported`, `model.skipped_blocks`, `species_raw` — but nothing
is raised. The writers take the same list (`write_topas_inp(...,
diagnostics=[])`).
So the question a project reader answers is not "is my fit wrong"
but **"is the model I just imported the model that file describes"**, asked
before a fit; the recipe reader answers a related but distinct question
of its own, below. GSAS and GSAS-II have a file of their own, §7h,
[`references/diagnostics-gsas.md`](diagnostics-gsas.md), holding four file
kinds and three writers; Jana's, §7k, [`references/diagnostics-jana.md`](diagnostics-jana.md).

The TOPAS `.inp` reader's magnetic rows (`TOPAS_MAGNETIC_GROUP_READ`,
`TOPAS_MOMENT_CONVENTION`) and the FullProf `.pcr` reader's
`FULLPROF_MAGNETIC_PHASE_OMITTED` are in §7j,
[`references/magnetic-interchange.md`](magnetic-interchange.md). They fire at import and never reach `result.diagnostics`.

Each row states, as the others do, what you must *not* assume once it fires.
Two conventions run across the family. A reader **repairs and reports** where
the repair is a stated, recoverable loss and **refuses** where carrying on
would mean choosing between two readings of the file — so an `_NORMALISED` or
`_DROPPED` code is a repair you can undo, and a `_REFUSED` one is a build that
did not happen. And every construct a format can write is classified in
`rietx.io.projects.coverage`, one row per feature, so support for a construct
arrives by moving its row rather than by growing a reader.

| code | what you must not assume, and what to do |
|---|---|
| `TOPAS_SPECIES_NORMALISED` | (info — from the TOPAS `.inp` reader: pass `read_topas_inp(..., diagnostics=[])` to collect it; it is not on `result.diagnostics`) Assume the model's species are the file's literal tokens (`La+3` became `La3+`). Each message names its substitution and `where` lists the atoms it touched. The `.inp` sibling of `CIF_SPECIES_NORMALISED` |
| `TOPAS_ORIGIN_TRANSLATED` | (info — `.inp` reader, same channel) Assume the space group is the file's literal symbol (`Pn-3mZ` became `Pn-3m:2`). Not cosmetic: dropping the suffix silently selects the *other* origin, so a Cu2O written on choice 2 would be built on choice 1's symmetry with nothing raised |
| `TOPAS_BLOCK_SKIPPED` | (warning — `.inp` reader, same channel) A `str` block with a cell or sites and no `phase_name`/`space_group` is recorded on `model.skipped_blocks`; the message says what it lacked. `to_structure` **refuses** where other phases build, because dropping a cell-bearing block would leave the weight fractions not summing. |
| `TOPAS_CELL_COUPLING_DROPPED` | (warning — `.inp` reader, same channel) Two cell keys the file ties (`b = Get(a);`, or `a = edge; b = edge;`) arrived as two independent numbers. Silent where the phase's own space group ties the pair (`b ← a` under `P 4/m m m`). Tie the edges in the refinement plan before fitting, or read `model.phases` for the file's own text. |
| `TOPAS_FIRST_RUN_READ` | (warning — `.inp` reader, same channel) Assume the model is the one every run of the file refines. It is run 0's. Where the gated text is output commands (a multi-pattern reel file) the model is unaffected; where it gates phases or refinement flags, only run 0's is here. Read the gated `#if` blocks, or the `.inp` TOPAS wrote for the run you want. |
| `TOPAS_FEATURES_NOT_IMPORTED` | (warning — TOPAS `.inp` reader, same channel) Quote a fraction, Biso, occupancy or coordinate as the file's model. It names what changes those and was not carried (texture, specimen correction, restraint, scale modifier), with the keywords the file wrote. Restate each. `model.coverage.reported` also lists the peak shape, widths and 2θ corrections, which this does not warn of, and `model.coverage.partial` is the yes/no. A second diagnostic of the same code names **calls** to a macro the file never defines and the reader does not read (`model.coverage.unread_calls`), a user's include or a typo; a misspelt bare keyword is still silent, so `partial=False` is not a proof the file was read whole |
| `TOPAS_FEATURE_REFUSED` | (warning — `.inp` reader, same channel) `read_topas_inp` **reads** such a file and records it; `to_structure` is what refuses, naming the construct and what building without it would claim. For a **time-of-flight dataset** (issue #193) `model.time_of_flight` names each dataset and what said so, and `to_structure(dataset=N)` still builds a constant-wavelength dataset of a mixed file. Read `model.phases` and `model.coverage` for what the file states and what the import does not carry. `rietx.io.projects.coverage` declares each construct's stance |
| `TOPAS_PROFILE_ADJUSTED` | (info — from `topas.to_instrument(..., diagnostics=[])`) Each value is the file's, except a W raised to the Γ_G² floor; or an instrument bound moved (W's, X's min to the file's value; others to value ± (abs(value)+1)); `where` names it, held (`vary=False`). Or a width is negative outside the file's range |
| `TOPAS_TOF_FLAG_HELD` | (warning — from the TOPAS `.inp` time-of-flight build: pass `topas_tof.to_tof_refinement(..., diagnostics=[])` to collect it) Assume the built bank frees what the file refined. A coefficient the file refines through a macro's arguments or an expression (`TOF_PV`'s width, a `pk_xo` term) has no one declaration whose flag it is, so it is built held and named; the model is one free parameter short per name the file refines. Freeing the named paths frees a larger space than the file's where one name feeds several coefficients |
| `TOPAS_VALUE_UNSETTLED` | (warning — `.inp` reader, same channel) Assume each value in `where` is TOPAS's. The message quotes the statement and number read. Read the `.out` of a run with `: 0` after the equation (TOPAS Technical Reference § 2.9) |
| `TOPAS_SPECIES_WRITTEN_NEUTRAL` | (info — from the TOPAS `.inp` **writer**: pass `write_topas_inp(..., diagnostics=[])` to collect it) `SPECIES_FALLBACK_NEUTRAL` is the same fact at fit time. No writer refuses a species for its charge (WP-1527). `value` is the fractional error on \|f\| at s = 0 and `where` lists every site. A digitless ion the table carries is not named: `Cu+` is written `Cu+1`, the Cu¹⁺ rietx computes |
| `TOPAS_FIELD_NOT_WRITTEN` | (warning — from the TOPAS `.inp` **writer**) Assume TOPAS computes or refines as rietx did. `where` names each term the file lacks; `EXPORT_FIELD_NOT_WRITTEN` says which move the pattern. No file holds `"pawley"`/`"extracted"` intensities. Without `instrument=`, magnetic-only widths, extinction, texture and peak equations are lost too; without `pattern=`, the instrument's terms |
| `TOPAS_PHASE_RESTATED_IN_P1` | (info — from the TOPAS `.inp` **writer** with `p1_expand="auto"`: pass `write_topas_inp(..., diagnostics=[])`) Expect a long `str` (one `site` per atom of the cell) and `mag_space_group 1.1`; the free set is still the fit's. To get a tabulated group instead, restate the phase in its standard setting before writing (not for the nine two-setting numbers: both settings are refused) |
| `FULLPROF_SPECIES_NORMALISED` | (info — from the FullProf project reader: pass `rietx.io.projects.fullprof.to_structure(..., diagnostics=[])` to collect it; it is not on `result.diagnostics`) `read_fullprof_pcr` keeps the raw token on `species_raw`, so the model is checkable against the file even without this; the code fires only at the build, where the raw form is dropped. Each message names its substitution and `where` lists the atoms it touched. A magnetic form-factor label (`MCR3`) is left verbatim. On a neutron file a LINE-12 user b names its isotope, and the message says so (`LI7` → `7Li`; issue #558) |
| `FULLPROF_ORIGIN_CHOICE` | (info — from the FullProf project reader, same channel) Assume the built phase's space group is the `.pcr`'s literal symbol. FullProf writes **no** suffix, so the reader chose origin choice 2 where the bare symbol resolves to 1 (`F D -3 M` → `F d -3 m:2`, the spinel case). The choice is licensed by the occupancy-ratio check, which a wrong setting fails, except where `FULLPROF_OCCUPANCY_UNCHECKED` also fired, and then it is unlicensed |
| `FULLPROF_RHOMBOHEDRAL_AXES_ASSUMED` | (warning — same reader, same channel) Assume FullProf refines this `.pcr` as rietx read it. It does not: the file states a bare R symbol beside an a = b = c, α = β = γ cell, rietx read `:R` from the cell, and FullProf reads a bare R on hexagonal axes with α = β = 90°, γ = 120° imposed. Check the cell against the intended structure, and quote no value FullProf refined from this file. Pre-PR-#733 rietx wrote such files (Measured: FullProf.2k 8.50, #716) |
| `FULLPROF_OCCUPANCY_UNCHECKED` | (warning — same reader, same channel) Assume the origin choice above was verified. A single site gives the check nothing to compare. Confirm the setting against the published structure. `where` names the site |
| `FULLPROF_OCCUPANCY_UNEQUAL` | (warning — same reader, same channel) Quote an occupancy, Biso or fraction before setting a vacant site's `occ`. Every site was built full, though `Occ` differs slightly. On a magnetic phase, quote a moment before refining it |
| `FULLPROF_OVERALL_B_ADDED` | (info — same reader, same channel) Assume `biso` is the file's `Biso`. It is `Biso` + `Bov`, FullProf's own sum |
| `FULLPROF_TIE_DROPPED` | (warning — same reader, same channel) Assume the built `Structure` has the same free parameters as the refinement the `.pcr` records. It has **more**. It fires where one call puts the tie back: a **cell** tie the space group does not hold, or a `Biso`, `Occ` or coordinate tie across sites. From `fullprof.to_joint` it names a tie across patterns, and `Declaration.shared` restores it. Re-declare it: `Refinement.tie_equal(['phases.i.atoms.j.biso', ...])` for a `Biso`/`Occ` group, the **DOF paths** (`phases.i.atoms.j.dof.k`) for a coordinate group, since a coordinate already follows its own `dof`, and `Refinement.tie(path, source, scale=m, offset=…)` for a signed one or a refined `Bov`. A tie whose call would be a choice is refused; `to_structure(..., drop_parameter_ties=True)` accepts the looser model |
| `FULLPROF_INSTRUMENT_DIFFERS` | (warning — from `fullprof.to_instrument(..., diagnostics=[])`) Assume the instrument reproduces the file's pattern. `where` names the term and the message the file's value. Set `mu_r` on a capillary; refine the axial terms. A background named here is yours |
| `FULLPROF_PROFILE_ADJUSTED` | (info — same call) The FullProf twin of `TOPAS_PROFILE_ADJUSTED` |
| `FULLPROF_PHASE_NOT_IN_PATTERN` | (info — from `fullprof.to_joint(..., diagnostics=[])`) Assume the zero scale in `where` is a result. The file leaves the phase out of that pattern |
| `FULLPROF_LIMITS_NOT_APPLIED` | (info — same reader, same channel) Assume every `Nre` limit became a bound. The reader sets a limit as `min`/`max` only where FullProf's mapping holds (a cell entry rietx refines, a `Biso`, March `r`); one diagnostic per limit that did not map says why. The file's value is inside it. `rietx.io.projects.fullprof.limit_readings(model)` lists every limit's landing. Set a bound by hand where the parameter must stay inside it |
| `FULLPROF_BINDING_LIMIT_NOT_APPLIED` | (warning — same reader, same channel) The same, but the file's value sits on (or past) the limit: FullProf's refinement ended against it. Either way the built parameter is free to leave. Hold it inside the limit, or compare the fits knowing they differ there |
| `IMPORT_CORRECTION_NOT_CARRIED`, `IMPORT_SETTING_NOT_CARRIED` | (warning, info — from every project reader and `Structure.from_cif`) Quote a Biso, scale or fraction while a warned term is missing. Declare it if rietx models it; add counted hydrogens as atoms. The info names what is unusual |
| `EXPORT_SETTING_CHANGED` | (warning — from a writer called with `strict=False`, which needs `diagnostics=[]`) Assume the file states the whole model. `where` names a setting written as its closest equivalent or left out. Set it in the other program before comparing its numbers |
| `EXPORT_NOT_READ_BACK` | (info — same writers, same channel) The other program computes the same pattern from the file; rietx's own reader of that format does not read it back (a partial occupancy as FullProf's `Occ`, dispersion off). Keep the rietx project as the record |
| `EXPORT_FIELD_NOT_WRITTEN` | (warning — from `write_fullprof_pcr` or `write_gsas_exp` at either `strict`) The file leaves out what `where` names. Restraints, rigid bodies and refine flags leave the pattern alone; anything else changes it. Follow the suggestion first |
| `FULLPROF_SPECIES_WRITTEN_NEUTRAL` | (info — from the FullProf `.pcr` **writer**, X-ray files only: pass `write_fullprof_pcr(..., diagnostics=[])`) The `.pcr` twin of `TOPAS_SPECIES_WRITTEN_NEUTRAL`: the `Typ` is the neutral element (`FE` for `Fe+`). A neutron file keys b on the element for every ion, so it substitutes nothing and never fires |
| `FULLPROF_RHOMBOHEDRAL_RESTATED` | (warning — same writer, same channel) Assume the phase was already in hexagonal axes. FullProf reads `R -3 c` as hexagonal whatever the cell says, so the file has the hexagonal cell of the same lattice, every cell edge and coordinate held and the scale divided by 9. Free what you mean to refine before quoting FullProf's cell or coordinates |
| `FULLPROF_LIMITS_NOT_WRITTEN` | (info — same writer, same channel) Assume every bound reached the file. A free cell entry's or `Biso`'s two-sided bound becomes an `Nre` limit; this names one that could not (held, one-sided, a cell entry the space group ties or fixes, or a rhombohedral cell restated). Read back, that parameter is unbounded |
| `FULLPROF_BACKGROUND_STRAIGHTENED` | (info) The `.pcr` draws straight lines; `curve="linear"` matches |

The `RECIPE_*` family is the reader of the **PowderLine interchange format**
(`read_recipe`, `Recipe.diagnostics`) rather than `result.diagnostics`, and it
answers a question the others do not: *how does the fit I am about to run
differ from the one the recipe describes?* A recipe is written for whichever
engine gets it, so some of what it declares has no counterpart here, and each
such difference is a row below. What this package cannot represent at all raises
`RecipeError` naming the field; the manual's recipe chapter lists them.

| Code | What it means you must not do |
|---|---|
| `RECIPE_FLAG_DROPPED` | (warning) Compare this fit's free-parameter count, esds or χ² against the reference engine's as if the two refined the same problem. The flag was not honoured for GSAS-II's constant Lorentzian `Z`, a hump's Lorentzian γ, or a size/strain half that a flagged `LG_eta` put at exactly its off state (held there so the recipe's η stands). The starting model is unchanged (each is at its identity), so the answer is a fit to the same data with one fewer degree of freedom. `where` names what carries the difference instead |
| `RECIPE_FIELD_DROPPED` | (info) Assume every field of the recipe reached the model. A **fixed** value at its identity was dropped: `Z = 0`, a hump's γ under one 2θ step (a width these data cannot hold), `refinement_cycles` (the stopping rule here is the solver's ftol), and a `PNC` (neutron) instrument's `Polariz.` (`NeutronSource` pins K = 1). The *record* of what the recipe said is now this diagnostic and not the model. A name *close to an absent field* is a likely typo: correct it, read again |
| `RECIPE_FLAG_TRANSLATED` | (info) Look for a mixing parameter in the result. There is none; `where` gives the two coefficients a flagged magnitude or `LG_eta` became |
| `RECIPE_ENGINE_DEFAULT_DECLINED` | (info) Read a difference from the reference engine's broadening as a disagreement about the data. GSAS-II fills a null size or strain magnitude with its own project default (1 µm, 1000 × 10⁻⁶ Δd/d; Measured: off its committed output, not read from a manual). On a synchrotron pattern the strain default alone is 0.057°·tanθ, a quarter of the peak width at the top of the range (Measured), so the instrument terms will differ by however much that was. Another engine's project default is not physics; if you want it, state it in the recipe |
| `RECIPE_BACKGROUND_HELD_AT_ZERO` | (warning) Quote a fraction, Biso or occupancy, unless the background was subtracted |
| `RECIPE_BACKGROUND_RESEEDED` / `RECIPE_SCALE_RESEEDED` | (info / warning) Compare a phase scale against the recipe's own number or another engine's. Every scale is re-seeded to match the data; the warning names one the recipe holds there, so free it before you quote a fraction. A stated background is carried. (Measured: on one committed specimen GSAS-II converges to a scale of 3.77e-2 and TOPAS to 2.61e-6.) **Phase scale *ratios* are comparable and the absolute values are not**, which is all phase fractions need |
| `RECIPE_BACKGROUND_PEAK_DEGENERATE` | (warning) Quote the background-peak parameters, or expect the fit to converge. The peak correlates with the low-order background at \|ρ\| = 1. (Measured: both reference engines confirm it from opposite ends on the one committed instance: one let the peak run to 8.77e10 °2θ at esd 0, the other kept it at 1.63° with an esd 188× its own value.) A hump substitutes for polynomial terms; it never adds to them |
| `RECIPE_CONVENTION_ASSUMED` | (info) Treat the split as measured. If your specimen's slit and detector heights differ, set `axial_sl` and `axial_hl` yourself. The `.instprm` sibling is `GSAS2_INSTPRM_CONVENTION_ASSUMED` |
| `RECIPE_PLAN_STAGED` | (info) Read the stage list as a change to what the recipe asked to refine. Staging here is **cumulative**, so the free set at the end is the recipe's and only the route differs. (Measured: a single cold step walked a monoclinic cell to a = 4231 Å on a real fixture.) |
| `RECIPE_DISPERSION_DECLINED` | (warning) Quote a fraction or Biso: f = f₀ for every element, as the table has no value at this λ, outside 3-200 keV or on an absorption edge. Set the `Dispersion(overrides=...)` the message spells out first. Until then the result also carries `DISPERSION_NEGLECTED` |
| `RECIPE_FIT_RANGE_CHANNELS` | (info) Compare an Rwp against another engine's before checking this count against theirs. `value` is the count and the message gives the first and last 2θ. (Measured: on the committed fixtures this package's inclusive mask selects 3767 where GSAS-II's own `fit_profile.txt` shows it fitted 3768, keeping the first channel past the stated upper limit.) |
| `RECIPE_ZERO_WEIGHT_EXCLUDED` | (info) Assume the pattern's channel count is the fitted count. The excluded points are in `excluded_regions` |
| `RECIPE_BOUND_HONOURED` | (info) Read a `BOUND_HIT` on this path as a bug. PowderLine documents the 4-tuple's `min`/`max` as *not implemented in GSAS-II*; honouring it is the conservative reading and a **recorded difference** from the reference engine, not an accident |
| `RECIPE_SCHEMA_UNTESTED` | (info) Nothing to act on. PowderLine's models allow extra fields, so the recipe is read anyway, and a field that changed meaning is read with its old one. If a value looks wrong, read that version's change notes |
| `RECIPE_VALUE_DEFAULTED` | (warning) Quote a Biso or a weight fraction. No polarisation is stated, so K is APS 11-BM's 0.99 |
| `RECIPE_NOTHING_REFINED` | (warning) Read the answer as a refinement. The plan has one stage that frees nothing, so the model is evaluated at its declared values: a simulation |
