"""``fullprof.to_instrument`` and ``fullprof.to_joint`` (WP-2058).

What a ``.pcr`` states about widths is checked against the FullProf manual's
own two equations (July 2001, eqs 3.24 and 3.25), written out here from the
manual and evaluated on a 2θ grid, never against rietx's conversion. The joint
build's check is a twin: each pattern of the two-pattern file must predict what
the single-pattern file it would be predicts.
"""

import math

import numpy as np
import pytest

import rietx as rx
from rietx.io.projects import fullprof
from rietx.io.projects.fullprof import (
    FullProfPcrError,
    read_fullprof_pcr,
    to_instrument,
    to_joint,
    to_structure,
)
from rietx.model.profiles.caglioti import gaussian_fwhm, lorentzian_fwhm
from tests import test_projects_fullprof_npatt as npatt
from tests.fullprof_npr7 import ASYM, SHAPES, joint_file, twin_files
from tests.test_projects_fullprof_npatt import _joint, _write

#: The columns of ``SHAPES`` for one pattern, as numbers.
STATED = {k: [float(v) for v in row.split()] for k, row in SHAPES.items()}


def _neutron():
    return rx.Instrument.constant_wavelength_neutron(1.5)


def _xray():
    # Cthm 0.8 in the file is this monochromator's cos²(2θ_M) to 5e-4
    return rx.Instrument.bragg_brentano(monochromator_two_theta=26.6)


def _asym(**planted):
    names = ("pref1", "pref2", "asy1", "asy2", "asy3", "asy4", "s_l", "d_l")
    return " ".join(f"{planted.get(name, 0.0):.5f}" for name in names)


def _width(row, **planted):
    names = ("u", "v", "w", "x", "y", "gausiz", "lorsiz", "size")
    values = dict(zip(names, row.split(), strict=True)) | {
        k: str(v) for k, v in planted.items()}
    return " ".join(values[name] for name in names)


# ----------------------------------------------------------- one instrument


@pytest.mark.parametrize("dataset", [0, 1])
def test_the_widths_are_the_manuals_equations(tmp_path, dataset):
    """Eqs 3.24 and 3.25, FWHM in degrees 2θ, at every angle of the grid."""
    model = read_fullprof_pcr(joint_file(tmp_path))
    profile = to_instrument(model, [_neutron(), _xray()][dataset],
                            dataset=dataset, phase="PbSO4").profile
    u, v, w, x, y, ig, *_ = STATED[dataset + 1]
    for two_theta in np.arange(5.0, 170.0, 2.5):
        t = math.radians(two_theta / 2.0)
        gauss2 = (u * math.tan(t) ** 2 + v * math.tan(t) + w
                  + ig / math.cos(t) ** 2)
        lorentz = x * math.tan(t) + y / math.cos(t)
        half = np.array([two_theta / 2.0])
        assert gaussian_fwhm(half, profile.u.value, profile.v.value,
                             profile.w.value)[0] == pytest.approx(
                                 math.sqrt(gauss2), rel=1e-12)
        assert lorentzian_fwhm(half, profile.x.value, profile.y.value
                               )[0] == pytest.approx(lorentz, rel=1e-12)


