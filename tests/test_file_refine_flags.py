"""Refine flags read from another program's file (WP-2341 D2, tasks B2, B3 and B6).

A fit that names no plan refines what the file's author refined.  A named plan
replaces those flags, and a setting made in rietx holds through any plan."""

import copy

import numpy as np
import pytest

import rietx as rx
from rietx import Parameter
from rietx.crystallography.setting import change_basis
from rietx.io.projects.fullprof import from_structure as to_pcr
from rietx.io.projects.fullprof import read_fullprof_pcr
from rietx.io.projects.fullprof import to_structure as from_pcr
from rietx.io.projects.topas import from_structure as to_inp
from rietx.io.projects.topas import read_topas_inp
from rietx.io.projects.topas import to_structure as from_inp
from rietx.io.projects.topas_ties import TopasConstraints
from rietx.report import compare_rivals, predict_then_verify
from rietx.report.schemas import SuggestedAction
from rietx.schemas.common import file_setting, file_settings, mark_file_settings
from tests.test_refine_synthetic import perturbed_models, synthesize

ZERO = "instrument.zero_shift"
BKG = "instrument.background.*"
SCALE = "phases.0.scale"
A = "phases.0.cell.a"
B0 = "phases.0.atoms.0.biso"
B1 = "phases.0.atoms.1.biso"


def _imported():
    """A model as a reader hands it over: scale, cell and one B refined, the other B not."""
    structure, instrument = perturbed_models()
    phase = structure.phases[0]
    phase.scale.vary = phase.cell.a.vary = phase.atoms[0].biso.vary = True
    phase.atoms[1].biso.vary = False
    mark_file_settings(structure)
    for c in instrument.background.coefficients:     # the caller's own, as fit() asks
        c.vary = True
    return structure, instrument


def _refined(result):
    return {p.path for p in result.parameters if p.vary}


def _structural(result):
    return {p for p in _refined(result) if p.startswith("phases.")}


FILE_ROWS = {SCALE, A, B0}


# ------------------------------------------------------------------ the field

def test_the_mark_goes_with_the_flag_and_not_with_a_callers():
    p = Parameter(value=1.0, **file_setting(False))
    assert (p.vary, p.vary_from_file) == (False, True)
    assert Parameter(value=1.0, **file_setting(None)).vary_from_file is False
    assert copy.deepcopy(p).vary_from_file
    assert p.model_copy(update={"value": 2.0}).vary_from_file
    assert not p.model_copy(update={"vary": False}).vary_from_file
    p.vary = False                  # the same word, now the caller's
    assert not p.vary_from_file


def test_only_a_marked_parameter_stores_the_key():
    """A model nobody imported is stored byte for byte as it was."""
    plain, marked = Parameter(value=1.0, vary=False), Parameter(value=1.0, **file_setting(False))
    assert "vary_from_file" not in plain.model_dump_json()
    assert "vary_from_file" not in plain.model_dump()
    for p in (plain, marked):
        assert Parameter.model_validate_json(p.model_dump_json()) == p
    structure, _ = _imported()
    back = rx.Structure.model_validate_json(structure.model_dump_json())
    assert back == structure and len(file_settings(back)) == 4


# ------------------------------------------------------------------- one fit

def test_a_bare_fit_refines_what_the_file_refined():
    ref = rx.Refinement(*_imported())
    assert _structural(ref.fit(synthesize(), telemetry=False)) == FILE_ROWS


def test_a_named_plan_replaces_the_files_flags_and_keeps_the_callers():
    data = synthesize()
    ref = rx.Refinement(*_imported())
    ref.set_vary(ZERO, False)
    result = ref.fit(data, plan="mccusker_default", telemetry=False)
    plan = rx.Refinement(*perturbed_models())
    plan.set_vary(ZERO, False)
    plan.set_vary(BKG, True)
    want = plan.fit(data, plan="mccusker_default", telemetry=False)
    assert _refined(result) == _refined(want) and ZERO not in _refined(result)
    assert result.statistics.rwp == want.statistics.rwp
    rows = {r.path: r.vary for r in ref.parameters()}
    assert [rows[p] for p in (SCALE, A, B0, B1, ZERO)] == [None] * 4 + [False]


def test_a_setting_made_after_the_import_is_the_callers():
    """``False`` over the file's own ``False`` changes no word and still counts."""
    ref = rx.Refinement(*_imported())
    ref.set_vary(B1, False)
    result = ref.fit(synthesize(), plan="mccusker_structural", telemetry=False)
    assert B0 in _refined(result) and B1 not in _refined(result)


