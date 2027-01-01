"""``rietx gui`` — the localhost HTTP surface over a :class:`GuiSession`.

Stdlib ``http.server``, as ``rietx watch`` and ``rietx compare`` already are.
A single-user localhost app with ~30 routes gains nothing from an ASGI stack and
loses the two properties that matter here: a base install with no new
dependencies, and a page that works air-gapped (every script the page runs is
in the committed dist, so a strict-CSP or offline machine needs no exception).
Server-sent events work fine on ``ThreadingHTTPServer``.

**This module is transport only.**  Every route is one line — parse, call a
:class:`~rietx.gui.session.GuiSession` method, serialise — so replacing it
with a Tauri command handler means reimplementing this file and nothing else.
The route table is data for the same reason: ``ROUTES`` and
``session.RESERVED_ROUTES`` together are the complete wire surface, which is what
lets a test assert that no route is silently missing.

Security is the localhost kind: bound to 127.0.0.1, ``Host`` and ``Origin``
checked so a page on another site cannot drive this server through a
DNS-rebinding attack, one key asked for in front of every route so another
account's program cannot either (:mod:`rietx.gui.access`, WP-2403), and export
paths confined to the project's ``exports/``.  There are no accounts and no TLS:
one user, one machine, one process, one project.
"""

from __future__ import annotations

import hashlib
import http.server
import json
import math
import select
import shutil
import socket
import tempfile
import threading
import time
from contextlib import nullcontext
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from .._about import SERVER_TOKEN, STATE_DIR_ENV, STATE_DIR_NAME
from .._http import CLIENT_LEFT, LingeringClose, LocalServer
from .._nearmiss import check_choice
from .._writer import WRITER_FILE, ProjectInUseError
from ..backend.api import BACKEND_NAMES
from ..history.store import _locked
from ..optimize.least_squares import DEFAULT_SOLVER, SOLVERS
from ..project import HISTORY_FILE, Project
from ..viz.packed import MEDIA_TYPE as PACKED_MEDIA_TYPE
from ..viz.packed import Packed
from . import access, watching
from .agent import AGENT_VIEW
from .attached import write_record
from .imports import MAX_UPLOAD_BYTES, UPLOAD_KINDS, over_upload_limit
from .refusals import too_large
from .session import (
    EXPORT_DEFAULTS,
    RESERVED_ROUTES,
    GuiError,
    GuiSession,
    refuse_unknown_keys,
)

#: ``compare`` owns 8730 and ``watch`` 8899; the GUI takes the next one up.
DEFAULT_PORT = 8731

#: Built frontend assets (WP-1010) land here and are committed, so installing
#: the package never needs node.  Until then the placeholder page below explains
#: itself and the API is fully usable without it.
STATIC_DIR = Path(__file__).parent / "static"


def _page_file(path: str) -> Path | None:
    """The built page a request path names, or ``None`` when it names none.

    One page since the swap (WP-2378): the rebuilt GUI at ``/``. Its old
    address, ``/next``, is gone with the page it was beside.
    """
    if path in ("/", "/index.html"):
        return STATIC_DIR / "index.html"
    return None

_ALLOWED_HOSTS = frozenset({"127.0.0.1", "localhost", "[::1]", "::1"})

_SSE_HEARTBEAT = 15.0  # seconds between ``: keepalive`` comments

_CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".mjs": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".woff2": "font/woff2",
    ".map": "application/json; charset=utf-8",
}


