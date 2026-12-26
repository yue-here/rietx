"""WP-2017, 2026-12-26: every tier-3 row of the audit table, sorted for the second pass.

The names come from the live table (``rietx._audit.ROWS``); the group of each is written here by
hand, from its evidence line and the sweeps of this date.  A row this file does not place stops
the script.  ``pass_20261226_rows.py`` writes ``pass_20261226_rows.md``.

    .venv/bin/python docs/wp/2017-batch/pass_20261226_rows.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE)]

GROUPS = {
    "families": ("still true", "measured on three or more unrelated families, on code that has "
                 "not changed since"),
    "few": ("still true", "measured, on fewer than three families; the tree holds no third"),
    "reason": ("still true", "arithmetic, a file format, a stated practice or a ruling: no "
               "dataset family can bear on it"),
    "record": ("still true", "the record, code or hint of another row, and measured with it"),
    "redone": ("redone", "the code it was measured on had changed; measured again today"),
    "now": ("never measured", "no value beside the shipped one had been tried; measured today"),
    "open": ("never measured", "no value beside the shipped one has been tried on real data"),
    "off": ("off by default", "reached only where a caller asks for it, or declares the model it "
            "belongs to; no pass needed"),
    "mike": ("Mike's", "indexing, magnetic, time of flight or distortion modes"),
}

MIKE = re.compile(
    r"magnetic|indexing|_tof|TOF|tof_|MOMENT|K_SEARCH|K_VECTOR|INDEX_|BANK_(MISFIT|SIGMA)|"
    r"representation|SOLVE_|PARENT_STRAIN|distortion|DISTORTION|magcif|MAGNETIC|COSITED|"
    r"SETTLE_RUNS|moment|FLAT_ROTATION|CONTAMINATION|contamination|STATIONARY_ANGLE|"
    r"lorentz_window_tol|LORENTZ_WINDOW_TOL|SeriesEntry\.floored|LOW_ANGLE_ASYMMETRY|"
    r"EXTINCTION_SCREEN|PEAK_POSITION_PRECISION")

PLACED = {
    "families": """
        background.auto.AIR_SCATTER_TRIGGER background.auto.HUMP_TRIGGER
        background.diagnostics.DEAD_LEVEL_WINDOW_DEG background.diagnostics.DEAD_WEIGHT_RATIO_MIN
        background.diagnostics.DEAD_LEVEL_FRACTION
        background.diagnostics.SAMPLING_HEIGHT_FRACTION
        background.diagnostics.SAMPLING_PROMINENCE_SIGMA
        crystallography.symmetry.DUPLICATE_COORD_TOL io.formats.hdf5.SUB_POISSON_RATIO
        io.formats.dif._MIN_ROWS io.formats.pdcif.NET_BACKGROUND_MIN_SIGMA
        io.formats.pdcif.WEIGHT_ESD_MIN_SLOPE
        model.forward.HKL_INTENSITY_START_FLOOR model.forward.PAWLEY_OFF_DATA_SCALE_FLOOR
        model.forward.PAWLEY_OVERLAP_FWHM_FRAC model.forward.PAWLEY_OFF_DATA_LAMBDA
        model.forward.LEBAIL_MISFIT_STREAK
        optimize.identifiability.EXCHANGE_MIN_LOADING optimize.identifiability.SOFT_MODE_MIN_LOADING
        refine.LOW_ANGLE_EDGE_FWHM report.NOMINAL_AXIAL_APERTURE report.layer0.LAYER0_PEAK_SIGMA
        report.layer2._BACKGROUND_TEST_ALPHA report.residual_structure.EDGE_WIDTHS_DEG
        report.residual_structure.REPLICA_COUNT_LEVEL
        report.residual_structure.REPLICA_LINE_FLOOR_SIGMA
        report.schemas.LEBAIL_GAP_TOL report.schemas.TEXTURE_MIN_STRENGTH
        report.strain._GAIN_TOL report.strain._GAIN_SHARE report.strain._MAX_STEPS
        report.strain._QUOTABLE_WEIGHT_FRAC report.texture._R_GRID_LIMIT
        schemas.suggest.SUGGEST_ABSORPTION_MAX schemas.suggest.SUGGEST_MIN_GAIN
        schemas.instrument.ProfileTCHZ:x schemas.instrument.ProfileTCHZ:y
        schemas.plan.StageSpec:lebail_tol schemas.interval.PARAMETER_INTERVAL_BRACKET_GROWTH
        schemas.plan.PHASE_SUPPORT_SIGMA schemas.plan.PlanSpec:closing_window_tol
        strategy.staged.BOUND_HIT_COS_MIN strategy.staged.BOUND_HIT_ESD_FRAC
        optimize.statistics.FD_COLUMN_ERROR""",
    "few": """
        background.diagnostics.COVERAGE_INFLATION_THRESHOLD
        background.diagnostics.COVERAGE_SMOOTH_DEG
        background.diagnostics.GHOST_MIN_PARENTS
        io.formats.hdf5.MAX_Q_PER_ANGSTROM io.formats.hdf5.MIN_Q_SPAN_PER_ANGSTROM
        io.formats.hdf5.MIN_TWO_THETA_SPAN_DEG
        report.fit_range.CUT_WINDOW_DEG report.fit_range.STRADDLE_FWHM
        report.residual_structure.NULL_LEVEL report.residual_structure.ON_PEAK_NET_SIGMA
        report.residual_structure.REPLICA_DELTA_FWHM report.residual_structure.REPLICA_WINDOW_FWHM
        report.residual_structure.SCAN_MAX_RUN_FRACTION report.residual_structure.SCAN_SCALES_DEG
        report.schemas.STRAIN_WIDTH_SIGMA
        schemas.instrument.ProfileTCHZ:u schemas.instrument.ProfileTCHZ:v
        schemas.instrument.ProfileTCHZ:w
        schemas.results.Statistics.esd_inflation
        schemas.sequential.SeriesEntry.seeded_from schemas.sequential.SeriesEntry.rung
        schemas.sequential.SeriesEntry.reseeded schemas.sequential.SeriesEntry.carried
        schemas.sequential.SeriesEntry.held_values schemas.sequential.SeriesEntry.rungs_tried
        schemas.sequential.SeriesEntry.rungs_raised
        sequential.refine_sequential:carry sequential.refine_sequential:carry_hkl_intensities
        sequential.SequentialRefinement.fit:reseed
        schemas.structure.RIGID_BODY_OVERLAP_FACTOR
        report.schemas.StrainAnalysis.instrument_y_included""",
    "reason": """
        FULLPROF_RHOMBOHEDRAL_AXES_ASSUMED GEOMETRY_UNSTATED GSAS_BANK_COMMENTED
        GSAS_EXP_REFINE_FLAG_MERGED PATTERN_ROWS_DROPPED PATTERN_TOTAL_SCATTERING
        RECIPE_BACKGROUND_PEAK_DEGENERATE RECIPE_ENGINE_DEFAULT_DECLINED RECIPE_PLAN_STAGED
        SPACE_GROUP_SETTING_ASSUMED TOPAS_PHASE_TERM_READ HIGH_CORRELATION
        background.diagnostics._ANODE_MATCH_TOL
        crystallography.cif.CIF_ANGLE_CORRECT_MAX_DEG
        crystallography.cif.CIF_STATED_MULTIPLICITY_SNAP_TOL
        crystallography.cif.DUPLICATE_U_TOLERANCE crystallography.symmetry.D_RANGE_SLACK
        crystallography.symmetry.MAX_HKL_GRID_POINTS
        crystallography.symmetry.SYMMETRY_ANGLE_TOL_DEG gui.imports.MAX_UPLOAD_BYTES
        io.formats.hdf5.SUB_POISSON_MIN_POINTS io.formats.peaklist._MIN_ROWS
        io.projects.fullprof._OCCUPANCY_REFUSED_FROM model.geometry.BOND_SLACK_ANG
        schemas.instrument.BRAGG_BRENTANO_RADIUS_MM
        schemas.instrument.DEBYE_SCHERRER_POLARIZATION
        schemas.instrument.PACKING_FRACTION schemas.instrument.Source:polarization
        schemas.results.RefinementResult.instrument_at_defaults
        schemas.results.StageResult.width_twins_held
        schemas.plan.StageSpec:window_slack_deg
        sequential.SequentialRefinement.fit:on_error""",
    "record": """
        CELL_RUNAWAY CELL_RUNAWAY.suggestion schemas.results.StageResult.cell_reset
        PATTERN_NET_HAS_BACKGROUND PATTERN_WEIGHT_SCALES_AS_ESD PHASE_UNCONSTRAINED
        SEQUENTIAL_RESEED SEQUENTIAL_UNRECOVERED STAGE_WINDOWS_STALE
        STAGE_WINDOWS_STALE.suggestion WARM_REFIT_REJECTED
        schemas.results.StageResult.termination schemas.results.StageResult.held
        schemas.results.StageResult.released schemas.results.StageResult.collapsed
        schemas.results.StageResult.seeded schemas.results.StageResult.ftol
        schemas.results.StageResult.window_refit_loss
        schemas.results.StageResult.pawley_regrouped
        schemas.results.RefinementResult.microstructure
        schemas.plan.PlanSpec:phase_support_sigma
        refine.Refinement.run_stage:phase_support_sigma""",
    "redone": """
        model.forward.AXIAL_SIZING_FLOOR model.forward.AXIAL_SL_START
        model.forward.AXIAL_HL_START model.forward.AXIAL_NODE_STEP
        model.forward.REFLECTION_MARGIN_DEG model.forward.WINDOW_AREA_TOL
        model.forward.WINDOW_MIN_DEG model.forward.WINDOW_MOVE_FWHM
        model.profiles.caglioti._MIN_GAMMA_G2 model.profiles.fcj.MAX_NODES
        model.profiles.fcj.MIN_NODES model.profiles.fcj.NODES_PER_FWHM
        model.profiles.fcj.SKIP_EXTENT_FWHM_RATIO
        optimize.bccg._CAUCHY_ARMIJO optimize.bccg._PCG_BUDGET_PER_VARIABLE
        optimize.bccg._PCG_TOL optimize.least_squares.FD_STEP
        optimize.least_squares.PAWLEY_SPARSE_DENSITY optimize.lm.BVLS_MAX_COLUMNS
        optimize.lm.FTOL optimize.lm._CONVERGED_RUNS optimize.lm.SLOW_DESCENT_ESD
        optimize.lm._CURVATURE_GATE optimize.lm._LAMBDA_FAIL_FACTOR
        optimize.lm._LAMBDA_FAIL_FLOOR optimize.lm._M_HI optimize.lm._M_LO
        optimize.lm._Q_TRIGGER optimize.lm._Q_WINDOW
        params.vector.FLOOR_SEED_DEG params.vector.FLOOR_SEED_UM2
        schemas.plan.INTERMEDIATE_FTOL schemas.plan.PlanSpec:intermediate_ftol
        schemas.plan.StageSpec:ftol schemas.structure.BISO_SEED
        schemas.instrument.TCHZ_CEILING_DEG""",
    "now": """
        background.auto._KNOT_STEP_HUMPY_DEG background.auto._KNOT_STEP_SMOOTH_DEG
        background.diagnostics.AIR_GAIN_CHEBYSHEV_TERMS background.diagnostics.ENVELOPE_QUANTILE
        background.diagnostics.ENVELOPE_WINDOW_DEG background.diagnostics.GHOST_ESD_MAX_DEG
        background.diagnostics.GHOST_MATCH_K background.diagnostics.GHOST_N_PARENTS
        background.diagnostics.GHOST_RATIO_RANGE background.diagnostics.GHOST_RATIO_TOL
        background.diagnostics.GHOST_TOL_DEG background.auto.auto_background:kind
        optimize.lm._SLOW_DESCENT_HORIZON optimize.lm._SLOW_DESCENT_WINDOW
        optimize.lm._POLISH_FEASIBLE optimize.lm._POLISH_STATIONARY
        optimize.least_squares.TIED_BOUND_MARGIN
        params.vector.CELL_SAFETY_ANGLE_DEG params.vector.CELL_SAFETY_FRACTION
        params.vector.CELL_SAFETY_PAD_A
        report.schemas.MATURITY_MAX_RWP report.schemas.MATURITY_MIN_EXPLAINED_FRACTION
        report.schemas.MATURITY_MIN_MISFIT_SHARE report.schemas.MAX_GRAM_CONDITION
        report.schemas.MIN_COEF_SIGNIFICANCE report.schemas.MIN_REGION_CHI2_RED
        report.schemas.MIN_REGION_R2 report.schemas.SEPARABILITY_MIN_SS_RATIO
        report.schemas.VALIDITY_RADIUS_FWHM schemas.instrument.PSPLINE_LAMBDA_SMOOTH""",
    "open": """
        background.select.ARPLS_DW_FLOOR strategy.staged.RESOLUTION_LORENTZIAN_MAJORITY""",
    "off": """
        background.auto.AUTO_BACKGROUND_SEED_PERCENTILE background.select.CHEBYSHEV_MAX_ORDER
        background.select.DW_STOP background.select.PEAK_MASK_BASELINE_LAMBDA
        background.select.PEAK_MASK_SIGMA
        crystallography.site_classes.MAX_SITE_ASSIGNMENTS
        optimize.bccg._CONVERGED_FRACTION optimize.bccg._CONVERGED_RUNS
        optimize.bccg._SMALL_FACTOR optimize.bccg._SMALL_RUNS
        optimize.least_squares.XTOL optimize.least_squares._STRAIN_TANGENT_FLOOR
        optimize.least_squares._FACE_TEST_MOVE optimize.least_squares._FACE_ABSENT_SHARE
        optimize.lm.INTERIOR_FRACTION refine.BACKGROUND_POINT_WINDOW refine.BACKGROUND_POINT_Z
        refine.LEBAIL_CONVERGED_REL schemas.fraction.FRACTION_PROFILE_FWHM_MAX_SPAN
        schemas.fraction.FRACTION_PROFILE_FWHM_MIN schemas.fraction.FRACTION_PROFILE_N_FWHM
        schemas.fraction.FRACTION_PROFILE_STOP_ESD schemas.instrument.EXTRA_PEAK_FWHM_MIN
        schemas.instrument.HARMONIC_WEIGHT_SEED schemas.instrument.HUMP_FWHM_MIN
        schemas.results.StageResult.strain_start_moved sequential.FIRST_RUNG_SAMPLES
        solve.chemistry.OCCUPANCY_MAX_DENOMINATOR solve.fourier.GRID_SAMPLES_PER_D_MIN
        solve.fourier.MERGE_GRID_SPACINGS strategy.staged.ROUGHNESS_SEED
        strategy.staged.STRAIN_SEED_PPM""",
}

#: what decides a row that is still open, or that a reader would expect elsewhere
NOTES = {
    "background.select.ARPLS_DW_FLOOR": "sets one printed number nothing in the package reads; "
    "whether to keep the number is the maintainer's",
    "strategy.staged.RESOLUTION_LORENTZIAN_MAJORITY": "a majority, by the word of McCusker et "
    "al. (1999); decides one warning and no number",
}


def place() -> dict[str, list]:
    from rietx import _audit

    where = {n: g for g, names in PLACED.items() for n in names.split()}
    assert len(where) == sum(len(names.split()) for names in PLACED.values())
    out: dict[str, list] = {g: [] for g in GROUPS}
    for row in _audit.ROWS:
        if row.tier != 3:
            continue
        short = row.name.removeprefix("rietx.")
        group = where.pop(short, None) or ("mike" if MIKE.search(short) else None)
        if group is None:
            raise SystemExit(f"not placed: {row.name}")
        out[group].append((row, short))
    if where:
        raise SystemExit(f"no such tier-3 row: {sorted(where)}")
    return out


def main() -> None:
    out = place()
    piles: dict[str, int] = {}
    for g, (pile, _) in GROUPS.items():
        piles[pile] = piles.get(pile, 0) + len(out[g])
    lines = ["# WP-2017, 2026-12-26: the tier-3 rows, sorted", "",
             "Written by `pass_20261226_rows.py`; the names are the live table's, the sorting is "
             "by hand.", "",
             f"{sum(piles.values())} rows: "
             + ", ".join(f"{n} {pile}" for pile, n in piles.items()) + ".", ""]
    for g, (pile, text) in GROUPS.items():
        lines += [f"## {pile[0].upper() + pile[1:]}: {text} ({len(out[g])})", ""]
        for row, short in sorted(out[g], key=lambda x: (x[0].kind, x[1])):
            note = NOTES.get(short)
            lines.append(f"- `{short}` ({row.kind})" + (f": {note}" if note else ""))
        lines.append("")
    (HERE / "pass_20261226_rows.md").write_bytes("\n".join(lines).encode())
    print(lines[4], {g: len(v) for g, v in out.items()})


if __name__ == "__main__":
    main()
