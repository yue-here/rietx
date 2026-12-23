"""WP-2391: a series, and a run with no view of its own, in a watching window.

The other process is a real one (``tests/test_gui_watching.py``).  The window
reads what a series leaves in its run's folder (``viz/series_files.py``), so
every claim is checked against the answer that process holds.
"""

from __future__ import annotations

import json
import time

import numpy as np
import pytest

import rietx as rx
from rietx import runs
from rietx.gui.session import GuiError
from rietx.schemas.sequential import SeriesResult
from rietx.viz import series_files
from tests.test_gui_watching import (  # noqa: F401 - fixtures
    Agent,
    _look,
    pattern_file,
    root,
    window,
)
from tests.test_refine_synthetic import perturbed_models

pytestmark = pytest.mark.xdist_group("gui-watching")

#: Four patterns off one file.
RAMP = ("rx.refine_sequential([data] * 4, p.refinement.structure, p.refinement.instrument,"
        " plan='mccusker_default', x=[300, 320, 340, 360], x_label='Temperature (K)', label='ramp',"
        " telemetry={where!r},"
        " events={events})")


@pytest.fixture
def agent(root, pattern_file):  # noqa: F811
    a = Agent()
    a.do(f"p = rx.Project.open({str(root)!r}, read_only=True);"
         f" data = rx.read_pattern({str(pattern_file)!r})")
    yield a
    a.end()


def test_a_series_is_drawn_as_it_runs_and_once_it_has_ended(agent, window, tmp_path):  # noqa: F811
    runs = tmp_path / "runs"
    runs.mkdir()
    session = window(runs)
    assert _look(session)["watch"]["waiting"]
    agent.start("s = " + RAMP.format(where=str(runs), events="held('fit_start')"))
    steps = agent.steps()
    next(steps), next(steps)  # the second pattern's fit begins
    run = _look(session)["watch"]["run"]
    assert (run["kind"], run["label"], run["state"], run["landed"]) == (
        "series", "ramp", "running", 1)
    assert session.project_doc()["record"]

    # the list, in its order, with each file, its axis value and where they came from
    listed = session.series()
    assert [(p["filename"], p["x"]) for p in listed["patterns"]] == [
        ("synth.xye", x) for x in (300.0, 320.0, 340.0, 360.0)]
    assert listed["settings"]["x_label"] == "Temperature (K)" and listed["running"]
    assert listed["source"].startswith("The order and the values of Temperature (K) came from ")

    # what has landed is fitted, and what has not is its counts alone
    landed = session.series_result()["result"]["entries"]
    assert len(landed) == 1
    assert session.series_pattern_curves(0).header["fit"]
    assert not session.series_pattern_curves(3).header["fit"]
    chart = session.series_map()
    assert chart.header["fitted"][0] and not chart.header["fitted"][3]
    assert len(chart.arrays["obs"]) == 4 * chart.header["n_cols"]

    assert agent.let_go() == "ok"
    frame = _look(session)
    assert frame["state"] == "idle" and frame["watch"]["run"]["landed"] == 4
    agent.do(f"open({str(tmp_path / 'answer')!r}, 'w').write(s.model_dump_json())")
    held = SeriesResult.model_validate_json((tmp_path / "answer").read_text(encoding="utf-8"))
    shown = session.series_result()["result"]
    assert [e["parameters"] for e in shown["entries"]] == [
        e["parameters"] for e in held.model_dump(mode="json")["entries"]]
    assert all(session.series_map().header["fitted"])
    for refused in (lambda: session.series_pattern_curves(4), lambda: session.series_history(0)):
        with pytest.raises(GuiError):
            refused()


def test_a_stopped_series_is_running_until_its_answer_is_written(
        agent, window, tmp_path):  # noqa: F811
    """The page reads the answer once, as the run ends: read before the series
    wrote it, a stopped series was called finished."""
    runs = tmp_path / "runs"
    runs.mkdir()
    session = window(runs)
    agent.start(RAMP.format(where=str(runs), events="held('fit_start', 'fit_end')"))
    steps = agent.steps()
    next(steps), next(steps), next(steps)  # one pattern has landed
    _look(session)
    assert session.cancel()["state"] == "cancelling"
    assert next(steps) == "fit_end"  # the stopped fit's, before the series' own
    frame = _look(session)
    assert (frame["state"], frame["watch"]["run"]["state"]) == ("cancelling", "running")
    assert agent.let_go() == "ok"
    frame = _look(session)
    assert (frame["state"], frame["watch"]["run"]["state"]) == ("idle", "cancelled")
    result = session.series_result()["result"]
    assert len(result["entries"]) == 1
    assert "SEQUENTIAL_CANCELLED" in {d["code"] for d in result["diagnostics"]}


