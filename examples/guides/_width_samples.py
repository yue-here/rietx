"""The patterns and structures `size_strain.py` reads, from the repository's `tests/data/`.

Provenance is in `tests/data/README.md`; none of the files is in the wheel.  The
lithium manganese oxide and its LaB6 standard come from the PowderLine examples
(BSD 3-Clause; the sample's study is doi:10.26434/chemrxiv.15003271).  The two 11-BM
scans are CuCr2O4 (Suchomel et al. 2012) from the GSAS-II tutorials, and SRM 660b LaB6
mixed into cubic BN.
"""

from pathlib import Path

import rietx as rx
from rietx.io.recipe import read_recipe

DATA = Path(__file__).resolve().parents[2] / "tests" / "data"
RAMP = DATA / "seqrefine_cucr2o4"


def beamline_pair():
    """The standard's pattern, the sample's pattern and the sample's two phases."""
    standard, sample = (read_recipe(DATA / "powderline" / f"example_{name}" / "input.json")
                        for name in ("LaB6", "DRX_33"))
    for phase in sample.structure.phases:
        for term in ("lor_size", "gauss_size", "lor_strain", "gauss_strain"):
            getattr(phase, term).value = 0.0
    return standard.pattern, sample.pattern, sample.structure


def _phase(name, space_group, cell, sites):
    p = rx.Parameter
    return rx.Phase(name=name, space_group=space_group, cell=cell, atoms=[
        rx.Atom(label=label, species=label, x=p(value=x), y=p(value=y), z=p(value=z),
                biso=p(value=biso)) for label, x, y, z, biso in sites])


def cucr2o4():
    p = rx.Parameter
    a, c = 6.0328, 7.7813
    cell = rx.Cell(a=p(value=a), b=p(value=a), c=p(value=c),
                   alpha=p(value=90), beta=p(value=90), gamma=p(value=90))
    return _phase("CuCr2O4", "I 41/a m d:2", cell, [
        ("Cu", 0, 0.75, 0.125, 0.5), ("Cr", 0, 0, 0.5, 0.3), ("O", 0, 0.0333, 0.2518, 0.5)])


def lab6_in_bn():
    lab6 = _phase("LaB6", "P m -3 m", rx.Cell.cubic(4.15689),
                  [("La", 0, 0, 0, 0.44), ("B", 0.1989, 0.5, 0.5, 0.31)])
    bn = _phase("cBN", "F -4 3 m", rx.Cell.cubic(3.6164),
                [("N", 0, 0, 0, 0.31), ("B", 0.25, 0.25, 0.25, 0.47)])
    return rx.Structure(phases=[lab6, bn])
