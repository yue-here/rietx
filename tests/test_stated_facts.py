"""WP-2425: a fact the caller or the file states is not contradicted in silence.

Each test states a fact of the experiment that changes intensities or peak
positions, leaves the package's supplied value in place, and asks for the
sentence that names the contradiction.  The controls state the same fact and
type the value it implies.
"""

from __future__ import annotations

import math
import pathlib

import numpy as np
import pytest

import rietx as rx
from rietx.io.readers import list_scans
from rietx.refine import _CRYSTAL_D, POLARIZATION_SHIFT_MIN
from rietx.schemas.instrument import (
    _KA_DOUBLETS,
    TUBE_LINE_RTOL,
    mosaic_crystal_polarization,
    tube_line,
)
from tests.test_readers import _write_pdcif, write_brml, write_ras, write_xrdml

_K = "POLARIZATION_DEFAULT_CONTRADICTED"
_TT = np.arange(25.0, 70.0, 0.05)


def _structure() -> rx.Structure:
    cell = rx.Cell.cubic(5.6402)
    atoms = [rx.Atom(label=s, species=s, **{a: rx.Parameter(value=v) for a in "xyz"})
             for s, v in (("Na", 0.0), ("Cl", 0.5))]
    return rx.Structure(phases=[rx.Phase(name="NaCl", space_group="F m -3 m",
                                         cell=cell, atoms=atoms)])


def fitted(radiation: str | float, *, polarization: float | None = None,
           kbeta: str | None = None, metadata: dict | None = None,
           mode: str = "rietveld", free_k: bool = False) -> rx.RefinementResult:
    """One short fit of a pattern the same model made, so only the declared
    facts differ between two calls."""
    ins = (rx.Instrument.debye_scherrer(radiation)
           if isinstance(radiation, float)
           else rx.Instrument.bragg_brentano(radiation=radiation))
    if polarization is not None:
        ins.source.polarization.value = polarization
    ins.source.kbeta = kbeta
    y = rx.Refinement(_structure(), ins, history=False).predict(_TT) + 50.0
    data = rx.PatternData(two_theta=list(_TT), intensity=list(y),
                          metadata=metadata or {})
    plan = rx.RefinementPlan(stages=[rx.Stage(
        name="scale", turn_on=["phases.*.scale"]
        + (["instrument.polarization"] if free_k else []))])
    return rx.Refinement(_structure(), ins, history=False).fit(data, plan=plan,
                                                                mode=mode)


def _said(result) -> list:
    return [d for d in result.diagnostics if d.code == _K]


def test_a_tube_wavelength_at_a_synchrotrons_k_is_named():
    (d,) = _said(fitted(1.5406))
    assert "Cu Kα1" in d.message and "0.99" in d.message
    assert "0.5 where no crystal" in d.suggestion and "0.559" in d.suggestion
    assert not _said(fitted(1.5406, polarization=0.559))     # typed as told, it is quiet
    assert d.where == ["instrument.polarization"] and d.level == "warning"
    assert not _said(fitted(1.5406, polarization=0.5 + 0.059))
    assert not _said(fitted(0.7))            # a synchrotron at its own K


def test_a_monochromator_the_file_lists_is_named_with_the_k_to_type():
    after = {"beam_optics": "monochromator", "diffracted_beam_optics": "monochromator"}
    (d,) = _said(fitted("CuKa", metadata=after))
    assert "the file states a monochromator after the specimen" in d.message
    assert "0.556" in d.suggestion           # graphite (002) at Cu Kα
    (d,) = _said(fitted("CuKa", metadata={**after, "monochromator_two_theta_deg": "31.0"}))
    assert f"{mosaic_crystal_polarization(31.0):.3f}, which is" in d.suggestion
    # Mo behind graphite moves K by 0.011, and the file's angle still names it
    assert not _said(fitted("MoKa", metadata=after))
    assert _said(fitted("MoKa", metadata={**after, "monochromator_two_theta_deg": "12.1"}))
    assert not _said(fitted("CuKa", metadata=after, polarization=0.556))
    # the caller's own word that a filter or a mirror stands there outranks it
    assert not _said(fitted("CuKa", metadata=after, kbeta="filter"))


