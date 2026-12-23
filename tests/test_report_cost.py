"""What a report costs, and that cutting it moved no number (WP-1335, and the
identifiability screens' WP-2356).

Each saving here claims bit-identity with the code it replaced, so each test
holds the new path against the old one, kept here as the oracle where the old
one no longer exists in the package.  The exchangeability scan's one solve and
the strain extraction's reduced one regroup LAPACK's arithmetic, so their claim
is agreement to rounding."""

import sys

import numpy as np
import pytest

import rietx.refine  # noqa: F401  (the module, which ``rietx.refine`` shadows)
from rietx import Instrument, PatternData, Refinement, RefinementPlan, Stage, Structure
from rietx.crystallography import satellites as crystal_satellites
from rietx.crystallography import stephens
from rietx.crystallography.symmetry import (
    get_spacegroup,
    reflection_orbits,
    rotation_matrices,
)
from rietx.history.aggregate import _summarize_run
from rietx.model.forward import compile_model
from rietx.model.preferred_orientation import (
    cos2_alpha,
    march_term,
    orbit_layout,
)
from rietx.optimize import identifiability, lapack
from rietx.params.vector import ParameterTable
from rietx.report import strain as strain_mod
from rietx.report import texture as texture_mod
from rietx.strategy.staged import (
    FLAT_DIRECTION_RHO,
    GuardFinding,
    _correlation_findings,
)
from tests.test_stephens import brucite
from tests.test_strain_arm_planted import _planted

refine_mod = sys.modules["rietx.refine"]


def _brucite_model(lo: float, hi: float):
    """A brucite pattern drawn by the model itself over [lo, hi), plus noise."""
    structure = Structure(phases=[brucite()])
    structure.phases[0].scale.value = 3e-2
    inst = Instrument.debye_scherrer(wavelength=1.5406)
    inst.profile.w.value = 3e-3
    grid = np.arange(lo, hi, 0.02)
    blank = PatternData(two_theta=grid.tolist(), intensity=np.zeros_like(grid).tolist())
    table = ParameterTable(structure, inst)
    values = table.decode(table.x0())
    y = compile_model(structure, inst, blank, mode="rietveld").evaluate(values) + 40.0
    rng = np.random.default_rng(5)
    data = PatternData(two_theta=grid.tolist(),
                       intensity=(rng.poisson(y * 20.0) / 20.0).tolist(),
                       sigma=np.sqrt(y / 20.0).tolist())
    return compile_model(structure, inst, data, mode="rietveld"), values


def _counting_lstsq(monkeypatch) -> list[tuple[int, int]]:
    shapes: list[tuple[int, int]] = []
    real = lapack.lstsq

    def counted(a, b, rcond=None):
        shapes.append(np.shape(a))
        return real(a, b, rcond=rcond)

    monkeypatch.setattr(lapack, "lstsq", counted)
    return shapes


def _live_count(model, values, weight) -> int:
    """``analyse_strain``'s own count, for the unguarded oracle."""
    _d, _g, _l, tan_theta, _c = strain_mod._components(model, values, 0)
    live = (np.sqrt(weight) > 1e-6 * max(float(np.sqrt(weight.max(initial=0.0))),
                                         1e-300)) \
        & np.isfinite(tan_theta[0]) & (tan_theta[0] > 0.0)
    return int(live.sum())


def test_a_phase_below_the_reflection_floor_costs_no_solve(monkeypatch):
    model, values = _brucite_model(15.0, 36.0)
    old_weight = strain_mod._strain_errors(model, values, 0)[1]
    shapes = _counting_lstsq(monkeypatch)
    (row,) = strain_mod.analyse_strain(model, values)
    assert shapes == []
    assert row.r2 is None              # nothing was read (WP-2348)
    assert not row.detected
    # the count it records is the one the four-step path recorded
    assert row.n_reflections_used == _live_count(model, values, old_weight) < 6


