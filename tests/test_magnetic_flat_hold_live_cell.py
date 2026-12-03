"""A stage that moves a cell angle keeps the flat-moment hold at its answer.

The flat-moment hold (#599) turns a moment onto its flat meridian and holds the
azimuth, and the answer asks again whether that azimuth is still flat.  The
moment frame is orthonormal in the unit-vector metric of the cell the stage
*started* at, while ``magnetic_f2`` reads the components through the live cell.
On main a stage that also freed the cell angle let the frame go stale: a turn
on the frame's coefficient sphere stopped being a rigid rotation, the flat
rotation about [111] read as moving the pattern (1.6e-5 of the modulus response
after a 2e-3° move, against the 1e-6 floor), the hold was released at the
answer, and the modulus came back with no esd or an esd of hundreds of μB.
Freeing only the cell length moves no angle, so that arm kept its hold.

The fixture is a synthetic NiO pattern on its rhombohedral subgroup R-3m:R
(a = 4.177/√2 Å), k = (½ ½ ½), BNS 2.7, with the published modulus and angle to
[111] of Pomjakushin (2024), *Acta Cryst. B* **80**, 385,
https://doi.org/10.1107/S205252062400756X: |m| = 1.94 μB at ψ = 71°.  CW neutrons
at 1.886 Å, Poisson noise.  R-3m:R keeps its threefold for any α, so the
rotation about [111] is flat whatever α the fit reaches.
"""

from __future__ import annotations

import importlib
import math
from fractions import Fraction

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.magnetic.isotropy import candidates
from rietx.crystallography.magnetic.moments import unit_metric
from rietx.crystallography.magnetic.operators import (
    _crystalaxis_to_cartesian_matrix,
    moment_to_cartesian,
)
from rietx.crystallography.magnetic.supercell import magnetic_supercell
from rietx.model import compiled
from rietx.model.forward import compile_model
from rietx.params.vector import ParameterTable
from rietx.refine import _flat_rotation_axis, _reframe_at_answer
from rietx.schemas.common import Parameter as P
from rietx.schemas.structure import Atom, Cell, Moment, Phase

LAM = 1.886
TT = np.arange(5.0, 160.0, 0.05)
SITE = "phases.0.atoms.0"
MOMENT = f"{SITE}.moment"
A = "phases.0.parent_cell.cell.a"
ALPHA = "phases.0.parent_cell.cell.alpha"
BASE = ["phases.*.scale", "instrument.background.c*"]
MOM = BASE + ["phases.*.atoms.*.moment.dof*"]
CODES = ("FLAT_DIRECTION", "MOMENT_UNSUPPORTED")

# the module fixture ``data`` is shared by every fit here (tests/CLAUDE.md
# § Shared fixtures)
pytestmark = pytest.mark.xdist_group("magnetic-flat-hold-live-cell")


def _child(alpha: float) -> Phase:
    """NiO on R-3m:R at ``alpha``, its BNS 2.7 child with a Ni2+ moment."""
    ar = 4.177 / 2 ** 0.5

    def atom(label, xyz):
        return Atom(label=label, species=label, x=P(value=xyz[0]), y=P(value=xyz[1]),
                    z=P(value=xyz[2]), occ=P(value=1.0), biso=P(value=0.3))

    parent = Phase(name="NiO", space_group="R -3 m:R",
                   cell=Cell(**{k: P(value=ar) for k in "abc"},
                             **{k: P(value=alpha) for k in ("alpha", "beta", "gamma")}),
                   atoms=[atom("Ni", (0, 0, 0)), atom("O", (0.5, 0.5, 0.5))])
    half = (Fraction(1, 2),) * 3
    group = next(c for c in candidates(parent.space_group, (0, 0, 0), half).candidates
                 if c.bns_number == "2.7")
    return magnetic_supercell(parent, group, magnetic_species="Ni", ion="Ni2+",
                              magnitude=2.0).phase


def _with_moment(phase: Phase, components) -> Phase:
    phase = phase.model_copy(deep=True)
    g = phase.atoms[0].moment.g
    phase.atoms[0].moment = Moment.from_values(tuple(map(float, components)), "Ni2+",
                                               vary=True)
    phase.atoms[0].moment.g = g
    return phase


def _cell6(phase: Phase):
    return tuple(float(getattr(phase.cell, k).value)
                 for k in ("a", "b", "c", "alpha", "beta", "gamma"))


def _axis_111(cell):
    """[111] of the cubic parent, a lattice direction of the child, in Cartesian."""
    return (_crystalaxis_to_cartesian_matrix(cell) * np.array(cell[:3])) @ np.array(
        [-0.5, 1.0, 1.0])


