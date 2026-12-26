"""v0.2 events stream, the HTML page, live watch, and history merge/cherry-pick."""

import json
import urllib.request
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.history.events import EventStream, read_events
from rietx.strategy.staged import Stage
from tests.test_refine_synthetic import perturbed_models, synthesize

OUT = Path(__file__).parent / "output"


@pytest.fixture(scope="module")
def synthetic_pattern():
    return synthesize()


# ----------------------------------------------------------------------
# event stream
# ----------------------------------------------------------------------
def test_events_written_and_readable(tmp_path, synthetic_pattern):
    structure, ins = perturbed_models()
    log = tmp_path / "events.jsonl"
    ref = rx.Refinement(structure, ins, history=False)
    ref.fit(synthetic_pattern, events=log, plan="mccusker_default")

    events = read_events(log)
    kinds = [e.kind for e in events]
    assert kinds[0] == "fit_start"
    assert kinds[-1] == "fit_end"
    stages = [e.data["stage"] for e in events if e.kind == "stage_start"]
    # no closing stage by default since WP-2222
    assert stages == ["scale_bkg", "zero", "cell", "profile_w", "profile"]
    # per-iteration heartbeat really came from inside the solver
    evals = [e for e in events if e.kind == "eval"]
    assert len(evals) > 10
    assert all("cost" in e.data and e.data["cost"] >= 0 for e in evals)
    # timestamps are monotone
    ts = [e.t for e in events]
    assert all(b >= a for a, b in zip(ts, ts[1:]))
    # costs within a stage end lower than they start
    for e in events:
        if e.kind == "stage_end":
            assert e.data["cost_final"] <= e.data["cost_initial"] * (1 + 1e-12)


def test_eval_events_carry_the_trajectory_fields(synthetic_pattern):
    """WP-1113: ``accepted``/``step_norm``/``values`` ride every ``eval``.

    Open-dict fields on an existing kind — no ``EVENT_SCHEMA_VERSION`` bump
    (the rule is the module docstring's).  Three properties, per stage: the
    accepted subset is cost-monotone (TRF accepts only strictly better
    trials, and ``accepted`` is that reconstruction made explicit); the first
    evaluation of a solve has no ``step_norm`` (there is no incumbent yet)
    while every later one does; and ``values`` aligns element for element
    with ``stage_start.free_paths``, which is what makes the physical
    trajectory readable off the stream alone.

    This is TRF's stream.  The LM driver's has its own vocabulary (λ on every
    trial, no event for the start) and its own test,
    ``test_solver_seam.py::test_lm_eval_stream_carries_every_measured_trial``.
    """
    structure, ins = perturbed_models()
    seen: list[dict] = []
    ref = rx.Refinement(structure, ins, history=False, solver="trf")
    ref.fit(synthetic_pattern, events=seen.append, plan="mccusker_default")

    free_paths: dict[str, list[str]] = {}
    evals: dict[str, list[dict]] = {}
    for event in seen:
        if event["kind"] == "stage_start":
            free_paths[event["data"]["stage"]] = event["data"]["free_paths"]
        elif event["kind"] == "eval":
            evals.setdefault(event["data"]["stage"], []).append(event["data"])
    assert evals and set(evals) == set(free_paths)

    # stage_end names *which* criterion ended the solve — the writer the
    # declared field needs (WP-1076's rule; the vocabulary is
    # LSQOutcome.termination's)
    terminations = [e["data"]["termination"] for e in seen
                    if e["kind"] == "stage_end"]
    assert terminations and all(
        t in {"ftol", "xtol", "ftol+xtol", "max_nfev"}
        for t in terminations), terminations

    for stage, stage_evals in evals.items():
        assert all({"accepted", "cost", "values"} <= e.keys()
                   for e in stage_evals)
        first, rest = stage_evals[0], stage_evals[1:]
        assert first["accepted"] and "step_norm" not in first
        assert all("step_norm" in e and e["step_norm"] >= 0.0 for e in rest)
        accepted = [e["cost"] for e in stage_evals if e["accepted"]]
        assert accepted == sorted(accepted, reverse=True), \
            f"{stage}: an accepted cost went back up"
        paths = free_paths[stage]
        assert paths, "a stage with nothing free emits no evals to align"
        assert all(len(e["values"]) == len(paths) for e in stage_evals)
        assert all(np.isfinite(v) for e in stage_evals for v in e["values"])


def test_events_callback_no_file(synthetic_pattern):
    structure, ins = perturbed_models()
    seen = []
    ref = rx.Refinement(structure, ins, history=False)
    ref.fit(synthetic_pattern, events=seen.append, plan="mccusker_default")
    assert any(e["kind"] == "eval" for e in seen)
    assert seen[-1]["kind"] == "fit_end"
    assert seen[-1]["data"]["rwp"] < 0.2


def test_event_stream_hot_loop_is_plain_json(tmp_path):
    stream = EventStream(path=tmp_path / "e.jsonl")
    stream.emit("eval", stage="s", n_eval=1, cost=1.5)
    stream.close()
    # the run header is the first line (WP-1322), the event the second
    header, line = (tmp_path / "e.jsonl").read_text(
        encoding="utf-8").strip().splitlines()
    assert json.loads(header)["record"] == "run"
    parsed = json.loads(line)
    assert parsed["record"] == "event"
    assert parsed["data"] == {"stage": "s", "n_eval": 1, "cost": 1.5}


# ----------------------------------------------------------------------
# the opt-in preview on accepted evals (WP-1949)
# ----------------------------------------------------------------------
def _last_stage_previews(seen: list[dict]) -> tuple[dict, list[dict]]:
    """The last stage's ``stage_start`` data and its previewed ``eval``s."""
    start = [e for e in seen if e["kind"] == "stage_start"][-1]
    stage = start["data"]["stage"]
    evals = [e for e in seen if e["kind"] == "eval"
             and e["data"]["stage"] == stage]
    return start["data"], evals


