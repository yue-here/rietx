"""How far two magnetic models differ in the channels a fit left out (#2542).

One simulated pattern (an A-type perovskite, moments along a) and two models of
it, moments along a (62.448) and along c (62.441), each refitted on the channels
that were kept.  The known answers: the counts were drawn from a known curve, so
σ in a cut is known; the parts must add up to the total; and what the cut
channels hold, dead or alive, must not reach the number.  The public pattern is
LaMnO₃ at 50 K, whose tutorial names the pair of lines that separates the two
groups (``test_acceptance_magnetic_lamno3.PAIR``).
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

import rietx as rx
from rietx.strategy import magnetic as solve_module
from rietx.strategy.left_out import rival_differences, sigma_left_out
from tests.test_magnetic_solve import (
    A_TYPE_BNS,
    GRID,
    LAMBDA_CW,
    MN_SITE,
    NUCLEAR_PLAN,
    candidate_named,
    neutron,
    perovskite,
    simulate,
    stated,
)

RIVAL_BNS = "62.441"
BACKGROUND = 40.0
#: (0 1 0), forbidden to the nuclei, is where the two directions differ most
LINE_010 = 2.0 * np.degrees(np.arcsin(LAMBDA_CW / (2.0 * 7.70)))
ON_THE_LINE = (LINE_010 - 1.0, LINE_010 + 1.0)
#: the same width, where neither model draws a line
ON_FLAT = (LINE_010 + 2.2, LINE_010 + 4.2)


def model(bns, moment):
    return stated(perovskite, candidate_named("P n m a", MN_SITE, (0, 0, 0), bns),
                  moment)


@pytest.fixture(scope="module")
def pattern():
    return simulate(model(A_TYPE_BNS, (3.5, 0.0, 0.0)), neutron(),
                    background=BACKGROUND)


def with_channels(data, where, values, sigma=None):
    """``data`` with other counts (and σ) inside ``where``."""
    x, y = data.tt(), data.y().copy()
    inside = (x >= where[0]) & (x <= where[1])
    y[inside] = values
    s = None
    if sigma is not None:
        s = data.sig()
        s[inside] = sigma
        s = s.tolist()
    return rx.PatternData(two_theta=x.tolist(), intensity=y.tolist(), sigma=s)


def compare(data, cut=(), limits=None):
    """Both models refitted on what is kept, and the rival's difference."""
    data = data.model_copy(update={"excluded_regions": list(cut)})
    trials = []
    for index, (bns, moment) in enumerate(
            [(A_TYPE_BNS, (3.5, 0.0, 0.0)), (RIVAL_BNS, (0.0, 0.0, 3.0))]):
        ref = rx.Refinement(rx.Structure(phases=[model(bns, moment)]), neutron(),
                            history=False)
        result = ref.fit(data, two_theta_limits=limits, plan=rx.RefinementPlan(
            stages=[rx.Stage("moment", ["phases.*.scale", "instrument.background.c*",
                                        "phases.*.atoms.*.moment.dof0"])]))
        trials.append(SimpleNamespace(status="refined", class_index=index,
                                      _refinement=ref, _result=result))
    return trials, rival_differences(trials, trials[0], data, limits)


@pytest.fixture(scope="module")
def cut_on_the_line(pattern):
    return compare(pattern, [ON_THE_LINE])


def test_a_cut_on_the_deciding_line_shows_and_a_flat_one_does_not(
        pattern, cut_on_the_line):
    _trials, apart = cut_on_the_line
    on_line = apart[1]
    flat = compare(pattern, [ON_FLAT])[1][1]
    assert on_line.n_left_out == flat.n_left_out > 0
    assert on_line.left_out > 0.5 * on_line.fitted, on_line
    assert flat.left_out < 1e-6 * flat.fitted, flat
    assert on_line.reflections[0].hkl == (0, 1, 0)
    assert on_line.reflections[0].two_theta == pytest.approx(LINE_010, abs=0.05)
    assert on_line.leader == 0 and set(apart) == {1}


