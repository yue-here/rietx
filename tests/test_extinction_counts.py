"""The extinction screen does not get worse with more counts (WP-1910).

Two faults, both met on synthetic patterns drawn with uncut peak tails, as a
measured pattern has them, at the true cell and the true instrument:

- the class's fit cut every peak where 2 % of its area was left, so past the cut
  a neighbour's tail was missing from the model, the window read as quiet, and
  the tail refuted the **true** class;
- a window the model did fill was not read at all, so a class forbidding a line
  seen at hundreds of σ kept its place, and the screen could name it.
"""

from __future__ import annotations

from types import SimpleNamespace

import gemmi
import numpy as np
import pytest

import rietx as rx
from rietx.indexing.extinction import _carries_intensity, _model_is_quiet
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


@pytest.mark.slow
def test_a_class_forbidding_a_strong_line_is_refuted():
    """PbSO₄ at 10⁵ counts named ``P c - a``, which forbids (0 1 1), seen at 598 σ
    in a window its neighbour's tail filled to 7 σ, and refuted the true class."""
    screen = _screen("PbSO4", 1e5, seed=4)
    true = _class_of(screen, "P n m a")
    assert not true.refuted, true.refuted_reason
    wrong = next(c for c in screen.candidates if c.symbol == "P c - a")
    assert wrong.refuted and (0, 1, 1) in [tuple(h) for h in wrong.forbidden_hkl]
    assert (0, 1, 1) not in [tuple(h) for h in wrong.tested_hkl]
    best = screen.best_or_none()
    assert best is None or best is true, best.symbol


def _window(line_counts, tail_error):
    """A forbidden position on the flank of a line: the data hold that line's
    tail times ``1 + tail_error``, plus ``line_counts`` of the forbidden line."""
    tt = np.arange(9.0, 11.0, 0.005)
    tail = 4000.0 / (1.0 + ((tt - 10.0) / 0.04) ** 2)
    line = np.exp(-4.0 * np.log(2.0) * ((tt - 9.7) / 0.05) ** 2)
    line *= line_counts / line.sum()
    background = np.full_like(tt, 100.0)
    result = SimpleNamespace(
        axis="two_theta", two_theta=tt, tof=None, y_background=background,
        y_calc=background + tail,
        y_obs=background + (1.0 + tail_error) * tail + line,
        sigma=np.sqrt(background + tail))
    position, fwhm = np.array([9.7]), np.array([0.05])
    quiet = _model_is_quiet(tt, result.y_calc, background, result.sigma,
                            position, fwhm, k_sigma=3.0)
    return bool(quiet[0]), bool(_carries_intensity(
        result, position, fwhm, quiet=quiet, filled=~quiet, k_sigma=3.0)[0])


def test_a_filled_window_refutes_only_past_its_tails_total_failure():
    """The tail here is well over 3 σ, so the window earns no class a testable
    absence.  A tail twice as high as calculated does not refute (WP-1077).  A
    line past that does."""
    assert _window(0.0, 0.0) == (False, False)
    assert _window(0.0, 1.0) == (False, False)
    assert _window(20000.0, 0.0) == (False, True)
    assert _window(20000.0, 1.0) == (False, True)
