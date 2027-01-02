"""``GET /api/background``: the background curve and its band (WP-2129).

The band is the esd of the background curve through the whole covariance
(``gui/background.py``'s docstring has the derivation). These tests hold it to
an independent computation (a plain inverse of the normal matrix and the
background's own design rows), to the two consequences a reader relies on
(a held term carries no variance; a free parameter that trades against the
background widens it), to the absent-rather-than-zero rule, and to the route's
contract: nothing written, 409 while a run is in flight, packed on the wire.
The ``hold`` arm of ``PATCH /api/params`` is the hold verb the tab presses.
A fit with refined Pawley intensities draws its result's own data-only esd
instead (WP-2368), and draws none where that fit is not behind the curve.
"""

from __future__ import annotations

import hashlib
import json
import threading
from http.client import HTTPConnection
from pathlib import Path

import numpy as np
import pytest

from rietx.examples import build_example
from rietx.gui import GuiSession, background, build_server, preview
from rietx.gui.server import ROUTES
from rietx.gui.session import GuiError
from rietx.optimize.background_band import background_esd
from rietx.optimize.least_squares import _make_jacobian, _make_residual
from rietx.optimize.statistics import berar_lelann_factor
from rietx.schemas.instrument import (
    BackgroundFixedPlusChebyshev,
    BackgroundManual,
    BackgroundPSpline,
    HumpComponent,
)
from rietx.viz.packed import MEDIA_TYPE, unpack

pytestmark = pytest.mark.xdist_group("gui-background")


@pytest.fixture(scope="module")
def fap(tmp_path_factory):
    project = build_example("fap", tmp_path_factory.mktemp("background-fap"))
    project.fit(plan=project.doc.plan or 'mccusker_default')
    return project


def _unfitted(tmp_path_factory, name="fap"):
    project = build_example(name, tmp_path_factory.mktemp(f"background-{name}"))
    # The GSAS reader wrote the file's background flags onto the model until
    # WP-2341 left a reader's flags to the plan (task B2 brings them back).
    # These tests ask about a free background before any fit, so the model
    # sets the terms to refine, as the file did.
    for term in project.refinement.instrument.background.coefficients:
        term.vary = True
    return project


def _independent(project) -> np.ndarray:
    """f·√(gᵀ Cov g) with Cov a plain inverse and g the design rows."""
    model = preview._base(project).model
    table = background._free_table(project)
    x = table.x0()
    jac = _make_jacobian(model, table)(x)
    resid = _make_residual(model, table)(x)
    n = len(model.tt)
    chi2 = resid[:n] @ resid[:n] / (n - jac.shape[1])
    cov = chi2 * np.linalg.inv(jac.T @ jac)
    g = np.zeros((n, len(table.free_paths)))
    for k, path in enumerate(table.free_paths):
        if path in model.bkg_paths:
            g[:, k] = model.bkg_design[model.bkg_paths.index(path)]
    return berar_lelann_factor(resid[:n]) * np.sqrt(np.einsum("ni,ij,nj->n", g, cov, g))


def _digest(root: Path) -> str:
    h = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if path.is_file():
            h.update(str(path.relative_to(root)).encode())
            h.update(path.read_bytes())
    return h.hexdigest()


def test_the_band_is_the_curve_s_esd_through_the_whole_covariance(fap):
    answer = background.answer(fap)
    esd = answer.arrays["band_esd"]
    assert answer.header["band_absent"] is None
    assert answer.header["n_background_free"] == 6
    assert answer.header["n_other_free"] > 0
    np.testing.assert_allclose(esd, _independent(fap), rtol=1e-7)
    # the curve the band is drawn about is the model's background at the head
    model = preview._base(fap).model
    table = background._free_table(fap)
    np.testing.assert_array_equal(answer.arrays["y_background"],
                                  model.background(table.decode(table.x0())))
    np.testing.assert_array_equal(answer.arrays["y_obs"], model.y_obs)


def _pawley_project(folder: Path, background=None):
    """Overlapped LaB6 with refined Pawley intensities, not fitted yet."""
    from rietx.project import Project
    from tests.test_pawley import _overlapped_lab6, _synth_overlapped
    from tests.test_project import _write_xye

    pattern, _, _ = _synth_overlapped()
    structure, instrument = _overlapped_lab6(a=4.160, w=1e-2)
    if background is not None:
        instrument.background = background
    return Project.create(folder / "pawley.rex",
                          pattern=_write_xye(folder / "synth.xye", pattern),
                          structure=structure, instrument=instrument, mode="pawley")


def _stages(*globs: str):
    """One stage per argument, freeing the globs in it."""
    from rietx.schemas.plan import PlanSpec, StageSpec

    return PlanSpec(stages=[StageSpec(name=f"s{n}", turn_on=g.split())
                            for n, g in enumerate(globs)])


PAWLEY_STAGES = ("instrument.background.*", "phases.*.cell.*", "instrument.profile.w")


@pytest.fixture
def pawley(tmp_path):
    """A fitted Pawley project over a P-spline, whose penalty the two bands
    count differently."""
    project = _pawley_project(tmp_path, BackgroundPSpline.for_range(
        15.0, 110.0, lambda_smooth=1e4, vary=True))
    project.fit(plan=_stages(*PAWLEY_STAGES))
    return project


def _absent(answer) -> str | None:
    assert ("band_esd" in answer.arrays) == (answer.header["band_absent"] is None)
    return answer.header["band_absent"]


def test_a_pawley_fit_draws_its_own_data_only_esd(pawley):
    """WP-2368, decision 3: the band is the result's field, element for element,
    not the esd that counts the smoothness penalty, which is narrower."""
    result = pawley.refinement.result_
    answer = background.answer(pawley)
    assert _absent(answer) is None and answer.header["band_from"] == "fit"
    np.testing.assert_array_equal(answer.arrays["band_esd"],
                                  np.array(result.y_background_esd, dtype=float))
    np.testing.assert_allclose(answer.arrays["y_background"], result.y_background, rtol=1e-9)
    # the band every other fit draws, on this fit's own last solve
    model, table = pawley.refinement._model, background._free_table(pawley)
    theta = np.concatenate([table.x0(), model.pawley_x0()])
    penalised = background_esd(model, table, theta, _make_jacobian(model, table)(theta),
                               _make_residual(model, table)(theta), data_rows_only=False)
    assert np.median(answer.arrays["band_esd"] / penalised.esd) > 1.05


def test_every_other_fit_says_its_band_is_the_working_state_s(fap):
    assert background.answer(fap).header["band_from"] == "working state"


