"""``fit`` with no plan refines the parameters set to refine, and only those (WP-2341).

The flags say which parameters move.  ``plan_from_flags`` says when.  The real
fits are on NAC (11-BM), whose unordered fit from the CIF cell lands at
Rwp 0.30-0.38 against 0.14, so it fails if the order is lost."""

import fnmatch
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx import Parameter, Refinement
from rietx.help import PARAMETER_HELP
from rietx.schemas.instrument import BackgroundChebyshev
from rietx.strategy.staged import (
    PARAMETER_FAMILY_ORDER,
    PLAN_PRESETS,
    ROUGHNESS_SEED,
    STRAIN_SEED_PPM,
    plan_from_flags,
)
from tests.test_refine_synthetic import perturbed_models, synthesize

DATA = Path(__file__).parent / "data"
LIMITS = (2.0, 24.0)
SCALE_BKG = ["phases.*.scale", "instrument.background.*"]
CELL = "phases.*.cell.*"
WIDTHS = "instrument.profile.*"
ZERO = "instrument.zero_shift"
BISO = "phases.*.atoms.*.biso"


@pytest.fixture(scope="module")
def nac():
    return rx.read_pattern(DATA / "11BM_NAC.fxye")


def _ref(cell_factor=1.0):
    structure = rx.Structure.from_cif(str(DATA / "cod_1000236.cif"))
    for edge in "abc":
        getattr(structure.phases[0].cell, edge).value *= cell_factor
    instrument = rx.Instrument.debye_scherrer(wavelength=0.4139090)
    instrument.profile.w.value = 2e-5
    instrument.profile.x.value = 2e-3
    instrument.background = BackgroundChebyshev.with_terms(6)
    return rx.Refinement(structure, instrument)


def _fit(ref, data, **kw):
    return ref.fit(data, two_theta_limits=LIMITS, **kw)


def _refined(result):
    return {p.path for p in result.parameters if p.vary}


def _matching(ref, globs):
    globs = [globs] if isinstance(globs, str) else globs
    return {r.path for r in ref.parameters() if r.tie is None and not r.locked
            and any(fnmatch.fnmatchcase(r.path, g) for g in globs)}


def _caf2():
    def at(v):
        return rx.Parameter(value=v)
    return rx.Phase(
        name="CaF2", space_group="F m -3 m", cell=rx.Cell.cubic(5.4631),
        scale=rx.Parameter(value=1e-6),
        atoms=[rx.Atom(label="Ca1", species="Ca", x=at(0), y=at(0), z=at(0), biso=at(0.6)),
               rx.Atom(label="F1", species="F", x=at(.25), y=at(.25), z=at(.25),
                       biso=at(0.8))])


# --- what refines ------------------------------------------------------------
def test_a_fit_refines_the_flagged_parameters_and_nothing_else(nac):
    ref = _ref()
    ref.set_vary([*SCALE_BKG, CELL], True)
    assert _refined(_fit(ref, nac)) == _matching(ref, [*SCALE_BKG, CELL])


def test_flags_add_up_from_fit_to_fit(nac):
    """The way GSAS-II, FullProf and TOPAS are driven: flag, fit, flag more, fit."""
    ref, on = _ref(), []
    for more in (SCALE_BKG, [CELL], [BISO]):
        on += more
        ref.set_vary(more, True)
        assert _refined(_fit(ref, nac)) == _matching(ref, on)


def test_a_flag_taken_back_stops_refining(nac):
    ref = _ref()
    ref.set_vary([*SCALE_BKG, CELL, WIDTHS], True)
    _fit(ref, nac)
    ref.set_vary(CELL, False)
    result = _fit(ref, nac)
    assert not _refined(result) & _matching(ref, CELL)
    ref.set_vary(WIDTHS, None)
    assert _refined(_fit(ref, nac)) == _matching(ref, SCALE_BKG)


def test_a_flag_written_on_the_model_counts(nac):
    ref = _ref()
    ref.structure.phases[0].scale.vary = True
    ref.set_vary("instrument.background.*", False)
    assert _refined(_fit(ref, nac)) == {"phases.0.scale"}


