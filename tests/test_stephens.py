"""Stephens (1999) anisotropic strain: the rank-4 symmetry-allowed subspace.

The reference values are Stephens' Table 1 (J. Appl. Cryst. 32, 281): the
number of independent S_HKL per Laue class, and the published monomial
combinations for the high-symmetry classes.  Two property tests check the
algebra independently of any table — every basis vector must be *exactly*
fixed by every operator (integer arithmetic, no tolerance), and the dimension
must equal the character-theory count ⟨χ₄(R)⟩ for the degree-4 symmetric power
of the reciprocal-space action.

The isotropic limit gets its own test: M² lies in the allowed subspace for
*every* group by construction, and evaluating it must return exactly 1/d⁴.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from rietx import Declaration, Instrument, JointRefinement, PatternData, Refinement
from rietx.crystallography.lattice import d_spacings
from rietx.crystallography.stephens import (
    S_EXPONENTS,
    S_NAMES,
    isotropic_coefficients,
    monomial_matrix,
    sigma2_m,
    stephens_basis,
    strain_basis,
    strain_width_deg,
)
from rietx.crystallography.symmetry import (
    generate_reflections,
    get_spacegroup,
    rotation_matrices,
)
from rietx.model.forward import compile_model
from rietx.optimize.least_squares import _make_jacobian, _make_residual
from rietx.params.vector import ParameterTable
from rietx.schemas.common import Parameter
from rietx.schemas.structure import (
    Atom,
    Cell,
    Phase,
    StephensStrain,
    Structure,
)
from rietx.strategy.staged import RefinementPlan, Stage
from rietx.viz.plots import plot_result

OUT = Path(__file__).parent / "output"

# (space group, Laue class, number of independent S_HKL) — Stephens Table 1
DIMENSIONS = [
    ("P m -3 m", "m-3m", 2),
    ("F d -3 m", "m-3m", 2),
    ("P m -3", "m-3", 2),
    ("P 6/m m m", "6/mmm", 3),
    ("P 6_3/m m c", "6/mmm", 3),
    ("P 6/m", "6/m", 3),
    ("P -3 m 1", "-3m1", 4),
    ("P -3 1 m", "-31m", 4),
    ("R -3 c", "-3m", 4),
    ("P -3", "-3", 5),
    ("P 4/m m m", "4/mmm", 4),
    ("I 4_1/a m d", "4/mmm", 4),
    ("P 4/m", "4/m", 5),
    ("P m m m", "mmm", 6),
    ("P b c a", "mmm", 6),
    ("P 1 2/m 1", "2/m", 9),
    ("P 1 21/c 1", "2/m", 9),
    ("P -1", "-1", 15),
    ("P 1", "-1", 15),
]


@pytest.mark.parametrize("symbol,laue,dim", DIMENSIONS)
def test_dimension_matches_stephens_table1(symbol, laue, dim):
    assert len(stephens_basis(symbol)) == dim, laue


def test_component_names_track_exponents():
    assert len(S_EXPONENTS) == 15
    assert all(sum(e) == 4 for e in S_EXPONENTS)
    assert S_NAMES[0] == "s400" and S_NAMES[-1] == "s004"
    assert len(set(S_NAMES)) == 15


@pytest.mark.parametrize("symbol", [s for s, _, _ in DIMENSIONS])
def test_basis_vectors_are_exactly_invariant(symbol):
    """Property: f(Rᵀh) = f(h) for every operator, on integer hkl, exactly."""
    basis = stephens_basis(symbol)
    rots = np.rint(rotation_matrices(get_spacegroup(symbol))).astype(np.int64)
    rng = np.random.default_rng(0)
    hkl = rng.integers(-4, 5, size=(40, 3))
    mono = monomial_matrix(hkl)
    for row in basis:
        base = mono @ row.astype(np.float64)
        for r in rots:
            imaged = monomial_matrix(hkl @ r) @ row.astype(np.float64)
            assert np.array_equal(imaged, base)


@pytest.mark.parametrize("symbol,laue,dim", DIMENSIONS)
def test_dimension_matches_character_count(symbol, laue, dim):
    """dim = ⟨χ₄(R)⟩ over the group, from the cycle-index (Molien) character
    of the 4th symmetric power — an independent count of the same subspace."""
    rots = np.rint(rotation_matrices(get_spacegroup(symbol))).astype(np.int64)
    uniq = {tuple(r.T.ravel().tolist()): r.T for r in rots}
    total = 0.0
    for m in uniq.values():
        p = [float(np.trace(np.linalg.matrix_power(m, n))) for n in range(1, 5)]
        # Newton's identity for the complete homogeneous symmetric polynomial
        # h₄ of the eigenvalues = χ of the 4th symmetric power
        h = [1.0, p[0]]
        h.append((h[1] * p[0] + p[1]) / 2.0)
        h.append((h[2] * p[0] + h[1] * p[1] + p[2]) / 3.0)
        h.append((h[3] * p[0] + h[2] * p[1] + h[1] * p[2] + p[3]) / 4.0)
        total += h[4]
    assert round(total / len(uniq)) == dim


def _named(row):
    return {S_NAMES[i]: int(v) for i, v in enumerate(row) if v}


def test_published_patterns_cubic_and_hexagonal():
    """The combinations Stephens tabulates for m-3m and 6/mmm."""
    cubic = [_named(r) for r in stephens_basis("P m -3 m")]
    assert {"s220": 1, "s202": 1, "s022": 1} in cubic
    assert {"s400": 1, "s040": 1, "s004": 1} in cubic

    hexagonal = [_named(r) for r in stephens_basis("P 6/m m m")]
    assert {"s400": 1, "s310": 2, "s220": 3, "s130": 2, "s040": 1} in hexagonal
    assert {"s202": 1, "s112": 1, "s022": 1} in hexagonal
    assert {"s004": 1} in hexagonal


def test_orthorhombic_basis_is_the_six_even_monomials():
    rows = [_named(r) for r in stephens_basis("P m m m")]
    assert sorted(rows, key=lambda d: sorted(d)) == sorted(
        [{n: 1} for n in ("s400", "s040", "s004", "s220", "s202", "s022")],
        key=lambda d: sorted(d))


def test_basis_is_deterministic():
    a = stephens_basis("P 1 21/c 1")
    b = strain_basis(rotation_matrices(get_spacegroup("P 1 21/c 1")))
    assert np.array_equal(a, b)
    assert np.array_equal(a, stephens_basis("P 1 21/c 1"))


# ----------------------------------------------------------------------
# the isotropic limit
# ----------------------------------------------------------------------
CELLS = [
    (4.1568, 4.1568, 4.1568, 90.0, 90.0, 90.0),      # cubic  (LaB6)
    (3.142, 3.142, 4.766, 90.0, 90.0, 120.0),        # hexagonal (brucite)
    (9.4, 9.4, 6.9, 90.0, 90.0, 120.0),              # hexagonal (apatite)
    (5.1, 8.3, 12.7, 90.0, 103.4, 90.0),             # monoclinic
    (5.1, 8.3, 12.7, 87.0, 103.4, 96.0),             # triclinic
]


@pytest.mark.parametrize("cell", CELLS)
def test_isotropic_coefficients_reproduce_one_over_d4(cell):
    """σ²(M) at the isotropic limit must be exactly (ε·M)² = ε²/d⁴."""
    rng = np.random.default_rng(1)
    hkl = rng.integers(-5, 6, size=(60, 3))
    hkl = hkl[~np.all(hkl == 0, axis=1)]
    s = isotropic_coefficients(cell, microstrain=1.0)
    got = sigma2_m(monomial_matrix(hkl), s)
    d = d_spacings(hkl, *cell)
    assert np.allclose(got, 1.0 / d**4, rtol=1e-12)


@pytest.mark.parametrize("symbol,cell", [
    ("P m -3 m", CELLS[0]), ("P -3 m 1", CELLS[1]), ("P 6_3/m", CELLS[2]),
    ("P 1 21/c 1", CELLS[3]), ("P -1", CELLS[4]),
])
def test_isotropic_limit_lies_in_the_allowed_subspace(symbol, cell):
    """M² is a Laue invariant for *every* group, so the isotropic seed is
    reachable exactly — this is what makes it a legal starting point."""
    basis = stephens_basis(symbol).astype(np.float64)
    s = isotropic_coefficients(cell, microstrain=2000.0)
    coef, *_ = np.linalg.lstsq(basis.T, s, rcond=None)
    assert np.allclose(basis.T @ coef, s, atol=1e-9 * max(abs(s).max(), 1.0))


@pytest.mark.parametrize("cell", CELLS)
def test_isotropic_width_is_the_plain_tan_theta_law(cell):
    """At the isotropic limit Λ is the same for every reflection: it *is* the
    ``lor_strain`` column, which is why the two may not refine together."""
    rng = np.random.default_rng(2)
    hkl = rng.integers(-5, 6, size=(50, 3))
    hkl = hkl[~np.all(hkl == 0, axis=1)]
    d = d_spacings(hkl, *cell)
    lam = strain_width_deg(monomial_matrix(hkl), isotropic_coefficients(cell, 1500.0), d)
    assert np.allclose(lam, lam[0], rtol=1e-12)
    # ΔM/M = 1500e-6 ⇒ Λ = (180/π)·1500e-6 deg
    assert lam[0] == pytest.approx(np.degrees(1500e-6), rel=1e-12)


def test_zero_coefficients_give_zero_width_not_nan():
    """An all-zero block must be the exact identity (no broadening, no NaN);
    it is rejected at the point someone tries to *refine* it, not here."""
    hkl = np.array([[1, 0, 0], [1, 1, 1], [2, 0, 2]])
    d = d_spacings(hkl, *CELLS[0])
    lam = strain_width_deg(monomial_matrix(hkl), np.zeros(15), d)
    assert np.all(np.isfinite(lam))
    assert np.all(lam < 1e-12)


# ----------------------------------------------------------------------
# schema + parameter-table wiring
# ----------------------------------------------------------------------
def make_cell(cell6) -> Cell:
    a, b, c, al, be, ga = cell6
    return Cell(a=Parameter(value=a, min=0.1), b=Parameter(value=b, min=0.1),
                c=Parameter(value=c, min=0.1), alpha=Parameter(value=al),
                beta=Parameter(value=be), gamma=Parameter(value=ga))


def brucite(strain: StephensStrain | None = None, **kw) -> Phase:
    """Mg(OH)₂, P-3m1 — the acceptance material (4 Stephens DOFs)."""
    cell = make_cell(CELLS[1])
    return Phase(name="brucite", space_group="P -3 m 1", cell=cell,
                 atoms=[Atom(label="Mg", species="Mg", x=Parameter(value=0.0),
                             y=Parameter(value=0.0), z=Parameter(value=0.0)),
                        Atom(label="O", species="O", x=Parameter(value=1 / 3),
                             y=Parameter(value=2 / 3), z=Parameter(value=0.22))],
                 microstrain=strain, **kw)


def table_for(phase: Phase) -> ParameterTable:
    return ParameterTable(Structure(phases=[phase]), Instrument.bragg_brentano())


def test_absent_block_adds_no_paths():
    paths = {e.path for e in table_for(brucite()).entries}
    assert not any(".microstrain" in p for p in paths)


def test_dofs_and_ties_follow_the_laue_basis():
    t = table_for(brucite(StephensStrain.isotropic(1000.0, make_cell(CELLS[1]))))
    paths = [e.path for e in t.entries]
    assert [p for p in paths if p.startswith("phases.0.microstrain.dof.")] == [
        f"phases.0.microstrain.dof.{k}" for k in range(4)]  # P-3m1 → 4
    # the isotropic seed leaves the block to the plan (WP-2341), so a glob
    # frees exactly the four DOFs
    assert t.free_paths == []
    t.set_vary(["phases.*.microstrain.dof.*"], True)
    assert t.free_paths == [f"phases.0.microstrain.dof.{k}" for k in range(4)]
    # every component is either tied to the DOFs or locked at zero
    for name in S_NAMES:
        e = next(e for e in t.entries if e.path == f"phases.0.microstrain.{name}")
        assert (e.tie is not None) or (e.locked and e.value == 0.0)


@pytest.mark.parametrize("ppm", [-1000.0, math.nan, math.inf])
def test_a_number_that_is_no_strain_is_refused_by_name(ppm):
    """-1000 built the block of 1000, since the coefficients go as its square."""
    with pytest.raises(ValueError, match=r"^microstrain=.* in ppm, such as 1000"):
        StephensStrain.isotropic(ppm, make_cell(CELLS[1]))


def test_a_zero_strain_builds_the_zero_block():
    """A legal state, which ``Stage.strain_seed`` lifts before a fit."""
    assert set(StephensStrain.isotropic(0.0, make_cell(CELLS[1])).values()) == {0.0}


def test_decode_round_trips_the_isotropic_coefficients():
    block = StephensStrain.isotropic(1750.0, make_cell(CELLS[1]))
    t = table_for(brucite(block))
    values = t.decode(t.x0())
    got = np.array([values[f"phases.0.microstrain.{n}"] for n in S_NAMES])
    assert np.allclose(got, np.array(block.values()), rtol=1e-10)


def test_lor_strain_is_locked_by_a_microstrain_block():
    t = table_for(brucite(StephensStrain.isotropic(1000.0, make_cell(CELLS[1]))))
    e = next(e for e in t.entries if e.path == "phases.0.lor_strain")
    assert e.locked
    assert t.set_vary(["phases.*.lor_strain"], True) == []


def test_refining_lor_strain_alongside_a_block_is_rejected():
    with pytest.raises(ValueError, match="exactly degenerate"):
        brucite(StephensStrain.isotropic(1000.0, make_cell(CELLS[1])),
                lor_strain=Parameter(value=0.01, min=0.0, vary=True,
                                     transform="softplus"))


def test_out_of_subspace_coefficients_raise():
    s = list(StephensStrain.isotropic(1000.0, make_cell(CELLS[1])).values())
    s[S_NAMES.index("s013")] += 500.0  # not an allowed P-3m1 pattern
    with pytest.raises(ValueError, match="not compatible with the lattice symmetry"):
        table_for(brucite(StephensStrain.from_values(s, vary=True)))


def test_refining_an_all_zero_block_raises():
    with pytest.raises(ValueError, match="isotropic limit"):
        table_for(brucite(StephensStrain.from_values([0.0] * 15, vary=True)))
    # ... but an all-zero block that nobody frees is legal: it is the identity
    table_for(brucite(StephensStrain.from_values([0.0] * 15)))


def test_write_back_and_json_round_trip():
    structure = Structure(phases=[brucite(
        StephensStrain.isotropic(1200.0, make_cell(CELLS[1])))])
    before = np.array(structure.phases[0].microstrain.values())
    inst = Instrument.bragg_brentano()
    t = ParameterTable(structure, inst)
    t.set_vary(["phases.*.microstrain.dof.*"], True)
    theta = t.x0()
    theta[0] *= 1.5
    t.commit(theta)
    t.apply_to_models(structure, inst, stderr={"phases.0.microstrain.s400": 42.0})
    written = np.array(structure.phases[0].microstrain.values())
    assert not np.allclose(written, before)
    assert structure.phases[0].microstrain.s400.stderr == 42.0

    revived = Structure.model_validate_json(structure.model_dump_json())
    assert np.allclose(np.array(revived.phases[0].microstrain.values()), written)


# ----------------------------------------------------------------------
# forward model
# ----------------------------------------------------------------------
def _pattern(lo=10.0, hi=110.0, step=0.02) -> PatternData:
    grid = np.arange(lo, hi, step)
    return PatternData(two_theta=grid.tolist(),
                       intensity=np.zeros_like(grid).tolist())


def _compiled(strain: StephensStrain | None, *, free: list[str] | None = None):
    structure = Structure(phases=[brucite(strain)])
    structure.phases[0].scale.value = 1e-2
    inst = Instrument.debye_scherrer(wavelength=1.5406)
    inst.profile.w.value = 5e-3
    table = ParameterTable(structure, inst)
    table.set_vary(["*"], False)
    for path in free or []:
        assert table.set_vary([path], True), path
    model = compile_model(structure, inst, _pattern(), mode="rietveld",
                          moving_paths=set(table.moving_paths))
    return model, table


def test_absent_and_zero_blocks_are_bit_identical():
    """Λ ≡ 0 must cost exactly nothing: an opt-in correction that perturbs the
    off state is not opt-in."""
    m_none, t_none = _compiled(None)
    m_zero, t_zero = _compiled(StephensStrain.from_values([0.0] * 15))
    y_none = m_none.evaluate(t_none.decode(t_none.x0()))
    y_zero = m_zero.evaluate(t_zero.decode(t_zero.x0()))
    assert np.array_equal(y_none, y_zero)


def _compiled_over(lor_strain: float, strain: StephensStrain, *,
                   free: list[str] | None = None):
    """``_compiled`` with the block declared over a stored ``lor_strain``."""
    phase = brucite(strain, lor_strain=Parameter(value=lor_strain, min=0.0))
    structure = Structure(phases=[phase])
    structure.phases[0].scale.value = 1e-2
    inst = Instrument.debye_scherrer(wavelength=1.5406)
    inst.profile.w.value = 5e-3
    table = ParameterTable(structure, inst)
    table.set_vary(["*"], False)
    for path in free or []:
        assert table.set_vary([path], True), path
    model = compile_model(structure, inst, _pattern(), mode="rietveld",
                          moving_paths=set(table.moving_paths))
    return model, table, structure


def test_a_block_replaces_the_lor_strain_it_locks():
    """WP-1467: the block's isotropic direction *is* the lor_strain column, so
    the width law stops reading the locked path, as an anisotropic site's
    Debye-Waller factor stops reading biso.  Before, a block declared over a
    nonzero lor_strain stacked Λ ≥ 0 on a frozen floor it could not go below."""
    strain = _strain_from_coef(_brucite_coef(600.0), vary=False)
    m0, t0, _ = _compiled_over(0.0, strain)
    m3, t3, _ = _compiled_over(0.3, strain)
    v0, v3 = t0.decode(t0.x0()), t3.decode(t3.x0())
    assert v3["phases.0.lor_strain"] == 0.3            # the path keeps its value
    assert np.array_equal(m0.evaluate(v0), m3.evaluate(v3))
    for cp0, cp3 in zip(m0.phases, m3.phases, strict=True):
        assert np.array_equal(cp0.win, cp3.win)        # window sizing too
    assert m3.lor_strain_term(0, v3) == 0.0
    # without a block, lor_strain is the isotropic strain as before
    m_iso, t_iso, _ = _compiled_over(0.3, None)
    assert m_iso.lor_strain_term(0, t_iso.decode(t_iso.x0())) == 0.3


def test_a_block_over_lor_strain_writes_no_lorentzian_floor_row():
    """The Γ_L ≥ 0 rows read lor_strain's stored value through d; under a
    block that value is no width, so the rows match the zero case."""
    from rietx.optimize.least_squares import lorentzian_width_inequalities

    strain = _strain_from_coef(_brucite_coef(600.0), vary=False)
    rows = []
    for ls in (0.0, 0.3):
        model, table, _ = _compiled_over(ls, strain,
                                         free=["instrument.profile.y"])
        rows.append(lorentzian_width_inequalities(model, table, table.x0()))
    assert len(rows[0]) == len(rows[1]) == 1
    assert np.array_equal(rows[0][0].T, rows[1][0].T)
    assert np.array_equal(rows[0][0].c, rows[1][0].c)


def test_a_locked_lor_strain_is_no_microstructure_reading():
    from rietx.model.microstructure import microstructure_table

    strain = _strain_from_coef(_brucite_coef(600.0), vary=False)
    _, table, structure = _compiled_over(0.3, strain)
    (block,) = microstructure_table(structure, table.decode(table.x0()),
                                    wavelength=1.5406)
    assert "phases.0.lor_strain" not in {t.path for t in block.terms}
    assert block.strain_agreement is None
    _, table, structure = _compiled_over(0.3, None)
    (block,) = microstructure_table(structure, table.decode(table.x0()),
                                    wavelength=1.5406)
    assert "phases.0.lor_strain" in {t.path for t in block.terms}


def test_a_locked_lor_strain_is_not_exported_as_a_width():
    """The CIF profile text and the GSAS-II peak-list widths read the width
    law, so a block's locked lor_strain states no width there either."""
    from rietx.io.exporters import _profile_description
    from rietx.io.recipe import _gsas_widths

    inst = Instrument.debye_scherrer(wavelength=1.5406)
    strain = _strain_from_coef(_brucite_coef(600.0), vary=False)
    _, _, over = _compiled_over(0.3, strain)
    _, _, zero = _compiled_over(0.0, strain)
    assert "Lorentzian strain" not in _profile_description(inst, over)
    assert _gsas_widths(inst, over.phases[0], 40.0) == \
        _gsas_widths(inst, zero.phases[0], 40.0)
    _, _, iso = _compiled_over(0.3, None)
    assert "Lorentzian strain" in _profile_description(inst, iso)
    assert _gsas_widths(inst, iso.phases[0], 40.0)[1] > \
        _gsas_widths(inst, zero.phases[0], 40.0)[1]


