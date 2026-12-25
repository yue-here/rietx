"""WP-1419 C2: the cell of an operator-list child through a ``DerivedBlock`` (#286).

A child phase whose ``parent_cell`` is set refines its parent's cell under the
parent's own constraints plus the Γ strains its own group allows; its six cell
parameters are a :class:`~rietx.params.parent_cell.ParentCellBlock`'s locked
outputs (``crystallography.metric``).  The acceptance this file pins:

* the five displacive children of the shipped Pnma LaMnO₃ that
  ``magnetic_supercell`` refused (a C-centred type in a primitive doubled cell,
  no metric the closest-type lookup could state) now build;
* with every strain held, the derived route is bit-identical to the child
  stated with its own cell, over the k-sweep's settings and the tabulated
  settings, and the metrics it can reach are exactly the child group's
  invariant ones — a **span** test both ways, never a dimension count (the
  root CLAUDE.md's Rᵀ trap, whose positive arm is here too);
* esds reach the child's cell through the block;
* a freed strain recovers a planted one, and comes back at zero within its esd
  where none was planted.
"""

from __future__ import annotations

import functools
import itertools
from fractions import Fraction

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography import metric
from rietx.crystallography import symmetry as sym
from rietx.crystallography.cif import structure_from_cif
from rietx.crystallography.lattice import direct_metric_tensor
from rietx.crystallography.magnetic import isotropy
from rietx.crystallography.magnetic import supercell as sc
from rietx.crystallography.magnetic.operators import parse_transform
from rietx.params.vector import ParameterTable
from rietx.schemas.common import Parameter
from rietx.schemas.instrument import EmissionLine, Instrument, Source
from rietx.schemas.pattern import PatternData
from rietx.schemas.structure import Atom, Cell, ParentCell, Phase, Structure

pytestmark = pytest.mark.xdist_group("parent-cell")   # the LaMnO₃ candidates, once

INSTRUMENT = Instrument(source=Source(lines=[EmissionLine(wavelength=1.540598)]))
TWO_THETA = np.arange(5.0, 100.0, 0.02)
CELL_NAMES = ("a", "b", "c", "alpha", "beta", "gamma")
VOIGT = ((0, 0), (1, 1), (2, 2), (0, 1), (0, 2), (1, 2))


def _cell(values) -> Cell:
    return Cell(**{n: Parameter(value=v) for n, v in zip(CELL_NAMES, values, strict=True)})


def _one_atom(symbol: str, values, xyz=(0.11, 0.13, 0.17), ops=None) -> Phase:
    """A generic one-atom phase: a nominal cell and a general position.

    ``candidates`` reads a site only through its stabiliser and orbit, so no
    fitted or published structure is involved.
    """
    return Phase(name="p", space_group=symbol, symmetry_operations=ops,
                 cell=_cell(values),
                 atoms=[Atom(label="M1", species="Fe", x=Parameter(value=float(xyz[0])),
                             y=Parameter(value=float(xyz[1])),
                             z=Parameter(value=float(xyz[2])),
                             occ=Parameter(value=1.0), biso=Parameter(value=0.5))])


def _voigt(g) -> np.ndarray:
    return np.array([g[i][j] for i, j in VOIGT], dtype=np.float64)


def _span_residual(columns, basis) -> float:
    """Largest relative distance of a column from the span of ``basis``'s rows."""
    columns = [np.asarray(c, dtype=np.float64) for c in columns]
    if not columns:
        return 0.0
    q, _ = np.linalg.qr(np.asarray(basis, dtype=np.float64).T)
    return max(float(np.linalg.norm(c - q @ (q.T @ c))
                     / max(np.linalg.norm(c), 1e-300)) for c in columns)


def _metric_tangent(table: ParameterTable) -> list[np.ndarray]:
    """∂G′/∂θ (Voigt) of phase 0's decoded cell, one column per free entry.

    Central differences in θ through ``decode`` — so through the block, and the
    affine ties of the parent's own cell — with a 1e-6 relative step.
    """
    theta = table.x0()
    cols = []
    for k in range(len(theta)):
        h = 1e-6 * max(1.0, abs(theta[k]))

        def g(t):
            v = table.decode(t)
            return _voigt(direct_metric_tensor(*(v[f"phases.0.cell.{n}"]
                                                 for n in CELL_NAMES)))
        up, down = theta.copy(), theta.copy()
        up[k] += h
        down[k] -= h
        cols.append((g(up) - g(down)) / (2.0 * h))
    return cols


def _invariant_metrics(phase: Phase) -> np.ndarray:
    group = sym.resolve_group(phase.space_group, phase.symmetry_operations)
    return metric.invariant_metric_basis(metric.rotations_of(group)).astype(np.float64)


# ---------------------------------------------------------------------------
# the shipped Pnma LaMnO₃ and the five children main refused
# ---------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def _lamno3() -> Phase:
    return structure_from_cif("tests/data/gsas2_bt1_lamno3.cif").phases[0]


@functools.lru_cache(maxsize=8)
def _candidates(k):
    parent = _lamno3()
    la = parent.atoms[0]
    return isotropy.candidates(parent.space_group, (la.x.value, la.y.value, la.z.value),
                               k, kind="displacive").candidates


def _child(k, irrep, direction, **kwargs):
    cand = next(c for c in _candidates(k)
                if c.irrep_label == irrep and c.direction.label == direction)
    return sc.magnetic_supercell(_lamno3(), cand, nuclear_group="magnetic", **kwargs)


#: (k, irrep, direction) → the child's label and how many Γ strains its group
#: allows, measured on this fixture.  The three Cm/Cc children are monoclinic
#: in a cell whose axes are not conventional for them, so one shear survives;
#: Cmc2₁'s mm2 leaves the parent's orthorhombic metric as it is.
REFUSED_FIVE = (
    (((0.5, 0.5, 0), "S1", "(rank 2)#3"), "Cm [unnamed in 2a,a+b,c]", 1),
    (((0, 0.5, 0.5), "S1", "(rank 1)#2"), "Cmc21 [unnamed in a,2b,b+c]", 0),
    (((0, 0.5, 0.5), "S2", "(rank 1)#2"), "Cmc21 [unnamed in a,2b,b+c]", 0),
    (((0.5, 0.5, 0.5), "S1", "(rank 2)#2"), "Cc [unnamed in 2a,a+b,a+c]", 1),
    (((0.5, 0.5, 0.5), "S1", "(rank 2)#3"), "Cm [unnamed in 2a,a+b,a+c]", 1),
)


@pytest.mark.parametrize("case,label,n_strain", REFUSED_FIVE,
                         ids=[f"{c[0]}{c[1]}{c[2]}".replace(" ", "")
                              for c, _, _ in REFUSED_FIVE])
def test_the_five_refused_pnma_children_build(case, label, n_strain):
    """Each builds, states its cell through the parent, and predicts.

    The negative arm is the same call with ``parent_cell=False``: the refusal
    main gave, so these five need the derived cell and nothing else.
    """
    with pytest.raises(ValueError, match="cell's metric constraints are undefined"):
        _child(*case, parent_cell=False)
    statement = _child(*case)
    phase = statement.phase
    assert phase.space_group == label
    assert phase.parent_cell is not None
    assert phase.parent_cell.space_group == _lamno3().space_group
    assert phase.parent_cell.transform == statement.transform
    assert len(phase.parent_cell.strain) == n_strain
    assert all(p.value == 0.0 and not p.vary for p in phase.parent_cell.strain)
    # the stated cell is the parent's carried through P, to the bit
    p_matrix, _ = parse_transform(statement.transform)
    assert phase.cell.lengths_angles() == sc._child_cell_parameters(
        _lamno3().cell.lengths_angles(), p_matrix)
    assert any("Phase.parent_cell" in d.message for d in statement.diagnostics)

    table = ParameterTable(Structure(phases=[phase]), INSTRUMENT)
    for n in CELL_NAMES:
        entry = table.entries[table._paths[f"phases.0.cell.{n}"]]
        assert entry.locked and entry.tie is None
    assert table.derived_paths() == {f"phases.0.cell.{n}" for n in CELL_NAMES}
    y = np.asarray(rx.Refinement(Structure(phases=[phase]), INSTRUMENT).predict(TWO_THETA))
    assert np.isfinite(y).all() and y.max() > 0.0


def test_a_plan_glob_frees_the_parent_cell_never_the_childs_or_a_strain():
    """``phases.*.cell.*`` reaches the parent's free edges and nothing else.

    The child's six are locked (the block writes them) and a strain is freed
    only by naming it: a plan written for an ordinary phase refines this one's
    cell the way #746 asks, with the strain held until the data show one.
    """
    phase = _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase
    table = ParameterTable(Structure(phases=[phase]), INSTRUMENT)
    hits = table.set_vary(["phases.*.cell.*"], True)
    assert sorted(hits) == [f"phases.0.parent_cell.cell.{n}" for n in ("a", "b", "c")]
    assert table.set_vary(["phases.*.parent_cell.strain.*"], True) == [
        "phases.0.parent_cell.strain.0"]