@pytest.mark.parametrize("factor", [1.0, 1.0005, 1.001])
def test_every_flag_at_once_reaches_the_answer_from_a_rough_cell(nac, factor):
    ref = _ref(factor)
    ref.set_vary([*SCALE_BKG, ZERO, CELL, WIDTHS, "phases.*.atoms.*.dof.*", BISO], True)
    result = _fit(ref, nac)
    a = next(p for p in result.parameters if p.path == "phases.0.cell.a")
    assert result.status == "converged"
    assert result.statistics.rwp < 0.14
    assert a.value == pytest.approx(10.251214, abs=a.stderr)


# --- presets -----------------------------------------------------------------
def test_a_preset_is_flags_and_lands_where_its_plan_does(nac):
    by_flag, by_plan = _ref(), _ref()
    changed = by_flag.use_preset("mccusker_default")
    assert set(changed) == {r.path for r in by_flag.parameters() if r.vary is True}
    flags, plan = _fit(by_flag, nac), _fit(by_plan, nac, plan="mccusker_default")
    assert _refined(flags) == _refined(plan)
    assert flags.statistics.rwp == pytest.approx(plan.statistics.rwp, abs=1e-6)


def test_a_preset_leaves_a_fix_alone_whichever_came_first(nac):
    first, second = _ref(), _ref()
    first.set_vary(ZERO, False)
    assert ZERO not in first.use_preset("mccusker_default")
    second.use_preset("mccusker_default")
    second.set_vary(ZERO, False)
    for ref in (first, second):
        assert ZERO not in _refined(_fit(ref, nac))


def test_a_flag_added_to_a_preset_refines_beside_it(nac):
    """Four fresh readers of this script all expected the preset's set plus Biso."""
    ref = _ref()
    preset = set(ref.use_preset("mccusker_default"))
    _fit(ref, nac)
    ref.set_vary(BISO, True)
    assert _refined(_fit(ref, nac)) == preset | _matching(ref, BISO)


def test_a_preset_name_is_checked_and_a_tighter_plan_is_refused():
    ref = _ref()
    with pytest.raises(ValueError, match="did you mean 'mccusker_default'"):
        ref.use_preset("mccusker_defualt")
    with pytest.raises(ValueError, match=r'plan=.lab_calibrate'):
        ref.use_preset("lab_calibrate")
    assert all(r.vary is None for r in ref.parameters())


def test_a_preset_is_recorded_in_the_history(nac):
    ref = _ref()
    ref.set_vary(SCALE_BKG, True)
    _fit(ref, nac)
    changed = ref.use_preset("mccusker_default")
    assert ref.history.nodes[ref._head_id].action.turn_on == changed


# --- refusals ----------------------------------------------------------------
@pytest.mark.parametrize("mode", ["rietveld", "lebail", "pawley"])
def test_nothing_flagged_is_refused_and_names_the_way_on(nac, mode):
    ref = _ref()
    with pytest.raises(ValueError, match="no parameter is set to refine") as err:
        _fit(ref, nac, mode=mode)
    assert "use_preset" in str(err.value) and "set_vary" in str(err.value)
    assert ref.history is None or len(ref.history) == 0


def test_flags_the_mode_fixes_are_nothing_to_refine(nac):
    ref = _ref()
    ref.set_vary(BISO, True)
    with pytest.raises(ValueError, match="fixed by mode='lebail'"):
        _fit(ref, nac, mode="lebail")


def test_a_phase_added_after_the_flags_is_refused_until_it_is_decided(nac):
    """Unrefused, the added phase keeps its scale: Rwp 0.135 against 0.096."""
    ref = _ref()
    ref.use_preset("mccusker_default")
    _fit(ref, nac)
    structure = ref.fitted_structure.model_copy(deep=True)
    structure.phases.append(_caf2())
    ref.edit(structure=structure)
    with pytest.raises(ValueError, match=r"phases\.1\.scale \(CaF2\)"):
        _fit(ref, nac)
    assert set(ref.use_preset("mccusker_default")) == {"phases.1.scale", "phases.1.cell.a"}
    assert _fit(ref, nac).statistics.rwp < 0.10


