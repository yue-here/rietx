"""WP-1418 M-8, K1b: ``search_kvector``, its ranking under Boole's bound, and its warnings.

The family is K1a's (``test_indexing_kvector.py``): synthetic Pnma (5.74 × 7.70 ×
5.54 Å, LaMnO₃-like), CW neutrons at λ 2.41 Å over 10-140°, a 0.12° radius and a
nuclear FWHM of 0.30°.  The fast tests search the 1/8 or 1/16 grid; the 1/64 tests
are marked slow, but for the thirds the 1/64 grid does not hold.  The validation arms (H1-H7, re-measured under the bound for the
K1b rework) are measured outside the suite and quoted in the WP handover; what is
pinned here is the composition, the windows, the crowding row and the held pick.

Interpretation, written before the runs:

* The result carries no ``k`` and no ``best``, and ``best_or_none()`` is
  ``None`` on every call with ``"position_only"`` in ``withheld``.  A planted
  k with ten clean peaks still ranks first, clears ``alpha`` and fires only
  ``K_SEARCH_UNCONFIRMED``; four random peaks clear nothing and
  ``K_SEARCH_AT_CHANCE`` fires.  Exactly one of those two or
  ``K_SEARCH_NO_PEAKS_KEPT`` names every ``None``; with no peak kept (a k = 0
  residue, all on the nuclear lines) the search returns before scoring.
* Every row's adjusted p is Boole's arithmetic on its own P, and a row clears
  exactly when its score reaches the bound's threshold.
* The windows sort out exactly the peaks strictly inside them, and the same
  windows reach the scorer, so ``score_kgrid`` never refuses a peak.
* The crowding p is the one-sided KS p against the exact allowed-range
  distribution; a coarse sampled distribution (the form it was designed in) agrees with it.
* The likeliest misuse (Rule 4): the residue of a profile misfit, picked with
  main's ``residual_peak_indices`` and searched, can rank a false k first and
  clear alpha (a width-misfit list at 5 000 counts and an asymmetry-misfit
  list at 20 000, on the 1/16 grid); it reads ``None`` with its reason, the
  crowding warning and an adjusted p on every row.  A clean planted list is
  ``None`` for the position-only reason alone, so ``None`` is not "no k".
"""

from __future__ import annotations

import json
from fractions import Fraction as F

import numpy as np
import pytest
from pydantic import ValidationError
from scipy.stats import ksone

from rietx.crystallography.satellites import lattice_two_theta, satellite_d_spacings
from rietx.indexing import ksearch
from rietx.indexing.engines import Budget
from rietx.indexing.fom import RESOLUTION_FWHM
from rietx.indexing.ksearch import KSearchResult, search_kvector
from rietx.indexing.kvector import (
    KGridRow,
    KParent,
    KPeaks,
    kgrid_bound,
    kgrid_positions,
    kgrid_strata,
    kvector_equivalents,
    score_kgrid,
)
from rietx.schemas.common import Base

CELL = (5.74, 7.70, 5.54, 90.0, 90.0, 90.0)
LAMBDA = 2.41
RADIUS = 0.12
FWHM = 0.30
PNMA = KParent("P n m a", CELL, LAMBDA, 10.0, 140.0)
K_LINE16 = (F(0), F(5, 16), F(0))
K_LINE64 = (F(0), F(18, 64), F(0))


def _two_theta(d):
    return np.degrees(2.0 * np.arcsin(LAMBDA / (2.0 * np.asarray(d))))


def _nuclear(parent):
    return lattice_two_theta(parent.group, parent.cell, parent.wavelength,
                             parent.two_theta_max, parent.two_theta_min)


def _satellites(parent, k):
    d = satellite_d_spacings(parent.space_group, parent.cell, parent.wavelength,
                             parent.two_theta_max, [k], parent.two_theta_min)[0]
    tt = np.unique(_two_theta(d))
    return tt[(tt >= parent.two_theta_min) & (tt <= parent.two_theta_max)]


def _planted(parent, k, n, seed, *, sigma=0.02, off=FWHM):
    """The n lowest-angle satellites of k more than ``off`` from every nuclear
    line (one FWHM by default, so the window sort keeps them), with noise."""
    rng = np.random.default_rng(seed)
    tt = _satellites(parent, k)
    nuc = _nuclear(parent)
    keep = tt[np.min(np.abs(tt[:, None] - nuc[None, :]), axis=1) > off + 4 * sigma][:n]
    return np.sort(keep + rng.normal(0.0, sigma, len(keep)))


def _random_off_nuclear(parent, n, seed, *, off=FWHM):
    rng = np.random.default_rng(seed)
    nuc = _nuclear(parent)
    out = []
    while len(out) < n:
        x = rng.uniform(parent.two_theta_min, parent.two_theta_max)
        if np.min(np.abs(nuc - x)) > off:
            out.append(x)
    return np.sort(out)


def _codes(res):
    return {d.code for d in res.diagnostics}


@pytest.fixture(scope="module")
def grid16():
    return kgrid_positions(PNMA, kgrid_strata("P n m a", denominator=16))


@pytest.fixture(scope="module")
def planted16(grid16):
    return search_kvector(_planted(PNMA, K_LINE16, 10, 0), PNMA, RADIUS, strata=grid16,
                          nuclear_fwhm=FWHM, budget="full")


@pytest.fixture(scope="module")
def random16(grid16):
    return search_kvector(_random_off_nuclear(PNMA, 4, 0), PNMA, RADIUS, strata=grid16,
                          nuclear_fwhm=FWHM, budget="full")


# ============================================================ no singleton

def test_the_result_names_no_k_and_no_best(planted16):
    for name in ("k", "best", "top", "cell"):
        assert not hasattr(planted16, name), name
    assert not hasattr(KSearchResult, "k")
    assert "k = (0, 5/16, 0)" in repr(planted16)
    assert "best_or_none: None (position_only)" in repr(planted16)


