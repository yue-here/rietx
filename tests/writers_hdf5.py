"""Writers for synthesized NeXus/HDF5 files (WP-1316).

None of the archive's real ``.nxs``/``.h5`` files may ship, so every HDF5
fixture is built here with h5py, and ``writers_xrd.py``'s first rule holds: the
NeXus structure is written **literally** — ``NX_class``, ``NXdata``,
``@signal``, ``@axes``, ``<signal>_errors`` — and nothing is imported from the
reader, so a writer cannot only confirm that the reader agrees with itself.
The names are the NeXus standard's own (``NXdata`` base class,
https://www.nexusformat.org).  The real files' facts (block shapes, the
discriminators) are in ``tests/data/README.md`` without the files.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np


def write_nexus(path: Path, axis, block, *, axis_name="two_theta",
                axis_units="degrees", errors=None, series=None,
                transpose=False, default=True, signal_units=None,
                title=None, sample=None) -> Path:
    """One NXentry holding one NXdata: ``block`` (1-D, or 2-D with one pattern
    per row) declared as the signal against ``axis``.

    ``series`` is ``(name, values, units)``, declared as the axis of the other
    dimension; ``transpose`` stores the block with one pattern per *column*, and
    the declaration follows it.
    """
    import h5py

    block = np.asarray(block, dtype=np.float64)
    with h5py.File(path, "w") as f:
        entry = f.create_group("entry")
        entry.attrs["NX_class"] = "NXentry"
        if title is not None:
            entry["title"] = title
        if sample is not None:
            s = entry.create_group("sample")
            s.attrs["NX_class"] = "NXsample"
            s["name"] = sample
        data = entry.create_group("data")
        data.attrs["NX_class"] = "NXdata"
        data.attrs["signal"] = "counts"
        stored = block.T if transpose else block
        data["counts"] = stored
        if signal_units is not None:
            data["counts"].attrs["units"] = signal_units
        data[axis_name] = np.asarray(axis, dtype=np.float64)
        if axis_units is not None:
            data[axis_name].attrs["units"] = axis_units
        if block.ndim == 1:
            axes = [axis_name]
        else:
            other = "." if series is None else series[0]
            axes = [axis_name, other] if transpose else [other, axis_name]
            if series is not None:
                name, values, units = series
                data[name] = np.asarray(values, dtype=np.float64)
                if units is not None:
                    data[name].attrs["units"] = units
        data.attrs["axes"] = axes
        if errors is not None:
            e = np.asarray(errors, dtype=np.float64)
            data["counts_errors"] = e.T if transpose else e
        if default:
            f.attrs["default"] = "entry"
            entry.attrs["default"] = "data"
    return path


def write_bare_hdf5(path: Path, axis, block, *, axis_name="tth",
                    group="entry1/data") -> Path:
    """Attribute-less HDF5: a 2-D block and its axis, nothing declaring either
    — the layout some beamlines write, which only the search tier reads."""
    import h5py

    with h5py.File(path, "w") as f:
        g = f.create_group(group)
        g["counts"] = np.asarray(block, dtype=np.float64)
        g[axis_name] = np.asarray(axis, dtype=np.float64)
        # bystanders a reel search must step past: a scalar, a short monotonic
        # vector that matches no dimension, and a string
        g["monitor"] = 1.0
        g["temperatures"] = np.linspace(290.0, 310.0, 3)
        g["note"] = "synthesized"
    return path


def write_weights_hdf5(path: Path, *, n=256, layers=3, seed=0) -> Path:
    """The machine-learning trap: square weight matrices and bias vectors, which
    a naive "2-D and big enough" test would take for a reel."""
    import h5py

    rng = np.random.default_rng(seed)
    with h5py.File(path, "w") as f:
        for i in range(layers):
            g = f.create_group(f"model/layer_{i}")
            g["kernel"] = rng.normal(size=(n, n))
            g["bias"] = rng.normal(size=n)
    return path


def reel(n_scans=4, n_points=300, *, start=10.0, step=0.05, counts=True,
         noise=True, seed=0):
    """A 2θ axis and an ``(n_scans, n_points)`` block of peaks on a background,
    whole numbers when ``counts``, else the same scaled to a rate.

    The counts are Poisson draws, as a measured scan's are, unless ``noise`` is
    off: a noise-free block of whole numbers is what the reader's Poisson
    self-check reports (``PATTERN_SUB_POISSON``)."""
    rng = np.random.default_rng(seed)
    tt = start + step * np.arange(n_points)
    rows = []
    for k in range(n_scans):
        centre = start + step * n_points * (0.3 + 0.1 * k)
        peak = 900.0 * np.exp(-0.5 * ((tt - centre) / 0.08) ** 2)
        expected = 120.0 + 7.0 * k + peak
        rows.append(rng.poisson(expected).astype(np.float64) if noise
                    else np.round(expected))
    block = np.array(rows)
    return tt, (block if counts else block / 3.7)


def write_legacy_nexus(path: Path, axis, block, *, axis_number=1,
                       series=None, series_number=2, extra=None) -> Path:
    """An NXdata group declared the pre-2014 way: ``@signal=1`` on the
    intensity dataset and ``@axis=N`` on each axis dataset, no ``@axes``
    anywhere (NeXus manual, "Rules for Storing Data Items", the
    dimension-number method, whose example numbers the fastest-varying
    dimension 1).

    ``series`` is ``(name, values, units)``, marked ``@axis=series_number``;
    ``extra`` is ``(name, values, axis, primary)``, a second scale sharing an
    axis number, ``primary`` written only when not ``None``."""
    import h5py

    with h5py.File(path, "w") as f:
        entry = f.create_group("entry")
        entry.attrs["NX_class"] = "NXentry"
        data = entry.create_group("data")
        data.attrs["NX_class"] = "NXdata"
        data["counts"] = np.asarray(block, dtype=np.float64)
        data["counts"].attrs["signal"] = 1
        data["two_theta"] = np.asarray(axis, dtype=np.float64)
        data["two_theta"].attrs["units"] = "degrees"
        data["two_theta"].attrs["axis"] = axis_number
        if series is not None:
            name, values, units = series
            data[name] = np.asarray(values, dtype=np.float64)
            data[name].attrs["units"] = units
            data[name].attrs["axis"] = series_number
        if extra is not None:
            name, values, number, primary = extra
            data[name] = np.asarray(values, dtype=np.float64)
            data[name].attrs["axis"] = number
            if primary is not None:
                data[name].attrs["primary"] = primary
    return path


def add_count_time(path: Path, values, *, units="s", nx_class="NXdetector",
                   group="entry/instrument/detector") -> Path:
    """Write a ``count_time`` field, "elapsed actual counting time" in the
    NeXus NXdetector and NXmonitor base classes, into a file
    :func:`write_nexus` made: a scalar, or one value per scan."""
    import h5py

    with h5py.File(path, "a") as f:
        g = f.require_group(group)
        g.attrs["NX_class"] = nx_class
        parent = f[group.rsplit("/", 1)[0]]
        if parent.name != "/entry" and "NX_class" not in parent.attrs:
            parent.attrs["NX_class"] = "NXinstrument"
        g["count_time"] = np.asarray(values, dtype=np.float64)
        if units is not None:
            g["count_time"].attrs["units"] = units
    return path


def add_monochromator(path: Path, wavelength, *, units="angstrom",
                      group="entry/instrument/monochromator") -> Path:
    """Write an NXmonochromator's ``wavelength`` field into a file
    :func:`write_nexus` made."""
    import h5py

    with h5py.File(path, "a") as f:
        g = f.require_group(group)
        g.attrs["NX_class"] = "NXmonochromator"
        g["wavelength"] = np.asarray(wavelength, dtype=np.float64)
        if units is not None:
            g["wavelength"].attrs["units"] = units
    return path


def write_raw_spallation(path: Path, kind: str, *, focused=None) -> Path:
    """A run as a spallation source records it, before any reduction.

    ``kind`` is ``"events"`` (an ``NXevent_data`` group per bank, the SNS
    layout), ``"histogram"`` (an ``NXdata`` of counts by period, spectrum and
    flight time, the ISIS layout) or ``"summed"`` (an event file whose
    ``NXdata`` holds each bank's counts summed over flight time, by pixel).
    ``focused`` adds one ``NXdata`` of ``(axis name, units, axis, counts)``.
    """
    import h5py

    def group(parent, name, nx_class):
        g = parent.create_group(name)
        g.attrs["NX_class"] = nx_class
        return g

    with h5py.File(path, "w") as f:
        entry = group(f, "entry", "NXentry")
        if kind == "histogram":
            bank = group(entry, "detector_1", "NXdata")
            bank["counts"] = np.ones((1, 6, 40), dtype=np.int32)
            bank["counts"].attrs["signal"] = 1
            bank["counts"].attrs["axes"] = "period_index,spectrum_index,time_of_flight"
            bank["time_of_flight"] = np.linspace(100.0, 20000.0, 41)
            bank["time_of_flight"].attrs["units"] = "microsecond"
        else:
            events = group(entry, "bank1_events", "NXevent_data")
            events["event_id"] = np.arange(50, dtype=np.int32)
            events["event_time_offset"] = np.linspace(200.0, 16000.0, 50)
            events["event_time_offset"].attrs["units"] = "microsecond"
            events["event_index"] = np.arange(0, 50, 5, dtype=np.int64)
        if kind == "summed":
            bank = group(entry, "bank1", "NXdata")
            bank["data_x_y"] = np.ones((8, 16), dtype=np.int32)
            bank["data_x_y"].attrs["signal"] = 1
            bank["data_x_y"].attrs["axes"] = "x_pixel_offset,y_pixel_offset"
            bank["x_pixel_offset"] = np.linspace(-0.2, 0.2, 8)
            bank["y_pixel_offset"] = np.linspace(-0.4, 0.4, 16)
        if focused is not None:
            name, units, axis, counts = focused
            bank = group(entry, "focused", "NXdata")
            bank.attrs["signal"] = "counts"
            bank.attrs["axes"] = [name]
            bank["counts"] = np.asarray(counts)
            bank["counts"].attrs["units"] = "counts"
            bank[name] = np.asarray(axis, dtype=np.float64)
            bank[name].attrs["units"] = units
    return path