# ---------------------------------------------------------------------------
# strains held: bit-identical, and the span is the child group's
# ---------------------------------------------------------------------------
#: Q-17's k-sweep rows (parent setting, k, a nominal cell of its own system),
#: the settings whose children ``magnetic_supercell`` once could not state.
SWEEP_ROWS = (
    ("P c c 2", ("1/2", "1/2", "0"), (6.0, 7.0, 8.0, 90.0, 90.0, 90.0)),
    ("C m m 2", ("0", "0", "1/2"), (6.0, 7.0, 9.0, 90.0, 90.0, 90.0)),
    ("P c c a", ("1/2", "1/2", "0"), (6.0, 7.0, 8.0, 90.0, 90.0, 90.0)),
    ("P c c n", ("1/2", "1/2", "0"), (6.0, 7.0, 8.0, 90.0, 90.0, 90.0)),
    ("P 42 c m", ("0", "0", "1/2"), (6.0, 6.0, 9.0, 90.0, 90.0, 90.0)),
    ("P 42 c m", ("1/2", "1/2", "0"), (6.0, 6.0, 9.0, 90.0, 90.0, 90.0)),
    ("P 42 n m", ("0", "0", "1/2"), (6.0, 6.0, 9.0, 90.0, 90.0, 90.0)),
    ("P 4 c c", ("1/2", "1/2", "0"), (6.0, 6.0, 9.0, 90.0, 90.0, 90.0)),
    ("P -4 c 2", ("1/2", "1/2", "0"), (6.0, 6.0, 9.0, 90.0, 90.0, 90.0)),
    ("P 42/m c m", ("0", "0", "1/2"), (6.0, 6.0, 9.0, 90.0, 90.0, 90.0)),
    ("P 42/n n m:1", ("0", "0", "1/2"), (6.0, 6.0, 9.0, 90.0, 90.0, 90.0)),
    ("P 42/m n m", ("0", "0", "1/2"), (6.0, 6.0, 9.0, 90.0, 90.0, 90.0)),
    ("P 42/n c m:1", ("0", "0", "1/2"), (6.0, 6.0, 9.0, 90.0, 90.0, 90.0)),
    ("P n -3 m:1", ("0", "0", "1/2"), (6.0, 6.0, 6.0, 90.0, 90.0, 90.0)),
    ("P 6 m m", ("0", "0", "1/2"), (6.0, 6.0, 9.0, 90.0, 90.0, 120.0)),
)
#: one row per k-family and lattice for the fast run; the slow run takes all
FAST_ROWS = tuple(r for r in SWEEP_ROWS if r[0] in ("P 4 c c", "P 6 m m", "C m m 2"))
GENERAL = (Fraction(11, 100), Fraction(13, 100), Fraction(17, 100))
ORIGIN = (Fraction(0), Fraction(0), Fraction(0))
#: a magnetic candidate needs its moment-bearing species named (#1077's refusal)
MOMENT = {"magnetic_species": "Fe", "ion": "Fe3+"}


def _sweep_children(rows):
    """Every child of every candidate of each row, at the origin and a general
    site, by both nuclear routes.

    Yields (ordinary statement, derived statement); the ordinary one is
    ``parent_cell=None``'s, which is itself a derived cell exactly where the
    child group names no tabulated type in its axes.
    """
    for (setting, k, values), site in itertools.product(rows, (ORIGIN, GENERAL)):
        kk = tuple(Fraction(c) for c in k)
        parent = _one_atom(setting, values, xyz=site)
        for cand in isotropy.candidates(setting, site, kk):
            for route in ("magnetic", "parent"):
                try:
                    ordinary = sc.magnetic_supercell(parent, cand, nuclear_group=route,
                                                     **MOMENT)
                except ValueError:
                    continue        # a route that does not reach this child at all
                derived = sc.magnetic_supercell(parent, cand, nuclear_group=route,
                                                parent_cell=True, **MOMENT)
                yield ordinary, derived


def _check_sweep(rows) -> dict[str, float | int]:
    worst = {"children": 0, "own_cell": 0, "true_metric": 0.0,
             "derived_in_invariant": 0.0, "invariant_in_derived": 0.0,
             "own_route_spans": 0.0}
    for ordinary, derived in _sweep_children(rows):
        worst["children"] += 1
        phase = derived.phase
        invariant = _invariant_metrics(phase)
        g = _voigt(direct_metric_tensor(*phase.cell.lengths_angles()))
        worst["true_metric"] = max(worst["true_metric"], _span_residual([g], invariant))
        table = ParameterTable(Structure(phases=[phase.model_copy(deep=True)]), INSTRUMENT)
        table.set_vary(["phases.*.cell.*", "phases.*.parent_cell.strain.*"], True)
        tangent = _metric_tangent(table)
        worst["derived_in_invariant"] = max(worst["derived_in_invariant"],
                                            _span_residual(tangent, invariant))
        worst["invariant_in_derived"] = max(worst["invariant_in_derived"],
                                            _span_residual(list(invariant), tangent))
        if ordinary.phase.parent_cell is not None:
            continue
        worst["own_cell"] += 1
        assert ordinary.phase.cell.lengths_angles() == phase.cell.lengths_angles()
        own = ParameterTable(Structure(phases=[ordinary.phase.model_copy(deep=True)]),
                             INSTRUMENT)
        own.set_vary(["phases.*.cell.*"], True)
        own_tangent = _metric_tangent(own)
        worst["own_route_spans"] = max(worst["own_route_spans"],
                                       _span_residual(own_tangent, tangent),
                                       _span_residual(tangent, own_tangent))
        y_own = np.asarray(rx.Refinement(Structure(phases=[ordinary.phase]),
                                         INSTRUMENT).predict(TWO_THETA))
        y_derived = np.asarray(rx.Refinement(Structure(phases=[phase]),
                                             INSTRUMENT).predict(TWO_THETA))
        assert np.array_equal(y_own, y_derived), (phase.name, phase.space_group)
    return worst


def _assert_sweep(worst):
    # FD tangents at a 1e-6 step: the residuals are ~1e-10 where the spans
    # agree, and O(1) for a direction one side lacks
    assert worst["true_metric"] < 1e-12, worst
    assert worst["derived_in_invariant"] < 1e-7, worst
    assert worst["invariant_in_derived"] < 1e-7, worst
    assert worst["own_route_spans"] < 1e-7, worst
    assert worst["own_cell"] > 0, worst


def test_strains_held_the_derived_cell_is_the_childs_own_and_spans_its_metrics():
    """Fast subset of the sweep: (½,½,0) tetragonal, (0,0,½) hexagonal and C-centred."""
    worst = _check_sweep(FAST_ROWS)
    _assert_sweep(worst)
    assert worst["children"] >= 40, worst


@pytest.mark.slow
def test_the_whole_sweep_is_bit_identical_and_spans_the_childs_metrics():
    """All 15 sweep rows × every candidate × both routes (242 children).

    The 215 candidates give 430 (candidate, route) pairs, and 242 build.  A
    magnetic candidate names its moment-bearing species (#1077's refusal), and
    the other 188 are then refused before any cell is built: a mixed-axis
    setting ``allowed_moment_basis`` cannot answer, an image of the site, or a
    parent's group that is not a group of the child (``nuclear_group="parent"``).
    A BNS label that disagrees with its operators no longer refuses any, since
    #1296 made a candidate's cell right-handed.  With the species refusal
    bypassed the same sweep builds 409.  95 of the 242 have a tabulated cell of
    their own, the rest need the parent's.
    """
    worst = _check_sweep(SWEEP_ROWS)
    _assert_sweep(worst)
    assert worst["children"] == 242, worst


#: One setting per ``cell_constraints`` branch: cubic, tetragonal, hexagonal,
#: trigonal on hexagonal and on rhombohedral axes, the three monoclinic unique
#: axes, triclinic, P- and C-orthorhombic (WP-1419's "ten named settings", with
#: the three monoclinic axes counted separately).
NAMED_SETTINGS = (
    ("F d -3 m:2", (8.4, 8.4, 8.4, 90.0, 90.0, 90.0)),
    ("I 41/a m d:2", (5.8, 5.8, 9.4, 90.0, 90.0, 90.0)),
    ("P 63/m m c", (3.2, 3.2, 5.2, 90.0, 90.0, 120.0)),
    ("R -3 c:H", (4.9, 4.9, 13.8, 90.0, 90.0, 120.0)),
    ("R -3 c:R", (5.4, 5.4, 5.4, 56.3, 56.3, 56.3)),
    ("P 2 1 1", (5.1, 6.2, 7.3, 97.4, 90.0, 90.0)),
    ("P 1 21/m 1", (5.1, 6.2, 7.3, 90.0, 103.1, 90.0)),
    ("P 1 1 2", (5.1, 6.2, 7.3, 90.0, 90.0, 111.9)),
    ("P -1", (5.1, 6.2, 7.3, 84.3, 97.6, 104.2)),
    ("P n m a", (5.7, 7.7, 5.5, 90.0, 90.0, 90.0)),
    ("C m c m", (3.1, 10.2, 4.3, 90.0, 90.0, 90.0)),
)


def _restated(symbol: str, values) -> tuple[Phase, Phase]:
    """A setting stated with its own cell, and through itself as the parent."""
    child_cell = metric.cell_from_metric(metric.child_metric(values, np.eye(3)))
    own = _one_atom(symbol, child_cell)
    through = own.model_copy(update={"parent_cell": ParentCell(
        space_group=symbol, transform="a,b,c;0,0,0", cell=_cell(values))})
    return own, through


