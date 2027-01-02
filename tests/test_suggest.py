"""WP-1050 `Refinement.suggest()`: one-parameter gains, gates, and the
misfit-injection cases that keep it from handing back a confident singleton."""

import numpy as np
import pytest
from pydantic import ValidationError

import rietx as rx
from rietx.optimize.statistics import block_projection_r2, one_parameter_gains
from rietx.schemas.suggest import (
    SUGGEST_MIN_GAIN,
    CandidateGroup,
    ParameterCandidate,
    SuggestionResult,
)
from rietx.strategy.staged import STRAIN_SEED_PPM
from tests.test_fitreport_layers import _report_for, _result_for, _truth


# ----------------------------------------------------------------------
# one_parameter_gains — brute-force property tests against explicit lstsq
# ----------------------------------------------------------------------
def _ssr(design, r):
    """min ‖r − A β‖² by explicit lstsq — the brute-force reference."""
    if design.shape[1] == 0:
        return float(r @ r)
    beta, *_ = np.linalg.lstsq(design, r, rcond=None)
    resid = r - design @ beta
    return float(resid @ resid)


@pytest.mark.parametrize("seed", range(8))
def test_gain_equals_lstsq_ssr_drop(seed):
    """Δχ²_j == SSR(F) − SSR([F | j]) on random matrices, every candidate."""
    rng = np.random.default_rng(seed)
    m, n_free, n_cand = 120, 5, 7
    jac = rng.standard_normal((m, n_free + n_cand))
    r = rng.standard_normal(m)
    block = list(range(n_free))
    targets = [(n_free + i, f"cand.{i}") for i in range(n_cand)]
    gains = one_parameter_gains(jac, r, block, targets)
    F = jac[:, block]
    for k, path in targets:
        expected = _ssr(F, r) - _ssr(np.column_stack([F, jac[:, k]]), r)
        assert gains[path] == pytest.approx(expected, rel=1e-9, abs=1e-12)


@pytest.mark.parametrize("seed", range(4))
def test_joint_gain_equals_lstsq_ssr_drop(seed):
    """A list-of-columns target scores the SSR drop of freeing the group."""
    rng = np.random.default_rng(100 + seed)
    m, n_free = 90, 4
    jac = rng.standard_normal((m, n_free + 3))
    r = rng.standard_normal(m)
    block = list(range(n_free))
    group = [n_free, n_free + 1, n_free + 2]
    gains = one_parameter_gains(jac, r, block, [(group, "grp")])
    F = jac[:, block]
    expected = _ssr(F, r) - _ssr(np.column_stack([F, jac[:, group]]), r)
    assert gains["grp"] == pytest.approx(expected, rel=1e-9, abs=1e-12)


@pytest.mark.parametrize("seed", range(6))
@pytest.mark.parametrize("noise", [0.5, 3.0])
def test_shift_is_the_gauss_newton_step_over_its_esd(seed, noise):
    """``one_parameter_shifts`` (WP-2336) is the held column's component of
    the explicit Gauss-Newton step on ``[F | j]``, δ = −lstsq(J, r), over
    √(min(χ²_red, 1)·[(JᵀJ)⁻¹]_jj), χ²_red counting the column free.
    ``noise`` puts χ²_red under 1 and over it, so the cap is crossed both
    ways; a rescaled column reads the same number, since units cancel."""
    from rietx.optimize.statistics import one_parameter_shifts

    rng = np.random.default_rng(300 + seed)
    m, n_free, n_cand = 150, 5, 4
    jac = rng.standard_normal((m, n_free + n_cand))
    r = noise * rng.standard_normal(m)
    block = list(range(n_free))
    targets = [(n_free + i, f"cand.{i}") for i in range(n_cand)]
    shifts = one_parameter_shifts(jac, r, block, targets)
    for k, path in targets:
        design = np.column_stack([jac[:, block], jac[:, k]])
        step, *_ = np.linalg.lstsq(design, -r, rcond=None)
        chi2 = min(float(r @ r) / (m - n_free - 1), 1.0)
        esd = np.sqrt(chi2 * np.linalg.inv(design.T @ design)[-1, -1])
        assert shifts[path] == pytest.approx(step[-1] / esd, rel=1e-9)
    scaled = jac.copy()
    scaled[:, n_free] *= -3.7e-6
    again = one_parameter_shifts(scaled, r, block, targets[:1])["cand.0"]
    # a column of the opposite sign is a parameter of the opposite sign
    assert again == pytest.approx(-shifts["cand.0"], rel=1e-9)


def test_shift_is_none_where_no_esd_exists():
    """A zero column and one the free block absorbs have no esd, so their
    shift/esd is ``None`` rather than a number made of rounding."""
    from rietx.optimize.statistics import one_parameter_shifts

    rng = np.random.default_rng(11)
    jac = rng.standard_normal((60, 5))
    jac[:, 3] = 0.0
    jac[:, 4] = 2.0 * jac[:, 0] - jac[:, 1]
    r = rng.standard_normal(60)
    shifts = one_parameter_shifts(jac, r, [0, 1, 2], [(3, "dead"), (4, "absorbed")])
    assert shifts == {"dead": None, "absorbed": None}


def test_gain_scale_invariant():
    """Rescaling a candidate column (any dp/du) leaves its gain unchanged."""
    rng = np.random.default_rng(7)
    jac = rng.standard_normal((80, 6))
    r = rng.standard_normal(80)
    block, target = [0, 1, 2], [(5, "p")]
    base = one_parameter_gains(jac, r, block, target)["p"]
    scaled = jac.copy()
    scaled[:, 5] *= 3.7e-6
    assert one_parameter_gains(scaled, r, block, target)["p"] == pytest.approx(
        base, rel=1e-9)


def test_gain_empty_block_is_raw_score():
    """No free columns: nothing projected out, gain = (jᵀr)²/(jᵀj)."""
    rng = np.random.default_rng(11)
    jac = rng.standard_normal((50, 2))
    r = rng.standard_normal(50)
    gains = one_parameter_gains(jac, r, [], [(0, "a"), (1, "b")])
    for k, key in [(0, "a"), (1, "b")]:
        j = jac[:, k]
        assert gains[key] == pytest.approx(float(j @ r) ** 2 / float(j @ j),
                                           rel=1e-12)


def test_gain_zero_norm_column_skipped_absorbed_scores_zero():
    """Raw-zero column: absent (no leverage).  In-span column: exactly 0.0."""
    rng = np.random.default_rng(13)
    jac = rng.standard_normal((60, 4))
    jac[:, 2] = 0.0                                   # dead column
    jac[:, 3] = 2.0 * jac[:, 0] - jac[:, 1]           # inside span(F)
    r = rng.standard_normal(60)
    gains = one_parameter_gains(jac, r, [0, 1], [(2, "dead"), (3, "absorbed")])
    assert "dead" not in gains
    assert gains["absorbed"] == pytest.approx(0.0, abs=1e-16)


def test_joint_gain_rank_deficient_group_never_overcounts():
    """A duplicated column adds no span, so the group gain equals the single's."""
    rng = np.random.default_rng(17)
    jac = rng.standard_normal((70, 5))
    jac = np.column_stack([jac, jac[:, 4]])           # column 5 == column 4
    r = rng.standard_normal(70)
    block = [0, 1, 2]
    single = one_parameter_gains(jac, r, block, [(4, "j")])["j"]
    joint = one_parameter_gains(jac, r, block, [([4, 5], "grp")])["grp"]
    assert joint == pytest.approx(single, rel=1e-9)


def test_gain_at_linear_minimum_is_zero():
    """r ⟂ span(F ∪ j) — a converged linear fit — scores ≈ 0 everywhere."""
    rng = np.random.default_rng(19)
    jac = rng.standard_normal((100, 4))
    r = rng.standard_normal(100)
    q, _ = np.linalg.qr(jac)
    r = r - q @ (q.T @ r)                             # orthogonal to all columns
    gains = one_parameter_gains(jac, r, [0, 1], [(2, "a"), (3, "b")])
    assert gains["a"] == pytest.approx(0.0, abs=1e-20)
    assert gains["b"] == pytest.approx(0.0, abs=1e-20)


# ----------------------------------------------------------------------
# build_suggestion — synthetic matrices with planted structure
# ----------------------------------------------------------------------
def _build(jac, r, free, cands, chi2_red=1.0, **kw):
    from rietx.strategy.suggest import Candidate, build_suggestion
    return build_suggestion(
        jac, r, free,
        [Candidate(path=p, index=i, **extra) for p, i, extra in cands],
        chi2_red=chi2_red, **kw)


def _planted(seed=31, m=200, n_free=3, n_cand=4, signal=None):
    """Random free block + candidates, residual carrying `signal` of cand 0."""
    rng = np.random.default_rng(seed)
    jac = rng.standard_normal((m, n_free + n_cand))
    r = rng.standard_normal(m)
    if signal:
        r += signal * jac[:, n_free] / np.linalg.norm(jac[:, n_free])
    return jac, r