def test_the_parts_add_up_to_the_total_largest_first(cut_on_the_line):
    apart = cut_on_the_line[1][1]
    parts = [r.left_out for r in apart.reflections]
    assert sum(parts) == pytest.approx(apart.left_out, rel=1e-12)
    assert parts == sorted(parts, reverse=True)


def test_the_fitted_number_is_the_fits_own_curves_and_sigma(cut_on_the_line):
    """The models are evaluated again over the whole pattern; on the fitted
    channels they are the curves the two results carry, background taken off."""
    (lead, rival), apart = cut_on_the_line
    a, b = (np.asarray(t._result.y_calc) - np.asarray(t._result.y_background)
            for t in (lead, rival))
    direct = float(np.sum(((b - a) / lead._result.sig()) ** 2))
    assert apart[1].fitted == pytest.approx(direct, rel=0.01)
    assert apart[1].n_fitted == a.size


def test_the_left_out_number_against_the_known_sigma(pattern, cut_on_the_line):
    """The cut's σ is modelled; the counts were drawn from a known curve, so the
    same sum with that curve's σ is the answer.  Within 35 %: the two channels
    beside the cut hold 40 counts each, so the σ² they scale the law by scatters
    by 16 %/√2 = 11 % in the middle of the cut, and this is three times that."""
    (lead, rival), apart = cut_on_the_line
    grid = rx.PatternData(two_theta=GRID.tolist(), intensity=[0.0] * len(GRID))
    curves = [np.asarray(rx.Refinement(t._refinement.fitted_structure, neutron())
                         .predict(GRID)) for t in (lead, rival)]
    truth = np.asarray(rx.Refinement(rx.Structure(
        phases=[model(A_TYPE_BNS, (3.5, 0.0, 0.0))]), neutron()).predict(GRID))
    inside = (grid.tt() >= ON_THE_LINE[0]) & (grid.tt() <= ON_THE_LINE[1])
    want = np.sum((curves[1] - curves[0])[inside] ** 2
                  / (truth + BACKGROUND)[inside])
    assert apart[1].left_out == pytest.approx(want, rel=0.35)


@pytest.mark.parametrize("values, sigma", [
    (0.0, None), (1e6, None), (0.0, 0.0), (0.0, 1e-3)],
    ids=["dead", "hot", "dead, σ = 0 in the file", "dead, tiny σ in the file"])
def test_what_the_cut_channels_hold_never_reaches_the_number(
        pattern, cut_on_the_line, values, sigma):
    """Dead channels carry √0 floored at 1 as their σ, which would make the
    number hundreds of times too large; no content of the cut may move it."""
    data = with_channels(pattern, ON_THE_LINE, values, sigma)
    got = compare(data, [ON_THE_LINE])[1][1]
    assert got == cut_on_the_line[1][1]


def test_a_channel_dropped_for_its_sigma_counts_as_left_out(
        pattern, cut_on_the_line):
    """σ = 0 in the file takes the channel out of the fit with no region
    declared, and hides the line just as well."""
    data = with_channels(pattern, ON_THE_LINE, 0.0, 0.0)
    got = compare(data)[1][1]
    assert got == cut_on_the_line[1][1]


def test_two_theta_limits_count_as_left_out(pattern):
    start = LINE_010 + 1.0
    limits = compare(pattern, limits=(start, float(GRID[-1])))[1][1]
    region = compare(pattern, [(float(GRID[0]), start - 1e-6)])[1][1]
    assert limits.n_left_out == int(np.sum(GRID < start))
    assert limits.reflections[0].hkl == (0, 1, 0)
    assert limits.left_out == pytest.approx(region.left_out, rel=1e-9)


def test_a_pattern_fitted_whole_reports_nothing(pattern):
    assert compare(pattern)[1] == {}


