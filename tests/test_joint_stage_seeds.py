"""A joint stage seeds a Stephens block and holds its cone as a single fit does
(WP-2239, issue #1663).

Three rules the single runner already kept, asked of the joint one:
``Stage.strain_seed`` puts an all-zero block on the isotropic ray and writes
``StageResult.seeded``; the default LM step holds the strain cone; and it holds
the texture positivity rows beside it.  Before WP-2239 the joint stage seeded
nothing (``seeded == {}``) and its LM step carried only the width and
tied-bound rows.
"""
from __future__ import annotations

import numpy as np
import pytest

import rietx as rx
import rietx.joint as multi_mod
import rietx.optimize.least_squares as ls
from rietx.crystallography.stephens import S_NAMES, isotropic_coefficients
from rietx.model.forward import compile_model
from rietx.params.multi import MultiParameterTable, SharingMap
from rietx.params.vector import ParameterTable
from rietx.schemas.instrument import BackgroundChebyshev

p = rx.Parameter
_DOFS = "phases.*.microstrain.dof.*"


def _cell(a: float = 4.0) -> rx.Cell:
    return rx.Cell(a=p(value=a, min=0.1), b=p(value=a, min=0.1), c=p(value=a, min=0.1),
                   alpha=p(value=90.0), beta=p(value=90.0), gamma=p(value=90.0))


def _structure(block: rx.StephensStrain, a: float = 4.0) -> rx.Structure:
    """One cubic ``P m -3 m`` phase, whose block has two DOFs."""
    return rx.Structure(phases=[rx.Phase(
        name="c", space_group="P m -3 m", cell=_cell(a),
        atoms=[rx.Atom(label="A", species="Si", x=p(value=0.0), y=p(value=0.0),
                       z=p(value=0.0))],
        scale=p(value=1.0), microstrain=block)])


def _zero() -> rx.StephensStrain:
    return rx.StephensStrain.from_values([0.0] * 15)


def _instrument(wavelength: float) -> rx.Instrument:
    ins = rx.Instrument.debye_scherrer(wavelength=wavelength)
    ins.background = BackgroundChebyshev(coefficients=[p(value=10.0)])
    return ins


def _pattern(ins: rx.Instrument, lo: float, hi: float, block) -> rx.PatternData:
    """``compile_model(...).evaluate`` of ``block``'s structure plus a flat 10."""
    tt = np.arange(lo, hi, 0.02)
    blank = rx.PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    structure = _structure(block)
    model = compile_model(structure, ins, blank, mode="rietveld")
    table = ParameterTable(structure, ins)
    y = model.evaluate(table.decode(table.x0()))
    return rx.PatternData(two_theta=model.tt.tolist(),
                          intensity=(np.maximum(y, 1.0) + 10.0).tolist())


def _seed_plan(max_iter: int) -> rx.RefinementPlan:
    return rx.RefinementPlan(stages=[rx.Stage(
        name="strain", turn_on=["phases.*.scale", _DOFS], strain_seed=1000.0,
        max_iter=max_iter)], closing_window_tol=None)


def _block(table: ParameterTable) -> np.ndarray:
    values = table.decode(table.x0())
    return np.array([values[f"phases.0.microstrain.{n}"] for n in S_NAMES])


# ------------------------------------------------------------------ the seed
def test_a_one_histogram_joint_stage_records_the_single_fits_seed():
    """The same stage through both runners writes the same ``seeded`` mapping:
    each DOF of the block at the value the isotropic ray gives it."""
    truth = rx.StephensStrain.isotropic(800.0, _cell())
    data = _pattern(_instrument(1.5406), 15.0, 80.0, truth)
    single = rx.Refinement(_structure(_zero()), _instrument(1.5406),
                           history=False).fit(data, plan=_seed_plan(1))
    joint = rx.JointRefinement(
        _structure(_zero()), [_instrument(1.5406)]).fit([data], plan=_seed_plan(1))
    want = single.stages[0].seeded
    assert sorted(want) == ["phases.0.microstrain.dof.0", "phases.0.microstrain.dof.1"]
    assert all(v != 0.0 for v in want.values())
    assert joint.stages[0].seeded == want