@pytest.mark.parametrize("symbol,values", NAMED_SETTINGS, ids=[s for s, _ in NAMED_SETTINGS])
def test_a_named_setting_through_itself_is_its_own_cell(symbol, values):
    """No strain, the setting's own cell freedom, the same pattern to the bit.

    A group is its own parent here (P = I), so the strain space S is empty and
    the parent's constraints must reach exactly the metrics the setting's own
    ``cell_constraints`` reach — on every branch, including the two trigonal
    axis choices and all three monoclinic axes the tabulated lookup gets wrong
    under a correct count.
    """
    own, through = _restated(symbol, values)
    t_own = ParameterTable(Structure(phases=[own]), INSTRUMENT)
    t_through = ParameterTable(Structure(phases=[through]), INSTRUMENT)
    assert [e.path for e in t_through.entries if ".parent_cell.strain." in e.path] == []
    t_own.set_vary(["phases.*.cell.*"], True)
    t_through.set_vary(["phases.*.cell.*"], True)
    a, b = _metric_tangent(t_own), _metric_tangent(t_through)
    assert _span_residual(a, b) < 1e-7 and _span_residual(b, a) < 1e-7
    assert _span_residual(list(_invariant_metrics(own)), b) < 1e-7
    y_own = np.asarray(rx.Refinement(Structure(phases=[own]), INSTRUMENT).predict(TWO_THETA))
    y_through = np.asarray(rx.Refinement(Structure(phases=[through]),
                                         INSTRUMENT).predict(TWO_THETA))
    assert np.array_equal(y_own, y_through)


def test_the_metric_is_invariant_under_rt_g_r_not_r_g_rt():
    """The Rᵀ trap's positive arm: hexagonal γ = 120° is in one span, not the other.

    Both rotation sets are groups, so both invariant subspaces have dimension
    two; only asserting where the true metric lies tells them apart.
    """
    rotations = metric.rotations_of(sym.get_spacegroup("P 6 m m"))
    g = _voigt(direct_metric_tensor(3.2, 3.2, 5.2, 90.0, 90.0, 120.0))
    right = metric.invariant_metric_basis(rotations)
    wrong = metric.invariant_metric_basis([r.T for r in rotations])
    assert len(right) == len(wrong) == 2
    assert _span_residual([g], right) < 1e-15
    assert _span_residual([g], wrong) > 0.1


# ---------------------------------------------------------------------------
# the block itself
# ---------------------------------------------------------------------------
def _blocks():
    """(block, x) at points away from every special value, three parent systems."""
    rng = np.random.default_rng(1419)
    out = []
    cm = _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase
    out.append(ParameterTable(Structure(phases=[cm]), INSTRUMENT).derived[0])
    hexagonal = _one_atom("P 6 m m", (6.0, 6.0, 9.0, 90.0, 90.0, 120.0), xyz=GENERAL)
    for cand in isotropy.candidates("P 6 m m", GENERAL, (0, 0, Fraction(1, 2))):
        st = sc.magnetic_supercell(hexagonal, cand, nuclear_group="magnetic",
                                   parent_cell=True, **MOMENT)
        if len(st.phase.parent_cell.strain) == 2:
            out.append(ParameterTable(Structure(phases=[st.phase]), INSTRUMENT).derived[0])
            break
    points = []
    for block in out:
        x = []
        for path in block.inputs:
            name = path.rsplit(".", 1)[-1]
            x.append({"a": 5.7, "b": 7.7, "c": 5.5}.get(name, 0.0) if "strain" not in path
                     else rng.uniform(-0.02, 0.02))
        x = np.array(x)
        x[3:6] = [91.3, 87.9, 118.2]        # off every fixed angle: the map's general point
        points.append((block, x))
    return points


def test_the_block_jacobian_is_exact_and_its_reach_is_declared():
    """Analytic ∂(a′…γ′)/∂(parent cell, strains) against a central difference.

    Positive arm: the same comparison catches a Jacobian that drops the strain's
    length scaling (∂Δ/∂ℓ), the one term a strain held at zero never exercises.
    """
    blocks = _blocks()
    assert len(blocks) == 2 and len(blocks[1][0].basis) == 2
    for block, x in blocks:
        exact = block.jacobian(x)
        fd = np.zeros_like(exact)
        for k in range(len(x)):
            h = 1e-6 * max(1.0, abs(x[k]))
            up, down = x.copy(), x.copy()
            up[k] += h
            down[k] -= h
            fd[:, k] = (block.evaluate(up) - block.evaluate(down)) / (2.0 * h)
        assert np.abs(exact - fd).max() < 1e-7 * max(1.0, np.abs(exact).max())
        declared = block.reach_pattern()
        assert not np.any((np.abs(exact) > 1e-12) & ~declared)
        # the planted error: the strain scaled by lengths frozen at x, i.e. a
        # Jacobian that forgets ∂Δ/∂ℓ; its own difference quotient is what such
        # a Jacobian would equal, and the comparison above must tell them apart
        frozen = np.zeros_like(exact)
        lengths = x[:3].copy()

        def frozen_map(y):
            g = direct_metric_tensor(*y[:6])
            e = np.tensordot(y[6:], block.basis, axes=1)
            return np.array(metric.cell_from_metric(
                block.p.T @ (g + 2.0 * np.outer(lengths, lengths) * e) @ block.p))
        for k in range(len(x)):
            h = 1e-6 * max(1.0, abs(x[k]))
            up, down = x.copy(), x.copy()
            up[k] += h
            down[k] -= h
            frozen[:, k] = (frozen_map(up) - frozen_map(down)) / (2.0 * h)
        assert np.abs(frozen - fd).max() > 1e3 * np.abs(exact - fd).max()


def test_the_traced_twin_is_the_numpy_map():
    """``evaluate_traced`` on the numpy backend is ``evaluate`` (no snap at a
    general point), so the jax and torch rows differentiate the same map."""
    for block, x in _blocks():
        traced = np.array([float(v) for v in block.evaluate_traced(list(x))])
        assert np.allclose(traced, block.evaluate(x), rtol=0, atol=1e-12)


def test_with_strains_held_the_block_is_the_supercell_builders_cell():
    """Strain amplitudes of exactly zero add an exact zero: the same bits."""
    for block, x in _blocks():
        x0 = x.copy()
        x0[6:] = 0.0
        parent = tuple(float(v) for v in x0[:6])
        assert tuple(block.evaluate(x0)) == metric.cell_from_metric(
            metric.child_metric(parent, block.p))


# ---------------------------------------------------------------------------
# esds through the block
# ---------------------------------------------------------------------------
def test_esds_reach_the_child_cell_through_the_block():
    """σ(child) = diag(J_block·C·Cov·Cᵀ·J_blockᵀ)^½, and nothing for a held cell."""
    ref = rx.Refinement(Structure(phases=[
        _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase.model_copy(deep=True)]),
        INSTRUMENT.model_copy(deep=True))
    ref.set_values({"phases.0.parent_cell.strain.0": 0.003})   # off the 90° point
    table = ParameterTable(ref.structure, INSTRUMENT)
    table.set_vary(["*"], False)
    theta = table.x0()
    assert table.stderr_physical(theta, np.zeros(0)) == {}      # held: no cell esd
    table.set_vary(["phases.*.cell.*", "phases.*.parent_cell.strain.*"], True)
    theta = table.x0()
    n = len(theta)
    rng = np.random.default_rng(7)
    s = rng.uniform(1e-5, 1e-4, n)
    a = rng.normal(size=(n, n))
    corr = np.corrcoef(a @ a.T + n * np.eye(n))
    got = table.stderr_physical(theta, s, corr)
    cov = table._cov_free(theta, s, corr)
    block = table.derived[0]
    rows = [table._paths[q] for q in block.inputs]
    c_in = table.constraint_block()[0].toarray()[rows]
    x = np.array([table.entries[r].value for r in rows])
    j = block.jacobian(x) @ c_in
    want = np.sqrt(np.diag(j @ cov @ j.T))
    for q, w in zip(block.outputs, want, strict=True):
        if w == 0.0:
            assert got.get(q) in (None, 0.0), q      # 90° held by the parent's group
        else:
            assert got[q] == pytest.approx(w, rel=1e-12), q
    assert got["phases.0.cell.gamma"] > 0.0 and got["phases.0.cell.alpha"] > 0.0


# ---------------------------------------------------------------------------
# a freed strain recovers a planted one
# ---------------------------------------------------------------------------
#: the planted shear, and the seed a freed strain starts from: while the child's
#: atoms keep the parent's symmetry, as this fixture's do, a strain sits on a
#: stationary point of the pattern at zero (below), and a distortion gives it only
#: a small gradient there, so it is moved off zero before it is freed, as
#: ``Stage.strain_seed`` moves a Stephens block
PLANTED = 0.004
SEED = 0.001


@functools.lru_cache(maxsize=4)
def _pattern(strain: float) -> PatternData:
    phase = _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase
    truth = rx.Refinement(Structure(phases=[phase.model_copy(deep=True)]),
                          INSTRUMENT.model_copy(deep=True))
    truth.set_values({"phases.0.parent_cell.strain.0": strain})
    tt = np.arange(10.0, 110.0, 0.01)
    y = np.asarray(truth.predict(tt))
    rng = np.random.default_rng(1419)
    return PatternData(two_theta=tt.tolist(),
                       intensity=rng.poisson(y / y.max() * 2e4 + 50.0).astype(float).tolist())


