"""Sample 2 of the IUCr quantitative-analysis round robin, for `qpa.py`.

Corundum, zincite, fluorite and brucite, weighed at 21.27, 19.94, 22.53 and
36.26 wt% (Madsen et al. 2001; Scarlett et al. 2002).  Brucite cleaves into
plates parallel to (001), which is why the organisers chose it.  The pattern is
`tests/data/qarr/cpd-2.prn` in the repository, not in the wheel.
"""

from pathlib import Path

import rietx as rx

WEIGHED = (21.27, 19.94, 22.53, 36.26)
PATTERN = Path(__file__).resolve().parents[2] / "tests" / "data" / "qarr" / "cpd-2.prn"


def _phase(name, space_group, cell, sites):
    a, c, gamma = cell
    return rx.Phase(
        name=name, space_group=space_group,
        cell=rx.Cell(a=rx.Parameter(value=a), b=rx.Parameter(value=a), c=rx.Parameter(value=c),
                     alpha=rx.Parameter(value=90), beta=rx.Parameter(value=90),
                     gamma=rx.Parameter(value=gamma)),
        atoms=[rx.Atom(label=label, species=species, x=rx.Parameter(value=x), y=rx.Parameter(value=y),
                       z=rx.Parameter(value=z), biso=rx.Parameter(value=biso))
               for label, species, x, y, z, biso in sites])


def sample_2():
    """The pattern, the four phases and the diffractometer."""
    structure = rx.Structure(phases=[
        # Lewis, Schwarzenbach & Flack (1982), Acta Cryst. A38, 733
        _phase("corundum", "R -3 c", (4.7593, 12.9917, 120),
               [("Al", "Al", 0, 0, 0.35216, 0.30), ("O", "O", 0.30624, 0, 0.25, 0.30)]),
        # Kihara & Donnay (1985), Can. Mineral. 23, 647
        _phase("zincite", "P 63 m c", (3.2499, 5.2066, 120),
               [("Zn", "Zn", 1 / 3, 2 / 3, 0, 0.55), ("O", "O", 1 / 3, 2 / 3, 0.3826, 0.55)]),
        _phase("fluorite", "F m -3 m", (5.4631, 5.4631, 90),
               [("Ca", "Ca", 0, 0, 0, 0.55), ("F", "F", 0.25, 0.25, 0.25, 0.75)]),
        # Zigan & Rothbauer (1967), Z. Kristallogr. 125, 425
        _phase("brucite", "P -3 m 1", (3.142, 4.766, 120),
               [("Mg", "Mg", 0, 0, 0, 0.70), ("O", "O", 1 / 3, 2 / 3, 0.2216, 0.90),
                ("H", "H", 1 / 3, 2 / 3, 0.4303, 2.5)])])
    # P 63 m c has no fixed origin along c, so zincite's Zn sets it; hydrogen
    # scatters too little of the X-rays to place.
    for parameter in (structure.phases[1].atoms[0].z, structure.phases[3].atoms[2].z,
                      structure.phases[3].atoms[2].biso):
        parameter.vary = False
    data = rx.read_pattern(PATTERN)
    instrument = rx.Instrument.bragg_brentano(radiation="CuKa", goniometer_radius_mm=173.0,
                                              monochromator_two_theta=26.6)
    instrument.background = rx.auto_background(data, kind="chebyshev").background
    return data, structure, instrument