def test_ticking_a_parameter_leaves_the_pawley_band_as_the_fit_measured_it(pawley):
    """A tick moves the head and the free set and no value, so the fit still
    describes the curve and nothing is recomputed on the working table."""
    before = background.answer(pawley)
    pawley.refinement.set_vary("instrument.profile.u", True)
    after = background.answer(pawley)
    assert after.header["head"] != before.header["head"]
    np.testing.assert_array_equal(after.arrays["band_esd"], before.arrays["band_esd"])


@pytest.mark.parametrize("moved", ["reopened", "edited", "revisited", "fit range"])
def test_no_pawley_band_without_the_fit_behind_the_curve(pawley, tmp_path, moved):
    """Absent, and never the working state's band in silence, wherever the
    curve on screen is not the one the last fit measured."""
    from rietx.project import Project

    project, fitted = pawley, pawley.refinement._head_id
    if moved == "reopened":
        pawley.save()
        project = Project.open(pawley.path)
    elif moved == "edited":
        path = "phases.0.cell.a"
        value = next(r.value for r in project.parameters() if r.path == path)
        project.refinement.set_values({path: value * 1.0001})
    elif moved == "revisited":
        # the window's own checkout, which draws the step's curve again
        session = GuiSession(project, state_dir=tmp_path / "state")
        session.history_checkout({"node_id": project.history[fitted].parent})
        session.history_checkout({"node_id": fitted})
        assert project.refinement.result_ is not None
    else:
        project.doc.two_theta_limits = (20.0, 100.0)
        assert project.refinement.result_ is not None
    answer = background.answer(project)
    assert _absent(answer) == "no finished fit"
    assert answer.header["band_from"] == "fit"
    # and the next Refine brings it back
    project.fit(plan=_stages("instrument.background.*"))
    assert _absent(background.answer(project)) is None


def test_a_cancelled_fit_leaves_no_band_from_the_fit_before_it(tmp_path):
    """A cancelled fit keeps the stages it completed and the result before it
    (``Refinement.fit``), so that result's esd would be drawn round a curve it
    does not describe."""
    from rietx.optimize.cancel import CancelToken, RefinementCancelled

    project = _pawley_project(tmp_path)
    project.fit(plan=_stages("instrument.background.*"))
    first = project.refinement.result_
    assert _absent(background.answer(project)) is None
    token = CancelToken()

    def stop(event):
        if event["kind"] == "stage_end":
            token.cancel()

    with pytest.raises(RefinementCancelled) as caught:
        project.fit(plan=_stages("instrument.background.* phases.*.cell.*",
                                 "instrument.profile.w"),
                    events=stop, cancel=token)
    assert len(caught.value.completed_stages) == 1
    assert project.refinement.result_ is first and first.y_background_esd
    after = background.answer(project)
    assert np.abs(after.arrays["y_background"] - first.y_background).max() > 0.01
    assert _absent(after) == "no finished fit"


def test_a_pending_hold_draws_what_the_applied_hold_gives_on_a_pawley_fit(tmp_path):
    """No band: ``Refinement.hold`` drops the fit, whose esd was measured with
    the term free. A hold that changes nothing keeps it, pending or applied."""
    project = _pawley_project(tmp_path)
    project.fit(plan=_stages(*PAWLEY_STAGES))
    whole = background.answer(project)
    for hold in ("instrument.background.c1", "phases.0.cell.a"):
        assert _absent(background.answer(project, [hold])) == "no finished fit"
    nothing = "phases.0.atoms.*.adp.*"
    np.testing.assert_array_equal(background.answer(project, [nothing]).arrays["band_esd"],
                                  whole.arrays["band_esd"])
    with pytest.warns(UserWarning):
        project.refinement.hold(nothing)
    assert _absent(background.answer(project)) is None
    project.refinement.hold("instrument.background.c1")
    assert _absent(background.answer(project)) == "no finished fit"
    # a hold on every term says so, as on any other fit
    assert (_absent(background.answer(project, ["instrument.background.*"]))
            == "no free background term")


def test_a_channel_the_data_leave_undetermined_is_nan_never_small(pawley):
    """The result's ``None`` crosses the wire as NaN; all of them ``None`` is
    the whole band unmeasured, and a fit with the background fixed says so."""
    result = pawley.refinement.result_
    model, table = pawley.refinement._model, background._free_table(pawley)
    result.y_background_esd[3] = None
    esd, facts = background.fitted_band(result, model, table)
    assert facts["band_absent"] is None
    assert np.flatnonzero(np.isnan(esd)).tolist() == [3]
    result.y_background_esd = [None] * len(result.y_background_esd)
    esd, facts = background.fitted_band(result, model, table)
    assert esd is None and facts["band_absent"] == "unmeasured"


def test_a_pawley_fit_with_its_background_fixed_has_no_band_and_says_why(tmp_path):
    project = _pawley_project(tmp_path)
    project.fit(plan=_stages("phases.*.cell.*"))
    assert project.refinement.result_.y_background_esd is None
    assert _absent(background.answer(project)) == "no free background term"
    # ticked since: the reason is about now, and the next Refine draws the band
    project.refinement.set_vary("instrument.background.*", True)
    ticked = background.answer(project)
    assert ticked.header["n_background_free"] > 0
    assert _absent(ticked) == "no finished fit"
    project.fit(plan=_stages("instrument.background.*"))
    assert _absent(background.answer(project)) is None


@pytest.mark.parametrize("fitted", ["rietveld", "lebail"])
def test_a_fit_of_another_mode_is_no_finished_pawley_fit(tmp_path, fitted):
    """Setting the project's mode to Pawley moves no value, so the fit before it
    still stands, and it is not the data that lack the band."""
    project = _pawley_project(tmp_path)
    session = GuiSession(project, state_dir=tmp_path / "state")
    session.project_patch({"mode": fitted})
    project.fit(plan=_stages("instrument.background.*"))
    assert _absent(background.answer(project)) is None
    session.project_patch({"mode": "pawley"})
    assert project.refinement.result_.mode == fitted
    answer = background.answer(project)
    assert answer.header["band_from"] == "fit"
    assert _absent(answer) == "no finished fit"


def test_the_header_quotes_the_terms_and_the_statistics(fap):
    header = background.answer(fap).header
    assert header["kind"] == "chebyshev"
    assert [t["path"] for t in header["terms"]] == [
        f"instrument.background.c{n}" for n in range(6)]
    assert all(t["vary"] and not t["held"] for t in header["terms"])
    assert header["esd_inflation"] >= 1.0 and header["chi2_red"] > 0
    assert header["head"] == fap.refinement._head_id