def _truth_components(phase: Phase, psi=71.0, azimuth=30.0, mu=1.94):
    cell = _cell6(phase)
    u = _axis_111(cell)
    u /= np.linalg.norm(u)
    t = np.cross(u, [0.0, 0.0, 1.0])
    t /= np.linalg.norm(t)
    w = np.cross(u, t)
    ps, az = math.radians(psi), math.radians(azimuth)
    m = mu * (math.cos(ps) * u + math.sin(ps) * (math.cos(az) * t + math.sin(az) * w))
    basis = np.column_stack([moment_to_cartesian(e, cell) for e in np.eye(3)])
    return np.linalg.solve(basis, m)


def _psi(components, cell) -> float:
    m = moment_to_cartesian(np.asarray(components, float), cell)
    u = _axis_111(cell)
    return math.degrees(math.acos(min(1.0, abs(m @ u) / np.linalg.norm(m)
                                      / np.linalg.norm(u))))


def _pattern(instrument, seed) -> rx.PatternData:
    start = _child(60.0)
    truth = rx.Structure(phases=[_with_moment(start, _truth_components(start))])
    blank = rx.PatternData(two_theta=TT.tolist(), intensity=[1.0] * len(TT))
    table = ParameterTable(truth, instrument)
    y = np.asarray(compile_model(truth, instrument, blank, mode="rietveld").evaluate(
        table.decode(table.x0())))
    counts = np.random.default_rng(seed).poisson(y + 20.0).astype(float)
    return rx.PatternData(two_theta=TT.tolist(), intensity=counts.tolist())


@pytest.fixture(scope="module")
def data():
    return _pattern(rx.Instrument.constant_wavelength_neutron(LAM), seed=3)


def _plan(extra):
    """scale → moment → a third stage that adds ``extra``: the hold acts at
    the third stage's start, and the answer asks whether it still holds."""
    return rx.RefinementPlan(stages=[rx.Stage("scale", BASE), rx.Stage("moment", MOM),
                                     rx.Stage("third", MOM + extra)])


def _fit(data, alpha0, extra):
    ref = rx.Refinement(rx.Structure(phases=[_with_moment(_child(alpha0), (3.0, 0.2, 0.2))]),
                        rx.Instrument.constant_wavelength_neutron(LAM))
    return ref, ref.fit(data, plan=_plan(extra))


def _rows(result):
    return {p.path: p for p in result.parameters}


@pytest.mark.parametrize(("alpha0", "extra"), [
    (60.0, [ALPHA]),
    (60.0, [A, ALPHA]),       # α moves -1.5e-4°: released on main
    (60.002, [ALPHA]),        # α moves -2e-3°: released on main, esd 554 μB
    (60.002, [A, ALPHA]),     # released on main, esd 812 μB
])
def test_a_stage_that_frees_the_angle_keeps_the_hold(data, alpha0, extra):
    """The azimuth stays held at the answer, the modulus keeps a real esd, and
    the report says nothing about a flat direction or an unsupported moment."""
    ref, result = _fit(data, alpha0, extra)
    stage = result.stages[-1]
    assert stage.held == [f"{MOMENT}.dof2"], stage.held
    assert stage.released == []
    assert set(stage.moment_flat_axes) == {SITE}
    row = _rows(result)[f"{MOMENT}.dof0"]
    assert row.stderr is not None and row.stderr < 0.02, row.stderr
    assert row.value == pytest.approx(1.94, abs=3 * row.stderr)
    assert not {d.code for d in result.diagnostics} & set(CODES)
    fitted = ref.fitted_structure.phases[0]
    assert _psi(fitted.atoms[0].moment.values(), _cell6(fitted)) == pytest.approx(71.0, abs=1.0)


def test_the_modulus_is_the_moment_at_the_cell_the_stage_hands_on(data):
    """The answer's frame is built at the answer's cell, so the modulus DOF is
    |m| there: on main a 2e-3° move left them 3e-5 of |m| apart (8e-3° left
    4.8944 against 4.8937 μB)."""
    ref, result = _fit(data, 60.002, [A, ALPHA])
    fitted = ref.fitted_structure.phases[0]
    m = np.asarray(fitted.atoms[0].moment.values(), float)
    modulus = float(np.sqrt(m @ unit_metric(_cell6(fitted)) @ m))
    assert abs(_rows(result)[f"{MOMENT}.dof0"].value) == pytest.approx(modulus, rel=1e-7)


