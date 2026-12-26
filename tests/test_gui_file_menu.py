"""WP-2133: the File menu's routes — copy, rename, move, close, and export elsewhere.

The maintainer's save model A (2026-11-07): work saves itself, so the File
menu acts on the project's *folder*. Each verb is checked over HTTP for what it
does and for each refusal: an existing destination (409, never replaced), a
destination outside the folder browser's roots, a name that is not one folder
name, a folder moved into itself, and a run in flight (409, outranking every
other refusal).

The browsable roots are the home directory and the working directory, which a
pytest ``tmp_path`` is under neither of, so each test narrows them to its own
``tmp_path``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import rietx as rx
from rietx.gui import GuiSession
from tests.test_gui_server import Client, _project, _start


@pytest.fixture
def served(tmp_path, monkeypatch):
    """A served session over a fresh project, its roots confined to ``tmp_path``."""
    from tests.test_project import _write_xye
    from tests.test_refine_synthetic import synthesize

    root = tmp_path.resolve()
    monkeypatch.setattr(GuiSession, "_fs_roots", lambda self: [root])
    (root / "data").mkdir()
    data = _write_xye(root / "data" / "synth.xye", synthesize())
    (root / "work").mkdir()
    _project(root / "work" / "sample.rex", data)
    session = GuiSession(state_dir=root / "state")
    session.project_open({"path": str(root / "work" / "sample.rex")})
    httpd = _start(session)
    try:
        yield session, Client(httpd.server_address[1], httpd.key.value), root
    finally:
        session.close()
        httpd.shutdown()
        httpd.server_close()


def _recent_paths(session) -> list[str]:
    return [row["path"] for row in session.recent()]


def test_save_a_copy_copies_the_folder_with_its_history_and_stays(served):
    session, client, root = served
    (root / "copies").mkdir()
    status, payload = client.post("/api/project/copy",
                                  {"directory": str(root / "copies"), "name": "sample copy"})
    assert status == 200, payload
    copy = root / "copies" / "sample copy.rex"
    assert payload["path"] == str(copy)
    original = root / "work" / "sample.rex"
    assert (copy / "history.jsonl").read_bytes() == (original / "history.jsonl").read_bytes()
    # the copy is a project of its own, and the window kept the one it had
    assert rx.Project.open(copy).refinement.structure.phases
    assert session.project.path == original
    assert client.get("/api/project")[1]["path"] == str(original)


def test_a_copy_refuses_an_existing_folder_a_bad_name_and_a_foreign_folder(served, tmp_path_factory):
    session, client, root = served
    (root / "copies" / "taken.rex").mkdir(parents=True)
    marker = root / "copies" / "taken.rex" / "keep.txt"
    marker.write_text("mine", encoding="utf-8")
    status, payload = client.post("/api/project/copy",
                                  {"directory": str(root / "copies"), "name": "taken"})
    assert status == 409 and payload["error"]["code"] == "DESTINATION_EXISTS", payload
    assert marker.read_text(encoding="utf-8") == "mine"      # never replaced

    for name in ("", "  ", "../escape", "a/b", "a\\b", ".hidden"):
        status, payload = client.post("/api/project/copy",
                                      {"directory": str(root / "copies"), "name": name})
        assert status == 400 and payload["error"]["where"] == ["name"], (name, payload)

    elsewhere = tmp_path_factory.mktemp("outside-the-roots")
    status, payload = client.post("/api/project/copy",
                                  {"directory": str(elsewhere), "name": "x"})
    assert status == 400 and payload["error"]["where"] == ["directory"], payload
    assert not list(elsewhere.iterdir())

    status, payload = client.post("/api/project/copy", {
        "directory": str(root / "work" / "sample.rex"), "name": "inside"})
    assert status == 400 and "into itself" in payload["error"]["message"], payload


def test_rename_moves_the_folder_and_the_history_follows(served):
    session, client, root = served
    old = root / "work" / "sample.rex"
    status, payload = client.post("/api/project/rename", {"name": "renamed"})
    assert status == 200, payload
    new = root / "work" / "renamed.rex"
    assert payload["path"] == str(new) and not old.exists()
    assert _recent_paths(session) == [str(new)]
    # a later node is appended to the log where it now lives
    before = len((new / "history.jsonl").read_text(encoding="utf-8").splitlines())
    status, _ = client.patch("/api/params", {"vary": {"phases.*.scale": True}})
    assert status == 200
    after = len((new / "history.jsonl").read_text(encoding="utf-8").splitlines())
    assert after > before
    assert rx.Project.open(new).refinement.structure.phases
    # the same name is no change and no error; ".rex" typed or not is one name
    assert client.post("/api/project/rename", {"name": "renamed.rex"})[0] == 200


def test_rename_refuses_an_existing_folder_and_a_bad_name(served):
    session, client, root = served
    (root / "work" / "other.rex").mkdir()
    status, payload = client.post("/api/project/rename", {"name": "other"})
    assert status == 409 and payload["error"]["code"] == "DESTINATION_EXISTS", payload
    for name in ("../up", "a/b", ".dot", ""):
        status, payload = client.post("/api/project/rename", {"name": name})
        assert status == 400, (name, payload)
    assert session.project.path == root / "work" / "sample.rex"


def test_move_keeps_the_name_and_refuses_what_it_must(served, tmp_path_factory):
    session, client, root = served
    (root / "moved").mkdir()
    status, payload = client.post("/api/project/move", {"directory": str(root / "moved")})
    assert status == 200, payload
    new = root / "moved" / "sample.rex"
    assert payload["path"] == str(new) and (new / "project.json").is_file()
    assert _recent_paths(session) == [str(new)]

    (root / "busy" / "sample.rex").mkdir(parents=True)
    status, payload = client.post("/api/project/move", {"directory": str(root / "busy")})
    assert status == 409 and payload["error"]["code"] == "DESTINATION_EXISTS", payload

    status, payload = client.post("/api/project/move", {"directory": str(new / "exports")})
    assert status == 400, payload

    status, payload = client.post("/api/project/move",
                                  {"directory": str(tmp_path_factory.mktemp("not-a-root"))})
    assert status == 400 and payload["error"]["where"] == ["directory"], payload
    assert session.project.path == new


def test_move_keeps_a_folder_name_without_the_suffix(served):
    """A project the Python API made may lack ``.rex``; a move must not rename it."""
    session, client, root = served
    plain = root / "work" / "plain"
    _project(plain, root / "data" / "synth.xye")
    session.project_open({"path": str(plain)})
    (root / "moved").mkdir()
    status, payload = client.post("/api/project/move", {"directory": str(root / "moved")})
    assert status == 200, payload
    assert payload["path"] == str(root / "moved" / "plain")
    assert (root / "moved" / "plain" / "project.json").is_file()


def test_a_case_only_rename_is_not_refused_as_an_existing_folder(served):
    session, client, root = served
    probe = root / "work" / "SAMPLE.rex"
    if not probe.exists():
        pytest.skip("a case-sensitive volume: the two names are two folders")
    draft = {"edits": {"phases.0.cell.a": 4.2}}
    client.request("PUT", "/api/recovery",
                   {"project": str(root / "work" / "sample.rex"), "draft": draft})
    status, payload = client.post("/api/project/rename", {"name": "Sample"})
    assert status == 200, payload
    assert Path(payload["path"]).name == "Sample.rex"
    assert [p.name for p in (root / "work").iterdir()] == ["Sample.rex"]
    # the pending edits follow the folder (WP-2143)
    assert client.get("/api/recovery")[1]["draft"] == draft


def test_project_doc_path_is_absolute_for_a_relative_open(served, monkeypatch):
    """`rietx gui sample.rex` opens a relative path, and the File menu reads
    the folder a copy starts in off this string."""
    session, client, root = served
    monkeypatch.chdir(root / "work")
    session.project_open({"path": "sample.rex"})
    assert client.get("/api/project")[1]["path"] == str(root / "work" / "sample.rex")


def test_close_empties_the_session_and_the_next_launch_starts_on_the_start_screen(served):
    session, client, root = served
    path = str(root / "work" / "sample.rex")
    status, payload = client.post("/api/project/close")
    assert status == 200 and payload == {"closed": path}
    status, payload = client.get("/api/project")
    assert status == 409 and payload["error"]["code"] == "NO_PROJECT"
    assert session.recent()[0]["closed"] is True

    again = GuiSession(state_dir=root / "state")
    assert again.reopen_last() is None and again.project is None
    # opening it again clears the mark, so a quit with it open reopens it
    again.project_open({"path": path})
    third = GuiSession(state_dir=root / "state")
    assert third.reopen_last() == path
    for s in (again, third):
        s.close()


def test_clear_the_recent_list(served):
    session, client, _ = served
    assert session.recent()
    status, payload = client.post("/api/recent/clear")
    assert status == 200 and payload == {"recent": []}
    assert session.recent() == []
    assert session.project is not None      # the list only


def test_export_into_a_chosen_folder_asks_before_replacing(served, tmp_path_factory):
    session, client, root = served
    status, payload = client.post("/api/export/instrument_profile", {
        "directory": str(root / "data"), "filename": "lab.json"})
    assert status == 200, payload
    target = root / "data" / "lab.json"
    assert payload["path"] == str(target) and target.is_file()

    target.write_text("{}", encoding="utf-8")
    status, payload = client.post("/api/export/instrument_profile", {
        "directory": str(root / "data"), "filename": "lab.json"})
    assert status == 409 and payload["error"]["code"] == "DESTINATION_EXISTS", payload
    assert payload["error"]["where"] == ["filename"]
    assert target.read_text(encoding="utf-8") == "{}"
    status, _ = client.post("/api/export/instrument_profile", {
        "directory": str(root / "data"), "filename": "lab.json", "overwrite": True})
    assert status == 200 and target.read_text(encoding="utf-8") != "{}"

    for filename in ("../up.json", ".hidden", "a/b.json", "300 K: a.json", "nul.json"):
        status, payload = client.post("/api/export/instrument_profile", {
            "directory": str(root / "data"), "filename": filename})
        assert status == 400 and payload["error"]["where"] == ["filename"], (filename, payload)
    status, payload = client.post("/api/export/instrument_profile", {
        "directory": str(tmp_path_factory.mktemp("not-a-root")), "filename": "x.json"})
    assert status == 400 and payload["error"]["where"] == ["directory"], payload
    # a write the folder refuses is a refusal the dialog shows, never a 500
    (root / "data" / "taken.json").mkdir()
    status, payload = client.post("/api/export/instrument_profile", {
        "directory": str(root / "data"), "filename": "taken.json", "overwrite": True})
    assert status == 400 and payload["error"]["where"] == ["directory"], payload
    # without a folder it goes to exports/ as before, replacing its namesake
    assert client.post("/api/export/instrument_profile")[0] == 200
    assert client.post("/api/export/instrument_profile")[0] == 200


def test_the_folder_the_menu_starts_in_is_one_the_server_accepts(served, monkeypatch, tmp_path):
    """A project outside the two roots had its own folder suggested, and Export then refused it."""
    session, client, root = served
    assert client.get("/api/project")[1]["save_in"] == str(root / "work")
    home = root / "home"
    home.mkdir()
    monkeypatch.setattr(GuiSession, "_fs_roots", lambda self: [home])
    save_in = client.get("/api/project")[1]["save_in"]
    assert save_in == str(home)
    status, payload = client.post("/api/export/instrument_profile",
                                  {"directory": save_in, "filename": "profile.json"})
    assert status == 200 and payload["path"] == str(home / "profile.json")
    status, payload = client.post("/api/export/instrument_profile",
                                  {"directory": str(root / "work"), "filename": "profile.json"})
    assert status == 400 and payload["error"]["where"] == ["directory"]
    assert f"Choose {home} (your home folder), or a folder inside it" in payload["error"]["message"]


def test_the_console_script_is_written_as_the_page_sent_it(served):
    """WP-2212. The page holds the session's calls, so the request carries the
    script and the server writes it under the destination rules every export
    keeps; a request without the text is refused, never an empty file."""
    session, client, root = served
    text = "import rietx as rx\np = rx.Project.open('x')\n"
    status, payload = client.post("/api/export/script", {
        "directory": str(root / "data"), "filename": "sample.py", "script": text})
    assert status == 200, payload
    assert (root / "data" / "sample.py").read_text(encoding="utf-8") == text
    status, payload = client.post("/api/export/script", {
        "directory": str(root / "data"), "filename": "sample.py", "script": text})
    assert status == 409 and payload["error"]["code"] == "DESTINATION_EXISTS", payload
    status, payload = client.post("/api/export/script", {"filename": "empty.py"})
    assert status == 400 and payload["error"]["where"] == ["script"], payload
    assert not (session.project.exports_dir / "empty.py").exists()


def test_every_file_menu_verb_refuses_while_a_run_is_in_flight(served):
    """The 409 contract, which outranks body validation: each body here is
    invalid, so a 400 would mean the state check came second."""
    session, client, root = served
    session._state = "running"
    try:
        for path, body in (("/api/project/copy", {}), ("/api/project/rename", {}),
                           ("/api/project/move", {}), ("/api/project/close", None),
                           ("/api/export/instrument_profile", {"directory": "/nowhere"})):
            status, payload = client.post(path, body)
            assert status == 409, (path, status, payload)
            assert payload["error"]["code"] == "RUN_IN_FLIGHT", (path, payload)
    finally:
        session._state = "idle"
    assert session.project.path == root / "work" / "sample.rex"


def test_the_menus_export_kinds_are_the_servers():
    """`lib/filemenu.ts` names each export kind with its default file name. A
    kind the server adds, or a default it renames, fails here until the menu
    follows, since the menu cannot import Python."""
    import re

    from rietx.gui.session import EXPORT_DEFAULTS

    text = (Path(__file__).parents[1] / "gui" / "src" / "lib" / "filemenu.ts").read_text(
        encoding="utf-8")
    kinds = dict(re.findall(r'kind: "(\w+)",[^}]*?file: "([^"]+)"', text))
    assert kinds == EXPORT_DEFAULTS
    # each gate's flag names the server's set: `modelOnly` is
    # `_EXPORT_MODEL_ONLY`, and `series` is `_EXPORT_SERIES` (WP-2243 task 12)
    from rietx.gui.session import _EXPORT_MODEL_ONLY, _EXPORT_SERIES

    assert set(re.findall(r'kind: "(\w+)",[^}]*?modelOnly: true', text)) == _EXPORT_MODEL_ONLY
    assert set(re.findall(r'kind: "(\w+)",[^}]*?series: true', text)) == _EXPORT_SERIES


# --- WP-2378: Show in Finder, and exports for other programs -----------------


@pytest.mark.parametrize("platform, command", [
    ("darwin", ["open", "-R", "{p}"]),
    ("win32", ["explorer", "/select,", "{p}"]),
    ("linux", ["xdg-open", "{parent}"]),
])
def test_reveal_runs_the_platforms_own_command_on_the_open_project(
        served, monkeypatch, platform, command):
    """The maintainer's note of 2026-12-17: "We should have show in Finder. Or
    show location, I guess, for Windows or Linux." The route takes no path
    from the request: a path in the body is refused, and the command names
    the open project's own folder."""
    import rietx.gui.session as gui_session

    session, client, root = served
    ran: list[list[str]] = []
    monkeypatch.setattr(gui_session.sys, "platform", platform)
    monkeypatch.setattr(gui_session.subprocess, "Popen",
                        lambda cmd, **kw: ran.append(cmd))
    assert client.post("/api/project/reveal", {"path": "/etc"})[0] == 400 and not ran
    status, payload = client.post("/api/project/reveal")
    assert status == 200, payload
    project = root / "work" / "sample.rex"
    want = [part.format(p=project, parent=project.parent) for part in command]
    assert ran == [want] and payload["command"] == want
    assert payload["path"] == str(project) and payload["scratch_of"] is None


