"""Work that grew faster than its problem, counted at the size it grew in (WP-2347).

Each count is of calls or bytes, never seconds.  Where a repair regrouped
arithmetic, the old spelling is the oracle at fixed parameters, held to the
rounding bound the repair states."""

import pathlib
import re

import numpy as np
import pytest
import scipy.sparse as sp

import rietx as rx
from rietx.backend import get_backend
from rietx.background import estimators
from rietx.history.tree import RefinementTree
from rietx.indexing.peakfit import _GroupModel
from rietx.model import compiled, forward, geometry
from rietx.model.forward import compile_model
from rietx.optimize import lapack, lm, working_set
from rietx.params.vector import ParameterTable
from rietx.report import strain as strain_mod
from rietx.report import texture as texture_mod
from rietx.schemas.common import Parameter
from rietx.schemas.instrument import BackgroundChebyshev
from tests.test_peak_picking import _instrument, _toy_group
from tests.test_report_cost import _brucite_model

EPS = np.finfo(np.float64).eps


# --- variances: one product, never a plain loop over three operands ---------


@pytest.mark.parametrize("shape", [(1, 1), (40, 7), (500, 90)])
def test_quadratic_forms_is_the_three_operand_sum_to_its_rounding_bound(shape):
    rng = np.random.default_rng(shape[0])
    rows = rng.normal(size=shape)
    m = rng.normal(size=(shape[1],) * 2)
    plain = np.einsum("ra,ab,rb->r", rows, m, rows)
    bound = 2 * shape[1] * EPS * np.einsum("ra,ab,rb->r", abs(rows), abs(m), abs(rows))
    assert np.all(np.abs(lapack.quadratic_forms(rows, m) - plain) <= bound)


def test_no_variance_in_the_solver_is_a_plain_loop_over_three_operands():
    root = pathlib.Path(rx.__file__).parent / "optimize"
    form = re.compile(r'einsum\(\s*"(\w)(\w),\2(\w),\1\3->\1"')
    found = [f"{p.name}: {m[0]}" for p in root.glob("*.py")
             if p.name != "lapack.py"
             for m in form.finditer(p.read_text(encoding="utf-8"))]
    assert found == []


# --- the bond search --------------------------------------------------------


def _light_cell(n: int) -> rx.Structure:
    """``n`` atoms on general positions of P1, a crowded cell on purpose."""
    rng = np.random.default_rng(3)
    atoms = [{"label": f"C{k}", "species": "C",
              **{c: {"value": float(v)} for c, v in zip("xyz", xyz, strict=True)}}
             for k, xyz in enumerate(rng.random((n, 3)))]
    cell = {k: {"value": v} for k, v in
            dict(a=8.1, b=9.2, c=10.3, alpha=81.0, beta=97.0, gamma=103.0).items()}
    return rx.Structure.model_validate({"phases": [
        {"name": "light", "space_group": "P 1", "cell": cell, "atoms": atoms}]})


def _bonds(n: int):
    structure = _light_cell(n)
    instrument = rx.Instrument.debye_scherrer(wavelength=1.5406)
    tt = np.arange(15.0, 30.0, 0.1)
    data = rx.PatternData(two_theta=tt.tolist(), intensity=np.ones_like(tt).tolist())
    model = compile_model(structure, instrument, data, mode="rietveld")
    table = ParameterTable(structure, instrument)
    return geometry.fit_geometry_table(model, table, table.x0(), structure)


def test_the_bond_search_places_each_atoms_images_once(monkeypatch):
    """It placed every atom's images again for every atom it searched around,
    so 100 atoms took 10 000 placings of 100."""
    calls = []
    real = geometry._xyz_np
    monkeypatch.setattr(geometry, "_xyz_np", lambda *a: calls.append(1) or real(*a))
    _bonds(12)
    # 24 for the search, and a few for each row it finds
    assert 24 <= len(calls) < 12 * 12