def test_widths_become_direction_dependent():
    """(00l) broadens on its own when only s004 is raised — the whole point:
    two reflections at nearly the same 2θ get different widths."""
    cell = make_cell(CELLS[1])
    iso = np.array(StephensStrain.isotropic(500.0, cell).values())
    aniso = iso.copy()
    aniso[S_NAMES.index("s004")] *= 30.0

    widths = {}
    for tag, s in (("iso", iso), ("aniso", aniso)):
        model, table = _compiled(StephensStrain.from_values(s))
        values = table.decode(table.x0())
        _pos, gamma, _eta, _i = model.phase_peaks(0, values)[0]
        hkl = model.phases[0].reflections.hkl
        widths[tag] = {tuple(h): float(g) for h, g in zip(hkl, gamma)}

    # 00l picks up the extra strain; hk0 does not (l = 0 kills every monomial
    # carrying l, and s004 is the pure l⁴ pattern).  The strain law is ∝ tanθ,
    # so the *ratio* grows with angle — assert the sense everywhere and the
    # magnitude where the law has room to act.  At the closing windows a
    # compile generates reflections out to its widest window past the range's
    # end (WP-2002), so the broader one carries more; both carry the iso set.
    assert widths["iso"].keys() <= widths["aniso"].keys()
    ratios = []
    for h, w_iso in widths["iso"].items():
        w = widths["aniso"][h]
        if h[0] == 0 and h[1] == 0:
            assert w > w_iso, h
            ratios.append(w / w_iso)
        elif h[2] == 0:
            assert w == pytest.approx(w_iso, rel=1e-12), h
    assert max(ratios) > 1.5