def test_a_held_term_has_no_column_and_all_held_is_absent(tmp_path_factory):
    project = _unfitted(tmp_path_factory)
    free = background.answer(project)
    project.refinement.hold("instrument.background.c3")
    held = background.answer(project)
    assert held.header["head"] != free.header["head"]
    assert held.header["n_background_free"] == free.header["n_background_free"] - 1
    assert next(t for t in held.header["terms"]
                if t["path"].endswith("c3"))["held"]
    np.testing.assert_allclose(held.arrays["band_esd"], _independent(project), rtol=1e-7)
    project.refinement.hold("instrument.background.*")
    none = background.answer(project)
    assert none.header["band_absent"] == "no free background term"
    assert "band_esd" not in none.arrays
    assert len(none.arrays["y_background"]) == len(none.arrays["two_theta"])


def test_a_free_scale_widens_the_band(tmp_path_factory):
    """Marginal against conditional: the same curvature with the phase scale's
    column in it can only widen the background block, so once the change in
    degrees of freedom is taken out with χ²_red the band grows everywhere."""
    project = _unfitted(tmp_path_factory)
    project.refinement.set_vary("phases.0.scale", True)
    marginal = background.answer(project)
    project.refinement.set_vary("phases.0.scale", False)
    conditional = background.answer(project)
    assert marginal.header["n_free"] == conditional.header["n_free"] + 1
    m2 = marginal.arrays["band_esd"] ** 2 / marginal.header["chi2_red"]
    c2 = conditional.arrays["band_esd"] ** 2 / conditional.header["chi2_red"]
    assert np.all(m2 >= c2 * (1 - 1e-9))
    assert np.median(m2 / c2) > 1.01


def test_a_stiffer_p_spline_narrows_the_band(tmp_path_factory):
    """The penalty rows are in J, so a larger λ constrains the curve more."""
    project = _unfitted(tmp_path_factory)
    r = project.refinement
    tt = preview._base(project).model.tt
    medians = []
    for lam in (1e-2, 1e4):
        instrument = r.instrument.model_copy(deep=True)
        instrument.background = BackgroundPSpline.for_range(
            float(tt[0]), float(tt[-1]), lambda_smooth=lam, vary=True)
        r.edit(instrument=instrument)
        answer = background.answer(project)
        assert answer.header["kind"] == "pspline"
        assert answer.header["lambda_smooth"] == lam
        assert answer.header["lambda_units"] == "dimensionless"
        assert answer.header["band_absent"] is None
        medians.append(float(np.median(answer.arrays["band_esd"])))
    assert medians[1] < medians[0]


def test_the_band_writes_nothing(fap):
    r = fap.refinement
    before = _digest(fap.path)
    head = r._head_id
    models = (r.structure.model_dump_json(), r.instrument.model_dump_json())
    background._CACHE.pop(fap, None)
    background.answer(fap)
    assert _digest(fap.path) == before
    assert r._head_id == head
    assert (r.structure.model_dump_json(), r.instrument.model_dump_json()) == models


def test_the_band_while_a_run_is_in_flight_is_a_409(fap, tmp_path):
    session = GuiSession(fap, state_dir=tmp_path)
    session._state = "running"
    try:
        with pytest.raises(GuiError) as excinfo:
            session.background()
        assert excinfo.value.status == 409
    finally:
        session._state = "idle"


def test_the_hold_arm_holds_and_releases(tmp_path_factory, tmp_path):
    project = _unfitted(tmp_path_factory)
    session = GuiSession(project, state_dir=tmp_path)
    path = "instrument.background.c2"
    out = session.params_patch({"hold": {path: True}})
    assert out["changed"]["hold"] == {path: [path]}
    row = next(r for r in out["parameters"] if r["path"] == path)
    assert row["held"] and not row["vary"]
    # a hold is ``set_vary(path, False)`` (WP-2341)
    assert project.refinement.history[project.refinement._head_id].action.kind == "set_vary"
    # release and free in one call: the release runs before the vary flag
    out = session.params_patch({"hold": {path: False}, "vary": {path: True}})
    row = next(r for r in out["parameters"] if r["path"] == path)
    assert not row["held"] and row["vary"]
    with pytest.raises(GuiError, match="instrument.background.c99") as excinfo:
        session.params_patch({"hold": {"instrument.background.c99": True}})
    assert excinfo.value.status == 400
    with pytest.raises(GuiError, match="'hold' map dot-path"):
        session.params_patch({"hold": ["instrument.background.c2"]})


def test_one_round_trip_through_the_real_server(fap, tmp_path):
    session = GuiSession(fap, state_dir=tmp_path)
    httpd = build_server(session, port=0)
    threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.02},
                     daemon=True).start()
    port = httpd.server_address[1]
    try:
        conn = HTTPConnection("127.0.0.1", port, timeout=60)
        conn.request("GET", "/api/background", headers={
            "Host": f"127.0.0.1:{port}", "Authorization": f"Bearer {httpd.key.value}"})
        response = conn.getresponse()
        status, kind, raw = (response.status, response.getheader("Content-Type"),
                             response.read())
        conn.close()
        assert status == 200 and kind.startswith(MEDIA_TYPE)
        answer = unpack(raw)
        assert set(answer.arrays) == {"two_theta", "y_obs", "y_background", "band_esd"}
        assert json.loads(json.dumps(answer.header))["kind"] == "chebyshev"
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_a_pending_hold_is_held_for_that_answer_alone(tmp_path_factory, tmp_path):
    """The rebuilt page's chips (WP-2218): the band a pending hold would give,
    the hold verb's own band to the digit, and nothing written."""
    project = _unfitted(tmp_path_factory)
    session = GuiSession(project, state_dir=tmp_path)
    head = project.refinement._head_id
    free = session.background()
    pending = session.background(["instrument.background.c3"])
    assert project.refinement._head_id == head
    assert pending.header["pending_holds"] == ["instrument.background.c3"]
    assert pending.header["head"] == free.header["head"]
    assert pending.header["n_background_free"] == free.header["n_background_free"] - 1
    # the committed state is what the terms report: the hold is pending
    assert not next(t for t in pending.header["terms"] if t["path"].endswith("c3"))["held"]
    project.refinement.hold("instrument.background.c3")
    applied = session.background()
    np.testing.assert_allclose(pending.arrays["band_esd"], applied.arrays["band_esd"], rtol=1e-12)
    with pytest.raises(GuiError, match="instrument.background.c99") as excinfo:
        session.background(["instrument.background.c3", "instrument.background.c99"])
    assert excinfo.value.status == 400
    # the refusal points at the path that is missing, never at every one sent
    assert excinfo.value.where == ["instrument.background.c99"]


