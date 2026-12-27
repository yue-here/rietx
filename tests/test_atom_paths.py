"""How a dot-path names an atom is decided in one module (WP-2140)."""

from __future__ import annotations

import ast
import itertools
import re
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx import _atom_paths
from rietx.io.projects.gsas2 import read_gsas2_gpx, to_structure
from rietx.report import predict_then_verify
from rietx.schemas.structure import ExpressionRestraint, LinearRestraint, ValueRestraint

DATA = Path(__file__).parent / "data"

SRC = Path(rx.__file__).parent

#: Digits read after ``atoms\.`` by a pattern, or an atom's path written out.
_SPELLED = re.compile(r"atoms\\\.\(?\\d|^(?:phases\.[^.\s]+)?\.?atoms\.\d+")
#: Keys of a foreign document, which no parameter table holds (``io/recipe.py``).
_FOREIGN = re.compile(r"^payload\.phases\.")


#: The module itself, and the reader of documents whose paths count atoms (``migrate.LABEL_PATHS_SINCE``).
_READERS = ("_atom_paths.py", "schemas/migrate.py")


def _docstrings(tree: ast.AST) -> set[int]:
    """The ids of the strings that stand alone as a statement."""
    return {id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Expr)}


def _of_atoms(tree: ast.AST, node: ast.Subscript) -> bool:
    """Whether a path's fourth segment is used to index a list of atoms."""
    return any(isinstance(n, ast.Subscript) and "atoms" in ast.unparse(n.value)
               and any(child is node for child in ast.walk(n.slice))
               for n in ast.walk(tree))


def _counts_atoms(node: ast.AST) -> bool:
    """Whether ``node`` indexes a list of atoms with a number read out of a text."""
    return (isinstance(node, ast.Subscript) and re.search(r"\batoms$", ast.unparse(node.value))
            and any(isinstance(n, ast.Call) and getattr(n.func, "id", None) == "int"
                    for n in ast.walk(node.slice)))


def _spellings(tree: ast.AST) -> list[int]:
    """The lines of ``tree`` that build an atom's path or match one by digits."""
    prose, lines = _docstrings(tree), []
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            parts = node.values
            if isinstance(parts[0], ast.Constant) and _FOREIGN.search(parts[0].value):
                continue
            for before, after in itertools.pairwise(parts):
                if (isinstance(before, ast.Constant)
                        and re.search(r"\batoms\\?\.\(?$", before.value)
                        and isinstance(after, ast.FormattedValue)
                        and getattr(after.value, "id", None) != "SEGMENT"):
                    lines.append(node.lineno)
        elif (isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant)
              and node.slice.value == 3 and isinstance(node.value, ast.Call)
              and getattr(node.value.func, "attr", None) == "split"
              and _of_atoms(tree, node)):
            lines.append(node.lineno)
        elif _counts_atoms(node):
            lines.append(node.lineno)
        elif (isinstance(node, ast.Constant) and isinstance(node.value, str)
              and id(node) not in prose and _SPELLED.search(node.value)):
            lines.append(node.lineno)
    return sorted(set(lines))


def test_no_other_module_spells_an_atom_path():
    found = [f"{path.relative_to(SRC).as_posix()}:{line}"
             for path in sorted(SRC.rglob("*.py")) if path.relative_to(SRC).as_posix() not in _READERS
             for line in _spellings(ast.parse(path.read_text(encoding="utf-8")))]
    assert not found, ("build or read an atom's path with rietx._atom_paths:\n"
                       + "\n".join(found))


@pytest.mark.parametrize("code", [
    'f"phases.{i}.atoms.{j}.biso"', 'f"{base}.atoms.{j}"',
    'r"phases\\.\\d+\\.atoms\\.(\\d+)"', '"phases.0.atoms.3.biso"',
    'phase.atoms[int(base.split(".")[3])]', 'f"{path}.atoms.0.occ"',
    '"phases.{}.atoms.0.biso"', 'phase.atoms[int(site.rsplit(".", 1)[1])]'])