def test_a_background_the_cut_leaves_free_is_not_in_the_number(pattern):
    """Two fits of one model whose backgrounds differ by a lot in the cut."""
    data = pattern.model_copy(update={"excluded_regions": [ON_THE_LINE]})
    (lead, _rival), _ = compare(pattern, [ON_THE_LINE])
    other = lead._refinement.fitted_instrument.model_copy(deep=True)
    other.background.coefficients[-1].value += 1e4
    twin = SimpleNamespace(
        status="refined", class_index=1, _result=lead._result,
        _refinement=SimpleNamespace(
            fitted_structure=lead._refinement.fitted_structure,
            fitted_instrument=other))
    apart = rival_differences([lead, twin], lead, data, None)[1]
    assert apart.left_out == apart.fitted == 0.0 and apart.reflections == ()


def test_one_hkl_in_two_cells_is_two_reflections():
    """A primitive cube and the same crystal on a doubled cell: (1 0 0) of one
    is (2 0 0) of the other, so each row says whose cell its hkl is in."""
    from tests.test_magnetic_solve import _atom, _cell

    def phase(a, sites, biso):
        return rx.Phase(name="cube", space_group="P m -3 m", cell=_cell(a, a, a),
                        atoms=[_atom(f"Mn{i}", "Mn", xyz, biso=biso)
                               for i, xyz in enumerate(sites)])

    small = phase(4.0, [(0, 0, 0)], 0.4)
    doubled = phase(8.0, [(0, 0, 0), (0.5, 0, 0), (0.5, 0.5, 0), (0.5, 0.5, 0.5)],
                    2.4)
    # |F|² of the doubled cell is 64 times, its powder scale that much smaller
    small.scale.value, doubled.scale.value = 64.0, 1.0
    data = simulate(small, neutron(), background=BACKGROUND)
    data = data.model_copy(update={"excluded_regions": [(60.0, 80.0)]})
    ref = rx.Refinement(rx.Structure(phases=[small]), neutron(), history=False)
    result = ref.fit(data, plan=rx.RefinementPlan(
        stages=[rx.Stage("b", ["instrument.background.c*"])]))
    lead = SimpleNamespace(status="refined", class_index=0, _refinement=ref,
                           _result=result)
    twin = SimpleNamespace(
        status="refined", class_index=7, _result=result,
        _refinement=SimpleNamespace(
            fitted_structure=rx.Structure(phases=[doubled]),
            fitted_instrument=ref.fitted_instrument))
    apart = rival_differences([lead, twin], lead, data, None)[7]
    assert sum(r.left_out for r in apart.reflections) == pytest.approx(apart.left_out)
    # reflections the doubled cell alone has carry no intensity but rounding's
    by_cell = {i: {r.hkl for r in apart.reflections
                   if r.cell_of == i and r.left_out > 1e-9 * apart.left_out}
               for i in (0, 7)}
    assert by_cell[0] and by_cell[7] == {
        tuple(2 * h for h in hkl) for hkl in by_cell[0]}, by_cell


@pytest.mark.parametrize("name", ["counts", "scaled", "background taken off",
                                  "coverage falls with angle"])
def test_sigma_in_a_cut_is_the_fitted_channels_law(name):
    """A strong line under a cut, σ known: the law finds it from outside.

    σ interpolated across the cut would be the background's, a sixth of the
    right one at the line's top here.
    """
    x = np.linspace(10.0, 110.0, 2001)
    peaks = sum(h * np.exp(-0.5 * ((x - c) / 0.3) ** 2)
                for h, c in [(3000.0, 30.0), (3500.0, 60.0), (1500.0, 85.0)])
    counts = 100.0 + peaks
    y, var = {"counts": (counts, counts),
              "scaled": (0.2 * counts, 0.04 * counts),
              "background taken off": (peaks, counts + 100.0),
              "coverage falls with angle": (counts, counts * (1.0 + x / 50.0)),
              }[name]
    out = np.abs(x - 60.0) < 2.0
    got = sigma_left_out(x[~out], y[~out], np.sqrt(var[~out]), x[out], y[out])
    np.testing.assert_allclose(got, np.sqrt(var[out]), rtol=0.1)
    assert np.sqrt(var[out]).max() > 4.0 * np.sqrt(var[~out][np.abs(
        x[~out] - 60.0) < 2.5]).max()