def test_a_rietveld_fit_after_a_pawley_preset_asks_about_the_scale(nac):
    """Unrefused, the scale stays where it was built and Rwp is 37116."""
    ref = _ref()
    ref.use_preset("pawley_default")
    _fit(ref, nac, mode="pawley")
    with pytest.raises(ValueError, match=r"phases\.0\.scale"):
        _fit(ref, nac)
    ref.set_vary("phases.0.scale", True)
    assert _fit(ref, nac).statistics.rwp < 0.15


def test_a_scale_kept_on_purpose_is_not_asked_about(nac):
    ref = _ref()
    ref.set_vary([*SCALE_BKG, CELL], True)
    _fit(ref, nac)
    ref.set_vary("phases.0.scale", False)
    assert "phases.0.scale" not in _refined(_fit(ref, nac))


# --- the order ---------------------------------------------------------------
def test_every_flag_lands_in_exactly_one_stage():
    paths = [g.replace("*", "0") for g in PARAMETER_HELP] + ["a.path.no.family.names"]
    stages = plan_from_flags(paths).stages
    # the last stage frees nothing new: it names S/L again to start it off zero
    freed = [p for s in stages[:-1] for p in s.turn_on]
    assert sorted(freed) == sorted(paths) and set(stages[-1].turn_on) <= set(freed)
    assert "a.path.no.family.names" in stages[-2].turn_on


@pytest.mark.parametrize("name", sorted(set(PLAN_PRESETS) - {"magnetic_width"}))
def test_the_order_never_contradicts_a_preset(name):
    """``magnetic_width`` is left out: it frees the moment twice, by design."""
    globs = [g for f in PARAMETER_FAMILY_ORDER for g in f.globs]
    rank = {}
    for i, stage in enumerate(
            plan_from_flags([g.replace("*", "0") for g in globs]).stages[:-1]):
        rank.update(dict.fromkeys(stage.turn_on, i))
    last = -1
    for stage in PLAN_PRESETS[name]().stages:
        here = [rank[p] for p in rank if any(fnmatch.fnmatchcase(p, g) for g in stage.turn_on)]
        assert min(here) >= last, stage.name
        last = min(here)


def test_a_stage_carries_the_seed_its_preset_gives_the_family():
    stages = plan_from_flags(["instrument.geometry.surface_roughness.a",
                              "phases.0.microstrain.dof.0", "phases.0.scale"]).stages
    assert [(s.name, s.seed, s.strain_seed) for s in stages] == [
        ("scale_bkg", 0.0, 0.0), ("sample_profile", 0.0, STRAIN_SEED_PPM),
        ("roughness", ROUGHNESS_SEED, 0.0), ("final", 0.0, 0.0)]
    assert np.isfinite(STRAIN_SEED_PPM)


# --- beside the other modes --------------------------------------------------
def test_one_preset_serves_a_pawley_fit_and_the_rietveld_fit_after_it(nac):
    """The skill's worked default.  The atoms' flags cost Pawley no stage and
    are recorded, and the Rietveld fit then refines them."""
    ref = _ref()
    ref.use_preset("mccusker_structural")
    pawley = _fit(ref, nac, mode="pawley")
    assert [s.name for s in pawley.stages] == ["scale_bkg", "positions", "cell",
                                               "profile_w", "profile", "final"]
    assert set(pawley.stages[-1].fixed_by_mode) >= {"phases.0.atoms.0.biso"}
    ref.set_vary([WIDTHS, ZERO], False)
    result = _fit(ref, nac)
    assert not _refined(result) & {ZERO, *_matching(ref, WIDTHS)}
    assert _refined(result) >= _matching(ref, [*SCALE_BKG, CELL, BISO])


@pytest.mark.parametrize("mode", ["rietveld", "lebail", "pawley"])
def test_every_preset_a_refusal_names_can_be_used(nac, mode):
    with pytest.raises(ValueError) as err:
        _fit(_ref(), nac, mode=mode)
    named = [n for n in PLAN_PRESETS if f"'{n}'" in str(err.value)]
    assert "mccusker_default" in named and "lab_calibrate" not in named
    for name in named:
        _ref().use_preset(name)


