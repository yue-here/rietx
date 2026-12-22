"""The NeXus/HDF5 reel reader behind the ``hdf5`` extra (WP-1316).

Every file here is synthesized (``tests/writers_hdf5.py``): no archive
``.nxs``/``.h5`` may ship.  The acceptance bar, row by row: with h5py absent the
build imports, refuses the format by name and reports it unavailable; with it,
the declared-``@axes`` file reads silently, the bare-HDF5 file reads with
``PATTERN_X_AXIS_ASSUMED``, a Q axis raises naming Q, and a 256×256 matrix is
refused.
"""

from __future__ import annotations

import sys

import numpy as np
import pytest

import rietx as rx
from rietx._about import DIST_NAME, HDF5_EXTRA
from rietx.io.formats.base import ScanNotChosen
from rietx.io.formats.hdf5 import SUB_POISSON_MIN_POINTS
from rietx.io.readers import identify_format, list_scans
from tests.writers_hdf5 import (
    add_count_time,
    add_monochromator,
    reel,
    write_bare_hdf5,
    write_legacy_nexus,
    write_nexus,
    write_weights_hdf5,
)

h5py = pytest.importorskip("h5py")


def _read(path, **options):
    found = []
    return rx.read_pattern(path, diagnostics=found, **options), found


# ------------------------------------------------------------ without h5py
def test_without_h5py_the_file_is_recognised_and_refused_by_name(tmp_path,
                                                                 monkeypatch):
    tt, block = reel()
    path = write_nexus(tmp_path / "reel.nxs", tt, block)
    monkeypatch.setitem(sys.modules, "h5py", None)        # how an import is blocked

    assert identify_format(path).name == "hdf5"           # magic, not h5py
    with pytest.raises(ValueError) as refusal:
        rx.read_pattern(path)
    message = str(refusal.value)
    assert "reel.nxs" in message
    assert f"pip install '{DIST_NAME}[{HDF5_EXTRA}]'" in message
    with pytest.raises(ValueError, match="reel.nxs"):
        list_scans(path)

    entry = {r.name: r for r in rx.capabilities().reader_formats}["hdf5"]
    assert entry.available is False and entry.requires == "h5py"


def test_with_h5py_capabilities_reports_the_format_available():
    entry = {r.name: r for r in rx.capabilities().reader_formats}["hdf5"]
    assert entry.available is True
    assert "scan" in entry.options
    # every format the base install reads says so, and needs nothing
    assert all(r.available and r.requires is None
               for r in rx.capabilities().reader_formats if r.name != "hdf5")


# ------------------------------------------------------- the declared tier
def test_a_declared_reel_reads_silently_and_scan_selects_a_row(tmp_path):
    tt, block = reel(n_scans=4)
    path = write_nexus(tmp_path / "reel.nxs", tt, block, title="ramp",
                       sample="specimen A")

    pat, found = _read(path, scan=2)
    assert found == []
    assert pat.two_theta == pytest.approx(list(tt))
    assert pat.intensity == list(block[2])
    assert pat.sigma is None                    # whole numbers: Poisson fallback
    meta = pat.metadata
    assert meta["format"] == "hdf5" and meta["scan"] == "2"
    assert meta["scan_count"] == "4"
    assert meta["scan_axis"] == "two_theta [degrees]"
    assert meta["title"] == "ramp" and meta["sample"] == "specimen A"


def test_no_scan_named_on_a_reel_is_refused_and_lists_the_scans(tmp_path):
    """DESIGN-RULES Rule 1: a reel holds several patterns and the file cannot
    say which is wanted, so nothing is read and each scan is named."""
    tt, block = reel(n_scans=3)
    path = write_nexus(tmp_path / "reel.nxs", tt, block)
    with pytest.raises(ScanNotChosen, match=r"reel\.nxs holds 3 scans") as exc:
        _read(path)
    assert len(exc.value.scans) == 3
    pat, found = _read(path, scan=0)
    assert pat.intensity == list(block[0]) and found == []


def test_a_scan_past_the_reel_is_refused_naming_the_file(tmp_path):
    tt, block = reel(n_scans=3)
    path = write_nexus(tmp_path / "reel.nxs", tt, block)
    with pytest.raises(ValueError, match=r"reel\.nxs holds 3 scan") as r:
        rx.read_pattern(path, scan=3)
    assert "numbered 0 to 2" in str(r.value)        # the last scan, not past it


def test_the_declaration_sets_the_orientation_not_the_shape(tmp_path):
    """Stored one pattern per *column*, declared that way: the reader follows
    the declaration."""
    tt, block = reel(n_scans=5)
    path = write_nexus(tmp_path / "cols.nxs", tt, block, transpose=True)
    pat, _ = _read(path, scan=4)
    assert pat.intensity == list(block[4])
    assert [s.label.split()[0] for s in list_scans(path)][:1] == [
        "/entry/data/counts[:,"]


def test_a_single_1d_pattern_is_one_scan(tmp_path):
    tt, block = reel(n_scans=1)
    pat, found = _read(write_nexus(tmp_path / "one.nxs", tt, block[0]))
    assert found == [] and pat.intensity == list(block[0])
    assert pat.metadata["scan_count"] == "1"


