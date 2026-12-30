"""Each Python line the Console prints does what the click did (WP-2378).

The Console shows an act as the call that does it, and File › Export writes
those calls as a script. ``test_gui_console_python.py`` holds that each line
parses. A line that parses can still do something else: Plan's preset line left
out the geometry, so on a Bragg-Brentano instrument it stored another plan.

Here each line is run. A case drives one act through the session's verb on one
copy of a project, runs the lines the page prints for it on another copy, and
compares the two: the settings, the models, every parameter row, the ties and
the step the project stands at. The line is the page's own: its template is read
off the source, and the case supplies a value for each ``${…}`` in it. A line
that gains an argument therefore fails its case until the case fills it.

Every line has a case or an entry in :data:`ALONE`, which says why it cannot
run by itself. :func:`test_every_line_has_a_case_or_a_reason` holds both ways.
"""

from __future__ import annotations

import ast
import json
import re
import shutil
import warnings
from collections import Counter
from types import SimpleNamespace

import pytest

import rietx as rx
from rietx.gui import GuiSession, attach, serve
from rietx.gui.session import GuiError
from tests.test_gui_console_python import SOURCES, SRC, _calls
from tests.test_gui_peaks import _answer, _candidate
from tests.test_project import _write_xye
from tests.test_refine_synthetic import perturbed_models, synthesize

pytestmark = pytest.mark.xdist_group("gui-echo")


# ----------------------------------------------------------------------
# the lines, read off the page
# ----------------------------------------------------------------------
def _sites() -> dict[str, list]:
    """``file: opening`` of each line, with its parts. The opening is the text
    before the first value, lengthened where two lines of a file share it."""
    found: dict[str, list] = {}
    for path in SOURCES:
        rows = [parts for _, parts, _ in _calls(path.read_text(encoding="utf-8"))]
        shapes = {"".join("{}" if x is None else x for x in parts): parts for parts in rows}
        for shape, parts in shapes.items():
            found[f"{path.name}: {shape}"] = parts
    return found


SITES = _sites()


def _site(start: str) -> str:
    """The one line that opens with ``start``."""
    [name] = [k for k in SITES if k == start] or [k for k in SITES if k.startswith(start)]
    return name


# ----------------------------------------------------------------------
# lines that cannot run by themselves
# ----------------------------------------------------------------------
SHOWN = ("names the field that changed, and its script is the whole model as "
         "`structureScript` or `instrumentScript` writes it, which a case runs")
NO_PATH = ("the browser gives a picked file's name and no folder; before the project "
           "exists there is nothing a script could open")
PIECE = "a piece of another line, which a case runs"
FILES = "acts on the project's folder, which the script is given by its own argument"
WINDOW = "an act on what this window holds, so its script is None"

#: WP-2341 moved a row's fix onto its model, so `_register_arms` answers with none
EMPTY = "the server's list has been empty since WP-2341, until its part C redoes the window"

ALONE = {
    "model.ts: ref.unhold(": EMPTY,
    "model.ts: ref.hold(": EMPTY,
    "model.ts: ref.set_vary({}, True)": EMPTY,
    "Background.svelte: instrument.background.lambda_smooth": SHOWN,
    "background.ts: instrument.background.coefficients = ": SHOWN,
    "background.ts: instrument.background.coefficients += ": SHOWN,
    "background.ts: instrument.background = BackgroundManual": SHOWN,
    "background.ts: instrument.background = BackgroundPSpline": SHOWN,
    "background.ts: instrument.background = BackgroundChebyshev": SHOWN,
    "background.ts: instrument.background.two_theta.insert": SHOWN,
    "background.ts: instrument.background.two_theta[": SHOWN,
    "background.ts: instrument.background.curve": SHOWN,
    "Instrument.svelte: ref.edit(instrument=...)": SHOWN,
    "Instrument.svelte: ref.edit(instrument={}(": SHOWN,
    "Params.svelte: ref.edit({})  # limits and restraints": SHOWN,
    "Params.svelte: structure.phases[{}].atoms[{}].{} = ": SHOWN,
    "Params.svelte: structure.phases[{}].name": SHOWN,
    "Params.svelte: structure.phases[{}].atoms.append": SHOWN,
    "Params.svelte: del structure.phases": SHOWN,
    "Params.svelte: ref.edit(structure=ref.history[": SHOWN,
    "Params.svelte: structure.phases[{}].intensities": SHOWN,
    "Params.svelte: {}  # ref.edit(structure=…)": SHOWN,
    "Params.svelte: {}  # ref.edit(instrument=…)": SHOWN,
    "paramtree.ts: instrument.extra_components.{}": "a peak's place in the tree, never printed",
    "Params.svelte: ref.edit(structure=structure_from_cif": SHOWN,
    "SpaceGroup.svelte: structure.phases": SHOWN,
    "Plan.svelte: p.doc.plan = {}, {}": "shows the plan's length and name; its script is the plan",
    "Plan.svelte: p.doc.plan = {}": "shows the plan's length; its script is the plan",
    "Plan.svelte: rx.PlanSpec(stages=[...]": PIECE,
    "FileMenu.svelte: p.data.crop(": PIECE,
    "ActionBar.svelte: p.fit()": "the tooltip's word for the button, never printed",
    "Candidates.svelte: token.cancel()": WINDOW,
    "Series.svelte: rx.refine_sequential": "its patterns are files staged in this window",
    "Series.svelte: rx.Refinement(": "its pattern is a file staged in this window",
    "Series.svelte: rx.sequential._constraints_of": "a piece of the First fit's line, whose pattern is staged here",
    "Frame.svelte: p = rx.Project.open(": "the script's own first line opens the copy",
    "Frame.svelte: ref = p.refinement": "the script's own second line",
    "console.ts: p = rx.Project.open": "the script's first line, run by every case's setup",
    "console.ts: ref = p.refinement": "the script's second line, run by every case's setup",
    "console.ts: p.save()": "the script's last line; every setting here persists on its verb",
    "FileMenu.svelte: subprocess.Popen": "opens the computer's file window",
    "FileMenu.svelte: shutil.copytree": FILES,
    "FileMenu.svelte: Path(": FILES,
    "FileMenu.svelte: shutil.move": FILES,
    "FileMenu.svelte: session.recent_clear": "the recent list is the window's",
    "NewProject.svelte: structure_from_cif": NO_PATH,
    "NewProject.svelte: {}(": NO_PATH,
    "NewProject.svelte: list_scans": NO_PATH,
    "NewProject.svelte: rx.read_pattern": NO_PATH,
    "NewProject.svelte: get_spacegroup": "a check of a symbol, which changes nothing",
    "NewProject.svelte: rx.Project.create": NO_PATH,
}


