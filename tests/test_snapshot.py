"""WP-1402 — the numbers behind a stage's picture.

The snapshot replaced a self-contained plotly page written on the fit's own
thread. What has to hold is that it is the *same picture*: the curves are the
fit's curves, every emission line's ticks are there, and a cap that fired says
so. The payload's own size is measured in the WP's handover, not asserted here
— a byte count is a fact about plotly's bundle and this machine, not about the
code.
"""

import copy
import json
import sys
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.history.events import EventStream
from rietx.viz import snapshot as snap
from tests.test_refine_synthetic import perturbed_models, synthesize

OUT = Path(__file__).parent / "output"


@pytest.fixture(scope="module")
def synthetic_pattern():
    return synthesize()


class _Capture(EventStream):
    """A sink that keeps what a stage handed it, rather than writing a file.

    Subclasses ``EventStream`` for the reason ``LiveSession`` does: that is
    what ``events=`` accepts, and ``write_snapshot`` is found on it by the same
    duck typing the real sink is found by.

    The table is **copied**, because it is not the stage's: one table is reused
    and re-freed down the plan, so a deferred ``decode`` of an early stage's θ
    finds a table of the wrong width. A real sink writes inside the call and
    never meets this; a test that holds a stage for later does. 0.2 ms a stage.
    """

    def __init__(self):
        super().__init__()
        self.calls = []

    def write_snapshot(self, model, table, outcome, stage_name):
        self.calls.append((model, copy.deepcopy(table), outcome, stage_name))


@pytest.fixture(scope="module")
def last_stage(synthetic_pattern):
    """``(model, table, outcome, stage_name)`` from a real fit's last stage."""
    structure, ins = perturbed_models()
    cap = _Capture()
    rx.Refinement(structure, ins, history=False).fit(
        synthetic_pattern, events=cap, plan="mccusker_default")
    assert cap.calls, "no stage handed the sink a snapshot"
    return cap.calls[-1]


# ----------------------------------------------------------------------
# the curves are the fit's curves
# ----------------------------------------------------------------------
def test_the_snapshot_curves_are_the_fits_curves(last_stage):
    """Decimated and rounded, and equal to the model's own arrays there.

    The tolerance is the rounding's, not the model's: six significant figures
    is at worst 5e-6 relative. Anything looser would hide a curve built from
    the wrong θ.
    """
    model, table, outcome, name = last_stage
    payload = snap.build_snapshot(model, table, outcome, name)

    values = table.decode(outcome.theta)
    tt = np.asarray(model.tt, dtype=np.float64)
    y_calc = np.asarray(model.evaluate(values), dtype=np.float64)
    y_bkg = np.asarray(model.background(values), dtype=np.float64)
    sigma = np.asarray(model.sigma, dtype=np.float64)
    delta = (np.asarray(model.y_obs, dtype=np.float64) - y_calc) / sigma

    # the index set the payload kept, recovered from its own 2θ column
    drawn = np.asarray(payload["two_theta"], dtype=np.float64)
    idx = np.searchsorted(tt, drawn - 1e-9)
    assert np.allclose(tt[idx], drawn, atol=5e-6), "2θ is not the fit's grid"

    for field, truth in (("y_obs", np.asarray(model.y_obs, dtype=np.float64)),
                         ("y_calc", y_calc), ("y_bkg", y_bkg),
                         ("delta", delta)):
        got = np.asarray(payload[field], dtype=np.float64)
        assert np.allclose(got, truth[idx], rtol=1e-5, atol=1e-12), field

    assert payload["n_points"] == len(tt)
    assert payload["n_drawn"] == len(drawn) < payload["n_points"]


