"""``MOMENT_PAIR_DEGENERATE`` on a ``solve_magnetic`` solution names its class (#742).

The solution lists the pairs of every class of every k tried, and a pair's
``where`` is two parameter paths that two classes share, so without the class a
pair found for a rival is indistinguishable from the winner's.
"""

from __future__ import annotations

import math
import re
from dataclasses import replace
from types import SimpleNamespace

import pytest

import rietx as rx
from rietx.schemas.common import Diagnostic
from rietx.schemas.structure import MagneticSymmetry, Moment


def _pair() -> Diagnostic:
    return Diagnostic(level="info", code="MOMENT_PAIR_DEGENERATE",
                      message="a and b are a powder-degenerate moment pair",
                      where=["phases.0.atoms.0.moment.dof0",
                             "phases.0.atoms.1.moment.dof0"], value=3.5)


def test_the_message_opens_with_the_class_and_nothing_else_moves():
    from rietx.strategy.magnetic import _named_for_class

    (named,) = _named_for_class([_pair()], 2, (0, 0, 0))
    assert named.message.startswith("class 2: a and b are")
    assert named.where == _pair().where and named.value == 3.5
    assert named.code == "MOMENT_PAIR_DEGENERATE"


def test_a_propagation_vector_off_gamma_is_named_too():
    from rietx.strategy.magnetic import _named_for_class

    (named,) = _named_for_class([_pair()], 0, (0.5, 0, 0.5))
    assert named.message.startswith("class 0 (k = (0.5, 0, 0.5)): ")


@pytest.mark.slow
@pytest.mark.xdist_group("magnetic-solve-two-site")
def test_the_two_site_winner_measures_the_sum_and_difference(monkeypatch):
    """The two-site Pnma set of ``test_magnetic_solve``, which carried this
    file's end-to-end naming check until WP-1930 showed both its pairs were
    stopping points.

    Mn1 (4b) and Mn2 (4a) are related by c/2, so l-even and l-odd reflections
    measure m₁ + m₂ and m₁ − m₂ separately.  Swapping the two moduli leaves
    the size of each combination unchanged.  The swapped point is a second
    minimum, χ² higher by only 0.66 (2556.51 against 2555.85, macOS arm64).  The flat start lands on it
    under both drivers since the floor seed went (WP-1938 D4), so the sweep
    reports two minima, and either assignment may win: the test asserts the
    sum and the difference, which are the same for both, and the tie row
    that reports the two as a set (#1424).
    Under LM the released starts reach it only because the moduli climb before
    the angles turn (D12): freed together, they stopped at χ² 454 660.

    Both moments lie along **a**, where the pattern is even in every angle, so
    the angle columns vanish there.  Before WP-1929 the covariance kept them,
    equilibrated to unit norm, and how far from **a** the solver stopped
    decided the moduli esds and ρ.  Issue #820 measured ρ at −0.962 on one
    macOS venv and −0.498 on Linux, either side of ``MOMENT_PAIR_RHO_MIN``.
    Under LM on macOS arm64 the esds were 0.031 and 0.159 μ_B, and the pair
    was named.  The stationary-angle test now leaves the four angle columns out
    at the winner's stop, so the moduli esds are 0.00150 and 0.00111 μ_B with
    ρ −0.24 (the three class-0 stops of WP-1929's measurement read
    0.00150-0.00151 and 0.00111-0.00112), and no pair is named.

    Class 2, the flat model, is still a stopping point, so nothing is asserted
    about it.  On macOS arm64 and on Intel Xeon CI runners all three of its
    starts stopped at m ≈ 0 under TRF.  On AMD EPYC 7763 runners two of the
    three reached m₁ ≈ m₂ ≈ 0.097 and named the pair: the runner's CPU decided
    (#865).
    """
    from rietx.strategy import magnetic as solve
    from tests import test_magnetic_solve as T

    # ρ is read from the covariance the pair fold reads, keyed by the result
    # it was taken from, so the winner's own is the one asserted
    taken: dict[int, list] = {}
    measure = solve._moment_correlations

    def recorded(ref, result):
        pairs = measure(ref, result)
        taken[id(result)] = pairs or []
        return pairs

    monkeypatch.setattr(solve, "_moment_correlations", recorded)

    instrument = T.neutron()
    truth = T.candidate_named("P n m a", T.MN_SITE, (0, 0, 0), T.A_TYPE_BNS)
    ops, cent = truth.group.xyz_strings()
    # Drawn by ``predict`` at the closing windows, where the winner's closing
    # stage measures it (WP-2002).  Without that stage the window misfit
    # inflated both esds by the same 1.61 (0.00242 and 0.00179).
    data = T.simulate(T.two_site(
        m1=Moment.from_values((3.5, 0.0, 0.0), "Mn3+"),
        m2=Moment.from_values((0.7, 0.0, 0.0), "Mn3+"),
        magnetic=MagneticSymmetry(operations=list(ops),
                                  centerings=list(cent))), instrument)
    ref = T.nuclear_fit(T.two_site(), data, instrument)
    solution = rx.solve_magnetic(ref, data, sites=["Mn1", "Mn2"], ion="Mn3+")

    winner = next(t for t in solution.trials if t.class_index == 0)
    assert solution.best is not None and solution.best.class_index == 0
    m1, m2 = winner.moments
    # What the pattern measures is m1 + m2 and m1 - m2 (Mn1 and Mn2 are
    # related by c/2); the two moduli swapped is a second minimum within the
    # tie width (#1424), so no site's modulus is asserted alone.  Signed along
    # a, where both moments lie, so a flipped relative sign (3.5, -0.7) fails.
    a1, a2 = m1.crystalaxis[0], m2.crystalaxis[0]
    assert abs(a1 + a2) == pytest.approx(4.20, abs=0.02)
    assert abs(a1 - a2) == pytest.approx(2.80, abs=0.02)
    # both assignments are on the record (#1424, D8's machinery): the two
    # one-site starts end on opposite sites, and every start is in one of
    # them, the winner's first
    assert winner.n_minima == len(winner.minima) == 2, winner.minima
    first, second = (dict(x.moduli) for x in winner.minima)
    for moduli in (first, second):
        assert sorted(moduli.values()) == pytest.approx([0.70, 3.50], abs=0.02)
    assert (first["Mn1"] > first["Mn2"]) != (second["Mn1"] > second["Mn2"])
    assert sorted(s for x in winner.minima for s in x.starts) == sorted(
        ["flat", "Mn1 only, then released", "Mn2 only, then released"])
    assert winner.minima[0].starts[0] == winner.start
    assert winner.minima[0].chi2 <= winner.minima[1].chi2
    # each entry carries its sites' esds, measured, and its best start's χ²
    # first among every start's
    for entry in winner.minima:
        assert all(esd is not None for _label, esd in entry.esds), entry
        assert entry.start_chi2[0] == entry.chi2
        assert len(entry.start_chi2) == len(entry.starts)
    assert any("class 0:" in c and "stopped at 2 places" in c
               for c in solution.caveats), solution.caveats
    # ...and the two are a tie (#1424, ruled 2026-11-12): one warning names
    # both assignments and what the pattern measures, and picks neither
    (tie,) = [d for d in solution.diagnostics if d.code == "MOMENT_MINIMA_TIED"
              and d.message.startswith("class 0:")]
    assert tie.level == "warning"
    assert tie.where == ["phases.0.atoms.0.moment.dof0",
                         "phases.0.atoms.1.moment.dof0"]
    assert 0.0 <= tie.value <= solution.tie_width
    assert tie.message.count(" μ_B (from ") == 2, tie.message
    assert "N/f² of this class's own fit" in tie.message
    # a class the solve rejects keeps its places on the record and in the
    # caveat, and warns of nothing: two of them stop at two places here
    assert solution.verdict == "solved" and solution.tied == (0,)
    others = [t for t in solution.trials if t.class_index != 0
              and (t.n_minima or 0) > 1]
    assert others, [t.n_minima for t in solution.trials]
    assert [d for d in solution.diagnostics
            if d.code == "MOMENT_MINIMA_TIED"] == [tie]
    for t in others:
        assert any(f"class {t.class_index}:" in c and "stopped at" in c
                   for c in solution.caveats)
    assert ("over them the moduli span Mn1 0.70 to 3.50, Mn2 0.70 to 3.50 μ_B"
            in tie.message)
    # the printed solution says so, and marks the one |m| its table shows
    printed = str(solution)
    assert tie.message in printed
    (row,) = [x for x in printed.splitlines() if x.startswith("0  ")]
    assert " (not unique)" in row, row
    for start in ("flat", "Mn1 only, then released", "Mn2 only, then released"):
        if any(entry.starts[0] == start for entry in winner.minima):
            assert repr(start) in tie.message
    plus, minus = (float(x) for x in re.search(
        r"\|m\(Mn1\) \+ m\(Mn2\)\| = ([0-9.]+)(?: to [0-9.]+)? and difference "
        r"\|m\(Mn1\) − m\(Mn2\)\| = ([0-9.]+)", tie.message).groups())
    assert (plus, minus) == pytest.approx((4.20, 2.80), abs=0.02)
    # esds and rho matched by size, not by site
    assert sorted(r.esd for r in winner.moments) == pytest.approx(
        [0.00111, 0.00150], rel=0.05)
    assert not any(row.paired_with for row in winner.moments)
    (pair,) = taken[id(winner._result)]
    assert pair.rho == pytest.approx(-0.24, abs=0.02)
    # the record that moved them: the winner's last stage left its four
    # angle columns out, and the solution says so through the fit's own code
    stage = winner._result.stages[-1]
    (passed,) = [t for t in stage.moment_angle_tests if t.zeroed]
    assert len(passed.paths) == 4 and passed.statistic <= passed.cut
    assert "MOMENT_ANGLE_STATIONARY" in {d.code for d in winner._result.diagnostics}