# ----------------------------------------------------------------------
# two copies of one project
# ----------------------------------------------------------------------
@pytest.fixture(scope="module")
def base(tmp_path_factory):
    """A small project, fitted once, as a folder to copy."""
    root = tmp_path_factory.mktemp("echo")
    structure, instrument = perturbed_models()
    project = rx.Project.create(root / "base.rex", pattern=_write_xye(root / "s.xye", synthesize()),
                                structure=structure, instrument=instrument,
                                plan="mccusker_default")
    project.fit(plan=project.doc.plan)
    project.save()
    return root / "base.rex"


def _bare(value):
    """A model without its esds: the window computes a restored step's curve
    again, which measures them again, and a ``checkout`` alone does not."""
    if isinstance(value, dict):
        return {k: _bare(v) for k, v in value.items() if k not in ("stderr", "esd")}
    return [_bare(v) for v in value] if isinstance(value, list) else value


def _document(p) -> dict:
    """What a click can change of a project."""
    ref, node = p.refinement, p.history.nodes[p.refinement._head_id]
    settings = p._settings_in_force()
    return {
        "settings": [*settings[:3], settings[3] and settings[3].model_dump(mode="json")],
        "structure": _bare(ref.structure.model_dump(mode="json")),
        "instrument": _bare(ref.instrument.model_dump(mode="json")),
        "rows": {row.path: _bare(row.model_dump(mode="json")) for row in ref.parameters()},
        "ties": {k: v.model_dump(mode="json") for k, v in ref._ties.items()},
        "variables": {k: v.model_dump(mode="json") for k, v in ref._variables.items()},
        "names": {k: v for k, v in p.history.refs.items() if k != "head"},
        "head": node.id,
    }


class Pair:
    """The project the window has open, and the copy the lines run on."""

    def __init__(self, base, root) -> None:
        shutil.copytree(base, root / "click.rex")
        self.root = root
        self.window = GuiSession(rx.Project.open(root / "click.rex"), state_dir=root / "state")
        self.said: Counter = Counter()
        self.lines: list[str] = []
        self.copy = None
        self.server = None

    @property
    def p(self):
        return self.window.project

    def start(self) -> None:
        """Copy the project as it stands: what comes after is the act."""
        shutil.copytree(self.p.path, self.root / "script.rex")
        p = rx.Project.open(self.root / "script.rex")
        self.copy = {"rx": rx, "p": p, "ref": p.refinement}

    def line(self, start: str, *values) -> None:
        """Run the page's line that opens with ``start``, a value for each hole."""
        name = _site(start)
        parts = SITES[name]
        assert parts.count(None) == len(values), (
            f"{name}: {parts.count(None)} values to fill, {len(values)} given")
        fill = iter(values)
        self.said[name] += 1
        self.run("".join(str(next(fill)) if x is None else x for x in parts))

    def run(self, line: str) -> None:
        """Run a line as printed, such as one the server answered with."""
        if self.copy is None:
            raise AssertionError("start() first")
        self.lines.append(line)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            exec(compile(line, "<console>", "exec"), self.copy)

    def model(self, *, structure=None, instrument=None) -> None:
        """The script of a line that only shows the field that changed."""
        if structure is not None:
            self.line(STRUCTURE, _twice(structure))
        if instrument is not None:
            self.line(INSTRUMENT, _twice(instrument))

    def idle(self) -> None:
        self.window._worker.join(120)
        assert self.window.run_state()["state"] == "idle"

    def same(self, *but: str) -> None:
        click, script = _document(self.p), _document(self.copy["p"])
        for name in click:
            if name not in but:
                assert not (left := _differ(script[name], click[name], name)), (left, self.lines)

    def close(self) -> None:
        if self.server is not None:
            self.server.shutdown()
        self.window.close()


def _differ(script, click, at: str) -> list[str]:
    """Where two documents part, as ``path: the script's != the click's``."""
    if isinstance(script, dict) and isinstance(click, dict):
        return [line for k in {**script, **click}
                for line in _differ(script.get(k), click.get(k), f"{at}.{k}")]
    if isinstance(script, list) and isinstance(click, list) and len(script) == len(click):
        return [line for i, (a, b) in enumerate(zip(script, click))
                for line in _differ(a, b, f"{at}.{i}")]
    return [] if script == click else [f"{at}: {script!r} != {click!r}"]


