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

from dataclasses import replace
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
#: the module's fixtures are fits: every test that reads one carries this
SHARED = pytest.mark.xdist_group("magnetic-left-out")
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


def compare(data, cut=(), limits=None, instrument=None):
    """Both models refitted on what is kept, and the rival's difference."""
    data = data.model_copy(update={"excluded_regions": list(cut)})
    trials = []
    for index, (bns, moment) in enumerate(
            [(A_TYPE_BNS, (3.5, 0.0, 0.0)), (RIVAL_BNS, (0.0, 0.0, 3.0))]):
        stated_model = rx.Structure(phases=[model(bns, moment)])
        ref = rx.Refinement(stated_model.model_copy(deep=True),
                            instrument or neutron(), history=False)
        result = ref.fit(data, two_theta_limits=limits, plan=rx.RefinementPlan(
            stages=[rx.Stage("moment", ["phases.*.scale", "instrument.background.c*",
                                        "phases.*.atoms.*.moment.dof0"])]))
        trials.append(SimpleNamespace(status="refined", class_index=index,
                                      _refinement=ref, _result=result,
                                      _stated=stated_model))
    return trials, rival_differences(trials, trials[0], data, limits)


@pytest.fixture(scope="module")
def cut_on_the_line(pattern):
    return compare(pattern, [ON_THE_LINE])


@SHARED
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


@SHARED
def test_the_parts_add_up_to_the_total_largest_first(cut_on_the_line):
    apart = cut_on_the_line[1][1]
    parts = [r.left_out for r in apart.reflections]
    assert sum(parts) == pytest.approx(apart.left_out, rel=1e-12)
    assert parts == sorted(parts, reverse=True)


@SHARED
def test_the_fitted_number_is_the_fits_own_curves_and_sigma(cut_on_the_line):
    """The models are evaluated again over the whole pattern; on the fitted
    channels they are the curves the two results carry, background taken off."""
    (lead, rival), apart = cut_on_the_line
    a, b = (np.asarray(t._result.y_calc) - np.asarray(t._result.y_background)
            for t in (lead, rival))
    direct = float(np.sum(((b - a) / lead._result.sig()) ** 2))
    assert apart[1].fitted == pytest.approx(direct, rel=0.01)
    assert apart[1].n_fitted == a.size


def with_known_sigma(trials, below):
    """The sum over the channels under ``below``, σ from the simulated curve."""
    a, b = (np.asarray(rx.Refinement(t._refinement.fitted_structure, neutron())
                       .predict(GRID)) for t in trials)
    truth = np.asarray(rx.Refinement(rx.Structure(
        phases=[model(A_TYPE_BNS, (3.5, 0.0, 0.0))]), neutron()).predict(GRID))
    cut = GRID < below
    return np.sum((b - a)[cut] ** 2 / (truth + BACKGROUND)[cut])


@SHARED
def test_the_left_out_number_against_the_known_sigma(pattern, cut_on_the_line):
    """The cut's σ is modelled; the counts were drawn from a known curve, so the
    same sum with that curve's σ is the answer.  Within 15 %:
    the σ² beside the cut is a median over the 1° there, 20 channels of about 40
    counts, so it scatters by about 5 %, and this is three times that."""
    (lead, rival), apart = cut_on_the_line
    grid = rx.PatternData(two_theta=GRID.tolist(), intensity=[0.0] * len(GRID))
    curves = [np.asarray(rx.Refinement(t._refinement.fitted_structure, neutron())
                         .predict(GRID)) for t in (lead, rival)]
    truth = np.asarray(rx.Refinement(rx.Structure(
        phases=[model(A_TYPE_BNS, (3.5, 0.0, 0.0))]), neutron()).predict(GRID))
    inside = (grid.tt() >= ON_THE_LINE[0]) & (grid.tt() <= ON_THE_LINE[1])
    want = np.sum((curves[1] - curves[0])[inside] ** 2
                  / (truth + BACKGROUND)[inside])
    assert apart[1].left_out == pytest.approx(want, rel=0.15)


@SHARED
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


@SHARED
def test_a_channel_dropped_for_its_sigma_counts_as_left_out(
        pattern, cut_on_the_line):
    """σ = 0 in the file takes the channel out of the fit with no region
    declared, and hides the line just as well."""
    data = with_channels(pattern, ON_THE_LINE, 0.0, 0.0)
    got = compare(data)[1][1]
    assert got == cut_on_the_line[1][1]


@SHARED
def test_two_theta_limits_count_as_left_out(pattern):
    start = LINE_010 + 1.0
    limits = compare(pattern, limits=(start, float(GRID[-1])))[1][1]
    region = compare(pattern, [(float(GRID[0]), start - 1e-6)])[1][1]
    assert limits.n_left_out == int(np.sum(GRID < start))
    assert limits.reflections[0].hkl == (0, 1, 0)
    assert limits.left_out == pytest.approx(region.left_out, rel=1e-6)