def test_a_refused_fit_leaves_the_files_flags():
    ref = rx.Refinement(*_imported())
    ref.set_vary("phases.0.lor_strain", True)     # the default plan frees no strain
    with pytest.raises(ValueError, match="freed by no stage"):
        ref.fit(synthesize(), plan="mccusker_default", telemetry=False)
    assert len(file_settings(ref.structure)) == 4


def test_going_back_to_the_import_brings_the_files_flags_back():
    data = synthesize()
    ref = rx.Refinement(*_imported())
    ref.fit(data, plan="mccusker_default", telemetry=False)
    root, cleared = list(ref.history.nodes.values())[:2]
    assert (cleared.action.kind, set(cleared.action.unset)) == ("set_vary", FILE_ROWS | {B1})
    ref.checkout(root.id)
    assert len(file_settings(ref.structure)) == 4
    assert _structural(ref.fit(data, telemetry=False)) == FILE_ROWS


def test_a_refit_is_recognised_after_the_flags_are_cleared():
    """Where a flag came from moves no value, so it is not in a re-fit's key."""
    from rietx.refine import _refit_key

    data = synthesize()
    ref = rx.Refinement(*_imported())
    before = _refit_key(ref, data, "rietveld", None)
    ref.set_vary("*", None)
    assert _refit_key(ref, data, "rietveld", None) == before


def test_a_stage_and_a_preset_replace_the_files_flags_too():
    ref = rx.Refinement(*_imported())
    ref.run_stage(synthesize(), rx.Stage("scale", [SCALE]))
    assert not file_settings(ref.structure)
    rows = {r.path: r.free for r in ref.parameters()}
    assert rows[SCALE] and not rows[B0]

    ref = rx.Refinement(*_imported())
    assert B1 in ref.use_preset("mccusker_structural")
    assert not file_settings(ref.structure)


def test_the_packages_own_refits_write_the_same_steps_for_a_files_flags():
    """A profile interval and a verify trial refit on branches of the history.

    Each branch once opened with a ``set_vary`` step clearing the file's flags."""
    data = synthesize()
    seen = []
    for from_file in (True, False):
        ref = rx.Refinement(*_imported())
        if not from_file:
            for p in file_settings(ref.structure):
                p.vary_from_file = False
        ref.fit(data, telemetry=False)
        n = len(ref.history.nodes)
        interval = ref.profile_interval(data, A, max_refits=4)
        verdict = predict_then_verify(ref, data, SuggestedAction(
            kind="refine_zero_shift", confidence=1.0, parameter_paths=[ZERO], rationale=""))
        steps = list(ref.history.nodes.values())[n:]
        assert len(file_settings(ref.structure)) == (4 if from_file else 0)
        seen.append(([s.action.kind for s in steps],
                     interval.lower, interval.upper, verdict.observed_delta_chi2))
    assert seen[0] == seen[1]
    assert "set_vary" not in seen[0][0] and seen[0][0].count("stage") > 1


def test_suggest_offers_a_row_the_file_left_unrefined():
    ref = rx.Refinement(*_imported())
    ref.fit(synthesize(), telemetry=False)

    def offered():
        found = ref.suggest(synthesize(), top_n=50, include=B1)
        return B1 in found.model_dump_json()

    before = offered()
    ref.set_vary(B1, False)
    assert before and not offered()


@pytest.mark.parametrize("history", [True, False])
@pytest.mark.parametrize("paths", [[B1], ["phases.*.atoms.*.biso"]])
def test_a_verify_trial_frees_what_the_next_stage_would(paths, history):
    """A row the file left unrefined is one ``suggest`` offers and a stage frees.

    The trial refused it by name, and under a glob left it out of the fit it
    judged without a word."""
    data = synthesize()
    ref = rx.Refinement(*_imported(), history=history)
    ref.structure.phases[0].atoms[1].biso.value += 0.4
    ref.fit(data, telemetry=False)
    before = [(r.path, r.value, r.vary, r.vary_from_file, r.free) for r in ref.parameters()]
    verdict = predict_then_verify(ref, data, SuggestedAction(
        kind="refine_biso", confidence=1.0, parameter_paths=paths, rationale=""))
    assert [(r.path, r.value, r.vary, r.vary_from_file, r.free)
            for r in ref.parameters()] == before
    assert verdict.observed_delta_chi2 > 0.1, verdict.reason
    assert B1 in verdict.comparison.model_dump_json()
    chi2 = ref.result_.statistics.chi2
    stage = ref.run_stage(data, rx.Stage("next", paths), telemetry=False)
    assert B1 in _refined(stage)
    assert chi2 - stage.statistics.chi2 == pytest.approx(
        verdict.observed_delta_chi2, rel=1e-6)