# ------------------------------------------------------------ in the solve

@pytest.fixture(scope="module")
def nuclear(pattern):
    data = pattern.model_copy(update={"excluded_regions": [ON_THE_LINE]})
    ref = rx.Refinement(rx.Structure(phases=[perovskite()]), neutron())
    ref.fit(data, plan=NUCLEAR_PLAN)
    return ref, data


@pytest.mark.slow
@pytest.mark.xdist_group("magnetic-left-out")
def test_the_solve_reports_it_beside_each_rival_and_ranks_nothing_by_it(
        nuclear, monkeypatch):
    ref, data = nuclear
    kw = dict(sites=["Mn1"], ion="Mn3+", k=(0, 0, 0))
    s = rx.solve_magnetic(ref, data, **kw)
    assert s.best is not None and s.best.bns_number == A_TYPE_BNS
    assert s.best.from_leader is None
    rivals = [t for t in s.trials if t.status == "refined" and t is not s.best]
    assert rivals and all(t.from_leader.leader == s.best.class_index
                          for t in rivals)
    assert all(t.from_leader.reflections[0].hkl == (0, 1, 0) for t in rivals)
    text = str(s)
    assert "40 channels were left out of the fit" in text
    assert "(0 1 0) at 17.9" in text
    assert "does not show that the cut was harmless" in text

    # a failure is a caveat, and the ranking is the same without the number
    def broken(*_a, **_k):
        raise RuntimeError("planted")

    monkeypatch.setattr(solve_module, "rival_differences", broken)
    plain = rx.solve_magnetic(ref, data, **kw)
    assert [(t.class_index, t.delta_bic) for t in plain.trials] == [
        (t.class_index, t.delta_bic) for t in s.trials]
    assert plain.verdict == s.verdict and plain.reason == s.reason
    assert all(t.from_leader is None for t in plain.trials)
    assert any("RuntimeError: planted" in c for c in plain.caveats)
    assert "channels were left out of the fit" not in str(plain)


@pytest.mark.slow
@pytest.mark.xdist_group("magnetic-lamno3")
def test_lamno3_a_cut_over_the_tutorials_pair_hides_what_decides():
    """BT-1, 50 K.  Cutting the pair the tutorial tells Pn′ma′ from Pnma by puts
    most of their difference out of the fit, at the pair's own reflections; the
    same width beside it puts almost none there."""
    from rietx.crystallography.cif import structure_from_cif
    from tests.test_acceptance_magnetic_lamno3 import (
        CONTAMINANT,
        DATA,
        LIMITS,
        NUCLEAR_STAGES,
        PAIR,
        PN_MA,
        PNMA,
        _instrument,
        _plan,
    )

    def solve(cut):
        data = rx.read_pattern(DATA / "gsas2_bt1_lamno3_50K.gsas")
        data = data.model_copy(update={"excluded_regions": [CONTAMINANT, cut]})
        ref = rx.Refinement(structure_from_cif(DATA / "gsas2_bt1_lamno3.cif"),
                            _instrument(), history=False)
        ref.fit(data, plan=_plan(NUCLEAR_STAGES), two_theta_limits=LIMITS)
        s = rx.solve_magnetic(ref, data, sites=["Mn2"], ion="Mn3+", k=(0, 0, 0))
        assert s.best is not None and s.best.bns_number == PN_MA
        (rival,) = [t for t in s.trials if t.bns_number == PNMA]
        return rival.from_leader

    pair = solve(PAIR)
    flat = solve((17.5, 17.5 + PAIR[1] - PAIR[0]))
    assert pair.n_left_out == flat.n_left_out
    # 3405 against 723, and 74 against 3898 (macOS arm64)
    assert pair.left_out > 2.0 * pair.fitted, pair
    assert flat.left_out < 0.1 * flat.fitted, flat
    assert {r.hkl for r in pair.reflections[:2]} == {(2, 1, 0), (0, 1, 2)}
