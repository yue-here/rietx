"""A decomposition LAPACK's divide-and-conquer driver does not converge on is
repeated with its QR-iteration twin, and the stage counts it (WP-2002).

Met on macOS's system LAPACK, whose ``gesdd`` failed on a TRF step on CPD
brucite (``tests/test_acceptance_stephens.py``).  No small matrix makes
Accelerate fail on demand, so these tests make the first driver fail by hand
and check that the fallback reaches each call, that the answer is the twin's,
and that a caller outside the package keeps SciPy's behaviour.
"""

import ast
import pathlib
import sys

import numpy as np
import pytest
import scipy.linalg
import scipy.optimize
from scipy.optimize import least_squares

import rietx as rx
from rietx.optimize import lapack
from tests.split_site_probe import fit, pattern, split_toy
from tests.test_refine_synthetic import perturbed_models, synthesize
from tests.test_suggest import _build

RNG = np.random.default_rng(11)


@pytest.mark.parametrize("order", ["C", "F"])
@pytest.mark.parametrize("tile", [7, lapack._GRAM_TILE, 10_000])
@pytest.mark.parametrize("n", [1, 96, 97, 230])
def test_gram_is_the_plain_product_to_its_rounding_bound(monkeypatch, n, tile, order):
    """The bit up to one block, k·eps·(|a| @ |a|.T) either side of the exact
    sum past it, and symmetric to the bit at every size, whatever the block
    (WP-1335)."""
    monkeypatch.setattr(lapack, "_GRAM_TILE", tile)
    a = np.asarray(np.random.default_rng(n).normal(size=(n, 300)), order=order)
    got, plain = lapack.gram(a), a @ a.T
    assert np.array_equal(got, got.T)
    if n <= tile:
        assert np.array_equal(got, plain)
    bound = 2 * a.shape[1] * np.finfo(np.float64).eps * (np.abs(a) @ np.abs(a).T)
    assert np.all(np.abs(got - plain) <= bound)


def test_no_large_normal_matrix_is_formed_by_syrk():
    """``x.T @ x`` in the solver, the covariance and the report's strain arm is
    :func:`lapack.gram`: OpenBLAS's ``syrk`` on every logical core took a
    300-column product from 5 ms to 0.3-0.6 s (WP-1335)."""
    root = pathlib.Path(rx.__file__).parent
    found = []
    # the sparse products, which reach no BLAS
    sparse = {"block", "Jp"}
    for path in [*(root / "optimize").glob("*.py"), root / "report" / "strain.py",
                 root / "solve" / "cost.py"]:
        if path.name == "lapack.py":
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not (isinstance(node, ast.BinOp) and isinstance(node.op, ast.MatMult)):
                continue
            for x, y in ((node.left, node.right), (node.right, node.left)):
                if (isinstance(x, ast.Attribute) and x.attr == "T"
                        and ast.dump(x.value) == ast.dump(y)
                        and ast.unparse(y) not in sparse):
                    found.append(f"{path.name}:{node.lineno} {ast.unparse(node)}")
    # the strain screen's few templates, one column each
    assert [f.split(" ", 1)[1] for f in found] == ["norm.T @ norm"], found


def _failing(monkeypatch, name):
    def fail(*args, **kwargs):
        raise np.linalg.LinAlgError(f"{name} did not converge (injected)")
    monkeypatch.setattr(np.linalg, name, fail)


def _symmetric(n=6):
    a = RNG.normal(size=(n, n))
    return a @ a.T + np.eye(n)


def test_a_converging_decomposition_is_numpys_own():
    a = _symmetric()
    before = lapack.retries()
    w, v = lapack.eigh(a)
    ref_w, ref_v = np.linalg.eigh(a)
    assert np.array_equal(w, ref_w) and np.array_equal(v, ref_v)
    assert lapack.retries() == before


