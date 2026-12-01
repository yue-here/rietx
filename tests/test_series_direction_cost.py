"""WP-1453, option 1 — each pattern's cost in both directions, once per pattern.

``SeriesResult.direction_costs`` (writer ``sequential._direction_costs``)
puts the forward and backward chains' least-squares costs side by side, one
row per pattern beside the ``direction_gaps`` rows, and says which is lower
and by how much (ruled by the maintainer 2026-11-21 on PR #1594).

The fixture is issue #267's two-basin construction as WP-1420 builds it: a Cu
``F m -3 m`` parent and its ``I 4/m m m`` subgroup, present from p004 at 0.15
of the parent's scale, the subgroup started at the group-subgroup identity
point.  The helpers below are **copied from PR #1401's
``tests/test_identity_point_seed.py``** (unmerged on 2026-11-30) and its
``tests/repro_1420.py`` series builder, and may be deduplicated once it
merges.  Two noise draws of the 0.15 series, with the true distortion's sign
reversed (sign −1), measured on main ``1be51bedf`` (darwin arm64, ``[dev]``):

- draw 20260904 **disagrees** (on darwin arm64; the fixture takes the first
  draw of ``DRAWS`` that does, whatever the platform): from p004 the forward chain sits on the true
  side and the backward chain, whose cold start at p007 left the identity
  point the wrong way, on the other; the forward S_y is lower there by 5.4 to
  7.0 % (307 to 386 in χ² units, at χ²_red ≈ 1);
- draw 3 **agrees** (likewise, the first draw that does): both chains on one side, the two costs within 0.06 in
  χ² units at every present pattern.
"""
from __future__ import annotations

import math

import numpy as np
import pytest

import rietx as rx
from rietx.schemas.common import Parameter
from rietx.schemas.instrument import BackgroundChebyshev, Dispersion
from rietx.schemas.results import Statistics
from rietx.schemas.sequential import DirectionCost, SeriesEntry, SeriesResult
from rietx.schemas.structure import Atom, Cell, Phase, Structure
from rietx.sequential import _direction_costs

#: the module fixture's two series stay on one worker (tests/CLAUDE.md
#: § Shared fixtures and xdist groups)
pytestmark = pytest.mark.xdist_group("series-direction-cost")

# --- copied from PR #1401's tests/test_identity_point_seed.py -------------
WAVELENGTH = 0.4139
A_PARENT = 3.6150
GRID = np.arange(4.0, 32.0 + 1e-9, 0.005)
#: c/(a√2) − 1 ≈ 1.5 t, so 4e-3 here is issue #267's 6.0e-3
TRUE_TET = 4.0e-3
PLAN = rx.RefinementPlan(stages=[
    rx.Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
    rx.Stage("cell", ["phases.*.cell.*"]),
    rx.Stage("strain", ["phases.*.lor_strain"]),
])


def _cell(a: float, c: float) -> Cell:
    """A plan replaces the vary flags (WP-1208), so only the bounds are declared."""
    return Cell(a=Parameter(value=a, min=0.95 * a, max=1.05 * a),
                b=Parameter(value=a),
                c=Parameter(value=c, min=0.95 * c, max=1.05 * c),
                alpha=Parameter(value=90.0), beta=Parameter(value=90.0),
                gamma=Parameter(value=90.0))


def _phase(name: str, group: str, a: float, c: float, scale: float) -> Phase:
    return Phase(
        name=name, space_group=group, cell=_cell(a, c),
        atoms=[Atom(label="Cu", species="Cu", x=Parameter(value=0.0),
                    y=Parameter(value=0.0), z=Parameter(value=0.0),
                    biso=Parameter(value=0.5, min=0.0, max=10.0))],
        scale=Parameter(value=scale, min=0.0),
        lor_strain=Parameter(value=2e-3, min=0.0, max=0.5, unit="deg"))


def _subgroup(scale: float, tet: float) -> Phase:
    """The bct cell of the fcc parent, ``tet`` off the identity point."""
    return _phase("subgroup_I4mmm", "I 4/m m m",
                  A_PARENT * (1.0 - tet / 2.0) / math.sqrt(2.0),
                  A_PARENT * (1.0 + tet), scale)


