"""One reading of a stated parent cell: ``metric.read_stated_cell`` and its three doors.

A parent group's stated cell is read one way: inside the parameter table's band
(``SYMMETRY_LENGTH_RTOL`` on a tied length, ``SYMMETRY_ANGLE_TOL_DEG`` on a
fixed or tied angle) the group's metric is imposed and the move recorded, and
past it the cell is refused.  A group named by a symbol has its ties and fixed
angles imposed, as its parameter table reads it; a group stated by an operation
list has the Reynolds average over its rotations imposed.  The doors are
``isotropy.candidates(cell=)``, ``isotropy.distortion_candidates`` (the parent
phase's cell) and ``isotropy.structure_factors``, which every absence count
passes through and which refuses a lattice the candidate's operations break.

Before: ``candidates(cell=L)`` used ``L`` unchecked, so a P n m a lattice with
γ = 90° − 1e-8 rad gave 186 absences where the group gives 204, and a
P 6₃/m m c lattice with a = 3, c = 30 Å typed to nine decimals gave 754 for
774, with no word; ``reflections(L)`` reached the same counts by a second door.
"""

from __future__ import annotations

import math

import gemmi
import numpy as np
import pytest

from rietx.crystallography import metric as M
from rietx.crystallography.magnetic import isotropy as I
from rietx.crystallography.symmetry import (
    SYMMETRY_ANGLE_TOL_DEG,
    SYMMETRY_LENGTH_RTOL,
    OperatorGroup,
)

NAMES = ("a", "b", "c", "alpha", "beta", "gamma")


def metric(cell) -> np.ndarray:
    """The direct metric of (a, b, c, α, β, γ), written here so no oracle is the code under test."""
    a, b, c, al, be, ga = cell
    ca, cb, cg = (math.cos(math.radians(v)) for v in (al, be, ga))
    return np.array([[a * a, a * b * cg, a * c * cb], [a * b * cg, b * b, b * c * ca],
                     [a * c * cb, b * c * ca, c * c]])