def test_reveal_answers_while_a_run_is_in_flight_and_refuses_without_a_project(
        served, monkeypatch):
    """Showing a folder changes nothing, so a run does not refuse it; a missing
    file manager is a refusal the page shows, never a 500."""
    import rietx.gui.session as gui_session

    session, client, root = served
    monkeypatch.setattr(gui_session.subprocess, "Popen", lambda cmd, **kw: None)
    session._state = "running"
    try:
        assert client.post("/api/project/reveal")[0] == 200
    finally:
        session._state = "idle"

    def missing(cmd, **kw):
        raise FileNotFoundError(cmd[0])

    monkeypatch.setattr(gui_session.subprocess, "Popen", missing)
    status, payload = client.post("/api/project/reveal")
    assert status == 409 and payload["error"]["code"] == "REVEAL_UNAVAILABLE", payload
    assert client.post("/api/project/close")[0] == 200
    assert client.post("/api/project/reveal")[0] == 409


def test_a_scratch_session_says_it_shows_the_copy(served, monkeypatch):
    """Under `rietx gui --scratch` the folder shown is the copy, and the project
    document and the answer name the project it copies, until another project
    is opened."""
    import rietx.gui.session as gui_session

    session, client, root = served
    monkeypatch.setattr(gui_session.subprocess, "Popen", lambda cmd, **kw: None)
    source = str(root / "elsewhere" / "sample.rex")
    session.scratch = (session.project, source)
    assert client.get("/api/project")[1]["scratch_of"] == source
    assert client.post("/api/project/reveal")[1]["scratch_of"] == source
    _project(root / "work" / "other.rex", root / "data" / "synth.xye")
    session.project_open({"path": str(root / "work" / "other.rex")})
    assert client.get("/api/project")[1]["scratch_of"] is None