def test_the_errors_dataset_is_the_sigma(tmp_path):
    tt, block = reel(n_scans=2, counts=False)
    errors = np.full_like(block, 3.25) + np.arange(block.shape[1]) * 0.01
    pat, found = _read(write_nexus(tmp_path / "e.nxs", tt, block, errors=errors),
                       scan=1)
    assert found == []
    assert pat.sigma == pytest.approx(list(errors[1]))


def test_a_scaled_block_without_errors_withholds_sigma_and_says_so(tmp_path):
    tt, block = reel(n_scans=2, counts=False)
    pat, found = _read(write_nexus(tmp_path / "rate.nxs", tt, block,
                                   signal_units="counts/s"), scan=0)
    assert pat.sigma is None
    assert [d.code for d in found] == ["PATTERN_INTENSITY_SCALED"]
    assert "counts/s" in found[0].message
    assert pat.metadata["intensity_unit"] == "counts/s"


def test_a_declared_temperature_series_labels_each_scan(tmp_path):
    tt, block = reel(n_scans=3)
    path = write_nexus(tmp_path / "vt.nxs", tt, block,
                       series=("temperature", [300.0, 350.0, 400.0], "K"))
    scans = list_scans(path)
    assert [s.temperature_k for s in scans] == [300.0, 350.0, 400.0]
    assert scans[1].label.startswith("temperature = 350 K")
    assert scans[0].n_points == len(tt)
    assert scans[0].two_theta_range == pytest.approx((tt[0], tt[-1]))
    pat, _ = _read(path, scan=2)
    assert pat.metadata["temperature_k"] == "400.0"


def test_a_series_that_is_not_a_kelvin_temperature_labels_but_is_not_one(tmp_path):
    tt, block = reel(n_scans=2)
    path = write_nexus(tmp_path / "t.nxs", tt, block,
                       series=("time", [0.0, 60.0], "s"))
    scans = list_scans(path)
    assert scans[1].label.startswith("time = 60 s")
    assert all(s.temperature_k is None for s in scans)


def test_an_unrecognised_declared_axis_reads_as_2theta_and_says_so(tmp_path):
    tt, block = reel(n_scans=1)
    pat, found = _read(write_nexus(tmp_path / "x.nxs", tt, block[0],
                                   axis_name="x", axis_units=None))
    assert [d.code for d in found] == ["PATTERN_X_AXIS_ASSUMED"]
    assert pat.intensity == list(block[0])


@pytest.mark.parametrize("name,units", [("Q", "1/angstrom"), ("x", "1/angstrom"),
                                        ("q", None)])
def test_a_declared_q_axis_is_refused_naming_q(name, units, tmp_path):
    q = np.linspace(0.5, 8.0, 300)
    _, block = reel(n_scans=2)
    path = write_nexus(tmp_path / "q.nxs", q, block, axis_name=name,
                       axis_units=units)
    with pytest.raises(ValueError, match="momentum transfer Q") as refusal:
        rx.read_pattern(path)
    assert "q.nxs" in str(refusal.value)


@pytest.mark.parametrize("name,what", [("omega", "rocking curve"),
                                       ("phi", "pole figure"),
                                       ("d_spacing", "d-spacing")])
def test_other_declared_axes_are_refused_naming_what_they_are(name, what,
                                                              tmp_path):
    x = np.linspace(10.0, 40.0, 300)
    _, block = reel(n_scans=1)
    path = write_nexus(tmp_path / "o.nxs", x, block[0], axis_name=name)
    with pytest.raises(ValueError, match=what):
        rx.read_pattern(path)


def test_an_axis_whose_length_contradicts_its_dimension_is_refused(tmp_path):
    tt, block = reel(n_scans=2)
    path = write_nexus(tmp_path / "bad.nxs", tt[:-1], block)
    with pytest.raises(ValueError, match="contradicts itself") as refusal:
        rx.read_pattern(path)
    assert "bad.nxs" in str(refusal.value)


def test_two_nxdata_groups_are_chosen_by_default_or_refused(tmp_path):
    tt, block = reel(n_scans=2)
    for default in (True, False):
        path = write_nexus(tmp_path / f"two_{default}.nxs", tt, block,
                           default=default)
        with h5py.File(path, "a") as f:
            g = f["entry"].create_group("other")
            g.attrs["NX_class"] = "NXdata"
            g.attrs["signal"] = "y"
            g.attrs["axes"] = ["tth"]
            g["y"] = block[1] * 2
            g["tth"] = tt
        if default:
            pat, _ = _read(path, scan=1)
            assert pat.intensity == list(block[1])
        else:
            with pytest.raises(ValueError, match="names none of them"):
                rx.read_pattern(path)


def test_a_temperature_is_never_taken_for_the_abscissa(tmp_path):
    """Declared on the other dimension with an unrecognised x name, it is still
    the series; declared alone, the group states no abscissa (review, WP-1316)."""
    tt, block = reel(n_scans=3)
    path = write_nexus(tmp_path / "vt.nxs", tt, block, axis_name="x",
                       axis_units=None,
                       series=("temperature", [10.0, 50.0, 100.0], "K"))
    pat, found = _read(path, scan=1)
    assert pat.intensity == list(block[1])
    assert [d.code for d in found] == ["PATTERN_X_AXIS_ASSUMED"]
    with h5py.File(path, "a") as f:
        f["entry/data"].attrs["axes"] = ["temperature", "."]
    with pytest.raises(ValueError, match="a temperature"):
        rx.read_pattern(path)


