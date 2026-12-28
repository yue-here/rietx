"""GSAS-II's March-Dollase, extinction and Stephens strain against rietx's (WP-1911).

The reference is GSAS-II's own functions, evaluated by
``tests/data/make_gsas2_corrections.py`` over sixteen Laue settings.  So each row
says that a number carried from a ``.gpx`` means here what it meant there, which
is agreement between two codes and not a validation (Design Rule 2).
"""

import dataclasses
import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest

from rietx.crystallography.lattice import reciprocal_metric_tensor
from rietx.crystallography.stephens import monomial_matrix, strain_width_deg
from rietx.crystallography.symmetry import get_spacegroup, rotation_matrices
from rietx.io.projects.gsas2 import _read_tree, read_gsas2_gpx, to_structure
from rietx.model.absorption import cylinder_absorption
from rietx.model.corrections import surface_roughness_suortti
from rietx.model.extinction import sabine_extinction
from rietx.model.preferred_orientation import march_dollase_factors, orbit_layout
from tests.test_projects_gsas2 import _minimal_project, _write_gpx

GOLDEN = Path(__file__).parent / "data" / "gsas2_corrections.json"


@lru_cache
def _golden() -> dict:
    return json.loads(GOLDEN.read_text(encoding="utf-8"))


def _cases() -> list[dict]:
    return _golden()["cases"]


def _symbol(case: dict) -> str:
    """GSAS-II spells rhombohedral axes ``R -3 R``, gemmi ``R -3:R``."""
    symbol = case["symbol"]
    return symbol[:-2] + ":R" if symbol.endswith(" R") else symbol


def _strain(coefficients, mix: float = 1.0) -> list:
    n = len(coefficients)
    return ["generalized", [1000.0, 1000.0, mix], [False] * 3, [0, 0, 1],
            list(coefficients), [False] * n]


def _build(tmp_path, symbol, cell, pairs: list[dict], *, kinds=("PXC",) * 9,
           waves=(1.5406,) * 9,
           geometry="Bragg-Brentano", sample=None, **general):
    """The structure of a one-phase project, and what the reader said of it."""
    tree = _minimal_project(SGData={"SpGrp": symbol}, Cell=[False, *cell, 100.0], **general)
    phase = tree[1][1][1]
    for i, pair in enumerate(pairs):
        name = f"PWDR {i}.xye"
        phase["Histograms"][name] = {"Use": True, **pair}
        tree.append([
            [name, [{"hId": i, "ranId": i}, None]],
            ["Instrument Parameters", [{"Type": [kinds[i], kinds[i], 0],
                                        "Lam": [waves[i], waves[i], 0]}, {}]],
            ["Sample Parameters", {"Type": geometry, **(sample or {})}]])
    notes: list = []
    structure = to_structure(read_gsas2_gpx(_write_gpx(tmp_path / "c.gpx", tree)),
                             diagnostics=notes)
    return structure.phases[0], notes


def _said(notes: list) -> str:
    return "\n".join(d.message for d in notes if d.code.startswith("IMPORT_"))


def _md(ratio, axis=(0, 0, 1)) -> list:
    return ["MD", ratio, False, list(axis), 0, {}, [""], 0.1]


CUBIC = ("P m -3 m", (4.0, 4.0, 4.0, 90.0, 90.0, 90.0))


# ------------------------------------------------------------ the three carried
@pytest.mark.parametrize("case", _cases(), ids=lambda c: c["label"])
def test_a_carried_march_dollase_ratio_is_gsas2s(tmp_path, case):
    """The same r (not its inverse) and the same reciprocal-lattice axis."""
    metric = np.asarray(reciprocal_metric_tensor(*case["cell"]))
    rotations = np.array(rotation_matrices(get_spacegroup(_symbol(case))), float)
    layout = orbit_layout([np.array([r.T @ h for r in rotations])
                           for h in np.array(case["hkl"])])
    for march in case["march"]:
        phase, notes = _build(tmp_path, _symbol(case), case["cell"],
                              [{"Pref.Ori.": _md(march["ratio"], march["axis"])}])
        carried = phase.preferred_orientation
        assert carried.r.vary is None and "March-Dollase" not in _said(notes)
        got = march_dollase_factors(*layout, np.array(carried.axis), metric, carried.r.value)
        np.testing.assert_allclose(got, march["p"], rtol=1e-12)
        assert np.ptp(march["p"]) > 0.3     # far from 1, so r and 1/r differ


