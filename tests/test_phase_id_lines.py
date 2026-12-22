"""``calculated_lines``: a phase's line list under an instrument (issue #990, slice 1).

The rows are the forward model's own, so the oracle is
``Refinement.reflection_table(data)`` on a real grid: the same phase and
instrument must give the same reflections at the same positions and
intensities, whatever grid either side compiled on.  The merges are checked on
structures whose coincidences are known by hand (cubic 333/511 and 221/300),
and the strongest-first rule on rows built to separate it from a left-to-right
chain.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.io.exporters import ReflectionRow
from rietx.phase_id import CalculatedLines, calculated_lines
from rietx.phase_id.lines import _merge_within

DATA = Path(__file__).parent / "data"


def _halite() -> rx.Structure:
    return rx.Structure.from_cif(DATA / "cod_9003308.cif")


def _cu() -> rx.Instrument:
    return rx.Instrument.bragg_brentano(radiation="CuKa", goniometer_radius_mm=200.0)


def _key(r: ReflectionRow) -> tuple:
    return (r.line, r.h, r.k, r.l, r.satellite_order, r.component)


@pytest.mark.parametrize("cif", ["cod_9003308.cif", "cod_1000236.cif",
                                 "cod_2107337.cif"])
def test_members_are_the_reflection_table_rows_of_a_real_pattern(cif):
    """Every row Refinement.reflection_table(data) reports inside the limits is
    a member of exactly one line, at the same 2θ and intensity, and nothing
    else is."""
    structure = rx.Structure.from_cif(DATA / cif)
    ins = _cu()
    lo, hi = 10.0, 80.0
    tt = np.arange(lo, hi + 0.005, 0.01)
    data = rx.PatternData(two_theta=tt.tolist(), intensity=[1.0] * len(tt))
    oracle = {_key(r): r for r in rx.Refinement(structure, ins).reflection_table(data)
              if lo <= r.two_theta <= hi}
    lines = calculated_lines(structure, ins, (lo, hi))
    members = [m for ln in lines for m in ln.members]
    assert len(members) == len({_key(m) for m in members})
    assert {_key(m) for m in members} == set(oracle)
    for m in members:
        o = oracle[_key(m)]
        assert m.two_theta == o.two_theta
        assert m.intensity == pytest.approx(o.intensity, rel=1e-12)
    for ln in lines:
        assert ln.intensity == pytest.approx(sum(m.intensity for m in ln.members))


def test_a_phase_and_its_one_phase_structure_give_the_same_lines():
    structure = _halite()
    a = calculated_lines(structure, _cu(), (20.0, 100.0))
    b = calculated_lines(structure.phases[0], _cu(), (20.0, 100.0))
    assert a == b


def test_lines_are_ascending_and_scaled_to_the_strongest():
    lines = calculated_lines(_halite(), _cu(), (20.0, 100.0))
    assert isinstance(lines, CalculatedLines)
    assert np.all(np.diff(lines.two_theta) >= 0.0)
    assert lines.relative_intensity.max() == 100.0
    top = lines[int(np.argmax(lines.relative_intensity))]
    assert top.hkl == (2, 0, 0) and top.strongest.line == 0   # rock salt's 200 Kα1
    assert all(20.0 <= m.two_theta <= 100.0 for ln in lines for m in ln.members)


def test_every_emission_line_gets_its_own_lines():
    """A Kα2 peak is a line of the phase, never an unexplained one."""
    doublet = calculated_lines(_halite(), _cu(), (20.0, 80.0))
    single = calculated_lines(_halite(), rx.Instrument.debye_scherrer(1.5405929),
                              (20.0, 80.0))
    assert len(doublet.wavelengths) == 2 and len(single.wavelengths) == 1
    assert {ln.strongest.line for ln in doublet} == {0, 1}
    assert len(doublet) == 2 * len(single)


def test_exact_coincidences_are_one_line_without_a_merge_width():
    """Cubic 511 and 333 have the same d in every cubic cell: one line."""
    lines = calculated_lines(_halite(), rx.Instrument.debye_scherrer(1.5405929),
                             (85.0, 95.0))
    assert len(lines) == 1
    assert sorted((m.h, m.k, m.l) for m in lines[0].members) == [(3, 3, 3), (5, 1, 1)]
    assert lines.merge_width is None


def test_a_shift_equation_that_reads_hkl_keeps_coincident_reflections_apart():
    """A cubic-invariant shift draws 333 and 511 apart, so they are two lines,
    each at its own drawn 2θ; merge_width still joins them."""
    from rietx.schemas.peak_equation import PeakEquation

    eq = PeakEquation(
        target="shift",
        expression="c*(h*h*h*h+k*k*k*k+l*l*l*l)/((h*h+k*k+l*l)*(h*h+k*k+l*l))",
        coefficients={"c": rx.Parameter(value=0.2)})
    phase = _halite().phases[0].model_copy(update={"peak_equations": [eq]})
    ins = rx.Instrument.debye_scherrer(1.5405929)
    lines = calculated_lines(phase, ins, (85.0, 95.0))
    assert len(lines) == 2
    assert [(ln.hkl, len(ln.members)) for ln in lines] == [((3, 3, 3), 1),
                                                          ((5, 1, 1), 1)]
    assert lines[1].two_theta - lines[0].two_theta > 0.1
    assert all(ln.two_theta == pytest.approx(ln.members[0].two_theta, abs=1e-12)
               for ln in lines)
    joined = calculated_lines(phase, ins, (85.0, 95.0), merge_width=0.2)
    assert len(joined) == 1 and len(joined[0].members) == 2


def test_lab6_221_and_300_coincide_and_nothing_else_does():
    structure = rx.Structure.from_cif(DATA / "cod_1000055.cif")
    lines = calculated_lines(structure, rx.Instrument.debye_scherrer(1.5405929),
                             (10.0, 70.0))
    multi = [sorted((m.h, m.k, m.l) for m in ln.members) for ln in lines
             if len(ln.members) > 1]
    assert multi == [[(2, 2, 1), (3, 0, 0)]]


def test_a_neutron_instrument_gives_its_own_intensities():
    structure = _halite()
    xray = calculated_lines(structure, rx.Instrument.debye_scherrer(2.0780),
                            (20.0, 120.0))
    neut = calculated_lines(structure,
                            rx.Instrument.constant_wavelength_neutron(2.0780),
                            (20.0, 120.0))
    assert neut.wavelengths == (2.0780,)
    assert np.allclose(xray.two_theta, neut.two_theta)
    # Na and Cl scatter neutrons comparably (b 3.63, 9.58 fm), so the
    # odd-index lines (b_Na − b_Cl) stay weak but not X-ray weak
    assert not np.allclose(xray.relative_intensity, neut.relative_intensity)


def test_limits_with_no_line_give_an_empty_list():
    lines = calculated_lines(_halite(), _cu(), (5.0, 20.0))
    assert len(lines) == 0 and lines.two_theta.shape == (0,)


# ---------------------------------------------------------------- merging


def test_a_huge_merge_width_joins_everything_and_a_tiny_one_nothing():
    base = calculated_lines(_halite(), _cu(), (20.0, 100.0))
    tiny = calculated_lines(_halite(), _cu(), (20.0, 100.0), merge_width=1e-9)
    huge = calculated_lines(_halite(), _cu(), (20.0, 100.0), merge_width=179.0)
    assert [ln.members for ln in tiny] == [ln.members for ln in base]
    assert len(huge) == 1 and huge[0].relative_intensity == 100.0
    assert len(huge[0].members) == sum(len(ln.members) for ln in base)


def test_the_strongest_line_is_exactly_100_whatever_its_intensity():
    """``100 * x / x`` is not 100.0 for every x in floating point (it is
    100.00000000000001 for the x below), so the scaling divides first."""
    from types import SimpleNamespace

    from rietx.phase_id.lines import _lines

    x = 847433.8895034958
    assert 100.0 * x / x != 100.0   # the trap: the old order of operations
    row = SimpleNamespace(intensity=x, two_theta=30.0)
    (line,) = _lines([row], [[0]], "synthetic")
    assert line.relative_intensity == 100.0


def test_merging_the_doublet_keeps_each_reflection_in_one_line():
    merged = calculated_lines(_halite(), _cu(), (20.0, 80.0), merge_width=0.3)
    assert all({m.line for m in ln.members} == {0, 1} for ln in merged)
    for ln in merged:
        kα1 = [m for m in ln.members if m.line == 0][0]
        kα2 = [m for m in ln.members if m.line == 1][0]
        assert kα1.two_theta < ln.two_theta < kα2.two_theta   # weighted mean


def _row(tt: float, inten: float) -> ReflectionRow:
    return ReflectionRow(phase="p", line=0, wavelength=1.0, h=1, k=0, l=0, d=1.0,
                         two_theta=tt, multiplicity=1, f_squared=1.0,
                         intensity=inten)


def test_strongest_compares_reflections_not_rows():
    """A magnetic phase draws one reflection as a nuclear and a magnetic row:
    111 at 30 + 30 is stronger than 200 at 40, though 200's row is larger."""
    from dataclasses import replace

    from rietx.phase_id.lines import CalculatedLine

    nuc = replace(_row(20.0, 30.0), h=1, k=1, l=1, component="nuclear")
    mag = replace(nuc, component="magnetic")
    other = replace(_row(20.0, 40.0), h=2, k=0, l=0)
    line = CalculatedLine(two_theta=20.0, intensity=100.0, relative_intensity=100.0,
                          members=(nuc, mag, other))
    assert line.hkl == (1, 1, 1)