def test_delta_is_over_the_models_own_sigma(last_stage):
    """Δ/σ, with σ looked up rather than re-derived (WP-1029).

    A Poisson re-derivation from ``y_obs`` would agree on a synthetic pattern
    whose σ *is* the Poisson fallback, so the check is against the array the
    model stored, point by point.
    """
    model, table, outcome, name = last_stage
    payload = snap.build_snapshot(model, table, outcome, name)
    values = table.decode(outcome.theta)

    drawn = np.asarray(payload["two_theta"], dtype=np.float64)
    idx = np.searchsorted(np.asarray(model.tt, dtype=np.float64), drawn - 1e-9)
    expect = ((np.asarray(model.y_obs, dtype=np.float64)
               - np.asarray(model.evaluate(values), dtype=np.float64))
              / np.asarray(model.sigma, dtype=np.float64))[idx]
    assert np.allclose(np.asarray(payload["delta"], dtype=np.float64),
                       expect, rtol=1e-5, atol=1e-12)


def test_decimation_keeps_a_peak_top(last_stage):
    """The one authority on which points survive, exercised through here.

    Striding would drop peak tops, and a live view whose peaks are shorter
    than the fit's is a picture of a worse fit than the one that ran.
    """
    model, table, outcome, name = last_stage
    payload = snap.build_snapshot(model, table, outcome, name, max_points=200)
    y_obs = np.asarray(model.y_obs, dtype=np.float64)
    kept = np.asarray(payload["y_obs"], dtype=np.float64)
    assert kept.max() == pytest.approx(y_obs.max(), rel=1e-5)
    assert kept.min() == pytest.approx(y_obs.min(), rel=1e-5, abs=1e-9)


# ----------------------------------------------------------------------
# ticks
# ----------------------------------------------------------------------
def test_ticks_carry_every_emission_line(synthetic_pattern):
    """Not just the primary, or Layer 0 reads each Kα2 peak as an impurity."""
    structure, ins = perturbed_models()
    one_line = len(ins.source.lines)
    cap = _Capture()
    rx.Refinement(structure, ins, history=False).fit(
        synthetic_pattern, events=cap, plan="mccusker_default")
    model, table, outcome, name = cap.calls[-1]
    values = table.decode(outcome.theta)

    ticks = snap.stage_ticks(model, values)
    phase = ticks["phase 0"]
    primary = len(model.phases[0].reflections.two_theta(
        tuple(values[f"phases.0.cell.{k}"]
              for k in ("a", "b", "c", "alpha", "beta", "gamma")),
        model.line_wavelengths[0]))
    assert phase["n_total"] == primary * len(model.line_wavelengths)
    assert one_line == len(model.line_wavelengths)


def test_a_tick_cap_is_reported_not_silent(last_stage):
    """``n_total`` beside the list, the way ``MAX_CANDIDATE_TICKS`` does it.

    A cap with no count reads as coverage: a reader sees ten ticks and
    concludes the phase has ten reflections.
    """
    model, table, outcome, _name = last_stage
    values = table.decode(outcome.theta)
    uncapped = snap.stage_ticks(model, values)["phase 0"]
    capped = snap.stage_ticks(model, values, max_per_phase=5)["phase 0"]

    assert uncapped["n_total"] > 5, "fixture is too small to cap"
    assert len(capped["two_theta"]) <= 5
    assert capped["n_total"] == uncapped["n_total"]
    # thinned across the range, never truncated at some 2θ nobody chose
    assert capped["two_theta"][-1] == pytest.approx(
        uncapped["two_theta"][-1], abs=1e-5)


# ----------------------------------------------------------------------
# which reflection a tick is (WP-1438)
# ----------------------------------------------------------------------
def test_a_tick_carries_the_reflection_it_came_from(last_stage):
    """The pairing is by index, so what is asserted is that it survives the
    three places a *second* derivation of it would drift: the finite filter,
    the sort, and the cap.
    """
    model, table, outcome, _name = last_stage
    values = table.decode(outcome.theta)
    ticks = snap.stage_ticks(model, values)
    assert ticks, "no phases"
    for name, row in ticks.items():
        assert len(row["hkl"]) == len(row["two_theta"]), name
        assert all(len(h) == 3 for h in row["hkl"]), name
        assert all(isinstance(v, int) for h in row["hkl"] for v in h), name
        # 000 is not a reflection and `generate_reflections` drops it
        assert [0, 0, 0] not in row["hkl"], name
        # the positions stay sorted, and the indices rode that sort
        assert row["two_theta"] == sorted(row["two_theta"]), name


