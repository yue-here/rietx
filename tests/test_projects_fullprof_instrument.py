"""``fullprof.to_instrument`` and ``fullprof.to_joint_refinement`` (WP-2058).

What a ``.pcr`` states about widths is checked against the FullProf manual's
own two equations (July 2001, eqs 3.24 and 3.25), written out here from the
manual and evaluated on a 2θ grid, never against rietx's conversion. The joint
build's check is a twin: each pattern of the two-pattern file must predict what
the single-pattern file it would be predicts.
"""

import math
import re

import numpy as np
import pytest

import rietx as rx
from rietx.io.projects import fullprof
from rietx.io.projects.fullprof import (
    FullProfPcrError,
    read_fullprof_pcr,
    to_instrument,
    to_joint_refinement,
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


#: Points over the neutron pattern's whole range (10 to 155.45°), the first
#: refined, the second held, the last refined on codeword parameter 3.
POINTS = "10.0000 210.00 11.00\n70.0000 205.00 0.00\n156.0000 190.00 31.00\n"


def _points(rows=POINTS):
    """The joint file's three background points, replaced."""
    planted = "11.0000 200.00 11.00\n70.0000 205.00 21.00\n153.0000 210.00 31.00\n"

    def edit(text):
        assert text.count(planted) == 1
        return text.replace(planted, rows)
    return edit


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


def test_the_background_points_are_the_manual_background(tmp_path):
    """``Nba`` >= 2 is straight lines between the points (manual p. 69), and
    every height is left to the plan, as ``to_structure`` leaves each flag."""
    model = read_fullprof_pcr(joint_file(tmp_path, edit=_points()))
    found = []
    out = to_instrument(model, _neutron(), dataset=0, diagnostics=found)
    assert found == []
    background = out.background
    assert (background.kind, background.curve) == ("manual", "linear")
    assert background.two_theta == [10.0, 70.0, 156.0]
    assert [(p.value, p.vary) for p in background.heights] == [
        (210.0, None), (205.0, None), (190.0, None)]
    assert [v.vary for _, v in model.patterns[0].background] == [True, False, True]
    structure = to_structure(model, dataset=0)
    for phase in structure.phases:
        phase.scale.value = 0.0
    grid = np.arange(10.0, 155.0, 0.5)
    np.testing.assert_allclose(
        rx.Refinement(structure, out, history=False).predict(grid),
        np.interp(grid, [10.0, 70.0, 156.0], [210.0, 205.0, 190.0]), rtol=1e-12)


@pytest.mark.parametrize("rows, code, where, match", [
    # the file fits 10 to 155.45°
    ("11.0000 200.00 11.00\n70.0000 205.00 21.00\n156.0000 210.00 31.00\n",
     "FULLPROF_INSTRUMENT_TERM_NOT_REPRODUCED", ["instrument.background"], "11 to 156°"),
    ("10.0000 200.00 11.00\n70.0000 205.00 21.00\n153.0000 210.00 31.00\n",
     "FULLPROF_INSTRUMENT_TERM_NOT_REPRODUCED", ["instrument.background"], "10 to 153°"),
    ("10.0000 200.00 0.00\n10.0000 205.00 0.00\n156.0000 210.00 0.00\n",
     "FULLPROF_INSTRUMENT_TERM_NOT_REPRODUCED", ["instrument.background"], "stand at 2θ = 10°"),
    ("10.0000 200.00 11.00\n70.0000 205.00 0.00\n156.0000 210.00 11.00\n",
     "FULLPROF_TIE_DROPPED", ["instrument.background.h0", "instrument.background.h2"],
     "10, 156°"),
])
def test_what_is_lost_of_the_background_points_is_reported(
        tmp_path, rows, code, where, match):
    model = read_fullprof_pcr(joint_file(tmp_path, edit=_points(rows)))
    found = []
    passed = _neutron()
    out = to_instrument(model, passed, dataset=0, diagnostics=found)
    ((level, got, at, message),) = [
        (d.level, d.code, d.where, d.message) for d in found]
    assert (level, got, at) == ("warning", code, where) and match in message
    kept = code == "FULLPROF_INSTRUMENT_TERM_NOT_REPRODUCED"
    assert (out.background == passed.background) is kept


def test_a_region_the_file_excludes_needs_no_background_point(tmp_path):
    """Points that stop where an excluded region starts cover the fit."""
    rows = "15.0000 200.00 11.00\n70.0000 205.00 21.00\n150.0000 210.00 31.00\n"
    model = read_fullprof_pcr(joint_file(tmp_path, edit=_points(rows)))
    kept = to_instrument(model, _neutron(), dataset=0)
    model.patterns[0].excluded_regions = [(150.0, 160.0), (0.0, 15.0)]
    built = to_instrument(model, _neutron(), dataset=0)
    assert (kept.background.kind, built.background.kind) == ("chebyshev", "manual")


@pytest.mark.parametrize("nba, groups, match, terms", [
    (0, 1, "polynomial in 2θ of 6 terms", "with_terms(3)"),
    (-3, 2, "polynomial in 2θ of 12 terms", "with_terms(9)"),
    (-1, 3, "Debye-like", None), (-4, 3, "cosine series", None),
    (-5, 4, "Chebyshev series", "with_terms(21)")])
def test_an_analytic_background_is_named_and_the_callers_kept(
        tmp_path, nba, groups, match, terms):
    pair = ("120.000 -3.000 0.500 0.000 0.000 0.000\n"
            "111.00 121.00 0.00 0.00 0.00 0.00\n")

    def edit(text):
        text, n = re.subn(r"^(0 7) 0 (.*Patt#: 2.*)$", rf"\1 {nba} \2", text, flags=re.M)
        assert n == 1 and text.count(pair) == 1
        return text.replace(pair, pair * groups)

    model = read_fullprof_pcr(joint_file(tmp_path, edit=edit))
    found, passed = [], _xray()
    out = to_instrument(model, passed, dataset=1, diagnostics=found)
    assert out.background == passed.background
    (d,) = found
    assert (d.level, d.code, d.where) == (
        "warning", "FULLPROF_INSTRUMENT_TERM_NOT_REPRODUCED", ["instrument.background"])
    assert f"Nba = {nba}" in d.message and match in d.message
    assert (terms in d.suggestion) if terms else d.suggestion is None


def test_the_writers_own_placeholder_is_no_background(tmp_path):
    """Two points stand in the file for a background it cannot state."""
    structure = to_structure(read_fullprof_pcr(twin_files(tmp_path)[0]))
    path, found = tmp_path / "written.pcr", []
    fullprof.write_fullprof_pcr(structure, path, instrument=_xray())
    passed = _xray()
    out = to_instrument(read_fullprof_pcr(path), passed, diagnostics=found)
    assert out.background == passed.background and found == []
    # the same two points under the user's own title are the user's
    path.write_text(re.sub("^COMM .*", "COMM mine", path.read_text(encoding="utf-8")),
                    encoding="utf-8")
    out = to_instrument(read_fullprof_pcr(path), passed)
    assert [p.value for p in out.background.heights] == [10.0, 10.0]


def test_a_written_manual_background_reads_back(tmp_path):
    # points inside 5 to 100°, the range the writer states without them
    background = rx.BackgroundManual.from_points(
        [20.0, 30.0, 90.0], [40.0, 30.0, 25.0], curve="linear")
    instrument = _xray()
    instrument.background = background
    structure = to_structure(read_fullprof_pcr(twin_files(tmp_path)[0]))
    path = tmp_path / "written.pcr"
    fullprof.write_fullprof_pcr(structure, path, instrument=instrument)
    assert to_instrument(read_fullprof_pcr(path), _xray()).background == background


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
        ("warning", "FULLPROF_INSTRUMENT_TERM_NOT_REPRODUCED", [f"instrument.{p}"])
        for p in ("background", "geometry.axial_sl", "geometry.mu_r")]
    assert "AsyLim = 60°" in found[1].message
    assert found[2].value == 0.3

    # pattern 2's polynomial background is the one term left, reported above
    plain = read_fullprof_pcr(joint_file(tmp_path, name="plain.pcr",
                                         edit=_points()))
    for dataset, instrument in enumerate((_neutron(), _xray())):
        found = []
        to_instrument(plain, instrument, dataset=dataset, diagnostics=found)
        assert [d.where for d in found] == [["instrument.background"]] * dataset