def test_a_phase_above_the_floor_still_takes_every_gauss_newton_step(monkeypatch):
    model, values = _brucite_model(15.0, 120.0)
    steps: list[str] = []
    solve, banded = lapack.lstsq, strain_mod.banded_lstsq

    def shared(a, b, rcond=None):
        if np.shape(a) == (len(model.tt), 2):
            steps.append("shared")
        return solve(a, b, rcond=rcond)

    def own(*args, **kwargs):
        steps.append("own")
        return banded(*args, **kwargs)

    monkeypatch.setattr(lapack, "lstsq", shared)
    monkeypatch.setattr(strain_mod, "banded_lstsq", own)
    strain_mod.analyse_strain(model, values)
    # the shared steps solve two columns, one amplitude and one Λ for the
    # phase, before the per-reflection steps (WP-2348)
    n_shared = steps.count("shared")
    assert 1 <= n_shared <= strain_mod._SHARED_STEPS_MAX
    assert steps == (["shared"] * n_shared
                     + ["own"] * strain_mod._GAUSS_NEWTON_ITERATIONS)


def _dense_lstsq(blocks, b, rcond):
    """The whole-pattern solve ``banded_lstsq`` replaced: the oracle."""
    design = np.zeros((len(b), 2 * len(blocks)))
    for i, (lo, v) in enumerate(blocks):
        design[lo:lo + len(v), [i, len(blocks) + i]] = v
    x, _, rank, _ = lapack.lstsq(design, b, rcond=rcond)
    _dense_lstsq.deficits.append(design.shape[1] - rank)
    return x.reshape(2, -1).T


@pytest.fixture(scope="module")
def lamno3():
    """The planted LaMnO₃ pattern to 30° with its profile held, fitted: 277
    reflections, over 28 500 points, with a dozen directions under the cut."""
    ref, _result, _truth = _planted(30.0, held=True)
    return ref._model, ref._answer["values"]


@pytest.mark.xdist_group("report-cost-lamno3")
def test_the_strain_reading_is_the_dense_solves(lamno3, monkeypatch):
    """Every width, leverage and field, at fixed parameters, against the dense
    minimum-norm solve.  Three steps follow the first, so the widths carry a
    rounding difference four times over: at most 7e-8 of the widest on the
    seven designs WP-1335 measured, and no field moved past 3e-9."""
    model, values = lamno3
    extract, kept = strain_mod._strain_errors, []
    monkeypatch.setattr(strain_mod, "_strain_errors",
                        lambda *a, **k: kept.append(extract(*a, **k)) or kept[-1])
    (row,) = strain_mod.analyse_strain(model, values)
    _dense_lstsq.deficits = []
    monkeypatch.setattr(strain_mod, "banded_lstsq", _dense_lstsq)
    (dense,) = strain_mod.analyse_strain(model, values)
    (d_lambda, weight), (d_dense, w_dense) = kept
    assert min(_dense_lstsq.deficits) > 0           # the cut did work
    assert np.abs(d_lambda - d_dense).max() <= 1e-6 * np.abs(d_dense).max()
    assert np.abs(weight - w_dense).max() <= 1e-6 * w_dense.max()
    got, want = row.model_dump(), dense.model_dump()
    assert got["anisotropy"] is not None and got["r2"] > 0.0
    for name, value in want.items():
        if isinstance(value, float):
            assert got[name] == pytest.approx(value, rel=1e-6), name
        else:
            assert got[name] == value, name


@pytest.mark.xdist_group("report-cost-lamno3")
def test_no_operand_of_the_strain_solve_spans_the_pattern(lamno3, monkeypatch):
    """The cost's guard, a count and no clock (WP-2347 § The guard, A1): the
    npts × 2·n_group design is never formed.  The triangle is the largest
    array a factorisation is handed, but for the shared step's two columns."""
    model, values = lamno3
    n_group = int(strain_mod._degenerate_groups(
        np.asarray(model.phases[0].reflections.d)).max()) + 1

    def widest() -> int:
        sizes: list[int] = []
        with monkeypatch.context() as patch:
            for owner, name in ((lapack, "lstsq"), (np.linalg, "qr")):
                real = getattr(owner, name)

                def counted(a, *args, _real=real, **kwargs):
                    if np.shape(a) != (len(model.tt), 2):
                        sizes.append(np.size(a))
                    return _real(a, *args, **kwargs)

                patch.setattr(owner, name, counted)
            strain_mod._strain_errors(model, values, 0, n_iter=1)
        return max(sizes)

    assert widest() <= (2 * n_group) ** 2
    _dense_lstsq.deficits = []
    monkeypatch.setattr(strain_mod, "banded_lstsq", _dense_lstsq)
    assert widest() > 10 * (2 * n_group) ** 2       # the guard can fail