def _refit(strain: float, free_strain: bool):
    phase = _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase
    ref = rx.Refinement(Structure(phases=[phase.model_copy(deep=True)]),
                        INSTRUMENT.model_copy(deep=True))
    ref.set_values({"phases.0.parent_cell.cell.a": _lamno3().cell.a.value * 1.0005,
                    "phases.0.parent_cell.strain.0": SEED if free_strain else 0.0})
    cell = ["phases.*.scale", "instrument.background.*", "phases.*.cell.*"]
    plan = rx.RefinementPlan(stages=[
        rx.Stage(name="scale", turn_on=["phases.*.scale", "instrument.background.*"]),
        rx.Stage(name="cell", turn_on=cell + (["phases.*.parent_cell.strain.*"]
                                              if free_strain else []))])
    return ref, ref.fit(_pattern(strain), plan=plan, telemetry=False)


def _row(result, path):
    return next(p for p in result.parameters if p.path == path)


def test_the_sign_of_a_strain_is_a_domain_here():
    """+s and −s are one powder pattern while the atoms keep the parent's symmetry.

    The parent operation the shear breaks maps one onto the other, and every
    atom here sits on its parent position, so it is a symmetry of the atoms:
    the two cells are orientation domains of one structure (measured 1.2e-13 of
    the peak, against 1.38 for +s against 0).  So a fit measures |s|, and the
    sign it reports is the seed's.
    """
    phase = _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase
    tt = np.arange(10.0, 110.0, 0.01)
    ys = []
    for s in (PLANTED, -PLANTED, 0.0):
        ref = rx.Refinement(Structure(phases=[phase.model_copy(deep=True)]),
                            INSTRUMENT.model_copy(deep=True))
        ref.set_values({"phases.0.parent_cell.strain.0": s})
        ys.append(np.asarray(ref.predict(tt)))
    peak = ys[0].max()
    assert np.abs(ys[0] - ys[1]).max() < 1e-10 * peak
    assert np.abs(ys[0] - ys[2]).max() > 0.5 * peak


@pytest.mark.parametrize("planted", [PLANTED, -PLANTED])
def test_a_freed_strain_recovers_a_planted_one(planted):
    """|s| = 0.004 comes back within 3σ, in the seed's domain (measured 0.0039995(13)).

    The child is the Cm one in 2a, a+b, c: the shear moves α′ and β′ off 90°,
    which no parent edge can, so the strain is identifiable from the splitting.
    The refined structure rebuilds a table (its stored child cell is the one its
    parent and strain give), and every child cell parameter carries an esd.
    """
    ref, result = _refit(planted, free_strain=True)
    row = _row(result, "phases.0.parent_cell.strain.0")
    assert row.stderr is not None and row.stderr < 1e-5
    assert abs(row.value - abs(planted)) < 3.0 * row.stderr
    assert abs(row.value - abs(planted)) < 2e-5
    for n in CELL_NAMES:
        assert _row(result, f"phases.0.cell.{n}").stderr is not None
    ParameterTable(ref.structure, ref.instrument)           # no drift refusal
    assert ref.structure.phases[0].parent_cell.strain[0].value == row.value


def test_a_strain_nothing_planted_returns_to_zero_and_a_held_one_cannot_fit():
    """The two negative arms of the recovery.

    Freed from the seed on an unstrained pattern, the strain goes back to zero
    (measured |s| < 1e-7 before main's WP-2002 solver changes, 1.8e-5 after, inside its own
    1.4e-5 esd and 1/50 of the seed; the bound is 1e-4, still 1/10 of the seed).  Its esd there is **not** a measurement: the pattern
    is even in s, so its first derivative vanishes at zero and the linearised
    esd is the curvature's artefact (6e-3 to 2e-2 measured) — which is why this
    asserts the value and not the esd.  Held at zero on the strained pattern,
    nothing else can take up the shear.

    The 1.8e-5 is this noise draw's own minimum, not where a solver stopped
    (#1108's review asked, since a margin of 5.6× is under ~10×; measured
    2026-11-11, Mac arm64, `[dev,jax]`): 20 independent starts (seed ±1e-3,
    3e-4, 5e-4 and 2e-3; parent a ×0.9995 to ×1.001) all land at
    |s| = 1.81557e-5, within 3.0e-10, the sign the seed's.  Over 12 other
    draws |s| is < 1e-7 on 6 (zero is the minimum) and 1.3e-5 to 3.3e-5 on 6.
    So the < 1e-7 before WP-2002 reads as a stop on the stationary point at
    zero (inferred, not re-run).  Planted at 1e-4 and 2e-4 a strain comes back
    at 1.0007e-4 and 1.9960e-4 (esd 2.9e-6, 1.8e-6), so the bound sits where
    the fit resolves a strain.
    """
    _, null = _refit(0.0, free_strain=True)
    assert abs(_row(null, "phases.0.parent_cell.strain.0").value) < 1e-4
    _, free = _refit(PLANTED, free_strain=True)
    _, held = _refit(PLANTED, free_strain=False)
    assert held.statistics.rwp > 1.5 * free.statistics.rwp


# ---------------------------------------------------------------------------
# refusals and round trip
# ---------------------------------------------------------------------------
def test_an_edited_child_cell_is_refused_not_overwritten():
    phase = _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase.model_copy(deep=True)
    phase.cell.gamma.value += 0.01
    with pytest.raises(ValueError, match=r"phases\.0\.cell\.gamma is stored as .* "
                                         r"cannot tell which was edited"):
        ParameterTable(Structure(phases=[phase]), INSTRUMENT)


def test_a_strain_list_of_the_wrong_length_says_the_right_one():
    phase = _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase.model_copy(deep=True)
    phase.parent_cell.strain.append(Parameter(value=0.0))
    with pytest.raises(ValueError, match="needs exactly 1"):
        ParameterTable(Structure(phases=[phase]), INSTRUMENT)


def test_a_child_that_is_not_a_subgroup_under_the_transform_is_refused():
    phase = _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase.model_copy(deep=True)
    phase.parent_cell.space_group = "P 21 21 21"
    with pytest.raises(ValueError, match="not a subgroup of this parent"):
        ParameterTable(Structure(phases=[phase]), INSTRUMENT)


def test_an_operator_list_parent_has_no_cell_to_carry():
    parent = _lamno3()
    unnamed = parent.model_copy(update={
        "space_group": "P n m a [explicit]",
        "symmetry_operations": [op.triplet() for op in
                                sym.get_spacegroup("P n m a").operations()]})
    cand = next(c for c in _candidates((0.5, 0.5, 0))
                if c.irrep_label == "S1" and c.direction.label == "(rank 2)#3")
    with pytest.raises(ValueError, match="parent states its group as an operation list"):
        sc.magnetic_supercell(unnamed, cand, nuclear_group="magnetic", parent_cell=True)


def test_a_parent_cell_child_round_trips_through_json_to_the_bit():
    phase = _child((0.5, 0.5, 0.5), "S1", "(rank 2)#2").phase
    structure = Structure(phases=[phase])
    again = Structure.model_validate_json(structure.model_dump_json())
    assert again == structure
    a = ParameterTable(structure, INSTRUMENT)
    b = ParameterTable(again, INSTRUMENT)
    assert [e.value for e in a.entries] == [e.value for e in b.entries]


def test_the_drift_tolerance_refuses_any_edit_and_passes_round_off():
    """``PARENT_CELL_DRIFT_TOL`` (1e-9 relative) from both sides.

    A stored child cell is the derived one to the bit, so the tolerance only has
    to sit above round-off and below any edit a person makes: a millionth of a
    degree on γ is refused, a change at the 1e-13 level is not.
    """
    from rietx.params.vector import PARENT_CELL_DRIFT_TOL

    base = _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase
    gamma = base.cell.gamma.value
    assert 1e-6 / max(abs(gamma), 1.0) > PARENT_CELL_DRIFT_TOL
    edited = base.model_copy(deep=True)
    edited.cell.gamma.value = gamma + 1e-6
    with pytest.raises(ValueError, match=r"phases\.0\.cell\.gamma is stored as"):
        ParameterTable(Structure(phases=[edited]), INSTRUMENT)
    rounded = base.model_copy(deep=True)
    rounded.cell.gamma.value = gamma * (1.0 + 1e-13)
    ParameterTable(Structure(phases=[rounded]), INSTRUMENT)


def test_the_cosine_snap_removes_round_off_and_nothing_physical(monkeypatch):
    """``COSINE_SNAP`` (1e-12 on a cosine) from both sides.

    Pᵀ·G·P of a hexagonal cell gives cos γ = -0.49999999999999983.  Snapped, γ is
    the angle of the exact cosine -½, the one every route to this metric
    reports; unsnapped it is 119.99999999999999, one rounding away.  A real
    departure, a cosine 1e-9 off -½ (6e-8°), is left alone.
    """
    exact = float(np.degrees(np.arccos(-0.5)))
    g = metric.child_metric((3.2, 3.2, 5.2, 90.0, 90.0, 120.0), np.eye(3))
    assert metric.cell_from_metric(g)[3:] == (90.0, 90.0, exact)
    monkeypatch.setattr(metric, "COSINE_SNAP", 0.0)
    assert metric.cell_from_metric(g)[5] != exact
    monkeypatch.undo()
    lengths = np.sqrt(np.diag(g))
    off = np.array(g, dtype=np.float64)
    off[0, 1] = off[1, 0] = (-0.5 + 1e-9) * lengths[0] * lengths[1]
    assert metric.cell_from_metric(off)[5] != exact