def test_a_rival_comparison_takes_a_row_the_file_left_unrefined():
    data = synthesize()
    pair = (ZERO, "instrument.geometry.capillary_offset_along_beam")
    seen = []
    for from_file in (True, False):
        structure, instrument = _imported()
        instrument.geometry.goniometer_radius_mm = 200.0
        instrument.zero_shift.vary = False if from_file else None
        instrument.zero_shift.vary_from_file = from_file
        ref = rx.Refinement(structure, instrument)
        ref.fit(data, telemetry=False)
        rivals = compare_rivals(ref, data, pair).rivals
        assert rivals[0].freed_value is not None
        seen.append([(f.chi2, f.n_free) for f in rivals])
    assert seen[0] == seen[1]


def test_a_profile_interval_of_an_unrefined_row_names_the_file():
    """The fit is no minimum along a row it did not refine."""
    data = synthesize()
    ref = rx.Refinement(*_imported())
    ref.fit(data, telemetry=False)
    with pytest.raises(ValueError, match="left unrefined by the imported file"):
        ref.profile_interval(data, B1, max_refits=1)


# --------------------------------------------------------- series and joint

@pytest.mark.parametrize("plan", [None, "mccusker_default"])
def test_a_series_treats_the_files_flags_as_one_fit_does(plan):
    data = [synthesize()] * 2
    structure, instrument = _imported()
    result = rx.refine_sequential(data, structure, instrument, plan=plan, telemetry=False)
    single = rx.Refinement(*_imported()).fit(data[0], plan=plan, telemetry=False)
    for entry in result.entries:
        assert {p.path for p in entry.parameters if p.vary
                and p.path.startswith("phases.")} == _structural(single)
    assert len(file_settings(structure)) == 4         # the caller's models are untouched
    assert all(e.held_values is None or B1 not in e.held_values for e in result.entries)


def test_a_models_own_fix_holds_on_every_pattern_and_rung_of_a_series():
    """B4: the caller's ``False`` on the models, against a plan that frees it."""
    data = [synthesize()] * 2
    structure, instrument = _imported()
    instrument.zero_shift.vary = False
    for factor in (None, 1e-9):             # the second sends every pattern up the rungs
        result = rx.refine_sequential(data, structure, instrument, plan="mccusker_default",
                                      reseed_factor=factor, telemetry=False)
        assert not any(p.path == ZERO and p.vary for e in result.entries for p in e.parameters)
        assert any(p.path == A and p.vary for p in result.entries[1].parameters)


def test_a_joint_fit_treats_the_files_flags_as_one_fit_does():
    data = [synthesize()] * 2
    structure, instrument = _imported()
    pair = [instrument, instrument.model_copy(deep=True)]

    def fitted(plan):
        ref = rx.JointRefinement(copy.deepcopy(structure), copy.deepcopy(pair))
        paths = _refined(ref.fit(data, plan=plan, telemetry=False))
        return {p.split("pattern.0.")[-1] for p in paths if "pattern.1." not in p}

    by_flag, by_plan = fitted(None), fitted("mccusker_default")
    assert {p for p in by_flag if p.startswith("phases.")} == FILE_ROWS
    assert ZERO not in by_flag and ZERO in by_plan and B0 not in by_plan


# --------------------------------------------------- a model that is rewritten

def test_a_change_of_setting_carries_the_mark():
    cell = rx.Cell(**{n: Parameter(value=v, **file_setting(f)) for n, v, f in (
        ("a", 5.0, True), ("b", 6.0, False), ("c", 7.0, True),
        ("alpha", 90.0, False), ("beta", 90.0, False), ("gamma", 90.0, False))})
    phase = rx.Phase(name="p", space_group="P 2 2 2", cell=cell, atoms=[rx.Atom(
        label="A", species="Fe", x=Parameter(value=0.1, **file_setting(True)),
        y=Parameter(value=0.2, vary=False), z=Parameter(value=0.3))])
    out = change_basis(phase, [[0, 1, 0], [0, 0, 1], [1, 0, 0]])
    new = {round(getattr(out.cell, n).value): getattr(out.cell, n) for n in "abc"}
    assert [(new[k].vary, new[k].vary_from_file) for k in (5, 6, 7)] == [
        (True, True), (False, True), (True, True)]
    xyz = {round(getattr(out.atoms[0], n).value, 1): getattr(out.atoms[0], n) for n in "xyz"}
    assert [(xyz[k].vary, xyz[k].vary_from_file) for k in (0.1, 0.2, 0.3)] == [
        (True, True), (False, False), (None, False)]