# --- what an independent review broke on 2026-12-21, kept fixed --------------

def test_a_variable_a_scale_follows_is_freed_with_the_scales():
    """Freed last, by its own name, it left the scale at its start (Rwp 0.77)."""
    data = synthesize()
    ref = Refinement(*perturbed_models())
    start = ref.structure.phases[0].scale.value
    ref.add_variable("s", start)
    ref.tie("phases.0.scale", "vars.s")
    ref.use_preset("mccusker_default")
    ref.set_vary("vars.s", True)
    result = ref.fit(data)
    first = next(s for s in result.stages if "vars.s" in s.freed)
    assert first.name == "scale_bkg"
    assert result.statistics.rwp < 0.05


def test_a_scale_that_follows_an_undecided_variable_is_refused():
    ref = Refinement(*perturbed_models())
    ref.use_preset("mccusker_default")
    ref.add_variable("s", 9e-4)
    ref.tie("phases.0.scale", "vars.s")
    with pytest.raises(ValueError, match=r"vars\.s, which phases\.0\.scale follows"):
        ref.fit(synthesize())
    ref.set_vary("vars.s", False)      # an answer, so the fit runs
    ref.fit(synthesize())


def test_a_parameter_set_to_refine_that_follows_an_undecided_one_is_refused():
    ref = Refinement(*perturbed_models())
    ref.use_preset("mccusker_default")
    ref.set_vary("phases.0.atoms.1.biso", True)
    ref.tie("phases.0.atoms.1.biso", "phases.0.atoms.0.biso")
    with pytest.raises(ValueError, match=r"atoms\.0\.biso, which phases\.0\.atoms\.1"):
        ref.fit(synthesize())


def test_a_background_replaced_after_the_flags_were_set_is_refused():
    data = synthesize()
    ref = Refinement(*perturbed_models())
    ref.use_preset("mccusker_default")
    ref.fit(data)
    instrument = ref.fitted_instrument.model_copy(deep=True)
    instrument.background = rx.BackgroundChebyshev.with_terms(8)
    ref.edit(instrument=instrument)
    with pytest.raises(ValueError, match=r"instrument\.background\.\*"):
        ref.fit(data)
    ref.set_vary("instrument.background.*", True)
    assert ref.fit(data).statistics.rwp < 0.05


def test_evaluating_a_flagged_model_asks_nothing_of_the_flags():
    data = synthesize()
    ref = Refinement(*perturbed_models())
    ref.use_preset("mccusker_default")
    fitted = ref.fit(data)
    before = ref.structure.model_dump_json()
    assert ref.evaluate(data).statistics.rwp == pytest.approx(
        fitted.statistics.rwp, rel=1e-3)
    assert not [p.path for p in ref.evaluate(data).parameters if p.vary]
    assert len(ref.reflection_table(data))
    assert ref.structure.model_dump_json() == before


def test_a_wildcard_skips_a_box_at_zero_and_a_literal_is_refused_before_work():
    structure, instrument = perturbed_models()
    instrument.profile.box_a = Parameter(value=0.0)
    instrument.profile.box_b = Parameter(value=0.0)
    ref = Refinement(structure, instrument)
    ref.use_preset("mccusker_default")
    assert not [p for p in ref.set_vary("instrument.profile.*", True) if "box" in p]
    ref.fit(synthesize())
    nodes = len(ref.history)
    ref.set_vary("instrument.profile.box_a", True)
    with pytest.raises(ValueError, match="box_a = box_b = 0"):
        ref.fit(synthesize())
    assert len(ref.history) == nodes + 1      # the set_vary, and no stage


def test_unhold_beside_flags_says_the_parameter_stays_put():
    ref = Refinement(*perturbed_models())
    ref.use_preset("mccusker_default")
    ref.hold("phases.0.cell.a")
    with pytest.warns(UserWarning, match="nothing sets them to refine"):
        ref.unhold("phases.0.cell.a")