def test_two_unknown_axes_or_one_on_the_first_dimension_are_refused(tmp_path):
    """Which dimension holds the patterns is not the reader's to guess (the
    generality review, WP-1316)."""
    tt, block = reel(n_scans=3)
    path = write_nexus(tmp_path / "u.nxs", tt, block, axis_name="x",
                       axis_units=None, series=("time", [0.0, 60.0, 120.0], "s"))
    with h5py.File(path, "a") as f:
        f["entry/data/time"].attrs["units"] = "frame"
    with pytest.raises(ValueError, match="not the reader's to choose"):
        rx.read_pattern(path)
    with h5py.File(path, "a") as f:
        f["entry/data"].attrs["axes"] = ["time", "."]
    with pytest.raises(ValueError, match="not the reader's to choose"):
        rx.read_pattern(path)


def test_a_2theta_axis_in_radians_is_refused_not_read_as_degrees(tmp_path):
    tt, block = reel(n_scans=1)
    path = write_nexus(tmp_path / "rad.nxs", np.radians(tt), block[0],
                       axis_units="rad")
    with pytest.raises(ValueError, match="radians"):
        rx.read_pattern(path)


@pytest.mark.parametrize("name,refused", [("2th_deg", False), ("q_nm^-1", True),
                                          ("q_A^-1", True)])
def test_a_unit_suffixed_axis_name_is_classified(name, refused, tmp_path):
    """pyFAI writes the unit into the axis name."""
    tt, block = reel(n_scans=1)
    path = write_nexus(tmp_path / "s.nxs", tt, block[0], axis_name=name,
                       axis_units=None)
    if refused:
        with pytest.raises(ValueError, match="momentum transfer Q"):
            rx.read_pattern(path)
    else:
        pat, found = _read(path)
        assert found == [] and pat.intensity == list(block[0])


# ---------------------------------------------------------- the search tier
def test_a_bare_reel_reads_with_the_axis_assumed(tmp_path):
    tt, block = reel(n_scans=3)
    path = write_bare_hdf5(tmp_path / "bare.h5", tt, block)
    pat, found = _read(path, scan=1)
    assert [d.code for d in found] == ["PATTERN_X_AXIS_ASSUMED"]
    assert "inference" in found[0].message
    assert pat.intensity == list(block[1])
    assert len(list_scans(path)) == 3


def test_a_bare_block_stored_by_column_is_oriented_by_the_axis_length(tmp_path):
    tt, block = reel(n_scans=4)
    pat, _ = _read(write_bare_hdf5(tmp_path / "t.h5", tt, block.T), scan=3)
    assert pat.intensity == list(block[3])


def test_a_bare_q_axis_is_refused_by_name_and_by_span(tmp_path):
    _, block = reel(n_scans=2)
    q = np.linspace(0.5, 8.0, block.shape[1])
    with pytest.raises(ValueError, match="momentum transfer Q"):
        rx.read_pattern(write_bare_hdf5(tmp_path / "q.h5", q, block,
                                        axis_name="q"))
    narrow = np.linspace(0.5, 3.0, block.shape[1])     # Q, or a narrow 2θ window
    with pytest.raises(ValueError, match="cannot say which"):
        rx.read_pattern(write_bare_hdf5(tmp_path / "s.h5", narrow, block,
                                        axis_name="x"))


def test_a_bare_axis_narrower_than_a_2theta_scan_is_refused(tmp_path):
    """The span test is a width, hi − lo: 10–12° is too narrow for a powder
    scan and fits a Q axis, so it is refused as either, whatever its sum."""
    _, block = reel(n_scans=2)
    narrow = np.linspace(10.0, 12.0, block.shape[1])
    with pytest.raises(ValueError, match="cannot say which"):
        rx.read_pattern(write_bare_hdf5(tmp_path / "w.h5", narrow, block,
                                        axis_name="x"))


def test_a_short_line_too_narrow_for_q_is_not_taken_for_an_axis(tmp_path):
    """A 1-D line of 0.6–1.2 matching the scan dimension spans under 1 Å⁻¹, so
    it is no Q axis, and the 2θ axis is the one way to read the block."""
    tt, block = reel(n_scans=4)
    path = write_bare_hdf5(tmp_path / "aux.h5", tt, block, axis_name="x")
    with h5py.File(path, "a") as f:
        f["entry1/data/aux"] = np.linspace(0.6, 1.2, block.shape[0])
    pat, found = _read(path, scan=2)
    assert [d.code for d in found] == ["PATTERN_X_AXIS_ASSUMED"]
    assert pat.intensity == list(block[2])


def test_a_file_of_weight_matrices_is_refused(tmp_path):
    """The machine-learning trap: 256×256 blocks with 256-long vectors beside
    them, none monotonic, so no axis and no reel."""
    path = write_weights_hdf5(tmp_path / "model.h5")
    assert identify_format(path).name == "hdf5"
    with pytest.raises(ValueError, match="nothing in it reads as a reel") as r:
        rx.read_pattern(path)
    assert "model.h5" in str(r.value)


def test_a_square_block_matching_its_axis_both_ways_is_refused(tmp_path):
    tt = np.linspace(10.0, 60.0, 50)
    block = np.ones((50, 50))
    with pytest.raises(ValueError, match="2 ways to read it"):
        rx.read_pattern(write_bare_hdf5(tmp_path / "sq.h5", tt, block))


