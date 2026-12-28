"""What a report costs, and that cutting it moved no number (WP-1335, and the
identifiability screens' WP-2356).

Each saving here claims bit-identity with the code it replaced, so each test
holds the new path against the old one, kept here as the oracle where the old
one no longer exists in the package.  The exchangeability scan's one solve
regroups LAPACK's arithmetic, so its claim is agreement to rounding."""

import sys
import time

import numpy as np
import pytest

import rietx.refine  # noqa: F401  (the module, which ``rietx.refine`` shadows)
import rietx.report as report_mod
from rietx import (
    Instrument,
    PatternData,
    Refinement,
    RefinementPlan,
    Stage,
    Structure,
    runs,
)
from rietx.crystallography import satellites as crystal_satellites
from rietx.crystallography import stephens
from rietx.crystallography.symmetry import (
    get_spacegroup,
    rotation_matrices,
)
from rietx.history.aggregate import _summarize_run
from rietx.model import compiled, forward
from rietx.model.forward import compile_model
from rietx.optimize import identifiability, lapack
from rietx.optimize.cancel import CancelToken, RefinementCancelled
from rietx.params.vector import ParameterTable
from rietx.report import layer0
from rietx.report import strain as strain_mod
from rietx.report import texture as texture_mod
from rietx.strategy.staged import (
    FLAT_DIRECTION_RHO,
    _correlation_findings,
)
from tests.test_stephens import brucite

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


def _counting_solves(monkeypatch) -> list[int]:
    """The number of unknowns of each width fit the strain arm runs."""
    sizes: list[int] = []
    real = strain_mod._solve

    def counted(drawn, amp, par, *rest, **cone):
        sizes.append(len(amp) + len(par))
        return real(drawn, amp, par, *rest, **cone)

    monkeypatch.setattr(strain_mod, "_solve", counted)
    return sizes


def test_a_phase_below_the_reflection_floor_costs_no_solve(monkeypatch):
    model, values = _brucite_model(15.0, 36.0)
    sizes = _counting_solves(monkeypatch)
    (row,) = strain_mod.analyse_strain(model, values)
    assert sizes == []
    assert row.r2 is None and row.settled is None     # nothing was read (WP-2348)
    assert row.delta_bic is None
    assert 0 < row.n_reflections_used < 6


def test_the_strain_arm_fits_three_width_models(monkeypatch):
    """One Λ, the Laue-allowed patterns, a Λ per group: three fits a phase,
    whatever the reflection count (WP-2004)."""
    model, values = _brucite_model(15.0, 120.0)
    sizes = _counting_solves(monkeypatch)
    # the synthesis stands on a background of 40
    values["instrument.background.c0"] = 40.0
    (row,) = strain_mod.analyse_strain(model, values)
    ng = strain_mod._Drawn(model, values, 0).n_group
    assert row.instrument_y_included is False         # else the first two run twice
    assert sizes == [ng + 1, ng + row.n_patterns, 2 * ng]


def test_the_width_fits_normal_matrix_is_the_same_in_blocks(monkeypatch):
    """Summing the grid in blocks regroups one sum, against the dense product
    of every column over the whole grid."""
    model, values = _brucite_model(15.0, 120.0)
    drawn = strain_mod._Drawn(model, values, 0)
    amp = np.linspace(0.8, 1.2, drawn.n_group)
    planes = drawn.planes(drawn.current + 0.05)
    resid = drawn.residual(planes[0], amp)
    jac = np.random.default_rng(1).random((len(drawn.group), 3))
    for j in (None, jac):
        got = drawn.normal(planes, amp, j, resid)
        assert max(strain_mod._BLOCK_POINTS,
                   np.median(drawn.lay.i1 - drawn.lay.i0)) < len(model.tt) / 5
        monkeypatch.setattr(strain_mod, "_BLOCK_POINTS", len(model.tt))
        whole = drawn.normal(planes, amp, j, resid)
        monkeypatch.undo()
        for x, y in zip(got, whole, strict=True):
            np.testing.assert_allclose(x, y, rtol=1e-12,
                                       atol=1e-12 * np.abs(y).max())