# ------------------------------------------------------------------ the files

INP = '''r_exp 1
str
  phase_name "NaCl"
  space_group "Fm-3m"
  scale 0.5
  a @ 5.64
  site Na x @ 0 y @ 0 z @ 0 occ Na+1 1 beq !b1 0.5
  site Cl x 0.5 y 0.5 z 0.5 occ Cl-1 1 beq = 1.2/2;
'''


def test_a_topas_number_with_no_name_is_a_constant(tmp_path):
    """Technical Reference § 2.1: a parameter is refined where it has a name or an
    ``@``.  A plain number is a constant, and an equation is a constraint."""
    path = tmp_path / "a.inp"
    path.write_text(INP, encoding="utf-8")
    diags = []
    phase = from_inp(read_topas_inp(path), diagnostics=diags).phases[0]
    na, cl = phase.atoms
    assert phase.scale.vary is None
    assert phase.cell.a.vary is True and phase.cell.b.vary is None    # b is not stated
    assert na.biso.vary is False and cl.biso.vary is None
    assert (cl.x.vary, na.occ.vary) == (False, False)


def test_a_flag_on_a_fixed_site_is_held_and_said(tmp_path):
    """The origin of Fm-3m has nowhere to go.  The table refuses a caller's flag
    there, so without this no such file could be refined."""
    path = tmp_path / "a.inp"
    path.write_text(INP, encoding="utf-8")
    diags = []
    structure = from_inp(read_topas_inp(path), diagnostics=diags)
    (said,) = [d for d in diags if d.code == "TOPAS_COORDINATES_SYMMETRY_FIXED"]
    assert "(Na)" in said.message and said.where == ["phases.0.atoms.0.x"]
    x = structure.phases[0].atoms[0].x
    assert (x.vary, x.vary_from_file) == (False, True)
    rx.Refinement(structure, rx.Instrument.bragg_brentano()).parameters()


@pytest.mark.parametrize("stated", ["0.5", "!s 0.5", "@ 0.5"])
def test_a_held_scale_is_held_only_on_rietxs_own_convention(tmp_path, stated):
    """TOPAS's neutron scale is 100 of rietx's.  Held there, every intensity would
    be off by that, and a fit with no plan would say nothing."""
    path = tmp_path / "a.inp"
    path.write_text(INP.replace("scale 0.5", f"scale {stated}").replace(
        "str\n", "xdd\n neutron_data\n str\n", 1), encoding="utf-8")
    model = read_topas_inp(path)
    as_stated = from_inp(model).phases[0].scale
    converted = from_inp(model, scale="rietx").phases[0].scale
    assert (as_stated.value, converted.value) == (0.5, 0.005)
    flag = "@" in stated
    assert (as_stated.vary, converted.vary) == (True if flag else None, flag)
    cons = TopasConstraints()
    structure = from_inp(model, constraints=cons)
    assert cons.free.get(SCALE) is not False
    if not flag:
        ref = rx.Refinement(structure, rx.Instrument.constant_wavelength_neutron(1.5))
        with pytest.raises(ValueError, match=SCALE.replace(".", "[.]")):
            ref.fit(synthesize())


def test_a_held_fullprof_scale_is_left_undecided(tmp_path):
    structure = _flagged_nacl()
    structure.phases[0].scale.vary = False
    path = tmp_path / "a.pcr"
    path.write_text(to_pcr(structure), encoding="utf-8")
    scale = from_pcr(read_fullprof_pcr(path)).phases[0].scale
    assert (scale.vary, scale.vary_from_file) == (None, False)