def test_build_planted_signal_wins_resolved():
    """The candidate whose direction the residual contains ranks first."""
    jac, r = _planted(signal=30.0)
    res = _build(jac, r, [0, 1, 2],
                 [(f"c{i}", 3 + i, {}) for i in range(4)])
    best = res.best_or_none()
    assert best is not None and best.path == "c0"
    assert res.groups[0].resolved and res.groups[0].gain > res.noise_floor
    assert res.n_evaluated == 4 and not res.skipped


def test_build_collinear_pair_is_one_unresolved_group():
    """Two candidates sharing a direction come back as a tie, not a winner."""
    rng = np.random.default_rng(37)
    m = 200
    jac = rng.standard_normal((m, 5))
    jac[:, 4] = jac[:, 3] + 1e-4 * rng.standard_normal(m)
    r = rng.standard_normal(m) + 30.0 * jac[:, 3] / np.linalg.norm(jac[:, 3])
    res = _build(jac, r, [0, 1, 2],
                 [("instrument.profile.w", 3, {}),
                  ("phases.0.gauss_size", 4, {})])
    assert res.best_or_none() is None
    assert len(res.groups) == 1 and not res.groups[0].resolved
    assert {pc.path for pc in res.groups[0].members} == {
        "instrument.profile.w", "phases.0.gauss_size"}
    # the joint gain is what the data measures: ≈ either single gain, never ≈ 2×
    singles = [pc.gain for pc in res.groups[0].members]
    assert res.groups[0].gain == pytest.approx(max(singles), rel=0.05)


def test_build_a_group_keeps_the_rho2_it_was_merged_on():
    """``rho2`` is the correlation the fit would report were both freed: read
    here off the covariance of [free | pair], and for a chain of three it is
    the weakest link the group needs (WP-2350)."""
    rng = np.random.default_rng(37)
    m = 400
    jac = rng.standard_normal((m, 6))
    jac[:, 4] = jac[:, 3] + 0.10 * rng.standard_normal(m)
    jac[:, 5] = jac[:, 4] + 0.15 * rng.standard_normal(m)
    r = rng.standard_normal(m) + 60.0 * jac[:, 4] / np.linalg.norm(jac[:, 4])

    def reported(i, j):
        a = jac[:, [0, 1, 2, i, j]]
        cov = np.linalg.inv(a.T @ a)
        return cov[3, 4] ** 2 / (cov[3, 3] * cov[4, 4])

    pair = _build(jac, r, [0, 1, 2], [("a", 3, {}), ("b", 4, {})])
    [g] = pair.groups
    assert g.rho2 == pytest.approx(reported(3, 4), rel=1e-9) and g.rho2 > 0.95
    chain = _build(jac, r, [0, 1, 2], [("a", 3, {}), ("b", 4, {}), ("c", 5, {})])
    [g] = chain.groups
    pairs = sorted([reported(3, 4), reported(4, 5), reported(3, 5)])
    assert len(g.members) == 3 and g.rho2 == pytest.approx(pairs[1], rel=1e-9)
    alone = _build(jac, r, [0, 1, 2], [("a", 3, {})])
    assert alone.groups[0].resolved and alone.groups[0].rho2 is None


def _twins_either_side_of_the_absorption_gate():
    """Two candidates one direction apart once the free block is removed, one
    of them mostly the free column: NAC's two CaF₂ occupancies in miniature."""
    rng = np.random.default_rng(59)
    m = 400
    q, _ = np.linalg.qr(rng.standard_normal((m, 4)))
    free, own, _, _ = q.T
    jac = np.column_stack([free, own + free, own + 6.0 * free])
    r = rng.standard_normal(m) + 40.0 * own
    return jac, r


def test_build_a_twin_the_absorption_gate_took_still_ties():
    """A listed candidate whose twin is absorbed by the free block is a tie,
    never the data's one choice; every scored candidate stays in one list."""
    jac, r = _twins_either_side_of_the_absorption_gate()
    res = _build(jac, r, [0], [("listed", 1, {}), ("absorbed", 2, {})])
    [g] = res.groups
    assert {pc.path: pc.absorption > 0.95 for pc in g.members} == {
        "listed": False, "absorbed": True}
    assert not g.resolved and g.rho2 == pytest.approx(1.0)
    assert res.non_separable == [] and res.best_or_none() is None
    assert "1 non-separable from the free set" in res.summary
    # the absorbed one alone is no group: it does not lead a tie of its own
    alone = _build(jac, r, [0], [("absorbed", 2, {})])
    assert alone.groups == [] and [p.path for p in alone.non_separable] == ["absorbed"]


def test_build_an_absorbed_twin_survives_the_top_n_cut():
    """``top_n`` cuts the tie, and the absorbed member is still reported."""
    jac, r = _twins_either_side_of_the_absorption_gate()
    lead = np.random.default_rng(67).standard_normal(len(r))
    lead -= jac[:, :2] @ np.linalg.lstsq(jac[:, :2], lead, rcond=None)[0]
    lead /= np.linalg.norm(lead)
    jac, r = np.column_stack([jac, lead]), r + 80.0 * lead
    cands = [("listed", 1, {}), ("absorbed", 2, {}), ("lead", 3, {})]
    cut = _build(jac, r, [0], cands, top_n=1)
    assert _member_paths(cut) == ["lead"]
    assert [pc.path for pc in cut.non_separable] == ["absorbed"]
    full = _build(jac, r, [0], cands)
    assert [len(g.members) for g in full.groups] == [1, 2] and full.non_separable == []


def test_build_rho2_reads_the_link_between_two_absorbed_members():
    """One listed candidate and two absorbed ones: the group holds together
    up to its second-strongest link, wherever that link is."""
    rng = np.random.default_rng(71)
    m = 400
    q, _ = np.linalg.qr(rng.standard_normal((m, 4)))
    free, own, e1, e2 = q.T
    dirs = [own, own + 0.20 * e1, own + 0.22 * e1 + 0.03 * e2]
    jac = np.column_stack([free, dirs[0], dirs[1] + 8.0 * free, dirs[2] + 8.0 * free])
    r = rng.standard_normal(m) + 60.0 * own
    [g] = _build(jac, r, [0], [("a", 1, {}), ("b", 2, {}), ("c", 3, {})]).groups
    r2 = sorted((u @ v) ** 2 / ((u @ u) * (v @ v))
                for u, v in [(dirs[0], dirs[1]), (dirs[0], dirs[2]), (dirs[1], dirs[2])])
    assert len(g.members) == 3 and r2[0] < r2[1] - 1e-3
    assert g.rho2 == pytest.approx(r2[1], rel=1e-9)


def test_build_lists_what_the_floor_keeps_out_and_says_when_bic_admits_it():
    """White residuals on 200 points: ln N is under the floor's 9, so a
    planted gain of 7 is below the floor and ΔBIC still admits it (WP-2350)."""
    rng = np.random.default_rng(61)
    m = 200
    q, _ = np.linalg.qr(rng.standard_normal((m, 4)))
    r = rng.standard_normal(m)
    r -= q @ (q.T @ r)
    r *= np.sqrt(m) / np.linalg.norm(r)
    jac = np.column_stack([q[:, 0], q[:, 1], q[:, 2], np.zeros(m)])
    r = r + np.sqrt(7.0) * q[:, 1] + 1.0 * q[:, 2]
    res = _build(jac, r, [0], [("small", 2, {}), ("pays", 1, {}), ("dead", 3, {})])
    assert res.groups == [] and res.best_or_none() is None
    assert [pc.path for pc in res.below_floor] == ["pays", "small"]
    assert res.below_floor[0].gain == pytest.approx(7.0) and res.noise_floor >= 9.0
    assert res.below_floor[0].delta_bic > 0.0 > res.below_floor[1].delta_bic
    assert res.skipped == ["dead"] and res.n_evaluated == 2
    assert "converged" not in res.summary and "1 candidate(s) below it" in res.summary


def test_build_answers_where_the_residual_is_exactly_zero():
    """Noise-free data at its answer leave χ² = 0, so no ΔBIC is defined
    (WP-2018).  The candidate below the floor carries ``None`` and is not
    counted as one ΔBIC admits."""
    jac = np.eye(20)[:, :2]
    res = _build(jac, np.zeros(20), [0], [("still", 1, {})])
    assert [(pc.path, pc.delta_bic) for pc in res.below_floor] == [("still", None)]
    assert res.best_or_none() is None and res.summary.startswith("no separable")
    assert "candidate(s) below it" not in res.summary


def test_build_absorbed_candidate_never_wins():
    """A candidate the free block can imitate is non-separable, whatever its
    apparent gain — the 1/(1−R²) blow-up must not buy it the top slot."""
    rng = np.random.default_rng(41)
    m = 200
    jac = rng.standard_normal((m, 5))
    jac[:, 3] = jac[:, 0] + 0.05 * rng.standard_normal(m)   # ≈ in span(F)
    r = rng.standard_normal(m) + 5.0 * jac[:, 0] / np.linalg.norm(jac[:, 0])
    res = _build(jac, r, [0, 1, 2],
                 [("absorbed", 3, {}), ("clean", 4, {})])
    assert [pc.path for pc in res.non_separable] == ["absorbed"]
    assert res.non_separable[0].absorption > 0.95
    assert all(pc.path != "absorbed"
               for g in res.groups for pc in g.members)


