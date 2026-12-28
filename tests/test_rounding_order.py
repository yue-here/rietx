"""What a record says does not turn on the last digit of its input (WP-2018).

A cubic cell gives (3 3 3) and (5 1 1) one d-spacing, and a coordination shell
gives several neighbours one distance.  Computed, each pair differs by an ulp or
not at all, as the cell's last digit falls.  Rows sorted by such a value came out
in one order or the other, so two fits of one pattern printed different bond
tables and named different reflections beside one residual peak.  Each test here
moves an input by about 1e-14 and asks for the same words.
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.symmetry import _order_with_ties
from rietx.model.forward import compile_model
from rietx.model.geometry import fit_geometry_table
from rietx.optimize.statistics import _effective_shells
from rietx.params.vector import ParameterTable
from rietx.refine import _tick_rows
from rietx.report.layer0 import _nearest, _nearest_reflection
from rietx.report.localisation import _position_groups
from rietx.report.texture import analyse_texture
from rietx.schemas.pattern import PatternData
from rietx.viz.snapshot import stage_ticks
from tests.test_schemas import make_lab6

A = 4.15689
CELLS = [A * (1.0 + k * 1e-14) for k in range(-12, 13)]


def _compiled(a: float, *, intensity=None):
    structure = make_lab6()
    cell = structure.phases[0].cell
    for p in (cell.a, cell.b, cell.c):
        p.value = a
    instrument = rx.Instrument.debye_scherrer(wavelength=0.7107)
    tt = np.arange(8.0, 80.0, 0.02)
    y = np.full_like(tt, 10.0) if intensity is None else intensity
    model = compile_model(structure, instrument, PatternData(
        two_theta=tt.tolist(), intensity=y.tolist()), mode="rietveld")
    table = ParameterTable(structure, instrument)
    return structure, model, table, table.decode(table.x0())


def test_a_bond_table_lists_its_rows_in_one_order():
    tables = set()
    for a in CELLS:
        structure, model, table, _values = _compiled(a)
        g = fit_geometry_table(model, table, table.x0(), structure)
        tables.add((tuple((r.atom_1, r.atom_2, r.symmetry_2) for r in g.distances),
                    tuple((r.symmetry_1, r.symmetry_3) for r in g.angles),
                    tuple((r.symmetry_1, r.symmetry_4) for r in g.torsions)))
    assert len(tables) == 1


def test_coincident_reflections_are_ticked_in_one_order():
    rows, live = set(), set()
    for a in CELLS:
        structure, model, _table, values = _compiled(a)
        _ticks, hkl, _support = _tick_rows(model, structure, values)
        rows.add(repr(hkl))
        live.add(repr([t["hkl"] for t in stage_ticks(model, values).values()]))
    assert len(rows) == len(live) == 1


def test_a_residual_peak_names_the_first_of_two_coincident_lines():
    """From either side of the pair, and whichever of the two is an ulp higher."""
    hkl = [[2, 1, 1], [5, 1, 1], [3, 3, 3], [4, 4, 0]]
    for lo, hi in ((30.0, 30.0), (30.0, np.nextafter(30.0, 31.0)),
                   (np.nextafter(30.0, 31.0), 30.0)):
        result = SimpleNamespace(ticks={"p": [20.0, lo, hi, 40.0]},
                                 tick_hkl={"p": hkl}, axis="two_theta")
        near = _nearest_reflection(np.array([29.0, 30.0, 31.0]), result, None,
                                   "reflection_two_theta")
        assert [row["hkl"] for row in near] == [[5, 1, 1]] * 3
        assert _position_groups(np.array([20.0, lo, hi, 40.0]), [0] * 4) == [[0], [1, 2], [3]]
    assert _nearest(np.array([5.0, 5.0, 9.0]), np.array([4.0, 5.1])).tolist() == [0, 0]


def test_a_shell_of_reflections_keeps_its_members():
    fraction = np.array([1.0, 1.0, 0.0, 1.0])
    counts = {tuple(s.n_effective_observations for s in _effective_shells(
        np.array([3.0, 2.0, d, 1.0]), fraction, n_shells=2))
        for d in (2.0, np.nextafter(2.0, 3.0), np.nextafter(2.0, 1.0))}
    assert counts == {(2.0, 1.0)}


def test_axes_that_explain_nothing_keep_the_order_they_were_tried_in():
    """No texture in the data: two axes gain a rounding of χ² and no more."""
    _s, model, _t, values = _compiled(A)
    calc = np.asarray(model.evaluate(values)) + 10.0
    y = np.random.default_rng(3).poisson(calc).astype(float)
    axes = set()
    for a in CELLS[::3]:
        _s, model, _t, values = _compiled(a, intensity=y)
        (found,) = analyse_texture(model, values)
        assert not found.detected
        axes.add(tuple(c.axis for c in found.candidates))
    assert len(axes) == 1


@pytest.mark.parametrize("tol, expected", [(None, [0, 1, 3, 2]), (0.5, [0, 1, 2, 3])])
def test_order_with_ties(tol, expected):
    x = np.array([1.0 + 2e-16, 1.0, 2.3, 2.0])
    assert _order_with_ties(x, tol).tolist() == expected
