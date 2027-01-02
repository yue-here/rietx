"""WP-1008 — the GUI session model and its HTTP surface.

Against a **real** server on an ephemeral port, because the things that break in
a server are the things a direct call to the session cannot see: header checks,
query parsing, status codes, a streaming response that never ends.  One real
refinement runs in the module fixture (a synthetic LaB6 pattern under the real
``mccusker_default`` preset, well under a second) and everything that needs a
fitted state shares it.

The **state machine** is tested with the refinement stubbed instead, and that is
deliberate: "does a mutating verb 409 while a stage is in flight" is a question
about the session's lock and its worker, and answering it against a real fit
would mean racing a solver — a test that passes because it won a race is not a
test.  Cancellation *of a real fit* is WP-1006's ground (``test_run_control``);
what is new here is that the HTTP verb reaches the token and the run record says
what the run left behind.
"""

from __future__ import annotations

import json
import re
import shutil
import threading
import time
import warnings
from concurrent.futures import wait
from http.client import HTTPConnection
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote

import numpy as np
import pytest

import rietx as rx
from rietx.gui import ROUTES, UPLOAD_ROUTES, GuiSession, build_server
from rietx.gui.imports import UPLOAD_DIR_PREFIX
from rietx.gui.session import EXPORT_DEFAULTS, RESERVED_ROUTES, GuiError, _warned
from rietx.history.events import read_events
from rietx.schemas.plan import CLOSING_WINDOW_TOL
from rietx.viz import theme
from tests.test_project import _write_xye
from tests.test_refine_synthetic import perturbed_models, synthesize

pytestmark = pytest.mark.xdist_group("gui-server")

OUT = Path(__file__).parent / "output"


# ----------------------------------------------------------------------
# fixtures
# ----------------------------------------------------------------------
@pytest.fixture(scope="module")
def pattern_file(tmp_path_factory):
    return _write_xye(tmp_path_factory.mktemp("gui-data") / "synth.xye", synthesize())


@pytest.fixture(scope="module")
def declared_pattern_file(tmp_path_factory):
    """The same truth drawn at the declared stages' windows (WP-2002).

    ``synthesize`` compiles at ``compile_model``'s default, the closing stage's
    1e-3 since WP-2002.  A plan run without its closing stage fits on windows
    dropping 2 % of each peak, which cannot see those tails, and on that file
    the ``profile`` rung sat 1.1e-5 above ``profile_w``'s.  Drawn the way
    ``tests/test_result_reproduces_itself.py`` draws its declared-stage data.
    """
    import functools

    from rietx.model import forward as fwd
    from tests import test_refine_synthetic as synthetic

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(synthetic, "compile_model", functools.partial(
            fwd.compile_model, window_area_tol=fwd.WINDOW_AREA_TOL))
        data = synthesize()
    return _write_xye(tmp_path_factory.mktemp("gui-declared") / "synth.xye", data)


@pytest.fixture(scope="module")
def poisson_pattern_file(tmp_path_factory):
    """The same synthetic pattern with its esd column withheld.

    ``_write_xye``'s esds are 1.3× the Poisson fallback on purpose, so a fit of
    this file is distinguishable from a fit of ``pattern_file`` rather than
    merely differently labelled.
    """
    return _write_xye(tmp_path_factory.mktemp("gui-poisson") / "no_esd.xye",
                      synthesize(), with_sigma=False)


@pytest.fixture(scope="module")
def state_dir(tmp_path_factory):
    """A recent-projects store that is never the user's real home."""
    return tmp_path_factory.mktemp("gui-state")


def _project(root: Path, pattern_file: Path, **kw) -> rx.Project:
    structure, ins = perturbed_models()
    # `setdefault`, so a caller can ask for the pattern-only project WP-1207
    # made legal by passing `structure=None` rather than by not passing one
    kw.setdefault("structure", structure)
    return rx.Project.create(root, pattern=pattern_file, instrument=ins,
                             plan="mccusker_default", **kw)


def _open(session: GuiSession, root: Path, pattern_file: Path, **kw) -> rx.Project:
    """Create a project and open it in ``session``, returning **its** object.

    Returning ``session.project`` rather than what ``create`` handed back is the
    point: ``open`` re-reads the directory, so the created object is a second,
    immediately stale view of the same files — and asserting against it passes by
    accident for as long as the two agree.
    """
    _project(root, pattern_file, **kw)
    session.project_open({"path": str(root)})
    return session.project


def _start(session: GuiSession):
    """Serve ``session`` on an ephemeral port; the poll interval is the teardown
    cost, and 0.5 s × every fixture in this module would dominate its runtime."""
    httpd = build_server(session, port=0)
    threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.02},
                     daemon=True).start()
    return httpd


class Client:
    """A tiny HTTP client: returns ``(status, payload)`` and keeps no state.

    It carries the window's key as a script does.
    """

    def __init__(self, port: int, key: str) -> None:
        self.port = port
        self.head = {"Host": f"127.0.0.1:{port}", "Authorization": f"Bearer {key}"}

    def request(self, method: str, path: str, body: dict | None = None,
                headers: dict | None = None) -> tuple[int, dict]:
        conn = HTTPConnection("127.0.0.1", self.port, timeout=60)
        payload = None if body is None else json.dumps(body).encode()
        head = dict(self.head)
        if payload is not None:
            head["Content-Type"] = "application/json"
        head.update(headers or {})
        try:
            conn.request(method, path, body=payload, headers=head)
            response = conn.getresponse()
            raw = response.read()
            try:
                return response.status, json.loads(raw)
            except ValueError:
                return response.status, {"raw": raw.decode("utf-8", "replace")}
        finally:
            conn.close()

    def get(self, path, **kw):
        return self.request("GET", path, **kw)

    def post(self, path, body=None, **kw):
        return self.request("POST", path, body or {}, **kw)

    def patch(self, path, body):
        return self.request("PATCH", path, body)

    def put(self, path, body):
        return self.request("PUT", path, body)

    def upload(self, kind: str, data: bytes | None = None, *, declared: int | None
               = None, **query) -> tuple[int, dict]:
        """``POST /api/upload/<kind>`` — the one body in this surface that is
        not JSON.  ``declared`` lies about ``Content-Length`` on purpose, which
        is the only way to test the cap without sending 64 MB."""
        from urllib.parse import urlencode

        conn = HTTPConnection("127.0.0.1", self.port, timeout=60)
        head = {**self.head,
                "Content-Type": "application/octet-stream",
                "Content-Length": str(len(data or b"") if declared is None
                                      else declared)}
        path = f"/api/upload/{kind}"
        if "token" in query:            # the wire name for a staged upload
            query["upload"] = query.pop("token")
        if query:
            path += "?" + urlencode({k: v for k, v in query.items()
                                     if v is not None})
        try:
            conn.request("POST", path, body=data or b"", headers=head)
            response = conn.getresponse()
            raw = response.read()
            try:
                return response.status, json.loads(raw)
            except ValueError:
                return response.status, {"raw": raw.decode("utf-8", "replace")}
        finally:
            conn.close()


@pytest.fixture
def blank(state_dir):
    """A server with no project open — the state the app boots in."""
    session = GuiSession(state_dir=state_dir)
    httpd = _start(session)
    try:
        yield session, Client(httpd.server_address[1], httpd.key.value)
    finally:
        session.close()
        httpd.shutdown()
        httpd.server_close()


@pytest.fixture(scope="module")
def fitted(tmp_path_factory, pattern_file, state_dir):
    """One real refinement driven end-to-end over HTTP, shared by the readers.

    Recording is switched **on** for this fixture. The suite declines it
    globally (``conftest``), and a GUI session with it off is not the thing the
    two reader tests below are about: since WP-1403 the project's event log is
    written by the recorder ``Project.fit`` defaults into ``live/``, and with
    recording off a GUI run writes no log at all. Restored afterwards, so no
    other module inherits it.
    """
    from rietx import runs

    project = _project(tmp_path_factory.mktemp("gui-fit") / "sample.rex", pattern_file)
    session = GuiSession(project, state_dir=state_dir)
    httpd = _start(session)
    client = Client(httpd.server_address[1], httpd.key.value)
    was = runs.set_enabled(True)

    status, run = client.post("/api/run", {"kind": "fit"})
    assert status == 200, run
    assert run["state"] == "running"
    _wait_idle(client)
    state = client.get("/api/run/state")[1]
    assert state["run"]["status"] == "converged", state
    # the visual gate the numbers cannot be (CLAUDE.md, Tests)
    OUT.mkdir(exist_ok=True)
    project.refinement.result_.plot(path=str(OUT / "gui_server_fit.png"))
    try:
        yield session, client, project
    finally:
        runs.set_enabled(was)
        session.close()
        httpd.shutdown()
        httpd.server_close()


def _wait_idle(client: Client, timeout: float = 120.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        state = client.get("/api/run/state")[1]
        if state["state"] == "idle":
            return state
        time.sleep(0.02)
    raise AssertionError("run did not finish")


# ----------------------------------------------------------------------
# the surface itself
# ----------------------------------------------------------------------
def test_capabilities_is_the_package_answer_verbatim(blank):
    """One authority: the route must not paraphrase ``rietx.capabilities()``."""
    _, client = blank
    status, payload = client.get("/api/capabilities")
    assert status == 200
    assert payload == rx.capabilities().model_dump(mode="json")


def test_version_and_recent_work_without_a_project(blank):
    _, client = blank
    status, payload = client.get("/api/version")
    assert status == 200 and payload["package_version"] == rx.capabilities(
    ).package_version
    assert payload["project"] is None
    assert client.get("/api/recent")[0] == 200


@pytest.fixture
def app_settings(tmp_path):
    """A server whose **app** state directory is this test's own.

    The settings store is a file in that directory and the module's ``blank``
    shares one across the whole module — so a test that asserts an empty store
    over it would be asserting test *order*, which ``pytest-randomly`` falsifies
    sooner or later.  Its own directory is the fix that does not depend on
    anyone remembering to clean up.
    """
    session = GuiSession(state_dir=tmp_path / "state")
    httpd = _start(session)
    try:
        yield session, Client(httpd.server_address[1], httpd.key.value)
    finally:
        session.close()
        httpd.shutdown()
        httpd.server_close()


def test_app_settings_are_the_persons_and_outlive_the_project(app_settings, tmp_path,
                                                              pattern_file):
    """WP-1044 — `/api/settings` is a second `ui` dict, at app scope.

    The line between the two is what the key is *about*: a column width is a
    fact about a project (it has four phases), a theme is a fact about the
    person.  Putting the theme in ``ProjectDoc.ui`` made ``readUi`` re-read it
    per project, so choosing dark and opening a second project came back
    ``system`` — measured in a browser, which is where it was reported.
    """
    session, client = app_settings
    assert client.get("/api/settings") == (200, {"ui": {}})

    status, payload = client.post("/api/settings", {"ui": {"theme": "dark"}})
    assert status == 200 and payload == {"ui": {"theme": "dark"}}
    # merges at the top level and persists on the verb, exactly as the
    # project's own `ui` does — one grammar for both scopes
    assert client.post("/api/settings", {"ui": {"other": 1}})[1] == {
        "ui": {"theme": "dark", "other": 1}}
    assert client.post("/api/settings", {"ui": {"other": None}})[1] == {
        "ui": {"theme": "dark"}}

    # …and it is the *store* that holds it, not this session: opening a project
    # in a fresh session over the same state directory still answers dark
    _project(tmp_path / "settings.rex", pattern_file)
    other = GuiSession(state_dir=session.state_dir)
    other.project_open({"path": str(tmp_path / "settings.rex")})
    assert other.settings() == {"ui": {"theme": "dark"}}
    assert other.project_doc()["doc"]["ui"] == {}       # and the project has no say
    other.close()

    status, payload = client.post("/api/settings", {"theme": "dark"})
    assert status == 400 and payload["error"]["where"] == ["theme"]


def _at_once(calls) -> None:
    """Every call on its own thread, all let go together; the first failure is raised."""
    gate = threading.Barrier(len(calls))
    failed: list[BaseException] = []

    def run(call):
        gate.wait()
        try:
            call()
        except BaseException as exc:  # noqa: BLE001 - reported on the test's thread
            failed.append(exc)

    threads = [threading.Thread(target=run, args=(call,)) for call in calls]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    if failed:
        raise failed[0]


def test_settings_changed_at_once_are_all_kept(app_settings, monkeypatch):
    """WP-2378: each change reads the file, merges and writes it, so two that
    overlapped kept only the later one. ``rietx watch``'s theme button writes the
    same file, through ``theme.set_theme_choice``."""
    session, client = app_settings
    monkeypatch.setenv("RIETX_STATE_DIR", str(session.state_dir))
    session.state_dir.mkdir()
    (session.state_dir / "settings.json").write_text('{"other": 1}', encoding="utf-8")
    for turn in range(5):
        keys = {f"k{i}": turn for i in range(8)}
        choice = "dark" if turn % 2 else "light"
        _at_once([lambda k=k: client.post("/api/settings", {"ui": {k: turn}}) for k in keys]
                 + [lambda: theme.set_theme_choice(choice)])
        assert client.get("/api/settings")[1]["ui"] == {**keys, "theme": choice}
    # what neither writer knows is kept, and no half-written file is left behind
    stored = json.loads((session.state_dir / "settings.json").read_text(encoding="utf-8"))
    assert stored["other"] == 1
    assert not list(session.state_dir.glob("*.tmp"))


def test_recent_rows_removed_at_once_all_go(app_settings, tmp_path):
    """WP-2378: the recent list is changed the same way, so of two rows removed
    together one came back."""
    session, client = app_settings
    session.state_dir.mkdir()
    for turn in range(5):
        rows = [{"path": str(tmp_path / f"{turn}-{i}.rex"), "opened_utc": "", "phases": []}
                for i in range(8)]
        (session.state_dir / "recent.json").write_text(json.dumps(rows), encoding="utf-8")
        _at_once([lambda r=r: client.post("/api/recent/remove", {"path": r["path"]})
                  for r in rows])
        assert client.get("/api/recent")[1]["recent"] == []


def test_app_settings_survive_an_unreadable_store(app_settings):
    """A mangled or unwritable file is an empty setting, never a boot failure."""
    session, client = app_settings
    session.state_dir.mkdir(parents=True, exist_ok=True)
    (session.state_dir / "settings.json").write_text("{not json", encoding="utf-8")
    assert client.get("/api/settings") == (200, {"ui": {}})
    # a list where a dict belongs is the same answer, not a 500
    (session.state_dir / "settings.json").write_text('{"ui": []}', encoding="utf-8")
    assert client.get("/api/settings") == (200, {"ui": {}})
    assert client.post("/api/settings", {"ui": {"theme": "light"}})[1] == {
        "ui": {"theme": "light"}}


def test_project_verbs_refuse_before_a_project_is_open(blank):
    """``NO_PROJECT`` rather than a 500 or an empty table."""
    _, client = blank
    for method, path in (("GET", "/api/params"), ("GET", "/api/plan"),
                         ("GET", "/api/plan/resolve"),
                         ("GET", "/api/history"), ("GET", "/api/result"),
                         ("POST", "/api/run"), ("GET", "/api/project")):
        status, payload = client.request(method, path, {} if method == "POST" else None)
        assert status == 409, (path, status, payload)
        assert payload["error"]["code"] == "NO_PROJECT"


@pytest.mark.parametrize("method, path", sorted(k for k in ROUTES if k[0] != "GET"))
def test_a_body_key_no_verb_reads_is_refused_by_name(keyed, method, path):
    """A key that is dropped answers 200 for an edit that did not happen. Asked of
    every route that takes a body, so a new one meets it too."""
    status, payload = keyed(method, path, {"zzz": 1})
    assert status == 400, payload
    assert "zzz" in payload["error"]["message"]
    assert payload["error"]["where"] == ["zzz"]


@pytest.fixture(scope="module")
def keyed(tmp_path_factory, pattern_file, state_dir):
    """A project's window that a page asks, since a script may not ask them all."""
    root = tmp_path_factory.mktemp("gui-keys")
    session = GuiSession(_project(root / "keys.rex", pattern_file), state_dir=state_dir)
    httpd = _start(session)
    client = Client(httpd.server_address[1], httpd.key.value)
    page = {"Origin": f"http://127.0.0.1:{httpd.server_address[1]}"}
    try:
        yield lambda method, path, body: client.request(method, path, body, headers=page)
    finally:
        session.close()
        httpd.shutdown()
        httpd.server_close()


@pytest.mark.parametrize("path, body, stranger", [
    ("/api/params", {"values": {}, "value": {"phases.0.cell.a": 4.2}}, "value"),
    ("/api/params", {"variables": {"b": {"value": 1.0, "vary": True}}}, "b"),
    ("/api/params", {"restraints": {"phases.0.cell.a": {
        "target": 4.0, "sigma": 0.1, "weight": 9}}}, "phases.0.cell.a"),
])
def test_an_edit_misnamed_beside_a_read_one_changes_nothing(blank, tmp_path, pattern_file,
                                                            path, body, stranger):
    session, client = blank
    project = _open(session, tmp_path / "s.rex", pattern_file)
    before = len(project.history)
    status, payload = client.patch(path, body)
    assert status == 400, payload
    assert stranger in json.dumps(payload["error"])
    assert len(project.history) == before


def test_a_run_and_a_plan_are_named_once(blank, tmp_path, pattern_file):
    session, client = blank
    _open(session, tmp_path / "s.rex", pattern_file)
    status, payload = client.post("/api/run", {"kind": "stage", "plan": "profile_only",
                                               "stage": {"name": "s", "turn_on": []}})
    assert (status, payload["error"]["where"]) == (400, ["plan"])
    status, payload = client.put("/api/plan", {"preset": "profile_only", "saved": "x"})
    assert (status, payload["error"]["where"]) == (400, ["preset", "saved"])


def test_host_header_is_checked(blank):
    """A page on another origin must not be able to drive this server."""
    _, client = blank
    status, payload = client.get("/api/version",
                                 headers={"Host": "rietx.example.com"})
    assert status == 403
    assert payload["error"]["code"] == "FORBIDDEN_HOST"
    # …and the rebinding case, where Host *is* loopback but the page is not
    status, payload = client.get("/api/version",
                                 headers={"Origin": "http://evil.example"})
    assert status == 403


def test_the_reserved_routes_all_came_live(blank):
    """WP-1027 filled in the last reserved family; the table is empty.

    The routes it owned now answer as live verbs — a blank session refuses
    with its own 409 (``NO_PROJECT``), never with ``NOT_IMPLEMENTED`` — and
    the mechanism stays for the next reserved surface.
    """
    assert RESERVED_ROUTES == {}
    _, client = blank
    for method, path in (("GET", "/api/peaks"), ("POST", "/api/index"),
                         ("GET", "/api/index/result"),
                         ("POST", "/api/index/adopt")):
        status, payload = client.request(method, path, body={})
        assert status == 409, (method, path, payload)
        assert payload["error"]["code"] == "NO_PROJECT", (method, path)


def test_no_route_is_declared_twice(blank):
    """A path may be live, reserved or an upload — never two of the three.

    Three tables now, because an upload's body is bytes rather than JSON
    (WP-1014); together they are still the complete wire surface, which is the
    property this asserts.
    """
    assert not set(ROUTES) & set(RESERVED_ROUTES)
    assert not set(UPLOAD_ROUTES) & set(ROUTES)
    assert not set(UPLOAD_ROUTES) & set(RESERVED_ROUTES)


def test_the_built_app_is_served_and_plotly_is_not(blank):
    """With the committed dist present (WP-1010), ``/`` is the real app.

    ``/plotly.js`` was served out of the installed package until the last
    panel drawing with it left (WP-1461 the charts, WP-1462 the structure
    viewer), so the page runs nothing the dist does not hold.
    """
    _, client = blank
    status, payload = client.get("/")
    assert status == 200
    assert 'src="/assets/app.js"' in payload["raw"]
    assert client.get("/assets/app.js")[0] == 200
    assert client.get("/assets/app.css")[0] == 200
    assert client.get("/plotly.js")[0] == 404
    assert client.get("/assets/nope.js")[0] == 404


def test_one_page_is_served_and_next_is_gone(blank):
    """Since the swap `/` is the only page, and its old address is gone (WP-2378).

    `/next` served the rebuilt page beside the first one until the swap. It
    does not redirect: nobody outside the project kept it, and `--new`, which
    opened it, is gone too.
    """
    from rietx.gui.server import main

    _, client = blank
    for path in ("/next", "/next/"):
        assert client.get(path)[0] == 404, path
    assert client.get("/index.html")[0] == 200
    with pytest.raises(SystemExit):
        main(["--new", "--no-open"])


def test_the_placeholder_explains_itself_when_the_dist_is_absent(blank, tmp_path,
                                                                monkeypatch):
    """A checkout without the built assets must still say what is going on."""
    from rietx.gui import server as server_module

    _, client = blank
    monkeypatch.setattr(server_module, "STATIC_DIR", tmp_path / "nothing-here")
    status, payload = client.get("/")
    assert status == 200 and "rietx gui" in payload["raw"]
    assert "WP-1010" in payload["raw"]


def test_asset_paths_cannot_escape_the_static_directory(blank):
    _, client = blank
    status, _ = client.get("/../../../../etc/passwd")
    assert status in (400, 404)


# ----------------------------------------------------------------------
# project lifecycle
# ----------------------------------------------------------------------
def test_new_open_and_recent_round_trip(blank, tmp_path, pattern_file):
    session, client = blank
    structure, ins = perturbed_models()
    root = tmp_path / "made_over_http.rex"
    status, payload = client.post("/api/project/new", {
        "path": str(root), "pattern": str(pattern_file),
        "structure": structure.model_dump(mode="json"),
        "instrument": ins.model_dump(mode="json"),
        "plan": "mccusker_default", "ui": {"disclosure": "simple"}})
    assert status == 200, payload
    assert payload["data"]["has_sigma"] is True      # the file's esds, not Poisson
    assert payload["doc"]["ui"] == {"disclosure": "simple"}
    assert payload["n_nodes"] == 1 and payload["head"] == "n0000"

    # a fresh session opens what the first one wrote, and remembers it
    other = GuiSession(state_dir=session.state_dir)
    assert other.project_open({"path": str(root)})["path"] == str(root)
    assert str(root) in [entry["path"] for entry in other.recent()]

    status, payload = client.post("/api/project/open", {"path": str(tmp_path)})
    assert status == 400 and payload["error"]["code"] == "PROJECT_ERROR"


def test_the_recent_list_keeps_a_fixed_number(tmp_path, pattern_file):
    """The oldest entry goes when one more is opened (WP-2386); its project stays."""
    from rietx.gui.session import _MAX_RECENT

    state = tmp_path / "state"
    state.mkdir()
    old = [{"path": str(tmp_path / f"p{i:02d}.rex")} for i in range(_MAX_RECENT)]
    (state / "recent.json").write_text(json.dumps(old), encoding="utf-8")
    root = tmp_path / "new.rex"
    _project(root, pattern_file)
    session = GuiSession(state_dir=state)
    session.project_open({"path": str(root)})
    names = [row["name"] for row in session.recent()]
    session.close()
    assert len(names) == _MAX_RECENT
    assert names[0] == "new.rex" and names[-1] == f"p{_MAX_RECENT - 2:02d}.rex"


def test_a_moved_project_stays_on_the_recent_list_until_removed(tmp_path, pattern_file):
    """The start screen lists a moved project as "Not found" beside Locate…
    and Remove from list (WP-2131), so the list keeps it and says so, and
    carries each phase with its space group as written at the last open."""
    session = GuiSession(state_dir=tmp_path / "state")
    kept, moved = tmp_path / "kept.rex", tmp_path / "moved.rex"
    for root in (kept, moved):
        _project(root, pattern_file)
        session.project_open({"path": str(root)})
    session.close()
    moved.rename(tmp_path / "elsewhere.rex")

    other = GuiSession(state_dir=tmp_path / "state")
    rows = {Path(r["path"]).name: r for r in other.recent()}
    assert rows["moved.rex"]["missing"] is True
    assert rows["kept.rex"]["missing"] is False
    phase = rx.Project.open(kept).refinement.structure.phases[0]
    assert rows["kept.rex"]["phases"] == [[phase.name, phase.space_group]]

    httpd = _start(other)
    try:
        status, payload = Client(httpd.server_address[1], httpd.key.value).post(
            "/api/recent/remove", {"path": str(moved)})
    finally:
        httpd.shutdown()
        httpd.server_close()
    assert status == 200
    assert [Path(r["path"]).name for r in payload["recent"]] == ["kept.rex"]
    # removing what the list does not hold changes nothing and is no error
    assert other.recent_remove({"path": str(moved)})["recent"] == payload["recent"]
    assert (tmp_path / "elsewhere.rex" / "project.json").is_file()  # untouched
    other.close()


def test_a_launch_reopens_the_last_project_or_stays_on_the_start_screen(
        tmp_path, pattern_file):
    """VS Code's and JetBrains' rule, adopted in round 9 (WP-2131): a launch
    with no project named returns to the last one, and a head that has moved
    leaves the session empty rather than failing the launch."""
    state = tmp_path / "state"
    root = tmp_path / "last.rex"
    _project(root, pattern_file)
    first = GuiSession(state_dir=state)
    first.project_open({"path": str(root)})
    first.close()

    again = GuiSession(state_dir=state)
    assert again.reopen_last() == str(root)
    assert again.project is not None and again.project.path == root
    again.close()

    root.rename(tmp_path / "gone.rex")
    empty = GuiSession(state_dir=state)
    assert empty.reopen_last() is None and empty.project is None
    assert GuiSession(state_dir=tmp_path / "fresh").reopen_last() is None


def test_rietx_gui_with_no_project_reopens_the_last_one(cli, tmp_path, pattern_file):
    main, seen = cli
    state = tmp_path / "state"
    root = tmp_path / "last.rex"
    _project(root, pattern_file)
    first = GuiSession(state_dir=state)
    first.project_open({"path": str(root)})
    first.close()
    assert main(["--no-open", "--state-dir", str(state)]) == 0
    assert seen["session"].project.path == root


def test_a_list_of_structure_forms_is_one_structure(blank, tmp_path, pattern_file):
    """The New project dialog lists several phases (WP-2131): the structure
    argument takes a list of the other forms, concatenated in order, and a
    typed cell anywhere in it refuses rietveld as a lone one does."""
    session, client = blank
    cells = [{"space_group": "P m -3 m", "cell": {"a": 4.160}, "name": "LaB6"},
             {"space_group": "F m -3 m", "cell": {"a": 5.463}, "name": "CaF2"}]
    body = {"pattern": str(pattern_file), "structure": cells,
            "instrument": {"preset": "debye_scherrer", "wavelength": 0.4139}}
    status, payload = client.post("/api/project/new", {
        **body, "path": str(tmp_path / "rv.rex"), "mode": "rietveld"})
    assert status == 400 and payload["error"]["where"] == ["mode"]
    status, payload = client.post("/api/project/new", {
        **body, "path": str(tmp_path / "two.rex"), "mode": "lebail"})
    assert status == 200, payload
    assert payload["n_phases"] == 2
    assert [p.name for p in session.project.refinement.structure.phases] \
        == ["LaB6", "CaF2"]


def test_unnamed_typed_cells_in_one_create_get_distinct_names(blank, tmp_path,
                                                              pattern_file):
    """The dialog sends no name for a typed cell, and two of them were both
    "phase" (WP-2131 review finding 8). In a list each unnamed one takes its
    place in the joined list, phase_N as the CIF reader names an unnamed
    block; a name given is kept, and a lone cell stays "phase"."""
    session, client = blank
    cells = [{"space_group": "P m -3 m", "cell": {"a": 4.160}},
             {"space_group": "F m -3 m", "cell": {"a": 5.463}, "name": "CaF2"},
             {"space_group": "F m -3 m", "cell": {"a": 5.431}}]
    status, payload = client.post("/api/project/new", {
        "pattern": str(pattern_file), "structure": cells, "mode": "lebail",
        "path": str(tmp_path / "three.rex"),
        "instrument": {"preset": "debye_scherrer", "wavelength": 0.4139}})
    assert status == 200, payload
    assert [p.name for p in session.project.refinement.structure.phases] \
        == ["phase_1", "CaF2", "phase_3"]
    status, payload = client.post("/api/project/new", {
        "pattern": str(pattern_file), "structure": cells[0], "mode": "lebail",
        "path": str(tmp_path / "one.rex"),
        "instrument": {"preset": "debye_scherrer", "wavelength": 0.4139}})
    assert status == 200, payload
    assert [p.name for p in session.project.refinement.structure.phases] == ["phase"]


def test_a_species_refused_in_a_list_names_its_place_in_the_project(
        blank, tmp_path, pattern_file):
    """The list form joins its members before the species check, so a refused
    atom's path carries its phase index in the joined list, never in its own
    form: the second member's atom is phases.1, not phases.0."""
    from rietx.schemas.structure import lebail_scaffold

    _session, client = blank
    bad = lebail_scaffold("F m -3 m", [5.463, 5.463, 5.463, 90, 90, 90],
                          name="bad").model_dump(mode="json")
    bad["phases"][0]["atoms"][0]["species"] = "Xx"
    status, payload = client.post("/api/project/new", {
        "pattern": str(pattern_file), "mode": "lebail",
        "structure": [{"space_group": "P m -3 m", "cell": {"a": 4.160}}, bad],
        "path": str(tmp_path / "species.rex"),
        "instrument": {"preset": "debye_scherrer", "wavelength": 0.4139}})
    assert status == 400, payload
    assert payload["error"]["code"] == "UNKNOWN_SPECIES"
    assert payload["error"]["where"] == ["phases.1.atoms.X.species"]
    assert not (tmp_path / "species.rex").exists()   # refused before anything is made


def test_a_list_member_s_structure_restraints_are_refused_not_dropped(
        blank, tmp_path, pattern_file):
    """The join keeps each member's phases and nothing else, so a member's
    ``Structure.restraints`` (WP-1942) would vanish without a word; their phase
    indices count within the member, and nothing re-keys them yet (#1653).
    Refused, naming the member; the same member with no rows joins as before,
    and alone (not in a list) it keeps its rows."""
    from rietx.schemas.structure import lebail_scaffold

    session, client = blank
    member = lebail_scaffold("F m -3 m", [5.463, 5.463, 5.463, 90, 90, 90],
                             name="CaF2").model_dump(mode="json")
    member["restraints"] = [{"terms": [["phases.0.cell.a", 1.0]],
                             "target": 5.463, "sigma": 0.01}]
    cell = {"space_group": "P m -3 m", "cell": {"a": 4.160}, "name": "LaB6"}
    body = {"pattern": str(pattern_file), "mode": "lebail",
            "instrument": {"preset": "debye_scherrer", "wavelength": 0.4139}}

    status, payload = client.post("/api/project/new", {
        **body, "structure": [cell, member], "path": str(tmp_path / "rows.rex")})
    assert status == 400, payload
    error = payload["error"]
    assert error["where"] == ["structure.1.restraints"]
    for words in ("structure member 1", "'CaF2'", "1 structure-level restraint",
                  "cannot carry", "one inline structure"):
        assert words in error["message"], (words, error["message"])
    assert not (tmp_path / "rows.rex").exists()   # refused before anything is made

    for empty in ({**member, "restraints": []},
                  {k: v for k, v in member.items() if k != "restraints"}):
        status, payload = client.post("/api/project/new", {
            **body, "structure": [cell, empty],
            "path": str(tmp_path / f"joined{len(empty)}.rex")})
        assert status == 200, payload
        assert [p.name for p in session.project.refinement.structure.phases] \
            == ["LaB6", "CaF2"]

    status, payload = client.post("/api/project/new", {
        **body, "structure": member, "path": str(tmp_path / "alone.rex")})
    assert status == 200, payload
    kept = session.project.refinement.structure.restraints
    assert [r.terms for r in kept] == [[("phases.0.cell.a", 1.0)]]


def test_new_refuses_an_instrument_it_would_have_to_guess(blank, tmp_path,
                                                          pattern_file):
    """A default anode would put a wavelength nobody chose into every cell."""
    _, client = blank
    structure, _ = perturbed_models()
    status, payload = client.post("/api/project/new", {
        "path": str(tmp_path / "no_instrument.rex"),
        "pattern": str(pattern_file),
        "structure": structure.model_dump(mode="json")})
    assert status == 400
    assert payload["error"]["where"] == ["instrument"]


def test_open_surfaces_the_binding_message_it_refused_on(blank, tmp_path,
                                                          pattern_file):
    """Seven refusals, seven remedies — the GUI is where one gets read."""
    _, client = blank
    root = tmp_path / "edited.rex"
    _project(root, pattern_file)
    copied = root / pattern_file.name
    copied.write_text(copied.read_text(encoding="utf-8") + "90.0 1.0 1.0\n",
                      encoding="utf-8")
    status, payload = client.post("/api/project/open", {"path": str(root)})
    assert status == 400
    assert "has changed since the project was created" in payload["error"]["message"]
    assert "sha256" in payload["error"]["message"]


def test_open_says_what_the_readers_repaired(blank, tmp_path, pattern_file):
    """WP-1522: both readers' repairs reach the route, as `Diagnostic` dumps.

    A scan written high angle first is put in order by the pattern reader; a
    log aged to schema 0.16 has a phase scale's declared floor restored and an
    occupancy stored below its floor left unbounded.  Each changes how the
    next fit moves, and `Project` keeps them in memory only, so the document
    is the one place a person can learn of them before running.
    """
    from tests.test_project import _BARE, _age_log, _bare_occ

    session, client = blank
    clean = tmp_path / "clean.rex"
    _project(clean, pattern_file)
    status, doc = client.post("/api/project/open", {"path": str(clean)})
    assert status == 200
    assert (doc["data_diagnostics"], doc["history_diagnostics"]) == ([], [])

    lines = pattern_file.read_text(encoding="utf-8").splitlines()
    down = tmp_path / "down.xye"
    down.write_text("\n".join(reversed(lines)) + "\n", encoding="utf-8")
    root = tmp_path / "old.rex"
    project = _project(root, down)

    def edit(state):
        state["structure"]["phases"][0]["scale"].update(_BARE)
        _bare_occ(-2.0)(state)

    _age_log(project, "0.16", edit)

    status, doc = client.post("/api/project/open", {"path": str(root)})
    assert status == 200
    [scan] = doc["data_diagnostics"]
    assert scan["code"] == "PATTERN_SCAN_REVERSED" and "down.xye" in scan["message"]
    by_code = {d["code"]: d for d in doc["history_diagnostics"]}
    assert set(by_code) == {"DECLARED_RANGE_RESTORED", "DECLARED_RANGE_NOT_RESTORED"}
    restored = by_code["DECLARED_RANGE_RESTORED"]
    left = by_code["DECLARED_RANGE_NOT_RESTORED"]
    assert (restored["level"], restored["where"]) == ("info", ["phases.0.scale"])
    assert (left["level"], left["where"], left["value"]) == (
        "warning", ["phases.0.atoms.B.occ"], -2.0)
    assert "-2.0 in n0000" in left["message"]

    # each row says how it prints, from the filter the result's rows go
    # through (WP-2037), so the panel folds a read row as it folds a fit's
    from rietx.schemas.results import diagnostic_view
    read = session.project.data_diagnostics + session.project.history_diagnostics
    sent = {d["code"]: d for d in doc["data_diagnostics"] + doc["history_diagnostics"]}
    rows = diagnostic_view(read)
    assert len(rows) == len(sent) == 3
    for row in rows:
        item = sent[row.diagnostic.code]
        assert (item["full"], item["warning_under"]) == (row.full, list(row.warning_under))
    assert left["warning_under"] and not left["full"]
    assert not restored["warning_under"]

    # the session's own read, so a reload's GET says the same, item for item
    status, again = client.get("/api/project")
    assert status == 200
    assert again["data_diagnostics"] == doc["data_diagnostics"]
    assert again["history_diagnostics"] == doc["history_diagnostics"]


# ----------------------------------------------------------------------
# uploads and the import flow (WP-1014)
# ----------------------------------------------------------------------
DATA = Path(__file__).parent / "data"


@pytest.mark.parametrize("source, sent_as, reader, has_sigma", [
    # the .xye written by the module fixture — three columns, esd in the third
    (None, "synth.xye", "xy", True),
    # GSAS is recognised by its BANK record, so the suffix is free to lie: the
    # WP's own note is that ``.XRA`` has no parser and reads through this sniff
    (DATA / "11BM_NAC.fxye", "11BM_NAC.fxye", "gsas", True),
    (DATA / "11BM_NAC.fxye", "mystery.dat", "gsas", True),
    (DATA / "FAP.XRA", "FAP.XRA", "gsas", False),
    # pdCIF is the one format dispatched on its suffix, and the only one with
    # a reader *option*
    (DATA / "nist_srm660c_100a.cif", "nist.cif", "pdcif", True),
    # a vendor XML, claimed by its root element rather than its name; raw counts,
    # so no σ and the Poisson fallback is the correct answer
    (DATA / "panalytical_powder.xrdml", "renamed.txt", "xrdml", False),
    # the same format with a *derived* σ — one point behind a 188× attenuator,
    # whose σ genuinely could not come from the fallback
    (DATA / "panalytical_attenuator.xrdml", "panalytical_attenuator.xrdml",
     "xrdml", True),
    # two zip containers, told apart by their manifests rather than by the magic
    # bytes they share — and one of them uploaded under the other's extension
    (DATA / "rigaku_powder.rasx", "rigaku_powder.rasx", "rasx", False),
    (DATA / "bruker_absorber.brml", "mystery.rasx", "brml", True),
])
def test_an_upload_is_claimed_by_content_not_by_extension(
        blank, pattern_file, source, sent_as, reader, has_sigma):
    _, client = blank
    raw = (pattern_file if source is None else source).read_bytes()
    status, payload = client.upload("pattern", raw, filename=sent_as)
    assert status == 200, payload
    assert payload["format"]["name"] == reader
    assert payload["has_sigma"] is has_sigma
    assert payload["n_points"] > 100
    lo, hi = payload["two_theta_range"]
    assert lo < hi
    # the reader's own words travel, so a UI never restates the dispatch rule
    assert payload["format"]["sniff"]
    # …and a preview curve, so the file can be *looked at* before it is committed
    curve = payload["curve"]
    assert len(curve["two_theta"]) == len(curve["intensity"]) == curve["n_returned"]
    assert curve["n_returned"] <= payload["n_points"]
    assert payload["sha256"] == __import__("hashlib").sha256(raw).hexdigest()


@pytest.mark.parametrize("name,body,expect", [
    # a peak list is recognised in order to be declined (WP-1047)
    ("quartz.dif", b"Q\n D-SPACING INTENSITY H K L\n 4.2 16.0 1 0 0\n"
                   b" 3.3 100.0 1 0 1\n 2.4 9.0 1 1 0\n", "peak list"),
    # a binary file no longer reaches a decoder and dies as a codec error
    ("scan.png", b"\x89PNG\r\n\x1a\n" + bytes(range(256)) * 8,
     "not a powder pattern"),
    # a *Bruker* binary is now read (WP-1047 task 13), so a broken one is
    # refused by its own reader — a better message, and the case the matrix
    # used to stand in for with a fake RAW4 header
    ("d8.raw", b"RAW4.00\x00" + bytes(range(256)) * 8, "truncated"),
    # …and one this build knows the version of but does not read is named
    ("legacy.raw", b"RAW " + bytes(4000), "RAW version 1"),
])
def test_a_file_this_build_cannot_honestly_read_is_refused_by_name(
        blank, name, body, expect):
    """The upload route is where a stranger's file arrives, so it is where
    "we know what this is and it is the wrong kind of file" has to be a
    sentence rather than a 500."""
    _, client = blank
    status, payload = client.upload("pattern", body, filename=name)
    assert status == 400, payload
    # the page's sentence names the file, and Details keeps the reader's words
    assert name in payload["error"]["message"]
    assert expect in payload["error"]["details"][0]["said"]


def test_a_staged_pdcif_is_re_read_for_another_block_without_re_uploading(blank):
    """``block`` is why the *reader call* is part of a data reference (WP-1005).

    The certification file carries a measured and a calculated block with
    identical tags; picking one is a decision the wizard makes after seeing the
    preview, and re-sending 300 kB to change a radio button would be absurd.
    """
    _, client = blank
    raw = (DATA / "nist_srm660c_100a.cif").read_bytes()
    status, first = client.upload("pattern", raw, filename="nist.cif")
    assert status == 200 and first["metadata"]["block"].endswith("_meas")
    status, second = client.upload("pattern", token=first["upload"], block="calc")
    assert status == 200, second
    assert second["upload"] == first["upload"]     # the same staged bytes
    assert second["metadata"]["block"].endswith("_calc")
    assert second["reader_options"] == {"block": "calc"}


def test_the_preview_carries_what_the_reader_repaired(blank):
    """The wizard is where a human should see a repair — before the file
    becomes a project and its point order becomes everything downstream."""
    _, client = blank
    raw = b"30 3\n20 2\n10 1\n"
    status, preview = client.upload("pattern", raw, filename="down.xy")
    assert status == 200, preview
    assert [d["code"] for d in preview["diagnostics"]] == ["PATTERN_SCAN_REVERSED"]
    assert preview["two_theta_range"] == [10.0, 30.0]


def test_the_aniso_checkbox_is_offered_only_when_the_cif_carries_a_loop(blank):
    """The opt-in mirrors an invariant, so the UI has to know if it is inert."""
    _, client = blank
    plain = client.upload("cif", (DATA / "cod_1000055.cif").read_bytes(),
                          filename="lab6.cif")[1]
    assert plain["aniso_available"] is False
    assert plain["aniso"] is False
    assert plain["phases"][0]["n_aniso"] == 0
    assert plain["phases"][0]["space_group"] == "P m -3 m"

    status, off = client.upload("cif", (DATA / "cod_1000236.cif").read_bytes(),
                                filename="cryolite.cif")
    assert status == 200, off
    # the file *has* a loop and the default read still ignores it — reading a
    # file must not silently change what a plan frees (CLAUDE.md)
    assert off["aniso_available"] is True
    assert off["phases"][0]["n_aniso"] == 0
    assert all(atom["aniso"] is None for atom in off["structure"]["phases"][0]["atoms"])

    on = client.upload("cif", token=off["upload"], aniso="1")[1]
    assert on["aniso"] is True and on["phases"][0]["n_aniso"] > 0
    assert on["upload"] == off["upload"]


def test_an_uploaded_pattern_and_cif_commit_into_a_project(blank, tmp_path):
    """The second phase: tokens become a project, and the bytes are the ones sent."""
    session, client = blank
    pattern = (DATA / "11BM_NAC.fxye").read_bytes()
    pat = client.upload("pattern", pattern, filename="nac.fxye")[1]
    cif = client.upload("cif", (DATA / "cod_1000055.cif").read_bytes(),
                        filename="lab6.cif")[1]

    root = tmp_path / "imported.rex"
    status, payload = client.post("/api/project/new", {
        "path": str(root),
        "pattern": {"upload": pat["upload"]},
        "structure": {"upload": cif["upload"]},
        # the wizard sends a decision, not a wavelength: the package supplies
        # the physics (WP-0507's scale lives in one place)
        "instrument": {"preset": "debye_scherrer", "wavelength": 0.413909}})
    assert status == 200, payload
    assert payload["data"]["reader"] == "gsas"
    assert payload["data"]["n_points"] == pat["n_points"]
    # copied byte-for-byte, which is what makes the reader's esd column the
    # contract rather than a re-serialisation (WP-1005)
    assert (root / "nac.fxye").read_bytes() == pattern
    assert session.project.refinement.instrument.source.lines[0].wavelength.value == 0.413909
    assert session.project.refinement.structure.phases[0].space_group == "P m -3 m"


# ----------------------------------------------------------------------
# a project without a CIF: a typed cell (WP-1206)
# ----------------------------------------------------------------------
def test_spacegroup_route_names_the_free_cell_parameters(blank):
    """The wizard's cell form draws the boxes this route names, and no others.

    Project-free on purpose: it runs before any project exists.  The client
    holds no copy of the constraint rule, so this is where a form learns that
    ``R -3 c`` wants two numbers and ``P -1`` wants six.
    """
    _, client = blank
    status, facts = client.get("/api/spacegroup?space_group=R+-3+c")
    assert status == 200, facts
    assert facts["xhm"] == "R -3 c:H"
    assert facts["free_cell"] == ["a", "c"]
    assert facts["ties"] == {"b": "a"}
    assert facts["fixed_angles"] == {"alpha": 90.0, "beta": 90.0, "gamma": 120.0}
    assert facts["setting"] == "R -3 c:H is trigonal on hexagonal axes"

    # the setting, not the system: the same group on rhombohedral axes is a
    # different pair of boxes (WP-1036)
    assert client.get("/api/spacegroup?space_group=R+-3+c%3AR")[1]["free_cell"] \
        == ["a", "alpha"]

    status, payload = client.get("/api/spacegroup?space_group=P+m+-3+q")
    assert status == 404, payload
    assert payload["error"]["where"] == ["space_group"]
    assert "unknown space group symbol" in payload["error"]["message"]


def test_spacegroups_route_lists_every_setting_from_gemmi(blank):
    """The space-group dialog's list is gemmi's table, settings and all.

    Project-free like the lookup.  Every row resolves through the same
    ``get_spacegroup`` the change verb uses, to the ``xhm`` the row carries,
    so a row the list offers is a symbol the dialog accepts.  A symbol with
    two origin choices or two choices of axes is two rows, each saying which,
    so the list never settles the setting for the person (design Rule 1).
    """
    import gemmi

    from rietx.crystallography.symmetry import get_spacegroup

    _, client = blank
    status, payload = client.get("/api/spacegroups")
    assert status == 200, payload
    rows = payload["space_groups"]
    assert len(rows) == len(list(gemmi.spacegroup_table()))
    assert {r["number"] for r in rows} == set(range(1, 231))
    for r in rows:
        assert get_spacegroup(r["xhm"]).xhm() == r["xhm"], r
    by = {r["xhm"]: r for r in rows}
    assert by["P 63/m"] == {"number": 176, "xhm": "P 63/m", "short": "P63/m",
                            "system": "hexagonal", "setting": ""}
    assert [by[f"F d -3 m:{o}"]["setting"] for o in "12"] == ["origin choice 1", "origin choice 2"]
    assert [by[f"R -3 m:{a}"]["setting"] for a in "HR"] == ["hexagonal axes", "rhombohedral axes"]
    assert by["R -3 m:H"]["system"] == "trigonal"
    assert by["P 1 21/c 1"]["short"] == "P21/c"


def test_the_wizard_carries_the_files_optics_into_the_source(blank, tmp_path):
    """The form has no field for ``Source.kbeta``; the file's own optics fill it (WP-1539)."""
    session, client = blank
    xrdml = Path(__file__).parent / "data" / "panalytical_powder.xrdml"
    made = {}
    for name, instrument in (("file", {"preset": "bragg_brentano", "radiation": "CuKa",
                                       "goniometer_radius_mm": 240.0}),
                             ("own", {"preset": "bragg_brentano", "radiation": "CuKa",
                                      "goniometer_radius_mm": 240.0, "kbeta": "filter"})):
        status, payload = client.post("/api/project/new", {
            "path": str(tmp_path / f"{name}.rex"), "pattern": str(xrdml),
            "structure": {"space_group": "P m -3 m", "cell": {"a": 4.160}},
            "instrument": instrument, "mode": "lebail"})
        assert status == 200, payload
        made[name] = session.project.refinement.instrument.source.kbeta
    assert made == {"file": "mirror", "own": "filter"}

    # an instrument edit from a preset reads the project's own file the same way
    status, patched = client.patch("/api/instrument", {"instrument": {
        "preset": "bragg_brentano", "radiation": "CuKa", "goniometer_radius_mm": 240.0}})
    assert status == 200, patched
    assert session.project.refinement.instrument.source.kbeta == "mirror"


def test_a_typed_cell_creates_a_project_that_fits(blank, tmp_path, pattern_file):
    """A cell and a symbol are a project — no CIF anywhere in this test.

    The pattern is the module's synthetic LaB6, so the fit is a real one and
    ``a`` is recoverable; the WP's corundum example exercises the *shape* of a
    constrained cell in the test below, where fitting it against a LaB6 pattern
    would have asserted nothing.
    """
    session, client = blank
    root = tmp_path / "typed.rex"
    status, payload = client.post("/api/project/new", {
        "path": str(root), "pattern": str(pattern_file),
        "structure": {"space_group": "P m -3 m", "cell": {"a": 4.160},
                      "name": "LaB6"},
        "instrument": {"preset": "debye_scherrer", "wavelength": 0.4139},
        "mode": "lebail", "plan": "mccusker_default"})
    assert status == 200, payload
    assert payload["doc"]["mode"] == "lebail"

    phase = session.project.refinement.structure.phases[0]
    assert phase.name == "LaB6"
    assert [phase.cell.a.value, phase.cell.b.value, phase.cell.c.value] \
        == [4.160, 4.160, 4.160]
    assert len(phase.atoms) == 1

    # the mandatory dummy atom is *mode-fixed*, not locked — the distinction the
    # parameter surface exists to make (WP-1004)
    rows = {row["path"]: row for row in client.get("/api/params")[1]["parameters"]}
    atom = rows["phases.0.atoms.X.biso"]
    assert atom["refinable"] is False and atom["mode_fixed"] is True
    assert atom["locked"] is False

    assert client.post("/api/run", {"kind": "fit"})[0] == 200
    _wait_idle(client)
    state = client.get("/api/run/state")[1]
    assert state["run"]["status"] == "converged", state
    OUT.mkdir(exist_ok=True)
    session.project.refinement.result_.plot(path=str(OUT / "gui_typed_cell.png"))
    result = client.get("/api/result")[1]["result"]
    assert result["statistics"]["rwp"] < 0.10, result["statistics"]
    fitted = session.project.refinement.fitted_structure.phases[0].cell
    assert fitted.a.value == pytest.approx(4.15660, abs=5e-4)


def test_a_typed_cell_takes_only_what_the_symmetry_leaves_free(blank, tmp_path,
                                                               pattern_file):
    """Corundum: two numbers, and the other four derived rather than typed.

    A parameter the setting determines is refused, naming the field — which is
    what keeps a contradicting angle *unrepresentable* rather than caught two
    layers down by ``ParameterTable`` (WP-1206, WP-1014's coordinate-DOF rule).
    """
    session, client = blank
    # corundum, near SRM 676a's certified cell (tests/data/README.md)
    cell = {"a": 4.759091, "c": 12.991779}
    status, payload = client.post("/api/project/new", {
        "path": str(tmp_path / "corundum.rex"), "pattern": str(pattern_file),
        "structure": {"space_group": "R -3 c", "cell": cell},
        "instrument": {"preset": "debye_scherrer", "wavelength": 0.4139},
        "mode": "lebail"})
    assert status == 200, payload
    got = session.project.refinement.structure.phases[0].cell
    assert [got.a.value, got.b.value, got.c.value] == [4.759091, 4.759091, 12.991779]
    assert [got.alpha.value, got.beta.value, got.gamma.value] == [90.0, 90.0, 120.0]

    def refused(structure, **kw):
        status, payload = client.post("/api/project/new", {
            "path": str(tmp_path / "refused.rex"),
            "pattern": str(pattern_file), "structure": structure,
            "instrument": {"preset": "debye_scherrer", "wavelength": 0.4139},
            "mode": "lebail", **kw})
        assert status == 400, payload
        assert not (tmp_path / "refused.rex").exists()   # nothing half-created
        return payload["error"]

    error = refused({"space_group": "R -3 c", "cell": {**cell, "gamma": 119.0}})
    assert error["where"] == ["structure.cell"]
    assert "fixes gamma at 120" in error["message"]

    error = refused({"space_group": "R -3 c", "cell": {**cell, "b": 4.759091}})
    assert "ties b to a" in error["message"]

    error = refused({"space_group": "R -3 c", "cell": {"a": 4.759091}})
    assert "missing c" in error["message"]

    error = refused({"space_group": "P m -3 q", "cell": {"a": 4.0}})
    assert error["where"] == ["structure.space_group"]
    assert "unknown space group symbol" in error["message"]

    error = refused({"space_group": "P m -3 m", "cell": {"a": "wide"}})
    assert error["where"] == ["structure.cell.a"]

    error = refused({"space_group": "P m -3 m", "cell": [4.0] * 6})
    assert error["where"] == ["structure.cell"]


def test_a_typed_cell_refuses_an_unphysical_number_at_the_boundary(blank, tmp_path,
                                                                   pattern_file):
    """`Parameter` has no positivity rule, so this is the layer that must.

    A zero or negative edge validates fine and dies at *stage compile*, a long
    way from the box it was typed in — the same reason the species check sits
    here.  `NaN` is worse than wrong: it reaches `Parameter`'s bounds check and
    comes back as a 500 with an empty `where` unless it is caught first.
    """
    _, client = blank

    def refused(cell):
        status, payload = client.post("/api/project/new", {
            "path": str(tmp_path / "bad.rex"), "pattern": str(pattern_file),
            "structure": {"space_group": "P -1", "cell": cell},
            "instrument": {"preset": "debye_scherrer", "wavelength": 0.4139},
            "mode": "lebail"})
        assert status == 400, payload      # never a 500
        assert not (tmp_path / "bad.rex").exists()
        return payload["error"]

    good = {"a": 4.0, "b": 5.0, "c": 6.0,
            "alpha": 90.0, "beta": 90.0, "gamma": 90.0}
    for bad, where, says in (
            ({**good, "a": 0}, "structure.cell.a", "greater than zero"),
            ({**good, "b": -5.0}, "structure.cell.b", "greater than zero"),
            ({**good, "c": "NaN"}, "structure.cell.c", "finite"),
            ({**good, "a": "Infinity"}, "structure.cell.a", "finite"),
            ({**good, "gamma": 180.0}, "structure.cell.gamma", "less than 180"),
    ):
        error = refused(bad)
        assert error["where"] == [where], (bad, error)
        assert says in error["message"], (bad, error)

    # a typo'd key is the caller's real mistake and is reported *before* the
    # cell, or they are sent to a field that is not what they got wrong
    status, payload = client.post("/api/project/new", {
        "path": str(tmp_path / "bad.rex"), "pattern": str(pattern_file),
        "structure": {"space_group": "P -1", "cell": {"a": 0}, "atoms": []},
        "instrument": {"preset": "debye_scherrer", "wavelength": 0.4139},
        "mode": "lebail"})
    assert status == 400 and payload["error"]["where"] == ["structure.atoms"]


def test_a_typed_cell_cannot_replace_a_rietveld_project_s_structure(blank, tmp_path,
                                                                    pattern_file):
    """`_as_structure` is one boundary, so the new form reaches PATCH too.

    Same consequence as at creation — a scaffold's only atom is a dummy — so it
    carries `project_new`'s own refusal rather than flipping the mode, which is
    `index_adopt`'s to do and only because the caller there chose a candidate.
    """
    session, client = blank
    root = tmp_path / "patched.rex"
    _open(session, root, pattern_file)
    assert session.project.doc.mode == "rietveld"

    cell = {"space_group": "P m -3 m", "cell": {"a": 4.16}}
    status, payload = client.patch("/api/structure", {"structure": cell})
    assert status == 400, payload
    assert payload["error"]["where"] == ["mode"]
    # the model is untouched: still the real LaB6, not a dummy carbon
    assert len(session.project.refinement.structure.phases[0].atoms) == 2

    # in lebail the same swap is ordinary
    assert client.post("/api/project", {"mode": "lebail"})[0] == 200
    status, payload = client.patch("/api/structure", {"structure": cell})
    assert status == 200, payload
    assert len(session.project.refinement.structure.phases[0].atoms) == 1


def test_a_typed_cell_refuses_rietveld_rather_than_overriding_it(blank, tmp_path,
                                                                 pattern_file):
    """A dummy carbon is not a structure, and a chosen mode is not ours to change.

    Adopt *does* set the mode, because there the caller chose a candidate; here
    they chose a mode, and silently replacing it would be the one thing this
    package refuses to do to a number somebody typed.
    """
    _, client = blank
    body = {
        "path": str(tmp_path / "rietveld.rex"), "pattern": str(pattern_file),
        "structure": {"space_group": "P m -3 m", "cell": {"a": 4.16}},
        "instrument": {"preset": "debye_scherrer", "wavelength": 0.4139}}
    status, payload = client.post("/api/project/new", {**body, "mode": "rietveld"})
    assert status == 400 and payload["error"]["where"] == ["mode"]
    # and the default is rietveld, so leaving it out is the same refusal
    assert client.post("/api/project/new", body)[0] == 400
    assert not (tmp_path / "rietveld.rex").exists()
    status, payload = client.post("/api/project/new", {**body, "mode": "pawley"})
    assert status == 200, payload
    # the phase carries the choice and the whole-fit mode stays (WP-2393)
    assert payload["method"] == "pawley" and payload["doc"]["mode"] == "rietveld"


def test_a_file_that_does_not_parse_leaves_nothing_behind(blank, tmp_path):
    """Two-phase means the failure is a message, not a directory to clean up."""
    _, client = blank
    status, payload = client.upload("cif", b"this is not a CIF\n",
                                    filename="notes.cif")
    assert status == 400, payload
    assert payload["error"]["code"] == "UPLOAD_INVALID"
    # the parser's own complaint, with its line and column…
    said = payload["error"]["details"][0]["said"]
    assert "expected block header" in said
    # …and the staging path replaced by the name the client sent
    assert "notes.cif" in said
    # the real prefix, imported rather than spelled: a copy of it here would go
    # quiet — not red — the day the prefix changes (WP-1062)
    assert UPLOAD_DIR_PREFIX not in said
    assert UPLOAD_DIR_PREFIX not in payload["error"]["message"]

    status, payload = client.upload("pattern", b"\x00\x01\x02\x03", filename="x.xye")
    assert status == 400 and payload["error"]["code"] == "UPLOAD_INVALID"
    assert not list(tmp_path.iterdir())


def test_uploads_refuse_a_filename_that_is_a_path_and_a_body_that_is_a_claim(blank):
    _, client = blank
    raw = (DATA / "cod_1000055.cif").read_bytes()
    # a filename is data: reduced to its leaf rather than trusted
    payload = client.upload("cif", raw, filename="../../../etc/lab6.cif")[1]
    assert payload["filename"] == "lab6.cif"
    assert client.upload("cif", raw, filename="..")[0] == 400
    assert client.upload("cif", raw)[0] == 400            # no filename at all
    assert client.upload("cif", b"")[0] == 400            # no body and no token
    assert client.upload("nonsense", raw, filename="a.cif")[0] == 404

    # the cap is checked against the *declared* length, before a byte is read
    status, payload = client.upload("cif", raw, declared=99 * 1024 * 1024,
                                    filename="huge.cif")
    assert status == 413 and payload["error"]["code"] == "UPLOAD_TOO_LARGE"

    # a token is typed: a pattern's token is not a structure
    pat = client.upload("pattern", (DATA / "11BM_NAC.fxye").read_bytes(),
                        filename="nac.fxye")[1]
    status, payload = client.upload("cif", token=pat["upload"])
    assert status == 400 and "staged as a pattern" in payload["error"]["message"]
    assert client.upload("cif", token="deadbeef")[0] == 404


def test_the_upload_cap_is_the_byte_after_it_and_far_from_any_committed_file(blank):
    """``MAX_UPLOAD_BYTES`` from both sides.  One byte over is refused off the
    declared length alone, naming both numbers, so the person reads how far
    over the file is.  The cap itself is accepted, and the largest pattern or
    structure in the repository is a tenth of it."""
    from rietx.gui.imports import MAX_UPLOAD_BYTES, UploadStore, UploadTooLarge

    _, client = blank
    over = MAX_UPLOAD_BYTES + 1
    # four bytes are sent under the claim, so an answer means no body was read
    status, payload = client.upload("pattern", b"1 2\n", declared=over,
                                    filename="huge.xy")
    assert status == 413 and payload["error"]["code"] == "UPLOAD_TOO_LARGE"
    said = payload["error"]["details"][0]["said"]
    assert str(over) in said and str(MAX_UPLOAD_BYTES) in said
    # one byte over never reads as the limit itself
    assert "is 65 MB. The window loads files up to 64 MB." in payload["error"]["message"]

    store = UploadStore()
    try:
        full = bytes(MAX_UPLOAD_BYTES)
        assert store.stage("pattern", "full.xy", full).size == MAX_UPLOAD_BYTES
        with pytest.raises(UploadTooLarge, match="is 65 MB"):
            store.stage("pattern", "over.xy", full + b"0")
    finally:
        store.close()

    package = Path(rx.__file__).parent / "data"
    sizes = {p.name: p.stat().st_size for root in (DATA, package)
             for p in root.rglob("*") if p.is_file()}
    largest = max(sizes, key=sizes.get)
    assert sizes[largest] < MAX_UPLOAD_BYTES / 10, largest


def test_a_file_over_the_upload_cap_opens_by_the_way_its_refusal_names(
        blank, tmp_path, monkeypatch):
    """The refusal says to create the project by path from Python and open it in
    the window.  Both steps work on the file the upload refused."""
    from rietx.gui import imports, server

    source = DATA / "11BM_NAC.fxye"
    for module in (imports, server):
        monkeypatch.setattr(module, "MAX_UPLOAD_BYTES", 1_000_000)
    _, client = blank
    status, payload = client.upload("pattern", source.read_bytes(),
                                    filename=source.name)
    assert status == 413
    assert "Create the project in Python, then open it here." in payload["error"]["message"]
    said = payload["error"]["details"][0]["said"]
    assert "rietx.Project.create(" in said and "Open…" in said

    root = tmp_path / "big.rex"
    rx.Project.create(root, pattern=source,
                      instrument=rx.Instrument.debye_scherrer(0.4139))
    status, payload = client.post("/api/project/open", {"path": str(root)})
    assert status == 200, payload


def test_the_preview_curves_size_reaches_no_project(blank, tmp_path, monkeypatch):
    """``PREVIEW_POINTS`` thins the curve a wizard step draws and nothing else:
    the project committed from the same upload is the same at any of them."""
    from rietx.gui import imports

    session, client = blank
    raw = (DATA / "11BM_NAC.fxye").read_bytes()
    made = {}
    for points in (100, imports.PREVIEW_POINTS, 5000):
        monkeypatch.setattr(imports, "PREVIEW_POINTS", points)
        shown = client.upload("pattern", raw, filename="nac.fxye")[1]
        assert points / 2 < shown["curve"]["n_returned"] <= 2 * points
        status, payload = client.post("/api/project/new", {
            "pattern": {"upload": shown["upload"]}, "structure": None,
            "path": str(tmp_path / f"p{points}" / "nac.rex"),
            "instrument": {"preset": "debye_scherrer", "wavelength": 0.4139}})
        assert status == 200, payload
        project = session.project
        made[points] = (project.data_ref.model_dump_json(),
                        (project.path / project.data_ref.filename).read_bytes(),
                        project.refinement.structure.model_dump_json(),
                        project.refinement.instrument.model_dump_json(),
                        {k: v for k, v in shown.items()
                         if k not in ("upload", "curve", "suggested_project")})
    assert made[100] == made[900] == made[5000]


def test_a_preview_keeps_the_strongest_peak_of_a_long_scan(tmp_path):
    """One point in 40 000 carries the peak, and the thinned curve still has it."""
    from rietx.gui.imports import UploadStore, preview_pattern

    y = 100.0 + np.arange(40_000) % 7
    y[23_457] = 9e5
    text = "\n".join(f"{5 + 0.003 * i:.3f} {v:.0f}" for i, v in enumerate(y))
    store = UploadStore()
    try:
        shown = preview_pattern(store.stage("pattern", "long.xy", text.encode()))
    finally:
        store.close()
    curve = shown["curve"]
    assert shown["n_points"] == 40_000 and curve["n_returned"] < 2000
    top = int(np.argmax(curve["intensity"]))
    assert curve["intensity"][top] == 9e5
    assert curve["two_theta"][top] == pytest.approx(5 + 0.003 * 23_457)


def test_an_instrument_profile_uploads_frozen_and_patches_in(blank, tmp_path,
                                                             pattern_file):
    """`load_instrument_profile`'s contract, unchanged by crossing the wire."""
    session, client = blank
    _open(session, tmp_path / "profile.rex", pattern_file)

    calibrated = session.project.refinement.instrument.model_copy(deep=True)
    calibrated.profile.u.value = 0.0123
    calibrated.profile.u.vary = True          # a calibration is data…
    path = tmp_path / "lab.instprm.json"
    rx.save_instrument_profile(calibrated, path)

    status, payload = client.upload("instrument", path.read_bytes(),
                                    filename="lab.instprm.json")
    assert status == 200, payload
    assert payload["instrument"]["profile"]["u"]["value"] == 0.0123
    assert payload["instrument"]["profile"]["u"]["vary"] is False   # …not a guess
    assert payload["frozen"] is True
    assert payload["summary"]["geometry"] == calibrated.geometry.kind

    status, patched = client.patch("/api/instrument",
                                   {"instrument": {"upload": payload["upload"]},
                                    "label": "lab profile"})
    assert status == 200, patched
    assert patched["instrument"]["profile"]["u"]["value"] == 0.0123
    assert session.project.history[patched["node_id"]].action.kind == "edit_model"

    assert client.upload("instrument", b'{"not": "a profile"}',
                         filename="x.json")[0] == 400


def test_a_profile_from_a_file_that_states_no_geometry_imports_as_unstated(
        tmp_path):
    """A ``.prm`` states no geometry (ruled 2026-12-22, WP-2006 § Inherited).
    Saved as a profile and put in the import form, it says so and builds an
    instrument that says so, rather than a capillary."""
    from rietx.gui.imports import Upload, preview_instrument

    path = tmp_path / "beamline.instprm.json"
    rx.save_instrument_profile(
        rx.read_gsas_prm(Path(__file__).parent / "data" / "mg090.prm"), path)
    preview = preview_instrument(Upload(
        token="u", kind="instrument", filename=path.name, path=path,
        size=path.stat().st_size, sha256=""))
    assert preview["summary"]["geometry"] == "unstated"
    assert preview["instrument"]["geometry"]["axial_sl"]["value"] == pytest.approx(0.0011)


def test_an_instrument_preset_supplies_the_wavelengths_it_is_not_given(blank):
    from rietx.gui.imports import instrument_from_preset

    _, client = blank
    anodes = {a["name"] for a in client.get("/api/capabilities")[1]["anodes"]}
    assert "CuKa" in anodes and "MoKa" in anodes

    doublet = instrument_from_preset({"preset": "bragg_brentano",
                                      "radiation": "CuKa"})
    assert [line.wavelength.value for line in doublet.source.lines] == [1.5405929,
                                                                    1.5444274]
    assert doublet.geometry.kind == "bragg_brentano"

    with pytest.raises(ValueError, match="unknown radiation"):
        instrument_from_preset({"preset": "bragg_brentano", "radiation": "UnobtaniumKa"})
    with pytest.raises(ValueError, match="does not take"):
        instrument_from_preset({"preset": "debye_scherrer", "wavelength": 1.0,
                                "ka2_ratio": 0.5})
    for both_or_neither in ({}, {"wavelength": 1.0, "radiation": "CuKa"}):
        with pytest.raises(ValueError, match="takes one of wavelength= .* and radiation="):
            instrument_from_preset({"preset": "debye_scherrer", **both_or_neither})
    with pytest.raises(ValueError, match="unknown instrument preset"):
        instrument_from_preset({"preset": "neutron_tof"})


def test_every_instrument_preset_argument_is_the_constructors_own():
    """The registry a form is built from, pinned to the classmethod it calls.

    Same rule as every other registry here: an argument added to
    ``Instrument.bragg_brentano`` either reaches the import form or fails this,
    never sits silently unreachable.

    The same list is written out for the *frontend* to be held to, exactly as
    WP-1011's glob corpus is: the wizard renders one input per argument, and a
    field it offers that the constructor does not take is a control whose only
    outcome is a 400.  Committed, because vitest runs on machines that never
    installed this package.
    """
    import inspect

    from rietx.gui.imports import INSTRUMENT_PRESETS
    from rietx.schemas.instrument import Instrument

    # The capillary form gained its radiation list and nothing else (the
    # maintainer, 2026-12-28, WP-2369), so its doublet keeps the usual ratio.
    not_offered = {"debye_scherrer": {"ka2_ratio"}}
    for name, declared in INSTRUMENT_PRESETS.items():
        signature = inspect.signature(getattr(Instrument, name))
        expected = tuple(p for p in signature.parameters if p != "cls")
        assert set(declared) == set(expected) - not_offered.get(name, set()), name

    fixture = Path(__file__).parent / "data" / "gui" / "instrument_presets.json"
    text = json.dumps({name: sorted(args)
                       for name, args in sorted(INSTRUMENT_PRESETS.items())},
                      indent=2) + "\n"
    if not fixture.is_file() or fixture.read_text(encoding="utf-8") != text:
        fixture.parent.mkdir(parents=True, exist_ok=True)
        fixture.write_text(text, encoding="utf-8", newline="\n")
        raise AssertionError(
            f"{fixture.relative_to(Path(__file__).parent.parent)} was stale and "
            "has been regenerated; re-run `npm --prefix gui test` and commit it")


def test_an_unknown_scattering_species_is_refused_where_it_is_typed(blank, tmp_path,
                                                                    pattern_file):
    """It would otherwise fail at stage compile, far from the field it was typed in."""
    session, client = blank
    _open(session, tmp_path / "species.rex", pattern_file)
    structure = client.get("/api/structure")[1]["structure"]
    structure["phases"][0]["atoms"][0]["species"] = "Xx"
    status, payload = client.patch("/api/structure", {"structure": structure})
    assert status == 400, payload
    assert payload["error"]["code"] == "UNKNOWN_SPECIES"
    assert payload["error"]["where"] == ["phases.0.atoms.La.species"]
    assert "Xx" in payload["error"]["message"]
    # an ion the table lacks is *not* refused: it falls back to the neutral atom
    structure["phases"][0]["atoms"][0]["species"] = "La7+"
    assert client.patch("/api/structure", {"structure": structure})[0] == 200


def test_structure_says_what_site_symmetry_allows_each_atom(blank, tmp_path,
                                                            pattern_file):
    """The arm an editor renders read-only from, derived where θ derives it."""
    session, client = blank
    _open(session, tmp_path / "sites.rex", pattern_file)
    status, payload = client.get("/api/structure")
    assert status == 200
    sites = {row["path"]: row for row in payload["sites"]}
    free = {row.path for row in session.project.parameters()}

    la = sites["phases.0.atoms.La"]          # La at 1a: m-3m, nothing to move
    assert la["dof_paths"] == [] and la["special"] is True
    assert la["site_symmetry_order"] == 48
    b = sites["phases.0.atoms.B"]           # B at 6f (x, ½, ½): one DOF, along x
    assert b["dof_paths"] == ["phases.0.atoms.B.dof.0"]
    assert b["dof_directions"] == [[1, 0, 0]]
    assert b["site_symmetry_order"] == 8
    # every path this arm names is a path the parameter table has
    for row in payload["sites"]:
        assert set(row["dof_paths"]) <= free
        assert set(row["adp_paths"]) <= free



# ----------------------------------------------------------------------
# a typed coordinate, solved back onto the site's DOFs (WP-1215)
# ----------------------------------------------------------------------
def _atom(payload: dict, j: int) -> list[float]:
    a = payload["structure"]["phases"][0]["atoms"][j]
    return [a["x"]["value"], a["y"]["value"], a["z"]["value"]]


def test_a_typed_coordinate_is_solved_back_onto_the_sites_own_dofs(
        blank, tmp_path, pattern_file):
    """The route that lets the editor offer x, y, z instead of the DOF boxes.

    A coordinate is an affine tie anchored at the *stored* value and re-anchored
    on every table build, so what a typed position asks for is a displacement to
    solve for.  Asserted through the route rather than on the projection alone:
    what has to be true is that the atom ends up where it was asked to go and
    that the log says a ``set_value``, not an ``edit_model`` — the position
    changes what the table holds, never what it contains.
    """
    session, client = blank
    _open(session, tmp_path / "position.rex", pattern_file)

    # B at 6f (x, ½, ½): one DOF, along [1 0 0]
    before = _atom(client.get("/api/structure")[1], 1)
    status, out = client.post("/api/structure/position",
                              {"atom": "phases.0.atoms.B",
                               "xyz": [0.21, 0.5, 0.5]})
    assert status == 200 and out["changed"] is True
    assert _atom(out, 1) == pytest.approx([0.21, 0.5, 0.5], abs=1e-12)
    assert before[0] != pytest.approx(0.21, abs=1e-12)

    node = session.project.refinement.history[out["node_id"]]
    assert node.action.kind == "set_value"
    # the *displacement*, keyed by the DOF — not the coordinate, which has no
    # column of its own to set
    assert set(node.action.values) == {"phases.0.atoms.B.dof.0"}
    assert node.action.values["phases.0.atoms.B.dof.0"] == pytest.approx(
        0.21 - before[0], abs=1e-12)

    # …and the DOF reads 0 again, because the next table anchors on the new x
    rows = {r["path"]: r for r in client.get("/api/params")[1]["parameters"]}
    assert rows["phases.0.atoms.B.dof.0"]["value"] == 0.0
    assert rows["phases.0.atoms.B.x"]["value"] == pytest.approx(0.21, abs=1e-12)

    # a coordinate retyped where it already is records nothing: `set_values`
    # would commit a node saying nothing
    head = session.project.refinement._head_id
    status, out = client.post("/api/structure/position",
                              {"atom": "phases.0.atoms.B",
                               "xyz": [0.21, 0.5, 0.5]})
    assert status == 200 and out["changed"] is False and out["node_id"] is None
    assert session.project.refinement._head_id == head


def test_a_position_the_site_cannot_reach_is_refused_with_the_one_it_can(
        blank, tmp_path, pattern_file):
    """Refused, never snapped — and the refusal is the offer.

    Snapping would move the atom to a *different site* than the one asked for,
    which is the objection that made ``check_cell_angles`` refuse rather than
    normalise, one rank up.  So the message names the directions the site allows
    and the nearest position they reach, and the caller decides.
    """
    session, client = blank
    _open(session, tmp_path / "refused.rex", pattern_file)
    head = session.project.refinement._head_id

    # B at 6f: y and z are locked on the mirror, so only x is reachable
    status, out = client.post("/api/structure/position",
                              {"atom": "phases.0.atoms.B",
                               "xyz": [0.21, 0.6, 0.5]})
    assert status == 400 and out["error"]["code"] == "MODEL_REFUSED"
    message = out["error"]["message"]
    assert "moves only along [1 0 0]" in message
    assert "(0.21, 0.5, 0.5)" in message          # the nearest one it can reach
    assert "(0.21, 0.6, 0.5)" in message          # and the one that was asked

    # La at 1a has no DOFs at all, so there is nothing to grey out — there is
    # nothing to offer, and the sentence says so instead
    status, out = client.post("/api/structure/position",
                              {"atom": "phases.0.atoms.La",
                               "xyz": [0.01, 0.0, 0.0]})
    assert status == 400
    assert "fully fixed special position" in out["error"]["message"]
    assert "order 48" in out["error"]["message"]
    # …but retyping where it is is not a refusal, on a fixed site as on any other
    assert client.post("/api/structure/position",
                       {"atom": "phases.0.atoms.La",
                        "xyz": [0.0, 0.0, 0.0]})[1]["changed"] is False

    # a malformed path is a different repair from an atom that is not there
    assert client.post("/api/structure/position",
                       {"atom": "phases.0.atom.1", "xyz": [0, 0, 0]})[0] == 400
    assert client.post("/api/structure/position",
                       {"atom": "phases.0.atoms.X9", "xyz": [0, 0, 0]})[0] == 404
    assert client.post("/api/structure/position",
                       {"atom": "phases.0.atoms.B", "xyz": [0.2, 0.5]})[0] == 400

    assert session.project.refinement._head_id == head   # nothing was recorded


def test_a_general_position_takes_all_three_coordinates(blank, tmp_path,
                                                        pattern_file):
    """The identity case, and the two-direction refusal a one-DOF site cannot show.

    In ``P 1`` the stabilizer is trivial, the basis is the identity, and the
    route is a spelling of "set the three coordinates" — which is what makes one
    route right for both kinds of site.  The atom added at (x, y, 0) sits on
    Pm-3m's z = 0 mirror and has *two* allowed directions, so it is what tests
    that the refusal lists them rather than naming one.
    """
    session, client = blank
    _open(session, tmp_path / "general.rex", pattern_file)

    structure = client.get("/api/structure")[1]["structure"]
    structure["phases"][0]["atoms"].append(
        {"label": "X1", "species": "B", "x": {"value": 0.3},
         "y": {"value": 0.2}, "z": {"value": 0.0}})
    assert client.patch("/api/structure", {"structure": structure})[0] == 200

    status, out = client.post("/api/structure/position",
                              {"atom": "phases.0.atoms.X1",
                               "xyz": [0.3, 0.2, 0.1]})
    assert status == 400
    assert "moves only along [1 0 0] and [0 1 0]" in out["error"]["message"]

    # in the plane both directions are reachable, and both DOFs are set
    status, out = client.post("/api/structure/position",
                              {"atom": "phases.0.atoms.X1",
                               "xyz": [0.31, 0.22, 0.0]})
    assert status == 200
    assert _atom(out, 2) == pytest.approx([0.31, 0.22, 0.0], abs=1e-12)
    node = session.project.refinement.history[out["node_id"]]
    assert set(node.action.values) == {"phases.0.atoms.X1.dof.0",
                                       "phases.0.atoms.X1.dof.1"}

    # …and with no symmetry at all every target is reachable, the third
    # coordinate included
    structure = client.get("/api/structure")[1]["structure"]
    structure["phases"][0]["space_group"] = "P 1"
    assert client.patch("/api/structure", {"structure": structure})[0] == 200
    status, out = client.post("/api/structure/position",
                              {"atom": "phases.0.atoms.La",
                               "xyz": [0.11, 0.22, 0.33]})
    assert status == 200
    assert _atom(out, 0) == pytest.approx([0.11, 0.22, 0.33], abs=1e-12)
    assert set(session.project.refinement.history[
        out["node_id"]].action.values) == {
            "phases.0.atoms.La.dof.0", "phases.0.atoms.La.dof.1",
            "phases.0.atoms.La.dof.2"}

def test_structure3d_serves_geometry_the_model_dump_cannot(blank, tmp_path,
                                                           pattern_file):
    """The route earns its place beside ``/api/structure`` (WP-1008's test).

    Everything in it is something a ``Structure`` dump does not say: the
    symmetry orbit, the bonds, and the cell frame.  The two knobs are drawing
    thresholds and ride on the query string, which is also what keeps them out
    of ``ProjectDoc`` — a probability level is not a fact about the sample.
    The geometry itself is ``tests/test_structure3d.py``'s ground.
    """
    session, client = blank
    _open(session, tmp_path / "viewer.rex", pattern_file)
    status, payload = client.get("/api/structure3d")
    assert status == 200, payload
    assert [s["path"] for s in payload["sites"]] == ["phases.0.atoms.La",
                                                     "phases.0.atoms.B"]
    assert len(payload["edges"]) == 12
    assert payload["probability"] == 0.5
    assert payload["bond_tolerance"] == pytest.approx(1.15)

    tuned = client.get("/api/structure3d?probability=0.9&bond_tolerance=1.05")[1]
    assert tuned["scale"] > payload["scale"]            # 2.5003 against 1.5382
    assert len(tuned["bonds"]) < len(payload["bonds"])

    assert client.get("/api/structure3d?phase=4")[0] == 404
    assert client.get("/api/structure3d?probability=2")[0] == 400
    # which alternative of a disordered site is drawn is the third knob
    assert payload["disorder"] == "all" and payload["minor_sites"] == []
    assert client.get("/api/structure3d?disorder=major")[1]["disorder"] == "major"
    status, refused = client.get("/api/structure3d?disorder=minor")
    assert status == 400 and refused["error"]["where"] == ["disorder"]
    # and the fourth and fifth, Mercury's two lists: present and empty is none
    assert payload["centres"] is None and payload["centre_elements"]
    assert client.get("/api/structure3d?centres=")[1]["polyhedra"] == []
    status, refused = client.get("/api/structure3d?ligands=O,Xx")
    assert status == 400 and refused["error"]["where"] == ["ligands"]

    # …and it follows the model rather than a cached read: an edit moves it
    before = payload["cell"][0]
    client.patch("/api/params", {"values": {"phases.0.cell.a": before + 0.1}})
    assert client.get("/api/structure3d")[1]["cell"][0] == pytest.approx(before + 0.1)


def test_the_aniso_toggle_seeds_and_unseeds_through_the_metric(blank, tmp_path,
                                                               pattern_file):
    """Both directions are physics, which is why the client does not compute them."""
    import math

    session, client = blank
    _open(session, tmp_path / "aniso.rex", pattern_file)
    before = client.get("/api/params")[1]["parameters"]
    assert not [r for r in before if r["path"].startswith("phases.0.atoms.La.adp")]

    status, payload = client.post("/api/structure/aniso",
                                  {"path": "phases.0.atoms.La", "on": True})
    assert status == 200, payload
    assert payload["changed"] is True
    atom = payload["structure"]["phases"][0]["atoms"][0]
    uiso = 0.5 / (8.0 * math.pi ** 2)                 # the seed Biso, as Uiso
    assert atom["aniso"]["u11"]["value"] == pytest.approx(uiso)
    assert atom["aniso"]["u12"]["value"] == pytest.approx(0.0)   # cubic: no shear
    site = next(s for s in payload["sites"] if s["path"] == "phases.0.atoms.La")
    assert site["adp_paths"] == ["phases.0.atoms.La.adp.0"]       # m-3m: one pattern

    # the table's shape moved with it: the DOF exists and biso is now locked
    rows = {r["path"]: r for r in client.get("/api/params")[1]["parameters"]}
    assert "phases.0.atoms.La.adp.0" in rows
    assert rows["phases.0.atoms.La.biso"]["locked"] is True
    assert session.project.history[payload["node_id"]].action.kind == "edit_model"

    # …and back, with biso restored from U_eq rather than from memory
    payload = client.post("/api/structure/aniso",
                          {"path": "phases.0.atoms.La", "on": False})[1]
    atom = payload["structure"]["phases"][0]["atoms"][0]
    assert atom["aniso"] is None
    assert atom["biso"]["value"] == pytest.approx(0.5)
    # a second toggle in the same direction is a no-op, not a node
    assert client.post("/api/structure/aniso",
                       {"path": "phases.0.atoms.La", "on": False})[1]["changed"] is False
    assert client.post("/api/structure/aniso", {"path": "phases.0"})[0] == 400
    assert client.post("/api/structure/aniso",
                       {"path": "phases.0.atoms.X9"})[0] == 404


def test_the_aniso_toggle_replaces_a_ticked_biso_and_comes_back_unticked(
        blank, tmp_path, pattern_file):
    """On over a ticked Biso was refused in pydantic's words, since an atom refines one
    or the other.  Off and on after a run that freed the tensor brought its rows back
    ticked."""
    session, client = blank
    _open(session, tmp_path / "aniso.rex", pattern_file)
    atom = "phases.0.atoms.La"
    assert client.patch("/api/params", {"vary": {f"{atom}.biso": True}})[0] == 200

    def rows():
        return {r["path"].removeprefix(atom): r["vary"]
                for r in client.get("/api/params")[1]["parameters"]
                if r["path"].startswith((atom + ".biso", atom + ".adp"))}

    def switch(on):
        status, payload = client.post("/api/structure/aniso", {"path": atom, "on": on})
        assert status == 200, payload

    assert rows() == {".biso": True}
    switch(True)
    assert rows() == {".biso": False, ".adp.0": False}
    client.post("/api/run", {"kind": "stage", "stage": {
        "name": "u", "turn_on": [atom + ".adp.*"], "max_iter": 2}})
    session._worker.join(60)
    assert rows()[".adp.0"] is True
    switch(False)
    assert rows() == {".biso": False}
    switch(True)
    assert rows() == {".biso": False, ".adp.0": False}


def test_the_aniso_toggle_keeps_a_fix_both_ways(blank, tmp_path, pattern_file):
    """Yue's answer of 2026-12-31: a Biso a person fixed stays fixed as a tensor, and back."""
    session, client = blank
    _open(session, tmp_path / "aniso.rex", pattern_file)
    atom = "phases.0.atoms.La"

    def setting():
        """The setting of the form the atom has now."""
        la = session.project.refinement.structure.phases[0].atoms[0]
        return la.biso.vary if la.aniso is None else la.aniso.u11.vary

    def hold(row, on):
        assert client.patch("/api/params", {"hold": {f"{atom}.{row}": on}})[0] == 200

    def switch(on):
        assert client.post("/api/structure/aniso", {"path": atom, "on": on})[0] == 200

    hold("biso", True)
    switch(True)
    assert setting() is False
    switch(False)
    assert setting() is False
    hold("biso", False)
    switch(True)
    assert setting() is None
    hold("adp.0", True)                          # fixed after the switch
    switch(False)
    assert setting() is False


def test_a_new_project_says_which_image_it_took_for_a_restraint_saved_as_a_number(blank, tmp_path, pattern_file):
    """The project's history holds the code chosen, so this answer is the only place that says it was a choice."""
    from tests.test_stored_restraint_images import _old_document

    session, client = blank
    status, answer = client.post("/api/project/new", {
        "path": str(tmp_path / "old.rex"), "pattern": str(pattern_file),
        "structure": {"phases": [_old_document(3.7e-5, 1, (1, -1, 0))]},
        "instrument": {"preset": "bragg_brentano", "radiation": "CuKa"}})
    assert status == 200, answer
    (said,) = answer["warnings"]
    assert "'2_645' or '3_645'. It was read as '3_645'" in said
    assert session.project.refinement.structure.phases[0].restraints[0].symmetry_j == "3_645"


FEATURES = [("stephens_strain", {}, "microstrain", ".microstrain."),
            ("march_dollase", {"axis": [0, 0, 1]}, "preferred_orientation",
             ".preferred_orientation.r"),
            ("spherical_harmonics_texture", {"order": 4}, "texture", ".texture."),
            ("primary_extinction", {}, "extinction", ".extinction")]


def _feature(client, feature, **body):
    return client.post("/api/structure/feature", {"phase": 0, "feature": feature, **body})


@pytest.mark.parametrize("feature,ask,field,rows", FEATURES)
def test_a_phase_feature_goes_on_and_off_in_one_step_each(blank, tmp_path, pattern_file,
                                                          feature, ask, field, rows):
    """Adding one is one edit, its rows arrive unticked, and a reopened project has it."""
    session, client = blank
    _open(session, tmp_path / "feature.rex", pattern_file)

    def table():
        return {r["path"]: r for r in client.get("/api/params")[1]["parameters"]}

    def phase():
        return client.get("/api/structure")[1]["structure"]["phases"][0]

    before, n = phase(), len(session.project.history)
    assert not any(rows in path for path in table())
    status, payload = _feature(client, feature, **ask)
    assert status == 200, payload
    assert payload["changed"] and payload["warnings"] == []
    assert payload["features"][0][feature] == {"on": True, "reason": None}
    assert len(session.project.history) == n + 1
    assert session.project.history[payload["node_id"]].action.kind == "edit_model"
    new = [r for path, r in table().items() if rows in path]
    assert new and not any(r["vary"] for r in new)
    # a second click the same way records nothing
    assert _feature(client, feature, **ask)[1]["changed"] is False

    # saved and reopened, the block is as it was
    held = phase()[field]
    client.post("/api/project/save")
    path = str(session.project.path)
    assert client.post("/api/project/close")[0] == 200
    assert client.post("/api/project/open", {"path": path})[0] == 200
    assert phase()[field] == held

    # one checkout undoes it, and so does taking it off
    client.post("/api/history/checkout", {"node_id": session.project.history.order[n - 1]})
    assert phase() == before
    assert _feature(client, feature, **ask)[0] == 200
    n = len(session.project.history)
    payload = _feature(client, feature, on=False)[1]
    assert payload["changed"] and len(session.project.history) == n + 1
    assert phase() == before and not any(rows in path for path in table())
    assert _feature(client, feature, on=False)[1]["changed"] is False


def test_the_strain_starts_from_the_isotropic_width_it_replaces(blank, tmp_path,
                                                                 pattern_file):
    """The seed draws the width the phase had, or 1000 ppm where it had none."""
    from rietx.crystallography.lattice import d_spacings
    from rietx.crystallography.stephens import monomial_matrix, strain_width_deg
    from rietx.schemas.structure import StephensStrain

    session, client = blank
    ref = _open(session, tmp_path / "seed.rex", pattern_file).refinement
    hkl = np.array([[1, 0, 0], [1, 1, 0], [2, 1, 1], [3, 1, 0]])

    def width():
        phase = ref.structure.phases[0]
        d = d_spacings(hkl, *phase.cell.lengths_angles())
        return strain_width_deg(monomial_matrix(hkl), np.array(phase.microstrain.values()), d)

    ref.set_values({"phases.0.lor_strain": 0.0})
    assert _feature(client, "stephens_strain")[0] == 200
    phase = ref.structure.phases[0]
    assert phase.microstrain.values() == StephensStrain.isotropic(1000.0, phase.cell).values()
    assert _feature(client, "stephens_strain", on=False)[0] == 200

    # ticked, as a person leaves it: the block replaces the row, so its tick goes
    ref.set_values({"phases.0.lor_strain": 0.05})
    ref.set_vary("phases.0.lor_strain", True)
    status, payload = _feature(client, "stephens_strain")
    assert status == 200, payload
    assert width() == pytest.approx(np.full(4, 0.05))
    assert "StephensStrain.isotropic(" in payload["api_call"]
    row = {r["path"]: r for r in client.get("/api/params")[1]["parameters"]}[
        "phases.0.lor_strain"]
    assert row["locked"] and not row["vary"]
    _feature(client, "stephens_strain", on=False)
    assert ref.structure.phases[0].lor_strain.value == 0.05


def test_a_phase_holds_one_kind_of_preferred_orientation(blank, tmp_path, pattern_file):
    session, client = blank
    ref = _open(session, tmp_path / "kinds.rex", pattern_file).refinement
    _feature(client, "march_dollase", axis=[0, 0, 1])
    n = len(session.project.history)
    now = _feature(client, "spherical_harmonics_texture", order=6)[1]["features"][0]
    assert now["spherical_harmonics_texture"]["on"] and not now["march_dollase"]["on"]
    assert ref.structure.phases[0].texture.order == 6
    now = _feature(client, "march_dollase", axis=[1, 1, 0])[1]["features"][0]
    assert now["march_dollase"]["on"] and not now["spherical_harmonics_texture"]["on"]
    assert len(session.project.history) == n + 2
    assert ref.structure.phases[0].preferred_orientation.axis == (1, 1, 0)


@pytest.mark.parametrize("body,status,where,says", [
    ({"feature": "march_dollase"}, 400, "axis", "three whole numbers"),
    ({"feature": "march_dollase", "axis": [0, 0, 1.5]}, 400, "axis", "three whole numbers"),
    ({"feature": "march_dollase", "axis": [0, 0, 0]}, 400, "axis", "no direction"),
    ({"feature": "spherical_harmonics_texture"}, 400, "order", "even whole number"),
    ({"feature": "spherical_harmonics_texture", "order": 3}, 400, "order", "even"),
    # the library's refusal, made when the table is built: a cubic class at order 2
    ({"feature": "spherical_harmonics_texture", "order": 2}, 400, None, "allows no term"),
    ({"feature": "roughness"}, 400, "feature", "expected one of"),
    ({"feature": "primary_extinction", "phase": 4}, 404, "phase", "there is no phase 4"),
])
def test_a_feature_the_library_refuses_leaves_the_project_alone(
        blank, tmp_path, pattern_file, body, status, where, says):
    session, client = blank
    ref = _open(session, tmp_path / "no.rex", pattern_file).refinement
    ref._free_paths = ["phases.0.scale", "phases.0.texture.c4_0"]
    n, was = len(session.project.history), ref.structure
    got, payload = client.post("/api/structure/feature", {"phase": 0, **body})
    assert got == status and says in payload["error"]["message"], payload
    assert where is None or payload["error"]["where"] == [where]
    assert len(session.project.history) == n and ref.structure == was
    assert ref._free_paths == ["phases.0.scale", "phases.0.texture.c4_0"]


@pytest.mark.parametrize("way", ["pawley", "lebail"])
def test_a_phase_with_no_calculated_intensity_takes_only_the_strain(
        blank, tmp_path, pattern_file, way):
    """A width refines there, and an intensity correction has nothing to act on."""
    session, client = blank
    _open(session, tmp_path / "way.rex", pattern_file)
    if way == "pawley":
        client.post("/api/structure/method", {"phase": 0, "method": "pawley"})
    else:
        client.post("/api/project", {"mode": "lebail"})
    said = client.get("/api/structure")[1]["features"][0]
    assert said["stephens_strain"]["reason"] is None
    for feature, ask, _, _ in FEATURES[1:]:
        assert ("Pawley" if way == "pawley" else "Le Bail") in said[feature]["reason"]
        status, payload = _feature(client, feature, **ask)
        assert status == 409 and payload["error"]["message"] == said[feature]["reason"]
    assert _feature(client, "stephens_strain")[0] == 200


def test_the_feature_reasons_for_a_cell_alone_and_a_neutron_bank():
    from rietx.gui import phase_features as pf
    from rietx.schemas.structure import lebail_scaffold

    bare = lebail_scaffold("P m -3 m", (4.0, 4.0, 4.0, 90.0, 90.0, 90.0)).phases[0]
    assert pf.unavailable(bare, "pawley", "stephens_strain", flight_time=False) is None
    assert "no atoms" in pf.unavailable(bare, "pawley", "primary_extinction",
                                        flight_time=False)
    for feature in pf.FIELDS:
        said = pf.unavailable(bare.model_copy(update={"atoms": []}), "rietveld", feature,
                              flight_time=True)
        assert (said is None) == (feature == "primary_extinction")
    assert "extracted" in pf.unavailable(
        bare.model_copy(update={"intensities": "extracted"}), "extracted",
        "primary_extinction", flight_time=False)


def test_the_phase_features_are_the_packages_own():
    """Each name is one ``rietx.features`` has, and each field one of ``Phase``'s."""
    from rietx.features import FEATURES as NAMED
    from rietx.gui import phase_features as pf
    from rietx.schemas.structure import Phase

    assert set(pf.FIELDS) <= set(NAMED) and set(pf.TITLES) == set(pf.FIELDS)
    assert set(pf.FIELDS.values()) <= set(Phase.model_fields)


def test_what_named_a_removed_feature_goes_with_it_and_is_said(blank, tmp_path,
                                                                pattern_file):
    """A tie and a restraint on it are dropped by name, and its tick does not come back."""
    from rietx.schemas.structure import LinearRestraint, ValueRestraint

    session, client = blank
    ref = _open(session, tmp_path / "named.rex", pattern_file).refinement
    _feature(client, "primary_extinction")
    _feature(client, "march_dollase", axis=[0, 0, 1])
    model = ref.structure.model_copy(deep=True)
    model.phases[0].restraints = [
        ValueRestraint(path="phases.0.extinction", target=0.1, sigma=0.1),
        ValueRestraint(path="phases.0.lor_size", target=0.1, sigma=0.1)]
    model.restraints = [LinearRestraint(
        terms=[("phases.0.extinction", 1.0), ("phases.0.scale", -1.0)], sigma=0.1)]
    ref.edit(structure=model)
    payload = _feature(client, "primary_extinction", on=False)[1]
    assert any("restraint" in w and "phases.0.extinction" in w for w in payload["warnings"])
    assert [r.path for r in ref.structure.phases[0].restraints] == ["phases.0.lor_size"]
    assert ref.structure.restraints == []

    ref.tie("phases.0.lor_size", "phases.0.preferred_orientation.r")
    payload = _feature(client, "march_dollase", on=False)[1]
    assert any("phases.0.lor_size" in w for w in payload["warnings"]) and not ref._ties

    # a fit that had refined it leaves its path in the free set
    _feature(client, "primary_extinction")
    ref._free_paths = ["phases.0.scale", "phases.0.extinction"]
    _feature(client, "primary_extinction", on=False)
    _feature(client, "primary_extinction")
    rows = {r["path"]: r for r in client.get("/api/params")[1]["parameters"]}
    assert rows["phases.0.scale"]["vary"] and not rows["phases.0.extinction"]["vary"]


# ----------------------------------------------------------------------
# symmetry, surfaced and editable (WP-1035)
# ----------------------------------------------------------------------
def test_symmetry_rides_free_on_the_structure_route_and_names_its_effects(
        blank, tmp_path, pattern_file):
    """The free tier: one gemmi lookup per phase, and the causes it explains.

    The parameter table already says a row is tied or locked; ``held_because``
    says "structurally fixed by symmetry or by the model", which is a sentence
    with no subject.  What is asserted here is that every held row symmetry is
    responsible for now has one — and that the arm names the **setting**, not the
    crystal system, which is the distinction 79 of gemmi's 564 settings were
    served wrong on before WP-1036 while every degrees-of-freedom count was right.
    """
    session, client = blank
    _open(session, tmp_path / "sym.rex", pattern_file)
    payload = client.get("/api/structure")[1]
    facts = payload["symmetry"][0]
    assert facts["xhm"] == "P m -3 m" and facts["number"] == 221
    assert facts["crystal_system"] == "cubic" and facts["laue_class"] == "m-3m"
    assert facts["centring"] == "P" and facts["centrosymmetric"] is True
    assert facts["ties"] == {"b": "a", "c": "a"}
    assert facts["fixed_angles"] == {"alpha": 90.0, "beta": 90.0, "gamma": 90.0}

    causes = payload["causes"]
    rows = {r["path"]: r for r in client.get("/api/params")[1]["parameters"]}
    # every cell row the table holds has a named cause, and it names the symbol
    for path in ("phases.0.cell.b", "phases.0.cell.c", "phases.0.cell.alpha"):
        assert not rows[path]["vary"]
        assert "P m -3 m is cubic" in causes[path]
    assert "b follows a" in causes["phases.0.cell.b"]
    assert "β is fixed at 90°" in causes["phases.0.cell.beta"]
    assert "fully fixed special position" in causes["phases.0.atoms.La.x"]
    assert "dof.*" in causes["phases.0.atoms.B.x"]
    # …and it stays silent where symmetry is not the subject: the line-0 emission
    # weight and a mode-fixed row are held by something else entirely
    assert "instrument.source.lines.0.weight" not in causes
    # every cause names a path the table actually has
    assert set(causes) <= set(rows)

    # the same, over the branch with the most keys — an aniso site contributes a
    # sentence per U^ij component plus the biso the tensor displaces
    client.post("/api/structure/aniso", {"path": "phases.0.atoms.La", "on": True})
    payload = client.get("/api/structure")[1]
    rows = {r["path"] for r in client.get("/api/params")[1]["parameters"]}
    causes = payload["causes"]
    assert set(causes) <= rows
    assert "U12 to zero" in causes["phases.0.atoms.La.u12"]        # cubic: no shear
    assert "U11 follows phases.0.atoms.La.adp.*" in causes["phases.0.atoms.La.u11"]
    assert "anisotropic tensor" in causes["phases.0.atoms.La.biso"]


def test_the_wyckoff_letter_is_bought_on_a_route_that_was_opened_for_it(
        blank, tmp_path, pattern_file):
    """The measured half of WP-1035's split.

    ``site_constraints`` runs spglib per atom — 1.8-8.7 ms an atom on the machine
    this was written on — so it may not ride on ``/api/structure``, which
    refetches on every head move including one a ``set_vary`` made.  What the
    extra route buys is the *oriented* site-symmetry symbol, which is why the
    causes it serves are strictly better sentences than the free tier's.

    Still true with WP-1215's cache in front of it, which is why the split
    survived it: a cache does not make the *first* answer cheap.  What it
    changed is who may ask — see the test below.
    """
    session, client = blank
    _open(session, tmp_path / "wyckoff.rex", pattern_file)
    assert "letters" not in client.get("/api/structure")[1]     # not on that route

    status, payload = client.get("/api/structure/symmetry?phase=0")
    assert status == 200, payload
    letters = {row["path"]: row for row in payload["letters"]}
    assert letters["phases.0.atoms.La"]["wyckoff"] == "1a"       # La
    assert letters["phases.0.atoms.La"]["site_symmetry"] == "m-3m"
    assert letters["phases.0.atoms.B"]["wyckoff"] == "6f"       # B at (x, ½, ½)
    assert letters["phases.0.atoms.B"]["site_symmetry"] == "4m.m"
    assert payload["causes"]["phases.0.atoms.B.x"].startswith(
        "Wyckoff 6f, site symmetry 4m.m")
    assert client.get("/api/structure/symmetry?phase=7")[0] == 404



def test_the_letters_are_recomputed_only_when_the_structure_changes(
        blank, tmp_path, pattern_file, monkeypatch):
    """What made the Wyckoff column automatic (WP-1215).

    WP-1035 measured ``site_constraints`` at 1.8-8.7 ms an atom and put the
    letters behind a button for it — but the cost it measured is *per head move
    on a route that refetches on every head move*, and most head moves change no
    coordinate at all.  So the search is keyed on its whole input and a
    ``set_vary`` pays nothing, while an edit that moves an atom pays again,
    correctly: it is a different structure and the letters may be different
    letters.

    Counted at ``site_constraints`` rather than at the cache, because the cache's
    own hit counter would agree with itself whatever the code does.
    """
    from rietx.crystallography import wyckoff
    from rietx.gui import symmetry

    session, client = blank
    _open(session, tmp_path / "letters.rex", pattern_file)
    n_atoms = len(session.project.refinement.structure.phases[0].atoms)

    calls = []
    real = wyckoff.site_constraints

    def counted(space_group, xyz, **kw):
        calls.append((space_group, tuple(xyz)))
        return real(space_group, xyz, **kw)

    symmetry._letters_for.cache_clear()
    monkeypatch.setattr(wyckoff, "site_constraints", counted)

    assert client.get("/api/structure/symmetry?phase=0")[0] == 200
    assert len(calls) == n_atoms                    # the first ask pays in full

    # two head moves that leave every coordinate where it was
    head = session.project.refinement._head_id
    for glob in ("phases.0.cell.*", "instrument.background.*"):
        assert client.patch("/api/params", {"vary": {glob: True}})[0] == 200
        assert session.project.refinement._head_id != head
        head = session.project.refinement._head_id
        assert client.get("/api/structure/symmetry?phase=0")[0] == 200
        assert len(calls) == n_atoms, f"{glob} re-ran the search"

    # …and one that does move an atom: a different structure, paid for again
    assert client.post("/api/structure/position",
                       {"atom": "phases.0.atoms.B",
                        "xyz": [0.21, 0.5, 0.5]})[0] == 200
    status, payload = client.get("/api/structure/symmetry?phase=0")
    assert status == 200
    assert len(calls) == 2 * n_atoms
    letters = {row["path"]: row for row in payload["letters"]}
    assert letters["phases.0.atoms.B"]["wyckoff"] == "6f"   # still 6f at (x,½,½)

    # a relabel is not a structure change as far as a letter is concerned
    structure = client.get("/api/structure")[1]["structure"]
    structure["phases"][0]["atoms"][1]["label"] = "B1"
    assert client.patch("/api/structure", {"structure": structure})[0] == 200
    status, payload = client.get("/api/structure/symmetry?phase=0")
    assert status == 200 and len(calls) == 2 * n_atoms
    # …and the label the row carries is the new one, because it is put back
    # outside the cache rather than keyed into it
    assert {row["path"]: row["label"] for row in payload["letters"]
            }["phases.0.atoms.B1"] == "B1"

def test_a_symmetry_change_is_previewed_out_of_the_rules_that_would_refuse_it(
        blank, tmp_path, pattern_file):
    """The preview is a diff of two parameter tables, and duplicates no rule.

    Each assertion below is something the *candidate table* said, not something
    this module recomputed: which entries lose a tie, which DOFs appear, and —
    for a refusal — the package's own sentence with the nearest allowed tensor
    it had already computed.
    """
    session, client = blank
    _open(session, tmp_path / "preview.rex", pattern_file)

    # cubic → tetragonal: c stops following a, and nothing else moves
    status, out = client.post("/api/structure/symmetry/preview",
                              {"phase": 0, "space_group": "P 4/m m m"})
    assert status == 200, out
    assert out["blocked"] is False and out["changed"] is True
    assert out["to"]["crystal_system"] == "tetragonal"
    assert out["entries"]["untied"] == ["phases.0.cell.c"]
    assert out["entries"]["added"] == [] and out["entries"]["removed"] == []
    b = next(s for s in out["sites"] if s["atom"] == 1)
    assert (b["from"]["order"], b["to"]["order"]) == (8, 4)

    # cubic → triclinic: every coordinate becomes free, in DOFs that did not exist
    out = client.post("/api/structure/symmetry/preview",
                      {"phase": 0, "space_group": "P 1"})[1]
    assert out["entries"]["added"] == ["phases.0.atoms.B.dof.1",
                                       "phases.0.atoms.B.dof.2",
                                       "phases.0.atoms.La.dof.0",
                                       "phases.0.atoms.La.dof.1",
                                       "phases.0.atoms.La.dof.2"]
    assert "phases.0.cell.alpha" in out["entries"]["unlocked"]

    # a cell that cannot carry the symbol is refused in check_cell_angles' words
    out = client.post("/api/structure/symmetry/preview",
                      {"phase": 0, "space_group": "R -3 c"})[1]
    assert out["blocked"] is True
    assert out["refusals"][0]["where"] == "phases.0.cell"
    assert "fixes gamma at 120.0°" in out["refusals"][0]["message"]
    # …and a refused change is given no *consequences*: the browser pass read
    # "the cell would hold 198 atoms" here, computed by applying R -3 c's
    # operators to a cell whose γ is 90° — a number about nothing
    assert [n["kind"] for n in out["notes"]
            if n["kind"] in ("multiplicity_change", "centring_change")] == []

    # an unresolvable symbol is a refusal addressed to the field it was typed in
    status, payload = client.post("/api/structure/symmetry/preview",
                                  {"phase": 0, "space_group": "not a group"})
    assert status == 400
    assert payload["error"]["where"] == ["space_group"]
    assert client.post("/api/structure/symmetry/preview",
                       {"phase": 9, "space_group": "P 1"})[0] == 404


def test_the_preview_reports_every_bad_atom_not_only_the_first(blank, tmp_path,
                                                               pattern_file):
    """A table stops at the first refusal; a user fixing four atoms one 500 at a
    time is not being told what is wrong.  The per-atom probe is a *real* table
    each time, which is why the message carries the nearest allowed tensor."""
    session, client = blank
    _open(session, tmp_path / "everybad.rex", pattern_file)
    for path in ("phases.0.atoms.La", "phases.0.atoms.B"):
        assert client.post("/api/structure/aniso", {"path": path, "on": True})[0] == 200
    structure = client.get("/api/structure")[1]["structure"]
    for atom in structure["phases"][0]["atoms"]:
        atom["aniso"]["u12"]["value"] = 0.004        # shear no cubic site allows
    assert client.patch("/api/structure", {"structure": structure})[0] == 400
    # …so put it there through the path that does not check, to set the scene
    session.project.refinement.structure.phases[0].atoms[0].aniso.u12.value = 0.004
    session.project.refinement.structure.phases[0].atoms[1].aniso.u12.value = 0.004

    out = client.post("/api/structure/symmetry/preview",
                      {"phase": 0, "space_group": "P m -3 m"})[1]
    assert [r["where"] for r in out["refusals"]] == ["phases.0.atoms.La",
                                                     "phases.0.atoms.B"]
    for refusal in out["refusals"]:
        assert "nearest allowed tensor" in refusal["message"]
        # the probe is numbered from zero; the path quoted is the caller's
        assert refusal["message"].startswith(refusal["where"] + ":")
    # the diff is empty rather than wrong when the candidate cannot build
    assert out["entries"]["added"] == []


def test_the_three_silent_failures_are_previewed_rather_than_discovered(
        blank, tmp_path, pattern_file):
    """None of these raises today, and the table diff cannot see any of them."""
    session, client = blank
    project = _open(session, tmp_path / "silent.rex", pattern_file)

    # (1) a setting change: same group, other axes, every coordinate reinterpreted
    project.refinement.structure.phases[0].space_group = "P 1 21/c 1"
    project.refinement.structure.phases[0].cell.b.value = 5.0
    project.refinement.structure.phases[0].cell.c.value = 6.0
    out = client.post("/api/structure/symmetry/preview",
                      {"phase": 0, "space_group": "P 1 1 21/b"})[1]
    note = next(n for n in out["notes"] if n["kind"] == "setting_change")
    assert "same space group (No. 14)" in note["message"]
    assert "unique axis b" in note["message"] and "unique axis c" in note["message"]

    # (3) …and the free set: a dof path that vanishes, and one that survives with
    #     a different direction behind it — the second warns nowhere at all today
    client.patch("/api/params", {"vary": {"phases.*.atoms.*.dof.*": True}})
    out = client.post("/api/structure/symmetry/preview",
                      {"phase": 0, "space_group": "P 1 2/m 1"})[1]
    kinds = {n["kind"]: n for n in out["notes"]}
    assert kinds["free_paths_dropped"]["where"] == ["phases.0.atoms.B.dof.2"]
    assert kinds["free_paths_renumbered"]["where"] == ["phases.0.atoms.B.dof.1"]
    assert "positional" in kinds["free_paths_renumbered"]["message"]


def test_a_supergroup_that_moves_no_parameter_still_says_the_cell_doubled(
        blank, tmp_path, pattern_file):
    """Found by driving the real page, and invisible to every diff that existed.

    Real NAC, ``I 21 3`` → ``I 41 3 2``: every stabiliser keeps its order, every
    site keeps its DOF count, the cell ties are the same and the centring is the
    same — so the entry diff is *empty* and the panel read "no parameter gains or
    loses a tie".  What actually happens is that every orbit doubles (12→24,
    8→16, 24→48), the cell holds twice as many atoms, and the phase scale means
    something else.  The multiplicity is the only thing that says so.
    """
    from rietx.crystallography.cif import structure_from_cif

    session, client = blank
    project = _open(session, tmp_path / "supergroup.rex", pattern_file)
    nac = structure_from_cif(str(Path(__file__).parent / "data" / "cod_1000236.cif"))
    project.refinement.structure = nac
    assert nac.phases[0].space_group == "I 21 3"

    out = client.post("/api/structure/symmetry/preview",
                      {"phase": 0, "space_group": "I 41 3 2"})[1]
    assert out["blocked"] is False
    assert out["entries"] == {"added": [], "removed": [], "tied": [], "untied": [],
                              "locked": [], "unlocked": []}
    note = next(n for n in out["notes"] if n["kind"] == "multiplicity_change")
    assert "168 atoms instead of 84" in note["message"]    # 12+8+8+24+24+8, ×2
    sites = {s["label"]: s for s in out["sites"]}
    assert sites["Ca1"]["from"]["order"] == sites["Ca1"]["to"]["order"] == 2
    assert (sites["Ca1"]["from"]["multiplicity"],
            sites["Ca1"]["to"]["multiplicity"]) == (12, 24)
    assert (sites["F1"]["from"]["multiplicity"],
            sites["F1"]["to"]["multiplicity"]) == (24, 48)


def test_an_orbit_collision_blocks_only_when_the_occupancies_say_it_is_one(
        blank, tmp_path, pattern_file):
    """``select_orbit_ops`` dedups *within* one atom's orbit, so two
    asymmetric-unit atoms a higher symmetry maps together are counted twice — and
    nothing in the package checks it.  A *mixed* site is the same geometry and is
    not a bug, so the criterion is the shared occupancy rather than a guess."""
    from rietx.schemas.structure import Atom

    session, client = blank
    project = _open(session, tmp_path / "orbit.rex", pattern_file)
    phase = project.refinement.structure.phases[0]
    # distinct under P 4/m m m (z is the unique axis); one orbit under P m -3 m
    phase.space_group = "P 4/m m m"
    phase.atoms.append(Atom(label="X1", species="B", x={"value": 0.3},
                            y={"value": 0.0}, z={"value": 0.0}))
    phase.atoms.append(Atom(label="X2", species="B", x={"value": 0.0},
                            y={"value": 0.0}, z={"value": 0.3}))

    out = client.post("/api/structure/symmetry/preview",
                      {"phase": 0, "space_group": "P m -3 m"})[1]
    note = next(n for n in out["notes"] if n["kind"] == "orbit_collision")
    assert note["where"] == ["phases.0.atoms.X1", "phases.0.atoms.X2"]
    assert "occupancies sum to 2" in note["message"]
    assert out["blocked"] is True and not out["refusals"]

    head = client.get("/api/history")[1]["head"]
    status, payload = client.post("/api/structure/symmetry",
                                  {"phase": 0, "space_group": "P m -3 m"})
    assert status == 400
    assert payload["error"]["code"] == "SYMMETRY_REFUSED"
    assert client.get("/api/history")[1]["head"] == head

    # halve them and the same geometry is a legal mixed site: a note, not a gate
    for atom in phase.atoms[2:]:
        atom.occ.value = 0.5
    out = client.post("/api/structure/symmetry/preview",
                      {"phase": 0, "space_group": "P m -3 m"})[1]
    assert out["blocked"] is False
    assert [n["kind"] for n in out["notes"] if n["kind"].startswith("orbit")] \
        == ["orbit_collision_shared"]


def _committed_structures():
    """Every CIF in the repository that reads as a structure."""
    import warnings

    from rietx.crystallography.cif import structure_from_cif

    package = Path(rx.__file__).parent / "data"
    for path in sorted([*DATA.rglob("*.cif"), *package.rglob("*.cif")]):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                yield path.name, structure_from_cif(path)
        except ValueError:
            continue           # a pattern-only CIF, or one refused on purpose


def test_how_close_two_orbits_come_before_they_are_one_site():
    """``ORBIT_COLLISION_TOL`` sits in a gap.  Two spellings of one site differ
    by the rounding of two printed coordinates (1e-4 at four decimals), and the
    closest pair of *different* sites in any committed structure is 0.028 of a
    cell edge apart, so ten times the tolerance would call the same pairs."""
    from rietx.gui.symmetry import ORBIT_COLLISION_TOL, _orbits, orbit_collisions
    from rietx.schemas.structure import Atom

    base = perturbed_models()[0]
    for apart, found in ((5e-4, [(0, 1)]), (2e-3, [])):
        phase = base.phases[0].model_copy(deep=True)
        phase.space_group = "P 1"
        phase.atoms = [Atom(label=n, species="B", x={"value": 0.2 + d},
                            y={"value": 0.1}, z={"value": 0.3})
                       for n, d in (("X1", 0.0), ("X2", apart))]
        structure = rx.Structure(phases=[phase])
        assert [members for members, _ in orbit_collisions(structure, 0)] == found

    nearest = []
    for _name, structure in _committed_structures():
        for i in range(len(structure.phases)):
            orbits = _orbits(structure, i)
            for k, one in enumerate(orbits):
                for other in orbits[k + 1:]:
                    d = one[:, None, :] - other[None, :, :]
                    d = np.abs(((d + 0.5) % 1.0) - 0.5).max(axis=-1).min()
                    if d > 0.0:       # exactly 0 is a mixed site, listed twice
                        nearest.append(float(d))
    assert len(nearest) > 100
    assert min(nearest) > 10 * ORBIT_COLLISION_TOL


def test_how_far_off_its_site_a_typed_position_may_sit():
    """``POSITION_TOL`` from both sides, on a site free along one axis, and
    every coordinate a committed CIF carries is where its site allows."""
    from rietx.gui.symmetry import position_values

    structure = perturbed_models()[0]            # B on 6f, (x, 1/2, 1/2)
    x = structure.phases[0].atoms[1].x.value
    near = position_values(structure, "phases.0.atoms.B", [x + 0.01, 0.5 + 5e-7, 0.5])
    assert list(near["values"].values()) == pytest.approx([0.01], abs=1e-12)
    with pytest.raises(ValueError, match="cannot reach"):
        position_values(structure, "phases.0.atoms.B", [x + 0.01, 0.5 + 2e-6, 0.5])
    # a site with nothing free: the same bar
    assert position_values(structure, "phases.0.atoms.La", [5e-7, 0.0, 0.0])["values"] == {}
    with pytest.raises(ValueError, match="fully fixed"):
        position_values(structure, "phases.0.atoms.La", [2e-6, 0.0, 0.0])

    seen = 0
    for name, structure in _committed_structures():
        for i, phase in enumerate(structure.phases):
            for atom in phase.atoms:
                xyz = [atom.x.value, atom.y.value, atom.z.value]
                out = position_values(structure, f"phases.{i}.atoms.{atom.label}", xyz)
                assert out == {"values": {}, "nearest": xyz}, (name, atom.label)
                seen += 1
    assert seen > 100


def test_the_letter_caches_size_changes_no_letter(monkeypatch):
    """``LETTER_CACHE`` saves searches and answers nothing: structures asked for
    in turn get the same letters with one entry kept as with the default."""
    from functools import lru_cache

    from rietx.gui import symmetry

    structures = [s for _, s in _committed_structures() if len(s.phases[0].atoms) < 9][:4]
    assert len(structures) == 4
    asked = structures * 2
    symmetry._letters_for.cache_clear()
    default = [symmetry.site_letters(s, 0) for s in asked]
    assert symmetry._letters_for.cache_info().hits >= 4
    kept = symmetry._letters_for.cache_info().misses
    one = lru_cache(maxsize=1)(symmetry._letters_for.__wrapped__)
    monkeypatch.setattr(symmetry, "_letters_for", one)
    assert [symmetry.site_letters(s, 0) for s in asked] == default
    assert one.cache_info().misses > kept     # the small cache did search again
    assert any("wyckoff" in row for rows in default for row in rows)


def test_an_operation_list_phase_resolves_its_list_on_every_symmetry_route(
        blank, tmp_path, pattern_file):
    """A bracketed label is not a symbol, so the GUI reads the list (#448).

    ``phase_facts`` and the preview's orbit expansion asked ``get_spacegroup``
    for the label, so both routes served an ``error`` row beside working sites,
    the ``.rxt`` phase line read "unresolvable symbol", and the preview compared
    against no orbits at all.  The list here is ``P 4/m m m``'s own, under a
    bracketed label, and the collision is the one the test above uses.
    """
    import gemmi

    from rietx.gui.textdoc import _phase_comment
    from rietx.schemas.structure import Atom

    session, client = blank
    project = _open(session, tmp_path / "listed.rex", pattern_file)
    structure = project.refinement.structure
    ops = [op.triplet() for op in gemmi.SpaceGroup("P 4/m m m").operations()]
    phase = type(structure.phases[0]).model_validate({
        **dict(structure.phases[0]), "space_group": "P 4/m m m [explicit]",
        "symmetry_operations": ops})
    phase.atoms.append(Atom(label="X1", species="B", x={"value": 0.3},
                            y={"value": 0.0}, z={"value": 0.0}))
    phase.atoms.append(Atom(label="X2", species="B", x={"value": 0.0},
                            y={"value": 0.0}, z={"value": 0.3}))
    structure.phases[0] = phase

    for facts in (client.get("/api/structure")[1]["symmetry"][0],
                  client.get("/api/structure/symmetry?phase=0")[1]["symmetry"]):
        assert "error" not in facts, facts
        assert facts["xhm"] == "P 4/m m m [explicit]"
        assert facts["n_operations"] == 16 and facts["hall"] is None
        assert facts["crystal_system"] == "tetragonal"
        assert facts["ties"] == {"b": "a"}
    assert _phase_comment(phase) == ("P 4/m m m [explicit]: 16 operations, "
                                     "closest type No. 123, tetragonal, "
                                     "Laue 4/mmm")

    # the symbol replaces the list, and the orbits on both sides are real
    out = client.post("/api/structure/symmetry/preview",
                      {"phase": 0, "space_group": "P m -3 m"})[1]
    note = next(n for n in out["notes"] if n["kind"] == "orbit_collision")
    assert note["where"] == ["phases.0.atoms.X1", "phases.0.atoms.X2"]
    assert out["blocked"] is True and not out["refusals"]
    assert "setting_change" not in [n["kind"] for n in out["notes"]]
    sites = {s["label"]: s for s in out["sites"]}
    assert (sites["X1"]["from"]["multiplicity"],
            sites["X1"]["to"]["multiplicity"]) == (4, 6)
    # …and the list's own symbol is the same group: nothing to collide, no gate
    out = client.post("/api/structure/symmetry/preview",
                      {"phase": 0, "space_group": "P 4/m m m"})[1]
    assert out["blocked"] is False
    assert not [n for n in out["notes"] if n["kind"].startswith("orbit")]


def test_a_shared_site_is_judged_as_a_group_and_never_as_pairs(blank, tmp_path,
                                                               pattern_file):
    """Three atoms at occ 0.4 are 1.2 on one site; no *pair* of them exceeds 1.

    Coincidence is transitive — A with B and B with C means all three are one
    site — and the verdict is a sum over the site, so reading it pairwise is not
    a coarser answer but a wrong one.  It also decides the wording: "keep one
    atom of the 3" is advice a pairwise message cannot give.
    """
    from rietx.schemas.structure import Atom

    session, client = blank
    project = _open(session, tmp_path / "triple.rex", pattern_file)
    phase = project.refinement.structure.phases[0]
    phase.space_group = "P 4/m m m"
    # three points a 4-fold about z leaves distinct and P m -3 m's 3-folds merge
    for label, xyz in (("X1", (0.3, 0.0, 0.0)), ("X2", (0.0, 0.0, 0.3)),
                       ("X3", (0.0, 0.3, 0.0))):
        phase.atoms.append(Atom(label=label, species="B",
                                x={"value": xyz[0]}, y={"value": xyz[1]},
                                z={"value": xyz[2]}, occ={"value": 0.4}))

    out = client.post("/api/structure/symmetry/preview",
                      {"phase": 0, "space_group": "P m -3 m"})[1]
    note = next(n for n in out["notes"] if n["kind"] == "orbit_collision")
    assert note["where"] == ["phases.0.atoms.X1", "phases.0.atoms.X2",
                             "phases.0.atoms.X3"]
    assert "X1, X2 and X3" in note["message"]
    assert "occupancies sum to 1.2" in note["message"]
    assert "one atom of the 3" in note["message"]
    assert out["blocked"] is True

    # …and the same three at 1/3 each are a legal three-way mixed site
    for atom in phase.atoms[2:]:
        atom.occ.value = 1.0 / 3.0
    out = client.post("/api/structure/symmetry/preview",
                      {"phase": 0, "space_group": "P m -3 m"})[1]
    assert out["blocked"] is False
    assert [n["kind"] for n in out["notes"] if n["kind"].startswith("orbit")] \
        == ["orbit_collision_shared"]


def test_an_incompatible_model_is_refused_before_any_history_node_is_written(
        blank, tmp_path, pattern_file):
    """The regression this WP exists for, and it was never about the space group.

    Measured before the fix: ``PATCH /api/structure`` with an aniso tensor no
    longer allowed **succeeded**, recorded an ``edit_model`` node, and then
    surfaced as a 500 ``INTERNAL_ERROR`` on the panel's next ``GET /api/params``
    — because a ``ValueError`` out of ``ParameterTable`` is not a ``GuiError``.
    The head then stood at a state whose table cannot build and a history
    checkout was the only way out.  The gate is in ``_edit``, so it covers every
    whole-model verb, and it is on the *candidate*, so an edit that repairs a
    broken head still passes.
    """
    session, client = blank
    project = _open(session, tmp_path / "gate.rex", pattern_file)
    client.post("/api/structure/aniso", {"path": "phases.0.atoms.La", "on": True})
    head = client.get("/api/history")[1]["head"]

    structure = client.get("/api/structure")[1]["structure"]
    structure["phases"][0]["atoms"][0]["aniso"]["u12"]["value"] = 0.004
    status, payload = client.patch("/api/structure", {"structure": structure})
    assert status == 400, payload
    assert payload["error"]["code"] == "MODEL_REFUSED"
    assert payload["error"]["where"] == ["phases.0.atoms.La"]
    assert "nearest allowed tensor" in payload["error"]["message"]

    assert client.get("/api/history")[1]["head"] == head      # nothing committed
    assert client.get("/api/params")[0] == 200                # and still readable

    # the escape hatch has to keep working: put the model into the state the old
    # bug left behind, and the verb that repairs it must not be gated by it
    project.refinement.structure.phases[0].atoms[0].aniso.u12.value = 0.004
    assert client.get("/api/params")[0] == 500                # the 500 of record
    assert client.post("/api/structure/symmetry/preview",
                       {"phase": 0, "space_group": "P 1"})[0] == 200
    status, payload = client.post("/api/structure/symmetry",
                                  {"phase": 0, "space_group": "P 1"})
    assert status == 200, payload
    assert payload["node_id"] is not None
    assert client.get("/api/params")[0] == 200


def test_the_symmetry_verb_commits_one_node_and_says_what_it_did(blank, tmp_path,
                                                                 pattern_file):
    """One ``edit_model`` node, through the same path every model edit takes."""
    session, client = blank
    _open(session, tmp_path / "apply.rex", pattern_file)
    before = client.get("/api/params")[1]["parameters"]
    assert {r["path"] for r in before if r["path"] == "phases.0.cell.c"}

    status, payload = client.post("/api/structure/symmetry",
                                  {"phase": 0, "space_group": "P 4/m m m"})
    assert status == 200, payload
    assert payload["changed"] is True
    assert session.project.history[payload["node_id"]].action.kind == "edit_model"
    assert payload["structure"]["phases"][0]["space_group"] == "P 4/m m m"
    assert payload["symmetry"][0]["crystal_system"] == "tetragonal"
    # the tie really went: c is now its own row, and the causes say so for b only
    rows = {r["path"]: r for r in client.get("/api/params")[1]["parameters"]}
    assert rows["phases.0.cell.c"]["tie"] is None
    causes = client.get("/api/structure")[1]["causes"]
    assert "phases.0.cell.c" not in causes and "phases.0.cell.b" in causes

    # the same symbol again is a no-op rather than a second node
    payload = client.post("/api/structure/symmetry",
                          {"phase": 0, "space_group": "P 4/m m m"})[1]
    assert payload["changed"] is False and payload["node_id"] is None


def test_settings_persist_without_anyone_pressing_save(blank, tmp_path,
                                                       pattern_file):
    """The close dialog has nothing to confirm, so a settings verb must save."""
    session, client = blank
    root = tmp_path / "settings.rex"
    _open(session, root, pattern_file)

    status, payload = client.post("/api/project", {
        "mode": "lebail", "two_theta_limits": [5.0, 20.0],
        "excluded_regions": [[8.0, 8.5]], "ui": {"panel": "params"}})
    assert status == 200, payload
    assert payload["doc"]["mode"] == "lebail"
    assert payload["doc"]["excluded_regions"] == [[8.0, 8.5]]

    on_disk = json.loads((root / "project.json").read_text(encoding="utf-8"))
    assert on_disk["mode"] == "lebail"
    assert on_disk["two_theta_limits"] == [5.0, 20.0]
    assert on_disk["ui"] == {"panel": "params"}
    # the mask reached the pattern too, not just the document
    assert session.project.data.excluded_regions == [(8.0, 8.5)]

    # a ui key set to null is dropped rather than stored as null
    assert client.post("/api/project", {"ui": {"panel": None}})[1]["doc"]["ui"] == {}
    assert client.post("/api/project", {"nonsense": 1})[0] == 400



def test_the_source_wavelengths_ride_on_the_document(blank, tmp_path, pattern_file):
    """WP-1213: the plot's readout needs λ, and the instrument is who has it.

    Two jobs, one list: ``d = λ/(2 sin θ)`` under the pointer takes the primary
    line, and a candidate tick names the line it belongs to (``GET
    /api/index/ticks`` returns an *index* into this list, never a wavelength).
    On the settings document rather than on the window payload because λ is a
    fact about the instrument and not about a fitted curve — the raw view, which
    is where a cell is indexed, has no window at all.
    """
    session, client = blank
    project = _open(session, tmp_path / "lambda.rex", pattern_file)
    lines = project.refinement.instrument.source.lines
    assert client.get("/api/project")[1]["data"]["wavelengths"] == [
        pytest.approx(line.wavelength.value) for line in lines]

    # …and it follows the instrument, which is the whole reason it is not read
    # off the peak document's own `wavelength` (the λ the picker ran at, which
    # an instrument edit afterwards leaves behind)
    instrument = rx.Instrument.bragg_brentano(radiation="CuKa").model_dump(mode="json")
    status, payload = client.patch("/api/instrument", {"instrument": instrument})
    assert status == 200, payload
    served = client.get("/api/project")[1]["data"]["wavelengths"]
    assert served == [pytest.approx(1.5405929), pytest.approx(1.5444274)]

def test_the_masked_channels_have_one_authority_and_three_readers(blank, tmp_path,
                                                                  pattern_file):
    """WP-1033: what is drawn, what is documented and what is fitted agree.

    The three readers are the project document's ``n_fitted``, the ``.rxt``
    document's ``limits``/``excluded`` lines, and the plot's payloads — and the
    thing they must agree about is a *set of channels*, which is why the
    assertion is a count against ``Project.fitted_mask`` rather than a
    re-derivation of the intersection here.
    """
    session, client = blank
    root = tmp_path / "masked.rex"
    project = _open(session, root, pattern_file)
    n_points = project.data_ref.n_points
    assert client.get("/api/project")[1]["data"]["n_fitted"] == n_points

    status, payload = client.post("/api/project", {
        "two_theta_limits": [8.0, 19.0], "excluded_regions": [[13.0, 16.0]]})
    assert status == 200, payload
    n_fitted = payload["data"]["n_fitted"]
    assert n_fitted == int(session.project.fitted_mask().sum()) < n_points

    # the text document renders the same two facts, in its own grammar
    text = client.get("/api/textdoc")[1]["text"]
    assert "limits 8 19" in text
    assert "excluded 13 16" in text

    # and one typed *into* the document comes back out of the settings route
    # inside the limits, or it would remove nothing that was there
    edited = text.replace("excluded 13 16", "excluded 13 16  17 18")
    status, payload = client.put("/api/textdoc", {"text": edited,
                                                  "base_revision": None})
    assert status == 200, payload
    doc = client.get("/api/project")[1]
    assert doc["doc"]["excluded_regions"] == [[13.0, 16.0], [17.0, 18.0]]
    assert doc["data"]["n_fitted"] < n_fitted


def test_an_inverted_range_is_refused_in_one_sentence_by_every_surface(
        blank, tmp_path, pattern_file):
    """One authority for the words, three surfaces quoting them (WP-1033)."""
    from pydantic import ValidationError

    session, client = blank
    root = tmp_path / "inverted.rex"
    project = _open(session, root, pattern_file)

    status, payload = client.post("/api/project", {"two_theta_limits": [60.0, 20.0]})
    assert status == 400
    assert payload["error"]["message"] == (
        "two_theta_limits must run low to high: (60.0, 20.0) is inverted")
    assert payload["error"]["where"] == ["two_theta_limits"]
    assert client.post("/api/project", {"excluded_regions": [[5.0, 5.0]]})[1][
        "error"]["message"].endswith("(5.0, 5.0) is empty")
    # refused, so nothing moved — neither the document nor the pattern
    assert project.doc.two_theta_limits is None
    assert project.data.excluded_regions == []

    # the document itself refuses a bare assignment, which is what makes a
    # hand-edited project.json refuse to load too
    with pytest.raises(ValidationError):
        project.doc.two_theta_limits = (60.0, 20.0)

    # and the text document says the same thing with a line number attached
    text = client.get("/api/textdoc")[1]["text"].replace("limits none",
                                                         "limits 60 20")
    status, payload = client.put("/api/textdoc", {"text": text,
                                                  "base_revision": None})
    assert status == 400
    detail = payload["error"]["details"][0]
    assert detail["message"] == (
        "limits must run low to high: (60.0, 20.0) is inverted")
    assert detail["line"] > 0


def test_the_curves_carry_the_channels_the_result_dropped(fitted):
    """WP-1033: a band needs something to shade, and a range needs an outside.

    Measured before it was designed: ``compile_model`` masks first, so a result
    carries only the surviving channels and the plot's axis autoranges *inside*
    the fit range — on this fixture a 3–24° pattern came back as 8.005–18.990°,
    with zero points inside a 3° exclusion.  Shading alone would have drawn a
    band over a hole. The curves route sends every channel and says which the
    protocol keeps (WP-1461, D4), so the masked ones are the rest.
    """
    session, client, project = fitted
    try:
        before = _packed(client, "/api/result/curves")
        assert len(before.arrays["kept"]) == len(before.arrays["two_theta"])
        assert before.header["stale"] is False

        assert client.post("/api/project",
                           {"excluded_regions": [[13.0, 16.0]]})[0] == 200
        got = _packed(client, "/api/result/curves")
        tt, kept = got.arrays["two_theta"], got.arrays["kept"]
        # the masked points are the channels `kept` leaves out, and in no residual
        n_masked = len(tt) - len(kept)
        assert n_masked == int((~project.fitted_mask()).sum()) > 0
        assert not ((tt[kept] >= 13.0) & (tt[kept] <= 16.0)).any()
        # …and the curves on screen predate the change, which the route says
        # rather than leaving the client to compare counts
        assert got.header["stale"] is True

        # the raw peak view is masked by the same document and carries the
        # same arm — it is the only view a project has before its first fit
        session.peaks_pick({})
        pattern = client.get("/api/peaks")[1]["pattern"]
        assert pattern["n_excluded"] == n_masked
        assert not any(13.0 <= tt <= 16.0 for tt in pattern["two_theta"])
    finally:
        # a module fixture: give the next reader the pattern it expects
        client.post("/api/project", {"excluded_regions": []})


def test_a_refit_makes_the_channel_count_the_fit_agree_with_the_document(
        blank, tmp_path, pattern_file):
    """The pin behind the whole feature: ``fitted_mask`` and ``compile_model``.

    ``Project.fitted_mask`` is the GUI's authority for which channels are in
    the residual and ``compile_model``'s first act is the fit's — two lines,
    one fact, and nothing but this test stops them drifting.  The count is also
    the acceptance check: a band drawn over points still in the residual is
    worse than no band at all.
    """
    session, client = blank
    project = _open(session, tmp_path / "channels.rex", pattern_file)
    assert client.post("/api/project", {"two_theta_limits": [8.0, 19.0],
                                        "excluded_regions": [[13.0, 16.0]]})[0] == 200
    status, run = client.post("/api/run", {"kind": "stage", "stage": {
        "name": "scale", "turn_on": ["phases.*.scale"], "max_iter": 5}})
    assert status == 200, run
    _wait_idle(client)

    result = project.refinement.result_
    assert len(result.two_theta) == int(project.fitted_mask().sum())
    assert _packed(client, "/api/result/curves").header["stale"] is False


def test_plan_selection_and_the_preset_it_matches(blank, tmp_path, pattern_file):
    session, client = blank
    _open(session, tmp_path / "plan.rex", pattern_file)
    status, payload = client.get("/api/plan")
    assert status == 200
    assert payload["preset"] == "mccusker_default"   # derived, not stored
    assert payload["selected"] is True
    n_stages = len(payload["plan"]["stages"])

    status, payload = client.put("/api/plan", {"preset": "profile_only"})
    assert status == 200 and payload["preset"] == "profile_only"

    edited = payload["plan"]
    edited["stages"] = edited["stages"][:1]
    status, payload = client.put("/api/plan", {"plan": edited})
    assert status == 200
    assert payload["preset"] is None and len(payload["plan"]["stages"]) == 1
    assert n_stages > 1

    assert client.put("/api/plan", {"preset": "no_such_plan"})[0] == 400
    assert client.put("/api/plan", {"plan": {"stages": []}})[0] == 400
    assert client.get("/api/plans")[1]["plans"][0]["when_to_use"]


def test_a_plan_with_no_iteration_budget_is_refused_at_input_not_on_read(
        blank, tmp_path, pattern_file):
    """New input meets the refusal where it enters (WP-1947, review of #1640).

    ``StageSpec`` takes a stored ``max_iter`` of 0 so that an old project
    opens, which leaves the plan route as the place a new plan is refused:
    4xx at the stage's own path, with nothing stored.
    """
    session, client = blank
    project = _open(session, tmp_path / "plan.rex", pattern_file)
    before = client.get("/api/plan")[1]["plan"]
    edited = {**before, "stages": [
        {**before["stages"][0], "max_iter": 0}, *before["stages"][1:]]}
    status, payload = client.put("/api/plan", {"plan": edited})
    assert status == 400, payload
    assert payload["error"]["where"] == ["plan.stages.0.max_iter"]
    assert "max_iter=0" in payload["error"]["message"]
    assert project.doc.plan.stages[0].max_iter == before["stages"][0]["max_iter"]
    assert client.get("/api/plan")[1]["plan"] == before

    # an old project holding a budget of 0 still shows its plan, so the editor
    # can correct it, and a corrected plan is stored
    project.doc.plan = type(project.doc.plan).model_validate(
        {**project.doc.plan.model_dump(mode="json"), "stages": edited["stages"]})
    status, payload = client.get("/api/plan")
    assert status == 200, payload
    assert payload["plan"]["stages"][0]["max_iter"] == 0
    assert client.put("/api/plan", {"plan": before})[0] == 200


# ----------------------------------------------------------------------
# the plan resolved against the live table (WP-1208)
# ----------------------------------------------------------------------
def _ladder(client) -> dict:
    status, payload = client.get("/api/plan/resolve")
    assert status == 200, payload
    return payload


def test_plan_resolve_is_the_ladder_a_cumulative_plan_climbs(blank, tmp_path,
                                                             pattern_file):
    """Each stage frees a named set *on top of* the last, and says which.

    The three buckets partition the matched paths — a path a stage's globs
    reach is freed here, was free already, or is held — so ``n_matched`` is
    their sum for every stage, and nothing can fall between them.
    """
    session, client = blank
    _open(session, tmp_path / "ladder.rex", pattern_file)
    payload = _ladder(client)

    assert payload["mode"] == "rietveld"
    assert [s["name"] for s in payload["stages"]] == [
        "scale_bkg", "zero", "cell", "profile_w", "profile"]

    seen: set[str] = set()
    for stage in payload["stages"]:
        assert (len(stage["frees"]) + len(stage["already"]) + len(stage["held"])
                == stage["n_matched"]), stage["name"]
        # cumulative: nothing is freed twice, and the count is the running union
        assert not seen & set(stage["frees"]), stage["name"]
        seen |= set(stage["frees"])
        assert stage["n_free"] == len(seen), stage["name"]

    # …and the counts climb rather than repeating one another
    counts = [s["n_free"] for s in payload["stages"]]
    assert counts == sorted(counts) and counts[-1] > counts[0]
    assert payload["n_free_final"] == counts[-1] < payload["n_parameters"]

    # the cell stage is the one with something to explain: six paths matched,
    # one freed, five held by the cubic symmetry
    cell = next(s for s in payload["stages"] if s["name"] == "cell")
    assert cell["frees"] == ["phases.0.cell.a"]
    assert {h["path"] for h in cell["held"]} == {
        f"phases.0.cell.{name}" for name in ("b", "c", "alpha", "beta", "gamma")}
    assert all(h["held_because"] for h in cell["held"])
    tied = next(h for h in cell["held"] if h["path"] == "phases.0.cell.b")
    assert tied["held_because"].startswith("tied: =")


def test_plan_resolve_names_what_a_stage_fixes(blank, tmp_path, pattern_file):
    """A stage's ``turn_off`` (WP-2208): ``fixes`` names the free paths it took,
    the free count falls by them, and the buckets still partition the frees."""
    session, client = blank
    _open(session, tmp_path / "fixes.rex", pattern_file)
    plan = {"stages": [
        {"name": "one", "turn_on": ["phases.*.scale", "instrument.background.*",
                                    "instrument.zero_shift"]},
        {"name": "two", "turn_on": ["phases.*.cell.*"],
         "turn_off": ["instrument.zero_shift"]}],
        # declared, not inherited: off by default since WP-2222
        "closing_window_tol": CLOSING_WINDOW_TOL}
    status, payload = client.put("/api/plan", {"plan": plan})
    assert status == 200, payload
    assert payload["plan"]["stages"][1]["turn_off"] == ["instrument.zero_shift"]
    ladder = _ladder(client)
    one, two = ladder["stages"]
    # the closing stage keeps the fix, as a literal path
    assert ladder["closing"]["fixes"] == ["instrument.zero_shift"]
    assert one["fixes"] == [] and "instrument.zero_shift" in one["frees"]
    assert two["fixes"] == ["instrument.zero_shift"]
    assert two["turn_off"] == ["instrument.zero_shift"]
    assert two["n_free"] == one["n_free"] + len(two["frees"]) - 1
    for stage in (one, two):
        assert (len(stage["frees"]) + len(stage["already"]) + len(stage["held"])
                == stage["n_matched"]), stage["name"]


@pytest.mark.parametrize("mode, freed", [("rietveld", False), ("lebail", True)])
def test_plan_resolve_judges_a_zero_scale_by_the_projects_mode(
        blank, tmp_path, pattern_file, mode, freed):
    """A phase whose scale is fixed at 0 is out of a Rietveld pattern and in a
    Le Bail one, so its held cell pins λ in the second only (WP-2148)."""
    session, client = blank
    project = _open(session, tmp_path / "zero.rex", pattern_file)
    project.refinement.set_values({"phases.0.scale": 0.0})
    project.doc.mode = mode
    wavelength = "instrument.source.lines.0.wavelength"
    status, payload = client.put("/api/plan", {"plan": {"stages": [
        {"name": "lam", "turn_on": [wavelength]}]}})
    assert status == 200, payload
    assert (wavelength in _ladder(client)["stages"][0]["frees"]) is freed


def test_plan_resolve_settles_the_wavelength_fence_as_the_run_does(
        blank, tmp_path, pattern_file):
    """The panel replays a stage's frees and fixes, and the λ fence settles on
    the set the stage leaves free (WP-2148).  A stage that frees every cell and
    fixes the first phase's, beside a held second cell, frees λ in the run, so
    the panel must list it under ``frees`` and not under ``held`` with the
    reason "a free wavelength needs a phase's cell held"."""
    from tests.test_wavelength_freedom import WL, _ds, _mixture

    session, client = blank
    root = tmp_path / "fence.rex"
    rx.Project.create(root, pattern=pattern_file, structure=_mixture(),
                      instrument=_ds(1.5406), plan="mccusker_default")
    session.project_open({"path": str(root)})
    plan = {"stages": [
        {"name": "lam_cell", "turn_on": ["phases.*.cell.*", WL],
         "turn_off": ["phases.0.cell.*"]}],
        "closing_window_tol": CLOSING_WINDOW_TOL}
    status, payload = client.put("/api/plan", {"plan": plan})
    assert status == 200, payload
    stage = _ladder(client)["stages"][0]
    assert WL in stage["frees"], stage
    assert WL not in [h["path"] for h in stage["held"]], stage


def test_plan_resolve_names_what_no_stage_frees(blank, tmp_path, pattern_file):
    """``never_freed`` (WP-2231, the Plan tab's last row) is every refinable row
    outside every stage's frees, and nothing a stage frees or a row that cannot
    be freed."""
    session, client = blank
    _open(session, tmp_path / "never.rex", pattern_file)
    plan = {"stages": [{"name": "one", "turn_on": ["phases.*.scale"]},
                       {"name": "two", "turn_on": ["phases.*.cell.*"]}],
            "closing_window_tol": CLOSING_WINDOW_TOL}
    status, payload = client.put("/api/plan", {"plan": plan})
    assert status == 200, payload
    ladder = _ladder(client)
    status, params = client.get("/api/params")
    assert status == 200
    refinable = {row["path"] for row in params["parameters"] if row["refinable"]}
    freed = {path for stage in ladder["stages"] for path in stage["frees"]}
    assert freed == {"phases.0.scale", "phases.0.cell.a"}
    assert set(ladder["never_freed"]) == refinable - freed
    assert "instrument.zero_shift" in ladder["never_freed"]
    # the cubic cell's tied lengths are held, never offered as unfreed
    assert "phases.0.cell.b" not in ladder["never_freed"]


def test_plan_resolve_matches_exactly_the_way_fnmatch_does(blank, tmp_path,
                                                           pattern_file):
    """The route's matcher is the corpus's, over the corpus's own globs.

    ``tests/data/gui/fnmatch_cases.json`` is the authority two matchers are
    held to (WP-1011: python's ``fnmatchcase`` and ``lib/fnmatch.ts``).  This
    makes it three — a stage's ``turn_on`` is the same string, and a route
    that resolved it differently would put a preview in front of a person that
    the run then contradicts.
    """
    from fnmatch import fnmatchcase

    session, client = blank
    _open(session, tmp_path / "corpus.rex", pattern_file)
    corpus = json.loads(
        (Path(__file__).parent / "data" / "gui" / "fnmatch_cases.json")
        .read_text(encoding="utf-8"))
    globs = [entry["pattern"] for entry in corpus["patterns"]]
    # one stage per glob, so each stage's matched set is that glob's alone
    stages = [{"name": f"s{k}", "turn_on": [glob]} for k, glob in enumerate(globs)]
    assert client.put("/api/plan", {"plan": {"stages": stages}})[0] == 200

    paths = [row["path"] for row in client.get("/api/params")[1]["parameters"]]
    payload = _ladder(client)
    assert len(payload["stages"]) == len(globs)
    for glob, stage in zip(globs, payload["stages"], strict=True):
        matched = ({p["path"] for p in stage["held"]}
                   | set(stage["frees"]) | set(stage["already"]))
        assert matched == {p for p in paths if fnmatchcase(p, glob)}, glob
    # the check would pass vacuously on a plan that matched nothing
    assert sum(s["n_matched"] for s in payload["stages"]) > 100


def test_a_plan_replaces_the_vary_flags_it_does_not_continue_them(blank, tmp_path,
                                                                  pattern_file):
    """``fit`` holds everything first, so a hand-freed row a plan never names
    is set aside — the surprise this panel exists to name."""
    session, client = blank
    project = _open(session, tmp_path / "aside.rex", pattern_file)
    assert _ladder(client)["set_aside"] == []

    freed = client.patch("/api/params",
                         {"vary": {"phases.*.atoms.*.biso": True}})[1]
    assert freed["changed"]["vary"]["phases.*.atoms.*.biso"]
    aside = _ladder(client)["set_aside"]
    assert aside == freed["changed"]["vary"]["phases.*.atoms.*.biso"]

    # …and the claim is about the run, not about this route: the tick sets
    # each biso to refine in every fit (WP-2341), no stage of mccusker_default
    # frees one, and the fit refuses before any work rather than choosing
    with pytest.raises(ValueError, match="freed by no stage of this plan"):
        project.fit(plan=project.doc.plan or 'mccusker_default')
    assert _ladder(client)["set_aside"] == aside

    # the page is refused before a run starts, with the page's own ways out
    head = client.get("/api/project")[1]["head"]
    status, refused = client.post("/api/run", {"kind": "fit"})
    assert status == 400 and refused["error"]["where"] == aside, refused
    assert "Press Refine ticked" in refused["error"]["message"]
    assert "set_vary" not in refused["error"]["message"]
    assert client.get("/api/project")[1]["head"] == head
    # unticking is one of them
    client.patch("/api/params", {"vary": {"phases.*.atoms.*.biso": False}})
    assert client.post("/api/run", {"kind": "fit"})[0] == 200
    _wait_idle(client)


def test_together_refines_the_ticks_in_order_and_reaches_the_plans_answer(
        blank, tmp_path, pattern_file):
    """Every ticked row and nothing else, staged by the package (WP-2341)."""
    session, client = blank

    def run(project, body):
        status, reply = client.post("/api/run", body)
        assert status == 200
        record = _wait_idle(client)["run"]
        # the plan it ran, which the exported script repeats
        ran = [s["name"] for s in reply.get("plan", {}).get("stages", [])]
        assert bool(ran) == (record["name"] == "cycle" and record["kind"] == "fit")
        if len(record["completed_stages"]) > 1 and ran:
            assert record["completed_stages"] == ran
        return record, {r.path for r in project.parameters() if r.free}

    project = _open(session, tmp_path / "staged.rex", pattern_file)
    staged, free = run(project, {"kind": "fit"})

    project = _open(session, tmp_path / "together.rex", pattern_file)
    ticked = {"kind": "fit", "ticked": True}
    nothing, none_free = run(project, ticked)
    assert nothing["kind"] == "stage" and nothing["name"] == "cycle"
    assert nothing["moves"]["n_free"] == 0 and not none_free
    client.patch("/api/params", {"vary": dict.fromkeys(sorted(free), True)})
    together, after = run(project, ticked)
    assert together["kind"] == "fit" and together["name"] == "cycle"
    assert after == free
    assert together["completed_stages"][0] == "scale_bkg"
    assert together["completed_stages"][-1] == "final"
    assert together["rwp"] == pytest.approx(staged["rwp"], rel=1e-6)
    # a model at rest is refined again in one stage
    assert len(run(project, ticked)[0]["completed_stages"]) == 1


def test_a_pattern_only_project_resolves_to_the_stages_that_reach_nothing(
        blank, tmp_path, pattern_file):
    """Zero phases is a state, not an oversight (WP-1207), and the Plan panel
    is on screen in it: the cell stage matches nothing and says so, rather
    than the plan looking as though it would do something."""
    session, client = blank
    _open(session, tmp_path / "none.rex", pattern_file, structure=None)
    payload = _ladder(client)

    cell = next(s for s in payload["stages"] if s["name"] == "cell")
    assert cell["n_matched"] == 0 and not cell["frees"] and not cell["held"]
    # …while the instrument stages beside it are unaffected
    assert payload["n_free_final"] > 0
    assert any(s["frees"] for s in payload["stages"] if s["name"] != "cell")


def test_plan_resolve_holds_what_the_intensity_mode_force_fixes(blank, tmp_path,
                                                                pattern_file):
    """Le Bail mode's force-fix is ``_run_stage``'s rule, quoted not restated."""
    session, client = blank
    _open(session, tmp_path / "lebail.rex", pattern_file, mode="lebail")
    # spelled out rather than taken from a preset: no Le Bail preset frees a
    # scale, which is this same rule already applied one layer up
    assert client.put("/api/plan", {"plan": {"stages": [
        {"name": "scale_bkg",
         "turn_on": ["phases.*.scale", "instrument.background.*"]}]}})[0] == 200
    payload = _ladder(client)
    assert payload["mode"] == "lebail"

    first = payload["stages"][0]
    assert first["turn_on"][0] == "phases.*.scale"
    scale = next(h for h in first["held"] if h["path"] == "phases.0.scale")
    assert "intensity mode" in scale["held_because"]
    assert "phases.0.scale" not in first["frees"]
    # the background beside it is untouched by the mode and still freed
    assert any(p.startswith("instrument.background.") for p in first["frees"])


def test_a_wavelength_is_held_while_the_cell_it_is_degenerate_with_is_free(
        blank, tmp_path, pattern_file):
    """The fourth held-reason, and the only one that is not a fact about the
    row: it arrives mid-ladder, when an earlier stage frees the cell."""
    session, client = blank
    _open(session, tmp_path / "lam.rex", pattern_file)
    lam = "instrument.source.lines.*.wavelength"

    # on its own, with the cell held, it is an ordinary freeable row…
    assert client.put("/api/plan", {"plan": {"stages": [
        {"name": "lambda_alone", "turn_on": [lam]}]}})[0] == 200
    alone = _ladder(client)["stages"][0]
    assert alone["frees"] and not alone["held"]

    # …and the same glob one stage after the cell is freed is refused, in the
    # row's own words rather than in a sentence written for this route
    assert client.put("/api/plan", {"plan": {"stages": [
        {"name": "cell", "turn_on": ["phases.*.cell.*"]},
        {"name": "lambda_after", "turn_on": [lam]},
    ]}})[0] == 200
    _cell, after = _ladder(client)["stages"]
    assert not after["frees"] and not after["already"]
    held = {h["path"]: h["held_because"] for h in after["held"]}
    assert set(held) == set(alone["frees"])
    assert all("cell held" in why for why in held.values()), held


def test_each_stage_carries_the_rwp_of_the_node_that_ran_it(blank, tmp_path,
                                                            declared_pattern_file):
    """The ladder's Rwp is the history node's, bit for bit — not a second
    number computed for the panel."""
    session, client = blank
    project = _open(session, tmp_path / "rungs.rex", declared_pattern_file)
    plan = client.get("/api/plan")[1]["plan"]
    # the declared stages' Rwp, on data drawn at their windows; the closing
    # stage is tests/test_closing_stage.py's
    plan["closing_window_tol"] = None
    assert client.put("/api/plan", {"plan": plan})[0] == 200
    assert client.post("/api/run", {"kind": "fit"})[0] == 200
    _wait_idle(client)
    payload = _ladder(client)
    got = [s["rwp"] for s in payload["stages"]]
    assert all(r is not None for r in got), got
    assert got == sorted(got, reverse=True), "a staged fit should improve"

    tree = project.refinement.history
    nodes = [n for n in tree.lineage(project.refinement._head_id)
             if n.action.kind == "stage"]
    assert got == [n.metrics.statistics.rwp for n in nodes[:len(got)]]
    # the run's own last number is the last rung's, to the as-optimised
    # staleness root CLAUDE.md describes: a node's metrics are measured on the
    # model frozen where its stage started.  Bit-equal while `profile.y` sits
    # on its floor all stage, as it does here since WP-1938 dropped the floor
    # seed.  WP-1930's seed lifted it, and it moved the windows with it (8e-6
    # relative, measured), so the bar holds either way
    result = project.refinement.result_
    assert got[-1] == pytest.approx(result.statistics.rwp, rel=1e-4)


def test_the_closing_stage_is_the_ladders_last_rung(blank, tmp_path, pattern_file):
    """The stage a plan appends (WP-2002) has a rung of its own, read-only,
    carrying its node's Rwp, which is the answer's to the staleness above: the
    last declared rung's is not (0.04179 there against the result's 0.04156)."""
    session, client = blank
    project = _open(session, tmp_path / "closing.rex", pattern_file)
    # off by default since WP-2222, so no rung until the plan asks for one
    assert _ladder(client)["closing"] is None
    plan = client.get("/api/plan")[1]["plan"]
    plan["closing_window_tol"] = CLOSING_WINDOW_TOL
    assert client.put("/api/plan", {"plan": plan})[0] == 200
    assert client.post("/api/run", {"kind": "fit"})[0] == 200
    _wait_idle(client)
    closing = _ladder(client)["closing"]
    assert closing["name"] == "closing" and closing["window_area_tol"] == 1e-3
    node = project.refinement.history[project.refinement._head_id]
    assert node.action.name == "closing"
    assert closing["rwp"] == node.metrics.statistics.rwp
    result = project.refinement.result_
    assert closing["rwp"] == pytest.approx(result.statistics.rwp, rel=1e-4)

    plan = client.get("/api/plan")[1]["plan"]
    plan["closing_window_tol"] = None
    assert client.put("/api/plan", {"plan": plan})[0] == 200
    assert _ladder(client)["closing"] is None


def test_freeing_a_parameter_does_not_wipe_the_stage_rwp(blank, tmp_path,
                                                         pattern_file):
    """A `set_vary` node sits between the head and the fit's stages, and the
    fit still happened (found in a browser: ticking a parameter while reading
    the panel blanked the whole Rwp column).

    An `edit_model` is the other side of the same rule and ends the run: it
    replaces the model those statistics were measured on.
    """
    session, client = blank
    project = _open(session, tmp_path / "ticked.rex", pattern_file)
    assert client.post("/api/run", {"kind": "fit"})[0] == 200
    _wait_idle(client)
    before = [s["rwp"] for s in _ladder(client)["stages"]]
    assert all(r is not None for r in before)

    assert client.patch("/api/params",
                        {"vary": {"phases.*.atoms.*.biso": True}})[0] == 200
    assert [s["rwp"] for s in _ladder(client)["stages"]] == before
    # …and a value edit on top of it, so the *run* of transparent nodes is
    # covered rather than only a single one
    assert client.patch("/api/params", {"values": {"phases.0.atoms.La.biso": 0.6}})[0] == 200
    assert [s["rwp"] for s in _ladder(client)["stages"]] == before

    structure = project.refinement.structure.model_copy(deep=True)
    structure.phases[0].name = "renamed"
    project.refinement.edit(structure=structure)
    assert [s["rwp"] for s in _ladder(client)["stages"]] == [None] * len(before)


def test_running_the_same_plan_twice_shows_the_second_run(blank, tmp_path,
                                                          pattern_file):
    """The ladder reads the **last** run, not the first.

    A fit commits only `stage` nodes, so two back-to-back runs of one plan
    leave 2N contiguous stage nodes on the lineage with nothing between them
    to mark the seam. Collecting the whole block and aligning from its far end
    printed run 1's numbers under run 2's ladder — found by `/code-review`,
    and invisible to every other test here because each runs the plan once.
    """
    session, client = blank
    project = _open(session, tmp_path / "twice.rex", pattern_file)
    rwps = []
    for _ in range(2):
        # in stages, as a caller may ask: the default re-fits a converged
        # model in one stage, whose ladder WP-2227's test below reads
        assert client.post("/api/run", {"kind": "fit", "staged": True})[0] == 200
        _wait_idle(client)
        rwps.append([s["rwp"] for s in _ladder(client)["stages"]])
    first, second = rwps
    assert all(r is not None for r in second)
    assert second != first, "a second run of a converged plan must still be its own"

    nodes = [n.metrics.statistics.rwp for n in
             project.refinement.history.lineage(project.refinement._head_id)
             if n.action.kind == "stage"]
    # no closing stage by default since WP-2222, so a run is the ladder's rungs
    n_run = len(project.doc.plan.to_plan().run_stages())
    assert n_run == len(second)
    assert len(nodes) == 2 * n_run
    assert second == nodes[n_run:n_run + len(second)]     # run 2…
    assert first == nodes[:len(first)]       # …and run 1 is what run 1 showed

    # a *partial* run on top of a complete one aligns with neither, so the
    # column goes absent rather than quoting the run below it
    plan = client.get("/api/plan")[1]["plan"]
    assert client.post("/api/run", {"kind": "stage",
                                    "stage": plan["stages"][-1]})[0] == 200
    _wait_idle(client)
    assert [s["rwp"] for s in _ladder(client)["stages"]] == [None] * len(second)


def test_the_node_rwp_is_the_trajectory_rung_rwp(tmp_path, pattern_file):
    """The equivalence the ladder's Rwp arm rests on (WP-1208).

    ``fit(stage_reports=True)`` builds a :class:`~rietx.report.StageReport` per
    stage boundary and a stage node caches its own statistics; both are read
    off the model that stage compiled and the θ it landed on, so they are the
    same number.  The route takes the node, because the node is already on
    disk: measured on this fixture, the trajectory costs 7.7× the fit to build
    (0.076 s → 0.582 s) for a figure that is written either way.

    In-process rather than over HTTP — what is under test is the library's two
    accounts of one stage, not a route.
    """
    structure, instrument = perturbed_models()
    ref = rx.Refinement(structure, instrument, history=True)
    ref.fit(synthesize(), plan="mccusker_default", stage_reports=True)

    nodes = [n for n in ref.history.lineage(ref._head_id)
             if n.action.kind == "stage"]
    rungs = ref.stage_reports_
    assert len(nodes) == len(rungs) > 1
    assert [n.action.name for n in nodes] == [r.stage for r in rungs]
    assert [n.metrics.statistics.rwp for n in nodes] == [r.rwp for r in rungs]


def test_a_plan_edited_since_the_run_shows_no_stage_rwp(blank, tmp_path,
                                                        pattern_file):
    """Position *and* identity: a rung whose stage is not what the node ran
    gets ``None`` rather than the neighbouring stage's number.

    Its own project and its own fit rather than the module fixture's: this
    test edits the plan, and a shared fitted state is not somewhere to do it.
    """
    session, client = blank
    _open(session, tmp_path / "edited.rex", pattern_file)
    assert client.post("/api/run", {"kind": "fit"})[0] == 200
    _wait_idle(client)
    before = [s["rwp"] for s in _ladder(client)["stages"]]
    assert all(r is not None for r in before), before

    plan = client.get("/api/plan")[1]["plan"]
    plan["stages"][1]["turn_on"] = ["instrument.profile.w"]   # was the zero shift
    assert client.put("/api/plan", {"plan": plan})[0] == 200
    after = [s["rwp"] for s in _ladder(client)["stages"]]
    assert after[0] == before[0]           # stage 1 still is what ran
    assert after[1:] == [None] * (len(before) - 1)

    assert client.put("/api/plan", {"preset": "mccusker_default"})[0] == 200
    assert [s["rwp"] for s in _ladder(client)["stages"]] == before


# ----------------------------------------------------------------------
# parameters
# ----------------------------------------------------------------------
def test_params_exposes_why_each_held_row_is_held(fitted):
    _, client, project = fitted
    status, payload = client.get("/api/params")
    assert status == 200
    rows = {r["path"]: r for r in payload["parameters"]}
    assert len(rows) == len(project.refinement.parameters())
    assert payload["live"] is False and payload["n_free"] > 0

    # the three reasons a row can be held, each spelled out in the payload
    tied = [r for r in rows.values() if r["tie"] is not None]
    locked = [r for r in rows.values() if r["locked"]]
    assert tied and locked
    for row in (*tied, *locked):
        assert row["refinable"] is False and row["held_because"]
    # …and esds from the fit are merged into the same listing
    assert any(r["esd"] for r in rows.values())


def test_every_response_is_json_a_browser_can_parse(fitted):
    """WP-1011: ``JSON.parse`` rejects Python's bare ``Infinity``/``NaN``.

    ``json.dumps`` emits them by default, and a parameter row carries an infinite
    bound almost always — so the whole of ``/api/params`` was unparseable in a
    browser while every Python test read it back happily, because ``json.loads``
    accepts the extension its own dumper writes.  The bytes are therefore checked
    with ``parse_constant`` wired to raise, which is what "strict JSON" means, and
    the round trip is checked too: the spelling has to be the schemas'
    (``ser_json_inf_nan="strings"``), not ``null``, or ±inf stop being
    distinguishable.
    """
    _, client, _ = fitted

    def strict(raw: bytes) -> object:
        def reject(token):
            raise AssertionError(f"bare {token!r} is not JSON; JSON.parse would refuse it")

        return json.loads(raw.decode("utf-8"), parse_constant=reject)

    for path in ("/api/params", "/api/result",
                 "/api/plan", "/api/plan/resolve", "/api/report", "/api/history",
                 "/api/capabilities"):
        conn = HTTPConnection("127.0.0.1", client.port, timeout=60)
        try:
            conn.request("GET", path, headers=client.head)
            payload = strict(conn.getresponse().read())
        finally:
            conn.close()
        assert payload, path

    rows = client.get("/api/params")[1]["parameters"]
    unbounded = [r for r in rows if r["hi"] == "Infinity"]
    assert unbounded, "no row had an infinite bound; this test would prove nothing"
    assert float(unbounded[0]["hi"]) == float("inf")
    assert any(r["lo"] == "-Infinity" for r in rows)   # the sign survives


def test_editing_a_tied_path_is_refused_by_naming_its_sources(fitted):
    """WP-1004's rule, now over HTTP: ``b`` follows ``a`` on a cubic cell."""
    _, client, _ = fitted
    status, payload = client.patch("/api/params",
                                   {"values": {"phases.0.cell.b": 4.2}})
    assert status == 400
    assert "phases.0.cell.a" in payload["error"]["message"]
    assert payload["error"]["where"] == ["phases.0.cell.b"]


def test_values_and_vary_commit_their_own_history_nodes(blank, tmp_path,
                                                        pattern_file):
    session, client = blank
    project = _open(session, tmp_path / "edits.rex", pattern_file)
    before = len(project.history)

    status, payload = client.patch("/api/params", {
        "values": {"phases.0.cell.a": 4.163},
        "vary": {"phases.*.cell.*": True, "phases.0.cell.a": False}})
    assert status == 200, payload
    assert payload["changed"]["values"] == ["phases.0.cell.a"]
    assert payload["changed"]["vary"]["phases.0.cell.a"] == ["phases.0.cell.a"]

    rows = {r["path"]: r for r in payload["parameters"]}
    assert rows["phases.0.cell.a"]["value"] == pytest.approx(4.163)
    # a cubic tie followed the edit (WP-1004's refresh_ties)
    assert rows["phases.0.cell.c"]["value"] == pytest.approx(4.163)
    assert rows["phases.0.cell.a"]["vary"] is False

    kinds = [n.action.kind for n in project.history.nodes.values()]
    assert kinds[before:] == ["set_value", "set_vary", "set_vary"]
    # every one of them is on disk already — saving is about settings
    reopened = rx.Project.open(project.path)
    assert len(reopened.history) == len(project.history)
    assert reopened.refinement.structure.phases[0].cell.a.value == pytest.approx(4.163)


def test_a_bulk_glob_is_one_round_trip_and_one_history_node(blank, tmp_path,
                                                            pattern_file):
    """WP-1011: the table sends the *glob*, not the paths it previewed.

    That is what keeps a "free every cell parameter" click to one node instead of
    one per parameter — and it is why the client-side matcher can only ever be a
    preview: this call is where the matching that counts happens.
    """
    session, client = blank
    project = _open(session, tmp_path / "bulk.rex", pattern_file)
    before = len(project.history)

    status, payload = client.patch("/api/params", {"vary": {"instrument.profile.*": True}})
    assert status == 200, payload
    freed = payload["changed"]["vary"]["instrument.profile.*"]
    assert len(freed) > 1 and all(p.startswith("instrument.profile.") for p in freed)
    assert len(project.history) == before + 1          # one glob, one node

    # a locked or tied entry never matches, however broad the glob — which is
    # exactly what the table's `freeable` count promises the user.  On this cubic
    # cell that leaves `a` alone out of six paths
    status, payload = client.patch("/api/params", {"vary": {"phases.*.cell.*": True}})
    assert status == 200
    assert payload["changed"]["vary"]["phases.*.cell.*"] == ["phases.0.cell.a"]
    rows = {r["path"]: r for r in payload["parameters"]}
    assert rows["phases.0.cell.b"]["vary"] is False      # tied to a
    assert rows["phases.0.cell.alpha"]["vary"] is False  # locked by symmetry
    assert len(project.history) == before + 2

    # …and the same glob back off is another single node
    status, payload = client.patch("/api/params", {"vary": {"instrument.profile.*": False}})
    assert status == 200 and payload["changed"]["vary"]["instrument.profile.*"] == freed
    assert len(project.history) == before + 3

    # a glob nobody matches is not an error: it changed nothing, and says so,
    # in the verb's own sentence beside the answer, since a GUI user never
    # sees the server's stderr (WP-2303)
    status, payload = client.patch("/api/params", {"vary": {"nothing.at.*": True}})
    assert status == 200 and payload["changed"]["vary"]["nothing.at.*"] == []
    [said] = payload["warnings"]
    assert "set_vary freed nothing for 'nothing.at.*'" in said
    assert "matches no parameter" in said
    assert len(project.history) == before + 4   # …but it is still a recorded move

    # a literal path nobody has is the caller's typo, refused in set_vary's own
    # words before anything is recorded (WP-1951)
    status, payload = client.patch("/api/params", {"vary": {"nothing.at.all": True}})
    assert status == 400 and "unknown parameter path: 'nothing.at.all'" in str(payload)
    assert len(project.history) == before + 4
    # …and refused before a value or an earlier key in the same patch commits
    status, payload = client.patch("/api/params", {
        "values": {"instrument.profile.w": 0.01},
        "vary": {"instrument.profile.u": True, "nothing.at.all": True}})
    assert status == 400 and len(project.history) == before + 4


def test_a_whole_model_patch_records_an_edit_node(blank, tmp_path, pattern_file):
    session, client = blank
    project = _open(session, tmp_path / "edit_model.rex", pattern_file)
    instrument = client.get("/api/instrument")[1]["instrument"]
    instrument["zero_shift"]["value"] = 0.02
    status, payload = client.patch("/api/instrument", {"instrument": instrument,
                                                       "label": "zero guess"})
    assert status == 200, payload
    assert payload["instrument"]["zero_shift"]["value"] == 0.02
    node = project.history[payload["node_id"]]
    assert node.action.kind == "edit_model" and node.label == "zero guess"

    # a model the crystallography refuses is still a 400 that names the field
    # (`{"phases": []}` was this assertion's model until WP-1207 made a
    # phase-free structure legal — see the next test)
    bad = client.get("/api/structure")[1]["structure"]
    bad["phases"][0]["atoms"] = []
    status, payload = client.patch("/api/structure", {"structure": bad})
    assert status == 400 and payload["error"]["where"]


def test_emptying_the_structure_leaves_a_pattern_only_project(blank, tmp_path,
                                                              pattern_file):
    """A phase can be taken back out, and what is left is a legal project.

    WP-1207: `Structure` allows zero phases, so every verb crossing
    ``_as_structure`` accepts one — the review round's rule from WP-1206, and
    here the answer is that it should. "This phase was wrong, start again from
    the pattern" is a real move, the project it lands in is the one the wizard's
    third route creates, and the refusal that matters is on the *run*.
    """
    session, client = blank
    project = _open(session, tmp_path / "unphase.rex", pattern_file)

    status, payload = client.patch("/api/structure", {"structure": {"phases": []}})
    assert status == 200, payload
    assert payload["structure"]["phases"] == []
    assert project.history[payload["node_id"]].action.kind == "edit_model"
    assert client.get("/api/structure")[1]["structure"]["phases"] == []

    # …and the run is what refuses, by name
    status, payload = client.post("/api/run", {"kind": "fit"})
    assert status == 400, payload
    assert payload["error"]["code"] == "NO_PHASES"


# ----------------------------------------------------------------------
# running
# ----------------------------------------------------------------------
def test_a_real_run_streams_its_events_to_disk_and_to_followers(fitted):
    """The GUI and ``rietx watch`` are two views of one stream.

    Since WP-1403 the disk half is the *recorder's*, not a second file handle on
    ``GuiSession``'s own stream. The session passes a callback-only
    ``EventStream`` and ``Project.fit`` defaults ``telemetry`` to ``live/``, so
    the log is written **once** — chaining a recorder onto a stream that also
    held a path is exactly the double write this WP exists to avoid.
    """
    from rietx import runs

    session, client, project = fitted
    assert not (project.live_dir / "events.jsonl").is_file(), (
        "the GUI's own stream must hold no path of its own any more")
    (run,) = runs.discover(project.live_dir)
    log = run.path / runs.EVENTS_FILE
    assert log.is_file()
    logs = sorted(project.live_dir.rglob("events.jsonl"))
    assert logs == [log], f"the eval stream was written more than once: {logs}"
    kinds = [record.kind for record in read_events(log)]
    assert kinds[0] == "fit_start" and kinds[-1] == "fit_end"
    assert "stage_start" in kinds and "eval" in kinds

    # the ring buffer replayed the same run, seq-numbered and monotone
    status, payload = client.get("/api/events?poll=1&since=0")
    assert status == 200
    seqs = [e["seq"] for e in payload["events"]]
    assert seqs == sorted(seqs) and payload["next"] == seqs[-1]
    assert payload["oldest"] == seqs[0]
    assert [e["kind"] for e in payload["events"]][-1] == "fit_end"

    # …and ?since= is a real replay cursor, not a hint
    half = seqs[len(seqs) // 2]
    later = client.get(f"/api/events?poll=1&since={half}")[1]["events"]
    assert [e["seq"] for e in later] == [s for s in seqs if s > half]


def test_a_cursor_held_across_an_open_reads_the_new_projects_events(
        blank, tmp_path, pattern_file):
    """WP-2237: a page follows once, at mount, and keeps its cursor across an open.

    Opening another project used to reset ``seq`` to 0, so the new project's
    events up to the old count fell below the page's cursor: the poll returned
    nothing for them and the SSE loop, which holds its own ``since``, did not
    wake. ``oldest`` sat below the cursor, so no gap was counted either.
    """
    session, client = blank
    stage = {"kind": "stage", "stage": {"name": "s", "turn_on": ["phases.*.scale"]}}
    _open(session, tmp_path / "a.rex", pattern_file)
    assert client.post("/api/run", stage)[0] == 200
    _wait_idle(client)
    cursor = client.get("/api/events?poll=1&since=0")[1]["next"]
    assert cursor > 0

    _open(session, tmp_path / "b.rex", pattern_file)
    empty = client.get(f"/api/events?poll=1&since={cursor}")[1]
    # the old project's events are gone, and nothing reads as a gap
    assert empty["events"] == [] and empty["next"] == cursor
    assert empty["oldest"] == cursor + 1

    assert client.post("/api/run", stage)[0] == 200
    _wait_idle(client)
    batch = client.get(f"/api/events?poll=1&since={cursor}")[1]
    seqs = [e["seq"] for e in batch["events"]]
    kinds = [e["kind"] for e in batch["events"]]
    assert seqs and seqs[0] == cursor + 1 and seqs == sorted(seqs)
    assert batch["oldest"] == cursor + 1, "a fresh project's run is no gap"
    assert kinds[0] == "stage_start" and kinds[-1] == "stage_end"
    # the SSE route's loop reads the same cursor through ``follow``
    events, nxt, _, _ = session.follow(cursor, "", timeout=0)
    assert [e["seq"] for e in events] == seqs and nxt == seqs[-1]


def _first_sse_event(client: Client, path: str, headers: dict) -> dict:
    conn = HTTPConnection("127.0.0.1", client.port, timeout=10)
    conn.request("GET", path, headers={**client.head, **headers})
    response = conn.getresponse()
    name = ""
    try:
        assert response.status == 200, response.read()[:300]
        while True:
            line = response.fp.readline().decode()
            if not line:
                raise AssertionError("the stream closed before an event frame")
            if line.startswith("event: "):
                name = line[7:].strip()
            elif line.startswith("data: ") and name == "event":
                return json.loads(line[6:])
    finally:
        conn.close()


def test_a_reconnecting_stream_resumes_at_its_last_event_id(blank, tmp_path,
                                                           pattern_file):
    """WP-2237: EventSource re-opens its first URL and names the last id it read.

    The URL's ``since`` is the cursor the page held when the stream opened, so
    a server reading the URL alone replayed the whole ring after a dropped
    connection, and the Console listed the run twice.
    """
    session, client = blank
    _open(session, tmp_path / "a.rex", pattern_file)
    assert client.post("/api/run", {"kind": "stage", "stage": {
        "name": "s", "turn_on": ["phases.*.scale"]}})[0] == 200
    _wait_idle(client)
    n = client.get("/api/events?poll=1&since=0")[1]["next"]
    assert n >= 2
    got = _first_sse_event(client, "/api/events?since=0", {"Last-Event-ID": str(n - 1)})
    assert got["seq"] == n
    # an id this process never numbered is another server's, so the URL stands
    got = _first_sse_event(client, "/api/events?since=0", {"Last-Event-ID": str(n + 50)})
    assert got["seq"] == 1
    assert _first_sse_event(client, "/api/events?since=0", {})["seq"] == 1


def test_the_watcher_finds_a_gui_project_run_and_tails_it(fitted):
    """WP-1401's reader, now reading WP-1403's writer.

    Until 1403 a GUI project's log was its own writer — appending rather than
    truncating, with no ``meta.json`` and no ``status.json`` — and the run row
    had to survive that. It is the recorder's now, so the same walk finds a run
    that says what it is: one level deeper, under ``live/<run id>/``, carrying
    every sidecar and a terminal state. The *shape* the older test pinned is
    still reachable and still resolves as legacy; ``test_runs.py`` is where it
    is asserted, because that is where a directory can be built without running
    a fit to get one.
    """
    from rietx import runs

    _, _, project = fitted
    root = project.path.parent

    (found,) = runs.discover(root)
    assert found.path.parent == project.live_dir  # live/<run id>/, one deeper
    assert found.legacy is False                  # meta.json, written by the run
    assert found.meta is not None
    assert found.meta.record == runs.RECORD_TAG
    assert found.status is not None
    assert found.status.state == "done"
    assert found.status.rwp == pytest.approx(
        project.refinement.result_.statistics.rwp)
    assert found.has_snapshot is True             # snapshot.json, per stage
    assert found.has_legacy_snapshot is False     # and never a fit.html
    assert (found.path / runs.SUMMARY_FILE).is_file()
    assert runs.liveness_of(found).state == "done"

    tail = runs.tail_events(found.path / runs.EVENTS_FILE)
    # the run header first (WP-1322), a record with no kind; then the events
    assert tail.events[0]["record"] == "run"
    kinds = [e["kind"] for e in tail.events[1:]]
    assert kinds[0] == "fit_start" and kinds[-1] == "fit_end"
    assert "eval" in kinds and tail.bad_lines == 0
    assert tail.offset == (found.path / runs.EVENTS_FILE).stat().st_size


def test_result_carries_no_curves_and_the_curves_route_serves_them(fitted):
    """The result without its arrays, which travel once as float64 (WP-1461, D4)."""
    _, client, project = fitted
    status, payload = client.get("/api/result")
    assert status == 200
    result = payload["result"]
    assert "two_theta" not in result and "y_obs" not in result
    # nor the P² correlation matrix, which no view reads (WP-1990); the whole
    # document has it
    assert "correlation" not in result["identifiability"]
    whole = client.get("/api/result/whole")[1]
    assert whole["identifiability"]["correlation"]["paths"]
    assert result["statistics"]["rwp"] < 0.2
    n_points = result["curves"]["n_points"]
    assert n_points == len(project.data.two_theta)
    assert _packed(client, "/api/result/curves").header["n_fitted"] == n_points


def test_each_diagnostic_says_how_it_prints(fitted):
    """WP-2037: ``full`` and ``warning_under`` are ``diagnostic_view``'s, with
    no deliverable, one entry a stored diagnostic, so the panel never derives
    either."""
    from rietx.schemas.results import diagnostic_view

    _, client, project = fitted
    stored = project.refinement.result_.diagnostics
    assert stored, "the shared fit stopped producing any — pick another"
    sent = client.get("/api/result")[1]["result"]["diagnostics"]
    view = {id(r.diagnostic): r for r in diagnostic_view(stored)}
    assert [(d["code"], d["full"], d["warning_under"]) for d in sent] == [
        (d.code, view[id(d)].full, list(view[id(d)].warning_under)) for d in stored]


def test_the_ticks_carry_their_miller_indices_only_where_they_pair(fitted):
    """``tick_hkl`` is pinned to ``ticks`` by index (WP-1438), so the curves
    header sends a row's indices only where there are as many as positions.

    A result reopened from before WP-1438 carries positions and no indices,
    and its rows then have no indices at all, rather than a list of blanks.
    """
    from rietx.viz.packed import _tick_rows

    _, _, project = fitted
    result = project.refinement.result_
    rows = _tick_rows(result)
    assert rows["ticks"] == {phase: list(row) for phase, row in result.ticks.items()}
    assert rows["tick_hkl"] and set(rows["tick_hkl"]) == set(rows["ticks"])
    for phase, hkl in rows["tick_hkl"].items():
        assert len(hkl) == len(rows["ticks"][phase]), phase
        assert all(len(h) == 3 for h in hkl), phase
    older = result.model_copy(update={"tick_hkl": {}})
    assert _tick_rows(older) == {"ticks": rows["ticks"], "tick_hkl": {}}
    short = result.model_copy(update={"tick_hkl": {
        phase: hkl[:-1] for phase, hkl in result.tick_hkl.items()}})
    assert _tick_rows(short)["tick_hkl"] == {}


def _residuals(result) -> dict:
    """The model and its three residuals off a result's own arrays, over every
    fitted channel: σ is ``RefinementResult.sig()``, a lookup and never a
    re-derivation (WP-1029), and Σχ² is summed over every channel."""
    y_obs, y_calc = np.asarray(result.y_obs), np.asarray(result.y_calc)
    raw = y_obs - y_calc
    delta = raw / result.sig()
    return {"y_calc": y_calc, "y_background": np.asarray(result.y_background),
            "delta": delta, "delta_raw": raw, "cumulative_chi2": np.cumsum(delta**2)}


def _packed(client: Client, path: str):
    """``GET`` a packed body, and the header and arrays in it."""
    from rietx.viz.packed import MEDIA_TYPE, unpack

    conn = HTTPConnection("127.0.0.1", client.port, timeout=60)
    try:
        conn.request("GET", path, headers=client.head)
        response = conn.getresponse()
        body = response.read()
    finally:
        conn.close()
    assert response.status == 200, body[:300]
    assert response.getheader("Content-Type") == MEDIA_TYPE
    return unpack(body)


def test_the_curves_route_sends_every_channel_once(fitted):
    """WP-1461, D4: the pattern over every channel, the fit on the ones it kept.

    What the window routes computed comes out of this one the same, bit for
    bit: the σ, the three residuals, the Σχ² accumulated over every channel,
    and the ticks with their Miller indices.
    """
    _, client, project = fitted
    result = project.refinement.result_
    got = _packed(client, "/api/result/curves")
    head, arrays = got.header, got.arrays
    tt, y = project.data.tt(), project.data.y()
    assert head["fit"] is True and head["stale"] is False
    assert head["weighted"] is True
    assert head["n_channels"] == len(tt) and head["n_fitted"] == len(result.two_theta)
    np.testing.assert_array_equal(arrays["two_theta"], tt)
    np.testing.assert_array_equal(arrays["y_obs"], y)
    # the fit lands on the pattern by index, and the pattern's intensity there
    # is the fit's y_obs: the two facts the whole payload rests on
    fitted_at = arrays["fitted"]
    assert fitted_at.dtype == np.int32
    np.testing.assert_array_equal(tt[fitted_at], result.two_theta)
    np.testing.assert_array_equal(y[fitted_at], result.y_obs)
    np.testing.assert_array_equal(arrays["kept"], np.flatnonzero(project.fitted_mask()))

    whole = _residuals(result)
    for key in ("y_calc", "y_background", "delta", "delta_raw", "cumulative_chi2"):
        np.testing.assert_array_equal(arrays[key], whole[key], err_msg=key)
    assert head["ticks"] == result.ticks and head["tick_hkl"] == result.tick_hkl


def test_stale_curves_carry_the_mask_the_next_run_fits(fitted):
    """D4: once an exclusion outruns the fit, ``kept`` says what the protocol
    fits now and ``fitted`` what the fit on screen kept, so a client shades the
    one and draws the model on the other."""
    _, client, project = fitted
    fitted_before = _packed(client, "/api/result/curves").arrays["fitted"]
    assert client.post("/api/project", {"excluded_regions": [[13.0, 16.0]]})[0] == 200
    try:
        got = _packed(client, "/api/result/curves")
        assert got.header["stale"] is True
        np.testing.assert_array_equal(got.arrays["fitted"], fitted_before)
        kept = got.arrays["kept"]
        np.testing.assert_array_equal(kept, np.flatnonzero(project.fitted_mask()))
        tt = got.arrays["two_theta"]
        assert not ((tt[kept] >= 13.0) & (tt[kept] <= 16.0)).any()
        assert ((tt[fitted_before] >= 13.0) & (tt[fitted_before] <= 16.0)).any()
    finally:
        client.post("/api/project", {"excluded_regions": []})


def test_a_pattern_past_the_ceiling_is_decimated_and_every_index_follows(
        fitted, monkeypatch):
    """D4 and D5: past ``CURVES_CEILING`` the route decimates the pattern as the
    window route does, and ``kept``, ``fitted`` and the model follow the channels
    that stay. The ceiling is lowered here, since no pattern on disk passes it."""
    from rietx.viz import packed as packed_mod

    _, client, _ = fitted
    whole = _packed(client, "/api/result/curves").arrays
    monkeypatch.setattr(packed_mod, "CURVES_CEILING", 1000)
    got = _packed(client, "/api/result/curves")
    head, arrays = got.header, got.arrays
    assert head["decimated"] is True
    # a budget rather than a ceiling, as decimation_index's always was: a
    # bucket's minimum and maximum can bring one channel past it
    assert head["n_channels"] == len(whole["two_theta"]) > 1010 >= len(arrays["two_theta"])
    # every channel sent is the pattern's own, in order, with its own intensity
    at = np.searchsorted(whole["two_theta"], arrays["two_theta"])
    np.testing.assert_array_equal(whole["two_theta"][at], arrays["two_theta"])
    np.testing.assert_array_equal(whole["y_obs"][at], arrays["y_obs"])
    # min and max per bucket of the observed, calculated and both residuals,
    # so the tallest peak survives, and so does the worst misfit in either
    assert arrays["y_obs"].max() == whole["y_obs"].max()
    for key in ("delta", "delta_raw"):
        assert np.abs(arrays[key]).max() == np.abs(whole[key]).max(), key
    # the indices name the same channels they named before, and the model and
    # its Σχ² come with them unchanged
    assert set(at[arrays["kept"]]) <= set(whole["kept"])
    full = {int(i): q for q, i in enumerate(whole["fitted"])}
    rows = [full[int(i)] for i in at[arrays["fitted"]]]
    for key in ("y_calc", "delta", "cumulative_chi2"):
        np.testing.assert_array_equal(arrays[key], whole[key][rows], err_msg=key)


def test_before_any_fit_the_curves_are_the_raw_pattern(blank, tmp_path, pattern_file):
    """The raw view is the same payload without the model (D4), so a project
    that has never been fitted still draws, which is indexing's situation."""
    session, client = blank
    project = _open(session, tmp_path / "raw.rex", pattern_file)
    assert client.post("/api/project", {"two_theta_limits": [8.0, 19.0]})[0] == 200
    got = _packed(client, "/api/result/curves")
    assert got.header["fit"] is False
    assert set(got.arrays) == {"two_theta", "y_obs", "kept"}
    np.testing.assert_array_equal(got.arrays["y_obs"], project.data.y())
    np.testing.assert_array_equal(got.arrays["kept"],
                                  np.flatnonzero(project.fitted_mask()))
    assert len(got.arrays["kept"]) < len(got.arrays["two_theta"])


def test_a_series_member_has_curves_of_its_own(series):
    """``series_curves`` is ``result_curves`` for one member, built by the same
    function from that member's pattern under the limits its run used, so the
    two panels cannot draw two σ policies."""
    from rietx.project import fitted_mask

    session, client, _ = series
    got = _packed(client, "/api/series/curves?index=1")
    head, arrays = got.header, got.arrays
    assert (head["index"], head["label"], head["x"]) == (1, "T400", 400.0)
    assert head["fit"] is True and head["stale"] is False and head["weighted"] is True
    entry = session._series_run
    result = entry["runner"].results_[1]
    np.testing.assert_array_equal(arrays["two_theta"][arrays["fitted"]],
                                  result.two_theta)
    np.testing.assert_array_equal(
        arrays["kept"], np.flatnonzero(fitted_mask(entry["data"][1], entry["limits"])))
    for key in ("delta", "cumulative_chi2"):
        np.testing.assert_array_equal(arrays[key], _residuals(result)[key], err_msg=key)

    # a *later* exclusion moves the document and must not move this member's
    # mask: the curves are the run's, and a series member cannot be refitted
    # without replacing the whole answer
    assert client.post("/api/project", {"excluded_regions": [[8.0, 12.0]]})[0] == 200
    try:
        again = _packed(client, "/api/series/curves?index=1")
        np.testing.assert_array_equal(again.arrays["kept"], arrays["kept"])
        assert again.header["stale"] is False
    finally:
        client.post("/api/project", {"excluded_regions": []})

    # the index is required rather than defaulted: "whichever pattern" would
    # draw one member's curves under another's label
    assert client.get("/api/series/curves")[0] == 400
    status, payload = client.get("/api/series/curves?index=9")
    assert status == 404 and payload["error"]["where"] == ["index"]


def test_the_map_puts_every_member_on_one_grid(series, monkeypatch):
    """WP-2243 task 7: the Map's route serves each staged member's counts as a
    row, and each fitted member's Δ/σ beside them, read off the same
    ``curve_arrays`` the per-pattern plot uses. The ramp's members share their
    channels, so the grid is theirs and each cell holds one channel: the rows
    are the files' own numbers, bit for bit."""
    session, client, _ = series
    entry = session._series_run
    got = _packed(client, "/api/series/map")
    head, arrays = got.header, got.arrays
    n, m = head["n_rows"], head["n_cols"]
    data = entry["data"]
    assert (n, m) == (3, len(data[0].tt()))
    assert head["labels"] == ["T300", "T400", "T500"] and head["x"] == [300.0, 400.0, 500.0]
    assert head["axis"] == "T" and head["fitted"] == [True] * 3 and head["running"] is False
    np.testing.assert_array_equal(arrays["two_theta"], data[0].tt())
    obs, diff = arrays["obs"].reshape(n, m), arrays["diff"].reshape(n, m)
    for k, row in enumerate(entry["result"].entries):
        res = entry["runner"].results_[k]
        np.testing.assert_array_equal(obs[row.index], data[row.index].y())
        at = np.searchsorted(data[row.index].tt(), res.two_theta)
        np.testing.assert_array_equal(diff[row.index][at], _residuals(res)["delta"])
        # a channel the fit did not keep has no difference, never a zero
        assert np.isnan(np.delete(diff[row.index], at)).all()
        assert head["rwp"][row.index] == row.statistics.rwp

    # before a run the counts alone: the series' pre-visualisation
    monkeypatch.setattr(session, "_series_run", None)
    before = _packed(client, "/api/series/map")
    assert before.header["fitted"] == [False] * 3 and "diff" not in before.arrays
    np.testing.assert_array_equal(before.arrays["obs"], arrays["obs"])
    monkeypatch.setattr(session, "_series_run", entry)

    # an edit after the run (here the order) drops every row's difference, so
    # one pattern's misfit is never drawn over another's counts
    from rietx.gui.series import SeriesSetup

    setup = session._series
    monkeypatch.setattr(session, "_series", SeriesSetup(
        members=setup.members[::-1], carry=setup.carry, refit=setup.refit,
        direction=setup.direction, x_label=setup.x_label))
    edited = _packed(client, "/api/series/map")
    assert edited.header["fitted"] == [False] * 3
    assert edited.header["labels"] == ["T500", "T400", "T300"]


def test_the_map_grid_merges_members_that_disagree():
    """Two steps and two ranges go onto one uniform grid over both, at the finer
    step; a cell holds the mean of the channels in it; past the cell budget,
    neighbouring columns merge and the means still add up."""
    from rietx.gui.series import binned, map_grid

    fine, coarse = np.arange(10.0, 20.0001, 0.01), np.arange(15.0, 30.0001, 0.02)
    grid, edges = map_grid([fine, coarse], 2)
    assert grid[0] == 10.0 and abs(grid[-1] - 30.0) < 1e-9
    np.testing.assert_allclose(np.diff(grid), 0.01, atol=1e-9)
    assert len(edges) == len(grid) + 1
    y = np.arange(len(coarse), dtype=float)
    cells = binned(coarse, y, edges)
    # every channel lands in exactly one cell, and no cell outside its span has one
    assert np.nansum(cells) == y.sum() and np.isnan(cells[grid < 14.99]).all()

    same, same_edges = map_grid([fine, fine.copy()], 2)
    np.testing.assert_array_equal(same, fine)
    np.testing.assert_array_equal(binned(fine, fine, same_edges), fine)

    merged, merged_edges = map_grid([fine, fine], 2, cells=500)
    assert 2 * len(merged) <= 500 + 2
    ones = binned(fine, np.ones_like(fine), merged_edges)
    np.testing.assert_array_equal(ones, 1.0)
    assert merged_edges[0] == same_edges[0] and merged_edges[-1] == same_edges[-1]


def test_the_map_needs_a_staged_series(blank, tmp_path, pattern_file):
    session, client = blank
    _open(session, tmp_path / "lone.rex", pattern_file)
    status, payload = client.get("/api/series/map")
    assert status == 409 and payload["error"]["code"] == "NO_SERIES"


def test_a_failed_pattern_does_not_shift_the_members_after_it(series, monkeypatch):
    """``results_``/``trees_`` skip a failed pattern and the staged members do
    not, so the routes find a member through its entry's ``SeriesEntry.index``
    (#1396). Simulated by dropping member 1's entry, result and tree, which is
    what a failure leaves: position 1 is then member 2."""
    session, client, _ = series
    entry = session._series_run
    runner, result = entry["runner"], entry["result"]
    keep = [0, 2]
    monkeypatch.setattr(session, "_series_run", {
        **entry,
        "runner": SimpleNamespace(results_=[runner.results_[i] for i in keep],
                                  trees_=[runner.trees_[i] for i in keep]),
        "result": result.model_copy(update={
            "entries": [result.entries[i] for i in keep]}),
    })
    got = _packed(client, "/api/series/curves?index=1")
    member = entry["members"][2]
    assert (got.header["index"], got.header["label"]) == (2, member["label"])
    np.testing.assert_array_equal(got.arrays["two_theta"], entry["data"][2].tt())
    status, tree = client.get("/api/series/history?index=1")
    assert status == 200 and (tree["index"], tree["label"]) == (2, member["label"])

    # ``pattern`` addresses the place in the series, never the entry, so the
    # failed member is drawn alone and the one after it keeps its fit
    alone = _packed(client, "/api/series/curves?pattern=1")
    assert alone.header["fitted"] is False and alone.header["label"] == entry["members"][1]["label"]
    assert "y_calc" not in alone.arrays
    after = _packed(client, "/api/series/curves?pattern=2")
    assert after.header["fitted"] is True
    np.testing.assert_array_equal(after.arrays["two_theta"][after.arrays["fitted"]],
                                  runner.results_[2].two_theta)


def test_a_series_member_is_drawn_by_its_place_before_during_and_after_a_run(series):
    """WP-2243: ``?pattern=`` serves any member of a list by its place. The
    staged list draws from the file with no fit; the run's list draws each
    reported-chain fit from the moment ``on_result`` hands it over, which a
    live entry stands in for here."""
    session, client, _ = series
    entry = session._series_run
    staged = _packed(client, "/api/series/curves?pattern=1&of=staged")
    assert staged.header["fitted"] is False and staged.header["label"] == "T400"
    np.testing.assert_array_equal(staged.arrays["two_theta"], entry["data"][1].tt())
    assert "y_calc" not in staged.arrays
    done = _packed(client, "/api/series/curves?pattern=1")
    assert done.header["fitted"] is True
    np.testing.assert_array_equal(done.arrays["y_calc"],
                                  _packed(client, "/api/series/curves?index=1").arrays["y_calc"])

    # mid-run: only the fits that have landed carry a curve, and the live run
    # outranks the last record
    session._series_live = {**{k: entry[k] for k in ("members", "data", "limits")},
                            "results": {0: entry["runner"].results_[0]}}
    try:
        assert _packed(client, "/api/series/curves?pattern=0").header["fitted"] is True
        assert _packed(client, "/api/series/curves?pattern=1").header["fitted"] is False
    finally:
        session._series_live = None

    status, payload = client.get("/api/series/curves?pattern=9")
    assert status == 404 and payload["error"]["where"] == ["pattern"]
    status, payload = client.get("/api/series/curves?pattern=9&of=staged")
    assert status == 404 and payload["error"]["where"] == ["pattern"]
    assert client.get("/api/series/curves?pattern=0&of=both")[0] == 400


def test_the_series_answer_carries_the_trace_it_is_scrubbed_along(series):
    """WP-1317: the trace rides the answer, built by ``series.trace`` from the
    run's own result and its staged members' coordinates, so the panel draws
    nothing a second authority computed."""
    import json

    from rietx.gui.series import TRACE_VOCABULARY, trace

    session, client, _ = series
    status, payload = client.get("/api/series/result")
    assert status == 200
    entry = session._series_run
    want = trace(entry["result"], [m["x"] for m in entry["members"]])
    assert payload["trace"] == json.loads(json.dumps(want))
    got = payload["trace"]
    assert [p["label"] for p in got["points"]] == [m["label"] for m in entry["members"]]
    assert [p["x"] for p in got["points"]] == [m["x"] for m in entry["members"]]
    assert [r["key"] for r in got["vocabulary"]] == [r["key"] for r in TRACE_VOCABULARY]


def test_the_result_says_when_a_fit_is_past_the_point_of_being_a_fit(
        fitted, monkeypatch):
    """WP-1029 item (c): one honest signal, in the report's own vocabulary."""
    from rietx.report.schemas import MATURITY_MAX_RWP

    session, client, project = fitted
    maturity = client.get("/api/result")[1]["result"]["maturity"]
    # the threshold is *quoted*, not copied: a client comparing against its own
    # 0.35 would be a second authority on a number the report owns
    assert maturity["max_rwp"] == MATURITY_MAX_RWP
    # this fixture converges, so it is not immature and says nothing
    assert maturity["immature"] is False
    assert maturity["message"] == ""

    # …and a hopeless one says so, without touching `status`, which still reads
    # `converged` — that vocabulary is WP-1028's, and two owners would disagree
    result = project.refinement.result_
    monkeypatch.setattr(result.statistics, "rwp", 0.963)   # the module's fit
    hopeless = client.get("/api/result")[1]["result"]
    assert hopeless["maturity"]["immature"] is True
    assert "96.3%" in hopeless["maturity"]["message"]
    assert "same specimen" in hopeless["maturity"]["message"]
    assert hopeless["status"] == "converged"


def test_the_curves_carry_three_residuals_and_one_is_not_derivable(fitted):
    """WP-1029: Δ, Δ/σ and cumulative χ², the third summed by the server.

    A client can divide Δ by σ only with the server's σ, and it can sum Σχ²
    only over the channels it holds; past ``CURVES_CEILING`` those are a
    sample, and a zoom re-bases the one sum rather than starting another
    (``rxplot.chi2Base``). So all three come from here.
    """
    _, client, project = fitted
    result = project.refinement.result_

    got = _packed(client, "/api/result/curves")
    arrays, n = got.arrays, got.header["n_fitted"]
    assert len(arrays["delta"]) == len(arrays["delta_raw"]) == len(arrays["cumulative_chi2"]) == n
    # this project's pattern brings σ, so Δ/σ is a different curve from Δ, and
    # the flag is what lets a client label its axis without guessing
    assert got.header["weighted"] is True
    assert not np.array_equal(arrays["delta"], arrays["delta_raw"])

    # the last value is the fit's *true* χ², over every channel it kept
    delta = (np.asarray(result.y_obs) - np.asarray(result.y_calc)) / result.sig()
    assert arrays["cumulative_chi2"][-1] == pytest.approx(float((delta**2).sum()))
    # monotone, so a decimation's bucket cannot miss a peak of it
    assert (np.diff(arrays["cumulative_chi2"]) >= 0).all()


def test_the_weighted_residual_has_exactly_one_authority(fitted):
    """WP-1029 (s): the PNG and the GUI cannot draw different Δ/σ.

    ``viz/plots.py`` and ``gui/session.py`` each open-coded σ and landed on main
    hours apart.  They agreed only by luck — the divergence (a Poisson fallback
    against a raw Δ) sat in a branch that fires solely on a pre-v0.2 result — and
    nothing held them together, which is the second-authority-on-one-picture the
    conventions forbid.  Both now divide by :meth:`RefinementResult.sig`.

    This compares what matplotlib actually **drew** against what the route
    actually **sent**, rather than two re-derivations of one formula: a test that
    recomputes the residual itself would pass while both drawers were wrong.
    """
    import matplotlib.pyplot as plt

    _, client, project = fitted
    result = project.refinement.result_

    fig = result.plot(weighted=True)
    try:
        # weighted mode puts Δ/σ alone on the lower axes; the ±3σ band is a patch
        drawn = np.asarray(fig.axes[1].lines[0].get_ydata())
    finally:
        plt.close(fig)

    sent = _packed(client, "/api/result/curves").arrays["delta"]
    # elementwise ops on the same arrays: equal to the bit, not to a tolerance
    np.testing.assert_array_equal(sent, drawn)

    # and the third drawer, the file write_html writes, divides by the same σ
    from rietx.viz.html import page
    from tests.test_events_viz_history import page_parts
    _, written = page_parts(page(result, weighted=True))
    np.testing.assert_array_equal(written.arrays["delta"], drawn)


def test_a_poisson_project_still_gets_a_weighted_residual(
        blank, tmp_path, poisson_pattern_file):
    """WP-1029 (s): no esd column means an **assumed** σ, not no σ.

    This is the branch the fix changed.  ``weighted`` used to be
    ``bool(result.sigma)``, which is True for every result this GUI can make, so
    the flag was a constant and the client's own no-esd path was unreachable —
    a Poisson fit got the axis of a measured one.
    """
    session, client = blank
    project = _open(session, tmp_path / "poisson.rex", poisson_pattern_file)
    assert project.data_ref.has_sigma is False
    client.post("/api/run", {"kind": "stage",
                             "stage": {"name": "s", "turn_on": ["phases.*.scale"]}})
    _wait_idle(client)

    got = _packed(client, "/api/result/curves")
    assert got.header["weighted"] is False   # the σ was assumed, and says so
    # …and is still divided through, because Δ/σ is what the fit minimised —
    # the flag changes the axis title, never which curve is drawn
    assert not np.array_equal(got.arrays["delta"], got.arrays["delta_raw"])

    # the assumption is Poisson exactly, not the file's absent 1.3× esds
    result = project.refinement.result_
    np.testing.assert_array_equal(
        result.sig(), np.sqrt(np.maximum(np.asarray(result.y_obs), 1.0)))


def test_report_and_history_read_the_fitted_session(fitted):
    session, client, project = fitted
    status, payload = client.get("/api/report")
    assert status == 200
    report = payload["report"]
    assert report["summary"] and report["thresholds_version"]
    assert report["rwp"] == pytest.approx(
        project.refinement.result_.statistics.rwp)
    # WP-1012: what applies travels beside what is suggested, one arm per action
    assert len(payload["apply"]) == len(report["suggested_actions"])

    status, payload = client.get("/api/history")
    assert status == 200
    assert payload["head"] == project.refinement._head_id
    assert payload["n_nodes"] == len(project.history)
    stage_nodes = [n for n in payload["nodes"] if n["kind"] == "stage"]
    assert stage_nodes and all(n["rwp"] is not None for n in stage_nodes)
    # a node's equivalent API call travels with it, so the log doubles as a script
    assert stage_nodes[0]["api_call"].startswith("ref.run_stage(")
    # …and no node ships its ~10 kB of structure/instrument state
    assert "state" not in payload["nodes"][0]

    ids = [n["id"] for n in payload["nodes"]][:2]
    rows = client.get(f"/api/history/compare?ids={','.join(ids)}")[1]["rows"]
    assert [r["id"] for r in rows] == ids
    diff = client.get(f"/api/history/diff?a={ids[0]}&b={ids[1]}")[1]["diff"]
    assert diff and all(len(pair) == 2 for pair in diff.values())
    assert client.get("/api/history/diff?a=n0000")[0] == 400
    assert client.get("/api/history/diff?a=n0000&b=nope")[0] == 404

    # WP-2211: a node's own curve, for Compare, writing nothing. At the head
    # it is the fit's curve on the fit's channels
    n_before = len(project.history)
    got = _packed(client, f"/api/history/curves?node={payload['head']}")
    res = project.refinement.result_
    assert got.header["node"] == payload["head"]
    np.testing.assert_array_equal(got.arrays["two_theta"], res.two_theta)
    np.testing.assert_allclose(got.arrays["y_calc"], res.y_calc, rtol=1e-6)
    np.testing.assert_allclose(got.arrays["y_background"], res.y_background, rtol=1e-6)
    np.testing.assert_allclose(
        got.arrays["delta"],
        (np.asarray(res.y_obs) - got.arrays["y_calc"]) / res.sig(), rtol=1e-6)
    assert len(project.history) == n_before
    assert client.get("/api/history/curves")[0] == 400
    assert client.get("/api/history/curves?node=nope")[0] == 404


def test_two_text_writers_race_and_the_second_is_refused_whole(
        blank, tmp_path, pattern_file):
    """The text pane's conflict story, over the wire and with two *writers*.

    WP-1013's sync engine treats a 409 ``STALE_REVISION`` and a re-render arriving
    mid-edit as the same event, because they are: the buffer descends from a
    rendering the project has moved past. What the session tests could not show is
    the case that actually produces it — two clients holding the same revision,
    which is one browser tab and one `rietx` REPL, or two tabs. The second writer
    must be refused **whole**: not a merge, not a partial apply, and not a refusal
    that leaves half the delta in.

    The 409 is also the only reason the pane's re-read button exists, so the
    recovery is asserted here too: re-read, re-apply, and the second edit lands.
    """
    session, client = blank
    project = _open(session, tmp_path / "race.rex", pattern_file)

    status, doc = client.get("/api/textdoc")
    assert status == 200
    revision = doc["revision"]

    def edit(text: str, path: str, replacement: str) -> str:
        out = [replacement if line.strip().startswith(path) else line
               for line in text.splitlines()]
        assert replacement in out, f"no line starts with {path!r}"
        return "\n".join(out) + "\n"

    def scale_row(text: str) -> str:
        # the row as rendered with only its value replaced: its annotations
        # are the stored parameter's, and a copy typed here asserted the
        # softplus word the table stopped carrying (WP-1938)
        tokens = next(line for line in text.splitlines()
                      if line.strip().startswith("scale")).split()
        annotations = tokens[3:] if tokens[1] == "@" else tokens[2:]
        return " ".join(["  scale         @ 0.00123", *annotations])

    # both writers rendered the same document and both are editing a different row
    first = edit(doc["text"], "cell.a ", "  cell.a        @ 4.15678")
    second = edit(doc["text"], "scale", scale_row(doc["text"]))

    status, applied = client.put("/api/textdoc",
                                 {"text": first, "base_revision": revision})
    assert status == 200, applied
    assert applied["applied"] and applied["revision"] != revision
    assert project.refinement.structure.phases[0].cell.a.value == 4.15678

    status, refused = client.put("/api/textdoc",
                                 {"text": second, "base_revision": revision})
    assert status == 409
    assert refused["error"]["code"] == "STALE_REVISION"
    # the *whole* second document was refused — including the row it shares with
    # the winner, which is what "all-or-nothing" has to mean when the loser's
    # text also carries the winner's old values
    assert project.refinement.structure.phases[0].cell.a.value == 4.15678
    assert project.refinement.structure.phases[0].scale.value != 0.00123
    # and a validate_only call is refused on the same grounds, before it parses:
    # a pane that keeps validating against a dead revision would report a stale
    # document as valid right up until Apply
    assert client.put("/api/textdoc", {"text": second, "base_revision": revision,
                                       "validate_only": True})[0] == 409

    # the recovery the refusal names: re-read, re-apply.  There is no merge —
    # the document is regenerated from state, so re-applying the *old* text would
    # be re-asserting the values the winner just replaced
    fresh = client.get("/api/textdoc")[1]
    assert fresh["revision"] == applied["revision"]
    again = edit(fresh["text"], "scale", scale_row(fresh["text"]))
    status, out = client.put("/api/textdoc",
                             {"text": again, "base_revision": fresh["revision"]})
    assert status == 200, out
    assert project.refinement.structure.phases[0].scale.value == 0.00123
    assert project.refinement.structure.phases[0].cell.a.value == 4.15678


def test_checkout_moves_the_working_state_and_branch_names_the_fork(
        blank, tmp_path, pattern_file):
    """Its own project, because a checkout replaces the result."""
    session, client = blank
    project = _open(session, tmp_path / "checkout.rex", pattern_file)
    for turn_on in (["phases.*.scale", "instrument.background.*"],
                    ["instrument.zero_shift"]):
        client.post("/api/run", {"kind": "stage",
                                 "stage": {"name": "s", "turn_on": turn_on}})
        _wait_idle(client)
    head_before = project.refinement._head_id
    own_rwp = project.refinement.result_.statistics.rwp
    root = project.history.root.id
    assert client.get("/api/result")[1]["result"]["unwritable"] == {}

    status, payload = client.post("/api/history/checkout", {"node_id": root})
    assert status == 200 and payload["head"] == root
    assert project.refinement._head_id == root
    # …with its own curve in place of the fit's, calculated at its values and
    # called no fit
    result = client.get("/api/result")[1]["result"]
    assert (result["node_id"], result["fitted"]) == (root, False)
    assert set(result["unwritable"]) == {"cif", "html", "qpa", "result_json"}
    assert client.get("/api/report")[0] == 200
    # nor is a script handed it as a fit's result, which would say "converged"
    with pytest.raises(GuiError, match="never fitted"):
        session.result_whole({})
    status, refused = client.get(f"/api/report?project={quote(str(project.path))}")
    assert (status, refused["error"]["code"]) == (409, "NO_RESULT")

    status, payload = client.post("/api/history/branch",
                                  {"node_id": head_before, "name": "best-so-far"})
    assert status == 200
    assert payload["head"] == head_before and payload["name"] == "best-so-far"
    assert project.history.refs["best-so-far"] == head_before
    # a fitted step comes back as its fit: the Rwp and the esds it recorded, and
    # the curve its own model gives
    result = client.get("/api/result")[1]["result"]
    recorded = project.history[head_before].metrics.statistics.rwp
    assert (result["fitted"], result["statistics"]["rwp"]) == (True, recorded)
    assert result["unwritable"] == {}
    assert any(r["esd"] for r in payload["parameters"])
    # an esd built from several parameters is computed for whoever states it
    # (WP-1990): the fraction's was lost at every move
    assert result["esds_due"]
    whole = client.get("/api/result/whole")[1]
    # its Rwp is its own curve's, as a fit's is, and not the one the stage
    # recorded on the windows it started from
    assert whole["node_id"] == head_before
    assert whole["statistics"]["rwp"] == own_rwp
    assert whole["qpa"]["phases"][0]["weight_fraction_stderr"] is not None
    # and so is the report's share of a structural parameter that the
    # background could take, which no step stores
    evidence = client.get("/api/report")[1]["report"]["background"]
    assert evidence["worst_absorption"] == max(
        whole["identifiability"]["background_absorption"].values())
    result = client.get("/api/result")[1]["result"]
    assert (result["esds_due"], result["unwritable"]) == (False, {})
    drawn = _packed(client, "/api/result/curves").arrays["y_calc"]
    own = _packed(client, f"/api/history/curves?node={head_before}").arrays["y_calc"]
    np.testing.assert_array_equal(drawn, own)
    tagged = [n for n in client.get("/api/history")[1]["nodes"]
              if "best-so-far" in n["tags"]]
    assert [n["id"] for n in tagged] == [head_before]

    status, payload = client.post("/api/history/annotate",
                                  {"node_id": head_before, "label": "keeper",
                                   "notes": {"why": "lowest Rwp"}})
    assert status == 200
    assert project.history[head_before].notes == {
        "why": "lowest Rwp", "made_by": "person", "call": head_before, "noted_by": "person"}
    assert client.post("/api/history/checkout", {"node_id": "n9999"})[0] == 404


#: Whether each export states a fit's numbers, so that a step drawn from the
#: history can fail to vouch for it (WP-2406, WP-1990).
EXPORTS_OF_A_STEP = {
    "cif": True, "qpa": True, "result_json": True, "html": True,
    "reflections": False, "instrument_profile": False, "script": False,
    "topas": False, "fullprof": False, "gsas2": False, "gsas": False,
    "series_table": False,
}


@pytest.fixture(scope="module")
def exports_at(tmp_path_factory, pattern_file):
    """Each export's answer at a fit, at that fit drawn again from its step with
    its covariance and without it, with a region excluded since and put back,
    and at a step that only edited a value: ``(status, error or text)`` by kind."""
    session = GuiSession(state_dir=tmp_path_factory.mktemp("exports-state"))
    project = _open(session, tmp_path_factory.mktemp("exports") / "exports.rex", pattern_file)
    # the series export's own gate, which the drawn curve plays no part in
    session._need_series_answer = lambda: SimpleNamespace(
        write_csv=lambda path, paths: Path(path).write_text("a series\n", encoding="utf-8"),
        paths=lambda: [], agreement_phases=lambda: [], _qpa_phases=lambda: [])

    def write() -> dict:
        out = {}
        for kind in EXPORT_DEFAULTS:
            try:
                done = session.export(kind, {"script": "pass\n"})
                out[kind] = (200, Path(done["path"]).read_text(encoding="utf-8"))
            except GuiError as exc:
                out[kind] = (exc.status, exc.message)
        return out

    session.run({"kind": "stage", "stage": {
        "name": "s", "turn_on": ["phases.*.scale", "phases.*.cell.*", "instrument.background.*"]}})
    while session.run_state()["state"] != "idle":
        time.sleep(0.02)
    fit = project.refinement._head_id
    at = {"fit": write()}
    cell = project.refinement.structure.phases[0].cell.a.value
    session.params_patch({"values": {"phases.0.cell.a": cell * 1.0003}})
    edit = project.refinement._head_id
    session.history_checkout({"node_id": edit})
    at["edited"] = write()
    session.history_checkout({"node_id": fit})
    at["again"] = write()
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("rietx.optimize.step_covariance.covariance_at", lambda *a: None)
        session.history_checkout({"node_id": edit})
        session.history_checkout({"node_id": fit})
        at["no esds"] = write()
    middle = float(np.median(project.data.two_theta))
    # a step made before steps recorded their regions
    project.history[fit].state.excluded_regions = None
    session.project_patch({"excluded_regions": [[middle, middle + 1.0]]})
    session.history_checkout({"node_id": edit, "settings": "keep"})
    session.history_checkout({"node_id": fit})
    at["other channels"] = write()
    # putting the region back is enough: the curve is drawn again on it
    session.project_patch({"excluded_regions": []})
    at["put back"] = write()
    yield at
    session.close()


@pytest.mark.parametrize("kind", ["cif", "qpa"])
def test_a_move_back_to_a_fit_writes_the_esds_the_fit_wrote(exports_at, kind):
    """Of the cell, volume, distances and fractions, in the same files (WP-1990)."""
    def stated(text):
        return ([ln for ln in text.splitlines() if re.search(r"\d\(\d+\)", ln)]
                if kind == "cif" else text)
    fit, again = exports_at["fit"][kind], exports_at["again"][kind]
    assert (fit[0], again[0]) == (200, 200), again[1]
    assert stated(again[1]) == stated(fit[1])
    if kind == "cif":
        assert "_cell_volume" in "".join(stated(fit[1]))


@pytest.mark.parametrize("at", ["again", "put back"])
def test_a_move_back_to_a_fit_writes_the_files_the_fit_wrote(exports_at, at):
    """Every kind, the HTML report included, and an instrument profile and a
    GSAS-II file with the esds they had (WP-1990)."""
    def undated(text):
        return re.sub(r"\d{4}-\d\d-\d\d(T[\d:.]+Z?)?", "", text)
    for kind, (status, text) in exports_at[at].items():
        assert status == 200, (kind, text)
        if kind != "result_json":
            assert undated(text) == undated(exports_at["fit"][kind][1]), kind
    said, fit = (json.loads(exports_at[k]["result_json"][1]) for k in (at, "fit"))
    # the one thing no step stores, said to be missing
    assert said["stages"] is None and fit["stages"]
    for field in ("statistics", "y_calc", "sigma", "fit_range", "cell_volumes", "geometry"):
        assert said[field] == fit[field], field
    esds = [{r["path"]: r["stderr"] for r in d["parameters"]} for d in (said, fit)]
    assert esds[0] == esds[1] and any(esds[0].values())


def test_every_export_says_what_it_needs_of_a_step():
    assert set(EXPORTS_OF_A_STEP) == set(EXPORT_DEFAULTS)


@pytest.mark.parametrize("kind", sorted(EXPORTS_OF_A_STEP))
def test_a_step_drawn_from_the_history_writes_only_what_it_can_support(exports_at, kind):
    """A fit writes every file.  Its step drawn over other channels refuses the
    ones that state its numbers, and a step no fit gave refuses the same.  An esd
    that was not found again is said to be unknown, in the file."""
    assert exports_at["fit"][kind][0] == 200, exports_at["fit"][kind]
    states = EXPORTS_OF_A_STEP[kind]
    (esds, said), (other, channels), (unfitted, why) = (
        exports_at[at][kind] for at in ("no esds", "other channels", "edited"))
    assert esds == 200, said
    assert (other == 409, unfitted == 409) == (states,) * 2
    if kind in ("cif", "qpa"):
        words = " ".join(said.split())
        assert "is not known" in words and "is not known" not in exports_at["fit"][kind][1]
        if kind == "cif":
            assert re.search(r"_cell_length_a \d+\.\d+\(\d+\)", words)
            assert re.search(r"_cell_volume \d+\.\d+ ", words)
    elif kind in ("reflections", "html"):
        assert said == exports_at["fit"][kind][1]
    if states:
        assert "put them back, or refine from it" in channels
        assert "never fitted" in why


def test_exports_land_in_the_project_and_cannot_escape_it(fitted, tmp_path):
    _, client, project = fitted
    for kind, suffix in (("cif", ".cif"), ("reflections", ".csv"),
                         ("html", ".html"), ("result_json", ".json")):
        status, payload = client.post(f"/api/export/{kind}")
        assert status == 200, (kind, payload)
        written = Path(payload["path"])
        assert written.parent == project.exports_dir
        assert written.suffix == suffix and payload["bytes"] > 0

    # Le Bail has no weight fractions; saying so beats writing an empty table
    status, payload = client.post("/api/export/qpa")
    assert status in (200, 409)

    status, payload = client.post("/api/export/cif",
                                  {"filename": "../../escaped.cif"})
    assert status == 400 and payload["error"]["where"] == ["filename"]
    assert not (tmp_path / "escaped.cif").exists()
    assert client.post("/api/export/nonsense")[0] == 404


def test_the_html_export_needs_nothing_a_base_install_lacks(fitted, monkeypatch):
    """The GUI runs on a base install since WP-1462, and since WP-1461's task 10
    so does its html export. It was plotly's, which only the ``viz`` extra
    installed, so a base install met a 409 naming the extra here."""
    import sys

    _, client, _ = fitted
    monkeypatch.setitem(sys.modules, "plotly", None)
    monkeypatch.setitem(sys.modules, "plotly.graph_objects", None)
    status, payload = client.post("/api/export/html")
    assert status == 200, payload
    written = Path(payload["path"]).read_text(encoding="utf-8")
    assert 'id="curves"' in written and "Plotly" not in written


def test_patching_vary_on_a_held_path_is_a_refusal_rather_than_a_crash(
        blank, tmp_path, pattern_file):
    """``set_vary`` could refuse nothing until WP-1435, so this branch ran bare.

    The first refusal it could raise would have left the route with an
    unhandled ``ValueError``, which is a 500 on a request the caller got
    wrong.  A literal the model lacks is one it still refuses (WP-1951).  A
    held row is not: a later ``set_vary`` replaces the fix (WP-2341), so the
    tick frees it.
    """
    session, client = blank
    project = _open(session, tmp_path / "heldroute.rex", pattern_file)
    project.refinement.hold("phases.0.cell.a")

    status, payload = client.patch("/api/params",
                                   {"vary": {"phases.0.atoms.X9.biso": True}})
    assert status == 400, payload
    assert "phases.0.atoms.X9.biso" in payload["error"]["message"]
    assert payload["error"]["where"] == ["phases.0.atoms.X9.biso"]

    status, payload = client.patch("/api/params",
                                   {"vary": {"phases.0.cell.a": True}})
    assert status == 200, payload
    assert payload["changed"]["vary"]["phases.0.cell.a"] == ["phases.0.cell.a"]
    row = next(r for r in payload["parameters"]
                if r["path"] == "phases.0.cell.a")
    assert row["vary"] and not row["held"]


def test_the_client_draws_a_mark_for_every_reason_a_row_can_be_held():
    """`lib/table.ts:heldKind` has one state per reason, and this is the list.

    Not a taste: a held row gets no vary control, so the mark is the *only*
    thing where the control would be, and a reason the client does not know
    draws nothing at all — which reads as a checkbox that failed to render.
    That is what happened to the fourth: ``needs_held_cell`` arrived after
    WP-1011's three-glyph vocabulary, the glyph was a ternary chain whose last
    arm caught everything, and every project's wavelength wore the mode-fixed
    mark until a browser pass on the 11-BM example (WP-1214).

    Derived from ``refinable`` rather than listed, because ``refinable`` *is*
    the definition of held: a sixth reason has to be written into it, and it
    fails here the moment it is.  The fields it reads, not the words its source
    contains — ``set_vary`` in a docstring is not a read of ``vary``, and
    ``locked`` contains ``lo``.

    The second assertion is the one this test is named after, and it was
    missing until WP-1435 added the fifth reason (a caller's ``hold``).  The
    list above is a tripwire that asks a human to go and teach the client, and
    a tripwire is only as good as the trip: it went off, and nothing would
    have failed had the author stopped there and updated the list.  So the
    client's own source is read here.  The two vocabularies share field names
    one for one, ``row.<field>`` against ``self.<field>``, which is what makes
    the comparison possible without running TypeScript.
    """
    import ast
    import inspect
    import re
    import textwrap

    from rietx.schemas.params import ParameterRow

    tree = ast.parse(textwrap.dedent(inspect.getsource(ParameterRow.refinable.fget)))
    read = {node.attr for node in ast.walk(tree)
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
            and node.value.id == "self" and node.attr in ParameterRow.model_fields}
    assert read == {"locked", "tie", "mode_fixed", "held", "needs_held_cell", "vary"}
    # ``vary`` is read only to except a row fixed by its own setting, which
    # ``set_vary`` can free (WP-2341); it is no reason of its own, and the
    # client draws such a row's hold with the ``held`` branch
    read.discard("vary")

    source = (Path(__file__).parents[1] / "gui" / "src" / "lib"
              / "table.ts").read_text(encoding="utf-8")
    body = source.split("export function heldKind(")[1].split("\n}")[0]
    drawn = set(re.findall(r"row\.(\w+)", body))
    assert read <= drawn, (
        f"held-reason(s) the client cannot draw: {sorted(read - drawn)} — "
        "add a branch to lib/table.ts's heldKind and a glyph to heldGlyph, or "
        "the row shows an empty box where its vary checkbox would be")


def test_the_instrument_profile_saves_from_a_project_that_has_not_been_fitted(
        blank, tmp_path, pattern_file):
    """The one export gated on the model rather than on a result (WP-1214).

    A profile is what a calibration is frozen *into*, so the fit that produced
    the numbers has already run and they already stand in the instrument — and
    the GUI could load one since WP-1014 while having no way to write one.
    """
    session, client = blank
    project = _open(session, tmp_path / "profile.rex", pattern_file)
    assert project.refinement.result_ is None      # nothing has been fitted here
    # a value to recognise on the way back, and a flag that must not survive
    client.patch("/api/params", {"values": {"instrument.profile.w": 0.00456},
                                 "vary": {"instrument.profile.w": True}})

    status, payload = client.post("/api/export/instrument_profile")
    assert status == 200, payload
    written = Path(payload["path"])
    assert written.parent == project.exports_dir
    assert written.name == "instrument_profile.json" and payload["bytes"] > 0

    frozen = rx.load_instrument_profile(written)
    assert frozen.profile.w.value == pytest.approx(0.00456)
    # every stored parameter comes back held: a calibration is data, not a
    # starting guess — so the flag just set is *not* what round-trips.  The
    # reader's own walk, rather than a list of fields here, so the assertion
    # covers whatever the format carries
    from rietx.io.instrument_profile import _iter_parameters

    assert not any(q.vary for q in _iter_parameters(frozen))
    # …and what belongs to the mounted specimen rather than the goniometer is
    # gone: displacement and transparency zeroed, the absorption terms dropped
    assert frozen.geometry.sample_displacement.value == 0.0
    assert frozen.geometry.sample_transparency.value == 0.0
    assert frozen.geometry.mu_r is None and frozen.geometry.mu_t is None

    status, payload = client.post("/api/export/instrument_profile",
                                  {"filename": "../escaped.json"})
    assert status == 400 and payload["error"]["where"] == ["filename"]


# ----------------------------------------------------------------------
# the run state machine (refinement stubbed — see the module docstring)
# ----------------------------------------------------------------------
@pytest.fixture
def blocked(blank, tmp_path, pattern_file, monkeypatch):
    """A session whose "fit" blocks until the test releases it."""
    session, client = blank
    _open(session, tmp_path / "blocked.rex", pattern_file)
    started, release = threading.Event(), threading.Event()
    seen: dict = {}

    def fake_fit(*, plan=None, events=None, cancel=None, **kw):
        seen["cancel"] = cancel
        events.emit("fit_start", mode="rietveld", stages=["stub"], n_points=1)
        events.emit("stage_start", stage="stub", index=1, n_stages=1)
        started.set()
        while not release.wait(0.01):
            if cancel is not None and cancel.is_set():
                raise rx.RefinementCancelled(
                    "cancelled", stage="stub", completed_stages=[],
                    node_id=session.project.refinement._head_id)
        raise RuntimeError("stub blew up")

    monkeypatch.setattr(session.project, "fit", fake_fit)
    yield session, client, started, release, seen
    release.set()


def test_mutating_verbs_refuse_while_a_run_is_in_flight(blocked):
    session, client, started, release, _ = blocked
    assert client.post("/api/run", {"kind": "fit"})[1]["state"] == "running"
    assert started.wait(5)

    for method, path, body in (
            ("PATCH", "/api/params", {"values": {"phases.0.cell.a": 4.16}}),
            ("PATCH", "/api/params", {"vary": {"phases.*.cell.*": True}}),
            ("POST", "/api/project", {"mode": "lebail"}),
            # a settings-only patch is no exception: an exclusion changes which
            # channels the *compiled* model was built from (WP-1033)
            ("POST", "/api/project", {"excluded_regions": [[8.0, 8.5]]}),
            ("PUT", "/api/plan", {"preset": "profile_only"}),
            ("POST", "/api/run", {"kind": "fit"}),
            ("POST", "/api/history/checkout", {"node_id": "n0000"}),
            # deliberately an *invalid* body: the state refusal has to outrank
            # the body complaint, or the user debugs the wrong thing
            ("PATCH", "/api/structure", {"structure": {"phases": []}}),
            ("POST", "/api/structure/method", {}),
            ("POST", "/api/structure/feature", {}),
            ("POST", "/api/instrument/feature", {}),
            ("POST", "/api/export/cif", {}),
            ("GET", "/api/report", None),
            # …and the state refusal outranks "there is no result to apply to",
            # which is the complaint this one would otherwise answer with
            ("POST", "/api/report/apply", {"kind": "refine_cell"})):
        status, payload = client.request(method, path, body)
        assert status == 409, (path, status, payload)
        assert payload["error"]["code"] == "RUN_IN_FLIGHT", (path, payload)

    # reads stay open, and say the values are mid-run
    params = client.get("/api/params")[1]
    assert params["live"] is True
    assert client.get("/api/history")[0] == 200

    # The app's own settings are **not** among them (WP-1044), and that is the
    # finding WP-1029 recorded and could not fix from inside `POST /api/project`:
    # a theme is not model state, so refusing it mid-run with "this verb would
    # change the model a compiled stage was built from" was both a refusal
    # nobody needed and a sentence that was not true.  It is out of the locked
    # route entirely now — the project's other `ui` keys still ride it, so the
    # freeze question 1003 inherited is smaller rather than gone.
    assert client.post("/api/settings", {"ui": {"theme": "dark"}}) == (
        200, {"ui": {"theme": "dark"}})
    assert client.get("/api/settings")[0] == 200

    release.set()
    _wait_idle(client)
    # …and now the same verb goes through
    assert client.post("/api/project", {"mode": "rietveld"})[0] == 200


def test_a_failed_run_ends_the_state_machine_and_says_why(blocked):
    session, client, started, release, _ = blocked
    client.post("/api/run", {"kind": "fit"})
    assert started.wait(5)
    release.set()
    state = _wait_idle(client)
    assert state["run"]["status"] == "failed"
    assert state["run"]["error"]["code"] == "RUN_FAILED"
    assert "stub blew up" in state["run"]["error"]["message"]
    # a failure emits no fit_end, which is exactly why the state travels beside
    # the events rather than as one of them
    events = client.get("/api/events?poll=1")[1]["events"]
    assert [e["kind"] for e in events] == ["fit_start", "stage_start"]
    assert events[-1]["data"]["index"] == 1


def test_cancel_reaches_the_token_and_the_record_says_where_state_stands(blocked):
    session, client, started, _release, seen = blocked
    client.post("/api/run", {"kind": "fit"})
    assert started.wait(5)

    status, payload = client.post("/api/cancel")
    assert status == 200 and payload["state"] == "cancelling"
    assert seen["cancel"].is_set()
    state = _wait_idle(client)
    assert state["run"]["status"] == "cancelled"
    assert state["run"]["stage"] == "stub"
    # the node the working state stands at — what a "resume" button checks out
    assert state["run"]["node_id"] == session.project.refinement._head_id
    assert client.post("/api/cancel")[1]["error"]["code"] == "NOT_RUNNING"


def test_progress_needs_no_bookkeeping_beyond_the_events(blocked):
    """``stage_start`` carries 1-based ``index``/``n_stages`` (WP-1006)."""
    session, client, started, release, _ = blocked
    client.post("/api/run", {"kind": "fit"})
    assert started.wait(5)
    state = client.get("/api/run/state")[1]
    assert state["run"]["stage"] == "stub"
    assert state["run"]["stage_index"] == 1 and state["run"]["n_stages"] == 1
    assert state["run"]["elapsed"] >= 0.0
    release.set()
    _wait_idle(client)


def test_sse_delivers_events_then_the_terminal_state(blocked):
    """A follower learns the run ended even though nothing emitted ``fit_end``."""
    session, client, started, release, _ = blocked
    conn = HTTPConnection("127.0.0.1", client.port, timeout=30)
    conn.request("GET", "/api/events?since=0",
                 headers=client.head)
    response = conn.getresponse()
    assert response.status == 200
    assert response.headers["Content-Type"].startswith("text/event-stream")

    client.post("/api/run", {"kind": "fit"})
    assert started.wait(5)
    release.set()

    names, payloads = [], []
    deadline = time.monotonic() + 30
    try:
        while time.monotonic() < deadline:
            line = response.fp.readline().decode()
            if line.startswith("event: "):
                names.append(line[7:].strip())
            elif line.startswith("data: "):
                payloads.append(json.loads(line[6:]))
                if names[-1] == "state" and payloads[-1].get("state") == "idle" \
                        and payloads[-1]["run"]["status"]:
                    break
    finally:
        conn.close()

    assert "event" in names and "state" in names
    kinds = [p["kind"] for p, n in zip(payloads, names) if n == "event"]
    assert kinds[:2] == ["fit_start", "stage_start"]
    assert payloads[-1]["run"]["status"] == "failed"


def test_a_single_stage_run_goes_through_the_same_machinery(blank, tmp_path,
                                                            pattern_file):
    session, client = blank
    project = _open(session, tmp_path / "one_stage.rex", pattern_file)
    status, payload = client.post("/api/run", {
        "kind": "stage",
        "stage": {"name": "scale_bkg",
                  "turn_on": ["phases.*.scale", "instrument.background.*"]}})
    assert status == 200, payload
    assert payload["run"]["kind"] == "stage" and payload["run"]["n_stages"] == 1
    state = _wait_idle(client)
    assert state["run"]["status"] in ("converged", "max_iter")
    assert state["run"]["rwp"] is not None
    assert project.history[state["run"]["node_id"]].action.kind == "stage"
    assert client.post("/api/run", {"kind": "wander"})[0] == 400
    assert client.post("/api/run", {"kind": "stage"})[0] == 400


def test_the_run_record_says_what_the_run_did_to_the_model(blank, tmp_path,
                                                           pattern_file):
    """``run.moves`` (WP-2389), and "nothing changed" is equality, so the case
    that decides the words is a converged model refined again."""
    session, client = blank
    project = _open(session, tmp_path / "moves.rex", pattern_file)
    ticked = {"kind": "fit", "ticked": True}

    def run(body) -> dict:
        assert client.post("/api/run", body)[0] == 200
        return _wait_idle(client)["run"]

    first = run({"kind": "fit"})
    moves = first["moves"]
    assert moves["rwp_before"] is None
    assert 0 < moves["n_moved"] <= moves["n_free"]
    assert moves["cycles"] == sum(max(0, s.n_iterations - 1)
                                  for s in project.refinement.result_.stages) > 0
    assert moves["max_shift"]["esd"] > 0
    assert moves["max_shift"]["path"] in {r.path for r in project.parameters()}

    # refined until it stops moving: equality, with no tolerance
    for _ in range(5):
        before = {r.path: r.value for r in project.parameters()}
        again = run(ticked)
        still = before == {r.path: r.value for r in project.parameters()}
        assert (again["moves"]["n_moved"] == 0) is still
        if still:
            break
    assert still, "a repeated run never came to rest"
    assert again["moves"]["max_shift"] is None and again["moves"]["cycles"] == 0

    # an edit drops the result, and the Rwp before it is still the one to quote
    assert client.patch("/api/params", {"values": {"phases.0.cell.a": 4.1565}})[0] == 200
    edited = run(ticked)
    assert edited["moves"]["rwp_before"] == again["rwp"]
    assert edited["moves"]["n_moved"] > 0

    # other channels: the two Rwp do not compare
    assert client.post("/api/project", {"excluded_regions": [[10.0, 10.5]]})[0] == 200
    assert run(ticked)["moves"]["rwp_before"] is None

    # a checkout leaves the state the run describes
    root = next(n["id"] for n in client.get("/api/history")[1]["nodes"]
                if n["kind"] == "root")
    assert client.post("/api/history/checkout", {"node_id": root})[0] == 200
    assert client.get("/api/run/state")[1]["run"]["status"] is None


def test_no_frame_names_a_step_before_its_curve_is_drawn(fitted, monkeypatch):
    """A panel reads the model again when the state frame names a new head, so
    one read while the curve is computed would show a step with no fit (WP-2406)."""
    session, client = fitted[:2]
    ref = session.project.refinement
    stood, there = ref._head_id, session.project.history.root.id
    recompute, begun = type(ref)._recompute_answer, threading.Event()

    def slow(self, data, **how):
        begun.set()
        time.sleep(0.4)
        recompute(self, data, **how)

    monkeypatch.setattr(type(ref), "_recompute_answer", slow)
    move = threading.Thread(target=client.post, args=("/api/history/checkout", {"node_id": there}))
    move.start()
    try:
        assert begun.wait(30)
        assert session.run_state()["head"] == there and ref.result_ is not None
    finally:
        move.join()
        monkeypatch.undo()
        client.post("/api/history/checkout", {"node_id": stood})


def test_a_move_does_not_wait_for_the_esds_of_the_step_before(fitted, monkeypatch):
    """They are computed with no lock held, and dropped once the window has
    moved on (WP-1990)."""
    session, client = fitted[:2]
    ref = session.project.refinement
    stood, there = ref._head_id, session.project.history.root.id
    client.post("/api/history/checkout", {"node_id": stood})
    drawn, begun, go_on = type(ref)._drawn_answer, threading.Event(), threading.Event()

    def slow(self, data, *, covariance=True):
        if covariance:
            begun.set()
            assert go_on.wait(30)
        return drawn(self, data, covariance=covariance)

    monkeypatch.setattr(type(ref), "_drawn_answer", slow)
    asked = threading.Thread(target=client.get, args=("/api/result/whole",))
    asked.start()
    try:
        assert begun.wait(30)
        assert client.post("/api/history/checkout", {"node_id": there})[0] == 200
        assert asked.is_alive()
        now = ref.result_
    finally:
        go_on.set()
        asked.join()
        monkeypatch.undo()
    assert now.node_id == there and ref.result_ is now
    client.post("/api/history/checkout", {"node_id": stood})


@pytest.fixture(scope="module")
def closed_project(tmp_path_factory, pattern_file):
    """A fitted project on disk, with what its window sent just before it closed,
    and beside it a copy whose head is an edit made after that fit (WP-2437)."""
    home = tmp_path_factory.mktemp("gui-closed")
    session = GuiSession(state_dir=home / "state")
    project = _open(session, home / "fit.rex", pattern_file)
    httpd = _start(session)
    client = Client(httpd.server_address[1], httpd.key.value)
    try:
        assert client.post("/api/run", {"kind": "fit"})[0] == 200
        assert _wait_idle(client)["run"]["status"] == "converged"
        seen = (client.get("/api/result")[1]["result"], _packed(client, "/api/result/curves"))
        edited = shutil.copytree(project.path, home / "edited.rex",
                                 ignore=shutil.ignore_patterns("writer*"))
    finally:
        session.close()
        httpd.shutdown()
        httpd.server_close()
    p = rx.Project.open(edited)
    p.refinement.set_values({"phases.0.cell.a": p.refinement.structure.phases[0].cell.a.value + 0.002})
    return project.path, edited, *seen


def _on_disk(root: Path) -> dict[str, bytes]:
    return {name: (root / name).read_bytes() for name in ("project.json", "history.jsonl")}


@pytest.mark.parametrize("way", ["open", "named", "last"])
def test_a_project_opens_on_its_last_fit(closed_project, state_dir, tmp_path, way):
    """From the page, from ``rietx gui PROJECT`` and from a launch that returns to
    the last project: the curve and the Rwp it closed with, and nothing written."""
    root, _, result, curves = closed_project
    before = _on_disk(root)
    state = tmp_path / "state"
    if way == "last":
        first = GuiSession(state_dir=state)
        first.project_open({"path": str(root)})
        first.close()
    session = GuiSession(rx.Project.open(root) if way == "named" else None, state_dir=state)
    try:
        if way == "open":
            assert session.project_open({"path": str(root)})["drawing"] is False
        elif way == "last":
            assert session.reopen_last() == str(root)
        again = session.result()["result"]
        assert again["fitted"] is True and again["unwritable"] == {}
        assert again["node_id"] == session.project.refinement._head_id
        assert again["statistics"]["rwp"] == result["statistics"]["rwp"]
        assert again["esds_due"] is True        # found when something states one (WP-1990)
        drawn = session.result_curves()
        assert set(drawn.arrays) == set(curves.arrays)
        for name, sent in curves.arrays.items():
            np.testing.assert_array_equal(np.asarray(drawn.arrays[name]), sent, err_msg=name)
        assert _on_disk(root) == before
    finally:
        session.close()


def test_a_project_left_at_an_edit_opens_there(closed_project, blank):
    """The page calls such a curve ``Current values``, and no file states its esds."""
    _, root, _, _ = closed_project
    session, client = blank
    before = _on_disk(root)
    assert client.post("/api/project/open", {"path": str(root)})[0] == 200
    result = client.get("/api/result")[1]["result"]
    assert result["fitted"] is False
    assert set(result["unwritable"]) == {"cif", "html", "qpa", "result_json"}
    status, refused = client.post("/api/export/cif", {})
    assert (status, refused["error"]["code"]) == (409, "NO_RESULT")
    assert np.isfinite(_packed(client, "/api/result/curves").arrays["y_calc"]).any()
    assert _on_disk(root) == before


@pytest.mark.parametrize("why", ["no phases", "never fitted", "no model", "a defect"])
def test_a_project_with_no_curve_to_draw_opens_on_its_data(
        closed_project, blank, tmp_path, pattern_file, monkeypatch, why):
    session, client = blank
    root = closed_project[0]
    if why == "no phases":
        root = _project(tmp_path / "bare.rex", pattern_file, structure=None).path
    elif why == "never fitted":
        root = _project(tmp_path / "new.rex", pattern_file).path
    else:
        def broken(self, data, **how):
            raise ValueError("no model") if why == "no model" else ZeroDivisionError("a defect")

        monkeypatch.setattr(rx.Refinement, "_drawn_answer", broken)
    status, doc = client.post("/api/project/open", {"path": str(root)})
    assert status == 200 and doc["drawing"] is False
    status, refused = client.get("/api/result")
    assert (status, refused["error"]["code"]) == (409, "NO_RESULT")
    # a defect of ours is said, since running a fit is no way out of one
    assert ("ZeroDivisionError: a defect" in refused["error"]["message"]) is (why == "a defect")
    arrays = _packed(client, "/api/result/curves").arrays
    assert len(arrays["y_obs"]) and "y_calc" not in arrays


@pytest.fixture
def slow_draw(monkeypatch):
    """Every curve waits for ``go_on``: ``(begun, go_on)``."""
    drawn, begun, go_on = rx.Refinement._drawn_answer, threading.Event(), threading.Event()

    def slow(self, data, **how):
        begun.set()
        assert go_on.wait(30)
        return drawn(self, data, **how)

    monkeypatch.setattr(rx.Refinement, "_drawn_answer", slow)
    yield begun, go_on
    go_on.set()


def test_no_frame_names_an_opened_project_before_its_curve(closed_project, blank, slow_draw):
    session, client = blank
    begun, go_on = slow_draw
    opened = threading.Thread(target=client.post, args=(
        "/api/project/open", {"path": str(closed_project[0])}))
    opened.start()
    try:
        assert begun.wait(30)
        threading.Timer(0.2, go_on.set).start()
        assert session.run_state()["project"] == str(closed_project[0])
        assert session.project.refinement.result_ is not None
    finally:
        go_on.set()
        opened.join()


def test_a_slow_curve_follows_the_project_it_belongs_to(closed_project, blank, slow_draw,
                                                        monkeypatch):
    """Past ``OPEN_WAIT`` the project opens and is usable, and the request for its
    result is answered when the curve is there."""
    monkeypatch.setattr("rietx.gui.session.OPEN_WAIT", 0.05)
    root, _, result, _ = closed_project
    session, client = blank
    status, doc = client.post("/api/project/open", {"path": str(root)})
    assert status == 200 and doc["drawing"] is True
    assert client.get("/api/params")[0] == 200
    answers = []
    asked = threading.Thread(target=lambda: answers.append(client.get("/api/result")))
    asked.start()
    asked.join(0.3)
    assert asked.is_alive()
    slow_draw[1].set()
    asked.join(30)
    [(status, got)] = answers
    assert status == 200
    assert got["result"]["statistics"]["rwp"] == result["statistics"]["rwp"]
    assert client.get("/api/project")[1]["drawing"] is False


def test_a_curve_that_ends_during_an_edit_loses_no_warning(closed_project, blank, slow_draw,
                                                           monkeypatch):
    """The two blocks used to restore each other's filters: the Console lost the edit's
    sentence, and python ignored every later warning of the process (WP-2378)."""
    monkeypatch.setattr("rietx.gui.session.OPEN_WAIT", 0.05)
    session, client = blank
    before = warnings.filters[:]
    assert client.post("/api/project/open", {"path": str(closed_project[0])})[1]["drawing"] is True
    drawing = session._drawing

    def edit():  # begun while the curve is computed, and still going when it is done
        slow_draw[1].set()
        wait([drawing], 30)
        warnings.warn("the glob matched no parameter", UserWarning, stacklevel=1)

    assert _warned(edit)[1] == ["the glob matched no parameter"]
    drawing.exception(timeout=30)
    assert warnings.filters == before


@pytest.mark.parametrize("since", ["an edit", "another project", "a run"])
def test_a_slow_curve_is_dropped_once_the_window_moved_on(
        closed_project, blank, slow_draw, tmp_path, pattern_file, monkeypatch, since):
    monkeypatch.setattr("rietx.gui.session.OPEN_WAIT", 0.05)
    session, client = blank
    root = tmp_path / "own.rex"
    shutil.copytree(closed_project[0], root, ignore=shutil.ignore_patterns("writer*"))
    assert client.post("/api/project/open", {"path": str(root)})[1]["drawing"] is True
    drawing = session._drawing
    if since == "an edit":
        assert client.patch("/api/params", {"values": {"instrument.zero_shift": 0.01}})[0] == 200
    elif since == "another project":
        other = _project(tmp_path / "other.rex", pattern_file).path
        assert client.post("/api/project/open", {"path": str(other)})[1]["drawing"] is False
    else:
        assert client.post("/api/run", {"kind": "stage", "stage": {
            "name": "scale", "turn_on": ["phases.*.scale"], "max_iter": 5}})[0] == 200
    head = None if since == "a run" else session.project.refinement._head_id
    slow_draw[1].set()
    drawing.exception(timeout=30)
    if since == "a run":
        assert _wait_idle(client)["run"]["status"] is not None
        ran = client.get("/api/result")[1]["result"]
        assert ran["node_id"] == session.project.refinement._head_id
        assert session.project.refinement._answer.get("from_node") is not True
        return
    assert client.get("/api/result")[0] == 409
    assert session.project.refinement._head_id == head
    assert session.project.refinement.result_ is None


@pytest.mark.parametrize("stood", ["at a fit", "at an edit"])
def test_a_box_ticked_meanwhile_keeps_the_slow_curve(closed_project, blank, slow_draw, tmp_path,
                                                     monkeypatch, stood):
    """A tick moves the head and no value, so the curve is still this model's, as
    it is where the box is ticked beside a curve on hand."""
    monkeypatch.setattr("rietx.gui.session.OPEN_WAIT", 0.05)
    session, client = blank
    root = tmp_path / "own.rex"
    shutil.copytree(closed_project[0], root, ignore=shutil.ignore_patterns("writer*"))
    if stood == "at an edit":
        rx.Project.open(root).refinement.set_values({"instrument.zero_shift": 0.01})
    assert client.post("/api/project/open", {"path": str(root)})[1]["drawing"] is True
    drawing, opened = session._drawing, session.project.refinement._head_id
    answers = []
    for arm, on in (("vary", True), ("vary", False), ("hold", True)):
        assert client.patch("/api/params", {arm: {"instrument.zero_shift": on}})[0] == 200
        asked = threading.Thread(target=lambda: answers.append(client.get("/api/result")))
        asked.start()
        asked.join(0.3)
        assert asked.is_alive()
        assert "being computed" in session._why_no_answer()
    head = session.project.refinement._head_id
    assert head != opened
    slow_draw[1].set()
    drawing.exception(timeout=30)
    status, got = client.get("/api/result")
    assert (status, got["result"]["node_id"]) == (200, head)
    assert got["result"].get("fitted", True) is (stood == "at a fit")
    # what the window would have drawn at this step had it opened there
    late = session.project.refinement
    curve, late_free = late.result_.y_calc, late._answer["free_paths"]
    late._recompute_answer(session.project.data, covariance=False)
    assert np.array_equal(late.result_.y_calc, curve)
    assert late._answer["free_paths"] == late_free
    asked.join(10)
    assert [a[0] for a in answers] == [200, 200, 200]


@pytest.mark.parametrize("since", ["an edit", "a move", "another project"])
def test_no_request_waits_for_a_curve_the_window_left(
        closed_project, blank, slow_draw, tmp_path, pattern_file, monkeypatch, since):
    """The curve is still held here, so an answer means that nothing waited."""
    monkeypatch.setattr("rietx.gui.session.OPEN_WAIT", 0.05)
    session, client = blank
    root = tmp_path / "own.rex"
    shutil.copytree(closed_project[0], root, ignore=shutil.ignore_patterns("writer*"))
    assert client.post("/api/project/open", {"path": str(root)})[1]["drawing"] is True
    answers = []
    asked = threading.Thread(target=lambda: answers.append(client.get("/api/result")))
    asked.start()
    asked.join(0.3)
    assert asked.is_alive()
    if since == "an edit":
        assert client.patch("/api/params", {"values": {"instrument.zero_shift": 0.01}})[0] == 200
    elif since == "a move":
        ref = session.project.refinement
        monkeypatch.setattr(ref, "_recompute_answer", lambda *a, **k: None)
        parent = session.project.history[ref._head_id].parent
        assert client.post("/api/history/checkout", {"node_id": parent})[0] == 200
    else:
        other = _project(tmp_path / "other.rex", pattern_file).path
        assert client.post("/api/project/open", {"path": str(other)})[0] == 200
    asked.join(10)
    assert not asked.is_alive() and not slow_draw[1].is_set()
    assert answers[0][0] == 409


def test_a_run_that_fits_nothing_leaves_the_slow_curve(closed_project, blank, slow_draw,
                                                       monkeypatch):
    """An indexing or a series run gives the project no answer of its own."""
    monkeypatch.setattr("rietx.gui.session.OPEN_WAIT", 0.05)
    session, client = blank
    assert client.post("/api/project/open", {"path": str(closed_project[0])})[1]["drawing"]
    drawing = session._drawing
    with session._cond:
        session._state = "running"
        session._run = {**session._run, "kind": "index"}
    slow_draw[1].set()
    drawing.exception(timeout=30)
    session._await_drawing()
    with session._cond:
        session._state = "idle"
    assert client.get("/api/result")[0] == 200


def test_an_edit_typed_as_text_outlives_the_slow_curve(closed_project, blank, slow_draw,
                                                       monkeypatch):
    """The text states the esds, which come with the curve and move no step."""
    monkeypatch.setattr("rietx.gui.session.OPEN_WAIT", 0.05)
    _, client = blank
    assert client.post("/api/project/open", {"path": str(closed_project[0])})[1]["drawing"]
    answers = []
    asked = threading.Thread(target=lambda: answers.append(client.get("/api/textdoc")[1]))
    asked.start()
    asked.join(0.3)
    slow_draw[1].set()
    asked.join(30)
    assert client.get("/api/result")[0] == 200
    [read] = answers
    status, said = client.put("/api/textdoc", {
        "text": read["text"], "base_revision": read["revision"], "validate_only": True})
    assert (status, said["would_change"]) == (200, False)


def test_a_curve_that_cannot_be_taken_lets_its_request_go(closed_project, blank, slow_draw,
                                                          monkeypatch):
    def broken(self, drawn):
        raise ZeroDivisionError("a defect")

    monkeypatch.setattr("rietx.gui.session.OPEN_WAIT", 0.05)
    monkeypatch.setattr(rx.Refinement, "_take_answer", broken)
    _, client = blank
    assert client.post("/api/project/open", {"path": str(closed_project[0])})[1]["drawing"]
    answers = []
    asked = threading.Thread(target=lambda: answers.append(client.get("/api/result")))
    asked.start()
    asked.join(0.3)
    slow_draw[1].set()
    asked.join(10)
    assert answers and answers[0][0] == 409
    assert "ZeroDivisionError: a defect" in answers[0][1]["error"]["message"]


def test_the_run_record_sees_a_moved_atom_and_a_refined_intensity(
        blank, tmp_path, pattern_file):
    """A position's DOF reads zero before and after every run, so a run that
    moved only atoms must be read off the coordinates; and a Pawley run refines
    intensities with no parameter free (WP-2389)."""
    session, client = blank
    project = _open(session, tmp_path / "atoms.rex", pattern_file)
    ticked = {"kind": "fit", "ticked": True}

    def run(body) -> dict:
        assert client.post("/api/run", body)[0] == 200
        record = _wait_idle(client)["run"]
        assert record["status"] == "converged", record
        return record["moves"]

    run({"kind": "fit"})
    for row in project.parameters():
        if row.free:     # what the fit left free (WP-2341: ``vary`` is the setting)
            project.refinement.set_vary(row.path, False)
    project.refinement.set_vary("phases.*.atoms.*.dof.*", True)
    before = {r.path: r.value for r in project.parameters()}
    moves = run(ticked)
    after = {r.path: r.value for r in project.parameters()}
    assert {p for p in after if after[p] != before[p]}, "the run moved no atom"
    assert moves["n_moved"] > 0 and not moves["intensities"]
    assert moves["max_shift"]["path"].rsplit(".", 1)[1] in ("x", "y", "z")

    project.refinement.set_vary("phases.*.atoms.*.dof.*", False)
    assert client.post("/api/project", {"mode": "pawley"})[0] == 200
    moves = run(ticked)
    assert moves["n_free"] == 0 and moves["intensities"]


def test_shutdown_stops_the_server(state_dir):
    session = GuiSession(state_dir=state_dir)
    httpd = build_server(session, port=0)
    thread = threading.Thread(target=httpd.serve_forever,
                              kwargs={"poll_interval": 0.02}, daemon=True)
    thread.start()
    client = Client(httpd.server_address[1], httpd.key.value)
    assert client.post("/api/shutdown")[1]["stopping"] is True
    thread.join(timeout=10)
    assert not thread.is_alive()
    httpd.server_close()


def test_a_busy_port_falls_back_instead_of_refusing_to_start(state_dir):
    """A second window is the ordinary case, not an error."""
    first = build_server(GuiSession(state_dir=state_dir), port=0)
    port = first.server_address[1]
    try:
        second = build_server(GuiSession(state_dir=state_dir), port=port)
        try:
            assert second.server_address[1] != port
        finally:
            second.server_close()
    finally:
        first.server_close()


# ----------------------------------------------------------------------
# the series (WP-1016)
# ----------------------------------------------------------------------
#: One stage freeing what a three-pattern chain over a cell ramp actually needs.
#: A cheap plan on purpose: what is under test is the *surface* — the staged
#: list, the events, the trajectory payload — and the chain's own behaviour is
#: ``test_sequential``'s ground, driven there without an HTTP round trip.
SERIES_PLAN = {"stages": [{"name": "quick",
                           "turn_on": ["phases.*.scale",
                                       "instrument.background.*",
                                       "instrument.zero_shift",
                                       "phases.*.cell.*"],
                           "max_iter": 25}]}


@pytest.fixture(scope="module")
def series_files(tmp_path_factory):
    """Three patterns of a cell ramp, as files — 0.05 % a step.

    The ramp matters: a series of three *identical* patterns has a flat
    trajectory, so every assertion about a trajectory would pass against an
    implementation that returned the first pattern's values three times.
    """
    from tests.test_sequential import A0, RAMP, _simulate

    root = tmp_path_factory.mktemp("gui-series")
    return [_write_xye(root / f"ramp{i}.xye", _simulate(A0 * (1 + RAMP * i),
                                                        seed=300 + i))
            for i in range(3)]


@pytest.fixture(scope="module")
def series(tmp_path_factory, series_files, state_dir):
    """A project with the three ramp patterns staged and one chain run.

    The project's own pattern is the ramp's first, so the series' protocol and
    the project's are demonstrably the same one.
    """
    from rietx import runs

    project = _project(tmp_path_factory.mktemp("gui-series-proj") / "ramp.rex",
                       series_files[0])
    session = GuiSession(project, state_dir=state_dir)
    httpd = _start(session)
    client = Client(httpd.server_address[1], httpd.key.value)
    was = runs.set_enabled(True)

    tokens = []
    for path in series_files:
        status, staged = client.upload("pattern", path.read_bytes(),
                                       filename=path.name)
        assert status == 200, staged
        tokens.append(staged["upload"])
    status, setup = client.put("/api/series", {
        "patterns": [{"upload": t, "x": 300.0 + 100 * i, "label": f"T{300 + 100 * i}"}
                     for i, t in enumerate(tokens)],
        "x_label": "T", "direction": "both"})
    assert status == 200, setup

    status, run = client.post("/api/series/run", {"plan": SERIES_PLAN})
    assert status == 200, run
    assert run["run"]["kind"] == "series"
    _wait_idle(client)
    state = client.get("/api/run/state")[1]
    assert state["run"]["status"] == "completed", state
    try:
        yield session, client, tokens
    finally:
        runs.set_enabled(was)
        session.close()
        httpd.shutdown()
        httpd.server_close()


def test_the_series_setup_answers_before_anything_is_staged(blank, tmp_path,
                                                            pattern_file, state_dir):
    """An empty list plus the defaults *is* the empty state."""
    session, client = blank
    _open(session, tmp_path / "empty.rex", pattern_file)
    status, setup = client.get("/api/series")
    assert status == 200, setup
    assert setup["patterns"] == [] and setup["n_patterns"] == 0
    # the defaults are WP-0505's measured results, and the choices come from
    # ``sequential``'s own tuples — a menu that could offer a value the chain
    # refuses would be a second authority
    from rietx.gui.series import REFIT_MODES
    from rietx.sequential import DIRECTIONS

    assert setup["settings"] == setup["defaults"]
    assert setup["settings"]["refit"] == "single"
    assert setup["choices"] == {"refit": list(REFIT_MODES),
                                "direction": list(DIRECTIONS)}
    # the protocol is the project's, quoted rather than re-derived
    assert setup["protocol"]["mode"] == "rietveld"
    assert setup["protocol"]["plan"] == "mccusker_default"
    assert not setup["has_result"] and not setup["running"]
    # …and there is nothing to report on yet
    status, payload = client.get("/api/series/result")
    assert status == 409 and payload["error"]["code"] == "NO_SERIES_RESULT"


def test_the_refined_groups_are_what_the_plan_frees(blank, tmp_path, pattern_file):
    """WP-2243 task 10: "Refined in each pattern" lists a group per phase
    scale and cell, the background, the zero shift and the profile, each
    only where the project's plan frees it, every one ticked: the series
    call's default holds nothing (ruled 2026-11-16).  An untick sends the
    held globs, which the run declares; a scoped glob is refused as
    ``Declaration`` refuses it."""
    session, client = blank
    _open(session, tmp_path / "groups.rex", pattern_file)
    setup = client.get("/api/series")[1]
    assert setup["settings"]["held"] == [] and setup["held_unmatched"] == []
    phase = session.project.refinement.structure.phases[0].name
    groups = {g["glob"]: g for g in setup["refined"]}
    assert list(groups) == ["phases.0.scale", "phases.0.cell.*", "instrument.background.*",
                            "instrument.zero_shift", "instrument.profile.*"]
    assert groups["phases.0.scale"]["label"] == f"{phase} scale"
    assert not any(g["held"] for g in setup["refined"])
    # a cubic cell has one free length; its ties are no member
    assert groups["phases.0.cell.*"]["members"] == ["a"]
    assert "w" in groups["instrument.profile.*"]["members"]

    status, setup = client.put("/api/series", {"held": ["instrument.profile.*"]})
    assert status == 200, setup
    assert [g["glob"] for g in setup["refined"] if g["held"]] == ["instrument.profile.*"]
    for bad in (["pattern.0.instrument.zero_shift"], "instrument.zero_shift", [""]):
        status, payload = client.put("/api/series", {"held": bad})
        assert status == 400 and payload["error"]["where"] == ["held"], payload
    # the validator's own sentence, without pydantic's wrapper
    message = client.put("/api/series", {"held": ["pattern.0.instrument.zero_shift"]})[1]
    assert message["error"]["message"].startswith("'pattern.0.instrument.zero_shift' starts"), message
    assert client.get("/api/series")[1]["settings"]["held"] == ["instrument.profile.*"]
    # a wider glob a client sent holds a group too, and the row says so
    setup = client.put("/api/series", {"held": ["instrument.*"]})[1]
    assert [g["glob"] for g in setup["refined"] if g["held"]] == [
        "instrument.background.*", "instrument.zero_shift", "instrument.profile.*"]
    assert client.put("/api/series", {"held": ["instrument.profile.*"]})[0] == 200

    # a plan that frees no instrument path lists no instrument group to hold
    assert client.put("/api/plan", {"plan": {"stages": [
        {"name": "s", "turn_on": ["phases.*.scale"]}]}})[0] == 200
    assert [g["glob"] for g in client.get("/api/series")[1]["refined"]] == ["phases.0.scale"]

    # a held glob no parameter answers is named as the one the run drops
    assert client.put("/api/series", {"held": ["instrument.profile.*",
                                               "phases.1.cell.*"]})[0] == 200
    assert client.get("/api/series")[1]["held_unmatched"] == ["phases.1.cell.*"]


def test_a_staged_file_is_read_once(blank, tmp_path, pattern_file, series_files, monkeypatch):
    """Its bytes never change, so the upload's preview, the list, the checks,
    the graphs and the run all take one read. At 300 files the list took 19 s
    to accept and the graph of them all 13 s more (WP-2243)."""
    from rietx.io import readers

    session, _client = blank
    _open(session, tmp_path / "once.rex", pattern_file)
    calls = []
    real = readers.read_pattern
    monkeypatch.setattr(readers, "read_pattern",
                        lambda path, **kw: calls.append(str(path)) or real(path, **kw))
    staged = [session.upload("pattern", data=f.read_bytes(), filename=f.name) for f in series_files]
    session.series_put({"patterns": [{"upload": u["upload"]} for u in staged]})
    for i in range(len(staged)):
        session.series_pattern_curves(i, "staged")
    session.series_put({"direction": "both"})
    assert len(calls) == len(staged)


def test_a_series_of_one_pattern_is_refused_as_a_fit(blank, tmp_path,
                                                      pattern_file, state_dir):
    """One pattern is a fit, and every fence a series has needs a neighbour."""
    session, client = blank
    _open(session, tmp_path / "one.rex", pattern_file)
    status, staged = client.upload("pattern", pattern_file.read_bytes(),
                                   filename=pattern_file.name)
    assert status == 200, staged
    assert client.put("/api/series",
                      {"patterns": [{"upload": staged["upload"]}]})[0] == 200
    status, payload = client.post("/api/series/run")
    assert status == 409, payload
    assert payload["error"]["code"] == "NO_SERIES"
    assert "at least two patterns" in payload["error"]["message"]
    # …and so is a first fit, which only ever starts one
    status, payload = client.post("/api/run", {"kind": "series_first"})
    assert status == 409 and payload["error"]["code"] == "NO_SERIES", payload


def test_a_first_fit_seeds_the_series_from_its_result(blank, tmp_path,
                                                      series_files, state_dir):
    """WP-2243 task 9: the walk's first pattern fitted alone, under the
    project's plan, without moving the project; the series then starts from
    its refined models, until the walk starts elsewhere or the model moves."""
    session, client = blank
    project = _open(session, tmp_path / "first.rex", series_files[0])
    head = project.refinement._head_id
    tokens = []
    for path in series_files:
        status, staged = client.upload("pattern", path.read_bytes(),
                                       filename=path.name)
        assert status == 200, staged
        tokens.append(staged["upload"])
    assert client.put("/api/series", {
        "patterns": [{"upload": t, "x": 300.0 + 100 * i, "label": f"T{300 + 100 * i}"}
                     for i, t in enumerate(tokens)]})[0] == 200

    first = client.get("/api/series")[1]["first_fit"]
    # the project's own pattern is the ramp's first, so Refinement fits it
    assert first["at"] == 0 and first["own"] is True and first["fit"] is None
    assert first["phases"] == [ph.name for ph in project.refinement.structure.phases]
    assert first["intensities"] == ["structure"] * len(first["phases"])

    status, run = client.post("/api/run", {"kind": "series_first", "plan": SERIES_PLAN})
    assert status == 200 and run["run"]["kind"] == "series_first", run
    assert run["run"]["name"] == "T300"
    state = _wait_idle(client)
    assert state["run"]["status"] == "converged", state
    # the node is in the member's own tree, not the project's
    assert state["run"]["node_id"] is None
    assert project.refinement._head_id == head
    fit = client.get("/api/series")[1]["first_fit"]["fit"]
    held = session._series_first["result"]
    assert fit["label"] == "T300" and fit["stale"] is None
    assert fit["rwp"] == held.statistics.rwp
    assert fit["iterations"] == sum(s.n_iterations for s in held.stages) > 0
    # the Pattern graph draws the staged first pattern with this fit
    drawn = _packed(client, "/api/series/curves?pattern=0&of=staged")
    assert drawn.header["fitted"] is True and drawn.header["first_fit"] is True
    assert "y_calc" not in _packed(client, "/api/series/curves?pattern=1&of=staged").arrays

    # the series starts from the first fit's refined models
    status, _ = client.post("/api/series/run", {"plan": SERIES_PLAN})
    assert status == 200
    assert _wait_idle(client)["run"]["status"] == "completed"
    assert client.get("/api/series/result")[1]["first_fit"] is True
    runner = session._series_run["runner"]
    assert (runner.structure.phases[0].cell.a.value
            == session._series_first["refinement"].structure.phases[0].cell.a.value
            != project.refinement.structure.phases[0].cell.a.value)

    # the walk now starts at the last pattern: the fit is of another one
    assert client.put("/api/series", {"direction": "backward"})[0] == 200
    first = client.get("/api/series")[1]["first_fit"]
    assert first["at"] == 2 and first["own"] is False
    assert first["fit"]["stale"] == "pattern"
    status, _ = client.post("/api/series/run", {"plan": SERIES_PLAN})
    assert _wait_idle(client)["run"]["status"] == "completed"
    assert client.get("/api/series/result")[1]["first_fit"] is False
    # nor is its curve drawn at the place it no longer starts
    assert "first_fit" not in _packed(
        client, "/api/series/curves?pattern=0&of=staged").header

    # back at the first pattern, a fit the chain would reject seeds nothing
    assert client.put("/api/series", {"direction": "forward"})[0] == 200
    assert client.get("/api/series")[1]["first_fit"]["fit"]["stale"] is None
    kept = session._series_first["result"]
    session._series_first["result"] = kept.model_copy(update={"status": "diverged"})
    assert client.get("/api/series")[1]["first_fit"]["fit"]["stale"] == "rejected"
    session._series_first["result"] = kept

    # a settings change moves no history head, and stales it all the same
    assert client.post("/api/project", {"excluded_regions": [[8.0, 8.5]]})[0] == 200
    assert client.get("/api/series")[1]["first_fit"]["fit"]["stale"] == "settings"
    assert client.post("/api/project", {"excluded_regions": []})[0] == 200
    assert client.get("/api/series")[1]["first_fit"]["fit"]["stale"] is None

    # and an edit to the model stales it too
    a = project.refinement.structure.phases[0].cell.a.value
    assert client.patch("/api/params", {"values": {"phases.0.cell.a": a + 1e-3}})[0] == 200
    assert client.get("/api/series")[1]["first_fit"]["fit"]["stale"] == "model"


def test_deleting_an_atom_says_which_ties_and_restraints_went_with_it(
        blank, tmp_path, pattern_file):
    """The answer carries the library's sentences, one for the tie and one for
    the restraint; both reached the server's stderr alone."""
    import warnings

    session, client = blank
    project = _open(session, tmp_path / "gone.rex", pattern_file)
    keep, lost = (a.label for a in project.refinement.structure.phases[0].atoms)
    path = f"phases.0.atoms.{lost}.biso"
    status, payload = client.patch("/api/params", {
        "restraints": {path: {"target": 0.5, "sigma": 0.1}},
        "ties": {f"phases.0.atoms.{keep}.biso": f"= {path}"}})
    assert status == 200, payload
    structure = client.get("/api/structure")[1]["structure"]
    del structure["phases"][0]["atoms"][1]
    with warnings.catch_warnings():
        warnings.simplefilter("error")   # nothing leaks past the answer
        status, payload = client.patch("/api/structure", {"structure": structure})
    assert status == 200, payload
    said = " ".join(payload["warnings"])
    assert "restraint" in said and "the tie phases.0.atoms." in said, said


def test_every_route_that_edits_the_model_answers_with_what_it_warned(
        blank, tmp_path, pattern_file, monkeypatch):
    """Each verb is made to warn, so a route that lost the sentence shows here
    whichever edit would have raised one."""
    import warnings

    from rietx.refine import Refinement

    session, client = blank
    project = _open(session, tmp_path / "every.rex", pattern_file)
    root = project.refinement._head_id
    said = []

    def warns(name):
        verb = getattr(Refinement, name)

        def wrapped(self, *args, **kw):
            said.append(name)
            warnings.warn("a sentence of the library's", UserWarning, stacklevel=2)
            return verb(self, *args, **kw)
        monkeypatch.setattr(Refinement, name, wrapped)

    for name in ("edit", "set_values", "set_vary", "_move_to"):
        warns(name)
    model = client.get("/api/structure")[1]["structure"]
    atom = "phases.0.atoms." + model["phases"][0]["atoms"][0]["label"]
    text = client.get("/api/textdoc")[1]["text"]
    typed = re.sub(r"(?m)^(\s*zero_shift\s+(?:@\s+)?)\S+", r"\g<1>0.0125", text)
    assert typed != text
    requests = [
        ("PATCH", "/api/params", {"values": {"phases.0.scale": 1.5}}),
        ("PUT", "/api/textdoc", {"text": typed}),
        ("PATCH", "/api/structure", {"structure": model}),
        ("POST", "/api/structure/aniso", {"path": atom, "on": True}),
        ("POST", "/api/structure/feature", {"phase": 0, "feature": "primary_extinction"}),
        ("PATCH", "/api/instrument",
         {"instrument": client.get("/api/instrument")[1]["instrument"]}),
        ("POST", "/api/instrument/feature", {"feature": "peak", "two_theta": 9.0}),
        ("POST", "/api/structure/method", {"phase": 0, "method": "pawley"}),
        ("POST", "/api/structure/symmetry", {"phase": 0, "space_group": "P 1"}),
        ("POST", "/api/structure/position",
         {"atom": "phases.0.atoms." + model["phases"][0]["atoms"][1]["label"],
          "xyz": [0.21, 0.5, 0.5]}),
        ("POST", "/api/history/checkout", {"node_id": root}),
        ("POST", "/api/history/branch", {"node_id": root, "name": "again"}),
    ]
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        for method, path, body in requests:
            said.clear()
            status, payload = client.request(method, path, body)
            assert status == 200, (path, payload)
            assert said, f"{path} called no verb"
            assert payload.get("warnings") == ["a sentence of the library's"], path


@pytest.mark.parametrize("ends", ["stopped", "failed"])
def test_a_run_that_ended_early_draws_the_stages_it_kept(blank, tmp_path, pattern_file,
                                                         monkeypatch, ends):
    """The head stands at a finished stage and the answer stayed the one before
    the run: none, or an older step's curve."""
    session, client = blank
    project = _open(session, tmp_path / "early.rex", pattern_file)
    ref = project.refinement
    record = type(ref)._record

    def record_then_end(self, *args, **kw):
        out = record(self, *args, **kw)
        if len(self.history.nodes) == nodes + 2:
            if ends == "failed":
                raise RuntimeError("the third stage broke")
            session._cancel.cancel()
        return out

    monkeypatch.setattr(type(ref), "_record", record_then_end)
    for earlier in (False, True):
        # once with no answer on hand, once with an older step's
        root = project.history.root.id
        if earlier:
            assert client.post("/api/history/checkout", {"node_id": root})[0] == 200
            assert client.get("/api/result")[1]["result"]["node_id"] == root
        nodes = len(project.history.nodes)
        client.post("/api/run", {"kind": "fit"})
        state = _wait_idle(client)
        assert state["run"]["status"] == {"stopped": "cancelled"}.get(ends, ends)
        head = ref._head_id
        assert head != root and len(project.history.nodes) > nodes
        status, payload = client.get("/api/result")
        assert status == 200, payload
        assert (payload["result"]["node_id"], payload["result"]["fitted"]) == (head, True)
        assert payload["result"]["statistics"]["rwp"] == pytest.approx(
            project.history[head].metrics.statistics.rwp, abs=1e-6)


def test_every_call_the_text_tab_answers_with_is_python(blank, tmp_path, pattern_file):
    """`p.doc.plan = rx.PlanSpec(…6 stage(s))` was prose; the call now gives
    the plan, a preset by its name and an edited one whole."""
    import ast

    session, client = blank
    project = _open(session, tmp_path / "calls.rex", pattern_file)

    def put(old: str, new: str) -> list[str]:
        text = client.get("/api/textdoc")[1]["text"]
        typed = re.sub(old, new, text, count=1, flags=re.M)
        assert typed != text, old
        status, out = client.put("/api/textdoc", {"text": typed})
        assert status == 200, out
        for call in out["applied"]:
            ast.parse(call)
        return out["applied"]

    assert put(r"^(\s*zero_shift\s+)(?:@\s+)?\S+", r"\1@ 0.0125")
    for old, new in ((r"^plan \w+", "plan profile_only"),     # a preset, by its name
                     (r"^closing \w+", "closing none")):   # one edited
        [call] = [c for c in put(old, new) if c.startswith("p.doc.plan = ")]
        given = eval(call.removeprefix("p.doc.plan = "), {"rx": rx})  # noqa: S307
        assert given == project.doc.plan


def test_a_run_whose_curve_cannot_be_drawn_still_ends(blank, tmp_path, pattern_file, monkeypatch):
    """What broke the run can break the redraw after it, and a worker that died
    there would leave the window running for good."""
    session, client = blank
    project = _open(session, tmp_path / "broken.rex", pattern_file)

    def broken(*args, **kw):
        raise ZeroDivisionError("both")

    monkeypatch.setattr(type(project.refinement), "fit", broken)
    monkeypatch.setattr(type(project.refinement), "_recompute_answer", broken)
    client.post("/api/run", {"kind": "fit"})
    assert _wait_idle(client, timeout=20)["run"]["status"] == "failed"


def test_an_edit_after_a_fit_says_the_fit_is_behind_it(blank, tmp_path, pattern_file,
                                                        monkeypatch):
    """It said that no fit had been run in this session, right after one."""
    session, client = blank
    project = _open(session, tmp_path / "edited.rex", pattern_file)
    first = client.get("/api/result")[1]["error"]
    assert (first["code"], first["message"]) == (
        "NO_RESULT", "no fit has been run up to this step. Run one first")
    client.post("/api/run", {"kind": "stage", "stage": {
        "name": "scale", "turn_on": ["phases.*.scale"], "max_iter": 5}})
    _wait_idle(client)
    fit = project.refinement._head_id
    assert client.patch("/api/params", {"values": {"instrument.zero_shift": 0.01}})[0] == 200
    for ask in (lambda: client.get("/api/result"), lambda: client.get("/api/report"),
                lambda: client.post("/api/export/cif", {})):
        status, refused = ask()
        assert (status, refused["error"]["code"]) == (409, "NO_RESULT")
        assert refused["error"]["message"] == (
            f"the model was edited after the last fit, step {fit}. Run a fit, "
            f"or go back to step {fit} in the history")
    # opened again at the fit's own step, whose curve cannot be drawn again
    assert client.post("/api/history/checkout", {"node_id": fit})[0] == 200

    def broken(self, data, **how):
        raise ValueError("no model")

    monkeypatch.setattr(rx.Refinement, "_drawn_answer", broken)
    assert client.post("/api/project/open", {"path": str(project.path)})[0] == 200
    said = client.get("/api/result")[1]["error"]["message"]
    assert said.startswith(f"the curve of step {fit}'s fit is not on hand")


def test_a_glob_that_matches_nothing_reaches_the_console_once(blank, tmp_path,
                                                             pattern_file):
    """WP-2303's GUI channel: ``PATCH /api/params`` returns what the verbs
    warned on the real run, never the rehearsal's copy, so a sentence comes
    back once.  A pattern that matched rows and changed none, such as a hold
    repeated, stays silent, as the verb does.  The verbs' other sentences
    reach the answer through the same field, and nothing reaches stderr."""
    import warnings

    session, client = blank
    _open(session, tmp_path / "said.rex", pattern_file)
    with warnings.catch_warnings():
        warnings.simplefilter("error")   # nothing leaks past the answer
        status, payload = client.patch("/api/params", {
            "hold": {"phases.0.cel.*": True, "instrument.profile.w": True}})
        assert status == 200, payload
        assert payload["changed"]["hold"] == {"phases.0.cel.*": [],
                                              "instrument.profile.w": ["instrument.profile.w"]}
        [said] = payload["warnings"]
        assert said.startswith("hold held nothing for 'phases.0.cel.*'")
        # the same request again: the glob still matches nothing, and says so
        # again, which python's once-per-line filter would have swallowed
        status, payload = client.patch("/api/params", {"hold": {"phases.0.cel.*": True}})
        assert status == 200 and payload["warnings"] == [said]
        # matched, changed nothing: silent
        status, payload = client.patch("/api/params", {"hold": {"instrument.profile.*": True}})
        assert status == 200 and payload["warnings"] == []
        status, payload = client.patch("/api/params", {"hold": {"instrument.profile.*": True}})
        assert status == 200 and payload["changed"]["hold"]["instrument.profile.*"] == []
        assert payload["warnings"] == []
        # a pattern with brackets is told why, in the verb's words
        status, payload = client.patch("/api/params", {"vary": {"phases[0].cell.*": True}})
        assert status == 200
        assert "Written with dots, the pattern is 'phases.0.cell.*'." in payload["warnings"][0]
        # a values-only edit answers an empty list, never an absent key
        status, payload = client.patch("/api/params", {"values": {}})
        assert status == 200 and payload["warnings"] == []


def test_a_carry_glob_that_matches_nothing_is_said_when_it_is_set(blank, tmp_path,
                                                                  pattern_file):
    """WP-2303's GUI channel for a series: ``PUT /api/series`` judges a sent
    ``carry`` against the working model in the run's own words, since the run
    warns only on the server's stderr.  The default carries everything and is
    silent; a PUT that does not send ``carry`` says nothing about it."""
    session, client = blank
    _open(session, tmp_path / "carry.rex", pattern_file)
    status, setup = client.put("/api/series", {"carry": ["phases.0.cel.*", "instrument.*"]})
    assert status == 200, setup
    [said] = setup["warnings"]
    assert said.startswith("carry moved nothing for 'phases.0.cel.*'")
    # kept as sent, as the call keeps it
    assert setup["settings"]["carry"] == ["phases.0.cel.*", "instrument.*"]
    status, setup = client.put("/api/series", {"refit": setup["settings"]["refit"]})
    assert status == 200 and setup["warnings"] == []
    status, setup = client.put("/api/series", {"carry": ["*"]})
    assert status == 200 and setup["warnings"] == []
    # a literal the model lacks gets the nearest path, as the raising verbs give it
    status, setup = client.put("/api/series", {"carry": ["phases.0.cell.aa"]})
    assert status == 200 and "phases.0.cell.a" in setup["warnings"][0]


def test_the_series_refuses_a_setting_the_chain_would(blank, tmp_path,
                                                       pattern_file, state_dir):
    """Same words, because ``REFIT_MODES``/``DIRECTIONS`` are one list."""
    session, client = blank
    _open(session, tmp_path / "settings.rex", pattern_file)
    # …and the refusal names the *field*, because a form highlights what to
    # retype: a bad `refit` reported as `patterns` sends the user to the wrong
    # control
    for body, where in (({"refit": "staged"}, "refit"),
                        ({"direction": "sideways"}, "direction"),
                        ({"carry": []}, "carry"),
                        ({"patterns": [{"x": 3}]}, "patterns.0.upload"),
                        ({"patterns": "nope"}, "patterns")):
        status, payload = client.put("/api/series", body)
        assert status == 400, (body, payload)
        assert payload["error"]["where"] == [where], body
    # an unknown key names itself and says where the setting really lives
    status, payload = client.put("/api/series", {"mode": "lebail"})
    assert status == 400 and payload["error"]["where"] == ["mode"]
    assert "the project's" in payload["error"]["message"]
    # …and an upload token that was never staged is the store's own refusal
    status, payload = client.put("/api/series", {"patterns": [{"upload": "nope"}]})
    assert status == 404, payload
    assert payload["error"]["message"] == "This file is no longer loaded. Choose it again."
    assert "no staged upload" in payload["error"]["details"][0]["said"]


def test_a_staged_series_is_described_by_reading_it(blank, tmp_path,
                                                     series_files, state_dir):
    """Every file is read at PUT time — WP-1014's two-phase property, N files.

    And the labels a repeat produces are the ones the *run* will use: the server
    disambiguates by position, so a panel showing what it typed would be showing
    a name that names nothing.
    """
    session, client = blank
    _open(session, tmp_path / "described.rex", series_files[0])
    tokens = []
    for path in series_files[:2]:
        tokens.append(client.upload("pattern", path.read_bytes(),
                                    filename=path.name)[1]["upload"])
    status, setup = client.put("/api/series", {
        "patterns": [{"upload": t, "label": "ramp"} for t in tokens]})
    assert status == 200, setup
    assert [m["label"] for m in setup["patterns"]] == ["ramp", "ramp_1"]
    first = setup["patterns"][0]
    assert first["reader"] == "xy" and first["n_points"] == 4200
    assert first["has_sigma"] is True and not setup["sigma_mixed"]
    assert not setup["has_x"]           # no coordinate: the index is the axis

    # the same files with one esd column withheld → a mixed-weighting series,
    # which is a correctness property invisible once the files are read
    no_sigma = _write_xye(tmp_path / "bare.xye",
                          rx.read_pattern(str(series_files[1])),
                          with_sigma=False)
    tokens.append(client.upload("pattern", no_sigma.read_bytes(),
                                filename=no_sigma.name)[1]["upload"])
    status, setup = client.put("/api/series", {
        "patterns": [{"upload": t} for t in tokens]})
    assert status == 200 and setup["sigma_mixed"] is True


def test_the_staged_members_are_checked_against_each_other(blank, tmp_path,
                                                          series_files, state_dir):
    """WP-2243 task 11: a check before the run, reporting and refusing nothing.

    Three files of one scan agree.  A fourth read on every other channel is
    a coarser step, and a fifth cut short covers less 2θ; each is named by its
    place, and the range line carries the 2θ every member covers.  The
    project's limits and excluded regions ride beside the protocol, since
    every member is fitted under them.
    """
    session, client = blank
    _open(session, tmp_path / "checked.rex", series_files[0])

    def stage(paths):
        tokens = [client.upload("pattern", p.read_bytes(), filename=p.name)[1]["upload"]
                  for p in paths]
        status, setup = client.put("/api/series", {"patterns": [{"upload": t} for t in tokens]})
        assert status == 200, setup
        return setup

    setup = stage(series_files[:3])
    assert setup["agreement"] == {"differs": [], "common_range": pytest.approx(
        [min(rx.read_pattern(str(series_files[0])).two_theta),
         max(rx.read_pattern(str(series_files[0])).two_theta)]), "unusable": []}
    assert setup["protocol"]["limits"] is None
    assert setup["protocol"]["excluded_regions"] == []

    whole = rx.read_pattern(str(series_files[1]))
    coarse = _write_xye(tmp_path / "coarse.xye", whole.model_copy(update={
        "two_theta": whole.two_theta[::2], "intensity": whole.intensity[::2],
        "sigma": None}))
    short = _write_xye(tmp_path / "short.xye", whole.model_copy(update={
        "two_theta": whole.two_theta[:3000], "intensity": whole.intensity[:3000],
        "sigma": None}))
    setup = stage([*series_files[:3], coarse, short])
    differs = {d["what"]: d["values"] for d in setup["agreement"]["differs"]}
    assert set(differs) == {"range", "step"}
    assert [g["patterns"] for g in differs["step"]] == [[0, 1, 2, 4], [3]]
    # every other channel ends one channel short too
    assert [g["patterns"] for g in differs["range"]] == [[0, 1, 2], [3], [4]]
    lo, hi = setup["agreement"]["common_range"]
    assert hi == pytest.approx(whole.two_theta[2999]) and lo == pytest.approx(whole.two_theta[0])
    assert setup["agreement"]["unusable"] == []


def test_a_member_with_nothing_to_fit_is_named_before_the_run(blank, tmp_path,
                                                              series_files, state_dir):
    """WP-2243 Q7: a member no fit can use is named before the run.

    Measured 2026-12-03: such a member fails on every rung the chain tries,
    the all-zero one with a bare ``ZeroDivisionError``, and the run says so
    only after it ends.  A member read past the 2θ the project fits, inside
    the project's excluded region, has no channel left; one reading zero
    counts has no signal in the channels it keeps.  Which channels a run fits
    is ``project.fitted_mask``'s, so moving the region frees the first.
    """
    session, client = blank
    _open(session, tmp_path / "empty.rex", series_files[0])
    whole = rx.read_pattern(str(series_files[1]))
    shifted = _write_xye(tmp_path / "shifted.xye", whole.model_copy(update={
        "two_theta": [t + 40.0 for t in whole.two_theta], "sigma": None}))
    zero = _write_xye(tmp_path / "zero.xye", whole.model_copy(update={
        "intensity": [0.0] * len(whole.intensity), "sigma": None}), with_sigma=False)
    assert client.post("/api/project", {"excluded_regions": [[40.0, 70.0]]})[0] == 200
    tokens = [client.upload("pattern", p.read_bytes(), filename=p.name)[1]["upload"]
              for p in (series_files[0], shifted, series_files[2], zero)]
    status, setup = client.put("/api/series", {"patterns": [{"upload": t} for t in tokens]})
    assert status == 200, setup
    assert setup["agreement"]["unusable"] == [{"pattern": 1, "why": "range"},
                                              {"pattern": 3, "why": "counts"}]

    assert client.post("/api/project", {"excluded_regions": []})[0] == 200
    status, setup = client.get("/api/series")
    assert setup["agreement"]["unusable"] == [{"pattern": 3, "why": "counts"}]

    # a few channels are not enough: compile_model fits no fewer than 10
    short = _write_xye(tmp_path / "short.xye", whole.model_copy(update={
        "two_theta": list(whole.two_theta[:5]), "intensity": list(whole.intensity[:5]),
        "sigma": None}))
    tokens.append(client.upload("pattern", short.read_bytes(), filename=short.name)[1]["upload"])
    status, setup = client.put("/api/series", {"patterns": [{"upload": t} for t in tokens]})
    assert status == 200, setup
    assert setup["agreement"]["unusable"] == [{"pattern": 3, "why": "counts"},
                                              {"pattern": 4, "why": "range"}]


def test_a_new_file_takes_its_coordinate_from_its_header(blank, tmp_path,
                                                         series_files, state_dir):
    """Round 12's call 14, built by WP-2243 task 11: a file whose reader found
    a temperature (``metadata["temperature_k"]``) arrives with it as its
    coordinate, and an axis still called ``index`` is named for it.  A value
    the person typed, or cleared, is never overwritten by a later PUT."""
    session, client = blank
    _open(session, tmp_path / "header.rex", series_files[0])
    tokens = []
    for i, path in enumerate(series_files[:2]):
        data = rx.read_pattern(str(path))
        rows = [f"{t!r} {y!r}" for t, y in zip(data.two_theta, data.intensity, strict=True)]
        dat = tmp_path / f"d1b{i}.dat"
        dat.write_text("\n".join(["XYDATA", "TITLE synthetic", "COND: neutrons",
                                  f"FILE: {dat.name}", f"TEMP {4.25 + 100 * i}",
                                  "INTER 1.0 1.0 0 0", *rows]) + "\n", encoding="utf-8")
        tokens.append(client.upload("pattern", dat.read_bytes(), filename=dat.name)[1]["upload"])
    status, setup = client.put("/api/series", {"patterns": [{"upload": t} for t in tokens]})
    assert status == 200, setup
    assert [m["x"] for m in setup["patterns"]] == [4.25, 104.25]
    assert setup["settings"]["x_label"] == "Temperature (K)"

    # the person clears one and renames the axis: a later PUT keeps both
    body = {"patterns": [{"upload": tokens[0], "x": 4.25}, {"upload": tokens[1]}],
            "x_label": "T"}
    setup = client.put("/api/series", body)[1]
    assert [m["x"] for m in setup["patterns"]] == [4.25, None]
    assert setup["settings"]["x_label"] == "T"
    assert setup["header_withheld"] is None


def _temp_files(client, tmp_path, source, temps, tag) -> list[str]:
    """Upload one XYDATA copy of ``source`` per header temperature."""
    data = rx.read_pattern(str(source))
    rows = [f"{t!r} {y!r}" for t, y in zip(data.two_theta, data.intensity, strict=True)]
    tokens = []
    for i, temp in enumerate(temps):
        dat = tmp_path / f"{tag}{i}.dat"
        dat.write_text("\n".join(["XYDATA", "TITLE synthetic", "COND: neutrons",
                                  f"FILE: {dat.name}", f"TEMP {temp}",
                                  "INTER 1.0 1.0 0 0", *rows]) + "\n", encoding="utf-8")
        tokens.append(client.upload("pattern", dat.read_bytes(), filename=dat.name)[1]["upload"])
    return tokens


def test_a_header_stating_one_value_for_every_file_fills_no_coordinate(
        blank, tmp_path, series_files, state_dir):
    """WP-2243 Q11, settled by Claude under GSAS-II practice (B): a header
    coordinate fills only where the staged files' headers differ, GSAS-II's
    test for showing a sample parameter (``GetSampleParms``).  An isothermal
    series whose controller states one setpoint keeps the pattern number as
    its axis, and the setup says why.  A later file at another value makes
    the headers differ, and every file then takes its own."""
    session, client = blank
    _open(session, tmp_path / "iso.rex", series_files[0])
    tokens = _temp_files(client, tmp_path, series_files[0], [573.0, 573.0, 573.0], "iso")
    setup = client.put("/api/series", {"patterns": [{"upload": t} for t in tokens]})[1]
    assert [m["x"] for m in setup["patterns"]] == [None, None, None]
    assert setup["settings"]["x_label"] == "index"
    assert setup["header_withheld"] == {"axis": "Temperature (K)", "value": 573.0, "files": 3,
                                        "rows": [1, 2, 3], "staged": 3}
    assert client.get("/api/series")[1]["header_withheld"]["files"] == 3
    # an axis named for another quantity: the note no longer gives the reason
    assert client.put("/api/series", {"x_label": "Cell voltage (V)"})[1]["header_withheld"] is None
    assert client.put("/api/series", {"x_label": "index"})[1]["header_withheld"]["files"] == 3

    # a value typed over a withheld file is the person's: the note drops it
    typed = [{"upload": t, "x": 10.0 if i == 1 else None} for i, t in enumerate(tokens)]
    setup = client.put("/api/series", {"patterns": typed})[1]
    assert setup["header_withheld"]["rows"] == [1, 3]
    setup = client.put("/api/series", {"patterns": [{"upload": t} for t in tokens]})[1]
    assert setup["patterns"][1]["x"] is None

    # a file at another temperature: the headers now differ, so the withheld
    # files fill; the one the person typed over and cleared stays cleared
    tokens += _temp_files(client, tmp_path, series_files[0], [600.0], "hot")
    setup = client.put("/api/series", {"patterns": [{"upload": t} for t in tokens]})[1]
    assert [m["x"] for m in setup["patterns"]] == [573.0, None, 573.0, 600.0]
    assert setup["settings"]["x_label"] == "Temperature (K)"
    assert setup["header_withheld"] is None

    # the axis already runs along temperature: a file added at a value the
    # others share still takes it, or the series would fall back to numbers
    kept = [{"upload": t, "x": 573.0} for t in tokens[:3]]
    late = _temp_files(client, tmp_path, series_files[0], [573.0], "late")
    setup = client.put("/api/series", {"patterns": [*kept, {"upload": late[0]}]})[1]
    assert [m["x"] for m in setup["patterns"]] == [573.0] * 4
    assert setup["settings"]["x_label"] == "Temperature (K)"

    # an axis named for another quantity takes no header value
    tokens = _temp_files(client, tmp_path, series_files[0], [300.0, 310.0], "volt")
    setup = client.put("/api/series", {"patterns": [{"upload": t} for t in tokens],
                                       "x_label": "Cell voltage (V)"})[1]
    assert [m["x"] for m in setup["patterns"]] == [None, None]
    assert setup["settings"]["x_label"] == "Cell voltage (V)"

    # readings that jitter differ by GSAS-II's test, so they fill
    tokens = _temp_files(client, tmp_path, series_files[0], [572.9, 573.1], "jit")
    setup = client.put("/api/series", {"patterns": [{"upload": t} for t in tokens],
                                       "x_label": "index"})[1]
    assert [m["x"] for m in setup["patterns"]] == [572.9, 573.1]


def test_the_header_table_names_only_keys_a_reader_records():
    """Each header coordinate is a declared metadata key, named with a unit."""
    from rietx.gui.session import HEADER_COORDINATES
    from rietx.io.formats.base import METADATA_KEYS

    assert set(HEADER_COORDINATES) <= set(METADATA_KEYS)
    assert all(axis.endswith(")") and " (" in axis for axis in HEADER_COORDINATES.values())


def test_a_coordinate_is_all_or_nothing_and_the_axis_says_which(blank, tmp_path,
                                                                series_files,
                                                                state_dir):
    """An axis whose values are indices may not be labelled ``T``.

    ``SequentialRefinement.fit`` only renames the axis in the other direction (a
    given ``x`` promotes a default ``"index"`` to ``"x"``), so a user who typed a
    label and then cleared one temperature would get a trajectory whose x values
    mean something other than what the label says.
    """
    session, client = blank
    _open(session, tmp_path / "axis.rex", series_files[0])
    tokens = [client.upload("pattern", path.read_bytes(),
                            filename=path.name)[1]["upload"]
              for path in series_files[:2]]
    body = {"patterns": [{"upload": t, "x": 300.0 + 100 * i}
                         for i, t in enumerate(tokens)], "x_label": "T"}
    assert client.put("/api/series", body)[1]["has_x"] is True
    assert session._series.axis_label == "T"

    # clear one coordinate: the setting stands, the axis does not
    body["patterns"][1].pop("x")
    setup = client.put("/api/series", body)[1]
    assert setup["has_x"] is False
    assert setup["settings"]["x_label"] == "T"     # what the user typed, kept
    assert session._series.x is None
    assert session._series.axis_label == "index"   # what the run will be told


def test_a_series_runs_and_its_trajectories_are_the_series_result(series):
    """The payload's trajectories must be ``SeriesResult``'s, not a second copy."""
    session, client, _ = series
    status, payload = client.get("/api/series/result")
    assert status == 200, payload
    result = payload["result"]
    assert len(result["entries"]) == 3
    assert result["x_label"] == "T" and result["direction"] == "both"
    assert [e["label"] for e in result["entries"]] == ["T300", "T400", "T500"]
    assert [e["x"] for e in result["entries"]] == [300.0, 400.0, 500.0]

    # …and every trajectory is the library's own, path by path
    live = session._series_run["result"]
    served = {t["path"]: t for t in payload["trajectories"]}
    for path in live.paths(varied_only=False):
        traj = live.trajectory(path)
        assert served[path]["x"] == list(traj.x), path
        assert served[path]["value"] == list(traj.value), path
        assert served[path]["stderr"] == list(traj.stderr), path
        assert served[path]["labels"] == list(traj.labels), path
        assert served[path]["x_label"] == "T"
    # the ramp is in the answer rather than three copies of one fit
    cell = served["phases.0.cell.a"]
    assert cell["value"][0] < cell["value"][1] < cell["value"][2]
    assert payload["n_iterations"] == live.n_iterations
    assert payload["curves"] == [True, True, True]


def test_by_default_a_series_holds_nothing(series):
    """WP-2243 task 10: every group starts ticked, so the run passes no
    declaration and holds nothing, the series call's default (ruled
    2026-11-16).  ``test_an_unticked_group_is_held_on_every_pattern`` is the
    other side."""
    session, client, _ = series
    assert all(entry.held_values is None or not entry.held_values
               for entry in session._series_run["result"].entries)


def test_an_unticked_group_is_held_on_every_pattern(blank, tmp_path, series_files):
    """WP-2243 task 10: an unticked zero shift is declared held although the
    plan's stage frees it, and every pattern keeps the value the series
    started from."""
    session, client = blank
    _open(session, tmp_path / "held.rex", series_files[0])
    tokens = [client.upload("pattern", f.read_bytes(), filename=f.name)[1]["upload"]
              for f in series_files]
    assert client.put("/api/series", {
        "patterns": [{"upload": t, "x": 300.0 + 100 * i} for i, t in enumerate(tokens)],
        "held": ["instrument.zero_shift"]})[0] == 200
    status, run = client.post("/api/series/run", {"plan": SERIES_PLAN})
    assert status == 200, run
    _wait_idle(client)
    assert client.get("/api/run/state")[1]["run"]["status"] == "completed"
    zero = session.project.refinement.instrument.zero_shift.value
    for entry in session._series_run["result"].entries:
        assert entry.held_values == {"instrument.zero_shift": zero}, entry.label


def test_the_series_table_export_refuses_before_a_series(blank, tmp_path, pattern_file):
    """Save table… needs a series answer (WP-2243 task 12).

    Before one has completed the export refuses as the result route does.
    It writes no empty file.
    """
    session, client = blank
    _open(session, tmp_path / "noseries.rex", pattern_file)
    status, payload = client.post("/api/export/series_table", {})
    assert status == 409 and payload["error"]["code"] == "NO_SERIES_RESULT", payload
    assert not (session.project.exports_dir / "series.csv").exists()


def test_the_series_table_export_is_the_series_results_table(series):
    """The export writes ``SeriesResult.to_table`` and nothing of its own (WP-2243 task 12),
    over every curve the Results step plots: it held the refined parameters alone.

    The header and the row count are the library's own.
    """
    import csv

    from rietx.gui.series import shown_paths

    session, client, _ = series
    status, out = client.post("/api/export/series_table", {})
    assert status == 200, out
    assert out["name"] == "series.csv"
    with open(out["path"], newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    result = session._series_run["result"]
    shown = [t["path"] for t in client.get("/api/series/result")[1]["trajectories"]]
    assert shown == shown_paths(result)
    header, table = result.to_table(paths=shown)
    assert rows[0] == header
    # what the default table held keeps its place, and the rest follows it
    default = result.to_table()[0]
    assert header[:len(default)] == default
    assert header[len(default):] == ["qpa.LaB6", "qpa.LaB6_esd", "r_bragg.LaB6"]
    assert float(rows[1][header.index("qpa.LaB6")]) == 100.0
    assert len(rows) - 1 == len(table) == 3
    assert [r[1] for r in rows[1:]] == ["T300", "T400", "T500"]


def test_the_run_keeps_the_paths_its_fences_skipped(series):
    """The disagreement column is handed the fences' own list (WP-1333).

    Taken once from the models the run was handed and kept beside its result,
    so ``result_payload`` abstains exactly where the fences did.  The ramp's
    boron sits on a site with one DOF, so an empty set here is the wiring
    dropped, not a model without one.
    """
    from rietx.sequential import _relative_paths

    session, _, _ = series
    entry = session._series_run
    runner = entry["runner"]
    assert entry["relative"] == _relative_paths(runner.structure, runner.instrument)
    assert entry["relative"]


def test_the_backward_chain_travels_as_a_number_not_a_footnote(series):
    """``direction="both"`` ran, so every trajectory carries the other chain.

    The magnitude is read off ``SeriesResult.direction_gaps`` (WP-2003, C5),
    so a panel ranks by disagreement without recomputing it.  No path is
    called path-dependent, since the record holds no threshold.
    """
    session, client, _ = series
    payload = client.get("/api/series/result")[1]
    assert payload["has_backward"] is True
    assert "path_dependence_sigma" not in payload
    assert "path_dependent" not in payload
    largest: dict[str, float] = {}
    for g in session._series_run["result"].direction_gaps:
        if g.gap_esd is not None:
            largest[g.path] = max(largest.get(g.path, 0.0), abs(g.gap_esd))
    served = {t["path"]: t for t in payload["trajectories"]}
    backward = session._series_run["backward"]
    assert backward is not None
    for path, row in served.items():
        # a derived curve (a weight fraction, an agreement index) too: the
        # values are recorded, whether or not a gap between them has an esd
        assert row["backward"] == list(backward.resolve_trajectory(path).value), path
        assert row["backward_only"] == [], path
        # the served number is the record's, never this layer's arithmetic
        assert "path_dependent" not in row
        assert row["n_sigma"] == largest.get(path), path
    # one phase is 100 % by definition, so its fraction has no gap to measure
    assert served["qpa.LaB6"]["n_sigma"] is None
    assert "qpa.LaB6" not in {
        g.path for g in session._series_run["result"].direction_gaps}
    assert served["r_bragg.LaB6"]["n_sigma"] is None


def test_the_steps_travel_in_the_result_as_the_record_wrote_them(series):
    """``SeriesResult.steps`` reaches the panel whole and in the record's order.

    The panel lists them without a sort of its own (largest ``|size_esd|``
    first, the rows with no size last), so the order on the wire has to be the
    record's, and every row carries the pair of patterns it is between
    (WP-2003, C4).  A route that filtered or re-ordered them would make the
    panel's "largest first" a claim about this layer.
    """
    session, client, _ = series
    payload = client.get("/api/series/result")[1]
    served = payload["result"]["steps"]
    record = session._series_run["result"].steps
    assert record, "the ramp has three patterns, so it has steps"
    assert served == [s.model_dump(mode="json") for s in record]
    sizes = [abs(s["size_esd"]) if s["size_esd"] is not None else None for s in served]
    numbers = [v for v in sizes if v is not None]
    assert numbers == sorted(numbers, reverse=True)
    assert sizes[len(numbers):] == [None] * (len(sizes) - len(numbers))
    assert all(len(s["labels"]) == 2 and len(s["indices"]) == 2 for s in served)


def test_the_series_events_say_which_pattern_they_came_from(series):
    """Per-pattern telemetry on the one stream, and no new ``EventKind``.

    The series' progress is "pattern k of N" and it reaches the run record
    through the *existing* three fields, which is the same reuse an indexing run
    makes of ``stage_start``.
    """
    from rietx.history.events import EVENT_SCHEMA_VERSION

    session, client, _ = series
    events = client.get("/api/events?poll=1&since=0")[1]["events"]
    starts = [e for e in events if e["kind"] == "fit_start"]
    # three patterns each way: the backward pass is a second walk of the same
    # patterns, and `series_pass` is what distinguishes them from a restart
    assert len(starts) == 6
    assert [(e["data"]["series_index"], e["data"]["series_pass"]) for e in starts] == [
        (0, "forward"), (1, "forward"), (2, "forward"),
        (2, "backward"), (1, "backward"), (0, "backward")]
    assert {e["data"]["series_n"] for e in starts} == {3}
    assert [e["data"]["series_label"] for e in starts[:3]] == ["T300", "T400", "T500"]
    # every kind is one the closed vocabulary already had…
    assert {e["kind"] for e in events} <= {"fit_start", "stage_start", "eval",
                                            "stage_end", "fit_end"}
    # …so the schema version did not move for any of it
    assert {e["v"] for e in events} == {EVENT_SCHEMA_VERSION}
    # and the same stream landed in the log `rietx watch` tails -- in **one**
    # run directory for all six fits, which is what the attach-once stamp is
    # for: a recorder attached per pattern would have made six of them, and a
    # 60-pattern ramp sixty
    from rietx import runs

    (run,) = runs.discover(session.project.live_dir)
    logged = read_events(run.path / runs.EVENTS_FILE)
    assert sum(1 for e in logged if e.kind == "fit_start"
               and "series_index" in e.data) == 6

    # the run record read it as the chain's progress
    state = client.get("/api/run/state")[1]
    assert state["run"]["n_stages"] == 3
    assert state["run"]["completed_stages"] == ["T300", "T400", "T500"]


def test_the_progress_pill_names_the_pass_and_the_rung():
    """A pattern is fitted more than once by design, so the pill has to say why.

    Two of them on one counter: ``direction="both"`` walks every pattern again
    in reverse, and a rejected one climbs up to three rungs of the escalation
    ladder (WP-1051).  The rung is read off ``series_rung``, which rides on a
    **restart** only — so a pattern's first attempt is unsuffixed, the first
    pattern of a chain included, even though the rung it runs *is* the cold one.
    """
    from rietx.gui.session import _series_stage_name

    assert _series_stage_name({"series_label": "T300"}, 0) == "T300"
    assert _series_stage_name({"series_label": "T300",
                               "series_pass": "backward"}, 0) == "T300 (backward)"
    assert _series_stage_name(
        {"series_label": "T300", "series_rung": "warm_staged"},
        0) == "T300 (staged restart)"
    assert _series_stage_name(
        {"series_label": "T300", "series_rung": "cold", "series_cold": True},
        0) == "T300 (cold restart)"
    # no label at all: the index is the name, and nothing is claimed about rungs
    assert _series_stage_name({}, 2) == "2"


def test_a_le_bail_pass_resets_the_stage_ticks_and_names_itself(tmp_path):
    """The alternation repeats the plan, so pass 2 must not open fully ticked.

    Stage names repeat every pass; a list kept across passes showed every stage
    complete while the second pass was still running (WP-1323).  The cap rides
    on ``fit_start`` so the pill can say "pass 2 of 6".
    """
    from rietx.gui.session import _idle_run

    session = GuiSession(state_dir=tmp_path / "state")
    session._run = _idle_run()
    session._run["n_stages"] = 2

    def push(kind, **data):
        session._push({"kind": kind, "data": data})

    push("fit_start", lebail_pass=1, lebail_of=6)
    push("stage_start", stage="bkg", index=1, n_stages=2)
    push("stage_end", stage="bkg")
    push("stage_start", stage="cell", index=2, n_stages=2)
    push("stage_end", stage="cell")
    assert session._run["completed_stages"] == ["bkg", "cell"]
    assert session._run["lebail"] == {"pass": 1, "of": 6}

    push("fit_start", lebail_pass=2, lebail_of=6)
    assert session._run["completed_stages"] == []
    assert session._run["lebail"] == {"pass": 2, "of": 6}


def test_a_series_member_history_is_its_own_tree_and_read_only(series):
    """One tree per pattern, pinned to its data — so its nodes are not checkouts."""
    from rietx.gui.session import tree_payload

    session, client, _ = series
    status, payload = client.get("/api/series/history?index=2")
    assert status == 200, payload
    assert payload["label"] == "T500" and payload["checkout"] is False
    tree = session._series_run["runner"].trees_[2]
    assert payload["nodes"] == tree_payload(tree)["nodes"]
    # a different tree from the project's, which is the whole reason a node here
    # cannot be restored into it
    assert payload["tree_id"] != client.get("/api/history")[1]["tree_id"]
    # the chain is recorded on the root node's notes — that is what makes a
    # series navigable, since a tree cannot have a parent edge into another
    root = next(n for n in payload["nodes"] if not n["parents"])
    assert root["notes"]["series_label"] == "T500"
    assert root["notes"]["series_position"] == "2"
    assert root["notes"]["series_warm_start_node"]


def test_the_series_is_not_in_the_project_document(series):
    """``ProjectDoc.patterns`` stays length 1, and ``Project.open`` still refuses
    more — the series lives beside the project, not inside it."""
    session, client, _ = series
    doc = client.get("/api/project")[1]
    assert len(doc["doc"]["patterns"]) == 1
    assert doc["doc"]["patterns"][0]["filename"] == "ramp0.xye"
    # nothing about the series reached the document's ui keys either
    assert "series" not in json.dumps(doc["doc"])
    # and the project's own history is untouched by three chained fits
    assert doc["n_nodes"] == 1


def test_a_series_refused_for_a_tick_offers_only_what_a_series_has(series):
    """A series runs a plan and has no Together (WP-2341)."""
    session, client, _ = series
    assert client.patch("/api/params", {"vary": {"phases.0.atoms.La.occ": True}})[0] == 200
    for kind in ("series", "series_first"):
        status, reply = client.post("/api/run", {"kind": kind})
        assert status == 400 and reply["error"]["code"] == "PLAN_LEAVES_TICKED", reply
        said = reply["error"]["message"]
        assert "Add it to a stage, or untick it: phases.0.atoms.La.occ." in said and "Together" not in said


def test_a_series_run_holds_the_same_409_as_every_other(series, monkeypatch):
    """A mutating verb during a series is the one refusal, and the run machine is
    single-slot — a second run kind cannot start beside it."""
    session, _, _ = series
    session._state = "running"
    try:
        for verb, args in ((session.series_put, ({"carry": ["*"]},)),
                           (session.params_patch, ({"vary": {"*": False}},)),
                           (session.run, ({"kind": "series"},))):
            with pytest.raises(GuiError) as excinfo:
                verb(*args)
            assert excinfo.value.status == 409
            assert excinfo.value.code == "RUN_IN_FLIGHT"
    finally:
        session._state = "idle"


def _series_pair(forward_a, backward_a, esd=1e-4):
    """Two chains over one parameter, disagreeing by whatever is asked for.

    Built rather than fitted because the clean ramp above **agrees** — measured:
    every parameter's between-chain distance is under 5e-4 σ, which is the right
    answer for a series a warm start can legitimately walk, and it leaves the
    large-gap branch unexercised.  A hand-built pair is the only way to pin
    the served magnitude against a gap of known size.
    """
    from rietx.schemas.results import RefinedParameter, Statistics
    from rietx.schemas.sequential import SeriesEntry, SeriesResult

    def chain(values):
        return SeriesResult(x_label="T", direction="forward", entries=[
            SeriesEntry(index=i, label=f"T{300 + 100 * i}", x=300.0 + 100 * i,
                        statistics=Statistics(rwp=0.1, rp=0.08, rexp=0.09,
                                              chi2=1.0, gof=1.0, n_points=10,
                                              n_free_parameters=1),
                        parameters=[RefinedParameter(
                            path="phases.0.cell.a", value=v, stderr=esd,
                            vary=True)])
            for i, v in enumerate(values)])

    return chain(forward_a), chain(backward_a)


def _with_gaps(forward, backward, relative=frozenset()):
    """The forward chain as ``fit`` leaves it: carrying the record's gaps."""
    from rietx.sequential import _direction_gaps

    forward.direction_gaps, _ = _direction_gaps(forward, backward, relative)
    return forward


def test_the_served_disagreement_is_the_records_own_number():
    """``n_sigma`` is the path's largest ``DirectionGap.gap_esd``, unsigned.

    The server once recomputed it from the two chains, because a
    ``Diagnostic`` carried no magnitude (WP-1012's wall).  Since WP-2003 (C5)
    the record holds the gap per pattern, so the server reads it.
    """
    from rietx.gui import series as series_mod

    forward, backward = _series_pair([4.1560, 4.1580, 4.1600],
                                     [4.1560, 4.1580, 4.1607])
    forward = _with_gaps(forward, backward)
    top = max(forward.direction_gaps, key=lambda g: abs(g.gap_esd))

    row, = series_mod.trajectories(forward, backward)
    assert "path_dependent" not in row
    assert row["backward"] == [4.1560, 4.1580, 4.1607]
    # 0.0007 Å over √2·1e-4 σ ≈ 4.95
    assert row["n_sigma"] == pytest.approx(4.95, abs=0.01)
    assert row["n_sigma"] == abs(top.gap_esd)

    payload = series_mod.result_payload(forward, backward, running=False,
                                        curves=[True, True, True])
    assert "path_dependent" not in payload
    assert "path_dependence_sigma" not in payload


def test_the_gap_names_its_pattern_and_the_rung_each_chain_kept():
    """``gap_at`` is the largest gap's pattern and both chains' rungs.

    Where the rungs differ the gap measures the escalation ladder as well as
    the order, which only the record knows (``DirectionGap.forward_rung``), so
    the server hands it on and the panel says so.  It is ``None`` exactly where
    ``n_sigma`` is.
    """
    from rietx.gui import series as series_mod

    forward, backward = _series_pair([4.1560, 4.1580, 4.1600],
                                     [4.1560, 4.1580, 4.1607])
    forward.entries[2].rung = "cold"
    forward = _with_gaps(forward, backward)
    top = forward.direction_gaps[0]
    row, = series_mod.trajectories(forward, backward)
    assert row["gap_at"] == {"label": top.label, "index": 2,
                             "forward_rung": "cold", "backward_rung": "warm"}
    assert top.label == "T500"

    forward, backward = _series_pair([4.156, 4.158, 4.160],
                                     [4.156, 4.158, 4.171], esd=None)
    row, = series_mod.trajectories(_with_gaps(forward, backward), backward)
    assert row["n_sigma"] is None
    assert row["gap_at"] is None
    assert "discontinuous" not in row


def test_the_gap_is_served_when_one_chain_lacks_the_path_at_a_pattern():
    """One pattern without a value in one walk costs that point alone.

    The backward chain is missing the path at one pattern, so its trajectory
    is one point shorter.  Its other values sit on their own patterns, where
    the whole second walk was once withheld, and the largest gap is served.
    """
    from rietx.gui import series as series_mod

    forward, backward = _series_pair([4.1560, 4.1580, 4.1600],
                                     [4.1560, 4.1580, 4.1607])
    forward = _with_gaps(forward, backward)
    top = forward.direction_gaps[0]
    backward.entries[0].parameters = []
    row, = series_mod.trajectories(forward, backward)
    assert row["backward"] == [None, 4.158, 4.1607]
    assert row["backward_only"] == []
    assert row["n_sigma"] == abs(top.gap_esd)
    assert row["gap_at"]["label"] == "T500"

    # the other way round, and equal lengths over different patterns, which a
    # pairing by position would draw each on its neighbour
    forward.entries[2].parameters = []
    row, = series_mod.trajectories(forward, backward)
    assert (row["value"], row["backward"]) == ([4.156, 4.158], [None, 4.158])
    assert row["backward_only"] == [{"index": 2, "value": 4.1607}]


def _with_fraction(entries, fractions, esd=0.002, r_bragg=0.05):
    """``entries`` with a two-phase weight fraction and an R_Bragg on each."""
    from rietx.schemas.results import (
        PhaseAgreement,
        PhaseQuantity,
        QuantitativePhaseAnalysis,
    )

    for e, w in zip(entries, fractions, strict=True):
        e.qpa = QuantitativePhaseAnalysis(phases=[
            PhaseQuantity(name=name, scale=1.0, z=1.0, molar_mass=100.0, cell_mass=100.0, zmv=1.0,
                          cell_volume=70.0, weight_fraction=v, weight_fraction_stderr=esd)
            for name, v in (("LaB6", w), ("CaF2", 1.0 - w))])
        e.phase_agreement = [PhaseAgreement(name="LaB6", r_bragg=r_bragg, r_f=r_bragg)]


def test_a_derived_curve_carries_its_second_walk():
    """A weight fraction and an R_Bragg drew one walk of a series run both ways.

    A fraction has an esd, so its gap has a size in the record. An agreement
    index has none, so its two values travel and no size does.
    """
    from rietx.gui import series as series_mod

    forward, backward = _series_pair([4.156, 4.158, 4.160], [4.156, 4.158, 4.160])
    _with_fraction(forward.entries, [0.9, 0.5, 0.11])
    _with_fraction(backward.entries, [0.9, 0.5, 0.0], r_bragg=0.07)
    rows = {r["path"]: r for r in series_mod.trajectories(_with_gaps(forward, backward), backward)}
    assert rows["qpa.LaB6"]["backward"] == [90.0, 50.0, 0.0]
    # 11 points of percent over √2 · 0.2
    assert rows["qpa.LaB6"]["n_sigma"] == pytest.approx(11 / (0.2 * 2 ** 0.5))
    assert rows["qpa.LaB6"]["gap_at"]["label"] == "T500"
    assert rows["r_bragg.LaB6"]["backward"] == [0.07] * 3
    assert rows["r_bragg.LaB6"]["n_sigma"] is None


def test_rejected_is_the_librarys_quarantine_test_not_a_status_read():
    """The panel marks what the chain quarantined, and that is more than
    ``status == "diverged"``.

    ``schemas.sequential._rejected`` is diverged, raised, or carrying an
    ``error``-level code, and a fit can be ``converged`` and still carry one.  The
    server serves that test's answer per entry, so the GUI re-derives none of
    it (WP-2003, C2 q5).
    """
    from rietx.gui import series as series_mod
    from rietx.schemas.common import Diagnostic
    from rietx.schemas.sequential import _rejected

    forward, backward = _series_pair([4.156, 4.158, 4.160], [4.156, 4.158, 4.160])
    forward.entries[1].status = "diverged"
    forward.entries[2].diagnostics = [Diagnostic(
        level="error", code="PATTERN_TOTAL_SCATTERING", message="m")]
    payload = series_mod.result_payload(forward, backward, running=False,
                                        curves=[True] * 3)
    assert payload["rejected"] == [False, True, True]
    assert payload["rejected"] == [_rejected(e) for e in forward.entries]
    # the status alone would have missed the second
    assert [e.status == "diverged" for e in forward.entries] == [False, True, False]
    # and a warning is not a rejection
    forward.entries[2].diagnostics[0].level = "warning"
    assert series_mod.result_payload(forward, backward, running=False,
                                     curves=[True] * 3)["rejected"] == [False, True, False]


def test_an_unjudgeable_parameter_gets_no_disagreement_rather_than_zero():
    """Where the record has no size, the number has none either.

    A parameter with no esd in either chain cannot be judged this way, and
    reporting 0 would read as agreement it has not earned.  That is exactly
    where a panel ranking by disagreement would file it.
    """
    from rietx.gui import series as series_mod

    forward, backward = _series_pair([4.156, 4.158, 4.160],
                                     [4.156, 4.158, 4.171], esd=None)
    forward = _with_gaps(forward, backward)
    assert {g.gap_esd for g in forward.direction_gaps} == {None}
    row, = series_mod.trajectories(forward, backward)
    assert row["n_sigma"] is None
    assert row["backward"] == [4.156, 4.158, 4.171]


def test_a_relative_path_gets_no_disagreement_since_the_fence_skips_it():
    """The same abstention for a path the fence does not judge at all.

    A coordinate DOF is the step from where each fit began, and the two chains
    begin a pattern from opposite neighbours, so ``_direction_gaps`` skips
    ``sequential._relative_paths`` (WP-1333).  Served anyway, its number would
    rank top on a series whose coordinates agree.  The mechanism is pinned on
    the helper's one path; its backward values are still served.
    """
    from rietx.gui import series as series_mod

    forward, backward = _series_pair([4.156, 4.158, 4.160],
                                     [4.156, 4.158, 4.171])
    row, = series_mod.trajectories(_with_gaps(forward, backward), backward)
    assert row["n_sigma"] > 3

    relative = frozenset({"phases.0.cell.a"})
    forward = _with_gaps(forward, backward, relative)
    assert forward.direction_gaps == []
    row, = series_mod.trajectories(forward, backward, relative)
    assert row["n_sigma"] is None
    assert row["backward"] == [4.156, 4.158, 4.171]
    payload = series_mod.result_payload(forward, backward, running=False,
                                        curves=[True] * 3, relative=relative)
    assert payload["trajectories"][0]["n_sigma"] is None


# --------------------------------------------------------------------------- #
# What the pattern file already knows (WP-1047 tasks 15-16)
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("metadata,expected", [
    # the plain case: a name and a wavelength that agree
    ({"anode": "Cu", "wavelength": "1.540598"},
     {"preset": "bragg_brentano", "radiation": "CuKa"}),
    # the weighted mean, which is what .uxd and older exports actually write.
    # 1.5418 against Kα1 is 7.8e-4 relative — outside the tolerance — so without
    # the mean as a candidate the commonest lab value in existence would read as
    # a contradiction and suppress the hint entirely
    ({"anode": "Cu", "wavelength": "1.5418", "goniometer_radius_mm": "250.0"},
     {"preset": "bragg_brentano", "radiation": "CuKa",
      "goniometer_radius_mm": 250.0}),
    # Kα2 recorded as zero is the file saying the doublet was not used
    ({"anode": "Cu", "wavelength": "1.5406", "wavelength_alpha2": "0.0"},
     {"preset": "bragg_brentano", "radiation": "CuKa1"}),
    # …and a real Kα2 is the doublet
    ({"anode": "Cu", "wavelength": "1.5406", "wavelength_alpha2": "1.5444"},
     {"preset": "bragg_brentano", "radiation": "CuKa"}),
    # a name alone still resolves
    ({"anode": "Mo"}, {"preset": "bragg_brentano", "radiation": "MoKa"}),
    # a header printed to two places is matched to its own rounding, so 0.71 is
    # Mo and 0.56 is Ag (WP-2006 Ruling 13)
    ({"wavelength": "0.71"}, {"preset": "bragg_brentano", "radiation": "MoKa"}),
    ({"wavelength": "0.56"}, {"preset": "bragg_brentano", "radiation": "AgKa"}),
    # a wavelength that is no Kα line is the synchrotron case, and the one where
    # the file knows better than any preset
    ({"wavelength": "0.4139090"},
     {"preset": "debye_scherrer", "wavelength": 0.413909}),
])
def test_the_instrument_hint_reads_the_file_rather_than_asking(metadata, expected):
    from rietx.gui.imports import suggest_instrument

    hint = suggest_instrument(metadata)
    assert hint is not None and {k: hint.get(k) for k in expected} == expected
    assert hint["why"]                      # never a bare answer


@pytest.mark.parametrize(("printed", "radiation"), [
    ("1.54", "CuKa"), ("1.5406", "CuKa"), ("1.5418", "CuKa"), ("1.540598", "CuKa"),
    ("0.71", "MoKa"), ("0.7107", "MoKa"), ("0.56", "AgKa"), ("1.79", "CoKa"),
])
def test_every_common_header_spelling_names_its_anode(printed, radiation):
    """The band is the header's own rounding where it prints fewer places than
    WAVELENGTH_RTOL reaches, never one fixed width (WP-2006 Ruling 13)."""
    from rietx.gui.imports import suggest_instrument

    assert suggest_instrument({"wavelength": printed})["radiation"] == radiation


@pytest.mark.parametrize("printed", ["0.7", "0.6", "1.5", "1.9"])
def test_a_one_decimal_wavelength_names_no_anode(printed):
    """Its half unit spans 7 % at Mo, so 0.7 is a beamline's setting as readily
    as a tube's, and the stated wavelength is kept."""
    from rietx.gui.imports import suggest_instrument

    hint = suggest_instrument({"wavelength": printed})
    assert hint["preset"] == "debye_scherrer"
    assert hint["wavelength"] == pytest.approx(float(printed))


@pytest.mark.parametrize("metadata", [
    {"anode": "Cu", "wavelength": "0.4139090"},   # a name and a λ that disagree
    {"anode": "Cu", "wavelength": "0.70932"},     # …disagreeing by being Mo's
    {},                                           # nothing to go on
])
def test_a_header_that_contradicts_itself_gets_no_hint_rather_than_a_guess(metadata):
    """A wrong pre-fill is worse than an empty form: it looks like it was read.

    The contradiction is judged *after* the weighted mean is a candidate, so a
    convention difference is never mistaken for one.
    """
    from rietx.gui.imports import suggest_instrument

    assert suggest_instrument(metadata) is None


def test_the_preview_carries_the_hint_and_the_scan_count(blank):
    _, client = blank
    body = (Path(__file__).parent / "data" / "bruker_raw4_scrambled.raw").read_bytes()

    status, payload = client.upload("pattern", body, filename="d8.raw")
    assert status == 200, payload
    assert payload["metadata"]["scan_count"] == "1"
    # Kα2 = 0 with the Kα mean equal to Kα1: three fields agreeing that the
    # doublet was not used, which is the branch a real file reaches
    assert payload["instrument_hint"]["radiation"] == "CuKa1"


def test_the_scan_picker_fetches_labels_on_its_own_route(blank):
    """Separate from the preview on purpose: ``scan_count`` rides along on the
    read that already happened, and *labelling* the scans costs a second walk of
    the ranges — so it is paid when a person opens the control, not on every
    upload of a 60 MB file."""
    _, client = blank
    body = (Path(__file__).parent / "data" / "rigaku_multiscan.ras").read_bytes()
    status, payload = client.upload("pattern", body, filename="two.ras", scan=1)
    assert status == 200, payload
    assert payload["metadata"]["scan_count"] == "2"

    status, listing = client.get(
        f"/api/upload/pattern/scans?upload={payload['upload']}")
    assert status == 200, listing
    assert [s["index"] for s in listing["scans"]] == [0, 1]
    # a label a picker can show: never "scan 1", which tells nobody anything
    assert all(s["label"] and s["n_points"] for s in listing["scans"])


def test_a_file_of_several_scans_previews_as_a_choice_with_none_made(blank):
    """The reader refuses a multi-scan file read with no ``scan=`` (WP-2006,
    § Rulings 23), so the preview reads nothing and hands the wizard the scans
    to offer.  Re-reading the staged file with one named gives the pattern."""
    _, client = blank
    body = (Path(__file__).parent / "data" / "rigaku_multiscan.ras").read_bytes()
    status, payload = client.upload("pattern", body, filename="two.ras")
    assert status == 200, payload
    assert payload["scan_required"] is True
    assert [(s["index"], s["label"]) for s in payload["scans"]] == [
        (0, "Low angle scan"), (1, "High angle scan")]
    assert "curve" not in payload and "n_points" not in payload
    assert payload["reader_options"] == {}

    status, chosen = client.upload("pattern", token=payload["upload"], scan=1)
    assert status == 200, chosen
    assert chosen["scan_required"] is False
    assert chosen["reader_options"] == {"scan": "1"}
    assert chosen["two_theta_range"] == [20.0, 21.0]


def test_a_series_member_of_several_scans_names_one_or_is_refused(tmp_path):
    """A multi-scan member with no ``scan`` option is refused, naming the
    field, rather than read as scan 0."""
    from rietx.gui.imports import UploadStore
    from rietx.gui.series import SeriesRefused, members_from

    store = UploadStore(tmp_path / "uploads")
    body = (Path(__file__).parent / "data" / "rigaku_multiscan.ras").read_bytes()
    staged = store.stage("pattern", "two.ras", body)
    with pytest.raises(SeriesRefused, match="holds 2 scans") as refused:
        members_from([{"upload": staged.token}], store)
    assert refused.value.where == "patterns.0.reader_options"

    [member] = members_from([{"upload": staged.token,
                              "reader_options": {"scan": "1"}}], store)
    assert member.two_theta_range == (20.0, 21.0)


def test_the_scans_of_one_file_stage_as_members_with_their_own_temperatures(
        blank, tmp_path, series_files, state_dir):
    """WP-2243 Q12: the page sends one member a scan, all on one upload token.
    Each is read with its own ``scan`` and takes its own range's temperature,
    and a scan left out is not a member."""
    from tests.writers_xrd import write_raw3

    session, client = blank
    _open(session, tmp_path / "reel.rex", series_files[0])
    reel = write_raw3(tmp_path / "reel.raw", [
        dict(start=10.0, step=0.02, intensity=[100.0 + i] * 60, temperature=t)
        for i, t in enumerate((318.0, 323.0, 333.0))])
    _, staged = client.upload("pattern", reel.read_bytes(), filename="reel.raw")
    assert staged["scan_required"] is True
    status, setup = client.put("/api/series", {"patterns": [
        {"upload": staged["upload"], "label": f"reel scan {i + 1}",
         "reader_options": {"scan": str(i)}} for i in (0, 2)]})
    assert status == 200, setup
    assert [(m["label"], m["x"], m["reader_options"]) for m in setup["patterns"]] == [
        ("reel scan 1", 318.0, {"scan": "0"}), ("reel scan 3", 333.0, {"scan": "2"})]
    assert setup["settings"]["x_label"] == "Temperature (K)"


def test_listing_the_scans_of_a_format_that_has_none_is_refused_by_name(blank):
    _, client = blank
    status, payload = client.upload("pattern", b"10 1\n20 2\n30 3\n",
                                    filename="plain.xy")
    assert status == 200, payload

    status, refusal = client.get(
        f"/api/upload/pattern/scans?upload={payload['upload']}")
    assert status == 400
    assert "one measurement per file" in refusal["error"]["message"]


# ----------------------------------------------------------------------
# example projects (WP-1204)
# ----------------------------------------------------------------------
#: the cheapest one to build (46 kB), so route behaviour is tested without
#: copying and re-reading 2.5 MB per test
SMALL_EXAMPLE = "fap"


@pytest.fixture()
def examples(tmp_path):
    """A blank server with a state directory of its own.

    Not the module's shared one: an example is *built into* the state
    directory, so a test that opens one would otherwise leave a project behind
    for the recent-list tests to find.
    """
    session = GuiSession(state_dir=tmp_path / "state")
    httpd = _start(session)
    try:
        yield session, Client(httpd.server_address[1], httpd.key.value)
    finally:
        session.close()
        httpd.shutdown()
        httpd.server_close()


def test_the_examples_list_is_what_this_build_carries(examples):
    from rietx.examples import list_examples

    _, client = examples
    status, payload = client.get("/api/examples")
    assert status == 200, payload
    listed = payload["examples"]
    assert [e["name"] for e in listed] == [e.name for e in list_examples()]
    # nothing is built until something is opened, which is what makes the
    # empty state honest about what a first click costs
    assert all(e["built"] is False for e in listed)
    assert all(e["description"] and e["bytes"] > 0 for e in listed)


def test_opening_an_example_builds_it_once_and_then_reuses_it(examples):
    session, client = examples
    status, doc = client.post("/api/examples/open", {"name": SMALL_EXAMPLE})
    assert status == 200, doc
    root = Path(doc["path"])
    assert root == session.state_dir / "examples" / f"{SMALL_EXAMPLE}.rex"
    listed = {e["name"]: e for e in client.get("/api/examples")[1]["examples"]}
    assert listed[SMALL_EXAMPLE]["built"] is True
    assert [e["built"] for n, e in listed.items() if n != SMALL_EXAMPLE] == \
        [False] * (len(listed) - 1), "opening one example built the others"

    # an example is a project like any other from the moment it exists
    # that nobody has planned, so it opens on the default preset (WP-2341)
    assert doc["doc"]["plan"] is None, doc
    assert client.get("/api/plan")[1]["preset"] == "mccusker_default"
    stamp = (root / "project.json").stat().st_mtime_ns

    assert client.post("/api/examples/open", {"name": SMALL_EXAMPLE})[0] == 200
    assert (root / "project.json").stat().st_mtime_ns == stamp, \
        "a second open rebuilt the example instead of reopening it"


def test_resetting_an_example_discards_the_edits_and_builds_it_again(examples):
    _, client = examples
    assert client.post("/api/examples/open", {"name": SMALL_EXAMPLE})[0] == 200
    assert client.post("/api/project", {"mode": "lebail"})[0] == 200
    assert client.get("/api/project")[1]["doc"]["mode"] == "lebail"

    status, doc = client.post("/api/examples/reset", {"name": SMALL_EXAMPLE})
    assert status == 200, doc
    assert doc["doc"]["mode"] == "rietveld"
    assert doc["n_nodes"] == 1  # a fresh tree, not the edited one
    # the run frame went with the directory: most of what a reader reaches is
    # in memory and would happily describe a project that no longer exists
    assert client.get("/api/run/state")[1]["run"]["rwp"] is None


def test_an_unknown_example_is_refused_and_says_what_there_is(examples):
    _, client = examples
    status, payload = client.post("/api/examples/open", {"name": "corundum"})
    assert status == 400, payload
    assert payload["error"]["code"] == "UNKNOWN_EXAMPLE"
    # the four the round-robin licence keeps out are exactly the ones a reader
    # of the comparison UI would ask for by name, so say what there is instead
    assert "this build carries" in payload["error"]["message"]
    assert payload["error"]["where"] == ["name"]

    # a missing name is the body's own complaint, not this verb's
    status, payload = client.post("/api/examples/open", {})
    assert status == 400 and payload["error"]["code"] == "INVALID_REQUEST"


def test_an_example_name_cannot_reach_outside_the_state_directory(examples,
                                                                  tmp_path):
    """``name`` arrives in a request body and is joined into a path, so it is
    checked against the *list* rather than sanitised — there is no escaping a
    membership test."""
    session, client = examples
    outside = tmp_path / "outside.rex"
    _project(outside, _write_xye(tmp_path / "p.xye", synthesize()))
    for name in ("../../outside", f"../../{outside.name}", "/etc/passwd",
                 "..\\..\\outside"):
        status, payload = client.post("/api/examples/reset", {"name": name})
        assert status == 400, (name, status, payload)
        assert payload["error"]["code"] == "UNKNOWN_EXAMPLE"
    assert (outside / "project.json").is_file()  # untouched
    assert session.project is None


def test_the_example_verbs_refuse_while_a_run_is_in_flight(blocked):
    """Building or resetting an example replaces the session's project, which
    is a mutation like any other — frozen-per-stage discreteness enforced
    structurally."""
    _, client, started, release, _ = blocked
    assert client.post("/api/run", {"kind": "fit"})[1]["state"] == "running"
    assert started.wait(5)

    for path in ("/api/examples/open", "/api/examples/reset"):
        status, payload = client.post(path, {"name": SMALL_EXAMPLE})
        assert status == 409, (path, status, payload)
        assert payload["error"]["code"] == "RUN_IN_FLIGHT", (path, payload)
    # …and listing them is a read, so it is not behind the refusal
    assert client.get("/api/examples")[0] == 200


# ----------------------------------------------------------------------
# the filesystem browser (WP-1205): GET /api/fs
# ----------------------------------------------------------------------
def _fs(client, path=None):
    from urllib.parse import quote

    url = "/api/fs" if path is None else f"/api/fs?path={quote(str(path), safe='')}"
    return client.get(url)


@pytest.fixture()
def fs_tree(tmp_path, monkeypatch):
    """Two disjoint roots — a fake home and a fake cwd — plus a directory
    outside both and a symlink from inside home to it.

    Disjoint on purpose: a real checkout's cwd usually sits under the real
    home, which would let one root's containment silently cover the other's
    and leave the two-roots decision untested.
    """
    home = tmp_path / "home"
    cwd = tmp_path / "work"
    outside = tmp_path / "outside"
    for d in (home, cwd, outside):
        d.mkdir()
    (home / "rietx-projects").mkdir()
    (home / ".cache").mkdir()  # hidden — must not be listed
    data = _write_xye(tmp_path / "fs-pattern.xye", synthesize())
    _project(home / "rietx-projects" / "nac.rex", data)
    (home / "notes.txt").write_text("not a directory", encoding="utf-8")
    (home / "escape").symlink_to(outside)
    (outside / "secret.rex").mkdir()

    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    monkeypatch.chdir(cwd)

    session = GuiSession(state_dir=tmp_path / "state")
    httpd = _start(session)
    try:
        yield Client(httpd.server_address[1], httpd.key.value), home, cwd, outside
    finally:
        session.close()
        httpd.shutdown()
        httpd.server_close()


def test_fs_defaults_to_home_and_lists_directories_only(fs_tree):
    client, home, cwd, outside = fs_tree
    status, payload = _fs(client)
    assert status == 200, payload
    assert payload["path"] == str(home)
    assert payload["parent"] is None  # home is a root; nothing above it
    assert set(payload["roots"]) == {str(home), str(cwd)}
    names = {e["name"] for e in payload["entries"]}
    # neither the hidden cache dir nor the plain file is listed
    assert names == {"rietx-projects", "escape"}
    by_name = {e["name"]: e for e in payload["entries"]}
    assert by_name["rietx-projects"]["is_project"] is False  # a container, not one itself


def test_fs_flags_a_project_directory(fs_tree):
    client, home, cwd, outside = fs_tree
    status, payload = _fs(client, home / "rietx-projects")
    assert status == 200, payload
    assert payload["parent"] == str(home)
    entry = payload["entries"][0]
    assert entry["name"] == "nac.rex" and entry["is_project"] is True


def test_fs_serves_the_second_root_too(fs_tree):
    client, home, cwd, outside = fs_tree
    status, payload = _fs(client, cwd)
    assert status == 200, payload
    assert payload["path"] == str(cwd)
    assert payload["parent"] is None  # cwd is a root in its own right
    assert payload["entries"] == []


def test_fs_refuses_outside_the_two_roots(fs_tree):
    client, home, cwd, outside = fs_tree
    for bad in (outside,                      # absolute path elsewhere
               home / ".." / "outside",       # `..` out of the root
               home / "escape",                # a symlink pointing outside
               home / "escape" / "secret.rex"):
        status, payload = _fs(client, bad)
        assert status == 400, (bad, status, payload)
        assert payload["error"]["where"] == ["path"]
        # the refusal says where a folder may be
        assert (f"Choose {home} (your home folder) or {cwd} (the folder rietx gui was "
                "started in)") in payload["error"]["message"]


def test_fs_names_a_missing_or_non_directory_path(fs_tree):
    client, home, cwd, outside = fs_tree
    status, payload = _fs(client, home / "nope")
    assert status == 404, payload
    assert payload["error"]["code"] == "NOT_FOUND"

    status, payload = _fs(client, home / "notes.txt")
    assert status == 400, payload
    assert "not a directory" in payload["error"]["message"]


def test_fs_needs_no_project_and_is_not_behind_the_run_lock(blocked, tmp_path,
                                                             monkeypatch):
    # a fake home, so the default (no ``path``) listing never touches the
    # real machine's home directory
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    _, client, started, release, _ = blocked
    assert client.post("/api/run", {"kind": "fit"})[1]["state"] == "running"
    assert started.wait(5)
    assert _fs(client)[0] == 200


# ----------------------------------------------------------------------
# the command line: --scratch, --state-dir and where a new project is
# suggested (WP-1204)
# ----------------------------------------------------------------------
def _fingerprint(root: Path) -> dict[str, bytes]:
    """Every file under ``root``, by content.  A project directory is written
    to *incrementally* — settings persist on the verb, the log is appended —
    so "unchanged" has to mean the bytes, not the directory listing."""
    import hashlib

    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).digest()
            for p in sorted(root.rglob("*")) if p.is_file()}


@pytest.fixture()
def cli(monkeypatch):
    """``rietx gui``'s ``main`` with the serving stubbed out.

    ``serve`` blocks until Ctrl-C, so what is testable about ``main`` is
    everything it decides *before* that: which directory got opened, which
    state directory the session was given, and what the boot line will be told.
    The boot line itself is tested against the real ``serve`` below.
    """
    from rietx.gui import server as server_mod

    seen: dict = {}

    def fake_serve(session, **kw):
        seen["session"] = session
        seen["kw"] = kw

    monkeypatch.setattr(server_mod, "serve", fake_serve)
    yield server_mod.main, seen
    session = seen.get("session")
    if session is not None:
        session.close()


def test_a_scratch_copy_is_byte_for_byte(tmp_path, pattern_file):
    """Which is what keeps it openable: ``DataRef`` carries sha256 of the
    pattern bytes *and* the parsed-array fingerprint, so a copy that
    re-serialised anything would be refused as a reader change."""
    from rietx.gui.server import scratch_copy

    root = tmp_path / "src.rex"
    _project(root, pattern_file)
    copy = scratch_copy(root)

    assert copy != root and not copy.is_relative_to(tmp_path)
    assert copy.name == root.name  # the name the GUI header shows
    assert _fingerprint(copy) == _fingerprint(root)
    assert rx.Project.open(copy).path == copy


def test_scratch_opens_a_copy_and_the_named_project_is_never_written_to(
        cli, tmp_path, pattern_file):
    """The flag's whole promise, tested by *doing* the thing it protects
    against."""
    main, seen = cli
    root = tmp_path / "under-git.rex"
    _project(root, pattern_file)
    before = _fingerprint(root)
    log_lines = len((root / "history.jsonl").read_text(encoding="utf-8").splitlines())

    assert main([str(root), "--scratch", "--no-open",
                 "--state-dir", str(tmp_path / "state")]) == 0
    session = seen["session"]
    copy = session.project.path
    assert len((copy / "history.jsonl").read_text(encoding="utf-8").splitlines()) == log_lines

    session.project_patch({"mode": "lebail"})

    assert _fingerprint(root) == before
    assert _fingerprint(copy) != before
    # and the source is what the boot line names, because the copy's path is
    # already there as ``project``
    assert seen["kw"]["scratch_of"] == str(root)


def test_without_scratch_the_named_project_is_the_one_opened(cli, tmp_path,
                                                             pattern_file):
    main, seen = cli
    root = tmp_path / "mine.rex"
    _project(root, pattern_file)

    assert main([str(root), "--no-open", "--state-dir", str(tmp_path / "s")]) == 0
    assert seen["session"].project.path == root
    assert seen["kw"]["scratch_of"] is None


def test_scratch_without_a_project_is_refused_rather_than_ignored(cli, capsys):
    """Ignoring it would start a session that looks like a scratch run and
    writes to whatever is opened from inside it."""
    main, _ = cli
    assert main(["--scratch", "--no-open"]) == 2
    assert "needs a project to copy" in capsys.readouterr().out


def test_a_scratch_of_something_that_is_not_a_project_names_the_path(
        cli, tmp_path, capsys):
    main, _ = cli
    missing = tmp_path / "nope.rex"
    assert main([str(missing), "--scratch", "--no-open"]) == 2
    assert str(missing) in capsys.readouterr().out


def test_state_dir_keeps_the_recent_list_out_of_the_real_home(cli, tmp_path,
                                                             pattern_file):
    """``GuiSession(state_dir=)`` has existed since WP-1008 and only the tests
    could reach it; the env var is the other way in.  A developer running two
    checkouts wants two recent lists, and neither of them the one they use."""
    main, seen = cli
    root = tmp_path / "kept.rex"
    _project(root, pattern_file)
    state = tmp_path / "elsewhere"

    assert main([str(root), "--no-open", "--state-dir", str(state)]) == 0
    assert seen["session"].state_dir == state
    assert (state / "recent.json").is_file()


def test_the_machine_boot_line_carries_the_project_the_copy_was_made_from(
        tmp_path, pattern_file, capsys):
    """The real ``serve``, not the stub: ``--machine`` is a wire contract for a
    supervising process, so what it prints is asserted as JSON."""
    root = tmp_path / "src.rex"
    _project(root, pattern_file)
    from rietx.gui.server import scratch_copy, serve

    copy = scratch_copy(root)
    session = GuiSession(rx.Project.open(copy), state_dir=tmp_path / "state")
    httpd = serve(session, port=0, open_browser=False, machine=True,
                  block=False, scratch_of=root)
    try:
        line = json.loads(capsys.readouterr().out.strip())
    finally:
        httpd.shutdown()
        httpd.server_close()
        session.close()
    assert line["project"] == str(copy)
    assert line["scratch_of"] == str(root)
    assert set(line) == {"url", "port", "project", "pid", "scratch_of"}


def test_a_new_project_is_suggested_outside_the_working_directory(
        blank, tmp_path, monkeypatch):
    """Run from a checkout, the working directory is the repository root, and
    every project the wizard makes there lands untracked in someone's source
    tree.  Home is redirected so the assertion is about *where*, and so the
    second half — that a preview creates nothing — can be made at all."""
    from rietx._about import PROJECT_SUFFIX
    from rietx.gui.imports import default_project_dir

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    _, client = blank
    status, payload = client.upload("pattern", b"10 1\n20 2\n30 3\n",
                                    filename="unknown.xy")
    assert status == 200, payload

    suggested = Path(payload["suggested_project"])
    assert suggested.parent == default_project_dir()
    assert suggested.parent.parent == home  # not cwd, which is the checkout
    assert suggested.name == f"unknown{PROJECT_SUFFIX}"
    # a suggestion and nothing more: a preview that made the directory would
    # leave one behind for every file dropped on the wizard and never committed
    assert list(home.iterdir()) == []


def test_the_wizard_creates_a_project_from_no_structure_at_all(blank, tmp_path,
                                                               pattern_file):
    """`structure: null` is the wizard's third route (WP-1207).

    And the key stays *required*: absent and null are the same thing to
    ``dict.get``, so only one of them may create a phase-free project quietly.
    """
    session, client = blank
    pat = client.upload("pattern", pattern_file.read_bytes(),
                        filename="synth.xye")[1]

    body = {"path": str(tmp_path / "blank.rex"),
            "pattern": {"upload": pat["upload"]},
            "instrument": {"preset": "debye_scherrer", "wavelength": 1.5406}}
    status, refused = client.post("/api/project/new", body)
    assert status == 400, refused
    assert refused["error"]["where"] == ["structure"]
    assert "null for a pattern-only project" in refused["error"]["message"]

    status, doc = client.post("/api/project/new", {**body, "structure": None})
    assert status == 200, doc
    assert doc["n_phases"] == 0
    assert session.project.refinement.structure.phases == []
    # mode is not forced either way: with no phase there is nothing to govern
    assert doc["doc"]["mode"] == "rietveld"


def test_plan_resolve_force_fixes_a_column_a_tie_drives(blank, tmp_path,
                                                        pattern_file):
    """The panel and the stage drop ask one question (WP-1342).

    This route mirrors ``_run_stage``'s intensity-mode force-fix, and until
    this WP both tested the free path's **name** — so a variable driving an
    atom's ``biso`` was promised as freed here and dropped by the run. A panel
    that offers a column the next run silently fixes is the disagreement
    WP-1076's rule exists to prevent.
    """
    session, client = blank
    _open(session, tmp_path / "tied.rex", pattern_file, mode="lebail")

    ref = session.project.refinement
    ref.add_variable("B", 0.7, min=0.0, max=25.0)
    ref.tie("phases.0.atoms.La.biso", "vars.B")
    assert client.put("/api/plan", {"plan": {"stages": [
        {"name": "bkg", "turn_on": ["instrument.background.*"]},
        {"name": "displ", "turn_on": ["instrument.background.*", "vars.*"]},
    ]}})[0] == 200

    stage = next(s for s in _ladder(client)["stages"] if s["name"] == "displ")
    assert "vars.B" not in stage["frees"]
    assert "vars.B" in {h["path"] for h in stage["held"]}
    # and the row agrees with the panel, being the same test
    rows = {r.path: r for r in ref.parameters(mode="lebail")}
    assert rows["vars.B"].mode_fixed and not rows["vars.B"].refinable


def test_the_parameters_panel_holds_limits_and_restrains_through_one_patch(
        blank, tmp_path, pattern_file):
    """WP-2126: ``hold``, ``limits`` and ``restraints`` ride ``PATCH /api/params``.

    The panel's Apply is one round trip, so the three arms the padlock and the
    value popover need are verbs of that route.  A limit typed with a value
    lands in one ``edit_model`` node, because pydantic checks the value
    against its limits as one object; a restraint is a ``ValueRestraint`` on
    the phase its path names, and ``null`` removes it.
    """
    session, client = blank
    project = _open(session, tmp_path / "panel.rex", pattern_file)
    path = "phases.0.cell.a"
    before = len(project.history)

    status, payload = client.patch("/api/params", {"hold": {path: True}})
    assert status == 200, payload
    assert payload["changed"]["hold"][path] == [path]
    row = next(r for r in payload["parameters"] if r["path"] == path)
    # fixed by its setting, which a tick replaces (WP-2341)
    assert row["held"] and not row["vary"] and row["refinable"]

    # release and free in one call: the unhold runs before the vary flag
    status, payload = client.patch("/api/params", {"hold": {path: False},
                                                   "vary": {path: True}})
    assert status == 200, payload
    row = next(r for r in payload["parameters"] if r["path"] == path)
    assert not row["held"] and row["vary"]

    # a value outside the old limits is admitted by the limits sent with it
    status, payload = client.patch("/api/params", {
        "limits": {path: [4.0, None]}, "values": {path: 4.25}})
    assert status == 200, payload
    row = next(r for r in payload["parameters"] if r["path"] == path)
    assert (row["lo"], row["hi"]) == (4.0, "Infinity")
    assert row["value"] == pytest.approx(4.25)
    assert payload["changed"]["values"] == [path]

    status, payload = client.patch("/api/params", {
        "restraints": {path: {"target": 4.16, "sigma": 0.01}}})
    assert status == 200, payload
    restraints = project.refinement.structure.phases[0].restraints
    assert [(r.path, r.target, r.sigma) for r in restraints] == [(path, 4.16, 0.01)]
    status, payload = client.patch("/api/params", {"restraints": {path: None}})
    assert status == 200, payload
    assert project.refinement.structure.phases[0].restraints == []

    kinds = [n.action.kind for n in project.history.nodes.values()][before:]
    # a hold is set_vary(path, False), an unhold set_vary(path, None) (WP-2341)
    assert kinds == ["set_vary", "set_vary", "set_vary", "edit_model",
                     "edit_model", "edit_model"]


def test_a_limit_the_model_cannot_store_is_refused_by_name(blank, tmp_path,
                                                          pattern_file):
    """A crossed pair and a path with no stored limits are refusals, not 500s."""
    session, client = blank
    project = _open(session, tmp_path / "limits.rex", pattern_file)
    before = len(project.history)
    status, payload = client.patch("/api/params",
                                   {"limits": {"phases.0.cell.a": [5, 4]}})
    assert status == 400, payload
    assert "above the upper" in payload["error"]["message"]
    assert payload["error"]["where"] == ["phases.0.cell.a"]
    status, payload = client.patch("/api/params",
                                   {"limits": {"phases.0.atoms.X9.biso": [0, 1]}})
    assert status == 400, payload
    assert "stores no limits" in payload["error"]["message"]
    # a word where a number goes, and a list where a map goes, are 400s too
    status, payload = client.patch("/api/params",
                                   {"limits": {"phases.0.cell.a": ["x", 5]}})
    assert status == 400, payload
    assert payload["error"]["where"] == ["phases.0.cell.a"]
    status, payload = client.patch("/api/params", {"values": [1, 2]})
    assert status == 400, payload
    assert len(project.history) == before
    # the table's polarization is the model's source.polarization
    status, payload = client.patch("/api/params",
                                   {"limits": {"instrument.polarization": [0, 1]}})
    assert status == 200, payload
    row = next(r for r in payload["parameters"]
               if r["path"] == "instrument.polarization")
    assert (row["lo"], row["hi"]) == (0.0, 1.0)



def _untouched(project) -> tuple:
    """What a refused request must leave as it was: the head, the history, the
    models and the declarations the verbs write (WP-2126)."""
    ref = project.refinement
    return (ref._head_id, len(project.history), dict(project.history.refs),
            ref.structure.model_dump(mode="json"),
            ref.instrument.model_dump(mode="json"),
            list(ref._free_paths))


def test_a_refused_params_patch_applies_none_of_its_arms(blank, tmp_path,
                                                         pattern_file):
    """One ``PATCH /api/params`` is all or nothing (WP-2126).

    Each arm commits its own node, in the route's order: limits and restraints,
    unholds, values, vary, holds.  A refusal in a later arm used to leave the
    earlier arms' nodes in the history and their changes in the model.
    """
    session, client = blank
    project = _open(session, tmp_path / "whole.rex", pattern_file)
    held = "phases.0.atoms.La.biso"
    assert client.patch("/api/params", {"hold": {held: True}})[0] == 200
    before = _untouched(project)

    # the value lands first, then a literal the model lacks refuses
    unknown = "phases.0.atoms.X9.biso"
    status, payload = client.patch("/api/params", {
        "values": {"phases.0.cell.a": 4.17}, "vary": {unknown: True}})
    assert status == 400, payload
    assert unknown in payload["error"]["message"]
    assert payload["error"]["where"] == [unknown]
    assert _untouched(project) == before
    assert payload["error"]["details"][0] == {"arm": "vary", "where": [unknown]}

    # the limits-and-restraints node commits first, then a tied value refuses
    status, payload = client.patch("/api/params", {
        "limits": {"phases.0.cell.a": [4.0, 4.3]},
        "restraints": {"phases.0.cell.a": {"target": 4.16, "sigma": 0.01}},
        "values": {"phases.0.cell.b": 4.2}})
    assert status == 400, payload
    assert "follows" in payload["error"]["message"]
    assert _untouched(project) == before
    assert payload["error"]["details"][0]["arm"] == "values"

    # an unhold of a path nobody held refuses after the limits node
    status, payload = client.patch("/api/params", {
        "limits": {"phases.0.cell.a": [4.0, 4.3]},
        "hold": {"phases.0.cell.a": False}})
    assert status == 400, payload
    assert payload["error"]["details"][0]["arm"] == "hold"
    assert _untouched(project) == before

    # and the same arms without the refused one land, one node each
    status, payload = client.patch("/api/params", {
        "values": {"phases.0.cell.a": 4.17}, "vary": {"phases.0.cell.a": True}})
    assert status == 200, payload
    assert len(project.history) == before[1] + 2


def _diagonal_atom(client) -> None:
    """Add X1 at (0.3, 0.3, 0.3), Pm-3m's 8g, which moves only along [1 1 1]."""
    structure = client.get("/api/structure")[1]["structure"]
    structure["phases"][0]["atoms"].append(
        {"label": "X1", "species": "B", "x": {"value": 0.3},
         "y": {"value": 0.3}, "z": {"value": 0.3}})
    assert client.patch("/api/structure", {"structure": structure})[0] == 200


def test_a_refused_position_refuses_the_whole_params_patch(blank, tmp_path,
                                                           pattern_file):
    """The Parameters Apply's positions ride in the PATCH (WP-2248).

    The panel used to send the PATCH, then one ``POST /api/structure/position``
    per moved atom, so a position the site could not reach was refused after
    the values had landed: a node in the history the user did not get whole.
    As an arm it is rehearsed with the rest, so nothing lands.
    """
    session, client = blank
    project = _open(session, tmp_path / "positions.rex", pattern_file)
    _diagonal_atom(client)
    before = _untouched(project)

    # x alone leaves the [1 1 1] line: the site's sentence, naming the atom
    status, payload = client.patch("/api/params", {
        "values": {"phases.0.atoms.B.biso": 0.77},
        "vary": {"phases.0.cell.a": True},
        "positions": {"phases.0.atoms.X1": [0.31, 0.3, 0.3]}})
    assert status == 400, payload
    assert payload["error"]["code"] == "MODEL_REFUSED"
    assert "phases.0.atoms.X1 moves only along [1 1 1]" in payload["error"]["message"]
    assert payload["error"]["details"][0] == {
        "arm": "positions", "where": ["phases.0.atoms.X1", "xyz"]}
    assert _untouched(project) == before

    # an atom that is not there is a 404 pinned on the key, a short list a 400
    status, payload = client.patch("/api/params", {
        "values": {"phases.0.atoms.B.biso": 0.77},
        "positions": {"phases.0.atoms.X9": [0.1, 0.1, 0.1]}})
    assert status == 404, payload
    assert payload["error"]["where"] == ["phases.0.atoms.X9"]
    assert client.patch("/api/params", {
        "positions": {"phases.0.atoms.X1": [0.31, 0.31]}})[0] == 400
    assert client.patch("/api/params", {"positions": [0.31, 0.31, 0.31]})[0] == 400
    assert _untouched(project) == before


def test_positions_land_as_one_node_after_the_values(blank, tmp_path, pattern_file):
    """Every atom that moves is one ``set_value`` node, between the values'
    node and the vary flags', which is the order the two requests had; an atom
    retyped where it is moves nothing and records nothing (WP-2248)."""
    session, client = blank
    project = _open(session, tmp_path / "moved.rex", pattern_file)
    _diagonal_atom(client)
    n = len(project.history)

    status, out = client.patch("/api/params", {
        "values": {"phases.0.atoms.B.biso": 0.77},
        "vary": {"phases.0.cell.a": True},
        "positions": {"phases.0.atoms.B": [0.21, 0.5, 0.5],
                      "phases.0.atoms.X1": [0.31, 0.31, 0.31],
                      "phases.0.atoms.La": [0.0, 0.0, 0.0]}})
    assert status == 200, out
    assert set(out["changed"]["positions"]) == {"phases.0.atoms.B", "phases.0.atoms.X1"}
    assert set(out["changed"]["positions"]["phases.0.atoms.X1"]) == {
        "phases.0.atoms.X1.dof.0"}
    assert len(project.history) == n + 3
    kinds = [node.action.kind
             for node in project.history.lineage(project.refinement._head_id)[-3:]]
    assert kinds == ["set_value", "set_value", "set_vary"]

    structure = client.get("/api/structure")[1]
    assert _atom(structure, 1) == pytest.approx([0.21, 0.5, 0.5], abs=1e-12)
    assert _atom(structure, 2) == pytest.approx([0.31, 0.31, 0.31], abs=1e-12)
    rows = {r["path"]: r for r in client.get("/api/params")[1]["parameters"]}
    assert rows["phases.0.atoms.B.biso"]["value"] == 0.77
    assert rows["phases.0.atoms.X1.dof.0"]["value"] == 0.0   # re-anchored

    # a position retyped where it is: no node
    n = len(project.history)
    status, out = client.patch("/api/params", {
        "positions": {"phases.0.atoms.X1": [0.31, 0.31, 0.31]}})
    assert status == 200 and out["changed"]["positions"] == {}
    assert len(project.history) == n

    # an axis nobody typed is null: the atom's own where the values arm left
    # it, so a value moving X1 along [1 1 1] carries y and z with it, where
    # the client's older copy (0.31) would have been refused as off the line
    status, out = client.patch("/api/params", {
        "values": {"phases.0.atoms.X1.dof.0": 0.01},
        "positions": {"phases.0.atoms.X1": [0.32, None, None]}})
    assert status == 200, out
    assert out["changed"]["positions"] == {}
    assert len(project.history) == n + 1
    assert _atom(client.get("/api/structure")[1], 2) == pytest.approx(
        [0.32, 0.32, 0.32], abs=1e-12)


def test_a_refused_settings_patch_changes_no_setting(blank, tmp_path,
                                                     pattern_file):
    """``POST /api/project`` validates every setting before writing any (WP-2126).

    Written straight into the live document, a refused region left the mode
    sent with it in place, unsaved, for the next save to persist.
    """
    session, client = blank
    project = _open(session, tmp_path / "settings.rex", pattern_file)
    on_disk = (project.path / "project.json").read_text(encoding="utf-8")
    before = project.doc.model_dump(mode="json")
    for body in ({"mode": "pawley", "excluded_regions": [[30.0, 20.0]]},
                 {"mode": "pawley", "two_theta_limits": [40.0, 10.0]},
                 {"ui": {"k": 1}, "excluded_regions": [5.0]},
                 {"mode": "not-a-mode"}):
        status, payload = client.post("/api/project", body)
        assert status == 400, (body, payload)
        assert project.doc.model_dump(mode="json") == before, body
        assert project.data.excluded_regions == list(project.doc.excluded_regions)
    assert (project.path / "project.json").read_text(encoding="utf-8") == on_disk
    status, payload = client.post("/api/project", {
        "mode": "pawley", "excluded_regions": [[20.0, 30.0]]})
    assert status == 200, payload
    assert project.doc.mode == "pawley"
    assert project.data.excluded_regions == [(20.0, 30.0)]


def test_a_refused_branch_name_leaves_the_head_where_it_was(blank, tmp_path,
                                                           pattern_file):
    """``POST /api/history/branch`` tags before it checks out (WP-2126).

    The tag is the half that refuses, so a refused name moves no head.
    """
    session, client = blank
    project = _open(session, tmp_path / "branch.rex", pattern_file)
    root = project.refinement._head_id
    assert client.patch("/api/params",
                        {"values": {"phases.0.cell.a": 4.17}})[0] == 200
    before = _untouched(project)
    status, payload = client.post("/api/history/branch",
                                  {"node_id": root, "name": "head"})
    assert status == 404, payload
    assert "reserved" in payload["error"]["message"]
    assert _untouched(project) == before


def test_a_refused_text_apply_runs_none_of_its_verbs(blank, tmp_path,
                                                     pattern_file):
    """``textdoc.apply`` rehearses its two refusing verbs first (WP-2126).

    ``changes`` already refuses freeing a held row by its ``refinable``, so
    this hands ``apply`` the delta directly: the all-or-nothing promise is
    ``apply``'s own, and it no longer rests on the two checks agreeing.
    """
    from rietx.gui import textdoc as td

    session, client = blank
    project = _open(session, tmp_path / "text.rex", pattern_file)
    held = "phases.0.atoms.La.biso"
    assert client.patch("/api/params", {"hold": {held: True}})[0] == 200
    before = _untouched(project)
    delta = td.Delta(values={"phases.0.cell.a": 4.17},
                     vary={"phases.0.atoms.X9.biso": True})  # no such atom
    with pytest.raises(ValueError, match=r"phases\.0\.atoms\.X9\.biso"):
        td.apply(project, delta)
    assert _untouched(project) == before


# ----------------------------------------------------------------------
# how a Refine ran (WP-2227)
# ----------------------------------------------------------------------
def _refine(client, **body) -> dict:
    status, run = client.post("/api/run", {"kind": "fit", **body})
    assert status == 200, run
    state = _wait_idle(client)
    assert state["run"]["status"] == "converged", state
    return state["run"]


def test_a_refine_says_how_it_ran_on_the_run_and_result_routes(
        blank, tmp_path, pattern_file, monkeypatch):
    """The three ways a second Refine runs, each served from the one record.

    The run route takes the library's default, so a Refine on a converged
    model runs one stage; a plan freeing what the last fit held runs in
    stages and names it; a rejected one stage runs the plan from the same
    start. The run frame, the result route and the plan ladder say the same.
    """
    import importlib

    # the module, which `rietx.refine` (the function) shadows as an attribute
    refine_mod = importlib.import_module("rietx.refine")
    session, client = blank
    project = _open(session, tmp_path / "how.rex", pattern_file)

    first = _refine(client)
    assert first["how"]["ran"] == "stages" and first["how"]["reason"] is None
    assert first["how"]["plan_line"] == project.refinement._plan_line()

    # one stage: the model the last fit converged
    run = _refine(client)
    assert run["completed_stages"] == ["warm_refit"]
    assert (run["how"]["ran"], run["how"]["reason"]) == ("one_stage", "converged")
    assert run["how"]["plan_line"].startswith("plan: one stage (warm_refit)")
    assert client.get("/api/result")[1]["result"]["how"] == run["how"]
    ladder = _ladder(client)
    assert ladder["one_stage"]["rwp"] == pytest.approx(run["rwp"])
    assert ladder["one_stage"]["n_free"] == ladder["stages"][-1]["n_free"]
    assert all(stage["rwp"] is None for stage in ladder["stages"])
    assert ladder["stages"][0]["n_free"] > 0     # the rows keep their counts

    # asked for the stages, the page with no view of one stage gets them
    run = _refine(client, staged=True)
    assert len(run["completed_stages"]) > 1 and run["how"]["reason"] is None
    assert _ladder(client)["one_stage"] is None
    assert client.post("/api/run", {"kind": "fit", "staged": "yes"})[0] == 400

    # in stages: the plan frees what the last fit held
    plan = client.get("/api/plan")[1]["plan"]
    plan["stages"].append({"name": "biso", "turn_on": ["phases.*.atoms.*.biso"]})
    assert client.put("/api/plan", {"plan": plan})[0] == 200
    run = _refine(client)
    assert run["how"]["reason"] == "released"
    assert run["how"]["families"] == ["phases.*.atoms.*.biso"]
    assert run["how"]["released"] == sorted(run["how"]["released"])
    assert "which the last fit held" in run["how"]["plan_line"]

    # in stages: the one stage was rejected, so the plan ran from its start
    real = refine_mod._passed_over
    calls: list = []

    def rejected_once(result):
        calls.append(result)
        return len(calls) == 1 or real(result)

    monkeypatch.setattr(refine_mod, "_passed_over", rejected_once)
    run = _refine(client)
    assert (run["how"]["ran"], run["how"]["reason"]) == ("stages", "fallback")
    assert run["how"]["diverged"] is False
    assert len(run["completed_stages"]) == len(plan["stages"])
    assert client.get("/api/result")[1]["result"]["how"] == run["how"]

    # a stage run replaces the result, and the fit's words go with it
    status, _ = client.post("/api/run", {"kind": "stage", "stage": {
        "name": "scale", "turn_on": ["phases.*.scale"], "max_iter": 3}})
    assert status == 200
    assert _wait_idle(client)["run"]["how"] is None
    assert client.get("/api/result")[1]["result"]["how"] is None


def test_removing_a_restrained_atom_drops_its_restraint_as_edit_does(
        blank, tmp_path, pattern_file):
    """The upload is in the working structure's atom list, so its restraint
    labels are checked by ``Refinement.edit`` after the carry (WP-2140): the
    GUI accepts the removal of a restrained atom the python verb accepts, and
    still refuses a restraint on an atom the structure never had."""
    from rietx.schemas.structure import TetherRestraint

    session, client = blank
    _open(session, tmp_path / "restrained.rex", pattern_file)
    structure = client.get("/api/structure")[1]["structure"]
    last = len(structure["phases"][0]["atoms"]) - 1
    structure["phases"][0]["restraints"] = [TetherRestraint(
        atom_i="La", atom_j=structure["phases"][0]["atoms"][last]["label"], max_distance=5.0, sigma=0.01).model_dump(mode="json")]
    assert client.patch("/api/structure", {"structure": structure})[0] == 200
    # the front end's removal: the atom goes, the restraint stays as written
    structure["phases"][0]["atoms"].pop(last)
    status, payload = client.patch("/api/structure", {"structure": structure})
    assert status == 200, payload
    assert any("restraint" in line for line in payload["warnings"])
    assert session.project.refinement.structure.phases[0].restraints == []
    # a restraint on an atom it never had is refused, by edit's own check
    structure["phases"][0]["restraints"] = [TetherRestraint(
        atom_i="La", atom_j="X9", max_distance=5.0, sigma=0.01).model_dump(mode="json")]
    status, payload = client.patch("/api/structure", {"structure": structure})
    assert status == 400 and payload["error"]["code"] == "MODEL_REFUSED", payload
    # so is a number, as a page left open across the change to labels sends it: it
    # counts the list that page is editing away from, so it is not read as a label
    structure["phases"][0]["restraints"][0]["atom_j"] = 0
    status, payload = client.patch("/api/structure", {"structure": structure})
    assert status == 400 and "site label" in payload["error"]["message"], payload


@pytest.mark.parametrize("fixture", ["uxd", "rigaku_nims.ras", "panalytical_powder.xrdml"])
def test_a_header_wavelength_reaches_the_hint_with_its_printed_digits(tmp_path, fixture):
    """The hint's reach is the file's own printing (WP-2006 Ruling 13), so a
    reader hands the token on.  A synchrotron header ``0.70000`` read through
    ``float`` arrived as ``0.7``, whose half-digit reach of 0.05 Å took in Mo
    Kα and pre-filled a Bragg-Brentano Mo preset; as printed it is no tube's
    line."""
    import rietx as rx
    from rietx.gui.imports import suggest_instrument
    from tests.test_readers import write_uxd

    if fixture == "uxd":
        p = write_uxd(tmp_path / "sync.uxd", [dict(
            drive="COUPLED", marker="_2THETACOUNTS", steptime=1.0,
            rows=[(10.0 + 0.02 * i, c) for i, c in enumerate([3, 5, 8, 6])])],
            anode="", wl1=0.7)
        text = p.read_text(encoding="utf-8").replace("_ANODE=''\n", "")
    else:
        text = (Path(__file__).parent / "data" / fixture).read_text(encoding="utf-8")
        for stated in ('"1.540593"', ">1.5405980<"):
            text = text.replace(stated, stated[0] + "0.70000" + stated[-1])
        text = "\n".join(line for line in text.splitlines()
                         if "HW_XG_TARGET_NAME" not in line and "<anode" not in line
                         and "anodeMaterial" not in line)
        p = tmp_path / fixture
    p.write_text(text, encoding="utf-8")
    metadata = rx.read_pattern(p).metadata
    assert metadata["wavelength"] in ("0.70000", "0.700000")
    assert metadata.get("anode") is None
    hint = suggest_instrument(metadata)
    assert hint["preset"] == "debye_scherrer" and hint["wavelength"] == 0.7


# ----------------------------------------------------------------------
# the value popover's `=` (WP-2378 row 94)
# ----------------------------------------------------------------------
def test_a_typed_formula_reads_as_a_value_a_linear_tie_or_a_formula_tie(
        blank, tmp_path, pattern_file):
    """The three readings of `gui.formula.read`, each through its own verb.

    Names are a user variable, a full path, a path in the only phase and an
    atom's label with a field; a formula linear in its names is a tie, numbers alone
    a value, and anything else a formula over user variables.
    """
    from rietx.gui import formula

    session, _ = blank
    project = _open(session, tmp_path / "formula.rex", pattern_file)
    ref = project.refinement
    ref.add_variable("B0", 0.7)
    read = formula.read

    assert read(ref, "phases.0.atoms.B.biso", "= 2*0.25").kind == "value"
    one = read(ref, "phases.0.atoms.B.biso", "= La.biso")
    assert (one.kind, one.terms, one.offset) == (
        "linear", {"phases.0.atoms.La.biso": 1.0}, 0.0)
    assert read(ref, "phases.0.atoms.B.occ", "1 - phases.0.atoms.La.occ").terms == {
        "phases.0.atoms.La.occ": -1.0}
    assert read(ref, "phases.0.atoms.B.biso", "= 2*B0 + 0.1").terms == {"vars.B0": 2.0}
    assert read(ref, "phases.0.atoms.B.occ", "= scale").terms == {"phases.0.scale": 1.0}
    curve = read(ref, "phases.0.atoms.B.biso", "= B0 * exp(B0)")
    assert (curve.kind, curve.expression) == ("expression", "B0 * exp(B0)")
    assert curve.call() == 'ref.tie("phases.0.atoms.B.biso", expression="B0 * exp(B0)")'

    for text, words in [("= La.biso * La.biso", "may name user variables only"),
                        ("= nothing", "no user variable called nothing"),
                        ("= nothing.biso", "no parameter called nothing.biso"),
                        ("= B0 +", "Can't read the formula at character 7"),
                        ("= La.occ + )", "Can't read the formula at character 12"),
                        ("=", "Type a formula"),
                        ("= B.biso + 1", "can't follow itself")]:
        with pytest.raises(formula.FormulaRefused, match=words):
            read(ref, "phases.0.atoms.B.biso", text)

    # a sum of two parameters is a linear tie with two sources (the
    # maintainer's round-3 question, 2026-12-18); a bare label names no
    # value, so the refusal names the field it may mean and offers no
    # variable called after an atom
    two = read(ref, "phases.0.scale", "= (La.biso + B.biso)/2")
    assert (two.kind, two.terms) == (
        "linear", {"phases.0.atoms.La.biso": 0.5, "phases.0.atoms.B.biso": 0.5})
    for path, field in [("phases.0.atoms.B.occ", "occ"), ("phases.0.atoms.B.biso", "biso"),
                        ("phases.0.scale", "occ")]:
        with pytest.raises(formula.FormulaRefused) as refused:
            read(ref, path, "= 1 - La")
        assert str(refused.value) == f"La is an atom. Name one of its values, such as La.{field}."
        assert refused.value.code is None
    # a name matching a label only with case folded is still a variable to
    # create, so `b` in LaB6 keeps its Create offer
    with pytest.raises(formula.FormulaRefused) as refused:
        read(ref, "phases.0.scale", "= 2*b")
    assert refused.value.code == "UNKNOWN_VARIABLE" and refused.value.target == "vars.b"


def test_the_popover_ties_a_value_to_a_new_variable_and_unties_it(
        blank, tmp_path, pattern_file):
    """`PATCH /api/params`'s `variables` and `ties` arms, one Apply each way.

    The variable is declared first, so the tie in the same Apply can read
    it, and each verb commits its own node.  Untie and remove come back in
    one Apply too: the tie is released before the variable goes.  A refused
    formula leaves the model and the history as they were.
    """
    session, client = blank
    project = _open(session, tmp_path / "tiearms.rex", pattern_file)
    nodes = len(project.history.nodes)

    status, payload = client.post("/api/params/formula", {
        "path": "phases.0.atoms.B.biso", "formula": "= Bm",
        "variables": {"Bm": {"value": 0.9}}})
    assert status == 200, payload
    assert payload["kind"] == "linear" and payload["value"] == pytest.approx(0.9)
    assert len(project.history.nodes) == nodes   # nothing committed

    status, payload = client.patch("/api/params", {
        "variables": {"Bm": {"value": 0.9}},
        "ties": {"phases.0.atoms.B.biso": "= Bm"},
        "vary": {"vars.Bm": True}})
    assert status == 200, payload
    rows = {r["path"]: r for r in payload["parameters"]}
    assert rows["vars.Bm"]["vary"]
    tie = rows["phases.0.atoms.B.biso"]["tie"]
    assert tie["user"] and tie["terms"] == [["vars.Bm", 1.0]]
    assert rows["phases.0.atoms.B.biso"]["value"] == pytest.approx(0.9)
    assert payload["changed"]["ties"]["phases.0.atoms.B.biso"]["call"] == (
        'ref.tie("phases.0.atoms.B.biso", "vars.Bm")')
    kinds = [n.action.kind for n in project.history.nodes.values()][nodes:]
    assert kinds[:2] == ["set_variable", "set_tie"], kinds

    # a formula typed over a user tie replaces it, at the check and at Apply
    status, payload = client.post("/api/params/formula", {
        "path": "phases.0.atoms.B.biso", "formula": "= 2*Bm"})
    assert status == 200 and payload["value"] == pytest.approx(1.8), payload
    status, payload = client.patch("/api/params", {
        "ties": {"phases.0.atoms.B.biso": "= 2*Bm"}})
    assert status == 200, payload
    assert payload["changed"]["ties"]["phases.0.atoms.B.biso"]["untied"]
    rows = {r["path"]: r for r in payload["parameters"]}
    assert rows["phases.0.atoms.B.biso"]["tie"]["terms"] == [["vars.Bm", 2.0]]
    status, payload = client.post("/api/params/formula", {
        "path": "phases.0.atoms.X1.biso", "formula": "= 10^400"})
    assert status == 400 and "no finite" in payload["error"]["message"], payload

    head = project.refinement._head_id
    status, payload = client.patch("/api/params", {
        "ties": {"phases.0.atoms.La.biso": "= Bm * Bm + phases.0.atoms.La.occ"}})
    assert status == 400, payload
    assert "may name user variables only" in payload["error"]["message"]
    # the parameter it names is the second path at fault, the one the
    # popover's "Make … a user variable" makes a variable
    assert payload["error"]["code"] == "PARAMETER_IN_FORMULA"
    assert payload["error"]["where"] == ["phases.0.atoms.La.biso", "phases.0.atoms.La.occ"]
    assert project.refinement._head_id == head

    status, payload = client.patch("/api/params", {
        "variables": {"Bm": None}, "ties": {"phases.0.atoms.B.biso": None}})
    assert status == 200, payload
    rows = {r["path"]: r for r in payload["parameters"]}
    assert "vars.Bm" not in rows and rows["phases.0.atoms.B.biso"]["tie"] is None


def test_a_formula_naming_nothing_offers_the_variable_it_would_create(
        blank, tmp_path, pattern_file):
    """The popover's `Create <name>` reads the refusal's code and second path.

    A bare name nothing defines is a user variable not yet made; a dotted
    one is a parameter that does not exist, and offers nothing.  The name
    list reads the functions a formula may call off `GET /api/params`.
    """
    session, client = blank
    _open(session, tmp_path / "unknown.rex", pattern_file)
    status, payload = client.post("/api/params/formula", {
        "path": "phases.0.atoms.B.biso", "formula": "= 2*Bnew"})
    assert status == 400, payload
    assert payload["error"]["code"] == "UNKNOWN_VARIABLE"
    assert payload["error"]["message"] == "There is no user variable called Bnew."
    assert payload["error"]["where"] == ["phases.0.atoms.B.biso", "vars.Bnew"]
    status, payload = client.post("/api/params/formula", {
        "path": "phases.0.atoms.B.biso", "formula": "= Q.biso"})
    assert status == 400 and payload["error"]["code"] == "MODEL_REFUSED", payload
    assert payload["error"]["where"] == ["phases.0.atoms.B.biso"]
    functions = client.get("/api/params")[1]["functions"]
    assert {"exp", "sqrt", "debye"} <= set(functions)
    assert not {"harmonic", "orbit_mean"} & set(functions)   # a peak equation's own


def test_make_equal_ties_a_group_to_its_first_path_in_one_node(
        blank, tmp_path, pattern_file):
    """`PATCH /api/params`'s `equal` arm is `tie_equal`, after the values.

    One group is one `set_tie` node.  A value that already follows a formula
    is released first and follows the group after.  A refusal leaves the
    model and the history as they were.
    """
    session, client = blank
    project = _open(session, tmp_path / "equal.rex", pattern_file)
    status, payload = client.patch("/api/params", {
        "variables": {"Bm": {"value": 0.5}},
        "ties": {"phases.0.atoms.B.biso": "= Bm"}})
    assert status == 200, payload
    nodes = len(project.history.nodes)
    status, payload = client.patch("/api/params", {
        "values": {"phases.0.atoms.La.biso": 0.4},
        "equal": [["phases.0.atoms.La.biso", "phases.0.atoms.B.biso"]]})
    assert status == 200, payload
    rows = {r["path"]: r for r in payload["parameters"]}
    tie = rows["phases.0.atoms.B.biso"]["tie"]
    assert tie["user"] and tie["terms"] == [["phases.0.atoms.La.biso", 1.0]], tie
    assert rows["phases.0.atoms.B.biso"]["value"] == pytest.approx(0.4)
    assert payload["changed"]["equal"] == [{
        "source": "phases.0.atoms.La.biso", "followers": ["phases.0.atoms.B.biso"],
        "untied": ["phases.0.atoms.B.biso"]}]
    kinds = [n.action.kind for n in project.history.nodes.values()][nodes:]
    assert kinds == ["set_value", "set_tie", "set_tie"], kinds   # values, untie, the group

    head = project.refinement._head_id
    # a source that itself follows a tie carries no freedom of its own
    status, payload = client.patch("/api/params", {
        "equal": [["phases.0.atoms.B.biso", "phases.0.atoms.La.occ"]]})
    assert status == 400, payload
    assert project.refinement._head_id == head
    status, payload = client.patch("/api/params", {"equal": [["phases.0.atoms.La.biso"]]})
    assert status == 400 and "source first" in payload["error"]["message"], payload


def test_a_variables_limits_change_keeps_what_reads_it(blank, tmp_path, pattern_file):
    """A declared variable's limits change through `remove_variable` and
    `add_variable` in one Apply (no verb sets them; a new one is the
    maintainer's call).  What a person would notice is kept: the linear tie
    and the formula tie that read it, its free flag, its value, and every
    other variable.  Only the bounds differ, and each step is a node.  A
    value outside the new limits is refused, and nothing moves.
    """
    session, client = blank
    project = _open(session, tmp_path / "varlimits.rex", pattern_file)
    status, payload = client.patch("/api/params", {
        "variables": {"Bm": {"value": 0.5}, "Bo": {"value": 0.25, "min": 0.0}},
        "ties": {"phases.0.atoms.B.biso": "= 2*Bm + 0.1",
                 "phases.0.atoms.La.biso": "= Bm * exp(Bo)"},
        "vary": {"vars.Bm": True}})
    assert status == 200, payload
    ref = project.refinement
    before = ref.snapshot().model_dump(mode="json")
    rows_before = {r["path"]: r for r in payload["parameters"]}
    assert rows_before["vars.Bo"]["lo"] == 0.0

    status, payload = client.patch("/api/params", {
        "variables": {"Bm": {"value": 0.5, "min": 0.0, "max": 3.0}}})
    assert status == 200, payload
    after = ref.snapshot().model_dump(mode="json")
    rows = {r["path"]: r for r in payload["parameters"]}
    assert (rows["vars.Bm"]["lo"], rows["vars.Bm"]["hi"]) == (0.0, 3.0)
    assert rows["vars.Bm"]["vary"] and rows["vars.Bm"]["value"] == pytest.approx(0.5)
    assert after["ties"] == before["ties"]
    for name in ("Bm", "Bo"):
        b, a = before["variables"][name], after["variables"][name]
        assert {k: v for k, v in a.items() if k not in ("min", "max")} == \
               {k: v for k, v in b.items() if k not in ("min", "max")}, name
    for path in ("phases.0.atoms.La.biso", "phases.0.atoms.B.biso"):
        assert rows[path]["value"] == pytest.approx(rows_before[path]["value"])
        assert rows[path]["tie"] == rows_before[path]["tie"]
    assert set(after["free_paths"]) == set(before["free_paths"])
    # and nothing else in the working state moved: structure, instrument,
    # holds, ties, the free set's membership
    for state in (before, after):
        state["free_paths"] = sorted(state["free_paths"])
        for spec in state["variables"].values():
            spec.pop("min"), spec.pop("max")
    assert after == before
    calls = payload["changed"]["variables"]["Bm"]["calls"]
    assert calls[1:3] == ['ref.remove_variable("Bm")',
                          # the tick above set it to refine (WP-2341)
                          'ref.add_variable("Bm", 0.5, vary=True, min=0.0, max=3.0)'], calls

    head = ref._head_id
    status, payload = client.patch("/api/params", {
        "variables": {"Bm": {"value": 0.5, "min": 1.0, "max": 3.0}}})
    assert status == 400, payload
    assert payload["error"]["where"] == ["vars.Bm"]
    assert ref._head_id == head
    # a second declaration without limits is no limits change: refused, as
    # before, never a silent drop of the stored ones
    status, payload = client.patch("/api/params", {"variables": {"Bo": {"value": 0.3}}})
    assert status == 400 and "already exists" in payload["error"]["message"], payload
    assert ref._head_id == head

    # declared free and fixed since: it stays fixed through a limits change
    ref.add_variable("Bf", 0.2, vary=True)
    ref.set_vary("vars.Bf", False)
    status, payload = client.patch("/api/params", {
        "variables": {"Bf": {"value": 0.2, "min": 0.0}}})
    assert status == 200, payload
    assert not {r["path"]: r for r in payload["parameters"]}["vars.Bf"]["vary"]



def test_typed_names_land_with_the_rest_of_the_apply(blank, tmp_path, pattern_file):
    """An atom's label and species are one arm of the Parameters Apply (WP-2388).

    Both are typed in the atom's row and wait for Apply beside its numbers, so
    they land as one ``edit_model`` node after the other arms' nodes.  A tie
    and a hold on a renamed atom keep it.
    """
    session, client = blank
    project = _open(session, tmp_path / "names.rex", pattern_file)
    biso = "phases.0.atoms.B.biso"
    assert client.patch("/api/params", {
        "ties": {biso: "= phases.0.atoms.La.biso"},
        "hold": {"phases.0.atoms.B.occ": True}})[0] == 200
    nodes = len(project.history.nodes)

    status, out = client.patch("/api/params", {
        "values": {"phases.0.atoms.La.biso": 0.41},
        "atoms": {"phases.0.atoms.B": {"label": " B2 ", "species": "C"}}})
    assert status == 200, out
    assert out["changed"]["atoms"] == {
        "phases.0.atoms.B": {"label": " B2 ", "species": "C"}}
    assert [n.action.kind for n in project.history.nodes.values()][nodes:] == [
        "set_value", "edit_model"]
    atom = project.refinement.structure.phases[0].atoms[1]
    assert (atom.label, atom.species) == ("B2", "C")
    rows = {r["path"]: r for r in out["parameters"]}
    biso = "phases.0.atoms.B2.biso"                      # the row took the new name
    assert rows[biso]["tie"]["user"] and rows[biso]["value"] == pytest.approx(0.41)
    # the hold is the atom's own refine setting, ``False`` (WP-2341)
    assert atom.occ.vary is False


@pytest.mark.parametrize("field, text, says", [
    ("label", "", "An atom needs a label."),
    ("label", "B.1", "uses only the letters"),
    ("label", "O(1)", "uses only the letters"),
    ("label", "Ö1", "uses only the letters"),
    ("label", "7", "not a digit"),
    ("label", "La", "is called La"),
    ("species", "Xx", "No form factor for 'Xx'"),
    ("species", "", "Type an element or an ion"),
])
def test_a_refused_name_is_refused_at_the_check_and_at_apply(
        blank, tmp_path, pattern_file, field, text, says):
    """``POST /api/params/atoms`` answers before Apply, in the same words, and
    each refusal names the field the panel draws red (WP-2388)."""
    session, client = blank
    project = _open(session, tmp_path / "refused.rex", pattern_file)
    before = _untouched(project)
    assert project.refinement.structure.phases[0].atoms[0].label == "La"
    atoms = {"phases.0.atoms.B": {field: text}}
    for status, payload in (client.post("/api/params/atoms", {"atoms": atoms}),
                            client.patch("/api/params", {"atoms": atoms, "values": {
                                "phases.0.atoms.La.biso": 0.41}})):
        assert status == 400, payload
        assert says in payload["error"]["message"]
        assert payload["error"]["where"] == [f"phases.0.atoms.B.{field}"]
        assert payload["error"]["details"][0]["arm"] == "atoms"
    assert _untouched(project) == before


def test_the_name_check_commits_nothing_and_refuses_what_it_cannot_read(
        blank, tmp_path, pattern_file):
    session, client = blank
    project = _open(session, tmp_path / "check.rex", pattern_file)
    before = _untouched(project)
    assert client.post("/api/params/atoms", {
        "atoms": {"phases.0.atoms.B": {"label": "B9", "species": "B3+"}}})[0] == 200
    assert client.post("/api/params/atoms", {
        "atoms": {"phases.0.atoms.X9": {"label": "B9"}}})[0] == 404
    for bad in ({"phases.0.atoms.B": {"x": "0.1"}}, {"phases.0.atoms.B": {}},
                {"phases.0.atoms.B": "B9"}, {"phases.0.atoms.B": {"label": 3}}):
        assert client.post("/api/params/atoms", {"atoms": bad})[0] == 400
    # a swap in one edit would carry each atom's holds and ties to the other
    assert client.post("/api/params/atoms", {"atoms": {
        "phases.0.atoms.La": {"label": "B"}, "phases.0.atoms.B": {"label": "La"}}})[0] == 400
    assert _untouched(project) == before


def test_a_rename_reaches_the_records_that_name_atoms_by_label():
    """A rigid body lists its members by label, in five places (WP-2388)."""
    from rietx.crystallography.bodies import body_from_atoms
    from rietx.gui.session import _named_structure
    from rietx.schemas.structure import BodyTorsion

    structure, instrument = perturbed_models()
    phase = structure.phases[0]
    one = phase.atoms[1]
    phase.atoms = [phase.atoms[0], *(
        one.model_copy(deep=True, update={
            "label": f"B{k}", "x": rx.Parameter(value=0.2 + 0.1 * k),
            "y": rx.Parameter(value=0.3 + 0.05 * k * k), "z": rx.Parameter(value=0.1 * k)})
        for k in range(1, 5))]
    body = body_from_atoms(phase, ["B1", "B2", "B3", "B4"], "unit")
    body.torsions = [BodyTorsion(name="t", axis=("B1", "B2"), moves=["B3"])]
    phase.rigid_bodies = [body]
    renamed = _named_structure(SimpleNamespace(structure=structure, instrument=instrument), {
        "phases.0.atoms.B1": {"label": "C1"}, "phases.0.atoms.B3": {"label": "C3"}})
    moved = renamed.phases[0].rigid_bodies[0]
    assert moved.atoms == ["C1", "B2", "C3", "B4"]
    assert moved.torsions[0].axis == ("C1", "B2") and moved.torsions[0].moves == ["C3"]
    assert structure.phases[0].rigid_bodies[0].atoms[0] == "B1"   # a copy


@pytest.mark.parametrize("text, xray, neutron", [
    ("Pu", True, False),      # an X-ray form factor, no natural-abundance b
    ("Fe+3", False, True),    # the sign-first charge the neutron table reads
    ("Ca2+", True, True),
])
def test_a_species_is_looked_up_for_the_projects_own_radiation(text, xray, neutron):
    """The fit reads neutron scattering lengths on a neutron source, so the name
    check does too (WP-2388)."""
    from rietx.gui.session import GuiError, _named_structure

    structure, _ = perturbed_models()
    for kind, takes in (("xray_cw", xray), ("neutron_cw", neutron), ("neutron_tof", neutron)):
        ref = SimpleNamespace(structure=structure, instrument=SimpleNamespace(
            source=SimpleNamespace(kind=kind)))
        typed = {"phases.0.atoms.B": {"species": text}}
        if takes:
            assert _named_structure(ref, typed).phases[0].atoms[1].species == text
        else:
            with pytest.raises(GuiError, match="form factor" if kind == "xray_cw"
                               else "scattering length"):
                _named_structure(ref, typed)


def test_an_edit_wakes_the_state_stream(blank, tmp_path, pattern_file):
    """The window learns the head from the state frame (WP-2393).  Left to the
    stream's own timeout, ⌘Z within a second of an edit restored the model and
    left the edit on screen."""
    session, client = blank
    _open(session, tmp_path / "wake.rex", pattern_file)
    _, cursor, _, key = session.follow(0, "", timeout=0)
    got: list = []
    # 60 s is a runaway guard: the edit wakes it in milliseconds
    waiting = threading.Thread(
        target=lambda: got.append(session.follow(cursor, key, timeout=60)), daemon=True)
    waiting.start()
    status, answer = client.post("/api/structure/method", {"phase": 0, "method": "pawley"})
    assert status == 200, answer
    waiting.join(20)
    assert got, "the edit left the stream asleep"
    assert got[0][2]["head"] == answer["node_id"]