def test_main_marks_a_scratch_session(tmp_path, monkeypatch):
    """`server.main` hands the session the copy's source; `serve` is stubbed,
    so nothing is bound."""
    from rietx.gui import server
    from tests.test_project import _write_xye
    from tests.test_refine_synthetic import synthesize

    data = _write_xye(tmp_path / "synth.xye", synthesize())
    _project(tmp_path / "sample.rex", data)
    seen = {}
    monkeypatch.setattr(server, "serve", lambda session, **kw: seen.update(s=session))
    assert server.main([str(tmp_path / "sample.rex"), "--scratch", "--no-open",
                        "--state-dir", str(tmp_path / "state")]) == 0
    session = seen["s"]
    doc = session.project_doc()
    assert doc["scratch_of"] == str((tmp_path / "sample.rex").resolve())
    assert Path(doc["path"]) != (tmp_path / "sample.rex").resolve()
    session.close()


@pytest.mark.parametrize("kind, files, read_back", [
    ("topas", ("sample.inp", "sample.xye"), True),
    ("fullprof", ("sample.pcr",), True),
    ("gsas2", ("sample_gsas2.cif", "sample_gsas2.instprm"), False),
    ("gsas", ("sample.EXP", "sample.prm"), True),
])
def test_an_export_for_another_program_writes_its_files(served, kind, files, read_back):
    """The maintainer's note of 2026-12-17: "In export, we should also have
    other code." Each route calls the package's own writer on the working
    model. A file with a reader is read back through it, which is the
    writers' own acceptance (`io/CLAUDE.md` § Project writers). What a writer
    narrowed or left out comes back as `notes`, in its own words."""
    session, client, root = served
    out = root / "data"
    status, payload = client.post(f"/api/export/{kind}", {
        "directory": str(out), "filename": files[0]})
    assert status == 200, payload
    assert payload["files"] == list(files)
    assert all((out / f).is_file() for f in files)
    assert isinstance(payload["notes"], list)
    assert not [p for p in out.iterdir() if p.name.startswith(".rietx-export-")]
    if read_back:
        back = rx.read_project_model(out / files[0]).to_structure()
        want = session.project.refinement.structure
        assert [len(ph.atoms) for ph in back.phases] == [len(ph.atoms) for ph in want.phases]
        assert back.phases[0].cell.a.value == pytest.approx(want.phases[0].cell.a.value,
                                                             rel=1e-6)
    if len(files) == 1:
        return
    # the second file is asked about too, since a replaced file has no undo
    (out / files[0]).unlink()
    status, payload = client.post(f"/api/export/{kind}", {
        "directory": str(out), "filename": files[0]})
    assert status == 409 and payload["error"]["code"] == "DESTINATION_EXISTS", payload
    assert not (out / files[0]).exists()