def test_a_detector_frame_stack_is_not_a_reel(tmp_path):
    with h5py.File(tmp_path / "frames.nxs", "w") as f:
        g = f.create_group("entry/data")
        g.attrs["NX_class"] = "NXdata"
        g.attrs["signal"] = "data"
        g["data"] = np.ones((3, 16, 16))
    with pytest.raises(ValueError, match="frames.nxs holds no NXdata group"):
        rx.read_pattern(tmp_path / "frames.nxs")


def test_garbage_after_the_signature_is_refused_naming_the_file(tmp_path):
    path = tmp_path / "junk.h5"
    path.write_bytes(b"\x89HDF\r\n\x1a\n" + bytes(range(256)) * 4)
    assert identify_format(path).name == "hdf5"
    with pytest.raises(ValueError, match="junk.h5"):
        rx.read_pattern(path)


# --------------------------------------------- review fix-ups (PR #1607)
def _short_axes_reel(path, block, axis, *, legacy=False, indices=None):
    """A 2-D signal whose ``@axes`` names one axis only."""
    with h5py.File(path, "w") as f:
        d = f.create_group("entry/data")
        d.attrs["NX_class"] = "NXdata"
        d["I"] = block
        d["two_theta"] = axis
        if legacy:
            d["I"].attrs["signal"] = 1
            d["I"].attrs["axes"] = "two_theta"
        else:
            d.attrs["signal"] = "I"
            d.attrs["axes"] = "two_theta"
        if indices is not None:
            d.attrs["two_theta_indices"] = indices
    return path


@pytest.mark.parametrize("legacy", [False, True])
def test_a_2d_signal_whose_axes_name_one_axis_is_refused(legacy, tmp_path):
    """Square, the position fallback put the 2θ axis on dimension 0 and read a
    column for a scan with nothing said; the length check cannot see it."""
    tt, block = reel(n_scans=300, n_points=300)
    path = _short_axes_reel(tmp_path / "short.nxs", block, tt, legacy=legacy)
    with pytest.raises(ValueError, match="names 1 axis for its 2-D signal") as r:
        rx.read_pattern(path, scan=5)
    assert "'two_theta_indices' is not given" in str(r.value)
    assert "short.nxs" in str(r.value)


def test_a_short_axes_list_with_its_indices_reads(tmp_path):
    """The positive arm: ``@<axis>_indices`` states the dimension."""
    tt, block = reel(n_scans=300, n_points=300)
    path = _short_axes_reel(tmp_path / "ok.nxs", block, tt, indices=1)
    pat, found = _read(path, scan=5)
    assert found == [] and pat.intensity == list(block[5])


@pytest.mark.parametrize("name,units", [("temperature", None), ("ramp", "degC")])
def test_the_search_never_takes_a_temperature_for_the_abscissa(name, units,
                                                               tmp_path):
    """A °C ramp spans what a 2θ scan can; by name or by unit it is a series."""
    _, block = reel(n_scans=20)
    path = tmp_path / "vt.h5"
    with h5py.File(path, "w") as f:
        f["entry/I"] = block
        f[f"entry/{name}"] = np.linspace(25.0, 120.0, 20)
        if units is not None:
            f[f"entry/{name}"].attrs["units"] = units
    with pytest.raises(ValueError, match="nothing in it reads as a reel"):
        rx.read_pattern(path)
    tt, _ = reel(n_scans=20)
    with h5py.File(path, "a") as f:                     # the positive arm
        f["entry/tth"] = tt
    pat, found = _read(path, scan=3)
    assert [d.code for d in found] == ["PATTERN_X_AXIS_ASSUMED"]
    assert pat.intensity == list(block[3])
    assert pat.metadata["scan_axis"] == "tth"


def _two_nxdata_entry(path, tt, block, *, entry_default):
    with h5py.File(path, "w") as f:
        e = f.create_group("entry")
        e.attrs["NX_class"] = "NXentry"
        if entry_default:
            e.attrs["default"] = "data"
        for g, axis, x in (("data", "two_theta", tt),
                           ("data_q", "q", np.linspace(1.0, 5.0, tt.size))):
            d = e.create_group(g)
            d.attrs["NX_class"] = "NXdata"
            d.attrs["signal"] = "I"
            d.attrs["axes"] = [".", axis]
            d["I"] = block
            d[axis] = x
    return path


def test_default_on_the_entry_alone_chooses_the_group(tmp_path):
    tt, block = reel(n_scans=4)
    pat, _ = _read(_two_nxdata_entry(tmp_path / "e.nxs", tt, block,
                                     entry_default=True), scan=2)
    assert pat.intensity == list(block[2])
    assert pat.metadata["scan_axis"] == "two_theta"
    with pytest.raises(ValueError, match="names none of them with @default"):
        rx.read_pattern(_two_nxdata_entry(tmp_path / "n.nxs", tt, block,
                                          entry_default=False))


