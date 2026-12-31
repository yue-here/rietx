"""What a record says does not turn on the last digit of its input (WP-2018).

A cubic cell gives (3 3 3) and (5 1 1) one d-spacing, and a coordination shell
gives several neighbours one distance.  Computed, each pair differs by an ulp or
not at all, as the cell's last digit falls.  Rows sorted by such a value came out
in one order or the other, so two fits of one pattern printed different bond
tables and named different reflections beside one residual peak.  Each test here
moves an input by about 1e-14 and asks for the same words.
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.symmetry import (
    _order_with_ties,
    _sorted_with_ties,
    reflection_label_row,
)
from rietx.model.forward import compile_model
from rietx.model.geometry import fit_geometry_table
from rietx.optimize.identifiability import (
    exchangeability_scan,
    soft_modes,
    top_correlations,
)
from rietx.optimize.statistics import (
    _effective_shells,
    _fractions_from_census,
    _reflection_peaks,
    one_parameter_gains,
    one_parameter_shifts,
    primary_line_measured,
)
from rietx.params.vector import ParameterTable
from rietx.refine import _exchangeability_lines, _phase_agreement, _tick_rows
from rietx.report.fit_range import _Reflection, describe_outside
from rietx.report.layer0 import _nearest, _nearest_reflection
from rietx.report.localisation import _position_groups
from rietx.report.satellites import _ranked
from rietx.report.schemas import SatelliteCandidate
from rietx.report.texture import analyse_texture
from rietx.schemas.pattern import PatternData
from rietx.schemas.results import FitRange, OutsideSpan
from rietx.sequential import _largest_first
from rietx.strategy.staged import RefinementPlan, Stage
from rietx.strategy.suggest import Candidate, _by_gain, build_suggestion
from rietx.viz.snapshot import stage_ticks
from tests.test_one_window_set import FREE, _pair
from tests.test_schemas import make_lab6

A = 4.15689
CELLS = [A * (1.0 + k * 1e-14) for k in range(-12, 13)]


def _compiled(a: float, *, intensity=None):
    structure = make_lab6()
    cell = structure.phases[0].cell
    for p in (cell.a, cell.b, cell.c):
        p.value = a
    instrument = rx.Instrument.debye_scherrer(wavelength=0.7107)
    tt = np.arange(8.0, 80.0, 0.02)
    y = np.full_like(tt, 10.0) if intensity is None else intensity
    model = compile_model(structure, instrument, PatternData(
        two_theta=tt.tolist(), intensity=y.tolist()), mode="rietveld")
    table = ParameterTable(structure, instrument)
    return structure, model, table, table.decode(table.x0())


def test_a_bond_table_lists_its_rows_in_one_order():
    tables = set()
    for a in CELLS:
        structure, model, table, _values = _compiled(a)
        g = fit_geometry_table(model, table, table.x0(), structure)
        tables.add((tuple((r.atom_1, r.atom_2, r.symmetry_2) for r in g.distances),
                    tuple((r.symmetry_1, r.symmetry_3) for r in g.angles),
                    tuple((r.symmetry_1, r.symmetry_4) for r in g.torsions)))
    assert len(tables) == 1


def test_coincident_reflections_are_ticked_in_one_order():
    rows, live = set(), set()
    for a in CELLS:
        structure, model, _table, values = _compiled(a)
        _ticks, hkl, _support = _tick_rows(model, structure, values)
        rows.add(repr(hkl))
        live.add(repr([t["hkl"] for t in stage_ticks(model, values).values()]))
    assert len(rows) == len(live) == 1


def test_tick_positions_ascend_where_the_first_of_a_pair_is_an_ulp_higher(monkeypatch):
    """LaB6's 300 and 221 stood so on Linux, and ``ticks`` came out an ulp
    descending.  The pair is put there by hand, at a place whose two values
    round apart in the live view's five decimals."""
    low = 17.123455
    high = np.nextafter(low, 18.0)
    structure, model, _table, values = _compiled(A)
    where = type(model).reflection_positions
    _pos, plain = where(model, 0, values)
    d = np.asarray(model.phases[0].reflections.d)
    i = next(k for k in range(len(d) - 1) if d[k + 1] == pytest.approx(d[k], rel=1e-13))

    def nudged(self, ip, at):
        pos, hkl = where(self, ip, at)
        pos = np.array(pos)
        pos[i], pos[i + 1] = high, low
        return pos, hkl

    monkeypatch.setattr(type(model), "reflection_positions", nudged)
    ticks, hkl, _support = _tick_rows(model, structure, values)
    (live,) = stage_ticks(model, values).values()
    for shown, rows in ((ticks["LaB6"], hkl["LaB6"]), (live["two_theta"], live["hkl"])):
        assert shown == sorted(shown)
        pair = [reflection_label_row(plain[k]) for k in (i, i + 1)]
        at = rows.index(pair[0])
        assert rows[at:at + 2] == pair and shown[at:at + 2] == pytest.approx([low] * 2)
    assert ticks["LaB6"].count(low) == ticks["LaB6"].count(high) == 1


