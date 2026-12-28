"""``gsas2.to_instrument``: the instrument a ``.gpx`` histogram states (WP-1911).

The projects are synthetic, but for the shipped PbSO4 one, whose stored peak
positions are GSAS-II's own arithmetic.  Unit conversions are written out here
as numbers and never taken from the package's tables.
"""

import dataclasses
import math
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.io.projects.gsas2 import (
    Gsas2GpxError,
    _read_tree,
    read_gsas2_gpx,
    to_instrument,
    to_structure,
)
from rietx.model.corrections import displacement_shift_deg
from tests.test_projects_gsas2 import _minimal_project, _write_gpx

PBSO4 = Path(__file__).parent / "data" / "gsas2_pbso4.gpx"

TUBE = {"Lam1": 1.5405, "Lam2": 1.5443, "I(L2)/I(L1)": 0.48, "Zero": 0.031,
        "Polariz.": 0.7, "U": 2.0, "V": -1.0, "W": 3.0, "X": 1.5, "Y": 2.5,
        "Z": 0.0, "SH/L": 0.02, "Azimuth": 0.0}
BEAM = {"Lam": 0.7, "Zero": -0.004, "Polariz.": 0.95, "U": 1.0, "V": -0.1, "W": 0.2,
        "X": 0.1, "Y": 0.0, "Z": 0.0, "SH/L": 0.002, "Azimuth": 0.0}


def _model(tmp_path, *histograms):
    """A project of ``(type, terms, geometry, sample)`` histograms."""
    tree = _minimal_project()
    for i, (kind, terms, geometry, sample) in enumerate(histograms):
        name = f"PWDR {i}.xye"
        tree[1][1][1]["Histograms"][name] = {"Use": True}
        tree.append([
            [name, [{"hId": i, "ranId": i}, None]],
            ["Limits", [(5.0, 120.0), [10.0, 100.0]]],
            ["Instrument Parameters", [
                {"Type": [kind, kind, 0], **{k: [v, v, 0] for k, v in terms.items()}}, {}]],
            ["Sample Parameters", {
                "Type": geometry, "Gonio. radius": 200.0,
                **{k: v if isinstance(v, float) and k == "Gonio. radius" else [v, False]
                   for k, v in sample.items()}}]])
    return read_gsas2_gpx(_write_gpx(tmp_path / "c.gpx", tree))


def _plate(tmp_path, terms=None, **sample):
    return _model(tmp_path, ("PXC", {**TUBE, **(terms or {})}, "Bragg-Brentano", sample))


def _capillary(tmp_path, kind="PXC", terms=None, **sample):
    return _model(tmp_path, (kind, {**BEAM, **(terms or {})}, "Debye-Scherrer", sample))


def _tube():
    return rx.Instrument.bragg_brentano(radiation="CuKa")


def _read(model, instrument, **kw):
    notes: list = []
    return to_instrument(model, instrument, diagnostics=notes, **kw), notes


def _left(notes):
    return {d.where[0]: d for d in notes
            if d.code == "GSAS2_GPX_INSTRUMENT_TERM_NOT_REPRODUCED"}


# ------------------------------------------------------------------ what it reads
def test_every_term_arrives_in_rietx_units_and_held(tmp_path):
    passed = _tube()
    before = passed.model_dump_json()
    out, notes = _read(_plate(tmp_path), passed)
    assert passed.model_dump_json() == before
    # centidegrees² of a variance to degrees² of a FWHM²; centidegrees to degrees
    variance = 8.0 * math.log(2.0) * 1e-4
    want = {"u": 2.0 * variance, "v": -variance, "w": 3.0 * variance, "x": 0.015, "y": 0.025}
    held = [getattr(out.profile, k) for k in want]
    assert [p.value for p in held] == pytest.approx(list(want.values()), rel=1e-12)
    first, second = out.source.lines
    assert (first.wavelength.value, second.wavelength.value, second.weight.value) == (
        1.5405, 1.5443, 0.48)
    assert out.zero_shift.value == 0.031 and out.source.polarization.value == 0.7
    assert out.geometry.axial_sl.value == out.geometry.axial_hl.value == 0.01
    held += [first.wavelength, second.weight, out.zero_shift, out.source.polarization,
             out.geometry.axial_sl, out.geometry.axial_hl]
    assert all(p.vary is False for p in held)
    assert not _left(notes)
    assert rx.Instrument.model_validate_json(out.model_dump_json()) == out


def test_a_neutron_wavelength_is_read_and_its_polarisation_says_nothing(tmp_path):
    out, _ = _read(_capillary(tmp_path, "PNC", {"Lam": 1.91}),
                   rx.Instrument.constant_wavelength_neutron(1.5))
    assert out.source.wavelength.value == 1.91 and out.source.wavelength.vary is False


