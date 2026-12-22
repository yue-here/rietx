"""What a series leaves in its run's folder for a viewer (WP-2391).

A series is one run, and the run's record kept only the last stage's curve and
each fit's Rwp.  A window in another process could say "pattern 12 of 40" and
draw nothing of the eleven before it.  These files hold the rest.  They are
additions to a folder whose layout carries no version, and every older reader
passes them by.

- ``series.json``, as the series starts: every pattern's label, file, place and
  axis value, the direction, and the protocol.
- ``series.jsonl``, a line per pattern as it lands: its
  :class:`~rietx.schemas.sequential.SeriesEntry`, values and esds included.
- ``series-0003.bin``, that pattern as the GUI's charts read it
  (:func:`~rietx.viz.packed.curve_arrays`), at :data:`SERIES_POINTS` channels:
  its counts as the series starts, so a list can be looked through before it has
  run, and its fit with them once it lands.  None is written for a run inside a
  project, whose saved series keeps no curves either (ruled 2026-12-16, WP-2376,
  and for this record 2026-12-20, WP-2391).
- ``series_result.json``, as the series ends: the whole
  :class:`~rietx.schemas.sequential.SeriesResult`, the comparisons between
  patterns included.

The writers are called through :class:`~rietx.runs.RunRecorder`, so a full disk
stops the record and never the fit.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

from ..schemas.sequential import SeriesEntry, SeriesResult
from .packed import Packed, curve_arrays, unpack
from .snapshot import MAX_POINTS

if TYPE_CHECKING:
    from ..schemas.pattern import PatternData
    from ..schemas.results import RefinementResult

HEADER_FILE = "series.json"
ENTRIES_FILE = "series.jsonl"
RESULT_FILE = "series_result.json"

#: The channels kept of a pattern: the budget of the snapshot every stage writes.
SERIES_POINTS = MAX_POINTS


def curve_file(index: int) -> str:
    return f"series-{index:04d}.bin"


def write_header(folder: Path, *, patterns: "list[PatternData]", labels: list[str],
                 xs: list[float | None], x_label: str, direction: str, mode: str,
                 n_stages: int, carry: list[str], limits, relative: frozenset[str],
                 angles: frozenset[str], phase_names: list[str],
                 atom_labels: list[list[str]], curves: bool) -> None:
    from ..project import fitted_mask

    rows = []
    for i, d in enumerate(patterns):
        axis = d.x()
        if curves:
            _write_curves(folder, i, None, d, axis, fitted_mask(d, limits))
        rows.append({
            "label": labels[i], "x": xs[i],
            "filename": str(d.metadata.get("source_file", "") or ""),
            "reader": str(d.metadata.get("format", "") or ""),
            "n_points": len(axis), "two_theta_range": [float(axis[0]), float(axis[-1])],
            "has_sigma": d.sigma is not None,
            "excluded_regions": [list(map(float, r)) for r in d.excluded_regions]})
    header = {"patterns": rows, "x_label": x_label,
              "direction": direction, "mode": mode, "n_stages": n_stages,
              "carry": list(carry), "limits": list(limits) if limits else None,
              "relative_paths": sorted(relative), "angle_paths": sorted(angles),
              "phase_names": phase_names, "atom_labels": atom_labels, "curves": curves}
    _whole(folder / HEADER_FILE, json.dumps(header).encode())


def _whole(path: Path, body: bytes) -> None:
    """Write beside and rename, since a window reads these as they are written."""
    from ..runs import _replace

    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(body)
    _replace(tmp, path)


def _write_curves(folder: Path, index: int, result: "RefinementResult | None",
                  data: "PatternData", axis: np.ndarray, kept: np.ndarray) -> None:
    packed = curve_arrays(axis, data.y(), kept, result,
                          weighted=data.sigma is not None, ceiling=SERIES_POINTS)
    _whole(folder / curve_file(index), packed.to_bytes())


def write_member(folder: Path, index: int, entry: SeriesEntry,
                 result: "RefinementResult", data: "PatternData", *,
                 phase_names: list[str], atom_labels: list[list[str]],
                 curves: bool) -> None:
    """The curve before the line, so a line that reads has its curve."""
    if curves:
        # the fit has this moment kept these channels: read off it, since the
        # mask's own sums cost a third of this call on a synchrotron pattern
        axis = data.x()
        kept = np.zeros(len(axis), dtype=bool)
        kept[np.searchsorted(axis, result.x())] = True
        _write_curves(folder, index, result, data, axis, kept)
    line = json.dumps({"phase_names": phase_names, "atom_labels": atom_labels,
                       "entry": entry.model_dump(mode="json")})
    with open(folder / ENTRIES_FILE, "a", encoding="utf-8", newline="\n") as fh:
        fh.write(line + "\n")


def write_result(folder: Path, series: SeriesResult) -> None:
    _whole(folder / RESULT_FILE, series.model_dump_json().encode())


class SeriesFiles:
    """One series' files, read again as they grow.

    A window's polling thread and its request threads read one of these at
    once, so :meth:`look` holds a lock.  Unlocked, two looks both added the same
    bytes to the offset, and every later look began mid-line and raised.
    """

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.header: dict[str, Any] = json.loads(
            (folder / HEADER_FILE).read_text(encoding="utf-8"))
        self._entries: dict[int, SeriesEntry] = {}
        self._names: dict[str, list] = {k: self.header[k]
                                        for k in ("phase_names", "atom_labels")}
        self._read_to = 0
        self._whole: SeriesResult | None = None
        self._curves: dict[int, Packed] = {}
        self._looking = threading.Lock()

    def look(self) -> int:
        """Read the lines added since the last look; how many patterns have landed."""
        with self._looking:
            return self._look()

    def _look(self) -> int:
        try:
            with open(self.folder / ENTRIES_FILE, "rb") as fh:
                fh.seek(self._read_to)
                added = fh.read()
        except OSError:
            return len(self._entries)
        whole = added[:added.rfind(b"\n") + 1]  # a line still being written waits
        for line in whole.splitlines():
            row = json.loads(line)
            entry = SeriesEntry.model_validate(row["entry"])
            self._entries[entry.index] = entry
            self._names = {k: row[k] for k in self._names}
        self._read_to += len(whole)
        return len(self._entries)

    def result(self) -> SeriesResult | None:
        """The series' own answer once it has ended, and its entries until then.

        Until then the comparisons between patterns are absent: the series
        measures them at its end, and a viewer computes none of its own.
        """
        if self._whole is not None:
            return self._whole
        try:
            text = (self.folder / RESULT_FILE).read_text(encoding="utf-8")
        except OSError:
            self.look()
            if not self._entries:
                return None
            h = self.header
            return SeriesResult(
                mode=h["mode"], x_label=h["x_label"], direction=h["direction"],
                entries=[self._entries[k] for k in sorted(self._entries)],
                relative_paths=h["relative_paths"], angle_paths=h["angle_paths"],
                **self._names)
        self._whole = SeriesResult.model_validate_json(text)
        return self._whole

    def curves(self, index: int) -> Packed | None:
        """Pattern ``index``, with its fit once it has landed."""
        kept = self._curves.get(index)
        if kept is None:
            try:
                kept = unpack((self.folder / curve_file(index)).read_bytes())
            except (OSError, ValueError):
                return None
            if kept.header["fit"]:      # written once more only before its fit
                self._curves[index] = kept
        return kept


def files_of(folder: Path) -> SeriesFiles | None:
    """The series recorded in a run's folder, or ``None`` where none is."""
    try:
        return SeriesFiles(folder)
    except (OSError, ValueError, KeyError):
        return None