def test_a_residual_peak_names_the_first_of_two_coincident_lines():
    """From either side of the pair, and whichever of the two is an ulp higher."""
    hkl = [[2, 1, 1], [5, 1, 1], [3, 3, 3], [4, 4, 0]]
    for lo, hi in ((30.0, 30.0), (30.0, np.nextafter(30.0, 31.0)),
                   (np.nextafter(30.0, 31.0), 30.0)):
        result = SimpleNamespace(ticks={"p": [20.0, lo, hi, 40.0]},
                                 tick_hkl={"p": hkl}, axis="two_theta")
        near = _nearest_reflection(np.array([29.0, 30.0, 31.0]), result, None,
                                   "reflection_two_theta")
        assert [row["hkl"] for row in near] == [[5, 1, 1]] * 3
        assert _position_groups(np.array([20.0, lo, hi, 40.0]), [0] * 4) == [[0], [1, 2], [3]]
    assert _nearest(np.array([5.0, 5.0, 9.0]), np.array([4.0, 5.1])).tolist() == [0, 0]


def test_a_shell_of_reflections_keeps_its_members():
    fraction = np.array([1.0, 1.0, 0.0, 1.0])
    counts = {tuple(s.n_effective_observations for s in _effective_shells(
        np.array([3.0, 2.0, d, 1.0]), fraction, n_shells=2))
        for d in (2.0, np.nextafter(2.0, 3.0), np.nextafter(2.0, 1.0))}
    assert counts == {(2.0, 1.0)}


def test_axes_that_explain_nothing_keep_the_order_they_were_tried_in():
    """No texture in the data: two axes gain a rounding of χ² and no more."""
    _s, model, _t, values = _compiled(A)
    calc = np.asarray(model.evaluate(values)) + 10.0
    y = np.random.default_rng(3).poisson(calc).astype(float)
    axes = set()
    for a in CELLS[::3]:
        _s, model, _t, values = _compiled(a, intensity=y)
        (found,) = analyse_texture(model, values)
        assert not found.detected
        axes.add(tuple(c.axis for c in found.candidates))
    assert len(axes) == 1


@pytest.mark.parametrize("tol, expected", [(None, [0, 1, 3, 2]), (0.5, [0, 1, 2, 3])])
def test_order_with_ties(tol, expected):
    x = np.array([1.0 + 2e-16, 1.0, 2.3, 2.0])
    assert _order_with_ties(x, tol).tolist() == expected
    values, order = _sorted_with_ties(x)
    assert values.tolist() == sorted(x) and order.tolist() == [0, 1, 3, 2]