def test_a_pending_glob_hold_is_held_as_the_hold_verb_resolves_it(tmp_path_factory, tmp_path):
    """A pending hold may be a glob, as the hold verb takes one (WP-2218 review):
    the band is the one every matching path held gives. A glob matching
    nothing is an empty sweep, which ``Refinement.hold`` accepts with a warning
    (WP-2303), so the band accepts what Apply accepts (review of #1683,
    finding 2)."""
    project = _unfitted(tmp_path_factory)
    session = GuiSession(project, state_dir=tmp_path)
    paths = ["instrument.background.c4", "instrument.background.c5"]
    by_glob = session.background(["instrument.background.c[45]"])
    by_paths = session.background(paths)
    np.testing.assert_array_equal(by_glob.arrays["band_esd"], by_paths.arrays["band_esd"])
    assert by_glob.header["pending_holds"] == ["instrument.background.c[45]"]
    swept = session.background(["phases.0.atoms.*.adp.*"])  # fap has no aniso atom
    np.testing.assert_array_equal(swept.arrays["band_esd"],
                                  session.background().arrays["band_esd"])
    assert swept.header["pending_holds"] == ["phases.0.atoms.*.adp.*"]
    # the verb's sweep, which since WP-2303 warns that the pattern names
    # nothing, and Apply's answer carries that sentence to the console
    with pytest.warns(UserWarning, match=r"'phases\.0\.atoms\.\*\.adp\.\*'"):
        assert project.refinement.hold("phases.0.atoms.*.adp.*") == []
    answer = session.params_patch({"hold": {"phases.0.atoms.*.adp.*": True}})
    assert answer["changed"]["hold"] == {"phases.0.atoms.*.adp.*": []}
    assert answer["warnings"][0].startswith("hold held nothing for 'phases.0.atoms.*.adp.*'")


def test_releasing_a_pending_hold_reuses_the_unheld_answer(tmp_path_factory, tmp_path, monkeypatch):
    """A chip pressed and released costs one band, not two (WP-2218 review):
    the answers at one working state are kept per set of holds."""
    project = _unfitted(tmp_path_factory)
    session = GuiSession(project, state_dir=tmp_path)
    calls = []
    real = background.band_esd
    monkeypatch.setattr(background, "band_esd", lambda *a: calls.append(1) or real(*a))
    free = session.background()
    session.background(["instrument.background.c3"])
    assert session.background() is free
    assert len(calls) == 2
    # a moved working state forgets them all
    project.refinement.hold("instrument.background.c2")
    session.background()
    assert len(calls) == 3


def _coefficients(project) -> dict[str, tuple[bool, bool]]:
    """Each background coefficient's (free, held), as the parameter rows say."""
    return {r.path: (r.free, r.held) for r in project.parameters()
            if r.path.startswith("instrument.background.c")}


def _with_terms(ins: dict, n: int) -> dict:
    """``ins`` with its Chebyshev cut or extended to ``n`` terms, an added term
    built at zero and free, as both pages' Terms controls build one."""
    coefficients = ins["background"]["coefficients"]
    extra = [{"value": 0.0, "vary": True}] * max(0, n - len(coefficients))
    return {**ins, "background": {**ins["background"],
                                  "coefficients": coefficients[:n] + extra}}


def _declared(project) -> None:
    """Declare the free set as a stage would: past this, a path outside it is
    built fixed whatever its model ``vary`` says (``Refinement.set_vary``)."""
    project.refinement.set_vary("instrument.background.c0", True)


def test_a_type_switch_releases_the_holds_it_redefines(tmp_path_factory, tmp_path):
    """The verb works out the registers' part itself (WP-2229): a Type switch
    sent with no arms releases the Chebyshev's holds and frees the new
    coefficients, so the P-spline's ``c2`` starts free instead of held at zero
    under the old name, and so do the ``c6`` and up the Chebyshev never had.
    The answer names what it released and freed, and every old path it ended."""
    project = _unfitted(tmp_path_factory)
    session = GuiSession(project, state_dir=tmp_path)
    _declared(project)
    project.refinement.hold("instrument.background.c2")
    ins = session.instrument()["instrument"]
    # built free, as the page builds a new background's terms (WP-2341: a
    # helper's terms are left to the plan unless the builder says so)
    spline = BackgroundPSpline.for_range(20.0, 120.0, vary=True).model_dump(mode="json")
    answer = session.instrument_patch({"instrument": {**ins, "background": spline}})
    assert project.refinement.snapshot().holds == []
    rows = _coefficients(project)
    assert len(rows) == len(spline["coefficients"])
    assert all(vary and not held for vary, held in rows.values()), rows
    # the fix rode on the Chebyshev's c2 and went with it, and the spline's
    # terms are set to refine on the model, so no register verb changed a row
    assert answer["released"] == [] and answer["freed"] == []
    assert answer["ended"] == [f"instrument.background.c{k}" for k in range(6)]


def test_a_cut_releases_the_holds_it_removes_and_an_extension_frees(tmp_path_factory,
                                                                    tmp_path):
    """Today's Model tab sends a Terms change with no arms, so the verb is
    where it is handled (WP-2229 case 1): a cut releases the held term it
    removes and keeps the hold on a term it keeps, and an extension frees the
    terms it adds rather than building them fixed."""
    project = _unfitted(tmp_path_factory)
    session = GuiSession(project, state_dir=tmp_path)
    _declared(project)
    project.refinement.hold(["instrument.background.c1", "instrument.background.c5"])
    ins = session.instrument()["instrument"]
    cut = session.instrument_patch({"instrument": _with_terms(ins, 4)})
    # c5's fix went with c5 (WP-2341): nothing is left to release
    assert cut["released"] == [] and cut["freed"] == []
    assert cut["ended"] == ["instrument.background.c4", "instrument.background.c5"]
    assert _coefficients(project)["instrument.background.c1"] == (False, True)
    more = session.instrument_patch({"instrument": _with_terms(
        session.instrument()["instrument"], 7)})
    assert more["released"] == [] and more["ended"] == []
    # the added terms are built set to refine, so they are free with no verb
    assert more["freed"] == []
    rows = _coefficients(project)
    assert [rows[f"instrument.background.c{k}"] for k in (1, 4, 5, 6)] == [
        (False, True), (True, False), (True, False), (True, False)]


def test_an_extension_builds_a_term_free_where_a_removed_one_was_fixed(
        tmp_path_factory, tmp_path):
    """WP-2229 case 2, which the refine setting closes (WP-2341): the fix on
    ``c5`` rides on ``c5``, so the package's own edit that cuts the term takes
    the fix with it and leaves no hold on a path the model lacks.  An extension
    that rebuilds the path builds it free."""
    project = _unfitted(tmp_path_factory)
    session = GuiSession(project, state_dir=tmp_path)
    _declared(project)
    project.refinement.hold("instrument.background.c5")
    ins = session.instrument()["instrument"]
    project.refinement.edit(instrument=type(project.refinement.instrument)
                            .model_validate(_with_terms(ins, 4)))
    assert "instrument.background.c5" not in _coefficients(project)
    answer = session.instrument_patch({"instrument": _with_terms(
        session.instrument()["instrument"], 6)})
    assert answer["released"] == []
    assert _coefficients(project)["instrument.background.c5"] == (True, False)