@pytest.mark.parametrize("kind, filename", [
    ("topas", "sample.xye"), ("gsas2", "sample.INSTPRM"), ("gsas", "sample.prm")])
def test_an_export_named_as_its_companion_is_refused(served, kind, filename):
    """A first file named as the second would be written over by it."""
    session, client, root = served
    status, payload = client.post(f"/api/export/{kind}", {
        "directory": str(root / "data"), "filename": filename})
    assert status == 400 and payload["error"]["where"] == ["filename"], payload
    assert sorted(p.name for p in (root / "data").iterdir()) == ["synth.xye"]


@pytest.mark.parametrize("filename", ["α-Fe2O3.EXP", "x" * 70 + ".EXP"])
def test_a_gsas_file_name_the_title_cannot_spell_is_still_written(served, filename):
    """The file's name is the `.EXP` title, a 66-column latin-1 card: a name
    it cannot hold is written untitled rather than refused."""
    session, client, root = served
    status, payload = client.post("/api/export/gsas", {
        "directory": str(root / "data"), "filename": filename})
    assert status == 200, payload
    assert (root / "data" / filename).is_file()


def test_a_writers_refusal_leaves_no_file(served, monkeypatch):
    """A refusal that remains under ``strict=False`` (a name the format cannot
    spell) reaches the dialog as a 409, and neither file is left behind."""
    import rietx.io.instrument_profile as ip
    session, client, root = served

    def refuse(*args, **kwargs):
        raise ValueError("the .prm cannot spell this")
    monkeypatch.setattr(ip, "write_gsas_prm", refuse)
    status, payload = client.post("/api/export/gsas", {
        "directory": str(root / "data"), "filename": "sample.EXP"})
    assert status == 409 and payload["error"]["code"] == "EXPORT_UNAVAILABLE", payload
    assert "cannot spell" in payload["error"]["message"]
    assert sorted(p.name for p in (root / "data").iterdir()) == ["synth.xye"]