def test_the_strongest_line_seeds_its_group():
    """Lines at 10.0 (weak), 10.8 (strong), 11.6 (weak) under width 1.0: the
    strong line takes both neighbours.  Left to right from the weak first line
    would take only 10.8 and leave 11.6 alone."""
    rows = [_row(10.0, 1.0), _row(10.8, 50.0), _row(11.6, 1.0)]
    assert _merge_within(rows, [[0], [1], [2]], 1.0) == [[0, 1, 2]]
    # and a line beyond the width of the seed stays out, even when it is
    # within the width of a member
    rows = [_row(10.0, 50.0), _row(10.9, 1.0), _row(11.5, 1.0)]
    assert sorted(_merge_within(rows, [[0], [1], [2]], 1.0)) == [[0, 1], [2]]


# ---------------------------------------------------------------- refusals


@pytest.mark.parametrize("limits", [(80.0, 20.0), (0.0, 50.0), (20.0, 180.0),
                                    (30.0, 30.0)])
def test_limits_outside_the_open_interval_or_not_increasing_are_refused(limits):
    with pytest.raises(ValueError, match="0 < low < high < 180"):
        calculated_lines(_halite(), _cu(), limits)


@pytest.mark.parametrize("width", [0.0, -0.1, float("nan"), float("inf"), True,
                                   "abc", [0.1]])