def test_the_shift_moves_each_peak_as_gsas2_moved_it():
    """The stored positions of the PbSO4 X-ray histogram, at another radius."""
    model = read_gsas2_gpx(PBSO4)
    hist = model.histograms[1]
    # its Gaussian width goes negative inside the range, which is refused
    flat = dataclasses.replace(hist, terms=tuple(
        dataclasses.replace(t, value=0.0) if t.name in "UV" else t for t in hist.terms))
    passed = rx.Instrument.bragg_brentano(radiation="CuKa", goniometer_radius_mm=300.0)
    out, _ = _read(dataclasses.replace(model, histograms=(flat,)), passed)
    item = next(i for i in _read_tree(PBSO4) if i[0][0] == hist.name)
    rows = np.asarray(dict((c[0], c[1]) for c in item[1:])["Reflection Lists"]
                      ["PBSO4"]["RefList"], float)
    theta = np.degrees(np.arcsin(1.5405 / 2.0 / rows[:, 4]))
    shift = displacement_shift_deg(theta, out.geometry.sample_displacement.value, 300.0)
    np.testing.assert_allclose(2.0 * theta + shift + out.zero_shift.value, rows[:, 5],
                               atol=2e-4)
    assert np.abs(shift).max() > 0.03


def test_an_absorption_and_a_roughness_go_on_the_geometry(tmp_path):
    out, notes = _read(_capillary(tmp_path, Absorption=0.8),
                       rx.Instrument.debye_scherrer(wavelength=0.7))
    assert out.geometry.mu_r == 0.8 and not _left(notes)
    out, notes = _read(_plate(tmp_path, SurfRoughA=0.6, SurfRoughB=0.3), _tube())
    rough = out.geometry.surface_roughness
    assert (rough.a.value, rough.b.value, rough.a.vary) == (0.6, 0.3, False)
    assert not _left(notes)
    assert not [d for d in notes if d.code == "GSAS2_GPX_PROFILE_ADJUSTED"]


def test_a_roughness_that_strengthens_the_low_angles_is_read_and_said(tmp_path):
    """Two public projects hold A at 1000."""
    out, notes = _read(_plate(tmp_path, SurfRoughA=1000.0, SurfRoughB=0.5), _tube())
    assert out.geometry.surface_roughness.a.value == 1000.0
    [note] = [d for d in notes if d.code == "GSAS2_GPX_ROUGHNESS_UNPHYSICAL"]
    assert note.level == "warning"

    def raw(sine):
        return 1000.0 - 999.0 * math.exp(-0.5 / sine)
    factor = raw(math.sin(math.radians(5.0))) / raw(1.0)
    assert f"at 2θ = 10° by {factor:.3g}, where a rough surface weakens it" in note.message
    _, notes = _read(_plate(tmp_path, SurfRoughA=0.6, SurfRoughB=0.5), _tube())
    assert not [d for d in notes if d.code == "GSAS2_GPX_ROUGHNESS_UNPHYSICAL"]


def test_the_files_zero_replaces_a_term_of_the_instrument_passed(tmp_path):
    passed = _tube()
    passed.geometry.sample_displacement.value = 0.1
    passed.geometry.sample_transparency.value = 0.01
    out, _ = _read(_plate(tmp_path), passed)
    assert out.geometry.sample_displacement.value == 0.0
    assert out.geometry.sample_transparency.value == 0.0


def test_a_histogram_with_no_geometry_takes_the_instruments(tmp_path):
    model = _model(tmp_path, ("PXC", TUBE, "", {"Shift": 40.0}))
    out, _ = _read(model, rx.Instrument.bragg_brentano(goniometer_radius_mm=200.0))
    assert out.geometry.sample_displacement.value == pytest.approx(0.04)


def test_the_two_calls_together_have_the_files_widths(tmp_path):
    """The size is the phase's and the instrument's X is the file's own."""
    tree_model = _plate(tmp_path, {"X": 1.0})
    pair = tree_model.hap[("widget", "PWDR 0.xye")]
    row = dataclasses.replace(
        read_gsas2_gpx(PBSO4).hap[("PBSO4", "PWDR PBSO4.XRA Bank 1")].size)
    model = dataclasses.replace(tree_model, hap={
        ("widget", "PWDR 0.xye"): dataclasses.replace(pair, size=row)})
    out, _ = _read(model, _tube())
    size = to_structure(model).phases[0].lor_size.value
    assert out.profile.x.value == 0.01
    assert size == pytest.approx(math.degrees(1.5405e-4 / row.values[0].value), rel=1e-9)


# ------------------------------------------------------------------- what it leaves
@pytest.mark.parametrize("build, path, words", [
    (lambda t: _plate(t, Transparency=0.4), "instrument.geometry.sample_transparency",
     "Transparency = 0.4"),
    (lambda t: _plate(t, Shift=40.0, **{"Gonio. radius": 0.0}),
     "instrument.geometry.sample_displacement", "no goniometer radius"),
    # 1.2 - 0.2·exp(1/sinθ) crosses zero at θ = 34°, so it takes the factor through zero inside the range
    (lambda t: _plate(t, SurfRoughA=1.2, SurfRoughB=-1.0),
     "instrument.geometry.surface_roughness", "zero or negative"),
])
def test_a_term_with_no_known_meaning_is_left_and_named(tmp_path, build, path, words):
    out, notes = _read(build(tmp_path), _tube())
    assert list(_left(notes)) == [path] and words in _left(notes)[path].message
    assert out.geometry == _read(_plate(tmp_path), _tube())[0].geometry