def test_a_shared_block_starts_on_the_isotropic_ray_in_every_histogram():
    mt = MultiParameterTable(_structure(_zero()),
                             [_instrument(1.5406), _instrument(0.7107)])
    freed = mt.set_vary([_DOFS], True)
    # one shared column per DOF, so the joint names are bare
    assert freed == ["phases.0.microstrain.dof.0", "phases.0.microstrain.dof.1"]
    assert mt.seed_floored(freed, 1e-3) == []
    assert mt.seed_stephens(freed, 1200.0) == freed
    for table in mt.tables:
        assert np.allclose(_block(table),
                           isotropic_coefficients(_cell().lengths_angles(), 1200.0),
                           rtol=1e-9)
    # the column carries one value, which every pattern's copy agrees on
    x0 = mt.x0()
    for h, table in enumerate(mt.tables):
        assert np.array_equal(x0[mt.col_map(h)], table.x0())


def test_a_shared_block_over_per_histogram_cells_takes_histogram_0s_ray():
    """Each cell has its own ray, and one shared column can hold only one value:
    the block takes pattern 0's, which is inside every pattern's cone."""
    mt = MultiParameterTable(
        [_structure(_zero(), 4.0), _structure(_zero(), 4.1)],
        [_instrument(1.5406), _instrument(0.7107)],
        sharing=SharingMap(per_histogram=["phases.*.cell.*"]))
    freed = mt.set_vary([_DOFS], True)
    assert mt.seed_stephens(freed, 1000.0) == freed
    ray0 = isotropic_coefficients(_cell(4.0).lengths_angles(), 1000.0)
    for table in mt.tables:
        assert np.allclose(_block(table), ray0, rtol=1e-9)
    assert not np.allclose(ray0, isotropic_coefficients(_cell(4.1).lengths_angles(),
                                                        1000.0), rtol=1e-3)


def test_a_per_histogram_block_takes_each_histograms_own_ray():
    mt = MultiParameterTable(
        [_structure(_zero(), 4.0), _structure(_zero(), 4.1)],
        [_instrument(1.5406), _instrument(0.7107)],
        sharing=SharingMap(per_histogram=["phases.*.cell.*",
                                          "phases.*.microstrain.*"]))
    freed = mt.set_vary([_DOFS], True)
    assert sorted(mt.seed_stephens(freed, 1000.0)) == sorted(freed)
    for table, a in zip(mt.tables, (4.0, 4.1), strict=True):
        assert np.allclose(_block(table),
                           isotropic_coefficients(_cell(a).lengths_angles(), 1000.0),
                           rtol=1e-9)


def test_a_partly_shared_block_takes_histogram_0s_ray():
    """One DOF shared and one per pattern, over per-pattern cells: the
    shared column holds one value, so the whole block takes pattern 0's ray
    rather than each pattern writing its own and the last write winning."""
    mt = MultiParameterTable(
        [_structure(_zero(), 4.0), _structure(_zero(), 4.1)],
        [_instrument(1.5406), _instrument(0.7107)],
        sharing=SharingMap(per_histogram=["phases.*.cell.*",
                                          "phases.*.microstrain.dof.1"]))
    freed = mt.set_vary([_DOFS], True)
    assert sorted(mt.seed_stephens(freed, 1000.0)) == sorted(freed)
    ray0 = isotropic_coefficients(_cell(4.0).lengths_angles(), 1000.0)
    x0 = mt.x0()
    for h, table in enumerate(mt.tables):
        assert np.allclose(_block(table), ray0, rtol=1e-9)
        assert np.array_equal(x0[mt.col_map(h)], table.x0())


def test_a_deliberate_shared_start_is_never_overwritten():
    start = rx.StephensStrain.isotropic(300.0, _cell())
    mt = MultiParameterTable(_structure(start),
                             [_instrument(1.5406), _instrument(0.7107)])
    freed = mt.set_vary([_DOFS], True)
    before = [_block(t) for t in mt.tables]
    assert mt.seed_stephens(freed, 5000.0) == []
    for table, was in zip(mt.tables, before, strict=True):
        assert np.array_equal(_block(table), was)


# ------------------------------------------------------------------ the rows
def _spy_outcomes(monkeypatch) -> list:
    outcomes: list = []
    real = multi_mod.run_multi_least_squares

    def spy(*args, **kwargs):
        out = real(*args, **kwargs)
        outcomes.append(out)
        return out

    monkeypatch.setattr(multi_mod, "run_multi_least_squares", spy)
    return outcomes