def test_the_reflections_a_cut_left_out_are_listed_in_one_order():
    """(3 3 3) and (5 1 1) outside the fitted range, by either's last digit."""
    grid = np.linspace(10.0, 60.0, 1001)
    data = PatternData(two_theta=grid.tolist(),
                       intensity=np.full_like(grid, 20.0).tolist())
    record = FitRange(
        file_range=(10.0, 60.0), n_file=grid.size, fitted_range=(10.0, 40.0),
        n_fitted=600, counts_file=1.0, counts_fitted=1.0,
        outside=[
        OutsideSpan(lo=40.0, hi=60.0, kind="above", n_points=400,
                    count_share=0.4)])
    orders = set()
    for nudge in (-1e-14, 0.0, 1e-14):
        pair = [_Reflection(phase="LaB6", hkl=hkl, line=0, two_theta=tt, fwhm=0.1,
                            eta=0.5)
                for hkl, tt in (((5, 1, 1), 50.0), ((3, 3, 3), 50.0 * (1.0 + nudge)))]
        (span,) = describe_outside(record, data, (10.0, 40.0), [], pair,
                                   (10.0, 60.0)).outside
        orders.add(tuple(tuple(r.hkl) for r in span.reflections))
    assert orders == {((5, 1, 1), (3, 3, 3))}


def test_equal_correlations_are_listed_in_one_order_and_cut_in_one_place():
    """Two histograms of one specimen carry one ρ each, last digits apart."""
    free = [f"p{i}" for i in range(6)]
    listed = set()
    for nudge in np.random.default_rng(0).normal(scale=1e-13, size=(25, 3)):
        corr = np.eye(6)
        for (i, j), e in zip(((0, 1), (2, 3), (4, 5)), nudge, strict=True):
            corr[i, j] = corr[j, i] = -0.8 * (1.0 + e)
        listed.add(tuple((c.path_a, c.path_b) for c in top_correlations(corr, free, 2)))
    assert listed == {(("p0", "p1"), ("p2", "p3"))}


def test_a_pairs_soft_mode_keeps_its_sign():
    """Two columns in one mode load ±0.7071; the first is the positive one."""
    rng = np.random.default_rng(1)
    a, b = rng.normal(size=(2, 50))
    leads = set()
    for nudge in rng.normal(scale=1e-13, size=25):
        jac = np.column_stack([a, a * (1.0 + nudge) + 0.1 * b + nudge * b])
        (mode,) = soft_modes(jac, ["p", "q"], k=1)
        leads.add((mode.loadings["p"] > 0, mode.loadings["q"] > 0))
    assert leads == {(True, False)}


def test_two_columns_that_are_one_share_a_partners_loading():
    """Two phases of one structure have one scale column to rounding.

    How a held candidate's loading splits between them is not in the data.
    Cut at machine rounding, the solve gave them a large opposite pair of
    loadings or none.  They now share it.
    """
    for k in range(6):
        structure = make_lab6()
        first = structure.phases[0]
        second = first.model_copy(deep=True)
        second.name = "again"
        second.scale.value = first.scale.value * 0.37
        second.cell.a.value = second.cell.b.value = second.cell.c.value = (
            first.cell.a.value * (1.0 + k * 1e-13))
        structure.phases.append(second)
        instrument = rx.Instrument.debye_scherrer(wavelength=0.7107)
        tt = np.arange(8.0, 80.0, 0.02)
        model = compile_model(structure, instrument, PatternData(
            two_theta=tt.tolist(), intensity=np.full_like(tt, 10.0).tolist()),
            mode="rietveld")
        table = ParameterTable(structure, instrument)
        table.set_vary(["phases.*.scale", "instrument.background.*"], True)
        rows = exchangeability_scan(model, table)
        assert any("phases.0.scale" in r.partners for r in rows)
        for r in rows:
            assert r.partners.get("phases.0.scale") == pytest.approx(
                r.partners.get("phases.1.scale"), rel=1e-4)


def test_lines_with_no_intensity_are_counted_in_one_way():
    """Two overlapping lines the atoms leave no intensity carry a rounding, and
    which of them stands higher is not in the data."""
    _structure, model, _table, values = _compiled(A)
    entry = _reflection_peaks(model, values)[3]
    lo, hi, peaks, d = entry
    pos, widths, _intensity, kernel = peaks[0]
    far = 20.0                      # clear of the strong line

    def empty(shift, intensity):
        return (lo + far + shift, hi + far + shift,
                [(pos + far + shift, widths, intensity, kernel)], d)

    counts = {tuple(np.round(_fractions_from_census(
        model, [entry, empty(0.0, 4.4e-29 * e1), empty(0.01, 4.4e-29 * e2)]), 9))
        for e1, e2 in ((1.0, 1.01), (1.01, 1.0), (0.3, 1.0), (1.0, 0.3))}
    assert len(counts) == 1


