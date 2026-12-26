"""A fixed slit's beam longer than the specimen (WP-2425): the part of it that
lands, sin θ/sin θ₀ below θ₀, on the calculated peaks."""

from __future__ import annotations

import numpy as np
import pytest

import rietx as rx
from rietx import Parameter
from rietx.io.projects import fullprof
from rietx.model.divergence_slit import overspill_intensity, overspill_sine
from rietx.model.forward import compile_model
from rietx.params.vector import ParameterTable
from rietx.schemas.instrument import Geometry
from tests.test_schemas import make_lab6


def _landed(two_theta, opening, length, radius):
    """The part of a uniform fan of ``opening`` degrees that a flat specimen
    centred on the axis intercepts, from the angles its two ends subtend at the
    source.  The geometry itself, with no small-angle step."""
    t, half = np.radians(np.asarray(two_theta) / 2), np.radians(opening) / 2
    near = np.arctan2(length / 2 * np.sin(t), radius - length / 2 * np.cos(t))
    far = np.arctan2(length / 2 * np.sin(t), radius + length / 2 * np.cos(t))
    return (np.minimum(near, half) + np.minimum(far, half)) / (2 * half)


@pytest.mark.parametrize("opening, length, radius", [
    (1.0, 20.0, 240.0), (1.0, 15.0, 240.0), (0.5, 10.0, 150.0), (2.0, 25.0, 240.0)])
def test_the_factor_is_the_part_of_the_beam_that_lands(opening, length, radius):
    geometry = Geometry(kind="bragg_brentano", goniometer_radius_mm=radius,
                        divergence_slit_deg=opening, specimen_length_mm=length)
    sine = overspill_sine(geometry)
    start = 2 * np.degrees(np.arcsin(sine))
    tt = np.linspace(5.0, 150.0, 5801)
    ratio = overspill_intensity(tt, sine) / _landed(tt, opening, length, radius)
    # the fan's two ends leave the specimen at two angles, one each side of θ₀
    assert np.abs(ratio - 1).max() < 0.025
    assert np.abs(ratio - 1)[tt < 0.8 * start].max() < 3e-3
    assert np.abs(ratio - 1)[tt > 1.2 * start].max() == 0.0


def _calculated(s, ins, tt, mode="rietveld"):
    pattern = rx.PatternData(two_theta=tt.tolist(), intensity=np.ones_like(tt).tolist())
    model = compile_model(s, ins, pattern, mode=mode)
    table = ParameterTable(s, ins)
    return model, model.evaluate(table.decode(table.x0()))


def _lab6(**geometry):
    """LaB6, 100 at 21.4° and 110 at 30.4°, under one emission line."""
    s = rx.Structure(phases=[make_lab6().phases[0].model_copy(deep=True)])
    s.phases[0].scale.value = 1e-3
    ins = rx.Instrument.bragg_brentano(radiation="CuKa1", goniometer_radius_mm=240.0,
                                       **geometry)
    ins.background = rx.BackgroundChebyshev(coefficients=[Parameter(value=0.0)])
    return s, ins


TT = np.arange(18.0, 60.0, 0.01)
SLIT = dict(divergence_slit_deg=1.0, specimen_length_mm=20.0)    # 2θ₀ = 24.2°


def test_a_line_below_is_multiplied_once_and_a_line_above_is_the_same_number():
    _, off = _calculated(*_lab6(), TT)
    _, on = _calculated(*_lab6(**SLIT), TT)
    # stated alone, the opening is a fact no factor reads
    assert np.array_equal(_calculated(*_lab6(divergence_slit_deg=1.0), TT)[1], off)
    above = TT > 26.0
    assert np.array_equal(on[above], off[above])
    first = int(np.argmax(off * (TT < 24.0)))
    ratio = on[first - 8:first + 9] / off[first - 8:first + 9]
    assert np.ptp(ratio) < 1e-12
    want = np.sin(np.radians(TT[first] / 2)) * 20.0 / (240.0 * np.radians(1.0))
    assert ratio.mean() == pytest.approx(want, rel=3e-4)

    # the background takes none
    (s, a), (_, b) = _lab6(), _lab6(**SLIT)
    s.phases[0].scale.value = 0.0
    for ins in (a, b):
        ins.background.coefficients[0].value = 40.0
    assert np.array_equal(_calculated(s, a, TT)[1], _calculated(s, b, TT)[1])


