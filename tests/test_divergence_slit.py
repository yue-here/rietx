"""The automatic divergence slit (WP-2424): what each format states of it, and
the sin θ a fit multiplies the calculated intensities by when it is declared."""

from __future__ import annotations

import numpy as np
import pytest

import rietx as rx
from rietx import Parameter
from rietx.model.divergence_slit import automatic_slit_intensity
from rietx.model.forward import compile_model
from rietx.params.vector import ParameterTable
from rietx.schemas.instrument import Geometry
from rietx.strategy.staged import RefinementPlan, Stage
from tests.test_coordinates import make_rutile
from tests.test_readers import _write_pdcif, write_brml, write_udf, write_uxd, write_xrdml
from tests.test_schemas import make_lab6

CODE = "PATTERN_MEASURED_WITH_AUTOMATIC_SLIT"
AUTO = ('<divergenceSlit id="1" name="Programmable divergence slit" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
        'xsi:type="automaticDivergenceSlitType">'
        '<irradiatedLength unit="mm">10.0</irradiatedLength>'
        '<offset unit="mm">0.00</offset></divergenceSlit>')
FIXED = ('<divergenceSlit id="2" name="Fixed slit 1/2°" '
         'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
         'xsi:type="fixedDivergenceSlitType"><height unit="mm">0.76</height>'
         '</divergenceSlit>')


def _read(p, **options):
    found: list = []
    pat = rx.read_pattern(p, diagnostics=found, **options)
    slit = {k: v for k, v in pat.metadata.items()
            if k in {"divergence_slit", "irradiated_length_mm"}}
    return pat, slit, [d for d in found if d.code == CODE]


# ---------------------------------------------------------------- the readers
@pytest.mark.parametrize("incident,kind", [
    (AUTO, "automatic"), (AUTO + FIXED, "automatic"), (FIXED + AUTO, "automatic"),
    (FIXED, "fixed"), ("", None)])
def test_an_xrdml_slit_is_read_by_its_type(incident, kind, tmp_path):
    pat, slit, found = _read(write_xrdml(tmp_path / "s.xrdml", incident=incident))
    assert slit.get("divergence_slit") == kind
    assert pat.intensity == [10, 20, 30, 40]
    assert len(found) == (kind == "automatic")
    if found:
        assert slit["irradiated_length_mm"] == "10.0"
        assert "illuminate 10 mm" in found[0].message
        assert found[0].level == "warning"


def test_unapplied_xrdml_divergence_corrections_are_named(tmp_path):
    p = write_xrdml(tmp_path / "s.xrdml", incident=AUTO)
    text = p.read_text(encoding="utf-8")
    p.write_text(text.replace("<commonCountingTime", "<divergenceCorrections>2 2 1 1"
                              "</divergenceCorrections><commonCountingTime"),
                 encoding="utf-8")
    pat, _, found = _read(p)
    assert pat.intensity == [10, 20, 30, 40]
    assert "<divergenceCorrections> were not applied" in found[0].message


@pytest.mark.parametrize("mode,side,said", [
    ("FixedSampleIllumination", "PrimaryTrack", True),
    ("FixedSampleIllumination", "SecondaryTrack", False),
    ("Slitwidth", "PrimaryTrack", False)])
def test_a_brml_slit_needs_its_mode_and_its_side(mode, side, said, tmp_path):
    """A D8 has a second motorised slit behind the specimen, and either can
    hold one width."""
    optics = (f'<InfoData xsi:type="VarSlitInfoData" LogicName="MotorizedSlit" '
              f'Mode="{mode}"><BeringInfo ObjectPath="/Device/Goniometer/{side}/S" />'
              f'<{mode} Unit="mm" Value="12" /></InfoData>')
    rows = [(1.0, 1, 10 + 0.02 * i, 5 + 0.01 * i, 40 + i % 3) for i in range(9)]
    _, slit, found = _read(write_brml(tmp_path / "s.brml",
                                      [dict(rows=rows, optics=optics)]))
    assert bool(found) is said
    assert slit == ({"divergence_slit": "automatic", "irradiated_length_mm": "12.0"}
                    if said else {})