def test_analytic_jacobian_columns_match_finite_differences():
    dofs = [f"phases.0.microstrain.dof.{k}" for k in range(4)]
    model, table = _compiled(
        StephensStrain.isotropic(900.0, make_cell(CELLS[1])), free=dofs)
    assert table.free_paths == dofs
    theta = table.x0()
    jac = _make_jacobian(model, table)(theta)
    residual = _make_residual(model, table)
    r0 = residual(theta)
    for c, path in enumerate(dofs):
        h = 1e-6 * max(1.0, abs(theta[c]))
        tp = theta.copy()
        tp[c] += h
        col_fd = (residual(tp) - r0) / h
        scale = np.linalg.norm(col_fd)
        assert scale > 0, f"{path}: dead FD column"
        col_an = jac[:, c]
        assert np.linalg.norm(col_an - col_fd) / scale < 5e-3, path
        cos = float(col_an @ col_fd) / (np.linalg.norm(col_an) * scale)
        assert cos > 0.99999, f"{path}: direction off (cos={cos:.6f})"


def _brucite_coef(microstrain: float) -> np.ndarray:
    basis = stephens_basis("P -3 m 1").astype(np.float64)
    coef, *_ = np.linalg.lstsq(
        basis.T, isotropic_coefficients(CELLS[1], microstrain), rcond=None)
    return coef