def test_several_entries_each_holding_a_pattern_are_refused(tmp_path):
    """The root's @default names the entry to show, not that the others are
    not data, so reading entry1 alone is a silent selection."""
    tt, block = reel(n_scans=2)
    path = tmp_path / "multi.nxs"
    with h5py.File(path, "w") as f:
        f.attrs["default"] = "entry1"
        for k in (1, 2):
            e = f.create_group(f"entry{k}")
            e.attrs["NX_class"] = "NXentry"
            e.attrs["default"] = "data"
            d = e.create_group("data")
            d.attrs["NX_class"] = "NXdata"
            d.attrs["signal"] = "I"
            d.attrs["axes"] = ["two_theta"]
            d["I"] = block[k - 1]
            d["two_theta"] = tt
    with pytest.raises(ValueError, match="2 NXentry groups") as r:
        rx.read_pattern(path)
    assert "/entry1" in str(r.value) and "/entry2" in str(r.value)
    with pytest.raises(ValueError, match="2 NXentry groups"):
        list_scans(path)
    with h5py.File(path, "a") as f:                     # the positive arm
        del f["entry2/data"]
    pat, found = _read(path)
    assert found == [] and pat.intensity == list(block[0])


@pytest.mark.parametrize("units", ["Angstrom", "Å", "nm"])
def test_an_axis_in_a_length_unit_is_refused_as_a_d_spacing(units, tmp_path):
    _, block = reel(n_scans=1)
    path = write_nexus(tmp_path / "d.nxs", np.linspace(0.8, 6.0, 300), block[0],
                       axis_name="x", axis_units=units)
    with pytest.raises(ValueError, match="d-spacing"):
        rx.read_pattern(path)


@pytest.mark.parametrize("name,refused", [("two_theta_rad", True),
                                          ("polar_angle_rad", True),
                                          ("two_theta_deg", False)])
def test_a_unit_suffix_after_a_multi_word_name_is_read(name, refused, tmp_path):
    """The suffix split tries every ``_``, not only the first."""
    tt, block = reel(n_scans=1)
    x = np.radians(tt) if refused else tt
    path = write_nexus(tmp_path / "s.nxs", x, block[0], axis_name=name,
                       axis_units=None)
    if refused:
        with pytest.raises(ValueError, match="radians"):
            rx.read_pattern(path)
    else:
        pat, found = _read(path)
        assert found == [] and pat.intensity == list(block[0])


# ------------------------------------------------- Yue's review of #1607
@pytest.mark.parametrize("value", [np.inf, -np.inf, np.nan])
def test_a_non_finite_axis_indices_attribute_is_a_refusal_naming_the_file(value,
                                                                          tmp_path):
    """``int()`` of an infinite ``@<axis>_indices`` raises ``OverflowError``
    (``ArithmeticError``) and of NaN a ``ValueError``; a parser's exception is
    never the reader's refusal (``io/CLAUDE.md`` § Refusals)."""
    tt, block = reel(n_scans=2)
    path = write_nexus(tmp_path / "inf.nxs", tt, block)
    with h5py.File(path, "a") as f:
        f["entry/data"].attrs["two_theta_indices"] = np.array([value])
    with pytest.raises(ValueError, match=r"inf\.nxs") as refusal:
        rx.read_pattern(path)
    assert type(refusal.value) is ValueError


@pytest.mark.parametrize("error", [AttributeError, NotImplementedError,
                                   OverflowError])
def test_every_exception_a_parser_can_raise_leaves_as_a_value_error(error,
                                                                    tmp_path,
                                                                    monkeypatch):
    from rietx.io.formats import hdf5

    tt, block = reel(n_scans=1)
    path = write_nexus(tmp_path / "x.nxs", tt, block[0])

    def broken(*args, **kwargs):
        raise error("the parser's own words")

    monkeypatch.setattr(hdf5, "_reel", broken)
    with pytest.raises(ValueError, match=r"x\.nxs could not be read as HDF5") as r:
        rx.read_pattern(path)
    assert type(r.value) is ValueError


def test_a_declared_flight_time_axis_is_refused_by_name(tmp_path):
    """The reader's choice, written in ``io/CLAUDE.md``'s ``hdf5`` row: a bank
    fit needs an intensity basis no NXdata field states."""
    tt, block = reel(n_scans=1)
    path = write_nexus(tmp_path / "t.nxs", np.linspace(1000.0, 20000.0, len(tt)),
                       block[0], axis_name="tof", axis_units="us")
    with pytest.raises(ValueError, match="neutron flight time"):
        rx.read_pattern(path)


def test_a_found_span_that_fits_both_2theta_and_q_is_read_and_names_q(tmp_path):
    """One reading kept and the other named (Rule 1): a span of 5-25 is a scan
    of 2θ or a Q axis in Å⁻¹, read as 2θ with the warning saying so; a span only
    Q can have is still refused (``test_a_bare_q_axis_...``)."""
    _, block = reel(n_scans=2)
    axis = np.linspace(5.0, 25.0, block.shape[1])
    pat, found = _read(write_bare_hdf5(tmp_path / "both.h5", axis, block,
                                       axis_name="x"), scan=0)
    assert [d.code for d in found] == ["PATTERN_X_AXIS_ASSUMED"]
    assert "momentum transfer Q" in found[0].message
    assert "read as 2θ" in found[0].message
    assert pat.two_theta[0] == pytest.approx(5.0)
    # a span only 2θ can have names no Q
    wide = np.linspace(10.0, 80.0, block.shape[1])
    _, found = _read(write_bare_hdf5(tmp_path / "wide.h5", wide, block,
                                     axis_name="x"), scan=0)
    assert [d.code for d in found] == ["PATTERN_X_AXIS_ASSUMED"]
    assert "momentum transfer" not in found[0].message