def _start(label, chi2_red, n_free, rwp, moduli, esds=None):
    """A constructed start: its statistics, a fitted structure carrying a
    moment along **a** of each given size on an orthorhombic cell, and each
    site's |m| esd (0.01 μ_B unless given; ``None`` for a site without one),
    which :func:`_constructed_esds` hands the grouping."""
    from types import SimpleNamespace as NS

    stats = NS(chi2=chi2_red, n_points=1000, n_free_parameters=n_free, rwp=rwp)
    cell = NS(**{k: NS(value=v) for k, v in zip(
        ("a", "b", "c", "alpha", "beta", "gamma"),
        (5.74, 7.70, 5.54, 90.0, 90.0, 90.0))})
    atoms = [NS(label=site, moment=Moment.from_values((m, 0.0, 0.0), "Mn3+"))
             for site, m in moduli.items()]
    atoms.append(NS(label="O1", moment=None))
    structure = NS(phases=[NS(cell=cell, atoms=atoms)])
    esd = {site: 0.01 for site in moduli} | dict(esds or {})
    return (label, NS(fitted_structure=structure, esds=esd),
            NS(statistics=stats))


@pytest.fixture
def _constructed_esds(monkeypatch):
    """The grouping reads each start's esds from the report's moment arm,
    which a constructed start has no model for: hand it the given ones."""
    from rietx.strategy import magnetic as solve

    monkeypatch.setattr(solve, "_start_esds", lambda ref, result: ref.esds)


def test_best_start_picks_the_lowest_absolute_chi2_not_the_lowest_rwp(
        _constructed_esds):
    """``_best_start`` ranks starts by absolute weighted chi², the quantity the
    ranking compares (#1424).  Constructed starts, where the lowest Rwp and the
    lowest chi² disagree, so a pick by ``rwp``, by reduced chi² or by list order
    fails."""
    from rietx.strategy import magnetic as solve

    # absolute chi²: 1.0*990 = 990, 1.0005*990 = 990.495, 1.002*980 = 981.96;
    # the truth start has the highest reduced chi² and the highest Rwp, so a
    # pick by either (or by list order) fails
    flat = _start("flat", 1.0, 10, 0.050, {"Mn1": 0.70, "Mn2": 3.50})
    swap = _start("swap", 1.0005, 10, 0.040, {"Mn1": 0.701, "Mn2": 3.499})
    truth = _start("truth", 1.002, 20, 0.060, {"Mn1": 3.50, "Mn2": 0.70})
    best, n, minima = solve._best_start([flat, swap, truth])
    assert best[0] == "truth" and n == 3
    # two minima, lowest chi² first, each named by the starts that reached it
    assert [m.starts for m in minima] == [("truth",), ("flat", "swap")]
    assert [m.chi2 for m in minima] == pytest.approx([981.96, 990.0])
    assert dict(minima[0].moduli) == pytest.approx({"Mn1": 3.50, "Mn2": 0.70})
    assert dict(minima[1].moduli) == pytest.approx({"Mn1": 0.70, "Mn2": 3.50})
    # each entry carries its sites' esds and every start's chi², in order
    assert dict(minima[0].esds) == pytest.approx({"Mn1": 0.01, "Mn2": 0.01})
    assert minima[1].start_chi2 == pytest.approx((990.0, 990.495))
    best, _, _ = solve._best_start([truth, swap, flat])
    assert best[0] == "truth"