def test_a_line_of_no_intensity_under_a_strong_one_is_not_an_observation():
    """An extraction puts a line on exactly 0 or a rounding above it.  The
    first counted 1 whatever stood over it, and the second 0."""
    _structure, model, _table, values = _compiled(A)
    lo, hi, peaks, d = _reflection_peaks(model, values)[3]
    pos, widths, _intensity, kernel = peaks[0]
    for intensity in (0.0, 4.4e-29):
        strong, empty = _fractions_from_census(model, [
            (lo, hi, peaks, d), (lo, hi, [(pos, widths, intensity, kernel)], d)])
        assert (strong, empty) == (1.0, 0.0)


def test_candidates_of_one_gain_are_listed_in_path_order():
    """A phase's two occupancies beside its free scale are one direction with
    opposite signs, so their gains are equal and their last digits are not."""
    rng = np.random.default_rng(1)
    scale, one, other = rng.standard_normal((3, 200))
    seen = set()
    for size in (0.3, 0.7, 1.3, 3.1, 7.7):
        jac = np.column_stack([scale, one + scale, -size * one + 0.4 * scale])
        found = build_suggestion(
            jac, 0.1 * other, [0],
            [Candidate(path="phases.0.atoms.Ti.occ", index=1),
             Candidate(path="phases.0.atoms.O.occ", index=2)], chi2_red=1.0)
        seen.add(tuple(c.path for c in found.below_floor))
    assert seen == {("phases.0.atoms.O.occ", "phases.0.atoms.Ti.occ")}


def test_a_huge_gain_leaves_the_small_ones_in_order():
    """Equal is by the size of the residual, never by the largest gain."""
    rows = [SimpleNamespace(path=p, gain=g)
            for p, g in (("a", 10.0), ("b", 19.0), ("c", 1e7))]
    assert [r.path for r in _by_gain(rows, lambda r: r.path, 1.2e7)] == ["c", "b", "a"]


def test_a_column_the_free_set_holds_to_its_accuracy_has_no_gain():
    """A forward difference leaves a width column about 1e-6 of itself outside
    the free widths it is a sum of.  That is the column's error, so it is no
    gain and no twin of a candidate the data do ask for."""
    q, _ = np.linalg.qr(np.random.default_rng(2).standard_normal((400, 3)))
    free, asked, rest = q.T
    resid = 30.0 * asked + rest
    for left in (3e-7, -8e-7, 1.2e-6):
        jac = np.column_stack([free, asked, free + left * asked])
        found = build_suggestion(
            jac, resid, [0], [Candidate(path="asked", index=1),
                              Candidate(path="held", index=2)], chi2_red=1.0)
        [held] = found.non_separable
        assert (held.gain, held.gain_unbounded, held.gradient) == (0.0, 0.0, 0.0)
        assert found.best_or_none().path == "asked"
        assert one_parameter_shifts(jac, resid, [0], [(2, "held")]) == {"held": None}
    # a column that stands outside by more is measured, and is a tie
    jac = np.column_stack([free, asked, free + 1e-4 * asked])
    found = build_suggestion(
        jac, resid, [0], [Candidate(path="asked", index=1),
                          Candidate(path="held", index=2)], chi2_red=1.0)
    assert found.best_or_none() is None and len(found.groups[0].members) == 2


def test_exact_columns_do_not_widen_what_counts_as_held():
    """A Pawley block's intensities carry no difference error, so a thousand
    of them leave the cut where the few other free columns put it."""
    q, _ = np.linalg.qr(np.random.default_rng(3).standard_normal((1200, 1003)))
    free, asked = q[:, 0], q[:, 1002]
    jac = np.column_stack([free, q[:, 1:1002], free + 2e-5 * asked])
    resid, block, target = 30.0 * asked, list(range(1002)), [(1002, "p")]
    assert one_parameter_gains(jac, resid, block, target, n_exact=1001)["p"] > 800.0
    assert one_parameter_gains(jac, resid, block, target)["p"] == 0.0


