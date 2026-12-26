"""A joint fit has the verbs a single fit has (WP-2103).

``JointRefinement`` gains ``hold``/``unhold``, ``tie``/``tie_equal``/
``untie`` (linear and ``expression=``), ``add_variable``/``remove_variable``,
``set_values`` and
``refit``.  Rows are named as ``parameters()`` prints them: a shared row bare,
a row per pattern ``pattern.<h>.``-scoped.  Each test runs the cheap two-pattern
LaB6 pair of ``test_multi_pattern`` (about 0.1-0.3 s a fit, macOS arm64).
"""

from __future__ import annotations

import dataclasses

import pytest

import rietx as rx
from rietx import JointRefinement, RefinementResult
from rietx.schemas.parametric import CoordinateTable, ParametricEquation
from rietx.schemas.structure import BondRestraint
from rietx.strategy.staged import RefinementPlan, Stage
from tests.test_coordinates import synthesize_rutile
from tests.test_multi_histogram import _cheap_joint_plan, perturbed_inputs, synthesize
from tests.test_restraints import _joint_rutile


@pytest.fixture(scope="module")
def pair():
    return [
        synthesize(0.41390, 3.0, 24.0, scale=5e-4, zero=0.006,
                   bkg=[40.0, -6.0, 1.5], seed=1),
        synthesize(0.71070, 6.0, 46.0, scale=9e-4, zero=-0.010,
                   bkg=[70.0, 5.0, -2.0], seed=2),
    ]


def _plan() -> RefinementPlan:
    return RefinementPlan(stages=[*_cheap_joint_plan().stages,
                                  Stage("adp", ["phases.*.atoms.*.biso"], max_iter=8)])


def _ref(**kw) -> JointRefinement:
    structure, instruments = perturbed_inputs()
    return JointRefinement(structure, instruments, **kw)


def _rows(ref) -> dict:
    return {r.path: r for r in ref.parameters()}


# --- hold / unhold ----------------------------------------------------------

def test_a_held_row_stays_put_and_the_blocked_glob_is_said(pair):
    """A plan that frees ``instrument.zero_shift`` leaves pattern 0's at its
    held value, records the block on the stage, and says it once."""
    ref = _ref()
    assert ref.hold("pattern.0.instrument.zero_shift") == ["pattern.0.instrument.zero_shift"]
    assert ref.hold("pattern.0.instrument.zero_shift") == []
    result = ref.fit(pair, plan=_plan(), telemetry=False)
    assert ref.fitted_instruments[0].zero_shift.value == 0.0
    assert ref.fitted_instruments[1].zero_shift.value != 0.0
    cell = next(s for s in result.stages if s.name == "cell")
    assert cell.blocked_by_hold == ["pattern.0.instrument.zero_shift"]
    (said,) = [d for d in result.diagnostics if d.code == "HOLD_BLOCKED_PLAN"]
    assert said.where == ["pattern.0.instrument.zero_shift"]
    assert _rows(ref)["pattern.0.instrument.zero_shift"].held is True
    assert ref.unhold("pattern.0.*") == ["pattern.0.instrument.zero_shift"]
    assert _rows(ref)["pattern.0.instrument.zero_shift"].held is False


def test_a_bare_hold_holds_every_pattern_and_refusals_name_their_fix():
    ref = _ref()
    assert ref.hold("instrument.zero_shift") == [
        "pattern.0.instrument.zero_shift", "pattern.1.instrument.zero_shift"]
    with pytest.raises(ValueError, match="unknown parameter path"):
        ref.hold("instrument.zero_shfit")
    with pytest.raises(ValueError, match="not held by this refinement"):
        ref.unhold("phases.0.cell.a")


# --- tie / tie_equal / untie --------------------------------------------------

def test_tie_equal_ties_each_pattern_to_its_own_source(pair):
    """WP-1325's WO₃ protocol on LaB6: each site's B a row per pattern, the
    sites tied together in each pattern, so one refined B per pattern."""
    ref = _ref(declare=rx.Declaration(per_pattern=["phases.0.atoms.*.biso"]))
    assert ref.tie_equal("phases.0.atoms.*.biso") == ["phases.0.atoms.B.biso"]
    rows = _rows(ref)
    for h in (0, 1):
        tie = rows[f"pattern.{h}.phases.0.atoms.B.biso"].tie
        assert tie.user is True
        assert tie.terms == [(f"pattern.{h}.phases.0.atoms.La.biso", 1.0)]
    result = ref.fit(pair, plan=_plan(), telemetry=False)
    assert result.status == "converged"
    got = {p.path: p.value for p in result.parameters}
    for h in (0, 1):
        assert got[f"pattern.{h}.phases.0.atoms.B.biso"] == got[f"pattern.{h}.phases.0.atoms.La.biso"]
    assert got["pattern.0.phases.0.atoms.La.biso"] != got["pattern.1.phases.0.atoms.La.biso"]
    assert ref.untie("phases.0.atoms.*") == ["phases.0.atoms.B.biso"]
    assert _rows(ref)["pattern.0.phases.0.atoms.B.biso"].tie is None


def test_a_tie_after_a_joint_pawley_fit_is_accepted_and_held_through_the_next(pair):
    """#2484's joint case: the tie is judged by the table, never the last
    fit's mode, and a joint Pawley fit neither moves nor reports the pair."""
    paths = ["phases.0.atoms.La.biso", "phases.0.atoms.B.biso"]
    ref = _ref()
    ref.fit(pair, mode="pawley", plan=_cheap_joint_plan(), telemetry=False)
    assert ref.tie_equal(paths) == paths[1:]
    start = [_rows(ref)[p].value for p in paths]
    result = ref.fit(pair, mode="pawley", plan=_plan(), telemetry=False)
    assert [_rows(ref)[p].value for p in paths] == start
    assert not set(paths) & {p.path for p in result.parameters}
    fitted = ref.fit(pair, plan=_plan(), telemetry=False)
    got = {p.path: p.value for p in fitted.parameters}
    assert got[paths[0]] == got[paths[1]] != start[0]


@pytest.mark.parametrize(("target", "source", "fragment"), [
    ("phases.0.atoms.B.biso", "pattern.1.phases.0.atoms.La.biso", "one pattern's row"),
    ("pattern.0.phases.0.atoms.B.biso", "pattern.1.phases.0.atoms.La.biso", "different patterns"),
    ("phases.0.cell.a", "phases.0.atoms.La.biso", "row per pattern too"),
    ("phases.0.cell.b", "phases.0.cell.a", "symmetry"),
    ("pattern.0.phases.0.cell.a", "phases.0.atoms.La.biso", "name it bare"),
])
def test_a_tie_across_patterns_is_refused_naming_declare(target, source, fragment):
    ref = _ref(declare=rx.Declaration(per_pattern=["phases.0.atoms.La.biso",
                                                 "phases.0.atoms.B.biso"]))
    with pytest.raises(ValueError, match=fragment):
        ref.tie(target, source)
    assert ref.mtable.user_ties == {}