def test_a_moved_bound_and_a_raised_w_are_reported(tmp_path):
    shape = {(1, "PbSO4"): "0.20000 0.00000 0.00000 0.0 0.07 0.0 0.0 0"}
    model = read_fullprof_pcr(joint_file(tmp_path, shapes=shape, edit=_points()))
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


@pytest.mark.parametrize("planted, words", [
    # past the file's 155.45°, and between two angles below its 10°
    (dict(u=-0.0065, v=0.0, w=0.3, gausiz=0.0), "is negative above 2θ = 163.253°"),
    (dict(u=1.0, v=-0.06, w=0.0005, gausiz=0.0),
     "is negative from 2θ = 1.146 to 5.725°"),
    (dict(y=0.1, x=-0.101), "Lorentzian FWHM is negative above 2θ = 163.861°"),
])
def test_a_width_negative_only_outside_the_files_range_is_read(
        tmp_path, planted, words):
    """A width is judged where the file has data (WP-2326)."""
    shape = {(1, "PbSO4"): _width(SHAPES[1], **planted)}
    model = read_fullprof_pcr(joint_file(tmp_path, shapes=shape, edit=_points()))
    found = []
    out = to_instrument(model, _neutron(), dataset=0, diagnostics=found)
    (d,) = found
    assert (d.level, d.code) == ("info", "FULLPROF_PROFILE_ADJUSTED")
    assert words in d.message and "10 to 155.45° the file fits" in d.message
    for column, name in (("u", "u"), ("x", "y")):
        if column in planted:
            assert getattr(out.profile, name).value == planted[column]
    # a range the file wholly excludes bounds nothing: the whole axis is judged
    model.patterns[0].excluded_regions = [(0.0, 180.0)]
    with pytest.raises(ValueError, match="inside the 0 to 180° the file fits"):
        to_instrument(model, _neutron(), dataset=0)
    model.patterns[0].excluded_regions = []
    # the same file fitting past the dip is refused
    model.patterns[0].fitted_range = (1.0, 170.0)
    with pytest.raises(ValueError, match="inside the 1 to 170° the file fits"):
        to_instrument(model, _neutron(), dataset=0)