def drift(g, group) -> float:
    """max |RᵀGR − G|_ij / √(G_ii·G_jj) over ``group``'s rotations, written here for the same reason."""
    sg = group if isinstance(group, gemmi.SpaceGroup) else gemmi.SpaceGroup(group)
    d = np.sqrt(np.diag(g))
    rots = {tuple(np.ravel(np.array(op.rot) // op.DEN)) for op in sg.operations()}
    return max(float(np.max(np.abs(r.T @ g @ r - g) / np.outer(d, d)))
               for r in (np.array(t, dtype=float).reshape(3, 3) for t in rots))


def lattice(*cell) -> np.ndarray:
    """A row-vector lattice with the given (a, b, c, α, β, γ), Å and degrees."""
    return np.linalg.cholesky(metric(cell))


def listed(symbol: str) -> OperatorGroup:
    """The same group as ``symbol``, stated by its operation list in the same axes."""
    ops = tuple(op.triplet() for op in gemmi.SpaceGroup(symbol).operations())
    return OperatorGroup(label=f"{symbol} as a list", xyz=ops)


def moved(cell, name: str, drift: float) -> tuple[float, ...]:
    """``cell`` with one parameter moved: a length by a relative drift, an angle in degrees."""
    out = list(cell)
    i = NAMES.index(name)
    out[i] = out[i] * (1.0 + drift) if i < 3 else out[i] + drift
    return tuple(out)


def absences(group, site, lat, d_min: float = 1.5) -> int:
    cs = I.candidates(group, site, (0, 0, 0), cell=lat, identify_groups=False)
    refl = I.reflections(cs.lattice, d_min)
    return sum(I.systematic_absences(c, refl).total for c in cs.candidates)


HEX = (3.0, 3.0, 30.0, 90.0, 90.0, 120.0)
PNMA = (5.0, 6.0, 7.0, 90.0, 90.0, 90.0)
PNMA_SITE = (0.11, 0.25, 0.37)
HEX_SITE = (0.17, 0.34, 0.25)


# -- the tie path is bit-identical on an exact cell and idempotent ------------------------

@pytest.mark.parametrize("group", ["P 63/m m c", listed("P 63/m m c")], ids=["symbol", "list"])
def test_an_exact_cell_is_kept_bit_for_bit_and_a_second_reading_moves_nothing(group):
    exact = I.compatible_cell(gemmi.SpaceGroup("P 63/m m c"))
    got, reading = I._read_stated_lattice(I._irreps._resolve(group), exact)
    assert reading.how == "unchanged" and not reading.moved
    assert np.array_equal(got, exact)
    # inside the band the metric is imposed once; reading the result again moves nothing
    first, reading = I._read_stated_lattice(I._irreps._resolve(group), lattice(*moved(HEX, "b", 5e-6)))
    assert reading.moved
    again, second = I._read_stated_lattice(I._irreps._resolve(group), first)
    assert second.how == "unchanged" and np.array_equal(again, first)


# -- the read metric is the group's to round-off; the stated one was not -----------------

@pytest.mark.parametrize("symbol, name, amount", [("P 63/m m c", "b", 5e-6),
                                                 ("P 63/m m c", "gamma", 5e-4),
                                                 ("P m -3 m", "c", 5e-6)])
def test_the_read_metric_is_invariant_and_the_stated_one_is_not(symbol, name, amount):
    cell = HEX if symbol.startswith("P 6") else (5.0, 5.0, 5.0, 90.0, 90.0, 90.0)
    stated = metric(moved(cell, name, amount))
    rots = M.rotations_of(gemmi.SpaceGroup(symbol))
    assert drift(stated, symbol) > 1e-10                                 # positive arm
    for group in (gemmi.SpaceGroup(symbol), listed(symbol)):
        read, reading = M.read_stated_cell(group, moved(cell, name, amount), where="cell=")
        assert reading.how in ("ties", "projection")
        assert M.metric_drift(read, rots) <= M.METRIC_ROUNDOFF / 10


# -- the reported size is the move ----------------------------------------------------

def test_the_reported_move_is_the_move():
    """b = a(1 + 5e-6) under P 4/m m m: the symbol moves b alone; the list moves both."""
    cell = (5.0, 5.0 * (1 + 5e-6), 7.0, 90.0, 90.0, 90.0)
    _, tie = M.read_stated_cell(gemmi.SpaceGroup("P 4/m m m"), cell, where="cell=")
    assert tie.how == "ties" and tie.read == (5.0, 5.0, 7.0, 90.0, 90.0, 90.0)
    assert tie.moves["b"] == pytest.approx(-5e-6 / (1 + 5e-6), rel=1e-9)
    assert {n: v for n, v in tie.moves.items() if n != "b"} == dict.fromkeys(
        ("a", "c", "alpha", "beta", "gamma"), 0.0)
    assert "b -5e-06" in str(tie)
    read, proj = M.read_stated_cell(listed("P 4/m m m"), cell, where="cell=")
    assert proj.how == "projection"
    lengths = np.sqrt(np.diag(read))
    assert proj.moves["a"] == pytest.approx(lengths[0] / 5.0 - 1, abs=1e-15)
    assert proj.moves["a"] == pytest.approx(2.5e-6, rel=1e-5)           # half the drift each
    assert proj.moves["b"] == pytest.approx(-2.5e-6, rel=1e-5)


# -- a symbol and its own operation list are accepted and refused alike -----------------

FAMILIES = {
    "P 63/m m c": (HEX, HEX_SITE, ("b", "gamma", "alpha")),
    "P m -3 m": ((5.0, 5.0, 5.0, 90.0, 90.0, 90.0), (0.21, 0.0, 0.0), ("b", "c", "gamma")),
    "R -3 m:R": ((5.0, 5.0, 5.0, 70.0, 70.0, 70.0), (0.1, 0.1, 0.1), ("c", "gamma", "beta")),
}
# half, one and a half and five times the band: both sides of it, and the 1.5 the per-parameter
# projection would halve
DRIFTS = {"length": tuple(f * SYMMETRY_LENGTH_RTOL for f in (0.5, 1.5, 5.0)),
          "angle": tuple(f * SYMMETRY_ANGLE_TOL_DEG for f in (0.5, 1.5))}


def _accepts(group, cell) -> bool:
    try:
        M.read_stated_cell(group, cell, where="cell=")
    except ValueError:
        return False
    return True


@pytest.mark.parametrize("symbol", list(FAMILIES))
def test_a_symbol_and_its_own_operation_list_accept_and_refuse_alike(symbol):
    cell, _, names = FAMILIES[symbol]
    symbolic, operations = gemmi.SpaceGroup(symbol), listed(symbol)
    seen = set()
    for name in names:
        for amount in DRIFTS["length" if NAMES.index(name) < 3 else "angle"]:
            c = moved(cell, name, amount)
            verdict = _accepts(symbolic, c)
            assert _accepts(operations, c) == verdict, (name, amount)
            seen.add(verdict)
    assert seen == {True, False}                     # both sides of the band were reached


@pytest.mark.parametrize("symbol, name, amount", [("P 63/m m c", "b", 5e-6),
                                                 ("P 63/m m c", "gamma", 5e-4),
                                                 ("P m -3 m", "c", 5e-6),
                                                 ("R -3 m:R", "gamma", 5e-4)])
def test_a_symbol_and_its_own_list_give_one_count(symbol, name, amount):
    cell, site, _ = FAMILIES[symbol]
    exact = absences(symbol, site, lattice(*cell), d_min=2.0)
    c = lattice(*moved(cell, name, amount))
    assert absences(symbol, site, c, d_min=2.0) == exact
    assert absences(listed(symbol), site, c, d_min=2.0) == exact


def test_a_band_read_on_the_projections_own_moves_would_accept_what_the_symbol_refuses():
    """Positive arm of the test above: why the list is not judged by how far its projection moves.

    At b = a(1 + 1.5e-5) the hexagonal symbol refuses, and the Reynolds average
    moves a and b by 7.5e-6 each, inside the band: a band on those moves would
    accept one lattice through its list and refuse it through its symbol.
    """
    c = moved(HEX, "b", 1.5 * SYMMETRY_LENGTH_RTOL)
    with pytest.raises(ValueError, match="ties cell.b to a"):
        M.read_stated_cell(gemmi.SpaceGroup("P 63/m m c"), c, where="cell=")
    g = metric(c)
    rots = M.rotations_of(gemmi.SpaceGroup("P 63/m m c"))
    proj = sum(r.T @ g @ r for r in rots) / len(rots)
    per_parameter = np.abs(np.sqrt(np.diag(proj)) / np.sqrt(np.diag(g)) - 1)
    assert per_parameter.max() < SYMMETRY_LENGTH_RTOL
    with pytest.raises(ValueError, match="ties cell.b to a"):
        M.read_stated_cell(listed("P 63/m m c"), c, where="cell=")


# -- the list's reading does not depend on how the lattice is described ------------------

def test_the_list_reading_follows_the_groups_own_redescription():
    """A 2-fold of the hexagonal group (a ↔ b, c → −c) applied first or after: one cell.

    The tie reading builds b from a, so it is not: on b = a(1 + 2δ) the two
    orders land 2δ apart (positive arm).
    """
    q = np.array([[0, 1, 0], [1, 0, 0], [0, 0, -1]], dtype=np.float64)
    stated = lattice(*moved(HEX, "b", 4e-6))
    for group, covariant in ((listed("P 63/m m c"), True), (gemmi.SpaceGroup("P 63/m m c"), False)):
        first, _ = I._read_stated_lattice(group, q @ stated)
        then, _ = I._read_stated_lattice(group, stated)
        gap = np.max(np.abs(first @ first.T - q @ (then @ then.T) @ q.T)) / 9.0
        if covariant:
            assert gap < 1e-14
        else:
            assert gap == pytest.approx(8e-6, rel=1e-3)


# -- the door every count passes through ------------------------------------------

def test_a_reflection_list_off_its_groups_metric_is_refused_and_cell_is_read():
    """P n m a, γ = 90° − 1e-8 rad; 186 absences for 204 on main, by either door."""
    eps = 1e-8
    cs = I.candidates("P n m a", PNMA_SITE, (0, 0, 0))
    off = np.array(I.compatible_cell(cs.space_group))
    b = np.linalg.norm(off[1])
    off[1] = b * np.array([np.sin(eps), np.cos(eps), 0.0])
    with pytest.raises(ValueError, match=r"not invariant under the operations of .*cell="):
        I.systematic_absences(cs.candidates[0], I.reflections(I.magnetic_lattice(cs.cell, off), 1.5))
    turn = np.array([[0.6, -0.8, 0.0], [0.8, 0.6, 0.0], [0.0, 0.0, 1.0]])   # a rotation about z
    stated = off @ turn.T
    read = I.candidates("P n m a", PNMA_SITE, (0, 0, 0), cell=stated)
    assert read.cell_reading.how == "ties"
    assert read.cell_reading.moves["gamma"] == pytest.approx(math.degrees(eps), rel=1e-6)
    assert "cell=: the stated cell was read" in str(read)
    refl = I.reflections(read.lattice, 1.5)
    assert sum(I.systematic_absences(c, refl).total for c in read.candidates) == 204
    # the caller's orientation is kept: each axis moves by the drift, not into another frame
    assert np.allclose(read.lattice, I.magnetic_lattice(read.cell, stated), atol=1e-6)


def test_a_long_hexagonal_cell_typed_to_nine_decimals_reads_its_groups_count():
    """a = 3, c = 30 Å, the lattice typed to nine decimals: 774, as exact (754 on main).

    The list arm is counted at d_min 1.49 Å: at 1.5 the 0 0 20 shell sits exactly
    on d_min, and the two readings, which differ by at most the drift (here
    1e-10 relative in c), put it on either side of the cut.  Both metrics are the
    group's to round-off; only the cut, not the symmetry, tells them apart.
    """
    typed = np.round(lattice(*HEX), 9)
    exact = absences("P 63/m m c", HEX_SITE, lattice(*HEX))
    assert exact == 774
    assert absences("P 63/m m c", HEX_SITE, typed) == 774
    off_the_cut = absences("P 63/m m c", HEX_SITE, lattice(*HEX), d_min=1.49)
    assert absences(listed("P 63/m m c"), HEX_SITE, typed, d_min=1.49) == off_the_cut


@pytest.mark.parametrize("factor, refused", [(0.0, False), (0.1, False), (0.5, False),
                                             (2.0, True), (100.0, True)])
def test_a_fixed_angle_is_imposed_inside_the_band_and_refused_past_it(factor, refused):
    deg = factor * SYMMETRY_ANGLE_TOL_DEG
    cell = lattice(*moved(PNMA, "gamma", -deg))
    if refused:
        with pytest.raises(ValueError, match=r"candidates\(cell=\).*fixes gamma at 90"):
            I.candidates("P n m a", PNMA_SITE, (0, 0, 0), cell=cell)
        return
    cs = I.candidates("P n m a", PNMA_SITE, (0, 0, 0), cell=cell)
    assert cs.cell_reading.moves["gamma"] == pytest.approx(deg, abs=1e-12)
    assert M.metric_drift(cs.lattice @ cs.lattice.T, M.rotations_of(gemmi.SpaceGroup("P n m a"))) \
        <= M.METRIC_ROUNDOFF


def test_a_placeholder_of_another_crystal_system_is_refused_naming_cell():
    """The likeliest misuse, which this suite itself made: diag(5, 6, 7) under P 4 c c."""
    with pytest.raises(ValueError, match=r"candidates\(cell=\).*ties cell.b to a.*omit cell="):
        I.candidates("P 4 c c", (0.11, 0.13, 0.17), (0, 0, 0.5), cell=np.diag([5.0, 6.0, 7.0]))


def test_an_operation_list_in_untabulated_axes_is_read_on_its_operations():
    """Cubic operations in the basis (b + c, a + c, a + b): no tabulated setting, no symbol to agree with.

    Its band is stated on its operations, with the table's two constants: a
    length against its images, an angle against the projected cell's.
    """
    p = np.array([[0, 1, 1], [1, 0, 1], [1, 1, 0]])           # columns: b + c, a + c, a + b
    pinv = np.linalg.inv(p)
    xyz = []
    for op in gemmi.SpaceGroup("P m -3 m").operations():
        r = np.rint(pinv @ (np.array(op.rot) / op.DEN) @ p).astype(int)
        assert np.abs(r).max() == 1
        xyz.append(",".join("".join(f"{'+' if v > 0 else '-'}{abs(v) if abs(v) != 1 else ''}{x}"
                                    for v, x in zip(row, "xyz") if v).lstrip("+")
                            for row in r))
    group = OperatorGroup(label="Pm-3m in (a, a+b, c)", xyz=tuple(xyz))
    from rietx.crystallography.symmetry import _closest_type
    assert _closest_type(group.xyz) is None
    cubic = lattice(4.0, 4.0, 4.0, 90.0, 90.0, 90.0)
    new = p.T @ cubic                                           # rows b + c, a + c, a + b
    rots = M.rotations_of(group)
    assert M.metric_drift(new @ new.T, rots) < 1e-15
    nudged = new.copy()
    nudged[2] *= 1 + 0.5 * SYMMETRY_LENGTH_RTOL
    read, reading = M.read_stated_cell(group, M._cell_of(nudged @ nudged.T), where="cell=")
    assert reading.how == "projection" and M.metric_drift(read, rots) <= M.METRIC_ROUNDOFF
    nudged[2] = new[2] * (1 + 5 * SYMMETRY_LENGTH_RTOL)
    with pytest.raises(ValueError, match=f"off by .* relative, {SYMMETRY_LENGTH_RTOL:g} allowed"):
        M.read_stated_cell(group, M._cell_of(nudged @ nudged.T), where="cell=")


# -- METRIC_ROUNDOFF: above what rietx's own lattices carry, below what moves a count ----------

def test_the_round_off_bound_clears_rietxs_lattices_and_no_count_moves_under_it(monkeypatch):
    worst = 0.0
    for sg in gemmi.spacegroup_table():                       # every tabulated setting (564)
        lat = I.compatible_cell(sg)
        worst = max(worst, M.metric_drift(lat @ lat.T, M.rotations_of(sg)))
    assert worst <= M.METRIC_ROUNDOFF / 100
    # counts at a drift ten times the bound equal the group's, and a 1e-8 drift moves them
    monkeypatch.setattr(I, "_refuse_a_broken_lattice", lambda *a, **k: None)
    cs = I.candidates("P n m a", PNMA_SITE, (0, 0, 0))
    long = (5.0, 6.0, 30.0, 90.0, 90.0, 90.0)

    def count(eps):
        lat = I.magnetic_lattice(cs.cell, lattice(*moved(long, "gamma", -math.degrees(eps))))
        refl = I.reflections(lat, 1.5)
        return sum(I.systematic_absences(c, refl).total for c in cs.candidates)

    assert count(10 * M.METRIC_ROUNDOFF) == count(0.0)
    assert count(1e-8) != count(0.0)


def test_analyse_keeps_the_record_of_how_the_cell_was_read():
    cs = I.candidates("P 4/m m m", (0.0, 0.0, 0.0), (0, 0, 0),
                      cell=lattice(*moved((4.0, 4.0, 7.0, 90.0, 90.0, 90.0), "b", 5e-6)))
    assert cs.cell_reading.how == "ties"
    analysed = I.analyse(cs, d_min=2.0)
    assert analysed.cell_reading is cs.cell_reading
    assert "cell=: the stated cell was read" in str(analysed)


@pytest.mark.parametrize("group", ["P 6/m m m", listed("P 6/m m m")], ids=["symbol", "list"])
def test_a_layered_turned_cell_is_read_back_symmetric_in_its_own_frame(group):
    """c/a = 80, the lattice turned off its Cholesky frame: the read lattice is the group's and keeps a.

    Positive arm: the stated metric is off by the drift, and the read lattice's
    a row stays parallel to the stated one while b moves.
    """
    c, s_ = math.cos(0.7), math.sin(0.7)
    turn = np.array([[c, -s_, 0.0], [s_ * 0.6, c * 0.6, 0.8], [-s_ * 0.8, -c * 0.8, 0.6]])
    assert np.allclose(turn @ turn.T, np.eye(3)) and np.linalg.det(turn) > 0
    stated = lattice(*moved((2.5, 2.5, 200.0, 90.0, 90.0, 120.0), "b", 5e-6)) @ turn.T
    assert drift(stated @ stated.T, "P 6/m m m") > 1e-6
    read, reading = I._read_stated_lattice(I._irreps._resolve(group), stated)
    assert reading.moved
    assert drift(read @ read.T, "P 6/m m m") <= M.METRIC_ROUNDOFF / 10
    unit = read[0] / np.linalg.norm(read[0])
    assert np.allclose(unit, stated[0] / np.linalg.norm(stated[0]), atol=1e-14)
    assert np.allclose(read, stated, atol=1e-4)