def test_a_variable_carries_a_tied_group_and_a_glob_on_the_group_frees_it(pair):
    ref = _ref()
    assert ref.add_variable("B", 0.5, min=0.0) == "vars.B"
    ref.tie_equal("phases.0.atoms.*.biso", source="vars.B")
    result = ref.fit(pair, plan=_plan(), telemetry=False)
    assert "vars.B" in result.stages[-1].freed
    got = {p.path: p for p in result.parameters}
    assert got["vars.B"].stderr > 0
    assert got["phases.0.atoms.La.biso"].value == got["vars.B"].value
    with pytest.raises(ValueError, match="already exists"):
        ref.add_variable("B", 1.0)


def test_a_fixed_variable_stays_where_it_was_put(pair):
    ref = _ref()
    ref.add_variable("B", 0.45, vary=False, min=0.0)
    ref.tie_equal("phases.0.atoms.*.biso", source="vars.B")
    result = ref.fit(pair, plan=_plan(), telemetry=False)
    assert "vars.B" not in result.stages[-1].freed
    assert _rows(ref)["vars.B"].value == 0.45


def test_an_expression_tie_runs_once_per_pattern_and_keeps_the_refusals(pair):
    ref = _ref(declare=rx.Declaration(per_pattern=["phases.0.atoms.*.biso"]))
    ref.add_variable("b", 0.4, min=0.0)
    assert ref.tie("phases.0.atoms.B.biso", expression="b + 0.1") == "phases.0.atoms.B.biso"
    rows = _rows(ref)
    for h in (0, 1):
        assert rows[f"pattern.{h}.phases.0.atoms.B.biso"].value == pytest.approx(0.5)
        assert rows[f"pattern.{h}.phases.0.atoms.B.biso"].tie.expression == "b + 0.1"
    result = ref.fit(pair, plan=_plan(), telemetry=False)
    got = {p.path: p.value for p in result.parameters}
    assert got["pattern.1.phases.0.atoms.B.biso"] == pytest.approx(got["vars.b"] + 0.1)
    with pytest.raises(ValueError, match="not a declared variable"):
        ref.tie("phases.0.atoms.La.biso", expression="nope + 1")
    with pytest.raises(ValueError, match=r"add_variable\('w', value\)"):
        ref.tie("phases.0.atoms.La.biso", expression="2 * instrument.profile.w")
    with pytest.raises(ValueError, match="reads no variable"):
        ref.tie("phases.0.atoms.La.biso", expression="0.3")
    with pytest.raises(TypeError, match="not both"):
        ref.tie("phases.0.atoms.La.biso", "vars.b", expression="b")


# --- set_values -------------------------------------------------------------

def test_set_values_writes_by_row_name_and_refuses_before_any_write():
    ref = _ref()
    ref.set_values({"phases.0.cell.a": 4.157, "pattern.1.instrument.zero_shift": 0.002})
    rows = _rows(ref)
    assert rows["phases.0.cell.a"].value == 4.157
    assert rows["phases.0.cell.b"].value == 4.157          # the dependent follows
    assert rows["pattern.1.instrument.zero_shift"].value == 0.002
    assert ref.mtable.structures[1].phases[0].cell.a.value == 4.157
    for values, fragment in (({"instrument.zero_shift": 0.0}, "name one"),
                             ({"pattern.0.phases.0.cell.a": 4.0}, "name it bare"),
                             ({"phases.0.cell.b": 4.0}, "affine tie"),
                             ({"phases.0.cell.a": 4.1, "nope": 1.0}, "unknown")):
        with pytest.raises(ValueError, match=fragment):
            ref.set_values(values)
        assert _rows(ref)["phases.0.cell.a"].value == 4.157


# --- refit ------------------------------------------------------------------

def _max_move(before: RefinementResult, after: RefinementResult) -> float:
    esd = {p.path: p.stderr for p in before.parameters}
    assert [p.path for p in after.parameters] == list(esd)
    return max(abs(q.value - p.value) / esd[p.path]
               for p, q in zip(before.parameters, after.parameters, strict=True)
               if esd[p.path])


def test_a_converged_fit_restarted_stops_in_one_stage_and_moves_nothing(pair):
    """The WP's bar: one stage, nothing moved by more than 0.01 esd, in
    process and from a result saved to JSON and read into a new object.
    Measured (macOS arm64): one iteration, 0.0 esd both ways."""
    ref = _ref()
    first = ref.fit(pair, plan=_plan(), telemetry=False)
    again = ref.refit(pair, telemetry=False)
    assert [s.name for s in again.stages] == ["restart"]
    assert again.stages[0].window_area_tol == first.stages[-1].window_area_tol
    assert _max_move(first, again) < 0.01
    saved = RefinementResult.model_validate_json(first.model_dump_json())
    fresh = _ref()
    restarted = fresh.refit(pair, result=saved, telemetry=False)
    assert [s.name for s in restarted.stages] == ["restart"]
    assert _max_move(first, restarted) < 0.01


def test_a_restart_from_moved_values_comes_back(pair):
    """The positive arm: a restart that cannot move would pass the bar too."""
    ref = _ref()
    first = ref.fit(pair, plan=_cheap_joint_plan(), telemetry=False)
    a = first.parameter("phases.0.cell.a")
    ref.set_values({"phases.0.cell.a": a.value + 50 * a.stderr})
    again = ref.refit(pair, telemetry=False)
    assert again.stages[0].n_iterations > 1
    assert abs(again.parameter("phases.0.cell.a").value - a.value) < 0.01 * a.stderr


def test_refit_refuses_a_plan_and_a_missing_start(pair):
    with pytest.raises(ValueError, match="fit\\(\\) first"):
        _ref().refit(pair)
    with pytest.raises(TypeError, match="call fit"):
        _ref().refit(pair, plan="mccusker_default")


# --- the form test meets a tie onto a variable (WP-1964's inherited case) ----

@pytest.mark.xdist_group("parametric-expression")
def test_a_tie_onto_an_expression_variable_drops_that_pattern_from_the_form_test():
    """A formula's form test leaves out a pattern where a variable reaches a
    row no formula writes (``usable`` in ``multi._parametric_form_tests``).
    Tying pattern 4's background onto ``vars.c0`` makes that predicate False
    there.  Measured (macOS arm64): 5 patterns and 3 dof untied, 4 and 2 tied."""
    from tests.test_parametric_expression import _ramp
    from tests.test_sequential import A0, RAMP, _start_models

    temps = [300.0, 525.0, 750.0, 975.0, 1200.0]
    patterns = _ramp([A0 * (1.0 + RAMP * (t - 300.0) / 100.0) for t in temps], seed=40)
    forms = []
    for tie in (False, True):
        structure, ins = _start_models()
        start = structure.phases[0].cell.a.value
        ref = JointRefinement(
            structure, [ins] * len(temps),
            declare=rx.Declaration(
                shared=["instrument.zero_shift", "instrument.profile.*"],
                parametric=[ParametricEquation(name="a", target="phases.0.cell.a",
                                               basis="expression",
                                               expression="c0 + c1*(T - 750)/450")]),
            coordinates=CoordinateTable(columns={"T": temps}, units={"T": "K"}),
            variables={"c0": rx.Parameter(value=start, vary=True),
                       "c1": rx.Parameter(value=0.0, vary=True)})
        if tie:
            bg = _rows(ref)["pattern.4.instrument.background.c0"].value
            ref.tie("pattern.4.instrument.background.c0", "vars.c0", offset=bg - start)
        result = ref.fit(patterns, plan="mccusker_default", telemetry=False)
        assert result.status == "converged"
        (form,) = result.parametric_form
        forms.append((form.n_patterns, form.tied.dof))
    assert forms == [(5, 3), (4, 2)]


