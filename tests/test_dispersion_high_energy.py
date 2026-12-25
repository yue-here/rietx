"""f′ and f″ between 70 and 200 keV, and the join at 70 keV (WP-1925).

Nothing here is a measurement: no measured f′ or f″ above 70 keV is compared,
so these rows verify and none validates.  The references are two independent
calculations.  L. Kissel's S-matrix anomalous scattering factors (RTAB
database; Kissel, L. (2000), *Radiat. Phys. Chem.* **59**, 185-200) come from
second-order S-matrix theory in a self-consistent atom.  GSAS-II's own
Cromer-Liberman values at 74.5 keV are printed in two listings upstream
committed.  Neither shares a cross section with the table's source, EPDL2025.
"""

from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.attenuation import _HC_EV_ANGSTROM
from rietx.crystallography.dispersion import (
    _DATA_FILES,
    _load_table,
    _read_blocks,
    dispersion,
    edge_intervals,
    edges,
    photoabsorption_barn,
    resolve,
)

JOIN = 70000.0

#: (element, keV): (f′, f″) in electrons, read at RTAB's own grid energies.
KISSEL_S_MATRIX = {
    ("O", 80): (-0.0031, 0.0002), ("O", 150): (-0.0038, 0.0000),
    ("Si", 80): (-0.0077, 0.0027), ("Si", 150): (-0.0131, 0.0007),
    ("Fe", 80): (0.0006, 0.0426), ("Fe", 100): (-0.0198, 0.0268),
    ("Fe", 150): (-0.0431, 0.0115),
    ("Sn", 80): (0.0520, 0.6238), ("Sn", 100): (-0.0153, 0.4122),
    ("Sn", 150): (-0.1315, 0.1923),
    ("La", 80): (-0.0300, 1.0271), ("La", 100): (-0.0606, 0.6890),
    ("La", 150): (-0.1782, 0.3284),
    ("Gd", 80): (-0.2706, 1.5699), ("Gd", 100): (-0.1846, 1.0681),
    ("Gd", 150): (-0.2549, 0.5212),
    ("W", 80): (-1.3670, 2.6084), ("W", 100): (-0.6492, 1.8132),
    ("W", 150): (-0.4572, 0.9133),
    ("Au", 100): (-1.1551, 2.2706), ("Au", 150): (-0.6264, 1.1664),
    ("Pb", 80): (-2.2994, 0.7887), ("Pb", 100): (-1.6714, 2.5846),
    ("Pb", 150): (-0.7585, 1.3366),
    ("U", 80): (-1.7490, 1.3252), ("U", 100): (-2.3133, 0.9064),
    ("U", 150): (-1.4857, 2.0117),
}


def _at(element: str, kev: float) -> tuple[float, float]:
    return dispersion(element, _HC_EV_ANGSTROM / (1e3 * kev))


@pytest.mark.parametrize(("element", "kev"), sorted(KISSEL_S_MATRIX))
def test_the_values_meet_an_independent_s_matrix_calculation(element, kev):
    """Measured: f′ within 0.098 e (U at 150 keV), f″ within 0.005 e.

    Most of the f′ mismatch is not from above 70 keV.  The bundled
    Cromer-Liberman value at 70 keV already sits 0.05-0.07 e above Kissel's
    for Pb and U, and the subtraction carries that constant up.
    """
    f1, f2 = _at(element, kev)
    want1, want2 = KISSEL_S_MATRIX[element, kev]
    assert f1 == pytest.approx(want1, abs=0.11)
    assert f2 == pytest.approx(want2, abs=0.01)


def test_gsas2_printed_the_same_values_at_74_5_kev():
    """GSAS-II evaluates Cromer-Liberman at run time and prints it."""
    data = Path(__file__).parent / "data" / "powderline"
    seen = {}
    for name in ("example_DRX_33", "example_LaB6"):
        lines = (data / name / "output" / "dummy.lst").read_text(
            encoding="utf-8").splitlines()
        i = next(k for k, line in enumerate(lines) if "Resonant form factors" in line)
        symbols = lines[i + 1].split()[1:]
        f1, f2 = (line.split(":")[1].split() for line in lines[i + 2:i + 4])
        seen |= {s: (float(a), float(b)) for s, a, b in zip(symbols, f1, f2)}
    assert set(seen) == {"Li", "B", "O", "Mg", "Mn", "La", "W"}
    for symbol, (f1, f2) in seen.items():
        mine = dispersion(symbol, 0.1665)
        assert mine[0] == pytest.approx(f1, abs=0.10), symbol
        assert mine[1] == pytest.approx(f2, abs=0.010), symbol