@pytest.mark.parametrize("case", _cases(), ids=lambda c: c["label"])
def test_a_carried_stephens_strain_is_gsas2s_width(tmp_path, case):
    """GSAS-II's width in centidegrees 2θ, and its two non-invariant terms refused."""
    where = (tmp_path, _symbol(case), case["cell"])
    phase, notes = _build(*where, [{"Mustrain": _strain(case["coefficients"])}])
    if case["noninvariant"]:
        (name,) = case["noninvariant"]
        assert phase.microstrain is None and f"{name} term" in _said(notes)
        # the rest of the class carries where that term is zero
        rest = [0.0 if n == name else v
                for n, v in zip(case["names"], case["coefficients"], strict=True)]
        phase, _ = _build(*where, [{"Mustrain": _strain(rest)}])
        assert phase.microstrain is not None
        return
    assert "microstrain" not in _said(notes)
    hkl = np.array(case["hkl"])
    metric = np.asarray(reciprocal_metric_tensor(*case["cell"]))
    d = 1.0 / np.sqrt(np.einsum("ni,ij,nj->n", hkl, metric, hkl))
    width = strain_width_deg(monomial_matrix(hkl), np.array(phase.microstrain.values()), d)
    got = 100.0 * width * np.tan(np.radians(np.array(case["two_theta"]) / 2.0))
    np.testing.assert_allclose(got, case["gamma"], rtol=1e-12)


def test_gsas2s_own_strain_number_means_twice_the_spread_on_a_tof_bank():
    """Why a time-of-flight pair's coefficients are not taken as they stand."""
    for case in _cases():
        two_theta = np.array(case["two_theta"])
        d = _golden()["wavelength"] / (2.0 * np.sin(np.radians(two_theta / 2.0)))
        angle = (np.radians(np.array(case["gamma"]) / 100.0)
                 / (2.0 * np.tan(np.radians(two_theta / 2.0))))
        np.testing.assert_allclose(np.array(case["gamma_tof"]) / d / angle, 2.0, rtol=1e-9)


def _x_and_error() -> list[tuple[float, str, float]]:
    golden, rows = _golden(), []
    wavelength, volume = golden["wavelength"], golden["volume"]
    for kind, f2, coefficient, two_theta, want in golden["extinction"]:
        neutron = kind == "PNC"
        # rietx holds a neutron |F|² in fm² and GSAS-II in (1e-12 cm)²
        ours = f2 * 100.0 if neutron else f2
        got = float(sabine_extinction(np.array([ours]), wavelength, volume,
                                      np.array([two_theta]), coefficient, neutron=neutron)[0])
        polarised = (1.0 if neutron
                     else 0.079411 * (1.0 + np.cos(np.radians(two_theta)) ** 2) / 2.0)
        rows.append((coefficient * f2 * (wavelength / volume) ** 2 * polarised,
                     kind, abs(got / want - 1.0)))
    return rows


@pytest.mark.parametrize("kind", ["PXC", "PNC"])
def test_a_carried_extinction_coefficient_is_gsas2s(kind):
    """One number in µm² for both, checked where GSAS-II's Laue series is exact.

    GSAS-II sums a truncated series below x = 1 and an asymptote above it, and
    rietx the closed form.  So above x ≈ 0.25 the two part by GSAS-II's own
    truncation, 1.2 % of E at most here, near x = 2.
    """
    rows = [(x, err) for x, k, err in _x_and_error() if k == kind]
    small = [err for x, err in rows if x < 0.25]
    assert len(small) >= 10 and max(small) < 2e-8
    assert max(err for _, err in rows) < 0.02


def test_gsas2s_neutron_structure_factor_is_in_1e_12_cm():
    """Four Al per cell, b = 0.3449 ×10⁻¹² cm: |F|² in rietx's fm² is 100 times this."""
    assert _golden()["neutron_f2"] == pytest.approx((4 * 0.3449) ** 2, rel=1e-3)


def test_the_coefficient_reaches_the_phase(tmp_path):
    phase, notes = _build(tmp_path, *CUBIC, [{"Extinction": [3.5, False]}])
    assert phase.extinction.value == 3.5 and phase.extinction.vary is None
    assert "extinction" not in _said(notes)


# ------------------------------------------------- the two an Instrument would hold
def test_the_roughness_pair_is_suorttis_a_and_b():
    for a, b, two_theta, want in _golden()["roughness"]:
        got = float(surface_roughness_suortti(np.array([two_theta]), a, b)[0])
        assert got == pytest.approx(want, rel=1e-12)