@pytest.mark.parametrize("name", ["eigh", "eigvalsh", "svd", "lstsq", "pinv"])
def test_each_fallback_returns_the_twins_answer_and_is_counted(monkeypatch, name):
    a = _symmetric() if name.startswith("eig") else RNG.normal(size=(9, 4))
    b = RNG.normal(size=9)
    ref = {"eigh": lambda: np.linalg.eigh(a)[0],
           "eigvalsh": lambda: np.linalg.eigvalsh(a),
           "svd": lambda: np.linalg.svd(a, full_matrices=False)[1],
           "lstsq": lambda: np.linalg.lstsq(a, b, rcond=None)[0],
           "pinv": lambda: np.linalg.pinv(a)}[name]()
    _failing(monkeypatch, name)
    before = lapack.retries()
    got = {"eigh": lambda: lapack.eigh(a)[0],
           "eigvalsh": lambda: lapack.eigvalsh(a),
           "svd": lambda: lapack.svd(a, full_matrices=False)[1],
           "lstsq": lambda: lapack.lstsq(a, b)[0],
           "pinv": lambda: lapack.pinv(a)}[name]()
    assert lapack.retries() == before + 1
    np.testing.assert_allclose(got, ref, rtol=1e-12, atol=1e-12)


@pytest.mark.parametrize("name", ["svd", "lstsq", "pinv", "lsq_linear"])
def test_a_non_finite_input_keeps_numpys_linalgerror(name):
    """numpy reports a NaN as non-convergence.  The fallback re-raises that
    error rather than SciPy's ``ValueError``, so every ``except LinAlgError``
    (``_guarded_covariance``'s rule, #225) still catches it, and counts none."""
    a = RNG.normal(size=(9, 4))
    a[2, 1] = np.nan
    call = {"svd": lambda: lapack.svd(a, full_matrices=False),
            "lstsq": lambda: lapack.lstsq(a, RNG.normal(size=9)),
            "pinv": lambda: lapack.pinv(a),
            "lsq_linear": lambda: lapack.lsq_linear(a, RNG.normal(size=9), np.zeros(4),
                                                    np.ones(4))}[name]
    before = lapack.retries()
    with pytest.raises(np.linalg.LinAlgError):
        call()
    assert lapack.retries() == before


def test_a_stacked_eigh_falls_back_matrix_by_matrix(monkeypatch):
    stack = np.stack([_symmetric(), _symmetric()])
    ref_w, ref_v = np.linalg.eigh(stack)
    _failing(monkeypatch, "eigh")
    w, v = lapack.eigh(stack)
    np.testing.assert_allclose(w, ref_w, rtol=1e-12)
    # eigenvectors up to sign
    np.testing.assert_allclose(np.abs(np.einsum("kij,kij->kj", v, ref_v)), 1.0, rtol=1e-12)


def _gesdd_fails(monkeypatch):
    """TRF's step SVD fails under ``gesdd``, as Accelerate's did on brucite."""
    assert lapack._install_trf_svd(), "SciPy's TRF no longer calls scipy.linalg.svd by name"
    real = scipy.linalg.svd

    def svd(a, *args, **kwargs):
        if kwargs.get("lapack_driver", "gesdd") == "gesdd":
            raise np.linalg.LinAlgError("SVD did not converge (injected)")
        return real(a, *args, **kwargs)
    monkeypatch.setattr(lapack, "_trf_svd_original", svd)


def _linear_problem():
    a = RNG.normal(size=(40, 5))
    y = a @ np.arange(1.0, 6.0) + 0.01 * RNG.normal(size=40)
    return (lambda x: a @ x - y), (lambda x: a), np.zeros(5)


def test_trfs_step_falls_back_inside_the_package_and_raises_outside(monkeypatch):
    fun, jac, x0 = _linear_problem()
    bounds = (np.full(5, -10.0), np.full(5, 10.0))
    ref = least_squares(fun, x0, jac=jac, bounds=bounds, method="trf")
    _gesdd_fails(monkeypatch)
    before = lapack.retries()
    with lapack.scipy_trf():
        got = least_squares(fun, x0, jac=jac, bounds=bounds, method="trf")
    assert lapack.retries() > before
    np.testing.assert_allclose(got.x, ref.x, rtol=1e-10)
    # a caller of SciPy's TRF outside the package keeps SciPy's raise
    with pytest.raises(np.linalg.LinAlgError):
        least_squares(fun, x0, jac=jac, bounds=bounds, method="trf")