@pytest.mark.parametrize("stated, optics, angle", [
    ({"_pd_instr_monochr_post_spec": "'Graphite mosaic monochromator'"}, "post", None),
    ({"_pd_instr_2theta_monochr_post": "31.0"}, "post", "31"),
    ({"_pd_instr_monochr_pre_spec": "'Ge 220'"}, "pre", None),
    ({"_pd_instr_monochr_post_spec": "'Zr filter'"}, None, None),
    ({"_pd_instr_monochr_post_spec": "none"}, None, None),
    ({"_pd_instr_monochr_post_spec": "?"}, None, None)])
def test_a_pdcif_states_its_monochromator(stated, optics, angle, tmp_path):
    """In the pattern's own block, and in an instrument block beside it."""
    items = "".join(f"{tag} {value}\n" for tag, value in stated.items())
    for name in ("own", "beside"):
        p = _write_pdcif(tmp_path / f"{name}.cif", {
            "_pd_meas_2theta_scan": [10.0, 10.1, 10.2],
            "_pd_meas_counts_total": [40, 41, 39]})
        first, rest = p.read_text(encoding="utf-8").split("\n", 1)
        p.write_text(f"{first}\n{items}{rest}" if name == "own"
                     else f"{first}\n{rest}\ndata_instrument\n{items}", encoding="utf-8")
        found = rx.read_pattern(p).metadata
        assert found.get("beam_optics") == ("monochromator" if optics else None)
        assert found.get("diffracted_beam_optics") == (
            "monochromator" if optics == "post" else None)
        assert found.get("monochromator_two_theta_deg") == angle


GRAPHITE = ('<monochromator id="1" name="Curved graphite" hybrid="false">'
            '<crystal type="Symmetric" shape="Curved">{}</crystal>'
            "<hkl><h>0</h><k>0</k><l>{}</l></hkl></monochromator>")


@pytest.mark.parametrize("crystal, l_index, angle", [
    ("Graphite", 2, "26.55"), ("Graphite", 4, "54.69"), ("Ge", 2, None)])
def test_an_xrdml_graphite_reflection_gives_its_angle(crystal, l_index, angle, tmp_path):
    p = write_xrdml(tmp_path / "g.xrdml", diffracted=GRAPHITE.format(crystal, l_index))
    found = rx.read_pattern(p).metadata
    assert found["diffracted_beam_optics"] == "monochromator"
    assert found.get("monochromator_two_theta_deg") == angle


def test_two_crystals_give_no_single_angle(tmp_path):
    crystal = GRAPHITE.format("Graphite", 2)
    p = write_xrdml(tmp_path / "g.xrdml", incident=crystal, diffracted=crystal)
    assert "monochromator_two_theta_deg" not in rx.read_pattern(p).metadata


def test_nists_own_file_states_its_graphite():
    """SRM 660c's certification scan, whose instrument sits in a block of its own."""
    path = pathlib.Path(__file__).parent / "data" / "nist_srm660c_100a.cif"
    assert rx.read_pattern(path).metadata["diffracted_beam_optics"] == "monochromator"


def test_a_declared_monochromator_and_a_line_alone_are_named():
    (d,) = _said(fitted("CuKa", kbeta="monochromator"))
    assert "the source declares a monochromator" in d.message
    (d,) = _said(fitted("CuKa1"))
    assert "Cu Kα1 alone" in d.message and "0.559" in d.suggestion
    # the other reading of a lone Kα1: a tube's doublet declared as one line
    assert "declare the Kα2 line too" in d.suggestion and "radiation='CuKa'" in d.suggestion
    assert not _said(fitted("CuKa1", kbeta="filter"))     # Kα2 stripped by software
    assert not _said(fitted("CuKa"))
    assert not _said(fitted("MoKa1"))        # K is 0.512 there
    # no tube's line: the beam is polarised before it meets the crystal
    assert not _said(fitted(1.2, polarization=0.5, metadata={
        "beam_optics": "monochromator", "monochromator_two_theta_deg": "20"}))


def test_a_k_nothing_rests_on_or_a_refined_one_is_not_named():
    assert not _said(fitted("CuKa1", mode="pawley"))
    assert not _said(fitted("CuKa1", free_k=True))