def _twice(model) -> str:
    return json.dumps(json.dumps(model))


@pytest.fixture
def pair(base, tmp_path, monkeypatch):
    # the window writes under the home and working folders alone, and a pytest
    # ``tmp_path`` may be under neither (``/tmp`` on Linux)
    root = tmp_path.resolve()
    monkeypatch.setattr(GuiSession, "_fs_roots", lambda self: [root])
    out = Pair(base, root)
    yield out
    out.close()


CASES: dict[str, SimpleNamespace] = {}


def act(*starts: str):
    """Declare the lines a case runs. It must run every one."""
    def keep(fn):
        CASES[fn.__name__] = SimpleNamespace(run=fn, sites=[_site(s) for s in starts])
        return fn
    return keep


# ----------------------------------------------------------------------
# the acts
# ----------------------------------------------------------------------
STRUCTURE = "console.ts: ref.edit(structure=rx.Structure.model_validate_json({}))"
INSTRUMENT = "console.ts: ref.edit(instrument=rx.Instrument"
B = "phases.0.atoms.B"


@act("Plan.svelte: p.doc.plan = rx.PlanSpec.from_plan(")
def preset_on_a_bragg_brentano_instrument(pair):
    w = pair.window
    ins = w.instrument()["instrument"]
    ins["geometry"] = {"kind": "bragg_brentano", "goniometer_radius_mm": 217.5}
    w.instrument_patch({"instrument": ins})
    w.project_patch({"two_theta_limits": None})
    pair.start()
    answer = w.plan_put({"preset": "mccusker_structural"})
    # the geometry decides this plan, so a line without it stores another
    bare = rx.PlanSpec.from_plan(rx.strategy.staged.resolve_plan("mccusker_structural", "rietveld"))
    assert pair.p.doc.plan != bare
    pair.line("Plan.svelte: p.doc.plan = rx.PlanSpec.from_plan(", '"mccusker_structural"',
              json.dumps(answer["mode"]), json.dumps(answer["geometry"]))


@act("Plan.svelte: p.doc.plan = rx.PlanSpec.model_validate_json(")
def an_edited_plan(pair):
    pair.start()
    plan = pair.window.plan()["plan"]
    plan["stages"] = plan["stages"][:2]
    plan["stages"][0]["max_iter"] = 7
    pair.window.plan_put({"plan": plan})
    pair.line("Plan.svelte: p.doc.plan = rx.PlanSpec.model_validate_json(", _twice(plan))


@act("Params.svelte: ref.set_vary({}, False)", "Params.svelte: ref.set_vary({}, None)",
     "Params.svelte: ref.set_vary({}, True)")
def ticks_in_bulk_and_cleared(pair):
    pair.start()
    w = pair.window
    w.params_patch({"vary": {"instrument.profile.*": True}})
    pair.line("Params.svelte: ref.set_vary({}, True)", '"instrument.profile.*"')
    out = w.params_patch({"vary": {"phases.0.cell.*": False}})
    paths = out["changed"]["vary"]["phases.0.cell.*"]
    assert paths
    pair.line("Params.svelte: ref.set_vary({}, False)", repr(paths))
    pair.line("Params.svelte: ref.set_vary({}, None)", repr(paths))
    # one step here and two there (WP-2378's handover of 2026-12-27)
    pair.same("head")


@act("Params.svelte: ref.set_vary({}, False)", "Params.svelte: ref.set_vary({}, None)")
def one_atoms_displacements_cleared(pair):
    pair.window.params_patch({"vary": {f"{B}.dof.*": True}})
    pair.start()
    pair.window.params_patch({"vary": {f"{B}.dof.*": False}})
    pair.line("Params.svelte: ref.set_vary({}, False)", repr([f"{B}.dof.*"]))
    pair.line("Params.svelte: ref.set_vary({}, None)", repr([f"{B}.dof.*"]))
    pair.same("head")


@act("Params.svelte: ref.add_variable(", "Params.svelte: ref.edit({})  # limits and restraints",
     "Params.svelte: ref.unhold(", "Params.svelte: ref.set_values({})",
     "Params.svelte: ref.set_values({})  # ", "Params.svelte: ref.tie_equal(",
     "Params.svelte: ref.set_vary({}, True)", "Params.svelte: ref.hold(",
     "console.ts: ref.edit(structure=rx.Structure.model_validate_json({}), ")
