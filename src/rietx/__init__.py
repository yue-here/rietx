"""rietx: Python-API-first analysis and Rietveld refinement of powder diffraction data."""

import importlib
import inspect
import pkgutil

from . import schemas
from ._nearmiss import did_you_mean as _did_you_mean

# The background estimator and the model-free pattern diagnostics were reachable
# only as ``rietx.background.auto_background`` — this module never imported
# ``background`` at all — so the two calls a client makes *before* its first fit
# were the two it had to go digging for (WP-1007).  Remember the invariant: a
# background is held additively or co-refined, never subtracted.  What is held
# is a measured blank; an estimate is co-refined (the default P-spline under a
# penalty).  Holding an estimate is not recommended: a held SNIP curve takes
# intensity from the tails of the reflections and biases Biso high (#1657).
from .background import auto_background, diagnose
from .capabilities import capabilities
from .crystallography.cif import format_su
from .help import HelpEntry, help_for, help_key_for, help_registry
from .history import RefinementTree
from .indexing import (
    determine_extinction_symbol,
    fit_peaks,
    index_pattern,
    pick_peaks,
)
from .io.exporters import (
    ReflectionRow,
    reflection_table,
    write_qpa_table,
    write_refinement_cif,
    write_reflection_table,
)
from .io.instrument_profile import (
    load_instrument_profile,
    read_gsas2_instprm,
    read_gsas_prm,
    save_instrument_profile,
    write_gsas2_instprm,
    write_gsas_prm,
)
from .io.instrument_tof import read_gsas_tof_iparm
from .io.projects import (
    ProjectFormat,
    ProjectModel,
    identify_project_format,
    read_fullprof_pcr,
    read_gsas2_gpx,
    read_gsas_exp,
    read_project_model,
    read_topas_inp,
    write_fullprof_pcr,
    write_gsas2_phase_cif,
    write_gsas_exp,
    write_topas_inp,
)
from .io.readers import read_pattern, read_pdcif
from .io.recipe import Recipe, RecipeError, read_recipe, write_recipe_tables
from .joint import JointRefinement, refine_joint
from .model.geometry import geometry_table
from .optimize.cancel import CancelToken, RefinementCancelled
from .project import Project, ProjectInUseError

# ``__version__`` is the universal python spelling of "what am I running", and
# it raised AttributeError here until WP-1110 — the first thing anyone types,
# answered only by ``capabilities().package_version``, which a caller reaches
# by already knowing about ``capabilities()``.  Re-exported rather than
# recomputed: ``refine`` resolves it once at import (``importlib.metadata``,
# checked against a source tree's ``pyproject.toml`` since WP-1456) and every
# ``Provenance``, ``TreeHeader`` and ``project.json`` is stamped from that same
# string, so a second lookup here could disagree with what a result says
# produced it.
from .refine import _VERSION as __version__
from .refine import NoPhasesError, Refinement, estimate_mu_r, refine, replay
from .report import FitReport, RegionAttribution, SuggestedAction, build_report
from .report.batch import DiagnosticsSummary, diagnostics_summary
from .schemas import (
    AnisoU,
    Atom,
    Cell,
    Instrument,
    Parameter,
    PatternData,
    Phase,
    PreferredOrientation,
    RefinementResult,
    Structure,
)
from .schemas.declaration import Declaration
from .schemas.fraction import FractionProfile, FractionProfilePoint
from .schemas.history import HistoryNode, NodeAction, RefinementState
from .schemas.indexing import (
    CellCandidate,
    ExtinctionCandidate,
    ExtinctionPrior,
    ExtinctionScreen,
    IndexingResult,
    PawleyValidation,
    PeakList,
)
from .schemas.interval import ParameterInterval, ParameterIntervalPoint
from .schemas.parametric import (
    CoordinateTable,
    ParametricCoefficient,
    ParametricEquation,
    ParametricFormReading,
    ParametricFormTest,
    ParametricValue,
    RefinedParametricEquation,
)
from .schemas.params import ParameterRow, TieSpec
from .schemas.peak_equation import PeakEquation, Table1D
from .schemas.plan import PlanSpec, StageSpec
from .schemas.project import DataRef, ProjectDoc
from .schemas.sequential import (
    MagneticOnset,
    MagneticTrajectory,
    QPATrajectory,
    SeriesEntry,
    SeriesResult,
    Trajectory,
)
from .schemas.suggest import CandidateGroup, ParameterCandidate, SuggestionResult
from .sequential import SequentialRefinement, refine_sequential
from .solve.fourier import FourierMap, FourierMaps, MapPeak, fourier_maps
from .strategy.left_out import ReflectionDifference, RivalDifference
from .strategy.magnetic import (
    MagneticSolution,
    MagneticTrial,
    MomentMinimum,
    MomentRow,
    solve_magnetic,
)
from .strategy.staged import (
    PLAN_INFO,
    PLAN_PRESETS,
    GuardFinding,
    PlanInfo,
    RefinementPlan,
    Stage,
)
from .trajectory_fit import fit_trajectory