def test_only_a_histogram_the_phase_is_in_frees_its_scale():
    """A ``.EXP`` may hold a histogram another phase was fitted to."""
    import dataclasses

    from rietx.io.projects.gsas import read_gsas_exp, to_structure
    from tests.test_projects_gsas import FAP

    model = read_gsas_exp(FAP)
    (own,) = model.histograms
    assert own.refine_scale and to_structure(model).phases[0].scale.vary is True
    elsewhere = dataclasses.replace(own, number=own.number + 1)
    held = dataclasses.replace(own, refine_scale=False)
    other = dataclasses.replace(model, histograms=(held, elsewhere))
    assert to_structure(other).phases[0].scale.vary is None


def test_a_recipe_flag_on_a_fixed_site_is_held_and_said():
    import json

    from tests.test_recipe import LAB6

    doc = json.loads((LAB6 / "input.json").read_text(encoding="utf-8"))
    doc["payload"]["phases"]["LaB6"]["parameterization"]["atoms"]["La"]["x"][1] = True
    recipe = rx.read_recipe(doc)
    (said,) = [d for d in recipe.diagnostics if d.code == "RECIPE_COORDINATES_SYMMETRY_FIXED"]
    assert "(La)" in said.message
    assert recipe.structure.phases[0].atoms[0].x.vary is False


def _flagged_nacl():
    return rx.Structure(phases=[rx.Phase(
        name="NaCl", space_group="F m -3 m", cell=rx.Cell.cubic(5.64, vary=True),
        atoms=[rx.Atom(label="Na", species="Na+", x=Parameter(value=0.0),
                       y=Parameter(value=0.0), z=Parameter(value=0.0),
                       biso=Parameter(value=0.5, vary=True)),
               rx.Atom(label="Cl", species="Cl-", x=Parameter(value=0.5),
                       y=Parameter(value=0.5), z=Parameter(value=0.5),
                       biso=Parameter(value=0.6))],
        scale=Parameter(value=1e-3, min=0.0, vary=True))])


def test_a_codeword_on_a_fixed_site_is_held_and_said(tmp_path):
    path = tmp_path / "a.pcr"
    text = to_pcr(_flagged_nacl())
    path.write_text(text, encoding="utf-8")
    model = read_fullprof_pcr(path)
    atom = model.phases[0].atoms[0]
    coded = type(atom.values["x"])(value=0.0, codeword=91.0)
    atom.values["x"] = coded
    diags = []
    structure = from_pcr(model, diagnostics=diags)
    assert [d.where for d in diags if d.code == "FULLPROF_COORDINATES_SYMMETRY_FIXED"] == [
        ["phases.0.atoms.0.x"]]
    assert structure.phases[0].atoms[0].x.vary is False


@pytest.mark.parametrize("write, read, suffix", [
    (to_inp, lambda p: from_inp(read_topas_inp(p)), "inp"),
    (to_pcr, lambda p: from_pcr(read_fullprof_pcr(p)), "pcr")])
def test_a_row_left_to_the_plan_is_written_unrefined(tmp_path, write, read, suffix):
    """Neither format can say "undecided", so ``None`` is written as not refined
    and reads back ``False`` (B6).  A named plan replaces it like any flag."""
    path = tmp_path / f"a.{suffix}"
    path.write_text(write(_flagged_nacl()), encoding="utf-8")
    na, cl = read(path).phases[0].atoms
    assert (na.biso.vary, na.biso.vary_from_file) == (True, True)
    assert (cl.biso.vary, cl.biso.vary_from_file) == (False, True)


def test_the_recipes_flags_and_its_plan_free_the_same_rows():
    from tests.test_recipe import DRX

    recipe = rx.read_recipe(DRX / "input.json")
    ref = rx.Refinement(copy.deepcopy(recipe.structure), copy.deepcopy(recipe.instrument))
    table = ref._working_table()
    flagged = set(table.would_free(table.paths_with_setting(True)))
    planned = set()
    ref._clear_file_settings()
    bare = ref._working_table()
    for stage in recipe.plan.stages:
        planned |= set(bare.would_free(stage.turn_on))
    assert flagged == planned and flagged
    assert not file_settings(ref.structure) and np.isfinite(recipe.pattern.intensity).all()


def test_a_row_says_the_file_left_it_and_that_a_plan_may_free_it():
    ref = rx.Refinement(*_imported())
    row = {r.path: r for r in ref.parameters()}[B1]
    assert row.vary_from_file and row.refinable
    assert "imported file" in row.held_because and "names a plan" in row.held_because
    ref.set_vary(B1, False)
    row = {r.path: r for r in ref.parameters()}[B1]
    assert not row.vary_from_file and "no stage's turn_on frees it" in row.held_because