def test_a_phase_with_no_line_in_range_still_has_a_normal_matrix():
    """Below brucite's first line, at 18.6°, no peak window reaches the data.
    The report's height reading asks for the matrix all the same, so
    ``Refinement.report`` on such a phase raised with a block sized on it."""
    model, values = _brucite_model(10.0, 13.0)
    drawn = strain_mod._Drawn(model, values, 0)
    amp = np.ones(drawn.n_group)
    omega = drawn.planes(drawn.current)
    jtj, jtr, *_ = drawn.normal(omega, amp, None, drawn.residual(omega[0], amp))
    assert not len(drawn.lay.i0) and not jtj.any() and not jtr.any()
    assert len(texture_mod.analyse_texture(model, values)) == 1


@pytest.mark.parametrize("rows", [1, 50])
def test_the_blocked_texture_grid_reads_the_same(rows, monkeypatch):
    """Blocks of one r, and of 50 with a short last block of 21."""
    members = 4000

    class Heights:
        def gain(self, p):
            return (p * np.arange(1, len(p) + 1)[:, None]).sum(0)

        def gain_between(self, factor, lo, hi):
            return lambda x: float(self.gain(factor(np.exp([x])))[0])

    def factor(rs):
        x = np.log(np.asarray(rs))
        return np.stack([1.0 - (x - 0.3) ** 2, 2.0 - np.abs(x - 0.3)])

    whole = texture_mod._best_r(Heights(), factor, members)
    monkeypatch.setattr(texture_mod, "_BLOCK_ELEMENTS", rows * members)
    assert texture_mod._best_r(Heights(), factor, members) == whole
    assert whole[0] == pytest.approx(np.exp(0.3), rel=1e-3)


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


def _fit(stage_reports: bool, events: list[dict], *, history: bool = False,
         cancel=None, made: list | None = None, telemetry=None):
    model, values = _brucite_model(15.0, 80.0)
    structure = Structure(phases=[brucite()])
    structure.phases[0].scale.value = 2e-2
    inst = Instrument.debye_scherrer(wavelength=1.5406)
    inst.profile.w.value = 3e-3
    data = PatternData(two_theta=model.tt.tolist(), intensity=model.y_obs.tolist(),
                       sigma=model.sigma.tolist())
    ref = Refinement(structure, inst, history=history)
    if made is not None:
        made.append(ref)        # for a fit that raises
    ref.fit(data, plan=RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("cell", ["phases.*.cell.*"]),
    ]), stage_reports=stage_reports, events=lambda e: events.append(e),
        cancel=cancel, telemetry=telemetry)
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


# --- a stop asked while a rung is built -----------------------------------


def _stop_in_rung(monkeypatch, rung: int) -> tuple[CancelToken, list[int]]:
    """A token set in the second cycle of the ``rung``-th rung's Le Bail gap,
    and the cycles that began in that rung."""
    token, cycles, gaps = CancelToken(), [], []
    solve = forward._newton_partition

    def counting(cycle, *rest):
        gaps.append(1)

        def counted(x):
            if len(gaps) == rung:
                cycles.append(1)
                if len(cycles) == 2:
                    token.cancel()
            return cycle(x)
        return solve(counted, *rest)

    monkeypatch.setattr(forward, "_newton_partition", counting)
    return token, cycles


@pytest.mark.parametrize("history", [True, False])
def test_a_stop_during_a_rung_ends_it_and_keeps_its_stage(monkeypatch, history):
    """It waited for the whole rung.  The stage the rung reads has finished, so
    its node and its values stand, and the next stage is the one abandoned."""
    one = _fit(False, [], history=True)
    after_scale = one.history.nodes["n0001"].state

    token, cycles = _stop_in_rung(monkeypatch, rung=1)
    events: list[dict] = []
    made: list = []
    with pytest.raises(RefinementCancelled) as stop:
        _fit(True, events, history=history, cancel=token, made=made)
    (ref,) = made
    assert len(cycles) == 2                    # the third read the token
    assert stop.value.stage == "cell"
    assert [s.name for s in stop.value.completed_stages] == ["scale_bkg"]
    assert ref.stage_reports_ == []
    assert ref.structure == after_scale.structure
    assert ref.instrument == after_scale.instrument
    if history:
        assert stop.value.node_id == ref._head_id == "n0001"
    (end,) = [e for e in events if e["kind"] == "fit_end"]
    assert end["data"]["status"] == "cancelled"
    assert end["data"]["completed"] == ["scale_bkg"]
    assert end["data"]["stage_report_seconds"] > 0.0