def _parent(scale: float) -> Phase:
    return _phase("parent_Fm-3m", "F m -3 m", A_PARENT, A_PARENT, scale)


def _instrument():
    ins = rx.Instrument.debye_scherrer(wavelength=WAVELENGTH)
    ins.source.dispersion = Dispersion()  # declared, not inherited (root CLAUDE.md)
    ins.profile.w.value = 2.0e-3
    ins.profile.x.value = 5.0e-3
    ins.background = BackgroundChebyshev(
        coefficients=[Parameter(value=v) for v in (400.0, -60.0, 20.0)])
    return ins
# --- end of the copy -------------------------------------------------------


ONSET, N_PATTERNS = 4, 8
FRACTION = 0.15
LABELS = [f"p{k:03d}" for k in range(N_PATTERNS)]
#: the true distortion's sign in both series: the subgroup's true side is ``-``
SIGN = -1
#: Which basin the forward chain lands in is chaotic: the same draw
#: disagrees on darwin arm64 and agrees on Linux py3.11 (CI, 2026-11-30, run
#: 46540380867), and the other way round for draw 3.  The fixture therefore
#: takes the first draw of this list that disagrees and the first that agrees,
#: on whatever platform it runs, in the order measured on darwin arm64 (so
#: there the first of each is taken and nothing else is fitted).
DRAWS = (20260904, 3, 2, 6, 1, 4, 7, 8, 9)


def _series(draw: int) -> SeriesResult:
    """PR #1401's ``repro_1420.series`` and ``chains`` for one draw, both ways."""
    truth = Structure(phases=[_parent(1.0), _subgroup(0.0, SIGN * TRUE_TET)])
    y = rx.Refinement(truth, _instrument(), history=False).predict(GRID)
    s_parent = 4.0e4 / float(np.max(y) - np.min(y))
    truth.phases[0].scale.value = s_parent
    rng = np.random.default_rng(draw)
    patterns = []
    for k in range(N_PATTERNS):
        truth.phases[1].scale.value = FRACTION * s_parent if k >= ONSET else 0.0
        y = rx.Refinement(truth, _instrument(), history=False).predict(GRID)
        counts = rng.poisson(np.maximum(y, 0.0)).astype(float)
        patterns.append(rx.PatternData(
            two_theta=GRID.tolist(), intensity=counts.tolist(),
            sigma=np.sqrt(np.maximum(counts, 1.0)).tolist()))
    start = Structure(phases=[_parent(0.9 * s_parent),
                              _subgroup(0.02 * s_parent, 0.0)])
    return rx.SequentialRefinement(start, _instrument(), carry=("*",),
                                   history=False).fit(
        patterns, plan=PLAN, direction="both", labels=LABELS)


def _side(entry: SeriesEntry) -> str:
    """``+``/``-`` past ±1e-3 in c/(a√2) − 1, ``0`` near the identity point,
    ``h`` where the subgroup's cell was held (repro_1420's ``side``)."""
    p = {q.path: q.value for q in entry.parameters}
    if "phases.1.cell.a" not in p:
        return "h"
    t = p["phases.1.cell.c"] / (p["phases.1.cell.a"] * math.sqrt(2.0)) - 1.0
    return "+" if t > 1e-3 else "-" if t < -1e-3 else "0"


@pytest.fixture(scope="module")
def runs() -> dict[str, SeriesResult]:
    found: dict[str, SeriesResult] = {}
    for draw in DRAWS:
        series = _series(draw)
        fwd, bwd = _by_label(series), _by_label(series.backward)
        sides = [{_side(fwd[lab]), _side(bwd[lab])} for lab in LABELS[ONSET:]]
        if all(s == {"+", "-"} for s in sides):
            found.setdefault("disagreeing", series)
        elif all(len(s) == 1 and "h" not in s for s in sides):
            found.setdefault("agreeing", series)
        if len(found) == 2:
            return found
    pytest.fail(f"none of draws {DRAWS} gave both an agreeing and a disagreeing "
                f"series on this platform: found {sorted(found)}")


def _by_label(series: SeriesResult) -> dict[str, SeriesEntry]:
    return {e.label: e for e in series.entries}