def test_the_export_dialog_lists_what_the_file_will_not_carry(served):
    """The maintainer's ruling of 2026-12-17: pick the program, see what it
    cannot carry and what the file holds instead, then export anyway. The
    preview writes nowhere the person can see; its list is the writer's own,
    and the export that follows writes the file with the same list."""
    session, client, root = served
    inst = session.project.refinement.instrument
    inst.profile.shape = "voigt"            # FullProf has no exact Voigt
    out = root / "data"
    status, payload = client.post("/api/export/fullprof", {
        "directory": str(out), "filename": "sample.pcr", "preview": True})
    assert status == 200 and payload["preview"] is True, payload
    changed = [n for n in payload["notes"] if n["code"] == "EXPORT_SETTING_CHANGED"]
    assert [n["where"] for n in changed if n["level"] == "warning"] == [
        ["instrument.profile.shape"]], changed
    assert "pseudo-Voigt" in changed[0]["message"]
    # the dialog's list: the same setting, short, under the instrument
    assert {"setting": "Exact Voigt peak shape", "instead": "as TCH pseudo-Voigt"} in [
        item for g in payload["lost"] if g["group"] == "Instrument" for item in g["items"]]
    assert payload["manual"].endswith("reference/foreign-writers.html#an-export-to-fullprof")
    assert sorted(p.name for p in out.iterdir()) == ["synth.xye"]
    # the synchrotron beam (K = 0.99) is FullProf's own Ilo = 3 statement,
    # so it is no loss and the file carries it
    status, written = client.post("/api/export/fullprof", {
        "directory": str(out), "filename": "sample.pcr"})
    assert status == 200, written
    assert written["notes"] == payload["notes"]
    model = rx.read_fullprof_pcr(out / "sample.pcr")
    assert model.control["ilo"] == 3
    assert model.pattern["rpolarz"] == pytest.approx(1 - 0.99)