def test_a_planted_k_ranks_first_and_clears_but_is_not_picked(planted16, random16):
    """The held pick: ``None`` for the position-only reason alone, never "no k"."""
    top = planted16.rows[0]
    assert ksearch._steps_apart("P n m a", top.equivalents, K_LINE16, 16) == 0
    assert planted16.p_adjusted[0] < planted16.alpha == 0.01
    assert planted16.n_cleared >= 1 and planted16.margin > 0
    assert planted16.best_or_none() is None
    assert planted16.withheld == ("position_only",)
    assert "confirmed by refinement" in planted16.withheld_reasons[0]
    assert not _codes(planted16) & {"K_SEARCH_AT_CHANCE", "K_SEARCH_FEW_PEAKS",
                                    "K_SEARCH_CUT", "K_SEARCH_CROWDED"}
    # four random peaks: rows kept as hypotheses, nothing clears, the warning says so
    assert random16.rows and random16.n_cleared == 0 and random16.best_or_none() is None
    assert "K_SEARCH_AT_CHANCE" in _codes(random16)
    at_chance = next(d for d in random16.diagnostics if d.code == "K_SEARCH_AT_CHANCE")
    assert at_chance.level == "warning" and at_chance.suggestion
    assert at_chance.value == pytest.approx(random16.margin)
    assert "Boole's bound" in at_chance.message


def test_no_pick_path_opens_when_nothing_is_withheld(planted16):
    """``best_or_none`` is ``None`` whatever ``withheld`` holds: emptying the
    field opens no pick, since no ruling names a rule to pick by (issue #795)."""
    assert planted16.model_copy(update={"withheld": ()}).best_or_none() is None
    assert planted16.model_copy(update={"withheld": ("search_cut",)}).best_or_none() is None


def test_the_result_is_a_schema_and_round_trips_through_json(planted16, random16):
    """Decision 3 of #795 (ruled 2026-12-10): a client passes the answer on through
    model_dump(mode="json"), as with IndexingResult, and it loads back equal."""
    for result in (planted16, random16):
        assert isinstance(result, Base)
        dump = result.model_dump(mode="json")
        assert json.loads(json.dumps(dump)) == dump
        assert dump["rows"][0]["k"] == [str(c) for c in result.rows[0].k]
        assert KSearchResult.model_validate(dump) == result
        with pytest.raises(ValidationError):
            result.withheld = ()  # frozen, as the dataclass was


# ============================================================ the bound

def test_each_adjusted_p_is_booles_arithmetic_on_its_own_p(planted16, grid16):
    res = planted16
    pk = res.peaks
    grid = score_kgrid(pk, PNMA, grid16, radius=RADIUS, band_deg=5.0, exclude=res.exclude)
    bound = kgrid_bound(grid, alpha=0.01, weighting="flat")
    assert (res.bound.n_total, res.bound.thresholds) == (bound.n_total, bound.thresholds)
    assert res.weighting == "flat" and len(res.p_adjusted) == len(res.rows)
    n = bound.n_total
    for row, p in zip(res.rows, res.p_adjusted):
        assert p == pytest.approx(min(1.0, row.p_value * n), rel=1e-12)
        assert (p <= res.alpha) == (row.score >= res.threshold(row) - 1e-12)
    assert res.n_cleared == sum(r.score >= res.threshold(r) for r in res.rows)


def test_rows_are_ranked_by_adjusted_p_then_score_and_ties_keep_the_strata_order(planted16):
    keys = [(p, -r.score) for r, p in zip(planted16.rows, planted16.p_adjusted)]
    assert keys == sorted(keys)
    order = {name: i for i, name in enumerate(planted16.strata_searched)}
    for (a, pa), (b, pb) in zip(zip(planted16.rows, planted16.p_adjusted),
                                zip(planted16.rows[1:], planted16.p_adjusted[1:])):
        if pa == pb and a.score == b.score:
            assert order[a.stratum] <= order[b.stratum]
    assert len(planted16.rows) == sum(
        s.n_points for s in kgrid_strata("P n m a", denominator=16))


def test_stratum_weighting_and_alpha_are_the_callers(grid16):
    pk = _planted(PNMA, K_LINE16, 8, 2)
    res = search_kvector(pk, PNMA, RADIUS, strata=grid16, nuclear_fwhm=FWHM,
                         weighting="stratum", alpha=0.001)
    assert res.weighting == "stratum" and res.alpha == 0.001
    s = len(res.bound.strata)
    n = dict(zip(res.bound.strata, res.bound.n_scored))
    for row, p in zip(res.rows, res.p_adjusted):
        assert p == pytest.approx(min(1.0, row.p_value * s * n[row.stratum]), rel=1e-12)
    for bad in (0.0, 1.0, -0.1):
        with pytest.raises(ValueError, match="alpha"):
            search_kvector(pk, PNMA, RADIUS, strata=grid16, alpha=bad)
    with pytest.raises(ValueError, match="weighting"):
        search_kvector(pk, PNMA, RADIUS, strata=grid16, weighting="even")
    # numpy's reshape error named nothing; score_kgrid names the argument
    with pytest.raises(ValueError, match=r"^exclude must be \(centre, half_width\) pairs"):
        search_kvector(pk, PNMA, RADIUS, strata=grid16, exclude=[(30.0, 0.3, 1.0)])


# ============================================================ the windows

def test_the_windows_are_one_local_fwhm_and_sort_the_peaks_off(grid16):
    nuc = _nuclear(PNMA)
    clean = _planted(PNMA, K_LINE16, 8, 3)
    inside = np.array([nuc[5] + 0.5 * FWHM, nuc[40] - 0.9 * FWHM])   # within one FWHM
    pk = np.sort(np.concatenate([clean, inside]))
    res = search_kvector(pk, PNMA, RADIUS, strata=grid16, nuclear_fwhm=FWHM)
    assert res.exclude_source == "nuclear_fwhm"
    assert res.exclude == tuple((float(c), RESOLUTION_FWHM * FWHM) for c in nuc)
    dropped = [float(pk[i]) for i in res.sorted_out]
    assert sorted(dropped) == pytest.approx(sorted(inside))
    assert [float(pk[i]) for i in res.kept] == list(res.peaks.two_theta)
    assert len(res.peaks) == len(clean)
    assert all(d >= 1.0 for d in res.peak_distance_fwhm)
    assert "sorted out (2 here)" in res.coverage and "few grid steps from Γ" in res.coverage
    # a width per line: a function of 2θ sets each window
    caglioti = lambda tt: 0.2 + 0.002 * np.asarray(tt)  # noqa: E731
    res = search_kvector(clean, PNMA, RADIUS, strata=grid16, nuclear_fwhm=caglioti)
    assert [w for _, w in res.exclude] == pytest.approx(list(caglioti(nuc)))


