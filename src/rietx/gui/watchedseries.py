"""A series another process runs, in the shapes the Series workflow reads (WP-2391).

``rietx gui --watch`` draws it on the graphs an editing window has.  They read
the routes a :class:`~rietx.gui.session.GuiSession` answers from its own staged
files and its own runner.  Here the same answers are made from what the series
left in its run's folder (:mod:`rietx.viz.series_files`).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from ..runs import Run
from ..viz.packed import Packed
from ..viz.series_files import SeriesFiles
from . import series as series_mod


def setup(files: SeriesFiles, run: Run, *, running: bool) -> dict:
    """``GET /api/series``: the list in the order it runs, and its settings."""
    h = files.header
    members = [series_mod.SeriesMember(
        token=f"{run.run_id}:{i}", path=Path(p["filename"]), label=p["label"],
        filename=p["filename"] or p["label"], x=p["x"], reader=p["reader"], options={},
        n_points=p["n_points"], two_theta_range=tuple(p["two_theta_range"]),
        has_sigma=p["has_sigma"], sha256="") for i, p in enumerate(h["patterns"])]
    payload = series_mod.setup_payload(
        series_mod.SeriesSetup(members=members, carry=h["carry"],
                               direction=h["direction"], x_label=h["x_label"]),
        running=running, has_result=files.look() > 0, mode=h["mode"],
        plan_preset=None, n_stages=h["n_stages"])
    everywhere = [r for r in h["patterns"][0]["excluded_regions"]
                  if all(r in p["excluded_regions"] for p in h["patterns"])]
    payload["protocol"].update(limits=h["limits"], excluded_regions=everywhere)
    return {**payload, "refined": [], "held_unmatched": [], "first_fit": None,
            "agreement": None, "header_withheld": None, "changed_since_run": None,
            "saved_note": None, "source": source(files, run)}


def source(files: SeriesFiles, run: Run) -> str:
    """Where the order and the axis values came from, as far as the record says."""
    h = files.header
    command = (run.meta.command if run.meta else "") or ""
    script = Path(command.split(" ")[0]).name if command else ""
    by = f"the script {script}" if script.endswith(".py") else "the Python session"
    values = ("" if h["x_label"] == "index" else
              f" and the values of {h['x_label']}" if all(
                  p["x"] is not None for p in h["patterns"]) else "")
    return (f"The order{values} came from {by} that runs the series."
            + ("" if values else " It gave no axis values."))


def result(files: SeriesFiles, *, running: bool) -> dict | None:
    """``GET /api/series/result``, or ``None`` until a pattern has landed."""
    series = files.result()
    if series is None:
        return None
    h = files.header
    return {**series_mod.result_payload(
        series, series.backward, running=running,
        curves=[files.curves(e.index) is not None for e in series.entries],
        relative=frozenset(h["relative_paths"]), angles=frozenset(h["angle_paths"]),
        coordinates=[p["x"] for p in h["patterns"]]), "first_fit": False}


def curves(files: SeriesFiles, pattern: int) -> Packed | None:
    """``GET /api/series/curves``: one pattern, with its fit once it has landed."""
    packed = files.curves(pattern)
    if packed is None:
        return None
    p = files.header["patterns"][pattern]
    return Packed({**packed.header, "index": pattern, "label": p["label"], "x": p["x"],
                   "fitted": packed.header["fit"]}, packed.arrays)


def counts_map(files: SeriesFiles, *, running: bool) -> Packed | None:
    """``GET /api/series/map``, or ``None`` where the record keeps no curves.

    The record holds a long pattern's highest and lowest channels alone, so a
    row is read along the line through them, where the editing window averages
    every channel of a cell.
    """
    patterns = files.header["patterns"]
    drawn = [files.curves(i) for i in range(len(patterns))]
    if any(c is None for c in drawn):
        return None
    tts = [c.arrays["two_theta"] for c in drawn]
    grid = tts[0]
    if not all(np.array_equal(grid, tt) for tt in tts[1:]):
        grid = np.linspace(min(tt[0] for tt in tts), max(tt[-1] for tt in tts),
                           max(len(tt) for tt in tts) // 2)

    def along(tt, values):
        return np.interp(grid, tt, values, left=np.nan, right=np.nan)

    arrays = {"two_theta": grid, "obs": np.concatenate(
        [along(tt, c.arrays["y_obs"]) for tt, c in zip(tts, drawn)])}
    fitted = [bool(c.header["fit"]) for c in drawn]
    if any(fitted):
        arrays["diff"] = np.concatenate([
            along(tt[c.arrays["fitted"]], c.arrays["delta"]) if c.header["fit"]
            else np.full(len(grid), np.nan) for tt, c in zip(tts, drawn)])
    series = files.result()
    rwp = {e.index: e.statistics.rwp for e in (series.entries if series else [])
           if e.statistics is not None}
    return Packed({
        "n_rows": len(patterns), "n_cols": len(grid),
        "labels": [p["label"] for p in patterns], "x": [p["x"] for p in patterns],
        "axis": files.header["x_label"], "fitted": fitted,
        "rwp": [rwp.get(i) for i in range(len(patterns))],
        "channels": [p["n_points"] for p in patterns],
        "running": running, "pending": 0}, arrays)