def test_a_series_stopped_between_two_patterns_is_called_stopped(
        agent, window, tmp_path):  # noqa: F811
    """No fit is cancelled there, and the window reads the record's word alone."""
    runs = tmp_path / "runs"
    runs.mkdir()
    session = window(runs)
    agent.do("t = rx.CancelToken()")
    agent.do(RAMP.format(where=str(runs), events="lambda e: e['kind'] == 'fit_end' "
                         "and t.cancel(), cancel=t"))
    frame = _look(session)
    assert (frame["state"], frame["watch"]["run"]["state"]) == ("idle", "cancelled")
    assert frame["watch"]["run"]["landed"] == 1


def test_a_series_that_died_keeps_what_landed(agent, window, tmp_path):  # noqa: F811
    runs = tmp_path / "runs"
    runs.mkdir()
    session = window(runs)
    agent.start(RAMP.format(where=str(runs), events="lambda e: e['kind'] == 'fit_start' "
                            "and e['data'].get('series_index') == 2 and os._exit(1)"))
    agent.proc.wait()
    run = _look(session)["watch"]["run"]
    assert (run["state"], run["landed"]) == ("abandoned", 2)
    assert len(session.series_result()["result"]["entries"]) == 2
    assert session.series_map().header["fitted"] == [True, True, False, False]


def test_a_series_in_a_project_records_its_numbers_and_no_curves(root, agent, window):  # noqa: F811
    """The project's window keeps its model; the series adds its list and values."""
    live = root / "live"
    agent.do(RAMP.format(where=str(live), events=None))
    folder = next(f for f in live.iterdir() if (f / series_files.HEADER_FILE).exists())
    assert not list(folder.glob("*.bin"))
    session = window(root)
    assert _look(session)["watch"]["run"]["kind"] == "series"
    assert "record" not in session.project_doc()
    assert len(session.series_result()["result"]["entries"]) == 4
    with pytest.raises(GuiError, match="no curves"):
        session.series_map()


@pytest.mark.parametrize("kind", ["fit", "joint"])
def test_a_run_with_no_view_shows_its_title_its_state_and_its_last_curve(
        agent, window, tmp_path, kind):  # noqa: F811
    runs = tmp_path / "runs"
    runs.mkdir()
    agent.do("r = " + {
        "fit": "rx.Refinement(p.refinement.structure, p.refinement.instrument).fit("
               "data, plan='mccusker_default',",
        "joint": "rx.JointRefinement(p.refinement.structure, [p.refinement.instrument] * 2)"
                 ".fit([data, data], plan='mccusker_default',"}[kind] + f" label='one of a batch', telemetry={str(runs)!r})")
    session = window(runs)
    run = _look(session)["watch"]["run"]
    assert (run["kind"], run["label"], run["state"]) == ("fit", "one of a batch", "done")
    if kind == "joint":  # it records no curve, and the window says so
        assert run["drawn"] is None
        with pytest.raises(GuiError, match="no curve"):
            session.curve()
        return
    folder = next(runs.iterdir())
    snap = json.loads((folder / "snapshot.json").read_text(encoding="utf-8"))
    drawn = session.curve()
    assert run["drawn"]["stage"] == snap["stage"] == drawn.header["stage"]
    np.testing.assert_array_equal(drawn.arrays["y_calc"], snap["y_calc"])


def test_the_stage_counted_and_the_stage_drawn_are_each_named(root, window):  # noqa: F811
    """A run counts a stage as it starts, and its curve lands as it ends."""
    agent = Agent()
    try:
        agent.do(f"p = rx.Project.open({str(root)!r})")
        names = ["scale", "cell"]
        agent.do("from rietx.schemas.plan import PlanSpec, StageSpec;"
                 "plan = PlanSpec(stages=[StageSpec(name='scale', turn_on=['phases.*.scale']),"
                 " StageSpec(name='cell', turn_on=['phases.*.cell.*'])])")
        session = window(root)
        agent.start("p.fit(plan=plan, events=held('stage_start', 'stage_end'))")
        seen = []
        for kind in agent.steps():
            frame = _look(session)
            at, drawn = frame["run"]["stage_index"], frame["watch"]["drawn_stage"]
            seen.append((kind, at, drawn))
            if drawn:
                node = session.project.history.nodes[frame["head"]]
                assert node.action.name == names[drawn - 1]
        # the first stage is counted before it has a curve, the second while
        # the first one's is drawn
        assert seen == [("stage_start", 1, None), ("stage_end", 1, None),
                        ("stage_start", 2, 1), ("stage_end", 2, 1)]
        assert _look(session)["watch"]["drawn_stage"] == 2
    finally:
        agent.end()