@pytest.mark.parametrize("solver", ["lm", "trf"])
def test_a_preview_rides_accepted_evals_to_the_callback_alone(
        tmp_path, synthetic_pattern, solver):
    """WP-1949's acceptance: a callback draws the curve and the atoms from
    accepted ``eval`` events alone, within the documented 8e-6 of
    ``predict()``, and the stream's own file never carries the preview.

    ``y_calc`` is read off the residual the driver measured (``y_obs − r·σ``),
    so on the last accepted evaluation — the answer — it is the fitted curve.
    ``predict()`` evaluates a compile *at* the answer, whose windows differ
    from the stage's (its docstring), which is the 8e-6.  The bar has little
    headroom: 4.38e-6 on this fixture, and 7.45e-6 (93 % of it) with an
    excluded region or ``two_theta_limits`` 5° in from each end (review of
    #1623).  That gap is ``predict()``'s, never the preview's, so a fixture
    change tripping it says nothing about the preview; the exact check of
    ``y_calc`` against the event's own residual is the toy test below.
    """
    structure, ins = perturbed_models()
    seen: list[dict] = []
    log = tmp_path / "e.jsonl"
    stream = EventStream(path=log, callback=seen.append, preview=True)
    ref = rx.Refinement(structure, ins, history=False, solver=solver)
    ref.fit(synthetic_pattern, events=stream, plan="mccusker_default")
    stream.close()

    evals = [e for e in seen if e["kind"] == "eval"]
    assert evals and any(e["data"]["accepted"] for e in evals)
    for e in evals:
        assert ("preview" in e) == e["data"]["accepted"], e["data"]
    assert all("preview" not in e for e in seen if e["kind"] != "eval")
    # the file got the plain lines: no preview, and nothing it could not write
    assert "preview" not in log.read_text(encoding="utf-8")

    start, stage_evals = _last_stage_previews(seen)
    accepted = [e for e in stage_evals if e["data"]["accepted"]]
    for e in accepted:
        pv = e["preview"]
        assert set(pv) == {"two_theta", "y_calc", "values"}
        assert pv["y_calc"].shape == pv["two_theta"].shape
        assert not pv["two_theta"].flags.writeable
        # every free value the event carries is among the moving ones, equal
        for path, value in zip(start["free_paths"], e["data"]["values"]):
            assert pv["values"][path] == value
    # the moving set reaches past the free set: the tied cell and coordinates
    moving = set(accepted[-1]["preview"]["values"])
    assert set(start["free_paths"]) < moving
    assert "phases.0.cell.b" in moving

    last = accepted[-1]["preview"]
    y = ref.predict()
    assert len(y) == len(last["y_calc"])
    gap = np.max(np.abs(last["y_calc"] - y)) / np.max(np.abs(y))
    assert gap <= 8e-6, gap

    if solver == "lm":
        _draw_preview(last, synthetic_pattern, OUT / "wp1949_preview_obs_calc_diff.png")


@pytest.mark.parametrize("mode", ["pawley", "lebail"])
def test_a_preview_in_the_extraction_modes(synthetic_pattern, mode):
    """Pawley carries its intensities in θ, so its preview is the fitted
    curve to the 8e-6 bar.  Le Bail's residual reads intensities frozen for
    the solve, re-extracted only after it, so its preview is the curve the
    solve minimised and is not held to ``predict()`` (``_preview_builder``'s
    docstring has the measured gap)."""
    structure, ins = perturbed_models()
    seen: list[dict] = []
    ref = rx.Refinement(structure, ins, history=False)
    ref.fit(synthetic_pattern, mode=mode, plan="mccusker_default",
            events=EventStream(callback=seen.append, preview=True))
    evals = [e for e in seen if e["kind"] == "eval"]
    assert evals and all(("preview" in e) == e["data"]["accepted"]
                         for e in evals)
    _, stage_evals = _last_stage_previews(seen)
    last = [e for e in stage_evals if e["data"]["accepted"]][-1]["preview"]
    assert np.all(np.isfinite(last["y_calc"]))
    if mode == "pawley":
        y = ref.predict()
        gap = np.max(np.abs(last["y_calc"] - y)) / np.max(np.abs(y))
        assert gap <= 8e-6, gap


class _ToyModel:
    """What :func:`_preview_builder` and ``rows.block`` read off a compiled
    model: a grid, the data and σ, and one penalty block of two rows after
    the data block, so a slice of the wrong rows changes the length."""

    def __init__(self):
        self.tt = self.grid = np.linspace(10.0, 20.0, 41)
        self.n_points = self.tt.size
        self.sigma = np.linspace(0.5, 1.5, self.tt.size)
        self.y_obs = self._curve(np.array([3.0, 14.0, 0.8]))
        self.bkg_penalty = np.zeros((2, 1))
        self.pawley = self.restraints = self.origin = None

    def _curve(self, theta):
        amp, centre, width = theta
        return amp * np.exp(-((self.tt - centre) / width) ** 2) + 1.0

    def residual(self, theta):
        theta = np.asarray(theta, dtype=np.float64)
        data = (self.y_obs - self._curve(theta)) / self.sigma
        return np.concatenate([data, 0.1 * (theta[:2] - [3.0, 14.0])])


class _ToyTable:
    """The table half: θ is the physical vector, and ``x`` moves with ``a``
    as a tie would, so the moving set is the free set plus one."""

    free_paths = ["a", "c", "w"]
    moving_paths = ["a", "c", "w", "x"]

    def decode(self, theta):
        a, c, w = (float(v) for v in theta)
        return {"a": a, "c": c, "w": w, "x": 2.0 * a}

    def free_values(self, theta):
        return [float(v) for v in theta]


@pytest.mark.parametrize("solver", ["lm", "trf"])
def test_a_previewed_curve_is_its_own_events_residual(solver):
    """Every preview's ``y_calc`` is ``y_obs − σ·r(θ)`` at *its own* event's
    θ, on a toy residual whose output moves with θ (review of #1623).

    The ``predict()`` bar in the test above reads only the last accepted
    preview, where the curve has converged, so a preview built from the
    previous accepted residual passes it; here each accepted evaluation
    moves the curve, and a lagged ``r`` fails on the first step.  θ is read
    off the event's ``data["values"]``, which ``_free_values`` writes, never
    off the preview it checks.
    """
    from scipy.optimize import least_squares

    from rietx.optimize import least_squares as ls
    from rietx.optimize import lm

    model, table = _ToyModel(), _ToyTable()
    seen: list[dict] = []
    stream = EventStream(callback=seen.append, preview=True)
    preview = ls._preview_builder(model, table)
    tracker = ls._StepTracker()
    x0 = np.array([1.5, 13.0, 1.4])
    lo, hi = np.full(3, -np.inf), np.full(3, np.inf)
    jac = lambda th: _fd_jacobian(model.residual, th)  # noqa: E731
    if solver == "lm":
        ls._lm_outcome(model.residual, jac, x0, lo, hi, max_nfev=50,
                       ftol=lm.FTOL, inequalities=None, events=stream,
                       stage="toy", track=tracker, table=table,
                       preview=preview)
    else:
        least_squares(ls._tracked(model.residual, tracker, stream, "toy",
                                  table, preview=preview),
                      x0, jac=jac, method="trf", max_nfev=50)

    previewed = [e for e in seen if "preview" in e]
    curves = [e["preview"]["y_calc"] for e in previewed]
    # the toy moves: the early accepted curves differ by far more than the
    # bar below, so a preview one accepted evaluation behind would show
    assert len(previewed) >= 3
    assert all(np.max(np.abs(b - a)) > 1e-3 for a, b in zip(curves[:3], curves[1:3]))
    for e in previewed:
        theta = np.array(e["data"]["values"])
        r = model.residual(theta)
        expected = model.y_obs - r[:model.tt.size] * model.sigma
        np.testing.assert_allclose(e["preview"]["y_calc"], expected,
                                   rtol=0, atol=1e-12)
        assert e["preview"]["values"] == table.decode(theta)


