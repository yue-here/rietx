"""The public refinement API: :class:`Refinement` and :func:`refine`."""

from __future__ import annotations

import dataclasses
import fnmatch
import io
import math
import os
import re
import subprocess
import time
import tomllib
import warnings
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from functools import wraps
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Literal

import numpy as np

if TYPE_CHECKING:
    from .io.exporters import ReflectionRow
    from .optimize.step_covariance import StepCovariance
    from .report.body_misfit import ReleasedArm
    from .schemas.fraction import FractionProfile
    from .schemas.interval import ParameterInterval
    from .schemas.results import QuantitativePhaseAnalysis, Statistics
    from .schemas.suggest import SuggestionResult

from . import _writer, runs
from ._about import DIST_NAME
from ._nearmiss import check_choice, did_you_mean, refuse_retired
from .backend.api import backend_dtype_note
from .background.diagnostics import (
    STEPS_PER_FWHM_MIN,
    _dead_interval,
    dead_channels,
    sampling_steps_per_fwhm,
)
from .crystallography.magnetic.moments import (
    MOMENT_DIRECTION_SUPPORT,
)
from .crystallography.magnetic.moments import (
    MOMENT_DOF_PATH as _MOMENT_DOF,
)
from .crystallography.magnetic.scattering import check_group_is_structure_symmetry
from .crystallography.standards import standard_width_diagnostics, with_own_width
from .crystallography.structure_factor import (
    _multiplicity_kept_diagnostics,
    phase_orbit_split,
)
from .crystallography.symmetry import reflection_label, reflection_label_row
from .crystallography.twins import (
    NumberingMoves,
    carry_constraints,
    carry_restraints,
    carry_state_constraints,
    coordinate_snapshot,
    entry_moves,
    merge_site_twins,
    numbering_moves,
    renumber_entry,
    restraint_images_moved,
    restraint_images_moved_message,
    restraints_dropped_message,
    site_of,
)
from .help import help_key_for, undeclared_opt_in
from .history.events import _attach_progress, as_event_stream
from .history.store import fingerprint, refuse_existing_log
from .history.tree import RefinementTree
from .model.absorption import (
    CYLINDER_MU_R_MAX,
    equivalent_delta_biso,
    equivalent_delta_biso_from_transmission,
    mu_t_identifiable_fraction,
    transmission_intensity_fraction,
)
from .model.components import EXTRA_TICK_KEY
from .model.forward import (
    AXIAL_PATHS,
    PHASE_SUPPORT_SIGMA,
    WINDOW_AREA_TOL,
    CompiledModel,
    Mode,
    apertures_to_lift,
    axial_lift_start,
    axial_partner,
    axial_tie_fits,
    compile_model,
    orbit_split_of,
    pawley_layout_at,
    recorded_window_tol,
    rewindow,
    window_loss,
)
from .model.forward_tof import CompiledTOFModel, compile_tof_model
from .model.geometry import cell_volumes, fit_geometry_table
from .model.microstructure import floored_paths, microstructure_table
from .model.origin import (
    CompiledOrigin,
    OriginPhaseRows,
    check_origin_ties,
    compile_origin,
)
from .model.peak_equations import WIDTH_TARGETS
from .model.profiles.caglioti import (
    gaussian_fwhm,
    lorentzian_fwhm,
)
from .model.restraints import summarise_restraints
from .model.rows import layout as row_layout
from .optimize import lapack
from .optimize.cancel import RefinementCancelled
from .optimize.least_squares import (
    _SCALE_PATH,
    DEFAULT_SOLVER,
    SOLVERS,
    STATIONARY_ANGLE_STEP,
    _cancel_check,
    _jacobian_for,
    _longest_line_wavelength,
    _make_residual,
    covariance_estimates,
    floor_sets_esd,
    model_inequalities,
    rechart_outcome,
    run_least_squares,
    stationary_columns,
    strain_cone_outside,
)
from .optimize.qpa import (
    LINEAR_ATTENUATION_BY_SOURCE,
    compute_qpa,
    estimate_capillary_mu_r,
    estimate_flat_plate_mu_t,
    microabsorption_diagnostics,
    unmeasured_reason,
)
from .optimize.statistics import (
    COLUMN_SEPARATION_FLOOR,
    OBS_PER_PARAMETER_MIN,
    OBS_PER_PARAMETER_PREFERRED,
    berar_lelann_factor,
    compute_statistics,
    count_free_parameters,
    data_support,
    marginal_rows,
    residual_is_noise,
    structure_r_factors,
)
from .params.multi import _unscoped
from .params.vector import (
    _ROTATION_PATH,
    CELL_SAFETY_ANGLE_DEG,
    CELL_SAFETY_FRACTION,
    VAR_PREFIX,
    AffineTie,
    ParameterTable,
    _cell_parameter_name,
    _follows_not_held,
    _is_wavelength,
    _tie_text,
    cell_window,
    is_literal_path,
    is_variable_path,
    retired_spelling,
)
from .report.distortion import distortion_totals as _distortion_totals
from .report.magnetic import (
    _magnetic_fraction,
    cosited_moments,
    low_angle_asymmetry_findings,
    magnetic_width_findings,
    moment_angle_stationary_diagnostics,
    moment_unsupported_diagnostics,
    stationary_angle_paths,
)
from .report.schemas import (
    THRESHOLDS_VERSION,
    FitReport,
    StageReport,
)
from .report.tof import (
    _tof_absorption_diagnostics,
    _tof_intensity_basis_diagnostics,
)
from .schemas.common import Diagnostic, Parameter, Provenance, check_mode, phase_modes
from .schemas.history import (
    HistoryNode,
    MergedGroup,
    NodeAction,
    NodeMetrics,
    RefinementState,
    ReflectionState,
)
from .schemas.instrument import (
    CAPILLARY_OFFSETS,
    DEBYE_SCHERRER_POLARIZATION,
    KA2_RATIO,
    NEUTRON_SOURCE_KINDS,
    Instrument,
)
from .schemas.interval import PARAMETER_INTERVAL_LEVEL, PARAMETER_INTERVAL_MAX_REFITS
from .schemas.params import ParameterRow, TieSpec
from .schemas.pattern import (
    PatternData,
    is_tof_model,
    require_counts,
    require_intensity_basis,
    require_matched_axis,
    require_two_theta,
)
from .schemas.plan import (
    SHIFT_OVER_ESD_TOL,
    PlanSpec,
    check_closing_window_tol,
    check_phase_support_sigma,
    check_shift_over_esd_tol,
)
from .schemas.results import (
    DELIVERABLES,
    AbsorptionCorrection,
    CellMassCalibration,
    FitRange,
    GeometryRequest,
    GeometryTable,
    Identifiability,
    LowAngleResidual,
    MagneticWidthRungs,
    PhaseAgreement,
    PhaseTexture,
    Radiation,
    RefinedParameter,
    RefinementResult,
    StageResult,
    _agreement_line,
    _check_deliverable,
    _check_levels,
    _diagnostic_lines,
    _provenance_line,
    _stage_lines,
)
from .schemas.sequential import _rejected
from .schemas.structure import (
    Phase,
    Structure,
    fitted_without_atoms,
    is_scaffold_phase,
    needs_atoms,
)
from .strategy.calibration import settle_stage, settle_wavelength
from .strategy.refit import RETIRED_FIT_KEYWORDS, _all_at_once, _collapse, check_staged
from .strategy.staged import (
    CLOSING_STAGE_NAME,
    CORRELATION_GUARD,
    PLAN_INFO,
    PLAN_PRESETS,
    STRAIN_SEED_PPM,
    GuardFinding,
    GuardReport,
    RefinementPlan,
    Stage,
    check_guards,
    current_preset,
    measure_screens,
    plan_from_flags,
    refit_later,
    resolve_plan,
)

#: What gets stamped when the distribution cannot be found.  It is not a
#: cosmetic string: ``_VERSION`` reaches every ``RefinementResult.provenance``,
#: every ``TreeHeader`` in every ``history.jsonl``, every ``project.json`` and
#: ``/api/capabilities``, so a silent fallback mislabels the provenance of real
#: results rather than merely reading oddly.
_DEV_VERSION = "0.0.0+dev"


def _source_version(package_dir: Path) -> str | None:
    """``pyproject.version`` of the source tree ``package_dir`` is in, else ``None``.

    ``src/rietx`` sits two levels below the tree's root.  Only that layout and
    a pyproject naming this distribution count, so a wheel install beside
    somebody else's project, or unpacked by ``pip install --target`` into a
    directory of this one's checkout, reads nothing and stays on the metadata.
    """
    if package_dir.parent.name != "src":
        return None
    try:
        text = (package_dir.parent.parent / "pyproject.toml").read_text(encoding="utf-8")
        project = tomllib.loads(text).get("project")
    except (OSError, ValueError):  # TOMLDecodeError and UnicodeDecodeError are both
        return None
    if not isinstance(project, dict) or project.get("name") != DIST_NAME:
        return None
    found = project.get("version")
    return found if isinstance(found, str) else None


#: The ``GIT_*`` variables that say *how* to run git, never *which* repository.
_GIT_ENV_KEEP = frozenset({"GIT_EXEC_PATH", "GIT_SSH", "GIT_SSH_COMMAND"})


def _git_env() -> dict[str, str]:
    """``os.environ`` less every ``GIT_*`` outside :data:`_GIT_ENV_KEEP`.

    setuptools-scm's ``no_git_env`` rule rather than a list of the variables
    known to redirect: ``GIT_OBJECT_DIRECTORY``, ``GIT_NAMESPACE`` or a
    ``GIT_CONFIG_PARAMETERS`` inherited from a parent ``git -c`` point git
    elsewhere as surely as ``GIT_DIR`` does, and a list misses the next one.
    """
    return {key: value for key, value in os.environ.items()
            if not key.startswith("GIT_") or key in _GIT_ENV_KEEP}


def _same_version(source: str, installed: str) -> bool:
    """Whether two version strings name one release, as the metadata spells it.

    The build backend writes the PEP 440 *normal* form (``1.6.0-dev0`` becomes
    ``1.6.0.dev0``), so string equality alone would call a fresh install of a
    non-normal ``pyproject.version`` stale.  ``packaging`` is not a dependency,
    so where it is absent the strings are compared as they stand.
    """
    if source == installed:
        return True
    try:
        from packaging.version import InvalidVersion, Version
    except ImportError:
        return False
    try:
        return str(Version(source)) == str(Version(installed))
    except InvalidVersion:
        return False


def _source_node(root: Path) -> str | None:
    """HEAD of the git work tree rooted at ``root`` as a local label, else ``None``.

    setuptools-scm's ``node-and-date`` node (``g`` + abbreviated hash) with its
    ``dirty-tag`` word appended when a tracked file differs from HEAD (WP-1456
    § The prior art).  The top level must be ``root`` itself: a source tree
    unpacked inside somebody else's repository would otherwise be stamped with
    that repository's commit.  For the same reason git runs under
    :func:`_git_env` (a git hook running the suite exports ``GIT_DIR`` and its
    kin).  ``status`` takes no optional lock, so an import never contends with
    a git command another process is running in the same tree.
    """
    env = _git_env()
    env["GIT_OPTIONAL_LOCKS"] = "0"

    def git(*args: str) -> str:
        proc = subprocess.run(["git", "-C", str(root), *args], env=env,
                              capture_output=True, encoding="utf-8", timeout=10)
        if proc.returncode != 0:
            raise OSError(proc.stderr.strip())
        return proc.stdout.strip()

    try:
        top, head = git("rev-parse", "--show-toplevel", "HEAD").splitlines()
        dirty = git("status", "--porcelain", "--untracked-files=no")
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    if Path(top).resolve() != root.resolve() or not re.fullmatch(r"[0-9a-f]{40,64}", head):
        return None
    return f"g{head[:12]}" + (".dirty" if dirty else "")


def _resolve_version(package_dir: Path) -> str:
    """The version every result is stamped with: the one authority (WP-1456).

    The installed metadata, unless the package is imported from a source tree
    whose ``pyproject.version`` disagrees with it.  An editable install writes
    its metadata once, at install time, so a version bump without a reinstall
    left 1.4.0 on results of 1.6.0.dev0 code, and on 887 run records, with
    nothing raised.  On disagreement the stamp is the source version plus the
    commit as a PEP 440 local label, or the bare source version when git
    cannot say, and the warning says which.  The commit is read only on that
    path, so a matching install is stamped byte for byte as before.
    """
    try:
        installed = version(DIST_NAME)
    except PackageNotFoundError:  # a source tree on sys.path, or a stale install
        # loud on purpose (WP-1062).  Asking for the *wrong* name is a successful
        # lookup of nothing: nothing raises, and no audit for a stale name can
        # catch it either, because nothing stale is left behind.  The rename's own
        # reinstall window is exactly this — the package directory moves and
        # ``import`` keeps working while the dist-info still holds the old name.
        warnings.warn(
            f"no installed distribution named {DIST_NAME!r}: results will be "
            f"stamped {_DEV_VERSION!r} instead of a real version.  Reinstall "
            f'(uv pip install -e ".[dev]") if this is a checkout.',
            RuntimeWarning, stacklevel=3)
        return _DEV_VERSION
    source = _source_version(package_dir)
    if source is None or _same_version(source, installed):
        return installed
    node = _source_node(package_dir.parent.parent)
    stamp = source if node is None else f"{source}{'.' if '+' in source else '+'}{node}"
    warnings.warn(
        f"the installed {DIST_NAME} metadata says {installed!r} but the source "
        f"tree it is imported from says {source!r}: results will be stamped "
        f"{stamp!r}{' (its commit could not be read)' if node is None else ''}.  "
        f'Reinstall (uv pip install -e ".[dev]") to make the two agree.',
        RuntimeWarning, stacklevel=3)
    return stamp


_VERSION = _resolve_version(Path(__file__).resolve().parent)

def _utcnow() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


_PHASE_PATH = re.compile(r"^phases\.(\d+)\.")


def mode_fixed_path(path: str, mode: "Mode | Sequence[Mode]") -> bool:
    """Whether ``mode`` force-fixes ``path`` whatever the table says.

    ``mode`` is the fit's, or each phase's (``schemas.common.phase_modes``,
    WP-2321): a Pawley phase beside Rietveld phases has its own families
    fixed and nobody else's.  Every family fixed here sits under
    ``phases.<i>.``, so the phase is read off the path.

    Against an intensity model that partitions or refines the per-hkl
    intensities, these families of parameter cannot be refined at all: the
    structural parameters (there is no |F|² to fit), the phase scale (degenerate
    with those intensities), a texture coefficient, and a magnetic width, whose
    component only a Rietveld draw separates.  ``_run_stage`` drops them from
    the freed set; exported once so :meth:`Refinement.parameters` reports the
    same set rather than a second opinion about it.

    **The emission lines refine in every mode** (WP-2002, 2026-10-20).  Both
    modes keep one intensity per reflection and draw it through every line at
    that line's weight (:meth:`CompiledModel.lebail_update`), so the doublet's
    ratio is a shape the intensities cannot absorb; line 0's weight is the
    one degenerate with them, and it is locked structurally.  Measured on NIST
    SRM 660c: Kα2/Kα1 0.5126 ± 0.0048 Rietveld, 0.5145 ± 0.0036 Pawley,
    0.5224 ± 0.0033 Le Bail, and with the cell held Le Bail refines λ to
    1.540605 ± 3e-6 Å.  Until then ``.source.lines.`` was force-fixed here,
    the wavelength with it, so a Pawley calibration of λ on a standard could
    not run.  Re-measured on three laboratory patterns, SRM 660c, the FAP
    tutorial and SRM 1976a (WP-2017 group J, 2026-11-16, each acceptance
    protocol with the weight free): on SRM 660c 0.5125 and 0.5146 repeat,
    while Le Bail now reads 0.5133 ± 0.0029 (its partition has settled to a
    tolerance since WP-1542; not checked as the cause).  Pawley is within
    0.34σ of Rietveld on all three; Le Bail is 1.9σ and 2.8σ below it on
    FAP and SRM 1976a (combined σ; 4.3 and 11 plain esds).
    """
    if not isinstance(mode, str):
        m = _PHASE_PATH.match(path)
        if m is None or int(m.group(1)) >= len(mode):
            return False
        mode = mode[int(m.group(1))]
    if mode == "extracted":
        # an hkl phase (PONKCS): drawn as a Rietveld phase whose |F|² is a
        # held table, so its scale and texture refine, while its atoms (the
        # Le Bail dummy), anything that only moves them, its extinction (the
        # table already carries the specimen's) and a magnetic width reach no
        # residual row
        return (".atoms." in path or ".rigid_bodies." in path
                or ".distortion_modes." in path
                or (path.startswith("phases.") and path.endswith(".extinction"))
                or _MAGNETIC_WIDTH_PATH.match(path) is not None)
    if mode not in ("lebail", "pawley"):
        return False
    # The scale test is anchored at ``phases.``, not left as a bare suffix.
    # Since WP-1119 a caller's own ``add_variable("scale", …)`` produces
    # ``vars.scale``, which the suffix alone force-fixed — a variable held in
    # Le Bail and Pawley for spelling its name like a phase parameter — and
    # since WP-1309 ``instrument.background.scale`` is the second such path.
    # That one must stay free here: a measured background is scaled against the
    # data, and Le Bail extracts intensities rather than absorbing a background
    # level.
    # And the magnetic component's own widths (WP-1343): the second frozen
    # family is drawn only in Rietveld, so under an intensity model a free
    # width would be a dead column, as the moment it broadens (``.atoms.``)
    # already is here.
    # A rigid body's origin and rotation (WP-1805) move nothing but its atoms'
    # coordinates, so they are structural parameters too, and so is a
    # distortion-mode amplitude (WP-1419), which writes only coordinates.
    # A texture coefficient (WP-1960) multiplies |F|², which an intensity model
    # does not compute, so its column is dead there: measured on March-Dollase's
    # r, its single-axis sibling, which ended 1.7e-13 from its start.
    return (".atoms." in path or ".rigid_bodies." in path
            or ".distortion_modes." in path
            or (path.startswith("phases.") and path.endswith(".scale"))
            or (path.startswith("phases.") and ".texture." in path)
            or _MAGNETIC_WIDTH_PATH.match(path) is not None)


def _parameter_row(e, *, tie: "TieSpec | None", esd: float | None,
                   mode: "Mode | Sequence[Mode]",
                   blocked, reach, owned, origin, carried, setting: bool | None,
                   path: str | None = None,
                   lo: float | None = None, hi: float | None = None,
                   value: float | None = None) -> ParameterRow:
    """The one place an ``Entry`` becomes a :class:`ParameterRow` (WP-2028).

    ``Refinement.parameters`` and ``JointRefinement.parameters`` both
    call it, so the two listings cannot drift.  Every ``Entry`` field not named
    in the keywords is copied by name from ``dataclasses.fields(Entry)``: a
    field added to ``Entry`` and ``ParameterRow`` reaches both surfaces, and one
    added to ``Entry`` alone fails ``ParameterRow`` (``extra="forbid"``) in the
    first call rather than reading as an empty answer.  The keywords are what a
    joint fit respells: ``path``, ``tie`` (its sources under the joint result's
    paths), ``lo``/``hi`` (a shared row's intersected window) and ``value``
    (a shared size in the column's unit).

    ``vary`` is the row's refine setting (``ParameterTable.setting``,
    WP-2341), and ``free`` is the entry's own ``vary``: whether the row is free
    in the working table now (D4(a)).
    """
    kw = {f.name: getattr(e, f.name) for f in dataclasses.fields(e)}
    kw.update(
        vary=setting, free=e.vary,
        path=e.path if path is None else path,
        lo=e.lo if lo is None else lo, hi=e.hi if hi is None else hi,
        value=e.value if value is None else value,
        tie=tie, esd=esd,
        mode_fixed=(mode_fixed_column(reach[e.path], mode)
                    if e.path in reach else mode_fixed_path(e.path, mode)),
        needs_held_cell=e.path in blocked,
        body=owned.get(e.path),
        origin_axis=origin[e.path][1] if e.path in origin else None,
        carried_by=carried.get(e.path),
        help_key=help_key_for(e.path),
    )
    return ParameterRow(**kw)


def _frees_intensities(mode: "Mode | Sequence[Mode]") -> bool:
    """Whether the fit's mode, or any phase's (``phase_modes``), is structure-free."""
    return any(m in ("lebail", "pawley")
               for m in ((mode,) if isinstance(mode, str) else mode))


def _force_fixes(mode: "Mode | Sequence[Mode]") -> bool:
    """Whether :func:`mode_fixed_path` can fix anything under ``mode``: a
    structure-free mode, or a phase holding extracted intensities (PONKCS)."""
    return any(m != "rietveld"
               for m in ((mode,) if isinstance(mode, str) else mode))


def mode_fixed_column(reached: list[str], mode: "Mode | Sequence[Mode]") -> bool:
    """Whether ``mode`` force-fixes every model path this column moves.

    :func:`mode_fixed_path` one rank up, and the same repair
    :func:`_only_moves` is for the phase freeze (WP-1342): the drop was a test
    on the free path's **name**, so a caller's ``vars.B`` driving an atom's
    ``biso`` was not force-fixed and entered θ as a column Le Bail has no |F|²
    to fit — a dead direction carrying a value and an esd that read as
    measurements.  Measured on LaB₆: freeing ``vars.*`` in ``lebail`` put
    ``vars.B`` in the freed set and moved the atom's ``biso`` 0.5 → 0.7, where
    freeing the ``biso`` glob itself freed nothing.

    **All, never any**, for the flatness reason again: a column driving one
    force-fixed path and one live parameter has gradient through the live one,
    and fixing it would freeze that too.  Variables are dropped before the
    test, being entries the forward model never reads.
    """
    moved = [p for p in reached if not is_variable_path(p)]
    return bool(moved) and all(mode_fixed_path(p, mode) for p in moved)


#: the instrument's Lorentzian tanθ width, the one a report's strain reading
#: adds to the phase's own (``StrainAnalysis.instrument_y_included``)
INSTRUMENT_Y = "instrument.profile.y"


def _refined_y(answer: dict[str, float], start: dict[str, float],
               table: ParameterTable) -> bool:
    """Whether a stage refined Y, from its values at both ends and its table.

    A Y a second solve held after the first moved it still moved, and one put
    back at the stage's start did not, so the values are asked first.  The
    table is asked too, since a stage at its optimum can refine Y and take no
    step.  A time-of-flight bank has no Y.
    """
    return INSTRUMENT_Y in answer and (
        answer[INSTRUMENT_Y] != start[INSTRUMENT_Y]
        or INSTRUMENT_Y in table.moving_paths)


def _refuse_rows_on_held_values(structure: Structure, table: ParameterTable,
                                pmodes: "Sequence[Mode]", stages: "Sequence[Stage]"
                                ) -> None:
    """Refuse a structure-level restraint (WP-1942) that reads a value this
    Rietveld run force-fixes on a phase drawn from no structure (WP-2321).

    A phase with ``intensities="pawley"`` keeps the scale and atoms it was
    given, so a row on them pulls the other phases toward those numbers.  What
    counts is whether the run refines anything the value follows: a scale that
    another phase shares, or that is tied to one ``stages`` (or ``table``) frees,
    moves with the data and its row is kept.  A variable that drives only a held
    value is as held as the value.  Asked of the whole run before it starts, so
    that a row only a later stage applies stops it with nothing moved.
    """
    if not (structure.restraints
            and any(s.restraint_weight_scale > 0.0 for s in stages)):
        return
    reach = table.entry_reach()
    # what each stage leaves free: its ``turn_off`` runs after its ``turn_on``,
    # and leaves a row set to refine free (WP-2341)
    wanted = set(table.would_free(table.paths_with_setting(True)))
    freed = {p for s in stages for p in (*table.free_paths, *table.would_free(s.turn_on))
             if p in wanted
             or not any(fnmatch.fnmatchcase(p, g) for g in s.turn_off or ())}
    for k, r in enumerate(structure.restraints):
        if not r.weight > 0.0:
            continue
        for path, c in r.terms:
            if c == 0.0:
                continue
            sources = [s for s, moved in reach.items() if s != path and path in moved
                       ] or [path]
            fixed = [s for s in sources if mode_fixed_column(reach.get(s, [s]), pmodes)]
            held = [p for p in (path, *(p for s in fixed for p in reach.get(s, [s])))
                    if mode_fixed_path(p, pmodes)]
            if not held or freed.intersection(sources).difference(fixed):
                continue
            ip = int(_PHASE_PATH.match(held[0]).group(1))
            phase = structure.phases[ip]
            raise ValueError(
                f"linear restraint {k} names {path}, which this fit holds where "
                f"it was given: phase {ip} ({phase.name!r}) has "
                f"intensities={phase.intensities!r}, so its intensities do not "
                f"come from its structure, and the row would pull the other "
                f"phases toward that number. Remove the row "
                f"(ref.structure.restraints), or, if the phase's atoms are a "
                f"known structure, fit it from them: replace the phase with "
                f"phase.model_copy(update={{'intensities': 'structure', "
                f"'extracted_intensities': None}})")


@dataclasses.dataclass(frozen=True)
class _StageHold:
    """What one stage held, and what it let go again (WP-1301).

    Carried out of ``_run_stage`` rather than read back off the table, because
    by then the release has already put the freed paths back and the table can
    no longer tell the two apart.

    ``blocked_by_hold`` rides here for delivery rather than for that reason
    (WP-1435).  It is the caller's declaration, decided before the solve and
    unchanged by it, and it travels this way because the two ``StageResult``
    call sites already unpack this object.
    """

    held: list[str]
    released: list[str]
    #: what each held *column* also stopped (WP-1342), readable only while the
    #: column is still in θ — so it travels with the rest rather than being
    #: asked of the table afterwards, for this carrier's own reason.
    reach: dict[str, list[str]] = dataclasses.field(default_factory=dict)
    blocked_by_hold: list[str] = dataclasses.field(default_factory=list)
    #: ``StageResult.lebail_cycles_run`` (WP-1542): the cycles each partition
    #: of this stage ran, which only the two ``lebail_update`` calls know
    lebail_run: list[int] = dataclasses.field(default_factory=list)
    #: ``StageResult.lebail_settled``, for the same reason
    lebail_settled: bool | None = None
    #: the ``turn_on`` paths naming no entry (WP-1414), riding here
    #: for ``blocked_by_hold``'s reason: decided before the solve, unchanged
    #: by it, and delivered to the two ``StageResult`` call sites this way
    unknown_paths: list[str] = dataclasses.field(default_factory=list)
    #: ``StageResult.fixed`` (WP-2208), riding here for the same reason: the
    #: paths the stage's ``turn_off`` fixed, decided before the solve
    fixed: list[str] = dataclasses.field(default_factory=list)
    #: ``StageResult.kept_by_setting`` and ``.fixed_by_mode`` (WP-2341),
    #: riding here for the same reason: decided before the solve
    kept_by_setting: list[str] = dataclasses.field(default_factory=list)
    fixed_by_mode: list[str] = dataclasses.field(default_factory=list)
    #: ``StageResult.seeded`` (WP-1930), riding here for the same reason:
    #: decided before the solve, and unrecoverable after it, when the seeded
    #: row has moved.  ``Stage.seed``'s rows and ``Stage.strain_seed``'s.
    seeded: dict[str, float] = dataclasses.field(default_factory=dict)
    #: ``StageResult.strain_start_moved`` (WP-2018 C12), riding here for the
    #: same reason: each DOF of a Stephens block the stage moved onto the
    #: isotropic ray, at the value the block held when the stage first moved it
    strain_start_moved: dict[str, float] = dataclasses.field(default_factory=dict)
    #: ``StageResult.tied`` (WP-2012), riding here for the same reason
    tied: dict[str, str] = dataclasses.field(default_factory=dict)
    #: one :class:`CellReset`, ``(path, solved_value, start_value)``, for
    #: every free cell parameter :func:`reset_cell_runaway` put back this
    #: stage, after either solve — empty on every stage that never leaves the
    #: safety window, which is every stage measured so far (WP-1110's own
    #: 51-transition survey, WP-1523's 104 fits).
    cell_runaway: list[tuple[str, float, float]] = dataclasses.field(
        default_factory=list)
    #: ``StageResult.cell_reset`` (WP-2002, B8): the paths of
    #: :attr:`cell_runaway` the stage did not hand to the collapse's hold,
    #: decided inside the stage beside ``held``.
    cell_reset: list[str] = dataclasses.field(default_factory=list)
    #: ``StageResult.collapsed`` (WP-2002, B14): the free columns the answer
    #: found unsupported or flat, restored to their stage-start values and
    #: held for the second solve.  A subset of :attr:`held`, decided inside
    #: the stage, where the start-of-stage hold and the collapse are still
    #: two lists.
    collapsed: list[str] = dataclasses.field(default_factory=list)
    #: ``(driver_path, [escaped_dependent_paths])`` per ``vars.*`` column
    #: :func:`_vars_driven_cell_escapes` found driving a cell outside the
    #: safety window this stage — named, never reset (review of #385
    #: finding 1).  Empty on every stage this package's own suite runs
    #: outside this file's own fixture.
    cell_runaway_unresolved: list[tuple[str, list[str]]] = dataclasses.field(
        default_factory=list)
    #: the origin restraint each of the stage's solves ran with, in order
    #: (WP-1912, ``model.origin``), for ``ORIGIN_FIXED_ON_POLAR_AXIS``: built
    #: from the free set and the values at the solve's start, neither of which
    #: the table can give back afterwards.  Every solve's, never only the last:
    #: a release or a collapse re-solves on a new free set, which may no
    #: longer slide a phase the first solve restrained (WP-2029).  ``None``
    #: for a solve where no ``"centroid"`` phase could slide, which is every
    #: solve of every other fit.
    origins: list[CompiledOrigin | None] = dataclasses.field(default_factory=list)
    #: ``StageResult.moment_flat_axes`` and ``.moment_turned`` (#599), decided
    #: inside the stage by :func:`_hold_flat_moments` and the post-solve hold
    moment_flat_axes: dict[str, list[float]] = dataclasses.field(
        default_factory=dict)
    moment_turned: list[str] = dataclasses.field(default_factory=list)
    #: ``StageResult.scale_b_held`` (WP-1534): per phase whose displacement
    #: columns :func:`_hold_scale_b_ridges` held, the separation it measured
    scale_b_held: dict[int, float] = dataclasses.field(default_factory=dict)
    #: ``StageResult.width_twins_held`` (WP-2002): per instrument width column
    #: :func:`_hold_width_twins` held, the specimen twin columns it pairs with
    width_twins_held: dict[str, list[str]] = dataclasses.field(
        default_factory=dict)
    #: each phase's :func:`_answer_significance` at the stage's answer
    #: (WP-1523), written by ``_run_stage`` alone.  Carried so the result's
    #: ``PHASE_UNCONSTRAINED`` reads the number the hold was decided on: a
    #: phase the support hold still holds keeps that reading, taken with its
    #: held columns free, which the result's own covariance cannot do.  A
    #: phase that refined is read off the last solve.  The next stage of a
    #: plan starts its support hold from it too.  ``None`` outside Rietveld
    #: mode, where the result reads the screen itself.
    significance: np.ndarray | None = None
    #: ``StageResult.window_loss`` (WP-2047): measured on the stage's own
    #: frozen model at its answer, which only ``_run_stage`` still holds
    window_loss: float | None = None
    #: ``StageResult.window_refit_loss`` (WP-2317 R7): the loss the stage's
    #: first solve ended on, where it passed the window tolerance and the stage
    #: was solved again on fresh windows
    window_refit_loss: float | None = None
    #: whether the stage compile sized its windows' movement slack from what
    #: the stage frees (WP-2317 R7), decided after its ``set_vary`` and
    #: carried out for ``NodeAction.movement_slack``, so replay compiles the
    #: windows the stage solved
    movement_slack: bool = False
    #: ``StageResult.rwp`` (WP-1334), the same frozen model at the same answer
    rwp: float | None = None
    #: the ``(y_calc, y_bkg)`` that :attr:`rwp` was read from: the stage's
    #: frozen model evaluated once at its answer.  The history node's metrics
    #: reads these rather than evaluate the same model at the same values
    #: again (WP-2354, C2)
    curves: tuple[np.ndarray, np.ndarray] | None = None
    #: the Pawley overlap groups and off-data columns at the stage's start
    #: (``forward.pawley_layout_at``), which ``_run_stage`` compares with
    #: the answer's.  ``None`` outside Pawley mode and on a stage a later
    #: one refits.
    pawley_layout: tuple[list[list[int]], list[int]] | None = None
    #: ``StageResult.pawley_regrouped`` (WP-2317): the Pawley columns whose
    #: group or data flag the stage's first solve moved, where the stage was
    #: solved again on the answer's grouping
    pawley_regrouped: int | None = None


def _improved_on_fresh_windows(model: CompiledModel, found: dict[str, float],
                               answer: dict[str, float]) -> bool:
    """Whether a stage's answer fits the data better than where the stage
    found the model, each read on windows that hold its peaks (WP-2317 R7).

    The stage's frozen windows were sized where it started, so they read the
    start; :func:`~rietx.model.forward.rewindow` sizes them at the answer.
    The measure is the weighted residual the solve minimises (Rwp, for one
    data set and one σ).  An answer that is no better there fitted the
    intensity its windows dropped, not the data, and a second solve from it
    polishes that walk: on the Le Bail alternation's +2 % start, the
    re-solved profile stage widened its peaks until the closing stage's
    partition ran for minutes (``tests/test_lebail_alternation.py``).
    Such a stage keeps its first answer and its window loss, and
    ``STAGE_WINDOWS_STALE`` reports it on the last stages.  A Rietveld stage
    on a sized slack starts over instead (:meth:`Refinement._run_stage`).
    """
    def rwp(m: CompiledModel, values: dict[str, float]) -> float:
        y, bkg = m.evaluate_with_background(values)
        return compute_statistics(m.y_obs, y, m.sigma, n_free=0,
                                  y_background=bkg).rwp

    before, after = rwp(model, found), rwp(rewindow(model, answer), answer)
    return bool(np.isfinite(after) and after < before)


def _summed_work(outcome, first):
    """``outcome`` carrying the work counts of both of a stage's solves, the
    ``first`` one's added (WP-2317 R7)."""
    return dataclasses.replace(
        outcome,
        **{n: getattr(first, n) + getattr(outcome, n) for n in (
            "n_iterations", "n_constraint_truncations",
            "n_degenerate_cell_probes", "n_lapack_fallbacks")},
        truncated_by={k: first.truncated_by.get(k, 0) + outcome.truncated_by.get(k, 0)
                      for k in {**first.truncated_by, **outcome.truncated_by}})


def _pawley_relayout(model: CompiledModel,
                     start: tuple[list[list[int]], list[int]] | None,
                     answer: dict[str, float]) -> int:
    """How many Pawley columns a stage moved into another overlap group or
    across the data's edge (WP-2317).

    ``start`` is the stage's layout where it compiled
    (``_StageHold.pawley_layout``), ``None`` where the question is not
    asked.  The restraint the stage solved under was built on that grouping.
    A column whose group at the answer differs (joined, left or changed
    partners) or whose peak crossed the data's edge was restrained for a
    peak the model no longer draws there.

    Groups of two phases' columns (``PawleyBlock.cross_groups``) are not
    read.  They are flagged and never restrained
    (``CompiledModel.build_pawley_restraint`` takes ``groups`` and
    ``off_data`` alone), so a change in them cannot move the answer a
    re-solve is for.  Since WP-2062 the same holds for a phase's own groups
    at the default overlap weight, ``PAWLEY_OVERLAP_LAMBDA`` = 0, which
    builds no group rows; only the off-data ridge then binds.  Whether a
    re-solve on a group change alone still pays there is WP-2317's open
    measurement.  They reach only the report (``PAWLEY_OVERLAP_UNRESOLVED``
    and ``PawleyBlock.group_sum_stderr``), which reads them as the stage
    compiled them.  Nor is the layout read again at the re-solve's own
    answer: the stage solves once more and never a third time (R10, ruled
    2026-12-02).
    """
    if start is None:
        return 0
    end = pawley_layout_at(model, answer)

    def member(groups):
        return {c: frozenset(g) for g in groups for c in g}

    a, b = member(start[0]), member(end[0])
    moved = {c for c in a.keys() | b.keys() if a.get(c) != b.get(c)}
    return len(moved | (set(start[1]) ^ set(end[1])))


def _add_formula(table: ParameterTable, path: str, expression) -> None:
    """Set ``path`` on ``table`` by a user's formula tie (WP-2118).

    Every name of the formula is a named variable, bound to its ``vars.``
    path, so the one binding rule lives here and both the declaration and
    every rebuild (:meth:`Refinement._apply_ties`) go through it.
    """
    from .params.expression import Expression

    expr = expression if isinstance(expression, Expression) else Expression(expression)
    table.add_expression(path, expr,
                         variables={n: f"{VAR_PREFIX}{n}" for n in expr.names})


def _tie_terms(source: "str | dict[str, float] | Sequence[tuple[str, float]]",
               scale: float) -> list[tuple[str, float]]:
    """Normalise ``tie``'s ``source`` to ``(path, coefficient)`` pairs.

    One source, a mapping or a pair sequence all become the same list, so the
    single-source spelling is the one-entry case rather than its own branch.
    ``scale`` multiplies every term: on one source that is its documented
    meaning, and on several it is the only reading under which the two
    spellings agree.
    """
    if isinstance(source, str):
        return [(source, scale)]
    if isinstance(source, dict):
        pairs = list(source.items())
    else:
        # checked as a *shape*, not destructured: ``["a.b", "c.d"]`` is the
        # natural mistake here (``tie`` takes a bare path too), and unpacking it
        # would silently read a two-character path as (path, coefficient) and
        # fail two lines later on ``float('b')``
        pairs = []
        for term in source:
            if isinstance(term, str) or len(tuple(term)) != 2:
                raise ValueError(
                    f"a tie term is a (path, coefficient) pair; got {term!r}. "
                    "Pass one path, a {path: coefficient} dict, or a list of "
                    "(path, coefficient) pairs")
            pairs.append(tuple(term))
    if not pairs:
        raise ValueError("a tie needs at least one source")
    seen: dict[str, float] = {}
    for path, coeff in pairs:
        if not isinstance(path, str):
            raise ValueError(
                f"a tie source is a dot-path; got {path!r}. Pass one path, a "
                "{path: coefficient} dict, or a list of (path, coefficient) pairs")
        if path in seen:
            raise ValueError(
                f"{path!r} appears twice in one tie; sum the coefficients "
                "instead, so the tie says what it means")
        seen[path] = float(coeff)
    return [(path, scale * coeff) for path, coeff in seen.items()]


#: A compiled model of either arm.  Used in annotations wherever a function
#: does not care which — which, after this rung, is nearly all of ``refine.py``:
#: the diagnostics that *do* care say so by branching on ``model.axis`` and
#: returning a diagnostic that names what did not run.
AnyCompiledModel = CompiledModel | CompiledTOFModel


def _is_tof(model) -> bool:
    """Whether a compiled model's grid is a flight time.

    Asked of the *model*, never of the instrument or the pattern: by the time a
    diagnostic runs, the compiled model is the authority on which forward
    branch produced the numbers it is about.  ``getattr`` with the
    constant-wavelength default so a stand-in in a test needs no field.
    """
    return is_tof_model(model)


def _recorded_stage_window_tol(model, tol: float | None) -> float | None:
    """What a stage's ``window_area_tol`` record says it ran at.

    A time-of-flight bank's compiler never reads the constant-wavelength
    window fraction (its windows are sized per side by
    ``forward_tof.TOF_WINDOW_AREA_TOL``), so ``None``, the "no fraction"
    state of the model's own ``window_area_tol``: the closing stage's 0.1 %
    would be a number nothing ran at.  A 2θ stage records what it ran at.
    """
    return None if _is_tof(model) else tol


def _compile_for(structure: Structure, instrument: Instrument,
                 data: PatternData, *, mode: Mode = "rietveld",
                 limits: tuple[float, float] | None = None,
                 moving_paths: set[str] | None = None,
                 restraint_weight_scale: float = 1.0,
                 window_slack: float | None = None,
                 window_area_tol: float | None = None,
                 orbit_split: list | None = None,
                 lorentz_window_tol: float | None = None,
                 movement_slack: bool | None = None) -> AnyCompiledModel:
    """Compile against whichever forward model this **pair** names.

    The one routing point, so the four call sites in this module read alike and
    a fifth cannot pick differently.  The rule is the pair, not either half: a
    time-of-flight pattern *or* a ``neutron_tof`` source goes to
    :func:`~rietx.model.forward_tof.compile_tof_model`, which refuses both
    mismatched pairs by name at its own door; everything else goes to
    :func:`~rietx.model.forward.compile_model`, whose ``require_two_theta``
    call refuses a flight time there.  So each compiler states its own refusal
    and this function states none — the alternative, a third message here,
    would be a second authority on the same fact.

    ``limits`` and ``window_slack`` are **on the pattern's own axis**: degrees
    on a constant-wavelength scan, microseconds on a bank.  They are spelled
    without a unit here for that reason; the public keyword a caller writes is
    still ``two_theta_limits`` (see :meth:`Refinement.fit`), which is a name
    this rung deliberately does not rename.

    ``orbit_split`` reaches both compilers: a site's multiplicity is decided
    once, at the fit's start, on either axis (WP-2052).  ``window_area_tol``
    reaches the constant-wavelength one only.  It sizes a pseudo-Voigt window
    in FWHM multiples, and a bank's windows are sized per side by
    ``forward_tof.TOF_WINDOW_AREA_TOL`` in every stage, a closing one
    included, so there is nothing on a bank for it to set.
    ``lorentz_window_tol`` is the converse: it reaches the flight-time
    compiler only, where it loosens a bank's Lorentzian component alone (issue
    #193).  The constant-wavelength windows have their own rule and no such
    schedule, so a plan's schedule is dropped here for a 2θ pattern rather
    than at each caller.  ``movement_slack`` (WP-2317 R7) is the
    constant-wavelength compiler's as well: a bank's windows are sized in
    flight time per side and take no movement slack, so it is dropped there.
    ``None`` leaves the compiler's own default and names nothing, as a compile
    outside a stage always did.
    """
    extra = {} if movement_slack is None else {"movement_slack": movement_slack}
    if data.axis == "tof" or instrument.source.kind == "neutron_tof":
        return compile_tof_model(
            structure, instrument, data, mode=mode, tof_limits=limits,
            moving_paths=moving_paths,
            restraint_weight_scale=restraint_weight_scale,
            window_slack_us=window_slack, orbit_split=orbit_split,
            lorentz_window_tol=lorentz_window_tol)
    return compile_model(
        structure, instrument, data, mode=mode, two_theta_limits=limits,
        moving_paths=moving_paths,
        restraint_weight_scale=restraint_weight_scale,
        window_slack_deg=window_slack, window_area_tol=window_area_tol,
        orbit_split=orbit_split, **extra)


def _unsupported_phase_paths(model: AnyCompiledModel, table: ParameterTable,
                             support: np.ndarray | None = None, *,
                             sigma: float | None = PHASE_SUPPORT_SIGMA,
                             at_answer: bool = False,
                             tried: Iterable[str] = (),
                             ) -> list[str]:
    """The free columns that move nothing but phases the data cannot see.

    **Columns, never names** (WP-1342).  This filtered ``free_paths`` by
    ``phases.{ip}.`` until a caller's ``vars.X`` could drive a phase's cell
    (WP-1119), at which point the only free *name* was the variable's, the
    prefix matched nothing, and the freeze reported that it had done its job on
    a set it could not see into — the class this repo's rules are strictest
    about.  ``ParameterTable.column_reach`` is the question restated as what a
    column *moves*; :func:`_only_moves` is the decision over it.

    "Cannot see" is a phase's significance below
    :data:`~rietx.model.forward.PHASE_SUPPORT_SIGMA` (WP-1523).  At the values
    the stage *starts* from, like every other per-stage freeze, there is no
    Jacobian, so it is ``CompiledModel.phase_support``, the screen the default
    cell window also reads.  The screen bounds the full test from above, so a
    phase it holds is one :func:`_answer_significance` would call unseen too.
    A plan's later stage reads the previous answer's significance beside it
    (:func:`_hold_unsupported_phases`).  At the answer the caller passes
    :func:`_answer_significance` instead.

    **The phase's own scale is never held.**  Every structural parameter of a
    phase reaches the pattern only through ``scale × |F|² × profile``, so with
    the scale at its floor they are all flat — but the scale itself is the one
    direction that is *not* flat, and it is how a phase legitimately climbs out
    of the noise.  Holding it would make the hold permanent, which is the one
    outcome this must never have.

    **Except where no reflection of the phase lies in the fitted range**
    (WP-1958, decided on #954).  Then the scale's column is identically zero
    at every value, no climb is possible within the stage, and the step along
    it is whatever the solver's damping makes of a zero column: LM left bcc
    Fe's scale at its 1e-4 start on WP-1534's fixture over 25-33° Cu Kα, TRF
    walked it to 164.7 and the QPA read 99.99 wt%.  Such a phase
    (:func:`_lineless_phases`) is held whole, scale included, and is held
    whatever ``sigma`` says, because "no line in range" is a count rather than
    a significance call; :func:`_released_phases` never releases it, since
    the count is frozen with the stage's windows.

    Every currently free structural path, not only the ones this stage turned
    on: staging is cumulative, so a cell freed two stages ago is still refining
    against nothing, and a re-fit's collapse — one stage carrying
    the whole plan — is exactly the shape the ramp that motivated this ran.

    ``support`` is the significance vector when a caller has already measured
    it at these values (the post-solve pass asks two questions of one
    measurement); ``None`` measures the screen here.  ``sigma`` is the plan's
    ``phase_support_sigma`` (WP-2002, B1), and ``None`` there calls no phase
    unseen on its significance, so only a phase with no line in range is held
    and no significance is measured.

    **The instrument's peak-only columns are held at the answer, never at the
    start on a significance** (WP-2049).  With every phase unseen they are as
    flat as the cells.  But a phase under 3σ at a stage's start is not at
    zero, and its zero shift and widths still have gradient: they are how a
    weak real phase misregistered at the start climbs into view.  Measured on
    ``tests/test_phase_significance.py``'s weak LaB₆ (a scale 1/2000 of the
    ramp's) from the unfitted start: 2.53σ after ``scale_bkg``, 4.05σ once the
    zero shift had moved, 18.9σ after the cell.  Held from the start on that
    2.53σ, the phase was never seen.  So the stage solves with them free, and
    ``at_answer`` (the collapse) holds them where every phase is still unseen,
    restored to where the stage found them.  A phase with no line in range
    leaves their columns identically zero, so with every phase lineless they
    are held from the start.

    **Unseen is not flat until the residual says so.**  A zero scale says these
    peaks are not in the data, which a blank frame and a phase whose peaks
    missed both say.  The second leaves every real peak in the residual, and
    its zero shift and widths are how it reaches them: on tutorial 05's 2 %
    step, U climbing to 6 deg² took the scale from 2.47σ to 83σ and the cell
    home.  So the hold at an answer also needs a residual with no structure,
    :func:`_peak_columns_flat_at_answer`.

    ``tried`` is what the previous stage's answer held.  A column there was
    free for that stage's first solve, and the phases were judged unseen with
    it free, so this stage holds it from its start: WP-1523's prior, one
    family wider.  Without it each later stage restarted the chase from the
    values handed in.  Frame 87 of the planted series took 511 iterations in
    11 solves against main's 111 in 6, 402 of them in the closing stage.
    """
    lineless = _lineless_phases(model)
    absent = set(lineless)
    flat_scales = lineless - _restrained_scale_phases(model, table)
    if sigma is not None:
        if support is None:
            support = model.phase_support(table.decode(table.x0()))
        absent |= {ip for ip, s in enumerate(support) if s < sigma}
    if not absent:
        return []
    prefixes = tuple(f"phases.{ip}." for ip in sorted(absent))
    scales = tuple(f"phases.{ip}.scale" for ip in sorted(flat_scales))
    # and with every phase unseen, an instrument column reaching the pattern
    # through phase peaks alone is as flat as their cells (WP-2049)
    tried = set(tried)
    every = (_peak_columns_flat_at_answer(model, table, absent, lineless)
             if at_answer else _every_phase_unseen(model, lineless))
    prior = not every and bool(tried) and _every_phase_unseen(model, absent)

    def flat(p: str) -> bool:
        return (every or p in tried) and _peak_only_instrument_path(model, p)

    peak_only = flat if every or prior else None
    reach = table.column_reach()
    return [p for p in table.free_paths
            if _only_moves(reach.get(p, [p]), prefixes, scales, peak_only)]


def _lineless_phases(model: CompiledModel) -> set[int]:
    """The phases no (emission line, reflection) window of which covers a
    point of the fitted range: :meth:`CompiledModel.phase_line_counts`' zero
    limit (WP-1958).  Only a Rietveld phase has a refinable scale to hold, so
    Le Bail and Pawley, which fix it, return the empty set."""
    if model.mode != "rietveld":
        return set()
    return {ip for ip, n in enumerate(model.phase_line_counts())
            if int(n) == 0 and model.phases[ip].mode == "rietveld"}


def _restrained_scale_phases(model: CompiledModel,
                             table: ParameterTable) -> set[int]:
    """The phases whose ``scale`` a caller's ``ValueRestraint`` or ``LinearRestraint`` pulls: its row
    gives the scale a column even with no line in range, so the WP-1958 hold
    leaves that scale to the restraint (its fraction stays absent all the
    same, the value being the caller's target and not the data's).

    Only a restraint **whose row has weight** counts: a weight of 0, or a
    stage's ``restraint_weight_scale`` of 0, silences the row and gives the
    column nothing (TRF walked such a scale from 1e-4 to 64.9).  And a
    restraint **reaches** the scales a variable drives as well as the one it
    names, so its path is read through ``ParameterTable.entry_reach``, never
    literally: a restraint on ``vars.s`` with ``phases.1.scale`` tied to it
    restrains phase 1's scale.
    """
    items = model.restraints.items if model.restraints is not None else []
    if not items or not model.restraint_weight_scale > 0.0:
        return set()
    reach = table.entry_reach()
    out: set[int] = set()
    for it in items:
        # a value row names one path, a linear row (WP-1942) several: a row
        # reaches a scale through any term whose coefficient is nonzero
        paths = ((getattr(it, "path", None),) if not hasattr(it, "paths")
                 else tuple(p for p, c in zip(it.paths, it.coefficients,
                                              strict=True) if c != 0.0))
        if not getattr(it, "weight", 1.0) > 0.0:
            continue
        for path in paths:
            if not path:
                continue
            for name in (path, *reach.get(path, ())):
                if (m := _SCALE_PATH.match(name)):
                    out.add(int(m.group(1)))
    return out


def _held_scale_phases(sr: StageResult, hist: int | None = None) -> set[int]:
    """The phases whose own ``scale`` the stage held, off its record: a held
    column named it, or moved it (``held_reach``, a ``vars.X`` driving it).  A
    joint record's scoped path ``pattern.h.…`` counts for pattern ``hist`` only,
    a bare (shared) one for every pattern."""
    out: set[int] = set()
    for path in sr.held:
        for name in (path, *sr.held_reach.get(path, ())):
            if name.startswith("pattern."):
                h, _, name = name[len("pattern."):].partition(".")
                if hist is None or not h.isdigit() or int(h) != hist:
                    continue
            if (m := _SCALE_PATH.match(name)):
                out.add(int(m.group(1)))
    return out


def _unmeasured_phases(model: CompiledModel,
                       stage_results: list[StageResult] | None,
                       hist: int | None = None,
                       lineless: set[int] | None = None,
                       held: set[int] | None = None) -> set[int]:
    """The phases whose scale the answer did not measure, so the QPA quotes
    them no fraction (WP-1958, #954).

    **What the last stage held, and what the answer's own count finds.**  The
    hold reads the line count at the stage's compile, and a refined zero shift
    can move a line across the range edge before the final compile counts
    again: iron held at its handed-in 1e-4 then came back at 0.607 ± 0.0035
    wt%, the value handed in with an esd (#1103).  So a scale the last stage
    held is unmeasured whatever the recount says.  The recount still counts,
    the other way round and for a restrained scale (whose column is the
    restraint's, not the data's): a phase with no line at the answer has no
    data at the values quoted.  A line entering at a closing recompile makes
    that stage free the scale, so neither reading fires and the scale is
    measured.  ``hist`` scopes a joint record to one pattern; ``lineless``
    replaces the recount where the caller owns a better one (a joint fit's
    shared scale, :func:`rietx.joint._joint_unmeasured_phases`).  ``held``
    replaces the stage record where there is none: ``replay`` reads it off the
    node (``NodeMetrics.held_scale_phases``).
    """
    if held is None:
        held = (_held_scale_phases(stage_results[-1], hist)
                if stage_results else set())
    return held | (_lineless_phases(model) if lineless is None else lineless)


#: Below this separation of a phase's scale column from its displacement
#: column, the covariance cannot see the pair as two directions, and the stage
#: holds the displacement parameters rather than solving along the ridge
#: (WP-1534).  **Derived from the covariance's own cut, never tuned.**
#: :func:`~rietx.optimize.statistics.normal_factors` equilibrates the normal
#: matrix to unit diagonal and hands it to ``pinv`` with
#: :data:`~rietx.optimize.statistics.PINV_RCOND`.  Two unit columns at angle φ
#: give the block ``[[1, c], [c, 1]]``, c = cos φ, whose eigenvalues are
#: 1 ± |c|, and 1 − |c| = r²/(1 + |c|) ≈ r²/2 with r = sin φ.  So the pair
#: alone is discarded when r²/2 < rcond · 2 — λmax is 1 + |c| ≈ 2 — that is when
#: r < 2·√rcond ≈ 6.3e-8.  In the full matrix λmax can reach the column count
#: P rather than 2, which raises the real cut by up to √(P/2), a decade at
#: P = 200.  The cases measured on WP-1534's four-phase fixture sit far
#: either side of it: bcc Fe's one reflection reads
#: 1.0e-12 through this probe (its rounding floor, :data:`SCALE_B_STEP`;
#: 2.2e-16 between the analytic columns), corundum, zincite and fluorite
#: 0.19-0.40 at stage start, so that factor decides none of them.  A pair above
#: the floor keeps its honest, possibly huge esd, which ``HIGH_CORRELATION``
#: already names.  With several displacement columns the reading is the sine
#: between the scale's column and their span, and the pair is the scale's
#: column against its projection there, so the same floor applies.
SCALE_B_SEPARATION_FLOOR = COLUMN_SEPARATION_FLOOR

#: The step in θ each displacement column is read with: Å² for a ``biso``,
#: Å² of U for an ADP DOF.  A forward difference is **exact for the question
#: asked**: a displacement parameter changes peak heights and never shapes, so
#: its difference lies in the span of the phase's reflection profiles at any
#: step, and a phase with one d-spacing has every intensity multiplied by one
#: factor.  The step only sets the rounding floor of the reading, which is
#: ε/(2·h·s²) for one column — measured 1.0e-12 on bcc Fe (s² = 0.061 Å⁻²),
#: and about 4e-11 at the lowest s² a lab scan reaches (2θ = 10° Cu Kα,
#: s² ≈ 0.003 Å⁻²), three decades under the floor.  Measured on WP-1534's
#: fixture, the separable phases' readings move by under 6 % between
#: h = 1e-3 and 1 Å².
SCALE_B_STEP = 1e-3

#: ``phases.i.atoms.j.<displacement>``: an isotropic ``biso``, an anisotropic
#: site's ADP DOF, or the U^ij component one drives — every entry a phase's
#: Debye-Waller factor reads, and nothing else.
_DISPLACEMENT_PATH = re.compile(
    r"^phases\.(\d+)\.atoms\.\d+\.(?:biso|adp\.\d+|u11|u22|u33|u12|u13|u23)$")


def _displacement_columns(table: ParameterTable,
                          reach: dict[str, list[str]]) -> dict[int, list[str]]:
    """Per phase, the free columns that move its displacement parameters only.

    **All, never any; columns, never names** — :func:`_only_moves`' two rules
    for the same reason.  A column driving two phases' B through one
    ``vars.B`` has a direction neither phase's scale can imitate unless both
    sit on one d-spacing, so it is never held for one phase's ridge, and a
    variable is dropped before the test, being an entry the forward model
    never reads.
    """
    out: dict[int, list[str]] = {}
    for col in table.free_paths:
        moved = [p for p in reach.get(col, [col]) if not is_variable_path(p)]
        if not moved:
            continue
        phases = set()
        for p in moved:
            m = _DISPLACEMENT_PATH.match(p)
            if m is None:
                break
            phases.add(int(m.group(1)))
        else:
            if len(phases) == 1:
                out.setdefault(phases.pop(), []).append(col)
    return out


def _own_scale_is_free(reach: dict[str, list[str]], ip: int) -> bool:
    """Whether some free column moves phase ``ip``'s scale and nothing else.

    The ridge is a pair of columns, so it needs the scale's as well as the
    displacement's.  With the scale held, B is measured against the one
    intensity the data gives, and holding it would freeze a determined
    parameter.  A scale shared with another phase through a variable is a
    column that phase moves too, so it is not one the displacement column can
    imitate, and it does not count.
    """
    want = [f"phases.{ip}.scale"]
    return any([p for p in moved if not is_variable_path(p)] == want
               for moved in reach.values())


def _scale_b_separation(model: CompiledModel, table: ParameterTable
                       ) -> dict[int, float]:
    """Per phase whose scale and displacement both refine, how far the scale's
    column sits from the span of its displacement columns: the sine of the
    angle between the column and that span (WP-1534).

    A phase's intensity is ``scale · exp(−2B·s²)`` times terms neither
    parameter touches, with s = sinθ/λ = 1/(2d) and the isotropic
    Debye-Waller factor T = exp(−B·s²) of International Tables Vol. C
    (Prince, 2004).  Where every reflection of the phase in the fitted range
    sits at one d-spacing, ln(scale) − 2B·s² is one coordinate, and the two
    columns are one direction — issue #204's walk of bcc Fe to B = −165 Å² on
    a 25–50° scan, scale and B moving together at an Rwp agreeing to eleven
    figures.

    **One d-spacing is the smallest case of a wider one.**  A displacement
    parameter changes peak heights and never peak shapes, so every
    displacement column lies in the span of the phase's reflection profiles
    in range, and so does the scale's.  Where the phase has more free
    displacement columns than that span has room for beside the scale, some
    combination of them imitates the scale exactly: fluorite on 25–33° Cu Kα
    has two reflections, (111) and (200), against B(Ca) and B(F), and an
    unbounded fit walked them to +99 and −111 Å² and the phase to 0.0 wt%
    (weighed 1.36; WP-1534's round-robin measurement).  Stepping every B
    together could not see it, since the uniform direction alone is separable
    there.  So the question is asked of the whole block.  A degeneracy among
    the displacement columns alone, with the scale outside it, leaves the
    fraction measured and is not this function's (WP-1535's).

    ``a`` is the weighted component ``y_p/σ`` (the scale's column, up to a
    factor) and each displacement column its change when that one column of
    θ moves by :data:`SCALE_B_STEP`.  The answer is the residual of the
    unit ``a`` after least squares onto the unit displacement columns, which
    for one column is ``|b − (a·b/a·a)·a| / (|a|·|b|)``.  The least squares
    is numpy's at its default cut, so the span carries no tolerance of this
    package's.  Read at the values the stage starts from, on the frozen
    reflection list, like every other per-stage freeze.  It reads the
    intensity the phase actually puts in the data, so it needs no tolerance
    on d and is not fooled by a reflection whose |F|² vanishes by site
    symmetry, which a count of distinct d-spacings would be.

    A phase is measured only where the question exists: Rietveld mode (Le
    Bail and Pawley force-fix every displacement path), a free column moving
    its displacement paths alone (:func:`_displacement_columns`), its own
    scale free (:func:`_own_scale_is_free`), and a nonzero component.  Every
    other phase is absent from the answer, never 1.0 or 0.0.  An anisotropic
    site's ADP DOFs are columns like any other.
    """
    return _scale_b_probe(model, table)[0]


def _column_separation(scales: list[np.ndarray], columns: list[np.ndarray]
                       ) -> float | None:
    """The sine of the smallest angle between the span of ``scales`` and the
    span of ``columns``, every vector taken at unit length
    (:func:`_scale_b_separation`), or ``None`` where either set is all zero.

    ``scales`` are one phase's scale columns: one in a single fit, one per
    pattern in a joint fit, where each lives on its own pattern's rows and
    so they are orthonormal once unit.  Each is projected off the span of
    ``columns`` by least squares at numpy's default cut, and the answer is the
    smallest singular value of what is left.  For one scale column that is
    its distance from the span.
    """
    unit_a = [a / n for a in scales if (n := float(np.linalg.norm(a))) > 0.0]
    unit_b = [c / n for c in columns if (n := float(np.linalg.norm(c))) > 0.0]
    if not (unit_a and unit_b):
        return None
    span = np.column_stack(unit_b)
    a = np.column_stack(unit_a)
    rest = a - span @ lapack.lstsq(span, a, rcond=None)[0]
    return float(lapack.svd(rest, compute_uv=False)[-1])


def _scale_b_probe(model: CompiledModel, table: ParameterTable,
                   phases: set[int] | None = None
                   ) -> tuple[dict[int, float], dict[str, list[str]],
                              dict[int, list[str]]]:
    """:func:`_scale_b_separation`, with the column reach and the
    displacement columns it read, so a caller holding on the answer does not
    read **C** again; ``phases`` limits the question to those phases."""
    if model.mode != "rietveld":
        return {}, {}, {}
    reach = table.column_reach()
    columns = _displacement_columns(table, reach)
    if phases is not None:
        columns = {ip: c for ip, c in columns.items() if ip in phases}
    if not columns:
        return {}, reach, columns
    theta = table.x0()
    values = table.decode(theta)
    index = {p: k for k, p in enumerate(table.free_paths)}
    sigma = np.asarray(model.sigma, dtype=np.float64)
    out: dict[int, float] = {}
    for ip in sorted(columns):
        if not _own_scale_is_free(reach, ip):
            continue
        a = np.asarray(model.phase_component(ip, values), dtype=np.float64) / sigma
        stepped = []
        for col in columns[ip]:
            th = theta.copy()
            th[index[col]] += SCALE_B_STEP
            stepped.append(np.asarray(model.phase_component(ip, table.decode(th)),
                                      dtype=np.float64) / sigma - a)
        r = _column_separation([a], stepped)
        if r is not None:
            out[ip] = r
    return out, reach, columns


def _hold_scale_b_ridges(model: CompiledModel, table: ParameterTable,
                         phases: set[int] | None = None
                         ) -> tuple[list[str], dict[str, list[str]],
                                    dict[int, float]]:
    """Hold every phase's displacement columns where :func:`_scale_b_separation`
    is under :data:`SCALE_B_SEPARATION_FLOOR`.

    Returns what it held, the held columns' reach (read while they are still
    columns, :func:`_reach_beyond_self`), and the separation of every phase it
    held for — the record ``StageResult.scale_b_held`` carries.  The phase's
    scale is never held: it is the half of the pair the data does measure,
    the phase's one intensity, and holding B leaves it measuring exactly that.
    ``phases`` limits the test to those phases (a release inside the stage).
    """
    separation, reach, columns = _scale_b_probe(model, table, phases)
    ridged = {ip: r for ip, r in separation.items()
              if r < SCALE_B_SEPARATION_FLOOR}
    if not ridged:
        return [], {}, {}
    held = [c for ip in sorted(ridged) for c in columns.get(ip, [])]
    held_reach = _reach_beyond_self(table, held, reach)
    table.set_vary(held, False)
    return held, held_reach, ridged


#: What a pattern sees of the peak widths (``CompiledModel._width_block``): per
#: angular term, the instrument coefficient, the specimen widths that add to it,
#: and whether the hold may take the instrument side.  Γ_G² = U·tan²θ + V·tanθ +
#: W + ``gauss_size``/cos²θ + ``gauss_strain``·tan²θ, and 1/cos²θ = 1 + tan²θ, so
#: ``gauss_size`` adds to the tan²θ and the constant terms; Γ_L = (X +
#: ``lor_size``)/cosθ + (Y + ``lor_strain``)·tanθ.  A joint fit's λ factors on
#: the size terms (WP-1131) are in **C**, so the test below reads them without
#: naming them.
#:
#: **W is never held.**  It is the constant width every fit needs and has no
#: specimen twin of its own: with U and W free beside ``gauss_size``,
#: (δU, δW, δsize) = (−1, −1, 1) is flat, and holding U alone removes it, since
#: δW + δsize·(1 + tan²θ) = 0 at every angle forces both to zero.  W's total
#: stays a row of the test, so a held W pins the size and nothing is held.
#: Holding W as well moved three acceptance answers (the generality judge,
#: WP-2002 9th session).  Holding it only on the triple W, ``gauss_size`` and
#: ``gauss_strain`` still moved the cpd-1 chain and the standards' diagnostics
#: (WP-2219), so that flat direction is left to the covariance, where its
#: three parameters have no esd.
WIDTH_TERMS: tuple[tuple[str, tuple[str, ...], bool], ...] = (
    ("instrument.profile.u", ("gauss_strain", "gauss_size"), True),  # tan²θ in Γ_G²
    ("instrument.profile.w", ("gauss_size",), False),                # 1 in Γ_G²
    ("instrument.profile.x", ("lor_size",), True),                   # 1/cosθ in Γ_L
    ("instrument.profile.y", ("lor_strain",), True),                 # tanθ in Γ_L
)


def _width_twin_flats(parts: list[tuple[ParameterTable, np.ndarray, set[int]]],
                      n_columns: int) -> dict[int, list[int]]:
    """The instrument width columns on a flat direction with specimen widths
    (:data:`WIDTH_TERMS`), each with the specimen columns it pairs with.

    ``parts`` holds one ``(table, col_map, unseen)`` per pattern: the table,
    the θ column each of its free columns is (the identity for a single fit),
    and the phases its data cannot see.  Columns are θ indices.

    **Columns, never names** (WP-1342), and exact.  Each seen phase of each
    pattern sees one total per angular term, so a move of the free columns is
    flat when it changes none of those totals and no other entry.  That is the
    null space of a matrix read off **C**, so a tie, a ``vars.X`` and a joint
    fit's λ factor all enter as coefficients.  A width a formula sets enters by
    its slope at the stage's start (``ParameterTable.finite_slopes``).  The pairs U with
    ``gauss_strain``, X with ``lor_size`` and Y with ``lor_strain`` are flat
    this way, and ``gauss_size`` with U and W together, of which only U is
    held (:data:`WIDTH_TERMS`).  Two consequences follow without a rule of
    their own.
    One seen phase whose specimen width is held pins the instrument term for
    every phase, so nothing is flat.  A pattern whose instrument width is held
    pins the shared specimen width, and every other pattern's instrument width
    with it.  An unseen phase's totals are left out, because its peaks pin
    nothing; its own columns are the support hold's.

    A free Stephens block (``Phase.microstrain``) locks ``lor_strain`` and
    takes its place as Y's twin.  The block's isotropic direction is Y's
    exactly at the seed (``Stage.strain_seed``) and only near it once the
    strain turns anisotropic, so this one pair is held by rule rather than
    by the null space.  At the seed the first steps would face an exactly
    singular pair, and FullProf's shipped Stephens example holds its tanθ
    Lorentzian term while refining the block (``docs/practice.md``).  It also
    keeps an isotropic fit and its Stephens rival on the same instrument
    parameters (``tests/test_acceptance_stephens.py``).  A block that is
    present and held pins Y like a held ``lor_strain``.
    """
    def row(C, col_map: np.ndarray, i: int) -> np.ndarray:
        out = np.zeros(n_columns, dtype=np.float64)
        sl = slice(C.indptr[i], C.indptr[i + 1])
        np.add.at(out, col_map[C.indices[sl]], C.data[sl])
        return out

    sums: list[np.ndarray] = []
    couples: list[tuple[set[int], set[int]]] = []
    # the instrument columns the hold may take: W's total is a row, never a hold
    holdable: set[int] = set()
    families: list[set[int]] = []
    # C itself on a table with no derived row
    Cs = [table.finite_slopes(table.x0()).tocsr() for table, _, _ in parts]
    for (table, col_map, unseen), C in zip(parts, Cs, strict=True):
        pos = table._paths
        family: set[int] = set()
        families.append(family)
        for inst, names, may_hold in WIDTH_TERMS:
            i_inst = pos.get(inst)
            if i_inst is None:
                continue
            family.add(i_inst)
            r_inst = row(C, col_map, i_inst)
            if may_hold:
                holdable.update(np.flatnonzero(r_inst).tolist())
            ip = 0
            while f"phases.{ip}.scale" in pos:
                idx = [pos[f"phases.{ip}.{n}"] for n in names
                       if f"phases.{ip}.{n}" in pos]
                family.update(idx)
                block = (_stephens_block(pos, ip) if "lor_strain" in names
                         else [])
                r_block = sum((np.abs(row(C, col_map, i)) for i in block),
                              np.zeros(n_columns))
                family.update(block)
                if ip not in unseen and r_block.any():
                    # a free Stephens block is Y's twin: no total pins Y
                    couples.append((set(np.flatnonzero(r_inst).tolist()),
                                    set(np.flatnonzero(r_block).tolist())))
                elif ip not in unseen:
                    r_phase = sum((row(C, col_map, i) for i in idx),
                                  np.zeros(n_columns))
                    sums.append(r_inst + r_phase)
                    couples.append((set(np.flatnonzero(r_inst).tolist()),
                                    set(np.flatnonzero(r_phase).tolist())))
                ip += 1
    inst_cols = set().union(*(a for a, _ in couples))
    if not inst_cols & holdable:
        return {}
    # the columns a family entry reaches; a move of any other is no twin's
    cand = sorted(inst_cols.union(*(b for _, b in couples)))
    in_cand = np.zeros(n_columns, dtype=bool)
    in_cand[cand] = True
    # every other entry those columns move must stay still too: a column
    # driving a twin and a cell is pinned by the cell.  A variable's own entry
    # is dropped first (WP-1342): no model reads it, so it pins nothing
    others = []
    for (table, col_map, _), family, C in zip(parts, families, Cs, strict=True):
        touched = np.flatnonzero(in_cand[col_map])
        for i in np.unique(C[:, touched].nonzero()[0]):
            if int(i) not in family and not is_variable_path(table.entries[i].path):
                others.append(row(C, col_map, int(i)))
    A = np.array([r[cand] for r in (*sums, *others) if r[cand].any()],
                 dtype=np.float64).reshape(-1, len(cand))
    if A.shape[0]:
        _, s, vt = lapack.svd(A)
        rank = int(np.sum(s > s[0] * len(cand) * np.finfo(np.float64).eps))
        null = vt[rank:].T
    else:
        null = np.eye(len(cand))
    on_flat = {c for c, r in zip(cand, null, strict=True)
               if r.size and np.abs(r).max() > 1e-8}
    out: dict[int, list[int]] = {}
    for c in sorted(inst_cols & holdable & on_flat):
        twins = {k for a, b in couples if c in a
                 for k in b if k in on_flat and k not in inst_cols}
        if twins:
            out[c] = sorted(twins)
    return out


def _stephens_block(pos: dict[str, int], ip: int) -> list[int]:
    """The entry indices of phase ``ip``'s Stephens block, its DOFs and the
    S_HKL they drive, empty without a block."""
    prefix = f"phases.{ip}.microstrain."
    return [i for p, i in pos.items() if p.startswith(prefix)]


def _hold_width_twins(table: ParameterTable, unseen: set[int]
                      ) -> tuple[list[str], dict[str, list[str]],
                                 dict[str, list[str]]]:
    """Hold every instrument width column :func:`_width_twin_flats` puts on a
    flat direction with a free specimen twin (WP-2002).

    Returns the held columns, their reach (:func:`_reach_beyond_self`) and,
    per held column, the twin columns it pairs with — the record
    ``StageResult.width_twins_held`` carries.  The instrument half is the one
    held because every program that separates the two does it by fixing the
    instrument from a standard (``docs/practice.md`` § Instrument and
    specimen widths refined together), and the specimen value is then the
    width the instrument does not account for.
    """
    names = table.free_paths
    flats = _width_twin_flats([(table, np.arange(len(names)), unseen)],
                              len(names))
    if not flats:
        return [], {}, {}
    held = [names[c] for c in flats]
    reach = _reach_beyond_self(table, held)
    table.set_vary(held, False)
    return held, reach, {names[c]: [names[k] for k in ks]
                         for c, ks in flats.items()}


# ``MOMENT_DIRECTION_SUPPORT`` is defined in
# :mod:`rietx.crystallography.magnetic.moments` (imported at the top of this
# module), because the solver's stationary-angle test reads it as well and
# ``optimize`` may not import ``refine``.  Its comment there says how the
# hold below and that test relate.

#: **A finite rotation, and that is the whole point.**  0.1 rad ≈ 5.7°.
#:
#: A derivative-scale step (1e-6) does not answer the question this probe is
#: asking.  The intensity as a function of a moment's azimuth is *stationary*
#: at every direction the symmetry fixes (and at one the powder average cannot
#: tell from its mirror image), so its first derivative vanishes
#: there even when the angle is perfectly well determined — measured on
#: Cr₂WO₆ at 4 K, where a 1e-6 step reads 5e-7 of the modulus's response with
#: the moment along **a** and 1e0 with it at 45° to a.  A first-derivative
#: probe would have held a determined direction sitting at its own optimum and
#: reported it as something the powder could not see, which is the one thing
#: this rung must not do.  A finite rotation reads the *curvature* as well, so
#: "flat here" and "flat everywhere" stop looking alike.
#:
#: The modulus is probed by the displacement the same rotation produces —
#: μ → μ + 0.1·|μ| — so the ratio is "does moving the moment sideways matter,
#: compared to moving it lengthwise by as much".
MOMENT_PROBE_ANGLE_RAD = 0.1

#: Purity cut (issue #278) deciding which of a magnetic phase's reflections
#: draw on the nuclear tick row and which on its own "(magnetic)" row, by the
#: magnetic fraction p²⟨|F_⊥|²⟩ / (⟨|F_N|²⟩ + p²⟨|F_⊥|²⟩): a reflection at or
#: above ``1 - MAGNETIC_TICK_PURITY`` is magnetic, at or below it is nuclear,
#: and one in between draws on **neither** row rather than picking a side
#: arbitrarily.  ``CompiledPhase.nuclear_mask`` alone is not enough: it is
#: exact for a k = 0 magnetic space group's own absences, but on a k != 0
#: supercell the strongest magnetic reflections sit in the child group's own
#: reflection list with the mask at 1.0 and an identically-zero ⟨|F_N|²⟩ (the
#: nuclear atoms still carry the parent's translation) — a classifier reading
#: the mask alone would draw those on the nuclear row.
MAGNETIC_TICK_PURITY = 0.05


#: Generic test directions for :func:`_flat_rotation_axis`, on the frame's
#: coefficient sphere.  Fixed rather than random so two runs of one stage hold
#: the same thing, and chosen on no symmetry element of any lattice — none on
#: an axis, a face diagonal or a body diagonal — so a rotation that is trivial
#: at one of them (about the direction itself) is not trivial at the others.
_FLAT_AXIS_TEST_DIRECTIONS = np.array([[0.48, 0.36, 0.80],
                                       [-0.64, 0.60, 0.48]])


def _direction(theta: float, phi: float) -> np.ndarray:
    """Unit coefficient vector of an n = 3 frame at polar θ, azimuth φ."""
    st = math.sin(theta)
    return np.array([st * math.cos(phi), st * math.sin(phi), math.cos(theta)])


def _angles(s: np.ndarray) -> tuple[float, float]:
    """(θ, φ) of a unit coefficient vector — the inverse of :func:`_direction`."""
    return (float(np.arccos(np.clip(s[2], -1.0, 1.0))),
            float(np.arctan2(s[1], s[0])))


def _rotate(s: np.ndarray, axis: np.ndarray, angle: float) -> np.ndarray:
    """``s`` turned by ``angle`` about the unit ``axis``.

    Rodrigues' rotation formula (Rodrigues, O., 1840, *J. Math. Pures Appl.*
    **5**, 380): v cos α + (k × v) sin α + k (k·v)(1 − cos α).
    """
    c, sn = math.cos(angle), math.sin(angle)
    return (s * c + np.cross(axis, s) * sn
            + axis * float(axis @ s) * (1.0 - c))


def _flat_rotation_axis(model: CompiledModel, values: dict[str, float],
                        base: str) -> np.ndarray | None:
    """The axis a three-DOF moment can turn about unseen, or ``None`` (#599).

    The per-column test in :func:`_flat_moment_paths` asks whether the polar
    angle *or* the azimuth is flat, and that is the right question only when
    the frame's polar row lies along the axis the powder is uniaxial about.
    :func:`~rietx.crystallography.magnetic.moments.moment_frame` builds that
    row by Gram–Schmidt on the allowed basis, so on tetragonal and hexagonal
    axes it is **c** and the azimuth is the flat column; on rhombohedral axes
    the unique axis is [111], the row is not, and the flat rotation is a
    *combination* of the two angles that neither column owns.  Measured on
    R-3m:R (a = 4 Å, α = 70°): each column alone responds at order 1 of the
    modulus, the rotation about [111] at 4.8e-16, and the fit came back with
    esds on both angles and a ρ = +1.000 between them.

    **Rank, not columns.**  A rotation of the moment about a unit axis **u**
    moves it by **u** × **m**, so the first-order response to rotating about
    **u** is linear in **u**: three columns (rotations about the frame's own
    axes) span it.  A flat *axis* is a null vector of that 3-column block —
    but at a single direction the block always has one, **u** = **m** itself
    (a rotation that does nothing), and at a direction the symmetry fixes, or
    an even one of the powder average, it has more, because every first derivative vanishes at a stationary point
    (the reason :data:`MOMENT_PROBE_ANGLE_RAD` is finite).  So the block is
    stacked over the current direction *and* two generic ones
    (:data:`_FLAT_AXIS_TEST_DIRECTIONS`): a rotation trivial at one is not at
    the others, a stationary point at one is not at the others, and what is
    left null is a rotation the pattern does not see **wherever the moment
    points** — Shirane's uniaxial invariance (Shirane, G., 1959, *Acta
    Cryst.* **12**, 282), measured rather than derived, as the per-column
    probe is.

    **The SVD proposes, the finite rotation decides.**  The smallest right
    singular vector is a candidate only; it is held only when turning the
    moment about it by :data:`MOMENT_PROBE_ANGLE_RAD` each way, at every one
    of those directions, moves the pattern by no more than
    :data:`MOMENT_DIRECTION_SUPPORT` of what the same tip displacement of the
    modulus does — the per-column test's own floor and step, so a direction
    is held by one rule whichever way the frame happens to lie.

    ``values`` are decoded physical values; the moment's modulus is never
    moved, and a site at the floor returns ``None`` (the per-column test
    already holds every direction there).
    """
    mu = abs(values[f"{base}.dof0"])
    if mu <= 0.0:
        return None

    def evaluate(s: np.ndarray, modulus: float | None = None) -> np.ndarray:
        theta, phi = _angles(s)
        v = dict(values)
        v[f"{base}.dof1"], v[f"{base}.dof2"] = theta, phi
        if modulus is not None:
            v[f"{base}.dof0"] = modulus
        return np.asarray(model.evaluate(v), dtype=np.float64)

    current = _direction(values[f"{base}.dof1"], values[f"{base}.dof2"])
    tests = [current] + [t / np.linalg.norm(t)
                         for t in _FLAT_AXIS_TEST_DIRECTIONS]
    # the stationary-angle test's own step on the same quantity, an angle of
    # order one; the SVD only proposes, the finite turn below decides
    h = STATIONARY_ANGLE_STEP
    blocks = []
    for s in tests:
        cols = [(evaluate(_rotate(s, e, h)) - evaluate(_rotate(s, e, -h)))
                / (2.0 * h) for e in np.eye(3)]
        blocks.append(np.column_stack(cols))
    _, _, vt = lapack.svd(np.vstack(blocks), full_matrices=False)
    axis = vt[-1] / np.linalg.norm(vt[-1])
    signed = values[f"{base}.dof0"]
    for s in tests:
        y = evaluate(s)
        scale = float(np.linalg.norm(
            evaluate(s, signed + math.copysign(MOMENT_PROBE_ANGLE_RAD * mu,
                                               signed)) - y))
        if scale <= 0.0:
            return None
        # both senses of the turn, for the per-column probe's reason: a
        # one-sided turn can land on a mirror image of ``s`` and read flat
        for sign in (1.0, -1.0):
            turned = float(np.linalg.norm(
                evaluate(_rotate(s, axis, sign * MOMENT_PROBE_ANGLE_RAD)) - y))
            if turned > MOMENT_DIRECTION_SUPPORT * scale:
                return None
    return axis


def _onto_flat_meridian(model: CompiledModel, values: dict[str, float],
                        base: str, axis: np.ndarray
                        ) -> tuple[float, float] | None:
    """(θ, φ) of the moment turned about ``axis`` into the polar meridian.

    Holding one of two angles removes a flat *combination* from the problem
    only when the held column's own motion is that combination, and is a
    trap otherwise: with the azimuth held at an arbitrary value the polar
    angle sweeps a great circle that need not come within the measured angle
    of the axis at all.  So the moment is first turned about the flat axis —
    a move the data cannot see, which is what makes it flat — until it lies
    in the plane of the axis and the frame's polar row.  There the azimuth's
    tangent is **u** × **m**, the flat rotation exactly, and the polar angle
    sweeps the great circle *through* the axis, so it reaches every angle to
    it: the frame now refines what the P4/mmm frame refines, the modulus and
    the angle to the unique axis, offset by the axis's own polar angle.

    Of the two points on that circle the one farther from the frame's pole
    is taken, so the azimuth stays defined.  The construction is elementary
    spherical geometry — the cone of half-angle ψ about **u** meets the great
    circle through **u** and the pole at the two points cos ψ **u** ± sin ψ
    **v̂**, **v̂** the unit in-plane normal to **u** — and the turn reaching
    it is a rotation about **u** (:func:`_rotate`); that the turn is unseen
    is Shirane's uniaxial invariance (*Acta Cryst.* **12**, 282, 1959),
    which this function does not assume but measures against the floor.  ``None`` when the axis already
    is the pole (nothing to turn) or the turned moment does not reproduce the
    pattern to the same floor — the rotation is then left undone and the
    caller holds the azimuth where it is.
    """
    pole = np.array([0.0, 0.0, 1.0])
    s = _direction(values[f"{base}.dof1"], values[f"{base}.dof2"])
    u = axis if float(axis @ s) >= 0.0 else -axis
    v = pole - float(pole @ u) * u
    if np.linalg.norm(v) <= 1e-9:
        return None
    v = v / np.linalg.norm(v)
    cos_psi = float(np.clip(u @ s, -1.0, 1.0))
    sin_psi = math.sqrt(max(1.0 - cos_psi ** 2, 0.0))
    turned = max((cos_psi * u + sign * sin_psi * v for sign in (1.0, -1.0)),
                 key=lambda t: float(np.hypot(t[0], t[1])))
    theta, phi = _angles(turned)
    mu = abs(values[f"{base}.dof0"])
    signed = values[f"{base}.dof0"]
    v0 = dict(values)
    y = np.asarray(model.evaluate(v0), dtype=np.float64)
    v1 = dict(values)
    v1[f"{base}.dof1"], v1[f"{base}.dof2"] = theta, phi
    v2 = dict(values)
    v2[f"{base}.dof0"] = signed + math.copysign(MOMENT_PROBE_ANGLE_RAD * mu,
                                                signed)
    scale = float(np.linalg.norm(np.asarray(model.evaluate(v2)) - y))
    moved = float(np.linalg.norm(np.asarray(model.evaluate(v1)) - y))
    if scale <= 0.0 or moved > MOMENT_DIRECTION_SUPPORT * scale:
        return None
    return theta, phi


def _flat_moment_scan(model: CompiledModel, table: ParameterTable,
                      candidates: list[str] | None = None, *,
                      through_variables: bool = True
                      ) -> tuple[list[str], dict[str, np.ndarray]]:
    """:func:`_flat_moment_paths`, with the flat axis of every site whose
    flat direction is a combination (#599) — ``{site base: axis}``, the axis
    in the site's frame coefficients — for :func:`_hold_flat_moments`, which
    turns the moment onto it before holding.

    **Columns, read through their reach** (WP-1342, the #1576 Q6 hold fix,
    ruled by Mike 2026-11-18).  The answer is the *columns* to hold, and a
    column is asked about by what it moves (:meth:`ParameterTable.entry_reach`,
    which answers for a held candidate too), never by its name, so a caller's
    ``vars.X`` driving an angle is seen.  WP-1342's three rules: a column is
    a direction column only when **all** it moves is moment angles, and flat
    only when every one of them is; a **variable is dropped** from its own
    reach before the test, since the forward model never reads one; and the
    record takes the column, its reach beside it (:func:`_hold_flat_moments`).
    Before, a ``vars.phi`` tied to the azimuth hid the combination: nothing
    was held, the polar angle came back "stationary" on #599 at the truth's
    10.2° from [111], and the report named nothing unmeasured (the #1576 Q6 ruling).

    ``through_variables=False`` is the joint path's reading, by name, until
    its turn and records write through a variable as this path's do
    (:func:`_angle_writes`); a variable is then invisible here, as before.
    """
    reach = table.entry_reach() if through_variables else {}

    def moved(column: str) -> list[str]:
        return [p for p in reach.get(column, [column]) if not is_variable_path(p)]

    def is_angle(p: str) -> bool:
        return bool(_MOMENT_DOF.match(p)) and not p.endswith(".dof0")

    pool = list(table.free_paths if candidates is None else candidates)
    columns = {c: m for c in pool if (m := moved(c)) and all(map(is_angle, m))}
    paths = list(dict.fromkeys(p for m in columns.values() for p in m))
    if not paths:
        return [], {}
    values = table.decode(table.x0())
    y0 = np.asarray(model.evaluate(values), dtype=np.float64)

    def response(path: str, step: float) -> float:
        v = dict(values)
        v[path] = values[path] + step
        return float(np.linalg.norm(
            np.asarray(model.evaluate(v), dtype=np.float64) - y0))

    def column_flat(path: str) -> bool:
        modulus = path.rsplit(".dof", 1)[0] + ".dof0"
        mu = abs(values[modulus])
        # the same tip displacement both ways: a rotation by δφ moves the
        # moment by |μ|·δφ, so the modulus is probed by exactly that much
        scale = response(modulus, MOMENT_PROBE_ANGLE_RAD * max(mu, 1e-6))
        # **Both signs** (WP-1929).  The pattern is even about every direction
        # the symmetry fixes (and every one the powder average cannot tell
        # from its mirror image), so from a start 0.05 rad off one a +0.1 rad turn
        # lands on the start's mirror image and moves nothing.  That held a
        # determined angle, and the fit ended at χ² 20614.  A direction is flat
        # only when neither turn moves the pattern.
        return scale <= 0.0 or all(
            response(path, sign * MOMENT_PROBE_ANGLE_RAD)
            <= MOMENT_DIRECTION_SUPPORT * scale for sign in (1.0, -1.0))

    flat_paths = {p for p in paths if column_flat(p)}
    flat = [c for c, m in columns.items() if all(p in flat_paths for p in m)]
    # The combination (#599): a site whose two angles are both live — moved
    # by a free column or asked about — and neither flat on its own.  "Live"
    # rather than "asked about", because the release question passes only the
    # held azimuth, and whether it is still flat depends on the polar angle
    # being free beside it; one angle the caller holds already breaks the
    # combination, and the per-column answer above is then the whole answer.
    live = {p for c in (*table.free_paths, *pool) for p in moved(c)}
    axes: dict[str, np.ndarray] = {}
    for base in dict.fromkeys(p.rsplit(".", 1)[0] for p in paths):
        polar, azimuth = f"{base}.dof1", f"{base}.dof2"
        if (polar not in live or azimuth not in live
                or polar in flat_paths or azimuth in flat_paths
                or (polar not in paths and column_flat(polar))):
            continue
        axis = _flat_rotation_axis(model, values, base)
        if axis is None:
            continue
        axes[base] = axis
        # the azimuth's column, always: :func:`_hold_flat_moments` turns the
        # moment until the azimuth *is* the flat rotation, and a release asked
        # after it finds the moment still on that meridian.  A column moving
        # the azimuth and anything else is not held ("all, never any"): the
        # stationary-angle test's own guard then reads the rotation as free.
        # Nor is one whose turn cannot be written (review of #2271, item 2):
        # the hold and the turn read one test (:func:`_angle_source`), and a
        # polar angle no single entry sets would leave the azimuth held
        # unturned, #599's trap, unless the axis is the pole and no turn is
        # needed.
        writable = (_angle_source(table, polar, reach) is not None
                    or _axis_is_pole(axis))
        column = ((_azimuth_column(table, base, reach) if writable else None)
                  if through_variables else azimuth)
        if column in columns and column not in flat:
            flat.append(column)
    return flat, axes


def _angle_source(table: ParameterTable, path: str,
                  reach: dict[str, list[str]] | None = None
                  ) -> tuple[str, float, float] | None:
    """The one entry that sets a moment angle, as ``(source, c, const)`` with
    ``angle = c·source + const``, or ``None`` where no single entry does.

    The one test of "this entry drives the angle" that the hold
    (:func:`_azimuth_column`) and the turn (:func:`_angle_writes`) both read
    (review of #2271, item 2), so the hold never holds a column the turn
    cannot write through.  An untied angle is its own source.  A tied one is
    read through its **flattened** tie, as :meth:`ParameterTable.entry_reach`
    is, so a chain ``angle ← vars.phi ← vars.psi`` resolves to ``vars.psi``:
    the source is the one untied entry left with a nonzero coefficient, and
    only when it moves nothing else a model reads (variables dropped,
    WP-1342), so writing it moves only the moment.  An angle a formula sets
    has no such entry: it carries no tie, and a value written into it is
    overwritten from the formula's variables.
    """
    reach = table.entry_reach() if reach is None else reach
    if path not in reach:
        return None
    by_path = {e.path: e for e in table.entries}
    e = by_path[path]
    if path in table.derived_paths():
        return None
    if e.tie is None:
        return path, 1.0, 0.0
    terms, const = table._flatten(e.tie, (path,))
    summed: dict[int, float] = {}
    for j, coeff in terms:
        summed[j] = summed.get(j, 0.0) + coeff
    live = [(j, c) for j, c in summed.items() if c != 0.0]
    if len(live) != 1:
        return None
    source, coeff = table.entries[live[0][0]].path, live[0][1]
    if [p for p in reach.get(source, [source]) if not is_variable_path(p)] != [path]:
        return None
    return source, coeff, const


def _axis_is_pole(axis: np.ndarray) -> bool:
    """Whether a flat axis is the frame's polar row, where the azimuth is the
    flat rotation already and :func:`_onto_flat_meridian` has nothing to turn
    (its own test, the in-plane normal's length)."""
    u = np.asarray(axis, dtype=np.float64)
    pole = np.array([0.0, 0.0, 1.0])
    return bool(np.linalg.norm(pole - float(pole @ u) * u) <= 1e-9)


def _azimuth_column(table: ParameterTable, base: str,
                    reach: dict[str, list[str]] | None = None) -> str | None:
    """The entry whose column moves a site's azimuth and nothing else a
    model reads (WP-1342), or ``None``: the azimuth itself when nothing
    drives it, else the one entry that drives it — a caller's ``vars.X`` —
    when that entry moves no other model path (:func:`_angle_source`)."""
    source = _angle_source(table, f"{base}.dof2", reach)
    return None if source is None else source[0]


def _angle_writes(table: ParameterTable, targets: dict[str, float]
                  ) -> dict[str, float] | None:
    """The entry values that put each moment angle in ``targets`` at its
    target, or ``None`` where one cannot be written.

    Each angle is written through its :func:`_angle_source`: an untied angle
    as itself, a tied one through the one untied entry its flattened tie
    reads — the #599 turn of an angle a caller's ``vars.X`` drives (#1576
    Q6), a chain of variables included — when that entry moves nothing else
    a model reads, so the turn moves only the moment.  Anything else
    declines, and the caller leaves the site unturned.
    """
    reach = table.entry_reach()
    writes: dict[str, float] = {}
    for path, target in targets.items():
        found = _angle_source(table, path, reach)
        if found is None:
            return None
        source, coeff, const = found
        writes[source] = (target - const) / coeff
    return writes


#: |u × s| above which a site's flat rotation moves its moment direction s at a
#: stationary-angle round's point (#1576 Q6): the guard's floor
#: (:func:`_flat_rotation_checks`).  On the axis the rotation does nothing,
#: and a column moving the moment by less than this share of its own turn is
#: one the stationary test itself calls vanished, so the value is that
#: test's response floor, :data:`MOMENT_DIRECTION_SUPPORT`, read as a share
#: of the rotation rather than of the pattern.  Measured on the R-3m:R #599
#: fixture: 7.0e-9 to 9.2e-9 on every verdict on [111], 0.3 to 0.68 at every
#: wrong one (with simulated NiO on R-3m:R).
FLAT_ROTATION_MOVE_FLOOR = MOMENT_DIRECTION_SUPPORT

#: How far below 1 the overlap may read and the flat rotation still count as
#: lying in the free angles' span (#1576 Q6, ruled "overlap = 1 to roundoff").
#: The overlap is a geometric 0-or-1 quantity: with both angles of a site
#: free their tangents span the whole tangent plane, which holds every
#: rotation's tangent, so it is 1 to the roundoff of a 3 × 2 SVD; with the
#: azimuth held after the hold's turn it is the polar tangent's share of the
#: flat rotation, 0 at the turned point.  Measured: every wrong verdict
#: 1 − overlap ≤ 1.4e-13 (#599 and simulated NiO on R-3m:R); every right one
#: overlap ≤ 0.594.  A cut at 0.5 fired on 5 of 12
#: right verdicts on simulated NiO at 90° to the axis.
FLAT_ROTATION_SPAN_TOL = 1e-9


def _angle_tangents(theta: float, phi: float) -> dict[str, np.ndarray]:
    """∂s/∂θ and ∂s/∂φ of :func:`_direction` — the polar and azimuth
    columns' own motion of the unit direction on the coefficient sphere."""
    ct, st = math.cos(theta), math.sin(theta)
    cp, sp = math.cos(phi), math.sin(phi)
    return {"dof1": np.array([ct * cp, ct * sp, -st]),
            "dof2": np.array([-st * sp, st * cp, 0.0])}


def _flat_rotation_checks(model: CompiledModel, table: ParameterTable,
                          x: np.ndarray, tests):
    """The stationary-angle test's own flat-rotation guard (#1576 Q6, ruled by
    Mike 2026-11-18): ``tests`` with :attr:`MomentAngleTest.flat_rotation`
    filled on every round that passed.

    The test reads a vanishing column as a direction the pattern is even
    about.  On a uniaxial site whose flat rotation (Shirane, G., 1959, *Acta
    Cryst.* **12**, 282) lies in the
    span of the free angles, a column also vanishes where sliding along that
    rotation is tangent to the cone about the axis: the trap of #599, 27.84°
    from [111], which the hold's turn removes.  The hold acts only on angles
    the stage frees, so a caller's hold, ``turn_off``, a plan leaving the
    azimuth out, or a variable driving an angle reach the test with the
    rotation still free (measured on five caller paths for the ruling).

    At each passing round's point (its ``stationary_at``, the rest at ``x``),
    for each three-DOF site the round's columns move: the hold's own probe
    (:func:`_flat_rotation_axis`) finds the axis u; ``sin_psi`` is |u × s|;
    ``overlap`` is the unit tangent u × s / |u × s| projected on the span of
    the free columns' own tangents, each Σ c·∂s/∂angle over the site's two
    angles with c the column's coefficient on the angle
    (:meth:`ParameterTable.local_jacobian`), so a ``vars.X`` counts, and one
    column driving both angles counts once, along the combination it moves
    ("all, never any", WP-1342).  It fires when ``sin_psi`` exceeds
    :data:`FLAT_ROTATION_MOVE_FLOOR` and the overlap is within
    :data:`FLAT_ROTATION_SPAN_TOL` of 1.  A site with no flat axis is left
    out of the list.

    Nothing here moves a value, an esd or the covariance: the round stays
    zeroed, and its profile intervals are computed as before.  The record is
    what ``MOMENT_ANGLE_FLAT_ROTATION`` and the moment's note read.
    """
    from .schemas.results import FlatRotationCheck

    if not tests or not any(t.zeroed for t in tests):
        return tests
    free = list(table.free_paths)
    index = {p: i for i, p in enumerate(free)}
    reach = table.column_reach()

    def angles_moved(column: str) -> list[str]:
        return [p for p in reach.get(column, [column])
                if not is_variable_path(p) and _MOMENT_DOF.match(p)
                and not p.endswith(".dof0")]

    mover: dict[str, str] = {}
    for column in free:
        for p in angles_moved(column):
            mover.setdefault(p, column)
    frames = table.moment_frames()
    row = {e.path: i for i, e in enumerate(table.entries)}
    out = list(tests)
    for i, test in enumerate(tests):
        if not test.zeroed:
            continue
        xs = np.array(np.asarray(x)[:len(free)], dtype=np.float64)
        for p, v in test.stationary_at.items():
            if p in index:
                xs[index[p]] = v
        values = table.decode(xs)
        # ∂ entry / ∂ column at the round's point, one row per angle below
        jac = table.local_jacobian(xs).tocsr()
        bases = dict.fromkeys(p.rsplit(".", 1)[0] for c in test.paths
                              for p in angles_moved(c))
        checks = []
        for base in bases:
            polar, azimuth = f"{base}.dof1", f"{base}.dof2"
            if polar not in values or azimuth not in values:
                continue
            axis = _flat_rotation_axis(model, values, base)
            if axis is None:
                continue
            s = _direction(values[polar], values[azimuth])
            move = np.cross(axis, s)
            sin_psi = float(np.linalg.norm(move))
            tangents = _angle_tangents(values[polar], values[azimuth])
            # one tangent per free column, from its coefficients on the
            # site's two angles ("all, never any", WP-1342; review of #2271,
            # item 4): a column driving both angles moves the moment along
            # one combination of their tangents, never along both
            column_tangents = (
                np.outer(jac[row[polar]].toarray().ravel(), tangents["dof1"])
                + np.outer(jac[row[azimuth]].toarray().ravel(), tangents["dof2"]))
            span = [t for t in column_tangents if np.any(t)]
            overlap = 0.0
            if span and sin_psi > 0.0:
                u, sv, _ = lapack.svd(np.column_stack(span),
                                      full_matrices=False)
                basis = u[:, sv > 1e-12 * float(sv.max())]
                overlap = float(np.linalg.norm(basis.T @ (move / sin_psi)))
            checks.append(FlatRotationCheck(
                site=_site(base),
                axis=_axis_in_crystal_axes(axis, frames[_site(base)]),
                sin_psi=sin_psi, overlap=overlap,
                angles={polar: mover.get(polar), azimuth: mover.get(azimuth)},
                fired=bool(sin_psi > FLAT_ROTATION_MOVE_FLOOR
                           and 1.0 - overlap <= FLAT_ROTATION_SPAN_TOL)))
        out[i] = test.model_copy(update={"flat_rotation": checks})
    return out


def _flat_moment_paths(model: CompiledModel, table: ParameterTable,
                       candidates: list[str] | None = None) -> list[str]:
    """Moment **direction** DOFs the calculated pattern does not respond to.

    The rule WP-1327 takes from WP-1301, one object down: a direction the data
    cannot see is a flat direction, and holding it is cheaper and truer than
    letting it wander into a number with an esd.  What a powder cannot see of
    a moment is Shirane's result (Shirane, G., 1959, *Acta Cryst.* **12**,
    282) — a cubic collinear structure's direction entirely, a uniaxial
    one's azimuth — and it is *measured* here
    rather than derived from the symmetry, so a structure the classification
    does not anticipate is handled by the same rule.

    Two measurements, one floor.  Each angle column on its own, by a finite
    rotation; and, on a three-DOF site where neither column is flat, the
    rank of the angle block (:func:`_flat_rotation_axis`), because the flat
    rotation of a uniaxial structure is a column only when the frame's polar
    row happens to lie along the unique axis — on rhombohedral axes it does
    not (#599).  A flat combination is answered with the **azimuth**, which
    :func:`_hold_flat_moments` makes the flat rotation exactly before holding
    it.

    **The modulus is never held.**  It is the one direction that is not flat,
    and it is how a moment legitimately climbs out of the noise — exactly the
    argument that keeps a phase's own ``scale`` out of
    :func:`_unsupported_phase_paths`.  A modulus sitting at its floor makes
    every direction flat (|F_m|² ∝ m²), so the probe holds them all without
    needing a special case for it; what the *report* says about the modulus
    there is ``MomentEvidence.supported``.

    ``candidates`` defaults to the free paths.  Passing a held list asks the
    opposite question — which of these could now move — because the probe
    perturbs the decoded value dict directly rather than θ, and a moment DOF
    has no tie, so a held path is perturbable exactly as a free one is.
    """
    return _flat_moment_scan(model, table, candidates)[0]


def _turn_onto_meridians(model: CompiledModel, table: ParameterTable,
                         axes: dict[str, np.ndarray]) -> dict[str, list[float]]:
    """Turn each site in ``axes`` onto its flat meridian; returns the turned.

    The one place a flat combination's moment is turned (#599, review of
    #624 item 1), so every hold of one — at stage start, after a release at
    the answer, after a collapse — turns before it holds.  Writes into the
    table at its current values (:func:`_onto_flat_meridian` checks the turn
    against the floor there) and returns ``{site: flat axis}`` for the sites
    it actually turned, the axis in crystal-axis components (a unit vector
    in the magCIF unit-vector metric) — the record ``StageResult`` carries.
    A site whose turn did not reproduce the pattern is left where it was and
    is absent from the answer.
    """
    if not axes:
        return {}
    values = table.decode(table.x0())
    frames = table.moment_frames()
    by_path = {e.path: e for e in table.entries}
    turned: dict[str, list[float]] = {}
    for base, axis in axes.items():
        angles = _onto_flat_meridian(model, values, base, axis)
        if angles is None:
            continue
        # through a caller's variable where one drives an angle (#1576 Q6),
        # declined where the write would move anything but the moment
        writes = _angle_writes(table, dict(zip((f"{base}.dof1", f"{base}.dof2"),
                                               angles, strict=True)))
        if writes is None:
            continue
        for path, value in writes.items():
            by_path[path].value = value
        turned[_site(base)] = _axis_in_crystal_axes(axis, frames[_site(base)])
    table.refresh_ties()
    return turned


def _asks_moment_angle(free_paths: Iterable[str],
                       moment_held: Iterable[str],
                       reach: dict[str, list[str]] | None = None) -> bool:
    """Whether a stage's answer asks a moment-direction question: a moment
    angle DOF free, or held by the moment hold.

    With ``reach`` (:meth:`ParameterTable.entry_reach`) each column is read
    by what it moves, variables dropped, as :func:`_flat_moment_scan` reads
    it (WP-1342; review of #2271, item 3): a site whose angles are driven by
    ``vars.theta`` and ``vars.phi`` has no angle *name* free or held, yet the
    hold holds ``vars.phi`` and the answer asks about it.  Without it, the
    names, as the joint path reads them (``through_variables=False``).
    """
    def moved(column: str) -> list[str]:
        if reach is None:
            return [column]
        return [p for p in reach.get(column, [column]) if not is_variable_path(p)]

    return any(_MOMENT_DOF.match(p) and not p.endswith(".dof0")
               for c in (*free_paths, *moment_held) for p in moved(c))


def _reframe_at_answer(model: CompiledModel, table: ParameterTable,
                       moment_held: list[str]) -> list[str]:
    """The moment frames rebuilt at the answer's cell, before its questions.

    The frame is frozen per stage at the cell the stage started from
    (:mod:`~rietx.crystallography.magnetic.moments`, "The frame is frozen per
    stage"), and :func:`~rietx.crystallography.magnetic.scattering.magnetic_f2`
    reads the components through the live cell.  Once the stage moves a cell
    angle the frame is no longer orthonormal in that metric, so a turn on its
    coefficient sphere is not a rigid rotation of the moment.  The flat
    rotation of a uniaxial structure then reads as moving the pattern, and
    :func:`_flat_rotation_axis`'s finite turn fails its floor: on R-3m:R the
    residual grows by about 8e-3 of the modulus response per degree of α and
    crosses :data:`MOMENT_DIRECTION_SUPPORT` at about 1.2e-4°, so the
    release question let go of a hold the data still could not see, and the
    stage ended with a singular covariance along the flat rotation.

    So the answer's moment questions are asked in a frame rebuilt at the
    answer's cell (:meth:`ParameterTable.reframe_moments_at_values`, the
    stage-start reframe of #598 at the values the solve reached) and pushed to
    the stage's model.  The moment is unchanged and its DOFs are restated, so
    the solve's θ, Jacobian and covariance no longer describe the table: a
    frame rebuilt here is a reason to solve again, as a release is, and the
    caller does.  The modulus DOF is then |m| at the cell the stage hands on.
    Nothing moves where no cell angle moved (``_MOMENT_REFRAME_TOL``), so an
    orthogonal, tetragonal, hexagonal or cubic cell, and a stage that holds
    its angles, is bit-identical.  Returns the atom base paths reframed.
    """
    if not _asks_moment_angle(table.free_paths, moment_held, table.entry_reach()):
        return []
    moved = table.reframe_moments_at_values()
    if moved:
        table.push_moment_frames(model)
    return moved


def _site(base: str) -> str:
    """``phases.i.atoms.j`` of a moment DOF block ``phases.i.atoms.j.moment``
    — the key the frames and ``StageResult.moment_flat_axes`` use."""
    return base.removesuffix(".moment")


def _axis_in_crystal_axes(axis: np.ndarray, frame: np.ndarray) -> list[float]:
    """A frame-coefficient axis as crystal-axis components."""
    return [float(c) for c in np.asarray(axis) @ np.asarray(frame)]


def _axes_across_frames(axes: dict[str, np.ndarray],
                        before: tuple[Mapping[str, np.ndarray], Mapping[str, float]],
                        after: tuple[Mapping[str, np.ndarray], Mapping[str, float]]
                        ) -> dict[str, np.ndarray]:
    """Frame-coefficient axes taken in one frame, restated in another.

    ``before`` and ``after`` are each ``(moment_frames(), decoded values)``.
    A flat axis is a lattice direction (the [111] a rhombohedral cell is
    uniaxial about), and a frame-coefficient vector names it only in the frame
    it was taken in.  So a site whose frame was rebuilt between the scan and
    the turn (a restore that put its cell back,
    :meth:`ParameterTable.restore_stage_start`) has its axis carried across as
    that lattice direction: crystal-axis components divided by the old cell's
    lengths, multiplied by the new cell's, solved on the new frame's rows and
    normalised there (the frame is orthonormal in the unit metric of the cell
    it was built at).  Not the crystal-axis components alone, since those are
    components on unit vectors and move with the lengths: a supercell's
    lengths follow its parent's angle, and on NiO's R-3m:R child a restore
    that moved the child's α by 6e-3° moved b and c by 4e-5 relative, the
    components by 3e-5, and a turn about that axis missed the flat-direction
    floor.  A site whose frame did not change keeps its axis as it was, bit
    for bit.
    """
    frames0, values0 = before
    frames1, values1 = after
    out: dict[str, np.ndarray] = {}
    for base, axis in axes.items():
        site = _site(base)
        old, new = frames0[site], frames1[site]
        if np.array_equal(old, new):
            out[base] = axis
            continue
        cell = f"phases.{site.split('.')[1]}.cell."
        lengths0 = np.array([values0[cell + k] for k in "abc"], dtype=np.float64)
        lengths1 = np.array([values1[cell + k] for k in "abc"], dtype=np.float64)
        crystal = np.asarray(_axis_in_crystal_axes(axis, old)) / lengths0 * lengths1
        coefficients = np.linalg.solve(np.asarray(new, dtype=np.float64).T, crystal)
        out[base] = coefficients / np.linalg.norm(coefficients)
    return out


def _hold_flat_moments(model: CompiledModel, table: ParameterTable
                       ) -> tuple[list[str], dict[str, list[float]],
                                  dict[str, list[float]], dict[str, list[str]]]:
    """Apply :func:`_flat_moment_paths` to the table.

    Returns what it held, the flat axis (crystal-axis components) of every
    site held as a combination, which of those it turned
    (:func:`_turn_onto_meridians`) before holding their azimuth, and the held
    columns' reach (:func:`_reach_beyond_self`, read while they are still
    columns: a held ``vars.X`` names the angle it drove only there, WP-1342).
    """
    held, axes = _flat_moment_scan(model, table)
    frames = table.moment_frames()
    found = {_site(b): _axis_in_crystal_axes(a, frames[_site(b)])
             for b, a in axes.items()}
    turned = _turn_onto_meridians(model, table, axes)
    reach = _reach_beyond_self(table, held)
    if held:
        table.set_vary(held, False)
    return held, found, turned, reach


def _only_moves(reached: list[str], prefixes: tuple[str, ...],
                scales: tuple[str, ...] = (),
                peak_only: Callable[[str], bool] | None = None) -> bool:
    """Whether a column moves nothing but structural paths of these phases.

    **The rule is "all", never "any"**, and it is the flatness argument rather
    than a preference.  A column driving two phases' cells through one
    ``vars.X`` (WP-1119) has real gradient wherever *either* phase is visible,
    so it is not a flat direction and holding it would freeze something the
    data can see: measured on the two-phase fixture, holding a shared column
    left the present phase's cell at its 4.20 Å seed — 10 441 ppm from the
    truth, Rwp 0.9589 — against 4.156594 Å at −1 ppm and Rwp 0.0416 free.

    The phase's own ``scale`` excludes a column the same way and for
    :func:`_unsupported_phase_paths`' reason: it is the one direction that is
    not flat, and the only way a phase climbs back out of the noise.  Under a
    reach test that needs no special case beyond naming it — a column moving
    ``phases.1.scale`` moves something the data can see, exactly as one moving
    a supported phase's cell does.

    ``scales`` names the scales that *are* flat: those of a phase with no
    reflection in the fitted range (WP-1958, :func:`_lineless_phases`), whose
    column is identically zero at every value, so no climb is possible.

    **A variable is not a model parameter**, so it is dropped before the test
    rather than answered about.  A column's own entry is in its reach, and a
    caller's ``vars.X`` is an entry the forward model never reads — it reaches
    the pattern only through what it drives, which is the whole point of the
    namespace (:func:`~rietx.params.vector.is_variable_path`, the one authority
    for that distinction).  Left in, every tied column failed the test on its
    own name and nothing was ever held.

    A column left with no model path at all is **not** held: it moves nothing
    the data could see either way, so it is not a flat direction *of a phase*,
    and ``all()`` over nothing would hold it on a vacuous truth.

    ``peak_only`` is :func:`_peak_only_instrument_path` bound to the model,
    passed only when **every** phase is unseen (WP-2049).  An instrument entry
    the pattern reads through phase peaks alone is then as flat as the cells:
    a zero shift fitted to a blank frame read −0.0129 ± 0.0015° (8.7σ,
    truth 0.006°).
    """
    moved = [p for p in reached if not is_variable_path(p)]
    return bool(moved) and all(
        (p.startswith(prefixes) and (not p.endswith(".scale") or p in scales))
        or (peak_only is not None and peak_only(p))
        for p in moved)


def _peak_only_instrument_path(model: CompiledModel, path: str) -> bool:
    """Whether instrument entry ``path`` reaches the pattern only through the
    phases' reflections (WP-2049).

    The authority is :meth:`CompiledModel.scalar_chain_supported`: a path whose
    effect flows only through the per-peak position, width, shape and
    intensity, a claim ``_peak_chain_column`` verifies wherever it is used.  It
    already knows that a declared sharp peak (``Instrument.extra_components``)
    reads the polarisation and the line weights, so with one compiled those
    two stay free here.  The background and every extra component reach the
    pattern without a phase and are never peak-only.  An instrument row the
    chain does not claim (a TOF bank's calibration, say) stays free: the
    conservative answer, since a wrong hold freezes a measurement.
    """
    # The FCJ axial ratios (``forward.AXIAL_PATHS``) shape every phase
    # reflection and nothing else (``extra_peak_curve`` applies no FCJ), so
    # they reach the pattern through phase peaks alone.  Named here because
    # ``scalar_chain_supported`` leaves them out for a different reason: they
    # move the quadrature nodes, so their Jacobian column is not the per-peak
    # chain's.
    return path.startswith("instrument.") and (
        path in AXIAL_PATHS or model.scalar_chain_supported(path))


def _residual_is_noise(model: CompiledModel, table: ParameterTable) -> bool:
    """:func:`~rietx.optimize.statistics.residual_is_noise` of the fitted
    channels at the table's values.  A channel an excluded region removed is
    not in ``model.y_obs``, so it cannot read as structure.  One forward
    evaluation, spent only where every phase is already unseen."""
    y = np.asarray(model.evaluate(table.decode(table.x0())), dtype=np.float64)
    delta = (np.asarray(model.y_obs, dtype=np.float64) - y) / np.asarray(
        model.sigma, dtype=np.float64)
    return residual_is_noise(delta, count_free_parameters(model, table))


def _peak_columns_flat_at_answer(model: CompiledModel, table: ParameterTable,
                                 absent: set[int], lineless: set[int]) -> bool:
    """Whether the instrument's peak-only columns are flat at a stage's answer:
    every phase is unseen, and either none has a line in range, so the columns
    are identically zero, or the residual is noise and nothing is left for them
    to find (Hill & Flack's d ≥ Q).  A declined hold leaves d on the record: on
    ``RefinementResult.statistics`` beside N and P where the fit ended at that
    answer, and on the stage's history node
    (``HistoryNode.metrics.statistics``) where it went on to find the peaks."""
    return _every_phase_unseen(model, absent) and (
        _every_phase_unseen(model, lineless) or _residual_is_noise(model, table))


def _every_phase_unseen(model: CompiledModel, absent: set[int]) -> bool:
    """Whether ``absent`` holds every phase of ``model`` (and there is one)."""
    n = len(model.phases)
    return n > 0 and set(range(n)) <= absent


def _reach_beyond_self(table: ParameterTable, columns: list[str],
                       reach: dict[str, list[str]] | None = None
                       ) -> dict[str, list[str]]:
    """Per column, the entries it moves other than itself (WP-1342).

    The record half of a hold, and it must be read **before** ``set_vary``
    takes the column out of θ: a held column is no longer a column, so its
    reach is no longer a question the table can answer.

    Columns reaching only themselves are left out rather than mapped to an
    empty list, so the answer is the paths a reader could not have derived
    from :attr:`~rietx.schemas.results.StageResult.held` alone.
    """
    if not columns:
        return {}
    # a caller that has just read C for the same table hands it in
    reach = table.column_reach() if reach is None else reach
    out = {}
    for c in columns:
        other = [p for p in reach.get(c, [c]) if p != c]
        if other:
            out[c] = other
    return out


def _hold_unsupported_phases(model: CompiledModel, table: ParameterTable,
                             prior: np.ndarray | None = None,
                             seeded_phases: Iterable[int] = (), *,
                             sigma: float | None = PHASE_SUPPORT_SIGMA,
                             tried: Iterable[str] = (),
                             ) -> tuple[list[str], dict[str, list[str]], set[int]]:
    """Apply :func:`_unsupported_phase_paths`; returns what it held, its reach
    and the phases it judged unseen.

    The first two, because the reach is only readable while the columns are
    still free — see :func:`_reach_beyond_self`.  The third is what
    :func:`_hold_width_twins` leaves out: an unseen phase's peaks pin no
    instrument width.

    ``prior`` is the previous stage's :func:`_answer_significance` in a plan
    (WP-1523), read beside the screen: a phase under the threshold by either
    is held.  The screen alone frees a phase whose scale was fitted to noise
    whenever its conditional z passes while the marginal one does not, and
    the stage then chases the noise, collapses it, restores it and solves
    again.  A plan's free set only grows, so the marginal z here is no larger
    to first order.  Beside a Pawley phase a phase is held only when both
    call it unseen (:func:`_start_support`, WP-2062).

    The reading was taken where the previous answer stood, and three things
    can move a phase off it before this stage starts.  A stage seed writes a
    row (``Stage.seed``, ``Stage.strain_seed``), so the caller names the
    phases a seed reached in ``seeded_phases`` and their prior is dropped:
    a seeded scale would otherwise stay held on a reading from before the
    seed and pay the second solve this exists to remove.  A collapse puts
    the phase back where its stage started, after the reading was taken.
    ``reset_cell_runaway`` can put a cell back after a stage's last solve,
    whose Jacobian the reading used.  In the last two cases the phase stays held by a reading
    that the stage's own measurement called unseen, and a stale reading errs
    only towards holding, since the minimum is taken and the scale stays
    free for the release at the answer.

    Measured on seed 107 of #481's blank frame under ``mccusker_structural``:
    18 solves for 11 stages with the screen alone, 11 with the prior read.
    A significance hold never takes the scale (only a phase with no
    line in range has it held), so a phase that appears while this
    stage solves is released at its answer as before.  What it gives up is a
    second look with the phase's columns refining: a held phase is judged at
    its held values.  Over the WP's sweep that moved one weak real phase of
    64 fits from refined to held, at 2.46σ.

    ``sigma`` is the plan's ``phase_support_sigma`` (WP-2002, B1); ``None``
    measures nothing and holds only a phase with no line in range (WP-1958).
    """
    if sigma is None:
        held = _unsupported_phase_paths(model, table, sigma=None, tried=tried)
        reach = _reach_beyond_self(table, held)
        if held:
            table.set_vary(held, False)
        return held, reach, _lineless_phases(model)
    support = np.asarray(model.phase_support(table.decode(table.x0())),
                         dtype=np.float64)
    if prior is not None:
        # one plan, one structure: the two vectors index the same phases
        support = _start_support(support, prior, set(table.moving_paths),
                                 seeded_phases,
                                 beside_pawley=bool(_phases_beside_pawley(model, True)))
    held = _unsupported_phase_paths(model, table, support, sigma=sigma,
                                    tried=tried)
    reach = _reach_beyond_self(table, held)
    if held:
        table.set_vary(held, False)
    return held, reach, {ip for ip, z in enumerate(support) if z < sigma}


def _start_support(screen: np.ndarray, prior, moving: set[str],
                   seeded_phases, *, beside_pawley: bool = False) -> np.ndarray:
    """A stage's starting reading: the screen beside the previous answer's.

    The smaller of the two, as :func:`_hold_unsupported_phases` gives the
    reason, except for a phase whose scale this stage does not refine.  Its
    screen is read at the caller's stored scale, and the previous answer read
    it at the data's (WP-2320), so the prior stands alone: with the minimum,
    a real phase stored low was held at every start and released at every
    answer, a second solve per stage.  A seeded phase's prior is dropped
    (``inf``), and then the screen stands.

    **Beside a Pawley phase it is the larger**, so a phase is held at the start
    only when both call it unseen (WP-2062).  The prior there is marginal over
    the Pawley intensities, so it sees a mostly covered phase through its few
    clear lines alone.  While its cell is still off those lines miss their
    peaks, and the prior is low for a phase that is there.  A low prior then
    says that the phase is not found yet, and holding the cell on it is what
    stops the next stage finding it: 0.05 % off, 22 of 24 such fits kept the
    cell held to the end of ``mccusker_default``.  The screen says whether the
    phase's columns have a gradient to refine on, and the answer judges what
    they found.

    It has two costs, both on an absent phase whose scale the caller holds.
    It pays a second solve per stage, whether its lines are covered or in the
    clear.  And one stored at 93 % of what the Pawley phase draws, or at three
    times that, more often reads as seen at some answer and keeps its cell
    free: 14 and 16 of 32 such plans end held, against 18 and 32 with the
    smaller reading.  Asking for the larger only where freeing the intensities
    is what took the phase under the threshold removes the first cost for a
    phase in the clear, and it was measured and not taken: with the scale held
    at 2 % of the true one, 11 of 24 present phases then ended held, against 0.
    """
    if beside_pawley:
        prior = np.array(prior, dtype=np.float64)
        prior[list(seeded_phases)] = 0.0
        return np.maximum(np.asarray(screen, dtype=np.float64), prior)
    prior = np.array(prior, dtype=np.float64)
    prior[list(seeded_phases)] = np.inf
    out = np.minimum(np.asarray(screen, dtype=np.float64), prior)
    caller = [ip for ip in range(len(out))
              if f"phases.{ip}.scale" not in moving and np.isfinite(prior[ip])]
    out[caller] = prior[caller]
    return out


def _escaped_cell_paths(table: ParameterTable, start_values: dict[str, float]
                        ) -> list[str]:
    """The free cell parameters outside ``CELL_SAFETY_FRACTION`` /
    ``CELL_SAFETY_ANGLE_DEG`` of ``start_values``, the stage's own, in entry
    order.  :func:`reset_cell_runaway`'s test, kept apart so the joint runner
    can ask it of every pattern before it restores any of them."""
    escaped: list[str] = []
    free = set(table.free_paths)
    for e in table.entries:
        if e.path not in free:
            continue
        cell_name = _cell_parameter_name(e.path, phases=None)
        if cell_name is None:
            continue
        start = start_values.get(e.path)
        if start is None or not math.isfinite(start):
            continue
        lo, hi = cell_window(cell_name, start, -math.inf, math.inf,
                             path=e.path, fraction=CELL_SAFETY_FRACTION,
                             angle_deg=CELL_SAFETY_ANGLE_DEG)
        if not (lo <= e.value <= hi):
            escaped.append(e.path)
    return escaped


def _restore_phase_cells(table: ParameterTable, start_values: dict[str, float],
                         phases: Iterable[str], escaped: Iterable[str]
                         ) -> list[CellReset]:
    """Put every free cell parameter of ``phases`` (phase indices as they
    appear in a path) back at ``start_values``; one :class:`CellReset` each.

    The tied entries are refreshed off the restored sources, so a cubic ``b``
    and ``c`` follow ``a`` and a rhombohedral ``β``, ``γ`` follow ``α``.
    """
    phases, escaped = set(phases), set(escaped)
    if not phases:
        return []
    by_path = {e.path: e for e in table.entries}
    out: list[CellReset] = []
    for path in table.free_paths:
        parts = path.split(".")
        if (_cell_parameter_name(path, phases=None) is None
                or parts[1] not in phases
                or not math.isfinite(start_values.get(path, math.nan))):
            continue
        out.append(CellReset(path, float(by_path[path].value),
                             float(start_values[path]),
                             escaped=path in escaped))
        by_path[path].value = start_values[path]
    table.refresh_ties()
    return out


def reset_cell_runaway(table: ParameterTable, start_values: dict[str, float]
                       ) -> list[CellReset]:
    """Put back at ``start_values`` (the stage's own) the whole free cell of
    every phase whose free cell parameter left ``CELL_SAFETY_FRACTION`` /
    ``CELL_SAFETY_ANGLE_DEG`` of it; report each restored parameter as
    ``(path, solved_value, start_value)``.

    The caller holds what this restored for the rest of the stage and solves
    once more without it (WP-2002, B8, ruled 2026-10-19), through the same
    path a collapsing phase takes (WP-1301).  This function moves values
    only and never calls ``set_vary``, because the caller measures each
    phase's significance at the restored values before it decides which hold
    claims each path.  A refiner whose cell ran away puts it back and fixes
    it; a cell pulled to the window's edge, as this did before, was a value
    no fit produced, with esds from the runaway point.

    The **whole** free cell of the phase goes back, also a parameter that
    stayed inside its window: the parameters moved together, so one restored
    beside its partners' solved values is again a cell no fit produced.  The
    restored cell is the one the stage's own residual evaluated, so its volume
    is positive.

    Call this **after** ``table.commit(outcome.theta)``, on the committed
    ``Entry.value``\\ s, never as a bound the solver sees, which is the whole
    design (:data:`~rietx.params.vector.CELL_SAFETY_FRACTION`'s docstring):
    ``cell_window``'s own support-based window is deliberately restricted to
    phases ``phase_support`` judges invisible, because a live bound changes
    scipy TRF's trust-region step scaling even where it is never hit,
    measurably costing iterations and pinned digits on a phase that was never
    going to run away.  A phase judged **visible** the whole time (the trigger
    case: two free phases sharing a near-identical cell, one at full scale)
    is exactly what that window cannot reach, so this checks the *outcome*
    unconditionally instead.  A fit whose cell never leaves the window is
    bit-identical (every one measured in WP-1110's own 51-transition survey,
    and none of WP-1523's 104 fits fired it).

    Symmetry-derived cell parameters (``b``/``c`` tied to ``a`` on a cubic
    cell, etc.) are not in ``table.free_paths`` and are not visited here;
    :meth:`~rietx.params.vector.ParameterTable.refresh_ties` re-derives them
    off the restored sources before this returns.

    **A cell driven by a caller's free ``vars.X`` is a different case, and
    this function deliberately does not touch it** (review of #385 finding
    1).  ``e.path not in free`` in :func:`_escaped_cell_paths` tests the free
    path's own *name*, the same construction :func:`_unsupported_phase_paths`
    and :func:`_reach_beyond_self` already had to repair for WP-1342: a cell
    tied to a free variable is not itself a free column (so the loop never
    visits its entry) and the variable's own name is not a cell name either,
    so testing names alone leaves it invisible twice over.  Resetting the
    driver would not be the right fix if it were visible: it would move
    whatever else that variable drives, and a variable driving two cells has
    no one start to go back to.  So the escape is *named*, never silently
    passed through, by :func:`_vars_driven_cell_escapes` beside this
    function, which the caller folds into the same ``CELL_RUNAWAY``
    diagnostic.
    """
    escaped = _escaped_cell_paths(table, start_values)
    if not escaped:
        return []
    return _restore_phase_cells(table, start_values,
                                {p.split(".")[1] for p in escaped}, escaped)


class CellReset(tuple):
    """``(path, solved_value, start_value)`` of one :func:`reset_cell_runaway`
    finding, unpackable as the plain triple ``for path, old, new in ...``
    reads.

    ``escaped`` is True where this parameter itself left the safety window,
    and False for a free cell parameter of the same phase that stayed inside
    it and went back with its cell.  ``held`` is True where the stage then
    held the parameter and solved again, which is a runaway found after the
    stage's first solve.  It is False for one found after the stage's second
    solve, which has no solve after it: the value is restored and the column
    stays free in that answer, its esd withheld.  A tuple subclass, not more
    elements, so equality with a plain triple stands.
    """

    escaped: bool
    held: bool

    def __new__(cls, path: str, solved: float, start: float, *,
                escaped: bool = True, held: bool = True):
        self = super().__new__(cls, (path, solved, start))
        self.escaped = escaped
        self.held = held
        return self


def _vars_driven_cell_escapes(table: ParameterTable,
                              start_values: dict[str, float]
                              ) -> list[tuple[str, list[str]]]:
    """Cell parameters a free ``vars.X`` drives outside the safety window —
    named, never reset (review of #385 finding 1).

    :func:`reset_cell_runaway` tests a free entry's own path against a cell
    name, so a cell tied to a free ``vars.X`` is invisible to it: the cell is
    not a free column (it is that column's dependent) and the free column's
    own name is the variable's, not a cell's.  This asks the other question
    instead — **columns, never names**, :func:`_unsupported_phase_paths`'s
    repair for the identical construction (refine.py's own docstring on the
    ``moving_paths``-vs-``free_paths`` split names this file) — by reading
    :meth:`~rietx.params.vector.ParameterTable.column_reach`, which answers
    what a column *moves* rather than what it is called.

    **Never reset, by design, not merely by omission.**  A variable driving
    one cell has a single target and putting it back would still move
    whatever else that variable drives; a variable driving several has no
    single target at all.  Either way, deciding which of the driver's other
    directions may move is the caller's physics, not a post-solve safety
    net's — so this only reports, and the report names the driver *and* every
    escaped dependent, never the driver alone (a reader must be able to find
    what it drove without re-deriving ``column_reach`` themselves).

    Returns ``(driver_path, [escaped_dependent_paths])`` per ``vars.*``
    column with at least one escaped dependent — empty on every stage where
    no variable drives a cell outside the window, which is every stage this
    package's own suite runs outside this file's own fixture.
    """
    by_path = {e.path: e for e in table.entries}
    reach = table.column_reach()
    out: list[tuple[str, list[str]]] = []
    for column in table.free_paths:
        if not is_variable_path(column):
            continue
        escaped: list[str] = []
        for dependent in reach.get(column, []):
            if dependent == column:
                continue
            cell_name = _cell_parameter_name(dependent, phases=None)
            if cell_name is None:
                continue
            e = by_path[dependent]
            start = start_values.get(dependent)
            if start is None or not math.isfinite(start):
                continue
            lo, hi = cell_window(cell_name, start, -math.inf, math.inf,
                                 path=dependent, fraction=CELL_SAFETY_FRACTION,
                                 angle_deg=CELL_SAFETY_ANGLE_DEG)
            if not (lo <= e.value <= hi):
                escaped.append(dependent)
        if escaped:
            out.append((column, escaped))
    return out


def _merge_unresolved(first: list[tuple[str, list[str]]],
                      second: list[tuple[str, list[str]]]
                      ) -> list[tuple[str, list[str]]]:
    """Two solves' driven escapes as one record, merged by driver, so a
    driver still escaping after both is named once, not twice.

    One rule for both runners, :meth:`Refinement._run_stage` and the joint
    stage loop in ``joint.py`` (WP-2028 task 7).
    """
    merged = dict(first)
    for driver, escaped in second:
        merged[driver] = sorted(set(merged.get(driver, [])) | set(escaped))
    return list(merged.items())


def _cell_runaway_withheld(table: ParameterTable,
                           named: Iterable[str]) -> set[str]:
    """The paths whose esd a result withholds, given the paths one stage's
    ``CELL_RUNAWAY`` finding names (its ``where``).

    Every cell path named, and every entry tied to one of them or written by a
    derived block reading one, transitively: a tie inherits its source's
    blindness (root CLAUDE.md, the covariance clause), so a cubic ``b``/``c``
    following a withheld ``a`` cannot report the esd ``a`` lost.  A derived
    entry is the same case without the tie: a ``Phase.parent_cell`` child's
    six cell entries are computed from the parent's, and are the cell the
    pattern uses, so they lose the esd the parent edge lost (WP-1419, review
    of #1108).  A ``vars.X`` driver the finding names is not a cell
    and keeps its esd; the cells it drives are named themselves.  Which
    stage's finding is the caller's to decide (:func:`_build_result`).
    """
    withheld = {p for p in named if _cell_parameter_name(p, phases=None) is not None}
    grew = bool(withheld)
    while grew:
        grew = False
        for e in table.entries:
            if (e.tie is not None and e.path not in withheld
                    and any(src in withheld for src, _ in e.tie.terms)):
                withheld.add(e.path)
                grew = True
        for block in table.derived:
            if (any(src in withheld for src in block.inputs)
                    and not withheld.issuperset(block.outputs)):
                withheld.update(block.outputs)
                grew = True
    return withheld


#: An angle path's name (``_cell_parameter_name``'s output), the same test
#: :func:`~rietx.params.vector.cell_window` branches on -- ``alpha``/``beta``/
#: ``gamma`` are windowed by ``CELL_SAFETY_ANGLE_DEG`` (degrees, absolute),
#: never ``CELL_SAFETY_FRACTION`` (a fraction of Å), so a message built for
#: one and printed for the other names the wrong unit and the wrong window.
_ANGLE_CELL_NAMES = ("alpha", "beta", "gamma")

#: a cell path's phase index, bare or scoped ``pattern.h.`` by a joint fit
_CELL_PHASE = re.compile(r"phases\.(\d+)\.(?:parent_cell\.)?cell\.")


def _cell_runaway_diagnostic(
        cell_runaway: list[tuple[str, float, float]],
        unresolved: list[tuple[str, list[str]]] | None = None,
        ) -> Diagnostic | None:
    """``CELL_RUNAWAY`` for one stage's :func:`reset_cell_runaway` and
    :func:`_vars_driven_cell_escapes` findings, or ``None`` when neither
    found anything (the overwhelming majority of stages, including every
    one this package's own suite runs).

    The message names the parameters that left the window, then says what
    happened to their phases' cells: restored and held while the stage solved
    again, or restored after the stage's second solve with nothing after it
    (:class:`CellReset`'s ``held``).  A plain triple reads as an escaped,
    held row.  ``where`` names every restored path, also one that went back
    only with its cell, since none of them is a measurement of this stage.

    ``unresolved`` never says "restored" — the whole point of review of
    #385 finding 1 is that a ``vars.X``-driven escape is *not* reset, so
    the sentence for it says what happened instead: the driver and every
    escaped dependent are named, and that nothing moved.  A stage that fires
    both is one message, not two, since a reader tracing one ``CELL_RUNAWAY``
    code should not have to reassemble it from two diagnostics that differ
    only in which clause fired.
    """
    unresolved = unresolved or []
    if not cell_runaway and not unresolved:
        return None

    def is_angle(path: str) -> bool:
        return path.rsplit(".", 1)[-1] in _ANGLE_CELL_NAMES

    paths = [p for p, _, _ in cell_runaway]
    for driver, escaped in unresolved:
        paths.append(driver)
        paths.extend(escaped)

    sentences = []
    value = None
    if cell_runaway:
        worst = max(cell_runaway, key=lambda t: abs(t[1] - t[2]))
        value = abs(worst[1] - worst[2])

    def _detail(rows):
        return "; ".join(
            f"{p} {old:.6g} -> {new:.6g} {'°' if is_angle(p) else 'Å'}"
            for p, old, new in rows)

    left = [c for c in cell_runaway if getattr(c, "escaped", True)]
    if left:
        has_length = any(not is_angle(p) for p, _, _ in left)
        has_angle = any(is_angle(p) for p, _, _ in left)
        if has_length and has_angle:
            window_clause = (f"±{CELL_SAFETY_FRACTION:.0%} (a/b/c) or "
                             f"±{CELL_SAFETY_ANGLE_DEG:.0f}° (α/β/γ)")
        elif has_angle:
            window_clause = f"±{CELL_SAFETY_ANGLE_DEG:.0f}°"
        else:
            window_clause = f"±{CELL_SAFETY_FRACTION:.0%}"
        sentences.append(
            f"{len(left)} free cell parameter{'' if len(left) == 1 else 's'} "
            f"left {window_clause} of this stage's starting cell during "
            f"solving: {', '.join(p for p, _, _ in left)}")
    held = [c for c in cell_runaway if getattr(c, "held", True)]
    late = [c for c in cell_runaway if not getattr(c, "held", True)]
    for rows, clause in (
            (held, "and held while the stage solved again"),
            (late, "after the stage's second solve, with no solve after it, "
                   "so the stage's other values were fitted beside the "
                   "escaped cell")):
        if not rows:
            continue
        n = len({m.group(1) for p, _, _ in rows
                 if (m := _CELL_PHASE.search(p)) is not None})
        subject = ("The phase's free cell was" if n <= 1 else
                   f"The {n} phases' free cells were")
        sentences.append(
            f"{subject} restored to this stage's starting values {clause} "
            f"(solved -> restored): {_detail(rows)}")
    if unresolved:
        driver_detail = "; ".join(
            f"{driver} drives {', '.join(escaped)} outside its window"
            for driver, escaped in unresolved)
        sentences.append(driver_detail)
        sentences.append(
            f"{'It was' if len(unresolved) == 1 else 'They were'} not "
            f"put back")
    return Diagnostic(
        level="warning", code="CELL_RUNAWAY", where=paths, value=value,
        message=". ".join(sentences) + ".",
        suggestion=(
            "Fix one phase's cell, hold the other free phase, or free the "
            "cell in its own stage away from the degenerate pairing."),
    )


def _non_finite_diagnostic(stage_name: str, outcome) -> Diagnostic | None:
    """``STAGE_NOT_FINITE`` for a stage whose solve stopped on a model that is
    not finite (WP-2048, :class:`~.optimize.least_squares.NonFiniteStop`), or
    ``None``.  ``where`` is every path the stopped solve had free, because
    the column that went non-finite is rarely the parameter that ran: on the
    nudged P 1 Le Bail fit the NaN column was ``cell.alpha`` while the zero
    shift stood at −8584°."""
    stop = getattr(outcome, "non_finite", None)
    if stop is None:
        return None
    if stop.kind == "jacobian":
        cols = ", ".join(stop.columns)
        what = (f"its Jacobian column{'s' if len(stop.columns) > 1 else ''} "
                f"{cols}, at a point the solver had reached")
    else:
        what = "its residual, where a solve began"
    return Diagnostic(
        level="warning", code="STAGE_NOT_FINITE", where=list(stop.free),
        value=float(len(stop.free)),
        message=(f"Stage {stage_name!r} stopped where it started. Its model "
                 f"held a NaN or an infinity in {what}. The stage had "
                 f"{len(stop.free)} parameters free. Every value is back at "
                 "the stage's start, so the stage changed nothing."),
        suggestion=(
            "Hold some of the parameters this stage frees, or start it nearer "
            "its answer."
            + (" solver='trf' keeps no floor under the peak widths, and the "
               "default 'lm' driver does." if outcome.solver == "trf" else "")),
    )


def _released_phases(model: CompiledModel, table: ParameterTable,
                     held: list[str], support: np.ndarray | None = None,
                     reach: dict[str, list[str]] | None = None, *,
                     sigma: float | None = PHASE_SUPPORT_SIGMA) -> list[str]:
    """Of ``held``, the columns whose phase has risen above support since.

    Measured at the values the solve *landed* on, against the same threshold
    the hold was taken at — a phase whose scale climbed while the stage ran is
    now one the data can see, and its parameters are measurable in this stage
    rather than the next one.  ``support`` is :func:`_answer_significance`,
    which measures a held phase with its held columns free (WP-1523), so a held
    cell cannot make the phase look better determined than it would be free.

    **Columns, never names**, the other half of :func:`_unsupported_phase_paths`
    and the same repair: a held column may be a caller's ``vars.X``, whose own
    name carries no phase, so the phase is looked for in what the column
    *moved* as well.  ``reach`` is the hold's own record, read while the column
    was still in θ (:func:`_reach_beyond_self`) — read again here it would be
    empty, the column no longer being one.  Left out, the hold this WP made
    possible could never be lifted: measured on the ramp's 700 °C pattern with
    the CaF₂ cell driven through a variable, the stage held it and kept it, the
    cell stayed at its 5.40 Å seed against 5.463026 Å released, and Rwp went
    0.0550 → 0.1939 with no diagnostic saying why.

    **Any, never all** — the mirror of :func:`_only_moves`' rule.  A column is
    held only while every phase it moves is invisible, so one phase appearing
    is enough to give it gradient again, and a direction the data can see must
    not stay frozen.

    ``sigma`` is the threshold the hold was taken at, the plan's
    ``phase_support_sigma`` (WP-2002, B1).  ``None`` took no significance
    hold, so there is nothing to release.  A phase with no line in range is
    never released (WP-1958): its count is frozen with the stage's windows,
    so nothing the solve did can have given it one.
    """
    if sigma is None:
        return []
    if support is None:
        support = model.phase_support(table.decode(table.x0()))
    lineless = _lineless_phases(model)
    seen = {ip for ip, s in enumerate(support)
            if s >= sigma and ip not in lineless}
    if not seen:
        return []
    prefixes = tuple(f"phases.{ip}." for ip in sorted(seen))
    reach = reach or {}
    # an instrument column held because no phase was seen (WP-2049) reaches
    # every phase's peaks, so any phase seen gives it gradient again
    return [p for p in held
            if any(name.startswith(prefixes)
                   or _peak_only_instrument_path(model, name)
                   for name in (p, *reach.get(p, ())))]


#: ``phases.<i>.`` — the phase a path or a column's reach belongs to.
_PHASE_PREFIX = re.compile(r"^phases\.(\d+)\.")


def _phases_reached(columns: list[str], reach: dict[str, list[str]]) -> set[int]:
    """Every phase a column names or moves — the name, and the hold's reach
    for a ``vars.X`` whose own name carries no phase (WP-1342)."""
    return {int(m.group(1)) for c in columns for name in (c, *reach.get(c, ()))
            if (m := _PHASE_PREFIX.match(name))}


#: An occupancy path.  With :data:`_DISPLACEMENT_PATH` (an anisotropic ADP
#: column reaches the U^ij components it drives, so ``biso|adp`` alone would
#: keep it), the paths a column may move and still be left out of the
#: significance (:func:`_significance_columns`), beside another phase's
#: scale (``_SCALE_PATH``): they rescale a phase's intensities and move no
#: peak.
_OCCUPANCY_PATH = re.compile(r"^phases\.\d+\.atoms\.\d+\.occ$")


def _intensity_only_path(path: str) -> bool:
    return bool(_DISPLACEMENT_PATH.match(path) or _OCCUPANCY_PATH.match(path))


def _significance_columns(free: list[str], held: list[str],
                          reach: dict[str, list[str]], ip: int) -> list[str]:
    """The columns phase ``ip``'s scale significance is marginal over (WP-1523).

    Every free column, and the phase's own held columns, except a column that
    moves only displacements, occupancies and other phases' scales.
    The freedom that inflates a fit to noise is where the peaks sit: a cell, a
    width, a zero shift (Davies, R. B., 1977, *Biometrika* 64, 247-254, a
    nuisance parameter present only under the alternative).  A column that
    only rescales intensities, B or an occupancy, says how the intensity
    splits between it and the scale, not whether the phase is there.
    Marginal over B, a phase whose scale and B nearly share a direction reads
    as absent: measured on ``tests/test_scale_b_ridge.py``'s fluorite, 153.7σ
    on the screen and 0.02σ marginal.

    **Another phase's scale is the same split one rank up**: it says which
    phase carries an intensity, not whether the intensity is there.  Marginal
    over it, two phases able to draw the same pattern each read under 3σ, and
    the hold landed on whichever the start left weaker, the specimen's only
    phase included: issue #219's cubic Cu modelled with an absent ``I 4/m m m``
    subgroup, scales at ρ −1.000, held the parent from 9 of 15 split seeds.
    Conditional on the partner's scale the parent reads 45-90σ there, while
    a phase fitted to noise still reads low, its inflation coming from its
    own cell and widths; on the suite's multi-phase fixtures the two readings
    differ by at most 9 %.  The ambiguity between the pair is
    ``HIGH_CORRELATION``'s to report, which fires on the two scales.

    "Moves only" is read off the column's reach, a variable dropped first, so
    a ``vars.B`` driving two displacements is left out too (WP-1342), and a
    ``vars.S`` tying this phase's scale to another's stays in.
    """
    def moved(column: str) -> list[str]:
        return [p for p in reach.get(column, [column]) if not is_variable_path(p)]

    def other_scale(path: str) -> bool:
        m = _SCALE_PATH.match(path)
        return bool(m) and int(m.group(1)) != ip

    def left_out(column: str) -> bool:
        paths = moved(column)
        return bool(paths) and all(_intensity_only_path(p) or other_scale(p)
                                   for p in paths)

    return [c for c in [*free, *(h for h in held if h not in free)]
            if not left_out(c)]


def _scale_significance(table: ParameterTable, theta: np.ndarray,
                        jac: np.ndarray, columns: list[str], ip: int) -> float:
    """Phase ``ip``'s scale over its esd from (JᵀWJ)⁻¹ on ``columns`` alone.

    **Against counting noise**, as the screen and
    :data:`~rietx.indexing.workflow.ABSENT_SIGMA` are: the covariance carries
    neither √χ²_red nor the Bérar-Lelann factor the reported esds do.  Both
    grow with a misfit anywhere in the pattern, so with them a present phase
    read as absent: measured on two dead channels under LaB₆, 2865σ on the
    screen and 0.23σ by the reported esd (``tests/test_data_support.py``), and
    on CaF₂ held 1.2 % off its cell, 6.74σ against 0.65σ
    (``tests/test_held_phase.py``).  The esd goes through
    ``ParameterTable.stderr_physical`` like a reported one, so a tied or
    transformed scale is propagated the same way.  A scale column with no
    gradient reads 0.
    """
    path = f"phases.{ip}.scale"
    index = {p: k for k, p in enumerate(table.free_paths)}
    idx = np.array([index[c] for c in columns if c in index], dtype=np.intp)
    if not len(idx):
        return 0.0
    # a residual with Σr² = 1 and one degree of freedom is a unit χ²_red, and
    # one nonzero entry has no same-sign run, so a unit Bérar-Lelann factor:
    # ``covariance_estimates`` returns pinv(JᵀWJ) unscaled, through the same
    # equilibration, cut and tiny-column esd (WP-1463) every reported esd takes
    unit = np.zeros(len(idx) + 1)
    unit[0] = 1.0
    sd, corr_sub = covariance_estimates(np.asarray(jac)[:, idx], unit, len(idx))
    n = len(table.free_paths)
    stderr = np.zeros(n)
    stderr[idx] = sd
    corr = np.zeros((n, n))
    corr[np.ix_(idx, idx)] = corr_sub
    esd = table.stderr_physical(theta, stderr, corr).get(path)
    if esd is None or not np.isfinite(esd) or esd <= 0.0:
        return 0.0
    return float(table.decode(theta)[path]) / esd


def _fitted_scale_theta(theta: np.ndarray, jac, resid: np.ndarray,
                       idx: np.ndarray) -> np.ndarray:
    """``theta`` moved by one Gauss-Newton step on the columns ``idx`` (WP-2320).

    The step a solve freeing those columns would take first from ``theta``.
    It is how the support test reads the scale of a phase whose scale no stage
    refines.  The step moves every column of ``idx`` together, so the scale
    lands on the linearised joint estimate: the partner of the marginal esd
    the test divides it by.  The model is linear in a scale, so the step is
    exact where the other columns are linear too, and a first-order estimate
    elsewhere, the linearisation every reported esd rests on.
    ``resid`` is the weighted residual at ``theta`` and ``jac`` its Jacobian,
    with columns equilibrated before the solve as every esd's are (WP-1110
    item 14).  A dense ``jac`` is sliced; a
    :class:`~rietx.optimize.blocked.BlockJacobian` is made dense first.
    """
    dense = jac.toarray() if hasattr(jac, "toarray") else np.asarray(jac)
    sub = np.asarray(dense, dtype=np.float64)[:, idx]
    norms = np.linalg.norm(sub, axis=0)
    norms[norms == 0.0] = 1.0
    step, *_ = lapack.lstsq(sub / norms, -np.asarray(resid, dtype=np.float64),
                               rcond=None)
    out = np.array(theta, dtype=np.float64)
    out[idx] += step / norms
    return out


def _released_stays_fixed(released: list[str]) -> str:
    """What ``unhold`` says where other rows are set to refine and these are not."""
    shown = released[:10]
    return (f"unhold released {', '.join(shown)}"
            + (f" and {len(released) - 10} more" if len(released) > 10 else "")
            + ", and nothing sets them to refine: a fit with no plan refines "
            "the parameters set to refine and leaves these at their values. "
            f"ref.set_vary({shown!r}, True) refines them.")


def _refuse_part_of_a_rotation(targets: list[str], table: ParameterTable) -> None:
    """Refuse a setting that names some of a rigid body's turn directions only.

    The rotation rows share one setting, ``RigidBody.rotation_vary``
    (WP-2341), so a setting written on one direction lands on all of them.  A
    request the call cannot honour raises before any work (DESIGN-RULES Rule
    4), naming the glob that covers the whole rotation.  A plan's ``turn_on``
    can still free one direction alone, since a stage is not a setting.
    """
    rows: dict[str, list[str]] = {}
    for e in table.entries:
        if m := _ROTATION_PATH.match(e.path):
            rows.setdefault(f"phases.{m['ip']}.rigid_bodies.{m['b']}", []).append(e.path)
    named = set(targets)
    for body, paths in rows.items():
        hit = [p for p in paths if p in named]
        if hit and len(hit) < len(paths):
            raise ValueError(
                f"{hit[0]!r} is one turn direction of rigid body {body!r}, and "
                "the body's rotation carries one refine setting "
                "(RigidBody.rotation_vary) for all its directions; set it with "
                f"{body + '.rotation.*'!r}.  A stage's turn_on can free one "
                "direction alone")


def _lift_user_holds(tables, paths: set[str]) -> list:
    """Clear the user hold (WP-1435) on each entry of ``tables`` at ``paths``,
    returning the entries cleared, for the support test's measurement alone.

    A hold is how a caller keeps a scale fixed under a plan that frees it, so
    a held scale is the caller's value as much as one no stage frees, and the
    support test reads it at the data's value too (WP-2320).  ``set_vary``
    declines a held row, so the measurement lifts the hold around its own
    ``set_vary`` and :func:`_restore_user_holds` puts it back.  The flag is
    the table's to write (``ParameterTable._lift_holds``).
    """
    return [e for t in tables for e in t._lift_holds(paths)]


def _restore_user_holds(lifted: list) -> None:
    """Put back the holds :func:`_lift_user_holds` cleared."""
    ParameterTable._restore_holds(lifted)


def _reported_support_sigma(phase_support_sigma: float | None) -> float:
    """The threshold ``PHASE_UNCONSTRAINED`` reports against.

    The plan's ``phase_support_sigma`` where it set one, so the report and the
    hold read one number; the default where the plan switched the hold off
    (WP-2002, B1).  Switching the significance test off lets a weak phase's
    structure refine against nothing (a phase with no line in range is still
    held, scale included), which is the case the diagnostic was written for
    before any hold existed (WP-1110), so it still speaks.
    """
    return PHASE_SUPPORT_SIGMA if phase_support_sigma is None else phase_support_sigma


def _answer_significance(model: CompiledModel, table: ParameterTable,
                         outcome, held: list[str],
                         reach: dict[str, list[str]], backend: str, *,
                         sigma: float = PHASE_SUPPORT_SIGMA) -> np.ndarray:
    """Each phase's significance in σ at a stage's answer (WP-1523).

    The one test of "can the data see this phase", read by the release, the
    collapse and the result's ``PHASE_UNCONSTRAINED``.  A phase is seen when
    its scale is :data:`~rietx.model.forward.PHASE_SUPPORT_SIGMA` of its esds
    from zero (:func:`_scale_significance`), marginal over the columns
    :func:`_significance_columns` names.  A phase with columns in ``held``
    (the support hold's, never the moment or ridge holds) is measured with
    them freed for the measurement and held again, so a held cell cannot make
    the phase look better determined than it would be free.

    The screen ``CompiledModel.phase_support`` comes first.  It is the scale's
    conditional z, which bounds the marginal one, so a phase under it keeps
    the screen value with no Jacobian built.  So does a phase outside
    Rietveld mode (Le Bail and Pawley fix the scale), one with no line in
    range, one whose scale is tied or locked, and one whose covariance cannot
    be formed.  A phase whose scale this stage does not refine (a caller's plan
    freeing none, or a user hold) holds the caller's value, so its screen reads that choice:
    it is read instead at the scale one Gauss-Newton step freeing it would
    reach (:func:`_fitted_scale_theta`, WP-2320), with no screen bound and
    never below zero, where a solve bounded at zero would stop.  The
    solve's own Jacobian is reused unless a held column must be freed or the
    fit has a Pawley phase; ``set_vary`` can decline a row, so only what it
    freed is held again.

    **Beside a Pawley phase the reading is marginal over its intensities**,
    a refined scale's and an unrefined one's alike (WP-2062).  Another
    Rietveld phase's scale is left out because two such phases would each
    call the other's intensity a split, and the hold would land on one that
    is there (:func:`_significance_columns`).  A Pawley phase is never held,
    so its lines keep a carrier whatever this one reads.  With its
    intensities held, they had already absorbed what the stored scale left
    under their lines, and the reading was of the stored value: an absent
    phase wholly under Pawley lines read up to 88σ.  Now it usually reads as
    noise does, present or absent, since the data cannot tell the two apart.
    A phase with lines in the clear is read on those lines, so its reading
    falls with the overlap.  The limit is a stored scale that alone draws
    most of what the Pawley phase draws: at 93 % of it, 7 of 24 absent phases
    still read over 3σ.

    ``sigma`` is the threshold the readers will compare against: the plan's
    ``phase_support_sigma``, or :data:`~rietx.model.forward.PHASE_SUPPORT_SIGMA`
    where the plan switched the hold off and only ``PHASE_UNCONSTRAINED``
    reads the vector (WP-2002, B1).  Skipping the full test under it is exact
    for every reader, since the screen bounds the full test from above.
    """
    theta = outcome.theta
    out = np.array(model.phase_support(table.decode(theta)), dtype=np.float64)
    if model.mode != "rietveld":
        return out
    moving = set(table.moving_paths)
    # a Pawley phase beside Rietveld ones has no measured scale: its intensities
    # are the block's own columns, so a scale an earlier Rietveld stage left
    # free is a dead column, and reading it called a plain phase 0σ (WP-2062)
    seen = [ip for ip in range(len(out)) if out[ip] >= sigma
            and model.phases[ip].mode == "rietveld"
            and f"phases.{ip}.scale" in moving]
    # a scale no stage refines holds the caller's value, so the screen reads
    # the caller's choice rather than the data (WP-2320): its phase is read at
    # the scale one step of a solve freeing it would give.  A phase with no
    # line in range is the package's hold (WP-1958), not the caller's value,
    # and its scale has no column to step along: it keeps the screen
    lineless = _lineless_phases(model)
    unfitted = [ip for ip in range(len(out))
                if f"phases.{ip}.scale" not in moving
                and model.phases[ip].mode == "rietveld" and ip not in lineless]
    if not seen and not unfitted:
        return out
    # an instrument column held because no phase was seen (WP-2049) shapes
    # every phase's peaks, so each phase is measured with it freed
    peak_only = [c for c in held
                 if any(_peak_only_instrument_path(model, n)
                        for n in (c, *reach.get(c, ())))]
    held_of = {ip: [c for c in held
                    if ip in _phases_reached([c], reach) or c in peak_only]
               for ip in (*seen, *unfitted)}
    for ip in unfitted:
        if f"phases.{ip}.scale" not in held_of[ip]:
            held_of[ip].append(f"phases.{ip}.scale")
    free = list(table.free_paths)
    # the moment angles the solve's covariance left out at a stationary
    # direction (WP-1929) leave this marginal too, or the significance would
    # be read off the matrix the reported esds were not
    stationary = {free[i] for i in stationary_columns(outcome, free)}
    extra = list(dict.fromkeys(c for cs in held_of.values() for c in cs))
    lifted = _lift_user_holds(
        [table], {f"phases.{ip}.scale" for ip in unfitted})
    try:
        freed = table.set_vary(extra, True) if extra else []
    except BaseException:
        _restore_user_holds(lifted)
        raise
    # a scale ``set_vary`` declines (a tied or a locked one) keeps the screen
    unfitted = [ip for ip in unfitted if f"phases.{ip}.scale" in freed]
    try:
        th = table.x0()
        # what the solver's closures take: a Pawley phase's intensities ride
        # after the table's columns, at the answer the solve pinned into the
        # model.  ``outcome.jac`` carries the table's columns alone
        mixed = model.pawley is not None
        x = np.concatenate([th, model.pawley_x0()]) if mixed else th
        if freed or outcome.jac is None or mixed:
            jac = np.asarray(_jacobian_for(model, table, backend)(x),
                             dtype=np.float64)
        else:
            jac = np.asarray(outcome.jac, dtype=np.float64)
        if not np.all(np.isfinite(jac)):
            # a stage stopped on a non-finite model (WP-2048) can be measured
            # where its Jacobian is not finite: no covariance, the screen stands
            return out
        resid = (np.asarray(_make_residual(model, table)(x), dtype=np.float64)
                 if unfitted else None)
        if resid is not None and not np.all(np.isfinite(resid)):
            # no step from a non-finite residual (WP-2048): the screen stands
            unfitted, resid = [], None
        if mixed:
            try:
                jac, resid = marginal_rows(jac, resid, len(th))
            except np.linalg.LinAlgError:
                return out  # no covariance (issue #225): the screen stands
        column_reach = table.column_reach()
        for ip in seen:
            columns = [c for c in _significance_columns(
                free, [c for c in held_of[ip] if c in freed], column_reach, ip)
                if c not in stationary]
            try:
                # never above the screen it is bounded by: a direction the
                # pinv cut discards reads zero variance, which would inflate z
                out[ip] = min(out[ip],
                              _scale_significance(table, th, jac, columns, ip))
            except np.linalg.LinAlgError:
                pass  # no covariance: the screen stands
        index = {p: k for k, p in enumerate(table.free_paths)}
        for ip in unfitted:
            columns = [c for c in _significance_columns(
                free, [c for c in held_of[ip] if c in freed], column_reach, ip)
                if c not in stationary]
            idx = np.array([index[c] for c in columns if c in index], dtype=np.intp)
            try:
                # the screen bounds nothing here: it was read at a scale the
                # data did not choose.  A step past zero reads zero, where a
                # solve holding the scale's bound would stop
                out[ip] = max(0.0, _scale_significance(
                    table, _fitted_scale_theta(th, jac, resid, idx), jac,
                    columns, ip))
            except np.linalg.LinAlgError:
                pass  # no covariance: the screen stands
    finally:
        if freed:
            table.set_vary(freed, False)
        _restore_user_holds(lifted)
    return out


def _scales_read_at_the_data(models: Sequence[CompiledModel],
                             tables: Sequence[ParameterTable],
                             decided: bool) -> set[int]:
    """The phases whose significance :func:`_answer_significance` read at the
    scale the data give, for ``PHASE_UNCONSTRAINED``'s message (WP-2320,
    ruled 2026-12-07).

    Its own conditions, read off the answer's table in each pattern: a
    Rietveld phase with a line in range whose scale does not move and which
    ``set_vary`` would free, so neither tied nor locked.  A reading not
    decided at a stage's answer is the screen at the stored values, so it
    names none."""
    if not decided:
        return set()
    out: set[int] = set()
    for model, table in zip(models, tables, strict=True):
        if model.mode != "rietveld":
            continue
        moving = set(table.moving_paths)
        lineless = _lineless_phases(model)
        for ip, phase in enumerate(model.phases):
            path = f"phases.{ip}.scale"
            k = table._paths.get(path)
            if (k is None or path in moving or phase.mode != "rietveld"
                    or ip in lineless):
                continue
            entry = table.entries[k]
            if entry.tie is None and not entry.locked:
                out.add(ip)
    return out


def _phases_beside_pawley(model: CompiledModel, decided: bool) -> set[int]:
    """The Rietveld phases of a fit that has a Pawley phase, whose significance
    :func:`_answer_significance` read marginal over the Pawley intensities
    (WP-2062).  Empty where no stage's answer decided the reading, which is
    then the screen."""
    if not decided or model.pawley is None or model.mode != "rietveld":
        return set()
    return {ip for ip, phase in enumerate(model.phases) if phase.mode == "rietveld"}


class NoPhasesError(ValueError):
    """A refining verb was handed a model with no phases (WP-1207).

    ``code`` is ``"NO_PHASES"``, and the GUI server sends it on as its error
    code (``GuiError``), beside the Run button it disables.  It is a code rather
    than a sentence because the consumer's next action is specific: index the
    pattern, or type a cell.  No other refusal implies that action.

    A :class:`~rietx.schemas.structure.Structure` with no phases is legal on
    purpose (that class says why), so this is a refusal by the **verb**: holding
    a phase-free model, picking peaks on it and indexing it are all supported,
    and only refining it is not.  Raised before the history tree is built or an
    event is emitted, for the reason the zero-stage plan is (WP-1110 item 6).
    """

    code = "NO_PHASES"


def _refuse_read_only(project: str | None, verb: str) -> None:
    """Raise what Python raises for a write to a read-only file handle, where
    ``project`` names one opened with ``Project.open(read_only=True)``."""
    if project is not None:
        raise io.UnsupportedOperation(
            f"{project} was opened with read_only=True, so {verb}() cannot "
            "record in it. To try something while another process refines it, "
            "copy the project folder and open the copy. To go on with the "
            "project itself, open it without read_only once no other process "
            "is refining it.")


def _refuse_without_phases(structure: Structure, verb: str) -> None:
    """Refuse ``verb`` on a phase-free model, naming the ways forward.

    Not a check the caller can be trusted to have done: with no phases the
    forward model is the background and nothing else, every phase consumer is a
    loop over zero items, and the fit therefore *succeeds* — measured Rwp 0.9637
    and GoF 23.89 reported as ``converged`` against a pattern with 36 clear
    peaks (WP-1207's audit).  Silence here is a confident wrong answer, not a
    crash, which is why the refusal is explicit.
    """
    if structure.phases:
        return
    raise NoPhasesError(
        f"{verb} needs at least one phase: this model has none, so there is "
        "nothing but the background to fit and the run would converge on it "
        "and report success. A pattern-only project is a starting point, not a "
        "refinement — pick peaks and index it (rietx.index_pattern, or the "
        "GUI's Peaks panel), then adopt a candidate cell; or build the Le Bail "
        "scaffold directly from a symbol and a cell "
        "(rietx.schemas.structure.lebail_scaffold). To evaluate the background "
        "as it stands without refining, call ref.background(pattern).")


def _refuse_without_atoms(structure: Structure, mode: Mode, verb: str, *,
                          beside: bool = True) -> None:
    """Refuse ``verb`` where it would calculate a phase that states no atoms.

    A phase built from a cell alone holds one placeholder atom
    (:func:`~rietx.schemas.structure.lebail_scaffold`).  A Rietveld fit of it
    converged on that carbon's intensities, at Rwp 0.93 on halite, and reported
    a weight fraction and a bond table for it.  ``beside`` says the caller can
    fit one phase by Pawley beside Rietveld ones, which a joint fit cannot.
    """
    bare = fitted_without_atoms(structure, mode)
    if not bare:
        return
    one = len(bare) == 1
    names = ", ".join(map(repr, bare))
    beside = beside and len(bare) < len(structure.phases)
    raise ValueError(
        f"{verb}: phase{'' if one else 's'} {names} state{'s' if one else ''} a "
        "cell and no atoms, so Rietveld mode has no intensities to calculate. "
        "Give it its atoms (rietx.Structure.from_cif), or "
        + ("set its intensities='pawley' to refine them beside the other phases"
           if beside else
           "pass mode='pawley', which refines the intensities"))


def _snapshot_sinks(*candidates) -> list:
    """The objects a completed stage hands its picture to.

    Duck typing stays — it is what lets ``viz/live.py`` be a live view with no
    import from here into ``viz/``. What changes is that the *candidates* are
    named. The stage loop used to test whichever object ``events=`` resolved
    to, which cost two things: ``run_stage`` never refreshed a picture at all,
    and a caller who wrapped their stream would silently stop getting one.

    Deduped by identity, because ``as_event_stream`` returns an ``EventStream``
    unchanged and the two candidates are then one object writing one file
    twice.
    """
    sinks: list = []
    for candidate in candidates:
        if candidate is None or not hasattr(candidate, "write_snapshot"):
            continue
        if any(candidate is seen for seen in sinks):
            continue
        sinks.append(candidate)
    return sinks


def _compile_cut(model: CompiledModel) -> dict[str, float]:
    """``model``'s peak cut as ``compile_model`` keywords: the area fraction
    its windows drop and their slack, as the compile resolved them.  A
    time-of-flight bank has no such cut (its windows are sized per side by the
    compiler, in every stage), so it records none and a grid compiles at the
    bank's own defaults."""
    if _is_tof(model):
        return {}
    return {"window_area_tol": model.window_area_tol,
            "window_slack_deg": model.window_slack_deg}


#: whether ``Refinement.__init__`` judges the magnetic groups of what it is given
_JUDGE_GROUPS: ContextVar[bool] = ContextVar("rietx_judge_groups", default=True)


@contextmanager
def _refined_state():
    """Construct a ``Refinement`` from state a fit already moved: not judged.

    A context rather than a keyword so the public signature stays what a
    caller's statement enters through.
    """
    token = _JUDGE_GROUPS.set(False)
    try:
        yield
    finally:
        _JUDGE_GROUPS.reset(token)


#: The node note an accepted fit's answer carries (WP-2224): its
#: :func:`_refit_key`, so a checkout to the node, or a project reopened with it
#: at the head, knows the state is a converged fit of its pattern.  A note,
#: because notes are the tree's free-form channel and no schema moves.
REFIT_KEY_NOTE = "refit_key"

#: The node note beside :data:`REFIT_KEY_NOTE`: the paths the accepted fit's
#: plan freed, as a JSON list (WP-2224, Yue's ruling of 2026-11-19).  A re-fit
#: whose plan frees a path outside it releases a parameter the converged fit
#: held, which is a cold start for that parameter, so it runs staged.
REFIT_FREES_NOTE = "refit_frees"

#: Model fields a fit or a free-set verb writes without moving the model:
#: ``vary`` (a plan replaces the flags, ``set_vary`` edits them) and
#: ``stderr`` (each fit writes its esds back).  Every other field is a value
#: or a statement about the specimen, and a change to it ends a re-fit.
_REFIT_KEY_SKIPS = frozenset({"vary", "stderr"})


def _refit_key_payload(obj):
    if isinstance(obj, dict):
        return {k: _refit_key_payload(v) for k, v in obj.items()
                if k not in _REFIT_KEY_SKIPS}
    if isinstance(obj, list):
        return [_refit_key_payload(v) for v in obj]
    return obj


def _refit_key(ref: Refinement, data: PatternData, mode: Mode,
               two_theta_limits) -> str:
    """A digest of what makes a fit's start a re-fit of the last fit (WP-2224).

    The pattern's arrays (2θ, intensity, σ), the mode, the channels the fit
    fits (``project.fitted_mask``, the authority ``compile_model`` uses) and
    every value of the models and the named variables.  Digesting the state,
    rather than tracking which verbs ran, makes "no value written since" an
    observation: ``set_values``, ``edit``, a stage, a checkout to another
    node and a direct assignment to ``ref.structure`` all change it, and
    ``set_vary`` and ``hold`` (which move no value) do not, nor does a ``tie``
    that leaves every value where it was.
    """
    import hashlib
    import json

    from .project import fitted_mask

    h = hashlib.sha256()
    for arr in (data.x(), data.intensity, data.sigma):
        h.update(b"-" if arr is None
                 else np.ascontiguousarray(arr, dtype=np.float64).tobytes())
    h.update(np.packbits(fitted_mask(data, two_theta_limits)).tobytes())
    payload = {"mode": mode,
               "structure": ref.structure.model_dump(mode="json"),
               "instrument": ref.instrument.model_dump(mode="json"),
               "variables": {n: v.model_dump(mode="json")
                             for n, v in ref._variables.items()}}
    h.update(json.dumps(_refit_key_payload(payload), sort_keys=True,
                        default=str).encode())
    return h.hexdigest()[:32]


def _node_refit_key(tree: RefinementTree, node_id: str | None) -> str | None:
    """The :data:`REFIT_KEY_NOTE` on ``node_id``, or ``None``."""
    node = tree.nodes.get(node_id) if node_id is not None else None
    return None if node is None else node.notes.get(REFIT_KEY_NOTE)


def _node_refit_frees(tree: RefinementTree,
                      node_id: str | None) -> frozenset[str] | None:
    """The :data:`REFIT_FREES_NOTE` on ``node_id`` as a set, or ``None``."""
    import json

    node = tree.nodes.get(node_id) if node_id is not None else None
    raw = None if node is None else node.notes.get(REFIT_FREES_NOTE)
    return None if raw is None else frozenset(json.loads(raw))


def _warm_refit_rejected(rejected: RefinementResult) -> Diagnostic:
    """``WARM_REFIT_REJECTED``: the one-stage re-fit was discarded (WP-2224)."""
    errors = sorted({d.code for d in rejected.diagnostics if d.level == "error"})
    how = ("diverged" if rejected.status == "diverged"
           else "ended with " + ", ".join(errors))
    return Diagnostic(
        level="info", code="WARM_REFIT_REJECTED",
        message=(f"The one-stage re-fit {how} (Rwp "
                 f"{rejected.statistics.rwp:.4f}), so it was discarded and the "
                 f"plan was run in stages from the same start."))


def _name_paths(paths: list[str], at_most: int = 3) -> str:
    """``paths`` for a sentence: the first few, then how many more."""
    shown = ", ".join(paths[:at_most])
    rest = len(paths) - at_most
    return shown if rest <= 0 else f"{shown} and {rest} more"


def _judge_magnetic_groups(structure: Structure) -> None:
    """Judge every phase's magnetic group against its structure (issue #597).

    The one spelling of the check for the entry points in this module and its
    siblings (``multi``, ``sequential``); a phase with no magnetic group passes.

    A phase carrying moments is then checked against its own P 1 list
    (:func:`~rietx.crystallography.magnetic.validate.validate_magnetic_phase`),
    to d = ``P1_CHECK_DMIN``, and one in error (``MAGNETIC_P1_MISMATCH``)
    refuses the fit: its ``predict()`` disagrees with the same structure stated
    in P 1, so the fit would return a confident wrong answer (#758; WP-1918,
    settled 2026-11-01, ruled by Mike 2026-12-08).  The refusal names one
    action, the suggestion's: do not fit, compare with ``restate_in_p1()`` by
    hand, and open an issue (ruled by Mike, 2026-12-10).  Fitting the P 1
    restatement is no way on: it holds every parameter, so a moment freed on
    the phase is free nowhere on its restatement.  There is no opt-out here,
    unlike the writers': a written file is the phase's own numbers, but a fit
    is the forward model's.  Lines below ``P1_CHECK_DMIN`` are checked at the
    first fit whose data reach them (:func:`_judge_magnetic_reach`).
    """
    from .crystallography.magnetic.validate import refuse_if_invalid

    for phase in structure.phases:
        check_group_is_structure_symmetry(phase)
        refuse_if_invalid(phase, "Refinement")


def _magnetic_statement(structures) -> list[Structure]:
    """Copies of the caller's statements that carry a magnetic moment, the ones
    :func:`_judge_magnetic_reach` checks further once data arrive; empty when
    none does, so a structure with no moment costs nothing at the fit."""
    out = []
    for s in structures:
        if any(ph.magnetic_symmetry is not None
               and any(a.moment is not None for a in ph.atoms) for ph in s.phases):
            out.append(s.model_copy(deep=True))
    return out


def _data_d_min(data: PatternData, instrument: Instrument,
                two_theta_limits: tuple[float, float] | None = None) -> float:
    """The lowest d, in Å, the channels a fit of ``data`` on ``instrument``
    fits reach: the highest fitted 2θ at the shortest line, harmonics
    included, or the shortest fitted flight time of a bank.  The fitted
    channels are :func:`~rietx.project.fitted_mask`'s, the exclusions and
    ``two_theta_limits`` applied, as ``compile_model`` applies them.
    ``inf`` when no channel is fitted (the fit refuses that itself)."""
    from .project import fitted_mask

    x = data.x()[np.asarray(fitted_mask(data, two_theta_limits), dtype=bool)]
    if x.size == 0:
        return float("inf")
    if data.axis == "tof":
        ends = np.asarray(instrument.source.d_from_tof(np.array([x.min(), x.max()])),
                          dtype=np.float64)
        ends = ends[np.isfinite(ends) & (ends > 0.0)]
        return float(ends.min()) if ends.size else float("inf")
    tt_hi = min(float(x.max()), 180.0)
    if tt_hi <= 0.0:
        return float("inf")
    lam = min(line.wavelength.value for line in instrument.source.lines)
    return float(lam / (2.0 * np.sin(np.radians(tt_hi / 2.0))))


#: What :func:`_judge_magnetic_reach` can say, which a fit's steps record.
_MAGNETIC_REACH_CODES = ("MAGNETIC_P1_CHECK_CAPPED", "MAGNETIC_P1_CHECK_SKIPPED")


def _judge_magnetic_reach(statements: list[Structure], d_min: float, *,
                          to_data_dmin: bool, checked_to: float | None,
                          what: str, override: str
                          ) -> tuple[float | None, list[Diagnostic]]:
    """Check the caller's magnetic statements below ``P1_CHECK_DMIN``, once.

    The check made at construction reaches ``P1_CHECK_DMIN`` (1 Å), because
    construction has no data.  Data whose lowest d, ``d_min``, lies below it
    are fitted on lines that check never compared, so the first fit with such
    data compares the statements down to ``max(P1_CHECK_DMIN_CAP, d_min)``, or
    down to ``d_min`` itself when the caller passed the override
    (``to_data_dmin``), and refuses a phase in error as construction does
    (ruled by Mike, 2026-12-10).  ``checked_to`` is how far an earlier
    call already checked, so a later fit with the same or shallower data checks
    nothing (once per object and d range, never per stage or iteration).

    Returns the new ``checked_to`` and, where the data reach below what was
    checked, a ``MAGNETIC_P1_CHECK_CAPPED`` warning naming the data's lowest d,
    the d checked to and ``override``, the keyword that lifts the cap.  A phase
    the comparison cannot take (no tabulated neutron length) was checked to no
    d, so it gets its ``MAGNETIC_P1_CHECK_SKIPPED`` instead, and the warning is
    given for the others only.
    """
    from .crystallography.magnetic import validate

    if not statements or not d_min < validate.P1_CHECK_DMIN:
        return checked_to, []
    target = d_min if to_data_dmin else max(validate.P1_CHECK_DMIN_CAP, d_min)
    if checked_to is None or target < checked_to:
        for structure in statements:
            for phase in structure.phases:
                validate.refuse_if_invalid(phase, what, dmin=target)
        checked_to = target
    magnetic = [(ip, phase, validate._untabulated_species(phase))
                for structure in statements
                for ip, phase in enumerate(structure.phases)
                if phase.magnetic_symmetry is not None
                and any(a.moment is not None for a in phase.atoms)]
    found = [validate._skipped(phase, untabulated, f"phases.{ip}")
             for ip, phase, untabulated in magnetic if untabulated]
    if not d_min < checked_to or len(found) == len(magnetic):
        return checked_to, found
    return checked_to, found + [Diagnostic(
        level="warning", code="MAGNETIC_P1_CHECK_CAPPED",
        message=(
            f"the data reach d = {d_min:.4g} Å, and the magnetic phase(s) were "
            f"checked against their P 1 restatement down to d = {checked_to:g} Å "
            f"only, the default cap on that check's cost (P1_CHECK_DMIN_CAP); "
            f"the lines from {checked_to:g} Å down to {d_min:.4g} Å are fitted "
            f"unchecked."),
        where=["phases"],
        suggestion=(
            f"To check down to the data's lowest d, at a cost growing as 1/d³, "
            f"build it with {override}; first confirm the data's d range is "
            f"what the instrument measured."),
        value=d_min)]


def _one_call(method):
    """Run a fitting verb with its steps marked as one call's (``CALL_NOTE``).

    A refinement with no tree yet, which is one outside a project, gets no mark
    on the fit that starts it.
    """
    @wraps(method)
    def marked(self, *args, **kw):
        if self.history is None:
            return method(self, *args, **kw)
        with self.history._one_call():
            return method(self, *args, **kw)
    return marked


class Refinement:
    """Refine ``structure`` + ``instrument`` against a powder pattern.

    The input models are deep-copied; refined values are exposed on
    ``fitted_structure`` / ``fitted_instrument`` after :meth:`fit`.

    Borrowing git's split: this object is the *working tree* (mutable, holds
    the current parameter values), while :attr:`history` is an append-only DAG
    of immutable checkpoints.  Each stage auto-commits a node, so any
    intermediate state can be restored with :meth:`checkout` and continued
    down a different branch with :meth:`run_stage`.

    Pass ``history=False`` for the light path: no snapshots, no per-stage
    statistics, no serialisation.  A ``history`` path that already holds a log
    raises ``FileExistsError`` here, because a log holds one tree (WP-2031);
    continue one with :meth:`from_node` on the loaded tree.

    A magnetic phase is checked against its own P 1 list here, to d = 1 Å, and
    refused if the two disagree (``MAGNETIC_P1_MISMATCH``).  The first
    :meth:`fit` or :meth:`run_stage` whose data reach below 1 Å checks it once
    more, down to the data's lowest d or 0.5 Å, whichever is larger, and data
    below 0.5 Å carry ``MAGNETIC_P1_CHECK_CAPPED``.
    ``magnetic_check_to_data_dmin=True`` checks down to the data's lowest d
    instead, at a cost growing as 1/d³.
    """

    def __init__(self, structure: Structure, instrument: Instrument, *,
                 backend: str = "numpy", solver: str = DEFAULT_SOLVER,
                 history: bool | str | Path | RefinementTree = True,
                 magnetic_check_to_data_dmin: bool = False):
        from .backend.api import check_backend
        from .crystallography.magnetic.validate import check_verify

        check_backend(backend)
        check_choice("solver", solver, SOLVERS)
        check_verify(magnetic_check_to_data_dmin, "magnetic_check_to_data_dmin")
        # No axis fence here.  It used to be one — the parameter table this
        # constructor builds reached for a wavelength a bank does not carry, so
        # a ``neutron_tof`` instrument had to be refused where it stood or the
        # failure was an AttributeError about a missing attribute.  The table
        # now registers the bank's calibration instead (``params.vector``), so
        # a Refinement over a bank is a legitimate object; what the *pattern*
        # is is not known until ``fit``, and that is where the matched-pair
        # check belongs (:func:`~rietx.schemas.pattern.require_matched_axis`).
        self._backend = backend
        self._solver = solver
        self.structure = with_own_width(structure, instrument.source).model_copy(deep=True)
        #: ``SITE_TWINS_MERGED`` findings a verb has made and no result has
        #: yet carried (#1007): the schema is strict and has no channel, so a
        #: verb that takes a structure in merges its twin sites and the next
        #: ``fit``/``run_stage`` says so (:meth:`_drain_twin_findings`).
        self._twin_findings: list[Diagnostic] = []
        self._merge_twins()
        # A magnetic group has to be a symmetry of the structure it decorates
        # (issue #597).  Judged here, where a statement enters a fit, and not
        # on the schema or at compile: a refined phase whose group-related
        # copies were listed separately (the supercell builder's, a file's)
        # has drifted apart once B, occupancy or coordinates were freed, and
        # must still validate and read back.  The package's own constructions
        # (``branch``, ``_trial``, ``from_node``, a series' later patterns) hand
        # this a structure a fit already moved and run under
        # :func:`_refined_state`: refined state is never re-judged, only a
        # caller's statement is.
        #: the caller's magnetic statement, checked below ``P1_CHECK_DMIN`` at
        #: the first fit whose data reach there (:func:`_judge_magnetic_reach`);
        #: empty for refined state, which is never re-judged
        self._magnetic_statement: list[Structure] = []
        self._magnetic_to_data_dmin = magnetic_check_to_data_dmin
        #: how far down in d that check has run, ``None`` until it has
        self._magnetic_checked_to: float | None = None
        #: its ``MAGNETIC_P1_CHECK_CAPPED`` warning, for the next result
        self._reach_findings: list[Diagnostic] = []
        if _JUDGE_GROUPS.get():
            _judge_magnetic_groups(self.structure)
            self._magnetic_statement = _magnetic_statement([self.structure])
        self.instrument = instrument.model_copy(deep=True)
        #: λ per line as *declared*, snapshotted once here at construction — the
        #: wavelengths on the instrument this ``Refinement`` was built with.
        #: ``WAVELENGTH_CALIBRATION`` measures a refined λ against this, so
        #: every verb (``fit``/``run_stage``) reports the move *cumulatively*
        #: from the truly-declared value rather than from the previous call's
        #: answer, matching the joint path (``joint.py`` snapshots at
        #: construction for the same reason).  A deliberate model ``edit`` that
        #: replaces the instrument redefines it; a ``checkout`` to an earlier
        #: node does **not**, and a ``branch`` inherits the root's reference
        #: rather than re-declaring its own — see
        #: ``_wavelength_calibration_diagnostics``.
        self._declared_wavelengths = _declared_wavelengths(self.instrument)
        # Resolve a capillary µR from composition once, here, rather than per
        # stage: µR is a property of the specimen as mounted, so it must not
        # chase the refinement.  Writing it onto the (already copied)
        # instrument makes the value visible in ``fitted_instrument`` and in
        # every history snapshot instead of hiding inside the compiled model.
        self._mu_r_source, self._mu_r_skipped = _resolve_specimen_absorption(
            self.structure, self.instrument)
        self.result_: RefinementResult | None = None
        #: The covariance ``result_``'s esds were read off, kept in memory beside
        #: it and never serialized (the Identifiability argument: the Jacobian
        #: does not survive fit time).  ``(result, table, theta,
        #: stderr_internal, correlation)``, the answer-producing stage's own, so
        #: a caller that needs a correlation between two parameters the
        #: top-|ρ| list truncated can take it from the **same** compile as the
        #: σ's it multiplies — never from the run's ``HIGH_CORRELATION``
        #: findings, which keep the worst |ρ| across every stage.  The result
        #: rides in the tuple so a reader can check it holds the covariance of
        #: the result it was handed.  ``None`` until a fit returns, and dropped
        #: with ``result_``.
        self._answer_covariance: tuple | None = None
        #: what :meth:`report` and :meth:`reflection_table` read beside
        #: ``_model``, frozen with ``result_`` (:meth:`_freeze_answer`), and
        #: dropped with it.
        self._answer: dict | None = None
        #: the last ``fit(stage_reports=True)`` run's trajectory, one
        #: :class:`~rietx.report.StageReport` per completed stage (WP-1058).
        #: Empty after a fit that was not asked for one — a report is *derived*
        #: from a result, so it is carried beside ``result_`` rather than
        #: inside it (the arrow's direction is why ``schemas/results.py``
        #: cannot import the report contract at all).
        self.stage_reports_: list[StageReport] = []
        #: wall seconds those rungs took to build, which the fit's ``fit_end``
        #: event carries as ``stage_report_seconds`` (WP-1335)
        self._stage_report_seconds = 0.0
        self._model: CompiledModel | None = None
        #: the peak cut the last answer was measured at, as ``compile_model``
        #: keywords, for :meth:`_peak_cut` on a tree with no history (WP-2235).
        #: Set beside ``result_`` and, unlike it, kept through an edit: the
        #: object has still fitted.  Never carried into a trial.
        self._fit_cut: dict[str, float] = {}
        #: whether ``fit`` and ``run_stage`` compute the profile interval of
        #: the modulus of each site with a moment angle the stationary-angle
        #: test left out of the answer stage's covariance, and of an angle a
        #: free flat rotation stopped (WP-2060, WP-2354;
        #: ``parameter_interval.attach_stationary_intervals``).  ``False`` on a
        #: tree the package runs for itself and discards: :meth:`_trial` sets
        #: it, which is also what keeps the interval's own refits from
        #: starting intervals of their own, and so does every package fit
        #: built without one (``strategy.magnetic._fit``).
        self._auto_intervals = True
        #: a trial that evaluates and refines nothing (:meth:`_evaluated`)
        self._evaluating = False
        #: the rows a package trial holds fixed, each on its own (WP-2341,
        #: A9; :meth:`_pin`).  Empty on every tree a caller holds.
        self._pins: tuple[str, ...] = ()
        #: whether ``fit`` and ``run_stage`` refit each mixed-occupancy
        #: position with its moment held at zero, the statistic its support
        #: verdict is read on (issue #1692, the #1725 build;
        #: ``strategy.cosited_support.attach_position_support``).  Two refits a
        #: position, so unlike ``_auto_intervals`` it stays on in the solve's
        #: and a series' own fits, whose eligibility reads that verdict;
        #: :meth:`_trial` turns it off, which also keeps the refits from
        #: starting refits of their own.
        self._auto_support = True
        #: ``(result, {group dof0 paths: PositionNull})``: those refits, keyed
        #: to the result they were measured against.  Never serialized, and
        #: dropped with ``result_``.
        self._position_nulls: tuple | None = None
        #: whether ``run_stage`` stops after the statistics and returns a
        #: :class:`_ProfileRefit` in place of a result (WP-2354, C1a).  Only a
        #: trial whose caller reads nothing else sets it, through
        #: :meth:`_trial`; ``fit`` ignores it.
        self._statistics_only = False
        #: whether a stage leaves the support hold out: no hold at its start
        #: (:func:`_hold_unsupported_phases`) and no collapse at its answer
        #: (WP-2018 Q8).  Only the profile interval's refits set it, through
        #: :meth:`_trial`.  A profile likelihood is over one model, the fit's,
        #: so its refits hold only what the fit held, which
        #: ``parameter_interval._walk`` fixes by name; a hold re-decided at a
        #: pinned value froze a cell the fit refined and put an end on a step
        #: the hold made.  ``fit`` ignores it.
        self._fit_holds_only = False
        #: the two plan settings a stage reads, as the last ``fit`` or
        #: ``run_stage`` ran them (WP-2002, B1): the keywords of
        #: :meth:`run_stage`, so a fit the package runs on the caller's behalf
        #: and discards (the profile interval, the fraction profile, a rival
        #: or verify trial) passes them on with ``**`` and answers under the
        #: hold the caller chose rather than the default.  Set beside
        #: ``result_``, because every such trial reads that result, and
        #: carried by :meth:`_carry_into`, so :meth:`_trial` inherits it.
        #: ``window_area_tol`` is the answer stage's window fraction, a plan's
        #: closing stage's (WP-2002, the sixth round's Q1 and Q2): a trial that
        #: compares its χ² with the fit's must compile the same windows, since
        #: the 2 % and 0.1 % windows of one answer differ by 37-1730 in χ².
        #: ``shift_over_esd_tol`` is the answer stage's shift test (WP-2317), so
        #: a trial stops as the fit's own last stage did.
        self._plan_settings: dict[str, float | None] = {
            "correlation_guard": CORRELATION_GUARD,
            "phase_support_sigma": PHASE_SUPPORT_SIGMA,
            "window_area_tol": None,
            "shift_over_esd_tol": SHIFT_OVER_ESD_TOL}

        # history state
        self.history: RefinementTree | None = None
        self._history_spec = history
        self._head_id: str | None = None
        #: the project's name where ``Project.open(read_only=True)`` built this
        self._read_only: str | None = None
        if isinstance(history, RefinementTree):
            self.history = history
            self._head_id = history.head
        elif isinstance(history, str | Path):
            # before any fit is paid for; ``RefinementTree.for_data`` asks
            # again when the tree is made, for a file written in between
            refuse_existing_log(history)

        # carried across calls so a checkout can be continued
        self._mode: Mode = "rietveld"
        #: The fit window, **on the pattern's own abscissa** — degrees on a
        #: constant-wavelength scan, *microseconds* on a time-of-flight bank.
        #: The name says 2θ and, since T-1c, that is true of one of the two
        #: arms rather than of both.
        #:
        #: It is kept anyway, deliberately: ``two_theta_limits`` is a public
        #: keyword on :meth:`fit`, :meth:`run_stage` and :meth:`suggest`, is
        #: persisted as a ``RefinementState`` field, and reaches ``project.py``,
        #: ``sequential.py``, ``joint.py`` and ``gui/session.py``.  Renaming it
        #: is a public-API deprecation with a state migration, and mixing one
        #: into the change that routes a forward model would make two things
        #: reviewable as one.  It is written down here instead.
        self._two_theta_limits: tuple[float, float] | None = None
        #: what the last stage left free: the plan's state between fits
        #: (WP-2341, clause 8).  A row set ``True`` on the models is freed on
        #: top of it by every table build, and one set ``False`` is held.
        self._free_paths: list[str] = []
        #: ``instrument.profile.y`` as the last stage that refined it left it,
        #: ``None`` until one has.  Compared with the Y a report reads
        #: (:meth:`_instrument_y_refined`)
        self._fitted_y: float | None = None
        #: paths the *last* stage held because the data could not see their
        #: phase (WP-1301).  Carried between stages rather than lifted at the
        #: end of one, because the free set a stage ends with is the set its
        #: solve used and everything downstream — the esd map, the guard, the
        #: statistics' ``n_free`` — is indexed by it.  So the lift happens at
        #: the *start* of the next stage, which is also where the hold is
        #: re-decided: a hold is a claim about one stage's data, never a change
        #: to what the caller asked to refine.
        self._held: list[str] = []
        self._pending_reflections: list[ReflectionState] = []
        #: each phase's orbit split, decided once at the start of a ``fit()``
        #: or ``run_stage()`` and handed to every compile that call makes, so
        #: no stage and no closing compile changes a site's multiplicity
        #: (WP-2052).  ``None`` outside a call: a compile then decides it from
        #: the coordinates, as a fresh ``Refinement`` does.
        self._orbit_split: list | None = None
        #: this refinement's own constraints (WP-1070), path → the affine
        #: dependence declared for it.  The one authority for *which* ties
        #: ``untie`` can release: the symmetry ties are rederived by every
        #: ``ParameterTable`` build and are absent here, which is what
        #: ``untie`` and ``TieSpec.user`` read.  The caller declares them, and
        #: a stage's ``tie_axial_ratios`` adds one (:meth:`_tie_axial_ratios`, WP-2012).
        self._ties: dict[str, TieSpec] = {}
        #: the H/L a series carried in from a pattern whose plan tied the
        #: axial pair, or ``None``.  Such a value declares no slit height
        #: (:func:`~rietx.model.forward.axial_tie_fits`).
        self._carried_axial_hl: float | None = None
        #: named variables (WP-1119), bare name → its ``Parameter``.  The one
        #: authority, and one step beyond ``_ties``: a tie is not a property of
        #: the models, and a variable is not *in* them at all — there is no
        #: field for ``apply_to_models`` to write, so this dict is where its
        #: value lives between table builds and what ``snapshot`` persists.
        self._variables: dict[str, Parameter] = {}
        #: of those, the ones the most recent table build actually declared —
        #: what ``TieSpec.user`` is answered from, so a row names whose tie is
        #: *in force* on it rather than whose was asked for
        self._applied_ties: set[str] = set()
        #: what :meth:`fit` last ran, for :meth:`summary` alone — nothing
        #: computes from these, only prints them back (WP-1302)
        self._last_plan: RefinementPlan | None = None
        #: the plan a re-fit collapsed into ``_last_plan``'s one stage, or
        #: ``None`` when the last fit ran its plan as given (WP-2224)
        self._refit_plan: RefinementPlan | None = None
        #: what the running ``fit`` says of a wavelength its calibration held
        self._wavelength_note: Diagnostic | None = None
        #: a tube's fixed wavelength the calibration passed over, which
        #: ``HOLD_BLOCKED_PLAN`` leaves to ``StageResult.blocked_by_hold``
        self._tube_wavelength: frozenset[str] = frozenset()
        self._sigma_from_file: bool | None = None
        self._excluded_regions: list[tuple[float, float]] = []
        #: the pattern the last fit or stage was given, every measured point
        #: included, for :meth:`write_cif`'s pattern block (WP-1933)
        self._fit_pattern: PatternData | None = None
        #: :func:`_refit_key` of the state the last accepted :meth:`fit` left,
        #: or ``None`` (WP-2224).  A fit whose start has this key is a re-fit
        #: and runs one stage.  Written as a note on the answer's node too
        #: (:data:`REFIT_KEY_NOTE`), so a checkout to that node, or a project
        #: reopened at it, is a re-fit as well.
        self._refit_key: str | None = (
            _node_refit_key(history, history.head)
            if isinstance(history, RefinementTree) else None)
        #: the paths that fit's plan freed (:data:`REFIT_FREES_NOTE`), or
        #: ``None``.  A plan freeing anything outside it is not a re-fit.
        self._refit_frees: frozenset[str] | None = (
            _node_refit_frees(history, history.head)
            if isinstance(history, RefinementTree) else None)
        #: how the last :meth:`fit` treated a re-fit, for :meth:`summary`'s
        #: plan line: ``None`` (not one), ``"single"``, ``"fallback"``, or the
        #: paths that made it run staged
        self._refit_how: str | list[str] | None = None

    # ------------------------------------------------------------------
    # history plumbing
    # ------------------------------------------------------------------
    def _ensure_history(self, data: PatternData,
                        plan: RefinementPlan | None = None) -> RefinementTree | None:
        """Create the tree on first use (it needs the pattern to fingerprint)."""
        spec = self._history_spec
        if self.history is None:
            if not spec:
                return None
            path = None if spec is True else spec
            self.history = RefinementTree.for_data(
                data, path=path, plan=plan, package_version=_VERSION)
        if len(self.history) == 0:
            root = self.history.add(
                parents=[], action=NodeAction(kind="root"), state=self.snapshot())
            self._head_id = root.id
        return self.history

    def _before_write(self) -> None:
        """Refuse a verb that commits a step, while nothing has moved yet.

        Raises ``ProjectInUseError`` when another program writes this history
        (:meth:`RefinementTree._check_writer`).  First in every such verb, since
        each changes the model before it records it (WP-2397).
        """
        if self.history is not None:
            self.history._check_writer()

    def _hold_project(self) -> "_writer.Claim | None":
        """Claim the project a fit is about to write, until ``_writer.release``.

        ``None`` for a history that is not a project's, which has nobody to
        tell.  A window's own fit shares the claim its window already has.
        """
        self._before_write()
        tree = self.history
        root = (None if tree is None or tree.path is None
                else _writer.project_root_of(tree.path))
        return None if root is None else _writer.hold(root)

    def _project_hint(self) -> Path | None:
        """``<project>.rex/live`` when this refinement was built from a project.

        A ``Refinement`` holds no back-reference to a ``Project``, and giving it
        one so that telemetry could find a directory would be a coupling bought
        for a default. This derives the answer instead: a history tree whose
        file sits beside a ``project.json`` is a project's tree.

        **Both attributes are optional**, so this is two ``is not None`` tests
        before one ``exists()`` a run, and it answers ``None`` rather than
        raising. :attr:`history` is ``None`` until :meth:`_ensure_history` has
        run, and ``RefinementTree.path`` is ``None`` for an in-memory tree,
        which is what ``history=False`` and every synthetic fixture produce.

        ``Project.fit`` sets the same directory as a ``telemetry=`` default and
        never depends on this, which is the point: the project stays the only
        place that *knows* its own path, and this is the fallback for a bare
        ``ref.fit()`` on the refinement a project handed out. The import is
        deferred because ``project.py`` imports this module; it is also free in
        the only case that reaches it, since a tree beside a ``project.json``
        means ``project.py`` is already imported in this process.
        """
        tree = self.history
        if tree is None or tree.path is None:
            return None
        parent = Path(tree.path).parent
        from .project import LIVE_DIR, PROJECT_JSON
        if not (parent / PROJECT_JSON).exists():
            return None
        return parent / LIVE_DIR

    def _peak_cut(self) -> dict[str, float]:
        """The peak cut of the fit that produced the working state, as
        ``compile_model`` keywords; empty where nothing has fitted (WP-2235).

        With a history it is the nearest stage node at or above the head,
        through :func:`recorded_window_tol` as ``refine.replay`` reads a stage
        node's, so an edit, a checkout and a reopened project all read it.
        Without one it is the last answer's compile, kept through an edit.
        ``predict`` on a grid and the GUI preview both read it here.
        """
        tree, head = self.history, self._head_id
        if tree is None or head is None:
            return dict(self._fit_cut)
        for node in reversed(tree.lineage(head)):
            if node.action.kind == "stage":
                cut = {"window_area_tol": recorded_window_tol(
                    node.action.window_area_tol)}
                if node.action.window_slack_deg is not None:
                    cut["window_slack_deg"] = node.action.window_slack_deg
                return cut
        return {}

    def _invalidate_fit(self) -> None:
        """Drop everything that described the previous values.

        One place rather than four, because the set grows: the fitted curve and
        statistics went stale together long before the trajectory joined them
        (WP-1058), and a rung is a statement *about a state* — it goes stale
        exactly when ``result_`` does.
        """
        self._model = None
        self.result_ = None
        self._answer_covariance = None
        self._answer = None
        self._position_nulls = None
        self.stage_reports_ = []

    def _freeze_answer(self) -> dict:
        """What :meth:`report` and :meth:`reflection_table` read, beside ``_model``.

        Taken when the result is built, because the models are the working
        state and the result is not: a later fit that is cancelled keeps the
        stages it completed and the previous result, and a view that read the
        live models then would pair those values with this result's model
        (WP-1421; the joint fit's ``JointRefinement._freeze_answer``).
        """
        table = ParameterTable(self.structure, self.instrument)
        # the model's moment frames are the last stage's, not this table's (#598)
        table.pull_moment_frames(self._model)
        values = table.decode(table.x0())
        return {"values": values,
                "instrument_y_refined": self._instrument_y_refined(values),
                "structure": self.structure.model_copy(deep=True),
                "instrument": self.instrument.model_copy(deep=True),
                "held": list(self._held),
                "free_paths": list(self._free_paths)}

    def _instrument_y_refined(self, values: dict[str, float]) -> bool:
        """Whether the Y in ``values`` is one a stage here refined (WP-2348).

        Read off what each solve moved, ties included, and not off the plan or
        the free set: a later stage that fixes Y, or holds it beside a free
        ``lor_strain`` (``StageResult.width_twins_held``), leaves the value
        this specimen gave it.  The value is compared because
        :meth:`set_values`, an edit or a checkout can write another one.
        """
        return (self._fitted_y is not None
                and values.get(INSTRUMENT_Y) == self._fitted_y)

    def _recompute_answer(self, data: PatternData, *, covariance: bool = True) -> None:
        """Give the head node its result back, without a fit (WP-2391).

        A checkout leaves ``result_`` empty, since a node stores its state and
        its metrics and no curve.  A window that watches another process's
        project has only nodes, so it recomputes the head's curves and compiled
        model by :func:`replay`'s evaluate-only path.  The statistics and each
        refined value's esd are the ones the fit recorded, where the node
        still holds a fit's values: a stage measures itself on the windows it
        started from, so a replay of it can differ (4.84 % for 4.49 % on one
        intermediate stage).

        The covariance is computed again too, since a node keeps each
        parameter's own esd and nothing between two of them (WP-1990): one
        Jacobian at the fitted step's stored values, no fit, checked against
        the esds the step recorded (:mod:`rietx.optimize.step_covariance`).
        So the weight fractions, the volumes, the distances and :meth:`report`
        carry the esds they had after the fit, and one the check refuses is
        absent.  The same Jacobian gives ``result_.identifiability``, which no
        node stores either.  A node that only freed, held or tied a parameter
        still holds its fit's values, so it is given that fit's result.  Writes
        nothing, and no node.

        ``covariance=False`` leaves that part out and marks the answer
        ``esds_due``: a window draws the curve first and asks again.
        """
        self._take_answer(self._drawn_answer(data, covariance=covariance))
        self._fit_pattern = data

    def _drawn_answer(self, data: PatternData, *, covariance: bool = True) -> tuple:
        """The head's answer as :meth:`_take_answer` reads it, nothing changed here.

        Two sets of agreement numbers describe a fitted step, and they can
        differ.  ``result_`` takes the recorded ones, which History lists.
        ``file_statistics`` are the drawn curve's own, which a file with that
        curve in it states (:meth:`_file_result`): a fit's result is measured
        on one more compile at its answer (:meth:`_final_compile`), and a
        replay is that compile.
        """
        tree = self._require_history()
        # this refinement's own head: a branch shares the tree and not the head
        node = tree[self._head_id or "head"]
        fit = tree._fit_behind(node.id)
        result, model, table, measured, held = _replay_parts(
            tree, node.id if fit is None else fit.id, data,
            esds=None if fit is None else "all" if covariance else "recorded")
        result.node_id = node.id
        # a step with no recorded esd had none to lose
        result._derived_esds_lost = (
            fit is not None and covariance and bool(fit.metrics.stderr)
            and (measured is None or bool(measured.withheld)))
        if result._derived_esds_lost and result.qpa is not None and any(
                q.weight_fraction_stderr is None for q in result.qpa.phases):
            result.qpa.esd_basis = (
                "a blank or absent esd is not known. The fit's correlations could "
                "not be computed again at this step of the history")
        recorded = None if fit is None else fit.metrics.statistics
        fits_step = fit is not None and _fits_the_step(fit, model)
        filed = result.statistics
        if recorded is not None:
            if not fits_step:
                filed = recorded.model_copy()
            # the solve's, which an evaluation has none of
            filed.max_shift_over_esd = recorded.max_shift_over_esd
            result.statistics = recorded.model_copy()
        else:
            # no fit stands behind these values, and the model is stated as
            # ``evaluate`` states it
            result.diagnostics = (
                _model_diagnostics(self.structure, self.instrument, self._mode)
                + result.diagnostics + standard_width_diagnostics(self.structure))
        return result, model, table, measured, held, {
            "fitted": fit is not None, "fits_step": fits_step,
            "file_statistics": filed,
            # its regions as they were: a project changes the list in place
            "drawn_on": data.model_copy(
                update={"excluded_regions": list(data.excluded_regions)}),
            # its esds of several parameters have not been looked for yet
            "esds_due": fit is not None and not covariance}

    def _take_answer(self, drawn: tuple) -> None:
        """Make :meth:`_drawn_answer`'s answer the one on hand."""
        result, model, table, measured, held, facts = drawn
        # an edit in another thread may have moved the head while this compiled,
        # and dropped the result this would put back beside its values
        if self._head_id != result.node_id:
            return
        self._model = model
        self._answer_covariance = (None if measured is None else (
            result, table, measured.theta, measured.stderr,
            measured.correlation, measured.subspace))
        self._answer = self._freeze_answer() | {
            "from_node": True,
            "held": held,
            "instrument_y_refined": _y_refined_in(self.history, result.node_id)} | facts
        # the models carry their esds, as after a fit: the CIF reads them off
        # the frozen pair, and an instrument profile or a GSAS-II phase file
        # off the working one, whose own table writes its own values back
        _apply_esds(table, result.parameters, self._answer["structure"],
                    self._answer["instrument"])
        _apply_esds(ParameterTable(self.structure, self.instrument),
                    result.parameters, self.structure, self.instrument)
        # and what a fit leaves of its pattern, for the CIF's loop and summary()
        self._sigma_from_file = facts["drawn_on"].sigma is not None
        self._excluded_regions = list(facts["drawn_on"].excluded_regions)
        self.result_ = result

    def _have_answer(self) -> bool:
        """Whether a fit's answer is on hand, computed again after a move.

        A checkout empties ``result_``, since a step keeps no curve.  Where the
        step still holds a fit's values its answer can be computed again on the
        pattern of the last fit (or the project's), so :meth:`report` and the
        writers call this and answer as they did after the fit.  It is not done
        in :meth:`checkout`: most moves want the values alone.  Raises where the
        answer would describe other points than the step fitted.
        """
        if self.result_ is None and self.history is not None \
                and self._fit_pattern is not None \
                and self.history._fit_behind(self._head_id or "head") is not None:
            data = self._fit_pattern
            self._recompute_answer(data)
            if (why := self._cannot_write()) is not None:
                self._invalidate_fit()
                raise RuntimeError(why)
            # a caller here holds one set of numbers, the ones a file states
            self.result_ = self._file_result()
            if self._answer_covariance is not None:
                self._answer_covariance = (self.result_, *self._answer_covariance[1:])
        return self.result_ is not None

    def _need_file_answer(self) -> None:
        """Raise unless a file may state the answer on hand (:meth:`_cannot_write`)."""
        if not self._have_answer():
            raise RuntimeError("call fit() first")
        if (why := self._cannot_write()) is not None:
            raise RuntimeError(why)

    def _cannot_write(self) -> str | None:
        """Why no file may state the answer on hand, or ``None`` (WP-1990).

        The one gate of every file built from a result, here and in the window.
        A fit's own answer passes.  One computed again from a step passes where
        a fit gave the step's values and it was drawn on the channels that fit
        counted: a file must not state a number the step did not have.  An esd
        that was not found again stops no file.  It is absent there, and the
        file says it is not known (``RefinementResult._derived_esds_lost``).
        """
        answer = self._answer or {}
        if not answer.get("from_node"):
            return None
        step = f"step {self.result_.node_id}"
        if not answer["fitted"]:
            return (f"{step} was never fitted: its curve is calculated at its "
                    "values. Refine from it first")
        if not answer["fits_step"]:
            return (f"{step} was fitted over other points than this project fits "
                    "now, so its Rwp is not this curve's. The excluded regions "
                    "have probably changed since: put them back, or refine from "
                    "it. That adds a step, and values may move slightly")
        return None

    def _file_result(self) -> RefinementResult:
        """``result_`` as a file states it: the agreement numbers are those of
        the curve in it (:meth:`_drawn_answer`).  A fit's own is itself."""
        filed = (self._answer or {}).get("file_statistics")
        if filed is None or filed == self.result_.statistics:
            return self.result_
        return self.result_.model_copy(update={"statistics": filed})

    def _require_history(self) -> RefinementTree:
        if self.history is None:
            # the tree is built at the first fit (``_ensure_history``), so a
            # ``history=True`` refinement lands here too until it has run one
            if self._history_spec:
                raise RuntimeError(
                    "this Refinement has no history yet; the tree is built "
                    "when the first fit runs, so call fit() or run_stage() "
                    "first")
            raise RuntimeError(
                "this Refinement has no history; construct it with "
                "history=True (the default) or history='path.jsonl' to enable "
                "checkpoints and branching")
        return self.history

    def snapshot(self, *, model: CompiledModel | None = None) -> RefinementState:
        """The full state needed to reconstruct this refinement exactly."""
        return RefinementState(
            structure=self.structure.model_copy(deep=True),
            instrument=self.instrument.model_copy(deep=True),
            mode=self._mode,
            free_paths=list(self._free_paths),
            two_theta_limits=self._two_theta_limits,
            reflections=_extract_reflections(model or self._model),
            ties={p: s.model_copy(deep=True) for p, s in self._ties.items()},
            variables={n: v.model_copy(deep=True)
                       for n, v in self._variables.items()},
        )

    def _record(self, tree: RefinementTree, action: NodeAction, model: CompiledModel,
                table: ParameterTable, outcome, diagnostics,
                held_scales: set[int] | None = None,
                window_loss: float | None = None,
                curves: tuple[np.ndarray, np.ndarray] | None = None) -> str:
        # ``curves``: the stage's own evaluation at this answer
        # (``_StageHold.curves``), never a second one (WP-2354, C2)
        y_calc, y_bkg = (curves if curves is not None else
                         model.evaluate_with_background(table.decode(outcome.theta)))
        stats = compute_statistics(model.y_obs, y_calc, model.sigma,
                                   n_free=count_free_parameters(model, table),
                                   y_background=y_bkg)
        stats.max_shift_over_esd = outcome.max_shift_over_esd  # copied, never derived
        # the node records the esds the stage's result reports, a tie the
        # data determine included (WP-2230)
        stderr = (table.stderr_physical(
            outcome.theta, outcome.stderr_internal, outcome.correlation,
            discarded=getattr(outcome, "discarded_subspace", None))
                  if outcome.stderr_internal is not None else {})
        metrics = NodeMetrics(
            statistics=stats, status=outcome.status, n_iterations=outcome.n_iterations,
            cost_initial=outcome.cost_initial, cost_final=outcome.cost_final,
            stderr=stderr, held_scale_phases=sorted(held_scales or ()),
            window_loss=window_loss)
        node = tree.add(
            parents=[self._head_id] if self._head_id else [],
            action=action, state=self.snapshot(model=model),
            metrics=metrics, diagnostics=diagnostics)
        self._head_id = node.id
        return node.id

    # ------------------------------------------------------------------
    # branching
    # ------------------------------------------------------------------
    def checkout(self, node_id: str) -> "Refinement":
        """Restore the state recorded at ``node_id`` (a node id or a tag).

        Mutates this object's working state, like ``git checkout``.  The node
        itself is untouched.  A project's log records the move, so it raises
        ``ProjectInUseError`` while another program writes the project.  To read
        a step without moving to it, take ``history[node_id].state``.
        """
        tree = self._require_history()
        node = tree[node_id]
        if node.id != tree.head:    # moving the head is a write; opening is not
            self._before_write()
        self._restore_state(node.state)
        self._head_id = node.id
        self._refit_key = _node_refit_key(tree, node.id)
        self._refit_frees = _node_refit_frees(tree, node.id)
        tree.set_head(node.id)
        return self

    def _merge_twins(self) -> None:
        """Put every twin site of the working structure on its special position.

        The one call every verb that brings a structure in makes
        (construction, :meth:`edit`, :meth:`set_values`, :meth:`checkout`):
        ``Phase`` validation is strict and moves nothing, and a coordinate
        assigned after a phase was built never re-validates it.  What moved is
        held in ``_twin_findings`` for the next result.
        """
        before = self.structure
        found: list[Diagnostic] = []
        self.structure = merge_site_twins(self.structure, diagnostics=found)
        self._carry_twin_moves(numbering_moves(before, self.structure), found)
        self._twin_findings.extend(found)

    def _carry_twin_moves(self, moves: dict, found: list[Diagnostic]) -> None:
        """Carry holds, user ties and free paths through the DOF renumbering of a merge.

        A site whose symmetry changes (onto or off a special position) renumbers
        its coordinate DOFs, so a hold on ``dof.1`` (y on the general position)
        would read z on the mirror and keep the wrong coordinate fixed with
        nothing saying so.  Each register
        follows its DOFs (:func:`~.crystallography.twins.carry_constraints`;
        a hold onto the coupled direction where the position couples
        coordinates), and what cannot follow is dropped and named in the
        site's ``SITE_TWINS_MERGED`` message.

        An atom removed, inserted or reordered ahead of a site changes its
        number whether or not its DOFs moved, so every register is first read
        into the new structure's atom numbering
        (:meth:`~.crystallography.twins.NumberingMoves.renumber`), and a
        constraint on an atom the new structure no longer has is dropped and
        named in a warning (#1264).  Without it a hold on the atom after a
        removed one held its neighbour.
        """
        if "_ties" not in self.__dict__:
            return            # construction: no constraint has been declared yet
        if isinstance(moves, NumberingMoves) and moves.atoms:
            self._renumber_registers(moves.renumber, "an atom")
            moves = moves.in_new_numbering()
        sites = sorted({site_of(path) for path in moves})
        for site in sites:
            site_moves = {p: m for p, m in moves.items() if site_of(p) == site}
            _, ties, free, notes = carry_constraints(
                site_moves, holds=[], ties=self._ties,
                free_paths=self._free_paths)
            self._ties = ties
            self._free_paths = free
            self._held = [new for p in self._held
                          if (new := (site_moves[p][0] if p in site_moves else p))]
            if not notes:
                continue
            # the findings and the paths the caller sees read the new numbering
            site = moves.new_site(site) if isinstance(moves, NumberingMoves) else site
            self._say_on_site(site, notes, found)

    @staticmethod
    def _say_on_site(site: str, notes: list[str], found: list[Diagnostic]) -> None:
        """Add ``notes`` to ``site``'s merge finding, or a finding of its own."""
        for n, d in enumerate(found):
            if d.code == "SITE_TWINS_MERGED" and d.where == [site]:
                found[n] = d.model_copy(update={
                    "message": d.message + " Constraints: "
                    + "; ".join(notes) + "."})
                return
        what = ("coordinate directions and anisotropic ADP patterns"
                if any(".adp." in n for n in notes) else "coordinate directions")
        found.append(Diagnostic(
            level="warning", code="SITE_DOFS_RENUMBERED", where=[site],
            message=(f"site {site} changed its site symmetry, so its {what} "
                     f"were renumbered: " + "; ".join(notes)
                     + "."),
            suggestion=f"check the holds and ties on this site's "
                       f"{what.replace(' directions', 's')} against "
                       f"parameters()."))

    def _renumber_registers(self, renumber: Callable[[str], str | None],
                            what: str, *, stacklevel: int = 4) -> None:
        """Read every constraint register through ``renumber``, a new numbering.

        ``renumber`` is :meth:`NumberingMoves.renumber` for atoms and phases,
        or :func:`~.crystallography.twins.renumber_entry` for the lists whose
        entries carry no label (a manual background's points, WP-2382).  A
        path on an item that is gone, whose number another item now has, is
        dropped, and a tie with it when its target or any source is
        (:func:`~.crystallography.twins.item_moves`).  A dropped tie is named
        in one warning, ``what`` naming the item, the way ``_apply_ties``
        names a tie that stopped applying; a free path is the plan's to
        re-declare and goes without one.  A fix needs no renumbering: it is
        the item's own refine setting, so it moves with the item and leaves
        with it (WP-2341).  ``stacklevel`` points the
        warning at the caller's line: four through :meth:`_carry_twin_moves`,
        three from :meth:`edit` itself.
        """
        dropped: list[str] = []
        self._free_paths = list(dict.fromkeys(
            new for p in self._free_paths if (new := renumber(p))))
        self._held = [new for p in self._held if (new := renumber(p))]
        ties: dict[str, TieSpec] = {}
        for target, spec in self._ties.items():
            new_target = renumber(target)
            terms = [(renumber(p), c) for p, c in spec.terms]
            if new_target is None or any(p is None for p, _ in terms):
                dropped.append(f"the tie {target} = {spec.describe()}")
                continue
            ties[new_target] = spec.model_copy(update={"terms": terms})
        self._ties = ties
        if dropped:
            warnings.warn(
                f"{len(dropped)} constraint(s) named {what} this model no longer "
                f"has and were dropped: {'; '.join(dropped)}.", UserWarning,
                stacklevel=stacklevel)

    def _check_magnetic_reach(self, data: PatternData,
                              two_theta_limits: tuple[float, float] | None,
                              where: str) -> None:
        """:func:`_judge_magnetic_reach` on this object's statement and ``data``;
        its warning waits in ``_reach_findings`` for the result."""
        if not self._magnetic_statement:
            return
        require_matched_axis(data, where, instrument=self.instrument)
        self._magnetic_checked_to, self._reach_findings = _judge_magnetic_reach(
            self._magnetic_statement,
            _data_d_min(data, self.instrument, two_theta_limits),
            to_data_dmin=self._magnetic_to_data_dmin,
            checked_to=self._magnetic_checked_to, what="Refinement",
            override="Refinement(..., magnetic_check_to_data_dmin=True)")

    def _drain_reach_findings(self) -> list[Diagnostic]:
        out, self._reach_findings = self._reach_findings, []
        return out

    def _drain_twin_findings(self) -> list[Diagnostic]:
        """The merges no result has reported yet; each is reported once."""
        out, self._twin_findings = self._twin_findings, []
        # a site left as stored is found again by every verb that follows
        return list({(d.code, tuple(d.where), d.message): d for d in out}.values())

    def _restore_state(self, state: RefinementState) -> None:
        """Make ``state`` the working state; ``checkout`` and keep-best share it.

        The refine settings ride on the models.  A state written before they
        did kept the caller's holds in ``holds`` instead, and each is read here
        as a ``False`` setting (WP-2341, D3).
        """
        self.structure = state.structure.model_copy(deep=True)
        self.instrument = state.instrument.model_copy(deep=True)
        self._mode = state.mode
        self._two_theta_limits = state.two_theta_limits
        self._free_paths = list(state.free_paths)
        # the node's free set is the declared one (``_record_free_paths``), so
        # a checkout starts with no hold and the next stage takes its own
        self._held = []
        self._ties = {p: s.model_copy(deep=True) for p, s in state.ties.items()}
        self._variables = {n: v.model_copy(deep=True)
                           for n, v in state.variables.items()}
        if state.holds:
            self._settle_old_holds(state.holds)
        self._pending_reflections = [r.model_copy(deep=True) for r in state.reflections]
        self._merge_twins()
        self._invalidate_fit()

    def branch(self, node_id: str | None = None) -> "Refinement":
        """A second working tree over the same history, for a rival strategy."""
        tree = self._require_history()
        with _refined_state():
            ref = Refinement(self.structure, self.instrument,
                             backend=self._backend, solver=self._solver,
                             history=tree)
        self._carry_into(ref)
        ref._head_id = self._head_id
        if node_id is not None:
            ref.checkout(node_id)
        return ref

    def _trial(self, *, record: bool = True,
               statistics_only: bool = False,
               fit_holds_only: bool = False) -> "Refinement":
        """A private working tree for a fit the *package* runs, never the caller's.

        :meth:`branch` where there is a history to branch, and otherwise a
        history-free ``Refinement`` over copies of the same models carrying the
        same declarations — the one builder both paths share, so a trial run
        on a caller who disabled history answers the caller's question and not
        a looser one (before WP-1320 that path copied only the free set, and a
        user tie or a named variable fell off it).  ``record=False`` takes the
        history-free path even where there is a history, for a trial whose
        stages the caller's tree should not gain nodes from.

        A trial computes no automatic profile interval (``_auto_intervals``,
        WP-2002): the package discards its result, and the interval's own
        refits are trials.  ``statistics_only=True`` is a profile's: its
        ``run_stage`` returns a :class:`_ProfileRefit`, the statistics, stage
        record and node alone (WP-2354, C1a).  ``fit_holds_only=True`` is a
        profile's too: its stages take no support hold of their own
        (``_fit_holds_only``, WP-2018 Q8).
        """
        if self.history is not None and record:
            ref = self.branch()
        else:
            with _refined_state():
                ref = Refinement(self.structure, self.instrument,
                                 backend=self._backend, solver=self._solver,
                                 history=False)
            self._carry_into(ref)
        ref._auto_intervals = False
        ref._auto_support = False
        ref._statistics_only = statistics_only
        ref._fit_holds_only = fit_holds_only
        return ref

    def _pin(self, paths: Iterable[str]) -> None:
        """Hold each of ``paths`` fixed on this trial, and nothing beside it.

        For a tree :meth:`_trial` built (WP-2341, A9).  A trial pins a row it
        scans or sets at a null, and :meth:`set_vary` would write the setting
        on the models, where a moment's modulus shares it with its angles and
        one turn direction of a rigid body with the other two.  A pin is the
        table's per-row hold (``ParameterTable.set_held``), applied on every
        build, so a stage's ``turn_on`` and a setting of ``True`` both leave
        the row where the trial put it.  Literal table paths.  A pin is the
        trial's alone: a tree built from this one (``_trial``, ``branch``)
        starts with none, since what it is for decides what it holds.
        """
        new = [p for p in paths if p not in self._pins]
        self._pins = (*self._pins, *new)
        pinned = set(self._pins)
        self._free_paths = [p for p in self._free_paths if p not in pinned]

    def _apply_pins(self, table: ParameterTable) -> None:
        """Mark this trial's pinned rows held on ``table`` (:meth:`_pin`)."""
        if getattr(self, "_pins", ()):
            table.set_held(self._pins, True)

    def _refuse_fixed_scan(self, paths: Iterable[str], what: str) -> None:
        """Refuse a trial asked to move a row the caller fixed (WP-2341, A9).

        A trial honours the settings it copied, so it cannot scan, free or
        swap a row set ``False``: its answer would describe a model the
        caller ruled out.  ``ValueError`` naming the first such row and
        :meth:`set_vary`, before any refit.
        """
        table = self._working_table()
        for path in paths:
            if table.held_by_setting(path):
                raise ValueError(
                    f"{path!r} is fixed by its refine setting (vary=False), so "
                    f"{what} cannot move it.  ref.set_vary({path!r}, None) "
                    "returns it to the plan, and ref.set_vary(path, True) "
                    "refines it; fit again before asking.")

    def _carry_into(self, ref: "Refinement") -> None:
        """Copy this working tree's declarations onto a fresh ``ref``."""
        ref._mode = self._mode
        ref._two_theta_limits = self._two_theta_limits
        ref._free_paths = list(self._free_paths)
        ref._fitted_y = self._fitted_y
        ref._ties = {p: s.model_copy(deep=True) for p, s in self._ties.items()}
        ref._variables = {n: v.model_copy(deep=True)
                          for n, v in self._variables.items()}
        ref._pending_reflections = [r.model_copy(deep=True) for r in self._pending_reflections]
        # and the settings the last fit ran under, so a trial's refits hold
        # an absent phase by the caller's rule (WP-2002, B1)
        ref._plan_settings = dict(self._plan_settings)
        # and the orbit split of the call in flight, if any (WP-2052): a trial
        # made inside a fit (a profile-interval refit, a stage report's
        # verification) refits at the multiplicity the answer it is measured
        # against was solved at.  ``None`` outside a call, as for a fresh one.
        ref._orbit_split = (None if self._orbit_split is None
                            else list(self._orbit_split))
        # The branch is built from ``self.instrument``, which carries the last
        # stage's *refined* λ — so its own ``__init__`` snapshot would declare a
        # refined value.  A branch is "a second working tree over the same
        # history, for a rival strategy", and the calibration diagnostic exists
        # to compare strategies against one reference; two rivals quoting
        # different declared λ for the same physical instrument would make that
        # comparison meaningless.  So the declared reference is inherited from
        # the root, exactly as ``_free_paths`` and the ties are (WP-1134).  An
        # ``edit`` on the branch still re-snapshots — a branch that swaps the
        # anode genuinely re-declares — so "declared = the instrument this
        # Refinement is built with, as last set" survives, with "built with"
        # meaning the root construction, inherited through branching.  Copied
        # rather than aliased so a later ``edit`` on either side cannot mutate
        # the other's reference.
        ref._declared_wavelengths = list(self._declared_wavelengths)
        # ``ref`` was built from this structure and merged it on construction,
        # before it held any constraint; they follow its DOFs now
        ref._carry_twin_moves(numbering_moves(self.structure, ref.structure),
                              ref._twin_findings)

    def edit(self, *, structure: Structure | None = None,
             instrument: Instrument | None = None, label: str = "") -> str | None:
        """Record a change to the model itself, such as adding an impurity phase,
        raising the background order or swapping the geometry.

        Structural edits are refinement moves too: they belong in the history
        beside the stages, so a branch that adds a phase can be compared
        against one that does not.  Returns the new node id (``None`` when
        history is disabled).

        **The proposed models must have a parameter table, and that is checked
        here rather than discovered later.**  Pydantic validates a `Structure`
        against its schema and knows no crystallography: every symmetry refusal
        in this package — an anisotropic tensor outside the site's allowed
        subspace, a Stephens block outside the Laue subspace, a ``vary=True``
        coordinate on a fully fixed special position, a cell angle disagreeing
        with the space group — is raised when :class:`ParameterTable` is
        *constructed*, and the snapshot this method commits never constructs one.
        Without the check an incompatible edit succeeded, wrote a history node,
        and then raised from whatever next asked for the table, leaving the
        working state somewhere no fit and no listing can be built from
        (WP-1035, measured through the GUI as a 500 on the following
        ``GET /api/params``).

        The check is on the **proposed** pair, never on the current one, so an
        edit that *repairs* such a state is not refused by the damage it is
        undoing.  It costs one table build on a cold path — the same build the
        next stage compile or ``parameters()`` call performs anyway.

        **Holds, ties and restraints follow their atoms.**  An atom's dot-path
        is its index, so a structure with an atom removed, inserted or
        reordered numbers the others differently.  Each hold and tie is read
        into the new numbering (#1264), and so is each restraint the new
        structure still holds unchanged at its place in the list
        (:func:`~.crystallography.twins.carry_restraints`, WP-2121).  One
        appended after those was written for the new structure and is read as
        written.  One changed in the same edit that renumbers its atoms could
        mean either atom list, so it refuses the edit: change the atoms alone,
        then the restraints.  One on an atom the edit removed is
        dropped, and a warning names it.  A restraint, rigid body or
        distortion-mode record that names an atom the new structure lacks
        refuses the edit, since a list changed in place re-ran no check.
        A carried restraint whose ``op_index`` numbers an orbit the edit
        changed, by moving its atom onto or off a special position, refuses
        the edit too and names the restraint
        (:func:`~.crystallography.twins.restraint_images_moved`, WP-2140).

        **Holds and ties follow a list entry the same way.**  A manual
        background's height is named by its point's place in 2θ order
        (``instrument.background.h3``), and an extra component, a peak
        equation and an emission line by their place in their lists, so adding
        or removing one renumbers those after it.  Each hold, tie and free path
        is read into the new numbering, a point told by its 2θ, a peak equation
        by its target, line 0 by its role as the primary, and a component or
        another line by its content
        (:func:`~.crystallography.twins.entry_moves`, WP-2382).  One on an
        entry the edit removed, whose number another entry now has, is dropped,
        and a warning names it.  An edit that both removes or changes an entry
        and adds another cannot say which went, so a hold or tie on such an
        entry refuses it: make one change per edit.
        """
        self._before_write()
        # a certified standard's size follows the wavelength, so an edit of the
        # instrument alone can move it
        candidate = with_own_width(
            self.structure if structure is None else structure,
            (self.instrument if instrument is None else instrument).source)
        resized = structure is None and candidate is not self.structure
        # every edit writes a node holding the structure, so one that leaves a
        # stored bare ion in place is a new write of it (an instrument-only
        # edit included)
        try:
            candidate._refuse_unstated_moment_ions()
        except ValueError as exc:
            raise ValueError(
                f"the edit is refused rather than recorded: {exc}") from None
        # a proposed structure meets the twin merge before its table is built,
        # since moving a site changes the symmetry its table is checked against
        merged: list[Diagnostic] = []
        restraints_dropped: list[str] = []
        if structure is not None:
            candidate = merge_site_twins(candidate, diagnostics=merged)
            # A restraint names atoms by index and lives on the structure, out
            # of reach of the registers ``_carry_twin_moves`` renumbers below,
            # and a list changed in place re-ran no phase validator (WP-2121).
            # The two refusals say different things: the first that a
            # restraint's numbering is ambiguous, the second that a record
            # names an atom the structure lacks.
            try:
                candidate, restraints_dropped = carry_restraints(self.structure, candidate)
            except ValueError as exc:
                raise ValueError(
                    f"the edit is refused rather than recorded: {exc}") from None
            try:
                candidate._check_atom_references()
            except ValueError as exc:
                raise ValueError(
                    f"this model names its atoms in a way a structure may not, "
                    f"so the edit is refused rather than recorded: {exc}") from None
            # a restraint's op_index numbers its atom's orbit split, which an
            # edit moving the atom onto or off a special position changes
            # (WP-2140)
            moved = restraint_images_moved(self.structure, candidate)
            if moved:
                raise ValueError(
                    f"the edit is refused rather than recorded: "
                    f"{restraint_images_moved_message(moved)}")
        # No magnetic-group judgement here: ``edit`` receives refined state
        # plus one change (the GUI's funnel for every model edit), which is the
        # case :func:`_refined_state` exists for (issue #597).
        try:
            table = ParameterTable(
                candidate, self.instrument if instrument is None else instrument)
        except ValueError as exc:
            raise ValueError(
                f"this model has no parameter table, so the edit is refused "
                f"rather than recorded: {exc}") from None
        moves = numbering_moves(self.structure, candidate)
        # the lists whose entries carry no label (WP-2382), in the new phase
        # numbering; a constraint on an entry they cannot tell is refused here
        entries = entry_moves(self.structure, candidate, self.instrument,
                              self.instrument if instrument is None else instrument)
        if entries.unsure:
            self._refuse_unsure_entries(entries.unsure, moves)
        origin_before = self._origin_held_now(moves, candidate)
        # the registers the reconciliation below rewrites, put back if the
        # proposed model is refused once the constraints are on its table
        registers = {k: type(self.__dict__[k])(self.__dict__[k]) for k in
                     ("_ties", "_free_paths", "_held")
                     if k in self.__dict__}
        # Reconcile the user constraints with the model being accepted, here
        # rather than at the next table build: this is the recorded verb, so the
        # register it leaves is the one the node carries, and a tie that stopped
        # applying is said once — at the edit that ended it — instead of on
        # every listing afterwards (WP-1070).  What the reconciliation says it
        # dropped is said only once the edit is accepted, since a refused edit
        # drops nothing (WP-2029's refusal below).
        with warnings.catch_warnings(record=True) as said:
            self._carry_twin_moves(moves, merged)
            # the lists whose entries carry no label follow their entries the
            # same way, in the new phase numbering the carry above left
            if entries:
                self._renumber_registers(
                    lambda p: renumber_entry(p, entries),
                    "a list entry (a manual background point, an extra "
                    "component, a peak equation or an emission line)",
                    stacklevel=3)
            self._declare_variables(table)
            applied = self._apply_ties(table)
            self._ties = {p: s for p, s in self._ties.items() if p in applied}
            # A fix needs no reconciling: it is the parameter's own refine
            # setting, so it moves with its atom or entry and leaves with
            # it (WP-2341).
        try:
            # a "centroid" declaration over phases a caller's tie couples
            # (WP-2029); only on the constrained table, so asked here
            check_origin_ties(table)
            # The caller's statement stands through an edit, unless it is one
            # nothing could check: a stored bare moment ion has no model until
            # an edit states it, and then the edited one is the statement.
            if structure is not None and any(
                    s._unstated_moment_ions() for s in self._magnetic_statement):
                _judge_magnetic_groups(candidate)
                self._magnetic_statement = _magnetic_statement([candidate])
                self._magnetic_checked_to = None
        except ValueError as exc:
            self.__dict__.update(registers)
            raise ValueError(
                f"the edit is refused rather than recorded: {exc}") from None
        if restraints_dropped:
            warnings.warn(restraints_dropped_message(restraints_dropped), UserWarning,
                          stacklevel=2)
        for w in said:
            warnings.warn_explicit(w.message, w.category, w.filename, w.lineno,
                                   source=w.source)
        self._release_origin_fixed(table, origin_before)
        if structure is not None or resized:
            self.structure = candidate.model_copy(deep=True)
            self._twin_findings.extend(merged)
        if instrument is not None:
            self.instrument = instrument.model_copy(deep=True)
            # An instrument edit is a deliberate redefinition of the instrument
            # this Refinement is built with — swapping the anode changes the
            # emission lines outright — so the declared reference the calibration
            # diagnostic reports against moves with it.  A checkout does not
            # (that is history navigation, not a new instrument), which is the
            # caveat the construction snapshot documents.
            self._declared_wavelengths = _declared_wavelengths(self.instrument)
        self._invalidate_fit()
        if self.history is None:
            return None
        node = self.history.add(
            parents=[self._head_id] if self._head_id else [],
            action=NodeAction(kind="edit_model", name=label or "model edited"),
            state=self.snapshot(), label=label)
        self._head_id = node.id
        return node.id

    def _refuse_unsure_entries(self, unsure: set[str], moves) -> None:
        """Refuse an edit that leaves a tied list entry unidentifiable.

        ``unsure`` is :class:`~.crystallography.twins.EntryMoves`' set: entries
        with no partner in a list that also gained one, so each was removed or
        changed into a new entry, and nothing says which.  Dropping a tie on
        one would drop a constraint its caller declared, if the entry is still
        there, and carrying it would guess.  So the edit is refused and names
        the fix, as one that changes a restraint while renumbering its atoms is
        (WP-2121).  A fix is not asked about: it is the entry's own refine
        setting, carried in the model the edit supplies (WP-2341).
        """
        renumber = (moves.renumber if isinstance(moves, NumberingMoves) and moves.atoms
                    else (lambda p: p))
        named = sorted({p for p in [*self._ties,
                                    *(q for s in self._ties.values() for q, _ in s.terms)]
                        if (q := renumber(p)) is not None
                        and any(q == k or q.startswith(k + ".") for k in unsure)})
        if named:
            raise ValueError(
                f"the edit is refused rather than recorded: it removes or changes "
                f"a list entry and adds another in one go, so it cannot say "
                f"whether {', '.join(named)} still names the entry it was "
                f"declared on.  Make one change per edit, or untie those paths "
                f"first")

    def _origin_held_now(self, moves, candidate: Structure) -> list[str]:
        """The paths the working table holds to fix a floating origin, on the
        phases whose declaration ``candidate`` withdraws (sets to ``None``),
        in the numbering ``moves`` leads to: what an :meth:`edit` takes back.

        A phase keeping a declaration is left out.  An edit there can only
        move the fix, to another atom or, switching ``"hold"`` to
        ``"centroid"``, to the stage's restraint, and the table's own rule for
        a moved fix gives the old atom back the ``vary`` its caller asked for
        (``ParameterTable._fix_origin``).  Released fixed, the old atom would
        keep the phase from sliding, so no centroid row would be built.  A phase is matched by index and
        name, so one an edit renumbered releases nothing.  Empty without such
        a phase, so no other edit pays a table build, and where the current
        state has no table, which an edit may be repairing (the check is on
        the proposed pair).
        """
        old, new = self.structure.phases, candidate.phases
        changed = {ip for ip, ph in enumerate(old)
                   if ph.floating_origin is not None and ip < len(new)
                   and new[ip].name == ph.name and new[ip].floating_origin is None}
        if not changed:
            return []
        try:
            # the current state's table, asked a question only: what its
            # build warns about (a vanished hold, a dropped tie) the edit's
            # own build of the new table says once
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                table = self._working_table()
        except ValueError:
            return []
        held = [p for p, (ip, _f) in table.origin_holds.items()
                if ip in changed and table.held_by(p) == "origin"]
        if isinstance(moves, NumberingMoves) and moves.atoms:
            held = [n for p in held if (n := moves.renumber(p))]
        return held

    def _release_origin_fixed(self, table: ParameterTable,
                              before: list[str]) -> None:
        """An origin hold the new ``table`` no longer makes leaves its DOF unfree.

        Unfree now, never fixed: no refine setting is written, so the DOF
        takes the setting it had, and a plan or its own ``True`` frees it
        again (WP-2341).

        :meth:`unhold`'s rule, here where every model edit passes (WP-2029):
        taking back a declaration is not a decision to move the parameter.
        ``before`` holds only the phases whose declaration the edit withdrew
        (:meth:`_origin_held_now`).
        Without this, a DOF a glob had freed before the declaration came back
        free after ``edit(floating_origin=None)`` and fixed after ``unhold``.
        The free set the next ``run_stage`` continues from is the one record
        either reads, so the released paths leave it (WP-2341: the free set is
        the plan's, and a row set ``True`` is freed by its own setting).
        """
        released = {p for p in before
                    if p in table._paths and table.held_by(p) is None}
        if not released:
            return
        self._free_paths = [p for p in self._free_paths if p not in released]

    def fix_special_positions(self) -> list[str]:
        """Set ``vary=False`` on every coordinate of a fully fixed special position.

        A ``vary=True`` coordinate on an atom whose site symmetry allows no
        positional freedom (``F d -3 m`` 8a, ``P n m a`` inversion centres, …) is
        refused when the parameter table is first built, at the first
        :meth:`parameters` or :meth:`fit`, and the refusal names every such
        site (WP-1913).  After a step that frees "every coordinate" of a
        structure holding special and general sites together, this is the one
        call that makes it fittable: it clears the flag on exactly those
        coordinates, records one ``edit_model`` node, and returns their paths,
        sorted.  A rigid body's origin is a site too, so a fixed one is cleared
        the same way.  An atom a body places or a distortion mode moves is its
        owner's, refused by its own sentence and left alone here.  Sites with
        any free direction are untouched, and a structure with nothing to fix
        returns ``[]`` and records nothing.
        Opt-in: construction and ``fit()`` still refuse, as before.
        """
        from .params.vector import fixed_sites_asking_to_vary

        structure = self.structure.model_copy(deep=True)
        cleared: list[str] = []
        # the table's own list, so the verb clears exactly what it refuses
        for base, site in fixed_sites_asking_to_vary(structure):
            for axis in ("x", "y", "z"):
                param = getattr(site, axis)
                if param.vary:
                    param.vary = False
                    cleared.append(f"{base}.{axis}")
        if cleared:
            self.edit(structure=structure, label="fix_special_positions")
        return sorted(cleared)

    # ------------------------------------------------------------------
    # the parameter table as data, and the two verbs that edit it
    # ------------------------------------------------------------------
    def _working_table(self) -> ParameterTable:
        """The table describing the current working state.

        What the last stage left free (``_free_paths``, the plan's state), with
        every row the models set ``True`` freed on top and every row set
        ``False`` held (WP-2341).  Before the first stage the plan has freed
        nothing, so the settings alone decide.
        """
        return self._prepare_table(restore=True)

    def _settle_old_holds(self, holds: list[str]) -> None:
        """Write a state's old hold register onto the models as ``False`` settings.

        A state written before the refine setting rode on the models kept the
        caller's holds in ``RefinementState.holds`` (WP-1435), and nothing
        writes that field now (WP-2341, D3).  A held path the models no longer
        have holds nothing, and is named in one warning, as the register's
        re-declaration did.
        """
        table = ParameterTable(self.structure, self.instrument)
        self._declare_variables(table)
        known = {e.path for e in table.entries}
        ties = set(self._ties)
        rows = [p for p in holds if p in known and table.takes_setting(p, ties)]
        table.write_setting(self.structure, self.instrument,
                            [p for p in rows if not is_variable_path(p)], False)
        for p in rows:
            if is_variable_path(p):
                self._variables[p[len(VAR_PREFIX):]].vary = False
        if missing := sorted(p for p in holds if p not in known):
            warnings.warn(
                f"{len(missing)} held path(s) of this state are not in its model "
                f"and so hold nothing: {missing[:5]}{'…' if len(missing) > 5 else ''}.",
                UserWarning, stacklevel=4)

    def __str__(self) -> str:
        """What this refinement holds, read off its fields: phases, mode, the
        last fit's status and the parameters that vary (WP-1544).

        Never :meth:`summary`, which builds a report and can run fits: a
        notebook calls this for every cell that displays the refinement.
        """
        from ._display import refinement_text
        return refinement_text(self)

    def _repr_pretty_(self, p, cycle) -> None:
        p.text(str(self))

    def parameters(self, *, mode: Mode | None = None) -> list[ParameterRow]:
        """Every parameter as data, with fixed, locked and tied rows included.

        The counterpart of ``result_.parameters`` (which lists only what a fit
        refined): this is the whole table, in θ order, with the most recent
        fit's esds merged in and each held row saying *why* it is held.  A cold
        path — pydantic here is fine, the no-pydantic rule binds the residual.

        ``mode`` overrides which intensity mode ``mode_fixed`` is answered for.
        It exists because this object's carried ``_mode`` is what the last stage
        *ran* in, and before the first run that is the ``"rietveld"`` default —
        so a caller that knows the mode the **next** run will use (a
        :class:`~rietx.project.Project`, from its document) has to be able to
        say so, or a Le Bail project's atom rows come back looking editable,
        which is the one thing ``mode_fixed`` exists to prevent.
        """
        if mode is not None:
            check_mode(mode)
        esd = ({p.path: p.stderr for p in self.result_.parameters}
               if self.result_ is not None else {})
        return self._table_rows(self._working_table(), mode or self._mode, esd)

    def _table_rows(self, table: ParameterTable, mode: Mode,
                    esd: dict[str, float]) -> list[ParameterRow]:
        """``table`` as :meth:`parameters` lists it, every row's
        ``held_because`` answered.  The restore in :meth:`_prepare_table`
        reads the same rows to say why it declined a path (WP-2357), so the
        warning and the listing cannot give two reasons for one row.  The
        restore answers under the carried ``_mode``: a listing asked with
        ``parameters(mode=...)`` can differ from it only where ``mode_fixed``
        outranks a reason (a rigid body's rows)."""
        # Whether a wavelength could be freed depends on the cell's *current*
        # state, so it is read here rather than stored on the entry.
        blocked = (table._wavelength_paths()
                   if table._cell_is_free() else frozenset())
        # the same test the stage's drop applies, so the report and the drop
        # cannot disagree about which columns this mode force-fixes (WP-1076's
        # rule, WP-1342's question).  ``entry_reach`` rather than
        # ``column_reach`` because this answers about every entry: the drop
        # *makes* a variable fixed, and a row that then called it refinable
        # would invite the caller to free what the next stage fixes again.
        reach = table.entry_reach()
        owned = table.body_rows()
        origin = table.origin_holds
        carried = table.parent_cell_rows()
        rows = [_parameter_row(
            e, tie=(TieSpec._from_tie(e.tie, user=e.path in self._applied_ties)
                    if e.tie is not None else None),
            esd=esd.get(e.path), mode=phase_modes(self.structure, mode),
            blocked=blocked, reach=reach,
            owned=owned, origin=origin, carried=carried,
            setting=table.setting(e.path)) for e in table.entries]
        return self._formula_rows(table, rows)

    def _formula_rows(self, table: ParameterTable,
                      rows: list[ParameterRow]) -> list[ParameterRow]:
        """The rows a user's formula writes, read as ties rather than as locked.

        A formula's block owns its rows the way the space group owns a fixed
        coordinate, so the table holds them locked with no tie
        (``ParameterTable.add_expression``).  A row is a reading for the
        caller, who can lift the formula with :meth:`untie`, so its target
        reads ``tied: = <the formula>`` and each follower the linear tie the
        block carries for it (a cubic ``b`` on ``a``) (WP-2118).
        """
        from .params.derived import ExpressionBlock

        over: dict[str, TieSpec] = {}
        for block in table.derived:
            if not isinstance(block, ExpressionBlock):
                continue
            spec = self._ties.get(block.target)
            if (spec is None or spec.expression is None
                    or block.target not in self._applied_ties):
                continue
            over[block.target] = spec.model_copy(deep=True)
            for path, coeff, const in block.followers:
                over[path] = TieSpec(terms=[(block.target, coeff)], const=const,
                                     user=path in self._applied_ties)
        if not over:
            return rows
        return [r.model_copy(update={"tie": over[r.path], "locked": False})
                if r.path in over else r for r in rows]

    def set_vary(self, path_globs: list[str] | str,
                 vary: bool | None = True) -> list[str]:
        """Write the refine setting of matching parameters.

        ``vary`` is the setting (WP-2341): ``True`` refines the row in every
        fit, ``False`` fixes it, and ``None`` says nothing: a fit with no plan
        keeps it at its value, and a named plan may free it.  It is
        written on the models (``Parameter.vary``), so a checkout, a saved
        project and a trial copy carry it.  A later call replaces an earlier
        one, for a pattern and a literal path alike, with no warning.

        Dot-path globs with fnmatch semantics, exactly as a stage's ``turn_on``
        (``"phases.*.cell.*"``).  Returns every path whose setting or free
        state the call changed, in table order, and records a ``set_vary``
        history node (``NodeAction.turn_on``, ``.turn_off`` and ``.unset`` for
        ``True``, ``False`` and ``None``).

        Rows with no ``Parameter`` of their own take the setting where it lives.
        A coordinate, ADP or Stephens DOF writes through to the x, y, z, U^ij or
        S_HKL it moves, one DOF at a time, so fixing one DOF does not fix the
        site; where two DOFs share a source the return names both.  Those
        sources take a setting by name although the package ties them to their
        DOFs, since that tie is a reparameterisation.  A moment DOF writes its
        three components, a rigid body's rotation rows its ``rotation_vary``
        (one setting for all its directions, so a call naming some of them is
        refused, naming ``…rotation.*``), a torsion row its ``vary``, and ``vars.<name>`` the variable's
        declaration.  A row tied by symmetry (a cubic ``b`` on ``a``) or by the
        caller's :meth:`tie`, and a locked row, take no setting: a pattern skips
        them and a literal warns, naming what would free it.

        What the setting does in a fit is the plan's business: a stage's
        ``turn_on`` frees only rows left to the plan, a row set ``True`` must be
        freed by some stage of the plan, and the intensity mode's fixes, the
        floating-origin hold and the package's own holds outrank the setting
        (:meth:`parameters` names which rule decided each row).  Between fits
        the free state is the plan's: ``True`` frees the row now and ``False``
        fixes it now, while ``None`` leaves the row as the last stage left it.

        The node is recorded only once the history tree exists — it is created
        on the first ``fit``/``run_stage``, because a tree is pinned to its
        pattern by a fingerprint and no pattern has been seen before then.  The
        working state changes either way.

        A literal path the model lacks **raises** ``ValueError`` naming the
        nearest real path, as :meth:`tie`, :meth:`untie` and :meth:`set_values`
        do (WP-1951).  Every literal is checked before anything is applied, so
        a list with one typo leaves the model and the history as they were.  A
        literal the floating-origin hold owns (``Phase.floating_origin``) is
        refused when set ``True``.  A pattern that matches no parameter
        **warns** (WP-2303), naming the pattern; one whose matches were declined
        or already as asked stays silent.  A stage's ``turn_on`` does not come
        through this verb, so a plan's glob reaching a component the model does
        not declare stays silent (WP-1414).

        A request that changes nothing it named also **warns** (issue #896),
        with the text a stage's ``STAGE_PATH_UNKNOWN`` and
        ``STAGE_PATH_NOT_FREE`` give: a pattern under a retired spelling that
        matches nothing, with its current one, and, when setting ``True``, a
        phase literal or a glob naming one site (``phases.0.atoms.0.dof.*``)
        that the model declines.
        """
        if not isinstance(vary, (bool, type(None))):
            raise ValueError(
                f"set_vary takes vary=True (refine in every fit), False (fixed) "
                f"or None (left to the plan), not {vary!r}")
        self._before_write()
        globs = [path_globs] if isinstance(path_globs, str) else list(path_globs)
        hits, findings = self._write_vary(globs, vary)
        for message in findings:
            warnings.warn(message, UserWarning, stacklevel=2)
        return hits

    def _write_vary(self, globs: list[str], vary: bool | None, *,
                    record_unchanged: bool = True, release: bool = False
                    ) -> tuple[list[str], list[str]]:
        """:meth:`set_vary`'s work, its warnings returned rather than given.

        :meth:`hold` words its own, so it takes them back instead, and passes
        ``record_unchanged=False``: a hold that changed nothing records no node.
        ``release`` also takes the rows out of what the last stage left free,
        which the GUI's cleared box asks for: its ticks are that state.  It
        passes over a row set ``False``, which has a padlock and no box.
        """
        table = self._working_table()
        self._refuse_unknown_literals(globs, table)
        user_ties = set(self._applied_ties)
        if vary is True:
            # the floating-origin hold is the table's, from the phase's own
            # declaration, and outranks a setting (clause 7); a literal naming
            # its row is refused with the verb that withdraws it
            by_path = {e.path: e for e in table.entries}
            if origin := [g for g in globs
                          if is_literal_path(g) and g in by_path
                          and by_path[g].tie is None and not by_path[g].locked
                          and table.held_by(g) == "origin"]:
                raise ValueError(
                    f"{origin[0]!r} is held to fix its phase's floating origin "
                    "(Phase.floating_origin) and cannot be freed; unhold it "
                    "first if you mean to refine it, which withdraws that "
                    "phase's declaration")
        matched = [e.path for e in table.entries
                   if any(fnmatch.fnmatchcase(e.path, g) for g in globs)]
        targets = [p for p in matched if table.takes_setting(p, user_ties)]
        if release:
            targets = [p for p in targets if table.setting(p) is not False]
        if vary is True:
            # a wildcard skips the box at zero, as a stage's glob does (WP-2324)
            targets = [p for p in targets
                       if not table._box_glob_skip(by_path[p], globs)]
        _refuse_part_of_a_rotation(targets, table)
        before = {e.path: (table.setting(e.path), e.vary) for e in table.entries}
        # all or nothing, so the refusal below leaves the models as it found them
        missed = table.write_setting(self.structure, self.instrument,
                                     [p for p in targets if not is_variable_path(p)],
                                     vary, all_or_nothing=True)
        if missed:  # a table path with no home on the models is a defect here
            raise RuntimeError(f"set_vary found no model field for {missed[:5]}")
        for path in targets:
            if is_variable_path(path):
                self._variables[path[len(VAR_PREFIX):]].vary = vary
        named = set(matched)
        if release:
            self._free_paths = [p for p in self._free_paths if p not in named]
        new = self._working_table()
        hits = [e.path for e in new.entries
                if before.get(e.path) != (new.setting(e.path), e.vary)
                and (e.path in named or (e.tie is None and not e.locked))]
        # warned once the call has committed, so a caller turning warnings
        # into errors loses nothing the call did; a tied source that took the
        # setting is no longer a literal the model declines
        tied = {e.path for e in table.entries if e.tie is not None}
        findings = self._set_vary_findings(table, globs, vary,
                                           accepted=tied.intersection(targets))
        # A carried hold (WP-1301) is lifted at the start of the next stage, so
        # a path the caller has just declared on must leave it: otherwise the
        # lift re-frees a parameter the caller explicitly fixed, and the
        # declaration is silently undone by the next ``run_stage``.
        if self._held and hits:
            declared = set(hits)
            self._held = [p for p in self._held if p not in declared]
        # the plan's free set keeps what the last stage left free that is still
        # free; a row set True is freed on top of it by every table build, so
        # it is not written in here (clause 8: the state between fits is the
        # plan's, and None returns a row to it)
        free_now = set(new.free_paths)
        self._free_paths = [p for p in self._free_paths if p in free_now]
        # recorded even where nothing changed: the call is a move the caller
        # made, and the history says so (a glob nobody matches included)
        if self.history is not None and (hits or record_unchanged):
            node = self.history.add(
                parents=[self._head_id] if self._head_id else [],
                action=NodeAction(kind="set_vary",
                                  turn_on=hits if vary is True else [],
                                  turn_off=hits if vary is False else [],
                                  unset=hits if vary is None else []),
                state=self.snapshot())
            self._head_id = node.id
        return hits, findings

    def use_preset(self, preset: str) -> list[str]:
        """Set a preset's parameters to refine.

        A preset is a starting set of flags.  This writes ``True`` on the
        parameters it names, as :meth:`set_vary` would, and the next
        :meth:`fit` refines them; read them with :meth:`parameters` and change
        any with :meth:`set_vary` first::

            ref.use_preset("mccusker_default")
            ref.set_vary("phases.*.atoms.*.biso", True)
            ref.fit(data)

        A parameter fixed with ``set_vary(path, False)`` stays fixed.  Flags
        already set stay set, so a second preset adds to the first;
        ``ref.set_vary("*", None)`` clears every flag, the fixes included.
        Returns the paths it changed.  :data:`rietx.PLAN_INFO` says what each
        preset is for.

        ``lab_bragg_brentano`` refines the two axial ratios as one number where
        no slit height is declared (H/L at 0).  A flag cannot say that, so the
        call also ties H/L to S/L, and H/L is then in the returned list.
        :meth:`untie` releases it; ``set_vary("*", None)`` does not.

        ``instrument_calibrate`` is refused: it solves to a tighter tolerance than a
        flag can carry, because every later fit inherits its answer.  Run it
        as ``ref.fit(data, plan="instrument_calibrate")``.
        """
        self._before_write()
        preset = current_preset(preset)
        check_choice("preset", preset, tuple(PLAN_PRESETS))
        plan = resolve_plan(preset, "rietveld", self.instrument.geometry.kind)
        if not _is_flags_alone(preset):
            raise ValueError(
                f"{preset!r} solves to a tighter tolerance than a flag can carry. "
                f"Run it as a plan: ref.fit(data, plan={preset!r}).")
        table = self._table_for(self.structure)
        paths = [p for p in dict.fromkeys(
                     p for s in plan.stages for p in table.would_free(s.turn_on))
                 if table.setting(p) is None]
        changed = self._write_vary(paths, True)[0] if paths else []
        if (any(s.tie_axial_ratios for s in plan.stages)
                and axial_tie_fits(self._working_table())):
            changed = [*changed, *self.tie_equal(list(AXIAL_PATHS))]
        return changed

    def _free_again(self, paths: list[str]) -> list[str]:
        """Put ``paths`` back in the plan's free set, as one ``set_vary`` node.

        For the GUI's switch of a phase back to Rietveld (WP-2393), which
        returns the rows a staged Pawley run left fixed to where the last
        Rietveld fit left them.  That free state is the plan's, never a refine
        setting (WP-2341, clause 8), so the models are untouched and a later
        ``fit()`` stages them as before.  A path the table declines (fixed,
        tied, locked) stays as it is.  Returns the paths freed, sorted; no
        node is recorded when there are none.
        """
        self._before_write()
        before = set(self._working_table().free_paths)
        self._free_paths = list(dict.fromkeys([*self._free_paths, *paths]))
        now = set(self._working_table().free_paths)
        self._free_paths = [p for p in self._free_paths if p in now]
        hits = sorted(now - before)
        if hits and self.history is not None:
            node = self.history.add(
                parents=[self._head_id] if self._head_id else [],
                action=NodeAction(kind="set_vary", turn_on=hits),
                state=self.snapshot())
            self._head_id = node.id
        return hits

    def _refuse_unknown_literals(self, globs, table: ParameterTable | None = None
                                 ) -> None:
        """Raise on every literal among ``globs`` the model lacks (WP-1951).

        :meth:`set_vary`'s first check.  A caller applying several requests as
        one move (the GUI's ``PATCH /api/params``) asks it of all of them
        before applying any, so one typo leaves every request unapplied.
        """
        table = self._working_table() if table is None else table
        known = {e.path for e in table.entries}
        if unknown := [g for g in dict.fromkeys(globs)
                       if is_literal_path(g) and g not in known]:
            raise _unknown_paths_error(unknown, known, self.instrument)

    def _set_vary_findings(self, table: ParameterTable, globs: list[str],
                           vary: bool | None, *,
                           accepted: set[str] = frozenset()) -> list[str]:
        """What :meth:`set_vary` warns, one sentence pair per path it names.

        The stage's own builders asked of the call as if it were a stage, so
        the two surfaces cannot disagree about which requests are claims.
        ``accepted`` are the rows that took the setting: a coordinate, U^ij or
        S_HKL named literally is tied to its DOFs and still takes it, so it is
        no literal the model declines.
        """
        known = [e.path for e in table.entries]
        verb = {True: "freed", False: "fixed", None: "left nothing to the plan"}[vary]
        out = []
        reported = table.unknown_paths(globs)
        for path in reported:
            hint = _path_hint(path, known, self.instrument)
            what = (f"set_vary {verb} nothing for {path!r}" if vary is not None
                    else f"set_vary {verb} for {path!r}")
            out.append(f"{what}, which matches no "
                       "parameter of this model."
                       + (f" {hint[:1].upper()}{hint[1:]}" if hint else ""))
        answered = set(reported)
        if vary is True:
            request = [Stage("set_vary", [g for g in globs if g not in accepted])]
            subject = "a set_vary call"
            for d in (_fixed_literal_diagnostics(request, table, self._ties,
                                                 subject=subject)
                      + _site_glob_diagnostics(request, table, self._ties,
                                               subject=subject)):
                out.append(d.message + (f" {d.suggestion}" if d.suggestion else ""))
                answered.update(d.where or ())
        # every other pattern naming nothing (WP-2303); a retired one and a
        # site glob were answered above in #896's words
        out += _empty_match_findings(
            f"set_vary {verb}" if vary is not None else "set_vary returned to the plan",
                                     [g for g in globs if g not in answered],
                                     known)
        return out

    def set_values(self, values: dict[str, float]) -> None:
        """Set parameter values by dot-path, recording a ``set_value`` node.

        Plural because a GUI (or a script) edits a table, not a cell: one node
        per keystroke would bury the log, and a set of values applied together
        is one refinement move.  The name is also what
        ``NodeAction.api_call()`` has always rendered for the ``"set_value"``
        node kind.

        Raises rather than guessing, because each refusal has a different fix:
        an unknown path is a typo; a **locked** path is structurally fixed; a
        **tied** path names its sources, since setting those is what the caller
        meant; a value outside the parameter's own bounds would make the
        starting point infeasible for the bounded solver.

        Dependents follow their sources (``b`` after ``a`` on a cubic cell, a
        coordinate after its Wyckoff DOF).  Like :meth:`set_vary`, the node is
        recorded only once the history tree exists.
        """
        self._before_write()
        table = self._working_table()
        by_path = self._refuse_value_edits(table, values)
        for path, value in values.items():
            by_path[path].value = float(value)
        table.refresh_ties()  # dependents follow their sources (b←a, x←dof)
        self._write_back(table)
        if any(_is_wavelength(p) for p in values):
            self.structure = with_own_width(self.structure, self.instrument.source)
        # a value set next to its own image is the twin case #1007 describes
        self._merge_twins()
        # the fitted curve and statistics described the *old* values
        self._invalidate_fit()
        if self.history is None:
            return
        node = self.history.add(
            parents=[self._head_id] if self._head_id else [],
            action=NodeAction(kind="set_value", values=dict(values)),
            state=self.snapshot())
        self._head_id = node.id

    def _refuse_value_edits(self, table: ParameterTable,
                            values: dict[str, float]) -> dict:
        """``table``'s entries by path, once every edit in ``values`` is legal.

        :meth:`set_values`' refusals, one check so that a caller previewing
        values without applying them (the GUI's ``POST /api/preview``,
        WP-2125) refuses exactly what applying them would, in the same
        sentences.  Raises ``ValueError`` on the first refusal.
        """
        by_path = {e.path: e for e in table.entries}
        unknown = [p for p in values if p not in by_path]
        if unknown:
            raise ValueError(f"unknown parameter path(s): {sorted(unknown)}" + "".join(
                f"; for {p!r}, {h}" for p in sorted(unknown)
                if (h := _path_hint(p, by_path, self.instrument))))
        for path, value in values.items():
            e = by_path[path]
            user = (self._ties.get(path) if path in self._applied_ties else None)
            if e.locked and user is not None:
                # a row a user's formula writes (WP-2118)
                raise ValueError(
                    f"{path!r} follows {user.describe()} (a user tie); set "
                    "the variables it reads instead, or untie it")
            if e.locked:
                raise ValueError(
                    f"{path!r} is structurally fixed (symmetry, or a "
                    "representation that owns this channel) and cannot be set")
            if e.tie is not None:
                sources = ", ".join(repr(p) for p, _ in e.tie.terms)
                one = len(e.tie.terms) == 1
                raise ValueError(
                    f"{path!r} follows {sources} as an affine tie; set "
                    f"{'that' if one else 'those'} instead")
            if not (e.lo <= float(value) <= e.hi):
                raise ValueError(
                    f"{path}={value} lies outside its bounds [{e.lo}, {e.hi}]")
        return by_path

    # ------------------------------------------------------------------
    # user constraints (WP-1070)
    # ------------------------------------------------------------------
    def _declare_variables(self, table: ParameterTable) -> None:
        """Append this refinement's named variables to a freshly built table.

        The counterpart of :meth:`_apply_ties`, and it runs **first**, because a
        user tie may name a variable as its source and a table cannot be told
        about a tie whose source it has never heard of.

        A variable is a synthetic entry exactly as a Wyckoff DOF is — the shape
        :meth:`ParameterTable.add_parameter` exists for — but with one
        difference that is the whole reason this method exists: a DOF is
        *rederived* from the structure on every build, and a variable cannot be,
        because nothing in the structure knows about it.  So it is re-declared
        from :attr:`_variables`, which is why that dict is the one authority for
        what a variable *is* and why ``snapshot`` has to carry it.

        Bounds come straight off the caller's ``Parameter``, which is what
        makes a variable and the model parameter it replaces produce the
        identical :class:`~rietx.params.vector.Entry`.
        """
        for name, prm in self._variables.items():
            table.add_parameter(f"{VAR_PREFIX}{name}", prm.value, vary=prm.vary,
                                lo=prm.min, hi=prm.max, unit=prm.unit)

    def _write_back(self, table: ParameterTable) -> None:
        """``apply_to_models``, plus the one thing it structurally cannot do.

        ``ParameterTable.apply_to_models`` writes values back by walking the
        pydantic model tree, so a synthetic entry with no model field has
        nowhere to be written — true of a Wyckoff DOF too, but harmless there,
        since the DOF is rebuilt from the coordinates it wrote.  A variable has
        no such second home: drop its refined value here and the next table
        build re-declares it at the value it was *created* with, silently
        undoing the fit for every parameter that follows it.

        So the register is the variable's model, and this is where it is
        written.  Every call site holding the *working* state goes through
        here; the two that do not — ``suggest``'s deep copies and the
        module-level exporter — have no register to write to.

        No ``stderr`` argument, unlike ``apply_to_models``: the esd of a
        variable reaches a caller through ``result_.parameters`` and the
        ``ParameterRow`` built from it, keyed by ``vars.<name>`` like any other
        path, so a second copy on the register would have no reader.  A
        parameter nothing writes is the shape WP-1076 removes, and one added
        here would fail no test.
        """
        before = coordinate_snapshot(self.structure)
        table.apply_to_models(self.structure, self.instrument)
        # a coordinate written within reach of a special position renumbers
        # its DOFs, and the constraints must follow wherever it was written
        # (#1014, round 5)
        self._carry_twin_moves(numbering_moves(before, self.structure),
                               self._twin_findings)
        if not self._variables:
            return
        values = {e.path: e.value for e in table.entries}
        for name, prm in self._variables.items():
            value = values.get(f"{VAR_PREFIX}{name}")
            if value is not None:
                prm.value = value

    def _apply_ties(self, table: ParameterTable) -> set[str]:
        """Re-declare this refinement's user ties on a freshly built table.

        Every ``ParameterTable`` rederives the *symmetry* ties from the space
        group and the Wyckoff positions and knows nothing about a user's, so
        each build has to be told again — which is exactly what makes
        :attr:`_ties` the one authority for which ties are the user's.

        **Symmetry outranks a user tie, and this is the one place that can be
        violated.**  The verbs refuse a target that is already tied, but a tie
        declared while a path was free stays declared if a later :meth:`edit`
        makes that same path symmetry-tied — a P1 phase respaced to a cubic
        symbol ties ``b`` and ``c`` to ``a``.  Overwriting would silently break
        the symmetry the derived tie exists to enforce, so an occupied row is
        skipped and said out loud, alongside the vanished-path case
        :meth:`_prepare_table` reports for a free path.

        Returns the paths actually declared, which is what
        :meth:`parameters` answers ``TieSpec.user`` from: a row must say whose
        tie is *in force* on it, and after such a collision the register and the
        table disagree about that.  :meth:`edit` prunes the register against the
        model it accepts, so the disagreement is momentary on the recorded path
        and this stays the defence for the unrecorded ones.
        """
        self._applied_ties: set[str] = set()
        if not self._ties:
            return self._applied_ties
        by_path = {e.path: e for e in table.entries}
        dropped: list[str] = []
        for path, spec in self._ties.items():
            if spec.expression is not None:
                continue  # after every linear tie, below
            entry = by_path.get(path)
            missing = [p for p, _ in spec.terms if p not in by_path]
            if entry is None:
                dropped.append(f"{path} (no such parameter)")
            elif entry.locked:
                dropped.append(f"{path} (now structurally fixed)")
            elif entry.tie is not None:
                dropped.append(f"{path} (now tied by symmetry to "
                               f"{', '.join(p for p, _ in entry.tie.terms)})")
            elif missing:
                dropped.append(f"{path} (source {missing[0]} no longer exists)")
            else:
                tie = AffineTie(terms=tuple((p, float(c)) for p, c in spec.terms),
                                const=float(spec.const))
                refused = table.tie_source_refusal(tie)
                if refused is not None:
                    # a later model edit locked (or derived) the source, or a
                    # row its own tie rests on: the tie cannot move the target
                    # any more, and ``set_tie`` would raise, stopping a build a
                    # model edit must not stop
                    dropped.append(_tie_refusal_text(path, refused))
                    continue
                table.set_tie(path, tie)
                self._applied_ties.add(path)
        # A displacement DOF's anchor is the coordinate the model stores, and
        # that coordinate has already absorbed whatever the tie contributed at
        # the last write-back.  Anchoring on it again adds the source's value a
        # second time, once per table build (WP-1432), so the anchors are
        # corrected here — on the fresh table, before anything reads it.
        table.rebase_anchored_dofs(self._applied_ties)
        # Formula ties last (WP-2118): a formula's block takes over every row
        # whose linear tie reads its target alone, a user's included, so those
        # ties must be on the table before the block is declared.  Register
        # order is declaration order, which is the order blocks may read each
        # other's targets in.
        for path, spec in self._ties.items():
            if spec.expression is None:
                continue
            entry = by_path.get(path)
            if entry is None:
                dropped.append(f"{path} (no such parameter)")
            elif entry.tie is not None:
                dropped.append(f"{path} (now tied by symmetry to "
                               f"{', '.join(p for p, _ in entry.tie.terms)})")
            elif entry.locked:
                dropped.append(f"{path} (now structurally fixed)")
            else:
                try:
                    _add_formula(table, path, spec.expression)
                except ValueError as exc:
                    # a variable removed under it, or a follower the block
                    # cannot carry after a model edit: a build must not stop
                    dropped.append(f"{path} ({exc})")
                    continue
                self._applied_ties.add(path)
        if dropped:
            warnings.warn(
                f"{len(dropped)} user tie(s) no longer apply to this model and "
                f"were dropped: {'; '.join(dropped)}. Symmetry outranks a user "
                "tie.", UserWarning, stacklevel=3)
        return self._applied_ties

    def _tie_entry(self, table: ParameterTable, path: str, *, role: str):
        """The entry ``path`` names, refusing with the reason a tie cannot use it.

        One function for both ends because the refusals overlap and their
        wording must not: ``set_values``' sentences are reused verbatim where
        they apply, so two surfaces never disagree about why a parameter is
        held.

        A path the last fit's intensity mode force-fixes is **not** refused,
        as :meth:`set_vary`, :meth:`set_values` and :meth:`hold` do not refuse
        it: the tie is for the next fit, whose mode is not known here (#2484).
        ``_run_stage`` drops a column that moves only force-fixed paths, so the
        tie waits through a structure-free fit and constrains the Rietveld fit
        after it.
        """
        by_path = {e.path: e for e in table.entries}
        entry = by_path.get(path)
        if entry is None:
            raise _unknown_path_error(path, by_path, self.instrument)
        user = (self._ties.get(path) if path in self._applied_ties else None)
        if user is not None and entry.locked:
            # a formula's block writes this row: its own target, or a row
            # whose user tie read the target alone (WP-2118).  The table
            # holds it locked, which is how a block owns a row, and
            # "structurally fixed" would send the caller to the wrong fix
            if role == "source":
                raise ValueError(
                    f"{path!r} follows {user.describe()} (a user tie), so it "
                    "carries no freedom of its own; name a variable that "
                    "formula reads, or write this tie as a formula too")
            raise ValueError(
                f"{path!r} already follows {user.describe()} (a user tie); "
                "untie it first")
        if entry.locked:
            raise ValueError(
                f"{path!r} is structurally fixed (symmetry, or a representation "
                f"that owns this channel) and cannot be a tie {role}")
        if entry.tie is not None and not (role == "source" and is_variable_path(path)):
            # **A tied source is accepted iff it is a variable** (WP-1119).  The
            # table has always flattened chains exactly — a depth-2 chain comes
            # back with the product coefficient and the composed constant, and a
            # cycle raises — so this refusal is a judgement about what a caller
            # meant, not a limit of the machinery.  It is kept for a *model*
            # path, where the advice it gives is right: ``biso = 4·x`` with
            # ``x ← dof.0`` silently becomes ``4·dof.0 + 0.7972``, a constant
            # nobody wrote, and naming ``dof.0`` says the same thing out loud.
            # It is lifted between variables, where composing is the point —
            # ``B = A + C``, TOPAS's ``prm B = 2 A`` — and where there is no
            # symmetry to outrank and no hidden constant to inherit.
            sources = ", ".join(repr(p) for p, _ in entry.tie.terms)
            # ``_applied_ties``, not ``_ties``: the question is whose tie is in
            # force on this row, and after a symmetry collision the register
            # still names the user's while the table holds the space group's
            kind = "a user tie" if path in self._applied_ties else "symmetry"
            if role == "source":
                raise ValueError(
                    f"{path!r} follows {sources} ({kind}), so it carries no "
                    "freedom of its own; tie to what it follows instead, or "
                    "name a variable, which may follow other variables")
            raise ValueError(
                f"{path!r} already follows {sources} ({kind}); "
                f"{'untie it first' if kind == 'a user tie' else 'symmetry outranks a user tie'}")
        return entry

    def add_variable(self, name: str, value: float, *, vary: bool | None = None,
                     min: float = -math.inf, max: float = math.inf,
                     unit: str | None = None) -> str:
        """Declare a named variable other parameters can follow.  Returns its path.

        A parameter of the caller's own, with its own value and bounds, living
        outside the model tree — TOPAS's ``prm``.  It exists so a constraint can
        be written in terms of a *quantity* rather than in terms of whichever
        model parameter happened to be nominated as the master::

            ref.add_variable("B_metal", 0.7, min=0.0, max=25.0)
            ref.tie_equal(["phases.0.atoms.0.biso", "phases.0.atoms.1.biso"],
                          source="vars.B_metal")
            ref.tie("phases.0.atoms.3.biso", "vars.B_metal", scale=2.0)
            ref.set_vary("vars.*", True)

        The path is ``"vars." + name``, and it is an ordinary dot-path from
        there on: :meth:`parameters` lists it, :meth:`set_vary` globs it,
        :meth:`set_values` moves it, and a fit refines it and gives it an esd.

        ``min``/``max`` are the declaration that matters.  A variable is a
        :class:`~rietx.schemas.common.Parameter`, and the table reads an
        entry's bounds straight off one — so a variable declared like the model
        parameter it replaces is **indistinguishable** to the fit, which is the
        property that makes this a renaming rather than a new degree of
        freedom.  Declared unlike it, it is a different problem: a width
        whose variable leaves out ``min=0.0`` may refine below zero.

        Refuses a name that is not a single identifier, one that would collide
        with an existing entry, and a redeclaration — :meth:`remove_variable`
        first, so the history records that the old one ended.
        """
        self._before_write()
        if not name or not name.isidentifier():
            raise ValueError(
                f"variable name {name!r} must be a single identifier — no dots "
                "(the path is built as 'vars.' + name) and no fnmatch "
                "metacharacters, or a glob could not name it")
        if name in self._variables:
            raise ValueError(
                f"variable {name!r} already exists; remove_variable({name!r}) "
                "first, so the history records that the old one ended")
        prm = Parameter(value=value, vary=vary, min=min, max=max, unit=unit)
        path = f"{VAR_PREFIX}{name}"
        # the table is the authority on collisions: add_parameter raises on a
        # path that already exists, and probing one here means the refusal
        # happens before the register is touched
        self._working_table().add_parameter(
            path, prm.value, vary=prm.vary, lo=prm.min, hi=prm.max,
            unit=prm.unit)
        # a variable declared ``vary=True`` is freed by every table build, as a
        # model row set True is (WP-2341), so the plan's free set is not edited
        self._variables[name] = prm
        self._commit_variable_edit(declared={name: prm}, removed=[])
        return path

    def remove_variable(self, name: str) -> str:
        """Delete a named variable, refusing while anything follows it.

        The refusal names the dependents, because the fix is theirs: untie them
        (or retie them elsewhere) and the variable is free to go.  Deleting it
        under them would leave ties naming a parameter that does not exist,
        which :meth:`_apply_ties` would then drop one build later — a
        constraint lost two moves away from the call that lost it.

        A tie whose *target* is this variable is the other direction and is not
        a refusal: it is the removed parameter's own constraint, so it goes with
        it.  Leaving it in the register would warn "no such parameter" on every
        table build afterwards, and a later ``add_variable`` of the same name
        would silently resurrect it — the new declaration's value overwritten by
        a tie the caller had already deleted.

        Returns the path removed.
        """
        self._before_write()
        if name not in self._variables:
            raise ValueError(
                f"no variable named {name!r}; declared: "
                f"{sorted(self._variables) or 'none'}")
        path = f"{VAR_PREFIX}{name}"
        dependents = sorted(p for p, spec in self._ties.items()
                            if path in spec.sources)
        if dependents:
            raise ValueError(
                f"{path!r} still has {len(dependents)} dependent(s) "
                f"({', '.join(dependents[:5])}"
                f"{'…' if len(dependents) > 5 else ''}); untie them first, or "
                "the ties would be left naming a parameter that no longer exists")
        del self._variables[name]
        self._ties.pop(path, None)  # its own tie, if it followed another variable
        self._free_paths = [p for p in self._free_paths if p != path]
        self._commit_variable_edit(declared={}, removed=[name])
        return path

    def _commit_variable_edit(self, *, declared: dict[str, Parameter],
                              removed: list[str]) -> None:
        """Land a variable edit: the fit is invalidated and a node is added."""
        # a declared variable follows nothing and nothing follows it yet, so no
        # value in the model moved — but the parameter *count* can have, and
        # every esd and statistic the last fit reported was computed against the
        # table as it stood
        self._invalidate_fit()
        if self.history is None:
            return
        node = self.history.add(
            parents=[self._head_id] if self._head_id else [],
            action=NodeAction(kind="set_variable",
                              variables={n: v.model_copy(deep=True)
                                         for n, v in declared.items()},
                              removed_variables=list(removed)),
            state=self.snapshot())
        self._head_id = node.id

    def tie(self, path: str,
            source: "str | dict[str, float] | Sequence[tuple[str, float]] | None" = None,
            *, scale: float = 1.0, offset: float = 0.0,
            expression: str | None = None) -> str:
        """Constrain the parameter dot-path ``path`` to ``scale·source + offset``, or to ``expression=``: a formula over ``add_variable`` names, trig in radians.

        The general affine form, of which :meth:`tie_equal` is the ``scale=1,
        offset=0`` case.  Complementary occupancies on a shared site are the
        other one a powder refinement reaches for often::

            ref.tie("phases.0.atoms.1.occ", "phases.0.atoms.0.occ",
                    scale=-1.0, offset=1.0)

        A constraint, not a restraint: ``path`` leaves θ and the freedom stays
        with ``source``, so the parameter count drops by one and the
        observation/parameter ratio rises — which is what makes the esds
        contract.  ``path`` takes its implied value immediately (the models are
        written through, as :meth:`set_values` writes them), so nothing is
        left describing the pre-tie state.

        Refuses rather than approximating, each with its own fix: an unknown
        path is a typo; a **locked** end is structurally fixed; an
        **already-tied** target names what holds it, and symmetry always
        outranks a user tie; a **tied source** carries no freedom, so the tie
        would be a chain — name what *it* follows; ``scale=0`` is
        :meth:`set_values` spelled obscurely; and an implied value outside the
        target's own bounds would start the bounded solver infeasible.

        A parameter the last fit's Le Bail or Pawley mode held fixed is
        accepted, and the tie constrains the next Rietveld fit.  A
        structure-free fit in between moves the pair only where it refines
        what drives them, as with a variable that sets a cell edge too.

        ``source`` takes **several** sources as well as one — a dict or a list
        of ``(path, coefficient)`` pairs — because the representation underneath
        has always been ``Σ c·source + const`` and only the verb was
        single-term::

            ref.tie("vars.B", {"vars.A": 1.0, "vars.C": 1.0})

        ``scale`` multiplies every term, so the one-source spelling is exactly
        the one-entry case of the many-source one and neither is a special
        path through the code.

        ``expression`` sets ``path`` by a formula in the grammar of
        ``docs/docs/reference/expressions.md`` instead (WP-2118)::

            ref.add_variable("B0", 0.5, vary=True, min=0.0)
            ref.add_variable("thD", 400.0, vary=True, min=50.0)
            ref.tie("phases.0.atoms.0.biso", expression="B0 * debye(thD / 300)")

        A formula reads **named variables and numbers only**, each name a
        variable from :meth:`add_variable` (the maintainer's ruling of
        2026-11-07).  To read a model parameter, tie it to a variable first and
        name the variable.  It always runs as a formula, linear or not, while
        ``source`` stays the constant matrix, so no linear tie changes value.
        Trigonometry is in radians (``pi`` is a constant) and every angle rietx
        stores is in degrees, so a cell angle enters as ``cos(beta * pi/180)``.
        :meth:`untie` releases it like any tie, checkout restores it, and the
        target's row in :meth:`parameters` reads ``tied: = <the formula>``.
        Refused, besides the target refusals above: a name that is not a
        declared variable, a formula that reads none (that is
        :meth:`set_values`), a value off the target's bounds or not finite at
        the variables' present values, and a target that is a displacement
        from where the fit began (a site DOF or a rigid-body increment), which
        no formula can set absolutely.

        Returns ``path``.  Like :meth:`set_vary`, the node is recorded only
        once the history tree exists.
        """
        self._before_write()
        if expression is not None:
            if source is not None:
                raise TypeError("tie() takes a source or an expression, not both")
            if scale != 1.0 or offset != 0.0:
                raise ValueError(
                    "scale and offset apply to a source; write them into the "
                    "expression instead")
            return self._declare_expression(path, expression)
        if source is None:
            raise TypeError("tie() needs a source path or an expression=")
        return self._declare_ties({path: (_tie_terms(source, float(scale)),
                                          float(offset))})[0]

    def _declare_expression(self, path: str, text: str) -> str:
        """Validate and apply one formula tie as one move (WP-2118).

        The formula's own refusals come from the table
        (``ParameterTable.add_expression``), so a declaration and a rebuild
        refuse the same things; what is checked here first is what only the
        refinement knows: which names are variables, and the caller's
        bounds at the values the variables hold now.
        """
        from .params.expression import Expression

        if not isinstance(text, str):
            raise TypeError(f"expression must be text, got {type(text).__name__}")
        table = self._working_table()
        self._tie_entry(table, path, role="target")
        if path in table.anchored_dof_paths or table._body_increment_kind(path):
            raise ValueError(
                f"{path!r} is a displacement from where the fit began (a site "
                "DOF or a rigid-body increment), so a formula cannot set it "
                "absolutely; set the quantity it moves by a parameter that is "
                "absolute, or tie it linearly")
        expr = Expression(text)
        if not expr.names:
            raise ValueError(
                f"the expression {text!r} reads no variable, so it fixes "
                f"{path!r} at a number; that is set_values, and it says so in "
                "the history")
        for name in expr.names:
            if name not in self._variables:
                hint = did_you_mean(name, self._variables, n=1)
                raise ValueError(
                    f"the expression for {path!r} reads {name!r}, which is not "
                    "a declared variable.  A formula reads named variables and "
                    f"numbers only: add_variable({name!r}, value) first, and to "
                    "read a model parameter tie it to that variable"
                    + (f"; {hint}" if hint else ""))
        before = {e.path: e.value for e in table.entries}
        # a target the caller set False is accepted, since the formula outranks
        # the setting (WP-2341, clause 7; ``ParameterTable.add_expression``)
        _add_formula(table, path, expr)
        moved = [e for e in table.entries if e.value != before[e.path]
                 or e.path == path]
        for e in moved:
            if not math.isfinite(e.value):
                raise ValueError(
                    f"the expression {text!r} gives {e.path}={e.value} at the "
                    "variables' present values; set them where it is defined")
        broken = [e for e in moved if not (e.lo <= e.value <= e.hi)]
        if broken:
            e = broken[0]
            more = f" ({len(broken)} parameters in all)" if len(broken) > 1 else ""
            raise ValueError(
                f"tying {path} to {text} implies {e.path}={e.value:g}"
                f"{self._owner_label(e.path)}, outside its bounds "
                f"[{e.lo:g}, {e.hi:g}]{more}; loosen that bound or set the "
                "variables nearer")
        self._register_ties(table, {path: TieSpec(expression=text, user=True)})
        return path

    def tie_equal(self, paths: list[str] | str, *,
                  source: str | None = None) -> list[str]:
        """Make every parameter matching ``paths`` one parameter.

        The verb §7 of McCusker et al. (1999) asks for twice — equal
        displacement parameters across similar atoms, chemically constrained
        occupancies — spelled the way the recommendation reads::

            ref.tie_equal(["phases.0.atoms.1.biso", "phases.0.atoms.2.biso",
                           "phases.0.atoms.3.biso"])

        Dot-path globs with fnmatch semantics, exactly as :meth:`set_vary`
        takes them.  The **first match in table order** carries the freedom and
        the rest follow it; name ``source`` to choose a different one (it need
        not be among the matches).  Table order is
        :meth:`parameters`' order, so which one that is is readable rather than
        guessed at.

        All-or-nothing, and a matched path that cannot be tied is a refusal
        rather than a silent omission — an unasked-for constraint that did not
        happen is the failure this verb exists to make impossible.  A glob that
        sweeps in a locked row is a glob to narrow, and the message names it.

        Returns the paths actually tied, source excluded.

        A literal path the model lacks raises with the nearest real path, as
        :meth:`set_vary` does (WP-1951).  A pattern matching no parameter
        warns when the others tie a group (WP-2303), and nothing matching at
        all raises.
        """
        self._before_write()
        globs = [paths] if isinstance(paths, str) else list(paths)
        table = self._working_table()
        self._refuse_unknown_literals(globs, table)
        known = [e.path for e in table.entries]
        matched = [p for p in known
                   if any(fnmatch.fnmatchcase(p, g) for g in globs)]
        if not matched:
            raise ValueError(f"no parameter matches {globs}")
        src = source if source is not None else matched[0]
        targets = [p for p in matched if p != src]
        if not targets:
            raise ValueError(
                f"{globs} matches only {src!r}, so there is nothing to tie to "
                "it; an equality group needs at least two parameters")
        tied = self._declare_ties({p: ([(src, 1.0)], 0.0) for p in targets})
        _warn_each(_empty_match_findings("tie_equal tied", globs, known))
        return tied

    def untie(self, paths: list[str] | str) -> list[str]:
        """Release user ties, recording a ``set_tie`` node.

        Globs match against the *declared* ties only, so a sweep such as
        ``untie("phases.0.atoms.*.biso")`` releases what this refinement tied
        and leaves symmetry alone.  A literal path that is not a user tie is
        refused with the reason — that call meant one specific parameter, and a
        silent no-op would read as success.  A pattern matching no parameter
        of the model warns (WP-2303); one matching parameters none of which
        is a user tie stays silent, so a repeated sweep says nothing.

        An untied parameter comes back **held** at the value its tie last gave
        it, not free: releasing a constraint is not a decision to refine, and
        :meth:`set_vary` is where that decision is spelled.
        """
        self._before_write()
        globs = [paths] if isinstance(paths, str) else list(paths)
        import fnmatch

        hits = [p for p in self._ties
                if any(fnmatch.fnmatchcase(p, g) for g in globs)]
        table = self._working_table()
        known = {e.path: e for e in table.entries}
        for glob in globs:
            if not is_literal_path(glob) or glob in hits:
                continue
            entry = known.get(glob)
            if entry is None:
                raise _unknown_path_error(glob, known, self.instrument)
            if entry.tie is not None:
                raise ValueError(
                    f"{glob!r} is tied by symmetry, not by this refinement, and "
                    "cannot be released")
            raise ValueError(f"{glob!r} is not tied")
        # a pattern naming no parameter at all, against the table rather than
        # the ties, so a repeated untie matches and stays silent (WP-2303)
        empty = _empty_match_findings("untie released", globs,
                                      [*known, *self._ties])
        if not hits:
            _warn_each(empty)
            return []
        derived = table.derived_paths()
        previous = dict(self._ties)
        for path in hits:
            del self._ties[path]
            if path in self._applied_ties and path not in derived:
                # a register entry symmetry has since taken over is dropped from
                # the register and left alone on the table: releasing it there
                # would strip the space group's tie for one build.  A row a
                # formula's block writes is left too: the commit writes the
                # value the block last gave it, and the next build, without
                # the register entry, holds it there (WP-2118)
                table.set_tie(path, None)
        try:
            self._commit_tie_edit(table, ties={}, untied=hits)
        except BaseException:
            self._ties = previous   # a refused untie releases nothing
            raise
        _warn_each(empty)
        return hits

    # ------------------------------------------------------------------
    # caller-declared holds (WP-1435)
    # ------------------------------------------------------------------
    def hold(self, path_globs: list[str] | str) -> list[str]:
        """Fix these: :meth:`set_vary` with ``False``.

        Kept as a thin caller of the setting while the refine setting replaces
        the hold register.  Returns the paths whose setting or free state the
        call changed, sorted, and records the ``set_vary`` node; a second call
        over the same glob returns ``[]`` and records nothing.  An unknown
        literal path raises, and a pattern matching no parameter warns, naming
        it (WP-2303).

        A fixed row stays fixed whatever a plan asks: a stage whose ``turn_on``
        matches it records it on ``StageResult.blocked_by_hold``.  The case it
        is for is calibrate-on-a-certified-standard::

            ref.hold("phases.0.cell.*")        # set_vary("phases.0.cell.*", False)
            ref.fit(data, plan="instrument_calibrate")

        Two refusals are this verb's own.  A literal naming a row that follows
        others, as cubic ``b`` follows ``a``, is refused naming them, since a
        fix on it would stop nothing.  And a rigid body owns its atoms'
        coordinates as symmetry owns a special position, so a glob reaching a
        row a body places is refused, naming the body's own origin, rotation and
        torsions to fix instead.

        A series or a joint fit fixes a path on every pattern through
        ``declare=rietx.Declaration(held=[...])`` (WP-2300).
        """
        self._before_write()
        globs = [path_globs] if isinstance(path_globs, str) else list(path_globs)
        table = self._working_table()
        known = {e.path for e in table.entries}
        for glob in globs:
            if not is_literal_path(glob) or glob in known:
                continue
            raise _unknown_path_error(glob, known, self.instrument)
        hits = sorted(p for p in known
                      if any(fnmatch.fnmatchcase(p, g) for g in globs))
        # a body owns its atoms' coordinates as symmetry owns a special
        # position, and the fix that means anything is on the body's own
        # DOFs (WP-1805's record); a glob sweeping body rows is refused too,
        # since fixing half of what it names would be a silent partial hold
        owned = table.body_rows()
        if blocked := [p for p in hits if p in owned]:
            # every body the sweep reached, in the order it reached them, so
            # the name and the globs are the same bodies' (a glob over several
            # bodies' atoms names each one's DOFs, not only the first's)
            bases = table.body_row_bases()
            owners = list(dict.fromkeys(bases[p] for p in blocked))
            names = list(dict.fromkeys(owned[p] for p in blocked))
            raise ValueError(
                f"cannot hold {blocked[0]!r}"
                + (f" and {len(blocked) - 1} more" if len(blocked) > 1 else "")
                + (f": placed by rigid body {names[0]!r}" if len(names) == 1 else
                   f": placed by rigid bodies {', '.join(map(repr, names))}")
                + f"; hold {'the' if len(owners) == 1 else 'each'} body's own "
                "origin, rotation and torsions instead "
                f"({', '.join(_body_dof_globs(b, table) for b in owners)})")
        ties = set(self._applied_ties)
        for path in globs:
            e = table.entries[table._paths[path]] if path in known else None
            if (e is not None and e.tie is not None and not e.locked
                    and not table.takes_setting(path, ties)):
                raise ValueError(_follows_not_held(path, e))
        changed, _ = self._write_vary(globs, False, record_unchanged=False)
        if changed:
            # an esd measured with the parameter free no longer describes this
            # state
            self._invalidate_fit()
        _warn_each(_empty_match_findings("hold held", globs, known))
        return sorted(changed)

    def hold_floating_origin(self) -> list[Diagnostic]:
        """Fix the origin of every phase whose space group lets it float.

        In a polar group (P 6₃ m c, P 4 m m, Pna2₁, Cc, P 1, …) every atom has
        a free coordinate along the polar axis, and shifting the whole structure
        along it changes no intensity, so a fit that frees them all has a flat
        direction it walks and quotes an esd along (``FLAT_DIRECTION``, ρ = −1).
        This sets ``Phase.floating_origin = "hold"`` on each phase whose group
        floats (:func:`~rietx.crystallography.wyckoff.floating_origin_basis`)
        and records one ``edit_model`` node.  The parameter table then holds,
        per floating direction, the first atom's displacement DOF that a shift
        along it moves, so a plan that frees ``phases.*.atoms.*.dof.*``
        leaves that atom where it is and the other atoms' coordinates are
        quoted relative to it.  The same as setting the field yourself: since
        WP-1912 the table does the holding, so a series pattern, a joint
        pattern and a history replay hold the same atom.

        Opt-in: nothing is held unless this is called or the field is set.
        :meth:`unhold` on a held DOF takes it back, with the rest of that
        phase's fix.  A direction the caller's own ties or holds already fix
        gets no second hold.  The alternative is a least-squares restraint on
        a weighted centroid of the sites along the axis, which keeps an esd on
        every atom (Flack & Schwarzenbach, 1988, Acta Cryst. A44, 499):
        ``Phase.floating_origin = "centroid"``, set on the phase rather than
        through this verb, which leaves a phase already declaring either alone
        and says so: a ``"centroid"`` phase gets an
        ``ORIGIN_FIXED_ON_POLAR_AXIS`` naming its declaration, so a ``[]``
        never stands for a phase the verb declined to change (WP-2029).

        A phase where the table would hold nothing is left undeclared: its
        origin is fixed already by the caller's own ties or holds, or no DOF
        the shift moves is free to hold.  So every declaration this sets holds
        something :meth:`unhold` can name.  A declaration set by hand that
        holds nothing is withdrawn with :meth:`edit`.

        Returns what the table holds: one ``ORIGIN_FIXED_ON_POLAR_AXIS``
        (info) per phase that needed a hold, naming the held parameters in
        ``where``, and an ``ORIGIN_NOT_FIXED`` (warning) where a direction has
        no untied DOF to hold, so the flat direction is still there.  A phase
        already declaring ``"centroid"`` gets the same info code, saying it was
        left as declared.  A structure with no polar phase returns ``[]`` and
        records nothing.
        """
        from .crystallography.symmetry import resolve_group
        from .crystallography.wyckoff import floating_origin_basis

        structure = self.structure.model_copy(deep=True)
        declared: list[int] = []
        for ip, phase in enumerate(structure.phases):
            if phase.floating_origin is not None:
                continue
            sg = resolve_group(phase.space_group, phase.symmetry_operations)
            if len(floating_origin_basis(sg)) > 0:
                phase.floating_origin = "hold"
                declared.append(ip)
        if not declared:
            return _origin_diagnostics(self._working_table())
        probe = self._table_for(structure)
        holding = {ip for ip, _ in probe.origin_holds.values()}
        for ip in declared:
            if ip not in holding:
                structure.phases[ip].floating_origin = None
        if holding & set(declared):
            self.edit(structure=structure, label="hold_floating_origin")
        return _origin_diagnostics(probe)

    def _table_for(self, structure: Structure) -> ParameterTable:
        """A table over ``structure`` with this refinement's ties and holds.

        What a fresh :meth:`_working_table` would be for a model not yet
        adopted, for a verb that has to ask the table before it records
        anything (:meth:`hold_floating_origin`).  :meth:`edit` builds the same
        one over the model it accepts.
        """
        table = ParameterTable(structure, self.instrument)
        self._declare_variables(table)
        self._apply_ties(table)
        self._apply_pins(table)
        return table

    def unhold(self, path_globs: list[str] | str) -> list[str]:
        """Undo a fix: :meth:`set_vary` with ``None``.

        Kept as a thin caller of the setting while the refine setting replaces
        the hold register (WP-2341, D6).  Returns the paths released, sorted.

        Globs match the rows set ``False`` only, so a sweep such as
        ``unhold("phases.0.cell.*")`` returns what was fixed and leaves a row
        set ``True`` as it was.  A literal path that is not fixed is refused
        with the reason, exactly as :meth:`untie` refuses one that is not tied:
        that call meant one parameter, and a silent no-op would read as
        success.  A pattern matching no parameter of the model warns
        (WP-2303); one matching parameters none of which is fixed stays
        silent, so a repeated sweep says nothing.

        A released parameter stays **fixed** at its current value until
        ``set_vary(path, True)`` or a stage of a named plan frees it.
        Withdrawing a fix is not a decision to move the parameter.  Where other
        parameters are set to refine the call **warns** so, since a fit with no
        plan refines those and leaves the released one alone.

        A DOF the table holds to fix a floating origin (``Phase.floating_origin``,
        WP-1912) is released by setting that field back to ``None``, recorded
        as an ``edit_model`` node, the one node of the call where it releases a
        caller's hold too.  That takes back the phase's whole fix, so
        unholding one of P 1's three held DOFs releases all three, and all three
        are returned.  Which of the two holds a path is
        ``ParameterTable.held_by``'s answer.
        """
        self._before_write()
        globs = [path_globs] if isinstance(path_globs, str) else list(path_globs)
        table = self._working_table()
        ties = set(self._applied_ties)
        fixed = [p for p in table.paths_with_setting(False)
                 if table.takes_setting(p, ties)]
        hits = sorted(p for p in fixed
                      if any(fnmatch.fnmatchcase(p, g) for g in globs))
        # A floating-origin hold is the table's, from the phase's own
        # declaration (WP-1912), so it is lifted by taking that declaration
        # back: per phase, since the table re-derives the whole fix at the next
        # build and a register of exceptions would be a second authority.
        origin = table.origin_holds
        released = {ip for p, (ip, _) in origin.items()
                    if table.held_by(p) == "origin"
                    and any(fnmatch.fnmatchcase(p, g) for g in globs)}
        origin_hits = sorted(p for p, (ip, _) in origin.items() if ip in released)
        literals = [g for g in globs
                    if is_literal_path(g) and g not in hits
                    and g not in origin_hits]
        if literals:
            glob = literals[0]
            known = [e.path for e in table.entries]
            if glob not in known:
                raise _unknown_path_error(glob, known, self.instrument)
            raise ValueError(f"{glob!r} is not held by this refinement")
        # against the table rather than the fixed rows, so a repeated unhold
        # matches and stays silent (WP-2303)
        empty = _empty_match_findings(
            "unhold released", globs, [e.path for e in table.entries])
        if not hits and not origin_hits:
            _warn_each(empty)
            return []
        # The state the whole call leads to, asked before anything is written:
        # a fix can be what pins a "centroid" phase's shift with a tied phase,
        # and so can a floating-origin declaration, so releasing either is
        # refused here, in this verb's voice, with the models as they were
        # (WP-2029).  Only a phase declaring a floating origin can meet that
        # refusal, so no other call pays the probe's table build.
        on_models = [p for p in hits if not is_variable_path(p)]
        if table.origin_phases:
            structure = self.structure.model_copy(deep=True)
            instrument = self.instrument.model_copy(deep=True)
            for ip in released:
                structure.phases[ip].floating_origin = None
            table.write_setting(structure, instrument, on_models, None)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                probe = ParameterTable(structure, instrument)
                self._declare_variables(probe)
                self._apply_ties(probe)
                self._apply_pins(probe)
            check_origin_ties(probe)
        changed: list[str] = []
        if hits and not origin_hits:
            changed = self.set_vary(hits, None)
            self._invalidate_fit()
        if origin_hits:
            # One call records one node (WP-2029): the settings are written on
            # the models first, and the edit that takes back the declaration
            # records both in its snapshot.  The released origin DOFs stay
            # fixed: ``edit`` takes them out of the free set
            # (``_release_origin_fixed``).
            kept = (self.structure.model_copy(deep=True),
                    self.instrument.model_copy(deep=True),
                    {k: v.vary for k, v in self._variables.items()})
            table.write_setting(self.structure, self.instrument, on_models, None)
            for path in hits:
                if is_variable_path(path):
                    self._variables[path[len(VAR_PREFIX):]].vary = None
            structure = self.structure.model_copy(deep=True)
            for ip in released:
                structure.phases[ip].floating_origin = None
            label = "unhold: floating origin"
            if hits:
                label += f", and the fix on {', '.join(hits)}"
            try:
                self.edit(structure=structure, label=label)
            except BaseException:
                self.structure, self.instrument = kept[0], kept[1]
                for k, v in kept[2].items():
                    self._variables[k].vary = v
                raise
            if hits:
                self._held = [p for p in self._held if p not in set(hits)]
                after = self._working_table()
                changed = [e.path for e in after.entries
                           if table.setting(e.path) != after.setting(e.path)]
        _warn_each(empty)
        released_now = sorted(set(hits) | set(origin_hits))
        if table.paths_with_setting(True) and released_now:
            warnings.warn(_released_stays_fixed(released_now), UserWarning, stacklevel=2)
        return sorted(set(hits) | set(changed) | set(origin_hits))

    def _declare_ties(self, spec: "dict[str, tuple[list[tuple[str, float]], float]]"
                      ) -> list[str]:
        """Validate and apply ``{target: (terms, offset)}`` as one move.

        ``terms`` is the ``(path, coefficient)`` list the affine block has
        always held; a single-source tie arrives here as a one-entry list, so
        there is no second path through the checks for it.
        """
        table = self._working_table()
        for path, (terms, offset) in spec.items():
            entry = self._tie_entry(table, path, role="target")
            implied = offset
            for source, scale in terms:
                if path == source:
                    raise ValueError(f"{path!r} cannot be tied to itself")
                if scale == 0.0:
                    # one term at zero is the whole tie, and its sentence is
                    # the pre-WP-1119 one, byte for byte; among several it is
                    # a term that says nothing, and the fix is to drop it
                    raise ValueError(
                        f"a tie with scale 0 fixes {path!r} at {offset}; that "
                        "is set_values, and it says so in the history"
                        if len(terms) == 1 else
                        f"the term on {source!r} has coefficient 0, so this "
                        f"tie does not depend on it; drop the term")
                implied += scale * self._tie_entry(
                    table, source, role="source").value
            if not (entry.lo <= implied <= entry.hi):
                raise ValueError(
                    f"the tie puts {path}={implied:g} outside its bounds "
                    f"[{entry.lo}, {entry.hi}]")
        specs = {path: TieSpec(terms=list(terms), const=offset, user=True)
                 for path, (terms, offset) in spec.items()}
        # **The table first, the register second, and never interleaved.**
        # ``set_tie`` rebuilds the affine block, which raises on a cycle — now
        # reachable through a user's own ties, since WP-1119 lets a variable be
        # a tied source.  Interleaved, a group whose *second* target closes a
        # cycle left the first one in ``self._ties`` with no history node and no
        # table: half a ``tie_equal``, applied by a call that reported failure.
        # The table is thrown away on the raise, so writing it first costs
        # nothing and makes the declaration the single move it says it is.
        before = {e.path: e.value for e in table.entries}
        for path, (terms, offset) in spec.items():
            table.set_tie(path, AffineTie(terms=tuple(terms), const=offset))
        # The target's own bounds are checked above; a displacement DOF has
        # none, and the bound it breaks is on the coordinate its symmetry
        # tie reaches.  Found here, in this verb's voice and naming what the
        # caller wrote, rather than at the model write-back (#246).
        table.refresh_ties()
        broken = [e for e in table.entries if e.value != before[e.path]
                  and not (e.lo <= e.value <= e.hi)]
        if broken:
            e = broken[0]
            wrote = "; ".join(
                f"{p} to {_tie_text(AffineTie(terms=tuple(t), const=o))}"
                for p, (t, o) in spec.items())
            more = f" ({len(broken)} parameters in all)" if len(broken) > 1 else ""
            raise ValueError(
                f"tying {wrote} implies {e.path}={e.value:g}"
                f"{self._owner_label(e.path)}, outside its bounds "
                f"[{e.lo:g}, {e.hi:g}]{more}; loosen that bound or change "
                "the tie")
        self._register_ties(table, specs)
        return list(spec)

    def _register_ties(self, table: ParameterTable,
                       specs: dict[str, TieSpec]) -> None:
        """Add ``specs`` to the register and commit ``table``, as one move."""
        previous = dict(self._ties)
        self._ties.update(specs)
        try:
            self._commit_tie_edit(table, ties=specs, untied=[])
        except BaseException:
            # a refused tie must not stay registered: the call reported
            # failure, and a retry would meet "already follows" (#246)
            self._ties = previous
            raise

    def _owner_label(self, path: str) -> str:
        """`` (atom O1 of phase X)`` for an atom's path, else ``""``."""
        parts = path.split(".")
        if len(parts) > 3 and parts[0] == "phases" and parts[2] == "atoms":
            try:
                phase = self.structure.phases[int(parts[1])]
                return f" (atom {phase.atoms[int(parts[3])].label} of phase {phase.name})"
            except (ValueError, IndexError):
                pass
        return ""

    def _commit_tie_edit(self, table: ParameterTable, *,
                         ties: dict[str, TieSpec], untied: list[str]) -> None:
        """Land a tie edit: values follow, models are written, a node is added."""
        # a tie that lets a "centroid" phase slide only with another phase is
        # refused before anything is written (WP-2029); the callers put the
        # register back on the raise
        check_origin_ties(table)
        table.refresh_ties()  # a new dependent takes its source's value at once
        self._write_back(table)
        # the plan's free set loses what the tie took; a row set True is freed
        # by every build, so it is not written in (WP-2341, clause 8)
        free_now = set(table.free_paths)
        self._free_paths = [q for q in self._free_paths if q in free_now]
        # the fitted curve, its statistics and its esds all described a model
        # with a different parameter count
        self._invalidate_fit()
        if self.history is None:
            return
        node = self.history.add(
            parents=[self._head_id] if self._head_id else [],
            action=NodeAction(kind="set_tie", ties=ties, untied=list(untied)),
            state=self.snapshot())
        self._head_id = node.id

    def distortion_block_tests(self, data: PatternData, *, hold=None,
                               detectability_bar: float | None = None,
                               detectability_probe: float | None = None,
                               reduced_to=None, reduced_retest: bool = True):
        """Refit with irrep blocks held at 0 and compare, for any blocks the caller names (WP-1419).

        For a child stated on mode amplitudes and fitted on ``data`` with its
        blocks free.  ``hold`` is a list whose items are a block, or a set of
        blocks held at 0 together, each named by its ``(irrep, k,
        isotropy_group)`` key or its
        :class:`~rietx.schemas.results.DistortionTotal`; ``None`` holds every
        block that is not parent-invariant and that the fit freed throughout,
        each alone.  Every item gets one
        restricted refit from this fit's optimum, freeing everything else this
        fit freed, and one :class:`~rietx.report.DistortionBlockTest` row: ΔBIC
        at N/f² (the restricted fit's f, as :func:`~rietx.report.compare_freed`),
        Λ = Δχ²/(χ²_red·f²) with the full fit's χ²_red and f and its p against
        χ²_m, both χ², and, when ``detectability_bar`` is given, A_det at that
        bar (no default: without it none is computed) and
        ``detectability_probe``, the amplitude in Å of its one predict per mode
        (the caller's, required with a bar).  Each row also carries the two
        fits' statuses and last shifts, ``chi2_ordered`` (as
        :class:`~rietx.report.FreedComparison` spells them), and
        ``collinearity`` with ``collinearity_partners``, from the covariance of
        the fit the row stands against.  Blocks of a touched phase that get no
        row are listed in ``untested`` with the reason.

        A restricted fit below the full one restarts the full fit from there
        and tests every set again; each restart is recorded with the rows
        measured before it (``tests_before``: never evidence about a block,
        since they stand against a fit the restart proved short).

        ``reduced_to`` names the blocks of one phase a reduced child keeps;
        every other block ``hold=None`` would hold there is set to 0 and held,
        the child is refitted, and the call runs on it.  By default
        (``reduced_retest=True``) every single block whose final row reads
        ΔBIC ≤ 0 and Λ p ≥ ``DISTORTION_REDUCED_RETEST_P`` is tested again in
        the child reduced to the blocks reading above ``SOLVE_TIE_DELTA_BIC``
        plus itself (``reduced_retests``; Kerman et al. 2012 § 3.5's inclusion
        step).  It costs two refits per such block; ``reduced_retest=False``
        skips it.  Thresholding the final rows on those two numbers to drop
        blocks is the misuse the retest exists for: other blocks can carry a
        real block's intensity.  No verdict is read and no warning raised.
        Opt-in because it refits (one refit per held set, and the retests).
        The whole record is :func:`rietx.report.distortion.distortion_block_tests`'s.

        Runs on a private copy: this refinement, its history and its result
        are left as they are, and a restarted full fit is returned on the
        record (``restarted_result``).
        """
        from .report.distortion import distortion_block_tests

        return distortion_block_tests(self, data, hold=hold,
                                      detectability_bar=detectability_bar,
                                      detectability_probe=detectability_probe,
                                      reduced_to=reduced_to, reduced_retest=reduced_retest)

    def suggest(self, data: PatternData, *, top_n: int = 5,
                include: "str | list[str]" = "*",
                exclude: "list[str] | tuple[str, ...]" = (),
                mode: Mode | None = None,
                two_theta_limits: tuple[float, float] | None = None,
                report=None) -> "SuggestionResult":
        """Which held parameter should be freed next?  Ranked, gated, read-only.

        Every held-but-refinable parameter (the :meth:`parameters` surface:
        locked, tied and mode-fixed rows never enumerate) matching
        ``include``/``exclude`` (each a pattern or a list; one matching no
        parameter warns, WP-2303) is scored by its exact Gauss-Newton
        one-parameter gain at the current state — one combined probe table
        (free ∪ candidates), one Jacobian build, no solve — then gated for
        absorption by the free set and grouped by pairwise collinearity, so a
        tie comes back as one unresolved :class:`CandidateGroup`, never a
        confident winner (:meth:`SuggestionResult.best_or_none` returns
        ``None`` rather than defend one).  Each gain is the one reachable
        inside the parameter's bounds, so a parameter on its floor whose
        gradient points through it is not suggested (WP-1998): it is listed
        in ``bound_limited`` with its unbounded figure beside it.  Every
        scored parameter is in one list, except that ``top_n`` cuts the groups
        past it, and the members of a cut group are in none; a large ``top_n``
        lists them all.

        Read-only means literally: the probe table is applied to **deep
        copies** of the models before compiling, no history node is recorded
        (*considering* freeing is not a refinement move), and
        ``result_``/working state are untouched.

        Surface roughness on its floor, a Stephens block at S ≡ 0 and an FCJ
        axial ratio on zero are probed from where their stage would start
        (``seeded=True``, ``seed_value`` says from where).  A width on its
        floor is probed where it is, from its physical column
        (``strategy.suggest`` has the measurement).  The
        seeds live in a **second** build whose only
        contribution is those candidates' columns: the residual, the free
        block and every live column come from the unseeded current state.
        Measured on the layers suite's truth fixture, seeding the shared
        state instead broadens every peak, moves the probe χ²_red from ~1 to
        7.1, and hands every width parameter a spurious gain ≈ 3×10⁴ at a
        converged fit — the confident wrong answer this method exists to
        never give.  ``chi2_red`` and ``noise_floor`` are therefore the
        *current state's*, seeds excluded.

        ``two_theta_limits`` is :meth:`fit`'s range, in the pattern's own
        abscissa unit (degrees 2θ on a scan, µs on a time-of-flight bank);
        ``None`` uses the last call's.

        ``report`` takes a :class:`~rietx.report.FitReport` (or its
        ``suggested_actions``): candidates whose path matches an action's
        paths are annotated with the action's kind — two independent methods
        agreeing.  Layer 2 speaks a closed template vocabulary while the
        leverage ranking covers every table entry, so a top candidate with no
        ``action_kind`` (an instrument width, an atom DOF) is an expected
        disagreement, not an inconsistency.
        """
        if mode is not None:
            check_mode(mode)
        _refuse_without_atoms(self.structure, mode or self._mode, "suggest()")
        require_matched_axis(data, "Refinement.suggest()",
                             instrument=self.instrument)
        require_intensity_basis(data, "Refinement.suggest()")
        require_counts(data, "Refinement.suggest()",
                       two_theta_limits=two_theta_limits or self._two_theta_limits)
        from .strategy.staged import ROUGHNESS_SEED, STRAIN_SEED_PPM
        from .strategy.suggest import Candidate, build_suggestion

        mode = mode or self._mode
        limits = two_theta_limits or self._two_theta_limits
        includes = [include] if isinstance(include, str) else list(include)
        # a bare string is one pattern, as ``include`` takes it: split into
        # characters, its ``*`` excluded every candidate
        excludes = [exclude] if isinstance(exclude, str) else list(exclude)
        rows = self.parameters(mode=mode)
        # Rule 4's empty match (WP-2303): a misspelt include scores nothing
        # and a misspelt exclude lets its candidates through, both silently
        known = {row.path for row in rows}
        _warn_each(_empty_match_findings("suggest(include=) scored", includes,
                                         known, literals=True,
                                         instrument=self.instrument)
                   + _empty_match_findings("suggest(exclude=) excluded", excludes,
                                           known, literals=True,
                                           instrument=self.instrument))

        table = self._probe_table(mode)
        free_before = set(table.free_paths)

        import fnmatch

        # a row the caller fixed (its setting ``False``) is no candidate: a
        # trial honours the settings it copied (WP-2341, A9), and its probe
        # table would skip the held row without ever freeing it
        cand_paths = [
            row.path for row in rows
            if row.refinable and not row.free and row.vary is not False
            and any(fnmatch.fnmatchcase(row.path, g) for g in includes)
            and not any(fnmatch.fnmatchcase(row.path, g) for g in excludes)]
        if cand_paths:
            # A wavelength first, while the cell is still held: ``set_vary``
            # declines one beside a free cell, and the probe frees a held
            # cell as a candidate too, so in one call the wavelength was
            # neither scored nor reported (WP-2002, found when Le Bail began
            # to offer it).  Each candidate is scored alone against the free
            # set, where the cell is held, so this is the gain it would have.
            lam = set(table._wavelength_paths())
            table.set_vary([p for p in cand_paths if p in lam], True)
            table.set_vary([p for p in cand_paths if p not in lam], True)

        from .optimize.least_squares import (
            _freeze_cell_windows,
            _freeze_size_cap,
            _freeze_strain_cap,
        )

        def probe():
            """Compile the table's state on model copies; return (jac, resid)."""
            jac, resid, n_data[0], blocks[0], model = self._probe_state(
                table, data, mode, limits)
            if compiled[0] is None:
                compiled[0] = model
            return jac, resid

        n_data = [0]
        blocks = [()]
        compiled = [None]

        # build 1 — the honest current state: residual, free block, and every
        # candidate column whose physical derivative is quotable there
        jac, resid = probe()
        blocks_now = blocks[0]
        fp = table.free_paths

        # build 2 — three kinds of floor candidate only.  A Stephens block at
        # S ≡ 0 (√'s unbounded slope), Suortti roughness at b = 0 (the
        # identity) and an FCJ aperture on zero (a nearly zero column) are
        # scored from the seeded state a stage would start such a solve at,
        # so those columns (and only those) come from build 2.
        # A width on its floor stays in build 1.  Its column there is the
        # physical one (WP-1938), and probed from a 1e-3 seed it led the list
        # with gains no refit realised (``strategy.suggest`` has the numbers).
        seeded: dict[str, float] = {}
        rough = [p for p in cand_paths
                 if p.startswith("instrument.geometry.surface_roughness.")]
        for p in table.seed_floored(rough, ROUGHNESS_SEED):
            seeded[p] = ROUGHNESS_SEED
        strain = [p for p in cand_paths if ".microstrain.dof." in p]
        entries = {e.path: e for e in table.entries}
        for p in table.seed_stephens(strain, STRAIN_SEED_PPM):
            seeded[p] = entries[p].value
        # an FCJ aperture on zero, from where a stage freeing it starts
        # (WP-1955): S/L first, so H/L reads its partner's lifted value and
        # the pair never sits on the S/L = H/L line
        for p in apertures_to_lift(cand_paths):
            start = axial_lift_start(
                p, table.decode(table.x0())[axial_partner(p)])
            seeded.update(dict.fromkeys(table.seed_floored([p], start), start))
        if seeded:
            jac2, _ = probe()
            for i, p in enumerate(fp):
                if p in seeded:
                    _copy_seeded_column(jac, jac2, i, blocks_now, blocks[0], p)
        free_idx = [i for i, p in enumerate(fp) if p in free_before]
        # in Pawley mode the intensity block co-refines with anything, so it
        # belongs to the free block, not to the candidates
        free_idx += list(range(len(fp), jac.shape[1]))
        # where each column was measured and the box a stage would solve it
        # in, read after seeding so a seeded row's room starts at its seed:
        # a gain the bounds cannot reach is not a suggestion (WP-1998).  The
        # stage's own per-stage bounds are frozen here exactly as
        # ``run_least_squares`` freezes them, or a sample width already on its
        # strain/size cap (armed only once reached) scores its full gain
        # against a box the stage would never give it
        _freeze_cell_windows(compiled[0], table,
                             self._plan_settings["phase_support_sigma"])
        _freeze_strain_cap(compiled[0], table)
        _freeze_size_cap(compiled[0], table)
        x_at = table.x0()
        lo_at, hi_at = table.bounds()
        candidates = [
            Candidate(path=p, index=i, seeded=p in seeded,
                      seed_value=seeded.get(p), value=float(x_at[i]),
                      lo=float(lo_at[i]), hi=float(hi_at[i]))
            for i, p in enumerate(fp) if p not in free_before]
        chi2_red = float(resid @ resid) / max(len(resid) - len(free_idx), 1)
        actions = () if report is None else getattr(
            report, "suggested_actions", report)
        # the data rows' serial correlation, which ΔBIC's N must not ignore
        # (#270): the data block leads the row layout, penalty rows after it
        inflation = berar_lelann_factor(resid[:n_data[0]])
        return build_suggestion(jac, resid, free_idx, candidates,
                                chi2_red=chi2_red, top_n=top_n,
                                actions=actions, esd_inflation=inflation)

    def _probe_table(self, mode: Mode) -> ParameterTable:
        """The working table with the free set a stage in ``mode`` would leave
        free: :meth:`_run_stage`'s mode-fixed drop, mirrored (WP-1050)."""
        table = self._working_table()
        reach = table.column_reach()
        pmodes = phase_modes(self.structure, mode)
        fixed = [p for p in table.free_paths
                 if mode_fixed_column(reach.get(p, [p]), pmodes)]
        if fixed:
            table.set_vary(fixed, False)
        return table

    def _probe_state(self, table: ParameterTable, data: PatternData,
                     mode: Mode, limits):
        """``table``'s state compiled on model copies, nothing solved.

        Returns ``(jac, resid, n_data, blocks, model)``: the solver's weighted
        rows and their Jacobian over ``table``'s free columns (a Pawley block's
        appended), the data row count, the row layout and the compiled model
        the rows were read on.  The one probe
        :meth:`suggest` and :meth:`_held_shift_over_esd` read, so the two
        cannot disagree about the state they score.
        """
        from .optimize.least_squares import _jacobian_for, _make_residual

        structure = self.structure.model_copy(deep=True)
        instrument = self.instrument.model_copy(deep=True)
        table.apply_to_models(structure, instrument)
        # at the windows the last answer was measured on: a closing
        # stage's (WP-2002), or the 2 % truncation reads as a gain on
        # every width and background candidate at a converged fit
        model = _compile_for(structure, instrument, data, mode=mode,
                             limits=limits,
                             moving_paths=set(table.moving_paths),
                             window_area_tol=recorded_window_tol(
                                 self._plan_settings["window_area_tol"]))
        # a "centroid" phase's origin rows, or the probe's covariance
        # reads the floating origin as a flat direction (WP-1912)
        model.origin = compile_origin(model, table)
        carried = False
        structure_free = any(cp.mode != "rietveld" for cp in model.phases)
        if (self._model is not None and structure_free
                and self._model.mode == mode):
            _carry_lebail(self._model, model)
            carried = True
        elif structure_free and self._pending_reflections:
            # a checkout's pending intensities seed the probe too — but
            # they stay pending: the next *stage* consumes them, not this
            _restore_lebail(self._pending_reflections, model)
            carried = True
        probe = Stage("suggest", [])
        # a Pawley probe with nothing carried partitions the data as a
        # Le Bail one does.  A fit solves its flat start (WP-2062); the
        # probe solves nothing, so at that start every candidate's column
        # is drawn on equal-height peaks and χ²_red, which sets the noise
        # floor, is 9-14x the partitioned one: cold on FAP and NAC it
        # returned no suggestion at all, which reads as a converged fit.
        # A Pawley phase beside Rietveld ones (WP-2321) has the block too.
        if mode == "lebail" or (model.pawley is not None and not carried):
            model.lebail_update(table.decode(table.x0()),
                                n_cycles=probe.lebail_cycles, tol=probe.lebail_tol)
        if model.pawley is not None:
            model.build_pawley_restraint()
        x0 = table.x0()
        if model.pawley is not None:
            x0 = np.concatenate([x0, model.pawley_x0()])
        return (_jacobian_for(model, table, self._backend)(x0),
                _make_residual(model, table)(x0), model.n_points,
                row_layout(model), model)

    def _held_shift_over_esd(self, data: PatternData) -> "dict[str, float | None] | None":
        """How far ``data`` would move each held path if it were freed, in esds.

        The writer of
        :attr:`~rietx.schemas.sequential.SeriesEntry.held_shift_over_esd`
        (WP-2336).  At the current state, each path the caller fixed
        (its setting ``False``, WP-2341) is freed alone in a probe table beside the free set a
        stage would leave free, and scored by
        :func:`~rietx.optimize.statistics.one_parameter_shifts`: one
        Gauss-Newton step with every free column refitted, over the esd that
        refit would quote.  One Jacobian build, no solve, read-only as
        :meth:`suggest` is.  Each path is scored with the other held paths
        still held.

        ``None`` where nothing is held.  A held path that a freed fit could
        not move (locked, tied, force-fixed by the intensity mode, a
        wavelength beside a free cell), whose column has no gradient, or
        whose column the free set absorbs, maps to ``None``.  A held path
        absent from this model is left out.
        """
        from .optimize.statistics import one_parameter_shifts

        mode = self._mode
        table = self._probe_table(mode)
        # the caller's fixes are the rows whose setting is ``False`` (WP-2341)
        # that could carry one: a locked row the model writes ``False`` on (a
        # neutron source's polarization, line 0's weight) is the schema's, not
        # the caller's, so it is left out, as ``sequential._held_values`` leaves
        # it out.  A tied source (a coordinate on its DOFs) stays, and reads
        # ``None`` below, since no fit frees it directly
        paths = [p for p in table.paths_with_setting(False)
                 if table.held_by_setting(p) or table.takes_setting(p)]
        if not paths:
            return None
        free_before = set(table.free_paths)
        # the probe table is this call's own, so the fix is lifted and never put
        # back (``set_held`` cannot release a row the model fixed)
        table._lift_holds(set(paths))
        # a wavelength first, while a held cell is still held: ``set_vary``
        # declines one beside a free cell, and in one call the held cell
        # (earlier in the table) was freed first, so a held wavelength read
        # ``None`` though each path is scored with the others held (suggest's
        # WP-2002 ordering)
        lam = set(table._wavelength_paths())
        table.set_vary([p for p in paths if p in lam], True)
        table.set_vary([p for p in paths if p not in lam], True)
        reach = table.column_reach()
        pmodes = phase_modes(self.structure, mode)
        for path in [p for p in table.free_paths
                     if p not in free_before
                     and mode_fixed_column(reach.get(p, [p]), pmodes)]:
            table.set_vary([path], False)
        fp = table.free_paths
        jac, resid, _, _, _ = self._probe_state(
            table, data, mode, self._two_theta_limits)
        free_idx = [i for i, p in enumerate(fp) if p in free_before]
        # a Pawley intensity block co-refines with anything (suggest's reading)
        free_idx += list(range(len(fp), jac.shape[1]))
        targets = [(i, p) for i, p in enumerate(fp) if p not in free_before]
        shifts = one_parameter_shifts(jac, resid, free_idx, targets)
        return {p: shifts.get(p) for p in paths}

    def profile_fraction(self, data: PatternData, phase: int | str, *,
                         axes: "list[str] | None" = None,
                         fwhm: "list[float] | None" = None) -> "FractionProfile":
        """Every weight fraction of ``phase`` the pattern admits along its width.

        The QPA esd is the curvature of χ² where the fit stopped, so it
        describes one basin.  A trace phase's scale trades against its width
        until its peaks are background, and that ridge can hold several basins
        at one χ²: issue #203 measured 1.41 ± 0.65 wt% on a pattern admitting
        0 %, ~1.5 % and 98.7 % within 0.011 pp of Rwp, with nothing flagged.
        This pins each of the phase's width terms (``axes``; by default every
        one of ``lor_strain``, ``lor_size``, ``gauss_strain``, ``gauss_size``
        free in the last fit) on a grid of FWHM, refits everything else from
        the previous point, and reads the fraction and the data's χ² at each.

        ``fwhm`` is the grid as the phase's own FWHM contribution in degrees 2θ
        at the middle of the fitted range; the default is 0 and then
        :data:`~rietx.schemas.fraction.FRACTION_PROFILE_N_FWHM` log-spaced
        values up to half the fitted span.  A point is admissible within
        Δχ² = 3.84 × χ²_red × f² of the lowest χ² found, f the fit's
        ``esd_inflation`` — the calibration every esd carries, so on one
        quadratic basin the range reproduces W ± 1.96 esd.  The answer
        (:class:`~rietx.schemas.fraction.FractionProfile`) carries the grid,
        the admissible range, and a ``QPA_FRACTION_RANGE`` info record
        stating it and how far its farthest fraction lies from the fit's, in
        the esd's 95 % half-widths.

        Opt-in and read-only: it costs one refit per grid point per axis (12
        each by default), all on a branch with ``telemetry=False``, so the
        working state and ``result_`` are untouched and the history's HEAD is
        put back where it stood.  Rietveld mode only, and
        a fit must have run.  Why the axis is the width and not the scale is
        :mod:`rietx.strategy.fraction_profile`'s docstring.
        """
        require_two_theta(data, "Refinement.profile_fraction()",
                          instrument=self.instrument)
        from .strategy.fraction_profile import profile_fraction

        return profile_fraction(self, data, phase, axes=axes, fwhm=fwhm)

    def profile_interval(self, data: PatternData, path: str, *,
                         level: float = PARAMETER_INTERVAL_LEVEL,
                         max_refits: int = PARAMETER_INTERVAL_MAX_REFITS
                         ) -> "ParameterInterval":
        """The profile-likelihood interval for one parameter of the last fit.

        ``path`` is that parameter's dot-path.

        An esd read as an interval is symmetric, and on a bound it is not an
        interval at all: an estimate there has no symmetric sampling
        distribution (Self & Liang, 1987).  A row the fit left on its bound
        keeps its value and its marginal esd and reads
        ``RefinedParameter.at_bound`` (``FLOOR_HIT`` on a floor of 0), and
        this is the number to quote for it.  It pins ``path`` at a value,
        refits everything the last fit freed, and reads the data's χ² there;
        the ends are where that χ² has risen by a threshold (Venzon &
        Moolgavkar, 1988).

        A row on its bound gets a **one-sided** interval: the bound is one
        end, and the other is at Δχ² = 2.71 × χ²_red × f² at 95 %.  A row
        ``CONSTRAINT_ACTIVE``'s rows hold is on no bound of its own, and is
        two-sided.  Any other
        row gets a two-sided one at Δχ² = 3.84 × χ²_red × f², f the fit's
        ``esd_inflation``, so on a quadratic profile its ends are the value ±
        1.96 esd.  ``level`` sets both quantiles.  Each side steps outward by
        1, 2, 4, … esd to bracket its end and solves it to a thousandth of an
        esd, refitting each pinned value until its χ² stops falling; a side
        that reaches the parameter's own limit first reports the limit as its
        end.  ``max_refits`` caps each side, and a side that runs
        out says so rather than guessing.  The answer
        (:class:`~rietx.schemas.interval.ParameterInterval`) carries every
        refit, and ``fit_is_minimum`` is ``False`` when one found χ² below the
        fit's.

        A moment angle the fit's covariance left out at a direction the
        symmetry fixes (``MOMENT_ANGLE_STATIONARY``, WP-1929) has no esd and
        still has an interval, which the fit leaves to this call (WP-2354).  It is
        two-sided, and it steps from the angle's half-width in
        ``StageResult.moment_angle_tests``: the distance either side at which
        χ², everything else held, rises by χ²_red·f².
        The modulus beside such an angle needs no call: ``fit`` and
        ``run_stage`` compute its interval at the default level, on a copy of
        the models, and store it on the row (``RefinedParameter.interval``).

        Opt-in and read-only: 6-30 refits a side as measured, all on a branch
        with ``telemetry=False``, so the working
        state and ``result_`` are untouched and the history's HEAD is put back
        where it stood.  A fit must have run, and ``path`` must have been free
        in it; a tied, locked or fixed path is refused with the reason.  Why
        the bound changes the threshold is
        :mod:`rietx.strategy.parameter_interval`'s docstring (WP-1929).
        """
        from .strategy.parameter_interval import profile_interval

        return profile_interval(self, data, path, level=level,
                                max_refits=max_refits)

    @classmethod
    def from_node(cls, tree: RefinementTree, node_id: str, *,
                  backend: str = "numpy", solver: str = DEFAULT_SOLVER) -> "Refinement":
        """Open a refinement positioned at an existing checkpoint.

        It moves the tree's ``head`` there, as :meth:`checkout` does.  To read a
        step without moving to it, take ``tree[node_id].state``.
        """
        node = tree[node_id]
        with _refined_state():
            ref = cls(node.state.structure, node.state.instrument,
                      backend=backend, solver=solver, history=tree)
        ref = ref.checkout(node_id)
        # refined state is not judged as a caller's statement, but the reach
        # below 1 Å is checked at the first fit with data that go there, as for
        # a new ``Refinement`` (a reopened project would fit unchecked)
        ref._magnetic_statement = _magnetic_statement([ref.structure])
        return ref

    def merge(self, other: str, *, prefer: str = "theirs",
              label: str = "") -> str:
        """Three-way merge of another branch into the current state.

        Parameter values are merged per dot-path against the two branches'
        **common ancestor** (git semantics): a path changed on only one side
        takes that side's value; a path changed on both takes ``prefer``
        ("ours" = current head, "theirs" = the merged branch).  The merged
        node records *both* parents — the reason ``HistoryNode.parents`` has
        always been a list.

        Only parameter values merge; the model *composition* (which phases,
        background type, free set, mode) comes from ``prefer``'s side whole —
        merging a phase-added branch into a phase-removed one path-by-path is
        not meaningful.  Returns the merge node's id.
        """
        self._before_write()
        check_choice("prefer", prefer, ("ours", "theirs"))
        tree = self._require_history()
        ours_id = self._head_id
        if ours_id is None:
            raise RuntimeError("nothing committed yet on this branch")
        theirs_id = tree.resolve(other)
        base = tree.common_ancestor(ours_id, theirs_id)
        if base is None:
            raise ValueError(f"{ours_id} and {theirs_id} share no ancestor")

        values_base = tree._values(tree[base])
        values_ours = tree._values(tree[ours_id])
        values_theirs = tree._values(tree[theirs_id])

        # composition from the preferred side
        if prefer == "theirs":
            self.checkout(theirs_id)
        merged = dict(values_ours if prefer == "ours" else values_theirs)
        for path in set(values_base) & set(values_ours) & set(values_theirs):
            b, o, t = values_base[path], values_ours[path], values_theirs[path]
            if o != b and t == b:
                merged[path] = o
            elif t != b and o == b:
                merged[path] = t
            # both changed → keep the preferred side (already in `merged`)

        table = ParameterTable(self.structure, self.instrument)
        self._declare_variables(table)
        for e in table.entries:
            if e.path in merged:
                e.value = merged[e.path]
        self._write_back(table)
        self._invalidate_fit()

        node = tree.add(
            parents=[ours_id, theirs_id],
            action=NodeAction(kind="merge",
                              name=label or f"merge {theirs_id} (prefer {prefer})"),
            state=self.snapshot(), label=label)
        self._head_id = node.id
        return node.id

    def cherry_pick(self, node_id: str, data: PatternData) -> RefinementResult:
        """Re-run another node's *stage action* on top of the current state.

        Takes the recorded action (stage name, turn-on globs, iteration
        budget, and the absent-phase threshold and correlation guard it ran
        at) — not the recorded parameter values — and executes it from
        here, exactly like ``git cherry-pick`` replays a commit's diff.  This
        is the enabling verb for reusing a refined strategy on a different
        branch (and, in v0.5, on a different sample via
        ``SequentialRefinement``).
        """
        require_matched_axis(data, "Refinement.cherry_pick()",
                             instrument=self.instrument)
        require_intensity_basis(data, "Refinement.cherry_pick()")
        require_counts(data, "Refinement.cherry_pick()",
                       two_theta_limits=self._two_theta_limits)
        tree = self._require_history()
        node = tree[node_id]
        if node.action.kind != "stage":
            raise ValueError(
                f"{node.id} records a {node.action.kind!r} action; only stage "
                "nodes can be cherry-picked")
        # the node's own numbers, an explicit 0 included: ``NodeAction``
        # carries the frozen 100 and 3 for a node written before the fields
        stage = Stage(node.action.name or "cherry-pick",
                      list(node.action.turn_on),
                      turn_off=list(node.action.turn_off),
                      max_iter=node.action.max_iter,
                      lebail_cycles=node.action.lebail_cycles,
                      lebail_tol=node.action.lebail_tol,
                      seed=node.action.seed, strain_seed=node.action.strain_seed,
                      restraint_weight_scale=node.action.restraint_weight_scale,
                      ftol=node.action.ftol,
                      window_slack_deg=node.action.window_slack_deg,
                      # the Lorentzian window tolerance the stage was handed,
                      # a Stage field, so a coarse stage compiles its windows
                      lorentz_window_tol=node.action.lorentz_window_tol,
                      tie_axial_ratios=node.action.tie_axial_ratios)
        # and the plan settings the stage ran under, which are run_stage's
        # keywords rather than the Stage's (WP-2002, B1): the 3σ and 0.98 for
        # a node written before the fields
        return self.run_stage(
            data, stage, correlation_guard=node.action.correlation_guard,
            phase_support_sigma=node.action.phase_support_sigma,
            # a declared stage's record says None and ran at the declared 2 %,
            # which run_stage's own None is again since WP-2222
            window_area_tol=recorded_window_tol(node.action.window_area_tol),
            # None for a node written before the field: its ftol alone
            shift_over_esd_tol=node.action.shift_over_esd_tol)

    # ------------------------------------------------------------------
    # fitting
    # ------------------------------------------------------------------
    def _prepare_table(self, *, restore: bool) -> ParameterTable:
        table = ParameterTable(self.structure, self.instrument)
        self._declare_variables(table)
        table.set_vary(["*"], False)
        # before the free set, not after: a tied entry never matches set_vary,
        # so restoring first would report every tied path as one it declined
        self._apply_ties(table)
        self._apply_pins(table)
        # A row the caller set to refine is free in every fit (WP-2341,
        # clause 3), so a stage continuing from the working state finds it
        # free whether or not a verb ran first.  ``set_vary`` declines a tied,
        # locked or held one, which outranks the setting (clause 7).
        wanted = table.paths_with_setting(True) if restore else []
        if restore and self._free_paths:
            # a held path is declined, whoever holds it (``held_by``: the
            # caller, or the floating-origin fix, WP-1912), so it is not a
            # vanished parameter; the register is asked too, for a held path
            # the model no longer has.  One call for the whole set (WP-2355):
            # a call per path rebuilt the table once per free path, and one
            # call frees in entry order, so the cell is free before λ is asked.
            # The rows set True join that call: freed in a second call, a cell
            # set True beside a λ the last stage left free freed both.
            asked = [p for p in self._free_paths
                     if p not in self._ties and table.held_by(p) is None]
            both = [*asked, *wanted]
            hits = set(table.set_vary(both, True)) if both else set()
            wanted = []
            missing = [p for p in asked if p not in hits]
            # set_vary reports no hits for two different things, and dropping
            # either silently would lose refinement state without a trace.  A
            # path the model no longer has (a phase was removed) has vanished.
            # A path it still has was *declined*: tied or locked by a later
            # edit, or λ beside a free cell (``ParameterTable._cell_is_free``).
            # Calling the second kind vanished told a caller that λ did not
            # exist (WP-2357), so each is said as what it is.
            known = {e.path for e in table.entries}
            vanished = [p for p in missing if p not in known]
            declined = [p for p in missing if p in known]
            if vanished:
                warnings.warn(
                    f"{len(vanished)} restored parameter path(s) no longer exist "
                    f"and were dropped: {vanished[:5]}"
                    f"{'…' if len(vanished) > 5 else ''}",
                    UserWarning, stacklevel=3)
            if declined:
                why = {r.path: r.held_because
                       for r in self._table_rows(table, self._mode, {})}
                said = "; ".join(f"{p} ({why.get(p) or 'declined by the table'})"
                                 for p in declined[:5])
                warnings.warn(
                    f"{len(declined)} restored parameter path(s) are in this "
                    f"model but cannot be freed in it, and stay fixed: {said}"
                    f"{'…' if len(declined) > 5 else ''}",
                    UserWarning, stacklevel=3)
        if wanted:
            table.set_vary(wanted, True)
        return table

    def _record_free_paths(self, table: ParameterTable) -> None:
        """Carry the **declared** free set forward — the current hold included.

        A hold (WP-1301) is one stage's answer to what the data can see, not a
        change to what the caller asked to refine, so it must not survive into
        the state a checkout or a later ``run_stage`` restores: that would turn
        one stage's measurement into a permanently fixed parameter, and the
        phase would then stay unrefined in the very pattern where it appears.

        Entry order, as the table lists them.  The restore in
        :meth:`_prepare_table` frees the whole list in one ``set_vary`` call
        (WP-2355), which tests rows in entry order whatever order the list is
        in, so the cell is freed before λ is tested
        (``ParameterTable._cell_is_free``).
        """
        held = set(self._held)
        self._free_paths = [e.path for e in table.entries
                            if e.vary or e.path in held]

    @contextmanager
    def _abandon_on_cancel(self, cancel, stage_name: str, completed: list, stream):
        """Make "the in-flight stage is abandoned" literally true.

        A stage writes to ``self.structure``/``self.instrument`` *before*
        solving — the between-stage recompile needs the freed values in the
        models, and a seeding stage (extinction's floor lift, the Stephens
        isotropic ray) changes them.  Without restoring, a cancelled stage would
        leave that seed behind: half a stage, and exactly the kind of state
        nobody would think to look for.  A tie the stage made goes with it
        (``Stage.tie_axial_ratios``).  The parameter table and the history
        node need no undoing — the table is local to the run and is committed
        only after a solve returns, so cancelling simply means neither happens.

        A stage that **raises** takes back its axial tie too, token or not.
        The tie has no node yet, and left standing it would refuse the
        caller's own H/L and go unrecorded by the stage that next used it.

        The copies are taken only when a token is present. That used to mean an
        ordinary fit paid nothing, and since WP-1405 it means a fit that
        declined telemetry pays nothing: a recorded run gets a token whether or
        not the caller passed one, because that is what the watcher's stop
        button acts on. Measured before it was spent — two copies a stage is
        132 µs at 2 atoms and 19.3 ms at 1024, which is 1.002-1.004× on the
        three-stage synthetic fit and a 0.19 s bound over ten stages at 1024
        atoms, against a fit whose evaluations alone run to minutes.
        """
        ties, applied = dict(self._ties), set(self._applied_ties)
        axial_hl = self.instrument.geometry.axial_hl.value

        def take_back_tie() -> None:
            if AXIAL_PATHS[1] in self._ties and AXIAL_PATHS[1] not in ties:
                self._ties, self._applied_ties = ties, applied
                # the value the tie wrote would read as a declared slit height
                self.instrument.geometry.axial_hl.value = axial_hl

        if cancel is None:
            try:
                yield
            except BaseException:
                take_back_tie()
                raise
            return
        saved = (self.structure.model_copy(deep=True),
                 self.instrument.model_copy(deep=True), list(self._held),
                 self._fitted_y)
        try:
            yield
        except RefinementCancelled as exc:
            (self.structure, self.instrument, self._held,
             self._fitted_y) = saved
            self._ties, self._applied_ties = ties, applied
            exc.stage = exc.stage or stage_name
            exc.completed_stages = list(completed)
            exc.node_id = self._head_id
            if stream is not None:
                # the stage really did end, so it gets a stage_end — with no
                # costs, because an abandoned stage has no outcome to report
                stream.emit("stage_end", stage=exc.stage, status="cancelled")
            raise
        except BaseException:
            take_back_tie()
            raise

    def _run_stage(self, stage: Stage, data: PatternData, mode: Mode,
                   table: ParameterTable, model: CompiledModel | None,
                   two_theta_limits: tuple[float, float] | None,
                   correlation_guard: float, events=None, cancel=None,
                   stage_index: int = 1, n_stages: int = 1,
                   ftol: float | None = None,
                   shift_tol: float | None = None,
                   prior_significance: np.ndarray | None = None,
                   phase_support_sigma: float | None = PHASE_SUPPORT_SIGMA,
                   window_area_tol: float | None = None,
                   lorentz_window_tol: float | None = None,
                   refined_before: frozenset[str] = frozenset(),
                   later_stages: tuple[Stage, ...] = ()):
        """One stage (:meth:`_solve_stage`), solved once more on fresh
        windows when its frozen ones dropped more than its window tolerance
        at its answer (WP-2317 R7).

        A stage sizes its windows' movement slack from the position
        parameters it can move (``forward.WINDOW_MOVE_FWHM``), and nothing
        bounds how far a solve moves them, so this refit is the bound: the
        stage is compiled again at its answer and solved from there, once,
        never a third time.  A stage sizes its slack only where every path it
        frees is free again in one of ``later_stages`` (``staged.refit_later``).
        A stage with a final answer for any path keeps the uniform
        ``forward.WINDOW_MIN_DEG``.  That covers the last of ``n_stages``, a
        stage run on its own, and a stage a later ``turn_off`` leaves final: its windows' tail room is in the esds and
        statistics the result reports, which on a plan with no closing stage
        doubled a series' cell esds at 3 FWHM (WP-2317, the series guide).  ``StageResult.window_refit_loss`` records the
        loss that triggered it, and the record is one stage: the second
        solve's answer, the first one's starting cost, and both solves'
        iterations.

        An answer that fits no better than the start is not solved from
        (:func:`_improved_on_fresh_windows`).  Where a Rietveld fit's first
        solve ran on sized windows, the stage goes back to its start and solves once on the
        uniform slack instead: a misplaced cell is found by peaks that widen
        until they overlap the real ones, and windows sized for a small move
        cut that walk off (WP-2317, 2026-12-22).  A Le Bail or Pawley fit
        does not start over: neither gained a cell by it, and Le Bail finds
        fewer on wider windows.  The history node then reads
        ``movement_slack`` False, the windows its answer was solved on, and
        the record's starting cost is the second solve's.

        A stage declaring its own ``window_slack_deg`` keeps the
        caller's windows and is not refitted, and neither is a stage stopped
        on a non-finite model, which ended where it started.

        A Pawley stage whose answer is final is solved once more the same way
        when its first solve moved a column into another overlap group or
        across the data's edge (``_pawley_relayout``, WP-2317).  Its
        equal-split restraint was grouped by the peaks where it compiled, and
        a stage that reshapes the widths ended under groups for peaks it no
        longer draws: on the user's 41° fit the Stephens stage stopped there
        while a regrouped solve went on to 0.92 of its Rwp (the tree of
        2026-12-02).  On the tree of 2026-12-10, whose overlap rows are off
        by default (WP-2062), the re-solve moved its Rwp by 0.9997× (WP-2317's
        handover of that date).  A declared
        ``window_slack_deg`` does not exempt it, the slack being about windows.
        ``StageResult.pawley_regrouped`` records the count.
        """
        kw = dict(correlation_guard=correlation_guard, events=events,
                  cancel=cancel, stage_index=stage_index, n_stages=n_stages,
                  ftol=ftol, shift_tol=shift_tol,
                  phase_support_sigma=phase_support_sigma,
                  window_area_tol=window_area_tol,
                  lorentz_window_tol=lorentz_window_tol,
                  later_stages=later_stages)
        # where the stage found the model, for the test below and the restart
        found, found_frames = table.decode(table.x0()), table.moment_frames()
        found_anchors = table.body_anchors()
        found_model, found_held = model, self._held
        found_reflections = self._pending_reflections
        model, outcome, guard, freed, hold = self._solve_stage(
            stage, data, mode, table, model, two_theta_limits,
            prior_significance=prior_significance,
            refined_before=refined_before, **kw)
        first_loss = hold.window_loss
        outgrown = (stage.window_slack_deg is None and outcome.non_finite is None
                    and first_loss is not None
                    and first_loss > recorded_window_tol(window_area_tol))
        stale_windows = outgrown and _improved_on_fresh_windows(
            model, found, table.decode(outcome.theta))
        # only where the uniform slack draws other windows: a stage asking for
        # sized ones gets the uniform slack where a peak equation moves the
        # peaks, or where broad peaks put every window at the cap, and
        # starting over there would repeat its solve
        restart = (outgrown and not stale_windows and mode == "rietveld"
                   and hold.movement_slack
                   and any(cp.slack_below_uniform for cp in model.phases))
        regrouped = (_pawley_relayout(model, hold.pawley_layout,
                                      table.decode(outcome.theta))
                     if outcome.non_finite is None else 0)
        if restart:
            first, first_hold = outcome, hold
            # the solve may have committed twice, past the one commit
            # ``restore_stage_start`` steps a body's anchor back over
            table.seat_body_anchors(found_anchors)
            table.restore_stage_start(found, list(found), found_frames)
            table.set_vary(self._held, True)
            self._held, self._pending_reflections = found_held, found_reflections
            # no later stage named, so the windows take the uniform slack
            model, outcome, guard, freed, hold = self._solve_stage(
                stage, data, mode, table, found_model, two_theta_limits,
                prior_significance=prior_significance,
                refined_before=refined_before, **{**kw, "later_stages": ()})
            # the first walk was thrown away: its cost stays on the record,
            # and nothing it reset, held or settled does
            outcome = _summed_work(outcome, first)
            hold = dataclasses.replace(
                hold, window_refit_loss=first_loss,
                fixed=list(dict.fromkeys([*first_hold.fixed, *hold.fixed])),
                # the first solve's axial tie still stands on the table, so
                # the second found it made and records none
                tied={**first_hold.tied, **hold.tied},
                lebail_run=first_hold.lebail_run + hold.lebail_run,
                origins=[*first_hold.origins, *hold.origins])
        elif stale_windows or regrouped:
            first, first_hold = outcome, hold
            # the stage again, from its answer: no seed (a row the solve put
            # back on its floor is where the data put it, WP-1938) and no
            # aperture lift (every path it left free is refined, WP-1955)
            again = dataclasses.replace(stage, seed=None, strain_seed=None)
            model, outcome, guard, freed, hold = self._solve_stage(
                again, data, mode, table, model, two_theta_limits,
                prior_significance=first_hold.significance,
                refined_before=frozenset(refined_before | set(table.free_paths)),
                **kw)

            # A path the second solve can move again is a measurement of this
            # answer, as a later stage's is (``_build_result``'s CELL_RUNAWAY
            # rule): the first solve's reset or collapse of it leaves the
            # record, which keeps ``cell_reset`` and ``collapsed`` disjoint
            # from ``freed`` and keeps CELL_RUNAWAY from withholding its esd
            moving_now = set(table.moving_paths)

            def joined(a, b, key=lambda x: x):
                kept = [x for x in a if key(x) not in moving_now]
                return kept + [x for x in b if x not in kept]

            outcome = dataclasses.replace(_summed_work(outcome, first),
                                          cost_initial=first.cost_initial)
            settled = [x for x in (first_hold.lebail_settled, hold.lebail_settled)
                       if x is not None]
            hold = dataclasses.replace(
                hold, window_refit_loss=first_loss if stale_windows else None,
                pawley_regrouped=regrouped or None,
                # what the stage did before the refit stays on its record:
                # its seeds, what it put back, the Le Bail cycles it ran
                seeded=first_hold.seeded,
                tied={**first_hold.tied, **hold.tied},
                strain_start_moved={**hold.strain_start_moved,
                                    **first_hold.strain_start_moved},
                # the second solve's own fix finds these already fixed, so
                # it names none of them (``fixed`` counts what left the free set)
                fixed=list(dict.fromkeys([*first_hold.fixed, *hold.fixed])),
                cell_runaway=joined(first_hold.cell_runaway, hold.cell_runaway,
                                    key=lambda c: c[0]),
                cell_reset=joined(first_hold.cell_reset, hold.cell_reset),
                collapsed=joined(first_hold.collapsed, hold.collapsed),
                cell_runaway_unresolved=_merge_unresolved(
                    [(d, e) for d, e in first_hold.cell_runaway_unresolved
                     if d not in moving_now],
                    hold.cell_runaway_unresolved),
                lebail_run=first_hold.lebail_run + hold.lebail_run,
                lebail_settled=all(settled) if settled else None,
                # every solve's origin rows, the refit's after the first's
                # (``_StageHold.origins``, WP-2029)
                origins=[*first_hold.origins, *hold.origins])
        if events is not None:
            # additive on the existing kind (history/events.py's rule)
            events.emit("stage_end", stage=stage.name, status=outcome.status,
                        n_iterations=outcome.n_iterations,
                        termination=outcome.termination,
                        cost_initial=outcome.cost_initial,
                        cost_final=outcome.cost_final, rwp=hold.rwp,
                        held=list(hold.held), released=list(hold.released),
                        window_loss=hold.window_loss,
                        window_refit_loss=hold.window_refit_loss,
                        pawley_regrouped=hold.pawley_regrouped)
        return model, outcome, guard, freed, hold

    def _tie_axial_ratios(self, stage: Stage, table: ParameterTable) -> dict[str, str]:
        """Tie H/L to S/L where ``stage`` asks and the pair allows it (WP-2012).

        ``Stage.tie_axial_ratios``'s one act in a single fit.  The tie goes on the
        stage's table and into :attr:`_ties`, so every later table build
        re-applies it, a checkout restores it and :meth:`untie` releases it.
        Returns ``{tied path: the path it follows}``, empty where the stage
        does not ask, where the caller's word on either ratio stands
        (:func:`~rietx.model.forward.axial_tie_fits`) and where the tie already
        does.
        """
        if not stage.tie_axial_ratios or not axial_tie_fits(
                table, carried_hl=self._carried_axial_hl):
            return {}
        sl, hl = AXIAL_PATHS
        table.set_tie(hl, AffineTie(terms=((sl, 1.0),), const=0.0))
        table.refresh_ties()
        self._ties[hl] = TieSpec(terms=[(sl, 1.0)], user=True)
        self._applied_ties.add(hl)
        return {hl: sl}

    def _solve_stage(self, stage: Stage, data: PatternData, mode: Mode,
                     table: ParameterTable, model: CompiledModel | None,
                     two_theta_limits: tuple[float, float] | None,
                     correlation_guard: float, events=None, cancel=None,
                     stage_index: int = 1, n_stages: int = 1,
                     ftol: float | None = None,
                     shift_tol: float | None = None,
                     prior_significance: np.ndarray | None = None,
                     phase_support_sigma: float | None = PHASE_SUPPORT_SIGMA,
                     window_area_tol: float | None = None,
                     lorentz_window_tol: float | None = None,
                     refined_before: frozenset[str] = frozenset(),
                     later_stages: tuple[Stage, ...] = ()):
        """One solve of a stage: free params, recompile, solve, commit, guard.

        The recompile is what keeps the residual smooth *within* the stage —
        the hkl list, symmetry-op subsets, FCJ node counts and windows are
        frozen here and never move until the next stage.

        ``prior_significance`` is the previous stage's answer significance in
        a plan (WP-1523), which the support hold reads beside the screen
        (:func:`_hold_unsupported_phases`).  ``None`` for a plan's first stage,
        outside Rietveld mode (``_StageHold.significance`` is), and for
        :meth:`run_stage`, which has no previous stage of its own: a
        reading kept across verbs would outlive a ``set_values`` or a
        checkout that moved the values it was taken at.

        ``phase_support_sigma`` is the plan's (WP-2002 B1), or
        :meth:`run_stage`'s own keyword: the threshold of the support hold, its
        release, its collapse and the default cell window.  ``None`` switches all four off, and the answer's
        significance is then read against the default for
        ``PHASE_UNCONSTRAINED`` alone.

        ``refined_before`` is every path an earlier stage of this fit left
        free (WP-1955): the aperture lift below skips those, since a ratio an
        earlier stage walked back to zero is where the data put it.  A row the
        caller freed by hand before the call is *not* in it, so
        :meth:`run_stage`, which passes none, lifts it.
        """
        # the threshold the answer's significance is read against: the hold's
        # own, or the default where there is no hold and only the report reads
        report_sigma = _reported_support_sigma(phase_support_sigma)
        freed = table.set_vary(stage.turn_on, True)
        # What the glob matched and the hold refused (WP-1435).  Read off the
        # table rather than re-globbing the register, so it names the paths
        # that are held *on this model* and cannot disagree with what
        # ``set_vary`` just did.  A stage that frees nothing held records an
        # empty list, which is every stage of every fit that declares no hold.
        # A path the same stage fixes is left out (WP-2208): the stage did not
        # want it free, so the hold refused nothing it asked for.
        blocked_by_hold = sorted(
            e.path for e in table.entries
            if e.held and e.tie is None and not e.locked
            and any(fnmatch.fnmatchcase(e.path, g) for g in stage.turn_on)
            and not any(fnmatch.fnmatchcase(e.path, g) for g in stage.turn_off))
        # What the stage asked for by name and the model does not have
        # (WP-1414).  A literal, or a pattern under a retired spelling: any
        # other pattern matching nothing is how the shipped plans reach
        # components a model may not declare, so it stays silent, while a
        # literal names one parameter and missing it is a typo or a rename,
        # and a retired name is a rename the plan missed.  Recorded, never
        # raised — one plan runs a whole series, and a path one pattern's
        # model lacks must not end the chain.
        # A fix's literal is read the same way (WP-2208): a mistyped path in
        # either list is the same mistake.
        unknown_paths = table.unknown_paths([*stage.turn_on, *stage.turn_off])
        # what the previous stage's answer held, which the support hold reads
        # as tried and flat (WP-2049, ``_unsupported_phase_paths``)
        tried = list(self._held)
        if self._held:
            # lift the previous stage's hold before this one decides its own:
            # a phase invisible then may be plain now, and a cumulative plan
            # need not name its cell again for it to keep refining
            table.set_vary(self._held, True)
            self._held = []
        # The stage's fixes, after its frees and after the lift above, so a
        # lifted support hold cannot free again what the stage fixes (WP-2208).
        # ``freed`` then describes the set this stage leaves free, and
        # ``fixed`` names only what the fix took out of the free set: a row
        # already fixed, or held, matches ``set_vary`` but was not fixed here.
        fixed: list[str] = []
        kept_by_setting: list[str] = []
        if stage.turn_off:
            was_free = set(table.free_paths)
            fixed = [p for p in table.set_vary(stage.turn_off, False)
                     if p in was_free]
            # A row the caller set to refine stays free (WP-2341, clause 4):
            # the plan's fix loses to the setting, as its free loses to a
            # fixed one, and the stage records it.
            kept_by_setting = [p for p in fixed if table.setting(p) is True]
            if kept_by_setting:
                table.set_vary(kept_by_setting, True)
                kept = set(kept_by_setting)
                fixed = [p for p in fixed if p not in kept]
        if fixed:
            gone = set(fixed)
            freed = [p for p in freed if p not in gone]
        pmodes = phase_modes(self.structure, mode)
        fixed_by_mode: list[str] = []
        if _force_fixes(pmodes):
            # never refine what ``mode_fixed_path`` force-fixes against the
            # intensity model (structure, the phase scale, texture, a magnetic
            # width); drop them from the reported freed list too — it must
            # describe the set actually left free.  By what the column *moves*
            # since WP-1342, so a tie cannot carry one past the drop.  Before
            # the seeds, never after: a seed writes the value whether or not
            # the path then refines, so a force-fixed path seeded first came
            # back holding the seed (the magnetic_width preset's 0.05° under
            # Le Bail, drawn split by the next Rietveld fit).
            reach = table.column_reach()
            # its own name: ``fixed`` is the turn_off record ``StageResult``
            # carries, and a force-fix is not part of it
            # and a row set to refine that is free without this stage's glob
            # (``run_stage`` frees one from the working state), which the
            # mode outranks as it outranks a glob (WP-2341, clause 9)
            asked = set(freed)
            candidates = [*freed, *(p for p in table.free_paths
                                    if p not in asked and table.setting(p) is True)]
            forced = {p for p in candidates
                      if mode_fixed_column(reach.get(p, [p]), pmodes)}
            if forced:
                table.set_vary(sorted(forced), False)
                freed[:] = [p for p in freed if p not in forced]
                fixed_by_mode = sorted(p for p in forced
                                       if table.setting(p) is True)
        # a body's turn free in two directions of three has no exact re-chart
        # at the commit, so it is refused here, where the stage's globs, the
        # caller's holds and ties and the mode's force-fix have all settled
        # the free set and before anything is written (WP-1805, answer (c))
        table.refuse_partial_turns()
        # and a free Z-matrix internal the construction cannot carry (WP-1814)
        table.refuse_free_internals()
        # the axial pair as one number, where the stage asks and no slit height
        # is declared: before the lift below, so H/L follows S/L off zero
        tied = self._tie_axial_ratios(stage, table)
        freed = [p for p in freed if p not in tied]
        # the free set is settled, so whether a later stage refits every path
        # of it is too: only then may the windows' slack be sized from the
        # stage's moves (WP-2317 R7).  A bank's windows are sized in flight
        # time and take none, so its stage records False, as _compile_for
        # compiles it
        movement_slack = (bool(later_stages)
                          and data.axis != "tof"
                          and self.instrument.source.kind != "neutron_tof"
                          and all(refit_later(p, later_stages)
                                  for p in table.free_paths))
        # an FCJ aperture this stage frees on zero starts off it, since its
        # column there is nearly zero; before the plan's own seed, which then
        # finds it off its floor.  Not one an earlier stage of this fit
        # refined, so a closing stage that names it again leaves it where the
        # data put it, while a row freed by hand and then run is lifted
        # (WP-1955)
        lift = apertures_to_lift([p for p in freed if p not in refined_before])
        seeded: dict[str, float] = {}
        for path in lift:
            # the partner's live value, so S/L's lift is already in it
            start = axial_lift_start(
                path, table.decode(table.x0())[axial_partner(path)])
            seeded.update(dict.fromkeys(table.seed_floored([path], start), start))
        if stage.seed:
            # start a freed row sitting on its floor where the plan says:
            # roughness at b = 0 is the identity, and its stage starts b in
            # the band the data can see (WP-1938)
            seeded.update(dict.fromkeys(
                table.seed_floored(freed, stage.seed), stage.seed))
        strain_seeded: list[str] = []
        if stage.strain_seed:
            # the Stephens DOFs are unbounded below, so the seed above never
            # sees them; put an all-zero block on the isotropic ray
            strain_seeded = table.seed_stephens(freed, stage.strain_seed)
        # a seed moved these phases off the values the previous answer's
        # significance was read at, so the support hold drops that reading
        # for them (WP-1523)
        seeded_phases = (_phases_reached([*seeded, *strain_seeded],
                                         table.column_reach())
                         if seeded or strain_seeded else set())
        # ``StageResult.seeded``'s second writer (WP-2002, B14): each DOF of
        # the block at the value the seed wrote, read off the entry because
        # the isotropic ray gives every DOF its own coefficient
        seeded.update({p: table.entries[table._paths[p]].value
                       for p in strain_seeded})

        # regenerate reflection list/windows/FCJ nodes with current values
        # (between-stage refresh; frozen within the stage); the free-path
        # set lets the compiler allocate FCJ nodes for axial parameters
        # that are about to refine from zero
        # A caller's Stephens block that starts outside its cone moves onto
        # the isotropic ray before an LM stage solves, and the move is
        # recorded (WP-2018 C12, Q7b, ruled by the maintainer 2026-11-17): the
        # driver holds σ²(M) ≥ 0 only from a start inside, so an outside start
        # had it fit the block with no cone for the whole plan, silently.
        # Read on the compiled stage, with the drop's own test, since the
        # cone is the stage's reflection list; the stage then compiles again,
        # its windows sized from the block it will start at.
        strain_moved: dict[str, float] = {}
        while True:
            self._write_back(table)
            # the moment frames are frozen per stage like the rest, and from the
            # cell this stage starts at: a β the last stage moved leaves the table
            # reading the moment DOFs in the old frame and the compile building a
            # new one, two moments by one set of numbers (#598).  So the table
            # rebuilds its frames from the written-back cell, re-seeds the DOFs to
            # the same components, and hands the compile those frames.
            table.reframe_moments(self.structure)
            new_model = _compile_for(
                self.structure, self.instrument, data, mode=mode,
                limits=two_theta_limits,
                moving_paths=set(table.moving_paths),
                # eq (7)'s c_w for this stage: frozen onto the model here, with the
                # hkl list and the windows, because a schedule reweights the
                # restraints *between* stages and never inside one (WP-1074)
                restraint_weight_scale=stage.restraint_weight_scale,
                # the stage's declared window capture slack (WP-1112): the same
                # frozen-at-compile shape as c_w, and None for every plan that
                # does not state one
                window_slack=stage.window_slack_deg,
                # and the area its windows may drop: the closing stage's own, None
                # for every declared stage (WP-2002, the sixth round's Q1 and Q2),
                # which compiles at the declared 2 % by name
                window_area_tol=recorded_window_tol(window_area_tol),
                # the split this call decided at its start, so a stage that drove
                # a half-occupied atom onto a mirror keeps its multiplicity
                orbit_split=self._orbit_split,
                # the Lorentzian window tolerance the *plan* scheduled for this
                # stage (RefinementPlan.stage_lorentz_window_tols), passed in like
                # ftol because only the plan knows which stage is last; a bank's
                # alone, _compile_for dropping it on a 2θ pattern (issue #193)
                lorentz_window_tol=lorentz_window_tol,
                # the movement slack sized from what this stage frees (WP-2317 R7),
                # on a stage whose answer a later one refits (_run_stage); a bank's
                # windows have no such slack, _compile_for dropping it there
                movement_slack=movement_slack)
            table.push_moment_frames(new_model)
            outside = ([b.removesuffix(".microstrain")
                        for b in strain_cone_outside(new_model, table, table.x0())]
                       if self._solver == "lm" and not strain_moved else [])
            moved = (table.move_stephens_onto_ray(
                outside, stage.strain_seed or STRAIN_SEED_PPM) if outside else {})
            if not moved:
                break
            strain_moved.update(moved)
            # the block now starts where a seed would have put it: ``seeded``
            # carries the values written, and the support hold drops the
            # significance it read at the caller's start (WP-1523)
            seeded.update({p: table.entries[table._paths[p]].value for p in moved})
            seeded_phases |= _phases_reached(list(moved), table.column_reach())
        # a Pawley phase beside Rietveld ones carries and starts as a Pawley
        # fit's phases do (WP-2321)
        structure_free = any(cp.mode != "rietveld" for cp in new_model.phases)
        if model is not None and structure_free and model.mode == mode:
            _carry_lebail(model, new_model)
        elif structure_free and self._pending_reflections:
            # first stage after a checkout: re-seed the per-hkl intensities
            _restore_lebail(self._pending_reflections, new_model)
        self._pending_reflections = []
        model = new_model

        lebail_run: list[int] = []
        lebail_settled: bool | None = None
        check = None if cancel is None else _cancel_check(cancel, stage.name)
        if mode == "lebail":
            values = table.decode(table.x0())
            run, lebail_settled = model.lebail_update(
                values, n_cycles=stage.lebail_cycles, tol=stage.lebail_tol, check=check)
            lebail_run.append(run)
        elif model.pawley is not None:
            # A first stage starts every intensity at the compile's flat value
            # (``compile_model``); a later one carries the last solve's.  A Le
            # Bail seed before the first solve was removed (WP-2062, ruled
            # 2026-11-30): on every fixture it moved no answer and no iteration
            # count, under LM or TRF: in the preset plans that stage frees the
            # background alone, so it is one linear solve with the intensities.
            # the off-data ridge, and the equal-split rows where their weight is
            # above its default of 0, scaled to the current intensities
            # (constant within the coming least-squares run)
            model.build_pawley_restraint()
        # the grouping at the stage's start, read the way _run_stage reads it
        # at the answer (WP-2317): only a stage whose answer is final asks
        layout_start = (pawley_layout_at(model, table.decode(table.x0()))
                        if mode == "pawley" and not later_stages else None)

        # A phase the data cannot see is a flat direction, and holding it is
        # cheaper and truer than bounding it (WP-1301).  Decided *after* the
        # compile, so the frozen state — windows, FCJ node counts, off-state
        # gates — was sized with these parameters still in ``moving_paths``:
        # a superset claim, which is the safe direction and is what lets the
        # release below free them again inside the same stage.
        # ``freed`` is recomputed from this whenever the hold moves, so that
        # ``StageResult.freed`` and ``.held`` stay disjoint however the stage
        # ends: a path this stage freed and then held — at the start, or after
        # a mid-stage collapse — did not refine, and one it held and released
        # did.  Derived rather than patched, because a collapse and a release
        # can happen in the same stage.
        declared_freed = list(freed)
        # Three holds, and they answer different questions of the same stage:
        # a phase the data cannot see at all (WP-1301), a moment *direction*
        # the powder average cannot determine (WP-1327), and a phase's
        # displacement the fitted range cannot tell from its scale (WP-1534).
        # All are flat directions, all are taken after the compile at the
        # values the stage starts from, and all go into ``StageResult.held``
        # so the report can say which and why.  The phase hold also reads the
        # previous answer's significance where a plan hands one in (WP-1523).
        # A profile's refit takes no phase hold of its own (WP-2018 Q8): the
        # fit's is fixed by name in its free set, and re-decided at a pinned
        # value it froze a cell the fit refined (``_fit_holds_only``).  Every
        # phase then counts as seen, as the fit read the ones it left free.
        held, held_reach, unseen = (
            ([], {}, set()) if self._fit_holds_only
            else _hold_unsupported_phases(
                model, table, prior_significance, seeded_phases,
                sigma=phase_support_sigma, tried=tried))
        # kept apart, because the release below judges each hold by its own
        # question: a moment DOF the *phase* hold took (every free structural
        # path of an invisible phase, ``moment.dof0`` included) stays with the
        # phase, and only what this probe itself held is asked again as a
        # direction (review of #433, finding 2)
        moment_hold, flat_axes, moment_turned, moment_reach = _hold_flat_moments(
            model, table)
        # last, on what the other two left free: an invisible phase's B is
        # already the phase hold's.  Kept apart for the moment hold's reason,
        # and more strictly: the ridge rests on the frozen reflection list, so
        # it is never asked again at the answer — a phase that rises above the
        # noise still has one d-spacing, and ``_released_phases`` would release
        # it for being visible.  The one later question is the converse: a
        # phase the support hold released below, whose B was never probed.
        ridge_hold, ridge_reach, scale_b_held = _hold_scale_b_ridges(model, table)
        # and an instrument width whose specimen twin is free (WP-2002): a
        # fact about which columns are free, so it is never asked again
        twin_hold, twin_reach, width_twins_held = _hold_width_twins(table, unseen)
        held = held + moment_hold + ridge_hold + twin_hold
        held_reach.update(moment_reach)
        held_reach.update(ridge_reach)
        held_reach.update(twin_reach)
        if held:
            held_set = set(held)
            freed = [p for p in declared_freed if p not in held_set]
        self._held = list(held)

        if events is not None:
            events.emit("stage_start", stage=stage.name, turn_on=list(stage.turn_on),
                        freed=freed, n_free=len(table.free_paths),
                        free_paths=list(table.free_paths),
                        # open dict, so no EVENT_SCHEMA_VERSION bump: an
                        # existing kind gaining a field is additive by the rule
                        # in history/events.py
                        held=list(held),
                        # at stage start, where a watcher can see the typo
                        # before the stage it emptied has spent its budget
                        unknown_paths=list(unknown_paths),
                        n_points=model.n_points,
                        index=stage_index, n_stages=n_stages)
        # ftol is passed only when there is one to pass, so a stage with no
        # schedule keeps the solver default from one authority (the runner's
        # signature).  *Which* tolerance this is was decided by the caller:
        # RefinementPlan.stage_ftols for a plan, the stage's own for the
        # single-stage verb, which has no plan and therefore no notion of last.
        stage_ftol = {} if ftol is None else {"ftol": ftol}
        # and the shift test (WP-2317 R6), decided by the same caller
        if shift_tol is not None:
            stage_ftol["shift_tol"] = shift_tol
        # what the stage starts from, kept for the collapse case below, with
        # the moment frames its DOFs are numbers in: the answer can rebuild
        # them (``_reframe_at_answer``), and a restore puts back both
        start_values = table.decode(table.x0())
        start_frames = table.moment_frames()
        # and for a solve stopped on a non-finite model (WP-2048): the Pawley
        # intensities, which live outside the table
        pawley_start = model.pawley_x0() if model.pawley is not None else None
        # A "centroid" phase's origin restraint (WP-1912), built here and not
        # at the compile: its rows exist only where the *free* set can slide
        # the phase, and the holds above have just decided that set
        model.origin = compile_origin(model, table)
        solve_origins = [model.origin]
        outcome = run_least_squares(model, table, max_iter=stage.max_iter,
                                    events=events, stage=stage.name,
                                    backend=self._backend, solver=self._solver,
                                    cancel=cancel,
                                    phase_support_sigma=phase_support_sigma,
                                    background_esd=stage_index == n_stages,
                                    **stage_ftol)
        # the table commits a moment in its principal chart (#604), and the
        # outcome is restated in that chart so every later reader of its
        # theta, Jacobian and correlations describes the values committed
        signs = table.commit(outcome.theta)
        outcome = rechart_outcome(outcome, table.x0(), signs,
                                  table.free_paths)
        # A solve stopped on a non-finite model handed back its own start,
        # which is the stage's (WP-2048).  The stage ends there: nothing moved,
        # so the answer the collapse and the release would re-measure is the
        # start, and no second solve runs.
        stopped = outcome.non_finite is not None
        # A phase can stay comfortably significant (phase_support_sigma) the
        # whole time and its cell still walk to nonsense — a joint
        # degeneracy with another free phase's cell, invisible to the
        # per-phase test above (CELL_SAFETY_FRACTION's docstring).  Checked
        # on the outcome, never as a bound the solver saw.  The cell goes back
        # to where the stage found it here, before the answer is measured
        # below, and is held for the second solve with the collapse's paths
        # (WP-2002, B8).
        cell_runaway = reset_cell_runaway(table, start_values)
        # A caller's free ``vars.X`` can drive a cell the same way and is
        # invisible to the reset above by construction (review of #385
        # finding 1) — named here instead, never silently passed through.
        cell_runaway_unresolved = _vars_driven_cell_escapes(table, start_values)
        if cell_runaway:
            # ``table.commit`` above wrote ``outcome.theta`` into
            # ``Entry.value``, and the reset above wrote past it again
            # directly on the entries, so ``outcome.theta`` is re-derived:
            # ``table.x0()`` reads the free columns off the committed
            # entries, a re-encoding of the table rather than a second source
            # of truth.  The Jacobian was taken at the escaped cell, so it
            # goes too, and the measurement below builds one where the values
            # now are.  Only this outcome's starting cost and counts reach the
            # result: the reset always buys the second solve, whose outcome
            # replaces the rest.
            outcome = dataclasses.replace(outcome, theta=table.x0(), jac=None)

        # Support is a fact about the values, and a stage moves them.  So the
        # measurement is taken again at the answer, and it can have moved
        # either way: a held phase that has *appeared* (its scale stayed free
        # precisely so it could), or a phase that looked visible at stage start
        # and **collapsed** while solving.  The second is the case a start-of-
        # stage test cannot see, and the one the in-situ ramp actually hit: its
        # CaF₂ was seeded at scale 1e-4, so it began every pattern well above
        # the noise, and the flat direction opened up only as the solver drove
        # that scale to nothing.
        # the moment holds are asked of the answer separately: they are about a
        # direction rather than a phase, so ``_released_phases``'s prefix test
        # would release them for the wrong reason — a phase rising above the
        # noise says nothing about whether its moment direction became
        # determinable.  *Which* paths are moment holds is what
        # ``_hold_flat_moments`` returned, never a name match on ``held``: the
        # phase hold takes an invisible phase's moment DOFs too, and read by
        # name those went to the direction probe, which skips ``dof0`` and so
        # released the modulus of a phase the data still could not see.
        moment_set = set(moment_hold)
        apart = moment_set | set(ridge_hold) | set(twin_hold)
        moment_held = [p for p in held if p in moment_set]
        phase_held = [p for p in held if p not in apart]
        # one measurement, two questions — the release and the collapse are
        # complementary readings of the same significance vector (WP-1523):
        # a held phase measured with its held columns free, every other phase
        # off this solve's own covariance
        support = _answer_significance(model, table, outcome, phase_held,
                                       held_reach, self._backend,
                                       sigma=report_sigma)
        # the hold's reach travels with it: a held ``vars.X`` names no phase,
        # and asking the table now would get nothing back (WP-1342)
        released = (_released_phases(model, table, phase_held, support, held_reach,
                                     sigma=phase_support_sigma)
                    if phase_held else [])
        # A combination found by either question below is turned before the
        # re-solve, as at stage start (review of #624, item 1): a site held at
        # stage start as two flat *columns* (its modulus under the floor) can
        # come back from the answer as a flat combination — its polar angle
        # released, its azimuth still held — and a held azimuth that was never
        # turned leaves the polar angle on a meridian that need not pass near
        # the flat axis, which is #599's trap.
        # the questions below are about the moment's direction, and asked in
        # the answer's frame: a stage that moved a cell angle left the frame
        # it started with non-orthonormal, and its flat rotation would read
        # as visible (``_reframe_at_answer``).  A site reframed here is turned
        # onto its flat meridian again, in the new frame, before the solve
        # the reframe calls for.
        reframed = ([] if stopped
                    else _reframe_at_answer(model, table, moment_held))
        late_axes: dict[str, np.ndarray] = {}
        still_flat: set[str] = set()
        if moment_held and not stopped:
            still, still_axes = _flat_moment_scan(model, table, moment_held)
            still_flat = set(still)
            released = released + [p for p in moment_held if p not in still_flat]
            late_axes.update({b: a for b, a in still_axes.items()
                              if _site(b) not in moment_turned
                              or _site(b) in reframed})
        # the same question the hold asked, asked again of the answer: what is
        # free now and belongs to a phase the data cannot see, and what moment
        # direction went flat while the stage ran
        frames = table.moment_frames()
        for b, a in late_axes.items():
            flat_axes.setdefault(_site(b),
                                 _axis_in_crystal_axes(a, frames[_site(b)]))
        # Turned here, at the answer, wherever the azimuth stays held and the
        # site is not yet turned — after a release, and also where nothing was
        # released because the stage-start turn was refused (measured: a start
        # at 3e-8 μ_B reads roundoff on both sides of the floor test, the
        # rank probe still finds the axis, the turn is declined, and the
        # answer sat at ψ = 27.84° against 10.20° with nothing re-solved).
        # A turn here is a reason to solve again, as a release is.
        late_turned = _turn_onto_meridians(
            model, table, {b: a for b, a in late_axes.items()
                           if _azimuth_column(table, b) in still_flat})
        moment_turned.update(late_turned)
        # a stopped stage has no answer to scan, and an axis found at its
        # start would join the record as though the stage had found it
        flat_now, collapse_axes = (([], {}) if stopped
                                   else _flat_moment_scan(model, table))
        # and no collapse at a profile refit's answer, for the hold's reason
        collapsed_phase = ([] if self._fit_holds_only
                           else _unsupported_phase_paths(
                               model, table, support,
                               sigma=phase_support_sigma, at_answer=True))
        collapsed = collapsed_phase + flat_now
        # the support hold's columns once the release and the collapse have
        # acted: taken now, because a late scale-B hold below re-holds some of
        # the released columns for a different reason
        released_now = set(released)
        support_held = ([p for p in phase_held if p not in released_now]
                        + collapsed_phase)
        for b, a in collapse_axes.items():
            flat_axes.setdefault(_site(b),
                                 _axis_in_crystal_axes(a, frames[_site(b)]))
        # the cell reset's hold (WP-2002, B8) takes what the collapse left: a
        # path both reach is the collapse's, in ``held``, so the two records
        # stay disjoint and PHASE_UNCONSTRAINED still names the phase
        collapsed_set = set(collapsed)
        reset_hold = list(dict.fromkeys(p for p, _, _ in cell_runaway
                                        if p not in collapsed_set))
        # ``StageResult.cell_reset``: the held ones, and any the second solve
        # puts back below
        cell_reset = list(reset_hold)
        if stopped:
            released, collapsed, late_turned, reset_hold = [], [], [], []
            reframed = []
        if released or collapsed or late_turned or reset_hold or reframed:
            if collapsed:
                # Restore before holding.  A phase whose scale is not 3σ from
                # zero (``_answer_significance``) is one the data cannot tell
                # from absent, so where its cell and widths went is not a
                # measurement: under that null they are free to chase the noise
                # (WP-1523), and the values they reached are the chase.  The
                # restore can move χ², since a curve fitted to noise does lower
                # it, which is why the second solve below re-fits everything
                # else against the restored phase rather than assuming the
                # restore changed nothing.  Without it the stage would freeze
                # the walk it was trying to prevent (measured on the ramp:
                # cells at 20.3 Å and −6.5 Å).
                # A body's rotation restarts at zero either side of the
                # commit, which composed the turn into its anchor (WP-1805),
                # and the dependents follow (b←a on a cubic cell).  A moment
                # DOF goes back in the frame its start value was taken in,
                # and a frame rebuilt at the answer is rebuilt again at the
                # values restored (review of #1908, item 1).
                answer_values = table.decode(table.x0())
                if table.restore_stage_start(start_values, collapsed,
                                             start_frames):
                    table.push_moment_frames(model)
                # a collapsed combination is turned at the restored values,
                # then held — the stage-start order.  Its axis was found in
                # the answer's frame, and a restore that put the phase's cell
                # back rebuilt that frame at the start cell, so the axis is
                # carried across as a lattice direction (review of #1908,
                # round 3)
                moment_turned.update(_turn_onto_meridians(
                    model, table, _axes_across_frames(
                        {b: a for b, a in collapse_axes.items()
                         if _azimuth_column(table, b) in collapsed},
                        (frames, answer_values),
                        (table.moment_frames(), table.decode(table.x0())))))
                # read while they are still columns, as at stage start
                held_reach.update(_reach_beyond_self(table, collapsed))
                table.set_vary(collapsed, False)
                held = held + collapsed
            if reset_hold:
                # Already back where the stage found it (the reset above), and
                # held for the second solve, which re-fits everything else
                # without the walk.  The next stage lifts it with the other
                # holds (``self._held``), so the plan's cell refines again
                # from a value the data saw.
                reset_hold = table.set_vary(reset_hold, False)
                cell_reset = list(reset_hold)
            if released:
                released_set = set(released)
                table.set_vary(released, True)
                held = [p for p in held if p not in released_set]
                # A phase held unseen at stage start was never asked the
                # scale-B question — its displacement columns were not free —
                # so it is asked here, before the second solve frees them
                # along the ridge #204 walked.  Its B is still the value the
                # stage started from, having been held through the first solve.
                late = {int(m.group(1)) for p in released
                        for name in (p, *held_reach.get(p, ()))
                        if (m := _DISPLACEMENT_PATH.match(name))}
                if late:
                    late_hold, late_reach, late_sep = _hold_scale_b_ridges(
                        model, table, phases=late)
                    if late_hold:
                        held_reach.update(late_reach)
                        held = held + late_hold
                        scale_b_held.update(late_sep)
                        late_set = set(late_hold)
                        released = [p for p in released if p not in late_set]
            # the twin question asked again of the second solve's free set
            # (code review of WP-2002's 9th session): a phase that collapsed
            # pins nothing now, so a pair it pinned at stage start is flat
            if (phase_support_sigma is not None and support is not None
                    and not self._fit_holds_only):
                late_twin, late_twin_reach, late_twins = _hold_width_twins(
                    table, {ip for ip, z in enumerate(support)
                            if z < phase_support_sigma})
                held = held + late_twin
                held_reach.update(late_twin_reach)
                width_twins_held.update(late_twins)
            self._held = list(held) + reset_hold
            held_set = set(held)
            freed = [p for p in declared_freed
                     if p not in held_set and p not in reset_hold]
            # a released column is not held, so its reach is not this record's
            held_reach = {c: v for c, v in held_reach.items() if c in held_set}
            if events is not None:
                # The resumed half gets its own ``stage_start``, because an
                # ``eval``'s ``values`` are declared to align with
                # ``stage_start.free_paths`` and this solve has a different
                # free vector from the first.  Same stage, same index — a
                # reader aligns on the *most recent* one, which is what an
                # indexing run's revisable ladder already asks of it.
                events.emit("stage_start", stage=stage.name,
                            turn_on=list(stage.turn_on),
                            freed=list(released),
                            n_free=len(table.free_paths),
                            free_paths=list(table.free_paths),
                            held=list(held), released=list(released),
                            # the reader aligns on this, the most recent one,
                            # so it repeats what the first stage_start said
                            unknown_paths=list(unknown_paths),
                            n_points=model.n_points,
                            index=stage_index, n_stages=n_stages)
            # the origin restraint follows the free set, which the release or
            # the collapse has just changed: asked again, at the values this
            # solve starts from, and frozen for it (WP-1912)
            model.origin = compile_origin(model, table)
            solve_origins.append(model.origin)
            # Once — never a third solve, whichever way the measurement moved,
            # so the cost of a wrong hold is bounded at one solve's budget
            # (``_run_stage``'s window re-solve can pay it once more).
            second = run_least_squares(
                model, table, max_iter=stage.max_iter, events=events,
                stage=stage.name, backend=self._backend,
                solver=self._solver, cancel=cancel,
                phase_support_sigma=phase_support_sigma,
                background_esd=stage_index == n_stages, **stage_ftol)
            if second.non_finite is not None:
                # The second solve starts from the first one's answer with
                # what the reset and the collapse put back, and it is that
                # mixture the model could not evaluate (WP-2048).  So every
                # path goes back to where the stage found it, a moment turned
                # between the solves included, and the stage ends at its
                # start.  Nothing is committed first: the solve handed back
                # the values the table holds, and a commit would replace the
                # anchor a rigid body's restore reads.
                # The moment frames go back with the values, since the DOFs
                # are numbers in the start's frames and an answer's reframe
                # (``_reframe_at_answer``) replaced them (review of #1908).
                if table.restore_stage_start(start_values, list(start_values),
                                             start_frames):
                    table.push_moment_frames(model)
                if pawley_start is not None:
                    model.set_pawley_intensities(pawley_start)
                # the background esd was taken where the values no longer are
                second = dataclasses.replace(second, theta=table.x0(),
                                             cost_final=outcome.cost_initial,
                                             background_esd=None)
            else:
                signs = table.commit(second.theta)
                second = rechart_outcome(second, table.x0(), signs,
                                         table.free_paths)
            # Asked again, because a column this solve freed (a release) can
            # walk too.  There is no third solve, so the cell goes back and
            # stays a free column of this answer: holding it now would leave
            # the covariance a column wider than θ.  Its esd is withheld
            # through ``CELL_RUNAWAY``.
            second_runaway = [CellReset(*c, escaped=c.escaped, held=False)
                              for c in reset_cell_runaway(table, start_values)]
            if second_runaway:
                # A frame the answer rebuilt was built at the escaped cell,
                # so it is rebuilt at the cell put back, the same moment, and
                # the modulus DOF is |m| at the cell the stage hands on
                # (review of #1908).  A stage that rebuilt none has its
                # start frames, already the restored cell's.
                if reframed and table.reframe_moments_at_values():
                    table.push_moment_frames(model)
                cell_runaway = cell_runaway + second_runaway
                put_back = [p for p, _, _ in second_runaway]
                cell_reset = cell_reset + put_back
                freed = [p for p in freed if p not in put_back]
                # same re-derivation as the first reset above, on ``second``
                # rather than ``outcome`` — the merge just below carries
                # ``second``'s ``theta`` field forward untouched otherwise.
                # and the background esd, taken at the escaped cell, is absent
                second = dataclasses.replace(second, theta=table.x0(),
                                             background_esd=None)
            # same measurement as the first solve, re-taken on the values the
            # collapse-restore's own second solve landed on -- merged by
            # driver rather than concatenated, so a driver still escaping
            # after both solves is named once, not twice
            cell_runaway_unresolved = _merge_unresolved(
                cell_runaway_unresolved,
                _vars_driven_cell_escapes(table, start_values))
            # the record is one stage: the second solve's answer, the first
            # solve's starting cost, and the iterations of both — the whole
            # point being that the hold cost something and it must be visible
            # where the budget is read
            outcome = dataclasses.replace(
                second, cost_initial=outcome.cost_initial,
                n_iterations=outcome.n_iterations + second.n_iterations,
                n_constraint_truncations=(outcome.n_constraint_truncations
                                          + second.n_constraint_truncations),
                # counts of the whole search, as joint.py's merge sums them
                n_degenerate_cell_probes=(outcome.n_degenerate_cell_probes
                                          + second.n_degenerate_cell_probes),
                n_lapack_fallbacks=outcome.n_lapack_fallbacks + second.n_lapack_fallbacks,
                truncated_by={k: (outcome.truncated_by.get(k, 0)
                                  + second.truncated_by.get(k, 0))
                              for k in {**outcome.truncated_by,
                                        **second.truncated_by}})
            # the significance the result will quote.  A phase the support
            # hold still holds keeps the reading its hold was decided on, so
            # the hold and PHASE_UNCONSTRAINED cannot disagree; every other
            # phase is read again off the second solve's own covariance
            decided = support
            # a cell the second solve's reset put back moved the values off
            # the point ``outcome.jac`` was taken at, so the measurement builds
            # its own there, the first reset's rule; the guards below keep the
            # solve's Jacobian
            measured = (dataclasses.replace(outcome, jac=None) if second_runaway
                        else outcome)
            support = _answer_significance(model, table, measured, [],
                                           held_reach, self._backend,
                                           sigma=report_sigma)
            for ip in _phases_reached(support_held, held_reach):
                support[ip] = decided[ip]

        if mode == "lebail" and outcome.non_finite is None:
            # a stopped stage changed nothing, its intensities included (WP-2048)
            # the solve fitted against the first partition, so a settled second
            # one does not undo a cut in it
            run, settled = model.lebail_update(
                table.decode(outcome.theta), n_cycles=stage.lebail_cycles,
                tol=stage.lebail_tol, check=check)
            lebail_run.append(run)
            lebail_settled = settled if lebail_settled is None else lebail_settled and settled

        guard = check_guards(table, outcome, correlation_guard, model=model,
                             scan_exchangeability=stage_index == n_stages)
        # what the frozen windows drop at the answer, against windows sized
        # there (WP-2047): after the collapse and the Le Bail update, so it
        # reads the answer the stage hands on.  The frozen Bragg curve is
        # computed once, for the loss and the stage's Rwp below (WP-2354, C2)
        answer = table.decode(outcome.theta)
        if _refined_y(answer, start_values, table):
            self._fitted_y = answer[INSTRUMENT_Y]
        y_bragg = model.bragg_component(answer)
        loss = window_loss(model, answer, frozen=y_bragg)
        # a real number, not the raw least-squares cost, measured on the
        # stage's own frozen model at its answer: ``StageResult.rwp`` and the
        # ``stage_end`` event's ``rwp`` are this one number (WP-1334).  One
        # forward evaluation, not a fit, whose curves the history node's
        # metrics read too (``_StageHold.curves``, WP-2354 C2).  Paid on every
        # stage since the field, where
        # it was paid only when a caller asked for events: a recorded fit
        # always did, so the new charge falls on ``telemetry=False`` trials.
        # A declared peak is in the model the stage fitted, and
        # leaving it out made every stage Rwp that of a model with the peaks
        # deleted (#441); evaluate_with_background keeps evaluate()'s sum.
        y_stage, y_bkg = model.evaluate_with_background(answer, bragg=y_bragg)
        stage_rwp = compute_statistics(
            model.y_obs, y_stage, model.sigma,
            n_free=count_free_parameters(model, table),
            y_background=y_bkg).rwp
        final_held = set(held)
        # the azimuth's column, which a caller's variable may be (WP-1342)
        kept_axes = {b: a for b, a in flat_axes.items()
                     if _azimuth_column(table, f"{b}.moment") in final_held}
        return model, outcome, guard, freed, _StageHold(
            held=list(held), released=list(released),
            moment_flat_axes=kept_axes,
            moment_turned=[b for b in kept_axes if b in moment_turned],
            reach={c: list(v) for c, v in held_reach.items()},
            scale_b_held=dict(scale_b_held),
            width_twins_held=width_twins_held,
            blocked_by_hold=blocked_by_hold, unknown_paths=unknown_paths,
            fixed=list(fixed), kept_by_setting=list(kept_by_setting),
            fixed_by_mode=list(fixed_by_mode), seeded=seeded, tied=tied,
            strain_start_moved=strain_moved,
            cell_runaway=list(cell_runaway),
            cell_reset=list(cell_reset), collapsed=list(collapsed),
            cell_runaway_unresolved=[(d, list(e)) for d, e in cell_runaway_unresolved],
            origins=solve_origins,
            # Le Bail and Pawley read the screen alone, which the result
            # measures on its own compile as it always has
            significance=support if mode == "rietveld" else None,
            window_loss=loss, rwp=stage_rwp, curves=(y_stage, y_bkg),
            lebail_run=lebail_run,
            lebail_settled=lebail_settled, movement_slack=movement_slack,
            pawley_layout=layout_start)

    @_one_call
    def fit(self, data: PatternData, *, mode: Mode = "rietveld",
            plan: RefinementPlan | PlanSpec | str | None = None,
            two_theta_limits: tuple[float, float] | None = None,
            events=None, cancel=None, telemetry=None, label: str | None = None,
            stage_reports: bool = False, progress=None,
            staged: bool | None = None, **retired) -> RefinementResult:
        """Refine the parameters you set, or run a named plan.

        ``plan`` — ``None`` (the default) refines exactly the parameters set
        to refine, ``set_vary(paths, True)`` or :meth:`use_preset`, and no
        others (WP-2341).  They join in groups, in the order the presets free
        them (:data:`~rietx.strategy.staged.PARAMETER_FAMILY_ORDER`; McCusker
        et al., 1999), and every group stays free to the end.  With nothing
        set to refine the call raises, naming the presets.  It raises too for
        a phase whose scale nobody has set either way, which is how a phase
        added after the flags were set is caught.  A preset name, a
        :class:`RefinementPlan` or a :class:`PlanSpec` runs that plan instead:
        its stages say what refines and when, and a parameter fixed with
        ``set_vary(paths, False)`` stays fixed under it.

        ``two_theta_limits`` — the ``(low, high)`` fit range, in the pattern's
        own abscissa unit: degrees 2θ on a scan, µs on a time-of-flight bank.
        ``None`` fits the whole pattern.

        ``staged`` — ``False`` frees everything the fit refines at once, in one
        solve.  The default, ``None``, frees it in stages, and repeats a
        converged fit in one; ``True`` uses the stages there too.  Stages take
        about twice the time and reach the answer from a poorer start: on eight
        standards with every parameter set in one call, 24 of 24 staged fits
        ended within 1 % of the best χ² and 8 of 24 all-at-once fits did
        (WP-2341 § Measured; data the package was developed on).  A plan's
        ``Stage.seed`` starts are not applied when everything is freed at once,
        and a plan with a ``turn_off`` refuses ``False``.  A series and a joint
        fit take the same argument.

        A fit is a **repeat** (WP-2224) when
        the working state is exactly where an accepted fit of this same
        pattern left it: the same pattern arrays and σ, the same ``mode``, the
        same fitted channels, and no value written since (a ``set_values``,
        an ``edit``, a stage or a checkout to another node).  "Accepted" is
        ``status="converged"`` and no ``error``-level diagnostic.  The plan
        may change, and so may the free set (``set_vary``, ``hold``, ``tie``),
        as long as the plan frees nothing that fit's plan left fixed: a
        parameter the converged fit held starts cold, so a plan releasing one
        runs in stages, and :meth:`summary` names what it released.  By
        default a repeat runs the plan
        collapsed into one stage, ``warm_refit``, which frees every glob the
        plan frees at once: the staged turn-on order exists to bring a cold
        model into the right basin, and a converged one is already there.
        Measured on the eight comparison standards, it ends within 0.21 esd
        of the first fit's answer and spends 0.32-0.50 of the staged
        re-fit's evaluations (0.15-0.27 with no closing stage).  If that
        one-stage fit is rejected (it diverged or carries an
        ``error``-level code), it is discarded, the models go back to where
        it started, the staged plan runs from there, and the result carries
        ``WARM_REFIT_REJECTED``.  A plan with a stage that fixes
        (``Stage.turn_off``) always runs in stages.

        ``events`` — optional per-iteration telemetry: a path (JSONL appended),
        a callable (called per event dict), or an
        :class:`~rietx.history.events.EventStream`.  See that module for the
        record format; ``rietx watch`` tails it live.

        ``progress`` — a text stream or path; one line per stage boundary
        (``[series 7/13] 250C stage cell converged Rwp 0.0812 12s`` under
        :func:`refine_sequential`, ``stage cell converged Rwp 0.0812 12s``
        here).  Implemented as an ``events=`` consumer
        (:func:`~rietx.history.events.progress_writer`), never a second
        telemetry channel — combine both freely, ``progress`` adds a
        subscriber rather than replacing ``events``'s.

        ``telemetry`` — where this run records **itself**.  A fit writes its
        events, its status, a per-stage picture and its termination view into a
        run directory whether or not ``events=`` was passed, because the knob
        nobody had to switch on is the one an agent cannot switch off by
        accident (WP-1322 measured three of three doing exactly that).  A path
        names the *root* to put the run directory in; ``False`` declines;
        ``None`` derives one — a project's ``live/`` if this refinement came
        from one, else the root ``RIETX_RUNS_DIR`` or
        :func:`rietx.runs.set_root` names for the process, else
        ``.rietx/runs`` under the working directory.
        :data:`~rietx._about.TELEMETRY_ENV` outranks all of it, and there is
        deliberately no value here that argues back.  Recording never breaks a
        fit: a failure latches, says so in the run's status, and warns once.

        ``label`` — what this run is **called** in ``rietx watch``'s list
        (WP-1431).  Unnamed, a run is called after the directory it ran in, or
        after its project; a batch of forty candidates driven from one
        directory therefore writes forty rows under one name, and only the
        caller knows which candidate each one fitted.  Pass that: the phase, the
        sample, the candidate cell.  It is written to the run's ``meta.json``
        and lives nowhere a result reproduces — telemetry, not a refined
        quantity — so naming a run changes no number the fit produces.

        ``cancel`` — an :class:`~rietx.optimize.cancel.CancelToken` another
        thread can set.  The stage in flight is abandoned (no node, no commit,
        the models restored to their pre-stage values) and
        :class:`~rietx.optimize.cancel.RefinementCancelled` is raised carrying
        the stages that *did* complete and the node the working state stands at.

        ``stage_reports`` — build the report at every stage boundary and leave
        the rungs on :attr:`stage_reports_` (WP-1058).  **Off by default**,
        because each rung is a whole report build and the charge is per rung,
        so it is a tax on a fit called in a loop.  On 11-BM NAC (22 003
        channels, seven rungs) a fit with rungs took 4.7-5.7× the fit without
        them (WP-1335, 2026-11-02), and the multiple grows as fits get
        faster.  Sample it: the first fit of a batch, the last, one you will
        plot.  The time the rungs took is ``fit_end``'s
        ``stage_report_seconds``, since no stage span holds it.  It changes
        **no** number the fit produces: the
        rungs are read off states the plan already passes through, never
        states it is made to visit, so a fit run with them lands exactly where
        the same fit run without them does.  (That is also why this is not the
        "declared ladder" WP-1058 set out to build: measured, every shipped
        rietveld preset already opens on a background+scale stage — the
        McCusker turn-on order *is* the bootstrap ladder — so prepending one
        reproduced stage 1's report to three decimals.)
        """
        refuse_retired("fit()", retired, RETIRED_FIT_KEYWORDS)
        _refuse_read_only(self._read_only, "fit")
        # a project 1.14.0 saved can hold a bare moment ion and still open; no
        # ion is picked for it, so the fit waits until one is stated
        self.structure._refuse_unstated_moment_ions()
        check_mode(mode)
        # evaluate() asks for itself; the rows of reflection_table(data) are
        # positions a cell gives
        if not self._evaluating:
            _refuse_without_atoms(self.structure, mode, "fit()")
        self._retry_specimen_absorption()
        plan = (self._plan_from_flags(mode) if plan is None
                else resolve_plan(plan, mode, self.instrument.geometry.kind))
        plan, self._wavelength_note, self._tube_wavelength = settle_wavelength(
            plan, self._working_table(), self.instrument)
        check_staged(staged, plan)
        # a refine setting the plan cannot honour is refused here, before
        # anything moves (WP-2341, clauses 3 and 9)
        self._refuse_unhonoured_settings(plan, mode)
        # here rather than in ``_fit_pass``: below this line the refit state is
        # dropped, and the Le Bail alternation attaches a run recorder before
        # its first pass, so a refusal there is not "before any work" (WP-2334)
        require_counts(data, "Refinement.fit()",
                       two_theta_limits=two_theta_limits)
        self._before_write()
        # the caller's magnetic statement below 1 Å, before any work
        self._check_magnetic_reach(data, two_theta_limits, "Refinement.fit()")
        # read before anything moves, then dropped: a fit that raises part way
        # has moved the values, and one that returns writes its own below
        converged_here = (staged is None and self._refit_key is not None
                          and self._refit_frees is not None
                          # an empty plan reaches ``_fit_pass``'s own refusal
                          and bool(plan.stages)
                          # one stage frees then fixes, and cannot replay a fix
                          # a later stage undid (WP-2208), so such a plan runs
                          # staged
                          and not any(s.turn_off for s in plan.stages)
                          and self._refit_key == _refit_key(self, data, mode,
                                                            two_theta_limits))
        # a path the converged fit held starts cold, and one stage is not
        # reliable from cold, so freeing one runs the plan in stages (Yue,
        # 2026-11-19; brucite's March-Dollase block landed 2.25 esd off)
        # asked only here, so a first fit builds nothing before it solves
        released = (sorted(self._plan_frees(plan) - self._refit_frees)
                    if converged_here else [])
        is_refit = converged_here and not released
        self._refit_how = "asked" if staged is False else released or None
        self._refit_key = None
        self._refit_frees = None
        owns_split = self._decide_orbit_split()
        kw = dict(two_theta_limits=two_theta_limits, events=events,
                  cancel=cancel, telemetry=telemetry, label=label,
                  stage_reports=stage_reports, progress=progress)
        claim = None
        try:
            claim = self._hold_project()
            if is_refit:
                result = self._fit_refit(data, mode=mode, plan=plan, **kw)
            elif staged is False and plan.stages:
                result = self._fit_plan(data, mode=mode, plan=_all_at_once(plan), **kw)
            else:
                result = self._fit_plan(data, mode=mode, plan=plan, **kw)
            self._refit_plan = plan if is_refit else None
            if is_refit:
                self._refit_how = (
                    "fallback" if any(d.code == "WARM_REFIT_REJECTED"
                                      for d in result.diagnostics) else "single")
            self._note_refit_key(result, data, mode, two_theta_limits, plan)
            return result
        finally:
            if owns_split:
                self._orbit_split = None
            if claim is not None:
                _writer.release(claim)

    def _plan_frees(self, plan: RefinementPlan) -> frozenset[str]:
        """The paths ``plan`` leaves free at its end, asked of the table.

        ``would_free`` is ``set_vary``'s own matcher, so a tied, locked or
        held row is skipped as the stage runner skips it, and a stage's
        ``turn_off`` takes its matches back out in the runner's order
        (WP-2208).  What the data holds later (an unsupported phase) is not
        seen here, on either side of the comparison :meth:`fit` makes.
        """
        if not plan.stages:
            return frozenset()
        table = self._table_for(self.structure)
        free: set[str] = set()
        # a row set to refine is free in every fit and no ``turn_off`` takes
        # it (WP-2341, clauses 3 and 4), so it counts whatever the stages say
        wanted = set(table.would_free(table.paths_with_setting(True)))
        for stage in plan.stages:
            free.update(table.would_free(stage.turn_on))
            if stage.turn_off:
                free = {p for p in free
                        if p in wanted
                        or not any(fnmatch.fnmatchcase(p, g)
                                   for g in stage.turn_off)}
        return frozenset(free | wanted)

    def _plan_from_flags(self, mode: Mode) -> RefinementPlan:
        """The plan of a fit that named none: the rows set ``True``, in order.

        :func:`_read_flags` says what refines and what nobody decided, and
        :func:`_refuse_flags` refuses before any work (WP-2341).
        """
        _refuse_without_phases(self.structure, "fit")
        table = self._table_for(self.structure)
        flags = _read_flags(table, self.structure, self.instrument, mode)
        _refuse_flags([flags], mode)
        return _flag_plan(flags.moves, flags.mode_fixed, flags.reach)

    def _plan_from_free(self, mode: Mode) -> RefinementPlan | None:
        """The rows that stand free now, in a flag-driven fit's order.

        The GUI's Refine ticked: its ticks show the free state, which a named plan
        writes too, and not the refine setting alone (WP-2341).  ``None`` where
        nothing free may refine under ``mode``.
        """
        table = self._working_table()
        reach = table.entry_reach()
        pmodes = phase_modes(self.structure, mode)
        forced = _force_fixes(pmodes)
        free = [p for p in table.free_paths
                if not (forced and mode_fixed_column(reach[p], pmodes))]
        return plan_from_flags(
            free, _flag_reach(table, self.structure, self.instrument)) if free else None

    def _refuse_unhonoured_settings(self, plan: RefinementPlan, mode: Mode) -> None:
        """Refuse, before any work, a refine setting ``plan`` cannot honour (WP-2341).

        Two refusals, both ``ValueError``, in this order.

        - Clause 9: a wavelength set ``True`` beside a cell row that is set
          ``True`` or that a stage frees.  ``d = λ/(2 sin θ)`` fixes only the
          product, and the solve would refuse it after earlier stages ran
          (:meth:`ParameterTable.check_wavelength_against_cell`).
        - Clause 3 (D1, ruled 2026-12-07): a row set ``True`` that no stage of
          the plan, its closing stage included, frees.  The package never
          chooses a stage for it.  The message names the rows and the two
          fixes: a plan with a stage that frees them, or
          ``set_vary(paths, None)``.

        A row a tie, a lock or a hold outranks is not asked about (clause 7),
        nor one the intensity mode fixes, which the stage records instead
        (``StageResult.fixed_by_mode``).  A plan with no stages is refused by
        the runner, in its own words.
        """
        missing = self._unfreed_settings(plan, mode)
        if missing:
            shown = ", ".join(missing[:10])
            more = f" and {len(missing) - 10} more" if len(missing) > 10 else ""
            listed = repr(missing if len(missing) <= 10 else missing[:10])
            raise ValueError(
                f"{len(missing)} parameter(s) set to refine (vary=True) are "
                f"freed by no stage of this plan: {shown}{more}.  A row set to "
                "refine is refined in every fit, and the package does not "
                "choose the stage it joins.  Either fit with a plan that has a "
                "stage freeing it (a custom RefinementPlan, or a preset whose "
                "stages name it), or leave it to the plan: "
                f"ref.set_vary({listed}, None).  "
                "rietx.strategy.staged.PARAMETER_FAMILY_ORDER lists where the "
                "presets free each family, as advice for writing that plan.")

    def _unfreed_settings(self, plan: RefinementPlan, mode: Mode) -> list[str]:
        """The rows set to refine that no stage of ``plan`` frees.

        Raises on a wavelength beside a cell, the first refusal of
        :meth:`_refuse_unhonoured_settings`.  The GUI asks this one, to refuse
        in its own words before a run starts.
        """
        if not plan.stages or self._evaluating:
            return []
        # most fits set nothing to refine, and the models' own text says so
        # without the table build the derived rows need
        if (not any(p.vary is True for p in self._variables.values())
                and 'vary":true' not in self.structure.model_dump_json()
                and 'vary":true' not in self.instrument.model_dump_json()):
            return []
        table = self._table_for(self.structure)
        wanted = table.would_free(table.paths_with_setting(True))
        if not wanted:
            return []
        frees: set[str] = set()
        for stage in plan.run_stages(paths=[e.path for e in table.entries]):
            frees.update(table.would_free(stage.turn_on))
        lam = table._wavelength_paths()
        lam_set = [p for p in wanted if p in lam]
        if lam_set:
            asked = set(wanted) | frees
            cell = [p for p in (e.path for e in table.entries) if p in asked
                    and ".cell." in p
                    and p.rsplit(".", 1)[-1] in ParameterTable._CELL_SUFFIXES]
            if cell:
                how = ("is set to refine" if cell[0] in wanted
                       else "is freed by the plan")
                raise ValueError(
                    f"{lam_set[0]} is set to refine (vary=True) and {cell[0]} "
                    f"{how}, and the two cannot both be free: d = λ/(2 sin θ) "
                    "fixes only the product, so scaling λ and every reciprocal "
                    "lattice length together leaves every computed position "
                    "unchanged.  Fix the cell (vary=False, what a certified "
                    "standard is for, and how a wavelength is calibrated), or "
                    "set the wavelength's vary to None or False.")
        pmodes = phase_modes(self.structure, mode)
        if _force_fixes(pmodes):
            reach = table.entry_reach()
            wanted = [p for p in wanted
                      if not mode_fixed_column(reach.get(p, [p]), pmodes)]
        return [p for p in wanted if p not in frees]

    def _fit_plan(self, data: PatternData, *, mode: Mode, plan: RefinementPlan,
                  **kw) -> RefinementResult:
        """One run of ``plan``: the alternation under Le Bail, else one pass."""
        if mode == "lebail" and plan.lebail_passes > 1 and plan.stages:
            return self._fit_lebail_alternation(data, plan=plan, **kw)
        return self._fit_pass(data, mode=mode, plan=plan, **kw)

    def _fit_refit(self, data: PatternData, *, mode: Mode, plan: RefinementPlan,
                   events=None, cancel=None, telemetry=None,
                   label: str | None = None, progress=None,
                   **kw) -> RefinementResult:
        """A re-fit: ``plan`` collapsed to one stage, and staged if rejected.

        One rung, on the series' test (:func:`~rietx.schemas.sequential.
        _rejected`, ruled 2026-11-03) and with no fence beside it (WP-2224
        design 3).  A rejected one-stage fit is discarded: its nodes stay in
        the tree, marked ``refit_discarded``, and the head, the models and the
        free set go back to where it started, so the staged plan runs from the
        same converged state a first-fit-style ``staged=True`` would.

        **One run directory for the job** (WP-1403), as the Le Bail
        alternation does it: the stream and recorder are built here and each
        pass gets the stream as ``events`` with ``telemetry=False``.  The
        one-stage pass stamps its ``fit_start``/``fit_end`` with ``refit``, so
        a recorder reads its end as the end of a pass, not of the run.
        """
        stream = _attach_progress(as_event_stream(events), progress)
        recorder = runs.attach(stream, events, telemetry=telemetry,
                               project_hint=self._project_hint(), label=label)
        if recorder is not None and stream is None:
            stream = recorder
        cancel = runs.attach_cancel(runs.recorder_of(stream), cancel)
        tree = self.history
        start = self.snapshot()
        pending = [r.model_copy(deep=True) for r in self._pending_reflections]
        head = self._head_id
        before = 0 if tree is None else len(tree.order)
        # the discarded pass drains the reach warning; the staged one is the
        # result the caller gets, and carries it too
        reach = list(self._reach_findings)
        try:
            result = self._fit_plan(data, mode=mode, plan=_collapse(plan),
                                    events=stream, cancel=cancel,
                                    telemetry=False, refit="single", **kw)
            if _rejected(result):
                rejected = result
                if tree is not None:
                    for node_id in tree.order[before:]:
                        if tree.nodes[node_id].parents:
                            tree.annotate(node_id,
                                          notes={"refit_discarded": "true"})
                self._restore_state(start)
                self._pending_reflections = pending
                if tree is not None and head is not None:
                    tree.set_head(head)
                    self._head_id = head
                self._reach_findings = reach
                result = self._fit_plan(data, mode=mode, plan=plan,
                                        events=stream, cancel=cancel,
                                        telemetry=False, **kw)
                result.diagnostics.append(_warm_refit_rejected(rejected))
            if recorder is not None:
                recorder.write_summary(result)
            return result
        except BaseException:
            if recorder is not None:
                recorder.close("failed")
            raise
        finally:
            if stream is not None and stream is not events:
                stream.close()        # built here from a path or a callable
            if recorder is not None:
                recorder.close()

    def _note_refit_key(self, result: RefinementResult, data: PatternData,
                        mode: Mode, two_theta_limits,
                        plan: RefinementPlan) -> None:
        """Record that this state is an accepted fit's answer, and what its
        plan freed, or nothing.

        The free set is asked of the answer's table, after the solve: the
        holds, ties and locks a fit leaves are the ones the next fit starts
        with, and a first fit builds no table before it solves.
        """
        import json

        if result.status != "converged" or _rejected(result):
            return
        self._refit_key = _refit_key(self, data, mode, two_theta_limits)
        self._refit_frees = frees = self._plan_frees(plan)
        if self.history is not None and self._head_id is not None:
            self.history.annotate(
                self._head_id,
                notes={REFIT_KEY_NOTE: self._refit_key,
                       REFIT_FREES_NOTE: json.dumps(sorted(frees))})

    def _decide_orbit_split(self) -> bool:
        """Decide each site's orbit split for the call starting now (WP-2052).

        Returns whether this call decided it, and so must clear it at its end.
        A call made inside another one, such as a profile-interval refit inside
        ``fit``, reuses the outer call's split, which is the split its answer
        was solved at.  GSAS-II reads a site's multiplicity once, at setup
        (``GSASIIstrIO.py``), and this is that rule for one call.
        """
        if self._orbit_split is not None:
            return False
        self._orbit_split = [phase_orbit_split(p) for p in self.structure.phases]
        return True

    def _fit_lebail_alternation(self, data: PatternData, *,
                                plan: RefinementPlan, **kw) -> RefinementResult:
        """Run the plan up to ``plan.lebail_passes`` times and keep the best pass.

        The extracted intensities are frozen inside each stage's solve (the
        frozen-per-stage invariant) and re-extracted before and after it
        (:meth:`_run_stage`).  So they and the profile converge only by
        alternating, and the alternation is no descent on one objective: from
        a poor start Rwp rose monotonically over 15-20 passes, from a good one
        it fell to a fixed point (#210, WP-1323's baseline table).  Hence the
        rule, which is the reporter's and not a tuned one: stop at the first
        pass that does not lower Rwp, never while it still falls, and answer
        with the pass that had the lowest.  What a plan that is not a descent
        has at pass *k* is a state, so the best pass is *restored* rather than
        merely reported.
        """
        best = None            # (rwp, result, state, head, pass number, fit view)
        rows: list[float] = []
        spans: list[list[str]] = []     # the history nodes each pass created
        reason = "cap"
        # **Once per job** (WP-1403): each pass would otherwise attach its own
        # recorder and write a run directory, so N passes drew N rows in
        # ``rietx watch``.  The stream is built and the recorder attached here,
        # and the passes get the stream as ``events`` — an object the caller
        # owns as far as ``_fit_pass`` is concerned, so it closes none — and
        # find the recorder through ``runs.recorder_of``, as a series' do.
        events = kw.pop("events", None)
        telemetry = kw.pop("telemetry", None)
        label = kw.pop("label", None)
        cancel = kw.pop("cancel", None)
        stream = _attach_progress(as_event_stream(events),
                                  kw.pop("progress", None))
        recorder = runs.attach(stream, events, telemetry=telemetry,
                               project_hint=self._project_hint(), label=label)
        if recorder is not None and stream is None:
            stream = recorder
        cancel = runs.attach_cancel(runs.recorder_of(stream), cancel)
        # each pass's result drains these, and any of them may be the one kept
        reach = list(self._reach_findings)
        try:
            for number in range(1, plan.lebail_passes + 1):
                self._reach_findings = list(reach)
                # the whole plan, cap and all: ``_fit_pass`` never reads
                # ``lebail_passes``, and what it records (``_last_plan``, the
                # history header) should say the cap that was asked for
                before = 0 if self.history is None else len(self.history.order)
                try:
                    result = self._fit_pass(data, mode="lebail", plan=plan,
                                            events=stream, cancel=cancel,
                                            telemetry=False, lebail_pass=number,
                                            **kw)
                finally:
                    # an abandoned pass's committed stages are its nodes too
                    if self.history is not None:
                        spans.append([i for i in self.history.order[before:]
                                      if self.history.nodes[i].parents])
                rwp = float(result.statistics.rwp)
                rows.append(rwp)
                if best is not None and (rwp >= best[0] or not np.isfinite(rwp)):
                    # not lower: a fixed point if it is level to within the
                    # tolerance, a wander if it is worse
                    reason = ("converged" if rwp <= best[0] * (1 + LEBAIL_CONVERGED_REL)
                              else "non_monotone")
                    break
                gain = None if best is None else (best[0] - rwp) / best[0]
                best = (rwp, result, self.snapshot(), self._head_id, len(rows),
                        (self._model, self._answer_covariance, self._answer,
                         self.stage_reports_))
                if gain is not None and gain <= LEBAIL_CONVERGED_REL:
                    reason = "converged"
                    break
            _, result, state, head, kept, fit_view = best
            if kept != len(rows):
                self._keep_pass(result, state, head, fit_view)
            self._mark_passes(spans, kept)
            result.diagnostics.append(_lebail_stop_diagnostic(
                reason, kept, rows, plan.lebail_passes))
            if recorder is not None:
                # the last pass wrote its own; the answer is the kept one
                recorder.write_summary(result)
            return result
        except BaseException as exc:
            # a cancel or an error in pass k > 1 leaves the state wherever the
            # in-flight pass had got to (its completed stages stand), which is
            # neither the last pass nor the best; the best pass is the one
            # worth standing at, and a cancel names the node it stands at
            if best is not None:
                self._keep_pass(best[1], best[2], best[3], best[5])
                if isinstance(exc, RefinementCancelled):
                    exc.node_id = best[3]
            if recorder is not None:
                recorder.close("failed")
            raise
        finally:
            if stream is not None and stream is not events:
                stream.close()        # built here from a path or a callable
            if recorder is not None:
                recorder.close()

    def _mark_passes(self, spans: list[list[str]], kept: int) -> None:
        """Write which pass each history node belongs to, as node ``notes``.

        ``lebail_pass`` on every node a pass created, ``lebail_kept`` on the
        kept pass's nodes (``"k of N"``, N the passes run) and
        ``lebail_discarded`` on the rest, so a viewer can tell the passes the
        head left behind from the one it stands in.  Notes are the tree's own
        free-form channel, so no schema moves.  Nothing is written, and nothing
        raised, when the refinement keeps no history.
        """
        tree = self.history
        if tree is None:
            return
        for number, ids in enumerate(spans, start=1):
            mark = {"lebail_pass": str(number)}
            if number == kept:
                mark["lebail_kept"] = f"{kept} of {len(spans)}"
            else:
                mark["lebail_discarded"] = "true"
            for node_id in ids:
                tree.annotate(node_id, notes=mark)

    def _keep_pass(self, result, state, head, fit_view) -> None:
        """Restore the pass ``_fit_lebail_alternation`` decided to keep."""
        self._restore_state(state)
        # ``_restore_state`` drops the fit's view of the values (it is what
        # ``checkout`` needs), but these *are* the values the kept pass
        # fitted, so ``result_``, ``report()``, ``predict()`` and the
        # plots read the answer this call returns, not nothing
        self.result_ = result
        (self._model, self._answer_covariance, self._answer,
         self.stage_reports_) = fit_view
        # A fit re-extracts the intensities at its first stage, so the
        # pass after a plain ``fit()`` starts from the parameters alone.
        # Seeding them from the restored state would hand the next fit a
        # start the hand loop never had: measured on the +2 % LaB6+cBN
        # start, 254.09 % against the loop's 194.56 %.
        self._pending_reflections = []
        if self.history is not None and head is not None:
            self.history.set_head(head)
            self._head_id = head

    def _fit_pass(self, data: PatternData, *, mode: Mode,
                  plan: RefinementPlan,
                  two_theta_limits: tuple[float, float] | None = None,
                  events=None, cancel=None, telemetry=None,
                  label: str | None = None, stage_reports: bool = False,
                  progress=None, lebail_pass: int | None = None,
                  refit: str | None = None) -> RefinementResult:
        """One run of ``plan``: what ``fit`` was before WP-1323.

        ``lebail_pass`` is set by the alternation and stamps this pass's
        ``fit_start``/``fit_end``, so a recorder reads the pass's end as the end
        of a pass and not of the run (``runs.RunRecorder._observe``).
        ``refit`` is :meth:`_fit_refit`'s stamp on its one-stage pass, read
        the same way, since a staged fallback may follow it.
        """
        stamp = ({} if lebail_pass is None else
                 {"lebail_pass": lebail_pass, "lebail_of": plan.lebail_passes})
        if refit is not None:
            stamp["refit"] = refit
        _refuse_without_phases(self.structure, "fit")
        if not plan.stages:
            # Refused here, before a history tree is created or an event is
            # emitted, because the assertion this replaces fired *after* the
            # run had built both (WP-1110 item 6).  The message names the verb
            # rather than only the mistake: a zero-stage plan is what someone
            # reaches for when they want the model evaluated and not refined,
            # which is exactly what an agent on the trigger dataset did before
            # settling on a one-stage refit used as a "replot".
            raise ValueError(
                "a plan with no stages refines nothing: every stage is a group "
                "of parameters to free, so an empty list frees none. To "
                "evaluate the model as it stands without refining it, call "
                "ref.evaluate(pattern) for the result a fit would report, or "
                "ref.predict(pattern) for the curve alone — neither needs a "
                "prior fit. To run a "
                "refinement, name a preset "
                f"({', '.join(sorted(PLAN_PRESETS))}) or list at least one "
                "stage.")

        # The pair, not the pattern: this verb serves both arms and refuses the
        # two crossed ones.  Checked here rather than left to the compiler
        # below — which refuses them too — so that a caller who mixed up two
        # instruments does not watch a history tree open and a ``fit_start``
        # event go out before the run says no.
        require_matched_axis(data, "Refinement.fit()",
                             instrument=self.instrument)
        require_intensity_basis(data, "Refinement.fit()")
        if mode == "rietveld" and self.structure.restraints:
            table = self._table_for(self.structure)
            table.set_vary(["*"], False)      # a fit frees what its stages name
            _refuse_rows_on_held_values(self.structure, table,
                                        phase_modes(self.structure, mode),
                                        plan.run_stages())
        self._mode = mode
        self._two_theta_limits = two_theta_limits
        # each plan starts from nothing free among the rows left to it (WP-2341,
        # clause 8); the models' settings free and fix the rest
        self._free_paths = []
        self._held = []
        # The plan's "auto" closing window is settled from this fit's own table
        # (Yue, #1854, 2026-12-07): the stages' globs, matched as ``set_vary``
        # matches them, either reach a magnetic width or do not, so the table
        # is built before anything records the plan.  Held for the whole fit:
        # the record, the events and every stage read the settled plan.
        table = self._prepare_table(restore=False)
        plan = plan._settled_for(table.would_free(plan._stage_globs()))
        # state summary() reads for the "protocol actually run" section —
        # nothing computes from these, they are only ever printed back
        self._last_plan = plan
        self._sigma_from_file = data.sigma is not None
        self._excluded_regions = list(data.excluded_regions)
        tree = self._ensure_history(data, plan)
        stream = _attach_progress(as_event_stream(events), progress)
        # Attached beside the caller's stream, never inside it: the recorder
        # has its own lifetime (the try/finally below) and the existing
        # ``stream is not events`` close rule is left exactly as it was.
        recorder = runs.attach(stream, events, telemetry=telemetry,
                               project_hint=self._project_hint(), label=label)
        if recorder is not None and stream is None:
            stream = recorder
        # A recorded run can be stopped from outside the process (WP-1405), and
        # this is the whole of it: the token handed down is the caller's, read
        # through one that also watches the run directory for a request.
        # ``recorder_of`` rather than ``recorder``, because a series attached
        # its own further up and this call declined — and a series that could
        # not be stopped would be the case the button exists for.
        cancel = runs.attach_cancel(runs.recorder_of(stream), cancel)
        # built here, where both the caller's object and the stream we
        # made from it are in scope, and handed down rather than
        # rediscovered per stage. The recorder is a third candidate and not a
        # fourth hasattr test at a call site: chained onto a caller's stream it
        # is a *different* object, which the two-candidate call would have
        # found nothing at all in (WP-1402).
        sinks = _snapshot_sinks(stream, events, recorder)
        try:
            if stream is not None:
                from .project import fitted_mask

                # the file's count, and beside it the fitted count every
                # ``stage_start`` carries (#441): ``fitted_mask`` is the
                # authority ``compile_model`` is pinned to (WP-1033)
                stream.emit("fit_start", mode=mode,
                            stages=[s.name for s in plan.run_stages()],
                            n_points=len(data.x()),
                            n_fitted=int(fitted_mask(data, two_theta_limits).sum()),
                            **stamp)

            # Stages are cumulative *within the plan*, and the plan drives the whole
            # turn-on sequence: `restore=False` holds everything first, so a fit
            # replaces the vary flags a caller set by hand rather than continuing
            # them (`run_stage`, which continues from the working state, restores
            # them instead).  The comment here said the opposite until WP-1208
            # measured it — `set_vary("phases.*.atoms.*.biso")` then
            # `fit(plan="profile_only")` refines no biso — and the GUI's plan panel
            # now names the difference, since nothing a user could read said it.
            # a "centroid" phase a tie couples to another (WP-2029), refused
            # before any stage writes a seed: a state restored from history
            # can carry one the verbs would have refused.  ``table`` is the one
            # built above for the plan's closing window (#1854).
            check_origin_ties(table)
            # the phases before any stage moves an atom, whose contacts inside
            # r₀ RESTRAINT_PAIRS_STALE needs to tell a drifted pair from one
            # the caller left out of the list on purpose
            stale_since = _anti_bump_start_phases(self.structure, mode)

            # the λ this Refinement was constructed with (or last edited to), so a
            # second λ-freeing call reports the cumulative move from the truly
            # declared value rather than from the first call's answer (WP-1134).
            # Copied, never aliased: ``_build_result`` is only a reader today, but a
            # snapshot handed out by reference is a mutation waiting to happen.
            declared_wavelengths = list(self._declared_wavelengths)

            diagnostics: list[Diagnostic] = (
                self._drain_twin_findings() + self._drain_reach_findings()
                + _model_diagnostics(self.structure, self.instrument, mode)
                + _charge_not_stated_diagnostics(self.structure,
                                                 self.instrument)
                # WP-1418: a moment no stage frees is decided by the plan
                # before any stage, and nothing after the answer can say it
                + _held_moment_diagnostics(plan, table, self.structure, mode)
                # a plan read too, and here for the same reason: a literal a
                # stage cannot free is decided by the model before any stage
                + _fixed_literal_diagnostics(plan.stages, table, self._ties)
                + _site_glob_diagnostics(plan.stages, table, self._ties))
            stage_results: list[StageResult] = []
            self.stage_reports_ = []
            self._stage_report_seconds = 0.0
            # the rungs' cost, on fit_end: a rung is built between one
            # stage's stage_end and the next stage_start, so no stage span
            # holds it (WP-1335).  Absent when no rung was asked for.
            def report_cost() -> dict:
                return ({"stage_report_seconds": self._stage_report_seconds}
                        if stage_reports else {})
            outcome = None
            model = None

            try:
                (model, outcome, guard, stage_results, diagnostics,
                 answer_runaway, answer_significance, origins,
                 answer_curves, width_rungs) = self._run_plan(
                    plan, data, mode, table, two_theta_limits, tree, stream, cancel,
                    stage_results, diagnostics, sinks=sinks,
                    stage_reports=stage_reports)
            except RefinementCancelled as exc:
                if stream is not None:
                    stream.emit("fit_end", status="cancelled", stage=exc.stage,
                                completed=[s.name for s in exc.completed_stages],
                                node_id=exc.node_id, **report_cost(), **stamp)
                    if stream is not events:
                        stream.close()
                raise

            assert model is not None and outcome is not None
            self._write_back(table)
            self._record_free_paths(table)
            # the result's curves and statistics from a compile at the values
            # it returns, never the last stage's start-of-stage one (#272)
            model, recompiled, curves = self._final_compile(
                model, table, outcome, data, mode, two_theta_limits,
                plan.run_stages()[-1], plan.stage_window_tols()[-1],
                frozen=answer_curves)
            diagnostics.extend(recompiled)
            self._model = model
            self._fit_cut = _compile_cut(model)

            diagnostics.extend(_constraint_diagnostics(plan.run_stages()[-1].name,
                                                       outcome, _rows_held(guard)))
            diagnostics.extend(_strain_face_diagnostics(plan.run_stages()[-1].name,
                                                        outcome, table))
            diagnostics.extend(_degenerate_cell_diagnostics(
                [(sr.name, sr.n_degenerate_cell_probes) for sr in stage_results]))
            diagnostics.extend(_hold_diagnostics(
                stage_results, {*table.origin_holds, *self._tube_wavelength}))
            if self._wavelength_note is not None:
                diagnostics.append(self._wavelength_note)
            diagnostics.extend(_variable_not_freed_diagnostics(
                stage_results, table, phase_modes(self.structure, mode)))
            diagnostics.extend(_unknown_path_diagnostics(
                stage_results, [e.path for e in table.entries], self.instrument,
                fixes=_fix_only_globs(plan.stages)))
            diagnostics.extend(_answer_diagnostics(
                model, table, self.structure, stage_results, origins=origins,
                since=stale_since))

            self.result_ = _build_result(
                model, table, outcome.theta, mode=mode, status=outcome.status,
                stage_results=stage_results, diagnostics=diagnostics,
                structure=self.structure, stderr_internal=outcome.stderr_internal,
                background_esd=outcome.background_esd,
                esd_inflation=outcome.esd_inflation,
                correlation=outcome.correlation,
                discarded=outcome.discarded_subspace, backend=self._backend,
                solver=self._solver,
                mu_r_source=self._mu_r_source, mu_r_skipped=self._mu_r_skipped,
                guard=guard, max_shift_over_esd=outcome.max_shift_over_esd,
                declared_wavelengths=declared_wavelengths,
                cell_runaway=answer_runaway,
                significance=answer_significance,
                phase_support_sigma=plan.phase_support_sigma, curves=curves)
            # both rungs of a width-holding plan, no verdict (#1075)
            self.result_.magnetic_width_rungs = width_rungs
            self.result_.fit_range = _fit_range(
                data, two_theta_limits, model, table.decode(outcome.theta),
                self.result_, self.structure)
            # beside result_, never at entry: a call that is cancelled or fails
            # leaves the previous result and the pattern it was fitted to
            self._fit_pattern = data
            self._plan_settings = {
                "correlation_guard": plan.correlation_guard,
                "phase_support_sigma": plan.phase_support_sigma,
                # resolved, never the record's None: a trial hands this to
                # run_stage, whose None is the closing fraction, so a plan with
                # closing_window_tol=None would refit at 0.1 % windows against
                # a χ² measured at the declared 2 %
                "window_area_tol": recorded_window_tol(plan.stage_window_tols()[-1]),
                # the test the answer stage ran, not the plan's field: a last
                # stage declaring its own ftol ran none (WP-2317 R6)
                "shift_over_esd_tol": plan.stage_shift_tols()[-1]}
            _apply_esds(table, self.result_.parameters, self.structure,
                        self.instrument)
            self._answer_covariance = (self.result_, table, outcome.theta,
                                       outcome.stderr_internal,
                                       outcome.correlation,
                                       outcome.discarded_subspace)
            self._answer = self._freeze_answer()
            self._stamp(self.result_, tree)
            if self._auto_support:
                # #1692 (the #1725 build): each co-sited position's support is
                # read on a refit with its moment held at zero, on copies
                from .strategy.cosited_support import attach_position_support

                attach_position_support(self, data, cancel=cancel)
            if self._auto_intervals:
                # WP-2060: the modulus beside an angle the answer stage left
                # out of its covariance carries its profile interval, since its
                # esd assumes the angle sits on the direction.
                # After the stamp, which it never moves (no node, HEAD kept),
                # and before ``fit_end``, so the run ends when the result does
                from .strategy.parameter_interval import (
                    attach_stationary_intervals,
                )

                attach_stationary_intervals(self, data, cancel=cancel)
            if stream is not None:
                stream.emit("fit_end", status=self.result_.status,
                            rwp=self.result_.statistics.rwp,
                            gof=self.result_.statistics.gof,
                            node_id=self.result_.node_id, **report_cost(),
                            **stamp)
                if stream is not events:  # we created it from a path/callable
                    stream.close()
            if recorder is not None:
                # Not a projection of the stream, and so a second explicit call
                # site: ``fit_end`` hands a sink a data dict, while the
                # termination view needs the ``RefinementResult`` object. It
                # writes ``str(result)`` and never ``ref.summary()``, which
                # builds a whole FitReport (WP-1335).
                recorder.write_summary(self.result_)
            return self.result_
        except BaseException:
            # A telemetry directory must not turn a raised fit into a run that
            # merely looks abandoned. ``close`` applies a state only when
            # nothing has claimed one, so the ``cancelled`` a ``fit_end``
            # already recorded survives this.
            if recorder is not None:
                recorder.close("failed")
            raise
        finally:
            if recorder is not None:
                recorder.close()

    def _run_plan(self, plan, data, mode, table, two_theta_limits, tree, stream,
                  cancel, stage_results, diagnostics, *, sinks,
                  stage_reports: bool = False):
        """The stage loop of :meth:`fit`, split out so cancellation has one exit.

        Returns ``(model, outcome, guard, stage_results, diagnostics,
        answer_runaway, answer_significance, origins, answer_curves,
        width_rungs)``; raises
        :class:`RefinementCancelled` with the completed stages attached.  The guard returned is the **last** stage's,
        for the same reason :func:`_constraint_diagnostics` reads only that
        stage: earlier stages measured an intermediate state, and it is the
        answer-producing one whose Jacobian the result's identifiability
        evidence describes.  ``answer_runaway`` is that stage's
        ``CELL_RUNAWAY`` finding (``[]`` or one), for the same reason: it is
        what :func:`_build_result` withholds esds on, while ``diagnostics``
        carries every stage's.  ``answer_significance`` is that stage's
        :func:`_answer_significance` too (WP-1523), the vector its hold was
        decided on, which ``PHASE_UNCONSTRAINED`` quotes.  ``origins`` is
        ``(stage name, origin)`` per solve (``_StageHold.origins``), the
        origin restraint each ran with (WP-1912), which
        ``ORIGIN_FIXED_ON_POLAR_AXIS`` words.
        ``answer_curves`` is that stage's ``_StageHold.curves``, its frozen
        model at the answer, which :meth:`_final_compile` reads rather than
        evaluates again (WP-2354, C2).

        ``stage_reports`` appends one :class:`~rietx.report.StageReport` per
        completed stage to :attr:`stage_reports_`.  A cancelled run keeps the
        rungs of the stages that *did* complete, for the same reason
        :class:`~rietx.optimize.cancel.RefinementCancelled` carries them:
        the in-flight stage is abandoned, the ones before it happened.

        ``HIGH_CORRELATION`` findings are collected as the loop runs
        (``correlation_hits``) rather than extended straight into
        ``diagnostics`` like every other code: a persistently correlated pair
        fires on every stage that re-measures it, and ``_dedup_high_correlations``
        needs the per-stage attribution to say so.  ``stage_diagnostics`` itself
        — unfiltered, duplicates and all — still goes to :meth:`_stage_report`
        and the history node below: a trajectory rung and a replay both
        describe *that stage's* guard run, not the fit's final summary.

        ``BOUND_HIT`` is held back for a different reason (WP-1310, issue
        #231), and so is ``FLOOR_HIT``, its twin on a floor (WP-1929): it is
        not deduplicated but **discarded and re-taken**, because
        a bound hit is a statement about a *vector* rather than about a run.
        A staged plan exists to let an early stage absorb an error a later one
        corrects, so a parameter pressed onto its limit in stage 1 and back in
        the interior at convergence is the plan working.  Emitting that stage's
        finding on the final result says "``<path>`` refined to its bound" of a
        fit five orders of magnitude from it — measured on the repo's own
        ``make_lab6`` with a ±0.02° zero shift absorbing a 500 ppm cell error:
        ``zero_shift`` ends at 5.5e-07 with the cell recovered to 4.1565999
        against a truth of 4.15660, and the warning survived.  It cost two
        rounds of misdirected analysis on a real capillary fit.

        ``RESOLUTION_NOT_POSITIVE``, ``BISO_UNUSUALLY_LARGE`` and
        ``RESOLUTION_UNCONSTRAINED`` (WP-1311) are re-taken the same way.  Each
        reads one number off the values its stage landed on, so all three make
        the same kind of claim a bound hit does (``_REVISABLE_CODES`` carries
        the extra clause the third one needs, its free set being cumulative).  A
        plan whose later stages repair the resolution otherwise reports an
        earlier stage's collapse on an answer that is physical: measured on
        ``make_lab6`` from a schema-legal U, V, W with the quadratic negative
        across the scan, the five-stage ``mccusker_default`` converges at
        min Γ_G² = +0.084 deg² and carried four copies of the warning.

        The final guard is therefore the only one that speaks here, which is
        also what makes WP-1076's set-equality true rather than nearly true:
        ``RefinedParameter.at_bound`` has always been projected from
        ``guard.at_bounds`` of the **last** stage (see ``_build_result``),
        so before this the two surfaces of one bound test disagreed inside a
        single result — ``at_bound=False`` on the row, ``BOUND_HIT`` in the
        diagnostics, about the same parameter.  Every stage's own findings
        stay on its ``StageReport`` and its history node, where they describe
        the vector they were measured on.
        """
        model = outcome = guard = None
        # the declared stages and the closing one, with the schedule of each
        # (WP-2002, the sixth round's Q1 and Q2): the plan is the one authority
        # the table's paths, which the closing stage of a plan that fixes
        # replays its fixes over (WP-2208, ``staged.fixed_at_end``)
        stages = plan.run_stages(paths=[e.path for e in table.entries])
        ftols = plan.stage_ftols()
        shift_tols = plan.stage_shift_tols()
        # only the LM driver runs the test, so a trf stage records none
        # rather than a test that never ran (WP-2317 R6; WP-1076's rule)
        if self._solver != "lm":
            shift_tols = [None] * len(shift_tols)
        window_tols = plan.stage_window_tols()
        # and a bank's Lorentzian window tolerance, coarse in every declared
        # stage but the last (issue #193); _compile_for drops it on a 2θ scan
        lorentz_tols = plan.stage_lorentz_window_tols()
        # a dataclass validates nothing, so the plan's threshold is checked
        # where it is read, in the words its mirror uses (WP-2002, B1)
        phase_support_sigma = check_phase_support_sigma(plan.phase_support_sigma)
        correlation_hits: dict[tuple[str, frozenset],
                              list[tuple[str, Diagnostic]]] = {}
        answer_runaway: list[Diagnostic] = []
        #: the last stage's ``_StageHold.significance`` (WP-1523), which the
        #: result's ``PHASE_UNCONSTRAINED`` quotes
        answer_significance = None
        #: the last stage's ``_StageHold.curves`` (WP-2354, C2)
        answer_curves = None
        #: per moment path, the first stage that refined it with no magnetic
        #: width moving: (stage index and name, |m|, esd) (WP-1343)
        moment_held: dict[str, tuple] = {}
        #: per moment path, the last stage that refined it with a magnetic width
        #: moving: (stage index and name, |m|, esd, width values)
        moment_released: dict[str, tuple] = {}
        #: per stage, the columns it left free that could have moved a moment
        #: other than through a magnetic width, and each moving moment's driver
        stage_free: list[set[str]] = []
        stage_drivers: list[dict[str, tuple]] = []
        #: (stage name, origin restraint) per stage (WP-1912)
        origins: list[tuple[str, CompiledOrigin | None]] = []
        #: every other per-stage finding, keyed by what it is about: a later
        #: stage re-measuring the same paths replaces an earlier one's, which
        #: the closing stage does for every finding the last declared stage
        #: made (WP-2002).  Each stage's own list stays on its report and node.
        restated: dict[tuple, Diagnostic] = {}
        #: what an earlier stage of this fit left free (the aperture lift's
        #: gate, WP-1955)
        refined_before: set[str] = set()
        for k, (stage, ftol, shift_tol, window_tol, lorentz_tol) in enumerate(
                zip(stages, ftols, shift_tols, window_tols, lorentz_tols,
                    strict=True),
                start=1):
            with self._abandon_on_cancel(cancel, stage.name, stage_results, stream):
                model, outcome, guard, freed, hold = self._run_stage(
                    stage, data, mode, table, model, two_theta_limits,
                    plan.correlation_guard, events=stream, cancel=cancel,
                    stage_index=k, n_stages=len(stages), ftol=ftol,
                    shift_tol=shift_tol,
                    # still the previous stage's here: the support hold
                    # starts from that answer as well as the screen (WP-1523)
                    prior_significance=answer_significance,
                    phase_support_sigma=phase_support_sigma,
                    window_area_tol=window_tol,
                    lorentz_window_tol=lorentz_tol,
                    refined_before=frozenset(refined_before),
                    later_stages=tuple(stages[k:]))
            refined_before.update(table.free_paths)
            # WP-1343: each moment's rung at this boundary, kept for
            # ``RefinementResult.magnetic_width_rungs``.  Read off what moves
            # in the table, not off what this stage named: staging is
            # cumulative, so a width freed two stages ago still moves here,
            # and a width or a moment tied to a free row moves without being a
            # column.  An ordinary fit moves no moment and pays for the first
            # line alone, never for the physical-esd build.
            moving_now = table.moving_paths
            width_paths = sorted(q for q in moving_now
                                 if _MAGNETIC_WIDTH_PATH.match(q))
            moments = {q for q in moving_now if _is_modulus_path(q)}
            stage_free.append(_columns_beside_widths(table)
                              if moments or moment_held else set())
            stage_drivers.append(_drivers(table, outcome.theta, moments))
            if moments and (width_paths or not moments <= moment_held.keys()):
                vals = table.decode(outcome.theta)
                # ``discarded`` as in ``_refined_rows``, so a row's esd is the
                # one the result reports (WP-2230)
                esds = (table.stderr_physical(
                    outcome.theta, outcome.stderr_internal,
                    outcome.correlation, discarded=outcome.discarded_subspace)
                    if outcome.stderr_internal is not None else {})
                # ``abs``: the modulus is signed, and its sign is a domain
                # choice the powder cannot see
                rungs = {q: (abs(float(vals[q])), esds.get(q)) for q in moments}
                if width_paths:
                    widths = {q: (float(vals[q]), esds.get(q)) for q in width_paths}
                    # the *last* such stage is kept, so there is one row per
                    # moment in the result, not one per (moment, stage)
                    for q, rung in rungs.items():
                        moment_released[q] = (k, stage.name, *rung, widths)
                else:
                    # the *first* such stage is kept, the number a reader who
                    # stopped at the prescribed step 1 would have quoted
                    for q, rung in rungs.items():
                        moment_held.setdefault(q, (k, stage.name, *rung))
            stage_diagnostics = _guard_diagnostics(guard) + _covariance_diagnostics(
                stage.name, outcome, answer=k == len(stages))
            for d in stage_diagnostics:
                if d.code in ("HIGH_CORRELATION", "FLAT_DIRECTION"):
                    # keyed by code *and* pair: a flat pair fires both, and a
                    # key of the pair alone would let one evict the other
                    correlation_hits.setdefault(
                        (d.code, frozenset(d.where)), []).append((stage.name, d))
                elif d.code in _REVISABLE_CODES:
                    continue          # re-taken on the converged vector below
                else:
                    key = (d.code, tuple(d.where) or (d.message,))
                    restated.pop(key, None)
                    restated[key] = d
            runaway_diag = _cell_runaway_diagnostic(hold.cell_runaway, hold.cell_runaway_unresolved)
            # the last stage's alone survives the loop: an earlier stage's
            # reset is re-measured by every later one (staging is cumulative)
            answer_runaway = [] if runaway_diag is None else [runaway_diag]
            answer_significance = hold.significance
            answer_curves = hold.curves
            origins.extend((stage.name, o) for o in hold.origins)
            if runaway_diag is not None:
                diagnostics.append(runaway_diag)
                stage_diagnostics = stage_diagnostics + [runaway_diag]
            # every stage's own: a later stage refines from the start this one
            # kept, which says nothing about why this one stopped (WP-2048)
            stop_diag = _non_finite_diagnostic(stage.name, outcome)
            if stop_diag is not None:
                diagnostics.append(stop_diag)
                stage_diagnostics = stage_diagnostics + [stop_diag]
            stage_results.append(StageResult(
                name=stage.name, status=outcome.status, n_iterations=outcome.n_iterations,
                cost_initial=outcome.cost_initial, cost_final=outcome.cost_final,
                freed=freed,
                n_constraint_truncations=outcome.n_constraint_truncations,
                n_degenerate_cell_probes=outcome.n_degenerate_cell_probes,
                n_lapack_fallbacks=outcome.n_lapack_fallbacks,
                ftol=ftol,
                window_area_tol=_recorded_stage_window_tol(model, window_tol),
                shift_over_esd_tol=shift_tol,
                shift_over_esd=outcome.shift_over_esd,
                held=hold.held, released=hold.released,
                held_reach=hold.reach,
                scale_b_held=hold.scale_b_held,
                width_twins_held=hold.width_twins_held,
                moment_flat_axes=hold.moment_flat_axes,
                moment_turned=hold.moment_turned,
                blocked_by_hold=hold.blocked_by_hold,
                unknown_paths=hold.unknown_paths, fixed=hold.fixed,
                kept_by_setting=hold.kept_by_setting,
                fixed_by_mode=hold.fixed_by_mode,
                window_loss=hold.window_loss,
                window_refit_loss=hold.window_refit_loss,
                pawley_regrouped=hold.pawley_regrouped, rwp=hold.rwp,
                lebail_cycles_run=hold.lebail_run,
                lebail_settled=hold.lebail_settled,
                termination=outcome.termination or None,
                seeded=hold.seeded, tied=hold.tied,
                strain_start_moved=hold.strain_start_moved,
                cell_reset=hold.cell_reset, collapsed=hold.collapsed,
                # checked, trivially: one pattern has no elsewhere
                unreached_patterns={},
                moment_angle_tests=outcome.moment_angle_tests,
                # read off the model the stage ran on, never off the schedule
                lorentz_window_tol=getattr(model, "lorentz_window_tol", None),
            ))
            # an S esd this stage's solve left absent says why on the stage's
            # rung and node (WP-2317 R11).  Kept out of ``restated``: a later
            # stage measures the face again, and the answer's is added below
            stage_record = stage_diagnostics + _strain_face_diagnostics(
                stage.name, outcome, table)
            if stage_reports:
                t_report = time.perf_counter()
                self.stage_reports_.append(self._stage_report(
                    stage.name, plan, data, mode, table, model, outcome, guard,
                    stage_record, significance=hold.significance,
                    curves=hold.curves))
                self._stage_report_seconds += time.perf_counter() - t_report
            for sink in sinks:
                # live monitoring (viz.live.LiveSession): rewrite the snapshot
                sink.write_snapshot(model, table, outcome, stage.name)
            if tree is not None:
                self._write_back(table)
                self._record_free_paths(table)
                self._record(tree, NodeAction(
                    kind="stage", name=stage.name, turn_on=list(stage.turn_on),
                    turn_off=list(stage.turn_off),
                    max_iter=stage.max_iter, lebail_cycles=stage.lebail_cycles,
                    lebail_tol=stage.lebail_tol,
                    seed=stage.seed, strain_seed=stage.strain_seed,
                    restraint_weight_scale=stage.restraint_weight_scale,
                    # the tolerance this stage *ran* at, not the one it declared
                    # (Stage.ftol is None for every stage taking the plan's
                    # schedule), because a cherry-pick re-runs what happened
                    ftol=ftol, window_slack_deg=stage.window_slack_deg,
                    window_area_tol=_recorded_stage_window_tol(model, window_tol),
                    # the windows _run_stage compiled (WP-2317 R7), so a
                    # replay draws the model the stage solved
                    movement_slack=hold.movement_slack,
                    # and the plan's settings, for the same reason
                    # (WP-2002, B1; WP-2317)
                    phase_support_sigma=phase_support_sigma,
                    correlation_guard=plan.correlation_guard,
                    shift_over_esd_tol=shift_tol,
                    # the Lorentzian window tolerance the schedule handed the
                    # stage, so a cherry-pick compiles the same windows; None
                    # off a bank, where no schedule applies and a
                    # constant-wavelength node's api_call keeps its text
                    lorentz_window_tol=lorentz_tol if _is_tof(model) else None,
                    tie_axial_ratios=stage.tie_axial_ratios,
                ), model, table, outcome,
                    # how far the magnetic check reached is a fact of the data
                    # and the statement, so every step fitted to them says it,
                    # as ``run_stage``'s node does; a step drawn again checks
                    # nothing (WP-1990)
                    stage_record + [d for d in diagnostics
                                    if d.code in _MAGNETIC_REACH_CODES],
                    held_scales=_held_scale_phases(stage_results[-1]),
                    window_loss=stage_results[-1].window_loss, curves=hold.curves)
        diagnostics.extend(restated.values())
        # the converged vector's own findings, and nothing earlier: the same
        # ``guard`` object ``_build_result`` projects ``at_bound`` from
        if guard is not None:
            diagnostics.extend(d for d in _guard_diagnostics(guard)
                               if d.code in _REVISABLE_CODES)
        diagnostics.extend(_dedup_high_correlations(correlation_hits))
        width_rungs = _magnetic_width_rungs(moment_held, moment_released,
                                            stage_free, stage_drivers)
        return (model, outcome, guard, stage_results, diagnostics,
                answer_runaway, answer_significance, origins, answer_curves,
                width_rungs or None)

    def _final_compile(self, model: CompiledModel, table: ParameterTable,
                       outcome, data: PatternData, mode: Mode,
                       two_theta_limits, stage: Stage,
                       window_area_tol: float | None = None, *,
                       frozen: tuple[np.ndarray, np.ndarray] | None = None,
                       ) -> tuple[CompiledModel, list[Diagnostic],
                                  tuple[np.ndarray, np.ndarray] | None]:
        """A compile at the values a result returns, for the result (#272).

        A stage's compile froze its windows and FCJ node counts at the values
        the stage *started* from (root CLAUDE.md § Invariants), so when the
        last stage moves what sized them — λ, zero, the axial terms, the
        widths — the frozen model evaluated at the answer is not the model a
        reader rebuilds from ``result.parameters``: 1.38 % in χ² on the Si SRM
        640c acceptance fixture.  The result's ``y_calc``, statistics and every
        per-point residual are therefore measured here, on one more compile
        with the last stage's own discrete settings (moving set, c_w, window
        slack, and the closing stage's window area) and nothing else changed.  **What this does not move**: the
        solve, which ran on the frozen compile (on #272's two fixtures the
        minimum moved ≤ 0.0014 esd between the two, but a stage that carries
        its peaks past their windows can stop at a minimum the windows moved:
        9 % of χ² on the fluorapatite tutorial, WP-1986, recovered by one more
        stage, which is why a plan ends on a closing stage); the covariance and
        every esd, which stay those of that solve's Jacobian; the weights,
        which stay the solve's σ, so ``result.sigma`` is still a lookup of the
        σ the model used (WP-1309: a measured background widens σ at the scale
        a compile sees, and a fresh σ would re-weight a result whose esds did
        not); and the history
        node, which keeps its as-optimised metrics, so a node and the result
        it produced differ by what the frozen windows cut.  No finding says
        so (WP-2005): the result is the fresh figure, and
        ``StageResult.rwp`` keeps the frozen one.

        Le Bail intensities are carried by hkl, never re-partitioned.  A Pawley
        model is returned as it is: its intensity block and their esds belong
        to the solve and a compile does not carry them, so a Pawley result is
        still the frozen compile's.

        Returns the model to report from and a
        ``SITE_MULTIPLICITY_KEPT`` finding for each site whose returned
        coordinates a fresh compile would count at another multiplicity: this
        compile keeps the solve's orbit split, so the gap is never one of
        composition (WP-2052).

        The third element returned is the reported model's
        ``(y_calc, y_bkg)`` at the answer, which :func:`_build_result` reads
        (WP-2354, C2).  A Pawley model is the frozen one, so its curves are
        ``frozen``, the last stage's own (``_StageHold.curves``).
        """
        if model.pawley is not None:
            # the block's esds live on the solved model, and a fresh compile
            # would reseed it: a Pawley phase beside Rietveld ones too (WP-2321)
            return model, [], frozen
        fresh = _compile_for(
            self.structure, self.instrument, data, mode=mode,
            limits=two_theta_limits,
            moving_paths=set(table.moving_paths),
            restraint_weight_scale=stage.restraint_weight_scale,
            window_slack=stage.window_slack_deg,
            window_area_tol=recorded_window_tol(window_area_tol),
            # and the solve's orbit split: the fit's own compiles all used it,
            # and a fresh one would halve a site the last stage left on a
            # mirror (WP-2052).  Its fresh reading is reported, never used.
            orbit_split=orbit_split_of(model),
            # a bank's Lorentzian windows at the answer tolerance whatever the
            # stage ran at: a result is never measured on coarse windows
            # (issue #193, the diagnostic-tense condition)
            lorentz_window_tol=None)
        # and the solve's moment frames, never the fresh compile's: this one is
        # built at the fitted cell, so a last stage that moved an angle would
        # otherwise read the refined moment DOFs in a frame they were never
        # refined in, and ``y_calc`` would describe a third moment (#598)
        table.push_moment_frames(fresh)
        # the solve's weights, never the fresh compile's: a measured
        # background widens σ at the scale a compile sees (WP-1309), so a last
        # stage that moved that scale would re-weight here, and the result
        # would divide by a σ its χ², esds and solve never used
        fresh.sigma = model.sigma
        # and the solve's origin rows (WP-1912), for the same reason: the
        # reported covariance was read with them, so the model reported from
        # carries the block it was read with
        fresh.origin = model.origin
        if mode == "lebail":
            _carry_lebail(model, fresh)
        values = table.decode(outcome.theta)
        curves = fresh.evaluate_with_background(values)
        # read off the compile the result is measured on (WP-2052)
        kept = (_multiplicity_kept_diagnostics(self.structure,
                                               orbit_split_of(fresh))
                if mode == "rietveld" else [])
        return fresh, kept, curves

    def _stage_report(self, name, plan, data, mode, table, model, outcome,
                      guard, stage_diagnostics, *, significance=None,
                      curves=None) -> StageReport:
        """One trajectory rung: the report at this stage's end (WP-1058).

        The result it reads is transient — built here from the state the stage
        landed on and thrown away — because a rung delivers *statements*, not
        the curves and per-parameter blocks a result carries.  Two choices in
        the arguments are load-bearing:

        **The veto sees the whole plan**, not the stages run so far, so a rung
        answers "what will this plan still not fix?" rather than "what is not
        free yet".  That is what leaves ``refine_sample_displacement`` standing
        at 0.997 on the WP-1053 E2 fixture while the zero and cell suggestions
        beside it are marked as the plan's own later stages.

        **The diagnostics are this stage's**, not the run's accumulated list:
        a rung describes a state, and a guard that fired two stages ago is
        already carried on the result the caller gets back.

        ``curves`` is the stage's own evaluation at its answer
        (``_StageHold.curves``), read rather than repeated (WP-2354, C2).
        """
        from .report import build_report

        result = _build_result(
            model, table, outcome.theta, mode=mode, status=outcome.status,
            stage_results=[], diagnostics=list(stage_diagnostics),
            structure=self.structure, stderr_internal=outcome.stderr_internal,
            background_esd=outcome.background_esd,
            esd_inflation=outcome.esd_inflation,
            correlation=outcome.correlation,
            discarded=outcome.discarded_subspace, backend=self._backend,
            solver=self._solver, mu_r_source=self._mu_r_source,
            mu_r_skipped=self._mu_r_skipped, guard=guard,
            max_shift_over_esd=outcome.max_shift_over_esd,
            significance=significance,
            phase_support_sigma=plan.phase_support_sigma, with_geometry=False,
            curves=curves)
        # the stage's own covariance, so a moment pair on a discarded
        # direction folds here as it does in ``report()`` (WP-2230)
        covariance = (result, table, outcome.theta, outcome.stderr_internal,
                      outcome.correlation, outcome.discarded_subspace)
        report = build_report(result, model=model,
                              values=table.decode(outcome.theta), plan=plan,
                              structure=self.structure, instrument=self.instrument,
                              free_paths=list(table.free_paths),
                              covariance=covariance)
        return report.for_stage(name)

    def _retry_specimen_absorption(self) -> None:
        """Estimate µR or µt again where construction could not: an edit may
        have given a cell-only phase its atoms since."""
        if self._mu_r_skipped is not None:
            self._mu_r_source, self._mu_r_skipped = _resolve_specimen_absorption(
                self.structure, self.instrument)

    @_one_call
    def run_stage(self, data: PatternData, stage: Stage, *,
                  mode: Mode | None = None,
                  two_theta_limits: tuple[float, float] | None = None,
                  correlation_guard: float = CORRELATION_GUARD,
                  phase_support_sigma: float | None = PHASE_SUPPORT_SIGMA,
                  window_area_tol: float | None = None,
                  shift_over_esd_tol: float | None = SHIFT_OVER_ESD_TOL,
                  events=None, cancel=None, telemetry=None,
                  label: str | None = None) -> RefinementResult:
        """Run a single stage from the current state, recording a child node.

        This is the incremental verb: after ``checkout``, it continues down a
        new branch.  (``fit`` is the other verb — it resets the free set and
        runs a whole plan from wherever the working state currently is.)

        ``two_theta_limits`` is :meth:`fit`'s range, in the pattern's own
        abscissa unit (degrees 2θ on a scan, µs on a time-of-flight bank);
        ``None`` reuses the last call's.

        ``events``, ``cancel``, ``telemetry`` and ``label`` mean exactly what
        they mean on :meth:`fit`, and are here for the same reason the GUI
        exists:
        interactive single-stage work was the one path with no telemetry at all,
        so a client driving stages one at a time was blind to a run it had
        started.  One stage is one run here — a caller driving five stages in a
        row records five, each with its own directory and its own picture, which
        is the honest shape when nothing in the package knows they were meant as
        one job.

        ``correlation_guard`` and ``phase_support_sigma`` are the two plan
        settings a stage reads, taken here as keywords because there is no plan:
        ``RefinementPlan.phase_support_sigma`` says what the second does, and
        ``None`` switches the significance test off for this stage; a phase with no
        line in range is still held, scale included (WP-2002, B1; WP-1958).
        A project's ``run_stage`` passes its stored plan's.

        ``window_area_tol`` is the fraction of each peak's area this stage's
        windows may drop.  ``None`` is ``forward.WINDOW_AREA_TOL``, the
        declared stages' 2 %, which a default fit measures its answer at since
        the closing stage went off by default (WP-2222; until then it was
        ``schemas.plan.CLOSING_WINDOW_TOL``, WP-2002's seventh round's Q1).
        Pass ``CLOSING_WINDOW_TOL`` for an answer computed on near-complete
        tails, at about 1.5-2× the stage's time.  :meth:`cherry_pick` passes a
        recorded node's.  The stage's ``window_area_tol`` records the fraction
        it ran at.

        ``shift_over_esd_tol`` is where the stage stops, as a plan's last
        stage does (``RefinementPlan.shift_over_esd_tol``, WP-2317 R6): at the
        first point where no free parameter's undamped shift reaches that
        fraction of its esd.  A stage run by hand is its own answer, so it
        takes the plan's default.  A stage declaring its own ``ftol`` stops on
        that alone, and ``None`` stops on the solver's 1e-9.  The stage's
        ``shift_over_esd_tol`` records which it ran.

        On a time-of-flight bank the stage's own ``Stage.lorentz_window_tol``
        sizes the Lorentzian component of its windows; ``None`` is the answer
        tolerance, ``forward_tof.TOF_WINDOW_AREA_TOL``, for the same reason
        (issue #193).  ``StageResult.lorentz_window_tol`` records what it ran
        at.
        """
        _refuse_read_only(self._read_only, "run_stage")
        if mode is not None:
            check_mode(mode)
        _refuse_without_phases(self.structure, "run_stage")
        _refuse_without_atoms(self.structure, mode or self._mode, "run_stage()")
        self._retry_specimen_absorption()
        phase_support_sigma = check_phase_support_sigma(phase_support_sigma)
        shift_over_esd_tol = check_shift_over_esd_tol(shift_over_esd_tol)
        # a stage's own ftol replaces the test, and trf has no test to run
        if stage.ftol is not None or self._solver != "lm":
            shift_over_esd_tol = None
        if window_area_tol is not None:
            try:
                window_area_tol = check_closing_window_tol(window_area_tol)
            except ValueError:
                raise ValueError(
                    f"window_area_tol is the fraction of each peak's area this "
                    f"stage's windows may drop, a number strictly between 0 and 1, "
                    f"or None for the default; got {window_area_tol!r}") from None
        else:
            window_area_tol = WINDOW_AREA_TOL
        require_matched_axis(data, "Refinement.run_stage()",
                             instrument=self.instrument)
        require_intensity_basis(data, "Refinement.run_stage()")
        mode = mode or self._mode
        ttl = two_theta_limits if two_theta_limits is not None else self._two_theta_limits
        require_counts(data, "Refinement.run_stage()", two_theta_limits=ttl)
        self._before_write()
        self._check_magnetic_reach(data, ttl, "Refinement.run_stage()")
        self._mode = mode
        self._two_theta_limits = ttl
        # the trajectory belongs to the last *fit*: one stage on top of it
        # leaves rungs that describe states this one no longer stands on
        self.stage_reports_ = []
        tree = self._ensure_history(data)
        stream = as_event_stream(events)
        recorder = runs.attach(stream, events, telemetry=telemetry,
                               project_hint=self._project_hint(), label=label)
        if recorder is not None and stream is None:
            stream = recorder
        cancel = runs.attach_cancel(runs.recorder_of(stream), cancel)   # WP-1405
        sinks = _snapshot_sinks(stream, events, recorder)

        owns_split = False
        claim = None
        try:
            claim = self._hold_project()
            owns_split = self._decide_orbit_split()
            table = self._prepare_table(restore=True)
            check_origin_ties(table)   # before the stage writes (WP-2029)
            stage, wavelength_note, tube_wavelength = settle_stage(
                stage, table, self.instrument)
            if mode == "rietveld":
                _refuse_rows_on_held_values(self.structure, table,
                                            phase_modes(self.structure, mode), [stage])
            stale_since = _anti_bump_start_phases(self.structure, mode)
            # the constructed (or last-edited) λ, not the value the previous stage
            # left behind: a second λ-freeing stage reports cumulatively, matching
            # the joint path, rather than a delta from its own predecessor (WP-1134).
            # Copied, never aliased (see fit's call site) — the snapshot stays the
            # construction fact whatever a reader does with the list it is handed.
            declared_wavelengths = list(self._declared_wavelengths)
            order = _fixed_literal_diagnostics([stage], table, self._ties)
            order += _site_glob_diagnostics([stage], table, self._ties)
            try:
                with self._abandon_on_cancel(cancel, stage.name, [], stream):
                    model, outcome, guard, freed, hold = self._run_stage(
                        stage, data, mode, table, self._model, ttl, correlation_guard,
                        events=stream, cancel=cancel,
                        # no plan here, so no notion of an intermediate stage: one
                        # stage run on its own is the state the caller is asking
                        # for, and it takes its own ftol or the solver default
                        ftol=stage.ftol, shift_tol=shift_over_esd_tol,
                        phase_support_sigma=phase_support_sigma,
                        window_area_tol=window_area_tol,
                        # — and a bank's own Lorentzian window tolerance, or
                        # the answer tolerance (issue #193)
                        lorentz_window_tol=stage.lorentz_window_tol)
            finally:
                if (stream is not None and stream is not events
                        and stream is not recorder):
                    # ...and never the recorder, whose lifetime is the whole
                    # verb.  Closing it here wrote the run's terminal state
                    # before the result existed, so a stage that raised on the
                    # way out — or was cancelled, which reaches here with no
                    # ``fit_end`` to say so — recorded itself ``done``.
                    stream.close()  # we created it from a path/callable
            diagnostics = (self._drain_twin_findings() + self._drain_reach_findings()
                           + _model_diagnostics(self.structure, self.instrument, mode)
                           + order + _guard_diagnostics(guard))
            diagnostics.extend(_covariance_diagnostics(stage.name, outcome,
                                                       answer=True))
            diagnostics.extend(_constraint_diagnostics(stage.name, outcome,
                                                       _rows_held(guard)))
            diagnostics.extend(_strain_face_diagnostics(stage.name, outcome, table))
            diagnostics.extend(_degenerate_cell_diagnostics(
                [(stage.name, outcome.n_degenerate_cell_probes)]))
            runaway_diag = _cell_runaway_diagnostic(hold.cell_runaway, hold.cell_runaway_unresolved)
            if runaway_diag is not None:
                diagnostics.append(runaway_diag)
            stop_diag = _non_finite_diagnostic(stage.name, outcome)
            if stop_diag is not None:
                diagnostics.append(stop_diag)

            self._model = model
            self._write_back(table)
            self._record_free_paths(table)

            stage_result = StageResult(
                name=stage.name, status=outcome.status, n_iterations=outcome.n_iterations,
                cost_initial=outcome.cost_initial, cost_final=outcome.cost_final,
                freed=freed,
                n_constraint_truncations=outcome.n_constraint_truncations,
                n_degenerate_cell_probes=outcome.n_degenerate_cell_probes,
                n_lapack_fallbacks=outcome.n_lapack_fallbacks,
                ftol=stage.ftol,
                window_area_tol=_recorded_stage_window_tol(model, window_area_tol),
                shift_over_esd_tol=shift_over_esd_tol,
                shift_over_esd=outcome.shift_over_esd,
                held=hold.held, released=hold.released,
                held_reach=hold.reach,
                scale_b_held=hold.scale_b_held,
                width_twins_held=hold.width_twins_held,
                moment_flat_axes=hold.moment_flat_axes,
                moment_turned=hold.moment_turned,
                blocked_by_hold=hold.blocked_by_hold,
                unknown_paths=hold.unknown_paths, fixed=hold.fixed, unreached_patterns={},
                kept_by_setting=hold.kept_by_setting,
                fixed_by_mode=hold.fixed_by_mode,
                window_loss=hold.window_loss,
                window_refit_loss=hold.window_refit_loss,
                pawley_regrouped=hold.pawley_regrouped, rwp=hold.rwp,
                lebail_cycles_run=hold.lebail_run,
                lebail_settled=hold.lebail_settled,
                termination=outcome.termination or None,
                seeded=hold.seeded, tied=hold.tied, cell_reset=hold.cell_reset,
                strain_start_moved=hold.strain_start_moved,
                collapsed=hold.collapsed,
                moment_angle_tests=outcome.moment_angle_tests,
                # read off the model the stage ran on, never off the stage
                lorentz_window_tol=getattr(model, "lorentz_window_tol", None))
            # after the StageResult rather than beside the other two extends
            # above, because this one reads the record it has just built; and
            # before the node, so the node carries what the result carries
            diagnostics.extend(_hold_diagnostics(
                [stage_result], {*table.origin_holds, *tube_wavelength}))
            if wavelength_note is not None:
                diagnostics.append(wavelength_note)
            diagnostics.extend(_unknown_path_diagnostics(
                [stage_result], [e.path for e in table.entries], self.instrument,
                fixes=_fix_only_globs([stage])))
            diagnostics.extend(_answer_diagnostics(
                model, table, self.structure, [stage_result],
                origins=[(stage.name, o) for o in hold.origins],
                since=stale_since))

            # before the node is recorded, which is where `_run_plan` writes it
            # too; the two call sites must not disagree about when a stage's
            # picture appears.  The orders are independent anyway: a watcher reads
            # this directory, and the node goes to the project's history.  A caller
            # driving one stage at a time — report/apply.py's recipes, the GUI's
            # stage verb — used to get events and no picture at all, because this
            # call site did not exist.
            for sink in sinks:
                sink.write_snapshot(model, table, outcome, stage.name)

            if tree is not None:
                self._record(tree, NodeAction(
                    kind="stage", name=stage.name, turn_on=list(stage.turn_on),
                    turn_off=list(stage.turn_off),
                    max_iter=stage.max_iter, lebail_cycles=stage.lebail_cycles,
                    lebail_tol=stage.lebail_tol,
                    seed=stage.seed, strain_seed=stage.strain_seed,
                    restraint_weight_scale=stage.restraint_weight_scale,
                    ftol=stage.ftol, window_slack_deg=stage.window_slack_deg,
                    window_area_tol=_recorded_stage_window_tol(
                        model, window_area_tol),
                    phase_support_sigma=phase_support_sigma,
                    correlation_guard=correlation_guard,
                    shift_over_esd_tol=shift_over_esd_tol,
                    lorentz_window_tol=(stage.lorentz_window_tol
                                        if _is_tof(model) else None),
                    tie_axial_ratios=stage.tie_axial_ratios,
                ), model, table, outcome, diagnostics,
                    held_scales=_held_scale_phases(stage_result),
                    window_loss=stage_result.window_loss, curves=hold.curves)

            # after the node, which keeps its as-optimised metrics: the result
            # is measured on a compile at the values it returns (#272)
            model, recompiled, curves = self._final_compile(
                model, table, outcome, data, mode, ttl, stage, window_area_tol,
                frozen=hold.curves)
            diagnostics = diagnostics + recompiled
            self._model = model
            self._fit_cut = _compile_cut(model)

            if self._statistics_only:
                # a profile refit reads the statistics alone (``_ProfileRefit``,
                # WP-2354 C1a).  The rows are built only for their esds, which
                # a whole run writes onto the models, so a node the next refit
                # records holds what it held before
                stats, _, _ = _answer_statistics(
                    model, table, table.decode(outcome.theta), curves,
                    outcome.max_shift_over_esd)
                rows, _ = _refined_rows(
                    table, outcome.theta, guard=guard, diagnostics=diagnostics,
                    stderr_internal=outcome.stderr_internal,
                    correlation=outcome.correlation,
                    discarded=outcome.discarded_subspace,
                    esd_inflation=outcome.esd_inflation, cell_runaway=None)
                # no result describes these values, so none is kept
                self.result_ = self._answer_covariance = self._answer = None
            else:
                self.result_ = _build_result(
                    model, table, outcome.theta, mode=mode, status=outcome.status,
                    stage_results=[stage_result], diagnostics=diagnostics,
                    structure=self.structure,
                    stderr_internal=outcome.stderr_internal,
                    background_esd=outcome.background_esd,
                    esd_inflation=outcome.esd_inflation,
                    correlation=outcome.correlation,
                    discarded=outcome.discarded_subspace, backend=self._backend,
                    solver=self._solver,
                    mu_r_source=self._mu_r_source, mu_r_skipped=self._mu_r_skipped,
                    guard=guard, max_shift_over_esd=outcome.max_shift_over_esd,
                    declared_wavelengths=declared_wavelengths,
                    significance=hold.significance,
                    phase_support_sigma=phase_support_sigma, curves=curves)
                self.result_.fit_range = _fit_range(
                    data, ttl, model, table.decode(outcome.theta), self.result_,
                    self.structure)
                rows = self.result_.parameters
            # beside result_, never at entry: a call that is cancelled or fails
            # leaves the previous result and the pattern it was fitted to
            self._fit_pattern = data
            self._plan_settings = {"correlation_guard": correlation_guard,
                                   "phase_support_sigma": phase_support_sigma,
                                   "window_area_tol": window_area_tol,
                                   "shift_over_esd_tol": shift_over_esd_tol}
            _apply_esds(table, rows, self.structure, self.instrument)
            if self._statistics_only:
                return _ProfileRefit(
                    status=outcome.status, statistics=stats,
                    stages=[stage_result],
                    node_id=self._head_id if tree is not None else None)
            self._answer_covariance = (self.result_, table, outcome.theta,
                                       outcome.stderr_internal,
                                       outcome.correlation,
                                       outcome.discarded_subspace)
            self._answer = self._freeze_answer()
            self._stamp(self.result_, tree)
            if self._auto_support:
                # ``fit``'s rule (#1692), on this stage's own record
                from .strategy.cosited_support import attach_position_support

                attach_position_support(self, data, cancel=cancel)
            if self._auto_intervals:
                # ``fit``'s rule (WP-2060), on this stage's own record
                from .strategy.parameter_interval import (
                    attach_stationary_intervals,
                )

                attach_stationary_intervals(self, data, cancel=cancel)
            if recorder is not None:
                recorder.write_summary(self.result_)
            return self.result_
        except RefinementCancelled:
            # before the generic handler: an abandoned stage is not a failure,
            # and this verb emits no ``fit_end`` for the recorder to read it off
            if recorder is not None:
                recorder.close("cancelled")
            raise
        except BaseException:
            if recorder is not None:
                recorder.close("failed")
            raise
        finally:
            if owns_split:
                self._orbit_split = None
            if claim is not None:
                _writer.release(claim)
            if recorder is not None:
                recorder.close()

    def _stamp(self, result: RefinementResult, tree: RefinementTree | None) -> None:
        if tree is not None:
            result.node_id = self._head_id
            result.tree_id = tree.header.tree_id

    # ------------------------------------------------------------------
    def evaluate(self, data: PatternData, *, mode: Mode | None = None,
                 two_theta_limits: tuple[float, float] | None = None
                 ) -> RefinementResult:
        """The result a fit would report at the current values, without a fit.

        The statistics, ``y_calc``, ``y_background``, the ticks and the
        diagnostics of the model as it stands, as the
        :class:`~rietx.schemas.results.RefinementResult` a fit returns, with
        nothing refined: ``n_free_parameters`` is 0 under Rietveld, no row
        carries an esd, and every structural and instrument value is the one
        the models hold (WP-1947, issue #890).

        **It is the empty stage, run where the caller cannot see it.**
        ``fit(data, plan=RefinementPlan(stages=[Stage("evaluate", [])]))``
        evaluated without moving anything and nothing documented it; it also
        wrote history nodes and a run directory, and replaced ``result_``.
        This runs that same plan on a private working tree carrying this one's
        declarations (:meth:`_trial`, history-free, ``telemetry=False``), so
        the answer is the empty-stage fit's by construction, and this
        refinement's values, history, ``result_`` and compiled model are left
        as they were.  ``mode`` defaults to this refinement's own, the last
        fit's (``"rietveld"`` before one), so a Le Bail refinement is read in
        Le Bail; ``two_theta_limits`` likewise defaults to the last fit's, as
        :meth:`run_stage` and :meth:`suggest` read it (the whole pattern before
        a fit, or after one that had none), so a fitted refinement is
        evaluated over the range it was fitted on and the statistics are
        comparable with its own.  Pass the pattern's own ends to evaluate the
        whole of it after a restricted fit.

        **Under Le Bail and Pawley the intensities are still extracted**, at
        the current cell and profile, because they are not computed from a
        structure: the result is the extraction at the start values, which is
        what a statistic in those modes is measured against.  Under Pawley the
        intensity block is therefore free and ``n_free_parameters`` counts it.

        In Rietveld mode a phase that states a cell and no atoms is refused, as
        a fit refuses it; :meth:`reflection_table` lists its positions.

        :meth:`predict` is the cheaper call when only the curve is wanted: one
        compile, no statistics, and no extraction.

        **It records no run directory, though it runs a fit internally.** An
        evaluation is not a fit (WP-1947), as :meth:`predict` is not one, and
        a run directory for each call would only feed retention in a loop
        that evaluates many times.
        """
        if mode is not None:
            check_mode(mode)
        require_two_theta(data, "Refinement.evaluate()", instrument=self.instrument)
        _refuse_without_phases(self.structure, "evaluate")
        _refuse_without_atoms(self.structure, mode or self._mode, "evaluate()")
        return self._evaluated(data, mode, two_theta_limits).result_

    def _evaluated(self, data: PatternData, mode: Mode | None,
                   two_theta_limits: tuple[float, float] | None) -> "Refinement":
        """A private trial that has run the empty stage on ``data``.

        The one route :meth:`evaluate` and ``reflection_table(data)`` share,
        so the result and the rows are the same evaluation's.  Unset, the
        mode and the limits are this refinement's own, the last fit's.
        """
        trial = self._trial(record=False)
        # it frees nothing, so no setting is asked of it
        trial._evaluating = True
        trial.fit(data, mode=mode or self._mode,
                  two_theta_limits=(two_theta_limits if two_theta_limits is not None
                                    else self._two_theta_limits),
                  plan=RefinementPlan(stages=[Stage("evaluate", [])]),
                  telemetry=False)
        return trial

    def predict(self, two_theta=None) -> np.ndarray:
        """Evaluate ``y_calc`` at the current parameters, without a fit.

        With a grid — an array of 2θ values, or a
        :class:`~rietx.PatternData` whose 2θ column is used — this compiles a
        fresh model on it and evaluates.  With no argument it evaluates on the
        grid the last fit ran on, which is the one form that needs a fit to
        have happened: nothing else supplies a grid.  That form evaluates the
        last result's answer on that result's model, so a later fit that is
        cancelled, keeping its completed stages, does not move it (WP-1421).

        **The bare array is read on the instrument's own axis.**  The parameter
        keeps its 2θ name, and against a ``neutron_tof`` instrument the numbers
        in it are flight times in microseconds — the axis is a property of the
        instrument here, because a bare array declares nothing.  Passing a
        :class:`~rietx.PatternData` is the unambiguous form: it carries its own
        axis, and a pair whose two halves disagree is refused by name.  On a
        bank it carries its ``intensity_basis`` too, which decides whether the
        channel width W(T) multiplies the curve; a bare array takes the basis
        of the pattern the last fit ran on, and before a fit is refused by
        name (:func:`~rietx.schemas.pattern.require_intensity_basis`): pass a
        :class:`~rietx.PatternData` that declares one.

        **It does not require a fit** (WP-1110 item 6).  Until then it did, and
        the refusal was ``RuntimeError: call fit() first`` on both forms, which
        is why an agent wanting y_calc at known parameters to redraw a figure
        ended up calling ``set_values(...)`` and then *re-refining* a one-stage
        plan as a "replot".  Evaluating a model is not refining it; the
        parameters are read off the structure and instrument as they stand,
        whether a fit put them there, ``set_values`` did, or they were typed.

        Le Bail and Pawley are the exception that proves it, and they say so:
        their per-hkl intensities live outside θ and are produced by a fit, so
        a fresh grid carries them over from the fitted model by hkl and there
        is nothing to carry before one exists.  A phase that states a cell and
        no atoms has none in Rietveld mode either, and is refused, naming it.

        **After a fit, both forms draw the fit's own curve.**  ``predict()``
        evaluates the model the result was measured on, a compile at the
        answer (#272, WP-1421), so it returns ``RefinementResult.y_calc``.  A
        grid compiles at the fit's peak cut: the ``window_area_tol`` and
        ``window_slack_deg`` of the last stage at or above the working state
        in the history, as the GUI preview reads them, or of the last fit
        without a history (WP-2235).  An edit such as ``set_values`` keeps
        that cut.  So ``predict(result.two_theta)`` returns ``y_calc`` bit for
        bit too.  The
        exception is a site the fit left on a special position
        (``SITE_MULTIPLICITY_KEPT``).  ``y_calc`` keeps the solve's orbit
        count there, and a grid counts the orbit afresh (WP-2052).  At
        ``compile_model``'s default cut instead, that grid differs from
        ``y_calc`` on all 5751 channels of the fluorapatite tutorial under
        ``mccusker_default``, by up to 1.4e-3 of the strongest peak.

        **The free set reaches the curve in one case** (#774).  With both
        axial-divergence ratios at exactly zero and either refined, the
        compile sizes the peak windows as if each were
        ``forward.AXIAL_SIZING_FLOOR``, so that a stage starting from zero
        has a derivative to follow; held at zero, the asymmetry is off and
        the windows are not widened.  The two curves differ by up to 4.8e-5
        of the strongest peak (the issue's rutile reproducer, 2026-10-25).
        Every positive value is sized by value alone.

        An object that has not been fitted compiles a grid at
        ``compile_model``'s default cut, ``CLOSING_WINDOW_TOL`` (WP-2002, the
        seventh round's Q1), so a synthetic pattern carries near-complete
        tails.  A default fit measures its answer at the declared stages'
        ``forward.WINDOW_AREA_TOL`` since the closing stage went off by default
        (WP-2222).  So a never-fitted twin carrying the fitted models returns
        the default-cut array, and differs from the fitted object by the tails.
        ``compile_model(...,
        window_area_tol=recorded_window_tol(result.stages[-1].window_area_tol))``
        rebuilds a fit's curve from its record alone.

        A moment's ion always states its oxidation state (``"Mn3+"``, or
        ``"Mn0"`` for the neutral atom): a bare ``Moment(ion="Mn")`` is
        refused when the phase is built, so no predicted magnetic intensity
        rests on an assumed ion.
        """
        table = ParameterTable(self.structure, self.instrument)
        if two_theta is None:
            if self._model is None and not self._have_answer():
                raise RuntimeError(
                    "predict() with no grid evaluates on the grid the last fit "
                    "ran on, and this Refinement has not been fitted. Pass the "
                    "pattern (or a 2θ array) to evaluate the model as it "
                    "stands: ref.predict(data).")
            if self._answer is not None:
                # the answer frozen with the result, never the live models: a
                # later cancelled fit keeps its completed stages and this
                # result, as in report() (WP-1421)
                return self._model.evaluate(self._answer["values"])
            # the fitted model reads the moment DOFs in the last stage's frames
            table.pull_moment_frames(self._model)
            return self._model.evaluate(table.decode(table.x0()))
        # What a bank's channels hold travels with the grid: a counts bank's
        # Bragg sum carries W(T), a slope in flight time, so a grid rebuilt
        # without it would not reproduce ``y_calc`` (#1548 review, item 11).
        # From the pattern passed when there is one; for a bare array, from
        # the model the last fit compiled, the pattern it ran on.
        basis = getattr(self._model, "intensity_basis", None)
        if isinstance(two_theta, PatternData):
            require_matched_axis(two_theta, "Refinement.predict()",
                                 instrument=self.instrument)
            require_intensity_basis(two_theta, "Refinement.predict()")
            basis = two_theta.intensity_basis
            two_theta = two_theta.x()
        tt = np.asarray(two_theta, dtype=np.float64)
        # A bare array carries no axis, so the instrument decides which field
        # it lands in — the dummy grid must be a *time-of-flight* pattern for a
        # bank, or the compile refuses its own instrument.
        tof_grid = self.instrument.source.kind == "neutron_tof"
        grid = PatternData(
            two_theta=None if tof_grid else tt.tolist(),
            tof=tt.tolist() if tof_grid else None,
            intensity=[0.0] * len(tt),
            intensity_basis=basis if tof_grid else None)
        # a bare flight-time array before any fit has no basis to take: refused
        # here, naming this door, rather than at the compiler's
        require_intensity_basis(
            grid, "Refinement.predict() on a bare flight-time array with no "
                  "fitted pattern to take a basis from")
        mode = self._mode
        _refuse_without_atoms(self.structure, mode, "predict()")
        structure_free = _frees_intensities(phase_modes(self.structure, mode))
        if structure_free and self._model is None and not self._have_answer():
            raise RuntimeError(
                f"{mode} intensities are extracted by a fit, not computed from "
                "the structure, so there is nothing to evaluate before one has "
                "run. Fit first, or predict in rietveld mode."
                if mode != "rietveld" else
                "a phase with intensities='pawley' has its intensities from a "
                "fit, not from its structure, so there is nothing to evaluate "
                "before one has run. Fit first.")
        # the fit's own peak cut, so a grid draws the fit's curve (WP-2235,
        # ruling A); before any fit, compile_model's default
        # (_compile_for spells the slack axis-neutrally: degrees on a 2θ scan,
        # microseconds on a bank, as a stage's own compile passes it)
        cut = self._peak_cut()
        if "window_slack_deg" in cut:
            cut["window_slack"] = cut.pop("window_slack_deg")
        model = _compile_for(self.structure, self.instrument, grid,
                             mode=mode, moving_paths=set(table.moving_paths),
                             **cut)
        if structure_free:
            _carry_lebail(self._model, model)
        return model.evaluate(table.decode(table.x0()))

    def background(self, two_theta=None) -> np.ndarray:
        """The background alone at the current parameters, without a fit.

        :meth:`predict`'s twin over
        :meth:`~rietx.model.forward.CompiledModel.background`, the one
        authority every background curve in the package reads (the linear
        block, a measured background, declared background peaks), and with
        :meth:`predict`'s two forms (WP-1947, issue #894).  With a grid, an
        array of 2θ values or a :class:`~rietx.PatternData`, it compiles the
        models as they stand on that grid; with none it is the last fit's
        answer on that fit's model, which is ``result_.y_background``.

        Nothing is written or replaced.  It replaces two workarounds: setting
        the phase scales to zero and predicting, which writes ``set_value``
        nodes and drops ``result_``; and predicting a phase-free twin,
        ``Refinement(Structure(phases=[]), ref.instrument).predict(data)``,
        which this equals.
        """
        table = ParameterTable(self.structure, self.instrument)
        if two_theta is None:
            if self._model is None and not self._have_answer():
                raise RuntimeError(
                    "background() with no grid reads the grid the last fit "
                    "ran on, and this Refinement has not been fitted. Pass "
                    "the pattern (or a 2θ array) to evaluate the background "
                    "as it stands: ref.background(data).")
            if self._answer is not None:
                # the answer frozen with the result, as predict() reads it
                return self._model.background(self._answer["values"])
            table.pull_moment_frames(self._model)
            return self._model.background(table.decode(table.x0()))
        if isinstance(two_theta, PatternData):
            require_two_theta(two_theta, "Refinement.background()",
                              instrument=self.instrument)
            two_theta = two_theta.two_theta
        tt = np.asarray(two_theta, dtype=np.float64)
        grid = PatternData(two_theta=tt.tolist(), intensity=[0.0] * len(tt))
        model = compile_model(self.structure, self.instrument, grid,
                              mode=self._mode,
                              moving_paths=set(table.moving_paths))
        return model.background(table.decode(table.x0()))

    def qpa(self, data: PatternData, *, scale_cov=None) -> QuantitativePhaseAnalysis:
        """Weight fractions at the parameter values this object holds, with no fit.

        The route for "QPA at my values" (WP-2073, named by the maintainer
        2026-11-17): after :meth:`set_values`, or on a structure typed in, the
        fractions are ``S·ZMV`` normalised over the phases with a reflection in
        ``data``'s range, the same builder a fit calls
        (:func:`~rietx.optimize.qpa.compute_qpa`).  A phase fitted by Pawley
        beside Rietveld ones, or holding extracted intensities with no cell
        mass, has no Z·M·V: its fraction is ``None`` and it leaves the sum, as
        in a fit's own QPA (WP-2321).  Nothing is refined and
        ``result_`` and the history are untouched.  Rietveld scales only: a
        Le Bail or Pawley model has none.

        **Esds are absent unless the caller supplies them.**  ``scale_cov`` is
        the physical covariance of the scales of the phases that have a line in
        range and a Z·M·V, in phase order (``len(measured)`` square), and the esds are
        propagated through the whole of it, correlations included (WP-1072).  A
        fit's own ``result.qpa`` takes that block from the full covariance,
        which marginalises the background and every other parameter; a block
        from a solve that held them drops the scales' correlations with them,
        and an esd moves by ×0.71 to ×1.15 in both directions.  The record
        says so in :attr:`~rietx.schemas.results.QuantitativePhaseAnalysis.esd_basis`
        whenever ``scale_cov`` was given.  Without it every esd is ``None``:
        no covariance was supplied, so none was measured.  A fit's block is
        ``result.qpa.scale_cov``, in this shape (its ``scale_cov_paths`` name
        the rows), so ``ref.qpa(data, scale_cov=result.qpa.scale_cov)`` at the
        fit's values gives the fit's own esds.

        ``support_sigma`` and ``conditional_on`` stay ``None`` on every row:
        they are measurements of a fit's answer stage and nothing here made one.

        Raises ``ValueError`` where there is no fraction to form, naming which
        case holds (Design Rule 4: a verb raises on failure, where a fit's
        ``result.qpa`` reports the same cases as ``QPA_UNAVAILABLE`` or
        ``unmeasured_phases``, being one field of a result): the model has no
        phase, no phase has a reflection in ``data``'s range, or the scales give
        a non-positive Σ S·ZMV (the scales named that sit at or below zero).
        """
        require_two_theta(data, "Refinement.qpa()", instrument=self.instrument)
        if self._mode != "rietveld":
            raise RuntimeError(
                f"qpa() forms weight fractions from Rietveld scales, and this "
                f"object's mode is {self._mode!r}.")
        if not self.structure.phases:
            raise ValueError("qpa() has no fraction to form: the model has no phase.")
        table = ParameterTable(self.structure, self.instrument)
        model = compile_model(self.structure, self.instrument, data,
                              mode="rietveld", moving_paths=set(table.moving_paths))
        values = table.decode(table.x0())
        unmeasured = sorted(_lineless_phases(model))
        # a phase fitted by Pawley beside Rietveld ones, or holding extracted
        # intensities with no cell mass, has no Z·M·V and so no fraction,
        # exactly as in a fit's own QPA (WP-2321)
        free = _pawley_phase_indices(model, self.structure)
        measured = [ip for ip in range(len(self.structure.phases))
                    if ip not in unmeasured and ip not in free]
        n_measured = len(measured)
        if n_measured == 0:
            if free - set(unmeasured):
                raise ValueError(
                    "qpa() has no fraction to form: every phase with a "
                    "reflection in the data's range states no atoms or takes its "
                    "intensities from a fit (Pawley or extracted), so none has "
                    "a Z·M·V: "
                    + ", ".join(f"phase {ip} ({self.structure.phases[ip].name})"
                                for ip in sorted(free - set(unmeasured)))
                    + ".")
            raise ValueError(
                "qpa() has no fraction to form: no reflection of "
                + ", ".join(f"phase {ip} ({self.structure.phases[ip].name})"
                            for ip in unmeasured)
                + f" lies in the data's range {model.tt_min:.4g}-"
                f"{model.tt_max:.4g}°. Pass data whose range covers a "
                f"reflection of at least one phase.")
        cov = None
        if scale_cov is not None:
            cov = np.asarray(scale_cov, dtype=np.float64)
            if cov.shape != (n_measured, n_measured):
                raise ValueError(
                    f"scale_cov must be the {n_measured} x {n_measured} "
                    f"covariance of the scales of the phases with a reflection "
                    f"in range, in phase order"
                    + (f" (phases {sorted({*unmeasured, *free})} have none)"
                       if unmeasured or free else "")
                    + f", and has shape {cov.shape}.")
        multiplicities = [[len(op[0]) for op in cp.sites.ops] for cp in model.phases]
        wavelength = model.line_wavelengths[0] if model.line_wavelengths else None
        qpa = compute_qpa(self.structure, values, cov, multiplicities,
                          wavelength=wavelength, source_kind=model.source_kind,
                          unmeasured=unmeasured, structure_free=sorted(free))
        if qpa is None:
            # compute_qpa's one remaining None here: more than one phase in
            # range and Σ S·ZMV ≤ 0, the fit path's QPA_UNAVAILABLE
            dead = [f"phases.{ip}.scale" for ip in range(len(self.structure.phases))
                    if ip not in unmeasured
                    and values.get(f"phases.{ip}.scale", 0.0) <= 0.0]
            raise ValueError(
                "qpa() cannot form weight fractions: the phase scales give a "
                "non-positive Σ S·ZMV"
                + (f" ({', '.join(dead)} at or below zero)" if dead else "")
                + ". Set a positive scale on a phase in range with set_values.")
        if cov is not None:
            qpa.esd_basis = (
                "propagated through the scale covariance the caller supplied. A "
                "block taken with the background and every other parameter held "
                "drops the scales' correlations with them, which moves an esd by "
                "x0.71 to x1.15 in both directions (WP-1072).")
        return qpa

    def report(self, *, plan: RefinementPlan | PlanSpec | str | None = None, **kw):
        """The full :class:`~rietx.report.FitReport` for the last fit.

        Unlike ``build_report(result)``, this has the compiled model in hand,
        so Layers 1-2 (misfit attribution and typed suggested actions) are
        computed — subject to their gates.  ``plan`` supplies the Layer-2
        strategy veto; pass the plan you ran, its ``PlanSpec`` or its preset
        name.  A name is read for the result's mode and the geometry it
        ran under, as the fit read it (``resolve_plan``, WP-2015), so
        ``"mccusker_default"`` on a Le Bail result is ``profile_only``.
        """
        from .report import build_report

        if not self._have_answer():
            raise RuntimeError("call fit() first")
        if plan is not None:
            # read as the fit that made the result read it: a preset name
            # through the mode's substitution, a ``PlanSpec`` converted
            # (WP-2102); the geometry is the compiled model's kind, the one the
            # fit ran under, never the live instrument a later edit restated
            plan = resolve_plan(plan, self.result_.mode,
                                self._model.geometry_kind)
        # the answer frozen with the result, never the live models: a later
        # cancelled fit keeps its completed stages and this result (WP-1421)
        answer = self._answer
        live = self._answer_covariance
        kw.setdefault("covariance", live if live is not None
                      and live[0] is self.result_ else None)
        nulls = self._position_nulls
        kw.setdefault("position_nulls", nulls[1] if nulls is not None
                      and nulls[0] is self.result_ else None)
        return build_report(self.result_, model=self._model,
                            values=answer["values"], plan=plan,
                            structure=answer["structure"],
                            instrument=answer["instrument"],
                            held=list(answer["held"]),
                            free_paths=list(answer["free_paths"]),
                            instrument_y_refined=answer["instrument_y_refined"],
                            **kw)

    def split_site_tests(self, data: PatternData, *, sites=None):
        """Whether ``data`` can tell each split site from one elongated atom (WP-2053).

        For a Rietveld fit on ``data``.  Every site held as a pair of images
        closer than the pattern's d_min, and every anisotropic atom on a
        special position whose major axis its site symmetry reverses, gets
        one :class:`~rietx.report.SplitSiteTest`: the moment-matched other
        description (Bachmann & Schulz 1984), the Δχ² a refit of it would
        show, predicted by one linearised step without refitting, and the
        2√(U∥ − U⊥) bound on a static split.  ``sites`` limits the test to
        atom labels (fnmatch patterns); one that matches no qualifying atom
        warns.  No verdict is read, and nothing changes: this refinement, its
        history and its result are left as they are.  Not run inside
        :meth:`fit`.  The physics and the pairings:
        :mod:`rietx.report.split_site`.
        """
        from .report.split_site import split_site_tests

        require_two_theta(data, "Refinement.split_site_tests()",
                          instrument=self.instrument)
        return split_site_tests(self, data, sites=sites)

    def check_rigid_bodies(self, data: PatternData, **kw):
        """Compare each rigid body with its atoms released, on ``data``.

        Refits every body as the body and as restrained free atoms, from this
        fitted state and under this refinement's declarations.  Each row holds
        Hamilton's ``p_value``, ``delta_bic`` and the ``deviations`` of the
        released bonds and angles from the template: a small p-value with a
        positive ΔBIC is a reason to check the template against its source.
        Needs a prior :meth:`fit`; not run inside it.  Keywords and the test:
        :func:`rietx.report.body_misfit.rigid_body_misfit`.
        """
        from .report.body_misfit import rigid_body_misfit

        require_two_theta(data, "Refinement.check_rigid_bodies()",
                          instrument=self.instrument)
        return rigid_body_misfit(self, data, **kw)

    def released_arm(self, body: str, *, phase: int | None = None,
                     freed: Sequence[str] | None = None,
                     bond_sigma: float = 0.02, angle_sigma: float = 2.0) -> ReleasedArm:
        """The released arm :meth:`check_rigid_bodies` compares ``body`` with.

        Built from this refinement's current structure (fit first for the
        arm the check builds): the body removed, its non-riding members freed
        and held near the template by bond and angle restraints, each riding
        H tied to its parent.  ``freed`` names the members to free instead.
        Returns a :class:`~rietx.report.body_misfit.ReleasedArm`; fit it as a
        ``Refinement`` over its ``structure``, with its ``ties`` declared
        through :meth:`tie` and its ``free`` globs in a stage.  The rules:
        :func:`rietx.report.body_misfit.released_arm`.
        """
        from .report.body_misfit import released_arm

        return released_arm(self.structure, body, phase=phase, freed=freed,
                            bond_sigma=bond_sigma, angle_sigma=angle_sigma)

    def summary(self, *, deliverable: str | None = None, plot: str | None = None,
               plan: RefinementPlan | PlanSpec | str | None = None,
               report: FitReport | None = None,
               levels: dict[str, str] | None = None) -> str:
        """The termination view (WP-1302): "done, or not, and why" from one call.

        ``report`` takes the :class:`~rietx.report.schemas.FitReport` this
        fit's :meth:`report` already built, so a caller that wants the text
        *and* the structured report builds one rather than two — the report
        is the expensive half of this call (issue #251). Its default,
        ``None``, builds one here under ``plan``; passing both is refused,
        because a report was built under its own plan and a second one
        would be silently ignored.

        Numerical heuristics first, agreement indices second-to-last, the
        visual check named but never substituted for them (the agent skill
        §10's design rule) — the two fits that agree on every index and the
        plot alike (one with a correct background, one over-flexible) are told
        apart only by ``worst_absorption`` in the deliverable rows below, never
        by looking harder at either.

        ``deliverable`` selects §4b's deciding rows for one purpose —
        ``"phase_id"``, ``"qpa"``, ``"structure"``, ``"cell"``,
        ``"microstructure"``, ``"calibration"`` or ``"magnetic"``
        (:data:`rietx.purposes.PURPOSES` is the vocabulary).  The report will
        not infer your purpose for you: ``None`` (the default) prints what the
        fit can say about stopping, its diagnostics and its unexplained
        misfit, and nothing past them.  Whether a fixed parameter should be
        free is not printed: a predicted better fit is no evidence of a better
        value (ruled 2026-12-22, WP-2350), and :meth:`suggest` ranks
        them for a caller who asks.  ``"series"`` is accepted and
        answers with where it is decided: a trajectory's deciding rows are
        the chain's, on
        :meth:`~rietx.schemas.sequential.SeriesResult.summary`, because no
        single pattern carries a ``SEQUENTIAL_*`` row.  It also decides which
        diagnostics print in full (WP-2037,
        :func:`~rietx.schemas.results.diagnostic_view`): under a deliverable
        the errors and the warnings for that purpose, the rest one line each;
        with none only the errors, every other row one line naming the
        purposes it is a warning under.  An unknown one is refused before
        anything is built.

        ``levels`` is the caller's per-code override,
        ``{code: "allow" | "warn" | "deny"}`` (WP-2037 clause 4,
        :func:`~rietx.schemas.results.diagnostic_view`): the caller's word
        replaces the audited level, and never lowers an error: an ``allow``
        or ``warn`` on an error is refused, and the diagnostics header counts
        it.  Its default, ``None``, overrides nothing.  An unknown code or word is refused before
        anything is built, as an unknown deliverable is.

        ``plot`` writes :func:`~rietx.viz.plots.plot_for_vlm` to that path and
        names it on the last line — the picture confirms the text, the text
        stays the criterion.  Without it, the line names the call instead.

        Requires the compiled model (call :meth:`fit` first); a caller holding
        only the result prints ``str(result)`` for the rows that need no
        model — see :meth:`~rietx.schemas.results.RefinementResult.__str__`.
        """
        if not self._have_answer():
            raise RuntimeError("call fit() first")
        if deliverable is not None:
            # refused before the report is built, the expensive half of this call
            _check_deliverable(deliverable)
        _check_levels(levels)
        result = self.result_
        if report is not None and plan is not None:
            raise ValueError(
                "summary(plan=..., report=...): a report is built under its own "
                "plan, so pass the report or the plan, not both")
        if report is None:
            report = self.report(plan=plan)

        lines = [f"Refinement.summary: {result.status} ({result.mode})"]
        lines += _stage_lines(result.stages, result.statistics.max_shift_over_esd)
        lines += _diagnostic_lines(result.diagnostics, deliverable, levels=levels)
        lines += self._report_stop_condition_lines(report)
        if deliverable is not None:
            lines += self._deliverable_lines(deliverable, report)
        lines += self._protocol_lines()
        lines.append(_provenance_line(result.provenance))
        lines.append(_agreement_line(result.statistics))
        lines.append(self._visual_check_line(report, plot))
        return "\n".join(lines)

    def _report_stop_condition_lines(self, report) -> list[str]:
        """Section 2b: the second stop condition — is the misfit explained?"""
        # the report's own sentences, one a line; its abstention sentence
        # names the kind, so it is printed here once (WP-1985)
        lines = ["  report:"] + [f"    {line}" for line in report.summary.splitlines()]
        # one of the two lists is empty: a bank's regions are in µs (#1978)
        worst = sorted([*report.regions, *report.tof_regions],
                       key=lambda r: r.chi2_share, reverse=True)[:3]
        for r in worst:
            ends = (f"{r.tof_lo:.0f}-{r.tof_hi:.0f} µs"
                    if self.result_.axis == "tof" else
                    f"{r.two_theta_lo:.1f}-{r.two_theta_hi:.1f}°")
            lines.append(f"    region {ends}: "
                         f"{r.chi2_share:.0%} of χ², "
                         f"max|Δ|/σ={r.max_abs_delta_over_sigma:.1f}")
        stats = self.result_.statistics
        if stats.durbin_watson is not None:
            # the factor the rows carry, as the CIF quotes it: it can differ
            # from ``Statistics.esd_inflation`` by 0.07-4 % (WP-2002)
            carried = sorted({round(p.stderr / p.stderr_uncorrected, 2)
                              for p in self.result_.parameters
                              if p.stderr is not None and p.stderr_uncorrected})
            factor = (stats.esd_inflation if not carried
                      else carried[0] if len(carried) == 1 else None)
            note = (f", esds inflated ×{carried[0]:.2f}-{carried[-1]:.2f}"
                    if len(carried) > 1 else
                    f", esds inflated ×{factor:.2f}" if factor is not None else "")
            lines.append(f"    serial correlation (DW): {stats.durbin_watson:.2f}{note}")
        return lines

    def _deliverable_lines(self, deliverable: str, report) -> list[str]:
        """Section 3: §4b's deciding rows for one declared purpose only."""
        result = self.result_
        lines = [f"  deliverable: {deliverable}"]
        if deliverable == "phase_id":
            # a bank's rows are in tof_unmatched (#1978), a scan's in unmatched
            n_unmatched_obs = sum(1 for u in [*report.unmatched,
                                              *report.tof_unmatched]
                                  if u.kind == "unmatched_obs")
            lines.append(f"    unmatched obs peaks: {n_unmatched_obs}")
            if report.lebail_gap is not None:
                lines.append(f"    lebail_gap ratio: {report.lebail_gap.ratio:.2f}")
            else:
                lines.append("    lebail_gap: not computed (needs a Le Bail "
                             "re-partition, mccusker_default/lebail mode)")
        elif deliverable == "qpa":
            bg = report.background
            if bg is not None and bg.absorption:
                worst_path, worst_r2 = max(bg.absorption.items(), key=lambda kv: kv[1])
                lines.append(f"    background.absorption worst: "
                             f"{worst_path} R²={worst_r2:.2f}")
            elif bg is not None:
                # said, because this row is the one that tells the two fits
                # apart (the docstring above) and its silence read as clean
                # an empty table has more causes than a missing target: a
                # non-finite block withholds it (WP-1130), a zero-norm or
                # non-finite target is skipped, and a scale driven through a
                # ``vars.`` name is not a target by spelling — so the line
                # names the one cause it can see and does not pick among them
                why = ("nothing on this result measured it"
                       if result.identifiability is None
                       else "the answer stage screened no scale, Biso, "
                            "occupancy or ADP column against a background "
                            "term")
                lines.append(f"    background.absorption: not measured ({why})")
            if result.qpa is not None:
                for row in result.qpa.phases:
                    if row.weight_fraction is None:
                        lines.append(f"    {row.name}: not measured ("
                                     f"{unmeasured_reason(result.qpa, row.name)})")
                        continue
                    esd = (f" ± {row.weight_fraction_stderr:.3f}"
                          if row.weight_fraction_stderr is not None else "")
                    if row.weight_fraction_calibration_stderr is not None:
                        esd += ((" from the scales" if esd else "")
                                + f"; ± {row.weight_fraction_calibration_stderr:.3f}"
                                " more from the cell-mass calibration, not added")
                    lines.append(f"    {row.name}: {row.weight_fraction:.3f}{esd}")
                if result.qpa.unmeasured_phases:
                    lines.append("    fractions are relative to the phases "
                                 "seen in range; "
                                 + ", ".join(result.qpa.unmeasured_phases)
                                 + " not measured")
            else:
                lines.append("    qpa: none (Le Bail scales are degenerate)")
        elif deliverable == "structure":
            lines += _exchangeability_lines(result)
        elif deliverable == "cell":
            lines += _cell_lines(result)
            lines += _exchangeability_lines(result, about=".cell.")
        elif deliverable == "microstructure":
            lines += _microstructure_lines(result)
        elif deliverable == "calibration":
            lines += _calibration_lines(result)
        elif deliverable == "magnetic":
            lines += _magnetic_lines(result, self._fitted_structure())
        elif deliverable == "series":
            # A series deliverable is decided one rank up and this is the
            # honest thing one pattern can say about it: no single fit carries
            # a SEQUENTIAL_* row, and the two statements below are the
            # caller's on any fit (WP-1305 a).
            lines.append("    the deciding rows are the series': run the chain "
                         "with rx.refine_sequential and print "
                         "SeriesResult.summary(deliverable='series') — no "
                         "single pattern carries a SEQUENTIAL_* row")
            lines.append("    2θ-scale anchor: state it — an internal standard, "
                         "a calibrant, or none. Nothing in this result knows")
            lines.append("    precision vs accuracy: the esds are precision on "
                         "the *shape* of the trajectory; without an anchor "
                         "there is no accuracy claim on the absolute")
        else:
            raise ValueError(
                f"unknown deliverable {deliverable!r}; one of "
                f"{', '.join(repr(d) for d in DELIVERABLES)}")
        return lines

    def _fitted_structure(self) -> Structure | None:
        """The structure the last fit ended on, as :meth:`report` reads it
        (:meth:`_freeze_answer`, taken with every result, history or not), or
        ``None`` before a fit.  Not ``self.structure``: that is the working
        state, which a later cancelled fit can have moved on."""
        return None if self._answer is None else self._answer["structure"]

    def _plan_line(self) -> str | None:
        """The ``plan:`` line of :meth:`summary`: the stages the last run ran,
        and whether in one stage or in stages and why (WP-2224), or ``None``
        before a plan has run.  The GUI's Console quotes it (WP-2227)."""
        plan = self._last_plan
        how = self._refit_how
        if (self._answer or {}).get("from_node"):
            # the plan on hand is the last run's, which need not be this step's
            return "plan: not recorded at a step of the history"
        if plan is None:
            return None
        if how == "single" and self._refit_plan is not None:
            return (f"plan: one stage ({', '.join(s.name for s in plan.stages)}), "
                    f"because the model had already converged on this pattern. "
                    f"staged=True runs "
                    f"{', '.join(s.name for s in self._refit_plan.stages)} in turn.")
        if how == "asked":
            return (f"plan: one stage ({', '.join(s.name for s in plan.stages)}), "
                    "because staged=False frees everything at once.")
        if how == "fallback":
            return (f"plan: {', '.join(s.name for s in plan.stages)}, in stages, "
                    f"after the one-stage re-fit was discarded.")
        if isinstance(how, list):
            return (f"plan: {', '.join(s.name for s in plan.stages)}, in stages, "
                    f"because this fit frees {_name_paths(how)}, which the last "
                    f"fit held.")
        return f"plan: {', '.join(s.name for s in plan.stages)}"

    def _protocol_lines(self) -> list[str]:
        """Section 4 (minus provenance, appended separately — the one clause
        a bare result can also answer): the protocol actually run."""
        lines = ["  protocol:"]
        plan_line = self._plan_line()
        if plan_line is not None:
            lines.append(f"    {plan_line}")
        rows = self.parameters()
        # exhaustive over ParameterRow.held_because's four reasons, minus
        # "tied" (excluded above: a tied path moves with its source, so it
        # is not held in this sense — CLAUDE.md's moving_paths rule). A row
        # reaching neither mode_fixed, locked nor refinable can only be
        # needs_held_cell, so this catches it by name rather than into a
        # silent "other" (code review finding: a row held because its cell
        # is free was landing unlabelled).
        held: dict[str, list[str]] = {"mode_fixed": [], "symmetry-locked": [],
                                      "user-fixed": [], "wavelength-blocked": []}
        for row in rows:
            if row.tie is not None or row.free:
                continue
            if row.mode_fixed:
                held["mode_fixed"].append(row.path)
            elif row.locked:
                held["symmetry-locked"].append(row.path)
            elif row.refinable:
                held["user-fixed"].append(row.path)
            else:
                held["wavelength-blocked"].append(row.path)
        last = self.result_.stages[-1] if self.result_.stages else None
        # the last stage's ``held`` carries every hold's columns; the ones the
        # scale-B test took are counted apart, read off its own record
        # (WP-1534).  A moment-direction hold still lands under the WP-1301
        # label, as it did before: no field names which held paths were its.
        ridge = ({c for cols in _scale_b_columns(last).values() for c in cols}
                 if last is not None else set())
        phase_unsupported = ([p for p in last.held if p not in ridge]
                             if last is not None else [])
        counts = ", ".join(f"{len(v)} {k}" for k, v in held.items() if v)
        if phase_unsupported:
            counts += (", " if counts else "") + \
                f"{len(phase_unsupported)} phase-unsupported (WP-1301)"
        if ridge:
            counts += (", " if counts else "") + \
                f"{len(ridge)} scale-B inseparable (WP-1534)"
        if last is None and (kept := (self._answer or {}).get("held")):
            # a step drawn from the history finds its held paths, not each why
            counts += (", " if counts else "") + f"{len(kept)} held by the stage"
        lines.append(f"    held: {counts or 'none'}")
        if self._excluded_regions:
            ranges = ", ".join(f"{lo:.2f}-{hi:.2f}°" for lo, hi in self._excluded_regions)
            lines.append(f"    excluded: {ranges}")
        # WP-2075: beside ``excluded:``, never in place of it, until the
        # maintainer rules which (#1219's question 2); only where the limits
        # or an excluded region cut channels, since an uncut fit's line would
        # restate the file's range on every fit (and a channel dropped for
        # σ <= 0 alone is no cut of the caller's)
        fit_range = self.result_.fit_range
        if fit_range is not None and fit_range.outside:
            lines.append(f"    {fit_range.line()}")
        support = self.result_.data_support
        stats = self.result_.statistics
        if support is not None:
            lines.append(f"    N points={stats.n_points}, "
                         f"N reflections={support.n_unique_reflections}, "
                         f"effective obs={support.n_effective_observations:.0f}")
        else:
            lines.append(f"    N points={stats.n_points}")
        sigma_source = ("file" if self._sigma_from_file else
                        "Poisson √max(y,1)" if self._sigma_from_file is not None else
                        "unknown")
        lines.append(f"    σ source: {sigma_source}")
        return lines

    def _visual_check_line(self, report, plot: str | None) -> str:
        """Section 6: named, never substituted — the picture confirms the
        text; the text stays the criterion (the agent skill §10)."""
        if plot is not None:
            from .viz.plots import plot_for_vlm

            plot_for_vlm(self.result_, report, path=plot)
            return f"  visual check written: {plot}"
        return ("  visual check: call summary(plot='fit.png') or "
                "plot_for_vlm(result, report) to draw these regions")

    # ------------------------------------------------------------------
    # exporters (WP-0309): reflection table, refinement CIF, QPA table
    # ------------------------------------------------------------------
    def geometry(self, request: GeometryRequest | dict | None = None
                 ) -> GeometryTable | None:
        """Distances, angles and torsions with esds, or the ones ``request`` names.

        With no ``request``, the whole bonding table
        (:func:`~rietx.model.geometry.fit_geometry_table`): bonds, contacts, angles
        and torsions over bonded chains, the one ``result_.geometry`` carries.
        With a :class:`~rietx.schemas.results.GeometryRequest` (or a dict
        validated as one), only the distances, angles and torsions it names,
        each atom by label or by label and CIF symmetry code — so a chain the
        table's caps left out, a contact past its radius or a torsion over
        atoms that are not bonded is measured on demand (WP-1815).

        **Answered while the last fit's covariance is live.**  After
        :meth:`fit` or :meth:`run_stage`, and at a fitted step moved to since
        (whose covariance is computed again), the values are that answer's and the
        esds are J·Cov·Jᵀ through its covariance — the one its parameter esds
        were read off, the Bérar-Lelann factor already in it, so nothing here
        multiplies again and a row the table lists carries the numbers
        ``result_.geometry`` does.  The covariance is never serialized, so with
        no live fit (before one, after an edit or a replay) the
        values are the current model's and every esd is ``None``.  ``None`` in
        Le Bail and Pawley mode and with no phase, as for the table.
        """
        from .crystallography.structure_factor import compile_phase_sites
        from .model.geometry import geometry_from_sites, request_table

        try:
            self._have_answer()
        except RuntimeError:
            pass    # a step fitted over other points: the values, with no esd
        live = self._answer_covariance
        if (live is not None and self._model is not None
                and live[0] is self.result_ and self._answer is not None):
            if self._model.mode != "rietveld" or not self._model.phases:
                return None
            _result, table, theta, stderr_internal, correlation, discarded = live
            structure = self._answer["structure"]
            sites_of = [cp.sites for cp in self._model.phases]
        else:
            if self._mode != "rietveld" or not self.structure.phases:
                return None
            structure = self.structure
            table = ParameterTable(structure, self.instrument)
            theta, stderr_internal, correlation = table.x0(), None, None
            discarded = None
            sites_of = [compile_phase_sites(p) for p in structure.phases]
        if request is None:
            return geometry_from_sites(sites_of, table, theta, structure,
                                       stderr_internal=stderr_internal,
                                       correlation=correlation,
                                       discarded=discarded)
        return request_table(request, sites_of, table, theta, structure,
                             stderr_internal=stderr_internal,
                             correlation=correlation, discarded=discarded)

    def reflection_table(self, data: PatternData | None = None, *,
                         mode: Mode | None = None,
                         two_theta_limits: tuple[float, float] | None = None
                         ) -> list["ReflectionRow"]:
        """Every (emission line, reflection) as typed rows: a fit's, a pattern's or a 2θ range's.

        See :func:`rietx.io.exporters.reflection_table`.  In Le Bail/Pawley
        mode the intensities are the extracted/refined ones held on the model.
        On a time-of-flight bank there is one row per reflection, placed by
        ``tof`` in µs, with ``wavelength`` and ``two_theta`` ``None``.

        With no argument, the rows of the last fit.  **With ``data`` no fit is
        needed** (WP-1947, issue #891): the rows of :meth:`evaluate` on that
        pattern at the current values, which are the rows an empty-stage fit
        reports, from the same phase peaks the forward model draws, so a tick
        list needs no extinction test of its own.  ``mode`` and
        ``two_theta_limits`` (default this refinement's own, the last fit's, as
        the no-argument form reads them) mean what they mean to
        :meth:`evaluate`; after a fit, on the pattern it ran on, the two forms
        therefore list the same reflections.

        **With ``two_theta_limits`` alone no pattern is needed either** (#990):
        the reflections of the models at their current values whose 2θ lies in
        the range, ends included, ``0 < low < high < 180``.  Intensities come
        from each phase's atoms, or from the table a phase with
        ``intensities="extracted"`` holds, so a range is refused where they
        would have to come from a pattern: under Le Bail or Pawley mode
        (``mode="rietveld"`` lists what the atoms give), on a phase with
        ``intensities="pawley"``, on the placeholder atom of a cell-only phase,
        and on a held table that lacks a reflection of the range.

        Every row carries ``relative_intensity``, the strongest row of its
        phase in the returned table at 100.  The first two forms also list
        reflections just outside the data, whose tails reach it, so the row at
        100 may be one of those.  Coincident reflections stay separate rows.
        Nothing on this refinement is written or replaced.  Both argument forms
        are a scan's: a bank's is refused by name, as :meth:`evaluate` refuses
        it.
        """
        from .io.exporters import reflection_table

        if mode is not None:
            check_mode(mode)
        if data is not None and not isinstance(data, PatternData):
            raise TypeError(
                f"reflection_table() takes a PatternData first, not "
                f"{type(data).__name__}. A 2θ range is passed by name: "
                f"reflection_table(two_theta_limits=(low, high)).")
        if data is None and two_theta_limits is not None:
            return self._rows_in_range(mode, two_theta_limits)
        if data is not None:
            require_two_theta(data, "Refinement.reflection_table()",
                              instrument=self.instrument)
            _refuse_without_phases(self.structure, "reflection_table")
            return self._evaluated(data, mode, two_theta_limits).reflection_table()
        if mode is not None:
            raise ValueError(
                "reflection_table(mode=...) with no range would need the pattern "
                "to evaluate on: ref.reflection_table(data, mode=...). Without "
                "a pattern, ref.reflection_table(two_theta_limits=(low, high)) "
                "lists what the atoms give. With no argument the rows are the "
                "last fit's, under its own mode.")
        if not self._have_answer():
            raise RuntimeError(
                "reflection_table() with no argument lists the last fit's "
                "rows, and this Refinement has not been fitted. To list them "
                "at the current values, pass the pattern, "
                "ref.reflection_table(data), or a range, "
                "ref.reflection_table(two_theta_limits=(low, high)).")
        # the answer frozen with the result, as in report() (WP-1421)
        answer = self._answer
        return reflection_table(self._model, answer["values"], answer["structure"])

    def _rows_in_range(self, mode: Mode | None, limits: tuple[float, float]
                       ) -> list["ReflectionRow"]:
        """:meth:`reflection_table` over a range with no pattern: the forward
        model's rows, read off a compile on a throwaway grid spanning it.

        No row depends on the grid, since intensities are integrated (a 0.01°,
        0.1° and 1° grid gave bit-identical rows on three COD structures).
        """
        from .io.exporters import _with_relative_intensity, reflection_table

        require_two_theta(None, "Refinement.reflection_table()",
                          instrument=self.instrument)
        _refuse_without_phases(self.structure, "reflection_table")
        try:
            lo, hi = (float(x) for x in limits)
        except (TypeError, ValueError):
            raise ValueError(
                f"two_theta_limits is a (low, high) pair of degrees, not "
                f"{limits!r}.") from None
        if not 0.0 < lo < hi < 180.0:
            raise ValueError(
                f"two_theta_limits must satisfy 0 < low < high < 180 degrees, "
                f"not ({lo:g}, {hi:g}).")
        for phase in self.structure.phases:
            if needs_atoms(phase):
                raise ValueError(
                    f"phase {phase.name!r} is a cell with a placeholder atom "
                    f"(lebail_scaffold), so a range has no intensities to "
                    f"list. Give it its atoms, or pass the pattern with "
                    f"mode='lebail' or mode='pawley'.")
        mode = mode or self._mode
        if _frees_intensities(phase_modes(self.structure, mode)):
            raise ValueError(
                "a range with no pattern cannot list intensities that come "
                "from a fit (" + (
                    f"mode={mode!r}; mode='rietveld' lists what the atoms give"
                    if mode != "rietveld" else
                    "a phase has intensities='pawley'; set it to 'structure' "
                    "to list what its atoms give"
                ) + "). Pass the pattern, or call with no argument after a fit.")
        trial = self._trial(record=False)
        table = ParameterTable(trial.structure, trial.instrument)
        trial._declare_variables(table)
        trial._apply_ties(table)
        # compile_model refuses a range under ten points, hence sixteen
        grid = PatternData(two_theta=np.linspace(lo, hi, 16).tolist(),
                           intensity=[0.0] * 16)
        # nothing moves, as in the pattern form's empty stage: a free magnetic
        # width would otherwise split its rows into nuclear and magnetic
        model = _compile_for(trial.structure, trial.instrument, grid, mode=mode,
                             moving_paths=set())
        rows = reflection_table(model, table.decode(table.x0()), trial.structure)
        rows = [r for r in rows if lo <= r.two_theta <= hi]
        if not rows:
            lam = self.instrument.source.primary_wavelength
            far, near = (0.5 * lam / math.sin(math.radians(0.5 * x))
                         for x in (lo, hi))
            warnings.warn(
                f"reflection_table(): no reflection lies in two_theta_limits="
                f"({lo:g}, {hi:g}). The limits are degrees 2θ, and these ask for "
                f"d-spacings from {near:.4g} to {far:.4g} Å.",
                UserWarning, stacklevel=3)
        return _with_relative_intensity(rows)

    def write_reflection_table(self, path: str | Path, **kw) -> None:
        """Write the reflection table to the file ``path``, CSV or TSV by its
        suffix."""
        from .io.exporters import write_reflection_table

        write_reflection_table(self.reflection_table(), path, **kw)

    def write_cif(self, path: str | Path, *, verify: bool = True) -> None:
        """Write a refinement CIF to the file ``path``: structure with esds, R-factors, wavelength,
        profile/background description, and the observed/calculated pattern.

        The pattern loop carries every point of the pattern the last fit was
        given, with weight 0 on the ones it did not fit, and the reflection loop
        each reflection's phase, d and |F|².  A magnetic phase the P 1 check
        finds in error is refused; ``verify=False`` writes it anyway."""
        from .io.cif.blocks import write_document
        from .io.exporters import refinement_cif_doc

        self._need_file_answer()
        # the models frozen with the result, as the reflection loop below reads
        # them: a later cancelled fit moves the live ones and keeps this result
        answer = self._answer
        structure = self.structure if answer is None else answer["structure"]
        instrument = self.instrument if answer is None else answer["instrument"]
        write_document(refinement_cif_doc(self._file_result(), structure,
                                          instrument, pattern=self._fit_pattern,
                                          reflections=self.reflection_table(),
                                          verify=verify), path)

    def write_qpa_table(self, path: str | Path, **kw) -> None:
        """Write the QPA weight-fraction table to the file ``path``
        (crystalline-only caveat included)."""
        from .io.exporters import write_qpa_table

        if self._have_answer() and self.result_.qpa is not None:
            self._need_file_answer()
        else:
            raise RuntimeError("no QPA on this result (Rietveld fits only)")
        write_qpa_table(self.result_.qpa, path, **kw)

    def _phase_index(self, phase: str | int, verb: str) -> int:
        names = [ph.name for ph in self.structure.phases]
        if isinstance(phase, int) and not isinstance(phase, bool):
            if not 0 <= phase < len(names):
                raise ValueError(f"{verb}: no phase {phase}; this structure has "
                                 f"{len(names)} ({names})")
            return phase
        if phase not in names:
            raise ValueError(f"{verb}: no phase named {phase!r}; the phases are "
                             f"{names}")
        return names.index(phase)

    def extracted_phase(self, phase: str | int) -> Phase:
        """The phase as an hkl phase: its extracted intensities held as |F|².

        PONKCS's first step (Scarlett & Madsen 2006, Powder Diffr. 21, 278,
        p. 279): a phase that indexes but has no structure is fitted by
        Pawley (``intensities="pawley"`` beside Rietveld phases, or a
        ``mode="pawley"`` fit; not Le Bail, which marks no reflection off the data), ideally where it is the main
        phase.  This returns a copy of that phase with ``intensities =
        "extracted"`` and the fit's per-reflection intensities stored as
        ``extracted_intensities``, each divided by the phase's scale and by
        what a Rietveld phase multiplies |F|² by on the primary line
        (multiplicity, Lorentz-polarisation, absorption, roughness:
        :meth:`CompiledModel.rietveld_factor`).  Fitted at this fit's values
        it draws the same pattern on the primary line; its scale then
        refines while the table stays fixed.

        A table is tied to the instrument it was extracted on only through
        what it did not divide out: a different monochromator's polarisation
        is applied correctly, a different specimen texture is not: the table
        holds this specimen's texture, so the copy drops a declared preferred
        orientation or texture block, which the extracting fit never applied.
        It covers the reflections this fit put on its data, so a later fit
        whose data reaches one it lacks is refused; a reflection only its
        margin generated had an intensity the data never measured, and is left
        out.  A negative refined intensity, which an unresolved overlap
        can leave, is stored as zero and warned about.  Needs a prior fit.
        Next: fit a mixture of known composition holding a standard, then
        :meth:`calibrate_cell_mass`.
        """
        from .schemas.structure import ExtractedIntensities

        verb = "Refinement.extracted_phase()"
        if not self._have_answer():
            raise RuntimeError(f"{verb}: call fit() first")
        ip = self._phase_index(phase, verb)
        cp = self._model.phases[ip]
        if cp.mode == "lebail":
            raise ValueError(
                f"{verb}: phase {self.structure.phases[ip].name!r} was partitioned "
                "by Le Bail, which records no reflection as off the data, so the "
                "table would hold intensities the data never measured.  Fit it "
                "with intensities='pawley' first")
        if cp.mode != "pawley" or cp.hkl_intensity is None:
            raise ValueError(
                f"{verb}: phase {self.structure.phases[ip].name!r} was fitted from "
                f"{'held extracted intensities' if cp.f2_table is not None else 'its structure'}, "
                "so the fit extracted no intensities for it.  Fit it with "
                "intensities='pawley' first")
        if cp.reflections.satellite_order is not None:
            raise ValueError(f"{verb}: a phase with satellite reflections has no "
                             "hkl phase form")
        values = self._answer["values"]
        scale = float(values[f"phases.{ip}.scale"])
        if not scale > 0.0:
            raise ValueError(f"{verb}: phase {ip}'s scale is {scale}; an hkl "
                             "phase's |F|² is the intensity over a positive scale")
        factor = self._model.rietveld_factor(ip, values)
        intensity = np.asarray(cp.hkl_intensity, dtype=np.float64)
        f2 = np.where(factor > 0.0, intensity / (scale * np.where(
            factor > 0.0, factor, 1.0)), 0.0)
        f2 = np.where(np.isfinite(f2), f2, 0.0)
        negative = int(np.sum(f2 < 0.0))
        if negative:
            warnings.warn(
                f"{verb}: {negative} of {len(f2)} refined intensities of phase "
                f"{ip} are negative (an overlap the data could not split); they "
                "are held at zero", stacklevel=2)
            f2 = np.maximum(f2, 0.0)
        source = self._answer["structure"].phases[ip]
        keep = (np.ones(len(f2), dtype=bool) if cp.off_data is None
                else ~np.asarray(cp.off_data, dtype=bool))
        table = ExtractedIntensities(
            hkl=[tuple(int(v) for v in h)
                 for h, k in zip(cp.reflections.hkl, keep, strict=True) if k],
            f_squared=[float(v) for v, k in zip(f2, keep, strict=True) if k])
        # ``model_copy`` runs no validator, so the copy drops what ``Phase``
        # refuses beside a table: the extinction, which the table already
        # carries.  Kept, the phase would not load back from its own JSON.
        # The texture blocks go too: the extraction never applied them, so the
        # table holds the specimen's texture, and a kept block would apply it
        # a second time on the held phase.
        return source.model_copy(deep=True, update={
            "intensities": "extracted", "extracted_intensities": table,
            "extinction": None, "preferred_orientation": None,
            "texture": None})

    def calibrate_cell_mass(self, phase: str | int, *, standard: str | int,
                            weighed: dict[str, float]) -> CellMassCalibration:
        """PONKCS: an hkl phase's cell mass from a mixture of known composition.

        Scarlett & Madsen (2006), Powder Diffr. 21, 278, eq. 9:

            (ZM)_α = (W_α/W_s) · (S_s/S_α) · (ZMV)_s / V_α

        The last fit must hold ``phase`` with its intensities extracted
        (:meth:`extracted_phase`) and its scale refined, beside ``standard``,
        a phase of known structure fitted from its atoms.  ``weighed`` gives
        the weighed amounts of at least those two, keyed by phase name, in any
        one unit (wt %, grams, fractions): only their ratio is read, and any
        other phase listed is ignored.  The result carries the constant, its
        esd through the fit's covariance, and the phase with the constant
        written into its table (``calibrated_phase``), whose weight fraction a
        fit of any other mixture then reports.  The paper's requirement holds:
        the unknown must not vary much from the specimen its table came from.

        Needs the covariance of the last fit, so it is answered after
        :meth:`fit` or :meth:`run_stage` and before any edit.
        """
        from .crystallography.lattice import cell_volume as _cell_volume
        from .crystallography.symmetry import resolve_group
        from .optimize.qpa import calibrated_cell_mass, phase_zmv

        verb = "Refinement.calibrate_cell_mass()"
        have = self._have_answer()
        live = self._answer_covariance
        if not have or live is None or live[0] is not self.result_:
            raise RuntimeError(f"{verb}: needs the covariance of a fit; call "
                               "fit() first")
        ia = self._phase_index(phase, verb)
        js = self._phase_index(standard, verb)
        structure = self._answer["structure"]
        pa, ps = structure.phases[ia], structure.phases[js]
        if ia == js:
            raise ValueError(f"{verb}: the phase and the standard are both "
                             f"{pa.name!r}")
        if pa.intensities != "extracted":
            raise ValueError(
                f"{verb}: phase {pa.name!r} declares intensities="
                f"{pa.intensities!r}; the constant is calibrated against held "
                "intensities.  Build the hkl phase with extracted_phase() and fit "
                "the mixture with it")
        if ps.intensities != "structure":
            raise ValueError(
                f"{verb}: the standard {ps.name!r} declares intensities="
                f"{ps.intensities!r}; a standard needs a known structure, whose "
                "Z·M·V the calibration reads")
        names = {ph.name for ph in structure.phases}
        unknown = sorted(set(weighed) - names)
        if unknown:
            raise ValueError(f"{verb}: weighed names {unknown}, which are not "
                             f"phases of this fit ({sorted(names)})")
        lacking = [n for n in (pa.name, ps.name) if n not in weighed]
        if lacking:
            raise ValueError(f"{verb}: weighed has no amount for {lacking}; the "
                             "constant needs the weighed amounts of the phase "
                             "and of the standard")
        w_a, w_s = float(weighed[pa.name]), float(weighed[ps.name])
        if not (w_a > 0.0 and w_s > 0.0):
            raise ValueError(f"{verb}: weighed amounts must be positive; got "
                             f"{pa.name} {w_a}, {ps.name} {w_s}")
        ratio = w_a / w_s
        free = self.result_.qpa
        if free is not None and pa.name in free.unmeasured_held:
            raise ValueError(f"{verb}: phase {pa.name!r}'s scale was held, so the "
                             "fit did not measure it")
        _result, table, theta, stderr_internal, correlation, _disc = live
        # both scales are measurements only where the last stage moved them; a
        # scale a plan never freed is the value handed in, and the constant
        # read off it would carry the covariance of a fit that never moved it
        moving = set(table.moving_paths)
        held = [ph.name for ip, ph in ((ia, pa), (js, ps))
                if f"phases.{ip}.scale" not in moving]
        if held:
            raise ValueError(f"{verb}: the scale of {held} did not refine in the "
                             "last fit, so the fit did not measure it.  Free "
                             "both scales and fit again")
        values = dict(self._answer["values"])
        mult = [len(op[0]) for op in self._model.phases[js].sites.ops]
        cell_names = ("a", "b", "c", "alpha", "beta", "gamma")

        def constant(v: dict[str, float]) -> tuple[float, float, float]:
            cell_s = tuple(v[f"phases.{js}.cell.{k}"] for k in cell_names)
            atoms = [(at.species, v[f"phases.{js}.atoms.{j}.x"],
                      v[f"phases.{js}.atoms.{j}.y"], v[f"phases.{js}.atoms.{j}.z"],
                      v[f"phases.{js}.atoms.{j}.occ"])
                     for j, at in enumerate(ps.atoms)]
            zmv_s = phase_zmv(resolve_group(ps.space_group, ps.symmetry_operations),
                              cell_s, atoms, multiplicities=mult).zmv
            vol_a = _cell_volume(*(v[f"phases.{ia}.cell.{k}"] for k in cell_names))
            k = calibrated_cell_mass(ratio, v[f"phases.{js}.scale"], zmv_s,
                                     v[f"phases.{ia}.scale"], vol_a)
            return k, zmv_s, vol_a

        k, zmv_s, vol_a = constant(values)
        paths = ([f"phases.{ia}.scale", f"phases.{js}.scale"]
                 + [f"phases.{ip}.cell.{n}" for ip in (ia, js) for n in cell_names]
                 + [f"phases.{js}.atoms.{j}.occ" for j in range(len(ps.atoms))])
        stderr = None
        if stderr_internal is not None:
            grad = np.zeros(len(paths))
            for i, path in enumerate(paths):
                v0 = values[path]
                h = 1e-6 * max(abs(v0), 1e-6)
                up, dn = dict(values), dict(values)
                up[path], dn[path] = v0 + h, v0 - h
                grad[i] = (constant(up)[0] - constant(dn)[0]) / (2.0 * h)
            cov = table.physical_covariance(theta, stderr_internal, correlation,
                                            paths)
            rows = [table._paths[q] for q in paths]
            blind = table.unmeasured_rows(theta, stderr_internal, rows)
            var = float(grad @ cov @ grad)
            if not any(b and g != 0.0 for b, g in zip(blind, grad, strict=True)) \
                    and var > 0.0:
                stderr = math.sqrt(var)
        line = (f"PONKCS (Scarlett & Madsen 2006, eq. 9): standard {ps.name!r}, "
                f"weighed {pa.name}:{ps.name} = {w_a:g}:{w_s:g}, "
                f"ZM = {k:.6g}" + (f" ± {stderr:.2g}" if stderr is not None else ""))
        source = structure.phases[ia]
        calibrated = source.model_copy(deep=True)
        calibrated.extracted_intensities = source.extracted_intensities.model_copy(
            update={"cell_mass": k, "cell_mass_stderr": stderr,
                    "calibration": line})
        return CellMassCalibration(
            phase=pa.name, standard=ps.name, weight_ratio=ratio, cell_mass=k,
            stderr=stderr, scale=float(values[f"phases.{ia}.scale"]),
            scale_standard=float(values[f"phases.{js}.scale"]),
            zmv_standard=zmv_s, cell_volume=vol_a, calibrated_phase=calibrated)

    @property
    def fitted_structure(self) -> Structure:
        return self.structure

    @property
    def fitted_instrument(self) -> Instrument:
        return self.instrument


# ----------------------------------------------------------------------
# module-level helpers
# ----------------------------------------------------------------------
# The deciding rows of ``Refinement.summary(deliverable=…)`` (WP-2037): each a
# projection of fields the result already carries, never a computation, and a
# row nothing on this result measured says so rather than printing clean.

_CELL_UNITS = {"a": "Å", "b": "Å", "c": "Å", "alpha": "°", "beta": "°", "gamma": "°"}


def _moved(p: RefinedParameter) -> bool:
    """Whether a result row moved in the fit: a free row, or a tied one carrying
    an esd, which only a free source gives it.  Since WP-1999 a tied row whose
    sources were all held is not listed at all, so the esd test only separates
    a follower of a free source the data gave no gradient (no esd)."""
    return p.vary or p.stderr is not None


def _cell_rows(result: RefinementResult) -> dict[int, list[RefinedParameter]]:
    """The cell rows that moved, by phase index."""
    by_phase: dict[int, list[RefinedParameter]] = {}
    for p in result.parameters:
        parts = p.path.split(".")
        if (len(parts) == 4 and parts[0] == "phases" and parts[2] == "cell"
                and parts[3] in _CELL_UNITS and _moved(p)):
            by_phase.setdefault(int(parts[1]), []).append(p)
    return by_phase


def _cell_lines(result: RefinementResult) -> list[str]:
    """``cell``: each phase's refined cell with esds, tied axes named, and the
    volume the whole covariance gives it (WP-1933)."""
    from ._display import _number

    rows = _cell_rows(result)
    if not rows:
        return ["    cell: no cell parameter refined on this fit; the cell is "
                "the model's as given"]
    volumes = {v.phase_index: v for v in result.cell_volumes or []}
    lines = []
    for i, ps in sorted(rows.items()):
        name = {p.path: p.path.rsplit(".", 1)[1] for p in ps}
        # a cell whose every row is tied (to a named variable) has no free row
        # to quote, so its tied rows carry the values instead
        quoted = [p for p in ps if p.vary] or ps
        text = ", ".join(f"{name[p.path]} = {_number(p.value, p.stderr)} "
                         f"{_CELL_UNITS[name[p.path]]}" for p in quoted)
        tied = [name[p.path] for p in ps if not p.vary]
        if tied:
            text += f" ({', '.join(tied)} tied)"
        if i in volumes:
            v = volumes[i]
            text += f"; V = {_number(v.volume, v.stderr)} Å³"
        lines.append(f"    phases.{i}.cell: {text.lstrip()}")
    return lines


def _exchangeability_lines(result: RefinementResult, about: str | None = None) -> list[str]:
    """The exchange rows, worst five: what ``structure`` and ``cell`` both
    decide on, since a held parameter the free ones imitate moves either.
    ``about`` keeps the rows naming a path containing it (``".cell."``), so a
    cell is not read against five rows of Biso exchanges."""
    if result.identifiability is None:
        return ["    identifiability: not measured on this result"]
    exch = result.identifiability.exchangeability
    if about is not None:
        exch = [row for row in exch
                if about in row.held or any(about in p for p in row.partners)]
    noun = "row(s)" if about is None else f"row(s) naming a {about.strip('.')} path"
    lines = [f"    exchangeability: {len(exch)} {noun}"]
    for row in exch[:5]:
        lines.append(f"      {row.held} ~ {', '.join(row.partners)} "
                     f"(R²={row.r2:.2f})")
    return lines


def _microstructure_lines(result: RefinementResult) -> list[str]:
    """``microstructure``: each phase's size and strain readings, under the
    code that says they are not quotable where it fired.  The readings stay
    printed beneath it, because a withheld verdict leaves its statistic
    (DESIGN.md § Rules, 1)."""
    if not result.microstructure:
        return ["    microstructure: not measured on this result"]
    lines = []
    if any(d.code == "RESOLUTION_UNCONSTRAINED" for d in result.diagnostics):
        # the code's own suggestion: "do not quote the widths, or any size or
        # strain read from them"
        lines.append("    size and strain: not quotable (RESOLUTION_UNCONSTRAINED); "
                     "the readings below are the fit's, not answers")
    if any(d.code == "INSTRUMENT_WIDTH_HELD" for d in result.diagnostics):
        # the code's own message: the specimen widths are "the remainder of a
        # split that the plan's stage order chose"
        lines.append("    size and strain: not quotable (INSTRUMENT_WIDTH_HELD); "
                     "the specimen widths are a split the plan chose, conditional "
                     "on held instrument widths")
    return lines + ["    " + line for block in result.microstructure
                    for line in str(block).splitlines()]


def _calibration_lines(result: RefinementResult) -> list[str]:
    """``calibration``: the instrument terms the fit refined, and whether the
    standard's cell was held, which is what decorrelates the zero, the
    specimen position and the cell (``instrument_calibrate``)."""
    rows = [p for p in result.parameters
            if p.path.startswith("instrument.") and _moved(p)
            and not p.path.startswith(("instrument.background.",
                                       "instrument.extra_components."))]
    lines = ([f"    {p}" for p in rows]
             or ["    instrument: no instrument parameter refined on this fit"])
    refined = sorted(_cell_rows(result))
    if refined:
        # which phase is the standard is the caller's to know: an internal
        # standard's sample refines its cell while the standard's is held
        names = ", ".join(f"phases.{i}" for i in refined)
        lines.append(f"    cell refined on {names}: a calibration holds the standard's "
                     "certified cell fixed (Refinement.hold); a sample's may refine")
    else:
        lines.append("    cell: held on every phase")
    return lines


def _magnetic_group_lines(fitted: Structure | None) -> list[str]:
    """One line per phase that carries a magnetic group, naming it by the BNS,
    OG and serial numbers stored on ``Phase.magnetic_symmetry``.

    A bare integer is read as the serial (``uni_number``, 1 to 1651), so
    ``136`` is BNS 21.38 and not the 136.499 of a nuclear P4₂/mnm: this line
    is where that reading becomes visible.  It projects the stored fields and
    identifies nothing, so a number nothing recorded (an operator list typed by
    hand, a magCIF spglib did not match) is said to be absent rather than
    looked up here.

    ``fitted`` is the structure frozen with the result, so the line describes
    the fit as the rest of the block does, never the working state."""
    lines = []
    for i, phase in enumerate(fitted.phases if fitted is not None else ()):
        ms = phase.magnetic_symmetry
        if ms is None:
            continue
        numbers = (("BNS", ms.bns_number), ("OG", ms.og_number),
                   ("serial", ms.uni_number))
        if all(value is None for _, value in numbers):
            text = "no BNS, OG or serial number recorded"
        else:
            text = ", ".join(f"{name} {'not recorded' if value is None else value}"
                             for name, value in numbers)
        lines.append(f"    phases.{i}.magnetic_symmetry: {text}")
    return lines


def _magnetic_lines(result: RefinementResult,
                    fitted: Structure | None) -> list[str]:
    """``magnetic``: the group each magnetic phase was fitted in, each site's
    moment rows (the modulus carries the esd) and what the stages held or
    turned because a powder average cannot see it."""
    groups = _magnetic_group_lines(fitted)
    rows = [p for p in result.parameters
            if fnmatch.fnmatchcase(p.path, "phases.*.atoms.*.moment.*")
            or fnmatch.fnmatchcase(p.path, "phases.*.magnetic_lor_*")]
    if not any(".moment." in p.path for p in rows):
        return groups + ["    moment: none refined on this fit "
                         "(no phases.*.atoms.*.moment.* row)"]
    lines = groups + [f"    {p}" for p in rows]
    held = ([p for p in result.stages[-1].held if ".moment." in p]
            if result.stages else [])
    if held:
        lines.append(f"    held, not measured: {', '.join(held)}")
    flat: dict[str, list[float]] = {}
    turned: set[str] = set()
    for stage in result.stages or []:
        flat.update(stage.moment_flat_axes)
        turned.update(stage.moment_turned)
    for site, axis in flat.items():
        how = (", turned onto the meridian first (the reported direction moved)"
               if site in turned else ", where it was")
        lines.append(f"    {site}: azimuth held about "
                     f"[{', '.join(f'{x:.3f}' for x in axis)}]{how}")
    return lines


#: Guard codes that are **discarded per stage and re-taken on the converged
#: vector** rather than accumulated (WP-1310 for the first, WP-1311 for the
#: other three).  Each reads a number straight off the values a stage landed
#: on, so it describes a *vector* and not a run: a plan exists to let an early
#: stage absorb an error a later one corrects, and an intermediate state's
#: finding on the final result is a claim about a fit that no longer holds.
#: Every stage's own copy stays on its ``StageReport`` and its history node.
#:
#: ``FLOOR_HIT`` is ``BOUND_HIT`` on a floor (WP-1929), the same claim about
#: the same vector, so it is re-taken the same way.  Left out, a scale pressed
#: onto 0 in stage 1 and back in the interior at convergence keeps its stage-1
#: warning on the final result, which is WP-1310's defect come back.
#:
#: ``RESOLUTION_UNCONSTRAINED`` belongs here on a second fact and not only on
#: that one: it also reads *which* terms the stage freed, and staging is
#: **cumulative** (``Refinement`` § stages), so a plan that frees U, V, W once
#: still has them free at the last stage and the final guard re-takes the
#: finding.  A plan that turned them back off would drop it, which is the
#: intended reading — held at instrumental values is the remedy the paper
#: prescribes, not the fault.
#:
#: ``COVARIANCE_DIRECTION_DISCARDED`` (WP-1535) is a claim about the esds of the
#: **answer-producing** solve, which are the only ones a result quotes.  An
#: intermediate stage's cut is a different matrix (cumulative staging adds
#: columns), and unkeyed it was appended once per stage, so one persistent
#: combination printed as many copies as the plan has stages.
#:
#: ``ADP_NOT_POSITIVE_DEFINITE``, ``STEPHENS_STRAIN_NOT_POSITIVE``,
#: ``TEXTURE_NOT_POSITIVE`` and ``HUMP_TOO_NARROW`` read values the stage landed
#: on too, and join on WP-2002's closing stage: it makes every plan's last
#: declared stage an intermediate one, so a finding that stage raised and the
#: closing stage cleared would otherwise reach the result as a claim about an
#: answer that does not hold it (the generality judge, 2026-10-21).
_REVISABLE_CODES = ("BOUND_HIT", "FLOOR_HIT", "RESOLUTION_NOT_POSITIVE",
                    "RESOLUTION_UNCONSTRAINED",
                    "BISO_UNUSUALLY_LARGE", "BISO_NEGATIVE",
                    "COVARIANCE_DIRECTION_DISCARDED",
                    "ADP_NOT_POSITIVE_DEFINITE", "STEPHENS_STRAIN_NOT_POSITIVE",
                    "TEXTURE_NOT_POSITIVE", "PEAK_WIDTH_NOT_POSITIVE",
                    "HUMP_TOO_NARROW")


#: ``FLOOR_HIT``'s advice: the limit that carried load is a lower bound of
#: exactly 0, or W's Γ_G² clamp (``staged._at_zero_floor``, WP-1938).  A scale
#: or a width cannot go negative, so ``BOUND_HIT``'s "widen the bound" is wrong
#: there, and WP-1929 gave the floor its own code to carry this instead.  A
#: caller's ``min=0`` on a displacement parameter reaches it too: the 11-BM NAC
#: acceptance fit declares one, and its Biso stops there.  So the reasons name
#: what a negative B stands in for (``BISO_NEGATIVE``'s list) beside the
#: scale's and the width's.
_ZERO_FLOOR_SUGGESTION = (
    "Quote an upper limit instead of a value, or remove the parameter if its "
    "phase or term is unsupported. For a displacement parameter, check "
    "absorption, species and occupancy.")


def _guard_diagnostics(guard) -> list[Diagnostic]:
    """Guard findings as diagnostics — one prose message per :class:`GuardFinding`.

    The paths come from ``finding.paths`` (WP-1007).  They used to come from
    ``msg.split(" ")[0]``, which worked for the single-path findings and produced
    *nothing* for a correlation, since its rendered form leads with no single
    path — so ``where`` was empty on exactly the finding a client most wants to
    make clickable.  ``finding.value`` rides along as ``Diagnostic.value``
    (WP-1003) for the same reason.  Each ``message`` is a sentence built around
    ``str(finding)``, which is the old list entry and is pinned byte for byte.
    """
    out: list[Diagnostic] = []
    for finding in guard.high_correlations:
        out.append(Diagnostic(
            level="info", code="HIGH_CORRELATION",
            message=f"Correlated pair: {finding}.",
            where=list(finding.paths), value=finding.value,
        ))
    for finding in guard.at_bounds:
        if finding.code == "CONSTRAINT_ACTIVE":
            # an inequality block's rows on the answer (WP-2018 Q4), told by
            # ``_constraint_diagnostics``, which names what they hold
            continue
        path = str(finding)
        # the finding carries its code (``GuardFinding.at_bound``): a lower
        # limit of 0, or W's clamp, is a scale or width that cannot go
        # negative, which no wider bound can help (WP-1938, WP-1929)
        if finding.code == "FLOOR_HIT":
            out.append(Diagnostic(
                level="warning", code="FLOOR_HIT", where=list(finding.paths),
                value=finding.value,
                message=f"{path} refined to its floor{finding.detail}.",
                suggestion=_ZERO_FLOOR_SUGGESTION,
            ))
            continue
        out.append(Diagnostic(
            level="warning", code="BOUND_HIT", where=list(finding.paths),
            value=finding.value,
            message=f"{path} refined to its bound{finding.detail}.",
            suggestion="Widen the bound or fix the parameter.",
        ))
    for finding in guard.nonpositive_adps:
        msg = str(finding)
        out.append(Diagnostic(
            level="warning", code="ADP_NOT_POSITIVE_DEFINITE",
            where=list(finding.paths), value=finding.value,
            message=f"The anisotropic displacement tensor of {msg} is not "
                    "positive definite.",
            suggestion="Revert the site to an isotropic biso, check its "
                       "occupancy and species, or extend the fit range. Do "
                       "not report the tensor as measured.",
        ))
    for finding in guard.nonpositive_strain:
        msg = str(finding)
        out.append(Diagnostic(
            level="warning", code="STEPHENS_STRAIN_NOT_POSITIVE",
            where=list(finding.paths), value=finding.value,
            message=f"The Stephens strain coefficients of {msg} lie outside "
                    f"the physical cone.{finding.detail}",
            suggestion="Under solver='trf', refit with the default LM "
                       "driver, which holds σ²(M) ≥ 0 at every reflection, "
                       "in a joint fit too. A stage that frees the block "
                       "starts it inside the cone, moving a start outside it "
                       "onto the isotropic ray (StageResult."
                       "strain_start_moved). So under LM this finding means "
                       "no stage freed the block, or a later stage's "
                       "reflections left the cone: free it in the last stage. "
                       "Either refit "
                       "makes the coefficients "
                       "admissible, not measured, so compare a few starts "
                       "(StephensStrain.isotropic at different "
                       "microstrains). Do not report the S_HKL as measured. "
                       "This fit's other numbers (χ², cells, phase "
                       "fractions) also leaned on the reflections left with "
                       "no strain width; the share says how much of the "
                       "phase's m·|F|² they carry.",
        ))
    for finding in guard.nonpositive_peak_width:
        out.append(Diagnostic(
            level="warning", code="PEAK_WIDTH_NOT_POSITIVE",
            where=list(finding.paths), value=finding.value,
            message=f"The peak equation {finding} takes a width below zero.",
            suggestion="Bound the coefficients, or write the term so that it "
                       "cannot go negative, as a square or with max(x, 0). "
                       "The forward model floors a negative Γ_G², and a "
                       "negative Γ_L is no peak shape, so those reflections "
                       "do not carry the equation's width. Do not report the "
                       "coefficients as measured.",
        ))
    for finding in guard.nonpositive_texture:
        msg = str(finding)
        out.append(Diagnostic(
            level="warning", code="TEXTURE_NOT_POSITIVE",
            where=list(finding.paths), value=finding.value,
            message=f"The spherical-harmonics texture of {msg} goes below "
                    "zero.",
            suggestion="Lower the order, or hold the highest-order terms. "
                       "Under solver='trf' switch to the default LM driver, "
                       "which holds P positive at the reflections from a "
                       "start where it is positive there.",
        ))
    for finding in guard.unsupported_resolution:
        msg = str(finding)
        out.append(Diagnostic(
            level="warning", code="RESOLUTION_UNCONSTRAINED",
            where=list(finding.paths), value=finding.value,
            message=f"{msg}.",
            suggestion="Calibrate on a standard with instrument_calibrate (certified "
                       "cell held fixed) and save_instrument_profile, then "
                       "load_instrument_profile before this fit. Until then, "
                       "do not quote the widths, or any size or strain read "
                       "from them.",
        ))
    for finding in guard.flat_directions:
        # The axial pair is flat by the model's own symmetry, so staging the
        # two apart separates nothing and a tie is the third way out (WP-2012)
        axial = any({head + p for p in AXIAL_PATHS} == set(finding.paths)
                    for head in {p.partition("instrument.")[0]
                                 for p in finding.paths})
        out.append(Diagnostic(
            level="warning", code="FLAT_DIRECTION",
            where=list(finding.paths), value=finding.value,
            message=f"Flat direction: {finding}.",
            suggestion=(
                "Swapping S/L and H/L gives the same pattern, so freeing "
                "them in different stages does not help. Fix H/L at the "
                "receiving slit's height over the goniometer radius, or where "
                "the height is not known call "
                f"ref.tie_equal({list(finding.paths)}). If both started at one "
                "value, first refit from unequal values: a pair started equal "
                "stays equal, even where the data want two values. Do not "
                "quote either as measured from this fit."
                if axial else
                "Fix one at an independently known value and refine "
                "the other, or free them in different stages, and say "
                "in the result which one was held. Do not quote "
                "either as measured from this fit."),
        ))
    for finding in guard.discarded_directions:
        out.append(Diagnostic(
            level="warning", code="COVARIANCE_DIRECTION_DISCARDED",
            where=list(finding.paths), value=finding.value,
            message=f"{finding.message}, so these parameters have no esd.",
            suggestion="Free fewer of these parameters in one stage, hold the "
                       "ones known independently, or widen the fitted range, "
                       "and refit for their esds.",
        ))
    for finding in guard.large_biso:
        msg = str(finding)
        out.append(Diagnostic(
            level="info", code="BISO_UNUSUALLY_LARGE",
            where=list(finding.paths), value=finding.value,
            message=f"The displacement parameter {msg} is past the melting estimate.",
            suggestion="Check the species and occupancy on that site, the "
                       "absorption correction and the background flexibility "
                       "before you read it as motion. If the site is "
                       "genuinely mobile (a cavity cation, a superionic "
                       "sublattice), say so when you quote it.",
        ))
    for finding in guard.negative_biso:
        msg = str(finding)
        out.append(Diagnostic(
            level="warning", code="BISO_NEGATIVE",
            where=list(finding.paths), value=finding.value,
            message=f"The displacement parameter {msg} is below zero.",
            suggestion="Correct the likely cause (uncorrected absorption or "
                       "roughness, a wrong species or occupancy, a background "
                       "that bends at high angle), or hold B at a physical "
                       "value and say so in the result.",
        ))
    for finding in guard.nonpositive_resolution:
        msg = str(finding)
        out.append(Diagnostic(
            level="warning", code="RESOLUTION_NOT_POSITIVE",
            where=list(finding.paths), value=finding.value,
            message=f"{msg[:1].upper()}{msg[1:]} goes negative inside the "
                    "fitted range.",
            suggestion="Refit the resolution on a standard with its certified "
                       "cell held fixed (instrument_calibrate), or hold a loaded "
                       "instrument profile instead of refining its widths on "
                       "this pattern. Do not report the widths, or the "
                       "microstructure derived from them.",
        ))
    for finding in guard.narrow_humps:
        msg = str(finding)
        # ``detail`` is a bank hump at the schema's default width, which no
        # fit narrowed: say so, and ask for the width (#1548 round 6)
        what = (finding.detail
                or "has narrowed towards the instrumental resolution")
        out.append(Diagnostic(
            level="warning", code="HUMP_TOO_NARROW",
            where=list(finding.paths), value=finding.value,
            message=f"The declared background peak {msg} {what}.",
            suggestion=("Give the hump's fwhm in µs, the feature's width read "
                        "off the pattern, and free it in a stage. Until then "
                        "do not report these peak parameters as measured."
                        if finding.detail else
                        # a bank's census is FitReport.tof_unmatched (#1978),
                        # not the Layer 0 report this sentence names on a scan,
                        # and the width comparison asks the hump question
                        # directly (#1548 round 6)
                        "Add a second phase for a real unindexed line, or "
                        "compare the hump's width in µs with the narrowest "
                        "reflection near it in the pattern. Do not report "
                        "these peak parameters as measured."
                        if finding.bank else
                        "Add a second phase for a real unindexed line, or read "
                        "the unmatched-peak report in the FitReport's Layer 0. "
                        "Do not report these peak parameters as measured."),
        ))
    return out


_MAGNETIC_WIDTH_PATH = re.compile(
    r"^phases\.(\d+)\.magnetic_lor_(?:size|strain)$")


def _left_free(freed: list[str], stage: Stage) -> list[str]:
    """``freed`` without the paths ``stage``'s own ``turn_off`` fixes after it.

    ``_run_stage``'s order (WP-2208), for the plan checks that read
    ``would_free`` before a stage runs: a path the stage frees and fixes
    again is not one it refines.
    """
    if not stage.turn_off:
        return freed
    return [p for p in freed
            if not any(fnmatch.fnmatchcase(p, g) for g in stage.turn_off)]


def _held_moment_diagnostics(plan, table, structure: Structure,
                             mode: Mode) -> list[Diagnostic]:
    """``PLAN_FREES_NO_MOMENT`` — a plan that never frees a moment the
    structure carries, read before the first stage (WP-1418, issue #1082).

    Of the presets only ``magnetic_width`` and ``magnetic_structural`` name
    ``…moment.dof*``, so a magnetic phase under ``mccusker_default`` or
    ``mccusker_structural`` comes back with every moment at its start value,
    no esd and no row in ``result.parameters``.  Nothing else says so: the
    nuclear terms absorb what the held moment misplaces, and on #1082's
    synthetic child with the moment started 20 % high the fit reported a
    Biso finding instead.  One diagnostic per phase.  Its ``where`` holds two
    kinds of path: first the modulus path of each held site, the key a
    series' moment rows carry, so ``SEQUENTIAL_MOMENT_HOLD`` can name this
    as the cause on exactly the patterns it fired on; last the phase's
    ``scale``, which is not a site.  The scale is the coupling: a moment is measured against the nuclear intensity through the
    scale the two share (Halpern & Johnson 1939, Phys. Rev. 55, 898), so a
    held moment moves what the nuclear values beside it are read from, and
    that path is what a diagnostic's level under ``purpose="structure"`` or
    ``"qpa"`` is derived from (``purposes.py``; neither lists a moment path),
    where it would otherwise read ``info``.

    Asked of the table: every
    glob of :meth:`~rietx.strategy.staged.RefinementPlan.run_stages` through
    ``would_free``, so a moment a later stage frees, or a tie whose source a
    stage frees, counts as freed: what is asked is which rows the freed columns
    move (``ParameterTable.entry_reach``), a tie, a named variable and a
    formula alike (issue #2510).  **A moment the caller holds is theirs**
    (``Refinement.hold``, WP-1435): it is left out, and a phase whose every
    moment is held says nothing.  So is a moment whose every driver the caller
    holds, since no stage can free one.  Rietveld mode only, since Le Bail and
    Pawley force-fix every ``.atoms.`` path and compute no magnetic
    structure factor to hold.
    """
    if mode != "rietveld" or not any(_MOMENT_DOF.match(e.path)
                                     for e in table.entries):
        return []
    sites: dict[str, list[str]] = {}
    # a formula's row is locked against edits, and moves with its variables
    formula = table.derived_paths()
    reach = table.entry_reach()
    drivers: dict[str, list] = {}        # driven row -> the untied entries setting it
    for s in table.entries:
        if s.tie is None and s.path not in formula:
            for q in reach[s.path]:
                if q != s.path and _MOMENT_DOF.match(q):
                    drivers.setdefault(q, []).append(s)
    for e in table.entries:
        # a tied DOF takes no setting (WP-2341), so one whose every driver is
        # held is held with them
        if (_MOMENT_DOF.match(e.path) and not e.held
                and (not e.locked or e.path in formula)
                and not (e.path in drivers
                         and all(s.held for s in drivers[e.path]))):
            bases = sites.setdefault(e.path.split(".")[1], [])
            base = e.path.rsplit(".", 1)[0]
            if base not in bases:
                bases.append(base)
    if not sites:
        return []
    # what some stage leaves free, its own fixes taken out (WP-2208): a moment
    # a stage frees and fixes again never moves
    freed = [p for stage in plan.run_stages()
             for p in _left_free(table.would_free(stage.turn_on), stage)]
    moving = {q.split(".")[1] for p in freed for q in reach.get(p, [p])
              if _MOMENT_DOF.match(q)}
    start = table.decode(table.x0())
    out: list[Diagnostic] = []
    for ip, bases in sites.items():
        if ip in moving:
            continue
        atoms = structure.phases[int(ip)].atoms
        held = ", ".join(
            f"{atoms[int(b.split('.')[3])].label} "
            f"{abs(float(start.get(f'{b}.dof0', 0.0))):.4g} μ_B"
            for b in bases)
        names = sorted({s.path for q, sources in drivers.items()
                        if q.rsplit(".", 1)[0] in bases for s in sources
                        if is_variable_path(s.path) and not s.held})
        out.append(Diagnostic(
            level="warning", code="PLAN_FREES_NO_MOMENT",
            where=[*(f"{b}.dof0" for b in bases), f"phases.{ip}.scale"],
            message=(
                f"This plan frees no moment of phase {ip}; the moments are "
                f"held at their start ({held}), so they carry no esd and are "
                f"not refined values."),
            suggestion=(
                "Name phases.*.atoms.*.moment.dof* in a stage, or use "
                "plan=\"magnetic_structural\", which frees the moments before "
                "the coordinates and keeps them free to the end."
                + (f" A moment a variable drives moves only when the variable "
                   f"is freed: name {', '.join(names)} in a stage as well."
                   if names else ""))))
    return out


def _is_modulus_path(path: str) -> bool:
    """A moment's modulus row, the one moment quantity with an esd: the
    crystal-axis components are derived and carry none (WP-1327)."""
    return _MOMENT_DOF.match(path) is not None and path.endswith(".dof0")


def _columns_beside_widths(table) -> set[str]:
    """The free columns that could move a moment other than through a magnetic
    width: every one that reaches a model parameter which is not a width.

    A variable that drives only widths is out with them, and a column that
    drives a width **and** another parameter is in, since the other parameter
    could have moved the moment by itself.  Variables are dropped from the
    reach first, because the forward model never reads one.
    """
    return {column for column, reached in table.column_reach().items()
            if any(not is_variable_path(q) and not _MAGNETIC_WIDTH_PATH.match(q)
                   for q in reached)}


def _drivers(table, theta, paths: set[str]) -> dict[str, tuple]:
    """What moves each of ``paths`` at θ: its row over the free columns, scaled
    to a leading 1, as ``((column, coefficient), ...)``.

    Two rows with one driver are one measurement (:func:`_one_per_driver`).
    The scaling is what makes a follower at half its source the source's; the
    rounding is there for the division's last bits and nothing coarser.
    """
    if not paths:
        return {}
    columns = table.free_paths
    jac = table.local_jacobian(theta).tocsr()
    out: dict[str, tuple] = {}
    for i, e in enumerate(table.entries):
        if e.path not in paths:
            continue
        row = jac[i]
        terms = sorted((columns[j], float(c)) for j, c in
                       zip(row.indices, row.data, strict=True) if c != 0.0)
        # a row flat at this θ says nothing about its source: its own driver
        out[e.path] = tuple((c, round(x / terms[0][1], 9)) for c, x in terms) or (
            (e.path, 1.0),)
    return out


def _one_per_driver(drivers: dict[str, tuple]) -> list[str]:
    """One path per measurement: the first with each driver, a path that is its
    own column before one that follows it.

    The child asymmetric unit of a k != 0 supercell lists each orbit twice (the
    anti-translation pair), and a caller tying rows equal, or driving them from
    one variable, makes several rows one column.  They carry one measurement,
    so naming them all would repeat it.
    """
    first: dict[tuple, str] = {}
    for path in sorted(drivers, key=lambda q: (
            all(term[0] != q for term in drivers[q]), q)):
        first.setdefault(drivers[path], path)
    return sorted(first.values())


def _width_support_drivers(table, theta, values: dict, esds: dict,
                           ) -> dict[str, tuple]:
    """:func:`_drivers` of every moving magnetic width, with its value/esd.

    ``MAGNETIC_WIDTH_UNMEASURED`` judges that ratio.  A width tied to another by
    a factor has the other's; one tied with an offset has its esd and not its
    value, so it is judged by itself.
    """
    paths = {q for q in table.moving_paths if _MAGNETIC_WIDTH_PATH.match(q)}
    out = {}
    for path, driver in _drivers(table, theta, paths).items():
        esd = esds.get(path)
        ratio = round(float(values[path]) / esd, 6) if esd else None
        out[path] = (*driver, ("value/esd", ratio))
    return out


def _magnetic_width_rungs(held: dict[str, tuple], released: dict[str, tuple],
                          stage_free: list[set[str]],
                          stage_drivers: list[dict[str, tuple]],
                          ) -> list[MagneticWidthRungs]:
    """Both rungs of a plan that fitted each moment with the magnetic widths
    held, then free (WP-1343), for ``RefinementResult.magnetic_width_rungs``.

    No verdict (the maintainer's ruling on #1075, 2026-11-25): the shift
    between the rungs, in the held fit's esds, is ρ/√(1−ρ²) times the width's
    own value/esd in the linear regime, so it measures the width's
    correlation with the moment and not whether the width is real.  Both fits
    are kept and the reader decides which to quote.

    ``held`` is each moment's first stage with no magnetic width moving,
    ``released`` its last with one moving, both keyed by path and holding only
    stages that refined **that** moment.  A row needs both, the released stage
    the later one: a plan that freed the widths first has no held fit to set
    beside it unless a stage held them again.  Moments that one driver moved in
    every stage from the held one to the free one share a row
    (:func:`_one_per_driver`); one that moved by itself in between has its own.

    ``stage_free`` is each stage's free set.  A path in the held stage's own
    set moved in both fits, and one fixed in every stage after it has one value
    in both, so ``freed_between`` leaves out both.
    """
    # stages count from 1, so the held stage's own entry is ``[k1 - 1]``.  A
    # driver over several stages is their drivers in turn, the held and the
    # free stage always among them, flattened to the shape of one
    paths = [q for q in held.keys() & released.keys()
             if released[q][0] > held[q][0]]
    drivers = {q: tuple((c, x, k) for k in range(held[q][0], released[q][0] + 1)
                        for c, x in stage_drivers[k - 1].get(q, ()))
               for q in paths}
    out: list[MagneticWidthRungs] = []
    for path in _one_per_driver(drivers):
        k1, held_stage, m1, e1 = held[path]
        k3, free_stage, m3, e3, widths = released[path]
        out.append(MagneticWidthRungs(
            path=path, held_stage=held_stage, held_moment=float(m1),
            held_esd=None if e1 is None else float(e1),
            free_stage=free_stage, free_moment=float(m3),
            free_esd=None if e3 is None else float(e3),
            delta_moment=float(m3) - float(m1),
            widths={q: float(v) for q, (v, _e) in sorted(widths.items())},
            width_esds={q: None if e is None else float(e)
                        for q, (_v, e) in sorted(widths.items())},
            freed_between=sorted(
                set().union(*stage_free[k1:k3]) - stage_free[k1 - 1])))
    return out


def _dedup_high_correlations(
    hits: dict[tuple[str, frozenset], list[tuple[str, Diagnostic]]],
) -> list[Diagnostic]:
    """One ``HIGH_CORRELATION`` (and one ``FLAT_DIRECTION``) per pair.

    A pair that stays correlated fires on every stage that re-measures the
    Jacobian after it becomes free, so ``hits`` — built by the caller as it
    walks the stage loop — routinely holds several entries under one
    key.  A flat pair produces one of each code and they are keyed apart, so
    neither evicts the other.  Keeps the worst |ρ| (correlation only ever
    strengthens or weakens; the largest magnitude is the most informative
    one to show) and names every stage the pair was flagged in, because
    "still correlated at the last stage" and "correlated once, early, and
    never again" are different findings a client should be able to tell
    apart without re-running the fit.
    """
    out = []
    # ``.values()``, never an unpack of the key: a two-element ``frozenset``
    # unpacks into ``(code, pair)`` without complaint, so a caller still
    # passing the pre-WP-1311 key shape would be served silently rather than
    # raising.  Nothing here reads the key — the paths come off ``worst``.
    for stage_hits in hits.values():
        stage_names = list(dict.fromkeys(name for name, _ in stage_hits))
        worst = max(stage_hits, key=lambda sd: abs(sd[1].value))[1]
        message = worst.message if len(stage_names) == 1 else (
            f"{worst.message} Flagged in stages: {', '.join(stage_names)}.")
        out.append(Diagnostic(
            # worst.where, never list(pair): the dict key is a frozenset for
            # dedup only, and its iteration order is hash-randomized per
            # process — list(pair) could name the two paths in the opposite
            # order from the one worst.message already spelled them in
            level=worst.level, code=worst.code, message=message,
            where=list(worst.where), value=worst.value, suggestion=worst.suggestion))
    out.sort(key=lambda d: abs(d.value) if d.value is not None else 0.0, reverse=True)
    return out


def _rows_held(guard) -> list[GuardFinding]:
    """The guard's inequality-row findings (``staged.row_findings``), which
    ``CONSTRAINT_ACTIVE`` names."""
    return [f for f in guard.at_bounds if f.code == "CONSTRAINT_ACTIVE"]


def _constraint_diagnostics(stage_name: str, outcome,
                            rows: Sequence[GuardFinding] = ()) -> list[Diagnostic]:
    """`CONSTRAINT_ACTIVE` when the answer-producing stage pressed a constraint.

    ``rows`` is the stage's inequality-row findings (:func:`_rows_held`): the
    free columns the rows that hold the answer reach (``staged.row_findings``).  ``at_bound``
    reads True on them, and the message names them in the free vector's
    order (WP-2018 Q4: on a touching-truth LaB₆, and on the SRM 660c
    standard fit, the Γ_G² rows held U, V and W at the answer while nothing
    said so).  A stage whose rows shaped a step and let go holds nothing at
    the answer, and names nothing.  ``where`` carries the same paths, so
    the ``at_bound`` flag and the bound diagnostics stay set-equal (the
    root ``CLAUDE.md``'s pin; ``tests/test_result_rows.py``).  The ``at:``
    line that adds takes the standard fit's printout to 31 lines, the
    budget ``tests.reader_output`` has held since its own raise.

    Only the stage whose θ becomes the result is examined: earlier stages'
    counts are on their :class:`StageResult` rows, but a constrained step
    there shaped an intermediate state, not the reported values.  ``info`` rather
    than ``warning`` — landing on the cone face is what the constrained driver
    is *for* (the admissible optimum), but an agent must know the constraint
    was active rather than merely declared, because an active face means the
    coefficients are admissible, not measured (WP-0601: they still span
    ~100 % across starting seeds under both drivers).
    """
    n = getattr(outcome, "n_constraint_truncations", 0)
    if not n:
        return []
    # which block bound each step, by its label (WP-1938 D7): the Stephens
    # cone's end in ``.microstrain``, the Γ_G² floor's start with
    # ``instrument.profile (`` (the Γ_L floor's with ``instrument.profile
    # Lorentzian``).  A joint fit prefixes a pattern's block with
    # ``pattern.{h} `` (WP-1325), read past here.
    by = getattr(outcome, "truncated_by", None) or {}
    which = "; ".join(f"{label}: {k}" for label, k in sorted(by.items()))
    bare = [re.sub(r"^pattern\.\d+ ", "", label) for label in by]
    # No "restart, and quote what survives": a width on its floor survives
    # every restart, and the constraint set it all the same (WP-2005).
    advice = []
    if any(label.endswith(".microstrain") for label in bare):
        advice.append("The strain coefficients sit on the edge of what a "
                      "variance allows, so the constraint set part of them.")
    if any(label.startswith("instrument.profile (") for label in bare):
        advice.append("At some reflection the data asked for no Gaussian "
                      "width (the Γ_G² floor, 1e-8 deg²), so U, V, W and the "
                      "phase's Gaussian size and strain describe that floor.")
    held = list(dict.fromkeys(p for f in rows for p in f.paths))
    return [Diagnostic(
        level="info", code="CONSTRAINT_ACTIVE",
        message=(f"The bounded-LM driver held {n} step(s) on a linear "
                 f"inequality constraint"
                 + (f" ({which})" if which else "")
                 + f" in stage {stage_name!r}."
                 + (f" The answer sits on its rows, which hold "
                    f"{', '.join(held)}." if held else "")),
        suggestion=" ".join(advice) or None,
        where=held,
    )]


_STRAIN_ROW = re.compile(r"phases\.\d+\.microstrain\.")


def _strain_face_diagnostics(stage_name: str, outcome,
                             table: ParameterTable) -> list[Diagnostic]:
    """The marks on an S esd the strain tangent's floor moves (WP-2317 R11).

    Read off the answer-producing stage's ``LSQOutcome.face_esd_ratios``, the
    one test (``least_squares._face_esd_ratios``), never re-derived.  One
    finding per Stephens column, ``where`` the column and every row it
    reaches (``column_reach``, the C that carries an absent esd to the
    S_HKL rows), ``value`` the ratio.  Where the floor sets more than half
    the esd's variance (``floor_sets_esd``) the solve left it absent and
    ``STEPHENS_ESD_UNAVAILABLE`` says why: "if the number is meaningless and
    not useful for further work, we should not report it and indicate that
    it cannot be reported" (ruled 2026-12-02; the half, option (c), ruled
    2026-12-05).  Where it sets less, the number stays and
    ``STEPHENS_ESD_FACE_DEPENDENT`` says so.
    """
    ratios = getattr(outcome, "face_esd_ratios", None) or {}
    reach = table.column_reach() if ratios else {}
    out = []
    for path, ratio in sorted(ratios.items()):
        rows = [q for q in reach.get(path, [path]) if q != path]
        # an S row by its own short name; anything else a named variable
        # drives beside the block, by its whole path
        coefficients = ("the coefficients it sets ({})".format(", ".join(
            q.rsplit(".", 1)[-1] if _STRAIN_ROW.match(q) else q for q in rows)))
        sets = f" and {coefficients}" if rows else ""
        where = [path, *rows]
        if floor_sets_esd(ratio):
            out.append(Diagnostic(
                level="warning", code="STEPHENS_ESD_UNAVAILABLE",
                message=(f"{path}{sets} {'have' if rows else 'has'} no esd. In stage {stage_name!r} a "
                         f"reflection's strain variance sits on the strain "
                         f"cone's face, where its width has no slope. The esd "
                         f"computed there was mostly set by the floor the "
                         f"derivative reads that variance at: with the floor "
                         f"lowered tenfold it moved ×{ratio:.2f}, so the floor "
                         f"set more than half its variance. Quote these values "
                         f"without an esd."),
                where=where, value=ratio))
        else:
            out.append(Diagnostic(
                level="info", code="STEPHENS_ESD_FACE_DEPENDENT",
                message=(f"The esd of {path} rests in part on a reflection at "
                         f"the strain cone's face in stage {stage_name!r}, "
                         f"where the derivative reads the strain variance at a "
                         f"floor: with the floor lowered tenfold it moved "
                         f"×{ratio:.2f}. That part of it is the floor's "
                         f"convention" + (f", and {coefficients} carry it too."
                                          if rows else ".")),
                where=where, value=ratio))
    return out


def _covariance_diagnostics(stage_name: str, outcome, *,
                            answer: bool) -> list[Diagnostic]:
    """``COVARIANCE_UNAVAILABLE`` when a stage's esd computation raised after
    its solve returned (WP-1333, issue #225).

    One per stage, because the two cases say different things and a caller
    acts on only one of them.  On the **answer-producing** stage (``answer``)
    every esd on the result is absent — ``None``, the empty state the schema
    has always declared — and so is everything built on the covariance (QPA
    fractions' esds, geometry esds, the Bérar-Lelann factor's effect).  On an
    **intermediate** stage the reported values are untouched and what did not
    run is that stage's correlation guard, whose findings would have been read
    off the matrix that was never formed.  ``warning`` either way: an esd that
    is missing because its computation failed is not the same statement as one
    that is missing because the parameter was not refined, and only this
    diagnostic tells them apart.
    """
    error = getattr(outcome, "covariance_error", None)
    if error is None:
        return []
    if answer:
        consequence = ("Every esd, correlation and derived uncertainty on "
                       "this result is absent (None).")
        suggestion = ("Refit from the returned values with fewer free "
                      "parameters or a restraint, and quote the esds from "
                      "that fit.")
    else:
        consequence = ("This intermediate stage's guards ran without a "
                       "covariance.")
        suggestion = None
    return [Diagnostic(
        level="warning", code="COVARIANCE_UNAVAILABLE", where=[stage_name],
        message=(f"Stage {stage_name!r} returned ({outcome.status}), but its "
                 f"esd computation raised {error}. {consequence}"),
        suggestion=suggestion,
    )]


def _degenerate_cell_diagnostics(rows: list[tuple[str, int]]) -> list[Diagnostic]:
    """``CELL_DEGENERATE_PROBE`` when any stage's search reached a degenerate
    cell (issue #283).

    Unlike :func:`_constraint_diagnostics`, every completed stage is summed
    here rather than only the answer-producing one: a degenerate probe is a
    fact about the *search's* robustness (it was reached and pushed back out,
    never a value that entered the reported parameters — see
    ``_DegenerateCellGuard``), not about whether the final point is
    admissible, so it is worth surfacing wherever it happened, including a
    ``cell`` stage that ran and converged before a later stage produced the
    answer.  ``info``, not ``warning``: the guard already contained it before
    it reached the caller, so however common it is on a given fit — ``Cell``
    declares no bounds of its own, so an underdetermined cell stage may reach
    this often, not rarely — nothing about the reported values is in
    question.
    """
    hits = [(name, n) for name, n in rows if n]
    if not hits:
        return []
    total = sum(n for _, n in hits)
    where = [name for name, _ in hits]
    return [Diagnostic(
        level="info", code="CELL_DEGENERATE_PROBE",
        message=(f"The search reached {total} degenerate cell trial(s) "
                 f"(zero or negative volume) in stage(s) "
                 f"{', '.join(repr(n) for n in where)} and pushed each one "
                 "back out."),
        where=where, value=float(total),
    )]


def _origin_diagnostics(table: ParameterTable,
                        stage_results: list[StageResult] | None = None, *,
                        canonical=None,
                        origins: Iterable[tuple[str, CompiledOrigin | None]]
                        | None = None) -> list[Diagnostic]:
    """``ORIGIN_FIXED_ON_POLAR_AXIS`` and ``ORIGIN_NOT_FIXED``, read off the table.

    The table is the authority for what it holds and why
    (``ParameterTable.origin_holds``/``origin_unfixed``, WP-1912), so this
    only words it: per phase, the space group, each floating direction, and
    the atom whose DOF holds it.

    With ``stage_results`` (a fit) a phase is reported only where its fix
    mattered, which is where a stage freed a column that moves one of the
    phase's coordinates.  That is read off the table's reach
    (``ParameterTable.entry_reach``), never off DOF names, so a named variable
    driving the DOFs counts and a Le Bail stage, whose coordinates the mode
    force-fixes out of ``freed``, does not (root CLAUDE.md, "a freeze resting on
    flatness needs the other reading of C").  A hold is reported where such a
    stage's ``turn_on`` also matched it (``StageResult.blocked_by_hold``), an
    unfixed direction wherever such a stage ran.  Without stage results
    (:meth:`Refinement.hold_floating_origin`) every declaring phase that holds
    or cannot hold is reported, that being the question the verb asks, and
    so is a ``"centroid"`` phase's declaration, which the verb leaves alone.

    ``canonical`` is a joint fit's (``joint._joint_origin_findings``): the
    name a held row carries in the joint fit, for ``where`` and the message.

    ``origins`` is ``(stage name, model.origin)`` per solve, the restraint a
    ``"centroid"`` phase's stages ran with (Flack & Schwarzenbach 1988); a
    stage that re-solved after a release lists both solves under its name.  A
    phase one of them restrained gets one ``ORIGIN_FIXED_ON_POLAR_AXIS``,
    worded from the **last** solve that restrained it: its weights are the
    ones the answer's covariance was read with.  A solve that could not slide
    the phase built no row, so it says nothing, which is the hold's "only
    where it mattered" read off the restraint itself, and a stage whose
    second solve could not slide the phase is still named for its first
    (WP-2029).
    """
    name = canonical or (lambda p: p)
    phases = table.origin_phases
    if not phases:
        return []
    holds = table.origin_holds
    unfixed = table.origin_unfixed
    reach = table.entry_reach() if stage_results is not None else {}
    # phase → (every stage that restrained it, the last one's rows)
    restrained: dict[int, tuple[list[str], OriginPhaseRows]] = {}
    for stage_name, block in origins or ():
        for rows_of in (block.phases if block is not None else ()):
            stages = restrained.get(rows_of.phase, ([], None))[0]
            if stage_name not in stages[-1:]:
                stages = [*stages, stage_name]  # one stage's two solves, once
            restrained[rows_of.phase] = (stages, rows_of)
    out: list[Diagnostic] = []
    for ip, rec in sorted(phases.items()):
        if ip in restrained:
            out.append(_centroid_finding(rec, *restrained[ip], name))
        held = [p for f in rec.directions for p, (jp, g) in holds.items()
                if jp == ip and g == f]
        if stage_results is None and rec.mode == "centroid":
            # the verb's question, asked of a phase it leaves as declared
            # (WP-2029): the directions no hold and no flat walk took
            # and only where the columns a stage could free slide the phase
            # alone: a caller's tie or hold that fixes it builds no restraint
            taken = {g for jp, g in holds.values() if jp == ip}
            origin_rows = table._origin_rows()
            left = [f for f in rec.directions
                    if f not in taken and f not in unfixed.get(ip, [])
                    and table._origin_floats(rec, f, origin_rows)]
            if left:
                out.append(_centroid_declared_finding(ip, rec, left, name))
        rows = set(rec.coords) | set(rec.labels)
        moving = [sr for sr in stage_results or []
                  if any(rows.intersection(reach.get(p, [p])) for p in sr.freed)]
        if stage_results is None:
            report_held, report_lost = bool(held), True
        else:
            report_held = any(set(held) & set(sr.blocked_by_hold) for sr in moving)
            report_lost = bool(moving)
        if held and report_held:
            axes = ", ".join(str(list(holds[p][1])) for p in held)
            named = ", ".join(f"{name(p)} ({rec.labels[p]})" for p in held)
            out.append(Diagnostic(
                level="info", code="ORIGIN_FIXED_ON_POLAR_AXIS",
                message=(f"Phase {ip} ({rec.space_group}) has a floating "
                         f"origin along {axes}, and {named} "
                         f"{'is' if len(held) == 1 else 'are'} held."),
                where=[name(p) for p in held],
                suggestion=("Call unhold() to let the whole structure slide "
                            "again. The fit then has a flat direction "
                            "(FLAT_DIRECTION).")))
        lost = unfixed.get(ip, [])
        if lost and report_lost:
            axes = ", ".join(str(list(f)) for f in lost)
            out.append(Diagnostic(
                level="warning", code="ORIGIN_NOT_FIXED",
                message=(f"Phase {ip} ({rec.space_group}) floats along {axes}, "
                         f"and no atom has an untied, unheld coordinate DOF "
                         f"that a shift along it moves."),
                where=[f"phases.{ip}"],
                suggestion=("Call hold() on what the tied coordinates follow "
                            "(a variable, say), or tie one of them to a "
                            "constant.")))
    return out


def _centroid_declared_finding(ip: int, rec, axes, name) -> Diagnostic:
    """``ORIGIN_FIXED_ON_POLAR_AXIS`` for a phase declaring ``"centroid"``,
    asked before any fit (:meth:`Refinement.hold_floating_origin`, WP-2029).

    The verb leaves a declared phase alone, and a ``[]`` would read as "no
    polar phase here".  So it says what the declaration does instead: each
    stage whose free set slides the phase along ``axes`` restrains the
    weighted centroid of its sites (Flack & Schwarzenbach 1988).  No weights
    are quoted, since they are measured per stage from the data.
    """
    where = list(dict.fromkeys(name(p) for f in axes for p in rec.candidates[f]))
    shown = ", ".join(str(list(f)) for f in axes)
    return Diagnostic(
        level="info", code="ORIGIN_FIXED_ON_POLAR_AXIS",
        message=(f"Phase {ip} ({rec.space_group}) declares "
                 f"floating_origin='centroid', and hold_floating_origin() "
                 f"left it so. Each stage that frees its coordinates along "
                 f"{shown} restrains the weighted centroid of its sites "
                 f"(Flack & Schwarzenbach 1988)."),
        where=where,
        suggestion=("Set Phase.floating_origin to 'hold' to quote the "
                    "coordinates against one atom."))


#: how many sites ``ORIGIN_FIXED_ON_POLAR_AXIS`` names with their weights
#: before it counts the rest
_CENTROID_SITES_NAMED = 12


def _centroid_finding(rec, stages: list[str], rows: OriginPhaseRows,
                      name) -> Diagnostic:
    """``ORIGIN_FIXED_ON_POLAR_AXIS`` for a phase a centroid restraint fixed.

    Names what the restraint was built from: the phase, the space group, the
    directions, the stages, and each site with its normalised coefficient
    aₙ/Σa in the last of them (Flack & Schwarzenbach 1988, eq 9's weights,
    from eq 21), plus the clip where (A5) had no solution.  ``where`` is the
    DOFs a shift along the directions moves, the coordinates the restraint
    ties together.  Each stage restrains its own weighted centroid to where
    that stage began, and the restrained solve keeps eq 9 (eq 11); the weights
    are re-measured per stage, so the origin is fixed within each solve, not
    pinned to where the first stage began.
    """
    axes = ", ".join(str(list(f)) for f in rows.axes)
    share = rows.a / rows.a.sum()
    named = [f"{label} {w:.3f}" for label, w in zip(rows.labels, share,
                                                      strict=True)]
    if len(named) > _CENTROID_SITES_NAMED:
        named = named[:_CENTROID_SITES_NAMED] + [
            f"and {len(named) - _CENTROID_SITES_NAMED} more"]
    message = (f"Phase {rows.phase} ({rows.space_group}) has a floating origin "
               f"along {axes}. {_stage_list(stages).capitalize()} "
               f"restrained the weighted centroid of its sites to where it "
               f"stood (Flack & Schwarzenbach 1988), with weights "
               f"{', '.join(named)}. Every coordinate along it is refined and "
               f"keeps an esd.")
    if rows.clipped is not None:
        message += (f" No weighting met eq 21 exactly: (A5) fails because "
                    f"{rows.clipped}'s curvature exceeds the others' "
                    f"combined. {rows.clipped} was clipped to just below "
                    f"them, so the restraint is close to a hold on "
                    f"{rows.clipped}.")
    elif not rows.converged:
        message += (" The weights met eq 21 only approximately. This changes "
                    "the spread of the esds and leaves the fixed origin "
                    "alone.")
    where = list(dict.fromkeys(name(p) for f in rows.axes
                               for p in rec.candidates[f]))
    return Diagnostic(
        level="info", code="ORIGIN_FIXED_ON_POLAR_AXIS",
        message=message, where=where,
        suggestion=("Set Phase.floating_origin to 'hold' to quote the "
                    "coordinates against one atom, or to None to let the "
                    "structure slide (FLAT_DIRECTION)."))


def _hold_diagnostics(stage_results: list[StageResult],
                      skip: Iterable[str] = ()) -> list[Diagnostic]:
    """``HOLD_BLOCKED_PLAN`` — which declaration won, and over what.

    A stage's ``turn_on`` glob and a caller's ``Refinement.hold`` can name the
    same parameter, and one of them has to lose.  The hold wins, and the point
    of this WP is that the loss is said out loud (issue #211).  Before it, the
    glob won and nothing reported it: a certified cell pinned for a
    calibration was refined anyway, ``RefinementResult.parameters`` said
    ``vary=True``, and the model it was fitted from went on saying ``False``.

    ``info``, for the reason :func:`_degenerate_cell_diagnostics` is: the run
    did exactly what the caller declared, so nothing about the reported values
    is in question.  It fires anyway, because a plan quietly doing less than
    it says is the half a caller cannot see. Reading it as a fault of the plan
    is wrong — a preset frees the cell because most fits want that, and a hold
    is how one fit says it does not.

    Keyed on the *paths*, one diagnostic for the fit rather than one per
    stage: a cumulative plan names the same glob in several stages and a
    per-stage code would print the same sentence four times.  ``where`` is
    the union, and the message names the stages so a caller can still see
    which ones asked.

    This is the discriminator WP-1310 could not build.  ``vary=False`` is the
    default rather than a decision, so "declared fixed and freed by a plan"
    named 8 of 16 paths on an ordinary LaB6 fit; a hold is only ever
    deliberate, so the set here is the caller's own declarations and nothing
    else.

    ``skip`` names the exceptions, which stay on
    ``StageResult.blocked_by_hold``, being holds that blocked a glob.  One is
    a path the table holds to fix a floating origin
    (``ParameterTable.origin_holds``, WP-1912): :func:`_origin_diagnostics`
    reports it, with the direction and the atom, and its advice differs from
    this one's.  The other is a tube's wavelength under
    ``instrument_calibrate``, which the anode's name fixed.  Every laboratory
    calibration has it, so naming it tells no fit from another (WP-2358; ruled
    2026-10-23, ``docs/rulings.md``).
    """
    skip = set(skip)
    by_path: dict[str, list[str]] = {}
    for sr in stage_results:
        for path in sr.blocked_by_hold:
            if path not in skip:
                by_path.setdefault(path, []).append(sr.name)
    if not by_path:
        return []
    where = sorted(by_path)
    stages = sorted({n for names in by_path.values() for n in names})
    n = len(where)
    return [Diagnostic(
        level="info", code="HOLD_BLOCKED_PLAN",
        message=(f"{n} held parameter{'' if n == 1 else 's'} "
                 f"{'was' if n == 1 else 'were'} matched by the turn_on glob "
                 f"of stage{'' if len(stages) == 1 else 's'} "
                 f"{', '.join(repr(s) for s in stages)} and stayed fixed: "
                 f"{', '.join(where[:5])}{'…' if n > 5 else ''}."),
        where=where, value=float(n),
        # a row the model fixes (vary=False, WP-2341) is held the same way,
        # and unhold() does not release it
        suggestion=("If you meant the plan to refine them, call unhold() on one "
                    "held with hold(), or set the vary of one the model fixes "
                    "(vary=False) to None or True."),
    )]


#: a joint fit's pattern scope, stripped to compare a path with the model's
_HIST_SCOPE = re.compile(r"^pattern\.\d+\.")


def _parent_strain_held_diagnostics(stage_results: list[StageResult],
                                    free: Iterable[str],
                                    structure: Structure) -> list[Diagnostic]:
    """``PARENT_STRAIN_HELD`` — a parent cell's edges refined with a Γ strain held.

    ``phases.*.cell.*`` reaches the parent's cell edges of a
    ``Phase.parent_cell`` phase and never a strain (WP-1419): while the
    child's atoms and moments keep the parent's symmetry a strain at zero is a
    stationary point, and a distortion gives it only a small gradient there
    (measured 2e-3 of the peak at a 0.01 coordinate; 8e-14 on the parent's
    positions), so a plan written for an ordinary phase
    should refine the cell the way a user expects.  A competent refiner can
    still want the strain freed, so the hold is said aloud, as a hold is
    (:func:`_hold_diagnostics`, DESIGN.md § Rules, 1): one finding per phase
    whose edges were free in some stage while one of its strains was not,
    naming the held strain paths and the verbs that free them.  ``info``: the
    run did what its plan said.

    ``free`` is the answer's free paths and the stages' ``freed`` lists add
    what an earlier stage freed, so an edge freed and later held is still
    counted; a joint fit's ``pattern.h.`` scope is stripped.
    """
    def bare(path: str) -> str:
        return _HIST_SCOPE.sub("", path)

    freed = {bare(p) for p in free}
    for sr in stage_results:
        freed.update(bare(p) for p in sr.freed)
    out: list[Diagnostic] = []
    for ip, phase in enumerate(structure.phases):
        declared = phase.parent_cell
        if declared is None or not declared.strain:
            continue
        edges = [f"phases.{ip}.parent_cell.cell.{n}"
                 for n in ("a", "b", "c", "alpha", "beta", "gamma")]
        if not any(e in freed for e in edges):
            continue
        held = [f"phases.{ip}.parent_cell.strain.{j}"
                for j in range(len(declared.strain))
                if f"phases.{ip}.parent_cell.strain.{j}" not in freed]
        if not held:
            continue
        n = len(held)
        values = [declared.strain[int(p.rsplit(".", 1)[1])].value for p in held]
        out.append(Diagnostic(
            level="info", code="PARENT_STRAIN_HELD",
            message=(f"phase {ip}'s parent cell was refined with {n} Γ strain"
                     f"{'' if n == 1 else 's'} held at "
                     f"{', '.join(repr(v) for v in values)}: {', '.join(held)}.  "
                     f"The cell glob never frees a strain, so the child's cell "
                     f"is the parent's carried through the transform with no "
                     f"shear beyond the held value."),
            where=held, value=float(n),
            suggestion=("To test for a strain, seed it off zero with set_values "
                        "(zero is a stationary point while the atoms keep the "
                        "parent's symmetry, and a distortion gives it only a "
                        "small gradient there), then free "
                        "'phases.*.parent_cell.strain.*' in a stage's turn_on."),
        ))
    return out


def _instrument_width_held_diagnostics(stage_results: list[StageResult],
                                       n_patterns: int | None = None
                                       ) -> list[Diagnostic]:
    """``INSTRUMENT_WIDTH_HELD`` — the answer's specimen widths are what a held
    instrument width leaves (WP-2225, ruled by the maintainer 2026-11-20).

    The instrument width hold (:func:`_hold_width_twins`, WP-2002) fixes an
    instrument width for a stage whenever a specimen width with its angular
    shape is free beside it, since the data fix only the pair's sum
    (Caglioti, Paoletti & Ricci 1958, *Nucl. Instrum.* **3**, 223: Gaussian
    variances add, Lorentzian FWHMs add).  The held value is whatever an
    earlier stage left, or the start.  So the specimen width is the remainder
    of a split that the plan's stage order chose, and two starts disagree on
    it by several of its own esds (5.11 on cpd-1a's fluorite ``lor_strain``,
    WP-2225 task 1).  The held paths are not measurements and leave
    ``RefinementResult.parameters`` (WP-1999), so without this finding the
    split prints nowhere.

    Said aloud as a package-made hold is (:func:`_phase_support_diagnostics`
    for the absent-phase hold, :func:`_hold_diagnostics` for a caller's):
    read off the **last** stage's :attr:`~StageResult.width_twins_held`,
    because the answer is that stage's, and exact, with no threshold.  One
    finding per fit.  ``where`` is the held instrument widths, then the
    specimen widths beside them; ``value`` the count of held instrument
    widths.  The message names a width term by its letter (U, X, Y) and any
    other column, such as a ``vars.`` one, by its path.  A joint fit's
    per-pattern copies of one term are one name with their patterns, in the
    joint fit's pattern-list wording ("X in every pattern", "X in patterns
    0, 2", capped at ten), since a default joint fit holds one copy per
    pattern; ``n_patterns`` is the joint fit's, for "every".  A specimen width
    beside it is named bare, and ``where`` carries every row.  Each held
    width is named with the latest stage whose ``freed`` lists it, which is
    the stage whose value it keeps, or whose ``seeded`` lists it, since a stage
    seeds a floored width before the hold reads it; or its start where none
    did.  The
    specimen widths' esds are left as they are: they are conditional on the
    held values, and whether they should say so is WP-2219's question.
    ``summary(deliverable="microstructure")`` marks the readings not
    quotable while this fires (:func:`_microstructure_lines`).
    """
    if not stage_results:
        return []
    last = stage_results[-1]
    beside = last.width_twins_held or {}
    if not beside:
        return []
    held = sorted(beside)
    specimen = sorted({t for path in held for t in beside[path]})

    def source(path: str) -> str:
        # a stage seeds before it holds, so a floored width held in the stage
        # that seeded it keeps the seed; one the stage refined keeps its answer
        for sr in reversed(stage_results):
            if path in sr.freed:
                return f"stage {sr.name!r} left"
            if path in (sr.seeded or {}):
                return f"stage {sr.name!r} seeded"
        return "the fit started from"

    def letter(bare: str) -> str:
        # instrument.profile.u reads as U; a vars. column keeps its path
        head, _, tail = bare.rpartition(".")
        return tail.upper() if head == "instrument.profile" else bare

    def owner(path: str) -> int | None:
        # a joint fit's pattern.<h>. row; a shared or single-fit row has none
        return None if _unscoped(path) == path else int(path.split(".", 2)[1])

    def in_patterns(hs: list[int]) -> str:
        # the joint fit's pattern-list wording, capped at ten (WP-2028)
        if not hs:
            return ""
        if n_patterns is not None and n_patterns > 1 and len(hs) == n_patterns:
            return " in every pattern"
        shown = ", ".join(str(h) for h in hs[:10])
        more = f" and {len(hs) - 10} more" if len(hs) > 10 else ""
        return f" in pattern{'' if len(hs) == 1 else 's'} {shown}{more}"

    def grouped(paths: list[str]) -> dict[str, list[int]]:
        # one entry per term, with the patterns whose own copy it is
        out: dict[str, list[int]] = {}
        for path in paths:
            hs = out.setdefault(_unscoped(path), [])
            if owner(path) is not None:
                hs.append(owner(path))
        return out

    def names(paths: list[str]) -> list[str]:
        return [letter(bare) + in_patterns(sorted(hs))
                for bare, hs in grouped(paths).items()]

    by_source: dict[str, list[str]] = {}
    for path in held:
        by_source.setdefault(source(path), []).append(path)
    n = len(held)
    if len(by_source) == 1:
        kept = (f"The held value{' is the one' if n == 1 else 's are the ones'} "
                f"{next(iter(by_source))}")
    else:
        kept = "The held values are " + "; ".join(
            f"the ones {phrase} for {' and '.join(names(paths))}"
            for phrase, paths in by_source.items())
    terms = names(held)
    named = terms[0] if len(terms) == 1 else f"{', '.join(terms[:-1])} and {terms[-1]}"
    pairs = "; ".join(
        f"{name} with " + ", ".join(dict.fromkeys(
            _unscoped(t) for path in held if _unscoped(path) == bare
            for t in beside[path]))
        for name, bare in zip(terms, grouped(held), strict=True))
    return [Diagnostic(
        level="warning", code="INSTRUMENT_WIDTH_HELD",
        where=held + specimen, value=float(n),
        message=(f"The last stage, {last.name!r}, held the instrument width "
                 f"term{'' if n == 1 else 's'} {named} fixed because a specimen "
                 "width with the same angular shape was free beside "
                 f"{'it' if n == 1 else 'each'}: {pairs}.  {kept}.  The data fix "
                 "only each pair's sum, so the specimen widths are the remainder of a "
                 "split that the plan's stage order chose.  Their esds are "
                 "conditional on the held "
                 "instrument values."),
        suggestion=("To measure the specimen widths, calibrate the instrument on a "
                    "standard first: fit it with the instrument_calibrate plan, its certified "
                    "cell held, and save_instrument_profile.  Then "
                    "load_instrument_profile here and refine with a sample-only plan "
                    "such as sample_refine."),
    )]


def _variable_not_freed_diagnostics(stage_results: list[StageResult],
                                    table: ParameterTable,
                                    mode: "Mode | Sequence[Mode]" = "rietveld"
                                    ) -> list[Diagnostic]:
    """``VARIABLE_NOT_FREED`` — a variable other parameters follow that no
    stage of the plan freed (WP-2101, ruled by the maintainer 2026-11-19).

    In a single fit no stage frees a ``vars.`` row unless its ``turn_on``
    names it: a stage reaching a
    tied parameter skips it, since the freedom sits with the variable.  So a
    tie onto a variable, linear or a formula (WP-2118), under a preset plan
    ends the fit with the variable at its start and everything following it
    set from that start, and nothing said so.  The joint fit's equation-level
    reading of the same fact is ``joint._parametric_not_freed_diagnostics``.

    One warning per fit naming every such variable, with its start and what
    follows it (``ParameterTable.entry_reach``, through chains and formula
    blocks): ``where`` the variables, ``value`` how many.  A variable nothing
    follows is left out, since holding it changes nothing.  A tied variable
    has no freedom of its own and is left out too: its sources are the ones
    named.  So is one setting only what ``mode`` force-fixes
    (:func:`mode_fixed_column`): ``_run_stage`` drops it from every stage, so
    no ``turn_on`` could free it.  So is one the caller fixed (``vary=False``,
    which ``Refinement.hold`` writes too, read off the table through
    :meth:`ParameterTable.held_by`): that says the start is meant.  The 2026-11-19
    ruling kept the warning where ``False`` was also the default; an
    undecided variable is ``None`` now and still warns (WP-2341).  "Freed" is every stage's ``freed``
    and ``held`` together, as the joint reading counts it.  A report with no
    action (DESIGN.md Rule 4).
    """
    ever = {p for sr in stage_results for p in (*sr.freed, *sr.held)}
    unfreed = [e for e in table.entries
               if is_variable_path(e.path) and e.tie is None and e.path not in ever
               and table.held_by(e.path) != "caller"]
    if not unfreed:
        return []
    reach = table.entry_reach()
    idle = []
    for e in unfreed:
        follow = [q for q in reach.get(e.path, ()) if q != e.path]
        if follow and not mode_fixed_column(follow, mode):
            idle.append((e, follow))
    if not idle:
        return []

    def one(e, follow: list[str]) -> str:
        shown = ", ".join(follow[:5])
        more = f" and {len(follow) - 5} more" if len(follow) > 5 else ""
        return f"{e.path} (start {e.value:.6g}; sets {shown}{more})"

    many = len(idle) > 1
    return [Diagnostic(
        level="warning", code="VARIABLE_NOT_FREED",
        where=[e.path for e, _ in idle], value=float(len(idle)),
        message=(f"No stage freed {f'{len(idle)} variables' if many else 'a variable'} "
                 f"that other parameters follow: "
                 f"{'; '.join(one(e, f) for e, f in idle)}. {'Each' if many else 'It'} "
                 "kept its starting value, so the parameters that follow it are set "
                 "from that start and the data did not measure them."),
        suggestion=("A plan frees a variable only where a stage's turn_on names it, "
                    "such as a stage turning on vars.*."))]


#: an atom's coordinate, which a site-symmetry table drives through
#: ``….dof.k`` rather than freeing directly
_COORDINATE_PATH = re.compile(r"^(phases\.\d+\.atoms\.\d+)\.[xyz]$")


def _stage_list(names: list[str]) -> str:
    """``stage 'a'`` or ``stages 'a', 'b'``, for a per-path diagnostic."""
    return (f"stage {names[0]!r}" if len(names) == 1 else
            f"stages {', '.join(repr(s) for s in names)}")


def _path_hint(path: str, known, instrument=None) -> str:
    """The spelling a caller most likely meant by an unknown ``path``, or ``""``.

    ``STAGE_PATH_UNKNOWN``'s two answers, for the verbs that take a path
    (WP-1951): a spelling a release retired is named with its current one
    (:func:`~rietx.params.vector.retired_spelling`), and anything else gets
    the nearest real path (:mod:`rietx._nearmiss`).  Before this the verbs
    answered ``instrument.zero`` with the bare refusal, and ``set_vary`` with
    nothing at all.

    A third answer comes between them (WP-2087): a path of an opt-in
    correction its owner does not declare names the declaration
    (:func:`rietx.help.undeclared_opt_in`).  The nearest real path answered
    ``phases.0.extinction`` with ``phases.0.lor_strain``.  ``instrument``
    lets a correction one geometry takes (roughness) answer too; without it
    that correction gets the nearest path, never a declaration that raises.
    """
    current = retired_spelling(path)
    if current is not None:
        return _retired_words(current)
    if (hit := undeclared_opt_in(path, known, instrument)) is not None:
        row, owner = hit
        # "a parameter of", never "exists once declared": an indexed family
        # (a texture term, a Stephens or ADP DOF) need not hold this index
        return (f"it is a parameter of {row.name}, which {_owner_words(owner)} "
                f"does not declare. Declare it with {row.declaration}.")
    return did_you_mean(path, known, n=1)


def _retired_words(current: str) -> str:
    """The clause naming a retired spelling's current one, for an unknown path."""
    return f"it is a spelling retired after v1.2, now spelled {current!r}."


def _empty_match_findings(verb: str, globs, known, *,
                           lists: str = "Refinement.parameters()",
                           literals: bool = False,
                           instrument=None) -> list[str]:
    """What a glob verb warns for each pattern matching no path in ``known``.

    Rule 4's empty match (WP-2303): a pattern the caller passed that names no
    parameter at all is most likely a typo, and the verb's ``[]`` cannot say
    so, since ``[]`` is also the answer to a pattern whose rows were declined
    or were already as asked.  Those stay silent: a repeated ``hold`` matched
    and changed nothing.  Literals are left out, as every verb has raised on
    an unknown one before this is asked.  A plan's ``turn_on`` never comes
    here, because a plan's glob may reach a component the model does not
    declare (WP-1414).  ``verb`` is the sentence's subject and past tense
    (``"hold held"``).  Order kept, repeats dropped.  ``lists`` names the call that prints every
    path, for the pointer: a joint fit's rows are named as
    ``JointRefinement.parameters()`` prints them.

    A retired spelling is named with its current one; any other pattern is
    pointed at the full list, because the nearest *path* to a pattern is
    rarely the pattern the caller meant.  A pattern with a ``[`` is told why
    first, as the manual's parameter-table page warns: fnmatch reads
    ``phases[0]`` as a set of characters, and no name has brackets.  Where
    writing each ``[N]`` as ``.N`` gives a pattern that matches, that pattern
    is named in place of the list.

    ``literals=True`` judges a literal path as well, for a surface that never
    raised on an unknown one: ``suggest``'s ``include``/``exclude`` and a
    series' ``carry``, where a misspelt literal was as silent as a glob.  A
    literal takes the hint the raising verbs give (:func:`_path_hint`, which
    reads ``instrument``), the list pointer only where there is none.
    """
    out = []
    for glob in dict.fromkeys(globs):
        if (is_literal_path(glob) and not literals) or any(fnmatch.fnmatchcase(p, glob)
                                        for p in known):
            continue
        current = retired_spelling(glob)
        hint = (_path_hint(glob, known, instrument) if is_literal_path(glob)
                else _retired_words(current) if current is not None else "")
        if hint:
            tail = f" {hint[:1].upper()}{hint[1:]}"
        else:
            tail, pointer = "", f" {lists} lists every path."
            if "[" in glob:
                tail = (" No parameter name contains square brackets, and a "
                        "glob reads [...] as a set of characters.")
                dotted = re.sub(r"\[(\d+)\]", r".\1", glob)
                if dotted != glob and any(fnmatch.fnmatchcase(p, dotted)
                                          for p in known):
                    pointer = f" Written with dots, the pattern is {dotted!r}."
            tail += pointer
        out.append(f"{verb} nothing for {glob!r}, which matches no parameter "
                   "of this model." + tail)
    return out


def _warn_each(messages: list[str]) -> None:
    """Warn each of ``messages`` at the caller of the public verb calling this."""
    for message in messages:
        warnings.warn(message, UserWarning, stacklevel=3)


def _check_declaration(declare, known, instrument, where: str, *,
                       targets=(), stacklevel: int = 3,
                       variables_known: bool = False) -> set[str]:
    """Check a :class:`~rietx.schemas.declaration.Declaration`'s globs against
    a model's ``known`` paths, before any fit (WP-2300); return the held paths.

    Rule 4's two refusals, as :meth:`Refinement.hold` makes them: an unknown
    literal path raises, and a glob matching no parameter warns.  A named
    variable (``vars.``) is left to the fit unless ``variables_known``, since
    a series declares one in its ``constrain`` hook, after this check; the
    joint call has every variable in ``known`` already, so it checks them too.
    A path both held and named by
    ``per_pattern`` or ``shared``, or held and a parametric ``targets`` entry,
    is refused: a parameter is one kind (series rule 1), and the overlap
    would otherwise settle silently.  ``where`` names the call.
    """
    def unchecked(glob: str) -> bool:
        return not variables_known and is_variable_path(glob)

    kinds = {"per_pattern": declare.per_pattern, "shared": declare.shared,
             "held": declare.held}
    for globs in kinds.values():
        for glob in globs:
            if (is_literal_path(glob) and glob not in known
                    and not unchecked(glob)):
                raise _unknown_path_error(glob, known, instrument)
    for field, globs in kinds.items():
        for message in _empty_match_findings(
                f"Declaration.{field} named",
                [g for g in globs if not unchecked(g)], known):
            warnings.warn(f"{where}: {message}", UserWarning, stacklevel=stacklevel)
    held = {p for p in known if any(fnmatch.fnmatchcase(p, g) for g in declare.held)}
    for field in ("per_pattern", "shared"):
        both = sorted(p for p in held
                      if any(fnmatch.fnmatchcase(p, g) for g in kinds[field]))
        if both:
            raise ValueError(
                f"{where}: {both[0]!r} is declared both held and {field}, and a "
                "parameter is one kind; narrow the held glob, or take the "
                f"path out of {field}")
    if clash := sorted(held.intersection(targets)):
        raise ValueError(
            f"{where}: {clash[0]!r} is declared held and is a parametric "
            "equation's target, and a parameter is one kind; take it out of "
            "held, or drop the equation")
    return held


def _owner_words(owner: str) -> str:
    """``phases.0`` as "phase 0", ``phases.0.atoms.3`` as "atom 3 of phase 0".

    A joint fit's ``pattern.1.`` scope reads as "of pattern 1" after it.
    """
    parts = owner.split(".")
    tail = ""
    if parts[0] == "pattern" and len(parts) > 2:
        tail, parts = f" of pattern {parts[1]}", parts[2:]
    if parts[0] == "phases" and len(parts) == 2:
        return f"phase {parts[1]}{tail}"
    if parts[0] == "phases" and len(parts) == 4 and parts[2] == "atoms":
        return f"atom {parts[3]} of phase {parts[1]}{tail}"
    return f"the {parts[-1]}{tail}"


def _unknown_path_error(path: str, known, instrument=None) -> ValueError:
    """``unknown parameter path: 'p'``, with :func:`_path_hint` when it has one."""
    hint = _path_hint(path, known, instrument)
    return ValueError(f"unknown parameter path: {path!r}"
                      + (f"; {hint}" if hint else ""))


def _unknown_paths_error(paths: list[str], known, instrument=None) -> ValueError:
    """:func:`_unknown_path_error` for one path; for several, every one named.

    ``set_vary`` takes a list, and naming each typo saves a rerun per typo.
    """
    if len(paths) == 1:
        return _unknown_path_error(paths[0], known, instrument)
    return ValueError(f"unknown parameter paths: {', '.join(map(repr, paths))}"
                      + "".join(f"; for {p!r}, {h.rstrip('.')}" for p in paths
                                if (h := _path_hint(p, known, instrument))))


def _fixed_literal_diagnostics(stages, table: ParameterTable, user_ties, *,
                               canonical=None,
                               subject: str | None = None) -> list[Diagnostic]:
    """``STAGE_PATH_NOT_FREE`` — a literal phase path the model will not free.

    ``STAGE_PATH_UNKNOWN``'s other half.  A literal names one parameter, and
    when the model has that row but it is locked or follows a symmetry tie,
    ``set_vary`` declines it in silence: the stage frees nothing for it,
    converges, and the result looks like any other.  The measured case is an
    oxygen on 16h in I4₁/amd: ``phases.0.atoms.2.x`` is fixed at 0 and ``y``
    and ``z`` follow ``…dof.0``/``…dof.1``, so a stage naming a coordinate
    left the site where it started.  The message names the paths that would
    have freed it.

    **Phase paths only.**  The shipped presets name instrument literals that
    are locked on some geometries by design (``sample_displacement`` on a
    capillary), and a preset reaching a component a model lacks is the
    healthy miss ``STAGE_PATH_UNKNOWN`` stays silent on for patterns.  No
    preset names a phase literal.  **Not a user tie** either: that is the
    caller's own declaration, and its row says so.

    **Silent when the stage frees the tie's sources itself**: ``cell.a`` and
    ``cell.b`` named together on a cubic phase free ``a``, and ``b`` follows.

    A plan read, decided before the first stage like
    :func:`_held_moment_diagnostics`, and one diagnostic per path naming its
    stages, for :func:`_unknown_path_diagnostics`' reason.

    ``canonical`` is a joint fit's (#803, WP-1341): the second name a row
    answers to in a :class:`~rietx.params.multi.MultiParameterTable`, bare
    when shared and ``pattern.<h>.``-scoped when not.  A literal then matches a
    row exactly when ``MultiParameterTable.set_vary`` would match it, and
    ``where`` and the suggestion name rows as the joint result spells them.
    A single fit's row has one name and passes nothing.

    ``subject`` replaces the stage list at the head of the message, for a
    caller that is not a stage: :meth:`Refinement.set_vary` passes ``"a
    set_vary call"`` (WP-1951).
    """
    name_of = canonical or (lambda p: p)
    by_path = {e.path: e for e in table.entries}
    by_name = dict(by_path)
    by_name.update({name_of(e.path): e for e in table.entries})
    asked: dict[str, tuple[str, list[str]]] = {}
    for stage in stages:
        for glob in stage.turn_on:
            entry = by_name.get(glob)
            if (entry is None or not is_literal_path(glob)
                    or not entry.path.startswith("phases.")
                    or entry.path in user_ties
                    or not (entry.locked or entry.tie is not None)):
                continue
            if entry.tie is not None and all(
                    any(fnmatch.fnmatchcase(src, g)
                        or fnmatch.fnmatchcase(name_of(src), g)
                        for g in stage.turn_on)
                    for src, _ in entry.tie.terms):
                # the same stage frees every source it follows, so it did
                # get what it named: ``cell.a`` and ``cell.b`` side by side
                continue
            _, names = asked.setdefault(entry.path, (glob, []))
            if stage.name not in names:
                names.append(stage.name)
    out = []
    for row, (path, names) in asked.items():
        which = subject or _stage_list(names)
        entry = by_path[row]
        sources = ([] if entry.tie is None else
                   [name_of(src) for src, _ in entry.tie.terms])
        why = ("is fixed by symmetry or by the model" if entry.locked else
               f"follows {', '.join(sources)}")
        site = _COORDINATE_PATH.match(row)
        dofs = ([name_of(p) for p in by_path
                 if p.startswith(f"{site.group(1)}.dof.")] if site else [])
        if site and dofs:
            fix = (f"Free {name_of(site.group(1))}.dof.* ({', '.join(dofs)}) "
                   "instead.")
        elif site:
            fix = None      # every coordinate of the site is fixed by symmetry
        elif sources:
            fix = f"Free {', '.join(sources)} instead."
        else:
            # a joint fit's ``parameters()`` spells the row as ``where`` does
            # (WP-2028)
            fix = "Read held_because for this row in ref.parameters()."
        out.append(Diagnostic(
            level="warning", code="STAGE_PATH_NOT_FREE",
            message=(f"{which[:1].upper()}{which[1:]} asked for {path}, which "
                     f"{why}, so nothing was freed for it."),
            where=[name_of(row)], suggestion=fix))
    return out


#: the fixed leading segments of a glob that names one site
_SITE_GLOB = re.compile(r"^(phases\.\d+\.(?:atoms\.\d+|cell))\.")


def _frees_for_request(entry, turn_on, user_ties, name_of=None) -> bool:
    """Whether a request naming ``entry`` gets a parameter that can move.

    The other side of :func:`_fixed_literal_diagnostics`' test, asked of one
    row: a locked row never does, a free or held row does (a hold has its own
    report, ``HOLD_BLOCKED_PLAN``), and so does a row the caller tied.  A
    symmetry tie does only when the same request frees every source it follows.
    ``name_of`` is a joint fit's second name for a row, which a glob may match
    instead (:func:`_fixed_literal_diagnostics`' ``canonical``).
    """
    if entry.locked:
        return False
    if entry.tie is None or entry.path in user_ties:
        return True
    return all(any(_glob_hits(src, g, name_of) for g in turn_on)
               for src, _ in entry.tie.terms)


def _glob_hits(path: str, glob: str, name_of=None) -> bool:
    """Does ``glob`` match ``path`` by either name ``set_vary`` reads?  A
    single fit's row has one; a joint fit's has its ``name_of`` too."""
    return (fnmatch.fnmatchcase(path, glob)
            or (name_of is not None and fnmatch.fnmatchcase(name_of(path), glob)))


def _reaches_displacement(glob: str, site: str) -> bool:
    """Does ``glob`` reach the site's displacement, as ``biso`` or ``adp.k``?"""
    return any(fnmatch.fnmatchcase(f"{site}.{tail}", glob)
               for tail in ("biso", "adp.0"))


def _site_glob_diagnostics(stages, table: ParameterTable, user_ties, *,
                           canonical=None,
                           subject: str | None = None) -> list[Diagnostic]:
    """``STAGE_PATH_NOT_FREE`` — a glob that names one site and frees nothing.

    Issue #896: an application frees Ti's position on rutile (P4₂/mnm, Ti on
    2a) as ``phases.0.atoms.0.dof.*``.  A fully fixed special position has no
    ``dof`` rows at all, so the glob matched nothing, the stage froze the site
    where it started, and nothing said so.  The literal ``phases.0.atoms.0.x``
    was already reported by :func:`_fixed_literal_diagnostics`.

    **Only a glob whose fixed leading segments name one existing site**
    (``phases.<i>.atoms.<j>.``) **or one existing phase's cell**
    (``phases.<i>.cell.``, #1108: a parent-cell phase's cell glob reaches only
    derived rows, and ``phases.0.cell.al*`` on a cubic phase only
    symmetry-fixed ones, while the literal was already reported).  WP-1414 kept every other pattern that matches
    nothing silent, because the shipped plans free families some models lack
    (``phases.*.microstrain.dof.*``), and no preset names a concrete index.
    A glob with a concrete site is the caller's claim about that site, so it
    cannot be a healthy plan's miss.  A site the model does not have stays
    silent here; that is a typo of the index, not a site the model holds.

    It fires when no row the glob matches can move, by
    :func:`_frees_for_request`: it matched nothing, or only locked rows and
    symmetry ties whose sources the request does not free.  The message then
    says why when the glob reached the coordinates: the site's symmetry fixes
    them all, a rigid body places them, or they move through the site's
    ``dof`` rows, which the suggestion names.  One family is asked two ways:
    the shipped displacement stages free ``…biso`` beside ``…adp.*``, so a
    request copying that pair for one isotropic atom has its ``adp.*`` answered
    by the ``biso`` it freed, and stays silent.  A parent-cell phase's cell is
    the other such family: a stage naming ``phases.<i>.cell.*`` beside a glob
    that frees ``phases.<i>.parent_cell.cell.*`` has its cell, and stays silent.

    A plan read, like :func:`_fixed_literal_diagnostics`, and one diagnostic
    per glob naming its stages.  ``where`` is the glob, as
    ``STAGE_PATH_UNKNOWN``'s is the missing path, since no row carries it.
    ``subject`` is that function's, for :meth:`Refinement.set_vary`.

    ``canonical`` is a joint fit's, as :func:`_fixed_literal_diagnostics`
    takes it (WP-2028): a glob matches a row by either name, a
    ``pattern.<h>.``-scoped glob names its site by the rest, and the caller
    passes only the globs that address this table's pattern.  The message
    spells a row the way the glob addresses it: a per-pattern row under the
    glob's own ``pattern.<seg>.`` scope, and any other bare, which is the
    name that matches it in every pattern.
    """
    name_of = canonical or (lambda p: p)

    def spell(path: str, glob: str) -> str:
        if canonical is None or name_of(path) == path or bare(glob) == glob:
            return path
        return glob[: len(glob) - len(bare(glob))] + path

    def spell_prefix(prefix: str, glob: str) -> str:
        # a fix's glob is per pattern when the rows it frees are, whatever
        # the site's own path reads as (per_pattern=["…dof.*"] splits them)
        first = next((e.path for e in entries if e.path.startswith(prefix)), None)
        if first is None:
            return prefix
        return spell(first, glob)[: -len(first)] + prefix

    def bare(glob: str) -> str:
        # the site a joint fit's scoped glob names, read past its scope
        if canonical is not None and glob.startswith("pattern.") and glob.count(".") >= 2:
            return glob.split(".", 2)[2]
        return glob

    def hits(path: str, glob: str) -> bool:
        return _glob_hits(path, glob, canonical)

    entries = table.entries
    asked: dict[str, list[str]] = {}
    for stage in stages:
        for glob in stage.turn_on:
            m = _SITE_GLOB.match(bare(glob))
            if m is None or is_literal_path(glob):
                continue
            site = m.group(1)
            rows = [e for e in entries if e.path.startswith(f"{site}.")]
            if not rows or any(hits(e.path, glob)
                               and _frees_for_request(e, stage.turn_on, user_ties,
                                                      canonical)
                               for e in rows):
                continue
            if (_reaches_displacement(bare(glob), site) and any(
                    _reaches_displacement(e.path, site)
                    and any(hits(e.path, g) for g in stage.turn_on)
                    and _frees_for_request(e, stage.turn_on, user_ties, canonical)
                    for e in rows)):
                # ``biso`` and ``adp.*`` are one displacement asked two ways:
                # the shipped stages name both, so either answers it
                continue
            if site.endswith(".cell") and any(
                    e.path.startswith(f"{site.removesuffix('.cell')}.parent_cell.cell.")
                    and any(hits(e.path, g) for g in stage.turn_on)
                    and _frees_for_request(e, stage.turn_on, user_ties, canonical)
                    for e in entries):
                # a parent-cell phase's cell asked both ways: the parent's
                # edges the stage frees are the cell the child's glob meant
                continue
            names = asked.setdefault(glob, [])
            if stage.name not in names:
                names.append(stage.name)
    by_path = {e.path: e for e in entries}
    owned = table.body_rows()
    owned_bases = table.body_row_bases()
    out = []
    for glob, names in asked.items():
        which = subject or _stage_list(names)
        site = _SITE_GLOB.match(bare(glob)).group(1)
        matched = [spell(e.path, glob) for e in entries if hits(e.path, glob)]
        if site.endswith(".cell"):
            ip = int(site.split(".")[1])
            what = (f"matches only rows the model fixes or ties "
                    f"({', '.join(matched)})" if matched
                    else "matches no parameter")
            parent = any(e.path.startswith(f"phases.{ip}.parent_cell.cell.")
                         for e in entries)
            why = (f" Phase {ip}'s cell is stated through its parent, so its "
                   "own cell rows are derived and never free." if parent else "")
            fix = (f"Free {spell_prefix(f'phases.{ip}.parent_cell.cell.', glob)}* "
                   "(the parent's edges) instead." if parent else
                   "Read held_because for these rows in ref.parameters().")
            out.append(Diagnostic(
                level="warning", code="STAGE_PATH_NOT_FREE",
                message=(f"{which[:1].upper()}{which[1:]} asked for {glob}, "
                         f"which {what}, so nothing was freed for it.{why}"),
                where=[glob], suggestion=fix))
            continue
        dofs = [spell(e.path, glob) for e in entries
                if e.path.startswith(f"{site}.dof.")]
        coords = [by_path.get(f"{site}.{axis}") for axis in "xyz"]
        reaches = any(fnmatch.fnmatchcase(f"{site}.{tail}", bare(glob))
                      for tail in ("x", "y", "z", "dof.0"))
        spelled = spell_prefix(f"{site}.dof.", glob).removesuffix(".dof.")
        what = (f"matches only rows the model fixes or ties ({', '.join(matched)})"
                if matched else "matches no parameter")
        why, fix = "", None
        if reaches and f"{site}.x" in owned:
            why = f" Rigid body {owned[f'{site}.x']!r} places {site}."
            fix = ("Free the body's own origin, rotation and torsions instead "
                   f"({_body_dof_globs(owned_bases[f'{site}.x'], table)}).")
        elif (reaches and not dofs
              and all(e is not None and e.locked for e in coords)):
            why = (f" Every coordinate of {site} is fixed by its site symmetry, "
                   "so the site has no dof rows.")
        elif reaches and dofs:
            fix = f"Free {spelled}.dof.* ({', '.join(dofs)}) instead."
        elif matched:
            fix = "Read held_because for these rows in ref.parameters()."
        else:
            fix = "ref.parameters() lists every path this site has."
        out.append(Diagnostic(
            level="warning", code="STAGE_PATH_NOT_FREE",
            message=(f"{which[:1].upper()}{which[1:]} asked for {glob}, which "
                     f"{what}, so nothing was freed for it.{why}"),
            where=[glob], suggestion=fix))
    return out


def _window_loss_diagnostics(stage_results: list[StageResult]) -> list[Diagnostic]:
    """``STAGE_WINDOWS_STALE``: a stage ended on frozen windows dropping more
    of the Bragg intensity than its compile allows each peak.

    WP-2047.  A stage sizes its windows when it compiles, so a peak that moves
    or broadens while it solves spills past them, and the frozen model then
    rewards that direction with a χ² it does not have.  On the QPA round-robin
    chain before WP-2045 the warm stage reached ``axial_sl`` 558 that way,
    "converged", with its windows dropping 73 % of the intensity.  The
    threshold is the stage's own window tolerance, so no number is new; the
    four acceptance protocols' stages stay at or under 1.73 % against 2 %.

    ``warning``, and only on the stages whose answer reaches the result with
    at most one refit: the last stage, and the one before it when the last is
    the plan's closing stage.  Every stage records its loss, but an earlier
    one is refitted from its answer on fresh windows by every stage after it,
    and that repaired the one stale earlier stage measured: the calibrate
    guide's ``sample_profile`` stage frees the sample broadening from zero and
    ends at 12 %, and the guide's size lands within its esd of the truth.  The
    runaway above was the last declared stage, which only the closing stage
    refits, and that did not repair it.  One per stage, since each compiled
    its own windows.  The gap between the last stage's χ² and
    the result's misses half of the runaway, where frozen and fresh fit
    equally badly.

    Since WP-2317 (R7) a stage of ``Refinement``'s runners that ends past its
    fraction solves once more on windows sized at its answer, so this reads
    the second solve's loss and fires only where that one is stale too.  The
    runaway above now refits, stays at its ``axial_sl``, and ends on windows
    that hold its peaks: its record is ``StageResult.window_refit_loss``
    (73 %), and this stays silent.  A joint fit never refits.
    """
    # the closing stage is the one a plan appended: its name, and a recorded
    # fraction, which no declared stage of a plan carries (``None``); the name
    # alone would take a user's own last stage called "closing" for it
    reach = stage_results[-1:]
    if (len(stage_results) > 1 and stage_results[-1].name == CLOSING_STAGE_NAME
            and stage_results[-1].window_area_tol is not None):
        reach = stage_results[-2:]
    out = []
    for sr in reach:
        tol = recorded_window_tol(sr.window_area_tol)
        if sr.window_loss is None or not sr.window_loss > tol:
            continue
        out.append(Diagnostic(
            level="warning", code="STAGE_WINDOWS_STALE",
            message=(f"Stage {sr.name!r} ended with its peak windows, sized "
                     f"where it started, dropping {100 * sr.window_loss:.3g} % "
                     "of the Bragg intensity that windows sized at its answer "
                     f"hold, against the {100 * tol:.3g} % each window may "
                     "drop. Its peaks moved or broadened past the windows it "
                     "was solved on, so its answer may fit that loss rather "
                     "than the data."),
            value=sr.window_loss,
            suggestion=("Refit from starting values nearer the data, and do "
                        "not polish this answer: on the case measured, a "
                        "further stage from it ran further away."),
        ))
    return out


def _fix_only_globs(stages) -> set[str]:
    """The ``turn_off`` globs no stage's ``turn_on`` also names (WP-2208)."""
    frees = {g for s in stages for g in s.turn_on}
    return {g for s in stages for g in s.turn_off} - frees


def _unknown_path_diagnostics(stage_results: list[StageResult],
                              known: list[str], instrument=None,
                              fixes=frozenset()) -> list[Diagnostic]:
    """``STAGE_PATH_UNKNOWN`` — a stage asked for a parameter by a name no row has.

    Issue #265: ``turn_on=["instrument.source.wavelength"]`` freed nothing,
    the stage converged, and nothing said so, because the table spells it
    ``instrument.source.lines.0.wavelength``.  ``StageResult.freed`` was
    empty, which is also what a healthy stage looks like when its pattern
    reaches a component this model does not declare, so the record alone
    could not tell the two apart.  A *literal* can: it names one parameter
    (:func:`~rietx.params.vector.is_literal_path`), and a pattern matching
    nothing stays silent for that reason.

    **One pattern can be told apart too: one under a retired spelling.**
    WP-1102 renamed ``instrument.background_peaks`` to
    ``instrument.extra_components``.  A stored plan is migrated as it is read,
    but ``Stage("hump", ["instrument.background_peaks.*"])`` written in code is
    not, and it froze a declared hump at its seed in silence, where the class
    and the attribute under the old names both raise.  The retired name is
    :mod:`rietx.schemas.migrate`'s to know
    (:func:`~rietx.params.vector.retired_spelling`), and such a path is named
    here with its current spelling in place of the nearest-path guess, which
    for that literal was ``instrument.background.c0``.

    ``warning``, where :func:`_hold_diagnostics` is ``info``: that one
    reports the run doing what the caller declared, and this one the caller
    being wrong about the model, so whatever the stage was meant to refine
    was not refined.  Never raised, because one plan runs every pattern of a
    series and a path one pattern's model lacks must not end the chain.

    One diagnostic per **path**, for the reason the hold's is one per fit: a
    cumulative plan repeats itself, and the message names the stages.
    ``where`` is the missing path, so a client can put the cursor on the typo;
    the nearest real path (:mod:`rietx._nearmiss`, the ``__getattr__`` helper)
    rides in the message.  One suggestion rather than three, since on dot
    paths the second and third are usually siblings of the first: for the
    issue's typo they were ``lines.0.weight`` and ``profile.w``.  A literal
    of an opt-in correction its owner does not declare names the declaration
    instead (:func:`rietx.help.undeclared_opt_in`, WP-2087), and its
    suggestion says to declare it.

    The suggestion names ``ref.parameters()`` for seeing every path, which a
    joint fit has too (WP-2028), spelling its rows as ``known`` does.

    ``fixes`` holds the plan's ``turn_off`` globs (WP-2208): a path asked for
    there alone was meant to be fixed, so the message says nothing was fixed,
    since whatever the plan freed under that name still refines.
    """
    by_path: dict[str, list[str]] = {}
    for sr in stage_results:
        for path in sr.unknown_paths or ():
            by_path.setdefault(path, []).append(sr.name)
    out = []
    for path, stages in by_path.items():
        which = _stage_list(stages)
        done = "fixed" if path in fixes else "freed"
        current = retired_spelling(path)
        if current is not None:
            out.append(Diagnostic(
                level="warning", code="STAGE_PATH_UNKNOWN",
                message=(f"{which[:1].upper()}{which[1:]} asked for {path}, a "
                         f"spelling retired after v1.2, so nothing was {done} "
                         f"for it. The current spelling is {current!r}."),
                where=[path],
                suggestion=f"Write {current!r} in the plan.",
            ))
            continue
        if (hit := undeclared_opt_in(path, known, instrument)) is not None:
            row, owner = hit
            out.append(Diagnostic(
                level="warning", code="STAGE_PATH_UNKNOWN",
                message=(f"{which[:1].upper()}{which[1:]} asked for {path}, which "
                         f"names no parameter of this model, so nothing was {done} "
                         f"for it. It is a parameter of {row.name}, which "
                         f"{_owner_words(owner)} does not declare."),
                where=[path],
                suggestion=(f"Declare it with {row.declaration}, or write a glob "
                            "if the stage should reach it only on models that "
                            "declare it."),
            ))
            continue
        hint = did_you_mean(path, known, n=1)
        out.append(Diagnostic(
            level="warning", code="STAGE_PATH_UNKNOWN",
            message=(f"{which[:1].upper()}{which[1:]} asked for {path}, which "
                     f"names no parameter of this model, so nothing was {done} "
                     "for it."
                     + (f" {hint[:1].upper()}{hint[1:]}" if hint else "")),
            where=[path],
            suggestion=("Correct the path (ref.parameters() lists every path this "
                        "model has), or write a glob if the stage should "
                        "reach a component that only some models declare."),
        ))
    return out


def _apply_esds(table: ParameterTable, parameters: list[RefinedParameter],
                structure: Structure, instrument: Instrument) -> None:
    """Carry the fitted esds into the models, so exporters can quote them.

    Parameters the fit did not estimate get ``stderr = None`` rather than a
    stale value from an earlier stage — that is why the whole map is rewritten
    instead of only the entries that have one.
    """
    table.apply_to_models(structure, instrument, stderr={
        p.path: p.stderr for p in parameters if p.stderr is not None})


#: Why the composition estimator declines on a source it has no table for.
#:
#: Attenuation is a property of the radiation, not a coarse or fine version of
#: one number: X-ray µ/ρ (McMaster, :mod:`rietx.crystallography.attenuation`)
#: rises roughly as λ³ (falls as E⁻³) between edges and has edges at all,
#: while neutron attenuation is σ_abs(λ) + σ_coh + σ_inc, σ_abs linear in λ
#: (the 1/v law), and hydrogen is nearly transparent to one and among the
#: strongest attenuators of the other.  So each source kind needs *its own* table
#: (:data:`rietx.optimize.qpa.LINEAR_ATTENUATION_BY_SOURCE`: X-ray, and
#: constant-wavelength neutron from Sears 1992 since WP-1132), and a kind with
#: none declines here rather than borrowing another radiation's — writing the
#: wrong quantity into ``Geometry.mu_r`` would apply a confidently wrong
#: correction with nothing said, the outcome the docstring below calls the
#: worst of the three.  This fence is what made WP-1132 visible and it stays
#: for every kind still without a table: a time-of-flight bank spans a range
#: of λ, so one µ per pattern is not even well defined there.  An explicit
#: ``mu_r``/``mu_t`` is always honoured, whatever the source.
_NO_ATTENUATION_TABLE_ESTIMATE = (
    "there is no attenuation table for this source kind, so the composition "
    "estimator cannot run; declare Geometry.mu_r (capillary) or Geometry.mu_t "
    "(flat plate) explicitly"
)


def _has_attenuation_table(instrument: Instrument) -> bool:
    """Whether the composition estimator has a table for this source kind."""
    return instrument.source.kind in LINEAR_ATTENUATION_BY_SOURCE


def _resolve_specimen_absorption(structure: Structure,
                            instrument: Instrument) -> tuple[str, str | None]:
    """Fill in ``Geometry.mu_r`` **or** ``Geometry.mu_t`` from composition, in
    place.  Returns ``(source, skipped_reason)``.

    Only acts when the geometry declares a specimen dimension (capillary radius
    or flat-specimen thickness) and no explicit dimensionless product — an
    explicit value always wins, because the user measured their specimen and we
    did not.  Failure to estimate leaves the field at ``None`` (correction off)
    and returns the reason, which the result then reports: silently running with
    no absorption after the user asked for it would be the worst of the three
    outcomes.
    """
    geom = instrument.geometry
    if instrument.source.kind == "neutron_tof":
        # Nothing to fill in: this arm has no scalar µR to write, and it does
        # not need one — ``compile_tof_model`` computes µ(λ) from the same
        # composition and the same ``capillary_radius_mm``/``packing_fraction``
        # this function would have used, and applies it per reflection.
        # Returning the estimator's "skipped" reason here would report a
        # correction as unavailable while it was running.
        return "given", None
    if geom.kind == "debye_scherrer":
        if geom.capillary_radius_mm is None or geom.mu_r is not None:
            return "given", None
        # Asked *after* the explicit-value check, so declaring µR on a source
        # with no table still works — only the estimate is fenced off, not the
        # correction (:data:`_NO_ATTENUATION_TABLE_ESTIMATE`).
        if not _has_attenuation_table(instrument):
            return "estimated", _NO_ATTENUATION_TABLE_ESTIMATE
        table = ParameterTable(structure, instrument)
        mu_r, reason = estimate_capillary_mu_r(
            structure, table.decode(table.x0()),
            instrument.source.primary_wavelength,
            geom.capillary_radius_mm, geom.packing_fraction,
            source_kind=instrument.source.kind)
        if mu_r is None:
            return "estimated", reason
        geom.mu_r = mu_r
        return "estimated", None

    if geom.thickness_mm is None or geom.mu_t is not None:
        return "given", None
    if not _has_attenuation_table(instrument):
        return "estimated", _NO_ATTENUATION_TABLE_ESTIMATE
    table = ParameterTable(structure, instrument)
    mu_t, reason = estimate_flat_plate_mu_t(
        structure, table.decode(table.x0()),
        instrument.source.primary_wavelength,
        geom.thickness_mm, geom.packing_fraction,
        source_kind=instrument.source.kind)
    if mu_t is None:
        return "estimated", reason
    geom.mu_t = mu_t
    return "estimated", None


def _absorption_record(model: CompiledModel, source: str, skipped: str | None,
                       values: dict[str, float] | None = None):
    """The :class:`AbsorptionCorrection` record, or None when nothing applies.

    ``None`` on a time-of-flight bank **even when the correction ran**, and the
    reason is this container rather than the physics: it carries one ``mu_r``
    at one ``wavelength``, and a bank has neither — µ follows the 1/v law, so
    µR is a function of λ and λ is a property of the channel.  Since T-3 the
    Rouse cylinder factor *is* applied there, per reflection, and what says so
    is :func:`_tof_absorption_diagnostics`, which reports µR at both ends of
    the fitted window.  Filling this record with a µR at some chosen reference
    wavelength would be the defaulted-answer shape: a number that reads as a
    measurement of the histogram and is true of one channel of it.
    """
    if model.mode != "rietveld" or _is_tof(model):
        return None
    lam = model.line_wavelengths[0] if model.line_wavelengths else model.wavelength
    if values is not None and model.line_wavelengths:
        # the λ the Bragg angles below are found at (WP-1976), so the
        # sin²θ basis and ΔB = β·λ²/2 read one wavelength
        lam = model.line_lambdas(values)[0]
    if model.geometry_kind == "debye_scherrer":
        if not model.mu_r and skipped is None:
            return None
        return AbsorptionCorrection(
            mu_r=float(model.mu_r), mu_r_source=source, wavelength=float(lam),
            equivalent_delta_biso=equivalent_delta_biso(model.mu_r, lam),
            skipped=skipped, out_of_range=model.mu_r > CYLINDER_MU_R_MAX)

    transmission = model.geometry_kind == "flat_plate_transmission"
    # transmission always applies its factor (sec θ survives at µt = 0), so it
    # always gets a record; reflection with no declared thickness applied
    # nothing and says nothing
    if not transmission and model.mu_t is None and skipped is None:
        return None
    mu_t = 0.0 if model.mu_t is None else float(model.mu_t)
    delta_biso = unabsorbed = identifiable = None
    positions = _reflection_bragg_angles(model, values)
    if (model.mu_t is not None or transmission) and positions.size:
        a = np.asarray(model._absorption(positions), dtype=np.float64)
        delta_biso, unabsorbed = equivalent_delta_biso_from_transmission(
            positions, a, lam)
        identifiable = mu_t_identifiable_fraction(positions, mu_t,
                                                  model.geometry_kind)
    return AbsorptionCorrection(
        method=("flat_plate_transmission" if transmission
                else "flat_plate_reflection"),
        mu_r=mu_t, mu_r_source=source, wavelength=float(lam),
        equivalent_delta_biso=delta_biso or 0.0, skipped=skipped,
        unabsorbed_fraction=unabsorbed, identifiable_fraction=identifiable,
        intensity_fraction_of_optimal=(
            transmission_intensity_fraction(mu_t) if transmission else None))


def _reflection_bragg_angles(model: CompiledModel,
                             values: dict[str, float] | None) -> np.ndarray:
    """Bragg 2θ of every modelled reflection drawn in range, primary line.

    Where an intensity correction is *judged* — never on the fitted grid, which
    can start far below the first peak and make a correction look enormous that
    no modelled reflection ever experienced (WP-0502 measured exactly that on
    the round-robin patterns).

    Two angles per reflection, and each test takes its own.  *Which*
    reflections count is read at the drawn angle, because that is where the
    pattern shows them.  The value returned is the Bragg angle, because the
    forward model evaluates absorption and roughness there (``phase_peaks``
    passes ``tt_bragg``).  Until WP-1976 this returned the drawn
    angle, so a refined displacement judged both corrections at angles no
    reflection was corrected at.
    """
    if not model.phases or not model.line_wavelengths or values is None:
        return np.empty(0)
    out = []
    for ip in range(len(model.phases)):
        bragg, drawn = (np.asarray(a, dtype=np.float64)
                        for a in model.reflection_angles(ip, values)[0])
        keep = (np.isfinite(bragg) & np.isfinite(drawn)
                & (drawn >= model.tt_min) & (drawn <= model.tt_max))
        out.append(bragg[keep])
    return np.concatenate(out)


def _capillary_offset_diagnostics(model: CompiledModel,
                                  table: ParameterTable) -> list[Diagnostic]:
    """Say when the eq (4) offsets could not be expressed, rather than holding
    them silently.

    They are the capillary geometry's position aberration (McCusker et al. 1999
    eq 4), and eq (4) divides by the goniometer radius — so without one they are
    force-fixed at zero, correctly, because there is nothing to divide by.  What
    is not correct is leaving that quiet: **a held aberration reads as a measured
    zero** (WP-1073), and this one is not small.  Measured on a BT-1 neutron
    refinement where TOPAS refined a specimen displacement of 0.0975 and this
    package could not express one: both cell axes came back low by 143 ppm
    *together*, so c/a agreed with TOPAS to 3.4 ppm while neither axis did.  A
    uniform d-scale offset is what an unmodelled cos θ position error looks
    like, and an axial ratio hides it by construction.

    Info rather than warning, and it deliberately does **not** ask for the
    offsets to be freed.  WP-1073 measured what that costs on 11-BM: the pair is
    a degeneracy the fit walks along while Rwp *improves*, and the cell moves
    5111 ppm with no bound to stop it (1097 ppm while a ±1 mm default bound
    did, until WP-2002).  So they stay report-driven, and this says only that
    the door is shut and which field opens it.

    **What it covers, and what it does not.**  The condition is *could not
    express* — a capillary geometry with no radius for eq (4) to divide by — not
    *declared a radius and chose not to free the pair*.  A capillary that carries
    an R and whose plan never frees the offsets leaves the cell in exactly the
    same place and stays **silent** here: that case has a route already (Layer 2
    reads it off the plan signature), and firing on it would fire on nearly every
    capillary fit.  This one fact is about the model being unable to hold the
    aberration at all.

    **Silent on a flight-time bank, as on a flat plate** (#1548 round 5,
    item 1).  Eq (4) is a shift in deg 2θ, an aberration a bank's model does
    not have: its position calibration is DIFC/DIFA/TZERO/DIFB, measured
    against a standard.  A line here would read the same on every bank fit
    and offer nothing to do, so the arm returns ``[]`` the way a
    constant-wavelength flat plate does, where the aberration does not belong
    to the model either.

    **The breadth is intended, including on a calibrated instrument.**  Every
    ``Instrument.debye_scherrer(wavelength=…)`` built with no radius trips it —
    the bundled 11-BM references (``examples/nac_11bm.py``, the NAC and SRM 660a
    standards on the ``rietx compare`` page) among them — because the statement
    is true there too: the offsets *were* held for want of an R.  What the
    diagnostic cannot see is whether that is harmless.  On a calibrated
    synchrotron the 2θ scale is pinned and a certified cell reproduces to spec,
    so the held offsets cost nothing and the info is noted and dismissed; on a
    laboratory capillary the same silence is a real accuracy gap (measured, a
    corundum fit with the displacement force-fixed: both axes off by +500 ppm
    together while c/a held to +34.5 ppm).  The message names the field rather
    than the verdict for exactly that reason — the protocol row (§7) carries the
    clause on how to read it on a calibrated instrument.
    """
    if _is_tof(model) or model.geometry_kind != "debye_scherrer":
        return []
    # Read the gate off the table rather than re-deriving it from the geometry.
    # ``ParameterTable`` force-fixes these two exactly when eq (4) has no R to
    # divide by, so a *locked* entry on a capillary is the radius being absent,
    # said by the one authority that decides it.  Re-testing the geometry here
    # would be a second opinion that could drift from the first.
    locked = {e.path for e in table.entries if e.locked}
    if not any(f"instrument.geometry.{name}" in locked
               for name in CAPILLARY_OFFSETS):
        return []
    return [Diagnostic(
        level="info", code="CAPILLARY_OFFSET_UNAVAILABLE",
        where=["instrument.geometry.goniometer_radius_mm"],
        message=("This capillary geometry declares no goniometer radius, so the "
                 "eq (4) specimen-offset aberrations are held at zero."),
        suggestion=("Set instrument.geometry.goniometer_radius_mm if you "
                    "know the diffractometer's."))]


def _geometry_unstated_diagnostics(model: CompiledModel) -> list[Diagnostic]:
    """Ask for the geometry when the instrument states none (WP-2015, B9).

    Under ``"unstated"`` the package applies no geometry-specific correction
    and the default plan frees none, which is the maintainer's B7 ruling: a
    specimen displacement left out on a Bragg-Brentano pattern moves the
    cell (on NIST SRM 660c, 70 ppm above its reference against 12 below with
    the displacement freed in place of the zero; WP-2015, issue #1233) with nothing else in
    the result saying why.  A warning, because the cell is what it costs.
    """
    if model.geometry_kind != "unstated":
        return []
    return [Diagnostic(
        level="warning", code="GEOMETRY_UNSTATED",
        # the held displacement is what moves the cell, and naming it is
        # what keeps this a warning under the cell and phase_id purposes
        # (``purposes.PURPOSES``), not only under calibration
        where=["instrument.geometry.kind",
               "instrument.geometry.sample_displacement"],
        message=("The instrument states no geometry, so no displacement, "
                 "transparency, capillary offset or absorption correction "
                 "was applied or refined."),
        suggestion=("Set instrument.geometry.kind, which keeps the widths and "
                    "axial divergence an instrument file gave; "
                    "\"bragg_brentano\" needs geometry.goniometer_radius_mm set "
                    "first. Or build the instrument with "
                    "Instrument.bragg_brentano, Instrument.debye_scherrer or "
                    "Instrument.flat_plate_transmission."))]


#: The package's default values for the instrument facts
#: ``RefinementResult.instrument_at_defaults`` lists (WP-2015).  Imported
#: constants, so a preset that changes its number changes this with it.
_SUPPLIED_POLARIZATION = (0.5, DEBYE_SCHERRER_POLARIZATION)


def _instrument_at_defaults(model: CompiledModel,
                            table: ParameterTable) -> dict[str, float | str]:
    """The instrument values a fit held at a value equal to a package default.

    Only the value is compared, so a caller who typed the same number is
    listed too.

    Read off the table's entries rather than off the instrument, so a value
    the plan refined is not listed (it was measured), and a locked entry (a
    neutron source's polarisation, force-fixed at 1) is not either.  "Refined"
    is :attr:`~rietx.params.vector.ParameterTable.moving_paths`, not
    ``free_paths``: a Kα2 weight tied to a free variable is no column of θ yet
    moves with it, so it is measured too.
    """
    out: dict[str, float | str] = {}
    if model.geometry_kind == "unstated":
        out["instrument.geometry.kind"] = "unstated"
    moving = set(table.moving_paths)
    for e in table.entries:
        if e.locked or e.path in moving:
            continue
        if (e.path == "instrument.polarization"
                and e.value in _SUPPLIED_POLARIZATION):
            out[e.path] = float(e.value)
        elif (e.path.startswith("instrument.source.lines.")
              and e.path.endswith(".weight")
              and e.path != "instrument.source.lines.0.weight"
              and e.value == KA2_RATIO):
            out[e.path] = float(e.value)
    return out


def _absorption_diagnostics(record) -> list[Diagnostic]:
    """Surface the ways a specimen absorption correction can mislead."""
    out: list[Diagnostic] = []
    flat = record.method != "rouse_cylinder"
    where = ["instrument.geometry." + ("mu_t" if flat else "mu_r")]
    if record.skipped is not None:
        out.append(Diagnostic(
            level="warning", code="ABSORPTION_ESTIMATE_UNAVAILABLE",
            where=where,
            message=(("a specimen thickness" if flat else "a capillary radius")
                     + " was given but "
                     + ("µt" if flat else "µR")
                     + f" could not be estimated ({record.skipped}). The "
                     "pattern was fitted with no absorption correction."),
            suggestion=(f"Set {where[0]} explicitly, measured or computed by "
                        "hand for this specimen. On an X-ray source, a "
                        "wavelength away from an absorption edge of the "
                        "specimen also lets the estimate run.")))
    if record.out_of_range:
        out.append(Diagnostic(
            level="warning", code="ABSORPTION_MU_R_OUT_OF_RANGE", where=where,
            message=(f"µR = {record.mu_r:.2f} is outside the range of the "
                     f"Rouse et al. (1970) fit (µR ≤ {CYLINDER_MU_R_MAX:g})."),
            suggestion=("Dilute the specimen, use a narrower capillary, or "
                        "use a shorter wavelength. Call rietx.estimate_mu_r() "
                        "to see what each choice buys.")))
    # A declared flat-plate thickness's size is in the record, never a code:
    # AbsorptionCorrection.equivalent_delta_biso and
    # intensity_fraction_of_optimal hold the two numbers the former
    # ABSORPTION_THICKNESS_MATTERS (|ΔBiso| > 0.05 Å²) and
    # ABSORPTION_PLATE_THICKNESS (< 0.7 of µt = 1's counts) fired on, and
    # their thresholds were rietx's own (WP-2005, settled 2026-11-22).
    return out


def _phase_agreement(model: CompiledModel, values: dict[str, float],
                     structure: Structure) -> list[PhaseAgreement]:
    """R_Bragg and R_F per phase at the converged state (WP-1069).

    Empty outside Rietveld mode, where the observed-intensity partition would
    be compared against the very intensities it produced — the ``lebail_gap``
    rule, and the reason
    :meth:`~rietx.model.forward.CompiledModel.structure_intensity_partition`
    refuses rather than returning a circular number.
    """
    if model.mode != "rietveld" or not model.phases or _is_tof(model):
        return []
    rows = []
    for ip, (i_obs, i_calc) in enumerate(
            model.structure_intensity_partition(values)):
        if (model.phases[ip].mode != "rietveld"
                or needs_atoms(structure.phases[ip])):
            continue          # a Pawley phase has no structure (WP-2321)
        r_b, r_f, n = structure_r_factors(
            i_obs, i_calc, model.phases[ip].reflections.multiplicity)
        rows.append(PhaseAgreement(name=structure.phases[ip].name,
                                   r_bragg=r_b, r_f=r_f, n_reflections=n))
    return rows


def _radiation(model: CompiledModel, values: dict[str, float]) -> Radiation:
    """The source a result's curves were fitted with (WP-2042): the compiled
    kind and each line's λ at ``values``, so a refined wavelength is recorded
    as refined, and the f′, f″ each phase was compiled with.  One builder for both result writers, the single fit's and
    the joint fit's per pattern."""
    return Radiation(kind=model.source_kind,
                     wavelengths=[float(lam) for lam in model.line_lambdas(values)],
                     dispersion=[] if _is_tof(model) else [
                         [] if cp.sites.f_anom is None else [
                             {sp: (float(f.real), float(f.imag))
                              for sp, f in zip(sites.species, sites.f_anom, strict=True)}
                             for sites in cp.line_sites
                             or (cp.sites,) * len(model.line_wavelengths)]
                         for cp in model.phases])



def _phase_texture(model: CompiledModel, values: dict[str, float],
                   structure: Structure) -> list[PhaseTexture]:
    """J and the two minima of P per textured phase at the answer (WP-1960).

    The writer :class:`~rietx.schemas.results.PhaseTexture` names.  Empty
    outside Rietveld mode, where no phase carries a compiled texture.
    """
    rows = []
    for ip, cp in enumerate(model.phases):
        summary = model.texture_summary(ip, values)
        if summary is None:
            continue
        j, on_reflections, on_sphere = summary
        rows.append(PhaseTexture(name=structure.phases[ip].name, texture_index=j,
                                 min_p_reflections=on_reflections,
                                 min_p_sphere=on_sphere))
    return rows


def _reflection_tick_support(model: CompiledModel, ip: int,
                             values: dict[str, float], n_rows: int) -> np.ndarray:
    """Each tick's support in σ, for phase ``ip``'s ``n_rows`` emission-line
    rows tiled in reflection order — the pairing ``tick_support`` carries.

    A tick carries its *reflection's* support, the largest window norm
    ‖y/σ‖₂ over every emission-line image of that hkl (WP-1458, WP-1523).
    One authority for :func:`_tick_rows`, the tick builder both the single and
    the joint path call (WP-1344, WP-2028), so the joint fit's low-angle
    boundary asks the question the single fit's does.
    """
    if not n_rows:
        return np.array([])
    line_support = model.reflection_support(ip, values)
    return np.tile(np.max(np.stack(line_support), axis=0), n_rows)


def _extra_peak_tick_support(model: CompiledModel,
                             values: dict[str, float]) -> list[float]:
    """The support of each ``EXTRA_TICK_KEY`` tick, paired by index with
    :meth:`CompiledModel.extra_peak_tick_positions` — a peak's images are
    judged together, as a reflection's are (:func:`_reflection_tick_support`).
    """
    images = model.extra_peak_support(values)
    best: dict[int, float] = {}
    for _, j, s in images:
        best[j] = max(best.get(j, 0.0), s)
    return [best[j] for _, j, _ in images]


def _tick_rows(model: CompiledModel, structure: Structure,
               values: dict[str, float], *, support: bool = True
               ) -> tuple[dict[str, list[float]], dict[str, list[list[int]]],
                          dict[str, list[float]]]:
    """Every tick row of one pattern: positions, Miller indices and
    support, keyed alike.

    One builder for both paths, this module's :func:`_build_result` and each
    pattern of ``joint.JointRefinement._build_result`` (WP-2028
    task 7), so a joint fit draws the rows a single fit draws: a magnetic
    phase's own ``"<phase> (magnetic)"`` row (issue #278) and the declared
    peaks' ``EXTRA_TICK_KEY`` row as well as one row per phase.

    ``support=False`` skips the support, which evaluates every reflection's
    window and cost 11 ms of the GUI preview's 20 on the fluorapatite
    example (WP-2125). Its rows then carry NaN, and the positions and indices
    are unchanged.
    """
    # Tick positions cover **every** emission line, not just the primary one.
    # The calculated pattern really does have a peak at each Kα2 position, and
    # a tick list that omitted them would make the FitReport flag every Kα2
    # peak as an unindexed impurity.
    #
    # `tick_hkl` is built here and not anywhere downstream, because a second
    # answer to *where* a tick goes is the thing this must not become: the
    # index is carried through the same sort the positions are, so a tick and
    # its Miller index cannot come apart (WP-1438).
    #
    # `tick_support` rides beside the positions on the same terms, carried
    # through the same filter and sort, so the low-angle boundary can ask
    # which ticks have anything behind them without pairing by position
    # (WP-1458).  Each tick carries its *reflection's* support: the largest
    # window norm in σ (`CompiledModel.reflection_support`, WP-1523) over every
    # emission-line image of that hkl, so a Kα2 or λ/2 image is judged with the
    # reflection it is an image of, as its index already says.  It is not a
    # result field; `_low_angle_residual` is its one reader.
    #
    # A bank has one "line" and it is not an emission line: every reflection
    # arrives at the same angle and is separated by flight time, so the
    # positions come from the four-term calibration and there is no zero shift
    # to add (that field is a 2θ offset in degrees, and a bank has no such row).
    # The ticks land on the result's own abscissa either way, which is what
    # ``RefinementResult.ticks`` now states.
    tof = _is_tof(model)
    ticks = {}
    tick_hkl = {}
    tick_support = {}
    for ip, cp in enumerate(model.phases):
        name = structure.phases[ip].name
        # where the forward model puts each peak, and which reflection each
        # position is, from the one walk every tick builder shares
        # (`CompiledModel.reflection_positions`, WP-1908): the zero shift and
        # the geometry's own shift are in it, and `hkl` is the reflection list
        # tiled once per emission line, so a Kα2 image says it is the same hkl
        # (H, m), not H: a satellite is labelled by its order (WP-1326)
        pos, hkl = model.reflection_positions(ip, values)
        if tof:
            # one row, and no support: `_low_angle_residual`, the one
            # reader of the support, does not run on a bank
            n_lines = 1
            sup = np.full(len(pos), np.nan)
        else:
            n_lines = len(model.line_wavelengths)
            sup = (_reflection_tick_support(model, ip, values, n_lines)
                   if support else np.full(len(pos), np.nan))
        keep = np.isfinite(pos)
        if cp.magnetic is not None:
            # issue #278: a magnetic phase's reflections are drawn as their
            # own tick row, as a second phase would be -- split by a purity
            # cut on the magnetic fraction (MAGNETIC_TICK_PURITY: see its
            # docstring for why the mask on ``CompiledPhase`` is not enough
            # on a k != 0 supercell).  One
            # fraction per *reflection*, tiled once per emission line (each
            # line already ``cp.reflections``-ordered, as ``pos`` is) before
            # the positions are sorted.
            # ``tick_hkl`` and ``tick_support`` are carried through the same
            # mask and the same sort as the positions, so a split row keeps its
            # Miller indices and its support.
            # the fraction is the finding's own (`_magnetic_fraction`, one
            # reader for both): a row the stated group gives no nuclear
            # structure factor is magnetic whatever the moments, so the
            # tick row and the low-angle finding agree on it at zero moments
            # (Yue's review of #1493, before-merge item 3)
            frac = _magnetic_fraction(model, values, ip)[2]
            mag_hkl = frac >= 1.0 - MAGNETIC_TICK_PURITY
            mag_row = np.tile(mag_hkl, n_lines)
            rows_out = ((name, keep & ~mag_row),
                        (f"{name} (magnetic)", keep & mag_row))
        else:
            rows_out = ((name, keep),)
        for key, sel in rows_out:
            pos_k, hkl_k, sup_k = pos[sel], hkl[sel], sup[sel]
            order = np.argsort(pos_k, kind="stable")
            ticks[key] = [float(v) for v in pos_k[order]]
            tick_hkl[key] = [reflection_label_row(r) for r in hkl_k[order]]
            tick_support[key] = [float(v) for v in sup_k[order]]

    # Declared sharp peaks are ticks too, under one reserved key.  This is the
    # whole of the member contract's clause 2 for `PeakComponent`: a hump joins
    # the reported background, a peak joins this list, and the destination is
    # read from `model.components.COMPONENT_AGGREGATE` rather than inferred.
    #
    # Without it Layer 0's `unmatched_obs` reports every declared peak as an
    # unindexed impurity — the Kα2-ticks lesson one rank over, and the same
    # failure: a peak the model *does* put intensity at, reported as
    # unexplained because nothing wrote it down.
    #
    # No zero-shift is added, unlike a phase's: the centre is the *apparent*
    # position by declaration and carries its own aberrations (see
    # `PeakComponent`).  That, and where each emission line's image falls, is
    # `CompiledModel.extra_peak_tick_positions` — one authority, because a
    # joint fit's patterns owe the same list, and a second copy is how a
    # joint fit ends up disagreeing with a single one.
    #
    # Accepted wrinkle, recorded rather than special-cased: Layer 0's
    # `Region.n_reflections` counts ticks, so these inflate that count in their
    # own regions.  It is right for segmentation and for the unmatched logic,
    # and mislabelled as a count of reflections.
    extra_ticks = model.extra_peak_tick_positions(values)
    if extra_ticks:
        ticks[EXTRA_TICK_KEY] = extra_ticks
        tick_support[EXTRA_TICK_KEY] = (
            _extra_peak_tick_support(model, values) if support
            else [math.nan] * len(extra_ticks))
    return ticks, tick_hkl, tick_support


def _uncorrected(stderr: float | None, esd_inflation: float | None) -> float | None:
    """``RefinedParameter.stderr_uncorrected``: ``stderr`` without the
    Bérar-Lelann factor the solve multiplied it by (WP-2002, B4).

    Every row's physical esd is linear in the internal esds, so one division
    by the solve's own factor undoes it on a free, tied or derived row alike.
    ``None`` where there is no esd or no factor to divide by.
    """
    if stderr is None or esd_inflation is None:
        return None
    return stderr / esd_inflation


@dataclasses.dataclass(frozen=True)
class _ProfileRefit:
    """What :meth:`Refinement.run_stage` returns on a statistics-only trial.

    A profile refit (``strategy.parameter_interval._walk``) reads the data's
    χ², the stage's status and the node it recorded, and nothing else of the
    result.  So a trial built with ``Refinement._trial(statistics_only=True)``
    stops after the statistics: no bond geometry, ticks, QPA, answer
    diagnostics or answer freeze, which were 29-31 % of the automatic
    intervals' time (WP-2354, C1a).  Everything that decides the next refit is
    written as a whole run writes it, so the profile is bit-identical wherever
    the whole result would have built.  A probe at which ``_build_result``
    raises was an error point that ended its side; here it is measured.
    """

    status: str
    statistics: Statistics
    stages: list[StageResult]
    node_id: str | None


def _answer_statistics(model: AnyCompiledModel, table: ParameterTable,
                       values: dict, curves: tuple[np.ndarray, np.ndarray] | None,
                       max_shift_over_esd: float | None,
                       ) -> tuple[Statistics, np.ndarray, np.ndarray]:
    """A result's statistics, and the ``(y_calc, y_bkg)`` they were read off.

    ``_build_result``'s first step, and the whole of what a profile refit
    reads (:class:`_ProfileRefit`, WP-2354 C1a).  ``curves`` is ``model``'s
    own ``(y_calc, y_bkg)`` at ``values``, already evaluated by the caller
    (``Refinement._final_compile``), never a second evaluation (WP-2354, C2).
    """
    if curves is None:
        y_calc = model.evaluate(values)
        y_bkg = model.background(values)
    else:
        y_calc, y_bkg = curves
    stats = compute_statistics(model.y_obs, y_calc, model.sigma,
                               n_free=count_free_parameters(model, table),
                               y_background=y_bkg)
    # copied from the outcome, never derived here (WP-1076: run_least_squares
    # is the one writer); an evaluate-only caller leaves the honest None
    stats.max_shift_over_esd = max_shift_over_esd
    return stats, y_calc, y_bkg


def _refined_rows(table: ParameterTable, theta: np.ndarray, *, guard,
                  diagnostics: list[Diagnostic], stderr_internal, correlation,
                  discarded, esd_inflation: float | None,
                  cell_runaway: Sequence[Diagnostic] | None,
                  ) -> tuple[list[RefinedParameter], dict[str, float]]:
    """``RefinementResult.parameters``, and the physical esds behind them.

    ``_build_result``'s rows, and the rows a profile refit writes its esds
    onto the models from (WP-2354 C1a), so the two cannot differ.
    """
    # ``discarded``: a tie the data determine keeps its esd (WP-2230)
    stderr_phys = (table.stderr_physical(theta, stderr_internal, correlation,
                                         discarded=discarded)
                   if stderr_internal is not None else {})
    # at_bound is the BOUND_HIT and FLOOR_HIT findings projected onto the
    # rows, never a second bound test (WP-1076).  Only the free set was
    # tested, so a tied row — in `parameters`, absent from the free vector —
    # reports None, and so does every row when no guard ran at all
    # (`replay`).  A free row on a floor of 0 is tested like any other bound
    # (WP-1938), and reads True under either code (WP-1929).  A tied row the
    # LM step held on its own limit is a finding too (WP-1325,
    # ``staged.tied_bound_findings``), so it reads True rather than None.
    # The rows an LM inequality block holds at the answer are bound findings
    # too (WP-2018 Q4, ``staged.row_findings``), which ``CONSTRAINT_ACTIVE``
    # names, so they read True as a box does.
    on_bound = {p for f in guard.at_bounds for p in f.paths} if guard is not None else set()
    tested = set(table.free_paths) | on_bound if guard is not None else set()
    # A CELL_RUNAWAY finding's own message says the named cell's value is
    # "not a measurement", so its esd is withheld while the row stays (it is
    # still a free column; WP-1301's hold is what drops a row).  Keyed on the
    # **answer-producing stage's** finding, never the run's accumulated list
    # (review of #385 round 3): staging is cumulative, so a cell reset in
    # stage 1 is refined again from its stage-start value by every later stage,
    # and the esd the last stage measured is a measurement.  ``cell_runaway`` is
    # that stage's finding; ``None`` reads it off ``diagnostics``, which is
    # right for every caller whose list is one stage's (``run_stage``, a stage
    # report, ``replay``).  The flag stays the finding's own ``where``, as
    # ``at_bound`` is a projection of ``BOUND_HIT`` and ``FLOOR_HIT``, and a
    # tie inherits it.
    withheld = _cell_runaway_withheld(table, (
        p for d in (diagnostics if cell_runaway is None else cell_runaway)
        if d.code == "CELL_RUNAWAY" for p in d.where))
    params = []
    # A row is reported iff the fit could move it: ``moving_paths``, the free
    # columns and every row C carries them to (WP-1999).  So a tied row is in
    # while a source of its tie is free, and a derived row (a rigid body's
    # atom, WP-1805) while an input of its block is.  A follower of a source
    # that is fixed, or held for the stage (WP-1301), is a constant no column
    # reached: it leaves with its source, as a cubic ``b`` beside an absent
    # ``a`` or a coordinate whose site DOF no stage freed.
    moving = set(table.moving_paths)
    for e in table.entries:
        if e.path in moving:
            stderr = None if e.path in withheld else stderr_phys.get(e.path)
            params.append(RefinedParameter(
                path=e.path, value=e.value, vary=e.vary, stderr=stderr,
                # the esd without the Bérar-Lelann factor the solve applied,
                # as GSAS-II and FullProf print it (WP-2002, B4)
                stderr_uncorrected=_uncorrected(stderr, esd_inflation),
                at_bound=(e.path in on_bound) if e.path in tested else None,
                # a single fit declares no parametric equation (WP-1325)
                equations=[],
            ))
    return params, stderr_phys


def _identifiability(guard) -> Identifiability | None:
    """What ``guard`` screened, or ``None`` where it screened nothing."""
    if guard is None:
        return None
    found = Identifiability(
        background_absorption=dict(guard.measured_background_absorption),
        extra_peak_absorption=dict(guard.measured_extra_peak_absorption),
        roughness_absorption=dict(guard.measured_roughness_absorption),
        top_correlations=list(guard.measured_top_correlations),
        soft_modes=list(guard.measured_soft_modes),
        exchangeability=list(guard.measured_exchangeability))
    return found if any(value for _, value in found) else None


def _build_result(model: AnyCompiledModel, table: ParameterTable,
                  theta: np.ndarray, *,
                  mode: Mode, status: str, stage_results: list[StageResult],
                  diagnostics: list[Diagnostic], structure: Structure,
                  stderr_internal=None, correlation=None,
                  discarded=None,
                  esd_inflation: float | None = None,
                  backend: str = "numpy", solver: str = DEFAULT_SOLVER,
                  mu_r_source: str = "given",
                  mu_r_skipped: str | None = None,
                  guard=None,
                  max_shift_over_esd: float | None = None,
                  declared_wavelengths: list[float] | None = None,
                  cell_runaway: Sequence[Diagnostic] | None = None,
                  significance: np.ndarray | None = None,
                  phase_support_sigma: float | None = PHASE_SUPPORT_SIGMA,
                  held_scales: set[int] | None = None,
                  with_geometry: bool = True,
                  curves: tuple[np.ndarray, np.ndarray] | None = None,
                  background_esd: np.ndarray | None = None,
                  ) -> RefinementResult:
    values = table.decode(theta)
    stats, y_calc, y_bkg = _answer_statistics(model, table, values, curves,
                                              max_shift_over_esd)
    params, stderr_phys = _refined_rows(
        table, theta, guard=guard, diagnostics=diagnostics,
        stderr_internal=stderr_internal, correlation=correlation,
        discarded=discarded, esd_inflation=esd_inflation,
        cell_runaway=cell_runaway)
    # the FLOOR_HIT half of the bound findings ``at_bound`` projects (in
    # ``_refined_rows``), read by the microstructure block (WP-1914) and the
    # declared-peak diagnostics (WP-2141) below.  With no guard (``replay``)
    # the recorded FLOOR_HIT diagnostics are the test, as ``cell_runaway``
    # falls back to them there, so the table cannot contradict a warning the
    # result carries.  A tied width the LM step held on its own floor is named
    # here directly (WP-1325), and ``floored_paths`` adds the ones tied to a
    # floored source
    floors = floored_paths(table, (
        {p for f in guard.at_bounds if f.code == "FLOOR_HIT" for p in f.paths}
        if guard is not None else
        {p for d in diagnostics if d.code == "FLOOR_HIT" for p in d.where}))

    # every row, and its labels and support, from the one builder the joint
    # fit's patterns call too (`_tick_rows`)
    ticks, tick_hkl, tick_support = _tick_rows(model, structure, values)

    # Quantitative phase analysis from the refined scales.  Le Bail scales are
    # degenerate with the extracted intensities, so QPA is Rietveld-only.  σ(W)
    # comes from the correlated scale block of the covariance (physical_covariance
    # reuses the same Cov_free as stderr_physical → consistent conditioning).
    qpa = None
    unmeasured_now: set[int] | None = None
    # The significance each phase's hold was decided on (WP-1523), read here
    # because the QPA rows quote it (``PhaseQuantity.support_sigma``) and
    # ``PHASE_UNCONSTRAINED`` below reads the same vector: a Rietveld fit hands
    # in the answer stage's own, any other caller gets the screen at these
    # values.
    decided = significance is not None
    if significance is None:
        significance = model.phase_support(values)
    if mode == "rietveld":
        held_now = (_held_scale_phases(stage_results[-1]) if stage_results
                    else set(held_scales or ()))
        unmeasured_now = _unmeasured_phases(model, stage_results, held=held_now)
        # what each fraction rests on, off the records the diagnostics read: the
        # BOUND_HIT paths of the one bound test (the recorded findings where no
        # guard ran, as ``floors`` falls back), and the answer stage's holds.  A
        # FLOOR_HIT is not one: a width on its zero floor is the correction off,
        # which no fraction is conditional on.  No guard and no stage record is
        # no measurement, so ``None``.
        conditions = (_phase_conditions(
            stage_results,
            {p for f in guard.at_bounds if f.code == "BOUND_HIT" for p in f.paths}
            if guard is not None else
            {p for d in diagnostics if d.code == "BOUND_HIT" for p in d.where},
            len(structure.phases))
            if guard is not None or stage_results else None)
        qpa, qpa_diagnostics = _quantify_phases(
            table, theta, stderr_internal, correlation, structure, values, model,
            unmeasured=unmeasured_now, held=held_now,
            support_sigma=[float(z) for z in significance],
            conditional_on=conditions,
            structure_free=_pawley_phase_indices(model, structure))
        diagnostics = diagnostics + qpa_diagnostics

    # Soft-restraint summary (bond/angle/value deviations).  Rietveld-only, so
    # model.restraints is None outside it and this is naturally skipped.  A
    # restraint fighting the data shows as a large deviation_over_sigma on its
    # row; no threshold of rietx's own turns that into a code (WP-2005).
    restraints_report = summarise_restraints(model.restraints, values,
                                             model.restraint_weight_scale)
    if model.restraints is not None:
        # compile-time findings about the declared rows (WP-1814 C1)
        diagnostics = diagnostics + model.restraints.findings
        diagnostics = diagnostics + _linear_stale_diagnostics(structure, values)

    # Bonding geometry, with esds through the *whole* covariance (WP-1072,
    # McCusker §10) — built here because that covariance is read off the final
    # Jacobian and never serialized, the Identifiability carrier argument.  The
    # table judges nothing; §11's "chemical sense" is the reader's call.
    # ``with_geometry=False`` is a trajectory rung's: its report is projected
    # onto a StageReport that carries no geometry, and the search was a third
    # of a rung's result build (WP-1335)
    geometry = (fit_geometry_table(model, table, theta, structure,
                               stderr_internal=stderr_internal,
                               correlation=correlation, discarded=discarded)
                if with_geometry else None)
    volumes = cell_volumes(table, theta, structure,
                           stderr_internal=stderr_internal, correlation=correlation,
                           discarded=discarded)

    # Each irrep block of a child on mode amplitudes (WP-1419): A_τ, its esd and
    # T² off the same final covariance, for geometry's reason.  Quantities only.
    # A landing whose amplitudes carry a lattice translation is read as the
    # structure it describes, with one info naming the translation.
    lattice_shifted: list[Diagnostic] = []
    distortion_totals = _distortion_totals(table, theta, structure, values,
                                           stderr_internal=stderr_internal,
                                           correlation=correlation,
                                           discarded=discarded,
                                           diagnostics=lattice_shifted)
    diagnostics = diagnostics + lattice_shifted

    # The widths read as a coherent domain size and a Δd/d (WP-1131), built
    # here for geometry's reason — the esds come off the same final Jacobian —
    # and through the same λ selector the size bound and the size flag use, so
    # the three cannot attribute one coefficient to different wavelengths.
    # ``stderr_phys`` rather than a second ``stderr_physical`` call: with a
    # correlation matrix that build is a dense n x n, which a Pawley table
    # makes large, and the two calls would return the same dict.  ``floors``
    # is the FLOOR_HIT half of the bound findings ``at_bound`` projects
    # above, so a width solve="trf" stopped a hair above zero reads absent
    # exactly where LM's lands on it (WP-1914).
    # ``tof=``: on a bank the size pair is stored in the d-space units a white
    # beam can express a specimen size in (T-3c), so the block reads L with no
    # wavelength rather than abstaining on a coefficient it could not invert.
    microstructure = microstructure_table(
        structure, values, wavelength=_longest_line_wavelength(model),
        esds=stderr_phys, floors=floors, tof=_is_tof(model))

    # WP-1343: whether the magnetic peaks are broader than the profile drew
    # them, read off the converged residual's *shape* rather than from any
    # observed-width measurement (there is none in this package).  Silent on
    # a stage that freed the term — there the trajectory is the evidence.
    diagnostics = diagnostics + magnetic_width_findings(
        model, values, esds=stderr_phys,
        free=_one_per_driver(_width_support_drivers(
            table, theta, values, stderr_phys)))

    # WP-2056: the lowest lines the data sees are magnetic-only, so no
    # nuclear line in this sample checks the low-angle asymmetry; reports
    # their position shifts and decides nothing (issue #1090)
    diagnostics = diagnostics + low_angle_asymmetry_findings(
        model, values, y_calc=y_calc, moving=table.moving_paths)

    # WP-1929: the moment angles the answer stage's covariance left out at a
    # stationary direction, read off its own record.  Their moduli carry no
    # interval yet: ``attach_stationary_intervals`` rebuilds this finding
    # once they do (WP-2060)
    if stage_results:
        diagnostics = diagnostics + moment_angle_stationary_diagnostics(
            stage_results[-1], params, structure=structure)
    # WP-2060: a modulus the data do not support, the FitReport's verdict on
    # the result, where its esd would otherwise read as an interval.  On a
    # mixed-occupancy position the verdict is the position's moment, its esd
    # through this answer's own covariance (issue #1692)
    diagnostics = diagnostics + moment_unsupported_diagnostics(
        params, cosited_moments(
            model, values, stderr_phys,
            None if stderr_internal is None else
            (None, table, theta, stderr_internal, correlation, discarded),
            stationary=(stationary_angle_paths(stage_results[-1])
                        if stage_results else ())))
    # a form-factor row evaluated past its fitted range, read off the
    # model's own compile-time check, once per result
    diagnostics = diagnostics + _form_factor_range_diagnostics(model)

    # Specimen absorption: report what was applied and, crucially, the Biso
    # bias it removed — for a capillary Rwp is provably unchanged by it, so
    # nothing else in the result would show that the correction did anything.
    absorption = _absorption_record(model, mu_r_source, mu_r_skipped, values)
    if absorption is not None:
        diagnostics = diagnostics + _absorption_diagnostics(absorption)
    diagnostics = diagnostics + _tof_absorption_diagnostics(model)

    # The other half of GSAS's I_o = I'_o/(W·I_i): whether the channel width
    # was applied, and — the case that matters — whether nobody said.
    diagnostics = diagnostics + _tof_intensity_basis_diagnostics(model)

    # The position aberration this geometry has and could not express, for the
    # same reason as above: nothing else in the result says it was unavailable
    # rather than measured at zero.
    diagnostics = diagnostics + _capillary_offset_diagnostics(model, table)
    # WP-2015: no geometry stated, so none of its corrections was available
    diagnostics = diagnostics + _geometry_unstated_diagnostics(model)

    # Surface-roughness regime fences (WP-0502): whether the fitted range can
    # see the correction at all, and whether it left its derivation's domain.
    diagnostics = diagnostics + _roughness_regime_diagnostics(model, values)

    # A declared λ/n monochromator harmonic, and what fraction of the
    # fundamental it refined to.  Empty unless the source declared one, so this
    # is silent on every model built before harmonics existed.
    diagnostics = diagnostics + _harmonic_diagnostics(
        model, values, set(table.free_paths), stderr_phys)

    # A refined wavelength, reported in ppm against its declared value — the
    # single-pattern twin of the joint diagnostic in ``joint.py`` (WP-1134),
    # for the case the held-cell fence exists to admit.  Empty unless a
    # wavelength was actually freed, and only when the caller passed the
    # pre-fit declared values: a wavelength refines against the *held cell*
    # here, which is the clause that differs from the joint framing.  ``replay``
    # passes nothing and reuses the node's recorded diagnostics instead.
    if declared_wavelengths is not None:
        diagnostics = diagnostics + _wavelength_calibration_diagnostics(
            declared_wavelengths, table, values, stderr_phys,
            pinned_by=_WAVELENGTH_PINNED_BY_HELD_CELL)

    # A phase the data cannot see (WP-1110), and what the run did about it
    # (WP-1301).  Named here rather than left to HIGH_CORRELATION, which reports
    # the ρ≈1 between the phase's cell and its scale — the symptom — while this
    # reports the cause.  The stage records carry the hold, so the message and
    # the record quote one measurement.  The significance is the answer
    # stage's own (WP-1523): a Rietveld fit hands in the vector its hold was
    # decided on, and any other caller (Le Bail, Pawley, a replay) gets the
    # screen at these values, an upper bound on the scale's significance.
    # Read against the plan's threshold, the hold's own, or the default
    # where the plan switched the hold off (``_reported_support_sigma``).
    support_sigma = _reported_support_sigma(phase_support_sigma)
    # one cause, one finding (WP-2018 Q3): the phase's own FLOOR_HIT and
    # CELL_RUNAWAY are folded in, read above from the records first
    absorbed: list[Diagnostic] = []
    diagnostics = _absorb_second_codes(diagnostics, _phase_support_diagnostics(
        significance, model.phase_line_counts(),
        _range_text(model), list(table.free_paths), structure,
        stage_results, decided=decided, sigma=support_sigma,
        quantified=model.mode == "rietveld", unmeasured=unmeasured_now,
        read_at_data=_scales_read_at_the_data([model], [table], decided),
        reach=table.column_reach(), absorb=diagnostics, absorbed=absorbed,
        beside_pawley=_phases_beside_pawley(model, decided)),
        absorbed)

    # A phase whose scale and B the range cannot separate (WP-1534), and what
    # its fraction is conditional on.  Read off the stage records, which carry
    # the hold, so the finding and the record quote one measurement.
    diagnostics = diagnostics + _scale_b_ridge_diagnostics(
        [model], [values], structure, stage_results)

    # A refined occupancy past a full site (WP-2002): Atom.occ has no ceiling,
    # so this is what meets one.
    diagnostics = diagnostics + _occupancy_flag_diagnostics(
        values, set(table.moving_paths), structure, stderr_phys)

    # A free rigid-body DOF the data gave no gradient (WP-1805): named, never
    # left to read as a body that refined
    if stderr_internal is not None:
        diagnostics = diagnostics + _rigid_body_unsupported(table, stderr_phys)

    # The width census against the answer's own widths (WP-1336, issue #249):
    # the one width check that looks at the data rather than at a refined
    # coefficient, so it speaks where no size or strain term is freed.  Why
    # here and not as a precondition call:
    # ``indexing.diagnostics.refinement_width_diagnostics``.
    diagnostics = diagnostics + _width_census_diagnostics(model, values, structure,
                                                          significance, support_sigma)

    # The two robustness statements that are about the *run* rather than a
    # parameter, so they are Diagnostics here rather than GuardFindings (which
    # exist to carry paths — these have none).  Both cover the silent-failure
    # case a batch caller hits: a status of "converged" that is true of the
    # solver and false of the answer (WP-1028 §§(c),(d)).
    diagnostics = (diagnostics
                   + _far_from_data_diagnostics(model, y_calc, y_bkg, stats,
                                              values, table.free_bounds())
                   + _max_iter_diagnostics(stage_results)
                   + _lebail_cap_diagnostics(stage_results)
                   + _slow_descent_diagnostics(stage_results))

    # Does the data support it (WP-1071): the observation/parameter ratio and
    # the step size, both reported and neither gating.  Built before the
    # result so the diagnostic and the record quote one measurement.
    support = data_support(model, values, table)
    diagnostics = diagnostics + _data_support_diagnostics(support, model)

    # A manual background's held heights: what the absorption screen left out,
    # and each held point read against the data (WP-2382).
    diagnostics = diagnostics + _background_point_diagnostics(model, table, y_calc)

    # What a declared sharp peak did, once the fit has an answer about it
    # (WP-1103).  Built after ``ticks`` because "is this component sitting on a
    # reflection" is asked against the same predicted positions Layer 0 uses,
    # and the two must not disagree about where the model puts a line.  "On
    # its floor" is the bound test's ``floors`` above, never a distance of its
    # own (WP-2141).
    diagnostics = diagnostics + _extra_peak_diagnostics(
        model, values, ticks, table, floors=floors)

    # What the reader repaired or noticed in the file, last so that a code the
    # fit raised itself keeps the fit's reading (WP-2304).
    diagnostics = diagnostics + _reader_diagnostics(model, diagnostics)

    # Degeneracy evidence off the answer-producing stage's Jacobian, which is
    # not serialized and so cannot be recovered later (WP-1055/-1056).  The
    # same numbers the guards screened, carried whole rather than as the
    # fired subset — the FitReport's background and identifiability sections
    # quote them.
    identifiability = _identifiability(guard)

    return RefinementResult(
        status=status, mode=mode,
        parameters=params, statistics=stats,
        stages=stage_results, diagnostics=diagnostics,
        provenance=Provenance(package_version=_VERSION, created_utc=_utcnow(),
                              backend=backend, dtype=backend_dtype_note(backend),
                              solver=solver,
                              report_thresholds_version=THRESHOLDS_VERSION),
        # **The fit's own abscissa, and only ever the one it ran on.**  A
        # microsecond must never reach a member called ``two_theta``: that is
        # the whole content of the T-1 fence one rank down, and this is the one
        # place in the package that could break it, being the only writer of
        # the field on a single-pattern fit.  Written as a matched pair —
        # one of the two is the grid and the other is ``None``.
        two_theta=None if _is_tof(model) else model.grid.tolist(),
        tof=model.grid.tolist() if _is_tof(model) else None,
        y_obs=model.y_obs.tolist(),
        y_calc=y_calc.tolist(), y_background=y_bkg.tolist(),
        # the answer stage's solve wrote it (WP-2368); ``inf`` is undetermined
        y_background_esd=(None if background_esd is None else
                          [float(e) if np.isfinite(e) else None
                           for e in background_esd]),
        sigma=model.sigma.tolist(),
        ticks=ticks, tick_hkl=tick_hkl, radiation=_radiation(model, values),
        qpa=qpa, restraints=restraints_report, geometry=geometry,
        distortion_totals=distortion_totals,
        cell_volumes=volumes,
        microstructure=microstructure,
        phase_agreement=_phase_agreement(model, values, structure),
        texture=_phase_texture(model, values, structure),
        data_support=support,
        air_scatter_chi2_share=_air_scatter_chi2_share(model, values, y_calc, stats),
        roughness_intensity_decrease=_roughness_intensity_decrease(model, values),
        low_angle_residual=_low_angle_residual(model, values, y_calc, stats, ticks,
                                               tick_support),
        absorption=absorption, identifiability=identifiability,
        instrument_at_defaults=_instrument_at_defaults(model, table),
        # Declared, not measured, so it is written here rather than behind the
        # guard above: every caller of this function has a compiled model, which
        # is the whole authority for the count, so ``replay`` reports it too.
        # Every declared component, both members — the field is named for
        # the list and a client reads it as that list's length.  It was
        # ``len(component_paths)`` while a hump was the only member and the
        # two coincided; since WP-1103 that tuple is the background-landing
        # half alone, so the sum is what keeps the name true.
        n_extra_components=(len(model.component_paths)
                            + len(model.peak_components)),
        n_background_components=len(model.component_paths),
        sigma_rule=model.sigma_rule,
    )


def _model_diagnostics(structure: Structure, instrument: Instrument,
                       mode: Mode) -> list[Diagnostic]:
    """What a result says of the model it was given, whichever way it ran.

    Facts of the structure and the instrument alone, so a fit, one stage and a
    history step drawn again (:func:`_replay_parts`) all state them.
    """
    return (_symmetry_silence_diagnostics(structure, mode)
            + _dispersion_diagnostics(structure, instrument)
            + _resonant_absorber_diagnostics(structure, instrument)
            + _species_fallback_diagnostics(structure, instrument))


def _answer_diagnostics(model: CompiledModel, table: ParameterTable,
                        structure: Structure, stages: list[StageResult], *,
                        origins, since) -> list[Diagnostic]:
    """What a result says of its answer before :func:`_build_result` adds the
    rest: a finding here is read off the compiled model, the table and the
    stage records, never off the solve.

    ``fit`` and ``run_stage`` hand in the records of the stages they ran, and a
    history step drawn again the one :func:`_step_record` reads off its node
    (WP-1990).  So a finding added here is stated after a move in the history
    too.  One that needs the solve itself (``CONSTRAINT_ACTIVE``) or the plan
    (``STAGE_PATH_UNKNOWN``) belongs to the two runners, and
    ``tests/test_history_step_findings.py`` lists each with its reason.
    ``structure`` holds the answer's coordinates, and ``since`` is
    :func:`_anti_bump_start_phases` before any stage moved them.
    """
    out: list[Diagnostic] = []
    if model.pawley is not None:
        out += _pawley_unresolved_diagnostics(model, structure)
        out += _pawley_off_data_diagnostics(model, structure)
    out += standard_width_diagnostics(structure)
    out += _parent_strain_held_diagnostics(stages, table.free_paths, structure)
    out += _instrument_width_held_diagnostics(stages)
    out += _origin_diagnostics(table, stages, origins=origins)
    out += _window_loss_diagnostics(stages)
    if model.mode == "rietveld":
        out += _restraint_pairs_stale_diagnostics(structure, since)
        out += _body_contacts_unchecked_diagnostics(structure, since)
    return out


#: A Le Bail pass that lowers Rwp by no more than this fraction, or raises it by
#: no more, has reached a fixed point.  Measured on WP-1323's baseline: cells
#: exact 16.908 -> 16.908 (0), cells +0.3 % 16.969 -> 16.967 (1e-4).
LEBAIL_CONVERGED_REL = 1e-4


def _lebail_stop_diagnostic(reason: str, kept: int, rows: list[float],
                            cap: int) -> Diagnostic:
    """``LEBAIL_ALTERNATION_STOPPED``: why the passes stopped, and which was kept (WP-1323).

    One ``info`` record whatever the reason (WP-2005, settled 2026-11-22):
    every stop reason rests on an Rwp change (:data:`LEBAIL_CONVERGED_REL`),
    and the kept pass is the best one the alternation visited.  The message
    names the reason and carries every pass's Rwp, the rejected pass's
    beside the kept one's, so a caller who wants a gate on the rise (issue
    #1830) writes it.  A run that hit the cap with Rwp still falling is
    truncated rather than finished, and one that wandered has a
    start-state-dependent answer; the reason says which.
    """
    table = ", ".join(f"{100 * r:.3f}" for r in rows)
    said = {"converged": "reached a fixed point",
            "non_monotone": "stopped at the first pass that did not lower Rwp",
            "cap": f"reached the cap of {cap} passes with Rwp still falling"}[reason]
    return Diagnostic(
        level="info",
        code="LEBAIL_ALTERNATION_STOPPED", where=[],
        message=(f"The Le Bail alternation {said}. Pass {kept} of {len(rows)} "
                 f"was kept (Rwp % per pass: {table})."),
        suggestion={
            "converged": None,
            "non_monotone": None,
            "cap": ("Raise plan.lebail_passes, or continue from this state "
                    "with another fit()."),
        }[reason],
        value=float(rows[kept - 1]))


def _extract_reflections(model: CompiledModel | None) -> list[ReflectionState]:
    """Capture the per-hkl state that is not in the parameter vector.

    Le Bail intensities are tagged ``lebail_extracted`` (no esds); Pawley
    intensities are ``pawley_refined`` and carry their per-reflection esds and
    ``varied=True`` — the distinction is what lets a checkout reseed a Le Bail
    fixed point but restore a Pawley refinement's actual values.
    """
    if model is None or all(cp.mode == "rietveld" for cp in model.phases):
        return []
    out: list[ReflectionState] = []
    for ip, cp in enumerate(model.phases):
        # per phase: a Pawley phase beside Rietveld ones (WP-2321)
        if cp.hkl_intensity is None or cp.mode == "rietveld":
            continue
        is_pawley = cp.mode == "pawley"
        stderr_all = (model.pawley.stderr
                      if (is_pawley and model.pawley is not None) else None)
        order = cp.reflections.satellite_order
        state = ReflectionState(
            phase_index=ip,
            hkl=[[int(v) for v in h] for h in cp.reflections.hkl],
            # WP-1326: the parent H alone does not identify a row — a phase
            # with a propagation vector has up to two satellites sharing one
            # H — so the key a checkout matches on is (H, m).  ``None`` for a
            # phase with no k: the document gains that one null and nothing
            # else, which is what makes the version bump additive.
            satellite_order=(None if order is None
                             else [int(v) for v in order]),
            intensity=[float(v) for v in cp.hkl_intensity],
            kind="pawley_refined" if is_pawley else "lebail_extracted",
            varied=is_pawley,
        )
        if is_pawley and stderr_all is not None:
            # a member of a lattice-merged group has no esd of its own: its
            # value is its share of the measured sum (WP-2315)
            state.stderr = [float(v) for v in model.pawley.member_stderr(ip)]
        if is_pawley and model.pawley is not None:
            state.merged_groups = _merged_group_states(model.pawley, ip, cp)
        out.append(state)
    return out


def _merged_group_states(pb, ip: int, cp) -> list[MergedGroup]:
    """Phase ``ip``'s lattice-merged groups as the measured record (WP-2315).

    Each group is one Pawley column (``PawleyBlock.merged``), so its summed
    intensity is the column's value and its esd is the column's esd.  The
    members' own intensities in ``ReflectionState.intensity`` are shares of
    that sum and carry an infinite esd.
    """
    r0, r1 = pb.refl_slices[ip]
    hkl = cp.reflections.hkl
    out: list[MergedGroup] = []
    for g in pb.merged:
        if not r0 <= g[0] < r1:
            continue
        local = [int(r) - r0 for r in g]
        col = int(pb.refl_col[g[0]])
        sd = None if pb.stderr is None else float(pb.stderr[col])
        out.append(MergedGroup(
            hkl=[[int(v) for v in hkl[k]] for k in local],
            intensity=float(cp.hkl_intensity[local].sum()),
            stderr=sd))
    return out


def _reflection_keys(hkl, order) -> list[tuple]:
    """(h, k, l, m) per row — the key a Le Bail intensity is matched on.

    ``m`` is the satellite order (WP-1326) and is 0 on every nuclear row, so a
    phase with no propagation vector produces exactly the keys the three-index
    form did with one constant appended, and matching is unchanged.  With a
    propagation vector the parent H alone is ambiguous: H + k and H − k are
    two reflections at two positions carrying two intensities.
    """
    if order is None:
        return [(int(h[0]), int(h[1]), int(h[2]), 0) for h in hkl]
    return [(int(h[0]), int(h[1]), int(h[2]), int(m))
            for h, m in zip(hkl, order, strict=True)]


def _scatter_lebail(lookup: dict[tuple, float], cp_new) -> None:
    """Write intensities into a freshly compiled phase, matching by (hkl, m)."""
    if cp_new.hkl_intensity is None:
        return
    keys = _reflection_keys(cp_new.reflections.hkl,
                            cp_new.reflections.satellite_order)
    for i, key in enumerate(keys):
        value = lookup.get(key)
        if value is not None:
            cp_new.hkl_intensity[i] = value


def _copy_seeded_column(jac: np.ndarray, jac2: np.ndarray, i: int,
                        blocks_now, blocks_seeded, path: str) -> None:
    """Carry candidate column ``i`` from :meth:`Refinement.suggest`'s seeded
    build into the current state's Jacobian, one row block at a time.

    The two builds share the data rows but not always every penalty block:
    a seeded Stephens block decides which Pawley reflections count as
    overlapped (a width did too, until WP-1938 stopped seeding one), so
    the equal-split restraint block can differ in length and a whole-column
    copy dies in a numpy broadcast (#244).  A block of equal length is
    copied; one whose length differs keeps the current state's rows, which
    is exact only where the column is zero in both builds — true of every
    table column against the Pawley restraint, whose rows read the intensity
    tail alone — and that is checked where it is used rather than assumed.
    """
    for now, seeded in zip(blocks_now, blocks_seeded):
        if now.n == seeded.n:
            jac[now.rows, i] = jac2[seeded.rows, i]
        elif np.any(jac[now.rows, i]) or np.any(jac2[seeded.rows, i]):
            raise ValueError(
                f"suggest(): seeding {path!r} off its floor changed the "
                f"{now.name} block from {now.n} to {seeded.n} rows, and "
                f"{path!r} reaches that block, so its seeded column cannot be "
                f"carried into the current state; seed {path!r} off its floor "
                f"yourself (set_values) and ask again")


def _carry_lebail(old: CompiledModel, new: CompiledModel) -> None:
    """Carry per-hkl intensities across a stage recompile (match by (hkl, m))."""
    for cp_old, cp_new in zip(old.phases, new.phases, strict=True):
        if cp_old.hkl_intensity is None or cp_new.mode == "rietveld":
            continue
        keys = _reflection_keys(cp_old.reflections.hkl,
                                cp_old.reflections.satellite_order)
        lookup = {key: float(cp_old.hkl_intensity[i])
                  for i, key in enumerate(keys)}
        _scatter_lebail(lookup, cp_new)


def _restore_lebail(states: list[ReflectionState], model: CompiledModel) -> None:
    """Re-seed per-hkl intensities from a checkpoint (match by (hkl, m))."""
    for state in states:
        if (not 0 <= state.phase_index < len(model.phases)
                or model.phases[state.phase_index].mode == "rietveld"):
            continue
        keys = _reflection_keys(state.hkl, state.satellite_order)
        lookup = {key: state.intensity[i] for i, key in enumerate(keys)}
        _scatter_lebail(lookup, model.phases[state.phase_index])


def _recorded_pawley_stderr(states: list[ReflectionState],
                            model: CompiledModel) -> np.ndarray:
    """The esd a step recorded for each Pawley column, ``inf`` where it has none.

    A merged group's esd is its summed intensity's
    (:func:`_merged_group_states`)."""
    pb = model.pawley
    out = np.full(pb.n, np.inf)
    for state in states:
        ip = state.phase_index
        if (state.stderr is None or not 0 <= ip < len(model.phases)
                or model.phases[ip].mode != "pawley"):
            continue
        own = dict(zip(_reflection_keys(state.hkl, state.satellite_order),
                       state.stderr, strict=True))
        # a merged group has no satellites: only a phase without k merges
        for g in state.merged_groups or []:
            own.update({(*h, 0): g.stderr for h in g.hkl})
        cp, r0 = model.phases[ip], pb.refl_slices[ip][0]
        for k, key in enumerate(_reflection_keys(cp.reflections.hkl,
                                                 cp.reflections.satellite_order)):
            value = own.get(key)
            if value is not None:
                out[pb.refl_col[r0 + k]] = value
    return out


#: a Pawley overlap group is reported unresolved when *any* member carries a
#: relative esd above this — that reflection's intensity is not apportioned by
#: the data even though the group sum is fixed
PAWLEY_UNRESOLVED_REL = 0.3


def _pawley_unresolved_diagnostics(model: CompiledModel,
                                   structure: Structure) -> list[Diagnostic]:
    """Flag overlapped groups whose intensity *split* the data cannot resolve.

    The summed intensity of an overlapped group is determined; its partition is
    not.  With no restraint row on the split (``PAWLEY_OVERLAP_LAMBDA``, 0 by
    default since WP-2062) that ambiguity shows as a large or absent
    per-reflection esd; a caller's weighted rows make it large.  A group is reported when *any* member's relative esd
    exceeds :data:`PAWLEY_UNRESOLVED_REL` — a reflection the data cannot pin is a
    confident-wrong-singleton risk even when a stronger neighbour in the same
    group is well determined, so flagging the whole group is the safe report.

    A group of **two phases' reflections** (``PawleyBlock.cross_groups``,
    WP-2062) is tested and reported the same way: no restraint splits it, and
    its members' esds say the data cannot.  A phase's own group that shares
    a column with a cross group is merged into it, whole or in part, so no
    reflection is reported twice with two different sums.  A cross group's
    sum mixes two phases, so its suggestion says it is a datum for neither.

    The message quotes the sum with its esd through the members' covariance
    (``PawleyBlock.group_sum_stderr``, #1852): the members are
    anticorrelated, so their esds added in quadrature overstate it.  A sum
    the data do not determine has no esd, and its suggestion names no datum.
    """
    pb = model.pawley
    if pb is None or pb.stderr is None or not (pb.groups or pb.cross_groups):
        return []
    out: list[Diagnostic] = []
    intens = model.pawley_x0()
    groups = pb.overlap_groups()
    sums = pb.group_sum_stderr or [None] * len(groups)
    for (g, own), sum_esd in zip(groups, sums, strict=True):
        inten = intens[list(g)]
        sd = np.asarray(pb.stderr)[list(g)]
        rel = sd / np.maximum(np.abs(inten), 1e-10)
        if float(np.max(rel)) < PAWLEY_UNRESOLVED_REL:
            continue  # every member is pinned by the data — the split is real
        labels = [_pawley_label(pb, model, structure, gi) for gi in g]
        # a lattice-merged column is several reflections (WP-2315)
        n_refl = sum(len(pb.column_members(gi)) for gi in g)
        total = float(np.sum(inten))
        # a split on a direction the covariance discards has no esd (WP-2219)
        worst = (f"the relative esd of an individual value reaches "
                 f"{float(np.max(rel)):.0%}." if np.all(np.isfinite(rel))
                 else "an individual value has no esd.")
        if sum_esd is None:
            found = (f"The data do not determine their summed intensity "
                     f"({total:.4g}) either, and {worst}")
            action = "Use neither the individual values nor their sum as a datum."
        else:
            found = (f"Their summed intensity, {_value_pm_esd(total, sum_esd)}, "
                     f"is determined, and {worst}")
            action = ("Use the group's summed intensity as the datum."
                      if own else
                      "Quote the group's summed intensity with both phases "
                      "named: it is a datum for neither phase alone.")
        out.append(Diagnostic(
            level="info", code="PAWLEY_OVERLAP_UNRESOLVED", where=labels,
            message=f"{n_refl} reflections overlap too strongly to split. {found}",
            suggestion=action,
        ))
    return out


def _value_pm_esd(value: float, esd: float) -> str:
    """``value ± esd``, the esd to two significant figures and the value
    rounded at the esd's last digit, so the printed value is never rounded
    more coarsely than its own esd (a ``.4g`` value is, past 10⁴ esds)."""
    places = max(0, 1 - math.floor(math.log10(esd)))
    return f"{value:.{places}f} ± {esd:.{places}f}"


def _pawley_off_data_diagnostics(model: CompiledModel,
                                 structure: Structure) -> list[Diagnostic]:
    """Name, per phase, the reflections whose intensity came from the ridge.

    A reflection with no emission line centred on the fitted data is kept in
    the list (so a stage can move it onto the data) and ridged toward zero
    (:meth:`CompiledModel.build_pawley_restraint`, WP-1459).  Its reported
    intensity is then the ridge's answer, not the data's, and nothing in the
    value or its esd says so — the overlap rows' precedent
    (:func:`_pawley_unresolved_diagnostics`) is to name what the restraint set.
    """
    pb = model.pawley
    if pb is None or not pb.off_data:
        return []
    by_phase: dict[int, list[str]] = {}
    n_refl: dict[int, int] = {}
    for gi in pb.off_data:
        members = pb.column_members(gi)
        ip = members[0][0]
        by_phase.setdefault(ip, []).append(_pawley_label(pb, model, structure, gi))
        # a lattice-merged column is several reflections (WP-2315)
        n_refl[ip] = n_refl.get(ip, 0) + len(members)
    return [Diagnostic(
        level="info", code="PAWLEY_OFF_DATA_RIDGED", where=labels,
        message=(f"{n_refl[ip]} reflection(s) of {structure.phases[ip].name} have "
                 f"no emission line centred on the fitted data, so their "
                 f"intensities come from the restraint."),
        suggestion="Do not export or use these intensities. Widen the fitted "
                   "range if you need them.",
    ) for ip, labels in by_phase.items()]


def _symmetry_silence_diagnostics(structure: Structure,
                                  mode: str = "rietveld") -> list[Diagnostic]:
    """The two ways a structure's symmetry can be wrong without saying so.

    Both are about *how many atoms a site puts in the cell* — the number that
    feeds ``phase_zmv`` and therefore every weight fraction — and neither shows
    up in Rwp, which is why they are reported here rather than left to a fit to
    reveal (issues #215 and #217, WP-1324).

    ``SITE_SNAPPED_TO_SPECIAL_POSITION``: a site within the site tolerance of a
    special position but not on it.  ``crystallography.symmetry`` builds the
    message, so a structure read from a CIF says the same thing on the reader's
    channel that a hand-built one says here.

    ``SPACE_GROUP_SETTING_ASSUMED``: a bare H-M symbol where the tables hold
    more than one setting.  The **composition each setting implies** is the
    discriminator, not the symbol — spinel's tetrahedral and octahedral
    multiplicities swap between ``F d -3 m:1`` and ``:2``, so origin-2
    coordinates under the bare symbol give A₂BO₄ where AB₂O₄ was meant — so the
    message quotes both, and the caller recognises which one they meant.

    ``mode`` decides how much of that a phase's atoms can be asked.  Outside
    ``"rietveld"`` they are a Le Bail or Pawley **scaffold** — one dummy atom
    standing in for a structure nobody supplied — so a snap is a report about a
    placeholder and a composition is a fiction (``C8`` from the dummy carbon).
    The setting still matters there and is still reported: ``:H`` against
    ``:R`` changes the operators themselves, not only the origin.
    """
    from .crystallography.symmetry import (
        resolve_group,
        setting_diagnostics,
        snap_diagnostics,
        split_group_label,
    )

    out: list[Diagnostic] = []
    for i, phase in enumerate(structure.phases):
        sg = resolve_group(phase.space_group, phase.symmetry_operations)
        structural = mode == "rietveld" and not is_scaffold_phase(phase)
        if structural:
            out.extend(snap_diagnostics(
                sg,
                [(a.label, (a.x.value, a.y.value, a.z.value)) for a in phase.atoms],
                source=f"phase {phase.name!r}", prefix=f"phases.{i}"))

        # **A label is not a symbol.**  The setting-assumed warning asks which
        # of a *symbol's* tabulated settings gemmi picked; a phase carrying its
        # own operation list has no ambiguity to warn about — the operations
        # say which setting it is in — and the bracketed label names a type
        # rather than a setting, so resolving it here would compare the cell
        # contents of settings the phase never claimed to be in.
        if split_group_label(phase.space_group) is not None:
            continue
        # ``mode`` decides whether the atoms may be asked for a composition:
        # outside rietveld they are a scaffold and ``C8`` from a dummy carbon is
        # a fiction.  The setting is reported either way.
        out.extend(setting_diagnostics(
            phase.space_group,
            source=f"phase {phase.name!r}",
            where=[f"phases.{i}.space_group"],
            cell=(tuple(getattr(phase.cell, n).value
                        for n in ("a", "b", "c", "alpha", "beta", "gamma"))
                  if structural else None),
            sites=([(a.species, a.x.value, a.y.value, a.z.value, a.occ.value)
                    for a in phase.atoms] if structural else None)))
    return out


def _form_factor_range_diagnostics(model: CompiledModel) -> list[Diagnostic]:
    """``MAGNETIC_FORM_FACTOR_COMPUTED_TAIL``: the Brown form-factor rows this
    model's reflection list evaluates past the range he fitted them over,
    where the value is the blend onto (then) the row's computed free-ion tail,
    once per result (in a joint fit, once per histogram that reaches it), as
    ``info``: it records that the computed tail was used
    (the #1806 ruling: past Brown's range f² is 6 × 10⁻⁵ (Mn²⁺) to 7 × 10⁻³ (Nd³⁺)
    of its low-angle value, so nothing is owed), which
    :func:`~.crystallography.magnetic.form_factor.approximation_name` also
    names on every result.

    Read off ``MagneticSites.past_range``, which the stage compile wrote from
    the table's one range check (``form_factor.past_fitted_range``), so this is
    a projection of that decision and never a second comparison.  An ion
    served from a computed table never appears: it is computed on its whole
    range.  ``where`` is the moment parameters of every atom carrying such a
    row, ``value`` the largest s.
    """
    rows: dict[tuple[str, int], object] = {}
    where: list[str] = []
    for ip, cp in enumerate(model.phases):
        msites = getattr(cp, "magnetic", None)
        if msites is None or not msites.past_range:
            continue
        for j, rec in msites.past_range:
            key = (rec.ion, rec.order)
            if key not in rows or rec.stol > rows[key].stol:
                rows[key] = rec
            for k in range(msites.n_dofs(j)):
                path = f"phases.{ip}.atoms.{j}.moment.dof{k}"
                if path not in where:
                    where.append(path)
    if not rows:
        return []
    recs = sorted(rows.values(), key=lambda r: (r.ion, r.order))
    named = "; ".join(
        f"{r.ion} ⟨j{r.order}⟩ to s = {r.stol:.3g} Å⁻¹ (Brown's fit ends at "
        f"{r.s_max:g})" for r in recs)
    return [Diagnostic(
        level="info", code="MAGNETIC_FORM_FACTOR_COMPUTED_TAIL",
        where=where, value=max(r.stol for r in recs),
        message=(f"past the range Brown fitted these magnetic form factors "
                 f"over, their values at the highest angles come from "
                 f"computed free-ion curves (computed for rietx, not "
                 f"peer-reviewed): {named}. A crystal's form factor departs "
                 f"from a free ion's out there (covalency, the aspherical "
                 f"⟨j4⟩ term)."),
        suggestion=("Nothing to do: past Brown's ranges a magnetic form "
                    "factor is already below 1 % of its low-angle value in "
                    "f², so these reflections carry little magnetic "
                    "intensity."))]


def _charge_not_stated_diagnostics(structure: Structure,
                                   instrument: Instrument) -> list[Diagnostic]:
    """``MAGNETIC_SITE_CHARGE_NOT_STATED``: on an X-ray histogram, a site that
    carries a moment and whose species is a bare element.  Its X-ray
    scattering factor is the neutral atom's, as every program and the
    International Tables read a bare label, while its magnetic form factor
    (on a neutron histogram) is the moment's own stated ion (a bare one is
    refused).  An ``info`` record: the X-ray reading is the standard one and
    nothing is owed.  Read narrowly (moment sites only), since a row on every
    bare species would fire on nearly every X-ray fit (WP-2037, "Attention
    is a cost", clause 1).
    """
    from .crystallography.magnetic.form_factor import is_bare

    if instrument.source.kind != "xray_cw":
        return []
    where: list[str] = []
    named: list[str] = []
    for ip, phase in enumerate(structure.phases):
        for j, atom in enumerate(phase.atoms):
            if atom.moment is None or not is_bare(atom.species):
                continue
            where.append(f"phases.{ip}.atoms.{j}.species")
            named.append(f"{atom.label!r} ({atom.species})")
    if not where:
        return []
    return [Diagnostic(
        level="info", code="MAGNETIC_SITE_CHARGE_NOT_STATED", where=where,
        message=(f"the moment-bearing site(s) {', '.join(named)} state no "
                 f"charge in their species, so their X-ray scattering factor "
                 f"is the neutral atom's; their magnetic form factor reads "
                 f"the moment's ion."),
        suggestion=("Nothing to do for the X-ray model; write the species "
                    "with its charge (Atom.species = 'Fe3+') if the ion's "
                    "scattering factor is wanted."))]


def _dispersion_diagnostics(structure: Structure,
                            instrument: Instrument) -> list[Diagnostic]:
    """Flag anomalous corrections the model is *not* applying.

    ``Source.dispersion`` has been **on by default since v1.0**, so this fires
    only for a caller who set it to ``None`` — declining is now the act that
    needs saying out loud, and the two legitimate reasons for it (reproducing
    a pre-v1.0 number, or a wavelength inside an absorption-edge interval
    where the table is wrong in principle) both leave a fit whose intensities
    are knowingly mis-scaled.  The size reported is the change in |f|² at sinθ/λ = 0,
    ((Z + f′)² + f″²)/Z², which is the fraction by which every reflection of
    that species' contribution is mis-scaled, for every element the table
    holds at this wavelength, largest first; an element it does not hold there
    (on an absorption edge, or off the table) is named as such, because its
    change is unknown and near an edge is the largest.  One ``info`` record with no threshold (WP-2005, settled
    2026-11-22): the 2 % and 5 % that once decided whether it fired and at
    which level were rietx's own, and whether a given change matters is the
    caller's to weigh against the number they quote.  A refinement is never blocked
    by a lookup failure here, because enabling the block is what should raise,
    not describing it.
    """
    import gemmi

    from .crystallography.dispersion import dispersion, normalize_element

    # A neutron source has no anomalous dispersion to neglect: f'/f'' is an
    # X-ray core-level effect, so this diagnostic would be advising a caller to
    # restore a correction that does not exist for their radiation. The neutron
    # analogue -- complex b near a nuclear resonance -- belongs to a handful of
    # nuclides rather than to the source, and lives in crystallography.neutron.
    if instrument.source.kind != "xray_cw":
        return []
    if instrument.source.dispersion is not None:
        return []
    lam = instrument.source.primary_wavelength
    effects: dict[str, float] = {}
    unknown: list[str] = []
    for phase in structure.phases:
        for atom in phase.atoms:
            try:
                sym = normalize_element(atom.species)
                z = float(gemmi.Element(sym).atomic_number)
            except (KeyError, ValueError):
                continue
            if sym in effects or sym in unknown or z <= 0.0:
                continue
            try:
                fp, fpp = dispersion(sym, lam)
            except (KeyError, ValueError):
                unknown.append(sym)
                continue
            effects[sym] = abs(((z + fp) ** 2 + fpp ** 2) / z ** 2 - 1.0)
    if not effects and not unknown:
        return []
    says = []
    if effects:
        named = ", ".join(f"{s} {v:.1%}" for s, v in
                          sorted(effects.items(), key=lambda kv: -kv[1]))
        says.append(f"At lambda = {lam:.5f} A it would change |f|^2 at "
                    f"sin(theta)/lambda = 0 by {named}.")
    if unknown:
        says.append(f"For {', '.join(unknown)} the table has no value at "
                    f"lambda = {lam:.5f} A (an absorption edge, or a "
                    "wavelength off the table), so the change is not known.")
    return [Diagnostic(
        level="info", code="DISPERSION_NEGLECTED",
        value=None if unknown else max(effects.values()),
        message="Anomalous scattering is off. " + " ".join(says),
        suggestion=("To restore it, set Dispersion()." if not unknown else
                    f"To restore it, supply f' and f'' for {', '.join(unknown)} through "
                    "Dispersion(overrides=...): Dispersion() alone is refused "
                    "where the table has no value."),
    )]


#: Which resonant absorbers ``NEUTRON_STRONG_ABSORBER`` names: 1000 barn sits in
#: the gap this table has between the four classic black absorbers (Cd 2520,
#: Eu 4530, Sm 5922, Gd 49700) and Yb, whose element absorbs 34.80 and whose
#: resonance lives in one minority isotope (``168Yb``, 2230).  Any line inside
#: the gap names the same four (``tests/test_neutron_cw.py``).
RESONANT_ABSORBER_SEVERE_BARN = 1000.0


def _resonant_absorber_diagnostics(structure: Structure,
                                   instrument: Instrument) -> list[Diagnostic]:
    """Name a resonant absorber instead of silently using its thermal ``b``.

    The neutron analogue of ``DISPERSION_NEGLECTED`` (issue #113 (a),
    WP-1312).  For a handful of nuclides the tabulated bound coherent
    scattering length is complex and varies with wavelength near a nuclear
    resonance; ``b_Sears.dat`` stores the **real part of the thermal value**
    and nothing else, so a refinement of such a species is using a number that
    is incomplete rather than wrong.  At one constant wavelength away from the
    resonance the thermal value is the right one, which is why this is a
    statement and not a refusal -- but nothing said so, and
    ``is_resonant_absorber`` had no caller in the package at all.

    Neutron sources only: ``f'/f''`` is the X-ray effect and it has its own
    diagnostic, so this is the same gate ``_dispersion_diagnostics`` uses,
    the other way round.

    Everything reported comes from the shipped table, so a reader can check it
    against ``src/rietx/data/b_Sears.dat`` without leaving the repository.
    The message also says where each species' lowest resonance sits, as an
    energy and as the neutron wavelength it corresponds to
    (``neutron.resonance_wavelengths``, ENDF/B-VIII.0), so the reader can set
    it beside the instrument's own wavelength.  Reported, never judged: how
    near is near needs the resonance's width, which is not carried.
    """
    from .crystallography.neutron import (  # noqa: PLC0415
        SIGMA_ABS_REFERENCE_WAVELENGTH,
        is_resonant_absorber,
        normalize_species,
        properties,
        resonance_wavelengths,
    )

    if instrument.source.kind == "xray_cw":
        return []
    flagged: dict[str, float] = {}
    where: list[str] = []
    symbols: dict[str, str] = {}
    for i, phase in enumerate(structure.phases):
        for j, atom in enumerate(phase.atoms):
            if not is_resonant_absorber(atom.species):
                continue
            sym = normalize_species(atom.species)
            where.append(f"phases.{i}.atoms.{j}")
            symbols[where[-1]] = sym
            if sym in flagged:
                continue
            try:
                flagged[sym] = float(properties(sym)["xs_abs_barn"])
            except KeyError:
                flagged[sym] = float("nan")
    if not flagged:
        return []
    named = ", ".join(f"{s} {v:.0f} barn" for s, v in
                      sorted(flagged.items(), key=lambda kv: -kv[1]))
    sits = "; ".join(f"{n} {e:.4g} eV = {lam:.3g} A"
                     for s in sorted(flagged, key=lambda k: -flagged[k])
                     for n, (e, lam) in resonance_wavelengths(s).items())
    # A bank has no single wavelength to set beside the resonance.
    bank = instrument.source.kind == "neutron_tof"
    out = [Diagnostic(
        level="info", code="NEUTRON_RESONANT_ABSORBER",
        where=sorted(where),
        message=(f"This structure contains a resonant absorber ({named}). The "
                 f"lowest resonance is at {sits}, and "
                 + ("a time-of-flight bank covers a range of wavelengths."
                    if bank else "this source's wavelength is "
                    f"{instrument.source.primary_wavelength:.4g} A.")),
        suggestion="The fit uses the thermal scattering length. Near the "
                   "resonance that value is wrong, and an occupancy or a "
                   "displacement parameter on that site is wrong with it. A "
                   "wavelength-resolved fit (a range of wavelengths, or TOF) "
                   "may not use one thermal value at all.",
    )]
    # The second consequence, and a second code (WP-2005): how much of the beam
    # the specimen eats is a different question from whether b is complex.
    # Silent once the caller has declared the specimen's absorption, and on a
    # time-of-flight bank, which refuses µR and so cannot follow the advice.
    geometry = instrument.geometry
    declared = getattr(geometry, "mu_r", None) or getattr(geometry, "mu_t", None)
    strong = {} if declared or bank else {s: v for s, v in flagged.items()
                                  if v >= RESONANT_ABSORBER_SEVERE_BARN}
    if strong:
        named = ", ".join(f"{s} {v:.0f} barn" for s, v in
                          sorted(strong.items(), key=lambda kv: -kv[1]))
        out.append(Diagnostic(
            level="warning", code="NEUTRON_STRONG_ABSORBER",
            where=sorted(p for p in where if symbols[p] in strong),
            message=(f"This structure contains a strong neutron absorber "
                     f"({named} at {SIGMA_ABS_REFERENCE_WAVELENGTH} A)."),
            suggestion="Declare the specimen's absorption (Geometry.mu_r or "
                       "mu_t) before you quote a scale or a displacement "
                       "parameter: an absorption left out is read as both.",
        ))
    return out


#: Fires when a substitution's |electron-count error| is at least this
#: fraction of the ion's true count.  0.0 fires on **any** substitution — the
#: choice issue #202 leaves to the maintainer, argued for on the grounds that
#: a substitution the code chose silently is exactly what should be visible,
#: with the user left to judge materiality.  A one-line change to a nonzero
#: fraction restricts the diagnostic to substitutions past that size instead.
SPECIES_FALLBACK_MIN_DELTA_FRAC = 0.0


def _species_fallback_diagnostics(structure: Structure,
                                  instrument: Instrument) -> list[Diagnostic]:
    """Flag an ion ``normalize_species`` could not find, one row per label
    (issue #202).

    ``crystallography.scattering.normalize_species`` falls back to the neutral
    atom when an ion is absent from its table — deliberate
    (refusing would break files that currently refine, and 100 of issue
    #202's 111 chemically-real oxidation states resolve correctly, Y3+ since
    WP-1527) but previously silent:
    nothing recorded that the model's scattering power was not what the
    species label claimed. A wrong electron count biases site occupancies,
    ADPs and QPA fractions without moving Rwp much, because the model simply
    rescales — the same shape as a phase compile silently accepting an
    ambiguous choice, which is why this is computed alongside
    ``_dispersion_diagnostics`` rather than left to whatever first calls
    ``f0`` downstream.

    Neutron phases resolve species through ``crystallography.neutron``
    instead — a different table with a different (isotope-aware) fallback —
    so this is silent there, the same gate ``_dispersion_diagnostics`` uses
    for the reciprocal reason (an X-ray core-level effect neutron has none of).
    """
    from .crystallography.scattering import detect_fallback, written_species

    if instrument.source.kind in NEUTRON_SOURCE_KINDS:
        return []
    # {raw species label -> (SpeciesFallback, [atom paths])}; grouped by the
    # label as written so two different ions of the same element (Fe2+ *and*
    # Fe3+, say) are not merged into one row if only one of them falls back.
    found: dict[str, tuple] = {}
    for ip, phase in enumerate(structure.phases):
        for j, atom in enumerate(phase.atoms):
            fb = detect_fallback(atom.species)
            if fb is None:
                continue
            path = f"phases.{ip}.atoms.{j}.species"
            if fb.species in found:
                found[fb.species][1].append(path)
            else:
                found[fb.species] = (fb, [path])
    out = []
    for fb, where in found.values():
        delta = fb.delta_frac
        # `delta` is None only when the ion's own electron count is zero
        # (formal charge == Z, e.g. H1+/He2+) -- the fractional error is
        # undefined, not below any threshold, so it always fires rather than
        # being compared against SPECIES_FALLBACK_MIN_DELTA_FRAC.
        if delta is not None and abs(delta) < SPECIES_FALLBACK_MIN_DELTA_FRAC:
            continue
        frac_text = ("undefined because the ion's own electron count is zero"
                     if delta is None else f"{delta:+.1%}")
        # an isotope keeps its mass number, the neutron half of the label
        neutral = written_species(fb.species)[0]
        mass = neutral[:len(neutral) - len(fb.element)]
        out.append(Diagnostic(
            level="warning", code="SPECIES_FALLBACK_NEUTRAL", where=where,
            value=delta,
            message=(f"{fb.species!r} is absent from the Waasmaier-Kirfel "
                     f"table and was scattered as neutral {fb.element}, with "
                     f"{fb.returned_electrons:.4g} electrons against the "
                     f"ion's {fb.true_electrons:.0f} ({frac_text}). The two "
                     "differ most at low angle."),
            suggestion=(
                (f"The table has no ion of {fb.element} between the neutral "
                 "atom and this one. " if fb.ion_between is None else
                 f"Write {mass}{fb.ion_between} for this species to come closer: "
                 "it is the table's nearest ion between the neutral atom and "
                 "this one. ")
                + f"Write {neutral} to accept the neutral atom, which ends "
                "this warning."),
        ))
    return out


def _harmonic_diagnostics(model: CompiledModel, values: dict[str, float],
                          free_paths: set[str],
                          stderr: dict[str, float]) -> list[Diagnostic]:
    """``HARMONIC_HELD``: a declared λ/n line whose weight was never refined.

    The value is then the caller's assumption dressed as a result, and is
    reported so it cannot be quoted.  A *refined* weight is a parameter like
    any other: its value and esd are in :attr:`RefinementResult.parameters`
    (the fraction of the fundamental, since line 0's weight is locked at 1),
    and a weight on its bound is ``BOUND_HIT``'s.  The fraction once also came
    back as ``HARMONIC_FRACTION``/``HARMONIC_ABSENT``, at warning past 15 % and
    as "absent" under 0.1 %; both thresholds were rietx's own and decided
    whether a code fired, so the codes went and the number stayed in the
    parameter (WP-2005, settled 2026-11-22 under the rulings of 2026-11-03 and
    2026-11-16, "a field, and the caller decides").

    This is the *post-fit* counterpart of the **pre-fit, model-free**
    contamination flags in :mod:`rietx.background.diagnostics`
    (``ContaminationFlag``, ``kind="kbeta"``/``"tungsten_la"``): those look for
    a weak peak at a known ghost wavelength in the raw pattern, and the refined
    weight sees a contamination whose peaks overlap the fundamental's too
    closely for a peak search to separate.
    """
    out: list[Diagnostic] = []
    for il, order in sorted(model.harmonic_orders.items()):
        path = f"instrument.source.lines.{il}.weight"
        if path in free_paths:
            continue
        frac = float(values.get(path, 0.0))
        # ``line_lambdas`` and not ``line_wavelengths``: the latter is the
        # compile-time tuple, and a derived harmonic's entry in it goes stale
        # as soon as the fundamental refines.
        lam = model.line_lambdas(values)[il]
        esd = stderr.get(path)
        esd_txt = f" ± {100.0 * esd:.2f}" if esd is not None else ""
        head = (f"The lambda/{order} line ({lam:.5f} A) carries "
                f"{100.0 * frac:.2f}{esd_txt} % of the fundamental")
        out.append(Diagnostic(
            level="info", code="HARMONIC_HELD", where=[path],
            message=(f"{head}, but the weight was never refined, so this "
                     f"is the declared value.")))
    return out


def _wavelength_calibration_diagnostics(
        declared: list[float], table, values: dict[str, float],
        esd: dict[str, float], *, pinned_by: str,
        h: int | None = None) -> list[Diagnostic]:
    """``WAVELENGTH_CALIBRATION`` — how far a refined λ moved, in ppm.

    A refined wavelength is a **measurement of the monochromator's calibration
    error**, and ppm is the unit it is quoted in: 100-200 ppm is a real
    take-off-angle or lattice-constant error on a CW instrument, and it is the
    same size as the cell discrepancies that motivate freeing it at all.  The
    package's rule is that a new correction ships with a record field or a
    diagnostic saying what it changed and never with an Rwp comparison as its
    evidence (root ``CLAUDE.md``); this is that statement for this one, and it
    is deliberately the *only* number the feature is defended with.

    Reported at ``info`` with no threshold, because there is no published band
    to quote and a tuned one would pretend to a judgement the diagnostic cannot
    make — whether a 300 ppm move is a calibration error or a wrong wavelength
    depends on the beamline, not on the fit.  What it does carry is Δλ/σ, so a
    reader can see whether the move is resolved at all: a freed λ that comes
    back inside its own esd measured nothing, which is a different (and
    commoner) outcome from one that measured a calibration error.

    Two callers, one function.  ``h`` selects the pattern framing —
    ``None`` for a single-pattern fit (``refine.py``), an index for a joint
    one (``joint.py``), which is the whole difference in the message's *head*
    and its ``where`` addressing.  The message's *last clause* is passed in as
    ``pinned_by`` because the two are false of each other: a single pattern
    measures λ against the **held cell**, a joint fit against the cell pinned by
    the pattern whose λ is held.  ``declared`` is λ per line as taken off the
    instrument the ``Refinement`` was **constructed** with (or last edited to) —
    the refined values have been written back by the time a result is built, so
    there is nothing left to compare to otherwise — and is indexed by line,
    matching the ``.lines.<il>.`` path segment.  Because the reference is fixed
    at construction, a :meth:`~Refinement.checkout` to an earlier node does
    **not** reset it, and a :meth:`~Refinement.branch` **inherits** the root's
    reference rather than re-declaring its own (both are history navigation over
    one physical instrument, and a rival strategy the diagnostic exists to
    compare must quote the same reference): the ppm is a fact about the built
    instrument, not about whatever node the working state currently stands on,
    so a second λ-freeing call — on this Refinement or on a branch of it —
    reports the cumulative move from the declared value, never a delta from the
    previous call.  Only an :meth:`~Refinement.edit` that replaces the
    instrument re-declares.
    """
    out: list[Diagnostic] = []
    for e in table.entries:
        if not (_is_wavelength(e.path) and e.vary):
            continue
        il = int(e.path.split(".")[3])
        lam0 = declared[il]
        lam = values[e.path]
        ppm = 1e6 * (lam - lam0) / lam0
        sigma = esd.get(e.path)
        resolved = ("" if sigma in (None, 0.0)
                    else f", {abs(lam - lam0) / sigma:.1f}× its own esd "
                         f"({sigma:.2e} A)")
        head = f"line {il}" if h is None else f"pattern {h} line {il}"
        where = [e.path] if h is None else [f"pattern.{h}.{e.path}"]
        out.append(Diagnostic(
            level="info", code="WAVELENGTH_CALIBRATION",
            message=(f"{head[:1].upper()}{head[1:]}: wavelength refined from "
                     f"the declared {lam0:.6f} A to {lam:.6f} A, {ppm:+.1f} "
                     f"ppm{resolved}. The shift is {pinned_by}."),
            where=where, value=float(ppm),
            suggestion=("Compare it with the instrument's own calibration "
                        "history before you quote the cell.")))
    return out


#: the ``WAVELENGTH_CALIBRATION`` clause naming what pins the scale the refined
#: λ is measured against — the held cell for a single pattern, the cell a
#: held wavelength pins for a joint fit (the two are false of each other, so
#: each caller states its own; see :func:`_wavelength_calibration_diagnostics`).
_WAVELENGTH_PINNED_BY_HELD_CELL = "taken against the held cell"
_WAVELENGTH_PINNED_BY_HELD_PATTERN = (
    "taken against the cell pinned by the pattern whose wavelength is held")


def _declared_wavelengths(instrument: Instrument) -> list[float]:
    """λ per emission line as it stands, in line order.

    Snapshotted **at construction** (``Refinement.__init__``, and again on an
    instrument :meth:`~Refinement.edit`) into ``self._declared_wavelengths``,
    then handed to :func:`_build_result` unchanged by every verb — a stage
    writes the refined value back onto the instrument, so by the time the result
    is built there is nothing left to compare a refined λ to, and snapshotting
    per call would make a second λ-freeing call report against the first call's
    answer rather than against the declared value.  A :meth:`~Refinement.branch`
    inherits the reference rather than re-snapshotting it, because it is built
    from an instrument already carrying a refined λ.  The joint path
    (``joint.py``) snapshots the same list at construction for the same reason.

    **Empty on a white beam**, which is the true answer rather than a skipped
    one: a ``neutron_tof`` bank declares no wavelength at all — λ is a property
    of the channel there — so there is no declared value for a refined one to
    be measured against, and ``WAVELENGTH_CALIBRATION`` has nothing to say.
    The flight-time quantity that plays λ's part is the bank calibration, and
    what it is measured against is a certified cell, which is the standard
    refinement rather than a diagnostic.
    """
    return [p.value
            for p in getattr(instrument.source, "wavelength_parameters", ())]


#: ``MODEL_FAR_FROM_DATA``'s test is Hamilton's (1965) R-factor ratio test of the
#: fit against a **background-only** fit of the same data, at this level
#: (Hamilton 1965, Acta Cryst. 18, 502).  It replaced the bar ``Rwp > 0.8``
#: (WP-2017 group K, ruled by Yue 2026-11-17).  Between 0.001 and 0.05 at most
#: 2 of the 260 probe rows change verdict, so the level is not tuned.
MODEL_FAR_FROM_DATA_ALPHA = 0.05


def _background_only_chi2(model: CompiledModel, values: dict | None,
                          y_bkg, free_bounds=None) -> tuple[float, int]:
    """χ² (Σ((y_obs − fit)/σ)², unreduced) of the best fit of the data by the
    **background alone** — the declared linear background refitted from
    scratch, the P-spline penalty rows, the fixed part and the declared humps
    and sharp peaks kept at the fit's values — and
    the number of coefficients that fit spent.  Linear least squares: the
    background is linear in its coefficients (``CompiledModel.bkg_design``).

    With ``values`` and ``free_bounds`` (each free path's lower and upper
    limit), a coefficient the fit held stays at its value here too, and a free
    one stays inside its limits.  Refitting either past what the fit was
    allowed would give the background-only model a freedom the fit did not
    have, so the two would not be nested and a correct phase over a background
    held or bounded a few per cent off would read as a collapse."""
    import numpy as np

    y_obs = np.asarray(model.y_obs, dtype=np.float64)
    sig = np.asarray(model.sigma, dtype=np.float64)
    design = np.asarray(model.bkg_design, dtype=np.float64)
    n_bkg = design.shape[0]
    extra = np.zeros_like(y_obs)
    if values is not None and n_bkg:
        coeffs = np.array([float(values[p]) for p in model.bkg_paths])
        extra = np.asarray(y_bkg, dtype=np.float64) - coeffs @ design
    elif model.fixed_background is not None:
        extra = np.asarray(model.fixed_background, dtype=np.float64)
    if values is not None and getattr(model, "peak_components", ()):
        # ``y_bkg`` carries the humps but not the declared sharp peaks, and a
        # peak that is not a phase's must not stand in for the phases
        extra = extra + np.asarray(model.extra_peak_curve(values), dtype=np.float64)
    pen = (None if model.bkg_penalty is None
           else np.asarray(model.bkg_penalty, dtype=np.float64))
    pen_target = None if pen is None else np.zeros(pen.shape[0])
    lo = hi = None
    if values is not None and free_bounds is not None and n_bkg:
        limits = [free_bounds.get(p, (0.0, 0.0)) for p in model.bkg_paths]
        lo, hi = np.array(limits, dtype=np.float64).T
        free = lo < hi
        if not free.all():
            extra = extra + coeffs[~free] @ design[~free]
            design = design[free]
            if pen is not None:
                pen_target = -(pen[:, ~free] @ coeffs[~free])
                pen = pen[:, free]
            lo, hi = lo[free], hi[free]
            n_bkg = design.shape[0]
    target = (y_obs - extra) / sig
    if n_bkg == 0:
        return float(target @ target), 0
    a = design.T / sig[:, None]
    rows, rhs = a, target
    if pen is not None:
        rows, rhs = np.vstack([a, pen]), np.concatenate([target, pen_target])
    sol = lapack.lstsq(rows, rhs, rcond=None)[0]
    if lo is not None and (np.any(sol < lo) or np.any(sol > hi)):
        from scipy.optimize import lsq_linear

        sol = lsq_linear(rows, rhs, bounds=(lo, hi), method="bvls").x
    r = target - a @ sol
    return float(r @ r), n_bkg


def _far_from_data_diagnostics(model: CompiledModel, y_calc, y_bkg,
                               stats, values: dict | None = None,
                               free_bounds=None) -> list[Diagnostic]:
    """``MODEL_FAR_FROM_DATA``: the answer is not a refinement of this model.

    The defect this exists for is a *silent* one — the refinement does not
    error at Rwp = 7225 %, it returns ``status="converged"`` with the profile
    terms pinned to bounds, and a batch caller reads the status and believes
    it (WP-1028 §(c)), and at that Rwp nobody builds a report.

    **The test** (WP-2017 group K, Yue 2026-11-17): the error fires when the
    model's χ² is no better than a background-only fit's, by Hamilton's (1965,
    Acta Cryst. 18, 502) R-factor ratio test at α =
    :data:`MODEL_FAR_FROM_DATA_ALPHA`, via
    :func:`rietx.report.layer2.hamilton_justified`.  The restricted model is
    the declared background refitted alone, a coefficient the fit held staying
    held and a bounded one inside its limits, so that the two are nested; the added parameters are the free ones
    beyond it. Where the test has no degrees of freedom left (as many
    parameters as channels), the two χ² are compared directly. The old bar
    ``Rwp > 0.8`` is gone, not kept beside it: it missed a full collapse on
    unthinned FAP (scale to zero at Rwp 0.693, reported usable) and flagged 15
    of 96 correct fits at 0.05-0.2 counts a channel, where this test flags
    none; between α = 0.001 and 0.05 at most 2 of 260 probe rows change
    verdict.

    **An exception to DESIGN Rule 4** ("An Rwp comparison is never its
    evidence"), ruled by Yue on 2026-11-17 and recorded here, where it acts,
    not in the rule: the comparison is a *significance test against the nested
    background-only model*, never a ranking of alternatives by Rwp.  Toby
    (2006, *Powder Diffraction* 21, 67) notes that a background-only fit "can
    give relatively small χ² or Rwp values", which is why Rwp alone cannot
    say.

    **Three known limits.**  A *partial capture* — the scale at 0.2-25 % of the
    true value, or one phase of several lost — can read usable under this test,
    because its model does carry Bragg intensity.  In group K's batch 112 of
    281 displaced fits that missed the answer are silent, 102 of them above
    Rwp 0.8, so a series can accept such a frame and seed the next from it.
    Its Rwp is printed for the reader.  A *wrong phase* can read usable too: the
    test counts channels as independent, a misfit is not, and a few overlaps
    make a small gain significant.  Of 30 wrong single-phase fits to laboratory
    patterns 12 are silent, 7 of them at Rwp 0.809-0.822.  And group K's batch
    is Rietveld: a correct but weak phase can be flagged in Pawley, which spends
    one parameter per reflection, and in Le Bail, whose partition can end above
    the background-only χ² (``docs/wp/2017-batch/group_k_followups.py``).

    The **cause is measured, not asserted**: the diagnostic reports what share
    of the observed above-background intensity the model actually put
    somewhere, because the signature of the frozen-window failure is that the
    calculated pattern is nearly all background — every reflection is being
    evaluated outside the window it was compiled with, so it contributes
    nothing anywhere.  A model that is merely *wrong* still has peaks.
    """
    import numpy as np

    from rietx.report.layer2 import _hamilton_f, hamilton_justified

    sig = np.asarray(model.sigma, dtype=np.float64)
    resid = (np.asarray(model.y_obs, dtype=np.float64)
             - np.asarray(y_calc, dtype=np.float64)) / sig
    chi2_full = float(resid @ resid)
    if chi2_full <= 0.0:       # an exact fit is the opposite of a collapse
        return []
    chi2_bkg, n_bkg = _background_only_chi2(model, values, y_bkg, free_bounds)
    n = int(len(resid))
    n_free = int(stats.n_free_parameters)
    if free_bounds is not None:
        n_bkg_free = sum(1 for p in model.bkg_paths if p in free_bounds)
    else:
        n_bkg_free = n_bkg
    n_added = max(n_free - n_bkg_free, 1)
    if hamilton_justified(chi2_bkg, chi2_full, n, n_bkg, n_added,
                          alpha=MODEL_FAR_FROM_DATA_ALPHA):
        return []
    if (_hamilton_f(chi2_bkg, chi2_full, n, n_bkg, n_added) is None
            and chi2_full < chi2_bkg):     # no dof left: untested, not a collapse
        return []
    bragg_calc = float(np.sum(np.asarray(y_calc) - np.asarray(y_bkg)))
    obs_excess = float(np.sum(np.asarray(model.y_obs) - np.asarray(y_bkg)))
    share = ""
    if obs_excess > 0.0:
        share = (f" The model accounts for {bragg_calc / obs_excess:.1%} of "
                 f"the observed above-background intensity.")
    suggestion = ("Do not read the status, the parameter values or their "
                  "esds. Check the cell, the wavelength, the zero shift and "
                  "the 2θ range, then re-index if the cell is in doubt.")
    # a right cell can draw this error on a weak pattern (group K's follow-up),
    # by a different route in each structure-free mode
    modes = {cp.mode for cp in getattr(model, "phases", ())}
    if "pawley" in modes:
        suggestion += (" Or the Bragg signal is too weak to support one free "
                       "intensity per reflection.")
    if "lebail" in modes:
        suggestion += (" Or the Bragg signal is too weak for the Le Bail "
                       "partition, which can then end worse than the "
                       "background alone.")
    return [Diagnostic(
        level="error", code="MODEL_FAR_FROM_DATA",
        message=(f"Rwp = {stats.rwp:.1%}; the fit is no better than the "
                 f"background alone (Hamilton, α = "
                 f"{MODEL_FAR_FROM_DATA_ALPHA:g}).{share}"),
        where=[],
        suggestion=suggestion,
    )]



def _extra_peak_diagnostics(model: CompiledModel, values: dict,
                            ticks: dict, table, *,
                            floors: Collection[str]) -> list[Diagnostic]:
    """The two things a declared sharp peak is owed (WP-1103).

    Both **report and gate nothing.**  Declaring a peak the phases cannot
    account for is a legitimate act — it is the whole point of the member, and
    the alternative a caller would otherwise reach for (``excluded_regions``)
    masks the sample peak underneath along with the intruder.  What the package
    owes in return is honest evidence about what the declared peak then did.

    ``EXTRA_PEAK_ON_REFLECTION`` — the component sits within Layer 0's match
    tolerance of a position the model *already* predicts.  That is the
    impurity-shortcut use, and it is a scale/intensity degeneracy by
    construction: two terms describing one peak, with nothing in Rwp to say
    which owns the counts.  It may be exactly right (a holder line genuinely
    overlapping a reflection is the design case), which is why it is an
    ``info`` record about interpretation and not a refusal: a refiner modelling
    a shoulder or a stacking-fault peak at a Bragg position quotes the fit
    anyway (WP-2005, settled 2026-11-22).

    ``EXTRA_PEAK_NO_INTENSITY`` — the area refined onto its zero bound.  A peak
    reaches the pattern only through ``area x profile``, so at zero area
    nothing constrains its centre either: it is the zero-scale phase of WP-1110
    item 13, one rank down, and the position it reports is a walk rather than a
    measurement.  Said in the vocabulary the peak list already chose for this
    fact (``no_intensity`` in ``PEAK_UNUSABLE_FLAGS``) rather than in a second
    one.

    "On its zero bound" is the package's one bound test, read rather than
    restated (WP-2141).  ``floors`` holds the paths whose ``FLOOR_HIT`` fired
    in the answer-producing stage, closed over ties by
    :func:`~rietx.model.microstructure.floored_paths`.  That finding comes
    from ``staged.bound_findings``, which reads the driver's exact active set
    or a conjunction of distance and residual angle (WP-1434, WP-1929).  The
    default LM driver lands a floored area on 0.0.  ``solver="trf"`` keeps its
    iterates strictly inside the box, so a stopping point a hair above zero
    still reads as no intensity when the bound test says the floor carried
    load.  An area at or below zero reads so too, which covers a stated lower
    bound below zero.  A positive lower bound is ``BOUND_HIT``, never this
    code: an area held there still puts counts in the pattern.

    This is the honest evidence for "the peak was not needed", and it is not an
    Rwp comparison — which the package forbids as a correction's evidence for
    the reason ``docs/milestones/v0.5.md`` records.
    """
    from .report.layer0 import LAYER0_MATCH_TOL_DEG

    out: list[Diagnostic] = []
    if not model.peak_components:
        return out

    predicted = sorted(t for name, row in ticks.items()
                       if name != EXTRA_TICK_KEY for t in row)
    predicted_arr = np.asarray(predicted, dtype=np.float64)
    # "Refined to no intensity" is a statement about what the *fit* did, so it
    # is asked only of an area the fit could move.  A declared peak's area
    # defaults to 0.0 and no preset but ``mccusker_structural`` frees it, so
    # without this every inert declaration would come back carrying a warning
    # about a refinement that never happened.  ``moving_paths`` and not
    # ``free_paths`` for the usual reason: a tie moves a path that is no column
    # of θ (root CLAUDE.md § Invariants).
    moving = set(table.moving_paths)

    for pc in model.peak_components:
        name = pc.label or f"extra_components[{pc.index}]"
        centre = float(values[pc.paths["center"]])
        area_path = pc.paths["area"]
        area = float(values[area_path])

        if area <= 0.0 and area_path not in moving:
            # Declared and inert: area 0 makes the term identically zero and
            # nothing in this fit could change that, so there is neither a
            # refinement to report on nor a degeneracy to warn about.
            continue

        # ``FLOOR_HIT`` is the bound test's verdict and never a distance of
        # this function's own (WP-2141).  The ``<= 0`` clause beside it
        # covers an area whose stated lower bound is below zero, which is off
        # at its identity without being "at" that bound.
        if area <= 0.0 or area_path in floors:
            out.append(Diagnostic(
                level="warning", code="EXTRA_PEAK_NO_INTENSITY",
                message=(
                    f"Declared peak {name!r} refined to no intensity "
                    f"(area {area:.3g} at its zero bound)."),
                where=[pc.paths["center"], area_path],
                suggestion=(
                    "Drop the component, or check that its centre bounds "
                    "bracket the feature you meant.")))
            continue

        if len(predicted_arr):
            gap = float(np.min(np.abs(predicted_arr - centre)))
            if gap <= LAYER0_MATCH_TOL_DEG:
                out.append(Diagnostic(
                    level="info", code="EXTRA_PEAK_ON_REFLECTION",
                    message=(
                        f"Declared peak {name!r} sits {gap:.3f} deg from a "
                        "position this model already predicts."),
                    where=[pc.paths["center"], pc.paths["area"]],
                    suggestion=(
                        "If the component stands in for a misfitting "
                        "reflection, fix the phase's scale, profile and "
                        "preferred orientation instead.")))
    return out


#: Reader codes the fit asks again for itself, so the reader's copy is never
#: handed on: ``PATTERN_DEAD_CHANNELS`` is judged on the fitted channels by
#: :func:`_data_support_diagnostics`, and a dead cell the caller has since
#: excluded must not come back with the advice to exclude it.
_FIT_OWNED_READER_CODES = frozenset({"PATTERN_DEAD_CHANNELS"})

#: Reader codes for a lossless repair, kept on ``PatternData.diagnostics`` and
#: never handed on: a scan stored backwards and a repeated point of equal y
#: are the same measurement once repaired, so the fit's answer is the same
#: either way and the note gives a reader of the fit nothing to act on.
_LOSSLESS_READER_CODES = frozenset({"PATTERN_SCAN_REVERSED",
                                    "PATTERN_DUPLICATE_POINTS"})

#: Reader codes saying σ was withheld and the Poisson fallback used, which a
#: σ the caller assigned before fitting settles.
_WITHHELD_SIGMA_CODES = frozenset({"PATTERN_SIGMA_NONPOSITIVE",
                                   "PATTERN_WEIGHT_UNUSABLE",
                                   "PATTERN_INTENSITY_SCALED"})


def _reader_note_settled(note: Diagnostic, model: AnyCompiledModel) -> bool:
    """Whether the caller has already done what ``note`` asks, on this fit.

    The notes describe the file as read, and a caller may act on one before
    fitting.  Each test below is exact on the compiled model:

    - ``PATTERN_X_AXIS_IMPLAUSIBLE``: no fitted channel sits at or below zero
      on the fit axis (0°, or 0 µs on a bank).
    - ``PATTERN_SIGMA_CONSTANT``: σ was set to ``None``, or the caller's σ
      varies over the fitted channels.
    - ``PATTERN_SIGMA_NONPOSITIVE`` naming 2θ intervals: no fitted channel was
      left out for its σ, after ``nonpositive_sigma="poisson"``, an excluded
      region or a crop.
    - a withheld σ (any other note in :data:`_WITHHELD_SIGMA_CODES`): the
      caller assigned a σ.  One whose ``where`` names ``intensity`` also
      doubts the intensity scale, which no σ settles, so it stays.
    - ``PATTERN_SIGMA_FROM_DENSITY``: the derived σ was set to ``None``, its
      remedy for channels that hold counts.
    - ``PATTERN_WEIGHT_SCALES_AS_ESD``: σ was set to ``None`` or to one value,
      or it no longer falls as the intensity rises, which the σ read from the
      reported column does.  A trend, so the one test here that is not exact.
    - ``PATTERN_INTENSITY_BASIS_UNKNOWN``: the bank's model carries a declared
      ``intensity_basis``.  The refusal's remedy, ``model_copy``, keeps the
      reader's note on the pattern, and every bank that compiles has passed
      :func:`~rietx.schemas.pattern.require_intensity_basis`, so a fit that
      ran would otherwise report itself refused.

    Handing such a note on would repeat advice already taken, for the reason
    :data:`_FIT_OWNED_READER_CODES` gives about dead channels.
    """
    if note.code == "PATTERN_X_AXIS_IMPLAUSIBLE":
        # ``grid``, not ``tt``: a bank's model raises on an angle
        return model.n_points == 0 or float(model.grid.min()) > 0.0
    if note.code == "PATTERN_SIGMA_CONSTANT":
        return not model.sigma_measured or model.sigma_uniform is False
    if note.code == "PATTERN_SIGMA_NONPOSITIVE" and note.where != ["sigma"]:
        return (model.sigma_rule is not None
                and model.sigma_rule.n_nonpositive_excluded == 0)
    if note.code in _WITHHELD_SIGMA_CODES and "intensity" not in note.where:
        return bool(model.sigma_measured)
    if note.code == "PATTERN_SIGMA_FROM_DENSITY":
        return not model.sigma_measured
    if note.code == "PATTERN_WEIGHT_SCALES_AS_ESD":
        from .io.formats.pdcif import weight_slope

        if not model.sigma_measured or model.sigma_uniform:
            return True
        slope = weight_slope(model.y_obs, 1.0 / model.sigma ** 2)
        return slope is not None and slope <= 0.0
    if note.code == "PATTERN_INTENSITY_BASIS_UNKNOWN":
        return getattr(model, "intensity_basis", None) is not None
    return False


def _reader_diagnostics(model: AnyCompiledModel,
                        raised: list[Diagnostic]) -> list[Diagnostic]:
    """What the reader repaired or noticed in this pattern (WP-2304).

    ``read_pattern`` keeps its notes on ``PatternData.diagnostics`` whether or
    not a caller passed a list, and ``compile_model`` (``compile_tof_model``
    on a bank) carries them here, so a
    rescaled intensity or a withheld σ reaches every fit on the file.  A note
    whose code the fit has already raised, or asks for itself
    (:data:`_FIT_OWNED_READER_CODES`), is left out, as is a lossless repair
    (:data:`_LOSSLESS_READER_CODES`); an exact repeat is too, and so is one
    whose advice the caller has already taken (:func:`_reader_note_settled`).
    """
    have = ({d.code for d in raised} | _FIT_OWNED_READER_CODES
            | _LOSSLESS_READER_CODES)
    out: list[Diagnostic] = []
    for note in model.reader_notes:
        if (note.code in have or note in out
                or _reader_note_settled(note, model)):
            continue
        out.append(note)
    return out


def _data_support_diagnostics(support, model: CompiledModel) -> list[Diagnostic]:
    """``DATA_SUPPORT_LOW``, ``DATA_SUPPORT_BELOW_PREFERRED`` and
    ``PATTERN_UNDERSAMPLED`` (WP-1071).

    The two halves of "does the data support this refinement", from
    McCusker et al. (1999) §9 and §2.  Both **report and gate nothing**: the
    numbers are on :class:`~rietx.schemas.results.DataSupport` either way and
    a fit is never refused for either.

    They differ in what a reader can do about them, which is why they are two
    codes rather than one.  A low ratio is a statement about *this* refinement
    — hold parameters, add restraints, or extend the range, and it improves.
    Undersampling is a statement about the *measurement*, and the only remedy
    is a finer scan: no choice made afterwards recovers an intensity that was
    never collected. Hence the levels — the ratio is graded against the
    paper's own two-part band ("at least three and preferably five") while the
    sampling flag is one-sided, because more than ten steps per FWHM costs
    beam time and nothing else.
    """
    out: list[Diagnostic] = []
    ratio = None if support is None else (
        support.effective_observations_per_parameter)
    if ratio is not None and ratio < OBS_PER_PARAMETER_PREFERRED:
        message = (
            f"{ratio:.1f} effective observations per structural parameter "
            f"({support.n_effective_observations:.1f} from "
            f"{support.n_unique_reflections} measured reflections, against "
            f"{support.n_structural_parameters} free). The guideline is at "
            f"least {OBS_PER_PARAMETER_MIN:g}, preferably "
            f"{OBS_PER_PARAMETER_PREFERRED:g}.")
        if ratio < OBS_PER_PARAMETER_MIN:
            out.append(Diagnostic(
                level="warning", code="DATA_SUPPORT_LOW", message=message,
                suggestion=(
                    "Hold the least determined parameters (start from the "
                    "report's identifiability section) or extend the 2θ range. "
                    "Restraints support the fit too, and this count of "
                    "reflections does not see them."),
            ))
        else:
            # meets the paper's minimum, so it asks the reader for nothing
            out.append(Diagnostic(
                level="info", code="DATA_SUPPORT_BELOW_PREFERRED",
                message=message))

    steps, n_measured = sampling_steps_per_fwhm(
        model.grid, model.y_obs, model.sigma)
    if steps is not None and steps < STEPS_PER_FWHM_MIN:
        out.append(Diagnostic(
            level="warning", code="PATTERN_UNDERSAMPLED",
            message=(
                f"The median resolved peak spans {steps:.1f} steps across its "
                f"FWHM ({n_measured} peaks), below the {STEPS_PER_FWHM_MIN:g} "
                "the guidelines ask for."),
            suggestion=("Re-collect at a step near FWHM/5 if the intensities "
                        "must be quotable."),
        ))

    # Reported on the fitted channels, because that is the question: a dead
    # cell outside the fit range costs nothing and one inside it outvotes the
    # pattern.  Gated on ``sigma_measured`` rather than on ``model.sigma``,
    # which is already the Poisson fallback by the time it is an array
    # (WP-1029) — and under that fallback the test cannot separate a dead cell
    # from a channel that honestly counted zero.  CW-only: the run and window
    # lengths are degrees of 2θ, which a TOF bank's µs grid is not — abstain
    # there rather than raise, the convention of ``_low_angle_residual``.
    if not _is_tof(model) and model.sigma_measured:
        for run in dead_channels(model.tt, model.y_obs, model.sigma):
            lo, hi = _dead_interval(run)
            out.append(Diagnostic(
                level="warning", code="PATTERN_DEAD_CHANNELS",
                message=(
                    f"{run.n_channels} channel(s) at "
                    f"{lo:.3f}-{hi:.3f}° measure "
                    f"{run.level_fraction:.2%} of the local background with an "
                    f"esd that fell with them, so each carries about "
                    f"{run.weight_ratio:,.0f}× the weight of a live channel "
                    "there."),
                where=[f"{lo:.3f}-{hi:.3f}"],
                suggestion=(
                    f"Exclude the interval ({lo:.3f}, {hi:.3f}) and refit."),
            ))
    return out


def _first_reflection_fwhm(model: CompiledModel, values: dict[str, float],
                           ticks: dict[str, list[float]],
                           support: dict[str, list[float]] | None = None
                           ) -> tuple[float, float] | None:
    """``(2θ, FWHM)`` of the lowest-angle reflection the data can see, over
    every phase, emission line and declared peak, or ``None`` when there is
    none (an empty structure list, or no tick carrying intensity).

    **Which ticks count** (WP-1458): the images of a reflection whose window
    norm ‖y/σ‖₂, on any emission line, reaches
    :data:`~rietx.model.forward.PHASE_SUPPORT_SIGMA` — read off ``support``,
    which :func:`_build_result` builds from
    :meth:`CompiledModel.reflection_support` and
    :meth:`CompiledModel.extra_peak_support` and pairs with ``ticks`` by
    index.  That is :data:`~rietx.indexing.workflow.ABSENT_SIGMA`'s test on a
    line, and :meth:`CompiledModel.phase_support`'s one rank down (WP-1523).
    Per reflection rather than per phase, because a *supported* row can still
    carry empty ticks below its first real line (a declared peak at zero
    area, a superstructure reflection whose |F| is zero), and because a
    phase's summed curve can clear the threshold where none of its
    reflections does (issue #436's large-cell dummy, measured under the
    pre-WP-1523 strongest-point test: 1.23σ summed, no reflection above
    0.62σ).  A tick with nothing behind it reaches nothing; before this rule
    one below the data moved the boundary there and emptied the region.

    **Per reflection, not per image**: the unit is the hkl, as ``tick_hkl``
    has it, so a Kα2 or λ/2 image of a reflection the data sees keeps its
    place however weak the image is on its own.  Judged image by image under
    the strongest-point test, the λ/2 (111) of the published BT-1 Cu(311)
    Nd₂Ru₂O₇ fit (0.095σ, beside its primary's 2.86σ) was dropped, the region
    grew from 36 to 185 channels, and its χ² ratio fell from 5.92 to 2.66.

    ``support=None`` makes no claim and counts every tick by position alone.

    The FWHM is the **instrumental** resolution function alone (Caglioti
    U/V/W + the Lorentzian X/Y, no per-phase size/strain broadening): this
    is a boundary heuristic for where the *background* stops being trusted,
    not a per-reflection width report, and the two sample terms both vanish
    or are smallest at the lowest angle in the pattern anyway (strain ∝ tanθ,
    size ∝ 1/cosθ). ``ticks`` is the positions dict :func:`_build_result`
    already built (zero-shift included), reused rather than re-derived so the
    two cannot disagree about where the first reflection sits.
    """
    if support is None:
        all_ticks = [t for row in ticks.values() for t in row]
    else:
        all_ticks = [t for name, row in ticks.items()
                     for t, s in zip(row, support[name], strict=True)
                     if s >= PHASE_SUPPORT_SIGMA]
    if not all_ticks:
        return None
    first_tick = min(all_ticks)
    theta = np.array([first_tick / 2.0])
    gam_g = gaussian_fwhm(theta, values["instrument.profile.u"],
                          values["instrument.profile.v"],
                          values["instrument.profile.w"])
    gam_l = lorentzian_fwhm(theta, values["instrument.profile.x"],
                            values["instrument.profile.y"])
    w1, w2 = model._peak_widths(gam_g, gam_l)
    fwhm = float(np.asarray(model.peak_fwhm(w1, w2))[0])
    return first_tick, fwhm


#: How far below the first reflection :func:`_low_angle_residual`'s region ends,
#: in that reflection's FWHM.  Two keep the peak's own flank out: a Lorentzian
#: has 1/17 of its height left there.
LOW_ANGLE_EDGE_FWHM = 2.0


def _low_angle_residual(model: CompiledModel, values: dict[str, float],
                        y_calc, stats, ticks: dict[str, list[float]],
                        support: dict[str, list[float]] | None = None
                        ) -> LowAngleResidual | None:
    """The fit's residual over the channels below its first reflection.

    Written as :attr:`RefinementResult.low_angle_residual`, and per pattern of
    a joint fit as :attr:`PatternResult.low_angle_residual`.
    ``LOW_ANGLE_UNMODELLED`` compared this ratio with 3 until WP-2005 removed
    that code; a withheld verdict leaves its statistic (DESIGN-RULES Rule 1).
    Nothing here compares it with a bar.

    ``PatternDiagnostics.air_scatter_gain`` (``background/diagnostics.py``) is
    a nested cubic-vs-cubic+1/x test on the background *envelope* over the
    **whole** fitted range, so a tail a few tens of channels wide out of
    several hundred barely moves it (measured on Ba₂FeSbSe₅ 1.5 K: 0.019; 19
    tail channels out of 779 carry 0.3 % of the whole-range RSS the nested fit
    compares).  This reads the fit's own residual, and only over the channels
    no reflection — of any phase, any emission line, any declared peak — can
    reach: below ``first_tick − 2·FWHM``, so a peak's own low-angle flank is
    never counted.  ``first_tick`` is the lowest tick carrying calculated
    intensity the data can see (``support``; :func:`_first_reflection_fwhm`
    states the rule).

    The region's own mean is not d.o.f.-corrected — it has no free parameters
    of its own to subtract — while ``stats.chi2`` is divided by ``n − n_free``
    over the whole pattern, so the ratio reads slightly low.

    ``None`` where the question has no answer: no channel lies below, no
    reflection carries intensity, a time-of-flight bank (the boundary is read
    off the Caglioti profile, which a bank does not carry), or a fit with no
    residual.
    """
    if _is_tof(model):
        return None
    first = _first_reflection_fwhm(model, values, ticks, support)
    if first is None:
        return None
    first_tick, fwhm = first
    below = first_tick - LOW_ANGLE_EDGE_FWHM * fwhm
    mask = model.tt < below
    n = int(mask.sum())
    if n == 0 or not stats.chi2 > 0.0:
        return None
    weighted = (model.y_obs[mask] - np.asarray(y_calc)[mask]) / model.sigma[mask]
    return LowAngleResidual(
        first_reflection=first_tick, below=below, n_channels=n,
        chi2_ratio=float(np.mean(weighted ** 2)) / float(stats.chi2))


def _air_scatter_chi2_share(model: CompiledModel, values: dict[str, float],
                            y_calc, stats) -> float | None:
    """The fraction of χ² a 1/(2θ) column would remove, for a P-spline with none (#636).

    Written as :attr:`RefinementResult.air_scatter_chi2_share`, and per
    pattern of a joint fit as :attr:`PatternResult.air_scatter_chi2_share`.
    ``AIR_SCATTER_UNDECLARED`` read a number like it until WP-2005 removed
    that code (its two thresholds were rietx's own, and it fired on 20 of 20
    clean patterns, #1215); a withheld verdict leaves its statistic
    (DESIGN-RULES Rule 1).  Nothing here compares it with a bar.

    ``auto_background`` declares the term only on
    ``PatternDiagnostics.air_scatter_gain``, a cubic-against-cubic+1/x test on
    the rolling low-quantile envelope over the whole range, and a declined
    term is absent (WP-1454).  That envelope is blind on exactly the pattern
    the term is for: on a peak-dense synchrotron capillary scan its 3°
    windows miss a rise confined to the first few degrees and read far above
    the true background where the lines crowd (#636's synthetic pattern:
    0.0035 with the rise, 0.047 without it).  :func:`_low_angle_residual` reads
    the fit's residual instead, but only below the first reflection.

    This reads the fit's whole residual, as a one-column score test.  With r
    the weighted residual, penalty rows appended, and a the weighted 1/(2θ)
    row ``compile_model`` would build, projected off the background block the
    fit already has, one Gauss-Newton step on the extended model, the Bragg
    model held, takes coefficient t = a⊥·r/(a⊥·a⊥) and leaves r − t·a⊥.  The
    share is read on the **data rows** of that step: (a⊥·r)²/(a⊥·a⊥) is the
    drop in χ² plus the spline's penalty, and over the data's χ² alone it read
    up to 1.88.  A step that lowers the penalty and not the data's χ² reads
    ``0.0``.  It is not a bound on what a fresh run of a staged plan with the
    term declared reaches.  **One-sided**: the term is bounded at
    zero, so a negative t is a direction the declared term cannot take, and
    the share is ``0.0`` there (measured, nothing to remove).  Where the
    spline can already draw 1/(2θ) (fine knots), a⊥ is small and so is the
    share.

    ``None`` where the question has no answer: a time-of-flight bank (its
    P-spline air row is refused at compile, being a statement about an
    angle), a background without penalty rows (only a P-spline carries the
    term, and a λ = 0 spline has no rows to tell it from a Chebyshev by), a
    background that already declares the term, or a fit with no residual.
    """
    if _is_tof(model) or model.bkg_penalty is None or any(
            p.endswith("background.air") for p in model.bkg_paths):
        return None
    w = 1.0 / model.sigma
    r = (model.y_obs - np.asarray(y_calc)) * w
    pen = model.penalty_residual(values)
    pen = np.zeros(0) if pen is None else np.asarray(pen, dtype=np.float64)
    total = float(r @ r)
    if not (total > 0.0 and stats.chi2 > 0.0):
        return None
    r_aug = np.concatenate([r, -pen])
    block = np.vstack([(model.bkg_design * w).T, model.bkg_penalty])
    air = np.concatenate([w / np.maximum(model.tt, 1e-3),
                          np.zeros(model.bkg_penalty.shape[0])])
    beta, *_ = lapack.lstsq(block, air, rcond=None)
    perp = air - block @ beta
    norm = float(perp @ perp)
    lean = float(perp @ r_aug)
    if not norm > 0.0:
        return None
    if not lean > 0.0:
        return 0.0
    left = r - (lean / norm) * perp[:r.size]
    return max(0.0, 1.0 - float(left @ left) / total)


#: Channels in the window the held-point check averages over, centred on the
#: channel nearest each held point of a manual background: the width a
#: person's click averages over in WP-2382's probe (21 channels at 0.01°).
BACKGROUND_POINT_WINDOW = 21

#: The held-point check's threshold, in standard errors of the window's mean
#: of (obs − calc)/σ.  At or below it the held curve sits above the data
#: there.  The maintainer ruled that the check never fire on a correct point
#: (2026-12-18), so the cut sits below every correct held point measured on
#: WP-2382's synthetic LaB₆ (``probe5.py``, 16 seeds): the lowest read −12.6,
#: with the Lorentzian width held 30 % too wide.  On broad peaks it still
#: names 5 or 6 of 12 clicked points.  *(Chosen: WP-2382, 2026-12-18 — the
#: worst correct reading less more than two standard errors, rounded to 15.)*
BACKGROUND_POINT_Z = -15.0


def _background_point_diagnostics(model, table, y_calc) -> list[Diagnostic]:
    """``BACKGROUND_POINTS_HELD`` and ``BACKGROUND_POINT_ABOVE_DATA``: the
    heights of a manual background that the fit left where the user put them.

    A placed point is an estimate, and holding it is the user's act (WP-2382,
    the maintainer's ruling of 2026-12-17).  Whether the point is background
    depends on facts outside the pattern, so the package reports and acts on
    nothing (Rule 1, the third kind).

    A height is held here when the last stage could not move it
    (``ParameterTable.moving_paths``): a hold, or a plan that never freed it.
    ``BACKGROUND_POINTS_HELD`` names every one, because the background-
    absorption screen measures only refined background terms and so left them
    out.  ``BACKGROUND_POINT_ABOVE_DATA`` reads each held point against the
    data: the mean of (obs − calc)/σ over :data:`BACKGROUND_POINT_WINDOW`
    channels centred on it, in standard errors of that mean (√n times the
    mean, the channels being independent), and names each at or below
    :data:`BACKGROUND_POINT_Z`.  It sees only the points; a curve wrong between
    them shows in the difference curve and in Rwp.
    """
    points = getattr(model, "bkg_points", None)
    if not points:
        return []
    # held means the user's hold on the height (``Entry.held``), never "not
    # free in the last stage": a lone run_stage freeing the zero shift leaves
    # every height still but holds none (code review, WP-2382)
    by_path = {e.path: e for e in table.entries}
    held = [(k, float(tt)) for k, tt in enumerate(points)
            if getattr(by_path.get(f"instrument.background.h{k}"), "held", False)]
    if not held:
        return []
    tt = np.asarray(model.tt, dtype=np.float64)
    z = (np.asarray(model.y_obs, dtype=np.float64)
         - np.asarray(y_calc, dtype=np.float64)) / np.asarray(model.sigma)
    half = BACKGROUND_POINT_WINDOW // 2
    readings = []
    for k, x in held:
        i = int(np.argmin(np.abs(tt - x)))
        w = z[max(i - half, 0):i + half + 1]
        readings.append((k, x, float(w.mean() * np.sqrt(w.size))))
    # every held point's reading rides on the info line, so one the warning
    # passes over still leaves its statistic (DESIGN-RULES Rule 1)
    out = [Diagnostic(
        level="info", code="BACKGROUND_POINTS_HELD",
        where=[f"instrument.background.h{k}" for k, _ in held],
        value=float(len(held)),
        message=(
            f"The fit held {len(held)} of the manual background's "
            f"{len(points)} heights where they were placed: "
            + ", ".join(f"{x:.2f}° 2θ reads {r:.1f}" for _, x, r in readings)
            + f" (the mean of (obs − calc)/σ over the {BACKGROUND_POINT_WINDOW} "
            "channels around the point, in standard errors). The "
            "background-absorption screen measures only refined background "
            "terms, so it left these heights out. The warning fires at "
            f"{BACKGROUND_POINT_Z:.0f} or below. A point reading several units "
            "below zero but above that is not named, and it can still raise "
            "Biso. The difference curve between peaks shows it."))]
    low = [(k, x, r) for k, x, r in readings if r <= BACKGROUND_POINT_Z]
    if low:
        out.append(Diagnostic(
            level="warning", code="BACKGROUND_POINT_ABOVE_DATA",
            where=[f"instrument.background.h{k}" for k, _, _ in low],
            value=min(r for _, _, r in low),
            message=(
                f"{len(low)} held point{'s' if len(low) > 1 else ''} of the "
                "manual background sit above the data: "
                + ", ".join(f"{x:.2f}° 2θ reads {r:.1f}" for _, x, r in low)
                + " (the mean of (obs − calc)/σ over the "
                f"{BACKGROUND_POINT_WINDOW} channels around the point, in "
                "standard errors). Either the held curve sits above the "
                "background there, which lowers the scale and raises Biso, or "
                "the calculated peak tails run above the data there; the "
                "difference curve between peaks tells which."),
            suggestion=(
                "Refine these heights ("
                + ", ".join(f"instrument.background.h{k}" for k, _, _ in low)
                + ": release a hold with unhold, or free them in a stage) and "
                "refit, or move the points down to the background.")))
    return out


def _pawley_phase_indices(model, structure=None) -> set[int]:
    """The phases with no Z·M·V (WP-2321): fitted by Pawley beside Rietveld
    ones, holding extracted intensities with no calibrated cell mass, or
    stating a cell and no atoms."""
    out = {ip for ip, cp in enumerate(model.phases)
           if getattr(cp, "mode", "rietveld") == "pawley"}
    if structure is not None:
        out |= {ip for ip, ph in enumerate(structure.phases)
                if ph.extracted_intensities is not None
                and ph.extracted_intensities.cell_mass is None}
        out |= {ip for ip, ph in enumerate(structure.phases) if needs_atoms(ph)}
    return out


def _quantify_phases(table: ParameterTable, theta: np.ndarray,
                     stderr_internal: np.ndarray | None,
                     correlation: np.ndarray | None, structure: Structure,
                     values: dict[str, float], model: CompiledModel, *,
                     where_of: Callable[[str], str] | None = None,
                     unmeasured: set[int] | None = None,
                     held: set[int] | None = None,
                     support_sigma=None, conditional_on=None,
                     structure_free: set[int] = frozenset(),
                     ) -> tuple[QuantitativePhaseAnalysis | None, list[Diagnostic]]:
    """Weight fractions from the refined scales, and the findings they carry.

    One builder for the single fit and for each pattern of a joint one
    (:mod:`rietx.joint`), which had its own until WP-1463 and skipped the
    blind-scale rule below.  ``where_of`` maps a table path to the row path a
    client holds (``pattern.h.…`` for a per-pattern row); identity by default.

    **A scale the data carries no gradient in makes every fraction's esd
    unquotable, not only its own** (WP-1110 item 14).  W_i normalises by
    Σ S_j M_j V_j, so one unmeasured term is an unmeasured sum.  Its column is
    zeroed in Cov_free rather than infinite (``ParameterTable._cov_free``), so
    propagating it anyway would report each *other* phase's fraction to the
    precision it would have had if this phase were known, which is the
    confident wrong number.  So the whole block is withheld, and
    ``QPA_ESD_UNAVAILABLE`` names the phase that withheld it.
    ``PHASE_UNCONSTRAINED`` does not: it is about a phase's *other* free
    parameters, and a plan freeing only the scale gives it nothing to say
    (WP-1463 measured it silent at S = 0.0).

    Since WP-1463 a scale is blind only where its column is exactly zero.
    Since WP-1938 a scale is refined in its own units, so its column is the
    phase's pattern at any value, and an absent phase's scale at 0.0 keeps
    its esd.  The zero column that remains is a phase with no gradient at any
    scale, such as one whose sites are all empty.

    **A phase with no reflection in the fitted range has no fraction at all**
    (WP-1958, decided on #954): the absent-rather-than-zero rule carried from
    its esd to the number.  Its scale is the value handed in (the support hold
    takes it), so a fraction read off it is the caller's start, not a
    measurement.  It leaves the sum, so the others are fractions of the phases
    seen in range, ``QuantitativePhaseAnalysis.unmeasured_phases`` names it,
    and its zero column no longer withholds their esds.  ``unmeasured`` is the
    caller's answer to which (:func:`_unmeasured_phases`, read off what the
    last stage held); ``None`` recounts the lines at this model.  ``held`` is
    the part of it a stage held, which the record names apart from the phases
    with no line at the answer (``unmeasured_held``).  ``support_sigma`` and
    ``conditional_on`` are what each row rests on (WP-2073), measured by the
    caller from the answer's own records (:func:`_phase_conditions`).
    """
    lineless = _lineless_phases(model)
    unmeasured = sorted(lineless if unmeasured is None else unmeasured)
    held_only = sorted((set(held or ()) & set(unmeasured)) - lineless)
    # a Pawley phase's scale is fixed and its Z·M·V unknown (WP-2321)
    scale_paths = [f"phases.{ip}.scale" for ip in range(len(structure.phases))
                   if ip not in unmeasured and ip not in structure_free]
    scale_cov = None
    blind_paths: list[str] = []
    if stderr_internal is not None and scale_paths:
        blind = table.unmeasured_rows(theta, stderr_internal,
                                      [table._paths[q] for q in scale_paths])
        blind_paths = [q for q, b in zip(scale_paths, blind, strict=True) if b]
        if not blind_paths:
            scale_cov = table.physical_covariance(theta, stderr_internal,
                                                  correlation, scale_paths)
    # Site multiplicities frozen on the compiled model (never re-derived
    # from refined coordinates, which could have drifted near a special
    # position and collapsed an orbit).  The primary emission line feeds
    # the Brindley microabsorption attenuation (µ ∝ λ³ makes the Kα₂
    # offset sub-percent in µ, far smaller in τ), from the table of the
    # pattern's own radiation (#543): the neutron µ, not the X-ray one.
    multiplicities = [[len(op[0]) for op in cp.sites.ops] for cp in model.phases]
    wavelength = model.line_wavelengths[0] if model.line_wavelengths else None
    qpa = compute_qpa(structure, values, scale_cov, multiplicities,
                      wavelength=wavelength, source_kind=model.source_kind,
                      unmeasured=unmeasured, held=held_only,
                      support_sigma=support_sigma, conditional_on=conditional_on,
                      structure_free=sorted(structure_free))
    if qpa is None:
        return None, _qpa_unavailable_diagnostics(structure, values)
    diagnostics = microabsorption_diagnostics(qpa, structure)
    diagnostics = diagnostics + _qpa_intensity_factor_diagnostics(
        structure, values, model, sorted({*unmeasured, *structure_free}),
        where_of or (lambda p: p))
    if blind_paths:
        diagnostics = diagnostics + _qpa_esd_unavailable_diagnostics(
            structure, values, blind_paths, where_of or (lambda p: p))
    return qpa, diagnostics


def _qpa_intensity_factor_diagnostics(structure: Structure,
                                      values: dict[str, float],
                                      model: CompiledModel, unmeasured,
                                      where_of: Callable[[str], str],
                                      ) -> list[Diagnostic]:
    """``QPA_INTENSITY_FACTOR``: a phase's intensities carry a peak equation's
    factor, which its weight fraction does not read (WP-2107).

    W_p ∝ S_p·(ZMV)_p reads the scale as the phase's whole intensity.  An
    ``intensity_factor`` equation multiplies each reflection's intensity
    (scale × factor × ..., ``CompiledModel._intensity_factor``), so for the
    same peaks the fitted scale is the factor-free one divided by the
    factor's mean f̄: at f̄ = 0.83 the scale, and the fraction relative to
    the other phases, come out 1/0.83 = 1.2× too high, and at f̄ > 1 too
    low.  The finding quotes the factor's range and mean over the phase's
    reflections in the fitted range on the primary line.  Silent with one
    phase in the analysis, whose fraction is 1 whatever its scale.
    """
    import numpy as np

    measured = [ip for ip in range(len(structure.phases))
                if ip not in set(unmeasured)]
    if len(measured) < 2:
        return []
    # only a phase carrying the factor is read, and only then the 2θ range:
    # a time-of-flight bank builds no ``peq`` (``compile_tof_model`` refuses
    # a peak equation) and its ``tt`` raises, so a two-phase bank is silent
    # here rather than failing its result build
    carriers = [ip for ip in measured
                if getattr(model.phases[ip], "peq", None) is not None
                and model.phases[ip].peq.has("intensity_factor")]
    if not carriers:
        return []
    lo, hi = float(np.min(model.tt)), float(np.max(model.tt))
    out: list[Diagnostic] = []
    for ip in carriers:
        cp = model.phases[ip]
        cell = model._phase_cell(ip, values)
        d, tt_lines = model._cell_block(cp, cell, model.line_lambdas(values))
        tt = np.asarray(tt_lines[0], dtype=np.float64)
        on = np.isfinite(tt) & (tt >= lo) & (tt <= hi)
        f = np.broadcast_to(np.asarray(model._intensity_factor(
            ip, values, tt_lines[0], d), dtype=np.float64), tt.shape)[on]
        if not f.size or (f.min() == 1.0 and f.max() == 1.0):
            continue
        path = cp.peq.equations["intensity_factor"].prefix
        mean = float(f.mean())
        # intensity = scale × factor, so the scale absorbs 1/mean
        bias = (f"too high by about 1/{mean:.2g} = {1.0 / mean:.2g}×"
                if mean < 1.0 else f"too low by about {mean:.2g}×")
        out.append(Diagnostic(
            level="warning", code="QPA_INTENSITY_FACTOR",
            where=[where_of(path)], value=mean,
            message=(f"Phase {ip} ({structure.phases[ip].name})'s peak equation "
                     "multiplies its reflection intensities by "
                     f"{f.min():.2g} to {f.max():.2g} (mean {mean:.2g}). Its "
                     "weight fraction is computed from the phase's scale, which "
                     f"absorbs that factor, so the fraction is {bias} relative "
                     "to the other phases."),
            suggestion=("Write the factor so it averages 1 over the phase's "
                        "reflections, for example by dividing by its mean, or "
                        f"multiply this phase's scale by {mean:.2g} before "
                        "reading its fraction."),
        ))
    return out


def _qpa_esd_unavailable_diagnostics(structure: Structure,
                                     values: dict[str, float],
                                     blind: list[str],
                                     where_of: Callable[[str], str],
                                     ) -> list[Diagnostic]:
    """``QPA_ESD_UNAVAILABLE``: every fraction is quoted, none carries an esd.

    Before WP-1463 this was silent.  16 of 48 patterns of a real series came
    back with every ``weight_fraction_stderr`` at ``None`` and no finding, and
    the agent propagated the scale esds by hand, without the covariance.
    """
    named = []
    for path in blind:
        ip = int(path.split(".")[1])
        named.append(f"the scale of phase {ip} ({structure.phases[ip].name}) "
                     f"refined to {values.get(path, 0.0):.3g}")
    phase = int(blind[0].split(".")[1])
    return [Diagnostic(
        level="warning", code="QPA_ESD_UNAVAILABLE",
        where=[where_of(p) for p in blind],
        message=("No weight fraction carries an esd: " + "; ".join(named)
                 + (" and could not be measured there" if len(named) == 1
                    else ", and none could be measured there")
                 + ", and every fraction divides by a sum that includes "
                 + ("it" if len(named) == 1 else "them") + "."),
        suggestion=(
            "Remove the phase if its scale sits at zero, which gives the "
            "other fractions their esds. On a single-pattern fit, "
            f"call Refinement.profile_fraction(data, {phase}) for the "
            "admissible range of one fraction."),
    )]


def _qpa_unavailable_diagnostics(structure: Structure,
                                 values: dict[str, float]) -> list[Diagnostic]:
    """``QPA_UNAVAILABLE``: the scales cannot form weight fractions.

    W_p ∝ S_p·(ZMV)_p renormalised, so a non-positive Σ S·ZMV has no
    renormalisation to do.  This is reported rather than raised because QPA is
    one field of a result, and raising from inside the result builder took a
    whole 157-pattern sequential run down with one bad pattern (WP-1028 §(f)).
    """
    dead = [f"phases.{ip}.scale" for ip in range(len(structure.phases))
            if values.get(f"phases.{ip}.scale", 0.0) <= 0.0]
    return [Diagnostic(
        level="warning", code="QPA_UNAVAILABLE",
        where=dead,
        message=("The refined phase scales give a non-positive Σ S·ZMV, so "
                 "weight fractions cannot be formed"
                 + (f" ({', '.join(dead)} at or below zero)" if dead else "")
                 + "."),
        suggestion="Check whether the phase belongs in the model and whether "
                   "its starting cell put its peaks where the data have none. "
                   "Read the other diagnostics from this run.",
    )]


def _max_iter_diagnostics(stage_results: list[StageResult]) -> list[Diagnostic]:
    """``STAGE_MAX_ITER``: a stage stopped on its budget, not on convergence.

    ``StageResult.status`` has carried ``"max_iter"`` all along, but folded
    into a per-stage record nobody reads in a batch run — while the *result's*
    status can still say ``converged`` because it is the last stage's.  The
    measured cost of leaving it silent: three identical NaCl/Li₂CO₃ mixtures,
    same models and parameter counts, ran 39 s, 858 s and 2838 s — a 73×
    spread with no difference in the answer (WP-1028 §(d)).

    Naming the stage is still the fix, because the stages that stall are the
    degenerate groups the agent skill §3 enumerates rather than merely slow
    ones.  What *has* changed since (WP-1109) is what the cap means: it was
    ``max_iter × n_par``, a multiplier that priced a finite-difference
    Jacobian nothing builds any more, so at 42 free parameters a
    ``max_iter=100`` stage could spend ~4200 evaluations before saying so.  It
    is now ``max_iter ×`` :data:`~rietx.optimize.least_squares.NFEV_PER_ITERATION`,
    sized from the measured worst-case rejection rate, so a stage that stalls
    reports it roughly 30x sooner with its answer unchanged.

    A stage the slow-descent rule stopped (WP-1334) is ``converged`` and
    never reaches this code: :func:`_slow_descent_diagnostics` names it.
    """
    hit = [s.name for s in stage_results if s.status == "max_iter"]
    if not hit:
        return []
    return [Diagnostic(
        level="warning", code="STAGE_MAX_ITER",
        message=(("Stage " if len(hit) == 1 else "Stages ")
                 + ", ".join(repr(n) for n in hit)
                 + (" stopped on its iteration budget."
                    if len(hit) == 1 else
                    " stopped on their iteration budgets.")),
        where=[],
        suggestion="Fit again from this answer, or raise max_iter on the "
                   "stage. If it stops on its budget again, free fewer "
                   "parameters at once.",
    )]


def _lebail_cap_diagnostics(stage_results: list[StageResult]) -> list[Diagnostic]:
    """``LEBAIL_CYCLES_AT_CAP``: the answer's partition stopped on its cap (WP-1542).

    Only the last stage's partitions are the answer's: the solve fitted against
    the first and the result carries the second.  An earlier stage's run from
    intensities the next solve moves, so a cap there costs nothing the next
    partition keeps.
    """
    last = stage_results[-1] if stage_results else None
    if last is None or last.lebail_settled is not False:
        return []
    return [Diagnostic(
        level="warning", code="LEBAIL_CYCLES_AT_CAP",
        message=(f"A Le Bail partition of stage {last.name!r} stopped at its cap of "
                 f"{max(last.lebail_cycles_run)} cycles, before the intensities settled."),
        where=[],
        suggestion="Raise lebail_cycles on the stage.",
    )]


def _slow_descent_diagnostics(stage_results: list[StageResult]) -> list[Diagnostic]:
    """``STAGE_SLOW_DESCENT``: the stages the slow-descent rule stopped.

    The rule (WP-1334, ``optimize.lm.SLOW_DESCENT_ESD``) ends a stage whose
    cost is still falling, but so slowly that the next
    :data:`~rietx.optimize.lm._SLOW_DESCENT_HORIZON` evaluations would move
    its parameters by less than one esd.  Such a stage reports ``converged``
    (Yue's ruling of 2026-11-03), since more iterations would not change the
    answer by an esd, which is McCusker et al. (1999) §7's test.  So this
    code is ``info`` and only names the stages, read off
    ``StageResult.termination``, so a reader can tell a slow crawl from a
    stage that met the solver's own tests.  It states and gates nothing.
    """
    from .optimize import lm

    slow = [s.name for s in stage_results if s.termination == "slow_descent"]
    if not slow:
        return []
    esd = lm.SLOW_DESCENT_ESD
    esds = "one esd" if esd in (None, 1.0) else f"{esd:g} esd"
    one = len(slow) == 1
    return [Diagnostic(
        level="info", code="STAGE_SLOW_DESCENT",
        message=(("Stage " if one else "Stages ")
                 + ", ".join(repr(n) for n in slow)
                 + " stopped while " + ("its" if one else "their")
                 + " χ² was still falling slowly. At that rate, another "
                 f"{lm._SLOW_DESCENT_HORIZON} evaluations would have moved "
                 + ("its" if one else "their")
                 + f" parameters by less than {esds}, so the "
                 + ("stage counts" if one else "stages count")
                 + " as converged."),
        where=[],
        suggestion="Quote the stage's answer as converged. A high correlation "
                   "or a bound hit reported for the same parameters names a "
                   "shallow direction the descent may have crawled along.",
    )]


def _moves_scale(path: str, held_reach: dict[str, set[str]], scale: str) -> bool:
    """Whether held column ``path`` is phase ``scale``'s, by its name or by
    what it moved (``StageResult.held_reach``), either spelled bare or
    ``pattern.h.``-scoped."""
    return any(_unscoped(n) == scale for n in (path, *held_reach.get(path, ())))


def _held_by_phase(stage_results: list[StageResult], n_phases: int
                   ) -> tuple[list[set[str]], list[list[str]]]:
    """Per phase: the paths held anywhere in the run, and the stages that held.

    Read off the stage records rather than tracked separately, so the message
    and the record cannot disagree about what happened (WP-1301).  Stage names
    come out in the order the stages ran, which is how a reader looks for them
    in the plan.

    The index is read off the ``phases`` segment rather than off position one,
    because the joint runner's records carry *scoped* paths whenever the
    sharing map makes a structural family per-pattern
    (``pattern.0.phases.1.cell.a``), and position one is then the pattern.

    Since WP-1342 a held path need not name a phase at all: the freeze holds
    *columns*, and a caller's ``vars.X`` driving a cell is one.  So the phase is
    looked for in what the column moved (``StageResult.held_reach``) as well as
    in its own name.

    **Every phase the column reached, not the first one.**  A column is held
    only while *every* phase it moves is invisible (:func:`_only_moves`), which
    one driving two **absent** phases satisfies — so such a column belongs in
    both buckets, and stopping at the first name that parses reported it under
    the lower index alone.  The second phase then had nothing held, nothing
    free under its own prefix, and so no ``PHASE_UNCONSTRAINED`` at all
    (measured on a three-phase fixture with one ``vars.A`` driving both absent
    cells: one finding, for phase 1).  The buckets are sets, so a path whose
    name and whose reach both point at one phase still lands once.

    **What goes in the bucket is the column, never its reach.**  The bucket
    becomes ``PHASE_UNCONSTRAINED``'s ``where``, which ``sequential`` keys its
    persistent-finding aggregation on — so adding the derived ties would turn
    one finding about a phase into one per tied cell parameter (measured: 3 on
    the ramp's cubic CaF₂, for a single absent phase). The account of what else
    a hold stopped is ``held_reach`` itself, on the record.

    **Only this hold's columns.**  ``held`` also carries what the scale–B test
    held (WP-1534), which is about a visible phase and is
    ``SCALE_B_INSEPARABLE``'s to report; counted here, a phase that collapsed
    after a ridge stage would name that stage as one that held it unseen.
    """
    paths: list[set[str]] = [set() for _ in range(n_phases)]
    stages: list[dict[str, None]] = [{} for _ in range(n_phases)]
    for sr in stage_results:
        ridge = {c for cols in _scale_b_columns(sr).values() for c in cols}
        for path in sr.held:
            if path in ridge:
                continue
            for name in (path, *sr.held_reach.get(path, ())):
                parts = name.split(".")
                try:
                    ip = int(parts[parts.index("phases") + 1])
                except (IndexError, ValueError):
                    continue
                if 0 <= ip < n_phases:
                    paths[ip].add(path)
                    stages[ip][sr.name] = None
    return paths, [list(s) for s in stages]


def _phase_conditions(stage_results: list[StageResult] | None,
                      bound: Iterable[str], n_phases: int, *,
                      hist: int | None = None,
                      where_of: Callable[[str], str] | None = None,
                      ) -> list[list[str]]:
    """Per phase, the paths its fraction is conditional on at the answer
    (``PhaseQuantity.conditional_on``, WP-2073).

    Two facts, both already on the records: the columns the **answer stage**
    held (``StageResult.held``, read like :func:`_held_by_phase` through
    ``held_reach``, so a ``vars.X`` driving a phase's cell lands on that
    phase), and the paths at a bound (``bound``: the one bound test's ``BOUND_HIT``
    paths; a ``FLOOR_HIT`` is a width on its zero floor, the correction off,
    and no fraction rests on that).  A phase's own ``scale`` is left
    out: a held scale leaves no fraction.  Only the last stage's hold: an
    earlier stage's held path was refined by the stages after it, and
    :func:`_held_by_phase`'s run-wide account is ``PHASE_UNCONSTRAINED``'s.

    ``hist`` is the histogram a joint fit's record is read for (a scoped
    ``pattern.h.…`` path counts for ``h`` only, a bare one for every histogram),
    and ``where_of`` the row spelling a client holds, as in
    :func:`_quantify_phases`.
    """
    out: list[set[str]] = [set() for _ in range(n_phases)]

    def add(column: str, names: Iterable[str]) -> None:
        for name in names:
            if name.startswith("pattern."):
                h, _, name = name[len("pattern."):].partition(".")
                if hist is None or not h.isdigit() or int(h) != hist:
                    continue
            if _SCALE_PATH.match(name):
                continue
            parts = name.split(".")
            try:
                ip = int(parts[parts.index("phases") + 1])
            except (IndexError, ValueError):
                continue
            if 0 <= ip < n_phases:
                bare = column
                if bare.startswith("pattern."):
                    bare = bare[len("pattern."):].partition(".")[2]
                out[ip].add(where_of(bare) if where_of else bare)

    if stage_results:
        sr = stage_results[-1]
        for path in sr.held:
            add(path, (path, *sr.held_reach.get(path, ())))
    for path in bound:
        add(path, (path,))
    return [sorted(s) for s in out]


def _instrument_held(stage_results: list[StageResult]
                     ) -> tuple[list[str], list[str]]:
    """The instrument columns the support hold took because no phase was seen
    (WP-2049), and the stages that held them, off the stage records.

    The support hold is the one hold that takes a column naming no phase and
    moving none, so such a column in ``held`` is this hold's, bar the
    instrument widths the width-twin test held (:attr:`~StageResult.
    width_twins_held`), which are left out.

    **What the answer holds, never what some stage did.**  The columns are
    the last stage's, because a phase seen in a later stage releases them and
    they are then measured.  Reported from every stage, the clause told a
    reader to drop a zero shift that a seen phase had set.  The stages are
    those that held one of them.
    """
    def taken(sr: StageResult) -> list[str]:
        twins = set(sr.width_twins_held or ())
        out = []
        for path in sr.held:
            names = (path, *sr.held_reach.get(path, ()))
            if path in twins or any("phases." in n for n in names):
                continue
            if any(_unscoped(n).startswith("instrument.") for n in names):
                out.append(path)
        return out

    if not stage_results:
        return [], []
    paths = taken(stage_results[-1])
    wanted = set(paths)
    stages = [sr.name for sr in stage_results if wanted & set(taken(sr))]
    return paths, stages


def _range_text(*models) -> str:
    """The fitted range of one or more compiled models, **in their own unit**.

    Quoted by :func:`_phase_support_diagnostics`' ``no_lines`` message and by
    the scale-displacement one.  A formatted string rather than a pair of
    floats, because the unit is a property of the model.  Several models on
    one axis report the span that covers them all: the joint path's
    patterns.  A bank beside a scan (T-5) has two axes, and each gets its own
    span in its own unit, since one span across degrees and µs means nothing.
    The constant-wavelength spelling is byte-identical to the one this
    replaced.
    """
    def span(group, unit: str) -> str:
        lo = min(m.x_min for m in group)
        hi = max(m.x_max for m in group)
        return f"{lo:.4g}-{hi:.4g}{unit}"

    scans = [m for m in models if not is_tof_model(m)]
    banks = [m for m in models if is_tof_model(m)]
    return " and ".join(span(g, u) for g, u in ((scans, "°"), (banks, " µs")) if g)


def _phase_support_diagnostics(support_by_phase: np.ndarray,
                               line_counts: np.ndarray,
                               range_text: str,
                               free_paths: list[str],
                               structure: Structure,
                               stage_results: list[StageResult] | None = None,
                               *, basis: str = "against the counting noise",
                               decided: bool = True,
                               sigma: float = PHASE_SUPPORT_SIGMA,
                               quantified: bool = False,
                               unmeasured: set[int] | None = None,
                               read_at_data: Collection[int] = (),
                               reach: dict[str, list[str]] | None = None,
                               absorb: Sequence[Diagnostic] = (),
                               absorbed: list[Diagnostic] | None = None,
                               beside_pawley: Collection[int] = (),
                               ) -> list[Diagnostic]:
    """``PHASE_UNCONSTRAINED`` — a phase the data cannot see, and what was done.

    Every structural parameter of a phase reaches the pattern only through
    ``scale × |F|² × profile``.  So when a phase's scale falls to its floor,
    the whole phase becomes a **flat direction**: its Jacobian columns go to
    the noise floor, the fit still reports ``converged`` because those
    parameters genuinely do not affect Rwp, and whatever the optimiser leaves
    in them is not a measurement.  Two agents on a real 68-pattern series drove
    such a phase's cell to a ≈ 39 293 Å and a ≈ 40 000 Å, and the run died
    hundreds of stages later inside ``generate_reflections`` (WP-1110).

    ``support_by_phase`` is each phase's significance in σ (WP-1523).  A
    single fit hands in :func:`_answer_significance`: the scale over its esd
    against counting noise, or the screen ``‖y_p/σ‖₂`` where that is already
    under the threshold.  The screen bounds the other from above, so the
    scale is *at most* that many σ from zero either way, and the message says
    so.  A ratio is unmoved by the scale's degeneracy with |F|², the widths
    and the line weights, since rescaling one rescales the scale and its esd
    alike.  ``basis`` names how the σ was taken, for the message: a joint fit
    reads the screen in the pattern that shows the phase best.
    ``decided`` says whether a held phase's reading is the one the last
    stage's answer kept its hold on (a single Rietveld fit's stage vector,
    measured with the held columns freed) or one the result took at the
    final values (a joint fit, Le Bail, Pawley, a replay), so the message
    claims only what is true of the number.  A hold taken at a stage start
    read min(screen, prior) instead (WP-1523), and the message quotes the
    answer's reading because the answer is what kept it.

    ``params.vector.cell_window`` bounds the *symptom* — it stops the cell
    running away — but a windowed cell re-anchors on every stage, so it walks
    quietly instead of loudly and ``BOUND_HIT`` need never fire.  This names
    the cause, which is the half a caller can act on.

    Since WP-1301 the flat direction is **held** rather than walked, so this
    also reports what the run did about it: which parameters were held and in
    which stages, and — the limit case that was silent altogether — that no
    line of the phase lies in the fitted range at all.  The code and its
    meaning do not move: it fires when the phase is one the data cannot see at
    the end of the run, which is what an agent has been told to read it as
    (the agent skill's "do not quote anything about this phase" row).  A phase
    that was held and then *released* is one the fit could see after all, so it
    fires nothing here and says so in ``StageResult.released``: a warning on a
    healthy phase teaches a consumer to ignore the code.

    Fires for a single-phase model only when there is something to say — a hold
    that acted, or a phase with no line in range.  A lone phase under the noise
    with nothing held is MODEL_FAR_FROM_DATA's statement, not this one, and
    that is what it was before this diagnostic said anything about holds.

    ``sigma`` is the threshold a phase must reach to count as seen: the plan's
    ``phase_support_sigma``, so the report and the hold read one number, or
    the default where the plan switched the hold off (WP-2002, B1).  With the
    hold off nothing is held on significance, so the message names only what
    refined, and a phase with no line in range, which is held either way.

    ``quantified`` says the fit forms weight fractions (a Rietveld fit), so
    the message for a phase with no line in range says it has none and what
    the others are relative to (WP-1958, ``QuantitativePhaseAnalysis.
    unmeasured_phases``).  ``unmeasured`` is the set that QPA quotes no fraction
    for (:func:`_unmeasured_phases`): a phase in it with a line at the answer
    had its scale **held**, and the message says that rather than "no
    reflection" (#1103); ``None`` reads the line count alone.

    ``read_at_data`` names the phases whose reading took the scale the data
    give, because no stage refined it (:func:`_scales_read_at_the_data`), and
    the message says so: the value beside it is the one handed in (WP-2320,
    ruled 2026-12-07).  ``beside_pawley`` names the phases read marginal over a
    Pawley phase's intensities (:func:`_phases_beside_pawley`).  Such a phase
    can read low because it is hidden rather than absent, and the reading
    cannot say which, so the message and the suggestion say that (WP-2062).

    ``reach`` is each free column's reach (``ParameterTable.column_reach``).
    A column that also moves a **seen** phase is left out of "refined without
    signal", under the hold's own rule (:func:`_only_moves`, WP-1342: all,
    never any).  A user tie from an unseen phase's cell to a visible one's
    makes the unseen cell the visible cell's column: it carries that cell's
    esd, and calling it unmeasured told a reader to discard a measurement
    (WP-2018 C3a, Q13).  ``None`` reads each column as reaching itself,
    which is exact on a model with no tie.

    ``absorb`` is the result's diagnostics so far.  A ``FLOOR_HIT`` or
    ``CELL_RUNAWAY`` every path of which is this phase's is the same cause
    told twice (the scale on its floor, the cell that ran away, of a phase
    the data cannot see), so this finding takes its message as a clause,
    appends it to ``absorbed``, and :func:`_absorb_second_codes` drops it
    from the result (WP-2018 Q3, ruled by the maintainer 2026-11-17).  Its
    paths join ``where``, since every guard finding names its paths there and
    ``at_bound`` is pinned set-equal to the paths the bound findings name: the
    scale on its floor reads ``at_bound`` True, and this is now the finding
    that names it.  A series summary tells such a path from a held one by
    its row's ``at_bound``.  The guard and stage records keep the absorbed finding:
    ``at_bound``, the floors, the withheld esds and a replay read those,
    never this list.
    """
    n_phases = len(support_by_phase)
    held_paths, held_stages = _held_by_phase(stage_results or [], n_phases)
    # the phases the data see, whose free columns the finding must not name
    # through a tie (``reach``); a phase with no line in range, or one whose
    # scale QPA holds, is not seen whatever its reading
    seen = {ip for ip in range(n_phases)
            if float(support_by_phase[ip]) >= sigma and int(line_counts[ip]) > 0
            and (unmeasured is None or ip not in unmeasured)}

    def moves_seen(path: str) -> bool:
        return reach is not None and bool(
            _phases_reached([path], {path: reach.get(path, [])}) & seen)

    held_reach: dict[str, set[str]] = {}
    for sr in stage_results or []:
        for q, moved in sr.held_reach.items():
            held_reach.setdefault(q, set()).update(moved)
    out: list[Diagnostic] = []
    # said once, on the first finding: the hold is about every phase at once
    instrument_held, instrument_stages = _instrument_held(stage_results or [])
    for ip in range(n_phases):
        prefix = f"phases.{ip}."
        # the scale is what makes a phase visible, so a free scale is how a
        # phase legitimately climbs out of the noise — it is the *other* free
        # parameters that are being refined against nothing
        unconstrained = sorted(p for p in free_paths
                               if p.startswith(prefix) and p != f"{prefix}scale"
                               and not moves_seen(p))
        held = held_paths[ip]
        no_lines = int(line_counts[ip]) == 0
        lacks = no_lines if unmeasured is None else (ip in unmeasured or no_lines)
        scale_only = lacks and not no_lines
        if not (unconstrained or held or lacks or instrument_held):
            continue
        support = float(support_by_phase[ip])
        if support >= sigma and not lacks:
            continue
        if n_phases < 2 and not (held or lacks or instrument_held):
            continue
        name = structure.phases[ip].name
        if no_lines:
            cause = (f"No reflection of phase {ip} ({name}) lies in the fitted "
                     f"range {range_text}.")
        elif scale_only:
            cause = (f"Phase {ip} ({name})'s scale was held at the value handed "
                     "in, so it is not a measurement, though a reflection of "
                     "it lies in the fitted range at the answer.")
        elif held and decided:
            # a held phase quotes the reading the last stage's answer kept or
            # took its hold on, which a second solve at the restored values
            # can since have moved; a hold taken at a stage start read
            # min(screen, prior) instead, and the answer is what kept it
            cause = (f"Phase {ip} ({name})'s scale was at most "
                     f"{support:.2g}σ from zero {basis} at the last stage's "
                     f"answer, under the {sigma:g}σ a phase "
                     f"needs to count as seen.")
        else:
            cause = (f"Phase {ip} ({name})'s scale is at most {support:.2g}σ "
                     f"from zero {basis}, under the {sigma:g}σ "
                     f"a phase needs to count as seen.")
        clauses = []
        if ip in read_at_data and not (no_lines or scale_only):
            # the stored scale is the caller's, so the reading is not of it
            clauses.append(
                "No stage refined its scale, so it was read at the "
                "scale the data give rather than the value handed in.")
        hidden = ip in beside_pawley and not (no_lines or scale_only)
        if hidden:
            clauses.append(
                "It was read with the Pawley intensities free. Where Pawley "
                "lines cover this phase's lines, the data cannot show whether "
                "the phase is present.")
        # a phase with no line in range has its scale held too (WP-1958), and
        # the scale is not a structural parameter, so it is named on its own
        # (a joint fit's per-pattern scale is scoped ``pattern.h.``).  A held
        # column is the scale's by what it moves, not by its name: a held
        # ``vars.S`` driving the scale is the scale held (#1103, round 2)
        structural = [p for p in held
                      if not _moves_scale(p, held_reach, f"{prefix}scale")]
        scale_held = len(structural) < len(held)
        if held:
            stages = held_stages[ip]
            during = (f"stage{'' if len(stages) == 1 else 's'} "
                      f"{', '.join(stages)}")
            if structural:
                clauses.append(f"Its {len(structural)} structural parameter"
                               f"{'' if len(structural) == 1 else 's'} "
                               f"{'was' if len(structural) == 1 else 'were'} "
                               f"held for {during}.")
            if scale_held:
                scale_stages = []
                scale_hists: set[int] = set()
                for sr in stage_results or []:
                    hit = False
                    for q in sr.held:
                        for n in (q, *sr.held_reach.get(q, ())):
                            if _unscoped(n) != f"{prefix}scale":
                                continue
                            hit = True
                            if n.startswith("pattern."):
                                h = n[len("pattern."):].partition(".")[0]
                                if h.isdigit():
                                    scale_hists.add(int(h))
                    if hit:
                        scale_stages.append(sr.name)
                where = (f" in pattern{'' if len(scale_hists) == 1 else 's'} "
                         f"{', '.join(map(str, sorted(scale_hists)))}"
                         if scale_hists else "")
                last = stage_results[-1] if stage_results else None
                refined_last = last is not None and last.name not in scale_stages
                if refined_last and no_lines:
                    # nothing reached the range: only a weighted restraint
                    # keeps the column alive, and its value is the target's
                    tail = (f", and left free in the last stage ({last.name}) "
                            "by a weighted restraint on it, so its value is "
                            "the restraint's, not the data's.")
                elif refined_last:
                    tail = (f", and refined in the last stage ({last.name}), "
                            "where a reflection reached the range, so the "
                            "answer's scale is a measurement.")
                else:
                    tail = "."
                clauses.append(
                    f"Its scale was held at the value handed in for stage"
                    f"{'' if len(scale_stages) == 1 else 's'} "
                    f"{', '.join(scale_stages)}{where}{tail}")
        if lacks and quantified:
            clauses.append("It has no weight fraction"
                           + (", and the other fractions are relative to the "
                              "phases seen in range." if n_phases > 1 else "."))
        if unconstrained:
            clauses.append(f"{len(unconstrained)} of its parameters "
                           f"{'was' if len(unconstrained) == 1 else 'were'} "
                           f"refined without signal.")
        if instrument_held and not out:
            # WP-2049: with no phase seen, the instrument's peak terms are as
            # flat as the cells, so their values are the ones handed in
            n = len(instrument_held)
            clauses.append(
                f"No phase was seen, so {n} instrument parameter"
                f"{'' if n == 1 else 's'} reaching the pattern only through "
                f"phase peaks {'was' if n == 1 else 'were'} held too, for "
                f"stage{'' if len(instrument_stages) == 1 else 's'} "
                f"{', '.join(instrument_stages)}: {', '.join(instrument_held)}.")
        second = [d for d in absorb if _second_code_of(d, ip)]
        clauses.extend(d.message for d in second)
        if absorbed is not None:
            absorbed.extend(second)
        message = " ".join([cause, *clauses])
        out.append(Diagnostic(
            level="warning", code="PHASE_UNCONSTRAINED",
            # the held paths as well as the still-free ones: a held value is
            # the one the caller handed in rather than a measurement, and
            # reading it as a result is the same mistake either way; and the
            # paths of the findings it absorbed, the scale on its floor among
            # them, which no other finding names now
            where=sorted(set(unconstrained) | set(held)
                         | {p for d in second for p in d.where}),
            value=support,
            message=message,
            suggestion=(
                "Take the phase out of the model, or widen the fitted range "
                "to cover one of its reflections."
                if no_lines else
                "Take the phase out of the model, or start the run where a "
                "reflection of it is already in range (or free the zero shift "
                "first), so its scale refines from the first stage."
                if scale_only else
                "Treat those values as unmeasured. Take the phase out of the "
                "model, or seed its scale off the floor before you free "
                "anything else of it."
                + (" If Pawley lines cover its lines, only a line of it that "
                   "no Pawley line covers can show it, or a fit of the Pawley "
                   "phase from its structure." if hidden else "")),
        ))
    return out


#: The codes ``PHASE_UNCONSTRAINED`` absorbs on its own phase (WP-2018 Q3).
_ABSORBED_CODES = ("FLOOR_HIT", "CELL_RUNAWAY")


def _second_code_of(d: Diagnostic, ip: int) -> bool:
    """Whether ``d`` is a code ``PHASE_UNCONSTRAINED`` absorbs, about phase
    ``ip`` alone: every path in its ``where`` is one of that phase's (a joint
    fit's ``pattern.h.`` scope read past).  A ``CELL_RUNAWAY`` naming a
    ``vars.`` driver or another phase's cell stays whole."""
    if d.code not in _ABSORBED_CODES or not d.where:
        return False
    for p in d.where:
        m = _PHASE_PREFIX.match(_unscoped(p))
        if m is None or int(m.group(1)) != ip:
            return False
    return True


def _absorb_second_codes(diagnostics: list[Diagnostic],
                         found: list[Diagnostic],
                         absorbed: Sequence[Diagnostic]) -> list[Diagnostic]:
    """``diagnostics`` without the findings ``found``'s
    ``PHASE_UNCONSTRAINED`` absorbed (``absorbed``, filled by
    :func:`_phase_support_diagnostics`), then ``found`` (WP-2018 Q3).
    Compared by identity: an equal finding about another phase stays."""
    gone = {id(d) for d in absorbed}
    return [d for d in diagnostics if id(d) not in gone] + found


def _scale_b_columns(sr: StageResult) -> dict[int, list[str]]:
    """Per phase this stage held on the scale–B test, the columns held for it.

    Read off the record, for :func:`_held_by_phase`'s reason: the finding and
    the record must not disagree about what happened.  ``held`` carries all
    three holds' columns, and :attr:`~StageResult.scale_b_held` names the
    phases; a column belongs to phase ``ip``'s ridge when its name or its
    reach is one of ``ip``'s displacement paths — the reach because a held
    ``vars.B`` names no phase (WP-1342).  Within one stage the three holds
    cannot share a column: a phase the data cannot see has its displacement
    columns held before the probe runs, which then has nothing of it to test.
    """
    out: dict[int, list[str]] = {}
    for ip in sorted(sr.scale_b_held or {}):
        for col in sr.held:
            for name in (col, *sr.held_reach.get(col, ())):
                # a joint fit's per-pattern override is scoped ``pattern.h.``
                m = _DISPLACEMENT_PATH.match(_unscoped(name))
                if m is not None and int(m.group(1)) == ip:
                    out.setdefault(ip, []).append(col)
                    break
    return out


def _intensity_weighted_s2(models: list[CompiledModel], ip: int,
                           per_values: list[dict[str, float]]) -> float | None:
    """Phase ``ip``'s mean s² = 1/(4d²) over its reflections in the fitted range
    of every pattern (one in a single fit).

    Weighted by each (emission line, reflection)'s integrated intensity, since
    the fraction's sensitivity to B is the intensity's, and a weak reflection
    at high s moves it less than a strong one at low s.  s is λ-free, so a
    joint fit's patterns pool.  "In range" is a nonempty frozen window
    (:meth:`CompiledModel.phase_line_counts`' reading), and the plain mean
    stands in where every intensity is zero.  ``None`` when no reflection of
    the phase lies in range.
    """
    weights, s2s = [], []
    for model, values in zip(models, per_values, strict=True):
        cp = model.phases[ip]
        inside = cp.win[:, :, 1] > cp.win[:, :, 0]
        if not inside.any():
            continue
        s2 = np.broadcast_to(
            0.25 / np.asarray(cp.reflections.d, dtype=np.float64) ** 2, inside.shape)
        w = np.stack([np.asarray(p[3], dtype=np.float64)
                      for p in model.phase_peaks(ip, values)])
        weights.append(np.where(inside & np.isfinite(w), np.abs(w), 0.0)[inside])
        s2s.append(s2[inside])
    if not s2s:
        return None
    w, s2 = np.concatenate(weights), np.concatenate(s2s)
    if float(w.sum()) > 0.0:
        return float((w * s2).sum() / w.sum())
    return float(s2.mean())


def _scale_b_ridge_diagnostics(models: list[CompiledModel],
                               per_values: list[dict[str, float]],
                               structure: Structure,
                               stage_results: list[StageResult] | None,
                               ) -> list[Diagnostic]:
    """``SCALE_B_INSEPARABLE`` — a scale and a B the range cannot separate,
    and what was done (WP-1534).

    One per phase across the run.  The phase's intensity is
    ``scale · exp(−2B·s²)`` (the isotropic Debye-Waller factor,
    International Tables Vol. C, Prince 2004), so on a range where its
    reflections sit at one d-spacing the data give one number for the pair;
    the stage held the displacement half (``StageResult.scale_b_held``), and
    the scale measured the intensity at the B handed in.  What that costs is
    the **fraction**: holding the intensity fixed, the scale goes as
    exp(2B·s²), so an error δB in the held B moves the phase's weight fraction
    by the factor exp(2·δB·s̄²) — about 100·(exp(2·s̄²) − 1) % per Å², relative,
    before the normalisation over phases damps it for a major phase.  s̄² is
    intensity-weighted (:func:`_intensity_weighted_s2`).  The covariance
    cannot say this: with B held, the fraction's esd carries none of B's
    uncertainty, and with B free it was the pinv cut that discarded the
    ridge and returned 0.000 ± 0.000 wt% (WP-1534 task 1).

    ``warning``: the reported fraction is a conditional statement, and nothing
    else in the result says on what.  A joint fit passes every pattern's
    model and values; the range quoted spans them.
    """
    def value_of(path: str) -> float | None:
        # a joint fit's held name is bare where shared, ``pattern.h.``-scoped
        # where a pattern owns it
        h = int(path.split(".")[1]) if path.startswith("pattern.") else 0
        return per_values[h].get(_unscoped(path))

    range_text = _range_text(*models)
    paths: dict[int, dict[str, None]] = {}
    stages: dict[int, dict[str, None]] = {}
    least: dict[int, float] = {}
    for sr in stage_results or ():
        columns = _scale_b_columns(sr)
        for ip, r in (sr.scale_b_held or {}).items():
            stages.setdefault(ip, {})[sr.name] = None
            least[ip] = min(float(r), least.get(ip, math.inf))
            for col in columns.get(ip, ()):
                paths.setdefault(ip, {})[col] = None
    out: list[Diagnostic] = []
    for ip in sorted(least):
        held = sorted(paths.get(ip, {}))
        names = list(stages[ip])
        name = structure.phases[ip].name
        n = len(held)
        at = ", ".join(f"{p} = {v:.4g}" for p in held[:3]
                       if (v := value_of(p)) is not None)
        message = (
            f"The fitted range {range_text} cannot "
            f"separate phase {ip} ({name})'s scale from its displacement "
            f"parameters: their columns are {least[ip]:.1e} apart, under the "
            f"{SCALE_B_SEPARATION_FLOOR:.1e} the covariance can resolve. "
            f"{n} displacement "
            f"parameter{'' if n == 1 else 's'} {'was' if n == 1 else 'were'} "
            f"held for stage{'' if len(names) == 1 else 's'} "
            f"{', '.join(names)}"
            + (f" ({at}{'…' if n > 3 else ''})" if at else "")
            + ". The phase's weight fraction is conditional on "
            + ("that value." if n == 1 else "those values."))
        s2 = _intensity_weighted_s2(models, ip, per_values)
        if s2 is not None:
            message += (f" Each 1 Å² of error in B moves it by about "
                        f"{100.0 * math.expm1(2.0 * s2):.2g} % "
                        f"(intensity-weighted mean s² = {s2:.3g} Å⁻² over its "
                        f"reflections in range).")
        out.append(Diagnostic(
            level="warning", code="SCALE_B_INSEPARABLE",
            where=held, value=least[ip], message=message,
            suggestion=(
                "Supply B from elsewhere (a fit over a wider range, or a "
                "published value for this material at this temperature). "
                "Widening the fitted range to a second d-spacing of the "
                "phase also lifts the hold."),
        ))
    return out


def _width_census_diagnostics(model: CompiledModel, values: dict[str, float],
                              structure: Structure,
                              significance: np.ndarray | None = None,
                              sigma: float = PHASE_SUPPORT_SIGMA
                              ) -> list[Diagnostic]:
    """``PEAK_WIDTH_LAW_MISMATCH`` from the fit: the indexing census taken on
    the fitted channels, against each phase's width at the returned values.

    The comparison and the reason it runs here are
    :func:`~rietx.indexing.diagnostics.refinement_width_diagnostics`'s; this
    gathers the two numbers.  Declines, rather than guessing, where the model's
    width is not one number per angle: a phase with a Stephens ``microstrain``
    block or a width peak equation (its width is per reflection, and the
    isotropic law alone would under-read it; WP-2107), a live monochromator
    box (the line is a pseudo-Voigt convolved with a box of its own width,
    which the census's FWHM reads and the Caglioti law leaves out; WP-2324),
    a time-of-flight pattern (the census reads a width in deg 2θ), a width
    law that is not finite and positive on the grid, or a pattern with no
    census (too few points, or no line clears detection:
    :func:`~rietx.indexing.peaks.width_census`).  Each decline is silent here
    and listed in the code's help entry, since a screen that does not run on
    the model the caller declared tells no fit from another (WP-2351, a
    blind-checked call).
    An instrument tail is compared, not declined: each line's width is the
    tailed line's own FWHM at the census line's angle
    (:func:`~rietx.model.profiles.tail.tailed_fwhm`), which is what the
    census's half-height crossings read (WP-2351: the census-to-model ratio
    held at 1.13-1.17 for m from 0 to -0.6° on a Cu Kα lab pattern, where the
    untailed law's drifted to 2.18).
    Only phases the data can see (``significance`` at or above
    :data:`~rietx.model.forward.PHASE_SUPPORT_SIGMA`, with a line in range)
    take part: an invisible phase's width explains no line of the census.
    ``significance`` is the vector ``PHASE_UNCONSTRAINED`` reads
    (:func:`_answer_significance`, WP-1523); ``None`` reads the screen, which
    is all a joint fit asks.  ``sigma`` is the threshold that diagnostic
    reads too (:func:`_reported_support_sigma`, WP-2002 B1).
    """
    from .indexing.diagnostics import refinement_width_diagnostics
    from .indexing.peaks import width_census

    # constant wavelength only: the census reads the Caglioti instrument
    # width in deg 2θ, which a bank's profile_tof is not
    if (not model.phases or _is_tof(model) or getattr(model, "box", False)
            or any(
                ph.microstrain is not None
                or any(eq.target in WIDTH_TARGETS for eq in ph.peak_equations)
                for ph in structure.phases)):
        return []
    tt = np.asarray(model.tt, dtype=np.float64)
    fwhm_inst = np.asarray(model.instrument_fwhm_deg(tt, values), dtype=np.float64)
    if not (np.all(np.isfinite(fwhm_inst)) and float(fwhm_inst.min()) > 0.0):
        return []
    census = width_census(tt, np.asarray(model.y_obs, dtype=np.float64),
                          np.asarray(model.sigma, dtype=np.float64), fwhm_inst)
    if census is None:
        return []
    positions, measured = census
    tail = (None if getattr(model, "inst_tail", None) is None
            else np.broadcast_to(model._tail_extent_at(positions, values),
                                 np.shape(positions)))
    # only a phase the data can see is a candidate for "the closest width": a
    # phase at its scale floor contributes nothing to the lines measured, so
    # its width — a seeded or runaway lor_size — would otherwise be free to
    # land near the census and silence the warning the visible phases owe
    # (#585 follow-up).  Same authority and threshold as PHASE_UNCONSTRAINED.
    support = model.phase_support(values) if significance is None else significance
    line_counts = model.phase_line_counts()
    modelled: dict[int, tuple[str, float]] = {}
    for ip in range(len(model.phases)):
        if line_counts[ip] == 0 or support[ip] < sigma:
            continue
        (w1, w2), = model._width_block(ip, values, [positions], 0.0)
        fw = np.asarray(model.peak_fwhm(w1, w2, tail=tail), dtype=np.float64)
        if np.all(np.isfinite(fw)):
            modelled[ip] = (structure.phases[ip].name, float(np.median(fw)))
    return refinement_width_diagnostics(measured, modelled)


def _rigid_body_unsupported(table: ParameterTable, esds: Mapping[str, float],
                            verb: str = "Refinement") -> list[Diagnostic]:
    """``RIGID_BODY_UNSUPPORTED``: a free body DOF that measured nothing.

    One finding per body, ``where`` its DOFs whose column had no gradient at
    all (``ParameterTable.unmeasured_free``, so the esd is absent from
    ``esds``, the table's ``stderr_physical``, rather than infinite).
    ``verb`` names the class whose ``hold`` the suggestion offers: a joint
    fit asks each pattern's table, through ``joint._rigid_body_once``
    (WP-2332).  The commonest cause is a body whose atoms the pattern cannot
    see in that direction: a turn that moves only zero-occupancy atoms, or one
    about an axis the template is symmetric under.  Every body atom row then
    carries no esd either, which the rows already say; this says which DOF
    did it.  A body a stage *held* (an absent phase, WP-1301) is
    ``PHASE_UNCONSTRAINED``'s, never this.

    The suggestion never steers into ``RIGID_BODY_PARTIAL_TURN`` (WP-1805):
    where holding just the blind DOFs would leave two free turn directions of
    three, it names the body's whole rotation to hold with them (every free
    column reaching it, another body's too where the turn is shared), asking
    :meth:`~rietx.params.vector.ParameterTable.free_turn_directions` what the
    hold would leave.
    """
    owner = table.body_dofs()
    # keyed by the body's base path, phases.<i>.rigid_bodies.<k>: a body's
    # name is unique in its phase, not across phases
    bases = table.body_dof_bases()
    free = set(table.free_paths)
    blind: dict[str, list[str]] = {}
    names: dict[str, str] = {}
    for path in (e.path for e in table.entries):
        if path in owner and path in free and esds.get(path) is None:
            names[bases[path]] = owner[path]
            blind.setdefault(bases[path], []).append(path)
    return [Diagnostic(
        level="warning", code="RIGID_BODY_UNSUPPORTED", where=paths,
        message=(f"Rigid body {names[bbase]!r}: {len(paths)} free degree(s) of "
                 f"freedom measured nothing ({', '.join(paths)})."),
        suggestion=_unsupported_body_advice(table, bbase, paths, verb))
        for bbase, paths in blind.items()]


def _body_dof_globs(bbase: str, table: ParameterTable | None = None) -> str:
    """One body's own DOFs as the globs advice names, for the body at ``bbase``
    alone rather than every body in every phase (WP-1951's follow-up); with
    ``table``, a Z body's internals too (WP-1814)."""
    zmatrix = (f", {bbase}.zmatrix.*"
               if table is not None and table.body_has_zmatrix(bbase) else "")
    return (f"{bbase}.origin.dof.*, {bbase}.rotation.*, "
            f"{bbase}.torsions.*.twist{zmatrix}")


def _unsupported_body_advice(table: ParameterTable, bbase: str,
                             paths: list[str], verb: str = "Refinement") -> str:
    """``RIGID_BODY_UNSUPPORTED``'s suggestion: hold what a stage will accept.

    Holding the blind DOFs alone, unless that leaves the body's turn free in
    some of its directions but neither one nor all, the shape a stage refuses
    (``ParameterTable.refuse_partial_turns``); then the whole turn with them.
    On a single fit a hold is the rotation's one refine setting (WP-2341), so
    a blind turn direction always names the whole turn there.  The whole turn
    is every free column reaching the body's rotation rows: a turn shared with
    another body (``RIGID_BODY_SHARED_TURN``, WP-2114) may be carried by that
    body's DOFs, which the body's own ``rotation.*`` glob would not hold.
    """
    _, free, k = table.free_turn_directions(without=paths)[bbase]
    one_setting = verb == "Refinement" and any(_ROTATION_PATH.match(p) for p in paths)
    if free in (0, 1, k) and not one_setting:
        return f"Hold them ({verb}.hold) and refit."
    own = f"{bbase}.rotation."
    turn = [c for c, reach in table.column_reach().items()
            if any(p.startswith(own) for p in reach)]
    whole = (f"{bbase}.rotation.*" if all(c.startswith(own) for c in turn)
             else ", ".join(turn))
    if one_setting:
        return (f"Hold them and the body's whole turn ({whole}) with "
                f"{verb}.hold, and refit: the turn's directions share one "
                "refine setting.")
    return (f"Hold them and the body's whole turn ({whole}) with "
            f"{verb}.hold, and refit: holding them alone would leave {free} "
            f"free turn directions of {k}, which a stage refuses "
            "(RIGID_BODY_PARTIAL_TURN).")


def _occupancy_flag_diagnostics(values: dict[str, float], moving: set[str],
                                structure: Structure,
                                esds: dict[str, float] | None = None
                                ) -> list[Diagnostic]:
    """``OCCUPANCY_ABOVE_ONE`` — a refined occupancy past a full site.

    ``Atom.occ`` is bounded at 0 and nowhere above since 1.10 (WP-2002, the B9
    ruling of 2026-10-19: "Unlimited occupancy is fine.  We can give a
    warning.").  An occupancy above 1 puts more scatterers on a site than the
    site holds.  It is still the right number when the occupancy is doing the
    work of site scattering: Mg declared on a mixed Fe-Mg site reads
    26/12 ≈ 2.2 at full Fe.  So this reports the number and gates nothing,
    the third kind of DESIGN.md § Rules, 1.  Full occupancy is 1 by
    definition, so the threshold is no choice.

    Only an occupancy the fit moved is judged: ``moving`` is the free paths
    and the ties that follow them (``ParameterTable.moving_paths``).  A held
    value is the caller's own statement, and judging it would repeat the
    declaration back on every fit.  Strictly above 1, so a site refined to
    exactly full is silent.

    An info record, never a warning (ruled 2026-10-20).  A full site refined
    freely lands above 1 by counting noise about half the time (measured on
    synthetic LaB6: true occupancy 1.0, refined 1.032 ± 0.025), so a warning
    fired on half of honest fits, and a significance gate would add a chosen
    number of esds.  The message states the distance in esds wherever
    ``esds`` holds one, so a reader can tell noise from a site that really
    scatters more than its declared species.
    """
    out: list[Diagnostic] = []
    for ip, phase in enumerate(structure.phases):
        for j, atom in enumerate(phase.atoms):
            path = f"phases.{ip}.atoms.{j}.occ"
            occ = values.get(path)
            if path not in moving or occ is None or not occ > 1.0:
                continue
            esd = (esds or {}).get(path)
            if esd is not None and esd > 0.0:
                how_far = (f"{occ:.4g} ± {esd:.2g}, {(occ - 1.0) / esd:.1f} esd "
                           f"above a full site")
            else:
                how_far = f"{occ:.4g}, more than a full site"
            out.append(Diagnostic(
                level="info", code="OCCUPANCY_ABOVE_ONE",
                where=[path], value=float(occ),
                message=(f"Phase {ip} ({phase.name}): atom {atom.label!r} "
                         f"({atom.species}) refined its occupancy to "
                         f"{how_far}."),
                suggestion=("This is expected when the occupancy refines the site "
                            "scattering of a mixed site declared as its lighter "
                            "species. Otherwise check the species, the site "
                            "multiplicity and the displacement parameter, which "
                            "competes with the occupancy for the same intensity."),
            ))
    return out


def _roughness_intensity_decrease(model: CompiledModel,
                                  values: dict[str, float]) -> float | None:
    """The largest fraction of intensity the surface-roughness correction
    removes at any reflection, or ``None`` where the model has none.

    Written as :attr:`RefinementResult.roughness_intensity_decrease`, and per pattern
    of a joint fit as :attr:`PatternResult.roughness_intensity_decrease`.  Until
    WP-2005 ``ROUGHNESS_UNCONSTRAINED`` compared it with 1 %, a limit of
    rietx's own; nothing here compares it with a bar.

    Read at the **reflection** positions, not over the 2θ grid.  Real data
    forced this (WP-0502): the IUCr round-robin patterns start at 5° 2θ but
    their first reflection is at 25-32°, and a grid-based fence happily
    reported a 27 % decrease that no modelled peak ever experienced.
    """
    if model.roughness is None or not model.n_points:
        return None
    positions = _reflection_bragg_angles(model, values)
    if not positions.size:
        return None
    return float(1.0 - np.min(np.asarray(
        model._roughness_factor(positions, values))))


def _roughness_regime_diagnostics(model: CompiledModel,
                                  values: dict[str, float]) -> list[Diagnostic]:
    """Fences on where the roughness models are meaningful (WP-0502).

    Three findings, all invisible in Rwp:

    ``ROUGHNESS_UNCONSTRAINED`` — a Suortti block ended exactly at one of its
    two off states, b = 0 or a = 1, and the esds beside it depend on which.  A
    correction that is small and not off is a number the reader weighs
    (:func:`_roughness_intensity_decrease`), never a finding (WP-2005).

    ``ROUGHNESS_OUTSIDE_REGIME`` — Pitschke only, and taken from that paper's
    own Eq (18): the derivation holds for sinθ ≥ τ, and below τ the
    "correction" *amplifies* intensity.  Reported rather than clamped, because
    clamping would put a kink in the residual (the frozen-per-stage smoothness
    invariant).

    ``ROUGHNESS_PAST_TURNOVER`` — the same model between τ and 2τ, where the
    depression turns back over: with u = τ/sinθ the correction depends on θ
    through u(1 − u), which peaks at u = ½.
    """
    if model.roughness is None or not model.n_points:
        return []
    import numpy as np

    base = "instrument.geometry.surface_roughness"
    # at the reflections, for the reason _roughness_intensity_decrease gives
    positions = _reflection_bragg_angles(model, values)
    if not positions.size:
        return []
    tt_min = float(np.min(positions))

    def drawn(tt: float) -> float:
        # the checks read Bragg angles; a message quotes the pattern's own axis,
        # which is where a reader looks and where a fit range is set
        return float(np.asarray(model.apparent_two_theta(np.array([tt]), values),
                                dtype=np.float64).reshape(-1)[0])

    out: list[Diagnostic] = []
    if model.roughness == "pitschke":
        tau = values[f"{base}.tau"]
        sin_min = float(np.sin(np.radians(0.5 * tt_min)))
        if tau > sin_min:
            out.append(Diagnostic(
                level="warning", code="ROUGHNESS_OUTSIDE_REGIME",
                where=[f"{base}.tau"],
                message=(f"Pitschke roughness tau={tau:.4f} exceeds "
                         f"sin(theta) = {sin_min:.4f} at the lowest fitted "
                         f"angle ({drawn(tt_min):.2f}° 2θ)."),
                suggestion="Restrict the fit to 2θ above "
                           f"{drawn(2 * np.degrees(np.arcsin(min(tau, 1.0)))):.1f}°, or "
                           "switch to kind='suortti'.",
            ))
        elif tau > 0.5 * sin_min:
            out.append(Diagnostic(
                level="info", code="ROUGHNESS_PAST_TURNOVER",
                where=[f"{base}.tau"],
                message=(f"Pitschke roughness is past its turnover at the low "
                         f"end of the fit (tau={tau:.4f} vs sin(theta)="
                         f"{sin_min:.4f} at {drawn(tt_min):.2f}° 2θ)."),
            ))

    if model.roughness == "suortti" and (values[f"{base}.b"] == 0.0
                                         or values[f"{base}.a"] == 1.0):
        # Suortti's form is the identity at b = 0 and at a = 1, and the esds
        # the fit quotes depend on which the solver stopped at: b's column is
        # zero at a = 1, a's at b = 0.  Measured on the CPD round robin, the
        # scale's and Biso's esds differ ×1.1 to ×4.4 between the two at one
        # set of values (WP-2002, fifth round's Q4).  Said rather than
        # canonicalised: the case is rare, and dropping the block, which this
        # warning already asks for, gives one reading whichever way it ended.
        at = "b = 0" if values[f"{base}.b"] == 0.0 else "a = 1"
        out.append(Diagnostic(
            level="warning", code="ROUGHNESS_UNCONSTRAINED",
            where=[f"{base}.{n}" for n in ("a", "b") if f"{base}.{n}" in values],
            message=(f"The surface roughness ended switched off at {at}, one "
                     "of the Suortti form's two off states (b = 0, or a = 1), "
                     "and the esds of the scale and Biso depend on which one."),
            suggestion=("Drop the roughness block. Without it the esds no "
                        "longer depend on where the correction switched off."),
        ))
    return out


#: how many stale pairs a ``RESTRAINT_PAIRS_STALE`` message spells out; the
#: count is always given in full
RESTRAINT_PAIRS_STALE_LISTED = 5


def _anti_bump_start_phases(structure: Structure, mode: str) -> list:
    """Per phase, a copy of it as the run starts (``None`` where nothing is searched).

    A copy rather than its contacts inside r₀: those cost a whole pair search,
    23 ms a call on paracetamol (20 atoms, P2₁/n), and the two a run makes were
    12 % of a 0.40 s scale-and-background fit of it.  A run that moves no
    coordinate and no cell length or angle cannot bring a contact inside r₀,
    so the search waits for the end of the run and is made only where the
    geometry moved.
    """
    from .schemas.structure import AntiBumpRestraint

    if mode != "rietveld":
        return [None] * len(structure.phases)
    return [ph.model_copy(deep=True)
            if any(isinstance(r, AntiBumpRestraint) for r in ph.restraints) else None
            for ph in structure.phases]


def _contact_geometry(phase) -> tuple:
    """Everything a phase's contacts are measured from that a fit can move."""
    return (tuple((a.x.value, a.y.value, a.z.value) for a in phase.atoms),
            phase.cell.lengths_angles())


def _restraint_pairs_stale_diagnostics(structure: Structure,
                                       since: list) -> list[Diagnostic]:
    """``RESTRAINT_PAIRS_STALE`` — a contact inside r₀ that no row restrains.

    The anti-bump pair list is built by the caller, once, so the plan's row
    count never moves (WP-1809's handover); the cost is that a pair which
    drifts inside its minimum from outside the list is not restrained.  At
    plan end each phase with an anti-bump row is searched at the answer's
    coordinates (:func:`rietx.model.restraints.stale_anti_bump_pairs`), and
    one warning per phase names what it found, closest-inside first.
    ``since`` is each phase as the run *started* (:func:`_anti_bump_start_phases`),
    whose contacts inside r₀
    (:func:`~rietx.model.restraints.anti_bump_contact_keys`) are the caller's:
    the list does not remember what it was built from, so a contact already
    inside r₀ then — a bond the caller left out of the list — is theirs and
    never named, which makes "entered" true.  A phase whose coordinates and
    cell are bit-for-bit where they started has the same contacts, so none
    entered and neither search runs.  ``run_stage`` runs it too, one stage's
    start being its own ``since``.
    """
    from .model.restraints import anti_bump_contact_keys, stale_anti_bump_pairs

    out: list[Diagnostic] = []
    for phase, start in zip(structure.phases, since, strict=True):
        if start is None or _contact_geometry(start) == _contact_geometry(phase):
            continue
        stale = stale_anti_bump_pairs(phase, since=anti_bump_contact_keys(start))
        if not stale:
            continue
        lab = [a.label for a in phase.atoms]
        shown = "; ".join(f"{lab[i]}–{lab[j]} {d:.3f} Å (r₀ {r0:.3g})"
                          for i, j, d, r0 in stale[:RESTRAINT_PAIRS_STALE_LISTED])
        more = len(stale) - RESTRAINT_PAIRS_STALE_LISTED
        out.append(Diagnostic(
            level="warning", code="RESTRAINT_PAIRS_STALE",
            where=sorted({f"{phase.name} {lab[k]}" for i, j, _, _ in stale
                          for k in (i, j)}),
            value=float(len(stale)),
            message=(f"phase {phase.name!r}: {len(stale)} contact(s) came inside "
                     f"their anti-bump minimum during the run and have no row "
                     f"in the pair list: "
                     f"{shown}" + (f"; and {more} more" if more > 0 else "")),
            suggestion="rebuild the list with anti_bump_restraints from these "
                       "coordinates (or with a wider margin) and refit; or, if "
                       "the contact is real, lower that species pair's minimum "
                       "distance"))
    return out


def _linear_stale_diagnostics(structure: Structure, values: dict) -> list[Diagnostic]:
    """A ``LinearRestraint`` whose coefficients the fit made stale (WP-1942).

    ``elemental_ratio_restraint`` reads each phase's occupancies once and
    records them with the row (``occupancies``), so a fit whose occupancies
    now differ from those, whichever stage moved them or whichever pattern
    of a series carried them in, was held to a row computed for another
    composition.  Read off the values, never off the stage's free set, which
    sees only the last stage.  A tied occupancy comes back from the table as
    1 - 0.9 = 0.09999999999999998 where the row recorded 0.1, so "differ" is
    past float rounding.  A row of weight 0 held nothing and is left out.
    Nothing is changed; the finding says so, once per row, naming each
    occupancy with its declared and current value.
    """
    out: list[Diagnostic] = []
    for k, r in enumerate(structure.restraints):
        if not r.weight > 0.0:
            continue
        moved = sorted(p for p, v in r.occupancies.items()
                       if p in values and not math.isclose(
                           float(values[p]), v, rel_tol=1e-12, abs_tol=1e-12))
        if not moved:
            continue
        name = f"restraints.{k}" + (f" ({r.label})" if r.label else "")
        out.append(Diagnostic(
            level="warning", code="LINEAR_RESTRAINT_STALE",
            where=[f"restraints.{k}", *moved],
            message=(f"The linear restraint {name} has coefficients computed from "
                     f"occupancies that have since moved ("
                     + ", ".join(f"{p} {r.occupancies[p]:.4g} -> {float(values[p]):.4g}"
                                 for p in moved)
                     + "), so the fit was held to a row for the occupancies it was "
                       "declared at."),
            suggestion=("Rebuild the row with elemental_ratio_restraint from the "
                        "refined occupancies and refit, or hold those occupancies "
                        "in the stages the row is on."),
        ))
    return out


def _body_contacts_unchecked_diagnostics(structure: Structure,
                                          since: list) -> list[Diagnostic]:
    """``RESTRAINT_BODY_CONTACTS_UNCHECKED`` — a torsion turned inside a body
    whose own contacts the anti-bump checks do not search (WP-2144, #1507).

    The anti-bump builder skips two atoms of one rigid body in the body's own
    molecule (:func:`rietx.model.restraints.body_molecules`) by default, and :func:`_restraint_pairs_stale_diagnostics` skips
    them always, so a torsion that folds the molecule onto itself is
    restrained only by a row the caller wrote for that pair, and is never
    named.  One warning per body with a torsion whose ``angle`` moved during
    the run, in a phase with an anti-bump row; the message counts the rows
    the list holds inside the body
    (:func:`rietx.model.restraints.body_own_rows`).  ``since`` is each phase
    as the run started (:func:`_anti_bump_start_phases`), so a phase without
    an anti-bump row is never searched, and a torsion that did not move
    cannot have folded anything the caller did not start from.
    """
    from .model.restraints import body_own_rows
    from .params.bodies import wrap_degrees

    out: list[Diagnostic] = []
    for phase, start in zip(structure.phases, since, strict=True):
        if start is None:
            continue
        # wrapped on both sides: write-back stores every torsion's angle
        # wrapped, held or not, so a declared −180 comes back 180 unturned
        before = {b.name: {t.name: wrap_degrees(t.angle) for t in b.torsions}
                  for b in start.rigid_bodies}
        turned_in: dict[str, list] = {}
        for body in phase.rigid_bodies:
            was = before.get(body.name, {})
            moved = [(t.name, was[t.name], t.angle) for t in body.torsions
                     if t.name in was and wrap_degrees(t.angle) != was[t.name]]
            if moved:
                turned_in[body.name] = moved
        # the row count reads every row's image, so it runs only where a
        # torsion turned
        if not turned_in:
            continue
        for name, rows in body_own_rows(phase).items():
            if name not in turned_in:
                continue
            body = next(b for b in phase.rigid_bodies if b.name == name)
            moved = turned_in[name]
            turned = ", ".join(f"{t} {a:.1f}° → {b:.1f}°" for t, a, b in moved)
            held = ("the anti-bump list has no row between two atoms of the "
                    "body's own molecule" if rows == 0 else
                    f"the anti-bump list holds {rows} row(s) inside the body's "
                    "own molecule and the end-of-run search skips its other "
                    "pairs")
            out.append(Diagnostic(
                level="warning", code="RESTRAINT_BODY_CONTACTS_UNCHECKED",
                where=[f"{phase.name} {label}" for label in body.atoms],
                value=float(len(moved)),
                message=(f"phase {phase.name!r}, rigid body {name!r}: "
                         f"{len(moved)} torsion(s) turned during the run "
                         f"({turned}), and {held}, so contacts inside the "
                         "molecule are not checked."),
                suggestion=("read the distances between the body's own atoms "
                            "in result.geometry.distances, bonds included (a "
                            "folded pair can be short enough to be listed as a "
                            "bond); where a torsion brought "
                            "two of its atoms closer than you allow, add an "
                            "AntiBumpRestraint row for that pair with its own "
                            "minimum, or restrain or hold the torsion; a floor "
                            "on a torsion's own two ends pushes it towards anti")))
    return out


def _pawley_label(pb, model: CompiledModel, structure: Structure, col: int) -> str:
    """A Pawley column's label: ``phase (h k l)``, or its merged members
    joined, ``phase (3 3 3)+(5 1 1)`` (WP-2315)."""
    members = pb.column_members(col)
    ip = members[0][0]
    refl = model.phases[ip].reflections
    hkl = "+".join(reflection_label(refl.hklm[k]) for _ip, k in members)
    return f"{structure.phases[ip].name} {hkl}"


def _tie_refusal_text(path: str, refused: tuple[str, str]) -> str:
    """The reason a recorded tie is dropped, from ``tie_source_refusal``.

    One sentence for ``_apply_ties`` and ``replay``.  A source resting on a
    fixed row through its own tie is not itself fixed, so it is named as what
    it is.
    """
    src, what = refused
    if what in ("locked row", "derived row"):
        return f"{path} (source {src} now structurally fixed)"
    return f"{path} (source {src} is now a {what})"


def replay(tree: RefinementTree, node_id: str, data: PatternData) -> RefinementResult:
    """Recompute the curves and statistics of a recorded node.

    The model is compiled fresh at the node's own parameter values, so the
    statistics returned here can differ marginally from
    ``node.metrics.statistics``, which the optimiser measured on a model
    frozen at the values its stage *started* from.  See :class:`NodeMetrics`.

    Strictly evaluate-only: it never calls ``lebail_update``, which mutates
    the extracted intensities in place — inspecting a checkpoint must not
    change it.
    """
    return _replay_parts(tree, node_id, data)[0]


def _replay_parts(tree: RefinementTree, node_id: str, data: PatternData, *,
                  esds: Literal["recorded", "all"] | None = None,
                  ) -> tuple[RefinementResult, CompiledModel, ParameterTable,
                             StepCovariance | None, list[str]]:
    """:func:`replay`'s answer with the model it compiled, which
    :meth:`Refinement._recompute_answer` keeps for the report.

    ``esds="recorded"`` puts the step's own esd on each row.  ``"all"`` computes
    the covariance again too (WP-1990), so every esd built from it is there,
    screens the same Jacobian for ``identifiability``, and returns the covariance
    last; ``None`` where it was not asked for or not measured."""
    node = tree[node_id]
    expected = tree.header.data_fingerprint
    if expected:
        actual = fingerprint(data.x(), data.intensity)
        if actual != expected:
            raise ValueError(
                f"pattern does not match this history: fingerprint {actual[:8]} "
                f"but the tree was recorded against {expected[:8]}")

    state = node.state
    twins: list[Diagnostic] = []
    structure = merge_site_twins(state.structure.model_copy(deep=True),
                                 diagnostics=twins)
    moves = numbering_moves(state.structure, structure)
    if moves:
        state = state.model_copy(deep=True)
        carry_state_constraints(state, moves, twins)
    instrument = state.instrument.model_copy(deep=True)
    # the recorded instrument against this pattern, before anything is
    # compiled: a bank's history replays a flight time, a scan's an angle
    require_matched_axis(data, "replay()", instrument=instrument)
    require_intensity_basis(data, "replay()")
    require_counts(data, "replay()", two_theta_limits=state.two_theta_limits)
    table = ParameterTable(structure, instrument)
    for name, prm in state.variables.items():
        # ``Refinement._declare_variables`` one rank down, and for its reason:
        # a named variable (WP-1119) has no model field, so a table rebuilt
        # from the structure and instrument alone does not have it — and a tie
        # the node recorded against one would then raise "tie references
        # unknown parameter".  Declared *before* the ties, exactly as
        # ``_prepare_table`` does it.
        table.add_parameter(f"{VAR_PREFIX}{name}", prm.value, vary=prm.vary,
                            lo=prm.min, hi=prm.max, unit=prm.unit)
    table.set_vary(["*"], False)
    applied_ties: dict = {}
    dropped: list[str] = []
    for path, spec in state.ties.items():
        # the user constraints the node was recorded under: without them the
        # replayed model has a different parameter count from the one whose
        # statistics this call exists to reproduce (WP-1070)
        if spec.expression is not None:
            continue  # a formula has no terms; declared after the rebase, below
        tie = AffineTie(terms=tuple((p, float(c)) for p, c in spec.terms),
                        const=float(spec.const))
        # A node recorded before WP-1804 can hold a tie whose source a later
        # model edit locked.  ``_apply_ties`` drops it (and ``checkout`` with
        # it); ``set_tie`` would raise, so replay and checkout would disagree
        # about one node.  The flattened tie had an empty C row — never a
        # column — so skipping it changes no count, value or statistic.
        refused = table.tie_source_refusal(tie)
        if refused is not None:
            dropped.append(_tie_refusal_text(path, refused))
            continue
        table.set_tie(path, tie)
        applied_ties[path] = spec
    # and the anchors, for ``_apply_ties``' reason (WP-1432): this table is
    # built from the node's *own* structure, whose coordinates already carry
    # whatever the recorded tie displaced them by.  Un-rebased, replay
    # answered for a model one displacement further on than the node it was
    # asked about — 0.2174 against the recorded 0.2084 — and nothing in the
    # answer said so.
    table.rebase_anchored_dofs(applied_ties)
    # formula ties last, in register order, as ``_apply_ties`` declares them
    # (WP-2118); read as affine rows they would set each target to 0
    for path, spec in state.ties.items():
        if spec.expression is None:
            continue
        try:
            _add_formula(table, path, spec.expression)
        except ValueError as exc:
            dropped.append(f"{path} ({exc})")
    if dropped:
        warnings.warn(
            f"{len(dropped)} user tie(s) recorded on this node no longer apply "
            f"to its model and were dropped: {'; '.join(dropped)}.",
            UserWarning, stacklevel=3)  # past replay(), at its caller
    table.refresh_ties()
    # one call, as ``Refinement._prepare_table`` restores (WP-2355): a call
    # per path rebuilt the table once per free path
    if state.free_paths:
        table.set_vary(list(state.free_paths), True)

    # the compile settings the stage ran at, which the node records: its
    # windows (a closing stage's area fraction, WP-2002, the sixth round's Q1
    # and Q2, and a declared capture slack) and its c_w.  At the defaults the
    # curve would be a different model from the one the stage solved.  Every
    # other kind of node carries the defaults.
    action = node.action
    model = _compile_for(structure, instrument, data, mode=state.mode,
                         limits=state.two_theta_limits,
                         moving_paths=set(table.moving_paths),
                         restraint_weight_scale=action.restraint_weight_scale,
                         window_slack=action.window_slack_deg,
                         window_area_tol=recorded_window_tol(action.window_area_tol),
                         movement_slack=action.movement_slack,
                         # a coarse stage's node is re-measured on the windows
                         # it ran on, not on the answer tolerance's (issue #193)
                         lorentz_window_tol=action.lorentz_window_tol)
    if state.reflections:
        # _restore_lebail skips a phase fitted from its structure (WP-2321)
        _restore_lebail(state.reflections, model)

    measured = record = significance = None
    # the model the step's solve ran on, where it can be compiled again: what
    # its esds and σ were read off, and a Pawley result's own curve
    solved = model
    if esds and (esds == "all" or model.pawley is not None
                 or getattr(instrument.background, "fixed_sigma", None) is not None):
        solved = _solved_model(tree, node, data, table) or model
        if model.pawley is not None:
            model = solved
        # as _final_compile: a result divides by its solve's σ
        model.sigma = solved.sigma
    if esds:
        record, significance, measured = _step_record(
            node, solved, table, covariance=esds == "all")
        model.origin = solved.origin
        earlier, began = _earlier_records(tree, node)
    if esds and model.pawley is not None:
        # each intensity's esd is on the step already
        model.pawley.stderr = _recorded_pawley_stderr(state.reflections, model)
    theta = table.x0() if measured is None else measured.theta
    again: list[Diagnostic] = []
    absorption: dict = {}
    if record is not None:
        # what the runners add beside a stage's own findings.  A code the node
        # carries is the fit's reading, taken on the model it solved
        said = {d.code for d in node.diagnostics}
        # an absorption no table could estimate, which the runner was told of
        # when the refinement was built (``_resolve_specimen_absorption``)
        source, skipped = _resolve_specimen_absorption(
            structure, instrument.model_copy(deep=True))
        if skipped is not None:
            absorption = {"mu_r_source": source, "mu_r_skipped": skipped}
        again = [d for d in (
            _model_diagnostics(structure, instrument, state.mode)
            + _answer_diagnostics(model, table, structure, [*earlier, record],
                                  origins=[(record.name, model.origin)],
                                  since=_anti_bump_start_phases(
                                      began.state.structure, state.mode)))
                 if d.code not in said]
    result = _build_result(
        model, table, theta, mode=state.mode,
        **({} if measured is None else
           {"stderr_internal": measured.stderr, "correlation": measured.correlation,
            "discarded": measured.subspace, "esd_inflation": measured.esd_inflation,
            "background_esd": measured.background_esd}),
        status=node.metrics.status or "converged",
        stage_results=[] if record is None else [record],
        diagnostics=twins + list(node.diagnostics) + again, structure=structure,
        significance=significance, **absorption,
        declared_wavelengths=_step_declared_wavelengths(tree, node) if esds else None,
        # ``PHASE_UNCONSTRAINED`` read against the threshold the stage ran
        # at, or the default where the node is not a stage (WP-2002, B1)
        phase_support_sigma=node.action.phase_support_sigma,
        held_scales=set(node.metrics.held_scale_phases))
    if esds:
        # each row's esd is the one the fit recorded, whatever the recomputed
        # covariance can say of two rows; a runaway cell's stays withheld
        withheld = _cell_runaway_withheld(table, (
            p for d in node.diagnostics if d.code == "CELL_RUNAWAY" for p in d.where))
        for row in result.parameters:
            row.stderr = (None if row.path in withheld
                          else node.metrics.stderr.get(row.path))
            # the factor is this solve's only where every esd is
            row.stderr_uncorrected = _uncorrected(
                row.stderr, None if measured is None or measured.withheld
                else measured.esd_inflation)
        _bounds_from_step(result, model, table, node)
        # the record holds only what the step can answer, and a list of its own
        # that no step can fill would read as "none"
        result.stages = None
        result.fit_range = _step_fit_range(node, data, model, table, theta,
                                           result, structure)
    if measured is not None:
        # which parameters stand in for each other, off the same Jacobian and
        # through the screens a solve's own is read by.  No step stores it
        guard = GuardReport()
        measure_screens(guard, table, measured, solved, scan_exchangeability=True,
                        absent=measured.withheld)
        result.identifiability = _identifiability(guard)
    result.node_id = node.id
    result.tree_id = tree.header.tree_id
    return result, model, table, measured, [] if record is None else [
        *record.held, *record.cell_reset]


def _solved_model(tree: RefinementTree, node: HistoryNode, data: PatternData,
                  table: ParameterTable) -> CompiledModel | None:
    """The model a step's stage solved on, compiled again, or ``None`` (WP-1990).

    A stage freezes its windows and node counts at the values it starts from,
    which are its parent step's, and a Le Bail stage divides the intensities
    there before it solves.  The step's recorded R_wp and R_exp say
    whether this is that model: a stage that seeded a value, or was solved
    twice from values between, started somewhere no step holds.
    """
    if node.parent is None or node.action.kind != "stage":
        return None
    began, action, state = tree[node.parent].state, node.action, node.state
    then = node.metrics.statistics
    if then is None or len(began.structure.phases) != len(state.structure.phases):
        return None
    try:
        model = _compile_for(
            began.structure.model_copy(deep=True),
            began.instrument.model_copy(deep=True), data, mode=state.mode,
            limits=state.two_theta_limits, moving_paths=set(table.moving_paths),
            restraint_weight_scale=action.restraint_weight_scale,
            window_slack=action.window_slack_deg,
            window_area_tol=recorded_window_tol(action.window_area_tol),
            movement_slack=action.movement_slack,
            lorentz_window_tol=action.lorentz_window_tol)
        flat = {id(cp): None if cp.hkl_intensity is None else cp.hkl_intensity.copy()
                for cp in model.phases}
        if state.reflections:
            _restore_lebail(state.reflections, model)
        values = table.decode(table.x0())
        now = compute_statistics(model.y_obs, model.evaluate(values), model.sigma,
                                 n_free=then.n_free_parameters or 0)
    except (ValueError, KeyError, IndexError):
        return None     # values the parent cannot compile at under these flags
    if not (_fits_the_step(node, model)
            and math.isclose(now.rwp, then.rwp, rel_tol=1e-9)):
        return None
    if state.mode == "lebail":
        # the stage divided the intensities once before its solve and once
        # after, and a step keeps the second: the solve's are the first
        for cp in model.phases:
            if cp.hkl_intensity is not None:
                cp.hkl_intensity = flat[id(cp)]
        _restore_lebail(began.reflections, model)
        start = ParameterTable(began.structure, began.instrument)
        model.lebail_update(start.decode(start.x0()), n_cycles=action.lebail_cycles,
                            tol=action.lebail_tol)
    return model


#: A path no hold but the unseen phase's takes, given the phase's index: the
#: scale–B hold takes displacements, the twin hold widths, the third moments.
_SUPPORT_HELD_ALONE = re.compile(r"phases\.(\d+)\.(?:cell|atoms\.\d+\.dof)\.")


def _step_record(node: HistoryNode, model: CompiledModel, table: ParameterTable, *,
                 covariance: bool) -> tuple[StageResult, np.ndarray | None,
                                            StepCovariance | None]:
    """A fitted step's stage record, read off its node, with each phase's
    significance and the step's covariance (WP-1990).

    :func:`_build_result` and :func:`_answer_diagnostics` read a stage record,
    and a node keeps only part of one.  **What the stage held** is found again:
    the node's free set is the declared one and its esds are the solve's, so a
    free column with no esd was held, or measured nothing.  Each hold's own test
    is asked of those columns at the stored values, the cheap ones first.  One no
    test names was held where the esds agree only with it fixed
    (:func:`~.optimize.step_covariance.covariance_at`), and otherwise it stays
    free, a row with no esd.  ``table`` comes back holding what the stage held.

    A field the node cannot answer (the iterations' account, what the stage
    seeded, why it stopped) keeps its default here, so this record never
    reaches a caller: ``RefinementResult.stages`` is ``None`` on a drawn step.

    ``covariance=False`` takes no Jacobian unless a column is still unexplained
    or a phase no stage scaled reads as unseen, where the screen cannot say.
    """
    from .optimize.step_covariance import covariance_at

    m, action = node.metrics, node.action
    sigma = action.phase_support_sigma
    report_sigma = _reported_support_sigma(sigma)
    rietveld = model.mode == "rietveld"
    missing = [p for p in table.free_paths if p not in m.stderr] if m.stderr else []
    reach = _reach_beyond_self(table, missing)
    moving = set(table.moving_paths)
    unscaled = rietveld and any(f"phases.{ip}.scale" not in moving
                                for ip in range(len(model.phases)))
    support = (np.array(model.phase_support(table.decode(table.x0())), dtype=np.float64)
               if rietveld and (missing or unscaled) else None)

    def of_unseen(z: np.ndarray) -> list[str]:
        # the support hold's own question, asked with every candidate free
        named = _unsupported_phase_paths(model, table, z, sigma=sigma,
                                         at_answer=True, tried=missing)
        return [p for p in named if p in left]

    left = set(missing)
    by_phase: list[str] = []
    ridge: dict[int, float] = {}
    twins: dict[str, list[str]] = {}
    axes: dict[str, list[float]] = {}
    other: list[str] = []
    cell_reset = [p for d in node.diagnostics if d.code == "CELL_RUNAWAY"
                  for p in d.where if p in left]
    left.difference_update(cell_reset)
    if left and rietveld:
        by_phase = [p for p in missing if p in left and any(
            q == f"phases.{ip}.scale" for ip in m.held_scale_phases
            for q in (p, *reach.get(p, ())))]
        by_phase += [p for p in of_unseen(support) if p not in by_phase]
        left.difference_update(by_phase)
    if left:
        table.set_vary(by_phase, False)
        unseen = ({ip for ip, z in enumerate(support) if z < report_sigma}
                  if rietveld else set())
        if rietveld:
            columns, _, separation = _hold_scale_b_ridges(model, table)
            if columns and left.issuperset(columns):
                other += columns
                ridge = separation
        _, _, beside = _hold_width_twins(table, unseen)
        twins = {p: q for p, q in beside.items() if p in left}
        other += twins
        angles = [p for p in left if any(
            _MOMENT_DOF.match(q) for q in (p, *reach.get(p, ())))]
        if angles:
            flat, found = _flat_moment_scan(model, table, angles)
            other += flat
            frames = table.moment_frames()
            axes = {_site(b): _axis_in_crystal_axes(a, frames[_site(b)])
                    for b, a in found.items() if _azimuth_column(table, b) in flat}
        left.difference_update(other)
        table.set_vary(missing, True)
    table.set_vary([*by_phase, *other, *cell_reset], False)
    measured = (covariance_at(model, table, m.stderr, m.statistics)
                if covariance else None)
    left.intersection_update(table.free_paths)
    fixed = [p for p in missing if p not in {*by_phase, *other, *cell_reset, *left}]
    asked = rietveld and (covariance or bool(left) or unscaled and any(
        z < report_sigma and f"phases.{ip}.scale" not in moving
        for ip, z in enumerate(support)))
    if asked:
        # the reading a hold is decided on: the held columns freed, marginal
        trial = [p for p in missing if p in left]
        table.set_vary(trial, False)
        at_answer = SimpleNamespace(
            theta=table.x0(),
            jac=None if measured is None or trial else measured.jac,
            moment_angle_tests=None if measured is None else measured.moment_angle_tests)
        support = _answer_significance(
            model, table, at_answer, [*by_phase, *fixed, *trial], reach, "numpy",
            sigma=report_sigma)
        if measured is None and trial:
            # no covariance to say whether they were held, so the test decides
            table.set_vary(missing, True)
            late = of_unseen(support)
            by_phase += late
            left.difference_update(late)
            table.set_vary([*by_phase, *other, *cell_reset], False)
        else:
            table.set_vary(trial, True)
        # the support hold is the only one that takes a cell or a coordinate, so
        # a phase whose own was held read under the threshold.  The fit quotes
        # that reading, and at these values the phase can read over it (a second
        # solve moved the rest).  What the step knows of it is the bound.
        for p in fixed:
            for q in (p, *reach.get(p, ())):
                if named := _SUPPORT_HELD_ALONE.match(q):
                    ip = int(named[1])
                    support[ip] = min(support[ip], np.nextafter(report_sigma, 0.0))
    held = [*by_phase, *other, *fixed]
    record = StageResult(
        name=action.name, status=m.status or "converged",
        n_iterations=m.n_iterations, cost_initial=m.cost_initial or 0.0,
        cost_final=m.cost_final or 0.0,
        freed=list(table.free_paths), held=held,
        held_reach={p: reach[p] for p in held if p in reach},
        cell_reset=cell_reset, scale_b_held=ridge, width_twins_held=twins,
        moment_flat_axes=axes, window_loss=m.window_loss,
        blocked_by_hold=[p for p in table.origin_holds if any(
            fnmatch.fnmatchcase(p, g) for g in action.turn_on)],
        moment_angle_tests=None if measured is None else measured.moment_angle_tests)
    return record, support if asked else None, measured


def _earlier_records(tree: RefinementTree, node: HistoryNode
                     ) -> tuple[list[StageResult], HistoryNode]:
    """The stages behind a step, for a finding that names where a value came
    from: each one's name and the parameters it measured, oldest first, back to
    the last step that wrote a value or replaced the model, which is returned
    too."""
    out: list[StageResult] = []
    while node.parent is not None and node.action.kind not in (
            "root", "set_value", "edit_model", "merge"):
        node = tree[node.parent]
        if node.action.kind == "stage":
            out.append(StageResult(
                name=node.action.name, status=node.metrics.status or "converged",
                n_iterations=node.metrics.n_iterations, cost_initial=0.0,
                cost_final=0.0, freed=list(node.metrics.stderr)))
    return out[::-1], node


def _step_declared_wavelengths(tree: RefinementTree, node: HistoryNode) -> list[float] | None:
    """The λ a step's refined one is compared with: the instrument's where this
    history began or was last given one.  ``None`` past a merge."""
    while node.parent is not None and node.action.kind != "edit_model":
        if node.action.kind == "merge":
            return None
        node = tree[node.parent]
    return _declared_wavelengths(node.state.instrument)


def _y_refined_in(tree: RefinementTree, node_id: str) -> bool | None:
    """:meth:`Refinement._instrument_y_refined`, read off the history: whether
    a stage refined the Y the step holds.  ``None`` past a merge."""
    def y_of(n: HistoryNode) -> float | None:
        return getattr(getattr(n.state.instrument.profile, "y", None), "value", None)

    node = tree[node_id]
    while y_of(node) is not None:
        before = None if node.parent is None else tree[node.parent]
        moved = before is not None and y_of(before) != y_of(node)
        if node.action.kind == "merge":
            return None
        if node.action.kind == "stage" and (moved or INSTRUMENT_Y in node.metrics.stderr):
            return True
        if moved or before is None:
            break
        node = before
    return False


def _bounds_from_step(result: RefinementResult, model: CompiledModel,
                      table: ParameterTable, node: HistoryNode) -> None:
    """``at_bound`` and the fractions' conditions, off the step's own findings.

    The step's ``BOUND_HIT`` and ``FLOOR_HIT`` rows are its stage's bound test
    (``_refined_rows``), so a free row none of them names was tested and clear.
    A column an inequality row reaches (U, V and W under Γ_G² ≥ 0) is ``None``
    instead: whether that row held it is the solver's own record
    (``staged.row_findings``), and no node keeps it.
    A free column with no esd that no hold explains was held, or measured
    nothing: a fraction of its phase then names no conditions, since the list
    could miss it.
    """
    if node.action.kind != "stage":
        return
    hit = {p for d in node.diagnostics if d.code in ("BOUND_HIT", "FLOOR_HIT")
           for p in d.where}
    free = set(table.free_paths)
    rows = model_inequalities(model, table, table.x0())
    clear = {p for c, p in enumerate(table.free_paths)
             if not any(np.any(block.T[:, c]) for block in rows)}
    for row in result.parameters:
        row.at_bound = True if row.path in hit else False if row.path in clear else None
    if result.qpa is None:
        return
    unknown = [p for p in free if p not in node.metrics.stderr]
    for ip in _phases_reached(unknown, table.column_reach()) if unknown else ():
        result.qpa.phases[ip].conditional_on = None


def _fits_the_step(node: HistoryNode, model: CompiledModel) -> bool:
    """Whether ``model`` was compiled on the channels the step's fit counted.

    A node records no excluded region, and the project's may have changed since.
    R_exp is √((N − P)/Σwy²), so the step's own gives Σwy² over the channels it
    fitted, and another set of channels gives another sum.  Compared to rounding.
    A swap of as many channels that counted zero is the one change it cannot see.
    """
    then = node.metrics.statistics
    if then is None or then.n_points != model.n_points:
        return False
    swyo2 = float(np.sum((model.y_obs / model.sigma) ** 2))
    dof = max(then.n_points - (then.n_free_parameters or 0), 1)
    return math.isclose(dof / then.rexp ** 2, swyo2, rel_tol=1e-9)


def _step_fit_range(node: HistoryNode, data: PatternData, model: CompiledModel,
                    table: ParameterTable, theta: np.ndarray,
                    result: RefinementResult, structure: Structure) -> FitRange | None:
    """The step's ``fit_range``, where this compile fits the channels the step did."""
    if not _fits_the_step(node, model):
        return None
    return _fit_range(data, node.state.two_theta_limits, model, table.decode(theta),
                      result, structure)


def _fit_range(data: PatternData, two_theta_limits: tuple[float, float] | None,
               model: CompiledModel, values: dict[str, float],
               result: RefinementResult, structure: Structure) -> FitRange | None:
    """Which part of ``data`` ``result`` fitted, and what lies outside each cut
    (WP-2075).  A result has only its fitted channels and ``report()`` no
    pattern, so only a caller that holds the whole pattern can say a cut
    happened."""
    from .report.fit_range import (
        describe_outside,
        fit_range_record,
        model_reflections,
    )

    if data.two_theta is None:
        # a time-of-flight bank's cuts are in microseconds, and the record
        # is in 2θ degrees (``FitRange``): unmeasured is ``None``, never a
        # figure on the wrong axis
        return None
    fit_range = fit_range_record(data, two_theta_limits)
    if fit_range.outside:
        fit_range = describe_outside(
            fit_range, data, two_theta_limits, result.y_background,
            model_reflections(model, values, [p.name for p in structure.phases]),
            model.generation_window(values))
    return fit_range


def estimate_mu_r(structure: Structure, instrument: Instrument) -> float | None:
    """Starting µR for a packed capillary, from composition and geometry.

    Combines each phase's linear attenuation coefficient — McMaster tables
    (:mod:`rietx.crystallography.attenuation`) on an X-ray source, Sears
    (1992) cross-sections (:mod:`rietx.crystallography.neutron`) on a
    constant-wavelength neutron one — into a volume-fraction-weighted bulk µ,
    scales it by ``Geometry.packing_fraction`` — voids do not absorb — and
    multiplies by ``Geometry.capillary_radius_mm``.

    Returns ``None`` rather than raising when µ is unavailable (a wavelength
    whose tabulation interval straddles an absorption edge, an element outside
    the compilation, an energy outside 2-120 keV; on neutrons, a species the
    Sears table lacks or a resonant absorber — Cd, Sm, Eu, Gd, Yb — refused at
    every wavelength) or when the geometry carries no capillary radius.  Use
    it to *populate* ``Geometry.mu_r``; a refinement will do the same thing
    itself at compile time if ``mu_r`` is left ``None``.

    ``None`` on a source kind with no table (time-of-flight among them) —
    each radiation's attenuation is its own quantity
    (:data:`_NO_ATTENUATION_TABLE_ESTIMATE` has the physics).  Returning a
    number from another radiation's table would be worse than returning
    nothing: the caller asked for a starting µR and would have no way to tell
    that it came from the wrong radiation.

    µR is not refinable, deliberately — see :mod:`rietx.model.absorption`.
    """
    geom = instrument.geometry
    if geom.kind != "debye_scherrer" or geom.capillary_radius_mm is None:
        return None
    if not _has_attenuation_table(instrument):
        return None
    table = ParameterTable(structure, instrument)
    mu_r, _ = estimate_capillary_mu_r(
        structure, table.decode(table.x0()),
        instrument.source.primary_wavelength,
        geom.capillary_radius_mm, geom.packing_fraction,
        source_kind=instrument.source.kind)
    return mu_r


#: The row a peak equation's coefficients refine beside, by what the equation
#: acts on: a flag-driven fit places them with the term they add to.
_EQUATION_ACTS_AS = {
    "gauss_fwhm": "instrument.profile.w", "gauss_fwhm_squared": "instrument.profile.w",
    "lor_fwhm": "instrument.profile.y", "shift": "instrument.zero_shift",
    "tail_extent": "instrument.geometry.axial_sl",
    "intensity_factor": "phases.0.preferred_orientation.r"}


@dataclasses.dataclass(frozen=True)
class _Flags:
    """What the refine settings on one table ask a fit that named no plan for."""

    #: the free rows set ``True`` that this fit's intensity mode lets move
    moves: list[str]
    #: the rows set ``True`` that the mode fixes, recorded on the last stage
    mode_fixed: list[str]
    #: undecided row → the rows it decides (itself, or what follows it)
    undecided: dict[str, list[str]]
    #: every row → the rows it moves, for the order they are freed in
    reach: dict[str, list[str]]
    #: the rows set ``False``, which a preset leaves alone
    fixed: list[str]
    names: list[str]


def _flag_reach(table: ParameterTable, structure: Structure,
                instrument: Instrument) -> dict[str, list[str]]:
    """Row → the rows that say where :func:`plan_from_flags` places it.

    The rows it moves, and for a peak equation's coefficient the term it adds to.
    """
    acts_as = {f"{at}.peak_equations.{j}.{name}": _EQUATION_ACTS_AS[eq.target]
               for at, owner in [("instrument", instrument),
                                 *((f"phases.{i}", ph)
                                   for i, ph in enumerate(structure.phases))]
               for j, eq in enumerate(owner.peak_equations)
               for name in eq.coefficients}
    return {p: [*rows, *(acts_as[r] for r in rows if r in acts_as)]
            for p, rows in table.entry_reach().items()}


def _read_flags(table: ParameterTable, structure: Structure,
                instrument: Instrument, mode: Mode,
                carriers: Iterable[str] = ()) -> _Flags:
    """Read a table's refine settings for a fit that named no plan (WP-2341).

    Three kinds of row need an answer from the caller, and one nobody decided
    is ``undecided``.  Each is asked of what drives the row, so a scale tied to
    a named variable asks for the variable.

    - The scale of a phase fitted by its structure.  At the value it was built
      with, every intensity is wrong and the fit still reports ``converged``.
      It is how a phase added after the flags were set is caught, and a
      Rietveld fit after ``use_preset("pawley_default")``.
    - The background, for the same reason.  It is how a background replaced
      after the flags were set is caught.
    - A row set to refine that follows another one, by a tie or a formula.  It
      cannot move by itself, so its setting would be ignored.

    ``carriers`` are undecided rows a joint fit counts as set to refine: what
    an equation or a tie put a flagged row on.
    """
    reach = table.entry_reach()
    by_path = {e.path: e for e in table.entries}
    pmodes = phase_modes(structure, mode)
    forced = _force_fixes(pmodes)
    flagged = table.paths_with_setting(True)
    wanted = table.would_free([*flagged, *carriers])
    fixed_now = [p for p in wanted if forced and mode_fixed_column(reach[p], pmodes)]
    moves = [p for p in wanted if p not in set(fixed_now)]
    drivers: dict[str, list[str]] = {}
    for source, rows in reach.items():
        for row in rows:
            if row != source:
                drivers.setdefault(row, []).append(source)
    asked = [p for p in by_path
             if p.startswith("instrument.background.")
             or (p.startswith("phases.") and p.endswith(".scale")
                 and p.count(".") == 2)]
    asked += [p for p in flagged if p in drivers]
    undecided: dict[str, list[str]] = {}
    moving = set(moves)
    for row in dict.fromkeys(asked):
        if forced and mode_fixed_column([row], pmodes):
            continue
        # a formula's target is locked with no tie, so the tie alone misses it
        sources = drivers.get(row, [row])
        sources = [q for q in sources if by_path[q].tie is None]
        if moving.intersection(sources):
            continue
        for q in sources:
            if (table.setting(q) is None and not by_path[q].locked
                    and not by_path[q].held):
                undecided.setdefault(q, []).append(row)
    box = [p for p in moves if p in ParameterTable._BOX_PATHS]
    if box and all(by_path[p].value == 0.0 for p in ParameterTable._BOX_PATHS
                   if p in by_path):
        raise ValueError(
            f"{', '.join(box)} set to refine with box_a = box_b = 0: a centred "
            "box is even in its width, so no step can leave zero.  Start one of "
            "them off zero, e.g. ref.set_values({"
            f"{box[0]!r}: 0.1}}), or fix it with ref.set_vary({box!r}, False)")
    return _Flags(moves, fixed_now, undecided, _flag_reach(table, structure, instrument),
                  table.paths_with_setting(False), [ph.name for ph in structure.phases])


def _refuse_flags(patterns: "Sequence[_Flags]", mode: Mode, *,
                  row: "Callable[[int, str], str]" = lambda h, path: path) -> None:
    """Refuse a fit with no plan whose refine settings leave a choice open.

    ``patterns`` is one table's :class:`_Flags`, or one per pattern of a joint
    fit, whose ``row`` spells a pattern's row as the joint table does.
    """
    if not any(f.moves for f in patterns):
        names = [n for n, info in PLAN_INFO.items() if _is_flags_alone(n)
                 and (mode in info.modes or n == "mccusker_default")]
        what = (f"every parameter set to refine is fixed by mode={mode!r}"
                if any(f.mode_fixed for f in patterns)
                else "no parameter is set to refine")
        fixed = len({row(h, p) for h, f in enumerate(patterns) for p in f.fixed})
        # a structure-free fit with every row fixed still has its intensities to
        # extract, which only a named plan asks for (WP-2341, F7)
        alone = {"pawley": "pawley_default", "lebail": "profile_only"}.get(mode)
        raise ValueError(
            f"{what}, and fit() refines only those. Set the parameters to "
            "refine, ref.set_vary([...], True), or start from a preset, "
            f"ref.use_preset(preset) with one of {names}, or name a plan, "
            f"plan={alone or 'mccusker_default'!r}. "
            + (f"To extract the intensities alone, fix every parameter, "
               f'ref.set_vary("*", False), and name plan={alone!r}. '
               if alone else "")
            + (f"A preset leaves the {fixed} parameter(s) you fixed as they "
               'are; ref.set_vary("*", None) clears every setting first. '
               if fixed else "")
            + "ref.parameters() lists every parameter.")
    follows: dict[str, str] = {}
    paths: list[str] = []
    for h, f in enumerate(patterns):
        background = [p for p in f.undecided if p.startswith("instrument.background.")]
        whole = len(background) > 3 and len(background) == sum(
            p.startswith("instrument.background.") for p in f.reach)
        for q, rows in f.undecided.items():
            name = row(h, q)
            if whole and q in background:
                name = row(h, "instrument.background.*")
            elif q.startswith("phases.") and q.endswith(".scale") and q in rows:
                follows[name] = f" ({f.names[int(q.split('.')[1])]})"
            elif q not in rows:
                follows[name] = f", which {row(h, rows[0])} follows"
            paths.append(name)
    paths = list(dict.fromkeys(paths))
    if not paths:
        return
    who = "; ".join(p + follows.get(p, "") for p in paths)
    raise ValueError(
        f"nobody has said whether to refine {who}. A fit needs an answer for "
        "the background, for the scale of each phase, and for whatever a "
        "parameter set to refine follows. Refine them, "
        f"ref.set_vary({paths!r}, True), or keep the values they have, "
        f"ref.set_vary({paths!r}, False). With no refinement object, set vary on "
        "the models or name a plan. A phase or a background added after "
        "the flags were set has none of its own: check its other parameters "
        "too, or call ref.use_preset(\"mccusker_default\") again.")


def _flag_plan(moves: list[str], mode_fixed: list[str],
               reach: "Mapping[str, Sequence[str]]") -> RefinementPlan:
    """:func:`plan_from_flags`, with the flags the mode fixes on its last stage.

    Such a flag frees nothing, so it earns no stage of its own; named in the
    last one, it is dropped there and recorded (``StageResult.fixed_by_mode``).
    """
    plan = plan_from_flags(moves, reach)
    plan.stages[-1].turn_on += mode_fixed
    return plan


def _is_flags_alone(name: str) -> bool:
    """Does the preset ``name`` differ from the default plan by its stages alone?

    ``instrument_calibrate`` does not: it also tightens the stops every later fit
    inherits, which a refine setting has no place for (WP-2341).
    """
    return (dataclasses.replace(PLAN_PRESETS[name](), stages=[])
            == RefinementPlan(stages=[]))


def refine(data: PatternData, structure: Structure, instrument: Instrument,
           *, mode: Mode = "rietveld",
           plan: RefinementPlan | PlanSpec | str | None = None,
           two_theta_limits: tuple[float, float] | None = None,
           backend: str = "numpy", solver: str = DEFAULT_SOLVER,
           history: bool | str | Path | RefinementTree = False,
           events=None, cancel=None, telemetry=None,
           label: str | None = None, staged: bool | None = None,
           magnetic_check_to_data_dmin: bool = False,
           **retired) -> RefinementResult:
    """One-shot fit: ``refine(data, structure, instrument)``.

    History defaults to *off* here: this call discards the ``Refinement``, so
    an in-memory tree would be unreachable.  Pass a path to keep one.

    ``events``/``cancel``/``telemetry``/``label`` are :meth:`Refinement.fit`'s,
    forwarded — a run this call started is otherwise unwatchable, unstoppable
    and unnamed, and a caller who reached for the one-shot form is the one least
    able to build the object graph that would fix that.  ``label`` matters most
    here for the reason below: the run directory is all that survives the call,
    so a batch written as a loop over ``refine`` is the case with nothing else
    to tell its runs apart.

    ``magnetic_check_to_data_dmin`` is :class:`Refinement`'s constructor keyword,
    forwarded: the override ``MAGNETIC_P1_CHECK_CAPPED`` names.

    ``two_theta_limits`` is :meth:`Refinement.fit`'s: degrees 2θ on a scan,
    µs on a time-of-flight bank.

    ``staged`` is :meth:`Refinement.fit`'s too: ``False`` frees everything at
    once.  A new ``Refinement`` has no fit behind it, so it repeats one only
    when ``history`` is a tree whose head is an accepted fit of ``data`` at
    exactly these models' values (WP-2224).

    Telemetry matters more here than anywhere, for the same reason history
    defaults off: this call discards the ``Refinement``, so **the run directory
    is the only thing that survives it**.  ``history=False`` leaves no tree to
    derive a project from, so the run lands under the working directory unless
    ``telemetry=`` names somewhere else.
    """
    refuse_retired("refine()", retired, RETIRED_FIT_KEYWORDS)
    check_mode(mode)
    ref = Refinement(structure, instrument, backend=backend, solver=solver,
                     history=history,
                     magnetic_check_to_data_dmin=magnetic_check_to_data_dmin)
    return ref.fit(data, mode=mode, plan=plan, two_theta_limits=two_theta_limits,
                   events=events, cancel=cancel, telemetry=telemetry, label=label,
                   staged=staged)