def test_the_scan_sees_each_way_of_spelling_one(code):
    assert _spellings(ast.parse(f"x = {code}")) == [1]


def test_a_path_built_is_the_path_read_back():
    labels = ["O1", "O2", "O3"]
    for j, base in enumerate(_atom_paths.bases(2, labels)):
        assert base == f"phases.2.atoms.{labels[j]}"
        at = _atom_paths.split(f"{base}.moment.dof0")
        assert (at.base, at.phase, at.rest) == (base, 2, "moment.dof0")
        assert _atom_paths.place(at.atom, labels) == j
        assert _atom_paths.split(base).rest == ""


@pytest.mark.parametrize("path", [
    "phases.0.cell.a", "phases.*.atoms.*.biso", "phases.0.atoms.*.biso",
    "instrument.zero_shift", "phases.0.rigid_bodies.0.origin.x", "phases.0.atoms"])
def test_a_path_on_no_one_atom_is_none(path):
    assert _atom_paths.split(path) is None


def test_an_atom_the_phase_lacks_is_none():
    phases = [type("P", (), {"atoms": ["O1", "O2"]})()]
    assert _atom_paths.locate("phases.0.atoms.O2.biso", phases) == (0, 1)
    assert _atom_paths.locate("phases.0.atoms.O3.biso", phases) is None
    assert _atom_paths.locate("phases.1.atoms.O1.biso", phases) is None
    assert _atom_paths.locate("phases.0.atoms.1.biso", phases) is None
    with pytest.raises(IndexError):
        _atom_paths.base(0, ["O1"], 1)


def _refinement() -> tuple[rx.Refinement, rx.PatternData]:
    """PbSO₄ with what reaches an atom by its path: a tie, a hold, a value, a sum and a formula restraint."""
    phase = to_structure(read_gsas2_gpx(DATA / "gsas2_pbso4.gpx")).phases[0]
    phase.restraints = [ValueRestraint(path="phases.0.atoms.O5.biso", target=0.9, sigma=0.2)]
    structure = rx.Structure(phases=[phase], restraints=[
        LinearRestraint(terms=[("phases.0.atoms.O3.occ", 1.0), ("phases.0.atoms.O5.occ", 1.0)],
                        target=2.0, sigma=0.01),
        ExpressionRestraint(expression="max(0, b - 2)", paths={"b": "phases.0.atoms.O5.biso"}, sigma=0.1)])
    ref = rx.Refinement(structure, rx.Instrument.constant_wavelength_neutron(1.5), history=False)
    tt = np.arange(10.0, 90.0, 0.1)
    y = 100.0 + 1e3 * np.asarray(ref.predict(tt))
    data = rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist(), sigma=np.sqrt(y).tolist())
    ref.tie("phases.0.atoms.O4.biso", "phases.0.atoms.O3.biso")
    ref.hold("phases.0.atoms.S2.biso")
    return ref, data


def _reordered(atoms: list) -> None:
    atoms.insert(0, atoms.pop())


def _inserted(atoms: list) -> None:
    extra = atoms[0].model_copy(deep=True)
    extra.label, extra.occ.value, extra.y.value = "Pb9", 0.01, 0.6
    atoms.insert(0, extra)


def _removed(atoms: list) -> None:
    del atoms[0]