# --- review findings (2026-11-17) ---------------------------------------------

def test_a_tie_on_a_size_row_is_written_in_each_patterns_units():
    """A shared size coefficient is stored in each pattern's units (WP-1131):
    the tie must be too, or the two patterns describe two crystallites."""
    ref = _ref()
    mt = ref.mtable
    scales = [mt.value_scales[h].get("phases.0.lor_size", 1.0) for h in (0, 1)]
    assert scales[0] == 1.0 and scales[1] != 1.0       # two wavelengths
    ref.add_variable("L", 0.05, min=0.0)
    ref.tie("phases.0.lor_size", "vars.L", offset=0.01)
    for h in (0, 1):
        assert mt._entry(h, "phases.0.lor_size").value == pytest.approx(0.06 * scales[h])
    assert _rows(ref)["phases.0.lor_size"].value == pytest.approx(0.06)
    with pytest.raises(ValueError, match="each pattern's own units"):
        ref.tie("phases.0.gauss_size", expression="L * 2")


def test_unhold_takes_back_a_bare_hold_of_rows_per_pattern():
    ref = _ref()
    ref.hold("instrument.zero_shift")
    assert ref.unhold("instrument.zero_shift") == [
        "pattern.0.instrument.zero_shift", "pattern.1.instrument.zero_shift"]
    assert not ref.mtable.rows_with_setting(False)


def _said(record) -> list[str]:
    return [str(w.message) for w in record if issubclass(w.category, UserWarning)]


@pytest.mark.parametrize("verb", ["hold", "unhold", "untie"])
def test_a_glob_verb_warns_for_a_pattern_matching_no_row(verb):
    """Round 3, item 1 (#1643): ``Refinement.hold`` warns for a glob that
    matches no parameter, and the joint verbs returned ``[]`` in silence, so a
    misspelt glob held nothing while the row refined.  Each of ``hold``,
    ``unhold`` and ``untie`` warns, at the caller, naming the pattern and
    ``JointRefinement.parameters()``, bare and ``pattern.<h>.``-scoped."""
    ref = _ref()
    for glob in ("instrument.zero_shfit*", "pattern.0.instrument.zero_shfit*",
                 "phases.9.*"):
        with pytest.warns(UserWarning, match="matches no parameter") as record:
            assert getattr(ref, verb)(glob) == []
        (message,) = _said(record)
        assert repr(glob) in message
        assert "JointRefinement.parameters() lists every path" in message
        assert record[0].filename == __file__


def test_unhold_and_untie_stay_silent_on_rows_that_are_not_held_or_tied(recwarn):
    """The positive control: a pattern naming rows, none of them held or tied,
    answers ``[]`` without a word, so a repeated sweep is quiet.  After the
    verb has taken the rows back, the same call matches the register no more
    and still says nothing (the register's names count as known)."""
    ref = _ref(declare=rx.Declaration(per_pattern=["phases.0.atoms.*.biso"]))
    assert ref.unhold("instrument.zero_*") == []
    assert ref.untie("phases.0.atoms.*") == []
    ref.hold("instrument.zero_*")
    assert ref.hold("instrument.zero_*") == []
    ref.unhold("instrument.zero_*")
    assert ref.unhold("instrument.zero_*") == []
    ref.tie_equal("phases.0.atoms.*.biso")
    ref.untie("phases.0.atoms.*")
    assert ref.untie("phases.0.atoms.*") == []
    assert _said(recwarn) == []


def test_tie_equal_refuses_an_unknown_literal_when_another_glob_matches():
    """Round 3, item 2 (#1643): the group dropped a misspelt literal when a
    glob beside it matched, and tied the rest.  It now refuses, as
    ``Refinement.tie_equal`` does, and ties nothing."""
    ref = _ref(declare=rx.Declaration(per_pattern=["phases.0.atoms.*.biso"]))
    with pytest.raises(ValueError, match="unknown parameter path"):
        ref.tie_equal(["phases.0.atoms.La.biso", "phases.0.atoms.B.biso",
                       "phases.0.atoms.B.bisoo"])
    assert _rows(ref)["pattern.0.phases.0.atoms.B.biso"].tie is None
    assert ref.mtable.user_ties == {}
    assert ref.tie_equal(["phases.0.atoms.La.biso", "phases.0.atoms.B.biso"]) == [
        "phases.0.atoms.B.biso"]


def test_a_refused_formula_leaves_no_table_holding_it():
    """``add_expression`` refuses a follower reading the target beside another
    source; asked in pattern 1 only, pattern 0 must not keep the formula."""
    ref = _ref(declare=rx.Declaration(per_pattern=["phases.0.atoms.*.biso"]))
    ref.add_variable("B", 0.5, min=0.0)
    ref.add_variable("b", 0.4, min=0.0)
    ref.tie("pattern.1.phases.0.atoms.La.biso",
            [("pattern.1.phases.0.atoms.B.biso", 1.0), ("vars.B", 1.0)], offset=-0.5)
    with pytest.raises(ValueError):
        ref.tie("phases.0.atoms.B.biso", expression="b + 0.1")
    entry = ref.mtable._entry(0, "phases.0.atoms.B.biso")
    assert not entry.locked and entry.tie is None
    assert list(ref.mtable.user_ties) == ["pattern.1.phases.0.atoms.La.biso"]


# --- second review findings (2026-11-17) -------------------------------------

@pytest.mark.parametrize(("source", "expression", "value"), [
    ("vars.B", None, 0.5),
    (None, "B + 0.1", 0.6),
])
def test_a_held_row_tied_onto_a_variable_stays_put_and_the_block_is_said(
        pair, source, expression, value):
    """Holding the row fixes the variable it reads, which is what the stage
    names when its glob reaches the row."""
    ref = _ref()
    ref.add_variable("B", 0.5, min=0.0)
    ref.tie("phases.0.atoms.B.biso", source, expression=expression)
    assert ref.hold("phases.0.atoms.B.biso") == ["vars.B"]
    result = ref.fit(pair, plan=_plan(), telemetry=False)
    adp = next(s for s in result.stages if s.name == "adp")
    assert not any("vars.B" in s.freed for s in result.stages)
    assert adp.blocked_by_hold == ["vars.B"]
    (said,) = [d for d in result.diagnostics if d.code == "HOLD_BLOCKED_PLAN"]
    assert said.where == ["vars.B"]
    rows = _rows(ref)
    assert rows["vars.B"].held is True
    assert rows["phases.0.atoms.B.biso"].value == pytest.approx(value, abs=1e-12)
    assert ref.unhold("phases.0.atoms.B.biso") == ["vars.B"]