# ---------------------------------------------------------------------------
# review of #1108: the parent's cell is a cell to every safeguard
# ---------------------------------------------------------------------------
PARENT_A = "phases.0.parent_cell.cell.a"
STRAIN_0 = "phases.0.parent_cell.strain.0"


def _cm_table(**edits) -> ParameterTable:
    phase = _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase.model_copy(deep=True)
    for name, value in edits.items():
        getattr(phase.parent_cell.cell, name).value = value
    return ParameterTable(Structure(phases=[phase]), INSTRUMENT)


def test_the_cell_parser_reads_the_parents_five_part_path():
    from rietx.params.vector import _cell_parameter_name

    assert _cell_parameter_name(PARENT_A, phases=None) == "a"
    assert _cell_parameter_name("phases.0.parent_cell.cell.gamma", phases={0}) == "gamma"
    assert _cell_parameter_name(PARENT_A, phases={1}) is None
    # neither the strain nor a made-up cell name is a cell parameter
    assert _cell_parameter_name(STRAIN_0, phases=None) is None
    assert _cell_parameter_name("phases.0.parent_cell.cell.z", phases=None) is None
    assert _cell_parameter_name("phases.0.cell.b", phases=None) == "b"


def test_an_unseen_phases_parent_cell_gets_the_stage_window():
    """WP-1301's window reached the child's six locked outputs and none of the
    parent's edges, so a floored-scale child could walk its cell unbounded."""
    table = _cm_table()
    table.set_vary(["phases.*.cell.*"], True)
    table.freeze_cell_windows({0})
    lo, hi = table.bounds()
    i = table.free_paths.index(PARENT_A)
    a = table.entries[table._paths[PARENT_A]].value
    assert np.isfinite(lo[i]) and np.isfinite(hi[i])
    assert lo[i] < a < hi[i] and hi[i] < 1.1 * a


def test_a_parent_cell_runaway_is_reset_and_named():
    from rietx.refine import _cell_runaway_diagnostic, reset_cell_runaway

    table = _cm_table()
    table.set_vary(["phases.*.cell.*"], True)
    start = {e.path: e.value for e in table.entries}
    entry = table.entries[table._paths[PARENT_A]]
    entry.value = 1.4 * start[PARENT_A]
    reset = reset_cell_runaway(table, start)
    assert PARENT_A in {c[0] for c in reset}
    assert entry.value == start[PARENT_A]
    diag = _cell_runaway_diagnostic(reset)
    assert diag is not None and PARENT_A in diag.where
    assert "1 phase" in diag.message or "phase's free cell" in diag.message
    # the child's cell is derived from the parent edge, not tied to it, and is
    # the cell the pattern uses: it loses the esd the parent edge loses
    from rietx.refine import _cell_runaway_withheld

    withheld = _cell_runaway_withheld(table, diag.where)
    assert PARENT_A in withheld
    assert "phases.0.cell.a" in withheld
    assert set(table._cell_blocks[0].outputs) <= withheld



def test_a_parent_cell_runaway_leaves_the_child_cell_with_no_esd_in_the_result():
    """The built result, not only the withheld set (review of #1108, round 2):
    the parent edge and the child cell it computes both report ``stderr is
    None`` after a ``CELL_RUNAWAY`` naming the edge, while every other free
    entry keeps the esd the solve measured."""
    from rietx.model.forward import compile_model
    from rietx.refine import _build_result, _cell_runaway_diagnostic, reset_cell_runaway

    phase = _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase.model_copy(deep=True)
    structure = Structure(phases=[phase])
    table = ParameterTable(structure, INSTRUMENT)
    table.set_vary(["phases.*.cell.*", "phases.*.scale"], True)
    start = {e.path: e.value for e in table.entries}
    table.entries[table._paths[PARENT_A]].value = 1.4 * start[PARENT_A]
    diag = _cell_runaway_diagnostic(reset_cell_runaway(table, start))
    assert diag is not None and PARENT_A in diag.where

    theta = table.x0()
    n = len(table.free_paths)
    model = compile_model(structure, INSTRUMENT, _pattern(SEED))
    result = _build_result(
        model, table, theta, mode="rietveld", status="converged",
        stage_results=[], diagnostics=[diag], structure=structure,
        stderr_internal=np.full(n, 1e-3), correlation=np.eye(n))
    esd = {p.path: p.stderr for p in result.parameters}
    assert PARENT_A in esd and "phases.0.cell.a" in esd
    assert esd[PARENT_A] is None
    assert esd["phases.0.cell.a"] is None
    # positive arm: the measured entries outside the runaway keep an esd
    kept = [p for p, s in esd.items() if p not in diag.where and s is not None]
    assert "phases.0.scale" in kept


def test_a_bound_on_the_parent_carries_to_the_child_built_from_it():
    parent = _lamno3().model_copy(deep=True)
    parent.cell.a.min, parent.cell.a.max = 5.683, 5.783
    cand = next(c for c in _candidates((0.5, 0.5, 0))
                if c.irrep_label == "S1" and c.direction.label == "(rank 2)#3")
    phase = sc.magnetic_supercell(parent, cand, nuclear_group="magnetic").phase
    assert (phase.parent_cell.cell.a.min, phase.parent_cell.cell.a.max) == (5.683, 5.783)
    # the vary flag stays the plan's, and an unbounded edge stays unbounded
    assert not phase.parent_cell.cell.a.vary
    assert phase.parent_cell.cell.c.min == -np.inf


def test_the_parent_moves_through_set_values_and_the_child_follows():
    """The refusal cannot tell which side was edited; the verb is the way."""
    phase = _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase.model_copy(deep=True)
    ref = rx.Refinement(Structure(phases=[phase]), INSTRUMENT.model_copy(deep=True))
    a0 = ref.structure.phases[0].cell.a.value
    ref.set_values({PARENT_A: _lamno3().cell.a.value * 1.001})
    assert ref.structure.phases[0].cell.a.value == pytest.approx(a0 * 1.001, rel=1e-12)
    ParameterTable(ref.structure, INSTRUMENT)    # and the table accepts the pair


def test_the_drift_refusal_names_both_sides_and_prints_plain_floats():
    phase = _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase.model_copy(deep=True)
    phase.parent_cell.cell.a.value *= 1.001
    with pytest.raises(ValueError) as caught:
        ParameterTable(Structure(phases=[phase]), INSTRUMENT)
    message = str(caught.value)
    assert "np.float64" not in message
    assert "cannot tell which was edited" in message and "set_values" in message


# ---------------------------------------------------------------------------
# a freed strain stays where the child's metric is positive definite
# ---------------------------------------------------------------------------
def test_a_freed_strain_is_bounded_where_the_metric_stays_positive_definite():
    table = _cm_table()
    table.set_vary([STRAIN_0], True)
    lo, hi = table.bounds()
    i = table.free_paths.index(STRAIN_0)
    assert np.isfinite(lo[i]) and lo[i] == -hi[i] and hi[i] > 0
    # the parent is orthorhombic, so its cosine matrix is the identity
    e = np.asarray(table._cell_blocks[0].basis[0])
    for sign in (1.0, -1.0):
        assert np.linalg.eigvalsh(np.eye(3) + 2.0 * sign * hi[i] * e)[0] > 0.0
    # a held strain carries no bound: nothing moves it
    table.set_vary([STRAIN_0], False)
    assert STRAIN_0 not in table.free_paths


def test_the_strain_bound_is_the_weyl_box_less_a_numerical_floor():
    """The bound is arithmetic, not a chosen fraction (#1224): Weyl's box
    λ_min(C)/(2·n·‖E‖₂), a relative ``PARENT_STRAIN_PD_MARGIN`` inside it.
    The positive arm is the box's own edge, where this child's metric is
    singular, so the floor is what keeps the bound inside the lattices."""
    from rietx.params.vector import PARENT_STRAIN_PD_MARGIN

    table = _cm_table()
    table.set_vary([STRAIN_0], True)
    hi = table.bounds()[1][table.free_paths.index(STRAIN_0)]
    e = np.asarray(table._cell_blocks[0].basis[0])
    n = len(table._cell_blocks[0].basis)
    box = 1.0 / (2.0 * n * float(np.max(np.abs(np.linalg.eigvalsh(e)))))  # C = I here
    assert hi == pytest.approx((1.0 - PARENT_STRAIN_PD_MARGIN) * box, rel=1e-14)
    edge = min(np.linalg.eigvalsh(np.eye(3) + 2.0 * s * box * e)[0] for s in (1.0, -1.0))
    assert abs(edge) < 1e-14                      # the box's edge: a singular metric
    at_bound = min(np.linalg.eigvalsh(np.eye(3) + 2.0 * s * hi * e)[0] for s in (1.0, -1.0))
    assert at_bound >= 0.5 * PARENT_STRAIN_PD_MARGIN  # the bound: positive definite


def test_a_stored_strain_past_the_cone_is_refused_by_name():
    phase = _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase.model_copy(deep=True)
    phase.parent_cell.strain[0].value = 5.0
    with pytest.raises(ValueError, match=r"parent_cell\.strain .* not positive definite"):
        ParameterTable(Structure(phases=[phase]), INSTRUMENT)