def _fd_jacobian(residual, theta, h=1e-7):
    r0 = residual(theta)
    cols = []
    for i in range(theta.size):
        step = np.array(theta, dtype=np.float64)
        step[i] += h
        cols.append((residual(step) - r0) / h)
    return np.stack(cols, axis=1)


def _draw_preview(preview: dict, pattern, path: Path) -> None:
    """The obs/calc/diff picture a viewer draws from one preview (WP-1949)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    tt = preview["two_theta"]
    obs = np.interp(tt, np.asarray(pattern.two_theta), np.asarray(pattern.intensity))
    fig, (top, bottom) = plt.subplots(
        2, 1, sharex=True, figsize=(7, 4), gridspec_kw={"height_ratios": [3, 1]})
    top.plot(tt, obs, ".", ms=2, label="obs")
    top.plot(tt, preview["y_calc"], "-", lw=0.8, label="calc (preview)")
    top.legend()
    bottom.plot(tt, obs - preview["y_calc"], "-", lw=0.6)
    bottom.set_xlabel("2θ (°)")
    OUT.mkdir(exist_ok=True)
    fig.savefig(path, dpi=110)
    plt.close(fig)


def test_without_the_option_no_event_carries_a_preview(synthetic_pattern):
    structure, ins = perturbed_models()
    seen: list[dict] = []
    stream = EventStream(callback=seen.append)
    assert stream.preview is False
    rx.Refinement(structure, ins, history=False).fit(
        synthetic_pattern, events=stream, plan="mccusker_default")
    assert seen and all("preview" not in e for e in seen)


def test_a_preview_without_a_callback_is_refused(tmp_path):
    with pytest.raises(ValueError, match="needs a callback"):
        EventStream(path=tmp_path / "e.jsonl", preview=True)


def test_a_series_hands_each_pattern_its_preview(synthetic_pattern):
    """The series wraps the caller's stream per pattern (``_SeriesStream``);
    the preview passes through it, stamped like every other event."""
    structure, ins = perturbed_models()
    seen: list[dict] = []
    # The second pattern is scaled: an identical one starts the warm refit
    # already converged, so it takes no trial step and emits no ``eval`` to
    # carry a preview (main's warm_refit, seen after the 2026-11-19 merge).
    second = synthetic_pattern.model_copy(update={
        "intensity": list(np.asarray(synthetic_pattern.intensity) * 1.2)})
    series = rx.SequentialRefinement(structure, ins, history=False)
    series.fit([synthetic_pattern, second], x=[1.0, 2.0], plan="mccusker_default",
               events=EventStream(callback=seen.append, preview=True))
    previewed = [e for e in seen if "preview" in e]
    assert {e["data"]["series_index"] for e in previewed} == {0, 1}
    assert all(e["data"]["accepted"] for e in previewed)


def test_a_joint_fit_refuses_a_preview(synthetic_pattern):
    """Its data rows are several histograms', so no one grid draws them."""
    structure, ins = perturbed_models()
    with pytest.raises(ValueError,
                       match=r"preview=True\) is not supported on a joint fit"):
        rx.refine_joint([synthetic_pattern, synthetic_pattern], structure,
                        [ins, ins.model_copy(deep=True)],
                        plan="mccusker_default",
                        events=EventStream(callback=lambda e: None,
                                           preview=True))


# ----------------------------------------------------------------------
# the self-contained page (WP-1461)
# ----------------------------------------------------------------------
@pytest.fixture(scope="module")
def page_result():
    structure, ins = perturbed_models()
    return rx.Refinement(structure, ins, history=False).fit(synthesize(), plan="mccusker_default")


def page_parts(html: str):
    """The spec and the curves a written page carries, read as the page reads them."""
    import base64
    import re

    from rietx.viz.packed import unpack

    spec = re.search(r'<script type="application/json" id="spec">(.*?)</script>', html, re.S)
    body = re.search(r'<script type="application/octet-stream" id="curves">(.*?)</script>',
                     html, re.S)
    return json.loads(spec.group(1)), unpack(base64.b64decode(body.group(1)))


def test_write_html_is_self_contained_and_draws_with_the_chart_module(tmp_path, page_result):
    import re

    from rietx.viz import write_html

    result = page_result
    out = tmp_path / "fit.html"
    write_html(result, str(out))
    html = out.read_text(encoding="utf-8")
    # nothing fetched: no script or stylesheet by reference, and no plotly
    assert not re.search(r"<script[^>]+src=|<link", html)
    # plotly's global; the module's comments name the library they replaced
    assert "Plotly" not in html
    # uPlot inlined with its notice, which MIT asks of every copy, and the module
    assert "Copyright (c) 2022 Leon Sorokin" in html
    assert "var uPlot=" in html and "export function pattern(" in html

    # the numbers are the fit's own doubles, and one residual of the three
    spec, curves = page_parts(html)
    assert set(curves.arrays) == {"two_theta", "y_obs", "y_calc", "y_background", "delta_raw"}
    for key in ("two_theta", "y_obs", "y_calc", "y_background"):
        np.testing.assert_array_equal(curves.arrays[key], getattr(result, key))
    np.testing.assert_array_equal(curves.arrays["delta_raw"],
                                  np.asarray(result.y_obs) - np.asarray(result.y_calc))
    assert curves.header["ticks"] == {k: list(v) for k, v in result.ticks.items()}
    # the raw difference is the default, as in the matplotlib panel: both are a
    # file someone takes away and reads as a figure
    assert spec["residual"] == "delta" and spec["band"] is False
    assert spec["labels"] == {"y": "intensity", "resid": "Δ",
                              "x": "2θ", "xunit": "°", "xdigits": 4}
    assert [e["label"] for e in spec["legend"]] == [
        "observed", "calculated", "background", "difference",
        *[f"hkl: {name}" for name in result.ticks]]


def _bare_tof_bank_result(tof, y_obs, y_calc, **kw):
    """A minimal single-bank TOF ``RefinementResult`` — no fit, just curves."""
    from rietx.schemas.common import Provenance
    from rietx.schemas.results import RefinementResult, Statistics

    return RefinementResult(
        status="converged", mode="rietveld", parameters=[],
        statistics=Statistics(rwp=0.05, rp=0.04, rexp=0.045, gof=1.1, chi2=1.2,
                              n_points=len(tof), n_free_parameters=3),
        provenance=Provenance(package_version="test", created_utc="now"),
        tof=list(tof), y_obs=list(y_obs), y_calc=list(y_calc), **kw)