def test_an_export_for_another_program_needs_a_rietveld_project(served):
    """The writers state atoms and have no form for Le Bail or Pawley
    intensities, so such a project is refused rather than written as a
    Rietveld input with its placeholder atoms."""
    session, client, root = served
    assert client.post("/api/project", {"mode": "lebail"})[0] == 200
    for kind in ("topas", "fullprof", "gsas2", "gsas"):
        status, payload = client.post(f"/api/export/{kind}", {
            "directory": str(root / "data"), "filename": f"x.{kind}"})
        assert status == 409 and payload["error"]["code"] == "EXPORT_UNAVAILABLE", (kind, payload)


#: What the export dialog must never show (WP-2378, the maintainer's review of
#: 2026-12-17): a dot-path, a snake_case name or a keyword, none of which a
#: scientist reading the list knows. ``.pcr``, ``S/L`` and ``LP_Factor`` are
#: the other program's own words and stay.
_INTERNAL_NAME = r"\b[a-z_]+\.[a-z_0-9*]+|\b[a-z]+_[a-z0-9_]+\b|\bvary\b"

#: The longest line the export dialog's list may show: a setting and how the
#: file states it ("partly: as TCH pseudo-Voigt"), joined by a space (the
#: maintainer's ruling of 2026-12-17: "users will not read a large amount of
#: prose"). Chosen to hold one line of the dialog's width at the default type
#: size; the longest line on the three examples below is 67.
_LOST_LINE_MAX = 72