def _strain_from_coef(coef, *, vary: bool | None = None) -> StephensStrain:
    # left to the plan by default (WP-2341): ``True`` would be a setting that
    # every fit must free, refused by a plan with no microstrain stage
    basis = stephens_basis("P -3 m 1").astype(np.float64)
    return StephensStrain.from_values(basis.T @ np.asarray(coef), vary=vary)


#: index of the pure l⁴ pattern in the P-3m1 basis — the one that broadens 00l
#: and nothing else, so scaling it alone makes an unambiguous injection
_L4_ROW = next(k for k, row in enumerate(stephens_basis("P -3 m 1"))
               if _named(row) == {"s004": 1})


# ----------------------------------------------------------------------
# seeding and the positivity guard
# ----------------------------------------------------------------------
def test_seed_puts_a_freed_zero_block_on_the_isotropic_ray():
    t = table_for(brucite(StephensStrain.from_values([0.0] * 15)))
    dofs = t.set_vary(["phases.*.microstrain.dof.*"], True)
    assert len(dofs) == 4
    # the stage seed cannot reach DOFs unbounded below — that is exactly why
    # seed_stephens exists
    assert t.seed_floored(dofs, 1e-3) == []
    assert sorted(t.seed_stephens(dofs, 1200.0)) == sorted(dofs)
    values = t.decode(t.x0())
    got = np.array([values[f"phases.0.microstrain.{n}"] for n in S_NAMES])
    assert np.allclose(got, isotropic_coefficients(CELLS[1], 1200.0), rtol=1e-9)


def test_the_strain_seed_is_recorded_in_the_stage_result():
    """``Stage.strain_seed`` is ``StageResult.seeded``'s second writer
    (WP-2002, B14): every DOF of the block, at the value the seed wrote,
    which is the isotropic ray at that microstrain."""
    truth, inst = _injection_state(_brucite_coef(600.0))
    data = _synthetic(truth, inst)
    start, start_inst = _injection_state(_brucite_coef(600.0))
    start.phases[0].microstrain = StephensStrain.from_values([0.0] * 15)
    dofs = [f"phases.0.microstrain.dof.{k}" for k in range(4)]
    expected = table_for(start.phases[0].model_copy(deep=True))
    expected.set_vary(dofs, True)
    assert expected.seed_stephens(dofs, 1000.0) == dofs
    want = {p: expected.entries[expected._paths[p]].value for p in dofs}

    result = Refinement(start, start_inst, history=False).fit(
        data, plan=RefinementPlan(stages=[
            Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
            Stage("microstrain", ["phases.*.microstrain.dof.*"],
                  strain_seed=1000.0),
        ], closing_window_tol=None))
    assert result.stages[0].seeded == {}
    assert result.stages[1].seeded == want
    assert any(v != 0.0 for v in want.values())


def test_seed_never_overwrites_a_deliberate_starting_model():
    t = table_for(brucite(StephensStrain.isotropic(300.0, make_cell(CELLS[1]))))
    before = t.decode(t.x0())
    assert t.seed_stephens(t.free_paths, 5000.0) == []
    assert t.decode(t.x0()) == before


def test_guard_flags_coefficients_outside_the_physical_cone():
    from rietx.refine import _guard_diagnostics
    from rietx.strategy.staged import GuardReport, check_stephens_positive

    good = _brucite_coef(600.0)
    model, table = _compiled(_strain_from_coef(good, vary=False))
    assert check_stephens_positive(table, model) == []
    assert check_stephens_positive(table, None) == []

    # drive the l⁴ pattern strongly negative: σ²(M) for 00l goes below zero
    bad = good.copy()
    bad[_L4_ROW] = -50.0 * abs(good[_L4_ROW])
    model, table = _compiled(_strain_from_coef(bad, vary=False))
    flagged = check_stephens_positive(table, model)
    assert len(flagged) == 1
    assert flagged[0].paths == ("phases.0.microstrain",)
    assert str(flagged[0]).startswith("phases.0.microstrain")

    diags = _guard_diagnostics(GuardReport(nonpositive_strain=flagged))
    assert [d.code for d in diags] == ["STEPHENS_STRAIN_NOT_POSITIVE"]
    assert diags[0].where == ["phases.0.microstrain", "phases.0.scale"]