def one_apply_with_every_kind_of_edit(pair):
    w = pair.window
    w.params_patch({"hold": {"instrument.zero_shift": True}})
    pair.start()
    row = {r["path"]: r for r in w.params()["parameters"]}
    a = row["phases.0.cell.a"]["value"]
    body = {
        "values": {"phases.0.cell.a": a + 0.001, "instrument.profile.w": 0.0123456789012345},
        "limits": {"phases.0.cell.a": [a - 0.05, a + 0.05], "instrument.profile.v": [-1.0, 1.0]},
        "hold": {"instrument.zero_shift": False, "instrument.profile.u": True},
        "vary": {"instrument.zero_shift": True},
        "positions": {B: [0.1991, None, None]},
        "variables": {"b_all": {"value": 0.4, "min": 0.0}},
        "ties": {f"{B}.biso": "=b_all"},
        "equal": [["instrument.profile.x", "instrument.profile.y"]],
    }
    out = w.params_patch(body)["changed"]
    pair.line("Params.svelte: ref.add_variable(", '"b_all"', "0.4", ", min=0.0", "")
    pair.said[_site("Params.svelte: ref.edit({})  # limits and restraints")] += 1
    pair.line("console.ts: ref.edit(structure=rx.Structure.model_validate_json({}), ",
              _twice(out["edited"]["structure"]), _twice(out["edited"]["instrument"]))
    pair.line("Params.svelte: ref.unhold(", '"instrument.zero_shift"')
    pair.line("Params.svelte: ref.set_values({})", repr({"instrument.profile.w": 0.0123456789012345}))
    pair.line("Params.svelte: ref.set_values({})  # ", repr(out["positions"][B]), "B to a place")
    for reading in out["ties"].values():
        pair.run(reading["call"])
    for group in out["equal"]:
        assert not group["untied"]
        pair.line("Params.svelte: ref.tie_equal(", repr(group["followers"]), json.dumps(group["source"]))
    pair.line("Params.svelte: ref.set_vary({}, True)", '"instrument.zero_shift"')
    pair.line("Params.svelte: ref.hold(", '"instrument.profile.u"')


@act("Params.svelte: ref.untie({})", "Params.svelte: ref.remove_variable(")
def a_variable_redeclared_then_taken_out(pair):
    ref = pair.p.refinement
    ref.add_variable("b_all", 0.4, unit="Å²")
    ref.tie(f"{B}.biso", expression="b_all * 1.1")
    pair.start()
    w = pair.window
    done = w.params_patch({"variables": {"b_all": {"value": 0.45, "min": 0.1, "max": 2.0}}})
    for call in done["changed"]["variables"]["b_all"]["calls"]:
        pair.run(call)
    pair.same()
    w.params_patch({"ties": {f"{B}.biso": None}, "variables": {"b_all": None}})
    pair.line("Params.svelte: ref.untie({})", repr([f"{B}.biso"]))
    pair.line("Params.svelte: ref.remove_variable(", '"b_all"')


@act(STRUCTURE)
def edits_of_the_whole_structure(pair):
    pair.start()
    w = pair.window
    model = w.structure()["structure"]
    model["phases"][0]["name"] = "renamed"
    w.structure_patch({"structure": model, "label": "x"})
    pair.model(structure=model)
    out = w.structure_aniso({"path": B, "on": True})
    pair.model(structure=out["structure"])
    pair.same()
    for body in ({"feature": "stephens_strain"}, {"feature": "march_dollase", "axis": [0, 0, 1]},
                 {"feature": "spherical_harmonics_texture", "order": 4},
                 {"feature": "stephens_strain", "on": False}):
        pair.model(structure=w.structure_feature({"phase": 0, **body})["structure"])
    out = w.params_patch({"atoms": {B: {"label": "B1"}}})
    pair.model(structure=w.structure()["structure"])


@act(STRUCTURE)
def corrections_off_and_on_after_a_run_freed_them(pair):
    """Each comes back left to the plan in both, and so does a texture about another
    axis.  A harmonic coefficient that two orders share keeps its tick in both."""
    w = pair.window
    calls = {"extinction": (w.structure_feature, {"phase": 0, "feature": "primary_extinction"}),
             "preferred_orientation": (w.structure_feature, {
                 "phase": 0, "feature": "march_dollase", "axis": [0, 0, 1]}),
             "atoms.B.adp": (w.structure_aniso, {"path": B})}
    for route, body in calls.values():
        route({**body, "on": True})
    w.run({"kind": "stage", "stage": {"name": "s", "max_iter": 2, "turn_on": [
        f"phases.0.{stem}*" for stem in calls]}})
    pair.idle()

    def ticked() -> list[str]:
        """The corrections with a free row."""
        free = pair.p.refinement._working_table().free_paths
        return [x for x in (*calls, "texture") if any(f"phases.0.{x}" in p for p in free)]

    assert ticked() == list(calls)
    pair.start()
    for on in (False, True):
        for route, body in calls.values():
            pair.model(structure=route({**body, "on": on})["structure"])
            pair.same()
    assert not ticked()
    for first, then in (({"feature": "march_dollase", "axis": [1, 1, 0]},
                         {"feature": "march_dollase", "axis": [1, 0, 0]}),
                        ({"feature": "spherical_harmonics_texture", "order": 4},
                         {"feature": "spherical_harmonics_texture", "order": 6})):
        pair.model(structure=w.structure_feature({"phase": 0, **first})["structure"])
        stem = "texture" if "order" in first else "preferred_orientation"
        for p in (pair.p, pair.copy["p"]):
            assert p.refinement._free_again(
                [r.path for r in p.refinement.parameters() if f"phases.0.{stem}." in r.path])
        pair.model(structure=w.structure_feature({"phase": 0, **then})["structure"])
        assert ticked() == (["texture"] if stem == "texture" else [])
        pair.same()


@act(STRUCTURE)
def another_space_group(pair):
    pair.start()
    out = pair.window.symmetry_patch({"phase": 0, "space_group": "P 4 3 2"})
    pair.model(structure=out["structure"])