def test_build_converged_suggests_nothing():
    """r ⟂ every column: groups empty, best None, and no gain is more than
    rounding, so the summary names none.  It never says the fit is converged,
    which one linear step does not show (COD 4001054, WP-2012)."""
    rng = np.random.default_rng(43)
    jac = rng.standard_normal((150, 5))
    q, _ = np.linalg.qr(jac)
    r = rng.standard_normal(150)
    r -= q @ (q.T @ r)
    res = _build(jac, r, [0, 1], [(f"c{i}", 2 + i, {}) for i in range(3)])
    assert res.groups == [] and res.best_or_none() is None
    assert max(pc.gain for pc in res.below_floor) < 1e-25
    assert "clears the noise floor (3 candidate(s)" in res.summary
    assert "converged" not in res.summary


@pytest.mark.parametrize("order", [("a", "b"), ("b", "a")])
@pytest.mark.parametrize("bound", [None, "a", "b"])
def test_build_the_summary_names_the_first_path_of_a_tie(order, bound):
    """Two gains equal to rounding are one gain, so the last digit does not
    choose the name, whichever list a candidate is in (WP-2018)."""
    q, _ = np.linalg.qr(np.random.default_rng(5).standard_normal((200, 4)))
    free, one, two, rest = q.T
    named = set()
    for k in (-1, 0, 1):
        column = {"a": one * (1 + k * 1e-14), "b": two}
        r = -2.0 * one * (1 + k * 1e-14) - 2.0 * two + 14.0 * rest
        box = {}
        if bound:
            # a gain past the floor, of which the box leaves the other's 4
            r = r - (4.0 if bound == "a" else 0.0) * one - (
                4.0 if bound == "b" else 0.0) * two
            box = {"value": 0.0, "hi": 6.0 * (1.0 - np.sqrt(1.0 - 4.0 / 36.0))}
        res = _build(np.column_stack([free, *(column[p] for p in order)]), r, [0],
                     [(p, i + 1, box if p == bound else {})
                      for i, p in enumerate(order)])
        assert res.groups == [] and [pc.path for pc in res.bound_limited] == [
            p for p in (bound,) if p]
        assert [pc.gain for pc in (*res.below_floor, *res.bound_limited)] == [
            pytest.approx(4.0, rel=1e-10)] * 2
        named.add(res.summary.split(" for ")[1].split(" (")[0])
    assert named == {"a"}


def test_build_a_large_gain_it_cannot_rank_is_not_called_convergence():
    """A candidate the free set imitates is not ranked however large its gain,
    so an empty ranking counts it and claims nothing about the fit."""
    rng = np.random.default_rng(44)
    q, _ = np.linalg.qr(rng.standard_normal((150, 2)))
    twin = q[:, 0] + 0.03 * q[:, 1]
    res = _build(np.column_stack([q[:, 0], twin]), 12.0 * q[:, 1], [0],
                 [("twin", 1, {})])
    assert res.groups == [] and res.below_floor == []
    assert res.non_separable[0].gain > res.noise_floor
    assert res.summary.startswith("no separable held parameter's")
    assert "1 non-separable" in res.summary and "converged" not in res.summary


def test_build_zero_column_skipped_seed_reported():
    jac, r = _planted(signal=30.0)
    jac[:, 4] = 0.0
    r += 25.0 * jac[:, 5] / np.linalg.norm(jac[:, 5])   # seeded one has signal too
    res = _build(jac, r, [0, 1, 2],
                 [("c0", 3, {}),
                  ("dead.path", 4, {}),
                  ("seeded.path", 5,
                   {"seeded": True, "seed_value": 1e-3})])
    assert res.skipped == ["dead.path"]
    assert res.n_evaluated == 2
    by_path = {pc.path: pc for g in res.groups for pc in g.members}
    assert by_path["seeded.path"].seeded
    assert by_path["seeded.path"].seed_value == 1e-3


def test_build_gradient_physical_units():
    """gradient is the slope of χ² with the free block re-solved, sign
    preserved: the column is already in the parameter's own units (WP-1938).
    A central difference is exact on a quadratic."""
    jac, r = _planted(signal=30.0)
    res = _build(jac, r, [0, 1, 2], [("c0", 3, {})])
    pc = res.groups[0].members[0]
    up, down = (_ssr(jac[:, :3], r + s * jac[:, 3]) for s in (1.0, -1.0))
    assert pc.gradient == pytest.approx((up - down) / 2.0, rel=1e-9)


def test_build_gradient_names_the_way_the_gain_moves():
    """WP-2115: a free column off its minimum turned the sign of 2·jᵀr, so a
    parameter its floor stops read as one that wants to grow."""
    rng = np.random.default_rng(3)
    basis, _ = np.linalg.qr(rng.standard_normal((200, 2)))
    f, u = basis.T
    c = 0.6 * f + 0.8 * u
    jac, r = np.column_stack([f, c]), -50.0 * f + 20.0 * u
    assert jac[:, 1] @ r < 0.0          # what the plain derivative said
    res = _build(jac, r, [0], [("c", 1, dict(value=0.0, lo=0.0, hi=np.inf))])
    [held] = res.bound_limited
    assert held.gain == 0.0 and held.gradient > 0.0
    # the unbounded step, off the row's own two numbers, is a refit's
    step = -2.0 * held.gain_unbounded / held.gradient
    assert step == pytest.approx(np.linalg.lstsq(jac, -r, rcond=None)[0][1])
    # a column the free block absorbs has no direction to name
    absorbed = _build(np.column_stack([f, f]), r, [0], [("c", 1, {})])
    assert absorbed.non_separable[0].gradient == 0.0


def test_build_a_member_its_bound_stops_is_still_charged():
    """WP-2115: the refit this predicts frees and counts both
    (``FreedComparison.n_charged``), so the prediction does."""
    rng = np.random.default_rng(3)
    basis, _ = np.linalg.qr(rng.standard_normal((200, 2)))
    a, b = basis.T
    twin = 0.99999 * a + np.sqrt(1 - 0.99999**2) * b
    r = -20.0 * a + 0.5 * b             # the pair wants the twin to go down
    box = dict(value=1.0, lo=0.5, hi=np.inf)
    res = _build(np.column_stack([a, twin]), r, [],
                 [("a", 0, {}), ("b", 1, box)])
    [group] = res.groups
    assert len(group.members) == 2 and group.gain < float(r @ r) - 0.1
    from rietx.report.layer2 import delta_bic
    chi2 = float(r @ r)
    assert group.delta_bic == pytest.approx(delta_bic(chi2, chi2 - group.gain, 200, 2))


def test_build_action_kind_cross_reference():
    """Two-way fnmatch against Layer-2 action paths, first match wins."""
    class FakeAction:
        def __init__(self, kind, paths):
            self.kind, self.parameter_paths = kind, paths

    jac, r = _planted(signal=30.0)
    res = _build(jac, r, [0, 1, 2],
                 [("instrument.zero_shift", 3, {}),
                  ("phases.0.cell.a", 4, {})],
                 actions=[FakeAction("refine_zero_shift",
                                     ["instrument.zero_shift"]),
                          FakeAction("refine_cell", ["phases.*.cell.*"])])
    by_path = {pc.path: pc for g in res.groups for pc in g.members}
    assert by_path["instrument.zero_shift"].action_kind == "refine_zero_shift"
    if "phases.0.cell.a" in by_path:          # only if it cleared the floor
        assert by_path["phases.0.cell.a"].action_kind == "refine_cell"


def test_build_top_n_truncates_groups():
    rng = np.random.default_rng(47)
    m = 300
    jac = rng.standard_normal((m, 8))
    r = rng.standard_normal(m)
    for k in range(2, 8):                     # every candidate carries signal
        r += 20.0 * jac[:, k] / np.linalg.norm(jac[:, k])
    res = _build(jac, r, [0, 1], [(f"c{i}", 2 + i, {}) for i in range(6)],
                 top_n=2)
    assert len(res.groups) == 2
    assert res.n_evaluated == 6
    # and the sentence says how many it cut, whose members are in no list
    assert ", 4 lower group(s) past top_n;" in res.summary
    whole = _build(jac, r, [0, 1], [(f"c{i}", 2 + i, {}) for i in range(6)],
                   top_n=6)
    assert len(whole.groups) == 6 and "past top_n" not in whole.summary