def test_the_finding_carries_the_intensity_share_the_clamp_zeroed():
    """WP-1467: the count says how many reflections lost their strain width,
    the share says whether they mattered.  It rides in ``detail``, so the
    rendered finding keeps its pre-v1.0 shape, and the diagnostic carries it
    and names the LM driver first."""
    from rietx.crystallography.stephens import sigma2_m
    from rietx.refine import _guard_diagnostics
    from rietx.strategy.staged import (
        STEPHENS_CONE_TOL,
        GuardReport,
        check_stephens_positive,
        stephens_clamp_share,
    )

    bad = _brucite_coef(600.0)
    bad[_L4_ROW] = -50.0 * abs(bad[_L4_ROW])
    model, table = _compiled(_strain_from_coef(bad, vary=False))
    (finding,) = check_stephens_positive(table, model)
    assert "%" not in str(finding)                 # the pinned rendering
    values = table.decode(table.x0())
    cp = model.phases[0]
    s = np.array([values[f"phases.0.microstrain.{n}"] for n in S_NAMES])
    sigma2 = np.asarray(sigma2_m(cp.strain_monomials, s))
    clamped = sigma2 < -STEPHENS_CONE_TOL * np.abs(sigma2).max()
    share = stephens_clamp_share(model, 0, table, clamped)
    # the l⁴-heavy reflections leave the cone and the rest stay inside it;
    # the two shares are complements over the reflections on the data
    assert 0.0 < share < 1.0 and 0 < clamped.sum() < len(clamped)
    assert f"{100.0 * share:.3g} %" in finding.detail
    assert stephens_clamp_share(model, 0, table, ~clamped) == pytest.approx(
        1.0 - share)

    (diag,) = _guard_diagnostics(GuardReport(nonpositive_strain=[finding]))
    assert diag.message.endswith(finding.detail)
    assert "the physical cone. The width law" in diag.message
    assert diag.suggestion.index("LM") < diag.suggestion.index("S_HKL")
    assert "Do not report the S_HKL as measured" in diag.suggestion

    # Le Bail and Pawley weigh by the extracted intensities instead
    structure = Structure(phases=[brucite(_strain_from_coef(bad, vary=False))])
    inst = Instrument.debye_scherrer(wavelength=1.5406)
    inst.profile.w.value = 5e-3
    lb_table = ParameterTable(structure, inst)
    lb = compile_model(structure, inst, _pattern(), mode="lebail")
    lb.phases[0].hkl_intensity = np.where(clamped, 3.0, 1.0)
    on = (lb.phases[0].win[..., 1] > lb.phases[0].win[..., 0]).any(axis=0)
    want = 3.0 * (clamped & on).sum() / (np.where(clamped, 3.0, 1.0) * on).sum()
    assert stephens_clamp_share(lb, 0, lb_table, clamped) == pytest.approx(want)
    # a Pawley phase in a Rietveld fit has the fit's mode "rietveld" and its
    # own intensities (WP-2062)
    structure.phases[0].intensities = "pawley"
    mixed = compile_model(structure, inst, _pattern(), mode="rietveld")
    mixed.phases[0].hkl_intensity = np.where(clamped, 3.0, 1.0)
    assert stephens_clamp_share(mixed, 0, lb_table, clamped) == pytest.approx(want)


def test_out_of_cone_reflections_get_zero_width_not_nan():
    """The masked √ must not poison the pattern: an unphysical σ² is a
    diagnostic, and the peaks it touches simply lose their strain broadening."""
    bad = _brucite_coef(600.0)
    bad[_L4_ROW] = -50.0 * abs(bad[_L4_ROW])
    model, table = _compiled(_strain_from_coef(bad, vary=False))
    y = model.evaluate(table.decode(table.x0()))
    assert np.all(np.isfinite(y))


# ----------------------------------------------------------------------
# injection → recovery
# ----------------------------------------------------------------------
@pytest.mark.parametrize("symbol,cell6", [
    ("P m -3 m", CELLS[0]), ("P -3 m 1", CELLS[1]), ("P 6_3/m", CELLS[2]),
    ("P 1 21/c 1", CELLS[3]), ("P -1", CELLS[4]),
])
def test_dof_magnitudes_stay_above_the_shared_fd_step_floor(symbol, cell6):
    """The 10⁻¹² Å⁻⁴ unit convention exists so that ``h = 1e-6·max(1, |θ|)``
    stays a *relative* step.  Physical Å⁻⁴ values (~10⁻⁸) would be differenced
    with a step 100× their own size, and the columns above would be garbage.
    Checked on the DOFs the optimiser actually sees, over cells from 3 to 13 Å."""
    basis = stephens_basis(symbol).astype(np.float64)
    s = isotropic_coefficients(cell6, microstrain=1000.0)
    coef, *_ = np.linalg.lstsq(basis.T, s, rcond=None)
    assert np.abs(coef).max() > 1.0, symbol


def _lambda(structure) -> dict[tuple[int, int, int], float]:
    """Λ(hkl) of a structure's phase 0, keyed by hkl — the observable the
    injection test compares (the S_HKL themselves are basis-dependent)."""
    phase = structure.phases[0]
    hkl = generate_reflections(phase.space_group, phase.cell.lengths_angles(),
                               1.5406, two_theta_max=120.0).hkl
    lam = strain_width_deg(monomial_matrix(hkl),
                           np.array(phase.microstrain.values()),
                           d_spacings(hkl, *phase.cell.lengths_angles()))
    return {tuple(int(v) for v in h): float(w) for h, w in zip(hkl, lam)}


def _synthetic(structure, inst, *, seed=17) -> PatternData:
    grid = _pattern(15.0, 120.0, 0.02)
    model = compile_model(structure, inst, grid, mode="rietveld")
    table = ParameterTable(structure, inst)
    y = model.evaluate(table.decode(table.x0())) + 40.0
    rng = np.random.default_rng(seed)
    noisy = rng.poisson(np.maximum(y, 1.0) * 20.0) / 20.0
    return PatternData(two_theta=model.tt.tolist(), intensity=noisy.tolist(),
                       sigma=np.sqrt(np.maximum(y, 1.0) / 20.0).tolist())


def _injection_state(coef):
    structure = Structure(phases=[brucite(_strain_from_coef(coef))])
    structure.phases[0].scale.value = 3e-2
    inst = Instrument.debye_scherrer(wavelength=1.5406)
    inst.profile.w.value = 3e-3
    return structure, inst


def test_injected_anisotropy_is_recovered():
    """Inject a 12× broadening of 00l alone, start from the right *isotropic*
    level, and check the refinement finds the direction — the whole model in
    one assertion, and the one that would fail if the basis, the width law or
    the Jacobian were wrong."""
    truth_coef = _brucite_coef(600.0)
    truth_coef[_L4_ROW] *= 12.0
    truth, inst = _injection_state(truth_coef)
    data = _synthetic(truth, inst)
    want = _lambda(truth)

    start, start_inst = _injection_state(_brucite_coef(600.0))
    ref = Refinement(start, start_inst, history=False)
    result = ref.fit(data, plan=RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("microstrain", ["phases.*.microstrain.dof.*"]),
    ]))
    assert result.status == "converged"
    got = _lambda(ref.fitted_structure)

    # the injected direction is found, not just the level
    assert got[(0, 0, 2)] == pytest.approx(want[(0, 0, 2)], rel=0.10)
    assert got[(1, 0, 0)] == pytest.approx(want[(1, 0, 0)], rel=0.10)
    # Λ ∝ √Σ, so scaling the l⁴ pattern 12× separates the two directions by √12
    assert got[(0, 0, 2)] / got[(1, 0, 0)] == pytest.approx(np.sqrt(12.0), rel=0.15)
    weighted = max(abs(got[h] - want[h]) / want[h] for h in want)
    assert weighted < 0.25, weighted

    OUT.mkdir(exist_ok=True)
    plot_result(result, path=str(OUT / "stephens_injection_fit.png"))