@act(STRUCTURE, "refine.ts: p.fit(plan=p.doc.plan)")
def pawley_and_back(pair):
    w = pair.window
    # a row a run left free, which no setting carries through the switch
    w.run({"kind": "stage", "stage": {"name": "b", "turn_on": [f"{B}.biso"]}})
    pair.idle()
    pair.start()
    for method in ("pawley", "rietveld"):
        out = w.structure_method({"phase": 0, "method": method})
        assert any(line.startswith("p.doc.plan") for line in out["calls"])
        pair.model(structure=out["structure"])
        for call in out["calls"]:
            pair.run(call)
        if method == "rietveld":
            # its ticks come back in the plan's free set, which no public verb
            # writes, so the line that ticks them also marks them to refine
            click, script = (_document(p)["rows"] for p in (pair.p, pair.copy["p"]))
            assert out["ticks"] and {k: r["free"] for k, r in script.items()} == {
                k: r["free"] for k, r in click.items()}
            pair.same("head", "rows", "structure")
        else:
            pair.same("head")
        if method == "pawley":
            w.run({"kind": "fit"})
            pair.idle()
            pair.line("refine.ts: p.fit(plan=p.doc.plan)")
            pair.same("head")


@act(INSTRUMENT, "Instrument.svelte: ref.set_values(")
def another_geometry(pair):
    pair.start()
    w = pair.window
    ins = w.instrument()["instrument"]
    ins["geometry"] = {"kind": "bragg_brentano", "goniometer_radius_mm": 217.5}
    out = w.instrument_patch({"instrument": ins})
    assert out["plan"] and out["calls"]
    pair.model(instrument=ins)
    for call in out["calls"]:
        pair.run(call)
    pair.same()
    w.params_patch({"values": {"instrument.zero_shift": 0.0212345678901}})
    pair.line("Instrument.svelte: ref.set_values(", repr({"instrument.zero_shift": 0.0212345678901}))


@act(INSTRUMENT)
def what_the_instrument_menu_adds_and_deletes(pair):
    w = pair.window
    # surface roughness needs a flat plate
    ins = w.instrument()["instrument"]
    ins["geometry"] = {"kind": "bragg_brentano", "goniometer_radius_mm": 217.5}
    w.instrument_patch({"instrument": ins})
    pair.start()
    at = float(pair.p.data.two_theta[40])
    for body in ({"feature": "suortti"}, {"feature": "pitschke"},
                 {"feature": "pitschke", "on": False},
                 {"feature": "peak", "two_theta": at}, {"feature": "peak", "two_theta": at + 1},
                 {"feature": "hump", "two_theta": at, "height": 12.5},
                 {"feature": "peak", "on": False, "index": 0}):
        pair.model(instrument=w.instrument_feature(body)["instrument"])


@act(INSTRUMENT)
def one_of_two_peaks_alike_deleted(pair):
    """The window knows which one was pointed at, and the script is told."""
    w = pair.window
    at = float(pair.p.data.two_theta[40])
    for _ in range(2):
        w.instrument_feature({"feature": "peak", "two_theta": at})
    # each tie gives its row the value it had, so the two stay alike
    w.params_patch({"ties": {"instrument.extra_components.1.eta": "0.5*phases.0.atoms.B.occ",
                             "instrument.extra_components.0.fwhm": "0.1*phases.0.atoms.B.occ"}})
    pair.start()
    out = w.instrument_feature({"feature": "peak", "on": False, "index": 0})
    assert list(pair.p.refinement._ties) == ["instrument.extra_components.0.eta"]
    pair.run(out["mark"])
    pair.model(instrument=out["instrument"])


@act(INSTRUMENT, "model.ts: ref.set_vary({}, False)")
def a_background_rebuilt(pair):
    w = pair.window
    pair.start()

    def change(build):
        ins = w.instrument()["instrument"]
        build(ins["background"])
        out = w.instrument_patch({"instrument": ins})
        pair.model(instrument=ins)
        # `ALONE` says these three stay empty
        assert not (out["released"] or out["held"] or out["freed"])
        if out["fixed"]:
            pair.line("model.ts: ref.set_vary({}, False)", repr(out["fixed"]))
        for call in out["calls"]:
            pair.run(call)
        pair.same()

    def cut(bg):
        del bg["two_theta"][1], bg["heights"][1]

    def fresh(bg):
        for height in bg["heights"]:
            height["vary"] = False
        bg["two_theta"].insert(2, 17.0)
        bg["heights"].insert(2, {"value": 40.0, "vary": False})

    def pspline(bg):
        # the fit left the coefficients of these names free, and these are not
        bg.clear()
        bg.update(rx.BackgroundPSpline.for_range(3.0, 24.0).model_dump(mode="json"))

    def manual(bg):
        bg.clear()
        bg.update({"kind": "manual", "curve": "cubic", "two_theta": [3.0, 8.0, 14.0, 24.0],
                   "heights": [{"value": 50.0, "vary": True} for _ in range(4)]})

    change(pspline)
    change(manual)
    change(cut)
    change(fresh)


@act("Frame.svelte: p.doc.two_theta_limits", "Frame.svelte: p.set_excluded_regions(")
def range_and_regions(pair):
    pair.start()
    w = pair.window
    w.project_patch({"two_theta_limits": [20.123456, 99.5]})
    pair.line("Frame.svelte: p.doc.two_theta_limits", "(20.123456, 99.5)")
    w.project_patch({"excluded_regions": [[30.0, 31.5]]})
    pair.line("Frame.svelte: p.set_excluded_regions(", "[[30.0, 31.5]]")
    pair.same()
    w.project_patch({"two_theta_limits": None})
    pair.line("Frame.svelte: p.doc.two_theta_limits", "None")