# ----------------------------------------------------------------------
# a box around the candidate: the gain it can reach (WP-1998)
# ----------------------------------------------------------------------
def _bounded_oracle(jac, r, free, cols, lo, hi):
    """Σr² drop over the free block alone when ``cols`` are freed inside
    ``[lo, hi]`` (step offsets): one bounded solve of the whole linearised
    problem, the free block unbounded, no projection anywhere."""
    from scipy.optimize import lsq_linear

    a = jac[:, list(free) + list(cols)]
    lb = np.r_[np.full(len(free), -np.inf), lo]
    ub = np.r_[np.full(len(free), np.inf), hi]
    sol = lsq_linear(a, -r, bounds=(lb, ub), method="trf", tol=1e-14)
    f = jac[:, list(free)]
    base = r + f @ np.linalg.lstsq(f, -r, rcond=None)[0]
    after = r + a @ sol.x
    return float(base @ base) - float(after @ after)


def _free_step(jac, r, free, col):
    """The unconstrained Gauss-Newton step of ``col`` with ``free`` re-solved."""
    a = jac[:, list(free) + [col]]
    return float(np.linalg.lstsq(a, -r, rcond=None)[0][-1])


@pytest.mark.parametrize("side", ["floor", "ceiling"])
def test_build_a_candidate_on_its_bound_facing_out_scores_zero(side):
    """The WP-1998 case: the data pushes the parameter through its bound, so
    no step inside the box moves χ², and it is listed, not suggested."""
    jac, r = _planted(signal=30.0 if side == "floor" else -30.0)
    step = _free_step(jac, r, [0, 1, 2], 3)
    assert (step < 0) == (side == "floor")      # facing out of the box below
    box = {"value": 2.0, "lo": 2.0} if side == "floor" else {"value": 2.0, "hi": 2.0}
    res = _build(jac, r, [0, 1, 2], [("c0", 3, box), ("c1", 4, {})])
    free_of_box = _build(jac, r, [0, 1, 2], [("c0", 3, {}), ("c1", 4, {})])
    assert all(pc.path != "c0" for g in res.groups for pc in g.members)
    [held] = res.bound_limited
    assert held.path == "c0" and held.gain == 0.0
    assert held.gain_unbounded == free_of_box.groups[0].gain > res.noise_floor
    assert res.best_or_none() is None or res.best_or_none().path != "c0"
    assert "1 held back by a bound" in res.summary
    assert "held back" not in free_of_box.summary
    # room for a gain just under the floor: the largest below it is this one
    room = 1.0 - np.sqrt(1.0 - 0.9 * res.noise_floor / held.gain_unbounded)
    box = {"value": 2.0, "lo" if side == "floor" else "hi": 2.0 + room * step}
    res = _build(jac, r, [0, 1, 2], [("c0", 3, box), ("c1", 4, {})])
    assert res.groups == [] and res.bound_limited[0].gain > res.below_floor[0].gain
    assert f"the largest below it is Δχ² {res.bound_limited[0].gain:.3g} for c0" in res.summary


@pytest.mark.parametrize("where", ["behind", "beyond"])
def test_build_a_bound_the_step_does_not_reach_changes_no_bit(where):
    """A bound behind the step, or farther than it, is the unbounded answer to
    the bit: gain, ΔBIC and summary alike."""
    jac, r = _planted(signal=30.0)
    step = _free_step(jac, r, [0, 1, 2], 3)          # < 0, see above
    box = ({"value": 0.0, "hi": 0.0} if where == "behind"
           else {"value": 0.0, "lo": 1.01 * step})
    res = _build(jac, r, [0, 1, 2], [("c0", 3, box)])
    ref = _build(jac, r, [0, 1, 2], [("c0", 3, {})])
    assert res.groups == ref.groups and res.summary == ref.summary
    assert res.groups[0].members[0].gain == res.groups[0].members[0].gain_unbounded
    assert res.bound_limited == []


@pytest.mark.parametrize("seeded", [False, True])
def test_build_a_bound_inside_the_step_matches_a_bounded_solve(seeded):
    """Near a bound the gain is the one a bounded least squares reaches, and a
    seeded candidate's room is measured from its seed, not its stored value."""
    jac, r = _planted(signal=30.0)
    step = _free_step(jac, r, [0, 1, 2], 3)
    value = 0.3 if seeded else 5.0
    lo = value + 0.3 * step                          # room for 30 % of the step
    extra = {"value": value, "lo": lo}
    if seeded:
        extra.update(seeded=True, seed_value=value)
    res = _build(jac, r, [0, 1, 2], [("c0", 3, extra)])
    pc = res.groups[0].members[0]
    assert pc.gain == pytest.approx(pc.gain_unbounded * 0.3 * 1.7, rel=1e-12)
    assert pc.gain == pytest.approx(
        _bounded_oracle(jac, r, [0, 1, 2], [3], [lo - value], [np.inf]), rel=1e-8)
    assert res.groups[0].gain == pc.gain
    # the per-candidate ΔBIC is charged at the bounded gain, as the group is
    # (a one-member group adds one parameter, the same as the candidate)
    assert pc.delta_bic == res.groups[0].delta_bic


def test_build_a_groups_joint_gain_is_bounded_by_its_members_boxes():
    """A tie whose joint step leaves the box is scored at the bounded joint
    optimum — never above the unbounded joint gain, and equal to a direct
    bounded solve of the whole linearised problem."""
    rng = np.random.default_rng(53)
    m = 200
    jac = rng.standard_normal((m, 5))
    jac[:, 4] = jac[:, 3] + 0.1 * rng.standard_normal(m)
    r = rng.standard_normal(m) + 40.0 * jac[:, 3] / np.linalg.norm(jac[:, 3])
    a = jac[:, [0, 1, 2, 3, 4]]
    joint = np.linalg.lstsq(a, -r, rcond=None)[0][3:]
    # each member keeps 60 % of its own share of the joint step
    lo = np.where(joint < 0, 0.6 * joint, -np.inf)
    hi = np.where(joint > 0, 0.6 * joint, np.inf)
    boxes = [{"value": 0.0, "lo": float(lo[k]), "hi": float(hi[k])} for k in range(2)]
    res = _build(jac, r, [0, 1, 2], [("p", 3, boxes[0]), ("q", 4, boxes[1])])
    ref = _build(jac, r, [0, 1, 2], [("p", 3, {}), ("q", 4, {})])
    assert len(res.groups) == 1 and not res.groups[0].resolved
    assert len(ref.groups) == 1
    assert res.groups[0].gain < ref.groups[0].gain
    assert res.groups[0].gain == pytest.approx(
        _bounded_oracle(jac, r, [0, 1, 2], [3, 4], lo, hi), rel=1e-8)
    assert res.groups[0].delta_bic < ref.groups[0].delta_bic


@pytest.mark.parametrize("scale", [1.0, 1e-12, 1e-14, 1e-20])
@pytest.mark.parametrize("boxed", [False, True])
def test_build_a_groups_gain_does_not_depend_on_its_members_units(scale, boxed):
    """The joint gain, the box check and the bounded solve read one set of
    unit-norm columns (WP-2115).  Least squares on the raw ones cut a member
    1e13 smaller than its twin, and the pair's gain came out below a member's
    own."""
    rng = np.random.default_rng(3)
    m = 400
    f, p, d = rng.standard_normal((3, m))
    r = rng.standard_normal(m) - 30 * p / np.linalg.norm(p) - 30 * d / np.linalg.norm(d)
    jac = np.column_stack([f, p, p + 0.1 * d])
    box = {"value": 0.0, "lo": -0.1, "hi": 0.1} if boxed else {}
    one = _build(jac, r, [0], [("p", 1, box), ("q", 2, {})])
    jac = jac * [1.0, 1.0, scale]
    res = _build(jac, r, [0], [("p", 1, box), ("q", 2, {})])
    [g] = res.groups
    assert len(g.members) == 2
    assert g.gain == pytest.approx(one.groups[0].gain, rel=1e-9)
    assert g.gain >= max(pc.gain for pc in g.members)
    if scale == 1.0:
        assert g.gain == pytest.approx(_bounded_oracle(
            jac, r, [0], [1, 2], [-0.1 if boxed else -np.inf, -np.inf],
            [0.1 if boxed else np.inf, np.inf]), rel=1e-8)


def test_build_factors_the_free_block_once(monkeypatch):
    """Every gain and absorption reads one QR of the free block, a tie's joint
    gain included, and the numbers are the ones each function gives from a QR
    of its own (WP-2115).  It was 11 on a fluorapatite fit, a fifth of the call."""
    from rietx.optimize import statistics
    from rietx.strategy import suggest

    jac, r = _planted(n_cand=2, signal=30.0)
    jac = np.column_stack([jac, jac[:, 3] + 1e-3 * jac[:, 4]])
    free, plain = [0, 1, 2], statistics._span_basis
    blocks = []

    def counted(j, cols):
        blocks.append(list(cols))
        return plain(j, cols)

    monkeypatch.setattr(statistics, "_span_basis", counted)
    monkeypatch.setattr(suggest, "_span_basis", counted)
    res = _build(jac, r, free, [("a", 3, {}), ("b", 4, {}), ("c", 5, {})])
    assert blocks.count(free) == 1
    tie = next(g for g in res.groups if len(g.members) == 2)
    assert {pc.path for pc in tie.members} == {"a", "c"}
    targets = [([3, 5], "g"), (3, "a")]
    own = one_parameter_gains(jac, r, free, targets)
    assert tie.gain == own["g"]
    basis = plain(jac, free)
    assert own == one_parameter_gains(jac, r, free, targets, basis=basis)
    assert (block_projection_r2(jac, free, targets[1:], basis=basis)
            == block_projection_r2(jac, free, targets[1:]))
    with pytest.raises(ValueError, match="nuisance"):
        block_projection_r2(jac, free, targets[1:], nuisance=[4], basis=basis)