def test_a_zero_shift_or_a_displacement_carries_no_line_across_the_angle():
    """The factor is read at the Bragg angle, which neither moves, so a line
    standing on θ₀ keeps one factor and the residual stays smooth in both."""
    s, plain = _lab6()
    line = float(TT[np.argmax(_calculated(s, plain, TT)[1] * (TT < 24.0))])
    # a specimen whose 2θ₀ is on the line, to 0.01°
    on_line = 240.0 * np.radians(1.0) / np.sin(np.radians(line / 2))
    near = (TT > line - 0.4) & (TT < line + 0.4)
    ratios = []
    for zero, shift in ((0.0, 0.0), (0.1, 0.0), (-0.1, 0.0), (0.0, 0.1), (0.0, -0.1)):
        pair = []
        for geometry in ({}, dict(divergence_slit_deg=1.0, specimen_length_mm=on_line)):
            _, ins = _lab6(**geometry)
            ins.zero_shift.value = zero
            ins.geometry.sample_displacement.value = shift
            pair.append(_calculated(s, ins, TT)[1][near])
        ratios.append(pair[1] / pair[0])
    assert np.ptp(np.concatenate(ratios)) < 1e-12

    # a cell does carry it across, and there the value is continuous
    sine = np.sin(np.radians(line / 2))
    beside = overspill_intensity(np.array([line - 1e-6, line + 1e-6]), sine)
    assert np.ptp(beside) < 1e-7


@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_free_intensities_take_no_factor(mode):
    """The extracted intensity of a line below θ₀ is the weakened one."""
    out = []
    for geometry in ({}, SLIT):
        s, ins = _lab6(**geometry)
        model, y = _calculated(s, ins, TT, mode=mode)
        out.append(y)
    assert np.array_equal(*out)


@pytest.mark.parametrize("fields, words", [
    # the likeliest mistake: a length and no slit
    (dict(specimen_length_mm=20.0), "needs divergence_slit_deg"),
    (dict(SLIT, divergence_slit="automatic"), "cannot stand beside"),
    (dict(divergence_slit_deg=1.0, divergence_slit="automatic"), "cannot stand beside"),
    (dict(SLIT, specimen_length_mm=0.0), "must be a positive number"),
    (dict(SLIT, divergence_slit_deg=float("inf")), "must be a positive number"),
    (dict(SLIT, kind="debye_scherrer"), "flat specimen in reflection"),
    (dict(SLIT, kind="flat_plate_transmission"), "flat specimen in reflection"),
    (dict(SLIT, kind="unstated"), "flat specimen in reflection")])
def test_a_statement_the_geometry_cannot_use_is_refused(fields, words):
    fields = {"kind": "bragg_brentano", "goniometer_radius_mm": 240.0, **fields}
    with pytest.raises(ValueError, match=words):
        Geometry(**fields)
    # ``model_copy`` runs no validator, so the compile asks again
    s, ins = _lab6()
    if fields["kind"] == "bragg_brentano":
        ins = ins.model_copy(update=dict(geometry=ins.geometry.model_copy(update=fields)))
        with pytest.raises(ValueError, match=words):
            _calculated(s, ins, TT)


def _site(label, element, x, y, z, b):
    return rx.Atom(label=label, species=element, biso=Parameter(value=b),
                   **{k: Parameter(value=v) for k, v in zip("xyz", (x, y, z), strict=True)})


def _mixture():
    """Corundum with 5.71 wt% gypsum, hydrogen left out, whose first line lies at
    11.6°.  The scales give the fraction as S·Z·M·V, Hill & Howard (1987)."""
    def cell(a, b, c, al, be, ga):
        return rx.Cell(**{k: Parameter(value=v) for k, v in zip(
            ("a", "b", "c", "alpha", "beta", "gamma"), (a, b, c, al, be, ga), strict=True)})
    corundum = rx.Phase(
        name="Corundum", space_group="R -3 c", cell=cell(4.7592, 4.7592, 12.992, 90, 90, 120),
        atoms=[_site("Al1", "Al", 0, 0, 0.35216, 0.3), _site("O1", "O", 0.30624, 0, 0.25, 0.35)])
    gypsum = rx.Phase(
        name="Gypsum", space_group="I 1 2/c 1", cell=cell(5.679, 15.202, 6.522, 90, 118.43, 90),
        atoms=[_site("Ca1", "Ca", 0.5, 0.07967, 0.25, 0.8),
               _site("S1", "S", 0, 0.07705, 0.75, 0.7),
               _site("O1", "O", 0.9632, 0.1319, 0.55047, 1.2),
               _site("O2", "O", 0.75822, 0.02226, 0.66709, 1.2),
               _site("Ow", "O", 0.3796, 0.18212, 0.45881, 1.5)])
    corundum.scale.value, gypsum.scale.value = 1e-2, 2.836e-4
    ins = rx.Instrument.bragg_brentano(goniometer_radius_mm=240.0)
    ins.profile.w.value = 6e-3
    ins.background = rx.BackgroundChebyshev(coefficients=[
        Parameter(value=v) for v in (100.0, 0.0, 0.0, 0.0)])
    return rx.Structure(phases=[corundum, gypsum]), ins


def _gypsum(s, ins, tt, counts):
    data = rx.PatternData(two_theta=tt.tolist(), intensity=counts.tolist())
    fit = rx.Refinement(s.model_copy(deep=True), ins, history=False)
    res = fit.fit(data, plan="mccusker_default")
    row = res.qpa.phases[1]
    return 100 * row.weight_fraction, 100 * row.weight_fraction_stderr, res.statistics.gof