def test_a_pawley_fit_holds_the_cone_under_lm():
    """The cone's rows read the table, and a Pawley solve's vector also
    carries one intensity per reflection.  Unpadded, ``T·θ`` raised a shape
    ``ValueError`` on every Pawley stage freeing a Stephens block under LM
    (``least_squares._pad_inequalities``)."""
    truth, inst = _injection_state(_brucite_coef(600.0))
    data = _synthetic(truth, inst)
    start, start_inst = _injection_state(_brucite_coef(600.0))
    result = Refinement(start, start_inst, solver="lm", history=False).fit(
        data, mode="pawley", plan=RefinementPlan(stages=[
            Stage("bkg", ["instrument.background.*"]),
            Stage("microstrain", ["instrument.background.*",
                                  "phases.*.microstrain.dof.*"]),
        ]))
    assert result.status == "converged"
    # the cone was present and pressed, so the padded rows were exercised
    assert result.stages[-1].n_constraint_truncations >= 1
    # and it let go: every reflection keeps a strain variance at the answer,
    # 1e-3 of the largest or more, so nothing says the cone set it (WP-2018)
    assert not any(d.code == "CONSTRAINT_ACTIVE" for d in result.diagnostics)
    OUT.mkdir(exist_ok=True)
    plot_result(result, path=str(OUT / "stephens_pawley_lm_fit.png"))


def test_a_block_that_starts_outside_the_cone_fires_the_guard_under_lm():
    """A block held outside the cone, which no stage frees, is never moved
    onto the ray (a freed one is: ``test_joint_stage_seeds``, WP-2018 C12),
    so the guard fires under the default driver too (WP-2028), and the texts
    say which case that is.  The test pins the finding and its words."""
    truth, inst = _injection_state(_brucite_coef(600.0))
    data = _synthetic(truth, inst)
    bad = _brucite_coef(600.0)
    bad[_L4_ROW] = -50.0 * abs(bad[_L4_ROW])
    start, start_inst = _injection_state(bad)
    result = Refinement(start, start_inst, history=False).fit(
        data, plan=RefinementPlan(stages=[
            Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"])]),
        telemetry=False)
    OUT.mkdir(exist_ok=True)
    plot_result(result, path=str(OUT / "stephens_lm_outside_start.png"))
    assert result.provenance.solver == "lm"
    (found,) = [d for d in result.diagnostics
                if d.code == "STEPHENS_STRAIN_NOT_POSITIVE"]
    assert "under LM this finding means no stage freed the block" in (
        found.suggestion)
    assert all(not st.strain_start_moved for st in result.stages)


def _fit_isotropic_only(data, *, seed_ppm: float) -> Refinement:
    """Refine the *isotropic* strain only — no microstrain block at all.  This
    is the state the Layer-1 diagnostic has to speak into: a user who has not
    yet decided whether the specimen needs Stephens."""
    structure = Structure(phases=[brucite()])
    structure.phases[0].scale.value = 3e-2
    structure.phases[0].lor_strain = Parameter(
        value=np.degrees(seed_ppm * 1e-6), min=0.0, transform="softplus")
    inst = Instrument.debye_scherrer(wavelength=1.5406)
    inst.profile.w.value = 3e-3
    ref = Refinement(structure, inst, history=False)
    ref.fit(data, plan=RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("strain", ["phases.*.lor_strain"], seed=1e-3),
    ]))
    return ref


def test_layer1_reports_the_width_direction_before_anyone_models_it():
    """The diagnostic the WP exists to enable: with only an isotropic strain
    refined, the report must carry very strong evidence that the widths depend on
    direction, name the broad one, and quantify it."""
    truth_coef = _brucite_coef(600.0)
    truth_coef[_L4_ROW] *= 12.0
    truth, inst = _injection_state(truth_coef)
    data = _synthetic(truth, inst, seed=31)

    report = _fit_isotropic_only(data, seed_ppm=600.0).report()
    strain = report.strain[0]
    assert strain.settled and strain.delta_bic > 10.0, strain     # Kass & Raftery (1995)
    assert strain.r2 > 0.5
    assert strain.n_patterns == 4               # P-3m1
    assert strain.broadest_hkl[:2] == (0, 0)    # 00l is the injected direction
    assert abs(strain.narrowest_hkl[2]) <= 1    # a low-l one, which is untouched
    assert strain.gram_condition < 100
    # the reported ratio must be the truth's ratio *at the pair it named* —
    # a diagnostic that names the right directions and mis-sizes the contrast
    # is still a wrong answer
    want = _lambda(truth)
    assert strain.anisotropy == pytest.approx(
        want[strain.broadest_hkl] / want[strain.narrowest_hkl], rel=0.12)
    assert strain.anisotropy > 2.5


def test_layer1_strain_stays_quiet_on_an_isotropic_specimen():
    """Negative control — and the one that matters, because the standing
    invariant is that the report must never produce a confident wrong
    singleton."""
    truth, inst = _injection_state(_brucite_coef(700.0))
    data = _synthetic(truth, inst, seed=37)
    report = _fit_isotropic_only(data, seed_ppm=700.0).report()
    assert report.strain[0].delta_bic < 0.0, report.strain[0]


def test_layer1_strain_agrees_with_the_refined_block():
    """The diagnostic reports the specimen's *total* strain anisotropy, so a
    refined block does not silence it — it has to agree with it.  Two
    independent routes to the same number (a residual extraction and a
    least-squares refinement), which is what makes either believable."""
    truth_coef = _brucite_coef(600.0)
    truth_coef[_L4_ROW] *= 12.0
    truth, inst = _injection_state(truth_coef)
    data = _synthetic(truth, inst, seed=31)

    start, start_inst = _injection_state(_brucite_coef(600.0))
    ref = Refinement(start, start_inst, history=False)
    ref.fit(data, plan=RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("microstrain", ["phases.*.microstrain.dof.*"]),
    ]))
    strain = ref.report().strain[0]
    refined = _lambda(ref.fitted_structure)
    assert strain.anisotropy == pytest.approx(
        refined[strain.broadest_hkl] / refined[strain.narrowest_hkl], rel=0.10)


def test_isotropic_start_does_not_invent_anisotropy():
    """Negative control: a genuinely isotropic specimen must come back
    isotropic.  Λ is one number for every hkl when the S sit on the M² ray, so
    any spurious spread here is the fit reading noise as direction."""
    truth, inst = _injection_state(_brucite_coef(700.0))
    data = _synthetic(truth, inst, seed=23)
    start, start_inst = _injection_state(_brucite_coef(700.0))
    ref = Refinement(start, start_inst, history=False)
    ref.fit(data, plan=RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("microstrain", ["phases.*.microstrain.dof.*"]),
    ]))
    got = np.array(list(_lambda(ref.fitted_structure).values()))
    assert got.std() / got.mean() < 0.15


# ----------------------------------------------------------------------
# an S esd on the cone's face (WP-2317 R11)
# ----------------------------------------------------------------------
def _face_state(coef):
    """The truth's own state, its pattern synthetic, every Stephens DOF and
    the scale free: the point the test is asked at, with no solve between."""
    from rietx.optimize.least_squares import _guarded_covariance

    truth, inst = _injection_state(coef)
    data = _synthetic(truth, inst)
    table = ParameterTable(truth, inst)
    table.set_vary(["*"], False)
    table.set_vary(["phases.0.microstrain.dof.*", "phases.0.scale"], True)
    model = compile_model(truth, inst, data, mode="rietveld",
                          moving_paths=set(table.moving_paths))
    x = table.x0()
    jacobian = _make_jacobian(model, table)
    fun = _make_residual(model, table)(x)
    stderr = _guarded_covariance(jacobian(x), fun, len(x), n_data=model.n_points)[0]
    return model, table, jacobian, x, fun, stderr


