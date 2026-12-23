"""WP-2001 — the generality audit table: every heuristic with its tier.

The rule lives in ``docs/milestones/generality.md`` § The rule and is not
restated here beyond what a row needs.  Each part of a heuristic is tiered on
its own: (1) physics or arithmetic; (2) established practice, a citation that
tested it or the same choice made *by default* in an established Rietveld
program (the seven rietx-bench runs: GSAS-II, FullProf, TOPAS, RIETAN-FP,
BGMN, MAUD, EasyDiffraction), whatever the other six do; (3) rietx's own, kept only on the record's two grounds with a
dated approval: the maintainer's on a code, action or default row, the
``generality-review`` judge's agreement on a constant or suggestion row and
on an indexing or structure-solution default whose ``grounds`` open "Search
heuristic" (2026-11-29)
(``approved_by``, ruled 2026-11-22 in WP-2238; CONTRIBUTING.md § A heuristic needs its tier).  ``invariant`` is the record's answer-invariant
class.  ``caller`` is no evidence grade: it marks a row where the package
decided nothing for the caller, since DESIGN.md § Rules, 1 governs what the
package decides alone.  Both must hold: the caller asked for it by name (a flag
or field whose default is off, or a verb no default path calls), and nothing
inside it that moves the answer is the package's choice.  A number defaulted
once the switch is on is tiered on its own, and a caller row holds only while
its switch stays off the default paths (the record's § The rule, ruled
2026-10-21).  Every row opened at ``unaudited``; WPs 2002-2007 fill them.

**Five kinds, each named the way the tree names it.**

- ``code``: a :class:`~rietx.schemas.common.Diagnostic` code, spelled as in
  :data:`rietx.help.DIAGNOSTIC_HELP`, whose keys ``tests/test_help.py`` holds
  equal to the raise sites.  Never a grep for ``code="…"``: seven codes are
  raised through a name.
- ``action``: an automatic action, keyed on the record field that reports it
  (``rietx.schemas.results.StageResult.held``).  Fields of
  :data:`RECORD_SCHEMAS` that report no action the filing named are listed in
  :data:`OTHER_RECORD_FIELDS`, so a new field must land in one or the other.
- ``constant``: a module-level number, or tuple of numbers, in a file under
  :data:`WALKED`, named ``module.NAME``.
- ``default``: a default at a seat in :data:`DEFAULT_SEATS`, named
  ``seat:parameter``, ``None`` included: a ``None`` often means the package
  picks (``telemetry=None`` records the run, ``preset=None`` runs ``quick``).
- ``suggestion``: the ``suggestion=`` sites of one code, named
  ``CODE.suggestion``, or ``module.function.suggestion`` where the call names
  its code through a variable.  The value is the site count, so a new site
  fails and a reworded one does not.

Constant, default and suggestion rows store the live value, so a retune fails
``tests/test_audit_table.py`` and reopens the row's audit.

**A code row also says what its reader does** (WP-2037, the record's
§ The rule, "Attention is a cost").  ``response`` is the level the reader
owes the code, and it equals the literal ``level=`` every raise site passes,
held by test: two consequences are two codes, never a threshold between
levels.  ``responds`` is the one sentence on what the reader does, and a
``warning`` one names a result number or a plan outcome.  ``scope`` is for a
code no raise site gives a ``where``: the purposes of
:data:`rietx.purposes.PURPOSES` it bears on, or ``("all",)``.  A code's level
under a purpose is computed from those two tables, never authored per code
per purpose.  :data:`RESPONSE_BASELINE` lists the code rows still without a
response, and shrinks the way :data:`UNAUDITED_BASELINE` does, so a new code
enters with one.

**The suite's growth guard reads no git.**  CI's test jobs have no
``origin/main``, so a comparison against the base table would skip exactly
where it gates a merge.  A local ``origin/main`` can be stale.
:data:`UNAUDITED_BASELINE` is instead the committed list of the rows still
waiting for their audit.  A row at
``unaudited`` off the list fails, and so does a name on the list whose row was
audited, so the list shrinks as the audits land.  CI's lint job does read the
base, at ``HEAD^1`` (``tests/audit_delta.py``).  It prints every row a change
adds, changes or deletes.  It fails a name new to :data:`ROWS` at
``unaudited``.  The ``generality-review`` agent reads every edit to this
table.  ``/wp-handover`` step 7 dispatches it on a WP branch, and
``/pr-review`` on an outside pull request.

**Out of scope by declaration.**  An entry of :data:`NOT_WALKED`, each with
its reason, and a default outside :data:`DEFAULT_SEATS`: the walk over all of ``src/rietx``
found 619 constants, the surplus being byte offsets in file readers, pixel
sizes in the 3D viewer and schema defaults (third review).  **What the guard
cannot see**: an inline literal (about 30 in ``refine.py``, such as
``< 0.7`` at the plate-thickness test); a number inside a dict, list or array
(``indexing.engines.SEARCH_PRESETS``' 120 s quick budget,
``report.texture._R_GRID``); an ordering or a fallback chain; an
always-on correction with no switch, threshold or new field (the
Bérar-Lelann esd inflation was one); and a heuristic written as skill prose
(WP-2008).

The owning audit of each constant is its directory's, recorded in
:data:`WALKED`; ``optimize/statistics.py``'s report-facing rows go to 2004.
"""

from __future__ import annotations

import ast
import dataclasses
import importlib
import inspect
import math
import numbers
import pathlib
from typing import Literal

Kind = Literal["code", "action", "constant", "default", "suggestion"]
Tier = Literal[1, 2, 3, "invariant", "caller", "unaudited"]
Ambiguity = Literal[1, 2, 3]
Approver = Literal["maintainer", "checked"]
Response = Literal["error", "warning", "info"]

KINDS: tuple[str, ...] = Kind.__args__
TIERS: tuple[object, ...] = Tier.__args__
RESPONSES: tuple[str, ...] = Response.__args__
_VALUED = ("constant", "default", "suggestion")
_STATES_AMBIGUITY = ("code", "action", "default")


@dataclasses.dataclass(frozen=True)
class Row:
    """One heuristic.  ``grounds`` and ``approved`` are required on a tier-3
    row and on a tier-2 action row, and ``approved_by`` says whose approval
    the date is: ``"checked"`` (the ``generality-review`` judge agreed) is
    allowed on a tier-3 constant or suggestion row, and on a tier-3 indexing
    or structure-solution default whose ``grounds`` open "Search heuristic",
    only; the field is
    read only where ``approved`` is set; ``ambiguity`` is DESIGN.md § Rules, 1's
    kind, required on an audited code, action or default row (DESIGN.md
    § Rules, 4 asks a new default or action for it) and allowed on a
    suggestion row.  ``response``, ``responds`` and ``scope`` are a code
    row's alone (the module docstring); ``responds`` is required beside a
    ``response``, and ``scope`` where no raise site passes a ``where``."""

    name: str
    kind: Kind
    tier: Tier = "unaudited"
    ambiguity: Ambiguity | None = None
    evidence: str = ""
    grounds: str = ""
    approved: str | None = None
    value: object = None
    response: Response | None = None
    responds: str = ""
    scope: tuple[str, ...] = ()
    approved_by: Approver = "maintainer"


_PACKAGE = pathlib.Path(__file__).resolve().parent

#: The files and directories the constant walk covers, each with the audit WP
#: that owns its rows.  ``io/`` and ``gui/`` contribute only the files that
#: decide something, :data:`NOT_WALKED` saying what the rest hold.
#: Within ``schemas/``, ``indexing.py``'s rows go to 2007 and ``results.py``'s
#: and ``suggest.py``'s to 2004; ``params/multi.py``'s go to 2003.
WALKED: dict[str, int] = {
    "refine.py": 2002,
    "strategy": 2002,
    "background": 2002,
    "optimize": 2002,
    "model": 2002,
    "params": 2002,
    "schemas": 2002,
    "sequential.py": 2003,
    "joint.py": 2003,
    "report": 2004,
    "purposes.py": 2004,
    "io/readers.py": 2006,
    "io/formats/base.py": 2006,
    "crystallography": 2006,
    "indexing": 2007,
    "solve": 2007,
    "project.py": 2002,
    "io/formats/dif.py": 2006,
    "io/formats/fullprof_ins0.py": 2006,
    "io/formats/fullprof_ins8.py": 2006,
    "io/formats/gsas.py": 2006,
    "io/formats/hdf5.py": 2006,
    "io/formats/pdcif.py": 2006,
    "io/formats/peaklist.py": 2006,
    "io/formats/total_scattering.py": 2006,
    "io/instrument_profile.py": 2006,
    "io/projects/fullprof.py": 2006,
    "io/projects/registry.py": 2006,
    "io/projects/topas_input.py": 2006,
    "io/projects/topas_tof.py": 2006,
    "gui/imports.py": 2006,
    "gui/symmetry.py": 2006,
}

#: Every top-level entry of the package the walk leaves out, with the reason.
#: ``io`` is here for what its two walked files leave.  Each entry is in
#: :data:`WALKED` or here, held by test, so a new module is placed when it is
#: made.  An entry is walked where a module-level number in it could move a
#: fitted value, a verdict, how a file is read, or what another program
#: computes from a file rietx writes (WP-2014, which walked ``solve``,
#: ``project.py`` and nine files under ``io`` and ``gui``).
NOT_WALKED: dict[str, str] = {
    "__init__.py": "re-exports and the lazy-import table",
    "__pyinstaller": "the PyInstaller hook, run only inside a freeze; it lists files and holds no number",
    "_about.py": "the distribution's names, format tokens and state directory",
    "_audit.py": "this table",
    "_display.py": "the widths of printed displays, which read fields and compute nothing",
    "_http.py": ("how long the local servers wait for a client to close: nginx's two defaults, "
                 "which reach no fit"),
    "_writer.py": ("who is writing a project: a lock file and a process id, with no number "
                   "that reaches a fit"),
    "_nearmiss.py": "difflib's own 0.6 cutoff, ranking the names a 'did you mean' error offers",
    "multi.py": "the joint call's old module, which raises on import naming rietx.joint",
    "backend": ("two bars the tests hold an fp32 Jacobian column to, and a chunk size that "
                "moves memory use and no value"),
    "capabilities.py": "reads the registries and decides nothing",
    "cli.py": "terminal entry points over the API",
    "compare_app": "the comparison page's port",
    "data": "bundled tables, read by modules the walk covers",
    "examples.py": "the shipped example projects",
    "features.py": "the feature registry: names, help keys and Theory headings",
    "gui": ("beyond its import pre-fill and its symmetry edit gates: the server and 3D "
            "viewer's ports, payload caps and drawing tolerances"),
    "help.py": "the explanation text, and OPT_IN's declarations, which embed "
               "no threshold",
    "history": "the history tree's storage, and its event summary's printed row count and read chunk",
    "io": ("beyond the walked files, which repair, sniff, translate or write a number another "
           "program computes from: foreign formats' byte offsets, field widths, unit factors "
           "and size caps"),
    "runs.py": ("telemetry: flush cadence, retention by bytes and age, and Windows error codes; "
                "none reads a pattern"),
    "skill.py": "installs the agent skill",
    "viz": "figures and the live snapshot: sizes, colours, point caps and the 3D view drawn first",
    "watch": "the live viewer's timeouts and cache lifetime",
}

#: The classes and functions whose defaults the table holds, each with its
#: owning audit.  ``Source`` is here because its ``dispersion`` default
#: turned a correction on in v1.0, ``ProfileTCHZ`` because its widths' seeds
#: and box are dicts the constant walk cannot see (WP-2002, B14);
#: ``SequentialRefinement.fit`` and
#: ``SearchSpec`` because a declared seat reaches them, through
#: ``refine_sequential``'s ``**kw`` and ``index_pattern``'s ``spec=None``.
DEFAULT_SEATS: dict[str, int] = {
    "rietx.schemas.plan.PlanSpec": 2002,
    "rietx.schemas.plan.StageSpec": 2002,
    "rietx.schemas.instrument.Source": 2002,
    "rietx.schemas.instrument.ProfileTCHZ": 2002,
    "rietx.refine.Refinement.fit": 2002,
    "rietx.refine.Refinement.run_stage": 2002,
    "rietx.refine.refine": 2002,
    "rietx.refine.Refinement.summary": 2004,
    "rietx.background.auto.auto_background": 2002,
    "rietx.sequential.refine_sequential": 2003,
    "rietx.sequential.SequentialRefinement.fit": 2003,
    "rietx.indexing.workflow.index_pattern": 2007,
    "rietx.indexing.engines.SearchSpec": 2007,
    "rietx.solve.workflow.solve_structure": 2007,
    "rietx.solve.engines.SolveSpec": 2007,
    "rietx.indexing.kvector.kgrid_strata": 2007,
    "rietx.indexing.kvector.kgrid_positions": 2007,
    "rietx.indexing.kvector.score_kvector": 2007,
    "rietx.indexing.kvector.score_kgrid": 2007,
    "rietx.indexing.kvector.kgrid_null": 2007,
    "rietx.indexing.kvector.kgrid_bound": 2007,
    "rietx.indexing.kvector.kvector_equivalents": 2007,
    "rietx.crystallography.representation.subgroups.maximal": 2006,
    "rietx.crystallography.representation.distortion.distortion_basis": 2006,
    "rietx.crystallography.representation.distortion.mode_amplitudes": 2006,
    "rietx.crystallography.representation.distortion.displacive_statement": 2006,
    "rietx.crystallography.setting.standard_setting": 2006,
}

#: The record schemas whose fields the guard holds.
RECORD_SCHEMAS: tuple[str, ...] = (
    "rietx.schemas.results.StageResult",
    "rietx.schemas.sequential.SeriesEntry",
    "rietx.schemas.sequential.SeriesResult",
    "rietx.schemas.results.RefinementResult",
    "rietx.schemas.results.Statistics",
    "rietx.report.schemas.DistortionBlockTests",
    "rietx.schemas.indexing.IndexingResult",
    "rietx.schemas.indexing.PeakList",
    "rietx.solve.solution.SolutionResult",
    "rietx.solve.solution.RaceRecord",
)


def resolve(path: str) -> object:
    """The object a dotted ``module.attr.attr`` path names.

    Only a miss on the candidate module itself falls back to a shorter one; a
    dependency missing inside a real module raises as itself."""
    parts = path.split(".")
    for i in range(len(parts), 0, -1):
        candidate = ".".join(parts[:i])
        try:
            obj = importlib.import_module(candidate)
        except ModuleNotFoundError as exc:
            if exc.name is None or not (candidate == exc.name
                                        or candidate.startswith(exc.name + ".")):
                raise
            continue
        for attr in parts[i:]:
            obj = getattr(obj, attr)
        return obj
    raise ImportError(path)


def normal(value: object) -> object:
    """``value`` in the form a row stores: plain python, comparable by repr."""
    from pydantic import BaseModel

    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if value is None or isinstance(value, (bool, str)):
        return value
    if isinstance(value, numbers.Integral):
        return int(value)
    if isinstance(value, numbers.Real):
        return float(value)
    if isinstance(value, (tuple, list)):
        return tuple(normal(v) for v in value)
    if callable(value) and hasattr(value, "__qualname__"):
        # repr carries a memory address, which no two processes share
        return f"{getattr(value, '__module__', '?')}.{value.__qualname__}"
    return repr(value)


def same(a: object, b: object) -> bool:
    """Equal to the bit, NaN included, and of the same type."""
    return repr(a) == repr(b)


def _number(value: object) -> bool:
    return isinstance(value, numbers.Real) and not isinstance(value, bool)


def _module_name(path: pathlib.Path) -> str:
    parts = path.relative_to(_PACKAGE).with_suffix("").parts
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(("rietx", *parts))


def _walked_files() -> list[pathlib.Path]:
    files = []
    for entry in WALKED:
        path = _PACKAGE / entry
        files += [path] if path.is_file() else sorted(path.rglob("*.py"))
    return files


def _assigned(node: ast.stmt) -> list[str]:
    """The names a module-level statement binds: ``A = B = 1`` and
    ``LO, HI = 0.4, 10.0`` bind two each."""
    if isinstance(node, ast.Assign):
        targets = node.targets
    elif isinstance(node, ast.AnnAssign) and node.value is not None:
        targets = [node.target]
    else:
        return []
    names = []
    for target in targets:
        elts = target.elts if isinstance(target, ast.Tuple) else [target]
        names += [t.id for t in elts if isinstance(t, ast.Name)]
    return names


def constants() -> dict[str, object]:
    """Every module-level number, or tuple of numbers, under :data:`WALKED`."""
    out = {}
    for path in _walked_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        # a name a function rebinds through ``global`` is state, and its live
        # value is whatever ran before (``compiled._POOL_WORKERS``)
        rebound = {n for node in ast.walk(tree) if isinstance(node, ast.Global)
                   for n in node.names}
        names = [n for node in tree.body for n in _assigned(node)
                 if not n.startswith("__") and n not in rebound]
        if not names:
            continue
        module = importlib.import_module(_module_name(path))
        for name in names:
            value = getattr(module, name)
            if _number(value) or (isinstance(value, tuple) and value
                                  and all(_number(v) for v in value)):
                out[f"{module.__name__}.{name}"] = normal(value)
    return out


def defaults() -> dict[str, object]:
    """Every default at :data:`DEFAULT_SEATS`."""
    from pydantic import BaseModel

    out = {}
    for seat in DEFAULT_SEATS:
        obj = resolve(seat)
        if isinstance(obj, type) and issubclass(obj, BaseModel):
            items = [(name, field.get_default(call_default_factory=True))
                     for name, field in obj.model_fields.items()
                     if not field.is_required()]
        elif dataclasses.is_dataclass(obj):
            missing = dataclasses.MISSING
            items = [(f.name, f.default if f.default is not missing else f.default_factory())
                     for f in dataclasses.fields(obj)
                     if f.default is not missing or f.default_factory is not missing]
        else:
            items = [(name, p.default)
                     for name, p in inspect.signature(obj).parameters.items()
                     if p.default is not inspect.Parameter.empty]
        for name, value in items:
            out[f"{seat}:{name}"] = normal(value)
    return out


def record_fields() -> list[str]:
    """Every field of :data:`RECORD_SCHEMAS`, as ``schema.field``."""
    return [f"{schema}.{field}" for schema in RECORD_SCHEMAS
            for field in resolve(schema).model_fields]


class _SuggestionSites(ast.NodeVisitor):
    def __init__(self, module: str):
        self.module, self.stack, self.counts = module, [], {}

    def _scope(self, node):
        self.stack.append(node.name)
        self.generic_visit(node)
        self.stack.pop()

    visit_FunctionDef = visit_AsyncFunctionDef = visit_ClassDef = _scope

    def visit_Call(self, node):
        keywords = {kw.arg: kw.value for kw in node.keywords}
        given = keywords.get("suggestion")
        if given is not None and not (isinstance(given, ast.Constant)
                                      and given.value is None):
            code = keywords.get("code")
            if isinstance(code, ast.Constant) and isinstance(code.value, str):
                key = f"{code.value}.suggestion"
            else:
                key = ".".join((self.module, *self.stack, "suggestion"))
            self.counts[key] = self.counts.get(key, 0) + 1
        self.generic_visit(node)


def suggestions() -> dict[str, int]:
    """The ``suggestion=`` sites across the package, counted per code."""
    out: dict[str, int] = {}
    for path in sorted(_PACKAGE.rglob("*.py")):
        visitor = _SuggestionSites(_module_name(path))
        visitor.visit(ast.parse(path.read_text(encoding="utf-8")))
        for key, n in visitor.counts.items():
            out[key] = out.get(key, 0) + n
    return out


def codes() -> list[str]:
    """Every diagnostic code, from the help registry."""
    from .help import DIAGNOSTIC_HELP

    return sorted(DIAGNOSTIC_HELP)


def _literal(value: object) -> str:
    if isinstance(value, str):
        return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
    if isinstance(value, float) and not math.isfinite(value):
        return f'float("{value}")'
    if isinstance(value, tuple):
        inner = ", ".join(_literal(v) for v in value)
        return f"({inner},)" if len(value) == 1 else f"({inner})"
    if isinstance(value, dict):
        return "{" + ", ".join(f"{_literal(k)}: {_literal(v)}" for k, v in value.items()) + "}"
    return repr(value)


#: What a printed row holds where the author's answer goes.  It is no tier,
#: kind of ambiguity or response, so a row pasted unfilled fails the table's
#: tests.
PENDING = "?"


def row_source(name: str, kind: str, value: object = None) -> str:
    """The line a failure prints for ``name``: its tier, its kind of
    ambiguity where the row must state one, a code's response, and its
    evidence and a code's sentence left for the author.  A name new to the
    table may not enter at ``unaudited``, nor a code without a response."""
    ambiguity = f", ambiguity={_literal(PENDING)}" if kind in _STATES_AMBIGUITY else ""
    tail = f", value={_literal(value)}" if kind in _VALUED else ""
    if kind == "code":
        tail += f', response={_literal(PENDING)}, responds=""'
    return (f"Row({_literal(name)}, {_literal(kind)}, tier={_literal(PENDING)}{ambiguity}, "
            f'evidence=""{tail}),')


#: Fields of :data:`RECORD_SCHEMAS` that report no action the filing named.
#: An audit that finds one reporting an action moves it into :data:`ROWS`.
OTHER_RECORD_FIELDS: frozenset[str] = frozenset({
    "rietx.report.schemas.DistortionBlockTests.detectability_bar",
    "rietx.report.schemas.DistortionBlockTests.detectability_probe",
    "rietx.report.schemas.DistortionBlockTests.reduced_child",
    "rietx.report.schemas.DistortionBlockTests.reduced_to",
    "rietx.report.schemas.DistortionBlockTests.restarted_result",
    "rietx.report.schemas.DistortionBlockTests.tests",
    "rietx.report.schemas.DistortionBlockTests.untested",
    "rietx.schemas.indexing.IndexingResult.candidates",
    "rietx.schemas.indexing.IndexingResult.diagnostics",
    "rietx.schemas.indexing.IndexingResult.engine_stats",
    "rietx.schemas.indexing.IndexingResult.engines_run",
    "rietx.schemas.indexing.IndexingResult.fom_panel_disagrees",
    "rietx.schemas.indexing.IndexingResult.formula",
    "rietx.schemas.indexing.IndexingResult.n_usable_lines",
    "rietx.schemas.indexing.IndexingResult.preset",
    "rietx.schemas.indexing.IndexingResult.provenance",
    "rietx.schemas.indexing.IndexingResult.quality",
    "rietx.schemas.indexing.IndexingResult.search_complete",
    "rietx.schemas.indexing.IndexingResult.systems_searched",
    "rietx.schemas.indexing.IndexingResult.temperature",
    "rietx.schemas.indexing.IndexingResult.thresholds_version",
    "rietx.schemas.indexing.IndexingResult.validated",
    "rietx.schemas.indexing.IndexingResult.wavelength",
    "rietx.schemas.indexing.PeakList.diagnostics",
    "rietx.schemas.indexing.PeakList.peaks",
    "rietx.schemas.indexing.PeakList.source",
    "rietx.schemas.indexing.PeakList.thresholds_version",
    "rietx.schemas.indexing.PeakList.two_theta_max",
    "rietx.schemas.indexing.PeakList.two_theta_min",
    "rietx.schemas.indexing.PeakList.wavelength",
    "rietx.solve.solution.SolutionResult.candidates",
    "rietx.solve.solution.SolutionResult.engines_run",
    "rietx.solve.solution.SolutionResult.space_groups_searched",
    "rietx.solve.solution.SolutionResult.races",
    "rietx.solve.solution.SolutionResult.layouts",
    "rietx.solve.solution.SolutionResult.records",
    "rietx.solve.solution.SolutionResult.search_complete",
    "rietx.solve.solution.SolutionResult.seeds_run",
    "rietx.solve.solution.SolutionResult.control_seeds_run",
    "rietx.solve.solution.SolutionResult.units_not_run",
    "rietx.solve.solution.SolutionResult.status",
    "rietx.solve.solution.SolutionResult.partial",
    "rietx.solve.solution.SolutionResult.resumed",
    "rietx.solve.solution.SolutionResult.spec",
    "rietx.solve.solution.SolutionResult.phase",
    "rietx.solve.solution.SolutionResult.n_reflections",
    "rietx.solve.solution.SolutionResult.chi2_floor",
    "rietx.solve.solution.SolutionResult.patterns",
    "rietx.solve.solution.SolutionResult.timings",
    "rietx.solve.solution.SolutionResult.provenance",
    "rietx.solve.solution.RaceRecord.space_group",
    "rietx.solve.solution.RaceRecord.n_assignments",
    "rietx.solve.solution.RaceRecord.rounds",
    "rietx.schemas.results.RefinementResult.cell_volumes",
    "rietx.schemas.results.RefinementResult.data_support",
    "rietx.schemas.results.RefinementResult.diagnostics",
    "rietx.schemas.results.RefinementResult.distortion_totals",
    "rietx.schemas.results.RefinementResult.geometry",
    "rietx.schemas.results.RefinementResult.patterns",
    "rietx.schemas.results.RefinementResult.identifiability",
    "rietx.schemas.results.RefinementResult.mode",
    "rietx.schemas.results.RefinementResult.n_background_components",
    "rietx.schemas.results.RefinementResult.n_extra_components",
    "rietx.schemas.results.RefinementResult.node_id",
    "rietx.schemas.results.RefinementResult.parameters",
    "rietx.schemas.results.RefinementResult.parametric",
    "rietx.schemas.results.RefinementResult.parametric_equations",
    "rietx.schemas.results.RefinementResult.parametric_form",
    "rietx.schemas.results.RefinementResult.parametric_form_joint",
    "rietx.schemas.results.RefinementResult.phase_agreement",
    "rietx.schemas.results.RefinementResult.provenance",
    "rietx.schemas.results.RefinementResult.radiation",
    "rietx.schemas.results.RefinementResult.restraints",
    "rietx.schemas.results.RefinementResult.sigma",
    "rietx.schemas.results.RefinementResult.stages",
    "rietx.schemas.results.RefinementResult.statistics",
    "rietx.schemas.results.RefinementResult.status",
    "rietx.schemas.results.RefinementResult.texture",
    "rietx.schemas.results.RefinementResult.tick_hkl",
    "rietx.schemas.results.RefinementResult.ticks",
    "rietx.schemas.results.RefinementResult.tof",
    "rietx.schemas.results.RefinementResult.tree_id",
    "rietx.schemas.results.RefinementResult.two_theta",
    "rietx.schemas.results.RefinementResult.y_background",
    "rietx.schemas.results.RefinementResult.y_background_esd",
    "rietx.schemas.results.RefinementResult.y_calc",
    "rietx.schemas.results.RefinementResult.y_obs",
    "rietx.schemas.results.StageResult.cost_final",
    "rietx.schemas.results.StageResult.cost_initial",
    "rietx.schemas.results.StageResult.fixed",
    "rietx.schemas.results.StageResult.freed",
    "rietx.schemas.results.StageResult.held_reach",
    "rietx.schemas.results.StageResult.n_iterations",
    "rietx.schemas.results.StageResult.name",
    "rietx.schemas.results.StageResult.rwp",
    "rietx.schemas.results.StageResult.shift_over_esd",
    "rietx.schemas.results.StageResult.status",
    "rietx.schemas.results.StageResult.unknown_paths",
    "rietx.schemas.results.StageResult.unreached_patterns",
    "rietx.schemas.results.StageResult.window_loss",
    "rietx.schemas.results.Statistics.chi2",
    "rietx.schemas.results.Statistics.durbin_watson",
    "rietx.schemas.results.Statistics.gof",
    "rietx.schemas.results.Statistics.identifiability_clause",
    "rietx.schemas.results.Statistics.max_shift_over_esd",
    "rietx.schemas.results.Statistics.n_free_parameters",
    "rietx.schemas.results.Statistics.n_points",
    "rietx.schemas.results.Statistics.rexp",
    "rietx.schemas.results.Statistics.rp",
    "rietx.schemas.results.Statistics.rwp",
    "rietx.schemas.results.Statistics.rwp_background_subtracted",
    "rietx.schemas.sequential.SeriesEntry.diagnostics",
    "rietx.schemas.sequential.SeriesEntry.index",
    "rietx.schemas.sequential.SeriesEntry.label",
    "rietx.schemas.sequential.SeriesEntry.magnetic",
    "rietx.schemas.sequential.SeriesEntry.n_iterations",
    "rietx.schemas.sequential.SeriesEntry.node_id",
    "rietx.schemas.sequential.SeriesEntry.parameters",
    "rietx.schemas.sequential.SeriesEntry.phase_agreement",
    "rietx.schemas.sequential.SeriesEntry.qpa",
    "rietx.schemas.sequential.SeriesEntry.rwp_warm",
    "rietx.schemas.sequential.SeriesEntry.statistics",
    "rietx.schemas.sequential.SeriesEntry.status",
    "rietx.schemas.sequential.SeriesEntry.tree_id",
    "rietx.schemas.sequential.SeriesEntry.x",
    "rietx.schemas.sequential.SeriesResult.atom_labels",
    "rietx.schemas.sequential.SeriesResult.backward",
    "rietx.schemas.sequential.SeriesResult.diagnostics",
    "rietx.schemas.sequential.SeriesResult.direction",
    "rietx.schemas.sequential.SeriesResult.entries",
    "rietx.schemas.sequential.SeriesResult.failures",
    "rietx.schemas.sequential.SeriesResult.mode",
    "rietx.schemas.sequential.SeriesResult.n_failed",
    "rietx.schemas.sequential.SeriesResult.phase_names",
    "rietx.schemas.sequential.SeriesResult.provenance",
    "rietx.schemas.sequential.SeriesResult.x_label",
})

ROWS: tuple[Row, ...] = (
    # code: 258
    Row("ABSORPTION_ESTIMATE_UNAVAILABLE", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: fires exactly when the absorption record carries skipped, so "
                  "the radius or thickness the caller declared entered no correction "
                  "(refine.py _absorption_diagnostics); the record says why; gates nothing")),
    Row("ABSORPTION_MU_R_OUT_OF_RANGE", "code", tier=2, ambiguity=1,
        evidence=("Rouse, Cooper, York & Chakera (1970) Acta Cryst. A26, 682: the "
                  "correction's fit domain ends at muR = 1 "
                  "(model.absorption.CYLINDER_MU_R_MAX, tier 2); fires exactly past it and "
                  "gates nothing")),
    Row("ABSORPTION_PLATE_THICKNESS", "code"),
    Row("ABSORPTION_THICKNESS_MATTERS", "code"),
    Row("ADP_NOT_POSITIVE_DEFINITE", "code", tier=1, ambiguity=1,
        evidence=("physics: a displacement tensor with a non-positive eigenvalue makes the "
                  "Debye-Waller factor diverge at high Q; fires exactly when the smallest "
                  "eigenvalue is <= 0 (staged.check_adp_positive_definite)")),
    Row("AIR_SCATTER_UNDECLARED", "code"),
    Row("ATOM_LABELS_RENAMED", "code", tier=1, ambiguity=1,
        response="info",
        responds=("nothing: no number moved; refer to the renamed atoms by their new "
                  "labels"),
        evidence=("arithmetic: fires exactly when a reader meets an atom label stated twice "
                  "in one phase of a format that names atoms by number or reads no later "
                  "reference to the label (gpx, EXP, pcr, inp, a CIF with no aniso or "
                  "moment row naming it), or a label that cannot be a dot-path segment "
                  "(empty, holding a character other than an ASCII letter, a digit or _, "
                  "or digits only; those readers and a CIF, renamed "
                  "in every loop naming it); renaming changes no number, and "
                  "a phase refuses either label otherwise (WP-2140; label paths "
                  "ruled by Yue 2026-12-02, rename at read settled by Claude the same "
                  "day under that ruling; the allow-list and its rename at read ruled "
                  "by Yue 2026-12-11)")),
    Row("BACKGROUND_ABSORPTION", "code"),
    Row("BACKGROUND_ORDER_AT_CAP", "code", tier=1, ambiguity=1,
        response="info",
        responds="nothing: the chosen order is the scan's cap, not a Durbin-Watson stop",
        scope=('all',),
        evidence=("arithmetic: fires exactly when select_chebyshev_order's scan reached "
                  "CHEBYSHEV_MAX_ORDER without its Durbin-Watson stop (both tier 3, approved "
                  "2026-10-19); the pick verb is the caller's (auto_background); the code "
                  "tiers its own part and the threshold keeps its row, as STAGE_SLOW_DESCENT "
                  "does; settled by Claude 2026-11-17 (WP-2005)")),
    Row("BACKGROUND_POINTS_HELD", "code", tier=1, ambiguity=1,
        response="info",
        responds=("nothing: the message names the manual background's heights the fit held, "
                  "which the background-absorption screen did not measure"),
        evidence=("arithmetic: fires exactly when a manual background's height "
                  "(instrument.background.h<n>) carries the user's hold (Entry.held), and "
                  "names each with its 2θ and reading; no threshold; "
                  "the absorption screen's block is the free background columns "
                  "(optimize.statistics.background_absorption), so a held height is outside "
                  "it by construction; acts on nothing (WP-2382, the maintainer's ruling of "
                  "2026-12-17)")),
    Row("BACKGROUND_POINT_ABOVE_DATA", "code", tier=1, ambiguity=3,
        response="warning",
        responds=("treat the scale and every Biso as biased by a held background curve "
                  "above the data until the named heights are refined, or moved down, and "
                  "the fit rerun"),
        evidence=("arithmetic: fires exactly when a held height's reading, √n times the "
                  "mean of (obs − calc)/σ over BACKGROUND_POINT_WINDOW channels centred on "
                  "its point, is at or below BACKGROUND_POINT_Z (both tier 3, their own "
                  "rows); the code tiers its own part as BACKGROUND_ORDER_AT_CAP does. "
                  "Whether a placed point is background depends on facts outside the "
                  "pattern, so it reports and frees nothing (Rule 1's third kind; the "
                  "maintainer's ruling of 2026-12-17, WP-2382)")),
    Row("BACKGROUND_SMOOTHING_AT_FLEXIBLE_END", "code", tier=1, ambiguity=1,
        evidence=("a reading of the scan's own record: fires exactly when no candidate of "
                  "select_arpls_lambda's grid reached its Durbin-Watson floor, so the "
                  "returned strength is the grid's flexible end by the fallback line and not "
                  "by the criterion; decides nothing (WP-1931: none of the 20 patterns under "
                  "tests/data falls back, FAP.XRA nearest at the last candidate, d = 1.26)"),
        grounds=("Arithmetic: the scan says which of its two return lines produced the "
                 "answer, so a fallback is not read as a choice."),
        response="info",
        responds=("note that the baseline's smoothing strength is the grid's end and not "
                  "the scan's choice, before holding that baseline fixed"),
        scope=("all",)),
    Row("BANK_LEAVE_ONE_OUT", "code", tier="caller", ambiguity=1,
        evidence=("opt-in: fit(leave_one_out=False) by default; refits the answer's free set "
                  "without each pattern from the joint answer, each capped at 40 "
                  "evaluations, its events stamped and cancel honoured, reports the "
                  "shared shifts in joint esds, applies no threshold (Fujioka et al. "
                  "2014, 'compromises')"),
        response="info",
        responds=("read which pattern the shared answer moves most without"),
        scope=("all",)),
    Row("BANK_MISFIT_ABOVE_OTHERS", "code", tier=3, ambiguity=3,
        evidence=("statistic: excess chi2 E_h = chi2_h - (N_h - p_h) per time-of-flight bank; "
                  "fires on a bank with excess chi2 whose chi2_red is above 2x the other "
                  "banks' median, and reports its share of the banks' positive excess and its "
                  "Bragg-weight share, gating on neither (a share gate, retired 2026-12-11, "
                  "silenced a bank among three at 4x and low-count banks; #2018, D160) "
                  "(Toby 2006 p. 69 on why "
                  "chi2_red alone condemns nothing); a constant-wavelength or X-ray scan in "
                  "the list is not ranked (the authors' TOPAS fits with five POLARIS banks "
                  "and an I11 scan put 0.95-0.98 of the excess on the scan, "
                  "doi:10.1021/acs.chemmater.2c00320); synthetic offset pair 83 vs 37 "
                  "fires, clean pair 1.03/1.06 silent"),
        grounds=("A pooled chi2 hides which bank carries a systematic misfit; the code "
                 "locates it and acts on nothing. Dissenter: a refiner who judges a bank "
                 "by its weight on the answer rather than its per-point misfit would not "
                 "chase a 400-point bank (POLARIS bank 1). Ruled by Mike on PR #2018."),
        approved="2026-12-15",
        response="warning",
        responds=("quote no shared cell, adp or scale before reading the named pattern's "
                  "difference curve: crop, free its profile or background, or drop it")),
    Row("BANK_REFERENCE_NOT_HIGHEST_ANGLE", "code", tier=2, ambiguity=1,
        evidence=("McCusker et al. 1999, J. Appl. Cryst. 32, 36, p. 45: free all "
                  "diffractometer constants except the highest-angle detectors'; the WISH "
                  "tutorial's 'all but the highest resolution bank'; dt/t = dL/L + cot(theta) "
                  "dtheta (Attfield 2004, p. 100); fires when a lower-angle bank's DIFC is "
                  "held and the highest-angle bank's is free"),
        response="warning",
        responds=("quote no shared cell until the highest-angle bank's DIFC is the held one "
                  "and the others' are free")),
    Row("BANK_SIGMA_SUSPECT", "code", tier=3, ambiguity=3,
        evidence=("statistic: median over lags 2-3 of std of lag-k differences of y - y_calc "
                  "over propagated sigma, on channels outside every frozen reflection window; "
                  "band [0.7, 1.25]; measured 0.92-1.04 on the HRPD Si banks and 1.0-1.28 on "
                  "LaTaO4 (2026-11-06), 1.00-1.01 on the synthetic Poisson pair; "
                  "0.78-0.87 on the five public WISH bank pairs (MnNdMnSbO6, DataShare "
                  "10.7488/ds/1408) and inside the band on ordinarily reduced GEM "
                  "development banks (2026-11-09); beyond ISIS (2026-12-10): J-PARC "
                  "SuperHRPD 0.93-1.03 and POLARIS 0.82-0.85 on the authors' fits, SNS "
                  "POWGEN and LANSCE NPDF development banks inside the band when well "
                  "fitted, NPDF long-d banks with unmodelled lines firing through the joint "
                  "fit, rising with lag; the message prints the lag-2 and lag-3 readings, "
                  "the weight sentence conditional on the scatter being counting noise; "
                  "measured on ISIS, SNS (POWGEN) and LANSCE (NPDF) banks by rietx fits, and on J-PARC and POLARIS banks from the authors' fit files; development data"),
        grounds=("A joint fit's inter-bank balance is the sigma column; a sigma that is not "
                 "the scatter misweights a bank silently. Dissenter: none found (searched: "
                 "GSAS-II and TOPAS per-histogram weights; a refiner who knows sigma is "
                 "wrong still wants to be told). Ruled by Mike on PR #2018."),
        approved="2026-12-11",
        response="warning",
        responds=("quote no joint esd of a shared cell, adp or scale until the bank's sigma "
                  "propagation is checked")),
    Row("BANK_WEIGHT_SHARES", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: shares of points, chi2, Bragg weight sum((y_calc - y_bkg)/sigma)^2 "
                  "and, per shared column, diag(J_h^T J_h)/diag(J^T J) off the joint Jacobian; "
                  "computes, acts on nothing (docs/practice.md, 'Several time-of-flight banks in one fit')"),
        response="info",
        responds=("read which pattern determined each shared number"),
        scope=("all",)),
    Row("BISO_NEGATIVE", "code", tier=1, ambiguity=1,
        evidence=("physics: Biso = 8 pi^2 <u^2> cannot be negative; fires exactly when a "
                  "refined isotropic value is below zero (staged.check_biso_negative, no "
                  "tolerance)")),
    Row("BISO_UNUSUALLY_LARGE", "code"),
    Row("BOUND_HIT", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: one finding per path staged.bound_findings reports on a "
                  "caller's limit that carried load; its tests are BOUND_HIT_RTOL (tier 1) "
                  "and BOUND_HIT_ESD_FRAC, BOUND_HIT_COS_MIN (tier 3, approved 2026-10-19); "
                  "the code tiers its own part and the threshold keeps its row, as "
                  "STAGE_SLOW_DESCENT does; settled by Claude 2026-11-17 (WP-2005)")),
    Row("BRINDLEY_OUTSIDE_REGIME", "code", tier=2, ambiguity=1,
        evidence=("Brindley (1945) Phil. Mag. 36, 347: the correction's medium-powder class "
                  "ends at mu*D = 0.1 (optimize.qpa.BRINDLEY_MU_R_FENCE, tier 2, FullProf's "
                  "classes agree); fires exactly past it and gates nothing")),
    Row("BRML_ABSORBER_ENGAGED", "code", tier=1, ambiguity=1,
        evidence=('info; fires exactly when the .brml AbsorptionFactor channel is not 1 over '
                  'some finite points (brml.py:335-355) and changes nothing in y. The convention '
                  'was measured, not adopted: the one real file with a varying factor (FAIRmat '
                  '23-012-AG 2theta-omega scan, 2001 points, factor 1.0 to 8.3 over 29 points; '
                  'tests/data/README.md 1021-1050) has a stored series that runs continuously '
                  'across the transition (120757, 151306, 182114, 213600.5, 243746.1) while y/a '
                  'steps by 7x, and over all 2001 points y/a is whole numbers while y and y*a '
                  'are not, so the stored intensity already includes the correction and only '
                  'sigma goes back through the factor '
                  '(tests/test_readers.py::test_the_bruker_absorber_is_already_applied_so_only_sigma_goes_through_it, '
                  'real file). One real file, one family (a Bruker HRXRD thin-film scan). '
                  'GSAS-II 5.8.4 G2pwd_BrukerBRML.py reads no absorber factor at all (grep for '
                  'absorb, attenuat and factor finds nothing), so it uses the stored y as rietx '
                  'does and weights it without the factor'),
        grounds=('The act (leave y alone, derive sigma through the factor) is fixed by the '
                 "vendor's own stored numbers, measured against that file, not chosen."),
        response='info',
        responds=("note that y is the vendor's corrected series and sigma was derived through "
                  'the factor, so the named points carry a larger sigma than the Poisson value '
                  'of y; nothing to do'),
        scope=('all',)),
    Row("CAPILLARY_OFFSET_UNAVAILABLE", "code", tier=1, ambiguity=1,
        response="info",
        responds="nothing; declare the goniometer radius to refine the capillary's offset",
        evidence=("arithmetic: the specimen-offset terms of a capillary scale with the "
                  "goniometer radius, so with none declared they are held at zero; fires "
                  "exactly then (refine.py _capillary_offset_diagnostics)")),
    Row("CELL_DEGENERATE_PROBE", "code", tier=1, ambiguity=1,
        response="info",
        responds=("nothing: the solver rejected those trial cells and the answer is not one "
                  "of them"),
        evidence=("arithmetic: a trial cell of zero or negative volume has no metric; fires "
                  "exactly when the solver probed one in the stage (refine.py "
                  "_degenerate_cell_diagnostics); gates nothing")),
    Row("CELL_RUNAWAY", "code", tier=3, ambiguity=1,
        evidence=("WP-1110's trigger: a visible phase sharing its cell with a 2 % trace copy ran "
                  "4.16 -> 3803 A in one stage; fired in none of WP-1523's 104 fits; names what "
                  "StageResult.cell_reset records"),
        grounds=("The cell's reset is the package's own act, so it is said out loud with the "
                 "paths it put back (B8, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("CHILD_GROUP_UNNAMED", "code", tier=1, ambiguity=1,
        evidence=('a record of an absence: read the raise site at magnetic/supercell.py:1440; '
                  'fires exactly when resolve_child_group finds no tabulated symbol whose '
                  "operations generate the child's nuclear group in the child cell (a parent "
                  'half translation along a doubled axis becomes a quarter, which no standard '
                  'operation list holds), so the child carries its own operation list; the '
                  "message names where the cell's metric constraints come from; decides nothing "
                  'beyond that (tests/test_magnetic_supercell.py, '
                  'tests/test_operator_list_phase.py)'),
        grounds=('Arithmetic: whether a tabulated symbol generates an exact rational operation '
                 'set is a lookup, and the operation list carried is the group itself.'),
        response='info',
        responds=('note that the child group is carried as its operation list and where its cell '
                  'constraints come from; nothing to do')),
    Row("CHILD_VARY_RESET", "code", tier=1, ambiguity=1,
        evidence=("a record of the statement's own act: fires exactly when displacive_statement "
                  "returns held a row the caller stated free, which happens only on derived rows "
                  "(a Phase.parent_cell child's six cell rows, which ParameterTable force-fixes, "
                  "and a mode-moved atom's x, y, z, which it ties to the amplitudes and refuses "
                  "free); the reset changes no fit, and the message names each reset path with "
                  "what carries it (distortion.py _vary_reset_diagnostics; "
                  "tests/test_displacive_candidate.py)"),
        grounds=("Arithmetic: a derived row is not a column, so its stored flag could free "
                 "nothing; the level (info, no warning) is Michael's ruling of 2026-11-24 (WP-1419 C3b, round 4 of #1533), "
                 "since the GSAS and GSAS-II importers state every refined child's cell free."),
        response='info',
        responds=("free only what the message names as carrying each reset row: "
                  "phases.*.cell.* for the parent's edges, a strain only by naming it, and the "
                  "amplitudes for a moved atom; a row it names as fixed by the child's group "
                  "has nothing to free; nothing to do if the plan already does")),
    Row("CIF_ADP_SYMMETRY_PROJECTED", "code", tier=1, ambiguity=1,
        evidence=("arithmetic on the file's own digits, CIF_PRINTED_ROUNDING's rule: a U^ij "
                  "printed to d decimals stands for every value within half its last "
                  "digit, so a tensor with a point of its site's allowed subspace inside "
                  "that box is the symmetric tensor rounded; fires exactly when such a "
                  "point exists and the print is off the subspace by more than float "
                  "round-off (wyckoff.adp_projection); a printed zero or whole number "
                  "is held exact (WP-2016, a constructed ZnO tensor on 3m: U11 0.0123 "
                  "against U12 0.0062 moves 3.3e-5 A^2, the box edge sits where the "
                  "arithmetic puts it, and ten units past the print is still refused)"),
        grounds=("Arithmetic: the move is no larger than the file's own rounding, so the "
                 "tensor stored is one the file printed; past it the table refuses, "
                 "naming the site and component."),
        response="info",
        responds=("note which sites' U^ij were read on their symmetry-allowed form and "
                  "the largest move; nothing to do")),
    Row("CIF_ANISO_COLLAPSED", "code", tier=1, ambiguity=1,
        evidence=("a count of the sites whose _atom_site_aniso_U_ij row has a non-zero "
                  "tensor while the reader was told aniso=False, the default that keeps "
                  "U_eq alone; fires exactly when that count is above zero and decides "
                  "nothing (issue #1056: COD 2104364 paracetamol, 11 of 20 sites, the nine "
                  "hydrogens being Uiso in the file)"),
        grounds=("Arithmetic: the reader drops a tensor the file states and says how many, "
                 "so an ellipsoid figure of the structure is not read as the file's."),
        response="info",
        responds=("note that the sites' tensors were read as U_eq, and pass aniso=True if "
                  "the anisotropy is wanted")),
    Row("CIF_CELL_ANGLE_CORRECTED", "code", tier=2, ambiguity=1,
        evidence=('read the raise site at cif.py:85-115 (_correct_symmetry_angles): fires '
                  'exactly when a cell angle the space group fixes is stored more than '
                  'SYMMETRY_ANGLE_TOL_DEG (1e-3 deg) and at most CIF_ANGLE_CORRECT_MAX_DEG (0.1 '
                  'deg) from its symmetry value; the angle is read as that value and the record '
                  'names both; past 0.1 deg nothing moves and ParameterTable refuses '
                  '(tests/test_robustness_external.py::test_a_reported_refined_angle_is_corrected_and_named, '
                  '::test_a_structural_disagreement_is_left_alone_and_still_raises). Practice: '
                  'GSAS-II 5.8.4 imports the stored angle (imports/G2phase_CIF.py:415-419) and, '
                  "once the cell refines, builds the metric from the Laue class's A terms alone "
                  'with the symmetry-zero ones set to 0 (GSASIIstrIO.py:2014-2045 cellFill, '
                  'GSASIIlattice.py:909 cellUnique), so the angle is put on its symmetry value '
                  'with no threshold and no record. FullProf, TOPAS and the rest not checked.'),
        grounds=("The act, putting a symmetry-fixed angle on its symmetry value, is GSAS-II's by "
                 "default; the band it acts in is CIF_ANGLE_CORRECT_MAX_DEG's row, and past it "
                 'the reader refuses rather than chooses.')),
    Row("CIF_CELL_TIE_CORRECTED", "code", tier=1, ambiguity=1,
        response="warning",
        responds=("check the named cell parameter against the source before quoting it: "
                  "the phase is refined with it equal to its source"),
        evidence=("arithmetic on the file's own digits, CIF_PRINTED_ROUNDING's rule: a tied "
                  "cell entry (cell_constraints' ties) is read as its source where the two "
                  "printed numbers lie within half a last digit each of one value, or within "
                  "the table's own tolerance (SYMMETRY_LENGTH_RTOL, SYMMETRY_ANGLE_TOL_DEG) "
                  "where that is wider; a move within the entry's own rounding is not "
                  "reported. Past the band the value is left and the table refuses it "
                  "(WP-2150, issue #1669; tests/test_cell_ties.py). A cell stated through its "
                  "parent (issue #2466) is held to its operations by the same digits, and "
                  "there the value read is a precision-weighted fit over the operations (the "
                  "average of the metric over them where every value weighs alike): the "
                  "symmetric cell nearest the printed six, each value weighted by 1/su^2 (its "
                  "su where printed, else half a unit of its last digit: the most a rounded "
                  "number can be off, and so also the limit a move is reported at, where "
                  "half/sqrt(3), the standard deviation of a rounding error, would report "
                  "moves the rounding explains). A lattice strain is zero only where the cell "
                  "fitted without it agrees with every printed value to that precision "
                  "(or is no further off than with it; a length or angle without an su is "
                  "taken at the decimals of the longest of its kind, since a writer that "
                  "prints in full drops trailing zeros), and is kept as fitted elsewhere, so "
                  "the cell is the nearest one with the strains it keeps. Where each of "
                  "several strains could be zero but not all, the file does not say which, "
                  "none is picked and all are kept. A value that moves by more than that precision is "
                  "reported, naming the shift in su; past the digits the read refuses "
                  "(tests/test_cif_parent.py)")),
    Row("CIF_EMPTY_BLOCK_SKIPPED", "code", tier=1, ambiguity=1,
        evidence=("a reading rule from the format's definition: cif_core.dic 3.3.0 files the "
                  "AUDIT category and its children under PUBLICATION, recording the data "
                  "block's creation and updating and stating no cell, site or symmetry, so a "
                  "block with no tags or only _audit_ tags carries no structure and the one "
                  "block with atom sites is the file's structure; fires exactly when such "
                  "blocks were skipped and names each (issue #1063, item 1)"),
        grounds=("Unanimity: every competent refiner reads the one block that holds the "
                 "structure when the others state nothing; the dissenting case, two blocks "
                 "with atom sites or one beside a block stating anything beyond _audit_ "
                 "items, is refused naming the blocks, never chosen between."),
        response="info",
        responds=("note that the structure was read from the one block with atom sites and "
                  "which blocks, stating nothing, were skipped")),
    Row("CIF_MAGNETIC_CENTERING_ASSUMED", "code", tier=2, ambiguity=1,
        evidence=('read the raise site at magcif.py:636-653: fires exactly when a magCIF states '
                  'an operation loop and no _space_group_symop_magn_centering.xyz loop; the '
                  'centring is then x,y,z,+1 alone and the record names the loop that was absent '
                  '(tests/test_magcif.py). Practice: GSAS-II 5.8.4 does the same by default, '
                  "appending MagText2MTS('x,y,z,+1') when the centring loop is missing "
                  '(imports/G2phase_CIF.py:385-388). Others not checked.'),
        grounds=('GSAS-II reads a missing centring loop as the trivial centring by default, and '
                 'the coset representatives alone are a group on a P lattice.'),
        response='info',
        responds=('note that the magnetic group was read with the trivial centring; add the loop '
                  'if the group has a centring or an anti-centring')),
    Row("CIF_MAGNETIC_MAGNITUDE_ESD_NOT_STORED", "code", tier=1, ambiguity=1,
        evidence=('a record of a field not carried: read the raise site at magcif.py:2000-2010; '
                  'fires exactly when a row states _atom_site_moment.magnitude_su, which '
                  'Structure has no field for, and names the value dropped; the components and '
                  'their own su are kept (tests/test_magcif.py)'),
        grounds=('Arithmetic: the schema has no seat for a modulus su, and a refined one comes '
                 'from FitReport.magnetic, so the record says what was not carried.'),
        response='info',
        responds=("note that the file's moment-magnitude su was not carried; read the refined "
                  'esd from the fit')),
    Row("CIF_MAGNETIC_MOMENT_ON_ALLOWED", "code", tier=1, ambiguity=1,
        evidence=("arithmetic on the file's own digits, CIF_PRINTED_ROUNDING's rule one field "
                  'over: read the raise site at cif.py:994-1022 and magcif.moment_within_print '
                  '(magcif.py:1514-1572); fires exactly when a crystal-axis moment lies off its '
                  "site's allowed subspace and a point of that subspace lies inside the box of "
                  "half a unit in each component's last printed place, the box capped at "
                  'MOMENT_FORM_AGREEMENT_MU_B (0.02 mu_B) so a printed bare 0 cannot move half a '
                  "moment; past the box the phase's own check refuses (tests/test_magcif.py)"),
        grounds=("Arithmetic: the move is no larger than the file's own rounding, so the moment "
                 'stored is one the file printed; the cap is tiered on its own row.'),
        response='info',
        responds=("note which sites' moments were read on their symmetry-allowed form and the "
                  'largest move; nothing to do')),
    Row("CIF_MAGNETIC_NUCLEAR_GROUP", "code", tier=3, ambiguity=2,
        evidence=("read the raise site in magcif.resolve_nuclear_symmetry (nuclear_group='auto', "
                  "the default, or 'parent'; under 'file' only where the two groups are the "
                  "same operations): fires when the parent group the file names contains the file's "
                  "operators and keeps every site's orbit, so positions refine under the parent "
                  "and moments under the magnetic group; the suggestion names "
                  "nuclear_group='file'. Practice: Gallego et al. (2016) J. Appl. Cryst. 49, "
                  "1750, sec. 2.6, describe positions modelled under the paramagnetic phase's "
                  "symmetry as the usual approximation, and MAGNDATA keeps the magnetic group's "
                  "positional freedoms for magnetostructural work; GSAS-II 5.8.4 refines "
                  "positions under the file's own operators (docs/practice.md, 'A magCIF in a "
                  "non-standard orientation'). Measured (Mike, #1797, 2447 MAGNDATA snapshot "
                  "files): 883 take this code, 777 of them at index 1 where nothing is chosen; "
                  "in the 106 read under a parent strictly above the file's group (347 sites "
                  "constrained more), no stated coordinate moves more than 3.1e-5 A. The orbit "
                  "count's merge is _ORBIT_MERGE_TOL's row"),
        grounds=("Not unanimous: a refiner looking for magnetostructural displacements would "
                 "take the file's group (Gallego et al. 2016, sec. 2.6). Kept as a recorded "
                 "departure: a reader builds one model before any data can rank the two, and "
                 "the parent is the smaller of two nested models at the file's own "
                 "coordinates, so it is where a fit starts; the code records the choice and "
                 "names the switch. A second-kind question answered with a pick outside "
                 "Rule 1's two cases, so a departure: it ends when a fit can test the file "
                 "group's extra positional freedoms (displacive modes at zero amplitude) "
                 "against the data and rank the two. The MAGNDATA counts are development "
                 "data. Ruled by Mike on PR #1636 under #1075."),
        approved="2026-11-23",
        response='info',
        responds=("note that positions refine under the parent the file names; pass "
                  "nuclear_group='file' where the file group's extra positional freedoms "
                  "are what the fit is for")),
    Row("CIF_MAGNETIC_NUCLEAR_SETTING", "code", tier=1, ambiguity=1,
        evidence=('read the raise sites at magcif.py:1186-1232: fires where the positions refine '
                  "under the file's own group instead of the parent it names, because the "
                  "parent's setting does not contain the file's operators or would give a site a "
                  'different orbit (it would place atoms the file does not state or count an '
                  "orbit twice), or because the caller passed nuclear_group='file'; the group is "
                  'taken in a tabulated setting or carried as its operation list; the record '
                  'names the reason (tests/test_magcif.py). Practice: GSAS-II 5.8.4 always '
                  "refines positions under the file's operators "
                  '(imports/G2phase_CIF.py:312-341).'),
        grounds=("Arithmetic: where the parent cannot carry the file's atoms the file's own "
                 "group is the only reading that reproduces them, and it is GSAS-II's default "
                 'reading too.'),
        response='info',
        responds=("note that positions refine under the file's own group and why the parent "
                  'could not carry them; nothing to do')),
    Row("CIF_MAGNETIC_NUMBER_MISMATCH", "code", tier=1, ambiguity=3,
        evidence=('read the raise site at magcif.py:875-937 (_check_stated_numbers): fires '
                  'exactly when a stated _space_group_magn.number_BNS or number_OG differs from '
                  "the numbers spglib identifies for the file's own operator and centring lists; "
                  "the operators' numbers are stored and a stated name_BNS beside a contradicted "
                  'number is dropped; the operators are the model either way (D-4), and the '
                  'message names both sides because a mistyped number and a forgotten '
                  'anti-centring look alike (tests/test_magcif.py)'),
        grounds=('Arithmetic: the stored numbers are a deterministic function of the operators '
                 "the model is built from; which of the file's two statements is wrong depends "
                 "on the file's source, so the code reports both and picks neither for the "
                 'model.')),
    Row("CIF_MAGNETIC_PARENT_TAG_UNDEFINED", "code", tier=1, ambiguity=1,
        evidence=("a record of which tag was read: the file states its parent symbol only "
                  "under _parent_space_group.name_H-M, which cif_mag.dic 0.9.9 does not "
                  "define, with or without an alias, and which can mean only "
                  "_parent_space_group.name_H-M_alt; the two tags naming different settings "
                  "are never chosen between: a magnetic file, or a nuclear one whose cell "
                  "needs the parent, is refused (MagCifError; issue #1063, item 2), and any "
                  "other nuclear file is read without the parent (CIF_PARENT_CONTRADICTED); "
                  "two symbols differ only if both can be read, so one gemmi cannot read "
                  "(the long form P 21/n 21/m 21/a) is said to be unread, and the "
                  "dictionary's _alt item is the one used"),
        response="info",
        responds=("note that the parent symbol came from a tag no dictionary defines, or "
                  "that a second symbol was not read; the phase is the one the _alt tag "
                  "would have built")),
    Row("CIF_MAGNETIC_SPHERICAL_ESD_NOT_STORED", "code", tier=1, ambiguity=1,
        evidence=('a record of a value not carried: read the raise site at magcif.py:2010-2020 '
                  "and _components_from_row's docstring (magcif.py:1250-1260); fires exactly "
                  'when a moment is stated only in spherical form with su values; (modulus, '
                  'polar, azimuth) to components is nonlinear and singular on the pole, so the '
                  "su are not propagated and the components carry stderr=None; a Cartesian row's "
                  'su go through the linear conversion and are kept (tests/test_magcif.py)'),
        grounds=('Arithmetic: a linear propagation of a spherical su is not exact and is '
                 'undefined at the pole, so the components carry no esd rather than a wrong one, '
                 "the package's absent-not-zero rule."),
        response='info',
        responds=('note that the moment components carry no esd from the file; restate the row '
                  "in crystal-axis or Cartesian form if the file's esd is wanted")),
    Row("CIF_MAGNETIC_SYMMFORM", "code", tier=1, ambiguity=3,
        evidence=('read the raise site at magcif.py:2021-2040: fires on every site that states '
                  "_atom_site_moment.symmform; it compares the symmform's free-parameter count "
                  "with the rank of the moment subspace the file's own operators allow; level "
                  'info when they agree or the string is unreadable, warning when they differ; '
                  'no value moves, the derived subspace is used either way '
                  '(tests/test_magcif.py)'),
        grounds=("Arithmetic: two counts of one site's free moment components compared exactly; "
                 "the model always takes the operators' subspace.")),
    Row("CIF_MAGNETIC_UNIDENTIFIED", "code", tier=1, ambiguity=1,
        evidence=('a record of an absence: read the raise site at magcif.py:2385-2392; fires '
                  'exactly when MagneticSymmetry.uni_number is None, i.e. operators.identify '
                  "could not match the operator list to one of the 1651 groups in spglib's "
                  'database (three are missing from spglib 2.7.0, magcif.py:781-783); no value '
                  'is changed or chosen. No test names the code (grep of tests/, 2026-11-17).'),
        grounds=('Arithmetic: a database lookup that finds nothing leaves the field empty and '
                 'says so.'),
        response='info',
        responds='note that no UNI number is recorded for the magnetic group; nothing to do'),
    Row("CIF_PARENT_NOT_KEPT", "code", tier=1, ambiguity=1,
        evidence=("a record of a value not carried: a nuclear file states "
                  "_parent_space_group.name_H-M_alt or .child_transform_Pp_abc (cif_mag.dic "
                  "0.9.9 allows both for a non-magnetic child) and the child's group has a "
                  "tabulated type, so its own cell constraints hold and Phase.parent_cell "
                  "stays None; whether the file's operations fit that parent is computed, "
                  "never assumed. A caller whose child held parent_cell and expects it back is "
                  "the dissenter: the phase refines the same crystal without it, and rebuilding "
                  "it would hold a cell every such file leaves free today (issue #2466; "
                  "tests/test_cif_parent.py)"),
        response="info",
        responds=("read the phase as the child alone; restate it with displacive_statement "
                  "to refine the parent's cell or the mode amplitudes")),
    Row("CIF_PARENT_CONTRADICTED", "code", tier=1, ambiguity=3,
        evidence=("arithmetic and a record: a nuclear file states a parent, "
                  "_parent_space_group.name_H-M_alt with .child_transform_Pp_abc, that the "
                  "file's own operations are not a child of at any origin or on any axes its "
                  "type is tabulated on (a group-membership test, computed), or two parent "
                  "symbols that both read and name different settings; the child's group has a "
                  "tabulated type, so its own cell constraints hold and nothing built uses the "
                  "parent. The parent is dropped and every side is quoted; which is wrong is "
                  "outside the file, and where the operations fit one of two symbols and not "
                  "the other the message says so. The magCIF "
                  "reader already lets its operators decide over a parent item it ignores "
                  "(magcif.IGNORED_TAGS, silently) and warns on a site multiplicity that "
                  "disagrees. The dissenter is a user "
                  "whose file's space group was edited by hand: the parent can be what shows "
                  "it, so the message says any of the symbol, the transform and "
                  "the child's group may be wrong. A child whose group is not tabulated, a "
                  "magnetic file and writing are refused as before (tests/test_cif_parent.py)"),
        response="warning",
        responds=("hold back the cell and the coordinates until the space group, the "
                  "parent's symbol and the transform are checked against the source of the "
                  "structure; the phase was read in its own group")),
    Row("CIF_SITE_LISTED_TWICE", "code", tier=1, ambiguity=1,
        evidence=('read the raise site at cif.py:465-535 (_drop_listed_twice) and its pair '
                  'finder cif.py:414-440: fires when a listed site of the same species lies '
                  'within DUPLICATE_COORD_TOL (0.005 of a cell edge, per axis) of an image of '
                  'another, their occupancies sum past 1 + OCCUPANCY_TOLERANCE, and nothing else tells them apart (occupancy to '
                  'OCCUPANCY_TOLERANCE, B and U^ij to DUPLICATE_U_TOLERANCE, disorder assembly '
                  'and group exactly, and the image moment where either carries one); the copy '
                  'is dropped; any difference is refused by name '
                  '(tests/test_cif_sites_coincide.py::test_an_orbit_listed_twice_is_counted_once, '
                  '::test_an_orbit_listed_twice_with_two_occupancies_is_refused, '
                  '::test_a_copy_that_differs_in_displacement_or_disorder_is_refused). Practice: '
                  'GSAS-II 5.8.4 keeps both rows and warns only on a repeated label '
                  '(imports/G2phase_CIF.py:583-586), so it counts the orbit twice.'),
        grounds=('Arithmetic: two statements identical in every field describe one orbit, and '
                 'counting it twice overfills the position; the three thresholds that decide '
                 "'identical' are tiered on their own rows."),
        response='warning',
        responds=('check the two labels against the source before quoting an occupancy, a '
                  'density or a weight fraction, since one copy of the orbit was dropped')),
    Row("CIF_SITE_MULTIPLICITY_DISAGREES", "code", tier=1, ambiguity=3,
        evidence=('read the raise site at cif.py:1395-1478 (_snap_to_stated_multiplicity): fires '
                  "exactly when a site's _atom_site_symmetry_multiplicity (or Wyckoff symbol) "
                  'differs from the multiplicity its coordinates give, and no move within '
                  'CIF_STATED_MULTIPLICITY_SNAP_TOL reaches the stated one (or the stated one is '
                  'larger); nothing moves '
                  '(tests/test_cif_stated_columns.py::test_a_stated_multiplicity_the_coordinates_cannot_reach_is_named). '
                  "Practice: GSAS-II 5.8.4 reports the same disagreement by default, 'CIF "
                  "multiplicity (m) differs from calculated (n)', and moves nothing "
                  '(imports/G2phase_CIF.py:572-578).'),
        grounds=("Arithmetic: two of the file's own statements about one site compared exactly, "
                 'reported as GSAS-II reports it; which is wrong is outside the file.'),
        response='warning',
        responds=("check the site's multiplicity and the setting against the source before "
                  'quoting a weight fraction, a density or an occupancy')),
    Row("CIF_SITE_TWINS_MERGED", "code", tier=1, ambiguity=1,
        evidence=('read the raise site at cif.py:346-410 (_merge_twins) and '
                  'twins.applied_twin_merges: fires exactly when a site sits within '
                  'TWIN_COORD_TOL (tier 1 row) of a special position and the occupancy summed '
                  'over the atoms its images put at that place, each times images-before over '
                  'images-after, is above 1; the site is read on the special position with its '
                  'stated occupancy; at most 1 the site is kept and SITE_TWINS_KEPT gives both '
                  'readings; a split site whose images stay apart is untouched '
                  '(tests/test_site_twins_merged.py::test_the_cif_route_merges_where_the_site_would_overfill, '
                  '::test_the_cif_route_keeps_a_half_occupied_site_and_says_both_readings, '
                  '::test_a_split_site_is_left_split). Practice: GSAS-II 5.8.4 counts a site as '
                  'special only when its images coincide to 2e-4 per coordinate '
                  '(GSASIIspc.py:2236-2240), so a site 1e-3 off its mirror scatters as two atoms '
                  'there; no program checked merges it.'),
        grounds=('Physics: atoms that would put more than one atom at one place cannot be what '
                 'the file means, and the only reading that keeps the stated occupancy is the '
                 "special position; the reach is TWIN_COORD_TOL's tier-1 row."),
        response='warning',
        responds=("check the site's coordinates against the source before quoting an occupancy, "
                  'a density or a weight fraction, since the site now puts fewer atoms in the '
                  'cell')),
    Row("CIF_SPECIES_NORMALISED", "code", tier=1, ambiguity=1,
        evidence=('read the raise site at cif.py:1076-1085 and normalize_cif_species '
                  '(cif.py:131-160): fires exactly when an atom-type symbol in a sign-first '
                  "charge ('O-2', 'Ni+3') or a site label in the type column ('O1') was "
                  'respelled to the canonical element-then-charge form, and only where the '
                  'respelling resolves in the form-factor table; element and charge are kept; '
                  "'T1' (a zeolite T site) and unresolvable symbols pass through to fail by name "
                  '(tests/test_robustness_external.py, tests/test_cif_sites_coincide.py; fires '
                  'on tests/data/cod_9007744.cif). Practice: GSAS-II 5.8.4 respells every type '
                  'symbol to its own sign-first form (GSASIIElem.py:253-265 FixValence, '
                  'imports/G2phase_CIF.py:579) and takes the element from the label when the '
                  'type is missing (G2phase_CIF.py:555-561), both silently.'),
        grounds=('Arithmetic: the respelling changes no element and no charge, only their order '
                 'in the string, and GSAS-II respells type symbols by default.'),
        response='info',
        responds='note which type symbols were respelled and to what; nothing to do'),
    Row("COMPARISON_UNCONVERGED", "code", tier=1, ambiguity=1,
        response="warning",
        responds=("read the comparison's delta_bic and t-ratios as not quotable, run the "
                  "fit it names on to convergence and compare again"),
        evidence=("arithmetic: fires exactly when either fit of a nested comparison has a "
                  "status other than 'converged', or the fuller fit's minimised cost "
                  "(the last stage's cost_final: data chi2 plus restraint and penalty rows) sits above the "
                  "restricted one's by more than report.layer2.NESTED_COST_MARGIN (a model that "
                  "contains another can reproduce it, so at both optima S_full <= "
                  "S_restricted; the data chi2 alone carries no such bound; "
                  "report.layer2._chi2_ordered, on distortion.py's restart precedent); "
                  "the margin is tiered on its own row; flags and refuses nothing, since a budget stop can "
                  "sit on the optimum (issue #1685: max_iter=2 from Biso 8 stops at the "
                  "converged chi2); raised by compare_freed, predict_then_verify's "
                  "comparison and rigid_body_misfit (WP-2220)")),
    Row("CONSTRAINT_ACTIVE", "code", tier=1, ambiguity=1,
        response="info",
        responds=("note which width the floor held; the next fit's start decides whether it "
                  "holds again"),
        scope=('microstructure', 'calibration'),
        evidence=("arithmetic: counts the LM steps held against a built-in linear inequality "
                  "(the Stephens cone, Gamma_G^2 >= 1e-8) in the final stage; fires exactly "
                  "when the count is above zero; the inequalities are physics (a variance "
                  "cannot be negative); gates nothing")),
    Row("COVARIANCE_DIRECTION_DISCARDED", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: names the parameters sharing a direction the covariance build "
                  "dropped under PINV_RCOND (tier 1), a set no FLAT_DIRECTION pair already "
                  "holds, whose esds the solve left absent (WP-2219; "
                  "least_squares._guarded_covariance, staged.outcome_discarded_directions); "
                  "a parameter that is not estimable has no standard error (Searle 1971 p. 169; "
                  "R lm prints NA), where GSAS-II and TOPAS quote the truncated-SVD esd "
                  "(docs/practice.md)")),
    Row("COVARIANCE_UNAVAILABLE", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: fires exactly when the esd calculation raised after the "
                  "solver returned (refine.py _covariance_diagnostics), so the stage's "
                  "values stand with no esds")),
    Row("DATA_SUPPORT_LOW", "code"),
    Row("DECLARED_RANGE_NOT_RESTORED", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: an older file's hand-set parameter has no limits and "
                  "migration found no declared range for its path (schemas/migrate.py "
                  "_not_restored_note); fires exactly then; a record of what migration did")),
    Row("DECLARED_RANGE_RESTORED", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: migration restored the declared range of an older file's "
                  "hand-set parameter (schemas/migrate.py _restored_note), a warning where "
                  "the value sits on the restored limit; its level is computed, so it keeps "
                  "no response until split")),
    Row("DISPERSION_NEGLECTED", "code"),
    Row("DISTORTION_READING_UNDECIDED", "code", tier=1, ambiguity=3,
        response="warning",
        responds=("do not quote the block totals as the size of the distortion before deciding: "
                  "keep the refined amplitudes, or set an equivalent vector and refit"),
        evidence=("fires when the parameters are not themselves a shortest reading of the fitted "
                  "structure and the shorter one is open: a paired atom has a second image equally "
                  "near, a second pairing is as short, or the decomposed amplitudes do not rebuild "
                  "the paired field up to one uniform translation; each is an equality of lengths "
                  "to _RESIDUAL_TOL, a round-off bound. The totals stay the parameters' own, which "
                  "can be far above the shortest vector of the crystal: on the P 3 m 1 child 36 of "
                  "70 undecided readings have one that moving whole atoms by symmetric lattice "
                  "steps finds and nearest images do not, up to 6.9 times shorter "
                  "(distortion.py fitted_reading; report/distortion.py _reading_undecided). "
                  "Verified on synthetic children only (hexagonal P 1 and P 3 m 1, cubic P 1, "
                  "tests/test_mode_pairing.py); no real fit has reached it"),
        grounds=("the pattern cannot tell: the vectors left open describe one crystal, so they "
                 "give the same pattern and chi2, and which one to quote is a convention of the "
                 "caller's. It reports and stops. The firing tests are arithmetic, and "
                 "amplitudes that do not rebuild the atoms describe another crystal, so those "
                 "are never offered")),
    Row("DISTORTION_LATTICE_SHIFTED", "code", tier=1, ambiguity=1,
        evidence=("fires when the fitted structure of a child on mode amplitudes, "
                  "paired with the record's reference images as mode_amplitudes pairs a "
                  "child (same element, nearest image and least total distance in the frozen "
                  "reference metric), puts some image with another image of its species or "
                  "a nonzero lattice vector away from the parameters' own displacement; "
                  "both tests are discrete (a permutation, and components rounded to the "
                  "integers they equal to round-off). The reading is taken only where it is "
                  "settled, each to _RESIDUAL_TOL: no second image as near, no second pairing "
                  "as short, and amplitudes that rebuild the paired field; else "
                  "DISTORTION_READING_UNDECIDED fires in its place. The "
                  "totals then read the decomposed amplitudes, the esd and T2 through their "
                  "linear map (distortion.py fitted_reading; report/distortion.py "
                  "distortion_totals; tests/test_distortion_wrapped_readout.py)"),
        grounds=("Arithmetic: a lattice translation moves no atom of the crystal, so the "
                 "pattern and chi2 are the same and the block norms of the parameter vector "
                 "describe no displacement the crystal has; no competent refiner would quote "
                 "a 49 A block of a crystal whose atoms moved under 0.5 A. Dissenter: none "
                 "named. The parameters keep the fit's values: rewriting them is the "
                 "caller's set_values."),
        response='info',
        responds=("quote the reported totals; to seed a next fit or a series step on the "
                  "decomposed amplitudes, run the suggestion's set_values; nothing else to "
                  "do")),
    Row("EXTINCTION_CONDITIONS_PARTIAL", "code"),
    Row("EXTINCTION_FORBIDDEN_INTENSITY", "code"),
    Row("EXTINCTION_GROUPS_NOT_SEPARABLE", "code"),
    Row("EXTINCTION_PRIOR_APPLIED", "code"),
    Row("EXTINCTION_SCREEN_FAILED", "code"),
    Row("EXTINCTION_SCREEN_UNRELIABLE", "code", tier=3, ambiguity=2,
        evidence=("warning; fires when the absence-free reference fit leaves more than "
                  "REFERENCE_NET_RWP_MAX of the net weighted power unexplained; the silent side "
                  "holds on four real families; the firing side is shown on synthetic Si and on "
                  "CPD corundum at x1.02 (0.87) and the GSAS-II FAP at x0.99 (0.85), and on "
                  "synthetic Si at x1.015 (0.78), all under the Pawley prefit (WP-2062, "
                  "2026-12-02; about 1.00 under the Le Bail one). Its one measured miss, "
                  "PbSO4 X-ray at x0.99, is gone: that cell now prefits into the basin and "
                  "reads 0.12"),
        grounds=("Withholds the pick and keeps the ranking, and no default path calls the "
                 "pick; ruled 2026-10-21 (PR #939)."),
        approved="2026-10-21", response="warning",
        responds=("read the classes as a ranking only, since the reference fit they are "
                  "scored against does not model the allowed lines; refine the cell or the "
                  "profile and screen again before quoting a symbol")),
    Row("EXTINCTION_SYMBOL_AMBIGUOUS", "code"),
    Row("EXTRA_PEAK_NO_INTENSITY", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: a declared extra peak's area finished on its zero floor "
                  "within staged.BOUND_HIT_RTOL (tier 1); fires exactly then")),
    Row("EXTRA_PEAK_ON_REFLECTION", "code"),
    Row("FLAT_DIRECTION", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: fires at |rho| >= staged.FLAT_DIRECTION_RHO, 1 - 5e-4, the "
                  "half-width of rho's three-decimal print (tier 1), so it claims only "
                  "'1.000 as printed'")),
    Row("FLAT_DIRECTION_OMITTED", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: written by the printed view alone "
                  "(schemas.results._cap_one_code) when more than HIGH_CORRELATION_MAX "
                  "FLAT_DIRECTION rows are stored, counting exactly the rows left out, none "
                  "stronger than any row shown; the stored list keeps them all "
                  "(tests/test_walking_bounds.py::test_each_pair_keyed_code_is_capped_on_its_own_budget); "
                  "it keeps no response while the walk cannot read the level of a code "
                  "raised through _CAPPED_PAIR_CODES")),
    Row("FLOOR_HIT", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: the zero-floor half of staged.bound_findings (a scale or "
                  "width that cannot go negative, or W's clamp), tested as BOUND_HIT is; the "
                  "code tiers its own part and the threshold keeps its row, as "
                  "STAGE_SLOW_DESCENT does; settled by Claude 2026-11-17 (WP-2005)"),
        response="warning",
        responds=("quote an upper limit, not a value, for the parameter on its floor, and "
                  "check whatever trades against it before quoting an ADP, an occupancy or "
                  "a scale")),
    Row("FROZEN_COMPILE_STALE", "code"),
    Row("FULLPROF_BINDING_LIMIT_NOT_APPLIED", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: fires once per LINE-47 hard limit (FullProf manual p. 126) "
                  "that limit_readings does not apply and whose value, the first from the "
                  "top carrying its parameter number at multiplier +1, lies on or past an "
                  "end of the interval as the file prints both; FullProf clamps such a "
                  "parameter in least squares (fp2k 8.20 on its own ce1.pcr, "
                  "docs/practice.md), so a value on the limit is an answer that rested on it, "
                  "and a value past it is one FullProf, rerun on the file, would hold at "
                  "the limit (a reading: practice.md does not state the starting value); the "
                  "level is io/CLAUDE.md's for a flag the model cannot honour; acts on "
                  "nothing"),
        response="warning",
        responds=("before comparing a refined cell, Biso, scale or coordinate with the "
                  "file's, hold the named parameter inside the limit (its min and max) "
                  "or say the two fits differ by it"),
        scope=("all",)),
    Row("FULLPROF_LIMITS_NOT_APPLIED", "code", tier=1, ambiguity=1,
        evidence=("info; a record of what a read did not carry: fires once per LINE-47 "
                  "hard limit (FullProf manual p. 126, NUMPAR LowLIMIT HighLIMIT) that "
                  "limit_readings does not apply, where the file's value is inside it, "
                  "with the reason (no entry in FullProf's units, March r or W at 0, a "
                  "multiplier other than +1, IBOUND 1, a symmetry-tied cell entry); "
                  "acts on nothing"),
        response="info",
        responds=("decide whether the parameter it names should be held inside the "
                  "limit, and set that Parameter's min and max if so"),
        scope=("all",)),
    Row("FULLPROF_BACKGROUND_STRAIGHTENED", "code", tier=1, ambiguity=1,
        response="info",
        responds=("nothing, or switch the manual background to straight lines before "
                  "writing: the .pcr's curve between points differs from rietx's spline"),
        evidence=("info; a record of what a write changed: from_structure writes a manual "
                  "background's points as Nba >= 2 linear interpolation (FullProf manual "
                  "p. 69) with each height's codeword, and fires exactly when the curve was "
                  "the cubic spline, since read_fullprof_pcr refuses Nba below -5, where the "
                  "manual's spline code and the release notes' -4 and -5 cannot both hold; "
                  "acts on nothing (WP-2382)")),
    Row("EXPORT_SETTING_CHANGED", "code", tier=1, ambiguity=1,
        evidence=("a record of what a write did: fires only under a writer's "
                  "strict=False (io/projects/export_loss.py), once per model setting "
                  "the format has no exact statement for, where strict=True would "
                  "refuse, so the other program computes a different pattern from "
                  "the file; each site and its message are "
                  "tests/test_export_loss.py's; acts on nothing"),
        grounds=("The maintainer's ruling of 2026-12-17 (WP-2378): export anyway, "
                 "without those settings, closest equivalent offered."),
        response="warning",
        responds=("hold back a cell, width, intensity or occupancy the other "
                  "program refines from this file until the named setting is set "
                  "there, since its pattern differs from rietx's")),
    Row("EXPORT_NOT_READ_BACK", "code", tier=1, ambiguity=1,
        evidence=("a record of what a write did: fires only under a writer's "
                  "strict=False (io/projects/export_loss.py) where the file states a "
                  "setting exactly in the other program's own terms (FullProf's "
                  "Occ = occ*m/M, manual p. 102; zero f', f'' under ITY = 2) that "
                  "rietx's reader of that format does not read back; "
                  "tests/test_export_loss.py; acts on nothing"),
        grounds=("The maintainer's ruling of 2026-12-17 (WP-2378), and the format's "
                 "own definition of the field."),
        response="info",
        responds="nothing in the other program; keep the rietx project as the record"),
    Row("FULLPROF_LIMITS_NOT_WRITTEN", "code", tier=1, ambiguity=1,
        evidence=("info; a record of what a write did not carry: from_structure writes "
                  "each cell edge's and Biso's finite two-sided bound as a LINE-47 hard "
                  "limit (FullProf manual p. 126) on the parameter's own codeword "
                  "number, and fires once per bound that _limit_not_written finds no "
                  "limit can hold (a held parameter has no codeword number, a one-sided "
                  "bound is not an interval, a cell entry the space group ties or fixes, "
                  "a rhombohedral cell restated on hexagonal axes), with the reason; the "
                  "round trip of the rest is tests/test_projects_fullprof_flags.py "
                  "test_bounds_the_reader_set_survive_a_write_and_a_read; acts on "
                  "nothing"),
        grounds=("The format has no other statement of a bound, so the omission is "
                 "forced and listed."),
        response="info",
        responds=("set the bound in FullProf, or free the parameter in rietx before "
                  "writing so that the limit can be written"),
        scope=("all",)),
    Row("FULLPROF_MAGNETIC_PHASE_OMITTED", "code", tier='caller', ambiguity=1,
        evidence=('caller: raised only under nuclear_only=True (fullprof.py to_structure '
                  'signature, default False; grep 2026-11-17 finds no caller in src/ passing '
                  'True, only help.py:2379 and the docstrings); read the two sites at '
                  'fullprof.py:3730 (a Jbt 10 phase whose moments were left off) and :3743 (a '
                  "pure magnetic phase); each reports the requested omission with the phase's "
                  'R_Bragg and changes no value'),
        grounds=('The caller declared the nuclear subset by name and the package chose nothing '
                 'inside it.')),
    Row("FULLPROF_MAGNETIC_PHASE_READ", "code", tier=1, ambiguity=1,
        evidence=('read the site at fullprof.py:3694: fires when a Jbt = +-1 phase (or a Jbt 10 '
                  'pair) was read onto its nuclear counterpart by magnetic_reading, which is '
                  'equal-or-refuse: same cell to _MAGNETIC_MATCH_ATOL, every magnetic atom on a '
                  'nuclear site, Scale x f^2 equal, k = 0, axial moment matrices only, each '
                  "condition quoted from the FullProf manual's own statement of the format "
                  '(fullprof.py:2530-2560); the Jbt = -1 spherical form (M, phi, theta) is '
                  'converted only on an orthogonal cell and refused on others '
                  '(tests/test_projects_fullprof_magnetic.py::test_a_jbt_minus1_phase_on_an_orthogonal_cell_converts_the_spherical_form)'),
        grounds=("The format's own definition fixes the reading, and anything that is not that "
                 'reading is refused by name.'),
        response='info',
        responds=('note which sites carry moments and in which group, and check the '
                  'partial-moment flag if one is named')),
    Row("FULLPROF_OCCUPANCY_UNCHECKED", "code", tier=1, ambiguity=3,
        evidence=('read the site at fullprof.py:3515: fires exactly when a phase has one atom, '
                  'since the occupancy-ratio check compares that site with itself (one equation '
                  "in FullProf's one free common Occ factor); a probe (S/probe_single.py) on a "
                  'synthetic single-site .pcr fires it for F m -3 m, P 42/m n m and F d -3 m '
                  'alike. Since WP-2006 Ruling 8 it fires only where the reader chose an origin '
                  '(:1 or :2 resolved from a bare symbol), so F m -3 m raises nothing '
                  '(tests/test_projects_fullprof.py::test_a_single_site_phase_with_one_origin_setting_raises_nothing)'),
        grounds=('The arithmetic fact is exact, and it is raised only where a chosen origin '
                 'went untested.')),
    Row("FULLPROF_OCCUPANCY_UNEQUAL", "code", tier=1, ambiguity=3,
        evidence=("arithmetic: fires where a site's Occ x M_general/M_site lies below "
                  "another site's by more than the two half units of the last printed digits "
                  "(fullprof._occ_rounding, "
                  "cif.CIF_PRINTED_ROUNDING's rule) and by less than _OCCUPANCY_REFUSED_FROM; "
                  'the phase is built full, as main built it in silence '
                  '(tests/test_projects_fullprof.py::'
                  'test_an_occ_off_by_less_than_half_a_percent_is_read_and_warns and '
                  '::test_an_occ_off_by_its_own_rounding_warns_of_nothing)'),
        grounds=('The difference is exact. Whether it is a vacancy or a typed rounding (1/48 as '
                 '0.0208, off by 0.16 %) is not in the file, so the phase is read and the '
                 'difference stated (ruled 2026-12-22, WP-2006).'),
        response='warning',
        responds=("before quoting an occupancy, an ADP or a fraction of that phase, set a vacant "
                  "site's occ")),
    Row("FULLPROF_ORIGIN_CHOICE", "code", tier=2, ambiguity=1,
        evidence=('read the site at fullprof.py:3774 and normalize_space_group (:1176-1257): '
                  'FullProf writes no origin suffix, and for a symbol with two origins the '
                  "reader takes origin 2 (F D -3 M gives F d -3 m:2). FullProf's manual states "
                  "the same default: 'By default the program uses the setting with the inversion "
                  "centre at the origin' (FullProf Manual, note under the space-group symbol, "
                  'LINE 22), which is origin 2 for the centrosymmetric groups with two origins; '
                  'one corpus spinel file agrees '
                  '(tests/test_projects_fullprof.py::test_the_symbol_is_case_normalised_and_the_origin_chosen). '
                  'The reader then re-derives multiplicities under the setting and refuses the '
                  'phase if Occ x M_general/M_site stops agreeing. Checked 2026-11-17 in '
                  "FullProf 8.20's FullProf_Manual.pdf, the note after the space-group line of "
                  "the .pcr: 'By default the program uses the setting with the inversion centre "
                  "at the origin'."),
        grounds=("FullProf's documented default is the one the reader applies; no other program "
                 'reads a FullProf file.'),
        response='info',
        responds=('note which setting a bare symbol was read as and check it only if the '
                  'structure is not the standard description')),
    Row("FULLPROF_RHOMBOHEDRAL_AXES_ASSUMED", "code", tier=3, ambiguity=1,
        evidence=("warning; a .pcr states a bare R symbol beside a = b = c, "
                  "alpha = beta = gamma (fullprof._is_rhombohedral_metric), and the "
                  "reader builds the phase on rhombohedral axes, as "
                  "read_small_structure does for a CIF; FullProf.2k 8.50 reads the "
                  "same symbol on hexagonal axes and imposes 90/90/120 (#716), so "
                  "the program's own practice is the other reading"),
        grounds=("the cell states rhombohedral axes, the hexagonal reading turns it "
                 "into a different crystal, and pre-#733 rietx wrote such files; "
                 "kind 1 because FullProf's reading is a parser rule that imposes "
                 "other angles, never a second reading of this cell, and the "
                 "refusal the angle rule would give was ruled against; tested on "
                 "two synthetic R -3 c phases only, every corpus R phase being "
                 "hexagonal; ruled by the maintainer 2026-11-03 (WP-1911): read, "
                 "and notify"),
        approved="2026-11-03", response="warning",
        responds=("check the phase's cell against the intended structure, and quote "
                  "no cell or coordinate FullProf refined from this file, since "
                  "FullProf refined the hexagonal reading")),
    Row("FULLPROF_RHOMBOHEDRAL_RESTATED", "code", tier=1, ambiguity=1,
        evidence=("the writer's report, raised by symmetry.rhombohedral_restated_diagnostic "
                  "(symmetry.py:196-206, level 'warning' there; called at fullprof.py:4584): a "
                  'phase on rhombohedral axes is written on hexagonal axes (a, a, c, 90, 90, '
                  "120) with the scale divided by 9. The format forces it: 'At present "
                  "rhombohedral space groups must be given in the hexagonal description' "
                  '(FullProf Manual, note under LINE 22), and the 1/9 is the arithmetic of a '
                  "hexagonal cell's three-fold volume and multiplicities "
                  '(tests/test_projects_fullprof.py::test_a_rhombohedral_axes_phase_is_written_in_hexagonal_axes)'),
        grounds=('The target format admits only the hexagonal description, and the conversion is '
                 'exact.')),
    Row("FULLPROF_SPECIES_NORMALISED", "code", tier=1, ambiguity=1,
        evidence=('read the site at fullprof.py:3764 and normalise_species (:880-900): a record '
                  "of a respelling the format fixes: the file's species token is one this "
                  'program spells its own way, and the reader writes the IUCr spelling onto the '
                  'Structure and names both; fires once per distinct raw token that changed; '
                  'LINE-12 user b is checked against the Sears b of the isotope its NAM names '
                  '(_USER_B_ATOL_FM row)'),
        grounds="A spelling convention fixed by FullProf's own Typ grammar.",
        response='info',
        responds=('note the respelled species and check the isotope or ion only if the file '
                  'named one')),
    Row("FULLPROF_SPECIES_WRITTEN_NEUTRAL", "code", tier=1, ambiguity=1,
        evidence=("the writer's report from scattering.written_neutral_diagnostics "
                  "(scattering.py:341-379, level 'warning' there; called at fullprof.py:4590): "
                  "an ion that rietx's X-ray table lacks is written as its neutral atom, which "
                  'is what rietx itself computes for it (SPECIES_FALLBACK_NEUTRAL on a fit), and '
                  'the message gives the electron counts'),
        grounds=('The file states the atom rietx computed, so the two programs agree by '
                 'construction.')),
    Row("FULLPROF_TIE_DROPPED", "code", tier=1, ambiguity=1,
        evidence=('read the three sites at fullprof.py:3801, :3814 and :3843: a codeword tie the '
                  'Structure cannot hold is not carried. Arm 1 (:3801) fires only under '
                  "drop_parameter_ties=True (default False, the caller's declared choice); arm 2 "
                  '(:3814) a cross-atom tie the caller can restore in one unambiguous tie_equal '
                  'call (atom_tie_recoverability); arm 3 :3843 a cell tie the space group does '
                  'not reproduce (cell_parameter_ties, _symmetry_reproduces). An ambiguous atom '
                  'tie is refused, never dropped '
                  '(tests/test_projects_fullprof.py::test_an_ambiguous_cross_atom_tie_still_refuses)'),
        grounds=('The Structure has no tie field, so a loss is forced by the model and each arm '
                 'names the restoring call.')),
    Row("GEOMETRY_UNSTATED", "code", tier=3, ambiguity=3,
        evidence=("warning; fires on every fit whose Geometry.kind is 'unstated', the default "
                  "of a hand-built Geometry (WP-2015) and what a .prm, or a .instprm with no "
                  "Diff-type, reads as (ruled 2026-12-22, WP-2006). Under it no displacement, "
                  "transparency, capillary offset or absorption is applied or freed, and on a "
                  "Bragg-Brentano "
                  "pattern a displacement fitted as a zero leaves a tan-theta remainder the "
                  "cell absorbs (measured, WP-2015: NIST SRM 660c's cell 70 ppm above its reference "
                  "with the displacement held, 12 ppm below with it freed in place of the zero; issue #1233). TOPAS applies "
                  "no geometry correction unless a macro names it (Technical Reference v9 "
                  "§ 1.3); GSAS-II 5.8.4 always picks a geometry (GSASIIfiles.py:509-519), "
                  "by wavelength count where a file states none (:252-261, :418-420)"),
        grounds=("The geometry is a fact about the caller's instrument, outside the pattern; "
                 "with none stated nothing geometry-specific is acted on, and the user is "
                 "told to state it as a warning/notification (B9, ruled 2026-10-19)."),
        approved="2026-10-19", response="warning",
        responds=("state instrument.geometry.kind and refit before quoting a cell, since a "
                  "position aberration the stated geometry has was left unmodelled")),
    Row("GSAS2_CIF_DEUTERIUM_AS_D", "code", tier=1, ambiguity=1,
        evidence=('read the site at gsas2.py:2131: fires when deuterium sites are written as D '
                  "(2H respelled). D is the symbol GSAS-II's importer reads as deuterium, and "
                  "the message records that GSAS-II scatters D at b = 6.681 fm against rietx's "
                  'Sears 6.671 fm '
                  '(tests/test_projects_gsas2.py::test_a_deuterium_site_is_named_with_gsas2s_own_b)'),
        grounds=("The importer's grammar fixes the spelling; the two tables' b values are "
                 'stated, not chosen between.'),
        response='info',
        responds=('note that GSAS-II will scatter these sites at its own b, 0.01 fm above '
                  "rietx's, when comparing intensities")),
    Row("GSAS2_CIF_FIELD_NOT_WRITTEN", "code", tier=1, ambiguity=1,
        evidence=('read the site at gsas2._report_cif: since WP-2006 Ruling 9 it fires only where a phase '
                  'carries a Stephens block, March-Dollase, texture, extinction or restraints, '
                  'each named; what no CIF states for any model (refine flags, phase scale, '
                  'sample broadening) is in from_structure\'s docstring and the help entry '
                  '(tests/test_projects_gsas2.py::test_the_phase_cif_says_what_it_could_not_state, '
                  'which also writes the silent case)'),
        grounds='The target format has no field for them, so the omission is forced.'),
    Row("GSAS2_CIF_RHOMBOHEDRAL_RESTATED", "code", tier=1, ambiguity=1,
        evidence=("the writer's report from symmetry.rhombohedral_restated_diagnostic (called at "
                  "gsas2.py:2022, level 'warning' in the helper): a rhombohedral-axes phase is "
                  'restated on hexagonal axes because GSAS-II reads the bare R symbol as gemmi '
                  'does, on hexagonal axes (gsas2.py:2010-2014, measured on 5.8.4 as a black '
                  'box)'),
        grounds=('The target program reads the symbol on hexagonal axes only, so the restatement '
                 'is forced and exact.')),
    Row("GSAS2_CIF_SETTING_IN_OPERATORS", "code", tier=1, ambiguity=1,
        evidence=('read the site at gsas2.py:2141: fires when the bare symbol would be read two '
                  'ways (setting_alternatives gives other origin choices) and the CIF states the '
                  'setting in _symmetry_space_group_name_H-M, the alt name and the operators; R '
                  "axes are excluded because they are restated. Measured on GSAS-II's own "
                  'importer '
                  '(tests/test_projects_gsas2.py::test_the_setting_travels_in_the_operations_and_in_the_alt_symbol)'),
        grounds=('Writing the operators makes the importer read the stated setting, so the act '
                 'is exact.'),
        response='info',
        responds=('note that the setting travels in the operators, and nothing else, for the '
                  'named phases')),
    Row("GSAS2_CIF_SPECIES_WRITTEN_NEUTRAL", "code", tier=1, ambiguity=1,
        evidence=("the writer's report from scattering.written_neutral_diagnostics (called at "
                  "gsas2.py:2025, level 'warning' in the helper): as "
                  'FULLPROF_SPECIES_WRITTEN_NEUTRAL'),
        grounds='As for the FullProf writer.'),
    Row("GSAS2_GPX_BACKGROUND_NOT_CARRIED", "code", tier=1, ambiguity=1,
        evidence=('read the site at gsas2.py:1404: fires once per histogram with a fitted '
                  'background; the coefficients stay on model.histograms[...].background and the '
                  "Structure/Instrument built carries no background. GSAS-II's Chebyshev, Debye "
                  "and peak terms are not rietx's, so there is nothing to carry (a record of a "
                  'field the model has no place for)'),
        grounds='No equivalent background exists to receive the values.',
        response='info',
        responds=('choose and refine a background, since the built instrument starts with none '
                  "of the file's")),
    Row("GSAS2_GPX_CONSTRAINT_NOT_CARRIED", "code", tier=1, ambiguity=1,
        evidence=('read the site at gsas2.py:1462: fires when the project states constraints; '
                  'none is applied, all stay on model.constraints, the equivalences are counted. '
                  'The built model has more free parameters than the refinement the file records '
                  '(tests/test_projects_gsas2.py::test_the_constraints_are_resolved_into_names)'),
        grounds='The Structure carries no constraint field, so the loss is forced and named.'),
    Row("GSAS2_GPX_COORDINATES_SYMMETRY_FIXED", "code", tier=1, ambiguity=1,
        evidence=("read the site at gsas2.py:1852: fires when sites carry GSAS-II's X refine "
                  'flag but sit on fully fixed special positions, where a coordinate cannot move '
                  'by symmetry (the dof set is empty); arithmetic from the site symmetry, and '
                  'the same reading as GSAS_EXP_COORDINATES_SYMMETRY_FIXED'),
        grounds='Site symmetry fixes it.',
        response='info',
        responds='nothing, the flag cannot refine anything on a fixed position'),
    Row("GSAS2_GPX_ITEM_NOT_READ", "code", tier=1, ambiguity=1,
        evidence=('read the site at gsas2.py:1398: one warning per entry of model.unsupported, '
                  "the reader's own list of .gpx constructs it did not build (with the reason); "
                  'a record of a capability limit, naming each item'),
        grounds='A capability limit of the reader, reported item by item.'),
    Row("GSAS2_GPX_PHASE_MAGNETIC", "code", tier=1, ambiguity=1,
        evidence=('read the two sites at gsas2.py:1423 (a magnetic phase is not built; level '
                  'warning) and :1449 (a nuclear phase carries a magPhases partner: warning '
                  'where the project holds a magnetic phase, info where it holds none; the level '
                  'is chosen at run time). Both record a phase type the reader does not build as '
                  'magnetic'),
        grounds='A capability limit, with the level depending on a project fact.'),
    Row("GSAS2_GPX_SCALE_NOT_COMPARABLE", "code", tier="invariant", ambiguity=1,
        evidence=('the phase scale is seeded at 1e-3 (inline literal) and the file\'s own scale is '
                  'quoted, never carried, since every code normalises it differently. The start '
                  'is answer-invariant (WP-2006 Ruling 20, measured 2026-12-12 on FAP, GSAS\'s '
                  'LabData tutorial read through to_structure): from 1e-6, 1e-3, '
                  'seed_phase_scales\' 1.5e-3 and 1.0, under the GSAS protocol plan and under '
                  'the default plan, every answer agrees with the 1e-3 one to 4e-8 esd and Rwp '
                  'to six figures (scale, a, c, Biso, displacement, lor_size); '
                  'tests/test_acceptance_fap.py::test_the_readers_scale_start_is_answer_invariant'),
        grounds='A start every measured start reaches the same answer from.'),
    Row("GSAS2_GPX_SETTING_FROM_OPERATORS", "code", tier=1, ambiguity=1,
        evidence=("read the site at gsas2.py:1374: fires when the project's operators settle a "
                  'two-setting symbol; the setting is read from the operators, and the message '
                  "says whether they confirm or overturn the bare symbol's reading. The "
                  "operators are the file's own statement of the setting, so this is "
                  'deterministic '
                  '(tests/test_projects_gsas2.py::test_the_operators_settle_a_symbol_that_names_two_settings, '
                  '::test_reading_the_setting_is_reported_rather_than_done_in_silence)'),
        grounds='The operators state the setting; reading them is not a choice.',
        response='info',
        responds=('note which setting the operators gave and whether it differs from the bare '
                  "symbol's reading")),
    Row("GSAS2_GPX_SPECIES_NORMALISED", "code", tier=1, ambiguity=1,
        evidence=('read the site at gsas2.py:1846: a record of a respelling the format fixes: '
                  "the file's species token is one this program spells its own way, and the "
                  'reader writes the IUCr spelling onto the Structure and names both; fires once '
                  "per distinct raw token that changed; where General['Isotope'] sets an isotope "
                  "the label becomes that isotope's own species"),
        grounds="GSAS-II's own species grammar fixes the spelling.",
        response='info',
        responds=('note the respelled species and, where an isotope was named, that it now '
                  'scatters as that isotope')),
    Row("GSAS2_GPX_TEXTURE_CONVERTED", "code", tier=1, ambiguity=1,
        evidence=('read the site at gsas2.py:1643 and _gsas2_texture (:1520-1650): a '
                  'spherical-harmonics texture is carried with each coefficient multiplied by '
                  'P_l(0) and, in the Laue classes -1, 2/m, 4/m, -3 and 6/m, by sqrt 2 on n != 0 '
                  "terms. Measured against GSAS-II's own SHPOcal over every Laue class "
                  '(tests/data/gsas2_sh_texture.json, made by '
                  'tests/data/make_gsas2_sh_texture.py) by '
                  'tests/test_projects_gsas2.py::test_a_carried_texture_is_gsas2s_multiplier; '
                  "only Bragg-Brentano histograms convert (GSAS-II's psi = 90 deg against "
                  "rietx's plate normal)"),
        grounds=("A convention conversion measured against the program's own output, and refused "
                 'where no constant converts.'),
        response='info',
        responds=("note that the texture coefficients are GSAS-II's rescaled, and refine them "
                  'from these starts')),
    Row("GSAS2_GPX_TEXTURE_NOT_CARRIED", "code", tier=1, ambiguity=1,
        evidence=('read the site at gsas2.py:1578 (note() inside _gsas2_texture): fires, at '
                  "warning where the texture is dropped for a reason and info where GSAS-II's P "
                  'is 1 at every reflection, when the histograms state different coefficients, a '
                  "histogram's sample angle follows theta (Debye-Scherrer), the order is odd, a "
                  "term is outside the Laue class, or GSAS-II 5.8.4's function is not invariant "
                  'in the group '
                  '(tests/test_projects_gsas2.py::test_a_texture_no_constant_converts_is_reported; '
                  'defects measured by noninvariant in gsas2_sh_texture.json)'),
        grounds=("Each reason is measured against the program's functions or follows from the "
                 'geometry.')),
    Row("GSAS2_INSTPRM_CONVENTION_ASSUMED", "code", tier=2, ambiguity=1,
        evidence=('read the site at instrument_profile.py:1596 and the reader at :1536-1541: '
                  "SH/L, GSAS-II's combined (S+H)/L, is split evenly into axial_sl = axial_hl = "
                  'SH/L / 2. GSAS-II evaluates the profile exactly so: pypowder.for:146 passes '
                  'SPH/2.0, SPH/2.0 as S/L and H/L to PSVFCJO (GSAS-II 5.8.4), and its own .prm '
                  'exporter writes S/L = H/L = SH/L/2 (G2export_pwdr.py:46); '
                  'tests/test_gsas2_instprm.py::test_a_real_neutron_calibration_reads_end_to_end '
                  'pins 0.045 each'),
        grounds=('The same split GSAS-II makes when it evaluates the file; no other program '
                 'stores a combined SH/L.'),
        response='info',
        responds=('note that the axial apertures are the even split, as GSAS-II itself evaluates '
                  'them')),
    Row("GSAS2_INSTPRM_FIELD_DROPPED", "code", tier=1, ambiguity=1,
        evidence=('info; one record per TOF .instprm read, listing the keys read and not carried '
                  '(instrument_tof.py:1152-1155). The list is built at instrument_tof.py:1104-1122 '
                  'from two sets: _INSTPRM_ZERO_ONLY keys (beta-q, sig-q, SH/L, Polariz., Lam), '
                  'which are carried only if exactly 0 and refused otherwise (a non-zero value '
                  'raises, instrument_tof.py:1108-1120), so a dropped one held 0.0; '
                  'and _INSTPRM_METADATA (Bank, fltPath, Azimuth), which carry no model '
                  'parameter (DIFC, DIFA, ZERO and the angle already fix the bank). Fires '
                  'exactly when one of those keys is present. Nothing a model number depends on '
                  'is dropped'),
        grounds=('Arithmetic: a zero-valued field the schema has no slot for loses nothing, and '
                 'a non-zero one is refused, so the record states what the format cannot hold.'),
        response='info',
        responds=('note which keys were read and not carried; nothing to do, their values were '
                  'zero or metadata'),
        scope=('calibration',)),
    Row("GSAS2_INSTPRM_LORENTZ_READ", "code", tier=1, ambiguity=1,
        evidence=('info; fires once per TOF .instprm read when Z, X or Y is non-zero, naming each '
                  'and the ProfileTOF field it filled (instrument_tof.py:1139-1151). GSAS-II\'s '
                  'documentation gives these keys no law. Measured against GSAS-II 5.8.4\'s own '
                  'simulation (WP-2331, docs/wp/2331-measure/; each key alone at two values on a '
                  'LaB6 bank, d 0.91-2.94 A): its reflection list\'s gamma is Z + X*d + Y*d^2 in us '
                  'to 8.6e-6 us, its own size term. The message also states the bank profile\'s '
                  'shape gap to GSAS-II, up to 3.3e-3 of peak height at eta 0.42 (the largest '
                  'Lorentzian share measured; it grows with eta) with every width equal; '
                  'rietx\'s shape equals the numerical convolution it defines to 3.6e-8. '
                  'tests/test_tof_axis.py::test_a_lorentzian_instprm_term_reads_as_the_width_gsas_ii_computes '
                  'pins the widths against GSAS-II\'s list'),
        grounds=('Measurement: the format\'s own reference output fixes the law (the root '
                 'CLAUDE.md rule for a foreign format\'s unit), and the iparm reader already reads '
                 'gam-0..2 into the same fields. Settled by Claude 2026-12-08 (WP-2331, S1), '
                 'checked blind.'),
        response='info',
        responds=('note which fields the keys filled; expect a fit compared with GSAS-II\'s to '
                  'differ by up to 0.33 % of peak height at a 40 % Lorentzian share, more above'),
        scope=('calibration',)),
    Row("GSAS2_INSTPRM_FIELD_NOT_READ", "code", tier=1, ambiguity=1,
        evidence=('read the site at instrument_profile.py:1626: fires when the file states items '
                  'the Instrument has no place for (Bank, InstrName, Polariz. on a neutron bank '
                  'where NeutronSource pins K = 1, Diff-type values GSAS-II does not name), each '
                  'named with its reason; a record of a field the model cannot hold'),
        grounds='No field exists to receive them.',
        response='info',
        responds='nothing, unless a named item was meant to change the profile'),
    Row("GSAS2_INSTPRM_FIELD_NOT_WRITTEN", "code", tier=1, ambiguity=1,
        evidence=('read the site at instrument_profile._instprm_write_reports: since WP-2006 Ruling 9 it '
                  'fires only where the instrument loses something, a geometry field away from '
                  'its default (_unwritten_geometry), a non-TCHZ shape, a monochromator box, a '
                  'peak tail, an extra component or a refine flag; what no .instprm states for any instrument '
                  '(background, absorption, displacement, transparency) is in the writer\'s '
                  'docstring and the help entry '
                  '(tests/test_gsas2_instprm.py::test_the_written_file_says_what_it_could_not_state, '
                  'which also writes the silent case)'),
        grounds='The format has no items for them.'),
    Row("GSAS2_INSTPRM_VALUE_DEFAULTED", "code", tier=1, ambiguity=1,
        evidence=('read the site at instrument_profile.py:1587: fires when an item the format '
                  "declares (INSTPRM_CW_SINGLE or _DOUBLET, GSAS-II's own key list) is absent "
                  'from the file, after skipping Bank, Lam/Lam1 spellings and Polariz. on '
                  "neutron; the absent items come back at the package's default and are named "
                  '(tests/test_gsas2_instprm.py::test_an_item_the_format_declares_and_a_file_omits_is_named)'),
        grounds=("Which items the format declares is the format's list, and the report names "
                 'each default taken.')),
    Row("GSAS2_INSTPRM_VALUE_FLOORED", "code", tier=1, ambiguity=1,
        evidence=('read the site at instrument_profile.py:1851: fires on write when SH/L '
                  '(axial_sl + axial_hl) is below INSTPRM_SHL_FLOOR = 0.002, which GSAS-II '
                  'applies itself (max(SH/L, 0.002) at GSASIIpwd.py:1645, :1863, :2806 in '
                  '5.8.4); the value is written as it stands and the message says GSAS-II will '
                  'floor it '
                  '(tests/test_gsas2_instprm.py::test_an_axial_sum_below_gsas_ii_own_floor_is_named)'),
        grounds=("The floor is the target program's own, so the report states what that program "
                 'will do.')),
    Row("GSAS2_INSTPRM_VALUE_MERGED", "code", tier=2, ambiguity=1,
        evidence=('read the site at instrument_profile.py:1840 and the sum at :1798: unequal '
                  'axial_sl and axial_hl are written as one SH/L = sl + hl, and read back as '
                  "half each. SH/L is GSAS-II's (S+H)/L (GSASIIpwd.py:820 docstring) and GSAS-II "
                  "evaluates S/L = H/L = SH/L/2 (pypowder.for:146), so the sum is the program's "
                  'own definition and the evenness is what it computes '
                  '(tests/test_gsas2_instprm.py::test_an_uneven_axial_pair_is_merged_and_the_merge_is_named)'),
        grounds="The program's definition of the single parameter fixes the sum."),
    Row("GSAS_BANK_COMMENTED", "code", tier=3, ambiguity=3,
        evidence=("info; io.formats.gsas.read_gsas: where a GSAS file has no live BANK "
                  "record, a commented one (a BANK line behind # carrying the whole loose "
                  "header, found by _bank_records) is read as the bank, and where names its "
                  "line. A commented record beside a live one is never read, since "
                  "commenting a bank out is how a person disables it. Origin: issue #230, "
                  "where a tool prepended # and the file fell to the xy reader with an x "
                  "axis 100x too large. No program does this: GSAS-II 5.8.4 "
                  "(G2pwd_fxye.py) skips every line starting with # and reports 'No BANK "
                  "records found'. One family: issue #230's reporter, one GSAS export tool "
                  "that prepends #; beyond the synthetic test no file on disk carries a "
                  "commented bank with no live one, and "
                  "tests/test_readers_robust.py::test_no_real_fixture_trips_a_check_on_what_"
                  "its_reader_hands_back shows it silent on all 13 real fixtures (9 "
                  "readers). Fails when the commented line is a stale header whose counts "
                  "no longer match the data below it: the strict parse then raises on the "
                  "count mismatch, so it fails loud, not wrong"),
        grounds=("Rare feature, judged on the judgement ground alone (the record's "
                 "rare-feature clause), one family: issue #230's export tool. Whether a "
                 "commented bank is the bank or a disabled one is the file author's "
                 "intent, outside the file, so a refiner who commented out the only bank "
                 "to disable the file would want GSAS-II's refusal; that caller has no "
                 "reason to open the file. The repair is rietx's own and says that it "
                 "read the commented record, at info, with its line. Ruled by Yue "
                 "2026-11-22 (WP-2006 § Rulings 17, 'All as recommended')."),
        approved="2026-11-22", response="info",
        responds=("note that the commented bank record was read as the bank; check it was "
                  "not commented out on purpose to disable the file")),
    Row("GSAS_EXP_BACKGROUND_NOT_CARRIED", "code", tier=1, ambiguity=1,
        evidence=('read the site at gsas.py:1324: fires once per histogram with a fitted GSAS '
                  'background function; the coefficients stay on '
                  'model.histograms[...].background (the function code is named from '
                  'BACKGROUND_FUNCTIONS); same ground as GSAS2_GPX_BACKGROUND_NOT_CARRIED'),
        grounds='No equivalent background exists to receive the values.',
        response='info',
        responds=('choose and refine a background, since the built instrument starts with none '
                  "of the file's")),
    Row("GSAS_EXP_COORDINATES_SYMMETRY_FIXED", "code", tier=1, ambiguity=1,
        evidence=("read the site at gsas.py:1638: fires when sites carry GSAS's X refine flag on "
                  'fully fixed special positions; site symmetry leaves no direction to refine'),
        grounds='Site symmetry fixes it.',
        response='info',
        responds='nothing, the flag cannot refine anything on a fixed position'),
    Row("GSAS_EXP_HISTOGRAM_NOT_READ", "code", tier=1, ambiguity=1,
        evidence=('read the site at gsas.py:1316: one warning per entry of model.unsupported, '
                  "the reader's own list of histogram constructs it did not read, each with its "
                  'reason; no where (the item is a histogram of the file, not a model path)'),
        grounds='A capability limit of the reader, named item by item.'),
    Row("GSAS_EXP_PHASE_MAGNETIC", "code", tier=1, ambiguity=1,
        evidence=('read the site at gsas.py:1337: fires per phase whose GSAS type is magnetic; '
                  'the cell and sites are on model.phases and no magnetism is built; a '
                  'capability limit'),
        grounds='No magnetic model is read from a .EXP.'),
    Row("GSAS_EXP_REFINE_FLAG_MERGED", "code", tier=3, ambiguity=3,
        evidence=("warning; io.projects.gsas.from_structure, through _merged_flag: GSAS "
                  "states one refine flag for a cell and one X per site, so where the "
                  "Structure holds some members of a group and frees others the writer "
                  "sets the flag when any member varies, and the file frees a parameter "
                  "the structure holds; where names each merged group. The merge is "
                  "forced by the format; the direction, free over held, is the writer's "
                  "choice, argued in _merged_flag's docstring only (a file saying the "
                  "cell refined carries more of the caller's protocol than one saying it "
                  "did not). tests/test_projects_gsas.py::test_a_flag_that_is_narrower_"
                  "than_the_model_merges_and_says_so asserts the any() direction without a "
                  "reference. Not measured on any dataset family; no case on disk. "
                  "Dissenter: a caller writing a structure whose held member is certified "
                  "(a calibrant cell) for GSAS, who needs it held; GSAS-II's own gpx has "
                  "the same one Cell[0] flag; no held-wins writer found written"),
        grounds=("Not unanimous: the other answers are to refuse or to write the group "
                 "held, and which one the caller wants is what the later GSAS run is "
                 "for, a fact outside the structure. Kept as rietx's own direction, "
                 "named group by group at warning so the caller can hold or free the "
                 "whole group before writing. Ruled by Yue 2026-11-22 (WP-2006 § Rulings "
                 "16, 'All as recommended')."),
        approved="2026-11-22", response="warning",
        responds=("before running GSAS on the file, hold or free each named group whole, "
                  "since the file frees a cell or coordinate the structure holds")),
    Row("GSAS_EXP_SCALE_NOT_COMPARABLE", "code", tier="invariant", ambiguity=1,
        evidence=('the phase scale is seeded at 1e-3 (inline literal) and the file\'s own scale is '
                  'quoted, never carried, since every code normalises it differently. The start '
                  'is answer-invariant (WP-2006 Ruling 20, measured 2026-12-12 on FAP, GSAS\'s '
                  'LabData tutorial read through to_structure): from 1e-6, 1e-3, '
                  'seed_phase_scales\' 1.5e-3 and 1.0, under the GSAS protocol plan and under '
                  'the default plan, every answer agrees with the 1e-3 one to 4e-8 esd and Rwp '
                  'to six figures (scale, a, c, Biso, displacement, lor_size); '
                  'tests/test_acceptance_fap.py::test_the_readers_scale_start_is_answer_invariant'),
        grounds='A start every measured start reaches the same answer from.'),
    Row("GSAS_EXP_SPECIES_NORMALISED", "code", tier=1, ambiguity=1,
        evidence=('read the site at gsas.py:1632: a record of a respelling the format fixes: the '
                  "file's species token is one this program spells its own way, and the reader "
                  'writes the IUCr spelling onto the Structure and names both; fires once per '
                  'distinct raw token that changed; GSAS spells species in upper case and with '
                  'its own ion tokens'),
        grounds="A spelling convention fixed by GSAS's grammar.",
        response='info',
        responds='note the respelled species and check the ion only if the file named one'),
    Row("GSAS_EXP_SPECIES_WRITTEN_NEUTRAL", "code", tier=1, ambiguity=1,
        evidence=("the writer's report from scattering.written_neutral_diagnostics (called at "
                  "gsas.py:2046, level 'warning' in the helper): as "
                  'FULLPROF_SPECIES_WRITTEN_NEUTRAL'),
        grounds='As for the FullProf writer.'),
    Row("GSAS_EXP_VALUE_NARROWED", "code", tier=1, ambiguity=1,
        evidence=('read the site at gsas.py:2028: fires when a value needs more characters than '
                  "a .EXP's fixed field (_WRITE_NUMBER) and was written to what fits; names the "
                  'largest change; arithmetic of the Fortran field width, and the '
                  'unit-cell-content record is excluded because the reader discards it'),
        grounds="The format's field width fixes how many digits can be written.",
        response='info',
        responds='nothing, unless the largest named change exceeds the precision you need'),
    Row("GSAS_FIELD_OVERFLOW", "code", tier=1, ambiguity=1,
        evidence=('read the site at gsas.py:218: fires per record whose field holds only '
                  'asterisks, a Fortran overflow; the field is optional and is read as absent '
                  '(tests/test_gsas_prm.py::test_an_overflowed_prcf_cutoff_is_reported_once); '
                  'the format defines asterisks as an overflow, so the field carries no value'),
        grounds="The format's overflow convention leaves no number to read."),
    Row("GSAS_IPARM_FIELD_DROPPED", "code", tier=1, ambiguity=1,
        evidence=('info; fires when a GSAS-I TOF .iparm holds a record or field the schema has '
                  'no slot for, listing them (instrument_tof.py:994-996). The fields it names '
                  'are CHKSUM (instrument_tof.py:559-560; the checksum algorithm is unpublished, '
                  'so it is read and never checked) and IECOR (no slot). A field the schema '
                  "could hold, or a non-zero slot beyond a function's coefficients, is refused "
                  'rather than dropped (instrument_tof.py:567-586, 726-742). Fires exactly when '
                  'such a field is present'),
        grounds=('Arithmetic: a checksum or a correction record with no model meaning is read, '
                 'named and not carried; a number the model needs is never in this list.'),
        response='info',
        responds=('note which records were read and not carried; nothing to do, none feeds a '
                  'model number'),
        scope=('calibration',)),
    Row("GSAS_IPARM_LEGACY_LAYOUT", "code", tier=2, ambiguity=1,
        evidence=('info; three sites, raised only by rietx.io.legacy.read_lansce_iparm '
                  '(lansce_iparm.py:238-270), which the strict reader points to and no default '
                  'path calls. (1) An 8-coefficient type-1 PRCF set is read as slots 1-8 of the '
                  'documented twelve. (2) A BNKPAR value one field too wide is re-read by '
                  'whitespace tokens. (3) A non-zero fifth ICOFF pair of ITYP 1/2 is carried as '
                  'written, nothing evaluating it. Sites 1 and 2 were measured against GSAS-II '
                  'v5.8.2 run as a black box, one sentinel per slot: slots 2,3,4,6,7 land under '
                  "alpha, beta-0, beta-1, sig-1, sig-2 exactly as the manual's order puts them, "
                  'slots 1,5,8 under no name, and GSAS-II reads the same BNKPAR record the same '
                  'way (lansce_iparm.py docstring; tests/test_lansce_iparm.py, synthetic files '
                  "at the layout's column widths, no real bank). GSAS-II 5.8.4 source agrees "
                  'with the strict order for function 1 (GSASIIfiles.py:308-318, PRCF1 slots 2-4 '
                  'and PRCF2 slots 2-3). Site 3 is arithmetic (value carried unchanged)'),
        grounds=('The same choice GSAS-II makes by default, measured against it on every slot, '
                 "and the manual's order for the three slots it leaves unnamed."),
        response='info',
        responds=('note which legacy deviation was accepted and that the values were read the '
                  'way GSAS-II reads them; nothing to do'),
        scope=('calibration',)),
    Row("GSAS_IPARM_PROFILE_DECLINED", "code", tier=1, ambiguity=1,
        evidence=('five sites, one of them either level (instrument_tof.py:621-666 and 701-724), '
                  'so levels is two literals and no response is proposed. (a) An unnumbered PRCF '
                  'set beside a numbered set, or one of several unnumbered sets, is declined '
                  '(warning when the bank has no numbered set, info otherwise): the manual numbers '
                  'sets 1..NTYP (Technical Manual p. 223), so which set it is the file does not '
                  'say. A lone unnumbered set is read as set 1 (GSAS_IPARM_SET_NUMBER_ASSUMED) '
                  'unless it is an 8-coefficient type-1 block, which only the legacy reader reads, '
                  'as a numbered set 1; that leaves the coefficients at zero (warning). (b) A bank '
                  'with no PRCF set leaves the profile coefficients at zero (warning). (c) Sets '
                  'other than 1 are not read, because set 1 is the default whatever its function '
                  '(p. 223) (info). (d) A default set of function 2, 4 or 5, which the package '
                  'does not evaluate, numbered or not, leaves the coefficients at zero (warning), '
                  'and compile_tof_model refuses that all-zero profile by name; for function 2 the '
                  'warning adds that the calibration was refined under another peak origin. '
                  'GSAS-II 5.8.4 refuses neither spelling (GSASIIfiles.py:308-342, read, not run): '
                  'an unnumbered function-2 set is mapped onto its back-to-back terms with a '
                  'warning that they are not valid, and a numbered one has no branch, so the bank '
                  'comes back without profile terms. Each is fixed by what the file states: '
                  'nothing is invented'),
        grounds=('Format definition: the manual makes set 1 the default and numbers the sets; '
                 'where the file states no number or no set the package reads nothing and says '
                 'so. Clause (d), a stated set the package cannot evaluate, rests on the '
                 'maintainer\'s ruling (Yue, 2026-12-04, WP-2146): decline in both spellings, '
                 'keeping the calibration a refusal would withhold.')),
    Row("GSAS_IPARM_PROFILE_READ", "code", tier=2, ambiguity=1,
        evidence=('info; fires once per bank when PRCF set 1 (function 1 or 3) is read '
                  '(instrument_tof.py:754-759). The coefficients are read in the order the GSAS '
                  'Technical Manual lists them (p. 144, 148), which the manual never says is the '
                  'record order, so the message calls it an assumption. Checked against GSAS-II: '
                  'v5.8.2 as a black box places slots 2,3,4,6,7 of function 1 as that order says '
                  '(lansce_iparm.py docstring), and GSAS-II 5.8.4 GSASIIfiles.py:308-341 reads '
                  'function 1 slots 2-4 and PRCF2 slots 2-3 and function 3 PRCF1 slots 1-3 and '
                  'PRCF2 slots 1-2 as alpha, beta-0, beta-1, sig-1, sig-2 in the same order. '
                  'tests/test_instrument_tof.py::test_the_default_type_three_block_is_read_in_the_manuals_order '
                  'pins it on a synthetic file; no real TOF .iparm is on disk'),
        grounds=('The same order the established program applies by default, for both functions '
                 'read.'),
        response='info',
        responds=('note which coefficient set was read and in what order; compare the profile '
                  'against a standard if the bank matters'),
        scope=('calibration',)),
    Row("GSAS_IPARM_SET_NUMBER_ASSUMED", "code", tier=2, ambiguity=1,
        evidence=("a reading rule with one reading: the manual numbers a bank's PRCF sets "
                  "n = 1 … NTYP and makes set 1 the default (GSAS Technical Manual p. 223), "
                  "so a bank holding one set, written without its number in column 11, holds "
                  "set 1; fires exactly when such a set is taken as set 1, and never beside a numbered "
                  "set or a second unnumbered one, which are declined. GSAS-II 5.8.4 reads "
                  "the unnumbered key 'INS  1PRCF  ' as the bank's profile by default "
                  "(GSASIIfiles.py:308-327, checked 2026-11-17). Real files: the ISIS HRPD "
                  "and POLARIS instrument files of issue #1447"),
        grounds=("Practice and logic agree: GSAS-II reads the set, and a bank with one "
                 "set has no second reading for it."),
        response="info",
        responds="note that the bank's one profile set was read as set 1; nothing to do",
        scope=('calibration',)),
    Row("GSAS_IPARM_TRAILING_ZEROS_READ", "code", tier=1, ambiguity=1,
        evidence=("arithmetic on the record's own characters: a record's last field ran "
                  "past its FORTRAN columns (GSAS Technical Manual p. 221-223) into the "
                  "columns after it, which no field claims; fires exactly when every "
                  "character past the field is a zero and the column read and the token "
                  "read are one number (the HRPD file of issue #1447: CTOF 0.001000 in "
                  "columns 26-33, read 0.00100 by column); a non-zero digit, zeros that "
                  "change the number, or a spill into a field's columns stay refused"),
        grounds=("Arithmetic: the characters past the field belong to no field and "
                 "change no number, so the file states one value."),
        response="info",
        responds="note which record's last value ran past its columns; nothing to do",
        scope=('calibration',)),
    Row("GSAS_PRM_FIELD_DROPPED", "code", tier=1, ambiguity=1,
        evidence=('read the site at instrument_profile.py:683: fires per record or field the '
                  'Instrument has no slot for (ICONS refine flags, IDAMP, KRATIO when LAM2 '
                  'states no line, POLA on neutron, PRCF GP and past position 8, IRAD/ITYP); '
                  'only for a record the file carried '
                  '(tests/test_gsas_prm.py::test_a_drop_is_only_reported_for_a_record_the_file_carried)'),
        grounds='No field exists to receive them.',
        response='info',
        responds='nothing, unless a named field was meant to change the profile'),
    Row("GSAS_PRM_FIELD_NOT_WRITTEN", "code", tier=1, ambiguity=1,
        evidence=('read the site in instrument_profile.from_instrument: since WP-2006 Ruling 9 it fires '
                  'only where the instrument loses something: a geometry GSAS-II 5.8.4 would pick '
                  'wrong by wavelength count (GSASIIfiles.py:252-261), a geometry field away from '
                  'its default (_unwritten_geometry), a non-TCHZ shape, a monochromator box, a '
                  'peak tail, an extra component or a refine flag; what no .prm states is in the '
                  'docstring and the help entry '
                  '(tests/test_gsas_prm.py::'
                  'test_the_writer_names_a_geometry_gsas_ii_would_read_wrong) '
                  '(tests/test_gsas_prm.py::test_the_written_file_says_what_it_could_not_state, '
                  'which also writes the silent case)'),
        grounds='The format has no records for them.'),
    Row("GSAS_PRM_PROFILE_SET_DEFAULTED", "code", tier=2, ambiguity=1,
        evidence=('read the site at instrument_profile.py:690 and :543: with several type-3 '
                  "profile sets and none named, set 1 is read, 'as GSAS-II's importer reads it' "
                  '(GSASIIfiles.py:274-278 in 5.8.4 reads INS 1PRCF1 and its PRCF11/PRCF12 '
                  'records only); a missing set 1 is refused '
                  '(tests/test_gsas_prm.py::test_several_type_3_sets_read_the_first_and_say_so, '
                  '::test_a_file_with_no_set_1_is_refused_rather_than_read_from_another)'),
        grounds='The program that defines the format reads set 1 when no other is named.',
        response='warning',
        responds=('name the profile set with profile_set=N if it is not set 1, since the widths '
                  'and Lorentzian terms come from the set chosen')),
    Row("GSAS_PRM_VALUE_NARROWED", "code", tier=1, ambiguity=1,
        evidence=('read the site at instrument_profile.py:1220: fires when a PRCF coefficient, '
                  'after the centidegree multiplication, needs more characters than the 14 of '
                  'the 4E15.6 record and was written to what fits (_PRM_COEFFICIENT_DIGITS); a '
                  'converged calibration reaches it routinely through float noise; arithmetic of '
                  'the field width'),
        grounds="The format's field width fixes how many digits can be written.",
        response='info',
        responds='nothing, unless the named largest change exceeds the precision you need'),
    Row("HARMONIC_ABSENT", "code"),
    Row("HARMONIC_FRACTION", "code"),
    Row("HARMONIC_HELD", "code", tier=1, ambiguity=1,
        response="info",
        responds="nothing: the harmonic's weight is the value the caller declared",
        evidence=("arithmetic: fires exactly when a declared harmonic's weight path is free "
                  "in no stage, so it stays at its declared value (refine.py "
                  "_harmonic_diagnostics); the harmonic is the caller's declaration")),
    Row("HIGH_CORRELATION", "code"),
    Row("HIGH_CORRELATION_OMITTED", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: written by the printed view alone "
                  "(schemas.results._cap_one_code) when more than HIGH_CORRELATION_MAX "
                  "HIGH_CORRELATION rows are stored, counting exactly the rows left out, none "
                  "stronger than any row shown; the stored list keeps them all "
                  "(tests/test_high_correlation_dedup.py::test_cap_keeps_the_worst_ten_and_names_the_rest, "
                  "::test_the_cap_is_never_applied_to_a_stored_diagnostics_list); it keeps no "
                  "response while the walk cannot read the level of a code raised through "
                  "_CAPPED_PAIR_CODES")),
    Row("HISTORY_ATOM_REFERENCES_KEPT", "code", tier=1, ambiguity=1,
        response="info",
        responds=("nothing: the node reads as stored and no number moves; rename the atom "
                  "or repoint the restraint before an edit, which refuses until then"),
        scope=("all",),
        evidence=("a statement about the file: fires exactly when a stored node's structure "
                  "fails Structure._check_atom_references, the check construction now runs "
                  "(a repeated label, a label that cannot be a path segment, or a "
                  "restraint naming an atom the phase lacks); the "
                  "node is read as stored and nothing moves (WP-2140)")),
    Row("HISTORY_CELL_TIE_CORRECTED", "code", tier=1, ambiguity=1,
        response="info",
        responds="nothing to do: every fit of the stored model built the entry this way",
        evidence=("arithmetic: ParameterTable has always built a tied cell entry from its "
                  "source, so a stored node holding another value is read as the source and "
                  "no number the history produced moves; fires past the table's own "
                  "tolerance only, the size it now refuses (WP-2150)")),
    Row("HISTORY_CLASHING_STEP_SKIPPED", "code", tier=1, ambiguity=3,
        response="warning",
        responds=("check that the loaded step is the one you meant before quoting a cell, a "
                  "fraction or any other value from a step the message names: the file "
                  "cannot say which program made it"),
        scope=("all",),
        evidence=("a statement about the file: fires exactly when RefinementTree.load meets "
                  "two unequal node lines under one id in the loaded tree, one note per log "
                  "naming each step left out and its line. Which step is wanted is not in "
                  "the file. Load, not raise, is the maintainer's ruling of 2026-11-03 (old "
                  "files must always open). The later line, because the file's last step is "
                  "always the later of its number, so the history resumes at the last step "
                  "written. Nothing is deleted (WP-2407)")),
    Row("HISTORY_EARLIER_TREE_SKIPPED", "code", tier=1, ambiguity=1,
        response="warning",
        responds=("check that the loaded tree is the run you meant before quoting a cell, a "
                  "fraction or any other value from its nodes: the skipped tree's are not in it"),
        scope=("all",),
        evidence=("a statement about the file: fires exactly when RefinementTree.load meets a "
                  "second header record, one note per earlier tree with its line range and "
                  "node count. Loading the last tree follows from the store, which only "
                  "appends: a node committed on the loaded tree lands at the end of the file, "
                  "inside the last tree, so no other choice reloads with it. Nothing is "
                  "deleted. Load, not raise, is the maintainer's ruling of 2026-11-03 (old "
                  "files must always open; WP-2031)")),
    Row("HISTORY_LAST_LINE_SKIPPED", "code", tier=1, ambiguity=1,
        response="warning",
        responds=("look at the last step and run again what is missing after it: the "
                  "history ends at least one record early, a stage, an edit or a tag"),
        scope=("all",),
        evidence=("a statement about the file: fires exactly when the log's last line has no "
                  "line break and is not whole JSON, which an interrupted write or an "
                  "incomplete copy leaves, since each record is written in one call ending "
                  "in one. Dropping a torn tail with a warning and refusing damage elsewhere "
                  "is Redis's practice (docs/practice.md § A second writer). The bytes are kept beside "
                  "the log (WP-2397)")),
    Row("HOLD_BLOCKED_PLAN", "code", tier='caller', ambiguity=1,
        response="info",
        responds="nothing: the held paths stayed where the caller held them",
        evidence=("opt-in: Refinement.hold(), nothing held by default "
                  "(StageResult.blocked_by_hold's row, caller); the package calls hold only "
                  "at strategy/magnetic.py:1369, under solve_magnetic(tie_to_parent=True), "
                  "default False; refine.py:4184 and sequential.py:1412 are docstrings "
                  "(searched 2026-11-17); reports which turn_on glob met the caller's hold "
                  "and moves no value")),
    Row("HUMP_TOO_NARROW", "code"),
    Row("INDEX_ABSTAINED", "code"),
    Row("INDEX_BRAVAIS_AMBIGUOUS", "code"),
    Row("INDEX_BUDGET_EXHAUSTED", "code"),
    Row("INDEX_CANDIDATES_TRUNCATED", "code"),
    Row("INDEX_CELL_SYSTEMATIC_UNQUANTIFIED", "code"),
    Row("INDEX_DATA_INSUFFICIENT", "code"),
    Row("INDEX_DOMINANT_ZONE", "code"),
    Row("INDEX_GEOMETRIC_AMBIGUITY", "code"),
    Row("INDEX_IMPURITY_LINES", "code"),
    Row("INDEX_INLIER_RETRY", "code"),
    Row("INDEX_MULTIPLE_SOLUTIONS", "code"),
    Row("INDEX_NOT_VALIDATED", "code"),
    Row("INDEX_PANEL_REDUCED", "code"),
    Row("INDEX_PREDICTED_BUT_ABSENT", "code", tier=3, ambiguity=2,
        evidence=("warning; fires when a candidate's line screen counts a non-zero number of "
                  "predicted lines that no extinction could remove inside the first twenty "
                  "observed lines with nothing above the picker's envelope; the trigger is "
                  "> 0, so the true magnetite and PbSO4 cells (count 2) are capped and "
                  "LaB6's wrong a-sqrt2 I cell reads 2 as well: at the bottom of the range "
                  "the count separates nothing (PR #941 round 4); absences only outside the "
                  "window are said at info and cap nothing (#941 follow-ups)"),
        grounds=("Caps the candidate's confidence and ranks nothing; the pairwise supercell "
                 "check is what refutes, and the diagnostic says so; the count is de Wolff's "
                 "window, the > 0 trigger is rietx's own (C3, ruled 2026-10-21; a density "
                 "compared across candidates is owed)."),
        approved="2026-10-21"),
    Row("INDEX_PRIOR_USED", "code"),
    Row("INDEX_SEARCH_INCOMPLETE", "code"),
    Row("INDEX_SHIFT_ALLOWANCE", "code"),
    Row("INDEX_SHIFT_DETECTED", "code"),
    Row("INDEX_SHIFT_FROM_PAIRS", "code"),
    Row("INDEX_SHIFT_MODEL_AMBIGUOUS", "code"),
    Row("INDEX_SINGLE_ENGINE", "code"),
    Row("INDEX_SUPERCELL_REFUTED", "code", tier=3, ambiguity=2,
        evidence=("warning; fires when the containment refuter reads 'refuted' for a pair "
                  "beyond index 4: the extra lines no extinction could remove sit on an "
                  "observed line no more often than chance p0 predicts, p0 counted in the "
                  "seen test's own windows with the assumed shift bound flooring only the "
                  "power check (#1263), and the child's own lines are seen no more often "
                  "than its parent's (#1230); it ranks the "
                  "superlattice below its parent and leaves it in the list; the explanation "
                  "names the weak superstructure the radiation barely sees (PR #941 round 4)"),
        grounds=("Ranks below the parent and withholds nothing else; a superstructure is "
                 "indexed by its subcell first, as ruled on WP-1968 (C3, ruled 2026-10-21); "
                 "#1263's narrower null approved at PR #1302 (ruled 2026-11-01)."),
        approved="2026-11-01"),
    Row("INDEX_SYSTEMS_NOT_COVERED", "code"),
    Row("INDEX_VALIDATION_FAILED", "code"),
    Row("INDEX_VOLUME_TOO_LARGE", "code", tier=3, ambiguity=2,
        response="warning",
        responds=("quote the candidate's volume beside the max_volume the search was given, "
                  "check the peak list for missed weak lines, and read the medium cap as "
                  "the volume's whole verdict; a narrower max_volume drops the cell instead"),
        evidence=("warning; fires exactly when the candidate's volume exceeds "
                  "quality.VOLUME_ENVELOPE_SLACK (its own row) times Smith's volume estimate "
                  "from the N-th line for its system (Smith 1977, J. Appl. Cryst. 10, 252, "
                  "fitted to ~40 triclinic patterns; quality.volume_envelope), the bound the "
                  "search ceiling applies, so it fires only on a cell a declared max_volume "
                  "let past it; it caps the candidate at medium and leaves it in the ranked "
                  "list; by quality.volume_envelope's reading the estimate is 1.40*p times "
                  "the true volume, so a true cell fires it whenever fewer than about half "
                  "its possible lines were picked; one of the two causes "
                  "INDEX_VOLUME_UNPHYSICAL named, split by Yue's ruling of 2026-12-03 "
                  "(WP-2249)"),
        grounds=("Caps the candidate's confidence and ranks nothing: a fixed bound on "
                 "Smith's mean line cannot call a true cell wrong, since missed weak lines "
                 "put a true cell past it; ruled by Yue 2026-12-03 on #1999 (B, both volume "
                 "caveats cap; WP-2007 § Inherited, WP-2249)."),
        approved="2026-12-03"),
    Row("INDEX_VOLUME_TOO_SMALL", "code", tier=3, ambiguity=2,
        response="warning",
        responds=("quote the cell only after checking the wavelength and the min_volume the "
                  "search was given, and read the medium cap as the volume's whole verdict"),
        evidence=("warning; fires exactly when the candidate's volume is below "
                  "engines.DEFAULT_MIN_VOLUME (its own row), the floor every engine and the "
                  "prior check keep, so it fires only under a caller's lowered min_volume; it "
                  "caps the candidate at medium and leaves it in the ranked list; one-atom "
                  "cells under the floor exist (the primitive cells of fcc Cu and bcc Fe are "
                  "about 11.8 Å³, arithmetic from their lattice constants); one of the two "
                  "causes INDEX_VOLUME_UNPHYSICAL named, split by Yue's ruling of 2026-12-03 "
                  "(WP-2249)"),
        grounds=("Caps the candidate's confidence and ranks nothing: a fixed 15 Å³ floor "
                 "cannot call a true cell wrong, since Cu's or Fe's one-atom primitive cell "
                 "sits under it; ruled by Yue 2026-12-03 on #1999 (B, both volume caveats "
                 "cap; WP-2007 § Inherited, WP-2249)."),
        approved="2026-12-03"),
    Row("INDEX_WEAK_LINE_RETRY", "code", tier=2, ambiguity=1,
        evidence=("info; fires when the full list, inlier retry included, ends with no lattice "
                  "two engines agree on (workflow._no_agreement, the inlier retry's own test, "
                  "asked again), the search was not stopped, the caller declared no "
                  "n_unindexed, and the floor sets at least one line aside.  WP-2078 measured "
                  "that trigger on 19 lists (23 runs, preset full): it fired on the "
                  "molybdenum + trace-oxide fixture (truth absent; the retry ranks it first, "
                  "medium) and on 11-BM LaB6 + cBN (no candidate before or after), and on no "
                  "run whose truth ranked first, SRM 660c LaB6 included.  The inlier retry's "
                  "first-pass test alone fired on four correct mixture runs, which is why the "
                  "trigger is read after it"),
        grounds=("Bergmann, Le Bail, Shirley & Zlokazov (2004, Z. Kristallogr. 219, 783, "
                 "p. 789): removing weak peaks is not for routine use and is worth a try when "
                 "the full list gives no clear answer (docs/practice.md, Which lines an "
                 "indexing search is given).  The action is that retry, taken only where the "
                 "package has no answer, and the diagnostic says which list the candidates "
                 "came from (ruled by Yue 2026-11-13: a retry, never a floor before every "
                 "search)."),
        response="info",
        responds=("note that the candidates were searched and scored without the lines under "
                  "5 % of the strongest, and check those set-aside lines against the leading "
                  "candidate's predicted positions"),
        scope=("all",)),
    Row("K_SEARCH_PARTNER", "code", tier=1, ambiguity=2,
        evidence=("a geometric fact of the cell: fires once per image of k under a near-symmetry "
                  "of the metric (indexing.ambiguity.lattice_point_group at the caller's tol) "
                  "that is no star arm, -k or G - k of k modulo the centred L*; on a "
                  "pseudo-tetragonal Pnma cell (5.74 x 7.70 x 5.54 A, tol 0.08) the x <-> z "
                  "image of k = (15/64, 7/64, 3/8) is listed (deviation 0.0735) and none on a "
                  "5.74 x 7.70 x 6.40 A cell at the same tol; with ten planted satellites at a "
                  "0.12 deg radius the exact image matched 2 of 10 (seed 0) and the best grid "
                  "k within four steps of it 8 of 10, 7 of 10 on seeds 1 and 2 "
                  "(tests/test_indexing_kvector.py, V6)"),
        grounds=("Arithmetic: W G W^T against G is a statement about the cell alone; the code "
                 "lists the partner as one equivalence row and never says which k is right "
                 "(Mighell & Santoro 1975, one rank over)."),
        response="info",
        responds=("score the partner's neighbourhood beside k and keep every k that matches "
                  "as a hypothesis until intensities or a sharper instrument separate them")),
    Row("K_VECTOR_UNSEPARATED", "code", tier=3, ambiguity=2,
        evidence=("info; fires when the top two k trials' best eligible ΔBIC lie within "
                  "SOLVE_K_TIE_DELTA_BIC, charged at N/f² since WP-2002 B12; Ba2FeSbSe5 1.5 K "
                  "(PRB 103, 054115, not vendored) is the one family with two k refined; "
                  "reports and changes no pick"),
        grounds=("Reports only, beside k_trials, the ranking that travels with solve_magnetic's "
                 "pick; Rare feature inside solve_magnetic, a pick verb whose whole ranking "
                 "travels with the pick; the Kass-Raftery band is cited, the N/f² count it is "
                 "applied to is rietx's own, so the row stays tier 3 (B12, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("LANDE_G_ASSUMED", "code", tier=1, ambiguity=1,
        evidence=("physics: g_J from (S, L, J), Ashcroft & Mermin (1976) eq. 31.27 (docstring); "
                  "fires exactly when used")),
    Row("LAUE_CLASS_NOT_SEPARABLE", "code"),
    Row("LEBAIL_ALTERNATION_STOPPED", "code"),
    Row("LEBAIL_CYCLES_AT_CAP", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: fires exactly when StageResult.lebail_settled is False on the "
                  "last stage, a partition there having reached Stage.lebail_cycles; "
                  "gates nothing"),
        response="warning",
        responds=("raise lebail_cycles on the stage until StageResult.lebail_settled reads True, "
                  "and read the intensities and widths as unsettled until then"),
        scope=("all",)),
    Row("LOW_ANGLE_ASYMMETRY_UNCALIBRATED", "code", tier=3, ambiguity=3,
        evidence=("geometry and arithmetic, reported only (WP-2056): fires exactly when a "
                  "magnetic-only line the data sees (MAGNETIC_WIDTH_PURITY's cut, seen at "
                  "MIN_COEF_SIGNIFICANCE) lies below the lowest seen nuclear-only line, "
                  "lines of different phases within VALIDITY_RADIUS_FWHM counting as one "
                  "line by its intensity-weighted magnetic fraction (ruled on #2227); "
                  "quotes each such line's position shift by linear least squares on its "
                  "own position derivative and profile with the counting-noise esd, and a one-term "
                  "cot 2theta shape through them; no threshold on any number. Ba2FeSbSe5 "
                  "G4.1 1.5 K: -51.3(2.2) mdeg at 9.38 deg, the nuclear line at 21.67 deg "
                  "-5.1(2.1); LaMnO3 BT-1 50 K: +19.6(1.8) mdeg at 11.53 deg. The tier "
                  "covers the reported numbers; the firing rests on four constants "
                  "unaudited on main (MAGNETIC_WIDTH_PURITY, MIN_COEF_SIGNIFICANCE, "
                  "VALIDITY_RADIUS_FWHM, MAGNETIC_WIDTH_TAIL_FWHM), so the row follows "
                  "their pending tier. One level in every state it fires in; where names "
                  "the moment of each site of the phases drawing magnetic intensity in "
                  "the lines listed, so "
                  "level_under reads warning under the magnetic purpose (ruled on #1493)"),
        grounds=("Rule 1's third kind: a number with its meaning. The same geometry needs "
                 "opposite treatment on the two measured samples (issue #1090), so the "
                 "finding decides nothing. Rare feature, two families; re-tiered with "
                 "MAGNETIC_WIDTH_PURITY, MIN_COEF_SIGNIFICANCE, VALIDITY_RADIUS_FWHM and "
                 "MAGNETIC_WIDTH_TAIL_FWHM, on which the firing rests (Yue's review of "
                 "#1493, round 3, item 5). Ruled by Mike on PR #1493 under #1075."),
        approved="2026-12-04", response="warning",
        responds=("before quoting the moment, compare the lowest line's drawn and observed "
                  "FWHM, eta and position under the asymmetry used; where they disagree, "
                  "quote the listed shift as a systematic on the moment")),
    Row("LOW_ANGLE_UNMODELLED", "code"),
    Row("MAGNETIC_FORM_FACTOR_COMPUTED_TAIL", "code", tier=1, ambiguity=1, response="info",
        responds=("note that the moments' highest-angle form-factor values are computed "
                  "free-ion tails, which approximation_name also names; nothing is owed"),
        evidence=("arithmetic: fires exactly when the stage's reflection list reaches an s past "
                  "the end of a Brown row's fitted range, the source's own number (Brown ITC "
                  "Vol. C p. 461), where the row's value is its computed tail (rietx #1691). "
                  "Level by the #1806 ruling (2026-11-24, reversing the 2026-11-23 warning): past Brown's "
                  "range f^2 is 6e-5 (Mn2+) to 7e-3 (Nd3+) of its low-angle value, so the "
                  "record is info and the advice to cut the data is dropped")),
    Row("MAGNETIC_ION_ASSUMED", "code", tier=1, ambiguity=3, response="warning",
        responds=("state the site's ion before quoting its moment, since the moment depends "
                  "on which oxidation state the form factor is"),
        evidence=("arithmetic: fires exactly when a moment's ion is a bare element label, read "
                  "as the element's most common oxidation state in one ICSD census (Ding, "
                  "Kumagai, Oba & Burton 2020, J. Phys. Chem. Lett. 11, 8264, SI Table 1; "
                  "form_factor._ICSD_REPORTS, a hand row: a dict the walk cannot see), at "
                  "the CIF read (magcif.py), in solve_magnetic and at the fit "
                  "(refine._bare_magnetic_ion_diagnostics); the message names the pick, its "
                  "share and the alternatives. The #1806 ruling (2026-11-24): keep-and-warn, "
                  "reversing the 2026-11-23 neutral-atom reading; a census ion with no moment is "
                  "refused instead (tests/test_magnetic_bare_label.py)")),
    Row("MAGNETIC_SITE_CHARGE_NOT_STATED", "code", tier=1, ambiguity=1, response="info",
        responds=("note that the moment site's X-ray scattering factor is the neutral atom "
                  "its bare species names; nothing is owed"),
        evidence=("arithmetic: fires on an X-ray histogram exactly when a site carrying a "
                  "moment has a bare element species, whose X-ray scattering factor is the "
                  "neutral atom (International Tables Vol. C Table 6.1.1.4 and every "
                  "Rietveld program read a bare symbol so) while its magnetic form factor "
                  "reads an ion; the #1806 ruling (2026-11-24), read for moment sites "
                  "only (tests/test_magnetic_bare_label.py)")),
    Row("MAGNETIC_SUBGROUP_PREFERRED", "code", tier=3, ambiguity=2,
        evidence=("warning; fires when a maximal subgroup refit from the winner beats it by "
                  "more than SOLVE_TIE_DELTA_BIC at the winner's own N/f² (WP-2002 B12); never "
                  "swaps the winner; the descent audit's synthetic negative control (F m -3 m, "
                  "BNS 71.536 against 12.62) stays inside the width; Cr2WO6 4 K and LaMnO3 50 K "
                  "winners have no subgroup among their classes"),
        grounds=("Reports only and hands the choice to the caller; Rare feature inside "
                 "solve_magnetic, a pick verb whose whole ranking travels with the pick; the "
                 "Kass-Raftery band is cited, the N/f² count it is applied to is rietx's own, "
                 "so the row stays tier 3 (B12, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("MAGNETIC_WIDTH_MOVED_MOMENT", "code"),
    Row("MAGNETIC_WIDTH_UNMEASURED", "code"),
    Row("MAGNETIC_WIDTH_UNMODELLED", "code"),
    Row("MICROABSORPTION_SKIPPED", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: fires exactly when a particle radius was given and "
                  "qpa.microabsorption_skipped says the Brindley correction could not run (a "
                  "phase without a radius, or no attenuation entry at this wavelength); the "
                  "fractions are then the uncorrected ones; gates nothing")),
    Row("MODEL_FAR_FROM_DATA", "code"),
    Row("MOMENT_ANGLE_FLAT_ROTATION", "code", tier=1, ambiguity=1, response="warning",
        responds=("read the named moment angles as conditional on the rotation left free, "
                  "not as a symmetry direction; quote each by its profile interval as "
                  "conditional, or free both angles in one stage so the hold measures the "
                  "angle to the axis"),
        evidence=("geometry and physics: a uniaxial powder cannot see a rotation about its "
                  "unique axis (Shirane 1959, Acta Cryst. 12, 282); where that rotation lies in "
                  "the span of the free angle tangents (overlap 1 to roundoff) and moves the "
                  "moment (|u x s| above the floor), a free angle's column vanishes where its "
                  "path touches the cone about the axis, which no symmetry fixes. #599 fixture "
                  "(R-3m:R, rh/rh111 and Poisson twins): polar-only plan, Refinement.hold and "
                  "Stage.turn_off on the azimuth stop at 27.84 deg from [111], sin psi 0.467, "
                  "overlap 1.0, where MOMENT_ANGLE_STATIONARY claimed a symmetry direction "
                  "(12 of 12 fire); shipped and on-[111] verdicts silent (sin psi 9.2e-9); "
                  "24 fits, every value, esd, interval and Rwp bit for bit as without it "
                  "(measured for the ruling, 2026-11-18, and re-run on this change). "
                  "tests/test_magnetic.py::"
                  "test_a_flat_rotation_the_caller_left_free_is_no_symmetry_direction"),
        grounds=("Drops a claim the geometry proves false and says what left the rotation "
                 "free; the column stays out of the covariance and the intervals are quoted "
                 "as before, labelled conditional (kind 1, no dissenter for dropping the "
                 "claim; ruled by Mike 2026-11-18 on #1576, WP-2018 Q6, posted "
                 "https://github.com/yue-here/rietx/pull/1576#issuecomment-6992767278). "
                 "Its floor and overlap cut are their own tier-3 rows.")),
    Row("MOMENT_ANGLE_STATIONARY", "code", tier=3, ambiguity=1,
        evidence=("WP-1929: two-site Pnma moduli 0.0015/0.0011 mu_B with the angle columns out, "
                  "0.031/0.159 in, 0.0035-0.47 as ftol moved; LaMnO3 BT-1: a polar angle 5.2 deg "
                  "off 90 with a 3.5 deg linear esd, Delta chi2 0.56 against 3.84; names what "
                  "StageResult.moment_angle_tests records and quotes RefinedParameter.interval; "
                  "one angle tested alone passes below the one-sided cut 2.706 and so nearly "
                  "always lies inside its 95 % interval (cut 3.84): the test's linearised "
                  "refit can sit up to 1.5 from the full refit the interval walks, more "
                  "than the 1.13 between the cuts, so 'excludes' stays reachable; #1075 "
                  "(Mike, N = 400): a weak modulus beside the zeroed angles covered 0.82 "
                  "with its esd and 0.93-0.98 with its profile; a profile withheld on a "
                  "drop of a full cut, 13-14 of 400 fits, where the esd covered 3 of 20; the "
                  "collinear reading (the moment along the direction, its esd) covered 0.970 "
                  "on moments truly along it and 0.47 on a weak one truly tilted 0.08 rad, "
                  "where the profile covered 0.975 (N = 40-200)"),
        grounds=("The column leaves the covariance by the package's own act, so the finding "
                 "says so, with each angle's distance from the direction and its profile "
                 "interval (B2 option 2, ruled 2026-10-19), and quotes each site's modulus "
                 "by its profile interval, withheld with a pointer to refit where the "
                 "profile dropped a full cut below the fit (WP-2060, ruled by Mike on "
                 "#1075, 2026-11-04 and 2026-11-05). Rare feature: the modulus coverage and "
                 "the withhold rule rest on one family, the simulated two-site Pnma set, "
                 "and are untested beyond it."),
        approved="2026-11-05"),
    Row("MOMENT_PAIR_DEGENERATE", "code"),
    Row("MOMENT_UNSUPPORTED", "code", tier=1, ambiguity=1, response="warning",
        responds=("quote no value ± esd for the named moduli; read each moment as "
                  "unsupported, and quote Refinement.profile_interval's upper end as a limit"),
        evidence=("physics: the magnetic intensity goes as m^2, so the modulus column vanishes "
                  "at m = 0 and the esd's linearisation fails near it (Hamilton 1965); #1075 "
                  "measured value +- 1.96 esd covering a zero moment 0.745 at nominal 0.95, "
                  "and seeds 3, 4, 8 ending converged at |m| < 1e-6 +- 1.5e4-2.4e5 mu_B with "
                  "nothing in result.diagnostics (WP-2060). Projects the FitReport's own "
                  "MomentEvidence.supported verdict through report.magnetic.moment_supported, "
                  "so its cut is MOMENT_SUPPORT_SIGMA's and MOMENT_FLOOR_MU_B's rows, not "
                  "its own")),
    Row("NEUTRON_RESONANT_ABSORBER", "code"),
    Row("OCCUPANCY_ABOVE_ONE", "code", tier=1, ambiguity=3,
        evidence=("physics: a full site is occupancy 1 by definition; reports the refined "
                  "value with its distance in esds and gates nothing (B9 ruling "
                  "2026-10-19: occupancy unbounded above; an info record, ruled "
                  "2026-10-20, because noise puts a free full site above 1 about half "
                  "the time, 1.032 ± 0.025 on synthetic LaB6)")),
    Row("ORIGIN_FIXED_ON_POLAR_AXIS", "code", tier=1, ambiguity=1,
        response="info",
        responds=("nothing: the coordinates along the polar axis are quoted against the "
                  "origin it names"),
        evidence=("physics: along a polar axis the origin is a direction no intensity "
                  "depends on, so a refinement must fix it (Flack & Schwarzenbach 1988, Acta "
                  "Cryst. A44, 499; model.origin's rows); fires exactly when the package "
                  "fixed it and names how (refine.py _origin_diagnostics, "
                  "_centroid_finding); gates nothing")),
    Row("ORIGIN_NOT_FIXED", "code", tier=1, ambiguity=1,
        evidence=("physics: in a polar space group with nothing holding the origin along the "
                  "polar axis, every coordinate along it shares one zero-gradient direction "
                  "(Flack & Schwarzenbach 1988); fires exactly then")),
    Row("PARAMETRIC_FORM_REJECTED", "code", tier=2, ambiguity=1,
        evidence=("Rao (1948) Proc. Camb. Phil. Soc. 44, 50: the score test of a declared "
                  "equation against its target freed in each pattern, read at the answer "
                  "(params.parametric.form_tests); fires exactly past the chi-squared point "
                  "at params.parametric.FORM_TEST_LEVEL (tier 2, the 95 % convention) for its "
                  "degrees of freedom, and gates nothing: the equation, its coefficients and "
                  "their esds are kept as fitted (joint.py _parametric_form_diagnostics). "
                  "Both fits hold on its bound each column staged.bound_findings names, "
                  "which above lm.BVLS_MAX_COLUMNS is the conjunction test's set rather than "
                  "the driver's exact one: on the synthetic LaB6 ramp at 136 columns, every "
                  "pattern's scale capped under its truth, the two named the same 32 "
                  "columns and gave the same verdict, line and bowed (clash X14, WP-2003). "
                  "Opt-in: a Declaration.parametric is the caller's, and no default path "
                  "declares one. Raised per equation and once for the joint reading. With "
                  "the chi2_red denominator it rejected 12 of 242 readings (5.0 %) on three "
                  "real ramps (params/parametric.py form_tests docstring; development "
                  "data)")),
    Row("PARAMETRIC_OUT_OF_RANGE", "code", tier="caller", ambiguity=1,
        response="warning",
        responds=("quote no value of the dependent (a cell, a width, a scale) at the named "
                  "patterns, where the equation put it outside the target's own min/max; "
                  "narrow the subset or lower the order and refit"),
        evidence=("opt-in twice: no Declaration.parametric by default, inside refine_joint / "
                  "JointRefinement, which no default path calls (searched 2026-10-24: "
                  "no call in src/rietx outside joint.py, the GUI included); it reads the "
                  "caller's own declaration against each target entry's min/max, the schema's "
                  "default where the caller set none (joint.py:2316-2322), and applies no "
                  "threshold of its own (WP-1325)")),
    Row("PARAMETRIC_GLOB_SKIPPED", "code", tier=1, ambiguity=1,
        evidence=("arithmetic of the tie map: a path the table ties to another, locks or holds "
                  "has no column of its own, so a second tie onto it cannot be wired and a bare "
                  "target on it is refused (params.multi._target_refusal); fires exactly when a "
                  "glob target matched a path held for the floating origin, the one skip the "
                  "caller could not foresee, naming each with why; a path the space group ties "
                  "or locks is skipped silently, since a cubic cell glob would print the same "
                  "line on every fit (maintainer's ruling on #1619, 2026-11-17); any other refusal of a matched path (a "
                  "rigid body's increment, a moment DOF) refuses the glob instead, since the "
                  "caller may have meant to drive it "
                  "(test_a_glob_target_expands_per_path_and_reports_what_it_skips)"),
        grounds=("Unanimity: a glob over a cubic cell asks for the free edge, and no refiner "
                 "would give b, tied to a, or a locked angle a second function; the dissenting "
                 "case, a glob matching nothing drivable, is refused, never expanded to nothing."),
        response="info",
        responds=("note which matched path was held for the floating origin; drive it on its own "
                  "if it was meant to be driven")),
    Row("PARAMETRIC_TARGET_UNSEEN", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: fires exactly when a declared equation's subset holds a pattern "
                  "the support hold's own predicate calls blind to the target's phase "
                  "(joint._parametric_unseen, at the PHASE_SUPPORT_SIGMA PHASE_UNCONSTRAINED "
                  "reads, tiered on its own row); there the target's value and esd are the "
                  "equation's, and the form test leaves the pattern out. A record of what "
                  "the fit did: it gates nothing (joint.py _parametric_unseen_diagnostics)")),
    Row("PARENT_STRAIN_HELD", "code", tier=3, ambiguity=1,
        evidence=("info; fires when a stage frees a Phase.parent_cell phase's cell edges while a "
                  "strain stays held: phases.*.cell.* reaches the edges and never a strain, since "
                  "zero is a stationary point of a strain while the child's atoms and moments keep the "
                  "parent's symmetry, and a distortion gives it only a small gradient there "
                  "(test_parent_cell.py)"),
        grounds=("The glob's choice to leave a strain held is the package's own act, so it is said "
                 "out loud with the held paths and the verbs that free them; Yue ruled the hold "
                 "stays and is reported (PR #1108, 2026-10-27), naming a dissenting refiner who "
                 "would free the strain."),
        approved="2026-10-27", response="info",
        responds=("read the child's cell as the parent's carried through the transform; seed the "
                  "strain off zero with set_values and free it to test for a shear")),
    Row("PATTERN_COLUMNS_IGNORED", "code", tier=1, ambiguity=3,
        evidence=("warning; fires exactly when the xy reader's rows hold more than three "
                  "numbers and the read succeeds (xy.py:624-650). It reports which columns "
                  "were read: the first three as x, y and sigma, the rest not read. No "
                  "threshold. Whether column 3 is the esd of column 2 is the writer's fact: "
                  "it is in the ILL D1B spreadsheet export "
                  "(tests/data/d1b_co3o4_quench/300q-1p5K_1.dat), and a weight (1/y) in "
                  "PowderLine's fit_profile.txt. Yue ruled 2026-12-01 'warn and read for now' "
                  "(WP-2309 (a'); GSAS-II's xye importer refuses such a row). "
                  "tests/test_readers.py::test_a_wide_file_whose_first_columns_are_a_scan_still_reads"),
        response="warning",
        responds=("hold back every esd and the scale until column 3 is checked to be the "
                  "esd of column 2; if it is not, re-export two or three columns")),
    Row("PATTERN_DEAD_CHANNELS", "code"),
    Row("PATTERN_DUPLICATE_POINTS", "code", tier=1, ambiguity=1,
        evidence=('info; fires exactly when a 2theta (or flight-time) value repeats with an '
                  'identical intensity and the repeats are dropped (base.py:530-546). A repeat '
                  'with a different intensity raises instead (base.py:522-529), so no datum is '
                  'lost: the dropped point equals the kept one. io/CLAUDE.md § What a reader may '
                  'repair classes it as a report. '
                  'tests/test_readers.py::test_a_repeated_point_with_the_same_intensity_is_dropped'),
        grounds='Arithmetic: dropping a point identical to its neighbour loses no information.',
        response='info',
        responds='note that identical repeated points were dropped; nothing to do',
        scope=('all',)),
    Row("PATTERN_INTENSITY_BASIS_UNKNOWN", "code", tier=1, ambiguity=3,
        evidence=("a statement about the file: the GSAS reader raises it exactly when a "
                  "time-of-flight bank declares none of the three things that settle what "
                  "a channel holds (a SaveGSS header stating the bin-width multiplication, "
                  "an STD raw-histogram layout, a TIME_MAP bintype; an ESD layout is not one, "
                  "#1980; "
                  "io/formats/gsas.py _intensity_basis), and the HDF5 reader when a "
                  "declared flight-time pattern's signal states no unit, one naming neither a "
                  "count nor a per-us division, "
                  "or one with a time word the reading does not understand (counts us, "
                  "counts/ms; io/formats/base.py basis_from_unit; the .xy reader shares "
                  "that reading and leaves the saying to the fit's refusal), or when that "
                  "unit contradicts the axis's @distribution flag (hdf5.py _distribution: "
                  "counts with 1, a count per us with 0; the file states one fact twice and "
                  "neither statement is taken, #2328; a flag beside no usable unit is quoted "
                  "and not taken, being one program's word, Mantid's, at the cost of one "
                  "assignment), and leaves "
                  "intensity_basis None; "
                  "it tests no value, a count per channel and a count per us being both "
                  "plausible positive reals, and changes nothing in the read: which one the "
                  "bank holds is how it was reduced, a fact the file does not settle (DESIGN.md "
                  "Rules, 1, third kind), so a fit of the bank is refused until it is "
                  "declared (schemas.pattern.require_intensity_basis, ruled 2026-11-24 on "
                  "#1548)"),
        response="warning",
        responds=("set pattern.intensity_basis from how the bank was reduced before fitting "
                  "it: until then Refinement.fit, run_stage, predict and suggest refuse the "
                  "bank by name, because the two readings differ by the channel width W(T), "
                  "a slope across the bank that a displacement parameter absorbs")),
    Row("PATTERN_INTENSITY_NET", "code", tier=1, ambiguity=1,
        evidence=("a record of which column was read: the file states only "
                  "_pd_proc_intensity_net, and the code names it with the IUCr "
                  "pdCIF dictionary's definition (_pd_proc.intensity_net); y is "
                  "not changed"),
        response="info",
        responds=("note which column was read as the intensity and hold the background "
                  "at zero only if the column's minimum agrees with its label")),
    Row("PATTERN_INTENSITY_NOT_COUNTS", "code", tier=1, ambiguity=1,
        evidence=("warning; arithmetic, no threshold: fires exactly when a pattern read "
                  "with no σ holds an intensity strictly between 0 and 1 or below 0, the "
                  "count, how many are below 0 and the 2θ runs in the message. No count "
                  "takes such a value, and the Poisson fallback √max(y, 1) gives it "
                  "σ = 1, so a pattern normalised below one count is fitted unweighted; on a "
                  "background-subtracted column √y is wrong at every point, not only at the "
                  "floor. A "
                  "zero is not counted: on raw counts one count at a zero count is the "
                  "floor's purpose "
                  "(TOPAS 1/Max(Yobs, 1), Technical Reference section 6.2). A column "
                  "proportional to counts and never below 1 is weighted right up to a "
                  "factor that moves χ² and no parameter or esd, so it is silent. "
                  "Proposed in WP-2002 B5.2, agreed by the maintainer on PR #1050; "
                  "silent on 58 of the 59 tracked files read with no σ (2026-11-17); the "
                  "59th, the synthetic bruker_raw4_scrambled.raw, also says "
                  "PATTERN_INTENSITY_SCALED, which gives no count at the floor"),
        response="warning",
        responds=("quote χ² and esds knowing the weights are assumed, and the "
                  "parameters too where most points sit at the floor; supply σ "
                  "carried from the raw counts where the intensities were scaled or had a "
                  "background subtracted")),
    Row("PATTERN_INTENSITY_SCALED", "code", tier=1, ambiguity=1,
        evidence=('warning; eight send sites in seven modules, one meaning: the stored values do '
                  'not give the raw counts by a scale the reader can establish. Seven sites withhold sigma, so the '
                  'Poisson fallback applies to a quantity that may be a rate (wrong by sqrt(t)). '
                  'Sites: base.py sigma_by_arithmetic (neither y nor y*t whole numbers, or no counting time, '
                  'the Rigaku and Bruker RAW path), brml.py:321-333 (unit not counts), '
                  'uxd.py:210-222 (cps with no usable _STEPTIME), xrdml.py:305-324 (cps with no '
                  'counting time, or an unrecognised unit), gsas.py:1162 (an STD bank with '
                  'counter number above 1, whose value the manual does not say is a total or a '
                  'mean), hdf5.py _withhold_density_sigma (a flight-time signal stated as a '
                  'density per us that is not a count over us alone, counts/us/uAh or 1/us, or '
                  'holds a negative value: y*W is then not the count, for an unnamed or extra divisor '
                  'or a subtraction, and the Poisson fallback on y is wrong by sqrt(W), which '
                  'varies along a logarithmic bank, besides that divisor or subtraction, #2328). '
                  "The eighth, fullprof_ins0.py:242-251, reports a WinPLOTR header "
                  "saying its sigmas 'will not be rigourously right' and keeps sigma = sqrt(y), "
                  "the weight FullProf 8.20 (measured) and GSAS-II's G2pwd_FP.py both give the "
                  "format: withheld, the fallback sqrt(max(y, 1)) would fit the deposit's final "
                  "zero count at full weight. generality.md names 'sigma withheld because the scale is unknown' as "
                  'the tier-1 example. Measured, not assumed: a .ras declaring counts and '
                  'storing 84.3047 (and 3.4 % integral in a second), two of three real .rasx '
                  'declaring counts and storing values no scale in 1/400..400 makes integral, '
                  'every COUNTS block of 3774 .uxd points integral (io/CLAUDE.md § σ; '
                  'tests/test_readers.py::test_the_declared_intensity_unit_is_a_claim_and_does_not_decide_sigma, '
                  '::test_the_real_v4_fixture_withholds_sigma_because_no_scale_verifies, '
                  '::test_a_udf_with_scaled_intensities_withholds_sigma_and_says_so; '
                  'tests/test_reader_hdf5.py::test_a_density_that_is_not_a_count_over_us_alone_withholds_sigma, '
                  '::test_a_density_with_a_negative_value_withholds_sigma)'),
        grounds=('The act is withholding a number that cannot be derived, never faking one; the '
                 "base site's decision rests on INTEGRAL_TOL, which has its own row. For "
                 "counts/us/uAh a refiner could weight by sqrt(y/W), right up to a constant; "
                 "the reader does not, because the constant, and so the one-count floor, is "
                 "unknown.")),
    Row("PATTERN_NET_HAS_BACKGROUND", "code", tier=3, ambiguity=3,
        evidence=("warning; fires when a column the file labels background-subtracted "
                  "(_pd_proc_intensity_net, the IUCr pdCIF definition) never comes within "
                  "NET_BACKGROUND_MIN_SIGMA = 5 of zero in y/sigma; the statistic is "
                  "arithmetic, the 5 is ours: the smallest y/sigma is 14.1 (COD 2242872, "
                  "synchrotron capillary), 955 (2017714, Stoe Stadi-P), 1212 (2242532, "
                  "PANalytical MPD Pro) and 6037 (2310780, neutron) against |y|/sigma of order "
                  "1 on a synthetic zero baseline; misfires on a subtracted pattern "
                  "windowed onto a peak cluster; reports only, y is never shifted and "
                  "the caller decides, as Rule 1's third kind asks"),
        grounds=("Reports only and shifts nothing; the threshold sits between a measured "
                 "zero baseline (order 1) and four unrelated deposits (four laboratories, "
                 "four instruments, four materials; 14 to 6000), with a stated "
                 "misfire; the 5 is rietx's own, so the row stays tier 3 (ruled "
                 "2026-10-24, #1006 round 3). The evidence is that the warning fires on four "
                 "unrelated deposits; silence is shown only on a synthetic zero baseline "
                 "(test_readers.py), with real subtracted deposits pending. A subtracted "
                 "pattern windowed onto a peak cluster, with no empty baseline in range, "
                 "misfires."),
        approved="2026-10-24",
        response="warning",
        responds=("hold a scale, ADP or fraction back as less certain until the column's "
                  "background is settled: tell whether a background was left in or the "
                  "range holds no empty baseline, then refine one or hold it at zero")),
    Row("PATTERN_ROWS_DROPPED", "code", tier=3, ambiguity=3,
        evidence=("warning; three raise sites, three acts, one code. (1) "
                  "io.formats.base.finite_rows (reported by _rows_dropped): a row with a "
                  "NaN or infinite 2theta, count or sigma is dropped and its 2theta runs "
                  "named. This site is arithmetic, Rule 1's first kind: a NaN carries no "
                  "value to fit, and dropping it and zero-weighting it give the same "
                  "chi-squared (docs/practice.md § A NaN or infinite value in a pattern "
                  "file; GSAS-II keeps the point at weight 0, silently). (2) "
                  "io.formats.xy.read_xy: the file's column count is the most common one "
                  "among its numeric rows, a tie going to the last row's, and a row with "
                  "another count is dropped and named by line (issue #266). (3) "
                  "io.formats.xy.read_xy: a line between the first and last data row that "
                  "is not a row of numbers is dropped and named by line (issue #897), "
                  "where GSAS-II's xye importer refuses the file (G2pwd_xye.py). Sites 2 "
                  "and 3 are rietx's own and are what this tier covers. Measured on: issue "
                  "#266 (one reporter, a PDFgetX2 numeric header row); 22 repository files "
                  "with a header above the data, skipped silently; no repository pattern "
                  "with a line inside the data; one real ILL D1B quench file whose first "
                  "row carries a seventh field and is dropped "
                  "(tests/test_d1b_co3o4_quench.py::test_every_real_file_reads_with_the_"
                  "stated_shape); 0 of the 13 real fixtures fire it falsely "
                  "(tests/test_readers_robust.py::test_no_real_fixture_trips_a_check_on_"
                  "what_its_reader_hands_back). Two to three laboratories, not counted by "
                  "instrument. Fails when a header row has the data's own column count, "
                  "or when a short row is a measured point"),
        grounds=("Sites 2 and 3 fail the unanimity gate: a caller whose '10.2 n/a' is a "
                 "lost measured point may prefer GSAS-II's refusal, and one whose data "
                 "mixes 2 and 3 columns would lose rows. Whether a dropped line was a "
                 "point is a fact outside the file, so the reader drops it, names each "
                 "line and reads on rather than losing every other point. Site 1 alone "
                 "would be tier 1; one row covers the code, and a split would need a "
                 "second code. Ruled by Yue 2026-11-22 (WP-2006 § Rulings 16, 'All as "
                 "recommended')."),
        approved="2026-11-22", response="warning",
        responds=("before quoting a cell, scale or fraction, check each named line or "
                  "2theta run; where a dropped row was a measured point, correct the file "
                  "and read it again")),
    Row("PATTERN_SCAN_REVERSED", "code", tier=1, ambiguity=1,
        evidence=('info; fires exactly when the points are stored strictly high to low (every '
                  'step <= 0 with at least one < 0) and they were reversed (base.py:505-520). '
                  'The reversal is lossless and io/CLAUDE.md § What a reader may repair classes '
                  'it as a report. '
                  'tests/test_readers.py::test_a_scan_stored_high_to_low_is_reversed_and_says_so'),
        grounds='Arithmetic: reversing the order of a measurement changes no value.',
        response='info',
        responds='note that the scan was stored backwards and reversed; nothing to do',
        scope=('all',)),
    Row("PATTERN_SIGMA_CONSTANT", "code", tier=1, ambiguity=3,
        evidence=('warning; fires exactly when every sigma of the pattern holds one value '
                  '(readers.py:194-215), a test of equality with no threshold. It changes '
                  'nothing: the sigma is kept and the fit is unweighted, whichever reader '
                  'produced the column (readers.py hook, io/CLAUDE.md § σ). Whether the constant '
                  'is a placeholder (issue #266: xy adopted a third column of 1.0) or a real '
                  'uniform esd is outside the pattern, so the message states the value and the '
                  'suggestion names both readings. '
                  'tests/test_readers_robust.py::test_a_constant_sigma_is_kept_and_reported (xy '
                  'and gsas); silent on all 13 real fixtures '
                  '(::test_no_real_fixture_trips_a_check_on_what_its_reader_hands_back)'),
        grounds=('The statistic is arithmetic and the package acts on nothing; it reports the '
                 'number with its meaning (Rule 1, third kind).')),
    Row("PATTERN_SIGMA_NONPOSITIVE", "code", tier=1, ambiguity=1,
        evidence=("warning; arithmetic, no threshold: fires exactly when a file's σ column "
                  "holds an entry of zero or below, the count, how many record y = 0 and the "
                  "2θ runs in the message, or when every entry is, and the column is not "
                  "read. An esd of zero claims an exact intensity and a "
                  "negative one has no meaning, so neither is a weight. GSAS-II 5.8.4's fxye "
                  "reader zero-weights such a channel (G2pwd_fxye.py:86-91, checked "
                  "2026-10-19); its xye reader and FullProf 8.20 replace it silently, and "
                  "TOPAS is silent (docs/practice.md, A zero or negative esd). Ruled "
                  "2026-10-19 (WP-2002 B5): no weight by default, warn at ingestion, an "
                  "option to correct"),
        response="warning",
        responds=("quote the cell, scale and every esd as a fit of the other points, check "
                  "the software that wrote the column, and where the points are zero counts "
                  "read the file with nonpositive_sigma='poisson'; RefinementResult.sigma_rule "
                  "counts what the fit weighted by which rule")),
    Row("PATTERN_SIGMA_FROM_DENSITY", "code", tier=1, ambiguity=1,
        evidence=("info; the NeXus/HDF5 reader raises it on a flight-time scan whose "
                  "signal states a count over µs and nothing else (intensity_basis "
                  "'density', base.is_count_per_us), holds no negative value, and whose "
                  "NXdata group has no errors dataset, or one with no positive entry, which "
                  "the message names with what it held (hdf5.py read_hdf5, "
                  "base.sigma_from_density). Any other density (counts/us/uAh, 1/us, a "
                  "negative value) has sigma withheld with PATTERN_INTENSITY_SCALED. "
                  "Such a channel holds N/W, so sigma is the "
                  "Poisson sigma of N = y*W divided by W, sqrt(max(y*W, 1))/W, the composition "
                  "base.sigma_from_scaled already makes for a rate (uxd's _2THETACPS). W is "
                  "numpy.gradient of the file's finite flight times (base.channel_widths, "
                  "from the first channel read to the last, taken before a row with a NaN "
                  "intensity is dropped), the width the "
                  "flight-time model multiplies a counts bank by "
                  "(CompiledTOFModel.channel_width_factor): exact on a constant step, and on "
                  "a logarithmic one W is off by (rho-1)^2/(4 rho) inside and about (rho-1)/2 "
                  "at the two end channels, so sigma by (rho-1)^2/(8 rho) and about "
                  "(rho-1)/4, rho = 1 + dt/t, both pinned in closed form; where the step "
                  "changes inside a bank W is the mean of the two centre spacings beside "
                  "the channel (5 and 7 us for 4 and 8; no test pins this, and the error "
                  "grows with the step ratio), which puts sigma "
                  "about 11 % low and 7 % high at the pair of channels where 4 us meets "
                  "8 us. No threshold. Checked on synthetic files only: no file held "
                  "states a count per us in NXdata. This "
                  "reader refused every flight-time axis before #2328, so no earlier sigma "
                  "is replaced; the Poisson fallback sqrt(y) would be sqrt(W) too large (2.0 "
                  "on a 4 us bank). "
                  "tests/test_reader_hdf5.py::test_a_stated_density_on_a_constant_step_takes_the_counts_sigma, "
                  "::test_a_stated_density_on_a_log_binned_bank_is_within_the_gradients_error, "
                  "::test_a_density_with_errors_or_a_stated_count_takes_no_derived_sigma, "
                  "::test_a_density_whose_errors_dataset_has_no_positive_entry_takes_the_derived_sigma, "
                  "::test_a_row_with_no_intensity_leaves_its_neighbours_widths"),
        grounds=("Arithmetic on a declared unit: a count per µs times the channel's width "
                 "is the count, and a count's sigma is Poisson (Larson & Von Dreele 2004, "
                 "GSAS manual LAUR 86-748, p. 127, for the normalisation). No refiner "
                 "found acts otherwise on what the file states. One who knows the label is "
                 "wrong would: a charge, monitor or vanadium spectrum also divided out, or a "
                 "subtraction that left every value positive (above the one-count floor, "
                 "sqrt(y) carries the same error times sqrt(W)); or channels that hold "
                 "counts, where this sigma is sqrt(W) too small and sqrt(y) is right, but "
                 "the stated basis is wrong too. The code records the derivation and its "
                 "suggestion names each way out. A unit that names another division or no "
                 "count, and a negative value, withhold sigma (PATTERN_INTENSITY_SCALED)."),
        response="info",
        responds=("note that sigma was derived from the stated unit and the channel "
                  "spacing; if the channels hold counts, set intensity_basis to 'counts' "
                  "and sigma to None")),
    Row("PATTERN_SUB_POISSON", "code", tier=1, ambiguity=3,
        evidence=("warning; the NeXus/HDF5 reader raises it on a scan it read as counts "
                  "with the Poisson sigma (no errors dataset, every value whole) whose "
                  "noise ratio is under SUB_POISSON_RATIO (hdf5.py _sub_poisson). The "
                  "ratio is the median of |2y_i - y_(i-2) - y_(i+2)| / sqrt(4y_i + "
                  "y_(i-2) + y_(i+2)) over the half-normal median, the DER_SNR noise "
                  "estimate (Stoehr et al. 2008, ASP Conf. Ser. 394, 505) put on a "
                  "Poisson scale: for counts the quotient has unit variance, and peaks "
                  "and structure only raise it. It changes nothing: the values and the "
                  "Poisson sigma are kept. Whether the scan was simulated, smoothed or "
                  "interpolated is the file's history, so the message states the ratio "
                  "and the suggestion names each reading (issue #1618 item 1). "
                  "tests/test_reader_hdf5.py::test_a_noise_free_block_of_whole_numbers_is_read_and_reported, "
                  "::test_poisson_counts_at_any_level_read_silently"),
        grounds=("The Poisson scaling is arithmetic on the counts and the estimator is "
                 "DER_SNR's; the package acts on nothing and reports the number with its "
                 "meaning (Rule 1, third kind)."),
        response="warning",
        responds=("quote no chi2 or GoF from a fit to the scan as counting error; quote "
                  "no esd of a cell, scale or fraction from it while the scan may be "
                  "simulated or smoothed (a uniform scale cancels from the chi2-scaled "
                  "esds); for processed counts, supply the processing's esds in the "
                  "NXdata errors dataset or as pattern.sigma")),
    Row("PATTERN_TOTAL_SCATTERING", "code", tier=3, ambiguity=1,
        evidence=("error; a refusal by file shape (issue #1240). It fires when the file's own "
                  "#L line labels its first two columns r and G/g, or Q and S/F; when its "
                  "header is PDFgetX2's (a 'History written' line and the Get_XPDF banner) or "
                  "PDFgetX3's ([DEFAULT], bare or behind #, with qmaxinst or a PDFgetX3 version); or, with "
                  "neither, on a .gr/.sq/.fq suffix, which the message says matched the name "
                  "only. An abscissa labelled r or Q is not 2θ by definition, so reading it as "
                  "2θ is wrong arithmetic, and no reader in the build reads G(r), S(Q) or F(Q) "
                  "(#192 is fenced). An ordinary 2θ .xy, one whose comment mentions G(r), and a "
                  "Q-axis .chi are not claimed (tests/test_readers.py). The label and header "
                  "halves stand on what the file says; the suffix-only half is a judgement "
                  "about naming habits. Negative control over 27 524 local text-suffixed "
                  "files (1 658 macOS metadata files excluded): it claimed 40, all "
                  "PDF-community files (10 by header, 25 by an #L line, 5 .gr by suffix "
                  "alone, all genuine G(r)), and no 2θ pattern"),
        grounds=("The suffix-only tier refuses a bare G(r) file that reads as a plain "
                 "two-column profile, where io/CLAUDE.md § Refusals gates suffix matches "
                 "negatively; it is the only evidence these files carry, and the message "
                 "says the name matched and that renaming the file gets past it; approved "
                 "by Yue, 2026-10-31 (PR #1241)."),
        approved="2026-10-31",
        response="error",
        responds=("nothing to fit: open the diffraction pattern the reduction started from, or "
                  "rename a 2θ scan that only carries a .gr, .sq or .fq suffix"),
        scope=("all",)),
    Row("PATTERN_UNDERSAMPLED", "code", response="warning",
        responds=("read an intensity- or width-derived number (a fraction, an ADP, a size, "
                  "a strain, an instrument width) as less certain than its esd, and "
                  "re-collect at a step near FWHM/5 where it must be quotable"),
        scope=("qpa", "structure", "microstructure", "calibration", "magnetic")),
    Row("PATTERN_WEIGHT_UNUSABLE", "code", tier=1, ambiguity=1,
        evidence=("info; a report that fires exactly when a present weight column was not "
                  "read. Where no entry is positive the fallback is the file's own (no "
                  "sigma = 1/sqrt(w) for any point; the dictionary defines _pd_proc_ls_weight "
                  "as the least-squares weight, w >= 0). Where only some entries are negative "
                  "or null (? or .), dropping the whole column is a choice the reader makes, "
                  "as 1.10.0 did; the report says the column was dropped and counts negative "
                  "and missing entries separately. Yue ruled on 2026-10-26 to keep the whole-"
                  "column fallback: no program surveyed uses a pdCIF weight column "
                  "(docs/practice.md, A pdCIF weight column with bad entries, #1181)"),
        response="info",
        responds=("nothing: the weights are not used, sigma is the Poisson value, so quote "
                  "chi2 and esds as for a pattern with no weights")),
    Row("PATTERN_X_AXIS_ASSUMED", "code", tier=2, ambiguity=3,
        evidence=('warning; fires when a format states an axis label that is absent or not one '
                  'it recognises as 2theta and not one it recognises as another quantity, and '
                  'the x column is then read as 2theta in degrees (base.py:586-604, check_axis; '
                  'called by ras, rasx, uxd, xrdml, brml, bruker_raw, others). A recognisably '
                  'non-2theta axis is refused by name in the same function, so this is only the '
                  'unrecognisable case. Practice: GSAS-II 5.8.4 reads an x column as 2theta with '
                  'no label check in its xye importer (G2pwd_xye.py:55-77 sets if2theta '
                  'unconditionally for non-.chi files), and its Rigaku and PANalytical importers '
                  'take the first column as 2theta without testing the header '
                  '(G2pwd_rigaku.py:222-240, G2pwd_Panalytical.py:90-108). FullProf and TOPAS: '
                  'not checked. '
                  'tests/test_readers.py::test_an_unrecognisable_axis_is_read_as_two_theta_and_says_so'),
        grounds=('The same default GSAS-II applies, plus a stated report; the data cannot rank '
                 'the alternatives, so the number is reported with its meaning.')),
    Row("PATTERN_X_AXIS_IMPLAUSIBLE", "code", tier=1, ambiguity=3,
        evidence=('warning; fires when the x axis of a 2theta pattern starts at or below 0 '
                  'degrees and some points are at or below 0 (readers.py:243-278). Nothing is '
                  'changed and the message names the interval to exclude. No Bragg reflection '
                  'lies at 2theta <= 0, which is the geometric fact; a scan through zero is real '
                  'on a detector covering both sides, so the code reports and does not refuse '
                  '(readers.py docstring, band 2). '
                  'tests/test_readers_robust.py::test_an_axis_reaching_zero_is_read_and_reported '
                  '(xy and gsas), '
                  '::test_a_lone_point_at_zero_names_an_interval_a_project_accepts. On the 112 '
                  'readable files of tests/data none fires and the smallest start is 0.4995 '
                  'degrees (probe, 2026-11-17)'),
        grounds=('The 0 degrees bound is the direct beam, physics; the code acts on nothing and '
                 'states the number with what to do next.')),
    Row("PATTERN_ZERO_WEIGHT_EXCLUDED", "code", tier=2, ambiguity=1,
        evidence=("info; fires exactly when a reader excluded points of no weight, and a "
                  "point of weight 0 adds nothing to sum(w r^2). Two of its sites read the "
                  "file's own zero weight: the pdCIF dictionary defines _pd_proc_ls_weight = 0 "
                  "as 'a data point not used for refinement', and a GSAS-II .gpx histogram "
                  "stores w = 0. The third, a FullProf Ins = 0 count of zero or below, takes "
                  "the default of both programs checked: FullProf 8.20 fits it at variance 1e6 "
                  "('Intensity fixed to 1.0 and variance to 1E6', measured WP-2309) and "
                  "GSAS-II 5.8.4 sets w = 0 (imports/G2pwd_FP.py:117-123, checked 2026-12-09)"),
        grounds=("Tier 2 for the Ins = 0 site, established practice; the other two are the "
                 "file's own word. Leaving zeros out biases a mean of a few counts up (a true "
                 "1.0 fits as 1.30) and keeping them at sigma = 1 biases it down (0.74), so "
                 "neither is right there and practice decides (WP-2337 § Rulings 2)."),
        approved="2026-12-22",
        response="info",
        responds=("nothing: the points of weight 0 are excluded, every other point keeps "
                  "its sigma")),
    Row("PAWLEY_OFF_DATA_RIDGED", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: a Pawley reflection with no emission line centred inside the "
                  "fitted data has no data column, so only the ridge sets its intensity, "
                  "except where an instrument tail carries part of its area onto the data "
                  "(WP-2351): such a line has a data column and is ridged by choice, not by "
                  "arithmetic, and the data then share in its value; "
                  "fires exactly when such reflections exist; the ridge's floor "
                  "(model.forward.PAWLEY_OFF_DATA_SCALE_FLOOR, tier 3) shapes the ridge and "
                  "decides nothing here")),
    Row("PAWLEY_OVERLAP_UNRESOLVED", "code"),
    Row("PEAK_ASYMMETRY_UNMODELLED", "code"),
    Row("PEAK_AXIAL_TAIL", "code"),
    Row("PEAK_CONTAMINATION_LINE", "code"),
    Row("PEAK_EXPECTED_FALSE_LINES", "code"),
    Row("PEAK_KALPHA2_ALIAS", "code"),
    Row("PEAK_KALPHA2_RESIDUAL", "code"),
    Row("PEAK_LIST_TOO_SHORT", "code"),
    Row("PEAK_NOT_SEPARABLE", "code"),
    Row("PEAK_NO_INTENSITY", "code", tier=1, ambiguity=1,
        response="info",
        responds=("read the listed components as excluded from usable() and kept in peaks "
                  "for a report; a 2θ on the zero bound is not a measurement, and one under "
                  "its esd is a reading of PEAK_NO_INTENSITY_SIGMA"),
        evidence="Arithmetic: a record of main's no_intensity flag, which "
                 "pick._flags_for sets for a component on its zero-intensity bound "
                 "or under PEAK_NO_INTENSITY_SIGMA of its own esd (that threshold "
                 "owned by its own row) and which the editor's set_flags can set by "
                 "hand. The message names the three causes and says what is true of "
                 "all of them, that the component is excluded from usable() and kept "
                 "in peaks; it moves no flag, threshold or usable() (Yue, #993 "
                 "round 2, 2026-10-21)."),
    Row("PEAK_POSITION_AT_BOUND", "code", tier=1, ambiguity=1,
        response="info",
        responds=("read a listed component's 2θ as its bound's, with a σ(2θ) that is the "
                  "curvature at the bound and omits how far past it the fit would have moved"),
        evidence="Arithmetic: a record of main's position_at_bound flag, a component whose "
                 "fitted 2θ equals its box bound (PEAK_POSITION_BOUND_FWHM × the window's "
                 "seed FWHM) to 1e-8 relative, so the reported 2θ is the bound's and "
                 "its σ is the curvature there, which leaves out how far past "
                 "the bound the fit would have moved. It moves no flag, threshold or usable(); the level "
                 "is info everywhere (Yue's ruling, #993 round 2, 2026-10-21: of the "
                 "19 usable above-bar components freed on 16 Oct, 12 moved away from "
                 "the lattice's line and 7 towards it)."),
    Row("PEAK_EQUATION_SHARED_ACROSS_WAVELENGTHS", "code", tier=1, ambiguity=2,
        evidence=("physics: a size-like width coefficient in degrees is (180/pi)K lambda/L, "
                  "so one specimen needs coefficients in the ratio of the wavelengths, while "
                  "a strain-like one reads no lambda (Scherrer; params/multi.py "
                  "SIZE_LAMBDA_POWER); the package cannot tell which term the user wrote, so "
                  "it warns rather than converts. Fires exactly where a degree-valued peak "
                  "equation's coefficient is one column across patterns declaring two or more "
                  "wavelengths (joint._peak_equation_sharing_diagnostics; maintainer's ruling "
                  "of 2026-11-20, option a, WP-2107), unless the expression reads "
                  "wavelength, which states the term's lambda dependence as a parametric "
                  "equation states a driven coefficient's (WP-2152, settled by Claude under "
                  "the maintainer's 'your call', 2026-11-22). The parametric silence is per "
                  "coefficient and this one per equation, so a degree-valued size term or "
                  "constant in that same expression goes unwarned"),
        response="warning",
        responds=("do not quote the named equation's coefficients as one size or width "
                  "for every pattern; unshare a wavelength-dependent term's coefficient with "
                  "Declaration(per_pattern=...) and refit, and keep a term that reads no "
                  "wavelength shared")),
    Row("PEAK_WIDTH_NOT_POSITIVE", "code", tier=1, ambiguity=1,
        evidence=("physics: a Gaussian variance and a Lorentzian FWHM cannot be negative; "
                  "fires exactly where a phase's width peak equations take Γ_G² or Γ_L "
                  "below zero at a fitted reflection (staged.check_peak_width_positive, "
                  "WP-2107)"),
        response="warning",
        responds=("bound the named equation's coefficients or rewrite its term so it "
                  "cannot go negative, refit, and do not quote the widths or coefficients "
                  "until it is silent")),
    Row("PEAK_POSITION_PRECISION", "code"),
    Row("PEAK_SHOULDER_SEEDED", "code"),
    Row("PEAK_SIGMA_ASSUMED", "code"),
    Row("PEAK_UNRESOLVED_SHOULDER", "code"),
    Row("PEAK_UNRESOLVED_SPLIT", "code"),
    Row("PEAK_WIDTH_CAPPED", "code"),
    Row("PEAK_WIDTH_LAW_MISMATCH", "code"),
    Row("PHASE_HELD_IN_PATTERNS", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: an info record of the holds the answer's stage already made "
                  "(StageResult.held): a structure row held by phase_support_sigma on the "
                  "joint significance (StageResult.held's row, WP-1325, WP-2003 C10), and a "
                  "scale row held where the pattern "
                  "has no reflection of the phase in range (WP-1958), and a pattern's own "
                  "peak-only instrument rows held where it sees no phase (WP-2049, "
                  "WP-2028); counts the patterns, "
                  "inherits neither threshold, gates nothing (WP-2028)"),
        response="info",
        responds=("read a value in a listed pattern's row, a blank pattern's instrument "
                  "row included, or that pattern's fraction of "
                  "the phase, as the value handed in rather than a measurement")),
    Row("PHASE_UNCONSTRAINED", "code"),
    Row("PLAN_FREES_NO_MOMENT", "code", tier=1, ambiguity=1,
        evidence=("a statement about the plan: fires exactly when a phase has a moment DOF "
                  "neither locked nor held by the caller and no glob of run_stages() frees "
                  "any of its moment DOFs through ParameterTable.would_free, so the moment "
                  "is the start value with no esd; where = each held site's modulus path, then "
                  "the phase's scale (the coupling, so the level stays warning under "
                  "structure and qpa); takes no action (WP-1418, #1082: a "
                  "synthetic k = (0, 0, 1/2) child under mccusker_default and "
                  "mccusker_structural kept 3.6 against 3.0 mu_B and said nothing)"),
        response="warning",
        responds=("read every moment in result as the value supplied, not refined, and refit "
                  "under a plan that frees phases.*.atoms.*.moment.dof* before quoting a "
                  "moment or the nuclear values beside it")),
    Row("QPA_ESD_UNAVAILABLE", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: a weight fraction normalises by the sum of scales, so a scale "
                  "with no measurable esd (statistics.normal_covariance drops its column) "
                  "leaves every fraction's esd unmeasured; fires exactly then (CLAUDE.md: "
                  "consumers mark, never clamp)")),
    Row("QPA_FRACTION_RANGE", "code", tier=1, ambiguity=3,
        evidence=("arithmetic: an info record on every width profile whose fit carries an esd, "
                  "with no threshold (B12 3(a), ruled 2026-10-19, replacing "
                  "QPA_FRACTION_UNDETERMINED); states the range and excess the profile "
                  "computed, whose cut is FRACTION_PROFILE_DCHI2's row")),
    Row("QPA_INTENSITY_FACTOR", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: W_p reads S_p·(ZMV)_p as the phase's whole intensity, and "
                  "intensity = scale × factor, so the fitted scale absorbs 1/mean factor "
                  "and the fraction moves with it; fires exactly where a measured phase of two or more carries "
                  "an intensity_factor equation that is not 1 everywhere in range "
                  "(WP-2107)"),
        response="warning",
        responds=("read the named phase's weight fraction as scaled by its mean factor, "
                  "or normalise the factor and refit, before quoting a fraction")),
    Row("QPA_UNAVAILABLE", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: weight fractions divide by the sum of the weighted scales, "
                  "which is zero or less; fires exactly then (refine.py "
                  "_qpa_unavailable_diagnostics)")),
    Row("RAS_ATTENUATOR_PRESENT", "code", tier=2, ambiguity=3,
        evidence=('warning; fires when a Rigaku .ras or .rasx third column (the attenuator '
                  'factor) is not 1 over some finite points (ras.py:187-215, shared with rasx). '
                  'The factor is not applied and sigma is not routed through it: column 2 is '
                  'read as stored. This one is NOT measured: the structural test (which of raw '
                  'or product runs continuously across a transition) needs a file where the '
                  'column varies, and the five obtainable files all hold it constant (1.0 in '
                  'four, 0.0 in one synthetic; tests/data/README.md 829-833; ras.py docstring). '
                  'So the convention is open and the reader says so. The act taken, reading '
                  'column 2 as stored and ignoring column 3, is what GSAS-II 5.8.4 does by '
                  'default (G2pwd_rigaku.py:222-240 reads columns 0 and 1 only, weights '
                  '1/max(1,y)); the other formats differ (xrdml applies, brml leaves y alone) '
                  'because those were measured. FullProf, TOPAS: not checked. '
                  'tests/test_readers.py::test_an_attenuator_column_is_reported_and_never_applied'),
        grounds=('Not applying is the established default and the one the unmeasured case '
                 'permits; the report states that the convention is unresolved.')),
    Row("READER_OPTION_IGNORED", "code", tier=1, ambiguity=1,
        evidence=("info; fires exactly when a reader option is passed that the chosen format's "
                  'options tuple does not contain, and it is not applied (base.py:279-292). An '
                  'option no format takes is a typo and raises instead (base.py:276-279), so '
                  "this only records the format's own vocabulary against the caller's request; "
                  'the READER_OPTIONS == union of fmt.options meta-test holds the two apart. '
                  'tests/test_readers.py::test_an_option_this_format_does_not_take_is_dropped_but_reported; '
                  'tests/test_tof_axis.py:620-627, 793'),
        grounds="Arithmetic: the format's declared options decide, nothing is chosen.",
        response='info',
        responds=('note that the named option did not apply to this format; drop it or check '
                  'which reader claimed the file'),
        scope=('all',)),
    Row("RECIPE_BACKGROUND_PEAK_DEGENERATE", "code", tier=3, ambiguity=3,
        evidence=("warning; io.recipe._warn_peak_is_a_polynomial: fires when a background "
                  "peak starts at a FWHM at or above the fitted span, and only reports: "
                  "the recipe asked for the peak, so it is built; where names the peak's "
                  "fwhm path. The rule is HumpComponent's own record (on a 16-term "
                  "polynomial the same peak walked to 24.8 deg wide and the fit returned "
                  "617 HIGH_CORRELATION findings). On the LaB6 recipe "
                  "(tests/data/powderline/example_LaB6) GSAS-II's peak ran to 8.77e10 deg "
                  "and TOPAS's stayed at 1.63 deg with an esd 51x its value. Fails where "
                  "the peak sits off-centre, so that it still falls to half height inside "
                  "the window and the docstring's argument does not hold. Dissenter: a "
                  "caller modelling a deliberate broad amorphous hump on a short range, "
                  "who wants it as a peak"),
        grounds=("Rare feature, judged on the judgement ground alone (the record's "
                 "rare-feature clause), one family: the LaB6 recipe with its two "
                 "reference engines, beside HumpComponent's record; no second instrument "
                 "or material. Not unanimous, since the broad-hump caller would keep the "
                 "peak, so the code changes nothing and reports the width against the "
                 "span. Ruled by Yue 2026-11-22 (WP-2006 § Rulings 17, 'All as "
                 "recommended')."),
        approved="2026-11-22", response="warning",
        responds=("hold an ADP or scale back as less certain while the background peak is "
                  "as wide as the fitted range; use the peak or extra Chebyshev terms, "
                  "not both")),
    Row("RECIPE_BACKGROUND_HELD_AT_ZERO", "code", tier=1, ambiguity=3,
        evidence=('read the site at io.recipe._read_background: fires only for a recipe stating a '
                  'Chebyshev term count, no coefficients and no refinement '
                  '(tests/test_recipe.py::'
                  'test_a_background_with_a_count_and_nothing_else_is_held_at_zero_and_warns). '
                  "GSAS-II's scripting setter pads a count with 0.0 terms, onto a first term a new "
                  'histogram starts at 1.0 (GSASIIscriptable.py:4148-4156 and :712, 5.8.4), so it '
                  'holds a flat count there. A real background left out is taken up '
                  'by the scale and the ADPs, the coupling WP-1055 measured from the other side. '
                  'The alternative, a refusal, would reject a file main read before 1.15'),
        grounds=("That nothing supplies a background is exact. Whether the pattern's background "
                 'was already subtracted is a fact outside the file, so the recipe is read as it '
                 'stands and the cost is stated.'),
        response='warning',
        responds=('state the coefficients or refine the background before quoting a fraction, an '
                  'ADP or an occupancy, unless the background was already subtracted')),
    Row("RECIPE_BACKGROUND_RESEEDED", "code", tier=1, ambiguity=1,
        evidence=('read the site at io.recipe._read_background: since WP-2006 Ruling 21 a stated '
                  'coefficient list is carried, restated on rietx\'s fitted range '
                  '(_carry_chebyshev; GSAS-II 5.8.4 chebyschev-1 is the same T_n basis, its range '
                  'ending at x[searchsorted(x, hi)]), and this code fires only for a recipe '
                  'stating a term count, its refinement and no coefficients, where nothing is '
                  'there to carry; the held shape is RECIPE_BACKGROUND_HELD_AT_ZERO '
                  '(tests/test_recipe.py::test_a_carried_background_is_gsas_ii_s_own_curve: '
                  '0.0056 counts against GSAS-II\'s y_bkg; '
                  '::test_a_background_stating_only_its_count_starts_at_zero)'),
        grounds='An unbounded linear block is solved jointly, so its start cannot move the answer.',
        response='info',
        responds='nothing, the terms refine from zero'),
    Row("RECIPE_BOUND_HONOURED", "code", tier=1, ambiguity=1,
        evidence=('read the site at recipe.py:266: fires when a recipe states min or max for a '
                  "parameter and the refinement applies them as bounds (scaled to rietx's unit); "
                  'the recipe states the bound, so applying it is the reading (upstream marks it '
                  "'not implemented in GSAS-II', which the docstring records as a difference, "
                  'not a drop)'),
        grounds='The recipe states the bound.',
        response='info',
        responds='nothing, the stated bounds are on the parameters named'),
    Row("RECIPE_CONVENTION_ASSUMED", "code", tier=2, ambiguity=1,
        evidence=('read the site at recipe.py:650: SH/L is split evenly into axial_sl = axial_hl '
                  "= SH/L / 2, the module docstring calling it 'adopted, not measured'. GSAS-II "
                  'evaluates exactly that split (pypowder.for:146 passes SPH/2.0 for both S/L '
                  "and H/L, 5.8.4), so the convention is the program's own; "
                  'tests/test_recipe.py::test_the_sh_l_split_is_declared_not_measured and '
                  '::test_this_pattern_cannot_distinguish_the_sh_l_split cover the fixture side'),
        grounds='The same split GSAS-II makes in its own profile evaluation.',
        response='info',
        responds='note the axial apertures are the even split, as GSAS-II evaluates them'),
    Row("RECIPE_DISPERSION_DECLINED", "code", tier=1, ambiguity=1,
        evidence=('read the site at recipe.py:702: fires only when dispersion(sym, lam) raises '
                  'ValueError for a species of the structure (the bundled Cromer-Liberman table '
                  'spans 3-70 keV; lambda 0.1665 A is 74.5 keV) and sets Source.dispersion = '
                  'None, so f = f0; the table has no value past its band and extrapolating would '
                  'be wrong '
                  '(tests/test_recipe.py::test_dispersion_is_declined_off_the_table_and_said, '
                  '::test_dispersion_stays_on_inside_the_table)'),
        grounds=("No tabulated value exists there; the decline is exactly the table's own "
                 'exception.'),
        response='info',
        responds=("note that f' and f'' are zero for this fit, and check the heavy species whose "
                  'K edge is near the beam')),
    Row("RECIPE_ENGINE_DEFAULT_DECLINED", "code", tier=3, ambiguity=3,
        evidence=("info; io.recipe._report_engine_default: fires when a size or strain "
                  "block exists with a null magnitude, and where names the block. GSAS-II "
                  "fills that with its project defaults, 1 um and 1000e-6 "
                  "(GSASII_DEFAULT_SIZE_UM, GSASII_DEFAULT_MICROSTRAIN; measured on the "
                  "committed LaB6 reference, where gamma exceeds the instrument-only "
                  "width by exactly that on 49 reflections). The reader declines them and "
                  "leaves the broadening at zero. The measured values are tier-2 evidence "
                  "of what GSAS-II does; the choice to decline is the tier-3 part. On that "
                  "pattern the strain default alone is 0.057 deg x tan(theta) against "
                  "peaks 0.027 deg wide. Dissenter: a caller comparing the two engines, "
                  "who would take GSAS-II's defaults so the Rwp gap means something; "
                  "PowderLine's rule 3 (translate the recipe, do not define one) reads "
                  "toward adopting"),
        grounds=("Rare feature, judged on the judgement ground alone (the record's "
                 "rare-feature clause), one family: the LaB6 recipe, the one reference "
                 "engine output that shows the default values. Whether to adopt an "
                 "engine's defaults depends on the caller's aim (the physics or a "
                 "cross-engine comparison), so it is not unanimous; the reader takes "
                 "the recipe's silence as zero and says so. Ruled by Yue 2026-11-22 "
                 "(WP-2006 § Rulings 17, 'All as recommended')."),
        approved="2026-11-22", response="info",
        responds=("note that the block's broadening starts at zero where GSAS-II starts "
                  "at its own defaults; give the block a start where the two engines "
                  "are being compared")),
    Row("RECIPE_FIELD_DROPPED", "code", tier=1, ambiguity=1,
        evidence=('read the five sites in recipe.py, all at info: Polariz. on PNC (GSAS-II '
                  'applies it to X-ray types only), Z = 0 fixed (no constant Lorentzian to state), '
                  "a background-peak gamma under one 2-theta step of the recipe's own pattern (a "
                  'width the data cannot hold), refinement_cycles (a Stage\'s max_iter is a '
                  'runaway guard) and refinement_algorithm (every GSAS-II algorithm minimises the '
                  'same weighted chi2, so a converged answer does not depend on it; at warning '
                  'until WP-2006). Each drops a field with no counterpart or no effect and names '
                  'it; a non-zero live value is refused, never dropped '
                  '(tests/test_recipe.py::test_a_non_zero_z_is_refused_and_a_zero_one_is_dropped, '
                  '::test_a_wide_hump_gamma_is_refused_and_a_narrow_one_dropped, '
                  '::test_refinement_cycles_is_dropped_with_a_reason, '
                  '::test_a_named_refinement_algorithm_is_dropped_at_info)'),
        grounds=('Each is a field the model cannot hold or an identity, reported by the '
                 'reader-repair rule.'),
        response='info',
        responds='read the dropped field from this message, since the model no longer holds it',
        scope=("all",)),
    Row("RECIPE_FIT_RANGE_CHANNELS", "code", tier=1, ambiguity=1,
        evidence=('read the site at recipe.py:464: fires on every recipe with a fit_range; the '
                  'mask is inclusive at both ends and zero-weight channels are left out, and the '
                  'message gives the count and its two end angles so the channel count can be '
                  'checked before any Rwp is compared; on the committed fixtures the mask '
                  "selects 3767 where GSAS-II's own fit_profile.txt shows 3768 and nothing is "
                  'snapped '
                  '(tests/test_recipe.py::test_the_reference_engines_fit_one_more_channel_than_this_mask)'),
        grounds=('An inclusive interval is arithmetic of the stated range; the one-channel '
                 'difference is stated, not corrected.'),
        response='info',
        responds=("check the channel count against the reference engine's before comparing any "
                  'Rwp')),
    Row("RECIPE_FLAG_DROPPED", "code", tier=1, ambiguity=1,
        evidence=('read the three sites at recipe.py:837 (Z flagged at zero), :962 (a '
                  'background-peak gamma flag) and :1222 (a size or strain half whose LG_eta '
                  'puts it at its off state): each is a refine flag the model cannot honour, '
                  'reported at warning because the fit then has one free parameter fewer than '
                  'the reference engine '
                  '(tests/test_recipe.py::test_an_off_state_half_is_held_and_said)'),
        grounds=("No parameter exists to receive the flag, and upstream's rule 4 forbids "
                 'ignoring one silently.')),
    Row("RECIPE_FLAG_TRANSLATED", "code", tier=1, ambiguity=1,
        evidence=('read the site at recipe.py:1230: fires when LG_eta is flagged and both halves '
                  "are on, so the recipe's (magnitude, eta) pair becomes two free coefficients "
                  '(lor = eta x total, gauss = ((1 - eta) x total)^2, the units measured against '
                  'the committed LaB6 GSAS-II output, '
                  'tests/test_recipe.py::test_gaussian_and_lorentzian_units_are_the_measured_ones, '
                  '::test_an_interior_eta_frees_both_halves)'),
        grounds=("A translation of one model's parameters into another's, measured against the "
                 "program's output."),
        response='info',
        responds=('note the two coefficients now refine independently where the recipe refined '
                  'one pair')),
    Row("RECIPE_NOTHING_REFINED", "code", tier=1, ambiguity=1,
        evidence=('read the site at recipe.py:1358: fires exactly when _flagged_paths returns '
                  'nothing, so the plan is one stage that frees nothing '
                  '(tests/test_recipe.py::test_a_recipe_that_flags_nothing_is_a_simulation)'),
        grounds='Deterministic from the flags.'),
    Row("RECIPE_PLAN_STAGED", "code", tier=3, ambiguity=3,
        evidence=("info; io.recipe._read_plan and _RECIPE_STAGE_ORDER: the flagged "
                  "parameters are freed over several stages in McCusker et al. (1999, J. "
                  "Appl. Cryst. 32, 36) turn-on order, cumulatively, so the last stage "
                  "frees exactly the recipe's set; where names "
                  "payload.refinement_controls and value is the stage count. One stage, "
                  "sample_broadening, is rietx's own addition before the coordinates. "
                  "PowderLine, the recipe's own engine, runs one pass over everything "
                  "flagged. tests/test_recipe.py::test_the_plan_is_staged_but_ends_at_the_"
                  "recipes_own_free_set checks the free set on example_DRX_33, not the "
                  "refined values; no measurement that one pass fails on any recipe, or "
                  "that staging lands at the same values. The generality judge "
                  "(2026-12-07) called the row weak for that reason"),
        grounds=("Rare feature, judged on the judgement ground alone (the record's "
                 "rare-feature clause), one family: PowderLine's recipe format, its two "
                 "committed examples (tests/data/powderline/example_DRX_33, "
                 "example_LaB6). Not unanimous: a caller reproducing the reference engine "
                 "would refine in one pass, as the root CLAUDE.md's rule on adopting "
                 "another code's protocol asks, while one starting from a poor model "
                 "would stage. The reader stages and names the stages. Ruled by Yue "
                 "2026-11-22 (WP-2006 § Rulings 17, 'All as recommended')."),
        approved="2026-11-22", response="info",
        responds=("note the stages the recipe's flags were split into; the last one frees "
                  "exactly the recipe's own set")),
    Row("RECIPE_SCALE_RESEEDED", "code", tier=1, ambiguity=1,
        evidence=('read the site at recipe.py:1263 and forward.seed_phase_scales (:4906-4935): '
                  "the recipe's scale (every recipe says 1) is replaced by the closed-form "
                  'factor that matches the summed calculated intensity to the data, split evenly '
                  'across phases; arithmetic, and the one authority shared with viz.compare '
                  '(tests/test_recipe.py::test_the_scale_is_reseeded_not_carried)'),
        grounds="Arithmetic area matching; a foreign scale is in another code's units.",
        response='info',
        responds='nothing, the scales start near the data and refine from there'),
    Row("RECIPE_SCHEMA_UNTESTED", "code", tier=1, ambiguity=1,
        evidence=('read the site at recipe.py:320: fires exactly when schema_version is not in '
                  'KNOWN_SCHEMA_VERSIONS, the versions the reader was checked against; nothing '
                  'is changed'),
        grounds='A membership test on a list of versions the reader was checked on.'),
    Row("RECIPE_ZERO_WEIGHT_EXCLUDED", "code", tier=1, ambiguity=1,
        evidence=('read the site at recipe.py:403: channels with weight <= 0 become excluded '
                  'regions (their run edges), with sigma set to 1 only as a placeholder under '
                  "the mask; a zero weight means the channel is not used (the pdCIF dictionary's "
                  "meaning of weight 0) and the same rule as WP-1952's sigma <= 0 leaves the "
                  'fit, never a floor'),
        grounds='Weight 0 states no information, so the channel leaves the fit.',
        response='info',
        responds='nothing, the excluded intervals are in the pattern',
        scope=('all',)),
    Row("RESOLUTION_NOT_POSITIVE", "code", tier=1, ambiguity=1,
        evidence=("physics: a Gaussian variance Gamma_G^2 cannot be negative; fires exactly "
                  "where the Caglioti function goes below zero in the fitted range, past "
                  "staged.RESOLUTION_CONE_TOL (tier 1)")),
    Row("RESOLUTION_UNCONSTRAINED", "code", response="warning",
        responds=("do not quote a width, a crystallite size or a strain from this fit; "
                  "calibrate the instrument on a standard first")),
    Row("RESTRAINT_BODY_CONTACTS_UNCHECKED", "code", tier=1, ambiguity=1, response="warning",
        responds=("before quoting a coordinate of a body whose torsion turned, read the "
                  "distances between its own atoms in result.geometry.distances (a folded "
                  "pair can be short enough to be listed as a bond): no check searched them"),
        evidence=("arithmetic: a fact about the pair list, not a threshold.  The anti-bump "
                  "builder skips two atoms of one rigid body in the body's own molecule by default "
                  "(its stored atoms and their images under the origin's site group, #1987) "
                  "(model.restraints.anti_bump_restraints, exclude_same_body=True), the "
                  "end-of-run search (stale_anti_bump_pairs) skips them always, and a declared "
                  "torsion moves such a pair (WP-1808), so a fold no row holds is never reported "
                  "(#1507: a chain folded to 1.498 A under a 3.0 A minimum).  Fires where the "
                  "phase has an anti-bump row and a declared torsion's angle moved during the "
                  "run; the message counts the rows inside the body "
                  "(model.restraints.body_own_rows); moves no value and gates nothing.  Scope "
                  "as RESTRAINT_PAIRS_STALE: the purposes whose numbers depend on atom "
                  "coordinates"),
        scope=("qpa", "structure", "magnetic")),
    Row("RESTRAINT_ON_FIXED_BODY_GEOMETRY", "code", tier=1, ambiguity=3, response="warning",
        responds=("read the restraint's row as no evidence on this fit, since no parameter "
                  "moves it, and its target as no check on the refined geometry; then drop "
                  "it, declare a body torsion that changes it, take its atoms out of the "
                  "body and restrain them as free atoms, or keep it as the template's "
                  "penalty"),
        evidence=("arithmetic, no threshold: every atom of the restraint is in one copy of one "
                  "rigid body (one frozen image, an isometry of the template, which is in "
                  "Angstrom so the cell does not move it either), or, for a body with no "
                  "torsion, in one copy of its molecule, its images under the origin's site "
                  "group included (model.restraints._one_molecule, #1987, WP-1816; one test, "
                  "tests/test_restraint_body_warning.py), and no declared torsion of "
                  "the body turns some of its atoms other than the two axis atoms and not the "
                  "others; each such torsion is a rotation fixing the axis and moving the rest "
                  "together, so the bond, angle, torsion or plane distance is the template's "
                  "for every value of every parameter the body has and the row's partial is "
                  "zero against each. Verified exactly, not sampled: over all 546 bonds, angles and "
                  "torsions of a generic seven-atom body with a chained torsion, the rule "
                  "reports the 45 that stay put when every torsion twists and the pose and "
                  "cell move, and no other (tests/test_restraint_body_warning.py). Read off the declaration, never "
                  "vary, so a held torsion keeps its restraint. A body with a Z-matrix is not "
                  "checked: its lines' lengths, angles and dihedrals are declared parameters "
                  "that can change the quantity (design review M20). Only the two axis atoms count "
                  "as on the axis, so an error lands on accepting. Action: a warning "
                  "that keeps the row, because a competent refiner who would act otherwise "
                  "can be named (the WP-1814 design review, 2026-11-09): one keeping a "
                  "restraint set across a with-body and a without-body comparison, for whom "
                  "the constant row is the template's penalty. Ruled by the maintainer, "
                  "2026-11-13: warn, keep the row (DESIGN.md Rules, 1: the action is of the "
                  "second or third kind, so ambiguity 3)")),
    Row("RESTRAINT_PAIRS_STALE", "code", tier=1, ambiguity=1, response="warning",
        responds=("before quoting a coordinate, or a fraction or moment read through them, "
                  "either rebuild the anti-bump list from the answer's coordinates and refit, "
                  "or, if a named contact is real, lower that species pair's minimum"),
        evidence=("arithmetic: a pair distance against the caller's own anti-bump minimum r0, for "
                  "a contact entered since the run began that no row restrains; a warning that "
                  "names the pair, moves no value and gates nothing.  r0 for a contact is the "
                  "strictest (largest) min_distance any row states for its species pair "
                  "(model.restraints._inside_contacts), so it is always a number the caller "
                  "wrote, and a species pair no row names is not searched.  Scope: the "
                  "purposes whose numbers depend on atom coordinates (rietx.purposes.PURPOSES; "
                  "qpa, structure, magnetic); a contact moves no line position, width or "
                  "instrument term"),
        scope=("qpa", "structure", "magnetic")),
    Row("RESTRAINT_TENSION", "code"),
    Row("RIGID_BODY_MISFIT", "code"),
    Row("RIGID_BODY_UNSUPPORTED", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: a free rigid-body rotation or shift whose Jacobian column is "
                  "zero has no information in the data; fires exactly then (refine.py "
                  "_rigid_body_unsupported)")),
    Row("ROUGHNESS_ABSORPTION", "code"),
    Row("ROUGHNESS_OUTSIDE_REGIME", "code"),
    Row("ROUGHNESS_UNCONSTRAINED", "code"),
    Row("SCALE_B_INSEPARABLE", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: over the fitted range a phase's scale and Biso columns "
                  "separate by less than SCALE_B_SEPARATION_FLOOR (2*sqrt(PINV_RCOND), tier "
                  "1), where pinv cannot tell them apart; names the hold "
                  "StageResult.scale_b_held records (tier 1)")),
    Row("SEQUENTIAL_CANCELLED", "code", tier="caller", ambiguity=1,
        response="warning",
        responds=("the chain the message names stopped early: past the last pattern a "
                  "cancelled forward chain reached, quote no cell, fraction or width; a "
                  "cancelled backward chain leaves the forward trajectory whole but unchecked "
                  "for path dependence; re-run the series to complete it"),
        scope=("all",),
        evidence=("opt-in: fires only on a cancel the caller asked for, cancel=None by default; "
                  "the token runs.attach_cancel gives a recorded series (sequential.py:1275) or "
                  "the GUI series route carries (gui/session.py:1711) is set only by the "
                  "person's stop, and no default path sets one (searched 2026-10-24). It "
                  "reports the requested act, n of N patterns, and moves no value "
                  "(sequential.py:2153-2167, WP-1016)")),
    Row("SEQUENTIAL_MOMENT_HOLD", "code", tier=1, ambiguity=1,
        response="warning",
        responds=("quote the patterns the message counts as held, not as measured moments, "
                  "and read each floored successor's modulus as reseeded, not warm-started"),
        evidence=("arithmetic on the per-pattern MOMENT_UNSUPPORTED verdicts: fires exactly "
                  "when one or more patterns of a site came back unsupported, and never on "
                  "patterns that gave no verdict alone (sequential._moment_diagnostics). It "
                  "names what SeriesEntry.floored records; the floor itself is that row's "
                  "act, tier 3, approved 2026-11-03, so it is not audited twice here. The "
                  "cut is MOMENT_SUPPORT_SIGMA's, and this tier reopens with WP-2004's "
                  "ruling on it. Ruled by the magnetic-path owner under #1075 (#1411 item 1, "
                  "2026-11-12; tests/test_magnetic_series.py)")),
    Row("SEQUENTIAL_MOMENT_ONSET", "code", tier=1, ambiguity=3,
        response="info",
        responds=("read the bracket as where the per-pattern moment verdicts switch, its ± "
                  "half the pattern spacing and no fitted esd; quote it as where the moment "
                  "loses support, never as the ordering temperature (for a continuous "
                  "transition its supported end bounds it), and only when no "
                  "SEQUENTIAL_MOMENT_ONSET_UNRESOLVED row names the same site"),
        evidence=("arithmetic on the per-pattern verdicts, never on the |m| column "
                  "(schemas.sequential.locate_onset: the midpoint and half-gap of the two "
                  "patterns where the verdict switches; sequential._moment_diagnostics). It "
                  "reports a statistic and decides nothing, so it raises at info at its one "
                  "site; the verdicts' own threshold is MOMENT_SUPPORT_SIGMA's row (WP-2004). "
                  "Split from SEQUENTIAL_MOMENT_ONSET_UNRESOLVED (WP-2003 batch C8), since the "
                  "one code used to raise at a level computed between the two "
                  "(tests/test_magnetic_series.py, the ramp and the hand-built verdict "
                  "columns)")),
    Row("SEQUENTIAL_MOMENT_ONSET_UNRESOLVED", "code", tier=1, ambiguity=1,
        response="warning",
        responds=("quote no onset temperature and no ordered moment at the bracket for the "
                  "site `where` names; the message says which of the three reasons holds, "
                  "and the switches' envelope it gives for interleaved verdicts is the range "
                  "one onset would lie in, not an onset"),
        evidence=("arithmetic on the verdicts the bracket is read from, with no threshold of "
                  "its own: (1) a supported side of the bracket whose fit did not converge "
                  "(MagneticOnset.bracket_verdicts_final, a solver status), (2) verdicts that "
                  "switch more than once, so there is no single bracket (the message gives "
                  "the switches' envelope), and under direction='both' (3) two chains whose "
                  "brackets do not overlap, order opposite sides or exist on one side only "
                  "(sequential._moment_diagnostics, _with_onset_agreement, _fold_onset). "
                  "Unanimity: no competent refiner quotes a transition two readings of the "
                  "same data place differently, or one whose ordered side had not finished "
                  "refining; none found. A chain that gave no verdict is "
                  "SEQUENTIAL_MOMENT_ONSET_UNCHECKED's. Ruled tier 1 by the magnetic-path "
                  "owner under #1075 (#1411 item 8, 2026-11-12); reason 2 exists only "
                  "through MOMENT_SUPPORT_SIGMA's cut, so its level reopens with WP-2004's "
                  "ruling on it (#1411 item 9; tests/test_magnetic_series.py)")),
    Row("SEQUENTIAL_MOMENT_ONSET_UNCHECKED", "code", tier="caller", ambiguity=1,
        response="info",
        responds=("read the other chain's onset reading on the site `where` names as "
                  "unchecked by the forward-backward comparison; its own rows stand"),
        evidence=("opt-in: fires only under direction='both', off by default, which no "
                  "default path sets (searched 2026-12-14: the GUI series panel "
                  "defaults to 'forward', gui/series.py:74). It reports that one chain gave no verdict on any "
                  "pattern, so the requested comparison of the onset could not run, and "
                  "moves no value and no other row's level: the forward bracket keeps its "
                  "message and its advice, bar advice to run the comparison, which points "
                  "here (sequential._with_onset_agreement). The "
                  "shape SEQUENTIAL_PATH_CHECK_INCOMPLETE was given (C5). Ruled by the "
                  "magnetic-path owner under #1075 (#1411 item 8, 2026-11-12; "
                  "tests/test_magnetic_series.py)")),
    Row("SEQUENTIAL_PATH_CHECK_INCOMPLETE", "code", tier="caller", ambiguity=1,
        response="info",
        responds=("treat the patterns or paths `where` names as unchecked by the "
                  "forward-backward comparison; every other row of "
                  "SeriesResult.direction_gaps stands"),
        evidence=("opt-in: fires only under direction='both', off by default, which no default "
                  "path sets (the GUI series panel defaults to 'forward', gui/series.py:80; "
                  "searched 2026-10-24). It reports that the requested comparison ran on less "
                  "than the series: the patterns one chain has no entry for, or the paths some "
                  "chain measured that no pattern could judge (sequential.py "
                  "_path_check_coverage), and moves no value. Its 'did not run' half is "
                  "SEQUENTIAL_PATH_CHECK_NOT_RUN since the split (2003-batch/batch.md, C5 q2, "
                  "ruled by the maintainer 2026-11-03)")),
    Row("SEQUENTIAL_PATH_CHECK_NOT_RUN", "code", tier="caller", ambiguity=1,
        response="warning",
        responds=("the forward-backward comparison the caller asked for did not run, so "
                  "SeriesResult.direction_gaps is None: quote no trajectory's cell, fraction "
                  "or width as independent of the refinement order"),
        scope=("all",),
        evidence=("opt-in: fires only under direction='both', off by default, which no default "
                  "path sets (searched 2026-10-24). It reports that the requested comparison "
                  "did not run, naming the chain that stopped and the pattern: a forward chain "
                  "cancelled, a backward chain cancelled or raised (sequential.py "
                  "_path_check_not_run), and moves no value. Split from "
                  "SEQUENTIAL_PATH_CHECK_INCOMPLETE, whose sites raised at warning and info, two "
                  "consequences in one code (2003-batch/batch.md, C5 q2, ruled by the "
                  "maintainer 2026-11-03)")),
    Row("SEQUENTIAL_RESEED", "code", tier=3, ambiguity=1,
        evidence=("warning at its one site (sequential.py _reseed_diagnostics, where = the "
                  "label); fires when the kept rung is cold on a warm-startable pattern, its "
                  "trigger _reseed_needed (a rejected best attempt: diverged, or an "
                  "error-level diagnostic since C2 q5, settled by Claude 2026-10-26; or the caller's own "
                  "reseed_factor) or a raised warm rung; on main under the removed 1.25 fence "
                  "it fired on planted 35 and tut05-broken 1, none on the other six families "
                  "(2003-batch/batch.md, C1); on this tree it fires on the path guide's 800 K "
                  "pattern (warm Rwp 0.917, cold 0.040), the magnetic blank frame beside the "
                  "onset and tut05-broken scan12 (WP-2003 fifth-session handover)"),
        grounds=("Says out loud that the chain restarted, the package's own act, as "
                 "CELL_RUNAWAY does (B8); the ladder's trigger is tiered with C2's ladder. "
                 "Settled by Claude 2026-10-26; ruled by the maintainer 2026-11-03 "
                 "(2003-batch/batch.md, C1)."),
        approved="2026-11-03", response="warning",
        responds=("read the named pattern's step from its neighbour as a cold fit's, not the "
                  "chain's, before quoting a trajectory's cell or fraction across it")),
    Row("SEQUENTIAL_UNRECOVERED", "code", tier=3, ambiguity=1,
        evidence=("warning at one site (sequential.py _unrecovered_diagnostics, where = the "
                  "label); fires when the kept attempt is still rejected after the rungs the "
                  "chain tried (schemas/sequential.py _rejected: diverged, or an error-level "
                  "diagnostic, since C2 q5, settled by Claude 2026-10-26), so it reports the quarantine, "
                  "names the error codes and the successor's start (seeded_from). Before q5 it "
                  "never fired on the eight measured families; under it, on the status arm, "
                  "tut05-broken scan12 (MODEL_FAR_FROM_DATA, Rwp 0.969 on every rung) and "
                  "none of CPD, CPD closing off or planted (2003-batch/batch.md, C2)"),
        grounds=("Says out loud the quarantine, the package's own protective act (as "
                 "CELL_RUNAWAY, B8). Settled by Claude 2026-10-26; approved by the maintainer 2026-11-03 "
                 "(WP-2003, docs/wp/2003-batch/batch.md, C2)."),
        approved="2026-11-03", response="warning",
        responds=("quote no cell, fraction or width from the named pattern: its kept fit "
                  "diverged or carries an error-level code after every rung, seeded no "
                  "successor and joins no median")),
    Row("SERIES_PATTERN_FAILED", "code", tier=1, ambiguity=1,
        response="warning",
        responds=("the named pattern has no fitted values in the chain the message names: in "
                  "the forward chain read its place in every trajectory (a cell, a fraction, "
                  "a width) as a gap rather than a measurement, in the backward chain its "
                  "forward entry stands unchecked for path dependence; fit it alone to read "
                  "the exception"),
        evidence=("arithmetic: fires exactly when every rung the chain tried on a pattern raised, "
                  "one per SeriesFailure (sequential.py:2244-2278); the policy that carries on "
                  "past it is SequentialRefinement.fit:on_error's own row, tier 3")),
    Row("SITE_SNAPPED_TO_SPECIAL_POSITION", "code", tier=2, ambiguity=1,
        evidence=('read both raise sites. symmetry.py:1288-1340 (snap_diagnostics): a site '
                  'within SITE_TOL (1e-4, fractional, per operation displacement) of a special '
                  'position is expanded there, so its multiplicity is the special one; the '
                  'stored coordinate is not rewritten. cif.py:1395-1465: a site whose file '
                  'states a smaller multiplicity is moved onto the position within '
                  "CIF_STATED_MULTIPLICITY_SNAP_TOL (1e-3); a move inside the file's printed "
                  'rounding is not reported (CIF_PRINTED_ROUNDING). '
                  '(tests/test_symmetry_orbits.py, '
                  'tests/test_cif_stated_columns.py::test_a_stated_multiplicity_puts_a_rounded_site_on_its_position, '
                  '::test_a_snap_past_the_files_printed_rounding_is_still_reported). Practice: '
                  'GSAS-II 5.8.4 counts an image within 2e-4 per coordinate as the site itself '
                  '(GenAtom, GSASIIspc.py:2236-2240) and takes the multiplicity from that count '
                  '(SytSym, GSASIIspc.py:3402-3460), weighting the structure factor by it, so a '
                  'near-special site is scattered as special by default with no record. '
                  'FullProf, TOPAS not checked.'),
        grounds=('Counting a site within a small tolerance of a special position as special is '
                 "GSAS-II's default; the two tolerances are tiered on their own rows."),
        response='warning',
        responds=("check the site's multiplicity against the source before quoting a weight "
                  "fraction, a density or a site's occupancy from this fit")),
    Row("SITE_DOFS_RENUMBERED", "code", tier=1, ambiguity=1,
        response="warning",
        responds=("check the fit's held and tied coordinates against the names the message gives "
                  "before reading a refined coordinate or its esd"),
        evidence=("arithmetic: fires exactly when a site's coordinate DOF directions differ "
                  "between two structures, in either direction (a coordinate a fit or "
                  "set_values left within reach of a special position, with no merge, or an "
                  "edit or a checkout moved off one) and a hold, user tie or free path sat on one of them; it names what followed its direction (a hold onto "
                  "the coupled direction where the position couples coordinates, round 6's "
                  "follow-up) and what was dropped because the position fixes it, or couples "
                  "it under a tie. The direction of a "
                  "DOF is the nullspace of the site group, so the map is derived, never "
                  "chosen (#1014, rounds 5-6)")),
    Row("SITE_MULTIPLICITY_KEPT", "code", tier=1, ambiguity=3,
        response="warning",
        responds=("decide whether the site is one atom on the special position or a split "
                  "pair before quoting a weight fraction, a density or the site's occupancy "
                  "from a later compile or the next fit"),
        evidence=("arithmetic: reports the freeze beside it, which keeps the orbit split a "
                  "call started with for every stage and its closing compile, as GSAS-II "
                  "keeps a site's multiplicity (GSASIIstrIO.py:1762, Amul read once from the "
                  "atom record; GSASIIstrMath.py:1279, Mult*frac/nOps) (WP-2052, #1088). "
                  "Which reading the site is (one atom on the position, or a split pair) is "
                  "a fact outside the data, as for SITE_TWINS_KEPT. It has no threshold: it fires "
                  "exactly when a returned site's fresh split has fewer images than the "
                  "result counted, and gives the atoms per cell both ways. A site that "
                  "gains images (a rigid body moving one off a special position) takes "
                  "them at the next compile, as before WP-2052")),
    Row("SITE_TWINS_KEPT", "code", tier=1, ambiguity=3,
        response="warning",
        responds=("decide which reading of the site the file meant before quoting a weight "
                  "fraction, a density or the site's occupancy from this fit"),
        evidence=("arithmetic: fires exactly when a boundary, reader or model side, finds a "
                  "site within TWIN_COORD_TOL of its special position and the occupancy at "
                  "that position, summed over the atoms sharing it and each x (images before "
                  "/ after), is <= 1, so the numbers read both as one atom off its position "
                  "and as a split pair (#1088). It acts on nothing: it reports two readings "
                  "with their occupancies and stops, because which one the file meant is a "
                  "fact outside it (DESIGN.md Rules, 1, third kind; maintainer's review of "
                  "#1014, round 4). One gate at every boundary, readers included "
                  "(maintainer's ruling, round 5): GSAS-II drops an image only within 2e-4 "
                  "fractional, FullProf and BGMN not at all")),
    Row("SITE_TWINS_MERGED", "code", tier=1, ambiguity=1,
        response="warning",
        responds=("check the merged site's multiplicity and occupancy against the source before "
                  "quoting a weight fraction, a density or the site's occupancy from this fit"),
        evidence=("arithmetic: fires when a site within TWIN_COORD_TOL of its special "
                  "position was moved onto it, and under the one gate at every boundary "
                  "(reader or model side) only where the occupancy at the position, summed "
                  "over the atoms sharing it, x (images before / after), exceeds 1: the "
                  "unmerged model then puts more than one atom at one place. It reports the "
                  "atoms per cell before and after (multiplicity x occupancy), and what "
                  "became of a hold or tie on a renumbered coordinate DOF (maintainer's "
                  "review of #1014, round 5; the GSAS-II citation of round 4 no longer "
                  "supports the row)")),
    Row("SIZE_NORMALISED_ACROSS_WAVELENGTHS", "code", tier=1, ambiguity=1,
        response="info",
        responds=("nothing to correct: read the shared size column as pattern 0's "
                  "coefficient and convert it at each pattern's own wavelength, as the "
                  "message states"),
        evidence=("physics: a size coefficient is (180/pi)K lambda/L and the Gaussian one its "
                  "square (Scherrer; params/multi.py SIZE_LAMBDA_POWER and its docstring), so "
                  "one specimen's size is one column scaled by (lambda_h/lambda_0)^p; states "
                  "that conversion and is silent while no scaled term is off zero "
                  "(joint.py:2249-2300; WP-1131, WP-1343)")),
    Row("SIZE_UNUSUALLY_SMALL", "code"),
    Row("SOLVE_B_TIED_PER_PARENT_SITE", "code", tier="caller", ambiguity=2,
        evidence="opt-in: solve_magnetic(tie_to_parent=True), default False"),
    Row("SPACE_GROUP_SETTING_ASSUMED", "code"),
    Row("SPECIES_FALLBACK_NEUTRAL", "code"),
    Row("SPECIMEN_ABSORPTION_TOF", "code", tier=1, ambiguity=1,
        evidence=("a record of a correction the caller switched on: fires exactly when a "
                  "bank's model computed a muR range, i.e. a capillary radius was declared "
                  "(report/tof.py _tof_absorption_diagnostics), and quotes muR at both ends "
                  "of the fitted window; the correction is Rouse et al. (1970)'s cylinder "
                  "at each reflection's own wavelength with mu on Sears (1992)'s 1/v law, "
                  "physics with no threshold of its own; it gates nothing, the past-domain "
                  "warning being ABSORPTION_MU_R_OUT_OF_RANGE's.  Computed, not refined, in "
                  "this build: the GSAS manual instead refines a flight-time histogram's "
                  "absorption factor, which compensates a vanadium incident spectrum taken "
                  "without an absorption correction (Larson & Von Dreele 2004, incident "
                  "intensity)"),
        response="info",
        responds=("note that absorption was in the model at the quoted muR range before "
                  "reading a displacement parameter, and check the capillary radius and "
                  "packing fraction against the specimen")),
    Row("STAGE_FREED_NOTHING", "code", tier=1, ambiguity=3,
        response="info",
        responds=("nothing, where the stage was meant for the other patterns; otherwise add "
                  "a glob that reaches the named pattern and refit"),
        evidence=("arithmetic: names the patterns a stage's globs matched no row of while "
                  "matching another's, read off StageResult.unreached_patterns, which already "
                  "drops a scoped glob, a declined row and a glob matching nowhere "
                  "(joint.py:2539-2584); raised only in the joint fit; states and gates nothing, "
                  "since one pattern can be the intent (issue #265, WP-1414)")),
    Row("STAGE_FREES_MAGNETIC_WIDTH_WITH_MOMENT", "code"),
    Row("STAGE_MAX_ITER", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: fires exactly when a stage's solver stopped at its iteration "
                  "cap before its convergence test passed; the cap is the stage's max_iter, "
                  "tiered on its own default row")),
    Row("STAGE_NOT_FINITE", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: a NaN or an infinity in the residual at a solve's start, or "
                  "in the Jacobian at a point the driver accepted, leaves neither driver a "
                  "step (scipy's TRF raised ValueError from its SVD, and the LM driver's "
                  "normal equations go NaN); fires exactly when run_least_squares or "
                  "run_multi_least_squares returns LSQOutcome.non_finite; the stage ends "
                  "at its start, the rule a cancelled stage and a collapsed phase already "
                  "follow; reproduced on the 1e-14-nudged P 1 Le Bail fit under TRF "
                  "(k = -1: Jacobian column cell.alpha; k = 1: the residual at the second "
                  "solve's start), WP-2048"),
        response="warning",
        responds=("read the stage it names as not run, since its values are its start, and "
                  "hold some of its free parameters or start it nearer its answer before "
                  "quoting what the stage was meant to refine")),
    Row("STAGE_PATH_NOT_FREE", "code", tier=1, ambiguity=1,
        response="warning",
        responds=("read the parameters it names as not refined by that stage, and free "
                  "the path the suggestion names, or none where the site symmetry "
                  "fixes every coordinate, before quoting them"),
        evidence=("arithmetic: fires when a phase literal names a locked or "
                  "symmetry-tied row whose sources the same stage does not free "
                  "(refine._fixed_literal_diagnostics, WP-1414), or a glob whose fixed "
                  "leading segments name one existing site (phases.<i>.atoms.<j>.) "
                  "or one existing phase's cell (phases.<i>.cell., #1108) "
                  "matches no row the stage can free (refine._site_glob_diagnostics, "
                  "issue #896, WP-1951; the joint fit asks both per pattern, "
                  "joint._joint_site_globs since WP-2028, leaving out a pattern "
                  "STAGE_FREED_NOTHING names); no threshold, and no shipped preset "
                  "names a phase literal or a concrete site; the package builds one "
                  "only from a caller's own model or flags (report/body_misfit's "
                  "released arm, an internal trial whose findings are not surfaced; "
                  "io/recipe's flagged coordinates); a user tie, a hold, an adp.* "
                  "glob answered by the same request's biso, and a cell glob "
                  "answered by the same request's freed parent_cell.cell rows are "
                  "excluded")),
    Row("STAGE_PATH_UNKNOWN", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: a stage named a path the model's ParameterTable does not "
                  "hold, so the stage did not refine it; fires exactly then, at three sites "
                  "(a retired spelling, an undeclared opt-in, anything else)")),
    Row("STAGE_SLOW_DESCENT", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: names the stages whose StageResult.termination is "
                  "'slow_descent', the LM driver's stop under SLOW_DESCENT_ESD (WP-1334); "
                  "the stop and its 'converged' status are that row's and "
                  "StageResult.termination's, ruled 2026-11-03; this code states the stop "
                  "beside the status and gates nothing; its 300 and 'one esd' are read off "
                  "_SLOW_DESCENT_HORIZON and SLOW_DESCENT_ESD"),
        response="info",
        responds=("nothing: quote the stage as converged, and read a correlation or "
                  "bound finding on the same parameters for the direction it was slow along"),
        scope=("all",)),
    Row("STAGE_WINDOWS_STALE", "code", tier=3, ambiguity=3,
        evidence=("warning; fires when StageResult.window_loss, the Bragg intensity a "
                  "stage's frozen windows drop at its answer against windows sized there, "
                  "passes 1x the stage's own window_area_tol, which moves with "
                  "WINDOW_AREA_TOL; 0.5x fired on two normal profile stages; the four "
                  "acceptance protocols' stage answers reach 1.61 % against 2 % (1.24x "
                  "margin) and 2e-5 against the closing 1e-3, and the QPA round-robin "
                  "chain's runaway before WP-2045 reads 73 % (WP-2047 probes 3, 5 and 6, "
                  "one family); reported only for the last stage and the one before a "
                  "closing stage, since the calibrate guide's sample_profile stage ends "
                  "at 12 % and the stages after it repair it (one synthetic fit; this "
                  "stage selection is the session's judgement, not yet ruled); since "
                  "WP-2317 R7 a stage past its fraction re-solves once on fresh windows, "
                  "so this reads the second solve: the runaway re-solves at axial_sl 558 "
                  "to a loss under 2 % and is silent here, recorded as "
                  "StageResult.window_refit_loss 73 %; a fit still fires it where the "
                  "re-solve is declined (a declared window_slack_deg 0 on a synthetic "
                  "stage moving cell, zero and width: 45 %, "
                  "test_window_loss.test_a_fit_whose_last_stage_outgrew_its_windows_reports_them)"),
        grounds=("No surveyed program reports this: GSAS-II, MAUD, RIETAN-FP and "
                 "EasyDiffraction resize every evaluation, TOPAS rebuilds its buffer past "
                 "a width tolerance, FullProf never does, BGMN documents no rule. The "
                 "stage ran on windows it sized itself, so the gap is said out loud; "
                 "the report and its threshold ruled 2026-10-25 (WP-2047, option 1)."),
        approved="2026-10-25", response="warning",
        responds=("treat the result, and every parameter the named stage freed, as "
                  "unconfirmed: refit from starting values nearer the data rather than "
                  "polishing, and compare Rwp and the axial terms"),
        scope=("all",)),
    Row("STEPHENS_ESD_FACE_DEPENDENT", "code", tier=1, ambiguity=3,
        response="info",
        responds=("the ratio in value says how much of the named S esd the floor sets; the "
                  "number stays and quoting it is the reader's call"),
        evidence=("arithmetic: one Jacobian at the answer with "
                  "least_squares._STRAIN_TANGENT_FLOOR lowered by _FACE_TEST_FLOOR_FACTOR; "
                  "fires where a Stephens column's esd moves past _FACE_TEST_MOVE (tier 3) "
                  "and the floor sets no more than _FACE_ABSENT_SHARE of its variance; the "
                  "number stays below half, as the maintainer ruled 2026-12-05 (WP-2317 "
                  "R11, option (c)). Brucite + Stephens (CPD round-robin), the 2026-12-02 "
                  "probe: one of four S esds moved 6 %; the shipped code after the main "
                  "merge of 2026-12-05 reads it x0.951; contributor 1 (the user's 41 deg fit) "
                  "two of six by 7 % and 11 %; acridine IX and four test_stephens fits none. "
                  "Development data, measured by a scratch patch of origin/main at "
                  "f315b1311. Kind 3: it states the ratio and stops. Not run in a joint "
                  "fit (joint.DIAGNOSTIC_SCOPES) or off the numpy backend")),
    Row("STEPHENS_ESD_UNAVAILABLE", "code", tier=1, ambiguity=1,
        response="warning",
        responds=("quote the named anisotropic strain coefficients without an esd; their "
                  "RefinedParameter.stderr is None"),
        evidence=("arithmetic: on the cone's face the square root in the width has no slope, "
                  "so the esd there is the tangent floor's (least_squares._strain_tangent); "
                  "one Jacobian at the answer with the floor lowered by "
                  "_FACE_TEST_FLOOR_FACTOR shows it; where the floor sets more than "
                  "_FACE_ABSENT_SHARE of the esd's variance the solve leaves that esd absent "
                  "(least_squares.floor_sets_esd), as an estimate on a boundary has no "
                  "ordinary standard error (Self & Liang 1987, abstract). Absent rather than "
                  "marked was ruled by the maintainer 2026-12-02, and the line at half the "
                  "variance 2026-12-05 (WP-2317 R11, option (c)): a value choice he made, "
                  "since keeping a number the floor sets 50-99 % of with a mark was the "
                  "brief's option (a). The probe of 2026-12-02 "
                  "found it on brucite + Stephens (two of four S esds, x0.32 and x0.63; the "
                  "shipped code after the main merge of 2026-12-05 reads x0.320 and x0.628) "
                  "and on contributor 6 (one of twelve); a synthetic brucite with its 00l strain "
                  "at zero lands on the face and shows it (tests/test_stephens.py). "
                  "Development data. Not run in a joint fit (joint.DIAGNOSTIC_SCOPES says so) "
                  "or off the numpy backend, whose Jacobian has no floor; both keep the old "
                  "unmarked esd")),
    Row("STEPHENS_STRAIN_NOT_POSITIVE", "code", tier=1, ambiguity=1,
        evidence=("physics: sigma^2(M) is a variance and cannot be negative (Stephens 1999); "
                  "fires exactly where the refined coefficients give one below zero past "
                  "staged.STEPHENS_CONE_TOL (tier 1)")),
    Row("STRAIN_UNUSUALLY_LARGE", "code"),
    Row("TEXTURE_NOT_POSITIVE", "code", tier=1, ambiguity=1,
        evidence=("physics: a pole density cannot be negative; fires exactly where the "
                  "truncated series goes below zero on the sphere past "
                  "TEXTURE_POSITIVITY_TOL (tier 1)")),
    Row("TOF_CHANNEL_WIDTH_APPLIED", "code", tier=1, ambiguity=1,
        evidence=("a record of a declared state: fires exactly when the histogram's "
                  "intensity_basis is 'counts' (declared by the caller, or by a reader from "
                  "a declaration in the file), and quotes the channel width W(T), measured "
                  "from the pattern's own abscissa, at both ends of the window; the factor "
                  "is GSAS's I_o = I'_o/(W I_i) (LAUR 86-748, Technical Manual p. 127), "
                  "arithmetic on the declared basis; it gates nothing"),
        response="info",
        responds=("nothing, where the bank's channels hold counts; if the export had already "
                  "divided by the bin width, declare intensity_basis='density' and refit")),
    Row("TOPAS_BLOCK_SKIPPED", "code", tier=1, ambiguity=1,
        evidence=('read the site at topas.py:3814 and :3262: a str block that states no '
                  'phase_name or no space_group is skipped as a phase, recorded on '
                  'model.skipped_blocks with what it lacked and carried, and reported; '
                  'to_structure then refuses to build while other phases would (weight fractions '
                  'would not sum), so nothing is dropped in silence'),
        grounds='The block cannot be named a phase; the report and the later refusal are exact.'),
    Row("TOPAS_CELL_COUPLING_DROPPED", "code", tier=1, ambiguity=1,
        evidence=('read the site at topas.py:3717: fires when a cell tie (b = Get(a)) is copied '
                  'as a value and the space group does not tie the edges; silent where '
                  '_symmetry_reproduces says it does (tests/test_projects_topas.py:3696-3733); '
                  'the model has no tie field, so the loss is forced and the restoring call is '
                  'named'),
        grounds='The model cannot hold the tie, and the report is raised only where it is lost.'),
    Row("TOPAS_FEATURES_NOT_IMPORTED", "code", tier=1, ambiguity=1,
        evidence=('read the two sites at topas.py:3732 (constructs coverage.py declares '
                  'REPORTED) and :3743 (calls the file makes without a definition and the table '
                  "has no row for); the stance table is completeness-tested against the format's "
                  'phase scope (coverage.PHASE_SCOPE, tests/test_projects_topas.py)'),
        grounds='A per-construct declaration, each stated in coverage.py with its own reason.'),
    Row("TOPAS_FEATURE_REFUSED", "code", tier=1, ambiguity=1,
        evidence=('read the two sites at topas.py:3752 (constructs coverage.py declares REFUSED, '
                  'each with a stated reason: a rigid body generates coordinates, occ_merge '
                  'couples occupancies, a stacking-fault phase does not diffract from its cell) '
                  'and :3761 (a time-of-flight dataset, issue #193: the build models '
                  'constant-wavelength only); to_structure refuses to build without them, so the '
                  "diagnostic is the reader's early notice"),
        grounds=('Building without the construct would misrepresent the file, which is an '
                 'exactness reason and not a threshold.')),
    Row("TOPAS_FIELD_NOT_WRITTEN", "code", tier=1, ambiguity=1,
        evidence=('read the site at topas.py:5329: fires when a written phase carries a texture, '
                  'extinction or magnetic-only width the writer does not state (extinction and '
                  'widths are written when the refined writer has instrument=); the file then '
                  'states none of them and TOPAS computes each phase without them; names the '
                  'phases and terms'),
        grounds=('The writer has no TOPAS statement for them, so the omission is forced and '
                 'listed.')),
    Row("TOPAS_FIRST_RUN_READ", "code", tier=1, ambiguity=1,
        evidence=('read the site at topas.py:3693: fires when a #if or #elseif tests Run_Number '
                  'and the file states num_runs other than 1 (or one the reader cannot '
                  "evaluate); the branches are read as Run_Number 0 reads them, TOPAS's own "
                  'first run (tests/test_projects_topas.py:1910-1914)'),
        grounds=('Run_Number starts at 0 in TOPAS, and a file with no num_runs has only that '
                 'run.')),
    Row("TOPAS_MAGNETIC_GROUP_READ", "code", tier=1, ambiguity=1,
        evidence=("read the site at topas.py:4102: fires when the magnetic group is the file's "
                  'own mag_space_group number resolved to BNS/OG operators in the standard '
                  'setting, or the nuclear group was derived from it (operators with time '
                  'reversal dropped); the coordinates are taken in the standard setting as TOPAS '
                  "takes them, and a number whose operations are not a symmetry of the file's "
                  'nuclear group, cell and sites is refused (check_group_is_structure_symmetry, '
                  'issue #597)'),
        grounds=('The file states the group; resolving its number is a lookup, with a refusal on '
                 'mismatch.'),
        response='info',
        responds=('note the magnetic group and its setting, and pass magnetic_symmetry= if the '
                  'file uses another')),
    Row("TOPAS_MAGNETIC_PART_MERGED", "code", tier=1, ambiguity=1,
        evidence=('read the site at topas.py:4607 and topas_ties.split_magnetic_parts '
                  "(:153-200): a str named '<name> magnetic part' whose every site is mag_only "
                  "and carries a moment is merged into <name>, but only after the part's scale, "
                  "cell, space group and each matched site's position, element and occupancy "
                  "equal the nuclear str's, and every part site has a nuclear counterpart; "
                  'equal-or-refuse (_check_part_equals_nuclear). TOPAS has one peak shape per '
                  'str, so a magnetic-only width needs the second str'),
        grounds='The merge happens only where the two blocks are equal by checked arithmetic.',
        response='info',
        responds="nothing, the merged phase carries the part's moments and group"),
    Row("TOPAS_MOMENT_CONVENTION", "code", tier=1, ambiguity=1,
        evidence=('read the site at topas.py:4113 and TopasSite.moment (topas.py:324-362): mlx '
                  'mly mlz are fractional-basis components (m = mlx a + mly b + mlz c), stored '
                  'as crystal-axis mu_B (mlx |a|, mly |b|, mlz |c|). Measured against TOPAS-64 '
                  "v6's own magnetic intensities: 54 equal-d pairs match to four digits where "
                  'the crystal-axis and Cartesian readings miss by 1.58 and 1.80 '
                  '(tests/test_magcif.py::test_topas_own_intensities_rerun_the_equal_d_pair_check, '
                  '::test_a_topas_moment_in_the_tutorials_syntax_is_fractional)'),
        grounds=("A convention measured against the program's own output, with a control that "
                 'separates the readings.'),
        response='info',
        responds=("check the stored moment components against the file's MM_CrystalAxis_Display "
                  'values if they are printed')),
    Row("TOPAS_MOMENT_G_HELD", "code", tier=1, ambiguity=1,
        evidence=("read the site at topas.py:4132: fires when a site's mg (Lande g) carries a "
                  "refine flag; Moment.g is a plain float, so g is held at the file's value and "
                  "the model has one free parameter fewer than the file's refinement "
                  '(tests/test_magcif.py::test_a_refined_lande_g_is_reported_held)'),
        grounds='The model has no g parameter, so the hold is forced and named.'),
    Row("TOPAS_ORIGIN_TRANSLATED", "code", tier=1, ambiguity=1,
        evidence=('read the site at topas.py:3772 and :3289: the space-group symbol read by '
                  "normalize_space_group differs from the raw one (TOPAS's trailing Z/S/R/H "
                  "setting letter respelled as gemmi's :1/:2/:H/:R); a spelling of the setting "
                  'the file states. A symbol written bare states no setting and is reported '
                  'separately as SPACE_GROUP_SETTING_ASSUMED'),
        grounds=("TOPAS's own setting letters name the setting; translating them is not a "
                 'choice.'),
        response='info',
        responds='note the setting the file named, which is the one built'),
    Row("TOPAS_PHASE_RESTATED_IN_P1", "code", tier='caller', ambiguity=1,
        evidence=('caller: read the site at topas_input.py:927; fires only under '
                  "p1_expand='auto' (or True), default False in the writer (topas_input.py:881, "
                  'topas.py:4911), and only for a magnetic phase whose group has no TOPAS '
                  "mag_space_group number; 'auto' declined otherwise raises "
                  '_GroupIdentityRefusal. The P1 copy with every image tied is the same model. '
                  'Grep 2026-11-17 finds no src caller passing p1_expand'),
        grounds=('The caller asked for the restatement by name and the package chose nothing '
                 'inside it.'),
        response='info',
        responds='nothing, the phase is the same model written in P1 with tied copies'),
    Row("TOPAS_PHASE_TERM_READ", "code", tier=3, ambiguity=3,
        evidence=("info; io.projects.topas.to_structure, through _reserved_phase_terms: a "
                  "prm named p<i>_extinction, p<i>_magnetic_lor_size or "
                  "p<i>_magnetic_lor_strain is read as phase i's term, and where names the "
                  "phase path. The names are rietx's own writer's "
                  "(topas_ties.RESERVED_PHASE_TERMS, for terms TOPAS has no keyword for), "
                  "read back by name from any file. A round-trip convention between "
                  "rietx's writer and reader (tests/test_topas_p1_ties.py, "
                  "tests/test_topas_reader_ties.py), not a foreign program's; no corpus "
                  "file uses the names. Fails on a file whose own prm reuses a name for "
                  "something else"),
        grounds=("Rare feature, judged on the judgement ground alone (the record's "
                 "rare-feature clause), one family: files rietx's own TOPAS writer "
                 "wrote. Whether a prm called p1_extinction means phase 1's extinction is "
                 "the file author's intent, so a caller whose file uses the name for "
                 "something else would not read it so; the reader reads it and names "
                 "each term. Ruled by Yue 2026-11-22 (WP-2006 § Rulings 17, 'All as "
                 "recommended')."),
        approved="2026-11-22", response="info",
        responds=("note which phase terms were read from prm names; where a name is the "
                  "file's own and means something else, set the term back on the built "
                  "Structure")),
    Row("TOPAS_SPECIES_NORMALISED", "code", tier=1, ambiguity=1,
        evidence=('read the site at topas.py:3700: a record of a respelling the format fixes: '
                  "the file's species token is one this program spells its own way, and the "
                  'reader writes the IUCr spelling onto the Structure and names both; fires once '
                  'per distinct raw token that changed; TOPAS writes ions as Cr+3 and species '
                  'tokens by its own grammar'),
        grounds="A spelling convention fixed by TOPAS's grammar.",
        response='info',
        responds='note the respelled species and check the ion only if the file named one'),
    Row("TOPAS_SPECIES_WRITTEN_NEUTRAL", "code", tier=1, ambiguity=1,
        evidence=("the writer's report from scattering.written_neutral_diagnostics (called at "
                  "topas.py:5170 and :5345, level 'warning' in the helper): as "
                  'FULLPROF_SPECIES_WRITTEN_NEUTRAL'),
        grounds='As for the FullProf writer.'),
    Row("TOPAS_TOF_FLAG_HELD", "code", tier=1, ambiguity=1,
        evidence=("arithmetic: fires exactly when a time-of-flight bank's coefficient is "
                  "derived from macro arguments or an expression the file refines (@) and "
                  "no one declaration carries its flag, so it is built held "
                  "(io/projects/topas_tof.py TopasTOFBank.held, to_tof_refinement); the "
                  "model has one free parameter fewer per name the file refines (one name "
                  "can feed several coefficients), and io/CLAUDE.md classes a flag the "
                  "model cannot honour as "
                  "dropped at warning, naming what it costs "
                  "(tests/test_projects_topas_tof.py::test_a_refined_macro_argument_the_bank_cannot_carry_is_named, "
                  "::test_the_held_flag_counts_the_files_refined_names_not_the_coefficients)"),
        response="warning",
        responds=("quote no width or calibration from a fit of the built bank as the file's "
                  "refinement: the named coefficients were held; free them and refit first")),
    Row("VARIABLE_NOT_FREED", "code", tier=1, ambiguity=1,
        response="warning",
        responds=("quote no value the named variable sets, nor the variable itself: it "
                  "kept its start; add a stage that frees it and refit, or read it as a "
                  "constant the caller chose"),
        evidence=("arithmetic: fires exactly when a vars. row that other parameters "
                  "follow (single fit: ParameterTable.entry_reach) or that a parametric "
                  "equation declares as a coefficient (joint fit) is in no stage's "
                  "StageResult.freed or held; no threshold; gates nothing (WP-2101, "
                  "ruled 2026-11-19)")),
    Row("WARM_REFIT_REJECTED", "code", tier=3, ambiguity=1,
        response="info",
        responds=("nothing: the result is the staged plan's answer, and the message names "
                  "why the one-stage re-fit was discarded"),
        evidence=("info at one site (refine.py _warm_refit_rejected, appended by "
                  "Refinement._fit_refit); fires exactly when a re-fit's one-stage fit was "
                  "rejected by schemas/sequential.py _rejected (diverged, or an error-level "
                  "diagnostic) and the staged plan ran in its place, so it reports the "
                  "package's own act and gates nothing. On the eight comparison standards "
                  "it fires on none from a converged start (WP-2224 § Measured); its one firing is injected, tests/test_refit_single.py::test_a_rejected_one_stage_fit_falls_back_to_the_plan patching _rejected"),
        grounds=("Says out loud that the package ran a second fit, as SEQUENTIAL_RESEED "
                 "does for the series' ladder; the trigger is the series' own _rejected "
                 "(ruled by the maintainer 2026-11-03) and the fallback is the 2026-11-19 "
                 "ruling (WP-2224 § Context, design 3)."),
        approved="2026-11-19", scope=("all",)),
    Row("WAVELENGTH_CALIBRATION", "code", tier=1, ambiguity=1,
        response="info",
        responds="nothing: the message states the ppm shift of the free wavelength",
        evidence=("arithmetic: fires exactly when a wavelength was free, and states its "
                  "shift from the declared value in ppm with no test on its size; gates "
                  "nothing")),
    Row("INSTRUMENT_WIDTH_HELD", "code", tier=1, ambiguity=1,
        response="warning",
        responds=("quote no specimen size or strain width named in where as a measurement "
                  "of the specimen: it is the remainder of the split the plan's stage order "
                  "chose; calibrate the instrument on a standard and refit with a "
                  "sample-only plan"),
        evidence=("arithmetic: fires exactly when the last stage's "
                  "StageResult.width_twins_held is not empty, a record the hold writes "
                  "itself (refine._instrument_width_held_diagnostics); no threshold; "
                  "gates nothing, "
                  "moves no number. Physics behind the reading: the data fix only each "
                  "pair's sum (Gaussian variances add, Lorentzian FWHMs add; Caglioti, "
                  "Paoletti & Ricci 1958), so the held instrument value sets the specimen "
                  "value. Measured (WP-2225 task 1): two Biso starts on cpd-1a put fluorite "
                  "lor_strain 5.11 reported esds apart under the hold; on the eight "
                  "comparison standards it fires on zincite, fluorite, corundum and brucite, "
                  "the four whose plan frees an instrument and a specimen width of one "
                  "shape (tests/data/suite_alarms.json)"),
        grounds=("Ruled by the maintainer 2026-11-20 (WP-2225, option 3): a package-made "
                 "hold is said aloud with what it held, as PHASE_UNCONSTRAINED says the "
                 "absent-phase hold; TOPAS 5 marks a parameter at its limit _LIMIT_MIN_# "
                 "and GSAS-II prints a warning on a variable it freezes at a limit "
                 "(docs/practice.md § When one twin reaches its limit, and a re-run)."),
        approved="2026-11-20"),
    Row("XRDML_ATTENUATOR_APPLIED", "code", tier=1, ambiguity=1,
        evidence=('info; fires when a PANalytical beamAttenuationFactors array is not 1 over '
                  'some finite points; the factor is multiplied into y and sigma is '
                  'sqrt(counts)*factor (xrdml.py:331-345, _scale 285-320). Measured on the one '
                  'real file with a varying factor (FAIRmat m54313 GaAs 004 substrate, factor '
                  '188 at one point): the raw series runs 1341, 14602, 1877, 13749, 1667, a dip '
                  'of 87 % at the attenuated apex, and the product restores a monotone peak '
                  '(352876 at the apex), so the stored counts are the attenuated ones '
                  '(tests/data/README.md 961-980; '
                  'tests/test_readers.py::test_the_beam_attenuator_is_applied_and_sigma_goes_through_it, '
                  "real file); FAIRmat's reader computes the same product independently. One "
                  'real file, one family. GSAS-II 5.8.4 G2pwd_Panalytical.py:90-100 reads the '
                  'counts and never the factor, so it feeds the dipped series to the fit and '
                  "weights 1/y: a dissenter by omission, which the project's notes class as a "
                  'defect'),
        grounds=("The act is fixed by the vendor's own stored numbers, measured on a real file, "
                 'not chosen.'),
        response='info',
        responds=('note that the named points were multiplied by their attenuation factor and '
                  'carry a larger sigma; nothing to do'),
        scope=('all',)),
    Row("XYDATA_INTER_APPLIED", "code", tier=2, ambiguity=1,
        evidence=("info; a record of an act the file's own heading asks for. Two claims, "
                  "each at its own tier. Multiplying x by fac_x and y and sigma by fac_y "
                  "is the format's own definition (Rodriguez-Carvajal, An Introduction to "
                  "the Program FullProf 2000, LLB, July 2001, PDF p. 74, Ins = 10), so the "
                  "numbers the file means are the written ones times the factors: tier 1. "
                  "Taking sigma = sqrt(fac_y*w) for w the intensity as written, when the "
                  "file has no sigma column, is the Poisson sigma of the multiplied "
                  "intensity and rests on one program's measured behaviour, FullProf 8.20 "
                  "run as a black box on synthetic files (#1064): tier 2, the tier of the "
                  "row. Fires exactly when a factor is not 1"),
        response="info",
        responds=("nothing: compare the pattern with the file's own columns only after "
                  "multiplying them by the factors the message names")),
    # action: 24
    Row("rietx.schemas.results.StageResult.termination", "action", tier=3, ambiguity=1,
        evidence=("WP-1334: reports the slow-descent stop (termination 'slow_descent', status "
                  "converged, ruled 2026-11-03, with STAGE_SLOW_DESCENT naming it) beside the "
                  "solver's own tests; the stop is SLOW_DESCENT_ESD's row. Dissent measured "
                  "under the first form, status max_iter: on cpd-1a with an absent zircon at "
                  "intermediate_ftol=None a stage that would have converged was cut, so the "
                  "result read max_iter, the guides stage and next and an indexing Le Bail "
                  "validation fit read max_iter at an unchanged Rwp, and on Cr2WO6 150 K "
                  "solve_magnetic class 3 ran out of continuations and went unranked. "
                  "Re-measured under the converged form: those labels read converged, and "
                  "class 3 converges after one continuation (cut at 102) and is ranked, Rwp "
                  "0.0978985 against 0.0979014 with the rule off, 913 against 2540 "
                  "evaluations, verdict unchanged. Not measured: sequential's rung "
                  "escalation and first-rung budget, which now read a cut rung as converged"),
        grounds=("Every refiner stops a refinement that has stopped paying (GSAS-II's default "
                 "3 cycles and 1e-3 per-cycle dM/M), but rietx's form of the stop is its own; "
                 "tier 3 with SLOW_DESCENT_ESD."),
        approved="2026-11-03"),
    Row("rietx.schemas.results.StageResult.held", "action", tier=3, ambiguity=1,
        evidence=("WP-1301/1523: free, an absent phase's cell walked 14.9 A from truth over 13 "
                  "sub-onset ramp patterns at unchanged Rwp; silent on IUCr CPD cpd-1c; GSAS-II, "
                  "FullProf and TOPAS hold nothing by default, TOPAS's Remove_Phase is opt-in "
                  "(Tech Ref V9 § 20.19); the collapse restore also appends here, and "
                  "StageResult.collapsed says which (B14); WP-1958 (#954, decided "
                  "2026-10-16): with no line in range the scale is held too, its column "
                  "zero at every value (tier 1), and TRF walked bcc Fe's to 164.7 on "
                  "WP-1534's fixture; WP-2049: with every phase unseen, an instrument "
                  "column reaching the pattern only through phase peaks is held too, "
                  "free a blank frame's zero shift read -0.0129 +/- 0.0015 deg (8.7 "
                  "sigma, truth 0.006); WP-2086: that instrument hold at an answer "
                  "also needs d >= Q (HILL_FLACK_Z's row), since a zero scale reads the "
                  "same on a phase whose peaks missed: over 100 noise draws of LaB6 a "
                  "fit 2.25 % off reached its cell 62 times held and 85 free, 1.10.0's "
                  "85, a chain's 2 % step 90 and 99, and 20 "
                  "noise frames stayed bit-identical; its costs: three real FAP fits from "
                  "a start 1.5-3 % off go back to Rwp 0.69 reading converged as on 1.10.0, "
                  "and a blank frame with a hump or rebinned noise (d 0.43-1.04) keeps its "
                  "instrument free, 4 of 14 refining a zero shift on nothing, and no real blank "
                  "frame has been seen to pass; "
                  "the joint runner writes this field from the same "
                  "statistic, read off the joint normal matrix (multi."
                  "_joint_answer_significance, WP-2003 C10): on two copies of #481's "
                  "seed-107 blank frame the screen alone released the shared cell at "
                  "3.25 sigma (marginal 2.61) and reported it 4.1517 +/- 0.0168 A with no "
                  "finding, and aligned it is held from the cell stage on, every stage's "
                  "evaluation count the single fit's; WP-2320: a scale no stage refines "
                  "(a plan freeing none, or a user hold) is read at its one-step least-squares "
                  "value over the same marginal esd, both runners, released and "
                  "collapsed reading the same statistic: at the stored scale a flat "
                  "pattern's corundum read 3.0e7 sigma and refined its cell, and a real "
                  "LaB6 stored 10x low read 1.4-2.5 sigma and was held, against under "
                  "1e-7 and 14-19 sigma read at the data's scale; a tied or locked "
                  "scale, which set_vary declines, keeps the stored reading"),
        grounds=("No competent refiner lets a phase the data cannot see refine its cell, nor "
                 "lets a frame of pure noise refine the instrument terms that reach the "
                 "pattern only through phase peaks (zero shift, displacement, U..Y, the axial "
                 "terms); the hold touches only what the data cannot determine; on by default, "
                 "which no program does (B1, ruled 2026-10-19; the instrument widening, "
                 "WP-2049, ruled 2026-11-01). The lineless branch, which holds the "
                 "scale, is tier-1 arithmetic (a zero column) inside a row tiered on its "
                 "contested part. Under Q the hold declines and the instrument stays free, as "
                 "on 1.10.0, because a misplaced phase reads the same as an unseen one: "
                 "ruled by the maintainer 2026-11-04 (WP-2086). The joint hold reads the single fit's statistic and is "
                 "covered here, ruled by the maintainer 2026-11-03 (2003-batch/batch.md, "
                 "C10 q2 (a))."),
        approved="2026-11-04"),
    Row("rietx.schemas.results.StageResult.lorentz_window_tol", "action", tier=3, ambiguity=1,
        evidence=("the record of the schedule PlanSpec:intermediate_lorentz_window_tol runs "
                  "(that row's evidence), read off the model each stage ran on: 1e-2 for an "
                  "intermediate declared stage by default, 1e-4 "
                  "(forward_tof.TOF_WINDOW_AREA_TOL) for the last declared stage and the "
                  "closing stage, None on a constant-wavelength stage, a Gaussian-branch "
                  "bank and joint.py, which refuses a bank "
                  "(tests/test_tof_staged_window.py::test_a_fit_records_which_stages_were_coarse)"),
        grounds=("Records the action rather than taking one, as StageResult.ftol and "
                 ".window_area_tol do: a coarse stage's numbers are never the reported "
                 "ones, and a reader comparing two fits' stage trajectories, or "
                 "cherry-picking a coarse node, must see which stages were coarse.  Its tier "
                 "is the schedule's (INTERMEDIATE_LORENTZ_WINDOW_TOL). "
                 "Ruling: #1548, the maintainer's tier-3 approvals of 2026-11-17 "
                 "(issuecomment-6963317985)."),
        approved="2026-11-17"),
    Row("rietx.schemas.results.StageResult.scale_b_held", "action", tier=1, ambiguity=1,
        evidence=("numerical floor: under 2*sqrt(PINV_RCOND) the covariance's pinv cut cannot see "
                  "scale and B as two directions (WP-1534 derivation); measured cases read 1e-12 or"
                  " 0.19-0.40")),
    Row("rietx.schemas.results.StageResult.width_twins_held", "action", tier=3, ambiguity=1,
        evidence=("physics: a pattern sees each angular term of the widths as one total "
                  "(CompiledModel._width_block): U with gauss_strain in tan^2, X with lor_size in "
                  "1/cos, Y with lor_strain in tan; gauss_size (1/cos^2 = 1 + tan^2) is flat with "
                  "U and W together and holding U alone removes it, so W, the constant width, is "
                  "never held (holding W too moved three CPD acceptance answers; the generality "
                  "judge, WP-2002 9th session; holding it on the triple W, gauss_size and "
                  "gauss_strain alone moved the cpd-1 chain, WP-2219, so that triple is left "
                  "to COVARIANCE_DIRECTION_DISCARDED and has no esd); "
                  "refine._width_twin_flats holds the instrument "
                  "terms on the null space of those totals read off C, so one seen phase with its "
                  "specimen width held holds nothing; a free Stephens block is Y's twin by rule "
                  "(flat exactly at its isotropic seed); the test reads no bound "
                  "(tests/test_width_twin_hold.py). Unheld and unfloored, CPD corundum walked y to "
                  "-180 and lor_strain to +180.04 with their sum unchanged, then every residual "
                  "went NaN (WP-2002 8th session). Practice (docs/practice.md § Instrument and "
                  "specimen widths refined together): FullProf's resolution file, BGMN's ray "
                  "tracing and RIETAN-FP's advised protocol fix the instrument by design; GSAS-II "
                  "5.8.4 keeps both free and takes an SVD step that does not move along the flat "
                  "direction, printing a singularity warning (GSASIImath.py:280-289, checked by "
                  "the judge); none holds a twin automatically. Real two-phase family, 11-BM LaB6 "
                  "+ cBN: once two exactly flat directions, now LaB6's widths on their floor and "
                  "cBN lor_strain 0.0354(35), every esd finite; LaB6 16.779(194) wt % against "
                  "16.850 before, TOPAS 17.907-17.950. The costs: the specimen width ends on its 0 "
                  "floor in three of four real fits (brucite, corundum, LaB6 + cBN), so the held "
                  "instrument value binds, Rwp 0.186391 -> 0.186423 on brucite and 0.179951 -> "
                  "0.181008 with a Stephens block; a plan fitting X and Y on the specimen first "
                  "keeps that stage's start-dependent split, 15.68 plain esd on cpd-1a fluorite's "
                  "lor_strain between Biso starts (strict xfail in "
                  "tests/test_staged_start_invariance.py). Measured and not adopted: moving the "
                  "hold to a specimen width on its floor recovers the single-phase Rwp exactly "
                  "but on cpd-1a takes Y to -0.18 and zincite's lor_strain to 0.26, still "
                  "start-dependent (WP-2002 9th session). No shipped plan frees a twin pair"),
        grounds=("Stopping the walk has no dissenter; holding the instrument side is what the "
                 "programs that separate the two do by design, and no program does it by default "
                 "for a caller who freed both, so tier 3 (the generality judge, 2026-10-23). "
                 "Approved as option (b) of the width-floor ruling with the cpd-1a cost before the "
                 "maintainer (decision 1(a), 2026-10-23); where the held value was not taken from "
                 "a standard, which side carries the width is the caller's, and the record names "
                 "the pair."),
        approved="2026-10-23"),
    Row("rietx.schemas.results.StageResult.lebail_cycles_run", "action", tier=1, ambiguity=1,
        evidence="arithmetic: the count each partition returned, recorded and acting on nothing"),
    Row("rietx.schemas.results.StageResult.lebail_settled", "action", tier=1, ambiguity=1,
        evidence=("arithmetic: every partition of the stage ended under its cap with a tolerance above 0; "
                  "None where no tolerance was asked, so it cannot read as an answer")),
    Row("rietx.schemas.results.StageResult.released", "action", tier=3, ambiguity=1,
        evidence=("WP-1301/1523: a held phase reading >= 3 sigma at the answer is released and the "
                  "stage re-solved once; one that fell under it is restored to its stage start and "
                  "held; the ramp's worst cell error fell from 11.96 A (start-only hold) to 0; the "
                  "joint runner releases on the same statistic (joint._joint_answer_significance, "
                  "WP-2003 C10)"),
        grounds=("A phase the data now see is one the plan asked to refine, and a cell chased "
                 "into noise is no measurement; kept with the hold (B1, ruled 2026-10-19). The "
                 "joint release is covered here, ruled by the maintainer 2026-11-03 "
                 "(2003-batch/batch.md, C10 q2 (a))."),
        approved="2026-10-19"),
    Row("rietx.schemas.results.StageResult.cell_reset", "action", tier=3, ambiguity=1,
        evidence=("WP-1110's trigger: a visible phase sharing its cell with a 2 % trace copy ran "
                  "4.16 -> 3803 A in one stage; fired in none of WP-1523's 104 fits; until "
                  "WP-2002 the cell was pulled to the 15 % window edge, a value no fit produced, "
                  "with esds from the runaway point"),
        grounds=("A refiner whose cell ran away puts it back and fixes it for the stage, through "
                 "the restore, hold and second solve the collapse already takes (B1); ordinary "
                 "fits do not change (B8, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.schemas.results.StageResult.collapsed", "action", tier=3, ambiguity=1,
        evidence=("WP-1301/1523: a phase visible at stage start that fell under 3 sigma at the "
                  "answer, or a moment direction gone flat, is restored to its stage start, held "
                  "and the stage re-solved once; on the ramp's sub-onset patterns the CaF2 cell "
                  "walked to 1.73-20.34 A unheld and -6.49 A under the start-only hold, and the "
                  "restore leaves it exactly at its stage-start value "
                  "(tests/test_held_phase.py collapsed_fit); until B14 the restore joined "
                  "StageResult.held unmarked; the joint runner restores on the same statistic "
                  "(joint._joint_answer_significance, WP-2003 C10, ruled by the maintainer "
                  "2026-11-03, 2003-batch/batch.md C10 q2 (a))"),
        grounds=("A cell chased into noise is no measurement, so a refiner puts it back where "
                 "the data last constrained it; kept with the hold and the release (B1, ruled "
                 "2026-10-19), the moment direction's with the moment actions (B2, ruled "
                 "2026-10-19), and given its own field by B14's option 3 (ruled 2026-10-20)."),
        approved="2026-10-19"),
    Row("rietx.schemas.results.StageResult.moment_flat_axes", "action", tier=1, ambiguity=1,
        evidence=("physics: Shirane (1959) Acta Cryst. 12, 282: a powder cannot see a cubic "
                  "collinear moment's direction or a uniaxial one's azimuth (docstring); measured "
                  "1e-15 vs 1e0 response")),
    Row("rietx.schemas.results.StageResult.moment_turned", "action", tier=3, ambiguity=1,
        evidence=("issue #599, WP-1327: unturned, psi stopped at 27.84 deg against 10.20 "
                  "(tests/test_magnetic.py:1810-1823), and holding nothing left psi's esd at 448 "
                  "and 20 490 deg on 2 of 16 seeds; synthetic R-3m:R only; GSAS-II, TOPAS and "
                  "FullProf handle no powder-only case (third-round reading)"),
        grounds=("Rare feature: it moves the moment only along a rotation the pattern cannot see, "
                 "checks the pattern unchanged before writing, and a caller has no verb to do it "
                 "by hand (B2, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.report.schemas.DistortionBlockTests.restarts", "action", tier=1, ambiguity=1,
        evidence=("arithmetic: a restricted fit is the full model with parameters held at 0, so "
                  "its chi2 cannot lie below the full optimum (Kerman et al. 2012, Acta Cryst. A68, "
                  "222, p. 231); one below it by more than the solver's own ftol proves the full "
                  "fit stopped short, every refiner would refit, and the caller's own fit is "
                  "untouched; tests/test_distortion_totals.py::"
                  "test_a_restricted_fit_below_the_full_one_restarts_the_full_fit")),
    Row("rietx.report.schemas.DistortionBlockTests.reduced_retests", "action", tier=2, ambiguity=1,
        evidence=("adds rows, changes none: each stored entry is the same call "
                  "(hold=[block], reduced_to=members) made from the final full fit, which "
                  "the caller can repeat by hand only when no restart lowered chi2 (after "
                  "one it is the restarted refinement, held by the caller only as "
                  "restarted_result) and every other number is unchanged with "
                  "it off; Kerman et al. 2012, Acta Cryst. A68, 222, section 3.5's inclusion "
                  "step (other blocks can carry a real block's intensity); the dissenter is "
                  "cost, two refits per triggered block, off by reduced_retest=False; selected "
                  "by DISTORTION_REDUCED_RETEST_P and SOLVE_TIE_DELTA_BIC, which gate no output "
                  "(the members are the blocks whose own row reads DeltaBIC > "
                  "SOLVE_TIE_DELTA_BIC, the bar Mike ruled for calling a block supported in "
                  "the block tests' coming verdict, plus the block and any candidate with no "
                  "row of its own; retuning it moves the retest's members); "
                  "tests/test_distortion_block_machinery.py::"
                  "test_the_default_retest_equals_the_same_call_made_by_hand"),
        grounds=("Kerman's inclusion step follows from the paper, not from the model: the "
                 "action is the paper's, the selection thresholds are separate tier-3 rows; "
                 "compute only, adds rows and changes none, off by reduced_retest=False. "
                 "Ruled by Mike on PR #1916."),
        approved="2026-12-04"),
    Row("rietx.schemas.results.StageResult.blocked_by_hold", "action", tier="caller", ambiguity=1,
        evidence=("opt-in: Refinement.hold(), nothing held by default; the caller's hold outranks a"
                  " plan glob (WP-1435)")),
    Row("rietx.schemas.results.StageResult.seeded", "action", tier=3, ambiguity=1,
        evidence=("the one shipped seed of a stage's own is _ROUGHNESS_STAGE's 0.3, recorded per "
                  "model; the runner also writes a row here itself, an FCJ axial ratio a stage "
                  "newly frees on zero, started at AXIAL_SL_START / AXIAL_HL_START (WP-1955, "
                  "whose rows carry that evidence). Suortti's "
                  "b: start-invariant from 0.3 and 0 on five lab patterns from three families "
                  "(NIST LaB6, GSAS-II FAP, CPD corundum, fluorite, zincite), every Biso, scale "
                  "and b within 2.7e-3 of the smaller esd (tests/test_seed_invariance.py). "
                  "Pitschke's c: not start-invariant, from 0 CPD zincite lands in the turned-over "
                  "regime (scale x2.1, ROUGHNESS_OUTSIDE_REGIME) and corundum's Biso moves 0.26 "
                  "esd; no program supplies a Pitschke start (FullProf's examples start at "
                  "1.2-1.5; docs/practice.md). Since B14 the field also records "
                  "Stage.strain_seed's Stephens rows, whose start is STRAIN_SEED_PPM's row"),
        grounds=("The seeding action is the stage's, recorded in the field, except the axial "
                 "lift, which is the runner's own and fires on every stage that newly frees a "
                 "ratio on zero (WP-1955, amended for the review of #1372); Suortti's start is "
                 "answer-invariant and Pitschke's is kept at 0.3 because from 0.3 the fit reaches "
                 "the switched-off branch inside the model's valid range, while from 0 the lower "
                 "chi2 is one the model flags as invalid (the sixth round's Q3, ruled (c) "
                 "2026-10-21: one number in the code, the two models recorded apart)."),
        approved="2026-10-21"),
    Row("rietx.schemas.results.StageResult.strain_start_moved", "action", tier=3, ambiguity=1,
        evidence=("WP-2018 C12: under LM a caller's Stephens block that starts a stage "
                  "outside its cone (the drop test of strain_cone_outside) had its cone "
                  "rows dropped at every stage, so the block was fitted with no cone and "
                  "nothing recorded it. IUCr QPA round-robin brucite, the WP's plan: from "
                  "the 800 ppm ray with s004 negated, 19 of 43 reflections ended outside "
                  "before the move and 0 after; TRF's answer refitted under LM, 18 of 43 "
                  "before and 0 after. The block moves onto the isotropic ray at the "
                  "stage's strain_seed, else STRAIN_SEED_PPM's 1000 ppm; seeded carries "
                  "the values written, this field the values the block held when the stage first "
                  "moved it (the caller's on a stage that starts from the caller's model)."),
        grounds=("Ruled by the maintainer 2026-11-17 on #1576 (Q7b), the ruling of exactly "
                 "this action: the start moves onto "
                 "the isotropic ray, and the move is recorded. On the ray σ²(M) is "
                 "ε²·(hᵀG*h)², above zero at every reflection, so it is a start inside "
                 "every cone (ParameterTable.seed_stephens); solver='trf' holds no cone "
                 "and moves nothing. Of the three families measured, the move changed an "
                 "answer only on brucite, where the optimum sits on the cone's face: "
                 "round-robin corundum (64 reflections) and NIST SRM 660c LaB6 (lab, 30 "
                 "reflections), each from an outside start under LM, ended inside the cone "
                 "with the same Rwp to six digits on main and with the move, and only the "
                 "record differs."),
        approved="2026-12-22"),
    Row("rietx.schemas.results.StageResult.moment_angle_tests", "action", tier=3, ambiguity=1,
        evidence=("WP-1929: two-site Pnma moduli 0.0015/0.0011 mu_B with the angle columns out, "
                  "0.031/0.159 in, 0.0035-0.47 as ftol moved; LaMnO3 BT-1: an angle 5.2 deg off "
                  "90 with a 3.5 deg linear esd, Delta chi2 0.56 against 3.84, whose esd the "
                  "test removed; neither GSAS-II nor TOPAS has such a test"),
        grounds=("B2 option 2: the test keeps the moment sizes' esds free of the stopping-point "
                 "artefact, and the angle it leaves out reports its likelihood interval "
                 "(RefinedParameter.interval) in place of an esd (ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.schemas.results.StageResult.n_constraint_truncations", "action", tier=1, ambiguity=1,
        evidence=("physics: a strain variance and a pole density are non-negative (Stephens 1999; "
                  "WP-1960 D4); the Gamma_G^2 floor's value is tiered on "
                  "caglioti._MIN_GAMMA_G2's row; a tied parameter's own min/max are the "
                  "caller's or the schema's declaration, which the write-back enforces "
                  "exactly (WP-1325)")),
    Row("rietx.schemas.results.StageResult.n_degenerate_cell_probes", "action", tier=1, ambiguity=1,
        evidence=("arithmetic: a cell of zero or negative volume has no metric, so the residual is "
                  "undefined there and the step must be rejected (issue #283)")),
    Row("rietx.schemas.results.StageResult.n_lapack_fallbacks", "action", tier=1, ambiguity=1,
        evidence=("arithmetic: a decomposition the divide-and-conquer LAPACK driver did not "
                  "converge on is repeated with its QR-iteration twin, the same decomposition by "
                  "another route (gesdd/gesvd, syevd/syev, gelsd/gelss; Anderson et al. 1999, "
                  "LAPACK Users' Guide; optimize.lapack); a converging call is numpy's own, bit "
                  "for bit.  On CPD brucite under TRF, macOS Accelerate's gesdd failed 20 of 20 "
                  "on a 7279 x 28 step matrix (condition 7.9e10) that OpenBLAS's gesdd "
                  "decomposed with singular values equal to gesvd's to the last bit; the fit "
                  "lands at Rwp 0.1787 (WP-2002, 2026-10-22).  Practice: TenPy's svd_robust, "
                  "the same retry; MATLAB and Octave call gesvd by default"),
        approved="2026-10-22"),
    Row("rietx.schemas.results.StageResult.ftol", "action", tier=3, ambiguity=1,
        evidence=("behind the closing stage, with the last declared stage converged (WP-2045), "
                  "1e-6 against every stage at 1e-9 within 0.1 plain esd on FAP, cpd-1a and "
                  "11-BM NAC (0.000, 0.000, 0.000) and on cpd-1a with an absent zircon declared "
                  "(0.009, from 0.185 before WP-2002's width twin hold and 0.035 before "
                  "WP-2045); SRM 660c read 8.82 esd on axial_sl while S/L and H/L were "
                  "both free, its mirrored minima (WP-2012), and reads 0.000 since WP-2012 "
                  "held H/L on that protocol (6e-6 on w; WP-2084, 2026-12-05); "
                  "net of the converged last declared stage and the closing stage, 52/49, "
                  "51/46 and 277/175 evaluations on FAP, 11-BM NAC and cpd-1a (1.06-1.58x), "
                  "94/69 on SRM 660c (1.36x; WP-2084, 2026-12-05) and 1221/311 on cpd-1a with the absent zircon "
                  "(3.93x, two stages at 1e-9 ending at their 400-evaluation budget); wall "
                  "clock ranges overlap on FAP and NAC, fits under 2 s (WP-2045 probe7, "
                  "2026-11-02, macOS arm64); WP-2002 B7's 1.00-2.15x (2026-10-21) "
                  "predates the closing stage"),
        grounds=("Cost only (ruled 2026-11-01): on today's schedule, the last declared stage "
                 "converged and the closing stage kept, 1.06-1.58x fewer evaluations than "
                 "every stage at 1e-9 on FAP, 11-BM NAC and cpd-1a, for answers within "
                 "0.0004 plain esd of that arm (bar 0.1; WP-2045 probe7, 2026-11-02). "
                 "In median wall clock that is 1.02-1.14x, under 0.3 s a fit. "
                 "The failing case the 2026-10-21 approval was weighed against, an absent "
                 "zircon run to the iteration limit at the tight tolerance, passes at 0.009 "
                 "esd since WP-2045, at 3.9x fewer evaluations and 2.2x less wall clock. "
                 "LaB6's 8.82 esd is the "
                 "S/L and H/L mirror (WP-2012), "
                 "not an accuracy loss from the tolerance. The last declared stage "
                 "converges when a closing stage follows it (WP-2045 option 5, ruled "
                 "2026-10-24)."),
        approved="2026-11-01"),
    Row("rietx.schemas.results.StageResult.shift_over_esd_tol", "action", tier=2, ambiguity=1,
        evidence=("the record of the shift test PlanSpec:shift_over_esd_tol and "
                  "run_stage:shift_over_esd_tol run (those rows' evidence), written by the "
                  "three stage runners on every stage, None where the stage stopped on its "
                  "ftol alone; termination reads shift_over_esd where the test ended the solve"),
        grounds=("Records the action rather than taking one, for StageResult.ftol's reason: "
                 "a consumer comparing two fits needs to know how each was converged, and a "
                 "cherry-pick replays the recorded stop (R6, ruled 2026-11-27)."),
        approved="2026-11-27"),
    Row("rietx.schemas.results.StageResult.window_refit_loss", "action", tier=3, ambiguity=1,
        evidence=("the share of Bragg intensity the stage's first windows dropped at its first "
                  "answer (fresh windows against frozen, window_loss's measure) when it passed "
                  "the stage's window fraction and the answer, on windows sized there, fits "
                  "better than the stage's start on its own (refine._improved_on_fresh_windows), "
                  "so the stage solved once more on windows sized there; without that test the "
                  "Le Bail alternation's +2 % start ran past 3208 s against the base's 246 s, "
                  "a re-solved runaway profile stage widening its peaks; written by both of Refinement's stage runners, None on a stage that "
                  "did not re-solve, a stage with a declared window_slack_deg, a non-finite stop "
                  "and every joint-fit stage. Measured 2026-11-27 (development data): from a "
                  "cell 0.3 % long it fired once in 4 families (SRM 660c, 291 -> 278 residual "
                  "evaluations in the whole fit), from the protocols' starts and a zero 0.1 deg "
                  "off never; on the cpd-1b runaway of "
                  "tests/test_acceptance_sequential.py it reads 73 % and the second solve stays "
                  "at axial_sl 558; on the guides' profile stages that widen their peaks it "
                  "reads 2.2-4.4 %.  What the re-solve moves: a solo width stage reads a "
                  "synthetic 400 A size as 400.35 and 401.91 A where the stale windows read "
                  "about 409 (tests/test_joint_report.py); the paired and unpaired dBIC "
                  "branches of examples/guides/next.py, 148 apart on the stale answer, agree; "
                  "a hold of the zero and W the stale windows caused is released "
                  "(tests/test_instrument_hold_noise.py)"),
        grounds=("Ruled 2026-11-27 (WP-2317 R7): windows stay frozen within a solve, and a "
                 "stage that ends past its own fraction re-solves once on fresh windows.  Kind 1: "
                 "an answer computed on windows that miss its peaks is an arithmetic error.  "
                 "GSAS-II, MAUD, RIETAN-FP and EasyDiffraction rebuild their windows every "
                 "evaluation and TOPAS's peak buffer tracks positions; FullProf freezes them "
                 "for a run, and its user's next run is this re-solve (docs/practice.md § Room "
                 "for a peak to move inside its window)."),
        approved="2026-11-27"),
    Row("rietx.schemas.results.StageResult.pawley_regrouped", "action", tier=3, ambiguity=1,
        evidence=("the count of Pawley columns whose overlap group or data flag the stage's "
                  "first solve moved (refine._pawley_relayout: forward.pawley_layout_at at the "
                  "stage's compile values against its answer, one reading of the peaks for "
                  "both, so no tolerance enters), on the last stage of a Pawley-mode fit; a "
                  "positive count compiles the stage again at its answer and solves it once "
                  "more, as StageResult.window_refit_loss's re-solve does; written by both of "
                  "Refinement's stage runners, None where nothing re-solved.  Measured "
                  "2026-11-30: on the user's 41 deg Pawley fit the Stephens stage stopped on "
                  "slow_descent under groups from its start's widths, and the restraint "
                  "rebuilt at its answer read 14x the one it solved under while the data "
                  "block read the same to 0.3 %; one regrouped solve reached 0.92 of its "
                  "Rwp, below TOPAS's on that pattern, and the same solve on the start's "
                  "groups reached 0.999 (the gain is the grouping alone), at 557 evaluations "
                  "against 157 before the cone-crawl fix, ending at the stage's cap on the "
                  "cone's slow tail.  On the "
                  "other five contributor Stephens fits from the same start it moved Rwp "
                  "by 0.995-1.018x and the stage by 1.0-4.1x evaluations.  On the public "
                  "stand-in (Nb18W16O93, COD 2107344, a synthetic anisotropic strain, "
                  "tests/test_large_cell_refinement.py) over 10 seeds and strain shapes "
                  "the strain widths' rms error against the truth fell in 8 (mean 7.2 % "
                  "against 9.5 %), GoF fell in all 10, the cell stayed within 1.7 esd "
                  "either way, at 2 more evaluations; it fired in none of 80 stages of "
                  "tests/test_pawley.py and tests/test_extinction_symbol.py.  Re-measured "
                  "2026-12-02 after the cone-crawl fix (PR #1944): on the user's 41 deg fit "
                  "the stage took 43 evaluations against the base's 31 and reached 0.917 "
                  "of its Rwp; over the six contributor fits it cost 1.3-1.7x the base's "
                  "wall clock (1.5x on that fit), and the stand-in's strain error fell in "
                  "9 of 10 seeds (mean 6.8 % against 9.6 %).  Re-measured 2026-12-10, with "
                  "the overlap rows off by default since WP-2062 (2026-12-04): the "
                  "re-solve moved that fit's Rwp by 0.9997x, so the 0.92 and 0.917 are "
                  "the trees of 2026-11-30 and 2026-12-02"),
        grounds=("Ruled by the maintainer 2026-12-02 (WP-2317 R10, option A): parity with "
                 "the other programs, none of which was found solving under a width-based "
                 "grouping frozen at a stage's start, over the 1.2x cost bar it misses on "
                 "the user's fit (1.5x).  R7 "
                 "(2026-11-27) re-solves a stage once on windows built at its answer, and this "
                 "extends that to the overlap groups, which the compile also freezes from the "
                 "start's peaks (forward._overlap_groups).  Kind 1 as self-consistency: an "
                 "answer solved under groups that no longer meet the restraint's own 0.5 FWHM "
                 "definition.  The grouping rule itself stays rietx's own.  Practice: RIETAN-FP's "
                 "hybrid step sets |F|^2 equal within RWID x FWHM, and whether it regroups as "
                 "the widths move is not checked; GSAS-II ties only pairs whose d agree within "
                 "1e-4 (GetPawleyConstr), which no width moves; TOPAS has no automatic rule "
                 "(docs/practice.md § Structure-free fitting)."),
        approved="2026-12-02"),
    Row("rietx.schemas.results.StageResult.window_area_tol", "action", tier=2, ambiguity=1,
        evidence=("the record of the closing stage PlanSpec:closing_window_tol runs (that "
                  "row's evidence: BGMN's closing run by default), written by both stage "
                  "runners on every stage, None on a declared one"),
        grounds=("Records the action rather than taking one: a reader rebuilding the model "
                 "from the result passes it to compile_model (the sixth round's Q1 and Q2, "
                 "ruled 2026-10-21)."),
        approved="2026-10-21"),
    Row("rietx.schemas.sequential.SeriesEntry.rung", "action", tier=3, ambiguity=1,
        evidence=("records the attempt the ladder kept (sequential.py _prefer, _better): an "
                  "accepted attempt over a rejected one (diverged, or an error-level code, "
                  "C2 q5), then an untruncated one over one the first-rung bound cut, then "
                  "the lower full least-squares cost S, the last stage's cost_final, where "
                  "both attempts minimised one objective (_same_objective: one mode other "
                  "than Pawley, identical sigma, the same restraint count and c_w), Rwp "
                  "where they did not and sigma agrees, and the data rows' chi2 under the "
                  "pattern's own sigma (PatternData.sig(), before WP-1309's widening) where "
                  "sigma differs and every channel is found in the pattern by its 2theta, else Rwp (_data_chi2; settled by Claude 2026-11-21, docs/milestones/"
                  "generality.md § Decisions; no chain on disk reaches it, sigma identical "
                  "across all 22 CPD attempts); max_iter ties converged. Measured on the CPD "
                  "sample-1 chain with every rung forced (2026-11-03, macOS arm64): 22 "
                  "attempts over 8 patterns, all 7 251 data rows, sigma identical across "
                  "a pattern's rungs, no penalty or restraint rows, every last stage the "
                  "closing one at window tol 1e-3, 2 x cost_final within 6.1e-5 relative of the "
                  "data chi2, and S and Rwp choosing the same rung on every pattern"),
        grounds=("Keeping the best attempt is one of Rule 1's four protections. Rejected "
                 "before truncated was ruled by the maintainer 2026-11-03 (WP-2003, "
                 "docs/wp/2003-batch/batch.md, C2 q2, the consent list): a diverged fit is "
                 "no measurement and "
                 "a truncated one has a finite answer. Ranking the rest by S, with max_iter "
                 "tying converged, settled by Claude under the objective's definition and "
                 "the CPD measurement (C2 q3, left Claude's to settle 2026-11-02): S is "
                 "what the solver minimised and Rwp sees the data rows alone; the "
                 "alternative was Rwp throughout, which agrees wherever no penalty or "
                 "restraint row exists. "
                 "Where the two minimised different objectives and their sigma differs, one sigma is chosen for both, the pattern's own, so the order is not a "
                 "comparison of two weightings (settled by Claude 2026-11-21)."),
        approved="2026-11-03"),
    Row("rietx.schemas.sequential.SeriesEntry.reseeded", "action", tier=3, ambiguity=1,
        evidence=("records that the kept attempt is the cold rung on a warm-startable pattern "
                  "(sequential.py _chain); since WP-2003 the escalation it records fires on a "
                  "rejected (diverged, or an error-level code: C2 q5, settled by Claude 2026-10-26) or "
                  "raised warm rung, and on Rwp only under the caller's "
                  "reseed_factor; on "
                  "main under the removed 1.25 fence planted 35 and tut05-broken 1, none under "
                  "the status-only trigger, CPD 0 (2003-batch/batch.md, C1)"),
        grounds=("The record of the escalation, tiered with it: trying a colder start on a "
                 "diverged fit and keeping the better is what a refiner does by hand. "
                 "Settled by Claude 2026-10-26; ruled by the maintainer 2026-11-03 "
                 "(2003-batch/batch.md, C1)."),
        approved="2026-11-03"),
    Row("rietx.schemas.sequential.SeriesEntry.rwp_over_median", "action", tier=1, ambiguity=3,
        evidence=("arithmetic: the kept attempt's Rwp over the median Rwp of the patterns "
                  "accepted before it in walk order (sequential.py _rwp_over_median), a record "
                  "with no threshold; it replaces SeriesEntry.rwp_fence, reseed_factor x the "
                  "same median, whose default fence was removed (WP-2003, 2003-batch/batch.md, "
                  "C1, ruled by the maintainer 2026-11-03). Its help entry says the first patterns are compared "
                  "against a median of one or two values (X8) and that Rwp tracks Rexp "
                  "(WP-1469's GoF and Rexp readings). No summary line or code reads it, "
                  "ruled by the maintainer 2026-11-03: inspecting each pattern's metrics "
                  "is part of reading any series, so a ranked line would be noise "
                  "(2003-batch/batch.md, decision 2)")),
    Row("rietx.schemas.sequential.SeriesEntry.warm_gof_over_seed", "action", tier=1,
        ambiguity=3,
        evidence=("arithmetic: the first warm attempt's GoF over the GoF of the pattern its "
                  "warm start came from (sequential.py _gof_over_seed), recorded on every warm "
                  "pattern and read by nothing: no threshold, no trigger, so a high value is "
                  "the caller's to rerun with refit='stages' (WP-2080, the maintainer's ruling "
                  "of 2026-11-16: a record, no automatic retry)")),
    Row("rietx.schemas.sequential.SeriesResult.code_counts", "action", tier=1, ambiguity=3,
        evidence=("arithmetic: every per-pattern (code, where path) pair counted once per "
                  "pattern, with the series length and the worst level, largest count "
                  "first and no threshold (sequential.py _code_counts), the codes of "
                  "NOT_A_SERIES_FINDING left out (a fact about two codes that report how a "
                  "pattern was measured). It replaces SEQUENTIAL_PERSISTENT_FINDING, whose "
                  "half cut and five-pattern minimum had no measurement behind them and kept "
                  "planted's FLOOR_HIT, 63 of 248, silent. The summary prints one line naming "
                  "the three largest counts and the field; the reading is its help entry "
                  "(2003-batch/batch.md, C6, ruled by the maintainer 2026-11-03)")),
    Row("rietx.schemas.sequential.SeriesResult.direction_gaps", "action", tier=1, ambiguity=3,
        evidence=("arithmetic: under direction='both', every path's forward-minus-backward value "
                  "at every pattern both chains fitted, over the combined esd sqrt(sf^2 + sb^2), "
                  "None where either chain measured no esd, largest first and no threshold, with "
                  "each walk's kept rung beside each gap (sequential.py _direction_gaps; X15: a "
                  "pattern kept cold in one walk and warm in the other measures the ladder). It "
                  "replaces SEQUENTIAL_PATH_DEPENDENT and PATH_DEPENDENCE_SIGMA, a 3-sigma bar with "
                  "no provenance met by chance over n paths x m patterns; the suggestion's three "
                  "alternatives live in the field's help entry. The summary prints one line naming "
                  "the largest gaps and the field (2003-batch/batch.md, C5 q1, ruled by the "
                  "maintainer 2026-11-03)")),
    Row("rietx.schemas.sequential.SeriesResult.direction_costs", "action", tier=1, ambiguity=3,
        evidence=("arithmetic: under direction='both', every pattern both chains fitted, paired "
                  "by label, with each chain's S_y = chi2*max(N-P,1) read back from its "
                  "SeriesEntry.statistics (the inverse of compute_statistics), forward minus "
                  "backward and that gap over the lower S_y, None where either chain has no "
                  "statistics or the two counted different n_points, which chain is lower in "
                  "words, both free-parameter counts and both kept rungs; largest relative gap "
                  "first and no threshold (sequential.py _direction_costs). It picks no chain: "
                  "the automatic pick (option 2) is deferred to be ruled with #1402's B2. "
                  "Measured (WP-1453 task 1): the two passes sat in opposite basins at 36 "
                  "pattern pairs of 168 and the lower S_y was the true basin at all 36, while "
                  "at 132 both passes shared one wrong basin at equal cost, so the row says "
                  "which fit is lower and never which is right. The summary prints one line "
                  "naming the largest gap and the field (WP-1453 option 1, ruled by the "
                  "maintainer 2026-11-21 on PR #1594)")),
    Row("rietx.schemas.sequential.SeriesResult.relative_paths", "action", tier=1,
        ambiguity=1,
        evidence=("arithmetic: a coordinate DOF measured from where its fit began, or a "
                  "rigid-body rotation DOF, is a step and has no position to compare across "
                  "patterns, so the scans leave it out of direction_gaps and steps and judge "
                  "the coordinate rows (sequential._relative_paths; WP-1317, WP-1333). Moved "
                  "from OTHER_RECORD_FIELDS, settled by Claude 2026-11-21 on the generality "
                  "judge's 2026-11-03 finding (docs/milestones/generality.md § Decisions)")),
    Row("rietx.schemas.sequential.SeriesResult.angle_paths", "action", tier=1,
        ambiguity=1,
        evidence=("arithmetic: a moment angle is compared across patterns modulo a turn "
                  "(sequential._angle_paths, #604). Moved from OTHER_RECORD_FIELDS, settled "
                  "by Claude 2026-11-21 on the generality judge's 2026-11-03 finding "
                  "(docs/milestones/generality.md § Decisions)")),
    Row("rietx.schemas.sequential.SeriesResult.dihedral_paths", "action", tier=1,
        ambiguity=1,
        evidence=("arithmetic: a Z-matrix dihedral is compared across patterns modulo "
                  "360 degrees (sequential._dihedral_paths, WP-1814); the sibling of "
                  "angle_paths, ruled into ROWS 2026-11-21 (docs/milestones/generality.md "
                  "§ Decisions)")),
    Row("rietx.schemas.sequential.SeriesResult.steps", "action", tier=1, ambiguity=3,
        evidence=("arithmetic: every refined path's step between consecutive accepted "
                  "patterns over the later fit's esd, largest first and no threshold "
                  "(sequential.py _series_steps); it replaced SEQUENTIAL_DISCONTINUITY and its "
                  "5x-median-and-3-sigma threshold. The summary prints one line naming the "
                  "largest and the field (2003-batch/batch.md, C4, settled by Claude "
                  "2026-10-26; its row written with C6's, ruled by the maintainer 2026-11-03)")),
    Row("rietx.solve.solution.RaceRecord.winner", "action", tier=2, ambiguity=2,
        evidence=("successive halving over a group's site-class assignments: every assignment "
                  "runs one seed of race_sweeps sweeps, the better half by lowest J continues "
                  "each chain until its total is twice the last round's (race_sweeps*2^k "
                  "in round k), until one is left, and only that winner "
                  "gets the seeds and a candidate (solve/workflow.py race_assignments, "
                  "_assemble); Karnin, Koren & Somekh 2013, ICML, Sequential Halving; "
                  "Jamieson & Talwalkar 2016, AISTATS"),
        grounds=("Measured: on the NAC composition round 0 was decisive, the deposited "
                 "assignment's J 1.2-1.4 against >= 8.4 for the rest "
                 "(docs/wp/1997-the-direct-space-solver-on-main.md, the 2026-10-31 entry; the "
                 "slow race test asserts the winner and the RMSD, not J). Not measured: a "
                 "composition-only case where round 0 is close, so that dropping half "
                 "whatever the margin could drop the right assignment, and one seed per "
                 "assignment gives no run-to-run spread to judge a margin against. Racing "
                 "replaces the fixed drop as the next solver PR's first task (several seeds "
                 "per assignment in round 0, an assignment dropped only when its best J is "
                 "worse than the leader's beyond the seed spread; WP-1997, #1273). The result "
                 "records every round's J, so a reader sees what the race dropped."),
        approved="2026-10-31"),
    Row("rietx.schemas.sequential.SeriesEntry.held_values", "action", tier=3, ambiguity=1,
        evidence=("records the value each caller-held path had on the kept fit "
                  "(sequential.py _held_values); the action is that a cold rung and a "
                  "verify_steps refit (and the cold successor of an on_error='skip' "
                  "failure) hold the value a warm rung would, the last accepted pattern's "
                  "carry source (the pattern's own fit on a verify refit), limited by carry, "
                  "where they held the caller's start before (sequential.py "
                  "_keep_held_values). No program surveyed restarts a pattern from the "
                  "initial models, so the question is rietx's alone; GSAS-II, FullProf, "
                  "TOPAS and EasyDiffraction keep a fixed parameter fixed on every pattern "
                  "(docs/practice.md § Sequential refinement). One family, the synthetic "
                  "LaB6 thermal ramp of tests/test_sequential.py, frame 2 forced cold: zero "
                  "shift 0.00797 on every frame and the cell 1.9-2.0 ppm from the truth, "
                  "against 0.0 and 546 ppm off before (2081-batch/measure_cold_rung.py); a "
                  "cold rung under a hold is rare, and no real series with one is on disk"),
        grounds=("Series rule 6, accepted by the maintainer 2026-11-16: a retry does not "
                 "change what value a fixed parameter has. His approval on 2026-11-18 of "
                 "the milestone's acceptance row 'a fixed value stays fixed' names this "
                 "fixture and value: 0.00797 on every pattern and every attempt "
                 "(docs/milestones/series.md § Acceptance). The source, the warm rung's "
                 "own, settled by Claude 2026-11-22 as WP-2081 question 4's option A and "
                 "approved by the maintainer with PR #1778 on 2026-11-22."),
        approved="2026-11-22"),
    Row("rietx.schemas.sequential.SeriesEntry.rungs_tried", "action", tier=3, ambiguity=1,
        evidence=("records every rung attempted, in ladder order (sequential.py _chain); "
                  'WP-1051 on IUCr CPD sample 1: warm-collapsed 838-904 iterations, warm-staged 1623, cold 2863 (sequential.py module docstring); no program restarts a pattern by itself (docs/practice.md § Sequential refinement); no arm quarantined anything on eight chain families (2003-batch/reseed.md; five by laboratory, instrument and material, two of them real, all development data), so the give-up point rests on the injected divergence (tests/test_sequential.py)'),
        grounds="The ladder's record, so a reader can see whether the kept attempt was the only one; series rule 6 ('each act is recorded'), accepted by the maintainer 2026-11-16. Ruled by the maintainer 2026-11-22 (docs/milestones/generality.md § Decisions, WP-2003's three items answered 2026-11-22, item 1).",
        approved="2026-11-22"),
    Row("rietx.schemas.sequential.SeriesEntry.rungs_raised", "action", tier=3, ambiguity=1,
        evidence=("records each rung that raised, with repr(exc); a raised rung escalates "
                  "like a diverged one (WP-1333, issue #224); "
                  'WP-1051 on IUCr CPD sample 1: warm-collapsed 838-904 iterations, warm-staged 1623, cold 2863 (sequential.py module docstring); no program restarts a pattern by itself (docs/practice.md § Sequential refinement); no arm quarantined anything on eight chain families (2003-batch/reseed.md; five by laboratory, instrument and material, two of them real, all development data), so the give-up point rests on the injected divergence (tests/test_sequential.py)'),
        grounds="The ladder's record, so a reader can see whether the kept attempt was the only one; series rule 6 ('each act is recorded'), accepted by the maintainer 2026-11-16. Ruled by the maintainer 2026-11-22 (docs/milestones/generality.md § Decisions, WP-2003's three items answered 2026-11-22, item 1).",
        approved="2026-11-22"),
    Row("rietx.schemas.sequential.SeriesEntry.seeded_from", "action", tier=3, ambiguity=1,
        evidence=("WP-1051's quarantine (sequential.py _chain): a rejected kept attempt "
                  "(diverged, or an error-level code since C2 q5, settled by Claude 2026-10-26) seeds no "
                  "successor, joins no median and supplies no first-rung sample, so the next "
                  "pattern warm-starts from the last accepted one; on the measured families "
                  "it fires once, tut05-broken scan12 under q5, so scan13 starts from scan11 "
                  "(WP-2003 2003-batch/reseed.md), and on the injected divergence "
                  "(tests/test_sequential.py). Practice: EasyDiffraction moves the start values "
                  "only on a successful fit; GSAS-II and MAUD end the chain (docs/practice.md). "
                  "This field records where each warm start came from (WP-2003 task 3)"),
        grounds=("Rule 1's protection: no competent refiner wants a diverged fit seeding its "
                 "successors (generality.md § The rule, fourth review); the field is its "
                 "record, the substitution having been visible only through history notes "
                 "under history=True (WP-2003 batch C2). Settled by Claude 2026-10-26; "
                 "approved by the maintainer 2026-11-03."),
        approved="2026-11-03"),
    Row("rietx.schemas.sequential.SeriesEntry.floored", "action", tier=3, ambiguity=1,
        evidence=("WP-1329, WP-1301's hold along the series (sequential.py "
                  "_floor_unsupported_moments): an unsupported modulus is scaled to "
                  "MOMENT_FLOOR_MU_B before it seeds the successor, direction kept, the entry's "
                  "own value untouched; one synthetic magnetic ramp "
                  "(tests/test_magnetic_series.py) and the real Cr2WO6 4 K/150 K pair, which "
                  "fires SEQUENTIAL_MOMENT_HOLD in every reseed arm. Recorded on the kept "
                  "attempt, so a floored pattern refitted cold is not counted (WP-2003 X7)"),
        grounds=("Rare feature, judged on the judgement ground alone: a modulus the pattern did "
                 "not support is no measurement to warm-start from, as the absent-phase hold's "
                 "cell is not (WP-2003 batch C8). Settled by Claude 2026-10-26; approved by "
                 "the maintainer 2026-11-03."),
        approved="2026-11-03"),
    Row("rietx.schemas.sequential.SeriesEntry.held_shift_over_esd", "action", tier=1,
        ambiguity=3,
        evidence=("arithmetic: per caller-held path, the Gauss-Newton step freeing it alone "
                  "beside the kept fit's free set over the esd that fit would quote, the "
                  "signed root of Rao's (1948) score statistic over chi2_red "
                  "(statistics.one_parameter_shifts, sharing one_parameter_gains' "
                  "Frisch-Waugh-Lovell projection, on suggest's probe). The esd is the LM "
                  "shift test's (chi2_red at no more than 1, no Berar-Lelann factor; "
                  "McCusker et al. 1999 section 7), so the number is the first cycle's "
                  "shift/esd of that refit: within 0.03 % of a real refit for a zero shift "
                  "held up to 5e-4 deg off on the synthetic LaB6 ramp, 0.5 % at 2e-3 deg, "
                  "2.3 % for W held 50 % off (WP-2336 handover). A record with no "
                  "threshold, code or action (series rule 5): whether a calibration still "
                  "fits depends on the experiment")),
    Row("rietx.schemas.sequential.SeriesEntry.pattern_paths", "action", tier=1, ambiguity=1,
        evidence=("WP-1991, Yue's ruling of 2026-11-01: a series writes every entry path in one "
                  "numbering (sequential._SeriesNumbering, the declared structure's, extended by "
                  "first appearance) and matches each pattern's phases and atoms to it by name, "
                  "a repeated name being refused (_refuse_duplicate_names), so the match is "
                  "exact. This field records each path it rewrote. A PbSO4 series with O3 "
                  "removed from one pattern joined O4 and O5 into one trajectory before it "
                  "(tests/test_site_twins_merged.py). GSAS-II keys a constraint on an atom by a "
                  "stable random ID rather than its number (G2VarObj, GSASIIobj.py 937-963). "
                  "A file written before 1.11 stores no names, so it opens as written "
                  "(pattern_paths None) rather than being converted at read")),
    Row("rietx.schemas.results.RefinementResult.sigma_rule", "action", tier=2, ambiguity=3,
        evidence=("records how many fitted channels the file's σ, the Poisson fallback "
                  "√max(y, 1) and the σ <= 0 exclusion each covered (WP-1952, B14 ruled "
                  "2026-10-20). The exclusion is GSAS-II 5.8.4's fxye rule for σ <= 0 "
                  "(G2pwd_fxye.py:86-91), ruled the default 2026-10-19 (B5), and replaced a "
                  "floor at 1e-3 of the median esd that weighed such a channel ~1e6x its "
                  "neighbours (#897). Built by PatternData.sigma_rule from the fit's own "
                  "window, the authority in_range_mask also reads"),
        grounds=("The default is one program's rule, GSAS-II's fxye reader; its xye reader "
                 "and FullProf replace such a σ instead, so the choice among them was the "
                 "maintainer's: no weight by default, warn at ingestion, an option to correct "
                 "(B5, ruled 2026-10-19). Yue named the default 2026-11-13: practitioners "
                 "rarely think about weights, so the package must catch a gross weight "
                 "error itself and must not invent a σ (√y is wrong by an unknown factor "
                 "on a rescaled file). Kind 3: what a zero means (a zero count, an "
                 "unmeasured channel, a writer's error) is a fact about the writing software, "
                 "outside the pattern, and some weight must be chosen, so the default acts, "
                 "the warning names the points and how many record y = 0, and the option "
                 "reverses it. Measured against the deleted floor, not against Poisson: on "
                 "the two ILL D1B files that carry σ = 0 the points are unmeasured channels "
                 "at y = 0, where Poisson's σ = 1 would weigh each ~3000x its neighbours "
                 "(inferred, not fitted). On a synthetic LaB6 with one σ = 0 at the strongest "
                 "channel, the old floor stopped the fit at max_iter 1.75e-3 Å from the true "
                 "cell; the rule converges within 2e-4 Å (tests/test_schemas.py)."),
        approved="2026-11-13"),
    Row("rietx.schemas.results.RefinementResult.absorption", "action", tier="caller", ambiguity=1,
        evidence=("opt-in: Geometry.mu_r/mu_t or capillary_radius_mm/thickness_mm, default None "
                  "(off); choosing flat_plate_transmission applies sec theta; Rouse et al. (1970) "
                  "Acta Cryst. A26, 682 (docstring)")),
    Row("rietx.schemas.results.RefinementResult.fit_range", "action", tier="caller", ambiguity=1,
        evidence=("restates the caller's own act (WP-2075, #1219): two_theta_limits handed to "
                  "fit and PatternData.excluded_regions, both off by default; n_fitted and "
                  "counts_fitted are read through project.fitted_mask, the authority "
                  "compile_model is pinned to (WP-1033), which also drops WP-1952's default "
                  "sigma <= 0 channels, but the outside spans are built from the limits and "
                  "regions alone, so a package default is never reported as the caller's "
                  "cut (sigma_rule.n_nonpositive_excluded counts those channels); "
                  "the record moves no value and gates nothing. The file's range, the limits "
                  "and regions as asked and as applied, and each unfitted span's share of "
                  "the file's counts are arithmetic on the pattern")),
    Row("rietx.schemas.results.RefinementResult.instrument_at_defaults", "action", tier=3,
        ambiguity=1,
        evidence=("records, and changes nothing: the instrument values a fit held at a value "
                  "equal to a package default (an unstated geometry; polarisation at 0.5 or 0.99; a "
                  "Kα2/Kα1 weight at KA2_RATIO), read off the table's held entries, so a refined "
                  "value is never listed (WP-2015). A wrong K moved a refined Biso by 12 sigma "
                  "at near-unchanged Rwp (WP-1311 item 2); the 0.99 is one facility's "
                  "(APS 11-BM). Read off values, so a caller who typed the same number is "
                  "listed too, which the field's docstring says"),
        grounds=("The result records which instrument facts the package assumed rather than "
                 "read: the geometry, the polarisation and the Kα2/Kα1 ratio (B9's fourth "
                 "bullet, ruled 2026-10-19). Named instrument_at_defaults, for what it checks, "
                 "by the maintainer's ruling of 2026-12-09 on #1405."),
        approved="2026-10-19"),
    Row("rietx.schemas.results.RefinementResult.microstructure", "action", tier=3, ambiguity=1,
        evidence=("WP-2232: a width coefficient under BOUND_QUANTILE esds of zero reads as a "
                  "one-sided bound (MicrostructureTerm.lower on a size, .upper on a strain), "
                  "printed in place of value(esd); value and esd keep their numbers, and the "
                  "Gaussian/Lorentzian agreement ratio is None beside a bound. Read off the esd, "
                  "no refit (a test counts solves and evaluations with the rule on and off). "
                  "Probe, one synthetic LaB6 family, 200 replicates a cell: coverage 0.950 "
                  "strain, 0.910 size (band 0.920-0.980); with the instrument width 30 % too "
                  "large every interval missed. Dissent: no diffraction program prints a bound "
                  "(docs/practice.md, What a refined parameter is); on 11-BM NAC with widths "
                  "freed over the instrument fit, CaF2's size reads as a bound at c/sigma 1.64 "
                  "where the profile interval excludes no broadening (0.75-13.9 um). The "
                  "Gaussian pair's bound, through sqrt(v), is unprobed"),
        grounds=("rietx's own reading: the maintainer chose option (d), a bound off the esd "
                 "with no refit, over printing value(esd) and over a profile-refit bound "
                 "(WP-2232, ruled 2026-12-08)."),
        approved="2026-12-08"),
    Row("rietx.schemas.results.RefinementResult.qpa", "action", tier=1, ambiguity=1,
        evidence=("arithmetic: a phase's scale is not measured where its column is zero at the "
                  "answer (no reflection in the fitted range), or where the last stage held it "
                  "(zero when that stage compiled; a refined zero shift can bring a line in by "
                  "the answer), so the value is the one handed in "
                  "and a fraction read off it is that start (WP-1958, #954, decided 2026-10-16): "
                  "such a phase has no fraction (weight_fraction None, unmeasured_phases names it) and "
                  "the others are normalised over the phases seen, absent rather than zero "
                  "(WP-1072, WP-1110 item 14); before, TRF read 99.99 wt% iron off a walked "
                  "scale and LM 0.61 wt%, the start; Brindley is skipped, its mean mu needing "
                  "every fraction; the set is what the last stage held plus the answer's own "
                  "no-line count, so a line a zero shift moved into range cannot quote the "
                  "handed-in value (#1103 item 1), and in a joint fit a scale shared with a "
                  "pattern that has lines counts as measured in every pattern (item 2), "
                  "as does a per-pattern scale a free column ties to that phase's scale in "
                  "such a pattern (a constant ParametricEquation's vars., #1103 follow-up; a "
                  "polynomial link leaves it unmeasured, its narrow value being the start value)")),
    Row("rietx.schemas.indexing.PeakList.instrument_undeclared", "action", tier=1, ambiguity=1,
        evidence=("reads the declaration: the picker checks the instrument only where "
                  "indexing.diagnostics.lab_source finds a laboratory tube in the declared "
                  "source (a Ka doublet, or one line within LAB_LINE_TOLERANCE_ANGSTROM of an "
                  "anode's Ka1, Ka2 or weighted mean, tier 1 at its row) and records None, "
                  "not checked, elsewhere; what it records is arithmetic, the declared "
                  "geometry and profile blocks compared with their defaults (WP-2030, #1123). "
                  "It moves no search, rank or value: INDEX_DATA_INSUFFICIENT names the "
                  "recorded blocks first in its suggestion")),
    Row("rietx.schemas.results.Statistics.esd_inflation", "action", tier=3, ambiguity=1,
        evidence=("Berar & Lelann (1991) J. Appl. Cryst. 24, 1, § IV (docstring; not in the "
                  "corpus); f 1.13 on uncorrelated residuals, 2.15 on FAP, 8.07 on NAC; GSAS-II "
                  "5.8.4 does not apply it (GSASIIstrMain.py:397, checked); FullProf prints SCOR "
                  "and advises multiplying by it (fp2k strings, checked); TOPAS not checked; the "
                  "textbook esd beside it is owed"),
        grounds=("On serially correlated residuals the textbook esd is too small by an amount the "
                 "step width sets, and f corrects most of it; kept on every esd, with the "
                 "textbook esd reported beside it for comparison with other codes (B4, ruled "
                 "2026-10-19). "
                 "Ruling: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received, second round (2026-10-19)."),
        approved="2026-10-19"),
    # constant: 612
    Row("rietx.background.auto.AIR_SCATTER_TRIGGER", "constant", tier=3, value=0.3,
        evidence=("v0.2: 0.3 sits between 0.85 (synthetic air scatter) and 1e-4 (flat), "
                  "synthetics only; WP-1130 F7: a planted 900/(2θ) term reads 0.069, and #636: "
                  "a synthetic capillary's rise reads 0.0035, so it misses both; "
                  "AIR_SCATTER_UNDECLARED reports a missed rise after the fit; 6 of 30 real "
                  "patterns score within 0.06 of 0.3; "
                  "WP-2002 2026-10-20: seven real patterns (11-BM NAC, lab FAP, five qarr) "
                  "refitted with 3° or 8° knots and the air term on or off: no near-trigger choice "
                  "moved a cell, scale or Biso past 0.8 esd; only FAP with its air term left "
                  "out (score 0.75) moved scale 2 esd and Lorentzian size and strain 3 esd, "
                  "and AIR_SCATTER_UNDECLARED fired there"),
        grounds=("On the default path, since the skill tells every agent to call "
                 "auto_background (B12's ruling); kept as a pick rather than an abstention "
                 "near the trigger (ruled 2026-10-20) because no near-trigger choice moved a "
                 "refined value past 0.8 esd on the seven patterns measured, and the score and "
                 "its trigger travel beside the pick on BackgroundChoice."),
        approved="2026-10-20"),
    Row("rietx.background.auto.AUTO_BACKGROUND_SEED_PERCENTILE", "constant", tier=3, value=10.0,
        evidence=("WP-1542/#725: the skill's Le Bail rule 5 recipe, the 10th percentile; a "
                  "private CW neutron showcase and three synthetics, no independent reference; "
                  "GSAS-II 5.8.4 starts a new Chebyshev at (1.0, 0, 0) (GSASIIdataGUI.py:2207, "
                  "inventory check)"),
        grounds=("Read under seed=True, which the extinction screen's prefit passes "
                 "whenever the caller's background is the preset's all-zero start "
                 "(indexing/extinction.py), so on the default path, the GUI's extinction "
                 "route included; the skill's Le Bail rule 5, which passed it too (B12's "
                 "ruling), was dropped by WP-2062. The level travels as "
                 "BackgroundChoice.seed_level (B12, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.background.auto.HUMP_TRIGGER", "constant", tier=3, value=0.05,
        evidence=("v0.2: chosen on synthetics (tests/test_background_auto.py); WP-1130 F7: "
                  "0.047 with a planted 40-count hump and 0.043 without, so it does not "
                  "separate them; WP-2002 2026-10-20, 30 real patterns: 0.036-0.067 on five "
                  "synchrotron or low-background ones and 0.10-2.3 on all 25 lab ones (corundum "
                  "0.39, fluorite 0.29), so it separates lab from synchrotron data and does not "
                  "detect a hump; "
                  "WP-2002 2026-10-20: seven real patterns (11-BM NAC, lab FAP, five qarr) "
                  "refitted with 3° or 8° knots and the air term on or off: no near-trigger choice "
                  "moved a cell, scale or Biso past 0.8 esd; only FAP with its air term left "
                  "out (score 0.75) moved scale 2 esd and Lorentzian size and strain 3 esd, "
                  "and AIR_SCATTER_UNDECLARED fired there"),
        grounds=("On the default path, since the skill tells every agent to call "
                 "auto_background (B12's ruling); kept as a pick rather than an abstention "
                 "near the trigger (ruled 2026-10-20) because no near-trigger choice moved a "
                 "refined value past 0.8 esd on the seven patterns measured, and the score and "
                 "its trigger travel beside the pick on BackgroundChoice."),
        approved="2026-10-20"),
    Row("rietx.background.auto._KNOT_STEP_HUMPY_DEG", "constant", tier=3, value=3.0,
        evidence=("WP-1454: 3° knots on IUCr CPD sample 2 (qarr) held Rwp and Biso flat from λ "
                  "0.1 to 100; a v0.2 choice; no failure stated; "
                  "WP-2002 2026-10-20: seven real patterns (11-BM NAC, lab FAP, five qarr) "
                  "refitted with 3° or 8° knots and the air term on or off: no near-trigger choice "
                  "moved a cell, scale or Biso past 0.8 esd; only FAP with its air term left "
                  "out (score 0.75) moved scale 2 esd and Lorentzian size and strain 3 esd, "
                  "and AIR_SCATTER_UNDECLARED fired there"),
        grounds=("On the default path, since the skill tells every agent to call "
                 "auto_background (B12's ruling); kept as a pick rather than an abstention "
                 "near the trigger (ruled 2026-10-20) because no near-trigger choice moved a "
                 "refined value past 0.8 esd on the seven patterns measured, and the score and "
                 "its trigger travel beside the pick on BackgroundChoice."),
        approved="2026-10-20"),
    Row("rietx.background.auto._KNOT_STEP_SMOOTH_DEG", "constant", tier=3, value=8.0,
        evidence=("v0.2: 8° knots measured R² 0.01-0.03 against broad peaks (v0.2.md:71); "
                  "WP-1454: flat in λ on 11-BM NAC and IUCr CPD sample 2; no failure stated; "
                  "WP-2002 2026-10-20: seven real patterns (11-BM NAC, lab FAP, five qarr) "
                  "refitted with 3° or 8° knots and the air term on or off: no near-trigger choice "
                  "moved a cell, scale or Biso past 0.8 esd; only FAP with its air term left "
                  "out (score 0.75) moved scale 2 esd and Lorentzian size and strain 3 esd, "
                  "and AIR_SCATTER_UNDECLARED fired there"),
        grounds=("On the default path, since the skill tells every agent to call "
                 "auto_background (B12's ruling); kept as a pick rather than an abstention "
                 "near the trigger (ruled 2026-10-20) because no near-trigger choice moved a "
                 "refined value past 0.8 esd on the seven patterns measured, and the score and "
                 "its trigger travel beside the pick on BackgroundChoice."),
        approved="2026-10-20"),
    Row("rietx.background.auto._MIN_FIT_CHANNELS", "constant", tier=1, value=10,
        evidence=("numerical floor: mirrors compile_model's refusal of a fit on under 10 channels "
                  "(model/forward.py:3661); decides only whether the verb raises")),
    Row("rietx.background.diagnostics.AIR_GAIN_CHEBYSHEV_TERMS", "constant", tier=3, value=4,
        evidence=("v0.2's nested-model test, a cubic and then the cubic plus a 1/(2theta) "
                  "column; WP-1130 F7: a cubic already absorbs 1/x over 60 deg, so a planted "
                  "900/(2theta) term reads 0.069 against AIR_SCATTER_TRIGGER's 0.3; an inline "
                  "literal in diagnose until the B14 lift"),
        grounds=("The air-scatter score's own parameter, behind AIR_SCATTER_TRIGGER's pick, which "
                 "is on the default path (B12's ruling) and travels with its score on "
                 "BackgroundChoice.air_scatter_gain (B12, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.background.diagnostics.COVERAGE_INFLATION_THRESHOLD", "constant", value=1.5),
    Row("rietx.background.diagnostics.COVERAGE_SMOOTH_DEG", "constant", value=1.0),
    Row("rietx.background.diagnostics.CUTOFF_FRACTION", "constant", value=0.25),
    Row("rietx.background.diagnostics.CUTOFF_INTERIOR_FRACTION", "constant", value=0.7),
    Row("rietx.background.diagnostics.CUTOFF_MIN_DEG", "constant", value=1.0),
    Row("rietx.background.diagnostics.CUTOFF_ONSET_FRACTION", "constant", value=0.9),
    Row("rietx.background.diagnostics.CUTOFF_PLATEAU_DEG", "constant", value=2.0),
    Row("rietx.background.diagnostics.CUTOFF_SMOOTH_DEG", "constant", value=0.5),
    Row("rietx.background.diagnostics.DEAD_LEVEL_FRACTION", "constant", value=0.1),
    Row("rietx.background.diagnostics.DEAD_LEVEL_WINDOW_DEG", "constant", value=3.0),
    Row("rietx.background.diagnostics.DEAD_WEIGHT_RATIO_MIN", "constant", value=100.0),
    Row("rietx.background.diagnostics.ENVELOPE_QUANTILE", "constant", tier=3, value=10.0,
        evidence=("v0.2: low enough to land under the peaks; the 1.28 sigma downward bias at "
                  "10 % (norm.ppf(0.10) = -1.2816, checked) is removed by "
                  "indexing.peaks._debiased_envelope; read by every diagnose() score and on the "
                  "indexing default path; background_envelope's signature default until the "
                  "B14 lift"),
        grounds=("Read on the default path through diagnose(), which auto_background calls, "
                 "and through the indexing peak picker; kept at its v0.2 value (B12, ruled "
                 "2026-10-19). "
                 "Ruling: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received (2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.background.diagnostics.ENVELOPE_WINDOW_DEG", "constant", tier=3, value=3.0,
        evidence=("v0.2: chosen so the low quantile lands on background channels; WP-1018 "
                  "reused it for peak picking; WP-1028 repaired its edges on 7 round-robin "
                  "patterns; also envelope_measured_span's window, and DEAD_LEVEL_WINDOW_DEG is "
                  "it by reference; background_envelope's signature default until the B14 lift"),
        grounds=("Read on the default path through diagnose(), which auto_background calls, "
                 "and through the indexing peak picker; kept at its v0.2 value (B12, ruled "
                 "2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.background.diagnostics.GHOST_ESD_MAX_DEG", "constant", value=0.15),
    Row("rietx.background.diagnostics.GHOST_MATCH_K", "constant", value=3.0),
    Row("rietx.background.diagnostics.GHOST_MIN_PARENTS", "constant", value=5),
    Row("rietx.background.diagnostics.GHOST_N_PARENTS", "constant", value=8),
    Row("rietx.background.diagnostics.GHOST_RATIO_RANGE", "constant", value=(0.005, 0.25)),
    Row("rietx.background.diagnostics.GHOST_RATIO_TOL", "constant", value=2.0),
    Row("rietx.background.diagnostics.GHOST_TOL_DEG", "constant", value=0.15),
    Row("rietx.background.diagnostics.SAMPLING_HEIGHT_FRACTION", "constant", value=0.03),
    Row("rietx.background.diagnostics.SAMPLING_PROMINENCE_SIGMA", "constant", value=5.0),
    Row("rietx.background.diagnostics.STEPS_PER_FWHM_MAX", "constant", tier=2, value=10.0,
        evidence=("McCusker, Von Dreele, Cox, Louer & Scardi (1999) J. Appl. Cryst. 32, 36 section "
                  "2, read in the paper (WP-2004, 2026-12-20): 'There should be at least five "
                  "steps (but generally not more than ten) across the top of each peak' (p. 2 "
                  "of the PDF). The paper sets the band")),
    Row("rietx.background.diagnostics.STEPS_PER_FWHM_MIN", "constant", tier=2, value=5.0,
        evidence=("McCusker, Von Dreele, Cox, Louer & Scardi (1999) J. Appl. Cryst. 32, 36 section "
                  "2, read in the paper (WP-2004, 2026-12-20): 'There should be at least five "
                  "steps (but generally not more than ten) across the top of each peak' (p. 2 "
                  "of the PDF). The paper sets the band")),
    Row("rietx.background.diagnostics._ANODE_MATCH_TOL", "constant", value=0.01),
    Row("rietx.background.diagnostics._DEAD_INTERVAL_DECIMALS", "constant", value=3),
    Row("rietx.background.diagnostics._DEAD_REPAIR_PASSES", "constant", value=6),
    Row("rietx.background.diagnostics._W_LA1", "constant", tier=1, value=1.47638,
        evidence=("physics: tabulated emission wavelength, Bearden (1967) Rev. Mod. Phys. 39, 78 "
                  "(docstring)")),
    Row("rietx.background.models.FIXED_RANGE_SLACK_STEPS", "constant", tier=1, value=1.0,
        evidence=("arithmetic: one curve step is the grid-alignment bound between two scans of one "
                  "nominal range; beyond it the end value would be invented counts")),
    Row("rietx.background.models.FOUR_LN2_NEG", "constant", tier=1, value=-2.772588722239781,
        evidence="arithmetic: exp[-4 ln2 (x/Gamma)^2] has half height at x = Gamma/2"),
    Row("rietx.background.select.ARPLS_DW_FLOOR", "constant", tier=3, value=1.2,
        evidence=("v0.2: the largest lambda whose masked residuals look white; no source for "
                  "1.2; feeds PatternDiagnostics.baseline_lambda, which nothing in src reads, "
                  "and whether BACKGROUND_SMOOTHING_AT_FLEXIBLE_END fires (WP-1931: none of "
                  "the 20 patterns under tests/data falls short of it, FAP.XRA nearest at "
                  "d = 1.26); select_arpls_lambda's signature default until the B14 lift"),
        grounds=("Reached through diagnose(), which auto_background calls on the default path; "
                 "its answer is reported on PatternDiagnostics.baseline_lambda and read by "
                 "nothing (B12, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.background.select.CHEBYSHEV_MAX_ORDER", "constant", tier=3, value=16,
        evidence=("WP-1931/#833: 16 returned as the choice on 11-BM Si640c, LaB6 and FAP.XRA "
                  "while BIC was still falling; harmless there (bias <= 0.7 % of a background "
                  "<= 0.4 % of the peak); reported as BACKGROUND_ORDER_AT_CAP (info); "
                  "select_chebyshev_order's signature default until the B14 lift"),
        grounds=("Caps auto_background(kind='chebyshev')'s order scan, whose whole scan travels "
                 "on BackgroundChoice.selection, and a scan ending at the cap says so (B12, "
                 "ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.background.select.DW_STOP", "constant", tier=3, value=1.8,
        evidence=("the statistic is tier 2 (GSAS-II 5.8.4 GSASIIstrMath.py:4995 reports the same "
                  "d, checked; Durbin & Watson 1950, Hill & Flack 1987, docstring); the 1.8 "
                  "threshold has no source; select_chebyshev_order's signature default until "
                  "the B14 lift"),
        grounds=("Stops auto_background(kind='chebyshev')'s order scan, which travels with "
                 "stopped_by_whiteness on BackgroundChoice.selection (B12, ruled 2026-10-19). "
                 "Ruling: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received (2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.background.select.PEAK_MASK_BASELINE_LAMBDA", "constant", tier=3, value=10000000.0,
        evidence=("no source; arpls's docstring calls 1e6-1e9 typical for ~1e4 points; the "
                  "signature default of peak_mask and select_chebyshev_order until the B14 "
                  "lift; arpls's own lam default and viz.compare's literal are the same 1e7 "
                  "and are not tied to it"),
        grounds=("Sets which channels the Chebyshev order scan scores under "
                 "auto_background(kind='chebyshev') (B12, ruled 2026-10-19). "
                 "Ruling: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received (2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.background.select.PEAK_MASK_SIGMA", "constant", tier=3, value=3.0,
        evidence=("no source for 3 sigma; per Schwarz 1978 the masked BIC is tier 2 as a "
                  "statistic; inline in peak_mask until the B14 lift; diagnose's peak_fraction "
                  "census over the rolling envelope and estimators.auto_lambda's 3 sigma "
                  "overshoot test (caller) are other rules and keep their literals"),
        grounds=("Masks the channels the Chebyshev order scan and the arPLS lambda scan score, "
                 "both reached from auto_background (B12, ruled 2026-10-19). "
                 "Ruling: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received (2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.crystallography.atomic_volume.TABLE_TEMPERATURE", "constant", tier=2, value=298.0,
        evidence=('citation: Hofmann (2002) Acta Cryst. B58, 489, Table 2 quotes its atomic '
                  'volumes at 298 K; used as the temperature the estimate is made at when the '
                  'caller gives none (cli.py:326, solve/chemistry.py:213), which applies no '
                  'expansion')),
    Row("rietx.crystallography.atomic_volume.THERMAL_EXPANSION", "constant", tier=2, value=9.5e-05,
        evidence=('citation: Hofmann (2002) Acta Cryst. B58, 489, section 3, the mean volume '
                  'expansion coefficient 0.95(3)e-4 K^-1 fitted to his CSD sample')),
    Row("rietx.crystallography.atomic_volume.THERMAL_EXPANSION_ESD", "constant", tier=2, value=3e-06,
        evidence=('citation: Hofmann (2002) Acta Cryst. B58, 489, section 3, the mean error on '
                  'THERMAL_EXPANSION, 0.03e-4 K^-1')),
    Row("rietx.crystallography.atomic_volume.VOLUME_RATIO_BOUNDS", "constant", tier=2,
        evidence=("citation: Hofmann (2002) Acta Cryst. B58, 489, section 3: past 25 % either "
                  "way lie 1746 of 182 239 CSD structures (about 1 %; typical scatter 4 %, "
                  "Fig. 1), where he starts calling a structure unusual, not a measured error "
                  "bound. SearchSpec.from_formula reads the upper edge only, as a ceiling for "
                  "every formula (WP-2030, ruled on #1121 2026-10-24): his section 3 (iii) puts "
                  "ionic cells below the estimate, the direction a ceiling tolerates. Checked on "
                  "21 published cells in test_indexing_formula.py: 16 inorganic (NIST SRM "
                  "660c/640c/676a, the IUCr CPD round robin, 11-BM, GSAS-II tutorials, COD) at "
                  "0.375-0.866 and 4 organic at 1.000-1.044 lie under it; HKUST-1, its pore "
                  "contents left out of the formula, reads 2.283 and does not. The lower edge "
                  "sets only Composition.volume_window's lower edge and the manual's quoted band (in_volume_window and the search read the ceiling alone)"),
        value=(0.8, 1.25)),
    Row("rietx.crystallography.atomic_volume.VOLUME_SCATTER", "constant", tier=2, value=0.04,
        evidence=('citation: Hofmann (2002) Acta Cryst. B58, 489, section 3 and Table 1: the '
                  '4.00 % standard deviation of V_obs/V_est for one crystal '
                  '(atomic_volume.py:39)')),
    Row("rietx.crystallography.attenuation._HC_EV_ANGSTROM", "constant", tier=1, value=12398.4198,
        evidence=('physical constant: hc = 12398.4198 eV A (CODATA 2018, h, c and e exact), '
                  'E[eV] = hc / lambda[A]')),
    Row("rietx.crystallography.attenuation._NA_BARN", "constant", tier=1, value=0.602214076,
        evidence=('physical constant: the Avogadro constant 6.02214076e23 mol^-1 (exact in SI '
                  'since 2019) times 1e-24 cm^2 per barn, so mu/rho[cm^2/g] = sigma[barn] x '
                  '0.602214076 / A')),
    Row("rietx.crystallography.cif.CIF_ANGLE_CORRECT_MAX_DEG", "constant", tier=3, value=0.1,
        evidence=("decides correct-and-record against refuse in "
                  "cif._correct_symmetry_angles: a symmetry-fixed angle stored more than "
                  "SYMMETRY_ANGLE_TOL_DEG and at most 0.1 deg from its value is set to it "
                  "and recorded (CIF_CELL_ANGLE_CORRECTED); past 0.1 deg it is left as "
                  "written and ParameterTable refuses. The band is the root CLAUDE.md's "
                  "WP-1028 rule; at its edge the d-spacing consequence is 830 ppm "
                  "(linear, 8.3 ppm per 1e-3 deg; the constant's comment). Cases: a "
                  "synthetic orthorhombic file at beta = 90.002 and at 93.2 "
                  "(tests/test_robustness_external.py::test_the_correction_band_"
                  "separates_a_report_from_a_mis_declaration, which asserts only "
                  "SYMMETRY_ANGLE_TOL_DEG < 0.1 < 3.2) and the wild case WP-1036 found, "
                  "beta = 93.2 under an orthorhombic symbol. The 16 real CIFs on disk (14 "
                  "under tests/data, 2 bundled examples; probe of 2026-11-17) fire none of "
                  "the site or cell codes. Fails on a monoclinic phase with beta = 90.08 "
                  "filed under an orthorhombic symbol: snapped with a record, the 660 ppm "
                  "distortion lost. Dissenter: GSAS-II 5.8.4, which has no band and snaps "
                  "a deviation of any size once the cell refines. The constant predates "
                  "the WP-1066 rename and no record of the alternatives first weighed "
                  "survives (WP-2006 § Inherited, 2026-11-28): this row is the record of "
                  "2026-12-07 and reconstructs none"
                  ". The generality judge (2026-12-07) found the value holds: an angle delta off its value moves d by at most delta/2 in radians, 873 ppm at 0.1 deg for any cell. It sets the line between a recorded repair and a refusal"),
        grounds=("Below the bar a stored angle reads as a refined value quoted by its author, "
                 "and the snap is recorded with both numbers. Above it symbol and angle "
                 "contradict each other, and choosing between them is the caller's, so "
                 "ParameterTable refuses. The number is rietx's own. Approved at its value by "
                 "the maintainer (WP-2006 § Rulings 16)."),
        approved="2026-12-22"),
    Row("rietx.crystallography.cif.CIF_PRINTED_ROUNDING", "constant", tier=1,
        evidence="arithmetic: a number printed to d decimals by rounding to the nearest "
                 "digit stands for every value within half its last digit, ties included "
                 "(computed exactly in decimal, cif._within_printed_rounding); a snap "
                 "inside it is the file's rounding, one past it is still reported "
                 "(tests/test_cif_stated_columns.py, WP-2037)",
        value=0.5),
    Row("rietx.crystallography.cif.CIF_STATED_MULTIPLICITY_SNAP_TOL", "constant", value=0.001),
    Row("rietx.crystallography.cif.DUPLICATE_U_TOLERANCE", "constant", value=0.0002),
    Row("rietx.crystallography.cif.OCCUPANCY_TOLERANCE", "constant", value=0.01),
    Row("rietx.crystallography.dispersion.LINE_DISPERSION_TOL", "constant", value=0.01,
        evidence=("dispersion.resolve shares one |F|^2 across a source's emission lines, so "
                  "f' and f'' come from the primary line, and refuses a line whose f' or "
                  "f'' differs from the primary's by more than 1 % of Z. The constant's "
                  "comment: Cu Ka1 and Ka2 are 20 eV apart and harmless unless an edge "
                  "falls between them, while a modelled Kb sits about 860 eV away. No "
                  "test names the constant (grep of tests/, 2026-11-17). No dataset "
                  "family: the rationale is the Cu line spacing, not a measurement. Its "
                  "failing side is a refusal, so no value moves. Not checked whether any "
                  "program evaluates f' and f'' per line (GSAS-II computes them once per "
                  "histogram wavelength)"
                  ". The generality judge (2026-12-07) called it weak: tests/test_dispersion.py pins a census of 7 refused element-and-anode doublets of 576, Eu and Ho at Cu among them, which this row does not cite, and which of the 7 this constant refuses rather than the edge-interval check is unmeasured. Rerun the census at 0.5 % and 2 % of Z before tiering")),
    Row("rietx.crystallography.dispersion.NEAR_EDGE_EV", "constant", value=50.0,
        evidence=("within 50 eV of an absorption edge dispersion.near_edge flags the "
                  "Cromer-Liberman values, which are still returned, since f'' there is "
                  "the compound's near-edge structure; the caller warns and should prefer "
                  "a measured override. tests/test_dispersion.py::test_near_edge_flags_the_"
                  "xanes_region asserts Zn K + 30 eV is flagged and + 500 eV is not, "
                  "which brackets the value without fixing it. No dataset family. A "
                  "warning only: the values are returned either way. The 50 eV width "
                  "carries no citation in the docstring"
                  ". The generality judge (2026-12-07) found it fails: dispersion.near_edge has no caller under src, so no warning fires on any default path, and docs/docs/theory/intensities.md says such a request is refused, which no code does. Wire a warning with its own code row, or say the constant gates only a helper called by name, before tiering")),
    Row("rietx.crystallography.fragments.COLLINEAR_TOL", "constant", tier=1, value=1e-06,
        evidence=('numerical floor on a Z-matrix reference triple: below a sine of 1e-6 at C the '
                  "dihedral's reference direction is undefined and the line is refused by name; "
                  'at 1e-6 that direction is still good to ~1e-9 rad from a 15-digit template '
                  '(fragments.py:140-145). '
                  'tests/test_fragments.py::test_a_collinear_reference_triple_is_refused_naming_it '
                  'refuses a 180 deg triple and accepts the same triple at 170 deg and with an '
                  'off-line dummy point; ::test_zmatrix_tangent_over_a_collinear_triple_at_180 '
                  'reads it at 0 and 180; to_zmatrix writes an atom within it of its reference '
                  'line at exactly 0 or 180 deg, moving that atom by at most r*1e-6 A (a bound per '
                  'atom, r its distance to its first reference), a numerical floor far below any '
                  'coordinate esd (fragments.py:1002-1006; '
                  'tests/test_fragments.py::test_the_writer_takes_the_best_conditioned_dihedral_reference '
                  'snaps an atom 1e-6 rad off its line and holds every distance of the round trip '
                  'under 5*COLLINEAR_TOL)')),
    Row("rietx.crystallography.fragments.INERTIA_RANK_TOL", "constant", tier=1, value=1e-06,
        evidence=('numerical setting for the inertia rank: an eigenvalue under 1e-6 of the '
                  "largest is a null rotation, i.e. atoms within ~1e-3 of the fragment's size "
                  'from one line (fragments.py:166-171). '
                  'tests/test_fragments.py::test_the_rotation_dof_count_is_the_inertia_rank_with_a_near_linear_tolerance '
                  'holds both arms: CO2 with +-5e-5 A noise keeps 2 rotations, CO2 bent by 1 deg '
                  'has 3')),
    Row("rietx.crystallography.fragments._COINCIDENT_A2", "constant", tier=1, value=1e-20,
        evidence=('numerical floor: a largest inertia eigenvalue under 1e-20 A^2 (atoms within '
                  '1e-10 A of each other) has no rotation axis, so the fragment gets no rotation '
                  'DOF (fragments.py:173-174, 269); '
                  'tests/test_fragments.py::test_the_rotation_dof_count_is_the_inertia_rank_with_a_near_linear_tolerance '
                  'holds a single atom and two coincident atoms at 0')),
    Row("rietx.crystallography.fragments.ZMATRIX_ANGLE_EDGE", "constant", tier=1,
        value=0.00011459155902616463,
        evidence=("arithmetic: a Z-matrix line at 0 or 180 degrees leaves a later line's reference "
                  "triple collinear (sine 0, refused by zmatrix_points below COLLINEAR_TOL); the "
                  "angle whose sine is 2 x COLLINEAR_TOL keeps the sine above that test "
                  "(test_zmatrix_body.py, edge and bounds tests); root inherits "
                  "fragments.COLLINEAR_TOL (tier 1 on main); the factor 2 is a margin over that "
                  "test and moves a bound by at most 1.15e-4 degrees, below any angle esd; "
                  "WP-1814, review of #1665")),
    Row("rietx.crystallography.fragments.ZMATRIX_R_FLOOR", "constant", tier=1, value=1e-06,
        evidence=("arithmetic: zmatrix_points refuses r <= 0, so a refined length's box stops "
                  "above 0, at MARCH_R_MIN's 1e-6 where every placement and tangent is finite "
                  "(test_zmatrix_body.py, edge test); WP-1814, review of #1665")),
    Row("rietx.crystallography.magcif.MOMENT_FORM_AGREEMENT_MU_B", "constant", value=0.02,
        evidence=("unaudited by ruling: Mike retires the constant on PR #1636 (2026-11-23, "
                  "corrected 11:47Z). A number within half a unit of its last printed digit "
                  "reads as the same number (tier 1); a refusal outside that box is tier 3, "
                  "at max(box, stated s.u.) with no floor, for the snap, two forms of one "
                  "moment and a listed copy. Measured (Mike, #1797): 0 of 2447 MAGNDATA "
                  "snapshot files change outcome. WP-1918 builds it and retires this row")),
    Row("rietx.crystallography.magcif._ORBIT_MERGE_TOL", "constant", tier=3, value=0.001,
        evidence=("decides which group a magCIF's positions refine under: _orbit_size counts "
                  "two images closer than 1e-3 in every fractional coordinate as one, so a "
                  "site within half of it of a parent special position takes the parent "
                  "(CIF_MAGNETIC_NUCLEAR_GROUP) and is stored on the position "
                  "(CIF_SITE_TWINS_MERGED); topas.py imports the same count. Measured (Mike, "
                  "#1797, 2447 MAGNDATA snapshot files): in the 106 read under a parent above "
                  "their own group no stated coordinate moves more than 3.1e-5 A; a print-box "
                  "gate in its place falsely refused one of them (entry 0.92, 1/3 printed "
                  "0.33330). Injected case: tests/test_magcif.py::test_a_site_inside_the_"
                  "orbit_merge_counts_as_on_the_parent_position (P m' m' 2 under P m m m, "
                  "z = 0.4 tol merged, 0.6 tol kept). The move onto the position "
                  "(_merge_twins, TWIN_COORD_TOL 5e-4) matches the merge only where two "
                  "images are 2d apart (a mirror, a 2-fold axis, an inversion centre). Off a "
                  "4-fold axis neighbouring images are d apart: probed 2026-11-24, P m m m "
                  "under P 4/m m m with O at (7e-4, 0, 0) reads under the parent unmoved, "
                  "4 images where the file's group gives 2, with only the info code; sent to "
                  "Mike and WP-1918. One family, never inside the band (development data)"),
        grounds=("Rare feature, kept at a value its one family never exercises: it moved "
                 "no MAGNDATA coordinate by more than 3.1e-5 A, and on a mirror the stated "
                 "displacement it erases is reported by name. Dissenter: a refiner "
                 "stating a displacement under 5e-4 off a parent special position, who "
                 "passes nuclear_group='file'. Kept at tier 3 by Mike's ruling on PR #1636 "
                 "(2026-11-23, 11:47Z: the merge 'stays') under #1075; his, not the judge's, "
                 "since it sets the threshold of the parent-group pick (WP-2238)."),
        approved="2026-11-23"),
    Row("rietx.crystallography.magnetic.form_factor.S_MAX_BROWN_3D_4D", "constant", tier=1,
        value=1.5,
        evidence=("source: the upper end of the range Brown fitted the 3d and 4d rows over, "
                  "ITC Vol. C sec. 4.4.5 (2004), p. 461, 'in the range (sin theta)/lambda = 0 to "
                  "1.5'; decides only where a row's values stop being a fit")),
    Row("rietx.crystallography.magnetic.form_factor.S_MAX_BROWN_ACTINIDE", "constant", tier=1,
        value=1.5,
        evidence=("source: Brown, ITC Vol. C sec. 4.4.5 (2004), p. 461, for the actinides 'the "
                  "calculations extend to 1.5'")),
    Row("rietx.crystallography.magnetic.form_factor.S_MAX_BROWN_RARE_EARTH", "constant", tier=1,
        value=1.2,
        evidence=("source: Brown, ITC Vol. C sec. 4.4.5 (2004), p. 461, rare-earth rows fitted "
                  "over 0-0.5 and 0.5-1.2")),
    Row("rietx.crystallography.magnetic.form_factor.TABLE_S_MAX", "constant", tier=3,
        value=6.0,
        evidence=("ours, ruled by the magnetic-path owner on 2026-11-23 (https://github.com/yue-here/rietx/issues/1691#issuecomment-7095775367, (c)): "
                  "the end of every computed curve. Beyond it a free-ion curve is not a "
                  "crystal's form factor anyway (covalency moves the tail past s = 1.5 by "
                  "8-93 %; no measured form factor past s = 1.157), and CW neutrons reach s = 6 "
                  "only at lambda < 0.167 A; past it every row is refused, never extrapolated"),
        grounds=("chosen with margin past any constant-wavelength neutron pattern; a time-of-"
                 "flight bank reaching d < 0.083 A would need it raised, a data change only. "
                 "Ruled by Mike on #1691."),
        approved="2026-11-23"),
    Row("rietx.crystallography.magnetic.form_factor.TABLE_STEP", "constant", tier=1,
        value=0.01,
        evidence=("measured on all 17 tables against the same curves at 0.005 (the ten high-charge 4d "
                  "tables as computed, rietx #1691; the other seven regenerated at 0.005 from the same "
                  "inputs for #1806 round 2, item 6, matching the shipped points to 5.5e-8): a cubic "
                  "spline on this grid errs by <= 3.9e-6 on s = 0-1.5, largest at the first midpoint "
                  "(Mo0 <j0> at s = 0.005, where the not-a-knot end meets a curve even in s; <= 1.6e-6 "
                  "from s = 0.015), and by <= 8.1e-8 beyond, the file's %.7f rounding (also on the "
                  "Mn2+, Gd3+ and U4+ tails); decides only interpolation error, 38 times under the "
                  "curves' own accuracy (HFR vs Dirac-Fock 1.5e-4); "
                  "tests/test_magnetic_form_factor_range.py checks every table's midpoints")),
    Row("rietx.crystallography.magnetic.form_factor.TAIL_BLEND_WIDTH", "constant", tier=3,
        value=0.2,
        evidence=("ours, ruled by the magnetic-path owner on 2026-11-23 (https://github.com/yue-here/rietx/issues/1691#issuecomment-7095775367, (d1)): "
                  "the width over which a Brown row is blended onto its computed tail; the "
                  "largest fit-to-tail gap at s_end on the rows kept is 8.7e-3 (bare Nb <j0> "
                  "at s = 1.5); the blend's value lies between the two, so the width moves a "
                  "value only by a fraction of the gap there"),
        grounds=("a C2 quintic over 0.2 keeps the curve's slope change under the size of "
                 "Brown's own end-of-range residual; no published blend exists to adopt; settled by Claude under the "
                 "magnetic-path owner's ruling on #1691 (#1075)"),
        approved="2026-11-23", approved_by="checked"),
    Row("rietx.crystallography.magnetic.isotropy.CROSS_IRREP_DRAWS", "constant", value=12,
        evidence=("back to Mike, unaudited: he ruled tier 3 on PR #1636 (2026-11-23), and "
                  "the judge (2026-11-24) called it weak and an action's threshold: "
                  "solve_magnetic calls analyse with no draws= (strategy/magnetic.py:2374) and "
                  "refines only each class's smallest member, so a false join drops a candidate "
                  "and the caller cannot change the count; and nothing on disk runs the known "
                  "answer at 3 draws. Measured: "
                  "of the cubic pairs 3 draws called equivalent, 8 % were refuted within 12 "
                  "draws, against 0.2 % at 12 (six synthetic cubic sets); case that reaches "
                  "it: "
                  "tests/test_magnetic_isotropy.py::test_the_cubic_known_answer_has_four_classes_at_the_default_draws "
                  "(P n -3 m:1, four classes at 12 draws, two at 3). Synthetic cubic sets "
                  "only; untested beyond")),
    Row("rietx.crystallography.magnetic.isotropy.DEFAULT_CELL_SCALE", "constant", value=5.0),
    Row("rietx.crystallography.magnetic.isotropy.DUAL_AFTER_RESTART", "constant", value=1),
    Row("rietx.crystallography.magnetic.isotropy.FARKAS_FLOOR", "constant", tier=1, value=1e-12,
        evidence=('accept floor of a Farkas certificate: a draw is certified only when the '
                  "projected dual's optimum is at least 1e-12, else the restarts decide it; "
                  'every issued certificate is then checked exactly (isotropy.py:270-280). '
                  'Measured: accepted optima 6.4e-10 to 2.0e-5, failures -3.0e-6 and below. '
                  'tests/test_magnetic_isotropy.py::test_the_synthetic_certificate_brackets_the_known_distance '
                  '(a boundary point at |raw| <= 1e-15 sits under the floor and is not '
                  'certified), '
                  '::test_a_stored_known_answer_witness_reverifies_from_its_literals, '
                  '::test_the_quote_target_is_never_below_the_accept_floor')),
    Row("rietx.crystallography.magnetic.isotropy.FARKAS_QUOTE", "constant", tier=1, value=1e-10,
        evidence=('numerical setting: a quoted certificate is moved inside the PSD cone to a '
                  'projected ratio of at least 1e-10, so the exact check cannot go either way '
                  'between machines on a point on the boundary (ratios -4e-16 to 2e-16 there); '
                  'two decades above FARKAS_FLOOR, three over the measured 3.4e-14 rounding '
                  'bound (isotropy.py:282-290). '
                  'tests/test_magnetic_isotropy.py::test_a_separation_proved_on_one_copy_appears_on_the_other '
                  'asserts exact, ratio >= FARKAS_QUOTE and rounding bound < 1e-13; '
                  '::test_the_quote_target_is_never_below_the_accept_floor holds both arms')),
    Row("rietx.crystallography.magnetic.isotropy.INTENSITY_RTOL", "constant", value=1e-09),
    Row("rietx.crystallography.magnetic.isotropy.AMPLITUDE_RANK_FLOOR", "constant", tier=3,
        value=1e-07,
        evidence=("a relative singular-value floor that decides a rank: solve_magnetic's ΔBIC k, "
                  "the joint rank of the moment rows a trial leaves free, and "
                  "determinable_amplitudes' per-site count. Measured gap: on the eight solve "
                  "fixtures (synthetic P n m a one- and two-site, P 4/m m m at k = 0 and "
                  "(0 0 1/2), R-3m, and the HB-2A Cr2WO6 4 K and 150 K and BT-1 LaMnO3 50 K "
                  "patterns) the smallest kept value is 2.4e-2 and the largest dropped 1.3e-15; "
                  "over a census of MAGNDATA's commensurate classes as rietx builds them (a "
                  "structure-factor Gram instrument) kept >= 1.8e-5 and dropped <= 5.7e-16; P b a "
                  "m 12.64 at k = (1/2 1/2 1/2) kept >= 9.0e-2 (tests/test_magnetic_solve.py::"
                  "test_the_dbic_charges_the_joint_rank_where_the_sites_overlap). It can decide: "
                  "442 single-site k = 0 split-orbit records sit near it (kept 1.2e-7, dropped "
                  "1.9e-8) and are refused at compile today. Untested beyond CW neutron to "
                  "d = 1.5 A"),
        grounds=("rietx's own floor, no published value to cite; where measured the kept values "
                 "sit >= 2.2 decades above it and the dropped >= 7.9 decades below. Revisit the "
                 "date if the split-orbit records refused at compile today become solve trials. "
                 "Ruled by Mike on PR #2273."),
        approved="2026-12-15"),
    Row("rietx.crystallography.magnetic.isotropy.ISOMETRY_RESIDUAL", "constant", tier=1, value=1e-12,
        evidence=('numerical setting, one bound for two certificates (isometry and span '
                  'containment): residuals and orthogonality deviations at most 1e-12 accept; '
                  'measured accepted residuals 9.8e-16 to 2.9e-14, while a non-isometric pair '
                  'has no intertwiner (smallest relative singular value >= 7e-2), so the bound '
                  'fences round-off and separates nothing measured (isotropy.py:240-268). '
                  'tests/test_magnetic_isotropy.py::test_the_rank_one_copies_of_each_known_answer_irrep_are_isometric '
                  '(positive arm), ::test_a_singular_or_absent_intertwiner_is_no_isometry '
                  '(negative arm, residual > 0.5), '
                  '::test_an_isometry_is_found_in_a_multi_dimensional_intertwiner_space_and_up_to_scale')),
    Row("rietx.crystallography.magnetic.isotropy.KERNEL_AMPLITUDE_RATIO", "constant", tier=1, value=1.0,
        evidence=('numerical guard of a Farkas certificate on the full float stack: issued only '
                  'when the kernel may carry at least as much amplitude as the live directions '
                  '(rho_max >= 1), which at the quoted 1e-10 margin bounds the kernel residual '
                  'at 2.4e-12 (isotropy.py:270-285); measured rho_max 14.9 to 143 on 20 kernel '
                  'certificates. '
                  'tests/test_magnetic_isotropy.py::test_the_full_stack_guard_refuses_a_kernel_the_quoted_margin_cannot_cover '
                  'holds the refusing arm (rho ~ 0.03) and the issuing arm')),
    Row("rietx.crystallography.magnetic.isotropy.TRANSFER_FLOAT_STACK", "constant", value=1e-08),
    Row("rietx.crystallography.magnetic.isotropy.WITHIN_IRREP_DRAWS", "constant", value=3,
        evidence=("unaudited until its case lands: Mike rules tier 3 on PR #1636 "
                  "(2026-11-23), with one case owed, since no case on disk makes 3 and 12 "
                  "draws differ (pairs at 3 run in tests/test_magnetic_isotropy.py) (generality.md: a guard no ordinary fit reaches is recorded kept "
                  "on an injected case). Measured: on the P n -3 m:1 known answer, 3 and 12 "
                  "draws give the same 4 classes and 24 within-irrep verdicts. The owed case "
                  "(a set where 3 draws join two directions of one irrep and 12 separate "
                  "them, or evidence none can be built) is in #1797 and WP-1918")),
    Row("rietx.crystallography.magnetic.isotropy._CLOSURE_LIMIT", "constant", value=4096),
    Row("rietx.crystallography.magnetic.isotropy._PROBE_DRAWS", "constant", tier=1, value=3,
        evidence=("probability: a false DISTORTION_CHILD_LARGER needs every draw to keep an accidental "
                  "operation; one draw did in 3 of 320 calls at the shipped 50x (perovskite, Gamma/X/M/R, "
                  "seeds 0-79), and a genuine one keeps it on every draw; the first draw is the one an "
                  "answered call uses; tests/test_distortion_candidates.py::test_the_probe_seed_decides_no_child "
                  "bounds it at 3 (seeds 142 and 194 at R, 41 at M answer as seed 1419), "
                  "tests/test_distortion_candidates.py::test_one_unlucky_draw_does_not_refuse_a_child "
                  "its positive arm (the same seeds refuse at 1)")),
    Row("rietx.crystallography.magnetic.isotropy._PROBE_RMS", "constant", tier=1, value=0.05,
        evidence=("numerical scale, 50x _PROBE_SYMPREC: the operation check fixes an answered child's group, and "
                  "tests/test_distortion_candidates.py::test_the_probe_tolerance_and_scale_decide_no_child bounds the refusal record (0.01 and "
                  "0.2 A: the same children at Gamma, R, X and M, no false DISTORTION_CHILD_LARGER)")),
    Row("rietx.crystallography.magnetic.isotropy._PROBE_SEED", "constant", tier="invariant", value=1419,
        evidence=("answer-invariant: tests/test_distortion_candidates.py::test_the_probe_seed_decides_no_child (seeds 1 and 2026, two whose "
                  "first draw keeps an accidental operation at R, and one whose first draw does at M) asserts the same child "
                  "groups, (P, p) and child atoms at Gamma, R, X and M")),
    Row("rietx.crystallography.magnetic.isotropy._PROBE_SYMPREC", "constant", tier=1, value=0.001,
        evidence=("numerical tolerance: the operation check fixes an answered child's group, and "
                  "tests/test_distortion_candidates.py::test_the_probe_tolerance_and_scale_decide_no_child bounds the refusal record (1e-6: the "
                  "same children at Gamma, R, X and M, no false DISTORTION_CHILD_LARGER); "
                  "tests/test_distortion_candidates.py::test_a_tolerance_at_the_probe_scale_finds_extra_operations its positive arm")),
    Row("rietx.crystallography.magnetic.isotropy._SPAN_GAP", "constant", value=(1e-12, 1e-06)),
    Row("rietx.crystallography.magnetic.moments.MOMENT_DIRECTION_SUPPORT", "constant", tier=3, value=1e-06,
        evidence=("a direction's response to the MOMENT_PROBE_ANGLE_RAD turn relative to the "
                  "modulus's is ~1e-15 on the synthetic cubic collinear structure and ~1 on "
                  "Cr2WO6 4 K (HB-2A); the cut sits between them. Cases that reach it: the "
                  "ratio tests in tests/test_magnetic.py (below the cut at a 1e-6 step, above "
                  "1e3 x the cut at the probe angle) and "
                  "tests/test_stationary_moment_angle.py. Cr2WO6 4 K plus synthetic cubic and "
                  "two-site Pnma sets; untested beyond, and a pseudo-symmetric cell could "
                  "fall between the measured values. Its Jacobian reader (#1404) compares an "
                  "angle's exact column with the largest modulus column of the sites it "
                  "reaches, a continuous ratio rather than a probe response (no gap at the cut: "
                  "about 1.5 x the angle off a symmetric direction on the frame fixture), and "
                  "takes the forward difference for that column at or below it. Cases that "
                  "reach it: tests/test_moment_angle_floor.py and "
                  "tests/test_moment_jacobian.py::test_an_angle_column_on_the_floor_takes_the_forward_difference"),
        grounds=("Rare feature, kept at the value its one real family and the synthetic sets "
                 "bracket: it sets which moment angles a stage frees, and every esd "
                 "correlated with them, and it sets which angle Jacobian columns are exact "
                 "(a column on the floor takes the forward difference, so a start on a "
                 "symmetry-fixed direction can still move off it). No dissenter found. Kept at tier 3 by Mike's ruling "
                 "on PR #1636 (2026-11-23) under #1075; his, not the judge's, since it sets "
                 "the threshold of the moment-angle hold, an automatic action (WP-2238)."),
        approved="2026-11-23"),
    Row("rietx.crystallography.magnetic.moments.SEED_TILT", "constant", tier=3, value=0.02,
        evidence=("WP-1418: on 20 simulated MAGNDATA structures 0.15 lost 2 exact recoveries "
                  "and 0.02 none. Case that reaches it: the slow test in "
                  "tests/test_magnetic_solve.py that sets the tilt to 0, where the second "
                  "component stays at 0; tests/test_magnetic_supercell.py pins the geometry "
                  "(tan theta = SEED_TILT). It also seeds the moments magnetic_supercell "
                  "builds, as a starting point the next fit refines. One simulated family; "
                  "untested beyond. The alias strategy.magnetic.SOLVE_SEED_TILT keeps its own "
                  "row"),
        grounds=("Rare feature, kept at the measured value: which local minimum a magnetic "
                 "solve lands in (2 of 20 lost at 0.15), and where a built supercell's "
                 "moments start. No dissenter found. Tier 3 ruled by Mike on PR #1636 "
                 "(2026-11-23) under #1075."),
        approved="2026-11-24", approved_by="checked"),
    Row("rietx.crystallography.magnetic.operators.N_MAGNETIC_SPACE_GROUPS", "constant", tier=2, value=1651,
        evidence=('published count: Litvin (2013) Magnetic Group Tables, IUCr, the 1651 magnetic '
                  'space groups in UNI numbering; '
                  'tests/test_magnetic_operators.py::test_identification_round_trips_for_every_database_entry '
                  'and ::test_every_group_closes_and_splits_into_the_two_magcif_loops iterate '
                  "1..1651 over spglib's database")),
    Row("rietx.crystallography.magnetic.operators._MAX_CODE", "constant", tier=1, value=4611686018427387904,
        evidence=('arithmetic: _closure_gap packs each product into an int64 mixed-radix code '
                  'and takes the exact pairwise loop instead once the largest code could reach '
                  "2^62, a factor of two under int64's 2^63, so the vectorised form never "
                  'overflows; both forms compute the same closure check '
                  '(operators.py:1393-1432); every crystallographic case is ~1e9')),
    Row("rietx.crystallography.magnetic.p1._WRAP_TOL", "constant", tier=1, value=1e-12,
        evidence=('arithmetic: after x % 1.0 a coordinate within 1e-12 of 1 is the lattice point '
                  '0 (-1e-17 % 1.0 is 1.0 in floating point, outside [0, 1)); the two values '
                  'name one point to 1e-12 of an edge, eight orders under SITE_TOL (p1.py:68-83)')),
    Row("rietx.crystallography.magnetic.scattering.INVARIANCE_MOMENT_TOL", "constant", value=0.001,
        evidence=("back to Mike, unaudited: he ruled tier 3 on PR #1636 (2026-11-23), and "
                  "the judge (2026-11-24) called it weak: Mike's own FYI is a dissent, since an "
                  "honest 2-decimal pair (gap 0.01) reads as a magCIF and is refused as "
                  "explicit copies, and this bar does not follow the printed-digit convention "
                  "the reader rows are moving to; the boundary case is not on disk. Measured: "
                  "1e-3 x max(1, |m|): fires on 0 of 2447 MAGNDATA files (Mike, #1797), since "
                  "a magCIF lists one atom per orbit and the reader drops a listed copy "
                  "before this check; it acts only where the phase's group lacks the "
                  "operation relating two listed atoms (explicit copies from FullProf, TOPAS, "
                  "a hand-built Phase or a P 1 supercell). Injected case: "
                  "tests/test_magnetic_group_symmetry.py::test_explicit_copies_the_group_does_not_relate_are_refused "
                  "(6 mu_B, far past the bar); a boundary case (a P -1 pair in P 1, |m| 3.16, "
                  "passes at 0.002 and is refused at 0.01) is in #1797. Synthetic pairs; "
                  "untested beyond")),
    Row("rietx.crystallography.magnetic.scattering.INVARIANCE_POS_TOL", "constant", value=0.001,
        evidence=("back to Mike, unaudited: he ruled tier 3 on PR #1636 (2026-11-23), and "
                  "the judge (2026-11-24) called it weak: on hexagonal axes an operation such "
                  "as (-y, x-y, z) adds two roundings in one coordinate, so an honest 3-decimal "
                  "pair can be 1.5e-3 apart and refused, and the refusal names no nearest atom; "
                  "the boundary case is not on disk. Measured: "
                  "two related atoms listed separately and printed to three decimals pass, "
                  "their images differing by at most 1e-3; at two decimals they do not. Fires "
                  "on 0 of 2447 MAGNDATA files for the reason INVARIANCE_MOMENT_TOL's row "
                  "gives, so MAGNDATA's print precision is not evidence for it. Injected "
                  "cases: "
                  "tests/test_magnetic_group_symmetry.py::test_mnf2_with_its_group_at_a_shifted_origin_is_refused "
                  "and the origin-choice test, far past the bar; a boundary case (a P 1 pair, "
                  "a = 4 A, 9e-4 passes, 1.1e-3 refused) is in #1797. Synthetic pairs; "
                  "untested beyond")),
    Row("rietx.crystallography.magnetic.scattering.METRIC_TOL", "constant", value=0.001),
    Row("rietx.crystallography.magnetic.scattering.P_MAGNETIC_FM", "constant", tier=1, value=2.695,
        evidence=('physical constant: p = gamma r_0 / 2 = 0.2695e-12 cm = 2.695 fm, the magnetic '
                  "scattering length of one Bohr magneton (gamma = 1.913 the neutron's moment in "
                  'nuclear magnetons, r_0 = 2.818 fm the classical electron radius, CODATA), in '
                  'the unit of the Sears table (scattering.py:70-76); tests/test_magnetic.py '
                  'pins the magnetic-to-nuclear scale')),
    Row("rietx.crystallography.magnetic.supercell.CHILD_SITE_TOL", "constant", value=0.0001,
        evidence=("an alias, CHILD_SITE_TOL = SITE_TOL, with no free factor: the child "
                  "positions are the parent's pushed through an exact rational transform. "
                  "Takes symmetry.SITE_TOL's tier when that row is given one (Mike on PR "
                  "#1636, 2026-11-23: not tier 3 on its own)")),
    Row("rietx.crystallography.metric.COSINE_SNAP", "constant", tier=1, value=1e-12,
        evidence=("numerical floor: P^T.G.P puts a symmetry-forced cosine within ~2e-16 of 0 or +-1/2 "
                  "(hexagonal gamma 119.99999999999999 unsnapped); 1e-12 on a cosine is 6e-11 deg at 90, "
                  "far below any refined departure. The literal main's _child_cell_parameters already "
                  "used. test_the_cosine_snap_removes_round_off_and_nothing_physical")),
    Row("rietx.crystallography.metric.METRIC_ROUNDOFF", "constant", tier=1, value=1e-12,
        evidence=("numerical round-off bound: max |R^T G R - G|_ij / sqrt(G_ii G_jj) over a group's "
                  "rotations below which a stated cell is left as stated and above which "
                  "isotropy.structure_factors refuses a lattice. Measured: compatible_cell over every "
                  "tabulated setting and the cells read_stated_cell returns sit at most 7.1e-16 (564 settings) and "
                  "1.7e-14 (read cells) from invariance; the first absence count to move on a drifted long cell (P n m a, P 6_3/m m c, P 4/m m m with a 30 A axis, "
                  "reading bypassed) needs 1.7e-9 to 2.0e-9 per element (counts unchanged to 6e-10). "
                  "test_the_round_off_bound_clears_rietxs_lattices_and_no_count_moves_under_it")),
    Row("rietx.crystallography.neutron.NEUTRON_LAMBDA_EV_ANGSTROM", "constant", tier=1, value=0.286014,
        evidence=('physical constant: lambda = h / sqrt(2 m_n E) = 0.286014 A eV^0.5 / sqrt(E) '
                  'with CODATA 2018 h, m_n and e (neutron.py:93); tests/test_neutron_cw.py')),
    Row("rietx.crystallography.neutron.SIGMA_ABS_REFERENCE_WAVELENGTH", "constant", tier=2, value=1.798,
        evidence=('citation: Sears (1992) Neutron News 3(3), 26 quotes absorption cross-sections '
                  'for neutrons at 2200 m/s, which is 1.798 A by lambda = h / (m_n v); '
                  'tests/test_neutron_cw.py scales the 1/v absorption from it')),
    Row("rietx.crystallography.representation.distortion.DISTORTION_SEED", "constant",
        tier="invariant", value=0.01,
        evidence=("answer-invariant by measured margin (WP-1419): the act is physics (chi2 is even "
                  "in the amplitude vector, so every non-identity column is exactly zero at A = 0, "
                  "#286 2026-09-16, Perez-Mato 2010 sec. 7); the magnitude 0.003/0.01/0.03 A gives "
                  "converged amplitudes within 0.01 esd of each other on synthetic NaTaO3 P4/mbm "
                  "and LaMnO3 Pnma, two perovskites, untested beyond them; tests/"
                  "test_displacive_statement.py::test_the_seed_magnitude_does_not_move_the_answer")),
    Row("rietx.crystallography.representation.distortion._POSITION_TOL", "constant", tier=1, value=1e-06,
        evidence=("numerical round-off bound on fractions: two parent or child fractions this "
                  "close are one position (_wrap, _is_lattice, the co-site check, the "
                  "window of parent images inside the child cell), and an operation matrix this close to integers keeps "
                  "the child lattice; each compares generated or snapped positions and exact "
                  "matrices, which differ from the exact value by round-off (the #1998 review's "
                  "reading of the numerical-floor clause). The residual bound in A is "
                  "_RESIDUAL_TOL")),
    Row("rietx.crystallography.representation.distortion._PROBE_AMPLITUDE", "constant", value=0.05),
    Row("rietx.crystallography.representation.distortion._PROBE_SYMPREC", "constant", value=0.001),
    Row("rietx.crystallography.representation.distortion._RANK_TOL", "constant", value=1e-08),
    Row("rietx.crystallography.representation.distortion._RESIDUAL_TOL", "constant", tier=1, value=1e-06,
        evidence=("numerical round-off bound in A: a paired displacement field the child's own "
                  "modes reach leaves a residual of 4e-16 to 6e-15 A (WO3 P2_1/n, LaMnO3 Pnma, the "
                  "hand chains) and up to 5e-14 A on the skewed child cells, against 6.6 to 7.5 A "
                  "where the pairing broke the stated group; above it mode_amplitudes and displacive_statement "
                  "refuse with CHILD_FIELD_UNREACHED (tests/test_mode_pairing.py). fitted_reading "
                  "takes two lengths this close as equal when it looks for tied images and "
                  "pairings (a pairing's total to this much an atom), and checks its rebuilt field "
                  "to it. Over eight synthetic children on 118 multiples of their amplitudes each, "
                  "the two nearest images of an atom differ by at most 9e-15 A or by at least "
                  "0.014 A, and a rebuilt field misses by at most 6.3e-15 A or by at least 0.027 A. "
                  "It is a round-off bound and not an esd: images 1e-5 A apart are ranked, however "
                  "large the atom's esd. Split from "
                  "_POSITION_TOL, a fraction, so a retune of one does not move the other")),
    Row("rietx.crystallography.representation.incommensurate.DELTA_GRID", "constant", tier=1, value=24,
        evidence=('a numerical setting measured against a finer grid: the internal translations of a (3+1)D operation are multiples of 1/2, 1/3, 1/4 and 1/6 (the commensurate part of q takes components 0, 1/2, 1/3, 2/3), and the M.v cross terms of centred and screw operations are not derived to stay on the grid; tests/test_incommensurate_irreps.py::test_the_isotropy_search_finds_the_same_groups_on_a_finer_delta_grid runs isotropy_superspace_groups at 24 and at 72 (which holds the cross products 1/3*1/3 and 1/3*1/6) over P n m a (0,0,g) and (0,g,0), P 63/m m c (0,0,g) and (1/3,1/3,g), C m c a, I 41/a m d, R -3 m, F d -3 m and P 31 2 1 (all (0,0,g) unless stated) and asserts the same groups irrep by irrep, with a positive arm (a grid of 4 finds different groups), so the 1/24 search lost no group on those lines (those cases only, at one lambda)')),
    Row("rietx.crystallography.representation.incommensurate.LINE_ATOL", "constant", tier=1, value=1e-08,
        evidence=("numerical floor: the relative rank cut of `_null` (rcond kind), s > tol*max(1, s[0]); measured and asserted: tests/test_incommensurate_irreps.py::test_line_atol_sits_in_a_gap_of_the_relative_singular_values records the relative singular values _null cuts over the isotropy groups of every irrep of P n m a at (0,0,g) and P m -3 m at (g,g,g) (344 580 values): largest dropped 7e-15, smallest kept 6.5e-2, so any tolerance from 1e-13 to 1e-2 returns the same subspaces there; 1e-8 sits inside 12 empty orders of magnitude (those cases only, not other lines). A second lambda near a rational does not move it, and cannot: lambda reaches those matrices only through exp(2 pi i lambda d.v), a character of G_k that cancels against D(g)'s factor-system phase on the epsilon=+1 operations and is one common internal-origin phase on the epsilon=-1 ones, so the singular values are lambda-free to rounding. Measured over the nine DELTA_GRID lines at lambda = 1/2, 1/3, 1/4 and each +-1e-10, +-1e-8, +-1e-6, beside 1/sqrt7 and 1/sqrt5 (207 runs, 41 359 566 values): largest dropped 9.2e-15, smallest kept 6.54e-2, none in [1e-14, 6.5e-2), the same groups at every lambda. Positive arm, tests/test_incommensurate_irreps.py::test_line_atol_gap_does_not_move_with_lambda_near_a_rational: an uncancelled phase eps (irreps at lambda, k.v at lambda+eps) puts values between pi*eps/4 and pi*eps in front of _null; eps <= 5e-9 is cut and the groups stand, eps >= 1e-8 is kept and the search finds no group, so 1e-8 tolerates a phase error of ~3e-9 and none arises (on P n m a (0,0,g), (0,g,0) and P 31 2 1 (0,0,g); the test fails at a tolerance of 1e-10 or 1e-6)")),
    Row("rietx.crystallography.representation.irreps.IRREP_ATOL", "constant", tier=1, value=1e-08,
        evidence=('numerical setting for the irrep identity, unitarity, irreducibility and '
                  'character checks (irreps.py:186-190); '
                  'tests/test_magnetic_irreps.py::test_burnside_and_character_orthonormality_over_all_230_space_groups '
                  'builds the small irreps of every group at the zone-boundary and '
                  'denominator-3/4/6 k sets, so every check at 1e-8 passes there, and asserts '
                  'the worst character orthonormality under 1e-10, two orders inside it')),
    Row("rietx.crystallography.representation.irreps.K_FLOAT_TOL", "constant", value=1e-09),
    Row("rietx.crystallography.representation.irreps.K_MAX_DENOMINATOR", "constant", tier=3, value=64,
        evidence=("over MAGNDATA's 2278 commensurate entries the largest k denominator is 8. "
                  "Injected cases: "
                  "tests/test_magnetic_irreps.py::test_an_incommensurate_k_is_refused_by_name "
                  "(a float 0.3123 at as_kvector), "
                  "tests/test_satellites.py::test_a_generator_that_returns_an_unusable_k_is_refused "
                  "(an exact 1/97 on the satellite rung), "
                  "tests/test_indexing_kvector.py::test_the_denominator_is_required_and_bounded "
                  "(a grid denominator of 65); "
                  "tests/test_incommensurate_irreps.py::test_door_refusals pins the value. "
                  "MAGNDATA only; untested beyond"),
        grounds=("A refusal only, and one step fixes the input: 1/96 is refused on the "
                 "satellite rung and in the k grid whatever its form, and only as_kvector "
                 "admits it exactly, as a Fraction; the float refusal says to pass one. No "
                 "dissenter found. Tier 3 ruled by Mike on PR #1636 (2026-11-23) under #1075; "
                 "a refusal threshold's approval is the maintainer's (Mike, #1636, "
                 "2026-12-17), the generality judge's check of 2026-11-24 its evidence. "
                 "Ruled by Mike on PR #2335."),
        approved="2026-12-17"),
    Row("rietx.crystallography.representation.irreps._H", "constant", tier=1, value=0.5,
        evidence=('arithmetic: the exact rational Fraction(1, 2) used to write the '
                  'primitive-basis tables (irreps.py:333)')),
    Row("rietx.crystallography.representation.irreps._SEEDS", "constant", value=(0, 1, 2, 3, 4, 5, 6, 7)),
    Row("rietx.crystallography.representation.irreps._T", "constant", tier=1, value=0.3333333333333333,
        evidence='arithmetic: the exact rational Fraction(1, 3), same tables (irreps.py:334)'),
    Row("rietx.crystallography.representation.irreps._TT", "constant", tier=1, value=0.6666666666666666,
        evidence='arithmetic: the exact rational Fraction(2, 3), same tables (irreps.py:335)'),
    Row("rietx.crystallography.representation.irreps._ZERO", "constant", tier=1, value=0.0,
        evidence='arithmetic: the exact rational Fraction(0) (irreps.py:206)'),
    Row("rietx.crystallography.representation.modes.MODE_ATOL", "constant", value=1e-09),
    Row("rietx.crystallography.representation.modes.POSITION_ATOL", "constant", value=1e-06),
    Row("rietx.crystallography.representation.order_parameter.ISOTROPY_ATOL", "constant", value=1e-08),
    Row("rietx.crystallography.representation.subgroups.MAX_INDEX", "constant", tier=1, value=4,
        evidence=("theory: every maximal subgroup of a space group not isomorphic to it has index 2, 3 "
                  "or 4 (Wondratschek 2011, ITA A1 Lemma 1.2.8.2.2), so index <= 4 is the complete "
                  "non-isomorphic list; tests/test_subgroups.py sweeps all 230 types there")),
    Row("rietx.crystallography.representation.subgroups._PROBE_SYMPREC", "constant", tier="invariant",
        value=1e-05,
        evidence=("answer-invariant: spglib only names the probe's group; P^-1 H P is then checked "
                  "against the named setting exactly, in Fraction arithmetic, and a mismatch raises. "
                  "tests/test_subgroups.py::test_the_probe_tolerance_decides_no_subgroup holds 1e-3 to "
                  "the same lists, (P, p) included, on P3_1 12, Fddd and Pm-3m")),
    Row("rietx.crystallography.representation.subgroups._FLOAT_DENOMINATOR_MAX", "constant", tier=1,
        value=48,
        evidence=("arithmetic: gemmi's operation translations are multiples of 1/Op.DEN = 1/24, and "
                  "an origin shift or cell entry of a subgroup is at most half of one, so every "
                  "ratio a user types from ITA has a denominator dividing 48; "
                  "tests/test_subgroups.py::test_a_float_origin_is_snapped_to_the_ratio_it_stands_for")),
    Row("rietx.crystallography.representation.subgroups._FLOAT_SNAP_TOL", "constant", tier="invariant",
        value=1e-09,
        evidence=("answer-invariant: a float within 1e-9 of a ratio with denominator <= 48 is that "
                  "ratio to double precision (their spacing is 1/48^2 = 4e-4, float error 1e-16), so "
                  "any tolerance between those gives the same accepted values; a farther float is "
                  "refused, never snapped")),
    Row("rietx.crystallography.representation.subgroups._PROBE_DENOMINATOR_FLOOR", "constant", tier=1,
        value=48,
        evidence=("arithmetic: as _FLOAT_DENOMINATOR_MAX, the denominator of a (P, p) over a "
                  "t-subgroup (index <= 4) divides 48; the 230-type sweep in tests/test_subgroups.py "
                  "standardises every one exactly; rietx.crystallography.magnetic.isotropy."
                  "_standard_child bounds its setting the same way, as max(48, 12 * index), so 48 "
                  "binds only at index <= 4, the range that evidence covers; "
                  "tests/test_distortion_candidates.py::"
                  "test_the_child_setting_is_read_by_the_subgroups_standardiser pins that the "
                  "child's setting goes through the same standardiser; "
                  "rietx.crystallography.representation.subgroups._spglib_letters rounds spglib's "
                  "transformation matrix and origin shift for a Hall setting to a denominator of at "
                  "most 48, the floor alone, and tests/test_subgroups.py::"
                  "test_the_letters_follow_spglibs_frame_and_not_the_input_order reaches it in the "
                  "17 settings whose frame permutes letters")),
    Row("rietx.crystallography.representation.subgroups._PROBE_DENOMINATOR_PER_INDEX", "constant",
        tier="invariant", value=12,
        evidence=("answer-invariant: the bound only recovers the rational spglib's float stands for, "
                  "and the exact Fraction check then accepts it or raises; a larger factor costs "
                  "nothing and changes no accepted (P, p). tests/test_subgroups.py::"
                  "test_an_isomorphic_series_standardises_past_the_floor_of_the_denominator_bound")),
    Row("rietx.crystallography.representation.subgroups._WYCKOFF_GRID", "constant", tier=1,
        value=24,
        evidence=("theory and measurement: every fixed coordinate of a special position in an ITA "
                  "setting is a multiple of 1/24 (eighths of the d-glide groups, twelfths of the "
                  "hexagonal ones), so the 1/24 grid meets every position; the grid only seeds "
                  "orbits, which an exact test joins. tests/test_subgroups.py counts 1731 over the "
                  "230 types and the same positions in all 530 Hall settings. Supporting evidence, "
                  "not asserted by a test: a 1/48 grid gave the same 1731, letter by letter "
                  "(2026-10-30)")),
    Row("rietx.crystallography.representation.subgroups._GENERIC_VALUES", "constant",
        tier="invariant", value=(0.13577799801783944, 0.2675222112537019, 0.4111874386653582),
        evidence=("answer-invariant: any free-parameter values off the special ones give the same "
                  "orbit splitting; _Table.generic checks that the point's site symmetry is the "
                  "position's own and raises otherwise, so a value that hit a special position "
                  "could only raise, never mislabel")),
    Row("rietx.crystallography.riding.RIDING_MIN_SEPARATION", "constant", tier=1, value=1e-06,
        evidence=('degenerate-geometry floor: an H closer than 1e-6 A to its parent has no '
                  'direction to ride along and is refused by name (riding.py:49-50, 112-116); '
                  'six orders under an X-H bond; '
                  'tests/test_riding_h.py::test_an_unknown_label_and_an_h_on_its_parent_are_refused_by_name')),
    Row("rietx.crystallography.rotation.SERIES_THRESHOLD", "constant", tier=1, value=0.25,
        evidence=('numerical setting: below 0.25 rad A, B and C take their series, where the '
                  "first omitted term is < 1e-16 relative and C's closed form above it is good "
                  'to ~1e-14 (rotation.py:82-86); '
                  'tests/test_rotation.py::test_coefficients_match_a_60_digit_series_on_both_sides_of_the_threshold '
                  'holds A and B to 1e-15 and C to 1.5e-14 relative from 1e-9 to 1 rad and at '
                  'the threshold +-1e-15; '
                  '::test_jacobian_near_zero_and_across_the_series_threshold')),
    Row("rietx.crystallography.rotation.UNIT_TOLERANCE", "constant", tier=1, value=1e-09,
        evidence=('numerical setting: a quaternion norm or R^T R off unity by more than 1e-9 is '
                  'refused as no rotation; a stored 15-digit record is within ~1e-15 '
                  '(rotation.py:88-91); '
                  'tests/test_rotation.py::test_a_quaternion_the_unit_check_passes_gives_a_matrix_the_matrix_check_passes '
                  '(9e-10 accepted both ways, 2 x the tolerance refused), '
                  '::test_wrong_objects_are_refused')),
    Row("rietx.crystallography.rotation._A_SERIES", "constant", tier=1, value=(1.0, -0.16666666666666666, 0.008333333333333333, -0.0001984126984126984, 2.7557319223985893e-06, -2.505210838544172e-08),
        evidence=('arithmetic: the Maclaurin coefficients of A = sum (-1)^k t^2k/(2k+1)! through '
                  't^10, written as exact reciprocals of factorials (rotation.py:93-98); '
                  'tests/test_rotation.py::test_coefficients_match_a_60_digit_series_on_both_sides_of_the_threshold '
                  'checks the series against a 60-digit evaluation')),
    Row("rietx.crystallography.rotation._B_SERIES", "constant", tier=1, value=(0.5, -0.041666666666666664, 0.001388888888888889, -2.48015873015873e-05, 2.755731922398589e-07, -2.08767569878681e-09),
        evidence=('arithmetic: the Maclaurin coefficients of B = sum (-1)^k t^2k/(2k+2)! through '
                  't^10, written as exact reciprocals of factorials (rotation.py:93-98); '
                  'tests/test_rotation.py::test_coefficients_match_a_60_digit_series_on_both_sides_of_the_threshold '
                  'checks the series against a 60-digit evaluation')),
    Row("rietx.crystallography.rotation._C_SERIES", "constant", tier=1, value=(0.16666666666666666, -0.008333333333333333, 0.0001984126984126984, -2.7557319223985893e-06, 2.505210838544172e-08, -1.6059043836821613e-10),
        evidence=('arithmetic: the Maclaurin coefficients of C = sum (-1)^k t^2k/(2k+3)! through '
                  't^10, written as exact reciprocals of factorials (rotation.py:93-98); '
                  'tests/test_rotation.py::test_coefficients_match_a_60_digit_series_on_both_sides_of_the_threshold '
                  'checks the series against a 60-digit evaluation')),
    Row("rietx.crystallography.rotation._LOG_SERIES_NORM", "constant", tier=1, value=1e-08,
        evidence=("numerical setting: below a vector norm of 1e-8 the quaternion log's 2 "
                  'atan2(n, w)/n is taken by its series, the closed form being 0/0 at n = 0 '
                  '(rotation.py:101-102, 266); '
                  'tests/test_rotation.py::test_vector_quaternion_vector_round_trip_within_8_ulp '
                  'runs vectors on both sides (1e-300, ~1e-9, 2e-3, 5e-4 and 2000 random) and '
                  'holds the round trip to 8 ulp')),
    Row("rietx.crystallography.satellites._ORDERS", "constant", tier=1, value=(1, -1),
        evidence=('physics: a phase ordering with propagation vector k scatters at Q = H + m k '
                  'for the reciprocal-lattice H, and a single-k structure has its Fourier '
                  'components at +k and -k, so this rung enumerates m = +1 and -1 '
                  '(satellites.py:1-12, 381-384; Rodriguez-Carvajal (1993) Physica B 192, 55, '
                  "and the FullProf manual's propagation-vector section, cited in the module "
                  'docstring)')),
    Row("rietx.crystallography.site_classes.GRID", "constant", tier=1,
        evidence="Arithmetic: every translation of a gemmi space-group operation is a "
                 "multiple of 1/Op.DEN = 1/24, so the affine stabilisers are exact on the "
                 "1/24 grid, and an off-grid translation is refused by name "
                 "(SITE_CLASSES_GRID). Special positions can still fall off it (-x+1/24 "
                 "fixes x = 1/48; a 3-fold -y+t,x-y,z fixes (2t/3,t/3)), so an operator "
                 "list is refused by the same name when (a) an operation that has fixed "
                 "points, decided exactly over the integers, fixes none on the 1/24 grid "
                 "(test_an_operator_list_with_a_special_position_off_the_grid_is_refused, "
                 "test_a_three_fold_axis_off_the_grid_is_refused_whatever_the_translation), "
                 "or (b) a 1/48 scan finds a stabiliser the 1/24 grid missed. (a) is exact per "
                 "operation; (b) is a grid, kept for a point only several operations share. "
                 "Completeness is checked on all 564 gemmi settings "
                 "against spglib's Wyckoff letters (test_every_setting_matches_spglib).",
        value=24),
    Row("rietx.crystallography.site_classes.MAX_SITE_ASSIGNMENTS", "constant", tier=3,
        evidence="refuses with the exact count and never truncates "
                 "(SITE_ASSIGNMENTS_EXCEED_CAP); max_assignments= overrides; largest case "
                 "seen 4 000 on our own solve kits",
        grounds=("The cap is rietx's own choice: five times the largest case seen on "
                 "one family. A correct large cell can exceed it (a 315-atom one-species "
                 "cell in R -3 m does); the refusal carries the exact count, nothing is "
                 "truncated, and the caller who wants the list passes max_assignments=. "
                 "Approved 2026-10-21, recorded in WP-1997's handover log, 2026-10-23 entry."),
        approved="2026-10-21",
        value=20000),
    Row("rietx.crystallography.site_classes._CACHE_SIZE", "constant", tier="invariant",
        evidence="The cache only skips a rederivation of a group's classes; "
                 "test_the_scan_chunk_and_the_cache_size_do_not_change_the_classes holds a "
                 "one-entry cache to the same classes, to the bit.",
        value=64),
    Row("rietx.crystallography.site_classes._CHUNK", "constant", tier="invariant",
        evidence="A memory bound that only partitions the grid scan; "
                 "test_the_scan_chunk_and_the_cache_size_do_not_change_the_classes holds a "
                 "7-point chunk to the same classes, to the bit, and fails when the scan "
                 "stops after one chunk.",
        value=1728),
    Row("rietx.crystallography.spherical_harmonics._TOL", "constant", value=1e-09),
    Row("rietx.crystallography.stephens._DEG_PER_RAD", "constant", tier=1, value=57.29577951308232,
        evidence=('arithmetic: 180/pi, the radian-to-degree conversion of the Stephens strain '
                  'width (stephens.py:98)')),
    Row("rietx.crystallography.structure_factor._SITE_BLOCK_ELEMENTS", "constant", tier='invariant', value=524288,
        evidence=('answer-invariant: a memory budget that only partitions the sites into blocks of '
                  'orbit images; tests/test_site_block.py::test_a_one_site_block_changes_no_bit '
                  'holds one-site blocks to the same structure factor and gradients, to the bit')),
    Row("rietx.crystallography.superspace.generation.N_BRAVAIS_CLASSES_D1", "constant", tier=2, value=24,
        evidence=('published count: de Wolff, Janssen & Janner (1981) Acta Cryst. A37, 625, '
                  'section 4, and Stokes (2011) p. 49: 24 (3+1)D Bravais classes; '
                  'tests/test_superspace.py::test_24_bravais_classes reproduces it')),
    Row("rietx.crystallography.superspace.generation.N_SUPERSPACE_GROUPS_D1", "constant", tier=2, value=775,
        evidence=('published count: Yamamoto, Janssen, Janner & de Wolff (1985) Acta Cryst. A41, '
                  '528, p. 529; Stokes & Campbell (2022) Acta Cryst. A78, 364, Table 6, type-1 '
                  'row: 775 (3+1)D superspace-group types; '
                  'tests/test_superspace.py::test_775_superspace_groups_from_the_230_basic_groups '
                  'reproduces it')),
    Row("rietx.crystallography.superspace.generation._F0", "constant", tier=1, value=0.0,
        evidence=('arithmetic: the exact rational Fraction(0) of the superspace generator '
                  '(generation.py:76)')),
    Row("rietx.crystallography.superspace.generation._GRID", "constant", tier=1, value=24,
        evidence=('arithmetic and measurement: every gemmi space-group translation is a multiple '
                  "of 1/24 (site_classes.GRID's row), so the normaliser's origin-shift search on "
                  'the 1/24 grid meets every tabulated origin (generation.py:75, 545-566); '
                  'tests/test_superspace.py::test_775_superspace_groups_from_the_230_basic_groups '
                  'and ::test_24_bravais_classes reproduce the published counts on it')),
    Row("rietx.crystallography.superspace.generation._QR_COMPONENTS", "constant", tier=1, value=(0.0, 0.5, 1.0, 0.3333333333333333, 0.6666666666666666),
        evidence=('theory and measurement: the rational part of a (3+1)D modulation vector takes '
                  'components 0, 1/2, 1, 1/3, 2/3 (de Wolff et al. 1981; Stokes 2011), the '
                  "values representation.incommensurate.DELTA_GRID's row rests on too "
                  '(generation.py:270, 305); '
                  'tests/test_superspace.py::test_775_superspace_groups_from_the_230_basic_groups '
                  'reproduces the published 775 from this list')),
    Row("rietx.crystallography.superspace.magnetic.N_MAGNETIC_SUPERSPACE_GROUPS_D1", "constant", tier=2, value=9303,
        evidence=('published count: Stokes & Campbell (2022), Acta Cryst. A78, 364, Table 6, the d = 1 total; tests/test_magnetic_superspace.py asserts it equals the sum of the four type counts')),
    Row("rietx.crystallography.superspace.magnetic.N_MAGNETIC_SUPERSPACE_TYPES_D1", "constant", tier=2, value=(775, 775, 3100, 4653),
        evidence=('published counts: Stokes & Campbell (2022), Acta Cryst. A78, 364, Table 6, the d = 1 row; tests/test_magnetic_superspace.py reproduces types 1-3 exactly and keeps the type-4 gap (4 651 found) visible')),
    Row("rietx.crystallography.superspace.magnetic._F0", "constant", tier=1, value=0.0,
        evidence=('arithmetic: the exact rational 0 (zero translation component, free-axis q component)')),
    Row("rietx.crystallography.superspace.magnetic._HALF", "constant", tier=1, value=0.5,
        evidence=('arithmetic: the exact rational 1/2, the half-lattice translation of the a/b/c/A/B/C/I centring vectors and of the half-sum over the basis')),
    Row("rietx.crystallography.superspace.operators._ZERO3", "constant", tier=1, value=(0.0, 0.0, 0.0),
        evidence=('arithmetic: the exact zero translation (Fraction(0),) x 3 of a superspace '
                  'operator (superspace/operators.py:95)')),
    Row("rietx.crystallography.symmetry.D_RANGE_SLACK", "constant", tier=3, value=0.001,
        evidence=("the relative slack on the enumerated d range: generate_reflections and the two "
                  "satellite enumerations keep d >= d_min*(1 - slack) and d <= d_max*(1 + slack), and "
                  "model.forward._form_factor_range_fix quotes its 2theta from the same number "
                  "(#1806 review, item 1; tests/test_magnetic_form_factor_range.py::"
                  "test_the_refusals_quoted_2theta_compiles). Named in #1806 from the 0.999 / 1.001 "
                  "the four enumerations typed, bit for bit (1 - 1e-3 == 0.999 in binary64), so no "
                  "list and no number moves. Its job, keeping a reflection on the window's edge from "
                  "being lost to round-off, needs only a slack above ~1e-15; 1e-3 widens the list "
                  "past the window by 1e-3*tan(theta) rad in theta, beyond REFLECTION_MARGIN_DEG, whose "
                  "measurements (tests/test_window_domain.py) were taken with this slack in place"),
        grounds=("A pre-existing edge slack, named at the maintainer's request (#1806 round 1, item 1) "
                 "and not retuned: 1 - 1e-3 == 0.999 in binary64, so no reflection list moves. "
                 "Settled by Claude under the 2026-11-22 rule for clear tier-3 constants "
                 "(generality judge: holds)."),
        approved="2026-12-06", approved_by="checked"),
    Row("rietx.crystallography.symmetry.MAX_HKL_GRID_POINTS", "constant", tier=3,
        value=30000000,
        evidence=("ceiling on the (2h+1)(2k+1)(2l+1) grid symmetry.generate_reflections "
                  "may allocate (satellites.lattice_two_theta and satellites._parent_grid "
                  "read it too), about 1 GB of transient int64; a cell needing more is "
                  "refused by name before allocation. "
                  "tests/test_robustness_external.py::test_the_grid_limit_clears_every_"
                  "physical_cell (a 100 A cell at d_min 1 A needs 201^3 = 8.1e6 points, "
                  "under it) and ::test_a_collapsed_cell_is_refused_before_the_grid_is_"
                  "allocated. No dataset family reaches it. A competent caller who meets "
                  "it: a 200 A cell (a protein or a large zeolite) at d_min 1 A needs "
                  "6.4e7 points and is refused"),
        grounds=("A memory bound whose failing side is a named refusal before "
                 "allocation, the shape of the approved caps "
                 "indexing.dichotomy.MAX_GRID_BYTES and "
                 "crystallography.site_classes.MAX_SITE_ASSIGNMENTS; it ranks and moves "
                 "nothing. The refusal names both ways past it, a larger d_min and a "
                 "smaller cell. The 30M figure is rietx's own. Approved at its value by the "
                 "maintainer (WP-2006 § Rulings 16)."),
        approved="2026-12-22"),
    Row("rietx.crystallography.symmetry.SITE_TOL", "constant", value=0.0001,
        evidence=("unaudited, for the maintainer's tier. Besides site_orbit's snap it has two "
                  "rigid-body uses (WP-1807, #1005). (1) params.vector._refuse_body_off_its_"
                  "sites holds the exact invariance miss to _BODY_SITE_MISS_FACTOR x SITE_TOL, "
                  "the two positions' snap residuals (at most 6 x SITE_TOL, 8 chosen). (2) "
                  "params.bodies._SNAP_REACH, the snap's reach per fractional coordinate, "
                  "from which RigidBodyBlock._axis_tilt_bound derives the linear-body axis "
                  "test's tilt bound in radians (a derived value, whose tier follows this "
                  "row's once given); that test compared the tilt with "
                  "this fractional tolerance itself until #1226's finding, refusing a CO2-like "
                  "body on the P n m a mirror whose atoms all passed the site check")),
    Row("rietx.crystallography.symmetry.SYMMETRY_ANGLE_TOL_DEG", "constant", tier=3,
        value=0.001,
        evidence=("largest deviation of a symmetry-fixed angle from its value that "
                  "symmetry.check_cell_angles accepts (cell_tie_tolerance returns it for "
                  "an angle): within it the angle is held at its stored value, past it "
                  "ParameterTable refuses. The constant's comment: at 1e-3 deg the worst "
                  "d-spacing bias is 8.3 ppm, measured on a constructed a=5, b=6, c=7 A "
                  "cell, against SRM 660c's 48 ppm cell assertion, and it clears an "
                  "indexing candidate's 1.4e-14 deg round-off by 7e10x, so "
                  "validate_by_pawley does not refuse the indexer's own answers. Tests: "
                  "tests/test_params.py, tests/test_indexing_core.py, "
                  "tests/test_robustness_external.py. No dataset family. Inside the band "
                  "the CIF reader neither snaps nor reports (cif._correct_symmetry_angles "
                  "skips it), so a sub-1e-3 deg deviation survives into the model "
                  "unreported. Dissenter: GSAS-II 5.8.4 sets the angle to its symmetry "
                  "value once the cell refines, with no band. The constant predates the "
                  "WP-1066 rename and no record of the alternatives first weighed "
                  "survives (WP-2006 § Inherited, 2026-11-28): this row is the record of "
                  "2026-12-07 and reconstructs none"
                  ". The generality judge (2026-12-07) found the value holds: at most 8.7 ppm in d for any cell. It is the lower edge of CIF_CELL_ANGLE_CORRECTED's repair band"),
        grounds=("The bar is a distance in d: inside it a stored angle moves no line by more "
                 "than 8.7 ppm, a fifth of SRM 660c's 48 ppm certificate band, and past it "
                 "the table refuses by name, so nothing is changed in silence on either "
                 "side. The number is rietx's own. Approved at its value by the maintainer "
                 "(WP-2006 § Rulings 16)."),
        approved="2026-12-22"),
    Row("rietx.crystallography.symmetry.SYMMETRY_LENGTH_RTOL", "constant", tier=1, value=1e-05,
        evidence=("arithmetic on its consequence, as SYMMETRY_ANGLE_TOL_DEG was sized: the table "
                  "builds a tied length from its source, so a stored length a relative eps off "
                  "moves every d-spacing by at most eps from the caller's; 1e-5 bounds that at "
                  "10 ppm, under SRM 660c's 48 ppm certificate band, and clears an indexing "
                  "candidate's round-off (tied lengths equal to 1e-12 relative, "
                  "test_an_indexing_candidate_still_builds). Measured 2026-11-19: 25351 tie "
                  "checks over the fast suite, round-off at most 1e-14 relative and real "
                  "disagreements 1e-4 and up; indexing acceptance candidates at most 1.9e-16, "
                  "so any value from 1e-12 to 1e-4 refuses the same inputs (WP-2150)")),
    Row("rietx.crystallography.symmetry.TWIN_COORD_TOL", "constant", tier=1, value=0.0005,
        evidence=("arithmetic on the gate's role: under the one gate the reach decides only "
                  "whether atoms that would overfill one place are the same place, so the "
                  "bar is a distance. The reach bounds a site's offset from the position it lands on "
                  "(where the group of operations that fix the axis has its fixed point past the "
                  "reach, the site lands on the largest subgroup's fixed point that is within it, "
                  "the nearest to the stated site where several of that order are, a mirror, "
                  "rather than being refused), so "
                  "5e-4 of a cell edge is an offset of 0.002 A on a 4 A axis and 0.02 A on a "
                  "40 A one (fractional, so it follows the cell), and the pair of images on "
                  "a mirror, twice the offset, is up to 0.004 A and 0.04 A apart; two "
                  "different atoms share a cell at ~1 A. A fit's coordinate carries no "
                  "precision, so none is assumed. The cell edge at which a real split pair "
                  "0.2 A apart enters the reach is 200 A (0.2 / (2 x 5e-4); P m m m, "
                  "c = 200 A, a site at z = 5e-4 gives a pair 0.200 A apart and merges "
                  "8 -> 4)")),
    Row("rietx.crystallography.symmetry.DUPLICATE_COORD_TOL", "constant", tier=3, value=0.005,
        evidence=("decides whether one listed site is another's image: same species, "
                  "occupancies summing past 1 + OCCUPANCY_TOLERANCE, and an operation "
                  "carrying one within 0.005 of the other on every fractional axis "
                  "(cif._sites_listed_twice); CIF_SITE_LISTED_TWICE (#765) then drops or "
                  "refuses (cif._drop_listed_twice). Half the last digit of a coordinate "
                  "typed to two decimals. Measured on 1358 CIFs, 686 distinct structures "
                  "(WP-2006 handover, 2026-12-22): it catches every planted copy typed to "
                  "two decimals, where the 0.02 A bar it replaces caught 5.6 %, and reaches "
                  "no pair of distinct atoms among 2.26 million; 0.01 reaches 245, in 7 "
                  "structures. Fails on a file whose distinct, fully occupied atoms of one "
                  "species lie within it: the nearest measured is 0.0057 (0.071 A), "
                  "unresolved disorder left at full occupancy. A split site never reaches the "
                  "test, since a pair whose occupancies sum to at most 1 + "
                  "OCCUPANCY_TOLERANCE is skipped first "
                  "(tests/test_cif_sites_coincide.py)"),
        grounds=("Counting one orbit twice doubles its share of every structure factor, and "
                 "the drop is a warning that names both labels; copies that differ in any "
                 "property are refused, never chosen between. Approved at its value by the "
                 "maintainer (WP-2006 § Rulings 16). Practice is unsettled: GSAS-II has no "
                 "duplicate-row test, and the special-position reaches surveyed run from 1e-4 "
                 "of an edge (pymatgen) to 0.5 A (cctbx), docs/practice.md."),
        approved="2026-12-22"),
    Row("rietx.crystallography.symmetry._TWIN_SEARCH_FACTOR", "constant", tier=1, value=3.0,
        evidence=("arithmetic: a rotation of a crystal-axes site group has entries 0 and +-1, so "
                  "its rows sum to at most 2 in absolute value and |(R - I) d|inf <= 3 |d|inf; "
                  "the operation search at 3 x TWIN_COORD_TOL therefore admits every operation "
                  "an offset within TWIN_COORD_TOL can satisfy, and the snapped position is "
                  "then held to TWIN_COORD_TOL itself")),
    Row("rietx.crystallography.symmetry._COINCIDENCE_TOL", "constant", tier=1, value=1e-09,
        evidence=('numerical floor: two images of an already snapped position coincide to '
                  'round-off, so 1e-9 is float equality and no crystallographic judgement '
                  '(symmetry.py:795-801); tests/test_symmetry_orbits.py checks the orbit '
                  'invariants (|G| = multiplicity x |stabiliser|) over all 564 settings with it, '
                  'and ::test_the_guard_message_names_the_invariant shows a loose value (0.4) '
                  'breaks them')),
    Row("rietx.crystallography.symmetry._D_TIE_REL", "constant", tier=1, value=1e-12,
        evidence=('numerical floor: reflections of equal d in every cell compute d a few ulps '
                  'apart, so 1e-12 relative is float equality and orders nothing the data could '
                  'separate; it only keeps such ties in orbit order (WP-2315, Linux swapped '
                  "LaB6's 221/300 between two compiles); tests/test_pawley_lattice_merge.py "
                  '::test_equal_d_keeps_input_order_whichever_way_the_last_ulp_falls')),
    Row("rietx.crystallography.symmetry._GAMMA_HEX", "constant", tier=1, value=120.0,
        evidence=('physics: a hexagonal or trigonal gamma on hexagonal axes is 120 deg by the '
                  "lattice's symmetry (symmetry.py:582-583)")),
    Row("rietx.crystallography.symmetry._ORBIT_CHUNK_ELEMENTS", "constant", tier='invariant', value=24000000,
        evidence=('answer-invariant: a memory budget that only partitions the orbit-image stack; '
                  'tests/test_crystallography.py::test_orbit_chunking_is_transparent holds a '
                  '120-element chunk to the same hkl, multiplicities and d, to the bit')),
    Row("rietx.crystallography.symmetry._SITE_TOL_SLACK", "constant", tier=1, value=1e-09,
        evidence=('arithmetic: a relative 1e-9 that makes the SITE_TOL comparison inclusive, so '
                  'a five-decimal deviation computed as 1.0000000000000286e-04 or '
                  '9.999999999998899e-05 (ICSD 18318 B11 and B16, issue #215) falls on one side '
                  'by crystallography rather than binary rounding (symmetry.py:787-793); '
                  'tests/test_symmetry_orbits.py asserts shift <= SITE_TOL x (1 + 1e-9)')),
    Row("rietx.crystallography.symmetry._SNAP_MESSAGE_SITES", "constant", value=4),
    Row("rietx.crystallography.symmetry._SNAP_NOISE", "constant", tier=1, value=1e-12,
        evidence=('numerical floor: below 1e-12 a snap did nothing and SiteOrbit.shift reports '
                  '0.0, a site on its position averaging to itself only to an ulp or two; seven '
                  'orders under SITE_TOL, so nothing a file could mean is swallowed '
                  '(symmetry.py:803-809)')),
    Row("rietx.crystallography.symmetry._TRANSLATION_DEN", "constant", tier=1, value=12,
        evidence=("arithmetic: every translation of gemmi's 564 tabulated settings is a multiple "
                  'of 1/12 (measured 2026-11-17: t x 12 an integer for every operation), so a '
                  'stated operator is keyed by integers in twelfths and compared with a '
                  'tabulated one without a tolerance (symmetry.py:518-540); '
                  'tests/test_projects_gsas2.py and tests/test_magcif.py use operator_key')),
    Row("rietx.gui.imports.MAX_UPLOAD_BYTES", "constant", value=67108864),
    Row("rietx.gui.imports.PREVIEW_POINTS", "constant", value=900),
    Row("rietx.gui.imports.WAVELENGTH_RTOL", "constant", tier=1, value=0.0005,
        evidence=('suggest_instrument matches a header wavelength to an anode within the wider '
                  'of this band and the header\'s own printed rounding (_printed_reach, WP-2006 '
                  'Ruling 13; a header printing fewer than two decimals gets the band alone). The '
                  'band covers the measured ~3 ppm spread between vendor headers '
                  'and the NIST-scale table; the closest two anode lines (Co Ka2, Fe Ka1) differ '
                  'by 8 %, so any band '
                  'from 3e-6 to several 1e-2 maps every spelling alike '
                  '(tests/test_gui_server.py::test_every_common_header_spelling_names_its_anode: '
                  '1.54, 1.5406, 1.5418, 1.540598, 0.71, 0.7107, 0.56, 1.79). A text reader hands '
                  'on its own token (io.formats.base.stated_number), so 0.70000 keeps its digits '
                  '(test_a_header_wavelength_reaches_the_hint_with_its_printed_digits)'),
        grounds=("The printed-digit convention (crystallography.cif.CIF_PRINTED_ROUNDING) "
                 'and a margin over a measured spread that no answer depends on.')),
    Row("rietx.gui.symmetry.LETTER_CACHE", "constant", value=64),
    Row("rietx.gui.symmetry.ORBIT_COLLISION_TOL", "constant", value=0.001),
    Row("rietx.gui.symmetry.POSITION_TOL", "constant", value=1e-06),
    Row("rietx.indexing.ambiguity.AMBIGUITY_DISCREPANCY_SLACK", "constant", value=1.5),
    Row("rietx.indexing.ambiguity.AMBIGUITY_EXTEND_FACTOR", "constant", value=1.5),
    Row("rietx.indexing.ambiguity.MAX_AMBIGUITY_INDEX", "constant", value=4),
    Row("rietx.indexing.ambiguity.MAX_DISCRIMINATING", "constant", value=6),
    Row("rietx.indexing.ambiguity.SUPERCELL_CHANCE_ALPHA", "constant", value=0.01),
    Row("rietx.indexing.ambiguity.UNCANCELLABLE_METRIC_RTOL", "constant", value=0.052335956242943835),
    Row("rietx.indexing.ambiguity._DERIVATIVE_VOLUME_RTOL", "constant", value=0.01),
    Row("rietx.indexing.consensus.CONSENSUS_CHECK_TOP", "constant", value=3),
    Row("rietx.indexing.diagnostics.BRAGG_BRENTANO_CELL_PPM", "constant", value=85.0),
    Row("rietx.indexing.diagnostics.LAB_LINE_TOLERANCE_ANGSTROM", "constant", tier=1,
        evidence=("arithmetic: the digits a person types (1.5405, 1.540593, 1.5406 for Cu "
                  "Ka1 1.5405929) and the weighted-mean 1.5418 of a vendor header differ "
                  "from the anode's Ka1, Ka2 or weighted-mean line by under 1e-4 A, and "
                  "the six anodes' lines are at least 0.14 A apart (Fe Ka1 to Co Ka2, "
                  "0.143 A), so the tolerance names one anode at most; it gates only "
                  "which instrument blocks a diagnostic names, and a miss reads None, "
                  "not checked"),
        value=0.0005),
    Row("rietx.indexing.diagnostics.WIDTH_MISMATCH_RATIO", "constant", value=3.0),
    Row("rietx.indexing.dichotomy.ACCEPT_SPACING_FRAC", "constant", value=0.25),
    Row("rietx.indexing.dichotomy.ANGLE_STEP_DEG", "constant", value=5.0),
    Row("rietx.indexing.dichotomy.ANNEAL_FACTOR", "constant", value=4.0),
    Row("rietx.indexing.dichotomy.AXIS_STEP", "constant", value=0.4),
    Row("rietx.indexing.dichotomy.DEDUP_EVERY", "constant", value=2000),
    Row("rietx.indexing.dichotomy.MAX_ANGLE_COSINE", "constant", value=0.8660254037844387),
    Row("rietx.indexing.dichotomy.MAX_ASSIGN_PASSES", "constant", value=4),
    Row("rietx.indexing.dichotomy.MAX_DEPTH", "constant", value=60),
    Row("rietx.indexing.dichotomy.MAX_GRID_BYTES", "constant", tier=3,
        evidence="an overflow ends the grid as MAX_GRID_CELLS' does, reported as "
                 "INDEX_SEARCH_INCOMPLETE 'outgrew a size cap'; finished units replay to "
                 "their digests (tests.unit_replay); "
                 "tests/test_indexing_engines.py::test_the_grid_frontier_is_bounded_by_its_lists_bytes",
        grounds="The cap is rietx's own choice, a memory bound on a laptop: 1 GiB of "
                "survivor lists, so the grid's own peak stays near 2 GiB. A search whose "
                "grid would outgrow it is reported incomplete rather than killed by the OS; "
                "nothing is ranked by it, and #780's monoclinic case holds about a third of it.",
        approved="2026-10-31",
        value=1073741824),
    Row("rietx.indexing.dichotomy.MAX_GRID_CELLS", "constant", value=400000),
    Row("rietx.indexing.dichotomy.MAX_HARVEST", "constant", tier=3,
        evidence="reaching it ends the unit as a size cap does, reported as "
                 "INDEX_SEARCH_INCOMPLETE 'outgrew a size cap'; finished units replay to "
                 "their digests (tests.unit_replay); "
                 "tests/test_indexing_engines.py::test_a_dichotomy_unit_stops_at_its_harvest_cap",
        grounds=("The cap is rietx's own choice, a memory and dedup-time bound: about "
                 "three times the largest finished harvest measured (a bethanechol unit's "
                 "7 000 leaves). A unit that would accept more is reported incomplete rather "
                 "than growing for hours; nothing is ranked by it. "
                 "Approved in WP-1924's harvest-bound task (2026-10-31)."),
        approved="2026-10-31",
        value=20000),
    Row("rietx.indexing.dichotomy.MAX_TRIAL_HKL", "constant", value=200000),
    Row("rietx.indexing.dichotomy._SAME_BOX_RTOL", "constant", value=0.001),
    Row("rietx.indexing.engines.ANCHOR_LINES", "constant", value=5),
    Row("rietx.indexing.engines.CEILING_GRANULARITY_SECONDS", "constant", value=10.0),
    Row("rietx.indexing.engines.DEDUP_STACK_FIRST", "constant", value=16),
    Row("rietx.indexing.engines.DEDUP_VOLUME_RTOL", "constant", value=0.01),
    Row("rietx.indexing.engines.DEFAULT_BUDGET_SECONDS", "constant", value=30.0),
    Row("rietx.indexing.engines.DEFAULT_MAX_CANDIDATES", "constant", value=12),
    Row("rietx.indexing.engines.DEFAULT_MAX_D_AXIS", "constant", value=25.0),
    Row("rietx.indexing.engines.DEFAULT_MIN_D_AXIS", "constant", value=2.0),
    Row("rietx.indexing.engines.DEFAULT_MIN_VOLUME", "constant", value=15.0),
    Row("rietx.indexing.engines.DEFAULT_N_UNINDEXED", "constant", value=2),
    Row("rietx.indexing.engines.DEFAULT_SEARCH_LINES", "constant", value=20),
    Row("rietx.indexing.engines.DEFAULT_UNKNOWN_SHIFT_DEG", "constant", value=0.05),
    Row("rietx.indexing.engines.DEFAULT_VOLUME_CEILING", "constant", value=8000.0),
    Row("rietx.indexing.engines.DRIVEN_MIN_LINES", "constant", tier=1,
        evidence="Arithmetic: the triclinic reciprocal metric Q(hkl) has six independent "
                 "components, so fewer than six driven lines cannot determine every "
                 "lattice a search may be asked for; a floor below which flagged lines are "
                 "taken back, not a tuned optimum.",
        value=6),
    Row("rietx.indexing.engines.ENGINE_POOL_MULTIPLE", "constant", value=5),
    Row("rietx.indexing.engines.INLIER_DOF_MARGIN", "constant", value=4),
    Row("rietx.indexing.engines.INLIER_FRACTION", "constant", value=0.6),
    Row("rietx.indexing.engines.MAX_PREDICTED_REFLECTIONS", "constant", value=2000000),
    Row("rietx.indexing.engines.MEASURED_TYPICAL_SECONDS", "constant", value=(4.0, 440.0)),
    Row("rietx.indexing.engines.MEASURED_VALIDATION_SECONDS", "constant", value=(0.6, 44.0)),
    Row("rietx.indexing.engines.MIN_AGREEMENT", "constant", value=2),
    Row("rietx.indexing.engines.PROVISIONAL_STREAM_TOP", "constant", value=3),
    Row("rietx.indexing.engines.QUICK_TOTAL_BUDGET_SECONDS", "constant", value=120.0),
    Row("rietx.indexing.engines.SAME_SOLUTION_RTOL", "constant", value=0.001),
    Row("rietx.indexing.engines.SEARCH_POOL_MULTIPLE", "constant", value=2),
    Row("rietx.indexing.engines.VALIDATION_RESERVE_FRACTION", "constant", tier=3, value=0.15,
        evidence=("WP-2011, quick on the final tree, cheapest-first validation, Pawley, one run "
                  "each (macOS arm64): at 0.08 11-BM NAC validated nothing on either spec (the "
                  "panel scoring after the search's stop took the reserve: 4 s overrun + 6.5 s "
                  "consensus); at 0.15 its true cell validated on both; at 0.20 also its leader. "
                  "Zircon, FAP, corundum, LaB6 validated every checked cell at all three, with "
                  "the same systems searched and incomplete; NAC's default spec lost the "
                  "orthorhombic system at 0.15; one synchrotron pattern. WP-2063, after the "
                  "panel speed-up, three interleaved runs at each of 0.08/0.10/0.15 (macOS "
                  "arm64, [dev], load 4-9 of 10 cores): NAC's true cell validated on all 18 "
                  "NAC runs; systems searched, candidates and ranking identical across values "
                  "on all six sets; at 0.08 and 0.10 NAC's top-ranked candidate's fit was "
                  "cancelled on every run, at 0.15 it validated"),
        grounds=("A share of the user's ceiling moved from search to the mandatory check; the "
                 "smallest measured share that validates a heavy synchrotron pattern's true "
                 "cell.  Set under the maintainer's delegation of 2026-10-28 (WP-2011)."),
        approved="2026-10-28"),
    Row("rietx.indexing.engines.WEAK_LINE_RETRY_FLOOR", "constant", tier=2, value=0.05,
        evidence=("Bergmann, Le Bail, Shirley & Zlokazov (2004, Z. Kristallogr. 219, 783), "
                  "set B: every line at or above 5 % of the strongest, offered to each "
                  "program as a second attempt; Table 5, four programs x two entries x two "
                  "modes, 5 better, 1 worse, 10 unchanged; the manual runs also tolerated "
                  "8-10 unindexed lines, so the gain is not the floor's alone, and McMaille's "
                  "default run lost its answer under it.  WP-2078: the trace-oxide fixture's "
                  "truth ranks first at 0.5, 1, 2 and 5 %, so the value is not tuned on it; "
                  "5 % keeps 5 of its host's 6 lines, the least margin of the four."),
),
    Row("rietx.indexing.engines.WIDTH_ALLOWANCE_FWHM", "constant", value=1.0),
    Row("rietx.indexing.engines.WIDTH_ALLOWANCE_QUANTILE", "constant", value=0.25),
    Row("rietx.indexing.engines._INDEX_MARGIN", "constant", value=1e-06),
    Row("rietx.indexing.engines._INDEX_MAX_CONDITION", "constant", value=1000000.0),
    Row("rietx.indexing.engines._INDEX_MAX_SHARE", "constant", value=0.5),
    Row("rietx.indexing.engines._INDEX_MIN_DEFECT", "constant", value=1e-06),
    Row("rietx.indexing.engines._INDEX_MIN_ROWS", "constant", value=15000),
    Row("rietx.indexing.extinction.DECISIVE_DELTA_BIC", "constant", value=10.0),
    Row("rietx.indexing.extinction.SILENT_POSITIONS_UNDECIDED", "constant", tier=3, value=2,
        evidence=("best_or_none() names the leading class only when the runner-up's ΔBIC exceeds "
                  "it by more than max(DECISIVE_DELTA_BIC, value·ln N + d), d the tested positions "
                  "where the two differ. Under nested Pawley scoring each such position moves ΔBIC "
                  "by z² − ln N, so a silent one buys ln N and nothing else (Schwarz 1978), and d "
                  "is the mean of the χ²_d chance gives d silent positions: arithmetic. The value is "
                  "ours: PbSO4 X-ray (Hill 1992) names P c - a over P c - n on two silent positions "
                  "(17.0 at N 5800). Rebuilt WP-2076 sweep, 974 rows within 600 ppm: right/none/"
                  "wrong 858/105/11 at 10, 634/339/1 here. Real: PbSO4 X-ray (Hill 1992) and CuCr2O4 289 K "
                  "(11-BM) wrong -> None; Si 640c (11-BM, N 40 001) right -> None; CPD corundum, "
                  "NAC keep; the other real patterns unchanged at every margin. Fails: synthetic "
                  "P 2_1/c x0.995 stays wrong (three silent positions, lead 23.6 over 18.8). All "
                  "development data. Measured on one synthetic family (rietx forward model, Cu "
                  "Bragg-Brentano, Ca/Si/O) and thirteen real patterns, untested beyond."),
        grounds="Ruled by Yue 2026-11-13: 2·ln N + d, strictly exceeded, as max(DECISIVE_DELTA_BIC, 2·ln N + d)",
        approved="2026-11-13"),
    Row("rietx.indexing.extinction.REFERENCE_NET_RWP_MAX", "constant", tier=3, value=0.7071,
        evidence=("Statistic: Toby (2006)'s background-subtracted Rwp over the picker's "
                  "envelope (the envelope is rietx's own). Right or nearly right cells read "
                  "0.12-0.19 on the default path (cell refined) on 11-BM NAC, GSAS-II FAP, GSAS-II PbSO4 X-ray and CPD corundum (<= 0.36 with the cell held); cells "
                  "outside the basin read 1.0-2.3 on synthetic Si, CPD corundum (x1.02), FAP "
                  "(x0.99), NAC (x0.99, x1.02) and PbSO4 (x1.02), but PbSO4 at x0.99 reads 0.45 "
                  "and passes. Fails on an unmodelled second phase carrying half the net power, "
                  "by arithmetic on weak data (S < N), and where the envelope rides into a "
                  "continuum of lines. Those readings are of the Le Bail reference; re-measured "
                  "on WP-2076's Pawley reference (2026-11-07, default path) right cells read "
                  "0.11-0.16 (NAC, FAP, PbSO4, CPD corundum), corundum x1.02 and FAP x0.99 read 1.00, "
                  "PbSO4 x1.02 0.80 and PbSO4 x0.99 0.30; Si, NAC's wrong cells and the held "
                  "arm were not re-run. Re-measured on WP-2062's Pawley prefit (2026-12-02, "
                  "default path): right cells read 0.02 (Si), 0.11-0.16 (NAC, FAP, PbSO4, "
                  "CPD corundum); cells outside the basin read 0.78 (Si x1.015, x1.02), 0.82-0.87 "
                  "(corundum x1.02, FAP x0.98, x0.99, PbSO4 x1.02) and 0.99-1.00 (NAC x0.99, "
                  "x1.02); held Si x1.004 reads 0.79. PbSO4 x0.99 is now inside the basin "
                  "(0.12). The narrowest gap above the bound is 0.07 (synthetic Si, 0.29 under "
                  "the Le Bail prefit); on the cases the 2026-11-07 run shared, 0.11 against "
                  "0.09. The held right-cell reading (<= 0.36) was not re-run. All "
                  "development data."),
        grounds="Kept on both grounds, ruled 2026-10-21 (PR #939).",
        approved="2026-10-21"),
    Row("rietx.indexing.extinction._MODULI", "constant", value=(2, 3, 4, 6)),
    Row("rietx.indexing.extinction.DENSITY_Z_TOLERANCE", "constant", tier=2,
        evidence="Richards & Lindley (2006), International Tables for Crystallography "
                 "Vol. C, ch. 3.2, sect. 3.2.1, p. 156: when Z is assigned, measured and "
                 "calculated density \"should agree within at least 1.5%\"; the test "
                 "|z_rho/Z - 1| is that ratio.  The chapter gives no esd basis for the "
                 "1.5 %, so it reads as an upper bound on normal agreement.  Tested on NaCl "
                 "against a handbook density (2.165 g/cm3, 0.1 % from the computed one) and "
                 "on a density 5 % off, which gives no Z (WP-2033).",
        value=0.015),
    Row("rietx.indexing.extinction.N_A_CM3_PER_A3", "constant", tier=1,
        evidence="Physics: Avogadro's number, exact in the SI since 2019 (CODATA 2018, "
                 "6.02214076e23 /mol), times 1e-24 cm3 per A3, so Z = rho*V*N_A/M with rho "
                 "in g/cm3, V in A3 and M in g/mol (WP-2033).  The same value qpa.ZMV.density "
                 "uses inline.",
        value=0.602214076),
    Row("rietx.indexing.fom.FOM_N", "constant", value=20),
    Row("rietx.indexing.fom.LINE_COINCIDENCE_RTOL", "constant", value=1e-09),
    Row("rietx.indexing.fom.MATCH_SIGMA", "constant", value=3.0),
    Row("rietx.indexing.fom.RESOLUTION_FWHM", "constant", tier=3, value=1.0,
        evidence=("Three roles, tested together: merge distance, seen half-width and p0's scale, "
                  "in FWHM. 1.0 over 0.5 on the synthetic tetragonal set (0.5 refuted a true "
                  "0.9-FWHM split). Swept 0.5-1.0 on 15 real runs from 12 sources (the CPD "
                  "round robin's seven patterns, NIST SRM 660c, 11-BM NAC, the GSAS-II FAP, "
                  "Hill's PbSO4 X-ray and neutron patterns, one with no truth to rank): the "
                  "one rank move is PbSO4 X-ray at 0.7, between that pattern's near-duplicate "
                  "cells. Rayleigh/Sparrow put one line or two at 0.58-0.85 FWHM and do not "
                  "cover the seen window or p0. Fails where a real split under 1 FWHM ties a "
                  "truth with its higher-symmetry description."),
        grounds=("Kept, ruled 2026-10-21 (PR #941); the real-family sweep (PR #1177) found "
                 "nothing below 1.0 better. Bounded above only by the synthetic tests, a "
                 "1.7-FWHM split; nothing above 1.0 was run on real data."),
        approved="2026-10-21"),
    Row("rietx.indexing.fom._AGGREGATE_FLOOR_RTOL", "constant", value=1e-06),
    Row("rietx.indexing.fom._BOUNDARY_RTOL", "constant", value=1e-09),
    Row("rietx.indexing.kvector._BLOCK", "constant", tier="invariant", value=2000.0,
        evidence=("answer-invariant layout: the degrees each k's windows are shifted by so one "
                  "searchsorted locates a peak in every k's list; any value past the 2θ axis and "
                  "_PAD gives the same rows to rounding (row 2047 sits about 4.1e6 deg along the axis, "
                  "so the shift is exact to about 1e-9 deg, not exactly); "
                  "test_the_layout_constants_do_not_change_the_rows runs _BLOCK 5000 beside "
                  "2000 and holds every grid row equal, and "
                  "test_each_grid_row_is_score_kvector_of_its_k holds each to score_kvector's "
                  "single-k answer)")),
    Row("rietx.indexing.kvector._CHUNK", "constant", tier="invariant", value=2048,
        evidence=("answer-invariant: the rows scored per vectorised block, bounding working "
                  "memory; each row's arithmetic is its own, so the grid rows equal "
                  "score_kvector's per k whatever the block: "
                  "test_each_grid_row_is_score_kvector_of_its_k sets the block to 7 so the 1/8 "
                  "grid's strata cross many block boundaries, and "
                  "test_the_layout_constants_do_not_change_the_rows sets 31)")),
    Row("rietx.indexing.kvector._PAD", "constant", tier="invariant", value=900.0,
        evidence=("answer-invariant layout: where an unused window slot sits, past any 2θ, so "
                  "no peak locates it; any value in (180, _BLOCK) gives the same rows "
                  "(test_the_layout_constants_do_not_change_the_rows runs _PAD 300 beside 900)")),
    Row("rietx.indexing.peakfit._H_POS", "constant", value=1e-05),
    Row("rietx.indexing.peakfit._H_WIDTH", "constant", value=1e-07),
    Row("rietx.indexing.peakfit._SEED_GAUSS_FRACTION", "constant", value=0.8),
    Row("rietx.indexing.peakfit._SPARROW_DIP_MIN", "constant", value=1e-06),
    Row("rietx.indexing.peaks.MIN_GROUP_POINTS", "constant", value=8),
    Row("rietx.indexing.peaks.TRIAL_GAP_STEPS", "constant", value=3.0),
    Row("rietx.indexing.peaks._LN2_8", "constant", value=5.545177444479562),
    Row("rietx.indexing.priors.CLASSIFY_ATOL_DEG", "constant", value=0.25),
    Row("rietx.indexing.priors.CLASSIFY_RTOL", "constant", value=0.002),
    Row("rietx.indexing.priors.MAX_PRIOR_INDEX", "constant", value=40),
    Row("rietx.indexing.priors.MAX_PRIOR_PASSES", "constant", value=4),
    Row("rietx.indexing.priors.PRIOR_DRIFT_MAX", "constant", value=0.1),
    Row("rietx.indexing.qspace._VOIGT_OF_AF", "constant", value=(0, 1, 2, 5, 4, 3)),
    Row("rietx.indexing.quality.VOLUME_ENVELOPE_SLACK", "constant", value=1.5),
    Row("rietx.indexing.reduce.BRAVAIS_OBLIQUITIES", "constant", value=(0.5, 1.0, 2.0, 3.0)),
    Row("rietx.indexing.reduce.BRAVAIS_SYMPREC_SIGMAS", "constant", value=(1.0, 3.0, 10.0)),
    Row("rietx.indexing.reduce.CELL_EQUALITY_CHI2", "constant", value=16.8119),
    Row("rietx.indexing.reduce.CELL_EQUALITY_RELATIVE", "constant", value=0.005),
    Row("rietx.indexing.reduce.CELL_PINV_RCOND", "constant", value=1e-15),
    Row("rietx.indexing.reduce.NIGGLI_EPS_RELATIVE", "constant", tier=2,
        evidence=("Grosse-Kunstleve, Sauter & Adams (2004), Acta Cryst. A60, 1-6: § 3 eq. (3), ε "
                  "= ε_relative·V^(1/3), 'a practical value is' 1e-5; § 5, their Test 3 (a "
                  "Niggli cell re-set by a unimodular matrix reduces to the same cell) fails at "
                  "1e-10 on matrices with elements near 50 and passes from 1e-6, on cctbx's "
                  "implementation.  Three uses read the constant.  (1) reduce_cell's Niggli "
                  "comparisons and (2) the predicate that checks its result, at one ε as § 3 "
                  "asks: the paper's value and its test (§ 3 exempts the sign tests of steps "
                  "A5-A7; whether gemmi does is not checked).  (3) crystallography.setting rule "
                  "3: (a) is reduce_cell; the monoclinic step ties of (b) and the orthorhombic "
                  "ordering ties of (c) are rietx's own reuse, which the paper does not test.  "
                  "Measured on main ad636eb40 at 1e-3, 1e-4, 1e-5, 1e-6, 1e-7, 1e-9 and 1e-10, "
                  "on 507 synthetic cells with a tie condition offset by 0 to 1e-2·V^(1/3) Å² "
                  "and 1824 distinct cells read from CIFs, each re-set by 8 matrices, same "
                  "answer within 1e-4 (Å, °); test_niggli_reduction_is_unimodular_invariant "
                  "holds the property in the suite.  On matrices with elements up to 100 the "
                  "Niggli test fails on 31, 19, 1, 2, 4, 30, 70 synthetic and 83, 13, 0, 0, 5, "
                  "91, 217 read cells in that order of value (Linux x86-64); at 1e-5 every "
                  "output meets the Niggli conditions; macOS arm64 agrees on every matrix at "
                  "1e-5 and 1e-6 and differs at 1e-4 and from 1e-7 down.  The monoclinic steps "
                  "fail on 7, 3, 0, 0, 0, 0, 0 of 143 synthetic cells there.  An orthorhombic "
                  "tie inside ε keeps the stated order and moves a length by under ε/2a (6e-6 Å "
                  "in a 5 × 6 × 7 Å cell at 1e-5), below what that test resolves.  Past elements "
                  "of 100 the six numbers of a re-set cell can sit several ε from its lattice "
                  "(19 ε measured at 279) and results differ by machine at every value: at 1e-5, "
                  "of 603 such re-set read cells, 11 (Linux) and 16 (macOS) come back different, "
                  "1 and 5 of them breaking a Niggli condition, the macOS five as cells of "
                  "thousands of Å.  Cell geometry only; untested beyond those cells."),
        value=1e-05),
    Row("rietx.indexing.reduce.SELLING_GATE_RELATIVE", "constant", value=0.05),
    Row("rietx.indexing.reduce.SELLING_GATE_SIGMAS", "constant", value=5.125289625962615),
    Row("rietx.indexing.reduce._SELLING_DEPTH", "constant", value=(1, 2)),
    Row("rietx.indexing.reduce._SELLING_STEPS", "constant", value=1000),
    Row("rietx.indexing.reduce._SETTING_STEPS", "constant", value=200),
    Row("rietx.indexing.reduce._SETTING_TIE", "constant", value=1e-12),
    Row("rietx.indexing.screen.SCREEN_WINDOW_LINES", "constant", tier=2,
        evidence="de Wolff's window: M20 is defined on the first 20 observed lines and the "
                 "calculated lines up to the Q of the 20th (de Wolff 1968, J. Appl. Cryst. 1, "
                 "108); the screen counts its absences in the same window, with its own "
                 "literal so a retune of fom.FOM_N cannot move it.",
        value=20),
    Row("rietx.indexing.screen._LN2", "constant", tier=1,
        evidence="Arithmetic: ln 2 in the unit-area Gaussian of FWHM Γ, "
                 "2√(ln2/π)/Γ · exp(−4 ln2 x²/Γ²).",
        value=0.6931471805599453),
    Row("rietx.indexing.svd.ANGLE_HI", "constant", value=130.0),
    Row("rietx.indexing.svd.ANGLE_LO", "constant", value=90.0),
    Row("rietx.indexing.svd.IMPURITY_CUT_DEG", "constant", value=0.05),
    Row("rietx.indexing.svd.KAPPA_PROBES", "constant", value=24),
    Row("rietx.indexing.svd.KAPPA_VOLUME", "constant", value=500.0),
    Row("rietx.indexing.svd.MAX_BOX_INDEX", "constant", value=40),
    Row("rietx.indexing.svd.MAX_ITERATIONS", "constant", value=20),
    Row("rietx.indexing.svd.NC_NO_HI", "constant", value=4.0),
    Row("rietx.indexing.svd.NC_NO_LO", "constant", value=0.3333333333333333),
    Row("rietx.indexing.svd.TRIM_RETRY", "constant", value=1),
    Row("rietx.indexing.svd.VOLUME_LADDER_RATIO", "constant", value=1.1),
    Row("rietx.indexing.svd.WEIGHT_EXPONENT", "constant", value=4.0),
    Row("rietx.indexing.svd.ZERO_ERROR_LIMIT_DEG", "constant", value=0.1),
    Row("rietx.indexing.trial_error.BASE_INDEX_MAX", "constant", value=2),
    Row("rietx.indexing.trial_error.BASE_POOL_MIN", "constant", value=8),
    Row("rietx.indexing.trial_error.DOMINANT_ZONE_MAX_DOF", "constant", value=2),
    Row("rietx.indexing.trial_error.DOMINANT_ZONE_PROBE_LADDER", "constant", value=(3, 5, 9)),
    Row("rietx.indexing.trial_error.DOMINANT_ZONE_PROBE_SECONDS", "constant", value=30.0),
    Row("rietx.indexing.trial_error.MAX_ASSIGN_PER_BASE", "constant", value=4000000),
    Row("rietx.indexing.trial_error.MAX_SEEN", "constant", tier=3,
        evidence="reaching it ends the unit as a size cap does, reported as "
                 "INDEX_SEARCH_INCOMPLETE 'outgrew a size cap'; finished units replay to "
                 "their digests (tests.unit_replay); "
                 "tests/test_indexing_engines.py::test_a_trial_error_unit_stops_at_its_seen_cap",
        grounds="The cap is rietx's own choice, a memory bound on a laptop: on #1376's list "
                "the process peaked at about 1.7 GB at the cap, of which the solution keys "
                "are about 1.4 GB (the same run without them sat at 0.25-0.30 GB). The "
                "largest finished trial_error units measured hold 38 076 (the acceptance "
                "suite) and 254 344 (bethanechol set Ab, manual mode), so it sits about 16 "
                "times above them. #1376's unit would hold about 12 M at its finish and is "
                "reported incomplete instead; nothing is ranked by it. The cap is shared "
                "across the centring loop, so a unit capped in its first centring never "
                "searches the later ones (C for monoclinic; C, I and F for orthorhombic), "
                "and a centred truth cannot be among its candidates.",
        approved="2026-11-17",
        value=4000000),
    Row("rietx.indexing.trial_error.SOLVE_CHUNK", "constant", value=200000),
    Row("rietx.indexing.workflow.ABSENT_SIGMA", "constant", value=3.0),
    Row("rietx.indexing.workflow.ABSENT_WINDOW_FWHM", "constant", value=0.5),
    Row("rietx.indexing.workflow.VALIDATION_METRIC_REL", "constant", value=0.01),
    Row("rietx.indexing.workflow.VALIDATION_SLACK_BOUNDS_DEG", "constant", value=(0.3, 6.0)),
    Row("rietx.io.formats.pdcif.NET_BACKGROUND_MIN_SIGMA", "constant", tier=3, value=5.0,
        evidence=("the smallest y/sigma of a net column before PATTERN_NET_HAS_BACKGROUND "
                  "fires; 14.1, 955, 1212 and 6037 on four unrelated deposits labelled "
                  "net, order 1 on a synthetic zero baseline; one case it misfires: a "
                  "subtracted pattern windowed onto a peak cluster"),
        grounds=("The decision threshold of PATTERN_NET_HAS_BACKGROUND, which only reports "
                 "(ruled 2026-10-24, #1006 round 3). The evidence is that the warning fires "
                 "on four unrelated deposits (four laboratories, instruments and materials); "
                 "silence is shown only on a synthetic zero baseline (test_readers.py), with "
                 "real subtracted deposits pending. A subtracted pattern windowed onto a peak "
                 "cluster, with no empty baseline in range, misfires."),
        approved="2026-10-24"),
    Row("rietx.io.formats.base.HEAD_BYTES", "constant", value=65536),
    Row("rietx.io.formats.base.INTEGRAL_TOL", "constant", value=0.001),
    Row("rietx.io.formats.base.NAMED_RUNS", "constant", tier=1, value=3,
        evidence=("report scope (tier 1's cap clause, ruled 2026-10-21): how many runs or "
                  "lines PATTERN_ROWS_DROPPED, PATTERN_SIGMA_NONPOSITIVE and "
                  "PATTERN_INTENSITY_NOT_COUNTS name, the first in order, in the message and "
                  "in where alike; where and the series tally (SeriesResult.code_counts) "
                  "keep only those, the message counts the rest and value counts every point "
                  "or row (WP-2373). The read pattern and the level do not move. tests/"
                  "test_readers_robust.py::test_separate_runs_are_named_three_at_a_time and "
                  "::test_a_long_where_names_what_the_message_names")),
    Row("rietx.io.formats.dif._MIN_ROWS", "constant", value=3),
    Row("rietx.io.formats.fullprof_ins0._MIN_POINTS", "constant", tier=1, value=4,
        evidence=("the format's own rule: FullProf's Ins = 0 code skips a line whose three "
                  "numbers give fewer than four points (IF(npts < 4) CYCLE, An Introduction "
                  "to the Program FullProf 2000, section FILE.dat), so such a line is header. "
                  "Not run against FullProf 8.20: no deposit file holds one "
                  "(tests/data/README.md, FullProf Ins = 0 fact table)")),
    Row("rietx.io.formats.fullprof_ins8.FIELD_CHARS", "constant", tier=1, value=8,
        evidence=("the width of one field of a FullProf Ins = 8 data record, a format fact: the "
                  "manual reads each block with READ(i_dat,'(10F8.0)') (An Introduction to the "
                  "Program FullProf 2000, section FILE.dat, Ins = 8). No real file was read: the "
                  "NAC8 standard is not vendorable (tests/data/README.md, PSI HRPT pattern files)"),
        grounds="A format's own field width, stated by its specification."),
    Row("rietx.io.formats.fullprof_ins8.FIELDS_PER_ROW", "constant", tier=1, value=10,
        evidence=("the number of fields in one FullProf Ins = 8 data record, the 10 of "
                  "'(10F8.0)' in the manual's Fortran (An Introduction to the Program FullProf "
                  "2000, section FILE.dat, Ins = 8); issue #2019 reads ten to a row off PSI's "
                  "NAC8 standard"),
        grounds="A format's own record length, stated by its specification."),
    Row("rietx.io.formats.gsas.ESD_FIELD_CHARS", "constant", tier=1, value=8,
        evidence=('the width of one field of an ESD bank data record, a format fact: eight '
                  'characters per number, ten to an 80-column record (Larson and Von Dreele '
                  "2004, LAUR 86-748, 'Powder data file formats'; the APS 11-BM Data Formats "
                  "page states 'five pair of numbers per line (8 characters per number)'). Every "
                  'data record of all six real ESD/STD banks on disk is 80 characters with ten '
                  'non-blank fields (gsas.py:915-927, tests/data/README.md § GSAS ESD)'),
        grounds=("A format's own field width, stated by its specification and verified on the "
                 'real files.')),
    Row("rietx.io.formats.gsas.TIME_MAP_FIELD_CHARS", "constant", tier=1, value=8,
        evidence=('the width of one field of a TIME_MAP table record, (10I8) in Fortran terms: '
                  'ten 8-character integers to an 80-column record, the same discipline as an '
                  'ESD record (gsas.py:638-644). The one real file with a table, vnb5053.dat (71 '
                  'rows), is read with it (tests/test_readers.py:1136-1170 synthetic copy, '
                  'tests/data/README.md vnb5053 section for the real file)'),
        grounds="A format's own field width; stated in the GSAS manual's TIME_MAP record."),
    Row("rietx.io.formats.hdf5.MAX_TWO_THETA_DEG", "constant", tier=1, value=180.0,
        evidence="physics: no scattering angle exceeds 180 degrees, so neither end of a 2θ axis may"),
    Row("rietx.io.formats.hdf5.MAX_Q_PER_ANGSTROM", "constant", tier=3, value=30.0,
        evidence=("the maintainer's prototype rules (issue #135), measured on one archive family from one lab; no independent reference"),
        grounds=("The largest Q a found axis may reach and still be taken for a momentum transfer in Å⁻¹. Every reading it lets through raises PATTERN_X_AXIS_ASSUMED. A span that fits both 2θ and Q is read as 2θ, and the warning names Q; a span that fits only Q is refused. So a wrong value costs a refusal or a warning and never misreads a file in silence (accepted 2026-11-17)."),
        approved="2026-11-17"),
    Row("rietx.io.formats.hdf5.MIN_Q_SPAN_PER_ANGSTROM", "constant", tier=3, value=1.0,
        evidence=("the maintainer's prototype rules (issue #135), measured on one archive family from one lab; no independent reference"),
        grounds=("The narrowest span a found axis may have and still be taken for a Q axis. Every reading it lets through raises PATTERN_X_AXIS_ASSUMED. A span that fits both 2θ and Q is read as 2θ, and the warning names Q; a span that fits only Q is refused. So a wrong value costs a refusal or a warning and never misreads a file in silence (accepted 2026-11-17)."),
        approved="2026-11-17"),
    Row("rietx.io.formats.hdf5.MIN_TWO_THETA_SPAN_DEG", "constant", tier=3, value=5.0,
        evidence=("the maintainer's prototype rules (issue #135), measured on one archive family from one lab; no independent reference"),
        grounds=("The narrowest span a found axis may have and still be taken for a powder 2θ scan; a declared axis is never held to it. Every reading it lets through raises PATTERN_X_AXIS_ASSUMED. A span that fits both 2θ and Q is read as 2θ, and the warning names Q; a span that fits only Q is refused. So a wrong value costs a refusal or a warning and never misreads a file in silence (accepted 2026-11-17)."),
        approved="2026-11-17"),
    Row("rietx.io.formats.hdf5.SUB_POISSON_MIN_POINTS", "constant", tier=3, value=100,
        evidence=("the median's own scatter is about 1.2/sqrt(n) of the noise ratio for "
                  "independent points (the half-normal median's standard error); "
                  "neighbouring stencils share a value, so at 100 second-difference "
                  "points the 0.25 threshold sits about five of those below the ratio "
                  "of 1 every measured scan has. Measured: Poisson scans with a peak, "
                  "22 mean counts from 0.02 to 1e4, 3000 draws each at 104 points "
                  "(seed 1), lowest ratio 0.56 (WP-1316 handover, 2026-12-18)"),
        grounds=("A floor under which the check stays silent; a shorter scan is read "
                 "exactly as before. A wrong value costs a missed report on a short "
                 "scan, or a report the null measurement shows does not fire at 100, "
                 "and never a value or a sigma (accepted 2026-12-18, WP-1316)."),
        approved="2026-12-18"),
    Row("rietx.io.formats.hdf5.SUB_POISSON_RATIO", "constant", tier=3, value=0.25,
        evidence=("a measured scan has a noise ratio near 1 and a noise-free one 0. "
                  "Measured (WP-1316 handover, 2026-12-18): the noise-free test reel, a broad-peak "
                  "simulation, and linear and quadratic backgrounds at 1e4 counts all "
                  "read 0.000; Poisson scans with a peak, 22 mean counts from 0.02 to "
                  "1e4, 3000 draws each at 104, 300 and 1000 points, never read below "
                  "0.56. Real whole-count patterns, 26 files under tests/data from about "
                  "eight instruments (lab X-ray from PANalytical, Rigaku, Philips and "
                  "the QARR round robin; D1B and LLB neutrons), read 0.46 to 1.51; the two "
                  "neutron files read 0.46 and 0.57, so a threshold of 0.5 would have "
                  "fired on a measured pattern. Misses, measured: a noise-free pattern "
                  "with no background (12.7 sharp, 0.51 broad), one with 400 peaks (3.4), "
                  "a 3-point moving average of counts (0.45); a 5-point average reads 0.24 "
                  "and counts scaled by s before rounding about sqrt(s). The 26 files "
                  "are development data: the value was chosen on them (0.5 was set "
                  "aside because D1B fired), no held-out set exists, and no real HDF5 "
                  "reel has been measured with this statistic. No Rietveld program "
                  "runs such a check (recall, not searched); the estimator is "
                  "DER_SNR's (Stoehr et al. 2008)"),
        grounds=("Set a factor of four below raw counts' 1 and under the lowest real "
                 "file's 0.46, above the noise-free scan's 0, so a draw of counts "
                 "cannot reach it. It decides "
                 "only whether a warning prints: the values and the Poisson sigma are "
                 "kept either way. A smoothed scan between 0.25 and 1 is not reported "
                 "(accepted 2026-12-18, WP-1316)."),
        approved="2026-12-18"),
    Row("rietx.io.formats.hdf5._HALF_NORMAL_MEDIAN", "constant", tier=1,
        value=0.6744897501960817,
        evidence=("arithmetic: the median of |z| for a standard normal z, the 0.75 "
                  "quantile, which turns a median absolute value into a standard "
                  "deviation (DER_SNR's 1.482602 is its reciprocal)")),
    Row("rietx.io.formats.peaklist._MIN_ROWS", "constant", value=8),
    Row("rietx.io.instrument_profile.INSTPRM_SHL_FLOOR", "constant", tier=1, value=0.002,
        evidence=("GSAS-II's own floor: max(SH/L, 0.002) at GSASIIpwd.py:1645, :1863 and :2806 "
                  '(GSAS-II 5.8.4); the writer only reports it, at '
                  'tests/test_gsas2_instprm.py::test_an_axial_sum_below_gsas_ii_own_floor_is_named')),
    Row("rietx.io.instrument_profile._PRCF_TYPE_3", "constant", tier=1, value=3,
        evidence=('format layout: profile function type 3 (pseudo-Voigt with microstrain) is the '
                  "only one read and the one GSAS-II's own .prm exporter writes "
                  "(G2export_pwdr.py:44, 'PRCF1 3 8'); types 1, 2 and 4 are refused by name "
                  '(tests/test_gsas_prm.py::test_unsupported_prcf_profile_types_are_refused_by_name)')),
    Row("rietx.io.instrument_profile._PRM_BANK", "constant", tier=1, value=1,
        evidence=('format layout: the single bank the reader reads and the writer states; a '
                  'multi-bank file is refused by name '
                  '(tests/test_gsas_prm.py::test_multi_bank_pxcr_is_refused)')),
    Row("rietx.io.instrument_profile._PRM_CENTIDEG", "constant", tier=1, value=100.0,
        evidence=('unit conversion: GSAS stores LX and LY in centidegrees; the writer multiplies '
                  'as the reader divides, and the pair round-trips '
                  '(tests/test_gsas_prm.py::test_write_gsas_prm_round_trips_the_calibration)')),
    Row("rietx.io.instrument_profile._PRM_CENTIDEG_SQUARED", "constant", tier=1, value=10000.0,
        evidence=('unit conversion: GU, GV, GW are a Gaussian variance in centidegrees^2, so the '
                  'squared factor 100^2; round-trip as for _PRM_CENTIDEG, and the .instprm '
                  "reader's twin is tested against GSAS-II's own LaB6 peaks "
                  '(tests/test_gsas2_instprm.py::test_gsas2s_own_lab6_peaks_have_the_width_the_read_instprm_draws)')),
    Row("rietx.io.instrument_profile._PRM_COEFFICIENT_COLUMNS", "constant", tier=1, value=15,
        evidence=('format layout: the PRCF continuation records are 4E15.6, fifteen columns a '
                  "coefficient (GSAS-II's exporter writes '%15.6e' x 4, G2export_pwdr.py:45-46)")),
    Row("rietx.io.instrument_profile._PRM_COEFFICIENT_DIGITS", "constant", tier=1, value=14,
        evidence=('format layout: one of the fifteen columns is kept blank because the reader '
                  'splits continuation records on whitespace; un-reserved, a converged GU of '
                  "43.710000000000996 wrote a file this package's own reader refused (WP-1118, "
                  'recorded in the module comment)')),
    Row("rietx.io.instrument_profile._PRM_CUTOFF", "constant", tier=2, value=0.001,
        evidence=("the value GSAS-II's own .prm exporter writes for the PRCF1 cutoff: 'INS  "
                  "1PRCF1     3    8   0.00100' (GSAS-II 5.8.4, exports/G2export_pwdr.py:44); "
                  "the reader ignores the cutoff, so the writer states GSAS's tail truncation "
                  "for the file's reader only")),
    Row("rietx.io.instrument_profile._PRM_GAUSS_TO_DEG2", "constant", tier=1, value=0.0005545177444479562,
        evidence=('arithmetic: GAUSSIAN_VARIANCE_TO_FWHM_SQUARED (8 ln 2) / 100^2, the ratio of '
                  'FWHM^2 in degrees^2 to variance in centidegrees^2; the same factor the '
                  ".instprm path measures against GSAS-II's LaB6 output "
                  '(tests/test_gsas2_instprm.py::test_the_reader_takes_gsas2s_variance_to_rietxs_fwhm_squared)')),
    Row("rietx.io.instrument_profile._PRM_PER_RECORD", "constant", tier=1, value=4,
        evidence='format layout: four coefficients to a PRCF continuation record (4E15.6)'),
    Row("rietx.io.projects.fullprof._CELL_TIE_MULTIPLIER_TOL", "constant", value=1e-06),
    Row("rietx.io.projects.fullprof._DISPERSION_ATOL_E", "constant", value=0.01),
    Row("rietx.io.projects.fullprof._MAGNETIC_MATCH_ATOL", "constant", value=0.0001),
    Row("rietx.io.projects.fullprof._NAM_WIDTH", "constant", tier=1, value=4,
        evidence=("format layout: LINE 12's NAM is 'Character A4' (FullProf manual); measured: a "
                  "five-character GD157 stops FullProf 8.20's parse; the writer refuses longer "
                  'isotope names (tests/test_projects_fullprof.py near :2416, the '
                  'NAM-over-four-characters row)')),
    Row("rietx.io.projects.fullprof._OCCUPANCY_REFUSED_FROM", "constant", tier=3, value=0.005,
        evidence=("the maintainer's ruling of 2026-12-22 (WP-2006 Ruling 7): an Occ off by less "
                  "than 0.5 % is read with a warning, and one off by 0.5 % or more is refused. "
                  "0.5 % is the band the reader has always read; the error the gate exists to "
                  "catch, a wrong origin, is a factor of two, and 1/48 typed as 0.0208 is off by "
                  "0.16 %. No file on disk lies between 0.002 % and 0.5 % "
                  "(docs/wp/2006-batch/tiers.md), so no real file tests the number; "
                  "synthetic ones test both sides (tests/test_projects_fullprof.py::"
                  "test_an_occ_off_by_half_a_percent_or_more_is_refused)"),
        grounds=("Between a rounding and an origin error the data cannot settle what an unequal "
                 "Occ means. A wrong value moves a phase between a refusal and "
                 "FULLPROF_OCCUPANCY_UNEQUAL, and both name the ratios. A caller passing "
                 "diagnostics= is told of any two sites that differ by more than their two "
                 "printings allow; a site built in code states no printing and "
                 "raises nothing (ruled 2026-12-22, WP-2006)."),
        approved="2026-12-22"),
    Row("rietx.io.projects.fullprof._OCCUPANCY_RTOL", "constant", value=0.005),
    Row("rietx.io.projects.fullprof._RHOMBOHEDRAL_ANGLE_ATOL", "constant", value=0.01),
    Row("rietx.io.projects.fullprof._RHOMBOHEDRAL_LENGTH_RTOL", "constant", value=0.001),
    Row("rietx.io.projects.fullprof._USER_B_ATOL_FM", "constant", value=0.001),
    Row("rietx.io.projects.topas_input.CALC_POINTS_PER_FWHM", "constant", value=16),
    Row("rietx.io.projects.topas_input.DEFAULT_RADIUS_MM", "constant", value=217.5),
    Row("rietx.io.projects.topas_input._BESSEL_SWITCH", "constant", tier=1, value=3.75,
        evidence=("published: Abramowitz & Stegun (1964) NBS AMS 55 eqs 9.8.1-9.8.4, the closest TOPAS spelling of e^(-x)(I0 + I1), which has no Bessel function; within 3.6e-8 of i0e + i1e (tests/test_topas_whole_input.py::test_the_written_laue_factor_is_within_its_stated_bound)")),
    Row("rietx.io.projects.topas_input._I0_LARGE", "constant", tier=1, value=(0.39894228, 0.01328592, 0.00225319, -0.00157565, 0.00916281, -0.02057706, 0.02635537, -0.01647633, 0.00392377),
        evidence=("published: Abramowitz & Stegun (1964) NBS AMS 55 eqs 9.8.1-9.8.4, the closest TOPAS spelling of e^(-x)(I0 + I1), which has no Bessel function; within 3.6e-8 of i0e + i1e (tests/test_topas_whole_input.py::test_the_written_laue_factor_is_within_its_stated_bound)")),
    Row("rietx.io.projects.topas_input._I0_SMALL", "constant", tier=1, value=(1.0, 3.5156229, 3.0899424, 1.2067492, 0.2659732, 0.0360768, 0.0045813),
        evidence=("published: Abramowitz & Stegun (1964) NBS AMS 55 eqs 9.8.1-9.8.4, the closest TOPAS spelling of e^(-x)(I0 + I1), which has no Bessel function; within 3.6e-8 of i0e + i1e (tests/test_topas_whole_input.py::test_the_written_laue_factor_is_within_its_stated_bound)")),
    Row("rietx.io.projects.topas_input._I1_LARGE", "constant", tier=1, value=(0.39894228, -0.03988024, -0.00362018, 0.00163801, -0.01031555, 0.02282967, -0.02895312, 0.01787654, -0.00420059),
        evidence=("published: Abramowitz & Stegun (1964) NBS AMS 55 eqs 9.8.1-9.8.4, the closest TOPAS spelling of e^(-x)(I0 + I1), which has no Bessel function; within 3.6e-8 of i0e + i1e (tests/test_topas_whole_input.py::test_the_written_laue_factor_is_within_its_stated_bound)")),
    Row("rietx.io.projects.topas_input._I1_SMALL", "constant", tier=1, value=(0.5, 0.87890594, 0.51498869, 0.15084934, 0.02658733, 0.00301532, 0.00032411),
        evidence=("published: Abramowitz & Stegun (1964) NBS AMS 55 eqs 9.8.1-9.8.4, the closest TOPAS spelling of e^(-x)(I0 + I1), which has no Bessel function; within 3.6e-8 of i0e + i1e (tests/test_topas_whole_input.py::test_the_written_laue_factor_is_within_its_stated_bound)")),
    Row("rietx.io.projects.topas_input._LAUE_SPELLING_REL", "constant", tier="invariant", value=3.6e-08,
        evidence=("a measured bound quoted in the file's head note; it decides nothing (tests/test_topas_whole_input.py::test_the_written_laue_factor_is_within_its_stated_bound)")),
    Row("rietx.io.projects.topas_input._SABINE_NEUTRON", "constant", tier=1, value=0.01,
        evidence=("physics: (1 fm in A)^2 x 1e8 A^2/um^2 = 1e-10 x 1e8, for a neutron |F|^2 in fm^2; "
                  "the writer restates rietx's model.extinction._NEUTRON_XPOL so TOPAS computes "
                  "rietx's extinction")),
    Row("rietx.io.projects.topas_input._SABINE_XPOL", "constant", tier=1, value=0.079411,
        evidence=("physics: (r_e x 1e4 A/um)^2 with r_e = 2.8180 fm is 0.079411 (CODATA's r_e gives "
                  "0.0794079, 3.9e-5 below; the constant keeps the 2.8180 fm of GSAS-II's own value, "
                  "named at model/extinction.py:103; Sabine, Von Dreele & Jorgensen 1988, Acta Cryst. "
                  "A44, 374); the writer restates rietx's model.extinction._XPOL so TOPAS computes "
                  "rietx's extinction")),
    Row("rietx.io.projects.topas_input._TCH_ETA", "constant", tier=2, value=(1.36603, -0.47719, 0.11116),
        evidence=('Thompson, Cox & Hastings (1987), J. Appl. Cryst. 20, 79, the eta polynomial '
                  '(1.36603, -0.47719, 0.11116); equal to model.profiles.pseudovoigt._TCH_ETA '
                  '(checked 2026-11-17), which tests/test_manual.py pins against the manual; the '
                  'TOPAS Technical Reference prints 0.1116 for the cubic term, which the writer '
                  'deliberately does not use')),
    Row("rietx.io.projects.topas_input._TCH_GAMMA", "constant", tier=2, value=(2.69269, 2.42843, 4.47163, 0.07842),
        evidence=('Thompson, Cox & Hastings (1987), J. Appl. Cryst. 20, 79, the gamma polynomial '
                  '(2.69269, 2.42843, 4.47163, 0.07842); equal to '
                  'model.profiles.pseudovoigt._TCH_GAMMA (checked 2026-11-17)')),
    Row("rietx.io.projects.topas_tof.BARN_PER_FM2", "constant", tier=1, value=0.01,
        evidence=("arithmetic: 1 fm^2 = 0.01 barn, the unit factor between rietx's |F|^2 (b in "
                  "fm) and TOPAS's (b in barn); measured with TOPAS v6 as a black box, TOPAS = "
                  "rietx x 0.01/sin(theta_bank) per d-group to |ln dev| <= 1.3e-7 (Si and NiO, "
                  "tests/data/README.md, TOPAS time of flight; "
                  "tests/test_projects_topas_tof.py::test_the_scale_is_converted_by_the_measured_factor)")),
    Row("rietx.io.projects.topas_tof.LN1000", "constant", tier=1, value=6.907755278982137,
        evidence=("arithmetic on the foreign format's definition: TOPAS states a time-of-flight "
                  "exponential by where it falls to 1e-3, so its rate is ln(1000) times the "
                  "stated coefficient (TOF_Exponential) or ln(1000)/c (exp_conv_const); measured "
                  "with TOPAS v6 as a black box, exp_conv_const = -Ln(0.001)/0.05 gives 0.0500000 "
                  "per us at every d (tests/data/README.md, TOPAS time of flight; "
                  "tests/test_projects_topas_tof.py::test_exp_conv_const_is_a_rate_by_its_sign)")),
    Row("rietx.io.projects.topas_tof._D_SAMPLE_COUNT", "constant", tier=1, value=17,
        evidence=("arithmetic: a sum of n distinct real powers of d has at most n - 1 positive "
                  "roots (Descartes' rule of signs for generalised polynomials), so a file's "
                  "power-law law and rietx's agree at 17 distinct positive d only if they are "
                  "one law, for any pair with 17 distinct powers between them (the theorem counts "
                  "exact zeros; the check itself runs at _EXACT, a rounding floor); the bases "
                  "fitted "
                  "have at most four terms (topas_tof._exact_fit's callers: calibration 1, d, "
                  "d^2, 1/d; widths 1, d^2, d^4 and 1, d, d^2; rates 1 and 1/d or 1/d^4)")),
    Row("rietx.io.projects.topas_tof._D_SAMPLE_RANGE", "constant", tier=3, value=(0.25, 8.0),
        evidence=("the d range (A) over which a file's law is judged against rietx's, read or "
                  "refused; it decides only for a law that is not a sum of powers of d (an Exp "
                  "or Ln of D_spacing), which agreement at _D_SAMPLE_COUNT points settles "
                  "anywhere; chosen to cover every bank in the archive the reader was built "
                  "on, whose reflections lie inside it; measured on that archive only, "
                  "untested beyond it"),
        grounds=("A domain bound of rietx's choosing: no physics fixes where a time-of-flight "
                 "reflection may fall, and a law that differs from rietx's only below 0.25 A "
                 "or above 8 A would be read as rietx's there.  Read-or-refuse on a law is an "
                 "action, and a refiner is named against the fixed range: one who judges over "
                 "the bank's own d range, from start_X/finish_X and the calibration.  That "
                 "refiner differs from rietx in two ways: a law that departs from rietx's only "
                 "outside 0.25 to 8 A is read here in silence and judged there, and a law "
                 "exact on the bank's range but not on 0.25 to 8 A is refused here and read "
                 "there.  Both need a term that is not a power of d, below 1e-9 relative on "
                 "one interval and above it on the other; no test law has one.  Judging over "
                 "the bank's own range is a design for its own change. "
                 "Ruling: #1548, review round 3 of 2026-11-25 (pullrequestreview-6055554267), "
                 "item 2, where the generality judge confirmed tier 3; a refusal threshold's "
                 "approval is the maintainer's (Mike, #1636, 2026-12-17), the judge's check "
                 "its evidence. "
                 "Ruled by Mike on PR #2335."),
        approved="2026-12-17"),
    Row("rietx.io.projects.topas_tof._EXACT", "constant", tier=1, value=1e-09,
        evidence=("numerical floor: the relative residual under which a file's law counts as "
                  "rietx's (topas_tof._exact_fit) and a declared value as the evaluated one "
                  "(math.isclose); both sides are double precision end to end, so this is "
                  "rounding.  Measured 2026-11-25 over every law the TOPAS time-of-flight tests "
                  "read (tests/test_projects_topas_tof.py, tests/test_tof_topas_synthetic.py): "
                  "139 basis fits, largest accepted residual 9.7e-15, smallest refused 3.4e-4 "
                  "(test_a_calibration_that_is_not_the_four_term_relation_is_refused); 43 "
                  "declared-value checks, largest accepted 8.3e-12, smallest refused 0.31 "
                  "(test_phases_of_one_bank_stating_different_shapes_are_refused)")),
    Row("rietx.io.projects.topas_tof._TAIL_EFOLDS", "constant", tier=3, value=9.210340371976182,
        evidence=("derived: -ln(model.forward_tof.TOF_WINDOW_AREA_TOL), imported, with no free "
                  "factor, the twin of forward_tof.TAIL_EFOLDS; sizes the tail term of the "
                  "written extra_X (topas_tof._extra_x adds 6 sigma and 10 gamma beside it), so "
                  "TOPAS generates every reflection whose tail rietx's frozen window keeps "
                  "inside the range (a peak 20 us below start_X: 6e-3 of the maximum missing on "
                  "the TOPAS side until extra_X was set, tests/data/README.md; "
                  "tests/test_projects_topas_tof.py::test_the_writer_names_the_extra_range_rietx_keeps)"),
        grounds=("Derived from forward_tof.TOF_WINDOW_AREA_TOL with no free factor, so it "
                 "inherits that row's tier and grounds (approved 2026-11-17), as "
                 "forward_tof.TAIL_EFOLDS does; imported rather than respelled so one retune "
                 "moves the window and the written extra range together (#1548 round-2 "
                 "item 4). "
                 "Ruling: #1548, the maintainer's tier-3 approvals of 2026-11-17 "
                 "(issuecomment-6963317985) for the inherited tier, and review round 3 of "
                 "2026-11-25 (pullrequestreview-6055554267), item 3, for this row's approval."),
        approved="2026-11-25", approved_by="checked"),
    Row("rietx.io.readers.TWO_THETA_MAX_DEG", "constant", tier=1, value=180.0,
        evidence=('180.0 degrees: no scattering angle exceeds it, since 2theta is the angle '
                  'between the incident and scattered beams, so an axis running past it is not '
                  '2theta (readers.py:217-218, refusal at readers.py:234-258). A physical bound. '
                  'tests/test_readers_robust.py::test_an_axis_past_180_degrees_is_refused_naming_the_file_and_reader '
                  '(xy and gsas files at 8000 and 17000 centidegrees). Probe (2026-11-17, '
                  'probe_axis.py): of the 112 readable files of tests/data none is refused, and '
                  'the largest end is 167.75 degrees'),
        grounds='A geometric limit of the scattering angle, not a tuned number.'),
    Row("rietx.model.absorption.CYLINDER_MU_R_MAX", "constant", tier=2, value=1.0,
        evidence=("Rouse, Cooper, York & Chakera (1970) Acta Cryst. A26, 682: fit domain 0 <= µR <="
                  " 1 (docstring); gates a warning only")),
    Row("rietx.model.absorption._A1", "constant", tier=2, value=1.7133,
        evidence=("Rouse et al. (1970) Acta Cryst. A26, 682, eq 2 (docstring); quadrature of ITC "
                  "6.3.3.4 reproduces the paper's 0.0035 bound (tests/test_absorption.py:195)")),
    Row("rietx.model.absorption._A2", "constant", tier=2, value=-0.0927,
        evidence=("Rouse et al. (1970) Acta Cryst. A26, 682, eq 2 (docstring); quadrature of ITC "
                  "6.3.3.4 reproduces the paper's 0.0035 bound (tests/test_absorption.py:195)")),
    Row("rietx.model.absorption._B1", "constant", tier=2, value=-0.0368,
        evidence=("Rouse et al. (1970) Acta Cryst. A26, 682, eq 2 (docstring); quadrature of ITC "
                  "6.3.3.4 reproduces the paper's 0.0035 bound (tests/test_absorption.py:195)")),
    Row("rietx.model.absorption._B2", "constant", tier=2, value=-0.375,
        evidence=("Rouse et al. (1970) Acta Cryst. A26, 682, eq 2 (docstring); quadrature of ITC "
                  "6.3.3.4 reproduces the paper's 0.0035 bound (tests/test_absorption.py:195)")),
    Row("rietx.model.compiled.KERNEL_ABI", "constant", tier=1, value=1,
        evidence=("arithmetic: interface version (the wheel's major), moves only with a signature "
                  "change; test_a_wheel_of_another_interface_is_declined_by_both_numbers")),
    Row("rietx.model.compiled.MAX_TERMS", "constant", tier=1, value=4,
        evidence=("arithmetic: the kernel signature has four term slots and _peak_chain_column "
                  "builds four (I, pos, width, mixing); "
                  "test_the_scatter_declines_an_arity_it_was_not_written_for")),
    Row("rietx.model.compiled.SPELL_BASIS", "constant", tier=1, value=1,
        evidence=("arithmetic: enum naming one of two associations of one expression; "
                  "test_the_forward_and_the_bases_keep_their_separate_spellings")),
    Row("rietx.model.compiled.SPELL_FORWARD", "constant", tier=1, value=0,
        evidence=("arithmetic: enum naming one of two associations of one expression; "
                  "test_the_forward_and_the_bases_keep_their_separate_spellings")),
    Row("rietx.model.compiled._NS_PER_CONTACT", "constant", tier="invariant", value=1.0,
        evidence=("A work estimate that only decides whether a call is split across the "
                  "pool; reflections and replicas are disjoint rows, and "
                  "tests/test_solve_kernels.py::test_a_split_call_lands_on_the_inline_bits "
                  "holds a four-worker split bit-identical to the inline call for all three "
                  "solve kernels.")),
    Row("rietx.model.compiled._NS_PER_IMAGE", "constant", tier="invariant", value=7.5,
        evidence=("A work estimate that only decides whether a call is split across the "
                  "pool; reflections and replicas are disjoint rows, and "
                  "tests/test_solve_kernels.py::test_a_split_call_lands_on_the_inline_bits "
                  "holds a four-worker split bit-identical to the inline call for all three "
                  "solve kernels.")),
    Row("rietx.model.compiled._THREAD_MIN_NS", "constant", tier="invariant", value=100000.0,
        evidence=("answer-invariant: rows are disjoint and each computed whole in one chunk; "
                  "tests/test_compiled_kernels.py::test_a_split_call_lands_on_the_inline_bits; "
                  "the scatter splits by column, each whole in one task: "
                  "tests/test_compiled_kernels.py::test_many_columns_land_on_the_one_column_bits")),
    Row("rietx.model.extinction._ARG_SHIFT", "constant", tier="invariant",
        value=1.1754943508222875e-38,
        evidence=("answer-invariant: x + 2^-126 == x in fp64 for x >= 2^-72, and below that E_L "
                  "rounds to 1 either way, so no selected value moves; it only sets the slope "
                  "at x = 0 to -1/2, where numpy would read 0/0 and jax and torch +1/2 (WP-2044); "
                  "tests/test_extinction.py::test_laue_shift_never_moves_a_value_that_is_actually_selected")),
    Row("rietx.model.extinction._NEUTRON_XPOL", "constant", tier=1, value=0.01,
        evidence=("physics: Sabine's x = (K N_c lambda F D)^2 (Sabine 1988, Acta Cryst. A44, 368, "
                  "p. 371; Sabine, Von Dreele & Jorgensen 1988, Acta Cryst. A44, 374, eq. 6) with F "
                  "in fm (1e-5 A) and ext = (KD)^2 in um^2 (1e8 A^2) gives 1e-10 x 1e8 = 0.01; no "
                  "polarisation factor for neutrons (tests/test_extinction.py)")),
    Row("rietx.model.extinction._XPOL", "constant", tier=1, value=0.079411,
        evidence=("physics: (r_e x 1e4 A/um)^2 with r_e = 2.818 fm is 0.079411; GSAS-II 5.8.4 "
                  "GSASIIstrMath.GetPwdrExt uses the same value (checked)")),
    Row("rietx.model.forward.AXIAL_SIZING_FLOOR", "constant", tier=3, value=0.02,
        evidence=("window and node sizing floor for S/L, H/L freed from zero; fails: sized at 0.02, "
                  "a stage reaching 0.05/0.05 leaves 0.27 of the peak maximum (15 nodes; bar 7.2e-4) "
                  "and drops up to 19.5 % of a peak area (tests/test_lab_instrument.py, the axial "
                  "floor block); 0.05 passes at 1.25-1.8x fit time, mostly because the floor also "
                  "applies to every positive ratio below it; the error is transient, since the next "
                  "stage recompiles, and the answers of the floors 0.02 and 0.05 differ by 0.229, "
                  "0.516 and 0.380 plain esd on LaB6, FAP and cpd-1a without the closing stage and "
                  "by 0.007, 0.002 and 0.138 behind it, cpd-1a's 0.138 being 0.010 since the "
                  "width twin hold (tests/test_staged_start_invariance.py; WP-2002, "
                  "2026-10-21); since WP-2012 held "
                  "H/L, SRM 660c reads 0.602 plain esd on u behind it, a strict xfail: the 0.05 "
                  "floor's closing stage starts past the (333)/(511) Ka2 row of the Gamma_G^2 cone "
                  "and drops it, so the two arms stop on two rows of the cone; the floor only moves "
                  "where that stage starts: floor 0.03 starts it on the Ka2 face and lands 0.024 "
                  "plain esd on w from the shipped answer, floor 0.04 starts it past the face, "
                  "drops the row and lands 0.524 on u (WP-2084, re-measured 2026-12-05 on a main "
                  "that moved the 2026-11-16 numbers, 0.582 and 0.442 on w)"),
        grounds=("A numerical setting whose domain test fails over part of the domain it claims; "
                 "tier 3 under B10 option 2 (ruled 2026-10-19).  The seventh round's Q2 (ruled "
                 "2026-10-21) left it alone if it passed behind the closing stage; today it "
                 "passes on FAP and cpd-1a (0.010) and misses on LaB6 (SRM 660c, 0.602 plain "
                 "esd from the cone face), one family, so it stays here; the eighth round "
                 "(ruled 2026-10-22) keeps it at tier 3 for WP-2017's second pass over a "
                 "refine-from-zero floor of its own.  Grounds re-worded to these facts and the "
                 "approval re-dated, tier kept (maintainer, 2026-11-17)."),
        approved="2026-11-17"),
    Row("rietx.model.forward.AXIAL_SL_START", "constant", tier=3, value=0.02,
        evidence=("where a stage starts S/L when it frees one sitting on zero (WP-1955); no code "
                  "needs it to equal AXIAL_SIZING_FLOOR, which compile_model reads as "
                  "max(value, floor): moving the start alone over 0.05, 0.02, 0.01, 0.005, 0.002 "
                  "and 0.001 returned S/L 0.0453117 +- 0.00018 and Rwp 0.06304 every time (one "
                  "pattern, #1075 repro 1 under lab_bragg_brentano, the review of #1372); fails "
                  "where the pair starts equal: synthetic rutile at lab counts (strongest line "
                  "about 68 000), a stage freeing only the two ratios from 0/0, ended on the "
                  "S/L = H/L line in 4 of 8 fits when both started at 0.02 (truths 0.05/0.01 and "
                  "0.035/0.025, four seeds each) and in 0 of 8 from 0.02/0.01 "
                  "(tests/test_lab_instrument.py::test_two_lifted_apertures_do_not_stop_on_the_"
                  "equal_line); real data: no number moved by more than 0.02 esd (LaB6, FAP, "
                  "cpd-1a, the review's table); start invariance (WP-1955 task 6, "
                  "tests/test_staged_start_invariance.py): S/L lifted from zero to 0.002 or 0.005 "
                  "instead moved no non-background row by more than 6e-4 plain esd on SRM 660c "
                  "LaB6, FAP, cpd-1a and APS 11-BM Si 640c (S/L and H/L tied equal, answer 0.00242, a "
                  "tenth of the start; all four are development data), and TRF with no lift lands within 0.10 plain esd of the lifted answer on "
                  "the three it leaves zero on; on 11-BM the 0.02 start costs iterations, 130 "
                  "against 69 and 71, never the answer"),
        grounds=("A starting value for a degenerate-at-zero column, tier 3: the answer's "
                 "invariance to the start is measured on four real families from three "
                 "laboratories and a synchrotron (WP-1955 task 6), and the equal-line failure "
                 "on synthetic rutile.  A literal of its own, not AXIAL_SIZING_FLOOR's "
                 "row, following the 2026-11-03 ruling on NOMINAL_AXIAL_APERTURE: a retune of "
                 "the floor by WP-2017 cannot move a start."),
        approved="2026-11-17"),
    Row("rietx.model.forward.AXIAL_HL_START", "constant", tier=3, value=0.01,
        evidence=("where a stage starts H/L when it frees one sitting on zero (WP-1955), half "
                  "of S/L's so that a pair lifted together does not sit on the S/L = H/L line, "
                  "where the pattern's symmetry makes the two columns identical and a step keeps "
                  "them equal; from 0.02/0.01 the true pair was reached in 8 of 8 fits on "
                  "synthetic rutile at lab counts, against 4 of 8 from 0.02/0.02 (the review of "
                  "#1372; tests/test_lab_instrument.py); a start that would equal the partner's "
                  "value takes the other ratio's number (forward.axial_lift_start)"),
        grounds=("A starting value, tier 3 on the same grounds as AXIAL_SL_START.  On real "
                 "data its number is reached only as S/L's start beside a declared H/L of "
                 "0.02 (FAP, invariant to the start under WP-1955 task 6); no shipped "
                 "protocol lifts H/L.  The profile is symmetric in the pair, so H/L lifted alone "
                 "mirrors FAP's measured arm; both lifted together has synthetic evidence only."),
        approved="2026-11-17"),
    Row("rietx.model.forward.AXIAL_NODE_STEP", "constant", tier=3, value=3e-06,
        evidence=("the step of the second-order forward difference giving a node's derivative "
                  "with respect to an aperture, from a scan against jax's exact column (WP-1955): "
                  "below it rounding grows as 1/h, above it the h^2 term; at one zero aperture "
                  "1e-7 sat 8.9e-3 rel-L2 off and 3e-6 sits 5.3e-4, and at interior apertures "
                  "every step from 3e-7 to 1e-5 is under 2e-7; it moves fits (the goldens "
                  "re-captured); WP-1955 task 6: at apertures 0.001 to 0.005, both nonzero, on a "
                  "synthetic LaB6 state at 11-BM's wavelength the "
                  "columns meet jax's to 2.4e-6, and under the xi cap (S/L + H/L above tan 2theta "
                  "at LaB6 (100)) to 4e-9; one aperture on zero beside a partner of 0.001 to "
                  "0.005 is a column 1e-10 of the largest that no reference resolves"),
        grounds=("A numerical setting scanned on the apertures the suite carries and tested at "
                 "0.001 to 0.005 with both apertures nonzero and under the xi cap (WP-1955 task 6); "
                 "tier 3, the same stance "
                 "as FD_STEP's row.  Untested where |S/L - H/L| itself passes tan 2theta: jax "
                 "returns NaN there, so no exact reference exists (WP-1955 task 11)."),
        approved="2026-11-17"),
    Row("rietx.model.forward.HKL_INTENSITY_START_FLOOR", "constant", tier=3, value=1.0,
        evidence=("the floor of flat_intensity_start, max(median(y_obs), 1.0), the flat start "
                  "of every Le Bail and Pawley block and of report layer 0's Le Bail gap "
                  "(WP-2062).  The flat form is practice, and 1.0 sits inside it: TOPAS starts "
                  "each Pawley intensity at 1, GSAS-II at 100 (docs/practice.md); the median "
                  "scaling is rietx's.  A Le Bail partition multiplies the start away in its "
                  "first cycle, so there the floor only keeps a median of 0 from a 0/0 start.  "
                  "A Pawley first stage also reads the start as each overlap group's restraint "
                  "scale, and the floor binds on data under one count.  Measured 2026-12-02, a "
                  "one-stage Pawley fit (background, zero, cell, widths) with pattern, sigma "
                  "and background divided by the maximum count, the floor binding against the "
                  "floor at 1e-30, and both against counts, on three families differing in "
                  "instrument, real or simulated counts and overlap groups: synthetic lab "
                  "fluorapatite, (6 0 2) off the data (tests/test_pawley.py); GSAS-II's lab "
                  "FAP.XRA, four overlap groups; 11-BM NAC, synchrotron.  Rwp equal to 1e-6 on "
                  "all three, every parameter within 8e-4, 7e-4 and 2e-3 esd of the counts "
                  "fit.  Failing case, a cost: on NAC the binding floor took 55 iterations "
                  "against 21.  The Cu-LaB6 x1e-3 and x1e-6 runs of 2026-12-01 compared the "
                  "Le Bail seed with this start, and the max-1 screens (CPD corundum, a "
                  "synthetic monoclinic cell) compared trees, so neither isolates the floor.  "
                  "All development data; the reference is the counts fit, which verifies "
                  "unit-independence and validates nothing"),
        grounds=("A starting value with no stated source, on index_pattern's and the "
                 "extinction screen's default paths since WP-2011 and WP-2076.  Kept on the "
                 "mechanical ground (three families, the answer unmoved where it binds) and "
                 "the judgement ground: no competent refiner is named who would act on the "
                 "start's value, since the converged fit does not read it.  Tier 3, not 1: "
                 "the start is a first stage's group restraint scale, in count units where "
                 "the floor binds, the class WP-2311 Finding 4 names."),
        approved="2026-12-02", approved_by="checked"),
    Row("rietx.model.forward.LEBAIL_INTENSITY_FLOOR", "constant", tier=1, value=1e-10,
        evidence=("numerical floor: keeps a partitioned intensity positive so the next cycle's "
                  "share of the point is defined; ten orders under one count, and the partition's "
                  "value since before WP-1542 named it")),
    Row("rietx.model.forward.LEBAIL_NEWTON_DECREMENT", "constant", tier="invariant",
        value=2e-9,
        evidence=("answer-invariant: the Newton decrement at which a Le Bail partition stops, "
                  "the squared distance left in the intensities' esds (4.5e-5 esd), scaled by "
                  "the data's variance per unit of intensity; "
                  "tests/test_lebail_cycles.py::test_the_tolerance_meets_its_bar compares each "
                  "fit's answer with a solve stopped on rounding alone (the constant at 0) on "
                  "six patterns, 1e-8 to 4e-6 sigma against a bar of 0.1, and "
                  "test_the_answer_does_not_read_the_datas_units holds #740's pattern scaled "
                  "by 1e-9 to 1e-6 sigma")),
    Row("rietx.model.forward.LEBAIL_NEWTON_START_SHARE", "constant", tier="invariant",
        value=1e-3,
        evidence=("answer-invariant: where a Le Bail partition hands over from Richardson-Lucy "
                  "cycles to projected Newton on a convex problem, so it moves the cost and not "
                  "the fixed point; tests/test_lebail_cycles.py::"
                  "test_the_hand_over_to_newton_decides_no_answer holds 1e-2 and 1e-4 to the "
                  "same objective (1e-13 relative) and curve (1e-3 sigma) on #740's pattern "
                  "and on BT-1 LaMnO3, where 60-84 reflections sit on the floor, while the stop "
                  "is met under the cap; "
                  "the WP-2316 probe's value, from a flat start a Newton step only doubles y "
                  "where y is far below the data")),
    Row("rietx.model.forward.MAGNETIC_SIZING_FLOOR", "constant", tier=3, value=0.1,
        evidence=("invariant behind the closing stage only: a magnetic width freed from "
                  "zero is drawn on windows sized at the floor, which lose 3.2 and 4.1 % of a "
                  "magnetic peak at the planted 0.22 and 0.30 deg against 2 %, and the closing "
                  "stage recompiles at the width reached; the preset's answer with the floor "
                  "shipped and at the planted width agrees to 0.000 plain esd (0.031 before the "
                  "closing stage), on the synthetic MnF2 round trip, one family "
                  "(tests/test_magnetic_width.py); the magnetic default solve's ranked trials (its "
                  "winner runs one on a solved verdict since 2026-10-22; the default solve frees "
                  "no magnetic width), a plan with closing_window_tol=None and a "
                  "stage run by hand have none, and a plan "
                  "ending on the stage that frees the width keeps the clipping: 0.07, 0.17 and "
                  "0.57 esd on the moment (WP-2002, the seventh round's Q2, 2026-10-21)"),
        grounds=("A numerical setting whose domain test passes behind the closing stage and "
                 "fails on the paths without one; tier 3 under B10 option 2 (ruled 2026-10-19), "
                 "the value left alone under the seventh round's Q2 (ruled 2026-10-21).  It was "
                 "first recorded invariant, a class with no conditional form (the generality "
                 "judge, 2026-10-22)."),
        approved="2026-10-21"),
    Row("rietx.model.forward.PAWLEY_GROUP_SCALE_FLOOR_REL", "constant", tier=1, value=1e-4,
        evidence=("numerical floor (WP-2311): an overlap group's restraint scale is never "
                  "under this fraction of its phase's largest on-data intensity, so it is "
                  "relative to the phase and never read off a seed the partition emptied; "
                  "it replaced an absolute 1e-10 that weighed an emptied group's rows at 5e9 "
                  "and left its sum where the seed put it.  Synthetic LaB6, declared background "
                  "1x, 10x and 100x the data: every value from 1 to 1e-8 gives the true start's "
                  "fit (cost 3415.253, the same widths), 1e-9 locks again; the scale test in "
                  "tests/test_pawley.py pins the answer under a background start 100x high and "
                  "under intensity and sigma rescaled by 1e-3.  Since WP-2062 set "
                  "PAWLEY_OVERLAP_LAMBDA to 0 it binds only where a caller weights the rows, "
                  "which that test does")),
    Row("rietx.model.forward.PAWLEY_OFF_DATA_SCALE_FLOOR", "constant", tier=3, value=1.0,
        evidence=("WP-1459 (outside PR #453): the off-data ridge is as wide as the phase's "
                  "largest on-data intensity; the floor of 1 has no stated source and binds "
                  "only where that intensity is under 1 or absent; inline in "
                  "build_pawley_restraint until the B14 lift.  WP-2011 probe 9 (2026-10-28): "
                  "with each pattern and its sigma divided by the maximum count, the ridge's "
                  "scale fell to 0.005-0.095 on 11-BM NAC, GSAS-II FAP and CPD corundum and "
                  "zircon, and to 0 on two synthetic LaB6 wrong cells, so the floor bound; "
                  "on those six no unmatched count, status or Rwp moved.  Over all 14 cells "
                  "no unmatched count or status moved and Rwp moved by at most 2e-4, bar "
                  "synthetic LaB6's truth (0.164 to 0.262), which carries no off-data "
                  "reflection, so not the floor: a unit dependence left to WP-2062 (WP-2311 "
                  "found it was the declared background's start, not a unit dependence).  "
                  "WP-2062 (2026-12-04, docs/wp/2062-probe/tier3_constants.py), the Pawley "
                  "fit a GUI Adopt or typed cell opens, on SRM 660c, 11-BM NAC and its cell "
                  "redescribed monoclinic, GSAS-II FAP, CPD corundum, zircon and fluorite, "
                  "PbSO4 X-ray (Hill 1992) and a synthetic P 21/c: the floor at 1e-6 and 1e3 "
                  "on the counts (1e3 binds wherever the largest on-data intensity is 48-353, "
                  "six of the seven cases that carry off-data reflections) and at 1e-6 against 1 with pattern and sigma divided by "
                  "the maximum (the ridge's scale 0.006-0.11, so 1 binds by 9-160x) moved "
                  "every cell, zero and width row by under 0.002 esd and every intensity by "
                  "under 0.012 esd; the extinction screen on five cases kept every best class, "
                  "abstention and ranking; probe 9 re-run on that tree moved no status or "
                  "count, bar zircon's scaled run, whose picker found 79 peaks against 78.  "
                  "Failing case: none found; a phase with no on-data reflection at all, where "
                  "the floor is the whole ridge, is not measured.  Data status: the four real "
                  "families it can act on (11-BM NAC, FAP, CPD, PbSO4) are long-used "
                  "acceptance data, so development data; the synthetic is rietx's own "
                  "generator"),
        grounds=("On index_pattern's default path since WP-2011, where a validation fit "
                 "carries off-data reflections (four of probe 9's nine true cells, two of "
                 "its four wrong cells): acts only on reflections outside the data, "
                 "whose intensity nothing constrains, and binding on a pattern scaled to a "
                 "maximum of 1 moved none of the validation's readings; kept at 1.0 (WP-2011 "
                 "ruling 3, 2026-10-28).  Since WP-2062 moved every structure-free site to "
                 "Pawley it also reaches every fit a GUI Adopt or typed cell opens, every "
                 "extinction-screen fit and the fit the skill sends an agent to first; "
                 "re-measured there over nine decades and kept; generality review holds, "
                 "and WP-2311's question whether the floor should be relative closes on that "
                 "measurement (WP-2062, 2026-12-04)."),
        approved="2026-12-04", approved_by="checked"),
    Row("rietx.model.forward.PAWLEY_OVERLAP_FWHM_FRAC", "constant", tier=3, value=0.5,
        evidence=("WP-0306: 'the point past which least squares cannot apportion intensity'; LaB6 "
                  "only (synchrotron and Cu, tests/test_pawley.py).  WP-2011 probe 9 "
                  "(2026-10-28), the validation fit on 14 cells (SRM 660c, 11-BM NAC, GSAS-II "
                  "FAP, six CPD pure phases, synthetic LaB6's truth and three wrong cells, CPD "
                  "magnetite's P rival): 0.25 and 1.0 regroup reflections (zircon 12, 24, 30 "
                  "grouped) and move no unmatched or absent count or status, and Rwp by at "
                  "most 1e-4.  The sweep moved the line screen's testable mask too "
                  "(extinction.testable_mask calls _overlap_groups).  The peak picker's copies "
                  "(indexing/pick.py, peaks.py:308) are not swept.  WP-2062 (2026-12-04, "
                  "docs/wp/2062-probe/tier3_constants.py), the Pawley fit a GUI Adopt or typed "
                  "cell opens, on the floor row's nine cases bar the monoclinic NAC cell "
                  "(below): at exact ties only (1e-9), 0.25, 0.35 and 1.0 every cell, zero and "
                  "width row stays within 0.31 esd of 0.5's, every lone intensity within 0.22 "
                  "esd, and the 0.5 groups' summed intensity within 1.0 % weighted by "
                  "intensity.  The three cubic cases hold no group at any value, since WP-2315 "
                  "merges their coincidences.  The flagged set is what moves (PbSO4: 123, 202 "
                  "and 299 reflections at 0.25, 0.5 and 1.0).  Over 13 noise "
                  "seeds of the synthetic P 21/c the cell's rms error against its generating "
                  "cell is 0.85-1.09 esd at every value, its mean within 0.25 esd.  The "
                  "extinction screen (corundum, FAP, PbSO4, NAC, synthetic) keeps every best "
                  "class, abstention and top-two order; probe 9 re-run on that tree moves no "
                  "status or count at 0.25 or 1.0.  Computed: two equal-width peaks 0.5 FWHM "
                  "apart have amplitude correlation 0.71 (Gaussian) to 0.80 (Lorentzian).  "
                  "Failing cases: below the range, exact ties only took 1469 residual evaluations and "
                  "777 s on the monoclinic NAC cell against 131 and 11-20 s at 0.25-1.0, and "
                  "hit STAGE_MAX_ITER; at every value 0.25-1.0 that cell's restrained fit "
                  "lands beta 90.065(4) deg, 14-17 esd from its cubic truth, where exact ties "
                  "only lands 0.4 esd from it, so the cell's esd there rests on the restraint.  "
                  "That failure is silent: at 0.25-1.0 no warning-level code fires, where "
                  "exact ties only fires FLAT_DIRECTION and HIGH_CORRELATION.  Le Bail from "
                  "the same start, what a GUI Adopt ran before WP-2062, lands beta "
                  "90.0044(24), 1.9 esd from 90.  From beta 90.000 the restrained fit lands "
                  "89.989(4), -3.1 esd, so the size of the error depends on the start, and "
                  "no value of this constant is shown to remove it.  Data status: the real "
                  "families (FAP, CPD, PbSO4, 11-BM NAC) are long-used acceptance data, so "
                  "development data; the synthetic is rietx's own generator"),
        grounds=("On three default paths: the peak picker's duplicate and unresolved flags, "
                 "the line screen's testable mask, and "
                 "since WP-2011 every index_pattern validation, where an overlapped group is "
                 "flagged PAWLEY_OVERLAP_UNRESOLVED rather than split confidently (until "
                 "WP-2062's 10th session it also got an equal-F² restraint row, an equal split "
                 "before WP-2315; the sweeps here predate both).  The validation reads the "
                 "group's sum, which no split moves, and its readings did not move over 0.25-1.0; kept at 0.5 "
                 "(WP-2011 ruling 3, 2026-10-28).  Since WP-2062 it also groups two phases' "
                 "reflections for that flag alone, with no restraint row, and with every "
                 "structure-free site on Pawley it reaches every fit a GUI Adopt or typed cell "
                 "opens, every extinction-screen fit and the fit the skill sends an agent to "
                 "first; there no reading a user quotes on ordinary data moved over 0.25-1.0, "
                 "and no value removes the pseudo-symmetric failure; re-approval is the "
                 "maintainer's (WP-2062 handover, 2026-12-04), and 0.5 stands until ruled.  "
                 "Since PAWLEY_OVERLAP_LAMBDA went to 0 (WP-2062, 10th session) a group gets "
                 "no restraint row by default, so in a Pawley fit this constant decides only "
                 "which groups PAWLEY_OVERLAP_UNRESOLVED tests, and moves no fitted value."),
        approved="2026-10-28"),
    Row("rietx.model.forward.PAWLEY_OFF_DATA_LAMBDA", "constant", tier=3, value=1.0,
        evidence=("WP-1459: the ridge toward zero on a reflection centred off the data, at unit "
                  "weight; without it a synthetic FAP (6 0 2) reached 1.45e8 against a median of "
                  "81 and a warm-started series 1.1e12.  Until WP-2062 it shared "
                  "PAWLEY_OVERLAP_LAMBDA's weight, swept 0.01-100 in WP-2062's 7th session.  "
                  "WP-2062 9th session (2026-12-04, docs/wp/2062-probe/range_cut.py split), the "
                  "ridge held at 1 with the overlap rows at 0, on four synthetic families "
                  "(hexagonal, orthorhombic, monoclinic, triclinic; one generator, so one "
                  "family by laboratory and instrument) and real FAP, PbSO4 and NAC's cell "
                  "described as monoclinic: the cell lands within 0.03 esd of the unrestrained "
                  "fit's in every family, and the largest off-data intensity stays within 3.3 "
                  "times what both rows at 1 give (at most 709 times the on-data median, "
                  "synthetic monoclinic); with no ridge it reaches 1.1e4.  WP-2062 10th session "
                  "(docs/wp/2062-probe/option_d.py) ran the shipped setting on all seven "
                  "synthetic families and CPD corundum, zircon and fluorite, SRM 660c and "
                  "11-BM NAC as well: there the cell moves at most 0.036 esd from both rows "
                  "at 1, and the off-data ratio is unchanged.  WP-1459's ten-pattern FAP series converges at 0.01, 0.1, "
                  "1 and 10 with the same cell (docs/wp/2062-probe/lambda_series.py).  Failing "
                  "case, measured since (WP-2351, docs/wp/2351-measure/ridge_reach.py, one "
                  "synthetic three-phase family): a scan ending 0.05-0.5 deg below a phase's "
                  "strongest line ridges it 24-500 esd low, with or without a tail, where the "
                  "same line with no ridge stays within 1.2 esd; a line whose phase keeps its "
                  "strongest line on the data stays within 1.3 esd.  Filed to WP-2228.  "
                  "Data status: development data"),
        grounds=("The ridge acts only on intensities the data barely reach and is named on the "
                 "result (PAWLEY_OFF_DATA_RIDGED); no surveyed program has one, and GSAS-II's "
                 "help says not to refine reflections outside the limits, so the ridge is "
                 "rietx's way of keeping the 0.5 deg margin of the reflection list finite.  "
                 "1 keeps a runaway under a thousand medians (709 measured) and moves no cell by a "
                 "measurable amount; split from the overlap weight in WP-2062 so the overlap "
                 "rows could go to 0 (ruled 2026-12-04)"),
        approved="2026-12-04", approved_by="checked"),
    Row("rietx.model.forward.PAWLEY_OVERLAP_LAMBDA", "constant", tier=2, value=0.0,
        evidence=("Program defaults (docs/practice.md § Accidental overlaps during extraction, "
                  "2026-11-27): TOPAS and MAUD restrain no overlapped split (each intensity a "
                  "free parameter, bounded); GSAS-II 5.8.4 ties only pairs within 1e-4 in d in "
                  "-1, 2/m and mmm and leaves nearer overlaps in higher classes free; "
                  "RIETAN-FP's equipartition is an optional hybrid step; FullProf partitions "
                  "by Le Bail.  0 is TOPAS's and MAUD's default.  The method's origin "
                  "dissents: Pawley (1981, J. Appl. Cryst. 14, 357, pp. 358-359) merged "
                  "reflections at one scan-grid point into their sum, regrouped each cycle, "
                  "and restrained the difference of intensities 1-3 grid points apart toward "
                  "equal intensity, at a weight that falls with the fit's residual.  WP-2062 (2026-12-04, "
                  "docs/wp/2062-probe/range_cut.py) on seven synthetic families: any weight "
                  "above 0 pulls the cell toward the equal-F2 split, 0.21-0.24 esd mean "
                  "(0.59 largest) at 1 in monoclinic and triclinic cells, away from the "
                  "generating cell; on 11-BM NAC's cubic cell described as monoclinic every "
                  "weight from 0.01 to 10 reports beta 12-19 esd from 90 deg, silent at 0.01 "
                  "and 1 (FLAT_DIRECTION and HIGH_CORRELATION fire at 0.1), where 0 reports it "
                  "0.07 esd from 90 with FLAT_DIRECTION.  Failing case, the cost of 0 there: "
                  "1497 residual evaluations against 131, 458-526 s against 5-29 s, three "
                  "stages at STAGE_MAX_ITER and a's esd unmeasured; no exact way to cut it was "
                  "found (WP-2062 10th session: solver='trf' and a 10x CG budget no faster; "
                  "GSAS-II's 1e-4 tie 1.3 s but beta 2.2 esd from 90 at an esd 24x smaller).  Until WP-2062 it "
                  "was 1.0 (WP-0306) and weighted the off-data ridge too, now "
                  "PAWLEY_OFF_DATA_LAMBDA.  Unweighted, a split the data cannot see is a "
                  "direction the covariance discards, so the members' esds are absent and "
                  "PAWLEY_OVERLAP_UNRESOLVED names the group (tests/test_pawley.py)")),
    Row("rietx.model.forward.REFLECTION_MARGIN_DEG", "constant", tier=3, value=0.5,
        evidence=("reflection-list margin past the scan; measured 2026-10-21 on SRM 660c, FAP, cpd-1a and 11-BM NAC: fails on FAP (0.124 sigma at "
                  "129.98 deg, 0.016 esd) and cpd-1a (0.119 sigma, 0.103 esd on fluorite lor_strain), "
                  "against a bar of 0.1 sigma a point (tests/test_window_domain.py); 5 deg is "
                  "bit-identical to 20 deg on both, and the margin needed grows with the window: "
                  "at the closing stage's 1e-3 windows 0.186 and 0.124 sigma at the last "
                  "points, the answers moving 0.026 and 0.043 esd (WP-2002, 2026-10-21); generating "
                  "out to the widest edge window met 0.1 sigma (0.027 FAP, 0.022 cpd-1a) at 1.3x "
                  "FAP's closing stage, but its tail-only reflections lifted the scale-B separation "
                  "over its floor on the synthetic narrow scan of tests/test_scale_b_ridge.py and the "
                  "closing stage freed a ridge (corundum 72.5 to "
                  "50.8 wt%, true 72.7), so it was reverted"),
        grounds=("A numerical setting whose domain test fails over part of the domain it claims; "
                 "tier 3 under B10 option 2 (ruled 2026-10-19).  Ruled on 2026-10-21 (the seventh "
                 "round's Q2): an edge rule at CLOSING_WINDOW_TOL was built and reverted (evidence), "
                 "so this margin serves every compile; the eighth round (ruled 2026-10-22) keeps "
                 "it at 0.5 deg, the 0.03-0.04 esd it costs recorded, for WP-2017's second pass."),
        approved="2026-10-22"),
    Row("rietx.model.forward.WINDOW_AREA_TOL", "constant", tier=3, value=0.02,
        evidence=("window area tolerance; measured 2026-10-21 on SRM 660c, FAP, cpd-1a and 11-BM NAC against 5e-5 (converged): fails on all four, "
                  "max |dy|/sigma 0.71-2.15 at fixed parameters against a bar of 0.1, a converged "
                  "refit moving non-background rows 0.17-0.97 esd (cpd-1a zincite scale, FAP "
                  "lor_size) and background 2.1-5.1 esd (tests/test_window_domain.py); 1e-3 passes "
                  "at 1.2-3.5x fit time. Against: FAP's chi2 is 110 higher with converged tails; "
                  "GSAS-II 5.8.4 drops about 0.6 % of a pure Lorentzian (50 FWHM below, 75 "
                  "above, getWidthsCW)"),
        grounds=("A numerical setting whose domain test fails over part of the domain it claims; "
                 "tier 3 under B10 option 2 (ruled 2026-10-19).  Ruled on 2026-10-21 (the sixth "
                 "round's Q1 and Q2): it stays for the declared stages, which only steer, and the "
                 "answer is computed in a closing stage at CLOSING_WINDOW_TOL, as is every "
                 "evaluation outside a fit and a stage run by hand (the seventh round's Q1).  Its "
                 "error still reaches a number a caller reads from a plan with "
                 "closing_window_tol=None, on purpose the magnetic default solve's ranking (every "
                 "ΔBIC, and the other trials' and the nuclear reference's Rwp, GoF and "
                 "R_mag, so that all compare at one precision; on a solved verdict the "
                 "winner's moments and statistics come from a closing stage, ruled "
                 "2026-10-22), and "
                 "SolveCost.from_pawley, and on purpose the FitReport's shapes, which "
                 "report._reading_models compiles at this fraction (the eighth round's item 1, "
                 "ruled 2026-10-22). "
                 "Rulings: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received (2026-10-19), § Sixth round's answers (2026-10-21), "
                 "§ Seventh round, § Eighth round, § Ninth round (2026-10-22)."),
        approved="2026-10-22"),
    Row("rietx.model.forward.WINDOW_MIN_DEG", "constant", tier=3, value=0.3,
        evidence=("uniform movement slack of every compile but the staged runner's stage "
                  "compiles for a stage a later one refits: the stage whose answer is the "
                  "result, a stage run on its own, a fresh compile at an answer, a joint fit, "
                  "a declared shift equation, and the ceiling of the slack sized from what a "
                  "stage frees (WINDOW_MOVE_FWHM, WP-2317 R7); measured 2026-10-21 on SRM 660c, "
                  "FAP, cpd-1a and 11-BM NAC from starts near each answer and a zero 0.1 deg "
                  "off: largest move 0.21 deg; from every cell length 0.3 % long, 0.68 deg "
                  "(FAP), 0.87 (cpd-1a) and 1.15 (SRM 660c) in one stage, past it, with the "
                  "protocol's answer unchanged since later stages recompile (2026-11-27, "
                  "tests/test_window_domain.py, all four development data). Its tail room is "
                  "load-bearing beyond movement: sized by WINDOW_MOVE_FWHM on a plan's last stage, the "
                  "series guide's cell esds doubled and Rwp rose 4.1 -> 4.8 %, so the answer stage "
                  "keeps it"),
        grounds=("A numerical setting whose domain test covers less than the domain it claims; "
                 "tier 3 under B10 option 2 (ruled 2026-10-19).  The cell start is measured "
                 "since WP-2317; Refinement's runners re-solve a stage once when its window "
                 "loss passes the stage's fraction, which covers a peak that moved or widened "
                 "past it.  A joint fit has no re-solve, and the shift-equation stage was not "
                 "measured from the cell start."),
        approved="2026-10-19"),
    Row("rietx.model.forward.WINDOW_MOVE_FWHM", "constant", tier=3, value=3.0,
        evidence=("movement allowance per position family a stage frees, in the peak's own FWHM, "
                  "shaped by each family's 2theta dependence, plus half a point step, capped at "
                  "WINDOW_MIN_DEG (WP-2317 R7); applied only to a stage every path of which a "
                  "later stage of its plan frees again (strategy.staged.refit_later); measured 2026-11-27 on SRM 660c, FAP, cpd-1a and 11-BM NAC "
                  "(all development data) and four Nb18W16O93 bench cases: largest stage "
                  "movement 1.17 FWHM from the protocols' starts, 2.43 FWHM from a zero 0.1 deg "
                  "off (cpd-1a zero_disp), every reflection inside its own slack; at 3 no stage "
                  "re-solves from either start, at 1.5 SRM 660c re-solves from both (76 -> 86 "
                  "and 98 -> 109 residual evaluations in the whole fit); from a cell 0.3 % long "
                  "one stage of 4 families re-solves (SRM 660c); against the uniform 0.3 deg on "
                  "the same starts, declared-stage points per evaluation 0.20-0.22x on NAC, "
                  "0.76-0.85x on SRM 660c, 0.98-0.99x on FAP, cpd-1a and the bench cases, and "
                  "every answer within 0.06 esd, background coefficients 0.08 "
                  "(tests/test_window_domain.py, tests/test_window_slack.py); two series against "
                  "the uniform 0.3 deg with the re-solve kept, shifts in esd over starts nudged "
                  "1e-12 (2026-11-28, WP-2317, development data): the cpd-1 chain (8 lab patterns, "
                  "qpa_plan with its closing stage, every warm stage sized; 11 starts, 360 "
                  "quantities) moves no quantity's mean past 0.059 esd and no single pair past "
                  "0.31, inside the 0.35 a rounding-level change gives on that chain; the CuCr2O4 "
                  "ramp (17 11-BM patterns, mccusker_default with the closing stage declared, "
                  "every warm stage sized; 5 starts, 425 quantities) moves none past 0.005 esd, "
                  "and on its default route, where only the first pattern's stages size, 0.001"),
        grounds=("Ours, a speed setting (Rule 5, Arithmetic accuracy).  A stage re-solves once "
                 "on fresh windows when its window loss passes its fraction (R7, ruled "
                 "2026-11-27, WP-2317), never a third time; a second solve still past it is "
                 "warned only on the last stages (STAGE_WINDOWS_STALE).  So the allowance sets "
                 "how often the re-solve is paid, and the measured answers moved under a tenth "
                 "of an esd against the uniform slack's.  Widening peaks and a growing axial "
                 "extent lose the 0.3 deg headroom they had and are covered by the re-solve "
                 "alone.  3 is the smallest whole multiple covering every measured warm and "
                 "cold-zero movement.  The value is Claude's under R7's ruling; the generality "
                 "judge called it weak on 2026-11-28 for want of a series sized against "
                 "uniform, and on the two series above judged it holds: no systematic "
                 "departure, under the 0.071 esd the shipped stop and the 0.08 FullProf's "
                 "leave on the cpd-1 chain.  Not measured: a series from a cold cell start or "
                 "with a free wavelength."),
        approved="2026-11-28", approved_by="checked"),
    Row("rietx.model.forward._BASES_CHUNK_ROWS", "constant", tier="invariant", value=128,
        evidence=("chunking of the derivative bases; bit-identical at 1, 7, 128 and 4096 rows on a "
                  "298-row node bucket, every derivative plane and the forward pattern, tchz_pv and "
                  "voigt (tests/test_derivative_bases_batched.py)"),
        grounds=("An internal split whose test asserts the identity; invariant under B10 "
                 "option 2 (ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.model.forward._GAUSS_TAIL_C", "constant", tier=1, value=1.6651092223153954,
        evidence=("arithmetic: sigma = G/(2 sqrt(2 ln2)) so the area outside +-kG is erfc(2 "
                  "sqrt(ln2) k)")),
    Row("rietx.model.forward._MEMO_DEPTH", "constant", tier="invariant", value=2,
        evidence=("answer-invariant: a hit needs bit-equal inputs; tests/test_scalar_memo.py::test_"
                  "a_whole_fit_is_bit_identical_with_the_memo_denied")),
    Row("rietx.model.forward_tof.TAIL_EFOLDS", "constant", tier=3, value=9.210340371976182,
        evidence=("derived: -ln(TOF_WINDOW_AREA_TOL), the e-folding count that leaves "
                  "exp(-k) = tol of an exponential wing outside, with no free factor "
                  "(tests/test_tof_windows.py::test_the_two_halves_of_one_window_state_one_tolerance); "
                  "the alpha and beta wings are sized separately and added to the "
                  "resolution extent, a union bound discarding at most 2 x tol a side "
                  "(test_the_discarded_area_is_the_stated_bound_on_each_side_separately); "
                  "inherits TOF_WINDOW_AREA_TOL's tier"),
        grounds=("Derived from TOF_WINDOW_AREA_TOL with no free factor, so it inherits that "
                 "row's tier and grounds (the rule's derivation clause); kept so the two "
                 "halves of one window state one bar. "
                 "Ruling: #1548, the maintainer's tier-3 approvals of 2026-11-17 "
                 "(issuecomment-6963317985)."),
        approved="2026-11-17"),
    Row("rietx.model.forward_tof.TOF_WINDOW_AREA_TOL", "constant", tier=3, value=0.0001,
        evidence=("per-side area fraction a time-of-flight peak's frozen window may leave "
                  "outside; measured 2026-09 on one real bank, SNS NOMAD Si (SRM 640c) bank "
                  "1, as the chi2 difference between two states 5e-3 A apart, each state's "
                  "penalty being chi2 at the rule less chi2 with 500 us more slack: the 2 % "
                  "area rule it replaced 40.97, 1e-3 1.88, 1e-4 0.296, 1e-6 0.277, at 45.6, "
                  "54.9, 63.7 and 78.6 points a window and 0.28, 0.32, 0.34 and 0.42 ms an "
                  "evaluation on the Gaussian branch; 12-24x slower than the 2 % rule on "
                  "the pseudo-Voigt branch (synthetic Si bank, gamma1 = 2 and 10); the "
                  "stated discard bound is pinned (tests/test_tof_windows.py); measured on "
                  "one bank, untested beyond it.  Against: TOPAS v6, run as a black box "
                  "(2026-09-25), cuts each exponential where it falls to 1e-3 and "
                  "renormalises it to unit area; GSAS-II not measured here"),
        grounds=("A numerical setting whose bar was measured on one real bank: the 2 % rule "
                 "it replaced moved the frozen window's truncated area between candidate "
                 "states enough to score an uphill step as downhill, 1e-3 (TOPAS's cut) "
                 "meets a 2-unit bar on the two-state difference with no margin, and 1e-4 "
                 "is converged (1e-6 moves it by under a tenth).  Tier 3 under B10 option "
                 "2, as forward.WINDOW_AREA_TOL, until a domain test spans further banks; "
                 "the Lorentzian tail's cost is bought back by a stated schedule "
                 "(INTERMEDIATE_LORENTZ_WINDOW_TOL), never by a cap on this. "
                 "Ruling: #1548, the maintainer's tier-3 approvals of 2026-11-17 "
                 "(issuecomment-6963317985)."),
        approved="2026-11-17"),
    Row("rietx.model.forward_tof.WINDOW_MIN_US", "constant", tier=3, value=3.0,
        evidence=("absolute window half-width slack, movement headroom beside "
                  "WINDOW_SLACK_FRAC: windows are frozen per stage while TZERO moves inside "
                  "them, and a TZERO error is absolute; one synthetic Si bank recovers every "
                  "generating value within 3 esd from a start 0.5 % off in a and 20 us off "
                  "in TZERO, recompiling between stages "
                  "(tests/test_forward_tof.py::test_a_perturbed_start_recovers_the_generating_parameters); "
                  "untested from a real bank's start"),
        grounds=("A numerical setting whose domain test covers less than the domain it "
                 "claims (one synthetic bank, one start); tier 3 under B10 option 2, as "
                 "forward.WINDOW_MIN_DEG, until that is measured. "
                 "Ruling: #1548, the maintainer's tier-3 approvals of 2026-11-17 "
                 "(issuecomment-6963317985)."),
        approved="2026-11-17"),
    Row("rietx.model.forward_tof.WINDOW_SLACK_FRAC", "constant", tier=3, value=0.002,
        evidence=("window half-width slack as a fraction of the peak's own flight time, "
                  "movement headroom beside WINDOW_MIN_US: a cell or DIFC error is "
                  "relative, 0.2 % of T; one synthetic Si bank recovers every generating "
                  "value within 3 esd from a start 0.5 % off in a and 20 us off in TZERO, "
                  "recompiling between stages "
                  "(tests/test_forward_tof.py::test_a_perturbed_start_recovers_the_generating_parameters); "
                  "untested from a real bank's start"),
        grounds=("A numerical setting whose domain test covers less than the domain it "
                 "claims (one synthetic bank, one start); tier 3 under B10 option 2, as "
                 "forward.WINDOW_MIN_DEG, until that is measured. "
                 "Ruling: #1548, the maintainer's tier-3 approvals of 2026-11-17 "
                 "(issuecomment-6963317985)."),
        approved="2026-11-17"),
    Row("rietx.model.forward_tof._MIN_RATE", "constant", tier=1, value=1e-12,
        evidence=("arithmetic: the back-to-back pulse has amplitude alpha beta/(alpha + beta) "
                  "and unbounded width as alpha or beta goes to 0, so a bank with a "
                  "non-positive rate makes no peak and compile_tof_model refuses it by name "
                  "(an all-zero ProfileTOF is what a declined PRCF block leaves); 1e-12 per "
                  "us only separates zero from positive, real rates sitting many decades "
                  "above it; elsewhere it is a divide-by-zero floor in the width estimate "
                  "that sizes windows and reports a width, never inside the residual")),
    Row("rietx.model.geometry.ANGLE_LINEARISATION_LIMIT_DEG", "constant", tier=1, value=0.002562345120281331,
        evidence=("physics: a straight angle is a stationary point of the coordinates; value "
                  "inherits restraints._COS_CLAMP with no free factor")),
    Row("rietx.model.geometry.BOND_SLACK_ANG", "constant", tier=2, value=0.4,
        evidence=("CSD bond-perception convention (radii sum + 0.4 A), named in WP-1072; radii are "
                  "Cordero 2008, checked in the docstring (not checked by me)")),
    Row("rietx.model.geometry.CONTACT_MAX_ANG", "constant", tier=1, value=3.5,
        evidence=("report scope (tier 1's cap clause, ruled 2026-10-21): every contact within "
                  "3.5 A is listed, in an unreduced cell where a fixed one-cell shell drops a "
                  "3.04 A contact, and bonds are found past it (CsCl's 3.571 A Cs-Cl, eight a "
                  "site; the search once stopped at the radius and listed none), "
                  "tests/test_geometry_table.py; the radius travels on "
                  "GeometryTable.contact_max (WP-2002)")),
    Row("rietx.model.geometry.MAX_ASYM_ATOMS", "constant", tier=1, value=200,
        evidence=("report scope (tier 1's cap clause, ruled 2026-10-21): a phase past it is "
                  "skipped whole and GeometryTable.notes says so, tests/test_geometry_table.py; "
                  "the structure CIFs in tests/data reach 32 atoms. The search time at 200 is "
                  "unmeasured; the explicit rx.geometry_table call lifts it (tests/test_geometry_table.py), a cost question rather than one of "
                  "completeness (WP-2002)")),
    Row("rietx.model.geometry.MAX_CONTACTS_PER_ATOM", "constant", tier=1, value=24,
        evidence=("report scope (tier 1's cap clause, ruled 2026-10-21): the note counts "
                  "exactly what the cap drops, the kept contacts are the nearest and bonds are "
                  "never dropped (31 on corundum with the cap at 2, "
                  "tests/test_geometry_table.py); tests/data's structures reach 20 a site "
                  "(WP-2002)")),
    Row("rietx.model.geometry.MAX_TORSIONS_PER_ATOM", "constant", tier=1, value=36,
        evidence=("report scope (tier 1's cap clause, ruled 2026-10-21): the note counts "
                  "exactly what the cap drops, the kept torsions are each atom's first in "
                  "chain order and each carries the esd it has uncapped (fluorapatite at a "
                  "cap of 5, tests/test_geometry_torsions.py), and Refinement.geometry"
                  "(request=) answers any chain by name. 36 = 4 bonds x (4-1) x (4-1), so "
                  "every chain of a molecule whose atoms have at most four bonds is listed "
                  "whole: the five molecular structures in tests/data never reach it, while "
                  "LaB6 (La with 24 B) has 4 374 chains (WP-1815)")),
    Row("rietx.model.geometry.SYMMETRY_CODE_MAX_SHIFT", "constant", tier=1, value=4,
        evidence="format: CIF symmetry code digit = shift + 5, so -4..+4 (docstring)"),
    Row("rietx.model.geometry.VARIANCE_CANCELLATION_FLOOR", "constant", tier=1, value=1e-12,
        evidence=("numerical floor: about 4.5e3 x fp64 eps, five orders below the smallest powder "
                  "esd (docstring); stops 90.00000000000(43)")),
    Row("rietx.model.geometry._KEY_OFFSET", "constant", tier=1, value=0.41421356237309515,
        evidence=("numerical setting with a domain test: where a 1e-4-cell position key puts "
                  "its boundaries; any offset leaves distinct atoms (>0.5 A apart) with distinct "
                  "keys, and an irrational one keeps every decimal CIF coordinate and its "
                  "images off a boundary. Rounding to the nearest 1e-4 put LaMnO3's 0.48775 on a "
                  "tie and listed 20 of 298 chains twice; tests/test_geometry_torsions.py checks "
                  "no reversal is listed, by positions to 1e-6 (WP-1815)")),
    Row("rietx.model.geometry._COINCIDENT_D2", "constant", tier=1, value=1e-06,
        evidence=("numerical floor: any value between roundoff and the shortest real interatomic "
                  "d^2 (>0.1 A^2) gives the same lists")),
    Row("rietx.model.microstructure.BOUND_QUANTILE", "constant", tier=2,
        value=1.6448536269514715,
        evidence=("the one-sided normal quantile at PARAMETER_INTERVAL_LEVEL (0.95, its own "
                  "tier-2 row), so it inherits that convention's tier; its square 2.71 is the "
                  "95 % point of Self & Liang's (1987) boundary mixture, the cut the profile "
                  "interval and STATIONARY_ANGLE_LEVEL already use. Measured coverage of the "
                  "bound on WP-2232's probe: 0.950 strain, 0.910 size (band 0.920-0.980); the "
                  "action it gates is RefinementResult.microstructure's row")),
    Row("rietx.model.origin.A5_CLIP", "constant", tier=1, value=1e-4,
        evidence=("numerical setting with a domain test (tests/test_floating_origin.py, "
                  "test_the_clipped_centroid_stays_within_an_esds_own_error_of_the_hold): moves only "
                  "the origin convention (contrast variances unchanged to 4e-16), and light sites' z "
                  "esds sit at most 0.14 % from the hold limit over 1200 realisable (A5) failures "
                  "against a 1 % bar (an esd's own sampling error at N - P = 5000); 1e-3 left 1.40 %; "
                  "about 1 ms more per solve (WP-2002, the seventh round's Q2, 2026-10-21)")),
    Row("rietx.model.origin.A6_MAX_ITER", "constant", tier="invariant", value=2000,
        evidence=("answer-invariant: caps a weights-only iteration; reached by 498 of the 1200 "
                  "realisable (A5) failures at A5_CLIP 1e-4, every one met by the sum solve; "
                  "tests/test_floating_origin.py::test_eq_21_is_met_where_a5_holds_by_a_hair asserts "
                  "eq 21 met where (A6) stalls at its cap")),
    Row("rietx.model.origin.A6_RTOL", "constant", tier=2, value=0.001,
        evidence=("Flack & Schwarzenbach (1988) Acta Cryst. A44, 499, Appendix: 'about five "
                  "iterations ... the 0.1% level' (docstring)")),
    Row("rietx.model.origin.A6_STEP_RTOL", "constant", tier=1, value=1e-12,
        evidence=("numerical floor: 4e3 x eps; each pass is O(N); moves only the covariance "
                  "weights, not the answer")),
    Row("rietx.model.origin.ORIGIN_FD_STEP", "constant", tier=1, value=1e-05,
        evidence=("numerical floor: eps^(1/3) = 6e-6 is the central-difference optimum; truncation "
                  "~1e-8 of the curvature (WP-2029: 0.7-5.5e-8 against the analytic b_m on four "
                  "phases); only the weights a_n, hence the covariance, depend on it, and only "
                  "where b_m is not analytic (a moment on the site)")),
    Row("rietx.model.peak_equations.ORBIT_RTOL", "constant", tier=1, value=1e-09,
        evidence=("numerical floor: images of a single-valued equation agree to rounding "
                  "(order 1e-16 relative), and a branch on an index differs at the size of "
                  "its own terms, so 1e-9 sits orders of magnitude from both (WP-2107)")),
    Row("rietx.model.peak_equations.ORBIT_TRIALS", "constant", tier=1, value=3,
        evidence=("numerical setting: random coefficient sets beside the stored one, since "
                  "if(l == 0, a, b) at a = b agrees on every image; a branch-dependent "
                  "equation agrees on a random set with probability zero, so one trial "
                  "decides and three guard a coincidence (WP-2107)")),
    Row("rietx.model.preferred_orientation.TEXTURE_POSITIVITY_TOL", "constant", tier=1, value=1e-09,
        evidence=("numerical floor: roundoff of a quantity of order 1; lm stopped at min P -2.2e-16"
                  " on the face, trf at -0.45 (WP-1960 D4)")),
    Row("rietx.model.preferred_orientation.TEXTURE_POLISH_LEVELS", "constant", tier=1, value=6,
        evidence=("numerical setting with a domain test (tests/test_texture.py, "
                  "test_the_sampled_sphere_minimum_meets_the_true_one): the polish's last patch "
                  "steps about 1e-5 rad, and the polished minimum sits at most 1.7e-9 above the "
                  "true one at orders 2-8 (9.4e-9 at 16) against a 1e-3 bar (WP-2002, the seventh "
                  "round's Q2, 2026-10-21)")),
    Row("rietx.model.preferred_orientation.TEXTURE_POLISH_STARTS", "constant", tier=1, value=5,
        evidence=("numerical setting with a domain test (tests/test_texture.py, "
                  "test_the_sampled_sphere_minimum_meets_the_true_one): polished from the five "
                  "lowest of the 2000 samples, the minimum sits at most 1.7e-9 above the true one "
                  "at orders 2-8 against a 1e-3 bar; at 0 starts it sat 2.0e-3 to 7.9e-3 above; "
                  "9-15 ms a call at order 8 in P -1 (WP-2002, the seventh round's Q2, "
                  "2026-10-21)")),
    Row("rietx.model.preferred_orientation.TEXTURE_SPHERE_SAMPLES", "constant", tier=1, value=2000,
        evidence=("numerical setting with a domain test (tests/test_texture.py, "
                  "test_the_sampled_sphere_minimum_meets_the_true_one): the samples find the dips "
                  "and sphere_minimum polishes the lowest, leaving at most 1.7e-9 at orders 2-8 "
                  "against a 1e-3 bar; sampled alone they left 2.0e-3 to 7.9e-3, falling as 1/N "
                  "(WP-2002, the seventh round's Q2, 2026-10-21)")),
    Row("rietx.model.profiles.caglioti.GAUSSIAN_VARIANCE_TO_FWHM_SQUARED", "constant", tier=1, value=5.545177444479562,
        evidence=("arithmetic: FWHM = 2 sqrt(2 ln2) sigma; pinned against GSAS-II's drawn LaB6 "
                  "peaks, tests/test_gsas2_instprm.py")),
    Row("rietx.model.profiles.caglioti.SCHERRER_K", "constant", tier=2, value=0.9,
        evidence=("Scherrer (1918); Langford & Wilson (1978) J. Appl. Cryst. 11, 102 (0.89 sphere "
                  "FWHM; docstring; not checked)")),
    Row("rietx.model.profiles.caglioti._MIN_GAMMA_G2", "constant", tier=3, value=1e-08,
        evidence=("Gaussian-variance floor (WP-2002, 2026-10-21, tests/test_gaussian_width_floor.py): "
                  "max |dy|/sigma at fixed parameters 0 on SRM 660c, FAP and NAC and 4.8e-9 on cpd-1a; "
                  "where it binds it moves a peak 4.4e-4 (Lorentz FWHM 0.005 deg) and 1.6e-4 (0.01 deg) "
                  "of its height, within the lab and synchrotron bars respectively, but 9.9e-4 at "
                  "0.003 deg; the "
                  "LaB6 and cpd-1a answers end on the floor and move 1.2 esd on U under a 1e-10 floor"),
        grounds=("A numerical setting whose domain test fails over part of the domain it claims; "
                 "tier 3 under B10 option 2 (ruled 2026-10-19) until it is ruled on."),
        approved="2026-10-19"),
    Row("rietx.model.profiles.faddeeva.WEIDEMAN_N", "constant", tier=1, value=32,
        evidence=("numerical floor: abs error < 1e-12 vs scipy wofz over the upper half-plane, "
                  "tests/test_voigt.py::test_faddeeva_matches_scipy_over_upper_half_plane; Weideman"
                  " (1994)")),
    Row("rietx.model.profiles.faddeeva._INV_SQRT_PI", "constant", tier=1, value=0.5641895835477563,
        evidence="arithmetic: 1/sqrt(pi)"),
    Row("rietx.model.profiles.faddeeva._WEIDEMAN_L", "constant", tier=1, value=4.756828460010884,
        evidence=("arithmetic: derived from WEIDEMAN_N with no free factor, Weideman (1994) J. "
                  "Numer. Anal. 31, 1497 (docstring)")),
    Row("rietx.model.profiles.fcj.CLOSING_MAX_NODES", "constant", tier=1, value=1024,
        evidence=("numerical setting with a domain test (tests/test_lab_instrument.py, test_the_closing_node_rule_meets_the_bar): the closing rule, taken by a compile finer than WINDOW_AREA_TOL (the closing stage at any closing_window_tol below it, a stage run by hand, every evaluation outside a fit; the line moved from CLOSING_WINDOW_TOL on 2026-10-22), meets the tenth-of-sigma bar on lab and synchrotron peaks at every eta: worst 1.6e-4 and 9.9e-5 of the peak maximum over 8 500 cases, 0.25 and 0.81 of the bars; the cheaper 11 / 8 / 768 / 3.5e-4 sat at 0.95 (WP-2002, the seventh round's Q2, 2026-10-21)")),
    Row("rietx.model.profiles.fcj.CLOSING_MIN_NODES", "constant", tier=1, value=10,
        evidence=("numerical setting with a domain test (tests/test_lab_instrument.py, test_the_closing_node_rule_meets_the_bar): the closing rule, taken by a compile finer than WINDOW_AREA_TOL (the closing stage at any closing_window_tol below it, a stage run by hand, every evaluation outside a fit; the line moved from CLOSING_WINDOW_TOL on 2026-10-22), meets the tenth-of-sigma bar on lab and synchrotron peaks at every eta: worst 1.6e-4 and 9.9e-5 of the peak maximum over 8 500 cases, 0.25 and 0.81 of the bars; the cheaper 11 / 8 / 768 / 3.5e-4 sat at 0.95 (WP-2002, the seventh round's Q2, 2026-10-21)")),
    Row("rietx.model.profiles.fcj.CLOSING_NODES_PER_FWHM", "constant", tier=1, value=12.0,
        evidence=("numerical setting with a domain test (tests/test_lab_instrument.py, test_the_closing_node_rule_meets_the_bar): the closing rule, taken by a compile finer than WINDOW_AREA_TOL (the closing stage at any closing_window_tol below it, a stage run by hand, every evaluation outside a fit; the line moved from CLOSING_WINDOW_TOL on 2026-10-22), meets the tenth-of-sigma bar on lab and synchrotron peaks at every eta: worst 1.6e-4 and 9.9e-5 of the peak maximum over 8 500 cases, 0.25 and 0.81 of the bars; the cheaper 11 / 8 / 768 / 3.5e-4 sat at 0.95 (WP-2002, the seventh round's Q2, 2026-10-21)")),
    Row("rietx.model.profiles.fcj.CLOSING_SKIP_EXTENT_FWHM_RATIO", "constant", tier=1, value=0.0003,
        evidence=("numerical setting with a domain test (tests/test_lab_instrument.py, test_the_closing_node_rule_meets_the_bar): the closing rule, taken by a compile finer than WINDOW_AREA_TOL (the closing stage at any closing_window_tol below it, a stage run by hand, every evaluation outside a fit; the line moved from CLOSING_WINDOW_TOL on 2026-10-22), meets the tenth-of-sigma bar on lab and synchrotron peaks at every eta: worst 1.6e-4 and 9.9e-5 of the peak maximum over 8 500 cases, 0.25 and 0.81 of the bars; the cheaper 11 / 8 / 768 / 3.5e-4 sat at 0.95 (WP-2002, the seventh round's Q2, 2026-10-21)")),
    Row("rietx.model.profiles.fcj.MAX_NODES", "constant", tier=3, value=64,
        evidence=("FCJ quadrature cap; the bar is a tenth of sigma/peak at the strongest peak of FAP.XRA (lab, 7.2e-4) and 11BM_NAC (synchrotron, 1.75e-4), in units of the peak maximum; measured 2026-10-21: "
                  "fails where it binds, past extent/FWHM 10 (lab below ~6.2 deg at S/L = H/L = "
                  "0.025, FWHM 0.07), 0.21-0.26 of the peak; synchrotron fails at eta 0.5 and 1"),
        grounds=("A numerical setting whose domain test (tests/test_lab_instrument.py, the FCJ "
                 "section) fails over part of the domain it claims; tier 3 under B10 option 2 "
                 "(ruled 2026-10-19).  Ruled on 2026-10-21 (the seventh round's Q2): it stays for "
                 "the declared stages, and the answer is sampled at the closing rule "
                 "(CLOSING_NODES_PER_FWHM and its siblings).  It still computes the answer of a "
                 "plan with closing_window_tol=None (up to 5.6e-3 of a lab peak's maximum), and "
                 "the FitReport's shapes (the eighth round's item 1). "
                 "Rulings: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received (2026-10-19), § Seventh round, § Eighth round."),
        approved="2026-10-21"),
    Row("rietx.model.profiles.fcj.MIN_NODES", "constant", tier=3, value=8,
        evidence=("FCJ quadrature floor; the bar is a tenth of sigma/peak at the strongest peak of FAP.XRA (lab, 7.2e-4) and 11BM_NAC (synchrotron, 1.75e-4), in units of the peak maximum; measured 2026-10-21: "
                  "passes lab eta <= 0.5 (worst 3.95e-4), fails lab eta 1 (7.9e-4) and "
                  "synchrotron eta 0.5 and 1; any value <= 8 is inert, since max(n//2, 4) "
                  "floors every reflection at 8 images, so only a rise changes anything"),
        grounds=("A numerical setting whose domain test (tests/test_lab_instrument.py, the FCJ "
                 "section) fails over part of the domain it claims; tier 3 under B10 option 2 "
                 "(ruled 2026-10-19).  Ruled on 2026-10-21 (the seventh round's Q2): it stays for "
                 "the declared stages, and the answer is sampled at the closing rule "
                 "(CLOSING_NODES_PER_FWHM and its siblings).  It still computes the answer of a "
                 "plan with closing_window_tol=None (up to 5.6e-3 of a lab peak's maximum), and "
                 "the FitReport's shapes (the eighth round's item 1). "
                 "Rulings: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received (2026-10-19), § Seventh round, § Eighth round."),
        approved="2026-10-21"),
    Row("rietx.model.profiles.fcj.NODES_PER_FWHM", "constant", tier=3, value=6.0,
        evidence=("FCJ quadrature density; the bar is a tenth of sigma/peak at the strongest peak of FAP.XRA (lab, 7.2e-4) and 11BM_NAC (synchrotron, 1.75e-4), in units of the peak maximum; measured 2026-10-21: "
                  "passes lab eta 0 (4.4e-4), fails lab eta 0.5 and 1 (2.4e-3, 5.6e-3) and "
                  "synchrotron at every eta; worst at S/L = H/L or one aperture zero, where half "
                  "the images sit on a zero-length segment"),
        grounds=("A numerical setting whose domain test (tests/test_lab_instrument.py, the FCJ "
                 "section) fails over part of the domain it claims; tier 3 under B10 option 2 "
                 "(ruled 2026-10-19).  Ruled on 2026-10-21 (the seventh round's Q2): it stays for "
                 "the declared stages, and the answer is sampled at the closing rule "
                 "(CLOSING_NODES_PER_FWHM and its siblings).  It still computes the answer of a "
                 "plan with closing_window_tol=None (up to 5.6e-3 of a lab peak's maximum), and "
                 "the FitReport's shapes (the eighth round's item 1). "
                 "Rulings: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received (2026-10-19), § Seventh round, § Eighth round."),
        approved="2026-10-21"),
    Row("rietx.model.profiles.fcj.SKIP_EXTENT_FWHM_RATIO", "constant", tier=3, value=0.02,
        evidence=("FCJ skip below this extent; the bar is a tenth of sigma/peak at the strongest peak of FAP.XRA (lab, 7.2e-4) and 11BM_NAC (synchrotron, 1.75e-4), in units of the peak maximum; measured 2026-10-21: "
                  "fails both at 9.5e-3, the error being about 0.48 x extent/FWHM, so the bar "
                  "needs 1.5e-3 (lab) or 3.7e-4 (synchrotron)"),
        grounds=("A numerical setting whose domain test (tests/test_lab_instrument.py, the FCJ "
                 "section) fails over part of the domain it claims; tier 3 under B10 option 2 "
                 "(ruled 2026-10-19).  Ruled on 2026-10-21 (the seventh round's Q2): it stays for "
                 "the declared stages, and the answer is sampled at the closing rule "
                 "(CLOSING_NODES_PER_FWHM and its siblings).  It still computes the answer of a "
                 "plan with closing_window_tol=None (up to 5.6e-3 of a lab peak's maximum), and "
                 "the FitReport's shapes (the eighth round's item 1). "
                 "Rulings: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received (2026-10-19), § Seventh round, § Eighth round."),
        approved="2026-10-21"),
    Row("rietx.model.profiles.box.BOX_SERIES_RATIO", "constant", tier=1, value=0.05,
        evidence=("arithmetic: the closed form's rounding in dOmega/db grows as eps*pV/b and the "
                  "five-point quadrature's truncation shrinks as (b/G)^10; at b = 0.05 G both are "
                  "measured against 40-digit arithmetic at about 2e-12 and 4e-13 of dOmega/db's peak "
                  "and 2e-15 and 1e-16 of Omega's (eta 0, 0.5, 1; tests/test_monochromator_box.py), "
                  "so the switch moves no value by more than either branch's own error (WP-2324)")),
    Row("rietx.model.profiles.box.BOX_GL_ORDER", "constant", tier=1, value=5,
        evidence=("arithmetic: n-point Gauss-Legendre is exact to degree 2n-1, so five points leave "
                  "O((b/G)^10), 1e-16 of Omega at BOX_SERIES_RATIO; three would need a switch near "
                  "3e-3 G, where the closed form's dOmega/db keeps seven digits (WP-2324)")),
    Row("rietx.model.profiles.box._GL_T", "constant", tier=1, value=(0.5384693101056831, 0.906179845938664),
        evidence="arithmetic: the positive nodes of the five-point Gauss-Legendre rule on [-1, 1], sqrt(5 -+ 2 sqrt(10/7))/3"),
    Row("rietx.model.profiles.box._GL_W", "constant", tier=1, value=(0.23931433524968324, 0.11846344252809454),
        evidence="arithmetic: that rule's weights (322 +- 13 sqrt 70)/900, halved so the five sum to 1 (a mean over the box)"),
    Row("rietx.model.profiles.box._GAUSS_Z", "constant", tier=1, value=1.6651092223153954,
        evidence="arithmetic: 2 sqrt(ln 2), the Gaussian CDF's erf argument per unit x/G for the FWHM-parameterised Gaussian"),
    Row("rietx.model.profiles.tail.TAIL_TRUNCATION", "constant", tier=2, value=0.001,
        evidence=("practice: TOPAS truncates exp_conv_const where the exponential has fallen to "
                  "0.001 of its value at the line (Technical Reference v8, the convolution "
                  "keywords; docs/practice.md, 'A one-sided tail on a constant-wavelength line'); "
                  "a refined extent is read in that convention, so an extent ported from a TOPAS "
                  "fit means the same kernel here (WP-2351)")),
    Row("rietx.model.profiles.tail._TAIL_MASS", "constant", tier=1, value=0.999,
        evidence="arithmetic: 1 - TAIL_TRUNCATION, the truncated exponential's area before normalising"),
    Row("rietx.model.profiles.tail.TAIL_DECAY", "constant", tier=1, value=6.907755278982137,
        evidence="arithmetic: ln(1/TAIL_TRUNCATION), the decay rate times the extent"),
    Row("rietx.model.profiles.tail.TAIL_MEAN_FRACTION", "constant", tier=1, value=0.14376382630008294,
        evidence=("arithmetic: <t> of the weight exp(-ln1000 t) on [0, 1], 1/ln1000 - 0.001/0.999; "
                  "the centroid moves by this fraction of m (tests/test_exponential_tail.py)")),
    Row("rietx.model.profiles.tail.TAIL_SERIES_RATIO", "constant", tier=1, value=0.15,
        evidence=("arithmetic: dOmega/dm from the closed form keeps 8.7e-12 of its peak at |m| = "
                  "0.1 G and 4.3e-11 at 0.15 G, the six-point rule 2.2e-14, 2.8e-12 and 6.5e-11 at "
                  "0.1, 0.15 and 0.2 G, against 40-digit convolution (eta 0 and 1); 0.15 sits below "
                  "the worst crossing, about 0.18 G, and Omega is within 2e-14 of its peak either "
                  "side (tests/test_exponential_tail.py; WP-2351)")),
    Row("rietx.model.profiles.tail.TAIL_GAUSS_ORDER", "constant", tier=1, value=6,
        evidence=("arithmetic: an n-point Gauss rule is exact to degree 2n-1, so six points leave "
                  "O((m/G)^12); five would put the crossing lower, where the closed form keeps "
                  "fewer digits (WP-2351)")),
    Row("rietx.model.profiles.tail._FWHM_BRACKET_TOL", "constant", tier=1, value=1e-12,
        evidence=("arithmetic: tailed_fwhm's root finds stop on brackets 1e-12 G wide (the "
                  "maximum's on 1e-6 G, which moves the height by about its square), so the "
                  "tailed FWHM is good to 1e-12 G; measured 1.6e-13 relative against a "
                  "brute-force FWHM over eta 0, 1/2, 1 and |m|/G to 10, asserted at 1e-9 "
                  "(tests/test_exponential_tail.py; WP-2351)")),
    Row("rietx.model.profiles.tail._FWHM_MAX_STEPS", "constant", tier="invariant", value=200,
        evidence=("answer-invariant: caps each of tailed_fwhm's root finds and step "
                  "doublings, which stop on their brackets within 35 steps for the "
                  "maximum and 15 for a crossing, doublings included, over eta 0, 1/2, 1 "
                  "and |m|/G from 1e-3 to 100 (WP-2351)")),
    Row("rietx.model.profiles.tail._GAUSS_T", "constant", tier=1,
        value=(0.02129301872005612, 0.11154823092851192, 0.27043984597615073, 0.4876511752604062,
               0.7342886397684969, 0.939724581244918),
        evidence=("arithmetic: the nodes of the six-point Gauss rule of the weight exp(-ln1000 t) on "
                  "[0, 1], 60-digit Stieltjes and Golub-Welsch, derived again by "
                  "tests/test_exponential_tail.py")),
    Row("rietx.model.profiles.tail._GAUSS_W", "constant", tier=1,
        value=(0.32577140666428933, 0.40152369580120817, 0.20366668365522622, 0.05697812726007271,
               0.010515615798135428, 0.0015444708210681302),
        evidence="arithmetic: that rule's weights, normalised to sum to 1 (a mean over the kernel)"),
    Row("rietx.model.profiles.pseudovoigt._4LN2", "constant", tier=1, value=2.772588722239781,
        evidence="arithmetic: exp(-4 ln2 x^2/G^2) puts the half maximum at x = G/2"),
    Row("rietx.model.profiles.pseudovoigt._SQRT_LN2_PI", "constant", tier=1, value=0.46971863934982566,
        evidence="arithmetic: (2/G) sqrt(ln2/pi) normalises the FWHM-parameterised Gaussian"),
    Row("rietx.model.profiles.pseudovoigt._TCH_ETA", "constant", tier=2, value=(1.36603, -0.47719, 0.11116),
        evidence=("Thompson, Cox & Hastings (1987) J. Appl. Cryst. 20, 79, eq 5 (docstring); TCHZ "
                  "is the default CW shape of GSAS-II and FullProf's TCH function"
                  "; seven programs, 2026-10-21 (docs/practice.md): the same coefficients in GSAS-II, FullProf, RIETAN-FP, EasyDiffraction and TOPAS (whose 0.1116 for the cubic term is likely a misprint); MAUD and BGMN use no TCH")),
    Row("rietx.model.profiles.pseudovoigt._TCH_GAMMA", "constant", tier=2, value=(2.69269, 2.42843, 4.47163, 0.07842),
        evidence=("Thompson, Cox & Hastings (1987) J. Appl. Cryst. 20, 79, eq 4; GSAS-II 5.8.4 "
                  "GSASIIpwd.py:975 same coefficients (checked)"
                  "; seven programs, 2026-10-21 (docs/practice.md): the same coefficients in GSAS-II, FullProf, RIETAN-FP, EasyDiffraction and TOPAS; MAUD and BGMN use no TCH")),
    Row("rietx.model.profiles.tof.SQRT_8LN2", "constant", tier=1, value=2.3548200450309493,
        evidence="arithmetic: Gaussian FWHM = sqrt(8 ln2) sigma"),
    Row("rietx.model.profiles.tof._EULER_GAMMA", "constant", tier=1, value=0.5772156649015329,
        evidence=("arithmetic: the Euler-Mascheroni constant of the E1 power series, "
                  "Abramowitz & Stegun 5.1.11")),
    Row("rietx.model.profiles.tof._LENTZ_STEPS", "constant", tier=1, value=200,
        evidence=("numerical setting with a domain test: scaled_exp1's continued-fraction "
                  "step budget (A&S 5.1.22, modified Lentz, Thompson & Barnett 1986); "
                  "e^z E1(z) within 1e-11 relative of a contour-integral oracle over 220 "
                  "radii in [1e-4, 3e3] x 121 arguments filling (-pi, pi) (measured 8.4e-13; "
                  "tests/test_profile_tof.py::test_scaled_exp1_over_the_complex_plane), and "
                  "the continued-fraction branch 1e-13 from e^8 E1(8) "
                  "(test_the_continued_fraction_carries_the_as_minus_signs)")),
    Row("rietx.model.profiles.tof._LENTZ_TINY", "constant", tier=1, value=1e-300,
        evidence=("numerical floor: modified Lentz's stand-in for an exactly zero "
                  "denominator (Thompson & Barnett 1986), eight decades above the smallest "
                  "normal double (2.2e-308), "
                  "so it moves no step whose denominator is not exactly zero; "
                  "scaled_exp1's accuracy is pinned by "
                  "tests/test_profile_tof.py::test_scaled_exp1_over_the_complex_plane")),
    Row("rietx.model.profiles.tof._LENTZ_TOL", "constant", tier=1, value=1e-15,
        evidence=("numerical setting with a domain test: the continued fraction stops when "
                  "a step changes it by under 1e-15, about 4.5 eps; e^z E1(z) within 1e-11 "
                  "relative of a contour-integral oracle over 220 radii in [1e-4, 3e3] x "
                  "121 arguments filling (-pi, pi) (measured 8.4e-13; "
                  "tests/test_profile_tof.py::test_scaled_exp1_over_the_complex_plane)")),
    Row("rietx.model.profiles.tof._MIN_SIGMA_US", "constant", tier=1, value=0.0001,
        evidence=("numerical floor: sig0 = sig1 = sig2 = 0 is a legal bank (each floored at 0, "
                  "'no Gaussian broadening') and the back-to-back Gaussian kernel divides by "
                  "sigma^2, so at sigma = 0 every channel was NaN (#1548 review, item 14); at "
                  "sigma = 1e-4 us the kernel is its sigma -> 0 limit, the pure exponential "
                  "pair, to 5e-9 of the peak from 1e-3 us off the cusp and 8e-5 at it "
                  "(tests/test_profile_tof.py::test_a_zero_gaussian_width_is_the_pure_exponential_pair); "
                  "real banks' sigma sit at microseconds, four decades above, and pass "
                  "through unchanged; the flight-time twin of caglioti._MIN_GAMMA_G2")),
    Row("rietx.model.profiles.tof._SERIES_RADIUS", "constant", tier=1, value=60.0,
        evidence=("numerical setting with a domain test: scaled_exp1 takes the A&S 5.1.11 "
                  "power series only where |z| <= 60 as well as inside the wedge, the "
                  "continued fraction elsewhere; within 1e-11 relative of a "
                  "contour-integral oracle over 220 radii in [1e-4, 3e3] x 121 arguments "
                  "filling (-pi, pi) (measured 8.4e-13; "
                  "tests/test_profile_tof.py::test_scaled_exp1_over_the_complex_plane), and "
                  "finite along both sides of the cut and far out "
                  "(test_scaled_exp1_is_finite_along_both_sides_of_the_cut_and_far_out)")),
    Row("rietx.model.profiles.tof._SERIES_TERMS", "constant", tier=1, value=130,
        evidence=("numerical setting with a domain test: the A&S 5.1.11 power series' fixed "
                  "term count inside the switch (|z| + Re z <= 8, |z| <= 60); within 1e-11 "
                  "relative of a contour-integral oracle over 220 radii in [1e-4, 3e3] x "
                  "121 arguments filling (-pi, pi) (measured 8.4e-13; "
                  "tests/test_profile_tof.py::test_scaled_exp1_over_the_complex_plane)")),
    Row("rietx.model.profiles.tof._SERIES_WEDGE", "constant", tier=1, value=8.0,
        evidence=("numerical setting with a domain test: scaled_exp1's switch, the power "
                  "series (A&S 5.1.11) where |z| + Re z <= 8, the wedge hugging the "
                  "negative real axis where the continued fraction converges slowly, and "
                  "the continued fraction (A&S 5.1.22) elsewhere; within 1e-11 relative of "
                  "a contour-integral oracle over 220 radii in [1e-4, 3e3] x 121 arguments "
                  "filling (-pi, pi) (measured 8.4e-13; "
                  "tests/test_profile_tof.py::test_scaled_exp1_over_the_complex_plane), and "
                  "the continued-fraction branch 1e-13 from e^8 E1(8) "
                  "(test_the_continued_fraction_carries_the_as_minus_signs)")),
    Row("rietx.model.profiles.tof._SQRT2", "constant", tier=1, value=1.4142135623730951,
        evidence=("arithmetic: sqrt(2), the sigma sqrt 2 in the erfc arguments of the "
                  "back-to-back exponential convolved with a Gaussian (Von Dreele, "
                  "Jorgensen & Windsor 1982, eq. 13)")),
    Row("rietx.model.profiles.tof._SQRT_2_OVER_PI", "constant", tier=1, value=0.7978845608028654,
        evidence="arithmetic: sqrt(2/pi) = 2/sqrt(2 pi), from the Gaussian's normalisation"),
    Row("rietx.model.profiles.voigt.GAUSS_FWHM_TO_SIGMA", "constant", tier=1, value=2.3548200450309493,
        evidence="arithmetic: FWHM = 2 sqrt(2 ln2) sigma"),
    Row("rietx.model.profiles.voigt._SQRT2", "constant", tier=1, value=1.4142135623730951,
        evidence="arithmetic: sqrt(2), the Voigt argument z = (x + i gamma)/(sigma sqrt 2)"),
    Row("rietx.model.profiles.voigt._SQRT2PI", "constant", tier=1, value=2.5066282746310002,
        evidence="arithmetic: sqrt(2 pi)"),
    Row("rietx.model.profiles.voigt._OLIVERO_FWHM", "constant", tier=2, value=(0.5346, 0.2166),
        evidence=("Olivero & Longbothum (1977) J. Quant. Spectrosc. Radiat. Transfer 17, 233 "
                  "(docstring); the reported FWHM of shape='voigt' only, never window sizing; "
                  "measured within 0.024 % of the bisected Faddeeva FWHM over the whole mixing "
                  "range, tests/test_voigt.py::"
                  "test_olivero_reproduces_the_voigt_fwhm_to_the_bound_the_manual_quotes (WP-1926)")),
    Row("rietx.model.restraints.MIN_IMAGE_SHELL", "constant", tier=1, value=1,
        evidence=("numerical setting (tier 1's domain clause): the first pass of the minimum-image "
                  "search, which only bounds the second, sized per cell by geometry._shell; "
                  "exact on 50 000 pairs over reduced triclinic, reduced monoclinic, hexagonal, "
                  "rhombohedral and unreduced monoclinic (beta 135-150 deg) cells, where one "
                  "shell alone missed 72 of 2518 pairs within 4 A, tests/test_restraints.py "
                  "(WP-2002, 2026-10-21)")),
    Row("rietx.model.restraints.PLANE_DEGENERATE_REL", "constant", tier=1, value=1e-06,
        evidence=("arithmetic: the plane normal is the scatter matrix's smallest-eigenvalue "
                  "eigenvector (Schomaker et al. 1959, Acta Cryst. 12, 600), undefined when "
                  "that eigenvalue is degenerate, and its derivative grows as "
                  "1/(lambda1 - lambda0) (Magnus 1985); 1e-6 of the largest eigenvalue is a "
                  "conditioning floor, as rcond is: a 5 A set is refused only within ~5 mA "
                  "of having no flattest direction; gates a refusal at compile, not a fit "
                  "action")),
    Row("rietx.model.restraints._COINCIDENT_D2", "constant", tier=1, value=1e-06,
        evidence=("numerical floor: any value between roundoff and the shortest real interatomic "
                  "d^2 gives the same image")),
    Row("rietx.model.restraints._COS_CLAMP", "constant", tier=1, value=0.999999999,
        evidence=("numerical floor: affects only angles within 0.0026 deg of 0 or 180, which are "
                  "unsupported restraint targets; value chosen, not sqrt(eps)")),
    Row("rietx.model.restraints._TORSION_SIN2_FLOOR", "constant", tier=1,
        value=1.999999943436137e-09,
        evidence=("derived: 1 - _COS_CLAMP**2, the sin^2 of the bond angle at the clamp "
                  "restraints already applies, with no free factor; a chain bent less than "
                  "that has no torsion (WP-1815)")),
    Row("rietx.model.restraints._DEG", "constant", tier=1, value=0.017453292519943295,
        evidence="arithmetic: pi/180"),
    Row("rietx.model.restraints._SAME_IMAGE_TOL", "constant", tier=1, value=1e-09,
        evidence=("numerical floor: compares an op translation plus a lattice shift, exact "
                  "small rationals and integers, so any value far above roundoff and far "
                  "below the smallest nonzero op translation (a fraction of a cell) "
                  "decides the same inputs")),
    Row("rietx.model.restraints._SAME_CONTACT_A", "constant", tier=1, value=1e-06,
        evidence=("arithmetic: symmetry copies of one contact sit at exactly one distance, so "
                  "matching a contact to a listed row by distance is an identity test; 1e-6 A "
                  "only absorbs float64 rounding (~1e-15 relative) and sits 1e3 below a "
                  "bond-length esd of 1e-3 A.  The stale search's own dedupe of one atom pair's "
                  "images (round(d, 6) in stale_anti_bump_pairs) bins at the same 1e-6 A")),
    Row("rietx.model.tof_spectrum.POINT_BY_POINT_ITYP", "constant", tier=1, value=10,
        evidence="format: GSAS Technical Manual p. 129, 222 define ITYP 10 (docstring)"),
    Row("rietx.model.tof_spectrum.SABINE_LAUE_ASYMPTOTE_AT_1", "constant", tier=1,
        value=0.6677608091875543,
        evidence=("arithmetic: Sabine, Von Dreele & Jorgensen (1988) Acta Cryst. A44, 374, "
                  "eq. 4 (the x > 1 asymptote of E_L) evaluated at x = 1, kept for the "
                  "record of the published formulas' ~2.2 % step there, which is not "
                  "smoothed (tests/test_tof_spectrum.py)")),
    Row("rietx.model.tof_spectrum.SABINE_LAUE_SERIES_AT_1", "constant", tier=1,
        value=0.6822916666666667,
        evidence=("arithmetic: Sabine, Von Dreele & Jorgensen (1988) Acta Cryst. A44, 374, "
                  "eq. 3 (the x <= 1 series of E_L) evaluated at x = 1, kept for the "
                  "record of the published formulas' ~2.2 % step there, which is not "
                  "smoothed (tests/test_tof_spectrum.py pins 0.68229)")),
    Row("rietx.model.tof_spectrum.THERMAL_WAVELENGTH", "constant", tier=1, value=1.798,
        evidence=("physics: h/(m_n x 2200 m/s) = 1.798 A, the thermal-neutron reference "
                  "velocity at which absorption cross sections are tabulated (Sears 1992, "
                  "Neutron News 3, 26), so sigma_abs scales as lambda/1.798 on the 1/v "
                  "law")),
    Row("rietx.model.tof_spectrum._US_PER_MS", "constant", tier=1, value=1000.0,
        evidence="arithmetic: 1000 us per ms, the unit change at the incident-spectrum door"),
    Row("rietx.optimize.bccg._CAUCHY_ARMIJO", "constant", tier=3, value=0.0001,
        evidence=("Moré & Toraldo (1991) SIAM J. Optim. 1, 93 for the projected search (docstring);"
                  " 1e-4 is the textbook Armijo c1 (recalled, not checked)"),
        grounds=("A constant that decides where a line search stops, the textbook Armijo "
                 "value; no source validated it on rietx's problems, so tier 3 until refits "
                 "of three families on either side give one answer, as B10's solver-path "
                 "switches (ruled 2026-10-20). "
                 "Ruling: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received, fourth round (2026-10-20)."),
        approved="2026-10-20"),
    Row("rietx.optimize.bccg._CAUCHY_HALVINGS", "constant", tier=1, value=60,
        evidence=("arithmetic: 2^-60 = 8.7e-19 sits below fp64 epsilon, so no further halving "
                  "changes the point")),
    Row("rietx.optimize.bccg._CHOLESKY_SHIFT", "constant", tier=2, value=0.001,
        evidence=("Lin & Moré (1999) SIAM J. Sci. Comput. 21, 24, § 3 Algorithm 3.1 (checked "
                  "2026-10-28): alpha_S = 1e-3, doubled until the factor exists, on a matrix "
                  "scaled to unit column 2-norms; lm scales A to a unit diagonal, which differs, "
                  "and they report 1e-6 gave similar results.  It moves the preconditioner; on a "
                  "singular face, which of the equal-model points CG reaches")),
    Row("rietx.optimize.bccg._CHOLESKY_SHIFTS", "constant", tier=1, value=40,
        evidence=("arithmetic: one unshifted try, then 39 shifts up to 1e-3 * 2^38 = 2.7e8 "
                  "times the diagonal; scaled to a unit diagonal, a semidefinite block's "
                  "off-diagonal row sums are at most n - 1, so Gershgorin makes the shifted "
                  "block positive definite for any n below 2.7e8")),
    Row("rietx.optimize.bccg._CONVERGED_FRACTION", "constant", tier=3, value=0.0001,
        evidence=("Coelho (2005) J. Appl. Cryst. 38, 455, § 2 termination (docstring; paper not on "
                  "disk)"),
        grounds=("A constant that decides where a solve stops, taken from the paper that "
                 "defines the algorithm; the paper did not validate it on rietx's problems, so "
                 "tier 3 until refits of three families on either side give one answer, as "
                 "B10's solver-path switches (ruled 2026-10-20). "
                 "Ruling: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received, fourth round (2026-10-20)."),
        approved="2026-10-20"),
    Row("rietx.optimize.bccg._CONVERGED_RUNS", "constant", tier=3, value=3,
        evidence=("Coelho (2005) J. Appl. Cryst. 38, 455, § 2 termination (docstring; paper not on "
                  "disk)"),
        grounds=("A constant that decides where a solve stops, taken from the paper that "
                 "defines the algorithm; the paper did not validate it on rietx's problems, so "
                 "tier 3 until refits of three families on either side give one answer, as "
                 "B10's solver-path switches (ruled 2026-10-20). "
                 "Ruling: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received, fourth round (2026-10-20)."),
        approved="2026-10-20"),
    Row("rietx.optimize.bccg._PCG_BUDGET_PER_VARIABLE", "constant", tier=3, value=2,
        evidence=("WP-1953: 24 NAC Pawley systems, 2n held every solve under 0.64 s, Rwp "
                  "0.12620721 against 0.12620514 unbudgeted; one family; second pass owed (refits "
                  "of three families on either side)"),
        grounds=("A solver-path switch no refiner has a view on; kept at tier 3 until refits of "
                 "three families on either side give one answer (B10, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.optimize.bccg._PCG_TOL", "constant", tier=3, value=1e-10,
        evidence=("WP-1953: FAP.XRA Pawley (343 columns) and 11-BM NAC Pawley; BCCG's 1e-2 stop "
                  "took 341 evaluations against 20 on FAP's profile stage; second pass owed "
                  "(refits of three families on either side)"),
        grounds=("A solver-path switch no refiner has a view on; kept at tier 3 until refits of "
                 "three families on either side give one answer (B10, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.optimize.bccg._RESTRICTED_PRODUCTS", "constant", tier=1, value=10,
        evidence=("arithmetic: it chooses which factor preconditions a face's CG, the face's "
                  "own or a covering one's with the held variables' Schur complement. Both "
                  "converge the face to the same floor (_PCG_TOL); the covering one's error "
                  "grows with each variable held (to order 1 on a nearly singular block), "
                  "so a CG through it that has not reached the floor within the cap, or "
                  "meets a flat direction, refactors the face and solves it again. "
                  "test_the_reuse_cap_moves_cost_alone holds caps 5 and 40 to the same "
                  "active set and step on such a block. A cost bound: a face's own factor converges it "
                  "in 1-2 products, a sparse factorisation costs about 60 at 1 000 free "
                  "columns. WP-2315 (7th session), bigcell-pawley-120's 50 solves, macOS "
                  "arm64: caps of 5, 10, 20 and 40 took 157, 152, 151 and 148 factorisations "
                  "(1 072 refactoring every face), and every solve put the same variables "
                  "on a bound with steps agreeing to 4e-11")),
    Row("rietx.optimize.bccg._SMALL_FACTOR", "constant", tier=3, value=200.0,
        evidence=("Coelho (2005) J. Appl. Cryst. 38, 455, eq (2) prints 200 r_i^2 N_k < s_0 (read "
                  "2026-11-05); no value beside 200 is tried"),
        grounds=("A constant that decides where a solve stops, taken from the paper that "
                 "defines the algorithm; the paper did not validate it on rietx's problems, so "
                 "tier 3 until refits of three families on either side give one answer, as "
                 "B10's solver-path switches (ruled 2026-10-20). "
                 "Ruling: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received, fourth round (2026-10-20)."),
        approved="2026-10-20"),
    Row("rietx.optimize.bccg._SMALL_RUNS", "constant", tier=3, value=6,
        evidence=("Coelho (2005) J. Appl. Cryst. 38, 455, § 2 states 'six consecutive iterations' "
                  "(read 2026-11-05); no other count is tried"),
        grounds=("A constant that decides where a solve stops, taken from the paper that "
                 "defines the algorithm; the paper did not validate it on rietx's problems, so "
                 "tier 3 until refits of three families on either side give one answer, as "
                 "B10's solver-path switches (ruled 2026-10-20). "
                 "Ruling: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received, fourth round (2026-10-20)."),
        approved="2026-10-20"),
    Row("rietx.optimize.blocked.DENSE_JACOBIAN_MAX_BYTES", "constant", tier="invariant",
        value=268435456,
        evidence=("answer-invariant: it chooses whether a joint solve holds its Jacobian dense or "
                  "in per-pattern blocks, and the two land on one answer.  Forced each way on "
                  "three joint families (WP-2017 group D, 2026-12-20, macOS arm64, [dev]): the "
                  "PbSO4 round robin's X-ray and neutron pair, worst free parameter 5.0e-8 plain "
                  "esd, esds 7e-9 relative, Rwp 2.4e-13 relative; the 11-BM CuCr2O4 ramp's four "
                  "frames, 7.1e-8 esd; the synthetic ten-pattern LaB6 ramp, 2.9e-5 esd; the same "
                  "evaluation count and diagnostics each way on all three "
                  "(docs/wp/2017-batch/group_d_summary.md); past the cut, a synthetic 70-pattern "
                  "library (1.10 GiB dense) read 1.6e-8 esd on its coefficients "
                  "(docs/wp/1325-measure/scaling_results.txt).  Not claimed near the "
                  "pseudo-inverse cut, where the blocked path cuts per block and the two can "
                  "discard different directions; the PbSO4 test asserts its smallest equilibrated "
                  "eigenvalue sits over 1e6 times the cut (5.0e11 measured).  Above the cut "
                  "solver='trf' stays dense and warns.  Tests: tests/test_parametric_series.py::"
                  "test_a_blocked_fit_lands_on_the_dense_answer (synthetic library, 6 and 14 "
                  "patterns) and tests/test_acceptance_pbso4_round_robin.py::"
                  "test_the_blocked_joint_solve_lands_on_the_dense_answer, each within 0.01 esd"),
        grounds=("A solver-path switch held at tier 3 until refits of three families on either "
                 "side gave one answer (WP-2002, docs/wp/2002-batch/rulings.md § Rulings "
                 "received, fourth round, 2026-10-20); they do, so it is answer-invariant "
                 "efficiency, the class of _CHAIN_RANK_RTOL (generality.md § The rule).")),
    Row("rietx.optimize.blocked._DENSE_EIGEN_MAX", "constant", tier="invariant", value=64,
        evidence=("dense against Lanczos |lambda|max; it only places the pseudo-inverse cut: across "
                  "the switch (83-84 and 204 columns) |lambda|max agrees to 3.7e-14 relative against a "
                  "1e-6 tolerance, the nearest eigenvalue sits 2.4e10x the cut away, and esds, "
                  "correlations and discarded directions are bit-identical "
                  "(tests/test_parametric_series.py)"),
        grounds=("An internal split whose test asserts the identity; invariant under B10 "
                 "option 2 (ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.optimize.identifiability.EXCHANGE_MIN_LOADING", "constant", value=0.05),
    Row("rietx.optimize.identifiability.SOFT_MODES_K", "constant", value=3),
    Row("rietx.optimize.identifiability.SOFT_MODE_MIN_LOADING", "constant", value=0.1),
    Row("rietx.optimize.identifiability.TOP_CORRELATIONS_K", "constant", value=5),
    Row("rietx.optimize.least_squares._CHAIN_RANK_RTOL", "constant", tier="invariant",
        value=1e-10,
        evidence=("answer-invariant: it chooses between a directional peak-chain column per "
                  "basis direction and a column per coefficient (WP-1964 task 7), and the two "
                  "land within 7.4e-7 esd of each other on the joint LaB6 ramp at 6 and 14 "
                  "patterns; exactly proportional coefficients sit at rounding (1e-16) and "
                  "independent ones at order 1, so any cut between gives the same grouping; "
                  "tests/test_parametric_series.py::test_a_targets_column_once_serves_every_coefficient")),
    Row("rietx.optimize.least_squares._COLUMN_BATCH_MIN", "constant", tier="invariant",
        value=2,
        evidence=("answer-invariant: it chooses between at most two phase_peaks calls per "
                  "phase for a Jacobian's width, shift and cell columns and one call per column "
                  "(WP-1945), "
                  "and every column of either path is the same bytes; "
                  "tests/test_batched_columns.py::test_every_jacobian_of_a_bench_fit_is_the_"
                  "per_column_bytes")),
    Row("rietx.optimize.least_squares.FD_STEP", "constant", tier=3, value=1e-06,
        evidence=("finite-difference step (WP-2002, 2026-10-21, tests/test_cross_backend.py): every FD "
                  "column of the 23 configurations within 2.5e-4 of a Richardson oracle (5.0e-4 with "
                  "the oracle's own error, SRM 660c's extinction) against a 1e-3 bar, and at the FAP and NAC answers an answer shift of 3.3e-5 esd; fails where a "
                  "reflection sits on the Gaussian-variance floor (LaB6 and cpd-1a answers, u column "
                  "2.2e-2 off), a face of the clamp rather than of the step: 1e-8 does not cure it"),
        grounds=("A numerical setting whose domain test fails over part of the domain it claims; "
                 "tier 3 under B10 option 2 (ruled 2026-10-19) until it is ruled on."),
        approved="2026-10-19"),
    Row("rietx.optimize.least_squares.GTOL", "constant", tier=3, value=1e-12,
        evidence=("a tolerance defaulted inside opt-in solver='trf' (default 'lm', "
                  "DEFAULT_SOLVER), four orders under SciPy's own 1e-8; WP-1109 tried 1e-8: "
                  "1.22-1.27x faster on cpd-1a, 1.04x slower on cpd-2, and corundum's strain "
                  "anisotropy past test_acceptance_stephens's bar (3.64 against < 2.0); "
                  "domain test owed (B10)"),
        grounds=("A number the package chooses once the caller switches TRF on, so not caller "
                 "under the caller-tier ruling (2026-10-21); a numerical setting whose domain "
                 "test is owed, tier 3 under B10 option 2 (ruled 2026-10-19)."),
        approved="2026-10-22"),
    Row("rietx.optimize.least_squares.NFEV_PER_ITERATION", "constant", tier="invariant", value=4,
        evidence=("answer-invariant: the stage budget is max_iter x 4 evaluations; on nine "
                  "configurations from four laboratories under the shipped schedule the worst "
                  "stage used 49 of 400 (8.2x, LM) and 47 (8.5x, TRF), at most 1.39 (LM) and "
                  "1.79 (TRF) evaluations an iteration; every stage at 1e-9 leaves LM 1.24x, and a "
                  "cell walking unheld bound it once, so the invariance is the shipped schedule's "
                  "(intermediate_ftol 1e-6) and B7's ruling triggers a re-measure (WP-2002, "
                  "2026-10-21); tests/test_budget_and_tolerance_invariance.py asserts the margin under both solvers and a bit-identical answer at a quarter "
                  "of the budget"),
        grounds=("B11 (ruled 2026-10-19): a budget is treated as not affecting the answer "
                 "once a test confirms its margin under both LM and TRF."),
        approved="2026-10-19"),
    Row("rietx.optimize.least_squares.PAWLEY_SPARSE_DENSITY", "constant", tier=3, value=0.05,
        evidence=("WP-2011: banded windows break even against dense BLAS at 0.05 at 5995 x 343 "
                  "and 59498 x 2224 (macOS arm64); either side A agrees with the dense JtJ to "
                  "2e-15; NAC candidates at 0.022-0.023 (monoclinic 47 s dense-built, 34 s "
                  "sparse, one run each), FAP.XRA's closing stage at 0.38 (115 ms a build "
                  "against 2 ms); past the cut the step has the exact (shifted) Cholesky factor "
                  "and a projected search, measured on the ill-conditioned case past it: zircon "
                  "and corundum as monoclinic (601, 576 columns, 0.06), 157 and 128 products a "
                  "solve against 1204 and 1154, readings unchanged; two families. WP-2017 took "
                  "it off its second-pass list on 2026-11-05: the two builds of A agree to "
                  "2e-15 (tests/test_pawley.py::test_the_sparse_pawley_normal_equations_are_"
                  "the_dense_ones holds them to 1e-12 of A's largest entry). Since WP-2315 "
                  "(2026-11-30, PR #1902) both sides solve the step with the free block's "
                  "complete factor. The cut still chooses how lm._max_shift_over_esd reads A: "
                  "the Cauchy-Schwarz bound on a sparse A past BVLS_MAX_COLUMNS, the exact "
                  "ratio on a dense one. The bound is never under the largest exact ratio, so "
                  "a sparse stage can stop later, never earlier, and both stops meet the 0.1 "
                  "shift/esd test; the cost is iterations, unmeasured. So it owes no refits"),
        grounds=("A solver-path switch no refiner has a view on: which arithmetic forms JtJ, "
                 "never which answer beyond the stop tolerance.  Confirmed under the "
                 "maintainer's delegation of 2026-10-28 ('use your best judgement'), once its "
                 "unmeasured case was built (WP-2011, PR #1191); its evidence re-read by the "
                 "generality judge in WP-2017 (holds)."),
        approved="2026-12-20", approved_by="checked"),
    Row("rietx.optimize.least_squares.STATIONARY_ANGLE_LEVEL", "constant", tier=3, value=0.95,
        evidence=("the profile interval's own level, PARAMETER_INTERVAL_LEVEL, held equal by "
                  "test; at one angle its chi-bar-squared cut is the one-sided interval's 2.706 "
                  "(test_the_cut_is_the_chi_bar_squared_point); WP-1929 measured 3 false keeps "
                  "in 48 at 95 %"),
        grounds=("B2 option 2: the test's level, cut as the profile interval cuts, so the angle "
                 "it leaves out reports that interval in place of an esd (ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.optimize.least_squares.STATIONARY_ANGLE_MAX_ITER", "constant", tier=3, value=8,
        evidence=("two-site Pnma set (WP-1929, macOS arm64): the step reaches the floor in two "
                  "or three iterations from every stop, and stops improving after one beside a "
                  "determined angle"),
        grounds=("B2 option 2: a budget on the test's Newton step, which keeps the moment sizes' "
                 "esds free of the stopping-point artefact (ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.optimize.least_squares.STATIONARY_ANGLE_STEP", "constant", tier=3, value=0.0001,
        evidence=("central-difference step in radians on an angle of order one, which "
                  "refine._flat_rotation_axis also takes for its SVD proposal (an inline 1e-4 "
                  "until the B14 lift; the finite turn decides the hold); the test it serves "
                  "moved the two-site Pnma moduli' esds from 0.031/0.159 to 0.0015/0.0011 mu_B "
                  "(WP-1929)"),
        grounds=("B2 option 2: the difference step of the test that keeps the moment sizes' "
                 "esds free of the stopping-point artefact (ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.optimize.least_squares._STRAIN_TANGENT_FLOOR", "constant", tier=3, value=0.0001,
        evidence=("WP-2317: _strain_tangent reads a reflection's sigma^2 as no less than this "
                  "times the Stephens block's largest |sigma^2| (floored at 1), so a reflection "
                  "on the cone's face keeps a finite column. Synthetic case: test_lm_solver's "
                  "cusp toy, in this per-block form, stops 38 % above its minimum with no floor "
                  "and reaches it at 1e-9 to 1e-2 with or without an interior row; "
                  "test_jacobian's on-face test keeps every column finite. Two families, "
                  "development data, macOS arm64. The user's large-cell Pawley fits: on "
                  "contributor 5, before the landing rule, 1e-9 and 1e-6 ended at a chi2 above main's, 1e-5 to 3e-4 "
                  "below it, 1e-3 and 1e-2 above. Brucite + Stephens (CPD round-robin, lab "
                  "X-ray), five starts 1e-14 apart at the shipped state: 1e-4 and 3e-4 one "
                  "answer (chi2 to 2e-11, spread 5.6e-10 against main's 2.7e-9, 0.9e-6 esd "
                  "between starts), 1e-3 a chi2 5.2e-4 higher. The floor's form: every floor "
                  "scaled per reflection (by its own terms' sum, alone or the smaller of that "
                  "and this one) ended contributor 5 at a chi2 1.1 % above this one; the "
                  "smaller-of form gave brucite's first block column 3e10 times its central "
                  "difference. The cost of the per-block form is a low-order reflection well "
                  "inside the cone in its own terms reading the floor (strict xfail in "
                  "test_jacobian). Esds: the column is the covariance's too. At brucite's "
                  "answer, 7 of 43 reflections sit on the face, where no derivative exists, so "
                  "a central difference is no reference there; against main's secant at the "
                  "same point the S esds read 1e4, 10, 0.87 and 0.96 times, the secant's "
                  "scaling with the forward-difference step and this column's with the floor. "
                  "On the user's fits the branch's reported S esds run 1.0-2.2 times main's in "
                  "median, one term 1.3e4 times. Held-out family: none measured"),
        grounds=("A numerical setting in a derivative no refiner has a view on (no program "
                 "holds the cone, docs/practice.md); rietx's own value, inside the window "
                 "measured on two families."),
        approved="2026-12-01", approved_by="checked"),
    Row("rietx.optimize.least_squares._FACE_TEST_FLOOR_FACTOR", "constant", tier=1,
        value=0.1,
        evidence=("arithmetic: an esd the tangent's floor sets moves as the floor's square "
                  "root, so with the floor lowered by f a floor-set esd reads sqrt(f) whatever "
                  "f is; for an esd the floor sets in part, a share s of its variance, the "
                  "ratio is sqrt(1 - (1 - f) s) if the floor's part of the variance is "
                  "proportional to the floor. The absent line is stated as the share "
                  "(_FACE_ABSENT_SHARE), its ratio derived from f: 0.742 at f = 0.1. "
                  "_FACE_TEST_MOVE's 5 % (a ratio under 0.952) reads s = 0.103 at f = 0.1. "
                  "The proportional form is a model, and brucite + Stephens (2026-12-05, "
                  "shipped code) departs from it: dof.2 reads 0.628, 0.245 and 0.101 at "
                  "f = 0.1, 0.01 and 0.001, a share of 0.67, 0.95 and 0.99; dof.3 reads 0.951, "
                  "0.925 and 0.920 (0.11, 0.15, 0.15). The share read at 0.1 is the lowest of "
                  "the three, and every f gives the same absent and kept esds. The maintainer's "
                  "ruling states its line at the tenfold lowering. WP-2317 R11")),
    Row("rietx.optimize.least_squares._FACE_TEST_MOVE", "constant", tier=3, value=0.05,
        evidence=("WP-2317 R11: the relative move of a Stephens column's esd, with the "
                  "tangent's floor lowered tenfold, past which STEPHENS_ESD_FACE_DEPENDENT "
                  "fires; it makes no esd absent, _FACE_ABSENT_SHARE drawing that line "
                  "(ruled 2026-12-05). About a tenth of the esd's "
                  "variance at the 0.1 factor. The 2026-12-02 probe's ratios over the gate's "
                  "109 S esds: 0.32 (two) and 0.63, absent as more than half set by the "
                  "floor; 0.89, 0.93 and 0.94 (three, marked); every other within 0.97-1.03, "
                  "so any value between 3.1 % and 6 % gives the same marks. On the shipped "
                  "code after the 2026-12-05 main merge brucite's 0.94 reads 0.951, a 5.1 % "
                  "move at the line, which narrows that window to 3.1-5.1 %; the user's four fits, brucite, corundum, "
                  "acridine IX and the test_stephens fits. Development data, macOS arm64. "
                  "It fires on two families (brucite, the user's data); Stephens is a rare "
                  "feature, so the record's clause for fewer than three families applies, "
                  "untested beyond them. Where it fails: an esd the floor moves by 3-5 % "
                  "(about a tenth of its variance) goes unmarked"),
        grounds=("A reporting threshold no program has a view on (no program holds the "
                 "cone, docs/practice.md). The 2026-12-02 brief the maintainer ruled on "
                 "stated it as the detection of options B and C (\"At a 5 % threshold it "
                 "marks 6 of the 109 S esds\"; C \"Same detection as B\"), and he ruled C "
                 "with B's mark."),
        approved="2026-12-02"),
    Row("rietx.optimize.least_squares._FACE_ABSENT_SHARE", "constant", tier=3, value=0.5,
        evidence=("WP-2317 R11: the share of a Stephens column's esd variance the tangent's "
                  "floor sets past which the esd is absent (STEPHENS_ESD_UNAVAILABLE), read "
                  "off the ratio as sqrt(1 - (1 - f) s): under 0.742 at the 0.1 factor. The "
                  "2026-12-02 probe's ratios over the gate's 109 S esds: 0.32 (two), 0.63, "
                  "0.89, 0.93 and 0.94, every other within 0.97-1.03; at half, three are "
                  "absent and three marked, and any line from 0.24 to 0.67 gives the same "
                  "split. Brucite + Stephens on the shipped code after the 2026-12-05 main "
                  "merge: dof.0 (0.320) and dof.2 (0.628) absent, dof.3 (0.951) marked. "
                  "Development data, macOS arm64; two families (brucite, the user's data), "
                  "Stephens being a rare feature. Where it fails: an esd 45 % set by the floor "
                  "keeps its number, 55 % set has none, and nothing in the data marks the "
                  "difference"),
        grounds=("A reporting line no program has a view on (no program holds the cone, "
                 "docs/practice.md). The maintainer ruled option (c) of the R11 handover "
                 "brief (PR #2031) on 2026-12-05, which reads \"withhold an S esd once the "
                 "strain floor sets more than half its variance\" (WP-2317 R11). A number "
                 "more than half set by an internal constant is the constant's, under the "
                 "2026-12-02 ruling that a meaningless esd is not reported"),
        approved="2026-12-05"),
    Row("rietx.optimize.least_squares.TIED_BOUND_MARGIN", "constant", tier=3, value=1e-09,
        evidence=("arithmetic against lm._POLISH_FEASIBLE (1e-10), the most an accepted step "
                  "leaves a row, so the write-back's exact bound check never meets a held tied "
                  "value past its bound; the two scales differ (this one is the row at the "
                  "start, the polish's is per step), the factor 10 is free, and the value it "
                  "moves is 1e-9 of the row's scale, far under any esd; measured on the "
                  "single-fit and five-pattern held fits of test_tied_bound_rows, the second "
                  "through the later stages of mccusker_structural that start from the held "
                  "value; a miss raises the write-back error every fit raised before WP-1325"),
        grounds=("A numerical setting whose tier-1 evidence the generality review rated weak "
                 "(a margin measured once against the row's starting scale, a free factor "
                 "of 10); tier 3, ruled by Yue 2026-11-09 (WP-1325)."),
        approved="2026-11-09"),
    Row("rietx.optimize.least_squares.XTOL", "constant", tier=3, value=1e-12,
        evidence=("a tolerance defaulted inside opt-in solver='trf' (default 'lm', "
                  "DEFAULT_SOLVER), four orders under SciPy's own 1e-8; WP-1109 tried 1e-8: "
                  "1.22-1.27x faster on cpd-1a, 1.04x slower on cpd-2, and corundum's strain "
                  "anisotropy past test_acceptance_stephens's bar (3.64 against < 2.0); "
                  "domain test owed (B10)"),
        grounds=("A number the package chooses once the caller switches TRF on, so not caller "
                 "under the caller-tier ruling (2026-10-21); a numerical setting whose domain "
                 "test is owed, tier 3 under B10 option 2 (ruled 2026-10-19)."),
        approved="2026-10-22"),
    Row("rietx.optimize.lm.BVLS_MAX_COLUMNS", "constant", tier=3, value=128,
        evidence=("WP-1937, WP-1953: BVLS costs 2-34 ms at 128 columns and 10-177 s at 2000; FAP "
                  "Pawley reaches Rwp 0.0803 on one side and 0.0782 on the other (lm.py:728-735); "
                  "also the bound test's exactness limit; also the gate of lm._block_step "
                  "(WP-2315), whose step agrees with the dense route's to rounding, so that use "
                  "moves time only; second pass owed (refits of three families on either side)"),
        grounds=("A solver-path switch no refiner has a view on; kept at tier 3 until refits of "
                 "three families on either side give one answer (B10, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.optimize.lm.FTOL", "constant", tier=3, value=1e-09,
        evidence=("no stated source; one decade under SciPy's 1e-8 default (checked); GSAS-II "
                  "5.8.4's default 'min dM/M' is 1e-3, a relative chi2 change between cycles "
                  "(GSASIIobj.py:20, checked); the closing stage and the last declared stage solve "
                  "at it (WP-2045), and so does every stage under intermediate_ftol=None; at "
                  "1e-6 instead the hostile series' cpd-1b warm stage stopped at axial_sl 555 "
                  "on a frozen-window plateau and at 1e-9 reaches 0.0082, one family, "
                  "test_the_hostile_pairs_warm_stage_stops_short_of_the_runaway; INTERMEDIATE_FTOL's test measures "
                  "against it (tests/test_staged_start_invariance.py), and this value itself "
                  "was never varied; the signature default of run_least_squares, "
                  "run_multi_least_squares and lm.minimize until the B14 lift; "
                  "WP-2017 group A, 2026-11-05 (docs/wp/2017-batch/; development data; cpd-1a and SRM 660c "
                  "validate, FAP and NAC verify): 1e-8 and 1e-10 on FAP, NAC, cpd-1a and SRM 660c through "
                  "lm.minimize and run_least_squares, the last declared and closing stages "
                  "(run_multi_least_squares not exercised): worst 0.0011 plain esd, cpd-1a phases.0.scale at "
                  "1e-8, 0.957-1.043x evaluations, no reference moved past 3.2e-4 esd; at 1e-10 FAP and SRM "
                  "660c stop on exhausted fp64 with identical answers; shipped starts only; "
                  "WP-2017 group A's hard starts, 2026-11-09 (docs/wp/2017-batch/group_a_hard_20261109_summary.md; Linux x86_64 at fabfe9b3f; every phase's cell lengths +1 % and +3 % on the four families, and cpd-1a with zircon declared): no arm changed which of the nine starts reach the "
                  "shipped start's answer (FAP +1 % and +3 %, NAC +1 %, cpd-1a +1 % and with zircon do); there 1e-8 "
                  "acts on FAP, NAC and cpd-1a and 1e-10 on NAC and cpd-1a, FAP's 1e-10 arm closing on exhausted "
                  "fp64 with the shipped answer as SRM 660c's does from its shipped start, so no third family reads "
                  "the tighter side; worst 0.0012 plain esd (cpd-1a +1 % at 1e-8), no reference moved "
                  "past 3.6e-4 esd; failing case, the starts that miss: on SRM 660c +3 % 1e-8 moves 0.118 esd against "
                  "a noise arm of 0.053 at 0.69x evaluations, and polished, shipped and 1e-8 sit in different wrong "
                  "minima (Rwp 0.823 and 0.861; the answer reads 0.087); start domain, per family: FAP cells within 3 %, NAC and cpd-1a within 1 %, SRM 660c its shipped start (+1 % already misses); "
                  "WP-2017 group A's synthetic case, 2026-11-30 (docs/wp/2017-batch/group_a_ftol_synthetic.md; "
                  "macOS arm64; 20 held-out noise draws each, the bars registered before they ran; "
                  "tests/test_lm_ftol_synthetic.py): the stop decides only where the solver converges "
                  "linearly, which a misfit model gives; a LaB6 pattern with 0.2 mm displacement and "
                  "Lorentzian X 0.2 deg fitted Gaussian with a zero shift (Rwp 0.25, each decrease 0.23 of "
                  "the last) reads 1e-10 at its answer on 19 of 20 draws, ending on ftol_runs one to three "
                  "iterations after 1e-9 (the 20th on exhausted fp64), and 1e-9 sits 2.3e-4 to 4.7e-4 plain "
                  "esd from it (noise arm under 2e-8); positive arm, the residual g + a x + b x^2/2 with a "
                  "Gauss-Newton contraction rho: at rho 0.97 over 1e6 rows 1e-9 stops 0.46 esd short of "
                  "1e-10 (0.67 and 0.21 from the minimum), at rho 0.9 over 3e5 rows 1e-8 stops 0.27 from "
                  "the minimum and 1e-9 0.083; the gap grows as the square root of the row count (rho 0.9: "
                  "0.011, 0.034 and 0.108 esd at 1e4, 1e5 and 1e6 rows); the shift test the plans' last "
                  "stage runs (SHIFT_OVER_ESD_TOL) ends every case before FTOL is read, so FTOL is the stop "
                  "only where a plan sets shift_over_esd_tol to None"),
        grounds=("The last tolerance of the schedule rietx chose (WP-1123): B7's class went to "
                 "tier 3 once its invariance test failed on cpd-1a (ruled 2026-10-19), and the "
                 "schedule was kept on four families with that failure stated (the sixth "
                 "round's Q2, bar 0.1 plain esd, ruled 2026-10-21). That test holds 1e-9 "
                 "fixed, so the maintainer delegated this value's tier to the lead on "
                 "2026-10-23: tier 3, with WP-2017 refitting the four start-test families at "
                 "1e-8 and 1e-10."
                 "  WP-2017 group A, hard starts (2026-11-09): one answer at the answer from every start that"
                 " reaches it, on three families at 1e-8 and two at 1e-10, where fp64 stops the rest first; the"
                 " failing case and start domain stated in the evidence. The approval condition is not met on"
                 " the tighter side: the maintainer ruled on 2026-11-17 that approved stays 2026-10-23 until"
                 " a synthetic case reaches 1e-10, since an arm that changes nothing measures nothing (the"
                 " ruling of 2026-11-05)."
                 "  WP-2017 group A's synthetic case (2026-11-30): a misfit LaB6 fit through the staged"
                 " runner reads 1e-10 at its answer on 19 of 20 draws and gives one answer within the bar"
                 " either side, which is the third case the tighter side lacked; the positive arm shows the"
                 " measure sees a premature stop where one exists (slow contraction, 1e6 rows)."
                 " The ruling's condition is met; settled by Claude under the 2026-11-17 ruling"
                 " (the date follows a synthetic case reaching 1e-10) and the 2026-11-27 ruling"
                 " (speed against accuracy), with the failing case stated: a slow contraction over"
                 " many rows (rho 0.97 at 1e6 rows) stops 0.46 esd short of 1e-10."),
        approved="2026-12-07", approved_by="checked"),
    Row("rietx.optimize.lm.INTERIOR_FRACTION", "constant", tier=3, value=0.5,
        evidence=("the fraction-to-the-boundary rule of Coleman & Li (1996) SIAM J. Optim. 6, "
                  "418 and Nocedal & Wright (2006) section 16.6 and 19.2, whose value close to 1 "
                  "(0.995, scipy's TRF, checked in scipy/optimize/_lsq/trf.py) assumes a residual "
                  "smooth up to the face; a Stephens cone row is a sqrt, whose tangent predicts "
                  "the width after a step to 1 - f of the slack as 1 - f/2 against sqrt(1 - f): "
                  "6 % off at 0.5, 7x off at 0.995 (arithmetic). No synthetic case separates "
                  "the fraction: the cusp toy in test_lm_solver is reached by the tangent floor "
                  "alone. Two families, both development data, WP-2317 "
                  "(macOS arm64): the user's large-cell Pawley fits on a synchrotron capillary "
                  "(two 41 deg fits, one laboratory), and brucite + Stephens, the CPD "
                  "round-robin's lab X-ray pure phase. The value was chosen on the user's second "
                  "fit: 0.995 ran its Stephens stage to the 400-evaluation cap, 0.9 and 0.75 "
                  "stopped slow_descent at 129-130, 0.5 on the shift test at 31 (main: "
                  "slow_descent at 157), every reported parameter within 0.08 esd of main's. "
                  "The first fit took 12-17 evaluations at every value against main's 117, its "
                  "S terms 3.9 esd and cells 0.36 esd from main's at a chi2 0.53 % lower (main "
                  "stops short of the minimum there). Brucite gives one answer at 0.25-0.995 to "
                  "2e-7 in Rwp, 0.25 at 4x the wall. At the shipped state (floor 1e-4, "
                  "landing): contributor 5 took 23, 28 and 35 evaluations at 0.5, 0.75 and 0.9 "
                  "to one Rwp, contributor 1 12-13 at each; brucite five starts gave one "
                  "answer at all three (chi2 to 3e-9; 295-296 evaluations, main 327). Suite "
                  "Stephens fits against main, two runs each: none worse than 1e-4 in Rwp; "
                  "slower: the cone test's Pawley fit 19 to 27 evaluations and one acridine IX "
                  "perturbed start 78 to 86; faster: the hexagon arm 180 to 96, the known "
                  "answer 103 to 86, brucite 327 to 295. A row the step for the box alone takes past "
                  "its face by at least its slack lands on it (the sqrt model's own minimum is "
                  "there). Held-out family: none measured. Acts only on a LinearInequality declared "
                  "interior, the Stephens cone"),
        grounds=("A solver step rule no refiner has a view on, and no program holds the cone "
                 "(docs/practice.md); rietx's own value, since the practice it adapts sets one "
                 "for smooth residuals only."),
        approved="2026-12-01", approved_by="checked"),
    Row("rietx.optimize.lm._CONVERGED_RUNS", "constant", tier=3, value=3,
        evidence=("Coelho (2018) J. Appl. Cryst. 51, 428 stops its NIST, Rosenbrock and AntiBump runs at an "
                  "absolute |dS| under 1e-6 or 1e-7 for three consecutive iterations, and warns that "
                  "a stop can favour one schedule; Coelho (2005) stops at an Rwp change under 0.001 "
                  "for three. A test protocol in each, read 2026-11-05, with no other count tried; "
                  "WP-2017 group A, 2026-11-05 (docs/wp/2017-batch/; development data; cpd-1a and SRM 660c "
                  "validate, FAP and NAC verify): 2 and 5 on FAP, NAC, cpd-1a and SRM 660c, both arms acting on"
                  " all four: worst 0.0024 plain esd, cpd-1a profile.v, 0.891-1.132x evaluations; no reference "
                  "moved past 1.8e-4 esd; shipped starts only; "
                  "WP-2017 group A's hard starts, 2026-11-09 (docs/wp/2017-batch/group_a_hard_20261109_summary.md; Linux x86_64 at fabfe9b3f; every phase's cell lengths +1 % and +3 % on the four families, and cpd-1a with zircon declared): no arm changed which of the nine starts reach the "
                  "shipped start's answer; there both arms act on FAP, NAC and cpd-1a, worst 0.0245 plain esd "
                  "(cpd-1a with zircon at 5, at its noise arm's 0.0245) and otherwise 0.0011 (cpd-1a +1 % at 2), no "
                  "reference moved past 4.4e-4 esd; failing case, the starts that miss: on NAC +3 % both arms lose "
                  "NAC, Rwp 0.139 to 0.80, a second minimum (polished S 33x shipped's); on cpd-1a +3 % polished S "
                  "0.65x (2) and 1.40x (5) shipped's; on SRM 660c +3 % 2 moves 51.4 esd against a noise arm of 0.053; "
                  "start domain, per family: FAP cells within 3 %, NAC and cpd-1a within 1 %, SRM 660c its shipped start (+1 % already misses)"),
        grounds=("A constant that decides where a solve stops, taken from the paper that "
                 "defines the algorithm; the paper did not validate it on rietx's problems, so "
                 "tier 3 until refits of three families on either side give one answer, as "
                 "B10's solver-path switches (ruled 2026-10-20)."
                 "  WP-2017 group A, hard starts (2026-11-09): one answer at the answer on three families"
                 " from every start that reaches it, the failing case and start domain stated in the evidence."),
        approved="2026-11-17"),
    Row("rietx.optimize.lm.SLOW_DESCENT_ESD", "constant", tier=3, value=1.0,
        evidence=("WP-1334 (issue #222): a stage stops once the rest of its budget, at the "
                  "rate the last 100 evaluations lowered the cost, would lower chi2 over the next 300 by less than "
                  "SLOW_DESCENT_ESD^2 x chi2_red, the decrease one esd of joint travel buys at "
                  "a quadratic minimum (Press et al. 2007 §15.6; McCusker et al. 1999 §7 states "
                  "convergence as shift/esd). GSAS-II 5.8.4 stops on a per-cycle relative chi2 "
                  "decrease under 1e-3 after at most 3 cycles by default (GSASIIobj.py:20, "
                  "checked), looser than this. Measured on the WP's fixtures (powderline LaB6, "
                  "cpd-1a with zircon at 1e-6 and 1e-9, the 1e-9 acceptance protocols): "
                  "816 -> 539 evaluations on LaB6, worst shift 0.064 plain esd, on background "
                  "c5 beside the degenerate hump; see the WP's handover for every row; "
                  "WP-2017 group A, 2026-11-05 (docs/wp/2017-batch/; development data; cpd-1a and SRM 660c "
                  "validate, FAP and NAC verify): 0.5, 2.0 and None on the four shipped starts: never read, the"
                  " longest stage 46 evaluations against the rule's 100. Silent where it should be: NAC +1 % "
                  "(stages of 374 and 161 evaluations) and cpd-1a +1 % (155) reached the answer, every arm bit-"
                  "identical. It acts on cpd-1a +3 % and LaB6 +3 %, both of which miss the answer, worst 0.25 "
                  "and 0.013 esd under each start's noise, and on cpd-1a with zircon under three other arms, "
                  "within noise; None costs up to 2.2x evaluations; tests/test_slow_descent.py is its injected "
                  "case"),
        grounds=("A constant that decides where a solve stops, rietx's own; tier 3 until "
                 "three families on either side give one answer, as the solver's other "
                 "stopping constants (B10)."
                 "  WP-2017 group A barely reached it, so an arm that changed nothing measured nothing. The "
                 "maintainer closed the row at tier 3 on a named synthetic case (ruled 2026-11-05): "
                 "tests/test_slow_descent.py."),
        approved="2026-11-05"),
    Row("rietx.optimize.lm._SLOW_DESCENT_HORIZON", "constant", tier=3, value=300,
        evidence=("WP-1334: the evaluations the slow-descent rule projects over, the rest of "
                  "a default 400-evaluation stage after its first window; a count so the "
                  "rule does not depend on max_iter"),
        grounds=("Sets where the slow-descent rule can act; rietx's own, tier 3 with "
                 "SLOW_DESCENT_ESD."),
        approved="2026-11-03"),
    Row("rietx.optimize.lm._SLOW_DESCENT_WINDOW", "constant", tier=3, value=100,
        evidence=("WP-1334: the slow-descent window in evaluations, a quarter of a default "
                  "stage's 400, and the first point the rule is read, so no stage converging "
                  "inside test_budget_and_tolerance_invariance's asserted 4x margin (largest "
                  "measured use 49 of 400 on the shipped schedule) can reach it; such fits "
                  "are bit-identical with the rule on"),
        grounds=("Sets where the slow-descent rule can act; rietx's own, tier 3 with "
                 "SLOW_DESCENT_ESD."),
        approved="2026-11-03"),
    Row("rietx.optimize.lm._CURVATURE_GATE", "constant", tier=3, value=100.0,
        evidence=("WP-1953: 3762 of 3831 LM solves never raise lambda past 10, and the crawls it "
                  "catches pass 1e8; no measurement chose 100 over 30 or 1000; second pass owed "
                  "(refits of three families on either side); "
                  "WP-2017 group A, 2026-11-05 (docs/wp/2017-batch/; development data; cpd-1a and SRM 660c "
                  "validate, FAP and NAC verify): 30 and 1000 on the four families and nine hard starts: bit-"
                  "identical on all 13; read on cpd-1a's starts alone, 3 to 14 reads a fit; lambda climbs in "
                  "decades, so 30 and 100 fire on one trial; a gate-off arm was not run. "
                  "tests/test_lm_solver.py's two vanishing-column tests stop over twice the chi2 with it off, "
                  "synthetic; 30, 1000 and off are bit-identical on all 260 of group_a_paper_cases, "
                  "which never reach it"),
        grounds=("A solver-path switch no refiner has a view on; kept at tier 3 until refits of "
                 "three families on either side give one answer (B10, ruled 2026-10-19)."
                 "  WP-2017 group A barely reached it, so an arm that changed nothing measured nothing. The "
                 "maintainer closed the row at tier 3 on a named synthetic case (ruled 2026-11-05): "
                 "tests/test_lm_solver.py's two vanishing-column tests."),
        approved="2026-11-05"),
    Row("rietx.optimize.lm._CURVATURE_STEP", "constant", tier=1, value=0.0001220703125,
        evidence=("arithmetic: eps^(1/4) balances the difference's truncation (h^2 S''''/12) "
                  "against its rounding (4uS/h^2) (docstring); at a bound the one-sided stencil "
                  "is the same central difference centred h into the box, or from a smooth "
                  "inequality row's face into the side the row allows, never an interior "
                  "row's, whose face is a sqrt kink (WP-1955)")),
    Row("rietx.optimize.lm._BLOCK_PASSES", "constant", tier=1, value=16,
        evidence=("arithmetic: it chooses which route computes the constrained step. A settled "
                  "pass is certified by an exact read of the eliminated block's optimality "
                  "conditions, or, where a sign fails by a rounding, by the projected CG's same "
                  "active set accepted only within lm._POLISH_FEASIBLE/_POLISH_STATIONARY; an "
                  "unsettled one takes the dense route, bit for bit "
                  "(test_an_unsettled_block_step_is_the_dense_step_bit_for_bit). The two routes "
                  "agree to rounding, not to the bit: WP-2315, on a user's Stephens Pawley fit "
                  "(742 and 1 655 columns, macOS arm64), eight captured steps agreed to "
                  "1.2e-14-2.8e-11 of the step and refits to 3e-5 esd. The cap is a cost "
                  "bound: a pass that takes the flipped guess is one sparse factorisation "
                  "(0.05-0.08 s at 1 655 columns), one handed to the projected CG walks 4-12 "
                  "more, and the dense route costs 3.7-4.6 s there. Since the next guess reads the failed signs "
                  "(6th session) the 54 constrained steps of two such fits took 2-7 passes, "
                  "none fell back, and 12 captured steps were bit-identical to the CG re-check's")),
    Row("rietx.optimize.lm._EIGEN_CUT_PER_ROW", "constant", tier=1, value=2.220446049250313e-16,
        evidence=("numerical floor: eps*m, the rounding error of one inner product over m terms "
                  "(Higham 2002 §3.1; docstring)")),
    Row("rietx.optimize.lm._SHIFT_CHI2_CAP", "constant", tier=1, value=1.0,
        evidence=("arithmetic: 1 is chi2_red's expected value under correct weights, so the "
                  "shift test's esd is never wider than the counting-statistics one and the "
                  "min() can only stop a fit later than either reading (lm._max_shift_over_esd "
                  "docstring); on the scaled esd tutorial 05's warm 2 % jump stopped at chi2_red "
                  "632, Rwp 0.966, and capped reaches Rwp 0.0395 "
                  "(test_instrument_hold_noise::test_the_tutorials_step_is_reached_warm); GSAS-II "
                  "5.8.4 prints shift/esd on the GOF-scaled esd and does not stop on it "
                  "(GSASIIstrMain.py:397-402); the cost is evaluations only: CuCr2O4 ramp 848 "
                  "against 765 uncapped, cpd-1 453 against 403 (docs/wp/2317-probe/r6/RESULTS.md)")),
    Row("rietx.optimize.lm._INNER_MAX", "constant", tier="invariant", value=18,
        evidence=("answer-invariant: on nine acceptance configurations an iteration that took "
                  "a step tried at most 6 damped trials and a stage's last iteration up to 9 "
                  "(2.0x); tests/test_budget_and_tolerance_invariance.py "
                  "asserts that margin and a bit-identical answer at 9; at 4 the answer "
                  "changes (WP-2002, 2026-10-21)"),
        grounds=("B11 (ruled 2026-10-19): a budget is treated as not affecting the answer "
                 "once a test confirms its margin under both LM and TRF; TRF has no "
                 "inner loop."),
        approved="2026-10-19"),
    Row("rietx.optimize.lm._LAMBDA_FAIL_FACTOR", "constant", tier=3, value=10.0,
        evidence=("Coelho (2018) J. Appl. Cryst. 51, 428, eq (9), read 2026-11-05: prints c = 10 as the "
                  "standard formulation, eq (2), and calls the best c problem dependent. It tests the whole "
                  "schedule against that standard and never varies c. GSAS-II 5.8.4 multiplies by 10 on a "
                  "failed step and divides by 10 on a good one (GSASIImath.HessianLSQ, checked). "
                  "group_a_paper_cases, the paper's hard problems on this solver (docs/wp/2017-batch/; "
                  "synthetic, 260 fits an arm): 5 and 20 change no answer, 0.91x and 0.79x evaluations on "
                  "the cusp of eq (12); "
                  "WP-2017 group A, 2026-11-05 (docs/wp/2017-batch/; development data; cpd-1a and SRM 660c "
                  "validate, FAP and NAC verify): 5 and 20: only cpd-1a's shipped start rejects a step, worst "
                  "6.7e-6 plain esd. From hard starts reaching the answer, on cpd-1a and FAP, two families, "
                  "worst 0.0084 esd against 0.0055 noise. No arm changed whether any of the nine starts reached"
                  " the answer. On starts that miss it the value picks the minimum: on NAC +3 % both arms lose "
                  "NAC, Rwp 0.139 to 0.802 and 0.790; LaB6 +3 % arm 20 moves 118 esd against noise 0.094; "
                  "cpd-1a +3 % arm 5 reaches a lower chi2 than shipped. It is also lambda/10's factor"),
        grounds=("A constant that decides where a solve stops, taken from the paper that "
                 "defines the algorithm; the paper did not validate it on rietx's problems, so "
                 "tier 3 until refits of three families on either side give one answer, as "
                 "B10's solver-path switches (ruled 2026-10-20)."
                 "  WP-2017 group A barely reached it, so an arm that changed nothing measured nothing. The "
                 "maintainer closed the row at tier 3 on a named synthetic case (ruled 2026-11-05): "
                 "tests/test_lm_solver.py::test_a_schedule_constant_the_cusp_reaches_gives_one_answer."),
        approved="2026-11-05"),
    Row("rietx.optimize.lm._LAMBDA_FAIL_FLOOR", "constant", tier=3, value=0.1,
        evidence=("Coelho (2018) J. Appl. Cryst. 51, 428, eq (9), read 2026-11-05: prints max(lambda, 0.1) "
                  "and never varies it. GSAS-II 5.8.4's first failure sets 1e-3 instead (HessianLSQ's "
                  "lamda=-3, checked). group_a_paper_cases, the paper's hard problems on this solver "
                  "(docs/wp/2017-batch/; synthetic, 260 fits an arm): 0.01 and 1 change no answer, 1.01x "
                  "and 0.90x evaluations on the cusp of eq (12); "
                  "WP-2017 group A, 2026-11-05 (docs/wp/2017-batch/; development data; cpd-1a and SRM 660c "
                  "validate, FAP and NAC verify): 0.01 and 1: only cpd-1a's shipped start rejects a step, and "
                  "it moved one evaluation. From hard starts reaching the answer, on cpd-1a and FAP, two "
                  "families, worst 1.25e-5 esd against 2.9e-6 noise. No arm changed whether any of the nine "
                  "starts reached the answer. On starts that miss it the value picks the minimum: on NAC +3 % "
                  "both arms lose NAC, Rwp 0.139 to 0.802 and 0.771; LaB6 +3 % arm 1 moves 19.4 esd"),
        grounds=("A constant that decides where a solve stops, taken from the paper that "
                 "defines the algorithm; the paper did not validate it on rietx's problems, so "
                 "tier 3 until refits of three families on either side give one answer, as "
                 "B10's solver-path switches (ruled 2026-10-20)."
                 "  WP-2017 group A barely reached it, so an arm that changed nothing measured nothing. The "
                 "maintainer closed the row at tier 3 on a named synthetic case (ruled 2026-11-05): "
                 "tests/test_lm_solver.py::test_a_schedule_constant_the_cusp_reaches_gives_one_answer."),
        approved="2026-11-05"),
    Row("rietx.optimize.lm._M_HI", "constant", tier=3, value=10.0,
        evidence=("Coelho (2018) J. Appl. Cryst. 51, 428, eq (9), read 2026-11-05: prints Limit(r_u, 0.4, "
                  "10) and never varies the 10. group_a_paper_cases, the paper's hard problems on this "
                  "solver (docs/wp/2017-batch/; synthetic, 260 fits an arm): r_u reaches 5 on 201 of 260 "
                  "shipped fits, and 5 and 20 change no answer, 1.06x and 1.09x evaluations on the cusp of "
                  "eq (12); "
                  "WP-2017 group A, 2026-11-05 (docs/wp/2017-batch/; development data; cpd-1a and SRM 660c "
                  "validate, FAP and NAC verify): 5 and 20: no accepted step on the four shipped starts reached"
                  " r_u 5 (largest 1.51). From cell lengths +1 % and +3 % and zircon declared, the one start "
                  "reaching the answer that met it is cpd-1a with zircon, under its 0.0055 esd noise: one "
                  "family. No arm changed whether any of the nine starts reached the answer. On starts that "
                  "miss it the value picks the minimum: NAC +3 % arm 20 loses NAC, Rwp 0.139 to 0.794, under "
                  "MODEL_FAR_FROM_DATA_RWP; cpd-1a +3 % arm 5 moves 103 esd against noise 3.99, to a lower chi2"
                  " than shipped"),
        grounds=("A constant that decides where a solve stops, taken from the paper that "
                 "defines the algorithm; the paper did not validate it on rietx's problems, so "
                 "tier 3 until refits of three families on either side give one answer, as "
                 "B10's solver-path switches (ruled 2026-10-20)."
                 "  WP-2017 group A barely reached it, so an arm that changed nothing measured nothing. The "
                 "maintainer closed the row at tier 3 on a named synthetic case (ruled 2026-11-05): "
                 "tests/test_lm_solver.py::test_a_schedule_constant_the_cusp_reaches_gives_one_answer."),
        approved="2026-11-05"),
    Row("rietx.optimize.lm._M_LO", "constant", tier=3, value=0.4,
        evidence=("Coelho (2018) J. Appl. Cryst. 51, 428, eq (9), read 2026-11-05: prints Limit(r_u, 0.4, "
                  "10) and never varies the 0.4. group_a_paper_cases, the paper's hard problems on this "
                  "solver (docs/wp/2017-batch/; synthetic, 260 fits an arm): 0.2 and 0.8 change no answer, "
                  "0.60x and 0.84x evaluations on the cusp of eq (12); "
                  "WP-2017 group A, 2026-11-05 (docs/wp/2017-batch/; development data; cpd-1a and SRM 660c "
                  "validate, FAP and NAC verify): 0.8 on FAP, cpd-1a and SRM 660c, 0.2 on cpd-1a and SRM 660c "
                  "(FAP's smallest r_u 0.585; NAC never read it): worst 8.2e-6 plain esd, cpd-1a axial_sl, "
                  "noise floor 2.4e-6; no reference moved past 2.1e-6 esd; shipped starts only; "
                  "WP-2017 group A's hard starts, 2026-11-09 (docs/wp/2017-batch/group_a_hard_20261109_summary.md; Linux x86_64 at fabfe9b3f; every phase's cell lengths +1 % and +3 % on the four families, and cpd-1a with zircon declared): no arm changed which of the nine starts reach the "
                  "shipped start's answer; there 0.8 acts on FAP, NAC and cpd-1a and 0.2 on FAP +3 % and cpd-1a, so 0.2 "
                  "now reaches three families with SRM 660c's shipped start; worst 0.0247 plain esd (cpd-1a with "
                  "zircon at 0.8, at its noise arm's 0.0245) and otherwise 1.7e-4, no reference moved past 2.2e-4 "
                  "esd; failing case, the starts that miss: on NAC +3 % 0.8 loses NAC, Rwp 0.139 to 0.79 polished, "
                  "while 0.2 sits within that start's noise; on cpd-1a +3 % 0.8 reads Rwp 2.18x shipped's; on SRM "
                  "660c +3 % 0.8 and 0.2 move 0.317 and 0.111 esd against a noise arm of 0.053; start domain, per family: FAP cells within 3 %, NAC and cpd-1a within 1 %, SRM 660c its shipped start (+1 % already misses)"),
        grounds=("A constant that decides where a solve stops, taken from the paper that "
                 "defines the algorithm; the paper did not validate it on rietx's problems, so "
                 "tier 3 until refits of three families on either side give one answer, as "
                 "B10's solver-path switches (ruled 2026-10-20)."
                 "  WP-2017 group A, hard starts (2026-11-09): one answer at the answer on three families"
                 " either side from every start that reaches it, the failing case and start domain stated in"
                 " the evidence."),
        approved="2026-11-17"),
    Row("rietx.optimize.lm._NULL_CURVATURE", "constant", tier=1, value=1.4901161193847656e-08,
        evidence=("numerical floor: sqrt(eps); at the cut itself three of 1000 random problems "
                  "stayed rank-deficient, sqrt(eps) left none (docstring)")),
    Row("rietx.optimize.lm._ON_FACE", "constant", tier=1, value=1e-09,
        evidence=("numerical floor: tolerance covering the last-bit disagreement of two association"
                  " orders; the value of strategy.staged.STEPHENS_CONE_TOL (docstring); it also "
                  "decides a row: at a slack of 1e-8 a stage's start keeps or drops the "
                  "(333)/(511) Ka2 row of the SRM 660c Gamma_G^2 cone, and the two answers "
                  "differ by 0.60 plain esd on u (WP-2084, 2026-12-05); evidence only, any "
                  "retier is WP-2017's")),
    Row("rietx.optimize.lm._POLISH_FEASIBLE", "constant", tier=3, value=1e-10,
        evidence=("WP-1938 D8: 1000 random synthetic problems, the polish passed on all 898 that "
                  "crossed a row, worst row -7e-13; synthetic only; second pass owed (refits of "
                  "three families on either side). Second use (WP-2315): lm._block_step's "
                  "re-check accepts a free variable outside its box by at most this times "
                  "max(|s_R|, 1); the failures it rejected measured 1e2-1e7 outside, and the "
                  "accepted breaches were not measured. Third use (WP-2315, 6th session): a "
                  "failure past this bound takes the flipped-sign next guess instead of the "
                  "CG, which moves cost only; on the 54 constrained calls of a user's Stephens "
                  "Pawley fit at two ranges no failure fell inside it"),
        grounds=("A solver-path switch no refiner has a view on; kept at tier 3 until refits of "
                 "three families on either side give one answer (B10, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.optimize.lm._POLISH_STATIONARY", "constant", tier=3, value=1e-08,
        evidence=("WP-1938 D8: the same 1000 problems, worst stationarity residual 4e-10, eight "
                  "decades inside; synthetic only; second pass owed (refits of three families on "
                  "either side). Second use (WP-2315): lm._block_step's re-check accepts a held "
                  "variable's gradient into its box by at most this times the larger of |g_R| "
                  "and |H_R s|; the failures it rejected measured 1e-3 of |g|, and the accepted "
                  "breaches were not measured. Third use (WP-2315, 6th session): a failure "
                  "past this bound takes the flipped-sign next guess instead of the CG, which "
                  "moves cost only; on the 54 constrained calls of a user's Stephens Pawley "
                  "fit at two ranges no failure fell inside it"),
        grounds=("A solver-path switch no refiner has a view on; kept at tier 3 until refits of "
                 "three families on either side give one answer (B10, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.optimize.lm._PREDICTED_FLOOR", "constant", tier=1, value=1e-12,
        evidence=("numerical floor: rounding bound of a sum of N squares, N*eps/2 ~ 1e-12 at N ~ "
                  "9e3 (Higham 2002 §3.1; docstring: S is a sum of ~1e4 squares, resolution "
                  "~1e-16*S)")),
    Row("rietx.optimize.lm._Q_TRIGGER", "constant", tier=3, value=5,
        evidence=("Coelho (2018) J. Appl. Cryst. 51, 428, eq (9), read 2026-11-05: prints Q_u > 5, says "
                  "this case rarely occurs, and reports it on one example, AntiBump, a penalty it minimises "
                  "under BFGS. group_a_paper_cases, the paper's hard problems on this solver "
                  "(docs/wp/2017-batch/; synthetic, 260 fits an arm): under full J^T J AntiBump never fires "
                  "it in 60 fits. It fires on one of the cusp's 200, n = 0.5 from a = 0.2375, and there it "
                  "is the failing case: every step overshoots, lambda falls to exactly 0 and cannot rise "
                  "while Q stays at 10, and the fit zigzags to its 2000-evaluation budget at |a| 7.3e-5, "
                  "where 7 or the branch off stops in 13 evaluations at 4e-13; "
                  "WP-2017 group A, 2026-11-05 (docs/wp/2017-batch/; development data; cpd-1a and SRM 660c "
                  "validate, FAP and NAC verify): 3 and 7 on the four families and nine hard starts: arm 3 "
                  "acted once, on FAP (largest Q 4), 3.2e-7 plain esd, 0.98x evaluations; 7 changed nothing. "
                  "The shipped 5 fired on none of the 13 starts; "
                  "tests/test_lm_solver.py::test_lambda_schedule_branches pins the formula at a hand-set Q of "
                  "6, no fit"),
        grounds=("A constant that decides where a solve stops, taken from the paper that "
                 "defines the algorithm; the paper did not validate it on rietx's problems, so "
                 "tier 3 until refits of three families on either side give one answer, as "
                 "B10's solver-path switches (ruled 2026-10-20)."
                 "  WP-2017 group A barely reached it, so an arm that changed nothing measured nothing. The "
                 "maintainer closed the row at tier 3 on a named synthetic case (ruled 2026-11-05): "
                 "tests/test_lm_solver.py::test_the_overshoot_branch_stalls_on_the_cusp."),
        approved="2026-11-05"),
    Row("rietx.optimize.lm._Q_WINDOW", "constant", tier=3, value=10,
        evidence=("Coelho (2018) J. Appl. Cryst. 51, 428, eq (9), read 2026-11-05: prints the sum over i = "
                  "u-10 to u, eleven terms read literally, where rietx sums ten. group_a_paper_cases, the "
                  "paper's hard problems on this solver (docs/wp/2017-batch/; synthetic, 260 fits an arm): "
                  "11 and 20 are bit-identical on all 260 and 5 changes the one fit that fires the branch; "
                  "WP-2017 group A, 2026-11-05 (docs/wp/2017-batch/; development data; cpd-1a and SRM 660c "
                  "validate, FAP and NAC verify): 5 and 20 on the four families and nine hard starts: bit-"
                  "identical on all 13, largest Q 4. Arm 5 can never pass the shipped trigger, so it switches "
                  "the branch off, and that changing nothing shows the branch never fired"),
        grounds=("A constant that decides where a solve stops, taken from the paper that "
                 "defines the algorithm; the paper did not validate it on rietx's problems, so "
                 "tier 3 until refits of three families on either side give one answer, as "
                 "B10's solver-path switches (ruled 2026-10-20)."
                 "  WP-2017 group A barely reached it, so an arm that changed nothing measured nothing. The "
                 "maintainer closed the row at tier 3 on a named synthetic case (ruled 2026-11-05): "
                 "tests/test_lm_solver.py::test_the_overshoot_branch_stalls_on_the_cusp."),
        approved="2026-11-05"),
    Row("rietx.optimize.lm._ROW_ROUNDING", "constant", tier=1, value=1e-12,
        evidence=("numerical floor: rounding of the row's own evaluation, 4.5e3 eps, seven decades "
                  "under the guards' 1e-9 (docstring)")),
    Row("rietx.optimize.qpa.BRINDLEY_MU_R_FENCE", "constant", tier=2, value=0.05,
        evidence=("Brindley (1945) Phil. Mag. 36, 347: medium powders mu*D <= 0.1, D = 2R; FullProf"
                  " manual's QPA section gives the same classes (checked: FullProf_Manual.pdf, 0.01"
                  " < mD < 0.1)"
                  "; seven programs, 2026-10-21 (docs/practice.md): FullProf prints the classes; the others not checked")),
    Row("rietx.optimize.statistics.COLUMN_SAFE_EXPONENT", "constant", tier=1, value=400,
        evidence=("arithmetic: 2^-400 = 3.9e-121 squares to 1.5e-241, a normal double; 1/d^2 stays "
                  "under 1e241 (docstring, WP-1463)")),
    Row("rietx.optimize.statistics._DATA_SUPPORT_SHELLS", "constant", tier=1, value=10,
        evidence=("report scope (tier 1's cap clause, ruled 2026-10-21): the shells partition "
                  "every measured reflection at any count, their counts adding to "
                  "DataSupport's two counts (tests/test_data_support.py, NAC and LaB6); the "
                  "number sets how finely d is read and gates nothing (WP-2344)")),
    Row("rietx.optimize.statistics._TIE_RTOL", "constant", tier=1, value=1e-06,
        evidence=("numerical floor: coincident reflections an extraction starts at equal "
                  "intensity differ by rounding alone, so any value between rounding and a real "
                  "difference of intensity gives one count. On NAC (11-BM, 121 reflections on 50 "
                  "distinct lines) Le Bail, Pawley and Rietveld all read 50.00, and a start cell "
                  "moved by 1e-9 leaves it; without the tie Le Bail read 102.5 and 96.6 for the "
                  "same two starts (WP-2344 handover, 2026-12-22; "
                  "tests/test_data_support.py::test_an_extraction_counts_a_tied_pair_once)")),
    Row("rietx.optimize.statistics.EFFECTIVE_OBS_ALPHA", "constant", tier=2, value=2.0,
        evidence=("Altomare, Cascarano, Giacovazzo, Guagliardi, Moliterni, Burla & Polidori "
                  "(1995) J. Appl. Cryst. 28, 738-744, read in the paper (WP-2004, 2026-12-20): "
                  "the interval is 2theta_k +/- alpha*FWHM_k (section 2(b)); 'even alpha = 2 is "
                  "a reasonable choice' (p. 4 of the PDF), every M_ind of its Tables 3-5 is "
                  "computed at alpha = 2, and its Table 6 tests alpha = 4, which lands 6.5 % "
                  "lower on average and 13.3 % at most (p. 6). The paper sets the value and "
                  "tested it; the count is the paper's, and rietx only reports it")),
    Row("rietx.optimize.statistics.FD_COLUMN_ERROR", "constant", tier=3, value=1.0,
        evidence=("the free factor of resolved_correlation's cut, n*(FD_COLUMN_ERROR*FD_STEP)^2 "
                  "on the unit-diagonal normal matrix (WP-2050, generality review 2026-11-01). "
                  "Mechanism tier 2: GSAS-II takes correlations off a pseudo-inverse truncated "
                  "on the unit-diagonal Hessian (SVDtol, GSASIImath.setHcorr; docs/practice.md). "
                  "For: brucite's exactly degenerate Gaussian size, Gaussian strain and W triple "
                  "sits at 2.7e-15 to 4.9e-14 of |lambda|max under 1e-14 nudges, corundum's at "
                  "1.2-1.9e-12, and the next real direction (zero shift with sample "
                  "displacement, 1.3-1.4e-10) is kept. Against: FD_STEP's row records FD columns "
                  "up to 2.5e-4 from a Richardson oracle, so the 1 x FD_STEP premise is measured "
                  "on width columns only (5e-7 against jax on lab brucite); brucite's seventh "
                  "stage put the triple at 2.3x the cut under one nudge; the cut grows with n, "
                  "and no fit with n >= 100 is measured; an exact Jacobian makes it loose. "
                  "Firing side one family: the four round-robin standards (qarr, lab CuKa, "
                  "development data), with the exact identity 1/cos^2 = 1 + tan^2 as the truth"),
        grounds=("WP-2050's measured margins: at the closing stage of brucite, corundum, "
                 "zincite and fluorite the flat triple reads 0.004-0.47x the cut, brucite's "
                 "zero-shift/displacement direction >= 31x, and SRM 660c, FAP, NAC and the "
                 "LaB6 capillary nothing within 1000x; a correlation whose value is rounding "
                 "is not shown to a user, and tests/test_suite_alarms.py asserts the "
                 "unresolved mask nightly; the cut n*FD_STEP^2 approved by Yue, 2026-11-01 "
                 "(PR #1306)."),
        approved="2026-11-01"),
    Row("rietx.optimize.statistics.HILL_FLACK_Z", "constant", tier=2, value=3.0902,
        evidence=("Hill & Flack 1987 eq. 2 after Theil & Nagar 1961, read in the paper: Q is "
                  "the 0.1 % significance point of d, tested there on real X-ray and neutron "
                  "Rietveld residuals; norm.ppf(0.999) = 3.09023; RIETAN-FP's manual eq. 4.32 "
                  "and FullProf 8.20's default output print the same Q (docs/practice.md, ran on a "
                  ".sum file); gates only the instrument half of "
                  "StageResult.held, whose row carries the rule's own tier")),
    Row("rietx.optimize.statistics.MAX_SHIFT_CONVERGED", "constant", tier=2, value=0.1,
        evidence=("McCusker, Von Dreele, Cox, Louer & Scardi (1999) J. Appl. Cryst. 32, 36-50, "
                  "section 7, read in the paper (WP-2004, 2026-12-20): 'the maximum "
                  "shift/e.s.d. in the final cycle of refinement should be no more than 0.10' "
                  "(p. 11 of the PDF). The IUCr Commission on Powder Diffraction's guideline. "
                  "No source module reads it: the tests hold schemas.plan.SHIFT_OVER_ESD_TOL, "
                  "the last stage's stop, equal to it and assert converged fits land under it "
                  "(tests/test_shift_stop.py); WP-2004's inventory found no report sentence "
                  "that compares against it")),
    Row("rietx.optimize.statistics.OBS_PER_PARAMETER_MIN", "constant", tier=2, value=3.0,
        evidence=("McCusker, Von Dreele, Cox, Louer & Scardi (1999) J. Appl. Cryst. 32, 36-50, "
                  "section 9, read in the paper (WP-2004, 2026-12-20): 'The observation/"
                  "parameter ratio should be at least three and preferably five' (p. 12 of the "
                  "PDF), counting observations by Altomare et al. (1995)'s method, which "
                  "effective_observations implements. The paper sets the band; the code it "
                  "feeds, DATA_SUPPORT_LOW, is WP-2005's")),
    Row("rietx.optimize.statistics.OBS_PER_PARAMETER_PREFERRED", "constant", tier=2, value=5.0,
        evidence=("McCusker, Von Dreele, Cox, Louer & Scardi (1999) J. Appl. Cryst. 32, 36-50, "
                  "section 9, read in the paper (WP-2004, 2026-12-20): 'at least three and "
                  "preferably five' (p. 12 of the PDF). The paper sets the band; the code it "
                  "feeds, DATA_SUPPORT_LOW, is WP-2005's")),
    Row("rietx.optimize.statistics.PINV_RCOND", "constant", tier=1, value=1e-15,
        evidence=("numerical floor: 1e-15 = 4.5 eps_fp64, numpy.linalg.pinv's own default (checked:"
                  " numpy 2.5.4 docstring)")),
    Row("rietx.params.bodies.TORSION_STILL_TOL", "constant", tier=1, value=1e-06,
        evidence=("numerical floor: guards the division by the axis length and a zero Jacobian "
                  "column, and writes as exact zeros a body column's partials at an atom it "
                  "moves less than this per radian or per A (RigidBodyBlock._zero_still_atoms; "
                  "the computed residues are ~1e-16 A, tests/test_body_columns.py); 1e-6 A is "
                  "far below any structural distance")),
    Row("rietx.params.bodies._DEG", "constant", tier=1, value=0.017453292519943295,
        evidence="arithmetic: degrees to radians"),
    Row("rietx.params.bodies._SNAP_REACH", "constant", tier=1, value=0.00010000000010000001,
        evidence=("arithmetic: site_orbit's snapped position is the mean of images each within "
                  "SITE_TOL x (1 + _SITE_TOL_SLACK) of the typed site in every fractional "
                  "coordinate (its step-1 test), so the mean is too, and it lies on the site's "
                  "element. site_reach makes that a distance: |M d| is convex in d, so over the "
                  "box it peaks at a corner, this x the cell's longest body diagonal (A). "
                  "RigidBodyBlock._axis_tilt_bound makes that a tilt: with u the template's "
                  "principal axis and s_i each point's offset along it from the centroid, "
                  "n.u = sum s_i h_i / sum s_i^2 exactly (h_i the point's offset from the "
                  "site's plane or line), so the tilt's sine is at most the reach x "
                  "sum |s_i| / sum s_i^2. It replaces the comparison of that sine with "
                  "SITE_TOL itself (#1226). Its tier follows SITE_TOL's: the value is SITE_TOL "
                  "x (1 + _SITE_TOL_SLACK), both still unaudited, and the derivation has no "
                  "free factor, so it takes whatever tier SITE_TOL is given "
                  "(docs/milestones/generality.md, The rule). Tested: a CO2-like body (C-O 1.16 A) on the "
                  "P n m a mirror with an O typed up to SITE_TOL/2 off it builds at b = 6 and "
                  "20 A, as one along the P 1 2 1 2-fold does, both refused on main; a body "
                  "exempt from the overlap refusal builds at 0.99 x the bound and is refused "
                  "at 1.01 x, naming its atom (tests/test_rigid_body_special.py)"),
        grounds=("Never refuses a body whose atoms all passed the site check, and a body "
                 "tilted past it has an atom further from the element than any snap moves a "
                 "site, so no refiner's choice turns on it")),
    Row("rietx.params.derived._DEG", "constant", tier=1, value=0.017453292519943295,
        evidence="arithmetic: degrees to radians"),
    Row("rietx.params.expression.MAX_DEPTH", "constant", tier="invariant", value=64,
        evidence=("answer-invariant: a refusal limit of the expression grammar (WP-1964), never a "
                  "setting of what an accepted expression means; an expression under it parses to "
                  "the same tree at any limit, and one over it is refused by name (too_deep), "
                  "never truncated. It bounds the built tree too, a flat chain counting a level "
                  "a term, because every walk of the tree recurses (600 terms under MAX_LENGTH "
                  "raised RecursionError before); "
                  "tests/test_expression.py::test_limits_on_length_and_depth")),
    Row("rietx.params.expression.MAX_LENGTH", "constant", tier="invariant", value=4096,
        evidence=("answer-invariant: as MAX_DEPTH, a refusal limit in characters; an expression "
                  "under it parses identically at any limit, and a longer one is refused by name "
                  "(too_long); tests/test_expression.py::test_limits_on_length_and_depth")),
    Row("rietx.params.expression._DEBYE_TAIL", "constant", tier=1, value=10.0,
        evidence=("numerical floor: the switch from 32-node Gauss-Legendre to the exponential "
                  "tail of D1; the quadrature is within 4e-15 of an mpmath quadrature below "
                  "|x| = 10 (WP-1964 task 3's measurement, the constant's comment) and the tail "
                  "series is exact to rounding above it (_DEBYE_TAIL_TERMS), so the switch "
                  "moves no value past rounding")),
    Row("rietx.params.expression._DEBYE_TAIL_TERMS", "constant", tier=1, value=5,
        evidence=("arithmetic: at x >= _DEBYE_TAIL the first omitted term of the tail series "
                  "carries e^-60, about 1e-26 relative to D1, so five terms reach double "
                  "precision")),
    Row("rietx.params.expression._NOT_POWER", "constant", tier="invariant", value=3,
        evidence=("definition: the binding power that places 'not' between 'and' and the "
                  "comparisons, as the grammar page docs/docs/reference/expressions.md states "
                  "and tests/test_expression.py's table rows pin; precedence is the grammar's "
                  "meaning, so any value keeping that order parses identically")),
    Row("rietx.params.expression._UNARY_POWER", "constant", tier="invariant", value=7,
        evidence=("definition: the binding power that places unary minus above '*' and '/' and "
                  "below '^' (-x^2 = -(x^2)), as the grammar page states and the table rows pin; "
                  "any value keeping that order parses identically")),
    Row("rietx.params.parametric.FORM_TEST_LEVEL", "constant", tier=2, value=0.95,
        evidence=("Venzon & Moolgavkar (1988) Appl. Statist. 37, 87 for the profile-likelihood cut;"
                  " the 95 % level is convention, = PARAMETER_INTERVAL_LEVEL (docstring)")),
    Row("rietx.params.parametric.RANK_RTOL", "constant", tier=1, value=3.162277660168379e-08,
        evidence=("numerical floor: sqrt(PINV_RCOND) = 3.2e-8, the R diagonal at which the "
                  "covariance's pinv would discard the direction anyway (docstring derivation)")),
    Row("rietx.params.parent_cell._DEG", "constant", tier=1, value=0.017453292519943295,
        evidence="arithmetic: degrees to radians"),
    Row("rietx.params.parent_cell._MOVES_TOL", "constant", tier=1, value=1e-09,
        evidence=("numerical floor: a Jacobian entry the child's group makes zero (a right angle "
                  "against an edge or a strain) comes out at round-off, ~1e-14; one that moves a "
                  "row is of order 1e-2 or more per Å or per unit strain. The carriers it picks "
                  "equal a finite step's over the six candidate children and the five Pnma "
                  "children, and the same test asserts the gap: the largest zero is under 1e-12 "
                  "and the smallest live entry over 1e-6 "
                  "(test_a_cell_row_lists_only_the_paths_that_move_it)")),
    Row("rietx.params.vector.CELL_MIN_LENGTH_A", "constant", tier=2, value=1.5,
        evidence=("TOPAS Tech Ref Version 9 § 2.17 Table 2-1 (checked 2026-10-19): a, b, c floored "
                  "at Max(1.5, ...)"
                  "; seven programs, 2026-10-21 (docs/practice.md): TOPAS alone floors a cell length, and the other six have no floor; it binds on no real cell")),
    Row("rietx.params.vector.CELL_SAFETY_ANGLE_DEG", "constant", tier=3, value=6.0,
        evidence=("three times CELL_WINDOW_ANGLE_DEG; WP-1110's trigger: a visible phase sharing "
                  "its cell with a 2 % trace copy ran 4.16 -> 3803 A in one stage; fired in none "
                  "of WP-1523's 104 fits"),
        grounds=("A trigger for the reset only, set where no honest stage reaches (B8, ruled "
                 "2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.params.vector.CELL_SAFETY_FRACTION", "constant", tier=3, value=0.15,
        evidence=("three times CELL_WINDOW_FRACTION; worst honest single-stage move 2.8e-4 over "
                  "WP-1110's 51 transitions; WP-1110's trigger: a visible phase sharing its cell "
                  "with a 2 % trace copy ran 4.16 -> 3803 A in one stage; fired in none of "
                  "WP-1523's 104 fits"),
        grounds=("A trigger for the reset only, set where no honest stage reaches (B8, ruled "
                 "2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.params.vector.CELL_WINDOW_ANGLE_DEG", "constant", tier=3, value=2.0,
        evidence=("TOPAS Tech Ref Version 9 § 2.17 Table 2-1 (checked 2026-10-19): angles Val +- "
                  "0.2 deg per iteration, here ten iterations' worth per stage (the ten is "
                  "rietx's, and no angle was surveyed); "
                  "WP-2017 group H, 2026-11-09 (docs/wp/2017-batch/group_h_summary.md; Linux x86_64 at fabfe9b3f): "
                  "on 298 fits of group A, the four protocol families from the shipped starts and the nine hard "
                  "starts at every arm, a phase took the window in 339 of 2432 solves and a free cell column was "
                  "bounded in none, so it bound nowhere, and switched off all 13 starts are bit-identical: the "
                  "absent-phase hold (WP-1301) holds every free column moving only those phases, on the same screen "
                  "at the same values, before the solve freezes the window; positive arm, that hold off at each "
                  "stage's start: LaB6 +1 % windows a free cell in 6 of 14 solves, mid-window, so no fit shows it "
                  "binding; single fits only, the joint path's window not counted; one timed-out fit uncounted; "
                  "group G's fits not yet counted"),
        grounds=("A guard on a barely-seen phase's cell.  Tier 3, re-tiered from 2 on "
                 "2026-10-20: TOPAS bounds every phase's cell at each iteration, while this "
                 "bounds a barely-seen phase's once per stage, ten iterations' worth, and the "
                 "ten is rietx's.  The second pass counts the stages where it binds and removes "
                 "it if none do (B8)."),
        approved="2026-10-20"),
    Row("rietx.params.vector.CELL_WINDOW_FRACTION", "constant", tier=3, value=0.05,
        evidence=("TOPAS Tech Ref Version 9 § 2.17 Table 2-1 (checked 2026-10-19): a, b, c within "
                  "0.995 Val - 0.05 .. 1.005 Val + 0.05, Val re-read each iteration; a stage takes "
                  "one bound pair, so 0.5 % compounds to 5.1 % over ten iterations (the ten is "
                  "rietx's); "
                  "WP-2017 group H, 2026-11-09 (docs/wp/2017-batch/group_h_summary.md; Linux x86_64 at fabfe9b3f): "
                  "on 298 fits of group A, the four protocol families from the shipped starts and the nine hard "
                  "starts at every arm, a phase took the window in 339 of 2432 solves and a free cell column was "
                  "bounded in none, so it bound nowhere, and switched off all 13 starts are bit-identical: the "
                  "absent-phase hold (WP-1301) holds every free column moving only those phases, on the same screen "
                  "at the same values, before the solve freezes the window; positive arm, that hold off at each "
                  "stage's start: LaB6 +1 % windows a free cell in 6 of 14 solves, mid-window, so no fit shows it "
                  "binding; single fits only, the joint path's window not counted; one timed-out fit uncounted; "
                  "group G's fits not yet counted"),
        grounds=("A guard on a barely-seen phase's cell.  Tier 3, re-tiered from 2 on "
                 "2026-10-20: TOPAS bounds every phase's cell at each iteration, while this "
                 "bounds a barely-seen phase's once per stage, ten iterations' worth, and the "
                 "ten is rietx's.  The second pass counts the stages where it binds and removes "
                 "it if none do (B8)."),
        approved="2026-10-20"),
    Row("rietx.params.vector.CELL_WINDOW_PAD_A", "constant", tier=3, value=0.05,
        evidence=("TOPAS Tech Ref Version 9 § 2.17 Table 2-1 (checked 2026-10-19): the 0.05 A pad "
                  "on a, b, c; "
                  "WP-2017 group H, 2026-11-09 (docs/wp/2017-batch/group_h_summary.md; Linux x86_64 at fabfe9b3f): "
                  "on 298 fits of group A, the four protocol families from the shipped starts and the nine hard "
                  "starts at every arm, a phase took the window in 339 of 2432 solves and a free cell column was "
                  "bounded in none, so it bound nowhere, and switched off all 13 starts are bit-identical: the "
                  "absent-phase hold (WP-1301) holds every free column moving only those phases, on the same screen "
                  "at the same values, before the solve freezes the window; positive arm, that hold off at each "
                  "stage's start: LaB6 +1 % windows a free cell in 6 of 14 solves, mid-window, so no fit shows it "
                  "binding; single fits only, the joint path's window not counted; one timed-out fit uncounted; "
                  "group G's fits not yet counted"),
        grounds=("A guard on a barely-seen phase's cell.  Tier 3, re-tiered from 2 on "
                 "2026-10-20: TOPAS bounds every phase's cell at each iteration, while this "
                 "bounds a barely-seen phase's once per stage, ten iterations' worth, and the "
                 "ten is rietx's.  The second pass counts the stages where it binds and removes "
                 "it if none do (B8)."),
        approved="2026-10-20"),
    Row("rietx.params.vector.DISTORTION_DRIFT_TOL", "constant", tier=1, value=1e-09,
        evidence=("numerical floor: the write-back stores what the affine rows compute, which a "
                  "numpy sum meets to ~1e-16 (docstring); refusing past it protects a "
                  "hand-edited mode-moved coordinate, RIGID_BODY_DRIFT_TOL's rule (WP-1419); "
                  "tests/test_distortion_block.py::test_a_hand_edited_coordinate_is_refused_"
                  "and_round_off_is_not")),
    Row("rietx.params.vector.DISTORTION_SITE_TOL", "constant", tier=1, value=1e-08,
        evidence=("linear-algebra round-off: R.v - v of an allowed mode vector is ~1e-15, a "
                  "forbidden one O(1) (docstring, WP-1419); tests/test_distortion_block.py::"
                  "test_a_mode_vector_its_site_does_not_allow_is_refused")),
    Row("rietx.params.vector.PARENT_STRAIN_PD_MARGIN", "constant", tier=1, value=1e-09,
        evidence=("numerical floor: the box sum 2|s_j|.|E_j|_2 < lambda_min(C) keeps the child metric "
                  "positive definite (Weyl's inequality, Horn & Johnson, Matrix Analysis, 2nd ed., "
                  "Thm 4.3.1), and its edge can be singular; the bound sits a relative 1e-9 inside it, "
                  "so at the edge lambda_min(C + 2E) >= 1e-9 lambda_min(C), about six decades above "
                  "eigvalsh round-off, as STEPHENS_CONE_TOL. A tighter strain bound is the caller's "
                  "(Parameter.min/max, kept where tighter). test_parent_cell.py")),
    Row("rietx.params.vector.PARENT_CELL_DRIFT_TOL", "constant", tier=1, value=1e-09,
        evidence=("numerical floor: the builder and every write-back store the derived child cell itself, "
                  "so a stored cell agrees to the bit; 1e-9 relative sits above a 1e-13 round-off and below "
                  "a 1e-6 deg edit. test_the_drift_tolerance_refuses_any_edit_and_passes_round_off")),
    Row("rietx.params.vector.SIZE_CAP_ARM_RTOL", "constant", tier=1, value=1e-06,
        evidence=("numerical floor: as STRAIN_CAP_ARM_RTOL; hysteresis pinned by "
                  "test_strain_cap.py:414")),
    Row("rietx.params.vector.SIZE_CAP_RANGE_FRACTION", "constant", tier=1, value=1.0,
        evidence=("arithmetic: as STRAIN_CAP_RANGE_FRACTION, no free factor; since the 2 nm "
                  "floor went (B8, ruled 2026-10-19) the whole size bound, ~0.15 nm on a Cu "
                  "10-80 deg scan")),
    Row("rietx.params.vector.STRAIN_CAP_ARM_RTOL", "constant", tier=1, value=1e-06,
        evidence=("numerical floor: 1e-6 sits eight decades above the ~1e-14 feasibility offset and"
                  " far under any deliberate move; hysteresis pinned by test_strain_cap.py:160")),
    Row("rietx.params.vector.STRAIN_CAP_RANGE_FRACTION", "constant", tier=1, value=1.0,
        evidence=("arithmetic: a line wider than the interval it was measured over carries no "
                  "information; 1.0 is the interval itself, no free factor (docstring)")),
    Row("rietx.params.vector._ANGLE_MAX_DEG", "constant", tier=1, value=179.0,
        evidence=("arithmetic: the metric tensor is singular at 180 deg; the 1 deg margin is inert "
                  "for real cells (angles 60-120 deg)")),
    Row("rietx.params.vector._ANGLE_MIN_DEG", "constant", tier=1, value=1.0,
        evidence=("arithmetic: the metric tensor is singular at 0 deg; the 1 deg margin is inert "
                  "for real cells (angles 60-120 deg)")),
    Row("rietx.params.vector._BACKSTOP_THETA_MAX_DEG", "constant", tier=1, value=89.0,
        evidence=("numerical floor: pole guard at 2theta = 180 deg; moves no number for any pattern"
                  " ending below 2theta = 178 deg")),
    Row("rietx.params.vector._BODY_SITE_MISS_FACTOR", "constant", tier=1, value=8.0,
        evidence=("arithmetic: _refuse_body_off_its_sites's exact test R(p - o) = p - o, in "
                  "units of symmetry.SITE_TOL. For an operation fixing a body atom and its "
                  "origin mod the lattice the miss is a lattice vector plus the two positions' "
                  "residuals from their sites, each at most SITE_TOL per component for an "
                  "operation site_orbit's step 1 admitted and at most 3 x SITE_TOL for one the "
                  "snap added, so an atom on the origin's own element misses by at most "
                  "6 x SITE_TOL and one on an element a lattice vector away by at least "
                  "1 - 6 x SITE_TOL. Any factor from 6 to 1/SITE_TOL - 6 refuses the same "
                  "inputs; 8 keeps a factor of two over 6. The step-1 case, 2 x, is attained "
                  "and never exceeded on 25 site pairs in 17 groups (corner and hill-climbed "
                  "typed offsets, hexagonal, trigonal and cubic included; WP-1807 follow-up, "
                  "#1005 round 2, #1226 round 1). Tested: an atom and origin typed SITE_TOL/2 "
                  "off the P n m a mirror on opposite sides build at 8 and are refused at 1.9; "
                  "the mirror a lattice vector away is refused "
                  "(tests/test_rigid_body_special.py)"),
        grounds=("Decides no input differently from any other value in its window, so no "
                 "refiner's choice turns on it; the decision itself, a body atom on an "
                 "element a lattice vector from its origin's, is RIGID_BODY_NOT_INVARIANT's")),
    Row("rietx.params.vector._MOMENT_REFRAME_TOL", "constant", tier=1, value=1e-12,
        evidence=("numerical floor: ~4.5e3 eps, above roundoff; a frame moved 1e-12 moves the "
                  "moment by 1e-12 of its modulus (docstring)")),
    Row("rietx.params.vector._SIGMA_MAX", "constant", tier=1, value=1.3407807929942596e+154,
        evidence=("numerical floor: sqrt(float64 max) from np.finfo (the floating-point format "
                  "itself)")),
    Row("rietx.params.vector._STRAIN_COEFFICIENT_TO_DD", "constant", tier=1,
        value=0.008726646259971648,
        evidence=("arithmetic: pi/360; the Stokes-Wilson broadening is d2theta = "
                  "2 (dd/d) tan theta in radians, so a strain coefficient c in degrees "
                  "means dd/d = (pi/180) c/2; a second spelling of "
                  "caglioti.microstrain_width's constant, held equal to it by "
                  "tests/test_strain_cap.py")),
    Row("rietx.refine.AIR_SCATTER_UNDECLARED_FRACTION", "constant", value=0.005),
    Row("rietx.refine.AIR_SCATTER_UNDECLARED_SCORE", "constant", value=25.0),
    Row("rietx.refine.BACKGROUND_POINT_WINDOW", "constant", tier=3, value=21,
        evidence=("WP-2382's probe (docs/wp/2382-probe/probe5.py, 16 seeds per case, "
                  "synthetic LaB6 at 0.01° steps): the 21-channel window is the width the "
                  "simulated click averaged over; read off the same fits at 11, 41, 81 and "
                  "121 channels, the lowest clicked reading over the lowest correct one "
                  "stays 2.0 to 2.3, so no width separates the two better; one synthetic "
                  "structure and background shape, own data only"),
        grounds=("The maintainer's ruling of 2026-12-18 (WP-2382, verbatim: \"held peak: "
                 "parsimony and never false positive\"); the window was kept as built, "
                 "since no width measured separates better. Some window is forced, since "
                 "one channel's residual is noise; the click's own averaging width is the "
                 "scale on which a placed height is a claim. A count of channels, so its "
                 "width in 2θ follows the step."),
        approved="2026-12-18"),
    Row("rietx.refine.BACKGROUND_POINT_Z", "constant", tier=3, value=-15.0,
        evidence=("WP-2382's probe5 (16 seeds per case): held points on the true "
                  "background read no lower than -12.6 on sharp or broad peaks, with the "
                  "Lorentzian width held 30 % too wide or too narrow or the Gaussian width "
                  "30 % wrong either way; at -15 none fires, and on broad peaks 5 or 6 of "
                  "12 clicked points fire in every seed. A held curve half-way from the "
                  "true background to the clicked heights fires nowhere and leaves La's "
                  "Biso up to 0.29 Å² high (true 0.30) and the scale 3.4 % low; own data "
                  "only"),
        grounds=("The maintainer's ruling of 2026-12-18 (WP-2382, verbatim: \"held peak: "
                 "parsimony and never false positive\"): the statistic stays the raw "
                 "reading, without a goodness-of-fit scaling, and the cut sits below every "
                 "correct held point measured, the lowest (-12.6) less more than two "
                 "standard errors of the reading's own noise (1.0 to 1.4 over seeds), "
                 "rounded to 15. A profile wrong by more than 30 % can still fire it; the "
                 "message names that cause beside the held curve."),
        approved="2026-12-18"),
    Row("rietx.refine.DISPERSION_NEGLECT_FRAC", "constant", value=0.02),
    Row("rietx.refine.DISPERSION_NEGLECT_SEVERE", "constant", value=0.05),
    Row("rietx.refine.FLAT_PLATE_BIAS_MIN", "constant", value=0.05),
    Row("rietx.refine.FLAT_ROTATION_MOVE_FLOOR", "constant", tier=3, value=1e-06,
        evidence=("#599 fixture (R-3m:R, rh/rh111 and Poisson twins): |u x s| 7.0e-9 to 9.2e-9 "
                  "on every verdict on [111], 0.3 to 0.68 on every wrong one; profile-interval "
                  "refits 3.3e-5 to 5.9e-4 (their verdicts are discarded); simulated NiO on "
                  "R-3m:R agrees; set equal to "
                  "MOMENT_DIRECTION_SUPPORT, the stationary test's own response floor"),
        grounds=("Ruled by Mike 2026-11-18 on #1576 (WP-2018 Q6, posted "
                 "https://github.com/yue-here/rietx/pull/1576#issuecomment-6992767278): "
                 "the |u x s| floor is a named constant with an _audit row; its value is "
                 "ours. Rare feature: measured on rhombohedral moments only, untested "
                 "beyond them. Ruled by Mike on PR #2271."),
        approved="2026-12-15"),
    Row("rietx.refine.FLAT_ROTATION_SPAN_TOL", "constant", tier=3, value=1e-09,
        evidence=("overlap is 0-or-1 geometry: every wrong verdict 1 - overlap <= 1.4e-13 (#599 "
                  "and simulated NiO on R-3m:R), every right one overlap "
                  "<= 0.594; a 0.5 cut fired on 5 of 12 right verdicts on simulated NiO at 90 "
                  "deg to the axis (measured for the ruling, 2026-11-18)"),
        grounds=("Ruled by Mike 2026-11-18 on #1576 (WP-2018 Q6, posted "
                 "https://github.com/yue-here/rietx/pull/1576#issuecomment-6992767278), "
                 "amended (c): 'lies in the span' is built as overlap = 1 to roundoff; "
                 "the tolerance's value is ours. Rare feature: rhombohedral moments only, "
                 "untested beyond them. Measured on simulation only: the held real data "
                 "never decides the cut (there overlap 1 coincides with both angles free, "
                 "where it cannot fail). Ruled by Mike on PR #2271."),
        approved="2026-12-15"),
    Row("rietx.refine.FROZEN_COMPILE_CHI2_REL", "constant", value=0.01),
    Row("rietx.refine.HARMONIC_ABSENT_FRAC", "constant", value=0.001),
    Row("rietx.refine.HARMONIC_IMPLAUSIBLE_FRAC", "constant", value=0.15),
    Row("rietx.refine.LEBAIL_CONVERGED_REL", "constant", tier=3, value=0.0001,
        evidence=("WP-1323: one family, 11-BM LaB6+cBN (cell exact 16.908 to 16.908; +0.3 % 16.969 "
                  "to 16.967); stops the opt-in multi-pass alternation (lebail_passes > 1) and "
                  "labels a non-lowering pass converged; second pass owed"),
        grounds=("Stops an opt-in alternation once a pass no longer lowers Rwp; kept at the "
                 "measured value, one family (B11, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.refine.LOW_ANGLE_MIN_CHANNELS", "constant", value=10),
    Row("rietx.refine.LOW_ANGLE_UNMODELLED_RATIO", "constant", value=3.0),
    Row("rietx.refine.MAGNETIC_TICK_PURITY", "constant", value=0.05),
    Row("rietx.refine.MODEL_FAR_FROM_DATA_RWP", "constant", tier=3, value=0.8,
        evidence=("WP-1028 (c): the zero-scale attractor converges at Rwp 0.99999, honest bad fits "
                  "sit at 0.2-0.5, the failures above it at 72.25 and 2.6e3 (docstring); gates "
                  "MODEL_FAR_FROM_DATA (error), hence RefinementResult.usable, read by "
                  "solve/cost.py:477; family count not recorded, second pass owed"),
        grounds=("A fit whose calculated pattern has collapsed towards zero is no answer to any "
                 "refiner; 0.8 sits in a gap 0.3 wide below and three orders wide above (B12, "
                 "ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.refine.MOMENT_PROBE_ANGLE_RAD", "constant", tier=3, value=0.1,
        evidence=("WP-1327, WP-1929: on Cr2WO6 4 K (HB-2A) a 1e-6 step reads 5e-7 of the modulus "
                  "response at a determined direction, the 0.1 rad turn ~1e0; both signs tried "
                  "since WP-1929; one real family plus synthetic cubic and R-3m:R"),
        grounds=("Rare feature: gates the moment hold and turn, kept at the measured value and "
                 "untested beyond its one real family (B2, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.refine.PAWLEY_UNRESOLVED_REL", "constant", value=0.3),
    Row("rietx.refine.RESONANT_ABSORBER_SEVERE_BARN", "constant", value=1000.0),
    Row("rietx.refine.RESTRAINT_PAIRS_STALE_LISTED", "constant", tier="invariant", value=5,
        evidence=("answer-invariant: shortens the spelled-out list only; the count, value and "
                  "where are the same at any cap; tests/test_planarity_restraints.py::test_the_"
                  "listing_cap_changes_the_message_and_nothing_else")),
    Row("rietx.refine.RESTRAINT_TENSION_SIGMA", "constant", value=3.0),
    Row("rietx.refine.ROUGHNESS_MIN_DEPRESSION", "constant", value=0.01),
    Row("rietx.refine.SCALE_B_SEPARATION_FLOOR", "constant", tier=1, value=6.324555320336758e-08,
        evidence=("numerical floor: 2*sqrt(PINV_RCOND), where pinv's cut drops a unit pair at angle"
                  " r (eigenvalue 1-|c| ~ r^2/2 against rcond*lambda_max, lambda_max ~ 2); inherits"
                  " PINV_RCOND's tier")),
    Row("rietx.refine.SCALE_B_STEP", "constant", tier=1, value=0.001,
        evidence=("numerical floor: a displacement changes heights only, so the forward difference "
                  "is exact for the question; h sets the rounding floor eps/(2h*s^2), 1e-12 to "
                  "4e-11, three decades under the floor")),
    Row("rietx.refine.SIZE_FLAG_SIZE_A", "constant", value=50.0),
    Row("rietx.refine.SPECIES_FALLBACK_MIN_DELTA_FRAC", "constant", tier=1, value=0.0,
        evidence=("arithmetic: a cut of 0 gates nothing (|delta| < 0 never holds), so every "
                  "substitution is reported; the maintainer's choice on issue #202")),
    Row("rietx.refine.STRAIN_FLAG_WIDTH", "constant", value=1.5),
    Row("rietx.refine._CENTROID_SITES_NAMED", "constant", value=12),
    Row("rietx.refine._SUPPLIED_POLARIZATION", "constant", tier=1, value=(0.5, 0.99),
        evidence=("arithmetic: the two polarisation values the package's presets and the "
                  "Source default supply (0.5, the unpolarised beam; "
                  "DEBYE_SCHERRER_POLARIZATION), so equality with one is what "
                  "RefinementResult.instrument_at_defaults tests; decides only what is listed")),
    Row("rietx.report.NOMINAL_AXIAL_APERTURE", "constant", tier=3, value=0.02,
        evidence=("the S/L = H/L at which the report borrows its asymmetry column when a fit "
                  "declares both apertures 0; it shapes only that borrowed dOmega/d(S/L) column, "
                  "never the misfit, the fit's own four columns or a fitted value; 0.02 is a "
                  "typical lab axial ratio; fails above the data's own aperture: on SRM 660c "
                  "(refines to about 0.025/0.037) the action fires at 0.005, 0.01 and 0.02 "
                  "(gated regions 14/15, 15/15, 15/15, against 12/15 before WP-2054) and falls "
                  "silent at 0.05 (14/15, low-angle coefficients insignificant); on cpd-1c "
                  "(S/L about 0.040) it fires at 0.01, 0.02 and 0.03 (5/14, 9/14, 9/14) and falls "
                  "silent at 0.05 (7/14); at 0.02 it fires on cpd-1a (6/14) and cpd-1f (11/14); "
                  "the failure above the aperture is silence, never a wrong call (WP-2054's "
                  "nominal sweep, 2026-11-03)"),
        grounds=("A reading setting whose domain test fails over part of its domain, above the "
                 "data's own aperture; tier 3 like AXIAL_SIZING_FLOOR, whose number it shares.  "
                 "Kept a constant of its own by the maintainer's ruling (2026-11-03), so that a "
                 "change to the FCJ quadrature floor cannot move the report."),
        approved="2026-11-03"),
    Row("rietx.report.body_misfit.MISFIT_ALPHA", "constant", value=0.001),
    Row("rietx.report.body_misfit.MISFIT_BIC", "constant", value=10.0),
    Row("rietx.report.distortion.EVEN_EXPONENT", "constant", tier=1, value=4,
        evidence=("symmetry: along a mode with no part invariant under the structure's own "
                  "group the pattern has no first-order term, so dy ~ A^2 and lambda ~ A^4 "
                  "(Perez-Mato, Orobengoa & Aroyo 2010 sec. 7; WP-1419); the wrong exponent "
                  "misses the bisected crossing by a factor 1.3-6, tests/"
                  "test_distortion_totals.py::test_a_det_meets_the_bisected_crossing")),
    Row("rietx.report.distortion.LINEAR_EXPONENT", "constant", tier=1, value=2,
        evidence=("arithmetic: a mode with a first-order term moves the pattern linearly, so "
                  "lambda = sum((dy/sigma)^2) ~ A^2 (WP-1419); tests/"
                  "test_distortion_totals.py::test_a_det_meets_the_bisected_crossing")),
    Row("rietx.report.fit_range.CUT_WINDOW_DEG", "constant", tier=3, value=1.0,
        evidence=("reporting window (WP-2075, #1219): the width beside a cut over which "
                  "OutsideSpan's level, far level and slopes are read; gates nothing and acts "
                  "on nothing. Chosen on the issue's two synthetic families (rietx's own forward "
                  "model, one source under the generality rule) and read on SRM 1976a and 11-BM "
                  "LaB6 660a; untested beyond them. No program's default reports a level past "
                  "a cut, so none is a precedent"),
        grounds=("A reporting width of ours, with no null to calibrate it: the level, far "
                 "level and slopes beside each cut are read over 1 degree, the width rides on "
                 "the record (fit_range.cut_window_deg), and it gates nothing and moves no "
                 "refined value, so no action is on trial. Read on the issue's synthetic "
                 "perovskite families (each fact checked against the same fit without the "
                 "planted rise), SRM 1976a and 11-BM LaB6 660a. Where it fails: on a broad "
                 "pattern (neutron, nanocrystalline) 1 degree is only 1-3 FWHM, so one "
                 "reflection's flank can set the level and slope read beside the cut."),
        approved="2026-11-17"),
    Row("rietx.report.fit_range.STRADDLE_FWHM", "constant", tier=3, value=3.0,
        evidence=("reporting window (WP-2075, #1219): a reflection centred within this many "
                  "of its own FWHM of a cut is listed with the share of its profile past it; "
                  "gates nothing. At 3 FWHM a pseudo-Voigt's share past the cut is under 6 % "
                  "for a pure Lorentzian (arithmetic); the issue's families and the two public "
                  "patterns as for CUT_WINDOW_DEG; untested beyond them. Listing pinned on "
                  "family A by tests/test_fit_range.py: every model reflection centred within "
                  "3 FWHM of each cut (range ends and band edges) is listed and none beyond, "
                  "one channel either side of 3 FWHM, and exactly at it to the ulp"),
        grounds=("A reporting distance of ours: a reflection centred within 3 of its own FWHM "
                 "of a cut is listed with the share of its profile past the cut, the distance "
                 "rides on the record (fit_range.straddle_fwhm), and it gates nothing. "
                 "Arithmetic bounds what it leaves out, on the symmetric pseudo-Voigt reading of "
                 "each reflection's FWHM and eta (not an asymmetric profile): at 3 FWHM a pure "
                 "Lorentzian puts 5.3 % of its area past the cut and any Gaussian share less, "
                 "so an unlisted reflection has at most that share outside. Read on the issue's "
                 "synthetic families, SRM 1976a and 11-BM LaB6 660a. Where it fails: a "
                 "reflection past the model's generation margin is not listed (#1481), and "
                 "reflections_searched is approximate."),
        approved="2026-11-22", approved_by="checked"),
    Row("rietx.report.distortion.DISTORTION_REDUCED_RETEST_P", "constant", tier=3, value=0.05,
        evidence=("Hamilton (1965) Acta Cryst. 18, 502: 0.05 is one of the "
                  "significance points Hamilton's Table 1 tabulates (his Ex. 1 tests at it; "
                  "his other examples use 0.005 and 0.01); it selects which single blocks (final row DeltaBIC <= 0 and Lambda p at "
                  "or above it) get the reduced-child retest, two more refits each; gates no "
                  "output and no word; nominal for even modes, where Lambda is not chi2_m; "
                  "measured on simulated SrTiO3 P-1 (neutron), BaTiO3 P1 and quartz P1 "
                  "(Cu Ka), development data: on SrTiO3 P-1 the planted block meets the "
                  "selector on 3 of 3 seeds and reads DeltaBIC +11.6 to +17.1 reduced (test 6); "
                  "a block with DeltaBIC <= 0 just under p = 0.05 is not retested, case "
                  "unmeasured"),
        grounds=("Compute selector only: a block outside it is simply not retested, and every "
                 "row stays on the record; the level is one Hamilton tabulates, the use ours. "
                 "Ruled by Mike on PR #1916."),
        approved="2026-12-04"),
    Row("rietx.report.layer0.LAYER0_MATCH_TOL_DEG", "constant", value=0.08),
    Row("rietx.report.layer2.BACKGROUND_INCREASE_CAP", "constant", value=0.6),
    Row("rietx.report.layer2.IMPURITY_SIGMA", "constant", value=8.0),
    Row("rietx.report.layer2.NESTED_COST_MARGIN", "constant", tier=2, value=2.0,
        evidence=("Kass & Raftery (1995) J. Am. Stat. Assoc. 90, 773: 2 ln B from 2 to 6 is "
                  "'positive' evidence, so 2 is the band's lower edge and an excess of the "
                  "fuller fit's minimised cost under it cannot move a delta_bic verdict; "
                  "absolute, in the cost units delta_bic is read in; measured stopping noise "
                  "between two converged fits of one nested pair is 1.1e-7 relative, about "
                  "0.0006 cost units on issue #1685's fixture, so the margin holds until a "
                  "cost near 1e7 (the docstring's known limit); replaces optimize.lm.FTOL "
                  "(1e-9 relative, below that noise) and was chosen over GSAS-II 5.8.4's 1e-3 "
                  "relative stop (about 6 cost units there, already 'strong'); ruled by the "
                  "maintainer 2026-11-20 (WP-2220)")),
    Row("rietx.report.layer2.TEXTURE_AXIS_AMBIGUITY", "constant", value=0.8),
    Row("rietx.report.localisation.SPLIT_TOLERANCE_DEG", "constant", tier=1, value=1e-06,
        evidence=("numerical floor: two child ticks computed from one cell closer than "
                  "1e-6 deg 2theta are one position (333 and 511 of a cubic parent), so "
                  "the parent family is not split; it sits far above the fp64 rounding of "
                  "two ticks from one cell and far below a splitting any profile resolves "
                  "(a synchrotron FWHM of ~0.002 deg is 2000 times it); it sets no "
                  "warning and no action (WP-2004)")),
    Row("rietx.report.magnetic._MAGNETIC_WIDTH_FLOOR_DEG", "constant", value=1e-12),
    Row("rietx.report.magnetic._SHIFT_STEP_FWHM", "constant", tier=1, value=0.0001,
        evidence=("arithmetic: the central-difference step for a line's position derivative "
                  "(WP-2056), 1e-4 of its FWHM, so the O(h^2) truncation is ~1e-8 of the "
                  "derivative and round-off stays far below the counting noise; the shift "
                  "it feeds is reported and moves no fitted value. Tested under a stated bar "
                  "(tests/test_low_angle_asymmetry.py::test_the_derivative_step_is_converged"
                  "_to_a_millionth_with_the_asymmetry_live): with S/L = H/L = 0.03, where the "
                  "Finger-Cox-Jephcoat tail is live, the column at 1e-4 differs from the one "
                  "at 1e-5 by under 1e-6 of its peak on every line, about 6e-8 measured, "
                  "and a step of 1e-3 misses the bar")),
    Row("rietx.report.residual_structure.EDGE_WIDTHS_DEG", "constant", tier=3, value=(1.0, 3.0),
        evidence=("Issue #1215's edge widths. Synthetic (tests/test_residual_structure.py, one "
                  "source): a low-edge rise 0.1 of the background reads above 10 on both head "
                  "windows and under 4 on both tails. Read on five public standards, four "
                  "unrelated families by laboratory and instrument (NIST lab SRM 660c, GSAS-II "
                  "tutorial lab FAP, CPD round-robin lab corundum, APS 11-BM LaB6 660a and NAC; "
                  "WP-2074 handover, development data): FAP's 15-18 deg head +17, corundum's 5-8 "
                  "deg head +32, the 11-BM capillary's 2-3 deg head -11. Fails where a run is "
                  "shorter than the width (SRM 660c's per-line windows): that edge is not read"),
        grounds=("Report only: on demand (ruled 2026-11-17), no threshold, no code; a width "
                 "sets which channels one printed sum covers and moves no fitted value. Two "
                 "widths so a step at the very edge and a slope over a few degrees both show. "
                 "No dissenter found: a refiner wanting another width passes "
                 "edge_widths_deg=."),
        approved="2026-12-09", approved_by="checked"),
    Row("rietx.report.residual_structure.NULL_DRAWS", "constant", tier=1, value=2000,
        evidence=("numerical setting: the Monte Carlo draws behind each replica p value; the "
                  "smallest p is 1/2001, five times under the 0.01 count level, and a p at the "
                  "level carries a binomial error of +-0.0022. Tested under a stated bar "
                  "(tests/test_residual_structure.py::test_an_exact_models_lines_carry_no_copy): "
                  "exact-model lines at p < 0.01 stay within three times the level's rate over "
                  "ten seeds on both synthetic families")),
    Row("rietx.report.residual_structure.NULL_LEVEL", "constant", tier=3, value=0.99,
        evidence=("Issue #1215's level for the white-noise point printed beside each scan "
                  "scale. Exact-model synthetic nulls stay under it on at least 19 of 20 seeds "
                  "per family (tests/test_residual_structure.py); the three public standards "
                  "long enough to scan at 10 deg read 4.6-6.7 times above it, all five 4-22 "
                  "times at 0.3 deg (WP-2074 handover, "
                  "development data, four unrelated families). Fails as a test on real data, "
                  "where every scale exceeds it: hence a reference, never a test"),
        grounds=("Report only: a reference point printed beside a number, gating nothing "
                 "(on demand, ruled 2026-11-17). 1 % is the conventional significance level "
                 "of the issues' own tables. No dissenter found: the quantity a reader "
                 "weighs is the span and the effect in counts, which the level does not touch."),
        approved="2026-12-09", approved_by="checked"),
    Row("rietx.report.residual_structure.ON_PEAK_NET_SIGMA", "constant", tier=3, value=1.0,
        evidence=("A channel is on a peak where the model's net line is at least 1 sigma. "
                  "SRM 660c's largest 0.3 deg window, on a line, reads 100 % on peak (#1215: "
                  "100 % on (200)); under Layer 0's tick regions a 0.3 deg window on (200) "
                  "read 37 %. FAP's 10 "
                  "deg window 99 % (#1215: 99 %), the 11-BM capillary's 26 % (#1215: 26 %). "
                  "Synthetic: a hump between lines reads under 0.6, a low-edge rise 0 "
                  "(tests/test_residual_structure.py). Five public standards, four unrelated "
                  "families (WP-2074 handover, development data). Fails on a line whose tail "
                  "is under 1 sigma but still misfit: those channels read off peak"),
        grounds=("Report only: a share printed beside a window, deciding nothing (on demand, "
                 "ruled 2026-11-17). One sigma is the counting noise's own unit: where the "
                 "line is below it, a line-shape error of the line's size cannot show. No "
                 "dissenter found."),
        approved="2026-12-09", approved_by="checked"),
    Row("rietx.report.residual_structure.REPLICA_COUNT_LEVEL", "constant", tier=3, value=0.01,
        evidence=("Issue #1216's level for the per-pattern count of lines with a shifted copy, "
                  "against Binomial(L, 0.01). Exact-model synthetic lines stay within three "
                  "times its rate over ten seeds per family; a planted 5 % copy one FWHM out "
                  "is at p < 0.01 on at least 60 % of lines (tests/test_residual_structure.py). "
                  "Public standards (WP-2074 handover, development data, four unrelated "
                  "families): 19/24 SRM 660c, 12/21 FAP, 36/66 11-BM LaB6, 11/12 corundum, "
                  "43/56 NAC. Fails as a detector on real data: line-shape tails reach it"),
        grounds=("Report only: a count printed with its binomial tail, and every line's p and "
                 "q stay on the record (on demand, ruled 2026-11-17). 1 % is the issues' "
                 "conventional level. No dissenter found."),
        approved="2026-12-09", approved_by="checked"),
    Row("rietx.report.residual_structure.REPLICA_DELTA_FWHM", "constant", tier=3, value=(0.3, 2.5),
        evidence=("Issue #1216's offset range, in FWHMs of the line. Under 0.3 a shifted copy "
                  "is a width change the nuisance shift absorbs; past 2.5 the copy leaves the "
                  "line. A planted copy at 1 FWHM reads back at 1.0 +- 0.3 "
                  "(tests/test_residual_structure.py). On the public standards hits land at "
                  "both ends (SRM 660c: 10 of 19 at 2.5), so the range is a choice (WP-2074 "
                  "handover, development data, four unrelated families). Fails on a component "
                  "closer than 0.3 FWHM (a relative split of 3e-4 goes unseen, #1216)"),
        grounds=("Report only: the offsets scanned for one printed statistic per line, deciding "
                 "nothing (on demand, ruled 2026-11-17). No dissenter found."),
        approved="2026-12-09", approved_by="checked"),
    Row("rietx.report.residual_structure.REPLICA_LINE_FLOOR_SIGMA", "constant", tier=3, value=20.0,
        evidence=("Issue #1216's floor: a line is scanned when its net peak stands 20 sigma. "
                  "A 5 % copy of a 20-sigma line is 1 sigma at its top, the least the scan can "
                  "find. Public standards: SRM 660c scans 24 lines, FAP 21 (183 ticks "
                  "skipped as weak or crowded), 11-BM LaB6 66, corundum 12, NAC 56 (WP-2074 "
                  "handover, development data, four unrelated families). Fails on a weak "
                  "pattern: no line is scanned and the table is empty"),
        grounds=("Report only: which lines one printed table covers, deciding nothing (on "
                 "demand, ruled 2026-11-17); every skipped tick is counted in n_skipped. No "
                 "dissenter found."),
        approved="2026-12-09", approved_by="checked"),
    Row("rietx.report.residual_structure.REPLICA_WINDOW_FWHM", "constant", tier=3, value=3.5,
        evidence=("The replica window's half-width and its isolation radius, in FWHMs: the "
                  "largest offset (2.5) plus one FWHM, so the furthest copy's core lies inside "
                  "the window. Issue #1216 isolated at 2.5; at 2.5 SRM 660c's amplitudes read "
                  "1.6-35 % (median 10.5 %), at 3.5 1.2-8.4 % (median 3.5 %; #1216 reported "
                  "0.7-3.6 %). Chosen on SRM 660c alone; the other four standards are its "
                  "held-out cases (WP-2074 handover, development data, four unrelated "
                  "families): median amplitudes 0.9-5.9 % at 3.5. Fails on a crowded "
                  "pattern: fewer lines are isolated"),
        grounds=("Report only: the window one printed statistic reads, deciding nothing (on "
                 "demand, ruled 2026-11-17). Departs from #1216's 2.5 for the reason in the "
                 "evidence. No dissenter found."),
        approved="2026-12-09", approved_by="checked"),
    Row("rietx.report.residual_structure.RUN_GAP_NEIGHBOURS", "constant", tier=1, value=5,
        evidence=("arithmetic: the local median step is taken over five steps each side, so "
                  "one wide step is outvoted ten to one and a change of step between scan "
                  "segments (SRM 660c: 0.008 to 0.016 deg) moves the median with it. Tested "
                  "(tests/test_residual_structure.py::test_a_run_breaks_at_an_excluded_gap_and"
                  "_not_at_a_step_change): a step change makes no break, one missing channel "
                  "makes one")),
    Row("rietx.report.residual_structure.RUN_GAP_STEPS", "constant", tier=1, value=1.5,
        evidence=("arithmetic: one excluded channel doubles the step, so any factor between 1 "
                  "and 2 separates a gap from a uniform grid; 1.5 is the midpoint. Tested by "
                  "the same test as RUN_GAP_NEIGHBOURS. SRM 660c's per-line windows read 24 "
                  "runs, one per measured window")),
    Row("rietx.report.residual_structure.SCAN_MAX_RUN_FRACTION", "constant", tier=3, value=0.25,
        evidence=("Issue #1215's rule: a scale is scanned on a run only where its window is at "
                  "most a quarter of the run; a window as long as the run is the run's edge "
                  "sum, which the edge windows report. SRM 660c's per-line windows (about 3 "
                  "deg) scan only at 0.3 deg; NAC's 22 deg run is not scanned at 10 deg "
                  "(WP-2074 handover, development data). The analytic null is held within 0.15 "
                  "of a Monte Carlo down to a window of a quarter of the run "
                  "(tests/test_residual_structure.py)"),
        grounds=("Report only: which scales one run is read at, deciding nothing (on demand, "
                 "ruled 2026-11-17); a scale with no run scanned says so (n_runs_scanned 0). "
                 "No dissenter found."),
        approved="2026-12-09", approved_by="checked"),
    Row("rietx.report.residual_structure.SCAN_SCALES_DEG", "constant", tier=3, value=(0.3, 1.0, 3.0, 10.0),
        evidence=("Issue #1215's widths, degrees 2theta: a line, a cluster, a background wave, "
                  "a hump. Synthetic: a planted hump 3 deg wide is found at 10 deg over its "
                  "position at 4-12 % of the background (tests/test_residual_structure.py). "
                  "Public standards (WP-2074 handover, development data, four unrelated "
                  "families): FAP +24.8 over 43-53 deg (#1215: +25 over 43-53), 11-BM LaB6 "
                  "+25.9 over 10-20 deg (#1215: +26 over 10-20). Fails where runs are short: "
                  "SRM 660c reads at 0.3 deg only"),
        grounds=("Report only: the widths one function reports at, each with its own null, "
                 "deciding nothing (on demand, ruled 2026-11-17). Degrees rather than line "
                 "widths, since a background feature's width does not scale with "
                 "resolution; a caller passes scales_deg= for others. No dissenter found."),
        approved="2026-12-09", approved_by="checked"),
    Row("rietx.report.residual_structure._NU_RHO", "constant", tier=1, value=0.5825971579390108,
        evidence=("mathematics: -zeta(1/2)/sqrt(2 pi), the constant of Siegmund's "
                  "discrete-sampling correction nu(x) ~ exp(-0.5826 x) (Siegmund 1985, "
                  "Sequential Analysis; Siegmund & Yakir 2007 sec. 4.4). The scan's analytic "
                  "99 % point is held within 0.15 of a 4000-draw Monte Carlo of the same scan on "
                  "five configurations (tests/test_residual_structure.py::test_the_analytic_"
                  "null_meets_a_monte_carlo_of_the_same_scan)")),
    Row("rietx.report.satellites._FWHM_FALLBACK_DEG", "constant", value=0.2),
    Row("rietx.report.schemas.BACKGROUND_ABSORPTION_NOTABLE", "constant", value=0.25),
    Row("rietx.report.schemas.COLLECT_DATA_CONFIDENCE", "constant", value=0.5),
    Row("rietx.report.schemas.CONTENTS_MAX_TEMPLATE_R2", "constant", value=0.3),
    Row("rietx.report.schemas.CONTENTS_MIN_INTENSITY_SHARE", "constant", value=0.5),
    Row("rietx.report.schemas.CONTENTS_MIN_REGIONS", "constant", value=4),
    Row("rietx.report.schemas.CONTENTS_MIN_SIGN_MINORITY", "constant", value=0.25),
    Row("rietx.report.schemas.EXCHANGEABLE_MIN_R2", "constant", value=0.9),
    Row("rietx.report.schemas.EXCHANGE_PARTNER_MIN_SIGNIFICANCE", "constant", value=5.0),
    Row("rietx.report.schemas.IMPURITY_SHIFT_CAP", "constant", value=0.3),
    Row("rietx.report.schemas.LEBAIL_GAP_CYCLES", "constant", value=5),
    Row("rietx.report.schemas.LEBAIL_GAP_NOTABLE", "constant", value=1.5),
    Row("rietx.report.schemas.MAGNETIC_WIDTH_MIN_REFLECTIONS", "constant", value=2),
    Row("rietx.report.schemas.MAGNETIC_WIDTH_MOMENT_SHIFT_SIGMA", "constant", value=1.0),
    Row("rietx.report.schemas.MAGNETIC_WIDTH_PURITY", "constant", value=0.05),
    Row("rietx.report.schemas.MAGNETIC_WIDTH_SIGMA", "constant", value=3.0),
    Row("rietx.report.schemas.MAGNETIC_WIDTH_TAIL_FWHM", "constant", value=2.0),
    Row("rietx.report.schemas.MATURITY_MAX_RWP", "constant", value=0.35),
    Row("rietx.report.schemas.MATURITY_MIN_EXPLAINED_FRACTION", "constant", value=0.4),
    Row("rietx.report.schemas.MATURITY_MIN_MISFIT_SHARE", "constant", value=0.2),
    Row("rietx.report.schemas.MAX_GRAM_CONDITION", "constant", value=10000.0),
    Row("rietx.report.schemas.MIN_COEF_SIGNIFICANCE", "constant", value=3.0),
    Row("rietx.report.schemas.MIN_REGION_CHI2_RED", "constant", value=1.5),
    Row("rietx.report.schemas.MIN_REGION_R2", "constant", value=0.5),
    Row("rietx.report.schemas.MOMENT_PAIR_RHO_MIN", "constant", value=0.95),
    Row("rietx.report.schemas.MOMENT_SUPPORT_SIGMA", "constant", value=3.0),
    Row("rietx.report.schemas.OFF_REGION_CHI2_RED_HIGH", "constant", value=1.5),
    Row("rietx.report.schemas.OFF_REGION_DW_LOW", "constant", value=1.0),
    Row("rietx.report.schemas.REINDEX_MIN_FAR_FRACTION", "constant", value=0.5),
    Row("rietx.report.schemas.REINDEX_MIN_FAR_REGIONS", "constant", value=3),
    Row("rietx.report.schemas.RESOLUTION_LIMITED_MIN_FRACTION", "constant", value=0.5),
    Row("rietx.report.schemas.RESOLUTION_LIMITED_MIN_R2", "constant", value=0.9),
    Row("rietx.report.schemas.RESOLUTION_LIMITED_MIN_REGIONS", "constant", value=3),
    Row("rietx.report.schemas.RIVAL_DECISIVE_MIN_CHI2_RATIO", "constant", value=1.1),
    Row("rietx.report.schemas.SEPARABILITY_MIN_SS_RATIO", "constant", value=2.0),
    Row("rietx.report.schemas.SHIFT_PAIR_WINDOW_DEG", "constant", value=1.0),
    Row("rietx.report.schemas.SHIFT_TICK_PROXIMITY_FWHM", "constant", value=1.0),
    Row("rietx.report.schemas.SOFT_MODE_NOTABLE_EIGENVALUE", "constant", value=0.003),
    Row("rietx.report.schemas.STRAIN_MAX_GRAM_CONDITION", "constant", value=1000.0),
    Row("rietx.report.schemas.STRAIN_MIN_ANISOTROPY", "constant", value=1.3),
    Row("rietx.report.schemas.STRAIN_MIN_R2", "constant", value=0.5),
    Row("rietx.report.schemas.STRAIN_MIN_REFLECTIONS", "constant", value=6),
    Row("rietx.report.schemas.TEXTURE_IMPURITY_MARGIN", "constant", value=0.05),
    Row("rietx.report.schemas.TEXTURE_MIN_R2", "constant", value=0.5),
    Row("rietx.report.schemas.TEXTURE_MIN_REFLECTIONS", "constant", value=4),
    Row("rietx.report.schemas.TEXTURE_MIN_STRENGTH", "constant", value=0.03),
    Row("rietx.report.schemas.TRAJECTORY_MAX_ACTIONS", "constant", tier=1, value=5,
        evidence=("cap on what a report lists (generality.md § The rule, tier 1): a "
                  "trajectory rung keeps the first five active suggestions in the "
                  "report's own rank order and counts the rest in "
                  "StageReport.n_actions_omitted, vetoed ones counted apart; "
                  "tests/test_report_apply.py::test_a_trajectory_rung_keeps_the_ranked_"
                  "head_and_counts_the_rest asserts both at 0, 4, 5, 6 and 9 active; "
                  "the full FitReport is never capped by it (WP-2004)")),
    Row("rietx.report.schemas.VALIDITY_RADIUS_FWHM", "constant", value=0.4),
    Row("rietx.report.strain._C", "constant", tier=1, value=5.729577951308232e-05,
        evidence=("arithmetic: (180/pi)*1e-6, the unit factor of "
                  "crystallography.stephens.strain_width_deg (radians to degrees 2theta, "
                  "and the 1e-6 of the Stephens (1999) width), which analyse_strain "
                  "divides back out to recover sigma^2(M); a different value would "
                  "disagree with the width the forward model drew (WP-2004)")),
    Row("rietx.report.strain._GAUSS_NEWTON_ITERATIONS", "constant", value=4),
    Row("rietx.report.strain._QUOTABLE_WEIGHT_FRAC", "constant", value=0.01),
    Row("rietx.report.tof_banks.LEAVE_ONE_OUT_MAX_ITER", "constant", tier=3, value=10,
        evidence=("ours, a runaway guard: one stage, no closing stage, 40 residual "
                  "evaluations (10 x NFEV_PER_ITERATION) per leave-one-out refit. On the "
                  "synthetic 90/150 deg pair the refits converge in 3 and 4 evaluations; "
                  "on HRPD LaTaO4 (furnace and room-temperature runs, both DIFCs held) "
                  "in 6-11, and 7-36 with a bank's rise and decay rates free "
                  "(2026-12-10). A test sets the cap to 1 iteration and reads max_iter, "
                  "4 evaluations, no value (tests/test_tof_multibank.py)"),
        grounds=("A refit that reaches the cap reports max_iter and its row carries no "
                 "value, so the cap bounds the wait and decides no finding."
                 " Ruled by Mike on PR #2018."),
        approved="2026-12-15"),
    Row("rietx.report.tof_banks.MISFIT_CHI2_RATIO", "constant", tier=3, value=2.0,
        evidence=("our proposal, set on ISIS development data (HRPD Si chi2_red 1.0-1.3 "
                  "across banks, and GEM); public readings: WISH 1.38 (MnNdMnSbO6, DataShare "
                  "10.7488/ds/1408); POLARIS Li7Zn0.5SiS6 1.12 (rietx, the open data of "
                  "doi:10.1021/acs.chemmater.2c00320), 1.24 and 1.65 (the authors' TOPAS "
                  "fits); SuperHRPD (J-PARC) 2.65-4.02 on the 172 deg bank of three published "
                  "GSAS-II fits (doi:10.1107/S1600576723002133), which fire with no known "
                  "truth. Synthetic WISH, a 90 deg bank's DIFC offset: 3e-3 reads 2.3-4.96 and "
                  "fires 60/60; 1e-3 reads 1.08-1.48 and fires 0/60; clean <= 1.09, 0/60 "
                  "false alarms (2026-12-09). The only gate since the share retired (D160): "
                  "LANSCE NPDF development runs (rietx fits), the two long-d banks of two "
                  "runs fire and carry unmodelled lines between the reflections; the public "
                  "WISH fit with one bank's DIFC planted x(1 + 5e-3) reads 1.54 there and is "
                  "missed; on a GEM development "
                  "pattern two banks above the ratio with no single-bank cause fire "
                  "(2026-12-10); the families: ISIS (WISH, POLARIS, HRPD) and LANSCE NPDF "
                  "as rietx fits, J-PARC SuperHRPD on the authors' fits; untested beyond "
                  "these"),
        grounds=("Keeps the ordinary spread of reduced chi2 across banks (Toby 2006 p. 69) "
                 "out of a warning. Dissenter: a refiner who knows the backscattering bank "
                 "is the sharpest reads a high chi2_red there as resolution, not misfit "
                 "(Toby 2006 p. 69). Ruled by Mike on PR #2018."),
        approved="2026-12-15"),
    Row("rietx.report.tof_banks.SIGMA_LAGS", "constant", tier=3, value=(2, 3),
        evidence=("the shortest lags of a 1-20 scan on peak-free stretches after removing a "
                  "smoothed baseline; here the difference is of y - y_calc, and on the HRPD "
                  "Si banks (chi2_red 12-13) the ratio is 1.00 at lag 1 and 2.1-2.2 at lag 20, "
                  "the model's misfit between peaks; lag 1 left out on ordinarily reduced "
                  "GEM development banks and the public WISH banks (2026-11-09), where it "
                  "reads the neighbour correlation rebinning leaves: on WISH (DataShare "
                  "10.7488/ds/1408) 0.66-0.71 at lag 1 against 0.78-0.89 at lags 2-3 "
                  "(2026-12-09); lag 1 is not depressed on SNS POWGEN, LANSCE NPDF "
                  "development banks (rietx fits) or J-PARC SuperHRPD "
                  "(doi:10.1107/S1600576723002133, the authors' fits: 0.90-1.04 against "
                  "0.92-1.04); it is on POLARIS (doi:10.1021/acs.chemmater.2c00320, 0.48-0.77 "
                  "against 0.64-0.86), and where it is, lags 2-20 read flat (2026-12-10); "
                  "ISIS, SNS, LANSCE and J-PARC"),
        grounds=("Short lags cancel a smooth misfit; lag 1 reads the correlation "
                 "rebinning puts between neighbouring channels, which is not a sigma "
                 "error. Ruled by Mike on PR #2018."),
        approved="2026-12-11"),
    Row("rietx.report.tof_banks.SIGMA_MIN_PAIRS", "constant", tier=3, value=50,
        evidence=("our floor, under which a lag is not read; a coverage gap on dense "
                  "patterns: POLARIS Li7Zn0.5SiS6 448 K with its sample can (four phases, "
                  "rietx fit, the open data of doi:10.1021/acs.chemmater.2c00320) offers fewer "
                  "than 10 peak-free pairs per lag in all five banks, so the code is silent "
                  "there by construction, as on a dense GEM development pattern; honest "
                  "white noise falls outside the band 10.5 % / 5.1 % / 1.3 % of the time at "
                  "20 / 30 / 50 pairs (0.1 % at 100); resampled peak-free gaps of public "
                  "POWGEN, SuperHRPD and POLARIS banks spread wider still at 20-30 pairs; the "
                  "silent banks measured offer under 40 pairs, a window-width gap a lower "
                  "floor does not reach (2026-12-10); ISIS, SNS, LANSCE and J-PARC"),
        grounds=("Fewer pairs give a ratio whose own scatter (~1/sqrt(2n)) exceeds the band. "
                 "Ruled by Mike on PR #2018."),
        approved="2026-12-11"),
    Row("rietx.report.tof_banks.SIGMA_RATIO_BAND", "constant", tier=3, value=(0.7, 1.25),
        evidence=("HRPD Si 0.92-1.04, LaTaO4 1.0-1.28 (2026-11-06); WISH, five public bank "
                  "pairs (MnNdMnSbO6, DataShare 10.7488/ds/1408), 0.78-0.87 at lags 2-3, "
                  "which the earlier 0.8 lower edge flagged; the 0.7 edge was retuned on "
                  "those WISH banks and on ordinarily reduced GEM development banks "
                  "(2026-11-09). Poisson synthetic banks 0.88-1.11 in 240 fits. A badly "
                  "fitted WISH set (CaFeFeNbO6 300 K, chi2_red 26-63, DataShare "
                  "10.7488/ds/7460) reads 1.17-2.08 and fires on three banks, the ratio "
                  "rising from lag 1 to 20: the band reads misfit as sigma when the fit is "
                  "poor (2026-12-09); beyond ISIS (2026-12-10): J-PARC SuperHRPD "
                  "Sr(Co,Zn)2Fe16O27 (doi:10.1107/S1600576723002133, the authors' fits, "
                  "curvature mask) 0.93-1.03; POLARIS Li7Zn0.5SiS6 "
                  "(doi:10.1021/acs.chemmater.2c00320, the authors' fits, curvature mask) "
                  "0.82-0.85 and bank 5 at 448 K 0.66; SNS POWGEN and LANSCE NPDF "
                  "development banks inside the band when well fitted; sigma := sqrt(y) on "
                  "normalised data reads 0.02-0.06 on SuperHRPD and POLARIS and fires on "
                  "every well-fitted bank but one POWGEN frame; the upper edge is reached by "
                  "unmodelled signal between reflections on NPDF long-d banks; honest white "
                  "noise leaves the band 1.3 % of the time at 50 pairs; measured on ISIS, SNS (POWGEN) and LANSCE (NPDF) banks by rietx fits, and on J-PARC and POLARIS banks from the authors' fit files; development data"),
        grounds=("Outside it, if the scatter is the counting noise, a bank carries more "
                 "than about 1.5x, or less than about half, the 1/sigma^2 weight its counts "
                 "justify; above the band a reading that grows from lag 2 to lag 3 is "
                 "misfit between the reflections, which also crosses the upper edge "
                 "(LANSCE NPDF development banks). Ruled by Mike on PR #2018."),
        approved="2026-12-11"),
    Row("rietx.report.texture._BLOCK_ELEMENTS", "constant", tier="invariant",
        evidence="Answer-invariant by construction: a memory bound that only partitions "
                 "the r grid (WP-1335); "
                 "tests/test_report_cost.py::test_the_blocked_texture_grid_scores_bit_identically "
                 "holds blocks of one r and of 50 to the one-r-at-a-time loop's scores, to the bit.",
        value=2097152),
    Row("rietx.report.texture._EQUIV_REF_R", "constant", value=0.5),
    Row("rietx.report.texture._ORDER_RANK_TOL", "constant", tier=1, value=1e-08,
        evidence=("numerical floor: the rank cut of the order screen's weighted solve "
                  "(WP-1974), on columns scaled to their unpartitioned norm, so for a column "
                  "orthogonal to the rest a singular value is the fraction of a harmonic "
                  "term the extraction's partition leaves (collinear visible terms also "
                  "give small ones); measured and asserted: tests/test_texture.py::"
                  "test_the_order_screen_rank_tolerance_sits_in_a_gap records orders 2-8 "
                  "over -1 (full and short range), 2/m, mmm, -3m1 (with and without O), "
                  "6/mmm and m-3m: largest dropped 7.6e-16 (c4_3, c6_3, c8_3 on a one-atom "
                  "-3m1 phase), smallest kept 2.1e-4 (order 8 of a P -1 phase read to 60 "
                  "deg, collinear visible terms; 0.13 on the other six), so any tolerance "
                  "from 1e-12 to 1e-4 gives the same ranks on these cases (roundoff is 1e-15 on "
                  "arm64, above 1e-14 on one Linux leg).  Where visible "
                  "terms are collinear without a gap the cut decides the rank that "
                  "added_rank and delta-BIC read; the screen reports min_kept_sv and "
                  "does not warn")),
    Row("rietx.schemas.fraction.FRACTION_PROFILE_DCHI2", "constant", tier=2, value=3.84,
        evidence=("Venzon & Moolgavkar (1988) Appl. Statist. 37, 87: profile-likelihood cut at the "
                  "chi-squared(1) 95 % point (docstring)")),
    Row("rietx.schemas.fraction.FRACTION_PROFILE_FWHM_MAX_SPAN", "constant", tier=3, value=0.5,
        evidence=("WP-1320: on the full span a pinned width outran the frozen windows "
                  "(FROZEN_COMPILE_STALE at 85 deg on an 85 deg fixture, not at 60 deg); inline "
                  "in default_fwhm_grid until the B14 lift"),
        grounds=("A numerical setting of the width grid, on the default path since the "
                 "skill sends every agent to profile_fraction (B12's ruling); tier 3 with a "
                 "test bounding its error over the claimed domain owed, tier 1 once it "
                 "passes (B10 option 2, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.schemas.fraction.FRACTION_PROFILE_FWHM_MIN", "constant", tier=3, value=0.01,
        evidence=("grid start below a lab instrument's own width; the skill tells agents to call "
                  "profile_fraction (SKILL.md), so no longer opt-in"),
        grounds=("A numerical setting of the width grid, on the default path since the "
                 "skill sends every agent to profile_fraction (B12's ruling); tier 3 with a "
                 "test bounding its error over the claimed domain owed, tier 1 once it "
                 "passes (B10 option 2, ruled 2026-10-19). "
                 "Rulings: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received (2026-10-19), "
                 "§ Rulings received, fourth round (2026-10-20)."),
        approved="2026-10-19"),
    Row("rietx.schemas.fraction.FRACTION_PROFILE_N_FWHM", "constant", tier=3, value=11,
        evidence=("the number of widths the grid samples; the skill tells agents to call "
                  "profile_fraction (SKILL.md), so no longer opt-in"),
        grounds=("A numerical setting of the width grid, on the default path since the "
                 "skill sends every agent to profile_fraction (B12's ruling); tier 3 with a "
                 "test bounding its error over the claimed domain owed, tier 1 once it "
                 "passes (B10 option 2, ruled 2026-10-19). "
                 "Rulings: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received (2026-10-19), "
                 "§ Rulings received, fourth round (2026-10-20)."),
        approved="2026-10-19"),
    Row("rietx.schemas.indexing.INDEX_MIN_INDEXED_FRACTION", "constant", value=0.9),
    Row("rietx.schemas.indexing.MAX_RELATIVE_SIGMA_Q", "constant", value=0.001),
    Row("rietx.schemas.indexing.MIN_LINES_PER_DOF", "constant", value=5.0),
    Row("rietx.schemas.indexing.PAIR_CLUSTER_HALF_WIDTH_DEG", "constant", value=0.01),
    Row("rietx.schemas.indexing.PAIR_MAX_M", "constant", value=8),
    Row("rietx.schemas.indexing.PAIR_MAX_P", "constant", value=0.01),
    Row("rietx.schemas.indexing.PAIR_MIN_CLUSTERED", "constant", value=3),
    Row("rietx.schemas.indexing.PAIR_MIN_Z", "constant", value=4.0),
    Row("rietx.schemas.indexing.PAIR_NULL_REPLICATES", "constant", value=200),
    Row("rietx.schemas.indexing.PAIR_REFUTE_K_FRACTION", "constant", value=0.6),
    Row("rietx.schemas.indexing.PAIR_WINDOW_DEG", "constant", value=0.2),
    Row("rietx.schemas.indexing.PEAK_ALIAS_RATIO_RANGE", "constant", value=(0.25, 4.0)),
    Row("rietx.schemas.indexing.PEAK_ALIAS_TOL_FWHM_FRAC", "constant", value=0.3),
    Row("rietx.schemas.indexing.PEAK_ASSUMED_ESD_DEG", "constant", value=0.02),
    Row("rietx.schemas.indexing.PEAK_ASYMMETRY_MIN_SIGMA", "constant", value=4.0),
    Row("rietx.schemas.indexing.PEAK_AXIAL_TAIL_MAX_FWHM", "constant", value=3.5),
    Row("rietx.schemas.indexing.PEAK_DETECT_SEPARATION_FWHM_FRAC", "constant", value=0.25),
    Row("rietx.schemas.indexing.PEAK_FDR_Q", "constant", value=0.01),
    Row("rietx.schemas.indexing.PEAK_KEEP_COMPONENT_MIN_DELTA_BIC", "constant", value=6.0),
    Row("rietx.schemas.indexing.PEAK_MAX_RESEED_PASSES", "constant", value=2),
    Row("rietx.schemas.indexing.PEAK_MIN_HEIGHT_SIGMA", "constant", value=5.0),
    Row("rietx.schemas.indexing.PEAK_MIN_PROMINENCE_SIGMA", "constant", value=3.0),
    Row("rietx.schemas.indexing.PEAK_MIN_USABLE_LINES", "constant", value=20),
    Row("rietx.schemas.indexing.PEAK_NO_INTENSITY_SIGMA", "constant", value=1.0),
    Row("rietx.schemas.indexing.PEAK_POSITION_BOUND_FWHM", "constant", value=0.5),
    Row("rietx.schemas.indexing.PEAK_POSITION_ESD_MAX_DEG", "constant", value=180.0),
    Row("rietx.schemas.indexing.PEAK_REFUTED_SIGMA", "constant", value=3.0),
    Row("rietx.schemas.indexing.PEAK_SATELLITE_MAX_RATIO", "constant", value=0.25),
    Row("rietx.schemas.indexing.PEAK_SATELLITE_NEAR_FWHM", "constant", value=1.5),
    Row("rietx.schemas.indexing.PEAK_SHOULDER_MIN_SIGMA", "constant", value=5.0),
    Row("rietx.schemas.indexing.PEAK_WIDTH_BOUND_FACTORS", "constant", value=(0.0001, 5.0)),
    Row("rietx.schemas.indexing.PEAK_WIDTH_CENSUS_N", "constant", value=12),
    Row("rietx.schemas.indexing.PEAK_WIDTH_SCALE_BOUNDS", "constant", value=(0.5, 50.0)),
    Row("rietx.schemas.indexing.PEAK_WINDOW_FWHM_MULT", "constant", value=4.0),
    Row("rietx.schemas.indexing.SHIFT_ALLOWANCE_K_ESD", "constant", value=3.0),
    Row("rietx.schemas.indexing.SMITH_VOLUME_C1", "constant", value=0.6),
    Row("rietx.schemas.indexing.SMITH_VOLUME_C2", "constant", value=0.0052),
    Row("rietx.schemas.instrument.BRAGG_BRENTANO_RADIUS_MM", "constant", tier=3, value=217.5,
        evidence=("no source stated; 217.5 mm is the Bruker D8 Advance's standard radius "
                  "(recalled); the bragg_brentano geometry refuses a missing radius, so the "
                  "preset's default exists to stop the refusal; only the specimen displacement reads "
                  "it, as s/R (model/corrections.py), so a wrong radius rescales the reported "
                  "displacement in mm and leaves the fit, the cell and Rwp unchanged; nothing "
                  "records it as assumed, which WP-2015 owes; bragg_brentano's signature "
                  "default until the B14 lift"),
        grounds=("The goniometer radius is a fact about the caller's instrument, outside the "
                 "pattern; kept as the preset's default (B9, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.schemas.instrument.DEBYE_SCHERRER_POLARIZATION", "constant", tier=3, value=0.99,
        evidence=("APS 11-BM instrument-parameter files (docstring, GSAS POLA convention), one "
                  "facility; a wrong K moved a refined Biso by 12 sigma (WP-1311 item 2); "
                  "debye_scherrer's signature default until the B14 lift"),
        grounds=("The beam's polarisation is a fact about the caller's instrument, outside the "
                 "pattern; 0.99 stays the preset's held value (B9, ruled 2026-10-19). B9 also "
                 "asked for it to be recorded as assumed: RefinementResult.instrument_at_defaults "
                 "lists it when held there (WP-2015)."),
        approved="2026-10-19"),
    Row("rietx.schemas.instrument.EXTRA_PEAK_FWHM_MAX", "constant", tier=1, value=0.5,
        evidence=("arithmetic: the frozen evaluation window is k(eta.max) * fwhm.max + "
                  "WINDOW_MIN_DEG, so a finite max is what makes the windowed peak exact "
                  "(an infinite one is refused, PeakComponent._window_bounds_are_finite); "
                  "0.5 deg sets the default window near +-8 deg, a cost the caller resizes "
                  "by stating max")),
    Row("rietx.schemas.instrument.EXTRA_PEAK_FWHM_MIN", "constant", tier=3, value=0.005,
        evidence=("a chosen floor on a declared extra peak's width: 5 channels at the "
                  "0.001 deg step of 11-BM, the finest scan tested (the constant's comment); outside practice's "
                  "range, which floors only the pole (TOPAS 1e-6, MAUD 1e-7, FullProf 1e-10; "
                  "docs/practice.md), and its reason is the dead column: a Gaussian narrower than "
                  "about 0.03 of the step has an exactly-zero column, reported only by its "
                  "absent esd; synthetic case (tests.test_extra_components.synthetic_hump_case "
                  "with a one-channel spike, WP-2350 § Measured: a width walked to the floor): "
                  "at 0.005, 6 of 8 walks end near the floor and all 6 carry "
                  "COVARIANCE_DIRECTION_DISCARDED and FLAT_DIRECTION; at 1e-6, 5 of 8 end on it "
                  "with no warning; a dead column at 0.005 needs a step above about 0.16 deg; "
                  "fails where a real line is sharper, at 11-BM's or ID22's low-angle widths, "
                  "where the caller states a lower fwhm.min"),
        grounds=("Kept as it stands by the maintainer's ruling of 2026-12-13 on WP-2350's "
                 "question (option b, keep the floors and close the question): the floor keeps "
                 "a peak walked below what the scan resolves reporting itself, which a "
                 "pole-only floor does not until a fit names a dead free column."),
        approved="2026-12-13"),
    Row("rietx.schemas.instrument.HARMONIC_WEIGHT_SEED", "constant", tier=3, value=0.01,
        evidence=("answer-invariant behind the closing stage only (closing_window_tol=None "
                  "keeps the 0.15 esd it moved before): seeds 0.001 and 0.3 against 0.01 within "
                  "0.1 plain esd (at most 0.003) at true lambda/2 weights 0, 0.003 and 0.05, a "
                  "synthetic CW neutron corundum drawn by the package's own forward model, the "
                  "one family a harmonic has here (tests/test_staged_start_invariance.py, the "
                  "sixth round's Q2 bar)"),
        grounds=("The maintainer delegated this tier to the lead on 2026-10-23 ('use your best "
                 "judgement'), on the generality judge's reading that an answer-invariant claim "
                 "has no conditional form (MAGNETIC_SIZING_FLOOR's precedent): tier 3, with "
                 "WP-2017 measuring the start without the closing stage on three families."),
        approved="2026-10-23"),
    Row("rietx.schemas.instrument.HUMP_FWHM_MIN", "constant", tier=3, value=0.1,
        evidence=("a chosen floor on a hump's width: 5 steps of 0.02 deg, the finest "
                  "routine step, under background.diagnostics.STEPS_PER_FWHM_MIN (the "
                  "constant's comment); outside practice's range, which floors only the pole "
                  "(TOPAS 1e-6, MAUD 1e-7, FullProf 1e-10; docs/practice.md); the same "
                  "dead-column reason as EXTRA_PEAK_FWHM_MIN, whose WP-2350 walk measured the "
                  "pole-only floor ending silent in 5 of 8 runs; a hump at its floor is also "
                  "named by HUMP_TOO_NARROW; fails on a fine scan, where 0.1 deg is 100 "
                  "channels at 11-BM's 0.001 deg step and binds before HUMP_TOO_NARROW (about "
                  "0.02 deg) can fire, and on a time-of-flight bank, where it reads as 0.1 us, "
                  "below the underflow on channels tens of us wide (the generality-review "
                  "judge, 2026-12-09)"),
        grounds=("Kept as it stands by the maintainer's ruling of 2026-12-13 on WP-2350's "
                 "question (option b, keep the floors and close the question), over the "
                 "judge's 2026-12-09 finding that the value is a chosen width."),
        approved="2026-12-13"),
    Row("rietx.schemas.instrument.KA2_RATIO", "constant", tier=2, value=0.5,
        evidence=("GSAS-II 5.8.4's default lab instrument carries I(L2)/I(L1) = 0.5 "
                  "(defaultIparms.py:35, GSASIIpwd.py:5782; checked); the 2j+1 degeneracy ratio, "
                  "with measured integrated ratios a few percent above it (Hoelzer et al. 1997, "
                  "the B14 review's source) and a diffracted-beam monochromator clipping it; "
                  "lab_bragg_brentano refines it and mccusker_default holds it, a B9 assumption "
                  "RefinementResult.instrument_at_defaults records (WP-2015); the bragg_brentano and flat_plate_transmission signature default "
                  "until the B14 lift")),
    Row("rietx.schemas.instrument.PACKING_FRACTION", "constant", tier=3, value=0.6,
        evidence=("docstring: 0.3-0.6 typical for a tapped powder, 0.64 random close packing of "
                  "spheres; no measurement; GSAS-II 5.8.4's absorption calculator starts at 0.50 "
                  "(Absorb.py:89, checked in the batch); read only to estimate mu_r or mu_t from a "
                  "declared capillary radius or thickness; the Geometry field default and the "
                  "debye_scherrer and flat_plate_transmission signature default until the B14 "
                  "lift"),
        grounds=("The packing is a fact about the caller's specimen, read only by an estimate "
                 "the caller opts into by declaring a radius or a thickness; kept (B9, ruled "
                 "2026-10-19). "
                 "Ruling: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received, second round (2026-10-19); the packing fraction's "
                 "own entry is docs/wp/2002-batch/batch.md § B9."),
        approved="2026-10-19"),
    Row("rietx.schemas.instrument.PSPLINE_LAMBDA_SMOOTH", "constant", tier=3, value=1.0,
        evidence=("WP-1454: derived (lambda = 1 suppresses features narrower than a knot "
                  "spacing); Rwp and Biso flat from 0.1 to 100 on IUCr CPD sample 2 and 11-BM "
                  "NAC; the BackgroundPSpline field default, BackgroundPSpline.for_range's "
                  "default and auto_background's literal until the B14 lift"),
        grounds=("On the default path, since the skill tells every agent to call "
                 "auto_background, which builds every P-spline at it (B12, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.schemas.instrument.TCHZ_CEILING_DEG", "constant", tier=3, value=180.0,
        evidence=("the width of the 2theta axis (180 deg for X and Y, its square for U, V and W), "
                  "four orders over any measured line, so no fit reaches it; it exists for TRF, "
                  "which scales a step by a finite bound's distance and by 1 for an infinite one: "
                  "CPD brucite Stephens under TRF stopped at Rwp 0.17891, one S_HKL t = -203, "
                  "without it, and at 0.17878 with the pre-removal t values with it, the closing "
                  "stage off (one family); with the closing stage on, TRF collapses that fit "
                  "again (t = -268), so the Stephens suite declines it; none of the seven "
                  "programs bounds these widths, the reason named here; since "
                  "2026-10-23 its negative is also the U, V and Y floor, for the "
                  "same reason"),
        grounds=("A solver-path setting, held at tier 3 as B10's are until refits of three "
                 "families under TRF agree with and without it; kept on the maintainer's ruling "
                 "(the sixth round's Q7, (a), 2026-10-21). "
                 "Rulings: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received (2026-10-19), § Sixth round's answers (2026-10-21); "
                 "the retier from 1 to 3 is under the judge's TCHZ_CEILING_DEG verdict in "
                 "docs/wp/2002-the-single-fit-actions.md (commit 1f58008b6)."),
        approved="2026-10-21"),
    Row("rietx.schemas.instrument._DIFC_MIN", "constant", tier=1, value=1.0,
        evidence=("physics: DIFC = (m_N/h)(L1+L2)2 sin(theta) is strictly positive; 1 us/A is three"
                  " orders under the smallest real bank (GEM bank 1, ~740)")),
    Row("rietx.schemas.instrument._WAVELENGTH_MIN_A", "constant", tier=1, value=0.001,
        evidence=("physics: lambda <= 0 puts every reflection at 2theta = 0; 1e-3 A is three orders"
                  " under any diffraction wavelength (docstring)")),
    Row("rietx.schemas.instrument._ZERO_BOUND", "constant", tier=1, value=1e-12,
        evidence=("numerical floor: 1e-12 is the value under which a stored min meant no bound "
                  "before schema 0.46 (docstring)")),
    Row("rietx.schemas.interval.PARAMETER_INTERVAL_BRACKET_GROWTH", "constant", tier=3,
        value=2.0,
        evidence=("no stated source; doubling from one esd; where window recompiles give a "
                  "profile several crossings the growth can choose which one the bracket holds "
                  "(the generality judge, 2026-10-23); fit and run_stage call profile_interval "
                  "for every moment angle the stationary test leaves out (B2 option 2); inline "
                  "in _walk until the B14 lift"),
        grounds=("A numerical setting of the profile walk, on the default path since B2 "
                 "option 2; tier 3 with a test bounding its error over the claimed domain "
                 "owed (WP-2017), tier 1 once it passes (B10 option 2, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.schemas.interval.PARAMETER_INTERVAL_CHI2_TOL", "constant", tier=3, value=0.01,
        evidence=("fit and run_stage call profile_interval for every moment angle the "
                  "stationary test leaves out (B2 option 2, 2026-10-19), 20-32 refits an angle on the "
                  "two-site Pnma fixtures"),
        grounds=("A numerical setting of the profile walk, on the default path since B2 "
                 "option 2; tier 3 with a test bounding its error over the claimed domain "
                 "owed, tier 1 once it passes (B10 option 2, ruled 2026-10-19). "
                 "Rulings: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received, third round (2026-10-19), "
                 "§ Rulings received, fourth round (2026-10-20)."),
        approved="2026-10-19"),
    Row("rietx.schemas.interval.PARAMETER_INTERVAL_LEVEL", "constant", tier=2, value=0.95,
        evidence=("Venzon & Moolgavkar (1988) Appl. Statist. 37, 87 for the interval; 95 % is the "
                  "conventional level and the caller's argument (docstring)")),
    Row("rietx.schemas.interval.PARAMETER_INTERVAL_MAX_REFITS", "constant", tier=3, value=60,
        evidence=("fit and run_stage call profile_interval for every moment angle the "
                  "stationary test leaves out (B2 option 2, 2026-10-19), 20-32 refits an angle on the "
                  "two-site Pnma fixtures"),
        grounds=("A numerical setting of the profile walk, on the default path since B2 "
                 "option 2; tier 3 with a test bounding its error over the claimed domain "
                 "owed, tier 1 once it passes (B10 option 2, ruled 2026-10-19). "
                 "Rulings: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received, third round (2026-10-19), "
                 "§ Rulings received, fourth round (2026-10-20)."),
        approved="2026-10-19"),
    Row("rietx.schemas.interval.PARAMETER_INTERVAL_SETTLE_RUNS", "constant", tier=3, value=4,
        evidence=("fit and run_stage call profile_interval for every moment angle the "
                  "stationary test leaves out (B2 option 2, 2026-10-19), 20-32 refits an angle on the "
                  "two-site Pnma fixtures"),
        grounds=("A numerical setting of the profile walk, on the default path since B2 "
                 "option 2; tier 3 with a test bounding its error over the claimed domain "
                 "owed, tier 1 once it passes (B10 option 2, ruled 2026-10-19). "
                 "Rulings: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received, third round (2026-10-19), "
                 "§ Rulings received, fourth round (2026-10-20)."),
        approved="2026-10-19"),
    Row("rietx.schemas.interval.PARAMETER_INTERVAL_XTOL", "constant", tier=3, value=0.001,
        evidence=("fit and run_stage call profile_interval for every moment angle the "
                  "stationary test leaves out (B2 option 2, 2026-10-19), 20-32 refits an angle on the "
                  "two-site Pnma fixtures"),
        grounds=("A numerical setting of the profile walk, on the default path since B2 "
                 "option 2; tier 3 with a test bounding its error over the claimed domain "
                 "owed, tier 1 once it passes (B10 option 2, ruled 2026-10-19). "
                 "Rulings: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received, third round (2026-10-19), "
                 "§ Rulings received, fourth round (2026-10-20)."),
        approved="2026-10-19"),
    Row("rietx.schemas.pattern.POISSON_FLOOR_COUNTS", "constant", tier=2, value=1.0,
        evidence=("TOPAS weights a file without esds by 1/Max(Yobs, 1) (Technical Reference "
                  "section 6.2, docs/wp/2002-batch/rulings.md B5); GSAS-II 5.8.4's xye reader "
                  "gives w = 0 at y <= 0 instead (imports/G2pwd_xye.py:172-185, checked); one "
                  "rule for PatternData.sig, RefinementResult.sig, background.diagnostics and "
                  "io.formats.base.sigma_from_scaled, four literals until the B14 lift; since "
                  "WP-1952 also the σ <= 0 points under nonpositive_sigma='poisson'")),
    Row("rietx.schemas.plan.CLOSING_WINDOW_TOL", "constant", tier=1, value=0.001,
        evidence=("numerical setting with a domain test (tests/test_window_domain.py, "
                  "test_the_closing_stage_meets_the_bar): its windows are within 0.1 sigma of "
                  "5e-5's at every point on SRM 660c, FAP, cpd-1a and 11-BM NAC (0.022-0.091), "
                  "and the closing answer within 0.1 plain esd of the 5e-5 fixed point on FAP, "
                  "cpd-1a and NAC (0.008-0.019); LaB6 misses that by 0.908 esd on U from the "
                  "Gaussian-variance clamp, which moves U at any window (WP-1955); 1.05-2.05x the "
                  "fit time (WP-2002, the sixth round's Q1 and Q2)")),
    Row("rietx.schemas.plan.CORRELATION_GUARD", "constant", value=0.98),
    Row("rietx.schemas.plan.INTERMEDIATE_FTOL", "constant", tier=3, value=1e-06,
        evidence=("behind the closing stage, with the last declared stage converged (WP-2045), "
                  "1e-6 against every stage at 1e-9 within 0.1 plain esd on FAP, cpd-1a and "
                  "11-BM NAC (0.000, 0.000, 0.000) and on cpd-1a with an absent zircon declared "
                  "(0.009, from 0.185 before WP-2002's width twin hold and 0.035 before "
                  "WP-2045); SRM 660c read 8.82 esd on axial_sl while S/L and H/L were "
                  "both free, its mirrored minima (WP-2012), and reads 0.000 since WP-2012 "
                  "held H/L on that protocol (6e-6 on w; WP-2084, 2026-12-05); "
                  "net of the converged last declared stage and the closing stage, 52/49, "
                  "51/46 and 277/175 evaluations on FAP, 11-BM NAC and cpd-1a (1.06-1.58x), "
                  "94/69 on SRM 660c (1.36x; WP-2084, 2026-12-05) and 1221/311 on cpd-1a with the absent zircon "
                  "(3.93x, two stages at 1e-9 ending at their 400-evaluation budget); wall "
                  "clock ranges overlap on FAP and NAC, fits under 2 s (WP-2045 probe7, "
                  "2026-11-02, macOS arm64); WP-2002 B7's 1.00-2.15x (2026-10-21) "
                  "predates the closing stage"),
        grounds=("Cost only (ruled 2026-11-01): on today's schedule, the last declared stage "
                 "converged and the closing stage kept, 1.06-1.58x fewer evaluations than "
                 "every stage at 1e-9 on FAP, 11-BM NAC and cpd-1a, for answers within "
                 "0.0004 plain esd of that arm (bar 0.1; WP-2045 probe7, 2026-11-02). "
                 "In median wall clock that is 1.02-1.14x, under 0.3 s a fit. "
                 "The failing case the 2026-10-21 approval was weighed against, an absent "
                 "zircon run to the iteration limit at the tight tolerance, passes at 0.009 "
                 "esd since WP-2045, at 3.9x fewer evaluations and 2.2x less wall clock. "
                 "LaB6's 8.82 esd is the "
                 "S/L and H/L mirror (WP-2012), "
                 "not an accuracy loss from the tolerance."),
        approved="2026-11-01"),
    Row("rietx.schemas.plan.INTERMEDIATE_LORENTZ_WINDOW_TOL", "constant", tier=3, value=0.01,
        evidence=("the TOF track's staged-tolerance measurement (2026-09-29), 63 fits on the "
                  "committed synthetic Si bank, three noise seeds x gamma1 = 0, 2 and 10 us/A, the"
                  " five-stage TOF plan: under this rule (arm L2) every final parameter within "
                  "0.0058 esd of the all-1e-4 plan (bar 0.1; 0.0087 the worst of the six arms "
                  "tried), stage count identical, all converged; the whole fit 1.2-3.6x cheaper in"
                  " wall clock (CPU 0.33-0.72x on three counted fits), the coarse stages 10-50x; "
                  "the Gaussian branch compiles bit-identical windows, having no Lorentzian tail "
                  "to size; renormalising bought no parameter agreement and raised a Lorentzian "
                  "peak 1.56 % of its height against 0.18 %; on SNS NOMAD Si (SRM 640c) bank 1, "
                  "which has a flat direction, a staged plan with 1e-2 on the whole window lands "
                  "on the same minimum from the state a coarse window prefers; this branch's "
                  "gamma1 = 5 fixture: max |d|/esd 3.0e-4 against a bar of 0.1 "
                  "(tests/test_tof_staged_window.py::test_the_answer_is_the_answer_tolerances). "
                  "Measured before the closing stage existed, which adds one 1e-4 solve to both "
                  "arms; not measured on a real gamma != 0 bank (none obtainable), a multi-bank "
                  "fit or a chained series: one synthetic family, untested beyond it"),
        grounds=("Cost only, as INTERMEDIATE_FTOL: the reported numbers are never a coarse "
                 "stage's, since the last declared stage and the closing stage run at "
                 "TOF_WINDOW_AREA_TOL; every final parameter stayed within 0.006 esd of the "
                 "all-1e-4 plan for a 1.2-3.6x cheaper fit; only the Lorentzian component is "
                 "loosened, so a Gaussian-branch bank (every real bank the track holds) is "
                 "bit-identical; None is the bit-identical way back.  Measured on one synthetic "
                 "family only. "
                 "Ruling: #1548, the maintainer's tier-3 approvals of 2026-11-17 "
                 "(issuecomment-6963317985)."),
        approved="2026-11-17"),
    Row("rietx.schemas.plan.PHASE_SUPPORT_SIGMA", "constant", tier=3, value=3.0,
        evidence=("WP-1523: 3 sigma, = indexing ABSENT_SIGMA by test; 20 blank fits read 1 phase "
                  "seen, 9 at the old 1 sigma; fails on a real phase at ~1/16 000 of a strong "
                  "one's scale, seen in 1 fit of 8; own fixtures only; second pass owed (a weighed "
                  "phase at 0.1-1 wt %, a minor phase started one FWHM off its cell)"),
        grounds=("The hold it gates passes the judgement ground; the 3 sigma is rietx's own, "
                 "which Currie (1968) does not carry; kept at its value as the default of a "
                 "caller's option, PlanSpec.phase_support_sigma with None for off (B1, ruled "
                 "2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.schemas.results.HIGH_CORRELATION_MAX", "constant", tier=1, value=10,
        evidence=("report scope (tier 1's cap clause, ruled 2026-10-21): it bounds only the "
                  "printed view of HIGH_CORRELATION and of FLAT_DIRECTION, each on its own "
                  "budget; the rows shown are the strongest by |rho| and nothing below the "
                  "cap survives, the _OMITTED row counts exactly what was left out, and the "
                  "stored result.diagnostics keeps every row, so a series still counts a pair "
                  "ranked eleventh in every pattern "
                  "(tests/test_high_correlation_dedup.py::test_cap_keeps_the_worst_ten_and_names_the_rest, "
                  "::test_the_cap_is_never_applied_to_a_stored_diagnostics_list; "
                  "tests/test_walking_bounds.py::test_each_pair_keyed_code_is_capped_on_its_own_budget)")),
    Row("rietx.schemas.structure.BISO_SEED", "constant", tier=3, value=0.5,
        evidence=("starts 0.5 and 1.5 within 0.1 plain esd behind the closing stage on FAP and "
                  "11-BM NAC (0.000, 0.000; tests/test_staged_start_invariance.py); cpd-1a 0.070 "
                  "until the width twin hold kept a start-dependent X/Y split, 15.68 on zincite's "
                  "lor_strain since (WP-2002, a strict xfail); LaB6's two starts land in its "
                  "mirrored axial minima (1.16 esd, 9.36 before WP-2002; WP-2012), a strict "
                  "xfail; the Atom.biso "
                  "default and the literal of three readers for a site with no ADP "
                  "(crystallography/cif.py, io/recipe.py, io/projects/topas.py) until the B14 "
                  "lift"),
        grounds=("The maintainer delegated this tier to the lead on 2026-10-23 ('use your best "
                 "judgement'), on the generality judge's reading that an answer-invariant claim "
                 "has no conditional form (MAGNETIC_SIZING_FLOOR's precedent): tier 3, with "
                 "WP-2017 measuring the start without the closing stage on three families."),
        approved="2026-10-23"),
    Row("rietx.schemas.structure.MARCH_R_MIN", "constant", tier=1, value=1e-06,
        evidence=("arithmetic: the March factor (r^2 cos^2 a + sin^2 a / r)^(-3/2) divides by "
                  "r, a pole at 0; at 1e-6 the factor (<= 1e18) and its r-derivative "
                  "(<= 3e24) are finite at every angle, cos^2 a clamped to [0, 1] "
                  "(test_robustness_external.py, test_preferred_orientation.py); "
                  "lowered from 0.15, an Rwp-chosen floor, by the B9 ruling 2026-10-19")),
    Row("rietx.schemas.structure.MOMENT_FLOOR_MU_B", "constant", tier=3, value=0.001,
        evidence=("WP-1327: 1e-3 muB, three orders under the smallest resolvable ordered moment; "
                  "NIST BT-1 LaMnO3 and HB-2A Cr2WO6 only; read by solve_magnetic, sequential's "
                  "reseed and the magnetic report, and no single-fit code holds at it (batch "
                  "appendix 11)"),
        grounds=("Rare feature: a modulus at 1e-3 muB has no direction and a vanishing column, so "
                 "every refiner treats it as absent; kept at the measured value, untested beyond "
                 "two neutron families (B2, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.schemas.structure.RIGID_BODY_DRIFT_TOL", "constant", tier=1, value=1e-06,
        evidence=("numerical floor: roundoff drift measured at <= 1e-14 A, tolerance 1e-6 A "
                  "(docstring); refusing at it protects against a hand-edited body atom")),
    Row("rietx.schemas.structure.RIGID_BODY_INVARIANCE_TOL", "constant", tier=1,
        evidence=("arithmetic on typed precision, as CIF_PRINTED_ROUNDING is: a coordinate "
                  "typed to 3 decimals in A is off by at most 0.5e-3 A per axis, so a point by "
                  "at most sqrt(3) x 0.5e-3 A (a rotation keeps that length), and a point and "
                  "its partner may be off in opposite directions, so under any site operation an "
                  "image misses by at most 2 x sqrt(3) x 0.5e-3 = sqrt(3) x 1e-3 = 1.73e-3 A. "
                  "The bound is attained: under the 3-fold (x, y, z) -> (z, x, y), errors "
                  "h(1, 1, -1) and h(1, -1, -1) with h = 0.5e-3 A miss by exactly sqrt(3) x "
                  "1e-3 (a mirror cancels the rounding, 200 000 random points topped out at "
                  "1.3e-3). add_body's default centre=True centres on the centroid's fixed part "
                  "on a site, since the plain centroid adds (I - W) x its rounding error to "
                  "each miss (2.0e-3 on P 3, 2.4e-3 on P 6 at corner errors). Tested: every "
                  "3-decimal template is accepted on 2-, 3-, 4- and 6-fold sites, corners "
                  "included, with centring on and off (tests/test_rigid_body_special.py). Not "
                  "covered: a template converted from 4-decimal fractional coordinates in a "
                  "cell of about 20 A can miss by up to 3.5e-3 A (computed, not measured); a "
                  "genuinely asymmetric fragment misses by a bond-scale distance (WP-1807, "
                  "#1005, the maintainer's ruling 2026-10-26)"),
        value=0.0017320508075688772),
    Row("rietx.schemas.structure.RIGID_BODY_OVERLAP_FACTOR", "constant", tier=3, value=0.7,
        evidence=("RIGID_BODY_IMAGE_OVERLAP at table build: a space-group image of a body atom, "
                  "other than on its own site, nearer than 0.7 x the covalent-radius sum to an "
                  "atom of the same body (WP-1807, #876). The distance is arithmetic and the "
                  "radii are Cordero et al. 2008 (gemmi covalent_r); the 0.7 is a free factor. "
                  "Its window is sourced: the shortest legitimate same-body image distances are "
                  "bonds (International Tables Vol. C § 9.5): C#C across a centre 1.18 A against "
                  "1.02, X-ray O-H 0.82 against 0.68, N-H 0.86 against 0.71, N#N 1.10 against "
                  "0.99; #876's doubled SO4 sat at 0.32 against 1.20. Positive arms: PbSO4 SO4 "
                  "0.03 off the mirror (0.32 A, S 8, O 32) and on it (0 A), perhydropyrene "
                  "(COD 1550439) listed whole (0 A, C 64, H 104); silent on perhydropyrene's "
                  "half molecule (C1-C1' 1.505 A against 1.02), diacetylene (COD 1577467) and "
                  "HKUST-1 on their sites (test_rigid_body_special.py). Exempt: an atom with a "
                  "disorder_group, and a place whose occupancies sum to 1 or less (the atom and every "
                  "distinct image within the limit of it: two half atoms on a mirror or three "
                  "thirds on a 3-fold axis are a disorder model; a sum over 1 is #876's double "
                  "count, still refused at full occupancy). Second reader (WP-1816, #1987): "
                  "report.body_misfit._template_geometry reads an image within this limit of a "
                  "stored atom as the body's other orientation, and its released arm then "
                  "restrains no bond or angle to any image"),
        grounds=("rietx's own factor, chosen below every bond in the sourced list; the judge's "
                 "check held it (the tightest legitimate same-body image distances, N#N 1.10 A "
                 "against 0.99 and C#C 1.18 against 1.02, clear it), and GSAS-II's bond search "
                 "takes 0.85 x its radius sum as the upper edge of a bond, a different use. Four "
                 "materials, geometry rather than data, no failure case found on them. One "
                 "refiner would dissent from the unexempted rule: modelling a molecule "
                 "disordered across an element of any order by 1/|G_s| occupancy alone, "
                 "with no disorder_group (an inversion centre, a mirror, a 3-fold axis); the "
                 "occupancy exemption, summed over the place, admits it. Its edge by "
                 "construction: a straddling atom more than half the threshold off the element "
                 "(0.51 A for C-C) is not caught here, so a diacetylene tilted past about 42 "
                 "deg passes this check and only add_body's template check refuses it "
                 "(test_add_body_refuses_a_diacetylene_tilted_out_of_the_mirror); origin= on "
                 "the element is the named exit."),
        approved="2026-10-26"),
    Row("rietx.schemas.structure.RIGID_BODY_ROTATION_BOUND", "constant", tier=1, value=3.141592653589793,
        evidence=("arithmetic: the increment's Jacobian is singular only at |d omega| = 2 pi; +-pi "
                  "per component keeps |d omega| <= pi*sqrt(3) < 2 pi (docstring, WP-1803 review)")),
    Row("rietx.schemas.structure._ZERO_BOUND", "constant", tier=1, value=1e-12,
        evidence=("numerical floor: 1e-12 is the value under which a stored min meant no bound "
                  "before schema 0.46 (docstring)")),
    Row("rietx.schemas.suggest.SUGGEST_ABSORPTION_MAX", "constant", value=0.95),
    Row("rietx.schemas.suggest.SUGGEST_GROUP_R2", "constant", value=0.95),
    Row("rietx.schemas.suggest.SUGGEST_MIN_GAIN", "constant", value=9.0),
    Row("rietx.sequential.FIRST_RUNG_SAMPLES", "constant", tier=3, value=3,
        evidence=("read only once a caller passes first_rung_factor (off by default since "
                  "WP-2003 C3), so a number with a default inside the opt-in, tiered on its "
                  "own; WP-1127, its comment: at one sample the bound went 2 x 8 = 16 "
                  "evaluations on the thermal-ramp chain and its third pattern legitimately "
                  "wanted 17, a one-evaluation margin darwin cleared and Linux did not; one "
                  "sample is no spread, the running maximum of a short one is set by the "
                  "cheapest pattern; re-measured on the dearest-stage quantity at 1, 2 and 3 "
                  "samples (2003-batch/measure-2026-11-03/m2_*.json): at factor 1.0 the bound "
                  "cut 1 of 20-22 planted and every armed thermal pattern, at 1.5 it cut none "
                  "and every value was bit-identical to the unbounded chain at all three sizes"),
        grounds=("Inside the caller's opt-in bound and on no default path; three is the "
                 "smallest sample past the one-sample failure measured, and the budget it "
                 "arms is reported per pattern by STAGE_MAX_ITER and the rungs tried. "
                 "Settled by Claude 2026-10-26 under the maintainer's delegation, pick (a); "
                 "approved by the maintainer 2026-11-03 on a consent line "
                 "(2003-batch/batch.md, C3)."),
        approved="2026-11-03"),
    Row("rietx.sequential.NOISE_FLOOR_REL", "constant", tier=1, value=1e-09,
        evidence=("numerical floor: a step or a between-chain gap under 1e-9 of the parameter's "
                  "magnitude (never under 1e-9 absolute, sequential.py:2290) is about 4.5e6 "
                  "eps_fp64 and five decades under a refined cell's relative esd (CPD corundum "
                  "a 4.75804(38), 8e-5; 2003-batch/reseed.md), so only a constant trajectory "
                  "falls under it; before it an unrefinable profile.y read as a 29 000x step and "
                  "1e16 sigma of path dependence (its comment). What it guards is tiered on its "
                  "own: SeriesStep.size_esd and DirectionGap.gap_esd, which it sets to 0 under "
                  "the floor (WP-2003)")),
    Row("rietx.solve.cluster._ISOMETRY_RTOL", "constant", tier=1, value=1e-06,
        evidence=("equivalences(): an integer {-1, 0, 1} matrix P is an isometry of "
                  "the cell when |P^T g P - g| <= 1e-6 x max|g|, element by element. "
                  "A true isometry holds the relation exactly, and g from the cell "
                  "parameters carries rounding near 1e-16 relative (cos 90 deg, cos "
                  "120 deg), so the tolerance sits ten orders above it. "
                  "test_the_normaliser_index_is_international_tables holds [N(G):G] "
                  "to International Tables A Part 15 on a general metric of each "
                  "system (P2_1/c 8, P2_12_12_1 16, I2_13 4, P2_1 8, P-1 8, P1 2, "
                  "P6_3/mmc 2), with and without enantiomers, so no true isometry is "
                  "lost and none spurious admitted there. Its edge: a cell metrically"
                  " special within 1e-6 relative to max|g| is treated as special, and the extra element still has to map G onto "
                  "G to count. test_a_metrically_special_cell_is_judged_at_the_isometry_tolerance "
                  "holds that edge on P2_12_12_1: a = b gains isometries beyond the "
                  "general 16, a cell 1e-9 relative from a = b gives the same index, "
                  "and one 5e-3 off gives 16 again")),
    Row("rietx.solve.cost.NAMED_REFLECTIONS", "constant", value=5),
    Row("rietx.solve.cost.NUISANCE_RCOND", "constant", value=1e-12),
    Row("rietx.solve.chemistry.OCCUPANCY_MAX_DENOMINATOR", "constant", tier=3, value=12,
        evidence=("#1016 review round 4 (2026-10-23), the maintainer's suggestion: q <= 12 "
                  "holds 1/2, 1/3, 1/4, 1/6, 1/8 and 1/12. No tool surveyed reads a printed "
                  "occupancy as a fraction: checkCIF FORMU01 alerts past a fixed 0.01 atom per "
                  "formula unit, pymatgen's CifParser.check warns at 0.01 in implied Z, "
                  "cod-tools' EstimateZ.pm compares ratios exactly (the seven Rietveld programs not "
                  "checked); fails where the true q > 12 (1/16 printed 0.06 is read as written); "
                  "tests/test_solve_chemistry.py"
                  "::test_the_inventory_tolerance_scales_with_the_part_occupied_multiplicity"),
        grounds=("Judgement ground: Composition.require is a gate on a model the caller "
                 "supplies (the S2 engine writes occupancy 1.0 on every site it places), and "
                 "it reads 0.33, 0.333 and 0.3333 as 1/3 and 0.5 as 1/2 only, so a "
                 "two-decimal 1/3 site holds 64 on a 192-fold site at any formula unit "
                 "(checkCIF's fixed 0.01 refuses it written as Cu2 at Z = 32) and a half "
                 "site holds 96 and nothing in 87-105. The as-written sum still counts, so a "
                 "formula that says 0.17 is met by 0.17. Mechanical ground: pending; three "
                 "published part-occupied structures from unrelated laboratories and "
                 "materials, each accepted at its published composition and refused when "
                 "mis-stated, before a default path calls require. Approved on the "
                 "judgement ground while only tests call it (ruled 2026-10-24)."),
        approved="2026-10-24"),
    Row("rietx.solve.moves._TAU", "constant", tier=1, value=6.283185307179586,
        evidence="arithmetic: 2π, the phase of exp(2πi h·x)"),
    Row("rietx.solve.tempering.REFRESH_EVERY", "constant", tier=1, value=1000,
        evidence=("temper(): sweeps between full rebuilds of the running orbit sums, "
                  "amplitudes and clash energy; SeedRun.drift records the largest "
                  "|J_running - J_rebuilt| a rebuild found on every run. A numerical "
                  "setting: it controls how accurately J is kept, not what the search"
                  " decides. test_running_sums_stay_on_a_rebuild asserts drift <= "
                  "1e-10 J with no refresh at all over 1 000 sweeps (the cadence), on the acridine-"
                  "shaped case and NAC, compiled and numpy. With no refresh over 1 "
                  "000 and 2 000 sweeps (seed 5, the test's ladder, both paths) the "
                  "drift was 4.0e-14 and 2.9e-14 J on the acridine case and 2.5e-14 "
                  "and 2.7e-14 J on NAC (#1153 audit, 2026-10-25): rounding, not "
                  "growing with sweeps, so the cadence never lets J drift past the "
                  "test's bar")),
    Row("rietx.strategy.magnetic.SOLVE_D_MIN", "constant", value=1.5),
    Row("rietx.strategy.magnetic.SOLVE_RANK_MARGIN_DECADES", "constant", tier=3, value=2.0,
        evidence=("decides no count: the ΔBIC charges the rank at AMPLITUDE_RANK_FLOOR, the "
                  "larger count, and a counted singular value within this many decades above "
                  "the floor adds one caveat saying a higher floor would charge fewer. No "
                  "measured class reaches it: smallest counted 2.4e-2 on the eight solve "
                  "fixtures, 1.8e-5 over a census of MAGNDATA's commensurate classes, 0.26 "
                  "decades outside; tests/test_magnetic_solve.py::"
                  "test_a_counted_singular_value_near_the_floor_is_said"),
        grounds=("A reporting margin of rietx's own, the two decades the ruling on PR #2273 "
                 "names; it decides whether a sentence prints, never a count. Provisional, as "
                 "the joint-rank charge is: checked again if a ranked class's counted singular "
                 "value comes within this band, or when the split-orbit records refused at "
                 "compile today become solve trials. Ruled by Mike on PR #2273."),
        approved="2026-12-15"),
    Row("rietx.strategy.magnetic.SOLVE_K_OFFSET_MARGIN_DEG", "constant", tier=3, value=0.5,
        evidence=("magnetic.py docstring: the Ba2FeSbSe5 pair sits 0.081 deg apart, inside 0.5 deg "
                  "by 6x; one family"),
        grounds=("Rare feature inside solve_magnetic, a pick verb whose whole ranking travels "
                 "with the pick; kept at the measured value, untested beyond its one family (B12, "
                 "ruled 2026-10-19). "
                 "Ruling: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received (2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.strategy.magnetic.SOLVE_K_TIE_DELTA_BIC", "constant", tier=3, value=10.0,
        evidence=("Kass & Raftery (1995) J. Am. Stat. Assoc. 90, 773: 2 ln B > 10 'very strong' "
                  "(recalled; the docstring gives a rationale, not the cite); applied at N/f² "
                  "since WP-2002 B12; no family measures the gap between two k"),
        grounds=("Rare feature inside solve_magnetic, a pick verb whose whole ranking travels "
                 "with the pick; the Kass-Raftery band is cited, the N/f² count it is applied "
                 "to is rietx's own, so the row stays tier 3 (B12, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.strategy.magnetic.SOLVE_K_TRIALS", "constant", tier=3, value=2,
        evidence=("magnetic.py docstring: Ba2FeSbSe5 1.5 K (Phys. Rev. B 103, 054115; not "
                  "vendored), two k index the same 11 peaks and intensity separates them; one "
                  "family"),
        grounds=("Rare feature inside solve_magnetic, a pick verb whose whole ranking travels "
                 "with the pick; kept at the measured value, untested beyond its one family (B12, "
                 "ruled 2026-10-19). "
                 "Ruling: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received (2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.strategy.magnetic.SOLVE_MAX_CONTINUATIONS", "constant", tier=3, value=10,
        evidence=("review of #592: Cr2WO6 150 K (HB-2A) needed 5 continuations for the reference "
                  "and 3 and 7 for the classes under TRF's 400-evaluation stops; 1.4x margin, one "
                  "family"),
        grounds=("Rare feature inside solve_magnetic, a pick verb whose whole ranking travels "
                 "with the pick; kept at the measured value, untested beyond its one family (B12, "
                 "ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.strategy.magnetic.SOLVE_MINIMUM_MODULUS_SIGMA", "constant", tier=3, value=3.0,
        evidence=("#1424 (ruled 2026-11-12: distinct minima counted by moduli, replacing "
                  "SOLVE_MINIMUM_RTOL's Rwp test at 1e-4, never measured, which miscounted the "
                  "two-site swap on 15/24 draws). Per site, |dm| > 3 combined esds at the "
                  "ranking's windows; equal to report.schemas.MOMENT_SUPPORT_SIGMA (itself in "
                  "the unaudited baseline), so an esd multiple and not a value placed on these "
                  "fits. Synthetic k = 0 neutron P n m a: the two-site set (Mn1 4b, Mn2 4a, "
                  "3.5/0.7 muB) records both assignments on 24/24 draws; a four-site set whose "
                  "weak pair (0.6/0.3 muB beside 3.5) swaps under an exact c/2 symmetry has its "
                  "two weak orderings 3.7-14 combined esds apart (best stop of each ordering; the "
                  "closest draw clears 3 by 1.2x, and one draw is split at 2.98 / 3.02), "
                  "0.052-0.089 of the largest |m|, overlapping the 0.058 one two-site group's "
                  "starts spread by (a wrong class answering ~0.13 muB), so the 0.1 x largest "
                  "|m| test this replaces counted them as one on 12/12 draws; the same set at "
                  "0.45/0.45 is one minimum on 12/12; one assignment's stops also fall into a "
                  "third group on 3 of 48 true-class cases in the probe's recorded stops. End to "
                  "end at this rule (56 draws, macOS arm64 and x86-64 Linux): the grouping "
                  "equals an offline replica of the rule on 320/320 calls; two-site both "
                  "assignments 24/24, two-site B(Mn2) = 1.2 truth first 8/8, four-site weak "
                  "0.6/0.3 both orderings 12/12, 0.45/0.45 one entry 12/12; where a third "
                  "entry lands differs by platform, which assignments are recorded does not. "
                  "Gates the reported n_minima, "
                  "MagneticTrial.minima and the stopped-at-N-places caveat, never the pick (the "
                  "lowest chi2 start wins); synthetic P n m a sets only, untested beyond them"),
        grounds=("Rare feature inside solve_magnetic, a pick verb whose whole ranking travels "
                 "with the pick. Two stops count as one minimum when every site's |m| agrees "
                 "within the support test's esd multiple (equal to MOMENT_SUPPORT_SIGMA), a bar "
                 "stated before these fits and not read off them; the count says the starts "
                 "ended apart, not that the data choose between them. Provisional, untested "
                 "beyond synthetic k = 0 neutron P n m a sets of two and four magnetic sites "
                 "(the B12 clause, ruled 2026-10-19; this row ruled by Mike on #1726 (2026-11-25))."),
        approved="2026-11-25"),
    Row("rietx.strategy.magnetic.SOLVE_RELEASE_FRACTION", "constant", tier=3, value=0.05,
        evidence=("WP-1327: Ba6Co6 (GSAS-II Magnetic-III tutorial, not vendored), released from "
                  "the one-site leg: Rwp 0.08752 (the published answer) against 0.08952 flat; one "
                  "family"),
        grounds=("Rare feature inside solve_magnetic, a pick verb whose whole ranking travels "
                 "with the pick; kept at the measured value, untested beyond its one family (B12, "
                 "ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.strategy.magnetic.SOLVE_SEED_MU_B", "constant", tier=3, value=2.0,
        evidence=("WP-1327: four in-plane seed directions on Cr2WO6 4 K (HB-2A) reach one answer; "
                  "the 2 muB modulus itself unmeasured; one family"),
        grounds=("Rare feature inside solve_magnetic, a pick verb whose whole ranking travels "
                 "with the pick; kept at the measured value, untested beyond its one family (B12, "
                 "ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.strategy.magnetic.SOLVE_SEED_TILT", "constant", tier=3, value=0.02,
        evidence=("alias of crystallography.magnetic.moments.SEED_TILT (WP-2006's row takes the "
                  "same tier): WP-1418, 20 simulated MAGNDATA structures; 0.15 lost 2 exact "
                  "recoveries, 0.02 none"),
        grounds=("Rare feature inside solve_magnetic, a pick verb whose whole ranking travels "
                 "with the pick; kept at the measured value, untested beyond its one family (B12, "
                 "ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.strategy.magnetic.SOLVE_TIE_DELTA_BIC", "constant", tier=3, value=6.0,
        evidence=("Kass & Raftery (1995) J. Am. Stat. Assoc. 90, 773: 2 ln B 6-10 'strong' "
                  "(docstring); at N/f² (WP-2002 B12) the winner's lead is 143 on Cr2WO6 4 K "
                  "(HB-2A, f 3.38) and 164 on LaMnO3 50 K (BT-1, f 3.22), 1682 and 1704 at raw "
                  "N, verdicts unchanged; Cr2WO6 150 K nothing to solve either way; a ΔBIC tie "
                  "no longer falls to R_mag; also selects the reduced child's members in "
                  "report.distortion's default retest (compute only, no word; the same bar "
                  "Mike ruled for the block tests' coming 'supported' verdict; retuning it "
                  "moves the retest's members)"),
        grounds=("Rare feature inside solve_magnetic, a pick verb whose whole ranking travels "
                 "with the pick; the Kass-Raftery band is cited, the N/f² count it is applied "
                 "to is rietx's own, so the row stays tier 3 (B12, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.strategy.magnetic.SOLVE_TOP_K", "constant", tier=3, value=3,
        evidence=("WP-1326/1418: no stated source, never measured; changes the answer only if a "
                  "fourth k would win"),
        grounds=("Rare feature inside solve_magnetic, a pick verb whose whole ranking travels "
                 "with the pick; kept at its value, which no family measured (B12, ruled "
                 "2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.strategy.staged.BACKGROUND_ABSORPTION_GUARD", "constant", value=0.25),
    Row("rietx.strategy.staged.BOUND_HIT_COS_MIN", "constant", tier=3, value=0.0001,
        evidence=("WP-1434: |cos| 1.5e-2 to 2.1e-1 over the 32 binding cases against 5.0e-10 at a "
                  "free optimum, 1e-4 sits 145x and 2e5x inside; FAP, Si SRM 640c, make_lab6; "
                  "second pass owed (a third family under TRF)"),
        grounds=("Reports only, through BOUND_HIT, FLOOR_HIT and at_bound; with f kept on the esd "
                 "(B4) the margins stand as measured (B16, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.strategy.staged.BOUND_HIT_ESD_FRAC", "constant", tier=3, value=0.01,
        evidence=("WP-1434: 32 binding cases on FAP and Si SRM 640c, ftol 1e-9 to 1e-3: largest "
                  "binding gap 7.7e-4 esd, early stop 2.36 esd (make_lab6 synthetic), margins 13x "
                  "and 236x with f in the esd; read off LM's exact active set only beyond it; "
                  "second pass owed (a third family under TRF)"),
        grounds=("Reports only, through BOUND_HIT, FLOOR_HIT and at_bound; with f kept on the esd "
                 "(B4) the margins stand as measured (B16, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.strategy.staged.BOUND_HIT_RTOL", "constant", tier=1, value=1e-10,
        evidence=("numerical floor: scipy TRF's own active-set rtol and make_strictly_feasible "
                  "rstep, both 1e-10 (_lsq/common.py:401, 440, checked)")),
    Row("rietx.strategy.staged.FLAT_DIRECTION_RHO", "constant", tier=1, value=0.9995,
        evidence=("arithmetic: 1 − 5e-4 is the half-width of ρ's three-decimal rendering, so the "
                  "finding claims only '1.000 as printed' (WP-1311)")),
    Row("rietx.strategy.staged.HUMP_MIN_WIDTH_MULT", "constant", value=4.0),
    Row("rietx.strategy.staged.LINDEMANN_RHO", "constant", tier=2, value=0.105,
        evidence=("Gilvarry (1956) Phys. Rev. 102, 308, eq 8: the loosest of the paper's four "
                  "ratios (docstring)")),
    Row("rietx.strategy.staged.RESOLUTION_CONE_TOL", "constant", tier=1, value=1e-09,
        evidence="numerical floor: same association-order argument as STEPHENS_CONE_TOL"),
    Row("rietx.strategy.staged.ROUGHNESS_ABSORPTION_GUARD", "constant", value=0.9),
    Row("rietx.strategy.staged.ROUGHNESS_SEED", "constant", tier=3, value=0.3,
        evidence=("_ROUGHNESS_STAGE's seed, recorded per model on StageResult.seeded. Suortti's "
                  "b: start-invariant from 0.3 and 0 on five lab patterns from three families "
                  "(NIST LaB6, GSAS-II FAP, CPD corundum, fluorite, zincite), every Biso, scale "
                  "and b within 2.7e-3 of the smaller esd (tests/test_seed_invariance.py). "
                  "Pitschke's c: not start-invariant, from 0 CPD zincite lands in the turned-over "
                  "regime (scale x2.1, ROUGHNESS_OUTSIDE_REGIME) and corundum's Biso moves 0.26 "
                  "esd; no program supplies a Pitschke start (FullProf's examples start at "
                  "1.2-1.5; docs/practice.md); suggest.SUGGEST_SEED_ROUGHNESS and "
                  "viz.compare's two roughness variants take it by reference since the B14 lift"),
        grounds=("Suortti's start is answer-invariant and Pitschke's is kept at 0.3 because "
                 "from 0.3 the fit reaches the switched-off branch inside the model's valid "
                 "range, while from 0 the lower chi2 is one the model flags as invalid (the "
                 "sixth round's Q3, ruled (c) 2026-10-21: one number in the code, the two models "
                 "recorded apart)."),
        approved="2026-10-21"),
    Row("rietx.strategy.staged.STEPHENS_CONE_TOL", "constant", tier=1, value=1e-09,
        evidence=("numerical floor: absorbs last-bit disagreement between the solver's and the "
                  "guard's association orders; ~6 decades above fp64 noise")),
    Row("rietx.strategy.staged.STRAIN_SEED_PPM", "constant", tier=3, value=1000.0,
        evidence=("lab_sample_refine's strain_seed, 1000 ppm on the isotropic ray: GSAS-II "
                  "5.8.4's isotropic microstrain default, its generalised start 0.01 each "
                  "(GSASIIddataGUI.py:180-190, :1432; checked); WP-1467, one pattern: chi2 1.160 "
                  "from 1000 ppm against 1.482 from the previous stage's strain. Second family, "
                  "2026-10-20 (tests/test_acceptance_stephens.py's plan): CPD brucite chi2 7.7662 "
                  "from 1000 ppm against 8.3241 from the isotropic value; CPD corundum both starts "
                  "equal to 2e-10; suggest.SUGGEST_SEED_STEPHENS and viz.compare's Stephens "
                  "variant take it by reference since the B14 lift. WP-1467 (2026-11-02, the "
                  "lor_strain floor removed), 1000 ppm against the carried lor_strain on the "
                  "ray (29 ppm on brucite): LM chi2 7.8943 against 7.8939, TRF 7.9267 against "
                  "7.7965; operando pattern 41 LM 1.170 against 1.112 with the two phase "
                  "fractions swapped, TRF 1.156 against 1.476. Fold has no start where the phase "
                  "carries no lor_strain (patterns 0 and 16, and any phase given its block at "
                  "the outset, since the block replaces lor_strain), and where it has one LM "
                  "favoured it twice and TRF once each way, so the fixed seed stands"),
        grounds=("Some start is forced, since the width's square root has unbounded slope at "
                 "zero; kept at 1000 ppm until a second dataset compares the starts (B3, ruled "
                 "2026-10-19); the second compared them on 2026-10-20 and favoured 1000 ppm."),
        approved="2026-10-19"),
    Row("rietx.strategy.suggest.SUGGEST_SEED_ROUGHNESS", "constant", value=0.3),
    Row("rietx.strategy.suggest.SUGGEST_SEED_STEPHENS", "constant", tier=3, value=1000.0,
        evidence=("= strategy.staged.STRAIN_SEED_PPM by reference (B14 lift), 1000 ppm on the "
                  "isotropic ray: GSAS-II "
                  "5.8.4's isotropic microstrain default, its generalised start 0.01 each "
                  "(GSASIIddataGUI.py:180-190, :1432; checked); WP-1467, one pattern: chi2 1.160 "
                  "from 1000 ppm against 1.482 from the previous stage's strain. Second family, "
                  "2026-10-20 (tests/test_acceptance_stephens.py's plan): CPD brucite, whose "
                  "isotropic strain folds to 0.35 ppm, chi2 7.7662 from 1000 ppm (800 ppm the "
                  "same to 0.01 esd) against 8.3241 from the isotropic value, the block left at "
                  "the singularity; CPD corundum (903 ppm) both starts equal to 2e-10. So 1000 "
                  "ppm reached the lower or equal minimum in all three comparisons; brucite "
                  "tests only a near-zero start, and these are the plan's solve seed: the "
                  "suggestion probe's own start is unmeasured, as SUGGEST_SEED_ROUGHNESS's is"),
        grounds=("Some start is forced, since the width's square root has unbounded slope at "
                 "zero; kept at 1000 ppm until a second dataset compares the starts (B3, ruled "
                 "2026-10-19); the second compared them on 2026-10-20 and favoured 1000 ppm."),
        approved="2026-10-19"),
    # default: 117
    Row("rietx.schemas.instrument.ProfileTCHZ:shape", "default", tier=2, ambiguity=2, value="tchz_pv",
        evidence=("GSAS-II 5.8.4's constant-wavelength peak is the Thompson, Cox & Hastings (1987) "
                  "pseudo-Voigt with the FCJ asymmetry (GSASIIpwd.getFWHM :916, getFCJVoigt3 "
                  ":1316; checked); 'voigt' is the opt-in true Voigt")),
    Row("rietx.schemas.instrument.ProfileTCHZ:box_a", "default", tier="caller", ambiguity=1, value=None,
        evidence=("the monochromator box is off until the caller declares a coefficient by name "
                  "(WP-2324); declared, its value 0.0 is the off state and its bounds [-180, 180] deg are "
                  "TCHZ_CEILING_DEG either side, the widths' own ceiling; (a, b) and (-a, -b) give one "
                  "width |a + b tan(theta)|, and no floor on either sign, since a floor at 0 cuts the "
                  "path a fit takes between the two (BOX_BOUNDS' comment)")),
    Row("rietx.schemas.instrument.ProfileTCHZ:box_b", "default", tier="caller", ambiguity=1, value=None,
        evidence=("off until declared by name, like box_a (WP-2324); declared, 0.0 is the off state "
                  "and [-180, 180] deg is TCHZ_CEILING_DEG either side, since a box narrowing towards "
                  "a focusing angle has b < 0")),
    Row("rietx.schemas.instrument.ProfileTCHZ:u", "default", tier=3, ambiguity=1, value={"value": 0.0, "vary": False, "min": -32400.0, "max": 32400.0, "unit": "deg^2", "stderr": None},
        evidence=("TCHZ_DEFAULTS' seed 0 and TCHZ_BOUNDS' box, dicts the constant walk cannot see; the "
                  "seed is start-invariant for a freed width (tests/test_seed_invariance.py, LaB6, CPD "
                  "and 11-BM NAC within 1.3e-4 esd) and is the held value of an uncalibrated one; the "
                  "ceiling is TCHZ_CEILING_DEG squared; no per-coefficient floor: a finite bound at "
                  "-180^2 deg^2 (TCHZ_CEILING_DEG squared, the ceiling's mirror image) no width "
                  "reaches, kept finite for TRF's step scaling; the physical condition is held as "
                  "Gamma_G^2 >= eps by LM (optimize.least_squares.gaussian_width_inequalities), guarded "
                  "under TRF by RESOLUTION_NOT_POSITIVE; GSAS-II 5.8.4 and FullProf bound none of U, V, "
                  "W, X, Y (docs/wp/2002-batch/rulings.md, fourth round); the walk along its specimen "
                  "twin, which the floor bounded, is held instead (StageResult.width_twins_held)"),
        grounds=("The floor went on the maintainer's ruling of 2026-10-23 ('remove the per-coefficient "
                 "floors'; B9, no chosen limit on a quantity that stays physical); the far bound and "
                 "the ceiling are TCHZ_CEILING_DEG's (the sixth round's Q7, ruled 2026-10-21). "
                 "Rulings: WP-2002, docs/wp/2002-the-single-fit-actions.md § Handover log, "
                 "2026-10-23 (8th session); docs/wp/2002-batch/rulings.md "
                 "§ Sixth round's answers (2026-10-21)."),
        approved="2026-10-23"),
    Row("rietx.schemas.instrument.ProfileTCHZ:v", "default", tier=3, ambiguity=1, value={"value": 0.0, "vary": False, "min": -32400.0, "max": 32400.0, "unit": "deg^2", "stderr": None},
        evidence=("TCHZ_DEFAULTS' seed 0 and TCHZ_BOUNDS' box, as ProfileTCHZ:u; the public D1B Co3O4 "
                  "model's V = -0.501, under the old X-ray floor of -0.5, now builds on every preset, "
                  "which retired TCHZ_BOUNDS_COARSE; no per-coefficient floor: a finite bound at -180^2 "
                  "deg^2 (TCHZ_CEILING_DEG squared, the ceiling's mirror image) no width reaches, kept "
                  "finite for TRF's step scaling; the physical condition is held as Gamma_G^2 >= eps by "
                  "LM (optimize.least_squares.gaussian_width_inequalities), guarded under TRF by "
                  "RESOLUTION_NOT_POSITIVE; GSAS-II 5.8.4 and FullProf bound none of U, V, W, X, Y "
                  "(docs/wp/2002-batch/rulings.md, fourth round)"),
        grounds=("The floor went on the maintainer's ruling of 2026-10-23 ('remove the per-coefficient "
                 "floors'; B9, no chosen limit on a quantity that stays physical); the far bound and "
                 "the ceiling are TCHZ_CEILING_DEG's (the sixth round's Q7, ruled 2026-10-21). "
                 "Rulings: WP-2002, docs/wp/2002-the-single-fit-actions.md § Handover log, "
                 "2026-10-23 (8th session); docs/wp/2002-batch/rulings.md "
                 "§ Sixth round's answers (2026-10-21)."),
        approved="2026-10-23"),
    Row("rietx.schemas.instrument.ProfileTCHZ:w", "default", tier=3, ambiguity=1, value={"value": 0.001, "vary": False, "min": 1e-08, "max": 32400.0, "unit": "deg^2", "stderr": None},
        evidence=("TCHZ_DEFAULTS' seed 1e-3 deg^2, start-invariant for a freed width from 1e-6 "
                  "to 1.0 on LaB6 (tests/test_seed_invariance.py), a start too wide losing NAC's "
                  "phase at w = x = 1e-2; the floor is caglioti._MIN_GAMMA_G2 and the ceiling "
                  "TCHZ_CEILING_DEG squared, each tiered on its own row"),
        grounds=("Its floor and ceiling are tier 3 on their own rows (_MIN_GAMMA_G2 under B10; "
                 "TCHZ_CEILING_DEG, the sixth round's Q7, ruled 2026-10-21); the seed is "
                 "start-invariant on the side the default sits on. "
                 "Rulings: WP-2002, docs/wp/2002-batch/rulings.md "
                 "§ Rulings received (2026-10-19), § Sixth round's answers (2026-10-21)."),
        approved="2026-10-21"),
    Row("rietx.schemas.instrument.ProfileTCHZ:x", "default", tier=3, ambiguity=1, value={"value": 0.001, "vary": False, "min": 0.0, "max": 180.0, "unit": "deg", "stderr": None},
        evidence=("TCHZ_DEFAULTS' seed 1e-3 deg: start-invariant on LaB6 except starts at x = "
                  "0.02-0.03, which land 0.38 esd away in u on a mirrored S/L-H/L minimum (WP-2012); "
                  "FAP's GSAS protocol holds x at it, and x = 0 instead moves lor_size 0.69 esd at "
                  "equal chi2 (tests/test_seed_invariance.py); the floor 0 is physical, kept when U, V "
                  "and Y lost theirs: at theta -> 0 the tan term vanishes and the instrument's "
                  "Lorentzian FWHM is X itself; the ceiling TCHZ_CEILING_DEG; GSAS-II 5.8.4 and "
                  "FullProf bound none of U, V, W, X, Y (docs/wp/2002-batch/rulings.md, fourth round)"),
        grounds=("Its ceiling is TCHZ_CEILING_DEG's (the sixth round's Q7, ruled 2026-10-21); its "
                 "floor is a width's own, which the ruling of 2026-10-23 kept. "
                 "Rulings: WP-2002, docs/wp/2002-the-single-fit-actions.md § Handover log, "
                 "2026-10-23 (8th session); docs/wp/2002-batch/rulings.md "
                 "§ Sixth round's answers (2026-10-21)."),
        approved="2026-10-23"),
    Row("rietx.schemas.instrument.ProfileTCHZ:y", "default", tier=3, ambiguity=1, value={"value": 0.0, "vary": False, "min": -180.0, "max": 180.0, "unit": "deg", "stderr": None},
        evidence=("TCHZ_DEFAULTS' seed 0, start-invariant for a freed width "
                  "(tests/test_seed_invariance.py); the ceiling TCHZ_CEILING_DEG; a negative Y is "
                  "physical as a coefficient: a constant positive Lorentzian width projected onto "
                  "{1/cos, tan} over 18-120 deg 2theta is X = 1.20, Y = -0.73 (WP-2002 9th session), "
                  "so Y >= 0 would refuse a real instrument; cost measured on tests/test_v02_core.py's "
                  "synthetic calibration, whose truth Y = 0 sat on the old floor: Y -0.0059, X 58 % "
                  "high, sample lor_size 55 % low against 27-39 %, HIGH_CORRELATION raised; no "
                  "per-coefficient floor: a finite bound at -180 deg (TCHZ_CEILING_DEG, the ceiling's mirror image) no "
                  "width reaches, kept finite for TRF's step scaling; the physical condition is held as "
                  "Gamma_L >= 0 by LM (optimize.least_squares.lorentzian_width_inequalities), guarded "
                  "under TRF by RESOLUTION_NOT_POSITIVE; GSAS-II 5.8.4 and FullProf bound none of U, V, "
                  "W, X, Y (docs/wp/2002-batch/rulings.md, fourth round); the walk along its specimen "
                  "twin, which the floor bounded, is held instead (StageResult.width_twins_held)"),
        grounds=("The floor went on the maintainer's ruling of 2026-10-23 ('remove the per-coefficient "
                 "floors'; B9, no chosen limit on a quantity that stays physical); the far bound and "
                 "the ceiling are TCHZ_CEILING_DEG's (the sixth round's Q7, ruled 2026-10-21). "
                 "Rulings: WP-2002, docs/wp/2002-the-single-fit-actions.md § Handover log, "
                 "2026-10-23 (8th session); docs/wp/2002-batch/rulings.md "
                 "§ Sixth round's answers (2026-10-21)."),
        approved="2026-10-23"),
    Row("rietx.schemas.plan.SHIFT_OVER_ESD_TOL", "constant", tier=2, value=0.1,
        evidence=("McCusker et al. 1999 J. Appl. Cryst. 32, 36-50, 7: a refinement has converged when "
                  "the largest shift/esd of the final cycle is 0.1 or less, the band "
                  "optimize.statistics.MAX_SHIFT_CONVERGED quotes (held equal by test); checkCIF "
                  "raises alert B above 0.10; FullProf stops on shifts under Eps x esd (0.2 or "
                  "lower) on undamped cycles (docs/practice.md, When a fit stops); read on the "
                  "undamped Gauss-Newton step, since on the damped one 0.2 and GSAS-II's 1e-3 "
                  "ended cpd-1f 18 esd off (docs/wp/2317-probe/convnoise/RESULTS.md); against "
                  "the 1e-9 stop on development data as shipped, macOS arm64 "
                  "(docs/wp/2317-probe/r6/RESULTS.md): CuCr2O4 ramp 848 against 1 326 "
                  "evaluations, worst 0.68 esd (1 wt% CuO cell, last pattern), main phase under "
                  "0.006; cpd-1 chain 453 against 504, worst 0.13 (axial_sl), weight fractions "
                  "under 0.03; neither chain's departure grows from pattern to pattern; "
                  "eleven single fits re-measured 2026-12-10 save 3-28 % of a fit's "
                  "iterations, ten within 0.04 esd of the 1e-9 answer; the eleventh, a "
                  "large-cell Pawley fit, saves 68 % and stops up to 1.08 esd short on its "
                  "cell lengths and zero shift on an exact undamped step, kept at 0.1 "
                  "(settled by Claude under Rule 5 Arithmetic accuracy, WP-2317 handover "
                  "2026-12-10: GSAS-II in its own program reports convergence 5.7-16.8 of "
                  "its own esds short on the same fit, where its 200-cycle run did not "
                  "converge and its Pawley holds no intensity positivity; a 0.03 tolerance reaches 0.06 esd "
                  "at 1.8x the iterations); esd read at "
                  "chi2_red capped at 1, since tutorial 05's warm 2 % jump stopped at chi2_red 632 "
                  "(Rwp 0.966) on the scaled esd")),
    Row("rietx.schemas.plan.PlanSpec:stages", "default", tier=1, ambiguity=1, value=(),
        evidence="arithmetic: the empty container; resolve_plan supplies every plan a fit runs"),
    Row("rietx.schemas.plan.PlanSpec:correlation_guard", "default", value=0.98),
    Row("rietx.schemas.plan.PlanSpec:intermediate_ftol", "default", tier=3, ambiguity=1, value=1e-06,
        evidence=("behind the closing stage, with the last declared stage converged (WP-2045), "
                  "1e-6 against every stage at 1e-9 within 0.1 plain esd on FAP, cpd-1a and "
                  "11-BM NAC (0.000, 0.000, 0.000) and on cpd-1a with an absent zircon declared "
                  "(0.009, from 0.185 before WP-2002's width twin hold and 0.035 before "
                  "WP-2045); SRM 660c read 8.82 esd on axial_sl while S/L and H/L were "
                  "both free, its mirrored minima (WP-2012), and reads 0.000 since WP-2012 "
                  "held H/L on that protocol (6e-6 on w; WP-2084, 2026-12-05); "
                  "net of the converged last declared stage and the closing stage, 52/49, "
                  "51/46 and 277/175 evaluations on FAP, 11-BM NAC and cpd-1a (1.06-1.58x), "
                  "94/69 on SRM 660c (1.36x; WP-2084, 2026-12-05) and 1221/311 on cpd-1a with the absent zircon "
                  "(3.93x, two stages at 1e-9 ending at their 400-evaluation budget); wall "
                  "clock ranges overlap on FAP and NAC, fits under 2 s (WP-2045 probe7, "
                  "2026-11-02, macOS arm64); WP-2002 B7's 1.00-2.15x (2026-10-21) "
                  "predates the closing stage"),
        grounds=("Cost only (ruled 2026-11-01): on today's schedule, the last declared stage "
                 "converged and the closing stage kept, 1.06-1.58x fewer evaluations than "
                 "every stage at 1e-9 on FAP, 11-BM NAC and cpd-1a, for answers within "
                 "0.0004 plain esd of that arm (bar 0.1; WP-2045 probe7, 2026-11-02). "
                 "In median wall clock that is 1.02-1.14x, under 0.3 s a fit. "
                 "The failing case the 2026-10-21 approval was weighed against, an absent "
                 "zircon run to the iteration limit at the tight tolerance, passes at 0.009 "
                 "esd since WP-2045, at 3.9x fewer evaluations and 2.2x less wall clock. "
                 "LaB6's 8.82 esd is the "
                 "S/L and H/L mirror (WP-2012), "
                 "not an accuracy loss from the tolerance."),
        approved="2026-11-01"),
    Row("rietx.schemas.plan.PlanSpec:intermediate_lorentz_window_tol", "default", tier=3,
        ambiguity=1, value=0.01,
        evidence=("the TOF track's staged-tolerance measurement (2026-09-29), 63 fits on the "
                  "committed synthetic Si bank, three noise seeds x gamma1 = 0, 2 and 10 us/A, the"
                  " five-stage TOF plan: under this rule (arm L2) every final parameter within "
                  "0.0058 esd of the all-1e-4 plan (bar 0.1; 0.0087 the worst of the six arms "
                  "tried), stage count identical, all converged; the whole fit 1.2-3.6x cheaper in"
                  " wall clock (CPU 0.33-0.72x on three counted fits), the coarse stages 10-50x; "
                  "the Gaussian branch compiles bit-identical windows, having no Lorentzian tail "
                  "to size; renormalising bought no parameter agreement and raised a Lorentzian "
                  "peak 1.56 % of its height against 0.18 %; on SNS NOMAD Si (SRM 640c) bank 1, "
                  "which has a flat direction, a staged plan with 1e-2 on the whole window lands "
                  "on the same minimum from the state a coarse window prefers; this branch's "
                  "gamma1 = 5 fixture: max |d|/esd 3.0e-4 against a bar of 0.1 "
                  "(tests/test_tof_staged_window.py::test_the_answer_is_the_answer_tolerances). "
                  "Measured before the closing stage existed, which adds one 1e-4 solve to both "
                  "arms; not measured on a real gamma != 0 bank (none obtainable), a multi-bank "
                  "fit or a chained series: one synthetic family, untested beyond it"),
        grounds=("Cost only, as INTERMEDIATE_FTOL: the reported numbers are never a coarse "
                 "stage's, since the last declared stage and the closing stage run at "
                 "TOF_WINDOW_AREA_TOL; every final parameter stayed within 0.006 esd of the "
                 "all-1e-4 plan for a 1.2-3.6x cheaper fit; only the Lorentzian component is "
                 "loosened, so a Gaussian-branch bank (every real bank the track holds) is "
                 "bit-identical; None is the bit-identical way back.  Measured on one synthetic "
                 "family only. "
                 "Ruling: #1548, the maintainer's tier-3 approvals of 2026-11-17 "
                 "(issuecomment-6963317985)."),
        approved="2026-11-17"),
    Row("rietx.schemas.plan.PlanSpec:closing_window_tol", "default", tier=2, ambiguity=1, value=None,
        evidence=("None, no closing stage, since WP-2222 (2026-11-19): TOPAS cuts each peak at "
                  "0.001 of its own height, 2 % of a Lorentzian, as the declared "
                  "stages' WINDOW_AREA_TOL does, and has no closing run (docs/practice.md); "
                  "measured 2026-11-19 (macOS arm64, [dev], three interleaved rounds) the "
                  "closing stage cost 1.2-1.3x on 11-BM NAC, 1.7x on CPD cpd-1a and cpd-2 "
                  "and 1.9x on the bench's simulated trigger case, and moved those answers "
                  "0.16, 0.92, 2.0 and 1.24 plain esd; a closing stage at 2e-2 equalled none "
                  "in Rwp on cpd-1a and trigger, so its effect is the tail, not the recompile. "
                  "The opt-in, CLOSING_WINDOW_TOL: BGMN ends every refinement ladder with a closing run, all free and restarted "
                  "from the answer, by default (manual A.4; Doebelin & Kleeberg 2015 J. Appl. "
                  "Cryst. 48, 1573, 2); RIETAN-FP's NAUTO = 2 ends with everything refining "
                  "together, its windows moving each evaluation; MAUD's wizard has no final "
                  "cycle, but its windows also move every evaluation, so the window error the "
                  "stage removes never arises there (docs/practice.md); the value "
                  "is CLOSING_WINDOW_TOL's row; SRM 660c's cell 4.1568823 A without it and "
                  "4.1568821 with it, +24.6 ppm from the reference both ways; it fails twice: on "
                  "SRM 660c one closing solve sits 0.908 esd from the fixed point in u (the "
                  "Gaussian clamp, WP-1955), and under TRF it collapses CPD brucite's S_HKL "
                  "(t = -268); recorded in RefinementResult.stages as the stage named "
                  "'closing'; solve_magnetic runs it on its winner too, when the package "
                  "chose the plan and the verdict is solved, after ranking every trial "
                  "without it (2026-10-22); since WP-2208 it is free but for the paths the "
                  "declared stages leave fixed (a turn_off whose glob matched last, "
                  "staged.fixed_at_end), which it keeps fixed and records in its "
                  "StageResult.fixed"),
        grounds=("The maintainer's ruling of 2026-11-19 (WP-2222), after users complained of "
                 "fit time: codes such as TOPAS are fast, with accuracy their users consider "
                 "very sufficient; turn the closing stage off by default. It reverses the "
                 "sixth round's Q2 default (option 3, 2026-10-21), which stays the opt-in "
                 "at CLOSING_WINDOW_TOL for an answer to publish."),
        approved="2026-11-19"),
    Row("rietx.schemas.plan.PlanSpec:shift_over_esd_tol", "default", tier=2, ambiguity=1,
        value=0.1,
        evidence=("McCusker et al. 1999 J. Appl. Cryst. 32, 36-50, 7: a refinement has converged when "
                  "the largest shift/esd of the final cycle is 0.1 or less, the band "
                  "optimize.statistics.MAX_SHIFT_CONVERGED quotes (held equal by test); checkCIF "
                  "raises alert B above 0.10; FullProf stops on shifts under Eps x esd (0.2 or "
                  "lower) on undamped cycles (docs/practice.md, When a fit stops); read on the "
                  "undamped Gauss-Newton step, since on the damped one 0.2 and GSAS-II's 1e-3 "
                  "ended cpd-1f 18 esd off (docs/wp/2317-probe/convnoise/RESULTS.md); against "
                  "the 1e-9 stop on development data as shipped, macOS arm64 "
                  "(docs/wp/2317-probe/r6/RESULTS.md): CuCr2O4 ramp 848 against 1 326 "
                  "evaluations, worst 0.68 esd (1 wt% CuO cell, last pattern), main phase under "
                  "0.006; cpd-1 chain 453 against 504, worst 0.13 (axial_sl), weight fractions "
                  "under 0.03; neither chain's departure grows from pattern to pattern; "
                  "eleven single fits re-measured 2026-12-10 save 3-28 % of a fit's "
                  "iterations, ten within 0.04 esd of the 1e-9 answer; the eleventh, a "
                  "large-cell Pawley fit, saves 68 % and stops up to 1.08 esd short on its "
                  "cell lengths and zero shift on an exact undamped step, kept at 0.1 "
                  "(settled by Claude under Rule 5 Arithmetic accuracy, WP-2317 handover "
                  "2026-12-10: GSAS-II in its own program reports convergence 5.7-16.8 of "
                  "its own esds short on the same fit, where its 200-cycle run did not "
                  "converge and its Pawley holds no intensity positivity; a 0.03 tolerance reaches 0.06 esd "
                  "at 1.8x the iterations); esd read at "
                  "chi2_red capped at 1, since tutorial 05's warm 2 % jump stopped at chi2_red 632 "
                  "(Rwp 0.966) on the scaled esd"),
        grounds=("Rule 5 Arithmetic accuracy: the accuracy other programs' users publish, read in "
                 "each quantity's esd; R6 ruled 2026-11-27 ('Start with your recommendation. "
                 "Consider best practice.'), the level re-settled by Claude the same day under "
                 "R0 clarified; None in WP-2222's three compounding places (lab_calibrate, a "
                 "carried Pawley series, the guides that publish numbers).  An ordinary "
                 "warm-started series keeps 0.1, settled by Claude 2026-11-28 under Rule 5: "
                 "its departure does not grow along the chain, so it is not a compounding "
                 "case, and GSAS-II's own sequential stop leaves the same ramp's CuO cell "
                 "10.5 esd off (docs/wp/2317-probe/foreign_stops/RESULTS.md)."),
        approved="2026-11-27"),
    Row("rietx.schemas.plan.PlanSpec:lebail_passes", "default", tier="caller", ambiguity=1, value=1,
        evidence="opt-in: lebail_passes > 1, default 1 (one run, bit-identical to pre-WP-1323)"),
    Row("rietx.schemas.plan.PlanSpec:phase_support_sigma", "default", tier=3, ambiguity=1, value=3.0,
        evidence=("WP-1523: 3 sigma, = indexing ABSENT_SIGMA by test; 20 blank fits read 1 phase "
                  "seen, 9 at the old 1 sigma; fails on a real phase at ~1/16 000 of a strong "
                  "one's scale, seen in 1 fit of 8; own fixtures only; second pass owed (a weighed "
                  "phase at 0.1-1 wt %, a minor phase started one FWHM off its cell)"),
        grounds=("On by default: the hold touches only parameters the data cannot determine, "
                 "and an unseen phase's free cell walked 14.9 A from the truth while Rwp did "
                 "not move; no other code holds by default (TOPAS's Remove_Phase is opt-in), "
                 "so the 3 sigma is rietx's own, a caller sets another or None for off (B1, "
                 "ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.schemas.plan.StageSpec:turn_on", "default", tier=1, ambiguity=1, value=(),
        evidence="arithmetic: the empty container"),
    Row("rietx.schemas.plan.StageSpec:turn_off", "default", tier=1, ambiguity=1, value=(),
        evidence="arithmetic: the empty container; a stage fixes nothing unless it says so (WP-2208)"),
    Row("rietx.schemas.plan.StageSpec:max_iter", "default", tier="invariant", ambiguity=1, value=100,
        evidence=("answer-invariant: caps evaluations at max_iter x NFEV_PER_ITERATION, "
                  "never iterations; the worst stage under the shipped schedule ran 48 "
                  "iterations (2.1x, reported, not asserted) and 49 evaluations (8.2x); tests/test_budget_and_tolerance_invariance.py "
                  "asserts a bit-identical answer at max_iter 25 under LM and TRF, on the shipped "
                  "schedule; B7's ruling triggers a re-measure (WP-2002, 2026-10-21)"),
        grounds=("B11 (ruled 2026-10-19): a budget is treated as not affecting the answer "
                 "once a test confirms its margin under both LM and TRF."),
        approved="2026-10-19"),
    Row("rietx.schemas.plan.StageSpec:ftol", "default", tier=3, ambiguity=1, value=None,
        evidence=("behind the closing stage, with the last declared stage converged (WP-2045), "
                  "1e-6 against every stage at 1e-9 within 0.1 plain esd on FAP, cpd-1a and "
                  "11-BM NAC (0.000, 0.000, 0.000) and on cpd-1a with an absent zircon declared "
                  "(0.009, from 0.185 before WP-2002's width twin hold and 0.035 before "
                  "WP-2045); SRM 660c read 8.82 esd on axial_sl while S/L and H/L were "
                  "both free, its mirrored minima (WP-2012), and reads 0.000 since WP-2012 "
                  "held H/L on that protocol (6e-6 on w; WP-2084, 2026-12-05); "
                  "net of the converged last declared stage and the closing stage, 52/49, "
                  "51/46 and 277/175 evaluations on FAP, 11-BM NAC and cpd-1a (1.06-1.58x), "
                  "94/69 on SRM 660c (1.36x; WP-2084, 2026-12-05) and 1221/311 on cpd-1a with the absent zircon "
                  "(3.93x, two stages at 1e-9 ending at their 400-evaluation budget); wall "
                  "clock ranges overlap on FAP and NAC, fits under 2 s (WP-2045 probe7, "
                  "2026-11-02, macOS arm64); WP-2002 B7's 1.00-2.15x (2026-10-21) "
                  "predates the closing stage"),
        grounds=("Cost only (ruled 2026-11-01): on today's schedule, the last declared stage "
                 "converged and the closing stage kept, 1.06-1.58x fewer evaluations than "
                 "every stage at 1e-9 on FAP, 11-BM NAC and cpd-1a, for answers within "
                 "0.0004 plain esd of that arm (bar 0.1; WP-2045 probe7, 2026-11-02). "
                 "In median wall clock that is 1.02-1.14x, under 0.3 s a fit. "
                 "The failing case the 2026-10-21 approval was weighed against, an absent "
                 "zircon run to the iteration limit at the tight tolerance, passes at 0.009 "
                 "esd since WP-2045, at 3.9x fewer evaluations and 2.2x less wall clock. "
                 "LaB6's 8.82 esd is the "
                 "S/L and H/L mirror (WP-2012), "
                 "not an accuracy loss from the tolerance."),
        approved="2026-11-01"),
    Row("rietx.schemas.plan.StageSpec:lebail_cycles", "default", tier="invariant", ambiguity=1,
        value=25000,
        evidence=("answer-invariant: a cap the stop reaches first; since WP-2316 a Newton "
                  "iteration counts as a cycle, and the dearest partition of a profile_only fit "
                  "at lebail_tol 1e-7 with the closing stage declared ran 82 on BT-1 LaMnO3, 37 "
                  "on #740's pattern at 2 % scale and 22 on FAP, 189 on bigcell-lebail at "
                  "2theta <= 120 deg (macOS arm64, 2026-11-29); before it, under Richardson-Lucy "
                  "cycles, 25 000 on LaMnO3 (WP-2317 R7); "
                  "tests/test_lebail_cycles.py::test_the_tolerance_meets_its_bar asserts 2x on "
                  "the fit's partitions on six patterns from four kinds of instrument, the "
                  "largest 329 reflections; past that domain a cut says so "
                  "(LEBAIL_CYCLES_AT_CAP); "
                  "GSAS-II's DoLeBail runs a fixed 10 (GSASIIstrMain.py:761, checked)"),
        grounds=("B11 (ruled 2026-10-19): repeat until the intensities stop changing, with a cap, "
                 "and a budget is treated as not affecting the answer once a test confirms its "
                 "margin."),
        approved="2026-10-19"),
    Row("rietx.schemas.plan.StageSpec:lebail_tol", "default", tier=3, ambiguity=1, value=1e-7,
        evidence=("a numerical setting: the share of the Bragg counts a full Newton step of the "
                  "partition may still move (WP-2316; the partition is one convex solve, so "
                  "this says how far it is taken, and Newton converges quadratically); against "
                  "the fixed point itself (the solve carried on to a Newton decrement at "
                  "rounding) max|dy|/sigma at fixed parameters at the fit's answer is 4e-6 on "
                  "#740's pattern, 2e-7 at its 2 % scale, 1e-8 on corundum, 3e-6 on FAP, 3e-6 "
                  "on 11-BM NAC and 6e-8 on BT-1 LaMnO3 (bar 0.1); whole fits at 1e-7 and at "
                  "1e-12 agree to the printed Rwp and 0.000 esd on LaMnO3, #740 at 2 % scale, "
                  "corundum, FAP and bigcell-lebail; under Richardson-Lucy cycles (WP-1542) the "
                  "same number stopped partitions short of the fixed point, by up to 0.91 sigma "
                  "on LaMnO3, and FAP failed bar 1 at 1.23; "
                  "tests/test_lebail_cycles.py, WP-2316, 2026-11-29, macOS arm64"),
        grounds=("B11 (ruled 2026-10-19): repeat until the intensities stop changing, with a cap.  "
                 "The method, a Newton solve of the partition's fixed point, is the maintainer's "
                 "ruling of 2026-11-29 (WP-2316 angle 5), the date below; he approved 1e-7 "
                 "on 2026-11-05 under plain cycles.  The number stays 1e-7, settled by "
                 "Claude under DESIGN-RULES Rule 5 Arithmetic accuracy and checked blind by "
                 "a fresh reviewer and the generality-review judge: at it the answer is "
                 "0.000 esd from a 1e-12 solve, so no tighter setting buys accuracy, and a looser "
                 "one saves at most a Newton iteration.  No surveyed program stops on the "
                 "intensities at a fixed model, because each extracts inside the solve "
                 "(docs/practice.md)."),
        approved="2026-11-29"),
    Row("rietx.schemas.plan.StageSpec:lorentz_window_tol", "default", tier=3, ambiguity=1,
        value=None,
        evidence=("None takes the plan's schedule (intermediate_lorentz_window_tol in every "
                  "declared stage but the last, TOF_WINDOW_AREA_TOL in the last and the "
                  "closing stage), so it inherits INTERMEDIATE_LORENTZ_WINDOW_TOL's row; a "
                  "stage's own value wins and the closing stage never copies a coarse "
                  "override (tests/test_tof_staged_window.py::"
                  "test_a_stage_override_wins_and_none_is_the_way_back, "
                  "::test_the_closing_stage_does_not_copy_a_coarse_override)"),
        grounds=("Cost only, as INTERMEDIATE_FTOL: the reported numbers are never a coarse "
                 "stage's, since the last declared stage and the closing stage run at "
                 "TOF_WINDOW_AREA_TOL; every final parameter stayed within 0.006 esd of the "
                 "all-1e-4 plan for a 1.2-3.6x cheaper fit; only the Lorentzian component is "
                 "loosened, so a Gaussian-branch bank (every real bank the track holds) is "
                 "bit-identical; None is the bit-identical way back.  Measured on one synthetic "
                 "family only. "
                 "Ruling: #1548, the maintainer's tier-3 approvals of 2026-11-17 "
                 "(issuecomment-6963317985)."),
        approved="2026-11-17"),
    Row("rietx.schemas.plan.StageSpec:seed", "default", tier="caller", ambiguity=1, value=0.0,
        evidence=("opt-in: Stage.seed > 0, default 0; the one shipped seed is "
                  "strategy.staged.ROUGHNESS_SEED's 0.3")),
    Row("rietx.schemas.plan.StageSpec:strain_seed", "default", tier="caller", ambiguity=1, value=0.0,
        evidence=("opt-in: Stage.strain_seed > 0, default 0; the one shipped value is "
                  "strategy.staged.STRAIN_SEED_PPM's 1000 ppm")),
    Row("rietx.schemas.plan.StageSpec:restraint_weight_scale", "default", tier=1, ambiguity=1, value=1.0,
        evidence=("arithmetic: c_w = 1 is the identity, every restraint at the σ its caller "
                  "declared (bit-identical to pre-WP-1074)")),
    Row("rietx.schemas.plan.StageSpec:window_slack_deg", "default", tier=3, ambiguity=1, value=None,
        evidence=("None is the slack a stage sizes from the position parameters it frees "
                  "(WINDOW_MOVE_FWHM, WP-2317 R7) where a later stage of its plan frees every "
                  "path it frees again (strategy.staged.refit_later), and WINDOW_MIN_DEG on "
                  "the answer stage, a stage a later turn_off leaves final, a stage run on "
                  "its own, a joint fit and a shift equation (tests/test_window_slack.py); a "
                  "declared value keeps the caller's windows and is never re-solved"),
        grounds=("A numerical setting whose domain test covers less than the domain it claims; "
                 "tier 3 under B10 option 2 (ruled 2026-10-19), sized per stage since R7 "
                 "(ruled 2026-11-27)."),
        approved="2026-11-27"),
    Row("rietx.schemas.instrument.Source:kind", "default", tier=1, ambiguity=1, value="xray_cw",
        evidence="arithmetic: a union tag, no value judgement"),
    Row("rietx.schemas.instrument.Source:polarization", "default", tier=3, ambiguity=3, value={"value": 0.5, "vary": False, "min": 0.0, "max": 1.0, "unit": None, "stderr": None},
        evidence=("physics: K = 0.5 is the unpolarised beam (docstring; GSAS POLA convention); a "
                  "monochromated lab beam or a synchrotron (K ~ 0.99) built without K is fitted at "
                  "0.5, and a wrong K moved Biso by 12 sigma at near-unchanged Rwp (WP-1311); "
                  "recorded as assumed in RefinementResult.instrument_at_defaults (WP-2015)"),
        grounds=("The beam's polarisation is a fact about the caller's instrument, outside the "
                 "pattern; 0.5 stays the held start and the result records it as assumed (B9, "
                 "ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.schemas.instrument.Source:kbeta", "default", tier=1, ambiguity=1, value=None,
        evidence=("arithmetic: None is 'no claim made', never 'no filter'; the contamination screen"
                  " runs unchanged (docstring, WP-1445)")),
    Row("rietx.schemas.instrument.Source:dispersion", "default", tier=2, ambiguity=1, value={"table": "cromer_liberman", "overrides": {}},
        evidence=("GSAS-II 5.8.4 applies Cromer-Liberman f', f'' to every X-ray histogram with no "
                  "switch (GSASIIstrIO.py:251-273, on every refinement path; checked); WP-1001: "
                  "round-robin QPA RMS 2.26 to 0.62 wt % (0.69 on 1.10.0); None declines it and "
                  "DISPERSION_NEGLECTED says so"
                  "; seven programs, 2026-10-21 (docs/practice.md): all seven apply f', f'' by default, BGMN through the .ano table its default LAMBDA names")),
    Row("rietx.schemas.instrument.Source:harmonics", "default", tier=1, ambiguity=1, value=(),
        evidence=("physics/arithmetic: an X-ray Source refuses a declared harmonic "
                  "(harmonics_supported False, f' shared across lines), so empty is the only legal "
                  "value; off is exact")),
    Row("rietx.refine.Refinement.fit:mode", "default", tier=2, ambiguity=1, value="rietveld",
        evidence=("GSAS-II 5.8.4 GSASIIphsGUI.py:9404: a phase-histogram's 'LeBail' defaults False,"
                  " i.e. Rietveld (checked)"
                  "; seven programs, 2026-10-21 (docs/practice.md): none defaults to Le Bail; FullProf, RIETAN-FP and TOPAS make the user state it")),
    Row("rietx.refine.Refinement.fit:plan", "default", tier=3, ambiguity=3, value="mccusker_default",
        evidence=("McCusker et al. (1999) J. Appl. Cryst. 32, 36, the order only (docstring); no "
                  "program ships a default plan; it frees the zero, and on bragg_brentano the "
                  "specimen displacement in its place, never both (staged._GEOMETRY_SWAPS, WP-2015; "
                  "Yue's ruling of 2026-11-16 on the first version, which freed both), leaving the Ka2 "
                  "ratio and axial terms held. Measured (WP-2015, three Bragg-Brentano families, "
                  "cell against reference, zero only -> displacement in its place): NIST SRM 660c "
                  "a +70 -> -12 ppm (3.2 ppm esd), displacement -0.066 mm against NIST's -0.079; "
                  "IUCr CPD corundum a -329 -> -130 and c -297 -> -105 ppm, c/a +32 -> +26 ppm "
                  "(Le Bail c/a -73 -> -82 ppm); GSAS-II LabData fluorapatite (cross-code) a "
                  "-6 -> +96 ppm and c -9 -> +94 ppm from GSAS's fit, 0.8 -> 12.8 esd: GSAS refined "
                  "the displacement with the zero held at 0 (FAP.EXP), this plan's protocol, and "
                  "rietx under GSAS's whole protocol lands +116/+113 ppm (tests/test_acceptance_fap.py), "
                  "so the new cell sits inside rietx's recorded cross-code offset and the old -6 "
                  "was the zero-only plan landing near GSAS's number by another route. SRM 660c, the "
                  "corundum and fluorapatite are all development data. Freeing both "
                  "raised HIGH_CORRELATION on all three (cell esd 2.7x to 13x) and FLAT_DIRECTION on "
                  "fluorapatite. Literature: GSAS-II 5.8.4 (displacement, never with the zero), "
                  "Cline et al. 2015 §6, Rowles 2021 §3.4.1, McCusker et al. 1999 §5. Dissent: MAUD's "
                  "wizard frees the zero and not the displacement (docs/practice.md)"),
        grounds=("A default must be some plan, and the one run is recorded; it frees nothing "
                 "geometry-specific on an unstated, capillary or transmission geometry, and on a "
                 "stated bragg_brentano frees its displacement and holds the zero (Yue, 2026-11-16, "
                 "after B7 of 2026-10-19). Kind 3: which of zero and displacement is the "
                 "instrument's error is a fact outside the pattern (freeing both is not separable "
                 "on the three families), and MAUD's wizard is a named dissent. Ruled 2026-12-09 "
                 "on #1405: the Bragg-Brentano default stands on the three families measured "
                 "(SRM 660c and the corundum move toward their certificates, fluorapatite lands "
                 "where rietx lands under GSAS's own protocol), all development data."),
        approved="2026-12-09"),
    Row("rietx.refine.Refinement.fit:refit", "default", tier=2, ambiguity=1, value="single",
        evidence=("TOPAS, GSAS-II and FullProf run one solve of whatever is free from the "
                  "current values and stage nothing; a user stages a first approach by hand "
                  "(docs/practice.md § Staging and what a stage holds), so a re-fit in one "
                  "stage is what their users do. Acts only on a re-fit (the start is an "
                  "accepted fit's answer on the same pattern, mode and channels, no value "
                  "written since; refine.py _refit_key; and the plan frees nothing that "
                  "fit's plan left fixed, Refinement._plan_frees), and a rejected one-stage fit falls "
                  "back to the plan (WARM_REFIT_REJECTED). Measured from a converged start "
                  "on the eight comparison standards (SRM 660c, corundum, zincite, "
                  "fluorite, brucite, fluorapatite, 11-BM NAC, 11-BM LaB6: seven materials from four instruments, all development data, against rietx's own staged answer): "
                  "8 of 8 reach the staged answer, within 0.41 esd, at 0.35-0.50 of its "
                  "time; from a cold start one stage reaches 20 of 48, which is why a first "
                  "fit stays staged (WP-2224 § Measured). Against: McCusker et al. (1999) free "
                  "cumulatively and BGMN and MAUD stage by default; a parameter the converged "
                  "fit held starts cold, and one stage freeing brucite's March-Dollase "
                  "block ended 2.25 esd off the staged answer, so a plan releasing one runs "
                  "staged (ruled by the maintainer 2026-11-19, 'it is a cold start'). Ruled "
                  "by the maintainer 2026-11-19, 'Yes, by default'")),
    Row("rietx.refine.Refinement.fit:two_theta_limits", "default", tier=2, ambiguity=1, value=None,
        evidence=("GSAS-II 5.8.4 GSASIIdataGUI.py:2192-2201: a histogram's Limits default to the "
                  "full data range on import (checked)"
                  "; seven programs, 2026-10-21 (docs/practice.md): the full range in GSAS-II, FullProf, RIETAN-FP, MAUD and EasyDiffraction, BGMN the instrument function's range, TOPAS's default not stated")),
    Row("rietx.refine.Refinement.fit:events", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: an observation channel; "
                  "tests/test_answer_invariant_defaults.py asserts the answer bit-identical with it"
                  " on")),
    Row("rietx.refine.Refinement.fit:cancel", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: an observation channel; "
                  "tests/test_answer_invariant_defaults.py asserts the answer bit-identical with it"
                  " on")),
    Row("rietx.refine.Refinement.fit:telemetry", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: the run recorder; tests/test_answer_invariant_defaults.py "
                  "asserts the answer bit-identical with it on")),
    Row("rietx.refine.Refinement.fit:label", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: a run's name; tests/test_answer_invariant_defaults.py asserts "
                  "the answer bit-identical with it on")),
    Row("rietx.refine.Refinement.fit:stage_reports", "default", tier="invariant", ambiguity=1, value=False,
        evidence=("answer-invariant: per-stage reports; tests/test_answer_invariant_defaults.py "
                  "asserts the answer bit-identical with it on")),
    Row("rietx.refine.Refinement.fit:progress", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: an observation channel; "
                  "tests/test_answer_invariant_defaults.py asserts the answer bit-identical with it"
                  " on")),
    Row("rietx.refine.Refinement.run_stage:mode", "default", tier=2, ambiguity=1, value=None,
        evidence=("None continues the Refinement's current mode (the last fit, run_stage or "
                  "checkout set it), 'rietveld' on a fresh one: GSAS-II LeBail False, checked"
                  "; seven programs, 2026-10-21 (docs/practice.md): none defaults to Le Bail; FullProf, RIETAN-FP and TOPAS make the user state it")),
    Row("rietx.refine.Refinement.run_stage:two_theta_limits", "default", tier=2, ambiguity=1, value=None,
        evidence=("None continues the Refinement's current limits (the last fit, run_stage or "
                  "checkout set them), the full range on a fresh one: GSAS-II full-range Limits, "
                  "checked"
                  "; seven programs, 2026-10-21 (docs/practice.md): the full range in GSAS-II, FullProf, RIETAN-FP, MAUD and EasyDiffraction, BGMN the instrument function's range, TOPAS's default not stated")),
    Row("rietx.refine.Refinement.run_stage:correlation_guard", "default", value=0.98),
    Row("rietx.refine.Refinement.run_stage:window_area_tol", "default", tier=2, ambiguity=1, value=None,
        evidence=("None resolves to forward.WINDOW_AREA_TOL since WP-2222, the windows a default "
                  "fit's declared stages measure its answer on: TOPAS's cut, 2 % of a Lorentzian, "
                  "inside the seven programs' range (docs/practice.md, How far a peak is "
                  "computed), as PlanSpec:closing_window_tol's row cites; until WP-2222 it "
                  "resolved to schemas.plan.CLOSING_WINDOW_TOL; nothing follows a stage run by "
                  "hand, so its answer keeps the declared windows' error (up to 0.97 esd on lab "
                  "data, WP-2002); the stage records the fraction it ran at"),
        grounds=("A stage driven by hand (the GUI's Run this stage among them) runs on the "
                 "windows a default fit's stages run on, so it costs what the same stage in a "
                 "plan costs: the maintainer's 2026-11-19 ruling that TOPAS-level accuracy is "
                 "sufficient and the closing stage goes off by default (WP-2222), which "
                 "supersedes the seventh round's Q1 extension to this seat (2026-10-21); "
                 "approved for this seat at tier 2 on TOPAS's cut by the maintainer "
                 "2026-11-19 (WP-2228). A Le Bail stage at a range end is WP-2228's. A "
                 "caller wanting near-complete tails passes CLOSING_WINDOW_TOL, and "
                 "cherry_pick passes a recorded node's through forward.recorded_window_tol."),
        approved="2026-11-19"),
    Row("rietx.refine.Refinement.run_stage:phase_support_sigma", "default", tier=3, ambiguity=1, value=3.0,
        evidence=("WP-1523: 3 sigma, = indexing ABSENT_SIGMA by test; 20 blank fits read 1 phase "
                  "seen, 9 at the old 1 sigma; fails on a real phase at ~1/16 000 of a strong "
                  "one's scale, seen in 1 fit of 8; own fixtures only; second pass owed (a weighed "
                  "phase at 0.1-1 wt %, a minor phase started one FWHM off its cell)"),
        grounds=("On by default: the hold touches only parameters the data cannot determine, "
                 "and an unseen phase's free cell walked 14.9 A from the truth while Rwp did "
                 "not move; no other code holds by default (TOPAS's Remove_Phase is opt-in), "
                 "so the 3 sigma is rietx's own, a caller sets another or None for off (B1, "
                 "ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.refine.Refinement.run_stage:shift_over_esd_tol", "default", tier=2, ambiguity=1,
        value=0.1,
        evidence=("SHIFT_OVER_ESD_TOL's row; a stage run by hand is its own answer, so it "
                  "stops where a plan's last stage stops; a stage declaring its own ftol "
                  "stops on that alone, and cherry_pick passes a node's recorded value "
                  "(None for a node written before the field)"),
        grounds=("run_stage:window_area_tol's grounds: a stage driven by hand costs what the "
                 "same stage in a plan costs (WP-2222); R6 ruled 2026-11-27."),
        approved="2026-11-27"),
    Row("rietx.refine.Refinement.run_stage:events", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: an observation channel; "
                  "tests/test_answer_invariant_defaults.py asserts the answer bit-identical with it"
                  " on")),
    Row("rietx.refine.Refinement.run_stage:cancel", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: an observation channel; "
                  "tests/test_answer_invariant_defaults.py asserts the answer bit-identical with it"
                  " on")),
    Row("rietx.refine.Refinement.run_stage:telemetry", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: the run recorder; tests/test_answer_invariant_defaults.py "
                  "asserts the answer bit-identical with it on")),
    Row("rietx.refine.Refinement.run_stage:label", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: a run's name; tests/test_answer_invariant_defaults.py asserts "
                  "the answer bit-identical with it on")),
    Row("rietx.refine.refine:mode", "default", tier=2, ambiguity=1, value="rietveld",
        evidence=("GSAS-II 5.8.4 GSASIIphsGUI.py:9404: a phase-histogram's 'LeBail' defaults False,"
                  " i.e. Rietveld (checked)"
                  "; seven programs, 2026-10-21 (docs/practice.md): none defaults to Le Bail; FullProf, RIETAN-FP and TOPAS make the user state it")),
    Row("rietx.refine.refine:plan", "default", tier=3, ambiguity=3, value="mccusker_default",
        evidence=("McCusker et al. (1999) J. Appl. Cryst. 32, 36, the order only (docstring); no "
                  "program ships a default plan; it frees the zero, and on bragg_brentano the "
                  "specimen displacement in its place, never both (staged._GEOMETRY_SWAPS, WP-2015; "
                  "Yue's ruling of 2026-11-16 on the first version, which freed both), leaving the Ka2 "
                  "ratio and axial terms held. Measured (WP-2015, three Bragg-Brentano families, "
                  "cell against reference, zero only -> displacement in its place): NIST SRM 660c "
                  "a +70 -> -12 ppm (3.2 ppm esd), displacement -0.066 mm against NIST's -0.079; "
                  "IUCr CPD corundum a -329 -> -130 and c -297 -> -105 ppm, c/a +32 -> +26 ppm "
                  "(Le Bail c/a -73 -> -82 ppm); GSAS-II LabData fluorapatite (cross-code) a "
                  "-6 -> +96 ppm and c -9 -> +94 ppm from GSAS's fit, 0.8 -> 12.8 esd: GSAS refined "
                  "the displacement with the zero held at 0 (FAP.EXP), this plan's protocol, and "
                  "rietx under GSAS's whole protocol lands +116/+113 ppm (tests/test_acceptance_fap.py), "
                  "so the new cell sits inside rietx's recorded cross-code offset and the old -6 "
                  "was the zero-only plan landing near GSAS's number by another route. SRM 660c, the "
                  "corundum and fluorapatite are all development data. Freeing both "
                  "raised HIGH_CORRELATION on all three (cell esd 2.7x to 13x) and FLAT_DIRECTION on "
                  "fluorapatite. Literature: GSAS-II 5.8.4 (displacement, never with the zero), "
                  "Cline et al. 2015 §6, Rowles 2021 §3.4.1, McCusker et al. 1999 §5. Dissent: MAUD's "
                  "wizard frees the zero and not the displacement (docs/practice.md)"),
        grounds=("A default must be some plan, and the one run is recorded; it frees nothing "
                 "geometry-specific on an unstated, capillary or transmission geometry, and on a "
                 "stated bragg_brentano frees its displacement and holds the zero (Yue, 2026-11-16, "
                 "after B7 of 2026-10-19). Kind 3: which of zero and displacement is the "
                 "instrument's error is a fact outside the pattern (freeing both is not separable "
                 "on the three families), and MAUD's wizard is a named dissent. Ruled 2026-12-09 "
                 "on #1405: the Bragg-Brentano default stands on the three families measured "
                 "(SRM 660c and the corundum move toward their certificates, fluorapatite lands "
                 "where rietx lands under GSAS's own protocol), all development data."),
        approved="2026-12-09"),
    Row("rietx.refine.refine:refit", "default", tier=2, ambiguity=1, value="single",
        evidence=("TOPAS, GSAS-II and FullProf run one solve of whatever is free from the "
                  "current values and stage nothing; a user stages a first approach by hand "
                  "(docs/practice.md § Staging and what a stage holds), so a re-fit in one "
                  "stage is what their users do. Acts only on a re-fit (the start is an "
                  "accepted fit's answer on the same pattern, mode and channels, no value "
                  "written since; refine.py _refit_key; and the plan frees nothing that "
                  "fit's plan left fixed, Refinement._plan_frees), and a rejected one-stage fit falls "
                  "back to the plan (WARM_REFIT_REJECTED). Measured from a converged start "
                  "on the eight comparison standards (SRM 660c, corundum, zincite, "
                  "fluorite, brucite, fluorapatite, 11-BM NAC, 11-BM LaB6: seven materials from four instruments, all development data, against rietx's own staged answer): "
                  "8 of 8 reach the staged answer, within 0.41 esd, at 0.35-0.50 of its "
                  "time; from a cold start one stage reaches 20 of 48, which is why a first "
                  "fit stays staged (WP-2224 § Measured). Against: McCusker et al. (1999) free "
                  "cumulatively and BGMN and MAUD stage by default; a parameter the converged "
                  "fit held starts cold, and one stage freeing brucite's March-Dollase "
                  "block ended 2.25 esd off the staged answer, so a plan releasing one runs "
                  "staged (ruled by the maintainer 2026-11-19, 'it is a cold start'). Ruled "
                  "by the maintainer 2026-11-19, 'Yes, by default'")),
    Row("rietx.refine.refine:two_theta_limits", "default", tier=2, ambiguity=1, value=None,
        evidence=("GSAS-II 5.8.4 GSASIIdataGUI.py:2192-2201: a histogram's Limits default to the "
                  "full data range on import (checked)"
                  "; seven programs, 2026-10-21 (docs/practice.md): the full range in GSAS-II, FullProf, RIETAN-FP, MAUD and EasyDiffraction, BGMN the instrument function's range, TOPAS's default not stated")),
    Row("rietx.refine.refine:backend", "default", tier="caller", ambiguity=1, value="numpy",
        evidence=("opt-in: jax/torch/torch-mps need an extra no default install has; not "
                  "answer-invariant, since another backend agrees only to fp tolerance (torch-mps "
                  "fp32 columns land 3.5e-8 A from the numpy cell; tests/test_cross_backend.py "
                  "holds columns, not answers)")),
    Row("rietx.refine.refine:solver", "default", tier=2, ambiguity=1, value="lm",
        evidence=("GSAS-II 5.8.4 GSASIIobj.DefaultControls 'deriv type': 'analytic Hessian' runs "
                  "GSASIImath.HessianLSQ, a Marquardt-damped solve (checked)"
                  "; seven programs, 2026-10-21 (docs/practice.md): Marquardt-damped in six; FullProf dissents, Gauss-Newton with relaxation factors")),
    Row("rietx.refine.refine:history", "default", tier="invariant", ambiguity=1, value=False,
        evidence=("answer-invariant: a history tree; tests/test_answer_invariant_defaults.py "
                  "asserts the answer bit-identical with it on")),
    Row("rietx.refine.refine:events", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: an observation channel; "
                  "tests/test_answer_invariant_defaults.py asserts the answer bit-identical with it"
                  " on")),
    Row("rietx.refine.refine:cancel", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: an observation channel; "
                  "tests/test_answer_invariant_defaults.py asserts the answer bit-identical with it"
                  " on")),
    Row("rietx.refine.refine:telemetry", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: the run recorder; tests/test_answer_invariant_defaults.py "
                  "asserts the answer bit-identical with it on")),
    Row("rietx.refine.refine:label", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: a run's name; tests/test_answer_invariant_defaults.py asserts "
                  "the answer bit-identical with it on")),
    Row("rietx.refine.Refinement.summary:deliverable", "default", tier="invariant", ambiguity=3,
        value=None,
        evidence=("answer-invariant: a view of a finished fit; None infers no purpose and prints "
                  "no purpose's rows in full (WP-2037 clause 3), the maintainer's ruling of "
                  "2026-10-23 (WP-2037 Decision 3) with its registered agent run the tripwire, "
                  "still owed; tests/test_termination_view.py asserts the result unchanged")),
    Row("rietx.refine.Refinement.summary:plot", "default", tier="invariant", ambiguity=1,
        value=None,
        evidence=("answer-invariant: None writes no picture and names the call instead; "
                  "tests/test_termination_view.py asserts the result unchanged by a summary")),
    Row("rietx.refine.Refinement.summary:plan", "default", tier="invariant", ambiguity=1,
        value=None,
        evidence=("answer-invariant: the plan the report's Layer-2 veto reads; None skips the "
                  "plan-stage veto while the free-path veto stands, and ignores the plan the "
                  "last fit() ran (_last_plan, which run_stage and a checkout leave stale); "
                  "tests/test_termination_view.py asserts the result unchanged, not the "
                  "printed suggestions (WP-2004 inherits the question)")),
    Row("rietx.refine.Refinement.summary:report", "default", tier="invariant", ambiguity=1,
        value=None,
        evidence=("answer-invariant: None builds the report a caller would have passed in; "
                  "tests/test_termination_view.py asserts the result unchanged by a summary")),
    Row("rietx.refine.Refinement.summary:levels", "default", tier="caller", ambiguity=1,
        value=None,
        evidence=("opt-in: the caller's per-code override, {code: allow|warn|deny}, default None "
                  "(the audited levels stand); never lowers an error, and a refused allow is to be "
                  "reported, not dropped (the maintainer, 2026-10-24, generality.md clause 4; "
                  "WP-2004 builds the report)")),
    Row("rietx.background.auto.auto_background:kind", "default", tier=3, ambiguity=2, value="pspline",
        evidence=("GSAS-II 5.8.4 defaults to a 3-term Chebyshev (GSASIIdataGUI.py:2207, "
                  "inventory check), TOPAS and FullProf to polynomials (recalled); WP-1454: the "
                  "P-spline at λ 1 flat on 11-BM NAC and IUCr CPD sample 2"),
        grounds=("The skill presents the P-spline as the default background, so this is a "
                 "default (B12's ruling); the kind travels as BackgroundChoice.kind and "
                 "kind='chebyshev' is one keyword (B12, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("rietx.background.auto.auto_background:diagnostics", "default", tier=1, ambiguity=1, value=None,
        evidence=("arithmetic: None computes PatternDiagnostics from the data handed in, over "
                  "two_theta_limits; a caller's copy is used as given, and the two scores the "
                  "pick was made on ride on BackgroundChoice")),
    Row("rietx.background.auto.auto_background:wavelength", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: reaches only diagnose's contamination screen, which "
                  "auto_background does not read; tests/test_answer_invariant_defaults.py "
                  "asserts the BackgroundChoice equal with it, on a Kβ-doped pattern the screen "
                  "flags")),
    Row("rietx.background.auto.auto_background:two_theta_limits", "default", tier=2, ambiguity=1, value=None,
        evidence=("the range a fit without limits uses (Refinement.fit:two_theta_limits); "
                  "GSAS-II 5.8.4 GSASIIdataGUI.py:2192-2201: a histogram's Limits default to "
                  "the full data range on import (checked, the fit row)"
                  "; seven programs, 2026-10-21 (docs/practice.md): the full range in GSAS-II, FullProf, RIETAN-FP, MAUD and EasyDiffraction, BGMN the instrument function's range, TOPAS's default not stated")),
    Row("rietx.background.auto.auto_background:source", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: as wavelength, it reaches only the contamination screen; "
                  "tests/test_answer_invariant_defaults.py asserts the BackgroundChoice equal "
                  "with it")),
    Row("rietx.background.auto.auto_background:seed", "default", tier=2, ambiguity=1, value=False,
        evidence=("unseeded, every coefficient at the schema's 0.0; GSAS-II 5.8.4 starts a new "
                  "Chebyshev at the constant (1.0, 0, 0) and not from the data "
                  "(GSASIIdataGUI.py:2207, inventory check); seed=True is the opt-in, and #725 "
                  "is open on flipping it"
                  "; seven programs, 2026-10-21 (docs/practice.md): none of the seven seeds a background from the data by default")),
    Row("rietx.sequential.refine_sequential:carry", "default", tier=3, ambiguity=1,
        value=("*",),
        evidence=("each pattern after the first starts from its neighbour's answer, every "
                  "entry carried; the GUI's series route defaults to the same (gui/series.py "
                  "DEFAULTS), so a default path reaches it; chaining buys about 3x in "
                  "iterations and nothing in accuracy, and its path dependence is checked by "
                  "the ladder and direction='both'; on CPD 1a-1h the chain's mean |dW| is "
                  "1.82 wt %, the independent fits' too, its worst path "
                  "instrument.profile.v 2.87-5.62 esd from them (2003-batch/batch.md, C9). "
                  "Every entry against only the refined ones is an invariant: bit-identical "
                  "on the thermal ramp, 25 of 41 entries outside the narrow globs "
                  "(test_sequential.py::test_carrying_every_entry_equals_carrying_the_"
                  "refined_ones)"),
        grounds=("The warm start is what a refiner of an in-situ ramp does, and it keeps a "
                 "held setup value from pattern to pattern (WP-2081); GSAS-II's default "
                 "restarts each histogram from its own parameters unless 'Copy results to "
                 "next histogram?' (Copy2Next) is ticked (GSAS-II SeqRefine tutorial, "
                 "SequentialTutorial.htm; the box off by default, GSASIIobj.py:22, "
                 "checked in source), the dissent, kept as carry=(). Ruled by the "
                 "maintainer 2026-11-03 (2003-batch/batch.md, C9 q1)."),
        approved="2026-11-03"),
    Row("rietx.sequential.refine_sequential:carry_hkl_intensities", "default", tier=3,
        ambiguity=1, value=True,
        evidence=("a Le Bail or Pawley pattern after the first starts from its neighbour's "
                  "extracted intensities; carried and not, on the planted and thermal-ramp "
                  "chains (2003-batch/measure-2026-11-03/m1_*.json): median |a error| equal "
                  "in all four arms (1.41/2.26 ppm planted, 1.13 thermal), evaluations equal "
                  "on thermal and 1278 against 1163 (Le Bail), 958 against 738 (Pawley) on "
                  "planted; the Le Bail difference falls on patterns at GoF > 8, the Pawley "
                  "one mostly on T009 at GoF 1.0 (+268)"),
        grounds=("Carrying the intensities is the warm start's own reading for a mode whose "
                 "intensities are outside the models, and it moved no measured value. It "
                 "costs evaluations on planted (+10 % Le Bail, +30 % Pawley) and none on "
                 "thermal. No program of the seven carries them by default (practice.md); "
                 "GSAS-II's Copy2Next is opt-in, kept as carry_hkl_intensities=False. Ruled "
                 "by the maintainer 2026-11-03 with those numbers in front of them "
                 "(WP-2003, docs/wp/2003-batch/batch.md, C9 q2)."),
        approved="2026-11-03"),
    Row("rietx.sequential.refine_sequential:backend", "default", tier="caller", ambiguity=1,
        value="numpy",
        evidence=("opt-in, as rietx.refine.refine:backend: each pattern's Refinement gets it "
                  "unchanged (sequential.py:1765); jax/torch/torch-mps need an extra no default "
                  "install has, and agree with numpy only to fp tolerance")),
    Row("rietx.sequential.refine_sequential:solver", "default", tier=2, ambiguity=1, value="lm",
        evidence=("the single fit's default (rietx.refine.refine:solver), handed to each "
                  "pattern's Refinement unchanged (sequential.py:1765-1766): GSAS-II 5.8.4 "
                  "GSASIImath.HessianLSQ is Marquardt-damped (checked); seven programs, "
                  "2026-10-21 (docs/practice.md): Marquardt-damped in six; FullProf dissents, "
                  "Gauss-Newton with relaxation factors")),
    Row("rietx.sequential.refine_sequential:history", "default", tier="invariant", ambiguity=1, value=False,
        evidence=("answer-invariant: one history tree per pattern; tests/test_answer_invariant_defaults.py asserts a three-pattern chain's every kept value, esd, rung and code equal with it on (WP-2003)")),
    Row("rietx.sequential.SequentialRefinement.fit:x", "default", tier="invariant", ambiguity=1,
        value=None,
        evidence=("answer-invariant: the series axis, the pattern index without one; "
                  "tests/test_answer_invariant_defaults.py asserts a three-pattern chain's "
                  "every kept value, esd, rung, code and step equal with an axis given, and "
                  "that the axis reached the entries (WP-2003 C11). By design the magnetic "
                  "onset is read along the axis (schemas.sequential.locate_onset sorts the "
                  "verdicts by x): on a six-pattern magnetic ramp with x monotone, the same "
                  "file asserts every fitted value, esd, rung, code and step equal, the onset "
                  "codes and levels equal, and the bracket read on the given axis. Where the "
                  "given x is not monotone in the list order the bracket, and which onset "
                  "code fires, follow the caller's axis; every fitted value stays invariant")),
    Row("rietx.sequential.SequentialRefinement.fit:x_label", "default", tier="invariant",
        ambiguity=1, value="index",
        evidence=("answer-invariant: the axis's name; tests/test_answer_invariant_defaults.py "
                  "asserts a three-pattern chain's every kept value, esd, rung, code and step "
                  "equal with a name given, and that it reached the result (WP-2003 C11)")),
    Row("rietx.sequential.SequentialRefinement.fit:labels", "default", tier="invariant",
        ambiguity=1, value=None,
        evidence=("answer-invariant: each pattern's name, its file's stem else p000.., which "
                  "also names its history file and pairs the two chains; "
                  "tests/test_answer_invariant_defaults.py asserts a three-pattern chain's "
                  "every kept value, esd, rung, code and step equal with labels given, "
                  "compared blind to the names, under direction='forward' and under 'both' "
                  "(the latter also every direction gap, which pairs the chains by label), "
                  "and that the names reached the record (WP-2003 C11)")),
    Row("rietx.sequential.SequentialRefinement.fit:mode", "default", tier=2, ambiguity=1,
        value="rietveld",
        evidence=("the single fit's default (rietx.refine.Refinement.fit:mode), handed to each "
                  "pattern's fit unchanged (sequential.py:1799); seven programs, 2026-10-21 "
                  "(docs/practice.md): none defaults to Le Bail; FullProf, RIETAN-FP and TOPAS "
                  "make the user state it. GSAS-II fits each histogram of a series by RefineCore, "
                  "the single fit's solver (docs/practice.md § Sequential refinement, checked)")),
    Row("rietx.sequential.SequentialRefinement.fit:plan", "default", tier=3, ambiguity=3,
        value="mccusker_default",
        evidence=("the first pattern's plan and, collapsed, every warm refit's; the same "
                  "value as Refinement.fit:plan, whose row carries the evidence (McCusker et "
                  "al. 1999, the order only; no program ships a default plan). WP-2081 "
                  "measured the alternatives: held setups carry frame 0's calibration "
                  "error to every frame, outside every esd (synthetic LaB6, -1.83 ppm), and "
                  "on the CuCr2O4 ramp holding every width put the transition near 60 K, "
                  "230 K or nowhere, where this default closes it between 111 and 123 K. "
                  "The calibrated-instrument route is the caller's opt-in preset "
                  "series_sample_refine (WP-2301), which closes it between 111.4 and "
                  "122.7 K and which no default path selects"),
        grounds=("the maintainer kept today's default on 2026-11-16 (docs/milestones/"
                 "series.md § Ruled after the open; WP-2081 question 1, option a). The "
                 "traditional sequential, which calibrates the instrument and holds it "
                 "through the series, is a named dissent (WP-2081 § How a human expert "
                 "runs a series), so the unanimity gate fails; whether the setup held "
                 "still is a fact outside the pattern (series rule 4). Tier 3 with the "
                 "plan kept, ruled 2026-11-22."),
        approved="2026-11-22"),
    Row("rietx.sequential.SequentialRefinement.fit:refit", "default", tier=2, ambiguity=1,
        value="single",
        evidence=("a warm rung fits in one stage freeing the set its neighbour's fit "
                  "converged; GSAS-II and EasyDiffraction fit every pattern of a series with "
                  "one vary list (checked in source), FullProf reuses one set of codes for "
                  "every pattern (checked, manual; docs/practice.md § Sequential refinement, § A "
                  "stage that fixes a parameter); no surveyed program stages each pattern. "
                  "Measured on the eight CPD sample-1 mixtures against their weighed "
                  "compositions (one family, development data): 904 iterations against "
                  "1623 staged and 2863 unchained, RMS |dW| 2.26 against 2.27 wt % "
                  "(SequentialRefinement.fit docstring). Against: under a plan freeing U, V "
                  "and W the round-robin chain sat 1.04-1.29x above 'stages' in Rwp with no "
                  "reseed, a collapse every pattern shares (same docstring; Rwp, so a worse "
                  "minimum and not a measured accuracy loss); on cost the trigger series "
                  "stages cheaper, 1253 against 1603 nfev (WP-1127; 2003-batch/rows.json); "
                  "BGMN stages every fit by itself, so a Profex batch probably stages every "
                  "pattern (not checked). Recorded in SeriesEntry.rung ('warm' against "
                  "'warm_staged') and SeriesEntry.rungs_tried. "
                  "Dissent: McCusker et al. (1999), BGMN and MAUD stage a first fit, and none "
                  "speaks to a series. A rejected warm rung still climbs to the staged plan "
                  "(series rule 6), and a plan that fixes is refit stage by stage (WP-2208). "
                  "Settled by Claude 2026-11-21 under established practice "
                  "(docs/milestones/generality.md § Decisions); agrees with the maintainer's "
                  "2026-11-19 ruling on WP-2224 that a re-fit stages only when it frees what "
                  "the converged fit left fixed")),
    Row("rietx.sequential.SequentialRefinement.fit:two_theta_limits", "default", tier=2,
        ambiguity=1, value=None,
        evidence=("the single fit's default (rietx.refine.Refinement.fit:two_theta_limits), "
                  "handed to each pattern's fit unchanged (sequential.py:1799-1800); seven "
                  "programs, 2026-10-21 (docs/practice.md): the full range in GSAS-II, FullProf, "
                  "RIETAN-FP, MAUD and EasyDiffraction, BGMN the instrument function's range, "
                  "TOPAS's default not stated")),
    Row("rietx.sequential.SequentialRefinement.fit:direction", "default", tier="caller", ambiguity=1,
        value="forward",
        evidence=("opt-in: direction='both' is asked by name and its off default walks one chain, "
                  "moving no reported value (the entries are the forward pass's either way); the "
                  "GUI's series panel defaults to 'forward' (gui/series.py:80, its own copy in a "
                  "dict) and passes the user's choice (gui/session.py:1710), and no other default "
                  "path sets it (searched 2026-10-24). The case for acting is the package's own: "
                  "the skill says to run 'both' for any trajectory to be published "
                  "(references/series.md), and the default stays visible in SeriesResult.direction "
                  "and the summary's 'ordering artefact: NOT measured' line. What 'both' turns on "
                  "is tiered on its own: NOISE_FLOOR_REL and SeriesResult.direction_gaps, which "
                  "replaced PATH_DEPENDENCE_SIGMA and SEQUENTIAL_PATH_DEPENDENT (WP-2003, C5)")),
    Row("rietx.sequential.SequentialRefinement.fit:reseed", "default", tier=3, ambiguity=1,
        value=True,
        evidence=("switches on the ladder's escalation, which since WP-2003 fires on a "
                  "rejected (diverged, or an error-level code: C2 q5, settled by Claude 2026-10-26) or "
                  "raised warm rung and on the caller's reseed_factor only; under "
                  "False each pattern keeps its first rung, uncut, no first-rung budget "
                  "applying there since C3 (clashes.md X2); on main with the status-only "
                  "trigger planted escalated once, T087, forced by the first-rung bound C3 "
                  "made the caller's, 3 165 evaluations against the removed fence's 13 034, "
                  "and every other family not at all (2003-batch/batch.md, C1; clashes.md "
                  "X16); on this tree with no bound, the default since C3, planted escalates "
                  "nothing in 3 111 evaluations (2026-11-02, macOS arm64)"),
        grounds=("Trying a colder start on a rejected fit and keeping the better is what a "
                 "refiner does by hand, though none of the seven programs restarts a pattern "
                 "by itself (practice.md); a max_iter fit is not a trigger (C1). It rescues "
                 "the path guide's 800 K pattern (warm Rwp 0.917, cold 0.040) and the "
                 "magnetic blank frame on this tree. The escalation never keeps a worse "
                 "attempt (_prefer); tiered with C2's ladder. Settled by Claude 2026-10-26; ruled by the maintainer 2026-11-03 "
                 "(2003-batch/batch.md, C1)."),
        approved="2026-11-03"),
    Row("rietx.sequential.SequentialRefinement.fit:reseed_factor", "default", tier="caller",
        ambiguity=1, value=None,
        evidence=("opt-in: reseed_factor=None sets no Rwp fence, and a factor is asked by "
                  "name, refused unless finite and positive (_check_factor); no default "
                  "path passes one, the GUI included (searched 2026-11-02). The 1.25 default "
                  "it carried until WP-2003 (RESEED_FACTOR) was removed: its 116 escalations "
                  "on main moved no value past 7.2e-4 esd, planted from T134 paid 4.1x the "
                  "evaluations for nothing, and an Rwp comparison is no default action's "
                  "evidence (DESIGN.md § Rules, 4; 2003-batch/batch.md, C1, ruled by "
                  "the maintainer 2026-11-03)")),
    Row("rietx.sequential.SequentialRefinement.fit:first_rung_factor", "default", tier="caller",
        ambiguity=1, value=None,
        evidence=("opt-in: first_rung_factor=None bounds no first rung, and a factor is asked "
                  "by name, refused unless finite and positive (_check_factor), "
                  "and inert under reseed=False; no default path passes one, the GUI included "
                  "(searched 2026-11-02). The 3.0 default it carried from WP-1127 "
                  "(FIRST_RUNG_FACTOR) was removed. On main it moved an accepted value: with "
                  "it planted T087 (the blank frame) held its neighbour's zero shift 0.00597 "
                  "(truth 0.006), without it the shift sat at -0.0231(48), 6.06 esd off; on "
                  "this tree, after C3's two fixes, T087 is identical with "
                  "and without it, 161 planted patterns move by at most 4.8e-7 esd and CPD is "
                  "bit-identical. No program truncates a first rung, and its saving on main "
                  "was 49 evaluations of 13 083 on planted and none on CPD, the null twin or "
                  "trigger (2003-batch/batch.md, C3, settled by Claude 2026-10-26)")),
    Row("rietx.sequential.SequentialRefinement.fit:verify_steps", "default", tier="caller", ambiguity=1,
        value=0,
        evidence=("opt-in: verify_steps=0 refits nothing, and a count is asked by name; no "
                  "default path passes one, the GUI included (searched 2026-10-26). What a count "
                  "k turns on, a cold refit of the two patterns of each of the k pattern pairs "
                  "with the largest SeriesResult.steps and the cold step as a signed ratio "
                  "of the chain's on every row of each pair (SeriesStep.cold_ratio, "
                  "_verify_steps, _rows_of_first_pairs), moves no fitted value, and which "
                  "pairs it refits is the caller's k over a list sorted by size with no "
                  "threshold: the batch's option (ii), settled by Claude 2026-10-26 "
                  "(2003-batch/batch.md, C4); pairs rather than rows, decided by the "
                  "maintainer 2026-11-29 (issue #1590)")),
    Row("rietx.sequential.SequentialRefinement.fit:prepare", "default", tier="caller",
        ambiguity=1, value=None,
        evidence=("opt-in: prepare=None calls no hook; a caller's callable run on each pattern's "
                  "warmed models (sequential.py:1765), whose every change is the caller's code. "
                  "No default path passes one, the GUI series route included "
                  "(gui/session.py:1706-1716; searched 2026-10-24)")),
    Row("rietx.sequential.SequentialRefinement.fit:constrain", "default", tier="caller",
        ambiguity=1, value=None,
        evidence=("opt-in: constrain=None declares nothing; a caller's callable that re-declares "
                  "ties, variables and holds on each fit (sequential.py:1794), ladder rungs "
                  "included, since a tie resolves its globs against that fit's own table "
                  "(WP-1441). No default path passes one, the GUI series route included "
                  "(gui/session.py:1706-1716; searched 2026-10-24)")),
    Row("rietx.sequential.SequentialRefinement.fit:declare", "default", tier="caller",
        ambiguity=1, value=None,
        evidence=("opt-in: declare=None declares nothing, so every parameter is refined on each "
                  "pattern as before WP-2300, the default the maintainer kept on 2026-11-16 "
                  "(series.md § Ruled after the open). A Declaration is the caller's statement "
                  "of each parameter's kind: held becomes a hold on every pattern, and shared "
                  "or parametric raises naming refine_joint (series rule 2). No default path "
                  "passes one, the GUI series route included (searched 2026-12-04)")),
    Row("rietx.sequential.SequentialRefinement.fit:on_result", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: a callback handed each kept fit; tests/test_answer_invariant_defaults.py asserts a three-pattern chain's every kept value, esd, rung and code equal with it on (WP-2003)")),
    Row("rietx.sequential.SequentialRefinement.fit:on_error", "default", tier=3, ambiguity=1,
        value="carry",
        evidence=("consulted only once every rung of a pattern raised (sequential.py _chain): "
                  "'carry' records a SeriesFailure with SERIES_PATTERN_FAILED and warm-starts "
                  "the successor from the last accepted pattern, 'skip' starts it cold "
                  "(a held path keeping the last accepted value, WP-2081), "
                  "'raise' ends the chain keeping what completed; no case on disk outside "
                  "injected raises; GSAS-II and MAUD stop the chain, EasyDiffraction carries "
                  "on (docs/practice.md § Sequential refinement, checked)"),
        grounds=("A long unattended batch finishes past a pattern it could not fit and names "
                 "it, and the caller chooses 'skip' or 'raise' by name. Ruled by the "
                 "maintainer 2026-11-03, 'carry by default, but let people set options' "
                 "(2003-batch/batch.md, C2 q4), GSAS-II's and MAUD's stop the dissent."),
        approved="2026-11-03"),
    Row("rietx.sequential.SequentialRefinement.fit:events", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: an observation channel; tests/test_answer_invariant_defaults.py asserts a three-pattern chain's every kept value, esd, rung and code equal with it on (WP-2003)")),
    Row("rietx.sequential.SequentialRefinement.fit:cancel", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: an observation channel; tests/test_answer_invariant_defaults.py asserts a three-pattern chain's every kept value, esd, rung and code equal with it on (WP-2003)")),
    Row("rietx.sequential.SequentialRefinement.fit:progress", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: an observation channel; tests/test_answer_invariant_defaults.py asserts a three-pattern chain's every kept value, esd, rung and code equal with it on (WP-2003)")),
    Row("rietx.sequential.SequentialRefinement.fit:telemetry", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: the run recorder, one run a job; tests/test_answer_invariant_defaults.py asserts a three-pattern chain's every kept value, esd, rung and code equal with it on (WP-2003)")),
    Row("rietx.sequential.SequentialRefinement.fit:label", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: a run's name; tests/test_answer_invariant_defaults.py asserts a three-pattern chain's every kept value, esd, rung and code equal with it on (WP-2003)")),
    Row("rietx.indexing.kvector.kgrid_positions:harmonics", "default", tier=1, ambiguity=1,
        value=(1,),
        evidence=("definition: (1,) is the first-order hypothesis H ± k the satellite generator "
                  "builds; another order is another hypothesis the caller names, never added "
                  "by the package (issue #795, K1a)")),
    Row("rietx.indexing.kvector.kgrid_null:budget", "default", tier="caller", ambiguity=1,
        value=None,
        evidence=("opt-in: budget=None sets no cap; a Budget or Deadline is passed by name, and "
                  "it is read before every block of _CHUNK k, so a cut stops every shuffle at "
                  "the same k, inside a stratum if need be, and names strata_cut and strata_left")),
    Row("rietx.indexing.kvector.kgrid_null:exclude_in_score", "default", tier="caller",
        ambiguity=1, value=False,
        evidence=("opt-in: False scores the shuffles with score_kgrid's statistic without "
                  "exclude, the one main computed before the switch existed; True scores them "
                  "with pᵢ on each band's allowed part, matching score_kgrid(exclude=...). The "
                  "caller names which statistic the real peaks were scored with")),
    Row("rietx.indexing.kvector.kgrid_null:harmonics", "default", tier=1, ambiguity=1,
        value=(1,),
        evidence=("definition: (1,) is the first-order hypothesis H ± k; another order is "
                  "another hypothesis the caller names (issue #795, K1a)")),
    Row("rietx.indexing.kvector.score_kgrid:budget", "default", tier="caller", ambiguity=1,
        value=None,
        evidence=("opt-in: budget=None sets no cap; a Budget or Deadline is passed by name, and "
                  "it is read before every block of _CHUNK k, and a cut is reported as "
                  "strata_cut and strata_left, never as a smaller search called complete")),
    Row("rietx.indexing.kvector.score_kgrid:exclude", "default", tier="caller", ambiguity=1,
        value=(),
        evidence=("opt-in: () takes each pᵢ over the whole band, as before the argument "
                  "existed (bit-identical); the windows the peaks were sorted off are the "
                  "caller's, passed by name, and then take pᵢ on the band's allowed part")),
    Row("rietx.indexing.kvector.score_kgrid:harmonics", "default", tier=1, ambiguity=1,
        value=(1,),
        evidence=("definition: (1,) is the first-order hypothesis H ± k; another order is "
                  "another hypothesis the caller names (issue #795, K1a)")),
    Row("rietx.indexing.kvector.score_kvector:exclude", "default", tier="caller", ambiguity=1,
        value=(),
        evidence=("opt-in: () takes each pᵢ over the whole band, as before the argument "
                  "existed (bit-identical); the windows the peaks were sorted off are the "
                  "caller's, passed by name, and then take pᵢ on the band's allowed part")),
    Row("rietx.indexing.kvector.score_kvector:harmonics", "default", tier=1, ambiguity=1,
        value=(1,),
        evidence=("definition: (1,) is the first-order hypothesis H ± k; (2,) or (3,) scores 2k "
                  "or 3k as its own hypothesis (issue #795, K1a)")),
    Row("rietx.indexing.workflow.index_pattern:peaks", "default", value=None),
    Row("rietx.indexing.workflow.index_pattern:data", "default", value=None),
    Row("rietx.indexing.workflow.index_pattern:instrument", "default", value=None),
    Row("rietx.indexing.workflow.index_pattern:spec", "default", value=None),
    Row("rietx.indexing.workflow.index_pattern:preset", "default", value=None),
    Row("rietx.indexing.workflow.index_pattern:engines", "default", value=None),
    Row("rietx.indexing.workflow.index_pattern:quality", "default", value=None),
    Row("rietx.indexing.workflow.index_pattern:shift_from_pairs", "default", value=True),
    Row("rietx.indexing.workflow.index_pattern:validate", "default", value=True),
    Row("rietx.indexing.workflow.index_pattern:check_top", "default", value=None),
    Row("rietx.indexing.workflow.index_pattern:two_theta_limits", "default", value=None),
    Row("rietx.indexing.workflow.index_pattern:formula", "default", tier="caller", ambiguity=1,
        value=None,
        evidence=("opt-in: formula=None by default; a formula is recorded on the result and "
                  "as each candidate's formula_units, and moves no search, rank or grade "
                  "(WP-2030 withdrew INDEX_Z_NOT_INTEGER, which fired on 12 of 16 true "
                  "inorganic cells)")),
    Row("rietx.indexing.workflow.index_pattern:temperature", "default", value=298.0),
    Row("rietx.indexing.workflow.index_pattern:events", "default", value=None),
    Row("rietx.indexing.workflow.index_pattern:cancel", "default", value=None),
    Row("rietx.indexing.engines.SearchSpec:systems", "default", value=("cubic", "hexagonal", "trigonal", "tetragonal", "orthorhombic", "monoclinic", "triclinic")),
    Row("rietx.indexing.engines.SearchSpec:centrings", "default", value=None),
    Row("rietx.indexing.engines.SearchSpec:min_d_axis", "default", value=2.0),
    Row("rietx.indexing.engines.SearchSpec:max_d_axis", "default", value=25.0),
    Row("rietx.indexing.engines.SearchSpec:min_volume", "default", value=15.0),
    Row("rietx.indexing.engines.SearchSpec:max_volume", "default", value=None),
    Row("rietx.indexing.engines.SearchSpec:n_unindexed", "default", value=None),
    Row("rietx.indexing.engines.SearchSpec:n_search_lines", "default", value=20),
    Row("rietx.indexing.engines.SearchSpec:k_sigma", "default", value=3.0),
    Row("rietx.indexing.engines.SearchSpec:shift_allowance_deg", "default", value=0.0),
    Row("rietx.indexing.engines.SearchSpec:shift_template", "default", value=None),
    Row("rietx.indexing.engines.SearchSpec:budget_seconds", "default", value=30.0),
    Row("rietx.indexing.engines.SearchSpec:total_budget_seconds", "default", value=None),
    Row("rietx.indexing.engines.SearchSpec:max_candidates", "default", value=12),
    Row("rietx.indexing.engines.SearchSpec:seed", "default", value=0),
    Row("rietx.indexing.engines.SearchSpec:prior_cells", "default", value=()),
    Row("rietx.indexing.engines.SearchSpec:prior_spacegroups", "default", value=()),
    Row("rietx.solve.workflow.solve_structure:composition", "default", tier="caller", ambiguity=1, value=None,
        evidence=("opt-in: composition=None declares no composition; exactly one of composition= and units= is the caller's (solve_structure refuses both or neither), and the composition is atoms per cell by species. Dated grep, 2026-11-24: nothing under src/ calls solve_structure, so no default path reaches this switch")),
    Row("rietx.solve.workflow.solve_structure:units", "default", tier="caller", ambiguity=1, value=None,
        evidence=("opt-in: units=None declares no free sites or rigid fragments; exactly one of composition= and units= is the caller's, and the units are used as given. Dated grep, 2026-11-24: nothing under src/ calls solve_structure, so no default path reaches this switch")),
    Row("rietx.solve.workflow.solve_structure:space_groups", "default", tier="caller", ambiguity=1, value=None,
        evidence=("opt-in: None searches the phase's own space group, the one the caller's Pawley or Le Bail fit was run in; a list names others, and the package picks none; the field that records the choice is SolutionResult.space_groups_searched. Dated grep, 2026-11-24: nothing under src/ calls solve_structure, so no default path reaches this switch")),
    Row("rietx.solve.workflow.solve_structure:biso", "default", tier="caller", ambiguity=1, value=None,
        evidence=("opt-in: required with composition= (solve_structure refuses its absence) and unread with units=, which carry their own; the B of every placed free site is the caller's. Dated grep, 2026-11-24: nothing under src/ calls solve_structure, so no default path reaches this switch")),
    Row("rietx.solve.workflow.solve_structure:weights", "default", tier=2, ambiguity=3, value=None,
        evidence=("read only with several costs: None weights each pattern 1, the sigma-weighted sum of independent data sets' chi2, which is TOPAS's default (Technical Reference 5 section 9.11.1.1, checked (manual); docs/practice.md, Several patterns in one structure-solution search) and JointRefinement.fit's own weights=None. GSAS-II's search takes one pattern. FOX adds its patterns' costs too, and its FAQ prefers a cost normalised per data set (the dissenter); on Hill's PbSO4 pair the plain and the normalised sum both placed every O in 8 of 8 seeds (issue #2085), so no measurement argues for either. A competent refiner can want another weight for a systematic error sigma does not state, so the package proposes none and leaves the statistic: each pattern's weight (SolutionResult.patterns) and its chi2 over its own floor (StructureCandidate.pattern_chi2_ratio). Dated grep, 2026-12-22: nothing under src/ calls solve_structure")),
    Row("rietx.solve.workflow.solve_structure:checkpoint", "default", tier="caller", ambiguity=1, value=None,
        evidence=("opt-in: checkpoint=None writes no checkpoint and resumes none; a path is the caller's, and a resume from it is byte-identical to the uninterrupted run (tests/test_solve_entry.py, the resume tests). Dated grep, 2026-11-24: nothing under src/ calls solve_structure, so no default path reaches this switch")),
    Row("rietx.solve.workflow.solve_structure:events", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: an observation channel; tests/test_answer_invariant_defaults.py asserts one solve run's every field but its timings, provenance and spec equal with it on (#562 S2b)")),
    Row("rietx.solve.workflow.solve_structure:cancel", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: a cancel token nobody sets; tests/test_answer_invariant_defaults.py::test_a_recorded_solve_is_the_solve_unrecorded asserts one solve run's every field but its timings, provenance and spec equal with a recorder, a label and a cancel token on, the wrapped token a recorded run hands the engine (#562 S2b)")),
    Row("rietx.solve.workflow.solve_structure:label", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: a run's name; tests/test_answer_invariant_defaults.py::test_a_recorded_solve_is_the_solve_unrecorded asserts one solve run's every field but its timings, provenance and spec equal with a recorder, a label and a cancel token on, the wrapped token a recorded run hands the engine (#562 S2b)")),
    Row("rietx.solve.workflow.solve_structure:telemetry", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: the run recorder, one run a job; tests/test_answer_invariant_defaults.py asserts one solve run's every field but its timings, provenance and spec equal with it on (#562 S2b)")),
    Row("rietx.solve.engines.SolveSpec:heartbeat_sweeps", "default", tier="invariant", ambiguity=1, value=None,
        evidence=("answer-invariant: the solve_step cadence, an observation read off the running chain and written to the stream; tests/test_answer_invariant_defaults.py asserts one solve run's every field but its timings, provenance and spec equal with it on (#562 S2b)")),
    Row("rietx.solve.engines.SolveSpec:checkpoint_every_s", "default", tier="invariant", ambiguity=1, value=0.0,
        evidence=("answer-invariant: the shortest interval between two checkpoint writes, read only with checkpoint=; a write is a copy of the engine's state at a rebuild boundary, and tests/test_solve_entry.py::test_a_throttled_checkpoint_resumes_to_the_same_answer cuts a run at checkpoint_every_s=3600.0, resumes it, and asserts every field but the spec equals the uninterrupted run's, beside the resume tests at the default 0.0, which writes at every boundary (#562 S2b)")),
    Row("rietx.solve.engines.SolveSpec:total_budget_seconds", "default", tier="caller", ambiguity=1, value=None,
        evidence=("off state: None sets no whole-run ceiling; the run ends when its units do. A number is the caller's, a stop it causes is recorded (status 'budget', partial, units_not_run), and no default path passes one. Dated grep, 2026-11-24: nothing under src/ calls solve_structure, the only route that builds a SolveSpec, so no default path reaches this switch")),
    Row("rietx.crystallography.representation.subgroups.maximal:kind", "default", tier=1, ambiguity=1,
        value="both",
        evidence=("theory: a maximal subgroup is either t or k (Hermann's theorem, Wondratschek 2011, "
                  "ITA A1 Lemma 1.2.8.1.3), so both kinds is the complete list")),
    Row("rietx.crystallography.representation.subgroups.maximal:max_index", "default", tier=1, ambiguity=1,
        value=None,
        evidence=("None means the constant subgroups.MAX_INDEX (None so that a max_index given beside "
                  "index= or supercell= can be refused): ITA A1 Lemma 1.2.8.2.2, index <= 4 holds "
                  "every non-isomorphic maximal subgroup")),
    Row("rietx.crystallography.representation.subgroups.maximal:index", "default", tier="caller",
        ambiguity=1, value=None,
        evidence="off by default; a caller asks for one index by name and the list is complete for it"),
    Row("rietx.crystallography.representation.subgroups.maximal:supercell", "default", tier="caller",
        ambiguity=1, value=None,
        evidence="off by default; a caller names the cell whose translations every subgroup keeps"),
    Row("rietx.crystallography.representation.distortion.distortion_basis:reference", "default", tier=3, ambiguity=3, value="parent",
        evidence=("a convention, not a threshold: the metric the modes are orthonormal in.  Ground: the "
                  "unstrained reference metric (Orobengoa et al. 2009, J. Appl. Cryst. 42, 820, "
                  "sec. 2.2, p. 822; ruled on #286).  Not invariant: the two references differ by "
                  "the parent-symmetric part of the strain, a pure scale a_parent/a_rms for a cubic "
                  "parent; for a lower one each free edge has its own ratio, one amplitude can mix "
                  "them, and a free angle enters too, so the gap grows with how far the stated "
                  "parent cell is from the child's.  reference_strain reads the edges only: a "
                  "P 1 2/m 1 parent stated at beta = 115 deg for a child at 100 deg reads zero there "
                  "while one amplitude is x0.930 of \"average\".  Measured: \"parent\" reproduces the SrZrO3 "
                  "Pnma amplitudes printed in Perez-Mato et al. 2010's supplementary material "
                  "(Acta Cryst. A66, 558) to every printed digit, \"average\" reads them x0.9890; "
                  "LaMnO3 Pnma on a 3.9 A parent, \"parent\" reads x0.99087 of \"average\".  "
                  "Dissenter: a user whose parent has no measured cell (a virtual one such as LaMnO3 at 300 K), "
                  "whose guessed edge rescales every amplitude, and who wants \"average\"."),
        grounds=("The stated parent cell is what AMPLIMODES measures amplitudes in (Orobengoa et al. "
                 "2009 p. 822: an unstrained parent lattice), and \"average\" is one keyword away for a "
                 "parent with no measured cell.  Whether the stated cell was measured is outside the "
                 "pattern; reference_strain reports the strain of the parent's edges beside A_tau, not of "
                 "a free angle.  Perovskites only, untested beyond them.  Ruled by Mike on PR #2010."),
        approved="2026-12-15"),
    Row("rietx.crystallography.representation.distortion.mode_amplitudes:reference", "default", tier=3, ambiguity=3, value="parent",
        evidence=("passed to distortion_basis; as rietx.crystallography.representation.distortion.distortion_basis:reference"),
        grounds=("As distortion_basis:reference, which it passes through.  Ruled by Mike on PR #2010."),
        approved="2026-12-15"),
    Row("rietx.crystallography.representation.distortion.mode_amplitudes:tolerance", "default", tier=3, ambiguity=1, value=1.5,
        evidence=("the largest displacement (A) a child atom is paired across.  Ground: "
                  "Orobengoa et al. 2009, J. Appl. Cryst. 42, 820, pp. 826-827: the tolerance "
                  "length limits the allowed atomic displacements, and \"reasonable values will "
                  "rarely exceed 1 A\".  A lower cap would refuse a large-amplitude child: the largest "
                  "measured in a published one is 0.91 A (1.5 A clears it by 1.64), BiCoO3 P4mm (Oka "
                  "et al. 2010, J. Am. Chem. Soc. 132, 9438) with Bi on the parent's site and a "
                  "parent of the child's volume; "
                  "PbVO3 P4mm (Belik et al. 2005, Chem. Mater. 17, 269) reads 0.86 A the same way.  Two "
                  "more structure types: alpha-cristobalite from Fd-3m 0.64 A (Lee & Xu 2019, Acta "
                  "Cryst. B75, 160), VO2 P2_1/c from rutile 0.22 A (Rogers 1993, Powder Diffr. 8, 240), "
                  "whose nearest wrong setting pairs at 1.57 A and is refused.  Refusing a pairing "
                  "across several A is unanimous; the value is not.  A user at the cited 1 A would check "
                  "a pairing between 1 and 1.5 A, which passes here, and one whose correct polar child "
                  "is stated at another origin along its free axis would want a higher cap, since the "
                  "figure is read before the mean shift is removed: KNiCl3 P6_3cm reads "
                  "0.80 A as printed, 1.39 A moved by 0.10 c, and is refused at 1.51 A moved by "
                  "0.12 c, one crystal with one set of amplitudes."),
        grounds=("Orobengoa et al. 2009 pp. 826-827 give \"rarely exceed 1 A\" for the tolerance length; "
                 "the value 1.5 is rietx's own.  Measured by a census of the largest pairing distance "
                 "(the figure compared with the tolerance, before the mean shift) over three structure "
                 "types, development data and not pinned by a test: perovskites 0.19-0.46 A (LaMnO3 and "
                 "SrZrO3 Pnma from the Perez-Mato et al. 2010 supplementary material, LaMnO3 Pnma from a "
                 "published neutron-data CIF, NaTaO3 P4/mbm); the hexagonal ABX3 type, KNiCl3 P6_3cm, "
                 "0.80 A (0.52 A after the mean shift, since a polar group's free origin adds to the "
                 "figure); alpha-quartz P3_221, 0.40 A, a child built from a published structure in the "
                 "tests' parent and not shipped.  1.5 A clears each by a factor of 1.87 or more.  Failing "
                 "side: wrong quartz settings pair at 1.59 A or more and are refused, the nearest 1.06 times "
                 "the cap; a pairing between 1 and 1.5 A passes silently.  Untested beyond these three "
                 "types and those the evidence names.  Ruled by Mike on PR #2010."),
        approved="2026-12-15"),
    Row("rietx.crystallography.representation.distortion.displacive_statement:child", "default", tier="caller", ambiguity=1, value=None,
        evidence=("not given: the call names child and transform, or candidate=, and is refused "
                  "with a ValueError naming both forms when it names neither or both")),
    Row("rietx.crystallography.representation.distortion.displacive_statement:transform", "default", tier="caller", ambiguity=1, value=None,
        evidence="not given: as displacive_statement:child, which it travels with"),
    Row("rietx.crystallography.representation.distortion.displacive_statement:candidate", "default", tier="caller", ambiguity=1, value=None,
        evidence="not given: as displacive_statement:child, the other form of the call"),
    Row("rietx.crystallography.representation.distortion.displacive_statement:seed", "default", tier="invariant", ambiguity=1, value=0.01,
        evidence=("the constant rietx.crystallography.representation.distortion.DISTORTION_SEED as a keyword, answer-invariant by the same "
                  "measured margin: tests/test_displacive_statement.py::"
                  "test_the_seed_magnitude_does_not_move_the_answer")),
    Row("rietx.crystallography.representation.distortion.displacive_statement:reference", "default", tier=3, ambiguity=3, value="parent",
        evidence=("as rietx.crystallography.representation.distortion.distortion_basis:reference; a parent "
                  "stated by an operator list has no parent_cell, so reference_strain() raises for its child "
                  "and no strain is reported beside the amplitudes"),
        grounds=("As distortion_basis:reference, which it passes through.  Ruled by Mike on PR #2010."),
        approved="2026-12-15"),
    Row("rietx.crystallography.representation.distortion.displacive_statement:tolerance", "default", tier=3, ambiguity=1, value=1.5,
        evidence=("as rietx.crystallography.representation.distortion.mode_amplitudes:tolerance, on the child= route's pairing"),
        grounds=("As mode_amplitudes:tolerance, whose pairing the child= route uses.  Ruled by Mike on PR #2010."),
        approved="2026-12-15"),
    Row("rietx.crystallography.setting.standard_setting:origin_choice", "default", tier=2,
        ambiguity=1, value=2,
        evidence=("Parthé & Gelato (1984) Acta Cryst. A40, 169, p. 172 rule 2(c), page-verified: the "
                  "origin at the centre of symmetry where ITA gives two; Stokes (2011) § 5.1(2) and "
                  "WP-1452's decision (1) the same; dissent: spglib's default (hall_number=0) takes "
                  "origin choice 1, which is why _standardise names the target's Hall number")),
    Row("rietx.crystallography.setting.standard_setting:smaller_screw", "default", tier="caller",
        ambiguity=1, value=False,
        evidence=("off by default; Parthé & Gelato (1984) p. 172 rule 2(d) inverts a larger-screw "
                  "enantiomorph (P4₃32 to P4₁32, reported in StandardSetting.inverted), spglib keeps "
                  "the hand; a caller asks for the mirror by name, as change_basis's "
                  "allow_inversion")),
    Row("rietx.crystallography.setting.standard_setting:reduce_cell", "default", tier=2,
        ambiguity=1, value=True,
        evidence=("Parthé & Gelato (1984) p. 173 rule 3 (Niggli triclinic cell; reset monoclinic "
                  "cell; orthorhombic a ≤ b ≤ c over the affine normaliser, Burzlaff & Zimmermann "
                  "1980); the monoclinic glide and C groups' best cell for cell choice 1, Parthé & "
                  "Gelato (1985) Acta Cryst. A41, 142, Table 1 p. 146 and Figs. 3(a), 4(a), "
                  "page-verified; its ε is indexing.reduce.NIGGLI_EPS_RELATIVE (Grosse-Kunstleve et "
                  "al. 2004 tested it for the Niggli reduction; the monoclinic step ties and the "
                  "orthorhombic ordering ties are rietx's reuse); False stops at rule 2")),
    # suggestion: 197
    Row("ABSORPTION_ESTIMATE_UNAVAILABLE.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("arithmetic: names the field that takes the value by hand, and the one "
                  "input that lets the estimate run")),
    Row("ABSORPTION_MU_R_OUT_OF_RANGE.suggestion", "suggestion", tier=1, ambiguity=3, value=2,
        evidence=("arithmetic: names the ways to lower muR at each of two sites, and picks "
                  "none: constant-wavelength, dilute, a narrower capillary or a shorter "
                  "wavelength, with the call that prices each (refine.py); flight-time bank, "
                  "dilute, a narrower capillary or a window shortened at the long-flight-time "
                  "end (report/tof.py), a bank having no wavelength to shorten")),
    Row("ABSORPTION_THICKNESS_MATTERS.suggestion", "suggestion", value=1),
    Row("ADP_NOT_POSITIVE_DEFINITE.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence="arithmetic: names three ways back to a defined tensor; picks none"),
    Row("AIR_SCATTER_UNDECLARED.suggestion", "suggestion", value=1),
    Row("ATOM_LABELS_RENAMED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("arithmetic: names the new labels the message lists, or the file edit "
                  "that makes the rename unneeded; picks nothing")),
    Row("BACKGROUND_ABSORPTION.suggestion", "suggestion", value=1),
    Row("BACKGROUND_ORDER_AT_CAP.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("arithmetic: points at the finding that measures a too-flexible background "
                  "and at the other kind; picks neither")),
    Row("BACKGROUND_POINT_ABOVE_DATA.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("arithmetic: names two ways back, refine the named heights or move the "
                  "points down; picks none and frees nothing")),
    Row("BACKGROUND_SMOOTHING_AT_FLEXIBLE_END.suggestion", "suggestion", tier=1, ambiguity=1,
        value=1,
        evidence=("arithmetic: names the argument that overrides the fallback and the "
                  "package's other background forms, and ranks none of them, so no dissenter is "
                  "left (a held SNIP under a broad hump is one, references/abstention.md)")),
    Row("BANK_MISFIT_ABOVE_OTHERS.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("names crop, profile, background, a phase or term missing from the model "
                  "(impurity, sample-environment line, magnetic phase) or drop, and says a "
                  "smaller weight still biases; ranks none, moves nothing")),
    Row("BANK_REFERENCE_NOT_HIGHEST_ANGLE.suggestion", "suggestion", tier=2, ambiguity=1,
        value=1,
        evidence=("McCusker et al. 1999 p. 45's rule, named; moves nothing")),
    Row("BANK_SIGMA_SUSPECT.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("names the reduction steps that change sigma, and modelling the extra "
                  "lines first when the scatter grows with lag; moves nothing")),
    Row("BISO_NEGATIVE.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence="arithmetic: lists the usual causes and holding B with a note; picks none"),
    Row("BISO_UNUSUALLY_LARGE.suggestion", "suggestion", value=1),
    Row("BOUND_HIT.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("arithmetic: names widening the limit or fixing the parameter; picks "
                  "neither")),
    Row("BRINDLEY_OUTSIDE_REGIME.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("arithmetic: names grinding, a shorter wavelength, or quoting the "
                  "uncorrected fractions; picks none")),
    Row("CAPILLARY_OFFSET_UNAVAILABLE.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence="arithmetic: names the field that lets the terms refine"),
    Row("CELL_RUNAWAY.suggestion", "suggestion", tier=3, ambiguity=1, value=1,
        evidence=("WP-1110's trigger: a visible phase sharing its cell with a 2 % trace copy ran "
                  "4.16 -> 3803 A in one stage; fired in none of WP-1523's 104 fits"),
        grounds=("Each named fix breaks the joint degeneracy the trigger case walked, and the "
                 "choice among them is the caller's (B8, ruled 2026-10-19)."),
        approved="2026-10-19"),
    Row("CHILD_GROUP_UNNAMED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=('arithmetic: names the two ways to quote the child group (its operation list, '
                  'or the closest type with the cell beside it) and asks for the transform to be '
                  'checked before a published symbol is compared; ranks neither '
                  '(magnetic/supercell.py:1446-1450)')),
    Row("CHILD_VARY_RESET.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("arithmetic: names the paths that carry the reset rows' freedom, each "
                  "only where a reset row has it as a carrier (phases.*.cell.*, the "
                  "strains by name, the amplitudes), says nothing to free where none "
                  "does, and points at DisplaciveStatement.held; ranks nothing "
                  "(distortion.py _vary_reset_diagnostics)")),
    Row("CIF_CELL_ANGLE_CORRECTED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=('arithmetic: names the one alternative to the correction, a space group that '
                  'leaves the angle free, for a deviation that is real (cif.py:110-111)')),
    Row("CIF_CELL_TIE_CORRECTED.suggestion", "suggestion", tier=1, ambiguity=1, value=2,
        evidence=("arithmetic: names the one way a real difference can be kept, a space "
                  "group (or, for an operation-list phase, the operations) of the lower "
                  "symmetry that leaves the parameter free; picks no group")),
    Row("CIF_MAGNETIC_CENTERING_ASSUMED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=('arithmetic: names the loop to add and an anti-centring as the example of what '
                  'it would change (magcif.py:651-653)')),
    Row("CIF_MAGNETIC_MAGNITUDE_ESD_NOT_STORED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=('arithmetic: names the field that carries the refined modulus esd '
                  '(FitReport.magnetic[i].magnitude_esd; magcif.py:2008-2009)')),
    Row("CIF_MAGNETIC_NUCLEAR_GROUP.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("arithmetic: names the switch, nuclear_group='file', that refines positions "
                  "under the file's own group, and is given only where the index is above 1 "
                  '(magcif.py:1180-1184); it names the alternative to a batched act and ranks '
                  'nothing')),
    Row("CIF_MAGNETIC_NUCLEAR_SETTING.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=('arithmetic: for a group no tabulated symbol names, says a CIF carries its '
                  'operation list and a symbol-only format refuses it (magcif.py:1227-1230); the '
                  'tabulated-setting site passes None')),
    Row("CIF_MAGNETIC_NUMBER_MISMATCH.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=('arithmetic: asks for the operator and centring loops to be checked against '
                  "the file's source and states the centring count read, the fact that separates "
                  'the two explanations (magcif.py:718-721)')),
    Row("CIF_MAGNETIC_SPHERICAL_ESD_NOT_STORED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=('arithmetic: names the two row forms whose su this reader keeps '
                  '(magcif.py:2018-2019)')),
    Row("CIF_MAGNETIC_SYMMFORM.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=('arithmetic: on disagreement only, asks that the operator loop and the '
                  'symmform be checked against each other; ranks neither (magcif.py:2036-2038)')),
    Row("CIF_PARENT_CONTRADICTED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("arithmetic: names the three statements to check against the source, "
                  "the space group, the parent's symbol and the transform, and picks none "
                  "as the wrong one")),
    Row("CIF_PARENT_NOT_KEPT.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("arithmetic: names the verb that states the child against its parent, what "
                  "it needs, and the JSON export for a file rietx wrote; recommends neither "
                  "over the phase as read")),
    Row("CIF_SITE_LISTED_TWICE.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=('arithmetic: names both readings, one site under two labels or two sites whose '
                  'coordinates need checking, and ranks neither (cif.py:531-533)')),
    Row("CIF_SITE_MULTIPLICITY_DISAGREES.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=('arithmetic: names the two things that can be wrong, the setting and the '
                  'sites, and ranks neither (cif.py:1475-1476)')),
    Row("CIF_SITE_TWINS_MERGED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=('arithmetic: asks for the coordinates to be checked against the source '
                  '(cif.py:409)')),
    Row("COMPARISON_UNCONVERGED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("arithmetic: names the one remedy for a fit short of its optimum, running "
                  "it on, and the two ways to start it (more iterations, or the other "
                  "fit's values)")),
    Row("CONSTRAINT_ACTIVE.suggestion", "suggestion", value=1),
    Row("COVARIANCE_DIRECTION_DISCARDED.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("arithmetic: names three levers, fewer free, held known values, a wider "
                  "range; picks none")),
    Row("COVARIANCE_UNAVAILABLE.suggestion", "suggestion", value=1),
    Row("DATA_SUPPORT_LOW.suggestion", "suggestion", value=1),
    Row("DECLARED_RANGE_NOT_RESTORED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence="arithmetic: names the act that restores a limit"),
    Row("DECLARED_RANGE_RESTORED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("arithmetic: names the act that keeps a range other than the declared one, "
                  "an explicit range on the Parameter, and sets no limit itself "
                  "(schemas/migrate.py _restored_note)")),
    Row("DISPERSION_NEGLECTED.suggestion", "suggestion", value=1),
    Row("DISTORTION_READING_UNDECIDED.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("leaves the choice to the caller: keep the parameters' own amplitudes, or the "
                  "one call that writes a shorter vector, each with its length. The vector is given "
                  "only where it was checked to rebuild the crystal to _RESIDUAL_TOL and is read as "
                  "it stands once set (distortion.py _standing_offer); it is never run. Of tied "
                  "images it takes the lexicographically first, an order with no physical meaning, "
                  "and the text says so. With none to give it says that only nearest images were "
                  "tried and that a shorter vector may exist (report/distortion.py "
                  "_reading_undecided; tests/test_mode_pairing.py)")),
    Row("DISTORTION_LATTICE_SHIFTED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("arithmetic: gives the one call that writes the decomposed amplitudes "
                  "back, each at full precision, so the structure and pattern stay the "
                  "fit's; offered as a seed, not run (report/distortion.py "
                  "_lattice_shifted)")),
    Row("EXTINCTION_CONDITIONS_PARTIAL.suggestion", "suggestion", value=1),
    Row("EXTINCTION_FORBIDDEN_INTENSITY.suggestion", "suggestion", value=1),
    Row("EXTINCTION_GROUPS_NOT_SEPARABLE.suggestion", "suggestion", value=1),
    Row("EXTINCTION_PRIOR_APPLIED.suggestion", "suggestion", value=1),
    Row("EXTINCTION_SCREEN_FAILED.suggestion", "suggestion", value=2),
    Row("EXTINCTION_SCREEN_UNRELIABLE.suggestion", "suggestion", tier=3, ambiguity=2, value=1,
        evidence=("lists the causes without ranking them: the cell, a phase the reference does "
                  "not model, weak data (S < N), the range, the wavelength, the width law"),
        grounds=("No order is claimed, so no cause is steered away from; ruled 2026-10-21 "
                 "(PR #939) once it listed them unranked."),
        approved="2026-10-21"),
    Row("EXTINCTION_SYMBOL_AMBIGUOUS.suggestion", "suggestion", value=4),
    Row("EXTRA_PEAK_NO_INTENSITY.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("arithmetic: names dropping the component or checking its centre bounds; "
                  "picks neither")),
    Row("EXTRA_PEAK_ON_REFLECTION.suggestion", "suggestion", value=1),
    Row("FLAT_DIRECTION.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("arithmetic: names holding one at a known value or staging them apart; "
                  "picks neither")),
    Row("FLOOR_HIT.suggestion", "suggestion", value=1),
    Row("FULLPROF_MAGNETIC_PHASE_OMITTED.suggestion", "suggestion", tier=1, ambiguity=1, value=2,
        evidence=('read both sites (fullprof.py:3730, :3743): names the one flag (leave '
                  'nuclear_only off) that reads the phase or says why it cannot; ranks no '
                  'alternative')),
    Row("FULLPROF_MAGNETIC_PHASE_READ.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("read fullprof.py:3694: 'Refine the merged phase as one' names what the merge "
                  'did; ranks nothing')),
    Row("FULLPROF_OCCUPANCY_UNCHECKED.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=('read fullprof.py:3792: points the reader to the published structure for the '
                  'setting; no pick is made')),
    Row("FULLPROF_OCCUPANCY_UNEQUAL.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=('names what each of the two causes asks for, a vacant site its occ and a '
                  'rounded Occ nothing; ranks neither')),
    Row("FULLPROF_TIE_DROPPED.suggestion", "suggestion", tier=1, ambiguity=1, value=3,
        evidence=('read the three sites (fullprof.py:3801, :3814, :3843): each names the '
                  'restoring call (tie_equal on the column or DOF paths, tie with scale= for a '
                  'signed group); the DOF-path rule is tested '
                  '(test_a_recoverable_coordinate_tie_restores_on_the_dof_path)')),
    Row("GEOMETRY_UNSTATED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("arithmetic: names the field, the radius bragg_brentano needs and the three "
                  "presets that state it, and ranks none of them; which geometry the instrument "
                  "has is the caller's")),
    Row("GSAS2_CIF_FIELD_NOT_WRITTEN.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=('read gsas2.py:2164: tells the caller to set the listed terms in GSAS-II; '
                  'names no value')),
    Row("GSAS2_GPX_BACKGROUND_NOT_CARRIED.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("read gsas2.py:1404: 'Choose a background and refine it' names no background "
                  "and ranks none (auto_background is the caller's verb)")),
    Row("GSAS2_GPX_CONSTRAINT_NOT_CARRIED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=('read gsas2.py:1462: names tie_equal for each equivalence and leaves the other '
                  'constraints to the caller')),
    Row("GSAS2_GPX_PHASE_MAGNETIC.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=('read gsas2.py:1423: points to a magCIF read with Structure.from_cif; the only '
                  'site that has a suggestion is the magnetic-phase warning')),
    Row("GSAS2_GPX_SCALE_NOT_COMPARABLE.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("read gsas2.py:1861: 'Refine the scale before you trust it' is the arithmetic "
                  "fact that the seed is a start, not a measurement; independent of the seed's "
                  'value (batch row)')),
    Row("GSAS2_GPX_TEXTURE_NOT_CARRIED.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("read gsas2.py:1578: for the warning level only, 'declare a texture yourself "
                  "and refine it from zero'; zero is no texture, the neutral start")),
    Row("GSAS_BANK_COMMENTED.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=('advises checking that the bank was not commented out on purpose '
                  '(gsas.py:452-455); names no action and ranks no reading, so no dissenter is '
                  'left; takes no action itself')),
    Row("GSAS_EXP_BACKGROUND_NOT_CARRIED.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence='read gsas.py:1324: as GSAS2_GPX_BACKGROUND_NOT_CARRIED.suggestion'),
    Row("GSAS_EXP_PHASE_MAGNETIC.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence='read gsas.py:1337: points to a magCIF read with Structure.from_cif'),
    Row("GSAS_EXP_REFINE_FLAG_MERGED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("read gsas.py:2037: 'Hold or free the whole group before you write' tells the "
                  'caller how to avoid the merge; it ranks neither direction')),
    Row("GSAS_EXP_SCALE_NOT_COMPARABLE.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("read gsas.py:1647: 'Refine the scale before you trust it', the same "
                  'arithmetic fact as the gpx row; independent of the seed value')),
    Row("GSAS_PRM_PROFILE_SET_DEFAULTED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("read instrument_profile.py:690: 'Name the set with read_gsas_prm(..., "
                  "profile_set=N)', the argument that overrides the default")),
    Row("HARMONIC_ABSENT.suggestion", "suggestion", value=1),
    Row("HARMONIC_FRACTION.suggestion", "suggestion", value=1),
    Row("HARMONIC_HELD.suggestion", "suggestion", value=1),
    Row("HIGH_CORRELATION.suggestion", "suggestion", value=1),
    Row("HISTORY_ATOM_REFERENCES_KEPT.suggestion", "suggestion", tier=1, ambiguity=1,
        value=1,
        evidence=("arithmetic: names the two repairs the message's finding admits and "
                  "the verb that refuses until they are made; picks neither")),
    Row("HISTORY_CLASHING_STEP_SKIPPED.suggestion", "suggestion", tier=1, ambiguity=1,
        value=1,
        evidence=("arithmetic: names the kept lines, and a copy of the file without them "
                  "loads each step left out with its own values; a number held three times "
                  "is said again on that copy. Which program made a step the copy cannot "
                  "say either, and the help entry says so")),
    Row("HISTORY_EARLIER_TREE_SKIPPED.suggestion", "suggestion", tier=1, ambiguity=1,
        value=1,
        evidence=("arithmetic: names the skipped tree's line range, which is the whole of "
                  "what reading it needs, and the reader that loads it")),
    Row("HISTORY_LAST_LINE_SKIPPED.suggestion", "suggestion", tier=1, ambiguity=1,
        value=1,
        evidence=("arithmetic: points at the last step that was read, and names the file "
                  "the half line is moved to")),
    Row("HOLD_BLOCKED_PLAN.suggestion", "suggestion", tier='caller', ambiguity=1, value=1,
        evidence=("opt-in, as its code: names unhold(), the verb that lifts the caller's "
                  "hold")),
    Row("HUMP_TOO_NARROW.suggestion", "suggestion", value=1),
    Row("INDEX_ABSTAINED.suggestion", "suggestion", value=1),
    Row("INDEX_BRAVAIS_AMBIGUOUS.suggestion", "suggestion", value=1),
    Row("INDEX_BUDGET_EXHAUSTED.suggestion", "suggestion", value=1),
    Row("INDEX_CANDIDATES_TRUNCATED.suggestion", "suggestion", value=1),
    Row("INDEX_CELL_SYSTEMATIC_UNQUANTIFIED.suggestion", "suggestion", value=2),
    Row("INDEX_DATA_INSUFFICIENT.suggestion", "suggestion", value=4),
    Row("INDEX_DOMINANT_ZONE.suggestion", "suggestion", value=1),
    Row("INDEX_GEOMETRIC_AMBIGUITY.suggestion", "suggestion", value=1),
    Row("INDEX_IMPURITY_LINES.suggestion", "suggestion", value=1),
    Row("INDEX_INLIER_RETRY.suggestion", "suggestion", value=1),
    Row("INDEX_MULTIPLE_SOLUTIONS.suggestion", "suggestion", value=1),
    Row("INDEX_NOT_VALIDATED.suggestion", "suggestion", value=1),
    Row("INDEX_PANEL_REDUCED.suggestion", "suggestion", value=1),
    Row("INDEX_PREDICTED_BUT_ABSENT.suggestion", "suggestion", value=1),
    Row("INDEX_PRIOR_USED.suggestion", "suggestion", value=2),
    Row("INDEX_SEARCH_INCOMPLETE.suggestion", "suggestion", value=1),
    Row("INDEX_SHIFT_ALLOWANCE.suggestion", "suggestion", value=1),
    Row("INDEX_SHIFT_DETECTED.suggestion", "suggestion", value=1),
    Row("INDEX_SHIFT_FROM_PAIRS.suggestion", "suggestion", value=1),
    Row("INDEX_SHIFT_MODEL_AMBIGUOUS.suggestion", "suggestion", value=1),
    Row("INDEX_SINGLE_ENGINE.suggestion", "suggestion", value=1),
    Row("INDEX_SUPERCELL_REFUTED.suggestion", "suggestion", value=1),
    Row("INDEX_SYSTEMS_NOT_COVERED.suggestion", "suggestion", value=1),
    Row("INDEX_VALIDATION_FAILED.suggestion", "suggestion", value=1),
    Row("INDEX_VOLUME_TOO_LARGE.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("arithmetic: names missed weak lines first, since each raises Smith's "
                  "estimate, then a narrower max_volume, which drops the cell from the "
                  "search, or more lines; picks none")),
    Row("INDEX_VOLUME_TOO_SMALL.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("physics: a wrong wavelength scales every volume by its cube, so it names "
                  "the wavelength, then the reading where the cell is a fraction of the true one "
                  "(a larger candidate indexing the same lines, or formula_units under a "
                  "declared formula; measured on a synthetic bcc Fe list, WP-2249), then the "
                  "primitive cell of fcc Cu or bcc Fe (about 11.8 Å³, arithmetic from the "
                  "lattice constants) and a high-pressure phase as the readings where the "
                  "cell is real; picks none")),
    Row("INDEX_WEAK_LINE_RETRY.suggestion", "suggestion", tier=1, ambiguity=2, value=1,
        evidence=("arithmetic: names the set-aside lines and asks whether the leading cell "
                  "predicts them, lists the three readings of a line it does not predict "
                  "(second phase, picker artefact, a supercell's ordering line) without "
                  "ranking them, and names the argument that forbids the retry")),
    Row("K_SEARCH_PARTNER.suggestion", "suggestion", tier=1, ambiguity=2, value=1,
        evidence=("arithmetic: the metric is unchanged within tol by the map between the two "
                  "k, so the suggestion names the calls that would separate them (score the "
                  "partner's neighbourhood; a moment or modulation model reading intensities) "
                  "and ranks neither")),
    Row("LANDE_G_ASSUMED.suggestion", "suggestion", tier=1, ambiguity=1, value=2,
        evidence="arithmetic: names the argument that overrides the default"),
    Row("LAUE_CLASS_NOT_SEPARABLE.suggestion", "suggestion", value=1),
    Row("LEBAIL_ALTERNATION_STOPPED.suggestion", "suggestion", value=1),
    Row("LEBAIL_CYCLES_AT_CAP.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence="arithmetic: names the stage setting that lifts the cap"),
    Row("LOW_ANGLE_ASYMMETRY_UNCALIBRATED.suggestion", "suggestion", tier=2, ambiguity=3,
        value=1,
        evidence=("an instrument's asymmetry taken from a standard's calibration (same "
                  "container and fill, since S/L carries the specimen's axial length) is the "
                  "instrument-parameter workflow GSAS-II (.instprm) and FullProf (the "
                  "resolution file) run, and rietx's own lab_calibrate -> "
                  "load_instrument_profile. The check every branch names, one tied S/L = "
                  "H/L judged on the lowest line's FWHM, eta and position with no "
                  "tolerance, is the one measured on the two samples of issue #1090: "
                  "LaMnO3 BT-1, where it matched the 11.5 deg line, and Ba2FeSbSe5 G4.1, "
                  "where it drew a tail the 9.35 deg line lacks")),
    Row("LOW_ANGLE_UNMODELLED.suggestion", "suggestion", value=1),
    Row("MAGNETIC_FORM_FACTOR_COMPUTED_TAIL.suggestion", "suggestion", tier=1, ambiguity=1,
        value=1,
        evidence=("arithmetic: says nothing is owed, since past Brown's ranges f^2 is under "
                  "1 % of its low-angle value (6e-5 Mn2+ to 7e-3 Nd3+; the #1806 ruling)")),
    Row("MAGNETIC_ION_ASSUMED.suggestion", "suggestion", tier=1, ambiguity=3, value=3,
        evidence=("arithmetic: names the argument or field that states the ion, at each of "
                  "the three raise sites")),
    Row("MAGNETIC_SITE_CHARGE_NOT_STATED.suggestion", "suggestion", tier=1, ambiguity=1,
        value=1,
        evidence="arithmetic: names the species spelling that states the charge"),
    Row("MAGNETIC_SUBGROUP_PREFERRED.suggestion", "suggestion", tier=1, ambiguity=2, value=1,
        evidence="arithmetic: defers the pick to the caller, as Rule 1's second kind asks"),
    Row("MAGNETIC_WIDTH_MOVED_MOMENT.suggestion", "suggestion", value=1),
    Row("MAGNETIC_WIDTH_UNMEASURED.suggestion", "suggestion", value=2),
    Row("MAGNETIC_WIDTH_UNMODELLED.suggestion", "suggestion", value=1),
    Row("MICROABSORPTION_SKIPPED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("arithmetic: reads the model, in _apply_microabsorption's check order. An "
                  "unmeasured phase gets the range or the phase; a phase still without a radius "
                  "is named (_radius_advice). A calibrated cell mass, or a model with every "
                  "radius given, gets 'quote the fractions uncorrected', since no act of the "
                  "caller's supplies the coefficient. With every radius given the skip is no "
                  "wavelength, no attenuation table for the source, or a failed lookup: an "
                  "element or nuclide absent from McMaster or Sears, an X-ray energy outside "
                  "the tabulated band or in an interval holding an absorption edge, or a "
                  "resonant neutron absorber. WP-2350, settled 2026-12-12 with no reason "
                  "field")),
    Row("MODEL_FAR_FROM_DATA.suggestion", "suggestion", value=1),
    Row("MOMENT_ANGLE_FLAT_ROTATION.suggestion", "suggestion", tier=3, ambiguity=1, value=1,
        evidence=("#599 fixture (R-3m:R): with both angles free the hold turns the moment "
                  "onto the axis's meridian and holds the azimuth, and the polar angle's esd is "
                  "the esd of the angle to [111] (psi 10.20 deg against the truth's 10.20); "
                  "with the azimuth held, turned off or left out the angle stops at 27.84 deg "
                  "whatever the truth; the conditional interval is the caller's own profile "
                  "(I[1.078, 1.114] on the polar-only arm)"),
        grounds=("Names the two readings a refiner has: the angle to the axis, by freeing "
                 "both angles (the hold's turn, StageResult.moment_turned), or the caller's "
                 "choice kept and the interval quoted as conditional on it (ruled by Mike "
                 "2026-11-18 on #1576, WP-2018 Q6, posted "
                 "https://github.com/yue-here/rietx/pull/1576#issuecomment-6992767278; "
                 "amended action: intervals kept, labelled conditional). Rare feature: one family, "
                 "simulated R-3m:R, untested beyond it. Ruled by Mike on PR #2271."),
        approved="2026-12-15"),
    Row("MOMENT_ANGLE_STATIONARY.suggestion", "suggestion", tier=3, ambiguity=1, value=1,
        evidence=("LaMnO3 BT-1 (WP-1929): an angle 5.2 deg off 90 whose interval includes the "
                  "direction, Delta chi2 0.56 against the interval's 3.84; #1075 (two-site "
                  "Pnma, N = 400): a weak modulus's esd covered 0.82, its profile 0.93-0.98, "
                  "and a withheld profile's esd 3 of 20"),
        grounds=("Says what the interval means: one that includes the direction cannot tell "
                 "the moment from one along it, one that excludes it measures the tilt "
                 "(B2 option 2, ruled 2026-10-19). No longer says to quote the moment along "
                 "the direction: the modulus is the length at the kept tilt, so it is "
                 "quoted by its own interval, and a withheld one after a refit (WP-2060, "
                 "ruled by Mike on #1075, 2026-11-04 condition 3). Rare feature: one "
                 "family, the simulated two-site Pnma set, untested beyond it."),
        approved="2026-11-05"),
    Row("MOMENT_UNSUPPORTED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("physics: an esd is no interval where the column vanishes; the profile "
                  "interval is the likelihood statement, kept at m >= 0 where the sign is "
                  "unseen (WP-2060)")),
    Row("NEUTRON_RESONANT_ABSORBER.suggestion", "suggestion", value=1),
    Row("OCCUPANCY_ABOVE_ONE.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("physics: names the one reading under which the value is right (site "
                  "scattering on a mixed site) and the model terms to check otherwise")),
    Row("ORIGIN_FIXED_ON_POLAR_AXIS.suggestion", "suggestion", tier=1, ambiguity=3, value=3,
        evidence=("arithmetic: names the two other ways to fix the origin, and that letting "
                  "it slide is a flat direction; on a phase hold_floating_origin() left "
                  "declaring 'centroid', names the other declaration (WP-2029)")),
    Row("ORIGIN_NOT_FIXED.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence="arithmetic: names two ways to fix the origin; picks neither"),
    Row("PARAMETRIC_FORM_REJECTED.suggestion", "suggestion", tier=1, ambiguity=3, value=2,
        evidence=("arithmetic: first names any coefficient no stage freed and the caller "
                  "does not hold, since one left at its start makes a right equation read as "
                  "wrong (WP-2101) and a caller's hold says the start is meant, as "
                  "VARIABLE_NOT_FREED reads it (MultiParameterTable.held_by); then names two "
                  "levers, the next term or a narrower subset, and picks neither, since "
                  "whether the form should hold across the whole subset is the caller's; "
                  "where no equation's own reading rejects, the data cannot say which form is "
                  "wrong, so it names one equation at a time, the order that attributes the "
                  "misfit (joint.py _parametric_form_diagnostics)")),
    Row("PARAMETRIC_OUT_OF_RANGE.suggestion", "suggestion", tier="caller", ambiguity=1, value=1,
        evidence=("opt-in, as its code: names three changes to the caller's own declaration "
                  "(subset, order, basis) and picks none (joint.py:2334-2336)")),
    Row("PARAMETRIC_TARGET_UNSEEN.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("arithmetic: at a blind pattern the target is the equation's, so it names "
                  "the coefficients as the quantity to quote, and a narrower subset only on "
                  "the caller's condition, whether the equation should hold where it is not "
                  "measured, which the pattern cannot say; where every pattern is blind no "
                  "pattern measures the equation, and it says to quote none of its "
                  "coefficients unless another equation measures them, since a variable "
                  "may feed several (joint.py _parametric_unseen_diagnostics)")),
    Row("PARENT_STRAIN_HELD.suggestion", "suggestion", tier=3, ambiguity=1, value=1,
        evidence="names the two verbs that free a held strain: set_values to seed it, turn_on to free it",
        grounds="Says how to test for the strain the glob left held (PR #1108, ruled 2026-10-27).",
        approved="2026-10-27"),
    Row("PATTERN_DEAD_CHANNELS.suggestion", "suggestion", value=2),
    Row("PATTERN_COLUMNS_IGNORED.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("one site (xy.py:648-649): if column 3 is not the esd of column 2, export "
                  "two or three columns. Conditional on the writer's fact, prescribes no "
                  "branch and takes no action")),
    Row("PATTERN_INTENSITY_NOT_COUNTS.suggestion", "suggestion", tier=1, ambiguity=3,
        value=1,
        evidence=("names the two ways out: σ carried from the raw counts, or χ² and esds "
                  "quoted as resting on assumed weights. Kind 3: whether the column was "
                  "scaled, background-subtracted or rebinned is the writer's fact, not "
                  "the pattern's. It moves nothing by itself")),
    Row("PATTERN_INTENSITY_BASIS_UNKNOWN.suggestion", "suggestion", tier=1, ambiguity=3,
        value=2,
        evidence=("two sites, the same advice (gsas.py and hdf5.py _no_basis_diagnostic). "
                  "arithmetic: names the field a fit of the bank refuses to run without "
                  "and both of its values, with what tells them apart (gsas.py: whether the "
                  "export multiplied by the bin width; hdf5.py: whether the recorded count "
                  "was divided by the channel width); ranks neither, the answer being how the "
                  "bank was reduced, and moves nothing. Beside a @distribution flag the "
                  "hdf5.py site adds the file fix (correct the wrong statement, or state "
                  "@units) and, for a 'density' with no esds, sigma = sqrt(max(y*W, 1))/W if "
                  "nothing else was divided out")),
    Row("PATTERN_INTENSITY_SCALED.suggestion", "suggestion", tier=1, ambiguity=1, value=8,
        evidence=('eight sites, all the same advice: export the scan in counts, or supply the esds '
                  '(base.py sigma_by_arithmetic, brml.py:332, gsas.py:1162, uxd.py:219, xrdml.py:311, 324; '
                  'fullprof_ins0.py:251 reads the original file; hdf5.py '
                  '_withhold_density_sigma adds that nothing be subtracted). Each '
                  'is the arithmetic remedy for a withheld sigma, names two ways out and ranks '
                  'neither; takes no action itself')),
    Row("PATTERN_NET_HAS_BACKGROUND.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("says how to tell the two readings apart (y against y - "
                  "_pd_proc_intensity_bkg_calc where the file states one, an empty stretch "
                  "of baseline otherwise) and names each reading's fix; it prescribes "
                  "neither branch, so no dissenter is left; takes no action itself")),
    Row("PATTERN_ROWS_DROPPED.suggestion", "suggestion", tier=1, ambiguity=3, value=3,
        evidence=('three sites (base.py:446-449, xy.py:433-436, 454-456): each tells the reader '
                  'to check or correct the source file if a dropped row was a measured point. It '
                  'prescribes no branch and takes no action; whether the row was measured is the '
                  "writer's fact")),
    Row("PATTERN_SIGMA_NONPOSITIVE.suggestion", "suggestion", value=2, tier=2, ambiguity=3,
        evidence=("names the reader option that weights a zero count at one count, "
                  "√max(y, 1), the fallback rietx and TOPAS (1/Max(Yobs, 1), Technical "
                  "Reference section 6.2) apply to a file with no esd; for the column case, "
                  "that the Poisson σ is the counts' and not a rate's. Kind 3: whether the "
                  "points counted zero is the writer's fact, so the message gives how many "
                  "record y = 0 for the reader to weigh. It moves nothing by itself")),
    Row("PATTERN_SIGMA_CONSTANT.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=('names both readings, a placeholder (set pattern.sigma to None for Poisson '
                  'weights) and a real uniform esd (re-export with the esd where the reader '
                  "looks), conditional on each ('If the column is a placeholder... Otherwise'); "
                  'prescribes neither and takes no action (readers.py:206-213)')),
    Row("PATTERN_SIGMA_FROM_DENSITY.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("names each reading conditionally, channels that hold counts under a "
                  "per-µs unit (set intensity_basis to 'counts' and sigma to None) and a "
                  "reduction that computed esds (write them to the errors dataset the "
                  "reader takes as sigma), and a signal also divided by something its "
                  "unit does not name or background-subtracted (set sigma from the raw "
                  "counts); prescribes none and takes no action "
                  "(base.py sigma_from_density)")),
    Row("PATTERN_SUB_POISSON.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("names each reading conditionally, a simulated pattern (quote no chi2, "
                  "GoF or esd from it) and smoothed or interpolated counts (write the "
                  "processing's esds to the errors dataset the reader takes as sigma); "
                  "prescribes neither and takes no action (hdf5.py _sub_poisson)")),
    Row("PATTERN_UNDERSAMPLED.suggestion", "suggestion", value=1),
    Row("PATTERN_X_AXIS_ASSUMED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("says 'Check <field> in the file', the field the message names; takes no "
                  'action (base.py:599)')),
    Row("PATTERN_X_AXIS_IMPLAUSIBLE.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=('says to check the axis is 2theta in degrees and, if it is, to exclude the '
                  'interval of points at or below 0 degrees, which is the geometric fact that no '
                  "reflection lies there; the exclusion is the caller's to make "
                  '(readers.py:268-273)')),
    Row("PAWLEY_OFF_DATA_RIDGED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence="arithmetic: the one input that measures them, a wider fitted range"),
    Row("PAWLEY_OVERLAP_UNRESOLVED.suggestion", "suggestion", value=1),
    Row("PEAK_ASYMMETRY_UNMODELLED.suggestion", "suggestion", value=1),
    Row("PEAK_AXIAL_TAIL.suggestion", "suggestion", value=1),
    Row("PEAK_CONTAMINATION_LINE.suggestion", "suggestion", value=1),
    Row("PEAK_EXPECTED_FALSE_LINES.suggestion", "suggestion", value=1),
    Row("PEAK_KALPHA2_ALIAS.suggestion", "suggestion", value=1),
    Row("PEAK_KALPHA2_RESIDUAL.suggestion", "suggestion", value=1),
    Row("PEAK_LIST_TOO_SHORT.suggestion", "suggestion", value=1),
    Row("PEAK_NOT_SEPARABLE.suggestion", "suggestion", value=1),
    Row("PEAK_NO_INTENSITY.suggestion", "suggestion", value=1, tier=1, ambiguity=1,
        evidence="Arithmetic: says only what holds for all three causes, that the "
                 "component is excluded from usable() and kept in peaks so a report "
                 "can say why, and that a component on the zero bound has a 2θ and "
                 "σ(2θ) that are not measurements, one under its esd a weak "
                 "gradient and a large σ(2θ) (Yue, #993 round 3, 2026-10-22)."),
    Row("PEAK_POSITION_AT_BOUND.suggestion", "suggestion", value=1, tier=1, ambiguity=1,
        evidence="Arithmetic: the reported 2θ is the box bound's, the fit stopped "
                 "on it, and σ(2θ) is the curvature there, which leaves out how "
                 "far past the bound the fit would have moved. It says nothing "
                 "of the line's true position, which the 16 Oct re-solve showed the "
                 "bound does not predict (Yue, #993 round 2, 2026-10-21)."),
    Row("PEAK_EQUATION_SHARED_ACROSS_WAVELENGTHS.suggestion", "suggestion", tier=1,
        ambiguity=3, value=1,
        evidence=("arithmetic: names the Declaration.per_pattern glob that gives each pattern its own "
                  "coefficient, and says a term reading no wavelength can stay shared; "
                  "picks neither")),
    Row("PEAK_WIDTH_NOT_POSITIVE.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("arithmetic: names a bound, a square or max(x, 0) as ways to keep the "
                  "width positive; picks none")),
    Row("PEAK_POSITION_PRECISION.suggestion", "suggestion", value=1),
    Row("PEAK_SHOULDER_SEEDED.suggestion", "suggestion", value=1),
    Row("PEAK_SIGMA_ASSUMED.suggestion", "suggestion", value=1),
    Row("PEAK_UNRESOLVED_SHOULDER.suggestion", "suggestion", value=1),
    Row("PEAK_UNRESOLVED_SPLIT.suggestion", "suggestion", value=1),
    Row("PEAK_WIDTH_CAPPED.suggestion", "suggestion", value=1),
    Row("PEAK_WIDTH_LAW_MISMATCH.suggestion", "suggestion", value=2),
    Row("PHASE_UNCONSTRAINED.suggestion", "suggestion", value=1),
    Row("PLAN_FREES_NO_MOMENT.suggestion", "suggestion", value=1, tier=1, ambiguity=1,
        evidence=("arithmetic: a parameter no stage frees cannot be refined, so the remedy "
                  "names the glob that frees the moment DOFs and the preset that names it "
                  "(magnetic_structural, WP-1418); it moves nothing by itself")),
    Row("QPA_ESD_UNAVAILABLE.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("arithmetic: removing a phase at zero scale restores the others' esds; "
                  "profile_fraction gives one fraction's range; picks neither")),
    Row("QPA_FRACTION_RANGE.suggestion", "suggestion", tier=2, ambiguity=3, value=1,
        evidence=("profile-likelihood interval in place of the Wald esd: Venzon & Moolgavkar (1988)"
                  " Appl. Statist. 37, 87; Hamilton (1965) (docstring)")),
    Row("QPA_INTENSITY_FACTOR.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("arithmetic: a factor averaging 1 leaves the scale the phase's amount; "
                  "multiplying the scale by the mean factor is the same correction after "
                  "the fit; picks neither")),
    Row("QPA_UNAVAILABLE.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("arithmetic: points at the model and the start, and at the run's other "
                  "findings; picks no cause")),
    Row("RAS_ATTENUATOR_PRESENT.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=('says to check the export against the instrument software before trusting the '
                  'relative intensities of the named points; it prescribes neither convention '
                  'and takes no action (ras.py:214-215)')),
    Row("READER_OPTION_IGNORED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=('says to drop the option or run identify_format to see which reader claimed '
                  'the file; both are the arithmetic remedy for an option the format does not '
                  'take (base.py:289-290)')),
    Row("RECIPE_BACKGROUND_HELD_AT_ZERO.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("names the recipe's own two fields that supply a background, and the one case "
                  'where zero is right; ranks neither')),
    Row("RECIPE_BACKGROUND_PEAK_DEGENERATE.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("read recipe.py:1010: 'Use a background peak or extra Chebyshev terms, not "
                  "both', HumpComponent's own stated rule; it picks neither")),
    Row("RECIPE_ENGINE_DEFAULT_DECLINED.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("read recipe.py:1302: only when the recipe flags the magnitude, 'give the "
                  "block a non-zero start', since a refinement cannot start from a zero size or "
                  'strain block')),
    Row("RECIPE_FIT_RANGE_CHANNELS.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("read recipe.py:464: 'Check this count against the reference engine's before "
                  "you compare any Rwp', root CLAUDE.md's protocol-adoption rule")),
    Row("RESOLUTION_NOT_POSITIVE.suggestion", "suggestion", value=1),
    Row("RESOLUTION_UNCONSTRAINED.suggestion", "suggestion", value=1),
    Row("RESTRAINT_BODY_CONTACTS_UNCHECKED.suggestion", "suggestion", tier=1, ambiguity=1,
        value=1,
        evidence=("arithmetic: points at the table that lists the body's own distances and names "
                  "the remedies (a row for that pair with a minimum the caller states, or a "
                  "torsion restrained or held) and picks none; it cautions against a floor on a "
                  "torsion's own ends, which the WP-1816 ruling says biases the conformation; it states no minimum (#677's rule)")),
    Row("RESTRAINT_ON_FIXED_BODY_GEOMETRY.suggestion", "suggestion", tier=1, ambiguity=1,
        value=1,
        evidence=("arithmetic: names the four ways forward (drop the row, a torsion that "
                  "changes it, free atoms, or keep it as the template's penalty) and picks "
                  "none")),
    Row("RESTRAINT_PAIRS_STALE.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence="arithmetic: names the two remedies (the builder that makes the missing rows, or a lower species-pair minimum for a real contact) and picks neither"),
    Row("RESTRAINT_TENSION.suggestion", "suggestion", value=1),
    Row("RIGID_BODY_MISFIT.suggestion", "suggestion", value=1),
    Row("RIGID_BODY_UNSUPPORTED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("arithmetic: a zero column carries no information, so holding it loses "
                  "none")),
    Row("ROUGHNESS_ABSORPTION.suggestion", "suggestion", value=1),
    Row("ROUGHNESS_OUTSIDE_REGIME.suggestion", "suggestion", value=2),
    Row("ROUGHNESS_UNCONSTRAINED.suggestion", "suggestion", value=1),
    Row("SCALE_B_INSEPARABLE.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("arithmetic: names the two inputs that separate the columns, an outside B "
                  "or a second d-spacing")),
    Row("SEQUENTIAL_CANCELLED.suggestion", "suggestion", tier="caller", ambiguity=1, value=1,
        evidence=("opt-in, as its code: says the one way to extend a trajectory the caller "
                  "stopped, re-running it (sequential.py:2166)")),
    Row("SEQUENTIAL_MOMENT_HOLD.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("arithmetic: names the record to plot (series.magnetic_trajectory()) and "
                  "says to quote the held points as held, which is what the code counts; "
                  "picks no value (sequential._moment_diagnostics). The batch's proposal, "
                  "beside the code's tier 1 (#1411 item 1)")),
    Row("SEQUENTIAL_MOMENT_ONSET.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("arithmetic: names the check that compares the bracket with the reverse "
                  "chain (direction='both'), or the unresolved row when the bracket's "
                  "supported side stopped early; folded, it names the unresolved row or says "
                  "to quote the bracket with its spacing as where the moment loses support, "
                  "not as the ordering temperature, and against a chain that gave no "
                  "verdict it names the unchecked row and says to quote the bracket as one "
                  "pass's; the reverse chain's own bracket names the forward rows, so no "
                  "advice asks for the run that just ran (sequential._moment_diagnostics, "
                  "_with_onset_agreement, _as_reverse_chain; #1411 item 8, amended "
                  "2026-11-18)")),
    Row("SEQUENTIAL_MOMENT_ONSET_UNCHECKED.suggestion", "suggestion", tier="caller",
        ambiguity=1, value=3,
        evidence=("opt-in, as its code: read the status and magnetic row of the entries in "
                  "the chain that gave no verdict (sequential._with_onset_agreement), which "
                  "restates what the requested check left undone")),
    Row("SEQUENTIAL_MOMENT_ONSET_UNRESOLVED.suggestion", "suggestion", tier=1, ambiguity=1,
        value=5,
        evidence=("arithmetic: each names the record to open for the reason given — the "
                  "moment stage's max_iter, the patterns either side of each switch, or the "
                  "two chains' magnetic rows — and picks no reading "
                  "(sequential._moment_diagnostics, _with_onset_agreement)")),
    Row("SEQUENTIAL_PATH_CHECK_INCOMPLETE.suggestion", "suggestion", tier="caller", ambiguity=1,
        value=2,
        evidence=("opt-in, as its code: treat the named patterns as unchecked, or read both "
                  "trajectories of an unjudged path (sequential.py _path_check_coverage); each "
                  "restates what the requested check left undone")),
    Row("SEQUENTIAL_PATH_CHECK_NOT_RUN.suggestion", "suggestion", tier="caller", ambiguity=1,
        value=1,
        evidence=("opt-in, as its code: re-run direction='both' to completion (sequential.py "
                  "_path_check_not_run), the one way to have the check the caller asked for")),
    Row("SEQUENTIAL_RESEED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("arithmetic: points at the code that already says why "
                  "(SEQUENTIAL_UNRECOVERED on a rejected cold fit) or at a specimen or model "
                  "change at that pattern (sequential.py _reseed_diagnostics); "
                  "settled by Claude 2026-10-26 under the maintainer's delegation "
                  "(2003-batch/batch.md, C1)")),
    Row("SEQUENTIAL_UNRECOVERED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("arithmetic: names the one step that separates the pattern from its chain, "
                  "fitting it alone (sequential.py _unrecovered_diagnostics); settled by "
                  "Claude 2026-10-26 under the maintainer's delegation (2003-batch/batch.md, C2)")),
    Row("SERIES_PATTERN_FAILED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("arithmetic: names the one step that reads the exception, the pattern fitted "
                  "on its own (sequential.py:2277)")),
    Row("SITE_DOFS_RENUMBERED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("arithmetic: points at parameters() for the site, where the renumbered "
                  "paths are listed; it states no value")),
    Row("SITE_SNAPPED_TO_SPECIAL_POSITION.suggestion", "suggestion", tier=1, ambiguity=1, value=2,
        evidence=('arithmetic: both sites (symmetry.py:1337, cif.py:1463) ask for the '
                  'multiplicities to be checked against the source file, ranking nothing')),
    Row("SITE_MULTIPLICITY_KEPT.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("arithmetic: names the occupancy that keeps the fitted content on the "
                  "special position (occ x fitted / fresh multiplicity), only where it is at "
                  "most 1, and TWIN_COORD_TOL, read from the constant, as the distance that "
                  "keeps the site split")),
    Row("SITE_TWINS_KEPT.suggestion", "suggestion", tier=1, ambiguity=1, value=2,
        evidence=("arithmetic: names the special-position occupancy each reading implies "
                  "(occ for one atom off its position, occ x before/after for a split pair) "
                  "and TWIN_COORD_TOL, read from the constant")),
    Row("SITE_TWINS_MERGED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("arithmetic: names the coordinate's source and the restatement (more than "
                  "TWIN_COORD_TOL from the position, read from the constant) that keeps a "
                  "real displacement")),
    Row("SIZE_NORMALISED_ACROSS_WAVELENGTHS.suggestion", "suggestion", tier=1, ambiguity=1,
        value=2,
        evidence=("arithmetic: names the conversion at a pattern's own wavelength "
                  "(caglioti.apparent_size_from_size_coefficient) and the argument that "
                  "declares a size per pattern instead (joint.py:2293-2298); its T-5c "
                  "twin (_size_unit_diagnostics, a bank beside a scan) names the "
                  "microstructure block and the same argument")),
    Row("SIZE_UNUSUALLY_SMALL.suggestion", "suggestion", value=1),
    Row("SPACE_GROUP_SETTING_ASSUMED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=('arithmetic: names the setting taken and every alternative, as a symbol to '
                  'write into the file, and ranks none (symmetry.py:1436-1438)')),
    Row("SPECIES_FALLBACK_NEUTRAL.suggestion", "suggestion", value=1),
    Row("SPECIMEN_ABSORPTION_TOF.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("arithmetic: names the two declared inputs the "
                  "correction reads (geometry.capillary_radius_mm, packing_fraction); "
                  "moves nothing")),
    Row("STAGE_FREED_NOTHING.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("arithmetic: names how to list the pattern's rows and the two ways to "
                  "change the plan, a glob that reaches them or a stage scoped to one "
                  "pattern, and picks neither (joint.py:2579-2582)")),
    Row("STAGE_FREES_MAGNETIC_WIDTH_WITH_MOMENT.suggestion", "suggestion", value=1),
    Row("STAGE_MAX_ITER.suggestion", "suggestion", value=1),
    Row("STAGE_NOT_FINITE.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("arithmetic: names the two levers that change what a stage reaches, its "
                  "free set and its start, and picks neither; under solver='trf' alone, "
                  "states the one difference between the drivers that bears on it, the LM "
                  "driver's Gaussian and Lorentzian width floors "
                  "(gaussian_width_inequalities, lorentzian_width_inequalities) that TRF "
                  "has no vocabulary for")),
    Row("STAGE_PATH_NOT_FREE.suggestion", "suggestion", value=3),
    Row("STAGE_PATH_UNKNOWN.suggestion", "suggestion", tier=1, ambiguity=1, value=3,
        evidence=("arithmetic: names the current spelling, the declaration, or the table "
                  "that lists every path")),
    Row("STAGE_SLOW_DESCENT.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("arithmetic: points at the findings that name a shallow direction, "
                  "HIGH_CORRELATION and a bound hit, and defers the remedy to their own "
                  "suggestions; picks no lever and claims no outcome, as "
                  "STAGE_NOT_FINITE.suggestion")),
    Row("STAGE_WINDOWS_STALE.suggestion", "suggestion", value=1, tier=3, ambiguity=3,
        evidence=("WP-2045's re-solve from the runaway went from axial_sl 558 to 4114, "
                  "behind the warning against polishing; both runaway steps were the "
                  "stage's first accepted step from its start (WP-2047 probe 2), behind "
                  "naming the start; no start was varied, so the remedy is unmeasured"),
        grounds=("The start is the one lever the caller holds that the measured steps "
                 "depend on; the remedies that removed the runaway (WP-2045's tolerance "
                 "schedule, WP-2047's per-evaluation windows) are the package's."),
        approved="2026-10-25"),
    Row("STEPHENS_STRAIN_NOT_POSITIVE.suggestion", "suggestion", value=1),
    Row("STRAIN_UNUSUALLY_LARGE.suggestion", "suggestion", value=1),
    Row("TEXTURE_NOT_POSITIVE.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("arithmetic: names a lower order, held top terms, or the LM driver; picks "
                  "none")),
    Row("TOF_CHANNEL_WIDTH_APPLIED.suggestion", "suggestion", tier=1, ambiguity=1, value=2,
        evidence=("arithmetic: names the declaration that removes the factor "
                  "(intensity_basis='density') and what a doubled one does (W varying across "
                  "the window, applied twice, is a slope a displacement parameter absorbs the "
                  "other way; W equal in every channel is a scale the phase scale absorbs); "
                  "moves nothing")),
    Row("TOPAS_BLOCK_SKIPPED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=('read topas.py:3814: names the missing keywords to add to the block '
                  '(_skipped_wants)')),
    Row("TOPAS_CELL_COUPLING_DROPPED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("read topas.py:3717: 'Tie <key> to <source> on the refinement before you fit', "
                  'the restoring call with the two names')),
    Row("TOPAS_FEATURES_NOT_IMPORTED.suggestion", "suggestion", tier=1, ambiguity=1, value=2,
        evidence=('read the two sites (topas.py:3732, :3743): point to model.coverage and, for '
                  'an unread call, check the name for a misspelling')),
    Row("TOPAS_FEATURE_REFUSED.suggestion", "suggestion", tier=1, ambiguity=1, value=2,
        evidence=('read the two sites (topas.py:3752, :3761): point to model.phases and '
                  'model.time_of_flight for what the file states')),
    Row("TOPAS_FIELD_NOT_WRITTEN.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("read topas.py:5329: 'State them in TOPAS before you compare results', the "
                  "writer's omission remedy")),
    Row("TOPAS_MAGNETIC_GROUP_READ.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=('read topas.py:4102: pass to_structure(magnetic_symmetry=...) with an operator '
                  'list if the file uses another setting; the argument that overrides the '
                  'reading')),
    Row("TOPAS_MAGNETIC_PART_MERGED.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("read topas.py:4607: 'Refine the merged phase as one'; names what the merge "
                  'did')),
    Row("TOPAS_MOMENT_CONVENTION.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("read topas.py:4113: check the stored components against the file's "
                  'MM_CrystalAxis_Display values; the measured reference, ranks nothing')),
    Row("TOPAS_MOMENT_G_HELD.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("read topas.py:4132: 'Set Atom.moment.g on the built structure to try another "
                  "value', the field that holds g")),
    Row("TOPAS_PHASE_TERM_READ.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence=("read topas.py:4621: 'If the name is the file's own and means something else, "
                  "set the phase term back on the built Structure'; names the escape from the "
                  'convention, ranks nothing')),
    Row("TOPAS_TOF_FLAG_HELD.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=("read io/projects/topas_tof.py to_tof_refinement: names the call that "
                  "frees the held coefficients (Refinement.set_vary) and says what that "
                  "refines against the file: a larger space where the coefficients "
                  "outnumber the file's refined names, the same size in other parameters "
                  "otherwise; ranks nothing")),
    Row("VARIABLE_NOT_FREED.suggestion", "suggestion", tier=1, ambiguity=3, value=2,
        evidence=("arithmetic: names the stage turn_on that frees the variable, the only "
                  "route a plan has, and picks nothing: holding it may be the caller's "
                  "intent")),
    Row("WAVELENGTH_CALIBRATION.suggestion", "suggestion", tier=1, ambiguity=3, value=1,
        evidence="arithmetic: points at the instrument's own record; picks no verdict"),
    Row("INSTRUMENT_WIDTH_HELD.suggestion", "suggestion", tier=2, ambiguity=1, value=1,
        evidence=("practice: every program that separates instrument from specimen "
                  "broadening fixes the instrument from a standard (FullProf's resolution "
                  "file, BGMN's ray tracing, RIETAN-FP's advised protocol, GSAS-II's "
                  "defaults; docs/practice.md § Instrument and specimen widths refined "
                  "together); names rietx's route for it, lab_calibrate, "
                  "load_instrument_profile and a sample-only plan")),
    Row("rietx.crystallography.scattering.written_neutral_diagnostics.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=('arithmetic: names the one step in the target program that refines the ion, '
                  'respelling the site there by hand, and the code a rietx fit gives instead '
                  '(scattering.py:375-378)')),
    Row("rietx.crystallography.symmetry.rhombohedral_restated_diagnostic.suggestion", "suggestion", tier=1, ambiguity=1, value=1,
        evidence=('arithmetic: tells the reader to free in the target program the hexagonal '
                  'parameters they mean to refine, which the writer held (symmetry.py:205-206)')),
    Row("rietx.refine._dedup_high_correlations.suggestion", "suggestion", value=1),
    Row("rietx.schemas.results._cap_one_code.suggestion", "suggestion", tier=1, ambiguity=1,
        value=1,
        evidence=("arithmetic: names result.diagnostics, the stored list that keeps every "
                  "row the printed view left out (schemas/results.py _cap_one_code; "
                  "tests/test_high_correlation_dedup.py)")),
)

#: The names allowed at ``unaudited``, sorted.  Written once at the open
#: (2026-10-19); it shrinks as rows are audited.
UNAUDITED_BASELINE: tuple[str, ...] = (
    "ABSORPTION_PLATE_THICKNESS",
    "ABSORPTION_THICKNESS_MATTERS",
    "ABSORPTION_THICKNESS_MATTERS.suggestion",
    "AIR_SCATTER_UNDECLARED",
    "AIR_SCATTER_UNDECLARED.suggestion",
    "BACKGROUND_ABSORPTION",
    "BACKGROUND_ABSORPTION.suggestion",
    "BISO_UNUSUALLY_LARGE",
    "BISO_UNUSUALLY_LARGE.suggestion",
    "CONSTRAINT_ACTIVE.suggestion",
    "COVARIANCE_UNAVAILABLE.suggestion",
    "DATA_SUPPORT_LOW",
    "DATA_SUPPORT_LOW.suggestion",
    "DISPERSION_NEGLECTED",
    "DISPERSION_NEGLECTED.suggestion",
    "EXTINCTION_CONDITIONS_PARTIAL",
    "EXTINCTION_CONDITIONS_PARTIAL.suggestion",
    "EXTINCTION_FORBIDDEN_INTENSITY",
    "EXTINCTION_FORBIDDEN_INTENSITY.suggestion",
    "EXTINCTION_GROUPS_NOT_SEPARABLE",
    "EXTINCTION_GROUPS_NOT_SEPARABLE.suggestion",
    "EXTINCTION_PRIOR_APPLIED",
    "EXTINCTION_PRIOR_APPLIED.suggestion",
    "EXTINCTION_SCREEN_FAILED",
    "EXTINCTION_SCREEN_FAILED.suggestion",
    "EXTINCTION_SYMBOL_AMBIGUOUS",
    "EXTINCTION_SYMBOL_AMBIGUOUS.suggestion",
    "EXTRA_PEAK_ON_REFLECTION",
    "EXTRA_PEAK_ON_REFLECTION.suggestion",
    "FLOOR_HIT.suggestion",
    "FROZEN_COMPILE_STALE",
    "HARMONIC_ABSENT",
    "HARMONIC_ABSENT.suggestion",
    "HARMONIC_FRACTION",
    "HARMONIC_FRACTION.suggestion",
    "HARMONIC_HELD.suggestion",
    "HIGH_CORRELATION",
    "HIGH_CORRELATION.suggestion",
    "HUMP_TOO_NARROW",
    "HUMP_TOO_NARROW.suggestion",
    "INDEX_ABSTAINED",
    "INDEX_ABSTAINED.suggestion",
    "INDEX_BRAVAIS_AMBIGUOUS",
    "INDEX_BRAVAIS_AMBIGUOUS.suggestion",
    "INDEX_BUDGET_EXHAUSTED",
    "INDEX_BUDGET_EXHAUSTED.suggestion",
    "INDEX_CANDIDATES_TRUNCATED",
    "INDEX_CANDIDATES_TRUNCATED.suggestion",
    "INDEX_CELL_SYSTEMATIC_UNQUANTIFIED",
    "INDEX_CELL_SYSTEMATIC_UNQUANTIFIED.suggestion",
    "INDEX_DATA_INSUFFICIENT",
    "INDEX_DATA_INSUFFICIENT.suggestion",
    "INDEX_DOMINANT_ZONE",
    "INDEX_DOMINANT_ZONE.suggestion",
    "INDEX_GEOMETRIC_AMBIGUITY",
    "INDEX_GEOMETRIC_AMBIGUITY.suggestion",
    "INDEX_IMPURITY_LINES",
    "INDEX_IMPURITY_LINES.suggestion",
    "INDEX_INLIER_RETRY",
    "INDEX_INLIER_RETRY.suggestion",
    "INDEX_MULTIPLE_SOLUTIONS",
    "INDEX_MULTIPLE_SOLUTIONS.suggestion",
    "INDEX_NOT_VALIDATED",
    "INDEX_NOT_VALIDATED.suggestion",
    "INDEX_PANEL_REDUCED",
    "INDEX_PANEL_REDUCED.suggestion",
    "INDEX_PREDICTED_BUT_ABSENT.suggestion",
    "INDEX_PRIOR_USED",
    "INDEX_PRIOR_USED.suggestion",
    "INDEX_SEARCH_INCOMPLETE",
    "INDEX_SEARCH_INCOMPLETE.suggestion",
    "INDEX_SHIFT_ALLOWANCE",
    "INDEX_SHIFT_ALLOWANCE.suggestion",
    "INDEX_SHIFT_DETECTED",
    "INDEX_SHIFT_DETECTED.suggestion",
    "INDEX_SHIFT_FROM_PAIRS",
    "INDEX_SHIFT_FROM_PAIRS.suggestion",
    "INDEX_SHIFT_MODEL_AMBIGUOUS",
    "INDEX_SHIFT_MODEL_AMBIGUOUS.suggestion",
    "INDEX_SINGLE_ENGINE",
    "INDEX_SINGLE_ENGINE.suggestion",
    "INDEX_SUPERCELL_REFUTED.suggestion",
    "INDEX_SYSTEMS_NOT_COVERED",
    "INDEX_SYSTEMS_NOT_COVERED.suggestion",
    "INDEX_VALIDATION_FAILED",
    "INDEX_VALIDATION_FAILED.suggestion",
    "LAUE_CLASS_NOT_SEPARABLE",
    "LAUE_CLASS_NOT_SEPARABLE.suggestion",
    "LEBAIL_ALTERNATION_STOPPED",
    "LEBAIL_ALTERNATION_STOPPED.suggestion",
    "LOW_ANGLE_UNMODELLED",
    "LOW_ANGLE_UNMODELLED.suggestion",
    "MAGNETIC_WIDTH_MOVED_MOMENT",
    "MAGNETIC_WIDTH_MOVED_MOMENT.suggestion",
    "MAGNETIC_WIDTH_UNMEASURED",
    "MAGNETIC_WIDTH_UNMEASURED.suggestion",
    "MAGNETIC_WIDTH_UNMODELLED",
    "MAGNETIC_WIDTH_UNMODELLED.suggestion",
    "MODEL_FAR_FROM_DATA",
    "MODEL_FAR_FROM_DATA.suggestion",
    "MOMENT_PAIR_DEGENERATE",
    "NEUTRON_RESONANT_ABSORBER",
    "NEUTRON_RESONANT_ABSORBER.suggestion",
    "PATTERN_DEAD_CHANNELS",
    "PATTERN_DEAD_CHANNELS.suggestion",
    "PATTERN_UNDERSAMPLED",
    "PATTERN_UNDERSAMPLED.suggestion",
    "PAWLEY_OVERLAP_UNRESOLVED",
    "PAWLEY_OVERLAP_UNRESOLVED.suggestion",
    "PEAK_ASYMMETRY_UNMODELLED",
    "PEAK_ASYMMETRY_UNMODELLED.suggestion",
    "PEAK_AXIAL_TAIL",
    "PEAK_AXIAL_TAIL.suggestion",
    "PEAK_CONTAMINATION_LINE",
    "PEAK_CONTAMINATION_LINE.suggestion",
    "PEAK_EXPECTED_FALSE_LINES",
    "PEAK_EXPECTED_FALSE_LINES.suggestion",
    "PEAK_KALPHA2_ALIAS",
    "PEAK_KALPHA2_ALIAS.suggestion",
    "PEAK_KALPHA2_RESIDUAL",
    "PEAK_KALPHA2_RESIDUAL.suggestion",
    "PEAK_LIST_TOO_SHORT",
    "PEAK_LIST_TOO_SHORT.suggestion",
    "PEAK_NOT_SEPARABLE",
    "PEAK_NOT_SEPARABLE.suggestion",
    "PEAK_POSITION_PRECISION",
    "PEAK_POSITION_PRECISION.suggestion",
    "PEAK_SHOULDER_SEEDED",
    "PEAK_SHOULDER_SEEDED.suggestion",
    "PEAK_SIGMA_ASSUMED",
    "PEAK_SIGMA_ASSUMED.suggestion",
    "PEAK_UNRESOLVED_SHOULDER",
    "PEAK_UNRESOLVED_SHOULDER.suggestion",
    "PEAK_UNRESOLVED_SPLIT",
    "PEAK_UNRESOLVED_SPLIT.suggestion",
    "PEAK_WIDTH_CAPPED",
    "PEAK_WIDTH_CAPPED.suggestion",
    "PEAK_WIDTH_LAW_MISMATCH",
    "PEAK_WIDTH_LAW_MISMATCH.suggestion",
    "PHASE_UNCONSTRAINED",
    "PHASE_UNCONSTRAINED.suggestion",
    "RESOLUTION_NOT_POSITIVE.suggestion",
    "RESOLUTION_UNCONSTRAINED",
    "RESOLUTION_UNCONSTRAINED.suggestion",
    "RESTRAINT_TENSION",
    "RESTRAINT_TENSION.suggestion",
    "RIGID_BODY_MISFIT",
    "RIGID_BODY_MISFIT.suggestion",
    "ROUGHNESS_ABSORPTION",
    "ROUGHNESS_ABSORPTION.suggestion",
    "ROUGHNESS_OUTSIDE_REGIME",
    "ROUGHNESS_OUTSIDE_REGIME.suggestion",
    "ROUGHNESS_UNCONSTRAINED",
    "ROUGHNESS_UNCONSTRAINED.suggestion",
    "SIZE_UNUSUALLY_SMALL",
    "SIZE_UNUSUALLY_SMALL.suggestion",
    "SPACE_GROUP_SETTING_ASSUMED",
    "SPECIES_FALLBACK_NEUTRAL",
    "SPECIES_FALLBACK_NEUTRAL.suggestion",
    "STAGE_FREES_MAGNETIC_WIDTH_WITH_MOMENT",
    "STAGE_FREES_MAGNETIC_WIDTH_WITH_MOMENT.suggestion",
    "STAGE_MAX_ITER.suggestion",
    "STAGE_PATH_NOT_FREE.suggestion",
    "STEPHENS_STRAIN_NOT_POSITIVE.suggestion",
    "STRAIN_UNUSUALLY_LARGE",
    "STRAIN_UNUSUALLY_LARGE.suggestion",
    "rietx.background.diagnostics.COVERAGE_INFLATION_THRESHOLD",
    "rietx.background.diagnostics.COVERAGE_SMOOTH_DEG",
    "rietx.background.diagnostics.CUTOFF_FRACTION",
    "rietx.background.diagnostics.CUTOFF_INTERIOR_FRACTION",
    "rietx.background.diagnostics.CUTOFF_MIN_DEG",
    "rietx.background.diagnostics.CUTOFF_ONSET_FRACTION",
    "rietx.background.diagnostics.CUTOFF_PLATEAU_DEG",
    "rietx.background.diagnostics.CUTOFF_SMOOTH_DEG",
    "rietx.background.diagnostics.DEAD_LEVEL_FRACTION",
    "rietx.background.diagnostics.DEAD_LEVEL_WINDOW_DEG",
    "rietx.background.diagnostics.DEAD_WEIGHT_RATIO_MIN",
    "rietx.background.diagnostics.GHOST_ESD_MAX_DEG",
    "rietx.background.diagnostics.GHOST_MATCH_K",
    "rietx.background.diagnostics.GHOST_MIN_PARENTS",
    "rietx.background.diagnostics.GHOST_N_PARENTS",
    "rietx.background.diagnostics.GHOST_RATIO_RANGE",
    "rietx.background.diagnostics.GHOST_RATIO_TOL",
    "rietx.background.diagnostics.GHOST_TOL_DEG",
    "rietx.background.diagnostics.SAMPLING_HEIGHT_FRACTION",
    "rietx.background.diagnostics.SAMPLING_PROMINENCE_SIGMA",
    "rietx.background.diagnostics._ANODE_MATCH_TOL",
    "rietx.background.diagnostics._DEAD_INTERVAL_DECIMALS",
    "rietx.background.diagnostics._DEAD_REPAIR_PASSES",
    "rietx.crystallography.cif.CIF_STATED_MULTIPLICITY_SNAP_TOL",
    "rietx.crystallography.cif.DUPLICATE_U_TOLERANCE",
    "rietx.crystallography.cif.OCCUPANCY_TOLERANCE",
    "rietx.crystallography.dispersion.LINE_DISPERSION_TOL",
    "rietx.crystallography.dispersion.NEAR_EDGE_EV",
    "rietx.crystallography.magcif.MOMENT_FORM_AGREEMENT_MU_B",
    "rietx.crystallography.magnetic.isotropy.CROSS_IRREP_DRAWS",
    "rietx.crystallography.magnetic.isotropy.DEFAULT_CELL_SCALE",
    "rietx.crystallography.magnetic.isotropy.DUAL_AFTER_RESTART",
    "rietx.crystallography.magnetic.isotropy.INTENSITY_RTOL",
    "rietx.crystallography.magnetic.isotropy.TRANSFER_FLOAT_STACK",
    "rietx.crystallography.magnetic.isotropy.WITHIN_IRREP_DRAWS",
    "rietx.crystallography.magnetic.isotropy._CLOSURE_LIMIT",
    "rietx.crystallography.magnetic.isotropy._SPAN_GAP",
    "rietx.crystallography.magnetic.scattering.INVARIANCE_MOMENT_TOL",
    "rietx.crystallography.magnetic.scattering.INVARIANCE_POS_TOL",
    "rietx.crystallography.magnetic.scattering.METRIC_TOL",
    "rietx.crystallography.magnetic.supercell.CHILD_SITE_TOL",
    "rietx.crystallography.representation.distortion._PROBE_AMPLITUDE",
    "rietx.crystallography.representation.distortion._PROBE_SYMPREC",
    "rietx.crystallography.representation.distortion._RANK_TOL",
    "rietx.crystallography.representation.irreps.K_FLOAT_TOL",
    "rietx.crystallography.representation.irreps._SEEDS",
    "rietx.crystallography.representation.modes.MODE_ATOL",
    "rietx.crystallography.representation.modes.POSITION_ATOL",
    "rietx.crystallography.representation.order_parameter.ISOTROPY_ATOL",
    "rietx.crystallography.spherical_harmonics._TOL",
    "rietx.crystallography.symmetry.SITE_TOL",
    "rietx.crystallography.symmetry._SNAP_MESSAGE_SITES",
    "rietx.gui.imports.MAX_UPLOAD_BYTES",
    "rietx.gui.imports.PREVIEW_POINTS",
    "rietx.gui.symmetry.LETTER_CACHE",
    "rietx.gui.symmetry.ORBIT_COLLISION_TOL",
    "rietx.gui.symmetry.POSITION_TOL",
    "rietx.indexing.ambiguity.AMBIGUITY_DISCREPANCY_SLACK",
    "rietx.indexing.ambiguity.AMBIGUITY_EXTEND_FACTOR",
    "rietx.indexing.ambiguity.MAX_AMBIGUITY_INDEX",
    "rietx.indexing.ambiguity.MAX_DISCRIMINATING",
    "rietx.indexing.ambiguity.SUPERCELL_CHANCE_ALPHA",
    "rietx.indexing.ambiguity.UNCANCELLABLE_METRIC_RTOL",
    "rietx.indexing.ambiguity._DERIVATIVE_VOLUME_RTOL",
    "rietx.indexing.consensus.CONSENSUS_CHECK_TOP",
    "rietx.indexing.diagnostics.BRAGG_BRENTANO_CELL_PPM",
    "rietx.indexing.diagnostics.WIDTH_MISMATCH_RATIO",
    "rietx.indexing.dichotomy.ACCEPT_SPACING_FRAC",
    "rietx.indexing.dichotomy.ANGLE_STEP_DEG",
    "rietx.indexing.dichotomy.ANNEAL_FACTOR",
    "rietx.indexing.dichotomy.AXIS_STEP",
    "rietx.indexing.dichotomy.DEDUP_EVERY",
    "rietx.indexing.dichotomy.MAX_ANGLE_COSINE",
    "rietx.indexing.dichotomy.MAX_ASSIGN_PASSES",
    "rietx.indexing.dichotomy.MAX_DEPTH",
    "rietx.indexing.dichotomy.MAX_GRID_CELLS",
    "rietx.indexing.dichotomy.MAX_TRIAL_HKL",
    "rietx.indexing.dichotomy._SAME_BOX_RTOL",
    "rietx.indexing.engines.ANCHOR_LINES",
    "rietx.indexing.engines.CEILING_GRANULARITY_SECONDS",
    "rietx.indexing.engines.DEDUP_STACK_FIRST",
    "rietx.indexing.engines.DEDUP_VOLUME_RTOL",
    "rietx.indexing.engines.DEFAULT_BUDGET_SECONDS",
    "rietx.indexing.engines.DEFAULT_MAX_CANDIDATES",
    "rietx.indexing.engines.DEFAULT_MAX_D_AXIS",
    "rietx.indexing.engines.DEFAULT_MIN_D_AXIS",
    "rietx.indexing.engines.DEFAULT_MIN_VOLUME",
    "rietx.indexing.engines.DEFAULT_N_UNINDEXED",
    "rietx.indexing.engines.DEFAULT_SEARCH_LINES",
    "rietx.indexing.engines.DEFAULT_UNKNOWN_SHIFT_DEG",
    "rietx.indexing.engines.DEFAULT_VOLUME_CEILING",
    "rietx.indexing.engines.ENGINE_POOL_MULTIPLE",
    "rietx.indexing.engines.INLIER_DOF_MARGIN",
    "rietx.indexing.engines.INLIER_FRACTION",
    "rietx.indexing.engines.MAX_PREDICTED_REFLECTIONS",
    "rietx.indexing.engines.MEASURED_TYPICAL_SECONDS",
    "rietx.indexing.engines.MEASURED_VALIDATION_SECONDS",
    "rietx.indexing.engines.MIN_AGREEMENT",
    "rietx.indexing.engines.PROVISIONAL_STREAM_TOP",
    "rietx.indexing.engines.QUICK_TOTAL_BUDGET_SECONDS",
    "rietx.indexing.engines.SAME_SOLUTION_RTOL",
    "rietx.indexing.engines.SEARCH_POOL_MULTIPLE",
    "rietx.indexing.engines.SearchSpec:budget_seconds",
    "rietx.indexing.engines.SearchSpec:centrings",
    "rietx.indexing.engines.SearchSpec:k_sigma",
    "rietx.indexing.engines.SearchSpec:max_candidates",
    "rietx.indexing.engines.SearchSpec:max_d_axis",
    "rietx.indexing.engines.SearchSpec:max_volume",
    "rietx.indexing.engines.SearchSpec:min_d_axis",
    "rietx.indexing.engines.SearchSpec:min_volume",
    "rietx.indexing.engines.SearchSpec:n_search_lines",
    "rietx.indexing.engines.SearchSpec:n_unindexed",
    "rietx.indexing.engines.SearchSpec:prior_cells",
    "rietx.indexing.engines.SearchSpec:prior_spacegroups",
    "rietx.indexing.engines.SearchSpec:seed",
    "rietx.indexing.engines.SearchSpec:shift_allowance_deg",
    "rietx.indexing.engines.SearchSpec:shift_template",
    "rietx.indexing.engines.SearchSpec:systems",
    "rietx.indexing.engines.SearchSpec:total_budget_seconds",
    "rietx.indexing.engines.WIDTH_ALLOWANCE_FWHM",
    "rietx.indexing.engines.WIDTH_ALLOWANCE_QUANTILE",
    "rietx.indexing.engines._INDEX_MARGIN",
    "rietx.indexing.engines._INDEX_MAX_CONDITION",
    "rietx.indexing.engines._INDEX_MAX_SHARE",
    "rietx.indexing.engines._INDEX_MIN_DEFECT",
    "rietx.indexing.engines._INDEX_MIN_ROWS",
    "rietx.indexing.extinction.DECISIVE_DELTA_BIC",
    "rietx.indexing.extinction._MODULI",
    "rietx.indexing.fom.FOM_N",
    "rietx.indexing.fom.LINE_COINCIDENCE_RTOL",
    "rietx.indexing.fom.MATCH_SIGMA",
    "rietx.indexing.fom._AGGREGATE_FLOOR_RTOL",
    "rietx.indexing.fom._BOUNDARY_RTOL",
    "rietx.indexing.peakfit._H_POS",
    "rietx.indexing.peakfit._H_WIDTH",
    "rietx.indexing.peakfit._SEED_GAUSS_FRACTION",
    "rietx.indexing.peakfit._SPARROW_DIP_MIN",
    "rietx.indexing.peaks.MIN_GROUP_POINTS",
    "rietx.indexing.peaks.TRIAL_GAP_STEPS",
    "rietx.indexing.peaks._LN2_8",
    "rietx.indexing.priors.CLASSIFY_ATOL_DEG",
    "rietx.indexing.priors.CLASSIFY_RTOL",
    "rietx.indexing.priors.MAX_PRIOR_INDEX",
    "rietx.indexing.priors.MAX_PRIOR_PASSES",
    "rietx.indexing.priors.PRIOR_DRIFT_MAX",
    "rietx.indexing.qspace._VOIGT_OF_AF",
    "rietx.indexing.quality.VOLUME_ENVELOPE_SLACK",
    "rietx.indexing.reduce.BRAVAIS_OBLIQUITIES",
    "rietx.indexing.reduce.BRAVAIS_SYMPREC_SIGMAS",
    "rietx.indexing.reduce.CELL_EQUALITY_CHI2",
    "rietx.indexing.reduce.CELL_EQUALITY_RELATIVE",
    "rietx.indexing.reduce.CELL_PINV_RCOND",
    "rietx.indexing.reduce.SELLING_GATE_RELATIVE",
    "rietx.indexing.reduce.SELLING_GATE_SIGMAS",
    "rietx.indexing.reduce._SELLING_DEPTH",
    "rietx.indexing.reduce._SELLING_STEPS",
    "rietx.indexing.reduce._SETTING_STEPS",
    "rietx.indexing.reduce._SETTING_TIE",
    "rietx.indexing.svd.ANGLE_HI",
    "rietx.indexing.svd.ANGLE_LO",
    "rietx.indexing.svd.IMPURITY_CUT_DEG",
    "rietx.indexing.svd.KAPPA_PROBES",
    "rietx.indexing.svd.KAPPA_VOLUME",
    "rietx.indexing.svd.MAX_BOX_INDEX",
    "rietx.indexing.svd.MAX_ITERATIONS",
    "rietx.indexing.svd.NC_NO_HI",
    "rietx.indexing.svd.NC_NO_LO",
    "rietx.indexing.svd.TRIM_RETRY",
    "rietx.indexing.svd.VOLUME_LADDER_RATIO",
    "rietx.indexing.svd.WEIGHT_EXPONENT",
    "rietx.indexing.svd.ZERO_ERROR_LIMIT_DEG",
    "rietx.indexing.trial_error.BASE_INDEX_MAX",
    "rietx.indexing.trial_error.BASE_POOL_MIN",
    "rietx.indexing.trial_error.DOMINANT_ZONE_MAX_DOF",
    "rietx.indexing.trial_error.DOMINANT_ZONE_PROBE_LADDER",
    "rietx.indexing.trial_error.DOMINANT_ZONE_PROBE_SECONDS",
    "rietx.indexing.trial_error.MAX_ASSIGN_PER_BASE",
    "rietx.indexing.trial_error.SOLVE_CHUNK",
    "rietx.indexing.workflow.ABSENT_SIGMA",
    "rietx.indexing.workflow.ABSENT_WINDOW_FWHM",
    "rietx.indexing.workflow.VALIDATION_METRIC_REL",
    "rietx.indexing.workflow.VALIDATION_SLACK_BOUNDS_DEG",
    "rietx.indexing.workflow.index_pattern:cancel",
    "rietx.indexing.workflow.index_pattern:check_top",
    "rietx.indexing.workflow.index_pattern:data",
    "rietx.indexing.workflow.index_pattern:engines",
    "rietx.indexing.workflow.index_pattern:events",
    "rietx.indexing.workflow.index_pattern:instrument",
    "rietx.indexing.workflow.index_pattern:peaks",
    "rietx.indexing.workflow.index_pattern:preset",
    "rietx.indexing.workflow.index_pattern:quality",
    "rietx.indexing.workflow.index_pattern:shift_from_pairs",
    "rietx.indexing.workflow.index_pattern:spec",
    "rietx.indexing.workflow.index_pattern:temperature",
    "rietx.indexing.workflow.index_pattern:two_theta_limits",
    "rietx.indexing.workflow.index_pattern:validate",
    "rietx.io.formats.base.HEAD_BYTES",
    "rietx.io.formats.base.INTEGRAL_TOL",
    "rietx.io.formats.dif._MIN_ROWS",
    "rietx.io.formats.peaklist._MIN_ROWS",
    "rietx.io.projects.fullprof._CELL_TIE_MULTIPLIER_TOL",
    "rietx.io.projects.fullprof._DISPERSION_ATOL_E",
    "rietx.io.projects.fullprof._MAGNETIC_MATCH_ATOL",
    "rietx.io.projects.fullprof._OCCUPANCY_RTOL",
    "rietx.io.projects.fullprof._RHOMBOHEDRAL_ANGLE_ATOL",
    "rietx.io.projects.fullprof._RHOMBOHEDRAL_LENGTH_RTOL",
    "rietx.io.projects.fullprof._USER_B_ATOL_FM",
    "rietx.io.projects.topas_input.CALC_POINTS_PER_FWHM",
    "rietx.io.projects.topas_input.DEFAULT_RADIUS_MM",
    "rietx.optimize.identifiability.EXCHANGE_MIN_LOADING",
    "rietx.optimize.identifiability.SOFT_MODES_K",
    "rietx.optimize.identifiability.SOFT_MODE_MIN_LOADING",
    "rietx.optimize.identifiability.TOP_CORRELATIONS_K",
    "rietx.refine.AIR_SCATTER_UNDECLARED_FRACTION",
    "rietx.refine.AIR_SCATTER_UNDECLARED_SCORE",
    "rietx.refine.DISPERSION_NEGLECT_FRAC",
    "rietx.refine.DISPERSION_NEGLECT_SEVERE",
    "rietx.refine.FLAT_PLATE_BIAS_MIN",
    "rietx.refine.FROZEN_COMPILE_CHI2_REL",
    "rietx.refine.HARMONIC_ABSENT_FRAC",
    "rietx.refine.HARMONIC_IMPLAUSIBLE_FRAC",
    "rietx.refine.LOW_ANGLE_MIN_CHANNELS",
    "rietx.refine.LOW_ANGLE_UNMODELLED_RATIO",
    "rietx.refine.MAGNETIC_TICK_PURITY",
    "rietx.refine.PAWLEY_UNRESOLVED_REL",
    "rietx.refine.RESONANT_ABSORBER_SEVERE_BARN",
    "rietx.refine.RESTRAINT_TENSION_SIGMA",
    "rietx.refine.ROUGHNESS_MIN_DEPRESSION",
    "rietx.refine.Refinement.run_stage:correlation_guard",
    "rietx.refine.SIZE_FLAG_SIZE_A",
    "rietx.refine.STRAIN_FLAG_WIDTH",
    "rietx.refine._CENTROID_SITES_NAMED",
    "rietx.refine._dedup_high_correlations.suggestion",
    "rietx.report.body_misfit.MISFIT_ALPHA",
    "rietx.report.body_misfit.MISFIT_BIC",
    "rietx.report.layer0.LAYER0_MATCH_TOL_DEG",
    "rietx.report.layer2.BACKGROUND_INCREASE_CAP",
    "rietx.report.layer2.IMPURITY_SIGMA",
    "rietx.report.layer2.TEXTURE_AXIS_AMBIGUITY",
    "rietx.report.magnetic._MAGNETIC_WIDTH_FLOOR_DEG",
    "rietx.report.satellites._FWHM_FALLBACK_DEG",
    "rietx.report.schemas.BACKGROUND_ABSORPTION_NOTABLE",
    "rietx.report.schemas.COLLECT_DATA_CONFIDENCE",
    "rietx.report.schemas.CONTENTS_MAX_TEMPLATE_R2",
    "rietx.report.schemas.CONTENTS_MIN_INTENSITY_SHARE",
    "rietx.report.schemas.CONTENTS_MIN_REGIONS",
    "rietx.report.schemas.CONTENTS_MIN_SIGN_MINORITY",
    "rietx.report.schemas.EXCHANGEABLE_MIN_R2",
    "rietx.report.schemas.EXCHANGE_PARTNER_MIN_SIGNIFICANCE",
    "rietx.report.schemas.IMPURITY_SHIFT_CAP",
    "rietx.report.schemas.LEBAIL_GAP_CYCLES",
    "rietx.report.schemas.LEBAIL_GAP_NOTABLE",
    "rietx.report.schemas.MAGNETIC_WIDTH_MIN_REFLECTIONS",
    "rietx.report.schemas.MAGNETIC_WIDTH_MOMENT_SHIFT_SIGMA",
    "rietx.report.schemas.MAGNETIC_WIDTH_PURITY",
    "rietx.report.schemas.MAGNETIC_WIDTH_SIGMA",
    "rietx.report.schemas.MAGNETIC_WIDTH_TAIL_FWHM",
    "rietx.report.schemas.MATURITY_MAX_RWP",
    "rietx.report.schemas.MATURITY_MIN_EXPLAINED_FRACTION",
    "rietx.report.schemas.MATURITY_MIN_MISFIT_SHARE",
    "rietx.report.schemas.MAX_GRAM_CONDITION",
    "rietx.report.schemas.MIN_COEF_SIGNIFICANCE",
    "rietx.report.schemas.MIN_REGION_CHI2_RED",
    "rietx.report.schemas.MIN_REGION_R2",
    "rietx.report.schemas.MOMENT_PAIR_RHO_MIN",
    "rietx.report.schemas.MOMENT_SUPPORT_SIGMA",
    "rietx.report.schemas.OFF_REGION_CHI2_RED_HIGH",
    "rietx.report.schemas.OFF_REGION_DW_LOW",
    "rietx.report.schemas.REINDEX_MIN_FAR_FRACTION",
    "rietx.report.schemas.REINDEX_MIN_FAR_REGIONS",
    "rietx.report.schemas.RESOLUTION_LIMITED_MIN_FRACTION",
    "rietx.report.schemas.RESOLUTION_LIMITED_MIN_R2",
    "rietx.report.schemas.RESOLUTION_LIMITED_MIN_REGIONS",
    "rietx.report.schemas.RIVAL_DECISIVE_MIN_CHI2_RATIO",
    "rietx.report.schemas.SEPARABILITY_MIN_SS_RATIO",
    "rietx.report.schemas.SHIFT_PAIR_WINDOW_DEG",
    "rietx.report.schemas.SHIFT_TICK_PROXIMITY_FWHM",
    "rietx.report.schemas.SOFT_MODE_NOTABLE_EIGENVALUE",
    "rietx.report.schemas.STRAIN_MAX_GRAM_CONDITION",
    "rietx.report.schemas.STRAIN_MIN_ANISOTROPY",
    "rietx.report.schemas.STRAIN_MIN_R2",
    "rietx.report.schemas.STRAIN_MIN_REFLECTIONS",
    "rietx.report.schemas.TEXTURE_IMPURITY_MARGIN",
    "rietx.report.schemas.TEXTURE_MIN_R2",
    "rietx.report.schemas.TEXTURE_MIN_REFLECTIONS",
    "rietx.report.schemas.TEXTURE_MIN_STRENGTH",
    "rietx.report.schemas.VALIDITY_RADIUS_FWHM",
    "rietx.report.strain._GAUSS_NEWTON_ITERATIONS",
    "rietx.report.strain._QUOTABLE_WEIGHT_FRAC",
    "rietx.report.texture._EQUIV_REF_R",
    "rietx.schemas.indexing.INDEX_MIN_INDEXED_FRACTION",
    "rietx.schemas.indexing.MAX_RELATIVE_SIGMA_Q",
    "rietx.schemas.indexing.MIN_LINES_PER_DOF",
    "rietx.schemas.indexing.PAIR_CLUSTER_HALF_WIDTH_DEG",
    "rietx.schemas.indexing.PAIR_MAX_M",
    "rietx.schemas.indexing.PAIR_MAX_P",
    "rietx.schemas.indexing.PAIR_MIN_CLUSTERED",
    "rietx.schemas.indexing.PAIR_MIN_Z",
    "rietx.schemas.indexing.PAIR_NULL_REPLICATES",
    "rietx.schemas.indexing.PAIR_REFUTE_K_FRACTION",
    "rietx.schemas.indexing.PAIR_WINDOW_DEG",
    "rietx.schemas.indexing.PEAK_ALIAS_RATIO_RANGE",
    "rietx.schemas.indexing.PEAK_ALIAS_TOL_FWHM_FRAC",
    "rietx.schemas.indexing.PEAK_ASSUMED_ESD_DEG",
    "rietx.schemas.indexing.PEAK_ASYMMETRY_MIN_SIGMA",
    "rietx.schemas.indexing.PEAK_AXIAL_TAIL_MAX_FWHM",
    "rietx.schemas.indexing.PEAK_DETECT_SEPARATION_FWHM_FRAC",
    "rietx.schemas.indexing.PEAK_FDR_Q",
    "rietx.schemas.indexing.PEAK_KEEP_COMPONENT_MIN_DELTA_BIC",
    "rietx.schemas.indexing.PEAK_MAX_RESEED_PASSES",
    "rietx.schemas.indexing.PEAK_MIN_HEIGHT_SIGMA",
    "rietx.schemas.indexing.PEAK_MIN_PROMINENCE_SIGMA",
    "rietx.schemas.indexing.PEAK_MIN_USABLE_LINES",
    "rietx.schemas.indexing.PEAK_NO_INTENSITY_SIGMA",
    "rietx.schemas.indexing.PEAK_POSITION_BOUND_FWHM",
    "rietx.schemas.indexing.PEAK_POSITION_ESD_MAX_DEG",
    "rietx.schemas.indexing.PEAK_REFUTED_SIGMA",
    "rietx.schemas.indexing.PEAK_SATELLITE_MAX_RATIO",
    "rietx.schemas.indexing.PEAK_SATELLITE_NEAR_FWHM",
    "rietx.schemas.indexing.PEAK_SHOULDER_MIN_SIGMA",
    "rietx.schemas.indexing.PEAK_WIDTH_BOUND_FACTORS",
    "rietx.schemas.indexing.PEAK_WIDTH_CENSUS_N",
    "rietx.schemas.indexing.PEAK_WIDTH_SCALE_BOUNDS",
    "rietx.schemas.indexing.PEAK_WINDOW_FWHM_MULT",
    "rietx.schemas.indexing.SHIFT_ALLOWANCE_K_ESD",
    "rietx.schemas.indexing.SMITH_VOLUME_C1",
    "rietx.schemas.indexing.SMITH_VOLUME_C2",
    "rietx.schemas.plan.CORRELATION_GUARD",
    "rietx.schemas.plan.PlanSpec:correlation_guard",
    "rietx.schemas.suggest.SUGGEST_ABSORPTION_MAX",
    "rietx.schemas.suggest.SUGGEST_GROUP_R2",
    "rietx.schemas.suggest.SUGGEST_MIN_GAIN",
    "rietx.solve.cost.NAMED_REFLECTIONS",
    "rietx.solve.cost.NUISANCE_RCOND",
    "rietx.strategy.magnetic.SOLVE_D_MIN",
    "rietx.strategy.staged.BACKGROUND_ABSORPTION_GUARD",
    "rietx.strategy.staged.HUMP_MIN_WIDTH_MULT",
    "rietx.strategy.staged.ROUGHNESS_ABSORPTION_GUARD",
    "rietx.strategy.suggest.SUGGEST_SEED_ROUGHNESS",
)

#: The code rows still without a response, sorted.  Written once when the
#: column opened (WP-2037, 2026-10-24); it shrinks as WPs 2004-2007 give each
#: code its response, so a code new to the table enters with one.
RESPONSE_BASELINE: tuple[str, ...] = (
    "ABSORPTION_ESTIMATE_UNAVAILABLE",
    "ABSORPTION_MU_R_OUT_OF_RANGE",
    "ABSORPTION_PLATE_THICKNESS",
    "ABSORPTION_THICKNESS_MATTERS",
    "ADP_NOT_POSITIVE_DEFINITE",
    "AIR_SCATTER_UNDECLARED",
    "BACKGROUND_ABSORPTION",
    "BISO_NEGATIVE",
    "BISO_UNUSUALLY_LARGE",
    "BOUND_HIT",
    "BRINDLEY_OUTSIDE_REGIME",
    "CELL_RUNAWAY",
    "CIF_CELL_ANGLE_CORRECTED",
    "CIF_MAGNETIC_NUMBER_MISMATCH",
    "CIF_MAGNETIC_SYMMFORM",
    "COVARIANCE_DIRECTION_DISCARDED",
    "COVARIANCE_UNAVAILABLE",
    "DATA_SUPPORT_LOW",
    "DECLARED_RANGE_NOT_RESTORED",
    "DECLARED_RANGE_RESTORED",
    "DISPERSION_NEGLECTED",
    "EXTINCTION_CONDITIONS_PARTIAL",
    "EXTINCTION_FORBIDDEN_INTENSITY",
    "EXTINCTION_GROUPS_NOT_SEPARABLE",
    "EXTINCTION_PRIOR_APPLIED",
    "EXTINCTION_SCREEN_FAILED",
    "EXTINCTION_SYMBOL_AMBIGUOUS",
    "EXTRA_PEAK_NO_INTENSITY",
    "EXTRA_PEAK_ON_REFLECTION",
    "FLAT_DIRECTION",
    "FLAT_DIRECTION_OMITTED",
    "FROZEN_COMPILE_STALE",
    "FULLPROF_MAGNETIC_PHASE_OMITTED",
    "FULLPROF_OCCUPANCY_UNCHECKED",
    "FULLPROF_RHOMBOHEDRAL_RESTATED",
    "FULLPROF_SPECIES_WRITTEN_NEUTRAL",
    "FULLPROF_TIE_DROPPED",
    "GSAS2_CIF_FIELD_NOT_WRITTEN",
    "GSAS2_CIF_RHOMBOHEDRAL_RESTATED",
    "GSAS2_CIF_SPECIES_WRITTEN_NEUTRAL",
    "GSAS2_GPX_CONSTRAINT_NOT_CARRIED",
    "GSAS2_GPX_ITEM_NOT_READ",
    "GSAS2_GPX_PHASE_MAGNETIC",
    "GSAS2_GPX_SCALE_NOT_COMPARABLE",
    "GSAS2_GPX_TEXTURE_NOT_CARRIED",
    "GSAS2_INSTPRM_FIELD_NOT_WRITTEN",
    "GSAS2_INSTPRM_VALUE_DEFAULTED",
    "GSAS2_INSTPRM_VALUE_FLOORED",
    "GSAS2_INSTPRM_VALUE_MERGED",
    "GSAS_EXP_HISTOGRAM_NOT_READ",
    "GSAS_EXP_PHASE_MAGNETIC",
    "GSAS_EXP_SCALE_NOT_COMPARABLE",
    "GSAS_EXP_SPECIES_WRITTEN_NEUTRAL",
    "GSAS_FIELD_OVERFLOW",
    "GSAS_IPARM_PROFILE_DECLINED",
    "GSAS_PRM_FIELD_NOT_WRITTEN",
    "HARMONIC_ABSENT",
    "HARMONIC_FRACTION",
    "HIGH_CORRELATION",
    "HIGH_CORRELATION_OMITTED",
    "HUMP_TOO_NARROW",
    "INDEX_ABSTAINED",
    "INDEX_BRAVAIS_AMBIGUOUS",
    "INDEX_BUDGET_EXHAUSTED",
    "INDEX_CANDIDATES_TRUNCATED",
    "INDEX_CELL_SYSTEMATIC_UNQUANTIFIED",
    "INDEX_DATA_INSUFFICIENT",
    "INDEX_DOMINANT_ZONE",
    "INDEX_GEOMETRIC_AMBIGUITY",
    "INDEX_IMPURITY_LINES",
    "INDEX_INLIER_RETRY",
    "INDEX_MULTIPLE_SOLUTIONS",
    "INDEX_NOT_VALIDATED",
    "INDEX_PANEL_REDUCED",
    "INDEX_PREDICTED_BUT_ABSENT",
    "INDEX_PRIOR_USED",
    "INDEX_SEARCH_INCOMPLETE",
    "INDEX_SHIFT_ALLOWANCE",
    "INDEX_SHIFT_DETECTED",
    "INDEX_SHIFT_FROM_PAIRS",
    "INDEX_SHIFT_MODEL_AMBIGUOUS",
    "INDEX_SINGLE_ENGINE",
    "INDEX_SUPERCELL_REFUTED",
    "INDEX_SYSTEMS_NOT_COVERED",
    "INDEX_VALIDATION_FAILED",
    "K_VECTOR_UNSEPARATED",
    "LANDE_G_ASSUMED",
    "LAUE_CLASS_NOT_SEPARABLE",
    "LEBAIL_ALTERNATION_STOPPED",
    "LOW_ANGLE_UNMODELLED",
    "MAGNETIC_SUBGROUP_PREFERRED",
    "MAGNETIC_WIDTH_MOVED_MOMENT",
    "MAGNETIC_WIDTH_UNMEASURED",
    "MAGNETIC_WIDTH_UNMODELLED",
    "MICROABSORPTION_SKIPPED",
    "MODEL_FAR_FROM_DATA",
    "MOMENT_ANGLE_STATIONARY",
    "MOMENT_PAIR_DEGENERATE",
    "NEUTRON_RESONANT_ABSORBER",
    "OCCUPANCY_ABOVE_ONE",
    "ORIGIN_NOT_FIXED",
    "PARAMETRIC_FORM_REJECTED",
    "PARAMETRIC_TARGET_UNSEEN",
    "PATTERN_DEAD_CHANNELS",
    "PATTERN_INTENSITY_SCALED",
    "PATTERN_SIGMA_CONSTANT",
    "PATTERN_X_AXIS_ASSUMED",
    "PATTERN_X_AXIS_IMPLAUSIBLE",
    "PAWLEY_OFF_DATA_RIDGED",
    "PAWLEY_OVERLAP_UNRESOLVED",
    "PEAK_ASYMMETRY_UNMODELLED",
    "PEAK_AXIAL_TAIL",
    "PEAK_CONTAMINATION_LINE",
    "PEAK_EXPECTED_FALSE_LINES",
    "PEAK_KALPHA2_ALIAS",
    "PEAK_KALPHA2_RESIDUAL",
    "PEAK_LIST_TOO_SHORT",
    "PEAK_NOT_SEPARABLE",
    "PEAK_POSITION_PRECISION",
    "PEAK_SHOULDER_SEEDED",
    "PEAK_SIGMA_ASSUMED",
    "PEAK_UNRESOLVED_SHOULDER",
    "PEAK_UNRESOLVED_SPLIT",
    "PEAK_WIDTH_CAPPED",
    "PEAK_WIDTH_LAW_MISMATCH",
    "PHASE_UNCONSTRAINED",
    "QPA_ESD_UNAVAILABLE",
    "QPA_FRACTION_RANGE",
    "QPA_UNAVAILABLE",
    "RAS_ATTENUATOR_PRESENT",
    "RECIPE_FLAG_DROPPED",
    "RECIPE_NOTHING_REFINED",
    "RECIPE_SCHEMA_UNTESTED",
    "RESOLUTION_NOT_POSITIVE",
    "RESTRAINT_TENSION",
    "RIGID_BODY_MISFIT",
    "RIGID_BODY_UNSUPPORTED",
    "ROUGHNESS_ABSORPTION",
    "ROUGHNESS_OUTSIDE_REGIME",
    "ROUGHNESS_UNCONSTRAINED",
    "SCALE_B_INSEPARABLE",
    "SIZE_UNUSUALLY_SMALL",
    "SOLVE_B_TIED_PER_PARENT_SITE",
    "SPACE_GROUP_SETTING_ASSUMED",
    "SPECIES_FALLBACK_NEUTRAL",
    "STAGE_FREES_MAGNETIC_WIDTH_WITH_MOMENT",
    "STAGE_MAX_ITER",
    "STAGE_PATH_UNKNOWN",
    "STEPHENS_STRAIN_NOT_POSITIVE",
    "STRAIN_UNUSUALLY_LARGE",
    "TEXTURE_NOT_POSITIVE",
    "TOPAS_BLOCK_SKIPPED",
    "TOPAS_CELL_COUPLING_DROPPED",
    "TOPAS_FEATURES_NOT_IMPORTED",
    "TOPAS_FEATURE_REFUSED",
    "TOPAS_FIELD_NOT_WRITTEN",
    "TOPAS_FIRST_RUN_READ",
    "TOPAS_MOMENT_G_HELD",
    "TOPAS_SPECIES_WRITTEN_NEUTRAL",
)