def test_every_parameter_fixed_is_refused_with_the_way_out():
    ref = Refinement(*perturbed_models())
    ref.set_vary("*", False)
    with pytest.raises(ValueError, match=r'ref\.set_vary\("\*", None\) clears'):
        ref.fit(synthesize())
    ref.set_vary("*", None)
    ref.use_preset("mccusker_default")
    ref.fit(synthesize())


@pytest.mark.parametrize("target, stage", [
    ("instrument.profile.w", "profile_w"), ("instrument.zero_shift", "positions")])
def test_a_path_is_placed_by_the_earliest_row_it_moves(target, stage):
    plan = plan_from_flags(["vars.q", "phases.0.scale", "phases.0.atoms.0.biso"],
                           {"vars.q": ["vars.q", target]})
    assert next(s.name for s in plan.stages if "vars.q" in s.turn_on) == stage


def test_a_plan_from_flags_ends_with_a_pass_that_frees_nothing_more():
    assert plan_from_flags(["phases.0.scale", "phases.0.cell.a"]).stages[-1].turn_on == []
    assert len(plan_from_flags(["phases.0.scale"]).stages) == 1


# --- series and joint fits ---------------------------------------------------

def _flagged_models():
    ref = Refinement(*perturbed_models())
    ref.use_preset("mccusker_default")
    return ref.structure, ref.instrument


def _joint_ref(**kw):
    structure, instrument = perturbed_models()
    return rx.JointRefinement(structure, [instrument, instrument.model_copy(deep=True)], **kw)


@pytest.mark.parametrize("staged", [None, True, False])
def test_a_series_refines_its_models_flags_and_lands_where_the_plan_does(staged):
    data = [synthesize()] * 2
    flags = rx.refine_sequential(data, *_flagged_models(), staged=staged, telemetry=False)
    plan = rx.refine_sequential(data, *perturbed_models(), staged=staged, telemetry=False,
                                plan="mccusker_default")
    for a, b in zip(flags.entries, plan.entries, strict=True):
        assert a.status == b.status == "converged"
        assert a.statistics.rwp == pytest.approx(b.statistics.rwp, abs=1e-5)


def test_a_series_with_nothing_set_is_refused_before_a_run_is_recorded(tmp_path):
    with pytest.raises(ValueError, match="no parameter is set to refine"):
        rx.refine_sequential([synthesize()] * 2, *perturbed_models(),
                             telemetry=tmp_path / "runs")
    assert not (tmp_path / "runs").exists()


def test_a_setting_a_hook_leaves_open_stops_the_series_naming_the_pattern():
    """Not a pattern that failed: no other rung could answer it."""
    def constrain(index, ref):
        if index == 1:
            ref.add_variable("s", ref.structure.phases[0].scale.value)
            ref.tie("phases.0.scale", "vars.s")

    with pytest.raises(ValueError, match=r"pattern 1 .*vars\.s, which phases\.0\.scale"):
        rx.refine_sequential([synthesize()] * 2, *_flagged_models(),
                             constrain=constrain, telemetry=False)


def test_a_joint_fit_refines_its_flags_and_lands_where_the_plan_does():
    data = [synthesize()] * 2
    by_flag, by_plan = _joint_ref(), _joint_ref()
    changed = by_flag.use_preset("mccusker_default")
    flags = by_flag.fit(data, telemetry=False)
    plan = by_plan.fit(data, plan="mccusker_default", telemetry=False)
    assert _refined(flags) == _refined(plan) == set(changed)
    assert flags.statistics.rwp == pytest.approx(plan.statistics.rwp, abs=1e-6)
    # a parameter each pattern has is placed by its own family, not last
    assert [s.name for s in flags.stages] == ["scale_bkg", "positions", "cell",
                                              "profile_w", "profile", "final"]


def test_flags_on_the_models_reach_a_joint_fit_pattern_by_pattern():
    structure, instrument = _flagged_models()
    other = instrument.model_copy(deep=True)
    other.zero_shift.vary = False
    result = rx.refine_joint([synthesize()] * 2, structure, [instrument, other],
                             telemetry=False)
    assert {p for p in _refined(result) if "zero_shift" in p} == {
        "pattern.0.instrument.zero_shift"}