def test_the_page_draws_a_tof_bank_on_its_own_abscissa():
    """A bank's page carries its flight times, and the readout names them.

    ``page`` read ``result.two_theta``, which is ``None`` on every TOF result;
    it reads ``result.x()`` and the spec tells the readout what x is."""
    from rietx.viz.html import page

    tof = np.linspace(12000.0, 12600.0, 61)
    y_calc = 100.0 + 60.0 * np.exp(-((tof - tof.mean()) ** 2) / 4000.0)
    y_obs = y_calc + np.random.default_rng(0).normal(0, 4, tof.size)
    result = _bare_tof_bank_result(tof, y_obs, y_calc,
                                   ticks={"phase 0": [12100.0, 12300.0]})
    spec, curves = page_parts(page(result))
    np.testing.assert_array_equal(curves.arrays["two_theta"], tof)
    assert curves.header["ticks"] == {"phase 0": [12100.0, 12300.0]}
    assert spec["labels"]["x"] == "TOF" and spec["labels"]["xunit"] == " µs"


def test_the_weighted_page_divides_by_the_results_own_sigma(tmp_path, page_result):
    """Δ/σ with its ±3σ band, and σ is ``RefinementResult.sig()``, the lookup
    every weighted residual in the package divides by."""
    from rietx.viz.html import page

    spec, curves = page_parts(page(page_result, weighted=True))
    assert "delta_raw" not in curves.arrays
    raw = np.asarray(page_result.y_obs) - np.asarray(page_result.y_calc)
    np.testing.assert_array_equal(curves.arrays["delta"], raw / page_result.sig())
    assert spec["residual"] == "weighted" and spec["band"] is True
    assert spec["labels"]["resid"] == "Δ/σ"
    assert "Δ/σ" in [e["label"] for e in spec["legend"]]


def test_the_page_decimates_past_its_budget_and_keeps_the_peak_tops(page_result):
    """``max_points`` is the GUI's ceiling unless given, and the decimation is
    the GUI's too, which keeps each bucket's extremes."""
    from rietx.viz.html import page

    _, whole = page_parts(page(page_result))
    assert "decimated" not in whole.header
    _, few = page_parts(page(page_result, max_points=600))
    assert few.header["decimated"] is True
    assert len(few.arrays["two_theta"]) <= 610 < len(page_result.two_theta)
    assert few.arrays["y_obs"].max() == max(page_result.y_obs)
    # the residual drawn keeps its worst misfit too, which Δ/σ's extremes alone
    # did not: −363 where the whole pattern's is −391
    assert few.arrays["delta_raw"].min() == whole.arrays["delta_raw"].min()


def test_each_tick_row_takes_its_own_ink_unless_it_is_alone():
    """The legend's inks are the ones the chart draws the rows in (``phaseInk``)."""
    from rietx.viz.html import _legend
    from rietx.viz.plots import PALETTES

    hue = PALETTES["light"]
    one = _legend({"a": [1.0]}, False, False, hue)
    assert [e["ink"] for e in one if e["mark"] == "tick"] == [hue["obs"]]
    assert "bkg" not in [e["id"] for e in one]
    two = _legend({"a": [1.0], "b": [2.0]}, True, True, hue)
    assert [e["ink"] for e in two if e["mark"] == "tick"] == hue["phase"][:2]


def test_the_page_script_parses_as_javascript():
    """Root CLAUDE.md: a page that is javascript is a file, ``node --check``ed.
    Its decisions are made in Python (``html.page``'s spec), so it has no
    DOM-free half for ``node --test``, and ``test_html_browser.py`` drives it."""
    import subprocess

    from rietx.viz.html import FIGURE_DIR
    from tests.test_rxplot import _node

    done = subprocess.run([_node(), "--check", str(FIGURE_DIR / "figure.mjs")],
                          capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr


def test_nothing_a_phase_is_called_can_close_the_script_it_is_written_in():
    from rietx.viz.html import _json, _script_safe

    value = {"label": "hkl: </script><script>alert(1)</script> & <!--"}
    text = _json(value)
    assert "<" not in text and ">" not in text and "&" not in text
    assert json.loads(text) == value
    with pytest.raises(ValueError, match="cannot be inlined"):
        _script_safe("const a = '</SCRIPT>';", "a module")


def test_plot_result_default_is_one_panel_with_the_raw_difference(
        synthetic_pattern):
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins, history=False)
    result = ref.fit(synthetic_pattern, plan="mccusker_default")

    OUT.mkdir(exist_ok=True)
    fig = result.plot(path=str(OUT / "viz_raw_default.png"))
    axes = fig.get_axes()
    assert len(axes) == 1, "the raw difference shares the intensity axis"
    # the caption is the title: fit statistics ride as a corner annotation, so
    # a panel pasted into a report does not arrive carrying a second one
    assert axes[0].get_title() == ""
    assert axes[0].get_legend() is None
    assert any("Rwp" in t.get_text() or "R_" in t.get_text()
               for t in axes[0].texts)

    fig_w = result.plot(path=str(OUT / "viz_weighted_optin.png"), weighted=True)
    assert len(fig_w.get_axes()) == 2
    assert fig_w.get_axes()[1].get_ylabel() == r"$\Delta/\sigma$"

    # every gutter label lands inside the axes it labels, tick rows or not.
    # Without rows there is almost nothing below the data floor, and the curve
    # labels — which converge there on any pattern that ends in background —
    # spread straight out of the bottom of the panel.  Nothing in matplotlib
    # warns about that; only looking at it, or this, catches it.
    bare = result.model_copy(deep=True)
    bare.ticks = {}
    for kw in ({}, {"weighted": True}, {"label_align": "curve"}):
        stem = "_".join(["viz_no_ticks", *(f"{k}-{v}" for k, v in kw.items())])
        ax = bare.plot(path=str(OUT / f"{stem}.png"), **kw).get_axes()[0]
        lo, hi = ax.get_ylim()
        assert all(lo <= t.get_position()[1] <= hi for t in ax.texts), kw