def test_a_series_record_that_cannot_be_written_stops_no_series(
        tmp_path, pattern_file, monkeypatch):  # noqa: F811
    """The files are telemetry: none with it off, and a full disk ends them alone."""
    data = rx.read_pattern(pattern_file)
    structure, instrument = perturbed_models()
    fit = dict(patterns=[data] * 2, structure=structure, instrument=instrument,
               plan="mccusker_default")
    monkeypatch.setenv("RIETX_TELEMETRY", "1")
    monkeypatch.chdir(tmp_path)
    rx.refine_sequential(**fit, telemetry=False)
    assert not list(tmp_path.iterdir())

    def full(*args, **kwargs):
        raise OSError("No space left on device")

    monkeypatch.setattr(series_files, "_write_curves", full)
    with pytest.warns(RuntimeWarning, match="No space left"):
        series = rx.refine_sequential(**fit, telemetry=tmp_path / "runs")
    assert len(series) == 2
    (folder,) = (f for f in (tmp_path / "runs").iterdir() if f.is_dir())
    run = runs.read_run(folder)
    assert "No space left" in run.status.error and run.label


def test_a_series_files_are_sized_and_removed_with_their_run(
        tmp_path, pattern_file, monkeypatch):  # noqa: F811
    monkeypatch.setenv("RIETX_TELEMETRY", "1")
    data = rx.read_pattern(pattern_file)
    structure, instrument = perturbed_models()
    rx.refine_sequential([data] * 2, structure, instrument, telemetry=tmp_path,
        plan="mccusker_default")
    (folder,) = (f for f in tmp_path.iterdir() if f.is_dir())
    files = list(folder.iterdir())
    assert {"series.json", "series.jsonl", "series-0001.bin", "series_result.json"} <= {
        f.name for f in files}
    assert runs._dir_size(folder) == sum(f.stat().st_size for f in files)
    later = time.time() + 60 * 86400
    assert runs.prune(tmp_path, max_bytes=0, now=later) == [folder] and not folder.exists()


def test_two_threads_looking_at_once_each_read_a_line_once(
        tmp_path, pattern_file, monkeypatch):  # noqa: F811
    """A window's polling thread and a request thread look at one series at once.

    Unlocked, both added the same line to the offset, and every later look began
    mid-line: ``GET /api/series`` answered 500 until the window was restarted
    (found by watching a 140-pattern series, 2026-12-20).
    """
    import builtins
    import shutil
    import threading

    monkeypatch.setenv("RIETX_TELEMETRY", "1")
    data = rx.read_pattern(pattern_file)
    structure, instrument = perturbed_models()
    rx.refine_sequential([data] * 2, structure, instrument, telemetry=tmp_path / "runs",
        plan="mccusker_default")
    (done,) = (f for f in (tmp_path / "runs").iterdir() if f.is_dir())
    first, second = (done / series_files.ENTRIES_FILE).read_bytes().splitlines(keepends=True)
    folder = tmp_path / "watched"
    folder.mkdir()
    shutil.copy(done / series_files.HEADER_FILE, folder)
    lines = folder / series_files.ENTRIES_FILE
    lines.write_bytes(first)
    files = series_files.SeriesFiles(folder)

    together = threading.Barrier(2)

    def opening(path, mode):
        assert mode == "rb"  # the only open look() makes
        fh = builtins.open(path, "rb")
        try:  # hold each reader at the open until the other has opened too
            together.wait(timeout=0.5)
        except threading.BrokenBarrierError:
            pass  # the lock let only one in
        return fh

    monkeypatch.setattr(series_files, "open", opening, raising=False)
    looks = [threading.Thread(target=files.look) for _ in range(2)]
    for t in looks:
        t.start()
    for t in looks:
        t.join()
    monkeypatch.undo()
    with open(lines, "ab") as fh:
        fh.write(second)
    assert files.look() == 2