def test_a_trf_stage_records_its_fallbacks(monkeypatch):
    data = synthesize()
    plan = rx.RefinementPlan(stages=[rx.Stage("scale", ["phases.*.scale"])])
    plan.closing_window_tol = None
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins, solver="trf", history=False).fit(data, plan=plan)
    _gesdd_fails(monkeypatch)
    structure, ins = perturbed_models()
    got = rx.Refinement(structure, ins, solver="trf", history=False).fit(data, plan=plan)
    assert ref.stages[0].n_lapack_fallbacks == 0
    assert got.stages[0].n_lapack_fallbacks > 0
    assert got.statistics.rwp == pytest.approx(ref.statistics.rwp, rel=1e-9)


def test_a_straight_line_fit_falls_back(monkeypatch):
    """``np.polyfit`` is a ``gelsd`` too: the report's slopes go through it."""
    x = np.linspace(20.0, 120.0, 40)
    y = 3.0 - 0.02 * x + RNG.normal(size=40)
    ref = np.polyfit(x, y, 1)
    assert np.array_equal(lapack.polyfit(x, y, 1), ref)
    monkeypatch.setattr(np, "polyfit", _raise)
    before = lapack.retries()
    np.testing.assert_allclose(lapack.polyfit(x, y, 1), ref, rtol=1e-12)
    assert lapack.retries() == before + 1


def test_the_rank_is_numpys():
    a = RNG.normal(size=(9, 4))
    a[:, 3] = a[:, 0] - 2.0 * a[:, 1]
    assert lapack.matrix_rank(a) == np.linalg.matrix_rank(a) == 3


def test_a_peak_fit_survives_a_failed_step(monkeypatch):
    """Detection's own TRF solves take the ``gesvd`` step as a stage's do."""
    data = synthesize()
    _, ins = perturbed_models()
    ref = [p.two_theta for p in rx.pick_peaks(data, ins).peaks]
    _gesdd_fails(monkeypatch)
    before = lapack.retries()
    got = [p.two_theta for p in rx.pick_peaks(data, ins).peaks]
    assert lapack.retries() > before and len(ref) > 5
    np.testing.assert_allclose(got, ref, rtol=0, atol=1e-7)


# ----------------------------------------------------------------------
# SciPy's bounded least squares, which calls gelsd itself
# ----------------------------------------------------------------------
def _raise(*args, **kwargs):
    raise np.linalg.LinAlgError("SVD did not converge in Linear Least Squares (injected)")


def _lsq_linear_fails(monkeypatch, where="start"):
    """``gelsd`` fails inside ``scipy.optimize.lsq_linear`` alone: on its
    unbounded start, the one caller of ``rcond=-1``, or on BVLS's own solves."""
    if where == "start":
        real = np.linalg.lstsq

        def lstsq(a, b, rcond=None):
            return _raise() if rcond == -1 else real(a, b, rcond=rcond)
        monkeypatch.setattr(np.linalg, "lstsq", lstsq)
    else:
        monkeypatch.setattr(sys.modules["scipy.optimize._lsq.bvls"], "lstsq", _raise)


def _callers(monkeypatch):
    """The functions that reach :func:`lapack.lsq_linear`, as they do."""
    seen, real = set(), lapack.lsq_linear

    def spy(*args, **kwargs):
        seen.add(sys._getframe(1).f_code.co_name)
        return real(*args, **kwargs)
    monkeypatch.setattr(lapack, "lsq_linear", spy)
    return seen


def _boxed(seed, wide=False):
    rng = np.random.default_rng(seed)
    n = int(rng.integers(2, 14))
    m = int(rng.integers(1, n)) if wide else n + int(rng.integers(0, 30))
    a, b = rng.normal(size=(m, n)), 10.0 * rng.normal(size=m)
    x = np.linalg.lstsq(a, b, rcond=None)[0]
    lo = x - (np.abs(x) + 1e-3) * rng.uniform(-0.5, 1.5, n)
    return a, b, lo, lo + (np.abs(x) + 1e-3) * rng.uniform(0.1, 3.0, n)


@pytest.mark.parametrize("method", ["bvls", "trf"])
def test_a_converging_bounded_solve_is_scipys_own(method):
    for seed in range(20):
        a, b, lo, hi = _boxed(seed)
        ref = scipy.optimize.lsq_linear(a, b, bounds=(lo, hi), method=method)
        x, side = lapack.lsq_linear(a, b, lo, hi, method=method)
        assert np.array_equal(x, ref.x) and np.array_equal(side, ref.active_mask)