def test_the_same_reflection_is_named_at_each_emission_line():
    """A Kα2 tick is the same hkl imaged at a second wavelength, and the hover
    says so rather than leaving the reader to wonder what the second mark is.

    A Kα1/Kα2 instrument on purpose: the module's own fixture has one line,
    so on it this claim is trivially true and would not fail if the tiling
    were wrong.
    """
    from rietx.model.forward import compile_model
    from rietx.params.vector import ParameterTable

    structure, _ins = perturbed_models()
    ins = rx.Instrument.bragg_brentano(radiation="CuKa")
    assert len(ins.source.lines) == 2, "fixture is not a doublet"
    # compiled rather than fitted: `stage_ticks` takes a frozen model and its
    # values, and a fit would only be a slower way to reach the same pair
    model = compile_model(structure, ins, synthesize(), mode="rietveld")
    table = ParameterTable(structure, ins)
    values = table.decode(table.x0())

    row = snap.stage_ticks(model, values)["phase 0"]
    assert row["two_theta"], "no reflections in range"
    seen: dict[tuple, int] = {}
    for hkl in row["hkl"]:
        seen[tuple(hkl)] = seen.get(tuple(hkl), 0) + 1
    assert set(seen.values()) == {len(model.line_wavelengths)}, \
        sorted(seen.items())[:5]


def test_a_capped_row_thins_both_lists_together(last_stage):
    """A tick that survives the thinning keeps its own index, not its
    neighbour's.
    """
    model, table, outcome, _name = last_stage
    values = table.decode(outcome.theta)
    full = snap.stage_ticks(model, values)["phase 0"]
    thin = snap.stage_ticks(model, values, max_per_phase=7)["phase 0"]
    assert full["n_total"] > 7, "fixture is too small to cap"
    assert len(thin["hkl"]) == len(thin["two_theta"]) <= 7
    # a *set* of pairs and not a lookup by position: two reflections of
    # different hkl land at the same 2θ to every decimal the snapshot keeps
    # (measured here, (3 2 2) and (4 1 0) both at 23.70007), so position is
    # not a key. What the thinning must not do is invent a pairing.
    pairs = {(round(t, 4), tuple(h))
             for t, h in zip(full["two_theta"], full["hkl"])}
    for position, hkl in zip(thin["two_theta"], thin["hkl"]):
        assert (round(position, 4), tuple(hkl)) in pairs, (position, hkl)


def test_the_result_pairs_them_too_and_by_the_same_rule(synthetic_pattern):
    """`RefinementResult.tick_hkl` is the companion the GUI and `rietx
    compare` read; the snapshot is the watcher's.  Both are built where the
    positions are, because a second answer to *where* a tick goes is what
    this must not become.
    """
    structure, ins = perturbed_models()
    result = rx.Refinement(structure, ins, history=False).fit(
        synthetic_pattern, plan="mccusker_default")
    assert result.tick_hkl, "no indices on the result"
    assert set(result.tick_hkl) <= set(result.ticks)
    for name, positions in result.ticks.items():
        if name not in result.tick_hkl:
            continue          # the reserved declared-peaks key has no hkl
        assert len(result.tick_hkl[name]) == len(positions), name
        assert positions == sorted(positions), name
    # and it survives the JSON round trip every result is held to
    again = type(result).model_validate_json(result.model_dump_json())
    assert again.tick_hkl == result.tick_hkl