@pytest.mark.parametrize("length", [20.0, 15.0])
def test_the_stated_length_recovers_the_fraction_of_a_low_angle_phase(length):
    """The scan is the fixed curve times the part of the beam that lands,
    channel by channel, by the exact geometry: the experiment, not the factor."""
    s, ins = _mixture()
    tt = np.arange(8.0, 90.0, 0.02)
    _, y = _calculated(s, ins, tt)
    y *= 1e4 / y.max()
    rng = np.random.default_rng(2425)
    truth, _, _ = _gypsum(s, ins, tt, rng.poisson(y).astype(float))
    counts = rng.poisson(y * _landed(tt, 1.0, length, 240.0)).astype(float)

    wrong, _, bad = _gypsum(s, ins, tt, counts)
    ins.geometry.divergence_slit_deg = 1.0
    ins.geometry.specimen_length_mm = length
    right, esd, good = _gypsum(s, ins, tt, counts)
    print(f"L={length} truth {truth:.3f} without {wrong:.3f} with {right:.3f}({esd:.3f}) "
          f"gof {bad:.3f} {good:.3f}")
    assert truth == pytest.approx(5.71, abs=0.1)
    assert abs(right - 5.71) < 4 * esd and esd < 0.1
    assert wrong < 0.9 * 5.71
    assert good < 1.1 < 1.2 < bad


def test_the_absorption_record_leaves_the_slit_out():
    """``RefinementResult.absorption`` gives the ΔB of the thin specimen alone."""
    records = []
    for slit in ({}, SLIT, dict(divergence_slit="automatic")):
        s, ins = _lab6(mu_t=0.4)
        for name, value in slit.items():
            setattr(ins.geometry, name, value)
        _, y = _calculated(s, ins, TT)
        data = rx.PatternData(two_theta=TT.tolist(), intensity=(y + 1.0).tolist())
        plan = rx.RefinementPlan(stages=[rx.Stage("scale", ["phases.*.scale"])])
        res = rx.Refinement(s, ins, history=False).fit(data, plan=plan)
        records.append(res.absorption.equivalent_delta_biso)
    assert records[0] < -1.0
    assert records == pytest.approx([records[0]] * 3, rel=1e-6)


def test_a_saved_profile_keeps_the_slit_and_drops_the_specimen(tmp_path):
    from rietx.io.instrument_profile import load_instrument_profile, save_instrument_profile

    _, ins = _lab6(**SLIT)
    save_instrument_profile(ins, tmp_path / "p.json")
    back = load_instrument_profile(tmp_path / "p.json").geometry
    assert (back.divergence_slit_deg, back.specimen_length_mm) == (1.0, None)
    assert ins.geometry.specimen_length_mm == 20.0


def _read(path, instrument):
    found = []
    model = fullprof.read_fullprof_pcr(path)
    return (fullprof.to_instrument(model, instrument, diagnostics=found).geometry,
            model.cycles["sent0"], found)


def test_sent0_carries_the_angle_both_ways(tmp_path):
    """FullProf's own statement of the factor: Sent0 is θ₀, in degrees of θ."""
    s, ins = _lab6(**SLIT)
    path = tmp_path / "s.pcr"
    fullprof.write_fullprof_pcr(s, path, instrument=ins)
    back, sent0, found = _read(path, _lab6(divergence_slit_deg=1.0)[1])
    assert np.sin(np.radians(sent0)) == pytest.approx(overspill_sine(ins.geometry), rel=1e-12)
    assert sent0 == pytest.approx(12.09, abs=0.01)
    assert back.specimen_length_mm == pytest.approx(20.0, rel=1e-12) and found == []

    # half the opening gives half the length, and the same factor
    half, _, _ = _read(path, _lab6(divergence_slit_deg=0.5)[1])
    assert half.specimen_length_mm == pytest.approx(10.0, rel=1e-12)

    # an instrument that states no opening, or has no flat plate, is told
    for passed, words in ((_lab6()[1], "20 mm long per degree"),
                          (rx.Instrument.debye_scherrer(1.5406, polarization=0.5),
                           "not a bragg_brentano geometry")):
        back, _, found = _read(path, passed)
        (d,) = found
        assert back.specimen_length_mm is None
        assert (d.code, d.where, d.value) == (
            "FULLPROF_INSTRUMENT_DIFFERS", ["instrument.geometry.specimen_length_mm"], sent0)
        assert words in d.message

    # a file that corrects nothing gives an instrument that corrects nothing
    fullprof.write_fullprof_pcr(s, path, instrument=_lab6()[1])
    back, sent0, found = _read(path, ins)
    assert (sent0, back.specimen_length_mm, found) == (0.0, None, [])

    # 4 mm under a beam of 4.19 mm and more: no angle to state
    _, tiny = _lab6(divergence_slit_deg=1.0, specimen_length_mm=4.0)
    with pytest.raises(ValueError, match="shorter than the beam at every angle"):
        fullprof.write_fullprof_pcr(s, path, instrument=tiny)