def test_build_a_partner_on_its_floor_is_no_alternative_to_the_one_that_moves():
    """``q`` wants to grow and ``p``, on its floor with the opposite column,
    could only help by going below it.  Freeing ``p`` alone gains nothing, so
    the two are no tie: ``q`` is resolved at exactly what a stage freeing ``q``
    reaches, and ``p`` is in ``bound_limited``.  A stage freeing both gains
    more, since ``p`` can then grow against ``q``; that is what the next call
    scores, with ``q`` free (WP-2115 item 1)."""
    rng = np.random.default_rng(3)
    m = 400
    p, d = rng.standard_normal((2, m))
    p, d = p / np.linalg.norm(p), d / np.linalg.norm(d)
    q = p + 0.3 * d
    r = -(120.0 * q - 90.0 * p) + rng.standard_normal(m)
    jac = np.column_stack([q, -p])
    floored = {"value": 0.0, "lo": 0.0}
    res = _build(jac, r, [], [("q", 0, {}), ("p", 1, floored)])
    [g] = res.groups
    assert [pc.path for pc in g.members] == ["q"] and g.resolved
    assert [(pc.path, pc.gain) for pc in res.bound_limited] == [("p", 0.0)]
    alone = _bounded_oracle(jac, r, [], [0], [-np.inf], [np.inf])
    both = _bounded_oracle(jac, r, [], [0, 1], [-np.inf, 0.0], [np.inf, np.inf])
    assert g.gain == pytest.approx(alone, rel=1e-8)
    assert both > alone + 50 * res.noise_floor
    then = _build(jac, r, [0], [("p", 1, floored)])
    scored = [pc for grp in then.groups for pc in grp.members] or then.non_separable
    assert [pc.path for pc in scored] == ["p"]
    assert scored[0].gain == pytest.approx(both - alone, rel=1e-8)


def test_build_a_groups_box_that_holds_the_joint_step_changes_no_bit():
    """A box wider than every step the group or its members take is the
    unbounded answer to the bit."""
    rng = np.random.default_rng(53)
    m = 200
    jac = rng.standard_normal((m, 5))
    jac[:, 4] = jac[:, 3] + 0.1 * rng.standard_normal(m)
    r = rng.standard_normal(m) + 40.0 * jac[:, 3] / np.linalg.norm(jac[:, 3])
    joint = np.linalg.lstsq(jac, -r, rcond=None)[0][3:]
    # wide enough for the joint step and for each member's own single step
    reach = [2 * max(abs(joint[k]), abs(_free_step(jac, r, [0, 1, 2], 3 + k)))
             for k in range(2)]
    boxes = [{"value": 1.0, "lo": 1.0 - d, "hi": 1.0 + d} for d in reach]
    res = _build(jac, r, [0, 1, 2], [("p", 3, boxes[0]), ("q", 4, boxes[1])])
    ref = _build(jac, r, [0, 1, 2], [("p", 3, {}), ("q", 4, {})])
    assert res.groups == ref.groups and res.summary == ref.summary


# ----------------------------------------------------------------------
# schemas — round-trip, forbid, and the best_or_none gate
# ----------------------------------------------------------------------
def _candidate(path="instrument.zero_shift", gain=120.0, **kw):
    return ParameterCandidate(path=path, gain=gain, gradient=-3.4e2, **kw)


def _result(groups, **kw):
    kw.setdefault("chi2_red", 2.5)
    kw.setdefault("noise_floor", SUGGEST_MIN_GAIN * 2.5)
    kw.setdefault("summary", "test")
    return SuggestionResult(groups=groups, **kw)


def test_suggestion_result_json_round_trip():
    res = _result(
        [CandidateGroup(members=[_candidate(action_kind="refine_zero_shift")],
                        gain=120.0, resolved=True, delta_bic=104.0),
         CandidateGroup(members=[_candidate("instrument.profile.w", 40.0),
                                 _candidate("phases.0.gauss_size", 38.0,
                                            seeded=True, seed_value=1e-3)],
                        gain=41.0, resolved=False, delta_bic=8.5)],
        non_separable=[_candidate("phases.0.scale", 5.0, absorption=0.99)],
        bound_limited=[_candidate("phases.0.extinction", 0.0,
                                  gain_unbounded=96.1)],
        below_floor=[_candidate("phases.0.atoms.La.occ", 3.0)],
        skipped=["phases.0.biso"], n_evaluated=5)
    back = SuggestionResult.model_validate_json(res.model_dump_json())
    assert back == res
    assert back.groups[1].members[1].seed_value == 1e-3


def test_suggestion_schemas_forbid_extras():
    for cls, kwargs in [
        (ParameterCandidate, dict(path="p", gain=1.0, gradient=0.0)),
        (CandidateGroup, dict(members=[_candidate()], gain=1.0, resolved=True,
                              delta_bic=0.5)),
        (SuggestionResult, dict(chi2_red=1.0, noise_floor=9.0, summary="s")),
    ]:
        with pytest.raises(ValidationError):
            cls(**kwargs, unexpected=1)


def test_candidate_group_needs_a_member():
    with pytest.raises(ValidationError):
        CandidateGroup(members=[], gain=0.0, resolved=True, delta_bic=0.0)


def test_candidate_group_needs_its_delta_bic():
    """Required, not defaulted (WP-1305): a 0.0 nobody computed reads as "the
    parameter is exactly worth its cost", which is WP-1076's defaulted lie."""
    with pytest.raises(ValidationError):
        CandidateGroup(members=[_candidate()], gain=120.0, resolved=True)


def test_best_or_none_gates():
    """Empty list, unresolved top and a top ΔBIC refuses all abstain; a
    resolved top ΔBIC admits answers."""
    assert _result([]).best_or_none() is None
    tie = CandidateGroup(members=[_candidate(), _candidate("instrument.profile.w")],
                         gain=50.0, resolved=False, delta_bic=30.0)
    assert _result([tie]).best_or_none() is None
    win = CandidateGroup(members=[_candidate()], gain=120.0, resolved=True,
                         delta_bic=104.0)
    best = _result([win, tie]).best_or_none()
    assert best is not None and best.path == "instrument.zero_shift"


def test_the_polarisation_leads_and_is_never_the_answer():
    """WP-2004: the optics fix K, and Biso, absorption and roughness imitate it."""
    k = "instrument.polarization"
    top = CandidateGroup(members=[_candidate(k)], gain=120.0, resolved=True,
                         delta_bic=104.0)
    biso = CandidateGroup(members=[_candidate("phases.0.atoms.0.biso")],
                          gain=100.0, resolved=True, delta_bic=90.0)
    assert _result([top, biso]).best_or_none() is None       # and none promoted
    assert _result([biso, top]).best_or_none().path == "phases.0.atoms.0.biso"
    # the sentence says the same thing, and gives the next call
    jac, r = _planted(signal=30.0)
    said = _build(jac, r, [0, 1, 2], [(k, 3, {})])
    assert said.groups[0].delta_bic > 0 and said.best_or_none() is None
    assert said.summary.startswith(f"{k} leads: ")
    assert "known from the beam optics" in said.summary


@pytest.mark.parametrize("delta_bic", [-1.3, 0.0])
def test_best_or_none_never_names_what_delta_bic_refuses(delta_bic):
    """WP-1998: the resolved leader of a result whose own ΔBIC refuses it is
    not the answer, and a group below it that ΔBIC admits is not promoted —
    the groups rank by Δχ², and picking on a second statistic is the caller's."""
    refused = CandidateGroup(members=[_candidate("phases.0.extinction")],
                             gain=96.1, resolved=True, delta_bic=delta_bic)
    admitted = CandidateGroup(members=[_candidate()], gain=60.0, resolved=True,
                              delta_bic=12.0)
    assert _result([refused]).best_or_none() is None
    assert _result([refused, admitted]).best_or_none() is None