def test_a_caller_bound_on_a_strain_is_kept_where_tighter():
    phase = _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase.model_copy(deep=True)
    phase.parent_cell.strain[0].min, phase.parent_cell.strain[0].max = -1e-3, 2e-3
    table = ParameterTable(Structure(phases=[phase]), INSTRUMENT)
    table.set_vary([STRAIN_0], True)
    lo, hi = table.bounds()
    assert lo[0] == -1e-3 and hi[0] == 2e-3


# ---------------------------------------------------------------------------
# the strain basis is built from one invariant basis of the parent
# ---------------------------------------------------------------------------
def test_strain_basis_asks_the_parents_invariant_basis_once(monkeypatch):
    """Rebuilt per axis pair it was 0.24 s a call on a cubic parent, and
    ``ParameterTable`` calls it on every build."""
    calls = []
    real = metric.invariant_metric_basis
    monkeypatch.setattr(metric, "invariant_metric_basis",
                        lambda rotations: calls.append(len(rotations)) or real(rotations))
    parent = sym.get_spacegroup("P m -3 m")
    child = sym.get_spacegroup("P 4/m m m")
    basis = metric.strain_basis(metric.rotations_of(parent),
                                metric.in_parent_basis(np.eye(3), metric.rotations_of(child)),
                                {"alpha": 90.0, "beta": 90.0, "gamma": 90.0})
    assert len(basis) == 1
    assert len(calls) <= 2          # the parent's, and the child's


# ---------------------------------------------------------------------------
# each strain lies in one Γ irrep of the parent's point group
# ---------------------------------------------------------------------------
# The irreps of a symmetric second-rank tensor, written out by hand in the
# parent's Cartesian frame (x ∥ a, z ∥ a × b) as orthonormal bases of each
# irrep's subspace, never from rietx's irreps.  Each label is the row of
# Prince (2004), *Mathematical Techniques in Crystallography and Materials
# Science*, 3rd ed., pp. 34-37, whose characters the subspace carries under
# the group generated by that book's printed generators
# (test_the_hand_written_strain_irreps_carry_the_printed_characters).
def _sym_unit(i, j):
    m = np.zeros((3, 3))
    m[i, j] = m[j, i] = 1.0
    return m / np.linalg.norm(m)


_XX_YY = np.diag([1.0, -1.0, 0.0]) / np.sqrt(2)
_IN_PLANE = np.diag([1.0, 1.0, 0.0]) / np.sqrt(2)
_ZZ = np.diag([0.0, 0.0, 1.0])
STRAIN_IRREPS = {
    "m-3m": {"A1g": [np.eye(3) / np.sqrt(3)],
             "Eg": [_XX_YY, np.diag([1.0, 1.0, -2.0]) / np.sqrt(6)],
             "T2g": [_sym_unit(0, 1), _sym_unit(0, 2), _sym_unit(1, 2)]},
    "4/mmm": {"A1g": [_IN_PLANE, _ZZ], "B1g": [_XX_YY], "B2g": [_sym_unit(0, 1)],
              "Eg": [_sym_unit(0, 2), _sym_unit(1, 2)]},
    "6/mmm": {"A1g": [_IN_PLANE, _ZZ], "E2g": [_XX_YY, _sym_unit(0, 1)],
              "E1g": [_sym_unit(0, 2), _sym_unit(1, 2)]},
}

# Prince pp. 34 and 36: the generators, Cartesian; and pp. 34, 35, 37: each
# row's characters on the classes of those generators, in their order.  The
# 6/mmm and m-3m generators' third member and the 4/mmm third are mirrors:
# 6/mmm's ⟂ a (its class is 3σd or 3σv, where E1g and E2g both read 0), the
# m-3m one x ↔ y (6σd), the 4/mmm one ⟂ a (taken as 2σv, so B1g is the strain
# that mirror keeps and B2g the one it reverses).
_S3 = np.sqrt(3) / 2
PRINTED = {
    "m-3m": ([[[0, 1, 0], [-1, 0, 0], [0, 0, 1]], [[0, 1, 0], [0, 0, 1], [1, 0, 0]],
              [[0, 1, 0], [1, 0, 0], [0, 0, 1]]], 48,          # 6C4, 8C3, 6σd
             {"A1g": (1, 1, 1), "Eg": (0, -1, 0), "T2g": (-1, 0, 1)}),
    "4/mmm": ([[[0, 1, 0], [-1, 0, 0], [0, 0, 1]], [[1, 0, 0], [0, 1, 0], [0, 0, -1]],
               [[-1, 0, 0], [0, 1, 0], [0, 0, 1]]], 16,        # 2C4, σh, 2σv
              {"A1g": (1, 1, 1), "B1g": (-1, 1, 1), "B2g": (-1, 1, -1),
               "Eg": (0, -2, 0)}),
    "6/mmm": ([[[0.5, _S3, 0], [-_S3, 0.5, 0], [0, 0, 1]], [[1, 0, 0], [0, 1, 0], [0, 0, -1]],
               [[-1, 0, 0], [0, 1, 0], [0, 0, 1]]], 24,        # 2C6, σh, a mirror
              {"A1g": (1, 1, 1), "E1g": (1, -2, 0), "E2g": (-1, 2, 0)}),
}

# Each parent in its tabulated setting with x ∥ a, z ∥ a × b: the columns of
# FRAME are a, b, c at unit length, so E_cart = N⁻ᵀ·E·N⁻¹ (metric module).
_CUBIC_FRAME = np.eye(3)
_HEX_FRAME = np.array([[1.0, -0.5, 0.0], [0.0, _S3, 0.0], [0.0, 0.0, 1.0]])
_DIAGONAL = [[1, 1, 0], [-1, 1, 0], [0, 0, 1]]          # (a−b, a+b, c)
_DIAGONAL_TOO = [[1, -1, 0], [1, 1, 0], [0, 0, 1]]      # (a+b, −a+b, c)
_ORTHOHEX = [[1, 1, 0], [0, 2, 0], [0, 0, 1]]           # (a, a+2b, c)
_SAME = np.eye(3, dtype=int).tolist()
_P_NAME = {str(_DIAGONAL): "a-b,a+b,c", str(_DIAGONAL_TOO): "a+b,-a+b,c",
           str(_ORTHOHEX): "a,a+2b,c", str(_SAME): "a,b,c"}
STRAIN_CHILDREN = [
    # parent, its point group, the child, P, the number of strains
    ("P m -3 m", "m-3m", "P 4/m m m", _SAME, 1),
    ("P m -3 m", "m-3m", "C m m m", _DIAGONAL, 2),
    ("P m -3 m", "m-3m", "C 1 2/m 1", _DIAGONAL, 3),
    ("P m -3 m", "m-3m", "C 1 2/m 1", _DIAGONAL_TOO, 3),
    ("P m -3 m", "m-3m", "P -1", _SAME, 5),
    ("P 4/m m m", "4/mmm", "C m m m", _DIAGONAL, 1),
    ("P 4/m m m", "4/mmm", "C 1 2/m 1", _DIAGONAL, 2),
    ("P 4/m m m", "4/mmm", "C 1 2/m 1", _DIAGONAL_TOO, 2),
    ("P 4/m m m", "4/mmm", "P 1 2/m 1", _SAME, 2),
    ("P 4/m m m", "4/mmm", "P -1", _SAME, 4),
    ("P 6/m m m", "6/mmm", "C m m m", _ORTHOHEX, 1),
    ("P 6/m m m", "6/mmm", "C 1 2/m 1", _ORTHOHEX, 2),
    ("P 6/m m m", "6/mmm", "P -1", _SAME, 4),
]


def _irreps_in(e_cart, point_group, tol=1e-9):
    """The labels whose subspace holds a non-zero part of ``e_cart``."""
    return {label for label, basis in STRAIN_IRREPS[point_group].items()
            if np.sqrt(sum(np.sum(b * e_cart) ** 2 for b in basis)) > tol}


def _cartesian_strains(parent, child, p, point_group):
    frame = _HEX_FRAME if point_group == "6/mmm" else _CUBIC_FRAME
    angles = {"alpha": 90.0, "beta": 90.0,
              "gamma": 120.0 if point_group == "6/mmm" else 90.0}
    basis = metric.strain_basis(
        metric.rotations_of(sym.get_spacegroup(parent)),
        metric.in_parent_basis(np.array(p), metric.rotations_of(sym.get_spacegroup(child))),
        angles)
    inv = np.linalg.inv(frame)
    return [inv.T @ e @ inv for e in basis]


@pytest.mark.parametrize("parent, point_group, child, p, n_strain", STRAIN_CHILDREN,
                         ids=[f"{c[1]}>{c[2].replace(' ', '')}:{_P_NAME[str(c[3])]}"
                              for c in STRAIN_CHILDREN])
def test_each_strain_lies_in_one_gamma_irrep_of_the_parent(
        parent, point_group, child, p, n_strain):
    strains = _cartesian_strains(parent, child, p, point_group)
    assert len(strains) == n_strain
    for e in strains:
        found = _irreps_in(e, point_group)
        assert len(found) == 1 and "A1g" not in found, (child, p, found)


