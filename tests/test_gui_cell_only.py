"""A phase with a cell and no atoms in a curve the GUI calculates without a fit.

Such a phase holds one placeholder carbon. In Rietveld mode the preview drew that
carbon's peaks, 30 times as high as the data on the ``fap`` pattern. The phase now
adds nothing to the curve and keeps its ticks, in the preview, at a step the window
moves to and in History's comparison.
"""

from __future__ import annotations

import sys
import warnings

import numpy as np
import pytest

import rietx as rx
from rietx.gui import GuiSession, preview
from rietx.refine import replay
from rietx.schemas.structure import lebail_scaffold
from tests.test_gui_server import _project
from tests.test_project import _write_xye
from tests.test_refine_synthetic import perturbed_models, synthesize

CELL = (4.05, 4.05, 4.05, 90.0, 90.0, 90.0)


def _bare(mark="structure", scale=None):
    phase = lebail_scaffold("F m -3 m", CELL, name="cell").phases[0]
    phase.intensities = mark
    phase.scale = scale or phase.scale
    return phase


@pytest.fixture(scope="module")
def pattern(tmp_path_factory):
    return _write_xye(tmp_path_factory.mktemp("cell-only") / "synth.xye", synthesize())


@pytest.fixture
def opened(tmp_path, pattern):
    """Open a project of LaB6 (unless ``alone``) and the phases given."""
    sessions = []

    def _open(*phases, alone=False, mode="rietveld"):
        lab6 = [] if alone else perturbed_models()[0].phases
        root = tmp_path / f"p{len(sessions)}.rex"
        _project(root, pattern, structure=rx.Structure(phases=[*lab6, *phases]), mode=mode)
        session = GuiSession(state_dir=tmp_path / f"state{len(sessions)}")
        session.project_open({"path": str(root)})
        sessions.append(session)
        return session

    yield _open
    for session in sessions:
        session.close()


@pytest.mark.parametrize("edits, path", [
    ({}, "frozen"),
    ({"instrument.zero_shift": 0.002}, "rewindowed"),
    ({"phases.0.cell.a": 4.35}, "recompiled"),
    ({"phases.1.scale": 50.0}, "frozen"),
])
def test_the_preview_leaves_it_out_and_keeps_its_ticks(opened, edits, path):
    """Beside another phase the curve is the one drawn without it, to the bit."""
    both, lab6 = opened(_bare()), opened()
    answer = preview.evaluate(both.project, {"values": edits})
    alone = preview.evaluate(lab6.project, {"values": {
        k: v for k, v in edits.items() if not k.startswith("phases.1.")}})
    assert answer.header["evaluated"] == path
    np.testing.assert_array_equal(answer.arrays["y_calc"], alone.arrays["y_calc"])
    np.testing.assert_array_equal(answer.arrays["delta"], alone.arrays["delta"])
    assert answer.header["rwp"] == alone.header["rwp"]
    assert not answer.arrays["phase_1"].any()
    assert answer.header["ticks"]["cell"] and answer.header["tick_hkl"]["cell"]


def test_alone_it_leaves_the_background(opened):
    session = opened(_bare(), alone=True)
    session.params_patch({"values": {"instrument.background.c0": 7.0}})
    answer = preview.evaluate(session.project, {"values": {"phases.0.scale": 3.0}})
    np.testing.assert_array_equal(answer.arrays["y_calc"], answer.arrays["y_background"])
    assert answer.arrays["y_background"].min() > 0
    assert answer.header["ticks"]["cell"]


@pytest.mark.parametrize("mark, mode", [("structure", "lebail"), ("structure", "pawley"),
                                        ("pawley", "rietveld")])
def test_extracted_intensities_are_still_drawn(opened, mark, mode):
    session = opened(_bare(mark), alone=True, mode=mode)
    assert preview.evaluate(session.project, {"values": {}}).arrays["phase_0"].any()
    assert session.project_doc()["without_atoms"] == []


def test_the_project_names_it_where_a_fit_refuses_it(opened):
    assert opened(_bare()).project_doc()["without_atoms"] == ["cell"]
    assert opened().project_doc()["without_atoms"] == []
    kept_for_ticks = _bare(scale=rx.Parameter(value=0.0, vary=False))
    assert opened(kept_for_ticks).project_doc()["without_atoms"] == []


def test_the_background_band_is_not_the_placeholders(opened):
    """The band is scaled by the residual's χ², which the carbon's peaks raised."""
    both, lab6 = opened(_bare()), opened()
    for session in (both, lab6):
        session.params_patch({"vary": {"instrument.background.*": True}})
    got, want = both.background(), lab6.background()
    assert want.header["chi2_red"] is not None
    assert got.header["chi2_red"] == want.header["chi2_red"]
    np.testing.assert_array_equal(got.arrays["band_esd"], want.arrays["band_esd"])


@pytest.fixture
def fitted_before(opened, monkeypatch):
    """A project whose history holds a fit of the placeholder, made before one was refused."""
    session = opened(_bare())
    with monkeypatch.context() as m, warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m.setattr(sys.modules["rietx.refine"], "_refuse_without_atoms", lambda *a, **k: None)
        session.project.run_stage(rx.Stage("scale", ["phases.*.scale"], max_iter=3))
    return session


def test_a_step_moved_to_draws_the_rest_of_the_model(fitted_before):
    session = fitted_before
    head = session.project.refinement._head_id
    recorded = session.project.history[head].metrics.statistics.rwp
    session.history_checkout({"node_id": head})
    result = session.project.refinement.result_
    drawn = preview.evaluate(session.project, {"values": {}})
    np.testing.assert_allclose(result.y_calc, drawn.arrays["y_calc"], rtol=1e-12)
    assert not drawn.arrays["phase_1"].any()
    assert result.ticks["cell"]
    # the Rwp on screen is the curve's, not the one the carbon was fitted to
    sigma = result.sig()
    y = np.asarray(result.y_obs)
    rwp = float(np.sqrt((((y - result.y_calc) / sigma) ** 2).sum() / ((y / sigma) ** 2).sum()))
    assert result.statistics.rwp == pytest.approx(rwp)
    assert result.statistics.rwp != pytest.approx(recorded)
    session.report()    # the Report tab opens on it
    compared = session.history_curves(head)
    np.testing.assert_allclose(compared.arrays["y_calc"], result.y_calc, rtol=1e-12)


def test_replay_refuses_the_step_as_evaluate_refuses_the_model(fitted_before):
    project = fitted_before.project
    with pytest.raises(ValueError, match=r"replay\(\): phase 'cell' states a cell and no atoms"):
        replay(project.history, project.refinement._head_id, project.data)