def test_a_joint_fit_refuses_what_a_single_fit_refuses():
    data = [synthesize()] * 2
    with pytest.raises(ValueError, match="no parameter is set to refine"):
        _joint_ref().fit(data, telemetry=False)
    ref = _joint_ref()
    ref.use_preset("mccusker_default")
    ref.set_vary("pattern.1.phases.0.scale", None)
    with pytest.raises(ValueError, match=r"whether to refine pattern\.1\.phases\.0\.scale"):
        ref.fit(data, telemetry=False)
    ref = _joint_ref()
    ref.set_vary(BISO, True)
    with pytest.raises(ValueError, match="no stage of the plan frees"):
        ref.fit(data, plan="mccusker_default", telemetry=False)


def test_a_joint_fix_holds_against_a_plan():
    ref = _joint_ref()
    assert ref.set_vary("instrument.zero_shift", False) == [
        "pattern.0.instrument.zero_shift", "pattern.1.instrument.zero_shift"]
    result = ref.fit([synthesize()] * 2, plan="mccusker_default", telemetry=False)
    assert not any("zero_shift" in p for p in _refined(result))


def test_a_flag_on_a_row_a_joint_variable_drives_refines_the_variable():
    ref = _joint_ref()
    ref.use_preset("mccusker_default")
    ref.add_variable("B", 0.5)
    ref.tie("phases.0.atoms.0.biso", "vars.B")
    assert ref.set_vary("phases.0.atoms.0.biso", True) == ["vars.B"]
    assert "vars.B" in _refined(ref.fit([synthesize()] * 2, telemetry=False))
    ref.set_vary("vars.B", False)
    assert "vars.B" not in _refined(ref.fit([synthesize()] * 2, telemetry=False))


def test_patterns_that_disagree_on_a_shared_column_are_refused():
    structure, instrument = _flagged_models()
    other = instrument.model_copy(deep=True)
    other.zero_shift.vary = None
    with pytest.raises(ValueError, match="instrument.zero_shift is one column every pattern"):
        rx.JointRefinement(structure, [instrument, other],
                           declare=rx.Declaration(shared=["instrument.zero_shift"]))


def test_the_final_stage_starts_an_axial_ratio_off_zero():
    """S/L freed before the sample's widths can end at zero, where nothing
    moves it again.  The last stage lifts it, S/L alone: H/L beside it at one
    value would tie the two columns (WP-1955)."""
    sl, hl = "instrument.geometry.axial_sl", "instrument.geometry.axial_hl"
    last = plan_from_flags(["phases.0.scale", sl, hl, "phases.0.lor_size"]).stages[-1]
    assert (last.name, last.turn_on) == ("final", [sl]) and last.seed > 0
    last = plan_from_flags([f"pattern.1.{sl}", "phases.0.scale"]).stages[-1]
    assert last.turn_on == [f"pattern.1.{sl}"]
    last = plan_from_flags(["phases.0.scale", "phases.0.lor_size"]).stages[-1]
    assert (last.name, last.turn_on, last.seed) == ("final", [], 0.0)


@pytest.mark.xdist_group("fit-from-flags")
def test_axial_divergence_driven_to_zero_is_recovered():
    """Every second point of the fluorapatite scan: the flag fit stopped with
    S/L at zero and chi-squared 2.718 against the plan's 2.694."""
    from pathlib import Path

    from rietx.viz import compare

    std = compare.STANDARD_BY_KEY["fap"]

    def halved():
        inp = std.build(Path("tests/data"))
        n = len(inp.data.two_theta)
        thin = {k: v[::2] if isinstance(v, list) and len(v) == n else v
                for k, v in inp.data.model_dump().items()}
        return inp, type(inp.data).model_validate(thin)

    inp, data = halved()
    kw = {"two_theta_limits": inp.two_theta_limits}
    planned = rx.Refinement(inp.structure, inp.instrument).fit(data, plan=inp.plan, **kw)
    inp, data = halved()
    ref = rx.Refinement(inp.structure, inp.instrument)
    ref.set_vary(list(dict.fromkeys(g for s in inp.plan.stages for g in s.turn_on)), True)
    flagged = ref.fit(data, **kw)
    at = {p.path: p for p in flagged.parameters}
    sl = at["instrument.geometry.axial_sl"]
    assert sl.value == pytest.approx(0.0148, abs=0.002) and not sl.at_bound
    for p in planned.parameters:
        if p.vary and p.stderr and ".background." not in p.path:
            assert abs(at[p.path].value - p.value) < 1.0 * p.stderr, p.path