def test_f_double_prime_agrees_with_mcmaster_to_120_kev():
    """The 1969 compilation rietx bundles for attenuation, on its photoelectric column.

    Measured 3.5 % at worst.  Iron and silicon are left out: McMaster sits 11 % and
    6 % off Cromer-Liberman below 70 keV already, so the pair says nothing about the join.
    """
    from importlib import resources

    text = (resources.files("rietx.data") / "mu_McMaster.dat").read_text(encoding="utf-8")
    grids, element = {}, None
    for line in text.splitlines():
        if line.startswith("#S"):
            element = line.split()[2]
            grids[element] = []
        elif element and line.strip() and not line.startswith("#"):
            grids[element].append([float(v) for v in line.split()[:2]])
    for element in ("Sn", "La", "Gd", "W", "Pb"):
        grid = np.array(grids[element])
        for e, barn in grid[(grid[:, 0] > 74e3) & (grid[:, 0] < 119e3)]:
            if any(abs(e / edge - 1) < 0.05 for edge in edges(element)):
                continue
            wavelength = _HC_EV_ANGSTROM / e
            mine = photoabsorption_barn(dispersion(element, wavelength)[1], wavelength)
            assert mine == pytest.approx(barn, rel=0.04), (element, e)


def test_rows_to_70_kev_are_the_cromer_liberman_file():
    low = _read_blocks(_DATA_FILES[0])
    for symbol, grid in _load_table().items():
        n = len(low[symbol])
        assert np.array_equal(grid[:n], low[symbol])
        assert grid[n - 1, 0] == JOIN < grid[n, 0]
        assert grid[-1, 0] == 200000.0
        assert np.all(np.diff(grid[:, 0]) > 0)


def test_no_element_has_a_step_or_an_edge_at_the_join():
    """EPDL2025's f″ is up to 0.050 e (Cf; 0.032 U, 0.019 Pb) above
    Cromer-Liberman's at 70 keV.  The first interval takes that up, so nothing
    jumps, and f″ still falls through it, or the reader would see an edge."""
    for symbol in _load_table():
        below, above = _at(symbol, 69.9999999), _at(symbol, 70.0000001)
        assert above == pytest.approx(below, abs=1e-5), symbol
        assert not any(lo <= JOIN <= hi for lo, hi in edge_intervals(symbol)), symbol


@pytest.mark.parametrize(("element", "edge_kev"), [
    # Deslattes et al. (2003), Rev. Mod. Phys. 75, 35: experimental K edges
    ("Re", 71.676), ("Pt", 78.395), ("Au", 80.725), ("Pb", 88.005),
    ("Bi", 90.526), ("U", 115.602)])
def test_a_k_edge_above_70_kev_is_found_and_refused(element, edge_kev):
    assert edges(element)[-1] / 1e3 == pytest.approx(edge_kev, rel=1e-3)
    with pytest.raises(ValueError, match="absorption edge"):
        _at(element, edge_kev)
    below, above = _at(element, edge_kev * 0.99), _at(element, edge_kev * 1.01)
    assert above[1] > 3 * below[1]
    pair = {element: (-9.0, 2.0)}
    assert resolve([element], _HC_EV_ANGSTROM / (1e3 * edge_kev), pair) == {
        element: complex(-9.0, 2.0)}


def test_a_cif_names_the_table_the_pair_came_from():
    from rietx.crystallography.dispersion import table_source

    assert table_source("Pb2+", _HC_EV_ANGSTROM / 69e3) == "Cromer & Liberman (1981)"
    assert table_source("Pb2+", _HC_EV_ANGSTROM / 71e3) == "rietx, from EPDL2025"


def _lead_oxide(kev: float, dispersion_on: bool) -> np.ndarray:
    def held(value):
        return rx.Parameter(value=value, vary=False)

    atoms = [rx.Atom(label=s, species=s, x=held(x), y=held(0.25), z=held(z),
                     biso=held(0.5)) for s, x, z in (("Pb", 0.25, 0.765), ("O", 0.75, 0.0))]
    cell = rx.Cell(a=held(3.976), b=held(3.976), c=held(5.023),
                   alpha=held(90.0), beta=held(90.0), gamma=held(90.0))
    phase = rx.Phase(name="PbO", space_group="P 4/n m m:2", cell=cell, atoms=atoms,
                     scale=held(1.0))
    instrument = rx.Instrument.debye_scherrer(wavelength=_HC_EV_ANGSTROM / (1e3 * kev))
    if not dispersion_on:
        instrument.source.dispersion = None
    ref = rx.Refinement(rx.Structure(phases=[phase]), instrument, history=False)
    return np.asarray(ref.predict(np.linspace(1.0, 8.0, 7001)))


def test_a_lead_oxide_pattern_is_predicted_at_100_kev():
    """The call that raised until WP-1925.  The correction takes 4 to 7 %
    off each strong line there: Pb's f′ is −1.58 e on 82 electrons."""
    on, off = _lead_oxide(100.0, True), _lead_oxide(100.0, False)
    ratio = on.max() / off.max()
    assert 0.94 < ratio < 0.98


def test_a_lead_oxide_pattern_does_not_step_across_70_kev():
    below, above = (_lead_oxide(kev, True) for kev in (69.9999999, 70.0000001))
    assert np.abs(above - below).max() < 1e-6 * below.max()
