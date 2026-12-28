"""``reflection_table`` over a 2θ range, and ``relative_intensity`` (issue #990).

Two oracles.  The pattern form, ``reflection_table(data)``: a range must give
its rows.  And a direct sum over every hkl and every atom image, which takes
only the parsed structure from rietx, with form factors, dispersion and neutron
scattering lengths from gemmi's tables.
"""

from __future__ import annotations

import warnings
from pathlib import Path

import gemmi
import numpy as np
import pytest

import rietx as rx
from rietx.schemas.instrument import Dispersion
from rietx.schemas.peak_equation import PeakEquation
from rietx.schemas.structure import lebail_scaffold

DATA = Path(__file__).parent / "data"
CU = 1.5405929


def _structure(cif: str = "cod_9003308.cif") -> rx.Structure:
    return rx.Structure.from_cif(DATA / cif)


def _cu() -> rx.Instrument:
    return rx.Instrument.bragg_brentano(radiation="CuKa", goniometer_radius_mm=200.0)


def _ref(structure=None, instrument=None) -> rx.Refinement:
    return rx.Refinement(structure or _structure(), instrument or _cu())


def _pattern(lo: float, hi: float, y=None) -> rx.PatternData:
    tt = np.arange(lo, hi + 0.005, 0.02)
    y = np.ones_like(tt) if y is None else y
    return rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist())


def _key(r):
    return (r.phase_index, r.line, r.h, r.k, r.l, r.satellite_order, r.component)


def _inside(rows, lo, hi):
    return [r for r in rows if lo <= r.two_theta <= hi]


@pytest.mark.parametrize("cif", ["cod_9003308.cif", "cod_1000236.cif",
                                 "cod_2107337.cif"])
def test_a_range_lists_the_rows_of_a_pattern_over_it(cif):
    lo, hi = 29.0, 60.0
    ref = _ref(_structure(cif))
    rows = ref.reflection_table(two_theta_limits=(lo, hi))
    oracle = {_key(r): r for r in _inside(ref.reflection_table(_pattern(lo, hi)),
                                          lo, hi)}
    assert rows and {_key(r) for r in rows} == set(oracle)
    assert len(rows) == len(oracle)
    for r in rows:
        o = oracle[_key(r)]
        assert r.two_theta == o.two_theta
        assert r.intensity == pytest.approx(o.intensity, rel=1e-12)
        assert r.f_squared == pytest.approx(o.f_squared, rel=1e-12)


def test_after_a_fit_a_range_lists_the_fits_rows_and_writes_nothing():
    structure = _structure()
    start = _ref(structure)
    data = _pattern(20.0, 80.0, start.predict(_pattern(20.0, 80.0)) + 10.0)
    ref = _ref(structure)
    ref.fit(data, plan="mccusker_default")
    before = (ref.structure.model_dump(), ref.result_, len(ref.history))
    rows = ref.reflection_table(two_theta_limits=(20.0, 80.0))
    fitted = _inside(ref.reflection_table(), 20.0, 80.0)
    assert [_key(r) for r in rows] == [_key(r) for r in fitted]
    np.testing.assert_allclose([r.intensity for r in rows],
                               [r.intensity for r in fitted], rtol=1e-12)
    assert (ref.structure.model_dump(), len(ref.history)) == (before[0], before[2])
    assert ref.result_ is before[1]


def test_a_range_reads_the_current_values_and_the_declared_ties():
    structure = _structure("cod_1000236.cif")
    ref = _ref(structure)
    ref.tie("phases.0.atoms.Al1.biso", "phases.0.atoms.Ca1.biso", scale=3.0)
    ref.set_values({"phases.0.atoms.Ca1.biso": 1.5})
    lo, hi = 20.0, 60.0
    rows = ref.reflection_table(two_theta_limits=(lo, hi))
    data = _inside(ref.reflection_table(_pattern(lo, hi)), lo, hi)
    np.testing.assert_allclose([r.intensity for r in rows],
                               [r.intensity for r in data], rtol=1e-12)


def test_a_free_magnetic_width_does_not_split_a_ranges_rows():
    """A width the next fit may refine splits a compiled model's rows into
    nuclear and magnetic; the pattern form frees nothing, and nor does a range."""
    from tests.test_magnetic_width import _mnf2

    ref = _ref(rx.Structure(phases=[_mnf2()]),
               rx.Instrument.constant_wavelength_neutron(2.4))
    ref.set_vary("phases.0.magnetic_lor_size", True)
    lo, hi = 15.0, 90.0
    rows = ref.reflection_table(two_theta_limits=(lo, hi))
    data = _inside(ref.reflection_table(_pattern(lo, hi)), lo, hi)
    assert {r.component for r in rows} == {"total"}
    assert [_key(r) for r in rows] == [_key(r) for r in data]
    np.testing.assert_allclose([r.intensity for r in rows],
                               [r.intensity for r in data], rtol=1e-12)