@act("History.svelte: ref.checkout({})", "Frame.svelte: ref.checkout(", "Report.svelte: ref.checkout(")
def steps_restored_and_taken_back(pair):
    w = pair.window
    first = pair.p.history.order[0]
    fitted = pair.p.refinement._head_id
    w.project_patch({"two_theta_limits": [20.0, 100.0], "excluded_regions": [[30.0, 31.0]]})
    w.plan_put({"preset": "mccusker_structural"})
    pair.start()
    for site in ("Frame.svelte: ref.checkout(", "Report.svelte: ref.checkout("):
        for node in (first, fitted):
            out = w.history_checkout({"node_id": node, "settings": "keep"})
            pair.line(site, json.dumps(node))
            for call in out["kept"]:
                pair.run(call)
            pair.same()
    w.history_checkout({"node_id": fitted})
    pair.line("History.svelte: ref.checkout({})", json.dumps(fitted))


@act("History.svelte: p.history.annotate({}, label=", "History.svelte: p.history.tag(",
     "History.svelte: ref.checkout({})")
def steps_noted_named_and_branched(pair):
    w = pair.window
    first = pair.p.history.order[0]
    pair.start()
    w.history_annotate({"node_id": first, "label": "a \"note\""})
    pair.line("History.svelte: p.history.annotate({}, label=", json.dumps(first), json.dumps("a \"note\""))
    w.history_branch({"node_id": first, "name": "start"})
    pair.line("History.svelte: p.history.tag(", json.dumps(first), '"start"')
    pair.line("History.svelte: ref.checkout({})", json.dumps(first))
    assert pair.copy["p"].history[first].label == pair.p.history[first].label


@act("History.svelte: p.history.annotate({}, notes=", "History.svelte: ref.checkout({})")
def an_agents_proposal_answered(pair):
    w = pair.window
    pair.server = serve(w, port=0, open_browser=False, block=False)
    live = attach(state_dir=pair.root / "state")
    tips = []
    for value in (0.011, 0.013):
        copy = live.copy_project()
        copy.refinement.set_values({"instrument.zero_shift": value})
        copy.refinement.set_values({"instrument.profile.w": 0.012})
        tips.append(live.propose(copy, "why", title="A try").node)
    # a range the person set, which `ref.checkout` alone would take back
    w.project_patch({"two_theta_limits": [20.0, 100.0]})
    mine = pair.p.refinement._head_id
    pair.start()
    out = w.agent_answer({"node_id": tips[0], "answer": "decline", "reason": "not that"})
    for step in out["noted"]:
        pair.line("History.svelte: p.history.annotate({}, notes=", json.dumps(step["node"]), repr(step["notes"]))
    for node in pair.p.history.nodes:
        assert pair.copy["p"].history[node].notes == pair.p.history[node].notes
    for tip, what, to, why in ((tips[1], "accept", tips[1], ""), (tips[1], "go_back", mine, "too far")):
        out = w.agent_answer({"node_id": tip, "answer": what, "reason": why})
        pair.line("History.svelte: ref.checkout({})", json.dumps(to))
        assert out["kept"]
        for call in out["kept"]:
            pair.run(call)
        pair.same()
        # an offer left stays `accepted`, so Go back writes the reason alone (WP-2417)
        assert [step["notes"] for step in out["noted"]] == ([{"proposal_reason": why}] if why else [])
        for step in out["noted"]:
            pair.line("History.svelte: p.history.annotate({}, notes=", json.dumps(step["node"]), repr(step["notes"]))


@act("refine.ts: p.fit(plan=p.doc.plan)", 'refine.ts: p.fit(plan="mccusker_default")',
     'refine.ts: p.fit(plan="pawley_default")')
def run_plan(pair):
    w = pair.window
    pair.start()
    w.run({"kind": "fit"})
    pair.idle()
    pair.line("refine.ts: p.fit(plan=p.doc.plan)")
    pair.same()
    for p in (pair.p, pair.copy["p"]):
        p.doc.plan = None
        p.save()
    w.run({"kind": "fit"})
    pair.idle()
    pair.line('refine.ts: p.fit(plan="mccusker_default")')
    pair.same()
    out = w.structure_method({"phase": 0, "method": "pawley"})
    pair.model(structure=out["structure"])
    assert w.project_doc()["method"] == "pawley" and pair.p.doc.mode == "rietveld"
    w.run({"kind": "fit"})
    pair.idle()
    pair.line('refine.ts: p.fit(plan="pawley_default")')


@act("refine.ts: p.fit({}){}", "console.ts: p.fit(plan=rx.PlanSpec.model_validate_json(")
def refine_as_ticked(pair):
    w = pair.window
    pair.start()
    # after a plan the ticks are what it left free, which no setting says
    out = w.run({"kind": "fit", "ticked": True})
    assert not out["by_settings"]
    pair.idle()
    pair.line("console.ts: p.fit(plan=rx.PlanSpec.model_validate_json(", _twice(out["plan"]), "")
    pair.same()
    cleared = w.params_patch({"vary": {"*": False}})["changed"]["vary"]["*"]
    for vary in (False, None):
        pair.run(f"ref.set_vary({cleared!r}, {vary})")
    w.params_patch({"vary": {"phases.0.scale": True, "instrument.background.*": True}})
    pair.run('ref.set_vary("phases.0.scale", True)')
    pair.run('ref.set_vary("instrument.background.*", True)')
    pair.same("head")
    out = w.run({"kind": "fit", "ticked": True, "staged": False})
    assert out["by_settings"]
    pair.idle()
    pair.line("refine.ts: p.fit({}){}", "staged=False", "")
    pair.same("head")