def test_the_bond_search_reads_the_same_in_blocks(monkeypatch):
    whole = _bonds(6)
    assert len(whole.distances) > 5
    monkeypatch.setattr(geometry, "_NEIGHBOUR_BLOCK", 1)
    assert _bonds(6) == whole


# --- the peak fit -----------------------------------------------------------


@pytest.mark.parametrize("drawer, kernels", [("_shape_terms", False),
                                             ("_compiled_shapes", True)])
def test_the_jacobian_at_a_drawn_point_draws_nothing(monkeypatch, drawer, kernels):
    """The solver asks for the residual at a point, then the Jacobian there."""
    if kernels and not compiled.available():
        pytest.skip("no rietx-kernels wheel")
    was = compiled.set_enabled(kernels)
    try:
        *_, m, p = _toy_group(_instrument(axial=(0.03, 0.01)), [40.0, 40.06])
        drawn = []
        real = getattr(_GroupModel, drawer)
        monkeypatch.setattr(_GroupModel, drawer,
                            lambda self, *a: drawn.append(1) or real(self, *a))
        q = p * 1.001
        m.residual(q)
        once = len(drawn)
        held = m.jacobian(q)
        assert once == (1 if kernels else m.n * len(m.lam)) and len(drawn) == once
        m._drawn = None
        assert np.array_equal(m.jacobian(q), held)
        # another point, or the same one after a new node count, is drawn
        m.residual(p)
        assert len(drawn) == 3 * once
        m.freeze(p[2:2 + 2 * m.n:2])
        m.residual(p)
        assert len(drawn) == 4 * once
    finally:
        compiled.set_enabled(was)


def test_arpls_builds_its_constant_penalty_once(monkeypatch):
    built = []
    real = estimators._second_difference_penalty_banded
    monkeypatch.setattr(estimators, "_second_difference_penalty_banded",
                        lambda *a: built.append(1) or real(*a))
    y = 100.0 + np.random.default_rng(0).normal(0, 3, 400)
    y[200:210] += 500.0
    estimators.arpls(y)
    assert len(built) == 1


# --- the observed intensities ----------------------------------------------


class _Loop:
    """numpy under another name, so a model takes its per-reflection path."""

    name = "loop"

    def __getattr__(self, name):
        return getattr(get_backend(), name)


def test_observed_intensities_come_off_the_planes_the_fit_drew(monkeypatch):
    """A partition over the structural model drew every reflection's profile
    alone, one python call each; the loop is the oracle."""
    model, values = _brucite_model(15.0, 120.0)
    calls = []
    real = forward.CompiledModel._reflection_profile
    monkeypatch.setattr(forward.CompiledModel, "_reflection_profile",
                        lambda self, *a, **k: calls.append(1) or real(self, *a, **k))
    (got,) = model.structure_intensity_partition(values)
    assert calls == []
    monkeypatch.setattr(forward, "get_backend", _Loop)
    (want,) = model.structure_intensity_partition(values)
    assert len(calls) == len(model.phases[0].batch.k)
    for x, y in zip(got, want, strict=True):
        assert np.isfinite(y).any()
        np.testing.assert_allclose(x, y, rtol=1e-12)


# --- the strain screen ------------------------------------------------------


def _spread_peaks(n: int, reach: int) -> tuple[np.ndarray, np.ndarray]:
    """The normal matrix of ``n`` heights and ``n`` widths, each peak sharing
    points with ``reach`` neighbours either side, and its gradient."""
    rng = np.random.default_rng(7)
    grid = np.arange(12 * (n + 2 * reach))
    at = 12.0 * (np.arange(n) + reach)
    u = (grid[:, None] - at) / 5.0
    inside = np.abs(u) < 12.0 * reach / 10.0
    height = np.where(inside, np.exp(-u * u / 2), 0.0)
    j = np.hstack([height, height * (u * u - 1.0)])
    return j.T @ j, j.T @ rng.normal(size=len(grid)) * 0.1