def test_a_joint_lm_step_holds_the_strain_cone_in_every_histogram(monkeypatch):
    """A specimen with no strain, fitted from the seeded ray: the fit drives
    σ²(M) toward zero, and the box-only step crosses the cone in each
    pattern, so each pattern's cone block is counted."""
    patterns = [_pattern(_instrument(1.5406), 15.0, 80.0, _zero()),
                _pattern(_instrument(0.7107), 7.0, 36.0, _zero())]
    outcomes = _spy_outcomes(monkeypatch)
    result = rx.JointRefinement(
        _structure(_zero()), [_instrument(1.5406), _instrument(0.7107)]
    ).fit(patterns, plan=_seed_plan(60))
    outcome = outcomes[0]               # the solve from the seeded ray
    assert outcome.truncated_by.get("pattern.0 phases.0.microstrain", 0) >= 1
    assert outcome.truncated_by.get("pattern.1 phases.0.microstrain", 0) >= 1
    assert result.stages[0].n_constraint_truncations >= 1


def test_a_joint_lm_step_holds_texture_positivity(monkeypatch):
    """``test_texture``'s platy specimen at order 2 wants P < 0 on (hk0); the
    joint LM step stops at the face, as the single fit's does."""
    from rietx.schemas.structure import PreferredOrientation, SphericalHarmonicTexture
    from tests.test_texture import _RECOVERY, _recovery_phase

    space_group, cell, _ = _RECOVERY["6/mmm"]
    ins = rx.Instrument.bragg_brentano()
    grid = np.arange(10.0, 120.0, 0.02)
    platy = _recovery_phase(space_group, cell, {}, vary=False).model_copy(update={
        "texture": None,
        "preferred_orientation": PreferredOrientation(axis=(0, 0, 1), r=p(value=0.4))})
    y = np.asarray(rx.Refinement(rx.Structure(phases=[platy]), ins).predict(grid))
    data = rx.PatternData(two_theta=grid.tolist(), intensity=(y + 50.0).tolist())
    start = _recovery_phase(space_group, cell, {}, vary=False).model_copy(update={
        "texture": SphericalHarmonicTexture(order=2, coefficients={
            "c2_0": p(value=0.0, vary=True)})})
    outcomes = _spy_outcomes(monkeypatch)
    rx.JointRefinement(rx.Structure(phases=[start]), [ins.model_copy(deep=True)]
                                ).fit([data], plan=rx.RefinementPlan(stages=[
                                    rx.Stage("texture", ["phases.*.scale",
                                                         "instrument.background.c*",
                                                         "phases.*.texture.*"])],
                                    closing_window_tol=None))
    assert any(o.truncated_by.get("pattern.0 phases.0.texture", 0) >= 1 for o in outcomes)


def test_the_joint_rows_are_the_single_fits_rows_on_the_joint_columns():
    """One pattern's joint rows are its single-fit rows, column for column."""
    truth = rx.StephensStrain.isotropic(800.0, _cell())
    ins = _instrument(1.5406)
    data = _pattern(ins, 15.0, 80.0, truth)
    mt = MultiParameterTable(_structure(truth), [ins])
    mt.set_vary([_DOFS], True)
    table = mt.tables[0]
    model = compile_model(mt.structures[0], mt.instruments[0], data, mode="rietveld",
                          moving_paths=set(table.moving_paths))
    x0 = mt.x0()
    (joint,) = ls._joint_positivity_inequalities([model], mt, x0)
    (single,) = ls.strain_cone_inequalities(model, table, table.x0())
    assert joint.label == "pattern.0 phases.0.microstrain"
    assert np.array_equal(joint.T[:, mt.col_map(0)], single.T)
    assert np.array_equal(joint.c, single.c)
    assert joint.T @ x0 + joint.c == pytest.approx(single.T @ table.x0() + single.c)