# --- a formula, a fix and a hold --------------------------------------------
@pytest.mark.parametrize("joint", [False, True])
def test_a_formula_asks_for_the_variables_it_reads(joint):
    """A formula's target is locked with no tie, so it was asked about by
    neither rule: a scale stayed at its start and the fit said converged."""
    scale = "pattern.0.phases.0.scale" if joint else "phases.0.scale"

    def tied(vary):
        ref = _joint_ref() if joint else rx.Refinement(*perturbed_models())
        ref.set_vary([*SCALE_BKG, CELL], True)
        # undecided itself: a joint fit refines what a flagged row follows
        ref.set_vary(scale, None)
        ref.add_variable("k", 9e-4, vary=vary)
        ref.tie(scale, expression="k*1.0")
        return ref

    data = [synthesize()] * 2 if joint else synthesize()
    with pytest.raises(ValueError, match=rf"vars\.k, which {scale} follows"):
        tied(None).fit(data, telemetry=False)
    assert "vars.k" in _refined(tied(True).fit(data, telemetry=False))
    assert "vars.k" not in _refined(tied(False).fit(data, telemetry=False))


def test_a_plans_fix_leaves_a_row_set_to_refine_free_in_a_joint_fit():
    from rietx.strategy.staged import RefinementPlan, Stage

    zero = "instrument.zero_shift"
    plan = RefinementPlan(stages=[Stage("first", [*SCALE_BKG, zero]),
                                  Stage("second", [CELL], turn_off=[zero])])
    ref = _joint_ref()
    ref.set_vary(f"pattern.0.{zero}", True)
    result = ref.fit([synthesize()] * 2, plan=plan, telemetry=False)
    assert f"pattern.0.{zero}" in _refined(result)
    assert f"pattern.1.{zero}" not in _refined(result)
    second = next(s for s in result.stages if s.name == "second")
    assert second.kept_by_setting == [f"pattern.0.{zero}"]
    assert second.fixed == [f"pattern.1.{zero}"]


def test_a_joint_unhold_says_the_row_stays_fixed():
    ref = _joint_ref()
    ref.hold("phases.0.cell.a")
    ref.use_preset("mccusker_default")
    with pytest.warns(UserWarning, match=r"unhold released phases\.0\.cell\.a, and nothing"):
        ref.unhold("phases.0.cell.a")


def test_a_joint_setting_on_one_turn_direction_is_refused():
    """The body's rotation has one setting, so one direction would set all."""
    from tests.test_rigid_body import INS, Q_TRUE, body_structure

    rotation = "phases.0.rigid_bodies.0.rotation"
    ref = rx.JointRefinement(body_structure(Q_TRUE), [INS, INS.model_copy(deep=True)])
    with pytest.raises(ValueError, match=r"one refine setting.*rotation\.\*"):
        ref.set_vary(f"{rotation}.0", False)
    assert ref.set_vary(f"{rotation}.*", False) == [f"{rotation}.{k}" for k in range(3)]


@pytest.mark.parametrize("mode, plan", [("pawley", "pawley_default"), ("lebail", "profile_only")])
def test_the_refusal_of_a_fixed_profile_names_the_call_that_extracts(mode, plan):
    """Extracting intensities on a fixed profile is a real job (WP-2341, F7)."""
    ref = rx.Refinement(*perturbed_models())
    ref.set_vary("*", False)
    with pytest.raises(ValueError, match=rf'set_vary\("\*", False\), and name plan=.{plan}'):
        ref.fit(synthesize(), mode=mode)
    result = ref.fit(synthesize(), mode=mode, plan=plan, telemetry=False)
    assert result.status == "converged" and not _refined(result)


