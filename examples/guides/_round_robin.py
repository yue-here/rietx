"""The four phases of the IUCr round robin's sample 2, and its scans.

Sample 2 is a mixture weighed by the organisers of the Commission on Powder
Diffraction's quantitative phase analysis round robin (Madsen et al. 2001,
Scarlett et al. 2002).  Brucite cleaves into plates parallel to (001), which is
why the organisers chose it.  The scans are in the repository's
`tests/data/qarr/` (provenance in `tests/data/README.md`) and are not in the wheel.

Structures: corundum, Lewis et al. (1982) Acta Cryst. A38, 733; zincite, Kihara &
Donnay (1985) Can. Mineral. 23, 647; brucite, Zigan & Rothbauer (1967)
Z. Kristallogr. 125, 425; zircon, Hazen & Finger (1979) Am. Mineral. 64, 196.
"""

from pathlib import Path

import rietx as rx

QARR = Path(__file__).resolve().parents[2] / "tests" / "data" / "qarr"
WEIGHED = {"corundum": 21.27, "zincite": 19.94, "fluorite": 22.53, "brucite": 36.26}  # wt %


def _phase(name, space_group, a, c, sites, gamma=120):
    p = rx.Parameter
    cell = (rx.Cell.cubic(a) if c is None else
            rx.Cell(a=p(value=a), b=p(value=a), c=p(value=c),
                    alpha=p(value=90), beta=p(value=90), gamma=p(value=gamma)))
    return rx.Phase(name=name, space_group=space_group, cell=cell, atoms=[
        rx.Atom(label=element, species=element, x=p(value=x), y=p(value=y), z=p(value=z),
                biso=p(value=biso)) for element, x, y, z, biso in sites])


def brucite():
    return _phase("brucite", "P -3 m 1", 3.142, 4.766, [
        ("Mg", 0, 0, 0, 0.7), ("O", 1 / 3, 2 / 3, 0.2216, 0.9), ("H", 1 / 3, 2 / 3, 0.4303, 2.5)])


def zincite():
    return _phase("zincite", "P 63 m c", 3.2499, 5.2066,
                  [("Zn", 1 / 3, 2 / 3, 0, 0.55), ("O", 1 / 3, 2 / 3, 0.3826, 0.55)])


def zircon():
    """A single-phase scan of the same round robin, not in sample 2."""
    return _phase("zircon", "I 41/a m d:2", 6.6042, 5.9796, [
        ("Zr", 0, 0.75, 0.125, 0.35), ("Si", 0, 0.25, 0.375, 0.35),
        ("O", 0, 0.0660, 0.1951, 0.55)], gamma=90)


def sample2():
    return [
        _phase("corundum", "R -3 c:H", 4.7593, 12.9917,
               [("Al", 0, 0, 0.35216, 0.3), ("O", 0.30624, 0, 0.25, 0.3)]),
        zincite(),
        _phase("fluorite", "F m -3 m", 5.4631, None,
               [("Ca", 0, 0, 0, 0.55), ("F", 0.25, 0.25, 0.25, 0.75)]),
        brucite()]


def sample2_setup():
    """Sample 2's scan, its four phases and the diffractometer, for `qpa.py`."""
    structure = rx.Structure(phases=sample2())
    # P 63 m c has no fixed origin along c, so zincite's Zn sets it; hydrogen
    # scatters too little of the X-rays to place.
    for parameter in (structure.phases[1].atoms[0].z, structure.phases[3].atoms[2].z,
                      structure.phases[3].atoms[2].biso):
        parameter.vary = False
    data = rx.read_pattern(QARR / "cpd-2.prn")
    instrument = rx.Instrument.bragg_brentano(radiation="CuKa", goniometer_radius_mm=173.0,
                                              monochromator_two_theta=26.6)
    instrument.background = rx.auto_background(data, kind="chebyshev").background
    return data, structure, instrument