@pytest.mark.parametrize("in_place", [False, True], ids=["edit", "in place"])
@pytest.mark.parametrize("change", [_reordered, _inserted, _removed])
def test_every_reference_stays_on_its_atom(change, in_place):
    """A tie, a hold, the three restraints that hold a path, and a plan's literal keep the atom they were written
    for when the list changes around it, whether ``edit`` made the change or the caller did."""
    ref, data = _refinement()
    if in_place:
        change(ref.structure.phases[0].atoms)
    else:
        structure = ref.structure.model_copy(deep=True)
        change(structure.phases[0].atoms)
        ref.edit(structure=structure)
    rows = {r.path: r for r in ref.parameters()}
    assert "phases.0.atoms.O3.biso" in str(rows["phases.0.atoms.O4.biso"].tie)
    assert not rows["phases.0.atoms.S2.biso"].vary
    assert ref.structure.phases[0].restraints[0].path == "phases.0.atoms.O5.biso"
    total, formula = ref.structure.restraints
    assert [t[0] for t in total.terms] == ["phases.0.atoms.O3.occ", "phases.0.atoms.O5.occ"]
    assert formula.paths == {"b": "phases.0.atoms.O5.biso"}
    result = ref.fit(data, plan=rx.RefinementPlan(stages=[
        rx.Stage("one", ["phases.0.scale", "phases.0.atoms.O5.biso", "phases.0.atoms.O3.biso",
                         "phases.0.atoms.S2.biso"], max_iter=3)]))
    assert sorted(result.stages[0].freed) == [
        "phases.0.atoms.O3.biso", "phases.0.atoms.O5.biso", "phases.0.scale"]


REFUSED = r"phases\.0\.atoms\.O5\."


@pytest.mark.parametrize("call", [
    lambda ref, data: ref.set_vary("phases.0.atoms.4.biso"),
    lambda ref, data: ref.set_values({"phases.0.atoms.4.biso": 1.0}),
    lambda ref, data: ref.tie("phases.0.atoms.4.occ", "phases.0.atoms.O3.occ"),
    lambda ref, data: ref.tie("phases.0.atoms.O3.occ", "phases.0.atoms.4.occ"),
    lambda ref, data: ref.tie_equal(["phases.0.atoms.O3.occ", "phases.0.atoms.4.occ"]),
    lambda ref, data: ref.untie("phases.0.atoms.4.biso"),
    lambda ref, data: ref.hold("phases.0.atoms.4.biso"),
    lambda ref, data: ref.unhold("phases.0.atoms.4.biso"),
    lambda ref, data: ref.profile_interval(data, "phases.0.atoms.4.biso"),
    lambda ref, data: ref.set_vary("phases.0.atoms.4.dof.*"),
    lambda ref, data: ref.run_stage(data, rx.Stage("s", ["phases.0.atoms.4.dof.*"])),
    lambda ref, data: ref.fit(data, plan=rx.RefinementPlan(stages=[
        rx.Stage("a", ["phases.*.scale"]), rx.Stage("b", ["phases.0.atoms.4.biso"])])),
], ids=["set_vary", "set_values", "tie", "tie source", "tie_equal", "untie", "hold", "unhold", "interval", "glob",
        "run_stage", "plan"])
def test_a_counted_atom_is_refused_with_its_label(call):
    """The likeliest misuse: a script written for 1.14.0.  Nothing moves first."""
    ref, data = _refinement()
    before = [(r.path, r.value, r.vary) for r in ref.parameters()]
    with pytest.raises(ValueError, match=REFUSED):
        call(ref, data)
    assert [(r.path, r.value, r.vary) for r in ref.parameters()] == before


@pytest.mark.parametrize("call", [
    lambda joint: joint.untie("phases.0.atoms.4.*"),
    lambda joint: joint.untie("phases.*.atoms.4.*"),
    lambda joint: joint.profile_interval([], "pattern.1.phases.0.atoms.4.biso"),
], ids=["untie", "untie glob", "interval"])
def test_a_counted_atom_is_refused_by_a_joint_fit(call):
    ref, _ = _refinement()
    joint = rx.JointRefinement(ref.structure, [ref.instrument, ref.instrument])
    with pytest.raises(ValueError, match=REFUSED):
        call(joint)


