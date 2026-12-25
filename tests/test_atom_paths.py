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
from rietx.schemas.structure import BondRestraint, ValueRestraint

DATA = Path(__file__).parent / "data"

SRC = Path(rx.__file__).parent

#: Digits read after ``atoms\.`` by a pattern, or an atom's path written out.
_SPELLED = re.compile(r"atoms\\\.\(?\\d|^(?:phases\.[^.\s]+)?\.?atoms\.\d+")
#: Keys of a foreign document, which no parameter table holds (``io/recipe.py``).
_FOREIGN = re.compile(r"^payload\.phases\.")


def _docstrings(tree: ast.AST) -> set[int]:
    """The ids of the strings that stand alone as a statement."""
    return {id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Expr)}


def _of_atoms(tree: ast.AST, node: ast.Subscript) -> bool:
    """Whether a path's fourth segment is used to index a list of atoms."""
    return any(isinstance(n, ast.Subscript) and "atoms" in ast.unparse(n.value)
               and any(child is node for child in ast.walk(n.slice))
               for n in ast.walk(tree))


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
        elif (isinstance(node, ast.Constant) and isinstance(node.value, str)
              and id(node) not in prose and _SPELLED.search(node.value)):
            lines.append(node.lineno)
    return lines


def test_no_other_module_spells_an_atom_path():
    found = [f"{path.relative_to(SRC).as_posix()}:{line}"
             for path in sorted(SRC.rglob("*.py")) if path.name != "_atom_paths.py"
             for line in _spellings(ast.parse(path.read_text(encoding="utf-8")))]
    assert not found, ("build or read an atom's path with rietx._atom_paths:\n"
                       + "\n".join(found))


@pytest.mark.parametrize("code", [
    'f"phases.{i}.atoms.{j}.biso"', 'f"{base}.atoms.{j}"',
    'r"phases\\.\\d+\\.atoms\\.(\\d+)"', '"phases.0.atoms.3.biso"',
    'phase.atoms[int(base.split(".")[3])]', 'f"{path}.atoms.0.occ"',
    '"phases.{}.atoms.0.biso"'])
def test_the_scan_sees_each_way_of_spelling_one(code):
    assert _spellings(ast.parse(f"x = {code}")) == [1]


def test_a_path_built_is_the_path_read_back():
    labels = ["O1", "O2", "O3"]
    for j, base in enumerate(_atom_paths.bases(2, labels)):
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
    assert _atom_paths.locate("phases.0.atoms.1.biso", phases) == (0, 1)
    assert _atom_paths.locate("phases.0.atoms.2.biso", phases) is None
    assert _atom_paths.locate("phases.1.atoms.0.biso", phases) is None
    with pytest.raises(IndexError):
        _atom_paths.base(0, ["O1"], 1)


def _refinement() -> tuple[rx.Refinement, rx.PatternData]:
    """PbSO₄ with what reaches an atom by its path: an anisotropic site, a tie,
    a hold, a value restraint and a bond."""
    phase = to_structure(read_gsas2_gpx(DATA / "gsas2_pbso4.gpx")).phases[0]
    base = dict(zip([a.label for a in phase.atoms],
                    _atom_paths.bases(0, phase.atoms), strict=True))
    phase.restraints = [
        ValueRestraint(path=f"{base['O5']}.biso", target=0.9, sigma=0.2),
        BondRestraint(atom_i="S2", atom_j="O3", target=1.47, sigma=0.01)]
    ref = rx.Refinement(rx.Structure(phases=[phase]),
                        rx.Instrument.constant_wavelength_neutron(1.5), history=False)
    tt = np.arange(10.0, 90.0, 0.1)
    y = 100.0 + 1e3 * np.asarray(ref.predict(tt))
    data = rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist(),
                          sigma=np.sqrt(y).tolist())
    ref.set_values({f"{base['Pb1']}.biso": 0.8, f"{base['O4']}.occ": 0.97})
    ref.tie(f"{base['O4']}.biso", f"{base['O3']}.biso")
    ref.set_vary(["instrument.background.*", "phases.0.scale", "phases.0.cell.*", "phases.*.atoms.*.biso",
                  "phases.*.atoms.*.dof.*"], True)
    ref.hold(f"{base['S2']}.biso")
    return ref, data


def _answer(labels: bool) -> tuple[dict, float]:
    ref, data = _refinement()
    result = ref.fit(data)
    atoms = [a.label for a in ref.structure.phases[0].atoms]
    rows = {}
    for p in result.parameters:
        at = _atom_paths.split(p.path)
        if at is not None:
            assert at.atom.isdecimal() is not labels
            name = f"{atoms[_atom_paths.place(at.atom, atoms)]}.{at.rest}"
        else:
            name = p.path
        rows[name] = (p.value, p.stderr)
    return rows, result.statistics.rwp


def test_the_two_functions_are_the_whole_spelling(monkeypatch):
    """A path that wrote the label would need :func:`segment` and :func:`place`
    changed and nothing else: with the two swapped here, the same fit lands on
    the same numbers to the last bit, its paths now naming ``O3``."""
    def name(atom):
        return atom if isinstance(atom, str) else atom.label

    numbered = _answer(labels=False)
    monkeypatch.setattr(_atom_paths, "segment", lambda atoms, j: name(atoms[j]))
    monkeypatch.setattr(_atom_paths, "place", lambda atom, atoms: next(
        (j for j, a in enumerate(atoms) if name(a) == atom), None))
    labelled = _answer(labels=True)
    assert labelled == numbered
    assert any(key.startswith("O3.dof") for key in numbered[0])