def test_summary_says_a_refused_leader_leads_and_an_admitted_one_is_next():
    """The sentence and ``best_or_none`` say one thing (WP-1998)."""
    jac, r = _planted(signal=30.0)
    admitted = _build(jac, r, [0, 1, 2], [("c0", 3, {})])
    assert admitted.groups[0].delta_bic > 0
    assert admitted.summary.startswith("free c0 next: ")
    assert admitted.best_or_none().path == "c0"
    # how much of the misfit the leader would remove (WP-2004)
    share = admitted.groups[0].gain / float(r @ r)
    assert 0.01 < share < 1.0
    assert f"({share:.0%} of χ²), ΔBIC" in admitted.summary
    # a gain over the floor that does not pay for itself at N_eff = N/3²
    jac, r = _planted(signal=4.5)
    refused = _build(jac, r, [0, 1, 2], [("c0", 3, {})], esd_inflation=3.0)
    assert refused.groups[0].gain > refused.noise_floor
    assert refused.groups[0].delta_bic < 0
    assert refused.summary.startswith("c0 leads: ")
    assert "ΔBIC refuses it" in refused.summary
    assert refused.best_or_none() is None


def test_pairwise_r2_via_nuisance_matches_projected_correlation():
    """The grouping gate's statistic: block_projection_r2 with the free set as
    nuisance is exactly ρ² between the two projected columns."""
    rng = np.random.default_rng(23)
    jac = rng.standard_normal((80, 5))
    free = [0, 1, 2]
    r2 = block_projection_r2(jac, [3], [(4, "b")], nuisance=free)["b"]
    q, _ = np.linalg.qr(jac[:, free])
    a = jac[:, 3] - q @ (q.T @ jac[:, 3])
    b = jac[:, 4] - q @ (q.T @ jac[:, 4])
    rho2 = float(a @ b) ** 2 / (float(a @ a) * float(b @ b))
    assert r2 == pytest.approx(rho2, rel=1e-12)


# ----------------------------------------------------------------------
# misfit injection — the layers suite's truth fixture, one planted cause
# each.  The module fixture is shared, so the whole file pins one worker.
# ----------------------------------------------------------------------
pytestmark = pytest.mark.xdist_group("suggest")


@pytest.fixture(scope="module")
def truth():
    return _truth()


def _refinement(truth, free=("phases.*.scale", "instrument.background.*")):
    """A Refinement at the truth state (deep-copied by __init__) + the data."""
    structure, ins, data = truth
    r = rx.Refinement(structure, ins)
    r.set_vary(["*"], None)
    for glob in free:
        r.set_vary([glob])
    return r, data


def _member_paths(res):
    return [m.path for g in res.groups for m in g.members]


def test_converged_state_suggests_nothing(truth):
    """Negative control: at the truth values nothing clears the floor.

    Calibration recorded in SUGGEST_MIN_GAIN's comment: the largest converged
    gain measured here is 5.7 against a floor of 9.10 (χ²_red 1.011)."""
    r, data = _refinement(truth)
    res = r.suggest(data)
    assert res.groups == [] and res.best_or_none() is None
    assert res.chi2_red == pytest.approx(1.0, abs=0.1)
    assert f"for {res.below_floor[0].path}" in res.summary
    assert res.n_evaluated > 10  # it looked, and found nothing — not vice versa


def test_injected_zero_shift_ranks_top_as_its_honest_tie(truth):
    """A 0.02° zero shift puts {zero_shift, sample_displacement} on top —
    unresolved, because at these weights the two are not separable, which is
    the tie Toby's per-derivative ranking would have silently broken."""
    r, data = _refinement(truth)
    r.instrument.zero_shift.value = 0.02
    res = r.suggest(data, exclude=["instrument.geometry.axial_*"])
    assert not any("axial" in p for p in _member_paths(res))
    top = res.groups[0]
    assert {m.path for m in top.members} == {
        "instrument.zero_shift", "instrument.geometry.sample_displacement"}
    assert not top.resolved and res.best_or_none() is None
    assert top.gain > 100 * res.noise_floor  # ~4 orders above a converged state


def test_every_scored_parameter_is_in_exactly_one_list(truth):
    """WP-2350: with ``top_n`` out of the way nothing scored is lost, each
    entry with its gain, ΔBIC and overlap.  The default ``top_n`` cuts groups
    and leaves their members in no list, which ``n_evaluated`` shows."""
    r, data = _refinement(truth)
    r.instrument.zero_shift.value = 0.02

    def listed(res):
        return [*(pc for g in res.groups for pc in g.members), *res.non_separable,
                *res.bound_limited, *res.below_floor]

    full = r.suggest(data, top_n=10**6)
    paths = [pc.path for pc in listed(full)]
    assert len(paths) == len(set(paths)) == full.n_evaluated
    assert all(pc.delta_bic is not None and 0.0 <= pc.absorption <= 1.0
               for pc in listed(full))
    cut = r.suggest(data, top_n=1)
    assert cut.n_evaluated == full.n_evaluated and len(cut.groups) == 1
    missing = set(paths) - {pc.path for pc in listed(cut)}
    assert missing and missing <= {pc.path for g in full.groups[1:] for pc in g.members}


def test_a_pattern_matching_nothing_warns_naming_it(truth):
    """Rule 4 (WP-2303): a misspelt ``include`` scored nothing and a misspelt
    ``exclude`` let its candidates through, each without a word.  A literal
    is judged too, since ``suggest`` never raised on an unknown one."""
    import warnings

    r, data = _refinement(truth)
    with pytest.warns(UserWarning) as caught:
        r.suggest(data, include=["instrument.zero_shif", "instrument.*"],
                  exclude=["instrument.geometry.axal_*"])
    pointer = "which matches no parameter of this model. " \
              "Refinement.parameters() lists every path."
    assert [str(w.message) for w in caught] == [
        "suggest(include=) scored nothing for 'instrument.zero_shif', which "
        "matches no parameter of this model. Did you mean "
        "'instrument.zero_shift'?",
        f"suggest(exclude=) excluded nothing for 'instrument.geometry.axal_*', "
        f"{pointer}"]
    with warnings.catch_warnings():
        warnings.simplefilter("error")      # a pattern that matched says nothing
        # a bare string is one pattern; split, its "*" excluded everything
        res = r.suggest(data, include="instrument.*", exclude="instrument.zero_*")
    assert res.n_evaluated > 0
    assert not any(p.startswith("instrument.zero_") for p in _member_paths(res))


def test_a_cold_pawley_probe_partitions_before_it_scores(truth):
    """WP-2062: a Pawley *fit* starts its intensities flat and solves them,
    but ``suggest`` solves nothing.  Before any Pawley fit its probe has no
    intensities to carry, so it partitions the data as the Le Bail probe
    does.  Scored at the flat start instead, the 0.02° zero shift's column
    is drawn on equal-height peaks and χ²_red, which sets the noise floor,
    rises many times over (9x on FAP, 14x on NAC, where the list came back
    empty and read as a converged fit)."""
    r, data = _refinement(truth, free=("instrument.background.*",))
    r.instrument.zero_shift.value = 0.02
    res = r.suggest(data, mode="pawley", exclude=["instrument.geometry.axial_*"])
    assert res.groups, res.summary
    assert {m.path for m in res.groups[0].members} == {
        "instrument.zero_shift", "instrument.geometry.sample_displacement"}
    assert res.chi2_red < 1e3


def test_zero_shift_layer2_agreement_recorded(truth):
    """The FitReport's refine_zero_shift action lands on the candidate — and
    every recorded kind is in the Layer-2 vocabulary: ``action_kind`` is a
    plain str because schemas cannot import report, so this meta-assertion
    (``typing.get_args(ActionKind)``) is what pins it."""
    from typing import get_args

    from rietx.report.schemas import ActionKind

    structure, ins, data = truth
    r, _ = _refinement(truth)
    r.instrument.zero_shift.value = 0.02
    report = _report_for(r.structure, r.instrument, data)
    assert "refine_zero_shift" in [a.kind for a in report.suggested_actions]
    res = r.suggest(data, report=report,
                    exclude=["instrument.geometry.axial_*"])
    by_path = {m.path: m for g in res.groups for m in g.members}
    assert by_path["instrument.zero_shift"].action_kind == "refine_zero_shift"
    vocabulary = get_args(ActionKind)
    for m in by_path.values():
        assert m.action_kind is None or m.action_kind in vocabulary


def test_injected_w_error_resolved_and_sample_widths_held_by_their_floor(truth):
    """A W error yields a *resolved* W winner.  The peaks are too broad, so
    every sample width, sitting on its floor of 0, could only help by going
    negative: each scores 0 and is listed in ``bound_limited`` with its
    unbounded leverage beside it (WP-1998), where before it tied with its
    instrument twin (X with lor_size) on a step its floor forbids."""
    r, data = _refinement(truth)
    r.instrument.profile.w.value = 6e-3
    res = r.suggest(data)
    best = res.best_or_none()
    assert best is not None and best.path == "instrument.profile.w"
    held = {pc.path: pc for pc in res.bound_limited}
    for p in ("phases.0.lor_size", "phases.0.lor_strain",
              "phases.0.gauss_size", "phases.0.gauss_strain"):
        assert held[p].gain == 0.0 and held[p].gain_unbounded > res.noise_floor
    assert not set(held) & set(_member_paths(res))