def test_a_merge_width_that_is_not_positive_is_refused(width):
    with pytest.raises(ValueError, match="merge_width"):
        calculated_lines(_halite(), _cu(), (20.0, 80.0), merge_width=width)


def test_a_structure_of_two_phases_is_refused_by_count():
    halite = _halite()
    two = rx.Structure(phases=[halite.phases[0], halite.phases[0]])
    with pytest.raises(ValueError, match="holds 2"):
        calculated_lines(two, _cu(), (20.0, 80.0))


def test_a_time_of_flight_bank_is_refused_by_name():
    bank = rx.Instrument.tof_neutron_bank(5000.0, two_theta_bank_deg=90.0)
    with pytest.raises(ValueError, match="time-of-flight"):
        calculated_lines(_halite(), bank, (20.0, 80.0))


def test_a_pawley_phase_is_refused_since_it_calculates_no_intensity():
    """``intensities="pawley"`` refines one intensity per reflection, so with no
    fit the rows hold the start value, the same for every reflection, and the
    list read as measured strengths.  Its atoms do give a list, when asked."""
    phase = _halite().phases[0]
    marked = phase.model_copy(update={"intensities": "pawley"})
    with pytest.raises(ValueError, match="intensities='pawley'"):
        calculated_lines(marked, _cu(), (20.0, 80.0))
    asked = marked.model_copy(update={"intensities": "structure"})
    assert (calculated_lines(asked, _cu(), (20.0, 80.0)).lines
            == calculated_lines(phase, _cu(), (20.0, 80.0)).lines)


@pytest.mark.parametrize("mark", ["structure", "pawley"])
def test_a_cell_only_phase_is_refused_since_its_atom_is_a_placeholder(mark):
    """``lebail_scaffold`` puts one carbon at the origin so that a phase can hold
    a cell alone, and halite's cell listed that carbon's 111/200/220 as
    100/45/23, where the salt gives 9/100/64.  A real one-atom phase is listed."""
    from rietx.schemas.structure import lebail_scaffold
    cell = _halite().phases[0].cell.lengths_angles()
    phase = lebail_scaffold("F m -3 m", cell).phases[0]
    phase.intensities = mark
    with pytest.raises(ValueError, match="placeholder atom"):
        calculated_lines(phase, _cu(), (20.0, 80.0))
    phase.intensities = "structure"
    phase.atoms[0].label = "C1"
    assert len(calculated_lines(phase, _cu(), (20.0, 80.0))) > 0


def test_a_phase_of_no_intensity_is_refused_after_the_compile():
    phase = _halite().phases[0]
    empty = phase.model_copy(update={"atoms": [
        a.model_copy(update={"occ": a.occ.model_copy(update={"value": 0.0})})
        for a in phase.atoms]})
    with pytest.raises(ValueError, match="zero intensity"):
        calculated_lines(empty, _cu(), (20.0, 80.0))