def test_an_emission_line_removed_takes_its_hold_with_it(tmp_path_factory, tmp_path):
    """The rule is about paths, so it holds for every positional family in the
    instrument, not only the background's (WP-2229): a source cut to one line
    releases the hold on the second line's weight, so a later two-line source
    does not inherit it."""
    project = _unfitted(tmp_path_factory)
    session = GuiSession(project, state_dir=tmp_path)
    # the two-line source as the page read it before the hold: the fix rides
    # on the model (WP-2341), so the dict read after it would state it again
    ins = session.instrument()["instrument"]
    project.refinement.hold("instrument.source.lines.1.weight")
    single = {**ins, "source": {**ins["source"], "lines": ins["source"]["lines"][:1]}}
    answer = session.instrument_patch({"instrument": single})
    assert answer["released"] == []
    assert answer["ended"] == ["instrument.source.lines.1.wavelength",
                               "instrument.source.lines.1.weight"]
    session.instrument_patch({"instrument": ins})
    held = {r.path for r in project.parameters() if r.held}
    assert "instrument.source.lines.1.weight" not in held


def test_the_answer_names_what_set_vary_changed(tmp_path_factory, tmp_path, monkeypatch):
    """WP-2229's finding 8, closed by WP-2212: ``freed`` is what ``set_vary``
    returned, not the list offered to it. ``set_vary`` can refuse a locked or
    force-fixed path, and the console line, which the Console's script repeats,
    would then name a path that stayed fixed."""
    from rietx.refine import Refinement

    project = _unfitted(tmp_path_factory)
    session = GuiSession(project, state_dir=tmp_path)
    _declared(project)
    ins = session.instrument()["instrument"]
    original = Refinement._write_vary

    def partly(self, globs, vary, **how):
        # the verb declines the last path it is offered, as it declines a held one
        globs = [globs] if isinstance(globs, str) else list(globs)
        return original(self, globs[:-1], vary, **how)

    monkeypatch.setattr(Refinement, "_write_vary", partly)
    answer = session.instrument_patch({"instrument": _with_terms(ins, 8)})
    # both new terms are set to refine on the model, so the verb changes
    # neither and the answer names none (WP-2341)
    assert answer["freed"] == []
    rows = _coefficients(project)
    assert rows["instrument.background.c6"] == (True, False)
    # c7's model sets it to refine, which frees it whatever the register verb
    # returned (WP-2341, clause 3); the answer still names only what the verb
    # changed
    assert rows["instrument.background.c7"][0] is True


def test_an_old_model_with_no_table_is_tidied_from_the_registers(tmp_path_factory, tmp_path):
    """WP-2229's finding 5, closed by WP-2212. A ``vary`` set after
    construction can leave the stored instrument with no parameter table (a
    free capillary offset with no goniometer radius), and an edit that fixes it
    still lands. The registers are then tidied without the old table: a held
    path the new table lacks is released, so a later model's path of that name
    does not inherit the hold."""
    project = _unfitted(tmp_path_factory)
    session = GuiSession(project, state_dir=tmp_path)
    ins = session.instrument()["instrument"]
    if len(ins["source"]["lines"]) < 2:
        pytest.skip("the example's source has one emission line")
    project.refinement.hold("instrument.source.lines.1.weight")
    # the old model past its validator, as a vary set after construction leaves it
    project.refinement.instrument.geometry.capillary_offset_along_beam.vary = True
    single = {**ins, "source": {**ins["source"], "lines": ins["source"]["lines"][:1]}}
    answer = session.instrument_patch({"instrument": single})
    # the fix went with the line (WP-2341), so nothing is released
    assert answer["released"] == []
    # the release ran after the edit, and the console's echo says so
    assert answer["release_after"] is True
    # with no old table, only the hold register could name an ended path,
    # and the fix now rides on the model (WP-2341)
    assert answer["ended"] == []
    assert answer["freed"] == [] and answer["fixed"] == []


def test_a_refused_register_verb_leaves_everything_as_it_was(tmp_path_factory, tmp_path,
                                                             monkeypatch):
    """All or nothing (WP-2126's rule): the release, the edit and the free run
    on a history-free copy first, so a refusal from the last of them leaves
    the holds, the model and the history as they were."""
    from rietx.refine import Refinement

    project = _unfitted(tmp_path_factory)
    session = GuiSession(project, state_dir=tmp_path)
    _declared(project)
    project.refinement.hold("instrument.background.c2")
    ins = session.instrument()["instrument"]
    head = project.refinement._head_id

    def refuse(self, globs, flag, **how):
        raise ValueError("refused for the test")

    monkeypatch.setattr(Refinement, "_write_vary", refuse)
    # a P-spline whose terms the model leaves to the plan, under a declared
    # free set that names none of them: the verb fixes them, and refuses
    spline = BackgroundPSpline.for_range(20.0, 120.0).model_dump(mode="json")
    project.refinement._free_paths = sorted(
        {*project.refinement._free_paths, "instrument.background.c0"})
    with pytest.raises(GuiError, match="refused for the test"):
        session.instrument_patch({"instrument": {**ins, "background": spline}})
    assert project.refinement._head_id == head
    assert _coefficients(project)["instrument.background.c2"] == (False, True)
    assert project.refinement.instrument.background.kind == "chebyshev"


def test_an_edit_that_changes_no_path_asks_nothing_of_the_registers(tmp_path_factory,
                                                                   tmp_path):
    """A value or λ edit, the old Background tab's one edit, keeps every
    path and every hold, and records one node."""
    project = _unfitted(tmp_path_factory)
    session = GuiSession(project, state_dir=tmp_path)
    project.refinement.hold("instrument.background.c2")
    ins = session.instrument()["instrument"]
    nodes = len(project.refinement.history.nodes)
    answer = session.instrument_patch({"instrument": {**ins, "zero_shift": {
        **ins["zero_shift"], "value": 0.01}}})
    assert (answer["released"], answer["freed"], answer["fixed"], answer["ended"]) == (
        [], [], [], [])
    assert _coefficients(project)["instrument.background.c2"] == (False, True)
    assert len(project.refinement.history.nodes) == nodes + 1