def test_a_stop_during_the_last_rung_returns_the_answer(monkeypatch):
    """Every stage has finished, so only the rung is dropped."""
    whole = _fit(True, [], history=True)
    token, cycles = _stop_in_rung(monkeypatch, rung=2)
    ref = _fit(True, [], history=True, cancel=token)
    assert len(cycles) == 2
    assert [r.stage for r in ref.stage_reports_] == ["scale_bkg"]
    assert ref._head_id == whole._head_id == "n0002"
    assert ref.structure == whole.structure
    assert ref.result_.y_calc == whole.result_.y_calc
    # the model the report was reading is as the fit left it
    monkeypatch.undo()
    assert ref.report() == whole.report()


def test_a_watchers_stop_during_the_last_rung_reads_done(monkeypatch, tmp_path):
    """The fit gave its answer, so its record names nobody who stopped it: the
    GUI's agent panel calls a run with ``cancelled_by`` stopped."""
    before = runs.set_enabled(True)
    begun: list[int] = []
    arm = report_mod.lebail_gap

    def asked(*args, **kwargs):
        begun.append(1)
        if len(begun) == 2:
            (run,) = runs.discover(tmp_path)
            runs.request_cancel(run.path, who="a test")
            time.sleep(1.5 * runs.FLUSH_INTERVAL_SECONDS)  # the next probe is due
        return arm(*args, **kwargs)

    monkeypatch.setattr(report_mod, "lebail_gap", asked)
    try:
        ref = _fit(True, [], telemetry=tmp_path)
    finally:
        runs.set_enabled(before)
    assert [r.stage for r in ref.stage_reports_] == ["scale_bkg"]  # it was read
    (run,) = runs.discover(tmp_path)
    assert (run.status.state, run.status.cancelled_by) == ("done", None)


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
    """The oracle: the double loop over pairs, each joining two members' sets
    (WP-1460), and each set's code, members, strongest ρ and weakest |ρ|."""
    pairs = [(i, j) for i in range(len(free)) for j in range(i + 1, len(free))]

    def groups(code, linked):
        sets = [{k} for k in range(len(free))]
        for i, j in pairs:
            if linked(corr[i, j]):
                a = next(s for s in sets if i in s)
                b = next(s for s in sets if j in s)
                if a is not b:
                    sets.remove(b)
                    a |= b
        out = []
        for s in sorted((sorted(s) for s in sets if len(s) > 1)):
            rho = [corr[i, j] for i, j in pairs if i in s and j in s
                   and np.isfinite(corr[i, j])]
            out.append((code, tuple(free[k] for k in s), max(rho, key=abs),
                        min(abs(r) for r in rho)))
        return out

    return (groups("HIGH_CORRELATION", lambda r: abs(r) > threshold),
            groups("FLAT_DIRECTION", lambda r: abs(r) >= FLAT_DIRECTION_RHO))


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
        assert [[(f.code, f.paths, f.value) for f in side] for side in got] \
            == [[row[:3] for row in side] for side in want]
        for finding, row in zip([*got[0], *got[1]], [*want[0], *want[1]], strict=True):
            # the text ends in the range over every pair of the group, or the
            # one ρ of a pair
            low, high = f"{row[3]:.3f}", f"{abs(row[2]):.3f}"
            said = (f"(ρ={row[2]:+.3f}" if len(row[1]) == 2 else
                    f"({len(row[1])} parameters, |ρ| "
                    + (high if low == high else f"{low} to {high}"))
            assert said in str(finding)