def test_the_guard_changes_no_answer_above_the_floor():
    model, values = _brucite_model(15.0, 120.0)
    plain = strain_mod._strain_errors(model, values, 0)
    guarded = strain_mod._strain_errors(model, values, 0, min_reflections=6)
    assert all(np.array_equal(a, b) for a, b in zip(plain, guarded, strict=True))


def _score_axis_loop(f, w, cos2, seg, counts):
    """The one-r-at-a-time loop ``_score_axis`` replaced: the oracle."""
    W = float(w.sum())
    if W <= 0.0:
        return 1.0, 0.0
    fbar = float((w * f).sum() / W)
    base_ss = float((w * (f - fbar) ** 2).sum())
    if base_ss <= 0.0:
        return 1.0, 0.0
    best_r, best_ss = 1.0, base_ss
    for r in texture_mod._R_GRID:
        term = march_term(cos2, r)
        p = np.bincount(seg, weights=term, minlength=len(counts)) / counts
        denom = float((w * p * p).sum())
        if denom <= 0.0:
            continue
        s = float((w * f * p).sum() / denom)
        if s <= 0.0:
            continue
        ss = float((w * (f - s * p) ** 2).sum())
        if ss < best_ss:
            best_ss, best_r = ss, float(r)
    return best_r, 1.0 - best_ss / base_ss


@pytest.mark.parametrize("symbol", ["P -3 m 1", "I 21 3", "P 1 21/c 1"])
@pytest.mark.parametrize("rows", [None, 1, 50])
def test_the_blocked_texture_grid_scores_bit_identically(symbol, rows, monkeypatch):
    rng = np.random.default_rng(11)
    hkl = rng.integers(-5, 6, size=(60, 3))
    hkl = hkl[np.any(hkl != 0, axis=1)]
    members, seg, counts = orbit_layout(reflection_orbits(get_spacegroup(symbol), hkl))
    if rows is not None:
        # blocks of one r, and of 50 r values with a short last block of 21,
        # so a block's rows and the seams between blocks are both tested
        monkeypatch.setattr(texture_mod, "_BLOCK_ELEMENTS", rows * len(members))
    n = len(counts)
    f = 1.0 + 0.3 * rng.standard_normal(n)
    w = rng.random(n)
    gstar = np.diag([0.1, 0.1, 0.05])
    for axis in [(0, 0, 1), (1, 1, 0), (1, 2, 1)]:
        cos2 = cos2_alpha(members, np.array(axis), gstar)
        assert (texture_mod._score_axis(f, w, cos2, seg, counts)
                == _score_axis_loop(f, w, cos2, seg, counts))


def test_the_strain_basis_is_computed_once_and_handed_out_as_a_copy():
    rots = rotation_matrices(get_spacegroup("P 1 21/c 1"))
    first = stephens.strain_basis(rots)
    first[0, 0] += 99
    again = stephens.strain_basis(rots)
    assert not np.array_equal(first, again)
    stephens._BASIS_CACHE.clear()
    assert np.array_equal(stephens.strain_basis(rots), again)


def test_the_zone_boundary_candidates_are_one_tuple_per_group():
    first = crystal_satellites.zone_boundary_candidates("F m -3 m")
    assert crystal_satellites.zone_boundary_candidates(get_spacegroup("F m -3 m")) is first
    crystal_satellites._ZONE_BOUNDARY_CACHE.clear()
    assert crystal_satellites.zone_boundary_candidates("F m -3 m") == first


def _fit(stage_reports: bool, events: list[dict]):
    model, values = _brucite_model(15.0, 80.0)
    structure = Structure(phases=[brucite()])
    structure.phases[0].scale.value = 2e-2
    inst = Instrument.debye_scherrer(wavelength=1.5406)
    inst.profile.w.value = 3e-3
    data = PatternData(two_theta=model.tt.tolist(), intensity=model.y_obs.tolist(),
                       sigma=model.sigma.tolist())
    ref = Refinement(structure, inst, history=False)
    ref.fit(data, plan=RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("cell", ["phases.*.cell.*"]),
    ]), stage_reports=stage_reports, events=lambda e: events.append(e))
    return ref