def test_a_uxd_range_states_its_own_slit(tmp_path):
    """The header persists over ranges, so a second range's fixed slit has to
    replace the first range's automatic one."""
    p = tmp_path / "two.uxd"
    block = "_DRIVE='COUPLED'\n{}\n_STEPTIME=1.0\n_STEPSIZE=0.02\n_START=10.0\n_COUNTS\n 47 37 49 43\n"
    p.write_text("_FILEVERSION=2\n" + "".join(block.format(k) for k in (
        "_VARDIVERGENCE='V6'", "_DIVERGENCE=0.5", "_VARDIVERGENCE = Unkn")),
        encoding="utf-8")
    slits = [_read(p, scan=k) for k in range(3)]
    assert [s for _, s, _ in slits] == [
        {"divergence_slit": "automatic", "irradiated_length_mm": "6.0"},
        {"divergence_slit": "fixed"}, {}]
    assert [len(f) for _, _, f in slits] == [1, 0, 0]


@pytest.mark.parametrize("flag,said", [("yes", True), ("no", False), ("?", False)])
def test_a_pdcif_states_constant_illumination(flag, said, tmp_path):
    p = _write_pdcif(tmp_path / "s.cif", {
        "_pd_meas_2theta_scan": [10.0, 10.1, 10.2],
        "_pd_meas_counts_total": [40, 41, 39]})
    head, rest = p.read_text(encoding="utf-8").split("\n", 1)
    p.write_text(f"{head}\n_pd_instr_cons_illum_flag {flag}\n"
                 f"_pd_instr_cons_illum_len 15\n{rest}", encoding="utf-8")
    _, slit, found = _read(p)
    assert bool(found) is said
    assert slit == ({"divergence_slit": "automatic", "irradiated_length_mm": "15.0"}
                    if said else {})


def test_a_udf_slit_is_read_by_its_word(tmp_path):
    fixed = write_udf(tmp_path / "f.udf", [40, 41, 39])
    assert _read(fixed)[1:] == ({"divergence_slit": "fixed"}, [])
    auto = tmp_path / "a.udf"
    auto.write_text(fixed.read_text(encoding="latin-1").replace(
        "DivergenceSlit,Fixed", "DivergenceSlit,Automatic"), encoding="latin-1")
    _, slit, found = _read(auto)
    assert slit == {"divergence_slit": "automatic"} and len(found) == 1


def test_a_file_that_states_no_slit_says_nothing(tmp_path):
    p = write_uxd(tmp_path / "n.uxd", [dict(
        drive="COUPLED", marker="_COUNTS", steptime=1.0, stepsize=0.02,
        start=10.0, rows=[(c,) for c in (40, 41, 39)])])
    assert _read(p)[1:] == ({}, [])


# -------------------------------------------------------------- the correction
def test_the_factor_is_the_beam_an_automatic_slit_lets_through():
    """Against the geometry itself: the divergence α that covers a length L of
    a flat specimen, from the two half-beams' intersections with its surface
    (Cheary, Coelho & Cline 2004, eq. 8), solved without the small-angle form.
    The power on the specimen goes as α."""
    from scipy.optimize import brentq

    two_theta = np.linspace(5.0, 150.0, 59)
    for length, radius in ((6.0, 200.5), (10.0, 240.0), (20.0, 240.0)):
        def excess(alpha, theta):
            half = np.sin(alpha / 2) * radius
            return (half / np.sin(theta - alpha / 2)
                    + half / np.sin(theta + alpha / 2) - length)

        alpha = np.array([brentq(excess, 1e-9, 1.9 * t, args=(t,), xtol=1e-14)
                          for t in np.radians(two_theta / 2)])
        ratio = alpha / automatic_slit_intensity(two_theta)
        assert np.ptp(ratio) / ratio.mean() < 1.2e-3, (length, radius)


def _specimen(background=0.0):
    """LaB6 and rutile, whose strongest lines sit at different angles."""
    s = rx.Structure(phases=[make_lab6().phases[0].model_copy(deep=True),
                             make_rutile().phases[0].model_copy(deep=True)])
    s.phases[0].scale.value, s.phases[1].scale.value = 1e-3, 5e-3
    for ph in s.phases:
        for a in ph.atoms:
            a.biso.value = 0.5
    ins = rx.Instrument.bragg_brentano(radiation="CuKa", goniometer_radius_mm=240.0)
    ins.profile.w.value = 6e-3
    ins.background = rx.BackgroundChebyshev(coefficients=[
        Parameter(value=v) for v in (background, 0.0, 0.0, 0.0)])
    return s, ins