def test_a_group_reaches_past_the_pairs_that_join_it():
    """a ~ b and b ~ c are above the guard and a ~ c is not: one group, whose
    text gives the weakest |ρ| so it claims nothing about a ~ c."""
    corr = np.eye(3)
    corr[0, 1] = corr[1, 0] = -0.99
    corr[1, 2] = corr[2, 1] = 0.985
    corr[0, 2] = corr[2, 0] = -0.95
    (row,), flat = _correlation_findings(corr, ["p.a", "p.b", "p.c"], 0.98)
    assert flat == []
    assert (row.code, row.paths, row.value) == (
        "HIGH_CORRELATION", ("p.a", "p.b", "p.c"), -0.99)
    assert str(row) == "p.a, p.b, p.c (3 parameters, |ρ| 0.950 to 0.990 between any two)"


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
    macOS runner (WP-2413).  Both listings run the same number of lines at
    any size, so the bound is on the scale of the free paths; the loop they
    replaced runs one or more per pair, 4.5 million here.
    """
    n = 3000
    corr = _planted_correlation(n)
    free = [f"p{i}" for i in range(n)]
    lines_top, top = _lines_run(lambda: identifiability.top_correlations(corr, free))
    _correlation_findings(corr[:9, :9], free[:9], 0.95)     # its imports, uncounted
    lines_high, (high, _) = _lines_run(
        lambda: _correlation_findings(corr, free, 0.95))
    assert len(top) == identifiability.TOP_CORRELATIONS_K
    assert [len(f.paths) for f in high] == [4, 5, 2]
    # scipy's component search is about 3 800 lines at any size, so a second
    # pass over the free paths would show too
    assert lines_top < n and lines_high < 2 * n

    # the counter does see a loop over pairs
    m = 60
    small = _planted_correlation(m)
    lines_loop, _ = _lines_run(
        lambda: _top_correlations_sorted(small, free[:m], 5))
    assert lines_loop > m * (m - 1) // 2


def test_the_arms_read_the_same_from_one_shared_drawing():
    """``build_report`` draws each phase once for both arms (WP-2004)."""
    model, values = _brucite_model(15.0, 120.0)
    values["instrument.background.c0"] = 40.0
    values["instrument.profile.y"] = 0.02             # the strain arm's second read
    drawn = strain_mod.drawn_phases(model, values)
    texture = texture_mod.analyse_texture(model, values, drawn=drawn)
    strain = strain_mod.analyse_strain(model, values, drawn=drawn)
    assert texture == texture_mod.analyse_texture(model, values)
    assert strain == strain_mod.analyse_strain(model, values)


def test_a_width_models_normal_matrix_is_the_groups_own_projected():
    """One matrix over a Λ per group serves every width model (WP-2004)."""
    model, values = _brucite_model(15.0, 120.0)
    drawn = strain_mod._Drawn(model, values, 0)
    width = drawn.current + 0.05
    at = strain_mod._Trial(drawn, width, np.linspace(0.8, 1.2, drawn.n_group))
    jac = np.random.default_rng(1).random((drawn.n_group, 3))[drawn.group]
    direct = drawn.normal(drawn.planes(width), at.amp, jac, at.resid)
    for x, y in zip(at.projected(jac), direct, strict=True):
        np.testing.assert_allclose(x, y, rtol=1e-9, atol=1e-9 * np.abs(y).max())


# --- the report draws nothing twice (WP-2004, the cost pass) ----------------


def _overlapped_lebail(lo: float = 15.0):
    """The brucite model in Le Bail mode, from the flat start the gap takes."""
    model, values = _brucite_model(lo, 120.0)
    model.mode = "lebail"
    for cp in model.phases:
        cp.mode = "lebail"
        cp.hkl_intensity = np.full(len(cp.reflections), 50.0)
    return model, values


def _plain_cycle(model, values) -> tuple[np.ndarray, bool]:
    """One partition as the cycle spelled it before it worked in place (the
    oracle), and whether some window had channels on both sides of the cut."""
    net = np.maximum(model.y_obs - model.background(values), 0.0)
    (lines,) = model._partition_terms(values)
    vec = model.phases[0].hkl_intensity
    y = np.zeros(model.tt.shape)
    curves = [(vec * line.weight)[line.owner] * line.omega for line in lines]
    for line, curve in zip(lines, curves, strict=True):
        np.add.at(y, line.channel, curve)
    num, den = np.zeros_like(vec), np.zeros_like(vec)
    split = False
    for line, curve in zip(lines, curves, strict=True):
        denom = y[line.channel]
        good = denom > 1e-12
        split |= bool((np.logical_or.reduceat(good, line.start)
                       & ~np.logical_and.reduceat(good, line.start)).any())
        taken = np.divide(curve, denom, out=np.zeros_like(curve),
                          where=good) * net[line.channel]
        num[line.first] += [taken[i0:i1].sum() for i0, i1 in line.spans]
        den[line.first] += np.where(np.logical_or.reduceat(good, line.start),
                                    line.w_line * line.mass, 0.0)
    return np.maximum(np.divide(num, den, out=vec.copy(), where=den > 0.0), 1e-10), split


@pytest.mark.parametrize("dark", [False, True])
def test_a_partition_cycle_in_place_is_the_same_bits(dark):
    """``dark`` empties one reflection whose window its neighbours only partly
    share, so channels fall under the cut and the cycle takes its masked branch."""
    model, values = _overlapped_lebail()
    if dark:
        model.phases[0].hkl_intensity[2] = 1e-30
    want, split = _plain_cycle(model, values)
    assert split is dark
    model.lebail_update(values, n_cycles=1, tol=0.0)
    assert np.array_equal(model.phases[0].hkl_intensity, want)


def _counting_draws(monkeypatch) -> list:
    drawn: list = []
    real = forward.CompiledModel._draw_omega

    def counted(self, lay, pos, w1, w2, finite, sl, hl, spell, *rest):
        drawn.append((id(self), spell))
        return real(self, lay, pos, w1, w2, finite, sl, hl, spell, *rest)

    monkeypatch.setattr(forward.CompiledModel, "_draw_omega", counted)
    return drawn


def test_a_model_held_at_one_state_is_drawn_once_and_reads_the_same(monkeypatch):
    model, values = _brucite_model(15.0, 120.0)
    wider = {**values, "instrument.profile.w": 2.0 * values["instrument.profile.w"]}
    want = [model.evaluate(v) for v in (values, wider)]
    gap = layer0.lebail_gap(model, values, rwp_rietveld=0.1)
    drawn = _counting_draws(monkeypatch)
    with forward._holding_planes(model):
        got = [model.evaluate(values), model.evaluate(values)]
        held_gap = layer0.lebail_gap(model, values, rwp_rietveld=0.1)
        assert len(drawn) == 1
        # another state is drawn, and never read off the held one
        assert np.array_equal(model.evaluate(wider), want[1])
    assert len(drawn) == 2
    assert all(np.array_equal(y, want[0]) for y in got) and held_gap == gap
    model.evaluate(wider)
    assert len(drawn) == 3              # nothing is held past the block


def test_the_kernels_leave_the_pad_tail_zero():
    """``_draw_omega`` masks the tail only where the numpy expression wrote it."""
    model, values = _brucite_model(15.0, 120.0)
    cp = model.phases[0]
    lay, peaks = cp.batch, model.phase_peaks(0, values)
    pos = lay.gather(peaks, 0)
    omega = model._omega_batch(
        lay, pos, lay.gather(peaks, 1), lay.gather(peaks, 2), np.isfinite(pos),
        values["instrument.geometry.axial_sl"],
        values["instrument.geometry.axial_hl"], compiled.SPELL_FORWARD)
    pad = lay.mask == 0.0
    assert pad.any() and not omega[pad].any()


def test_the_heights_are_read_without_a_width(monkeypatch):
    """The texture arm asks for the heights' own matrix: no profile is drawn
    for it, and it is the heights' part of the width fits' matrix."""
    model, values = _brucite_model(15.0, 120.0)
    (drawn,) = strain_mod.drawn_phases(model, values)
    draws: list[int] = []
    real = strain_mod._Drawn.omega
    monkeypatch.setattr(strain_mod._Drawn, "omega",
                        lambda *a: draws.append(1) or real(*a))
    jtj, jtr = drawn.heights()
    assert draws == [] and jtj.shape == (drawn.n_group,) * 2
    ng = drawn.n_group
    for got, whole in ((jtj, drawn.start.normal[0][:ng, :ng]),
                       (jtr, drawn.start.normal[1][:ng])):
        np.testing.assert_allclose(got, whole, rtol=1e-12, atol=1e-12 * whole.max())
    assert draws == [1]             # the slope's


def test_a_rung_runs_no_arm_a_stage_report_has_no_field_for(monkeypatch):
    """The texture, strain and satellite arms are over half of a report, and a
    rung built with them is the same rung."""
    ref = _fit(False, [])
    kw = dict(model=ref._model, values=ref._answer["values"],
              structure=ref._answer["structure"],
              instrument=ref._answer["instrument"])
    full = report_mod.build_report(ref.result_, **kw)
    assert full.texture and full.strain and full.satellites is not None

    def refuse(*args, **kwargs):
        raise AssertionError("a rung ran an arm it drops")

    for name in ("analyse_texture", "analyse_strain", "analyse_satellites"):
        monkeypatch.setattr(report_mod, name, refuse)
    rung = report_mod._built(ref.result_, rung=True, **kw)
    assert rung.for_stage("s") == full.for_stage("s")
    assert len(_fit(True, []).stage_reports_) == 2