def _lost_lines(payload) -> list[str]:
    """Every line the dialog's "Cannot be exported:" list shows, as the page
    renders it (``lib/filemenu.ts:lostState``), with its group's name. A
    setting the file leaves out wholly is its name alone, since the heading
    says the rest (Yue, 2026-12-18)."""
    lines = []
    for group in payload["lost"]:
        lines.append(group["group"])
        for item in group["items"]:
            state = f" partly: {item['instead']}" if item["instead"] else ""
            lines.append(f"{item['setting']}{state}")
    return lines


def _lossy(structure, instrument):
    """Every setting at least one of the four formats cannot hold."""
    instrument.profile.shape = "voigt"
    instrument.zero_shift = rx.Parameter(value=0.01)
    instrument.source.polarization = rx.Parameter(value=0.3, min=0.0, max=1.0)
    instrument.profile.box_a = rx.Parameter(value=0.01)
    phase = structure.phases[0]
    phase.extinction = rx.Parameter(value=50.0, min=0.0)
    phase.preferred_orientation = rx.PreferredOrientation(
        axis=(0, 0, 1), r=rx.Parameter(value=0.9))
    phase.atoms[0].occ.value = 0.5
    # one bound on every Biso, held: FullProf states none of them, and the
    # dialog says so in one line
    for atom in phase.atoms:
        atom.biso.vary = False
        atom.biso.min, atom.biso.max = 0.0, 25.0


@pytest.mark.parametrize("example, change", [
    ("fap", None), ("nac", None), ("fap", _lossy)], ids=["fap", "nac", "fap-lossy"])
def test_the_export_dialog_names_settings_in_words(example, change, tmp_path):
    """Every line the export dialog lists names the setting as the GUI does,
    and one note covers a family in a phase once. Yue's review of the dialog
    found ``phases.0.cell.a`` and one note per cell length."""
    import re

    from rietx.examples import build_example
    from rietx.help import help_for

    path = build_example(example, tmp_path / "ex").path
    session = GuiSession(state_dir=tmp_path / "state")
    try:
        session.project_open({"path": str(path)})
        if change is not None:
            ref = session.project.refinement
            change(ref.structure, ref.instrument)
        lines = 0
        for kind in ("topas", "fullprof", "gsas2", "gsas"):
            payload = session.export(kind, {"preview": True})
            for line in _lost_lines(payload):
                assert not re.search(_INTERNAL_NAME, line), (kind, line)
                assert len(line) <= _LOST_LINE_MAX, (kind, line)
            # a warning is a loss, so it has a line in the list; an info
            # note (rietx's own reader, a narrowed value) need not
            if any(n["level"] == "warning" for n in payload["notes"]):
                assert payload["lost"], (kind, payload["notes"])
            notes = payload["notes"]
            seen: dict[str, set] = {}
            for note in notes:
                lines += 1
                assert not re.search(_INTERNAL_NAME, note["message"]), (kind, note)
                # a family in a phase is named by one note per code, so a
                # bound on three cell lengths is one line, not three (two
                # different bounds would be two notes; these examples have one)
                families = {(id(help_for(p)), p.split(".")[1]) for p in note["where"]
                            if p.startswith("phases.") and help_for(p) is not None}
                assert not families & seen.get(note["code"], set()), (kind, note)
                seen.setdefault(note["code"], set()).update(families)
        assert lines >= 4
    finally:
        session.close()