def test_distinct_minima_are_counted_by_moduli_in_esds_not_by_rwp(
        _constructed_esds):
    """D8's machinery (#1424): two starts are one minimum when every site's
    |m| agrees within ``SOLVE_MINIMUM_MODULUS_SIGMA`` combined esds, whatever
    their Rwp.  The swapped assignment at one Rwp is two minima, which the
    Rwp test this replaced counted as one; one minimum reached at two Rwp is
    one, which it counted as two; a weak site beside a strong one separates
    two minima by itself, which the 0.1 x largest |m| test it replaced could
    not; and moments the fit removed are one minimum whatever digit each
    stopped on."""
    from rietx.report.schemas import MOMENT_SUPPORT_SIGMA
    from rietx.schemas.structure import MOMENT_FLOOR_MU_B
    from rietx.strategy import magnetic as solve

    # an esd multiple, the one a modulus needs over its own esd to be supported
    k = solve.SOLVE_MINIMUM_MODULUS_SIGMA
    assert k == MOMENT_SUPPORT_SIGMA

    def count(*moduli, rwps=None, esds=None):
        starts = [_start(f"s{i}", 1.0 + 1e-3 * i, 10,
                         (rwps or [0.05] * len(moduli))[i], m,
                         (esds or [None] * len(moduli))[i])
                  for i, m in enumerate(moduli)]
        return [m.starts for m in solve._best_start(starts)[2]]

    truth, swap = {"Mn1": 3.5, "Mn2": 0.7}, {"Mn1": 0.7, "Mn2": 3.5}
    # the swap at one Rwp: two minima
    assert count(truth, swap) == [("s0",), ("s1",)]
    # one minimum at Rwp 2 % apart: one
    assert count(truth, {"Mn1": 3.49, "Mn2": 0.71},
                 rwps=[0.050, 0.051]) == [("s0", "s1")]
    # the boundary is k combined esds, on each site by itself: esds 0.03 and
    # 0.04 combine to 0.05
    sig = {"Mn1": 0.03, "Mn2": 0.03}, {"Mn1": 0.04, "Mn2": 0.04}
    step = k * 0.05
    assert count(truth, {"Mn1": 3.5, "Mn2": 0.7 + 0.9 * step},
                 esds=sig) == [("s0", "s1")]
    assert count(truth, {"Mn1": 3.5, "Mn2": 0.7 + 1.1 * step},
                 esds=sig) == [("s0",), ("s1",)]
    # a weak site beside a strong one separates two minima by itself: 0.3
    # against 0.6 beside 3.5 is 0.086 of the largest |m| (the 0.1 x largest
    # test counted it as one) but 5.3 combined esds at 0.04 each.  Measured
    # 12/12 on a planted four-site set whose weak pair swaps under an exact
    # c/2 symmetry (3.7-14 combined esds apart there)
    weak = {"Mn1": 0.04, "Mn2": 0.04}
    assert count({"Mn1": 3.5, "Mn2": 0.3}, {"Mn1": 3.5, "Mn2": 0.6},
                 esds=[weak, weak]) == [("s0",), ("s1",)]
    # ...and the same difference inside a wide esd is one: the data do not
    # state the two moduli apart
    wide = {"Mn1": 0.04, "Mn2": 0.2}
    assert count({"Mn1": 3.5, "Mn2": 0.3}, {"Mn1": 3.5, "Mn2": 0.6},
                 esds=[wide, wide]) == [("s0", "s1")]
    # a site without an esd agrees only when both starts read the floor
    floor = MOMENT_FLOOR_MU_B
    assert count({"Mn1": 3.5, "Mn2": 0.70}, {"Mn1": 3.5, "Mn2": 0.70},
                 esds=[{"Mn2": None}, {}]) == [("s0",), ("s1",)]
    assert count({"Mn1": 3.5, "Mn2": 0.5 * floor}, {"Mn1": 3.5, "Mn2": 0.0},
                 esds=[{"Mn2": None}, {"Mn2": None}]) == [("s0", "s1")]
    assert count({"Mn1": 3.5, "Mn2": 0.5 * floor}, {"Mn1": 3.5, "Mn2": 0.0},
                 esds=[{"Mn2": None}, {}]) == [("s0", "s1")]
    assert count({"Mn1": 3.5, "Mn2": 0.5 * floor}, {"Mn1": 3.5, "Mn2": 0.3},
                 esds=[{"Mn2": None}, {}]) == [("s0",), ("s1",)]
    # an esd or a modulus that is not a finite number never merges two starts
    for bad in (float("nan"), float("inf")):
        assert count({"Mn1": 3.5, "Mn2": 0.3}, {"Mn1": 3.5, "Mn2": 0.6},
                     esds=[{"Mn2": bad}, {}]) == [("s0",), ("s1",)]
    # (a moment refuses a NaN component, so the modulus case is the rule's own)
    assert not solve._same_minimum((("Mn1", 3.5, 0.01), ("Mn2", float("nan"), 0.01)),
                                   (("Mn1", 3.5, 0.01), ("Mn2", 0.3, 0.01)))
    # each start is compared with its entry's best start only: A agrees with
    # B and B with C, A not with C, so C opens an entry of its own
    chain = [{"Mn1": 3.5, "Mn2": 0.70}, {"Mn1": 3.5, "Mn2": 0.73},
             {"Mn1": 3.5, "Mn2": 0.76}]
    tight = [{"Mn2": 0.01}] * 3   # 3 x hypot(0.01, 0.01) = 0.042
    assert count(*chain, esds=tight) == [("s0", "s1"), ("s2",)]
    # two removed moments are one minimum; a removed and a kept one are two
    assert count({"Mn1": 0.2 * floor, "Mn2": 0.0},
                 {"Mn1": 0.9 * floor, "Mn2": 0.5 * floor}) == [("s0", "s1")]
    assert count({"Mn1": 0.0, "Mn2": 0.0},
                 {"Mn1": 0.3, "Mn2": 0.0}) == [("s0",), ("s1",)]
    # a later start joins the minimum whose best start it matches, not the
    # minimum it happens to follow
    assert count(truth, swap, {"Mn1": 3.49, "Mn2": 0.70}) == [("s0", "s2"), ("s1",)]


def _two_site_solve(m1, m2, *, b_mn2=0.4, seed=20260906):
    """``solve_magnetic`` on the synthetic two-site P n m a set (Mn1 4b, Mn2 4a,
    c/2 apart) with moments ``m1`` and ``m2`` μ_B along **a**."""
    from tests import test_magnetic_solve as T

    instrument = T.neutron()
    truth = T.candidate_named("P n m a", T.MN_SITE, (0, 0, 0), T.A_TYPE_BNS)
    ops, cent = truth.group.xyz_strings()
    data = T.simulate(T.two_site(
        m1=Moment.from_values((m1, 0.0, 0.0), "Mn3+"),
        m2=Moment.from_values((m2, 0.0, 0.0), "Mn3+"),
        magnetic=MagneticSymmetry(operations=list(ops), centerings=list(cent)),
        b_mn2=b_mn2), instrument, seed=seed)
    ref = T.nuclear_fit(T.two_site(b_mn2=b_mn2), data, instrument)
    solution = rx.solve_magnetic(ref, data, sites=["Mn1", "Mn2"], ion="Mn3+")
    assert solution.verdict == "solved" and solution.best.class_index == 0
    return solution, [d for d in solution.diagnostics
                      if d.code == "MOMENT_MINIMA_TIED"]