# ------------------------------------------------- the Poisson self-check
def test_a_noise_free_block_of_whole_numbers_is_read_and_reported(tmp_path):
    """Issue #1618 item 1: whole numbers are read as counts, and a block with
    no counting noise in it says so.  A report, never a refusal: the pattern
    and its Poisson σ come back as the counts rule gives them."""
    tt, block = reel(n_scans=2, noise=False)
    pat, found = _read(write_nexus(tmp_path / "sim.nxs", tt, block), scan=1)
    assert pat.intensity == list(block[1]) and pat.sigma is None
    assert [d.code for d in found] == ["PATTERN_SUB_POISSON"]
    note = found[0]
    assert note.level == "warning" and note.where == ["sigma"]
    assert note.value == pytest.approx(0.0)
    assert "sim.nxs scan 1" in note.message
    assert "errors dataset" in note.suggestion
    # the prototype's form, the adjacent difference's spread against
    # √(2·mean), reads this block as noisier than counts: its peak flanks
    # dominate, which is why the check takes the DER_SNR median instead
    y = block[1]
    assert np.sqrt(np.sum(np.diff(y) ** 2) / np.sum(y[1:] + y[:-1])) > 1.0


@pytest.mark.parametrize("mean", [0.05, 0.5, 2.0, 30.0, 1e4])
def test_poisson_counts_at_any_level_read_silently(mean, tmp_path):
    """The null: measured counts sit at a noise ratio near 1, from an
    almost empty scan to a strong one, so none of them is reported."""
    rng = np.random.default_rng(7)
    # an almost empty scan needs more points for the check to speak at all:
    # a stencil of three zero counts is no evidence and is left out
    n = SUB_POISSON_MIN_POINTS + 4 if mean >= 2.0 else 1200
    tt = np.linspace(10.0, 80.0, n)
    expected = mean * (1.0 + 5.0 * np.exp(-0.5 * ((tt - 40.0) / 0.2) ** 2))
    block = rng.poisson(expected, size=(50, n)).astype(np.float64)
    # the null is tested only where the check runs, so most scans must reach it
    stencil = 4.0 * block[:, 2:-2] + block[:, :-4] + block[:, 4:]
    assert np.mean((stencil > 0).sum(axis=1) >= SUB_POISSON_MIN_POINTS) > 0.8
    path = write_nexus(tmp_path / "counts.nxs", tt, block)
    for scan in range(len(block)):
        _, found = _read(path, scan=scan)
        assert found == [], (scan, [d.message for d in found])


def test_a_block_with_esds_or_a_rate_is_not_checked(tmp_path):
    """The check asks whether the Poisson σ fits, so it runs only where that σ
    is applied: a declared errors dataset is the σ, and a rate's is withheld."""
    tt, block = reel(n_scans=1, noise=False)
    _, found = _read(write_nexus(tmp_path / "esd.nxs", tt, block[0],
                                 errors=np.sqrt(block[0])))
    assert found == []
    _, found = _read(write_nexus(tmp_path / "rate.nxs", tt, block[0] / 3.7))
    assert [d.code for d in found] == ["PATTERN_INTENSITY_SCALED"]


def test_an_errors_dataset_with_no_positive_entry_is_checked(tmp_path):
    """An errors dataset of zeros states no weight, so read_pattern drops it
    and the Poisson σ applies: the self-check runs as it does with none."""
    tt, block = reel(n_scans=1, noise=False)
    pat, found = _read(write_nexus(tmp_path / "zero.nxs", tt, block[0],
                                   errors=np.zeros_like(block[0])))
    assert pat.sigma is None
    assert sorted(d.code for d in found) == ["PATTERN_SIGMA_NONPOSITIVE",
                                             "PATTERN_SUB_POISSON"]


def test_a_scan_too_short_to_judge_is_not_checked(tmp_path):
    tt, block = reel(n_scans=1, n_points=SUB_POISSON_MIN_POINTS + 3,
                     noise=False)
    _, found = _read(write_nexus(tmp_path / "short.nxs", tt, block[0]))
    assert found == []
    tt, block = reel(n_scans=1, n_points=SUB_POISSON_MIN_POINTS + 4,
                     noise=False)
    _, found = _read(write_nexus(tmp_path / "enough.nxs", tt, block[0]))
    assert [d.code for d in found] == ["PATTERN_SUB_POISSON"]


@pytest.mark.parametrize("name", [
    "srm1976a_corundum_xpert.xy",          # lab X-ray, PANalytical
    "rigaku_zno_counts.rasx",              # lab X-ray, Rigaku
    "gsas2_d1b_ba6co6.xye",                # neutrons, D1B: the lowest, 0.46
    "gsas2_llb3t2_prsrmno_10K.gda",        # neutrons, LLB
])
def test_measured_whole_count_patterns_stay_under_the_threshold(name):
    """The threshold against real counts: whole-count patterns from other
    readers, put through the same check, never report.  The two neutron
    patterns read 0.46 and 0.57, below raw counts' 1, which is why the
    threshold sits at a quarter and not a half."""
    from pathlib import Path

    from rietx.io.formats import hdf5

    pat = rx.read_pattern(Path(__file__).parent / "data" / name, diagnostics=[])
    assert pat.sigma is None
    found = []
    hdf5._sub_poisson(np.asarray(pat.intensity), path=Path(name), index=0,
                      diagnostics=found)
    assert found == []