def _calculated(s, ins, tt):
    pattern = rx.PatternData(two_theta=tt.tolist(), intensity=np.ones_like(tt).tolist())
    model = compile_model(s, ins, pattern, mode="rietveld")
    table = ParameterTable(s, ins)
    return model, table, model.evaluate(table.decode(table.x0()))


def test_only_the_bragg_intensity_is_multiplied_and_fixed_changes_nothing():
    s, ins = _specimen()
    ins.source.lines = ins.source.lines[:1]
    tt = np.arange(20.0, 100.0, 0.01)
    model, table, fixed = _calculated(s, ins, tt)
    auto_ins = ins.model_copy(deep=True)
    auto_ins.geometry.divergence_slit = "automatic"
    auto_model, _, auto = _calculated(s, auto_ins, tt)
    stated = ins.model_copy(deep=True)
    stated.geometry.divergence_slit = "fixed"
    assert np.array_equal(_calculated(s, stated, tt)[2], fixed)
    assert isinstance(model._absorption(tt), float) and model._absorption(tt) == 1.0

    # one factor per reflection, at its Bragg angle: under a peak of one line
    # the ratio is flat, and equals sin θ_B
    first = int(np.argmax(fixed * (tt < 25.0)))          # LaB6 100, alone
    near = slice(first - 8, first + 9)
    ratio = auto[near] / fixed[near]
    assert np.ptp(ratio) < 1e-12
    assert ratio.mean() == pytest.approx(np.sin(np.radians(tt[first] / 2)), rel=2e-4)

    # the background takes none
    for i in (ins, auto_ins):
        i.background.coefficients[0].value = 40.0
    for ph in s.phases:
        ph.scale.value = 0.0
    assert np.array_equal(_calculated(s, ins, tt)[2], _calculated(s, auto_ins, tt)[2])


@pytest.mark.parametrize("kind,slit,words", [
    ("bragg_brentano", "variable", "'fixed' or 'automatic'"),
    ("debye_scherrer", "automatic", "flat specimen in reflection"),
    ("flat_plate_transmission", "automatic", "flat specimen in reflection"),
    ("unstated", "automatic", "flat specimen in reflection")])
def test_a_slit_the_geometry_cannot_have_is_refused(kind, slit, words):
    with pytest.raises(ValueError, match=words):
        Geometry(kind=kind, goniometer_radius_mm=240.0, divergence_slit=slit)


@pytest.fixture(scope="module")
def slit_scans():
    """One specimen counted twice, with each slit.  The automatic scan is made
    from the fixed one's calculated curve, background included, times sin θ
    channel by channel: the experiment, not the model's own factor."""
    s, ins = _specimen(background=60.0)
    tt = np.arange(20.0, 110.0, 0.02)
    _, _, y = _calculated(s, ins, tt)
    assert 2e3 < y.max() < 2e4
    sine = np.sin(np.radians(tt / 2))
    rng = np.random.default_rng(2424)
    # the same count rate at 2θ = 35°, where the two slits' openings agree
    auto = rng.poisson(y * sine / np.sin(np.radians(17.5))).astype(float)
    return s, ins, tt, rng.poisson(y).astype(float), auto, sine


PLAN = RefinementPlan(stages=[
    Stage("scale", ["phases.*.scale", "instrument.background.*"]),
    Stage("cell", ["phases.*.cell.*", "instrument.profile.w"]),
    Stage("biso", ["phases.*.atoms.*.biso"])])


def _fit(s, ins, tt, y, *, sigma=None, slit="fixed"):
    ins = ins.model_copy(deep=True)
    ins.geometry.divergence_slit = slit
    data = rx.PatternData(two_theta=tt.tolist(), intensity=list(map(float, y)),
                          sigma=None if sigma is None else list(map(float, sigma)))
    fit = rx.Refinement(s.model_copy(deep=True), ins, history=False)
    res = fit.fit(data, plan=PLAN)
    biso = {p.path: (p.value, p.stderr) for p in res.parameters if "biso" in p.path}
    return res, biso, np.array([p.weight_fraction for p in res.qpa.phases])