__all__ = [
    "__version__",
    "AnisoU",
    "Atom",
    "CancelToken",
    "CandidateGroup",
    "Cell",
    "CellCandidate",
    "CoordinateTable",
    "DataRef",
    "Declaration",
    "DiagnosticsSummary",
    "FitReport",
    "FourierMap",
    "FourierMaps",
    "FractionProfile",
    "FractionProfilePoint",
    "GuardFinding",
    "HelpEntry",
    "HistoryNode",
    "Instrument",
    "ExtinctionCandidate",
    "ExtinctionPrior",
    "ExtinctionScreen",
    "IndexingResult",
    "JointRefinement",
    "NoPhasesError",
    "NodeAction",
    "PLAN_INFO",
    "PLAN_PRESETS",
    "PawleyValidation",
    "MagneticOnset",
    "MagneticTrajectory",
    "MapPeak",
    "MagneticSolution",
    "MagneticTrial",
    "MomentMinimum",
    "MomentRow",
    "ReflectionDifference",
    "RivalDifference",
    "Parameter",
    "ParameterCandidate",
    "ParameterInterval",
    "ParameterIntervalPoint",
    "ParameterRow",
    "ParametricCoefficient",
    "ParametricEquation",
    "PeakEquation",
    "Table1D",
    "ParametricFormReading",
    "ParametricFormTest",
    "ParametricValue",
    "PatternData",
    "PeakList",
    "Phase",
    "PlanInfo",
    "PlanSpec",
    "PreferredOrientation",
    "Project",
    "ProjectInUseError",
    "ProjectFormat",
    "ProjectModel",
    "ProjectDoc",
    "QPATrajectory",
    "Recipe",
    "RecipeError",
    "RefinedParametricEquation",
    "Refinement",
    "RefinementCancelled",
    "RefinementPlan",
    "RefinementResult",
    "RefinementState",
    "RefinementTree",
    "ReflectionRow",
    "RegionAttribution",
    "SequentialRefinement",
    "SeriesEntry",
    "SeriesResult",
    "Stage",
    "StageSpec",
    "Structure",
    "TieSpec",
    "Trajectory",
    "SuggestedAction",
    "SuggestionResult",
    "auto_background",
    "build_report",
    "capabilities",
    "diagnose",
    "diagnostics_summary",
    "format_su",
    "fourier_maps",
    "geometry_table",
    "help_for",
    "help_key_for",
    "help_registry",
    "determine_extinction_symbol",
    "index_pattern",
    "load_instrument_profile",
    "fit_peaks",
    "fit_trajectory",
    "pick_peaks",
    "identify_project_format",
    "read_gsas2_instprm",
    "read_gsas_prm",
    "read_gsas_tof_iparm",
    "read_pattern",
    "read_pdcif",
    "read_fullprof_pcr",
    "read_gsas_exp",
    "read_gsas2_gpx",
    "read_project_model",
    "read_recipe",
    "read_topas_inp",
    "reflection_table",
    "refine",
    "refine_sequential",
    "refine_joint",
    "replay",
    "save_instrument_profile",
    "solve_magnetic",
    "write_qpa_table",
    "estimate_mu_r",
    "write_recipe_tables",
    "write_fullprof_pcr",
    "write_gsas_exp",
    "write_gsas2_instprm",
    "write_gsas2_phase_cif",
    "write_gsas_prm",
    "write_reflection_table",
    "write_refinement_cif",
    "write_topas_inp",
]


def _schema_classes() -> dict[str, type]:
    """Every class ``rietx.schemas.*`` defines, keyed by name.

    Walked rather than typed (WP-1302): a class the manual already names in
    prose — ``Source``, ``EmissionLine``, ``BackgroundChebyshev``, ``Geometry``,
    the profile blocks — was reachable through an existing export's own
    fields but not importable by that name (``from rietx import Source``
    raised, verified 2026-08-28), because nothing forced this list to grow
    with the schema. No two submodules define the same class name (pinned by
    ``tests/test_schemas.py``'s meta-test), so last-writer-wins here is never
    live.
    """
    from .schemas.common import Base

    found: dict[str, type] = {}
    for info in pkgutil.iter_modules(schemas.__path__):
        module = importlib.import_module(f"{schemas.__name__}.{info.name}")
        for name, obj in vars(module).items():
            if (not name.startswith("_") and inspect.isclass(obj)
                    and obj.__module__ == module.__name__ and issubclass(obj, Base)):
                found[name] = obj
    return found