@pytest.mark.parametrize("wide", [False, True])
@pytest.mark.parametrize("where", ["start", "inner"])
def test_the_bounded_solve_falls_back_to_the_same_minimiser(monkeypatch, where, wide):
    """Same variables on the same bounds and x to 1e-10, tall systems and the
    rank-deficient wide ones the LM step's eigenvalue cut leaves."""
    problems = [_boxed(seed, wide) for seed in range(200)]
    # one whose unbounded solution is inside, which BVLS never sees
    a, b, lo, hi = _boxed(1000, wide)
    problems.append((a, b, np.full_like(lo, -np.inf), np.full_like(hi, np.inf)))
    refs = [scipy.optimize.lsq_linear(a, b, bounds=(lo, hi), method="bvls")
            for a, b, lo, hi in problems]
    assert sum(bool(np.any(r.active_mask)) for r in refs) > 150
    _lsq_linear_fails(monkeypatch, where)
    before = lapack.retries()
    for (a, b, lo, hi), ref in zip(problems, refs, strict=True):
        x, side = lapack.lsq_linear(a, b, lo, hi)
        np.testing.assert_allclose(x, ref.x, rtol=1e-10, atol=1e-10)
        assert np.array_equal(side, ref.active_mask)
        assert np.all((x >= lo) & (x <= hi))
    # BVLS makes no solve where the start puts every variable on a bound
    taken = lapack.retries() - before
    assert taken == len(problems) if where == "start" else 150 < taken < len(problems)


@pytest.mark.parametrize("n", [10, 128])
@pytest.mark.parametrize("decades", [2, 6])
def test_the_lm_steps_worst_conditioned_solve_falls_back(monkeypatch, decades, n):
    """The step's own shape, R = S·Vᵀ, up to ``lm.BVLS_MAX_COLUMNS`` columns and
    the condition the eigenvalue cut lets through, about 1e6."""
    rng = np.random.default_rng(n + decades)
    v, _ = np.linalg.qr(rng.normal(size=(n, n)))
    s = np.logspace(0, -decades, n)
    r = s[:, None] * v.T
    c = r @ rng.normal(size=n) + 1e-3 * s * rng.normal(size=n)
    x = np.linalg.lstsq(r, c, rcond=None)[0]
    lo = x - np.abs(x) * rng.uniform(-0.3, 3.0, n)
    hi = lo + np.abs(x) * rng.uniform(0.5, 6.0, n)
    ref = scipy.optimize.lsq_linear(r, c, bounds=(lo, hi), method="bvls")
    assert np.any(ref.active_mask)
    _lsq_linear_fails(monkeypatch)
    got, side = lapack.lsq_linear(r, c, lo, hi)
    np.testing.assert_allclose(got, ref.x, rtol=0, atol=1e-10 * np.abs(ref.x).max())
    assert np.array_equal(side, ref.active_mask)


def test_a_bounded_solve_both_drivers_fail_raises_linalgerror(monkeypatch):
    a, b, lo, hi = _boxed(0)
    _lsq_linear_fails(monkeypatch)
    monkeypatch.setattr(scipy.linalg, "lstsq", _raise)
    with pytest.raises(np.linalg.LinAlgError):
        lapack.lsq_linear(a, b, lo, hi)


def test_a_fit_and_its_report_survive_a_failed_bounded_solve(monkeypatch):
    """The LM step (``optimize/lm.py``), the background-only Rwp, whose
    coefficient is capped here so that its refit meets the bound, and the
    report's strain screen, which failed in CI on 2026-12-30.

    The bound is 1e-4 esd: the rounding of a different driver moves where the
    solve stops, 3e-6 esd at most on this fit."""
    data = synthesize()

    def run():
        structure, ins = perturbed_models()
        # the fit reads 39.4 and the background alone 44.1
        ins.background.coefficients[0].max = 42.0
        model = rx.Refinement(structure, ins, history=False)
        return model, model.fit(data, plan="mccusker_default")

    model, ref = run()
    ref_strain = model.report().strain
    assert all(s.n_lapack_fallbacks == 0 for s in ref.stages)
    seen = _callers(monkeypatch)
    _lsq_linear_fails(monkeypatch)
    _, got = run()
    assert {"_solve_step", "_rwp_without_phases"} <= seen
    assert all(s.n_lapack_fallbacks > 0 for s in got.stages)
    for p, q in zip(got.parameters, ref.parameters, strict=True):
        assert p.path == q.path
        assert abs(p.value - q.value) <= 1e-4 * (q.stderr or abs(q.value))
    assert got.statistics.rwp == pytest.approx(ref.statistics.rwp, rel=1e-10)
    assert got.statistics.rwp_without_phases == pytest.approx(
        ref.statistics.rwp_without_phases, rel=1e-10)
    # the report of the undisturbed fit, read again
    before = lapack.retries()
    [row], [was] = model.report().strain, ref_strain
    assert lapack.retries() > before
    assert row.r2 == pytest.approx(was.r2, rel=1e-8)
    assert row.delta_bic == pytest.approx(was.delta_bic, rel=1e-8)


