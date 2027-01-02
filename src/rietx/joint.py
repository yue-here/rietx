"""Joint refinement (WP-0308).

Refine one shared :class:`~rietx.schemas.structure.Structure` against several
patterns at once — different wavelengths, geometries or temperatures — each with
its own :class:`~rietx.schemas.instrument.Instrument`.  The patterns are
stacked into one residual (Von Dreele, 1997, J. Appl. Cryst. 30, 517): shared
structural parameters (cell, coordinates, occupancies, ADPs …) draw information
from every pattern, while each pattern keeps its own scale, preferred
orientation, background, zero and resolution.  See :mod:`rietx.params.multi`
for the parameter-sharing map and
:func:`rietx.optimize.least_squares.run_multi_least_squares` for the stacked
solve.

**Time-of-flight banks included (T-5).**  A time-of-flight experiment is
several detector banks of one sample, each with its own calibration, angle,
resolution and channel width, and one structure, so a pattern here is a
(pattern, instrument) pair compiled through :func:`rietx.refine._compile_for`,
the single fit's routing point, and a list may mix banks with constant-wavelength
scans.  Per bank: scale, background, calibration, ``ProfileTOF``; shared: the
structure, extinction and the sample widths, a size converted between a bank's
Å⁻¹ and a scan's degrees (``params.multi.size_unit``).  A bank DIFC is free
only where something holds the d scale: another bank's held DIFC (at most
N − 1 free beside a free cell), a phase with a held cell seen in that bank,
or a scan (``params.multi.check_calibration_freedom``), and
:mod:`rietx.report.tof_banks` says which bank determined which number and
whether the banks agree.

Rietveld and Pawley modes (WP-2104).  A Pawley joint fit keeps one intensity
block per pattern, each pattern's own, and couples the patterns only through
what they share: a cell, an instrument parameter, a parametric equation's
coefficients.  With nothing shared it would be N single Pawley fits, and it is
refused saying so.  Le Bail is not built here: its alternation partitions
between solves, and the joint solve has no seam for it yet.
A bank refuses Pawley at its own compile (``compile_tof_model``), naming
the pattern.
"""

from __future__ import annotations

import copy
import dataclasses
import fnmatch
import functools
import math
import re
import warnings
from collections.abc import Iterable, Sequence
from contextlib import contextmanager

import numpy as np

from . import runs
from ._atom_paths import SEGMENT
from ._nearmiss import check_choice, refuse_retired
from .backend.api import backend_dtype_note
from .crystallography.standards import (
    restate_own_width,
    standard_width_diagnostics,
    with_own_width,
)
from .crystallography.twins import (
    as_stated_bodies,
    carry_constraints,
    follow_the_cell,
    keep_body_sites,
    keep_landed_tensors,
    merge_site_twins,
    numbering_moves,
)
from .history.events import _attach_progress, as_event_stream
from .history.store import fingerprint
from .model.forward import (
    PHASE_SUPPORT_SIGMA,
    apertures_to_lift,
    axial_lift_start,
    axial_start_scale,
    orbit_split_of,
    recorded_window_tol,
    share_windows,
    window_loss,
)
from .model.microstructure import (
    floored_paths,
    microstructure_table,
    undetermined_paths,
)
from .model.origin import check_joint_origin_sharing, check_origin_ties
from .model.restraints import summarise_restraints
from .optimize.blocked import BlockJacobian
from .optimize.cancel import RefinementCancelled
from .optimize.identifiability import soft_modes, top_correlations
from .optimize.least_squares import (
    DEFAULT_SOLVER,
    SOLVERS,
    _joint_aux_counts,
    _joint_aux_paths,
    _joint_restraint_shared,
    _main_line_wavelength,
    _multi_closures,
    _refuse_joint_preview,
    covariance_estimates,
    rechart_outcome,
    run_multi_least_squares,
    stationary_columns,
    strain_cone_outside,
)
from .optimize.lm import ProfileStop
from .optimize.statistics import (
    background_absorption,
    compute_statistics,
    extra_peak_absorption,
    roughness_absorption,
)
from .params.multi import (
    SIZE_LAMBDA_POWER,
    EquationPreview,
    MultiParameterTable,
    SharingMap,
    _display_unit,
    _main_wavelength,
    _unscoped,
    row_shared,
    size_value_scales,
)
from .params.parametric import (
    FORM_TEST_LEVEL,
    coefficient_rows,
    expression_covariance,
    form_tests,
    parametric_equation,
)
from .params.vector import (
    OR_FIX_WAVELENGTH,
    _is_wavelength,
    clear_fixed_site_flags,
    is_variable_path,
)
from .refine import (
    _DISPLACEMENT_PATH,
    _JUDGE_GROUPS,
    _PHASE_PREFIX,
    _VERSION,
    INSTRUMENT_Y,
    SCALE_B_SEPARATION_FLOOR,
    SCALE_B_STEP,
    CellReset,
    Refinement,
    _absorb_second_codes,
    _absorption_diagnostics,
    _absorption_record,
    _air_scatter_chi2_share,
    _and_held,
    _anti_bump_start_phases,
    _asks_moment_angle,
    _axis_in_crystal_axes,
    _background_point_diagnostics,
    _body_contacts_unchecked_diagnostics,
    _capillary_offset_diagnostics,
    _carry_lebail,
    _cell_runaway_diagnostic,
    _cell_runaway_withheld,
    _charge_not_stated_diagnostics,
    _check_declaration,
    _column_separation,
    _compile_for,
    _composed_phases,
    _constraint_diagnostics,
    _counts_follow_bodies,
    _covariance_diagnostics,
    _crossed_limit_diagnostics,
    _data_support_diagnostics,
    _declared_wavelengths,
    _degenerate_cell_diagnostics,
    _dispersion_diagnostics,
    _displacement_columns,
    _empty_match_findings,
    _escaped_cell_paths,
    _every_phase_unseen,
    _fit_range,
    _fitted_scale_theta,
    _fixed_literal_diagnostics,
    _fixed_scan_refusal,
    _flag_plan,
    _flat_moment_scan,
    _form_factor_range_diagnostics,
    _geometry_unstated_diagnostics,
    _guard_diagnostics,
    _harmonic_diagnostics,
    _held_scale_phases,
    _hold_diagnostics,
    _hump_width_ratios,
    _instrument_at_defaults,
    _instrument_held,
    _instrument_width_held_diagnostics,
    _is_flags_alone,
    _is_tof,
    _judge_magnetic_groups,
    _kept_split,
    _landed_diagnostics,
    _lift_user_holds,
    _linear_stale_diagnostics,
    _lineless_phases,
    _low_angle_residual,
    _max_iter_diagnostics,
    _merge_unresolved,
    _moved_paths,
    _multiplicity_kept_diagnostics,
    _names_entries,
    _non_finite_diagnostic,
    _occupancy_flag_diagnostics,
    _on_answer_windows,
    _onto_flat_meridian,
    _origin_diagnostics,
    _overlap_group_rows,
    _parameter_row,
    _parent_strain_held_diagnostics,
    _past_limit_diagnostics,
    _pawley_off_data_diagnostics,
    _peak_columns_flat_at_answer,
    _peak_only_instrument_path,
    _phase_agreement,
    _phase_conditions,
    _phase_support_diagnostics,
    _phases_read_on,
    _polarization_diagnostics,
    _ProfileRefit,
    _quantify_phases,
    _radiation,
    _range_text,
    _read_flags,
    _reader_diagnostics,
    _refined_state,
    _refined_y,
    _refuse_flags,
    _refuse_modulation_outside_pawley,
    _refuse_part_of_a_rotation,
    _refuse_unreadable_rows,
    _refuse_unstated_texture,
    _refuse_without_atoms,
    _refuse_without_phases,
    _released_stays_fixed,
    _reported_support_sigma,
    _resolve_specimen_absorption,
    _resonant_absorber_diagnostics,
    _restore_phase_cells,
    _restore_user_holds,
    _restrained_scale_phases,
    _restraint_pairs_stale_diagnostics,
    _restraints_not_applied_diagnostics,
    _rigid_body_unsupported,
    _roughness_intensity_decrease,
    _roughness_regime_diagnostics,
    _rwp_without_phases,
    _scale_b_ridge_diagnostics,
    _scale_with_structure_held,
    _scales_read_at_the_data,
    _significance_columns,
    _site,
    _site_glob_diagnostics,
    _slow_descent_diagnostics,
    _species_fallback_diagnostics,
    _split_by_site,
    _start_support,
    _strain_face_diagnostics,
    _symmetry_silence_diagnostics,
    _tick_rows,
    _tie_terms,
    _tof_absorption_diagnostics,
    _tof_intensity_basis_diagnostics,
    _uncorrected,
    _unknown_path_diagnostics,
    _unmeasured_phases,
    _utcnow,
    _vars_driven_cell_escapes,
    _warn_unused_overrides,
    _wavelength_calibration_diagnostics,
    _wavelength_file_diagnostics,
    _wavelength_pinned_by,
    _width_census_diagnostics,
    _width_twin_flats,
    _window_loss_diagnostics,
    mode_fixed_column,
    mode_fixed_path,
)
from .report import tof_banks
from .report.magnetic import moment_angle_stationary_diagnostics
from .report.schemas import THRESHOLDS_VERSION
from .schemas.common import (
    Diagnostic,
    Parameter,
    Provenance,
    check_mode,
    phase_modes,
    refuse_retired_scope,
)
from .schemas.declaration import Declaration, _not_a_declaration
from .schemas.instrument import Instrument
from .schemas.interval import (
    PARAMETER_INTERVAL_LEVEL,
    PARAMETER_INTERVAL_MAX_REFITS,
    ParameterInterval,
)
from .schemas.parametric import (
    CoordinateTable,
    ParametricCoefficient,
    ParametricEquation,
    ParametricFormReading,
    ParametricFormTest,
    RefinedParametricEquation,
)
from .schemas.params import ParameterRow, TieSpec
from .schemas.pattern import (
    WINDOW_KEYWORDS,
    PatternData,
    fit_window,
    require_counts,
    require_matched_axis,
)
from .schemas.plan import PlanSpec, check_phase_support_sigma
from .schemas.results import (
    CorrelationMatrix,
    Identifiability,
    PatternResult,
    RefinedParameter,
    RefinementResult,
    StageResult,
    Statistics,
)
from .schemas.structure import BANK_SIZE_UNITS, Structure
from .sequential import _SeriesStream
from .strategy.calibration import settle_joint_wavelengths
from .strategy.pinned_start import ScanTable, rows_of
from .strategy.refit import _all_at_once, _RestartPlan, check_staged
from .strategy.staged import (
    _ZERO_GLOB,
    PLAN_PRESETS,
    STRAIN_SEED_PPM,
    GuardFinding,
    GuardReport,
    RefinementPlan,
    Stage,
    _correlation_findings,
    _exact_active_bounds,
    answer_correlation,
    biso_over_bound,
    bound_findings,
    check_adp_positive_definite,
    check_biso_negative,
    check_hump_width,
    check_march_flat,
    check_peak_width_positive,
    check_resolution_positive,
    check_resolution_supported,
    check_stephens_positive,
    check_texture_positive,
    current_preset,
    name_floating_origins,
    outcome_discarded_directions,
    pressed_blocks,
    pressed_tied_paths,
    quoted_correlation,
    refit_stage,
    resolve_plan,
    row_findings,
    solved_bounds,
    tied_bound_findings,
    undetermined_bounds,
)

#: A diagnostic reported **once per pattern**, on
#: :attr:`PatternResult.diagnostics`: a fact about one pattern — its
#: radiation, its instrument, its counts, or the fit's agreement with it.
PATTERN = "pattern"
#: Reported **once, at top level**, and a fact about the shared structure:
#: one specimen, one answer, whatever radiation looks at it.
SPECIMEN = "specimen"
#: Reported **once, at top level**, and a fact about the joint solve or the
#: plan rather than about any one pattern or the structure alone.
FIT = "fit"
#: **Not computed** by a joint fit; the reason beside it says why.
ABSENT = "absent"

#: Which answer a joint fit gives each diagnostic helper (WP-1344) — the
#: diagnostics twin of :data:`~rietx.params.multi.SIZE_LAMBDA_POWER`, and data
#: for its reason: a helper added to ``refine.py`` without a row here fails
#: ``tests/test_multi_diagnostics.py``, and so does a row this module's
#: ``_build_result`` does not honour (a :data:`PATTERN` helper must be called
#: inside the per-pattern loop, a :data:`SPECIMEN` or :data:`FIT` one outside
#: it, an :data:`ABSENT` one nowhere).  Keys are every module-level function
#: in :mod:`rietx.refine` and in this module that hands back a ``Diagnostic``:
#: its return annotation names one, its body builds one, or its name ends
#: ``_diagnostics`` (WP-2332: ``_rigid_body_unsupported`` had no suffix, and
#: the joint path never called it).  A helper reached only through another
#: (``_quantify_phases`` calls the three QPA ones) is placed by where its
#: caller is.  ``_guard_diagnostics`` is a converter over a
#: ``GuardReport`` and so sits at both levels, one report per level.
#:
#: The radiation-keyed rows are the reason this exists: before it the joint
#: path named ``_dispersion_diagnostics``, ``_resonant_absorber_diagnostics`` and
#: ``_species_fallback_diagnostics`` nowhere, so a mixed X-ray + neutron fit
#: raised none of the three while the vocabulary claimed the checks (WP-1076's
#: "a declared name is a claim", one rank up).  Each asks one pattern's
#: source, so each belongs to the pattern, never to the fit.
DIAGNOSTIC_SCOPES: dict[str, tuple[tuple[str, ...], str]] = {
    # -- per pattern: the pattern's radiation -------------------------------
    "_landed_diagnostics": (
        (SPECIMEN,), "the patterns share one set of coordinates, so a site that "
                     "ended on a fixed position did so once (WP-2418)"),
    "_joint_standard_widths": (
        (SPECIMEN,), "joint-only (WP-2358): standard_width_diagnostics, told once "
                     "for a shared size and by pattern for one declared per "
                     "pattern"),
    "_dispersion_diagnostics": (
        (PATTERN,), "f'/f'' is keyed on this pattern's source kind and λ"),
    "_resonant_absorber_diagnostics": (
        (PATTERN,), "a complex b matters to a neutron pattern only"),
    "_species_fallback_diagnostics": (
        (PATTERN,), "the Waasmaier-Kirfel lookup is the X-ray amplitude; a "
                      "neutron pattern resolves species through another table"),
    "_harmonic_diagnostics": (
        (PATTERN,), "a λ/n line is declared on one pattern's source"),
    "_charge_not_stated_diagnostics": (
        (PATTERN,), "the neutral-atom X-ray scattering factor is asked of an "
                      "X-ray pattern only"),
    "_form_factor_range_diagnostics": (
        (PATTERN,), "the s a magnetic form factor is evaluated at is one "
                      "pattern's reflection list, set by its λ and range"),
    "_wavelength_calibration_diagnostics": (
        (PATTERN,), "each pattern declares and may free its own λ"),
    # -- per pattern: the pattern's instrument and specimen mount ----------
    "_absorption_diagnostics": (
        (PATTERN,), "µR/µt is per wavelength and geometry"),
    "_capillary_offset_diagnostics": (
        (PATTERN,), "each pattern has its own geometry and locked entries"),
    "_geometry_unstated_diagnostics": (
        (PATTERN,), "each pattern's instrument states its own geometry, "
                      "or none (WP-2015)"),
    "_polarization_diagnostics": (
        (PATTERN,), "K, the wavelength and the file that states the optics "
                      "are one pattern's (WP-2425)"),
    "_wavelength_file_diagnostics": (
        (PATTERN,), "the file and the source line it is compared with are one "
                      "pattern's (WP-2425)"),
    "_roughness_regime_diagnostics": (
        (PATTERN,), "a roughness model is declared on one instrument and "
                      "judged over that pattern's range"),
    "_width_census_diagnostics": (
        (PATTERN,), "the census is one pattern's channels against one "
                      "instrument's fitted widths (WP-1336); a joint fit that "
                      "pooled it could not say which declared profile is wrong"),
    # -- per pattern: the pattern's counts and the fit's agreement with them
    "_data_support_diagnostics": (
        (PATTERN,), "the sampling and dead-channel halves are facts about one "
                      "measurement.  The ratio half (DATA_SUPPORT_LOW) is "
                      "deliberately not asked: support=None is passed, because "
                      "McCusker's observations-per-parameter has no agreed "
                      "joint definition — one pattern's reflections against "
                      "the shared columns would warn on a fit the other "
                      "patterns support.  WP-2028 task 8 measured three "
                      "candidates on #1124: two warn on fits the other "
                      "patterns support, and the third over-counts repeats of "
                      "one radiation.  None was taken (2026-10-31)"),
    "_reader_diagnostics": (
        (PATTERN,), "what one file's reader repaired or noticed (WP-2304)"),
    "_declined_path_diagnostics": (
        (ABSENT,), "bundles _fixed_literal_diagnostics and "
                   "_site_glob_diagnostics for a fit and its history steps; a "
                   "joint fit keeps no history and asks the two under pattern "
                   "names (WP-1990)"),
    "_stage_run_diagnostics": (
        (ABSENT,), "bundles the rows of a stage's run for a fit and its "
                   "history steps; a joint fit keeps no history and calls each "
                   "row's builder below (WP-1990)"),
    "_stage_end_diagnostics": (
        (ABSENT,), "bundles how each stage ended for a fit and its history "
                   "steps; a joint fit keeps no history and calls each row's "
                   "builder below (WP-1990)"),
    "_other_channels_diagnostics": (
        (ABSENT,), "a replayed history step's points against its fit's "
                   "(WP-1990); a joint fit keeps no history to replay"),
    "_model_diagnostics": (
        (ABSENT,), "a single fit's group of the rows on the model (WP-1990); a "
                   "joint fit calls each at the scope its own row gives"),
    "_answer_diagnostics": (
        (ABSENT,), "a single fit's group of the rows on the answer (WP-1990); a "
                   "joint fit calls each at the scope its own row gives"),
    "_background_point_diagnostics": (
        (PATTERN,), "a manual background's points sit on one instrument, and "
                      "each held one is read against that pattern's counts"),
    "_qpa_esd_unavailable_diagnostics": (
        (PATTERN,), "through _quantify_phases, which partitions one "
                      "pattern's scales"),
    "_qpa_unavailable_diagnostics": (
        (PATTERN,), "through _quantify_phases, as above"),
    "_qpa_intensity_factor_diagnostics": (
        (PATTERN,), "through _quantify_phases, as above"),
    "_quantify_phases": (
        (PATTERN,), "one pattern's scales partitioned into fractions; the "
                      "three _qpa_* helpers above are reached through it"),
    # -- both: a converter ----------------------------------------------------
    "_guard_diagnostics": (
        (PATTERN, FIT), "a GuardReport converter: background absorption and "
                          "hump width per pattern, correlations, bounds and "
                          "ADPs for the joint solve"),
    # -- once: the shared structure ------------------------------------------
    "_restraints_not_applied_diagnostics": (
        (SPECIMEN,), "a declared row is the one structure's and the mode is the "
                     "one fit's; a path counts as moved when any pattern's "
                     "table moves it (WP-2005)"),
    "_symmetry_silence_diagnostics": (
        (SPECIMEN,), "a snapped site or an assumed setting is a fact about the "
                     "one structure, asked of it as declared, before any stage"),
    "_occupancy_flag_diagnostics": (
        (SPECIMEN,), "an occupancy is the one structure's, so a refined value "
                     "past a full site is told once, a per-pattern one in "
                     "each pattern that holds it (WP-2028, _occupancy_once)"),
    "_origin_diagnostics": (
        (SPECIMEN,), "each pattern's table derives the same floating-origin "
                     "hold from its copy of the one structure (WP-1912); asked "
                     "of each, through _joint_origin_findings, and a shared "
                     "coordinate told once"),
    "_centroid_finding": (
        (SPECIMEN,), "through _origin_diagnostics, as above"),
    "_centroid_declared_finding": (
        (SPECIMEN,), "through _origin_diagnostics, as above; it fires only "
                     "without stage results, which a joint fit always passes, "
                     "so it answers hold_floating_origin alone (WP-2029)"),
    "_joint_origin_findings": (
        (SPECIMEN,), "joint-only (WP-1912): _origin_diagnostics asked of every "
                     "pattern's table"),
    "_occupancy_once": (
        (SPECIMEN,), "joint-only (WP-2028): _occupancy_flag_diagnostics asked "
                     "of every pattern's table"),
    "_rigid_body_unsupported": (
        (SPECIMEN,), "a body DOF is the one structure's, so a column that "
                     "measured nothing is told once, a per-pattern one in each "
                     "pattern whose column did (WP-2332, #1988, _rigid_body_once)"),
    "_rigid_body_once": (
        (SPECIMEN,), "joint-only (WP-2332): _rigid_body_unsupported asked of "
                     "every pattern's table"),
    # -- once: the joint solve and the plan ------------------------------------
    "_constraint_diagnostics": (
        (FIT,), "the answer-producing stage's one joint solve"),
    "_covariance_diagnostics": (
        (FIT,), "one covariance, of the stacked residual"),
    "_degenerate_cell_diagnostics": (
        (FIT,), "a probe count summed over the joint search"),
    "_unknown_path_diagnostics": (
        (FIT,), "a stage's globs are the plan's, matched against every table"),
    "_window_loss_diagnostics": (
        (FIT,), "one finding per stage, read off the record, which keeps the "
                "worst pattern's loss (WP-2047)"),
    "_max_iter_diagnostics": (
        (FIT,), "a stage's budget is spent by the one joint solve"),
    "_cell_runaway_diagnostic": (
        (FIT,), "a cell reset is decided on the one joint solve, one finding "
                "per stage (WP-2048)"),
    "_non_finite_diagnostic": (
        (FIT,), "a non-finite residual stops the one joint solve, one finding "
                "per stage (WP-2048)"),
    "_joint_fixed_literals": (
        (FIT,), "joint-only (#803, WP-1341): _fixed_literal_diagnostics under "
                "the joint matching rule, below"),
    "_joint_site_globs": (
        (FIT,), "joint-only (WP-2028): _site_glob_diagnostics under the joint "
                "matching rule, below"),
    "_lebail_cap_diagnostics": (
        (ABSENT,), "a joint fit refuses lebail, so it runs no partition"),
    "_lebail_at_cap": (
        (ABSENT,), "_lebail_cap_diagnostics' one finding, which the single "
                   "fit's answer partition words too (#2648)"),
    "_strain_face_diagnostics": (
        (FIT,), "read off the one joint covariance (WP-2317 R11), each pattern's "
                "strain variances at its own floor; a pattern's own coefficient "
                "is named with its pattern, and a time-of-flight bank refuses "
                "the block at compile"),
    "_slow_descent_diagnostics": (
        (FIT,), "the slow-descent rule reads the one joint solve's cost"),
    "_absorb_second_codes": (
        (FIT,), "with _phase_support_diagnostics, whose joint statement absorbs "
                "the phase's own FLOOR_HIT and CELL_RUNAWAY (WP-2018 Q3)"),
    "_phase_support_diagnostics": (
        (FIT,), "a phase is unseen only when every pattern misses it, so the "
                "statement is joint; a phase held in some patterns only is "
                "_per_pattern_hold_diagnostics' (WP-2028)"),
    "_per_pattern_hold_diagnostics": (
        (FIT,), "joint-only (WP-2028): the answer's support hold kept a "
                "phase's pattern.h structure in the patterns that cannot see "
                "it; one finding per phase, naming every such pattern, read "
                "off StageResult.held"),
    "_blank_pattern_instrument_held": (
        (FIT,), "joint-only (WP-2028): the instrument rows a pattern that sees "
                "no phase held, one finding over every such pattern, read off "
                "the answer's stage by refine._instrument_held"),
    "_scale_b_ridge_diagnostics": (
        (FIT,), "the probe stacks every pattern, since a phase's scales are "
                "per pattern and its displacement parameters shared (WP-1534)"),
    "_size_sharing_diagnostics": (
        (FIT,), "joint-only: what the sharing map did to a size across λ"),
    "_peak_equation_sharing_diagnostics": (
        (FIT,), "joint-only (WP-2107): a peak equation's coefficient shared "
                "across patterns of different λ"),
    "_size_unit_diagnostics": (
        (FIT,), "joint-only, T-5c: the same statement where a bank holds the size "
                "in Å⁻¹ beside a scan's degrees"),
    "_unreached_pattern_diagnostics": (
        (FIT,), "joint-only, and the plan's (WP-1414): a stage's reach is "
                "decided before any pattern is compiled"),
    "_joint_past_limit_diagnostics": (
        (FIT,), "joint-only (WP-2156): the two below over every pattern's table, "
                "one finding each, a shared row bare and a pattern's own scoped"),
    "_past_limit_diagnostics": (
        (FIT,), "a caller's tie or formula is written once and may reach every "
                "pattern (WP-2156)"),
    "_crossed_limit_diagnostics": (
        (FIT,), "a body, a parent cell or a mode is the one specimen's, and one "
                "finding names each pattern's row (WP-2156)"),
    "_parametric_range_diagnostics": (
        (FIT,), "joint-only (WP-1325): one declaration spans its subset, so a "
                "dependent leaving its bounds is told once per declaration, "
                "naming every pattern"),
    "_parametric_form_diagnostics": (
        (FIT,), "joint-only (WP-1325): a declaration's form is tested against "
                "every pattern of its subset at once"),
    "_parametric_glob_diagnostics": (
        (FIT,), "joint-only (WP-1965): what one glob declaration expanded to is "
                "told once per declaration, naming each skipped path"),
    "_parametric_unseen_diagnostics": (
        (FIT,), "joint-only (WP-1325): one equation sets its target across its "
                "subset, so the patterns that cannot see it are told once per "
                "declaration, naming each"),
    "_restraint_pairs_stale_diagnostics": (
        (SPECIMEN,), "the anti-bump pair list is the structure's, searched "
                     "once at the answer on pattern 0's copy, against that "
                     "copy as the run started; a contact that comes inside "
                     "r0 only in a pattern h > 0 whose coordinates or cell "
                     "are per-pattern is not searched (WP-1809, WP-1995)"),
    "_body_contacts_unchecked_diagnostics": (
        (SPECIMEN,), "a torsion turned or a Z-matrix internal moved inside a "
                     "body of the structure, whose "
                     "own contacts the anti-bump list does not search: read "
                     "once at the answer on pattern 0's copy, beside the "
                     "stale-pair check; a body contact inside r0 only in a "
                     "pattern h > 0 whose coordinates or cell are "
                     "per-pattern is not searched (WP-2144, WP-1995)"),
    "_parametric_not_freed_diagnostics": (
        (FIT,), "joint-only (WP-2101): the plan's stages run once for every "
                "pattern, so a coefficient no stage freed is told once per "
                "declaration"),
    "_variable_not_freed_diagnostics": (
        (ABSENT,), "a single fit's reading of VARIABLE_NOT_FREED (WP-2101): a "
                   "joint fit's variables are its equations' coefficients, which "
                   "_parametric_not_freed_diagnostics names per equation"),
    "_fixed_literal_diagnostics": (
        (FIT,), "a plan read (#803, WP-1341), through _joint_fixed_literals: "
                "each pattern's table is asked under the joint matching rule, "
                "so a literal reports on a pattern where it matched a fixed "
                "row and STAGE_FREED_NOTHING on one where it matched none, "
                "never both on one pattern, and a shared row fixed in "
                "several tables is one finding"),
    "_parent_strain_held_diagnostics": (
        (FIT,), "a parent-cell phase's strains are shared model parameters, "
                "so the held-strain record is the fit's, read off the plan's "
                "freed paths (WP-1419)"),
    "_instrument_width_held_diagnostics": (
        (FIT,), "the instrument width hold is one test over every pattern's sums "
                "(_hold_width_twins_multi), so the held widths are the fit's, "
                "read off the answer's stage (WP-2225)"),
    "_site_glob_diagnostics": (
        (FIT,), "a plan read (WP-1951, WP-2028), through _joint_site_globs "
                "beside _joint_fixed_literals and under its matching rule: a "
                "glob naming one site reports on a pattern where it freed "
                "nothing, and not where STAGE_FREED_NOTHING already names the "
                "pattern, and one glob is one finding"),
    # -- deliberately not computed ---------------------------------------------
    "_hold_diagnostics": (
        (FIT,), "the caller's holds (JointRefinement.hold, WP-2103) "
                "are the fit's declarations, read off every stage's "
                "blocked_by_hold under joint names; the floating-origin hold "
                "is left to _origin_diagnostics, as the single fit leaves it"),
    "_wavelength_not_freed_diagnostics": (
        (ABSENT,), "a joint fit never declines a wavelength by glob: the joint "
                   "fence refuses an unpinned one when the columns are rebuilt "
                   "(WP-2148), so there is no declined λ to report"),
    "_pawley_off_data_diagnostics": (
        (PATTERN,), "a reflection is off one pattern's fitted range, and "
                      "the ridge is that pattern's restraint (WP-2104)"),
    "_linear_stale_diagnostics": (
        (PATTERN,), "a structure-level LinearRestraint row records the "
                    "occupancies its coefficients were computed from, and "
                    "each pattern's copy of the structure is read against "
                    "that record at the values it returns, so a pattern "
                    "whose occupancies moved is told in its own list "
                    "(WP-1942, WP-1995)"),
    "_held_moment_diagnostics": (
        (ABSENT,), "not called from joint.py: the plan read that names a moment no "
                   "stage frees (WP-1418) is asked by Refinement.fit, and the joint "
                   "path has no plan check for it"),
    "_warm_refit_rejected": (
        (ABSENT,), "a joint fit has no one-stage repeat to fall "
                   "back from (WP-2224): JointRefinement.refit runs its one "
                   "stage and returns it"),
    "_dedup_high_correlations": (
        (ABSENT,), "the joint fit reads its correlations once, off the answer's "
                   "covariance (GUARD_SCOPES' high_correlations), so there is no "
                   "list of per-stage findings to merge"),
    "_lebail_stop_diagnostic": (
        (ABSENT,), "a joint fit refuses lebail, so it runs no alternation"),
}

#: The same rule one rank down, over :class:`~rietx.strategy.staged.GuardReport`'s
#: finding lists — ``_guard_diagnostics`` sits at both levels above because it
#: converts whatever report it is handed, so *which* guards a joint fit runs is
#: decided here, per field.  Keys are every ``list[GuardFinding]`` field of the
#: report; ``tests/test_multi_diagnostics.py`` holds the set equal and reads
#: where ``joint.py`` fills each one.  Before WP-1344 five of the eleven were
#: never filled on this path (strain cone, resolution sign and support, Biso
#: plausibility, flat directions), and a sixth (roughness absorption) neither.
GUARD_SCOPES: dict[str, tuple[tuple[str, ...], str]] = {
    "narrow_humps": (
        (PATTERN,), "a declared hump is one instrument's background"),
    "nonpositive_resolution": (
        (PATTERN,), "Γ_G² is one instrument's quadratic over its own range"),
    "unsupported_resolution": (
        (PATTERN,), "whether a pattern is predominantly Lorentzian is a fact "
                      "about that pattern — the neutron case McCusker exempts "
                      "is one pattern, not the fit"),
    "nonpositive_adps": (
        (SPECIMEN,), "the structure's tensors, asked of every pattern's "
                     "table, since a U can be per pattern (WP-1325): one "
                     "finding per site, a per-pattern site named pattern.h "
                     "(WP-2028, _specimen_once)"),
    "large_biso": (
        (SPECIMEN,), "the Lindemann bound is the cell's, and a B or a cell "
                     "can be per pattern: asked of every pattern's "
                     "compile, one finding per path; a shared B meets the "
                     "loosest bound among the cells it serves and names that "
                     "pattern (WP-2028, _large_biso_once)"),
    "negative_biso": (
        (SPECIMEN,), "the structure's B values, asked of every pattern's "
                     "compile, one finding per path, a per-pattern B named "
                     "pattern.h (WP-2028)"),
    "nonpositive_strain": (
        (SPECIMEN,), "one coefficient set, but each pattern measures its own "
                     "directions: a phase is named once, from the first "
                     "pattern whose reflections leave the cone"),
    "nonpositive_texture": (
        (SPECIMEN,), "the texture's coefficients, asked of every pattern at "
                     "its own ψ: a per-pattern block is named pattern.h, and "
                     "one the caller shared once, from the first pattern "
                     "where P leaves the physical set (WP-1960, _specimen_once)"),
    "nonpositive_peak_width": (
        (SPECIMEN,), "a phase's width equations, evaluated at each pattern's "
                     "own reflections and angles: an equation is named once, "
                     "from the first pattern where its width goes below zero "
                     "(WP-2107)"),
    "high_correlations": ((FIT,), "one correlation matrix, of the joint solve"),
    "flat_directions": ((FIT,), "read off the same matrix, beside the correlation"),
    "discarded_directions": ((FIT,), "the joint normal matrix's own cut, read "
                                     "off the joint solve's covariance"),
    "at_bounds": ((FIT,), "the joint θ's bounds"),
}


def _is_pair(limits) -> bool:
    return (isinstance(limits, tuple) and len(limits) == 2
            and all(isinstance(x, (int, float)) for x in limits))


def _pattern_windows(data: list[PatternData], instruments, where: str,
                     **asked) -> list[tuple[float, float] | None]:
    """Each pattern's fit window on its own axis, from a joint fit's three
    keywords (WP-2075, #2174).

    A ``(low, high)`` pair is every pattern's.  A list holds one entry per
    pattern, ``None`` to leave that pattern to another keyword or fit it whole.
    So one pair in degrees or in µs is refused where the patterns do not share
    an abscissa (T-5c), and one pair of ``d_limits`` never is.  The rest is
    :func:`~rietx.schemas.pattern.fit_window`'s, asked of each pattern.
    """
    n = len(data)
    axes = sorted({d.axis for d in data})
    per: dict[str, list] = {}
    for name, limits in asked.items():
        if limits is None:
            continue
        if not _is_pair(limits):
            per[name] = list(limits)
            if len(per[name]) != n:
                raise ValueError(
                    f"{name} has {len(per[name])} entries for {n} patterns")
            continue
        if name != "d_limits" and len(axes) > 1:
            raise ValueError(
                f"{where}: {name}={limits!r} is one window for every pattern, and "
                f"these patterns do not share an abscissa ({', '.join(axes)}). "
                f"Pass a list of {n}, one window per pattern: two_theta_limits "
                f"for the scans and tof_limits for the time-of-flight banks, "
                f"each with None in the other's places. Or pass one "
                f"d_limits=(low, high) in Å for all of them.")
        per[name] = [limits] * n
    return [fit_window(d, f"{where}, pattern {i} of {n}", instrument=ins,
                       **{name: limits[i] for name, limits in per.items()})
            for i, (d, ins) in enumerate(zip(data, instruments, strict=True))]


def _windows_by_axis(limits: list, data: list[PatternData]) -> dict[str, list]:
    """Windows on each pattern's own axis as the keywords a joint fit takes."""
    return {name: [lim if d.axis == axis else None
                   for lim, d in zip(limits, data, strict=False)]
            for axis, name in WINDOW_KEYWORDS.items()}


def _window_passed(kw: dict, axis: str) -> bool:
    """Whether a restart's caller named the window of the patterns on ``axis``."""
    return "d_limits" in kw or WINDOW_KEYWORDS[axis] in kw


def _restart_windows(limits: list, data: list[PatternData], kw: dict) -> dict[str, list]:
    """The fit's windows a restart runs under: those of each axis the caller
    named no window for.  A window passed for the banks alone says nothing of
    the scans, so theirs still stand."""
    by_axis = _windows_by_axis(limits, data)
    return {name: by_axis[name] for axis, name in WINDOW_KEYWORDS.items()
            if not _window_passed(kw, axis)}


def _joint_unsupported_phases(models, mtable,
                              sigma: float | None = PHASE_SUPPORT_SIGMA,
                              support: list[np.ndarray] | None = None
                              ) -> list[set[int]]:
    """Per pattern, the phases below support in it (WP-1301).

    **Per pattern, because a path can be** (WP-1325).  Whether the data sees
    an entry depends on where it lives, and :func:`_unseen` asks that of each
    entry a column reaches.  A shared cell lives in every pattern, so it is
    flat only where its phase is unseen in all of them: a phase invisible in
    one pattern and plain in another is seen by the joint fit that shares
    its cell.  A cell made
    per-pattern (``Declaration.per_pattern``, the series and library case)
    lives in one pattern, so it is flat wherever its own pattern cannot see
    the phase.  Decided per phase, a two-pattern joint fit held nothing of a
    phase absent from one pattern and present in the other
    (``test_a_joint_series_fit_holds_a_vanished_phase_in_its_own_pattern``).

    ``support`` is the significance per pattern where the caller measured
    it: :func:`_joint_answer_significance` at a stage's answer, and the
    screen beside the previous answer's reading at a stage's start
    (:func:`_hold_unsupported_phases_multi`).  ``None`` reads the screen
    ``CompiledModel.phase_support`` alone, which bounds both from above.
    The single runner reads the same two statistics at the same two points
    (WP-1523), and the joint path follows it since WP-2003 C10.

    ``sigma`` is the plan's ``phase_support_sigma`` (WP-2002, B1).  ``None``
    calls no phase unseen anywhere, so nothing is held, released or restored.
    """
    if sigma is None:
        return [set() for _ in models]
    if support is None:
        support = _joint_screen(models, mtable)
    return [{ip for ip, s in enumerate(z) if s < sigma} for z in support]


def _joint_screen(models, mtable) -> list[np.ndarray]:
    """Per pattern, ``CompiledModel.phase_support`` at the table's values:
    each phase's conditional z in that pattern's own rows."""
    return [np.asarray(m.phase_support(t.decode(t.x0())), dtype=np.float64)
            for m, t in zip(models, mtable.tables, strict=True)]


def _joint_theta(mtable) -> np.ndarray:
    """The joint θ read off the tables' committed values.

    ``MultiParameterTable.x0`` is cached and a commit does not refresh it, so
    a reader at a stage's answer assembles it from each table instead.  A
    shared column is one value in every table that holds it.
    """
    theta = np.zeros(len(mtable.free_paths), dtype=np.float64)
    for h, table in enumerate(mtable.tables):
        theta[mtable.col_map(h)] = table.x0()
    return theta


def _joint_unit_jacobian(models, mtable, theta: np.ndarray, backend: str,
                         layout: str | None):
    """The stacked Jacobian against counting noise alone, at ``theta``.

    ``_multi_closures``' own matrix with every pattern's weight at 1, so
    each row is a residual over its own σ.  A weight ``w_h`` multiplies that
    pattern's rows by √w_h in the solve.  Read with it, a phase's esd would
    move with a choice of the caller's, and the threshold is against counting
    statistics.
    """
    _, jacobian, _ = _multi_closures(models, mtable, weights=None,
                                     backend=backend, layout=layout or "dense")
    return jacobian(theta)


def _joint_scale_esds(mtable, jac, idx: np.ndarray, theta: np.ndarray
                      ) -> list[dict[str, float]]:
    """Per pattern, the physical esds from (JᵀJ)⁻¹ on the columns ``idx``.

    ``refine._scale_significance``'s covariance on the joint matrix: a unit
    residual, so neither √χ²_red nor the Bérar-Lelann factor enters, through
    the same equilibration and cut every reported esd takes.  A blocked
    matrix keeps its blocks and has the other columns zeroed.  A zero column
    measured nothing and correlates with nothing, so the result is the same
    marginal.
    """
    n = len(mtable.free_paths)
    unit = np.zeros(len(idx) + 1)
    unit[0] = 1.0
    stderr = np.zeros(n)
    corr = np.zeros((n, n))
    if isinstance(jac, BlockJacobian):
        keep = np.zeros(n, dtype=bool)
        keep[idx] = True
        sd, c = covariance_estimates(jac.without_columns(np.flatnonzero(~keep)),
                                     unit, len(idx))
        stderr[idx] = np.asarray(sd)[idx]
        corr[np.ix_(idx, idx)] = np.asarray(c)[np.ix_(idx, idx)]
    else:
        sd, c = covariance_estimates(np.asarray(jac)[:, idx], unit, len(idx))
        stderr[idx] = sd
        corr[np.ix_(idx, idx)] = c
    thetas = mtable.split(theta)
    out = []
    for h, table in enumerate(mtable.tables):
        cm = mtable.col_map(h)
        out.append(table.stderr_physical(thetas[h], stderr[cm],
                                         corr[np.ix_(cm, cm)]))
    return out


def _joint_answer_significance(models, mtable, outcome, held: list[str],
                               reach: dict[str, list[str]], backend: str, *,
                               sigma: float = PHASE_SUPPORT_SIGMA
                               ) -> list[np.ndarray]:
    """Per pattern, each phase's significance in σ at a stage's answer.

    ``refine._answer_significance`` across the stack (WP-1523, aligned by
    WP-2003 C10).  A phase is seen in pattern h when its scale there is
    ``sigma`` of its esds from zero.  The esd is marginal over the columns
    ``refine._significance_columns`` names, read off the **joint** normal
    matrix at unit weights (:func:`_joint_unit_jacobian`).  So a shared cell
    that another pattern pins costs the scale little, and one no pattern
    pins costs it what it costs a single fit.  It is the solve's matrix with
    the caller's pattern weights set to one, so a phase is judged against
    each pattern's counting noise, as the single fit judges it, whatever
    weight the caller gave its pattern.

    The screen comes first and bounds the result from above, as there: a
    phase under it keeps the screen value with no Jacobian built, and the
    marginal is never quoted above it.  A phase whose scale this stage does
    not refine in a pattern is the exception, as there (WP-2320): its screen
    reads the caller's value, so it is read at the scale one Gauss-Newton
    step freeing it would reach, unbounded by the screen.  A shared scale
    is one column, so its
    marginal is one number, and each pattern keeps the smaller of it and
    its own screen.  The support hold's columns (``held``) are freed for the
    measurement and held again, each phase measured with only the held
    columns that reach it, so a held cell cannot make a phase look better
    determined than it would be free.  ``reach`` is the hold's record
    (``StageResult.held_reach``).
    """
    out = _joint_screen(models, mtable)
    if any(m.mode != "rietveld" for m in models):
        return out
    seen = [(h, ip) for h, (z, t) in enumerate(zip(out, mtable.tables, strict=True))
            for ip in range(len(z)) if z[ip] >= sigma
            and f"phases.{ip}.scale" in set(t.moving_paths)]
    # a scale no stage refines holds the caller's value, so its screen reads
    # that choice rather than the data: read at the scale one step of a solve
    # freeing it would give, as the single fit does (WP-2320); a phase with
    # no line in a pattern's range keeps the screen there, as it does there
    unfitted = {(h, ip): mtable._canonical(h, f"phases.{ip}.scale")
                for h, (m, t) in enumerate(zip(models, mtable.tables, strict=True))
                for lineless in (_lineless_phases(m),)
                for ip in range(len(m.phases))
                if f"phases.{ip}.scale" not in set(t.moving_paths)
                and m.phases[ip].mode == "rietveld" and ip not in lineless}
    if not seen and not unfitted:
        return out
    # an instrument column held because no phase was seen (WP-2049) shapes
    # every phase's peaks, so each phase is measured with it freed
    peak_only = [c for c in held
                 if any(_peak_only_instrument_path(m, _unscoped(q))
                        for m in models for q in (c, *reach.get(c, ())))]
    held_of = {ip: [c for c in held if ip in _joint_phases_reached([c], reach)
                    or c in peak_only]
               for ip in {ip for _, ip in (*seen, *unfitted)}}
    free = list(mtable.free_paths)
    # the moment angles the solve's covariance left out (WP-1929) leave this
    # marginal too
    stationary = {free[i] for i in stationary_columns(outcome, free)}
    extra = list(dict.fromkeys([*(c for cs in held_of.values() for c in cs),
                                *unfitted.values()]))
    lifted = _lift_user_holds(
        [mtable.tables[h] for h, _ in unfitted],
        {f"phases.{ip}.scale" for _, ip in unfitted})
    try:
        freed = mtable.set_vary(extra, True) if extra else []
    except BaseException:
        _restore_user_holds(lifted)
        raise
    # a scale ``set_vary`` declines (a tied or a locked one) keeps the screen
    unfitted = {k: c for k, c in unfitted.items() if c in freed}
    try:
        theta = _joint_theta(mtable)
        jac = _joint_unit_jacobian(models, mtable, theta, backend,
                                   getattr(outcome, "jacobian_layout", None))
        blocks = jac.blocks if isinstance(jac, BlockJacobian) else [jac]
        if not all(np.all(np.isfinite(b)) for b in blocks):
            # a stage stopped where its Jacobian is not finite (WP-2048): no
            # covariance, the screen stands
            return out
        index = {p: k for k, p in enumerate(mtable.free_paths)}
        column_reach = {c: [_unscoped(q) for q in moved]
                        for c, moved in _joint_column_reach(mtable).items()}
        values = mtable.decode(theta)
        # one covariance per column set: every phase but one shares most of it
        esds: dict[tuple[str, ...], list[dict[str, float]] | None] = {}
        for h, ip in seen:
            columns = tuple(c for c in _significance_columns(
                free, [c for c in held_of[ip] if c in freed], column_reach, ip)
                if c not in stationary and c in index)
            if not columns:
                out[h][ip] = 0.0  # ``refine._scale_significance``'s empty set
                continue
            if columns not in esds:
                try:
                    esds[columns] = _joint_scale_esds(
                        mtable, jac, np.array([index[c] for c in columns],
                                              dtype=np.intp), theta)
                except np.linalg.LinAlgError:
                    esds[columns] = None
            if esds[columns] is None:
                continue  # no covariance: the screen stands
            path = f"phases.{ip}.scale"
            esd = esds[columns][h].get(path)
            value = values[h][path]
            z = (float(value) / esd if esd is not None and np.isfinite(esd)
                 and esd > 0.0 else 0.0)
            # never above the screen it is bounded by
            out[h][ip] = min(out[h][ip], z)
        if unfitted:
            residual, _, _ = _multi_closures(models, mtable, weights=None,
                                             backend=backend, layout="dense")
            resid = np.asarray(residual(theta), dtype=np.float64)
            if not np.all(np.isfinite(resid)):
                # no step from a non-finite residual (WP-2048): the screen stands
                unfitted = {}
            # one dense matrix for every step, never one per phase and pattern
            dense = jac.toarray() if unfitted and isinstance(jac, BlockJacobian) else jac
        for (h, ip), scale in unfitted.items():
            columns = tuple(c for c in _significance_columns(
                free, list(dict.fromkeys(
                    [*(c for c in held_of[ip] if c in freed), scale])),
                column_reach, ip) if c not in stationary and c in index)
            idx = np.array([index[c] for c in columns], dtype=np.intp)
            try:
                fitted = mtable.decode(_fitted_scale_theta(theta, dense, resid, idx))
                esd = _joint_scale_esds(mtable, jac, idx, theta)[h].get(
                    f"phases.{ip}.scale")
            except np.linalg.LinAlgError:
                continue  # no covariance: the screen stands
            # the screen bounds nothing here: it was read at a scale the data
            # did not choose.  A step past zero reads zero, where a solve
            # holding the scale's bound would stop
            out[h][ip] = (max(0.0, float(fitted[h][f"phases.{ip}.scale"]) / esd)
                          if esd is not None and np.isfinite(esd) and esd > 0.0
                          else 0.0)
    finally:
        if freed:
            mtable.set_vary(freed, False)
        _restore_user_holds(lifted)
    return out


def _joint_held_phase_pairs(mtable, columns: list[str],
                            reach: dict[str, list[str]]) -> set[tuple[int, int]]:
    """Every (pattern, phase) a held column reaches: the column's name and
    the hold's reach, each entry where it lives (a ``pattern.h.`` entry in
    pattern h, a bare one in every pattern)."""
    out: set[tuple[int, int]] = set()
    for c in columns:
        for name in (c, *reach.get(c, ())):
            m = _PHASE_PREFIX.match(_unscoped(name))
            if m is None:
                continue
            owner = mtable._owner(name)
            hists = range(mtable.n_patterns) if owner is None else [owner]
            out.update((h, int(m.group(1))) for h in hists)
    return out


def _joint_lineless_phases(models) -> list[set[int]]:
    """Per pattern, the phases with no reflection in its fitted range
    (``refine._lineless_phases``, WP-1958)."""
    return [_lineless_phases(m) for m in models]


def _joint_flat_scales(models, mtable, lineless: list[set[int]]
                       ) -> list[set[int]]:
    """Of ``lineless``, per pattern, the phases whose scale no weighted
    ``ValueRestraint`` pulls (``refine._restrained_scale_phases``)."""
    return [n - _restrained_scale_phases(m, t)
            for m, t, n in zip(models, mtable.tables, lineless, strict=True)]


def _joint_unmeasured_phases(models, mtable,
                             stage_results: list[StageResult]
                             ) -> list[set[int]]:
    """Per pattern, the phases the answer left without a fraction.

    ``refine._unmeasured_phases``' reading per pattern, with the one thing a
    joint fit adds (#1103): **a scale another pattern measures counts as
    measured wherever it takes that value**, since its value is then the
    data's.  That is a shared scale, and also a per-pattern one moved by a
    column that moves the same phase's scale in a pattern with a line of
    it: a **constant** ``ParametricEquation``'s ``vars.`` coefficient tying
    every pattern's scale to one value (#1103 round 2; a polynomial link is
    left out, :func:`_constant_link_reach`; on a narrow scan beside a
    wide one, the narrow pattern left iron out under the tie and quoted it
    under ``Declaration.shared``).  The stage does not hold such a scale (the
    hold needs every pattern out of range), so only the answer's recount
    can put it here, and that recount drops it.
    """
    lineless = _joint_lineless_phases(models)
    reach = _constant_link_reach(mtable)
    out = []
    for h, m in enumerate(models):
        own = {ip for ip in lineless[h]
               if not _scale_measured_elsewhere(mtable, reach, lineless, h, ip)}
        out.append(_unmeasured_phases(m, stage_results, hist=h, lineless=own))
    return out


def _constant_link_reach(mtable) -> list[set[str]]:
    """Per joint column, what it moves, leaving out the columns of a
    non-constant ``ParametricEquation``.

    Only a constant link ties the narrow scale to the seen one's *value*.  With
    a + b·T two columns face one measured scale, so one direction of the pair
    is flat and the narrow pattern's value is the start value wearing an esd
    (the #1176 round-1 probe: 0.601 or 1.783 wt% by start value alone), which
    is the defect WP-1958 removes.  Conservative: two seen patterns do pin an
    a + b·T link, and it still reads unmeasured (the exact test, a read of the
    joint covariance, is a follow-up).
    """
    blocked = {f"vars.{r.equation.name}_{j}"
               for r in mtable.parametric if r.equation.basis != "constant"
               for j in range(len(r.labels))}
    # an expression's variable is no constant link either (WP-1964)
    blocked |= {q for r in mtable.expressions for q in mtable.variable_rows(r)}
    return [set(moved) for column, moved in _joint_column_reach(mtable).items()
            if column not in blocked]


def _scale_measured_elsewhere(mtable, reach: list[set[str]],
                              lineless: list[set[int]], h: int, ip: int) -> bool:
    """Whether pattern ``h``'s scale of phase ``ip`` takes its value from a
    pattern with a line of ``ip``: the scale is shared with one, or a free
    column (``reach``, :func:`_joint_column_reach`'s values) moves both."""
    scale = f"phases.{ip}.scale"
    seen = [g for g in range(len(lineless)) if g != h and ip not in lineless[g]]
    if not seen:
        return False
    if mtable.sharing.is_shared(scale):
        return True
    mine, theirs = f"pattern.{h}.{scale}", {f"pattern.{g}.{scale}" for g in seen}
    return any(mine in moved and not theirs.isdisjoint(moved) for moved in reach)


def _unseen(mtable, name: str, absent: list[set[int]],
            lineless: list[set[int]] | None = None, models=None,
            instrument_absent: list[set[int]] | None = None) -> bool:
    """Whether ``name``, a reached entry as the joint table spells it, is
    structure of a phase below support wherever the entry lives.

    A ``pattern.{h}.`` entry lives in pattern h, a bare (shared) one in every
    pattern.  A phase's ``scale`` is unseen only where ``lineless`` puts the
    phase out of range wherever the scale lives (WP-1958); otherwise never,
    for :func:`~rietx.refine._only_moves`' reason: it is the one direction
    that is not flat.

    With ``models`` given, an instrument entry the pattern reads through phase
    peaks alone (``refine._peak_only_instrument_path``) is unseen where every
    phase of every pattern it lives in is (WP-2049).
    """
    bare = _unscoped(name)
    m = _PHASE_PREFIX.match(bare)
    if m is None:
        if models is None or not bare.startswith("instrument."):
            return False
        owner = mtable._owner(name)
        hists = range(len(models)) if owner is None else [owner]
        unseen = absent if instrument_absent is None else instrument_absent
        return all(_peak_only_instrument_path(models[h], bare)
                   and _every_phase_unseen(models[h], unseen[h]) for h in hists)
    if bare.endswith(".scale"):
        if lineless is None:
            return False
        absent = lineless
    ip = int(m.group(1))
    owner = mtable._owner(name)
    return all(ip in a for a in (absent if owner is None else [absent[owner]]))


def _only_unseen(mtable, reached: list[str], absent: list[set[int]],
                 lineless: list[set[int]] | None = None, models=None,
                 instrument_absent: list[set[int]] | None = None) -> bool:
    """:func:`~rietx.refine._only_moves` for joint entries: every model entry
    the column reaches is :func:`_unseen`.  All, never any; a variable is
    dropped before the test; a column reaching no model entry is not held."""
    moved = [q for q in reached if not is_variable_path(_unscoped(q))]
    return bool(moved) and all(_unseen(mtable, q, absent, lineless, models,
                                       instrument_absent) for q in moved)


def _joint_column_reach(mtable, spell=None) -> dict[str, list[str]]:
    """Per joint column, every entry it moves in any pattern that carries it.

    :meth:`~rietx.params.vector.ParameterTable.column_reach` across the stack
    (WP-1342's reading of **C**), each moved entry spelled as the joint result
    spells it (``mtable._canonical``): a shared column is one name in every
    table, so a parametric coefficient (WP-1325) driving each pattern's own
    cell reaches ``pattern.0.phases.0.cell.a``, ``pattern.1.phases.0.cell.a`` …
    rather than one bare name standing for all of them.  With no parametric equation every
    column reaches itself and its symmetry dependents, which share its phase,
    so every freeze reading this decides exactly what the old name test did.

    ``spell(h, path)`` names an entry otherwise (:func:`_joint_row_reach`).
    """
    spell = mtable._canonical if spell is None else spell
    names = mtable.free_paths
    out: dict[str, dict[str, None]] = {p: {} for p in names}
    for h, table in enumerate(mtable.tables):
        reach = table.column_reach()
        for c, k in enumerate(mtable.col_map(h)):
            local = table.free_paths[c]
            moved = out[names[int(k)]]
            for q in reach.get(local, [local]):
                moved[spell(h, q)] = None
    return {p: list(v) for p, v in out.items()}


def _joint_row_reach(mtable) -> dict[str, list[str]]:
    """:func:`_joint_column_reach` with each entry under the name its row has
    in the joint result (:func:`_row_name`), for a finding's ``where``.

    The two differ where a shared-looking row follows a per-pattern column:
    ``per_pattern=["phases.*.microstrain.dof.*"]`` names no S_HKL row, yet each
    pattern has its own, which ``_canonical`` spells bare.
    """
    return _joint_column_reach(
        mtable, lambda h, q: _row_name(mtable, h, mtable.tables[h], q))


def _joint_reach_beyond_self(columns: list[str], reach: dict[str, list[str]]
                             ) -> dict[str, list[str]]:
    """``refine._reach_beyond_self`` for joint columns: the record half of a
    hold, read before ``set_vary`` takes the columns out of θ."""
    out = {}
    for c in columns:
        other = [q for q in reach.get(c, [c]) if q != c]
        if other:
            out[c] = other
    return out


def _seeded_values(mtable, columns: list[str]) -> dict[str, float]:
    """Each seeded column at the value its seed wrote, read off the entry.

    ``StageResult.seeded``'s second writer, as in ``refine._run_stage``: the
    isotropic ray gives every Stephens DOF its own coefficient.  A shared
    column holds one value in every pattern, so pattern 0's is read.
    """
    out: dict[str, float] = {}
    for c in columns:
        h = mtable._owner(c) or 0
        table = mtable.tables[h]
        out[c] = table.entries[table._paths[mtable._unscope(h, c)]].value
    return out


def _joint_phases_reached(columns: list[str], reach: dict[str, list[str]]) -> set[int]:
    """Every phase a column names or moves (``refine._phases_reached``, scoped)."""
    return {int(m.group(1)) for c in columns for name in (c, *reach.get(c, ()))
            if (m := _PHASE_PREFIX.match(_unscoped(name)))}


def _unsupported_paths_multi(mtable, absent: list[set[int]],
                             reach: dict[str, list[str]] | None = None,
                             lineless: list[set[int]] | None = None,
                             models=None,
                             instrument_absent: list[set[int]] | None = None
                             ) -> list[str]:
    """The joint columns that move nothing the data can see.

    ``absent`` is :func:`_joint_unsupported_phases`' answer, one set per
    pattern.  **Columns, never names** (WP-1342), the single fit's
    :func:`~rietx.refine._unsupported_phase_paths` across the stack: a
    parametric coefficient ``vars.X_j`` (WP-1325) drives a phase's cells in
    every subset pattern while its own name carries no phase, so a name
    prefix could neither hold it nor see it.  :func:`_only_unseen` decides
    over what each column reaches in **every** pattern, each entry judged
    where it lives: all, never any, the variable itself dropped first, and the
    phase's scale only where ``lineless`` (one set per pattern) puts the
    phase out of range wherever the scale lives (WP-1958).  ``absent``
    already holds every ``lineless`` phase.  ``models`` lets an instrument
    column be held where no pattern it reaches sees a phase (WP-2049).
    ``instrument_absent`` replaces ``absent`` for that question alone: the
    stage-start hold passes ``lineless``, the collapse passes
    ``refine._peak_columns_flat_at_answer``'s reading per pattern.
    """
    if not any(absent):
        return []
    reach = _joint_column_reach(mtable) if reach is None else reach
    return [p for p in mtable.free_paths
            if _only_unseen(mtable, reach.get(p, [p]), absent, lineless, models,
                            instrument_absent)]


def _hold_unsupported_phases_multi(models, mtable,
                                   reach: dict[str, list[str]] | None = None,
                                   sigma: float | None = PHASE_SUPPORT_SIGMA,
                                   prior: list[np.ndarray] | None = None,
                                   seeded_phases: Iterable[int] = (),
                                   tried: Iterable[str] = ()
                                   ) -> tuple[list[str], list[set[int]]]:
    """Hold what :func:`_unsupported_paths_multi` finds; returns the columns
    and, per pattern, the phases judged unseen (the width-twin hold's
    ``unseen``, ``refine._hold_unsupported_phases``' third answer).

    A caller recording the hold's reach reads :func:`_joint_column_reach`
    first and passes it in, because the reach is only readable while the
    columns are still free (``refine._hold_unsupported_phases``' rule).
    ``sigma`` is :func:`_joint_unsupported_phases`' own.  A phase with no
    reflection in a pattern's range is held there whatever ``sigma`` says,
    its scale included (WP-1958, ``refine._unsupported_phase_paths``).

    ``prior`` is the previous stage's :func:`_joint_answer_significance`, one
    vector per pattern, read beside the screen: a phase under the threshold
    by either is unseen there (``refine._hold_unsupported_phases``' rule,
    WP-1523).  A phase in ``seeded_phases`` drops its prior in every
    pattern, since the seed moved it off the values the reading was taken
    at.

    ``tried`` is what the previous stage's answer held.  An instrument column
    there reaching the pattern through phase peaks alone is held from this
    stage's start wherever every phase it reaches is unseen, the single
    runner's WP-2049 prior (``refine._unsupported_phase_paths``).  Without
    it each stage chased the noise with the widths and put them back again:
    on two copies of #481's seed-107 blank frame the ``profile`` stage took
    402 evaluations, against 19 for the single fit of one copy.
    """
    lineless = _joint_lineless_phases(models)
    support = None
    if sigma is not None and prior is not None:
        support = [_start_support(screen, p, set(t.moving_paths), seeded_phases)
                   for screen, p, t in zip(_joint_screen(models, mtable), prior,
                                           mtable.tables, strict=True)]
    absent = [a | n for a, n in zip(
        _joint_unsupported_phases(models, mtable, sigma, support),
        lineless, strict=True)]
    # the instrument's peak-only columns only where every phase is out of
    # range: a significance hold of them waits for the answer (WP-2049,
    # ``refine._unsupported_phase_paths``)
    flat_scales = _joint_flat_scales(models, mtable, lineless)
    held = _unsupported_paths_multi(mtable, absent, reach, flat_scales,
                                    models, instrument_absent=lineless)
    tried = set(tried) - set(held)
    if tried and any(absent):
        reach = _joint_column_reach(mtable) if reach is None else reach
        held = held + [p for p in mtable.free_paths if p in tried and _only_unseen(
            mtable, reach.get(p, [p]), absent, flat_scales, models,
            instrument_absent=absent)]
    if held:
        mtable.set_vary(held, False)
    return held, absent


def _hold_width_twins_multi(mtable, unseen: list[set[int]]
                            ) -> tuple[list[str], dict[str, list[str]]]:
    """``refine._hold_width_twins`` across the stack (WP-2002): one test over
    every pattern's sums, since a shared specimen width ties them, so one
    pattern whose instrument width is held pins the rest."""
    names = mtable.free_paths
    flats = _width_twin_flats(
        [(table, np.asarray(mtable.col_map(h), dtype=np.intp), unseen[h])
         for h, table in enumerate(mtable.tables)], len(names))
    if not flats:
        return [], {}
    held = [names[c] for c in flats]
    mtable.set_vary(held, False)
    return held, {names[c]: [names[k] for k in ks] for c, ks in flats.items()}


#: ``phases.i.scale``: the one entry a column must move, and nothing else, to
#: be phase ``i``'s own scale (``refine._own_scale_is_free``'s test).
_SCALE_PATH = re.compile(r"^phases\.(\d+)\.scale$")


def _scale_b_probe_multi(models, mtable, phases: set[int] | None = None,
                         weights: list[float] | None = None
                         ) -> tuple[dict[int, float], dict[int, list[str]]]:
    """The single fit's scale-B probe (``refine._scale_b_separation``) over
    every pattern at once (WP-1534).

    A phase's scale is per pattern and its displacement parameters are
    shared, so the question is whether some combination of its scales can be
    imitated by its displacement columns across all the patterns stacked:
    the smallest angle between the two spans
    (``refine._column_separation``).  One pattern reduces to the single
    fit's reading.  A joint column is the phase's displacement column only
    where it is one in **every** pattern it reaches (all, never any), and
    the same rule picks the phase's scale columns: a scale shared across
    patterns (``Declaration.shared``) is **one** column on every pattern
    it reaches, never one per pattern.  Each pattern's rows carry its
    weight's √w_h, as the joint residual's do.  Returns the separations and,
    per phase, the joint column names a hold would take.
    """
    reach = [t.column_reach() for t in mtable.tables]
    disp = [_displacement_columns(t, r) for t, r in zip(mtable.tables, reach,
                                                        strict=True)]
    names = mtable.free_paths
    owner: dict[int, set[int] | None] = {}
    scale_owner: dict[int, set[int] | None] = {}
    on: dict[int, set[int]] = {}
    for h, table in enumerate(mtable.tables):
        local = {p: ip for ip, cols in disp[h].items() for p in cols}
        for c, k in enumerate(mtable.col_map(h)):
            k = int(k)
            path = table.free_paths[c]
            ip = local.get(path)
            seen = owner.get(k, set())
            owner[k] = None if (seen is None or ip is None) else seen | {ip}
            moved = [q for q in reach[h].get(path, [path])
                     if not is_variable_path(q)]
            m = _SCALE_PATH.match(moved[0]) if len(moved) == 1 else None
            seen = scale_owner.get(k, set())
            scale_owner[k] = (None if (seen is None or m is None)
                              else seen | {int(m.group(1))})
            on.setdefault(k, set()).add(h)
    columns: dict[int, list[int]] = {}
    for k, ips in owner.items():
        if ips is not None and len(ips) == 1:
            columns.setdefault(next(iter(ips)), []).append(k)
    scale_cols: dict[int, list[int]] = {}
    for k, ips in scale_owner.items():
        if ips is not None and len(ips) == 1:
            scale_cols.setdefault(next(iter(ips)), []).append(k)
    if phases is not None:
        columns = {ip: c for ip, c in columns.items() if ip in phases}
    theta = mtable.x0()
    values = mtable.decode(theta)
    w = [1.0] * len(models) if weights is None else weights
    inv = [math.sqrt(wh) / np.asarray(m.sigma, dtype=np.float64)
           for m, wh in zip(models, w, strict=True)]
    out: dict[int, float] = {}
    for ip in sorted(columns):
        if ip not in scale_cols:
            continue
        base = [np.asarray(m.phase_component(ip, v), dtype=np.float64) * f
                for m, v, f in zip(models, values, inv, strict=True)]
        scales = [np.concatenate([b if g in on[k] else np.zeros_like(b)
                                  for g, b in enumerate(base)])
                  for k in sorted(scale_cols[ip])]
        stepped = []
        for k in sorted(columns[ip]):
            th = theta.copy()
            th[k] += SCALE_B_STEP
            moved = mtable.decode(th)
            stepped.append(np.concatenate(
                [np.asarray(m.phase_component(ip, v), dtype=np.float64) * f - b
                 for m, v, f, b in zip(models, moved, inv, base, strict=True)]))
        r = _column_separation(scales, stepped)
        if r is not None:
            out[ip] = r
    return out, {ip: [names[k] for k in sorted(c)] for ip, c in columns.items()}


def _hold_scale_b_ridges_multi(models, mtable, phases: set[int] | None = None,
                               weights: list[float] | None = None
                               ) -> tuple[list[str], dict[int, float]]:
    """Hold every phase's displacement columns where
    :func:`_scale_b_probe_multi` reads under ``SCALE_B_SEPARATION_FLOOR`` —
    ``refine._hold_scale_b_ridges`` for a joint fit.  Never released at the
    answer: it rests on the frozen reflection lists."""
    separation, columns = _scale_b_probe_multi(models, mtable, phases, weights)
    ridged = {ip: r for ip, r in separation.items() if r < SCALE_B_SEPARATION_FLOOR}
    held = [c for ip in sorted(ridged) for c in columns[ip]]
    if held:
        mtable.set_vary(held, False)
    return held, ridged


def _rehold_multi(models, mtable, held: list[str],
                  start_values: list[dict[str, float]],
                  held_reach: dict[str, list[str]] | None = None,
                  reach: dict[str, list[str]] | None = None,
                  sigma: float | None = PHASE_SUPPORT_SIGMA,
                  support: list[np.ndarray] | None = None
                  ) -> tuple[list[str], list[str]]:
    """The post-solve half of the rule, for the joint path.

    Same two answers as the single-pattern runner: a held phase that has
    appeared is released, and one that collapsed while solving is put back
    where the stage found it and held.  One extra solve covers both, and there
    is never a third.

    **Columns, never names**, for the release as for the hold (WP-1342):
    ``held_reach`` is the hold's own record, read while the columns were in θ,
    and a held column is released once **any** phase it moves is seen again
    (``refine._released_phases``' rule) — read off its name alone a
    parametric coefficient would be released the moment it was held, its
    name carrying no phase.  ``reach`` is :func:`_joint_column_reach` of the
    free columns as the solve left them, read by the caller (who records the
    collapsed columns' reach from it) or here.  ``support`` is
    :func:`_joint_answer_significance` at the answer, the one measurement both
    questions read; ``None`` reads the screen.
    """
    # one measurement, two questions — the release and the collapse are
    # complementary readings of the same joint support test, at the plan's
    # threshold (``sigma``, WP-2002 B1; ``None`` releases and restores nothing)
    # a phase with no line in range stays held whatever ``sigma`` says: its
    # count is frozen with the stage's windows (WP-1958)
    lineless = _joint_lineless_phases(models)
    absent = [a | n for a, n in zip(
        _joint_unsupported_phases(models, mtable, sigma, support),
        lineless, strict=True)]
    flat_scales = _joint_flat_scales(models, mtable, lineless)
    held_set = set(held)
    held_reach = held_reach or {}
    released = [p for p in held
                if not _only_unseen(mtable, [p, *held_reach.get(p, ())], absent,
                                    flat_scales, models)]
    # the single runner's test, per pattern: a shared column is then held
    # only if it is flat in every pattern that carries it, so one pattern
    # with peaks left in its residual keeps it free (``_unseen``, all, never any)
    instrument_absent = [
        a if _peak_columns_flat_at_answer(m, t, a, n) else set()
        for a, n, m, t in zip(absent, lineless, models, mtable.tables, strict=True)]
    collapsed = [p for p in _unsupported_paths_multi(mtable, absent, reach,
                                                     flat_scales, models,
                                                     instrument_absent)
                 if p not in held_set]
    if collapsed:
        for h, table in enumerate(mtable.tables):
            by_path = {e.path: e for e in table.entries}
            bare_paths = [b for scoped in collapsed
                          if (b := mtable._unscope(h, scoped)) is not None
                          and b in by_path]
            for bare in bare_paths:
                by_path[bare].value = start_values[h][bare]
            # the single runner's rule: a composed body turn lives in its
            # anchor, so the anchor is restored with the zero (WP-1805)
            table.restore_body_anchors(bare_paths)
            table.refresh_ties()
        mtable.set_vary(collapsed, False)
    if released:
        mtable.set_vary(released, True)
    return released, collapsed


def _flat_moments_multi(models, mtable, candidates: list[str] | None = None
                        ) -> tuple[list[str], dict[str, np.ndarray]]:
    """Moment directions flat in **every** pattern that carries them (#600).

    The joint form of :func:`rietx.refine._flat_moment_paths`, and the
    intersection for the reason :func:`_unseen` takes one for a shared entry:
    a direction one pattern can see is not flat, because the joint fit
    sees it through that pattern.  An X-ray pattern does not see a moment
    at all — its modulus response is exactly zero, so the per-pattern probe
    calls every direction flat there — and so leaves the neutron patterns'
    answer unchanged, which is the case the issue measured (a cubic collinear
    ferromagnet whose polar and azimuth came back at ±1.4e9 and ±1.5e10 rad
    with nothing held).

    Moment DOFs are structural, so they are shared and their scoped name is
    the bare one.  A flat *combination* (#599) carries the axis it turns
    about; one is kept only where every pattern that names an axis names
    the same one, since turning the moment about an axis one pattern does
    not find flat would move what that pattern sees.
    """
    flat_sets: list[set[str]] = []
    carried: list[set[str]] = []
    axes: dict[str, np.ndarray] = {}
    disagree: set[str] = set()
    for model, table in zip(models, mtable.tables, strict=True):
        names = {e.path for e in table.entries}
        asked = (None if candidates is None
                 else [p for p in candidates if p in names])
        # by name: the joint turn and records do not yet write through a
        # caller's variable (#1576 Q6's hold fix is the single path's)
        flat, found = _flat_moment_scan(model, table, asked,
                                        through_variables=False)
        flat_sets.append(set(flat))
        carried.append(names)
        for base, axis in found.items():
            if base in axes and abs(float(axes[base] @ axis)) < 1.0 - 1e-6:
                disagree.add(base)
            axes.setdefault(base, axis)
    pool = (mtable.free_paths if candidates is None else candidates)
    joint = [p for p in pool
             if any(p in names for names in carried)
             and all(p in flat for flat, names in zip(flat_sets, carried,
                                                       strict=True)
                     if p in names)]
    for base in disagree:
        axes.pop(base, None)
        joint = [p for p in joint if p != f"{base}.dof2"]
    axes = {b: a for b, a in axes.items() if f"{b}.dof2" in joint}
    return joint, axes


def _sees_moment(model, values: dict[str, float], base: str) -> bool:
    """Whether this pattern responds to the site's modulus at all.

    Deliberately its own, coarser test (a 10 % modulus step, exact ``!=``)
    beside :func:`rietx.refine._onto_flat_meridian`'s zero-response refusal:
    it only decides which patterns are *asked* for a turn.  One that sees
    the moment and refuses the turn vetoes it everywhere, the safe direction
    — turning what one pattern cannot reproduce would move what it sees.
    """
    v = dict(values)
    v[f"{base}.dof0"] = values[f"{base}.dof0"] + 0.1 * max(
        abs(values[f"{base}.dof0"]), 1e-6)
    return bool(np.any(np.asarray(model.evaluate(v), dtype=np.float64)
                       != np.asarray(model.evaluate(values), dtype=np.float64)))


def _turn_flat_axes_multi(models, mtable, axes: dict[str, np.ndarray]
                          ) -> list[str]:
    """Turn each site in ``axes`` onto its flat meridian; returns the turned.

    The joint :func:`rietx.refine._turn_onto_meridians`, and the one place a
    flat combination's moment is turned on this path (review of #624 item 1:
    every hold turns before it holds).  A turn is kept only when it
    reproduces **every** pattern, then written into every table —
    the DOF is shared, so each table holds a copy.  A site whose turn is
    refused is left where it is and is absent from the answer (``[]`` sites
    are keyed ``phases.i.atoms.j``, the key ``StageResult`` uses).
    """
    turned: list[str] = []
    if not axes:
        return turned
    # per table, from each table's own entries: ``mtable.x0()`` is the cache
    # the stage started from, and a turn after the solve (a release, a
    # collapse restore) must read the answer's polar angle, scale and
    # background, not the ones the stage began at (review of #655 item 1)
    values = [t.decode(t.x0()) for t in mtable.tables]
    for base, axis in axes.items():
        # asked of the patterns that see the moment: one that does not
        # (an X-ray pattern, a zero modulus response) cannot measure the
        # turn against a modulus scale, and cannot see it either
        turns = [_onto_flat_meridian(m, v, base, axis)
                 for m, v in zip(models, values, strict=True)
                 if f"{base}.dof2" in v and _sees_moment(m, v, base)]
        if not turns or any(t is None for t in turns) or not all(
                np.allclose(t, turns[0], rtol=0.0, atol=1e-9) for t in turns):
            continue
        for table in mtable.tables:
            by_path = {e.path: e for e in table.entries}
            if f"{base}.dof2" in by_path:
                by_path[f"{base}.dof1"].value = turns[0][0]
                by_path[f"{base}.dof2"].value = turns[0][1]
                table.refresh_ties()
        turned.append(_site(base))
    mtable._rebuild_columns()
    return turned


def _axes_in_crystal_axes(mtable, axes: dict[str, np.ndarray]
                          ) -> dict[str, list[float]]:
    """``{site: axis in crystal-axis components}``, the record's form.

    The moment frames are structural, so every table that carries a site
    carries the same one; the first is read.
    """
    out: dict[str, list[float]] = {}
    for base, axis in axes.items():
        for table in mtable.tables:
            frame = table.moment_frames().get(_site(base))
            if frame is not None:
                out[_site(base)] = _axis_in_crystal_axes(axis, frame)
                break
    return out


def _hold_flat_moments_multi(models, mtable
                             ) -> tuple[list[str], dict[str, list[float]],
                                        list[str]]:
    """Hold what :func:`_flat_moments_multi` finds.

    The single-pattern :func:`rietx.refine._hold_flat_moments`, jointly,
    with its triple: what it held, the flat axis of every site held as a
    combination (crystal-axis components), and which of those it turned
    (:func:`_turn_flat_axes_multi`) before holding the azimuth.
    """
    held, axes = _flat_moments_multi(models, mtable)
    found = _axes_in_crystal_axes(mtable, axes)
    turned = _turn_flat_axes_multi(models, mtable, axes)
    if held:
        mtable.set_vary(held, False)
    return held, found, turned


def _rehold_flat_moments_multi(models, mtable, moment_held: list[str],
                               start_values: list[dict[str, float]],
                               turned: list[str], reframed: list[str] | tuple[str, ...] = (),
                               start_frames: list[dict[str, np.ndarray]] | None = None
                               ) -> tuple[list[str], list[str],
                                          dict[str, list[float]], list[str]]:
    """The post-solve half of the moment hold, for the joint path.

    The single-pattern runner's readings of the answer: a held direction
    that is no longer flat is released, a free one that went flat while
    solving is put back where the stage found it and held, and a combination
    still held unturned — after a release, or because the stage-start turn
    was refused — is turned here (review of #624 item 1).  Returns
    ``(released, collapsed, axes found, sites turned here)``; a turn is a
    reason to solve again, as a release is.  Asked separately from
    :func:`_rehold_multi`, whose prefix test would release a direction for
    the wrong reason — a phase being visible says nothing about whether its
    moment direction is determined.

    The order differs from :meth:`JointRefinement.fit`'s single-
    pattern counterpart on one point, kept on purpose: the phase re-hold
    (:func:`_rehold_multi`) has already run ``set_vary`` when this scans, so
    the moment directions of a phase it just released are scanned as free —
    and, if flat, restored and held, where the single path leaves them free
    for the second solve.
    """
    released: list[str] = []
    late_axes: dict[str, np.ndarray] = {}
    if moment_held:
        still, still_axes = _flat_moments_multi(models, mtable, moment_held)
        released = [p for p in moment_held if p not in set(still)]
        late_axes = {b: a for b, a in still_axes.items()
                     if (_site(b) not in turned or _site(b) in reframed)
                     and f"{b}.dof2" in still}
    collapsed, collapse_axes = _flat_moments_multi(models, mtable)
    if collapsed:
        # each table's DOFs back in the frames its start values were taken
        # in, and a frame rebuilt at the answer rebuilt at the values
        # restored (``ParameterTable.restore_stage_start``; review of #1908)
        frames = start_frames or [{} for _ in mtable.tables]
        moved = False
        for h, table in enumerate(mtable.tables):
            own = {e.path for e in table.entries}
            moved = bool(table.restore_stage_start(
                start_values[h], [p for p in collapsed if p in own],
                frames[h])) or moved
        if moved:
            mtable._rebuild_columns()
            mtable.push_moment_frames(models)
    axes = {**late_axes, **{b: a for b, a in collapse_axes.items()
                            if f"{b}.dof2" in collapsed}}
    found = _axes_in_crystal_axes(mtable, {**late_axes, **collapse_axes})
    turned_now = _turn_flat_axes_multi(models, mtable, axes)
    if collapsed:
        mtable.set_vary(collapsed, False)
    if released:
        mtable.set_vary(released, True)
    return released, collapsed, found, turned_now


def _reframe_at_answer_multi(models, mtable, moment_held: list[str]) -> list[str]:
    """:func:`rietx.refine._reframe_at_answer`, jointly: every pattern's
    moment frames rebuilt at the answer's cell before the answer's moment
    questions, pushed to its model.  Returns the atom base paths reframed;
    any is a reason to solve again."""
    if not _asks_moment_angle(mtable.free_paths, moment_held):
        return []
    moved = mtable.reframe_moments_at_values()
    if moved:
        mtable.push_moment_frames(models)
    return moved


def _restore_stage_start(models, mtable, start_values: list[dict[str, float]],
                         start_frames: list[dict[str, np.ndarray]]) -> None:
    """Every pattern's table back at the values its stage started from
    (WP-2048), the collapse's restore applied to every path: each table's own
    entries, its body anchors and its ties, then the combined columns.  The
    moment frames go back with the values, pushed to each model, since an
    answer's reframe (:func:`_reframe_at_answer_multi`) replaced them and the
    DOFs are numbers in the start's (review of #1908)."""
    moved = False
    for h, table in enumerate(mtable.tables):
        own = {e.path for e in table.entries}
        paths = [p for p in start_values[h] if p in own]
        moved = bool(table.restore_stage_start(start_values[h], paths,
                                               start_frames[h])) or moved
    mtable._rebuild_columns()
    if moved:
        mtable.push_moment_frames(models)


def _put_back_multi(models, mtable, fit_starts: list[tuple], held: list[str],
                    reach: dict[str, list[str]]) -> list[str]:
    """Every ``held`` column back where the fit began, in each pattern's own
    table (``ParameterTable.put_back``, WP-1301).  ``held`` belongs to phases no
    pattern that carries the column can see.  A column moving a scale stays,
    the single runner's rule (``refine._without_scales``).  Returns the columns
    that had moved."""
    held = [p for p in held
            if not any(q.endswith(".scale") for q in (p, *reach.get(p, ())))]
    moved: set[str] = set()
    for h, table in enumerate(mtable.tables):
        own = {e.path for e in table.entries}
        paths = {b: p for p in held
                 if (b := mtable._unscope(h, p)) is not None and b in own}
        moved.update(paths[b] for b in table.put_back(fit_starts[h], paths))
    if moved:
        mtable._rebuild_columns()
        mtable.push_moment_frames(models)
    return [p for p in held if p in moved]


def _solved_twice(first: StageResult, second: StageResult) -> StageResult:
    """The record of a last stage solved again after a phase was put back
    (:func:`_put_back_multi`): the answer's, with the work of both and what the
    first did before it, as ``Refinement._solve_again`` joins them."""
    counts = ("n_iterations", "n_constraint_truncations",
              "n_degenerate_cell_probes", "n_lapack_fallbacks")
    return second.model_copy(update={
        "cost_initial": first.cost_initial,
        **{c: getattr(first, c) + getattr(second, c) for c in counts},
        "seeded": first.seeded, "tied": {**first.tied, **second.tied},
        "strain_start_moved": {**second.strain_start_moved,
                               **first.strain_start_moved},
        "fixed": list(dict.fromkeys([*first.fixed, *second.fixed])),
        "collapsed": list(dict.fromkeys(
            [p for p in first.collapsed if p not in second.freed]
            + second.collapsed))})


def _reset_cell_runaway_multi(mtable, start_values: list[dict[str, float]]
                              ) -> list[tuple[str, float, float]]:
    """:func:`~rietx.refine.reset_cell_runaway`, extended to the joint runner
    (review of #385 finding 2; WP-2002, B8): same shape as
    :func:`_rehold_multi` above, called the same way, after the same
    ``mtable.commit``.  Values only: the caller holds what this put back.

    A shared cell parameter is a genuinely separate :class:`Entry` in every
    pattern's own :class:`~rietx.params.vector.ParameterTable` —
    :meth:`~rietx.params.multi.MultiParameterTable.commit` writes the same
    combined-θ value into each one, never a single shared object — so every
    table's own entries are restored and its own ties refreshed individually.
    **Which phases** is asked of every pattern first and applied to all of
    them: a per-pattern cell parameter escaping in one table puts back the
    phase's shared parameters too, and restoring them in that table alone
    would leave one shared column holding two values.
    What changes for the *report*: a shared path's solved and start values are
    identical in every pattern by construction, so it is named once under
    its bare (shared) path rather than once per pattern; a per-pattern path
    is scoped (``pattern.h.…``) and is never shared with another table, so it is
    never deduplicated.
    """
    escaped = [_escaped_cell_paths(table, start_values[h])
               for h, table in enumerate(mtable.tables)]
    phases = {p.split(".")[1] for paths in escaped for p in paths}
    if not phases:
        return []
    seen: dict[str, CellReset] = {}
    for h, table in enumerate(mtable.tables):
        for c in _restore_phase_cells(table, start_values[h], phases, escaped[h]):
            scoped = mtable._canonical(h, c[0])
            seen.setdefault(scoped, CellReset(scoped, c[1], c[2],
                                              escaped=c.escaped))
    return list(seen.values())


def _vars_driven_cell_escapes_multi(mtable, start_values: list[dict[str, float]]
                                    ) -> list[tuple[str, list[str]]]:
    """:func:`~rietx.refine._vars_driven_cell_escapes` for the joint runner
    (WP-2028): a cell a free ``vars.`` column drives outside its window,
    named and never reset, for that function's reasons.

    :func:`_reset_cell_runaway_multi` reads free cell columns, so a cell that
    is a dependent of a ``vars.`` coefficient (a WP-1325 parametric target,
    set per pattern through ``pattern.h.`` rows) walks past it unseen.  Each
    pattern's table is asked with its own start values, and a dependent is
    spelled as the joint result spells it (bare if shared, ``pattern.h.``
    otherwise).  A coefficient is one shared column, so a driver is one row
    however many patterns it reaches, its dependents merged.
    """
    merged: dict[str, list[str]] = {}
    for h, table in enumerate(mtable.tables):
        for driver, escaped in _vars_driven_cell_escapes(table, start_values[h]):
            row = merged.setdefault(mtable._canonical(h, driver), [])
            for dependent in escaped:
                scoped = mtable._canonical(h, dependent)
                if scoped not in row:
                    row.append(scoped)
    return list(merged.items())


#: A keyword the joint call took before v1.14, answered with what replaced it
#: (WP-2300; "Rename, with refusal", the maintainer, 2026-11-23).
_RETIRED_KEYWORDS: dict[str, str] = {
    "sharing": ("replaced in v1.14 by declare=rx.Declaration(per_pattern=[...], "
                "shared=[...]); SharingMap's per_histogram is per_pattern"),
    "parametric": "moved in v1.14 into declare=rx.Declaration(parametric=[...])",
}


def _joint_declaration(declare) -> Declaration:
    """``declare`` as a :class:`Declaration`, the empty one when ``None``."""
    if declare is None:
        return Declaration()
    if not isinstance(declare, Declaration):
        raise _not_a_declaration(declare,
                                "rx.Declaration(per_pattern=[...], shared=[...])")
    return declare


def _hold_declared(mtable: MultiParameterTable, declare: Declaration) -> None:
    """Check ``declare``'s globs and hold its ``held`` paths in every pattern.

    A hold is :class:`~rietx.params.vector.Entry`'s ``held`` mark, the one
    :meth:`Refinement.hold <rietx.refine.Refinement.hold>` sets, so a plan's
    glob cannot free the row and the stage records it on
    ``StageResult.blocked_by_hold``.  Every pattern's copy is held, a shared
    row's included, so the column never forms.  A rigid body's rows are
    refused as the single fit refuses them, since holding some of a body's
    atoms would be a partial hold.
    """
    known = {e.path for table in mtable.tables for e in table.entries}
    targets = [d.target for d in declare.parametric if d.target is not None]
    mtable.refuse_numbered([*declare.per_pattern, *declare.shared, *declare.held],
                           past_end=True)
    held = _check_declaration(declare, known, mtable.instruments[0],
                              "refine_joint", targets=targets, stacklevel=5,
                              variables_known=True)
    if not held:
        return
    for table in mtable.tables:
        if owned := sorted(set(table.body_rows()).intersection(held)):
            raise ValueError(
                f"refine_joint: cannot hold {owned[0]!r}, which a rigid body "
                "places; hold the body's own origin, rotation and torsions")
        table.set_held(sorted(held.intersection(e.path for e in table.entries)), True)
    mtable._rebuild_columns()


def _compile_pattern(h: int, n: int, structure, instrument, data, **kw):
    """``refine._compile_for`` for pattern ``h`` of ``n``, a refusal named.

    A compiler's refusal (an all-zero ``ProfileTOF``, a negative variance law,
    a window holding no channel) is about one (pattern, instrument) pair, and a
    joint fit holds several, so the message gains the pattern's address and
    keeps the compiler's own words verbatim, the original chained as
    ``__cause__``.
    """
    try:
        return _compile_for(structure, instrument, data, **kw)
    except ValueError as exc:
        raise ValueError(f"JointRefinement.fit(), pattern {h} of {n}: "
                         f"{exc}") from exc


def _refuse_sigma_less_banks(data: list[PatternData],
                             weights: list[float] | None) -> None:
    """A time-of-flight bank with no esd column, in a joint fit (T-5).

    The banks' χ² are summed with unit weights, each point weighted by 1/σ²
    from the file's propagated counting statistics: the default in GSAS-II and
    FullProf (equal ``W_PAT``), each program's documented default being in
    ``docs/practice.md`` ("Several time-of-flight banks in one fit").  So the inter-bank balance *is*
    the σ column.  A bank without one falls back to √max(y, 1), which on
    vanadium-normalised data is a number in the units the normalisation chose:
    on the HRPD banks it moved the 30° bank's share of the Bragg weight from
    about 1 % to 14-16 % (measured 2026-11-06).  One bank alone is
    weighted the same way and is not refused: a single pattern's weights
    scale its esds by one factor, the reduced χ², and rank nothing against
    anything else.  A caller who passes ``weights`` has stated the balance and
    is not refused either; the weights are recorded in provenance.
    """
    if weights is not None or len(data) < 2:
        return
    bare = [h for h, d in enumerate(data) if d.axis == "tof" and d.sigma is None]
    if not bare:
        return
    raise ValueError(
        f"JointRefinement.fit(): pattern"
        f"{'' if len(bare) == 1 else 's'} {', '.join(str(h) for h in bare)} "
        f"{'is a' if len(bare) == 1 else 'are'} time-of-flight bank"
        f"{'' if len(bare) == 1 else 's'} with no esd column. A joint fit "
        f"weights each point by 1/σ² and sums the banks' χ², so σ is what "
        f"balances one bank against another; the √y fallback on normalised "
        f"data would make that balance depend on how each bank was "
        f"normalised rather than on the counts it holds. Read the bank with "
        f"its esd column (a GSAS reader returns None when every esd is 0), or "
        f"pass weights= to state the balance yourself.")


_PATTERN_INDEX = re.compile(r"\bpattern([ .])(\d+)\b")
_FIRST_CLAUSE = re.compile(r";\s|\.(?:\s|$)")


def _refit_refusal_reason(exc: BaseException, keep: Sequence[int]) -> str:
    """Why a leave-one-out refit was refused, in the caller's terms (#2018 round 6).

    The refusal was raised over the shortened list, so its ``pattern N`` and
    ``pattern.N.`` name the refit's patterns: each is mapped back through
    ``keep`` to the caller's index.  Only the first clause is quoted (up to
    the first ``;`` or sentence end): that is the reason; what follows is
    advice addressed to a refit the caller does not run, and acting on it in
    the caller's own fit would change a fit that ran.
    """
    text = str(exc).strip()
    cut = _FIRST_CLAUSE.search(text)
    if cut is not None:
        text = text[:cut.start()]
    return _PATTERN_INDEX.sub(
        lambda m: f"pattern{m.group(1)}{keep[int(m.group(2))]}"
        if int(m.group(2)) < len(keep) else m.group(0), text)


def _declaration_of(sharing) -> Declaration:
    """The :class:`Declaration` a table's :class:`SharingMap` was built from."""
    return Declaration(per_pattern=list(sharing.per_histogram),
                       shared=list(sharing.shared))


def _globs(paths: "list[str] | str") -> list[str]:
    return [paths] if isinstance(paths, str) else list(paths)


def _column_starts(mt, keep: list[int]) -> list[Structure]:
    """Copies of the kept patterns' structures that a :class:`JointRefinement`
    over those patterns reads as the joint answer.

    Each copy holds a shared size in its own pattern's unit (WP-1131, T-5c),
    but a constructor reads every start's shared size in the **column's**
    unit and multiplies it by its pattern's factor.  Handed the copies as they
    stand, it would scale them twice, then refuse them as starts that
    disagree.  So each shared size is put back into the unit of the column
    the new list will have: a bank's K/L whenever a bank is kept, else
    the first kept scan's.  Every copy gets the one value, its window and the
    column's unit name, which the constructor renames per arm.

    The copies drop a standard's certificate (WP-2358).  With it the
    constructor would write the size again on those copies whose value still
    matches their own record, a last digit from the others, and refuse them.
    """
    starts = [copy.deepcopy(mt.structures[h]) for h in keep]
    for start in starts:
        for phase in start.phases:
            phase._own_width = None
    paths = sorted(set().union(*(set(sc) for sc in mt.value_scales)))
    if not paths:
        return starts
    ins = [mt.instruments[h] for h in keep]
    factors = size_value_scales(starts[0], ins, mt.sharing)[0]
    bank = any(getattr(i.source, "kind", None) == "neutron_tof" for i in ins)
    for path in paths:
        _, ip, term = path.split(".")
        first = getattr(starts[0].phases[int(ip)], term)
        f = factors.get(path, 1.0)
        value, lo, hi = first.value / f, first.min / f, first.max / f
        unit = BANK_SIZE_UNITS[term] if bank else first.unit
        for start in starts:
            param = getattr(start.phases[int(ip)], term)
            param.min, param.max = -math.inf, math.inf
            param.value = value
            param.min, param.max = lo, hi
            param.unit = unit
    return starts


def _pattern_covariance(stderr, corr, discarded, cols):
    """One pattern's part of the joint solve's ``(stderr_internal, correlation,
    discarded_subspace)``: its columns ``cols`` (``MultiParameterTable.col_map``),
    each part ``None`` where the solve has none.

    A block of the joint covariance, so an esd read from it is marginal over
    the other patterns' own columns, as every esd the joint result prints is.
    """
    return (None if stderr is None else stderr[cols],
            None if corr is None else corr[np.ix_(cols, cols)],
            None if discarded is None else discarded.take(cols))


def _bare_angle_tests(view: RefinementResult, h: int) -> RefinementResult:
    """``view`` with its last stage's moment-angle tests named as pattern ``h``
    names its own rows.

    The moment arm asks the covariance's result which angles left it
    (:func:`~rietx.report.magnetic.stationary_angle_paths`), in bare paths, and
    a view's stage records keep the joint spelling.
    """
    tests = view.stages[-1].moment_angle_tests if view.stages else None
    prefix = f"pattern.{h}."
    if not any(p.startswith(prefix) for t in tests or () for p in t.paths):
        return view
    last = view.stages[-1].model_copy(update={"moment_angle_tests": [
        t.model_copy(update={"paths": [p.removeprefix(prefix) for p in t.paths]})
        for t in tests]})
    return view.model_copy(update={"stages": [*view.stages[:-1], last]})


def _shift_from_answer(answer, turns: dict[str, float], path: str,
                       now: float, was: float) -> float:
    """How far a refit that started at the joint answer moved the shared ``path``.

    ``answer`` is the joint fit's table, ``turns`` the refit's
    ``ParameterTable.turns_since`` it, ``now`` and ``was`` the row's value in
    the refit and in the joint fit.  A site DOF or a body origin's is the step
    from where its own fit began, so in the refit it is already the shift: less
    the joint fit's whole step, a coordinate three patterns agree on read 27
    joint esds (WP-2418).  A body's turn is zeroed at every commit and read off
    its record.  An angle is compared modulo its whole turn (#604, WP-1814).
    Anything else is a value, and the shift is the difference.
    """
    if path in turns:
        return turns[path]
    if path in answer.anchored_dof_paths:
        return now
    turn = (360.0 if path in answer.dihedral_paths
            else 2.0 * math.pi if path in answer.angle_dof_paths else None)
    return now - was if turn is None else math.remainder(now - was, turn)


def _refit_plan(plan: RefinementPlan, name: str, turn_on: Iterable[str], *,
                to_minimum: bool = False, **own) -> _RestartPlan:
    """One stage read against the fit ``plan`` ran, under what that fit ended
    on: its last stage's settings (``staged.refit_stage``) and its windows.
    ``to_minimum`` drops the shift test with the fit's ``ftol``."""
    return _RestartPlan(
        stages=[refit_stage(plan.run_stages()[-1], name, turn_on,
                            to_minimum=to_minimum, **own)],
        window_tol=plan.stage_window_tols()[-1],
        correlation_guard=plan.correlation_guard,
        phase_support_sigma=plan.phase_support_sigma,
        shift_over_esd_tol=None if to_minimum else plan.stage_shift_tols()[-1])


def _solved_statistics(patterns: Sequence[tuple], weights: Sequence[float],
                       n_free: int) -> Statistics:
    """Statistics on the χ² a joint solve minimises, Σ w_h·S_h over the patterns'
    data rows.

    Each pattern is ``(y_obs, y_calc, σ)``.  Its residual is √w_h·Δ/σ, as the
    solve scales it (``least_squares._multi_closures``), so ``chi2`` is the
    factor a joint esd carries.  ``esd_inflation``, its other factor, is read on
    Δ/σ without the weight, as the solve reads it
    (``least_squares._covariance_and_inflation``).  At unit weights these are
    ``result_.statistics``' own.
    """
    y_obs, y_calc, sigma = (
        np.concatenate([np.asarray(p[k], dtype=np.float64) for p in patterns])
        for k in range(3))
    root = np.concatenate([np.full(len(p[0]), math.sqrt(w))
                           for p, w in zip(patterns, weights, strict=True)])
    weighted = compute_statistics(y_obs, y_calc, sigma / root, n_free=n_free)
    return weighted.model_copy(update={"esd_inflation": compute_statistics(
        y_obs, y_calc, sigma, n_free=n_free).esd_inflation})


class JointRefinement:
    """Joint Rietveld refinement of a shared structure against several patterns.

    Parameters
    ----------
    structure
        The phases, which every pattern shares. A list gives each pattern its own
        starting values for the same phases and atoms. They are copied; the refined
        copies are ``fitted_structures``, one per pattern.
    instruments
        One instrument for each pattern, in the order :meth:`fit` takes the patterns.
        They are copied; the refined copies are ``fitted_instruments``.
    declare
        A ``Declaration`` of which parameters each pattern refines on its own, which
        they share, which are held and which an equation computes. ``None`` gives each
        pattern its own instrument, phase scales and preferred orientation, and shares
        the rest ([Shared parameters](joint.md#shared-parameters)).
    coordinates
        The ``CoordinateTable`` of each pattern's temperature, pressure or other
        coordinate, which the equations in ``declare`` read. ``None`` gives none, and an
        equation that needs one is then refused.
    variables
        Named quantities an equation or a restraint reads, as ``{name: Parameter}``,
        each refined as one value for every pattern under the path ``vars.<name>``. One
        that nothing names is refused. ``None`` declares none.
    backend
        What computes the derivatives, as for :class:`Refinement`.
    solver
        The driver, ``"lm"`` or ``"trf"``, as for :class:`Refinement`.
    **retired
        Takes no setting. It catches ``sharing=`` and ``parametric=``, which raise
        ``TypeError`` naming ``declare=``, and any other unknown keyword, which raises
        too.

    Notes
    -----
    ``instruments`` is one instrument per pattern.  ``declare`` (a
    :class:`~rietx.schemas.declaration.Declaration`, WP-2300) says, by glob,
    which parameters each pattern refines on its own (``per_pattern``), which
    are one value for every pattern (``shared``), which are held at the value
    the models carry (``held``) and which an equation computes
    (``parametric``).  Undeclared, an ``instrument.`` path, a ``.scale`` or a
    phase's preferred orientation (``preferred_orientation.*``, ``texture.*``)
    is per pattern and everything else is shared.  After :meth:`fit`,
    :attr:`fitted_structures`
    and :attr:`fitted_instruments` hold the per-pattern refined models (their
    shared parameters are identical; scale, preferred orientation, background,
    zero and resolution differ).

    ``structure`` may be a list, one per pattern (WP-1325): the same model
    with each pattern's own starting values, agreeing on every shared path
    (:class:`~rietx.params.multi.MultiParameterTable`).  ``declare.parametric``
    declares parameters as functions of each pattern's ``coordinates``
    (:class:`~rietx.schemas.parametric.ParametricEquation`,
    :class:`~rietx.schemas.parametric.CoordinateTable`); every refusal is
    made here, before any solve, and :attr:`parametric` holds the
    declarations as resolved.  The answer's coefficients are
    :attr:`RefinementResult.parametric
    <rietx.schemas.results.RefinementResult.parametric>`.

    ``variables`` (WP-1964) maps a name to an :class:`~rietx.schemas.common.Parameter`,
    each the shared column ``vars.{name}`` that ``basis="expression"``
    equations name in their text beside the coordinate columns.  One variable
    named by several equations is one column.  A stage whose glob reaches an
    expression's target frees the variables it names, bar one declared
    ``vary=False``, which stays fixed.  A variable that no expression and no restraint
    names is refused, and so is one a coordinate column shadows.
    """

    def __init__(self, structure: Structure | list[Structure],
                 instruments: list[Instrument], *,
                 declare: Declaration | None = None,
                 coordinates: CoordinateTable | None = None,
                 variables: dict[str, Parameter] | None = None,
                 backend: str = "numpy", solver: str = DEFAULT_SOLVER,
                 **retired):
        from .backend.api import check_backend

        refuse_retired("JointRefinement()", retired, _RETIRED_KEYWORDS)
        declare = _joint_declaration(declare)
        check_backend(backend)
        check_choice("solver", solver, SOLVERS)
        self._backend = backend
        self._solver = solver
        instruments = list(instruments)
        if len(instruments) < 1:
            raise ValueError("joint needs at least one instrument")
        # one structure for every pattern, or one per pattern (WP-1325); each
        # distinct one is a caller's statement and is judged as one
        starts = ([structure] * len(instruments) if isinstance(structure, Structure)
                  else list(structure))
        # twin sites meet the merge here, once per distinct structure so a
        # shared one stays shared, and are said on the first result (#1007)
        self._twin_findings: list[Diagnostic] = []
        sharing = SharingMap(per_histogram=list(declare.per_pattern),
                             shared=list(declare.shared))
        starts = _with_own_widths(starts, instruments, sharing)
        merged = {id(s): merge_site_twins(s, diagnostics=self._twin_findings)
                  for s in {id(s): s for s in starts}.values()}
        if _JUDGE_GROUPS.get():
            # a rigid body another fit left is this caller's statement here,
            # as in ``Refinement``: this object counts its atoms' sites afresh
            merged = {k: as_stated_bodies(s) for k, s in merged.items()}
        starts = [merged[id(s)] for s in starts]
        structure = (starts[0] if isinstance(structure, Structure) and len(merged) == 1
                     else starts)
        for start in {id(s): s for s in starts}.values():
            _judge_magnetic_groups(start)       # a caller's statement (issue #597)
        # No axis refusal here (T-5): ``MultiParameterTable`` registers a
        # bank's own DIFC/DIFA/TZERO/DIFB and ``ProfileTOF`` rows, as the single
        # table does.  The pair (this instrument against *this* pattern) is
        # checked at :meth:`fit`, where the pattern exists, by
        # :func:`~rietx.schemas.pattern.require_matched_axis` naming the
        # pattern.
        self.mtable = MultiParameterTable(
            structure, instruments, sharing=sharing,
            parametric=list(declare.parametric) or None,
            coordinates=coordinates, variables=variables)
        for placed, start in zip(self.mtable.structures, starts, strict=True):
            restate_own_width(placed, start)
        _hold_declared(self.mtable, declare)
        # a "centroid" phase shared in part has no one origin restraint:
        # refused here, before any stage runs (WP-2029)
        check_joint_origin_sharing(self.mtable.tables, self.mtable._canonical)
        # Resolve each pattern's specimen absorption (capillary µR or
        # flat-plate µt) from composition, exactly as the single-pattern path
        # does.  Without this a user who set ``capillary_radius_mm`` or
        # ``thickness_mm`` here would silently get no absorption correction and
        # no diagnostic saying so — the failure mode WP-0501's reporting exists
        # to prevent.  The dimensionless product is per *instrument* (each
        # pattern may be a different wavelength and geometry, hence a
        # different µ) but the composition is one model's, which is what makes
        # one loop correct; per-pattern starts share their sites, and each
        # pattern is resolved against its own.
        resolved = [_resolve_specimen_absorption(start, ins)
                    for start, ins in zip(starts, self.mtable.instruments, strict=True)]
        self._mu_r_source: list[str] = [src for src, _ in resolved]
        self._mu_r_skipped: list[str | None] = [why for _, why in resolved]
        #: λ per line as *declared*, per pattern, taken before any stage runs.
        #: The ``WAVELENGTH_CALIBRATION`` diagnostic reports the refined value
        #: against this, and it has to be snapshotted here: ``mtable`` writes
        #: refined values back into its own instrument copies at every stage, so
        #: by the time the result is built there is nothing left to compare to.
        self._declared_wavelengths: list[list[float]] = [
            _declared_wavelengths(ins) for ins in self.mtable.instruments]
        #: what the running fit says of a wavelength its calibration held, and a
        #: tube's fixed ones (``Refinement._tube_wavelength``)
        self._wavelength_note: Diagnostic | None = None
        self._tube_wavelength: frozenset[str] = frozenset()
        self.result_: RefinementResult | None = None
        #: the last fit's result, which :meth:`refit` restarts from and which
        #: a verb's edit leaves in place when it clears ``result_``
        #: (:meth:`_invalidate_fit`): the rows it refined and its mode,
        #: weights and closing stage, none of which a value or a hold changes
        self._restart_from: RefinementResult | None = None
        #: per pattern the phases the last fit's answer could not see, and what
        #: that was read on (:meth:`_reading_key`): a :meth:`refit` on the same
        #: starts from it, as ``Refinement.refit`` does
        self._read: tuple[str, list[set[str]]] = ("", [])
        #: each pattern's orbit split, given to a leave-one-out refit so it
        #: counts every site as the answer did; ``None`` decides them afresh
        self._orbit_splits: list | None = None
        #: each pattern's sites in the last answer, which the next fit counts
        #: alike while they stand there (``Refinement._answer_split``, WP-2418)
        self._answer_splits: list[dict] = []
        #: the fit window ``result_`` was fitted under, per pattern and on its
        #: own axis, which
        #: :meth:`refit` restarts it under (WP-2103); a saved result carries a
        #: scan's (:func:`_saved_windows`)
        self._fit_limits: list[tuple[float, float] | None] | None = None
        #: the plan and the patterns ``result_`` was fitted under, which a
        #: refit read against it runs under (:meth:`_run_refit`)
        self._answer_plan: RefinementPlan | None = None
        self._fit_data: list[PatternData] | None = None
        # a trial's own (:meth:`_trial`), empty on a fit a caller holds: the
        # rows its refits free, the compiles a Pawley block's intensities start
        # from, the fit's compiles whose windows it takes and whose σ, whether
        # its stages leave the support hold out, and when a refit knows its χ²
        # well enough
        self._trial_free: list[str] = []
        self._start_models: list | None = None
        self._answer_windows: list | None = None
        self._fitted_sigma: list[tuple] | None = None
        self._fit_holds_only = False
        self._profile_stop: ProfileStop | None = None
        self._models = None
        #: what :meth:`report` reads besides the models, per pattern, taken
        #: with the result it reports on (:meth:`_freeze_answer`)
        self._answer: list[dict] | None = None
        #: each pattern's ``instrument.profile.y`` as the last stage that
        #: refined it left it (``Refinement._fitted_y``)
        self._fitted_y: list[float | None] = [None] * self.n_patterns
        #: (stage name, each pattern's ``model.origin``) per solve of the last
        #: run, a stage that re-solved after a release listing both, the
        #: centroid rows ``ORIGIN_FIXED_ON_POLAR_AXIS`` words (WP-2029)
        self._origin_stages: list[tuple[str, list]] = []

    def _drain_twin_findings(self) -> list[Diagnostic]:
        """The ``SITE_TWINS_MERGED`` findings of construction, said once."""
        out, self._twin_findings = self._twin_findings, []
        return out

    @property
    def n_patterns(self) -> int:
        return self.mtable.n_patterns

    @property
    def parametric(self) -> list[ParametricEquation]:
        """The parametric declarations as resolved, reference and scale frozen.

        Resolved once, at construction, from the coordinates present then
        (WP-1325): pass these to a refit, or to a fit of a grown campaign,
        and every coefficient keeps its meaning — Φ is rebuilt from the stored
        reference and scale, never recomputed from whichever patterns are in
        it.  An ``expression`` equation (WP-1964) is listed as declared, in
        its place in the order given.  Empty when nothing was declared.
        """
        return list(self.mtable.declared)

    def preview_equations(self) -> list[EquationPreview]:
        """Every parametric equation evaluated at the start, with no fit (WP-1964).

        Per equation: the target's value at each pattern, the patterns where
        it is non-finite or outside the target's bounds, and the variables,
        coordinates and intermediates it resolved to.  The check to run before
        a long joint fit: a bad start shows here in milliseconds.
        """
        return self.mtable.preview_equations()

    @property
    def fitted_structures(self) -> list[Structure]:
        return self.mtable.structures

    @property
    def fitted_instruments(self) -> list[Instrument]:
        return self.mtable.instruments

    def parameters(self, mode: str | None = None) -> list[ParameterRow]:
        """Every parameter of the joint fit as data, held rows included (WP-2028).

        The counterpart of :meth:`Refinement.parameters
        <rietx.refine.Refinement.parameters>`, with the same
        :class:`~rietx.schemas.params.ParameterRow`, and of
        ``result_.parameters``, which lists only what a fit refined.  This is
        the surface before a fit, and after one it carries that fit's esds.

        **Paths are the joint result's**
        (:meth:`~rietx.params.multi.MultiParameterTable.row_path`): a shared
        parameter is one row under its bare path, at its first pattern's
        place, as ``set_vary`` returns it; a per-pattern one is a row per
        pattern, ``pattern.<h>.``-scoped.  Patterns are walked in order and
        each table's entries in θ order.  A path read here is one a stage's
        ``turn_on`` accepts and one ``result_.parameters`` and the findings
        print.  A tie's sources are spelled the same way, and its
        :attr:`~rietx.schemas.params.TieSpec.user` is ``True`` for a tie the
        caller declared (:meth:`tie`, WP-2103), the one kind :meth:`untie`
        releases; a symmetry tie or a parametric equation's target reads
        ``False``.  A formula tie's row reads its formula.  A shared row's
        ``lo``/``hi`` are the **intersection** of its patterns' stored
        bounds, in the shared column's units, which is the window the solver
        enforces; a size cap is divided by each pattern's wavelength factor
        first.

        Each row is read off its own pattern's table, by the single fit's
        rules: ``esd`` from the most recent fit's ``result_.parameters`` under
        the same path, none once a verb has edited the table since (the
        single fit's rule: an esd describes the values it was measured at);
        ``mode_fixed`` for ``mode``, else the last fit's mode,
        else ``"rietveld"`` (WP-2104: a Pawley joint fit force-fixes every
        ``.atoms.`` path and each scale); ``needs_held_cell`` from that
        pattern's own cell and wavelength.  A row is edited through
        :meth:`set_values`, :meth:`set_vary`, :meth:`hold` and :meth:`tie`.
        """
        if mode is not None:
            check_mode(mode)
        last = self._restart_from
        stated = mode if mode is not None else last.mode if last is not None else None
        mode = stated or "rietveld"
        mt = self.mtable
        # the joint fence's predicate, asked as a free λ here would ask it
        # (WP-2148), so the row and the refusal agree
        flat = mt.patterns_needing_a_held_cell(stated)
        esd = ({p.path: p.stderr for p in self.result_.parameters}
               if self.result_ is not None else {})
        # a shared row's window is what the solver holds: the **intersection**
        # of every pattern's own, each in the shared column's units (a size
        # cap is divided by that pattern's value scale, ``params/multi.py``'s
        # column build).  The row's value is divided by pattern 0's
        # (``column_scale``), so value and window are in the column's
        # units.  Stored bounds only, as the single fit
        # lists them: a stage's solver windows are not facts about the row.
        window: dict[str, tuple[float, float]] = {}
        for h, table in enumerate(mt.tables):
            scales = mt.value_scales[h] if h < len(mt.value_scales) else {}
            for e in table.entries:
                if not row_shared(mt.sharing, e):
                    continue
                s = scales.get(e.path, 1.0)
                lo, hi = e.lo / s, e.hi / s
                old = window.get(e.path)
                window[e.path] = (lo, hi) if old is None else (
                    max(old[0], lo), min(old[1], hi))
        rows: list[ParameterRow] = []
        seen: set[str] = set()
        for h, table in enumerate(mt.tables):
            by_path = {e.path: e for e in table.entries}
            blocked = table._wavelength_paths() if flat[h] else frozenset()
            reach = table.entry_reach()
            owned = table.body_rows()
            origin = table.origin_holds
            carried = table.parent_cell_rows()
            for e in table.entries:
                path = mt.row_path(h, e)
                if path in seen:
                    continue
                seen.add(path)
                user = mt.user_ties.get(path, mt.user_ties.get(e.path))
                tie = (None if e.tie is None else TieSpec(
                    terms=[(mt.row_path(h, by_path[src]), float(c))
                           for src, c in e.tie.terms],
                    const=float(e.tie.const), user=user is not None))
                if user is not None and user.expression is not None:
                    tie = user
                lo, hi = window.get(e.path, (e.lo, e.hi))
                rows.append(_parameter_row(
                    e, tie=tie, esd=esd.get(path), mode=mode,
                    blocked=blocked, reach=reach, owned=owned, origin=origin,
                    carried=carried, setting=table.setting(e.path), path=path,
                    lo=lo, hi=hi,
                    value=e.value / mt._scale(h, e.path) if path == e.path else None))
        return rows

    # ------------------------------------------------------------------
    # the caller's steering (WP-2103): a joint fit has the single fit's verbs
    # ------------------------------------------------------------------
    # Every verb names rows as :meth:`parameters` and ``result_.parameters``
    # print them: a shared row bare, a row per pattern ``pattern.<h>.``-scoped.
    # The settings and the ties (``user_ties``) live on ``mtable``, the
    # one authority a joint fit's stages read, as the models' refine settings
    # and ``_ties`` are a single fit's.  A joint fit keeps no history, so a
    # verb records no node: what stands in for one is ``parameters()``, whose
    # rows carry ``held`` and a ``user`` tie, and the result, whose stages
    # carry ``blocked_by_hold``.

    def _invalidate_fit(self) -> None:
        """Drop what described the values before a verb edited them.

        ``Refinement._invalidate_fit``'s rule: ``result_``, the models and the
        frozen answer :meth:`report` reads go stale together, so
        :meth:`parameters` stops pairing a value :meth:`set_values` wrote with
        the last fit's esd.  The last fit stays
        as :meth:`refit`'s start (``_restart_from``), and so do its limits.
        """
        self.result_ = None
        self._models = None
        self._answer = None

    def hold(self, path_globs: list[str] | str) -> list[str]:
        """Fix these rows, whatever a plan asks: :meth:`set_vary` with ``False``.

        :meth:`Refinement.hold <rietx.refine.Refinement.hold>` on the joint
        table: globs match as a stage's ``turn_on`` matches (bare or scoped),
        so ``hold("instrument.zero_shift")`` holds every pattern's and
        ``hold("pattern.0.instrument.zero_shift")`` pattern 0's alone.  A stage
        whose glob reaches a held row records it on
        ``StageResult.blocked_by_hold``, and the result says so once in
        ``HOLD_BLOCKED_PLAN``.  This is how a series that calibrated its setup
        keeps it (the maintainer's ruling of 2026-11-03).  Returns the rows
        newly held, sorted.

        A row an equation or a tie onto a variable drives passes the fix to
        the coefficients or variables it reads, and those are what is returned
        and reported: fixing the row alone would stop nothing.  A shared one
        stops every row that reads it.  A literal naming a row that follows
        others another way, as cubic ``b`` follows ``a``, raises naming them.

        An unknown literal path raises, and a pattern matching no row of the
        joint fit warns, naming it (WP-2303), as
        :meth:`Refinement.hold <rietx.refine.Refinement.hold>` does: a
        misspelt glob would otherwise hold nothing while the row refines.
        """
        refuse_retired_scope(_globs(path_globs), "JointRefinement.hold")
        for h, rows in self.mtable.setting_rows(_globs(path_globs)).items():
            _refuse_part_of_a_rotation(rows, self.mtable.tables[h])
        new = self.mtable.hold(path_globs)
        self._warn_empty("hold held", path_globs)
        if new:
            # an esd measured with the row free no longer describes this state
            self._invalidate_fit()
        return new

    def unhold(self, path_globs: list[str] | str) -> list[str]:
        """Undo :meth:`hold`: :meth:`set_vary` with ``None`` on rows set ``False``.

        A released row stays at its value until a stage frees it.
        A pattern matching no row of the joint fit warns, as
        :meth:`Refinement.unhold <rietx.refine.Refinement.unhold>` does; one
        matching rows none of which is held stays silent, so a repeated sweep
        says nothing.
        """
        refuse_retired_scope(_globs(path_globs), "JointRefinement.unhold")
        released = self.mtable.unhold(path_globs)
        self._warn_empty("unhold released", path_globs)
        if released:
            self._invalidate_fit()
            flagged = self.mtable.rows_with_setting(True)
            left = [p for p in released if p not in flagged]
            if flagged and left:
                warnings.warn(_released_stays_fixed(left), UserWarning, stacklevel=2)
        return released

    def tie(self, path: str,
            source: "str | dict[str, float] | Sequence[tuple[str, float]] | None" = None,
            *, scale: float = 1.0, offset: float = 0.0,
            expression: str | None = None) -> str:
        """Constrain the dot-path ``path`` to ``scale·source + offset``, or to ``expression=``.

        :meth:`Refinement.tie <rietx.refine.Refinement.tie>` on the joint
        table, the same keywords and refusals.  Which patterns it reaches is
        read off the names:

        * a bare ``path`` is tied in **every** pattern.  A source that is a row
          per pattern is each pattern's own, so with each site's ``biso`` per
          pattern (``Declaration(per_pattern=["phases.0.atoms.*.biso"])``)::

              ref.tie("phases.0.atoms.O2.biso", "phases.0.atoms.O1.biso")

          gives one B per pattern, WP-1325's WO₃ protocol;
        * ``pattern.<h>.<path>`` ties pattern ``h``'s row alone, to a source in
          the same pattern or a shared one (a variable);
        * a source in **another** pattern is refused, as is a bare target
          tied to one pattern's row: one number across patterns is
          ``declare=``, never a tie.  So is a shared target with a source per
          pattern, which would give a shared row a value per pattern.

        ``expression=`` reads variables only (``add_variable``, or the
        constructor's ``variables=``), and a target per pattern meets the
        formula once in each pattern's table.  Returns ``path``.
        """
        refuse_retired_scope(
            [path, *(t for t, _ in _tie_terms(source, 1.0))] if source is not None
            else [path], "JointRefinement.tie")
        if expression is not None:
            if source is not None:
                raise TypeError("tie() takes a source or an expression, not both")
            if scale != 1.0 or offset != 0.0:
                raise ValueError("scale and offset apply to a source; write them "
                                 "into the expression instead")
            tied = self.mtable.tie_expression(path, expression)
            self._invalidate_fit()
            return tied
        if source is None:
            raise TypeError("tie() needs a source path or an expression=")
        tied = self.mtable.tie({path: (_tie_terms(source, float(scale)),
                                       float(offset))})[0]
        self._invalidate_fit()
        return tied

    def tie_equal(self, paths: list[str] | str, *,
                  source: str | None = None) -> list[str]:
        """Make every row matching ``paths`` follow one source, in each pattern.

        :meth:`Refinement.tie_equal <rietx.refine.Refinement.tie_equal>` on the
        joint table.  Bare globs match a pattern's own paths, in table order,
        and the group is tied in every pattern, each to its own source when
        the rows are per pattern: one equality group per pattern, never one
        across them (that is ``declare=``).  A bare glob matching different
        rows in two patterns raises.  Globs scoped to one pattern
        (``pattern.<h>.…``) tie that pattern's alone.  The first match carries
        the freedom unless ``source`` names another.  Returns the targets.  An
        unknown literal path raises, whatever else the globs match, as
        :meth:`Refinement.tie_equal <rietx.refine.Refinement.tie_equal>` does.
        """
        globs = [paths] if isinstance(paths, str) else list(paths)
        refuse_retired_scope([*globs, *([source] if source else [])],
                             "JointRefinement.tie_equal")
        scoped = {g.split(".", 2)[1] for g in globs if g.startswith("pattern.")}
        bad = sorted(k for k in scoped if not k.isdigit())
        if bad:
            raise ValueError(f"'pattern.{bad[0]}.' names no pattern; one pattern's "
                             "rows are 'pattern.<h>.…', <h> its index from 0")
        if scoped and (len(scoped) != 1
                       or not all(g.startswith("pattern.") for g in globs)):
            raise ValueError("tie_equal() takes bare globs, or globs scoped to "
                             "one pattern ('pattern.<h>.…'), not a mix: a group "
                             "across patterns is declare=")
        prefix = f"pattern.{next(iter(scoped))}." if scoped else ""
        bare = [g[len(prefix):] for g in globs]
        h0 = int(next(iter(scoped))) if scoped else 0
        if not 0 <= h0 < self.n_patterns:
            raise ValueError(f"no pattern {h0} in this {self.n_patterns}-pattern fit")
        self.mtable._refuse_unknown_literals(globs)
        per_table = [[e.path for e in table.entries
                      if any(fnmatch.fnmatchcase(e.path, g) for g in bare)]
                     for table in self.mtable.tables]
        matched = per_table[h0]
        if not scoped:
            # one pattern may lack a row another has (a preferred orientation
            # only the plate declares), and pattern 0's list would leave the
            # other's rows untied without a word
            for h, mine in enumerate(per_table):
                if odd := sorted(set(mine) ^ set(matched)):
                    raise ValueError(
                        f"{globs} matches different rows in pattern 0 and pattern "
                        f"{h} ({odd[0]} is in one only), so it is not one group "
                        "for every pattern; tie each pattern's own rows with "
                        "globs scoped to it, 'pattern.<h>.…'")
        if not matched:
            raise ValueError(f"no parameter matches {globs}")
        src = source if source is not None else prefix + matched[0]
        targets = [prefix + p for p in matched if prefix + p != src]
        if not targets:
            raise ValueError(f"{globs} matches only {src!r}, so there is nothing "
                             "to tie to it; an equality group needs at least two "
                             "parameters")
        tied = self.mtable.tie({t: ([(src, 1.0)], 0.0) for t in targets})
        self._invalidate_fit()
        return tied

    def untie(self, paths: list[str] | str) -> list[str]:
        """Release the caller's ties, linear and formula; the rows come back fixed.

        Globs match the declared ties only, by joint name or bare path, as
        :meth:`unhold` matches holds: ``untie("pattern.0.<path>")`` releases
        pattern 0's copy of a tie declared bare, and the other patterns keep
        theirs.  Each row keeps the value its tie last gave it, and one set
        ``True`` refines again.  A pattern matching no row of the
        joint fit warns; one matching rows none of which is a user tie stays
        silent, so a repeated sweep says nothing.  A tie symmetry or an
        equation of ``declare`` holds is not the caller's to release.
        """
        refuse_retired_scope(_globs(paths), "JointRefinement.untie")
        released = self.mtable.untie(paths)
        self._warn_empty("untie released", paths, also=self.mtable.user_ties)
        if released:
            self._invalidate_fit()
        return released

    def _warn_empty(self, verb: str, path_globs: list[str] | str, *,
                    also=()) -> None:
        """Warn for each pattern of a glob verb that names no row of this fit.

        The single verbs' empty-match warning (WP-2303), against the joint
        names: bare and ``pattern.<h>.``-scoped, as ``parameters()`` prints
        them.  ``also`` adds a register's names, so a repeated ``unhold`` or
        ``untie`` matches and stays silent.  It warns at the caller of the
        public verb that called this.
        """
        known = self.mtable.known_paths() | set(also)
        for message in _empty_match_findings(
                verb, _globs(path_globs), known,
                lists="JointRefinement.parameters()"):
            warnings.warn(message, UserWarning, stacklevel=3)

    def set_vary(self, path_globs: list[str] | str,
                 vary: bool | None = True) -> list[str]:
        """Write the refine setting of every row matching ``path_globs``.

        :meth:`Refinement.set_vary <rietx.refine.Refinement.set_vary>` on the
        joint table: ``True`` refines the row in every fit, ``False`` fixes it
        and ``None`` leaves it to a named plan.  Globs match as a stage's
        ``turn_on`` matches, so ``"instrument.zero_shift"`` is every pattern's
        and ``"pattern.0.instrument.zero_shift"`` pattern 0's alone.  A row an
        equation or a tie onto a variable drives passes the setting to the
        coefficients or variables it follows.  A row symmetry or a tie fixes
        takes none.  Returns the rows changed, as :meth:`parameters` names
        them.  An unknown literal path raises, and a pattern matching no row
        warns.
        """
        if not isinstance(vary, (bool, type(None))):
            raise ValueError(
                f"set_vary takes vary=True (refine in every fit), False (fixed) "
                f"or None (left to the plan), not {vary!r}")
        globs = _globs(path_globs)
        refuse_retired_scope(globs, "JointRefinement.set_vary")
        for h, rows in self.mtable.setting_rows(globs).items():
            _refuse_part_of_a_rotation(rows, self.mtable.tables[h])
        changed = self.mtable.write_settings(globs, vary)
        self._warn_empty("set_vary changed", globs)
        if changed:
            self._invalidate_fit()
        return changed

    def use_preset(self, preset: str) -> list[str]:
        """Set to refine every parameter ``preset`` refines, in every pattern.

        :meth:`Refinement.use_preset <rietx.refine.Refinement.use_preset>` on
        the joint table: a parameter already set keeps its setting, and
        ``instrument_calibrate`` is refused.  ``lab_bragg_brentano`` also ties
        H/L to S/L in every pattern that declares no slit height, and
        :meth:`untie` releases it.  Returns the rows it changed, the tied ones included.
        """
        preset = current_preset(preset)
        check_choice("preset", preset, tuple(PLAN_PRESETS))
        if not _is_flags_alone(preset):
            raise ValueError(
                f"{preset!r} solves to a tighter tolerance than a flag can carry. "
                f"Run it as a plan: ref.fit(data, plan={preset!r}).")
        plan = _resolve_joint_plan(preset, "rietveld", self.mtable)
        paths = self.mtable.would_free([g for s in plan.stages for g in s.turn_on])
        changed = (self.mtable.write_settings(paths, True, undecided_only=True)
                   if paths else [])
        if any(s.tie_axial_ratios for s in plan.stages):
            changed = [*changed, *self.mtable.tie_axial_ratios()]
        if changed:
            self._invalidate_fit()
        return changed

    def add_variable(self, name: str, value: float, *, vary: bool | None = None,
                     min: float = -math.inf, max: float = math.inf,
                     unit: str | None = None) -> str:
        """Declare ``vars.<name>``, a parameter of the caller's own, and return its path.

        A column every pattern shares, or one per pattern where ``declare``
        names the path per pattern.  It refines when a stage frees it: a
        glob naming ``vars.<name>``, or a glob reaching a row the caller tied
        onto it, unless it is declared ``vary=False``.  That is the rule the
        constructor's ``variables=`` follow for an equation's variables.
        ``vary`` is its refine setting, as :meth:`set_vary` writes it.
        """
        path = self.mtable.add_variable(
            name, Parameter(value=value, vary=vary, min=min, max=max, unit=unit))
        # the parameter count can move, and the last fit's esds and
        # statistics were computed against the table as it stood
        self._invalidate_fit()
        return path

    def remove_variable(self, name: str) -> str:
        """Delete the variable ``name`` from every pattern; returns its path.

        :meth:`Refinement.remove_variable
        <rietx.refine.Refinement.remove_variable>`'s refusals: a name not
        declared, and a variable a tie still follows (:meth:`untie` it first).
        One a parametric equation reads is refused too, since the equation
        holds for the life of the fit.
        """
        path = self.mtable.remove_variable(name)
        self._invalidate_fit()
        return path

    def set_values(self, values: dict[str, float]) -> None:
        """Set values by row name, as :meth:`parameters` prints them.

        :meth:`Refinement.set_values <rietx.refine.Refinement.set_values>`'s
        refusals, made before any write.  A bare per-pattern path is refused
        (which pattern is the caller's to say), and so is a scoped shared one.
        The next :meth:`fit` or :meth:`refit` starts here.  ``result_`` is
        cleared, as every verb that edits the table clears it, so
        :meth:`parameters` shows no esd beside the value written; :meth:`refit`
        still restarts from the fit that came before.
        """
        refuse_retired_scope(list(values), "JointRefinement.set_values")
        was = [s.model_copy(deep=True) if any(p.rigid_bodies for p in s.phases) else None
               for s in self.mtable.structures]
        self.mtable.set_values(values)
        # a cell set here moves a body's atoms and leaves the body (WP-2418)
        for h, (old, new) in enumerate(zip(was, self.mtable.structures, strict=True)):
            if old is not None:
                follow_the_cell(old, new)
                if self._answer_splits:
                    self._answer_splits[h] = _counts_follow_bodies(
                        self._answer_splits[h], old, new)
        self._invalidate_fit()

    def refit(self, data: list[PatternData], *,
              result: RefinementResult | None = None,
              **kw) -> RefinementResult:
        """Fit again from where a fit ended, in one stage.

        TOPAS's restart from stored values (``load_save_locals``).  The stage,
        ``"restart"``, frees exactly the rows the fit refined, every pattern's
        values and every coefficient, and starts from its answer.  With no
        ``result`` that is this object's last fit, whose values the tables
        still hold.  A ``result`` (a saved one, read back with
        ``RefinementResult.model_validate_json``) is written in first by
        :meth:`set_values`: every row it refined that is neither tied nor one
        you both set and held here (that value stays yours; a row you held
        without setting takes the saved value, so a calibration carries into
        a held setup).  Construct the object from
        the inputs that fit was built from: a result of another pattern count
        raises, and so does a refined row with no place here, naming it.  A
        row the result did not refine keeps the constructor's value.

        The restart runs under the fit's own ``weights`` (each
        ``PatternResult.weight``) and fit windows, unless they are passed.
        ``two_theta_limits`` replaces the scans' windows, ``tof_limits`` the
        time-of-flight banks' and ``d_limits`` all of them.  A saved result
        records each scan's window (``PatternResult.fit_range``) and no
        bank's, so under ``result=`` a cut bank raises until ``tof_limits``
        or ``d_limits`` is passed.  Excluded regions are the pattern's own: a
        scan that lacks the ones the result was fitted with raises, naming
        them, unless its window is passed.  A rigid body is turned to where
        the result's atoms are (:func:`_write_restart`).

        The stage solves as the fit's closing stage did: at its ``ftol``
        (``StageResult.ftol``) and at the restraint weight c_w the result
        reports (``RestraintReport.weight_scale``), as a plan's closing stage
        copies its last stage's.  At c_w = 1 or the default tolerance a
        restart of a fit that ended elsewhere would move it.

        A restart of a converged fit stops in that one stage and moves nothing
        by more than 0.01 esd.  Holds and ties declared since are honoured,
        so this is the way to rerun after editing one: a row you held since
        is left out of the stage, so it stays put and no ``HOLD_BLOCKED_PLAN``
        names the stage ``"restart"``, which you did not write.  A held row
        tied onto a refined ``vars.<name>`` still moves with the variable,
        which the restart frees literally (``hold``'s rule: naming a variable
        frees it).  An edit since the fit (:meth:`set_values`, :meth:`hold`,
        :meth:`tie`) clears ``result_``, and the restart still starts from
        that fit.  ``mode`` is the
        result's; ``plan`` is refused, being what this replaces.  Every other
        keyword is :meth:`fit`'s.
        """
        if "plan" in kw:
            raise TypeError("refit() runs one stage freeing what the fit "
                            "refined; for a plan of your own, call fit()")
        start = self._restart_from if result is None else result
        if start is None:
            raise ValueError("refit() needs a fit to restart from: fit() "
                             "first, or pass result=")
        data = list(data)
        if result is not None:
            _refuse_pattern_count(result, self.n_patterns)
            kw.update(_restart_windows(_saved_windows(result, data, kw), data, kw))
            _write_restart(self.mtable, result)
        else:
            if self._fit_limits is not None:
                kw.update(_restart_windows(self._fit_limits, data, kw))
        # a row the caller holds stays out of the stage the caller did not
        # write, rather than being freed there and reported as blocked; and a
        # variable removed since has no row
        known = self.mtable.known_paths()
        free = [p.path for p in start.parameters if p.vary and p.path in known
                and self.mtable.held_by(p.path) != "caller"]
        last = start.stages[-1] if start.stages else None
        # the closing stage's tolerance and c_w, which it took from the
        # plan's last stage (``RefinementPlan.closing_stage``)
        c_w = 1.0 if start.restraints is None else start.restraints.weight_scale
        stage = Stage("restart", free, ftol=None if last is None else last.ftol,
                      restraint_weight_scale=c_w)
        plan = _RestartPlan(stages=[stage],
                            window_tol=None if last is None else last.window_area_tol)
        kw.setdefault("mode", start.mode)
        kw.setdefault("weights", [h.weight for h in start.patterns])
        return self.fit(data, plan=plan, **kw)

    def profile_interval(self, data: list[PatternData], path: str, *,
                         level: float = PARAMETER_INTERVAL_LEVEL,
                         max_refits: int = PARAMETER_INTERVAL_MAX_REFITS,
                         cancel=None) -> ParameterInterval:
        """The profile-likelihood interval for one parameter of the last fit.

        :meth:`Refinement.profile_interval
        <rietx.refine.Refinement.profile_interval>` on the joint solve: the
        same search, answer and refusals.  It pins ``path``, refits everything
        else the fit freed in every pattern, and finds where χ² has risen by
        the threshold for ``level``.  ``path`` is a dot-path as the result names it:
        a shared one bare, a pattern's own as ``pattern.<h>.<path>``.
        ``data`` is the patterns the fit had, in its order.

        χ² is the sum the solve minimises, each pattern's own times its
        ``weights`` entry, and the threshold is scaled by that sum's χ²_red
        and f², as the joint esd is.  One scale serves every pattern, so where
        one pattern's σ is misstated and another's is not, the interval is off
        by the ratio the esd is off by.

        Every refit solves the whole joint fit from its answer, on its peak
        windows, and measures at 6-20 a side.  The fit, its result and its
        tables stay as they were.  A joint fit keeps no history, so each
        point's ``node_id`` is ``None``.  ``cancel`` is a
        :class:`~rietx.optimize.cancel.CancelToken`; a stopped search raises
        :class:`~rietx.optimize.cancel.RefinementCancelled`.
        """
        from .strategy.parameter_interval import profile_interval

        refuse_retired_scope([path], "JointRefinement.profile_interval")
        self.mtable.refuse_numbered([path], past_end=True)
        if self.result_ is None:
            raise RuntimeError("run a fit before profiling a parameter")
        data = list(data)
        if len(data) != self.n_patterns:
            raise ValueError(f"{len(data)} patterns for {self.n_patterns} instruments")
        if path in self.mtable.known_paths():
            self.mtable.places(path)     # a name for no one row says which is
        return profile_interval(self, data, path, level=level, max_refits=max_refits,
                                record=False, cancel=cancel)

    # what the profile's search asks of a fit, answered as ``Refinement``
    # answers it (``strategy.parameter_interval``, #1649)
    def _scan_tables(self) -> list[ScanTable]:
        """Each pattern's table, its rows under their joint names and units."""
        mt = self.mtable
        return [ScanTable(t, functools.partial(mt._canonical, h),
                          functools.partial(mt._scale, h))
                for h, t in enumerate(mt.tables)]

    def _profiled_statistics(self) -> Statistics:
        """The last fit's statistics on the χ² its solve minimised.

        ``result_.statistics`` pools the patterns unweighted.
        """
        res = self.result_
        return _solved_statistics(
            [(p.y_obs, p.y_calc, p.sigma) for p in res.patterns],
            [p.weight for p in res.patterns], res.statistics.n_free_parameters)

    def _numbering_since_fit(self) -> dict:
        """None: the tables a joint fit solved on are the ones it keeps."""
        return {}

    def _restarts_at_zero(self, path: str) -> bool:
        """Whether a commit takes a row back to zero: a body's turn or a
        torsion's twist.  A site DOF keeps its value, its table being kept."""
        return any(t.table._body_increment_kind(e.path) in ("rotation", "torsion")
                   for t, e in rows_of(self._scan_tables(), path))

    def _refuse_fixed_scan(self, paths: Iterable[str], what: str) -> None:
        """``Refinement._refuse_fixed_scan``, of every table the row is in."""
        for path in paths:
            if any(t.table.held_by_setting(e.path)
                   for t, e in rows_of(self._scan_tables(), path)):
                raise _fixed_scan_refusal(path, what)

    def _trial(self, *, on_fit_windows: bool = False, fit_holds_only: bool = False,
               **_) -> "JointRefinement":
        """A copy of this fit for a refit the package runs, as
        :meth:`Refinement._trial <rietx.refine.Refinement._trial>` is.

        Its tables and models are its own, and its refits free what the fit
        freed, less what :meth:`_pin` holds.  ``record`` and
        ``statistics_only`` ask for what every joint trial is: it has no
        history to write to, and :meth:`_run_refit` returns statistics alone.
        """
        ref = copy.copy(self)
        ref.mtable = copy.deepcopy(self.mtable)
        ref._fitted_y = list(self._fitted_y)
        ref._orbit_splits = [orbit_split_of(m) for m in self._models]
        ref._fitted_sigma = [(m.y_obs, m.sigma, d.sigma)
                             for m, d in zip(self._models, self._fit_data, strict=True)]
        ref._trial_free = [p.path for p in self.result_.parameters if p.vary]
        ref._start_models = self._models
        ref._answer_windows = list(self._models) if on_fit_windows else None
        ref._fit_holds_only = fit_holds_only
        return ref

    def _pin(self, paths: Iterable[str]) -> None:
        """Leave ``paths`` out of what this trial's refits free."""
        pinned = set(paths)
        self._trial_free = [p for p in self._trial_free if p not in pinned]

    def _run_refit(self, data: list[PatternData], name: str, *,
                   to_minimum: bool = False, cancel=None) -> _ProfileRefit:
        """One stage on this trial, run as the stage the fit ended on ran
        (:meth:`Refinement._run_refit <rietx.refine.Refinement._run_refit>`),
        and its statistics on the χ² the solve minimises."""
        fit = self._restart_from
        weights = [p.weight for p in fit.patterns]
        plan = _refit_plan(self._answer_plan, name, self._trial_free,
                           to_minimum=to_minimum)
        models, outcome, stages, *_, curves = self._run_plan(
            plan, fit.mode, data, self._fit_limits, weights, None, cancel)
        self._start_models = models
        return _ProfileRefit(
            status=outcome.status, stages=stages, node_id=None,
            statistics=_solved_statistics(
                [(m.y_obs, y, m.sigma) for m, (y, _) in zip(models, curves, strict=True)],
                weights, len(self.mtable.free_paths) + sum(_joint_aux_counts(models))))

    # ------------------------------------------------------------------
    def fit(self, data: list[PatternData], *, mode: str = "rietveld",
            plan: RefinementPlan | PlanSpec | str | None = None,
            two_theta_limits=None, tof_limits=None, d_limits=None,
            weights: list[float] | None = None,
            events=None, cancel=None, telemetry=None, label: str | None = None,
            progress=None, staged: bool | None = None,
            leave_one_out: bool = False) -> RefinementResult:
        """Run a staged joint refinement.

        With no ``plan`` the fit refines the parameters set to refine, as
        :meth:`Refinement.fit <rietx.refine.Refinement.fit>` does, and is
        refused before any work when that leaves a choice open.  Set them on
        the models before building the fit, or with :meth:`set_vary` and
        :meth:`use_preset`.  A row each pattern has takes its own pattern's
        setting; a column the patterns share takes the one they agree on.

        ``two_theta_limits`` (degrees 2θ, for the scans), ``tof_limits`` (µs, for
        the time-of-flight banks) and ``d_limits`` (Å, for either) set the fit
        range as on :meth:`Refinement.fit <rietx.refine.Refinement.fit>`.  A
        ``(low, high)`` pair is every pattern's; a list has one entry per
        pattern, ``None`` for none.  A pair in degrees or in µs is refused where
        the patterns do not share an axis.  A pattern takes one window at most.

        ``staged=False`` frees everything the fit refines at once, in one
        solve (WP-2341).  ``None`` and ``True`` both free it in stages:
        :meth:`refit` is a joint fit's repeat, in one stage.

        ``leave_one_out=True`` (T-5, off by default: it costs one refit per
        pattern) refits the answer's free set without each pattern in
        turn, from the answer, and reports how far each shared parameter moves
        in units of its joint esd (``BANK_LEAVE_ONE_OUT``): which pattern the
        joint answer compromises with (Fujioka et al. 2014's "compromises").
        Each refit is capped, its events reach ``events`` and ``progress``
        stamped ``refit="leave_one_out"``, and ``cancel`` stops it and the
        ones after it, keeping the answer.  Refused at entry, before any
        stage runs, on a parametric fit, with ``mode="pawley"``, and while a
        tie or a variable of the caller's is declared: a refit carries none
        of those.

        ``events``, ``cancel``, ``telemetry``, ``label`` and ``progress`` mean
        what they mean on :meth:`Refinement.fit <rietx.refine.Refinement.fit>`
        (WP-1341).  The recorder is attached once for the job, here, so a
        joint fit is one run directory however many patterns it holds.
        What differs is what an event is about, since the joint solve is one
        solve:

        * every kind keeps its meaning and is emitted once per fit, stage or
          evaluation.  An ``eval`` measures the stacked residual, and its
          ``values`` align with the combined ``free_paths``
          (``pattern.<h>.``-scoped where a row is one pattern's);
        * ``fit_start``, ``stage_start``, ``stage_end`` and ``fit_end`` carry
          ``n_patterns`` and ``patterns``: one row per pattern, each
          with its ``pattern_index``.  A ``stage_end`` row carries that
          pattern's Rwp at the stage's end, beside the pooled ``rwp``.  A
          ``stage_start`` row carries ``unreached``, the globs that reached
          another pattern and none of this one (WP-1414);
        * no per-stage picture is written.  The live view draws one pattern,
          and a joint fit has several.

        A cancelled stage is abandoned: the shared table and every
        pattern's models go back to where the stage found them, and
        :class:`~rietx.optimize.cancel.RefinementCancelled` carries the
        stages that completed.  ``node_id`` is ``None``, a joint fit keeping
        no history.

        **No** ``stage_reports=``.  A rung would be one report per pattern
        per stage, and a report build's cost grows with the reflection count
        on a large cell (WP-2347), so a rung per pattern multiplies it by the
        pattern count.  WP-1335 owns that cost and is open.  Rungs are not
        built and nothing is filed for them (settled 2026-11-23,
        DESIGN-RULES Rule 5, Direction: nothing is built before a case needs
        it); the option reopens when a user or an agent asks for a joint fit's
        stage trajectory.  Until then the stage trajectory of a joint fit is its
        event log, and :meth:`report` builds the answer's report per pattern.
        """
        check_mode(mode)
        self.mtable.structures[0]._refuse_unstated_moment_ions()
        _refuse_without_phases(self.mtable.structures[0], "refine_joint")
        if leave_one_out:
            # refused at entry, before any stage runs: the table knows it is
            # parametric now, and a refit without one pattern cannot keep the
            # coordinates an equation was resolved on
            if self.mtable.parametric:
                raise NotImplementedError(
                    "leave_one_out=True is not built for a parametric joint fit: "
                    "dropping a pattern changes the coordinates its equations "
                    "were resolved on. Fit with leave_one_out=False")
            # each refit is a Rietveld refit built from the structures, the
            # instruments and the declaration: it carries neither a Pawley
            # answer's intensities nor the caller's ties and variables, so
            # either would be dropped without a word and the shifts read
            # against another model.  The axial pair refined as one number is
            # the exception: a plan makes that tie, and each refit makes it
            # again (``_leave_one_out``, WP-2012)
            if mode == "pawley":
                raise NotImplementedError(
                    "leave_one_out=True is not built for mode='pawley': each "
                    "refit is a Rietveld refit from the answer's structure and "
                    "does not carry the answer's intensities, so its shifts would "
                    "not be this fit's. Fit with leave_one_out=False")
            own = sorted({*(self.mtable.user_ties.keys()
                            - self.mtable.axial_ties().keys()),
                          *(q for t in self.mtable.tables for q in t._paths
                            if q.startswith("vars."))})
            if own:
                raise NotImplementedError(
                    "leave_one_out=True is not built for a joint fit with ties or "
                    f"variables of the caller's ({', '.join(own[:4])}"
                    f"{', …' if len(own) > 4 else ''}): each refit is built from "
                    "the structures and the declaration and would drop them, so a "
                    "tied row would stay put while its source moved. Fit with "
                    "leave_one_out=False, or untie them first")
            if self.n_patterns == 1:
                warnings.warn(
                    "leave_one_out=True does nothing for one pattern: there is no "
                    "other pattern to compare it with, so no BANK_LEAVE_ONE_OUT "
                    "row is written", UserWarning, stacklevel=2)
        # WP-2321: a Pawley phase beside Rietveld phases is wired for one
        # pattern; the joint path keys its Pawley block on the fit's mode
        mixed = sorted({ph.name for s in self.mtable.structures for ph in s.phases
                        if ph.intensities == "pawley"})
        if mixed and mode == "rietveld":
            raise NotImplementedError(
                f"phase(s) {mixed} declare intensities='pawley', which a joint "
                "fit does not honour beside Rietveld phases yet. Fit each pattern "
                "with Refinement.fit, or fit every phase by Pawley with "
                "mode='pawley'.")
        held = sorted({ph.name for s in self.mtable.structures for ph in s.phases
                       if ph.intensities == "extracted"})
        if held:
            raise NotImplementedError(
                f"phase(s) {held} declare intensities='extracted', which a joint "
                "fit does not honour yet. Fit each pattern with Refinement.fit.")
        for s, ins in zip(self.mtable.structures, self.mtable.instruments, strict=True):
            phase_modes(s, mode)          # a Pawley phase in a Le Bail fit raises
            _refuse_modulation_outside_pawley(s, mode, "refine_joint")
            _refuse_without_atoms(s, mode, "refine_joint()", beside=False)
            _refuse_unstated_texture(s, ins, mode, "refine_joint()")
        data = list(data)
        n = self.n_patterns
        if len(data) != n:
            raise ValueError(f"{len(data)} patterns for {n} instruments")
        # Per pattern, and *before* the first compile: a joint fit is where a
        # TOF bank most plausibly arrives beside CW patterns of the same
        # specimen, so the refusal has to name which one of several patterns
        # it is about.
        for i, (d, ins) in enumerate(zip(data, self.mtable.instruments,
                                         strict=True)):
            require_matched_axis(d, f"JointRefinement.fit(), pattern "
                                    f"{i} of {n}", instrument=ins)
        _refuse_sigma_less_banks(data, weights)
        # whether each pattern's σ is the file's (``BANK_SIGMA_SUSPECT``)
        self._sigma_measured = [d.sigma is not None for d in data]
        _refuse_joint_mode(self.mtable, mode)
        # the one crossing of the plan mirror (WP-1110, WP-2102): a preset
        # name, a ``PlanSpec`` or a plan, read as ``Refinement.fit`` reads it
        # each pattern's position correction from its own geometry (WP-2369)
        planned = plan is not None
        plan = (self._plan_from_flags(mode) if plan is None
                else _resolve_joint_plan(plan, mode, self.mtable))
        plan, self._wavelength_note, self._tube_wavelength = (
            settle_joint_wavelengths(plan, self.mtable))
        for stage in plan.stages:
            refuse_retired_scope([*stage.turn_on, *stage.turn_off],
                                 f"JointRefinement.fit(), stage {stage.name!r}")
        # a restraint this fit cannot evaluate, as ``Refinement.fit`` asks it,
        # of every pattern's table (WP-1995)
        if mode == "rietveld":
            for h, (s, t) in enumerate(zip(self.mtable.structures,
                                           self.mtable.tables, strict=True)):
                _warn_unused_overrides(s, self.mtable.instruments[h], h)
                if _names_entries(s):
                    _refuse_unreadable_rows(s, t, phase_modes(s, mode), h)
        # an "auto" closing window is settled from the joint table's rows, as
        # ``Refinement.fit`` settles it from its table (#1854)
        plan = plan._settled_for(self.mtable.would_free(plan._stage_globs()))
        if not plan.stages:
            # refused before an event is emitted or a run recorded, as
            # ``Refinement.fit`` refuses it (WP-1110 item 6)
            raise ValueError("a plan with no stages refines nothing: every "
                             "stage is a group of parameters to free, so an "
                             "empty list frees none")
        check_staged(staged, plan)
        self._refuse_unhonoured_settings(plan, mode)
        if staged is False:
            plan = _all_at_once(plan)
        limits = _pattern_windows(data, self.mtable.instruments,
                                  "JointRefinement.fit()",
                                  two_theta_limits=two_theta_limits,
                                  tof_limits=tof_limits, d_limits=d_limits)
        # every pattern, since each has its own Rwp beside the pooled one
        for i, (d, lim) in enumerate(zip(data, limits, strict=True)):
            require_counts(d, f"JointRefinement.fit(), pattern "
                              f"{i} of {n}", limits=lim)
        weights = [1.0] * n if weights is None else list(weights)
        if len(weights) != n or any(w <= 0 for w in weights):
            raise ValueError("weights must be one positive number per pattern")
        # a restart begins at the answer its phases were read at
        key = self._reading_key(plan, mode, data, limits)
        if not isinstance(plan, _RestartPlan) or key != self._read[0]:
            self._read = ("", [])
        self._refuse_undecided_wavelengths(plan, mode, data, limits, weights,
                                           cancel, planned=planned)
        # before a run is recorded or an event emitted (WP-1949)
        _refuse_joint_preview(events)

        stream = _attach_progress(as_event_stream(events), progress)
        # beside the caller's stream, never inside it, and once per job
        # (``Refinement._fit_pass``' rule and its reasons)
        recorder = runs.attach(stream, events, telemetry=telemetry, label=label)
        if recorder is not None and stream is None:
            stream = recorder
        cancel = runs.attach_cancel(runs.recorder_of(stream), cancel)
        try:
            self.mtable.set_fit_mode(mode)
            if stream is not None:
                from .project import fitted_mask

                fitted = [int(fitted_mask(d, lim).sum())
                          for d, lim in zip(data, limits, strict=True)]
                stream.emit("fit_start", mode=mode,
                            stages=[s.name for s in plan.run_stages()],
                            n_points=sum(len(d.intensity) for d in data),
                            n_fitted=sum(fitted), n_patterns=n,
                            patterns=[{"pattern_index": h,
                                         "n_points": len(d.intensity),
                                         "n_fitted": fitted[h]}
                                        for h, d in enumerate(data)])
            try:
                (models, outcome, stage_results, cell_runaway_diags,
                 answer_runaway, opening_diags, significance,
                 curves) = self._run_plan(
                    plan, mode, data, limits, weights, stream, cancel)
            except RefinementCancelled as exc:
                if stream is not None:
                    stream.emit("fit_end", status="cancelled", stage=exc.stage,
                                completed=[s.name for s in exc.completed_stages],
                                node_id=None, n_patterns=n,
                                patterns=[{"pattern_index": h}
                                            for h in range(n)])
                raise
            self._read = (self._reading_key(plan, mode, data, limits),
                          [table.unseen_phases() for table in self.mtable.tables])
            self._models = models
            self._fit_limits = limits
            self._answer_plan, self._fit_data = plan, data
            self.result_ = self._build_result(models, outcome, weights,
                                               plan.correlation_guard,
                                               stage_results, cell_runaway_diags,
                                               answer_runaway, opening_diags,
                                               plan.phase_support_sigma,
                                               significance=significance,
                                               curves=curves)
            # each pattern's own, as the single fit's: here, where the whole
            # pattern is at hand (#1481)
            for h, (hr, theta) in enumerate(zip(
                    self.result_.patterns, self.mtable.split(outcome.theta),
                    strict=True)):
                hr.fit_range = _fit_range(
                    data[h], limits[h], models[h],
                    self.mtable.tables[h].decode(theta), hr,
                    self.mtable.structures[h])
            if leave_one_out and n > 1:
                self.result_ = self.result_.model_copy(update={
                    "diagnostics": self.result_.diagnostics
                    + self._leave_one_out(data, limits, weights, stream, cancel,
                                          plan)})
            self._restart_from = self.result_
            self._answer = self._freeze_answer(outcome)
            if stream is not None:
                stream.emit("fit_end", status=self.result_.status,
                            rwp=self.result_.statistics.rwp,
                            gof=self.result_.statistics.gof, n_patterns=n,
                            patterns=[{"pattern_index": h,
                                         "rwp": hr.statistics.rwp,
                                         "gof": hr.statistics.gof}
                                        for h, hr in enumerate(self.result_.patterns)])
            if recorder is not None:
                recorder.write_summary(self.result_)
            return self.result_
        except BaseException:
            # the single fit's rule: a raised fit is a failed run, and a
            # ``cancelled`` its ``fit_end`` already recorded survives this
            if recorder is not None:
                recorder.close("failed")
            raise
        finally:
            # the mode was this fit's: a verb after it is asked about the next
            self.mtable.set_fit_mode(None)
            # on every exit, a raised fit included, as
            # ``Refinement._fit_lebail_alternation`` closes its own
            if stream is not None and stream is not events:
                stream.close()        # built here from a path or a callable
            if recorder is not None:
                recorder.close()

    def _plan_from_flags(self, mode: str) -> RefinementPlan:
        """``Refinement._plan_from_flags`` across the patterns, as one plan.

        Each pattern's settings are read off its own table and named as the
        joint table names them.  A row is placed by its own bare path, so one
        parameter is freed at one stage in every pattern.
        """
        mt = self.mtable
        flagged = [mt._canonical(h, p) for h, table in enumerate(mt.tables)
                   for p in table.paths_with_setting(True)]
        carried = mt._parametric_reached(flagged) if flagged else set()
        read = [_read_flags(table, mt.structures[h], mt.instruments[h], mode,
                            [e.path for e in table.entries
                             if mt._canonical(h, e.path) in carried])
                for h, table in enumerate(mt.tables)]
        _refuse_flags(read, mode, row=mt._canonical)
        reach: dict[str, list[str]] = {}
        moves: dict[str, None] = {}
        fixed: dict[str, None] = {}
        for h, flags in enumerate(read):
            for path in flags.moves:
                name = mt._canonical(h, path)
                moves[name] = None
                reach.setdefault(name, []).extend(flags.reach[path])
            fixed.update((mt._canonical(h, p), None) for p in flags.mode_fixed)
        return _flag_plan(list(moves), [p for p in fixed if p not in moves], reach)

    def _refuse_unhonoured_settings(self, plan: RefinementPlan, mode: str) -> None:
        """``Refinement._refuse_unhonoured_settings``' clause 3 on a joint fit.

        A row set to refine that no stage frees would stay fixed.  The
        wavelength and the cell may refine together here, which the joint
        table's own check judges.
        """
        mt = self.mtable
        wanted: dict[str, None] = {}
        for h, table in enumerate(mt.tables):
            pmodes = phase_modes(mt.structures[h], mode)
            reach = table.entry_reach()
            wanted.update(
                (mt._canonical(h, p), None)
                for p in table.would_free(table.paths_with_setting(True))
                if not mode_fixed_column(reach.get(p, [p]), pmodes))
        if not wanted:
            return
        frees: set[str] = set()
        for stage in plan.run_stages(paths=mt.row_names()):
            frees.update(mt.would_free(stage.turn_on))
        missing = [p for p in wanted if p not in frees]
        if missing:
            more = f" and {len(missing) - 10} more" if len(missing) > 10 else ""
            raise ValueError(
                f"{', '.join(missing[:10])}{more} set to refine (vary=True), and no "
                "stage of the plan frees them. Leave out plan= to refine what is "
                "set to refine, name a plan with a stage that frees them, or "
                f"leave them to the plan with ref.set_vary({missing[:10]!r}, None).")

    def _reading_key(self, plan: RefinementPlan, mode: str, data, limits) -> str:
        """What the phases are read on: the patterns' and the tables' values."""
        values = [e.value for table in self.mtable.tables for e in table.entries]
        return " ".join([fingerprint(values, []), *(
            _phases_read_on(d, lim, mode, plan.phase_support_sigma)
            for d, lim in zip(data, limits, strict=True))])

    def _start_stages(self, mt: MultiParameterTable) -> None:
        """``mt`` as a fit starts on it: no stage run, and no phase read but by
        the fit a restart starts from."""
        for h, table in enumerate(mt.tables):
            table.forget_stages()
            table.seat_unseen(self._read[1][h] if self._read[1] else ())

    def _refuse_undecided_wavelengths(self, plan: RefinementPlan, mode: str,
                                      data, limits, weights, cancel, *,
                                      planned: bool) -> None:
        """Refuse a λ set to refine that a stage of ``plan`` could not refine.

        ``Refinement._refuse_undecided_wavelength`` on a joint fit, before any
        stage is run.  The stages' frees and fixes are replayed on a copy
        of the table, through the fence :meth:`_run_plan` asks of each.  The
        table asks nothing of a cell that stays put when it is built, since the
        plan that may free it is known only here (review of PR #1575, round 5).

        The run lets an undecided cell be where an earlier stage's answer could
        not see its phase.  So where only such a cell stands in the way, the
        plan's stages before the refused one are run on a copy of this fit, and
        its table answers.  A refusal no reading could change costs no solve:
        one in the first stage, beside a time-of-flight bank or an instrument row
        an earlier stage refined, or with no standard to measure λ against.

        ``planned`` says the caller gave the plan, whose glob then frees a λ
        whose vary is ``None``; and only then does a stage's name mean
        anything to the caller.
        """
        if not any(_is_wavelength(_unscoped(p))
                   for p in self.mtable.rows_with_setting(True)):
            return
        mt = copy.deepcopy(self.mtable)
        mt.set_fit_mode(mode)
        self._start_stages(mt)
        mt.set_vary(["*"], False)

        def refusal_of(mt: MultiParameterTable, stage) -> tuple[ValueError | None, bool]:
            """The fence's answer to ``stage``, and whether undecided cells alone
            are why."""
            frees = False
            try:
                mt.set_vary(stage.turn_on, True)
                if stage.turn_off:
                    was_free, flagged = mt.free_rows(), mt.rows_with_setting(True)
                    kept = [p for p in mt.set_vary(stage.turn_off, False)
                            if p in was_free and p in flagged]
                    if kept:
                        mt.set_vary(kept, True)
                if mode != "rietveld" and (dead := _joint_mode_fixed(mt, mode)):
                    mt.set_vary(dead, False)
                frees = True
                mt.settle_cells()
            except ValueError as exc:
                return exc, frees and not any(
                    p for table in mt.tables for p in table.fitted_then_fixed()
                    if not p.startswith("phases."))
            return None, False

        for k, stage in enumerate(plan.run_stages(paths=mt.row_names())):
            refusal, undecided = refusal_of(mt, stage)
            if refusal is None:
                continue
            if undecided and k and mode == "rietveld":
                try:
                    run = self._table_before(k, plan, mode, data, limits, weights, cancel)
                except RefinementCancelled:
                    return          # the run meets the same token, and records it
                except (ArithmeticError, RuntimeError, np.linalg.LinAlgError):
                    run = None      # nothing was read, so the refusal stands
                if run is not None:
                    mt = run
                    refusal, _ = refusal_of(mt, stage)
                    if refusal is None:
                        continue
            head, asks, tail = str(refusal).rpartition(OR_FIX_WAVELENGTH)
            unset = "False" if planned else "None or False"
            said = (f"{head}{asks}{tail.rstrip('.')}: set vary to {unset}."
                    if asks else str(refusal))
            what = (f"the plan's stage {stage.name!r} is" if planned else
                    "the parameters set to refine are")
            freed = ("" if planned else "With no plan, a cell you set to refine is "
                     "freed in the wavelength's own stage.  ")
            raise ValueError(
                f"{what} refused before the fit starts.  {freed}{said}") from refusal

    def _table_before(self, stage: int, plan: RefinementPlan, mode: str, data, limits,
                      weights, cancel) -> MultiParameterTable:
        """The table as the run would hand it to ``stage`` (0-based): the stages
        before it run on a copy of this fit, in silence.  An error of theirs is
        the run's own and is raised as it is."""
        ref = copy.copy(self)
        ref.mtable = copy.deepcopy(self.mtable)
        ref.mtable.set_fit_mode(mode)
        ref._fitted_y = list(self._fitted_y)
        ref._twin_findings = list(self._twin_findings)
        with warnings.catch_warnings():     # the run says them, once
            warnings.simplefilter("ignore")
            ref._run_plan(plan, mode, data, limits, weights, None, cancel,
                          stop_before=stage)
        return ref.mtable

    # -- the single fit's body verbs a joint fit does not have (WP-2332) -----
    def check_rigid_bodies(self, data: list[PatternData] | None = None, **kw):
        """Refused: :meth:`Refinement.check_rigid_bodies
        <rietx.refine.Refinement.check_rigid_bodies>` has no joint form.

        Its released arm holds each body's atoms near the template with bond
        and angle restraints.  Soft restraints reach a joint fit (WP-1995) but
        this refit is not built on the joint solve.  Raises
        ``NotImplementedError`` before any work, naming the single-pattern
        route.
        """
        raise NotImplementedError(
            "JointRefinement has no check_rigid_bodies: the check refits each "
            "body against a released arm that bond and angle restraints hold "
            "near its template, and that refit is not built on the joint solve. Check "
            "a body on one pattern: fit rx.Refinement(joint.fitted_structures[h], "
            "joint.fitted_instruments[h]) to data[h], then call its "
            "check_rigid_bodies(data[h]).")

    def geometry(self, request=None):
        """Refused: :meth:`Refinement.geometry <rietx.refine.Refinement.geometry>`
        has no joint form.

        Its esds would carry the joint covariance through one pattern's
        table, which is not built, and a joint result carries no bonding
        table.  Raises ``NotImplementedError`` before any work, naming the
        single-pattern route.
        """
        raise NotImplementedError(
            "JointRefinement has no geometry: a joint fit's distances and angles "
            "would need the joint covariance carried through one pattern's "
            "table, which is not built. Fit rx.Refinement("
            "joint.fitted_structures[h], joint.fitted_instruments[h]) to "
            "data[h] and call its geometry(); its esds are that pattern's alone.")

    # -- the single fit's steering verbs a joint fit declines (WP-2103) ------
    def run_stage(self, data: list[PatternData] | None = None, stage=None, **kw):
        """Refused: :meth:`Refinement.run_stage <rietx.refine.Refinement.run_stage>`
        has no joint form.

        A plan of one stage is the nearest, since :meth:`fit` starts from the
        values the object holds.  It frees that stage's rows alone, where the
        single verb also keeps free what the last fit freed, and it carries
        over neither mode nor limits.  :meth:`refit` is the restart.  Raises
        ``NotImplementedError`` before any work, naming both.
        """
        raise NotImplementedError(
            "JointRefinement has no run_stage: a joint fit runs a plan. One "
            "stage is a plan of one, fit(data, plan=rx.RefinementPlan(stages="
            "[stage])), and it starts from the values the object holds. It "
            "frees that stage's globs alone: add the earlier stages' globs to "
            "turn_on to keep refining those rows, and pass mode, "
            "the fit limits and weights again if the last fit set them. To "
            "solve again from the last fit's answer, freeing what that fit "
            "refined, call refit(data).")

    def checkout(self, node_id: str | None = None):
        """Refused: :meth:`Refinement.checkout <rietx.refine.Refinement.checkout>`
        has no joint form.

        A joint fit keeps no history, so there is no node to return to.
        Raises ``NotImplementedError``, naming the restart from a kept result.
        That restart needs an object built from the same inputs: on this one,
        a row the kept fit did not refine stays where a later fit moved it.
        """
        raise NotImplementedError(
            "JointRefinement has no checkout: a joint fit keeps no history, so "
            "there is no node to return to. Keep each result you may want back, "
            "construct the JointRefinement again from the same inputs, with the "
            "same ties and variables, and restart from it with "
            "refit(data, result=kept). On this object a row the kept fit did "
            "not refine would stay where a later fit moved it.")

    def report(self, pattern: int, *, plan: RefinementPlan | PlanSpec | str | None = None,
               **kw):
        """The :class:`~rietx.report.FitReport` for one pattern of the last fit.

        Parameters
        ----------
        pattern
            The pattern to report on, counted from 0 in the order :meth:`fit` took them.
        plan
            The plan the fit ran, its ``PlanSpec`` or its preset name, which the
            suggested actions are checked against. ``None`` checks none.
        **kw
            Passed on to :func:`build_report`: ``top_n`` and ``min_peak_sigma``.

        Notes
        -----
        One report per pattern (WP-1341).  Every Layer 0-2 statement is
        about one pattern's residual against one compiled model, so each is
        asked of pattern ``pattern``: its curves and statistics through
        :meth:`RefinementResult.for_pattern`, its compiled model and values
        for Layers 1-2, exactly as :meth:`Refinement.report
        <rietx.refine.Refinement.report>` asks them of a single fit.  ``plan``
        supplies the Layer-2 strategy veto: a plan, its ``PlanSpec`` or a
        preset name, read as :meth:`fit` reads it.

        The specimen has one crystallite size (WP-1131), and the report says
        it once.  Its microstructure block is the joint result's, read off the
        shared column (a bank's K/L in Å⁻¹ when a bank is listed, otherwise
        pattern 0's wavelength), so every pattern's report quotes the
        same size.

        The background section reads this pattern's own absorption screen,
        and its declared peaks are screened on its own rows.  The
        identifiability section quotes the joint matrix's worst correlations
        and softest modes, the fit's, in every pattern's report (WP-2028);
        the whole joint matrix is on the result, as
        ``RefinementResult.identifiability.correlation`` (WP-1990).  The
        section has no exchangeability table, which the joint path does not run.

        The magnetic section reads this pattern's own columns of the joint
        covariance and of the directions it discarded (issue #2710), frozen
        with the result.  So a moment sum the data determine keeps its esd, as
        in a single fit, and the esd is on the scale of every parameter esd
        the joint result prints.  A saved result holds no covariance, so a
        report built from one has no such esd, joint or single.

        The report reads the result's curves and models, which come from a
        compile at the answer (:meth:`_final_compiles`, WP-1421), as a single
        fit's do.  Read off the last stage's own compile, a stage that
        broadened the peaks left their tails cut at windows sized where it
        started, and Layer 0 read the cut as residual peaks (WP-1341).
        """
        from .report import build_report

        if self._models is None or self.result_ is None:
            raise RuntimeError("call fit() first")
        n = self.n_patterns
        if not 0 <= pattern < n:
            raise IndexError(f"pattern {pattern} of a {n}-pattern fit")
        if plan is not None:
            # read as the fit that made the result read it (WP-2102), for
            # this pattern alone: a report names its own rows bare
            plan = resolve_plan(plan, self.result_.mode, _claimed_geometries(
                [m.geometry_kind for m in self._models], self.mtable)[pattern])
        answer = self._answer[pattern]
        view = self.result_.for_pattern(pattern)
        table, theta, cols, solved = answer["covariance"]
        # ``Refinement._answer_covariance``'s tuple, for this pattern's columns
        kw.setdefault("covariance", (_bare_angle_tests(view, pattern), table, theta,
                                     *_pattern_covariance(*solved, cols)))
        return build_report(
            view,
            model=self._models[pattern], values=answer["values"],
            plan=plan, structure=answer["structure"],
            instrument=answer["instrument"], held=answer["held"],
            free_paths=answer["free_paths"],
            instrument_y_refined=answer["instrument_y_refined"], **kw)

    def _freeze_answer(self, outcome) -> list[dict]:
        """What :meth:`report` reads, per pattern, beside the models.

        ``outcome`` is the solve the result was built from.  Its covariance and
        discarded directions are kept once, whole, and :meth:`report` cuts a
        pattern's columns from them (issue #2710).  Each table is copied, since
        a covariance is read through the rows it was solved on.

        Taken when the result is built, because the table is the working
        state and the result is not: a later fit that is cancelled puts the
        table back where its own stage found it, and a report that read the
        live table then would pair those values with this result's models.
        """
        last = self.result_.stages[-1] if self.result_.stages else None
        # a cell the last stage put back and held counts as free here, as every
        # other hold does (``Refinement._record_free_paths``)
        held_all = ([*last.held, *(last.cell_reset or [])]
                    if last is not None else [])
        solved = (outcome.stderr_internal, outcome.correlation,
                  outcome.discarded_subspace)
        thetas = self.mtable.split(outcome.theta)
        solved_tables = copy.deepcopy(self.mtable.tables)
        out = []
        for h, (table, structure) in enumerate(
                zip(self.mtable.tables, self.mtable.structures, strict=True)):
            held = [q for p in held_all
                    if (q := self.mtable._unscope(h, p)) is not None]
            held_set = set(held)
            moving = {q for p in self.mtable.moving_paths
                      if (q := self.mtable._unscope(h, p)) is not None}
            values = table.decode(table.x0())
            fitted_y = self._fitted_y[h]
            out.append({
                "values": values,
                "covariance": (solved_tables[h], thetas[h],
                               np.array(self.mtable.col_map(h)), solved),
                # ``Refinement._instrument_y_refined``, per pattern
                "instrument_y_refined": (fitted_y is not None
                                         and values.get(INSTRUMENT_Y) == fitted_y),
                "structure": structure.model_copy(deep=True),
                "instrument": self.mtable.instruments[h].model_copy(deep=True),
                "held": held,
                # free, tied to a free row, or held by the last stage: what
                # ``Refinement.report`` counts as refined
                "free_paths": [e.path for e in table.entries
                               if e.path in moving or e.path in held_set]})
        return out

    @contextmanager
    def _abandon_on_cancel(self, cancel, stage_name: str, completed: list, stream):
        """Make "the in-flight stage is abandoned" true of a joint fit.

        ``Refinement._abandon_on_cancel``'s rule.  A stage here writes into
        ``self.mtable`` before it solves (vary flags, a seed, the models it
        writes back), and the table *is* the working state a joint fit
        returns through :attr:`fitted_structures`.  So the whole table is
        copied when a token is present and put back on a cancel.
        """
        if cancel is None:
            yield
            return
        saved = copy.deepcopy(self.mtable)
        try:
            yield
        except RefinementCancelled as exc:
            self.mtable = saved
            exc.stage = exc.stage or stage_name
            exc.completed_stages = list(completed)
            exc.node_id = None
            if stream is not None:
                # no costs and no Rwp, as on a single fit, but the rows the
                # docstring promises on every ``stage_end``
                stream.emit("stage_end", stage=exc.stage, status="cancelled",
                            n_patterns=self.n_patterns,
                            patterns=[{"pattern_index": h}
                                        for h in range(self.n_patterns)])
            raise

    def _stage_end_rows(self, models, theta, *, braggs=None
                        ) -> tuple[float, list[dict]]:
        """The pooled Rwp and each pattern's, at the values a stage ended on.

        Computed the way :meth:`_build_result` computes the answer's, from the
        outcome's θ, but on the stage's own compile: the answer is measured on
        a compile at its values (:meth:`_final_compiles`), so the last
        ``stage_end`` differs from ``fit_end`` by the frozen windows alone.
        Never from
        ``mtable.x0()``: the combined vector is
        cached, and a commit that re-charts nothing leaves it at the stage's
        start.

        ``braggs`` is each pattern's frozen Bragg curve at ``theta`` where the
        caller already holds it (the stage's ``window_loss``; WP-2354, C2).
        """
        per = self.mtable.decode(theta)
        braggs = [None] * len(models) if braggs is None else braggs
        # one background pass a pattern: paid on every stage since
        # ``StageResult.rwp`` (WP-1334), not only when a stream listens
        curves = [m.evaluate_with_background(v, bragg=b)
                  for m, v, b in zip(models, per, braggs, strict=True)]
        y_calc, y_bkg = (list(c) for c in zip(*curves))
        rows = [{"pattern_index": h,
                 "rwp": compute_statistics(m.y_obs, yc, m.sigma, n_free=0,
                                           y_background=yb).rwp}
                for h, (m, yc, yb) in enumerate(zip(models, y_calc, y_bkg, strict=True))]
        pooled = compute_statistics(
            np.concatenate([m.y_obs for m in models]), np.concatenate(y_calc),
            np.concatenate([m.sigma for m in models]), n_free=0,
            y_background=np.concatenate(y_bkg)).rwp
        return pooled, rows

    def _run_plan(self, plan, mode, data, limits, weights, stream, cancel, *,
                  stop_before: int | None = None):
        """The stage loop, cumulative like the single-pattern runner's.

        ``stop_before`` ends it as the stage of that index (0-based) would
        start, the last stage's hold lifted, and returns nothing: the table is
        what is asked for (:meth:`_table_before`)."""
        # the single runner's read of the plan's threshold (WP-2002, B1): a
        # dataclass validates nothing, so it is checked where it is read
        phase_support_sigma = check_phase_support_sigma(plan.phase_support_sigma)
        # a "centroid" phase a tie couples to another (WP-2029): the tie verbs
        # here record nothing, so the run refuses it, before any stage writes
        # a vary flag or a seed into the joint table
        for table in self.mtable.tables:
            check_origin_ties(table)
        # staged plan, cumulative like the single-pattern runner: start all
        # fixed, free each stage's globs across every pattern, recompile each
        # pattern (⇒ per-pattern frozen discreteness) and joint-solve.
        # each pattern's orbit split, decided once at the start of the
        # fit and handed to every compile below, the single runner's
        # rule (``Refinement._decide_orbit_split``, WP-2052)
        orbit_splits = self._orbit_splits or [
            _kept_split(s, kept) for s, kept in zip(
                self.mtable.structures,
                self._answer_splits or [{}] * len(self.mtable.structures),
                strict=True)]
        # the shared structure's own findings, asked of it as declared — the
        # single-pattern path asks them before any stage for that reason
        # (DIAGNOSTIC_SCOPES: SPECIMEN) — and the plan's literal paths the
        # model will not free, a plan read decided before any stage too (FIT)
        opening_diags = (
            self._drain_twin_findings()
            + _symmetry_silence_diagnostics(self.mtable.structures[0], mode,
                                            orbit_splits[0])
            + _joint_fixed_literals(plan.stages, self.mtable)
            + _joint_site_globs(plan.stages, self.mtable))
        # the anti-bump phases as the run starts, which the stale-pair search
        # at the answer reads against (the single runner's ``stale_since``)
        stale_since = _anti_bump_start_phases(self.mtable.structures[0], mode)
        self._start_stages(self.mtable)
        self.mtable.set_vary(["*"], False)
        stage_results: list[StageResult] = []
        # (stage name, each pattern's origin rows) per stage, for
        # ORIGIN_FIXED_ON_POLAR_AXIS (``_joint_origin_findings``)
        self._origin_stages = []
        # one CELL_RUNAWAY diagnostic per stage that fired, exactly as the
        # single-pattern runner builds one per _run_stage call (review of
        # #385 finding 2) — collected here and folded into the run-level
        # diagnostics once the loop ends, since a stage here has no
        # StageReport of its own to carry it on.
        cell_runaway_diags: list[Diagnostic] = []
        # the last stage's alone, which is what the result withholds esds on
        # — ``refine._run_plan``'s ``answer_runaway``, for its reason
        answer_runaway: list[Diagnostic] = []
        models = self._start_models
        outcome = None
        carried_hold: list[str] = []
        # the previous stage's answer significance, one vector per pattern:
        # the next stage's support hold reads it beside the screen (WP-1523's
        # prior, the single runner's ``prior_significance``; WP-2003 C10)
        answer_significance: list[np.ndarray] | None = None
        # what PHASE_UNCONSTRAINED and that significance are read against
        report_sigma = _reported_support_sigma(phase_support_sigma)
        # the declared stages and the closing one, the single runner's
        # schedule (WP-2002, the sixth round's Q1 and Q2)
        # every row under both names the joint table matches a glob against,
        # for the closing stage of a plan that fixes (WP-2208)
        stages = plan.run_stages(paths=self.mtable.row_names())
        n_stages = len(stages)
        # what an earlier stage left free: the aperture lift's gate (WP-1955)
        refined_before: set[str] = set()
        # where a phase no pattern sees goes back to (WP-1301), the single
        # runner's rule (``_run_plan``)
        fit_starts = [t.fit_start() for t in self.mtable.tables]
        put_back: list[str] = []
        schedule = list(zip(stages, plan.stage_ftols(),
                            # only the LM driver runs the shift test (WP-2317 R6)
                            plan.stage_shift_tols() if self._solver == "lm"
                            else [None] * len(stages),
                            plan.stage_window_tols(),
                            plan.stage_lorentz_window_tols(), strict=True))
        # the last stage joins the list once more where its answer put a phase
        # back (below), so the loop reads the list as it goes
        for turn, (stage, ftol, shift_tol, window_tol, lorentz_tol) in enumerate(
                schedule, start=1):
            if turn - 1 == stop_before:
                if carried_hold:
                    self.mtable.set_vary(carried_hold, True)
                return None
            index = min(turn, n_stages)
            with self._abandon_on_cancel(cancel, stage.name, stage_results, stream):
                freed = self.mtable.set_vary(stage.turn_on, True)
                # what the glob matched and a hold refused (WP-1435): here only
                # the floating-origin hold (WP-1912), which the origin
                # diagnostics report from
                blocked_by_hold = self.mtable.blocked_by_hold(stage.turn_on)
                if stage.turn_off:
                    # a path the same stage fixes was not wanted free (WP-2208)
                    unwanted = set(self.mtable.blocked_by_hold(stage.turn_off))
                    blocked_by_hold = [p for p in blocked_by_hold if p not in unwanted]
                # what the stage asked for and did not get (WP-1414): a literal
                # no pattern has or a retired spelling, and — the joint fit's
                # own case — a pattern the stage's globs reached nothing of
                # while reaching another's
                unknown_paths = self.mtable.unknown_paths(
                    [*stage.turn_on, *stage.turn_off])
                unreached = self.mtable.unreached_patterns(stage.turn_on)
                # what the previous stage's answer held, which the support hold
                # reads as tried and flat (WP-2049, the single runner's ``tried``)
                tried = list(carried_hold)
                if carried_hold:
                    # lift the previous stage's hold before this one decides its
                    # own — the single-pattern runner's rule (``_run_stage``),
                    # and for its reason: a phase invisible then may be plain now,
                    # and a cumulative plan need not name its cell again
                    self.mtable.set_vary(carried_hold, True)
                    carried_hold = []
                # the stage's fixes, after its frees and the lift above, the
                # single runner's order (``_run_stage``, WP-2208)
                # ``fixed`` names only what the fix took out of the free set
                fixed: list[str] = []
                kept_by_setting: list[str] = []
                if stage.turn_off:
                    was_free = self.mtable.free_rows()
                    fixed = [p for p in self.mtable.set_vary(stage.turn_off, False)
                             if p in was_free]
                    # a row the caller set to refine stays free, as in the
                    # single runner (WP-2341, clause 4)
                    flagged = self.mtable.rows_with_setting(True)
                    kept_by_setting = [p for p in fixed if p in flagged]
                    if kept_by_setting:
                        self.mtable.set_vary(kept_by_setting, True)
                        fixed = [p for p in fixed if p not in flagged]
                if fixed:
                    gone = set(fixed)
                    freed = [p for p in freed if p not in gone]
                if mode != "rietveld":
                    # the single runner's drop (``_run_stage``): what an
                    # intensity model force-fixes leaves θ, by what each
                    # column moves in every pattern, before any seed writes
                    dead = _joint_mode_fixed(self.mtable, mode)
                    if dead:
                        self.mtable.set_vary(dead, False)
                        gone = set(dead)
                        freed = [p for p in freed if p not in gone]
                # the λ fence on the set this stage leaves free, before its own
                # holds (``Refinement._solve_stage``, WP-2148)
                self.mtable.settle_cells()
                # the single runner's refusal (``_run_stage``, WP-1805): a body
                # turn free in two directions of three, in any pattern's table
                named = self.mtable._canonical
                live = {named(h, p) for h, tab in enumerate(self.mtable.tables)
                        for p in tab.columns_that_move()}
                for h, tab in enumerate(self.mtable.tables):
                    tab.refuse_partial_turns(joint=True)
                    tab.refuse_free_internals(joint=True, live=live,
                                              scoped=lambda p, h=h: named(h, p))
                # the axial pair as one number, pattern by pattern, before the
                # lift (``Refinement._tie_axial_ratios``, WP-2012)
                tied = self.mtable.tie_axial_ratios() if stage.tie_axial_ratios else {}
                freed = [p for p in freed if p not in tied]
                seeded: dict[str, float] = {}
                # the single-pattern runner's lift (``_run_stage``,
                # WP-1955): an FCJ aperture this stage frees on zero starts
                # off it, unless an earlier stage already refined it and this
                # one asks for no start itself, before the plan's seed
                mt = self.mtable
                scales: dict[int, float] = {}

                def scale_of(h, scales=scales, stage=stage):
                    """The lift's size on pattern ``h`` (WP-2012)."""
                    if h not in scales:
                        tab = mt.tables[h]
                        if models is None:
                            mt.apply_to_models()
                        model = models[h] if models is not None else _compile_pattern(
                            h, len(data), mt.structures[h], mt.instruments[h],
                            data[h], mode=mode, limits=limits[h],
                            orbit_split=orbit_splits[h])
                        scales[h] = axial_start_scale(model, tab.decode(tab.x0()))
                    return scales[h]

                for path in apertures_to_lift(
                        [p for p in freed if p not in refined_before or stage.seed]):
                    # a shared ratio starts where its narrowest pattern asks
                    owner = mt._owner(path)
                    owners = range(len(mt.tables)) if owner is None else [owner]
                    h = owners[0]
                    if not any(mt.tables[k].on_floor([mt._unscope(k, path)])
                               for k in owners):
                        continue
                    # the partner's live value, so S/L's lift is already in it
                    start = axial_lift_start(mt._unscope(h, path), mt.tables[h],
                                             min(scale_of(k) for k in owners))
                    seeded.update(dict.fromkeys(
                        mt.seed_floored([path], start), start))
                refined_before.update(self.mtable.free_paths)
                if stage.seed:
                    seeded.update(dict.fromkeys(
                        self.mtable.seed_floored(freed, stage.seed), stage.seed))
                if stage.strain_seed:
                    # the single runner's second seed (``_run_stage``): the
                    # Stephens DOFs are unbounded below, so the seed above
                    # never sees them; each enters ``seeded`` at the value
                    # written, before the support hold reads it
                    seeded.update(_seeded_values(
                        self.mtable,
                        self.mtable.seed_stephens(freed, stage.strain_seed)))
                previous = models
                # the single runner's move (``_run_stage``, WP-2018 C12, ruled
                # by the maintainer 2026-11-17): under LM a Stephens block
                # that starts outside any pattern's cone, on that pattern's
                # compiled reflections, moves onto the isotropic ray, the
                # move recorded, and the stage compiles again from there
                strain_moved: dict[str, float] = {}
                while True:
                    self.mtable.apply_to_models()
                    # the single-pattern runner's rule (``_run_stage``, #598): the
                    # moment frames follow the cell this stage starts from, and the
                    # compile reads the DOFs in the table's frames, not its own
                    self.mtable.reframe_moments()
                    # one compiler per pattern, chosen by the (pattern,
                    # instrument) pair at the single fit's one routing point
                    # (``refine._compile_for``, T-5), so a bank compiles here as
                    # it does there; ``lim`` is on each pattern's own axis
                    models = [
                        _compile_pattern(
                            h, len(data), s, ins, d, mode=mode, limits=lim,
                            moving_paths=set(tab.moving_paths),
                            restraint_weight_scale=stage.restraint_weight_scale,
                            window_area_tol=recorded_window_tol(window_tol),
                            orbit_split=split, lorentz_window_tol=lorentz_tol)
                        for h, (s, ins, d, lim, tab, split) in enumerate(zip(
                            self.mtable.structures, self.mtable.instruments, data,
                            limits, self.mtable.tables, orbit_splits,
                            strict=True))]
                    models = self._as_fitted(models, data)
                    self.mtable.push_moment_frames(models)
                    outside = ({h: [b.removesuffix(".microstrain") for b in
                                    strain_cone_outside(m, tab, tab.x0())]
                                for h, (m, tab) in enumerate(
                                    zip(models, self.mtable.tables, strict=True))}
                               if self._solver == "lm" and not strain_moved else {})
                    moved = (self.mtable.move_stephens_onto_ray(
                        outside, stage.strain_seed or STRAIN_SEED_PPM)
                        if any(outside.values()) else {})
                    if not moved:
                        break
                    strain_moved.update(moved)
                    seeded.update(_seeded_values(self.mtable, list(moved)))
                if mode == "pawley":
                    _seed_joint_pawley(models, previous)
                pawley_start = ([None if m.pawley is None else m.pawley_x0()
                                 for m in models] if mode == "pawley" else None)
                stage_ftol = {} if ftol is None else {"ftol": ftol}
                # the shift test (WP-2317 R6), on the joint columns
                if shift_tol is not None:
                    stage_ftol["shift_tol"] = shift_tol
                    # held back as a single fit's is (#2721)
                    stage_ftol["fall_tol"] = plan._fall_tol()
                if self._profile_stop is not None:
                    stage_ftol["profile_stop"] = self._profile_stop
                # A phase the data cannot see is flat here too (WP-1301), and
                # each entry is judged where it lives (``_unseen``, WP-1325): a
                # shared cell only when no pattern sees the phase, and a
                # per-pattern cell wherever its own pattern cannot.
                # ``freed`` is derived from this whenever the hold moves, so the
                # record's ``freed``/``held`` stay disjoint however the stage ends
                # — the single-pattern runner's rule (``_run_stage``)
                declared_freed = list(freed)
                # what each column moves, read while every one is still free:
                # the hold's record (``StageResult.held_reach``, WP-1342)
                reach = _joint_column_reach(self.mtable)
                # a seed moved these phases off the values the previous
                # answer's significance was read at, so the hold drops that
                # reading for them (``refine._run_stage``'s rule)
                seeded_phases = (_joint_phases_reached(list(seeded), reach)
                                 if seeded else set())
                # a profile's refit takes no phase hold of its own and collapses
                # none at its answer, the single runner's rule (WP-2018 Q8)
                held, unseen = (
                    ([], [set() for _ in models]) if self._fit_holds_only
                    else _hold_unsupported_phases_multi(
                        models, self.mtable, reach, phase_support_sigma,
                        prior=answer_significance, seeded_phases=seeded_phases,
                        tried=tried))
                held_reach = _joint_reach_beyond_self(held, reach)
                # a phase whose scales and displacement parameters the ranges
                # cannot separate (WP-1534): the single runner's probe, asked of
                # every pattern at once; kept apart from the support hold, since
                # it rests on the frozen reflection lists and is never released
                ridge_hold, scale_b_held = _hold_scale_b_ridges_multi(
                    models, self.mtable, weights=weights)
                # and a moment direction no pattern can see (WP-1327, #600):
                # the single-pattern runner's second hold, kept apart for the
                # same reason — each is asked again of the answer by its own test
                moment_hold, flat_axes, moment_turned = _hold_flat_moments_multi(
                    models, self.mtable)
                # and an instrument width whose specimen twin is free in every
                # pattern's sums (WP-2002), never asked again
                twin_hold, width_twins_held = _hold_width_twins_multi(
                    self.mtable, unseen)
                held_reach.update(_joint_reach_beyond_self(twin_hold, reach))
                support_hold = held
                held = held + ridge_hold + moment_hold + twin_hold
                if held:
                    held_set = set(held)
                    freed = [p for p in declared_freed if p not in held_set]
                self._emit_stage_start(stream, stage, index, n_stages, models,
                                       freed=freed, held=held,
                                       unknown_paths=unknown_paths,
                                       unreached=unreached)
                start_values = self.mtable.decode(self.mtable.x0())
                # and the frames its moment DOFs are numbers in, which the
                # answer can rebuild (``_reframe_at_answer_multi``)
                start_frames = [t.moment_frames() for t in self.mtable.tables]
                # a "centroid" phase's origin rows, once per structure (WP-2029):
                # built here, where the holds above have decided the free set,
                # as the single runner builds them (``_run_stage``)
                stage_origins = [self._attach_joint_origin(models, weights)]
                outcome = run_multi_least_squares(models, self.mtable, weights=weights,
                                                  max_iter=stage.max_iter,
                                                  backend=self._backend,
                                                  solver=self._solver,
                                                  events=stream, stage=stage.name,
                                                  cancel=cancel,
                                                  **stage_ftol)
                signs = self.mtable.commit(outcome.theta)
                if signs is not None:
                    # a moment committed in its principal chart (#604): the
                    # combined x0 is cached, so it is rebuilt before it is read
                    self.mtable._rebuild_columns()
                    outcome = rechart_outcome(outcome, self.mtable.x0(), signs,
                                              self.mtable.free_paths)
                # A phase's own support can stay above phase_support_sigma in
                # every pattern and its shared cell still walk to nonsense — the
                # single-pattern runner's own joint-degeneracy gap
                # (CELL_SAFETY_FRACTION's docstring), unaffected by which runner
                # is asking.  Checked on the outcome, never as a bound the solver
                # saw (review of #385 finding 2); the cell goes back to where the
                # stage found it before the answer is measured below, and is held
                # for the second solve with the collapse's paths (WP-2002, B8).
                cell_runaway = _reset_cell_runaway_multi(self.mtable, start_values)
                # a cell a free coefficient drives is invisible to the reset
                # above by construction — named, never put back (WP-2028)
                unresolved = _vars_driven_cell_escapes_multi(self.mtable,
                                                             start_values)
                if cell_runaway:
                    self.mtable._rebuild_columns()
                    outcome = dataclasses.replace(outcome, theta=self.mtable.x0())
                # a solve stopped on a non-finite model handed back the
                # stage's start (WP-2048): the stage ends there, so there is no
                # answer to re-measure and no second solve
                stopped = outcome.non_finite is not None
                released, collapsed, restored, m_turned = [], [], [], []
                reframed: list[str] = []
                support: list[np.ndarray] | None = None
                support_held: list[str] = []
                if not stopped:
                    moment_set = set(moment_hold)
                    # one measurement, two questions (WP-1523): the release and
                    # the collapse read the scale's marginal significance, a
                    # held phase measured with its held columns free
                    support = (None if self._fit_holds_only
                               else _joint_answer_significance(
                                   models, self.mtable, outcome, list(support_hold),
                                   held_reach, self._backend, sigma=report_sigma))
                    # the free columns as the solve left them, read before the
                    # collapse takes any out of θ, so a collapsed column's reach is
                    # on the record beside the stage-start hold's
                    reach = _joint_column_reach(self.mtable)
                    if not self._fit_holds_only:
                        released, collapsed = _rehold_multi(
                            models, self.mtable, list(support_hold), start_values,
                            held_reach=held_reach, reach=reach,
                            sigma=phase_support_sigma, support=support)
                    held_reach.update(_joint_reach_beyond_self(collapsed, reach))
                    # the support hold's columns once the release and the
                    # collapse have acted, whose phases keep the reading the
                    # hold was decided on past a second solve
                    support_held = ([p for p in support_hold if p not in set(released)]
                                    + list(collapsed))
                    # ``StageResult.collapsed``: the restored columns alone, taken
                    # before the late scale-B hold joins ``collapsed`` below, since
                    # that one holds a released phase's B where it stands
                    restored = list(collapsed)
                    if released:
                        # a phase the support hold released is asked before its second
                        # solve, or that solve runs on the ridge unflagged (the single
                        # runner's ``late_hold``); read off what each released
                        # column moves, since a parametric coefficient's own name
                        # carries no phase (WP-1342)
                        back = _joint_phases_reached(released, held_reach)
                        late, late_sep = _hold_scale_b_ridges_multi(
                            models, self.mtable, back, weights)
                        if late:
                            late_set = set(late)
                            released = [p for p in released if p not in late_set]
                            collapsed = collapsed + late
                            scale_b_held.update(late_sep)
                    # the moment questions in the answer's frame, the single
                    # runner's rule (``refine._reframe_at_answer``)
                    m_held = [p for p in held if p in moment_set]
                    reframed = _reframe_at_answer_multi(models, self.mtable, m_held)
                    m_released, m_collapsed, m_axes, m_turned = _rehold_flat_moments_multi(
                        models, self.mtable, m_held, start_values, moment_turned,
                        reframed, start_frames)
                    released, collapsed = released + m_released, collapsed + m_collapsed
                    restored = restored + m_collapsed
                    for site, axis in m_axes.items():
                        flat_axes.setdefault(site, axis)
                    moment_turned = moment_turned + m_turned
                # the reset's hold takes what the collapse left, the single
                # runner's rule: a path both reach is the collapse's, in ``held``
                collapsed_set = set(collapsed)
                reset_hold = list(dict.fromkeys(p for p, _, _ in cell_runaway
                                                if p not in collapsed_set))
                if reset_hold:
                    reset_hold = self.mtable.set_vary(reset_hold, False)
                cell_reset = list(reset_hold)
                if released or collapsed or m_turned or reset_hold or reframed:
                    released_set = set(released)
                    held = list(dict.fromkeys(p for p in held + collapsed
                                              if p not in released_set))
                    held_set = set(held)
                    freed = [p for p in declared_freed
                             if p not in held_set and p not in reset_hold]
                    # the resumed half gets its own stage_start, since its
                    # free vector differs (the single fit's rule, WP-1301)
                    self._emit_stage_start(stream, stage, index, n_stages, models,
                                           freed=list(released), held=held,
                                           released=list(released),
                                           unknown_paths=unknown_paths,
                                           unreached=unreached)
                    # the origin rows follow the free set the release or the
                    # collapse has just changed (the single runner's rule)
                    # and the first solve's rows stay on the record: the new
                    # free set may no longer slide a phase it restrained
                    stage_origins.append(self._attach_joint_origin(models, weights))
                    second = run_multi_least_squares(
                        models, self.mtable, weights=weights,
                        max_iter=stage.max_iter, backend=self._backend,
                        solver=self._solver, events=stream, stage=stage.name,
                        cancel=cancel,
                        **stage_ftol)
                    if second.non_finite is not None:
                        # the single runner's rule (WP-2048): every value back
                        # where the stage found it, with nothing committed,
                        # a Pawley block's intensities with them
                        _restore_stage_start(models, self.mtable, start_values,
                                             start_frames)
                        if pawley_start is not None:
                            for m, x in zip(models, pawley_start, strict=True):
                                if x is not None:
                                    m.set_pawley_intensities(x)
                        second = dataclasses.replace(
                            second, theta=self.mtable.x0(),
                            cost_final=outcome.cost_initial)
                    else:
                        signs = self.mtable.commit(second.theta)
                        if signs is not None:
                            self.mtable._rebuild_columns()
                            second = rechart_outcome(second, self.mtable.x0(), signs,
                                                     self.mtable.free_paths)
                    # asked again, and with no third solve the cell goes back and
                    # stays a free column of this answer, its esd withheld (the
                    # single runner's rule)
                    second_runaway = [
                        CellReset(*c, escaped=c.escaped, held=False)
                        for c in _reset_cell_runaway_multi(self.mtable, start_values)]
                    if second_runaway:
                        self.mtable._rebuild_columns()
                        # a frame rebuilt at the answer was built at the
                        # escaped cell: rebuilt at the cell put back, the
                        # single runner's rule (review of #1908)
                        if reframed and self.mtable.reframe_moments_at_values():
                            self.mtable.push_moment_frames(models)
                        cell_runaway = cell_runaway + second_runaway
                        put_back = [p for p, _, _ in second_runaway]
                        cell_reset = cell_reset + put_back
                        freed = [p for p in freed if p not in put_back]
                        second = dataclasses.replace(second, theta=self.mtable.x0())
                    unresolved = _merge_unresolved(
                        unresolved,
                        _vars_driven_cell_escapes_multi(self.mtable, start_values))
                    outcome = dataclasses.replace(
                        second, cost_initial=outcome.cost_initial,
                        n_iterations=outcome.n_iterations + second.n_iterations,
                        n_constraint_truncations=(outcome.n_constraint_truncations
                                                  + second.n_constraint_truncations),
                        truncated_by={k: (outcome.truncated_by.get(k, 0)
                                          + second.truncated_by.get(k, 0))
                                      for k in {**outcome.truncated_by,
                                                **second.truncated_by}},
                        # summed for the same reason the truncations are: the stage
                        # ran twice and the count is a fact about its whole search
                        n_degenerate_cell_probes=(outcome.n_degenerate_cell_probes
                                                  + second.n_degenerate_cell_probes),
                        n_lapack_fallbacks=(outcome.n_lapack_fallbacks
                                            + second.n_lapack_fallbacks))
                    if support is not None:
                        # the significance the next stage and the result read.
                        # A phase the support hold still holds keeps the
                        # reading its hold was decided on, so the hold and
                        # PHASE_UNCONSTRAINED cannot disagree; every other
                        # phase is read again off the second solve
                        decided = support
                        support = _joint_answer_significance(
                            models, self.mtable, outcome, [], held_reach,
                            self._backend, sigma=report_sigma)
                        for h, ip in _joint_held_phase_pairs(
                                self.mtable, support_held, held_reach):
                            support[h][ip] = decided[h][ip]
                answer_significance = support
                # what no pattern's answer sees keeps no λ fixed there in the
                # next stage (``Refinement._solve_stage``)
                cut = (np.nextafter(0.0, 1.0) if phase_support_sigma is None
                       else phase_support_sigma)
                for h, table in enumerate(self.mtable.tables):
                    table.note_unseen(ip for ip, z in enumerate(
                        () if support is None or mode != "rietveld" else support[h])
                        if z < cut)
                self.mtable.note_measured()
                runaway_diag = _cell_runaway_diagnostic(cell_runaway, unresolved)
                answer_runaway = [] if runaway_diag is None else [runaway_diag]
                if runaway_diag is not None:
                    cell_runaway_diags.append(runaway_diag)
                # per stage, like the reset's: the list is every stage's own
                # finding the joint result carries (WP-2048)
                stop_diag = _non_finite_diagnostic(stage.name, outcome)
                if stop_diag is not None:
                    cell_runaway_diags.append(stop_diag)
                self.mtable.apply_to_models()
                # the reset's hold is lifted by the next stage with the others
                carried_hold = list(held) + reset_hold
                # the record of the turn (#599), for the sites still held at the
                # answer: a site in ``moment_flat_axes`` and not in
                # ``moment_turned`` was held where it was
                kept_axes = {b: a for b, a in flat_axes.items()
                             if f"{b}.moment.dof2" in set(held)}
                # the support hold's columns still held at the answer, each
                # with what else it stopped (WP-1342's record, scoped as the
                # joint result spells a row)
                still = set(held)
                # what each pattern's frozen windows drop at the answer
                # (WP-2047); the record keeps the worst.  Each frozen Bragg
                # curve is computed once, for the loss and the Rwp below
                # (WP-2354, C2)
                answer = self.mtable.decode(outcome.theta)
                for h, (v, start, tab) in enumerate(zip(
                        answer, start_values, self.mtable.tables, strict=True)):
                    if _refined_y(v, start, tab):
                        self._fitted_y[h] = v[INSTRUMENT_Y]
                braggs = [m.bragg_component(v) for m, v in zip(models, answer,
                                                               strict=True)]
                losses = [x for x in (window_loss(m, v, frozen=b) for m, v, b in zip(
                    models, answer, braggs, strict=True))
                    if x is not None]
                if (self._answer_windows is not None and losses
                        and max(losses) > recorded_window_tol(window_tol)):
                    # a trial whose peaks left the fit's windows sizes its own
                    # from here, the single runner's rule (``_run_stage``)
                    self._answer_windows = None
                # the pooled Rwp at the answer, on the stage's own compile: the
                # record's and the ``stage_end`` event's one number (WP-1334)
                rwp, rows = self._stage_end_rows(models, outcome.theta,
                                                 braggs=braggs)
                self._origin_stages.extend((stage.name, o) for o in stage_origins)
                this_stage = StageResult(
                    name=stage.name, status=outcome.status,
                    n_iterations=outcome.n_iterations,
                    cost_initial=outcome.cost_initial, cost_final=outcome.cost_final,
                    freed=freed,
                    n_constraint_truncations=outcome.n_constraint_truncations,
                    n_degenerate_cell_probes=outcome.n_degenerate_cell_probes,
                    n_lapack_fallbacks=outcome.n_lapack_fallbacks,
                    ftol=ftol, window_area_tol=window_tol,
                    shift_over_esd_tol=shift_tol,
                    shift_over_esd=outcome.shift_over_esd,
                    predicted_chi2_reduction=outcome.predicted_chi2_reduction,
                    held=held, released=released,
                    held_reach={c: v for c, v in held_reach.items() if c in still},
                    scale_b_held=dict(scale_b_held),
                    width_twins_held=width_twins_held,
                    moment_flat_axes=kept_axes,
                    moment_turned=[b for b in kept_axes if b in moment_turned],
                    unknown_paths=unknown_paths, unreached_patterns=unreached,
                    seeded=seeded, tied=tied, strain_start_moved=strain_moved,
                    blocked_by_hold=blocked_by_hold, fixed=fixed,
                    kept_by_setting=kept_by_setting,
                    moment_angle_tests=outcome.moment_angle_tests,
                    cell_reset=cell_reset,
                    collapsed=_and_held(restored, put_back, held),
                    window_loss=max(losses) if losses else None, rwp=rwp,
                    termination=outcome.termination or None)
                if turn > n_stages:
                    this_stage = _solved_twice(stage_results.pop(), this_stage)
                stage_results.append(this_stage)
                if stream is not None:
                    stream.emit("stage_end", stage=stage.name, status=outcome.status,
                                n_iterations=outcome.n_iterations,
                                termination=outcome.termination,
                                cost_initial=outcome.cost_initial,
                                cost_final=outcome.cost_final, rwp=rwp,
                                held=list(held), released=list(released),
                                n_patterns=self.n_patterns, patterns=rows,
                                window_loss=stage_results[-1].window_loss)
                for h, (first, _, _) in enumerate(fit_starts):
                    # a seeded row goes back to its seed (``_run_stage``)
                    first.update({b: start_values[h][b] for p in seeded
                                  if (b := self.mtable._unscope(h, p)) in first})
                back = [p for p in support_held if p in still]
                if support is not None and index < n_stages:
                    # and one that fell out of sight in the last solve, still
                    # free (the single runner's rule)
                    back += _unsupported_paths_multi(
                        self.mtable, _joint_unsupported_phases(
                            models, self.mtable, phase_support_sigma, support))
                put_back = (_put_back_multi(models, self.mtable, fit_starts, back,
                                            held_reach)
                            if not stopped and turn <= n_stages else [])
                if put_back and index == n_stages:
                    # nothing follows to solve from there, so this stage does,
                    # with no seed, as the single runner's ``_solve_again``
                    schedule.append((dataclasses.replace(
                        stage, seed=None, strain_seed=None),
                        ftol, shift_tol, window_tol, lorentz_tol))

        assert models is not None and outcome is not None
        # the result's curves and statistics from a compile at the values it
        # returns, never the last stage's start-of-stage one (#272, WP-1421)
        models, recompiled, curves = self._final_compiles(
            models, outcome, data, limits, window_tol)
        opening_diags = [*opening_diags, *recompiled,
                         *_restraint_pairs_stale_diagnostics(
                             self.mtable.structures[0], stale_since),
                         *_body_contacts_unchecked_diagnostics(
                             self.mtable.structures[0], stale_since),
                         *_restraints_not_applied_diagnostics(
                             self.mtable.structures[0], mode,
                             set().union(*(_moved_paths(t, (
                                 p.removeprefix(f"pattern.{h}.")
                                 for s in stage_results for p in s.freed))
                                 for h, t in enumerate(self.mtable.tables))))]
        # an intensity model reads the screen alone (``_joint_answer_significance``
        # returns it unmeasured), so the result does not call it decided, the
        # single fit's rule (``StageResult.significance``)
        return (models, outcome, stage_results, cell_runaway_diags,
                answer_runaway, opening_diags,
                answer_significance if mode == "rietveld" else None, curves)

    def _as_fitted(self, models, data: list[PatternData]) -> list:
        """A trial's compiles on the peak windows and at the σ of the fit it is
        read against, pattern by pattern (``Refinement._on_fitted_windows`` and
        ``_weigh_as_fitted``).  ``models`` unchanged on a fit a caller holds."""
        if self._answer_windows is not None:
            models = [share_windows(m, a) for m, a in
                      zip(models, self._answer_windows, strict=True)]
        for model, d, fitted in zip(models, data, self._fitted_sigma or (), strict=False):
            Refinement._weigh_as_fitted(model, d, fitted)
        return models

    def _final_compiles(self, models, outcome, data, limits, window_tol):
        """One compile per pattern at the values the result returns.

        ``Refinement._final_compile``'s rule, one runner over (WP-1421): each
        stage's compile froze its windows and FCJ node counts at the values
        the stage started from, so a last stage that broadened the peaks left
        their tails cut, and the joint report read the cut as residual peaks
        (WP-1341: 44 and 27 on the WP-1131 size pair, 0 and 0 here).  Built
        with the last stage's own discrete settings and nothing else changed.
        The solve, the covariance, every esd, the weights (the solve's σ,
        WP-1309) and the origin rows (WP-1912) stay the solve's, exactly as
        there.

        A Pawley fit's intensities are extracted once more on these windows,
        each pattern's own, and its blocks keep the solve's esds: the single
        fit's rule too (``refine._on_answer_windows``, #2648).

        The third element returned is the reported models' per-pattern
        ``(y_calc, y_bkg)`` at the answer, which :meth:`_build_result` reads
        (WP-2354, C2).
        """
        values = [t.decode(th) for t, th in zip(
            self.mtable.tables, self.mtable.split(outcome.theta), strict=True)]
        # each at the solve's orbit split, as the single runner's (WP-2052)
        fresh = [
            _compile_for(s, ins, d, mode=old.mode, limits=lim,
                         moving_paths=set(tab.moving_paths),
                         restraint_weight_scale=old.restraint_weight_scale,
                         window_area_tol=recorded_window_tol(window_tol),
                         orbit_split=orbit_split_of(old),
                         lorentz_window_tol=getattr(old, "lorentz_window_tol", None))
            for s, ins, d, lim, tab, old in zip(
                self.mtable.structures, self.mtable.instruments, data, limits,
                self.mtable.tables, models, strict=True)]
        fresh = self._as_fitted(fresh, data)
        # the solve's moment frames, never the fresh compiles' (#598)
        self.mtable.push_moment_frames(fresh)
        curves = []
        for h, (old, v) in enumerate(zip(models, values, strict=True)):
            fresh[h].sigma = old.sigma
            fresh[h].origin = old.origin
            fresh[h], _ = _on_answer_windows(old, fresh[h], v,
                                             extract=outcome.non_finite is None)
            curves.append(fresh[h].evaluate_with_background(v))
        # the patterns share one set of coordinates, so the shared
        # structure's sites are asked once, as the opening findings are
        kept = (_multiplicity_kept_diagnostics(self.mtable.structures[0],
                                               orbit_split_of(fresh[0]), joint=True)
                if fresh[0].mode == "rietveld" else [])
        # the single fit's ``_settle_landed_sites``, once at the answer: every
        # stage here solves on the one table, so no build reads a flag between
        # stages (WP-2418)
        for s, table in zip(self.mtable.structures, self.mtable.tables, strict=True):
            keep_body_sites(s, table.body_sites)
        landed = [clear_fixed_site_flags(s, to=None) for s in self.mtable.structures]
        for s in self.mtable.structures:
            keep_landed_tensors(s)
        self._answer_splits = [_split_by_site(orbit_split_of(m), s)
                               for m, s in zip(fresh, self.mtable.structures, strict=True)]
        kept += _landed_diagnostics(landed[0])
        return fresh, kept, curves

    def _attach_joint_origin(self, models, weights) -> list:
        """Each pattern's ``model.origin`` for the solve about to run (WP-2029).

        A ``"centroid"`` phase's rows go in once per structure, weighted by
        every pattern's curvature (``model.origin.compile_joint_origin``):
        the first pattern that slides it carries them, and the others none.
        Returns what it attached, one entry per pattern.
        """
        from .model.origin import compile_joint_origin

        mt = self.mtable
        origins = compile_joint_origin(models, mt.tables, mt._canonical, weights)
        for model, origin in zip(models, origins, strict=True):
            model.origin = origin
        return origins

    def _emit_stage_start(self, stream, stage, index, n_stages, models, *,
                          freed, held, unknown_paths, unreached, **extra) -> None:
        """One ``stage_start``, the single fit's fields plus the pattern rows."""
        if stream is None:
            return
        stream.emit("stage_start", stage=stage.name, turn_on=list(stage.turn_on),
                    freed=list(freed), n_free=len(self.mtable.free_paths),
                    free_paths=list(self.mtable.free_paths), held=list(held),
                    unknown_paths=list(unknown_paths),
                    n_points=sum(m.n_points for m in models),
                    index=index, n_stages=n_stages,
                    n_patterns=self.n_patterns,
                    patterns=[{"pattern_index": h, "n_points": m.n_points,
                                 "unreached": list(unreached.get(h, []))}
                                for h, m in enumerate(models)],
                    **extra)

    def _build_result(self, models, outcome, weights, correlation_guard,
                      stage_results, cell_runaway_diags=(),
                      answer_runaway=(), opening_diags=(),
                      phase_support_sigma: float | None = PHASE_SUPPORT_SIGMA,
                      significance: list[np.ndarray] | None = None,
                      curves: list[tuple[np.ndarray, np.ndarray]] | None = None
                      ) -> RefinementResult:
        mt = self.mtable
        # the threshold PHASE_UNCONSTRAINED and the parametric screen report
        # against: the hold's own, or the default with the hold off (WP-2002 B1)
        support_sigma = _reported_support_sigma(phase_support_sigma)
        n = mt.n_patterns
        # what the last stage's own holds froze, read as free where the
        # wavelength clause names its pin (review of PR #1575, item 2)
        run_held = ({*stage_results[-1].held, *(stage_results[-1].cell_reset or [])}
                    if stage_results else set())
        thetas = mt.split(outcome.theta)
        stderr = outcome.stderr_internal
        corr = outcome.correlation
        # the joint solve's whole correlation matrix, the one ``_top_diagnostics``
        # thresholds (WP-1990, ruled on #1475), with a pair the data do not
        # determine blanked as ``check_guards`` blanks it (WP-2050); ``None``
        # where it was not formed.  The esds below read the solver's own.
        free_joint = list(mt.free_paths)
        resolved = answer_correlation(
            outcome, free_joint, col_maps=[mt.col_map(h) for h in range(n)],
            withheld=self._withheld_columns(answer_runaway))
        quoted = quoted_correlation(resolved, outcome, free_joint)
        joint_correlation = (
            CorrelationMatrix.from_square(free_joint, quoted)
            if quoted is not None and len(free_joint) > 1
            and np.shape(quoted) == (len(free_joint),) * 2 else None)
        n_data = [m.n_points for m in models]
        data_off = np.concatenate([[0], np.cumsum(n_data)]).astype(int)

        # each pattern's physical esds, then the one bound test ------------------
        # Both run before the per-pattern loop.  The declared-peak
        # diagnostics inside it read the test's FLOOR_HIT half (WP-2141), and
        # the test's tied half reads these esds.
        # (zip rather than a second ``for h in range(n)``: the meta-tests in
        # tests/test_multi_diagnostics.py find the per-pattern loop by it)
        # The slices are kept for the loop: with a correlation matrix each is
        # a dense copy, taken once per pattern.
        per_stderr, per_corr, per_esds = [], [], []
        # a tie the data determine keeps its esd (WP-2230), per pattern's
        # columns as the esds are
        sub = outcome.discarded_subspace
        for h_table, h_theta, cm in zip(mt.tables, thetas,
                                        map(mt.col_map, range(n))):
            s_h, corr_h, sub_h = _pattern_covariance(stderr, corr, sub, cm)
            per_stderr.append(s_h)
            per_corr.append(corr_h)
            per_esds.append(h_table.stderr_physical(
                h_theta, s_h, corr_h, discarded=sub_h)
                if s_h is not None else {})
        # one bound test, three consumers: the rows' at_bound flag, the
        # BOUND_HIT/FLOOR_HIT diagnostics (WP-1076, WP-1929) and the
        # declared-peak diagnostics (WP-2141)
        undetermined = undetermined_bounds(outcome, mt.free_paths)
        at_bounds = bound_findings(
            solved_bounds(outcome, mt.bounds()), mt.free_paths, outcome.theta,
            cos=outcome.residual_cosine, esd=outcome.stderr_internal,
            active=_exact_active_bounds(outcome), undetermined=undetermined)
        # a tied value the LM step held on its own limit, per pattern, a
        # shared entry once and bare (WP-1325, ``staged.tied_bound_findings``)
        pressed = pressed_tied_paths(pressed_blocks(outcome))
        if pressed and per_esds:
            seen_shared: set[str] = set()
            for h, table in enumerate(mt.tables):
                for f in tied_bound_findings(table, pressed, per_esds[h],
                                             scope=f"pattern.{h}."):
                    base = f.paths[0].removeprefix(f"pattern.{h}.")
                    e = table.entries[table._paths[base]]
                    if _row_shared(mt, e):
                        if base in seen_shared:
                            continue
                        seen_shared.add(base)
                        f = dataclasses.replace(f, paths=(base,), message=base)
                    at_bounds.append(f)

        # per-pattern slices ---------------------------------------------------
        per_values, per_ycalc, per_ybkg = [], [], []
        # each pattern's FLOOR_HIT paths in its own spelling, closed over
        # its ties: read by the declared-peak diagnostics in the loop and
        # pattern 0's by the microstructure block after it
        per_floors: list[set[str]] = []
        per_pattern: list[PatternResult] = []
        absorption_table: dict[str, float] = {}
        peak_table: dict[str, float] = {}
        rough_table: dict[str, float] = {}
        joint_unmeasured = _joint_unmeasured_phases(models, mt, stage_results)
        # which restraints the joint residual held once (WP-1995)
        shared = _joint_restraint_shared(models, mt)
        restraint_reports = []
        for h in range(n):
            table = mt.tables[h]
            model = models[h]
            struct = mt.structures[h]
            values = table.decode(thetas[h])
            # each model's own curves at the answer, evaluated once by
            # ``_final_compiles`` (WP-2354, C2)
            if curves is None:
                y_calc = model.evaluate(values)
                y_bkg = model.background(values)
            else:
                y_calc, y_bkg = curves[h]
            per_values.append(values)
            per_ycalc.append(y_calc)
            per_ybkg.append(y_bkg)

            cm = mt.col_map(h)
            s_h, corr_h, esd_h = per_stderr[h], per_corr[h], per_esds[h]

            # a Pawley block's intensities are this pattern's free
            # parameters too, mirroring the single fit's ``count_free_parameters``
            n_free_h = (mt.n_shared + len(mt.per_hist_paths[h])
                        + (0 if model.pawley is None else model.pawley.n))
            stats = compute_statistics(model.y_obs, y_calc, model.sigma,
                                       n_free=n_free_h, y_background=y_bkg)
            # the single fit's builder, blind-scale rule and finding included
            # (WP-1463); rows are addressed as this surface spells them.
            # Rietveld only, as there (``refine._build_result``): a Pawley
            # fit force-fixes every scale, so a fraction would be the start's.
            # What each fraction rests on in this pattern (WP-2073): the
            # support of the phase's scale **in pattern h**, the reading a
            # per-pattern hold of h's copy is decided on (``_unseen``), and
            # the answer stage's holds, the bound test's paths and a scale no
            # column moves, scoped to h.
            # It is not the number PHASE_UNCONSTRAINED's joint statement
            # decides on, which is the largest reading over the patterns
            # (``per_support.max(axis=0)`` below): a row quotes the scale its
            # own fraction is formed from, so a phase plain in one pattern and
            # absent from another reads high in one row and low in the other
            # while no finding fires.  The finding's number is the largest of
            # the rows' (pinned by test_qpa's joint test).
            h_support = (significance[h] if significance is not None
                         else model.phase_support(values))
            qpa, qpa_diags = (_quantify_phases(
                table, thetas[h], s_h, corr_h, struct, values, model,
                unmeasured=joint_unmeasured[h],
                held=(_held_scale_phases(stage_results[-1], h)
                      if stage_results else None),
                where_of=lambda p, h=h: mt._canonical(h, p),
                support_sigma=[float(z) for z in h_support],
                conditional_on=_phase_conditions(
                    stage_results, [q for f in at_bounds if f.code == "BOUND_HIT"
                                    for q in f.paths],
                    len(struct.phases),
                    composed=_composed_phases(len(struct.phases), joint_unmeasured[h]),
                    moving=set(table.moving_paths),
                    reach=_joint_column_reach(mt), hist=h,
                    where_of=lambda p, h=h: mt._canonical(h, p)))
                if model.mode == "rietveld" else (None, []))

            diags: list[Diagnostic] = []
            j0, j1 = data_off[h], data_off[h] + n_data[h]
            if outcome.jac is not None and len(table.free_paths) > 1:
                # this pattern's rows against its own columns: a slice of the
                # dense matrix, or its block where the solve kept them (WP-1325)
                jh = (outcome.jac.block(h) if isinstance(outcome.jac, BlockJacobian)
                      else np.asarray(outcome.jac)[j0:j1][:, cm])
                screened = background_absorption(
                    jh, table.free_paths, model.peak_component_prefixes())
                # every screened pair, kept as evidence and scoped to its
                # pattern (``Identifiability``'s rule)
                absorption_table.update(
                    {f"pattern.{h}.{p}": r2 for p, r2 in screened.items()})
                # the declared-peak screen on the same rows (WP-2028, #1205's
                # ruling): a declared peak is one instrument's, so it is
                # screened where it lives, scoped like the background's
                peak_table.update(
                    {f"pattern.{h}.{p}": r2 for p, r2 in extra_peak_absorption(
                        jh, table.free_paths,
                        model.peak_component_prefixes()).items()})
                # and roughness, which is one instrument's too (WP-2005)
                rough_table.update(
                    {f"pattern.{h}.{p}": r2 for p, r2 in roughness_absorption(
                        jh, table.free_paths,
                        model.peak_component_prefixes()).items()})
            diags.extend(qpa_diags)
            if model.mode == "pawley":
                # this pattern's intensity block and its ridge (WP-2104): the
                # single fit's finding, per pattern
                diags.extend(_pawley_off_data_diagnostics(model, struct))
            # specimen absorption, per pattern — each may sit at its own
            # wavelength and geometry, hence its own µR/µt.  The record goes on
            # ``PatternResult.absorption``, as the single fit's does on the
            # result; the diagnostics are its failure modes.
            absorption = _absorption_record(model, self._mu_r_source[h],
                                            self._mu_r_skipped[h], values)
            if absorption is not None:
                diags.extend(_absorption_diagnostics(absorption))
            # a bank's own two statements (T-5), per pattern as in the single
            # fit: µR at both ends of its window, and whether its channel width
            # was applied.  Silent on a constant-wavelength pattern.
            diags.extend(_tof_absorption_diagnostics(model))
            diags.extend(_tof_intensity_basis_diagnostics(model))
            if _is_tof(model) and n > 1:
                # whether this bank's σ can carry the weight a joint fit gives it
                diags.extend(tof_banks.sigma_suspect(
                    h, model, y_calc, measured=self._sigma_measured[h]))
            # A joint fit's shared cell draws from every pattern, so a
            # capillary that could not express its eq (4) offsets folds them
            # into that one cell — the misreading WP-1073 exists to name, at its
            # worst when several radius-less capillaries pool into one number.
            # Per pattern, like the absorption and wavelength diagnostics
            # above: each has its own geometry and locked-entry table.
            diags.extend(_capillary_offset_diagnostics(model, table))
            # an instrument stating no geometry has every geometry-specific
            # correction off, per pattern like the line above (WP-2015)
            diags.extend(_geometry_unstated_diagnostics(model))
            diags.extend(_polarization_diagnostics(model, table))
            diags.extend(_wavelength_file_diagnostics(model))
            # A bank's hump narrowing toward its resolution, per pattern (each
            # keeps its own background and peaks), reported through this
            # pattern's diagnostics (HUMP_TOO_NARROW).
            narrow = check_hump_width(table, model)
            if narrow:
                diags.extend(_guard_diagnostics(
                    GuardReport(narrow_humps=narrow)))
            # this instrument's resolution function, over this pattern's
            # range (GUARD_SCOPES: PATTERN)
            diags.extend(_guard_diagnostics(GuardReport(
                nonpositive_resolution=check_resolution_positive(table, model),
                unsupported_resolution=check_resolution_supported(table, model))))
            diags.extend(_wavelength_calibration_diagnostics(
                self._declared_wavelengths[h], table, values, esd_h,
                # the clause names what pins this pattern's d scale: the
                # fence's own answer (WP-2148), which settled before the last
                # stage's own holds, so those read as free (the single fit's
                # ``_build_result`` does the same)
                pinned_by=_wavelength_pinned_by(
                    mt.wavelength_pin_sets(moving=run_held, blocks=False,
                                           bank=False)[h], mt,
                    cells_refine=mt.any_cell_moves()), h=h,
                doubts=mt.wavelength_doubts(h, moving=run_held)))
            # The data-side width check (WP-1336), per pattern for the same
            # reason: its comparator is this instrument's fitted widths on this
            # pattern's channels, the one place a too-narrow declared profile
            # shows when no size or strain term is freed.
            diags.extend(_width_census_diagnostics(model, values, struct,
                                                   sigma=support_sigma))
            # What this pattern's own radiation is owed (WP-1344): each of
            # the three asks one source, so each is this pattern's, and a
            # mixed fit raises it on the pattern it belongs to and nowhere
            # else.  ``DIAGNOSTIC_SCOPES`` is the rule; these are its rows.
            instrument = mt.instruments[h]
            diags.extend(_dispersion_diagnostics(struct, instrument))
            diags.extend(_resonant_absorber_diagnostics(struct, instrument))
            diags.extend(_species_fallback_diagnostics(struct, instrument))
            diags.extend(_charge_not_stated_diagnostics(struct, instrument))
            diags.extend(_form_factor_range_diagnostics(model))
            diags.extend(_harmonic_diagnostics(
                model, values, set(table.free_paths), esd_h))
            diags.extend(_roughness_regime_diagnostics(
                model, values, table.moving_paths))
            # the single path's own builder (WP-2028 task 7), so a magnetic
            # phase draws its "(magnetic)" row here too (#278)
            ticks, tick_hkl, tick_support = _tick_rows(model, struct, values)
            per_floors.append(floored_paths(table, _hist_floors(at_bounds, h)))
            diags.extend(_background_point_diagnostics(model, table, y_calc))
            # per pattern alone (WP-2005): the pooled statistics carry none,
            # since a pooled one can hide a pattern the model does not describe
            stats.rwp_without_phases = _rwp_without_phases(
                model, values, y_bkg, table.free_bounds())
            # the measurement's half only: support=None withholds the ratio,
            # which has no joint definition (DIAGNOSTIC_SCOPES says why)
            diags.extend(_data_support_diagnostics(None, model))
            # this pattern's copy of the structure against every restraint
            # (WP-1995): one it holds of its own at its values, a shared one
            # at pattern 0's, where the solve held it
            restraints = summarise_restraints(
                model.restraints, values, model.restraint_weight_scale,
                held_once=(shared, per_values[0]))
            restraint_reports.append(restraints)
            if model.restraints is not None:
                diags.extend(_linear_stale_diagnostics(struct, values))
            diags.extend(_reader_diagnostics(model, diags))

            per_pattern.append(PatternResult(
                label=model.meta.get("label", "") or f"pattern{h}",
                weight=float(weights[h]), statistics=stats,
                # this pattern's own abscissa, as a matched pair: a
                # microsecond never reaches a member called ``two_theta``
                two_theta=None if _is_tof(model) else model.grid.tolist(),
                tof=model.grid.tolist() if _is_tof(model) else None,
                y_obs=model.y_obs.tolist(),
                y_calc=y_calc.tolist(), y_background=y_bkg.tolist(),
                sigma=model.sigma.tolist(),
                ticks=ticks, tick_hkl=tick_hkl,
                radiation=_radiation(model, values),
                qpa=qpa, absorption=absorption,
                air_scatter_chi2_share=_air_scatter_chi2_share(
                    model, values, y_calc, stats),
                roughness_intensity_decrease=_roughness_intensity_decrease(model, values),
                hump_width_ratios=_hump_width_ratios(model, values),
                low_angle_residual=_low_angle_residual(
                    model, values, y_calc, stats, ticks, tick_support),
                overlap_groups=_overlap_group_rows(model),
                # per pattern, like the QPA and the absorption record above:
                # the partition is of *this* pattern's counts, so a joint fit
                # has one structure R per pattern, not a pooled one
                phase_agreement=_phase_agreement(model, values, struct),
                sigma_rule=model.sigma_rule,
                restraints=restraints,
                diagnostics=diags))

        # pooled combined statistics (reported, never quoted alone) --------------
        combined = compute_statistics(
            np.concatenate([m.y_obs for m in models]),
            np.concatenate(per_ycalc),
            np.concatenate([m.sigma for m in models]),
            n_free=len(mt.free_paths) + sum(_joint_aux_counts(models)),
            y_background=np.concatenate(per_ybkg))
        # the joint solve's convergence figure, copied and never derived
        # (WP-1341; ``_final_shift_over_esd_multi`` says why it is defined)
        combined.max_shift_over_esd = outcome.max_shift_over_esd

        # Pattern 0's physical esds, built once above the loop and read by
        # two consumers (WP-1131): the shared rows of ``_parameters``, and the
        # microstructure block, which reads pattern 0's coefficients in its
        # own unit.  With a correlation matrix this is a dense n x n, so
        # a second build here would double the cost for the same dict.
        esd_hist0 = per_esds[0] if per_esds else {}
        # the rows an LM block holds at the answer read ``at_bound`` True as
        # a box does, and ``CONSTRAINT_ACTIVE`` names them (WP-2018 Q4); kept
        # out of ``at_bounds``, which the parametric form test holds on
        active_rows = row_findings(outcome, mt.free_paths)
        parameters = self._parameters([*at_bounds, *active_rows], per_esds,
                                      answer_runaway, outcome.esd_inflation,
                                      undetermined)
        diagnostics = list(opening_diags) + self._top_diagnostics(
            outcome, correlation_guard, at_bounds, models, resolved)
        # which bank determined what, and whether the banks agree (T-5, FIT)
        diagnostics = diagnostics + self._bank_diagnostics(
            models, outcome, weights, per_ycalc, per_ybkg)
        # what a parametric declaration did to each pattern's dependent that
        # no bound the solve saw could stop (WP-1325, FIT)
        diagnostics = (diagnostics + _parametric_range_diagnostics(mt)
                       + _joint_past_limit_diagnostics(mt))
        # the paths a glob target matched and no equation can drive (WP-1965)
        diagnostics = diagnostics + _parametric_glob_diagnostics(mt)
        # the subset patterns that cannot see each equation's target: there the
        # value is the equation's alone, and the form test leaves them out (WP-1325)
        unseen = _parametric_unseen(models, mt, support_sigma)
        diagnostics = diagnostics + _parametric_unseen_diagnostics(mt, unseen)
        # whether each declared form survives its data, holding what the one
        # bound test found on a bound (WP-1325, FIT)
        parametric_form, form_joint = _parametric_form_tests(models, mt, at_bounds,
                                                             weights, unseen)
        coefficients = self._parametric_rows(esd_hist0, per_esds)
        diagnostics = diagnostics + _parametric_form_diagnostics(
            mt, parametric_form, form_joint, stage_results)
        # the compile-time findings about the declared rows (WP-1814 C1), as
        # the single fit appends them: every pattern compiles the one
        # declaration and finds the same, so they are told once (SPECIMEN)
        if models[0].restraints is not None:
            diagnostics = diagnostics + models[0].restraints.findings
        # each equation a coefficient of which no stage freed (WP-2101)
        diagnostics = diagnostics + _parametric_not_freed_diagnostics(
            mt, coefficients, stage_results)
        if stage_results:
            diagnostics = diagnostics + _constraint_diagnostics(
                stage_results[-1].name, outcome, active_rows)
            # the answer-producing stage only: its covariance is the one every
            # reported esd is read off (WP-1333)
            diagnostics = diagnostics + _covariance_diagnostics(
                stage_results[-1].name, outcome, answer=True)
            diagnostics = diagnostics + _strain_face_diagnostics(
                stage_results[-1].name, outcome, _joint_row_reach(mt))
            # the single fit's builder, off the same stage's record (WP-1929).
            # The rows carry no interval: a joint fit computes none unasked, and
            # the finding says so (WP-2002).  ``profile_interval`` has it on request
            diagnostics = diagnostics + moment_angle_stationary_diagnostics(
                stage_results[-1], parameters, structure=mt.structures[0])
        # Every stage, not only the last one, exactly as the single-pattern
        # path sums it (``refine._degenerate_cell_diagnostics``): a degenerate
        # probe is a fact about the search and not about the final point.
        diagnostics = diagnostics + _degenerate_cell_diagnostics(
            [(sr.name, sr.n_degenerate_cell_probes) for sr in stage_results])
        # What a stage asked for and did not get (WP-1414), read off the
        # records.  The near-miss draws on both spellings a glob can match
        # here, so a bare typo is answered bare and a scoped one scoped.
        diagnostics = diagnostics + _unknown_path_diagnostics(
            stage_results, sorted(mt.known_paths()))
        diagnostics = diagnostics + _unreached_pattern_diagnostics(
            stage_results, [h.label for h in per_pattern])
        diagnostics = diagnostics + _window_loss_diagnostics(stage_results)
        # the floating-origin hold every pattern's table derives from its
        # copy of the one structure (WP-1912): asked of each and told once
        diagnostics = diagnostics + _joint_origin_findings(
            stage_results, mt, self._origin_stages)
        # a glob the caller's hold outranked, said once for the fit (WP-2103)
        diagnostics = diagnostics + _hold_diagnostics(
            stage_results, skip={*self._tube_wavelength,
                                 *(mt._canonical(h, p)
                                   for h, t in enumerate(mt.tables)
                                   for p in t.origin_holds)})
        if self._wavelength_note is not None:
            diagnostics = [*diagnostics, self._wavelength_note]
        diagnostics = diagnostics + _joint_standard_widths(mt)
        # a stage's budget is spent by the one joint solve (FIT)
        diagnostics = diagnostics + _max_iter_diagnostics(stage_results)
        diagnostics = diagnostics + _slow_descent_diagnostics(stage_results)
        # one CELL_RUNAWAY per stage that fired the joint reset above,
        # collected during the loop since there is no per-stage StageReport
        # here to carry it on (review of #385 finding 2)
        diagnostics = diagnostics + cell_runaway_diags
        # A phase the joint fit cannot see, and what the run did about it
        # (WP-1301).  Once for the fit rather than once per pattern, because
        # the statement is joint: the support is the phase's **strongest**
        # showing across the patterns, the line count its total, and the
        # range the union of theirs.  Before this the joint path was the only
        # one that never said it at all.
        #
        # ``max``, because the statement is about the phase: the joint fit
        # cannot see a phase at all only when it is below support in *every*
        # pattern, and that is exactly ``max(support) < σ``.  The weakest
        # showing would fire this on a phase invisible in one pattern and plain
        # in another, which is a phase the joint fit measures: a warning on a
        # healthy phase teaches a consumer to ignore the code.  Where its cell
        # is per-pattern, the patterns that cannot see it hold their own copy
        # (``_unseen``, WP-1325), and that hold is on ``StageResult.held``;
        # naming it per pattern is the joint report's, WP-2028's.
        #
        # The number the last stage's hold was decided on, as the single fit
        # reads it (WP-1523, aligned by WP-2003 C10): each pattern's
        # marginal significance at the answer, a held phase keeping the
        # reading its hold was taken on.  Read otherwise, a shared cell the
        # hold kept could leave the result with no finding naming it.  A
        # stage stopped on a non-finite model measured nothing, so the screen
        # stands there.
        decided = significance is not None
        per_support = (np.array(significance) if decided else
                       np.array([m.phase_support(v)
                                 for m, v in zip(models, per_values, strict=True)]))
        per_lines = np.array([m.phase_line_counts() for m in models])
        # a hold of some patterns' own instrument rows is PHASE_HELD_IN_PATTERNS'
        # (_blank_pattern_instrument_held, WP-2028); left in, the joint
        # statement's "No phase was seen" clause would name it too, where
        # another pattern saw a phase
        support_stages = stage_results
        inst, _ = _instrument_held(stage_results)
        owners = {mt._owner(p) for p in inst}
        if inst and None not in owners and len(owners) < mt.n_patterns:
            gone = set(inst)
            support_stages = [sr.model_copy(update={
                "held": [p for p in sr.held if p not in gone]})
                for sr in stage_results]
        # one cause, one finding (WP-2018 Q3), as the single fit does
        absorbed: list[Diagnostic] = []
        diagnostics = _absorb_second_codes(diagnostics, _phase_support_diagnostics(
            per_support.max(axis=0), per_lines.sum(axis=0),
            _range_text(*models),
            [_unscoped(p) for p in mt.free_paths],
            self.mtable.structures[0], support_stages,
            basis=("against the counting noise, in the pattern that shows it "
                   "best" if decided else
                   "with everything else held, in the pattern that shows it best"),
            decided=decided, sigma=support_sigma,
            quantified=models[0].mode == "rietveld",
            read_at_data=_scales_read_at_the_data(
                models, self.mtable.tables, decided),
            reach={_unscoped(c): [_unscoped(q) for q in moved]
                   for c, moved in _joint_column_reach(mt).items()},
            absorb=diagnostics, absorbed=absorbed,
            structure_held=_scale_with_structure_held(
                per_support.max(axis=0), support_stages if decided else None,
                support_sigma, lambda: np.max(_joint_answer_significance(
                    models, mt, outcome, [], {}, self._backend,
                    sigma=support_sigma), axis=0))), absorbed)
        # the patterns where the support hold kept a phase's per-pattern
        # structure, which PHASE_UNCONSTRAINED's joint statement cannot name
        # (WP-2028): a record of the hold, read off the answer's stage
        diagnostics = diagnostics + _per_pattern_hold_diagnostics(
            stage_results, mt, self.mtable.structures[0])
        diagnostics = diagnostics + _parent_strain_held_diagnostics(
            stage_results, [_unscoped(p) for p in mt.free_paths],
            self.mtable.structures[0])
        # the held instrument widths of the answer's stage, which hold one
        # sum across every pattern (WP-2225)
        diagnostics = diagnostics + _instrument_width_held_diagnostics(
            stage_results, n_patterns=mt.n_patterns)
        # a phase whose scales and B no pattern's range can separate, and
        # what its fraction is conditional on (WP-1534)
        diagnostics = diagnostics + _scale_b_ridge_diagnostics(
            models, per_values, self.mtable.structures[0], stage_results)
        # a refined occupancy past a full site (WP-2002, SPECIMEN): asked of
        # every pattern, since an occupancy can be per pattern (WP-2028)
        diagnostics = diagnostics + _occupancy_once(mt, per_values, per_esds)
        # a free body DOF whose column measured nothing (WP-1805, SPECIMEN),
        # asked of every pattern as the occupancy is (WP-2332, #1988)
        if stderr is not None:
            diagnostics = diagnostics + _rigid_body_once(mt, per_esds)

        weight_note = ("unit (each point's esd governs)"
                       if all(w == 1.0 for w in weights)
                       else ", ".join(f"pattern{h}={w:g}" for h, w in enumerate(weights)))
        provenance = Provenance(
            package_version=_VERSION, created_utc=_utcnow(),
            backend=self._backend, dtype=backend_dtype_note(self._backend),
            solver=self._solver, report_thresholds_version=THRESHOLDS_VERSION,
            notes={"n_patterns": str(n), "pattern_weights": weight_note})

        return RefinementResult(
            status=outcome.status, mode=models[0].mode,
            parameters=parameters, statistics=combined,
            stages=stage_results, diagnostics=diagnostics, provenance=provenance,
            # top-level arrays mirror pattern 0, and the pooled statistics
            # are not theirs, so every reader of one pattern takes
            # for_pattern(h) (schemas.results.one_pattern refuses the pair)
            two_theta=per_pattern[0].two_theta, tof=per_pattern[0].tof,
            y_obs=per_pattern[0].y_obs,
            y_calc=per_pattern[0].y_calc, y_background=per_pattern[0].y_background,
            sigma=per_pattern[0].sigma, ticks=per_pattern[0].ticks,
            radiation=per_pattern[0].radiation,
            # the ticks' labels beside them, so the mirror names its
            # reflections (WP-2028; WP-1986 found them dropped)
            tick_hkl=per_pattern[0].tick_hkl,
            qpa=per_pattern[0].qpa,
            # pattern 0's, as the arrays above are: every row of a shared
            # restraint is the joint residual's, and each pattern's own
            # rows are in its PatternResult (WP-1995)
            restraints=per_pattern[0].restraints,
            # WP-1131: one block per phase, read off **pattern 0**, its
            # coefficients in its own unit at its own λ (a bank's K/L, or a
            # scan's (180/π)·K·λ/L), so the size behind them is the
            # specimen's one number whichever unit the column is in.  Reading any other pattern would
            # give the same size from a different coefficient; reading none
            # would leave every joint fit reporting an empty list, which says
            # "no microstructure" about the fits this correction exists for.
            microstructure=microstructure_table(
                mt.structures[0], per_values[0],
                wavelength=_main_line_wavelength(models[0], per_values[0]),
                esds=esd_hist0,
                floors=per_floors[0], tof=_is_tof(models[0]),
                undetermined=undetermined_paths(
                    mt.tables[0], esd_hist0 if stderr is not None else None)),
            # each pattern's background screen, ``pattern.<h>.``-scoped, so
            # ``for_pattern`` hands a report its own (WP-1341); ``None``
            # where nothing was screened, the single fit's empty state
            identifiability=_joint_identifiability(
                outcome, mt.free_paths, absorption_table, peak_table,
                rough_table, joint_correlation, quoted),
            # every pattern's held package defaults, keyed as the rows
            # above: ``pattern.<h>.`` for a pattern's own (WP-2369)
            instrument_at_defaults=_joint_instrument_at_defaults(models, mt),
            # the declared coefficients in user units at the reference, read
            # off pattern 0's slice of the joint covariance (a coefficient
            # is shared, so its marginal is the joint one), and each equation with
            # their covariance; ``None`` when nothing was declared (WP-1325)
            parametric=coefficients,
            parametric_form=parametric_form,
            parametric_form_joint=form_joint,
            parametric_equations=self._parametric_equations(coefficients, corr),
            patterns=per_pattern)

    def _parametric_equations(self, coefficients, corr):
        """Each declaration as resolved, with its coefficients' covariance.

        ``None`` when nothing was declared.  The covariance pairs the
        ``coefficients``' own esds by the joint solve's correlation ``corr``,
        the matrix those esds were read off (:func:`~rietx.params.parametric.parametric_equation`).
        """
        mt = self.mtable
        if not (mt.parametric or mt.expressions):
            return None
        index = {p: i for i, p in enumerate(mt.free_paths)}
        out = [parametric_equation(r, [c for c in coefficients if c.equation == r.name],
                                   [index.get(p) for p in r.paths], corr)
               for r in mt.parametric]
        # An expression and each intermediate it names (WP-1964): the
        # covariance over its variables in ``r.paths`` order, the order of its
        # rows in ``coefficients``; an intermediate has no rows of its own, so
        # its esds are read here.  The span is each coordinate's range over
        # the subset, which ``evaluate``'s ``outside`` reads.
        t0 = mt.tables[0]
        esd = {c.path: c.esd for c in coefficients}
        for r in (*mt.intermediates, *mt.expressions):
            if any(not mt.sharing.is_shared(p) for p in r.paths):
                # a per-pattern variable has a value at each pattern and none
                # between them, so the equation has no covariance to evaluate
                # with; ``evaluate`` says where each pattern's value is
                out.append(RefinedParametricEquation(
                    equation=r.equation,
                    unit=None if r.target is None else _display_unit(r.target),
                    span={}, covariance=None,
                    patterns=None if r.target is None else list(r.patterns)))
                continue
            # a held variable is a constant of the answer: its row and column
            # are zero, so the esd is the free variables' alone
            free = [j for j, p in enumerate(r.paths) if t0.entries[t0._paths[p]].vary]
            sub = expression_covariance([esd.get(r.paths[j]) for j in free],
                                        [index.get(r.paths[j]) for j in free], corr)
            covariance = None
            if sub is not None or not free:
                covariance = [[0.0] * len(r.paths) for _ in r.paths]
                for a, i in enumerate(free):
                    for b, j in enumerate(free):
                        covariance[i][j] = sub[a][b]
            span = {name: (min(v[name] for v in r.constants.values()),
                           max(v[name] for v in r.constants.values()))
                    for name in r.coordinates if r.constants}
            out.append(RefinedParametricEquation(
                equation=r.equation,
                unit=None if r.target is None else _display_unit(r.target),
                span=span, covariance=covariance,
                # an intermediate has no subset of its own (WP-2327)
                patterns=None if r.target is None else list(r.patterns)))
        return out

    def _parametric_rows(self, esd0: dict[str, float],
                         per_esds: list[dict[str, float]] | None = None):
        """Every declared coefficient, in user units at the reference.

        ``None`` when no parametric equation was declared, the honest empty state.
        A coefficient's value is pattern 0's entry (every table holds the
        same shared one), its esd ``esd0``'s, which omits a row the covariance
        marks unmeasured (``ParameterTable.stderr_physical``): no pattern in
        the subset carried gradient for it.  A per-pattern variable (WP-1964)
        is one row per pattern of the subset, ``path`` its ``pattern.{h}.`` row,
        read off that pattern's table and ``per_esds[h]``.
        """
        mt = self.mtable
        if not (mt.parametric or mt.expressions):
            return None
        t0 = mt.tables[0]
        rows = []
        for r in mt.parametric:
            entries = {p: t0.entries[t0._paths[p]] for p in r.paths}
            rows.extend(coefficient_rows(
                r, {p: e.value for p, e in entries.items()}, esd0,
                {p: e.vary for p, e in entries.items()}))
        # An expression's rows are its variables (WP-1964): ``term`` is the
        # variable's name, the value its own in its own unit, and no
        # reference, since an expression has none.  A variable two
        # equations read is listed under each.
        for r in mt.expressions:
            for name, path in zip(r.variables, r.paths, strict=True):
                if mt.sharing.is_shared(path):
                    where = [(t0, esd0, path)]
                else:
                    where = [(mt.tables[h], per_esds[h] if per_esds else {},
                              f"pattern.{h}.{path}") for h in r.patterns]
                for table, esds, row in where:
                    e = table.entries[table._paths[path]]
                    esd = esds.get(path) if e.vary else None
                    rows.append(ParametricCoefficient(
                        equation=r.name, target=r.target, term=name, path=row,
                        value=float(e.value), esd=None if esd is None else float(esd),
                        vary=bool(e.vary), unit=table._units.get(path), reference=None))
        return rows

    def _cell_withheld(self, answer_runaway) -> list[set[str]]:
        """Per pattern, the paths whose esd the result withholds for a cell put
        back, spelled as that pattern's table spells them.

        The single-pattern rule (``refine._build_result``): a cell the
        answer-producing stage's CELL_RUNAWAY names has its esd withheld,
        and so does every path tied to it — asked of each pattern's own
        table, because the ties are per table.  The finding scopes a
        per-pattern path ``pattern.h.…`` and names a shared one bare
        (``_reset_cell_runaway_multi``), so each table reads its own names.
        """
        named = [p for d in answer_runaway for p in d.where]
        withheld = []
        for h, table in enumerate(self.mtable.tables):
            prefix = f"pattern.{h}."
            local = [p[len(prefix):] if p.startswith(prefix) else p for p in named
                     if p.startswith(prefix) or not p.startswith("pattern.")]
            withheld.append(_cell_runaway_withheld(table, local))
        return withheld

    def _withheld_columns(self, answer_runaway) -> list[str]:
        """:meth:`_cell_withheld` as ``free_paths`` spells the joint columns: a
        shared one bare, a pattern's own ``pattern.h.…``."""
        gone = self._cell_withheld(answer_runaway)
        return [*gone[0], *(f"pattern.{h}.{p}" for h, own in enumerate(gone) for p in own)]

    def _parameters(self, at_bounds, per_esds, answer_runaway=(),
                    esd_inflation=None, undetermined=()) -> list[RefinedParameter]:
        """The result's rows; ``per_esds[h]`` is pattern ``h``'s
        :meth:`~rietx.params.vector.ParameterTable.stderr_physical` map, built
        once by the caller (a dense build per pattern with a correlation)."""
        mt = self.mtable
        esd0 = per_esds[0] if per_esds else {}
        params: list[RefinedParameter] = []
        withheld = self._cell_withheld(answer_runaway)
        # The row path is the combined path — shared rows unprefixed,
        # per-pattern rows `pattern.h.…` — which is exactly how
        # `MultiParameterTable.free_paths` spells them, so the projection keys
        # on the row path and needs no second naming convention (WP-1076).
        on_bound = {p for f in at_bounds for p in f.paths}
        # a held tied row is tested too (``staged.tied_bound_findings``)
        # and a limit whose load cannot be split has no answer
        # (``staged.undetermined_bounds``)
        tested = (set(mt.free_paths) - set(undetermined)) | on_bound
        # which equation set each row, keyed on the same row path (WP-1325)
        equations = _equation_rows(mt)
        # shared parameters reported once, from pattern 0's covariance (its
        # diagonal esd is the true combined marginal — cross-terms with the
        # other patterns' columns do not enter a single path's variance).
        # The single fit's membership rule (``refine._build_result``,
        # WP-1999): a row is reported iff its table can move it.
        moving = [set(table.moving_paths) for table in mt.tables]
        for e in mt.tables[0].entries:
            if _row_shared(mt, e) and e.path in moving[0]:
                sd = None if e.path in withheld[0] else esd0.get(e.path)
                # pattern 0's copy over the column: 1 but for a shared size
                # with a scan listed before a bank (#2018 round 2)
                s0 = mt.column_scale(e.path)
                sd = None if sd is None else sd / s0
                # the single fit's rule (``refine._uncorrected``, WP-2002 B4):
                # the joint solve's own factor, read off its last residual
                params.append(RefinedParameter(
                    path=e.path, value=e.value / s0, vary=e.vary, stderr=sd,
                    stderr_uncorrected=_uncorrected(sd, esd_inflation),
                    at_bound=(e.path in on_bound) if e.path in tested else None,
                    equations=equations.get(e.path, [])))
        for h, table in enumerate(mt.tables):
            esd = per_esds[h] if per_esds else {}
            for e in table.entries:
                if not _row_shared(mt, e) and e.path in moving[h]:
                    row = f"pattern.{h}.{e.path}"
                    sd = None if e.path in withheld[h] else esd.get(e.path)
                    params.append(RefinedParameter(
                        path=row, value=e.value, vary=e.vary, stderr=sd,
                        stderr_uncorrected=_uncorrected(sd, esd_inflation),
                        at_bound=(row in on_bound) if row in tested else None,
                        equations=equations.get(row, [])))
        return params

    def _leave_one_out(self, data, limits, weights, stream,
                       cancel, plan) -> list[Diagnostic]:
        """``BANK_LEAVE_ONE_OUT``: each pattern's pull on the shared answer.

        One refit per pattern, of the others, from the joint answer (every
        table holds it), freeing the answer's free set with each per-pattern
        row re-addressed to its pattern's new index; ``telemetry=False``, an
        internal trial.  A shared parameter's shift is read in units of its
        joint esd, and from the answer whatever the row counts from
        (:func:`_shift_from_answer`).  Each refit is one stage, capped at
        ``tof_banks.LEAVE_ONE_OUT_MAX_ITER``, under the settings ``plan`` (the
        fit's) ended on: on other windows each shift would carry the peak
        tails between the two (about 5 joint esds on three patterns of one
        specimen at 1e5 counts, 0.5 on the same windows, #2607).  Its
        events go to ``stream`` stamped ``refit="leave_one_out"`` and
        ``left_out``, the dropped pattern's index; ``cancel`` stops it and
        every refit after it, keeping the answer, each such pattern's row
        saying so.  A refit that stops short of convergence (its cap, or a
        divergence) settles nothing: the row
        carries ``value=None`` and says so, its shifts quoted as where it
        stopped (#2018 round 2).
        """
        res = self.result_
        mt = self.mtable
        shared = list(mt.free_paths[:mt.n_shared])
        esd = {p.path: p.stderr for p in res.parameters}
        value = {p.path: p.value for p in res.parameters}
        n = mt.n_patterns
        per_pattern: list[list[str]] = [[] for _ in range(n)]
        for p in mt.free_paths[mt.n_shared:]:
            _, h, rest = p.split(".", 2)
            per_pattern[int(h)].append(rest)
        out: list[Diagnostic] = []
        for drop in range(n):
            keep = [h for h in range(n) if h != drop]
            index = {h: i for i, h in enumerate(keep)}
            with _refined_state():      # the answer's own, bodies it landed included
                sub = JointRefinement(
                    _column_starts(mt, keep),
                    [copy.deepcopy(mt.instruments[h]) for h in keep],
                    declare=_declaration_of(mt.sharing), backend=self._backend,
                    solver=self._solver)
            # the refit numbers a site's DOFs from where it starts: the answer,
            # which may have landed the site on a special position, or the
            # position its constructor merged a site beside one onto
            # (``merge_site_twins``), so read off the refit's own tables (WP-2418)
            moves = [numbering_moves(mt.tables[h].numbered_from, t.numbered_from)
                     for h, t in zip(keep, sub.mtable.tables, strict=True)]
            turn_on = carry_constraints(moves[0], free_paths=shared)[2]
            for i, h in enumerate(keep):
                turn_on += [f"pattern.{i}.{rest}" for rest in
                            carry_constraints(moves[i], free_paths=per_pattern[h])[2]]
            # a trial on copies: it frees the answer's free set and nothing
            # else, so a row set to refine that the answer held (an unseen
            # phase's) does not refuse the refit (WP-2341).  What the caller
            # fixed stays fixed: a standard's cell is what a free wavelength is
            # measured against (WP-2148)
            sub.mtable.write_settings(
                sorted(sub.mtable.rows_with_setting(True)), None)
            # and a cell nobody decided, of a phase the answer could not see,
            # was judged there.  Any other is asked again: the dropped pattern
            # may hold the wavelength that let it stay undecided
            for h, table in zip(keep, sub.mtable.tables, strict=True):
                table.judge_cells(mt.tables[h].unseen_phases())
            # the answer's one-number axial pair, or H/L would stay put while
            # its S/L moved (WP-2012); the dropped pattern's goes with it
            ties = {}
            for target, source in mt.axial_ties().items():
                pair = []
                for p in (target, source):
                    if p.startswith("pattern."):
                        _, h, rest = p.split(".", 2)
                        p = (None if int(h) == drop
                             else f"pattern.{index[int(h)]}.{rest}")
                    pair.append(p)
                if None not in pair:
                    ties[pair[0]] = ([(pair[1], 1.0)], 0.0)
            if ties:
                sub.mtable.tie(ties)
            # and each site at the split the answer was solved at (WP-2418)
            sub._orbit_splits = [orbit_split_of(self._models[h]) for h in keep]
            one = _refit_plan(plan, "leave_one_out", turn_on,
                              max_iter=tof_banks.LEAVE_ONE_OUT_MAX_ITER)
            cancelled = Diagnostic(
                level="info", code="BANK_LEAVE_ONE_OUT", where=[f"pattern.{drop}"],
                message=f"Without pattern {drop} the refit was cancelled: no shift read.")
            if cancel is not None and cancel.is_set():
                out.append(cancelled)
                continue
            try:
                r = sub.fit([data[h] for h in keep], plan=one,
                            **_windows_by_axis([limits[h] for h in keep],
                                               [data[h] for h in keep]),
                            weights=[weights[h] for h in keep],
                            events=None if stream is None else _SeriesStream(
                                stream, refit="leave_one_out", left_out=drop),
                            cancel=cancel, telemetry=False)
            except RefinementCancelled:
                out.append(cancelled)
                continue
            except (ValueError, NotImplementedError) as exc:
                out.append(Diagnostic(
                    level="info", code="BANK_LEAVE_ONE_OUT", where=[f"pattern.{drop}"],
                    message=(f"Without pattern {drop} the refit did not run, so no "
                             f"shift is read: {_refit_refusal_reason(exc, keep)}. "
                             f"That refusal is the refit's alone; this fit's own "
                             f"answer stands.")))
                continue
            shifts = []
            refined = {q.path for q in r.parameters}
            held, landed = [], []
            turns = sub.mtable.tables[0].turns_since(mt.tables[0])
            for p in shared:
                e = esd.get(p)
                if not e:
                    continue
                move = moves[0].get(p)
                here, per_ours = (p, 1.0) if move is None else (move.path, move.scale)
                if here is None:
                    # the special position fixes this direction, or couples it
                    # with another: the refit has no such row, though it frees
                    # the coupled one where every direction in it was free
                    landed.append(p)
                    continue
                if here not in refined:
                    # the refit held it: a phase seen only in the dropped
                    # pattern is unseen there, and its rows are left out of
                    # the result (WP-1301, WP-1999).  No shift to read.
                    held.append(p)
                    continue
                # the refit's column may be in another unit (a list without
                # its bank, or a scan list with a new first λ): read both at
                # the first kept pattern's coefficient, then in this column
                to_ours = sub.mtable.column_scale(p) / mt._scale(keep[0], p)
                now = r.parameter(here).value * to_ours / per_ours
                shifts.append((_shift_from_answer(mt.tables[0], turns, p, now,
                                                  value[p]) / e, p))
            shifts.sort(key=lambda t: -abs(t[0]))
            read = ", ".join(f"{p} {z:+.2g}σ" for z, p in shifts[:4])
            unread = (f" Held without pattern {drop}, so no shift is read: "
                      f"{', '.join(held)}." if held else "")
            if landed:
                unread += (f" Fixed, or coupled with another direction, by the "
                           f"special position the refit starts its site on, so "
                           f"no shift is read: {', '.join(landed)}.")
            n_eval = sum(s.n_iterations for s in r.stages)
            cap = tof_banks.refit_cap()
            ran = (f"joint esds; refit {r.status}, "
                   f"{n_eval} evaluation{'' if n_eval == 1 else 's'}, cap "
                   f"{cap} evaluation{'' if cap == 1 else 's'}")
            if r.status != "converged":
                # a refit stopped short of its minimum (the cap, or a
                # divergence) settles nothing: its shift follows where it
                # stopped, so it is no reading of the pull
                out.append(Diagnostic(
                    level="info", code="BANK_LEAVE_ONE_OUT", where=[f"pattern.{drop}"],
                    value=None,
                    message=(f"Without pattern {drop} the refit settled nothing: "
                             f"it stopped at {read or 'no shared shift'} ({ran})."
                             + unread)))
                continue
            worst = abs(shifts[0][0]) if shifts else None
            out.append(Diagnostic(
                level="info", code="BANK_LEAVE_ONE_OUT", where=[f"pattern.{drop}"],
                value=worst,
                message=((f"Without pattern {drop}, the shared parameters move by "
                          + read + f" ({ran}). A shift of several σ "
                          f"names the pattern the joint answer compromises with."
                          if shifts else
                          f"Without pattern {drop} no shared parameter moved to "
                          f"read a shift from ({ran}).") + unread)))
        return out

    def _bank_diagnostics(self, models, outcome, weights, per_ycalc,
                          per_ybkg) -> list[Diagnostic]:
        """The joint statements about banks (``report.tof_banks``), T-5.

        Raised when the list holds a time-of-flight bank and at least two
        patterns; a constant-wavelength joint fit gets none of them.
        """
        if len(models) < 2 or not any(_is_tof(m) for m in models):
            return []
        mt = self.mtable
        n_free = [mt.n_shared + len(mt.per_hist_paths[h]) for h in range(len(models))]
        return (tof_banks.weight_shares(models, mt, per_ycalc, per_ybkg,
                                        outcome.jac, weights)
                + tof_banks.misfit_above_others(models, per_ycalc, per_ybkg, n_free,
                                             weights)
                + tof_banks.reference_not_highest(models, mt))

    def _top_diagnostics(self, outcome, correlation_guard, at_bounds,
                         models, resolved=None) -> list[Diagnostic]:
        mt = self.mtable
        free = mt.free_paths
        report = GuardReport()
        # the specimen's three table-reading guards (GUARD_SCOPES: SPECIMEN),
        # asked of every pattern, since a structural path can be per
        # pattern (WP-1325): one finding per path, a per-pattern one
        # named with its pattern (WP-2028)
        report.nonpositive_adps = _specimen_once(
            mt, models, check_adp_positive_definite)
        report.large_biso = _large_biso_once(mt, models)
        report.negative_biso = _specimen_once(mt, models, check_biso_negative)
        report.nonpositive_strain = _stephens_once(mt, models)
        report.nonpositive_texture = _specimen_once(
            mt, models, check_texture_positive)
        report.nonpositive_peak_width = _first_per_path(
            mt, models, check_peak_width_positive)
        if resolved is not None and len(free) > 1:
            # the single fit's loop (``check_guards``' rule), on the joint
            # correlation matrix the result carries (WP-1990), a pair the
            # data do not determine never crossing the threshold (WP-2050)
            report.high_correlations, report.flat_directions = (
                _correlation_findings(resolved, free, correlation_guard))
            report.flat_directions = name_floating_origins(
                report.flat_directions, mt.tables, _unscoped)
        report.flat_directions += _specimen_once(mt, models, check_march_flat)
        if outcome.jac is not None and len(free) > 1:
            try:
                # the matrix the covariance cut (``check_guards``' rule)
                report.discarded_directions = name_floating_origins(
                    outcome_discarded_directions(
                        outcome, free, report.flat_directions),
                    mt.tables, _unscoped)
            except np.linalg.LinAlgError:
                if getattr(outcome, "covariance_error", None) is None:
                    raise
        report.at_bounds = at_bounds
        return (_guard_diagnostics(report) + _size_sharing_diagnostics(mt)
                + _peak_equation_sharing_diagnostics(mt))


def _refuse_pattern_count(result: RefinementResult, n: int) -> None:
    """Refuse a ``refit(result=)`` of k patterns on an object of n (WP-2103),
    before any value is written.

    A refined row of a pattern the object lacks has no place here, but a
    pattern the result lacks has no row in it, so the restart frees none of
    that pattern's rows and fits it at the constructor's values, dragging
    the shared rows after it (a two-pattern LaB6 fit refitted with a third:
    pattern 0's Rwp went from 0.04 to 0.75, under ``converged``).
    """
    k = len(result.patterns)
    if k == n:
        return
    if n > k:
        which = (f"pattern {k}" if n == k + 1
                 else f"patterns {k}-{n - 1}")
        why = (f"{which} would restart with no row freed, at the "
               "constructor's values")
    else:
        which = (f"pattern {n}" if k == n + 1
                 else f"patterns {n}-{k - 1}")
        why = f"the result's {which} have no place here"
    raise ValueError(
        f"result= was fitted on {k} patterns and this joint fit has {n}: "
        f"{why}; build the object from the inputs (patterns and declaration) "
        "the result was fitted with, or fit() this one with a plan")


def _saved_windows(result: RefinementResult, data: list[PatternData],
                   kw: dict) -> list[tuple[float, float] | None]:
    """The window ``result`` records for each pattern, on the pattern's axis.

    A scan's is on ``PatternResult.fit_range``.  A bank's result, and one
    saved before schema 0.63, records none.  A pattern the caller named no
    window for, and which would then be fitted on more channels than the
    result was, raises before any value is written: the extra channels move
    the answer.  What it lacks is the window, or the excluded regions, which
    belong to the pattern.
    """
    from .project import fitted_mask

    windows: list[tuple[float, float] | None] = []
    for h, (hist, d) in enumerate(zip(result.patterns, data, strict=False)):
        record = hist.fit_range
        window = None if record is None else record.limits_requested
        windows.append(window)
        if _window_passed(kw, d.axis):
            continue
        # a bank's result carries ``tof`` and no ``two_theta``: read the
        # abscissa it has, and print the range in its own unit
        x = hist.x()
        kept, now = len(x), int(fitted_mask(d, window).sum())
        if not kept or kept >= now:
            continue
        keyword = WINDOW_KEYWORDS[d.axis]
        unit = "µs" if hist.axis == "tof" else "deg 2θ"
        fitted = (f"result= fitted pattern {h} on {kept} channels, "
                  f"{x[0]:g}-{x[-1]:g} {unit}, and this pattern has ")
        if record is None:
            raise ValueError(
                f"{fitted}more: the result does not record the fit window, "
                f"so pass {keyword} as it was fitted with")
        has = {tuple(r) for r in d.excluded_regions}
        left_out = ", ".join(f"({lo:g}, {hi:g})" for lo, hi in record.excluded_declared
                             if (lo, hi) not in has)
        raise ValueError(
            f"{fitted}{now} in the same window: "
            + (f"the fit left out excluded_regions=[{left_out}], which this "
               f"pattern does not, so set them on the pattern" if left_out else
               "it is not the pattern the result was fitted to, so pass that one")
            + f", or pass {keyword} to fit this one as it stands")
    return windows


def _restart_values(mtable, result: RefinementResult) -> dict[str, float]:
    """The rows of ``result`` a restart writes back (WP-2103).

    Every row it refined that names a free-able row here: not tied, not
    locked, and not a row the caller both set (:meth:`set_values`) and held
    (that value is the caller's, and wins over the saved one).  A row held but
    never set takes the saved value, so the calibrate-hold-rerun workflow
    carries the calibration.  A parametric target is a
    tied row, so its coefficients carry it.  A refined row this object has
    no place for means it was built differently from the fit that made
    ``result`` (another declaration, another pattern count): refused,
    naming the first few, since writing the rest would drop those rows
    silently.
    """
    out: dict[str, float] = {}
    unplaced: list[str] = []
    for row in result.parameters:
        try:
            where = mtable.places(row.path)
        except ValueError:
            if row.vary:
                unplaced.append(row.path)
            continue
        if any(mtable._entry(h, p).tie is not None or mtable._entry(h, p).locked
               for h, p in where):
            continue
        if mtable.held_by(row.path) == "caller" and any(
                place in mtable.user_set for place in where):
            continue
        out[row.path] = float(row.value)
    if unplaced:
        shown = ", ".join(repr(n) for n in unplaced[:3])
        more = f" and {len(unplaced) - 3} more" if len(unplaced) > 3 else ""
        raise ValueError(
            f"result= refined {shown}{more}, which this joint fit has no row "
            "for; build the object from the inputs (patterns and declaration) "
            "the result was fitted with")
    return out


def _write_restart(mtable, result: RefinementResult) -> None:
    """Put ``result``'s answer into the tables: :func:`_restart_values`, and
    each rigid body turned to where that answer had it.

    A body's rotation and torsion rows are in the result as the steps they
    are, zero after every commit, so writing them back left the body at the
    orientation and torsions this object was built with (WP-2418: started 10°
    off, a refit moved its atoms by up to 0.47 Å).  Its atoms' rows hold the
    pose, and a series carries one the same way
    (:meth:`~rietx.params.vector.ParameterTable.turn_bodies_onto`).  A turn you
    set and hold here stays yours, as any other row does.  A result whose body
    cannot stand here is refused, with every value put back.
    """
    values = _restart_values(mtable, result)
    before = [({e.path: e.value for e in t.entries}, t.holds_answer) for t in mtable.tables]
    mtable.write_values(values, record=False)
    rows = {row.path: float(row.value) for row in result.parameters}
    turned = False
    for h, table in enumerate(mtable.tables):
        names = {e.path: mtable.row_path(h, e) for e in table.entries}
        fitted = {path: rows[name] for path, name in names.items() if name in rows}
        try:
            turned |= bool(table.turn_bodies_onto(
                fitted, lambda path, names=names: names[path] in values))
        except ValueError as exc:
            for t, (held, answer) in zip(mtable.tables, before, strict=True):
                for e in t.entries:
                    e.value = held[e.path]
                t.holds_answer = answer
                t.refresh_ties()
            mtable.apply_to_models()
            mtable._rebuild_columns()
            raise ValueError(
                f"result= in pattern {h}: {exc}; build the object from the inputs "
                "(patterns and declaration) the result was fitted with") from None
    if turned:
        # composed into the record, as the fit's own commit left it: the
        # restart's increments start at zero
        mtable.commit(mtable.x0())
        mtable.apply_to_models()
        mtable._rebuild_columns()


def _claimed_geometries(kinds: Sequence[str],
                        mtable: MultiParameterTable) -> list[str | None]:
    """The geometry each pattern hands :func:`resolve_plan`: its own.

    ``None`` for a pattern whose zero shift moves with that of a pattern of
    another geometry: the caller shared it
    (``Declaration(shared=["instrument.zero_shift"])``), or tied both rows
    onto one variable.  The pattern that is not Bragg-Brentano refines that
    zero, so it moves in the Bragg-Brentano pattern too, and freeing the
    displacement beside it would free both, which the maintainer's ruling of
    2026-11-16 excludes.  A zero the caller fixed moves in no pattern, so
    it withholds nothing.  The result does not yet say that a displacement
    was held (WP-2369 § Tasks).
    """
    if len(set(kinds)) == 1 or not (mtable.sharing.is_shared(_ZERO_GLOB) or mtable.user_ties
                                    or mtable.parametric or mtable.expressions):
        return list(kinds)      # nothing joins two rows, so none is asked
    moves = [set(mtable.would_free([mtable._canonical(h, _ZERO_GLOB)]))
             for h in range(len(kinds))]
    return [None if any(other != kind and mine & theirs
                        for other, theirs in zip(kinds, moves, strict=True)) else kind
            for kind, mine in zip(kinds, moves, strict=True)]


def _resolve_joint_plan(plan: RefinementPlan | PlanSpec | str, mode: str,
                        mtable: MultiParameterTable) -> RefinementPlan:
    """:func:`resolve_plan` for a joint fit: each pattern's own geometry picks.

    The displacement and the zero are per-pattern rows, so a preset that frees
    the displacement in place of the zero on Bragg-Brentano does it for those
    patterns and frees the zero for the others (WP-2369, issue #1409 item 1).
    Where every pattern resolves the name alike, that plan runs as it stands.
    Where they differ, the globs all of them free stay bare and each other one
    is written on its own pattern's row.  A plan object or a ``PlanSpec`` runs
    as given, as in a single fit.
    """
    if isinstance(plan, str):
        plan = current_preset(plan)     # an old name warns once, not per geometry
    kinds = _claimed_geometries([i.geometry.kind for i in mtable.instruments],
                                mtable)
    built = {k: resolve_plan(plan, mode, k) for k in dict.fromkeys(kinds)}
    plans = [built[k] for k in kinds]
    mtable.refuse_numbered(g for p in built.values() for s in p.stages
                           for g in (*s.turn_on, *(s.turn_off or ())))
    if all(p == plans[0] for p in plans):
        return plans[0]
    stages = []
    for each in zip(*(p.stages for p in plans), strict=True):
        common = [g for g in each[0].turn_on if all(g in s.turn_on for s in each)]
        # a row the pattern lacks (a time-of-flight bank has no zero in
        # degrees) is left out: written on that pattern it would be reported
        # as an unknown path, where the bare glob had found another's row
        own = [mtable._canonical(h, g) for h, s in enumerate(each)
               for g in s.turn_on if g not in common and g in mtable._names(h)]
        stages.append(dataclasses.replace(
            each[0], turn_on=[*common, *dict.fromkeys(own)],
            # ``lab_bragg_brentano``'s name for the stage freeing these two
            name=each[0].name if not own else "zero_disp"))
    return dataclasses.replace(plans[0], stages=stages)


def _refuse_joint_mode(mtable, mode: str) -> None:
    """The modes a joint fit runs, and the one Pawley fit it refuses (WP-2104).

    A Pawley joint fit is one solve only when a column couples its patterns:
    a shared row an intensity model leaves free (a cell, an instrument
    parameter), or a parametric equation's coefficients.  Each pattern's
    intensities are its own, so with nothing else shared the stacked residual
    is N independent problems, solved slower and reported as one.  Le Bail
    is refused outright: its partition runs between solves, which the joint
    path has no seam for (the 2026-11-05 ruling makes Pawley the structure-free
    direction, so that seam waits).
    """
    if mode == "rietveld":
        return
    if mode == "lebail":
        raise NotImplementedError(
            "a joint fit runs in mode='rietveld' or mode='pawley'. Le Bail's "
            "partition alternates with the solve, and the joint path has no "
            "seam for it. mode='pawley' refines the same per-reflection "
            "intensities inside the solve and can share a cell across patterns")
    if mode != "pawley":
        raise ValueError(f"unknown mode {mode!r}; a joint fit runs 'rietveld' "
                         f"or 'pawley'")
    dead = sorted({r.target for r in (*mtable.parametric, *mtable.expressions)
                   if mode_fixed_path(r.target, mode)})
    if dead:
        raise ValueError(
            f"mode={mode!r} force-fixes {', '.join(dead)}: an intensity model "
            "has no |F|² and no phase scale to fit, so an equation on it would "
            "refine nothing. Declare the equation in a Rietveld joint fit")
    if mtable.parametric or mtable.expressions:
        return
    for table in mtable.tables:
        for e in table.entries:
            if (e.tie is None and not e.locked and row_shared(mtable.sharing, e)
                    and not mode_fixed_path(e.path, mode)):
                return
    raise NotImplementedError(
        "a joint Pawley fit with nothing shared across its patterns is "
        f"{mtable.n_patterns} single Pawley fits: each pattern's intensities "
        "are its own, and so is every other free parameter here. Fit each "
        "pattern with Refinement.fit(mode='pawley'), or share a parameter "
        "(declare=Declaration(shared=[...])) or declare a parametric equation")


def _joint_mode_fixed(mtable, mode: str) -> list[str]:
    """The free joint columns ``mode`` force-fixes (``refine.mode_fixed_column``).

    Read off what each column moves in every pattern that carries it
    (:func:`_joint_column_reach`), unscoped, so a per-pattern scale
    (``pattern.1.phases.0.scale``) is the phase scale it is, and a coefficient
    driving each pattern's ``biso`` is as dead as the ``biso`` itself.
    """
    reach = _joint_column_reach(mtable)
    return [c for c in mtable.free_paths
            if mode_fixed_column([_unscoped(q) for q in reach.get(c, [c])], mode)]


def _seed_joint_pawley(models, previous) -> None:
    """Each pattern's Pawley block at a stage's start: the single runner's.

    Carried by (hkl, m) from the previous stage's compile of the same
    pattern, or, on the first stage, left at the compile's flat start
    (WP-2062); then the ridge rows (and the equal-split rows, where
    weighted) are built,
    scaled to those intensities and constant through the solve
    (``Refinement._run_stage``).
    """
    for h, model in enumerate(models):
        if previous is not None and previous[h].mode == model.mode:
            _carry_lebail(previous[h], model)
        model.build_pawley_restraint()


def _joint_identifiability(outcome, free: list[str],
                           background: dict[str, float],
                           peaks: dict[str, float],
                           roughness: dict[str, float],
                           correlation: CorrelationMatrix | None = None,
                           resolved: np.ndarray | None = None
                           ) -> Identifiability | None:
    """The joint result's identifiability carrier (WP-1341, WP-2028).

    The three screens each pattern runs on its own rows, ``background``,
    ``peaks`` and ``roughness``, keyed ``pattern.<h>.``, beside the parameter-space tables
    ``check_guards`` measures after its loop, asked here of the **joint**
    matrix, since that is what was solved (#1205's ruling): the worst |ρ|
    pairs of the joint correlation, which ``HIGH_CORRELATION`` thresholds,
    and the softest modes of the joint unit-column normal matrix, restraint and
    penalty rows included as in a single fit, named by the joint paths (shared bare, a pattern's own ``pattern.<h>.``).  A mode
    can then mix a shared B with each pattern's scale, which no pattern's
    own rows can show.  The single fit's held-parameter exchangeability scan
    is not run: the ruling named the two tables, and the scan re-compiles a
    model, which a joint fit has one of per pattern.

    ``correlation`` is the whole joint matrix as the result stores it (WP-1990)
    and ``resolved`` the same matrix as an array, with a pair the data do not
    determine blanked (WP-2050): ``top_correlations`` reads that one, so a
    pair it quotes is the field's entry bit for bit.

    ``None`` where nothing was measured, the single fit's empty state.
    """
    top: list = []
    modes: list = []
    if resolved is not None and len(free) > 1:
        top = top_correlations(np.asarray(resolved), free)
    if outcome.jac is not None and len(free) > 1:
        try:
            # every row the solve held, a restraint's and a background
            # penalty's with the data's, as a single fit's Jacobian has them
            modes = soft_modes(outcome.jac if outcome.jac_all_rows is None
                               else outcome.jac_all_rows, free)
        except np.linalg.LinAlgError:
            # ``check_guards``' rule: the covariance already failed to form and
            # said so (COVARIANCE_UNAVAILABLE); anywhere it formed, stay loud
            if getattr(outcome, "covariance_error", None) is None:
                raise
    if not (background or peaks or roughness or top or modes
            or correlation is not None):
        return None
    return Identifiability(background_absorption=background,
                           extra_peak_absorption=peaks,
                           roughness_absorption=roughness,
                           top_correlations=top, soft_modes=modes,
                           correlation=correlation)


def _row_shared(mtable, entry) -> bool:
    """Whether a table entry is one column of the joint fit
    (:func:`~rietx.params.multi.row_shared`, read with ``mtable``'s map)."""
    return row_shared(mtable.sharing, entry)


def _hist_floors(at_bounds, h: int) -> set[str]:
    """Pattern ``h``'s paths whose ``FLOOR_HIT`` fired, as its values spell them.

    The joint findings name a shared row bare and a per-pattern row
    ``pattern.h.…`` (``_parameters`` keys on the same spelling).  The
    microstructure block (WP-1914) and the declared-peak diagnostics
    (WP-2141) read one pattern's own dict, so a shared floor passes through
    and that pattern's ``pattern.h.`` one loses its prefix.
    """
    own = f"pattern.{h}."
    return {_unscoped(p) for f in at_bounds if f.code == "FLOOR_HIT"
            for p in f.paths
            if p.startswith(own) or not p.startswith("pattern.")}


#: the entries that move an ADP site: the free columns, and the U^ij rows
#: they drive
_ADP_LEAVES = tuple(f"adp.{k}" for k in range(6)) + (
    "u11", "u22", "u33", "u12", "u13", "u23")


def _specimen_path(mtable, h: int, path: str) -> str:
    """``path`` as the joint result spells it in pattern ``h``.

    A shared path is bare and a per-pattern one ``pattern.h.``-scoped
    (:meth:`~rietx.params.multi.MultiParameterTable._canonical`).  An ADP
    finding names its site (``phases.0.atoms.O2``), which is no table entry:
    the site is the pattern's own when **any** entry that moves it is
    (``adp.k`` is the column a joint fit frees, ``u11`` only its follower).
    A texture finding names its block (``phases.0.texture``) the same way, and
    the entries that move it are the block's coefficients.
    """
    if _ADP_SITE.fullmatch(path):
        moved = [f"{path}.{leaf}" for leaf in _ADP_LEAVES]
    elif _TEXTURE_BLOCK.fullmatch(path):
        moved = [e.path for e in mtable.tables[h].entries
                 if e.path.startswith(f"{path}.")]
    else:
        return mtable._canonical(h, path)
    shared = all(mtable.sharing.is_shared(q) for q in moved)
    return path if shared else f"pattern.{h}.{path}"


#: an ADP finding's subject: a site, not an entry
_ADP_SITE = re.compile(rf"phases\.\d+\.atoms\.{SEGMENT}")
#: a texture finding's subject: a phase's block, not a coefficient
_TEXTURE_BLOCK = re.compile(r"phases\.\d+\.texture")


def _joint_instrument_at_defaults(models, mtable) -> dict[str, float | str]:
    """Each pattern's held package defaults, as the joint result spells them.

    :func:`~rietx.refine._instrument_at_defaults` asked of each pattern's own
    model and table, since each pattern has its own instrument (WP-2369,
    #1409 item 6).  A per-pattern row is ``pattern.h.``-scoped and a shared
    one bare, listed once, by the first pattern whose table holds it: a held
    shared row need not be in pattern 0's table (a Kα2 weight declared shared
    where pattern 0 has one line), and reading pattern 0 alone dropped it.
    The geometry and its radius are no table entries, so no declaration can
    share them, and their keys are always scoped.  :meth:`RefinementResult.for_pattern` hands
    pattern ``h`` its own keys, unscoped.
    """
    out: dict[str, float | str] = {}
    for h, (model, table) in enumerate(zip(models, mtable.tables, strict=True)):
        entries = {e.path: e for e in table.entries}
        for path, value in _instrument_at_defaults(model, table).items():
            entry = entries.get(path)
            if entry is not None and _row_shared(mtable, entry):
                out.setdefault(path, value)
            else:
                out[f"pattern.{h}.{path}"] = value
    return out


def _specimen_once(mtable, models, check) -> list[GuardFinding]:
    """A specimen guard asked of every pattern's table and model (WP-2028).

    Before WP-2028 ``_top_diagnostics`` asked pattern 0 alone, on the
    reason "every pattern's gives the same".  That held while the
    structure was one object.  Since WP-1325 a path can be per pattern
    (``Declaration.per_pattern``, a parametric target), and a bad value in
    another pattern's copy fired nothing.  :func:`_stephens_once`'s shape:
    each pattern is asked, and a finding is kept once per path as the
    joint result spells it, so a shared path is one finding named bare and a
    per-pattern path one finding per pattern that holds the value, named
    ``pattern.h.…``.  A pattern's finding keeps its own number; for a shared
    path the first pattern's is kept, which every table holds the same.
    """
    seen: dict[tuple[str, ...], GuardFinding] = {}
    for h, (table, model) in enumerate(zip(mtable.tables, models, strict=True)):
        for finding in check(table, model):
            paths = tuple(_specimen_path(mtable, h, p) for p in finding.paths)
            if paths != finding.paths:
                message = finding.message
                for bare, scoped in zip(finding.paths, paths, strict=True):
                    message = message.replace(bare, scoped, 1)
                finding = dataclasses.replace(finding, paths=paths,
                                              message=message)
            seen.setdefault(paths, finding)
    return list(seen.values())


def _large_biso_once(mtable, models) -> list[GuardFinding]:
    """``BISO_UNUSUALLY_LARGE`` for the joint fit (WP-2028, maintainer's ruling
    on #1205).

    The Lindemann bound is the *cell's*, so a B shared across patterns that
    each hold their own cell is read against several bounds.  It is tested
    against the **loosest** of them and the message names that pattern: the
    tightest, or pattern 0's, would report one cell's reading as a fact
    about the B while another pattern's cell admits it.  A per-pattern B
    is one cell's alone and keeps its own bound.  Firing past the loosest
    bound says the B is implausible for every cell it serves.
    """
    flagged: dict[str, list[tuple[int, float, float]]] = {}
    for h, (table, model) in enumerate(zip(mtable.tables, models, strict=True)):
        for path, biso, bound in biso_over_bound(table, model):
            flagged.setdefault(mtable._canonical(h, path), []).append(
                (h, biso, bound))
    n = len(mtable.tables)
    out: list[GuardFinding] = []
    for scoped, rows in flagged.items():
        shared = not scoped.startswith("pattern.")
        if shared and len(rows) < n:
            continue  # a pattern's cell admits it: not a fact about the B
        h, biso, bound = max(rows, key=lambda r: r[2])
        finding = GuardFinding.large_biso(scoped, biso, bound)
        if shared and n > 1:
            finding = dataclasses.replace(
                finding, message=finding.message[:-1]
                + f"; the loosest of {n} patterns' cells, pattern {h})")
        out.append(finding)
    return out


def _occupancy_once(mtable, per_values, per_esds) -> list[Diagnostic]:
    """``OCCUPANCY_ABOVE_ONE`` for the joint fit, asked of every pattern.

    :func:`_specimen_once`'s shape (WP-2028).  An occupancy can be per
    pattern (``Declaration.per_pattern``), and pattern 0's copy says
    nothing of pattern 1's.  A shared occupancy is one finding named bare,
    a per-pattern one a finding per pattern that holds a value above 1,
    named ``pattern.h.…`` with its own value and esd.
    """
    seen: dict[str, Diagnostic] = {}
    for h, table in enumerate(mtable.tables):
        for d in _occupancy_flag_diagnostics(
                per_values[h], set(table.moving_paths), mtable.structures[h],
                per_esds[h] if per_esds else {}):
            (path,) = d.where
            scoped = _specimen_path(mtable, h, path)
            if scoped != path:
                d = d.model_copy(update={
                    "where": [scoped],
                    "message": f"{d.message} (pattern {h})"})
            seen.setdefault(scoped, d)
    return list(seen.values())


def _rigid_body_once(mtable, per_esds) -> list[Diagnostic]:
    """``RIGID_BODY_UNSUPPORTED`` for the joint fit, asked of every pattern
    (WP-2332, issue #1988).

    :func:`_occupancy_once`'s shape.  A body DOF is the structure's, so a
    shared one is one finding named bare; one made per pattern
    (``Declaration.per_pattern``) is a finding per pattern whose column
    measured nothing, named ``pattern.h.…``, with the turn its suggestion
    names to hold scoped the same way, since a bare glob holds every
    pattern's copy.  ``per_esds`` are each pattern's physical esds off its
    slice of the joint covariance, where an unmeasured column is absent; the
    caller asks only when there is a covariance, as the single fit does.
    """
    seen: dict[tuple[str, ...], Diagnostic] = {}
    for h, table in enumerate(mtable.tables):
        for d in _rigid_body_unsupported(table, per_esds[h],
                                         verb="JointRefinement"):
            where = [_specimen_path(mtable, h, p) for p in d.where]
            if where != d.where:
                message = d.message
                for bare, scoped in zip(d.where, where, strict=True):
                    message = message.replace(bare, scoped, 1)
                # phases.<i>.rigid_bodies.<k>, the base the advice names
                turn = ".".join(d.where[0].split(".")[:4]) + ".rotation."
                suggestion = d.suggestion.replace(
                    f"{turn}*", _specimen_path(mtable, h, f"{turn}0")[:-1] + "*")
                d = d.model_copy(update={"where": where,
                                         "message": f"{message} (pattern {h})",
                                         "suggestion": suggestion})
            seen.setdefault(tuple(where), d)
    return list(seen.values())


def _stephens_once(mtable, models) -> list[GuardFinding]:
    """``STEPHENS_STRAIN_NOT_POSITIVE`` for the joint fit, one per phase.

    The coefficients are shared but the cone is tested on *measured*
    directions (``check_stephens_positive``), and each pattern measures its
    own; a phase is named from the first pattern whose reflections leave
    the cone, so one specimen's one coefficient set is one finding.
    """
    seen: dict[tuple[str, ...], GuardFinding] = {}
    for table, model in zip(mtable.tables, models, strict=True):
        for finding in check_stephens_positive(table, model):
            seen.setdefault(tuple(finding.paths), finding)
    return list(seen.values())


def _first_per_path(mtable, models, check) -> list[GuardFinding]:
    """``check(table, model)`` on every pattern, one finding per path tuple:
    :func:`_stephens_once`'s shape for a guard that reads the compile."""
    seen: dict[tuple[str, ...], GuardFinding] = {}
    for table, model in zip(mtable.tables, models, strict=True):
        for finding in check(table, model):
            seen.setdefault(tuple(finding.paths), finding)
    return list(seen.values())


def _size_sharing_diagnostics(mtable) -> list[Diagnostic]:
    """``SIZE_NORMALISED_ACROSS_WAVELENGTHS`` — what a joint fit did to a size.

    An **info** row, and the WP-1076 shape is why it exists at all: before
    WP-1131 a joint fit of patterns at different wavelengths served one
    ``lor_size`` column to all of them, which is one specimen wearing as many
    crystallite sizes as it has wavelengths — the fit reported ``converged``,
    the cell came back right, and nothing named the cause.  Now the shared
    column is the coefficient at the reference wavelength and each pattern
    carries its own, so the finding is no longer a defect to warn about; it is
    an action to *state*, exactly as ``PHASE_UNCONSTRAINED`` states what was
    held.  A reader who does not know the coefficient was rescaled would read
    ``phases.0.lor_size`` as the number their second pattern shows.

    Silent unless there is something to say: no scaling declared (one
    pattern, equal wavelengths, or a source with no declared line), or every
    scaled term still sitting at zero, where the correction is 0.0 either way
    and naming it would be noise on every joint fit that never freed a width.
    """
    scales = getattr(mtable, "value_scales", None)
    if not scales or not any(scales):
        return []
    if any(ins.source.kind == "neutron_tof" for ins in mtable.instruments):
        return _size_unit_diagnostics(mtable, scales)
    lams = [_main_wavelength(ins.source) for ins in mtable.instruments]
    out: list[Diagnostic] = []
    ref = lams[0]
    for path in sorted(set().union(*(set(s) for s in scales))):
        values = [t.entries[t._paths[path]].value for t in mtable.tables
                  if path in t._paths]
        if not any(v != 0.0 for v in values):
            continue
        factors = [s.get(path, 1.0) for s in scales]
        term = path.rsplit(".", 1)[-1]
        power = "λ" if SIZE_LAMBDA_POWER[term] == 1.0 else "λ²"
        out.append(Diagnostic(
            level="info", code="SIZE_NORMALISED_ACROSS_WAVELENGTHS",
            where=[path], value=float(max(factors) / min(factors)),
            message=(
                f"{path} is a size term that goes as {power}, and this joint "
                f"fit spans λ = {min(lams):.5g}-{max(lams):.5g} Å. The shared "
                f"column is the coefficient at λ = {ref:.5g} Å "
                f"(pattern 0). Each pattern's own copy carries "
                f"{', '.join(f'{f:.4g}' for f in factors)}× it respectively: "
                f"{', '.join(f'{v:.6g}' for v in values)} deg"
                f"{'²' if term.startswith('gauss') else ''}."),
            suggestion=(
                "Read the size with rietx.model.profiles.caglioti."
                "apparent_size_from_size_coefficient and each pattern's own "
                "λ. To refine an independent size per pattern, use "
                'Declaration(per_pattern=["phases.*.lor_size", '
                '"phases.*.gauss_size"]).'),
        ))
    return out


def _peak_equation_sharing_diagnostics(mtable) -> list[Diagnostic]:
    """``PEAK_EQUATION_SHARED_ACROSS_WAVELENGTHS`` — a peak equation's
    coefficient is one number in degrees across patterns of different λ
    (WP-2107, the maintainer's ruling of 2026-11-20, option a).

    A peak equation's width and position targets are in degrees 2θ.  A
    size-like term, (180/π)·K·λ/(L·cosθ), needs coefficients in the ratio of
    the wavelengths for one specimen, while a strain-like term, 2ε·tanθ,
    reads no λ.  The package cannot tell which one the user wrote, so where
    :data:`~rietx.params.multi.SIZE_LAMBDA_POWER` converts the built-in size
    terms, this one warns.  TOPAS's practice is to write such a term per
    pattern, or with its ``Lam`` in the expression.

    Fires once per equation whose coefficients are shared (one column of the
    joint fit, :func:`~rietx.params.multi.row_shared`, and no parametric
    equation's target), whose target carries degrees, in a joint fit whose
    patterns declare at least two different wavelengths.  Silent with one
    wavelength, with a source that declares no line, for an
    ``intensity_factor``, a pure number, and for an equation whose expression
    reads ``wavelength`` (WP-2152): the user wrote its λ dependence, as a
    parametric equation states a driven coefficient's.  The parametric silence
    is per coefficient, but this one covers the whole expression.  A phase
    holds one equation per target, so a strain term beside the λ-reading one
    (``+ w*tan(theta)``), rightly shared, is silent.  So is a size term in
    degrees there (``+ x/cos(theta)``), the known limit.  Another target's
    degree-only equation on the same phase warns.
    """
    lams = [_main_wavelength(ins.source) for ins in mtable.instruments]
    if any(lam is None for lam in lams) or len(set(lams)) < 2:
        return []
    driven = set().union(*(mtable.parametric_targets(h) for h in range(len(lams))))
    shared: dict[str, list[str]] = {}
    for e in mtable.tables[0].entries:
        m = re.fullmatch(r"((?:phases\.\d+|instrument)\.peak_equations\.\d+)\.(\w+)",
                         e.path)
        if m and _row_shared(mtable, e) and e.path not in driven:
            shared.setdefault(m.group(1), []).append(m.group(2))
    out: list[Diagnostic] = []
    for prefix, names in shared.items():
        base, _, index = prefix.rpartition(".peak_equations.")
        if base == "instrument":
            eq = mtable.instruments[0].peak_equations[int(index)]
            owner = "The instrument"
        else:
            phase = mtable.structures[0].phases[int(base.split(".")[1])]
            eq = phase.peak_equations[int(index)]
            owner = f"Phase {base.split('.')[1]} ({phase.name})"
        if eq.target == "intensity_factor" or "wavelength" in eq.reads():
            continue
        unit = "deg²" if eq.target == "gauss_fwhm_squared" else "degrees"
        noun = "its coefficient" if len(names) == 1 else "its coefficients"
        out.append(Diagnostic(
            level="warning", code="PEAK_EQUATION_SHARED_ACROSS_WAVELENGTHS",
            where=[prefix], value=float(max(lams) / min(lams)),
            message=(
                f"{owner}'s peak equation {eq.target} = {eq.expression} "
                f"({prefix}) shares {noun} {', '.join(names)} in {unit} across "
                f"patterns at λ = {min(lams):.5g}-{max(lams):.5g} Å. The right "
                f"value in {unit} can differ with wavelength: a size-like term "
                "scales with λ, and a strain-like one does not."),
            suggestion=(
                "For a wavelength-dependent term, give each pattern its own "
                "coefficient: Declaration(per_pattern=["
                + ", ".join(f'"{prefix}.{n}"' for n in names) + "]). "
                "A term that reads no λ, such as a strain's tan(theta), can "
                "stay shared."),
        ))
    return out


def _size_unit_diagnostics(mtable, scales) -> list[Diagnostic]:
    """``SIZE_NORMALISED_ACROSS_WAVELENGTHS`` on a list holding a bank (T-5c).

    The same statement in each pattern's own unit: K/L in Å⁻¹ on a bank,
    (180/π)·K·λ/L in degrees on a scan (``params.multi.size_unit``)."""
    out: list[Diagnostic] = []
    units = ["Å⁻¹" if ins.source.kind == "neutron_tof"
             else f"deg at λ = {_main_wavelength(ins.source):.5g} Å"
             for ins in mtable.instruments]
    for path in sorted(set().union(*(set(sc) for sc in scales))):
        values = [t.entries[t._paths[path]].value for t in mtable.tables
                  if path in t._paths]
        if not any(v != 0.0 for v in values):
            continue
        factors = [sc.get(path, 1.0) for sc in scales]
        square = path.rsplit(".", 1)[-1].startswith("gauss")
        out.append(Diagnostic(
            level="info", code="SIZE_NORMALISED_ACROSS_WAVELENGTHS",
            where=[path], value=float(max(factors) / min(factors)),
            message=(
                f"{path} is one specimen size held in each pattern's own unit: "
                f"K/L in Å⁻¹ on a time-of-flight bank, (180/π)·K·λ/L on a scan. "
                f"The shared column is a bank's (Å⁻¹"
                f"{', squared' if square else ''}), whatever the list order; "
                f"each pattern carries "
                f"{', '.join(f'{f:.4g}' for f in factors)}× it: "
                + ", ".join(f"{v:.6g} ({u})" for v, u in zip(values, units, strict=True))
                + "."),
            suggestion=(
                "Read the size off the result's microstructure block. To refine "
                "an independent size per pattern, use "
                'Declaration(per_pattern=["phases.*.lor_size", '
                '"phases.*.gauss_size"]).'),
        ))
    return out


def _parametric_range_diagnostics(mtable) -> list[Diagnostic]:
    """``PARAMETRIC_OUT_OF_RANGE`` — a dependent the coefficients put outside
    its own bounds (WP-1325).

    The WP-1119 hazard one rank up: a pattern's target is Σ_j Φ_kj·c_j over
    unbounded coefficients.  A ``constant`` declaration's one coefficient
    carries the target's box itself (``MultiParameterTable._install_parametric``),
    and under the default LM driver a linear target's bounds are rows held
    inside the step (``least_squares._joint_tied_bound_inequalities``).  So the
    answer is read: one warning per declaration, naming every subset pattern
    whose dependent left its declared range, at the value it took.  ``value``
    is how many.

    It fires under TRF, which takes no rows, and for an ``expression`` target
    that is not linear in its variables (WP-2156).
    The write-back after each stage clamps the target into the model at the
    bound it crossed (``MultiParameterTable.apply_to_models``), so the fit
    finishes, and this table keeps the equation's value, which the warning
    quotes and the result's rows carry.  Under the default LM driver a linear
    target cannot reach it.  Settled by Claude 2026-11-09 under the Stephens
    cone's precedent (a constraint LM holds in the step is a guard where it
    cannot) and the declared-name rule (WP-1076); the maintainer may reverse it.
    """
    out: list[Diagnostic] = []
    # an expression's target is as unbounded as a sum of terms (WP-1964)
    for r in (*mtable.parametric, *mtable.expressions):
        bad = []
        for h in r.patterns:
            table = mtable.tables[h]
            e = table.entries[table._paths[r.target]]
            if not e.lo <= e.value <= e.hi:
                bad.append((h, e.value, e.lo, e.hi))
        if not bad:
            continue
        shown = "; ".join(f"pattern {h}: {v:.6g} outside [{lo:g}, {hi:g}]"
                          for h, v, lo, hi in bad[:5])
        more = f" (and {len(bad) - 5} more)" if len(bad) > 5 else ""
        out.append(Diagnostic(
            level="warning", code="PARAMETRIC_OUT_OF_RANGE",
            where=[f"pattern.{h}.{r.target}" for h, *_ in bad], value=float(len(bad)),
            message=(f"Parametric equation {r.name!r} puts {r.target} outside its own "
                     f"bounds in {len(bad)} of {len(r.patterns)} patterns: "
                     f"{shown}{more}. The model there holds the bound the value "
                     f"crossed."),
            suggestion=("Narrow the subset to where the form holds, or bound the "
                        "variables so the expression stays inside the range."
                        if r.equation.basis == "expression" else
                        "Narrow the subset to where the form holds, lower the "
                        "polynomial's order, or declare a design basis that "
                        "stays inside the range.")))
    return out


def _joint_past_limit_diagnostics(mtable) -> list[Diagnostic]:
    """The single fit's finding for the caller's ties and formulas, a row the
    patterns share once and bare (:func:`rietx.refine._past_limit_diagnostics`).
    What a declared equation sets is :func:`_parametric_range_diagnostics`'."""
    rows: dict[str, tuple] = {}
    crossed: dict[str, tuple] = {}
    for h, table in enumerate(mtable.tables):
        targets = mtable.equation_targets(h)
        for e in (e for e in table.past_limits() if e.path not in targets):
            name = e.path if _row_shared(mtable, e) else f"pattern.{h}.{e.path}"
            rows.setdefault(name, (name, e, table))
        for e in table.crossed_limits():
            name = e.path if _row_shared(mtable, e) else f"pattern.{h}.{e.path}"
            crossed.setdefault(name, (name, e, table))
    return (_past_limit_diagnostics(list(rows.values()))
            + _crossed_limit_diagnostics(list(crossed.values())))


def _equation_rows(mtable) -> dict[str, list[str]]:
    """Per row of the joint result, the declarations whose coefficients set it.

    A row is an equation's when one of the equation's coefficients moves it, read off
    each table's :meth:`~rietx.params.vector.ParameterTable.entry_reach` (the
    WP-1342 reading of **C**, through the declarations so a held coefficient
    still counts) and spelled as ``_parameters`` spells the row
    (``mtable._canonical``).  So: the target in each subset pattern, what
    follows it there (a cubic cell's b and c), and the coefficient's own
    ``vars.`` row.  Several equations reach one row only through a caller's tie
    combining their targets, and then the row names each, in declaration
    order.  Empty when nothing was declared (WP-1325).
    """
    out: dict[str, list[str]] = {}
    if not (mtable.parametric or mtable.expressions):
        return out

    def mark(h: int, q: str, name: str) -> None:
        names = out.setdefault(mtable._canonical(h, q), [])
        if name not in names:
            names.append(name)

    for h, table in enumerate(mtable.tables):
        reach = table.entry_reach()
        for r in mtable.parametric:
            for path in r.paths:
                for q in reach.get(path, (path,)):
                    mark(h, q, r.name)
        # An expression's variable may feed several equations, so its reach
        # would mark each one's target with every name.  An expression's rows
        # are its own variables and, in each subset pattern, the rows of the
        # block that writes its target: the target and what follows it, a
        # cubic b and c (WP-1964).
        written = {}
        if mtable.expressions:
            path_of = {i: p for p, i in table._paths.items()}
            for _block, (_ins, outs) in zip(table.derived, table._derived_idx, strict=True):
                rows = [path_of[int(i)] for i in outs]
                for q in rows:
                    written[q] = rows
        for r in mtable.expressions:
            for path in r.paths:
                if path in table._paths:     # a per-pattern variable is not everywhere
                    mark(h, path, r.name)
            if h in r.patterns:
                for q in written.get(r.target, (r.target,)):
                    mark(h, q, r.name)
    return out


def _parametric_unseen(models, mtable, sigma: float = PHASE_SUPPORT_SIGMA
                       ) -> dict[str, frozenset[int]]:
    """Per declaration, the subset patterns that cannot see its target.

    :func:`_unseen`, the predicate the stage's support hold uses (WP-1301),
    asked of each subset pattern's own copy of the target at the answer.
    Empty when nothing was declared (WP-1325).  ``sigma`` is the threshold
    ``PHASE_UNCONSTRAINED`` reads (``refine._reported_support_sigma``,
    WP-2002 B1): a report, so it speaks with the hold switched off.
    ``models`` goes to :func:`_unseen` as the hold passes it, so an
    instrument target on a pattern that sees no phase is unseen (WP-2049).
    """
    if not (mtable.parametric or mtable.expressions):
        return {}
    absent = _joint_unsupported_phases(models, mtable, sigma)
    return {r.name: frozenset(k for k in r.patterns
                              if _unseen(mtable, f"pattern.{k}.{r.target}", absent,
                                         models=models))
            for r in (*mtable.parametric, *mtable.expressions)}


def _parametric_glob_diagnostics(mtable) -> list[Diagnostic]:
    """``PARAMETRIC_GLOB_SKIPPED`` — a glob target's matched paths that no
    equation can drive and the caller could not foresee (WP-1965).

    A glob target expands at resolution into one declaration per matched path
    (``params.parametric.expand_glob``), skipping each path a bare target on it
    would be refused for: tied, locked or held.  Only the skip the caller could
    not foresee stays on the record, the floating origin's hold; a symmetry tie
    or lock is silent (the maintainer's ruling on #1619, 2026-11-17), so a cubic
    ``phases.0.cell.*`` does not print one line on every fit.  One info per
    declaration with any such path; ``where`` names each, ``value`` counts them.
    """
    out: list[Diagnostic] = []
    for record in mtable.glob_expansions:
        if not record.skipped:
            continue
        by_reason: dict[str, list[str]] = {}
        for path, why in record.skipped:
            by_reason.setdefault(why, []).append(path)
        reasons = "; ".join(
            f"{', '.join(paths)} {('are ' + why[3:]) if len(paths) > 1 and why.startswith('is ') else why}"
            for why, paths in by_reason.items())
        n_skip, n_kept = len(record.skipped), len(record.members)
        out.append(Diagnostic(
            level="info", code="PARAMETRIC_GLOB_SKIPPED",
            where=[path for path, _ in record.skipped], value=float(n_skip),
            message=(f"Parametric equation {record.name!r} on {record.glob} drives "
                     f"{n_kept} path{'' if n_kept == 1 else 's'} "
                     f"({', '.join(record.members)}) and skipped {n_skip} it matched "
                     f"that no equation can drive: {reasons}.")))
    return out


def _parametric_unseen_diagnostics(mtable, unseen: dict[str, frozenset[int]]
                                   ) -> list[Diagnostic]:
    """``PARAMETRIC_TARGET_UNSEEN`` — an equation setting its target in patterns that
    cannot see it (WP-1325).

    There the target is the equation's value at the pattern's coordinates and
    nothing that pattern measured, its esd is the equation's, and the form test
    leaves the pattern out (:func:`_parametric_form_tests`), so a wrong equation
    is carried through it unchecked.  On synthetic ramps whose minor phase
    faded out, the line's interval covered a bent truth in the gaps 0.03 of
    the time (``docs/wp/1325-parametric-series.md`` § Measured: where one
    pattern cannot see the parameter).  One warning per declaration with any
    such pattern; ``where`` names each pattern's row, ``value`` counts them.
    """
    out: list[Diagnostic] = []
    for r in (*mtable.parametric, *mtable.expressions):
        blind = sorted(unseen.get(r.name, ()))
        if not blind:
            continue
        shown = ", ".join(str(h) for h in blind[:10])
        more = f" and {len(blind) - 10} more" if len(blind) > 10 else ""
        # with every pattern blind there is no seeing pattern to carry the equation
        # from.  The support hold keeps its own coefficients where they started
        # (WP-1301), but a plan with the hold off (phase_support_sigma=None) frees
        # them against nothing, and a variable another equation reads is measured
        # there, so the advice claims neither
        all_blind = len(blind) == len(r.patterns)
        whence = ("so the equation itself is not measured: no pattern of the "
                  "subset sees the phase." if all_blind else
                  "carried from the patterns that see the phase.")
        advice = ("No pattern measures the equation, so quote none of its "
                  "coefficients unless another equation measures them." if all_blind else
                  "Quote the equation's coefficients. Narrow the subset to "
                  "the patterns that see the phase if the equation should "
                  "hold only where it is measured.")
        out.append(Diagnostic(
            level="warning", code="PARAMETRIC_TARGET_UNSEEN",
            where=[f"pattern.{h}.{r.target}" for h in blind], value=float(len(blind)),
            message=(f"Parametric equation {r.name!r} sets {r.target} in {len(blind)} of "
                     f"its {len(r.patterns)} patterns that cannot see its phase "
                     f"(patterns {shown}{more}). There the value and its esd are "
                     f"the equation's, {whence}"),
            suggestion=advice))
    return out


def _with_own_widths(starts: list[Structure], instruments: list[Instrument],
                     sharing: SharingMap) -> list[Structure]:
    """Each pattern's start with its certified standards' sizes written.

    A shared size is written once, in the unit the shared column is stated in: a
    time-of-flight bank's where one is listed, and otherwise pattern 0's
    (``params.multi._mixed_size_scales``).  A size the caller declared per
    pattern is written at each pattern's own wavelength.  Patterns that shared
    a structure still do where nothing sets them apart.
    """
    column = next((ins for ins in instruments if ins.source.kind == "neutron_tof"),
                  instruments[0]).source
    made: dict[tuple[int, int | None], Structure] = {}
    out = []
    for h, (start, ins) in enumerate(zip(starts, instruments)):
        own = {ip: ins.source for ip, phase in enumerate(start.phases)
               if phase._own_width is not None
               and not sharing.is_shared(f"phases.{ip}.lor_size")}
        key = (id(start), h if own else None)
        if key not in made:
            made[key] = with_own_width(start, column, own)
        out.append(made[key])
    # one per pattern or fewer: the caller's own count is checked by the table
    return out + starts[len(out):]


def _joint_standard_widths(mtable) -> list[Diagnostic]:
    """``STANDARD_WIDTH_HELD`` over a joint fit: a shared size once, a pattern's own each.

    The shared one is quoted from the pattern whose unit the column is in
    (:func:`_with_own_widths`).
    """
    banks = [h for h, ins in enumerate(mtable.instruments)
             if ins.source.kind == "neutron_tof"]
    first = banks[0] if banks else 0
    out: list[Diagnostic] = []
    for h, structure in enumerate(mtable.structures):
        shared = {ip for ip in range(len(structure.phases))
                  if mtable.sharing.is_shared(f"phases.{ip}.lor_size")}
        if h == first:
            out += standard_width_diagnostics(structure, phases=shared)
        out += standard_width_diagnostics(
            structure, scope=f"pattern.{h}.",
            phases=set(range(len(structure.phases))) - shared)
    return out


def _per_pattern_hold_diagnostics(stage_results: list[StageResult], mtable,
                                  structure: Structure) -> list[Diagnostic]:
    """``PHASE_HELD_IN_PATTERNS`` — a phase's per-pattern structure or scale
    held in some patterns at the answer (WP-2028).

    A record of what the fit did, never a verdict.  The answer-producing
    stage's support hold (``StageResult.held``) holds a ``pattern.h.`` copy of a
    phase's structure wherever pattern h cannot see the phase
    (:func:`_unseen`, WP-1325).  ``PHASE_UNCONSTRAINED`` names only a phase
    no pattern sees, so before this nothing said "held in 12 of 33
    patterns".  One finding per phase: ``where`` is the held rows, ``value``
    the number of patterns.  A shared path held is the joint statement's,
    ``PHASE_UNCONSTRAINED``; a parametric target is ``vars.``-driven and its
    blind patterns are ``PARAMETRIC_TARGET_UNSEEN``'s, so neither is repeated
    here, and a phase held in *every* pattern is ``PHASE_UNCONSTRAINED``'s
    (a one-pattern joint fit is that case).  The scale-B ridge's displacement hold and the flat-moment hold
    are their own codes' (``SCALE_B_INSEPARABLE``, the moment record) and
    are left out.

    **A phase's own ``pattern.h.…scale`` is counted too** (review of #1128, round
    2): a pattern with no line of the phase holds its scale at the value
    handed in (WP-1958, #1103), and where the joint fit sees the phase
    ``PHASE_UNCONSTRAINED`` is silent, so this is the one finding that says
    which patterns held it.  A scale-only hold is the same record with no
    structural rows, and a phase held in every pattern is still
    ``PHASE_UNCONSTRAINED``'s, which names the patterns itself.
    """
    if not stage_results:
        return []
    last = stage_results[-1]
    ridge = set(last.scale_b_held or ())
    targets = {f"pattern.{k}.{r.target}" for r in mtable.parametric
               for k in r.patterns}
    by_phase: dict[int, dict[int, list[str]]] = {}
    scale_rows: dict[int, dict[int, list[str]]] = {}
    for path in last.held:
        h = mtable._owner(path)
        if h is None or path in targets:
            continue
        bare = _unscoped(path)
        m = _PHASE_PREFIX.match(bare)
        if m is None or ".moment." in bare:
            continue
        ip = int(m.group(1))
        if bare == f"phases.{ip}.scale":
            scale_rows.setdefault(ip, {}).setdefault(h, []).append(path)
            continue
        # ``refine._DISPLACEMENT_PATH`` is the one spelling of the columns the
        # ridge hold takes: ``adp.k`` is the free column of an anisotropic site
        if ip in ridge and _DISPLACEMENT_PATH.match(bare):
            continue
        by_phase.setdefault(ip, {}).setdefault(h, []).append(path)
    n = mtable.n_patterns
    out: list[Diagnostic] = []
    for ip in sorted(set(by_phase) | set(scale_rows)):
        structure_rows = by_phase.get(ip, {})
        patterns = sorted(set(structure_rows) | set(scale_rows.get(ip, {})))
        if len(patterns) == n:
            # held in every pattern is a phase no pattern sees, which is
            # ``PHASE_UNCONSTRAINED``'s statement and not repeated here
            continue
        where = [p for h in patterns for p in structure_rows.get(h, [])]
        n_structure = len(where)
        where += [p for h in patterns for p in scale_rows.get(ip, {}).get(h, [])]
        name = (structure.phases[ip].name if ip < len(structure.phases)
                else f"phase {ip}")
        clauses = []
        if n_structure:
            clauses.append(
                f"their own copies of its structure ({n_structure} "
                f"row{'' if n_structure == 1 else 's'}) keep the values the "
                f"stage started from and carry no esd")
        if len(where) > n_structure:
            clauses.append("their own scale keeps the value handed in and "
                           "is not a measurement there")
        shown = ", ".join(str(h) for h in patterns[:10])
        more = f" and {len(patterns) - 10} more" if len(patterns) > 10 else ""
        out.append(Diagnostic(
            level="info", code="PHASE_HELD_IN_PATTERNS",
            where=where, value=float(len(patterns)),
            message=(f"Phase {ip} ({name}) was held in {len(patterns)} of {n} "
                     f"patterns ({'pattern' if len(patterns) == 1 else 'patterns'} "
                     f"{shown}{more}) by stage {last.name!r}: those patterns "
                     f"cannot see it, so "
                     + "; ".join(clauses) + ".")))
    return out + _blank_pattern_instrument_held(stage_results, mtable)


def _blank_pattern_instrument_held(stage_results: list[StageResult],
                                   mtable) -> list[Diagnostic]:
    """``PHASE_HELD_IN_PATTERNS`` for the instrument a blank pattern holds
    (WP-2028, from WP-2049).

    A pattern that sees no phase holds its own instrument rows that reach it
    only through phase peaks (``refine._peak_only_instrument_path``): zero
    shift, the profile terms.  ``refine._instrument_held`` reads them off the
    answer's stage, the single fit's reading.  The single fit says it in
    ``PHASE_UNCONSTRAINED``'s first finding; a joint fit whose other patterns
    see the phases says nothing there, and with the structure shared no phase
    row is held, so the phases' own findings above are silent too.  This is
    one finding for every blank pattern, under the code that records the
    holds a joint fit made in some patterns, its rows in ``where`` so each
    pattern's view carries it.  A shared instrument row, and a fit whose
    every pattern is blank, are ``PHASE_UNCONSTRAINED``'s, as above.
    Settled by Claude, checked blind (WP-2028 handover, 2026-12-10).
    """
    paths, _ = _instrument_held(stage_results)
    rows = [p for p in paths if mtable._owner(p) is not None]
    patterns = sorted({mtable._owner(p) for p in rows})
    n = mtable.n_patterns
    if not rows or len(patterns) == n:
        return []
    terms = list(dict.fromkeys(_unscoped(p) for p in rows))
    shown = ", ".join(str(h) for h in patterns[:10])
    more = f" and {len(patterns) - 10} more" if len(patterns) > 10 else ""
    k = len(terms)
    return [Diagnostic(
        level="info", code="PHASE_HELD_IN_PATTERNS",
        where=rows, value=float(len(patterns)),
        message=(f"No phase was seen in {len(patterns)} of {n} patterns "
                 f"({'pattern' if len(patterns) == 1 else 'patterns'} "
                 f"{shown}{more}), so stage {stage_results[-1].name!r} held "
                 f"{'its' if len(patterns) == 1 else 'their'} own instrument "
                 f"parameter{'' if k == 1 else 's'} reaching a pattern only "
                 f"through phase peaks: {', '.join(terms)}.  "
                 f"{'It keeps the value' if k == 1 else 'They keep the values'} "
                 "the stage started from and carr"
                 f"{'ies' if k == 1 else 'y'} no esd there."))]


def _parametric_form_tests(models, mtable, at_bounds, weights,
                           unseen: dict[str, frozenset[int]]
                           ) -> tuple[list[ParametricFormTest] | None,
                                      ParametricFormReading | None]:
    """Each declaration's lack-of-fit test at the answer, and the joint
    reading of every tested declaration at once (WP-1325).

    ``(None, None)`` when nothing was declared.  One Jacobian at the answer, blocked
    whatever layout the solve took, and :func:`~rietx.params.parametric.form_tests`
    reads it.  A pattern is left out of a declaration's alternative where
    ``unseen`` names it (:func:`_parametric_unseen`), the predicate the
    stage's support hold uses, so the alternative is the untied fit's.  The
    columns ``at_bounds`` names stay on their bounds on both sides.

    An ``expression`` equation is tested too (WP-1964), its target's column
    recovered through its gradient.  That holds only where each variable
    moves nothing but the rows an expression writes, so a pattern where one
    reaches further (a caller's tie onto ``vars.X``) is left out of every
    expression's alternative: read off each table's ``entry_reach``, the
    claim checked where it is used.
    """
    if not (mtable.parametric or mtable.expressions):
        return None, None
    residual, jacobian, n_data = _multi_closures(models, mtable, weights=weights,
                                                 layout="blocked")
    # at the answer: ``mtable.x0()`` is the cache the last stage started from
    # (``_joint_theta``).  A Pawley block is free on both sides of the test,
    # so its columns and names ride after the table's (WP-2104)
    x = np.concatenate([_joint_theta(mtable), *[m.pawley_x0() for m in models
                                                if m.pawley is not None]])
    index = {p: i for i, p in enumerate(mtable.free_paths)}
    hold = sorted({index[p] for f in at_bounds for p in f.paths if p in index})
    variables = {p for r in mtable.expressions for p in r.paths}
    # each variable's value at the answer, by its joint row: a per-pattern one
    # has a row per pattern (WP-1964)
    values = {mtable._canonical(h, p): float(
        mtable.tables[h].entries[mtable.tables[h]._paths[p]].value)
        for r in mtable.expressions for h in r.patterns for p in r.paths}
    usable = []
    for h, table in enumerate(mtable.tables):
        targets = {r.target for r in mtable.expressions if h in r.patterns}
        path_of = {i: p for p, i in table._paths.items()}
        written = set(variables)
        for _ins, outs in table._derived_idx:
            rows = {path_of[int(i)] for i in outs}
            if rows & targets:
                written |= rows
        reach = table.entry_reach()
        usable.append(all(set(reach.get(p, ())) <= written for p in variables))
    return form_tests(mtable.parametric, jacobian(x), residual(x), n_data,
                      mtable.free_paths + _joint_aux_paths(models), unseen, hold,
                      expressions=mtable.expressions,
                      values=values, usable=usable, scope=mtable._canonical)


def _parametric_not_freed_diagnostics(mtable, coefficients, stage_results
                                      ) -> list[Diagnostic]:
    """``VARIABLE_NOT_FREED`` — an equation with a coefficient no stage freed
    (WP-2101, ruled by the maintainer 2026-11-19).

    A coefficient refines only where a stage frees it: a polynomial's with its
    target, a formula's variable with its target unless it was declared
    ``vary=False``, either by a glob naming its ``vars.`` row
    (``MultiParameterTable.set_vary``).  So a plan that never reaches the
    target ends the fit with the coefficient at its start.  Before this the only trace was
    ``ParametricCoefficient.vary`` False and no row in
    ``RefinementResult.parameters``, and a held formula variable surfaced as a
    ``PARAMETRIC_FORM_REJECTED`` blaming the formula.  One warning per
    equation with any such coefficient: ``where`` names them, ``value``
    counts them.  "Freed" is every stage's ``freed`` and ``held`` together, so
    a coefficient the support hold took back is ``PARAMETRIC_TARGET_UNSEEN``'s
    and is not named twice.  A report of the fact, with no action taken
    (DESIGN.md Rule 4).  A coefficient the caller holds
    (:meth:`JointRefinement.hold`, WP-2103) or set ``vary=False`` is left out,
    read off the tables through ``MultiParameterTable.held_by``: either says
    the start is meant, as in the single fit (WP-2341).  Counts in the message are then over
    the coefficients the caller does not hold.
    """
    if not coefficients:
        return []
    ever = {p for sr in stage_results for p in (*sr.freed, *sr.held)}
    out: list[Diagnostic] = []
    for r in (*mtable.parametric, *mtable.expressions):
        rows = [c for c in coefficients if c.equation == r.name]
        unfreed = [c for c in rows if c.path not in ever]
        held = [c for c in unfreed if mtable.held_by(c.path) == "caller"]
        idle = [c for c in unfreed if c not in held]
        if not idle:
            continue
        names = ", ".join(c.path for c in idle[:-1])
        names = f"{names} and {idle[-1].path}" if names else idle[-1].path
        starts = ", ".join(f"{c.value:.6g}" for c in idle)
        left = len(rows) - len(held)
        of = (f"of its {len(rows)} coefficients" if not held else
              f"of the {left} coefficients the caller does not hold")
        if len(idle) == len(rows):
            what = (f"no stage freed its coefficient{'s' if len(idle) > 1 else ''} "
                    f"{names}. {'They' if len(idle) > 1 else 'It'} kept the starting "
                    f"value{'s' if len(idle) > 1 else ''} ({starts}), so the "
                    "equation is the one declared and the data did not measure it.")
        elif len(idle) == left:
            what = (f"no stage freed {names}, and the caller holds the "
                    f"other{'s' if len(held) > 1 else ''}. "
                    f"{'They' if len(idle) > 1 else 'It'} kept the starting "
                    f"value{'s' if len(idle) > 1 else ''} ({starts}), so the "
                    "equation is the one declared and the data did not measure it.")
        else:
            what = (f"no stage freed {names}, {len(idle)} {of}. "
                    f"{'They' if len(idle) > 1 else 'It'} kept the "
                    f"starting value{'s' if len(idle) > 1 else ''} ({starts}), and the "
                    "others were fitted with "
                    f"{'them' if len(idle) > 1 else 'it'} held there.")
        if r.equation.basis == "expression":
            how = (f"A stage whose turn_on names {r.target} frees the formula's "
                   f"variables, and so does one naming {idle[0].path}.")
        else:
            how = f"A stage whose turn_on names {r.target} frees the coefficients with it."
        out.append(Diagnostic(
            level="warning", code="VARIABLE_NOT_FREED",
            where=[c.path for c in idle], value=float(len(idle)),
            message=f"Parametric equation {r.name!r} sets {r.target}, and {what}",
            suggestion=how))
    return out


def _parametric_form_diagnostics(mtable, tests: list[ParametricFormTest] | None,
                                 joint: ParametricFormReading | None = None,
                                 stage_results: list[StageResult] | None = None
                                 ) -> list[Diagnostic]:
    """``PARAMETRIC_FORM_REJECTED`` — a declaration whose data refuses its
    form (WP-1325): one warning per rejected
    :class:`~rietx.schemas.parametric.ParametricFormTest`, ``where`` its
    coefficients, whose esds assume the form, and ``value`` the statistic of
    the verdict's reading.  One more, ``where`` every tested equation's
    coefficients, when the joint reading rejects and no equation's own verdict
    does: then the data refuses the forms together and cannot say which.  It
    names each equation whose freed reading had no direction, and what that
    equation's tied reading said, because its own verdict is ``None`` and this
    warning is the only one that carries it.  A
    rejection beside another says its verdict is provisional
    (``ParametricFormTest.provisional_on``), and each tells the reader to
    read the other equations again after the refit."""
    # an expression's rows by their joint names: a per-pattern variable has one
    # per pattern (WP-1964); a linear coefficient is always shared
    paths = {r.name: list(r.paths) for r in mtable.parametric}
    paths.update({r.name: mtable.variable_rows(r) for r in mtable.expressions})
    written = {r.name for r in mtable.expressions}
    # what any stage freed or the support hold took, ``VARIABLE_NOT_FREED``'s
    # reading; with no stages given, no coefficient is named as held
    ever = (None if stage_results is None else
            {p for sr in stage_results for p in (*sr.freed, *sr.held)})
    out: list[Diagnostic] = []
    for t in tests or []:
        if not t.rejected:
            continue
        # a coefficient no stage freed makes a right formula read as wrong:
        # name it before the rewrite (WP-2101, ruled 2026-11-19); one the caller
        # holds is left out, as VARIABLE_NOT_FREED leaves it: the hold says the
        # start is meant (WP-2350)
        idle = [] if ever is None else [
            p for p in paths[t.equation]
            if p not in ever and mtable.held_by(p) != "caller"]
        check = ""
        if idle:
            them = len(idle) > 1
            check = (f"No stage freed {', '.join(idle)}, so {'they' if them else 'it'} "
                     f"kept {'their' if them else 'its'} starting "
                     f"value{'s' if them else ''}. Free {'them' if them else 'it'} and "
                     "refit before changing the equation. ")
        r = t.others_freed if t.others_freed is not None else t.tied
        # the verdict is the freed reading wherever there is one; say what the
        # tied one read when it passed, since a reader comparing refits will
        # have run that one.  Tied, an equation may have had no direction to test
        # while freed it had one, so the tied statistic can be None
        how = ""
        if r is t.others_freed:
            how = " with the other equations' targets freed"
            if t.tied.statistic is None:
                how += " (with them tied it had no direction to test)"
            elif not t.tied.rejected:
                how += f" (with them tied it read {t.tied.statistic:.1f}, within the cut)"
        # every reading steps from one answer, which a rejected equation has moved
        also = ("" if not t.provisional_on else
                " The verdict is provisional: "
                + ", ".join(repr(n) for n in t.provisional_on)
                + " rejected too, and moved the answer this test steps from.")
        others = ("" if t.others_freed is None else
                  " The other equations' verdicts step from an answer this "
                  "equation has moved, so read them again after the refit.")
        out.append(Diagnostic(
            level="warning", code="PARAMETRIC_FORM_REJECTED",
            where=list(paths[t.equation]), value=r.statistic,
            message=(f"Parametric equation {t.equation!r} does not describe {t.target} across "
                     f"{t.n_patterns} of its {t.n_subset} patterns{how}: freeing "
                     f"the target in each would remove {r.statistic:.1f} times "
                     f"χ²_red of χ², past the {100 * FORM_TEST_LEVEL:g} % point "
                     f"{r.cut:.1f} of χ² for {r.dof} directions.{also}"),
            suggestion=(check
                        + ("Revise the expression and refit, or narrow the subset "
                         "to where it holds." if t.equation in written else
                         "Add the next term to the basis and refit, or narrow the "
                         "subset to where the form holds.")
                        + f" The chain's trajectory shows where it bends.{others}")))
    if joint is not None and joint.rejected and not out:
        # every equation tested at once had its own freed reading
        tested = [t for t in tests or [] if t.others_freed is not None]
        names = ", ".join(repr(t.equation) for t in tested)
        # an equation the others' targets already cover has no direction of its
        # own, so its verdict is None and only this warning carries it; say so,
        # with what its tied reading said, since that reading cannot tell its
        # misfit from theirs
        blind = [t for t in tested if t.others_freed.dof == 0]
        unseen = ""
        if blind:
            told = [f"{t.equation!r}" + ("" if t.tied is None or t.tied.statistic is None else
                                         f" (tied {t.tied.statistic:.1f} for "
                                         f"{t.tied.dof} directions, "
                                         f"{'past' if t.tied.rejected else 'within'} "
                                         f"the cut {t.tied.cut:.1f})")
                    for t in blind]
            unseen = (f" {', '.join(told)} add{'s' if len(blind) == 1 else ''} no "
                      "direction beside the other equations' targets, so no reading of "
                      f"{'its' if len(blind) == 1 else 'their'} own can test "
                      f"{'it' if len(blind) == 1 else 'them'}. The data cannot "
                      "separate that misfit from the others'.")
        out.append(Diagnostic(
            level="warning", code="PARAMETRIC_FORM_REJECTED",
            where=list(dict.fromkeys(p for t in tested for p in paths[t.equation])),
            value=joint.statistic,
            message=(f"Parametric equations {names} together do not describe their "
                     "targets: freeing every target in each pattern would remove "
                     f"{joint.statistic:.1f} times χ²_red of χ², past the "
                     f"{100 * FORM_TEST_LEVEL:g} % point {joint.cut:.1f} of χ² for "
                     f"{joint.dof} directions. No equation's own reading rejects it, so "
                     f"the data does not say which form is wrong.{unseen}"),
            suggestion=("Add the next term to one equation at a time and refit, "
                        "and compare each equation with the chain's "
                        "trajectory.")))
    return out


def _unreached_pattern_diagnostics(stage_results: list[StageResult],
                                     labels: list[str]) -> list[Diagnostic]:
    """``STAGE_FREED_NOTHING`` — a pattern a stage's globs passed over.

    Issue #265's comment: on a joint fit, a plan written with
    ``instrument.profile.*`` freed four rows on the one constant-wavelength
    pattern and none on any bank, and the joint result said ``converged``
    at Rwp 0.115 where globs naming the banks' own rows gave 0.066. Nothing a
    single-pattern fit reports could have said it, because each bank's miss
    is only a miss *beside* the pattern the same glob did reach.

    ``info``, and read off ``StageResult.unreached_patterns``, which already
    excludes the deliberate cases (a scoped glob, a declined row) and the
    healthy one (a glob matching nowhere).  What remains can still be true and
    intended — a hump declared on one pattern is reached on one side only —
    so this states what the stage did and leaves the verdict to the caller.

    One diagnostic per **pattern**, naming every stage that passed it over
    and the globs that reached elsewhere, for :func:`_hold_diagnostics`'
    reason: a cumulative plan says the same thing stage after stage. ``where``
    is those globs, the thing a caller edits; ``value`` is the pattern's
    index.
    """
    by_hist: dict[int, dict[str, list[str]]] = {}
    for sr in stage_results:
        for h, globs in (sr.unreached_patterns or {}).items():
            by_hist.setdefault(h, {})[sr.name] = list(globs)
    out: list[Diagnostic] = []
    for h in sorted(by_hist):
        stages = by_hist[h]
        where = list(dict.fromkeys(g for globs in stages.values() for g in globs))
        label = labels[h] if h < len(labels) else f"pattern{h}"
        names = ", ".join(repr(s) for s in stages)
        out.append(Diagnostic(
            level="info", code="STAGE_FREED_NOTHING",
            where=where, value=float(h),
            message=(f"Stage{'' if len(stages) == 1 else 's'} {names} freed "
                     f"nothing in pattern {h} ({label}): "
                     f"{', '.join(where)} matched rows of another pattern "
                     "and none of this one."),
            suggestion=("List this pattern's own parameters with "
                        f"[r.path for r in ref.parameters() if r.path.startswith('pattern.{h}.')] "
                        "and add a glob that reaches them. Scope the stage "
                        "(pattern.<k>.…) if one pattern was the intent."),
        ))
    return out


def _row_name(mtable, h: int, table, path: str) -> str:
    """``path`` in pattern ``h`` as the joint result spells it: an entry by
    :meth:`~rietx.params.multi.MultiParameterTable.row_path`, anything else
    (a site, ``phases.0.atoms.O2``) by its own path's sharing."""
    i = table._paths.get(path)
    return (mtable._canonical(h, path) if i is None
            else mtable.row_path(h, table.entries[i]))


def _caller_constraints(mtable, h: int) -> set[str]:
    """Pattern ``h``'s bare paths a caller's constraint sets: a parametric
    equation's target (WP-1325) or a tie's (WP-2103).  The plan reads spare
    them as a single fit spares ``Refinement._ties``, since a stage naming
    one frees what it follows (``MultiParameterTable._parametric_reached``)."""
    ties = {mtable._unscope(h, t) for t in mtable.user_ties}
    return mtable.parametric_targets(h) | (ties - {None})


def _joint_fixed_literals(stages, mtable) -> list[Diagnostic]:
    """``STAGE_PATH_NOT_FREE`` for a joint plan (#803, WP-1341).

    ``refine._fixed_literal_diagnostics`` asked of each pattern's table,
    with the joint fit's second name for each row, the one
    :meth:`~rietx.params.multi.MultiParameterTable.row_path` gives and
    ``JointRefinement.parameters()`` prints.  A literal then matches
    a row by either of the names ``set_vary`` reads, and a tied row whose
    sources are per pattern by its scoped name too (WP-2028), so a path
    copied from the listing is answered here rather than in silence.  That is also the "matched" of
    :meth:`~rietx.params.multi.MultiParameterTable.unreached_patterns`, so
    on any one pattern a literal gets this finding (it matched a fixed row)
    or ``STAGE_FREED_NOTHING`` (it matched none), never both.

    A shared row is one column, so a shared path fixed in every table is one
    finding, keyed by its ``where``.  The message says which patterns' tables
    hold it.  A caller's constraint is a tie (WP-2103) or a parametric
    equation's target (WP-1325), spared as a single fit spares a user tie,
    since a stage naming it frees its coefficients.
    """
    found: dict[str, tuple[Diagnostic, list[int]]] = {}
    for h, table in enumerate(mtable.tables):
        for d in _fixed_literal_diagnostics(
                stages, table, _caller_constraints(mtable, h),
                canonical=lambda p, h=h, t=table: _row_name(mtable, h, t, p)):
            key = d.where[0]
            if key in found:
                found[key][1].append(h)
            else:
                found[key] = (d, [h])
    out = []
    for d, hs in found.values():
        n = mtable.n_patterns
        scope = ("every pattern" if n > 1 and len(hs) == n else
                 f"pattern{'' if len(hs) == 1 else 's'} "
                 f"{', '.join(str(h) for h in hs)}")
        out.append(d.model_copy(
            update={"message": f"{d.message.rstrip('.')} in {scope}."}))
    return out


def _joint_site_globs(stages, mtable) -> list[Diagnostic]:
    """``STAGE_PATH_NOT_FREE`` for a joint plan's glob naming one site (WP-2028).

    ``refine._site_glob_diagnostics`` asked of each pattern's table, with the
    names :func:`_joint_fixed_literals` passes, so a glob matches a row as
    :meth:`~rietx.params.multi.MultiParameterTable.set_vary` would match it.
    Each table is handed only the globs that address its pattern: a bare one,
    or a ``pattern.<seg>.`` one whose ``<seg>`` admits the index.  A glob that
    matched nothing on a pattern while matching a row of another is
    ``STAGE_FREED_NOTHING``'s (``unreached_patterns``), so it is left out
    here: one finding per glob and pattern, never both.

    One glob is one finding, keyed by its ``where``, the message saying which
    patterns, as :func:`_joint_fixed_literals` says it.  The text is the first
    pattern's: the patterns share one structure unless a sharing map splits it.
    """
    n = mtable.n_patterns

    def addresses(glob: str, h: int) -> bool:
        if not glob.startswith("pattern.") or glob.count(".") < 2:
            return True
        return fnmatch.fnmatchcase(str(h), glob.split(".", 2)[1])

    unreached = [mtable.unreached_patterns(stage.turn_on) for stage in stages]
    found: dict[str, tuple[Diagnostic, list[int]]] = {}
    for h, table in enumerate(mtable.tables):
        own = [dataclasses.replace(stage, turn_on=[
                   g for g in stage.turn_on
                   if addresses(g, h) and g not in missed.get(h, [])])
               for stage, missed in zip(stages, unreached, strict=True)]
        for d in _site_glob_diagnostics(
                own, table, _caller_constraints(mtable, h),
                canonical=lambda p, h=h, t=table: _row_name(mtable, h, t, p)):
            key = d.where[0]
            if key in found:
                found[key][1].append(h)
            else:
                found[key] = (d, [h])
    out = []
    for d, hs in found.values():
        scope = ("every pattern" if n > 1 and len(hs) == n else
                 f"pattern{'' if len(hs) == 1 else 's'} "
                 f"{', '.join(str(h) for h in hs)}")
        head, dot, why = d.message.partition(", so nothing was freed for it.")
        out.append(d.model_copy(update={
            "message": f"{head}, so nothing was freed for it in {scope}.{why}"
            if dot else f"{d.message.rstrip('.')} in {scope}."}))
    return out


def _joint_origin_findings(stage_results, mtable, origins=()) -> list[Diagnostic]:
    """``ORIGIN_FIXED_ON_POLAR_AXIS``/``ORIGIN_NOT_FIXED`` for a joint fit (WP-1912).

    ``refine._origin_diagnostics`` asked of each pattern's table, with each
    stage's ``freed`` and ``blocked_by_hold`` cut to the names that pattern
    owns (bare shared rows and its own ``pattern.<h>.`` ones, unscoped), so the
    reach test reads that table's C.  A shared coordinate is one finding,
    keyed by code and ``where``, as :func:`_joint_fixed_literals` keys a shared
    row; a sharing map that makes coordinates per pattern gets one per
    pattern, its origin being that pattern's.

    ``origins`` is ``(stage name, each pattern's model.origin)`` per solve
    (``JointRefinement._attach_joint_origin``), a stage that re-solved after
    a release listing both.  A centroid phase's rows ride on
    one pattern, the one that carried them, so that pattern's table words
    the finding, with the weights read off every pattern's data.
    """
    found: dict[tuple[str, tuple[str, ...]], Diagnostic] = {}
    for h, table in enumerate(mtable.tables):
        prefix = f"pattern.{h}."

        def own(paths, prefix=prefix):
            return [_unscoped(p) for p in paths
                    if p.startswith(prefix) or not p.startswith("pattern.")]

        view = [sr.model_copy(update={"freed": own(sr.freed),
                                      "blocked_by_hold": own(sr.blocked_by_hold)})
                for sr in stage_results]
        for d in _origin_diagnostics(
                table, view, canonical=lambda p, h=h: mtable._canonical(h, p),
                origins=[(name, per[h]) for name, per in origins]):
            found.setdefault((d.code, tuple(d.where)), d)
    return list(found.values())


def refine_joint(data: list[PatternData], structure: Structure | list[Structure],
                 instruments: list[Instrument], *,
                 plan: RefinementPlan | PlanSpec | str | None = None,
                 mode: str = "rietveld",
                 declare: Declaration | None = None,
                 coordinates: CoordinateTable | None = None,
                 variables: dict[str, Parameter] | None = None,
                 two_theta_limits=None, tof_limits=None, d_limits=None,
                 weights: list[float] | None = None,
                 backend: str = "numpy", solver: str = DEFAULT_SOLVER,
                 events=None, cancel=None, telemetry=None,
                 label: str | None = None, progress=None,
                 staged: bool | None = None, **retired) -> RefinementResult:
    """One-shot joint refinement of ``structure`` against several ``data``/
    ``instruments`` pairs.  Functional wrapper over
    :class:`JointRefinement`; ``structure`` (one, or one per
    pattern), ``declare`` (WP-2300) and ``coordinates`` are its constructor's
    (WP-1325), as is ``variables``, the named quantities a
    ``basis="expression"`` equation refines (WP-1964), and ``mode``,
    ``events``, ``cancel``, ``telemetry``, ``label`` and ``progress`` its
    ``fit``'s.

    Parameters
    ----------
    data
        The patterns, one for each entry of ``instruments`` and in the same order.
    structure
        The phases, which every pattern shares. A list gives each pattern its own
        starting values for the same phases and atoms. The objects passed in never
        change.
    instruments
        One instrument for each pattern. The objects passed in never change.
    plan
        ``None`` refines the rows set ``True`` on the models (``Parameter.vary``), in
        stages, and is refused while that leaves a choice open, such as nothing set or
        an undecided background. A preset from the [plan presets](plans.md), a
        ``RefinementPlan`` or its ``PlanSpec`` names the stages instead.
    mode
        ``"rietveld"`` refines the structure. ``"pawley"`` gives each pattern its own
        reflection intensities, and is refused when the patterns share no other
        parameter. ``"lebail"`` is refused.
    declare
        A ``Declaration`` of which parameters each pattern refines on its own, which
        they share, which are held and which an equation computes. ``None`` gives each
        pattern its own instrument, phase scales and preferred orientation, and shares
        the rest ([Shared parameters](joint.md#shared-parameters)).
    coordinates
        The ``CoordinateTable`` of each pattern's temperature, pressure or other
        coordinate, which the equations in ``declare`` read. ``None`` gives none, and an
        equation that needs one is then refused.
    variables
        Named quantities an equation or a restraint reads, as ``{name: Parameter}``,
        each refined as one value for every pattern under the path ``vars.<name>``. One
        that nothing names is refused. ``None`` declares none.
    two_theta_limits
        ``(low, high)`` in degrees 2θ for every pattern, or a list with one entry per
        pattern, ``None`` for one it does not set. Refused on a time-of-flight bank.
    tof_limits
        The same in µs, for time-of-flight banks.
    d_limits
        The same in Å, for scans and banks: one pair serves patterns on both axes.
    weights
        One positive number for each pattern, which multiplies its χ² in the sum that is
        minimised. ``None`` is 1 for each, and is refused where one of several patterns
        is a time-of-flight bank without measured esds.
    backend
        What computes the derivatives, as for :class:`Refinement`.
    solver
        The driver, ``"lm"`` or ``"trf"``, as for :class:`Refinement`.
    events
        Per-iteration events of the one joint solve: a path (appended as JSON lines), a
        callable given each event as a dict, or an ``EventStream``. ``None`` sends none;
        the run still records itself (``telemetry``).
    cancel
        A ``CancelToken`` another thread can set: the stage in flight is abandoned and
        ``RefinementCancelled`` is raised. ``None``: no token.
    telemetry
        Where the run's one directory is created, for ``rietx watch``. ``False`` records
        nothing. ``None`` is the directory ``RIETX_RUNS_DIR`` or ``rietx.runs.set_root``
        names, else ``.rietx/runs`` in the working directory.
    label
        What the run is called in ``rietx watch``. ``None`` names it after the working
        directory. It changes no number the fit produces.
    progress
        A text stream or a path that gets one line per stage boundary. ``None`` writes
        none.
    staged
        ``False`` frees everything the fit refines at once, and is refused for a
        plan with a ``turn_off`` stage. ``None``, the default, and ``True`` both
        free it in stages.
    **retired
        Takes no setting. It catches ``sharing=`` and ``parametric=``, which raise
        ``TypeError`` naming ``declare=``, and any other unknown keyword, which raises
        too.
    """
    refuse_retired("refine_joint()", retired, _RETIRED_KEYWORDS)
    check_mode(mode)
    ref = JointRefinement(structure, instruments, declare=declare,
                          coordinates=coordinates, variables=variables,
                          backend=backend, solver=solver)
    return ref.fit(data, mode=mode, plan=plan, two_theta_limits=two_theta_limits,
                   tof_limits=tof_limits, d_limits=d_limits, weights=weights,
                   events=events, cancel=cancel, telemetry=telemetry, label=label,
                   progress=progress, staged=staged)
