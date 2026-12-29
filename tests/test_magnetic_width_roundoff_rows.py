"""Issue #1831: a row the parent forbids is in neither set of the width statistic.

``_classified_reflections`` sorts a magnetic phase's reflections into
magnetic-only and nuclear-only rows by the magnetic fraction of |F|².  A k ≠ 0
child states its nuclear atoms in a larger cell, so its reflection list holds
rows whose nuclear and magnetic structure factors both cancel.  Each term then
comes out at round-off, ~1e-30 of the strongest, and the fraction is the ratio
of two round-offs.  ``MAGNETIC_WIDTH_UNMODELLED`` read bare background under
such rows as magnetic lines.

Which rows are forbidden is taken from the parent, never from |F|²: with a
propagation vector k of order two, a child row is nuclear where it is a parent
row H, magnetic where it is H ± k, and forbidden otherwise.
"""

from __future__ import annotations

from fractions import Fraction

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.magnetic.isotropy import candidates
from rietx.crystallography.magnetic.operators import MagneticGroup, parse_transform
from rietx.crystallography.magnetic.supercell import magnetic_supercell
from rietx.model.forward import compile_model
from rietx.params.vector import ParameterTable
from rietx.report.magnetic import _classified_reflections, _magnetic_fraction
from rietx.report.schemas import MAGNETIC_WIDTH_ROUNDOFF_F2
from rietx.schemas.structure import Atom, Cell, Parameter, Phase

HALF = Fraction(1, 2)
#: The issue's own statement of the first case: P_S-1 in the 2a x 2b x c cell,
#: twice the primitive child, so its list also holds rows no H or H ± k reaches.
STATED = {"P2_1/n (1/2 1/2 0)": (
    "2a,2b,c;0,0,0",
    MagneticGroup.from_xyz(
        ["x,y,z,+1", "-x,-y,-z,+1"],
        ["x,y,z,+1", "x+1/2,y+1/2,z,+1", "x+1/2,y,z,-1", "x,y+1/2,z,-1"]))}
#: parent group, cell, atoms (Mn first, the magnetic site), k.  Cells and
#: coordinates are typed here, generic, not published structures.
PARENTS = {
    "P2_1/n (1/2 1/2 0)": (
        "P 1 21/n 1", (5.2, 5.5, 7.8, 90.0, 91.5, 90.0),
        [("Mn", (0.0, 0.0, 0.0)), ("Re", (0.5, 0.0, 0.5)),
         ("O", (0.31, 0.27, 0.06)), ("O", (0.22, 0.80, 0.04))], (HALF, HALF, 0)),
    "P2_1/n general (1/2 1/2 0)": (
        "P 1 21/n 1", (5.2, 5.5, 7.8, 90.0, 91.5, 90.0),
        [("Mn", (0.02, 0.95, 0.25)), ("Re", (0.5, 0.0, 0.5)),
         ("O", (0.31, 0.27, 0.06)), ("O", (0.22, 0.80, 0.04))], (HALF, HALF, 0)),
    "Pbcm (1/2 0 0)": (
        "P b c m", (5.1, 5.9, 7.2, 90.0, 90.0, 90.0),
        [("Mn", (0.24, 0.1, 0.25)), ("O", (0.6, 0.4, 0.05))], (HALF, 0, 0)),
    "Cmcm (0 0 1/2)": (
        "C m c m", (3.9, 9.7, 7.3, 90.0, 90.0, 90.0),
        [("Mn", (0.0, 0.1, 0.25)), ("O", (0.0, 0.4, 0.05))], (0, 0, HALF)),
    "P4/mmm (0 0 1/2)": (
        "P 4/m m m", (4.0, 4.0, 4.2, 90.0, 90.0, 90.0),
        [("Mn", (0.0, 0.0, 0.0)), ("O", (0.5, 0.5, 0.2813))], (0, 0, HALF)),
}


