"""The FitReport's texture arm on March textures planted in measured patterns (WP-2004).

A texture of known axis and r multiplies one phase's drawn peaks in a measured
standard, whose own noise and misfit stay.  Its scale, background and
displacements are then refitted with no texture in the model, and the arm reads
that fit through ``build_report``.  What was planted is the reference value, so these rows
verify; the standards are development data.

The faults, on 75 planted fits over five standards: the old arm said texture on
51 and gave the wrong axis on 10 of them, zincite and corundum above all.  Platy
along one axis looks like needles along another, and the arm read
one leader off a grid of corrected intensities.  It now ranks the axes by the
pattern's own χ² and names one only where the next trails by
``TEXTURE_DELTA_BIC``.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.lattice import reciprocal_metric_tensor
from rietx.crystallography.symmetry import reflection_orbits, resolve_group
from rietx.model.forward import compile_model
from rietx.model.preferred_orientation import orbit_layout
from rietx.params.vector import ParameterTable
from rietx.report import texture as texture_mod
from rietx.report.schemas import TEXTURE_DELTA_BIC, TEXTURE_MIN_REFLECTIONS
from rietx.viz.plots import plot_result
from tests.test_strain_arm_planted import _standard

OUT = Path(__file__).parent / "output"


class _Planted:
    """One standard, its texture planted, refitted without one."""

    def __init__(self, key: str, axis, r: float, *, clean: bool = False,
                 limits: tuple[float, float] | None = None):
        structure, instrument, data = _standard(key)
        table = ParameterTable(structure, instrument)
        values = table.decode(table.x0())
        model = compile_model(structure, instrument, data, mode="rietveld")
        refl = model.phases[0].reflections
        self.layout = orbit_layout(reflection_orbits(
            resolve_group(refl.spacegroup, refl.operations), refl.hkl))
        self.gstar = reciprocal_metric_tensor(*(
            values[f"phases.0.cell.{k}"]
            for k in ("a", "b", "c", "alpha", "beta", "gamma")))
        drawn = model.phase_component(0, values)
        factor = texture_mod._p_pattern(axis, self.gstar, *self.layout, r)
        arm = texture_mod._Drawn(model, values, 0)
        omega, _ = arm.planes(arm.current)
        one = np.ones(arm.n_group)
        arm.intensity = arm.intensity * factor[arm.lay.k]
        textured = (arm.target - arm.residual(omega, one)) / arm.sw
        # the standard's own misfit, or none but its counting noise
        rest = (model.evaluate(values) + model.sigma
                * np.random.default_rng(1).standard_normal(len(drawn))
                if clean else model.y_obs)
        y = np.maximum(rest - drawn + textured, 0.0)
        keep = np.ones(len(y), dtype=bool)
        if limits is not None:
            keep = (model.tt >= limits[0]) & (model.tt <= limits[1])
        self.data = rx.PatternData(two_theta=model.tt[keep].tolist(),
                                   intensity=y[keep].tolist(),
                                   sigma=model.sigma[keep].tolist())
        ref = rx.Refinement(structure, instrument, history=False)
        result = ref.fit(self.data, plan=rx.RefinementPlan(stages=[rx.Stage(
            name="heights", turn_on=["phases.*.scale", "instrument.background.*",
                                     "phases.*.atoms.*.biso"])]))
        OUT.mkdir(exist_ok=True)
        tag = f"texture_arm_{key}_{''.join(map(str, axis))}_{r:g}"
        plot_result(result, path=str(
            OUT / f"{tag}{'_clean' if clean else ''}{'_cut' if limits else ''}.png"))
        self.axis = axis
        self.report = ref.report()
        self.row = self.report.texture[0]

    def is_planted(self, axis) -> bool:
        return texture_mod._equivalent(tuple(axis), self.axis, self.gstar, *self.layout)

    @property
    def alike(self):
        return [c for c in self.row.candidates if c.delta_bic < TEXTURE_DELTA_BIC]


#: four standards, two axes each: (standard, axis, r, named).  ``named`` says
#: whether the pattern singles the axis out.
CASES = [
    ("corundum", (0, 0, 1), 0.7, True),
    ("corundum", (1, 0, 0), 0.5, True),
    ("srm660c", (1, 0, 0), 0.5, True),
    ("srm660c", (1, 1, 1), 0.5, True),
    ("fluorite", (1, 0, 0), 0.7, True),
    ("fluorite", (1, 1, 1), 1.6, False),
    ("zincite", (1, 0, 0), 0.7, True),
    ("zincite", (1, 0, 1), 0.7, False),       # the old arm named (1 0 2)
    ("zincite", (0, 0, 1), 0.85, False),      # the old arm named (1 2 0)
]


@pytest.mark.xdist_group("texture_arm")
@pytest.mark.parametrize(("key", "axis", "r", "named"), CASES)
def test_the_planted_axis_is_named_or_listed(key, axis, r, named):
    p = _Planted(key, axis, r)
    assert p.row.detected, p.row
    assert (p.row.best_axis is not None) is named, p.row
    if named:
        assert p.is_planted(p.row.best_axis), p.row
        # the standard's own misfit moves it: 0.01 to 0.03 on these rows
        assert p.row.march_coefficient == pytest.approx(r, abs=0.05), p.row
    else:
        assert p.row.march_coefficient is None
    assert any(p.is_planted(c.axis) for c in p.alike), p.row


@pytest.mark.xdist_group("texture_arm")
def test_a_texture_is_read_where_layer_1_abstains():
    """An uncorrected texture is a common cause of a poor fit, so the arm still
    answers there.  The report suggests no correction for it (WP-2004)."""
    p = _Planted("corundum", (1, 0, 0), 0.5)
    assert p.report.abstained_kind == "immature"
    assert p.row.detected and p.is_planted(p.row.best_axis), p.row
    assert p.report.suggested_actions == []


@pytest.mark.xdist_group("texture_arm")
@pytest.mark.parametrize(("key", "axis", "r"), [
    ("corundum", (0, 0, 1), 0.7), ("fluorite", (1, 1, 1), 1.6),
    ("zincite", (1, 0, 1), 0.7), ("zincite", (0, 0, 1), 0.85)])
def test_the_r_grid_only_brackets_the_minimum(key, axis, r, monkeypatch):
    """``_R_GRID_N``: r is solved inside the bracket, so a quarter of the points
    and four times as many list the same axes with the same r."""
    seen = []
    keep = texture_mod.analyse_texture

    def spy(model, values, **kw):
        seen.append((model, values))
        return keep(model, values, **kw)

    monkeypatch.setattr("rietx.report.analyse_texture", spy)
    p = _Planted(key, axis, r)
    base = {tuple(c.axis): c for c in p.row.candidates}
    limit, n = texture_mod._R_GRID_LIMIT, texture_mod._R_GRID_N
    for points in ((n - 1) // 4 + 1, 4 * (n - 1) + 1):
        monkeypatch.setattr(texture_mod, "_R_GRID",
                            np.geomspace(1.0 / limit, limit, points))
        row = keep(*seen[-1])[0]
        assert row.best_axis == p.row.best_axis, points
        assert {tuple(c.axis) for c in row.candidates} == set(base), points
        for c in row.candidates:
            was = base[tuple(c.axis)]
            assert c.march_coefficient == pytest.approx(was.march_coefficient, rel=1e-5)
            assert c.delta_bic == pytest.approx(was.delta_bic, abs=1e-3)


@pytest.mark.xdist_group("texture_arm")
def test_a_texture_past_the_r_range_is_seen_and_given_no_number():
    """``_R_GRID_LIMIT``: corundum platy at r = 0.2, past the range's 0.25, is
    called textured with no axis and no r."""
    p = _Planted("corundum", (0, 0, 1), 0.2)
    assert p.row.detected and p.row.best_axis is None, p.row
    assert p.row.march_coefficient is None


@pytest.mark.xdist_group("texture_arm")
@pytest.mark.parametrize("key", ["corundum", "srm660c", "fluorite"])
def test_a_standard_with_no_planted_texture_is_silent(key):
    """r = 1 plants nothing: the standard as it was measured."""
    p = _Planted(key, (0, 0, 1), 1.0)
    assert not p.row.detected and p.row.best_axis is None, p.row


@pytest.mark.xdist_group("texture_arm")
def test_a_texture_too_weak_to_move_a_result_is_not_called(monkeypatch):
    """``TEXTURE_MIN_STRENGTH``.  On zincite with its counting noise alone, a
    planted r of 0.99 explains nine tenths of what the heights get wrong, and
    the evidence over no texture alone would call it.  Left out of the model it moves the phase
    scale by 0.2 %, far inside what a phase fraction is known to."""
    weak = _Planted("zincite", (0, 0, 1), 0.99, clean=True)
    assert weak.row.r2 > 0.8 and not weak.row.detected, weak.row
    strong = _Planted("zincite", (0, 0, 1), 0.95, clean=True)
    assert strong.row.detected, strong.row
    monkeypatch.setattr(texture_mod, "TEXTURE_MIN_STRENGTH", 0.0)
    assert _Planted("zincite", (0, 0, 1), 0.99, clean=True).row.detected


@pytest.mark.xdist_group("texture_arm")
def test_three_heights_cannot_test_a_texture_so_four_are_asked_for():
    """``TEXTURE_MIN_REFLECTIONS``.  A trial fits a scale, a temperature factor
    and r, so three heights leave no degree of freedom to test a texture.
    On corundum cut to its first three lines the arm says nothing."""
    three = _Planted("corundum", (0, 0, 1), 0.5, limits=(24.0, 39.5))
    assert three.row.n_reflections_used == TEXTURE_MIN_REFLECTIONS - 1, three.row
    assert not three.row.detected and not three.row.candidates


@pytest.mark.xdist_group("texture_arm")
def test_real_brucite_lists_its_plate_normal():
    """The CPD brucite is platy along (001) (Hill & Madsen's round robin; its
    March r refines to 0.66 there and χ² falls by a factor of 6.6).  Its fit
    without texture is carried by about two strong lines, too few to say, so
    the arm calls no texture and keeps its ranking.  The old arm called it and
    named (2 0 -1); (2 0 1) lowers χ² by 2.4."""
    p = _Planted("brucite", (0, 0, 1), 1.0)
    assert not p.row.detected and p.row.best_axis is None, p.row
    assert any(p.is_planted(c.axis) for c in p.alike), p.row