def test_a_held_tied_row_stays_put_when_a_stage_names_its_variable(pair):
    """The hold used to be on the row alone, so a glob naming the variable
    moved a row the caller had held (WP-2341)."""
    ref = _ref()
    ref.add_variable("B", 0.5, min=0.0)
    ref.tie("phases.0.atoms.B.biso", "vars.B")
    ref.hold("phases.0.atoms.B.biso")
    plan = RefinementPlan(stages=[*_cheap_joint_plan().stages,
                                  Stage("adp", ["phases.*.atoms.*.biso", "vars.B"],
                                        max_iter=8)])
    result = ref.fit(pair, plan=plan, telemetry=False)
    adp = next(s for s in result.stages if s.name == "adp")
    assert "vars.B" not in adp.freed
    assert adp.blocked_by_hold == ["vars.B"]
    assert _rows(ref)["phases.0.atoms.B.biso"].value == pytest.approx(0.5, abs=1e-12)


def _with_equation(basis: str) -> JointRefinement:
    shape = ({"basis": "polynomial", "terms": [[], ["T"]]} if basis == "polynomial"
             else {"basis": "expression", "expression": "b_0 + 0 * T"})
    return _ref(
        coordinates=CoordinateTable(columns={"T": [300.0, 600.0]}, units={"T": "K"}),
        variables=(None if basis == "polynomial"
                   else {"b_0": rx.Parameter(value=0.5, min=0.0)}),
        declare=rx.Declaration(parametric=[ParametricEquation(
            name="b", target="phases.0.atoms.La.biso", **shape)]))


@pytest.mark.parametrize("basis", ["polynomial", "expression"])
@pytest.mark.parametrize("name", ["phases.0.atoms.La.biso",
                                  "pattern.1.phases.0.atoms.La.biso"])
def test_a_hold_on_a_row_an_equation_drives_stops_it(pair, basis, name):
    """``hold`` returned the row as held and the fit moved it, since the
    coefficients that carry it stayed free (WP-2341)."""
    ref = _with_equation(basis)
    before = {n: r.value for n, r in _rows(ref).items() if "atoms.La.biso" in n}
    held = ref.hold(name)
    assert held and all(p.startswith("vars.b_") for p in held)
    result = ref.fit(pair, plan=_plan(), telemetry=False)
    adp = next(s for s in result.stages if s.name == "adp")
    assert adp.blocked_by_hold == held
    after = {n: r.value for n, r in _rows(ref).items() if "atoms.La.biso" in n}
    assert after == before


def test_a_stage_reaching_a_row_names_the_held_coefficient_under_it(pair):
    """Holding ``b_0`` kept it fixed and no stage said so.  A stage that
    reaches neither the row nor the coefficient still reports nothing."""
    ref = _with_equation("polynomial")
    ref.hold("vars.b_0")
    result = ref.fit(pair, plan=_plan(), telemetry=False)
    adp = next(s for s in result.stages if s.name == "adp")
    assert "vars.b_1" in adp.freed
    assert adp.blocked_by_hold == ["vars.b_0"]
    assert all(s.blocked_by_hold == [] for s in result.stages if s.name != "adp")
    (said,) = [d for d in result.diagnostics if d.code == "HOLD_BLOCKED_PLAN"]
    assert said.where == ["vars.b_0"]


@pytest.mark.parametrize("joint", [True, False])
def test_hold_of_a_row_that_follows_another_is_refused_naming_it(joint):
    """Cubic ``b`` follows ``a``: a hold on ``b`` stopped nothing.  The joint
    verb said it was held and the single one returned ``[]``."""
    ref = _ref()
    if not joint:
        structures, instruments = perturbed_inputs()
        ref = rx.Refinement(structures, instruments[0])
    with pytest.raises(ValueError, match="hold 'phases.0.cell.a' instead"):
        ref.hold("phases.0.cell.b")
    assert "phases.0.cell.a" in ref.hold("phases.0.cell.*")


def test_a_formula_on_a_tied_rows_source_is_refused_naming_the_follower():
    ref = _ref(declare=rx.Declaration(per_pattern=["phases.0.atoms.*.biso"]))
    ref.add_variable("b", 0.4, min=0.0)
    ref.tie("phases.0.atoms.B.biso", "phases.0.atoms.La.biso")
    with pytest.raises(ValueError, match="'phases.0.atoms.B.biso' follows it"):
        ref.tie("phases.0.atoms.La.biso", expression="b + 0.1")
    assert list(ref.mtable.user_ties) == ["phases.0.atoms.B.biso"]
    for h in (0, 1):
        assert not ref.mtable._entry(h, "phases.0.atoms.La.biso").locked
    assert ref.untie("phases.0.atoms.B.biso") == ["phases.0.atoms.B.biso"]


def test_untie_of_several_names_releases_all_or_none():
    ref = _ref(declare=rx.Declaration(per_pattern=["phases.0.atoms.*.biso"]))
    ref.add_variable("B", 0.5, min=0.0)
    ref.add_variable("C", 0.5, min=0.0)
    ref.tie("phases.0.atoms.La.biso", "vars.B")
    ref.tie("phases.0.atoms.B.biso", "vars.C")
    # a row the tables fixed since: untie cannot release it
    ref.mtable._entry(1, "phases.0.atoms.B.biso").locked = True
    with pytest.raises(ValueError, match="nothing was released"):
        ref.untie(["phases.0.atoms.La.biso", "phases.0.atoms.B.biso"])
    assert list(ref.mtable.user_ties) == ["phases.0.atoms.La.biso",
                                          "phases.0.atoms.B.biso"]
    assert ref.mtable._entry(0, "phases.0.atoms.La.biso").tie is not None


def test_untie_takes_back_a_tie_by_either_spelling_as_unhold_does():
    """A bare tie released in one pattern leaves the other's declared; a tie
    declared per pattern is released by its bare path."""
    ref = _ref(declare=rx.Declaration(per_pattern=["phases.0.atoms.*.biso"]))
    ref.tie("phases.0.atoms.B.biso", "phases.0.atoms.La.biso")
    assert ref.untie("pattern.0.phases.0.atoms.B.biso") == ["pattern.0.phases.0.atoms.B.biso"]
    rows = _rows(ref)
    assert rows["pattern.0.phases.0.atoms.B.biso"].tie is None
    assert rows["pattern.1.phases.0.atoms.B.biso"].tie.user is True
    assert list(ref.mtable.user_ties) == ["pattern.1.phases.0.atoms.B.biso"]
    ref.tie("pattern.0.phases.0.atoms.B.biso", "phases.0.atoms.La.biso")
    assert ref.untie("phases.0.atoms.B.biso") == [
        "pattern.1.phases.0.atoms.B.biso", "pattern.0.phases.0.atoms.B.biso"]
    assert ref.mtable.user_ties == {}
    with pytest.raises(ValueError, match="not tied by this refinement"):
        ref.untie("pattern.0.phases.0.atoms.B.biso")