def test_a_calculated_peak_stands_where_and_as_wide_as_the_file_says(tmp_path):
    """End to end on one isolated line, PbSO4 111 of the neutron pattern: its
    position is Bragg's law at ``Lambda1`` plus ``Zero``, and its width the
    Thompson-Cox-Hastings quintic of the manual's two FWHMs."""
    model = read_fullprof_pcr(twin_files(tmp_path)[0])
    structure = to_structure(model)
    instrument = to_instrument(model, _neutron())
    d = 1.0 / math.sqrt(1 / 8.48**2 + 1 / 5.40**2 + 1 / 6.96**2)
    t = math.asin(1.91 / (2.0 * d))
    centre = 2.0 * math.degrees(t) + 0.01
    # 111 alone: every other line is over 2° away on this grid's d range
    u, v, w, x, y, ig, *_ = STATED[1]
    g = math.sqrt(u * math.tan(t) ** 2 + v * math.tan(t) + w + ig / math.cos(t) ** 2)
    lor = x * math.tan(t) + y / math.cos(t)
    fwhm = (g**5 + 2.69269 * g**4 * lor + 2.42843 * g**3 * lor**2
            + 4.47163 * g**2 * lor**3 + 0.07842 * g * lor**4 + lor**5) ** 0.2
    grid = np.arange(centre - 0.9, centre + 0.9, 0.002)
    structure = structure.model_copy(deep=True)
    peak = np.asarray(rx.Refinement(structure, instrument, history=False)
                      .predict(grid))
    top = grid[peak.argmax()]
    above = grid[peak >= 0.5 * peak.max()]
    assert top == pytest.approx(centre, abs=0.01)
    assert above[-1] - above[0] == pytest.approx(fwhm, rel=0.02)


def test_the_file_gives_its_terms_held_and_the_caller_keeps_the_rest(tmp_path):
    model = read_fullprof_pcr(joint_file(
        tmp_path, asym={(2, "PbSO4"): _asym(s_l=0.03, d_l=0.02),
                        (2, "Cu"): _asym(s_l=0.03, d_l=0.02)}))
    passed = _xray()
    before = passed.model_copy(deep=True)
    out = to_instrument(model, passed, dataset=1)
    assert passed == before
    lines = out.source.lines
    assert [(ln.wavelength.value, ln.weight.value) for ln in lines] == [
        (1.54056, 1.0), (1.54439, 0.5)]
    assert out.zero_shift.value == -0.02
    assert (out.geometry.axial_sl.value, out.geometry.axial_hl.value) == (0.03, 0.02)
    held = [out.zero_shift, out.geometry.axial_sl, out.geometry.axial_hl,
            *(getattr(out.profile, n) for n in "uvwxy"),
            *(p for ln in lines for p in (ln.wavelength, ln.weight))]
    assert [p.vary for p in held] == [False] * len(held)
    # Cthm = 0.8: 1/(1 + Cthm), the fraction that gives eq. 3.26's Lp
    assert (out.source.polarization.value, out.source.polarization.vary) == (
        pytest.approx(1 / 1.8), False)
    assert out.source.dispersion == passed.source.dispersion
    assert out.geometry.goniometer_radius_mm == passed.geometry.goniometer_radius_mm
    assert out.background == passed.background
    neutron = to_instrument(model, _neutron(), dataset=0)
    assert (neutron.source.wavelength.value, neutron.source.wavelength.vary) == (
        1.91, False)


def test_what_the_instrument_computes_differently_is_reported(tmp_path):
    """The absorption and the axial terms: each names the
    file's number and the path. An instrument that matches reports nothing."""
    def edit(text):
        return text.replace("0.8000 0.0000 180.000", "0.8000 0.3000 60.000")

    asym = {(2, name): _asym(s_l=0.03, d_l=0.02) for name in ("PbSO4", "Cu")}
    model = read_fullprof_pcr(joint_file(tmp_path, asym=asym, edit=edit))
    found = []
    to_instrument(model, rx.Instrument.bragg_brentano(), dataset=1,
                  diagnostics=found)
    assert [(d.level, d.code, d.where) for d in found] == [
        ("warning", "FULLPROF_INSTRUMENT_DIFFERS", [f"instrument.{p}"])
        for p in ("geometry.axial_sl", "geometry.mu_r")]
    assert "AsyLim = 60°" in found[0].message
    assert found[1].value == 0.3

    plain = read_fullprof_pcr(joint_file(tmp_path, name="plain.pcr"))
    for dataset, instrument in enumerate((_neutron(), _xray())):
        found = []
        to_instrument(plain, instrument, dataset=dataset, diagnostics=found)
        assert found == []