for _name, _cls in _schema_classes().items():
    globals().setdefault(_name, _cls)
    if _name not in __all__:
        __all__.append(_name)
del _name, _cls


#: A name the near-miss below cannot help with, answered with where the thing
#: actually is.  Two kinds qualify, both real: a miss that is really one level
#: down under a *different* name than the one reached for
#: (``identify_format``, WP-1302 — an agent wanted "what format is this", the
#: function of that name lives in ``io.readers``, but the more useful landmark
#: for that question is the registry it reads); and a name this package
#: **used** to export (``agent``, deleted in WP-1303), where the miss is a
#: caller written against an older release and the useful answer is what
#: replaces it, not a spelling.
_TOP_LEVEL_HINTS: dict[str, str] = {
    "identify_format": "it lives one level down: rietx.io.readers.PATTERN_FORMATS",
    "agent": ("removed in v1.3 — call rietx.refine() or Refinement.fit() and "
              "dump the answer with result.model_dump(mode='json'); the "
              "envelope's ok:false is now a raised ValueError/RuntimeError"),
    # the joint call's names before v1.14 (WP-2305); the old module is
    # src/rietx/multi.py, which raises on import with the same pointer
    "refine_multi": "renamed in v1.14: call rietx.refine_joint",
    "MultiHistogramRefinement": "renamed in v1.14: use rietx.JointRefinement",
    "multi": "renamed in v1.14: the module is rietx.joint",
    # the joint call's sharing argument before v1.14 (WP-2300)
    "SharingMap": ("replaced in v1.14 by rietx.Declaration(per_pattern=[...], "
                   "shared=[...]), passed as declare="),
    # the indexer's cell check, named for the Pawley fit it runs (WP-2062)
    "LeBailValidation": "renamed in v1.14: use rietx.PawleyValidation",
}


def _defined_below(name: str) -> str:
    """Where a public name the package defines one level down lives, or ``""``.

    A name that exists in an imported submodule but is not exported was
    answered with the closest *spelling* on the top-level surface:
    the CIF reader asked for at top level suggested ``MicrostructureTerm`` (issue
    #1837).  The exact name in the module that defines it is the better
    answer.  Only modules already imported are read, so this imports nothing.
    A private module (any ``_`` segment) is never offered as an address.
    """
    import sys

    homes = sorted(
        module.__name__ for module in list(sys.modules.values())
        if getattr(module, "__name__", "").startswith(__name__ + ".")
        and not any(part.startswith("_") for part in module.__name__.split("."))
        and getattr(vars(module).get(name), "__module__", None)
        == module.__name__)
    return f"it is not exported at top level; import it from {homes[0]}" if homes else ""


def __getattr__(name: str) -> object:
    """PEP 562: a missing top-level name answered with where it actually is.

    Two kinds of miss reach here.  A public submodule nothing above imported
    eagerly (``rietx.viz``, ``rietx.gui``, …) is imported on first touch —
    paying an import for every submodule up front is not the fix for typing
    ``rietx.viz``, and the root CLAUDE.md's own commands write it that way.
    Anything else gets the closest match against the top-level surface
    (:mod:`rietx._nearmiss`), falling back to one curated pointer for a name
    that exists but answers to a different address, and failing that the
    plain ``ImportError``-shaped message untouched.

    A submodule that exists but fails to import for its own reason — ``viz``
    pulls in ``matplotlib``, which an install made with ``--no-deps`` may not
    have — raises
    ``AttributeError`` rather than letting the underlying
    ``ModuleNotFoundError`` escape: the two look identical from outside
    (``rietx.viz`` is not there either way), but only ``AttributeError`` is
    what ``hasattr``/``getattr(default=)`` catch, and a caller checking
    "is this built with plotting support" before touching it must not crash
    instead of getting ``False``.  The original exception rides along as
    ``__cause__``, so nothing about *why* is actually hidden.
    """
    if not name.startswith("_"):
        try:
            module = importlib.import_module(f"{__name__}.{name}")
        except ModuleNotFoundError as exc:
            if exc.name == f"{__name__}.{name}":
                pass  # no such submodule at all — falls through below
            else:
                raise AttributeError(
                    f"rietx.{name} exists but failed to import: {exc}. A "
                    "dependency it needs is probably missing — see "
                    "pyproject.toml's [project.optional-dependencies] for "
                    "the extra that provides it") from exc
        else:
            globals()[name] = module
            return module
    plain = f"module {__name__!r} has no attribute {name!r}"
    if name.startswith("_"):
        raise AttributeError(plain)
    extra = _TOP_LEVEL_HINTS.get(name) or _defined_below(name)
    if extra:
        raise AttributeError(f"{plain}; {extra}")
    hint = _did_you_mean(name, __all__)
    if hint:
        raise AttributeError(f"{plain}; {hint}")
    raise AttributeError(plain)
