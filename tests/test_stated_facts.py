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
from rietx.refine import _CRYSTAL_D, POLARIZATION_SHIFT_MIN
from rietx.schemas.instrument import (
    _KA_DOUBLETS,
    TUBE_LINE_RTOL,
    mosaic_crystal_polarization,
    tube_line,
)
from tests.test_readers import _write_pdcif, write_xrdml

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
    assert "0.5" in d.suggestion and "0.559" in d.suggestion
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


def test_nists_own_file_states_its_graphite():
    """SRM 660c's certification scan, whose instrument sits in a block of its own."""
    path = pathlib.Path(__file__).parent / "data" / "nist_srm660c_100a.cif"
    assert rx.read_pattern(path).metadata["diffracted_beam_optics"] == "monochromator"


def test_a_declared_monochromator_and_a_line_alone_are_named():
    (d,) = _said(fitted("CuKa", kbeta="monochromator"))
    assert "the source declares a monochromator" in d.message
    (d,) = _said(fitted("CuKa1"))
    assert "Cu Kα1 alone" in d.message and "0.559" in d.suggestion
    assert not _said(fitted("CuKa1", kbeta="filter"))     # Kα2 stripped by software
    assert not _said(fitted("CuKa"))
    assert not _said(fitted("MoKa1"))        # K is 0.512 there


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
    return pattern, [d for d in found if d.code == "PATTERN_FIXED_INCIDENCE"]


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


def test_a_capillary_settles_the_fixed_incidence_note(tmp_path):
    counts = [50 + (900 if 40 <= i < 46 else 0) for i in range(600)]
    pattern = rx.read_pattern(write_xrdml(tmp_path / "s.xrdml", scan_axis="2Theta",
                                          start=25.0, end=55.0, counts=counts))
    plan = rx.RefinementPlan(stages=[rx.Stage(name="scale", turn_on=["phases.*.scale"])])
    for ins, count in ((rx.Instrument.bragg_brentano(radiation="CuKa"), 1),
                       (rx.Instrument.debye_scherrer(1.5406), 0)):
        fit = rx.Refinement(_structure(), ins, history=False).fit(pattern, plan=plan)
        assert [d.code for d in fit.diagnostics].count("PATTERN_FIXED_INCIDENCE") == count