def test_a_series_lists_equal_steps_in_path_order():
    """A rigid body's atoms make one step in units of one esd."""
    paths = ["C0.x", "C1.x", "C2.x", "cell.a", "y", "zero"]
    listed = set()
    for e in np.random.default_rng(4).normal(scale=2e-12, size=(25, 3)):
        sizes = [3.0 * (1 + e[0]), -3.0 * (1 + e[1]), 3.0 * (1 + e[2]),
                 3.0002, None, 0.0]
        listed.add(tuple(_largest_first(paths, sizes)))
    assert listed == {("cell.a", "C0.x", "C1.x", "C2.x", "zero", "y")}


def test_the_summary_lists_equal_exchanges_in_table_order():
    """Two atoms on like sites are given back by the free set alike."""
    shown = set()
    for e in np.random.default_rng(5).normal(scale=1e-10, size=(25, 6)):
        rows = [SimpleNamespace(held=f"B{k}.biso", r2=0.4 * (1.0 + x), partners={})
                for k, x in enumerate(e)]
        shown.add(tuple(_exchangeability_lines(SimpleNamespace(
            identifiability=SimpleNamespace(exchangeability=rows)))))
    [lines] = shown
    assert [line.split()[0] for line in lines[1:]] == [f"B{k}.biso" for k in range(5)]


def test_a_reflection_the_atoms_cancel_in_is_counted_like_any_other():
    """Two like atoms ½ ½ ½ apart: h + k + l odd cancels to 0 or to a rounding,
    and 36, 21, 27 or none of 423 lines went uncounted for the four nudges."""
    structure = make_lab6()
    phase = structure.phases[0]
    pair = [phase.atoms[0].model_copy(deep=True) for _ in range(2)]
    pair[0].label, pair[1].label = "La1", "La2"
    phase.atoms = pair
    phase.space_group = "P -1"
    ins = rx.Instrument.debye_scherrer(wavelength=0.7107)
    tt = np.arange(8.0, 60.0, 0.02)
    data = PatternData(two_theta=tt.tolist(), intensity=np.full_like(tt, 50.0).tolist())
    counts = set()
    for nudge in (0.0, 1e-16, 3e-9, 1e-7):
        for k, atom in enumerate(phase.atoms):
            atom.x.value = atom.y.value = atom.z.value = 0.2 + k * (0.5 + nudge)
        model = compile_model(structure, ins, data, mode="rietveld")
        table = ParameterTable(structure, ins)
        values = table.decode(table.x0())
        [row] = _phase_agreement(model, values, structure)
        counts.add((row.n_reflections, int(primary_line_measured(model, values, 0).sum())))
    [(n, measured)] = counts
    assert n == measured


def test_an_angle_symmetry_fixes_has_no_esd():
    """Every partial of a cubic cell's angle cancels, and each left a rounding:
    24 of 30 angles of fluorite had an esd of 6e-36°, or none, by the start."""
    ref, data = _pair(1)
    result = ref.fit(data, plan=RefinementPlan(stages=[Stage(name="all", turn_on=FREE)]))
    rows = [*result.geometry.angles, *result.geometry.torsions]
    assert rows and all(r.stderr is None for r in rows)
    assert all(r.stderr > 1e-6 for r in result.geometry.distances)


def test_two_k_with_a_line_at_one_place_keep_one_order():
    """The report named (0, 0, 1) or (1/2, 1/2, 0) best, each with 24 peaks
    matched and one worst offset, by the start's last digit."""
    def row(name, matched, offset):
        return SatelliteCandidate(
            k=["0", "0", "0"], name=name, vector="", cdml="", n_satellites=9,
            star_size=1, minus_k_distinct=False, matched=matched,
            matched_fraction=0.5, worst_offset_deg=offset)
    for nudge in (-3e-15, 0.0, 3e-15):
        got = _ranked([row("d", 0, None), row("b", 24, 0.0117 + nudge),
                       row("a", 24, 0.0117), row("c", 24, 0.0053)])
        assert [c.name for c in got] == ["c", "a", "b", "d"]