def test_a_scoped_name_of_a_bare_tie_gets_the_tie_reasons():
    ref = _ref(declare=rx.Declaration(per_pattern=["phases.0.atoms.*.biso"]))
    ref.add_variable("b", 0.4, min=0.0)
    ref.tie("phases.0.atoms.B.biso", expression="b + 0.1")
    with pytest.raises(ValueError, match=r"follows b \+ 0.1 \(a user tie\); set the variables"):
        ref.set_values({"pattern.0.phases.0.atoms.B.biso": 0.9})
    with pytest.raises(ValueError, match=r"already follows b \+ 0.1 \(a user tie\)"):
        ref.tie("pattern.0.phases.0.atoms.B.biso", "phases.0.atoms.La.biso")


def test_a_row_tied_to_itself_in_two_spellings_is_refused_as_a_self_tie():
    ref = _ref(declare=rx.Declaration(per_pattern=["phases.0.atoms.*.biso"]))
    with pytest.raises(ValueError, match="cannot be tied to itself"):
        ref.tie("pattern.0.phases.0.atoms.La.biso", "phases.0.atoms.La.biso")
    assert ref.mtable.user_ties == {}


def test_tie_equal_names_the_pattern_spelling_for_a_bad_scope():
    with pytest.raises(ValueError, match=r"pattern\.<h>\."):
        _ref().tie_equal("pattern.x.phases.0.atoms.*.biso")


def test_a_held_coefficient_is_not_named_as_one_no_stage_freed(pair):
    """WP-2101's follow-up, owed once the joint fit had ``hold``: as in the single
    fit, ``VARIABLE_NOT_FREED`` leaves out a coefficient the caller holds (read off
    the tables, ``MultiParameterTable.held_by``) and still names one nobody freed
    or held.  The cheap plan reaches no Biso, so neither line's coefficients are
    freed; ``b``'s are held and ``c``'s are not."""
    def ref():
        return _ref(coordinates=CoordinateTable(columns={"T": [300.0, 600.0]},
                                                units={"T": "K"}),
                    declare=rx.Declaration(parametric=[ParametricEquation(
                        name=n, target=f"phases.0.atoms.{at}.biso",
                        basis="polynomial", terms=[[], ["T"]]) for at, n in zip(("La", "B"), "bc", strict=True)]))

    def idle(held):
        r = ref()
        assert r.hold(held)
        fit = r.fit(pair, plan=_cheap_joint_plan(), telemetry=False)
        return {tuple(d.where): d for d in fit.diagnostics
                if d.code == "VARIABLE_NOT_FREED"}

    whole = idle("vars.b_*")
    assert list(whole) == [("vars.c_0", "vars.c_1")]
    part = idle("vars.b_0")
    assert list(part) == [("vars.b_1",), ("vars.c_0", "vars.c_1")]
    assert part[("vars.b_1",)].message == (
        "Parametric equation 'b' sets phases.0.atoms.La.biso, and no stage freed "
        "vars.b_1, and the caller holds the other. It kept the starting value (0), "
        "so the equation is the one declared and the data did not measure it.")


# --- third review (Yue, 2026-11-21) -------------------------------------------

def test_a_tie_on_a_scaled_size_source_is_refused_and_an_unscaled_one_decodes():
    """The tie's coefficient is written against the source's value but a column
    holds value/f_s, so a size source scaled in pattern 1 decoded short by f_s
    there.  Refused, as ``apply_value_scale`` refuses it; and the allowed
    direction (scaled target, unscaled source) is read through ``decode``."""
    ref = _ref()
    mt = ref.mtable
    assert mt.value_scales[1].get("phases.0.lor_size", 1.0) != 1.0
    with pytest.raises(ValueError, match="sources must be unscaled"):
        ref.tie("phases.0.lor_strain", "phases.0.lor_size")
    assert not mt._entry(1, "phases.0.lor_strain").locked
    ref.add_variable("L", 0.05, min=0.0)
    ref.tie("phases.0.lor_size", "vars.L", offset=0.01)
    mt.set_vary(["vars.L"], True)
    for h in (0, 1):
        t = mt.tables[h]
        assert t.decode(t.x0())["phases.0.lor_size"] == pytest.approx(
            mt._entry(h, "phases.0.lor_size").value)


def test_refit_keeps_a_value_the_caller_set_and_held(pair):
    ref = _ref()
    first = ref.fit(pair, plan=_cheap_joint_plan(), telemetry=False)
    saved = RefinementResult.model_validate_json(first.model_dump_json())
    fresh = _ref()
    fresh.set_values({"pattern.0.instrument.zero_shift": 0.0})
    fresh.hold("pattern.0.instrument.zero_shift")
    fresh.refit(pair, result=saved, telemetry=False)
    assert fresh.fitted_instruments[0].zero_shift.value == 0.0


def test_refit_writes_the_saved_value_into_a_row_held_but_never_set(pair):
    """The calibrate-hold-rerun workflow (2026-11-03 ruling): a fresh object
    holds the setup and restarts from the saved answer.  Skipping every held
    row left the constructor's value there, held, with nothing saying the
    calibration was dropped.  Only a value the caller set wins."""
    first = _ref().fit(pair, plan=_cheap_joint_plan(), telemetry=False)
    saved = RefinementResult.model_validate_json(first.model_dump_json())
    zero = {p.path: p.value for p in saved.parameters}["pattern.0.instrument.zero_shift"]
    assert zero != 0.0
    fresh = _ref()
    fresh.hold("pattern.0.instrument.zero_shift")
    fresh.refit(pair, result=saved, telemetry=False)
    assert fresh.fitted_instruments[0].zero_shift.value == pytest.approx(zero)
    assert _rows(fresh)["pattern.0.instrument.zero_shift"].held is True


def _per_pattern_a() -> JointRefinement:
    return _ref(declare=rx.Declaration(per_pattern=["phases.0.cell.a"]))


def test_a_scoped_name_of_a_row_tied_onto_per_pattern_sources_is_that_patterns_row():
    """Cubic ``cell.b`` follows ``cell.a``; with ``cell.a`` per pattern,
    ``parameters()`` prints ``pattern.1.phases.0.cell.b``.  That name held
    nothing and ``set_values`` called it 'one column every pattern shares'."""
    ref = _per_pattern_a()
    assert "pattern.1.phases.0.cell.b" in _rows(ref)
    with pytest.raises(ValueError, match="hold 'pattern.1.phases.0.cell.a' instead"):
        ref.hold("pattern.1.phases.0.cell.b")
    assert ref.hold("pattern.1.phases.0.cell.a") == ["pattern.1.phases.0.cell.a"]
    assert _rows(ref)["pattern.1.phases.0.cell.a"].held is True
    assert _rows(ref)["pattern.0.phases.0.cell.a"].held is False
    assert ref.unhold("pattern.1.phases.0.cell.a") == ["pattern.1.phases.0.cell.a"]
    with pytest.raises(ValueError, match="affine tie") as err:
        ref.set_values({"pattern.1.phases.0.cell.b": 4.0})
    assert "shares" not in str(err.value)


