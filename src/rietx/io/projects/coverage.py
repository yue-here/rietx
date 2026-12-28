"""What a project reader does with each construct of the format it reads.

**Why this exists.** A `.inp` states far more than a structure, this reader
imports a structure, and every construct in between has to go somewhere. Before
this table it went nowhere in particular: a keyword nobody had written a branch
for was invisible, so "the reader handles it" and "the reader has never seen it"
were the same observable, and each new file shape arrived as a defect rather
than as a row. Nine review rounds on WP-1118 each found one more of them, all of
the same shape — a construct dropped in silence — which is a property of the
reader's *structure*, not of the nine constructs.

So the stance is **declared per construct** and the default is never silence.
Four of them, and the distinction that matters is what a caller loses:

* :attr:`Stance.READ` — the reader builds it into the model. Nothing lost.
* :attr:`Stance.IGNORED` — the construct is about the *run*, not the model:
  where output goes, what gets appended to the ``.OUT``, what the GUI shows.
  Dropping it changes nothing about the structure that was built, so it is
  dropped in silence and this table is the argument for the silence.
* :attr:`Stance.REPORTED` — the construct is about the model and is **not**
  carried. This is a partial import: the structure built is right as far as it
  goes, and :attr:`Coverage.reported` says how far that is. Where the loss
  changes the numbers (:attr:`Feature.changes_numbers`),
  ``TOPAS_FEATURES_NOT_IMPORTED`` warns of it too.
* :attr:`Stance.REFUSED` — carrying the phase *without* the construct would
  misrepresent the file, so :func:`~rietx.io.projects.topas.to_structure`
  refuses by name. A rigid body generates the coordinates that the ``site``
  lines report, so importing those numbers as free atoms says the refinement
  moved eleven independent atoms when it moved one body's six degrees of
  freedom; ``occ_merge`` couples occupancies across sites; a stacking-fault
  phase does not diffract from the cell it states. In every case the *numbers*
  read back fine, which is what makes the silence dangerous rather than
  obvious.

**The mechanism for a feature this reader does not have yet**, which is the
point of the table rather than a side effect of it: support arrives by moving a
row from ``REPORTED``/``REFUSED`` to ``READ`` and teaching the reader the
keyword. Until someone does, the construct is *named* on the model of every
import that meets it. Nothing is silently dropped in the meantime and nothing has to be
guessed at review time, because :data:`PHASE_SCOPE` is the completeness oracle:
``tests/test_projects_topas.py`` asserts every keyword the format allows inside
a phase has exactly one stance, so a keyword added to the scope without a stance
fails, and a stance naming a keyword the scope does not contain fails too.

**Two tables, one per scope.** The reference's §5.1 tree bounds a phase
(``Tstr_details`` and the ``Tphase_*``/``Tcomm_*`` groups reachable under
``str``), and :data:`FEATURES` sorts every keyword inside that boundary.
:data:`FILE_FEATURES` sorts the keywords of the levels above it (WP-1911). A
dataset states what its phases do not: an intensity factor on every peak, an
excluded region, a weighting. Many phase keywords are legal at dataset level
too, so the reader looks for a :data:`FEATURES` row there as well. A word in
keyword position that neither table holds is on :attr:`Coverage._unread_words`.
The two constructs outside a phase that change what the text means are refused
at read time by :mod:`~rietx.io.projects.topas` itself, and for a different reason
— ``for``/``load``/``move_to`` move where a card attaches and the
``#``-directives change what text there is, so with either of them present the
text in hand is not the text TOPAS parsed. That refusal is about the *file*;
this table is about the *model*.

**A library macro is a construct too** (#649). A file often writes a peak
shape not as ``peak_type``/``lor_fwhm`` but as ``TCHZ_Peak_Type(…)``, a size
as ``CS_L(…)``, a displacement as ``Specimen_Displacement(…)`` — and the mask
that makes the keyword scan safe blanks every ``name(…)`` call, name included,
so a registry of keywords alone met none of them and the import said nothing.
A row therefore also lists the :attr:`Feature.macros` that state it, scanned by
the reader as *invocations* (``Name(``) anywhere in the active text, not only
inside a phase: the reference lists these macros under its instrument, 2θ and
intensity-correction and microstructure headings (§19.3.4-19.3.10, §17.9.5.2),
so wherever one is written it is about the model. The names and signatures
are the reference's section text; no macro body is reproduced.

Keyword names are the format's own identifiers, treated as specification facts
the way ``io/CLAUDE.md`` § Adding a format already treats a byte offset or a
tag name; every description here is this package's own. See ``ATTRIBUTION.md``.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

#: Which edition of the format this table was written against. A keyword from a
#: later one is not in :data:`PHASE_SCOPE`, and this reader would not report it
#: — so the version is stated rather than implied, and extending the table to a
#: new edition is a declared piece of work rather than a discovery.
SPEC = "TOPAS Academic Technical Reference, version 8 (2026-08-12), §5.1-5.2"


class Stance(str, Enum):
    """What this reader does with one construct. See the module docstring."""

    READ = "read"
    IGNORED = "ignored"
    REPORTED = "reported"
    REFUSED = "refused"


@dataclass(frozen=True)
class Feature:
    """One construct of the format, and this reader's declared stance on it.

    ``keywords`` are the format's own identifiers, and ``macros`` the library
    macros that state the same construct (see the module docstring). ``what``
    is one line in this package's words, written to be read *in a diagnostic
    message* — it says what the file states, not what TOPAS does with it.
    ``why`` is present only where the stance needs an argument: a ``REFUSED``
    row has to say what building without it would misrepresent, and a
    ``REPORTED`` one what the caller is losing.

    ``changes_numbers`` is stated on every ``REPORTED`` row and on no other:
    whether losing the construct changes the intensities computed from the
    structure or the structure the file refined, so that a fraction, a Biso, an
    occupancy or a coordinate read from the import is not the file's model.
    The peak shape, the widths and the peak positions are not, because rietx
    fits its own to the pattern, nor is the emission profile, whose wavelength
    the caller states.  Every TOPAS file states a peak shape, so a warning
    naming one would fire on every import (WP-2004).
    """

    name: str
    keywords: tuple[str, ...]
    stance: Stance
    what: str
    why: str = ""
    macros: tuple[str, ...] = ()
    changes_numbers: bool | None = None

    def __str__(self) -> str:
        return f"{self.name} ({', '.join(self.keywords + self.macros)})"


def _f(name, stance, what, *keywords, why="", macros=(), changes_numbers=None):
    return Feature(name, tuple(keywords), stance, what, why, tuple(macros),
                   changes_numbers)


#: The registry. One row per construct, ordered by stance so the table reads as
#: an argument rather than as an alphabetical list.
FEATURES: tuple[Feature, ...] = (
    # ------------------------------------------------------------------ read
    _f("phase", Stance.READ, "a crystalline phase",
       "str", "hkl_Is", "xo_Is", "d_Is", "dummy_str", "phase_name", "scale",
       "weight_percent"),
    _f("symmetry", Stance.READ, "the space group", "space_group"),
    _f("cell", Stance.READ, "the lattice parameters",
       "a", "b", "c", "al", "be", "ga", "min", "max"),
    _f("sites", Stance.READ, "the atom sites and their occupancies",
       "site", "occ", "beq", "x", "y", "z"),
    _f("anisotropic displacement", Stance.READ,
       "the anisotropic displacement tensor (to_structure(aniso=True))",
       "adps", "u11", "u22", "u33", "u12", "u13", "u23"),
    _f("parameter declarations", Stance.READ,
       "a named parameter an equation may reference, with its edits in file "
       "order", "prm", "local", "existing_prm"),
    _f("magnetic moments", Stance.READ,
       "the site magnetic moments and the Landé g "
       "(to_structure(magnetic_symmetry=...))",
       "mlx", "mly", "mlz", "mg"),
    _f("magnetic space group", Stance.READ,
       "the magnetic space group: a BNS or OG number is the group, and a "
       "`str` stating no `space_group` takes its nuclear group from it; a "
       "Shubnikov symbol is carried as metadata and the build refuses a "
       "moment-bearing phase by name until to_structure(magnetic_symmetry=...) "
       "supplies the operators",
       "mag_space_group"),

    # --------------------------------------------------------------- refused
    _f("rigid body", Stance.REFUSED,
       "a rigid body generating this phase's coordinates",
       "rigid", "z_matrix", "point_for_site", "rotate", "translate",
       "operate_on_points", "start_values_from_site", "in_cartesian",
       why="the `site` lines of a rigid-body phase report coordinates the body "
           "generated, so importing them as independent atoms states a "
           "refinement of one atom per site where the file refined one body's "
           "translations and rotations. The numbers are right and the model "
           "around them is not, which no later reading of the structure could "
           "recover"),
    _f("merged occupancies", Stance.REFUSED,
       "occupancies coupled across sites", "occ_merge", "occ_merge_radius",
       why="the coupling is what keeps a shared site's occupancies summing, and "
           "it does not survive into a Structure — the imported occupancies "
           "would be free to move apart, which is a composition the file never "
           "states"),
    _f("scaled occupancy", Stance.REFUSED,
       "an occupancy multiplier", "scale_occ",
       why="the site's occupancy in the file is the stated `occ` times this, so "
           "importing `occ` alone imports a number the file does not state"),
    _f("stacking faults", Stance.REFUSED,
       "a stacking-fault model",
       "generate_stack_sequences", "number_of_sequences",
       "number_of_stacks_per_sequence", "save_sequences",
       "save_sequences_as_strs", "match_transition_matrix_stats",
       "use_layer", "user_defined_starting_transition", "layers_tol",
       why="such a phase does not diffract from the cell it states — the "
           "pattern comes from the stacking sequence — so a Structure built "
           "from the cell and sites is a different specimen"),
    _f("magnetic-only phase", Stance.REFUSED,
       "a phase, or a site, contributing magnetic intensity only",
       "mag_only", "mag_only_for_mag_sites",
       why="such a phase has no nuclear structure factor at all — its "
           "intensity is |F_m|² alone — and rietx's magnetic model is a moment "
           "on a site of a nuclear phase sharing one scale (WP-1327), so there "
           "is no shape here for a phase whose nuclear half is declared "
           "absent. Importing the sites as an ordinary phase would add the "
           "nuclear intensity the file says is not there — and the idiom that "
           "uses it (a nuclear `str` beside a `mag_only_for_mag_sites` one "
           "restating the magnetic sites, as the Durham LaMnO3 tutorial does) "
           "would then count those sites' nuclear scattering twice, so the "
           "keyword is not droppable with a diagnostic either. One form is "
           "read, and the lift is made when the file is read, by the one "
           "predicate `to_structure`'s merge uses: a "
           "`\"<name> magnetic part\"` str of `mag_only` sites that carry a "
           "moment, merged into `<name>` only where its scale, cell, space "
           "group and sites equal the nuclear str's (`mag_only_for_mag_sites` "
           "and any other use stay refused)"),

    # -------------------------------------------------------------- reported
    _f("peak profile", Stance.REPORTED,
       "the peak shape and the instrument convolutions",
       "peak_type", "pv_lor", "pv_fwhm", "h1", "h2", "m1", "m2",
       "spv_h1", "spv_h2", "spv_l1", "spv_l2", "numerical_area",
       "axial_conv", "circles_conv", "exp_conv_const", "exp_limit",
       "ft_conv", "gauss_fwhm", "lor_fwhm", "one_on_x_conv", "hat",
       "num_hats", "stacked_hats_conv", "whole_hat", "half_hat",
       "hat_height", "user_defined_convolution", "push_peak",
       "bring_2nd_peak_to_top", "add_pop_1st_2nd_peak", "scale_top_peak",
       "set_top_peak_area", "filament_length", "sample_length",
       "receiving_slit_length", "primary_soller_angle",
       "secondary_soller_angle", "axial_n_beta",
       "lpsd_equitorial_divergence_degrees", "lpsd_equitorial_sample_length_mm",
       "modify_peak",
       "modify_peak_eqn", "modify_peak_apply_before_convolutions",
       "more_accurate_Voigt", "numerical_lor_gauss_conv",
       "numerical_lor_ymin_on_ymax", "pk_xo",
       "lpsd_th2_angular_range_degrees", "WPPM_ft_conv",
       changes_numbers=False,
       why="rietx's own profile is fitted from the pattern, and the two codes' "
           "convolution stacks do not correspond term for term. A "
           "`TCHZ_Peak_Type(…)` call is read by `topas.to_instrument`, "
           "which is not `to_structure`, so a structure import still reports it",
       # §19.3.5 (the phase peak types) and §19.3.4 (the instrument and its
       # convolutions).
       macros=("PV_Peak_Type", "PVII_Peak_Type", "TCHZ_Peak_Type",
               "Simple_Axial_Model", "Full_Axial_Model", "Finger_et_al",
               "Tube_Tails", "UVW", "Slit_Width", "SW", "Specimen_Tilt",
               "Sample_Thickness", "Divergence", "Variable_Divergence_Shape")),
    _f("size and strain broadening", Stance.REPORTED,
       "a crystallite-size or microstrain broadening",
       changes_numbers=False,
       why="rietx refines its own size and strain widths on the phase, added "
           "to the instrument's, and the file's are a term of a convolution "
           "stack the import does not carry, so the widths they explained are "
           "not reproduced",
       # §19.3.10's size and strain macros, with their documented short forms,
       # and §17.9.5.2's.
       macros=("CS_L", "CS_G", "CS", "Crystallite_Size", "Strain_L",
               "Strain_G", "Microstrain", "MS", "LVol_FWHM_CS_G_L",
               "e0_from_Strain")),
    _f("2θ corrections", Stance.REPORTED,
       "a zero-point or specimen-displacement correction", "th2_offset",
       changes_numbers=False,
       why="each moves every peak, and rietx refines its own zero and "
           "displacement against the pattern, so the file's correction is not "
           "carried and the positions it explained are not",
       # §19.3.7, with the documented short forms.
       macros=("Zero_Error", "ZE", "Specimen_Displacement", "SD")),
    _f("specimen corrections", Stance.REPORTED,
       "a specimen or geometry correction",
       "capillary_diameter_mm", "capillary_parallel_beam",
       "capillary_divergent_beam", "capillary_u_cm_inv",
       "brindley_spherical_r_cm", "aberration_range_change_allowed",
       changes_numbers=True,
       why="the correction's parameters are the author's model of the "
           "specimen, and they are not transferable term for term",
       # §19.3.8 (intensity corrections), §19.3.6's Brindley macro and
       # §19.3.10's thickness-dependent absorption; `Absorption` from §5.2.
       # The two cylindrical corrections are named beside their functions
       # `AB_Cyl_Corr`/`AL_Cyl_Corr` in version 9's Table 3-1 (WP-1530).
       # `AB` is the short form the version 4 manual § 9.2 lists.
       macros=("Absorption", "AB", "Absorption_With_Sample_Thickness_mm",
               "Absorption_With_Sample_Thickness_mm_Shape",
               "Absorption_With_Sample_Thickness_mm_Intensity",
               "Absorption_With_Sample_Thickness_mm_Shape_Intensity",
               "Surface_Roughness_Pitschke_et_al", "Surface_Roughness_Suortti",
               "Apply_Brindley_Spherical_R_PD", "Cylindrical_I_Correction",
               "Cylindrical_2Th_Correction")),
    _f("automatic divergence slit", Stance.REPORTED,
       "the factor sin θ of an automatic divergence slit",
       changes_numbers=True,
       why="rietx states it on the instrument, as "
           "geometry.divergence_slit = 'automatic', and a structure has none",
       # `Variable_Divergence` is the intensity factor and the peak shape in one
       # (docs/practice.md, An automatic divergence slit).
       macros=("Variable_Divergence", "Variable_Divergence_Intensity")),
    _f("preferred orientation", Stance.REPORTED,
       "a texture model", "normals_plot", "normals_plot_min_d",
       changes_numbers=True,
       why="this reader takes one March-Dollase direction written as its "
           "equation (topas_texture.read_march).  The Technical Reference does "
           "not say whether the PO macro's argument is that equation's r or "
           "1/r, and no TOPAS output has measured it.  rietx's model has no "
           "place for a second direction.  The Technical Reference cites Järvinen (1993) for its "
           "harmonics but states neither their normalisation nor their frame, "
           "and no TOPAS output has measured them.  A form not read is "
           "dropped, and the intensities it explained are not",
       # §19.3.8, with the documented short form.
       macros=("Preferred_Orientation", "PO", "PO_Two_Directions",
               "PO_Spherical_Harmonics")),
    _f("spherical-harmonics series", Stance.REPORTED,
       "a spherical-harmonics function of hkl", "spherical_harmonics_hkl",
       "sh_order", "sh_Cij_prm", "sh_alpha",
       changes_numbers=True,
       why="an equation uses its value, for a texture through scale_pks or "
           "for hkl-dependent broadening, and this reader translates neither "
           "use, so what that equation explained is dropped"),
    _f("restraints and penalties", Stance.REPORTED,
       "a restraint, penalty or interatomic interaction",
       "penalty", "phase_penalties", "only_penalties", "atomic_interaction",
       "ai_anti_bump", "ai_sites_1", "ai_sites_2", "ai_no_self_interation",
       "ai_closest_N", "ai_radius", "ai_exclude_eq_0", "ai_only_eq_0",
       "box_interaction", "grs_interaction", "no_self_interaction",
       "from_N", "to_N", "qi", "qj", "sites_flatten", "sites_flatten_tol",
       changes_numbers=True,
       why="a penalty is an equation over the file's own parameter names, which "
           "this reader does not translate; rietx states one as an "
           "ExpressionRestraint",
       # The bond-length penalty macros, §22.1.9 in version 9 (WP-1530).
       macros=("Anti_Bump", "AI_Anti_Bump", "Parabola_N", "Grs_Interaction",
               "Grs_No_Repulsion", "Grs_BornMayer", "Distance_Restrain",
               "Angle_Restrain", "Flatten", "Distance_Restrain_Keep_Within",
               "Distance_Restrain_Keep_Out", "Keep_Atom_Within_Box")),
    _f("Le Bail extraction", Stance.REPORTED,
       "peak intensities extracted from the pattern", "lebail",
       changes_numbers=True,
       why="TOPAS then takes each intensity from the pattern and none from the "
           "sites, so the file's fit says nothing about the sites it states"),
    _f("displacement limits", Stance.REPORTED,
       "a limit keeping the displacement tensors positive definite",
       "ADPs_Keep_PD", changes_numbers=False,
       why="a limit on the refinement; rietx reports such a tensor and holds "
           "none"),
    _f("background functions", Stance.REPORTED,
       "a background function beside the polynomial",
       changes_numbers=False,
       why="the function is part of the file's background, and the import "
           "carries no background",
       # The version 4 manual § 9.2, its background macros.
       macros=("One_on_X", "Bkg_Diffuse", "PV", "PV_Left_Right")),
    _f("internal standard", Stance.REPORTED,
       "an amorphous content found from an internal standard",
       "spiked_phase_measured_weight_percent", "corrected_weight_percent",
       changes_numbers=False,
       why="the fractions of the built phases sum to one, with no amorphous "
           "part"),
    _f("reflection controls", Stance.REPORTED,
       "a per-reflection control",
       "omit_hkls", "hkl_plane", "hkl_Re_Im", "str_hkl_angle",
       "i_on_error_ratio_tolerance", "num_highest_I_values_to_keep",
       "default_I_attributes", "siv_s1_s2",
       changes_numbers=True,
       why="these select or weight individual reflections, which changes what "
           "the refinement fitted"),
    _f("scattering factors", Stance.REPORTED,
       "a scattering-factor override",
       "f0_f1_f11_atom", "no_f11", "normalize_FCs", "Flack",
       "d_spacing_to_energy_in_eV_for_f1_f11",
       changes_numbers=True,
       why="rietx resolves f0 and the anomalous terms from its own tables, so "
           "an override in the file does not reach the built model"),
    _f("site multiplicity", Stance.REPORTED,
       "an explicit site multiplicity or position count",
       "num_posns", "rand_xyz", "inter", "min_r", "max_r",
       "co", "track",
       changes_numbers=False,
       why="rietx takes multiplicity from the space group and the site's own "
           "Wyckoff position, so a stated count is not read. TOPAS updates "
           "`num_posns` itself when a run ends, so a refined file holds one"),
    _f("displacement scale", Stance.REPORTED,
       "a scale on a site's displacement parameters", "adps_scale",
       changes_numbers=True,
       why="the reader takes the site's displacement as written, without the "
           "factor"),
    _f("phase scaling", Stance.REPORTED,
       "a scale modifier or a conditional phase",
       "scale_pks", "scale_phase_X", "auto_scale", "remove_phase",
       "amorphous_phase", "degree_of_crystallinity", "del_approx",
       changes_numbers=True,
       why="each changes what the phase contributes to the pattern, so the "
           "imported scale is the file's number without the modifier that "
           "acted on it"),
    _f("emission profile", Stance.REPORTED,
       "an emission profile this reader does not read",
       changes_numbers=False,
       why="`emission_macro`, `anode` and `emission_lines` are read from the "
           "`CuKa5`-style macros and from `la`/`lo` lines, so a profile stated "
           "through this macro leaves all three empty and the wavelength has to "
           "come from the caller",
       # §22.1.3 in version 9, less the ones the reader reads (an element, `Ka`
       # and a digit, `topas._EMISSION_MACRO`) (WP-1530).
       macros=("CuK1sharp", "CuKa2_analyt", "CuKa4_Holzer", "CuKa5_Berger",
               "CoKa7_Holzer", "CrKa7_Holzer", "FeKa7_Holzer", "MnKa7_Holzer",
               "NiKa5_Holzer", "CuKb4_Holzer", "CoKb6_Holzer", "CrKb5_Holzer",
               "FeKb4_Holzer", "MnKb5_Holzer", "NiKb4_Holzer")),
    _f("cell mass, volume and weight percent", Stance.REPORTED,
       "a phase's cell mass, cell volume and weight percent stated through MVW",
       changes_numbers=False,
       why="this reader reads `weight_percent` as a keyword only, so a weight "
           "percent stated as the macro's third argument does not reach the "
           "phase's `weight_percent`",
       # §22.1.6 in version 9 (WP-1530).
       macros=("MVW",)),

    # --------------------------------------------------------------- ignored
    _f("structure output", Stance.IGNORED,
       "where the run writes its results and what it reports",
       "append_cartesian", "append_fractional", "append_bond_lengths",
       "in_str_format", "consider_lattice_parameters", "p1_fractional_to_file",
       "out", "out_record", "phase_out", "phase_out_X", "atom_out",
       # `mag_atom_out` is `atom_out`'s magnetic twin and belongs beside it:
       # it appends the site moments to the `.OUT`, so it says where output
       # goes and nothing about the model.  WP-1328's task list puts it in the
       # *read* group; there is nothing in it to read — a stance of READ would
       # claim the reader builds something from a directive that carries no
       # value — so it is IGNORED here and the deviation is in the report.
       "mag_atom_out",
       "xdd_out", "report_on_str", "report_on", "view_structure",
       "fourier_map", "sites_distance", "sites_angle", "sites_geometry"),
    _f("figures of merit", Stance.IGNORED,
       "the converged figures of merit of a fit this package has not run",
       "r_bragg"),
    _f("performance controls", Stance.IGNORED,
       "how the run spends its memory and time", "peak_buffer_step"),
    _f("computed phase figures", Stance.IGNORED,
       "a figure TOPAS computes from the phase it writes it in",
       "cell_mass", "cell_volume", "volume", "phase_MAC"),
    _f("parameter run controls", Stance.IGNORED,
       "how the run moves or stops a parameter between its cycles",
       "del", "update", "stop_when", "val_on_continue"),
    _f("structure search", Stance.IGNORED,
       "a search the run makes; the sites hold what it had found when the file "
       "was written",
       "swap_sites", "try_site_patterns", "num_patterns_at_a_time",
       "break_if_been_there", "been_there_buffer", "been_there_clear_buffer",
       "cloud", "cloud_population", "cloud_save", "cloud_load_xyzs",
       "cloud_load_xyzs_omit_rwps", "cloud_save_xyzs",
       "cloud_formation_omit_rwps", "cloud_extract_and_save_xyzs",
       "cloud_number_to_extract", "cloud_atomic_separation",
       "cloud_try_accept", "cloud_gauss_fwhm"),
    _f("phase output", Stance.IGNORED,
       "what the run writes about a phase or draws from it",
       "accumulate_phases_and_save_to_file", "accumulate_phases_when",
       "fourier_map_formula", "extend_calculated_sphere_to",
       "min_grid_spacing", "correct_for_atomic_scattering_factors",
       "f_atom_type", "f_atom_quantity", "site_to_restrain"),
    _f("words of a named construct", Stance.IGNORED,
       "a word that only qualifies a keyword with its own row, or one inside a "
       "phase block `to_structure` names as not built",
       "in_FC", "ux", "uy", "uz", "ua", "ub", "uc", "qx", "qy", "qz",
       "qa", "qb", "qc", "tx", "ty", "tz", "ta", "tb", "tc",
       "hkl_m_d_th2", "I", "I_parameter_names_have_hkl", "lp_search",
       "hkl_Is_from_hkl4", "xo", "d"),
)

#: The keywords a file states outside its phases, sorted as :data:`FEATURES`
#: is.  Transcribed from :data:`FILE_SPEC`, with the later editions' keywords
#: this package already cites.  A keyword of both scopes has its row above.
FILE_SPEC = ("the TOPAS manual on the Durham wiki (topas.awh.durham.ac.uk, "
             "manual_part_2, read 2026-12-26), § 8.1: Ttop_xdd, Tglobal, Txdd, "
             "Txdd_scr, Txdd_comm_1, Tcomm_2 and Tout_record")

FILE_FEATURES: tuple[Feature, ...] = (
    # ------------------------------------------------------------------ read
    _f("pattern file", Stance.READ, "the pattern the phases were fitted to",
       "xdd", "xdd_scr", "xdd_sum"),
    _f("emission lines", Stance.READ, "the lines of the source",
       "lam", "la", "lo", "lo_ref"),
    _f("background polynomial", Stance.READ, "the background polynomial", "bkg"),
    _f("neutron data", Stance.READ, "neutron scattering lengths", "neutron_data"),
    _f("fitted range", Stance.READ, "the fitted range", "start_X", "finish_X"),
    _f("secondary radius", Stance.READ, "the secondary radius", "Rs"),
    _f("runs", Stance.READ, "how often the file is run", "num_runs"),
    _f("fit figures", Stance.READ, "the figures of the run", "r_wp", "gof"),

    # -------------------------------------------------------------- reported
    _f("pair distribution function", Stance.REPORTED,
       "a pair distribution function in place of a diffraction pattern",
       "pdf_data", changes_numbers=True,
       why="rietx computes a diffraction pattern, so the scale and the widths "
           "of such a fit mean something else here"),
    _f("excluded regions", Stance.REPORTED, "excluded regions",
       "exclude", "Exclude", changes_numbers=False,
       why="the import carries no pattern, so a fit of the whole pattern takes "
           "in what the file left out"),
    _f("scan of the data file", Stance.REPORTED,
       "which scan of the data file was fitted", "range", changes_numbers=False,
       why="read_pattern takes the scan from its caller"),
    _f("treatment of the data", Stance.REPORTED,
       "a treatment of the measured points before the fit",
       "smooth", "rebin_with_dx_of", "yobs_eqn", "yobs_to_xo_posn_yobs",
       changes_numbers=False,
       why="the points TOPAS fitted are then not the ones in the data file"),
    _f("weighting", Stance.REPORTED, "a weighting of the points",
       "weighting", "recal_weighting_on_iter", changes_numbers=False,
       why="rietx takes its weights from the pattern's own esds"),
    _f("fitted function", Stance.REPORTED,
       "a function added to the calculated pattern", "fit_obj",
       changes_numbers=False,
       why="it is background or a peak of no phase, and the import carries "
           "neither"),
    _f("amorphous content", Stance.REPORTED, "an amorphous content",
       "weight_percent_amorphous", changes_numbers=False,
       why="the fractions of the built phases sum to one, with no amorphous "
           "part"),
    _f("anomalous terms of a tube", Stance.REPORTED,
       "anomalous terms from the laboratory-tube table",
       "use_tube_dispersion_coefficients", changes_numbers=False,
       why="rietx resolves f′ and f″ from its own table"),
    _f("merging of single-crystal data", Stance.REPORTED,
       "how the single-crystal reflections were merged",
       "dont_merge_equivalent_reflections", "dont_merge_Friedel_pairs",
       "ignore_differences_in_Friedel_pairs", changes_numbers=False,
       why="rietx fits a powder pattern"),

    # --------------------------------------------------------------- ignored
    _f("widths of the emission lines", Stance.IGNORED,
       "widths of the emission lines", "lh", "lg",
       why="an EmissionLine holds a wavelength and a weight, so peaks calculated "
           "here are narrower by this natural width"),
    _f("fixed-width emission profile", Stance.IGNORED,
       "an emission profile that does not widen with angle",
       "no_th_dependence", "No_Th_Dependence",
       why="a rietx line sits at its own Bragg angle, and TOPAS 6 draws one here "
           "`lo` degrees from the peak (issue #1650)"),
    _f("Lorentz factor", Stance.IGNORED,
       "a Lorentz factor with no polarisation", "Lorentz_Factor",
       why="rietx applies its own, with the polarisation the source states"),
    _f("primary radius", Stance.IGNORED, "a primary radius", "Rp",
       why="rietx's axial divergence is stated over the secondary radius"),
    _f("weight of the penalties", Stance.IGNORED, "a weight on the penalties",
       "pen_weight", "penalties_weighting_K1",
       why="it scales the restraints, and each of those is named"),
    _f("data-file format", Stance.IGNORED,
       "the layout of the data file, which read_pattern finds for itself",
       "xye_format", "xy_format", "gsas_format", "fullprof_format"),
    _f("calculation grid", Stance.IGNORED,
       "how finely and how far the run computes a peak",
       "x_calculation_step", "convolution_step", "ymin_on_ymax", "extra_X",
       "extra_X_left", "extra_X_right", "min_X", "max_X", "calculate_Lam"),
    _f("angle of the polarisation factor", Stance.IGNORED,
       "a wavelength for the angle of the Lorentz-polarisation factor", "Lam",
       why="rietx takes the factor at each line's own Bragg angle. TOPAS 6 takes "
           "it at this wavelength's, and draws the lines where they were "
           "(issue #1650)"),
    _f("run figures", Stance.IGNORED,
       "a figure of the run that wrote the file",
       "r_p", "r_exp", "r_p_dash", "r_wp_dash", "r_exp_dash",
       "weighted_Durbin_Watson", "crystalline_area", "amorphous_area",
       "mixture_MAC", "mixture_density_g_on_cm3"),
    _f("minimisation", Stance.IGNORED,
       "how the run searches for its minimum and when it stops",
       "iters", "do_errors", "chi2_convergence_criteria",
       "continue_after_convergence", "bootstrap_errors",
       "fraction_of_yobs_to_resample", "determine_values_from_samples",
       "resample_from_current_ycalc", "line_min", "use_extrapolation",
       "no_normal_equations", "use_LU", "marquardt_constant", "approximate_A",
       "A_matrix_memory_allowed_in_Mbytes", "A_matrix_elements_tollerance",
       "percent_zeros_before_sparse_A", "quick_refine", "quick_refine_remove",
       "randomize_on_errors", "randomise_file_out_normal",
       "randomize_file_out_normal", "seed", "temperature",
       "Temperature_Regime", "do_processes",
       "move_to_the_next_temperature_regardless_of_the_change_in_rwp",
       "save_values_as_best_after_randomization", "use_best_values",
       "num_cycles"),
    _f("run output", Stance.IGNORED,
       "what the run writes, and where",
       "A_matrix", "C_matrix", "A_matrix_normalized", "C_matrix_normalized",
       "A_matrix_report_on", "A_matrix_prm_filter", "out_A_matrix",
       "file_name_for_best_solutions", "no_LIMIT_warnings", "out_rwp",
       "out_prm_vals_per_iteration", "out_prm_vals_on_convergence",
       "out_prm_vals_filter", "process_times", "conserve_memory", "verbose",
       "append", "out_eqn", "out_fmt", "out_fmt_err", "yobs_out", "ycalc_out",
       "diff_out", "suspend_writing_to_log_file", "system_before_save_OUT",
       "system_after_save_OUT"),
    _f("input shorthand", Stance.IGNORED,
       "how the text is entered; the reader expands it or refuses the file",
       "load", "for", "move_to"),
)

#: Keyword families the reader sorts by their first letters: ``gui_`` keeps
#: what the program's windows show, and ``pdf_`` qualifies ``pdf_data``.
FILE_PREFIXES: dict[str, Stance] = {"gui_": Stance.IGNORED,
                                    "pdf_": Stance.IGNORED}

#: A macro the file defines and calls.  Its body is not expanded, so what the
#: body states of the model is not read.  It is in neither table, because the
#: names are the file's.
OWN_MACRO = Feature(
    "macro of the file's own", (), Stance.REPORTED,
    "a macro of the file's own whose body states part of the model",
    "the reader does not expand a macro body", (), True)

_BY_KEYWORD: dict[str, Feature] = {
    kw: feat for feat in FEATURES for kw in feat.keywords}

_BY_FILE_KEYWORD: dict[str, Feature] = {
    kw: feat for feat in FILE_FEATURES for kw in feat.keywords}

#: The library macros the registry names, each to its row. Not part of
#: :data:`PHASE_SCOPE`: a macro is not a keyword of the §5.1 tree, and the
#: reader scans for it on a different view of the text (an invocation, where
#: the keyword mask blanks every call) and over the whole file.
_BY_MACRO: dict[str, Feature] = {
    m: feat for feat in FEATURES for m in feat.macros}

#: Every macro name the registry gives a stance.
MACROS: frozenset[str] = frozenset(_BY_MACRO)

#: The edition the two lists below were transcribed from (WP-1530). It is
#: newer than :data:`SPEC`, whose section numbers are version 8's: the
#: standard macros are §22.1 here and were §19.3 there.
INDEX_SPEC = ("TOPAS Academic Technical Reference, version 9 "
              "(topas-academic.com/technical_reference, read 2026-11-02), "
              "Table 3-1 and §22.1")

#: The equation functions of Table 3-1, which states them case-sensitive. A
#: call to one computes a value inside an equation, so it is never an unread
#: call: what the equation states is the keyword's, and the keyword has a
#: stance of its own.
EQUATION_FUNCTIONS: frozenset[str] = frozenset({
    "And", "Or", "ArcCos", "ArcSin", "ArcTan", "ArcTan2", "Cos", "Cosh",
    "Erf_Approx", "Erfc_Approx", "Exp", "Gamma_Approx", "Gamma_Ln_Approx",
    "Gamma_P", "Gamma_Q", "Ln", "Sin", "Sinh", "Sqrt", "Tan", "Tanh", "For",
    "Get", "If", "Sum", "Abs", "Concat", "Error", "Load_Eval", "Max", "Min",
    "Mod", "Obj_There", "Prm_There", "Rand", "Rand_Normal", "Round", "To_Prm",
    "To_String", "Sign", "AB_Cyl_Corr", "AL_Cyl_Corr", "Bkg_at", "Constant",
    "Ln_Normal_x_at_CD", "PV_Lor_from_GL", "Sites_Geometry_Distance",
    "Sites_Geometry_Angle", "Sites_Geometry_Dihedral_Angle", "Value_at_X",
    "Voigt_FWHM_GL", "Voigt_Integral_Breadth_GL", "Ycalc_at", "Yobs_Avg",
    "Yobs_at", "Yobs_dx_at", "Yobs_Min"})

#: Every standard macro §22.1 lists with an argument list, so that a file can
#: call it. The completeness oracle for :attr:`Coverage.unread_calls`: a test
#: holds that each one has a disposition — a row here, a read in
#: :mod:`~rietx.io.projects.topas`, or :data:`MODEL_FREE_MACROS` — so a
#: library macro is never reported as "called and not read". The macros listed
#: without arguments (``No_Th_Dependence``, ``Lorentz_Factor``,
#: ``ADPs_Keep_PD``, ``Temperature_Regime``, ``Exclude``) cannot be a call and
#: are not here. ``Out_*`` and ``Create_*`` (§22.1.10) are matched by prefix in
#: the reader. A macro the reference does not list (``Rp_Peak``) is still
#: reported as unread: nothing here says what it states.
STANDARD_MACROS: frozenset[str] = frozenset({
    # §22.1.1, the xdd macros
    "RAW", "DAT", "XDD", "XY", "XYE", "SCR", "SHELX_HKL4",
    # §22.1.2
    "Cubic", "Tetragonal", "Hexagonal", "Rhombohedral",
    # §22.1.3
    "CuKa1", "CuK1sharp", "CuKa2_analyt", "CuKa2", "CuKa4_Holzer", "CuKa5",
    "CuKa5_Berger", "CoKa3", "CoKa7_Holzer", "CrKa7_Holzer", "FeKa7_Holzer",
    "MnKa7_Holzer", "NiKa5_Holzer", "MoKa2", "CuKb4_Holzer", "CoKb6_Holzer",
    "CrKb5_Holzer", "FeKb4_Holzer", "MnKb5_Holzer", "NiKb4_Holzer",
    # §22.1.4
    "Radius", "Specimen_Tilt", "Slit_Width", "SW", "Sample_Thickness",
    "Divergence", "Variable_Divergence", "Variable_Divergence_Shape",
    "Simple_Axial_Model", "Full_Axial_Model", "Finger_et_al", "Tube_Tails",
    "UVW",
    # §22.1.5-22.1.8
    "PV_Peak_Type", "TCHZ_Peak_Type", "PVII_Peak_Type",
    "Apply_Brindley_Spherical_R_PD", "MVW", "Zero_Error", "ZE",
    "Specimen_Displacement", "SD", "LP_Factor",
    "Surface_Roughness_Pitschke_et_al", "Surface_Roughness_Suortti",
    "Preferred_Orientation", "PO", "PO_Two_Directions",
    "PO_Spherical_Harmonics",
    # §22.1.9
    "Anti_Bump", "AI_Anti_Bump", "Parabola_N", "Grs_Interaction",
    "Grs_No_Repulsion", "Grs_BornMayer", "Distance_Restrain", "Angle_Restrain",
    "Flatten", "Distance_Restrain_Keep_Within", "Distance_Restrain_Keep_Out",
    "Keep_Atom_Within_Box",
    # §22.1.10, less the Out_*/Create_* reporting macros
    "Absorption_With_Sample_Thickness_mm_Shape_Intensity", "CS_L",
    "Crystallite_Size", "CS", "CS_G", "Strain_L", "Microstrain", "MS",
    "Strain_G", "LVol_FWHM_CS_G_L",
    # §22.1.11
    "TOF_XYE", "TOF_GSAS", "TOF_LAM", "TOF_x_axis_calibration",
    "TOF_Exponential", "TOF_CS_L", "TOF_CS_G", "TOF_PV",
    # §22.1.12
    "STR", "Decompose", "Mixture_LAC_1_on_cm", "Phase_Density_g_on_cm3",
    "Phase_LAC_1_on_cm", "Gauss", "Lorentzian"})

#: The standard macros that state nothing about the model, so a call to one
#: owes the caller no word: the three absorption and density macros of §22.1.12
#: define a quantity the run reports, ``Gauss``/``Lorentzian`` are functions an
#: equation evaluates, and ``Decompose`` selects which data points the run fits,
#: a choice of the run. Drawn from
#: :data:`STANDARD_MACROS` only, which a test holds.
MODEL_FREE_MACROS: frozenset[str] = frozenset({
    "Decompose", "Mixture_LAC_1_on_cm", "Phase_Density_g_on_cm3",
    "Phase_LAC_1_on_cm", "Gauss", "Lorentzian"})

#: Every keyword the format allows inside a phase, from the reference's §5.1
#: tree (``Tstr_details`` plus the ``Tphase_*``/``Tcomm_*`` groups reachable
#: under ``str``, and the ``site``/``occ`` children one level down). This is the
#: **completeness oracle**, not a convenience: a meta-test partitions it against
#: :data:`FEATURES` both ways, so a keyword here without a stance fails and a
#: stance naming a keyword absent here fails. Adding a keyword to this set is
#: therefore how a new construct is declared, and the test says what it costs.
PHASE_SCOPE: frozenset[str] = frozenset(_BY_KEYWORD)


#: The keywords worth scanning a phase for: the ones whose stance produces an
#: outcome. A ``READ`` keyword is already read and an ``IGNORED`` one is
#: declared irrelevant, so finding either changes nothing — and several of them
#: are one or two characters (``a``, ``x``, ``min``), where a token scan is all
#: cost and no answer. The registry still carries them, because the
#: completeness oracle is the whole scope and not the interesting part of it.
SCANNED: frozenset[str] = frozenset(
    kw for kw, f in _BY_KEYWORD.items()
    if f.stance in (Stance.REPORTED, Stance.REFUSED))


#: The same for :data:`FILE_FEATURES`.
FILE_SCANNED: frozenset[str] = frozenset(
    kw for kw, f in _BY_FILE_KEYWORD.items() if f.stance is Stance.REPORTED)


#: The **file-level** constructs: the macro and pre-processor forms that decide
#: what text there is, outside the phase scope :data:`FEATURES` partitions.
#: Declared here so the reach is a table too (WP-1433), with one difference
#: from the phase rows: a ``REFUSED`` row here refuses at **read**
#: (:func:`~rietx.io.projects.topas.read_topas_inp` raises naming it), since
#: with it present the text in hand is not the text TOPAS parsed — there is no
#: model to build without it. Written against :data:`PREPROCESSOR_SPEC`.
PREPROCESSOR_SPEC = ("TOPAS Academic Technical Reference, version 8 "
                     "(2026-08-12), §19.1.2 and §19.3.12")

PREPROCESSOR: tuple[Feature, ...] = (
    _f("STR macro", Stance.READ,
       "a phase opened by `STR(sg)` or `STR(sg, name)`, read as a `str` "
       "stating that space group (and that phase_name)", "STR",
       why="§19.3.12 says what `STR(sg)` does, so the reader writes the `str` "
           "it opens; the body is a macro library's and is not reproduced"),
    _f("name conditionals", Stance.READ,
       "text selected by whether a name was `#define`d",
       "#define", "#ifdef", "#ifndef", "#else", "#endif"),
    _f("hash conditionals", Stance.READ,
       "text selected by a condition over `#prm` hash parameters: numbers, "
       "+ - * / and `^` (left-binding, as Table 3-1 states it), the "
       "comparisons and `And`; `#out` inside a condition; "
       "`Run_Number` as the first run's 0, reported as TOPAS_FIRST_RUN_READ "
       "where `num_runs` states more",
       "#prm", "#if", "#elseif", "#out", "Run_Number",
       why="`#out` outside a condition is left in the text, so a value read "
           "through one refuses as stated-but-unreadable"),
    _f("undecidable hash condition", Stance.REFUSED,
       "a condition reaching `Rand`, a string, a function other than `And`, "
       "a character that is no operator here (`%`, a lone `=`), or a `^` "
       "Table 3-1 does not order (`-x^y`, `x*y^z`)",
       "Rand", "Mod", "%",
       why="§19.1.2's own `#prm ran = Constant(Rand(0,1)); #if ran < 0.5;` has "
           "no answer a reader can give, and neither does a function this "
           "reader does not evaluate"),
    _f("STR template or own STR", Stance.REFUSED,
       "`STR(######, ...)`, a template slot no script has filled, or a file "
       "defining its own `macro STR`, whose body is what TOPAS would expand",
       "STR(######", "macro STR",
       why="the first is not a space group; the second is a body this reader "
           "does not expand"),
    _f("negated name test", Stance.REFUSED,
       "`#ifdef !name`, which the reference does not describe", "#ifdef !",
       why="read as a negation the branch is live, as a name it is dead"),
    _f("text from elsewhere", Stance.REFUSED,
       "text pulled in from another file",
       "#include", "#ingest", "#external_INP"),
    _f("un-definition", Stance.REFUSED,
       "a directive un-defining names already collected",
       "#undef", "#delete_macros"),
    _f("macro-expansion directives", Stance.REFUSED,
       "a `#m_*` directive outside any macro body", "#m_if", "#m_ifarg"),
)


def stance(keyword: str) -> Stance | None:
    """This reader's declared stance on ``keyword`` (or a macro name), or
    ``None`` if the table does not cover it."""
    feat = feature(keyword)
    return feat.stance if feat else None


def feature(keyword: str) -> Feature | None:
    """The :class:`Feature` ``keyword`` (or a macro name) belongs to, or
    ``None``."""
    return (_BY_KEYWORD.get(keyword) or _BY_MACRO.get(keyword)
            or _BY_FILE_KEYWORD.get(keyword))


def sorted_word(word: str) -> bool:
    """Whether a word in keyword position has a stance here."""
    return feature(word) is not None or word.startswith(tuple(FILE_PREFIXES))


@dataclass(frozen=True)
class Hit:
    """One feature a file states, and the keywords it stated it with.

    The keywords (and macro names) are the ones actually **found**, not the
    feature's whole list: a message naming every convolution keyword TOPAS
    has, when the file wrote two of them, is a message a reader stops reading.
    """

    feature: Feature
    keywords: tuple[str, ...]
    #: Which phases stated it, by name, so a multi-phase file says *where*.
    phases: tuple[str, ...] = ()

    def __str__(self) -> str:
        where = f" [{', '.join(self.phases)}]" if self.phases else ""
        return f"{self.feature.name} ({', '.join(self.keywords)}){where}"


@dataclass(frozen=True)
class Coverage:
    """What one import met, and what it did with it.

    Carried on :class:`~rietx.io.projects.topas.TopasModel` so that "this import
    is partial" is a **fact on the answer** rather than only a message on a
    channel a caller may not have passed — the same reason
    ``skipped_blocks`` is on the model whether or not a ``diagnostics`` list was
    given. A caller that wants the whole story reads ``reported``/``refused``;
    one that wants a yes/no reads :attr:`partial`.
    """

    #: Features the file states that this import does not carry, in registry
    #: order. A partial import, named.
    reported: tuple[Hit, ...] = ()
    #: Features whose absence would misrepresent the file.
    #: :func:`~rietx.io.projects.topas.read_topas_inp` records them and does not
    #: raise — the model is still an honest account of the text, and reading it
    #: is how a caller finds out what the file states.
    #: :func:`~rietx.io.projects.topas.to_structure` is what refuses.
    refused: tuple[Hit, ...] = ()
    #: Names the file **calls** as ``name(…)`` that it does not define, that
    #: carry no row here and that the reader does not read (WP-1530, #651).
    #: A user's own include and a misspelt macro look the same from outside,
    #: which is why the wording is "called and not read" and nothing stronger.
    unread_calls: tuple[str, ...] = ()
    #: Words that open a line or follow a ``;``, that no table here holds and
    #: that name no parameter or macro of the file (WP-1911): a keyword of a
    #: later edition, or a misspelt one.  A word later in its line is not
    #: covered, since telling a keyword from a parameter name there needs the
    #: grammar.
    _unread_words: tuple[str, ...] = ()

    @property
    def partial(self) -> bool:
        """True where the file states something about the model this import does
        not carry."""
        return bool(self.reported or self.refused or self.unread_calls
                    or self._unread_words)

    def summary(self) -> str:
        """One line naming what was not imported, for a diagnostic message."""
        return self.summary_of(self.reported + self.refused)

    @staticmethod
    def summary_of(hits) -> str:
        """The same line for one stance's hits, so the two arms of a report read
        the same way without either restating the other's."""
        return "; ".join(str(h) for h in hits)


