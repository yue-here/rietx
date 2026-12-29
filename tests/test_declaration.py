"""WP-2300: one ``rx.Declaration`` tells both calls over several patterns each
parameter's kind, and the series call refuses the two kinds it cannot honour.

The series' acceptance row "a fixed value stays fixed" is in
``tests/test_sequential.py``, beside the cold-rung fixture it reuses.
"""

from __future__ import annotations

import warnings

import pytest

import rietx as rx
from rietx import Declaration, JointRefinement
from rietx.schemas.parametric import ParametricEquation
from tests.test_multi_histogram import OUT, perturbed_inputs, two_patterns  # noqa: F401
from tests.test_sequential import A0, RAMP, _simulate, _start_models


@pytest.fixture(scope="module")
def series_patterns():
    return [_simulate(A0 * (1.0 + RAMP * k), seed=11 + k) for k in range(2)]


def test_a_misnamed_field_is_answered_with_the_field_that_does_the_job():
    """``fixed`` is the likeliest misuse (Rule 4): it names what ``held``
    does, so the refusal names ``held`` and says what it holds."""
    with pytest.raises(ValueError, match="the field is 'held'.*no plan frees"):
        Declaration(fixed=["instrument.zero_shift"])
    with pytest.raises(ValueError, match="the field is 'per_pattern'"):
        Declaration(per_histogram=["phases.*.scale"])
    with pytest.raises(ValueError, match="the field is 'shared'"):
        Declaration(common=["phases.0.cell.*"])


def test_a_scoped_glob_is_refused_naming_the_bare_path():
    """A glob carrying ``pattern.N.`` (or the retired ``hist.N.``) matches no
    bare path, so it would declare nothing in silence."""
    with pytest.raises(ValueError, match="write it bare: 'instrument.zero_shift'"):
        Declaration(held=["pattern.*.instrument.zero_shift"])
    with pytest.raises(ValueError, match="'hist.' scope"):
        Declaration(shared=["hist.0.phases.0.cell.a"])


def test_one_string_is_one_glob():
    assert Declaration(held="instrument.zero_shift").held == ["instrument.zero_shift"]


@pytest.mark.parametrize("declare, field", [
    (Declaration(shared=["phases.0.cell.*"]), "shared"),
    (Declaration(parametric=[ParametricEquation(
        name="a_T", target="phases.0.cell.a", basis="polynomial",
        terms=[[], ["T"]])]), "parametric"),
])
def test_the_series_refuses_a_shared_or_parametric_declaration(
        series_patterns, declare, field, monkeypatch):
    """Series rule 2: the refusal comes before any fit and names the joint
    call, so no series result stands in for a shared value."""
    from rietx.sequential import SequentialRefinement

    def no_fit(*a, **k):
        raise AssertionError("a fit ran before the refusal")

    monkeypatch.setattr(SequentialRefinement, "_run", no_fit)
    with pytest.raises(ValueError, match=rf"Declaration\.{field}.*rietx\.refine_joint"):
        rx.refine_sequential(series_patterns, *_start_models(), declare=declare,
            plan="mccusker_default")


def test_the_series_checks_its_globs_before_any_fit(series_patterns, monkeypatch):
    """Rule 4's two refusals, and the one-kind rule, before the first fit."""
    from rietx.sequential import SequentialRefinement

    monkeypatch.setattr(SequentialRefinement, "_run",
                        lambda *a, **k: pytest.fail("a fit ran"))
    with pytest.raises(ValueError, match="unknown parameter path: 'instrument.zeroshift'"):
        rx.refine_sequential(series_patterns, *_start_models(),
                             declare=Declaration(held=["instrument.zeroshift"]),
                                 plan="mccusker_default")
    with pytest.raises(ValueError, match="both held and per_pattern"):
        rx.refine_sequential(series_patterns, *_start_models(),
                             declare=Declaration(held=["instrument.*"],
                                                 per_pattern=["instrument.zero_shift"]),
                                                     plan="mccusker_default")
    with pytest.raises(TypeError, match="takes a rietx.Declaration"):
        rx.refine_sequential(series_patterns, *_start_models(),
                             declare={"held": ["instrument.zero_shift"]}, plan="mccusker_default")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        with pytest.raises(pytest.fail.Exception):
            rx.refine_sequential(series_patterns, *_start_models(),
                                 declare=Declaration(held=["phases.9.*"]), plan="mccusker_default")
    assert any("Declaration.held named nothing for 'phases.9.*'" in str(w.message)
               for w in caught)