def test_hold_of_an_unknown_literal_raises():
    ref = _per_pattern_a()
    with pytest.raises(ValueError, match="unknown parameter path"):
        ref.hold("pattern.1.phases.0.cell.nope")
    with pytest.raises(ValueError, match="unknown parameter path"):
        ref.hold("pattern.1.phases.0.cell.b.extra")


def test_refit_from_a_differently_built_result_is_refused_naming_rows(pair):
    per_pattern = _ref(declare=rx.Declaration(per_pattern=["phases.0.atoms.*.biso"]))
    first = per_pattern.fit(pair, plan=_plan(), telemetry=False)
    saved = RefinementResult.model_validate_json(first.model_dump_json())
    with pytest.raises(ValueError, match="has no row for") as err:
        _ref().refit(pair, result=saved, telemetry=False)
    assert "pattern.0.phases.0.atoms" in str(err.value)


def test_refit_of_a_result_of_another_pattern_count_is_refused(pair):
    """Every row of a two-pattern result has a place on a three-pattern
    object, so the row check passes; the restart would free none of pattern
    2's rows and drag the shared ones after it (measured, macOS arm64:
    ``converged``, pattern 0's Rwp 0.04 → 0.75).  Refused before any write."""
    first = _ref().fit(pair, plan=_plan(), telemetry=False)
    saved = RefinementResult.model_validate_json(first.model_dump_json())
    structure, instruments = perturbed_inputs()
    third = rx.Instrument.debye_scherrer(wavelength=0.56)
    trio = JointRefinement(structure, [*instruments, third])
    before = _rows(trio)
    data = [*pair, synthesize(0.56, 4.0, 34.0, scale=7e-4, zero=0.003,
                              bkg=[55.0, 2.0, -1.0], seed=3)]
    with pytest.raises(ValueError, match="fitted on 2 patterns and this joint "
                                         "fit has 3: pattern 2 would restart"):
        trio.refit(data, result=saved, telemetry=False)
    assert {p: r.value for p, r in _rows(trio).items()} == {
        p: r.value for p, r in before.items()}


def test_refit_restarts_under_the_fits_own_weights(pair):
    """A fit weighted 1:6 restarted bare ran under unit weights and moved
    0.32 esd in 3 iterations (macOS arm64); the weights each
    ``PatternResult`` carries are now the restart's, in process and from
    a saved result."""
    weights = [1.0, 6.0]
    ref = _ref()
    first = ref.fit(pair, plan=_plan(), weights=weights, telemetry=False)
    again = ref.refit(pair, telemetry=False)
    assert [h.weight for h in again.patterns] == weights
    assert again.stages[0].n_iterations == 1
    assert _max_move(first, again) < 0.01
    saved = RefinementResult.model_validate_json(first.model_dump_json())
    restarted = _ref().refit(pair, result=saved, telemetry=False)
    assert _max_move(first, restarted) < 0.01


def test_refit_restarts_under_the_fits_own_limits(pair):
    """In process the object keeps the limits, and a saved result records each
    scan's, so either restart fits the channels the fit did.  The caller's own
    limits win."""
    limits = [(4.0, 20.0), (8.0, 40.0)]
    ref = _ref()
    first = ref.fit(pair, plan=_plan(), two_theta_limits=limits, telemetry=False)
    again = ref.refit(pair, telemetry=False)
    assert [len(h.two_theta) for h in again.patterns] == [
        len(h.two_theta) for h in first.patterns]
    assert _max_move(first, again) < 0.01
    saved = RefinementResult.model_validate_json(first.model_dump_json())
    restarted = _ref().refit(pair, result=saved, telemetry=False)
    assert [h.fit_range.limits_requested for h in restarted.patterns] == limits
    assert _max_move(first, restarted) < 0.01
    own = _ref().refit(pair, result=saved, two_theta_limits=[limits[0], None],
                       telemetry=False)
    assert [h.fit_range.limits_requested for h in own.patterns] == [limits[0], None]
    # a result saved before the range was recorded still asks for it
    for h in saved.patterns:
        h.fit_range = None
    with pytest.raises(ValueError, match="pattern 0 on .* pass "
                                         "two_theta_limits as it was fitted with"):
        _ref().refit(pair, result=saved, telemetry=False)


def test_refit_names_the_excluded_regions_a_pattern_lacks(pair):
    """Excluded regions are the pattern's own.  A scan read again without them
    has more channels in the saved window, and the refusal asked for a window
    the fit never had."""
    cut = [pair[0].model_copy(update={"excluded_regions": [(10.0, 12.0)]}), pair[1]]
    first = _ref().fit(cut, plan=_plan(), telemetry=False)
    saved = RefinementResult.model_validate_json(first.model_dump_json())
    assert _max_move(first, _ref().refit(cut, result=saved, telemetry=False)) < 0.01
    ref = _ref()
    before = {p: r.value for p, r in _rows(ref).items()}
    with pytest.raises(ValueError, match=r"excluded_regions=\[\(10, 12\)\], which "
                                         "this pattern does not"):
        ref.refit(pair, result=saved, telemetry=False)
    assert {p: r.value for p, r in _rows(ref).items()} == before
    # the regions are there and the channels are not the fit's: another file
    hist = saved.patterns[0]
    hist.two_theta = hist.two_theta[::2]
    with pytest.raises(ValueError, match="not the pattern the result was fitted to"):
        ref.refit(cut, result=saved, telemetry=False)


# --- the retired scope (WP-2305) --------------------------------------------

@pytest.mark.parametrize("call", [
    lambda r: r.hold("hist.0.instrument.zero_shift"),
    lambda r: r.unhold("hist.0.instrument.zero_shift"),
    lambda r: r.tie("hist.0.phases.0.atoms.B.biso", "phases.0.atoms.La.biso"),
    lambda r: r.tie("phases.0.atoms.B.biso", "hist.0.phases.0.atoms.La.biso"),
    lambda r: r.tie_equal("hist.0.phases.0.atoms.*.biso"),
    lambda r: r.untie("hist.0.phases.0.atoms.B.biso"),
    lambda r: r.set_values({"hist.0.instrument.zero_shift": 0.004}),
])
def test_a_verb_given_the_retired_hist_scope_refuses_naming_pattern(call):
    """A glob under ``hist.`` would match nothing and the verb would return a
    plausible answer; each verb refuses it, naming the ``pattern.`` spelling."""
    with pytest.raises(ValueError, match=r"'hist\.' scope.*pattern\.0\."):
        call(_ref())


def test_the_pattern_spelling_of_the_same_verb_runs():
    """Positive arm: the refusal is the old scope's, not the verb's."""
    assert _ref().hold("pattern.0.instrument.zero_shift") == ["pattern.0.instrument.zero_shift"]


# --- #1643's follow-ups: a stale esd, the restart's held rows and its stage --