def test_the_residual_sits_between_the_data_and_the_tick_rows(
        synthetic_pattern):
    """Reading order down the figure: data, residual, index — in both layouts.

    Before this the weighted panel drew the rows on the *intensity* axes, which
    put the index between the peaks and the residual they explain.  The two
    layouts reach it differently — one axes with everything offset below the
    floor, or the rows following the residual into the lower panel — so both
    are asserted, and asserting only the drawn y values would pass on either
    while the rows sat in the wrong axes.
    """
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins, history=False)
    result = ref.fit(synthetic_pattern, plan="mccusker_default")
    OUT.mkdir(exist_ok=True)

    from rietx.viz.plots import PALETTES
    grey = PALETTES["light"]["diff"]
    n = len(result.ticks)

    inline = result.plot(path=str(OUT / "viz_order_inline.png")).get_axes()[0]
    rows = inline.get_lines()[-n:]              # rows are drawn last
    diff_line = next(ln for ln in inline.get_lines() if ln.get_color() == grey)
    assert max(max(r.get_ydata()) for r in rows) < min(diff_line.get_ydata())

    panel = result.plot(path=str(OUT / "viz_order_panel.png"),
                        weighted=True).get_axes()
    assert len(panel[0].get_lines()) <= 3, "rows left on the intensity axes"
    assert len(panel[1].get_lines()) == 1 + n
    rows = panel[1].get_lines()[-n:]
    assert max(max(r.get_ydata()) for r in rows) < min(panel[1].get_lines()[0].get_ydata())


def test_nonlinear_intensity_moves_the_difference_to_its_own_panel(
        synthetic_pattern):
    """A raw difference is negative by construction; a log axis cannot draw it.

    So `y_scale` other than linear forces the panel layout — on a *linear*
    axis, in the intensity's own units, which is a move and not a rescale.  The
    layout arithmetic is done in the axis's transformed space, and the check
    that it was is the headroom: on a log axis a fraction of the *data* range
    would put the ceiling orders of magnitude above the tallest peak.
    """
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins, history=False)
    result = ref.fit(synthetic_pattern, plan="mccusker_default")
    OUT.mkdir(exist_ok=True)
    top = float(np.max(result.y_obs))

    def headroom(ax):
        """Share of the panel's *height* left above the tallest point."""
        y_top = ax.transData.transform((ax.get_xlim()[0], top))[1]
        floor_px = ax.transAxes.transform((0.0, 0.0))[1]
        ceil_px = ax.transAxes.transform((0.0, 1.0))[1]
        return (ceil_px - y_top) / (ceil_px - floor_px)

    for scale in ("linear", "log", "sqrt", "asinh"):
        fig = result.plot(path=str(OUT / f"viz_yscale_{scale}.png"),
                          y_scale=scale, weighted=scale == "linear")
        axes = fig.get_axes()
        assert len(axes) == 2, scale
        assert axes[0].get_yscale() == ("log" if scale == "log" else
                                        "function" if scale == "sqrt" else
                                        "linear" if scale == "linear" else scale)
        assert axes[1].get_yscale() == "linear", scale
        assert axes[1].get_ylabel() == ("obs $-$ calc" if scale != "linear"
                                        else r"$\Delta/\sigma$"), scale
        # the headroom is one fixed share of the panel's *height* on every
        # scale — which is what "the layout is arithmetic in display distance"
        # means, and what a fraction of the data range would not give
        assert headroom(axes[0]) == pytest.approx(1 / 6, abs=0.01), scale
        # and the spine still stops at the data, not at the ceiling
        assert axes[0].spines["left"].get_bounds()[1] == pytest.approx(top)

    with pytest.raises(ValueError, match="y_scale must be one of"):
        result.plot(y_scale="logit")

    # a pattern living inside one decade has no decade to label, and asking a
    # log axis for the decades *inside its range* then returns none at all —
    # an axis with no numbers on it, which nothing else here would notice
    flat = result.model_copy(deep=True)
    flat.y_obs = list(np.clip(np.asarray(result.y_obs), 300.0, 900.0))
    ax = flat.plot(path=str(OUT / "viz_yscale_log_sub_decade.png"),
                   y_scale="log").get_axes()[0]
    assert len(ax.get_yticks()) >= 3


def test_q_and_d_axes_are_the_same_pattern_in_another_coordinate(
        synthetic_pattern):
    """Q and d are derived through λ, so both demand it and neither states it.

    A *d* axis is drawn ascending — the pattern mirrored rather than the axis
    counting down — and the reflection rows have to make the same trip, which
    is the half a transform on the curves alone would silently get wrong.
    """
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins, history=False)
    result = ref.fit(synthetic_pattern, plan="mccusker_default")
    lam = ins.source.lines[0].wavelength.value
    OUT.mkdir(exist_ok=True)

    tt = np.asarray(result.two_theta)
    sin_theta = np.sin(np.radians(tt) / 2.0)

    q = result.plot(path=str(OUT / "viz_axis_q.png"), x_axis="q",
                    wavelength=lam).get_axes()[0]
    assert "$Q$" in q.get_xlabel() and "lambda" not in q.get_xlabel()
    assert q.get_xlim()[1] == pytest.approx(4 * np.pi * sin_theta.max() / lam)

    d = result.plot(path=str(OUT / "viz_axis_d.png"), x_axis="d",
                    wavelength=lam).get_axes()[0]
    lo, hi = d.get_xlim()
    assert lo < hi, "a d axis is drawn ascending, never reversed"
    assert hi == pytest.approx(lam / (2 * sin_theta.min()))
    row = d.get_lines()[-1]
    assert lo <= min(row.get_xdata()) and max(row.get_xdata()) <= hi

    with pytest.raises(ValueError, match="wavelength"):
        result.plot(x_axis="q")
    # **A deliberate contract change (T-1c).**  ``"tof"`` used to be refused as
    # a name the vocabulary did not have; it is now a real member of
    # ``X_AXES``, and what refuses it here is the *result* — this one's
    # abscissa is 2θ, so the flight-time coordinate is not one it can be drawn
    # against.  The refusal is stronger than the old one: it names the axis
    # this result has, not just the set of legal spellings.
    from rietx.viz.plots import X_AXES

    assert "tof" in X_AXES
    with pytest.raises(ValueError, match="abscissa is 2θ in degrees"):
        result.plot(x_axis="tof", wavelength=lam)
    with pytest.raises(ValueError, match="x_axis must be one of"):
        result.plot(x_axis="d-spacing", wavelength=lam)


def test_curve_names_are_a_block_bottom_aligned_with_their_data(
        synthetic_pattern):
    """One block, one line of type apart, anchored at the foot of the data.

    Levelling each name with where its own curve ends is the prettier rule and
    the fragile one: observed, calculated and background all converge on the
    background at the right-hand end of most patterns, so their natural heights
    collide and the resolved order is whichever curve happened to end higher —
    it shuffles between datasets and reads as meaning something.  The block is
    fixed, in series order, and cannot collide with the residual's own label.
    """
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins, history=False)
    result = ref.fit(synthetic_pattern, plan="mccusker_default")
    OUT.mkdir(exist_ok=True)

    ax = result.plot(path=str(OUT / "viz_labels_block.png")).get_axes()[0]
    named = {t.get_text(): t.get_position()[1] for t in ax.texts}
    block = [named["observed"], named["calculated"]]
    if "background" in named:
        block.append(named["background"])
    assert block == sorted(block, reverse=True), "series order, top to bottom"
    gaps = [a - b for a, b in zip(block[:-1], block[1:], strict=True)]
    assert max(gaps) - min(gaps) < 1e-9, "one line of type, evenly"
    assert block[-1] - named["obs $-$ calc"] >= gaps[0] - 1e-9

    with pytest.raises(ValueError, match="label_align must be"):
        result.plot(label_align="middle")