# ---------------------------------------- the legacy @axis attribute (#1618)
@pytest.mark.parametrize("tt_number,series_number", [(1, 2), (2, 1)])
def test_a_legacy_axis_declaration_reads_whichever_way_it_counts(
        tt_number, series_number, tmp_path):
    """``@axis=N`` marks the axes; the manual counts N from the
    fastest-varying dimension and other writers from the first, and on a
    reel whose dimensions differ in length both read the same file."""
    tt, block = reel(n_scans=3)
    path = write_legacy_nexus(tmp_path / "old.nxs", tt, block,
                              axis_number=tt_number,
                              series=("temperature", [300.0, 350.0, 400.0], "K"),
                              series_number=series_number)
    pat, found = _read(path, scan=1)
    assert found == []                              # a declaration: silent
    assert pat.intensity == list(block[1])
    assert pat.metadata["scan_axis"] == "two_theta [degrees]"
    assert pat.metadata["temperature_k"] == "350.0"
    assert [s.temperature_k for s in list_scans(path)] == [300.0, 350.0, 400.0]


def test_a_legacy_axis_on_a_1d_signal_reads(tmp_path):
    tt, block = reel(n_scans=1)
    pat, found = _read(write_legacy_nexus(tmp_path / "one.nxs", tt, block[0]))
    assert found == [] and pat.intensity == list(block[0])


def test_a_legacy_axis_on_a_square_reel_is_refused(tmp_path):
    """Square, the two ways of counting N put 2θ on different dimensions,
    and nothing in the file says which the writer meant."""
    tt, block = reel(n_scans=300, n_points=300)
    path = write_legacy_nexus(tmp_path / "sq.nxs", tt, block)
    with pytest.raises(ValueError, match="square signal") as r:
        rx.read_pattern(path, scan=0)
    assert "sq.nxs" in str(r.value) and "@axes" in str(r.value)
    assert "(300, 300)" in str(r.value) and "slowest-varying" in str(r.value)


def test_a_square_reel_with_axes_beside_the_legacy_attribute_reads(tmp_path):
    """The refusal is only for a file with no ``@axes``: where the group
    declares one, it settles the order and the legacy marks are not read."""
    h5py = pytest.importorskip("h5py")
    tt, block = reel(n_scans=300, n_points=300)
    path = write_legacy_nexus(tmp_path / "both.nxs", tt, block)
    with h5py.File(path, "r+") as f:
        marked = []
        f.visititems(lambda name, obj: marked.append(name)
                     if "axis" in obj.attrs else None)
        (axis,) = marked
        f[axis].parent.attrs["axes"] = [".", axis.rsplit("/", 1)[-1]]
    pat = rx.read_pattern(path, scan=1)
    assert pat.intensity == list(block[1])


def test_two_scales_on_one_legacy_axis_need_primary(tmp_path):
    tt, block = reel(n_scans=1)
    path = write_legacy_nexus(tmp_path / "two.nxs", tt, block[0],
                              extra=("channel", np.arange(tt.size), 1, None))
    with pytest.raises(ValueError, match="not exactly one of them carries "
                                         "@primary=1"):
        rx.read_pattern(path)
    with h5py.File(path, "a") as f:                     # the positive arm
        f["entry/data/two_theta"].attrs["primary"] = 1
        f["entry/data/channel"].attrs["primary"] = 2
    pat, found = _read(path)
    assert found == [] and pat.metadata["scan_axis"] == "two_theta [degrees]"


def test_a_legacy_axis_whose_length_fits_no_dimension_is_refused(tmp_path):
    tt, block = reel(n_scans=1)
    path = write_legacy_nexus(tmp_path / "bad.nxs", tt[:-5], block[0])
    with pytest.raises(ValueError, match="no dimension of the signal"):
        rx.read_pattern(path)


# ------------------------------------------- a rate's counting time (#1618)
def _rate_reel(tmp_path, name="rate.nxs"):
    tt, counts = reel(n_scans=2)
    return tt, counts, write_nexus(tmp_path / name, tt, counts / 3.7,
                                   signal_units="counts/s")


@pytest.mark.parametrize("value,units", [(3.7, "s"), (3700.0, "ms"),
                                         (3.7, "seconds"),
                                         (3.7e6, "\u00b5s")])
def test_a_rate_with_its_stated_counting_time_gets_sigma(value, units,
                                                         tmp_path):
    """σ of a rate is √(c)/t for the count c = y·t, the time read from an
    NXdetector's count_time with its unit."""
    _, counts, path = _rate_reel(tmp_path)
    add_count_time(path, value, units=units)
    pat, found = _read(path, scan=1)
    assert found == []
    assert pat.sigma == pytest.approx(list(np.sqrt(counts[1]) / 3.7))


def test_a_counting_time_per_scan_is_read_for_its_scan(tmp_path):
    tt, counts = reel(n_scans=2)
    rates = counts / np.array([[2.0], [5.0]])
    path = write_nexus(tmp_path / "two.nxs", tt, rates)
    add_count_time(path, [2.0, 5.0], nx_class="NXmonitor",
                   group="entry/monitor")
    for scan, t in ((0, 2.0), (1, 5.0)):
        pat, found = _read(path, scan=scan)
        assert found == []
        assert pat.sigma == pytest.approx(list(np.sqrt(counts[scan]) / t))