def test_a_width_fits_step_is_solved_sparse_and_is_the_same_step():
    n = 150
    jtj, jtr = _spread_peaks(n, 3)
    solved = working_set._as_solved(jtj)
    assert solved is not jtj and solved.nnz == np.count_nonzero(jtj) < 0.1 * jtj.size
    x = np.concatenate([np.ones(n), np.full(n, 0.02)])
    low, high = np.zeros(2 * n), np.full(2 * n, np.inf)

    def step(a, start=None):
        return lm._trial_step(a, jtr, 1e-3, x, low, high, [], n_rows=4000,
                              scale=None, check=None, start=start)[:2]

    want, side = step(jtj)
    for got, got_side in (step(solved), step(solved, side)):
        assert np.array_equal(got_side, side)
        np.testing.assert_allclose(got, want, rtol=1e-8, atol=1e-8 * np.abs(want).max())
    assert side.any()       # some width was solved onto zero


def test_a_full_or_a_small_normal_matrix_stays_dense():
    full, _ = _spread_peaks(80, 80)
    assert np.count_nonzero(full) > working_set._SPARSE_FILL * full.size
    assert working_set._as_solved(full) is full
    small, _ = _spread_peaks(40, 1)
    assert working_set._as_solved(small) is small


@pytest.mark.parametrize("along_c", [0.0, 4000.0])
def test_the_strain_screen_reads_the_same_numbers_either_way_it_solves(
        monkeypatch, along_c):
    """The whole screen, dense and sparse, past the size a step densifies at:
    ``along_c`` leaves every hk0 width on zero, so the cone's rows bind."""
    from tests.test_strain_arm_planted import _compiled, _strained_brucite

    model, values = _compiled(*_strained_brucite(along_c=along_c, wavelength=0.7))
    values |= {"instrument.background.c0": 40.0}
    routes, real = [], working_set._as_solved

    def spy(jtj):
        solved = real(jtj)
        routes.append((len(jtj), solved is not jtj))
        return solved

    monkeypatch.setattr(working_set, "_as_solved", spy)
    rows = {}
    for fill in (0.0, 1.0):
        routes.clear()
        monkeypatch.setattr(working_set, "_SPARSE_FILL", fill)
        (rows[fill],) = strain_mod.analyse_strain(model, values)
        large = {is_sparse for n, is_sparse in routes if n > lm.BVLS_MAX_COLUMNS}
        assert large == {fill == 1.0}
    dense, by_sparse = rows[0.0].model_dump(), rows[1.0].model_dump()
    assert dense["r2"] is not None and dense["delta_bic"] is not None
    for name, want in dense.items():
        if isinstance(want, float):
            assert by_sparse[name] == pytest.approx(want, rel=1e-6, abs=1e-9), name
        else:
            assert by_sparse[name] == want, name


@pytest.fixture(scope="module")
def crowded():
    """A triclinic pattern of 628 reflections, crowded under Lorentzian
    tails, many of whose heights the data cannot tell apart (WP-1335)."""
    cell = rx.Cell(**{k: Parameter(value=v) for k, v in zip(
        ("a", "b", "c", "alpha", "beta", "gamma"), (5.1, 6.3, 7.4, 82.0, 97.0, 108.0),
        strict=True)})
    atoms = [rx.Atom(label=sp, species=sp, biso=Parameter(value=0.5),
                     **{c: Parameter(value=v) for c, v in zip("xyz", at, strict=True)})
             for sp, at in (("Ti", (0.0, 0.0, 0.0)), ("O", (0.21, 0.37, 0.44)))]
    structure = rx.Structure(phases=[rx.Phase(
        name="p", space_group="P -1", cell=cell, atoms=atoms,
        scale=Parameter(value=2e-3), lor_strain=Parameter(value=0.1))])
    inst = rx.Instrument.debye_scherrer(wavelength=0.7)
    inst.profile.w.value, inst.profile.x.value = 0.01, 0.2
    inst.background = BackgroundChebyshev(coefficients=[Parameter(value=60.0)])
    tt = np.linspace(5.0, 45.0, 2000)
    blank = rx.PatternData(two_theta=tt.tolist(), intensity=[0.0] * len(tt))
    table = ParameterTable(structure, inst)
    values = table.decode(table.x0())
    model = compile_model(structure, inst, blank, window_area_tol=0.02)
    y = np.random.default_rng(1).poisson(np.maximum(3 * model.evaluate(values), 1.0))
    data = rx.PatternData(two_theta=tt.tolist(), intensity=y.astype(float).tolist())
    model = compile_model(structure, inst, data, window_area_tol=0.02)
    return model, values