def test_a_spline_over_other_breakpoints_is_redefined(tmp_path_factory, tmp_path):
    """A P-spline's ``c2`` over other breakpoints is a basis function at
    another knot, so a profile of the same kind but another range releases
    the hold on it and ends every old coefficient (WP-2229)."""
    project = _unfitted(tmp_path_factory)
    session = GuiSession(project, state_dir=tmp_path)
    ins = session.instrument()["instrument"]
    spline = BackgroundPSpline.for_range(20.0, 120.0).model_dump(mode="json")
    session.instrument_patch({"instrument": {**ins, "background": spline}})
    project.refinement.hold("instrument.background.c2")
    other = BackgroundPSpline.for_range(30.0, 110.0, knot_step_deg=10.0).model_dump(mode="json")
    answer = session.instrument_patch({"instrument": {
        **session.instrument()["instrument"], "background": other}})
    # the fix rode on the old c2 and went with it (WP-2341)
    assert answer["released"] == []
    assert answer["ended"] == sorted(
        f"instrument.background.c{k}" for k in range(len(spline["coefficients"])))
    assert not any(held for _, held in _coefficients(project).values())


def test_a_built_path_the_model_fixes_leaves_the_free_register(tmp_path_factory, tmp_path):
    """A built path takes its new model's ``vary`` both ways (WP-2229). A
    Chebyshev cut under a declared free set leaves ``c4`` and ``c5`` in the
    register, so an extension sent with them fixed would bring them back
    free: the verb fixes them, and the answer says so."""
    project = _unfitted(tmp_path_factory)
    session = GuiSession(project, state_dir=tmp_path)
    project.refinement.set_vary("instrument.background.*", True)
    ins = session.instrument()["instrument"]
    session.instrument_patch({"instrument": _with_terms(ins, 4)})
    ins = session.instrument()["instrument"]
    fixed = {**ins, "background": {**ins["background"], "coefficients":
                                   ins["background"]["coefficients"]
                                   + [{"value": 0.0, "vary": False}] * 2}}
    answer = session.instrument_patch({"instrument": fixed})
    # the model fixes the two by their setting (WP-2341), so no verb changes them
    assert answer["freed"] == [] and answer["fixed"] == []
    rows = _coefficients(project)
    assert [rows[f"instrument.background.c{k}"][0] for k in range(6)] == [True] * 4 + [False] * 2


def _fixed(project, prefix: str) -> list[str]:
    """The rows the caller fixed under ``prefix``, read off the models (WP-2341):
    a fix is the entry's own setting, so it moves with the entry."""
    return sorted(r.path for r in project.parameters()
                  if r.vary is False and r.path.startswith(prefix))


def _manual(session, project, tt: list[float] | None = None) -> dict:
    """Switch ``project`` to a manual background over its fitted range, as the
    graph's Type switch does: five points at the curve's heights (WP-2382)."""
    answer = background.answer(project)
    channels, curve = answer.arrays["two_theta"], answer.arrays["y_background"]
    idx = [round(f * (len(channels) - 1)) for f in (0, 0.25, 0.5, 0.75, 1)]
    points = tt or [float(channels[i]) for i in idx]
    heights = [float(np.interp(t, channels, curve)) for t in points]
    ins = session.instrument()["instrument"]
    # the window ticks a point a person places (WP-2341 D8)
    bg = BackgroundManual.from_points(points, heights, vary=True).model_dump(mode="json")
    assert answer.header["manual_seed"]["two_theta"][0] == channels[0]
    return session.instrument_patch({"instrument": {**ins, "background": bg}})


def test_a_manual_background_serves_its_points_and_curve(tmp_path_factory, tmp_path):
    """The graph draws a manual background's points over its curve, so the
    answer carries each point's path, 2θ, height and hold, in 2θ order, and
    the curve's kind. The band is the generic one: the heights are columns."""
    project = _unfitted(tmp_path_factory)
    session = GuiSession(project, state_dir=tmp_path)
    switched = _manual(session, project)
    # a placed point is set to refine on the model (WP-2341), so no verb frees it
    assert switched["freed"] == []
    assert all(r.vary is True for r in project.parameters()
               if r.path.startswith("instrument.background.h"))
    project.refinement.hold("instrument.background.h2")
    header = background.answer(project).header
    assert header["kind"] == "manual" and header["curve"] == "cubic"
    bkg = project.refinement.instrument.background
    assert [p["path"] for p in header["points"]] == [f"instrument.background.h{k}" for k in range(5)]
    assert [p["two_theta"] for p in header["points"]] == bkg.two_theta
    assert [p["height"] for p in header["points"]] == [h.value for h in bkg.heights]
    assert [p["held"] for p in header["points"]] == [False, False, True, False, False]
    assert header["band_absent"] is None and header["n_background_free"] == 4
    assert "manual_seed" not in header


def test_the_seed_keeps_the_curve_within_its_counting_noise():
    """A Type switch to a manual background must not move the curve (the
    maintainer's ruling 6, WP-2382). The prototype's five points are kept and
    points are added where the spline through them misses the curve by more
    than a channel's σ: a steep low-angle rise takes more, a flat curve none."""
    from rietx.background.models import manual_design_matrix

    tt = np.linspace(15.0, 130.0, 5751)
    steep = 50.0 + 520.0 * np.exp(-(tt - 15.0) / 8.0)
    sigma = np.sqrt(steep)
    seed = background.manual_seed(tt, steep, sigma)
    assert seed["two_theta"][0] == tt[0] and seed["two_theta"][-1] == tt[-1]
    quarters = [float(tt[round(f * (len(tt) - 1))]) for f in background.SEED_FRACTIONS]
    assert set(quarters) <= set(seed["two_theta"])
    assert 5 < len(seed["two_theta"]) <= background.SEED_MAX_POINTS
    drawn = np.array(seed["heights"]) @ manual_design_matrix(
        tt, np.array(seed["two_theta"]), "cubic")
    assert (np.abs(drawn - steep) / sigma).max() < 1.0
    flat = background.manual_seed(tt, np.full_like(tt, 200.0), np.full_like(tt, 14.0))
    assert flat["two_theta"] == quarters
    assert flat["heights"] == [200.0] * 5
    # a channel without a weight is out of the test, as it is out of the fit
    unweighted = background.manual_seed(tt, steep, np.zeros_like(tt))
    assert len(unweighted["two_theta"]) == 5


def test_every_background_kind_is_served():
    """Each member of the ``Background`` union has a branch in the answer, so
    a new kind is a red test here rather than a graph with no controls."""
    from typing import get_args

    from rietx.schemas.instrument import Background, Instrument

    for cls in get_args(Background):
        kind = cls.model_fields["kind"].default
        ins = Instrument.model_construct(background=cls.model_construct(
            kind=kind, two_theta=[10.0, 20.0], heights=[], curve="cubic",
            lambda_smooth=1.0, lambda_units="dimensionless"))
        assert background._kind(ins, [])["kind"] == kind