@SHARED
def test_a_pattern_fitted_whole_reports_nothing(pattern):
    assert compare(pattern)[1] == {}


@SHARED
def test_a_background_the_cut_leaves_free_is_not_in_the_number(pattern):
    """Two fits of one model whose backgrounds differ by a lot in the cut."""
    data = pattern.model_copy(update={"excluded_regions": [ON_THE_LINE]})
    (lead, _rival), _ = compare(pattern, [ON_THE_LINE])
    other = lead._refinement.fitted_instrument.model_copy(deep=True)
    other.background.coefficients[-1].value += 1e4
    twin = SimpleNamespace(
        status="refined", class_index=1, _result=lead._result,
        _stated=lead._stated,
        _refinement=SimpleNamespace(
            fitted_structure=lead._refinement.fitted_structure,
            fitted_instrument=other))
    apart = rival_differences([lead, twin], lead, data, None)[1]
    assert apart.left_out == apart.fitted == 0.0 and apart.reflections == ()


def test_one_line_under_two_hkl_is_one_line():
    """A primitive cube and the same crystal on a doubled cell list each line
    under different indices.  The two differ in B alone, so every line's part is
    small and named once, in the leader's cell."""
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

    def trial(index, structure):
        return SimpleNamespace(
            status="refined", class_index=index, _result=result,
            _stated=structure, _refinement=SimpleNamespace(
                fitted_structure=structure,
                fitted_instrument=ref.fitted_instrument))

    lead, twin = (trial(i, rx.Structure(phases=[p]))
                  for i, p in [(0, small), (7, doubled)])
    apart = rival_differences([lead, twin], lead, data, None)[7]
    assert sum(r.left_out for r in apart.reflections) == pytest.approx(apart.left_out)
    real = [r for r in apart.reflections if r.left_out > 1e-9 * apart.left_out]
    assert {r.hkl for r in real} == {(1, 1, 1), (2, 0, 0)}, real
    assert {r.cell_of for r in real} == {0}


@SHARED
@pytest.mark.parametrize("share", [0.0, 0.3], ids=["dead", "shadowed"])
def test_a_bad_channel_kept_beside_the_cut_does_not_set_its_sigma(pattern, share):
    """Limits placed one channel too low, on the edge of a beam stop.

    Against the σ of the curve the counts were drawn from, at the fit's own
    models.  The bad channel stays in the fit, whose background it pulls down by
    a quarter near the edge, and the σ law reads that background: hence 35 %.
    A scale read off the bad channel alone is 18 to 50 times out.
    """
    start = LINE_010 + 1.0
    first = float(GRID[GRID >= start][0])
    bad = with_channels(pattern, (first, first),
                        share * pattern.y()[GRID >= start][0])
    trials, apart = compare(bad, limits=(start, float(GRID[-1])))
    assert apart[1].left_out == pytest.approx(
        with_known_sigma(trials, start), rel=0.35)


@SHARED
def test_a_declared_peak_in_the_cut_is_counted_in_its_sigma(pattern):
    """A declared line on the deciding one raises the counts there, and σ."""
    from rietx.schemas.instrument import PeakComponent

    x = pattern.tt()
    width = 0.35
    sigma = width / 2.3548
    peak = 20000.0 / (sigma * np.sqrt(2.0 * np.pi)) * np.exp(
        -0.5 * ((x - LINE_010) / sigma) ** 2)
    data = rx.PatternData(two_theta=x.tolist(),
                          intensity=(pattern.y() + peak).tolist())
    instrument = neutron()
    instrument.extra_components = [PeakComponent.model_validate({
        "center": {"value": LINE_010, "min": LINE_010 - 0.5, "max": LINE_010 + 0.5},
        "area": {"value": 20000.0},
        "fwhm": {"value": width, "min": 0.1, "max": 1.0}, "eta": {"value": 0.0}})]
    trials, apart = compare(data, [ON_THE_LINE], instrument=instrument)
    a, b = (np.asarray(rx.Refinement(t._refinement.fitted_structure, neutron())
                       .predict(GRID)) for t in trials)
    inside = (x >= ON_THE_LINE[0]) & (x <= ON_THE_LINE[1])
    want = np.sum((b - a)[inside] ** 2 / (a + BACKGROUND + peak)[inside])
    assert apart[1].left_out == pytest.approx(want, rel=0.35)


@pytest.mark.parametrize("name", ["counts", "scaled", "background taken off",
                                  "coverage falls with angle"])