def test_the_cylinder_absorption_is_mu_r_by_another_fit():
    """Both read µR.  GSAS-II fits Lobanov & Alte da Veiga, rietx Rouse (1970)."""
    errors = [abs(float(cylinder_absorption(np.array([two_theta]), mu_r)[0]) / want - 1.0)
              for mu_r, two_theta, want in _golden()["cylinder"] if mu_r <= 1.0]
    assert 1e-4 < max(errors) < 0.02


@pytest.mark.parametrize("geometry, named, unnamed", [
    ("Debye-Scherrer", ["Geometry.mu_r"], ["roughness"]),
    ("Bragg-Brentano", ["RoughnessSuortti"], ["absorption"]),
    ("", ["Geometry.mu_r", "RoughnessSuortti"], []),     # which was read is unknown
])
def test_a_specimen_correction_is_named_only_where_gsas2_applied_it(
        tmp_path, geometry, named, unnamed):
    _, notes = _build(tmp_path, *CUBIC, [{}], geometry=geometry, sample={
        "Absorption": [0.4, False], "SurfRoughA": [0.3, False], "SurfRoughB": [0.2, False]})
    said = _said(notes)
    assert all(w in said for w in named) and not any(w in said for w in unnamed)


def _iso(value: float, mix: float = 1.0) -> list:
    return ["isotropic", [value, 1.0, mix], [False] * 3, [0, 0, 1], [], []]


def test_a_carried_size_and_strain_are_the_width_gsas2_stored():
    """The Lorentzian width of each stored reflection of the shipped PbSO4
    project's X-ray histogram: the instrument's X and Y, and the sample's own.
    The neutron histogram states another size, so it is set aside here."""
    path = Path(__file__).parent / "data" / "gsas2_pbso4.gpx"
    model = read_gsas2_gpx(path)
    hist = model.histograms[1]
    alone = dataclasses.replace(model, hap={
        k: v for k, v in model.hap.items() if k[1] == hist.name})
    phase = to_structure(alone).phases[0]
    terms = {t.name: t.value for t in hist.terms}
    item = next(i for i in _read_tree(path) if i[0][0] == hist.name)
    rows = np.asarray(dict((c[0], c[1]) for c in item[1:])["Reflection Lists"]
                      ["PBSO4"]["RefList"], float)
    theta = np.arcsin(terms["Lam1"] / 2.0 / rows[:, 4])
    width = ((terms["X"] / 100 + phase.lor_size.value) / np.cos(theta)
             + (terms["Y"] / 100 + phase.lor_strain.value) * np.tan(theta))
    np.testing.assert_allclose(100 * width, rows[:, 7], rtol=1e-3)
    assert terms["X"] == terms["Y"] == 0.0      # so the sample is all of it


def test_an_isotropic_size_and_strain_go_on_the_phase(tmp_path):
    pair = {"Size": _iso(0.25), "Mustrain": _iso(800.0)}
    phase, notes = _build(tmp_path, *CUBIC, [pair, pair])
    # Scherrer with K = 1 at 1.5406 A for 0.25 um, and 8e-4 of tan(theta)
    assert phase.lor_size.value == pytest.approx(math.degrees(1.5406 / 2500), rel=1e-12)
    assert phase.lor_strain.value == pytest.approx(math.degrees(8e-4), rel=1e-12)
    assert phase.lor_size.vary is None and phase.lor_strain.vary is None
    assert "isotropic" not in _said(notes)


@pytest.mark.parametrize("pairs, path, why", [
    ([{"Size": _iso(0.25)}, {"Size": _iso(1.0)}], "lor_size", "state different"),
    ([{"Size": _iso(0.25)}, {}], "lor_size", "state different"),
    ([{"Size": _iso(-0.25)}], "lor_size", "a positive number"),
    ([{"Mustrain": _iso(800.0, 0.4)}], "lor_strain", "share is 0.4"),
])
def test_a_size_or_strain_no_one_number_states_is_named(tmp_path, pairs, path, why):
    """With its width in degrees, so it can be typed in for one pattern."""
    phase, notes = _build(tmp_path, *CUBIC, pairs)
    assert getattr(phase, path).value == 0.0
    assert why in _said(notes) and f"which is {path} " in _said(notes)
    assert f"phases.0.{path}" in [w for d in notes for w in d.where]


def test_a_time_of_flight_size_and_strain_are_named(tmp_path):
    pair = {"Size": _iso(0.25), "Mustrain": _iso(800.0)}
    phase, notes = _build(tmp_path, *CUBIC, [pair, pair], kinds=("PXC", "PNT"))
    assert phase.lor_strain.value == pytest.approx(math.degrees(8e-4), rel=1e-12)
    assert "histogram 'PWDR 1.xye'" in _said(notes) and "'PWDR 0.xye'" not in _said(notes)
    for words in ("size of 0.25 µm", "microstrain of 800 ×10⁻⁶"):
        assert f"{words} (not carried: rietx has no width in degrees for a " \
               "histogram of type PNT)" in _said(notes)


