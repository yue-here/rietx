"""WP-2073: a mixture's preset gives each phase a peak width of its own.

Planted patterns only: corundum, zincite and fluorite on one laboratory
instrument, with each phase's crystallite size chosen and Poisson counts
drawn.  The weight fractions put in are the reference values, so these
verify the arithmetic; the weighed mixtures the choice was measured on are
in the WP.
"""

from __future__ import annotations

import numpy as np

import rietx as rx
from rietx.model.forward import compile_model
from rietx.params.vector import ParameterTable
from rietx.strategy.staged import resolve_plan
from tests.test_acceptance_qpa_roundrobin import (
    corundum_phase,
    fluorite_phase,
    seed_scales,
    zincite_phase,
)

#: phase -> weight per cell, Z times the formula mass (u)
_MASS = {"corundum": 6 * 101.961, "zincite": 2 * 81.38, "fluorite": 4 * 78.075}
_WT = {"corundum": 52.25, "zincite": 5.0, "fluorite": 42.75}


def _phases() -> list[rx.Phase]:
    phases = [corundum_phase(), zincite_phase(), fluorite_phase()]
    for ph in phases:
        ph.lor_size.value = 0.0
    return phases


def _volume(ph: rx.Phase) -> float:
    a, c = ph.cell.a.value, ph.cell.c.value
    return a * a * c * (3 ** 0.5 / 2 if ph.cell.gamma.value == 120.0 else 1.0)


def _instrument() -> rx.Instrument:
    return rx.Instrument.bragg_brentano(radiation="CuKa")


def _pattern(size: dict[str, float], counts: float = 10_000.0, seed: int = 0
             ) -> rx.PatternData:
    """A planted mixture at :data:`_WT`, each phase's ``lor_size`` as given."""
    ins = _instrument()
    p = ins.profile
    p.u.value, p.v.value, p.w.value, p.x.value, p.y.value = .004, -.002, .004, .03, .03
    phases = _phases()
    for ph in phases:
        ph.lor_size.value = size[ph.name]
        ph.scale.value = 1e3 * _WT[ph.name] / (_MASS[ph.name] * _volume(ph))
    tt = np.arange(15.0, 110.0, 0.02)
    grid = rx.PatternData(two_theta=tt.tolist(), intensity=np.ones(tt.size).tolist())
    structure = rx.Structure(phases=phases)
    model = compile_model(structure, ins, grid, mode="rietveld")
    table = ParameterTable(structure, ins)
    values = table.decode(table.x0())
    bragg = sum(np.asarray(model.phase_component(i, values)) for i in range(len(phases)))
    y = counts * bragg / bragg.max() + 0.03 * counts
    y = np.random.default_rng(seed).poisson(y).astype(float)
    return rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist())


def _start(data: rx.PatternData) -> tuple[rx.Structure, rx.Instrument]:
    ins = _instrument()
    ins.profile.w.value, ins.profile.x.value = 0.004, 0.06
    structure = rx.Structure(phases=_phases())
    seed_scales(structure, ins, data)
    return structure, ins


def _zincite(result) -> tuple[float, float]:
    row = next(p for p in result.qpa.phases if p.name == "zincite")
    return 100 * row.weight_fraction, 100 * row.weight_fraction_stderr


def test_a_minor_phase_with_small_crystallites_reads_what_was_put_in():
    # 0.25° of size broadening: 32 nm at K = 0.9, among sharp phases
    data = _pattern({"corundum": 0.0, "zincite": 0.25, "fluorite": 0.0})
    shared = rx.refine(data, *_start(data), plan=resolve_plan("mccusker_default", "rietveld",
                                                          "bragg_brentano"))
    own = rx.refine(data, *_start(data), plan="mccusker_default")
    w_shared, _ = _zincite(shared)
    w_own, esd = _zincite(own)
    # one width for all: the broad peaks' area goes into the background
    assert w_shared < 3.5
    assert abs(w_own - 5.0) < 0.4
    assert esd < 0.2
    assert "phase_widths" in [s.name for s in own.stages]


def test_a_minor_phase_sharper_than_the_rest_is_reached_too():
    """The shared width an earlier stage refined is an average, and a phase's
    own size stops at 0, so without the hand-over the sharp phase read 5.5."""
    data = _pattern({"corundum": 0.08, "zincite": 0.0, "fluorite": 0.08})
    result = rx.refine(data, *_start(data), plan="mccusker_default")
    w, _ = _zincite(result)
    assert abs(w - 5.0) < 0.2
    stage = next(s for s in result.stages if s.name == "phase_widths")
    # the pattern is unchanged by the move, so each phase gets the same width
    assert stage.seeded["instrument.profile.x"] == 0.0
    sizes = {stage.seeded[f"phases.{ip}.lor_size"] for ip in range(3)}
    assert len(sizes) == 1 and sizes.pop() > 0.0


def test_a_calibrated_width_is_not_handed_to_the_phases():
    """X fixed by the caller is the instrument's own, so it stays with it."""
    data = _pattern({"corundum": 0.08, "zincite": 0.0, "fluorite": 0.08})
    ref = rx.Refinement(*_start(data))
    ref.hold("instrument.profile.x")
    result = ref.fit(data, plan="mccusker_default")
    stage = next(s for s in result.stages if s.name == "phase_widths")
    assert "instrument.profile.x" not in stage.seeded
    assert ref.instrument.profile.x.value == 0.06


def test_a_mixture_that_shares_one_width_is_not_hurt():
    data = _pattern(dict.fromkeys(_WT, 0.0))
    w, esd = _zincite(rx.refine(data, *_start(data), plan="mccusker_default"))
    assert abs(w - 5.0) < 0.2
    assert esd < 0.1


def test_a_pure_phase_runs_the_plan_it_always_did():
    """One phase's size and the instrument's X are one column, so freeing both
    says nothing: the stage is a mixture's alone."""
    data = _pattern(dict.fromkeys(_WT, 0.0))
    structure, ins = _start(data)
    ref = rx.Refinement(rx.Structure(phases=structure.phases[:1]), ins)
    ref.fit(data, plan="mccusker_default", two_theta_limits=(20.0, 60.0))
    assert "phase_widths" not in [s.name for s in ref.result_.stages]


def test_a_stored_plan_wears_its_name_only_for_its_phase_count():
    """A project stores the expanded plan, and the name is read back from it."""
    two = rx.PlanSpec.from_plan(resolve_plan("mccusker_default", "rietveld", None, 2))
    one = rx.PlanSpec.from_plan(resolve_plan("mccusker_default", "rietveld", None, 1))
    assert two.preset_name("rietveld", None, 2) == "mccusker_default"
    assert one.preset_name("rietveld", None, 1) == "mccusker_default"
    assert one.preset_name("rietveld", None, 2) is None
    assert two.preset_name("rietveld", None, 1) is None