def test_a_moved_bound_and_a_raised_w_are_reported(tmp_path):
    shape = {(1, "PbSO4"): "0.20000 0.00000 0.00000 0.0 0.07 0.0 0.0 0"}
    model = read_fullprof_pcr(joint_file(tmp_path, shapes=shape))
    passed = _neutron()
    passed.profile.u.max = 0.1
    found = []
    out = to_instrument(model, passed, dataset=0, diagnostics=found)
    assert {(d.level, d.code) for d in found} == {
        ("info", "FULLPROF_PROFILE_ADJUSTED")}
    assert [d.where for d in found] == [["instrument.profile.u"],
                                        ["instrument.profile.w"]]
    assert out.profile.u.value == 0.2 < out.profile.u.max
    assert out.profile.w.value == 1e-8


def test_a_written_instrument_reads_back(tmp_path):
    """The writer's inverse, over every term both sides carry, displacement
    and transparency included."""
    instrument = rx.Instrument.bragg_brentano(monochromator_two_theta=26.6)
    instrument.source.polarization.value = 0.62
    for name, value in dict(u=0.01, v=-0.008, w=0.006, x=0.03, y=0.05).items():
        getattr(instrument.profile, name).value = value
    instrument.zero_shift.value = 0.013
    instrument.geometry.sample_displacement.value = -0.07
    instrument.geometry.sample_transparency.value = 0.0004
    structure = to_structure(read_fullprof_pcr(twin_files(tmp_path)[0]))
    path = tmp_path / "written.pcr"
    fullprof.write_fullprof_pcr(structure, path, instrument=instrument,
                                write_zero_shift=True)
    back = to_instrument(read_fullprof_pcr(path), rx.Instrument.bragg_brentano())
    for part in ("source.polarization", "profile.u", "profile.v", "profile.w",
                 "profile.x", "profile.y", "zero_shift", "geometry.sample_displacement",
                 "geometry.sample_transparency"):
        a, b = instrument, back
        for name in part.split("."):
            a, b = getattr(a, name), getattr(b, name)
        assert b.value == pytest.approx(a.value, rel=1e-12), part


def _p2_zero(sycos="0.00000", sysin="0.00000", slot="0.00000 0.00"):
    return lambda text: text.replace(
        "-0.02000 51.00 0.00000 0.00 0.00000 0.00 0.00000 0.00 0",
        f"-0.02000 51.00 {sycos} 0.00 {sysin} 0.00 {slot} 0")


@pytest.mark.parametrize("dataset, kw, call, match", [
    (1, dict(shapes={(2, "Cu"): _width(SHAPES[2], u=0.03)}), {},
     r"state different U.*Pass phase="),
    (1, {}, dict(phase="NaCl"), r"names no phase.*'PbSO4', 'Cu'"),
    (0, dict(shapes={(1, "PbSO4"): _width(SHAPES[1], lorsiz=0.4)}), {},
     r"size or strain model.*Lorsiz = 0\.4"),
    (0, dict(asym={(1, "PbSO4"): _asym(asy1=0.2)}), {},
     r"Asy1 = 0\.2.*axial_sl"),
    (0, dict(asym={(1, "PbSO4"): _asym(s_l=-0.1)}), {}, r"S_L = -0\.1"),
    (0, dict(shapes={(1, "PbSO4"): _width(SHAPES[1], v=-2.0)}), {},
     r"Gaussian FWHM² is negative above"),
    (0, dict(shapes={(1, "PbSO4"): _width(SHAPES[1], w=-0.5)}), {},
     r"Gaussian FWHM² is negative at"),
    (0, dict(shapes={(1, "PbSO4"): _width(SHAPES[1], x=-0.5)}), {},
     r"Lorentzian FWHM is negative above"),
    (0, dict(shapes={(1, "PbSO4"): _width(SHAPES[1], y=-0.5)}), {},
     r"Lorentzian FWHM is negative at"),
    (1, dict(edit=_p2_zero(sysin="0.01000")), {}, r"SySin = 0\.01.*negative"),
    (1, dict(edit=_p2_zero(slot="1.55000 61.00")), {}, r"two wavelengths"),
    (0, dict(edit=lambda t: t.replace("1.91000 1.91000 0.00000",
                                      "1.91000 0.95500 0.02000")), {},
     r"neutron source has one.*harmonics"),
])
def test_what_an_instrument_cannot_hold_is_refused(tmp_path, dataset, kw, call,
                                                   match):
    model = read_fullprof_pcr(joint_file(tmp_path, **kw))
    with pytest.raises(FullProfPcrError, match=match) as refused:
        to_instrument(model, [_neutron(), _xray()][dataset], dataset=dataset,
                      **call)
    assert "joint.pcr" in str(refused.value)