@act("Plan.svelte: p.run_stage(rx.Stage(", "console.ts: p.run_stage(")
def one_stage_run(pair):
    w = pair.window
    pair.start()
    plain = {"name": "zero", "turn_on": ["instrument.zero_shift"], "turn_off": ["phases.0.scale"]}
    w.run({"kind": "stage", "stage": plain})
    pair.idle()
    pair.line("Plan.svelte: p.run_stage(rx.Stage(", '"zero"', '["instrument.zero_shift"]',
              ', turn_off=["phases.0.scale"]')
    pair.same()
    # one field away from its default, which the line above has no place for
    spec = {**plain, "turn_off": [], "max_iter": 3, "ftol": 1e-4}
    out = w.run({"kind": "stage", "stage": spec})
    pair.idle()
    assert "max_iter=3" in out["stage_call"] and "ftol=0.0001" in out["stage_call"]
    pair.run(out["stage_call"])
    pair.same()
    out = w.run({"kind": "stage", "stage": spec})
    pair.idle()
    pair.line("console.ts: p.run_stage(", _twice(spec))


@act("Interactive.svelte: ref.set_values(")
def values_from_the_sliders(pair):
    pair.start()
    values = {"instrument.zero_shift": 0.0187654321098765}
    pair.window.params_patch({"values": values})
    pair.line("Interactive.svelte: ref.set_values(", repr(values))


@act(STRUCTURE)
def a_candidate_adopted(pair):
    w = pair.window
    with w._cond:
        w._index_result = _answer(_candidate("medium", []))
    pair.start()
    out = w.index_adopt({"candidate": 0, "mode": "pawley"})
    pair.model(structure=out["structure"])
    for call in out["calls"]:
        pair.run(call)


@act()
def edits_typed_in_the_text_tab(pair):
    """The Text tab's lines come from the server, whole."""
    w = pair.window
    pair.start()
    doc = w.textdoc()
    text = doc["text"]
    text = re.sub(r"(?m)^(\s*zero_shift\s+@?\s*)\S+", r"\g<1>0.0123456789", text, count=1)
    assert text != doc["text"]
    out = w.textdoc_put({"text": text, "base_revision": doc["revision"]})
    assert out["applied"]
    for call in out["applied"]:
        pair.run(call)


EXPORTS = {
    "cif": "ref.write_cif(", "reflections": "ref.write_reflection_table(",
    "qpa": "ref.write_qpa_table(", "html": "rx.viz.write_html(",
    "result_json": "open(", "instrument_profile": "rx.save_instrument_profile(",
    "topas": "rx.write_topas_inp(", "fullprof": "rx.write_fullprof_pcr(",
    "gsas2": "rx.write_gsas2_phase_cif(", "gsas": "rx.write_gsas_exp(",
}
FOREIGN = ("topas", "fullprof", "gsas2", "gsas")
SUFFIX = {"topas": ".inp", "fullprof": ".pcr", "gsas2": ".cif", "gsas": ".EXP"}
#: a date, a random id or the file's own path, which two exports never share
VOLATILE = re.compile(r"\d{4}-\d\d-\d\d[T ]?[\d:.]*\S*|[0-9a-f]{12,}|(?:script|click)\.rex|\d+\.\d+ s")


def _exports(pair, kinds) -> None:
    folders = [pair.root / "by_click", pair.root / "by_line"]
    for folder in folders:
        folder.mkdir()
    for kind in kinds:
        name = f"out{SUFFIX.get(kind, '.txt')}"
        out = pair.window.export(kind, {"directory": str(folders[0]), "filename": name})
        to = folders[1] / name
        more = {"topas": ["p.data.crop(20.0, 100.0)"],
                "gsas2": [repr(str(to.with_suffix(".instprm")))],
                "gsas": [f", title={out.get('title')!r}", repr(str(to.with_suffix(".prm")))]}
        pair.line(f"FileMenu.svelte: {EXPORTS[kind]}", repr(str(to)), *more.get(kind, []))
        wrote = {f.name for f in folders[0].iterdir()}
        assert wrote == {f.name for f in folders[1].iterdir()}, kind
        for file in wrote:
            texts = [VOLATILE.sub("", (f / file).read_text(encoding="utf-8")) for f in folders]
            assert texts[1] == texts[0], (kind, file)
            for f in folders:
                (f / file).unlink()


@act("refine.ts: p.fit(plan=p.doc.plan)",
     *(f"FileMenu.svelte: {start}" for kind, start in EXPORTS.items() if kind not in FOREIGN))
def every_file_of_a_fit(pair):
    """The line writes the file the dialog wrote."""
    pair.start()
    pair.window.run({"kind": "fit"})
    pair.idle()
    pair.line("refine.ts: p.fit(plan=p.doc.plan)")
    _exports(pair, [kind for kind in EXPORTS if kind not in FOREIGN])


@act(*(f"FileMenu.svelte: {EXPORTS[kind]}" for kind in FOREIGN))
def every_other_programs_input(pair):
    w = pair.window
    w.project_patch({"two_theta_limits": [20.0, 100.0]})
    w.params_patch({"values": {"instrument.profile.x": 0.001, "instrument.profile.y": 0.001}})
    pair.start()
    _exports(pair, FOREIGN)