def test_a_zoom_is_a_figure_of_its_own_data(synthetic_pattern):
    """`two_theta_range` is a window on the pattern, not a crop of the figure.

    Before the panel took the house conventions the y axis autoscaled over the
    *whole* pattern whatever the window was, so zooming into a weak region drew
    it as a flat line under the full pattern's tallest peak.  Everything the
    layout is built from — the intensity scale, the residual offset, the tick
    rows — now comes from what the window contains.
    """
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins, history=False)
    result = ref.fit(synthetic_pattern, plan="mccusker_default")

    tt = np.asarray(result.two_theta)
    y = np.asarray(result.y_obs)
    peak = float(tt[int(np.argmax(y))])
    # a window that excludes the tallest peak, on whichever side has room
    lo, hi = ((tt[0], peak - 1.0) if peak - tt[0] > tt[-1] - peak
              else (peak + 1.0, tt[-1]))
    window = (y[(tt >= lo) & (tt <= hi)]).max()

    OUT.mkdir(exist_ok=True)
    zoom = result.plot(path=str(OUT / "viz_zoom_window.png"),
                       two_theta_limits=(float(lo), float(hi)))
    assert zoom.get_axes()[0].get_ylim()[1] < float(y.max())
    # the spine spans the window's own data, so no peak escapes the axis and
    # none of the axis is empty above it
    assert zoom.get_axes()[0].spines["left"].get_bounds()[1] == pytest.approx(window)


def test_one_phase_tick_row_is_neutral_and_two_are_not(synthetic_pattern):
    """Colour is for telling rows apart, and one row has nothing to tell apart.

    The failure this pins is a renderer that reaches into a phase palette by
    row index: a single-phase pattern then gets a coloured row that means
    nothing, and the reader spends attention learning a code with one entry.
    """
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins, history=False)
    result = ref.fit(synthetic_pattern, plan="mccusker_default")
    assert len(result.ticks) == 1

    from rietx.viz.plots import PALETTES

    OUT.mkdir(exist_ok=True)
    one = result.plot(path=str(OUT / "viz_ticks_one_phase.png"), weighted=False)
    # the tick row is the last thing drawn on the intensity axes
    assert one.get_axes()[0].get_lines()[-1].get_markerfacecolor() == \
        PALETTES["light"]["tick"]

    two = result.model_copy(deep=True)
    name, positions = next(iter(result.ticks.items()))
    two.ticks = {name: positions, "impurity": [p + 0.3 for p in positions]}
    fig = two.plot(path=str(OUT / "viz_ticks_two_phases.png"), weighted=False)
    rows = fig.get_axes()[0].get_lines()[-2:]
    assert [r.get_markerfacecolor() for r in rows] == PALETTES["light"]["phase"][:2]


def test_plot_style_dark_flips_the_ground_and_leaves_light_alone(synthetic_pattern):
    """`style="dark"` exists because the residual, the background line and the
    zero rule are chosen *per ground* (WP-1068, for the manual's dark-mode
    figures): subordinate means darker than the text on a white page and dimmer
    than it on a black one, so a plain `dark_background` context around the call
    would flip the axes and leave all three at their light-ground hues.  What
    matters is that the ground flips and the series colours change with it."""
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins, history=False)
    result = ref.fit(synthetic_pattern, plan="mccusker_default")

    OUT.mkdir(exist_ok=True)
    light = result.plot(path=str(OUT / "viz_style_light.png"), weighted=True)
    dark = result.plot(path=str(OUT / "viz_style_dark.png"), style="dark",
                       weighted=True)

    assert light.get_facecolor()[:3] == (1.0, 1.0, 1.0)
    assert sum(dark.get_facecolor()[:3]) < 0.3, "dark style did not darken the figure"
    # the difference curve is the one the plain style context would have lost
    light_diff = light.get_axes()[1].get_lines()[0].get_color()
    dark_diff = dark.get_axes()[1].get_lines()[0].get_color()
    assert light_diff == "#737373" and dark_diff != light_diff

    with pytest.raises(ValueError, match="style must be one of"):
        result.plot(style="solarized")


# ----------------------------------------------------------------------
# live session + watch server
# ----------------------------------------------------------------------
def test_live_session_and_watch_server(tmp_path, synthetic_pattern):
    """A run writes its numbers, and the watcher serves them (WP-1402).

    ``fit.html`` is no longer produced: the picture cost the fit several
    megabytes a stage on its own thread, and the viewer draws the snapshot
    instead. ``rietx html`` still writes the self-contained page on demand.
    """
    from rietx.viz.live import LiveSession
    from rietx.watch import serve

    structure, ins = perturbed_models()
    live = tmp_path / "live"
    ref = rx.Refinement(structure, ins, history=False)
    ref.fit(synthetic_pattern, events=LiveSession(live), plan="mccusker_default")

    assert not (live / "fit.html").exists()
    assert (live / "events.jsonl").exists()
    snapshot = json.loads((live / "snapshot.json").read_text(encoding="utf-8"))
    assert snapshot["stage"] == "profile"        # the last stage a fit runs
    assert len(snapshot["two_theta"]) == snapshot["n_drawn"]
    assert next(iter(snapshot["ticks"].values()))["n_total"] > 0

    status = json.loads((live / "status.json").read_text(encoding="utf-8"))
    assert status["stage"] == "profile"
    assert status["rwp"] < 0.2
    # status.json is written from the snapshot payload, so the two cannot
    # disagree about what the stage achieved
    assert status["rwp"] == snapshot["statistics"]["rwp"]

    server = serve(live, port=0, block=False)    # port 0 → ephemeral
    try:
        port = server.server_address[1]
        index = urllib.request.urlopen(
            f"http://127.0.0.1:{port}/", timeout=5).read().decode()
        assert "rietx watch" in index and "events.jsonl" in index
        served = json.loads(urllib.request.urlopen(
            f"http://127.0.0.1:{port}/snapshot.json", timeout=5).read())
        assert served["two_theta"] == snapshot["two_theta"]
        tail = urllib.request.urlopen(
            f"http://127.0.0.1:{port}/events.jsonl", timeout=5).read()
        assert b'"fit_end"' in tail
    finally:
        server.shutdown()
        server.server_close()


