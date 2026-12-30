"""The files of a step moved to, against the files its fit wrote (WP-1990).

The reference value is the fit's own file, so these verify.  Each case refines a
real pattern, writes every file, moves the head away and back, and writes them
again.
"""

from __future__ import annotations

import re

import numpy as np
import pytest

import rietx as rx
from rietx.schemas.instrument import BackgroundChebyshev, BackgroundFixedPlusChebyshev
from rietx.viz.html import write_html
from tests.test_acceptance_fap import build_fap_inputs
from tests.test_acceptance_nac import build_nac_inputs
from tests.test_acceptance_srm660c import build_srm_inputs

pytestmark = pytest.mark.xdist_group("step-files")

PLANS = {"rietveld": "mccusker_default", "pawley": "pawley_default",
         "lebail": "profile_only"}
CELL = rx.Stage("cell", ["phases.*.cell.*"])


def _files(ref, folder) -> dict[str, str]:
    """Every file ``ref`` writes of its answer, with the date taken out."""
    from rietx.io.instrument_profile import save_instrument_profile

    out = {}
    writers = {
        "cif": ref.write_cif, "reflections": ref.write_reflection_table,
        "html": lambda p: write_html(ref._file_result(), str(p)),
        "profile": lambda p: save_instrument_profile(ref.instrument, p)}
    if ref.history[ref._head_id].state.mode == "rietveld":
        writers["qpa"] = ref.write_qpa_table
    for name, write in writers.items():
        write(folder / name)
        out[name] = re.sub(r"\d{4}-\d\d-\d\d(T[\d:.]+Z?)?", "",
                           (folder / name).read_text(encoding="utf-8"))
    return out


def _moved(ref) -> None:
    node = ref._head_id
    ref.checkout(ref.history.root.id)
    ref.checkout(node)
    assert ref.result_ is None


def _inputs(build):
    found = build()
    return [next(x for x in found if isinstance(x, kind))
            for kind in (rx.Structure, rx.Instrument, rx.PatternData)]


@pytest.mark.parametrize("build,mode,stages", [
    (build_fap_inputs, "rietveld", []),
    (build_fap_inputs, "lebail", []),
    (build_fap_inputs, "pawley", [CELL]),
    pytest.param(build_srm_inputs, "rietveld", [CELL], marks=pytest.mark.slow),
    pytest.param(build_srm_inputs, "lebail", [CELL], marks=pytest.mark.slow),
    pytest.param(build_srm_inputs, "pawley", [], marks=pytest.mark.slow),
    pytest.param(build_nac_inputs, "rietveld", [], marks=pytest.mark.slow),
    pytest.param(build_nac_inputs, "lebail", [CELL], marks=pytest.mark.slow),
    pytest.param(build_nac_inputs, "pawley", [], marks=pytest.mark.slow),
])
def test_a_step_writes_the_files_its_fit_wrote(build, mode, stages, tmp_path):
    structure, instrument, data = _inputs(build)
    ref = rx.Refinement(structure, instrument)
    fit = ref.fit(data, mode=mode, plan=PLANS[mode])
    for stage in stages:
        fit = ref.run_stage(data, stage)
    wrote = _files(ref, tmp_path)
    _moved(ref)
    again = _files(ref, tmp_path)
    assert [k for k in wrote if again.get(k) != wrote[k]] == []
    # a summary of it carries the same numbers, and says what is missing
    assert ref.result_.statistics == fit.statistics
    text = ref.summary()
    assert "stages: not recorded at a step of the history" in text
    assert "plan: not recorded at a step of the history" in text


def test_a_tie_and_a_fixed_parameter_come_back_in_the_files(tmp_path):
    structure, instrument, data = _inputs(build_fap_inputs)
    ref = rx.Refinement(structure, instrument)
    ref.tie_equal(["phases.0.atoms.O6.biso", "phases.0.atoms.O7.biso"])
    ref.set_vary("phases.0.atoms.CA1.biso", False)
    ref.fit(data, plan="mccusker_default")
    distances = ref.geometry().distances
    wrote = _files(ref, tmp_path)
    _moved(ref)
    assert _files(ref, tmp_path) == wrote
    esds = [np.array([d.stderr or 0.0 for d in rows])
            for rows in (ref.geometry().distances, distances)]
    np.testing.assert_allclose(*esds, rtol=1e-5)