def test_a_width_fit_of_a_crowded_pattern_forms_no_whole_matrix_a_step(
        crowded, monkeypatch):
    """Each step summed the products of every height and width with every other
    and solved over them all: on COD 4002100, 10 258 square, some fifty times a
    report, which ran past 14 minutes at 7.9 GB (WP-1335)."""
    model, values = crowded
    whole, solved = [], []
    normal, trial = strain_mod._Drawn.normal, lm._trial_step

    def summed(self, *args):
        out = normal(self, *args)
        whole.append(len(out[0]))
        return out

    monkeypatch.setattr(strain_mod._Drawn, "normal", summed)
    monkeypatch.setattr(lm, "_trial_step",
                        lambda a, *rest, **kw: solved.append(a.shape[0]) or trial(a, *rest, **kw))
    (row,) = strain_mod.analyse_strain(model, values)
    n_group = strain_mod._Drawn(model, values, 0).n_group
    assert n_group > lm.BVLS_MAX_COLUMNS and row.settled and row.r2 is not None
    # one matrix, the esds': the heights and the Stephens coefficients
    assert whole == [n_group + row.n_patterns]
    assert np.median(solved) < 0.6 * n_group


@pytest.mark.parametrize("cone", [False, True])
def test_the_step_on_a_working_set_is_the_whole_problems(crowded, cone):
    """Certified over every column, so it is the one minimiser: against the
    step solve on the whole normal matrix, with and without the cone's rows."""
    model, values = crowded
    (drawn,) = strain_mod.drawn_phases(model, values)
    ng, at = drawn.n_group, drawn.start
    jac, rows, par, low = None, [], np.full(ng, 0.1), np.zeros(ng)
    if cone:
        rng = np.random.default_rng(2)
        jac = rng.random((len(drawn.group), 6))[drawn.first][drawn.group]
        par, low = np.full(6, 0.02), np.full(6, -np.inf)
        rows = [lm.LinearInequality(T=jac[drawn.first], c=np.zeros(ng), interior=True)]
    x, low = np.concatenate([at.amp, par]), np.concatenate([np.zeros(ng), low])
    jtj, jtr = drawn.normal((at.omega, drawn.slope(at.width, at.omega)), at.amp, jac, at.resid)
    dense_rows = [lm.LinearInequality(T=np.hstack([np.zeros((ng, ng)), iq.T]), c=iq.c,
                                      interior=True) for iq in rows]
    high = np.full(len(x), np.inf)
    for damp in (1e-1, 1e-4):
        want, side, _ = lm._trial_step(jtj, jtr, damp, x, low, high, dense_rows,
                                       n_rows=len(at.resid), scale=None, check=None)
        columns = drawn.design(at, jac)
        for start in (None, side, np.zeros_like(side)):
            got, got_side, gain = columns.step(damp, x, low, rows, start)
            np.testing.assert_array_equal(got_side, side)
            np.testing.assert_allclose(got, want, atol=1e-8 * np.abs(want).max(), rtol=0)
            assert gain == pytest.approx(2 * jtr @ want - want @ jtj @ want, rel=1e-8)
    assert (side < 0).sum() > 0.2 * ng


@pytest.mark.parametrize("name, values", [
    ("_GROWTH", (0.1, 0.5, 10.0)), ("_GROWTH_FLOOR", (20, 200, 2000)),
    ("_KEEP_ALL_AFTER", (1, 100))])