def test_a_fits_own_export_reads_back_whatever_its_widths_do_past_the_data(tmp_path):
    """A fit over 20 to 100° left Γ_G² negative above 161°. The writer is
    given no pattern, so its file states no range of its own."""
    instrument = _xray()
    for name, value in (("u", -2.4e-4), ("v", 7.9e-4), ("w", 3.8e-3)):
        getattr(instrument.profile, name).value = value
    structure = to_structure(read_fullprof_pcr(twin_files(tmp_path)[0]))
    path, found = tmp_path / "written.pcr", []
    fullprof.write_fullprof_pcr(structure, path, instrument=instrument)
    out = to_instrument(read_fullprof_pcr(path), _xray(), diagnostics=found)
    assert out.profile.u.value == -2.4e-4
    (d,) = found
    assert d.code == "FULLPROF_PROFILE_ADJUSTED"
    assert "negative above 2θ = 160.925°" in d.message


@pytest.mark.parametrize("dataset, kw, call, match", [
    (1, dict(shapes={(2, "Cu"): _width(SHAPES[2], u=0.03)}), {},
     r"state different U.*Pass phase="),
    (1, {}, dict(phase="NaCl"), r"names no phase.*'PbSO4', 'Cu'"),
    (0, dict(shapes={(1, "PbSO4"): _width(SHAPES[1], lorsiz=0.4)}), {},
     r"size or strain model.*Lorsiz = 0\.4"),
    (0, dict(asym={(1, "PbSO4"): _asym(s_l=-0.1)}), {}, r"S_L = -0\.1"),
    (0, dict(shapes={(1, "PbSO4"): _width(SHAPES[1], v=-2.0)}), {},
     r"Gaussian FWHM² is negative from 2θ = 24\.880 to 166\.541°, inside the 10 "
     r"to 155\.45° the file fits"),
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


def _peak_top(asy, two_theta):
    """Where the file's own peak at ``two_theta`` has its top, by brute force
    on the manual's eq. 3.29 and eqs 3.24 and 3.25, in degrees from it."""
    u, v, w, x, y, ig = STATED[1][:6]
    t = np.radians(two_theta / 2)
    g = np.sqrt(u * np.tan(t) ** 2 + v * np.tan(t) + w + ig / np.cos(t) ** 2)
    lor = x * np.tan(t) + y / np.cos(t)
    h = (g**5 + 2.69269 * g**4 * lor + 2.42843 * g**3 * lor**2
         + 4.47163 * g**2 * lor**3 + 0.07842 * g * lor**4 + lor**5) ** 0.2
    q = lor / h
    eta = 1.36603 * q - 0.47719 * q**2 + 0.11116 * q**3
    d = np.arange(-0.6, 0.6, 1e-4)
    z = -d / h                                  # the manual's sign
    fa = 2 * z * np.exp(-z**2)
    fb = (4 * z**2 - 3) * fa
    shape = (eta * 2 / np.pi / (1 + 4 * (d / h) ** 2)
             + (1 - eta) * 2 * np.sqrt(np.log(2) / np.pi)
             * np.exp(-4 * np.log(2) * (d / h) ** 2))
    return d[np.argmax(shape * (1 + (asy[0] * fa + asy[1] * fb) / np.tan(t)
                                + (asy[2] * fa + asy[3] * fb) / np.tan(2 * t)))]


@pytest.mark.parametrize("asy", [
    (0.2, 0.0, 0.0, 0.0), (0.0, 0.05, 0.0, 0.0), (0.0, 0.0, -0.3, 0.0),
    (0.0, 0.0, 0.0, 0.05), (-0.08, -0.02, 0.0, 0.0), (0.3, 0.04, -0.3, 0.02)])
def test_the_empirical_asymmetry_is_left_out_and_measured(tmp_path, asy):
    """It refused the whole file before (WP-1911). The instrument is the one the
    same file gives with the four at 0, and the note says what is missing."""
    names = ("asy1", "asy2", "asy3", "asy4")
    model = read_fullprof_pcr(joint_file(
        tmp_path, asym={(1, "PbSO4"): _asym(**dict(zip(names, asy, strict=True)))},
        edit=_points()))
    plain = read_fullprof_pcr(joint_file(tmp_path, edit=_points(), name="plain.pcr"))
    notes, none = [], []
    out = to_instrument(model, _neutron(), dataset=0, diagnostics=notes)
    assert out == to_instrument(plain, _neutron(), dataset=0, diagnostics=none)
    assert none == []
    [note] = notes
    assert (note.level, note.code) == (
        "warning", "FULLPROF_INSTRUMENT_TERM_NOT_REPRODUCED")
    said = [(float(s), float(at)) for s, at in re.findall(
        r"by ([+-][0-9.]+)° at 2θ = ([0-9.]+)°", note.message)]
    assert [at for _, at in said] == [10.0, 155.45]
    for shift, at in said:
        assert shift == pytest.approx(_peak_top(asy, at), abs=2e-3)
    assert abs(note.value) == pytest.approx(max(abs(s) for s, _ in said), abs=1e-3)
    assert "instrument.zero_shift" in note.suggestion


@pytest.mark.parametrize("limit, ends", [("60.000", ["10°", "60°"]), ("5.000", [])])
def test_the_asymmetry_is_measured_where_the_file_applies_it(tmp_path, limit, ends):
    def edit(text):
        return re.sub(r"^( *1\.91000 .*?)180\.000", rf"\g<1>{limit}", _points()(text),
                      count=1, flags=re.M)
    model = read_fullprof_pcr(joint_file(
        tmp_path, asym={(1, "PbSO4"): _asym(asy1=0.2)}, edit=edit))
    assert float(model.patterns[0].pattern["asylim"]) == float(limit)
    notes = []
    to_instrument(model, _neutron(), dataset=0, diagnostics=notes)
    [note] = notes
    assert re.findall(r"at 2θ = ([0-9.]+°)", note.message) == ends
    assert ends or "fits no angle below that" in note.message


def test_a_named_phase_reads_its_own_shape(tmp_path):
    model = read_fullprof_pcr(joint_file(
        tmp_path, shapes={(2, "Cu"): _width(SHAPES[2], u=0.03)}))
    out = to_instrument(model, _xray(), dataset=1, phase="Cu")
    assert out.profile.u.value == pytest.approx(0.032)


def test_the_refusal_says_where_another_phases_width_goes(tmp_path):
    """Followed to the letter, the chosen phase's instrument and the broader
    phase's own terms draw the pattern its own instrument draws (WP-1911)."""
    own = dict(u=0.05, w=0.02, x=0.11, y=0.045, gausiz=0.006)
    model = read_fullprof_pcr(joint_file(
        tmp_path, shapes={(2, "Cu"): _width(SHAPES[2], **own)}))
    with pytest.raises(FullProfPcrError) as refused:
        to_instrument(model, _xray(), dataset=1)
    for words in ("every phase that one width", "lor_size.value is its Y less",
                  "lor_strain.value its X less"):
        assert words in str(refused.value)
    narrow, broad = (to_instrument(model, _xray(), dataset=1, phase=p)
                     for p in ("PbSO4", "Cu"))
    structure = to_structure(model, dataset=1)
    structure = structure.model_copy(update={
        "phases": [p for p in structure.phases if p.name == "Cu"]})
    x = np.arange(30.0, 120.0, 0.01)

    def drawn(structure, instrument):
        return np.asarray(rx.Refinement(structure, instrument, history=False).predict(x))
    wanted = drawn(structure, broad)
    named = structure.model_copy(deep=True)
    u, _, w, lx, ly, ig = STATED[2][:6]
    phase = named.phases[0]
    phase.lor_size.value = own["y"] - ly
    phase.lor_strain.value = own["x"] - lx
    phase.gauss_size.value = own["w"] + own["gausiz"] - w - ig
    phase.gauss_strain.value = (own["u"] - own["w"]) - (u - w)
    assert np.abs(drawn(structure, narrow) - wanted).max() > 0.2 * wanted.max()
    assert drawn(named, narrow) == pytest.approx(wanted, abs=2e-3 * wanted.max())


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
    joint = to_joint_refinement(read_fullprof_pcr(joint_file(tmp_path)), [_neutron(), _xray()])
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
    joint = to_joint_refinement(read_fullprof_pcr(joint_file(tmp_path, edit=_points())),
                     [_neutron(), _xray()], diagnostics=found)
    assert joint.instruments[0].background.kind == "manual"
    (row,) = [d for d in found if d.code == "FULLPROF_PHASE_HELD_AT_ZERO_IN_PATTERN"]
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
    assert {f"pattern.0.instrument.background.h{k}" for k in range(3)} <= refined
    assert any("pattern.0.phases.1.scale" in s.blocked_by_hold
               for s in result.stages)


def test_a_cell_the_patterns_state_apart_is_refined_apart(tmp_path):
    """Another codeword or another value: that parameter alone is per pattern,
    and a codeword two different values share is a tie that is reported."""
    def edit(text):
        head, tail = text.rsplit("81.00 91.00 101.00", 1)
        return f"{head}161.00 91.00 101.00{tail}"

    found = []
    joint = to_joint_refinement(read_fullprof_pcr(joint_file(tmp_path, edit=edit)),
                     [_neutron(), _xray()], diagnostics=found)
    assert joint.declare == rx.Declaration(per_pattern=["phases.0.cell.a"])
    assert "FULLPROF_TIE_DROPPED" not in {d.code for d in found}
    rx.JointRefinement(joint.structure, joint.instruments, declare=joint.declare)

    def other_value(text):
        head, tail = text.rsplit("8.48000", 1)
        return f"{head}8.49000{tail}"

    joint = to_joint_refinement(read_fullprof_pcr(joint_file(tmp_path, edit=other_value)),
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

    joint = to_joint_refinement(read_fullprof_pcr(joint_file(tmp_path, edit=edit, jcontr_cu="1 1")),
                     [_neutron(), _xray()])
    assert joint.declare.per_pattern == [f"phases.1.cell.{k}" for k in "abc"]
    ref = rx.JointRefinement(joint.structure, joint.instruments, declare=joint.declare)
    ref.set_vary(["*cell.a"], True)


def test_a_scale_tied_across_patterns_is_reported(tmp_path):
    def edit(text):
        assert text.count("\n131.00 ") == 1
        return text.replace("\n131.00 ", "\n61.00 ")

    found = []
    to_joint_refinement(read_fullprof_pcr(joint_file(tmp_path, edit=edit)),
             [_neutron(), _xray()], diagnostics=found)
    assert [d.where for d in found if d.code == "FULLPROF_TIE_DROPPED"] == [
        ["phases.0.scale"]]


@pytest.mark.parametrize("w_pat, weights", [
    ("W_PAT 1.0 1.0", None), ("W_PAT 0.3 0.3", None),
    ("W_PAT 0.25 0.75", [0.5, 1.5]), ("W_PAT 1.0 3.0", [0.5, 1.5])])
def test_the_pattern_weights_keep_their_ratio(tmp_path, w_pat, weights):
    """FullProf normalises W_PAT to sum to 1, so only the ratio is stated."""
    joint = to_joint_refinement(read_fullprof_pcr(joint_file(tmp_path, w_pat=w_pat)),
                     [_neutron(), _xray()])
    assert joint.weights == (None if weights is None else pytest.approx(weights))


def _lithium_7(text):
    """The first site made 7Li, its b on the neutron pattern's LINE 12."""
    return (text.replace("1 7 3 0 0 0 0 0", "1 7 3 0 1 0 0 0", 1)
            .replace("Pb PB ", "Pb LI7 ")
            .replace("15 !Number of refined",
                     "LI7 -0.22200 0 0\n15 !Number of refined", 1))


def test_an_isotope_named_in_the_neutron_pattern_is_the_joint_atom(tmp_path):

    joint = to_joint_refinement(read_fullprof_pcr(joint_file(tmp_path, edit=_lithium_7)),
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
        to_joint_refinement(model, [_neutron(), _neutron()])


def test_one_phase_name_or_one_per_pattern_chooses_the_shapes(tmp_path):
    model = read_fullprof_pcr(joint_file(
        tmp_path, shapes={(2, "Cu"): _width(SHAPES[2], u=0.03)}))
    both = [_neutron(), _xray()]
    with pytest.raises(FullProfPcrError, match=r"pattern 2: .*Pass phase="):
        to_joint_refinement(model, both)
    named = to_joint_refinement(model, both, phase="PbSO4")
    apart = to_joint_refinement(model, both, phase=[None, "Cu"])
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
            (lambda: to_joint_refinement(single, both), "one pattern.*to_instrument"),
            (lambda: to_joint_refinement(model, _neutron()), "instruments= takes a list.*2 here"),
            (lambda: to_joint_refinement(model, both[:1]), "not 1"),
            (lambda: to_joint_refinement(model, both, phase=["Cu"]), "phase= takes a list"),
            (lambda: to_joint_refinement(warm, both), "Bov = 0.52 in pattern 1 and 0 in pattern 2")):
        with pytest.raises(FullProfPcrError, match=match):
            call()


def test_the_unedited_fixture_states_what_the_helpers_plant():
    assert _asym() == ASYM