def test_one_size_at_two_wavelengths_is_named_as_that(tmp_path):
    pair = {"Size": _iso(0.25), "Mustrain": _iso(800.0)}
    phase, notes = _build(tmp_path, *CUBIC, [pair, pair], waves=(1.5406, 0.7))
    assert phase.lor_size.value == 0.0 and phase.lor_strain.value > 0.0
    assert "one size is another width at each wavelength" in _said(notes)
    assert "state different" not in _said(notes)


# ------------------------------------------------------------------- not carried
S = {"Mustrain": _strain([200.0, 50.0])}
DIFFER = "histograms state different"


@pytest.mark.parametrize("pairs, kinds, field, why", [
    ([{"Pref.Ori.": _md(0.6)}, {"Pref.Ori.": _md(0.7)}], None,
     "preferred_orientation", DIFFER),
    ([{"Pref.Ori.": _md(0.6)}, {"Pref.Ori.": _md(1.0)}], None,
     "preferred_orientation", DIFFER),
    ([{"Pref.Ori.": _md(0.6)}], ("PNT",), "preferred_orientation", "type PNT"),
    ([{"Pref.Ori.": _md(0.6)}] * 2, ("PXC", "PNT"), "preferred_orientation", "type PNT"),
    ([{"Pref.Ori.": _md(-0.6)}], None, "preferred_orientation", "no meaning"),
    ([{"Pref.Ori.": _md(1e-9)}], None, "preferred_orientation", "no meaning"),
    ([{"Pref.Ori.": _md(0.6, (0, 0, 0))}], None, "preferred_orientation", "no meaning"),
    ([{"Extinction": [2.0, False]}, {"Extinction": [3.0, False]}], None,
     "extinction", DIFFER),
    ([{"Extinction": [2.0, False]}], ("PNT",), "extinction", "constant wavelength alone"),
    ([{"Extinction": [-2.0, False]}], None, "extinction", "cannot be negative"),
    ([S, {}], None, "microstrain", DIFFER),
    ([S], ("PNT",), "microstrain", "type PNT"),
    ([{"Mustrain": _strain([200.0, 50.0], mix=0.4)}], None,
     "microstrain", "Lorentzian share is 0.4"),
    ([{"Mustrain": _strain([200.0, 50.0, 1.0])}], None, "microstrain", "the file states 3"),
])
def test_what_no_one_number_states_is_named_with_the_reason(
        tmp_path, pairs, kinds, field, why):
    phase, notes = _build(tmp_path, *CUBIC, pairs, kinds=kinds or ("PXC",) * 2)
    assert getattr(phase, field) is None
    assert why in _said(notes)
    assert f"phases.0.{field}" in [w for d in notes for w in d.where]


def test_two_histograms_stating_one_number_carry_it(tmp_path):
    pair = {"Pref.Ori.": _md(0.6), "Extinction": [2.0, False], **S}
    phase, notes = _build(tmp_path, *CUBIC, [pair, pair])
    assert phase.preferred_orientation.r.value == 0.6
    assert phase.extinction.value == 2.0 and phase.microstrain is not None
    assert "not carried" not in _said(notes)


def test_a_generalized_strain_of_zeros_builds_no_block(tmp_path):
    phase, notes = _build(tmp_path, *CUBIC, [{"Mustrain": _strain([0.0, 0.0])}])
    assert phase.microstrain is None and "microstrain" not in _said(notes)


@pytest.mark.parametrize("entry", [
    _md(0.6), ["SH", 1.0, False, [0, 0, 1], 4, {"C(4,1)": 0.3}, [""], 0.1]],
    ids=["march-dollase", "harmonics"])
def test_a_phase_wide_texture_replaces_the_pairs_entry(tmp_path, entry):
    """GSAS-II reads no ``Pref.Ori.`` entry under an ``SH Texture`` of order > 0."""
    phase, notes = _build(tmp_path, *CUBIC, [{"Pref.Ori.": entry}],
                          **{"SH Texture": {"Order": 4, "SH Coeff": [False, {"C(4,1)": 0.5}]}})
    assert phase.preferred_orientation is None and phase.texture is None
    assert "March-Dollase" not in _said(notes)
    assert not [d for d in notes if d.code.startswith("GSAS2_GPX_TEXTURE")]