@pytest.mark.slow
@pytest.mark.parametrize("b_mn2", [0.50, 0.55, 1.2])
def test_two_sites_apart_in_biso_are_no_tie(b_mn2):
    """The tie row's must-not-fire sets (#1424): with B(Mn2) apart from Mn1's
    0.4, swapping the moduli no longer leaves the magnetic intensity unchanged.
    At 1.2 the truth leads by thousands of χ² (ruled 2026-11-12); at 0.50 and
    0.55 by 39-145, which the nuclear reference's N/f² called a tie and the
    class's own does not (ruled 2026-12-23)."""
    solution, ties = _two_site_solve(3.5, 0.7, b_mn2=b_mn2)

    assert ties == []
    (row,) = [x for x in str(solution).splitlines() if x.startswith("0  ")]
    assert "(not unique)" not in row, row
    # the truth's assignment won, and any other place the starts stopped is
    # outside the tie width
    moduli = {row.label: row.magnitude for row in solution.best.moments}
    assert moduli == pytest.approx({"Mn1": 3.5, "Mn2": 0.7}, abs=0.05)


@pytest.mark.slow
@pytest.mark.parametrize("m1,m2,seed,halfway,advice", [
    (0.7, 0.5, 1, (False, True), "Where halfway is worse by more than"),
    (3.5, 3.45, 6, (True,), "quote each as its range"),
    (1.0, 0.9, 20260906, (False,), "these are alternatives")])
def test_the_halfway_fit_is_reported_and_silences_nothing(
        m1, m2, seed, halfway, advice):
    """What the fit halfway says is given per place (the review of #2231).
    0.7 / 0.5 μ_B, seed 1: three places, two of them on one side of the
    exchange, 4.2 and 3.1 combined esds apart on the two sites.  3.5 / 3.45,
    seed 6: a true exchange 0.05 μ_B wide that the halfway fit accepts, which
    once called it one assignment and warned of nothing.  1.0 / 0.9: rejected."""
    solution, (tie,) = _two_site_solve(m1, m2, seed=seed)

    n = solution.best.n_minima
    assert n == len(halfway) + 1 and tie.message.startswith(f"class 0: {n} places")
    rises = [float(x or 0) for x in re.findall(
        r"halfway to it the fit is (?:ΔBIC ([0-9.]+) worse|no worse)", tie.message)]
    assert sorted(x <= solution.tie_width for x in rises) == sorted(halfway), rises
    assert advice in tie.message
    # every place carries its esds
    assert len(re.findall(r"[0-9.]+ ± [0-9.]+", tie.message)) == 2 * n
    # the planted moduli are at the printed range or within 0.02 μ_B of it
    for site, true in (("Mn1", m1), ("Mn2", m2)):
        low, high = (float(x) for x in re.search(
            rf"span .*?{site} ([0-9.]+) to ([0-9.]+)", tie.message).groups())
        assert low - 0.02 <= true <= high + 0.02, (site, tie.message)


def _rejects(_labels):
    """A halfway fit far above either stop."""
    return 2000.0, "converged"


def _accepts(_labels):
    """A halfway fit no worse than the lowest stop."""
    return 1000.0, "converged"


def _tie(*places, esd=0.01, owners=("Mn1", "Mn2", "Mn3"), width=6.0,
         cell=(5.74, 7.70, 5.54, 90.0, 90.0, 90.0), status="converged",
         degenerate=(), halfway=_rejects, inflation=2.0, reference_count=100.0,
         **kw):
    """``_minima_tie`` at N_eff = 250 (N = 1000, f = 2) on constructed places,
    each ``(start, chi2, {label: moment})`` with a moment a component along
    **a** or three components.  ``esd`` is every site's, a mapping by label, or
    a function of the modulus.  ``halfway`` answers for the fit between two
    stops, given the labels it pins; by default the pattern rejects it."""
    from types import SimpleNamespace as NS

    from rietx.crystallography.magnetic.operators import moment_magnitude
    from rietx.strategy.magnetic import MomentMinimum, _ClassStops, _minima_tie

    minima, stops = [], {}
    for name, chi2, moments in places:
        vectors = {label: m if isinstance(m, tuple) else (m, 0.0, 0.0)
                   for label, m in moments.items()}
        minima.append(MomentMinimum(
            starts=(name,), chi2=chi2,
            moduli=tuple((k, moment_magnitude(v, cell))
                         for k, v in vectors.items()),
            esds=tuple((k, esd[k] if isinstance(esd, dict) else
                        esd(moment_magnitude(v, cell)) if callable(esd) else esd)
                       for k, v in vectors.items()), start_chi2=(chi2,)))
        phase = NS(cell=NS(**{k: NS(value=v) for k, v in zip(
            ("a", "b", "c", "alpha", "beta", "gamma"), cell)}),
            atoms=[NS(label=k, moment=Moment.from_values(v, "Mn3+"))
                   for k, v in vectors.items()])
        stops[name] = (NS(phases=[phase]), status)
    return _minima_tie(_ClassStops(
        tuple(minima), stops, owners, 1000, reference_count, inflation,
        lambda _low, _high, labels: halfway(labels), degenerate, **kw), width)


_TRUTH, _SWAP = {"Mn1": 3.5, "Mn2": 0.7}, {"Mn1": 0.7, "Mn2": 3.5}
_WHERE = [f"phases.0.atoms.{j}.moment.dof0" for j in range(4)]


def test_minima_within_the_tie_width_are_reported_as_a_set():
    """``MOMENT_MINIMA_TIED`` (#1424, ruled 2026-11-12): two places a class's
    starts stopped, within the tie width of each other in ΔBIC at N/f², are
    a tie named as a set, with |m_a ± m_b| from signed components; outside the
    width, or with one place, nothing.  The width is the caller's, and ΔBIC
    counts N_eff = 250 here, not the 1000 points or the reference's 100."""
    def tie(gap, *, truth=_TRUTH, swap=_SWAP, **kw):
        return _tie(("flat", 1000.0, truth),
                    ("Mn1 only, then released",
                     1000.0 * math.exp(gap / 250.0), swap), **kw)

    found = tie(0.5)
    assert found.code == "MOMENT_MINIMA_TIED" and found.level == "warning"
    assert found.value == pytest.approx(0.5)
    assert found.where == _WHERE[:2]
    assert ("over them the moduli span Mn1 0.70 to 3.50, Mn2 0.70 to 3.50 μ_B"
            in found.message)
    assert ("Mn1 3.500 ± 0.010, Mn2 0.700 ± 0.010 μ_B (from 'flat', the lowest)"
            in found.message)
    assert ("Mn1 0.700 ± 0.010, Mn2 3.500 ± 0.010 μ_B (from 'Mn1 only, then "
            "released', ΔBIC 0.50 above the lowest; halfway to it the fit is "
            "ΔBIC 172.79 worse)") in found.message
    assert "these are alternatives, not the ends of one range" in found.message
    assert ("|m(Mn1) + m(Mn2)| = 4.20 and difference |m(Mn1) − m(Mn2)| = 2.80"
            in found.message)
    # signed: a flipped relative sign exchanges the sum and the difference
    flipped = tie(0.5, truth={"Mn1": 3.5, "Mn2": -0.7},
                  swap={"Mn1": 0.7, "Mn2": -3.5})
    assert ("|m(Mn1) + m(Mn2)| = 2.80 and difference |m(Mn1) − m(Mn2)| = 4.20"
            in flipped.message)
    # the width is inclusive, the caller's, and read in ΔBIC at N_eff: a raw
    # χ² gap of 6 is ΔBIC 1.5 here
    assert tie(6.0) is not None and tie(6.01) is None
    assert tie(6.01, width=10.0) is not None
    assert tie(0.5, width=0.4) is None
    # one place is no tie
    assert _tie(("flat", 1000.0, _TRUTH)) is None
    # a start that stopped short of its minimum is said to have
    assert "stopped at 'max_iter'" in tie(0.5, status="max_iter").message
    assert "stopped at" not in found.message