def test_how_the_set_grows_moves_no_step(crowded, monkeypatch, name, values):
    """From a set holding every column out, whichever way it is enlarged."""
    model, at_values = crowded
    (drawn,) = strain_mod.drawn_phases(model, at_values)
    ng, at = drawn.n_group, drawn.start
    x, low = np.concatenate([at.amp, np.full(ng, 0.1)]), np.zeros(2 * ng)
    jtj, jtr = drawn.normal((at.omega, drawn.slope(at.width, at.omega)), at.amp, None,
                            at.resid)
    want, side, _ = lm._trial_step(jtj, jtr, 1e-4, x, low, np.full(len(x), np.inf), [],
                                   n_rows=len(at.resid), scale=None, check=None)
    turns, real = [], lm._trial_step
    monkeypatch.setattr(lm, "_trial_step",
                        lambda a, *rest, **kw: turns.append(len(a)) or real(a, *rest, **kw))
    paths = set()
    for value in values:
        monkeypatch.setattr(working_set, name, value)
        turns.clear()
        got, got_side, _ = drawn.design(at, None).step(
            1e-4, x, low, [], np.full(len(x), -1))
        np.testing.assert_array_equal(got_side, side)
        np.testing.assert_allclose(got, want, atol=1e-8 * np.abs(want).max(), rtol=0)
        assert len(turns) >= 2
        paths.add(tuple(turns))
    assert len(paths) == len(values)               # the setting did act


# --- the texture screen -----------------------------------------------------


def test_an_axis_reads_its_r_off_one_grid_of_products(crowded, monkeypatch):
    """The search between two grid points multiplied the whole overlap matrix
    at every r it tried, some twenty times an axis (WP-1335)."""
    model, values = crowded
    grids, gain = [], texture_mod._Heights.gain
    monkeypatch.setattr(texture_mod._Heights, "gain",
                        lambda self, p: grids.append(p.shape[1]) or gain(self, p))
    (row,) = texture_mod.analyse_texture(model, values)
    n_axes = len(texture_mod._candidate_axes(2))       # none is equivalent in P -1
    assert row.r2 is not None
    assert grids == [1] + [texture_mod._R_GRID_N] * n_axes


def test_the_polynomial_between_two_grid_points_is_the_gain_itself(crowded):
    """Eight points hold the March term to rounding over two grid steps."""
    model, values = crowded
    heights = texture_mod._Heights(strain_mod.drawn_phases(model, values)[0])
    cos2 = np.random.default_rng(3).random(len(heights.group))

    def factor(rs):
        return texture_mod.march_term(cos2[:, None], np.asarray(rs)[None, :])

    for i in (1, 40, 119):
        lo, hi = np.log(texture_mod._R_GRID[[i - 1, i + 1]])
        between = heights.gain_between(factor, lo, hi)
        for x in np.linspace(lo, hi, 7):
            assert between(x) == pytest.approx(
                float(heights.gain(factor(np.exp([x])))[0]), rel=1e-11)


def test_the_overlap_matrix_multiplies_and_solves_as_the_whole_one(crowded):
    model, values = crowded
    matrix, rhs = strain_mod.drawn_phases(model, values)[0].heights()
    overlaps = texture_mod._Overlaps(matrix)
    read = sum(len(matrix[t]) * matrix[t].shape[1] for t in overlaps.tiles)
    assert read < 0.9 * matrix.size                     # the empty corners are not read
    x = np.random.default_rng(4).random((len(matrix), 3))
    np.testing.assert_allclose(overlaps @ x, matrix @ x, rtol=1e-12)
    ridge = 1e-3 * np.diag(matrix)
    heights = overlaps.solve(rhs, ridge)
    np.testing.assert_allclose(matrix @ heights + ridge * heights, rhs, rtol=0,
                               atol=1e-10 * np.abs(rhs).max())


# --- the Le Bail gap --------------------------------------------------------