def test_a_capillary_displacement_is_named_with_both_starts(tmp_path):
    out, notes = _read(_capillary(tmp_path, DisplaceX=400.0, DisplaceY=-100.0),
                       rx.Instrument.debye_scherrer(wavelength=0.7))
    note = _left(notes)["instrument.geometry.capillary_offset_across_beam"]
    assert out.geometry.capillary_offset_across_beam.value == 0.0
    assert "across_beam from -0.2 mm" in note.suggestion
    assert "along_beam from -0.05 mm" in note.suggestion and "twice both" in note.suggestion
    most = math.degrees(math.hypot(0.4, 0.1) / 200.0)
    assert f"by up to {most / 2:.3f} or {most:.3f}°" in note.message


def test_the_background_stays_the_callers_and_the_read_names_the_files(tmp_path):
    model = _plate(tmp_path)
    hist = dataclasses.replace(
        model.histograms[0], background=dataclasses.replace(
            read_gsas2_gpx(PBSO4).histograms[1].background,
            function="chebyschev-1", coefficients=(9.0, 1.0, 2.0), n_peaks=1))
    out, notes = _read(dataclasses.replace(model, histograms=(hist,)), _tube())
    assert out.background == _tube().background and not _left(notes)
    said: list = []
    read_gsas2_gpx(PBSO4, diagnostics=said)
    assert [d for d in said if d.code == "GSAS2_GPX_BACKGROUND_NOT_CARRIED"]


# --------------------------------------------------------------------- the refusals
def test_several_histograms_are_listed_until_one_is_named(tmp_path):
    model = _model(tmp_path, ("PXC", TUBE, "Bragg-Brentano", {}),
                   ("PNC", {**BEAM, "Lam": 1.9}, "Debye-Scherrer", {}))
    with pytest.raises(Gsas2GpxError, match=r"dataset=0: PWDR 0.xye \(PXC\); dataset=1: "):
        to_instrument(model, _tube())
    for wrong in (2, -1, True, "0"):
        with pytest.raises(Gsas2GpxError, match="names none of this project's 2"):
            to_instrument(model, _tube(), dataset=wrong)
    out = to_instrument(model, rx.Instrument.constant_wavelength_neutron(1.5), dataset=1)
    assert out.source.wavelength.value == 1.9


@pytest.mark.parametrize("build, instrument, words", [
    (lambda t: _model(t, ("PNT", {"difC": 5000.0}, "Debye-Scherrer", {})), _tube,
     "read_gsas2_instprm"),
    (_plate, lambda: rx.Instrument.constant_wavelength_neutron(1.5),
     "from rx.Instrument.bragg_brentano or"),
    (lambda t: _capillary(t, "PNC"), lambda: rx.Instrument.debye_scherrer(wavelength=0.7),
     "from rx.Instrument.constant_wavelength_neutron"),
    (_plate, lambda: rx.Instrument.debye_scherrer(wavelength=1.54), "Pass a bragg_brentano"),
    (_capillary, _tube, "such as debye_scherrer"),
    (lambda t: _plate(t, {"Z": 0.5}), _tube, "Z = 0.5"),
    (lambda t: _plate(t, {"Azimuth": 30.0}), _tube, "Azimuth = 30"),
    (lambda t: _plate(t, {"U": -5.0}), _tube,
     r"the Gaussian FWHM² is negative above 2θ = \d+\.\d+°, inside the 10 to 100°"),
    (lambda t: _minimal(t), _tube, "no powder histogram"),
])
def test_what_it_cannot_read_is_refused_naming_the_file(tmp_path, build, instrument, words):
    with pytest.raises(Gsas2GpxError, match=words) as caught:
        to_instrument(build(tmp_path), instrument())
    assert "c.gpx" in str(caught.value)


def _minimal(tmp_path):
    return _model(tmp_path)


def test_a_width_negative_only_outside_the_range_is_read(tmp_path):
    out, notes = _read(_plate(tmp_path, {"U": -0.5, "V": 0.0}), _tube())
    assert out.profile.u.value < 0.0
    [note] = [d for d in notes if d.code == "GSAS2_GPX_PROFILE_ADJUSTED"
              and "negative" in d.message]
    assert "outside the 10 to 100° the file fits" in note.message


def test_the_instrument_argument_is_an_instrument(tmp_path):
    with pytest.raises(TypeError, match="must be a rietx.Instrument"):
        to_instrument(_plate(tmp_path), "bragg_brentano")