def _own_cost(entry: SeriesEntry) -> float:
    st = entry.statistics
    return st.chi2 * max(st.n_points - st.n_free_parameters, 1)


def test_one_row_per_pattern_beside_the_gaps(runs):
    """Once per pattern, never once per path: the ruling's placement."""
    for series in runs.values():
        assert series.direction_gaps                      # the rows it sits beside
        rows = series.direction_costs
        assert sorted(c.label for c in rows) == LABELS
        assert {c.label: c.index for c in rows} == {e.label: e.index
                                                     for e in series.entries}
        # largest relative gap first
        sizes = [abs(c.gap_over_lower) for c in rows]
        assert sizes == sorted(sizes, reverse=True)
        # the reverse chain is one level, and compares nothing of its own
        assert series.backward.direction_costs is None


def test_the_two_costs_are_each_chains_own(runs):
    """A projection of ``series.entries`` and ``series.backward``, nothing
    re-derived: each cost is the chain's own S_y, the gap their signed
    difference, and the counts and rungs the entries' own."""
    for series in runs.values():
        fwd, bwd = _by_label(series), _by_label(series.backward)
        for c in series.direction_costs:
            fe, be = fwd[c.label], bwd[c.label]
            assert c.forward == _own_cost(fe)
            assert c.backward == _own_cost(be)
            assert c.gap == c.forward - c.backward
            assert c.gap_over_lower == c.gap / min(c.forward, c.backward)
            assert c.lower == ("forward" if c.gap < 0 else "backward")
            assert (c.forward_n_free, c.backward_n_free) == (
                fe.statistics.n_free_parameters, be.statistics.n_free_parameters)
            assert (c.forward_rung, c.backward_rung) == (fe.rung, be.rung)


def test_where_the_chains_disagree_the_lower_cost_pass_is_named(runs):
    """WP-1453's acceptance: at each disagreeing pattern the series result
    names the pass with the lower cost and quotes both costs.

    Fails on a tree without the field.  On this draw the two chains sit on
    opposite sides of the identity point from the onset, the forward one on
    the true side, and its S_y is the lower by several percent.
    """
    series = runs["disagreeing"]
    fwd, bwd = _by_label(series), _by_label(series.backward)
    rows = {c.label: c for c in series.direction_costs}
    true_side = "-" if SIGN < 0 else "+"
    disagreeing = [lab for lab in LABELS[ONSET:]
                   if {_side(fwd[lab]), _side(bwd[lab])} == {"+", "-"}]
    assert disagreeing == LABELS[ONSET:], (
        f"the fixture no longer disagrees: forward "
        f"{''.join(_side(fwd[lab]) for lab in LABELS[ONSET:])}, backward "
        f"{''.join(_side(bwd[lab]) for lab in LABELS[ONSET:])}")
    for lab in disagreeing:
        row = rows[lab]
        right = "forward" if _side(fwd[lab]) == true_side else "backward"
        assert row.lower == right, (lab, row)
        assert row.forward_n_free == row.backward_n_free     # one model, so comparable
        # far past the agreeing series' gaps: several percent of S_y
        assert abs(row.gap_over_lower) > 1e-2, (lab, row)
    # and the summary names the field on its one line
    top = series.direction_costs[0]
    assert top.label in disagreeing
    line = next(ln for ln in str(series).splitlines() if "cost gap" in ln)
    assert line.strip().startswith(f"largest forward-backward cost gap: {top.label} "
                                   f"{top.lower} lower by")
    assert line.endswith("(series.direction_costs)")


def test_an_agreeing_series_differs_by_noise(runs):
    """The positive arm: two chains in one basin give a gap under one χ²
    unit per χ²_red (the Δχ² that moves one parameter by its esd), so the
    rows do not name one pass whatever the fit.  The disagreeing draw's
    gaps are hundreds of those units."""
    agreeing = runs["agreeing"]
    fwd, bwd = _by_label(agreeing), _by_label(agreeing.backward)
    rows = {c.label: c for c in agreeing.direction_costs}
    for lab in LABELS[ONSET:]:
        assert _side(fwd[lab]) == _side(bwd[lab]) != "h"
        row = rows[lab]
        assert row.forward_n_free == row.backward_n_free
        assert abs(row.gap) < fwd[lab].statistics.chi2, (lab, row)
    far = {c.label: c for c in runs["disagreeing"].direction_costs}
    for lab in LABELS[ONSET:]:
        assert abs(far[lab].gap) > 100 * runs["disagreeing"].entries[
            LABELS.index(lab)].statistics.chi2