@pytest.mark.xdist_group("divergence-slit")
def test_the_declared_slit_recovers_biso_and_the_fractions(slit_scans):
    s, ins, tt, fixed, auto, _ = slit_scans
    _, _, truth = _fit(s, ins, tt, fixed)
    res, biso, fractions = _fit(s, ins, tt, auto, slit="automatic")
    assert res.statistics.gof == pytest.approx(1.0, abs=0.05)
    for path, (value, esd) in biso.items():
        assert abs(value - 0.5) < 4 * esd, (path, value, esd)
        assert esd < 0.2
    assert fractions == pytest.approx(truth, abs=2e-3)

    # the same scan read as a fixed-slit one
    _, wrong, _ = _fit(s, ins, tt, auto)
    assert all(value < -2.0 for value, _ in wrong.values()), wrong


@pytest.mark.xdist_group("divergence-slit")
def test_converting_the_data_agrees_only_where_sigma_is_converted_too(slit_scans):
    """The rival.  Dividing y and σ by sin θ is the same fit up to where the
    background is multiplied; √y of the converted intensities is not."""
    s, ins, tt, _, auto, sine = slit_scans
    res, biso, _ = _fit(s, ins, tt, auto, slit="automatic")
    sigma = np.sqrt(np.maximum(auto, 1.0))
    same, converted, _ = _fit(s, ins, tt, auto / sine, sigma=sigma / sine)
    assert same.statistics.gof == pytest.approx(res.statistics.gof, abs=0.01)
    for path, (value, esd) in biso.items():
        assert abs(converted[path][0] - value) < esd, path
    poisson, _, _ = _fit(s, ins, tt, auto / sine)
    assert poisson.statistics.gof > 1.2


@pytest.mark.xdist_group("divergence-slit")
def test_a_fit_repeats_the_reader_s_note_only_while_the_slit_is_undeclared(slit_scans,
                                                                          tmp_path):
    s, _, tt, _, auto, _ = slit_scans
    p = tmp_path / "v.uxd"
    p.write_text(f"_FILEVERSION=2\n_DRIVE='COUPLED'\n_STEPTIME=1.0\n"
                 f"_STEPSIZE={tt[1] - tt[0]:.6f}\n_START={tt[0]:.6f}\n"
                 "_VARDIVERGENCE=V6\n_COUNTS\n"
                 + "\n".join(str(int(v)) for v in auto) + "\n", encoding="utf-8")
    pattern = rx.read_pattern(p)
    code = "PATTERN_MEASURED_WITH_AUTOMATIC_SLIT"
    assert code in [d.code for d in pattern.diagnostics]
    for slit, said in (("fixed", True), ("automatic", False)):
        ins = rx.Instrument.bragg_brentano(radiation="CuKa1")
        ins.geometry.divergence_slit = slit
        fit = rx.Refinement(s.model_copy(deep=True), ins, history=False)
        res = fit.fit(pattern, plan=PLAN)
        assert (code in [d.code for d in res.diagnostics]) is said


def test_the_absorption_record_leaves_the_slit_out():
    """``RefinementResult.absorption`` gives the ΔB of the thin specimen alone."""
    tt = np.arange(18.0, 60.0, 0.01)
    records = []
    for slit in ("fixed", "automatic"):
        s = rx.Structure(phases=[make_lab6().phases[0].model_copy(deep=True)])
        s.phases[0].scale.value = 1e-3
        ins = rx.Instrument.bragg_brentano(radiation="CuKa1", mu_t=0.4)
        ins.geometry.divergence_slit = slit
        ins.background = rx.BackgroundChebyshev(coefficients=[Parameter(value=0.0)])
        y = rx.Refinement(s, ins, history=False).predict(tt) + 1.0
        data = rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist())
        res = rx.Refinement(s, ins, history=False).fit(data, plan=RefinementPlan(
            stages=[Stage("scale", ["phases.*.scale"])]))
        records.append(res.absorption.equivalent_delta_biso)
    assert records[0] < -1.0
    assert records[1] == pytest.approx(records[0], rel=1e-6)