def test_the_joint_call_refuses_its_old_keywords():
    """WP-2305's "Rename, with refusal": the old keyword names its replacement."""
    structure, instruments = perturbed_inputs()
    with pytest.raises(TypeError, match=r"no keyword 'sharing'.*declare=rx\.Declaration"):
        JointRefinement(structure, instruments, sharing=None)
    with pytest.raises(TypeError, match=r"no keyword 'parametric'.*Declaration\(parametric"):
        rx.refine_joint([], structure, instruments, parametric=[], plan="mccusker_default")
    with pytest.raises(TypeError, match="unexpected keyword argument 'sharin'"):
        JointRefinement(structure, instruments, sharin=None)
    with pytest.raises(AttributeError, match="rietx.Declaration"):
        rx.SharingMap  # noqa: B018


def test_a_series_fit_names_itself_in_a_refusal():
    """``carry`` belongs to the class and to ``refine_sequential``, so a message
    saying ``refine_sequential()`` does not take it was wrong."""
    series = rx.SequentialRefinement(*_start_models())
    with pytest.raises(TypeError, match=(r"^SequentialRefinement\.fit\(\) got an unexpected "
                                         "keyword argument 'carry'")):
        series.fit([], plan="mccusker_default", carry=["*"])


def test_the_joint_call_refuses_a_path_held_and_shared():
    structure, instruments = perturbed_inputs()
    with pytest.raises(ValueError, match="both held and shared"):
        JointRefinement(structure, instruments,
                        declare=Declaration(held=["phases.0.cell.a"],
                                            shared=["phases.0.cell.*"]))


def test_the_joint_call_holds_a_declared_path_on_every_pattern(two_patterns):  # noqa: F811
    """``held`` is a hold in the joint call too: the default plan frees the
    zero shift on each pattern, and the declaration keeps each pattern's at the
    value its instrument carries, while the shared cell still refines."""
    structure, instruments = perturbed_inputs()
    instruments[0].zero_shift.value = 0.006
    instruments[1].zero_shift.value = -0.010
    ref = JointRefinement(structure, instruments,
                          declare=Declaration(held=["instrument.zero_shift"]))
    rows = {r.path: r for r in ref.parameters()}
    assert rows["pattern.0.instrument.zero_shift"].held
    result = ref.fit(two_patterns, plan="mccusker_default")

    assert [ins.zero_shift.value for ins in ref.fitted_instruments] == [0.006, -0.010]
    paths = {p.path for p in result.parameters}
    assert not any(p.endswith("instrument.zero_shift") for p in paths)
    assert "phases.0.cell.a" in paths
    assert any("instrument.zero_shift" in p
               for s in result.stages for p in s.blocked_by_hold)
    OUT.mkdir(exist_ok=True)
    for h in range(2):
        result.for_pattern(h).plot(OUT / f"declaration_joint_held_h{h}.png")


def test_the_joint_call_refuses_a_held_equation_target():
    """An equation computes its target and a hold fixes it, so a path both
    held and a parametric target is refused before any solve."""
    structure, instruments = perturbed_inputs()
    equation = ParametricEquation(name="a_c", target="phases.0.cell.a",
                                  basis="constant")
    with pytest.raises(ValueError, match="held and is a parametric equation's target"):
        JointRefinement(structure, instruments,
                        declare=Declaration(held=["phases.0.cell.*"],
                                            parametric=[equation]))


def test_a_declared_hold_and_a_hook_hold_both_reach_the_record(series_patterns):
    """The declaration's hold runs after the caller's ``constrain`` hook, on
    every pattern; a hook hold from pattern 1 on joins it there, and
    ``held_values`` lists both where both held."""
    structure, instrument = _start_models()
    instrument.zero_shift.value = 0.008

    def constrain(index, ref):
        if index > 0:
            ref.hold("instrument.profile.w")

    result = rx.refine_sequential(
        series_patterns, structure, instrument, plan="mccusker_default",
        constrain=constrain, declare=Declaration(held=["instrument.zero_shift"]))
    first, second = (e.held_values for e in result.entries)
    assert set(first) == {"instrument.zero_shift"}
    assert set(second) == {"instrument.zero_shift", "instrument.profile.w"}
    assert first["instrument.zero_shift"] == second["instrument.zero_shift"] == 0.008