def test_each_phases_strongest_row_is_100():
    a, b = _structure(), _structure("cod_1000055.cif")
    ref = _ref(rx.Structure(phases=[a.phases[0], b.phases[0]]))
    rows = ref.reflection_table(two_theta_limits=(20.0, 80.0))
    for ip in (0, 1):
        own = [r for r in rows if r.phase_index == ip]
        top = max(r.intensity for r in own)
        assert max(r.relative_intensity for r in own) == 100.0
        for r in own:
            assert r.relative_intensity == 100.0 * (r.intensity / top)
    # both emission lines are rows
    assert {r.line for r in rows} == {0, 1}


def test_the_fits_rows_are_scaled_over_the_whole_table():
    """A pattern's table holds reflections just outside it, and every row stays
    at or below 100, so the row at 100 may be one of those."""
    rows = _ref().reflection_table(_pattern(32.0, 60.0))
    assert any(r.two_theta < 32.0 for r in rows)
    assert max(r.relative_intensity for r in rows) == 100.0


def test_coincident_reflections_stay_separate_rows():
    ref = _ref(_structure("cod_1000055.cif"), rx.Instrument.debye_scherrer(CU))
    rows = ref.reflection_table(two_theta_limits=(10.0, 70.0))
    at = [r for r in rows if (r.h, r.k, r.l) in ((2, 2, 1), (3, 0, 0))]
    assert len(at) == 2 and at[0].two_theta == pytest.approx(at[1].two_theta, abs=1e-9)


def test_a_shift_equation_draws_each_row_at_its_own_position():
    eq = PeakEquation(
        target="shift",
        expression="c*(h*h*h*h+k*k*k*k+l*l*l*l)/((h*h+k*k+l*l)*(h*h+k*k+l*l))",
        coefficients={"c": rx.Parameter(value=0.2)})
    phase = _structure().phases[0].model_copy(update={"peak_equations": [eq]})
    ref = _ref(rx.Structure(phases=[phase]), rx.Instrument.debye_scherrer(CU))
    rows = sorted(ref.reflection_table(two_theta_limits=(85.0, 95.0)),
                  key=lambda r: r.two_theta)
    assert [(r.h, r.k, r.l) for r in rows] == [(3, 3, 3), (5, 1, 1)]
    assert rows[1].two_theta - rows[0].two_theta > 0.1


def test_a_range_with_no_reflection_is_empty():
    with pytest.warns(UserWarning, match=r"\(5, 20\).*degrees 2θ.*4\.4\d* to 17\.6\d* Å"):
        assert _ref().reflection_table(two_theta_limits=(5.0, 20.0)) == []


def test_d_spacings_passed_as_limits_are_warned_about():
    with pytest.warns(UserWarning, match="degrees 2θ") as caught:
        assert _ref().reflection_table(two_theta_limits=(0.8, 5.0)) == []
    (mine,) = [w for w in caught if w.category is UserWarning]
    assert mine.filename == __file__


def test_a_phase_of_zero_intensity_has_no_relative_intensity():
    phase = _structure().phases[0]
    empty = phase.model_copy(update={"atoms": [
        a.model_copy(update={"occ": a.occ.model_copy(update={"value": 0.0})})
        for a in phase.atoms]})
    rows = _ref(rx.Structure(phases=[empty])).reflection_table(
        two_theta_limits=(20.0, 80.0))
    assert rows and all(r.relative_intensity is None for r in rows)


def test_the_written_table_carries_the_column(tmp_path):
    rows = _ref().reflection_table(two_theta_limits=(20.0, 80.0))
    path = tmp_path / "rows.csv"
    rx.write_reflection_table(rows, path)
    header, *body = path.read_text(encoding="utf-8").splitlines()
    assert header.split(",")[-1] == "relative_intensity"
    assert max(float(line.split(",")[-1]) for line in body) == 100.0


# ---------------------------------------------------------------- refusals


def test_a_range_passed_positionally_is_refused_by_name():
    with pytest.raises(TypeError, match="two_theta_limits"):
        _ref().reflection_table((20.0, 80.0))


@pytest.mark.parametrize("limits", [(80.0, 20.0), (0.0, 50.0), (20.0, 180.0),
                                    (30.0, 30.0), 30.0, ("a", "b")])
def test_limits_that_are_no_range_of_angles_are_refused(limits):
    with pytest.raises(ValueError, match="two_theta_limits"):
        _ref().reflection_table(two_theta_limits=limits)