def classify(found: dict[str, set[str]],
             unread_calls: tuple[str, ...] = (), *,
             own_macros: tuple[str, ...] = (),
             unread_words: tuple[str, ...] = ()) -> Coverage:
    """Sort keywords into stances. ``found`` maps a keyword or a macro name to
    the phase names that stated it, ``""`` for one stated outside any phase.
    ``own_macros`` are the file's macros :data:`OWN_MACRO` is about.

    The token scan itself belongs to the reader, which owns the mask that makes
    one safe (a ``site`` inside a quoted path is not a keyword). This function
    only decides what the stances mean, so it stays testable without a file.
    """
    reported: list[Hit] = []
    refused: list[Hit] = []
    for feat in FEATURES + FILE_FEATURES + (OWN_MACRO,):
        names = own_macros if feat is OWN_MACRO else feat.keywords + feat.macros
        hits = sorted(kw for kw in names if kw in found)
        if not hits:
            continue
        phases = sorted({p for kw in hits for p in found[kw] if p})
        bucket = (reported if feat.stance is Stance.REPORTED
                  else refused if feat.stance is Stance.REFUSED else None)
        if bucket is not None:
            bucket.append(Hit(feat, tuple(hits), tuple(phases)))
    return Coverage(tuple(reported), tuple(refused), tuple(unread_calls),
                    tuple(unread_words))