def test_the_two_polarisation_numbers_sit_in_their_gaps():
    """Both constants separate, with room on each side (their audit rows)."""
    shift = {name: [mosaic_crystal_polarization(
        2 * math.degrees(math.asin(lines[0] / (2 * d)))) - 0.5
        for d in _CRYSTAL_D.values()] for name, lines in _KA_DOUBLETS.items()}
    small = max(max(shift[n]) for n in ("MoKa", "AgKa"))
    large = min(min(shift[n]) for n in ("CuKa", "CoKa", "FeKa", "CrKa"))
    assert small < 0.013 < POLARIZATION_SHIFT_MIN < 0.055 < large
    for typed in (1.5406, 1.54056, 1.540598, 1.5418, 0.7093, 0.7107, 1.7890, 1.7903,
                  0.5594, 1.9360, 2.2897):
        assert tube_line(typed), typed
    for synchrotron in (1.5401, 1.5411, 0.7085, 1.79, 0.4128):
        assert tube_line(synchrotron) is None, synchrotron
    assert TUBE_LINE_RTOL < 3.2e-4


@pytest.mark.parametrize("two_theta_m, k", [(0.0, 0.5), (90.0, 1.0), (26.6, 0.5558)])
def test_a_mosaic_crystals_k(two_theta_m, k):
    assert mosaic_crystal_polarization(two_theta_m) == pytest.approx(k, abs=1e-4)


# ---------------------------------------------------------------- fixed incidence
def _incidence(path, **options):
    found: list = []
    pattern = rx.read_pattern(path, diagnostics=found, **options)
    return pattern, [d for d in found if d.code == "PATTERN_SCAN_AT_FIXED_INCIDENCE"]


@pytest.mark.parametrize("axis, omega, said", [
    ("2Theta", 3.0, "stayed at 3°"), ("2Theta", None, "stayed at one angle"),
    ("Gonio", None, None), ("2Theta-Omega", None, None)])
def test_an_xrdml_scan_of_two_theta_alone_is_named(axis, omega, said, tmp_path):
    pattern, notes = _incidence(write_xrdml(
        tmp_path / "s.xrdml", scan_axis=axis, omega=omega))
    assert pattern.intensity == [10, 20, 30, 40]        # reported, never corrected
    assert len(notes) == (said is not None)
    if notes:
        assert said in notes[0].message and notes[0].level == "warning"
        assert pattern.metadata.get("incident_angle_deg") == (
            None if omega is None else "3.0")


def test_a_file_that_says_capillary_is_not_asked(tmp_path):
    assert not _incidence(write_xrdml(tmp_path / "s.xrdml", scan_axis="2Theta",
                                      sample_mode="Capillary"))[1]


def test_the_other_formats_name_it_too(tmp_path):
    data = pathlib.Path(__file__).parent / "data"
    pattern, notes = _incidence(data / "rigaku_powder.rasx")
    assert len(notes) == 1 and pattern.metadata["incident_angle_deg"] == "10.0"
    for silent in ("rigaku_zno_counts.rasx", "rigaku_nims.ras", "bruker_absorber.brml",
                   "bruker_raw4_scrambled.raw", "panalytical_powder.xrdml"):
        assert not _incidence(data / silent)[1], silent
    for drive, count in (("2THETA", 1), ("COUPLED", 0)):
        p = tmp_path / f"{drive}.uxd"
        p.write_text(f"_FILEVERSION=2\n_DRIVE='{drive}'\n_STEPTIME=1.0\n_STEPSIZE=0.02\n"
                     "_START=10.0\n_COUNTS\n 47 37 49 43\n", encoding="utf-8")
        assert len(_incidence(p)[1]) == count, drive


def test_a_raw_a_ras_and_a_brml_detector_scan_are_named(tmp_path):
    data = pathlib.Path(__file__).parent / "data"
    ras = write_ras(tmp_path / "s.ras", [(10.0, 5.0), (10.1, 6.0), (10.2, 7.0)],
                    axis="TwoTheta")
    rows = [(1.0, 1, 10 + 0.02 * i, 40 + i % 3) for i in range(9)]
    brml = write_brml(tmp_path / "s.brml", [dict(rows=rows, axes=("TwoTheta",))])
    raw = tmp_path / "s.raw"
    coupled, alone = (f"{s:\0<24}".encode() for s in ("Locked Coupled", "Detector Scan"))
    whole = (data / "bruker_raw4_scrambled.raw").read_bytes()
    assert coupled in whole
    raw.write_bytes(whole.replace(coupled, alone))
    for path in (ras, brml, raw):
        assert len(_incidence(path)[1]) == 1, path.name
    assert len(_incidence(data / "panalytical_mesh.xrdml", scan=0)[1]) == 1