def test_a_live_session_records_without_plotly(tmp_path, synthetic_pattern,
                                               monkeypatch):
    """A base install must be able to record a live view.

    Until WP-1402 building the figure was how the view was stored, so this
    raised ``ImportError`` on an install with no plotting library.
    """
    import sys

    from rietx.viz.live import LiveSession

    monkeypatch.setitem(sys.modules, "plotly", None)
    monkeypatch.setitem(sys.modules, "plotly.graph_objects", None)
    monkeypatch.setitem(sys.modules, "plotly.offline", None)

    structure, ins = perturbed_models()
    live = tmp_path / "live"
    rx.Refinement(structure, ins, history=False).fit(
        synthetic_pattern, events=LiveSession(live), plan="mccusker_default")

    assert json.loads((live / "snapshot.json").read_text(encoding="utf-8"))
    assert not (live / "fit.html").exists()


def test_cli_help_and_html(tmp_path, synthetic_pattern):
    from rietx.cli import main
    assert main(["--help"]) == 0

    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins, history=False)
    result = ref.fit(synthetic_pattern, plan="mccusker_default")
    src = tmp_path / "result.json"
    src.write_text(result.model_dump_json(), encoding="utf-8")
    out = tmp_path / "out.html"
    assert main(["html", str(src), str(out)]) == 0
    assert 'id="curves"' in out.read_text(encoding="utf-8")


# ----------------------------------------------------------------------
# history: merge + cherry-pick
# ----------------------------------------------------------------------
def test_merge_combines_disjoint_branches(synthetic_pattern):
    """Branch A refines zero only, branch B refines the cell only; the merge
    must carry BOTH refined values and record two parents."""
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    ref.fit(synthetic_pattern, plan=rx.RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"])]))
    base_id = ref.result_.node_id

    # branch A: zero only
    a = ref.branch(base_id)
    a.run_stage(synthetic_pattern, Stage("zero", ["instrument.zero_shift"]))
    zero_a = a.fitted_instrument.zero_shift.value
    a_id = a.result_.node_id

    # branch B: cell only
    b = ref.branch(base_id)
    b.run_stage(synthetic_pattern, Stage("cell", ["phases.*.cell.*"]))
    cell_b = b.fitted_structure.phases[0].cell.a.value
    b_id = b.result_.node_id
    assert b.fitted_instrument.zero_shift.value != pytest.approx(zero_a)

    merge_id = b.merge(a_id, prefer="ours")
    assert b.fitted_instrument.zero_shift.value == pytest.approx(zero_a)
    assert b.fitted_structure.phases[0].cell.a.value == pytest.approx(cell_b)

    node = ref.history[merge_id]
    assert node.action.kind == "merge"
    assert set(node.parents) == {a_id, b_id}
    assert ref.history.common_ancestor(a_id, b_id) == base_id

    # a merged state is a state like any other: it must refine onward
    result = b.run_stage(synthetic_pattern,
                         Stage("both", ["instrument.zero_shift", "phases.*.cell.*"]))
    assert result.status == "converged"


def test_merge_conflict_takes_preferred_side(synthetic_pattern):
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    ref.fit(synthetic_pattern, plan=rx.RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"])]))
    base_id = ref.result_.node_id

    a = ref.branch(base_id)
    a.run_stage(synthetic_pattern, Stage("zero", ["instrument.zero_shift"]),
                two_theta_limits=(4.0, 20.0))
    zero_a = a.fitted_instrument.zero_shift.value

    b = ref.branch(base_id)
    b.run_stage(synthetic_pattern, Stage("zero", ["instrument.zero_shift"]))
    zero_b = b.fitted_instrument.zero_shift.value
    assert zero_a != pytest.approx(zero_b, abs=0.0)

    b.merge(a.result_.node_id, prefer="theirs")
    assert b.fitted_instrument.zero_shift.value == pytest.approx(zero_a)


def test_cherry_pick_replays_a_stage_action(synthetic_pattern):
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    # the declared stages' replay; the closing stage is tests/test_closing_stage.py's
    ref.fit(synthetic_pattern, plan=rx.RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("zero", ["instrument.zero_shift"]),
    ], closing_window_tol=None))
    zero_node = ref.result_.node_id             # last stage = zero
    root_children = ref.history.children(ref.history.root.id)
    base_id = root_children[0].id               # after scale_bkg

    other = ref.branch(base_id)
    before = other.fitted_instrument.zero_shift.value
    result = other.cherry_pick(zero_node, synthetic_pattern)
    assert result.status == "converged"
    assert other.fitted_instrument.zero_shift.value != pytest.approx(before)
    picked = ref.history[result.node_id]
    assert picked.action.kind == "stage"
    assert picked.action.turn_on == ["instrument.zero_shift"]
    assert picked.parents == [base_id]

    with pytest.raises(ValueError, match="stage"):
        other.cherry_pick(ref.history.root.id, synthetic_pattern)


# ----------------------------------------------------------------------
# stage_end.rwp is the Rwp of the model the stage fitted (WP-1457, #441)
# ----------------------------------------------------------------------
def _one_stage_fit(*, peak: bool, two_theta_limits=None, events: bool = True,
                   keep: list | None = None):
    """A one-stage LaB6 fit freeing only linear parameters, events captured.

    Scale, background and a declared peak's area are all the model is linear
    in, so the final compile (#272) rebuilds the stage's own reflection list
    and windows and ``fit_end.rwp`` is evaluated on the same model at the same
    values: the two Rwps may then be compared to the bit.
    """
    from rietx.model.forward import WINDOW_AREA_TOL, compile_model
    from rietx.params.vector import ParameterTable
    from rietx.schemas.common import Parameter
    from rietx.schemas.instrument import BackgroundChebyshev, PeakComponent
    from tests.test_refine_synthetic import (
        TRUE_A,
        TRUE_BKG,
        TRUE_SCALE,
        TRUE_W,
        TRUE_ZERO,
        WAVELENGTH,
    )
    from tests.test_schemas import make_lab6

    def models(area):
        structure = make_lab6()
        for name in ("a", "b", "c"):
            getattr(structure.phases[0].cell, name).value = TRUE_A
        structure.phases[0].scale.value = TRUE_SCALE
        ins = rx.Instrument.debye_scherrer(wavelength=WAVELENGTH)
        ins.source.dispersion = None      # declared, never inherited
        ins.zero_shift.value = TRUE_ZERO
        ins.profile.w.value = TRUE_W
        ins.background = BackgroundChebyshev(
            coefficients=[Parameter(value=v) for v in TRUE_BKG])
        if peak:
            ins.extra_components = [PeakComponent(
                label="stray",
                center=Parameter(value=11.3, min=11.2, max=11.4),
                area=Parameter(value=area, min=0.0),
                fwhm=Parameter(value=0.08, min=0.02, max=0.3))]
        return structure, ins

    structure, ins = models(area=40.0)
    tt = np.arange(3.0, 24.0, 0.005)
    grid = rx.PatternData(two_theta=tt.tolist(),
                          intensity=np.zeros_like(tt).tolist())
    table = ParameterTable(structure, ins)
    # drawn at the declared stage's windows, the stage this fit runs alone and
    # the setting PRE_FIX_NO_PEAK_RWP was measured at (WP-2002 moved the default)
    y = compile_model(structure, ins, grid, mode="rietveld",
                      window_area_tol=WINDOW_AREA_TOL).evaluate(table.decode(table.x0()))
    y = np.random.default_rng(7).poisson(np.maximum(y, 1.0)).astype(float)
    data = rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist())

    structure, ins = models(area=15.0)
    structure.phases[0].scale.value = TRUE_SCALE * 1.8
    ins.background = BackgroundChebyshev.with_terms(3)
    free = ["phases.0.scale", "instrument.background.*"]
    if peak:
        free.append("instrument.extra_components.0.area")
    seen: list[dict] = []
    # the declared stage's stage_end; the closing stage is tests/test_closing_stage.py's
    ref = rx.Refinement(structure, ins, history=False)
    if keep is not None:
        keep.append(ref)
    result = ref.fit(
        data, plan=rx.RefinementPlan(stages=[Stage("all", free)], closing_window_tol=None),
        two_theta_limits=two_theta_limits,
        events=seen.append if events else None, telemetry=False)

    def of(kind):
        return [e["data"] for e in seen if e["kind"] == kind]
    return data, result, of


