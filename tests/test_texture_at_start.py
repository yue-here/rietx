"""A texture the refined atoms took up is read at the coordinates they began from (WP-2004).

One synthetic triclinic pattern, platy along (100) with March r = 0.5 and no
texture in the model.  The refinement puts an oxygen 1.6 Å from its place and
the final report's texture screen no longer fires.  What was planted is the
reference value, so these rows verify.
"""

from __future__ import annotations

import numpy as np
import pytest

import rietx as rx
from rietx.model.forward import compile_model
from rietx.params.vector import ParameterTable
from rietx.schemas.common import Parameter
from rietx.schemas.instrument import BackgroundChebyshev

ATOMS = (("Ti", "Ti", (0.0, 0.0, 0.0)), ("O1", "O", (0.21, 0.37, 0.44)),
         ("O2", "O", (0.70, 0.18, 0.23)), ("O3", "O", (0.43, 0.85, 0.20)),
         ("Si", "Si", (0.60, 0.42, 0.35)))
CELL = dict(a=5.1, b=6.3, c=7.4, alpha=82.0, beta=97.0, gamma=108.0)
SCALE = rx.Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"])
FREE = ["phases.*.atoms.*.dof.*", "phases.*.atoms.*.biso"]
PLAN = rx.RefinementPlan(stages=[SCALE, rx.Stage("coordinates", FREE)])


def _structure(r: float | None = None, moved: float = 0.0) -> rx.Structure:
    rng = np.random.default_rng(0)
    atoms = []
    for label, species, xyz in ATOMS:
        xyz = np.array(xyz) + (rng.normal(0.0, moved, 3) if label != "Ti" else 0.0)
        atoms.append(rx.Atom(
            label=label, species=species, biso=Parameter(value=0.5, min=0.0, max=10.0),
            **{c: Parameter(value=float(v)) for c, v in zip("xyz", xyz, strict=True)}))
    return rx.Structure(phases=[rx.Phase(
        name="p", space_group="P -1", atoms=atoms, scale=Parameter(value=2e-3),
        cell=rx.Cell(**{k: Parameter(value=v) for k, v in CELL.items()}),
        preferred_orientation=None if r is None else rx.PreferredOrientation(
            axis=(1, 0, 0), r=Parameter(value=r, min=0.1, max=10.0)))])


def _instrument() -> rx.Instrument:
    ins = rx.Instrument.debye_scherrer(wavelength=1.0)
    ins.profile.w.value = 1e-2
    ins.background = BackgroundChebyshev(
        coefficients=[Parameter(value=v) for v in (60.0, -4.0, 1.0)])
    return ins


def _data(r: float | None) -> rx.PatternData:
    tt = np.arange(5.0, 35.0, 0.02)
    structure, ins = _structure(r), _instrument()
    table = ParameterTable(structure, ins)
    model = compile_model(structure, ins, rx.PatternData(
        two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist()), mode="rietveld")
    y = np.maximum(model.evaluate(table.decode(table.x0())), 1.0)
    y = np.random.default_rng(5).poisson(y).astype(float)
    return rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist())


def _fit(data, structure, plan=PLAN) -> rx.Refinement:
    ref = rx.Refinement(structure, _instrument(), history=False)
    ref.fit(data, plan=plan)
    return ref


def _action(report):
    found = [a for a in report.suggested_actions
             if a.kind == "refine_preferred_orientation"]
    assert len(found) <= 1
    return found[0] if found else None


def _worst(ref) -> float:
    """The atom furthest from the truth, in Å (an upper bound: |Δ|₁ by edge)."""
    atoms = ref.fitted_structure.phases[0].atoms
    return max(sum(abs(getattr(a, c).value - v) * edge for c, v, edge in zip(
        "xyz", xyz, (CELL["a"], CELL["b"], CELL["c"]), strict=True))
        for a, (_l, _s, xyz) in zip(atoms, ATOMS, strict=True))


@pytest.fixture(scope="module")
def textured() -> rx.PatternData:
    return _data(0.5)


@pytest.fixture(scope="module")
def silent(textured) -> rx.Refinement:
    return _fit(textured, _structure(moved=0.003))


@pytest.mark.xdist_group("texture_at_start")
def test_the_start_names_the_texture_the_atoms_took_up(silent):
    report = silent.report()
    assert not report.texture[0].detected
    (row,) = report.texture_at_start
    assert row.detected and row.best_axis == (1, 0, 0), row
    assert row.march_coefficient == pytest.approx(0.5, abs=0.05)
    action = _action(report)
    assert "atoms back where the fit began" in action.rationale
    assert "free r before the atoms" in action.rationale


@pytest.mark.xdist_group("texture_at_start")
def test_following_it_puts_the_atoms_back(silent, textured):
    assert _worst(silent) > 1.0
    row = silent.report().texture_at_start[0]
    structure = _structure(moved=0.003)
    structure.phases[0].preferred_orientation = rx.PreferredOrientation(axis=row.best_axis)
    ref = _fit(textured, structure, rx.RefinementPlan(stages=[
        SCALE, rx.Stage("texture", ["phases.*.preferred_orientation.r"]), PLAN.stages[1]]))
    assert _worst(ref) < 0.1
    po = ref.fitted_structure.phases[0].preferred_orientation
    assert po.r.value == pytest.approx(0.5, abs=0.02)
    # the texture is in the model now, so there is nothing left to ask
    assert ref.report().texture_at_start is None


@pytest.mark.xdist_group("texture_at_start")
def test_no_texture_is_called_where_none_was_planted():
    data = _data(None)
    for moved in (0.003, 0.03):
        report = _fit(data, _structure(moved=moved)).report()
        assert not report.texture_at_start[0].detected
        assert _action(report) is None


@pytest.mark.xdist_group("texture_at_start")
def test_it_is_absent_where_no_atom_moved(textured):
    ref = _fit(textured, _structure(), rx.RefinementPlan(stages=[SCALE]))
    assert ref.report().texture_at_start is None