@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_a_range_under_a_structure_free_mode_is_refused(mode):
    ref = _ref()
    with pytest.raises(ValueError, match="mode='rietveld'"):
        ref.reflection_table(mode=mode, two_theta_limits=(20.0, 80.0))
    ref.fit(_pattern(20.0, 80.0, ref.predict(_pattern(20.0, 80.0)) + 10.0),
            mode=mode, plan="mccusker_default")
    with pytest.raises(ValueError, match="mode='rietveld'"):
        ref.reflection_table(two_theta_limits=(20.0, 80.0))
    asked = ref.reflection_table(mode="rietveld", two_theta_limits=(20.0, 80.0))
    assert all(r.f_squared is not None for r in asked)


def test_a_pawley_phase_has_no_range_but_its_atoms_give_one():
    """One intensity per reflection is refined, so a range with no pattern
    would list the start value, the same for every reflection."""
    phase = _structure().phases[0]
    marked = phase.model_copy(update={"intensities": "pawley"})
    with pytest.raises(ValueError, match="intensities='pawley'"):
        _ref(rx.Structure(phases=[marked])).reflection_table(
            two_theta_limits=(20.0, 80.0))
    # with a pattern the intensities are taken from it
    rows = _ref(rx.Structure(phases=[marked])).reflection_table(_pattern(20.0, 80.0))
    assert all(r.relative_intensity is not None for r in rows)


def _scaffold() -> rx.Structure:
    return lebail_scaffold("F m -3 m", _structure().phases[0].cell.lengths_angles())


@pytest.mark.parametrize("mark", ["structure", "pawley"])
def test_a_cell_only_phase_has_no_range_since_its_atom_is_a_placeholder(mark):
    """``lebail_scaffold`` puts one carbon at the origin so that a phase can hold
    a cell alone, and halite's cell listed that carbon's 111/200/220 as
    100/45/23, where the salt gives 9/100/64."""
    structure = _scaffold()
    structure.phases[0].intensities = mark
    with pytest.raises(ValueError, match="placeholder atom"):
        _ref(structure).reflection_table(two_theta_limits=(20.0, 80.0))
    # a real one-atom phase is listed
    structure.phases[0].intensities = "structure"
    structure.phases[0].atoms[0].label = "C1"
    assert _ref(structure).reflection_table(two_theta_limits=(20.0, 80.0))


def test_a_cell_only_phases_pattern_rows_keep_positions_but_no_relative():
    data = _pattern(20.0, 80.0, _ref().predict(_pattern(20.0, 80.0)) + 10.0)
    rows = _ref(_scaffold()).reflection_table(data)
    assert rows and all(r.f_squared is r.intensity is r.relative_intensity is None
                        for r in rows)
    # intensities partitioned from the pattern are the sample's
    rows = _ref(_scaffold()).reflection_table(data, mode="lebail")
    assert max(r.relative_intensity for r in rows) == 100.0


def _extracted() -> rx.Structure:
    ref = _ref(instrument=rx.Instrument.debye_scherrer(CU))
    data = _pattern(20.0, 80.0, ref.predict(_pattern(20.0, 80.0)) + 10.0)
    ref.fit(data, mode="pawley", plan="mccusker_default")
    return rx.Structure(phases=[ref.extracted_phase(0)])


def test_held_intensities_are_listed_inside_their_range_and_refused_outside():
    ref = _ref(_extracted(), rx.Instrument.debye_scherrer(CU))
    rows = ref.reflection_table(two_theta_limits=(20.0, 80.0))
    assert max(r.relative_intensity for r in rows) == 100.0
    with pytest.raises(ValueError, match="extracted intensities"):
        ref.reflection_table(two_theta_limits=(20.0, 120.0))


def test_a_time_of_flight_bank_has_no_range():
    bank = rx.Instrument.tof_neutron_bank(5000.0, two_theta_bank_deg=90.0)
    with pytest.raises(ValueError, match="Pass the bank's pattern"):
        _ref(instrument=bank).reflection_table(two_theta_limits=(20.0, 80.0))


def test_a_structure_with_no_phase_has_no_range():
    ref = rx.Refinement(rx.Structure(phases=[]), _cu())
    with pytest.raises(ValueError, match="reflection_table"):
        ref.reflection_table(two_theta_limits=(20.0, 80.0))


# ---------------------------------------------------------------- direct sum