@pytest.mark.parametrize("edit", [
    lambda ref: ref.set_values({"phases.0.cell.a": 4.16}),
    lambda ref: ref.hold("pattern.0.instrument.zero_shift"),
    lambda ref: ref.tie_equal(["phases.0.atoms.La.biso", "phases.0.atoms.B.biso"]),
    lambda ref: ref.add_variable("z", 0.0),
])
def test_an_edit_since_the_fit_clears_its_esds_and_refit_still_restarts(pair, edit):
    """#1643's review, round 1 point 4: ``set_values`` left the old fit's
    esd beside the value it wrote (cell.a moved by 0.01 Å next to an esd of
    2.4e-6).  Every verb that edits the table clears ``result_``, as the
    single fit's ``_invalidate_fit`` does, and ``refit()`` restarts from the
    fit all the same."""
    ref = _ref()
    first = ref.fit(pair, plan=_cheap_joint_plan(), telemetry=False)
    assert _rows(ref)["phases.0.cell.a"].esd == first.parameter("phases.0.cell.a").stderr
    edit(ref)
    assert ref.result_ is None
    assert all(r.esd is None for r in ref.parameters())
    with pytest.raises(RuntimeError, match="fit\\(\\) first"):
        ref.report(0)
    again = ref.refit(pair, telemetry=False)
    assert ref.result_ is again
    assert [s.name for s in again.stages] == ["restart"]
    assert _rows(ref)["phases.0.cell.a"].esd == again.parameter("phases.0.cell.a").stderr


def test_a_verb_that_changes_nothing_keeps_the_fit(pair):
    """The positive arm: a sweep matching no held row edits nothing, so the
    fit still describes the table."""
    ref = _ref()
    first = ref.fit(pair, plan=_cheap_joint_plan(), telemetry=False)
    assert ref.unhold("phases.*") == []
    assert ref.untie("phases.*") == []
    assert ref.result_ is first


def test_a_restart_after_a_hold_leaves_the_held_row_out_of_its_stage(pair):
    """#1643's review, rounds 3 to 5: a hold since the fit made the restart
    report ``HOLD_BLOCKED_PLAN`` about the stage ``restart``, which the caller
    did not write.  The held row is left out of that stage and stays put."""
    ref = _ref()
    first = ref.fit(pair, plan=_cheap_joint_plan(), telemetry=False)
    zero = first.parameter("pattern.0.instrument.zero_shift").value
    ref.hold("pattern.0.instrument.zero_shift")
    again = ref.refit(pair, telemetry=False)
    (stage,) = again.stages
    assert stage.blocked_by_hold == []
    assert not [d for d in again.diagnostics if d.code == "HOLD_BLOCKED_PLAN"]
    assert ref.fitted_instruments[0].zero_shift.value == zero
    assert again.parameter("pattern.1.instrument.zero_shift").vary


def test_refit_solves_at_the_closing_stages_tolerance(pair):
    """The restart stage takes the ``ftol`` the fit's closing stage ran at,
    as the closing stage takes its last stage's, in process and from a
    saved result (#1643 / #1492's carried item)."""
    stages = list(_cheap_joint_plan().stages)
    stages[-1] = dataclasses.replace(stages[-1], ftol=1e-7)
    ref = _ref()
    first = ref.fit(pair, plan=RefinementPlan(stages=stages), telemetry=False)
    assert first.stages[-1].ftol == 1e-7
    assert ref.refit(pair, telemetry=False).stages[0].ftol == 1e-7
    saved = RefinementResult.model_validate_json(first.model_dump_json())
    assert _ref().refit(pair, result=saved, telemetry=False).stages[0].ftol == 1e-7


def test_refit_restarts_at_the_fits_restraint_weight():
    """A fit whose last stage weights its restraints at c_w = 0.25 restarted
    at c_w = 1, the ``Stage`` default, and moved.  The restart stage takes the
    c_w the result reports (#1643 / #1492's carried item), in process and from
    a saved result."""
    pattern = synthesize_rutile()
    data = [pattern, pattern]
    bond = BondRestraint(atom_i="Ti", atom_j="O", target=1.95, sigma=0.005)
    plan = RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("structure", ["phases.*.atoms.*.dof.*"], restraint_weight_scale=0.25)])
    s, instruments = _joint_rutile([bond])
    ref = JointRefinement(s, instruments)
    first = ref.fit(data, plan=plan, telemetry=False)
    assert first.restraints.weight_scale == 0.25
    again = ref.refit(data, telemetry=False)
    assert again.restraints.weight_scale == 0.25
    assert _max_move(first, again) < 0.01
    saved = RefinementResult.model_validate_json(first.model_dump_json())
    s, instruments = _joint_rutile([bond])
    restarted = JointRefinement(s, instruments).refit(data, result=saved,
                                                      telemetry=False)
    assert restarted.restraints.weight_scale == 0.25
    assert _max_move(first, restarted) < 0.01


# --- the declined verbs (2026-12-21) ------------------------------------------

@pytest.mark.parametrize(("verb", "args", "kwargs", "route"), [
    ("run_stage", ([], Stage("cell", ["phases.*.cell.*"])), {}, "refit(data)"),
    ("checkout", ("n0001",), {}, "refit(data, result=kept)"),
])
def test_a_verb_the_joint_fit_declines_is_refused_by_name(verb, args, kwargs, route):
    """The parametric milestone's row for WP-2103: each raises before any work,
    naming the route a joint fit has, called as a single fit's verb is called."""
    ref = _ref()
    with pytest.raises(NotImplementedError,
                       match=rf"^JointRefinement has no {verb}: ") as said:
        getattr(ref, verb)(*args, **kwargs)
    assert route in str(said.value)


def test_the_routes_the_refusals_name_run(pair):
    """``run_stage``'s: a plan of one stage starts from the answer and frees
    that stage's rows alone.  ``checkout``'s: a kept result comes back through
    ``refit(result=)`` on an object built again, where a row only a later fit
    refined is at its starting value.  On the same object it stays moved."""
    ref = _ref()
    kept = ref.fit(pair, plan=_plan(), telemetry=False)
    esd = {p.path: p.stderr for p in kept.parameters}["phases.0.cell.a"]
    biso = _rows(ref)["phases.0.atoms.La.biso"].value
    one = ref.fit(pair, plan=rx.RefinementPlan(stages=[
        rx.Stage("mine", ["phases.*.cell.*"])]), telemetry=False)
    assert [p.path for p in one.parameters if p.vary] == ["phases.0.cell.a"]
    assert _rows(ref)["phases.0.atoms.La.biso"].value == biso
    ref.set_values({"phases.0.cell.a": _rows(ref)["phases.0.cell.a"].value + 5 * esd})
    assert _max_move(kept, ref.refit(pair, result=kept, telemetry=False)) < 0.01

    later = _ref()
    start = _rows(later)["phases.0.atoms.La.biso"].value
    kept = later.fit(pair, plan=_cheap_joint_plan(), telemetry=False)
    assert _rows(later)["phases.0.atoms.La.biso"].value == start
    later.fit(pair, plan=_plan(), telemetry=False)
    moved = _rows(later)["phases.0.atoms.La.biso"].value
    assert moved != start
    later.refit(pair, result=kept, telemetry=False)
    assert _rows(later)["phases.0.atoms.La.biso"].value == moved
    again = _ref()
    again.refit(pair, result=kept, telemetry=False)
    assert _rows(again)["phases.0.atoms.La.biso"].value == start


# --- a formula and a variable taken back (#1649) ------------------------------