def _single_ratios(model, table, jacobian, x, fun, stderr, *, backend="numpy"):
    """The face test as a single fit asks it: one pattern, its own columns."""
    from rietx.optimize.least_squares import _face_esd_ratios

    return _face_esd_ratios([model], [table], [np.arange(len(x))], table.free_paths,
                            jacobian, x, fun, [], stderr, backend=backend)


def test_an_s_esd_the_tangents_floor_sets_moves_as_its_square_root():
    """With the l⁴ pattern at zero, brucite's 00l reflections sit on the
    face, σ² = 0, and only that pattern reaches them.  Its column's esd is
    then the floor's alone: lowered tenfold, the esd moves ×√0.1, and the
    test calls it set by the floor.  No other column moves that far."""
    from rietx.optimize.least_squares import floor_sets_esd

    coef = _brucite_coef(600.0)
    coef[_L4_ROW] = 0.0
    model, table, jacobian, x, fun, stderr = _face_state(coef)
    ratios = _single_ratios(model, table, jacobian, x, fun, stderr)
    l4 = f"phases.0.microstrain.dof.{_L4_ROW}"
    assert ratios[l4] == pytest.approx(np.sqrt(0.1), rel=0.01)
    assert {p for p, r in ratios.items() if floor_sets_esd(r)} == {l4}


def test_no_reflection_at_the_floor_moves_no_esd_and_costs_no_jacobian():
    """The isotropic ray keeps every σ² well inside the cone, so the
    lowered Jacobian would be the same matrix: the answer is ``{}`` without
    one.  A backend without the floor is not asked (``None``)."""
    model, table, _jacobian, x, fun, stderr = _face_state(_brucite_coef(600.0))

    def refuse(_x):
        raise AssertionError("the lowered Jacobian was taken")

    assert _single_ratios(model, table, refuse, x, fun, stderr) == {}
    assert _single_ratios(model, table, refuse, x, fun, stderr, backend="jax") is None


def test_a_fit_on_the_face_reports_that_esd_absent_and_says_why(monkeypatch):
    """End to end: a specimen with no 00l strain, fitted from the isotropic
    ray, ends on the face.  The l⁴ coefficient and its S004 row carry no
    esd, and ``STEPHENS_ESD_UNAVAILABLE`` names both with the ratio.
    Turning the test off changes the esds alone: the answer is the same to
    the bit."""
    from rietx.optimize import least_squares as ls

    truth_coef = _brucite_coef(600.0)
    truth_coef[_L4_ROW] = 0.0
    truth, inst = _injection_state(truth_coef)
    data = _synthetic(truth, inst)
    plan = RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("microstrain", ["phases.*.microstrain.dof.*"])])

    def fit():
        start, start_inst = _injection_state(_brucite_coef(600.0))
        return Refinement(start, start_inst, history=False).fit(data, plan=plan)

    result = fit()
    rows = {p.path: p for p in result.parameters}
    l4 = f"phases.0.microstrain.dof.{_L4_ROW}"
    (finding,) = [d for d in result.diagnostics
                  if d.code == "STEPHENS_ESD_UNAVAILABLE"]
    assert finding.level == "warning"
    assert set(finding.where) == {l4, "phases.0.microstrain.s004"}
    assert finding.value == pytest.approx(np.sqrt(0.1), rel=0.05)
    assert rows[l4].stderr is None
    assert rows["phases.0.microstrain.s004"].stderr is None
    assert all(rows[p].stderr is not None for p in rows
               if ".microstrain.dof." in p and p != l4)
    assert _undetermined(result) == {l4}

    monkeypatch.setattr(ls, "_face_esd_ratios", lambda *a, **k: None)
    unmarked = fit()
    assert [p.value for p in unmarked.parameters] == [p.value for p in result.parameters]
    assert unmarked.statistics.rwp == result.statistics.rwp
    assert {p.path: p.stderr for p in unmarked.parameters}[l4] > 0.0
    assert not any(d.code.startswith("STEPHENS_ESD") for d in unmarked.diagnostics)
    assert _undetermined(unmarked) == set()


def _undetermined(result) -> set[str]:
    """The free parameters with no ρ against any other (WP-1990), after checking
    that every other pair has one."""
    c = result.identifiability.correlation
    m = c.matrix()
    np.fill_diagonal(m, np.nan)
    gone = np.isnan(m).all(axis=1)
    assert np.isfinite(c.matrix()[np.ix_(~gone, ~gone)]).all()
    return {p for p, g in zip(c.paths, gone, strict=True) if g}


def test_a_history_step_gives_that_coefficient_no_correlation_either():
    """A step forms its matrix again (WP-1990), and the floor sets the same esd there."""
    truth_coef = _brucite_coef(600.0)
    truth_coef[_L4_ROW] = 0.0
    truth, inst = _injection_state(truth_coef)
    start, start_inst = _injection_state(_brucite_coef(600.0))
    ref = Refinement(start, start_inst)
    fitted = ref.fit(_synthetic(truth, inst), plan=RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("microstrain", ["phases.*.microstrain.dof.*"])]))
    ref.checkout(fitted.node_id)
    ref.report()
    l4 = f"phases.0.microstrain.dof.{_L4_ROW}"
    assert _undetermined(fitted) == _undetermined(ref.result_) == {l4}


def test_an_esd_the_floor_moves_in_part_keeps_its_number_with_a_mark():
    """The two findings are one test read two ways (``floor_sets_esd``):
    where the floor sets more than half the esd's variance it is absent and
    the finding a warning (ruled 2026-12-05, WP-2317 R11 option (c)); under
    half the number stays and the finding is information.  Lowered tenfold,
    a share s of the variance reads a ratio √(1 − 0.9·s), so the line sits
    at √0.55 ≈ 0.742: brucite's 0.63 is absent and its 0.94 kept.  Each
    finding names the column and every S_HKL row it sets."""
    import importlib
    from types import SimpleNamespace

    from rietx.optimize.least_squares import floor_sets_esd

    build = importlib.import_module("rietx.refine")._strain_face_diagnostics
    table = table_for(brucite(_strain_from_coef(_brucite_coef(600.0))))
    table.set_vary(["phases.*.microstrain.dof.*"], True)
    l4 = f"phases.0.microstrain.dof.{_L4_ROW}"
    other = next(p for p in table.free_paths if p != l4)

    def ratio(share):
        return np.sqrt(1.0 - 0.9 * share)

    assert floor_sets_esd(np.sqrt(0.1))
    assert floor_sets_esd(ratio(0.51)) and floor_sets_esd(0.63)
    assert not floor_sets_esd(ratio(0.49)) and not floor_sets_esd(0.94)
    outcome = SimpleNamespace(face_esd_ratios={l4: 0.32, other: 0.9})
    reach = table.column_reach()
    found = {d.code: d for d in build("strain", outcome, reach)}
    gone = found["STEPHENS_ESD_UNAVAILABLE"]
    assert gone.level == "warning" and set(gone.where) == set(reach[l4])
    mark = found["STEPHENS_ESD_FACE_DEPENDENT"]
    assert mark.level == "info" and mark.value == 0.9
    assert set(mark.where) == set(reach[other]) and len(mark.where) > 1
    assert build("strain", SimpleNamespace(face_esd_ratios=None), reach) == []