# ----------------------------------------------------------------------
# what the payload says about itself
# ----------------------------------------------------------------------
def test_weighted_reports_whether_sigma_was_measured(synthetic_pattern):
    """``weighted`` is the σ-measured fact, and it changes no number.

    The same pattern with and without its esd column: Δ/σ is what the fit
    minimised either way, so only the flag moves.
    """
    from rietx.schemas.pattern import PatternData

    with_sigma = PatternData(
        two_theta=list(synthetic_pattern.two_theta),
        intensity=list(synthetic_pattern.intensity),
        sigma=[float(s) for s in synthetic_pattern.sig()])
    assert synthetic_pattern.sigma is None

    seen = {}
    for label, data in (("fallback", synthetic_pattern), ("file", with_sigma)):
        structure, ins = perturbed_models()
        cap = _Capture()
        rx.Refinement(structure, ins, history=False).fit(data, events=cap, plan="mccusker_default")
        model, table, outcome, name = cap.calls[-1]
        seen[label] = snap.build_snapshot(model, table, outcome, name)

    assert seen["fallback"]["weighted"] is False
    assert seen["file"]["weighted"] is True
    assert np.allclose(np.asarray(seen["fallback"]["delta"], dtype=float),
                       np.asarray(seen["file"]["delta"], dtype=float),
                       rtol=1e-5, atol=1e-12)


def test_statistics_are_the_stages_own(last_stage):
    """Computed once here, so ``status.json`` cannot disagree with the plot."""
    from rietx.optimize.statistics import compute_statistics, count_free_parameters

    model, table, outcome, name = last_stage
    payload = snap.build_snapshot(model, table, outcome, name)
    values = table.decode(outcome.theta)
    stats = compute_statistics(
        model.y_obs, model.evaluate(values), model.sigma,
        n_free=count_free_parameters(model, table),
        y_background=model.background(values))

    assert payload["statistics"]["rwp"] == pytest.approx(stats.rwp)
    assert payload["statistics"]["gof"] == pytest.approx(stats.gof)
    assert payload["statistics"]["n_free"] == stats.n_free_parameters
    assert payload["schema"] == snap.SCHEMA_VERSION


def test_a_tick_row_is_named_after_its_phase(last_stage):
    """The live page's legend read ``hkl: phase 0`` where the GUI names it."""
    model, table, outcome, name = last_stage
    assert list(snap.build_snapshot(model, table, outcome, name)["ticks"]) == ["LaB6"]
    values = table.decode(outcome.theta)
    assert list(snap.stage_ticks(model, values, names=[""])) == ["phase 0"]
    # one row a phase, where two share a name
    assert list(snap.stage_ticks(model, values, names=["a", "a"])) == ["a (phase 0)"]


class _Built(EventStream):
    """A sink that builds each stage's payload inside the call, as the real
    sinks do, and keeps it beside the stage's name and model."""

    def __init__(self):
        super().__init__()
        self.payloads = []

    def write_snapshot(self, model, table, outcome, stage_name):
        self.payloads.append((stage_name, model, len(table.free_paths),
                              snap.build_snapshot(model, table, outcome,
                                                  stage_name)))


def test_a_pawley_snapshot_counts_the_intensity_block():
    """The live view's GoF, χ² and P are the stage node's on a Pawley fit too
    (WP-2354). The intensity block is no table path, so a P read off
    ``table.free_paths`` alone put the view's χ² under the node's: 1.97
    against 2.04 on the fluorapatite tutorial's last stage."""
    from tests.test_pawley import _overlapped_lab6, _save, _synth_overlapped

    pattern, _, _ = _synth_overlapped()
    s, ins = _overlapped_lab6(a=4.160, w=1e-2)  # perturbed start
    ref = rx.Refinement(s, ins)
    sink = _Built()
    result = ref.fit(pattern, mode="pawley", events=sink, plan="mccusker_default")
    _save(result, "snapshot_pawley")
    # paired by order, never by name: a plan may run two stages of one name
    nodes = [n for n in ref.history.nodes.values() if n.action.kind == "stage"]
    assert sink.payloads and len(sink.payloads) == len(nodes)
    assert any(model.pawley.n > 0 for _, model, _, _ in sink.payloads)
    for (name, model, n_table, payload), node in zip(sink.payloads, nodes,
                                                     strict=True):
        assert node.action.name == name
        got, want = payload["statistics"], node.metrics.statistics
        assert got["n_free"] == want.n_free_parameters == n_table + model.pawley.n
        assert got["gof"] == pytest.approx(want.gof, rel=1e-12)
        assert got["chi2"] == pytest.approx(want.chi2, rel=1e-12)
        assert got["rwp"] == pytest.approx(want.rwp, rel=1e-12)