def test_fit_end_carries_the_rungs_cost_and_the_summary_counts_it():
    events: list[dict] = []
    ref = _fit(True, events)
    (end,) = [e for e in events if e["kind"] == "fit_end"]
    spent = end["data"]["stage_report_seconds"]
    assert spent > 0.0 and len(ref.stage_reports_) == 2   # one per declared stage
    summary = _summarize_run(None, events)
    assert summary.stage_report_seconds == spent
    assert "stage reports" in str(summary)


def test_a_fit_without_rungs_carries_no_cost_field():
    events: list[dict] = []
    _fit(False, events)
    (end,) = [e for e in events if e["kind"] == "fit_end"]
    assert "stage_report_seconds" not in end["data"]
    summary = _summarize_run(None, events)
    assert summary.stage_report_seconds is None
    assert "stage reports" not in str(summary)


def test_a_rung_built_without_the_geometry_search_is_the_same_rung(monkeypatch):
    """The rung's result skips the bond search, which no ``StageReport`` field
    reads; built with it, every rung is byte-for-byte the same."""
    lean = [r.model_dump_json() for r in _fit(True, []).stage_reports_]
    real = refine_mod._build_result

    def with_geometry(*args, **kwargs):
        kwargs["with_geometry"] = True
        return real(*args, **kwargs)

    monkeypatch.setattr(refine_mod, "_build_result", with_geometry)
    full = [r.model_dump_json() for r in _fit(True, []).stage_reports_]
    assert lean == full


# --- the identifiability screens (WP-2356) --------------------------------


def _scan_fixture():
    """A brucite model with seven free paths and eight held candidates."""
    model, _ = _brucite_model(15.0, 120.0)
    structure = Structure(phases=[brucite()])
    structure.phases[0].scale.value = 3e-2
    inst = Instrument.debye_scherrer(wavelength=1.5406)
    inst.profile.w.value = 3e-3
    table = ParameterTable(structure, inst)
    table.set_vary(["phases.0.scale", "instrument.background.*",
                    "instrument.zero_shift", "instrument.profile.w"], True)
    return model, table


def test_the_exchangeability_scan_factorises_the_fitted_span_once(monkeypatch):
    """At most one ``lstsq`` a scan, however many candidates are held: each
    one used to factorise the same N × p fitted span again (WP-2347, A5)."""
    model, table = _scan_fixture()
    shapes = _counting_lstsq(monkeypatch)
    rows = identifiability.exchangeability_scan(model, table)
    assert len(rows) == 8
    # the bound is ≤ 1; this fixture solves, so 0 would mean the scan skipped
    # the partners it is tested for
    assert len(shapes) == 1


def test_the_one_solve_finds_the_partners_the_per_candidate_solves_found(monkeypatch):
    """The oracle is the old arithmetic: a matrix right-hand side split back
    into one ``lstsq`` per column, which is the call the loop made."""
    model, table = _scan_fixture()
    joint = identifiability.exchangeability_scan(model, table)
    real = lapack.lstsq

    def per_column(a, b, rcond=None):
        if np.ndim(b) == 1:
            return real(a, b, rcond=rcond)
        cols = [real(a, b[:, k], rcond=rcond)[0] for k in range(b.shape[1])]
        return (np.stack(cols, axis=1),)

    monkeypatch.setattr(lapack, "lstsq", per_column)
    split = identifiability.exchangeability_scan(model, table)
    assert [r.held for r in joint] == [r.held for r in split]
    for a, b in zip(joint, split, strict=True):
        assert a.r2 == b.r2
        assert a.partners.keys() == b.partners.keys()
        for path, loading in a.partners.items():
            assert loading == pytest.approx(b.partners[path], rel=1e-10)


def _top_correlations_sorted(corr, free, k=identifiability.TOP_CORRELATIONS_K):
    """The sorted generator ``top_correlations`` replaced: the oracle."""
    n = len(free)
    pairs = sorted(((abs(float(corr[i, j])), i, j)
                    for i in range(n) for j in range(i + 1, n)
                    if np.isfinite(corr[i, j])),
                   key=lambda t: -t[0])
    return [(free[i], free[j], float(corr[i, j])) for _, i, j in pairs[:k]]