def test_a_strain_coefficient_a_formula_sets_leaves_the_cone_to_the_guard():
    """A formula's row is written after C, so a cone row would hold that
    coefficient at its start value while the solve moves it (found with issue
    #2511).  No row is built, as no width floor is; the guard still reads the
    answer (``STEPHENS_STRAIN_NOT_POSITIVE``)."""
    truth = rx.StephensStrain.isotropic(800.0, _cell())
    ins = _instrument(1.5406)
    mt = MultiParameterTable(_structure(truth), [ins])
    mt.set_vary([_DOFS], True)
    table = mt.tables[0]
    model = compile_model(mt.structures[0], mt.instruments[0],
                          _pattern(ins, 15.0, 80.0, truth), mode="rietveld",
                          moving_paths=set(table.moving_paths))
    assert len(ls.strain_cone_inequalities(model, table, table.x0())) == 1
    dof = next(p for p in table.free_paths if ".microstrain.dof." in p)
    value = table.entries[table._paths[dof]].value
    table.add_parameter("vars.s", 1.0, vary=True)
    table.add_expression(dof, f"{value!r} * s^2", variables={"s": "vars.s"})
    assert any(".microstrain.dof." in p for p in table.free_paths)
    assert ls.strain_cone_inequalities(model, table, table.x0()) == []


# ------------------------------------------------------------------ the move
def _outside() -> rx.StephensStrain:
    """The 800 ppm ray with its S220 family negated: σ²(111) = 3·S400 − 3·S220
    is negative while (100) stays positive, so the start lies outside the cone
    on the stage's reflections (WP-2018 C12)."""
    s = dict(zip(S_NAMES, rx.StephensStrain.isotropic(800.0, _cell(), vary=False).values()))
    for name in ("s220", "s202", "s022"):
        s[name] = -s[name]
    return rx.StephensStrain.from_values([s[n] for n in S_NAMES])


def _dofs(block: rx.StephensStrain) -> dict[str, float]:
    table = ParameterTable(_structure(block), _instrument(1.5406))
    return {e.path: e.value for e in table.entries if ".microstrain.dof." in e.path}


def _outside_count(ref) -> int:
    """Reflections of the answer's frozen list with σ²(M) below the guard's
    tolerance of the largest |σ²(M)|."""
    from rietx.crystallography.stephens import sigma2_m
    from rietx.strategy.staged import STEPHENS_CONE_TOL

    block = ref.fitted_structure.phases[0].microstrain
    s = np.array([getattr(block, n).value for n in S_NAMES])
    sigma2 = np.asarray(sigma2_m(ref._model.phases[0].strain_monomials, s))
    return int((sigma2 < -STEPHENS_CONE_TOL * np.max(np.abs(sigma2))).sum())


def test_an_outside_start_moves_onto_the_ray_under_lm_and_the_move_is_recorded():
    """Under the default LM driver a caller's block that starts outside the
    cone is put on the isotropic ray at the stage's seed before the solve, its
    old values in ``strain_start_moved`` and its new ones in ``seeded``, and
    the cone is held from there (ruled by the maintainer 2026-11-17, #1576
    Q7b).  A specimen with no strain drives σ²(M) toward zero; before the
    move the driver dropped the cone rows at the outside start and the answer
    ended with all 11 reflections outside, ``STEPHENS_STRAIN_NOT_POSITIVE``
    the only sign."""
    data = _pattern(_instrument(1.5406), 15.0, 80.0, _zero())
    ref = rx.Refinement(_structure(_outside()), _instrument(1.5406), history=False)
    result = ref.fit(data, plan=_seed_plan(60))
    stage = result.stages[0]
    assert stage.strain_start_moved == pytest.approx(_dofs(_outside()), rel=1e-12)
    ray = _dofs(rx.StephensStrain.isotropic(1000.0, _cell()))
    assert {p: v for p, v in stage.seeded.items() if ".microstrain." in p} == \
        pytest.approx(ray, rel=1e-9)
    assert _outside_count(ref) == 0
    assert "STEPHENS_STRAIN_NOT_POSITIVE" not in {d.code for d in result.diagnostics}


def test_the_joint_runner_moves_a_shared_block_as_the_single_runner_does():
    """Two histograms sharing the block: the move is made once, on pattern 0's
    ray, keyed by the bare joint column, and recorded as the single runner
    records it."""
    patterns = [_pattern(_instrument(1.5406), 15.0, 80.0, _zero()),
                _pattern(_instrument(0.7107), 7.0, 36.0, _zero())]
    result = rx.JointRefinement(
        _structure(_outside()), [_instrument(1.5406), _instrument(0.7107)]
    ).fit(patterns, plan=_seed_plan(60))
    stage = result.stages[0]
    assert stage.strain_start_moved == pytest.approx(_dofs(_outside()), rel=1e-12)
    assert stage.seeded == pytest.approx(
        _dofs(rx.StephensStrain.isotropic(1000.0, _cell())), rel=1e-9)
    assert "STEPHENS_STRAIN_NOT_POSITIVE" not in {d.code for d in result.diagnostics}