def test_a_basis_mixing_b1g_and_b2g_is_caught():
    """The positive arm: the P-1 child of P4/mmm turned 45° between its B1g and
    B2g strains, still an orthonormal basis of the same space, fails."""
    strains = _cartesian_strains("P 4/m m m", "P -1", _SAME, "4/mmm")
    (b1g,) = [e for e in strains if _irreps_in(e, "4/mmm") == {"B1g"}]
    (b2g,) = [e for e in strains if _irreps_in(e, "4/mmm") == {"B2g"}]
    for turned in ((b1g + b2g) / np.sqrt(2), (b1g - b2g) / np.sqrt(2)):
        assert _irreps_in(turned, "4/mmm") == {"B1g", "B2g"}


# ---------------------------------------------------------------------------
# review of #1533, follow-up 4: the inverse of child_metric is public
# ---------------------------------------------------------------------------
_STRAIN_PARENT_CELLS = {"m-3m": (4.0, 4.0, 4.0, 90.0, 90.0, 90.0),
                        "4/mmm": (4.0, 4.0, 6.0, 90.0, 90.0, 90.0),
                        "6/mmm": (3.2, 3.2, 5.2, 90.0, 90.0, 120.0)}


def _strain_case(parent, child, p):
    fixed = sym.cell_constraints(sym.get_spacegroup(parent)).fixed_angles
    basis = metric.strain_basis(
        metric.rotations_of(sym.get_spacegroup(parent)),
        metric.in_parent_basis(np.array(p), metric.rotations_of(sym.get_spacegroup(child))),
        fixed)
    return basis, fixed


@pytest.mark.parametrize("parent, point_group, child, p, n_strain", STRAIN_CHILDREN,
                         ids=[f"{c[1]}>{c[2].replace(' ', '')}:{_P_NAME[str(c[3])]}"
                              for c in STRAIN_CHILDREN])
def test_strain_amplitudes_inverts_child_metric(parent, point_group, child, p, n_strain):
    """``metric.strain_amplitudes`` reads back the amplitudes ``child_metric`` was given.

    Yue's review of #1533, follow-up 4: one public inverse, so no builder of a
    ``ParentCell`` reaches ``metric``'s private frame.  Amplitudes of ±1 % to
    ±5 % on the thirteen children of three parents (the hexagonal ones through
    the fixed γ = 120°), back to 1e-15, with a residual at rounding.
    """
    basis, fixed = _strain_case(parent, child, p)
    assert len(basis) == n_strain
    cell = _STRAIN_PARENT_CELLS[point_group]
    stated = 0.01 * (np.arange(n_strain) + 1) * (-1.0) ** np.arange(n_strain)
    amplitudes, residual = metric.strain_amplitudes(
        cell, p, metric.child_metric(cell, p, stated, basis), basis, fixed)
    np.testing.assert_allclose(amplitudes, stated, rtol=0, atol=1e-15)
    assert residual < 1e-15


def test_strain_amplitudes_reports_what_its_basis_cannot_reach():
    """The likeliest misuse, reading the amplitudes and not the residual.

    Each arm still returns amplitudes, and the residual is what says they do not
    reproduce the child: a shear the tetragonal child forbids (1e-3), the
    hexagonal parent's γ = 120° left out of ``fixed_angles`` (the basis is then
    projected in the wrong frame), and a parent cell other than the child's.
    The positive arm is the round trip above, residual under 1e-15.  A singular
    P is refused before any work.
    """
    cube = (4.0, 4.0, 4.0, 90.0, 90.0, 90.0)
    basis, fixed = _strain_case("P m -3 m", "P 4/m m m", _SAME)
    g = metric.child_metric(cube, _SAME, [0.01], basis)
    sheared = g.copy()
    sheared[0, 1] = sheared[1, 0] = 16.0 * 0.002
    amplitudes, residual = metric.strain_amplitudes(cube, _SAME, sheared, basis, fixed)
    assert amplitudes == pytest.approx([0.01]) and residual == pytest.approx(1e-3)
    _, residual = metric.strain_amplitudes((4.04, *cube[1:]), _SAME, g, basis, fixed)
    assert residual > 1e-3

    hexagonal = _STRAIN_PARENT_CELLS["6/mmm"]
    basis, fixed = _strain_case("P 6/m m m", "C m m m", _ORTHOHEX)
    g = metric.child_metric(hexagonal, _ORTHOHEX, [0.01], basis)
    amplitudes, residual = metric.strain_amplitudes(hexagonal, _ORTHOHEX, g, basis)
    assert residual > 1e-4 and abs(amplitudes[0] - 0.01) > 1e-4
    _, residual = metric.strain_amplitudes(hexagonal, _ORTHOHEX, g, basis, fixed)
    assert residual < 1e-15

    with pytest.raises(ValueError, match="p_matrix must be a non-singular 3x3"):
        metric.strain_amplitudes(cube, np.zeros((3, 3)), g, basis, fixed)


def _closure(generators):
    group = {tuple(np.round(np.eye(3), 9).ravel()): np.eye(3)}
    frontier = [np.eye(3)]
    while frontier:
        g = frontier.pop()
        for r in generators:
            h = r @ g
            key = tuple(np.round(h, 9).ravel())
            if key not in group:
                group[key] = h
                frontier.append(h)
    return list(group.values())


@pytest.mark.parametrize("point_group", sorted(STRAIN_IRREPS))
def test_the_hand_written_strain_irreps_carry_the_printed_characters(point_group):
    """Each subspace is closed under the group, its character is a multiple
    of one irreducible character (Σ χ²/|G| = copies², χ(E) = copies·dim), the
    subspaces' characters are mutually orthogonal, and on the printed
    generators each reads its printed row."""
    generators, order, rows = PRINTED[point_group]
    generators = [np.asarray(g, dtype=float) for g in generators]
    group = _closure(generators)
    assert len(group) == order
    irreps = STRAIN_IRREPS[point_group]
    flat = [b for basis in irreps.values() for b in basis]
    assert np.allclose([[np.sum(x * y) for y in flat] for x in flat], np.eye(6))

    def character(basis, r):
        return sum(np.sum(b * (r @ b @ r.T)) for b in basis)

    chars = {}
    for label, basis in irreps.items():
        for r in generators:
            for b in basis:
                image = r @ b @ r.T
                assert np.allclose(sum(np.sum(c * image) * c for c in basis), image)
        chars[label] = np.array([character(basis, r) for r in group])
        copies = 2 if label == "A1g" and len(basis) == 2 else 1
        assert np.isclose(chars[label] @ chars[label] / order, copies ** 2)
        assert np.allclose([character(basis, r) / copies for r in generators], rows[label])
    for x, y in itertools.combinations(chars, 2):
        assert np.isclose(chars[x] @ chars[y], 0.0)


# ---------------------------------------------------------------------------
# PARENT_STRAIN_HELD: the hold under the cell glob is said aloud
# ---------------------------------------------------------------------------
def _small_pattern() -> PatternData:
    phase = _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase
    ref = rx.Refinement(Structure(phases=[phase.model_copy(deep=True)]),
                        INSTRUMENT.model_copy(deep=True))
    tt = np.arange(10.0, 40.0, 0.04)
    y = np.asarray(ref.predict(tt))
    return PatternData(two_theta=tt.tolist(),
                       intensity=(y / y.max() * 5e3 + 30.0).tolist())


def _held_findings(turn_on):
    phase = _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase
    ref = rx.Refinement(Structure(phases=[phase.model_copy(deep=True)]),
                        INSTRUMENT.model_copy(deep=True))
    ref.set_values({STRAIN_0: SEED})
    plan = rx.RefinementPlan(stages=[
        rx.Stage(name="scale", turn_on=["phases.*.scale"]),
        rx.Stage(name="cell", turn_on=turn_on, max_iter=5)])
    result = ref.fit(_small_pattern(), plan=plan, telemetry=False)
    return [d for d in result.diagnostics if d.code == "PARENT_STRAIN_HELD"]


def test_the_cell_glob_leaves_a_strain_held_and_says_so():
    (finding,) = _held_findings(["phases.*.scale", "phases.*.cell.*"])
    assert finding.level == "info"
    assert finding.where == [STRAIN_0]
    assert "set_values" in finding.suggestion and "phases.*.parent_cell.strain.*" in finding.suggestion


def test_naming_the_strain_silences_it_and_so_does_a_stage_with_no_edges():
    assert _held_findings(["phases.*.scale", "phases.*.cell.*",
                           "phases.*.parent_cell.strain.*"]) == []
    assert _held_findings(["phases.*.scale"]) == []


JOINT_WAVELENGTHS = ((1.540598, 10.0, 40.0), (0.7093, 5.0, 20.0))


@functools.lru_cache(maxsize=1)
def _joint_patterns() -> tuple[PatternData, ...]:
    phase = _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase
    out = []
    for wavelength, lo, hi in JOINT_WAVELENGTHS:
        inst = Instrument(source=Source(lines=[EmissionLine(wavelength=wavelength)]))
        y = np.asarray(rx.Refinement(Structure(phases=[phase.model_copy(deep=True)]),
                                     inst).predict(np.arange(lo, hi, 0.04)))
        out.append(PatternData(two_theta=np.arange(lo, hi, 0.04).tolist(),
                               intensity=(y / y.max() * 5e3 + 30.0).tolist()))
    return tuple(out)