def test_without_a_nuclear_width_the_census_or_the_radius_sets_the_windows(grid16):
    pos = tuple(_planted(PNMA, K_LINE16, 6, 5))
    census = search_kvector(KPeaks(two_theta=pos, fwhm=(0.25,) * len(pos)), PNMA,
                            strata=grid16)
    assert census.radius_source == census.exclude_source == "residual census"
    assert [w for _, w in census.exclude] == pytest.approx([0.25] * len(census.exclude))
    assert census.peak_distance_fwhm is not None and census.crowding.n_near is not None
    bare = search_kvector(pos, PNMA, RADIUS, strata=grid16)
    assert bare.exclude_source == "radius"
    assert {w for _, w in bare.exclude} == {RADIUS}
    assert bare.peak_distance_fwhm is None and bare.crowding.n_near is None
    assert "± the match radius" in bare.coverage
    own = search_kvector(pos, PNMA, RADIUS, strata=grid16, exclude=[(30.0, 0.5)])
    assert own.exclude_source == "caller" and own.exclude == ((30.0, 0.5),)
    none = search_kvector(pos, PNMA, RADIUS, strata=grid16, exclude=())
    assert none.exclude == () and none.crowding is None and none.sorted_out == ()


def test_the_radius_says_where_it_came_from():
    pos = tuple(_planted(PNMA, K_LINE16, 6, 5))
    strata = kgrid_strata("P n m a", denominator=4)
    assert search_kvector(pos, PNMA, 0.1, strata=strata).radius_source == "caller"
    broad = KPeaks(two_theta=pos, fwhm=(0.48,) * len(pos))
    res = search_kvector(broad, PNMA, nuclear_fwhm=0.30, strata=strata)
    # the k-search's own factor, 0.25, not the report's validity radius, 0.4
    assert res.radius_source == "residual census" and res.radius == pytest.approx(0.12)
    sharp = KPeaks(two_theta=pos, fwhm=(0.10,) * len(pos))
    res = search_kvector(sharp, PNMA, nuclear_fwhm=0.30, strata=strata)
    assert res.radius_source == "nuclear lines" and res.radius == pytest.approx(0.075)
    with pytest.raises(ValueError, match="no width"):
        search_kvector(pos, PNMA, strata=strata)
    with pytest.raises(ValueError, match="positive"):
        search_kvector(pos, PNMA, -0.1, strata=strata)
    with pytest.raises(TypeError, match="cannot say which line"):
        search_kvector(pos, PNMA, nuclear_fwhm=[0.2, 0.3, 0.4], strata=strata)


# ============================================================ the crowding row

def _sampled_crowding_p(pk, centres, half, lo, hi, step=0.0005):
    """The sampled form it was designed in, written out independently: the null distance distribution
    sampled on a fine 2θ grid, then the one-sided KS p from ``ksone``."""
    xx = np.arange(lo, hi, step)
    dd = np.min(np.abs(xx[:, None] - centres[None, :]) / half[None, :], axis=1)
    dnull = np.sort(dd[dd >= 1.0])
    d = np.min(np.abs(np.asarray(pk)[:, None] - centres[None, :]) / half[None, :], axis=1)
    u = np.sort(np.searchsorted(dnull, d, side="right") / len(dnull))
    n = len(u)
    dplus = np.max(np.arange(1, n + 1) / n - u)
    return float(ksone.sf(dplus, n)) if dplus > 0 else 1.0


def test_the_crowding_p_is_the_exact_form_of_the_sampled_one(grid16):
    nuc = _nuclear(PNMA)
    rng = np.random.default_rng(11)
    near = np.sort(nuc[rng.choice(len(nuc), 30, replace=False)]
                   + rng.choice([-1, 1], 30) * FWHM * rng.uniform(1.05, 1.6, 30))
    near = near[(near > 10.0) & (near < 140.0)]
    for pk in (near, _planted(PNMA, K_LINE16, 10, 0)):
        res = search_kvector(pk, PNMA, RADIUS, strata=grid16, nuclear_fwhm=FWHM)
        assert len(res.peaks) >= 10
        half = np.array([w for _, w in res.exclude])
        ref = _sampled_crowding_p(res.peaks.two_theta, nuc, half, 10.0, 140.0)
        assert np.log10(res.crowding.p_value) == pytest.approx(np.log10(ref), abs=0.01)
        assert res.crowding.n_peaks == len(res.peaks)
    crowded = search_kvector(near, PNMA, RADIUS, strata=grid16, nuclear_fwhm=FWHM)
    assert crowded.crowding.p_value < 0.01 and "K_SEARCH_CROWDED" in _codes(crowded)
    warn = next(d for d in crowded.diagnostics if d.code == "K_SEARCH_CROWDED")
    assert warn.level == "warning" and "few grid steps from Γ" in warn.message
    assert warn.value == crowded.crowding.p_value


# ============================================================ the budget

class _FlipAfter:
    """A cancel token that turns true on its (n+1)-th reading."""

    def __init__(self, n):
        self.n = n

    def __bool__(self):
        self.n -= 1
        return self.n < 0


def test_a_cut_search_abstains_with_its_own_reason_and_a_caller_restriction_does_not():
    strata = kgrid_strata("P n m a", denominator=8)
    names = tuple(s.name for s in strata)
    pk = _planted(PNMA, (F(0), F(3, 8), F(0)), 6, 6)
    cut = search_kvector(pk, PNMA, RADIUS, budget=Budget(3600.0, cancel=_FlipAfter(3)),
                         strata=strata, nuclear_fwhm=FWHM)
    assert cut.preset == "custom" and cut.budget_expired
    assert cut.strata_searched == names[:3] and cut.strata_left == names[3:]
    assert {r.stratum for r in cut.rows} <= set(names[:3])
    assert cut.withheld == ("position_only", "search_cut") and cut.best_or_none() is None
    assert "K_SEARCH_CUT" in _codes(cut)
    warn = next(d for d in cut.diagnostics if d.code == "K_SEARCH_CUT")
    assert warn.level == "warning" and 'budget="full"' in warn.suggestion
    assert names[3] in warn.message
    # the bound covers exactly the k scored
    assert cut.bound.n_total == len(cut.rows)
    restricted = search_kvector(pk, PNMA, RADIUS, budget="full", strata=strata[:3],
                                nuclear_fwhm=FWHM)
    assert restricted.withheld == ("position_only",) and "K_SEARCH_CUT" not in _codes(restricted)
    assert [(r.k, r.score) for r in restricted.rows] == [(r.k, r.score) for r in cut.rows]
    full = search_kvector(pk, PNMA, RADIUS, budget="full", strata=strata, nuclear_fwhm=FWHM)
    assert full.preset == "full" and full.strata_left == () and full.budget_seconds is None
    default = search_kvector(pk, PNMA, RADIUS, strata=strata, nuclear_fwhm=FWHM)
    assert default.preset == "count" and default.budget_k == ksearch.K_SEARCH_BUDGET_K
    assert default.budget_seconds is None and default.strata_left == ()
    quick = search_kvector(pk, PNMA, RADIUS, budget="quick", strata=strata, nuclear_fwhm=FWHM)
    assert quick.preset == "quick" and quick.budget_seconds == 120.0 and quick.budget_k is None
    with pytest.raises(ValueError, match="unknown budget"):
        search_kvector(pk, PNMA, RADIUS, budget="slow", strata=strata)
    with pytest.raises(ValueError, match="at least 1"):
        search_kvector(pk, PNMA, RADIUS, budget=0, strata=strata)
    with pytest.raises(TypeError, match="count of k"):
        search_kvector(pk, PNMA, RADIUS, budget=True, strata=strata)
    with pytest.raises(RuntimeError, match="nothing was"):
        search_kvector(pk, PNMA, RADIUS, budget=Budget(3600.0, cancel=_FlipAfter(0)),
                       strata=strata)