def test_candidate_absorbed_by_free_set_is_not_a_winner(truth):
    """With U,V,W free, gauss_size (variance ∝ 1/cos² = U+W's span) is
    non-separable: whatever it would fit, the free set already reaches."""
    r, data = _refinement(truth, free=(
        "phases.*.scale", "instrument.background.*", "instrument.profile.u",
        "instrument.profile.v", "instrument.profile.w"))
    r.instrument.profile.w.value = 6e-3
    res = r.suggest(data)
    absorbed = {p.path: p for p in res.non_separable}
    assert "phases.0.gauss_size" in absorbed
    assert absorbed["phases.0.gauss_size"].absorption > 0.95
    assert "phases.0.gauss_size" not in _member_paths(res)


def test_a_floored_width_is_scored_where_it_sits(truth):
    """An X error that leaves the peaks too *narrow* must surface lor_size,
    which sits on its floor of 0, scored at 0 from its physical column and
    reported unseeded (WP-1938).  Until then the probe lifted it to 1e-3
    first, and on BT-1 and Si 640c that seed put widths at the top that
    stayed on their floor when freed.  Its step points into its box, so the
    floor costs it nothing (WP-1998), and the exact-identity pair (instrument
    X vs phase lor_size — both Lorentzian FWHM/cosθ) comes back as one
    unresolved group."""
    r, data = _refinement(truth)
    r.instrument.profile.x.value = 3e-3
    res = r.suggest(data)
    top = res.groups[0]
    assert {m.path for m in top.members} == {
        "instrument.profile.x", "phases.0.lor_size"}
    lor = next(m for m in top.members if m.path == "phases.0.lor_size")
    assert not lor.seeded and lor.seed_value is None
    assert lor.gain == lor.gain_unbounded
    assert not top.resolved  # the identity pair — never a fake winner


def test_a_floored_width_facing_its_floor_leaves_its_twin_alone(truth):
    """The same X error the other way: the peaks are too *broad*, lor_size on
    its floor could only narrow them by going negative, so the identity pair
    has one member that can move.  lor_size scores 0 and is listed in
    ``bound_limited``; X is the resolved leader (WP-1998)."""
    r, data = _refinement(truth)
    r.instrument.profile.x.value = 9e-3
    res = r.suggest(data)
    best = res.best_or_none()
    assert best is not None and best.path == "instrument.profile.x"
    lor = next(pc for pc in res.bound_limited if pc.path == "phases.0.lor_size")
    assert lor.gain == 0.0 and lor.gradient > 0.0
    # its unbounded leverage is its twin's: the identity the tie was
    assert lor.gain_unbounded == pytest.approx(res.groups[0].gain, rel=1e-6)
    assert "held back by a bound" in res.summary


def test_the_box_is_the_stages_own_cap_included(truth, monkeypatch):
    """A sample strain already on its cap is scored inside the cap a stage
    would arm, not inside the stored ±inf (WP-1998): ``suggest`` freezes the
    stage's per-stage bounds where ``run_least_squares`` does, so a term the
    stage would hold at its cap is never scored as if it could widen."""
    import rietx.strategy.suggest as suggest_mod
    from rietx.params.vector import strain_cap

    seen = {}
    real = suggest_mod.build_suggestion

    def spy(jac, resid, free, candidates, **kw):
        seen.update({c.path: c for c in candidates})
        return real(jac, resid, free, candidates, **kw)

    monkeypatch.setattr(suggest_mod, "build_suggestion", spy)
    r, data = _refinement(truth)
    cap = strain_cap(min(data.two_theta), max(data.two_theta))
    r.structure.phases[0].lor_strain.value = cap
    r.suggest(data)
    c = seen["phases.0.lor_strain"]
    assert c.value == cap and c.hi == pytest.approx(cap, rel=1e-12)
    # a term inside the cap is not armed, so its box stays the stored one
    r.structure.phases[0].lor_strain.value = 0.5 * cap
    r.suggest(data)
    assert seen["phases.0.lor_strain"].hi == np.inf


def test_suggest_is_read_only(truth, monkeypatch):
    """No history node, no model/value/vary/result mutation, no leaked seed."""
    from rietx.params.vector import ParameterTable
    from rietx.schemas.instrument import RoughnessSuortti

    r, data = _refinement(truth)
    r.instrument.profile.x.value = 9e-3
    # a Suortti block on its floor is scored from its seed, so it forces the
    # seeded second build (a width on its floor no longer does, WP-1938)
    r.instrument.geometry.surface_roughness = RoughnessSuortti()
    lifted: list[str] = []
    seed_floored = ParameterTable.seed_floored

    def spy(self, paths, value):
        out = seed_floored(self, paths, value)
        lifted.extend(out)
        return out

    monkeypatch.setattr(ParameterTable, "seed_floored", spy)
    before_vals = {row.path: row.value for row in r.parameters()}
    before_vary = {row.path: row.vary for row in r.parameters()}
    free_before = list(r._free_paths)
    r.suggest(data)
    assert lifted == ["instrument.geometry.surface_roughness.b"]
    assert r.history is None and r.result_ is None and r._model is None
    assert list(r._free_paths) == free_before
    assert {row.path: row.value for row in r.parameters()} == before_vals
    assert {row.path: row.vary for row in r.parameters()} == before_vary
    # the seed went into probe copies, never into the working models
    assert r.instrument.geometry.surface_roughness.b.value == 0.0
    assert r.structure.phases[0].lor_size.value == 0.0


def test_lebail_mode_fixed_paths_never_enumerate(truth):
    """In Le Bail mode no .atoms./.scale path is a candidate, and everything
    refinable-but-held was either scored or skipped.  An emission line's
    weight is a candidate since WP-2002 lifted its force-fix (2026-10-20).  It starts
    at 0.4, the truth being 0.5: at the truth it was offered too until #1552, on a
    gain that was the extraction's bias."""
    r, data = _refinement(truth, free=("instrument.background.*",))
    at_truth = r.suggest(data, mode="lebail")
    assert "instrument.source.lines.1.weight" not in _member_paths(at_truth)
    r.instrument.source.lines[1].weight.value = 0.4
    res = r.suggest(data, mode="lebail")
    reported = (_member_paths(res) + [p.path for p in res.non_separable]
                + res.skipped)
    assert reported and not any(
        ".atoms." in p or p.endswith(".scale") for p in reported)
    assert "instrument.source.lines.1.weight" in reported
    held = [row for row in r.parameters(mode="lebail")
            if row.refinable and not row.vary]
    assert res.n_evaluated + len(res.skipped) == len(held)


def test_pawley_floor_seed_that_changes_the_overlap_groups_still_suggests(monkeypatch):
    """#244: in Pawley mode a floored candidate is probed from its seed, and
    the seed can change which reflections count as overlapped, so the seeded
    build's equal-split restraint block has a different row count from the
    current state's.  The rows exist only at a nonzero overlap weight (0 by
    default since WP-2062), so the test sets it to 1.  The seeded column is carried block by block; before,
    a whole-column copy died in a numpy broadcast, and ``summary()`` — the
    path #244 was reported through — died with it.

    #244 was a seeded width.  Since WP-1938 a width on its floor is scored
    where it sits, so the seeded family here is an all-zero Stephens block,
    whose isotropic seed broadens every peak as a width seed did.

    Made-up pseudo-tetragonal monoclinic cell (a ≈ b, so many reflection
    pairs sit at the overlap threshold) under a narrow synchrotron-like
    profile.  The specimen carries a Lorentzian size width the model does
    not, so a Pawley fit freeing only the background leaves the sample
    widths on their floor with real leverage for ``suggest()`` to report.
    """
    import rietx.model.forward as forward
    from rietx.model.forward import compile_model
    from rietx.model.rows import block
    from rietx.params.vector import ParameterTable
    from rietx.schemas.structure import StephensStrain, lebail_scaffold
    from rietx.strategy.staged import RefinementPlan, Stage

    monkeypatch.setattr(forward, "PAWLEY_OVERLAP_LAMBDA", 1.0)
    ins = rx.Instrument.debye_scherrer(wavelength=0.4139)
    ins.profile.w.value = 2.0e-6
    ins.profile.x.value = 1.0e-3
    tt = np.arange(10.0, 13.0, 0.002)
    grid = rx.PatternData(two_theta=tt.tolist(), intensity=[0.0] * len(tt))
    cell = (5.310, 5.327, 9.20, 90.0, 90.0, 90.0)
    widths = ("lor_size", "lor_strain", "gauss_size", "gauss_strain")

    def start():
        s = lebail_scaffold("P 1 21/c 1", cell)
        s.phases[0].microstrain = StephensStrain()     # all zero: S ≡ 0
        return s

    def restraint_rows(structure):
        model = compile_model(structure, ins, grid, mode="pawley")
        model.build_pawley_restraint()
        return block(model, "pawley_restraint").n

    # the precondition, or the test proves nothing: the seed suggest() puts
    # on the all-zero block moves the restraint block
    seeded = start()
    seeded.phases[0].microstrain = StephensStrain.isotropic(
        STRAIN_SEED_PPM, seeded.phases[0].cell)
    assert restraint_rows(start()) != restraint_rows(seeded)

    specimen = lebail_scaffold("P 1 21/c 1", cell)
    specimen.phases[0].lor_size.value = 5e-3
    table = ParameterTable(specimen, ins)
    y = compile_model(specimen, ins, grid, mode="rietveld").evaluate(
        table.decode(table.x0()))
    y = 1e4 * y / y.max() + 100.0
    counts = np.random.default_rng(3).poisson(y).astype(float)
    data = rx.PatternData(two_theta=tt.tolist(), intensity=counts.tolist())

    r = rx.Refinement(start(), ins)
    r.set_vary(["*"], None)
    r.fit(data, mode="pawley", plan=RefinementPlan(
        stages=[Stage(name="background", turn_on=["instrument.background.*"])]))
    assert all(getattr(r.structure.phases[0], n).value == 0.0 for n in widths)
    assert not any(r.structure.phases[0].microstrain.values())

    # a seeded column reaches the result, not only the return: the probe on
    # the fitted channels reports the block's
    # DOFs probed from the seed, and the planted width probed where it sits
    m = r._model
    res = r.suggest(rx.PatternData(two_theta=m.tt.tolist(),
                                   intensity=m.y_obs.tolist(),
                                   sigma=m.sigma.tolist()))
    reported = {c.path: c for g in res.groups for c in g.members}
    reported.update({c.path: c for c in res.non_separable})
    dofs = [c for p, c in reported.items() if ".microstrain.dof." in p]
    assert dofs and all(c.seeded and c.seed_value is not None for c in dofs)
    lor = reported["phases.0.lor_size"]
    assert not lor.seeded and lor.seed_value is None
    # on this fixture's 3° window a width is a 1/cosθ or tanθ column,
    # near-collinear with the Lorentzian X and Y terms, and that is the group
    # it scores in (the block locks lor_strain)
    (group,) = [g for g in res.groups
                if "phases.0.lor_size" in {m.path for m in g.members}]
    assert {m.path for m in group.members} == {
        "instrument.profile.x", "instrument.profile.y", "phases.0.lor_size"}