def test_a_stored_series_without_the_field_reads_none(runs):
    """Additive and defaulted (schema 0.63): an older document loads and
    says "not recorded", never an empty comparison."""
    stored = runs["agreeing"].model_dump(mode="json")
    assert stored["direction_costs"]
    del stored["direction_costs"]
    assert SeriesResult.model_validate(stored).direction_costs is None
    again = SeriesResult.model_validate_json(runs["agreeing"].model_dump_json())
    assert again.direction_costs == runs["agreeing"].direction_costs


# --- the writer on hand-built chains: the edges no fit reaches cheaply ------

def _stats(chi2: float, n: int = 100, p: int = 4) -> Statistics:
    return Statistics(rwp=0.1, rp=0.1, rexp=0.1, chi2=chi2, gof=1.0,
                      n_points=n, n_free_parameters=p)


def _chain(*rows: tuple[int, str, Statistics | None], rung="warm") -> SeriesResult:
    return SeriesResult(entries=[SeriesEntry(index=i, label=lab, statistics=st, rung=rung)
                                 for i, lab, st in rows])


def test_patterns_are_paired_by_label_never_by_position():
    """A backward chain missing a pattern is one entry shorter from there on;
    pairing by position would compare p2 with p1."""
    forward = _chain((0, "p0", _stats(1.0)), (1, "p1", _stats(2.0)),
                     (2, "p2", _stats(3.0)))
    backward = _chain((0, "p0", _stats(1.0)), (2, "p2", _stats(1.5)),
                      rung="cold")
    rows = {c.label: c for c in _direction_costs(forward, backward)}
    assert set(rows) == {"p0", "p2"}
    p2 = rows["p2"]
    assert (p2.forward, p2.backward) == (3.0 * 96, 1.5 * 96)
    assert p2.gap == 1.5 * 96 and p2.gap_over_lower == 1.0
    assert p2.lower == "backward"
    assert (p2.forward_rung, p2.backward_rung) == ("warm", "cold")
    assert rows["p0"].lower == "equal" and rows["p0"].gap == 0.0
    # the larger relative gap first
    assert [c.label for c in _direction_costs(forward, backward)] == ["p2", "p0"]


def test_an_unmeasured_or_incomparable_cost_is_none_never_zero():
    """No statistics, or a non-finite χ²: no cost.  Different channel counts: both costs quoted,
    no gap, since two sums over different channels are not one quantity.
    Different free-parameter counts: the gap stands, both counts beside it."""
    forward = _chain((0, "a", None), (1, "b", _stats(1.0, n=100)),
                     (2, "c", _stats(1.0, p=7)), (3, "d", _stats(float("nan"))))
    backward = _chain((0, "a", _stats(1.0)), (1, "b", _stats(1.0, n=90)),
                      (2, "c", _stats(1.2, p=4)), (3, "d", _stats(1.0)))
    rows = {c.label: c for c in _direction_costs(forward, backward)}
    a, b, c, d = rows["a"], rows["b"], rows["c"], rows["d"]
    # a diverged attempt's non-finite chi2 is no cost, and names no chain
    assert (d.forward, d.backward, d.gap, d.lower) == (None, 96.0, None, None)
    assert a.forward is None and a.backward == 96.0
    assert (a.gap, a.gap_over_lower, a.lower, a.forward_n_free) == (None, None, None, None)
    assert (b.forward, b.backward) == (96.0, 86.0)
    assert (b.gap, b.gap_over_lower, b.lower) == (None, None, None)
    assert c.lower == "forward" and (c.forward_n_free, c.backward_n_free) == (7, 4)
    # rows with no size sort after every number
    assert [r.label for r in _direction_costs(forward, backward)][0] == "c"
    assert isinstance(c, DirectionCost)