def test_a_stage_with_no_strain_seed_moves_the_start_to_the_shipped_seed():
    """A stage naming no ``strain_seed`` still moves an outside start under
    LM, onto the ray at ``STRAIN_SEED_PPM``, the shipped plans' seed."""
    from rietx.strategy.staged import STRAIN_SEED_PPM

    data = _pattern(_instrument(1.5406), 15.0, 80.0, _zero())
    plan = rx.RefinementPlan(stages=[rx.Stage(
        name="strain", turn_on=["phases.*.scale", _DOFS], max_iter=1)],
        closing_window_tol=None)
    stage = rx.Refinement(_structure(_outside()), _instrument(1.5406),
                          history=False).fit(data, plan=plan).stages[0]
    assert stage.seeded == pytest.approx(
        _dofs(rx.StephensStrain.isotropic(STRAIN_SEED_PPM, _cell())), rel=1e-9)
    assert stage.strain_start_moved == pytest.approx(_dofs(_outside()), rel=1e-12)


@pytest.mark.parametrize("solver, block", [("trf", _outside),
                                           ("lm", lambda: rx.StephensStrain.isotropic(
                                               300.0, _cell()))],
                         ids=["trf_holds_no_cone", "lm_start_inside"])
def test_the_move_leaves_a_start_alone_where_the_cone_does_not_drop(solver, block):
    """The two arms where nothing moves: TRF holds no cone, so its start is
    the caller's; and an LM start inside the cone is a deliberate starting
    model, which the stage never overwrites."""
    data = _pattern(_instrument(1.5406), 15.0, 80.0, _zero())
    stage = rx.Refinement(_structure(block()), _instrument(1.5406), history=False,
                          solver=solver).fit(data, plan=_seed_plan(1)).stages[0]
    assert stage.strain_start_moved == {}
    assert not any(".microstrain." in p for p in stage.seeded)


@pytest.mark.parametrize("start", ["outside", "inside"])
def test_a_refit_pass_that_moves_the_block_records_the_value_it_first_moved(
        monkeypatch, start):
    """``strain_start_moved`` holds the value the block held when the stage
    first moved it.  A block the first solve moved keeps that entry, the
    caller's on a first stage, when the refit pass (``_run_stage``'s second
    solve, from the first solve's answer) moves it again.  A block only the
    refit pass moves records the fitted value it left the first solve with, and
    never the caller's (#2269 review, item 2).  The refit is forced
    (``_pawley_relayout`` reports a regroup) and the second compile is told the
    block is outside, which the cone the first solve held would not allow on
    this synthetic."""
    import sys

    refine_mod = sys.modules["rietx.refine"]    # ``rietx.refine`` is also a function
    asked: list[list[str]] = []
    real = refine_mod.strain_cone_outside

    def outside_again(model, table, x0):
        names = real(model, table, x0)
        asked.append(names)
        return names or (["phases.0.microstrain"] if len(asked) == 2 else [])

    relayouts = iter([1, 0])
    monkeypatch.setattr(refine_mod, "strain_cone_outside", outside_again)
    monkeypatch.setattr(refine_mod, "_pawley_relayout",
                        lambda *a, **k: next(relayouts, 0))
    block = _outside() if start == "outside" else rx.StephensStrain.isotropic(
        300.0, _cell())
    data = _pattern(_instrument(1.5406), 15.0, 80.0, _zero())
    ref = rx.Refinement(_structure(block), _instrument(1.5406), history=False)
    stage = ref.fit(data, plan=_seed_plan(60)).stages[0]
    assert len(asked) == 2 and not asked[1]
    assert bool(asked[0]) == (start == "outside")
    caller = _dofs(block)
    if start == "outside":
        assert stage.strain_start_moved == pytest.approx(caller, rel=1e-12)
    else:
        assert set(stage.strain_start_moved) == set(caller)
        assert stage.strain_start_moved != pytest.approx(caller, rel=1e-6)