def _correlation_findings_loop(corr, free, threshold):
    """The double loop ``_correlation_findings`` replaced: the oracle."""
    high, flat = [], []
    for i in range(len(free)):
        for j in range(i + 1, len(free)):
            if abs(corr[i, j]) > threshold:
                high.append(GuardFinding.correlation(free[i], free[j], corr[i, j]))
                if abs(corr[i, j]) >= FLAT_DIRECTION_RHO:
                    flat.append(GuardFinding.flat_direction(
                        free[i], free[j], corr[i, j]))
    return high, flat


def _planted_correlation(n: int, seed: int = 3) -> np.ndarray:
    """A symmetric matrix of weak correlations with strong, exact, signed and
    ``nan`` pairs planted: five pairs tie at |ρ| = 1."""
    rng = np.random.default_rng(seed)
    corr = np.triu(rng.uniform(-0.5, 0.5, (n, n)), 1)
    for (i, j), rho in {(0, 5): 1.0, (2, 3): -1.0, (1, 7): 1.0, (4, 9): 1.0,
                        (6, n - 1): -1.0, (3, 8): 0.9996, (5, 6): -0.97,
                        (7, 8): 0.97, (2, 9): float("nan")}.items():
        corr[i, j] = rho
    corr = corr + corr.T
    np.fill_diagonal(corr, 1.0)
    return corr


@pytest.mark.parametrize("k", [1, 3, 4, 5, 6, 8, 100])
def test_top_correlations_keeps_the_sorted_order_with_ties_at_the_cut(k):
    """Every ``k`` under six cuts inside the five-way tie at |ρ| = 1, where
    the stable sort returned the tied pairs in (i, j) order."""
    corr = _planted_correlation(12)
    free = [f"p{i}" for i in range(12)]
    got = [(c.path_a, c.path_b, c.rho)
           for c in identifiability.top_correlations(corr, free, k)]
    assert got == _top_correlations_sorted(corr, free, k)


def test_correlation_findings_match_the_loop_in_content_and_order():
    corr = _planted_correlation(40)
    free = [f"p{i}" for i in range(40)]
    for threshold in (0.45, 0.95):
        got = _correlation_findings(corr, free, threshold)
        want = _correlation_findings_loop(corr, free, threshold)
        assert [[(f.code, f.paths, f.value, str(f)) for f in side] for side in got] \
            == [[(f.code, f.paths, f.value, str(f)) for f in side] for side in want]


def _lines_run(call) -> tuple[int, object]:
    """How many Python lines ``call`` runs, and what it returned.  A loop
    over pairs shows here at any speed, where a clock reads the machine."""
    n = 0

    def trace(frame, event, arg):
        nonlocal n
        n += event == "line"
        return trace

    before = sys.gettrace()
    sys.settrace(trace)
    try:
        out = call()
    finally:
        sys.settrace(before)
    return n, out


def test_the_correlation_listings_run_in_array_time_at_joint_fit_size():
    """A joint fit lists the pairs of thousands of free paths every stage,
    and the per-pair Python work was O(p² log p) (WP-2347, A6).

    Counted, not timed: a 1.0 s ceiling read 1.03 and 2.03 s on two nightlies'
    macOS runner (WP-2413).  Both listings run the same few hundred lines at
    any size, so fewer lines than free paths is the bound; the loop they
    replaced runs one or more per pair, 4.5 million here.
    """
    n = 3000
    corr = _planted_correlation(n)
    free = [f"p{i}" for i in range(n)]
    lines_top, top = _lines_run(lambda: identifiability.top_correlations(corr, free))
    lines_high, (high, _) = _lines_run(
        lambda: _correlation_findings(corr, free, 0.95))
    assert len(top) == identifiability.TOP_CORRELATIONS_K
    assert len(high) == 8
    assert lines_top < n and lines_high < n

    # the counter does see a loop over pairs
    m = 60
    small = _planted_correlation(m)
    lines_loop, _ = _lines_run(
        lambda: _top_correlations_sorted(small, free[:m], 5))
    assert lines_loop > m * (m - 1) // 2