# --- staged= -----------------------------------------------------------------

def _all_at_once_stages(result):
    return [s.name for s in result.stages]


def test_staged_false_frees_every_flagged_row_in_one_stage():
    """The first fit too, where the default walks the stages."""
    data, runs = synthesize(), {}
    for staged in (None, False):
        ref = Refinement(*_flagged_models())
        ref.fit(data, staged=staged)
        runs[staged] = ref
    assert len(runs[None].result_.stages) > 2
    assert _all_at_once_stages(runs[False].result_) == ["all_at_once"]
    free = [{p.path for p in r.result_.parameters} for r in runs.values()]
    assert free[0] == free[1]
    assert "staged=False" in runs[False].summary()
    assert runs[False].result_.statistics.rwp == pytest.approx(
        runs[None].result_.statistics.rwp, abs=1e-4)


def test_staged_true_walks_the_stages_on_a_converged_model():
    ref = Refinement(*_flagged_models())
    data = synthesize()
    ref.fit(data)
    first = _all_at_once_stages(ref.result_)
    ref.fit(data)
    assert _all_at_once_stages(ref.result_) == ["warm_refit"]
    ref.fit(data, staged=True)
    assert _all_at_once_stages(ref.result_) == first


def test_staged_false_runs_a_named_plan_at_once_too():
    ref = Refinement(*perturbed_models())
    ref.fit(synthesize(), plan="mccusker_default", staged=False)
    assert _all_at_once_stages(ref.result_) == ["all_at_once"]


def test_staged_false_refuses_a_plan_that_fixes_something_partway():
    plan = rx.RefinementPlan(stages=[
        rx.Stage("a", ["phases.*.scale", "instrument.background.*"]),
        rx.Stage("b", ["phases.*.cell.*"], turn_off=["instrument.background.*"])])
    ref = Refinement(*perturbed_models())
    before = ref.structure.phases[0].scale.value
    with pytest.raises(ValueError, match="turn_off|fixes"):
        ref.fit(synthesize(), plan=plan, staged=False)
    assert ref.structure.phases[0].scale.value == before


def test_staged_false_in_a_series_and_a_joint_fit():
    data = synthesize()
    series = rx.refine_sequential([data] * 2, *_flagged_models(), staged=False,
                                  telemetry=False)
    assert [e.status for e in series.entries] == ["converged"] * 2
    joint = _joint_ref()
    joint.fit([data, data], plan="mccusker_default", staged=False)
    assert _all_at_once_stages(joint.result_) == ["all_at_once"]


def test_staged_reaches_the_fit_through_every_one_call_form():
    """``refine_joint`` took ``staged=`` and dropped it (issue #2562)."""
    data = synthesize()
    structure, instrument = perturbed_models()
    instruments = [instrument, instrument.model_copy(deep=True)]
    joint = rx.refine_joint([data] * 2, structure, instruments, plan="mccusker_default",
                            staged=False, telemetry=False)
    assert _all_at_once_stages(joint) == ["all_at_once"]
    single = rx.refine(data, *perturbed_models(), plan="mccusker_default",
                       staged=False, telemetry=False)
    assert _all_at_once_stages(single) == ["all_at_once"]
    # so a value the fit refuses is refused here too, before any work
    for call in (lambda: rx.refine(data, structure, instrument,
                                   plan="mccusker_default", staged="no"),
                 lambda: rx.refine_sequential([data] * 2, structure, instrument,
                                              plan="mccusker_default", staged="no"),
                 lambda: rx.refine_joint([data] * 2, structure, instruments,
                                         plan="mccusker_default", staged="no")):
        with pytest.raises(ValueError, match="staged takes True, False or None"):
            call()


@pytest.mark.parametrize("call", [
    lambda d: Refinement(*_flagged_models()).fit(d, refit="stages"),
    lambda d: rx.refine(d, *_flagged_models(), refit="single"),
    lambda d: rx.refine_sequential([d], *_flagged_models(), refit="stages"),
])
def test_the_retired_refit_names_its_replacement(call):
    with pytest.raises(TypeError, match="staged=True for refit='stages'"):
        call(synthesize())