def _states(name):
    """``(label, k, transform, model, values)`` for each child of the case: every
    verified candidate, and the statement in :data:`STATED`."""
    group, cell, atoms, k = PARENTS[name]

    def p(v):
        return Parameter(value=float(v))

    # one Biso on every atom, the issue's tied case
    parent = Phase(
        name="parent", space_group=group,
        cell=Cell(**{n: p(v) for n, v in zip(
            ("a", "b", "c", "alpha", "beta", "gamma"), cell, strict=True)}),
        atoms=[Atom(label=f"{el}{i}", species=el, x=p(x), y=p(y), z=p(z), biso=p(0.5))
               for i, (el, (x, y, z)) in enumerate(atoms)])
    ins = rx.Instrument.constant_wavelength_neutron(1.54, fwhm_deg=0.35)
    tt = np.arange(5.0, 140.0, 0.05)
    data = rx.PatternData(two_theta=tt.tolist(), intensity=np.ones_like(tt).tolist())
    ways = [(c.bns_number, {"candidate": c})
            for c in candidates(group, atoms[0][1], k).verified_only()]
    if name in STATED:
        transform, stated = STATED[name]
        ways.append((transform, {"group": stated, "transform": transform, "k": k}))
    for label, how in ways:
        child = magnetic_supercell(parent, **how, magnetic_species=["Mn0"],
                                   ion={"Mn0": "Mn3+"}, magnitude=3.0,
                                   nuclear_group="magnetic")
        structure = rx.Structure(phases=[child.phase])
        table = ParameterTable(structure, ins)
        model = compile_model(structure, ins, data, mode="rietveld")
        yield label, k, child.transform, model, table.decode(table.x0())


def _parent_class(index, transform: str, k) -> np.ndarray:
    """``"N"``, ``"M"`` or ``""`` per child row: at a parent row H, at H ± k, or
    at neither.  h_child = Pᵀ·h_parent, so h_parent = h_child·P⁻¹."""
    basis, _shift = parse_transform(transform)
    P = np.array([[float(v) for v in row] for row in basis])
    parent = np.asarray(index, dtype=np.float64) @ np.linalg.inv(P)

    def whole(h):
        return np.all(np.abs(h - np.rint(h)) < 1e-6, axis=1)

    shift = np.array([float(x) for x in k])
    return np.where(whole(parent), "N", np.where(whole(parent - shift), "M", ""))


@pytest.mark.parametrize("name", list(PARENTS))
def test_a_row_the_parent_forbids_enters_neither_set(name):
    children = forbidden = 0
    for label, k, transform, model, values in _states(name):
        kind = _parent_class(model.phases[0].reflections.index, transform, k)
        ((_ip, mag, nuc, _pos, _fwhm),) = _classified_reflections(model, values)
        assert len(mag) and len(nuc), label
        assert set(kind[mag]) == {"M"}, label
        assert set(kind[nuc]) == {"N"}, label
        children += 1
        forbidden += int(np.sum(kind == ""))
    assert children
    if name in STATED:
        assert forbidden > 100       # the case has such rows to keep out


def test_a_row_with_neither_part_has_no_magnetic_fraction():
    """Its two round-offs put it on the nuclear tick row, the magnetic one or
    neither, by the last digit of a start value (WP-2018)."""
    seen = 0
    for name in PARENTS:
        for label, _k, _transform, model, values in _states(name):
            f_nuc, f_mag, frac = _magnetic_fraction(model, values, 0)
            total = f_nuc + f_mag
            empty = (total > 0.0) & (total < 1e-20 * total.max())
            empty &= ~np.asarray(model.phases[0].nuclear_absent)
            seen += int(np.sum(empty))
            assert not frac[empty].any(), label
    assert seen > 100


def test_the_floor_sits_in_a_gap_of_twenty_decades():
    """What makes the floor numerical: no row of a child built exactly lies near
    it, so any value in the gap classifies every row the same way.  A child read
    from rounded coordinates has no such gap (Mike on #1075, 2026-12-23)."""
    noise, real = 0.0, np.inf
    for name in PARENTS:
        for _label, _k, _transform, model, values in _states(name):
            for f2 in _magnetic_fraction(model, values, 0)[:2]:
                rel = f2 / f2.max()
                noise = max(noise, rel[rel < MAGNETIC_WIDTH_ROUNDOFF_F2].max(initial=0.0))
                real = min(real, rel[rel >= MAGNETIC_WIDTH_ROUNDOFF_F2].min())
    print(f"round-off up to {noise:.1e}, real from {real:.1e}")
    assert noise < 1e-28 and real > 1e-8