def test_a_named_phase_reads_its_own_shape(tmp_path):
    model = read_fullprof_pcr(joint_file(
        tmp_path, shapes={(2, "Cu"): _width(SHAPES[2], u=0.03)}))
    out = to_instrument(model, _xray(), dataset=1, phase="Cu")
    assert out.profile.u.value == pytest.approx(0.032)


def test_a_shape_other_than_npr_7_is_refused(tmp_path):
    """The npatt fixture as it stands: Npr = 5, one η for every angle."""
    model = read_fullprof_pcr(_write(tmp_path, "npr5.pcr", _joint()))
    with pytest.raises(FullProfPcrError, match="Npr = 5.*Only Npr = 7"):
        to_instrument(model, _neutron(), dataset=0)


def test_an_instrument_of_another_kind_is_refused(tmp_path):
    model = read_fullprof_pcr(joint_file(tmp_path))
    with pytest.raises(FullProfPcrError, match="neutron.*constant_wavelength_neutron"):
        to_instrument(model, _xray(), dataset=0)
    with pytest.raises(FullProfPcrError, match="X-ray.*bragg_brentano"):
        to_instrument(model, _neutron(), dataset=1)
    with pytest.raises(TypeError, match="rietx.Instrument"):
        to_instrument(model, "CuKa", dataset=1)
    with pytest.raises(FullProfPcrError, match="dataset=N"):
        to_instrument(model, _neutron())


def test_peak_shifts_need_a_flat_plate(tmp_path):
    model = read_fullprof_pcr(joint_file(tmp_path, edit=_p2_zero(sycos="0.02000")))
    with pytest.raises(FullProfPcrError, match="only a bragg_brentano geometry"):
        to_instrument(model, rx.Instrument.debye_scherrer(1.54), dataset=1)


# ---------------------------------------------------------------- the joint


def _grids():
    return np.arange(15.0, 100.0, 0.1), np.arange(18.0, 70.0, 0.04)


def test_each_pattern_of_the_joint_predicts_what_its_twin_does(tmp_path):
    joint = to_joint(read_fullprof_pcr(joint_file(tmp_path)), [_neutron(), _xray()])
    assert joint.weights is None and joint.declare == rx.Declaration()
    assert [[p.name for p in s.phases] for s in joint.structure] == [
        ["PbSO4", "Cu"]] * 2
    for k, (path, passed, grid) in enumerate(zip(
            twin_files(tmp_path), (_neutron(), _xray()), _grids(), strict=True)):
        model = read_fullprof_pcr(path)
        twin = rx.Refinement(to_structure(model), to_instrument(model, passed),
                             history=False).predict(grid)
        ours = rx.Refinement(joint.structure[k], joint.instruments[k],
                             history=False).predict(grid)
        assert np.max(twin) > 0
        np.testing.assert_allclose(ours, twin, rtol=1e-12)


def _data(joint, seed=3):
    rng = np.random.default_rng(seed)
    out = []
    for structure, instrument, grid in zip(joint.structure, joint.instruments,
                                           _grids(), strict=True):
        y = np.asarray(rx.Refinement(structure, instrument, history=False)
                       .predict(grid))
        y = rng.poisson(5000.0 * y / y.max() + 100.0).astype(float)
        out.append(rx.PatternData(two_theta=grid.tolist(), intensity=y.tolist()))
    return out