def test_a_pawley_stage_solved_twice_states_the_rwp_of_the_curve_it_writes(tmp_path):
    """Its second solve starts between two steps, so no step gives its windows.
    The fit's result is measured on a compile at the answer, which the step
    does give, so the two curves are one (#2648; half a σ apart before)."""
    structure, instrument, data = _inputs(build_fap_inputs)
    ref = rx.Refinement(structure, instrument)
    fit = ref.fit(data, mode="pawley", plan="pawley_default")
    assert fit.stages[-1].pawley_regrouped or fit.stages[-1].window_refit_loss
    _moved(ref)
    ref.write_cif(tmp_path / "x.cif")
    got = ref.result_
    y, was, sigma = map(np.array, (got.y_calc, fit.y_calc, fit.sig()))
    assert np.max(np.abs(y - was) / sigma) < 1e-6
    own = np.sqrt(np.sum(((np.array(got.y_obs) - y) / sigma) ** 2)
                  / np.sum((np.array(got.y_obs) / sigma) ** 2))
    assert got.statistics.rwp == pytest.approx(own, rel=1e-12)
    assert got.statistics.rwp == pytest.approx(fit.statistics.rwp, rel=1e-9)


def test_a_measured_backgrounds_step_keeps_its_solves_sigma(tmp_path):
    """The blank's counting statistics widen σ at the scale a stage starts from,
    so a step compiled at its answer alone has another σ, and read as one fitted
    over other points."""
    structure, instrument, data = _inputs(build_fap_inputs)
    n = len(data.two_theta)
    instrument.background = BackgroundFixedPlusChebyshev(
        fixed_two_theta=list(data.two_theta), fixed_intensity=[50.0] * n,
        fixed_sigma=[7.0] * n, chebyshev=BackgroundChebyshev.with_terms(4),
        scale=rx.Parameter(value=0.6, min=0.0))
    ref = rx.Refinement(structure, instrument)
    fit = ref.fit(data, plan="mccusker_default")
    assert ref.instrument.background.scale.value != 0.6
    wrote = _files(ref, tmp_path)
    _moved(ref)
    assert _files(ref, tmp_path) == wrote
    assert ref.result_.sigma == fit.sigma


def test_a_step_over_other_channels_writes_no_file_until_they_are_put_back(tmp_path):
    structure, instrument, data = _inputs(build_fap_inputs)
    rows = zip(data.two_theta, data.intensity, strict=True)
    (tmp_path / "x.xy").write_text("\n".join(f"{x!r} {y!r}" for x, y in rows),
                                   encoding="utf-8")
    project = rx.Project.create(tmp_path / "p.rex", pattern=tmp_path / "x.xy",
                                structure=structure, instrument=instrument)
    project.fit(plan="mccusker_default")
    wrote = _files(project.refinement, tmp_path)
    # opened again, no fit has run on the pattern it holds
    project = rx.Project.open(tmp_path / "p.rex")
    ref = project.refinement
    assert _files(ref, tmp_path) == wrote

    # a step made before steps recorded their regions
    ref.history[ref._head_id].state.excluded_regions = None
    project.set_excluded_regions([(60.0, 62.0)])
    # the answer on hand is still the one drawn on the fit's channels
    assert _files(ref, tmp_path) == wrote
    node = ref._head_id
    ref._move_to(ref.history.root.id)
    with pytest.warns(UserWarning, match="so the project's stay: 60-62°"):
        ref.checkout(node)
    for write in (lambda: ref.write_cif(tmp_path / "x"), ref.report, ref.summary):
        with pytest.raises(RuntimeError, match="fitted over other points.*put them back"):
            write()
    assert ref.geometry().distances[0].stderr is None      # the values, and no esd
    project.set_excluded_regions([])
    assert _files(ref, tmp_path) == wrote


def test_a_step_no_fit_gave_is_still_refused(tmp_path):
    structure, instrument, data = _inputs(build_fap_inputs)
    ref = rx.Refinement(structure, instrument)
    ref.fit(data, plan="mccusker_default")
    ref.set_values({"phases.0.cell.a": ref.structure.phases[0].cell.a.value * 1.001})
    for write in (lambda: ref.write_cif(tmp_path / "x"), ref.report, ref.summary):
        with pytest.raises(RuntimeError, match="call fit"):
            write()