def test_every_statistic_takes_p_from_the_one_count():
    """The class behind the Pawley snapshot: a call taking P whose argument
    reads ``free_paths`` counts the table alone, and drops the Pawley block.
    ``count_free_parameters`` is the single-pattern count; the joint fit's
    pooled count adds its blocks by ``_joint_aux_counts``, the joint vector's
    own layout. It reads each call's own arguments, so a P counted into a
    variable on an earlier line is out of its reach."""
    import ast

    takers = {"compute_statistics", "residual_is_noise", "durbin_watson_q"}
    root = Path(rx.__file__).parent
    found = []
    for path in sorted(root.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for call in ast.walk(tree):
            if not isinstance(call, ast.Call):
                continue
            func = call.func
            name = getattr(func, "id", None) or getattr(func, "attr", None)
            if name not in takers:
                continue
            args = [*call.args, *(k.value for k in call.keywords)]
            names = {getattr(n, "attr", None) or getattr(n, "id", None)
                     for a in args for n in ast.walk(a)}
            if "free_paths" in names and "_joint_aux_counts" not in names:
                found.append(f"{path.relative_to(root)}:{call.lineno}")
    assert not found, f"P counted from the table alone at {found}"


def test_a_non_finite_point_is_null_and_the_file_still_parses(tmp_path,
                                                              last_stage):
    """``json.dumps`` writes a bare ``NaN`` and ``JSON.parse`` refuses it.

    One such point would cost a viewer the whole curve, so they go out as
    ``null`` — which is also the right picture of a point with no value.
    """
    model, table, outcome, name = last_stage
    payload = snap.build_snapshot(model, table, outcome, name)
    payload["y_obs"] = snap._json_list(
        np.array([1.0, np.nan, np.inf, -np.inf, 2.0]))
    text = json.dumps(payload)
    assert "NaN" not in text and "Infinity" not in text
    assert json.loads(text)["y_obs"] == [1.0, None, None, None, 2.0]


def test_the_write_is_atomic_and_leaves_no_temporary(tmp_path, last_stage):
    model, table, outcome, name = last_stage
    returned = snap.write_snapshot(tmp_path, model, table, outcome, name)
    written = json.loads(
        (tmp_path / snap.SNAPSHOT_FILE).read_text(encoding="utf-8"))

    assert not list(tmp_path.glob("*.tmp"))
    assert written["stage"] == name
    # the payload comes back so a second file is written from it rather than
    # from a second computation
    assert returned["statistics"] == written["statistics"]


def test_building_a_snapshot_needs_no_plotly(tmp_path, last_stage, monkeypatch):
    """Recording a run must work on an install with no plotting library."""
    model, table, outcome, name = last_stage
    monkeypatch.setitem(sys.modules, "plotly", None)
    monkeypatch.setitem(sys.modules, "plotly.graph_objects", None)
    snap.write_snapshot(tmp_path, model, table, outcome, name)
    assert (tmp_path / snap.SNAPSHOT_FILE).is_file()

# ----------------------------------------------------------------------
# what the picture looks like
# ----------------------------------------------------------------------
def test_the_drawn_curves_are_worth_looking_at(last_stage):
    """Draw what the viewer draws, over what the fit computed.

    An assertion says the kept points equal the model's *at those indices*,
    which is true of any index set including a bad one. What it cannot say is
    whether the picture still looks like the fit — a decimation that clipped
    peak tops passes every test above and is obvious here in a second. Rwp
    hides locally-bad fits, and a decimated plot hides nothing but itself.
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    model, table, outcome, name = last_stage
    payload = snap.build_snapshot(model, table, outcome, name)
    # a hard decimation too, so the comparison has something to show
    thin = snap.build_snapshot(model, table, outcome, name, max_points=300)

    values = table.decode(outcome.theta)
    tt = np.asarray(model.tt, dtype=np.float64)
    y_obs = np.asarray(model.y_obs, dtype=np.float64)
    y_calc = np.asarray(model.evaluate(values), dtype=np.float64)

    OUT.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(3, 1, figsize=(11, 8), sharex=True,
                             height_ratios=[3, 3, 2])
    for ax, drawn, label in ((axes[0], payload, f"drawn: {payload['n_drawn']}"),
                             (axes[1], thin, f"drawn: {thin['n_drawn']}")):
        ax.plot(tt, y_obs, lw=0.6, color="0.75",
                label=f"obs, all {len(tt)} points")
        ax.plot(drawn["two_theta"], drawn["y_obs"], lw=0.8, color="#1f77b4",
                label=label)
        ax.plot(tt, y_calc, lw=0.8, color="#ff7f0e", label="calc")
        ax.legend(fontsize=8, frameon=False)
        ax.set_ylabel("intensity")
    axes[2].plot(payload["two_theta"], payload["delta"], lw=0.6,
                 color="0.45")
    axes[2].axhline(0, lw=0.5, color="0.7")
    axes[2].set_ylabel("Δ/σ")
    axes[2].set_xlabel("2θ (°)")
    axes[0].set_title(f"WP-1402 snapshot — stage {name!r}, "
                      f"Rwp {payload['statistics']['rwp']:.4f}")
    fig.tight_layout()
    fig.savefig(OUT / "wp1402_snapshot_curves.png", dpi=110)
    plt.close(fig)

    assert (OUT / "wp1402_snapshot_curves.png").is_file()
    # the peak top survives even the hard decimation, which is the property
    # the picture is there to make visible
    assert max(thin["y_obs"]) == pytest.approx(y_obs.max(), rel=1e-5)

# ----------------------------------------------------------------------
# who gets handed the picture
# ----------------------------------------------------------------------
def test_the_sink_set_is_declared_and_deduped():
    """``_snapshot_sinks`` names its candidates instead of finding them.

    Identity, not equality: ``as_event_stream`` returns an ``EventStream``
    unchanged, so the stream and the caller's object are routinely one object,
    and a set built by equality would write one file twice.
    """
    from rietx.refine import _snapshot_sinks

    one, two = _Capture(), _Capture()
    assert _snapshot_sinks(one, one) == [one]
    assert _snapshot_sinks(one, two) == [one, two]
    assert _snapshot_sinks(None, EventStream()) == []


def test_run_stage_refreshes_the_picture(tmp_path, synthetic_pattern):
    """The defect: only ``_run_plan`` had a call site.

    A caller driving one stage at a time — ``report/apply.py``'s recipes, the
    GUI's stage verb — got the event stream and no plot at all.
    """
    from rietx.strategy.staged import Stage
    from rietx.viz.live import LiveSession

    structure, ins = perturbed_models()
    live = tmp_path / "live"
    ref = rx.Refinement(structure, ins, history=False)
    ref.run_stage(synthetic_pattern,
                  Stage(name="scale", turn_on=["phases.*.scale"]),
                  events=LiveSession(live))

    written = json.loads((live / "snapshot.json").read_text(encoding="utf-8"))
    assert written["stage"] == "scale"
    assert written["n_drawn"] > 0


def test_a_decorated_stream_still_gets_the_picture(tmp_path,
                                                   synthetic_pattern):
    """A regression guard, not a defect this WP fixed.

    ``progress=`` decorates the stream, and it survived the old call site
    because ``_attach_progress`` mutates in place and hands the same object
    back. WP-1403's recorder will be a *different* object, and that is the
    case the old ``hasattr(stream, ...)`` would have failed silently —
    covered by the declaration test above, since nothing here can build it
    yet.
    """
    from rietx.viz.live import LiveSession

    structure, ins = perturbed_models()
    live = tmp_path / "live"
    lines = tmp_path / "progress.txt"
    rx.Refinement(structure, ins, history=False).fit(
        synthetic_pattern, events=LiveSession(live), progress=str(lines), plan="mccusker_default")

    assert (live / "snapshot.json").is_file()
    assert lines.read_text(encoding="utf-8").strip(), "progress wrote nothing"
