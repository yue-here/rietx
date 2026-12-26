"""The extinction screen does not refute the true class as the counts rise (WP-1910).

Measured on synthetic patterns drawn with uncut peak tails, as a measured pattern
has them, at the true cell and the true instrument.  The class fits used to cut
every peak where 2 % of its area was left.  Past the cut a neighbour's tail was
missing from the model, the window read as quiet, and the tail refuted the class
the pattern was made in.
"""

from __future__ import annotations

import gemmi
import numpy as np
import pytest

import rietx as rx
from rietx.indexing.fom import lattice_group

pytestmark = pytest.mark.xdist_group("extinction-counts")

#: the area each peak drops when the data are drawn: 1000 times less than the
#: screen's own finest cut, so the data's tails are not the model's
DATA_WINDOW_TOL = 1e-6


def _atom(label, species, x, y, z, biso):
    return rx.Atom(label=label, species=species, x=rx.Parameter(value=x),
                   y=rx.Parameter(value=y), z=rx.Parameter(value=z),
                   biso=rx.Parameter(value=biso))


SPECIMENS = {
    # Lewis, Schwarzenbach & Flack (1982), rounded
    "corundum": ("R -3 c:H", "trigonal", (4.7592, 4.7592, 12.9918, 90.0, 90.0, 120.0),
                 [("Al1", "Al", 0.0, 0.0, 0.3522, 0.3), ("O1", "O", 0.3063, 0.0, 0.25, 0.35)]),
    # Miyake et al. (1978), rounded, in P n m a
    "PbSO4": ("P n m a", "orthorhombic", (8.480, 5.398, 6.959, 90.0, 90.0, 90.0),
              [("Pb1", "Pb", 0.188, 0.25, 0.167, 1.2), ("S1", "S", 0.063, 0.25, 0.686, 0.6),
               ("O1", "O", 0.908, 0.25, 0.595, 1.5), ("O2", "O", 0.194, 0.25, 0.543, 1.4),
               ("O3", "O", 0.081, 0.026, 0.809, 1.2)]),
}


def _instrument():
    ins = rx.Instrument.debye_scherrer(0.7)
    ins.profile.w.value = 0.0006
    ins.profile.x.value = 0.01
    ins.background = rx.BackgroundChebyshev(
        coefficients=[rx.Parameter(value=v) for v in (100.0, -20.0, 8.0, 0.0)])
    return ins


def _screen(name, counts, seed, limits=(4.0, 44.0)):
    """The default screen of one specimen, ``counts`` net at its strongest channel."""
    from rietx.model.forward import compile_model
    from rietx.params.vector import ParameterTable

    group, system, cell, atoms = SPECIMENS[name]
    tt = np.arange(limits[0], limits[1], 0.005)
    a, b, c, alpha, beta, gamma = (rx.Parameter(value=v) for v in cell)
    structure = rx.Structure(phases=[rx.Phase(
        name=name, space_group=group, scale=rx.Parameter(value=1.0, min=0.0),
        cell=rx.Cell(a=a, b=b, c=c, alpha=alpha, beta=beta, gamma=gamma),
        atoms=[_atom(*row) for row in atoms])])
    ins = _instrument()
    blank = rx.PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())

    def curve(instrument):
        model = compile_model(structure, instrument, blank, mode="rietveld",
                              window_area_tol=DATA_WINDOW_TOL)
        table = ParameterTable(structure, instrument)
        return np.asarray(model.evaluate(table.decode(table.x0())))

    dark = ins.model_copy(deep=True)
    for coefficient in dark.background.coefficients:
        coefficient.value = 0.0
    structure.phases[0].scale.value = counts / float(curve(dark).max())
    y = np.random.default_rng(seed).poisson(curve(ins)).astype(float)
    centring = gemmi.find_spacegroup_by_name(group).centring_type()
    candidate = rx.CellCandidate(
        cell=cell, cell_esd=(1e-4,) * 6, system=system, centring=centring,
        lattice_group=lattice_group(system, centring), volume=float(np.prod(cell[:3])))
    data = rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist())
    return rx.determine_extinction_symbol(data, candidate, ins)


def _class_of(screen, group):
    wanted = gemmi.SpaceGroup(group).xhm()
    return next(c for c in screen.candidates
                if wanted in [gemmi.SpaceGroup(g).xhm() for g in c.space_groups])


def test_a_million_counts_do_not_refute_the_true_class():
    """Corundum at 10⁶ counts named ``R - - -``, which excludes R -3 c: the true
    class was refuted by its own lines' tails past the 2 % cut, at a GoF of 2.48."""
    screen = _screen("corundum", 1e6, seed=1)
    true = _class_of(screen, "R -3 c:H")
    assert not true.refuted, true.refuted_reason
    assert true.gof < 1.1, true.gof
    best = screen.best_or_none()
    assert best is None or best is true, best.symbol
    # its filled windows hold no line, and the class that forbids nothing has none
    assert abs(true.filled_residual_sigma) < 5.0
    free = next(c for c in screen.candidates if c.n_absent == 0)
    assert free.screened and free.filled_residual_sigma is None


@pytest.mark.slow
def test_pbso4_at_a_hundred_thousand_counts_is_never_a_wrong_class():
    """PbSO₄ at 10⁵ counts named ``P c - a``, which forbids (0 1 1), a line seen at
    598 σ, and refuted the true class at (1 1 0) over a model of 0.0.  The class
    stands now, and too few of its absences are testable to name it."""
    screen = _screen("PbSO4", 1e5, seed=4)
    true = _class_of(screen, "P n m a")
    assert not true.refuted, true.refuted_reason
    assert true.gof < 1.1, true.gof
    best = screen.best_or_none()
    assert best is None or best is true, best.symbol
    # (0 1 1) lies in a window a neighbour's tail fills, so it refutes no class
    # that forbids it.  The number says it is there, and says so of no other
    hidden = _class_of(screen, "P c m a")
    assert hidden.filled_residual_sigma > 100.0 and not hidden.refuted
    assert true.filled_residual_sigma < 5.0