def test_a_capillary_settles_the_fixed_incidence_note(tmp_path):
    counts = [50 + (900 if 40 <= i < 46 else 0) for i in range(600)]
    pattern = rx.read_pattern(write_xrdml(tmp_path / "s.xrdml", scan_axis="2Theta",
                                          start=25.0, end=55.0, counts=counts))
    plan = rx.RefinementPlan(stages=[rx.Stage(name="scale", turn_on=["phases.*.scale"])])
    for ins, count in ((rx.Instrument.bragg_brentano(radiation="CuKa"), 1),
                       (rx.Instrument.debye_scherrer(1.5406), 0)):
        fit = rx.Refinement(_structure(), ins, history=False).fit(pattern, plan=plan)
        assert [d.code for d in fit.diagnostics].count("PATTERN_SCAN_AT_FIXED_INCIDENCE") == count


# ---------------------------------------------------------------- the file's own facts
def test_a_beam_at_no_tubes_line_is_not_compared():
    code = "WAVELENGTH_DIFFERS_FROM_FILE"
    for used, stated, count in (
            (0.4139, "0.4128", 0), (0.4139, "0.4590", 0),
            (0.4139, "1.5406", 0), (1.5401, "1.5406", 0),
            (1.392, "1.5406", 0),        # Cu Kβ under a Kα1 header
            (1.54, "1.7890", 1)):
        found = fitted(used, metadata={"wavelength": stated}).diagnostics
        assert [d.code for d in found].count(code) == count, (used, stated)
    # a tuned beam beside a named anode: the number decides
    found = fitted(0.4139, metadata={"wavelength": "0.4128", "anode": "Cu"}).diagnostics
    assert code not in [d.code for d in found]
    # the gap the 1 % sits in: one anode's two lines, and Co against Fe
    assert max(a2 / a1 - 1 for a1, a2 in _KA_DOUBLETS.values()) < 0.008
    assert abs(_KA_DOUBLETS["FeKa"][0] / _KA_DOUBLETS["CoKa"][1] - 1) > 0.07


@pytest.mark.parametrize("metadata, said", [
    ({"wavelength": "1.78901"}, "The file states 1.78901 Å"),
    ({"anode": "Co"}, "names a Co anode"),
    ({"anode": "Co", "wavelength": "1.5406"}, None),    # the number decides
    ({"wavelength": "1.54"}, None), ({"wavelength": "1.5444"}, None),
    ({"wavelength": "1.500"}, None),                    # no tube's line
    ({"wavelength": "1.5"}, None),                      # its last digit reaches 1.54
    ({"wavelength": "0"}, None), ({"anode": "W"}, None), ({}, None)])
def test_the_files_wavelength_is_compared(metadata, said):
    found = [d for d in fitted("CuKa", metadata=metadata).diagnostics
             if d.code == "WAVELENGTH_DIFFERS_FROM_FILE"]
    assert len(found) == (said is not None)
    if found:
        assert said in found[0].message and "1.54059 Å" in found[0].message
        assert found[0].where == ["instrument.source.lines.0.wavelength"]


_LOG = ('<nonAmbientPoints type="{}" unit="{}"><measurementTimes unit="seconds">{}'
        "</measurementTimes><nonAmbientValues>{}</nonAmbientValues></nonAmbientPoints>")


@pytest.mark.parametrize("log, kelvin", [
    (_LOG.format("Temperature", "K", "0", "298.000"), "298.0"),
    # one stable period logged by its ends, then a step: 90 s at 300, 10 s to 320
    (_LOG.format("Temperature", "K", "0 90 100", "300 300 320"), "301.0"),
    (_LOG.format("Humidity", "%", "0", "40"), None), ("", None)])