def test_a_line_search_draws_its_step_lengths_together(crowded, monkeypatch):
    """Each length tried was a product with the whole profile matrix.  Crowded
    reflections halve a step a dozen times, so the search was most of the gap's
    time.  The answer is the one-at-a-time search's to the bit."""
    from rietx.report.layer0 import lebail_gap

    model, values = crowded
    products, columns = [], []
    real = forward._split_product

    def counted(b):
        product = real(b)

        def run(v):
            products.append(1)
            columns.append(1 if v.ndim == 1 else v.shape[1])
            return product(v)
        return run

    monkeypatch.setattr(forward, "_split_product", counted)
    together = lebail_gap(model, values, rwp_rietveld=0.1)
    assert together.settled and max(columns) >= 8
    assert len(products) < 0.6 * sum(columns)
    monkeypatch.setattr(forward, "_split_product", lambda b: lambda v: (
        b @ v if v.ndim == 1 else np.stack([b @ v[:, k] for k in range(v.shape[1])], 1)))
    assert lebail_gap(model, values, rwp_rietveld=0.1) == together


def test_a_product_split_over_the_pool_is_the_same_bits(monkeypatch):
    rng = np.random.default_rng(5)
    b = sp.random(3001, 400, density=0.05, format="csr", rng=rng)
    monkeypatch.setattr(compiled, "_THREAD_MIN_NS", 0.0)
    monkeypatch.setattr(compiled, "n_threads", lambda: 3)
    product = forward._split_product(b)
    for v in (rng.random(400), rng.random((400, 5))):
        np.testing.assert_array_equal(product(v), b @ v)


# --- the history ------------------------------------------------------------


def test_drawing_a_history_walks_the_tree_once(monkeypatch):
    """Asking each step for its children walked every step once per step."""
    from rietx.gui.session import tree_payload
    from tests.test_refine_synthetic import perturbed_models, synthesize

    ref = rx.Refinement(*perturbed_models())
    ref.fit(synthesize(), plan="mccusker_default")
    first = ref.history.head
    ref.set_vary("*", False)
    ref.checkout(first)
    ref.set_vary("*.scale", False)
    tree = ref.history
    want = {k: [c.id for c in tree.children(k)] for k in tree.order}
    assert max(map(len, want.values())) == 2
    monkeypatch.setattr(RefinementTree, "children",
                        lambda *a: pytest.fail("asked one step at a time"))
    assert {n["id"]: n["children"] for n in tree_payload(tree)["nodes"]} == want
    assert "├─ " in tree.summary()


# --- the texture columns ----------------------------------------------------


def test_a_jacobian_builds_the_texture_harmonics_once(monkeypatch):
    """Each coefficient's column built the whole harmonic matrix and |F|² again."""
    from rietx.optimize import least_squares
    from rietx.schemas.structure import SphericalHarmonicTexture

    structure = _light_cell(3)
    structure.phases[0].texture = SphericalHarmonicTexture(order=4)
    instrument = rx.Instrument.debye_scherrer(wavelength=1.5406)
    tt = np.arange(15.0, 30.0, 0.1)
    data = rx.PatternData(two_theta=tt.tolist(), intensity=np.ones_like(tt).tolist())
    model = compile_model(structure, instrument, data, mode="rietveld")
    table = ParameterTable(structure, instrument)
    table.set_vary(["*"], False)
    table.set_vary(["phases.0.texture.*"], True)
    assert len(table.free_paths) == 14          # the P1 terms of degrees 2 and 4
    calls = {"_texture_harmonics": 0, "_line_f2": 0}
    for name in calls:
        def counted(self, *a, _name=name, _real=getattr(forward.CompiledModel, name)):
            calls[_name] += 1
            return _real(self, *a)
        monkeypatch.setattr(forward.CompiledModel, name, counted)
    jacobian = least_squares._make_jacobian(model, table)
    held = np.array(jacobian(table.x0()))
    # the residual's own texture factor and the columns' matrix
    assert calls["_texture_harmonics"] <= 2 and calls["_line_f2"] == 1
    model.phases[0].scalar_cache = None         # the memo denied
    assert np.array_equal(least_squares._make_jacobian(model, table)(table.x0()), held)
    assert calls["_line_f2"] == 15 and held.any()