def _joint_held(stages, declare=None):
    from rietx.joint import JointRefinement

    phase = _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase
    seeded = rx.Refinement(Structure(phases=[phase.model_copy(deep=True)]),
                           INSTRUMENT.model_copy(deep=True))
    seeded.set_values({STRAIN_0: SEED})
    instruments = [Instrument(source=Source(lines=[EmissionLine(wavelength=w)]))
                   for w, _, _ in JOINT_WAVELENGTHS]
    joint = JointRefinement(seeded.structure, instruments, declare=declare)
    plan = rx.RefinementPlan(stages=[rx.Stage(name=n, turn_on=g, max_iter=5)
                                     for n, g in stages])
    result = joint.fit(list(_joint_patterns()), plan=plan, telemetry=False)
    return [d for d in result.diagnostics if d.code == "PARENT_STRAIN_HELD"]


def test_a_joint_fit_says_the_strain_was_held_too():
    """``PARENT_STRAIN_HELD`` on a joint fit, both of its readings (#1108 round 7).

    Shared edges arrive bare, and the first arm fails without the call in
    ``joint.py``.  Edges made per pattern arrive as
    ``pattern.h.phases.0.parent_cell.cell.a``, and the second arm fails without
    the ``pattern.h.`` stripping.  It is stripped twice, by ``joint.py``'s
    ``_unscoped`` and by the helper itself, so either alone keeps it green
    (measured: removing the call, or both strippings, turns this red).
    Freeing the strain silences it.
    """
    scale, cell = ["phases.*.scale"], ["phases.*.scale", "phases.*.cell.*"]
    (shared,) = _joint_held([("scale", scale), ("cell", cell)])
    assert shared.where == [STRAIN_0] and shared.level == "info"
    per_pattern = rx.Declaration(per_pattern=["phases.*.parent_cell.cell.*"])
    (earlier,) = _joint_held([("cell", cell), ("scale", scale)], per_pattern)
    assert earlier.where == [STRAIN_0]
    assert _joint_held([("scale", scale),
                        ("cell", cell + ["phases.*.parent_cell.strain.*"])]) == []


def _cell_glob_findings(phase, glob):
    from rietx.refine import _site_glob_diagnostics

    ref = rx.Refinement(Structure(phases=[phase.model_copy(deep=True)]),
                        INSTRUMENT.model_copy(deep=True))
    table = ParameterTable(ref.structure, ref.instrument)
    return _site_glob_diagnostics([rx.Stage(name="cell", turn_on=[glob])],
                                  table, {})


def test_a_cell_glob_that_frees_nothing_is_reported_on_a_parent_cell_phase():
    """``phases.0.cell.*`` reaches only derived rows here, and says so (#1108).

    The literal and the site glob were reported already; the cell glob was the
    one spelling that froze the run silently.  The suggestion names the glob
    that works.
    """
    phase = _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase
    (found,) = _cell_glob_findings(phase, "phases.0.cell.*")
    assert found.code == "STAGE_PATH_NOT_FREE" and found.where == ["phases.0.cell.*"]
    assert "phases.0.parent_cell.cell.*" in found.suggestion
    # a glob over every phase stays unchecked, as it is for sites
    assert not _cell_glob_findings(phase, "phases.*.cell.*")


def test_a_stage_naming_the_cell_both_ways_is_answered_and_stays_silent():
    """``phases.0.cell.*`` beside ``phases.0.parent_cell.cell.*`` frees the cell.

    Round 6 of #1108's review: the stage got the parent's edges, and the
    warning's own suggestion named the glob it already carried.  As for the
    ``biso``/``adp.*`` pair, either spelling answers the other, but only where
    the parent's glob frees a row: beside a parent angle the parent's group
    fixes it still fires, so the silence is the freed edge's, not the name's.
    """
    from rietx.refine import _site_glob_diagnostics

    phase = _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase
    ref = rx.Refinement(Structure(phases=[phase.model_copy(deep=True)]),
                        INSTRUMENT.model_copy(deep=True))
    table = ParameterTable(ref.structure, ref.instrument)

    def findings(*globs):
        return _site_glob_diagnostics([rx.Stage(name="cell", turn_on=list(globs))],
                                      table, {})

    assert findings("phases.0.cell.*", "phases.0.parent_cell.cell.*") == []
    assert findings("phases.0.cell.*", "phases.*.parent_cell.cell.*") == []
    (found,) = findings("phases.0.cell.*", "phases.0.parent_cell.cell.alpha")
    assert found.code == "STAGE_PATH_NOT_FREE" and found.where == ["phases.0.cell.*"]
    # the verb a user calls, which reads the same helper
    import warnings

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        freed = ref.set_vary(["phases.0.cell.*", "phases.0.parent_cell.cell.*"])
    assert PARENT_A in freed
    assert not [w for w in caught if "nothing was freed" in str(w.message)]
    with pytest.warns(UserWarning, match="nothing was freed"):
        ref.set_vary(["phases.0.cell.*"])


def test_the_gui_names_the_derivation_as_what_holds_a_parent_cell_childs_cell():
    """``held_causes`` explains a derived cell by ``parent_cell`` (#1108's review).

    Before, a child stated through its parent under a named symbol had its
    locked cell explained by its own group's ties ("b follows a"), which the
    table never asks; and an unnamed child's group has no cell constraints at
    all, so the whole phase, atoms included, went unexplained.  The parent's
    rows take the parent's setting, which is what does constrain them.
    """
    from rietx.gui import symmetry as gui_symmetry

    _, through = _restated("P 63/m m c", (3.2, 3.2, 5.2, 90.0, 90.0, 120.0))
    causes = gui_symmetry.held_causes(Structure(phases=[through]))
    for name in CELL_NAMES:
        assert "Phase.parent_cell" in causes[f"phases.0.cell.{name}"]
        assert "phases.0.parent_cell.cell.*" in causes[f"phases.0.cell.{name}"]
    assert "follows a" not in causes["phases.0.cell.b"]
    assert "strain" not in causes["phases.0.cell.b"]             # P = I: no strain
    assert causes["phases.0.parent_cell.cell.b"] == "P 63/m m c is hexagonal, so b follows a"
    assert "γ is fixed at 120°" in causes["phases.0.parent_cell.cell.gamma"]

    phase = _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase
    structure = Structure(phases=[phase])
    causes = gui_symmetry.held_causes(structure)
    assert "phases.0.parent_cell.strain.*" in causes["phases.0.cell.alpha"]
    assert "α is fixed at 90°" in causes["phases.0.parent_cell.cell.alpha"]
    assert any(".atoms." in path for path in causes)
    assert set(causes) <= {e.path for e in ParameterTable(structure, INSTRUMENT).entries}


@pytest.mark.parametrize("writer", [
    "rietx.io.projects.gsas:write_gsas_exp",
    "rietx.io.projects.gsas2:write_gsas2_phase_cif",
    "rietx.io.projects.topas:write_topas_inp",
    "rietx.io.projects.fullprof:write_fullprof_pcr",
])
def test_a_project_writer_refuses_a_parent_cell_phase_by_name(writer, tmp_path):
    """No foreign format states a cell through its parent (#1108's review).

    A plain-symbol child is the case the group refusals miss: ``P n m a``
    through itself wrote with no refusal, and TOPAS got ``a ! 5.7``, the
    parent's edges gone.  ``refuse_distortion_modes`` is the precedent, and the
    way out its message names writes the cell as it stands.
    """
    import importlib

    module, name = writer.split(":")
    write = getattr(importlib.import_module(module), name)
    _, through = _restated("P n m a", (5.7, 7.7, 5.5, 90.0, 90.0, 90.0))
    with pytest.raises(ValueError, match=r"derived from its parent's \(Phase\.parent_cell"):
        write(Structure(phases=[through]), tmp_path / "out")
    assert not (tmp_path / "out").exists()
    plain = through.model_copy(update={"parent_cell": None})
    write(Structure(phases=[plain]), tmp_path / "out")


def test_a_cell_glob_on_an_ordinary_phase_is_silent_unless_it_reaches_only_fixed_rows():
    """The rule is the phase's, not the parent cell's: ``cell.*`` frees ``a``;
    ``cell.al*`` on an orthorhombic phase reaches only symmetry-fixed angles."""
    phase = _lamno3()
    assert not _cell_glob_findings(phase, "phases.0.cell.*")
    (found,) = _cell_glob_findings(phase, "phases.0.cell.al*")
    assert found.code == "STAGE_PATH_NOT_FREE"
    assert "parent_cell" not in found.suggestion


def test_zero_is_stationary_only_while_the_atoms_keep_the_parents_symmetry():
    """The strain's odd part is rounding on the parent's positions and ~1e-3 of
    the peak once one coordinate sits off them (measured 8.4e-14 and 2.0e-3 at
    h = 1e-4), which the ``PARENT_STRAIN_HELD`` text states."""
    phase = _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase
    tt = np.arange(10.0, 110.0, 0.01)

    def pattern(s, extra):
        ref = rx.Refinement(Structure(phases=[phase.model_copy(deep=True)]),
                            INSTRUMENT.model_copy(deep=True))
        ref.set_values({"phases.0.parent_cell.strain.0": s, **extra})
        return np.asarray(ref.predict(tt))

    def odd(extra):
        h = 1e-4
        return (np.abs(pattern(h, extra) - pattern(-h, extra)).max()
                / pattern(0.0, extra).max())

    assert odd({}) < 1e-10
    assert odd({"phases.0.atoms.2.dof.2": 0.01}) > 1e-4