# ----------------------------------------------------------------------
@pytest.mark.parametrize("name", list(CASES))
def test_the_line_does_what_the_click_did(name, pair):
    case = CASES[name]
    case.run(pair)
    if pair.lines and name not in ("ticks_in_bulk_and_cleared", "one_atoms_displacements_cleared",
                                   "pawley_and_back", "refine_as_ticked"):
        pair.same()
    assert set(case.sites) <= set(pair.said), "a declared line was never run"
    assert set(pair.said) <= set(case.sites) | {_site(STRUCTURE), _site(INSTRUMENT)}


def test_every_line_has_a_case_or_a_reason():
    run = {site for case in CASES.values() for site in case.sites}
    alone = {_site(start) for start in ALONE}
    assert not set(SITES) - run - alone, "lines nobody runs: add a case, or say why not"
    assert not alone & run - {_site("Params.svelte: ref.edit({})  # limits and restraints")}
    assert len(alone) == len(ALONE)


# ----------------------------------------------------------------------
# names
# ----------------------------------------------------------------------
#: names a line shows that a reader has to import, and where from
ELSEWHERE = {"structure_from_cif": "rietx.crystallography.cif", "list_scans": "rietx.io.readers",
             "get_spacegroup": "rietx.crystallography.symmetry"}
#: what the page or the reader binds
BOUND = {"p", "ref", "rx", "structure", "instrument", "session", "result", "token", "patterns", "first",
         "shutil", "subprocess", "Path", "open", "sys", "range", "_", "x"}


def test_every_name_a_line_uses_exists():
    """A renamed or moved name leaves the line printing the old one."""
    import importlib

    wrong = []
    for name, parts in SITES.items():
        # values side by side are one argument and those that may follow it
        said = re.sub("\0+", "x", "".join("\0" if part is None else part for part in parts))
        try:
            tree = ast.parse(said)
        except SyntaxError:
            continue   # a value that is a whole argument: `test_gui_console_python` fills it
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id not in BOUND:
                home = importlib.import_module(ELSEWHERE.get(node.id, "rietx"))
                if not hasattr(home, node.id):
                    wrong.append(f"{name}: {node.id}")
            if isinstance(node, ast.Attribute):
                dotted = ast.unparse(node)
                if re.fullmatch(r"rx(\.\w+)+", dotted):
                    at = rx
                    for part in dotted.split(".")[1:]:
                        at = getattr(at, part, None)
                    if at is None:
                        wrong.append(f"{name}: {dotted}")
    assert not wrong, "\n".join(wrong)


# ----------------------------------------------------------------------
# lines the server words, for acts on what the window holds
# ----------------------------------------------------------------------
def test_the_search_line_names_what_the_form_set():
    from rietx.gui.session import _index_call
    from rietx.schemas.indexing import IndexingControls

    line = _index_call(IndexingControls(), None)
    assert line == "result = rx.index_pattern(peaks, data=data, instrument=instrument)"
    controls = IndexingControls.model_validate({
        "search": {"systems": ["cubic"], "preset": "full"}, "engines": ["dichotomy"],
        "validate_candidates": False, "check_top": 3, "formula": "LaB6", "temperature": 100.0})
    line = _index_call(controls, (20.0, 100.0))
    asked = {}
    bound = {"rx": SimpleNamespace(index_pattern=lambda peaks, **kw: asked.update(kw),
                                   SearchSpecSpec=rx.SearchSpecSpec),
             "peaks": None, "data": None, "instrument": None}
    exec(line, bound)
    assert asked.pop("spec") == controls.search.to_spec()
    asked.pop("data"), asked.pop("instrument")
    assert asked == {"preset": "full", "engines": ["dichotomy"], "validate": False, "check_top": 3,
                     "formula": "LaB6", "temperature": 100.0, "two_theta_limits": (20.0, 100.0)}


def test_the_series_line_passes_arguments_the_call_takes():
    """Its patterns are the window's, so the line is read and not run."""
    import inspect

    from rietx.sequential import SequentialRefinement

    source = (SRC / "next" / "Series.svelte").read_text(encoding="utf-8")
    body = source[source.index("function callText()"):source.index("async function start()")]
    said = set(re.findall(r"\b([a-z_]+)=(?!=)", body))
    takes = {*inspect.signature(SequentialRefinement.fit).parameters,
             *inspect.signature(rx.refine_sequential).parameters,
             *inspect.signature(rx.Declaration).parameters}
    assert {"mode", "plan", "two_theta_limits", "labels", "staged"} <= said <= takes


def test_a_typed_peak_position_is_printed_whole(pair):
    pair.window.peaks_pick({})
    answer = pair.window.peaks_add({"two_theta": 15.3842917})
    assert answer["api_call"] == "session.add_peak(15.3842917)"


def test_the_case_fails_on_a_line_short_of_an_argument(pair):
    """The line this file was written for, with the geometry left out."""
    name = _site("Plan.svelte: p.doc.plan = rx.PlanSpec.from_plan(")
    whole = SITES[name]
    try:
        SITES[name] = [*whole[:4], "))"]   # …(name, mode))
        with pytest.raises(AssertionError, match="2 values to fill, 3 given"):
            CASES["preset_on_a_bragg_brentano_instrument"].run(pair)
    finally:
        SITES[name] = whole
    with pytest.raises(GuiError):
        pair.window.plan_put({"preset": "nothing"})