def test_a_phase_a_pattern_leaves_out_stays_out_of_the_fit(tmp_path):
    """``JCONTR = 0``: a held zero scale no plan frees, reported once by the
    reader and never by the fit's own unseen-phase codes."""
    found = []
    joint = to_joint(read_fullprof_pcr(joint_file(tmp_path)),
                     [_neutron(), _xray()], diagnostics=found)
    (row,) = [d for d in found if d.code == "FULLPROF_PHASE_NOT_IN_PATTERN"]
    assert (row.level, row.where, row.value) == (
        "info", ["pattern.0.phases.1.scale"], 0.0)
    assert "'Cu'" in row.message and "pattern 1" in row.message
    result = rx.refine_joint(_data(joint), joint.structure, joint.instruments,
                             declare=joint.declare, weights=joint.weights,
                             plan="mccusker_default")
    codes = {d.code for d in result.diagnostics}
    assert not codes & {"PHASE_UNCONSTRAINED", "PHASE_HELD_IN_PATTERNS"}
    refined = {p.path for p in result.parameters}
    assert "pattern.1.phases.1.scale" in refined
    assert "phases.1.cell.a" in refined
    assert "pattern.0.phases.1.scale" not in refined
    assert any("pattern.0.phases.1.scale" in s.blocked_by_hold
               for s in result.stages)


def test_a_cell_the_patterns_state_apart_is_refined_apart(tmp_path):
    """Another codeword or another value: that parameter alone is per pattern,
    and a codeword two different values share is a tie that is reported."""
    def edit(text):
        head, tail = text.rsplit("81.00 91.00 101.00", 1)
        return f"{head}161.00 91.00 101.00{tail}"

    found = []
    joint = to_joint(read_fullprof_pcr(joint_file(tmp_path, edit=edit)),
                     [_neutron(), _xray()], diagnostics=found)
    assert joint.declare == rx.Declaration(per_pattern=["phases.0.cell.a"])
    assert "FULLPROF_TIE_DROPPED" not in {d.code for d in found}
    rx.JointRefinement(joint.structure, joint.instruments, declare=joint.declare)

    def other_value(text):
        head, tail = text.rsplit("8.48000", 1)
        return f"{head}8.49000{tail}"

    joint = to_joint(read_fullprof_pcr(joint_file(tmp_path, edit=other_value)),
                     [_neutron(), _xray()], diagnostics=found)
    (tie,) = [d for d in found if d.code == "FULLPROF_TIE_DROPPED"]
    assert tie.where == ["phases.0.cell.a"]
    assert [s.phases[0].cell.a.value for s in joint.structure] == [8.48, 8.49]
    assert joint.declare.per_pattern == ["phases.0.cell.a"]


def test_a_symmetry_tied_cell_splits_whole(tmp_path):
    """Cu is cubic: another codeword on a makes b and c per pattern with it."""
    def edit(text):
        head, tail = text.rsplit("151.00 0.00 0.00", 1)
        lines = f"{head}161.00 0.00 0.00{tail}".splitlines(keepends=True)
        return "".join(ln for ln in lines if "R_Bragg" not in ln)

    joint = to_joint(read_fullprof_pcr(joint_file(tmp_path, edit=edit, jcontr_cu="1 1")),
                     [_neutron(), _xray()])
    assert joint.declare.per_pattern == [f"phases.1.cell.{k}" for k in "abc"]
    ref = rx.JointRefinement(joint.structure, joint.instruments, declare=joint.declare)
    ref.set_vary(["*cell.a"], True)


def test_a_scale_tied_across_patterns_is_reported(tmp_path):
    def edit(text):
        assert text.count("\n131.00 ") == 1
        return text.replace("\n131.00 ", "\n61.00 ")

    found = []
    to_joint(read_fullprof_pcr(joint_file(tmp_path, edit=edit)),
             [_neutron(), _xray()], diagnostics=found)
    assert [d.where for d in found if d.code == "FULLPROF_TIE_DROPPED"] == [
        ["phases.0.scale"]]