def test_a_point_added_or_deleted_carries_the_holds_of_the_points_it_renumbers(
        tmp_path_factory, tmp_path):
    """A height's path is its point's place in 2θ order, so a point added
    before a held one renumbers it. The fix is the point's own setting, so it
    moves to the point's new path with the point (WP-2341), the answer names
    the move for the client's pending edits, and a delete moves it back
    (WP-2382)."""
    project = _unfitted(tmp_path_factory)
    session = GuiSession(project, state_dir=tmp_path)
    _manual(session, project)
    project.refinement.hold("instrument.background.h2")
    held_at = project.refinement.instrument.background.two_theta[2]
    ins = session.instrument()["instrument"]
    ins["background"]["two_theta"].insert(1, 30.0)
    ins["background"]["heights"].insert(1, {"value": 100.0, "vary": True})
    added = session.instrument_patch({"instrument": ins})
    assert _fixed(project, "instrument.background.") == ["instrument.background.h3"]
    assert project.refinement.instrument.background.two_theta[3] == held_at
    assert added["held"] == [] and added["released"] == []
    assert added["renamed"] == {f"instrument.background.h{k}": f"instrument.background.h{k + 1}"
                                for k in range(1, 5)}
    assert added["ended"] == [f"instrument.background.h{k}" for k in range(1, 5)]
    rows = {r.path: (r.vary, r.held) for r in project.parameters()
            if r.path.startswith("instrument.background.h")}
    assert rows["instrument.background.h3"] == (False, True)
    assert rows["instrument.background.h1"] == (True, False)
    ins = session.instrument()["instrument"]
    del ins["background"]["two_theta"][1], ins["background"]["heights"][1]
    deleted = session.instrument_patch({"instrument": ins})
    assert _fixed(project, "instrument.background.") == ["instrument.background.h2"]
    assert deleted["renamed"] == {f"instrument.background.h{k}": f"instrument.background.h{k - 1}"
                                  for k in range(2, 6)}


def test_a_moved_point_keeps_every_path_and_hold(tmp_path_factory, tmp_path):
    """A drag keeps a point between its neighbours, so the count is unchanged
    and point k is point k: nothing is renumbered, released or ended, and a
    held point moved stays held. A curve change redefines nothing."""
    project = _unfitted(tmp_path_factory)
    session = GuiSession(project, state_dir=tmp_path)
    _manual(session, project)
    project.refinement.hold("instrument.background.h2")
    ins = session.instrument()["instrument"]
    ins["background"]["two_theta"][2] += 1.0
    ins["background"]["heights"][2]["value"] *= 1.1
    moved = session.instrument_patch({"instrument": ins})
    assert (moved["released"], moved["held"], moved["renamed"], moved["ended"]) == ([], [], {}, [])
    assert _fixed(project, "instrument.background.") == ["instrument.background.h2"]
    ins = session.instrument()["instrument"]
    ins["background"]["curve"] = "linear"
    linear = session.instrument_patch({"instrument": ins})
    assert (linear["released"], linear["ended"]) == ([], [])
    assert background.answer(project).header["curve"] == "linear"


def test_a_point_added_on_an_old_model_with_no_table_keeps_its_hold(tmp_path_factory,
                                                                    tmp_path):
    """With no old table the edit still lands, and the fix rides on its point
    to the point's new path (WP-2341), so nothing is released (WP-2382's code
    review)."""
    project = _unfitted(tmp_path_factory)
    session = GuiSession(project, state_dir=tmp_path)
    _manual(session, project)
    project.refinement.hold("instrument.background.h2")
    ins = session.instrument()["instrument"]
    ins["background"]["two_theta"].insert(1, 30.0)
    ins["background"]["heights"].insert(1, {"value": 100.0, "vary": True})
    # the old model past its validator, as a vary set after construction leaves it
    project.refinement.instrument.geometry.capillary_offset_along_beam.vary = True
    answer = session.instrument_patch({"instrument": ins})
    assert answer["release_after"] is True and answer["released"] == []
    assert _fixed(project, "instrument.background.") == ["instrument.background.h3"]


def test_a_tied_point_the_edit_cannot_tell_refuses_it_in_the_gui_too(tmp_path_factory,
                                                                     tmp_path):
    """One request that deletes a tied point and adds another elsewhere: the
    edit cannot say which point the tie now names, so it refuses, the tie
    stays and nothing is recorded.  A fix needs no refusal: it rides on its
    point (WP-2341)."""
    project = _unfitted(tmp_path_factory)
    session = GuiSession(project, state_dir=tmp_path)
    _manual(session, project)
    project.refinement.tie("instrument.background.h1", "instrument.background.h0")
    ins = session.instrument()["instrument"]
    tt = ins["background"]["two_theta"]
    del tt[1], ins["background"]["heights"][1]
    tt.insert(3, (tt[2] + tt[3]) / 2)
    ins["background"]["heights"].insert(3, {"value": 100.0, "vary": True})
    head = project.refinement._head_id
    with pytest.raises(GuiError, match="one change per edit"):
        session.instrument_patch({"instrument": ins})
    assert list(project.refinement._ties) == ["instrument.background.h1"]
    assert project.refinement._head_id == head


def test_an_extra_component_deleted_carries_the_holds_after_it(tmp_path_factory, tmp_path):
    """The extra components name their entries by place too: deleting the first
    of three moves the second's and third's fixes to their new paths with
    their entries (WP-2341), and the
    answer names the moves, so a pending edit on the second follows it (WP-2382's
    code review)."""
    from rietx.schemas.common import Parameter
    from rietx.schemas.instrument import HumpComponent

    project = _unfitted(tmp_path_factory)
    session = GuiSession(project, state_dir=tmp_path)
    ins = session.instrument()["instrument"]
    ins["extra_components"] = [
        HumpComponent(position=Parameter(value=p), height=Parameter(value=10.0, min=0.0),
                      fwhm=Parameter(value=5.0, min=1.0)).model_dump(mode="json")
        for p in (20.0, 30.0, 40.0)]
    session.instrument_patch({"instrument": ins})
    project.refinement.hold(["instrument.extra_components.1.height",
                             "instrument.extra_components.2.height"])
    ins = session.instrument()["instrument"]
    del ins["extra_components"][0]
    answer = session.instrument_patch({"instrument": ins})
    assert _fixed(project, "instrument.extra_components.") == [
        "instrument.extra_components.0.height", "instrument.extra_components.1.height"]
    assert answer["renamed"]["instrument.extra_components.1.height"] == (
        "instrument.extra_components.0.height")
    assert answer["renamed"]["instrument.extra_components.2.height"] == (
        "instrument.extra_components.1.height")


#: Fit ranges the rebuilt graph's Type switch builds a P-spline over: round
#: ones, a span of 12.5 and 22.5 (a half, which Python's round takes to even),
#: one under a step, and the long unround ends of a real pattern.
_RANGES = ((15.0, 130.0), (10.0, 11.0), (10.0, 22.5), (10.0, 27.5), (2.5, 7.5),
           (5.0012345678, 89.9876543211), (3.004, 149.996))