def test_a_split_site_test_survives_a_failed_bounded_solve(monkeypatch):
    data = pattern(split_toy(0.3), None)
    model, _ = fit(split_toy(0.3), data)
    [ref] = model.split_site_tests(data)
    seen = _callers(monkeypatch)
    _lsq_linear_fails(monkeypatch)
    before = lapack.retries()
    [got] = model.split_site_tests(data)
    assert seen == {"_stepped"} and lapack.retries() > before
    # TRF stops within 1e-10 of the cost, BVLS on the minimum
    assert got.delta_chi2 == pytest.approx(ref.delta_chi2, rel=1e-6)


def test_a_suggestions_group_survives_a_failed_bounded_solve(monkeypatch):
    """A tie whose joint step leaves its members' boxes (WP-1998)."""
    rng = np.random.default_rng(53)
    jac = rng.standard_normal((200, 5))
    jac[:, 4] = jac[:, 3] + 0.1 * rng.standard_normal(200)
    r = rng.standard_normal(200) + 40.0 * jac[:, 3] / np.linalg.norm(jac[:, 3])
    step = np.linalg.lstsq(jac, -r, rcond=None)[0][3:]
    boxes = [{"value": 0.0, "lo": 0.6 * min(s, 0.0) - 1e-3, "hi": 0.6 * max(s, 0.0) + 1e-3}
             for s in step]

    def gain():
        [group] = _build(jac, r, [0, 1, 2],
                         [("p", 3, boxes[0]), ("q", 4, boxes[1])]).groups
        return group.gain
    ref = gain()
    seen = _callers(monkeypatch)
    _lsq_linear_fails(monkeypatch)
    before = lapack.retries()
    assert gain() == pytest.approx(ref, rel=1e-12)
    assert seen == {"_bounded_group"} and lapack.retries() == before + 1


#: what a fit and its report run: the step and the esds (``optimize/``), the
#: table, the model, the stage runner's holds, the report, the background
#: pick, the solve costing and the plans.  ``crystallography/`` and ``indexing/`` are
#: left out: their decompositions act on small symmetry matrices or are caught
#: by their own handlers, and none has been met failing.
FIT_PATH = ("optimize", "model", "params", "report", "background", "solve", "strategy",
            "refine.py", "joint.py", "sequential.py")


def test_the_fit_path_decomposes_only_through_the_fallbacks():
    """A bare numpy decomposition on the fit path would raise out of a fit, or
    withhold its esds or a report, where the fallback answers.  SciPy's
    ``lsq_linear`` and numpy's ``polyfit`` and ``matrix_rank`` make one inside."""
    package = pathlib.Path(rx.__file__).parent
    names = {"eigh", "eigvalsh", "svd", "lstsq", "pinv", "cond", "matrix_rank",
             "lsq_linear", "polyfit"}
    modules = {"np", "numpy", "np.linalg", "numpy.linalg", "scipy.linalg", "linalg", "sla",
               "scipy.optimize", "optimize"}
    found = []
    paths = [p for entry in FIT_PATH for p in (
        sorted((package / entry).rglob("*.py")) if (package / entry).is_dir()
        else [package / entry])]
    for path in paths:
        if path.name == "lapack.py":
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr in names
                    and ast.unparse(node.func.value) in modules):
                found.append(f"{path.relative_to(package)}:{node.lineno}")
            # one imported by its own name
            if (isinstance(node, ast.ImportFrom)
                    and (node.module or "").split(".")[0] in {"numpy", "scipy"}
                    and names & {a.name for a in node.names}):
                found.append(f"{path.relative_to(package)}:{node.lineno}")
    assert not found, found