def _direct_sum(phase, lo: float, hi: float, xray: bool):
    """(2θ, intensity) per distinct position, summed over every hkl and every
    atom image."""
    a, b, c, *_ = phase.cell.lengths_angles()
    cell = gemmi.UnitCell(*phase.cell.lengths_angles())
    ops = ([gemmi.Op(o) for o in phase.symmetry_operations]
           if phase.symmetry_operations
           else list(gemmi.SpaceGroup(phase.space_group).operations()))
    rot = [np.array(o.rot) / 24.0 for o in ops]
    tra = [np.array(o.tran) / 24.0 for o in ops]
    rec = cell.reciprocal()
    dmin = CU / 2 / np.sin(np.radians(hi / 2))
    top = [int(np.ceil(x / dmin)) + 1 for x in (a, b, c)]
    hkl = np.array(np.meshgrid(*[np.arange(-n, n + 1) for n in top],
                               indexing="ij")).reshape(3, -1).T
    hkl = hkl[np.any(hkl != 0, axis=1)]
    basis = np.array([gemmi.UnitCell.calculate_d(cell, h) for h in hkl.tolist()])
    s = CU / 2 / basis
    keep = (s < np.sin(np.radians(hi / 2))) & (s > np.sin(np.radians(lo / 2)))
    hkl, d, s = hkl[keep], basis[keep], s[keep]
    two_theta = 2 * np.degrees(np.arcsin(s))
    s2 = 1.0 / (4 * d * d)
    stars = np.array([rec.a, rec.b, rec.c])
    total = np.zeros(len(hkl), dtype=complex)
    for atom in phase.atoms:
        element = gemmi.Element(atom.species.rstrip("0123456789+-"))
        if xray:
            fp, fpp = gemmi.cromer_liberman(element.atomic_number, 12398.419843 / CU)
            f = np.array([element.it92.calculate_sf(v) for v in s2]) + fp + 1j * fpp
        else:
            f = np.full(len(hkl), element.neutron92.calculate_sf(0.0), dtype=complex)
        position = np.array([atom.x.value, atom.y.value, atom.z.value])
        images: list = []
        for r, t in zip(rot, tra):
            y = r @ position + t
            if not any(np.all(np.abs((y - z + 0.5) % 1 - 0.5) < 1e-4)
                       for z, _ in images):
                images.append((y, r))
        for y, r in images:
            if atom.aniso is not None:
                u = np.array(atom.aniso.values())
                u = np.array([[u[0], u[3], u[4]], [u[3], u[1], u[5]],
                              [u[4], u[5], u[2]]]) * np.outer(stars, stars)
                u = r @ u @ r.T
                dw = np.exp(-2 * np.pi ** 2 * np.einsum("ij,jk,ik->i", hkl, u, hkl))
            else:
                dw = np.exp(-atom.biso.value * s2)
            total += atom.occ.value * f * dw * np.exp(2j * np.pi * (hkl @ y))
    theta = np.radians(two_theta / 2)
    lp = 1.0 / (np.sin(theta) ** 2 * np.cos(theta))
    if xray:
        lp = lp * (1 + np.cos(2 * theta) ** 2)
    return _by_position(two_theta, np.abs(total) ** 2 * lp)


def _by_position(two_theta, intensity):
    order = np.argsort(two_theta)
    t, y = np.asarray(two_theta)[order], np.asarray(intensity)[order]
    start = np.r_[0, np.nonzero(np.diff(t) > 1e-7)[0] + 1]
    y = np.add.reduceat(y, start)
    return t[start], 100.0 * y / y.max()


DIRECT = ["cod_9003308.cif", "cod_1000055.cif", "cod_1000236.cif",
          "cod_2107337.cif"]


@pytest.mark.parametrize("radiation", ["xray", "neutron"])
@pytest.mark.parametrize("cif", DIRECT)
def test_a_range_agrees_with_a_direct_sum_over_every_hkl_and_atom_image(
        cif, radiation):
    """No line missing or extra, positions to 1e-9°, and intensities as close as
    the two sets of tables: on 76 phases the worst were 2e-4 of 100 with neutrons
    and 0.17 with X-rays on the same neutral form factors (69 of 70 phases
    without hydrogen)."""
    xray = radiation == "xray"
    phase = _structure(cif).phases[0]
    for atom in phase.atoms:      # neutral on both sides
        atom.species = gemmi.Element(atom.species.rstrip("0123456789+-")).name
    instrument = (rx.Instrument.debye_scherrer(CU, polarization=0.5) if xray
                  else rx.Instrument.constant_wavelength_neutron(CU))
    if xray:      # the direct sum adds f' and f'', so the instrument declares them
        instrument.source.dispersion = Dispersion()
    lo, hi = 8.0, 75.0
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        rows = _ref(rx.Structure(phases=[phase]), instrument).reflection_table(
            two_theta_limits=(lo, hi))
    t, y = _by_position([r.two_theta for r in rows], [r.intensity for r in rows])
    t_sum, y_sum = _direct_sum(phase, lo, hi, xray)
    seen, seen_sum = y > 1e-6, y_sum > 1e-6      # absences left at round-off
    np.testing.assert_allclose(t[seen], t_sum[seen_sum], atol=1e-9)
    np.testing.assert_allclose(y[seen], y_sum[seen_sum],
                               atol=0.2 if xray else 2e-4)