def test_an_xrdml_temperature_is_read(log, kelvin, tmp_path):
    p = write_xrdml(tmp_path / "t.xrdml", non_ambient=log)
    assert rx.read_pattern(p).metadata.get("temperature_k") == kelvin
    (scan,) = list_scans(p)
    assert scan.temperature_k == (None if kelvin is None else float(kelvin))


def test_a_pdcif_temperature_is_read(tmp_path):
    """From the pattern's block, from one other, and from neither of two others."""
    base = _write_pdcif(tmp_path / "t.cif", {
        "_pd_meas_2theta_scan": [10.0, 10.1, 10.2],
        "_pd_meas_counts_total": [40, 41, 39]}).read_text(encoding="utf-8")
    first, rest = base.split("\n", 1)
    line = "_diffrn_ambient_temperature {}\n"
    for text, kelvin in (
            (f"{first}\n{line.format('294.0(5)')}{rest}", "294.0"),
            (f"{base}\ndata_b\n{line.format('100')}", "100.0"),
            (f"{base}\ndata_b\n{line.format('100')}data_c\n{line.format('200')}", None),
            (f"{first}\n{line.format('0')}{rest}", None),
            # a second pattern, so the third block's temperature may be either's
            (f"{base}\ndata_b\nloop_\n_pd_meas_2theta_scan\n_pd_meas_counts_total\n"
             f"10 4\n11 5\ndata_c\n{line.format('100')}", None)):
        p = tmp_path / "one.cif"
        p.write_text(text, encoding="utf-8")
        assert rx.read_pattern(p).metadata.get("temperature_k") == kelvin


@pytest.mark.parametrize("mode, preset, said", [
    ("Transmission", "flat_plate_transmission", "and the geometry."),
    ("Reflection", "bragg_brentano", "and the geometry."),
    ("Capillary", "debye_scherrer", "and the geometry."),
    (None, "bragg_brentano", "The geometry is assumed.")])
def test_an_xrdml_sample_mode_reaches_the_wizards_proposal(mode, preset, said, tmp_path):
    from rietx.gui.imports import instrument_from_preset, suggest_instrument

    hint = suggest_instrument(rx.read_pattern(
        write_xrdml(tmp_path / "s.xrdml", sample_mode=mode)).metadata)
    assert hint["preset"] == preset and hint["radiation"] == "CuKa"
    assert said in hint["why"]
    built = instrument_from_preset({k: v for k, v in hint.items() if k != "why"})
    assert built.geometry.kind == preset
    if mode == "Capillary":  # one call from Python, K = 0.5 and both lines (WP-2369)
        assert built == rx.Instrument.debye_scherrer(
            radiation="CuKa", goniometer_radius_mm=240.0)


def test_a_stated_monochromator_angle_sets_both_halves_of_the_declaration(tmp_path):
    """``kbeta`` alone left K at 0.5; the preset's one field sets the two."""
    from rietx.gui.imports import instrument_from_preset, suggest_instrument

    hint = suggest_instrument(rx.read_pattern(write_xrdml(
        tmp_path / "g.xrdml", diffracted=GRAPHITE.format("Graphite", 2))).metadata)
    assert "the monochromator" in hint["why"]
    source = instrument_from_preset({k: v for k, v in hint.items() if k != "why"}).source
    typed = rx.Instrument.bragg_brentano(
        radiation="CuKa", goniometer_radius_mm=240.0, monochromator_two_theta=26.55).source
    assert source.kbeta == typed.kbeta == "monochromator"
    assert source.polarization.value == typed.polarization.value


def test_a_capillary_keeps_the_k_of_the_monochromator_its_file_states(tmp_path):
    """The capillary's preset has no angle, so the proposal fills in K (WP-2369)."""
    from rietx.gui.imports import instrument_from_preset, suggest_instrument

    hint = suggest_instrument(rx.read_pattern(write_xrdml(
        tmp_path / "c.xrdml", sample_mode="Capillary",
        diffracted=GRAPHITE.format("Graphite", 2))).metadata)
    assert "the monochromator" in hint["why"]
    built = instrument_from_preset({k: v for k, v in hint.items() if k != "why"})
    assert built.geometry.kind == "debye_scherrer"
    assert built.source.polarization.value == pytest.approx(
        mosaic_crystal_polarization(26.55), abs=1e-4)