@pytest.mark.parametrize(("alpha0", "pinned"), [
    (60.0, (1.9433877229878018, 0.008239656384349398, 2.4627322813512844)),
    (60.002, (1.9416405818489266, 0.011265120451588747, 2.4915933240613497)),
])
def test_freeing_only_the_length_moves_no_number(data, alpha0, pinned, monkeypatch):
    """The positive arm: a length moves no angle and so no frame.  No answer is
    reframed, so no stage solves again, and the numbers are main's (3afd015d9,
    darwin/arm64, compiled tier on, declared here as tests/CLAUDE.md § Quoting
    numbers asks; the tolerance is for another platform's libm, far looser
    than bit-identity and far tighter than the hold's release moved them)."""
    refine = importlib.import_module("rietx.refine")  # the module; rx.refine is a verb
    monkeypatch.setattr(compiled, "_ENABLED", True)  # ``compiled.set_enabled(True)``, undone

    reframed: list[list[str]] = []
    real = refine._reframe_at_answer

    def spy(*args):
        reframed.append(real(*args))
        return reframed[-1]

    monkeypatch.setattr(refine, "_reframe_at_answer", spy)
    _ref, result = _fit(data, alpha0, [A])
    assert reframed and not any(reframed), reframed
    assert result.stages[-1].held == [f"{MOMENT}.dof2"]
    rows = _rows(result)
    got = (rows[f"{MOMENT}.dof0"].value, rows[f"{MOMENT}.dof0"].stderr,
           rows[f"{MOMENT}.dof1"].value)
    np.testing.assert_allclose(got, pinned, rtol=1e-6)


def test_the_probe_at_the_answer_agrees_with_a_fresh_compile():
    """The mechanism, without a fit: α moves 2e-3° after the compile.

    The stage's own model, with its frame from the compile-time cell, no
    longer finds the flat axis (the defect, and this test's positive arm); a
    fresh compile at the moved cell does; after ``_reframe_at_answer`` the
    stage's model gives the fresh compile's axis, and the pattern has not
    moved, since the components are what the reframe keeps.
    """
    start = _child(60.0)
    structure = rx.Structure(phases=[_with_moment(start, _truth_components(start))])
    instrument = rx.Instrument.constant_wavelength_neutron(LAM)
    grid = rx.PatternData(two_theta=TT.tolist(), intensity=[1.0] * len(TT))
    table = ParameterTable(structure, instrument)
    table.set_vary([f"{MOMENT}.dof*", ALPHA], True)
    model = compile_model(structure, instrument, grid, mode="rietveld")
    table.push_moment_frames(model)

    by_path = {e.path: e for e in table.entries}
    by_path[ALPHA].value = 60.002
    table.refresh_ties()
    values = table.decode(table.x0())
    assert values["phases.0.cell.alpha"] != pytest.approx(_cell6(start)[3], abs=1e-6)
    y_before = np.asarray(model.evaluate(values))
    assert _flat_rotation_axis(model, values, MOMENT) is None

    moved = structure.model_copy(deep=True)
    table.apply_to_models(moved, instrument.model_copy(deep=True))
    fresh_table = ParameterTable(moved, instrument)
    fresh = compile_model(moved, instrument, grid, mode="rietveld")
    fresh_table.push_moment_frames(fresh)
    fresh_axis = _flat_rotation_axis(fresh, fresh_table.decode(fresh_table.x0()), MOMENT)
    assert fresh_axis is not None

    assert _reframe_at_answer(model, table, [f"{MOMENT}.dof2"]) == [SITE]
    values = table.decode(table.x0())
    np.testing.assert_allclose(np.asarray(model.evaluate(values)), y_before,
                               rtol=1e-10, atol=1e-9 * float(np.max(y_before)))
    axis = _flat_rotation_axis(model, values, MOMENT)
    assert axis is not None
    assert abs(float(axis @ fresh_axis)) == pytest.approx(1.0, abs=1e-6)
    np.testing.assert_allclose(table.moment_frames()[SITE],
                               fresh_table.moment_frames()[SITE], atol=1e-12)


def test_the_joint_path_keeps_the_hold_too():
    """The joint runner asks the same question of the same frame: two neutron
    histograms, α seeded 2e-3° off and freed.  On main nothing was held at the
    answer and the modulus came back with no esd."""
    instruments = [rx.Instrument.constant_wavelength_neutron(LAM),
                   rx.Instrument.constant_wavelength_neutron(2.45)]
    patterns = [_pattern(ins, seed) for ins, seed in zip(instruments, (3, 4), strict=True)]
    joint = rx.MultiHistogramRefinement(
        rx.Structure(phases=[_with_moment(_child(60.002), (3.0, 0.2, 0.2))]), instruments)
    result = joint.fit(patterns, plan=_plan([ALPHA]))
    assert result.stages[-1].held == [f"{MOMENT}.dof2"], result.stages[-1].held
    row = _rows(result)[f"{MOMENT}.dof0"]
    assert row.stderr is not None and row.stderr < 0.02, row.stderr
    assert not {d.code for d in result.diagnostics} & set(CODES)