# ----------------------------------------------------------------------
# serialisation
# ----------------------------------------------------------------------
def _finite(obj: Any) -> Any:
    """Replace every non-finite float with its string spelling, in place of nothing.

    ``json.dumps`` writes bare ``Infinity``/``NaN`` tokens, which are a Python
    extension: **JavaScript's ``JSON.parse`` rejects them outright**, so a single
    ``hi: inf`` bound turns a whole response into a parse error in the browser.
    Every parameter row has one, which is why this was invisible until a client
    read ``/api/params`` (WP-1011) rather than the curves.

    The spelling is not invented here — it is the one the schemas already chose
    (``ser_json_inf_nan="strings"``, CLAUDE.md: "±inf bounds must survive JSON
    round-trip"), so ``"Infinity"`` reads back as ``Number("Infinity")`` in JS and
    as ``float("Infinity")`` in Python.  The GUI server was the one place in this
    package re-serialising already-dumped dicts with stdlib ``json``, and so the
    one place that convention was being lost.
    """
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else repr(obj).replace("nan", "NaN").replace(
            "inf", "Infinity")
    if isinstance(obj, dict):
        return {k: _finite(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_finite(v) for v in obj]
    return obj


def _dumps(payload: Any) -> str:
    """``json.dumps`` that a browser can parse.

    The scan is a substring test on the *output*, so the common response — no
    non-finite value anywhere — pays one C-level search rather than a recursive
    walk of a 4000-point curve payload.
    """
    text = json.dumps(payload, default=str)
    if "Infinity" in text or "NaN" in text:
        text = json.dumps(_finite(payload), default=str)
    return text


# ----------------------------------------------------------------------
# the route table
# ----------------------------------------------------------------------
def _query_float(query: dict, key: str) -> float | None:
    values = query.get(key)
    if not values or values[0] == "":
        return None
    try:
        return float(values[0])
    except ValueError:
        raise GuiError(f"{key}={values[0]!r} is not a number", where=[key]) from None


def _query_int(query: dict, key: str, default: int) -> int:
    values = query.get(key)
    if not values or values[0] == "":
        return default
    try:
        return int(values[0])
    except ValueError:
        raise GuiError(f"{key}={values[0]!r} is not an integer", where=[key]) from None


def _diff(s: GuiSession, q: dict, _body: dict) -> dict:
    a, b = q.get("a", [""])[0], q.get("b", [""])[0]
    if not a or not b:
        raise GuiError("diff needs ?a=<node>&b=<node>", where=["a", "b"])
    return s.history_diff(a, b)


def _compare(s: GuiSession, q: dict, _body: dict) -> dict:
    ids = [i for i in ",".join(q.get("ids", [])).split(",") if i]
    if not ids:
        raise GuiError("compare needs ?ids=n0001,n0002", where=["ids"])
    return s.history_compare(ids)


def _history_curves(s: GuiSession, q: dict, _body: dict) -> Packed:
    node = q.get("node", [""])[0]
    if not node:
        raise GuiError("curves needs ?node=<node>", where=["node"])
    return s.history_curves(node)


def _structure3d(s: GuiSession, q: dict, body: dict | None) -> dict:
    """Geometry for one phase.  The knobs are *drawing* thresholds, not physics,
    which is why they ride here rather than in a settings document: the
    probability level an ellipsoid is drawn at, the radius-sum slack a bond is
    drawn at, which alternative of a disordered site is drawn and which elements
    a polyhedron is drawn round say nothing about the model, and persisting any
    would make one picture the project's opinion."""
    return s.structure3d(_query_int(q, "phase", 0),
                         probability=_query_float(q, "probability") or 0.5,
                         bond_tolerance=_query_float(q, "bond_tolerance"),
                         disorder=(q.get("disorder") or ["all"])[0],
                         centres=_query_list(q, "centres"),
                         ligands=_query_list(q, "ligands"),
                         # a POST carries unapplied values to draw (WP-2218)
                         body=body if isinstance(body, dict) and body else None)


def _query_list(q: dict, name: str) -> list[str] | None:
    """A comma-separated list, ``None`` when the name is absent.  Present and
    empty is an empty list, which is a request for none."""
    if name not in q:
        return None
    return [v.strip() for part in q[name] for v in part.split(",") if v.strip()]


def _series_index(q: dict, what: str) -> int:
    """A series route's ``index``, which is required and is not defaulted to 0:
    a window of "whichever pattern" is not a question anyone asks, and a silent
    default would draw pattern 0 under another one's label."""
    if not q.get("index") or q["index"][0] == "":
        raise GuiError(f"series {what} needs ?index=<pattern>", where=["index"])
    return _query_int(q, "index", 0)


def _series_curves(s: GuiSession, q: dict, _body: dict) -> Packed:
    # ``pattern`` is the place in a list (``of``: the run's or the staged
    # one), served before, during and after a run; ``index`` is the entry's
    # position in the last run's record, which today's Series panel reads
    if q.get("pattern") and q["pattern"][0] != "":
        of = (q.get("of") or ["run"])[0]
        return s.series_pattern_curves(_query_int(q, "pattern", 0), of)
    return s.series_curves(_series_index(q, "curves"))


def _series_history(s: GuiSession, q: dict, _body: dict) -> dict:
    return s.series_history(_series_index(q, "history"))


def _report(s: GuiSession, q: dict, _body: dict) -> dict:
    plan = q.get("plan", [None])[0]
    project = q.get("project", [None])[0]
    s.agents_project(project)
    answer = s.report(plan=plan or None)
    if project is not None:
        s.agents_fit()
    return answer


#: ``(method, path) → handler(session, query, body)``.  Exact matches only: the
#: surface has no path parameters (ids travel as query strings or in the body),
#: which keeps this table readable as the wire contract it is.
ROUTES: dict[tuple[str, str], Any] = {
    ("GET", "/api/capabilities"): lambda s, q, b: s.capabilities(),
    ("GET", "/api/version"): lambda s, q, b: s.version(),
    # the help corpus (WP-1202), beside capabilities for the same reason: it is
    # a fact about the build, not about a project, so it needs no project open
    # and is not behind the in-flight 409
    ("GET", "/api/help"): lambda s, q, b: s.help(),
    # what one symbol constrains (WP-1206), beside the two above for the same
    # reason: a fact about a symbol rather than about a model, needed by the
    # wizard's typed-cell step, which runs before any project exists
    ("GET", "/api/spacegroup"):
        lambda s, q, b: s.spacegroup((q.get("space_group") or [""])[0]),
    # every setting the tables hold, for the space-group dialog's search; a
    # fact about the tables, so project-free like the lookup above
    ("GET", "/api/spacegroups"): lambda s, q, b: s.spacegroups(),

    ("POST", "/api/project/new"): lambda s, q, b: s.project_new(b),
    ("POST", "/api/project/open"): lambda s, q, b: s.project_open(b),
    ("GET", "/api/project"): lambda s, q, b: s.project_doc(),
    ("POST", "/api/project"): lambda s, q, b: s.project_patch(b),
    ("POST", "/api/project/save"): lambda s, q, b: s.project_save(),
    # the File menu (WP-2133): each acts on the project's folder
    ("POST", "/api/project/copy"): lambda s, q, b: s.project_copy(b),
    ("POST", "/api/project/rename"): lambda s, q, b: s.project_rename(b),
    ("POST", "/api/project/move"): lambda s, q, b: s.project_move(b),
    ("POST", "/api/project/close"): lambda s, q, b: s.project_close(),
    ("POST", "/api/project/reveal"): lambda s, q, b: s.project_reveal(b),
    # the project bar's listing (WP-2438), asked for every few seconds while the
    # bar shows, so an answer that has not changed is a 304 (`_dispatch`)
    ("GET", "/api/projects"): lambda s, q, b: s.projects(q),
    ("GET", "/api/recent"): lambda s, q, b: {"recent": s.recent()},
    ("POST", "/api/recent/remove"): lambda s, q, b: s.recent_remove(b),
    ("POST", "/api/recent/clear"): lambda s, q, b: s.recent_clear(),
    # the "Open…" browser's own listing (WP-1205): read-only, confined to the
    # home directory and the process's cwd — see GuiSession.fs
    ("GET", "/api/fs"): lambda s, q, b: s.fs((q.get("path") or [None])[0]),
    # the empty state's other list (WP-1204): example projects shipped in the
    # wheel, built into the state directory on first open
    ("GET", "/api/examples"): lambda s, q, b: s.examples(),
    ("POST", "/api/examples/open"): lambda s, q, b: s.example_open(b),
    ("POST", "/api/examples/reset"): lambda s, q, b: s.example_reset(b),
    # the app's own `ui` keys, beside the recent list because both are the
    # *person's* rather than a project's (WP-1044)
    ("GET", "/api/settings"): lambda s, q, b: s.settings(),
    ("POST", "/api/settings"): lambda s, q, b: s.settings_patch(b),
    # the open project's recovery copy of unapplied edits (WP-2209), in the
    # state directory beside the settings and, like them, not behind the 409
    ("GET", "/api/recovery"): lambda s, q, b: s.recovery(),
    ("PUT", "/api/recovery"): lambda s, q, b: s.recovery_put(b),

    ("GET", "/api/params"): lambda s, q, b: s.params(),
    ("PATCH", "/api/params"): lambda s, q, b: s.params_patch(b),
    ("POST", "/api/params/formula"): lambda s, q, b: s.params_formula(b),
    ("POST", "/api/params/atoms"): lambda s, q, b: s.params_atoms(b),
    ("GET", "/api/plan"): lambda s, q, b: s.plan(),
    ("PUT", "/api/plan"): lambda s, q, b: s.plan_put(b),
    ("GET", "/api/plans"): lambda s, q, b: s.plans(),
    # plans saved under a name, in the state directory beside the settings and,
    # like them, not behind the 409; loading one is `PUT /api/plan {saved}`
    ("GET", "/api/plans/saved"): lambda s, q, b: s.saved_plans(),
    ("POST", "/api/plans/saved"): lambda s, q, b: s.saved_plan_save(b),
    ("POST", "/api/plans/saved/delete"): lambda s, q, b: s.saved_plan_delete(b),
    ("GET", "/api/plan/resolve"): lambda s, q, b: s.plan_resolve(),
    ("GET", "/api/structure"): lambda s, q, b: s.structure(),
    ("GET", "/api/structure3d"): _structure3d,
    ("POST", "/api/structure3d"): _structure3d,
    ("PATCH", "/api/structure"): lambda s, q, b: s.structure_patch(b),
    ("POST", "/api/structure/aniso"): lambda s, q, b: s.structure_aniso(b),
    ("POST", "/api/structure/feature"): lambda s, q, b: s.structure_feature(b),
    # one phase between Rietveld and Pawley (WP-2393)
    ("POST", "/api/structure/method"): lambda s, q, b: s.structure_method(b),
    # a typed coordinate, projected onto the site's DOFs (WP-1215) — a
    # ``set_value`` node rather than a model edit, since a position reaches
    # theta as displacements and changes nothing the table *contains*
    ("POST", "/api/structure/position"): lambda s, q, b: s.structure_position(b),
    # symmetry is three routes rather than one because they are three costs: the
    # GET runs a spglib search per atom (WP-1035), the preview builds a candidate
    # parameter table per atom, and only the last of them writes a history node
    ("GET", "/api/structure/symmetry"):
        lambda s, q, b: s.structure_symmetry(_query_int(q, "phase", 0)),
    ("POST", "/api/structure/symmetry/preview"):
        lambda s, q, b: s.symmetry_preview(b),
    ("POST", "/api/structure/symmetry"): lambda s, q, b: s.symmetry_patch(b),
    # the scan picker's own fetch: the preview's ``scan_count`` says *how many*
    # from the read it already did, and this says what each one **is** — a
    # second walk, so it is paid only when a person opens the control
    ("GET", "/api/upload/pattern/scans"):
        lambda s, q, b: s.upload_scans((q.get("upload") or [""])[0]),
    ("GET", "/api/instrument"): lambda s, q, b: s.instrument(),
    ("PATCH", "/api/instrument"): lambda s, q, b: s.instrument_patch(b),
    ("POST", "/api/instrument/feature"): lambda s, q, b: s.instrument_feature(b),

    ("POST", "/api/run"): lambda s, q, b: s.run(b),
    ("POST", "/api/cancel"): lambda s, q, b: s.cancel(b),
    ("GET", "/api/run/state"): lambda s, q, b: s.run_state(),

    ("GET", "/api/result"): lambda s, q, b: s.result(),
    # every channel once, as float64 arrays rather than JSON (WP-1461, D4)
    # the whole result as one document, what `gui.attach().result()` reads
    ("GET", "/api/result/whole"): lambda s, q, b: s.result_whole(q),
    ("GET", "/api/result/curves"): lambda s, q, b: s.result_curves(),
    # the curves at values nobody has applied, writing nothing (WP-2125)
    ("POST", "/api/preview"): lambda s, q, b: s.preview(b),
    # the background curve and its band from the fit's covariance (WP-2129)
    ("GET", "/api/background"): lambda s, q, b: s.background(
        _query_list(q, "hold"), band=q.get("band") != ["0"]),
    ("GET", "/api/report"): _report,
    ("POST", "/api/report/apply"): lambda s, q, b: s.report_apply(b),

    ("GET", "/api/textdoc"): lambda s, q, b: s.textdoc(),
    ("PUT", "/api/textdoc"): lambda s, q, b: s.textdoc_put(b),

    ("GET", "/api/peaks"): lambda s, q, b: s.peaks(),
    ("POST", "/api/peaks"): lambda s, q, b: s.peaks_pick(b),
    ("POST", "/api/peaks/add"): lambda s, q, b: s.peaks_add(b),
    ("POST", "/api/peaks/remove"): lambda s, q, b: s.peaks_remove(b),
    ("POST", "/api/peaks/move"): lambda s, q, b: s.peaks_move(b),
    ("POST", "/api/peaks/flag"): lambda s, q, b: s.peaks_flag(b),
    ("POST", "/api/peaks/refit"): lambda s, q, b: s.peaks_refit(b),
    ("POST", "/api/peaks/undo"): lambda s, q, b: s.peaks_undo(b),
    ("POST", "/api/peaks/redo"): lambda s, q, b: s.peaks_redo(b),
    # /api/index rides the one run state machine: same worker, same 409
    ("POST", "/api/index"): lambda s, q, b: s.run({**b, "kind": "index"}),
    ("GET", "/api/index/result"): lambda s, q, b: s.index_result(),
    # one candidate's predicted positions, for the plot overlay (WP-1211).  Its
    # own route rather than an arm of the answer above, because it is a cost the
    # answer should not carry: hundreds of floats per candidate, wanted for one
    # at a time.  ``?candidate=`` and not a path segment — see this table's own
    # rule above.
    ("GET", "/api/index/ticks"):
        lambda s, q, b: s.index_ticks(_query_int(q, "candidate", 0)),
    ("POST", "/api/index/adopt"): lambda s, q, b: s.index_adopt(b),
    # the extinction screen rides the same machine (WP-1025 served)
    ("POST", "/api/index/extinction"):
        lambda s, q, b: s.run({**b, "kind": "extinction"}),
    ("GET", "/api/index/extinction"): lambda s, q, b: s.index_extinction(),

    # a series is N patterns *outside* the project's single-pattern document
    # (WP-1016), so it is a route family of its own — and its run rides the one
    # run machine, exactly as /api/index does
    ("GET", "/api/series"): lambda s, q, b: s.series(),
    ("PUT", "/api/series"): lambda s, q, b: s.series_put(b),
    ("POST", "/api/series/run"): lambda s, q, b: s.run({**b, "kind": "series"}),
    ("GET", "/api/series/result"): lambda s, q, b: s.series_result(),
    ("GET", "/api/series/curves"): _series_curves,
    # every member on one grid, for the Map graph, before a run too (WP-2243)
    ("GET", "/api/series/map"): lambda s, q, b: s.series_map(),
    ("GET", "/api/series/history"): _series_history,

    ("GET", "/api/history"): lambda s, q, b: s.history(),
    ("GET", "/api/history/diff"): _diff,
    ("GET", "/api/history/compare"): _compare,
    # one node's curve through replay, for the History tab's Compare (WP-2211)
    ("GET", "/api/history/curves"): _history_curves,
    # steps made in a copy of the project, added as a branch (WP-2390)
    ("POST", "/api/history/propose"): lambda s, q, b: s.history_propose(b, q),
    # what the window does with one, and the person's answer (WP-2392)
    ("GET", "/api/agent"): lambda s, q, b: s.agent(),
    ("POST", "/api/agent/mode"): lambda s, q, b: s.agent_mode(b),
    ("POST", "/api/agent/answer"): lambda s, q, b: s.agent_answer(b),
    # what the person and the agent say to each other, and the agent's fit as
    # it runs in its copy (WP-2398)
    ("POST", "/api/agent/note"): lambda s, q, b: s.agent_note(b),
    # what the person has on screen, which `AttachedGui.view` reads (WP-2401)
    ("POST", "/api/agent/view"): lambda s, q, b: s.agent_view(b),
    ("GET", "/api/agent/live"): lambda s, q, b: s.agent_live(q),
    ("POST", "/api/agent/stop"): lambda s, q, b: s.agent_stop(b),
    ("GET", "/api/agent/wait_for_reply"): lambda s, q, b: s.agent_wait_for_reply(q),
    ("POST", "/api/agent/working"): lambda s, q, b: s.agent_working(b),
    ("POST", "/api/agent/finish_without_proposal"): lambda s, q, b: s.agent_finish_without_proposal(b),
    ("POST", "/api/agent/copies"): lambda s, q, b: s.agent_copies(b),
    ("POST", "/api/history/checkout"): lambda s, q, b: s.history_checkout(b),
    ("POST", "/api/history/branch"): lambda s, q, b: s.history_branch(b),
    ("POST", "/api/history/tag"): lambda s, q, b: s.history_tag(b),
    ("POST", "/api/history/annotate"): lambda s, q, b: s.history_annotate(b),

    # `rietx gui --watch` (WP-2391): which node the window draws, and an
    # ordinary window on a copy; an ordinary session refuses both
    ("GET", "/api/watch/curve"): lambda s, q, b: watching.watching(s).curve(),
    ("GET", "/api/watch/runs"): lambda s, q, b: watching.watching(s).run_list(),
    ("POST", "/api/watch/show"): lambda s, q, b: watching.watching(s).show(b),
    ("POST", "/api/watch/copy"): lambda s, q, b: watching.watching(s).open_copy(),
}

# From the session's own table rather than a second list of the kinds: this
# file is transport, and a kind it did not know about would be a 404 with no
# way to tell it from a typo.
for _kind in sorted(EXPORT_DEFAULTS):
    ROUTES[("POST", f"/api/export/{_kind}")] = (
        lambda s, q, b, _k=_kind: s.export(_k, b))
del _kind

#: What a body may name, for each route whose session verb does not refuse a
#: stranger itself.  A key nobody reads would answer 200 and do nothing, which
#: is a person's typed value lost.  Every route that changes anything is here
#: or refuses in its own words, and a test sends each one a key it has not got.
BODY_KEYS: dict[tuple[str, str], frozenset[str]] = {
    route: frozenset(keys.split()) for route, keys in {
        ("POST", "/api/project/new"): "path pattern structure instrument mode plan "
                                      "two_theta_limits excluded_regions reader_options ui",
        ("POST", "/api/project/open"): "path copy take_over from_list",
        ("POST", "/api/project/save"): "",
        ("POST", "/api/project/copy"): "directory name",
        ("POST", "/api/project/rename"): "name",
        ("POST", "/api/project/move"): "directory",
        ("POST", "/api/project/close"): "",
        ("POST", "/api/project/reveal"): "path",
        ("POST", "/api/recent/remove"): "path",
        ("POST", "/api/recent/clear"): "",
        ("POST", "/api/examples/open"): "name",
        ("POST", "/api/examples/reset"): "name",
        ("PATCH", "/api/params"): "values vary hold limits restraints positions "
                                  "variables ties equal atoms",
        ("POST", "/api/params/formula"): "path formula variables",
        ("POST", "/api/params/atoms"): "atoms",
        ("PUT", "/api/plan"): "preset saved plan",
        ("POST", "/api/plans/saved/delete"): "name",
        ("POST", "/api/structure3d"): "values",
        ("PATCH", "/api/structure"): "structure label",
        ("POST", "/api/structure/aniso"): "path on",
        ("POST", "/api/structure/feature"): "phase feature on axis order",
        ("POST", "/api/structure/method"): "phase method",
        ("POST", "/api/structure/position"): "atom xyz",
        ("POST", "/api/structure/symmetry/preview"): "phase space_group",
        ("POST", "/api/structure/symmetry"): "phase space_group",
        ("PATCH", "/api/instrument"): "instrument label",
        ("POST", "/api/instrument/feature"): "feature on two_theta height index",
        ("POST", "/api/cancel"): "run",
        ("POST", "/api/preview"): "values",
        ("POST", "/api/report/apply"): "kind paths plan",
        ("PUT", "/api/textdoc"): "text base_revision validate_only",
        ("POST", "/api/peaks"): "two_theta_range shoulders flag_contamination",
        ("POST", "/api/peaks/add"): "two_theta",
        ("POST", "/api/peaks/remove"): "index",
        ("POST", "/api/peaks/move"): "index two_theta",
        ("POST", "/api/peaks/flag"): "index use_for_indexing flags",
        ("POST", "/api/peaks/refit"): "group n_components",
        ("POST", "/api/peaks/undo"): "",
        ("POST", "/api/peaks/redo"): "",
        ("POST", "/api/index/adopt"): "candidate space_group mode name",
        ("POST", "/api/history/propose"): "copy title why node project_settings",
        ("POST", "/api/agent/mode"): "mode",
        ("POST", "/api/agent/answer"): "node_id answer reason",
        ("POST", "/api/agent/note"): "text two_theta",
        ("POST", "/api/agent/view"): "project page view withhold",
        ("POST", "/api/agent/stop"): "run",
        ("POST", "/api/agent/working"): "title project",
        ("POST", "/api/agent/finish_without_proposal"): "title project",
        ("POST", "/api/agent/copies"): "project",
        ("POST", "/api/history/checkout"): "node_id settings",
        ("POST", "/api/history/branch"): "node_id name",
        ("POST", "/api/history/tag"): "node_id name",
        ("POST", "/api/history/annotate"): "node_id label notes scores",
        ("POST", "/api/watch/show"): "node_id run",
        ("POST", "/api/watch/copy"): "",
        **{("POST", f"/api/export/{kind}"): "directory filename overwrite preview"
           + (" script" if kind == "script" else "") for kind in EXPORT_DEFAULTS},
    }.items()}


#: The lists a page asks for again and again while it shows them.
POLLED = frozenset({("GET", "/api/projects"), ("GET", "/api/watch/runs")})


def _refuse_unread(method: str, path: str, body: dict) -> None:
    """Refuse a body key the route would not read, before the verb runs."""
    known = BODY_KEYS.get((method, path))
    if known is not None:
        refuse_unknown_keys(body, known, f"{method} {path}")

#: The routes that are the person's to call, so a script is refused (WP-2392).
#: A browser says where a POST came from and a script does not, so this stops an
#: agent that found the route and means no harm.  It is no lock: a program that
#: holds the key can send the header.
PERSON_ROUTES = frozenset({("POST", "/api/agent/mode"), ("POST", "/api/agent/answer"),
                           ("POST", "/api/agent/note"), ("POST", "/api/agent/stop"),
                           ("POST", "/api/agent/view")})


def _person_only() -> GuiError:
    """The answer to a script that asks for what only the person does."""
    return GuiError(
        "this is the person's, in the window. A script reads the mode from "
        "attach().proposal_mode, what they look at from attach().view and their "
        "answers from attach().wait_for_reply()", code="PERSON_ONLY", status=403)


#: ``(method, path) → upload kind``.  The **only** routes in this surface whose
#: body is not JSON: a file goes up as its own bytes, and its name and options
#: travel in the query string.  Base64 in a JSON envelope was the alternative and
#: buys nothing — it inflates the body by a third and still needs the same cap —
#: while multipart would mean parsing a format the stdlib no longer ships a
#: parser for (``cgi`` is gone in 3.13).  Kept as a third table rather than a
#: branch inside :data:`ROUTES` so "the route table is the wire contract" stays
#: true and a test can assert the three tables are disjoint.
UPLOAD_ROUTES: dict[tuple[str, str], str] = {
    ("POST", f"/api/upload/{kind}"): kind for kind in UPLOAD_KINDS}


def _upload_options(query: dict) -> dict:
    """The reader keywords an upload may carry, off the query string.

    Two vocabularies meet here: ``aniso`` and ``phase_name`` are the CIF
    reader's, while the pattern reader's come from
    :data:`~rietx.io.readers.READER_OPTIONS` rather than a literal list — so a
    format that adds ``scan`` is reachable from this route with no edit here.
    All of them are *re-read* options, which is why they belong on the upload
    route and not only on the commit that follows.  Values stay strings;
    ``reader_options_for`` is the one place that coerces them.
    """
    from ..io.readers import READER_OPTIONS

    options: dict[str, Any] = {}
    if query.get("aniso"):
        options["aniso"] = query["aniso"][0].lower() not in ("", "0", "false")
    for key in ("phase_name", *READER_OPTIONS):
        if query.get(key) and query[key][0]:
            options[key] = query[key][0]
    return options


# ----------------------------------------------------------------------
# the handler
# ----------------------------------------------------------------------
def _handler(session: GuiSession, holder: dict):
    class Handler(LingeringClose, http.server.BaseHTTPRequestHandler):
        server_version = "rietx-gui"
        # HTTP/1.0 semantics: no chunked encoding to arrange and a connection
        # that closes when a handler returns, which is what makes the SSE route
        # a plain write loop.
        protocol_version = "HTTP/1.0"

        def log_message(self, *args) -> None:  # the poll traffic would flood
            pass

        # -- plumbing ------------------------------------------------
        def _send(self, body: bytes, content_type: str, code: int = 200,
                  *headers: tuple[str, str]) -> None:
            self.send_response(code)
            for name, value in headers:
                self.send_header(name, value)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _json(self, payload: Any, code: int = 200) -> None:
            self._send(_dumps(payload).encode("utf-8"),
                       "application/json; charset=utf-8", code)

        def _json_or_304(self, payload: Any) -> None:
            """An answer the page asks for again and again, or the two header
            lines saying it has not moved (WP-1427's, `watch/__init__.py`)."""
            body = _dumps(payload).encode("utf-8")
            etag = f'"{hashlib.sha256(body).hexdigest()[:32]}"'
            same = self.headers.get("If-None-Match") == etag
            self._send(b"" if same else body, "application/json; charset=utf-8",
                       304 if same else 200, ("ETag", etag))

        def _error(self, exc: GuiError) -> None:
            self._json(exc.payload(), exc.status)

        def _body(self) -> dict:
            length = int(self.headers.get("Content-Length") or 0)
            if not length:
                return {}
            raw = self.rfile.read(length)
            try:
                parsed = json.loads(raw or b"{}")
            except ValueError as exc:
                raise GuiError(f"request body is not JSON: {exc}") from None
            if not isinstance(parsed, dict):
                raise GuiError("request body must be a JSON object")
            return parsed

        def _raw_body(self) -> bytes:
            """The body as bytes — the upload routes' half of ``_body``.

            The cap is checked against the *declared* length before a byte is
            read, because reading first and refusing after is how a 4 GB
            ``Content-Length`` becomes this process's memory.
            """
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_UPLOAD_BYTES:
                name = parse_qs(urlparse(self.path).query).get("filename", [""])[0]
                raise GuiError(too_large(name, length, MAX_UPLOAD_BYTES),
                               code="UPLOAD_TOO_LARGE", status=413,
                               details=[{"said": over_upload_limit(length)}])
            return self.rfile.read(length) if length else b""

        def _gone(self) -> bool:
            """Whether the other end has closed: a request is read whole by
            now, so anything to read is the end of the stream."""
            ready, _, _ = select.select([self.connection], [], [], 0)
            try:
                return bool(ready) and not self.connection.recv(1, socket.MSG_PEEK)
            except OSError:
                return True

        def _origin_ok(self) -> bool:
            """Reject cross-site drivers; a same-origin GET sends no Origin.

            The check is the one thing standing between a localhost API and any
            page the user happens to have open, since a browser will resolve a
            hostile domain to 127.0.0.1 if its DNS says so (rebinding).  Both
            headers are checked because ``Host`` alone is what rebinding
            defeats.
            """
            for header in ("Origin", "Referer"):
                value = self.headers.get(header)
                if not value:
                    continue
                host = urlparse(value).hostname or ""
                if host not in _ALLOWED_HOSTS:
                    return False
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            return host in _ALLOWED_HOSTS and access.own_origin(self.headers)

        def _admitted(self, method: str, path: str, query: dict) -> bool:
            """Answer a request that does not carry the key, and say whether it did.

            The one check in front of every route.  A person at the window's
            address gets a page to paste the key into (ruled by the maintainer,
            2026-12-22); anything else is refused, in words a script can act on.
            """
            key = holder["key"]
            held = key.held_by(self.headers)
            page = method == "GET" and _page_file(path) is not None
            given = query.get(access.PARAMETER) if page else None
            if given and (key.opens(given[-1]) or held):
                self._send(access.OPENING_PAGE, "text/html; charset=utf-8", 200,
                           key.remember(), access.NO_REFERRER)
                return False
            if held:
                return True
            if page:
                choice = session.settings()["ui"].get("theme")
                self._send(access.key_page(STATIC_DIR, choice, wrong=bool(given)),
                           "text/html; charset=utf-8", 403, access.NO_REFERRER)
            else:
                self._json({"error": {
                    "code": "KEY_REQUIRED",
                    "message": "this window asks for its key. In a browser, open the link "
                               "`rietx gui` printed. In a script, rietx.gui.attach() finds "
                               "the window and carries the key",
                    "where": []}}, 403)
            return False

        # -- dispatch ------------------------------------------------
        def do_GET(self) -> None:  # noqa: N802 - stdlib API
            self._dispatch("GET")

        def do_HEAD(self) -> None:  # noqa: N802 - stdlib API
            self._dispatch("GET")

        def do_POST(self) -> None:  # noqa: N802 - stdlib API
            self._dispatch("POST")

        def do_PATCH(self) -> None:  # noqa: N802 - stdlib API
            self._dispatch("PATCH")

        def do_PUT(self) -> None:  # noqa: N802 - stdlib API
            self._dispatch("PUT")

        def _dispatch(self, method: str) -> None:
            parts = urlparse(self.path)
            path = parts.path.rstrip("/") or "/"
            if not self._origin_ok() or (
                    _page_file(path) is None and access.from_another_page(self.headers)):
                self._json({"error": {
                    "code": "FORBIDDEN_HOST",
                    "message": "rietx gui answers its own page and this machine only; "
                               f"Host is {self.headers.get('Host')!r} and Origin "
                               f"{self.headers.get('Origin')!r}",
                    "where": []}}, 403)
                return
            query = parse_qs(parts.query, keep_blank_values=True)
            if not self._admitted(method, path, query):
                return
            try:
                if method == "POST" and path == "/api/shutdown":
                    self._shutdown()
                    return
                if (isinstance(session, watching.WatchSession)
                        and watching.refuses(method, path)):
                    raise watching.refusal(path)
                if method == "GET" and path == "/api/events":
                    self._events(query)
                    return
                kind = UPLOAD_ROUTES.get((method, path))
                if kind is not None:
                    self._json(session.upload(
                        kind, data=self._raw_body(),
                        filename=query.get("filename", [""])[0],
                        token=query.get("upload", [""])[0],
                        options=_upload_options(query)))
                    return
                handler = ROUTES.get((method, path))
                a_page = bool(self.headers.get("Origin"))
                if (method, path) in PERSON_ROUTES and not a_page:
                    raise _person_only()
                if path == "/api/agent/wait_for_reply":
                    self._json(session.agent_wait_for_reply(query, gone=self._gone))
                    return
                if handler is not None:
                    body = self._body() if method != "GET" else {}
                    # the setting that lets an agent read their screen (WP-2401),
                    # which only the body names
                    if (path == "/api/settings" and not a_page
                            and isinstance(body.get("ui"), dict) and AGENT_VIEW in body["ui"]):
                        raise _person_only()
                    _refuse_unread(method, path, body)
                    answer = handler(session, query, body)
                    if method != "GET":
                        session.wake()
                    if isinstance(answer, Packed):
                        self._send(answer.to_bytes(_dumps), PACKED_MEDIA_TYPE)
                    elif (method, path) in POLLED:
                        self._json_or_304(answer)
                    else:
                        self._json(answer)
                    return
                if (method, path) in RESERVED_ROUTES:
                    owner = RESERVED_ROUTES[(method, path)]
                    self._json({"error": {
                        "code": "NOT_IMPLEMENTED",
                        "message": f"{method} {path} is reserved for {owner}; the "
                                   "path is settled, the behaviour is not here yet",
                        "where": []}}, 404)
                    return
                if method == "GET":
                    self._static(path)
                    return
                self._json({"error": {"code": "NOT_FOUND",
                                      "message": f"no route {method} {path}",
                                      "where": []}}, 404)
            except GuiError as exc:
                self._error(exc)
            except ProjectInUseError as exc:    # met between the check and the write
                self._error(GuiError(str(exc), code=exc.code, status=409))
            except CLIENT_LEFT:
                pass
            except Exception as exc:  # noqa: BLE001 — a 500 body beats a traceback
                self._json({"error": {
                    "code": "INTERNAL_ERROR",
                    "message": f"{type(exc).__name__}: {exc}",
                    "where": []}}, 500)

        # -- static --------------------------------------------------
        def _static(self, path: str) -> None:
            page = _page_file(path)
            if page is not None:
                body = (page.read_bytes() if page.is_file()
                        else _PLACEHOLDER.encode("utf-8"))
                self._send(body, "text/html; charset=utf-8", 200,
                           holder["key"].remember())
                return
            target = (STATIC_DIR / path.lstrip("/")).resolve()
            root = STATIC_DIR.resolve()
            if not target.is_relative_to(root) or not target.is_file():
                self._json({"error": {
                    "code": "NOT_FOUND",
                    "message": f"no static asset {path} (the built frontend "
                               "lands in WP-1010)", "where": []}}, 404)
                return
            self._send(target.read_bytes(),
                       _CONTENT_TYPES.get(target.suffix, "application/octet-stream"))

        # -- events --------------------------------------------------
        def _events(self, query: dict) -> None:
            since = _query_int(query, "since", 0)
            if query.get("poll"):
                self._json(session.events_since(since))
                return
            # a reconnecting EventSource re-opens the URL it was first given and
            # says how far it read in this header, the SSE spec's resume cursor
            last = self.headers.get("Last-Event-ID", "")
            if last.isascii() and last.isdigit():  # "²" is a digit int() refuses
                since = session.resume_at(since, int(last))
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Accel-Buffering", "no")  # no proxy buffering
            self.end_headers()
            state_key = ""
            last_beat = time.monotonic()
            try:
                while not session.closed:
                    events, since, frame, state_key = session.follow(
                        since, state_key, timeout=1.0)
                    for event in events:
                        self._frame("event", event, seq=event["seq"])
                    if frame is not None:
                        self._frame("state", frame)
                    if events or frame is not None:
                        last_beat = time.monotonic()
                    elif time.monotonic() - last_beat > _SSE_HEARTBEAT:
                        self.wfile.write(b": keepalive\n\n")
                        self.wfile.flush()
                        last_beat = time.monotonic()
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass  # the client closed the tab; nothing to clean up

        def _frame(self, name: str, payload: dict, seq: int | None = None) -> None:
            chunk = "" if seq is None else f"id: {seq}\n"
            # the same encoder the JSON routes use: an event's `data` is an open
            # dict, so a non-finite value in it would break `JSON.parse` in the
            # stream's listener exactly as it would in a response body
            chunk += f"event: {name}\ndata: {_dumps(payload)}\n\n"
            self.wfile.write(chunk.encode("utf-8"))
            self.wfile.flush()

        # -- shutdown ------------------------------------------------
        def _shutdown(self) -> None:
            self._json({"stopping": True})
            session.close()  # release the SSE followers first
            server = holder.get("server")
            if server is not None:
                threading.Thread(target=server.shutdown, daemon=True).start()

    return Handler


# ----------------------------------------------------------------------
# serving
# ----------------------------------------------------------------------
def build_server(session: GuiSession, *, port: int = DEFAULT_PORT):
    """A bound ``ThreadingHTTPServer``, falling back to an ephemeral port.

    A busy port is the ordinary case, not an error: a second window, or a
    previous run that has not exited yet.  Refusing to start would be the wrong
    answer for a GUI, and the printed URL (or the ``--machine`` line) is where
    the real port is read from anyway.

    The server carries its ``url``, its ``key`` (:class:`access.AccessKey`) and
    ``link``, the address with the key in it, which is the one a browser opens.
    """
    holder: dict = {}
    handler = _handler(session, holder)
    try:
        httpd = LocalServer(("127.0.0.1", port), handler)
    except OSError:
        httpd = LocalServer(("127.0.0.1", 0), handler)
    httpd.daemon_threads = True
    port = httpd.server_address[1]
    httpd.url = f"http://127.0.0.1:{port}/"
    httpd.key = holder["key"] = access.AccessKey(port)
    httpd.link = httpd.key.link(httpd.url)
    holder["server"] = httpd
    return httpd


def serve(session: GuiSession, *, port: int = DEFAULT_PORT,
          open_browser: bool = True, machine: bool = False,
          block: bool = True, scratch_of: str | Path | None = None):
    """Serve ``session``; returns the server when ``block=False`` (tests).

    ``scratch_of`` is the project a :func:`scratch_copy` was made *from*, when
    the session is running on one.  The **source**, not the copy: the copy is
    already the boot line's ``project``, and the source is the fact a path
    cannot carry — that whatever happens in here, the directory the person
    named on the command line is not written to.
    """
    httpd = build_server(session, port=port)
    actual = httpd.server_address[1]
    # the bare address: a session writes it into the project's folder, which
    # other people may read (`_writer.py`), so the key goes nowhere near it
    session.set_url(httpd.url)
    if machine:
        # one line, first, so a supervising process (Tauri) can read the port
        # without parsing prose
        print(json.dumps({"url": httpd.link, "port": actual,
                          "project": session.version()["project"],
                          "pid": session.version()["pid"],
                          "scratch_of": (str(scratch_of) if scratch_of
                                         else None)}),
              flush=True)
    else:
        project = session.version()["project"]
        # flush: redirecting the banner to a log file otherwise buffers it until
        # the process exits, which is exactly when nobody needs to read the port
        print(f"rietx gui — {httpd.link}", flush=True)
        print(f"  project: {project or '(none open yet)'}", flush=True)
        if scratch_of is not None:
            print(f"  scratch copy — {scratch_of} is not written to",
                  flush=True)
        if isinstance(session, watching.WatchSession):
            print(f"  watching — {session.path} is not written to", flush=True)
        if not _page_file("/").is_file():
            print("  frontend: not built — run `npm --prefix gui run build`; "
                  "the HTTP API is live either way", flush=True)
        print("  Ctrl-C to stop", flush=True)
    # where a script on this machine finds the window (WP-2390)
    try:
        record = write_record(session.state_dir, url=httpd.url, key=httpd.key.value)
    except OSError as exc:
        # an unwritable state dir costs the scripts, never the window
        record = None
        if not machine:
            print(f"  scripts cannot find this window: {exc}", flush=True)
    if open_browser:
        import webbrowser

        # on a thread: `webbrowser` waits for some browsers to exit, and one
        # that wants the page first would wait for the server below (WP-2403)
        threading.Thread(target=webbrowser.open, args=(httpd.key.link_once(httpd.url),),
                         daemon=True).start()
    if not block:
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        return httpd
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        if record is not None:
            record.unlink(missing_ok=True)
        session.close()
        httpd.server_close()
    return httpd


def scratch_copy(project: str | Path) -> Path:
    """A throwaway copy of a project directory, opened instead of the original.

    **Settings persist on the verb** (``gui/CLAUDE.md``), and the history log
    is appended to as the tree grows, so a click writes into the ``.rex``
    directory it was opened from.
    That is right for the person refining their own data and wrong for anyone
    poking at a project under version control — which is every developer of
    this package, and everyone opening one of the shipped examples.

    The copy is byte-for-byte, so ``DataRef``'s sha256 and its parsed-array
    fingerprint both still match and ``Project.open`` cannot tell the
    difference.  It keeps the source's own directory name, because that name is
    what the GUI's header shows.

    Nothing removes it.  The point of a scratch run is usually to look at what
    happened, and a copy deleted on exit would take the answer with it; the
    temp directory is the operating system's to reap.
    """
    src = Path(project).expanduser()
    if not src.is_dir():
        raise NotADirectoryError(f"not a project directory: {src}")
    root = Path(tempfile.mkdtemp(prefix=f"{SERVER_TOKEN}-scratch-"))
    dest = root / src.name
    log = src / HISTORY_FILE
    # the log's lock, so a copy taken under a running fit never splits a line;
    # and no claim, since nobody is writing the copy (WP-2397)
    with (log.open("rb") if log.is_file() else nullcontext()) as fh, \
            (nullcontext() if fh is None else _locked(fh, shared=True)):
        shutil.copytree(src, dest, ignore=shutil.ignore_patterns(f"{WRITER_FILE}*"))
    return dest


def main(argv: list[str] | None = None) -> int:
    from ..cli import CommandParser, port_number

    parser = CommandParser(
        prog="rietx gui",
        description="Serve the rietx GUI for a project on localhost.")
    parser.add_argument("project", nargs="?", default=None,
                        help="a .rex project directory to open on boot")
    parser.add_argument("--port", type=port_number, default=DEFAULT_PORT)
    parser.add_argument("--no-open", action="store_false", dest="open_browser",
                        help="do not open a browser window")
    parser.add_argument("--machine", action="store_true",
                        help="print one JSON boot line (url, port, project, pid, scratch_of)")
    parser.add_argument("--backend", default="numpy",
                        help="Jacobian backend (see rietx.capabilities())")
    parser.add_argument("--solver", default=DEFAULT_SOLVER)
    parser.add_argument("--scratch", action="store_true",
                        help="open a throwaway copy of the project; the "
                             "directory named on the command line is never "
                             "written to")
    parser.add_argument("--watch", action="store_true",
                        help="follow a project another process is refining, or "
                             "the newest run in a folder, and change nothing "
                             "in it; a project that does not exist yet is "
                             "waited for")
    parser.add_argument("--state-dir", default=None, metavar="PATH",
                        help="where the recent list and the theme are kept "
                             f"(default: ${STATE_DIR_ENV}, else "
                             f"~/{STATE_DIR_NAME})")
    args = parser.parse_args(argv)
    # here and not at the first project: without one the window would open and
    # then refuse every project it is asked for
    try:
        check_choice("backend", args.backend, BACKEND_NAMES)
        check_choice("solver", args.solver, SOLVERS)
    except ValueError as exc:
        parser.error(str(exc))

    if args.watch:
        if args.project is None or args.scratch:
            print("rietx gui: --watch follows one project or folder, so "
                  + ("it needs its path" if args.project is None else
                     "it cannot also open a copy (--scratch)"))
            return 2
        session = watching.WatchSession(args.project, backend=args.backend,
                                        solver=args.solver, state_dir=args.state_dir)
        serve(session, port=args.port, open_browser=args.open_browser,
              machine=args.machine)
        return 0

    project = None
    scratch_of = None
    if args.project is None:
        if args.scratch:
            # silently ignoring it would start a session that looks scratch and
            # writes to whatever is opened from inside it
            print("rietx gui: --scratch needs a project to copy")
            return 2
    else:
        source = args.project
        if args.scratch:
            try:
                source = scratch_copy(args.project)
            except OSError as exc:
                print(f"rietx gui: {exc}")
                return 2
            scratch_of = args.project
        try:
            project = Project.open(source, backend=args.backend,
                                   solver=args.solver)
        except (OSError, ValueError) as exc:
            # the refusal messages name seven different remedies; printing the
            # one that applies is the whole value of them
            print(f"rietx gui: {exc}")
            return 2
    kw = {"backend": args.backend, "solver": args.solver, "state_dir": args.state_dir}
    in_use = None
    try:
        session = GuiSession(project, **kw)
    except ProjectInUseError as exc:
        # the window opens and says who has it, with the ways on (WP-2397)
        in_use = exc.writer
        session = GuiSession(None, **kw)
        session.refuse(project.path)
        if not args.machine:
            print(f"rietx gui: {project.path.name} is in use by {in_use.who()}, "
                  f"since {in_use.when()}; the window asks how to go on", flush=True)
    if scratch_of is not None:
        session.scratch = (project, str(Path(scratch_of).expanduser().resolve()))
        # the folder the person named, never the copy's temporary one
        session.list_beside(scratch_of)
    if args.project is None:
        # no project named: return to the last one, as VS Code and JetBrains
        # do, and start on the start screen when there is none (WP-2131)
        session.reopen_last()
    serve(session, port=args.port, open_browser=args.open_browser,
          machine=args.machine, scratch_of=scratch_of)
    return 0


# ----------------------------------------------------------------------
_PLACEHOLDER = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>rietx gui</title>
<style>
 :root { color-scheme: light dark; }
 body { margin:0; padding:2.5rem clamp(1rem, 5vw, 4rem); max-width:70ch;
        font:14px/1.55 ui-sans-serif, system-ui, sans-serif; }
 h1 { font-size:1.15rem; margin:0 0 .2rem; }
 p.sub { opacity:.7; margin:0 0 1.6rem; }
 code { font:12.5px ui-monospace, Menlo, monospace; }
 li { margin:.15rem 0; }
 .m { display:inline-block; min-width:4.2em; opacity:.65; }
</style></head><body>
<h1>rietx gui — server running, frontend not built</h1>
<p class="sub">The Svelte app is WP-1010. The HTTP API below is live now, and
every route is a method on <code>rietx.gui.GuiSession</code>.</p>
<ul>
 <li><span class="m">GET</span> <code>/api/capabilities</code> — what this build can do</li>
 <li><span class="m">GET</span> <code>/api/project</code>, <code>/api/params</code>,
     <code>/api/plan</code>, <code>/api/structure</code>, <code>/api/instrument</code></li>
 <li><span class="m">POST</span> <code>/api/run</code>, <code>/api/cancel</code>,
     <span class="m">GET</span> <code>/api/run/state</code></li>
 <li><span class="m">GET</span> <code>/api/events</code> — SSE (<code>?since=</code> replay,
     <code>?poll=1</code> JSON fallback)</li>
 <li><span class="m">GET</span> <code>/api/result</code>,
     <code>/api/result/curves</code>, <code>/api/report</code></li>
 <li><span class="m">GET</span> <code>/api/history</code>,
     <span class="m">POST</span> <code>/api/history/checkout</code></li>
 <li><span class="m">GET</span>/<span class="m">PUT</span> <code>/api/textdoc</code>
     — the project as text (<code>.rxt</code>), compare-and-set on a revision</li>
 <li><span class="m">POST</span> <code>/api/export/{cif,reflections,qpa,html,result_json,instrument_profile,script,series_table,topas,fullprof,gsas2,gsas}</code></li>
 <li><span class="m">GET</span>/<span class="m">POST</span> <code>/api/peaks</code>
     (+ <code>add/move/remove/flag/refit</code>),
     <span class="m">POST</span> <code>/api/index</code>,
     <span class="m">GET</span> <code>/api/index/result</code>,
     <code>/api/index/extinction</code>, <span class="m">POST</span>
     <code>/api/index/adopt</code></li>
</ul>
</body></html>
"""