def test_stage_end_rwp_counts_the_declared_peaks():
    """A declared ``PeakComponent`` is in the model a stage fitted (#441).

    The stage block summed ``background + bragg_component`` and never
    ``extra_peak_curve``, so every ``stage_end.rwp`` — the progress line and
    ``status.json``'s — was the Rwp of the model with the declared peaks
    deleted.  Before the fix this fit read ``stage_end.rwp`` 0.06075 against a
    ``fit_end.rwp`` of 0.04039 (macOS arm64); after it, the two agree to the bit.
    """
    _, result, of = _one_stage_fit(peak=True)
    [stage_end] = of("stage_end")
    [fit_end] = of("fit_end")
    assert stage_end["rwp"] == fit_end["rwp"] == result.statistics.rwp


# this fit's ``stage_end.rwp`` on ``54a049d2``, before the fix (macOS arm64);
# the compiled tier and the numpy path both gave these bits there
PRE_FIX_NO_PEAK_RWP = float.fromhex("0x1.49dc04b678889p-5")


@pytest.mark.parametrize("compiled_path", [False, True],
                         ids=["numpy", "compiled"])
def test_a_fit_without_peaks_keeps_its_stage_rwp_to_the_bit(compiled_path):
    """The fix adds a term only when a peak is declared (WP-1457).

    ``CompiledModel.evaluate`` keeps its no-peak arm's association on purpose,
    and so does the stage block, so a fit without peaks reads the stage Rwp it
    read before.  The bit-level bar is the one that holds on every platform:
    the stage Rwp equals ``fit_end``'s, which is ``evaluate``'s no-peak arm,
    ``background + bragg_component`` — the pre-fix sum.  The value measured
    before the fix is pinned beside it at 1e-12, which a change of association
    would still clear, so it guards the number rather than its last digit.
    Each kernel path is declared, never inherited (``tests/CLAUDE.md`` §
    Quoting numbers).
    """
    from rietx.model import compiled

    was = compiled.set_enabled(compiled_path)
    try:
        _, result, of = _one_stage_fit(peak=False)
    finally:
        compiled.set_enabled(was)
    [stage_end] = of("stage_end")
    [fit_end] = of("fit_end")
    assert stage_end["rwp"] == fit_end["rwp"] == result.statistics.rwp
    assert stage_end["rwp"] == pytest.approx(PRE_FIX_NO_PEAK_RWP, rel=1e-12)


def test_stage_result_carries_the_stage_end_termination():
    """``StageResult.termination`` is the token ``stage_end`` emits, which test
    ended the solve (WP-1334), and ``None`` on a record stored before it."""
    from rietx.schemas.results import StageResult

    _, result, of = _one_stage_fit(peak=True)
    [stage_end] = of("stage_end")
    assert stage_end["termination"]
    assert result.stages[0].termination == stage_end["termination"]
    old = result.stages[0].model_dump(mode="json")
    del old["termination"]
    assert StageResult.model_validate(old).termination is None


def test_stage_result_carries_the_stage_end_rwp_with_or_without_events():
    """``StageResult.rwp`` is the number ``stage_end`` emits, and it is
    written whether or not a caller asked for events (WP-1334): a caller
    keeping the best stage reads the object, never the log.  The empty state
    ``None`` is a document stored before the field, so an old record reads.
    """
    from rietx.schemas.results import StageResult

    _, result, of = _one_stage_fit(peak=True)
    [stage_end] = of("stage_end")
    assert result.stages[0].rwp == stage_end["rwp"]

    # the same fit with no stream: the field is still written, and equal
    kept: list = []
    data, quiet, _ = _one_stage_fit(peak=True, events=False, keep=kept)
    assert quiet.stages[0].rwp == stage_end["rwp"]

    # the incremental verb is the third writer
    seen: list[dict] = []
    again = kept[0].run_stage(data, Stage("again", ["phases.0.scale"]),
                              events=seen.append, telemetry=False)
    [again_end] = [e["data"] for e in seen if e["kind"] == "stage_end"]
    assert again.stages[-1].rwp == again_end["rwp"]

    old = result.stages[0].model_dump(mode="json")
    del old["rwp"]
    assert StageResult.model_validate(old).rwp is None


def test_fit_start_keeps_the_file_count_and_adds_the_fitted_count():
    """``fit_start.n_points`` stays the file's count, as it always was, and
    the fitted count rides beside it as ``n_fitted``, the one every
    ``stage_start`` carries (#441): a new key, where a changed meaning would
    have been an ``EVENT_SCHEMA_VERSION`` bump."""
    data, result, of = _one_stage_fit(peak=False, two_theta_limits=(5.0, 20.0))
    [fit_start] = of("fit_start")
    [stage_start] = of("stage_start")
    assert fit_start["n_points"] == len(data.two_theta)
    assert fit_start["n_fitted"] == stage_start["n_points"] \
        == result.statistics.n_points == len(result.two_theta)
    assert fit_start["n_fitted"] < fit_start["n_points"]
    assert "n_points_file" not in fit_start