def test_a_transmission_plate_still_exports_to_topas(tmp_path):
    """The writer refuses that geometry at its default (WP-1911). The dialog asks
    for the file, so it is written, and the note beside it gives the size."""
    from rietx.examples import build_example

    path = build_example("fap", tmp_path / "ex").path
    session = GuiSession(state_dir=tmp_path / "state")
    try:
        session.project_open({"path": str(path)})
        session.project.refinement.instrument.geometry.kind = "flat_plate_transmission"
        assert "Absorption correction" in _lost_lines(
            session.export("topas", {"preview": True}))
        written = session.export("topas", {"filename": "plate.inp"})
        assert Path(written["path"]).exists()
        assert any("raises the intensity" in n["message"] for n in written["notes"])
    finally:
        session.close()


def test_a_project_with_no_stated_geometry_exports_to_gsas2(served):
    """The dialog refused such a project. Yue ruled on 2026-12-17 that a person
    still exports, "just without those settings", and the list names it."""
    session, client, root = served
    session.project.refinement.instrument.geometry = rx.Geometry()
    status, payload = client.post("/api/export/gsas2", {
        "directory": str(root / "data"), "filename": "bare.cif"})
    assert status == 200, payload
    assert (root / "data" / "bare.instprm").is_file()
    payload = client.post("/api/export/gsas2", {"preview": True})[1]
    lines = [ln for ln in _lost_lines(payload) if ln.startswith("Geometry")]
    assert len(lines) == 1 and len(lines[0]) <= _LOST_LINE_MAX
    assert "GSAS-II reads" in lines[0]


def test_the_export_dialogs_manual_links_name_headings():
    """The dialog's "Details in the manual" link lands on that program's part
    of the manual (WP-2378): each anchor is the slug of a heading on the page
    it names, as MyST builds it (``myst_heading_anchors``)."""
    import re

    from rietx.gui.session import _EXPORT_MANUAL

    docs = Path(__file__).resolve().parents[1] / "docs" / "docs"
    assert set(_EXPORT_MANUAL) == {"topas", "fullprof", "gsas2", "gsas"}
    for kind, link in _EXPORT_MANUAL.items():
        page, anchor = link.split("#")
        text = (docs / page.replace(".html", ".md")).read_text(encoding="utf-8")
        slugs = {re.sub(r"[^a-z0-9 -]", "", m[1].lower()).replace(" ", "-")
                 for m in re.finditer(r"^#{2,3} (.+)$", text, re.M)}
        assert anchor in slugs, (kind, anchor)


def test_the_export_dialog_names_the_range_and_regions_only_topas_carries(served):
    """The fitted 2θ range and the excluded regions are the project's, and only
    TOPAS's whole input states them (its data cropped, ``exclude`` inside).
    For the other three the session names them under Pattern (WP-2378)."""
    session, client, root = served
    tt = session.project.data.two_theta
    lo, hi = float(tt[0]), float(tt[-1])
    session.project.doc.two_theta_limits = (lo + 1.0, hi - 1.0)
    session.project.doc.excluded_regions = [(lo + 2.0, lo + 3.0)]
    for kind, named in (("topas", False), ("fullprof", True), ("gsas2", True),
                        ("gsas", True)):
        status, payload = client.post(f"/api/export/{kind}", {"preview": True})
        assert status == 200, payload
        pattern = [g for g in payload["lost"] if g["group"] == "Pattern"]
        if named:
            # the first group, ahead of the instrument and the phases
            assert payload["lost"][0]["group"] == "Pattern"
            assert pattern[0]["items"] == [
                {"setting": "2θ range", "instead": None},
                {"setting": "Excluded regions", "instead": None}], kind
        else:
            assert pattern == [], kind