BACKGROUND_FIXTURE = Path(__file__).parent / "data" / "gui" / "background_cases.json"


def _background_corpus() -> dict:
    cases = []
    for lo, hi in _RANGES:
        spline = BackgroundPSpline.for_range(lo, hi).model_dump(mode="json")
        cases.append({"lo": lo, "hi": hi, "breakpoints": spline["breakpoints"],
                      "n_coefficients": len(spline["coefficients"]),
                      "lambda_smooth": spline["lambda_smooth"],
                      "lambda_units": spline["lambda_units"]})
    return {
        "_comment": (
            "Generated by tests/test_gui_background.py from "
            "BackgroundPSpline.for_range; consumed by gui/src/next/background.test.ts, "
            "which holds the rebuilt Background graph's Type switch equal to it. "
            "Do not hand-edit: run `.venv/bin/python -m pytest "
            "tests/test_gui_background.py` to regenerate."),
        "cases": cases,
    }


def test_the_committed_p_spline_corpus_is_current():
    """The Type switch builds a P-spline in TypeScript (WP-2218 review): Python
    owns the construction, so a committed corpus of it is what the vitest
    replays (gui/CLAUDE.md, the fnmatch mechanism). Regenerate and compare."""
    text = json.dumps(_background_corpus(), indent=1) + "\n"
    if not BACKGROUND_FIXTURE.is_file() or BACKGROUND_FIXTURE.read_text(encoding="utf-8") != text:
        BACKGROUND_FIXTURE.parent.mkdir(parents=True, exist_ok=True)
        BACKGROUND_FIXTURE.write_text(text, encoding="utf-8", newline="\n")
        raise AssertionError(
            f"{BACKGROUND_FIXTURE.relative_to(Path(__file__).parent.parent)} was stale and "
            "has been rewritten; commit it (the vitest replay reads the committed copy)")


# ----------------------------------------------------------------------
# the curve ahead of its band (WP-2431)
# ----------------------------------------------------------------------

CURVE = ("two_theta", "y_obs", "y_background")


def _same_curve(project) -> background.Packed:
    """The curve alone, equal bit for bit to the whole answer's."""
    first, whole = background.curve_answer(project), background.answer(project)
    assert set(first.arrays) == set(CURVE)
    for name in CURVE:
        assert np.array_equal(first.arrays[name], whole.arrays[name]), name
    for key in ("head", "kind", "terms", "points", "curve", "manual_seed", "pending_holds"):
        assert first.header.get(key) == whole.header.get(key), key
    assert first.header["band_pending"] is True and "band_pending" not in whole.header
    return first


@pytest.mark.parametrize("kind", ["chebyshev", "pspline", "manual", "hump", "measured"])
def test_the_curve_alone_is_the_whole_answers_curve(tmp_path_factory, tmp_path, kind):
    """Each background kind, and a declared hump, on a pattern with a limited
    range and an excluded region: the channels and the curve are the compiled
    model's own."""
    project = _unfitted(tmp_path_factory)
    tt = project.data.tt()
    lo, hi = float(tt[0]), float(tt[-1])
    project.doc.two_theta_limits = (lo + 0.05 * (hi - lo), hi - 0.05 * (hi - lo))
    project.set_excluded_regions([(lo + 0.4 * (hi - lo), lo + 0.45 * (hi - lo))])
    ins = project.refinement.instrument.model_copy(deep=True)
    if kind == "manual":
        _manual(GuiSession(project, state_dir=tmp_path), project)
    elif kind == "pspline":
        ins.background = BackgroundPSpline.for_range(lo, hi)
        for k, c in enumerate(ins.background.coefficients):
            c.value = 40.0 + 3.0 * k
        project.refinement.edit(instrument=ins)
    elif kind == "measured":
        ins.background = BackgroundFixedPlusChebyshev(
            fixed_two_theta=tt.tolist(), fixed_intensity=(30.0 + 0.1 * tt).tolist(),
            fixed_sigma=np.full(len(tt), 2.0).tolist(),
            chebyshev={"coefficients": [{"value": 12.0}, {"value": -3.0}]})
        project.refinement.edit(instrument=ins)
    elif kind == "hump":
        ins.extra_components = [HumpComponent(position={"value": lo + 0.3 * (hi - lo)},
                                              height={"value": 50.0}, fwhm={"value": 6.0})]
        project.refinement.edit(instrument=ins)
    first = _same_curve(project)
    assert len(first.arrays["two_theta"]) == int(project.fitted_mask().sum()) < len(tt)


def test_the_curve_is_served_without_a_compile_or_a_band(tmp_path_factory, tmp_path, monkeypatch):
    """What made a placed point slow: the compile and the band ran before the
    curve was served. Neither is reached for the curve alone."""
    project = _unfitted(tmp_path_factory)
    session = GuiSession(project, state_dir=tmp_path)

    def never(*_a, **_k):
        raise AssertionError("the curve alone reached the compile or the band")

    monkeypatch.setattr(background.preview, "_base", never)
    monkeypatch.setattr(background, "band_esd", never)
    packed = session.background(band=False)
    assert set(packed.arrays) == set(CURVE)
    with pytest.raises(AssertionError, match="reached the compile"):
        session.background()


def test_the_route_serves_the_curve_alone_on_request(tmp_path_factory, tmp_path):
    project = _unfitted(tmp_path_factory)
    session = GuiSession(project, state_dir=tmp_path)
    route = next(fn for key, fn in ROUTES.items() if key == ("GET", "/api/background"))
    assert "band_pending" in route(session, {"band": ["0"]}, {}).header
    assert "band_pending" not in route(session, {}, {}).header


def test_a_type_switch_with_unset_terms_frees_all_of_them_or_none(tmp_path_factory,
                                                                  tmp_path):
    """An edit frees a background that replaces a free one whole (WP-2439), and
    this route fixes the terms its caller left unset.  It fixed the ones the
    old background had a name for and left the rest free."""
    project = _unfitted(tmp_path_factory)
    session = GuiSession(project, state_dir=tmp_path)
    # as a stage leaves it: free in the plan's set
    project.refinement._free_paths = [f"instrument.background.c{k}" for k in range(6)]
    ins = session.instrument()["instrument"]
    spline = BackgroundPSpline.for_range(20.0, 120.0).model_dump(mode="json")
    answer = session.instrument_patch({"instrument": {**ins, "background": spline}})
    rows = _coefficients(project)
    assert len(rows) == len(spline["coefficients"]) > 6
    assert {vary for vary, _ in rows.values()} == {False}, rows
    assert answer["fixed"] == sorted(rows)