def test_the_gap_is_read_at_the_class_s_own_count_and_the_message_says_so():
    """The gap charges N/f² of the class's own lowest fit (ruled 2026-12-23),
    not the nuclear reference's, whose f carries the magnetic misfit.  Where
    that fit gave no f the reference's count stands, and the message says which."""
    swap = ("swap", 1000.0 * math.exp(5.0 / 250.0), _SWAP)
    found = _tie(("flat", 1000.0, _TRUTH), swap)
    assert found.value == pytest.approx(5.0)
    assert ("ΔBIC here counts 250 observations, N/f² of this class's own fit, "
            "not the 100 of the dBIC column") in found.message
    # 2 % worse is ΔBIC 7.5 at 375 and 2 at 100
    assert _tie(("flat", 1000.0, _TRUTH), swap, inflation=math.sqrt(1000 / 375)
                ) is None
    found = _tie(("flat", 1000.0, _TRUTH), swap, inflation=None)
    assert found.value == pytest.approx(2.0)
    assert ("counts 100 observations, as the dBIC column does: this class's fit "
            "gave no esds") in found.message


@pytest.mark.parametrize("mn1,mn2,esd,spans", [
    ((3.500, 3.494), (0.701, 0.714), 0.001,
     "Mn1 3.49 to 3.50, Mn2 0.70 to 0.71 μ_B"),
    ((3.500, 3.507), (0.700, 0.707), None,
     "Mn1 3.50 to 3.51, Mn2 0.70 to 0.71 μ_B"),
    ((3.500, 3.450), (3.450, 3.500), 0.006,
     "Mn1 3.45 to 3.50, Mn2 3.45 to 3.50 μ_B")])
def test_two_close_places_are_a_narrow_range_not_an_undetermined_modulus(
        mn1, mn2, esd, spans):
    """Two stops 0.01 μ_B apart on both sites said that the pattern does not
    determine the moduli (the review of #2231).  The row says how far apart the
    places are, and whether the values between fit too; not that they are two
    assignments, nor one: an exchange of nearly equal moments is as narrow."""
    found = _tie(("flat", 1000.0, {"Mn1": mn1[0], "Mn2": mn2[0]}),
                 ("b", 1000.1, {"Mn1": mn1[1], "Mn2": mn2[1]}), esd=esd,
                 halfway=_accepts)
    assert found.message.startswith("class 0: 2 places where the starts stopped")
    assert f"over them the moduli span {spans}" in found.message
    assert "does not determine" not in found.message
    assert "2 assignments" not in found.message
    assert "halfway to it the fit is no worse)" in found.message
    assert "quote each as its range" in found.message
    # the range is the places', and is never said to hold the true moduli
    assert "the true moduli can lie outside it" in found.message


def test_places_that_agree_by_their_esds_are_not_reported():
    assert _tie(("flat", 1000.0, {"Mn1": 3.500, "Mn2": 0.701}),
                ("b", 1000.1, {"Mn1": 3.494, "Mn2": 0.714}), esd=0.002) is None


def test_the_halfway_rise_is_read_at_the_width_and_count_the_gap_is():
    """The rise is above the *higher* stop, at N/f² of the class's own fit."""
    places = ("flat", 1000.0, _TRUTH), ("b", 1000.1, _SWAP)
    for rise, advice in ((6.0, "quote each as its range"),
                         (6.01, "these are alternatives")):
        chi2 = 1000.1 * math.exp(rise / 250.0)
        found = _tie(*places, halfway=lambda _x: (chi2, "converged"))
        assert f"the fit is ΔBIC {rise:.2f} worse" in found.message
        assert advice in found.message


def test_the_halfway_fit_runs_only_where_the_row_is_reported():
    """Each costs a fit: none for one place, a gap past the width, or stops
    that differ on one site only."""
    asked = []

    def halfway(labels):
        asked.append(sorted(labels))
        return 2000.0, "converged"

    assert _tie(("flat", 1000.0, _TRUTH), halfway=halfway) is None
    assert _tie(("flat", 1000.0, _TRUTH), ("b", 1100.0, _SWAP),
                halfway=halfway) is None
    assert _tie(("flat", 1000.0, _TRUTH), ("b", 1000.1, {"Mn1": 3.5, "Mn2": 0.8}),
                halfway=halfway) is None
    assert asked == []
    # only the moduli that differ are pinned
    assert _tie(("flat", 1000.0, _TRUTH | {"Mn3": 2.0}),
                ("b", 1000.1, _SWAP | {"Mn3": 2.0}), halfway=halfway)
    assert asked == [["Mn1", "Mn2"]]


def test_a_halfway_fit_that_does_not_converge_says_nothing_of_the_values_between():
    def raises(_labels):
        raise ValueError("no such fit")

    for halfway, why in ((lambda _x: (1000.0, "max_iter"), "(max_iter)"),
                         (raises, "(ValueError: no such fit)")):
        found = _tie(("flat", 1000.0, _TRUTH), ("b", 1000.1, _SWAP),
                     halfway=halfway)
        assert f"the fit halfway to it did not converge {why}" in found.message
        assert "alternative" not in found.message
        assert "as its range" not in found.message
        assert "Quote every place, never one alone" in found.message


def test_every_place_is_listed_and_the_lowest_first():
    """Any two that differ on two sites raise the warning, whichever is lowest,
    and then every place within the width is listed and in the range, the
    lowest, whose moments the solution prints, first."""
    # a second stop beside a real swap, on either side of it
    for split in ({"Mn1": 3.5, "Mn2": 0.75}, {"Mn1": 0.75, "Mn2": 3.5}):
        found = _tie(("flat", 1000.0, _TRUTH), ("b", 1000.1, split),
                     ("swap", 1001.0, _SWAP))
        assert found.message.startswith("class 0: 3 places"), found.message
        assert found.value == pytest.approx(250.0 * math.log(1.0001))
        assert "Mn1 0.70 to 3.50, Mn2 0.70 to 3.50 μ_B" in found.message
    # a place outside the width is not in the range
    found = _tie(("flat", 1000.0, _TRUTH), ("swap", 1001.0, _SWAP),
                 ("far", 1100.0, {"Mn1": 0.1, "Mn2": 5.0}))
    assert "Mn1 0.70 to 3.50, Mn2 0.70 to 3.50 μ_B" in found.message
    assert "'far'" not in found.message
    # A and B differ on two sites and C from each on one
    a, b, c = ({"Mn1": 3.5, "Mn2": 0.7}, {"Mn1": 3.0, "Mn2": 1.2},
               {"Mn1": 3.0, "Mn2": 0.7})
    for order in ("abc", "bca", "cab"):
        found = _tie(*((name, 1000.0 + 0.1 * k, dict(a=a, b=b, c=c)[name])
                       for k, name in enumerate(order)))
        assert found.message.startswith("class 0: 3 places")
        assert "Mn1 3.00 to 3.50, Mn2 0.70 to 1.20 μ_B" in found.message
        listed = re.findall(r"from '(\w)'", found.message)
        assert listed == list(order)
        assert f"from '{order[0]}', the lowest)" in found.message
    # two that differ on one site only are one open modulus, and stay unreported
    assert _tie(("a", 1000.0, a), ("c", 1000.1, c)) is None


