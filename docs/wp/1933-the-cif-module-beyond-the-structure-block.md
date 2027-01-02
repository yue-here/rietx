# WP-1933 — the CIF module beyond the structure block: the pattern block, the multi-block layout, and the validation hook

Milestone: unscheduled · Status: 🔄 2027-01-02 — the current multiplicity column is read (2027-01-02; in a magCIF it waits for Mike); a cell item left out is filled from the space group or refused (PR #2499; a magCIF waits for Mike), and the GUI says so (2026-12-23); dotted (DDLm) names are read (PR #2474, 2026-12-24); two space-group symbols that contradict each other are refused where nothing settles them (#2548, PR #2614); a CIF's own operators are the group read at an origin no symbol names (2026-12-26); the rest of C-e waits on 1918's I-c; #752's label reading landed 2026-12-26 (`495130caa9`), and an unread label or an element the formula lacks is now named at read (2026-12-28); whether either is refused is Yue's; the GSAS-II CIF and the checkCIF fixture of C-g landed (2026-12-28, PR #2691), and the export guide now says how to answer checkCIF's alerts, in place of a reply template (2026-12-29)
Track: Coming from another code
Depends on: 1319 (#756, #752)
Priority: P2 2026-10-09 — was P3 until 1319 landed the registry, number rule and structure block it builds on; #756's later chunks, a named user waiting

## Goal

The refinement CIF passes checkCIF with A = 0 and B = 0 or each one justified, as
#756 § 2.2 states. `structure_from_cif` reads each block of a multi-phase file and
the su it carries. A label the reader cannot turn into an element is refused at
read with the label named.

## Context

This WP is chunks C-d, C-e and C-g of issue #756, filed 2026-10-09 when the
maintainer gave [1319](1319-structure-interchange.md) C-a to C-c. The design is
#756's body (§ 2.2 the refinement CIF, § 2.5 checkCIF, § 4 the C-W2, C-W3 and C-W5
rows) and the reporter's comment of 2026-10-06, whose table carries each chunk's
acceptance. Each chunk builds on 1319's `rietx/io/cif/` registry, number rule and
structure block, so read 1319's Context for the decisions already taken
(dictionaries vendored whole, the deprecated H-M tag dropped, § 7's defaults).
C-f (magCIF parent record) is [1911](1911-the-foreign-writers-state-what-the-other-program-reads.md)'s.

The tier of each rule this WP adds ([generality § The rule](../milestones/generality.md#the-rule)):
the #913 items (2026-11-16) add two refusals and no default. Refusing a `.` or `?`
coordinate is physics (CIF's meaning of the two nulls, the core dictionary's).
Refusing an operator loop of another space-group type than the H-M symbol is named
practice: two statements of one fact contradict each other, the rule this package
already follows for a cell angle past `CIF_ANGLE_CORRECT_MAX_DEG`; the type is read
by spglib, so no threshold is chosen. The occupancy null's 1.0 is the dictionary's
default (core 2.4.5, DDL1), not a new judgement.
Refusing two H-M symbols that contradict each other (#2548) is Yue's ruling of 2026-12-24.
It sets no threshold: the two are compared by the tabulated settings each can name.

- **C-d, the pdCIF pattern block** (C-W2). The raw `_pd_meas_*` loop of every
  measured point, su in parentheses, weights with 0 on excluded points, d-spacing,
  2θ ranges, a wavelength loop from `Source.lines`, the reflection loop, QPA, PO,
  extinction and absorption, restraint/constraint/shift counts, text fields with su,
  `_pd_calc_method`, `_pd_instr_geometry`, and σ(V) taken from the covariance at fit
  close (`refine.py`). `io/exporters.py:514` writes `_pd_proc_2theta_corrected` for
  an uncorrected grid and `:516` writes the undefined `_pd_proc_intensity_total_su`
  (both checked at `5d1f5f67`). The second empties 1319's registry allow-list.
  Acceptance: `read_pdcif` reads back 5753 FAP points with weight 0 on the
  excluded ones (three, 130.00-130.04°; "two" here was #756's count, superseded
  2026-10-09 by the acceptance test's own comment and the measurement).
  **Landed 2026-10-09**, record below.
- **C-e, the multi-block layout and the reader** (C-W3). Overall, phase and pattern
  blocks with the `_pd_block_id` trio beside `_audit_block_code`, and the QPA
  phase table (`_pd_phase_block_id`, `_pd_phase_mass_%`), which is that trio's
  table and moved here from C-d; the wavelength on every phase block or
  reachable from it (below, PLAT982/983);
  `structure_from_cif(block=)`; su on read (today the reader drops all 22 su of
  `fap_refinement.cif`, reading through `gemmi.read_small_structure`). The NAC +
  CaF₂ file that `structure_from_cif` refuses on `main` reads block by block. Land
  it after #757's I-c, which edits the same reader lines.
- **C-g, the validation hook** (C-W5). The VRF template, the GSAS-II phase CIF as a
  declared profile over the registry, and the recorded checkCIF alert lists as
  fixtures. Before a magnetic block is written the hook calls #758's
  `validate_magnetic_phase`, and a phase carrying `MAGNETIC_P1_MISMATCH` is refused.

**C-d as landed, 2026-10-09** (`io/cif/powder.py`, `io/exporters.py`,
`model/geometry.cell_volumes`). Four choices the design left open:

- **QPA went to C-e.** The phase table's key, `_pd_phase.id` and
  `_pd_phase_mass.phase_id`, has no flat alias in `cif_pd.dic` 2.5.0, and
  decision 7 keys phases by the deprecated DDL1 trio. So the table is C-e's.
  `_pd_refln_phase_id` is the phase's 1-based position, the id that table will
  name.
- **March-Dollase PO is a sentence** in `_pd_proc_ls_special_details`, with r and
  its su. `_pd_proc_ls_pref_orient_corr` is deprecated in 2.5.0 and its
  replacement `_pd_pref_orient_March_Dollase.*` is dotted only (decision 2).
- **No `_refine_ls_number_constraints`.** The result carries no count of ties,
  and the dictionary counts symmetry ties as constraints too, so a number read
  off the user's ties would understate it. Left for whoever adds the count.
- **The `_refln` loop is `Refinement.write_cif`'s alone**
  (`refinement_cif_doc(reflections=)`), since only a fit's compiled model builds
  the rows. `write_refinement_cif` takes `pattern=` and nothing more:
  `docs/skill/rietx/references/api.md` stands at 39 690 B against its 39 700 B
  cap, and `tests/skill_caps.py` says the next raise is the split, the
  maintainer's call. The next public keyword or `RefinementResult` field needs it.

Beyond the design: `RefinementResult.cell_volumes` (`CellVolume`) holds σ(V) in
every mode, exactly 3a²σ(a) on a cubic cell; `ReflectionRow.phase_index`; the
profile text named TCHZ for a Voigt fit and now names the shape computed;
`numbers.text` moves a value that would carry its tag past 80 columns to a text
field (the class behind PLAT802); f′/f″ are written at the table's four decimals.

**checkCIF after C-d, 2026-10-09** (settings as 1319's; tree `0071e887` plus the
80-column fix, FAP before that fix, which touched nothing it writes over 80;
submissions 14-16 of the day's 30). The FAP file is 326 kB and the NAC + CaF₂ one
2.5 MB, its 59 498 measured points against 22 003 fitted.

| file (block) | A | B | C | G |
|---|---|---|---|---|
| FAP refinement | 3 | 0 | 1 | 4 |
| NAC refinement (NAC block) | 3 | 0 | 3 | 6 |
| NAC refinement (CaF₂ block) | 11 | 0 | 0 | 13 |

No syntax error, and the calculated/reported table is present on every block.
Against 1319's after-C-c run the A counts are unchanged and every A alert is
C-g's: DIFF003, PLAT197, PLAT198 on the pattern block, and the single-crystal
items (EXPT005, ATOM007, PLAT183-185, PLAT699, PLAT880-881) on CaF₂. Gone:
REFI015, PLAT802, PLAT151. The residuals each have a reason for C-g's VRF:

- **PLAT742 (C), an angle without su**: FAP's O5-P3-O6 and NAC's F2-Al1-F1 and
  Al1-F1-Na1. Each depends on nothing the fit refined: coordinates held, and
  the free cell lengths scale the arms' plane evenly (b = a in hexagonal FAP,
  a cubic NAC cell). Our missing su is exact, and checkCIF, which does not know
  the b = a tie, prints (1). `_geom_special_details` says so in words.
- **PLAT982/983 (G) on CaF₂**: Ca's f′ 0.0960 and f″ 0.1052 against "IT values"
  0.2262 and 0.3064, which are Ca's at Mo Kα. The CaF₂ block states no
  wavelength, which sits on the pattern block, so checkCIF compared at its
  default. C-e's layout answers it.
- **PLAT981/986 (G) on FAP**: no f′/f″, because the GSAS protocol declines
  dispersion. Expected.
- FORMU01, PLAT092, PLAT304, PLAT434, PLAT720, PLAT794: as in 1319's Context.

**The reader's setting** (from [1118](1118-foreign-model-files.md), 2026-09-16,
moved here from 1319). A CIF can state its setting in three places, and gemmi's
small-structure reader uses one. It prefers `_space_group_name_H-M_alt` over
`_symmetry_space_group_name_H-M`, ignores `_space_group_IT_coordinate_system_code`
(the core dictionary says that item "cannot be used to define the coordinate
system"), and ignores a `_space_group_symop_operation_xyz` loop. So a bare
`F d -3 m` over origin-2 operations reads here as choice 1, where GSAS-II reads it
correctly by checking the operations. `crystallography.symmetry.setting_from_operators`
already does that comparison for the `.gpx` reader and would close the gap in
`structure_from_cif` with no new authority. Separately, `structure_from_cif`'s two
paths resolve a bare multi-setting symbol two ways: the primary takes
`gemmi.read_small_structure`'s spacegroup (`F d -3 m:2`), the fallback calls
`find_spacegroup_by_name` on the raw string (`F d -3 m:1`). The 8a and 16d
multiplicities swap between them. Only the resolvers were measured; no file was
built that takes the fallback.

**A label read as a species** (issue #752, triage 2026-10-08, reproduced at
`5d1f5f67`). COD 9001547 (spangolite) has `_atom_site_label` and no
`_atom_site_type_symbol`, so `Structure.from_cif` takes the species from the label.
A plain label (`Cu1`, `O2`, `H3`) is rewritten to its element with a
`CIF_SPECIES_NORMALISED` note. A label with a separator or a suffix (`O-h3`,
`O-H7A`) is left as the species, and the refusal comes at the first evaluation
(`ValueError: phase '9001547' atom 7 ('O-h3'): cannot read an element symbol from
species 'O-h3'`), because the compile boundary has no diagnostics channel. The
class is every label `cif._SITE_LABEL` (`^[A-Za-z]{1,2}\d+$`) does not match:
`O1A`, `Cu1A`, `O-h3`, `Ow1`, `Fe(1)`, `C1_2`. A hydrate's `Ho1` (hydroxyl
hydrogen) already reads as holmium, so a wider rule needs `_chemical_formula_sum`
as a check on the elements it may produce. The decision is how far a label may be
read when the file states no type symbol. Whatever is chosen is a repair at read
with a `Diagnostic` (`io/CLAUDE.md`), and the unreadable remainder refuses at read
with the label named. No count of COD files in this class was measured.

**What 1319's structure block left** (C-c, 2026-10-09). Five items, each placed
in a chunk:

- **C-d.** checkCIF's PLAT981/PLAT986 (G) ask for f′ and f″. A refinement CIF
  knows them at its wavelength (`_atom_type_scat_dispersion_real`/`_imag`). A Le
  Bail or Pawley CIF states no formula, Z, Mr, density or `_atom_type` loop
  (`blocks.write_structure_block(composition=)`), and its dummy site is still
  written without #756 § 2.1's `_atom_site_calc_flag dum`.
- **C-e.** `structure_from_cif` read a stated multiplicity only under the
  deprecated `_atom_site_symmetry_multiplicity`, so the
  `_atom_site_site_symmetry_multiplicity` the writer emits went unread. Both are read
  since 2027-01-02.
- **C-g.** The GSAS-II phase CIF wrote B and the deprecated
  `_symmetry_space_group_name_H-M`. It writes U and `_space_group_name_H-M_alt`
  since 2026-12-28.
- **Kept as is.** A mass number stays in `_atom_type_symbol` (`57Fe`) so the round
  trip holds, though the dictionary's grammar puts digits only before a charge
  (`blocks._types`).

A long `_atom_type_scat_source` (113 characters) made PLATON skip every test while
the report still said "No syntax errors" (`blocks.SCAT_SOURCE_MAX` holds it at
40). A report whose value table comes back empty is a silent PLATON. Run settings
and alert lists are in 1319's Context.

### Inherited

- **2026-12-29, from WP-2432 (PR #2705): a phase's name does not survive `to_cif` and `from_cif`.** `from_cif` now
  names a phase from `_pd_phase_name` or a `_chemical_name_*` item, so names with spaces and brackets are common. The
  writers put the name in the data block's name alone, respelled by `io/cif/blocks.py:block_name`: `Sodium calcium
  aluminium fluoride (2/3/2/14)` comes back as `Sodium_calcium_aluminium_fluoride_2_3_2_14_`. Writing `_pd_phase_name`
  where the block name was respelled would keep it, and GSAS-II reads that item too. It adds a tag, and the powder
  dictionary, to files this WP owns, so it was left here.
- **2026-12-23, on PR #2474 (Mike's, merged 2026-12-24), which fixes the entry below: a file that states one item
  under both its names, with values that really differ, is refused, and the error names both.**
  *Two H-M symbols are the exception since 2026-12-24:* operators or a Hall symbol settle them (that day's
  handover entry).
  *Settled by Claude, and not ruled by Yue,* who had said that day "resolve anything you're sure of,
  and bring any real decisions to me as full briefs". *Grounds:* the dictionary lists the old name as
  an alias, so the file states one item twice, and CIF does not allow that. rietx has nothing to pick
  on, and a wrong cell or group converges with no sign of it. *The alternative:* read the old name,
  as today, and warn. *Why Yue may want it back:* `docs/rulings.md` (2026-12-22) keeps for him the
  refusal of a non-magnetic file that `main` reads today, and this is one. None of the 2771 CIFs
  Mike holds uses the new names for these items. *Asked of Mike in the review:* two statements that
  mean the same thing are not refused. Examples are operations in another order, `x+1/2` against
  `1/2+x`, letter case, and a `:1` suffix.
- **2026-12-19, from the issue triage (#2324, closed 2026-12-24 by PR #2474): the reader drops every tag gemmi's small-structure builder reads when the file spells it in DDLm, and the symmetry rows give a converged wrong structure.** `structure_from_cif` builds the cell, the sites and the group with `gemmi.make_small_structure_from_block`, which on gemmi 0.7.5 reads the DDL1 names only. The core dictionary (3.3.0, vendored in `tests/data/cif_dictionaries/cif_core.dic`) defines the dotted names and lists the DDL1 ones as their aliases. Dotted names in a CIF 1.1 file are not CIF 2.0, so this WP's non-goal does not fence them (#2240's body files the dotted cell "with CIF 2.0 and C-e"; this entry corrects that to C-e). Checked against the tree at `8b088c85d` on gemmi 0.7.5, with origin-1 diamond (`_space_group_name_H-M_alt 'F d -3 m'`, C at 0,0,0); every row of the issue's table reproduces, and three siblings were found:
  - an origin-1 operator loop under `_space_group_symop.operation_xyz` → `F d -3 m:2`, 16 C a cell where the file means 8, no diagnostic (the DDL1 tag gives `F d -3 m:1`, 8 C);
  - `_space_group.name_Hall 'F 4d 2 3 -1d'` → `F d -3 m:2`, 16 C, no diagnostic (the DDL1 tag gives `:1`);
  - a dotted loop holding `x,y,z` alone → reads as `F d -3 m:2`, no diagnostic, where the DDL1 tag is refused by `_refuse_operators_against_symbol`;
  - sibling, not in the issue: a dotted cell (`_cell.length_a` …) with DDL1 site tags → a 1 Å cubic cell, no diagnostic (gemmi keeps its default cell; #2240 found the same). *Superseded in part 2026-12-22:* PR #2499 refuses that file, naming the dotted spelling, until the names are read;
  - sibling: `_space_group.name_H-M_alt` alone → refused as "has no resolvable space group", the wrong cause; the reader's own fallback at `crystallography/cif.py` (the `hm = (source.find_value(...)` lines) also reads the DDL1 names only;
  - sibling: dotted `_atom_site.*` tags → refused as "no atom sites found", the wrong cause, although `_SITE_TAGS` already selects the block by either spelling.
  So the class is one mechanism and wants one fix: read every tag the builder and the reader take under either name, before the builder runs (renaming on the parsed block in memory is one route), and refuse a file that states both spellings with different values, naming both (the rule this WP already follows for an operator loop against its symbol). The package already reads both spellings in three places (`_printed_cell_tokens`, `_AUDIT_PREFIXES`, `_SITE_TAGS`). Where the alias list comes from is the working session's call under Rule 5: `io/cif/registry.py` pairs both names but is the *writers'* registry, held equal to what the writers emit by `tests/test_cif_registry.py`, and the vendored dictionaries are test data that never ship; a reader-side list checked against the dictionary's alias entries by a test is the other route. It can land before C-e and before 1918's I-c, as #913's items did. Two open PRs touch it. #2323 (Mike's, open) warns `SPACE_GROUP_SETTING_ASSUMED` when a bare two-origin symbol has no loop and no Hall symbol, and its suggestion names a present dotted tag as one the reader does not take; once dotted tags are read, that check must see them and that sentence goes, so whichever PR merges second updates the other. #2240 (this WP's, open) edits `_number_fault` and the start of `structure_from_cif`, the lines a rename would sit beside. A reader-output change, so its PR carries `python -m tests.reader_output`. Priority unchanged at P2: a silent wrong structure, on a path few files take (DDLm-spelled CIFs), is the rubric's P2 row.

- **2026-11-08, from the issue triage (#1450): a (3+1)D superspace CIF on the nuclear path is refused with the wrong cause, or read as its average structure in silence.** A Jana-style file states its symmetry as `_space_group_ssg_name` plus a `_space_group_symop_ssg_operation_algebraic` loop, with `_cell_wave_vector_*` and modulation loops (`_atom_site_displace_Fourier_*`). With no 3D group tag, `structure_from_cif` refuses it as "has no resolvable space group". With an average group also stated (`_space_group_name_H-M_alt`), it reads that average structure, drops the wave vector and every modulation loop, and adds no diagnostic. The magnetic arm already refuses those constructs by name (`magcif.refuse_modulation`, `REFUSED_TAGS`), but only behind `_magnetic_content`, whose docstring (`crystallography/cif.py:658-667`) says the displacively modulated nuclear case "is WP-1319's to fence". 1319 closed without fencing it, so it lands here as a reader defect beside #913's. `REFUSED_TAGS` also lacks `_space_group_ssg_name` and `_space_group_symop_ssg_*`. Checked against the tree at `63d7c120a` with the issue's minimal file: SSG only → `ValueError … has no resolvable space group`; plus `_space_group_name_H-M_alt 'P 1 2/m 1'` → reads, 1 site, `P 1 2/m 1`, `diagnostics == []`; plus an `_atom_site_moment` loop → `MagCifError … states a modulated magnetic structure`, as reported. The maintainer chooses between refusing a superspace file by name and reading its average structure with a warning naming what was dropped (reader output). Where no 3D group is stated, the refusal could name the basic space group from the SSG symbol (P2/m from `P2/m(\a0\g)0s`). Reading the modulation stays msCIF's (#678 N-W9, this WP's non-goal, behind the v2+ fence). If the fix widens the shared `REFUSED_TAGS` the magnetic arm also reads, that edit touches [1918](1918-a-magcif-read-in-its-own-cell-and-validated.md)'s module, so say so in its handover. *Measured 2026-12-26 (hunt 13):* 8 of 431 COD powder deposits state a modulation (`_cell_modulation_dimension`), and all 8 read as the average structure with no diagnostic of it. COD 4002590 (NaMnO2, neutron) then fits at Rwp 0.42 where its authors have 0.072, with both cations at B = −9.8 Å², and its largest residual peak stands 3.3 widths from any reflection of the average cell. COD 7202742 fits at 0.105 against 0.058. Lean: read the average structure with a warning that names what was dropped. The average structure still explains the main lines, and it is what the reader returns today. *Built 2026-12-27 as that lean, on branch `cif-says-1227` by a ghostshift runner:* `IMPORT_CORRECTION_NOT_CARRIED` (warning), the code the `.gpx` reader gives a modulated structure, so no new name. The structure read is unchanged. It fires on those 8 files and on none of the other 440 in the set. A file with a superspace group alone is refused saying so, and says which tag to add. Settled by Claude under Rule 1 and `rulings.md` (a refusal of a file main reads is Yue's; diagnostic text is settled in the PR), and a blind check picked the same on every point. Two of the 8 (COD 7713484, 7713485) are composite crystals, whose second subsystem is built in the first one's cell; the message says that too, and whether such a file should be refused is open. Left for Mike: a *magnetic* file that states `_space_group_ssg_*` or `_cell_modulation_dimension` and no wave vector still reads as commensurate with nothing said, since `REFUSED_TAGS` lacks both. *Both answered and built, 2026-12-27, on branch `ssg-refusal-1227`.* The answer is [the comment of 01:16Z on #1450](https://github.com/yue-here/rietx/issues/1450#issuecomment-8108403028), from Mike's coordinator session. It says that Mike has not ruled on it himself, so this is no ruling of his. (1) A magnetic file with a value under `_space_group_ssg_*` or `_space_group_symop_ssg_*`, or a `_cell_modulation_dimension` other than 0, is refused by the tag (`magcif._CALLED_MODULATED_PREFIXES`, in 1918's module). Their count: 169 of 2,447 MAGNDATA files state one of the three, and all 169 are refused already for another tag. The prefix `_space_group_ssg` also covers `_IT_number` and `_WJJ_code`, which the answer does not name. They are the flat aliases of `_superspace_group` items, which the reader refused before. (2) A composite is refused (`cif._refuse_composite`), in a magnetic file too, where `_cell_subsystems_number` is above 1 or a `_cell_subsystem` loop or `_atom_site_subsystem_code` names more than one subsystem. Of 471 files read before and after (the 448 of the COD folder, 23 in the tree) two changed, 7713484 and 7713485, from read to refused. Files `main` reads today are refused by this, and `rulings.md` gives such a call on a non-magnetic reader to Yue. **Ruled:** Yue, 2026-12-27: "Yes to all of the smaller ones", this refusal among them. (3) Their open question was whether a listed occupancy already holds the average over an occupational modulation. Built contents against `_chemical_formula_sum` times Z: 4344203, 4344204, 7243652 and 7247156 agree, the last two with crenels, and 7202742 agrees to 0.1 atom. 4002590 does not. Its Na and Mn share (0, 0, 0) at occupancy 1 each, and each exists over half the modulation period (`sawtooth_w` 0.5), so the cell holds NaMnO2 once (its stated density of 4.24 g/cm³ and F(000) of 52 say the same, against its own Z of 2). rietx builds Na2Mn2O2, 1.71 times the mass, and the warning calls that the average. The question went back to them. *Answered and built, 2026-12-27, on branch `modulated-occupancy-1227`.* [The comment of 02:00Z on #1450](https://github.com/yue-here/rietx/issues/1450#issuecomment-8109245183) suggests a rule. It is signed as Mike's coordinator session's and says that Mike has not ruled on it. The rule: a site that exists over a fraction w of the period averages at most w, so a listed occupancy above w is the one inside, and the site is read at occupancy × w. *Checked first.* `cif_ms.dic` 3.2.5 (COMCIFS) defines a crenel as 0 outside its width, so the bound is arithmetic there. It gives a sawtooth on its interval alone and does not say that the atom is absent outside. The dictionary's own example settles that: δ₁-CoZn7.8 lists six sites at occupancy 1, with sawtooth widths 0.241 (Co) and 0.759 (Zn1) and crenel widths 0.5 (Zn2, Zn3). With Co on a general position and Zn on the mirror (inferred from y = 0), Zn/Co is 7.80 with the widths counted and 2.5 without. A zigzag's w is no such fraction, since its two branches cover 2w, and the dictionary lists S1 at occupancy 1 with w = 0.5. The core dictionary says the occupancies at one site sum to no more than 1, and 4002590 as listed sums to 2. *Built:* `cif._existence_widths` and `CIF_OCCUPANCY_AVERAGED` (warning), which gives both numbers. It is applied before the tests that sum occupancies at a position, or two parts of one element would read as a site listed twice. *Of 469 CIFs read before and after* (448 in the COD folder, 21 in the tree) one changed: 4002590, Na and Mn from 1 to 0.5, 7.24 to 4.239 g/cm³, where the file states 4.2379. 7243652 and 7247156 also state widths and keep their occupancies, which match their formulas. *Settled by Claude after a check of the options without the pick* (the checker saw part of the code late, after its own pick on that point): "above" means by more than `OCCUPANCY_TOLERANCE`, since occupancy and width may be one number rounded twice, and averaging it wrongly costs a factor w. The generality judge then found that an average with a large su, 0.52(2) over 0.50(1), was averaged again, so the bar is now the larger of that and three su of the difference. The checker's reasons replaced two picks. An occupancy below w is read as listed and the modulation warning names it (Rule 1: a choice an input leaves open is surfaced); it fires on Eu1 and Yb1 of 7247156, whose formula fits as listed. The repair has a code of its own, as the reader's other repairs have. *Ruled:* Yue, 2026-12-27: "Yes to all of the smaller ones", the averaged reading with its warning among them. The call was his by `rulings.md` (2026-12-22), which keeps "a reader that picks a reading" for him. The other options were to keep the listed number and warn, or to refuse the file by name, which is their second choice. *Not covered:* a wave on the occupancy of the same site, which would add to the average; the rotation sawtooth, whose label names a rigid group (a width that names no site is said in the warning); and `_jana_atom_site_crenel_ortho_func_w`, whose loop is keyed by a function and names no site. A repeated site label that a width loop names is now refused, as one an anisotropic loop names is; no file of the 469 has one.

- **2026-11-02, from [1815](1815-derived-geometry-torsions-and-a-request-form.md): the torsion loop this WP waited on has landed, and two geometry-loop gaps stay open.** `write_refinement_cif` now writes `_geom_torsion` (publ_flag `no`), so #756 § 6's geometry rules have an owner here. Gap one: `GeometryTable.notes` never reaches the file, so a torsion list cut at 36 per atom, or a contact list cut at its cap, reads as complete in the CIF (`io/exporters.py`, `_write_geometry_loops`). Gap two: the no-su sentence in `_geom_special_details` ("depends on nothing refined, or is fixed by symmetry") omits two of the schema's reasons for a `None` esd, a rigid-body template and no covariance (a CIF written after a replay). Both change text in every CIF written, so they go to the maintainer before merge.

- **2026-10-20, from [1986](1986-guides-and-theory-move-over-and-the-old-tree-retires.md), found while moving the manual's reference pages: the two-block refusal names the wrong cause.** `structure_from_cif` refuses a valid two-block CIF with "this file does not read as a CIF (an empty, truncated or non-CIF file reaches here)" (`crystallography/cif.py:206-209`). Task C-e's `block=` is the fix; until it lands, the message could name the blocks it found.

- **2026-10-11, from the issue triage (#756): the superspace-number rule of
  2026-10-06 13:56 (from #682) is in no WP.** `SuperspaceGroup.number` is a
  caller-supplied label nothing sets or checks
  (`crystallography/superspace/operators.py:572-579`). Once a block assembler
  can emit one, it writes the number only when it came from a file that was
  read, or when the group built from the operators is confirmed as that
  number in the standard setting. Otherwise it writes the symbol and
  operators alone. The negative arm: a group carrying a wrong number is
  refused or written without it. This binds the msCIF writer (#678's N-W9)
  and C-g's registry. Checked against the tree at 7d9be3cb: nothing under
  `io/cif` or `crystallography/cif.py` writes a superspace number.
- **2026-10-13, from the issue triage (#913): an operator loop that
  contradicts the H-M symbol is obeyed in silence.** Ruled 2026-11-02
  ("minimum"): three tasks under § Tasks, and the reconciling function below
  is declined there. Checked against the tree
  at c3d0367 on gemmi 0.7.5, every case in the issue's table reproduces.
  `structure_from_cif` builds whichever group gemmi resolves
  (`crystallography/cif.py:694-698`) and names no contradiction. A P6₁ loop
  under `P 61 2 2` builds P 6₁, a P2/m loop under `C 1 2/m 1` builds
  P 1 2/m 1, and `-x,-y,-z` under `P 1 21 1` builds P -1. The only signal
  anywhere is `CIF_SITE_MULTIPLICITY_DISAGREES`, which blames a site. A loop
  that is no group, or one gemmi does not tabulate, is dropped for the
  symbol, also silently. So C-e widens from choosing a setting to naming the
  contradiction: one reconciling function in `symmetry.py` beside
  `setting_from_operators`, which magCIF (1918) and the refdb adapter (1921,
  which keeps its own "read `.` as 0") would call too. The Context paragraph
  above saying gemmi "ignores a `_space_group_symop_operation_xyz` loop" is
  stale on 0.7.5: there the loop wins, so a bare `F d -3 m` over origin-2
  operations already reads as `F d -3 m:2`. Two reader defects travel with
  it. A coordinate written `.` or `?` raises an anonymous
  `value nan lies outside bounds` ValidationError, naming neither file, site
  nor tag, because `_number_fault` (`:304`) skips both. An occupancy written
  `.` or `?` reads as 1.0 with no diagnostic (not in the issue; found by the
  triage). Separately, and able to land before C-e: `pyproject.toml` declares
  `gemmi>=0.6.5`, and under 0.6.5 every `structure_from_cif` call raises
  `AttributeError: 'gemmi.SmallStructure' object has no attribute
  'spacegroup'`, so the floor is stale. The proprietary-database counts the
  issue quotes (3 C2/m entries, 97, 5, 135, 7) cannot be checked here.

- 2026-10-26 issue triage: #1063's empty-`data_global` case (an empty or `_audit_*`-only leading block makes `structure_from_cif` refuse a FullProf mCIF as 'not a CIF') is placed in WP-1918's Inherited. C-e's `block=` should skip a block with no structure tags, so build the two together or let C-e generalise WP-1918's rule. Checked against the tree at c0e32ab29.

## Non-goals

- **Not C-a, C-b or C-c**: [1319](1319-structure-interchange.md). **Not C-f**:
  [1911](1911-the-foreign-writers-state-what-the-other-program-reads.md).
- **Not CIF 2.0** (#756 § 3), msCIF (#678), torsions or the ionic bond criterion
  (#759).

## Tasks

- [x] C-d, the pdCIF pattern block, f′/f″ in the `_atom_type` loop and the dummy
      site's `calc_flag`, with its checkCIF re-run.
- [ ] C-e, the multi-block layout, `structure_from_cif(block=)`, su and the current
      multiplicity tag on read (the tag landed 2027-01-02); the
      reader's setting from the operator loop (landed 2026-12-26), and
      one resolver for a bare symbol.
- [ ] For Mike: whether a magnetic CIF's `_atom_site_site_symmetry_multiplicity` is read too.
      It is not today, so a magCIF rietx wrote can read back with a rounded site at two or
      three times its atoms.
- [ ] For Yue, minor: whether a CIF whose dotted multiplicity differs from its current flat one
      is refused, as PR #2474 does for every other item. `main` reads the dotted number, and
      that is kept.
- [x] #752: decide how far a label is read without a type symbol, and repair at read
      with a `Diagnostic`.
      *Settled by Claude 2026-11-16 (PR #1587's decision notes), under `cif_core.dic`
      and `io/CLAUDE.md`: read the label's leading element letters, check them against
      `_chemical_formula_sum` where present, record the reading as
      `CIF_SPECIES_NORMALISED`, and otherwise refuse naming the label. Alternative: keep
      the narrow `^[A-Za-z]{1,2}\d+$` rule. Handover entry of 2026-11-29. Built as
      `cif._label_species` (`495130caa9`, WP-2006, 2026-12-26), less the two parts below.*
- [x] #752, what that left. (1) The check against `_chemical_formula_sum`:
      `CIF_SPECIES_NOT_IN_FORMULA` names the atom, the element read off its label and the
      formula, and the element is kept. (2) A label no element can be read from
      (`Ow1`, `SiVI`, `CaX`, `Wat1`): `CIF_SPECIES_UNREAD` lists every such atom at read,
      and the refusal at fit time lists them all.
      *Settled by Claude 2026-12-28 under `docs/rulings.md` (2026-12-22: a warning is
      Claude's to add) and Rule 1 ("An input that leaves a choice open is surfaced"),
      blind-checked. Alternatives, both Yue's and in the next task: refuse at read, or read
      `Ho1` as hydrogen.*
- [ ] #752, for Yue: whether a CIF with an unread label is refused at read, and whether an
      element the formula lacks is replaced or refused. `main` reads both kinds of file.
- [x] C-g (1): the GSAS-II phase CIF is written from the structure block's parts, and
      `registry.KNOWN_VIOLATIONS` is gone (2026-12-28).
- [x] C-g (2): the checkCIF alerts recorded on 2026-10-09 are
      `tests/data/checkcif/alerts_2026-10-09.json`. The reports were not kept, so it is a
      transcript of the two WPs.
- [x] C-g (3), the VRF template: answered by the export guide, § Check the CIF with
      checkCIF, with no new argument (option (b) of the entry of 2026-12-28 (2nd)).
- [ ] C-g (4), the validation hook: PR #2103 (Mike) builds it as `verify=` on the writers.
      Tick it when that merges; build nothing here.
- [ ] C-g (5): a new checkCIF run on the FAP and the NAC + CaF₂ refinement CIFs, whose text
      has changed since 2026-10-09 (torsions, the `_special_details` items). It publishes the
      two files. Decision 11 (WP-1319) lets a session submit them within its limits, unless
      its brief says otherwise. Run it once, after (3) is settled, and keep the whole report.
- [ ] Tests for each, with the COD 9001547 file as a fixture if its licence allows
      (COD is CC0), else a synthetic one.
- [ ] Skill: a reference row for any new diagnostic code, or "none" and why.

#913, ruled by the maintainer 2026-11-02: "minimum". Three items, each able to
land before C-e:

- [x] #913 (1): a coordinate written `.` or `?` is refused, naming the file,
      the site and the tag. An occupancy written `.` or `?` reads by the
      `cif_core` default, checked against the dictionary before it is written.
- [x] #913 (2): `pyproject.toml`'s `gemmi` floor raised to a version under which
      `structure_from_cif` works (0.6.5 raises on `SmallStructure.spacegroup`).
- [x] #913 (3): an operator loop that generates a different group from the
      H-M symbol, beyond a setting or origin choice, is refused, naming both
      groups. No keyword overrides it.

Declined for rarity (about 1 in 70 000 files): a diagnostic for a loop that is
no group, the setting information, a multiplicity tie-break, a
`symmetry_source` keyword, and one shared reconciling function in
`symmetry.py`. Revisit if #813 comes to read database CIFs in bulk.

- *Evidence for the day #813 is built, 2026-12-24.* A loop that is no group often has one small fault, such as
  a missing `x,y,z` or a repeated row, and its other operators still generate the group. PR #2614 first
  completed such a list for every file, with a warning. That was taken out under the ruling above, and
  only the case of two contradicting symbols kept it (#2548). The code is at commit `d9e7cff41`
  (`cif._complete_operators`). Measured there with Python 3.12 and gemmi 0.7.5:
  - 1496 made-up faulty lists, whose list and lone symbol disagree on the setting. `main` reads 806 of them in
    another setting than the whole list would give. Completion brought that to 22.
  - 144 000 lists of 3000 pairs of settings, with one fault each. None was completed to a wrong group.
  - How often a real file has such a fault was not measured.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_exporters.py tests/test_magcif.py tests/test_projects_gsas2.py tests/test_cif_registry.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

The bar: the recorded checkCIF report on the FAP and NAC + CaF₂ refinement CIFs
shows A = 0, and B = 0 or each one justified in a `_vrf_` record; every block of
the NAC + CaF₂ file reads back with its su.

## References

- Issue #756 and its comment of 2026-10-06; issues #752, #757, #758.
- Toby, B. H. (2006), ITC Vol. G ch. 3.3 and 4.2 — the pdCIF block layout and items.

## Handover log

### 2027-01-02 — a CIF's current multiplicity column is read (ghostshift runner, branch `cif-multiplicity-read`)

A CIF that states how many atoms a site has in the cell is now believed under the column name that rietx itself
writes. Before, rietx wrote that column and did not read it. A part-occupied site printed to three decimals then
came back with two or three times its atoms. Mike measured it in a comment on #756 (2027-01-02).

- *Done.* `_site_statements` reads `_atom_site_site_symmetry_multiplicity`, then the deprecated column, then the
  number in a Wyckoff symbol. The tag joins the `_DDLM_NAMES` row.
- *Round trip.* 49 special positions in 8 space groups, su 0.02 (three printed decimals). `main` read back 9, 9, 9, 6
  and 0 of 49 at the wrong multiplicity, at occupancy 0.05, 0.1, 0.3, 0.5 and 1. The branch: 0. At su 0.002 both are 0.
  An su of 0.1 or more leaves two decimals. That is past the 1e-3 reach, and `CIF_SITE_MULTIPLICITY_DISAGREES` now says so.
- *Reach.* 2225 distinct CIFs on this machine that state a multiplicity, a site-symmetry order or a Wyckoff symbol:
  the 23 of the repository, COD downloads, other deposits and files rietx wrote. 933 have the current name. None
  changed, and none was newly refused.
- *Settled by Claude under the core dictionary and the maintainer's 1e-3 move (2026-12-24), blind-checked.*
  (1) The current name acts as the deprecated one did. Alternative: report only.
  (2) Where the two flat columns differ the current one is read and nothing is said, as for every other item with two
  flat names. The dictionary says the other "should not be used". Alternatives: refuse, or a new code. A null under the
  current name is filled from the other only where no row gives the two different numbers, since the older may hold
  site-symmetry orders (the check's point, in the form `/code-review` gave it).
  (3) Only the deprecated column is tested for holding orders. The check leaned to testing both, and would change its
  pick for a file naming SHELXL with true multiplicities under the current name. `/code-review` found that case: a
  rounded third in P 63 m c computes as 6, the file states 2, and 2 × 6 is the general 12. The true 2 then passed for an
  order and the site kept three times its atoms. The dotted name follows the current one, so a dotted column of orders,
  which `main` read as orders, now gives `CIF_SITE_MULTIPLICITY_DISAGREES`. One file of the 2225 has the dotted
  name, and it reads the same.
- *Generality judge* (the audit row's text changed, no tier did): `weak` on wording, now fixed. The row says that a
  magnetic CIF's current column is not read. The help entry said that rounding does not explain the gap, which two
  printed decimals do, and it now gives the 0.001 reach.
- *Not settled.* The two questions under Tasks. Both cases keep `main`'s reading.
- *Looked at, not built.* `_atom_site_Wyckoff_symbol` has one flat name and one dotted, and both are read. It gives a
  multiplicity only where it holds a number: a bare letter (`e`) states one too, through the tables, and is not used.
  `_atom_site_site_symmetry_order`, which SHELXL-2019/3 writes (`tests/data/cod_7252065.cif`), is not read under any name. It gives the same
  number (the general multiplicity over the order), so a rounded site in such a file is still read off its position.
- *Next.* The two questions, then C-e's `block=`. #2788 (the coordinate rounding) is Mike's.

### 2026-12-29 — the export guide says which checkCIF alerts to expect (PR #2696, ghostshift runner)

An author who sends a rietx CIF to a journal can now read which serious checkCIF alerts to expect, and why each comes up.
Two kinds they can clear, by adding the instrument and the temperature to the file. The rest ask about a single-crystal
experiment. rietx writes no reply for the author, so C-g's replies half needs no new argument.

- *Done.* C-g (3): `docs/docs/guides/export.md` § Check the CIF with checkCIF. It is option (b) of the entry of
  2026-12-28 (2nd), which the shift lead's brief gave as settled.
- *Source.* The alerts, their level and their files come from `tests/data/checkcif/alerts_2026-10-09.json` and this file's
  Context. Three of CaF₂'s 11 level-A alerts have no name in the record, and the guide says so. What each alert asks for
  is only in outline there. The detail comes from published checkCIF reports and the IUCr's test list, read as search
  excerpts on 2026-12-29 (the IUCr page itself refused the fetch), and `cif_core.dic` holds the three items the guide names.
- *Not checked.* No file went to checkCIF, so nobody has seen the three items clear their alerts. C-g (5) can show it.
- *Review.* Prose only, so no `/code-review`, no fast suite here and no generality row.
- *Next.* (1) C-g (5), one new checkCIF run on today's writer, with the whole report kept. The guide's list then takes its
  date. (2) C-e, once WP-1918's I-c lands. (3) PR #2103 for the hook.

### 2026-12-28 (2nd session) — the GSAS-II CIF joins the other CIFs, and the checkCIF alerts are a fixture (PR #2691, ghostshift runner)

The CIF that rietx writes for GSAS-II no longer uses a space-group tag that the CIF dictionary retired in 2003. It
states displacements as U, as every other CIF from rietx does. GSAS-II reads the same phase from it as before. What checkCIF said
of our files on 2026-10-09 is now test data, so an alert it stopped raising cannot come back unseen. A template of
replies to checkCIF is not built, since it needs a new public argument. It waits on Yue as a proposal.

- *Done.* C-g (1): `gsas2.from_structure` writes the structure block's own cell, symmetry and site rows. The tag
  `_space_group_name_H-M_alt` holds the bare symbol, beside the Hall symbol, the number and the operations.
  `registry.KNOWN_VIOLATIONS` is gone. C-g (2): `tests/data/checkcif/alerts_2026-10-09.json` and
  `test_an_alert_checkcif_stopped_raising_stays_answered`. The reports were never kept, so the file is a transcript of WP-1319 and this WP.
- *Premise corrected.* B was no fault to GSAS-II. Its importer reads U and B alike, at least since 5.6.0. B went because of
  #756's decision 5. The retired tag was the fault the dictionary confirms.
- *Measured* (Windows 11, Python 3.12, `[dev]`), with GSAS-II's own importer, run offline at 5.6.3 and at commit
  `6cce0570` (2026-12-25), on gemmi's 557 settings other than `:R`. The old file and the new one give the same group, cell,
  atoms and warnings in every case. rietx reads its own file back to the same operations in all 557.
- *Found, and older than this change.* GSAS-II moves the atoms of 32 of the 33 origin-1 settings to origin 2. It leaves
  `P n -3` in place, because its table of shifts spells that key `p n -3`, so an atom at the origin gets
  multiplicity 4 where it is 2. The note `GSAS2_CIF_SETTING_IN_OPERATORS` now says so, and names only the phases it is about. Nine more settings
  (`P 21 n m`, `P 21212(a)`, `C 2 2 21a)`, `C 2 2 2a`, `F 2 2 2a`, `I 2 2 2a`, `P 42 21 2a`, `I 2 3a`, `A c a m`) have no
  equal in GSAS-II and come in wrong or not at all. By its source, its window then says "Symmetry problem likely". The
  manual names both. No warning code was added.
- *Settled by Claude*, each picked alike by a blind `decision-check`, who could see the code: the bare symbol under
  `_alt` alone, against keeping both tags (#756 decision 3) or the resolved symbol, which 5.6.3 reads as `P 1`. U against B
  (decision 5). Formula, Z, density, atom types and multiplicity left out, because GSAS-II would name the phase after the formula and warn
  of a wrong multiplicity on an origin-1 phase. `KNOWN_VIOLATIONS` removed against kept empty. A transcript now against no fixture until a new
  report, a lean. *Settled without a check:* the `P n -3` sentence stays in an `info` note, against a warning code
  of its own or a refusal, because the setting is rare and GSAS-II says so itself.
- *For Yue: the checkCIF replies.* #756 § 2.5 (Mike) asked that the writer emit `_vrf_` records from a template. A
  journal wants every A and B alert answered in the CIF. checkCIF's own report hands the author that form. Options: (a)
  nothing; (b) a paragraph in the export guide naming the alerts a powder CIF draws, and why; (c)
  `write_cif(path, replies={"PLAT197": "…"})`, the caller's text; (d) (c) with rietx's stock text. Recommended: (b), a lean, because
  the alerts are known only after checkCIF has run, and a stock reply speaks for the author.
- *The hook.* PR #2103 (Mike, open) already builds it as `verify=` on the writers, so nothing was built here.
- *Overlap.* #2103, #2224 and #2528 edit the end of `write_structure_block`, `structure_document` and
  `refinement_cif_doc`. This branch changes none of their lines.
- *Reader output.* The standard fit prints the same text.
- *Review.* `/code-review high --fix` found three texts still describing the old file, all fixed.
- *Generality*, one row, `GSAS2_CIF_SETTING_IN_OPERATORS`: `weak` as first written. "The row's `grounds` ("the act is exact")
  is contradicted by the author's own GSAS-II run. For `P n -3` in origin 1, GSAS-II builds the wrong structure, and rietx
  says only "info"." *Answer:* the evidence, the grounds, the response and the message were rewritten to its four points.
  The judge did not read the row again.
- *Tests.* Fast suite on the branch with `main` at `99e72a6c5` merged, Windows 11, Python 3.12, `[dev]`: 28661 passed, 655
  skipped, 30 xfailed. The new tests are 78 cases, 73 of them the settings read back, and two allow-list tests went. They cost
  3.1 s together on one local run, the dearest file 2.6 s. The full suite did not run: no fitted number can move.
- *Noted, not done.* GSAS-II takes `_pd_phase_name` for a phase's name before the formula (its source). Writing it would carry
  a name such as `α-Fe`, which the block name respells.
- *Next.* (1) Yue's answer on the replies. (2) C-g (5), one new checkCIF run on the FAP and NAC + CaF₂ refinement CIFs of
  today's writer, with the whole report kept. (3) C-e, once WP-1918's I-c lands.

### 2026-12-28 — a CIF atom whose element is in doubt is named when the file is read (PR #2673, ghostshift runner)

A CIF with no element column has each element read off the atom's label. Where that gives no element, as for `Ow1`, the
file used to read in silence and the fit then refused one atom at a time. The read now names every such atom, with the
line of Python that repairs it. Where the label gives an element the file's own formula does not have, as `Ho1` on a hydroxyl hydrogen, the
read says so. No element is changed or guessed, and no fitted number moves.

- *Done.* `cif._doubtful_species` raises `CIF_SPECIES_UNREAD` and `CIF_SPECIES_NOT_IN_FORMULA`, at most one of each per
  file. `forward._reraise_species_fault` lists every atom no table reads, later phases included, with the atom the
  compile stopped at first. The GUI renumbers the phase in a suggestion as it does in `where`. The manual's plan table
  (`gui-menus.md`) says when each lab plan is greyed, checked by running `plan_menu.unavailable` over the three sources.
- *Settled by Claude* (`docs/rulings.md` 2026-12-22, blind-checked): the two warnings, against refusing at read and
  against reading `Ho1` as hydrogen. Both alternatives are Yue's, and are a task of their own. Two codes
  and not an extension of `CIF_SPECIES_NORMALISED`, because that one reports a species that *was* read.
- *Measured* (Windows 11, Python 3.12, `[dev]`), over 2623 files: `tests/data`, the shipped data, and COD files
  on this disk. Every model that reads is identical before and after, and no diagnostic was lost. `CIF_SPECIES_UNREAD` fires on
  84, all with labels such as `MgM1` and `SiT`, or a type such as `Mn3.47+`, and by construction only where a fit
  refuses. `CIF_SPECIES_NOT_IN_FORMULA` fires on none of the 346 files whose elements came from
  labels, all with a formula it could compare. So it was not narrowed. A dopant the formula leaves out would set it off.
- *Who sees it.* A caller who passes no `diagnostics=` sees nothing at read, and the full list in the refusal at fit time.
  A GUI user sees a line where the file is chosen, and the row in Report. The GUI already refused a project with an
  unread species.
- *Reader output.* The standard fit prints the same text. A blind judge of the four texts passed all of them, two
  with a wording change. Both were made, but the refusal at fit time gives no assignment, since it does not know which model the caller holds.
- *Siblings, left.* FullProf, GSAS, GSAS-II, TOPAS and the recipe reader have a stated element field and keep an unreadable one as
  written. The magCIF reader (`crystallography/magcif.py`) is Mike's. All reach the longer refusal at fit time.
- *Left of the WP.* As before: C-e, which waits on WP-1918's I-c, then C-g.
- *Review.* `/code-review high --fix` found five faults, all fixed: a formula in capitals (`CU2O`) lost its metal and set
  the warning off on a right file, a count pattern could hang the read on a malformed formula, a removed atom left the
  suggestion pointing at its neighbour (`history.tree._rows_now`), and two test-table slips.
- *Generality* (the judge's verdicts). `CIF_SPECIES_UNREAD`, `CIF_SPECIES_NOT_IN_FORMULA`, `TOPAS_CELL_VALUE_MISSING` and
  their three suggestions: hold, tier 1. `cif._formula_elements`: weak, because `AL2 O3` and `NA CL` gave no reading.
  - Answer: they do now, each with a test. Two texts were corrected, which said a value the
    space group fixes needs no statement: `P63/mmc` with no `ga` is refused at first use. Left as they are: a caller with no
    `diagnostics=` list never hears of an element the formula lacks, and a hexagonal phase stating `a` alone
    is told of `c`, then refused by name for γ.
- *Counts*, on the tree with `main` at `25be9094e3` merged in: the fast suite 28350 passed, 655 skipped, 30 xfailed (`-n 6`,
  beside other sessions). 16 tests are new, 0.9 s together. No baseline was run, so the delta is not checked. No slow run:
  no number moves. Sphinx `-W`, Vale and ruff are clean.
- *Next.* Yue's two answers on #752. Neither blocks C-e.

### 2026-12-27 — the label reading #752 asked for is on `main` (PR #2658, docs only, ghostshift runner)

A CIF without a type column has its element read off the atom's label, and one note per species says so. The task said this
was unbuilt. It landed on 2026-12-26 in another WP's commit, `495130caa9`.

- *Checked* at `c00d000f8d` (Windows 11, Python 3.12, `[dev]`), on made-up labels: `Cu1`, `Cu1A`, `O2`, `O1A`, `O-h3`, `O-H7A`, `H3`,
  `Fe(1)` and `C1_2` read as their element, each with `CIF_SPECIES_NORMALISED`. `Ow1`, `SiVI`, `CaX`, `LA` and `Wat1` do not,
  and are refused by name at the scattering-factor lookup.
- *Left of #752.* Two parts, now a task of their own.
- *Left of the WP.* C-e, which waits on WP-1918's I-c for the block layout, C-g, their tests and the skill row.
- *Next.* The formula check, which needs nobody's answer.

### 2026-12-26 (hunt 12) — what a CIF from a stranger is read as, on 320 files of the COD (ghostshift runner, branch `hunt12-1226`)

A seeded random draw from the Crystallography Open Database, in strata of system, setting, age and content, was read by rietx
and by code that shares none of its own: an operator and tensor arithmetic written for this over pymatgen's tokenizer, and
pymatgen's own structures. Each file's composition, density and |F|² were compared. 295 agreed. Six differed and said so,
three differed in silence by rietx's own reading, and three in silence by a slip in the file. Three were refused wrongly at
read. Ten read and were refused by name when a model was built, four of them rightly. Nothing crashed. The files are
development data from today, and they and the scripts stay out of the repository. Five repairs came of it, and the 320 files
written by `to_cif` read back alike in both programs.

- **A loop at an origin or in a setting no symbol names is the group read.** gemmi fell back on the symbol, whose operations
  then acted on the file's coordinates with nothing said. α-quartz COD 9011493 read as Si₆O₆, at 3.87 g/cm³ for 2.64.
  COD 9005539 kept its composition and had |F| wrong by 71 %. COD 9012312 was at three times its density, under
  `SPACE_GROUP_SETTING_ASSUMED`. COD 9004170 (`F 1 2/d 1`) and 1009031 were refused. The loop is
  `Phase.symmetry_operations`, as a magCIF's is. An R cell in the reverse setting is the same case. This is C-e's
  "reader's setting from the operator loop", 9000775 included.
- **One label on several sites, with as many equal anisotropic rows, is read** (COD 1544565 was refused). Rows that differ,
  or another number of them, stay refused, and so does one row for several sites.
- **`_atom_site_aniso_B_ij` is read as U = B/8π²**, where the tensors were dropped. No file of the draw has it.
- **`CIF_SITE_MULTIPLICITY_DISAGREES` knows SHELXL-97's orders** where every site is special and the file names SHELXL, and
  where one site is printed off its position. Three of the first four it named were right files.
- **`CIF_SPECIES_NORMALISED` comes once per species**, where a file with no type column gave a line per atom (404 lines in 55
  of the first 183 files, all right).

*Settled by Claude*, blind-checked (`decision-check`, five calls, agreed on all five):
1. The loop is carried without a new code, on the maintainer's ruling of 2026-11-02 that declined the setting information.
   The alternative was an info code beside the bracketed label.
2. Equal rows are read, since every pairing gives one structure. The alternative was the refusal.
3. B_ij is converted, on the core dictionary. The alternative was to report the drop.
4. A named SHELXL settles a column of special sites only. It supersedes WP-2006's settlement of 2026-12-24, which left the
   warning. The alternative is the arithmetic alone, which `P 4/n` at its other origin defeats.
5. One note per species. The alternative was one per file.

*Open*, each a refusal of a file that reads today or a new code, so the maintainer's:
- A loop in axes no table has (`P 1 2/m 1` sheared to γ ≠ 90°) still falls back on the symbol in silence. None was drawn.
- A typo that leaves a loop closed (`-x,-y,1/2-z` under `P -1`) now moves the origin, where the symbol read it right. Only the
  bracketed label shows it.
- A number gemmi cannot read (`0.00257(13`) is occupancy 1, U 0 or a tensor component of 0.
- Different elements whose occupancies on one position sum to more than 1 (COD 2102008, O and F at 1 each).
- A site marked `dum`, whose coordinates the dictionary calls meaningless, is an atom at the origin.
- AMCSD pads a tensor to five decimals (`0.02400`), so the rounding box is ten times too tight and the table refuses it. In 13
  of 30 such files every printed component ends in 0. Two were refused for it (9017876, 9009833).
- Labels with a coordination or site suffix and no type column (`SiVI`, `CaX`), and a type in capitals (`LA`), read as written
  and fail by name when a fit is built. Four files.
- A row stating B_ij in a loop where other rows state U_ij is still dropped.

### 2026-12-26 (hunt 9) — the export guide no longer says a several-phase CIF reads back (ghostshift runner, branch `hunt89-fixes`)

`Structure.from_cif` refuses a file with two structure blocks. The guide says so and writes one file per phase. Reading a
block by name stays C-e's task (`structure_from_cif(block=)`). Settled by Claude, blind-checked.

### 2026-12-25 (hunt 4) — every refined parameter is in the refinement CIF (ghostshift runner, branch `hunt4-fixes-1225`)

The file left out the zero shift, the specimen's offsets, surface roughness, Stephens' S_HKL, the background's coefficients and added
peaks, with no word. Each is now in the text item `cif_pd.dic` gives its kind. Any refined row no item states is listed by its path
in `_pd_proc_ls_special_details` (`exporters._STATED_BY_AN_ITEM` says which are stated), so a new parameter is in the file from the start.
`test_every_refined_parameter_is_in_the_refinement_cif` walks three hard fits row by row.

*Settled by Claude* under Rule 5 *Practice*, blind-checked: `_pd_calib.2theta_offset` is deprecated and holds one additive number, so the
positions are an equation in `_pd_calibration_special_details`, as a time-of-flight bank's are. The blind check asked for a
P-spline's coefficients in full, with the knots, since the dictionary does.

A CIF is now ASCII, as its CIF 1.1 heading says: `α-Fe` is written `\a-Fe`, the IUCr's code (`numbers.ascii_only`). GSAS-II's phase
CIF has no such heading and is unchanged.

### 2026-12-24 — two faults that PR #2614 brought to the CIF symbol refusal are fixed (PR #2636, ghostshift runner)

**PR #2614 introduced both, and it was on `main` for a few hours.** No release holds them. An independent
review of the merged change found them the same evening. The shift lead reproduced them, and this PR fixes them.

- *The chosen symbol could be lost, or Python could crash.* Two symbols of different groups over a faulty list
  of operators are settled by completing the list, which can add a loop to gemmi's block. At some item counts
  (12, 18, 27, 41 and further) that moves the block's items in memory. The symbol was then written
  through a column taken before the move. The file was refused as if nothing had been settled, or the
  process ended with an access violation. `_compare_symbols` and `_read_ddlm_names` now look the columns up
  again after `_symbol_settled`, whose docstring says why.
- *An ICSD letter named nothing beside another group.* `F d -3 m S` beside `F m -3 m`, over the operators of
  `F d -3 m:1`, read as `F d -3 m:1` before #2614 and was refused after it. gemmi's table holds no such letter, so the
  match now reads the letter as the rest of the comparison does. It holds for `S` and `Z`, in both orders, for
  operators and for a Hall symbol. The order with `F m -3 m` first was refused before #2614 too. It reads now.
- *The class.* Every gemmi column, loop and block handle in `src/rietx` was read for one kept across a call that adds an item or a
  block. Only those two were unsafe. Safe: `_fill_cell` (a lookup for each number), `_join_split_loops` (it adds
  columns to a loop and no item), `_rename_labels`, `magcif.py`'s reader (it writes nothing), and the writers in
  `magcif.py`, `io/cif/blocks.py`, `io/cif/powder.py`, `io/exporters.py` and `io/projects/gsas2.py`, which fill
  each loop and block before they add the next. Erasing a column moves no item.
- *Measured* (Windows, Python 3.12, gemmi 0.7.5):
  - The lost write, 1620 files a pair of groups: `P n n m` beside `P 42/m n m` had 90 wrong and now has none, and
    `P b c a` beside `I m m a` the same. With the tags of one item swapped, which reaches the second place, 135
    and none. `P n m a` beside `P b n m` never failed, since one group number hides the loss.
  - Files with one symbol or two that agree, 20 424 over every setting gemmi holds, whole and faulty lists: none reads
    differently from `main` before #2614 (`6499e8f8a`), in the structure, the diagnostics or the refusal's text.
  - A symbol with a letter beside one it contradicts, 8544 files, against the same commit: no file with the
    operators or the Hall symbol of the lettered symbol, in either origin, stops reading. 1456 more read. 1120 with
    nothing to settle them are refused, as ruled. 140 over the operators of a third group are refused, as the entry
    below says in kind 4. `main` with #2614 did not finish this run: it crashed at the lost write, twice of two.
- *Tests.* `test_the_symbol_the_operators_settle_is_kept_at_any_number_of_tags` and
  `test_a_lettered_symbol_the_file_bears_out_beside_another_group`. All eleven cases fail on #2614's code.
- *Left as it is.* `P 3 2` can mean P 3 2 1, and gemmi reads P 32. Beside `F m -3 m`, over the operators of
  P 3 2 1, it is refused, as it was before #2614 and as `P 3 2` alone is.
- *Verification.* The CIF, magCIF, symmetry, GUI-read, docs-consistency, audit-table and portability test
  files, not slow: 1392 passed, 1 skipped. Ruff is clean and `tests.reader_output` shows no change. No diagnostic, field or
  default changes, and the unreleased note for #2548 is still true. The full suite was not run here.

**Next.** C-e, once WP-1918's I-c lands, or C-g.

### 2026-12-24 — a CIF whose two space-group symbols contradict each other is refused (#2548, PR #2614, ghostshift runner)

A CIF can state its space group's symbol twice, under a newer and an older tag. Where the two named
different groups or settings, rietx read the newer one and said nothing. It now refuses the file and names
both symbols, unless the file's symmetry operators or a Hall symbol settle which is right. A file with one
symbol, or with two that agree, reads exactly as before.

- *Ruled by Yue, 2026-12-24.* The options were "A. Refuse, but only when no operators or Hall symbol
  settle it. The message names both symbols, and you delete the wrong one. Some files that open today
  would stop. B. Warn and keep the newer symbol. C. Do nothing." Yue answered **"2A"** (2 is the
  question's number). The same answer covers PR #2474's refusal where the newer tag is dotted.
- *Narrowed the same day.* An earlier state of the PR also completed faulty operator lists in every file and
  added a warning, `CIF_OPERATORS_COMPLETED`. The ruling of 2026-11-02 on #913 had declined a diagnostic for such
  a list. Both are gone, and what was measured is kept beside that ruling, in § Tasks.
- *How a contradiction is decided.* `cif._symbol_settled` is the one function. A whole list of operators decides
  first, then a Hall symbol, then a list with a small fault. `cif._mend_operators` completes that list where
  its operators generate a setting that one of the two symbols names. It does not where the list could also be
  the other symbol's list cut short or mistyped, or where a named setting fits the stated cell better,
  by any amount, or where the file holds another list that differs. The refusal then says why the list settles nothing.
- *What counts as a contradiction.* Two symbols that can share a setting agree. So `C2` agrees with `C 1 1 2`,
  `P 3 2` with `P 3 2 1`, and `C m m e` with `C m m b`. ICSD's letters `S` and `Z` are read as origins 1 and 2 for this
  comparison only. A test writes each of gemmi's settings six ways and finds no contradiction.
- *Every kind of file that reads differently from `main`:*
  1. Two contradicting symbols with nothing to settle them, or only a space-group number: refused. `P n m a`
     beside `P b n m` read as `P n m a`. This is the ruling.
  2. Two contradicting symbols over a faulty list: read by the list. `P n m a` beside `P b n m`, over the operators
     of `P b n m` less `x,y,z`, is `P b n m`, and `main` read `P n m a`. Where the list settles nothing, refused.
  3. Two contradicting symbols over a list that lost its centring translation, with a Hall symbol: read by the
     Hall symbol. `main` read the primitive group.
  4. A symbol with an ICSD letter beside one it contradicts: refused by kind 1. `F d -3 m S` beside
     `F d -3 m:2` read in origin 2. Over the operators of a third group it is refused too, as `main` does for every
     symbol gemmi can name (#913).
  5. Dotted files that `main` refused already get the new wording.
- *Measured* (Windows, Python 3.12, gemmi 0.7.5), against `main` `c78c7f386`:
  - Files with one symbol: 28 147, of which 24 985 hold a faulty list of operators. None reads differently, in the
    structure, the diagnostics or the message of a refusal.
  - Files with two symbols that agree: 18 987. None reads differently. `main` refuses 43 of them (dotted tags, two
    names of one setting), and so does this, in the new wording.
  - The 1204 files of the grid (43 symbol pairs, four tag spellings, seven cases): 67 that read before are
    refused, 22 with nothing else, 44 with a number alone and one by the end of kind 4. No file with the whole
    operators or a Hall symbol of either symbol reads differently, that one apart.
  - 144 000 faulty lists beside two symbols: none was completed to the other symbol's group. 74 363 were
    completed to their own, and 53 003 are refused. The rest are whole groups as they stand and are taken at
    their word, as on `main`: 10 403 the right one, 6521 a smaller or another group.
  - The 23 CIFs in the repository read as before. How often real files contradict themselves is not known.
- *Settled by Claude.* (1) A space-group number does not settle it. Grounds: the ruling names operators and
  the Hall symbol alone, and the core dictionary says those define a setting. The alternative reads the
  symbol whose group has that number. (2) `P n m a` beside `P b n m` is refused, although the dictionary lets the
  newer tag hold an unconventional setting. Grounds: the ruling, since nothing says which setting the atoms
  are in. A #2474 test that read such a file is removed. (3) A list that fits both symbols' groups is
  refused, on "refuse rather than guess". The alternative reads the group it generates. `decision-check` picked
  the same on (1) and (2), having seen the code. It was not run on (3).
- *Not changed.* A magnetic CIF's ordinary symbols are not compared. That path is Mike's.
- *Left as on `main`.* Operators and a Hall symbol that name two settings read by the operators, with no message.
  With a dotted tag and nothing to settle it, `C 1 1 21` beside `C 21` is refused although the two can agree.
- *Practice, read 2026-12-24:* GSAS-II's CIF importer takes the older tag first and cctbx takes `_alt`
  first. Neither compares the two, so they can read one such file in two different groups.
- *Reviews.* Two independent reviews read the wider version. Their cases were run again on this one.
  `/code-review` was not run on it.
  A third independent review read this version. It found two files that raised gemmi's or Python's own error, where
  every refusal is a `ValueError` that names the file: an operator written in `h,k,l`, and a `?` quoted twice as the only
  operator. Both files are now refused that way. One faulty list typed two ways
  counts as one list, and a second list that is whole is no longer called unusable.
- *Verification* (Windows, Python 3.12, `[dev]`, `main` `6499e8f8a` merged in). The CIF, magCIF, symmetry, GSAS-II, GUI-read, help
  and silence test files, slow rows included, gave 2299 passed, 2 skipped and 1 xfailed. The documentation, skill,
  audit-table, help, API-manual and portability files gave 444 passed and 1 skipped. The manual's files passed one code
  edit earlier. In that run one test of `test_portability.py` failed, when a `rietx skill --print` process crashed under load. It
  passed on each of four later runs. Ruff and Vale report no error, and `tests.reader_output` and
  `tests.audit_delta` no change. The fast suite and the full
  suite were not run here. No diagnostic code is added, so there is no skill row, help entry or audit row.

**Next.** Merge PR #2614. Then C-e, once WP-1918's I-c lands, or C-g.

### 2026-12-24 — a CIF that spells its items with a dot is read (PR #2474, by Mike, merged in PR #2615)

Some CIFs write `_cell.length_a` where most write `_cell_length_a`. The dotted form is the core
dictionary's own name for the item. The reader used to lose such an item and say nothing. Diamond with
its origin stated that way came out with 16 carbon atoms a cell where the file means 8. The items are
now read under either name. Issue #2324 is closed.

*How.* `cif._read_ddlm_names` renames each dotted item on the parsed block, before gemmi's builder
runs. The list is `cif._DDLM_NAMES`. One test holds it to the vendored dictionary's aliases, and one
holds it to what gemmi's builder reads. A file that states one item under both names with values that
really differ is refused, and the message names both. A magCIF's dotted symbols and operators stay unread, since
its group comes from its magnetic operators.

*Two symbols that contradict each other.* Yue's ruling of 2026-12-24 is in the first entry of
§ Inherited. It is built for a file that spells either symbol with a dot. Our commits on the sync branch
bring Mike's head `6ab686da7` to it. That head refused a file whose operators or Hall symbol settle the
symbols, in two cases, and read one that nothing usable settles.

*Settled by Claude under the ruling's words, "refuse only where nothing settles the setting":* two
undotted symbols whose operators bear out the older one now read. `main` refused them as operators
against `_alt`. The alternative keeps that refusal until the undotted case is built.

*Checked.* Mike compared `main` with `6ab686da7` on 4732 CIFs and 2447 magCIFs. Every file gave the same structure
or the same refusal. No file needed a dotted name, so the reading rests on files written for the tests.
The gates are in PR #2615.

*Next*: refuse two undotted symbols that disagree with nothing to settle them (#2548). It is the
`not dotted[0]` return in `_compare_symbols`, and Mike has said a small PR follows.

### 2026-12-23 — a weight column that looks like esds is read and reported (PR #2558, ghostshift runner)

Some deposited powder CIFs hold esds in `_pd_proc_ls_weight`, the item the CIF dictionary
defines as the weight 1/σ². rietx read them as weights, without a word. In the deposit
of issue #1449 σ then came out about 26 times too small. The column is still read as 1/σ², and
`PATTERN_WEIGHT_SCALES_AS_ESD` (warning) now says that it looks like esds.

- *Ruled by Yue, 2026-12-23.* Asked "When a CIF's weight column looks like esds, what should
  rietx do?", he answered **"Warn and read it"**. He had been told that 15 of 69 real deposits
  have the fault, that the check reads how the column changes with intensity, that the new
  warning and its threshold need his approval, that a flat pattern is silent and a short noisy
  flat one can fire by chance, and that an ignored warning leaves the fit wrong. The code and
  its bar of 1/4 are approved by that answer.
- *Built.* `io/formats/pdcif.py::weight_slope` fits the power b in w ∝ y^b. For counts a weight
  has b = −1 and an esd has 1/2. The warning fires above 1/4, midway between a constant weight
  and an esd. Rescaling the pattern does not change b. The message gives the median σ of each
  reading against √y. A σ the caller corrects before fitting settles the note.
- *Measured.* The count put to Yue was wrong. The script that made it merged patterns with the
  same number of points and exact 1/y weights. There are 81 distinct patterns and not 69. The
  15 stand, at 0.296 to 0.505, against 66 at −3.72 to −0.228. All 15 sit beside
  `_pd_proc_intensity_net`, and only 17 of the 81 state that item with weights. So on a net
  column, in this sample, esds are the usual content.
- *The net-column check divided by the same wrong σ.* Where the new warning fires,
  `PATTERN_NET_HAS_BACKGROUND` now takes the column itself as σ, and its message says so. Three
  of the four deposits its threshold rests on had been misread. COD 2017714, 2242532 and 2310780
  give a smallest y/σ of 15.6, 17.1 and 32.2, where the audit row said 955, 1212 and 6037.
  All three still fire. On COD 1508527 to 1508532 a false warning goes away. Settled by Claude
  under the brief's test, "whichever tells the user less that is false". Withholding the check
  was the alternative, and it would drop a true warning on those three.
- *Generality.* The `generality-review` agent judged both new rows and the suggestion to hold.
  Its corrections are in: the count, the conditions of the chance-firing figures, and "refined
  values shift" in place of "are wrong". It judged `NET_BACKGROUND_MIN_SIGMA` = 5 **weak** on the
  corrected numbers. Real deposits sit at 4.4 (silent), 5.0 and 6.3 (both fire).

*Question for Yue.* His approval of that 5, on 2026-10-24, was given on the range 14 to 6000.
The corrected range is 14 to 32. Does 5 stand? The value is unchanged here, and nothing waits
on the answer.

### 2026-12-23 — the GUI says what reading a file changed

The window dropped every note a CIF's reader made. A rutile file without its b opened as if the file
stated b. New project now has a line under the phase, `b: missing cell parameter taken from the
space group`, and the reader's sentence in a fold below it. After `Create project` the Report tab
has the row and the status bar counts it.

*Ruled by Yue 2026-12-23*, between three pictures: option C, "the line in New project plus the lasting
row in Report with the status bar count". A was the line alone. B was the row alone. A CIF read into
an open project (`Replace from CIF…`, `Add one from a CIF…`) gets the count and the row, and no notice
in Parameters. This extends his ruling of 2026-12-12 for a pattern file and an old log
([WP-1522](1522-the-gui-says-what-the-read-repaired.md)). The pictures are in the private review
repo, under `1933/`.

*Where a note is kept.* The history step that read the file holds its reader's list, in the `diagnostics`
and `notes` fields a node already has. No stored format changes. `RefinementTree._file_diagnostics`
walks back from the head to the last step that read a CIF and the last that read an instrument
profile. So a reopen keeps the rows, an undo takes them away, and a clean file clears them. A row
follows its phase by name and its atom by label, and goes when they do. The project document carries
the list as `file_diagnostics`. The caller says which files a step read with
`history.tree.model_read_from`, a context round the call, so no public verb gained a keyword.

*Settled by Claude*, under his ruling and WP-1522's.

- A warning or an error gets a line. An info stays in the fold and in Report, since the status bar
  counts warnings and errors alone. The alternative was a line for each, so four respelt atoms would
  have made four lines.
- Notes of one kind share a line that names each thing: `Ti1, O1: …`. Six are named, then a count.
- The instrument profile is in, by the same mechanism, in both places.
- The series list is in, as a line and a fold under the table in the panel's own styles. Its lasting
  record is the row in each pattern's result. A series read back from the project has no line until it
  is run, because the note is not stored with it.

*Tests.* `test_gui_read_notes.py` (14, the routes and the row that follows its phase),
`test_gui_read_notes_browser.py` (6, real clicks in chromium, skipped in CI), `readnotes.test.ts` and
one case in `report.test.ts`. The 17 Python cases written first all failed on the tree without the change.

*Code review* (`/code-review high --fix`), five findings. Four fixed, each with a test: an adopted
indexed cell kept the replaced phase's rows; a row pointed at the wrong atom after one was deleted;
of two phases with one name, the one that stayed could take the other's row; and a preset instrument
kept the old file's row. **Left**: `Refinement.merge` takes the model from the preferred side, and the
rows follow the first parent, so after a merge the rows can be the other side's or missing. The
window has no merge, so this needs a script. The merge step does not record its side.

*Measured*, `[dev]` venv, macOS arm64, on main `87bb88cb1` with #2499 and #2500 merged in. Fast suite:
20189 passed, 580 skipped, 31 xfailed, 1 failed. The failure was the check for the package's old
names, one of which is also the mineral the new tests had used. They use zircon now, and that check
and the new tests pass. The suite was not run again, since only those two test files changed.
Vitest: 1279 passed.

*Gotcha.* `gui-guide.md` stands at 49 997 characters of its 50 000. The next sentence there needs a
split or a cut.

*Next*: the merge above, if a script user meets it. The 2026-12-22 entry's list stands.

### 2026-12-22 — a CIF cell value left out is filled from the space group or refused (PR #2499)

A CIF that forgets one of its six cell numbers used to read as a cube of 1 Å, with nothing said, and
every peak it predicted was wrong. The reader now works the number out where the space group gives
it, and says which number it added. Rutile without its b reads with b = a. Where symmetry leaves the
number free, or the file does not settle its space group, the file is refused and the message names
what is missing. A number no cell can have, such as a length of 0, is refused too. No CIF at hand
changes: 27 were read before and after.

*Ruled by Yue 2026-12-22, twice.* To "If a CIF leaves out a cell value its symmetry fixes, should rietx
refuse it?": "Fill it in". He was told what stays refused: a missing value symmetry cannot supply,
an impossible value, and a file whose symbol does not settle the value, such as a bare R symbol.
Later, to "Should a "?" in place of a cell value that symmetry fixes be filled in too?": "Yes, same
way". He was told that a `?` symmetry cannot settle, such as rutile's c, stays refused. So his ruling
of that morning, which refuses a CIF whose cell length is `?` or `.` (PR #2240, relayed by the shift
lead), stands for an item symmetry leaves free. The standing entry is in `docs/rulings.md`. An
earlier build of this PR refused every missing item.

**One answer is open, and the merge does not wait for it.** *Mike, on #2474: does a magCIF fill too?* It
is refused, naming the tag, since a magnetic reader's behaviour is his. An absent item and a null one
are both refused, the null as #2240 left it. The parent group and the magnetic operators can give
different answers, so filling needs him to say which one supplies the value. The question was posted
there on 2026-12-23.

*How the space group is settled.* `_fill_cell` in `crystallography/cif.py` runs before gemmi resolves
the group, because gemmi reads a bare R symbol's axes off the cell. It takes every statement the file
makes: the operator loop, the Hall symbol, the H-M symbol under both tags, and the number. Each allows
a set of tabulated settings, and the answer has to lie in all of them. Stated angles may rule a
setting out, by the reader's own 0.1° band. Every setting left must give the same value, so `F d -3 m`
with its origin open still fills. The value comes from `symmetry.complete_cell`. The finished cell is
then checked against the group the reader resolved, with the parameter table's two tests. A tetragonal
file with γ = 93° and no b is therefore refused.

| fills | refused, naming each missing tag |
|---|---|
| tetragonal b from a, or a from b; hexagonal γ; orthorhombic angles; cubic from any one length | tetragonal c; a cubic cell with no length; any triclinic item; the free monoclinic angle |
| monoclinic angles on any unique axis; a short symbol (`P 21/m`) whose stated angle shows the axis | `P 21/m` with its other two angles 90° and one missing |
| `R -3 m` where the stated angles, a Hall symbol or a loop show the axes | `R -3 m` where the missing angle is what tells the axes apart |
| | no space group; a statement that names no tabulated setting; statements that disagree; stated numbers that contradict the symbol; a magCIF; a dotted cell tag (#2324) |

*Also refused, from the same class.*

- Six items present, some in a loop and some outside it, read as the same cube.
- A dotted cell (`_cell.length_a`, #2324) read as the same cube where the site tags are not dotted.
  The message says the file states that spelling.
- *A number no cell can have* (`_impossible_cell`, found by #2240's reviewer for a length of 0). A length of `0`
  read as 0.0 Å. A length of `-4.2` gave d-spacings, wrong ones where an angle is not 90°, and so did
  an angle of 200°. An angle of 0 was refused as "does not read as a CIF". Three angles that form no
  cell (20°, 20°, 170°) read. The dictionary's ranges, `0.0:` and `0.0:180.0`, admit the zeros.
- The null message told the author of a null cell length about a source that writes 0 as `.`. That
  advice is now a coordinate's alone (PR #2240's review, note 1).

*The dictionary, checked at the source.* The core dictionary 3.3.0 gives neither a length nor an angle a
default. DDL1 core 2.4.5 gave the angles 90°. COMCIFS removed it from both in 2018, because "in
practice the absence of a data name does not always mean that the default value is intended"
(COMCIFS/cif_core issue 57). So no angle defaults to 90° here: the space group gives it. cctbx fills
the same items. GSAS-II does not read such a file. TOPAS, FullProf and VESTA were not checked. The
survey is `docs/practice.md` § A CIF that leaves out a cell item.

*#2240's tests.* `test_a_null_cell_length_is_refused_by_name` held a null a, b and c under `F m -3 m`, where
the other lengths give each one. All three cases now run under `P -1`, where the length is free, and
check the new wording. The same nulls under a cubic group are filled in `test_cif_cell_filled.py`. A
null cell angle was refused before #2240, and it is filled too where the space group gives it.

*Settled by Claude, checked blind* (`decision-check`, seven calls). Agreed: a new code, since
`CIF_CELL_ANGLE_CORRECTED` says a stated number was moved; one diagnostic a file, listing each item;
filling under a bare R or a short monoclinic symbol where the stated angles leave one setting, and
under an open origin; no python warning for a caller without a list. The checker's fact was taken on
one: an H-M symbol the tables do not name (`P4(2)/mnm`) is passed over beside a loop that names the
group, as for a whole cell. It leaned to `info` where this is a `warning`. Kept: the shift lead asked for the
convention of the reader's cell repairs, both warnings, and the reader has a comparison to make.

*Generality* (judge of 2026-12-22). `CIF_CELL_FILLED_FROM_SYMMETRY`: **holds**. Its `suggestion`: **weak**,
because it blamed the space group where a mistyped a gives a wrong b as well. Reworded to name both,
with the help text and the row. The 0.1° band's second use is now in `CIF_ANGLE_CORRECT_MAX_DEG`'s row,
and a test sits on each side of it.

*Code review* (`/code-review medium`), four findings. Fixed: a fill dropped its source's trailing zeros,
which widened the tie correction's band, so b = 4.000 beside c = 4.45 read as a cube of 4 Å; a
malformed source was reported as a bad value of the missing tag; `docs/rulings.md` was over its
ceiling, paid for by folding two pairs of entries. **Left, and Yue's**: the GUI's CIF import drops the
reader's whole `diagnostics` list (`gui/imports.py`, `_read_cif`, and `gui/session.py`, `_structure_form`),
so a filled b shows there as if the file stated it. Every CIF repair is dropped the same way.
Where the import shows them is a visual question. Yue answered it on 2026-12-23 (the entry above).

*Other readers of a cell.* A GSAS-II project and a GSAS experiment file with no readable cell are
refused by name already. A `.rex` project's schema requires all six. `read_pdcif` reads no cell. A
recipe short of one raises a bare `KeyError` naming the key and no file (`io/recipe.py:1167`),
loud and left. **Left, and silent**: the TOPAS `.inp` reader takes an absent `b` or `c` as `a`, and an
absent angle as 90, under any space group. What TOPAS does was not checked, so it is filed in
[1455](1455-a-topas-tchz-profile-reads-in.md)'s Inherited.

*What #2240 owes.* It merged as `291a497fb` on 2026-12-22. It refuses a null cell length, naming file and
tag, by Yue's ruling, narrowed above. A blind check had given the same answer. It refers to #913 and closes no
issue. It answers the null cell length named in the 2026-11-29 entry's Next, item 1. Its note is
`docs/releases/unreleased/wp1933.code-to-check.md`.

*Measured*, `[dev]` venv, macOS arm64, with main `bd170509d` merged in. Fast suite: 19794 passed, 590 skipped, 31 xfailed, no failure.
That tree is `1e498a377`; main moved after it by PR #2503 alone (`4b132fb21`), merged with no conflict and tested by CI.
None of the 22 tests added is a skip. They cost 4.3 s together, 4.1 s of it in `test_cif_cell_filled.py`.
31 mutations of the fill, applied one at a time, each fail at least one test. One test leaves out all
that symmetry gives under every setting gemmi tabulates, and each cell comes back. With the cell checks of an
impossible number removed, 18 of their 20 tests fail, and the other two are the cells that must read. The
27 CIFs at hand, 23 in the tree and 4 local, read as before: none lacks an item. The slow suite did not run
here, since no measured number can move. `tests.reader_output` is unchanged. Skill: one row, which
sends the reader to the explanation.

*Gotchas.* A caller that passes no `diagnostics=` list hears nothing of a fill, as with every
repair of this reader. [2304](2304-a-readers-repairs-reach-the-fits-diagnostics.md) left a structure's
repairs out, since a field on `Structure` changes a stored format. The open pull requests on this reader, tried at `24da298fc`: #2323 conflicts in the import list
alone, where both sides' names stay. #2474 merges with no conflict and two tests fail. Whoever merges
second makes `test_a_dotted_cell_is_not_called_absent_only` assert the cell read, moves
`test_a_null_in_a_dotted_cell_is_refused_under_the_files_own_tag` to a length symmetry leaves free,
drops the `dotted` clause of `_fill_cell`, and gives `_left_out` and `_impossible_cell` #2474's
`spelled` map, so that a message names the file's own tag.

*2026-12-24:* PR #2474 merged second and carries the update above.

*Next*, in order: Mike's answer; then the 2026-11-29 entry's list.

- **2026-12-20** — Yue ruled which origin a CIF's bare two-origin symbol names when the
  file has no operator loop and no Hall symbol: origin 1 with a warning, as Rule 1 says for a
  typed symbol. His answer, "(a)", and the options put are in
  [WP-1452](1452-spglib-to-moyo.md)'s handover log. Task C-e's one resolver for a bare
  symbol gives that answer; the primary path's `F d -3 m:2` (Context, *The reader's
  setting*) is what it replaces. PR #2323 (Mike's, open) carries the code change. Nothing
  was built here.

### 2026-11-29 — #913 items 1-3 merged (PR #1587); the entry's questions answered

The CIF reader's two refusals and the higher gemmi floor are on `main`. A file whose operator
loop generates a different group from its H-M symbol is refused, and the message names both
groups. A coordinate written `.` or `?` is refused by file, site and tag. The 2026-11-16 entry's
two questions are closed: an occupancy null keeps reading as 1.0, and the 7 `B 1 21 1` database
entries stay refused. Claude settled both, and Yue may reverse either. A third question, a
full-cell file under a higher-symmetry symbol, was ruled by Yue: the refusal stays, and its
message names both ways to fix the file.

*Done.* PR #1587 (outside contributor, reviewed head `c38d05c00`, synced to `4f3823ce5` for the
index) merged as `197b4c680` on 2026-11-29. It refers to #913 and closes no issue, since #913's
thread still carries C-e's setting case. The three #913 tasks were ticked in the PR. The release
notes sit in `docs/releases/unreleased/1587.code-to-check.md` and
`1587.requirements-that-rise.md`. The 2026-11-16 entry's `releases/1.12.0.md` is stale: they
moved on 2026-11-17, after the review of PR #1645. This entry was written by a ghostshift runner
in PR #1894, which changes only WP files, the index and the v1.13 record.

*The answers.*

1. *The occupancy default.* An occupancy written `.` or `?` keeps reading as 1.0, citing IUCr
   DDL1 core 2.4.5's `_enumeration_default 1.0`. Settled by Claude on 2026-11-16 (the decision
   notes posted on PR #1587 on 2026-11-17), under Yue's 2026-11-02 ruling ("by the `cif_core`
   default, checked against the dictionary"). The vendored DDLm 3.3.0 states a range and no
   default, which is silence rather than a contradiction. Alternative: refuse it like a null
   coordinate.
2. *Files that read right by luck.* The 7 `B 1 21 1` entries stay refused. Settled by Claude in
   the same notes, under root CLAUDE.md, which treats a contradicting symbol and angle the same
   way: their closed operator loop is a different space-group type from the symbol. Alternative:
   trust the symbol when gemmi has no setting for the loop.
3. *Full-cell P1 files* (the PR's question 3): a non-P1 symbol over a loop of `x, y, z` alone.
   **Ruled by Yue 2026-11-18 on PR #1587**: keep the refusal, and give this one shape both
   remedies. If the listed atoms are the whole cell, write `P 1` as the symbol or drop the
   symbol. If they are only the asymmetric unit, the loop was dropped, so delete it and the
   reader builds the structure from the symbol. Background from the ruling: JARVIS-Tools writes
   the full-cell shape, often for a primitive cell, which a closure test refuses too. CrystaLLM's
   raw output writes the dropped-loop shape. Neither shape appeared in 112 local CIF blocks.
   cctbx refuses the same files, and GSAS-II reads by the symbol and warns. Built in
   `28cda0472`. The 2026-11-24 review narrowed the long remedy to a loop of one operation
   (`c38d05c00`), because a centred P1 loop under `C 1 2/m 1` was also told to write `P 1`, and
   following that advice reads the file with half its atoms.

The same 2026-11-16 notes also settled #752's reading of a label with no type symbol. It is
recorded under that task, and it is unbuilt.

*Moved.* The PR's round-1 note for WP-1921 (the adapter must repair `.` before the core reader
sees it, and the 7 `B 1 21 1` export entries are refused) is now in WP-1921's `### Inherited`, as
written. The review asked for that move because CONTRIBUTING gives a contributor edits to the
PR's own WP only.

*Measured* (the review's gates). On the merged tree over main `917b74174`, every `test_cif_*`
file plus `test_magcif`, `test_portability`, `test_audit_table` and `test_docs_consistency` gave
383 passed in 16 s (gemmi 0.7.5, spglib 2.8.0). PR #1587 was then stacked with PRs
1734, 1706, 1738, 1700 and 1401 onto main `d240a039e` (stack `c76533908`). The fast suite gave 16 066
passed, 467 skipped, 30 xfailed and 0 failed, in about 9 min. The slow tier gave 967 passed,
25 skipped, 19 xfailed, 1 xpassed and 0 failed, in about 27 min. All runs were on macOS arm64,
Python 3.12, `[dev]` without jax, under the suite lock. #1401 was in that stack and is not
merged. It touches docs and tests only.

*Next*, in order:
1. C-e once 1918's I-c lands. It covers the reader's setting from the operator loop, COD 9000775
   (α-quartz at an origin shifted c/3) and the null cell length that reads as 1.0 Å.
2. #752, built as settled above.
3. C-g.

### 2026-11-16 — #913 items 1-3: two refusals and the gemmi floor (PR #1587)

The CIF reader no longer builds the wrong structure in silence when a file's
operator loop and its H-M symbol name different groups: it stops and names
both, so a C2/m file whose loop lost the centring, or a P6₁ loop under
`P 61 2 2`, can no longer come back as half the atoms. A coordinate written
`.` or `?` is refused by file, site and tag instead of failing with an
anonymous NaN error. The declared gemmi floor is now one under which the
reader runs at all. A loop at another setting or origin of the symbol's group
still reads as before, and so does a loop that is no group. Two questions go
to the maintainer (below): the occupancy null's default, and the 7
database files that read right today by luck and are now refused.

- **Done.** Claimed (draft PR #1587). Item 1 (`4d22205fc`): `_number_fault`
  refuses a null coordinate and says what the null means; an occupancy null
  still reads 1.0. Item 3 (`b3ce12859`): `_closed_operations` tests the loop's
  closure exactly (gemmi's 1/24 units, translations mod one cell), spglib names
  the closed loop's type, and `_refuse_operators_against_symbol` refuses when
  that type number differs from the symbol's. A magCIF and a bracketed rietx
  label skip it. Item 2 (`dcea78411`): `gemmi>=0.6.6`. Release notes staged in
  `releases/1.12.0.md` (§ Code to check, two; § Requirements that rise, one).
  `### Inherited` was left as it stands: open PR #1471 adds entries to it, and
  the #913 entry there is now half consumed (items 1-3 here; C-e's setting
  from the loop stays). Forward reference to 1921's Inherited: the adapter's
  "`.` as 0" must now run before the core reader, and the 7 `B 1 21 1` export
  entries are refused.
- **Measured.** The issue's cases A-L on this branch: C, C′, F, H, J, K and L
  refused naming both groups; A, G, I, origin-2 `F d -3 m` and B (no group)
  read as on `main`. On `main` 8 of the 13 new loop tests and 3 of the 5 new
  null tests fail (the 2 occupancy rows pin unchanged behaviour). gemmi floor,
  measured in scratch venvs (`[dev]`, darwin arm64): 0.6.5 lacks
  `SmallStructure.spacegroup` and every new reader test fails on it; 0.6.6 has
  it and the CIF test files pass (`test_cif_*`, crystallography, magcif,
  operator_list_phase, exporters, symmetry_orbits, wyckoff, species_fallback,
  site_twins_merged, projects_gsas2: 830 passed before this branch's tests
  were added; 835 on 0.7.0 with them). The full fast suite was not run under
  0.6.6. A sweep of the 19 CIFs in the repository and 28 COD files in the
  maintainer's local reference set reads identically on `main` and here. A
  read-only review agent built every one of gemmi's 564 settings (644 symbol
  spellings) as a file stating its own loop: none refused, on gemmi 0.7.5 and
  0.6.6; enantiomorph swaps and same-setting different groups were refused.
  Fast suite on a shared Linux workstation (`[dev]` with gemmi 0.7.5, x86-64
  under WSL2, `-n 8` on 8 pinned cores, co-tenant beside five other runs,
  tree `dcea78411`): 14867 passed, 280 skipped, 32 xfailed, 2 failed in 536 s.
  `test_portability` named the three `write_text` calls without `encoding=` in
  the new loop tests, fixed in `bbd945a4c` (the file then passes beside it,
  locally). `test_tutorials[02_simple_rietveld]` failed with "Kernel died before
  replying to kernel_info" and passes alone (`[dev]`, darwin arm64), so a
  kernel start under load. Total 15181 against 15162 for another branch's run on the same
  base `bc77a934e`: +19, the 19 cases added here, no new skip. Canary
  (touched files + audit_table + help + docs_consistency, `-n 4`):
  146 passed, 34 s, 4 cores, 155 % CPU. The full selection was not run: nothing
  here moves a fitted number.
  Added tests (`tests.added_test_times`, that run's junit): 19 cases in 0.15 s
  together, the dearest 0.12 s for 5 cases, so none joins the slow tail.
  `python -m tests.reader_output`: exit 0, unchanged against `bc77a934e`.
- **Review.** `/code-review` was not run (it edits the main checkout under
  ghostshift); a read-only review agent read the diff and found no
  correctness bug. Observations kept, not changed: a malformed symbol gemmi
  reads by dropping spaces (`'P 3 2'` → P 32) can now refuse a file whose
  loop is a proper P 3 1 2; a loop missing every non-identity operation is
  refused, as the ruling intends; a primitive-basis loop of an origin-2 group
  under its bare symbol still reads as origin 1 with nothing said (on `main`
  too; C-e's).
- **Generality.** No row added to `_audit.py`, and no heuristic the table
  cannot see: the two refusals choose no threshold (the type comes from
  spglib, the null meaning from CIF). Judge not dispatched; the tier line is
  in Context.
- **Questions for the maintainer.**
  1. *The occupancy default.* The ruling reads an occupancy null "by the
     `cif_core` default, checked against the dictionary". Checked: the DDLm
     core 3.3.0 vendored in `tests/data` states **no** default for
     `_atom_site.occupancy`, nor does the DDL1 2.5.0-dev in COMCIFS's legacy
     repository; the IUCr DDL1 core 2.4.5 states `_enumeration_default 1.0`.
     The reader keeps 1.0 (as on `main`) citing 2.4.5. If the current
     dictionary is the authority, an occupancy null has no default and would
     be refused like a coordinate.
  2. *Files that read right by luck.* #913's follow-up counts 7 `B 1 21 1`
     entries whose closed loop is a B-centred P-1. `main` built them as
     `B 1 21 1` because gemmi tabulates no setting for that list and fell back
     on the symbol. The ruling's rule ("a different group, beyond a setting or
     origin choice") refuses them now, with the other contradictions.
- **Gotchas.** `_cell_length_a ?` reads as **1.0 Å** with no diagnostic, on
  `main` and here: gemmi gives 1.0 for a null cell length, so no NaN reaches
  `_number_fault`. Not in #913's three items; it belongs with the reader's
  null rule (C-e or an issue). A null cell *angle* does give NaN, so it is now
  refused by tag.
- **Next**, in order:
  1. The maintainer's two answers above.
  2. C-e once 1918's I-c lands: the reader's setting from the operator loop,
     which also fixes COD 9000775 (α-quartz at an origin shifted c/3, still
     read with the table's operators, Si₆O₆ for Si₃O₆) and the null cell
     length.
  3. #752's decision, then C-g.

- **2026-11-03** — the maintainer's ruling on #913, recorded for a later build.
  The answer to the operator-loop question is "minimum": refuse what reads
  wrong in silence, and build nothing for the rare cases. That is three
  checklist items under § Tasks. The declined list and the condition that
  reopens it are written beside them. Nothing was built and no code moved.
  The reply on the issue was already posted. Recorded in PR #1369, a
  ghostshift runner's branch carrying the 2026-11-02 rulings for four WPs.

  *Next.* Any of the three #913 items can land alone and before C-e; item (2)
  is the cheapest. C-e itself is unchanged.

### 2026-10-09 (2nd session) — C-d landed: the pattern block, checked by checkCIF

A refinement CIF from this package now deposits every measured point and says
which ones the fit used. It states the experiment and the method: the probe,
every emission line with its weight, the geometry, the absorption and the last
shift over su. Each phase's cell volume now has an esd from the whole
covariance, in every fit mode, and the CIF writes it. checkCIF finds no syntax
error, and the pattern-level alerts are gone. The A alerts left are the
single-crystal and instrument items the VRF template (C-g) answers. The phase
table and the links between blocks are not done. They belong to the multi-block
layout (C-e), which waits for WP-1918.

- **Done.** Claimed (PR #854, stacked on #851, base `main`). Inherited folded
  into Context and Tasks: all five entries were from 1319's close the same day
  and still held. C-d in four commits (`9b99fd14`, `7ac7f64e`, `0071e887`,
  `278ad847`) with the record (`8eb52895`). Context has the four choices C-d
  made (QPA to C-e, PO as a sentence, no constraint count, the `_refln` loop
  through `write_cif` alone) and the checkCIF table. Staged in
  `releases/1.8.0.md`: the renamed pattern tags under § Files that change, and
  § New.
- **`/code-review high --fix`** found ten and fixed eight (`74e83188`). The
  weights now use `RefinementResult.sig()`, the root rule for a weighted
  residual. `_fit_pattern` is recorded beside `result_`, so a cancelled fit
  keeps the previous result with its own pattern. `read_pdcif` pairs σ with the
  intensity column it chose. `text()` wraps what it moves to a text field. The
  Gaussian broadening terms state deg², now read off each `Parameter.unit`.
  `_geom_special_details` states the method only where a row has an su. Two
  helpers became one. Declined, one each way: the reader's 2θ and intensity
  preference, which this branch had flipped for nothing, is restored, so a
  foreign pdCIF stating both reads as before. Folding `cell_volumes` into
  `_sigmas` is left: one rule for a `None` esd now lives in two places.
- **Measured.** FAP (`test_acceptance_fap`'s protocol, Rwp 0.0925): 5753 points
  read back, weight 0 on the three excluded. NAC + CaF₂ (`examples/nac_11bm.py`,
  Rwp 0.0933): 59 498 points written against 22 003 fitted, a 2.5 MB file. σ(V)
  1077.274(13) and 163.1862(62) Å³. checkCIF A/B/C/G: FAP 3/0/1/4, NAC block
  3/0/3/6, CaF₂ block 11/0/0/13 (Context). Fast selection on `main` (`ba9659fd`)
  merged into the branch, `[dev]`, darwin arm64, nothing else running: 8941
  passed, 172 skipped, 1 xfailed in 3:41. Against 1319's 8929 + 172, +12: eleven
  added cases and one more `test_every_base_subclass_survives_the_new_getattr`
  case for `CellVolume`; no new skip. `added_test_times`: the 11 cost 1.03 s
  together, the dearest 0.24 s, so none joins the slow tail. The full selection
  was not run: nothing here moves a fitted number. No lanes.
- **Gotchas.** `docs/skill/rietx/references/api.md` is 39 690 B against its
  39 700 B cap, and `tests/skill_caps.py` says the next raise is the split, the
  maintainer's call. The next public keyword or `RefinementResult` field fails
  there. A pair that gemmi writes on the tag's line passes 80 columns however
  short the text, so `numbers.text` owns that rule. A dataclass field after
  defaulted ones needs a default, so `ReflectionRow.phase_index` defaults to 0,
  and its one writer, `reflection_table`, always sets it. #756 § 6 names WP-1815
  for the torsion loop, and no WP file of that number exists here, so the
  geometry-loop rules (publ_flag, no `?` rows) have no owner to inherit them.
- **Next**, in order:
  1. #752's decision, how far a label is read without a type symbol, from the
     maintainer. It is the one item workable today.
  2. C-e, once 1918's I-c lands (or the maintainer lifts that order): the trio,
     the QPA phase table, a wavelength each phase block can reach (PLAT982/983),
     `structure_from_cif(block=)`, su and the current multiplicity tag on read.
  3. C-g last, with the VRF reasons Context lists.

- **2026-10-09** — created by 1319's session, from #756's C-d, C-e and C-g and
  1319's inherited reader entries (#752, and the two 1118 setting findings). No open
  WP owned them: 1911 owns writers for other programs, and this is the package's own
  format.