def _same_fit(ref, pair):
    """``ref``'s fit is, bit for bit, the fit of an object built afresh at the
    values ``ref`` holds, so its tables kept nothing of what was taken back."""
    fresh = _ref(declare=rx.Declaration(per_pattern=["phases.0.atoms.*.biso"]))
    fresh.set_values({p: row.value for p, row in _rows(ref).items()
                      if row.tie is None and not row.locked})
    got, want = (r.fit(pair, plan=_plan(), telemetry=False) for r in (ref, fresh))
    assert got.statistics.rwp == want.statistics.rwp
    assert ({p.path: (p.value, p.stderr) for p in got.parameters}
            == {p.path: (p.value, p.stderr) for p in want.parameters})


def test_untie_releases_a_formula_and_the_symmetry_ties_come_back(pair):
    """A formula on the cubic ``a`` writes ``b`` and ``c`` too.  Released, all
    three keep their values, ``b`` and ``c`` follow ``a`` again, and the fit is
    the one with no formula ever declared."""
    ref = _ref(declare=rx.Declaration(per_pattern=["phases.0.atoms.*.biso"]))
    ref.add_variable("b", 0.4, min=0.0)
    ref.tie("phases.0.atoms.B.biso", expression="b + 0.1")
    ref.tie("phases.0.cell.a", expression="4.1555 + b / 1000")
    ref.fit(pair, plan=_plan(), telemetry=False)
    before = {p: row.value for p, row in _rows(ref).items()}
    assert ref.untie("phases.*") == ["phases.0.atoms.B.biso", "phases.0.cell.a"]
    rows = _rows(ref)
    assert {p: row.value for p, row in rows.items()} == before
    assert rows["phases.0.cell.a"].tie is None and rows["phases.0.cell.a"].refinable
    for edge in ("b", "c"):
        assert rows[f"phases.0.cell.{edge}"].tie.terms == [("phases.0.cell.a", 1.0)]
        with pytest.raises(ValueError, match="not tied by this refinement"):
            ref.untie(f"phases.0.cell.{edge}")
    assert ref.untie("phases.*") == []
    assert ref.remove_variable("b") == "vars.b"
    _same_fit(ref, pair)


def test_a_scoped_untie_releases_one_patterns_formula():
    ref = _ref(declare=rx.Declaration(per_pattern=["phases.0.atoms.*.biso"]))
    ref.add_variable("b", 0.4, min=0.0)
    ref.tie("phases.0.atoms.B.biso", expression="b + 0.1")
    row = "pattern.{}.phases.0.atoms.B.biso".format
    assert ref.untie(row(0)) == [row(0)]
    ref.set_values({"vars.b": 0.6, row(0): 0.9})
    rows = _rows(ref)
    assert rows[row(0)].value == 0.9 and rows[row(0)].tie is None
    assert rows[row(1)].value == pytest.approx(0.7)
    assert rows[row(1)].tie.expression == "b + 0.1"
    with pytest.raises(ValueError, match=rf"1 dependent\(s\) \({row(1)}\); untie"):
        ref.remove_variable("b")


@pytest.mark.parametrize(("vary", "freed"), [(True, True), (None, False), (False, False)])
def test_a_released_row_has_the_refine_setting_it_had(vary, freed):
    """As a single fit's ``untie`` leaves it, and a later ``set_vary`` reaches it."""
    path = "phases.0.atoms.B.biso"
    ref = _ref()
    ref.set_vary(path, vary)
    ref.add_variable("b", 0.4, min=0.0)
    ref.tie(path, expression="b + 0.1")
    ref.untie(path)
    assert (path in ref.mtable.rows_with_setting(True)) is freed
    ref.set_vary(path, None)
    assert ref.mtable.would_free([path]) == [path]


def test_an_untie_the_columns_refuse_releases_nothing(monkeypatch):
    """The column build can refuse what is left (a bank's DIFC free with its
    d scale no longer held).  Every table and the register are as they were."""
    from rietx.params import multi

    ref = _ref()
    ref.add_variable("b", 0.4, min=0.0)
    ref.tie("phases.0.atoms.B.biso", expression="b + 0.1")
    ref.tie("phases.0.atoms.La.biso", "vars.b")
    before = _rows(ref)

    def refuse(mtable, *args, **kwargs):
        if mtable._entry(0, "phases.0.atoms.B.biso").tie is None \
                and not mtable._entry(0, "phases.0.atoms.B.biso").locked:
            raise ValueError("refused")

    monkeypatch.setattr(multi, "check_calibration_freedom", refuse)
    with pytest.raises(ValueError, match="refused"):
        ref.untie("phases.*")
    assert _rows(ref) == before
    ref.set_values({"vars.b": 0.7})
    assert _rows(ref)["phases.0.atoms.B.biso"].value == pytest.approx(0.8)


def test_remove_variable_refuses_as_a_single_fit_does():
    ref = _ref()
    single = rx.Refinement(ref.fitted_structures[0], ref.fitted_instruments[0])
    for fit in (ref, single):
        fit.add_variable("B", 0.5, min=0.0)
        fit.add_variable("C", 0.5, min=0.0)
        fit.tie("vars.C", "vars.B")
        fit.tie("phases.0.atoms.B.biso", "vars.C")
    for name in ("nope", "vars.B", "B", "C"):
        said = []
        for fit in (ref, single):
            with pytest.raises(ValueError) as exc:
                fit.remove_variable(name)
            said.append(str(exc.value))
        assert said[0] == said[1]
    ref.untie("phases.0.atoms.B.biso")
    # C's own tie goes with it, so a new C does not follow B
    assert ref.remove_variable("C") == "vars.C"
    assert ref.mtable.user_ties == {}
    ref.add_variable("C", 0.9)
    ref.set_values({"vars.B": 0.2})
    assert _rows(ref)["vars.C"].value == 0.9


def test_a_variable_an_equation_reads_is_not_removed():
    ref = _ref(declare=rx.Declaration(parametric=[
        ParametricEquation(name="cell", target="phases.0.cell.a",
                           basis="expression", expression="a0"),
        ParametricEquation(name="B", target="phases.0.atoms.B.biso", basis="constant")]),
        variables={"a0": rx.Parameter(value=4.157)})
    with pytest.raises(ValueError, match="read by the parametric equation 'cell'"):
        ref.remove_variable("a0")
    coefficient, = ref.mtable.parametric[0].paths
    with pytest.raises(ValueError, match="a coefficient of the parametric equation 'B'"):
        ref.remove_variable(coefficient[len("vars."):])


def test_a_restart_after_a_variable_is_removed_frees_what_is_left(pair):
    ref = _ref()
    ref.add_variable("B", 0.5, min=0.0)
    ref.tie_equal("phases.0.atoms.*.biso", source="vars.B")
    first = ref.fit(pair, plan=_plan(), telemetry=False)
    ref.untie("phases.0.atoms.*")
    ref.remove_variable("B")
    again = ref.refit(pair, telemetry=False)
    assert ({p.path for p in first.parameters if p.vary} - {"vars.B"}
            == {p.path for p in again.parameters if p.vary})