def test_the_halfway_fit_pins_the_differing_moduli_along_the_lower_stop(
        monkeypatch):
    """``_halfway_fit`` states the lower stop's model with the named moduli
    halfway and along that stop's own directions (two mirror domains' middle
    would cancel), holds them, and leaves the rest free."""
    from rietx.strategy import magnetic as solve
    from tests import test_magnetic_solve as T

    ops, cent = T.candidate_named(
        "P n m a", T.MN_SITE, (0, 0, 0), T.A_TYPE_BNS).group.xyz_strings()
    group = MagneticSymmetry(operations=list(ops), centerings=list(cent))

    def stop(m1, m2):
        return rx.Structure(phases=[T.two_site(
            m1=Moment.from_values(m1, "Mn3+"),
            m2=Moment.from_values(m2, "Mn3+"), magnetic=group)])

    seen = {}

    def fit(structure, instrument, data, plan, ties, limits, hold):
        seen.update(structure=structure, ties=ties, hold=hold)
        return None, SimpleNamespace(status="converged", statistics=None)

    monkeypatch.setattr(solve, "_fit", fit)
    monkeypatch.setattr(solve, "_chi2_absolute", lambda _s: 123.0)

    def run(low, high, labels, **kw):
        assert solve._halfway_fit(low, high, labels, instrument=None, data=None,
                                  plan=None, **kw) == (123.0, "converged")
        return [a.moment.values() for a in seen["structure"].phases[0].atoms
                if a.moment is not None]

    # opposite signs: the vectors' middle would be (0.5, 0, 0)
    m1, m2 = run(stop((3.0, 0, 0), (0, 0, 1.0)), stop((-2.0, 0, 0), (0, 0, 1.0)),
                 {"Mn1"}, hold=("phases.*.cell.*",))
    assert m1 == pytest.approx((2.5, 0.0, 0.0)) and m2 == pytest.approx((0, 0, 1.0))
    assert seen["hold"] == ("phases.*.cell.*", "phases.0.atoms.0.moment.dof0")
    # a moment the lower stop removed has no direction there, and takes the other's
    m1, m2 = run(stop((3.5, 0, 0), (0.0, 0, 0)), stop((0.5, 0, 0), (0, 3.0, 0)),
                 {"Mn1", "Mn2"})
    assert m1 == pytest.approx((2.0, 0, 0)) and m2 == pytest.approx((0, 1.5, 0))
    # an atom tied to another is held through its source, and both are moved
    path = "phases.0.atoms.{}.moment.dof0".format
    m1, m2 = run(stop((3.0, 0, 0), (-3.0, 0, 0)), stop((1.0, 0, 0), (-1.0, 0, 0)),
                 {"Mn2"}, ties=[(path(1), path(0), 1.0, 0.0)])
    assert m1 == pytest.approx((2.0, 0, 0)) and m2 == pytest.approx((-2.0, 0, 0))
    assert seen["hold"] == (path(0),)


def test_a_degenerate_pair_is_quoted_no_sum_or_difference():
    """Where ``MOMENT_PAIR_DEGENERATE`` says only the quadrature sum of the two
    sites is determined, the tie row does not give their sum and difference."""
    places = ("flat", 1000.0, _TRUTH), ("b", 1000.1, _SWAP)
    pair = SimpleNamespace(where=_WHERE[:2])
    found = _tie(*places, degenerate=(pair,))
    assert "|m(" not in found.message
    assert "quadrature sum is determined, as MOMENT_PAIR_DEGENERATE" in found.message
    # equally good moduli lie on an arc, so the fit halfway along a line is
    # neither run nor quoted
    assert "halfway" not in found.message and "alternative" not in found.message
    assert "quote that sum, and neither modulus" in found.message
    # a pair of other atoms says nothing about these two
    other = SimpleNamespace(where=_WHERE[2:4])
    assert "|m(Mn1) + m(Mn2)| = 4.20" in _tie(*places, degenerate=(other,)).message


def test_a_swap_is_reported_where_a_site_has_no_esd():
    """Without an esd at a stop a site differs where its two sizes print
    differently: one size is no difference, a swap is.  A moment the fit removed
    has none to give, and counts as exact."""
    assert _tie(("flat", 1000.0, _TRUTH), ("b", 1000.0, dict(_TRUTH)),
                esd=None) is None
    assert _tie(("flat", 1000.0, _TRUTH),
                ("b", 1000.0, {"Mn1": 3.2, "Mn2": 0.7}),
                esd={"Mn1": 0.01, "Mn2": None}) is None
    for esd in (None, {"Mn1": 0.01, "Mn2": None}):
        found = _tie(("flat", 1000.0, _TRUTH), ("b", 1000.0, _SWAP), esd=esd)
        assert found.message.startswith("class 0: 2 places")
        # with no esd there is nothing to judge agreement by
        assert "|m(" not in found.message
    # two sizes 0.0002 apart either side of a rounding edge are one size, and
    # an esd known at one stop is used
    assert _tie(("flat", 1000.0, {"Mn1": 3.5049, "Mn2": 0.7049}),
                ("b", 1000.0, {"Mn1": 3.5051, "Mn2": 0.7051}), esd=None) is None
    assert _tie(("flat", 1000.0, {"Mn1": 3.50, "Mn2": 0.70}),
                ("b", 1000.0, {"Mn1": 3.45, "Mn2": 0.75}),
                esd=lambda m: 0.3 if round(m, 2) in (3.5, 0.7) else None) is None
    # one site carries the whole moment, whichever: the other is at the floor
    found = _tie(("flat", 1000.0, {"Mn1": 3.5, "Mn2": 0.0}),
                 ("b", 1000.0, {"Mn1": 0.0, "Mn2": 3.5}),
                 esd=lambda m: 0.01 if m else None)
    assert found.message.startswith("class 0: 2 places")
    assert "|m(Mn1) + m(Mn2)| = 3.50" in found.message