@pytest.mark.parametrize("w_pat, weights", [
    ("W_PAT 1.0 1.0", None), ("W_PAT 0.3 0.3", None),
    ("W_PAT 0.25 0.75", [0.5, 1.5]), ("W_PAT 1.0 3.0", [0.5, 1.5])])
def test_the_pattern_weights_keep_their_ratio(tmp_path, w_pat, weights):
    """FullProf normalises W_PAT to sum to 1, so only the ratio is stated."""
    joint = to_joint(read_fullprof_pcr(joint_file(tmp_path, w_pat=w_pat)),
                     [_neutron(), _xray()])
    assert joint.weights == (None if weights is None else pytest.approx(weights))


def _lithium_7(text):
    """The first site made 7Li, its b on the neutron pattern's LINE 12."""
    return (text.replace("1 7 3 0 0 0 0 0", "1 7 3 0 1 0 0 0", 1)
            .replace("Pb PB ", "Pb LI7 ")
            .replace("15 !Number of refined",
                     "LI7 -0.22200 0 0\n15 !Number of refined", 1))


def test_an_isotope_named_in_the_neutron_pattern_is_the_joint_atom(tmp_path):

    joint = to_joint(read_fullprof_pcr(joint_file(tmp_path, edit=_lithium_7)),
                     [_neutron(), _xray()])
    assert [s.phases[0].atoms[0].species for s in joint.structure] == ["7Li"] * 2
    rx.JointRefinement(joint.structure, joint.instruments)


def test_an_isotope_a_second_neutron_pattern_leaves_bare_is_refused(
        tmp_path, monkeypatch):
    """FullProf runs a bare LI7 at natural abundance, a different b."""
    monkeypatch.setitem(npatt._P2, "job", 1)
    model = read_fullprof_pcr(joint_file(tmp_path, edit=_lithium_7))
    assert [view.job for view in model.patterns] == [1, 1]
    assert model.patterns[1].phases[0].atoms[0].species != "7Li"
    with pytest.raises(FullProfPcrError, match="Repeat the LINE 12 entry in pattern 2"):
        to_joint(model, [_neutron(), _neutron()])


def test_one_phase_name_or_one_per_pattern_chooses_the_shapes(tmp_path):
    model = read_fullprof_pcr(joint_file(
        tmp_path, shapes={(2, "Cu"): _width(SHAPES[2], u=0.03)}))
    both = [_neutron(), _xray()]
    with pytest.raises(FullProfPcrError, match=r"pattern 2: .*Pass phase="):
        to_joint(model, both)
    named = to_joint(model, both, phase="PbSO4")
    apart = to_joint(model, both, phase=[None, "Cu"])
    assert named.instruments[1].profile.u.value == pytest.approx(0.022)
    assert apart.instruments[1].profile.u.value == pytest.approx(0.032)


def test_a_wrong_call_is_refused_before_any_build(tmp_path, monkeypatch):
    model = read_fullprof_pcr(joint_file(tmp_path))
    single = read_fullprof_pcr(twin_files(tmp_path)[0])
    warm = read_fullprof_pcr(joint_file(
        tmp_path, name="bov.pcr",
        edit=lambda t: t.replace("0.50000 0.00000 0.00000", "0.50000 0.52000 0.00000", 1)))

    def built(*args, **kw):
        raise AssertionError("built before the call was checked")

    monkeypatch.setattr(fullprof, "to_structure", built)
    both = [_neutron(), _xray()]
    for call, match in (
            (lambda: to_joint(single, both), "one pattern.*to_instrument"),
            (lambda: to_joint(model, _neutron()), "instruments= takes a list.*2 here"),
            (lambda: to_joint(model, both[:1]), "not 1"),
            (lambda: to_joint(model, both, phase=["Cu"]), "phase= takes a list"),
            (lambda: to_joint(warm, both), "Bov = 0.52 in pattern 1 and 0 in pattern 2")):
        with pytest.raises(FullProfPcrError, match=match):
            call()


def test_the_unedited_fixture_states_what_the_helpers_plant():
    assert _asym() == ASYM