# ----------------------------------------------------------------------
# ΔBIC (WP-1305 b).  The gain ranks; ΔBIC says whether the ranking's winner
# pays for the parameter it costs — the two are different questions and the
# ramp agent had to answer the second by hand, with two refits per candidate.
# ----------------------------------------------------------------------
def test_delta_bic_is_schwarzs_form_at_the_gauss_newton_chi2():
    """Recomputed here rather than re-called: this pins both the *form*
    (Schwarz 1978, as ``report.layer2.delta_bic`` writes it) and the arguments
    the group feeds it — N the probe residual's length, k the member count,
    χ²_full the current SSR minus the predicted gain."""
    import math

    jac, r = _planted(signal=30.0)
    res = _build(jac, r, [0, 1, 2], [(f"c{i}", 3 + i, {}) for i in range(4)])
    ssr, n = float(r @ r), len(r)
    assert res.groups
    for g in res.groups:
        expected = (n * math.log(ssr / (ssr - g.gain))
                    - len(g.members) * math.log(n))
        assert g.delta_bic == pytest.approx(expected, rel=1e-12)


def test_delta_bic_refuses_a_tie_that_clears_the_noise_floor():
    """The floor and ΔBIC disagree, and the disagreement is the point.

    The floor is the 3σ point of χ²₁ whatever the pattern; BIC charges
    ``k·ln N``, which at 100 000 rows is 11.5 per parameter.  So a two-member
    tie can carry a gain the floor admits (16 against 9) and still cost more
    than it buys (−7 in ΔBIC), and the summary has to say so rather than
    ranking it as the next thing to free.

    The gain is *planted*, not drawn: the noise is projected off the span of
    the free block and the candidate before the signal is added, so the gain
    is exactly the squared amplitude and neither margin depends on the seed
    (drawn, it ran 10.7 to 32.5 across four seeds at one amplitude)."""
    rng = np.random.default_rng(53)
    m = 100_000
    jac = rng.standard_normal((m, 5))
    jac[:, 4] = jac[:, 3] + 1e-4 * rng.standard_normal(m)      # an honest tie
    q, _ = np.linalg.qr(jac[:, :4])
    r = rng.standard_normal(m)
    r -= q @ (q.T @ r)                     # ⟂ the free block and candidate a
    unit = jac[:, 3] - q[:, :3] @ (q[:, :3].T @ jac[:, 3])
    r += 4.0 * unit / np.linalg.norm(unit)                     # gain ≡ 16.0
    res = _build(jac, r, [0, 1, 2], [("a", 3, {}), ("b", 4, {})])
    top = res.groups[0]
    assert not top.resolved
    assert top.gain == pytest.approx(16.0, rel=0.05)
    assert top.gain > res.noise_floor
    assert top.delta_bic == pytest.approx(-7.0, abs=0.5)
    assert "ΔBIC refuses it" in res.summary


_FREE = ("phases.*.scale", "instrument.background.*")


def _measured_delta_bic(restricted, full) -> float:
    """What the agent measured by hand: two nested refits, one ΔBIC.

    ``report.compare_freed`` since WP-1417, which charges N_eff from the
    **restricted** fit's ``esd_inflation`` as ``suggest`` charges its
    prediction: it measures f on the restricted state's residual, so that is
    the fit whose f makes the two comparable.
    """
    from rietx.report import compare_freed

    return compare_freed(restricted, full).delta_bic


def _fitted(truth, free, **edits):
    """Refine ``free`` in one stage from the truth state, edited by ``edits``."""
    r, data = _refinement(truth, free=free)
    for attr, value in edits.items():
        getattr(r.instrument.profile, attr).value = value
    return r, r.run_stage(data, rx.Stage("stage", list(free))), data


def test_predicted_delta_bic_agrees_with_a_full_refit_when_it_admits(truth):
    """A W error: the prediction admits freeing W, and so does the refit.

    The comparison is made where an agent would make it — at the *converged*
    restricted state, since the score is a local statistic — and the two
    numbers are computed the same way from the same nested pair, both charged
    at N_eff from the restricted fit's ``esd_inflation``, so their signs are
    directly comparable."""
    r, _, data = _fitted(truth, _FREE, w=6e-3)
    res = r.suggest(data)
    top = res.groups[0]
    assert top.resolved and top.members[0].path == "instrument.profile.w"
    assert top.delta_bic > 0.0

    full, _, _ = _fitted(truth, (*_FREE, "instrument.profile.w"), w=6e-3)
    assert _measured_delta_bic(r, full) > 0.0


def test_predicted_and_refit_agree_that_an_inert_parameter_is_refused(truth):
    """The other direction, and the ramp's own case: at a converged fit of a
    pattern with no specimen displacement, ``sample_displacement`` is not
    worth its parameter.  The prediction says so by never listing it; a full
    refit says so with a negative ΔBIC, charged as the prediction is, at N_eff
    from the restricted fit's ``esd_inflation``.  (The agent measured exactly
    this at 25 °C, at raw N, and quoted it in the other sign convention, +6.7
    to refuse.)"""
    path = "instrument.geometry.sample_displacement"
    r, _, data = _fitted(truth, _FREE)
    res = r.suggest(data)
    assert path not in _member_paths(res)

    full, _, _ = _fitted(truth, (*_FREE, path))
    assert _measured_delta_bic(r, full) < 0.0


def test_include_glob_limits_enumeration(truth):
    r, data = _refinement(truth)
    r.instrument.zero_shift.value = 0.02
    res = r.suggest(data, include="instrument.geometry.*")
    reported = (_member_paths(res) + [p.path for p in res.non_separable]
                + res.skipped)
    assert reported and all(p.startswith("instrument.geometry.") for p in reported)


def test_injected_states_render_for_inspection(truth):
    """obs/calc/diff PNGs of every planted state to tests/output/ (gitignored),
    full range + a low-angle zoom — a summary number hides locally-bad fits."""
    from pathlib import Path

    from rietx.viz.plots import plot_result

    out = Path(__file__).parent / "output"
    out.mkdir(exist_ok=True)
    structure, ins, data = truth

    def injected(**edits):
        instrument = ins.model_copy(deep=True)
        for attr, value in edits.items():
            if attr == "zero_shift":
                instrument.zero_shift.value = value
            else:
                getattr(instrument.profile, attr).value = value
        return instrument

    cases = {
        "suggest_truth": ins,
        "suggest_zero_shift": injected(zero_shift=0.02),
        "suggest_w_error": injected(w=6e-3),
        "suggest_x_error": injected(x=9e-3),
    }
    for name, instrument in cases.items():
        result, _, _ = _result_for(structure, instrument, data)
        plot_result(result, path=str(out / f"{name}.png"))
        plot_result(result, path=str(out / f"{name}_zoom.png"),
                    two_theta_limits=(18.0, 45.0))
        assert (out / f"{name}.png").exists()