@pytest.mark.parametrize("units,why", [
    (None, "states no unit of time"),
    ("degrees", "states no unit of time"),
])
def test_a_counting_time_with_no_time_unit_is_not_used(units, why, tmp_path):
    _, _, path = _rate_reel(tmp_path)
    add_count_time(path, 3.7, units=units)
    pat, found = _read(path, scan=0)
    assert pat.sigma is None
    assert [d.code for d in found] == ["PATTERN_INTENSITY_SCALED"]
    assert why in found[0].message


def test_counting_times_that_disagree_are_not_chosen_between(tmp_path):
    _, _, path = _rate_reel(tmp_path)
    add_count_time(path, 3.7)
    add_count_time(path, 7.4, nx_class="NXmonitor", group="entry/monitor")
    pat, found = _read(path, scan=0)
    assert pat.sigma is None
    assert "disagree" in found[0].message
    assert "/entry/monitor/count_time = 7.4 s" in found[0].message


def test_a_counting_time_the_rates_contradict_is_not_used(tmp_path):
    """The arithmetic measures the stated time: 2 s does not make these
    rates whole numbers, so σ is withheld and the message says so."""
    _, _, path = _rate_reel(tmp_path)
    add_count_time(path, 2.0)
    pat, found = _read(path, scan=0)
    assert pat.sigma is None
    assert "a counting time of 2 s per point does not make them whole" \
        in found[0].message


def test_a_rate_with_no_counting_time_says_what_the_file_lacks(tmp_path):
    _, _, path = _rate_reel(tmp_path)
    _, found = _read(path, scan=0)
    assert "NXmonitor or NXdetector count_time" in found[0].message


def test_an_axis_in_microseconds_is_refused_as_a_flight_time(tmp_path):
    """The micro sign normalised away once, so "µs" read as "s" and the
    axis as an unclassified 2θ."""
    tt, block = reel(n_scans=1)
    for units in ("µs", "μs"):
        path = write_nexus(tmp_path / "t.nxs", tt, block[0], axis_name="x",
                           axis_units=units)
        with pytest.raises(ValueError, match="flight time"):
            rx.read_pattern(path)


# ------------------------------------------------- the wavelength (#1618)
@pytest.mark.parametrize("units", ["angstrom", "Å", "Angstroms"])
def test_a_monochromator_wavelength_in_angstrom_is_recorded(units, tmp_path):
    tt, block = reel(n_scans=2)
    path = add_monochromator(write_nexus(tmp_path / "w.nxs", tt, block),
                             0.4139, units=units)
    pat, found = _read(path, scan=0)
    assert found == [] and pat.metadata["wavelength"] == "0.4139"


def test_a_wavelength_per_scan_is_read_for_its_scan(tmp_path):
    tt, block = reel(n_scans=2)
    path = add_monochromator(write_nexus(tmp_path / "w.nxs", tt, block),
                             [0.41, 0.62])
    assert _read(path, scan=1)[0].metadata["wavelength"] == "0.62"


@pytest.mark.parametrize("units", [None, "nm", "keV"])
def test_a_wavelength_not_stated_in_angstrom_is_left_out(units, tmp_path):
    """Recorded as the file states it, so a value needing a conversion, or
    one with no unit, is not recorded at all."""
    tt, block = reel(n_scans=2)
    path = add_monochromator(write_nexus(tmp_path / "w.nxs", tt, block),
                             0.04139, units=units)
    assert "wavelength" not in _read(path, scan=0)[0].metadata


def test_two_monochromators_that_disagree_record_no_wavelength(tmp_path):
    tt, block = reel(n_scans=2)
    path = add_monochromator(write_nexus(tmp_path / "w.nxs", tt, block), 0.41)
    add_monochromator(path, 0.62, group="entry/instrument/analyser")
    assert "wavelength" not in _read(path, scan=0)[0].metadata
    add_monochromator(path, 0.41, group="entry/instrument/second")
    with h5py.File(path, "a") as f:
        del f["entry/instrument/analyser"]
    assert _read(path, scan=0)[0].metadata["wavelength"] == "0.41"


@pytest.mark.parametrize("stated,recorded", [("neutron", "neutron"),
                                             ("x-ray", "xray")])
def test_a_source_probe_is_recorded_beside_the_wavelength(stated, recorded,
                                                         tmp_path):
    """A neutron file's wavelength would otherwise pre-fill an X-ray
    instrument in the import wizard, which reads ``probe`` to decline."""
    tt, block = reel(n_scans=2)
    path = add_monochromator(write_nexus(tmp_path / "n.nxs", tt, block), 1.594)
    with h5py.File(path, "a") as f:
        g = f.require_group("entry/instrument/source")
        g.attrs["NX_class"] = "NXsource"
        g["probe"] = stated
    meta = _read(path, scan=0)[0].metadata
    assert meta["probe"] == recorded and meta["wavelength"] == "1.594"


def test_an_axis_in_microradians_is_refused_as_radians(tmp_path):
    tt, block = reel(n_scans=1)
    for units in ("µrad", "μrad", "urad"):
        path = write_nexus(tmp_path / "r.nxs", tt, block[0], axis_name="x",
                           axis_units=units)
        with pytest.raises(ValueError, match="radians"):
            rx.read_pattern(path)