def test_a_budget_inside_a_stratum_is_passed_to_the_scorer(monkeypatch):
    """The cut lands inside a stratum (#1732's block read), and is carried."""
    from rietx.indexing import kvector
    monkeypatch.setattr(kvector, "_CHUNK", 7)
    strata = kgrid_strata("P n m a", denominator=8)
    big = max(strata, key=lambda s: s.n_points)
    before = sum(-(-s.n_points // 7) for s in strata[:[s.name for s in strata].index(big.name)])
    pk = _planted(PNMA, (F(0), F(3, 8), F(0)), 6, 6)
    cut = search_kvector(pk, PNMA, RADIUS, budget=Budget(3600.0, cancel=_FlipAfter(before + 2)),
                         strata=strata, nuclear_fwhm=FWHM)
    assert cut.strata_cut == ((big.name, 14, big.n_points),)
    assert "search_cut" in cut.withheld and "K_SEARCH_CUT" in _codes(cut)


class _LoadedClock:
    """A clock for the wall-clock budgets that runs 1000 s a read: a machine so
    loaded that any deadline has passed by its first read."""

    def __init__(self):
        self.t = 0.0

    def monotonic(self):
        self.t += 1000.0
        return self.t


def _answer(res):
    return ([(r.k, r.score) for r in res.rows], res.p_adjusted, res.strata_searched,
            res.strata_cut, res.strata_left, res.withheld, sorted(_codes(res)))


def test_one_input_searched_under_two_machine_loads_gives_one_answer(monkeypatch):
    """The default budget is a count of k, not a clock: the same input gives the
    same answer whatever the machine's load.  Under the 120 s wall clock it
    replaced, the loaded search expired before its first block and raised."""
    from rietx.indexing import engines, kvector
    strata = kgrid_strata("P n m a", denominator=8)
    pk = _planted(PNMA, (F(0), F(3, 8), F(0)), 6, 6)
    clock = engines.time
    idle = search_kvector(pk, PNMA, RADIUS, strata=strata, nuclear_fwhm=FWHM)
    monkeypatch.setattr(engines, "time", _LoadedClock())
    loaded = search_kvector(pk, PNMA, RADIUS, strata=strata, nuclear_fwhm=FWHM)
    assert _answer(loaded) == _answer(idle) and loaded.strata_left == () == loaded.strata_cut
    # a count that cuts cuts at the same k under either clock
    monkeypatch.setattr(kvector, "_CHUNK", 7)
    loaded_cut = search_kvector(pk, PNMA, RADIUS, budget=20, strata=strata, nuclear_fwhm=FWHM)
    monkeypatch.setattr(engines, "time", clock)
    idle_cut = search_kvector(pk, PNMA, RADIUS, budget=20, strata=strata, nuclear_fwhm=FWHM)
    assert _answer(loaded_cut) == _answer(idle_cut)
    # the count stops at the first block boundary with at least 20 k scored
    assert 20 <= len(idle_cut.rows) < 20 + 7 and idle_cut.budget_k == 20
    assert "search_cut" in idle_cut.withheld and "K_SEARCH_CUT" in _codes(idle_cut)


def test_the_default_count_is_the_largest_standard_grid():
    """``K_SEARCH_BUDGET_K`` is the largest 1/64 grid of the 230 space groups in
    their standard settings, so no default search of one is cut.  Enumerating
    all 230 takes minutes, so this holds the five F-centred orthorhombic groups'
    grid (the largest, Fddd here) equal to it and the next two classes below it
    (C2/c, 133 185; P-1, 131 075): a change to the grid's denominator or the
    strata enumeration that moves the largest grid fails here."""
    def size(group):
        return sum(s.n_points for s in kgrid_strata(
            group, denominator=ksearch.K_SEARCH_GRID_DENOMINATOR))
    assert size("F d d d") == ksearch.K_SEARCH_BUDGET_K
    assert size("C 1 2/c 1") < ksearch.K_SEARCH_BUDGET_K
    assert size("P -1") < ksearch.K_SEARCH_BUDGET_K
    # not every setting: a centred triclinic cell's grid is larger, as the
    # docstring says, and the default search of it is cut
    assert size("C -1") == 262_147 > ksearch.K_SEARCH_BUDGET_K


# ================================================================ few peaks

def test_few_peaks_fires_only_when_nothing_clears_and_the_top_matches_every_peak(grid16):
    pk = _planted(PNMA, K_LINE16, 10, 7)
    ten = search_kvector(pk, PNMA, RADIUS, strata=grid16, nuclear_fwhm=FWHM)
    assert ten.n_cleared and "K_SEARCH_FEW_PEAKS" not in _codes(ten)
    two = search_kvector(pk[:2], PNMA, RADIUS, strata=grid16, nuclear_fwhm=FWHM)
    assert two.rows[0].n_matched == 2 and two.n_cleared == 0
    assert {"K_SEARCH_AT_CHANCE", "K_SEARCH_FEW_PEAKS"} <= _codes(two)
    few = next(d for d in two.diagnostics if d.code == "K_SEARCH_FEW_PEAKS")
    assert few.level == "warning" and few.value == 2.0
    assert "not evidence" not in few.message and "no k" not in few.message
    assert "neither find such a k nor rule it out" in few.message
    # at chance with an unmatched peak: the top does not match every peak, so silent
    rand = search_kvector(_random_off_nuclear(PNMA, 6, 1), PNMA, RADIUS, strata=grid16,
                          nuclear_fwhm=FWHM)
    if rand.n_cleared == 0 and rand.rows[0].n_matched < len(rand.peaks):
        assert "K_SEARCH_AT_CHANCE" in _codes(rand) and "K_SEARCH_FEW_PEAKS" not in _codes(rand)


#: The three codes of which exactly one says why ``best_or_none()`` is ``None``.
_REASON_CODES = {"K_SEARCH_AT_CHANCE", "K_SEARCH_UNCONFIRMED", "K_SEARCH_NO_PEAKS_KEPT"}


HEXAGONAL = KParent("P -3 m 1", (3.6, 3.6, 5.8, 90.0, 90.0, 120.0), 2.41, 8.0, 130.0)


THIRD = (F(1, 3), F(1, 3), F(0))


def _planted_third(n, seed):
    """The n lowest satellites of :data:`THIRD` clear of the nuclear lines, each
    line once: equivalent satellites of the K point differ in the last bit, so
    ``_satellites`` keeps a different number of copies from one platform to the next."""
    tt = np.unique(np.round(_satellites(HEXAGONAL, THIRD), 6))
    nuc = _nuclear(HEXAGONAL)
    keep = tt[np.min(np.abs(tt[:, None] - nuc[None, :]), axis=1) > FWHM + 0.08][:n]
    return np.sort(keep + np.random.default_rng(seed).normal(0.0, 0.02, len(keep)))


@pytest.mark.parametrize("n, seed, code", [(10, 0, "K_SEARCH_AT_CHANCE"),
                                           (16, 1, "K_SEARCH_UNCONFIRMED")])
def test_a_k_with_thirds_is_off_the_default_grid_and_the_warning_names_the_search(n, seed, code):
    """Clean peaks of k = (1/3, 1/3, 0), the 120° order of a triangular lattice.
    On the 1/64 grid ten stay at chance (adjusted p 0.06) and sixteen lift a
    wrong k (8e-6), more peaks being no help; the search the warning names puts that k first, clears
    it with every peak matched, and then has nothing to add."""
    peaks = _planted_third(n, seed)
    default = search_kvector(peaks, HEXAGONAL, nuclear_fwhm=FWHM)
    assert default.rows[0].k != THIRD
    (d,) = [d for d in default.diagnostics if d.code in _REASON_CODES]
    assert d.code == code
    assert "(1/3, 1/3, 0)" in d.message
    assert 'kvector.kgrid_strata("P -3 m 1", denominator=48)' in d.suggestion

    named = search_kvector(peaks, HEXAGONAL, nuclear_fwhm=FWHM,
                           strata=kgrid_strata("P -3 m 1", denominator=48))
    assert named.rows[0].k == THIRD and named.rows[0].n_matched == n
    (d,) = [d for d in named.diagnostics if d.code in _REASON_CODES]
    assert d.code == "K_SEARCH_UNCONFIRMED"
    assert "third" not in d.message and "denominator" not in d.suggestion


def test_a_search_cut_before_its_thirds_does_not_claim_them():
    """Both grids asked for, the budget spent inside the first: what was scored
    holds no third, and the message goes by that and not by what was asked."""
    both = kgrid_strata("P -3 m 1", denominator=16) + kgrid_strata("P -3 m 1", denominator=48)
    peaks = _planted_third(10, 0)
    res = search_kvector(peaks, HEXAGONAL, nuclear_fwhm=FWHM, strata=both, budget=50)
    (d,) = [d for d in res.diagnostics if d.code in _REASON_CODES]
    assert "No k with a third" in d.message and "denominator" not in d.suggestion


def _no_scoring(*_a, **_k):
    raise AssertionError("score_kgrid ran on a search with no peak kept")


def test_no_peaks_ranks_nothing_and_says_so(monkeypatch):
    """No peak passed: the search returns before any scoring, with one reason code."""
    monkeypatch.setattr(ksearch, "score_kgrid", _no_scoring)
    strata = kgrid_strata("P n m a", denominator=4)
    res = search_kvector([], PNMA, RADIUS, strata=strata)
    assert res.best_or_none() is None and res.n_cleared == 0 and res.crowding is None
    assert res.rows == () and res.p_adjusted == () and res.margin is None
    assert _codes(res) == {"K_SEARCH_NO_PEAKS_KEPT"}
    assert res.withheld == ("no_peaks_kept",)
    assert "no peak" in res.withheld_reasons[0]


def test_a_k0_residue_sorts_out_every_peak_and_returns_before_scoring(monkeypatch):
    """k = 0 is not on the grid, and its magnetic intensity falls on the nuclear
    lines, so a k = 0 residue is sorted out whole by the windows.  The search
    returns at once (no grid scoring, which reached 7.8 GB on the 1/64 grid),
    with one reason code naming k = 0, and ``withheld`` and ``coverage`` say
    that nothing was scored."""
    monkeypatch.setattr(ksearch, "score_kgrid", _no_scoring)
    nuc = _nuclear(PNMA)
    rng = np.random.default_rng(4)
    k0 = np.sort(nuc[::5][:12] + rng.normal(0.0, 0.01, len(nuc[::5][:12])))
    res = search_kvector(k0, PNMA, RADIUS, nuclear_fwhm=FWHM)   # the default 1/64 grid
    assert res.kept == () and len(res.sorted_out) == len(k0) and len(res.peaks) == 0
    assert res.rows == () and res.p_adjusted == () and res.n_cleared == 0
    assert res.best_or_none() is None and res.withheld == ("no_peaks_kept",)
    assert res.crowding is None and res.peak_distance_fwhm == ()
    assert res.partners is None and res.partner_tie is None
    assert res.strata_searched == () and res.strata_left == () and res.strata_cut == ()
    assert res.bound.n_total == 0 and res.alpha == 0.01 and res.weighting == "flat"
    assert res.grid_step == pytest.approx(1 / 64) and res.exclude_source == "nuclear_fwhm"
    assert "No k was scored" in res.coverage and "k = 0 is not on the grid" in res.coverage
    assert _codes(res) == {"K_SEARCH_NO_PEAKS_KEPT"}
    warn = res.diagnostics[0]
    assert warn.level == "warning" and warn.value == float(len(k0))
    assert "k = 0" in warn.message and "best_or_none() returns None" in warn.message
    assert "k = 0" in warn.suggestion
    assert "no_peaks_kept" in repr(res)


def test_windows_that_cover_the_whole_range_leave_no_peak_and_do_not_raise(monkeypatch):
    """A large cell with broad lines: at 0.5° FWHM the windows of a 2780 Å³
    P2_1/c cell's 1408 lines leave no gap over 40-140°, so every peak is sorted
    out, and that is ``K_SEARCH_NO_PEAKS_KEPT``, not an error.  At 0.2° the same
    call always answered; a caller's own window over the range is the same case."""
    monkeypatch.setattr(ksearch, "score_kgrid", _no_scoring)
    big = KParent("P 1 21/c 1", (12.1, 14.3, 16.2, 90.0, 98.0, 90.0), LAMBDA, 40.0, 140.0)
    peaks = (55.3, 61.2, 77.7)
    whole = search_kvector(peaks, PNMA, RADIUS, exclude=[(75.0, 65.0)],
                           strata=kgrid_strata("P n m a", denominator=8))
    for res in (whole, *(search_kvector(peaks, big, nuclear_fwhm=fw,
                                        strata=kgrid_strata("P 1 21/c 1", denominator=8))
                         for fw in (0.2, 0.5))):
        assert _codes(res) == {"K_SEARCH_NO_PEAKS_KEPT"}
        assert res.sorted_out == (0, 1, 2) and res.rows == ()
        assert res.exclude and KSearchResult.model_validate_json(res.model_dump_json()) == res


def test_misuse_no_peak_kept_offers_no_row_to_take_and_names_k0(monkeypatch):
    """Rule 4, the misuse at zero peaks: reading ``None`` as "no order", or
    taking ``rows[0]`` as the k.  There is no row to take, and the one code
    names the readings positions cannot separate (k = 0, a long period near
    Γ, a profile misfit), so ``None`` does not read as "no k"."""
    monkeypatch.setattr(ksearch, "score_kgrid", _no_scoring)
    nuc = _nuclear(PNMA)
    res = search_kvector(nuc[3:9] + 0.01, PNMA, RADIUS, nuclear_fwhm=FWHM,
                         strata=kgrid_strata("P n m a", denominator=8))
    with pytest.raises(IndexError):
        res.rows[0]
    (warn,) = res.diagnostics
    assert warn.code == "K_SEARCH_NO_PEAKS_KEPT"
    for reading in ("k = 0", "near Γ", "misfit"):
        assert reading in warn.message, reading
    for verdict in ("no magnetic", "no order", "no k exists", "no propagation vector"):
        assert verdict not in warn.message, verdict
    # a refused input still raises before any work, with no peak kept as with some
    with pytest.raises(ValueError, match="band_deg"):
        search_kvector(nuc[3:9] + 0.01, PNMA, RADIUS, nuclear_fwhm=FWHM, band_deg=0.0,
                       strata=kgrid_strata("P n m a", denominator=8))
    with pytest.raises(ValueError, match="harmonics"):
        search_kvector(nuc[3:9] + 0.01, PNMA, RADIUS, nuclear_fwhm=FWHM, harmonics=(0,),
                       strata=kgrid_strata("P n m a", denominator=8))


# ======================================================= the clearing code

def test_a_row_that_clears_carries_the_unconfirmed_warning(planted16, random16):
    """Item 6: when a row clears, ``best_or_none()`` is still ``None``, and one
    warning names the leading k and its adjusted p, says positions do not
    confirm a k, and gives the next call.  Nothing clears: silent."""
    assert planted16.n_cleared and planted16.best_or_none() is None
    (warn,) = [d for d in planted16.diagnostics if d.code == "K_SEARCH_UNCONFIRMED"]
    assert warn.level == "warning"
    assert "k = (0, 5/16, 0)" in warn.message
    assert f"adjusted p {planted16.p_adjusted[0]:.2g}" in warn.message
    assert "do not confirm" in warn.message
    assert "Phase.propagation_vector" in warn.suggestion and "refine" in warn.suggestion
    assert warn.value == planted16.p_adjusted[0]
    assert warn.where == ["k = (0, 5/16, 0)"]
    assert random16.n_cleared == 0 and "K_SEARCH_UNCONFIRMED" not in _codes(random16)


def test_every_none_carries_exactly_one_reason_code(planted16, random16, monkeypatch):
    """Item 6 as ruled: a cleared search, an at-chance one, a cut one and one
    with no peak kept each name their ``None`` by exactly one code."""
    strata = kgrid_strata("P n m a", denominator=8)
    pk = _planted(PNMA, (F(0), F(3, 8), F(0)), 6, 6)
    cut = search_kvector(pk, PNMA, RADIUS, budget=Budget(3600.0, cancel=_FlipAfter(3)),
                         strata=strata, nuclear_fwhm=FWHM)
    results = [planted16, random16, cut, search_kvector([], PNMA, RADIUS, strata=strata)]
    for res in results:
        assert res.best_or_none() is None
        assert len(_codes(res) & _REASON_CODES) == 1, _codes(res)
    assert "K_SEARCH_UNCONFIRMED" in _codes(planted16)
    assert "K_SEARCH_AT_CHANCE" in _codes(random16)


# ============================================================== the partner

def _row(k, score, stratum="general"):
    return KGridRow(k=k, stratum=stratum, score=score, p_value=10.0 ** -score, n_matched=0,
                    matched=(), unmatched=(), n_positions=0, space_group="P n m a")


def test_a_partner_that_also_clears_alpha_ties_and_one_that_does_not_is_silent():
    near = KParent("P n m a", (5.74, 7.70, 5.73, 90.0, 90.0, 90.0), LAMBDA, 10.0, 140.0)
    top_k = (F(15, 64), F(7, 64), F(24, 64))
    partners = kvector_equivalents(near, top_k, tol=ksearch.K_SEARCH_PARTNER_TOL)
    image = next(e.k for e in partners.rows if e.relation == "partner")
    beside = (image[0] + F(1, 64), image[1], image[2])
    own = (top_k[0] + F(1, 64), top_k[1], top_k[2])
    far = (F(1, 64), F(31, 64), F(3, 64))
    rows = (_row(top_k, 9.0), _row(own, 8.9), _row(far, 8.6), _row(beside, 8.5))
    clears = (1e-5, 2e-5, 3e-3, 5e-3)
    tie = ksearch._partner_tie(near, rows, clears, 0.01, partners, 64)
    assert tie is rows[3]
    assert ksearch._partner_tie(near, rows, clears[:3] + (0.02,), 0.01, partners, 64) is None
    # nothing ties a top that does not clear itself
    assert ksearch._partner_tie(near, rows, (0.5,) * 4, 0.01, partners, 64) is None
    ortho = KParent("P n m a", (5.74, 7.70, 6.40, 90.0, 90.0, 90.0), LAMBDA, 10.0, 140.0)
    none = kvector_equivalents(ortho, top_k, tol=ksearch.K_SEARCH_PARTNER_TOL)
    assert ksearch._partner_tie(ortho, rows, clears, 0.01, none, 64) is None


def test_the_partner_code_rides_a_search_only_when_its_top_row_clears(random16):
    """``K_SEARCH_PARTNER`` on a ranking names a pair a refiner must separate,
    so it rides only a top row that clears; ``partners`` is reported either way."""
    assert random16.n_cleared == 0 and random16.partners.diagnostics
    assert "K_SEARCH_PARTNER" not in _codes(random16)
    near = KParent("P n m a", (5.74, 7.70, 5.73, 90.0, 90.0, 90.0), LAMBDA, 10.0, 140.0)
    grid = kgrid_positions(near, kgrid_strata("P n m a", denominator=16))
    k = (F(3, 16), F(1, 16), F(3, 8))
    res = search_kvector(_planted(near, k, 10, 0), near, RADIUS, strata=grid, nuclear_fwhm=FWHM)
    assert res.rows[0].k == k and res.p_adjusted[0] <= res.alpha
    assert "K_SEARCH_PARTNER" in _codes(res)


# =========================================== the likeliest misuse (Rule 4)
#
# Patterns are generated from seeds here; no data is vendored.  M1 is K1a's V4
# width misfit (Gaussian lines, data 0.33° against a 0.30° model); M2 is a
# pseudo-Voigt family on a Caglioti curve (0.30° at 10°, 0.90° at 140°, η 0.5)
# whose data carry a finite-axial-divergence asymmetry (Finger, Cox & Jephcoat
# 1994, rietx's ``fcj`` quadrature, S/L = H/L = 0.02) the model lacks.  The
# residue is picked with main's ``residual_peak_indices`` at 5σ, and the
# nuclear width passed is the model's.

_X = np.arange(10.0, 140.0 + 1e-9, 0.01)
_LN2 = np.log(2.0)
_A = np.array([[np.tan(np.radians(5.0)) ** 2, 1.0], [np.tan(np.radians(70.0)) ** 2, 1.0]])
_CAG_U, _CAG_W = np.linalg.solve(_A, [0.30 ** 2, 0.90 ** 2])


def _caglioti(tt):
    return np.sqrt(_CAG_U * np.tan(np.radians(np.asarray(tt, float) / 2.0)) ** 2 + _CAG_W)


def _pv(dx, f, eta=0.5):
    z = dx / f
    return (eta * (2.0 / (np.pi * f)) / (1.0 + 4.0 * z * z)
            + (1.0 - eta) * np.sqrt(4.0 * _LN2 / np.pi) / f * np.exp(-4.0 * _LN2 * z * z))


def _pv_height(f, eta=0.5):
    return eta * 2.0 / (np.pi * f) + (1.0 - eta) * np.sqrt(4.0 * _LN2 / np.pi) / f


def _gauss(fw, centres, heights):
    sg = fw / 2.3548200450309493
    y = np.full_like(_X, 100.0)
    for c, a in zip(centres, heights):
        m = np.abs(_X - c) < 8 * sg
        y[m] += a * np.exp(-0.5 * ((_X[m] - c) / sg) ** 2)
    return y


def _width_misfit(seed, counts):
    nuc = _nuclear(PNMA)
    rng = np.random.default_rng(seed)
    h = counts * np.exp(rng.normal(0.0, 0.8, len(nuc)))
    return rng.poisson(_gauss(0.33, nuc, h)).astype(float), _gauss(0.30, nuc, h)


def _asymmetry_misfit(seed, counts):
    from rietx.model.profiles.fcj import fcj_offsets_weights_batch
    nuc = _nuclear(PNMA)
    rng = np.random.default_rng(seed)
    h = counts * np.exp(rng.normal(0.0, 0.8, len(nuc)))
    f = _caglioti(nuc)
    areas = h / _pv_height(f)
    phi, om = fcj_offsets_weights_batch(np.asarray(nuc, float), 0.02, 0.02, 24)
    data = 100.0 + sum(a * (w[:, None] * _pv(_X[None, :] - p[:, None], ff)).sum(axis=0)
                       for a, ff, p, w in zip(areas, f, phi, om))
    model = 100.0 + sum(a * _pv(_X - c, ff) for a, c, ff in zip(areas, nuc, f))
    return rng.poisson(data).astype(float), model


def _zero_shift_mixture(seed, counts, k, height=1000.0, shift=0.02):
    """M2 with a zero shift the model lacks, plus k's ten lowest satellites."""
    nuc = _nuclear(PNMA)
    rng = np.random.default_rng(seed)
    h = counts * np.exp(rng.normal(0.0, 0.8, len(nuc)))
    f = _caglioti(nuc)
    areas = h / _pv_height(f)
    tt = _satellites(PNMA, k)
    sats = tt[np.min(np.abs(tt[:, None] - nuc[None, :]), axis=1) > RADIUS][:10]
    data = (100.0 + sum(a * _pv(_X - (c + shift), ff) for a, c, ff in zip(areas, nuc, f))
            + sum(height / _pv_height(ff) * _pv(_X - (c + shift), ff)
                  for c, ff in zip(sats, _caglioti(sats))))
    model = 100.0 + sum(a * _pv(_X - c, ff) for a, c, ff in zip(areas, nuc, f))
    return rng.poisson(data).astype(float), model


def _residual_picks(data, model):
    from rietx.report.layer0 import residual_peak_indices
    r = (data - model) / np.sqrt(np.maximum(data, 1.0))
    return _X[residual_peak_indices(r, min_peak_sigma=5.0)]


@pytest.mark.parametrize("make, seed, counts, width",
                         [(_width_misfit, 52, 5000, FWHM), (_asymmetry_misfit, 6, 20000, _caglioti)],
                         ids=["width-misfit", "asymmetry-misfit"])
def test_misuse_a_misfit_residue_whose_top_clears_reads_none_and_warns_crowded(
        grid16, make, seed, counts, width):
    """Arm 1: the misuse is made on a false k that clears.  Each list is a
    misfit residue whose top row clears alpha on this grid (seeds chosen for
    that from 0-59 at 5 000 counts and 0-11 at 20 000; seed 0 cleared on
    neither), so ``rows[0]`` looks like an answer.  The pick is held and
    ``K_SEARCH_CROWDED`` names the misfit; ``K_SEARCH_AT_CHANCE`` is silent."""
    pk = _residual_picks(*make(seed, counts))
    res = search_kvector(pk, PNMA, RADIUS, strata=grid16, nuclear_fwhm=width,
                         budget="full")
    assert res.best_or_none() is None and "position_only" in res.withheld
    assert res.p_adjusted[0] <= res.alpha, "the misuse needs a false k that clears: re-pick the seed"
    assert res.sorted_out                                   # the shoulders inside a window
    assert res.crowding.p_value < res.alpha and "K_SEARCH_CROWDED" in _codes(res)
    assert "K_SEARCH_AT_CHANCE" not in _codes(res)
    assert "K_SEARCH_UNCONFIRMED" in _codes(res)          # the None's one reason code
    assert len(res.p_adjusted) == len(res.rows) and all(0.0 <= p <= 1.0 for p in res.p_adjusted)


def test_misuse_a_clean_planted_list_is_none_for_the_position_only_reason_alone(planted16):
    """Arm 2, the positive arm: ``None`` read as "no k" is the held pick's own
    misuse, so the reason is the only one, and the planted k leads, clears and
    warns nothing."""
    assert planted16.best_or_none() is None and planted16.withheld == ("position_only",)
    assert ksearch._steps_apart("P n m a", planted16.rows[0].equivalents, K_LINE16, 16) == 0
    assert planted16.p_adjusted[0] < planted16.alpha
    assert "K_SEARCH_CROWDED" not in _codes(planted16)
    assert _codes(planted16) & _REASON_CODES == {"K_SEARCH_UNCONFIRMED"}


@pytest.mark.slow
@pytest.mark.xdist_group("kvector-pnma64")
def test_misuse_a_mixture_through_mains_picker_is_characterised():
    """Arm 3 (characterisation, DESIGN Rule 2): real satellites of (0, 18/64, 0)
    at 1 000 counts plus a 0.02° zero shift at 5 000, seed 5, through main's
    picker.  ``rows[0]`` lies ≥ 4 grid steps from the planted k, clears alpha
    and fires no crowding warning: the reason the pick is held.  When a
    validating fit opens the pick, this call must return ``None`` or the
    planted k."""
    pk = _residual_picks(*_zero_shift_mixture(5, 5000, K_LINE64))
    res = search_kvector(pk, PNMA, RADIUS, nuclear_fwhm=_caglioti)
    steps = ksearch._steps_apart("P n m a", res.rows[0].equivalents, K_LINE64, 64)
    assert steps >= 4 and res.p_adjusted[0] < res.alpha
    assert "K_SEARCH_CROWDED" not in _codes(res)
    best = res.best_or_none()
    assert best is None or ksearch._steps_apart("P n m a", best.equivalents, K_LINE64, 64) == 0


# ================================================================ 1/64 grid

@pytest.mark.slow
@pytest.mark.xdist_group("kvector-pnma64")
def test_the_default_grid_ranks_k1as_planted_line_k_first():
    """K1a's V4 arm through the default search, under the bound."""
    res = search_kvector(_planted(PNMA, K_LINE64, 10, 0), PNMA, RADIUS, nuclear_fwhm=FWHM,
                         budget="full")
    assert res.grid_step == pytest.approx(1 / 64) and res.strata_left == ()
    assert ksearch._steps_apart("P n m a", res.rows[0].equivalents, K_LINE64, 64) == 0
    assert res.p_adjusted[0] < res.alpha and res.margin > 1.0
    assert res.bound.n_total == len(res.rows) and res.best_or_none() is None


# ================================================ the default radius, pinned

TRIG = KParent("R -3 c", (5.12, 5.12, 13.68, 90.0, 90.0, 120.0), LAMBDA, 10.0, 140.0)
K_TRIG_LINE = (F(0), F(0), F(18, 64))


def _broad_satellites(parent, k, seed, scatter):
    """The 2026-12-09 radius arm: the ten lowest satellites of k more than 0.12°
    from every nuclear line, each 1.6 nuclear FWHM wide (carried on ``fwhm``),
    moved by ``scatter`` × that width."""
    fw = 1.6 * FWHM
    rng = np.random.default_rng(seed)
    tt = _satellites(parent, k)
    nuc = _nuclear(parent)
    off = tt[np.min(np.abs(tt[:, None] - nuc[None, :]), axis=1) > RADIUS][:10]
    obs = np.sort(np.clip(off + rng.normal(0.0, scatter * fw, len(off)),
                          parent.two_theta_min, parent.two_theta_max))
    return KPeaks(two_theta=tuple(obs), fwhm=(fw,) * len(obs))


@pytest.mark.slow
@pytest.mark.xdist_group("kvector-trig64")
def test_the_default_radius_names_the_planted_k_where_the_census_rule_named_a_neighbour():
    """Pins development data and validates nothing.  On the R-3c development
    cell (seed 1, clean satellites at scatter 1/15 FWHM) the default radius,
    0.25 census FWHM (0.12°), ranks the planted k first and clears alpha; the
    0.4 census radius it replaced (0.192°) ranks a k one grid step away first
    and clears it.  Over the 180 searches of the three cells' radius arms that
    wrong clear happened once at 0.25 and five times at 0.4."""
    kp = _broad_satellites(TRIG, K_TRIG_LINE, 1, 1 / 15)
    grid = kgrid_positions(TRIG, kgrid_strata("R -3 c", denominator=64))
    res = search_kvector(kp, TRIG, nuclear_fwhm=FWHM, strata=grid)
    assert res.radius == pytest.approx(0.12) and res.radius_source == "residual census"
    assert ksearch._steps_apart("R -3 c", res.rows[0].equivalents, K_TRIG_LINE, 64) == 0
    assert res.p_adjusted[0] < res.alpha
    census = search_kvector(kp, TRIG, 0.4 * 1.6 * FWHM, nuclear_fwhm=FWHM, strata=grid)
    assert ksearch._steps_apart("R -3 c", census.rows[0].equivalents, K_TRIG_LINE, 64) == 1
    assert census.p_adjusted[0] < census.alpha