def test_sigma_in_a_cut_is_the_fitted_channels_law(name):
    """A strong line under a cut, σ known: the law finds it from outside.

    σ interpolated across the cut would be the background's, a sixth of the
    right one at the line's top here.  One dead channel each side of the cut,
    zero counts and the floor's σ, changes nothing.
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
    true = np.sqrt(var)
    var = var.copy()
    beside = np.flatnonzero(out)[[0, -1]] + [-1, 1]
    var[beside] = var.min() / 100.0
    got = sigma_left_out(x[~out], y[~out], np.sqrt(var[~out]), x[out], y[out])
    np.testing.assert_allclose(got, true[out], rtol=0.1)
    assert true[out].max() > 4.0 * true[~out][np.abs(x[~out] - 60.0) < 2.5].max()


# ------------------------------------------------------------ in the solve

@pytest.fixture(scope="module")
def nuclear(pattern):
    data = pattern.model_copy(update={"excluded_regions": [ON_THE_LINE]})
    ref = rx.Refinement(rx.Structure(phases=[perovskite()]), neutron())
    ref.fit(data, plan=NUCLEAR_PLAN)
    return ref, data


@pytest.mark.slow
@SHARED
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
    # the caveat lives in RivalDifference and the manual, not in every printout
    assert "harmless" not in text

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
def test_a_line_two_classes_list_differently_is_judged_whole():
    """A cube with k = (½, 0, 0): the leader's child is tetragonal and the
    rival's orthorhombic, so one nuclear line is one reflection in one list and
    two in the other.  Both classes agree on it; the line beside it is the
    magnetic one, and has to come first."""
    from rietx.strategy.magnetic import _supercell
    from tests.test_magnetic_solve import _atom, _cell

    def cube(moment=None, magnetic=None):
        atoms = [("Mn1", "Mn", (0, 0, 0)), ("Ni1", "Ni", (0.5, 0.5, 0.5)),
                 ("Ni2", "Ni", (0.5, 0.5, 0)), ("Ni3", "Ni", (0.5, 0, 0)),
                 ("O1", "O", (0.25, 0.25, 0.25))]
        return rx.Phase(name="cube", space_group="P m -3 m",
                        cell=_cell(9.0, 9.0, 9.0),
                        atoms=[_atom(n, s, xyz, moment=moment if n == "Mn1" else None)
                               for n, s, xyz in atoms],
                        magnetic_symmetry=magnetic)

    k = ("1/2", 0, 0)
    instrument = rx.Instrument.constant_wavelength_neutron(1.54, fwhm_deg=0.40)
    first = list(solve_module._isotropy.candidates("P m -3 m", (0, 0, 0), k))[0]
    statement, _used = _supercell(cube(), first, species=["Mn1"],
                                  ions={"Mn1": "Mn3+"}, magnitude=3.0,
                                  nuclear_group="parent")
    data = simulate(statement.phase, instrument).model_copy(
        update={"excluded_regions": [(30.0, 31.2)]})
    ref = rx.Refinement(rx.Structure(phases=[cube()]), instrument)
    ref.fit(data, plan=NUCLEAR_PLAN)
    s = rx.solve_magnetic(ref, data, k=k, sites=["Mn1"], ion="Mn3+")
    groups = {t._structure.phases[0].space_group for t in s.trials
              if t.status == "refined"}
    assert len(groups) > 1, groups      # the case is the case it is meant to be
    (apart,) = [t.from_leader for t in s.trials if t.from_leader is not None]
    lines = apart.reflections
    assert len({round(r.two_theta, 2) for r in lines}) == len(lines)
    assert lines[0].two_theta == pytest.approx(30.16, abs=0.05)
    # the nuclear line at 29.74° is the same in both; its tail reaches the cut
    assert sum(r.left_out for r in lines if abs(r.two_theta - 29.74) < 0.05
               ) < 0.02 * apart.left_out


@pytest.mark.slow
def test_a_mixed_position_is_judged_as_one_and_compared_in_the_cut():
    """Mn and Fe half and half on one position, the deciding line cut: each
    row carries the position's verdict (issue #1692) and each rival its
    distance from the leader in the cut (#2542)."""
    from tests.test_magnetic_solve import _atom

    def mixed(moments=(None, None), magnetic=None):
        phase = perovskite(magnetic=magnetic)
        mn, fe = (_atom(f"{el}1", el, MN_SITE, moment=m)
                  for el, m in zip(("Mn", "Fe"), moments, strict=True))
        mn.occ.value = fe.occ.value = 0.5
        phase.atoms[1:2] = [mn, fe]
        return phase

    ions = {"Mn1": "Mn3+", "Fe1": "Fe3+"}
    ops, cent = candidate_named("P n m a", MN_SITE, (0, 0, 0),
                                A_TYPE_BNS).group.xyz_strings()
    truth = mixed([rx.Moment.from_values((m, 0.0, 0.0), ion)
                   for m, ion in zip((3.5, 2.5), ions.values(), strict=True)],
                  rx.MagneticSymmetry(operations=list(ops), centerings=list(cent)))
    data = simulate(truth, neutron(), background=BACKGROUND).model_copy(
        update={"excluded_regions": [ON_THE_LINE]})
    ref = rx.Refinement(rx.Structure(phases=[mixed()]), neutron())
    ref.fit(data, plan=NUCLEAR_PLAN)
    plan = rx.RefinementPlan(stages=[rx.Stage("moments", [
        "phases.*.scale", "instrument.background.c*",
        "phases.*.atoms.*.moment.dof*"])])
    s = rx.solve_magnetic(ref, data, k=(0, 0, 0), sites=list(ions), ion=ions,
                          plan=plan)

    refined = [t for t in s.trials if t.status == "refined"]
    assert s.best is not None and s.best.bns_number == A_TYPE_BNS
    for t in refined:
        # one position: both rows share one moment and one verdict
        assert [bool(m.cosited_with) for m in t.moments] == [True, True]
        assert len({(m.cosited_magnitude, m.supported) for m in t.moments}) == 1
    assert s.best.moments[0].cosited_magnitude == pytest.approx(3.0, abs=0.05)
    # the class with no moment at all is compared too, and never leads
    assert any(not t.supported for t in refined)
    assert s.best.from_leader is None
    rivals = [t for t in refined if t is not s.best]
    assert rivals and all(t.from_leader.leader == s.best.class_index
                          and t.from_leader.reflections[0].hkl == (0, 1, 0)
                          for t in rivals), s.caveats


def test_the_printed_line_says_whose_cell_and_which_emission_line():
    from rietx.strategy.left_out import ReflectionDifference, RivalDifference
    from tests.test_magnetic_solve import _solution, _trial

    rows = (ReflectionDifference((0, 1, 0), 0, 17.93, 60.0, 0, "Al"),
            ReflectionDifference((2, 0, 1), 0, 48.91, 30.0, 1, "p"),
            ReflectionDifference((0, 2, 0), 1, 18.02, 10.0, 0, "p"))
    rival = replace(_trial(1, delta_bic=10.0, r_mag=0.5, free=1),
                    from_leader=RivalDifference(0, 100.0, 7.0, 40, 2400, rows))
    solution = replace(_solution((_trial(0, delta_bic=90.0, r_mag=0.1, free=1), rival),
                                 (0,), "solved", "r"), phase="p")
    text = str(solution)
    assert "class 1: 100 in the channels left out, 7 in the fitted" in text
    assert "(0 1 0) of phase Al at 17.93 deg (60)" in text
    assert "of phase p" not in text
    assert "(2 0 1) of class 1's cell at 48.91 deg (30)" in text
    assert "(0 2 0), emission line 1, at 18.02 deg (10)" in text


@pytest.mark.slow
@pytest.mark.parametrize("beside", [None, "Al", "tetragonal"])
def test_a_supercell_solve_never_names_the_solved_phase_as_another(beside):
    """At k ≠ 0 a trial's phase is a supercell with a name of its own.  The
    printed line compared that name with the parent's, so every line of the
    solved phase read "of phase tetragonal (a,b,2c;0,0,0)"."""
    from tests import test_magnetic_k_trials as K
    from tests import test_solve_keeps_phases as P

    truth = K.candidates("P 4/m m m", (0.0, 0.0, 0.0), (0, 0, "1/2"))[0]
    child = K.magnetic_supercell(K.tetragonal(), truth, magnetic_species=["Mn1"],
                                 ion={"Mn1": "Mn3+"}, magnitude=3.0).phase
    # beside it, aluminium, under the solved phase's own name once
    other = [] if beside is None else [
        P.aluminium(0.3).model_copy(update={"name": beside})]
    data = P.pattern([child, *other]).model_copy(
        update={"excluded_regions": [(37.5, 40.0), (61.0, 64.0)]})
    ref = P.fitted([K.tetragonal(), *other], data)
    solution = rx.solve_magnetic(ref, data, sites=["Mn1"], ion="Mn3+",
                                 k=(0, 0, "1/2"))
    lines = [r for t in solution.trials if t.from_leader is not None
             for r in t.from_leader.reflections]
    assert lines
    named = {r.phase for r in lines}
    assert solution.phase == "tetragonal"
    assert solution.phase in named
    assert named - {solution.phase} <= {
        None: set(), "Al": {"Al"}, "tetragonal": {"tetragonal (phases.1)"}}[beside]
    text = str(solution)
    assert "largest left out: (1 0 1) at 38.8" in text
    assert "of phase tetragonal at" not in text and "2c;0,0,0" not in text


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
    # 3427 against 723, and 77 against 3898 (macOS arm64)
    assert pair.left_out > 2.0 * pair.fitted, pair
    assert flat.left_out < 0.1 * flat.fitted, flat
    assert {r.hkl for r in pair.reflections[:2]} == {(2, 1, 0), (0, 1, 2)}