def test_the_sum_and_difference_are_quoted_only_where_every_assignment_has_them():
    """|m_a ± m_b| is what the pattern measures only where the tied assignments
    share it: computed at each from its own components, in its own cell."""
    # the same quadrature sum, not the same sum and difference
    found = _tie(("flat", 1000.0, _TRUTH),
                 ("b", 1000.2, {"Mn1": 2.524, "Mn2": 2.524}))
    assert "|m(" not in found.message
    assert "Mn1 2.52 to 3.50, Mn2 0.70 to 2.52 μ_B" in found.message
    # two components that swap apart from each other: three assignments of
    # different sizes, one sum and one difference (3, 0, 0) ± (1, 0, 2)
    found = _tie(("a", 1000.0, {"Mn1": (3.0, 0, 2.0), "Mn2": (1.0, 0, 0)}),
                 ("b", 1000.1, {"Mn1": (1.0, 0, 2.0), "Mn2": (3.0, 0, 0)}),
                 ("c", 1000.2, {"Mn1": (1.0, 0, 0), "Mn2": (3.0, 0, 2.0)}))
    assert found.message.startswith("class 0: 3 places")
    assert "| = 4.47 and " in found.message and "| = 2.83 μ_B" in found.message
    # sizes that agree only within wide esds are given as the range they span,
    # and never with an instruction to quote them: they carry no esd
    found = _tie(("flat", 1000.0, _TRUTH),
                 ("b", 1000.2, {"Mn1": 1.0, "Mn2": 3.5}), esd=0.2)
    assert ("Within 3 combined esds they agree on the vector sum |m(Mn1) + m(Mn2)| = 4.20 to 4.50 "
            "and difference |m(Mn1) − m(Mn2)| = 2.50 to 2.80 μ_B" in found.message)
    assert "No esd is given" in found.message
    # two components that swap apart, as above
    found = _tie(("a", 1000.0, {"Mn1": (3.0, 0, 2.0), "Mn2": (1.0, 0, 0)}),
                 ("b", 1000.1, {"Mn1": (1.0, 0, 2.0), "Mn2": (3.0, 0, 0)}))
    # the list is what the starts reached, never said to be complete: the
    # fourth, (3, 0, 0) with (1, 0, 2), fits as well and is not on it
    assert "only places a start reached are known" in found.message
    # on oblique axes the components are not lengths: (3, 0, 0) and (0, 1, 0)
    # at γ = 120° give √7 and √13, not √10 twice
    found = _tie(("a", 1000.0, {"Mn1": (3.0, 0, 0), "Mn2": (0, 1.0, 0)}),
                 ("b", 1000.1, {"Mn1": (1.0, 0, 0), "Mn2": (0, 3.0, 0)}),
                 cell=(5.0, 5.0, 8.0, 90.0, 90.0, 120.0))
    assert ("|m(Mn1) + m(Mn2)| = 2.65 and difference |m(Mn1) − m(Mn2)| = 3.61"
            in found.message)


def test_a_tie_names_only_the_sites_that_differ():
    """A site whose |m| agrees across the tied places is not named; with more
    than two sites differing no sum or difference is quoted."""
    found = _tie(("flat", 1000.0, _TRUTH | {"Mn3": 2.0}),
                 ("swap", 1000.1, _SWAP | {"Mn3": 2.0}))
    assert found.where == _WHERE[:2]
    assert "Mn3" not in found.message

    found = _tie(("flat", 1000.0, _TRUTH | {"Mn3": 2.0}),
                 ("swap", 1000.1, {"Mn1": 0.7, "Mn2": 2.0, "Mn3": 3.5}))
    assert found.where == _WHERE[:3]
    assert "|m(" not in found.message
    assert ("Mn1 0.70 to 3.50, Mn2 0.70 to 2.00, Mn3 2.00 to 3.50 μ_B"
            in found.message)


def test_a_tie_counts_parent_sites_not_the_atoms_k_splits_them_into():
    """k ≠ 0 splits a parent site into child atoms whose moduli are tied to
    each other: a swap of two parent sites still quotes the sum and difference,
    and one parent site at two stops is no tie though two atoms differ."""
    def child(m1, m2):
        return {"Mn1_1": m1, "Mn1_2": -m1, "Mn2_1": m2, "Mn2_2": -m2}

    found = _tie(("flat", 1000.0, child(3.5, 0.7)),
                 ("swap", 1000.1, child(0.7, 3.5)), owners=("Mn1", "Mn2"))
    assert found.where == _WHERE
    assert ("Mn1 3.500 ± 0.010, Mn2 0.700 ± 0.010 μ_B (from 'flat', the lowest)"
            in found.message)
    assert ("|m(Mn1_1) + m(Mn2_1)| = 4.20 and difference |m(Mn1_1) − m(Mn2_1)| = 2.80"
            in found.message)
    # children that are not tied to each other: no child speaks for the parent,
    # and each is named by itself
    found = _tie(("flat", 1000.0, child(3.5, 0.7) | {"Mn1_2": -1.0}),
                 ("swap", 1000.1, child(0.7, 3.5) | {"Mn1_2": -1.0}),
                 owners=("Mn1", "Mn2"))
    assert "Mn1_1 3.500 ± 0.010, Mn2 0.700 ± 0.010" in found.message
    assert "span Mn1_1 0.70 to 3.50, Mn2 0.70 to 3.50 μ_B" in found.message
    found = _tie(("flat", 1000.0, child(3.5, 0.7) | {"Mn1_2": -1.0}),
                 ("swap", 1000.1, child(0.7, 3.5) | {"Mn1_2": -2.0}),
                 owners=("Mn1", "Mn2"))
    assert "|m(" not in found.message
    # a known limit: a swap between two children of one parent site is silent
    assert _tie(("flat", 1000.0, {"Mn1_1": 3.5, "Mn1_2": 0.7}),
                ("swap", 1000.1, {"Mn1_1": 0.7, "Mn1_2": 3.5}),
                owners=("Mn1",)) is None
    # an esd missing on one child at one place raises nothing
    assert _tie(("flat", 1000.0, child(3.5, 0.7)),
                ("swap", 1000.1, child(0.7, 3.5)),
                ("c", 1000.2, child(2.0, 2.2)), owners=("Mn1", "Mn2"),
                esd={"Mn1_1": None, "Mn1_2": 0.01, "Mn2_1": 0.01,
                     "Mn2_2": 0.01}) is not None
    assert _tie(("flat", 1000.0, child(3.5, 1.0)),
                ("b", 1000.1, child(3.0, 1.0)), owners=("Mn1", "Mn2")) is None


# ------------------------------------------- which classes the row speaks for

def test_only_the_classes_the_solve_leaves_in_play_are_judged():
    """``_in_play`` (ruled 2026-12-23): the winner and what is tied with it, or
    on a budget abstention the leader and the rivals its reason names."""
    from rietx.strategy.magnetic import SOLVE_TIE_DELTA_BIC, _in_play, _rank
    from tests.test_magnetic_solve import _short, _trial

    def classes(*trials):
        _ordered, tied, _verdict, reason = _rank(list(trials), SOLVE_TIE_DELTA_BIC)
        found = [t.class_index for t in
                 _in_play(list(trials), tied, SOLVE_TIE_DELTA_BIC)]
        return sorted(found), reason

    def trial(index, bic, **kw):
        return _trial(index, delta_bic=bic, r_mag=0.1, free=1, bns=f"1.{index}",
                      **kw)

    # solved: the winner alone, not a rejected or an unsupported class
    assert classes(trial(0, 900.0), trial(1, 40.0),
                   trial(2, 950.0, supported=False))[0] == [0]
    # a tie: every class in it
    assert classes(trial(0, 900.0), trial(1, 898.0), trial(2, 40.0))[0] == [0, 1]
    # a budget abstention: the leader and the rival named, not one far behind
    found, reason = classes(trial(0, 900.0), trial(3, 895.0),
                            _short(trial(1, 1200.0)), _short(trial(2, 100.0)))
    assert found == [0, 1] and "class 1" in reason and "class 2" not in reason
    # a rival with no eligible leader; and nothing to solve
    assert classes(_short(trial(1, 1200.0)))[0] == [1]
    assert classes(trial(0, -30.0))[0] == []