def test_a_pattern_over_an_atom_a_joint_fit_lacks_is_unknown():
    """Bare or scoped to one pattern, where the row is shared or a pattern's own."""
    ref, _ = _refinement()
    for own in ([], ["phases.0.atoms.*.biso"]):
        table = rx.JointRefinement(ref.structure, [ref.instrument, ref.instrument],
                                   declare=rx.Declaration(per_pattern=own)).mtable
        lost = ["phases.0.atoms.O9.b*", "pattern.1.phases.0.atoms.O9.b*", "phases.*.atoms.O9.b*",
                "pattern.*.phases.0.atoms.[0-3].b*"]
        assert table.unknown_paths([*lost, "phases.0.atoms.O5.b*", "pattern.1.phases.0.atoms.O5.b*",
                                    "phases.*.atoms.O*.b*"]) == lost


def test_a_counted_atom_in_a_suggested_step_is_refused():
    """A suggestion kept from before 0.64 said that the model has no such parameter."""
    ref, data = _refinement()
    ref.fit(data, plan=rx.RefinementPlan(stages=[rx.Stage("s", ["phases.*.scale"], max_iter=3)]))
    with pytest.raises(ValueError, match=REFUSED):
        predict_then_verify(ref, data, rx.SuggestedAction(
            kind="refine_biso", confidence=0.9, rationale="", parameter_paths=["phases.0.atoms.4.biso"]))


def test_a_counted_atom_in_a_restraint_is_refused_with_its_label():
    ref, _ = _refinement()
    phase = ref.structure.phases[0].model_dump()
    phase["restraints"] = [{"kind": "value", "path": "phases.0.atoms.4.biso", "target": 1.0, "sigma": 0.1}]
    with pytest.raises(ValueError, match=r"atoms\[4\]\.label|" + REFUSED):
        rx.Structure(phases=[rx.Phase.model_validate(phase)])


def test_a_place_past_the_end_of_the_list_names_no_atom_in_a_plan():
    """A plan is written for many models, so it says so and refines the rest."""
    ref, data = _refinement()
    result = ref.fit(data, plan=rx.RefinementPlan(stages=[
        rx.Stage("s", ["phases.*.scale", "phases.0.atoms.9.biso"], max_iter=3)]))
    assert "STAGE_PATH_UNKNOWN" in {d.code for d in result.diagnostics}


@pytest.mark.parametrize("label, said", [
    ("O3", "more than once"), ("O5.a", "holds '.'"), ("O*", "holds '*'"), ("5", "digits only")])
def test_a_label_assigned_in_place_that_no_path_can_carry_is_refused(label, said):
    """An assignment runs no validator.  Two atoms called O3 shared one path, and a value
    written to it went to one of them without a word."""
    ref, _ = _refinement()
    ref.structure.phases[0].atoms[4].label = label
    for ask in (ref.parameters, lambda: ref.set_vary("phases.0.atoms.O3.occ")):
        with pytest.raises(ValueError, match=re.escape(said)):
            ask()


def test_a_plan_over_an_atom_that_was_renamed_says_so():
    """Its globs name the old label.  A pattern over it said nothing, and the
    coordinates stopped refining (WP-2140)."""
    ref, data = _refinement()
    plan = rx.RefinementPlan(stages=[rx.Stage("s", [
        "phases.*.scale", "phases.0.atoms.O5.dof.*", "phases.0.atoms.O4.adp.*"], max_iter=3)])
    assert not [d for d in ref.fit(data, plan=plan).diagnostics if d.code == "STAGE_PATH_UNKNOWN"]
    structure = ref.structure.model_copy(deep=True)
    structure.phases[0].atoms[4].label = "O5b"
    ref.edit(structure=structure)
    (said,) = [d for d in ref.fit(data, plan=plan).diagnostics if d.code == "STAGE_PATH_UNKNOWN"]
    assert said.where == ["phases.0.atoms.O5.dof.*"]
    assert "phases.0.atoms.O5b.dof" in said.message