def _joint_face_ratios(coefs, *, weights=None, per_pattern=False,
                       layout="dense"):
    """The face test of a joint solve at the truth, ``_face_state``'s twin:
    one brucite pattern per entry of ``coefs``, whose block is shared unless
    ``per_pattern``."""
    from rietx.optimize.least_squares import (
        _face_esd_ratios,
        _guarded_covariance,
        _multi_closures,
    )
    from rietx.params.multi import MultiParameterTable, SharingMap

    states = [_injection_state(c) for c in coefs]
    data = [_synthetic(*state) for state in states]
    sharing = SharingMap(per_histogram=["phases.*.microstrain.*"] if per_pattern else [])
    mt = MultiParameterTable([s for s, _ in states] if per_pattern else states[0][0],
                             [i for _, i in states], sharing=sharing)
    mt.set_vary(["*"], False)
    mt.set_vary(["phases.*.microstrain.dof.*", "phases.*.scale"], True)
    models = [compile_model(s, i, d, mode="rietveld", moving_paths=set(t.moving_paths))
              for s, i, d, t in zip(mt.structures, mt.instruments, data, mt.tables,
                                    strict=True)]
    residual, jacobian, n_data = _multi_closures(models, mt, weights=weights,
                                                 layout=layout)
    x = mt.x0()
    fun = residual(x)
    row_weight = None if weights is None else np.concatenate(
        [np.full(m.n_points, np.sqrt(w)) for m, w in zip(models, weights, strict=True)])
    stderr = _guarded_covariance(jacobian(x), fun, len(x), n_data=n_data,
                                 row_weight=row_weight)[0]
    return _face_esd_ratios(models, mt.tables, [mt.col_map(h) for h in range(len(models))],
                            mt.free_paths, jacobian, x, fun, [], stderr, backend="numpy",
                            row_weight=row_weight)


@pytest.mark.parametrize("weights,layout", [(None, "dense"), ((1.0, 4.0), "dense"),
                                            ((1.0, 4.0), "blocked")])
def test_one_pattern_twice_reads_the_single_fits_ratios(weights, layout):
    """A pattern fitted beside its own copy on a shared block has the single
    fit's normal matrix times Σw, so every ratio is the single fit's: an
    identity that holds at any weights and in either Jacobian layout."""
    coef = _brucite_coef(600.0)
    coef[_L4_ROW] = 0.0
    single = _single_ratios(*_face_state(coef))
    joint = _joint_face_ratios([coef, coef], weights=weights, layout=layout)
    assert single and set(joint) == set(single)
    assert joint == pytest.approx(single, rel=1e-6)


def test_a_block_held_per_pattern_is_judged_pattern_by_pattern():
    """Two specimens, each pattern with its own block, and only pattern 1's
    on the face: its column alone is marked, named with its pattern."""
    from rietx.optimize.least_squares import floor_sets_esd

    on, off = _brucite_coef(600.0), _brucite_coef(600.0)
    on[_L4_ROW] = 0.0
    ratios = _joint_face_ratios([off, on], per_pattern=True)
    l4 = f"pattern.1.phases.0.microstrain.dof.{_L4_ROW}"
    assert {p for p, r in ratios.items() if floor_sets_esd(r)} == {l4}
    assert not any(p.startswith("pattern.0.") for p in ratios)
    assert _joint_face_ratios([off, off], per_pattern=True) == {}


@pytest.mark.parametrize("glob", ["phases.*.microstrain.*",
                                  "phases.*.microstrain.dof.*"])
def test_a_per_pattern_strain_mark_names_rows_the_result_holds(glob):
    """A block made per pattern through its coefficients alone still has a
    row of S_HKL per pattern.  The mark names that row as the result spells
    it, so a reader finds it by ``where`` under either glob."""
    on, off = _brucite_coef(600.0), _brucite_coef(600.0)
    on[_L4_ROW] = 0.0
    data = [_synthetic(*_injection_state(c), seed=k) for c, k in ((off, 17), (on, 18))]
    structure, ins = _injection_state(_brucite_coef(600.0))
    result = JointRefinement(
        structure, [ins, ins.model_copy(deep=True)],
        declare=Declaration(per_pattern=[glob])).fit(data, plan=RefinementPlan(stages=[
            Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
            Stage("microstrain", ["phases.*.microstrain.dof.*"])]))
    (mark,) = [d for d in result.diagnostics if d.code.startswith("STEPHENS_ESD")]
    assert set(mark.where) == {f"pattern.1.phases.0.microstrain.dof.{_L4_ROW}",
                               "pattern.1.phases.0.microstrain.s004"}
    assert set(mark.where) <= {p.path for p in result.parameters}


@pytest.mark.parametrize("on_face", [True, False])
def test_a_joint_fit_marks_the_esd_its_single_fits_mark(monkeypatch, on_face):
    """Two patterns of one specimen fitted together, against each alone
    (WP-2317 R11 in a joint fit).  With no 00l strain every fit names the l⁴
    coefficient and S004, and the joint fit withholds their esds and moves no
    other by a bit.  (Pattern 1 alone lands at 0.13(32), a hair off the face,
    so its esd rests on the floor in part and keeps its number.)  Well inside the cone the joint fit's esds are those of a fit
    without the test, to the bit.  The refined values never change."""
    from rietx.optimize import least_squares as ls

    truth_coef = _brucite_coef(600.0)
    if on_face:
        truth_coef[_L4_ROW] = 0.0
    truth, inst = _injection_state(truth_coef)
    data = [_synthetic(truth, inst, seed=k) for k in (17, 18)]
    plan = RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("microstrain", ["phases.*.microstrain.dof.*"])])

    def start():
        return _injection_state(_brucite_coef(600.0))

    def joint():
        structure, ins = start()
        return JointRefinement(structure, [ins, ins.model_copy(deep=True)]).fit(
            data, plan=plan)

    def absent(result):
        return {p.path for p in result.parameters
                if ".microstrain." in p.path and p.stderr is None}

    def marked(result):
        return {d.code: set(d.where) for d in result.diagnostics
                if d.code.startswith("STEPHENS_ESD")}

    result = joint()
    l4 = {f"phases.0.microstrain.dof.{_L4_ROW}", "phases.0.microstrain.s004"}
    alone = [Refinement(*start(), history=False).fit(d, plan=plan) for d in data]
    assert absent(result) == (l4 if on_face else set())
    assert _undetermined(result) == (absent(result) & set(
        result.identifiability.correlation.paths))
    assert marked(result) == ({"STEPHENS_ESD_UNAVAILABLE": l4} if on_face else {})
    assert [list(marked(r).values()) for r in alone] == [[l4] if on_face else []] * 2

    monkeypatch.setattr(ls, "_face_esd_ratios", lambda *a, **k: None)
    untested = joint()
    assert [p.value for p in untested.parameters] == [p.value for p in result.parameters]
    assert untested.statistics.rwp == result.statistics.rwp
    before = {p.path: p.stderr for p in untested.parameters}
    assert {p.path for p in result.parameters
            if p.stderr != before[p.path]} == absent(result)
    assert all(before[p] is not None for p in absent(result))