@pytest.mark.slow
def test_a_preferred_subgroup_s_refit_is_judged(monkeypatch):
    """``MAGNETIC_SUBGROUP_PREFERRED`` tells the caller to choose between two
    groups, so a tie among the places the subgroup's own refit stopped is
    reported, and is said to be that refit's.  The audit is run on the two-site
    set with the class standing in for its own subgroup, and a winner whose χ²
    is put 20 % above the ranking's so that the refit beats it."""
    from rietx.strategy import magnetic as solve
    from tests import test_magnetic_solve as T

    instrument = T.neutron()
    truth = T.candidate_named("P n m a", T.MN_SITE, (0, 0, 0), T.A_TYPE_BNS)
    ops, cent = truth.group.xyz_strings()
    data = T.simulate(T.two_site(
        m1=Moment.from_values((3.5, 0.0, 0.0), "Mn3+"),
        m2=Moment.from_values((0.7, 0.0, 0.0), "Mn3+"),
        magnetic=MagneticSymmetry(operations=list(ops),
                                  centerings=list(cent))), instrument)
    fitted = T.nuclear_fit(T.two_site(), data, instrument)
    solution = rx.solve_magnetic(fitted, data, sites=["Mn1", "Mn2"], ion="Mn3+")
    winner = solution.best
    stats = winner._result.statistics
    worse = winner._result.model_copy(update={"statistics": stats.model_copy(
        update={"chi2": 1.2 * winner.minima[0].chi2
                / (stats.n_points - stats.n_free_parameters)})})
    winner = replace(winner, _result=worse)
    monkeypatch.setattr(solve, "_maximal_subgroups",
                        lambda _w, _c: [(4, (truth.label,), truth, "Mn1")])
    plan = rx.RefinementPlan(stages=[
        rx.Stage(name, list(paths)) for name, paths in
        zip(solve.SOLVE_STAGE_NAMES, solve.SOLVE_STAGE_PATHS)],
        closing_window_tol=None)
    _audits, _note, diagnostics = solve._descend(
        T.two_site(), winner, truth, [], [(0, "Mn1", "Mn3+"), (1, "Mn2", "Mn3+")],
        {}, plan, solution._instrument, data, None, solve.SOLVE_TIE_DELTA_BIC,
        True, reference_counts={4: 100.0})

    preferred, tie = diagnostics
    assert preferred.code == "MAGNETIC_SUBGROUP_PREFERRED"
    assert tie.code == "MOMENT_MINIMA_TIED"
    assert tie.message.startswith("class 4: 2 places"), tie.message
    assert "the refit MAGNETIC_SUBGROUP_PREFERRED compares" in tie.message
    assert "The trial's moments" not in tie.message


@pytest.mark.slow
def test_an_unseparated_k_s_best_class_is_judged(monkeypatch):
    """Where ``K_VECTOR_UNSEPARATED`` leaves the runner-up k open, its best class
    is in play too.  A pair (1/2, 1/2, 0) apart in P 4/m m m, true at
    k = (0, 0, 1/2), with the
    satellite arm made to offer the equivalent (0, 0, -1/2) beside it, which
    fits as well; ``k_tie_width`` decides whether the two count as separated."""
    import rietx.report.satellites as satellites
    from rietx.crystallography.magnetic.isotropy import candidates
    from rietx.crystallography.magnetic.supercell import magnetic_supercell
    from rietx.report.schemas import SatelliteCandidate, SatelliteEvidence
    from tests import test_magnetic_solve as T

    def pair() -> rx.Phase:
        return rx.Phase(
            name="pair", space_group="P 4/m m m", cell=T._cell(4.0, 4.0, 7.7),
            atoms=[T._atom("Mn1", "Mn", (0.0, 0.0, 0.0)),
                   T._atom("Mn2", "Mn", (0.5, 0.5, 0.0)),
                   T._atom("O1", "O", (0.5, 0.5, 0.21)),
                   T._atom("O2", "O", (0.5, 0.0, 0.13))])

    instrument = T.neutron()
    truth = candidates("P 4/m m m", (0.0, 0.0, 0.0), (0, 0, "1/2"))[0]
    child = magnetic_supercell(pair(), truth, magnetic_species=["Mn1", "Mn2"],
                               ion={"Mn1": "Mn3+", "Mn2": "Mn3+"},
                               magnitude=1.0).phase
    child = child.model_copy(update={"atoms": [
        a if a.moment is None else a.model_copy(update={
            "moment": Moment.from_values(
                tuple((3.5 if a.label.startswith("Mn1") else 0.7) * v
                      for v in a.moment.values()), "Mn3+")})
        for a in child.atoms]})
    data = T.simulate(child, instrument)
    fitted = T.nuclear_fit(pair(), data, instrument)
    offers = [SatelliteCandidate(
        k=list(k), name=name, vector=f"({', '.join(k)})", n_satellites=11,
        matched=11, matched_fraction=1.0, worst_offset_deg=offset)
        for name, k, offset in (("k1", ("0", "0", "1/2"), 0.100),
                                ("k2", ("0", "0", "-1/2"), 0.181))]
    evidence = SatelliteEvidence(
        phase_index=0, radiation="neutron", n_residual_peaks=20,
        n_unexplained=20, excess_on_nuclear_lines=0,
        excess_on_absent_lattice_lines=0, generator="test_fake",
        candidates=offers, note="two k's offered for the test")
    monkeypatch.setattr(satellites, "analyse_satellites",
                        lambda *a, **k: [evidence])

    def warned(k_tie_width):
        solution = rx.solve_magnetic(fitted, data, sites=["Mn1", "Mn2"],
                                     ion="Mn3+", k_tie_width=k_tie_width)
        assert solution.verdict == "solved" and len(solution.k_trials) == 2
        return ("K_VECTOR_UNSEPARATED" in [d.code for d in solution.diagnostics],
                {d.message.split(": ")[0] for d in solution.diagnostics
                 if d.code == "MOMENT_MINIMA_TIED"},
                f"class {solution.best.class_index} "
                f"(k = ({', '.join(solution.k)}))")

    # separated (no gap is below -1): the winner's class alone
    unseparated, names, best = warned(-1.0)
    assert not unseparated and names == {best}
    unseparated, names, best = warned(10.0)
    assert unseparated and best in names
    assert names == {"class 0 (k = (0, 0, 1/2))", "class 0 (k = (0, 0, -1/2))"}