def test_a_plan_pattern_that_picks_no_atom_says_so():
    """``atoms.[0-3]`` freed the first four atoms while a path counted them.  It then
    matched nothing, and the fit ended without a word (hunt 5 of 2026-12-25)."""
    ref, data = _refinement()
    lost = ["phases.0.atoms.[0-3].biso", "phases.*.atoms.Zr*.dof.*", "phases.1.cell.*"]
    result = ref.fit(data, plan=rx.RefinementPlan(stages=[rx.Stage("s", [
        "phases.*.scale", "phases.*.atoms.O*.biso", "phases.?.cell.*", *lost], max_iter=3)]))
    said = [d for d in result.diagnostics if d.code == "STAGE_PATH_UNKNOWN"]
    assert [d.where for d in said] == [[g] for g in lost]
    assert "named by its label" in said[0].message and "Did you mean" not in said[1].message


def test_a_component_the_model_lacks_is_still_a_silent_miss():
    """Every glob the shipped plans write, and a named atom without the family asked for."""
    from rietx.params.vector import ParameterTable
    from rietx.strategy.staged import PLAN_PRESETS

    ref, _ = _refinement()
    table = ParameterTable(ref.structure, ref.instrument)
    globs = [g for build in PLAN_PRESETS.values() for s in build().stages
             for g in (*s.turn_on, *s.turn_off) if "*" in g]
    assert len(globs) > 50
    assert table.unknown_paths([*globs, "phases.*.microstrain.dof.*", "phases.0.texture.*",
                                "phases.0.atoms.O4.adp.*", "*.atoms.*.moment.*"]) == []


def test_two_labels_apart_by_case_alone_are_two_atoms():
    """``Fe1`` and ``FE1``.  ``fnmatch.fnmatch`` folds case on Windows, and an ``.rxt``
    line over one atom reached both there."""
    ref, _ = _refinement()
    structure = ref.structure.model_copy(deep=True)
    structure.phases[0].atoms[4].label = "o3"
    ref.edit(structure=structure)
    assert ref.set_vary("phases.0.atoms.O3.b*") == ["phases.0.atoms.O3.biso"]
    folds = [f"{path.relative_to(SRC).as_posix()}:{node.lineno}"
             for path in sorted(SRC.rglob("*.py"))
             for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
             if (isinstance(node, ast.Attribute) and node.attr in ("fnmatch", "filter")
                 and getattr(node.value, "id", None) == "fnmatch")
             or (isinstance(node, ast.ImportFrom) and node.module == "fnmatch"
                 and any(a.name != "fnmatchcase" for a in node.names))]
    assert folds == [], "use fnmatch.fnmatchcase"


@pytest.mark.parametrize(("rest", "equation"), [
    ("biso", {"basis": "polynomial", "terms": [[], ["T"]]}),
    ("b*", {"basis": "polynomial", "terms": [[], ["T"]]}),
    ("biso", {"basis": "expression", "expression": "slope * T"})])
def test_an_equation_targeting_an_atom_by_its_place_is_given_its_label(rest, equation):
    """A 1.14.0 script wrote ``target="phases.0.atoms.0.biso"``, as the TOPAS page showed."""
    phase = to_structure(read_gsas2_gpx(DATA / "gsas2_pbso4.gpx")).phases[0]
    instruments = [rx.Instrument.constant_wavelength_neutron(1.5) for _ in range(3)]
    with pytest.raises(ValueError, match=rf"phases\.0\.atoms\.0\.{re.escape(rest)}' is now "
                                         rf"'phases\.0\.atoms\.Pb1\.{re.escape(rest)}'"):
        rx.JointRefinement(
            rx.Structure(phases=[phase]), instruments,
            coordinates=rx.CoordinateTable(columns={"T": [100.0, 200.0, 300.0]}),
            variables={"slope": rx.Parameter(value=0.01)} if "expression" in equation else {},
            declare=rx.Declaration(parametric=[rx.ParametricEquation(
                name="b", target=f"phases.0.atoms.0.{rest}", **equation)]))
