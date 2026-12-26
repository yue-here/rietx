"""``RESTRAINTS_NOT_APPLIED_OUTSIDE_RIETVELD`` and its warning: a Le Bail or Pawley fit names the restraints it
left out, once, and warns where one names a parameter the fit moved (WP-2005)."""

from __future__ import annotations

import pytest

import rietx as rx
from rietx.refine import _restraints_not_applied_diagnostics
from rietx.schemas.structure import (
    BondRestraint,
    ExpressionRestraint,
    LinearRestraint,
    ValueRestraint,
)
from tests.test_fitreport_layers import _truth

pytestmark = pytest.mark.xdist_group("restraints-not-applied")

CODES = {"info": "RESTRAINTS_NOT_APPLIED_OUTSIDE_RIETVELD",
         "warning": "RESTRAINED_PATH_REFINED_OUTSIDE_RIETVELD"}
CELL = "phases.0.cell.a"
BOND = BondRestraint(atom_i="La", atom_j="B", target=3.05, sigma=0.01)
EDGE = ValueRestraint(path=CELL, target=4.157, sigma=0.001)


@pytest.fixture(scope="module")
def pattern():
    return _truth(lo=20.0, hi=60.0, step=0.04, axial=0.0)


def _plan(*globs):
    return rx.RefinementPlan(stages=[rx.Stage("all", list(globs))])


def _found(result):
    found = [d for d in result.diagnostics if d.code in CODES.values()]
    assert all(d.code == CODES[d.level] for d in found)
    return found


@pytest.mark.parametrize("mode", ["lebail", "pawley"])
@pytest.mark.parametrize("rows, level", [([BOND], "info"), ([BOND, EDGE], "warning")])
def test_a_structure_free_fit_names_the_rows_it_left_out(pattern, mode, rows, level):
    """The cell moves in every case, and a bond's atoms do not."""
    structure, ins, data = pattern
    structure = structure.model_copy(deep=True)
    structure.phases[0].restraints = list(rows)
    ref = rx.Refinement(structure, ins)
    result = ref.fit(data, mode=mode, plan=_plan("instrument.background.*", CELL))
    assert result.restraints is None
    [d] = _found(result)
    assert (d.level, d.value) == (level, len(rows))
    assert f"phases.0.restraints ({len(rows)})" in d.message
    if level == "warning":
        assert d.where == ["phases.0.restraints.1", CELL]
        assert f"phases.0.restraints.1 names {CELL}" in d.message and d.suggestion
    else:
        assert d.where == ["phases.0.restraints"] and d.suggestion is None
    # one stage and a step drawn again say the same
    assert _found(ref.run_stage(data, rx.Stage("again", [CELL]))) == [d]
    ref.checkout(ref.history.head)
    assert _found(ref.evaluate(data))[0].where[0].startswith("phases.0.restraints")


def test_a_joint_fit_names_them_once(pattern):
    structure, ins, data = pattern
    structure = structure.model_copy(deep=True)
    structure.phases[0].restraints = [EDGE]
    # a cell a later stage fixes again was refined all the same
    stages = [rx.Stage("cell", ["instrument.background.*", CELL]),
              rx.Stage("fixed", ["instrument.background.*"], turn_off=[CELL])]
    for plan in (_plan("instrument.background.*", CELL), rx.RefinementPlan(stages=stages)):
        result = rx.refine_joint([data, data], structure, [ins, ins.model_copy(deep=True)],
                                 mode="pawley", plan=plan)
        [d] = _found(result)
        assert (d.level, d.where) == ("warning", ["phases.0.restraints.0", CELL])
        assert not any(_found(p) for p in result.patterns)


def test_a_rietveld_fit_applies_them_and_says_nothing(pattern):
    structure, ins, data = pattern
    structure = structure.model_copy(deep=True)
    structure.phases[0].restraints = [EDGE]
    result = rx.Refinement(structure, ins).fit(data, plan=_plan("phases.*.scale", CELL))
    assert result.restraints is not None and not _found(result)


def test_the_level_reads_what_each_kind_of_row_names(pattern):
    """Every row that can name a path, on a path that moved and one that did not."""
    structure = pattern[0].model_copy(deep=True)
    for on, moved in ((CELL, True), ("phases.0.scale", False)):
        for row in (ValueRestraint(path=on, target=1.0, sigma=0.1),
                    LinearRestraint(terms=[(on, 1.0)], target=1.0, sigma=0.1),
                    ExpressionRestraint(expression="q", paths={"q": on}, target=1.0,
                                        sigma=0.1)):
            s = structure.model_copy(deep=True)
            value = isinstance(row, ValueRestraint)
            (s.phases[0] if value else s).restraints = [row]
            [d] = _restraints_not_applied_diagnostics(s, "pawley", {CELL})
            assert d.level == ("warning" if moved else "info")
            assert _restraints_not_applied_diagnostics(s, "rietveld", {CELL}) == []
            off = row.model_copy(update={"weight": 0.0})
            (s.phases[0] if value else s).restraints = [off]
            assert _restraints_not_applied_diagnostics(s, "pawley", {CELL}) == []


def test_a_pawley_phase_beside_a_rietveld_one_answers_for_itself(pattern):
    """The structure's own rows act there, since the fit's mode is Rietveld."""
    s = pattern[0].model_copy(deep=True)
    s.phases = [s.phases[0], s.phases[0].model_copy(
        deep=True, update={"name": "second", "intensities": "pawley"})]
    for phase in s.phases:
        phase.restraints = [BOND]
    s.restraints = [LinearRestraint(terms=[(CELL, 1.0)], target=4.157, sigma=0.01)]
    [d] = _restraints_not_applied_diagnostics(s, "rietveld", {CELL})
    assert (d.level, d.where) == ("info", ["phases.1.restraints"])
