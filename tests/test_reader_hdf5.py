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
    write_raw_spallation,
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


@pytest.mark.parametrize("units,scale", [("rad", 1.0), ("µrad", 1e6)])
def test_a_2theta_axis_in_radians_is_refused_not_read_as_degrees(units, scale,
                                                                  tmp_path):
    """``µrad`` too: the micro sign normalises to ``u``, so ``urad`` is listed."""
    tt, block = reel(n_scans=1)
    path = write_nexus(tmp_path / "rad.nxs", np.radians(tt) * scale, block[0],
                       axis_units=units)
    with pytest.raises(ValueError, match="radians"):
        rx.read_pattern(path)


@pytest.mark.parametrize("name,refused", [("2th_deg", None),
                                          ("q_nm^-1", "momentum transfer Q"),
                                          ("q_A^-1", "momentum transfer Q"),
                                          ("r_mm", "a detector coordinate"),
                                          ("d*2_A^-2", "spacing squared")])
def test_a_unit_suffixed_axis_name_is_classified(name, refused, tmp_path):
    """pyFAI writes the unit into the axis name."""
    tt, block = reel(n_scans=1)
    path = write_nexus(tmp_path / "s.nxs", tt, block[0], axis_name=name,
                       axis_units=None)
    if refused:
        with pytest.raises(ValueError, match=refused):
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


# ------------------------------------------------------ a declared flight time
#: A flight-time axis in µs, as an NXdata group declares one (``tof`` against
#: ``@units``), for the block :func:`reel` writes.
_TOF = np.linspace(2000.0, 20000.0, 300)


def _silicon_and_bank():
    from rietx.schemas.structure import Atom, Cell, Phase, Structure
    P = rx.Parameter
    a = 5.4311946
    cell = Cell(a=P(value=a), b=P(value=a), c=P(value=a), alpha=P(value=90.0),
                beta=P(value=90.0), gamma=P(value=90.0))
    si = Structure(phases=[Phase(
        name="Si", space_group="F d -3 m :2", cell=cell, scale=P(value=1.0),
        atoms=[Atom(label="Si", species="Si", x=P(value=0.125),
                    y=P(value=0.125), z=P(value=0.125), biso=P(value=0.5))])])
    profile = rx.ProfileTOF(alpha1=P(value=0.45), beta0=P(value=0.055),
                            beta1=P(value=0.003), sig1=P(value=300.0))
    return si, rx.Instrument.tof_neutron_bank(
        difc=12000.0, tzero=-5.0, two_theta_bank_deg=90.0, profile=profile)


def test_a_declared_flight_time_axis_is_read_with_the_basis_unknown(tmp_path):
    """A declared µs axis reads onto ``PatternData.tof``, silently as to the
    axis (the policy's second row).  No NXdata field but the signal's unit can
    settle the intensity basis, and this signal states none, so the basis is
    ``None``, the reader says so, and a fit refuses until the caller declares
    it, the shape ``gsas`` and ``xy`` have (``require_intensity_basis``)."""
    _, block = reel(n_scans=1)
    path = write_nexus(tmp_path / "t.nxs", _TOF, block[0], axis_name="tof",
                       axis_units="microsecond")
    pat, found = _read(path)
    assert pat.axis == "tof" and pat.two_theta is None
    assert pat.tof == list(_TOF) and pat.intensity == list(block[0])
    assert pat.intensity_basis is None
    assert [d.code for d in found] == ["PATTERN_INTENSITY_BASIS_UNKNOWN"]
    assert "states no unit" in found[0].message
    assert pat.metadata["scan_axis"] == "tof [microsecond]"

    si, bank = _silicon_and_bank()
    ref = rx.Refinement(si, bank, history=False)
    with pytest.raises(ValueError, match="intensity_basis is None") as err:
        ref.fit(pat, plan="mccusker_default")
    assert str(err.value).startswith("Refinement.fit(): ")
    # the caller's declaration is the way past it
    from rietx.schemas.pattern import require_intensity_basis
    require_intensity_basis(pat.model_copy(update={"intensity_basis": "counts"}),
                            "Refinement.fit()")


@pytest.mark.parametrize("units,basis", [
    ("counts", "counts"), ("Counts", "counts"),
    ("counts/us", "density"), ("counts per microsecond", "density"),
    ("counts/µs", "density"), ("counts/usec", "density"),
    ("counts per micro-second", "density"), ("counts us^-1", "density"),
    ("counts/(us)", "density"), ("counts per (microsecond)", "density"),
    ("counts microsecond^-1", "density"), ("counts µs⁻¹", "density"),
    ("counts.us**-1", "density"), ("counts/㎲", "density"),
    ("Counts per channel", "counts")])
def test_a_stated_signal_unit_sets_the_basis(units, basis, tmp_path):
    """The signal's ``@units`` is read as ``xy``'s y unit is
    (``base.basis_from_unit``): a count per µs is a density, a count and nothing
    more a count per channel, and a count divided by anything else (``Counts
    per microAmp.hour``) undetermined.  The unit sets σ too: a count keeps the Poisson
    fallback and says nothing; a count per µs is the channel's count over its
    width, so σ is the Poisson σ of y·W over W, and the reader says it derived
    it (``PATTERN_SIGMA_FROM_DENSITY``), whole numbers or not."""
    _, block = reel(n_scans=1)
    path = write_nexus(tmp_path / "t.nxs", _TOF, block[0], axis_name="tof",
                       axis_units="us", signal_units=units)
    pat, found = _read(path)
    assert pat.axis == "tof" and pat.intensity_basis == basis
    if basis == "counts":
        assert pat.sigma is None and found == []
        return
    width = _TOF[1] - _TOF[0]
    expected = np.sqrt(np.maximum(block[0] * width, 1.0)) / width
    np.testing.assert_allclose(pat.sigma, expected, rtol=1e-12)
    assert [d.code for d in found] == ["PATTERN_SIGMA_FROM_DENSITY"]
    assert found[0].level == "info" and found[0].where == ["sigma"]
    assert repr(units) in found[0].message


#: Flight times at which :func:`_density_bank` puts peaks, µs.
_PEAKS_US = 12000.0 * np.array([1.637, 1.357, 1.108, 0.960, 0.858])


def _density_bank(edges, *, level=400.0, seed=3):
    """A flight-time bank histogrammed on ``edges``: the channel centres, the
    widths, the Poisson counts N per channel, and N/W, the count per µs a
    reduction writes.  Peaks 0.2 % of T wide on a smooth spectrum."""
    c = 0.5 * (edges[1:] + edges[:-1])
    w = np.diff(edges)
    shape = 0.15 + sum(np.exp(-0.5 * ((c - t) / (0.002 * t / 2.355)) ** 2)
                       for t in _PEAKS_US)
    expected = level * np.exp(-((c - 20000.0) / 25000.0) ** 2) * shape * w / np.median(w)
    n = np.random.default_rng(seed).poisson(expected).astype(np.float64)
    return c, w, n, n / w


@pytest.mark.parametrize("rounded", [False, True], ids=["float", "whole"])
def test_a_stated_density_on_a_constant_step_takes_the_counts_sigma(rounded,
                                                                     tmp_path):
    """Positive arm, the exact case: on a constant 4 µs step the centres'
    spacing is the width, so σ is √max(N, 1)/W to rounding, where the Poisson
    fallback √y it replaces is 2× too large.  A density stored as whole
    numbers takes the same σ and none of the counts tier's codes: the stated
    unit decides, not the arithmetic."""
    c, w, _, y = _density_bank(np.arange(6000.0, 6000.0 + 4.0 * 2001, 4.0))
    if rounded:
        y = np.round(y)
    pat, found = _read(write_nexus(tmp_path / "d.nxs", c, y, axis_name="tof",
                                   axis_units="us", signal_units="counts/us"))
    true = np.sqrt(np.maximum(y * w, 1.0)) / w
    np.testing.assert_allclose(np.asarray(pat.sigma) / true, 1.0, rtol=0,
                               atol=1e-12)
    assert np.median(np.asarray(pat.sig()) / true) == pytest.approx(1.0)
    assert np.median(np.sqrt(np.maximum(y, 1.0)) / true) == pytest.approx(2.0)
    assert [d.code for d in found] == ["PATTERN_SIGMA_FROM_DENSITY"]
    assert "4 µs in every channel" in found[0].message
    assert "has no errors dataset" in found[0].message
    assert "centred estimate" not in found[0].message


@pytest.mark.parametrize("ratio", [1.001, 1.004])
def test_a_stated_density_on_a_log_binned_bank_is_within_the_gradients_error(
        ratio, tmp_path):
    """Positive arm, the case the fallback gets most wrong: on a bank binned
    at constant Δt/t the width grows with T, so √y overstates σ by a factor
    rising across the bank (2.4 to 3.0 at Δt/t = 0.001), and the relative
    weights move.  The reader's W is the centres' spacing, so its error is
    known in closed form: with ρ = 1 + Δt/t the centred difference is
    w·(1 + ρ)²/(4ρ) inside and the one-sided one w·(1 + ρ)/2 at each end,
    and σ goes as W^-1/2.  So σ/true is 1 − (ρ − 1)²/(8ρ) to first order
    inside and 1 ∓ (ρ − 1)/4 at the ends (the last end is the first's with
    1/ρ for ρ), the bound stated here."""
    c, w, _, y = _density_bank(6000.0 * ratio ** np.arange(0, 401))
    pat, found = _read(write_nexus(tmp_path / "log.nxs", c, y, axis_name="tof",
                                   axis_units="us", signal_units="counts/us"))
    q = np.asarray(pat.sigma) / (np.sqrt(np.maximum(y * w, 1.0)) / w)
    assert np.max(np.abs(q - 1.0)) <= (ratio - 1.0) / 4.0
    # the closed form, channel by channel, where no count sits at the floor
    exact = np.full_like(w, (1.0 + ratio) ** 2 / (4.0 * ratio))
    exact[0] = (1.0 + ratio) / 2.0
    exact[-1] = (1.0 + 1.0 / ratio) / 2.0
    floor = y * w < 1.0
    np.testing.assert_allclose(q[~floor], exact[~floor] ** -0.5, rtol=1e-9)
    # what the Poisson fallback gave: √W too large, W rising across the bank
    before = np.sqrt(np.maximum(y, 1.0)) / (np.sqrt(np.maximum(y * w, 1.0)) / w)
    ok = (y >= 1.0) & ~floor
    np.testing.assert_allclose(before[ok], np.sqrt(w[ok]), rtol=1e-12)
    assert w[-1] / w[0] > 1.4
    assert [d.code for d in found] == ["PATTERN_SIGMA_FROM_DENSITY"]
    assert "On a varying step W is a centred estimate" in found[0].message


def test_a_density_with_errors_or_a_stated_count_takes_no_derived_sigma(tmp_path):
    """Negative arms.  An errors dataset is σ under any unit; a stated count
    keeps the counts tier, and its whole numbers its Poisson fallback; neither
    reports a derivation."""
    c, _, n, y = _density_bank(np.arange(6000.0, 6000.0 + 4.0 * 2001, 4.0))
    esd = np.full_like(y, 0.7)
    pat, found = _read(write_nexus(tmp_path / "e.nxs", c, y, errors=esd,
                                   axis_name="tof", axis_units="us",
                                   signal_units="counts/us"))
    assert pat.sigma == list(esd)
    assert "PATTERN_SIGMA_FROM_DENSITY" not in [d.code for d in found]
    pat, found = _read(write_nexus(tmp_path / "n.nxs", c, n, axis_name="tof",
                                   axis_units="us", signal_units="counts"))
    assert pat.intensity_basis == "counts" and pat.sigma is None
    assert found == []


@pytest.mark.parametrize("errors", ["zeros", "negative"])
def test_a_density_whose_errors_dataset_has_no_positive_entry_takes_the_derived_sigma(
        errors, tmp_path):
    """Positive arm.  An errors dataset with no positive entry states no
    weight and is "no errors", as the counts check already reads it, so a
    stated count per µs takes the derived σ and says so, where it had the
    Poisson fallback √max(y, 1), 2× too large on a 4 µs step.  An errors
    dataset with one positive entry is still the file's σ (the negative arm
    above).  The message says it was such a dataset, and what it held, where
    a file with none says it has none."""
    c, w, _, y = _density_bank(np.arange(6000.0, 6000.0 + 4.0 * 2001, 4.0))
    esd = np.zeros_like(y) if errors == "zeros" else np.full_like(y, -1.0)
    pat, found = _read(write_nexus(tmp_path / "z.nxs", c, y, errors=esd,
                                   axis_name="tof", axis_units="us",
                                   signal_units="counts/us"))
    true = np.sqrt(np.maximum(y * w, 1.0)) / w
    np.testing.assert_allclose(np.asarray(pat.sigma) / true, 1.0, rtol=0,
                               atol=1e-12)
    assert [d.code for d in found] == ["PATTERN_SIGMA_FROM_DENSITY"]
    assert "4 µs in every channel" in found[0].message
    held = f"{c.size} zero" if errors == "zeros" else f"{c.size} negative"
    assert f"its errors dataset has no positive entry ({held})" in found[0].message
    assert "has no errors dataset" not in found[0].message


def test_a_row_with_no_intensity_leaves_its_neighbours_widths(tmp_path):
    """Positive arm (#2328 round 1, item 4): W is the spacing of the file's
    finite flight times, taken before a row with a NaN intensity is dropped,
    so its two neighbours keep the 4 µs the file spaced them at, where the
    spacing of the rows left gave them 6 µs and a σ about 18 % low.  The
    message then gives one width and no varying-step sentence."""
    c, w, _, y = _density_bank(np.arange(6000.0, 6000.0 + 4.0 * 2001, 4.0))
    holed = y.copy()
    holed[1000] = np.nan
    pat, found = _read(write_nexus(tmp_path / "nan.nxs", c, holed,
                                   axis_name="tof", axis_units="us",
                                   signal_units="counts/us"))
    keep = np.arange(c.size) != 1000
    true = np.sqrt(np.maximum(y[keep] * w[keep], 1.0)) / w[keep]
    np.testing.assert_allclose(np.asarray(pat.sigma) / true, 1.0, rtol=0,
                               atol=1e-12)
    assert [d.code for d in found] == ["PATTERN_ROWS_DROPPED",
                                       "PATTERN_SIGMA_FROM_DENSITY"]
    assert "4 µs in every channel" in found[1].message
    assert "centred estimate" not in found[1].message


@pytest.mark.parametrize("padding", [0.0, 6553500.0])
def test_padded_rows_with_no_intensity_widen_no_end_channel(padding, tmp_path):
    """Positive arm (the round-1 code review): rows padded with one flight time
    and a NaN intensity lie outside the channels read, so they set no width;
    taken into the spacing they made the end channel's W hundreds of µs."""
    c, w, _, y = _density_bank(np.arange(6000.0, 6000.0 + 4.0 * 2001, 4.0))
    pad = np.full(20, padding)
    order = (pad, c) if padding < c[0] else (c, pad)
    nans = (pad * np.nan, y) if padding < c[0] else (y, pad * np.nan)
    pat, found = _read(write_nexus(
        tmp_path / "p.nxs", np.concatenate(order), np.concatenate(nans),
        axis_name="tof", axis_units="us", signal_units="counts/us"))
    true = np.sqrt(np.maximum(y * w, 1.0)) / w
    np.testing.assert_allclose(np.asarray(pat.sigma) / true, 1.0, rtol=0,
                               atol=1e-12)
    assert "4 µs in every channel" in found[-1].message


@pytest.mark.parametrize("units", ["counts/us/uAh", "1/us"])
def test_a_density_that_is_not_a_count_over_us_alone_withholds_sigma(units,
                                                                     tmp_path):
    """Positive arm (#2328 round 1, item 3): y·W is a count only where the
    unit is a count over µs and nothing else.  ``counts/us/uAh`` was also
    divided by a charge Q, so the count is y·W·Q, and ``1/us`` names no count;
    both keep the ``'density'`` basis and withhold σ with
    ``PATTERN_INTENSITY_SCALED``, whole numbers or not."""
    c, _, n, _ = _density_bank(np.arange(6000.0, 6000.0 + 4.0 * 2001, 4.0))
    pat, found = _read(write_nexus(tmp_path / "q.nxs", c, n, axis_name="tof",
                                   axis_units="us", signal_units=units))
    assert pat.intensity_basis == "density" and pat.sigma is None
    assert [d.code for d in found] == ["PATTERN_INTENSITY_SCALED"]
    assert found[0].where == ["sigma"]
    assert f"{units!r}" in found[0].message
    assert "not a count over µs alone" in found[0].message


def test_a_density_that_is_no_count_beside_zero_errors_says_both(tmp_path):
    """An errors dataset with no positive entry beside ``counts/us/uAh`` gets
    both codes: ``PATTERN_INTENSITY_SCALED``, because no σ can be derived, and
    ``PATTERN_SIGMA_NONPOSITIVE``, because the dataset was not read."""
    c, _, _, y = _density_bank(np.arange(6000.0, 6000.0 + 4.0 * 2001, 4.0))
    pat, found = _read(write_nexus(tmp_path / "qz.nxs", c, y,
                                   errors=np.zeros_like(y), axis_name="tof",
                                   axis_units="us",
                                   signal_units="counts/us/uAh"))
    assert pat.intensity_basis == "density" and pat.sigma is None
    assert [d.code for d in found][:2] == ["PATTERN_INTENSITY_SCALED",
                                           "PATTERN_SIGMA_NONPOSITIVE"]


def test_a_density_with_a_negative_value_withholds_sigma(tmp_path):
    """Positive arm (#2328 round 1, item 3): a background subtraction can
    leave a count per µs below zero, which no count over a width can be, so
    σ is withheld (``PATTERN_INTENSITY_SCALED``) and ``read_pattern``'s
    ``PATTERN_INTENSITY_NOT_COUNTS`` counts the points, where the derived σ
    gave each negative channel σ = 0.25 and neither code fired."""
    c, _, _, y = _density_bank(np.arange(6000.0, 6000.0 + 4.0 * 2001, 4.0))
    shifted = y - np.median(y)
    pat, found = _read(write_nexus(tmp_path / "bg.nxs", c, shifted,
                                   axis_name="tof", axis_units="us",
                                   signal_units="counts/us"))
    assert pat.intensity_basis == "density" and pat.sigma is None
    assert [d.code for d in found] == ["PATTERN_INTENSITY_SCALED",
                                       "PATTERN_INTENSITY_NOT_COUNTS"]
    n_neg = int((shifted < 0).sum())
    assert f"{n_neg} of its {c.size} values are negative" in found[0].message


def test_a_density_takes_its_widths_from_the_axis_as_read(tmp_path):
    """W is measured on the flight times ``ascending`` hands back, the array
    the flight-time model measures it on: a bank stored high to low gets the
    same σ reversed, and a channel with no flight time is dropped before the
    widths are taken, so its neighbours' σ is the clean bank's without it."""
    c, w, _, y = _density_bank(np.arange(6000.0, 6000.0 + 4.0 * 2001, 4.0))
    clean, _ = _read(write_nexus(tmp_path / "up.nxs", c, y, axis_name="tof",
                                 axis_units="us", signal_units="counts/us"))
    down, found = _read(write_nexus(tmp_path / "down.nxs", c[::-1], y[::-1],
                                    axis_name="tof", axis_units="us",
                                    signal_units="counts/us"))
    assert down.sigma == clean.sigma
    assert [d.code for d in found] == ["PATTERN_SCAN_REVERSED",
                                       "PATTERN_SIGMA_FROM_DENSITY"]
    gap = c.copy()
    gap[1000] = np.nan
    holed, found = _read(write_nexus(tmp_path / "nan.nxs", gap, y, axis_name="tof",
                                     axis_units="us", signal_units="counts/us"))
    keep = np.arange(c.size) != 1000
    from rietx.io.formats.base import sigma_from_density
    assert holed.sigma == list(sigma_from_density(c[keep], y[keep], "", path="x"))
    assert np.isfinite(holed.sigma).all()
    assert [d.code for d in found] == ["PATTERN_ROWS_DROPPED",
                                       "PATTERN_SIGMA_FROM_DENSITY"]


@pytest.mark.parametrize("units", ["counts us", "counts (us)", "counts/ms",
                                   "counts/ns", "counts per millisecond",
                                   "counts/10us", "counts/µs²", "counts/us^2",
                                   "counts/mus", "Counts per \\mu s",
                                   "counts/(10^-6 s)", "counts/1e-6s",
                                   "counts/\ufffds", "Counts per TOF",
                                   "Counts per Time-of-flight"])
def test_a_time_word_the_reading_does_not_understand_leaves_the_basis_unknown(
        units, tmp_path):
    """Positive arm (#2328 round 1, item 2): a unit with a µs that is not a
    denominator, or a count per another unit of time, was read as a count
    per channel through ``counts``.  It is undetermined now: the warning
    fires and a fit stops until the caller declares the basis."""
    _, block = reel(n_scans=1)
    path = write_nexus(tmp_path / "t.nxs", _TOF, block[0], axis_name="tof",
                       axis_units="us", signal_units=units)
    pat, found = _read(path)
    assert pat.intensity_basis is None
    assert [d.code for d in found] == ["PATTERN_INTENSITY_BASIS_UNKNOWN"]
    assert repr(units) in found[0].message


def test_a_signal_unit_naming_neither_leaves_the_basis_unknown(tmp_path):
    _, block = reel(n_scans=1)
    path = write_nexus(tmp_path / "t.nxs", _TOF, block[0], axis_name="tof",
                       axis_units="us", signal_units="arbitrary units")
    pat, found = _read(path)
    assert pat.intensity_basis is None
    assert [d.code for d in found] == ["PATTERN_INTENSITY_BASIS_UNKNOWN"]
    assert "'arbitrary units'" in found[0].message


@pytest.mark.parametrize("name,units", [
    ("tof", "µs"), ("tof", "μs"), ("time_of_flight", "microseconds"),
    ("tof_us", None), ("axis1", "TOF"), ("delay", "TOF")])
def test_a_flight_time_is_declared_by_name_in_microseconds_or_by_the_unit_word(
        name, units, tmp_path):
    """A flight-time name in µs, whatever spells the prefix, and with the unit
    as a name suffix; or Mantid's unit word ``TOF`` (on its ``axis1``) under
    any name that says nothing else, which is µs, as ``xy`` reads it."""
    _, block = reel(n_scans=1)
    path = write_nexus(tmp_path / "t.nxs", _TOF, block[0], axis_name=name,
                       axis_units=units)
    pat, _ = _read(path)
    assert pat.axis == "tof" and pat.tof[0] == pytest.approx(2000.0)


@pytest.mark.parametrize("name,units,what", [
    ("tof", None, "no unit stated"), ("tof", "ms", "in 'ms'"),
    ("tof_ms", "us", "in 'ms' by its name and in 'us' by its unit"),
    ("d_tof", "us", "rename the dataset 'd_tof' to 'tof'"),
    ("two_theta", "us", "contradicts itself"), ("q", "microsecond",
                                                 "contradicts itself")])
def test_a_flight_time_without_a_microsecond_unit_is_refused(name, units, what,
                                                             tmp_path):
    """A flight-time name in no unit or another is not read (the container
    holds µs, and the reader does not pick the file's unit), and a µs unit on
    an axis named for another quantity contradicts itself, as a name with one
    unit of time does in another.  ``list_scans`` refuses each in the same
    words."""
    _, block = reel(n_scans=1)
    path = write_nexus(tmp_path / "t.nxs", _TOF, block[0], axis_name=name,
                       axis_units=units)
    with pytest.raises(ValueError, match=what) as refusal:
        rx.read_pattern(path)
    assert "t.nxs" in str(refusal.value)
    with pytest.raises(ValueError) as listing:
        list_scans(path)
    assert str(listing.value) == str(refusal.value)


@pytest.mark.parametrize("units", ["us", "µs", "usec", "usecs", "microsec",
                                   "microsecs", "microsecond", "microseconds"])
@pytest.mark.parametrize("name,why", [
    ("x", "does not say what was timed"), ("delay", "does not say what was timed"),
    ("two_theta", "a time by its unit and not by its name")])
def test_every_spelling_of_microseconds_is_refused_under_another_name(
        name, why, units, tmp_path):
    """Positive arm: an axis within 180 in ``usec`` or ``microsec`` read as 2θ
    in degrees, where the same axis in ``us`` was refused.  One unit has one
    rule, and ``list_scans`` refuses in the same words."""
    tt, block = reel(n_scans=1)
    path = write_nexus(tmp_path / "u.nxs", tt, block[0], axis_name=name,
                       axis_units=units)
    with pytest.raises(ValueError, match=why) as refusal:
        rx.read_pattern(path)
    with pytest.raises(ValueError) as listing:
        list_scans(path)
    assert str(listing.value) == str(refusal.value)


def test_a_2theta_name_outranks_the_unit_word_tof(tmp_path):
    """Negative arm: ``TOF`` declares a flight time under a name that says
    nothing, and refuses nothing under one that says 2θ."""
    tt, block = reel(n_scans=1)
    pat, found = _read(write_nexus(tmp_path / "u.nxs", tt, block[0],
                                   axis_name="two_theta", axis_units="TOF"))
    assert pat.two_theta == pytest.approx(list(tt)) and found == []


@pytest.mark.parametrize("name,units", [("time", "us"), ("time", "usec"),
                                        ("channel", "TOF")])
def test_a_found_2theta_is_still_read_beside_a_time_of_its_length(name, units,
                                                                  tmp_path):
    """Negative arm: the search tier takes the one axis whose name says 2θ over
    a bystander in µs, which says nothing of what was timed."""
    tt, block = reel(n_scans=2)
    path = write_bare_hdf5(tmp_path / "b.h5", tt, block)
    with h5py.File(path, "a") as f:
        f["entry1/data/tth"].attrs["units"] = "deg"
        f[f"entry1/data/{name}"] = tt + 1.0
        f[f"entry1/data/{name}"].attrs["units"] = units
    pat, _ = _read(path, scan=0)
    assert pat.two_theta == pytest.approx(list(tt))


def test_a_flight_time_reel_reads_by_scan_against_its_temperatures(tmp_path):
    _, block = reel(n_scans=3)
    path = write_nexus(tmp_path / "r.nxs", _TOF, block, axis_name="tof",
                       axis_units="us", signal_units="counts",
                       series=("temperature", [10.0, 20.0, 30.0], "K"))
    pat, found = _read(path, scan=2)
    assert pat.axis == "tof" and pat.intensity == list(block[2])
    assert pat.metadata["temperature_k"] == "30.0" and found == []
    assert [s.temperature_k for s in list_scans(path)] == [10.0, 20.0, 30.0]


@pytest.mark.parametrize("name", ["delay", "time"])
def test_a_2theta_reel_against_a_series_in_microseconds_reads_one_pattern_per_step(
        name, tmp_path):
    """Positive arm (#2328 round 1, item 1): a declared 2θ axis is the
    abscissa whatever unit the other axis has, as on ``main``, so a
    time-resolved reel at one wavelength reads one pattern per delay; the
    same file with the delay in ``ms`` read so already."""
    tt, block = reel(n_scans=3)
    path = write_nexus(tmp_path / "d.nxs", tt, block,
                       series=(name, [1.0, 2.0, 3.0], "us"))
    pat, found = _read(path, scan=1)
    assert pat.axis == "two_theta" and pat.intensity == list(block[1])
    assert pat.two_theta == pytest.approx(list(tt)) and found == []
    assert [s.axis for s in list_scans(path)] == [None] * 3


#: Every kind of axis a µs one can stand beside, 2θ in degrees and a flight
#: time in µs aside: what the reader makes of it is in the refusal.
_BESIDE = [("q", "1/angstrom", "a momentum transfer Q"),
           ("d", "angstrom", "a d-spacing"),
           ("energy", "keV", "a photon energy"),
           ("tof", "ms", "flight time in 'ms'"),
           ("tof", None, "flight time with no unit stated"),
           ("two_theta", "rad", "an angle in radians"),
           ("angle", "deg", "rename the dataset 'angle' to 'two_theta'"),
           ("x", "mm", "rename the dataset 'x' to 'two_theta'")]


@pytest.mark.parametrize("beside", [None, *_BESIDE],
                         ids=lambda b: "1-D" if b is None else f"{b[0]}-{b[1]}")
@pytest.mark.parametrize("name", ["delay", "time", "clock"])
def test_an_axis_in_microseconds_not_called_a_flight_time_is_refused(
        name, beside, tmp_path):
    """Positive arm (#2328 round 1b): a µs unit does not say what was timed,
    so an axis with it is read under a flight-time name only, alone or beside
    any other axis.  The refusal gives the axis's path, name and unit and the
    edit that settles it, and ``list_scans`` refuses in the same words, where
    it listed a flight-time reel."""
    if beside is None:
        _, block = reel(n_scans=1)
        path = write_nexus(tmp_path / "d.nxs", _TOF, block[0], axis_name=name,
                           axis_units="us")
    else:
        x, block = reel(n_scans=3)
        path = write_nexus(tmp_path / "d.nxs", x, block, axis_name=beside[0],
                           axis_units=beside[1],
                           series=(name, [1.0, 2.0, 3.0], "us"))
    with pytest.raises(ValueError) as refusal:
        rx.read_pattern(path, **({} if beside is None else {"scan": 0}))
    message = str(refusal.value)
    assert f"d.nxs: /entry/data declares the axis {name!r} " \
           f"(/entry/data/{name}) in 'us'" in message
    assert "does not say what was timed" in message
    if beside is not None and beside[0] == "tof":
        assert "If 'tof' is the neutron flight time, store its values in µs " \
               "and set its @units to 'us'." in message
        assert "rename" not in message
    else:
        assert f"If {name!r} is the neutron flight time, rename the dataset " \
               f"{name!r} to 'tof', with its entry in @axes." in message
    assert "export the pattern against 2θ" in message
    if beside is not None:
        assert beside[2] in message
    with pytest.raises(ValueError) as listing:
        list_scans(path)
    assert str(listing.value) == message


def _rename(path, old, new):
    """The edit a refusal asks for: the dataset, its ``@axes`` entry and its
    ``@<axis>_indices``."""
    with h5py.File(path, "a") as f:
        data = f["entry/data"]
        data.move(old, new)
        data.attrs["axes"] = [new if n == old else n for n in data.attrs["axes"]]
        if f"{old}_indices" in data.attrs:
            data.attrs[f"{new}_indices"] = data.attrs[f"{old}_indices"]
            del data.attrs[f"{old}_indices"]


def test_the_refusals_edits_make_the_file_read(tmp_path):
    """Each edit the message names is enough by itself: the µs axis renamed
    ``tof`` reads as the flight time, and an unrecognised other axis renamed
    ``two_theta`` reads as the abscissa, one pattern per delay."""
    _, block = reel(n_scans=1)
    path = write_nexus(tmp_path / "one.nxs", _TOF, block[0], axis_name="x",
                       axis_units="us", signal_units="counts")
    _rename(path, "x", "tof")
    pat, found = _read(path)
    assert pat.tof == list(_TOF) and found == []

    tt, block = reel(n_scans=3)
    path = write_nexus(tmp_path / "reel.nxs", tt, block, axis_name="angle",
                       axis_units="deg", series=("delay", [1.0, 2.0, 3.0], "us"))
    _rename(path, "angle", "two_theta")
    pat, found = _read(path, scan=1)
    assert pat.two_theta == pytest.approx(list(tt)) and found == []


def test_the_refusals_edit_names_the_indices_attribute(tmp_path):
    """Positive arm (the round-1b defect review): on a square reel whose
    ``@delay_indices`` puts the axis on the first dimension, renaming the
    dataset and ``@axes`` alone read the other dimension in silence."""
    n = 50
    block = np.arange(n * n, dtype=float).reshape(n, n)
    path = write_nexus(tmp_path / "sq.nxs", 2000.0 + 4.0 * np.arange(n), block,
                       axis_name="delay", axis_units="us", signal_units="counts")
    with h5py.File(path, "a") as f:
        f["entry/data"].attrs["delay_indices"] = 0
    with pytest.raises(ValueError, match=r"with its entry in @axes and "
                                         r"@delay_indices \(to @tof_indices\)"):
        rx.read_pattern(path, scan=1)
    _rename(path, "delay", "tof")
    pat, _ = _read(path, scan=1)
    assert pat.intensity == list(block[:, 1])


def test_the_refusal_gives_no_name_the_group_already_holds(tmp_path):
    """Positive arm (the round-1b code review): with ``tof`` taken the rename
    fails in h5py, so a free flight-time name is given, or the way to free
    one; and with the other axis a ``tof`` in ms, the edit is to its unit."""
    _, block = reel(n_scans=1)
    path = write_nexus(tmp_path / "t.nxs", _TOF, block[0], axis_name="time",
                       axis_units="us", signal_units="counts")
    with h5py.File(path, "a") as f:
        f["entry/data/tof"] = 1.0
    with pytest.raises(ValueError, match="'time' to 'time_of_flight', with its"):
        rx.read_pattern(path)
    with h5py.File(path, "a") as f:
        f["entry/data/time_of_flight"] = 1.0
    with pytest.raises(ValueError, match="after removing or renaming"):
        rx.read_pattern(path)

    _, block = reel(n_scans=3)
    path = write_nexus(tmp_path / "m.nxs", _TOF / 1000.0, block, axis_name="tof",
                       axis_units="ms", signal_units="counts",
                       series=("delay", [1.0, 2.0, 3.0], "us"))
    with pytest.raises(ValueError, match="store its values in µs"):
        rx.read_pattern(path, scan=0)
    with h5py.File(path, "a") as f:
        f["entry/data/tof"][...] = _TOF
        f["entry/data/tof"].attrs["units"] = "us"
    pat, _ = _read(path, scan=1)
    assert pat.tof == list(_TOF)


def test_the_refusal_of_a_legacy_axis_names_no_axes_attribute(tmp_path):
    _, block = reel(n_scans=1)
    path = write_legacy_nexus(tmp_path / "l.nxs", _TOF, block[0])
    with h5py.File(path, "a") as f:
        f["entry/data"].move("two_theta", "delay")
        f["entry/data/delay"].attrs["units"] = "us"
    with pytest.raises(ValueError, match="rename the dataset 'delay' to 'tof'") as r:
        rx.read_pattern(path)
    assert "@axes" not in str(r.value)


def test_two_axes_in_microseconds_and_neither_a_flight_time_are_both_named(
        tmp_path):
    _, block = reel(n_scans=3)
    path = write_nexus(tmp_path / "m.nxs", _TOF, block, axis_name="time",
                       axis_units="us", series=("delay", [1.0, 2.0, 3.0], "µs"))
    for route in (lambda: rx.read_pattern(path, scan=0),
                  lambda: list_scans(path)):
        with pytest.raises(ValueError, match="declares the axes 'delay'") as refusal:
            route()
        assert "'delay' (/entry/data/delay) in 'µs'" in str(refusal.value)
        assert "'time' (/entry/data/time) in 'us'" in str(refusal.value)


def test_an_axis_in_microseconds_beside_a_temperature_is_refused(tmp_path):
    """The temperature is the series coordinate, and is not brought into it."""
    _, block = reel(n_scans=3)
    path = write_nexus(tmp_path / "k.nxs", _TOF, block, axis_name="delay",
                       axis_units="us",
                       series=("temperature", [10.0, 20.0, 30.0], "K"))
    with pytest.raises(ValueError, match="does not say what was timed") as refusal:
        rx.read_pattern(path, scan=0)
    assert "temperature" not in str(refusal.value)


def test_an_axis_with_mantids_unit_word_is_the_abscissa_beside_a_spectrum(
        tmp_path):
    """``TOF`` in the unit's place says flight time as the name would, so an
    ``axis1 [TOF]`` beside an axis of spectrum numbers is the abscissa."""
    _, block = reel(n_scans=3)
    path = write_nexus(tmp_path / "s.nxs", _TOF, block, axis_name="axis1",
                       axis_units="TOF", signal_units="counts",
                       series=("axis2", [1.0, 2.0, 3.0], "spectraNumber"))
    pat, _ = _read(path, scan=1)
    assert pat.axis == "tof" and pat.tof == list(_TOF)


@pytest.mark.parametrize("units", ["microsec", "usecs", "TOF"])
def test_a_flight_time_axis_reads_in_each_spelling_of_microseconds(units,
                                                                   tmp_path):
    _, block = reel(n_scans=1)
    pat, _ = _read(write_nexus(tmp_path / "u.nxs", _TOF, block[0],
                               axis_name="tof", axis_units=units,
                               signal_units="counts"))
    assert pat.axis == "tof" and pat.tof == list(_TOF)


def test_a_2theta_axis_beside_a_named_flight_time_reads_as_2theta(tmp_path):
    """A declared 2θ axis wins over a ``tof`` name too (the reading ``main``
    gives): a slice at one flight time and one path length is at one
    wavelength, so each row is a pattern against 2θ."""
    _, block = reel(n_scans=3)
    path = write_nexus(tmp_path / "m.nxs", _TOF, block, axis_name="tof",
                       axis_units="us", series=("two_theta", [30.0, 60.0, 90.0],
                                                "degrees"))
    pat, _ = _read(path, scan=0)
    assert pat.axis == "two_theta" and pat.two_theta == [30.0, 60.0, 90.0]
    assert pat.intensity == list(block[:, 0])


def test_a_named_flight_time_wins_over_a_time_series_in_microseconds(tmp_path):
    """Positive arm (#2328 round 1, item 1): ``tof [us]`` against
    ``time [us]`` reads ``tof`` as the abscissa and ``time`` as the series."""
    _, block = reel(n_scans=3)
    path = write_nexus(tmp_path / "t.nxs", _TOF, block, axis_name="tof",
                       axis_units="us", signal_units="counts",
                       series=("time", [1.0, 2.0, 3.0], "us"))
    pat, found = _read(path, scan=2)
    assert pat.axis == "tof" and pat.tof == list(_TOF)
    assert pat.intensity == list(block[2]) and found == []


def test_two_named_flight_times_are_a_map_and_refused(tmp_path):
    """Two axes that are each a flight time by name leave the abscissa open,
    and the reader does not choose."""
    _, block = reel(n_scans=3)
    path = write_nexus(tmp_path / "m.nxs", _TOF, block, axis_name="tof",
                       axis_units="us",
                       series=("time_of_flight", [1.0, 2.0, 3.0], "us"))
    with pytest.raises(ValueError, match="a flight time on both dimensions"):
        rx.read_pattern(path, scan=0)


def test_a_flight_time_reel_is_listed_in_microseconds(tmp_path):
    """Positive arm (#2328 round 1, item 5): ``list_scans`` sets
    ``ScanInfo.axis`` to ``"tof"``, so the refusal with no ``scan=`` and the
    GUI's picker give the range in µs, where they gave
    ``2000–1.8e+04°, step 4°``."""
    tof = 2000.0 + 4.0 * np.arange(4001)
    rows = np.tile(np.linspace(100.0, 200.0, tof.size), (3, 1))
    path = write_nexus(tmp_path / "r.nxs", tof, rows, axis_name="tof",
                       axis_units="us", signal_units="counts")
    assert [s.axis for s in list_scans(path)] == ["tof"] * 3
    with pytest.raises(ScanNotChosen) as refusal:
        rx.read_pattern(path)
    message = str(refusal.value)
    assert "2000–18000 µs" in message and "°" not in message


@pytest.mark.parametrize("name,remedy", [
    ("tof", "Declare the axis"), ("delay", "name it tof and declare it")])
def test_a_found_axis_in_microseconds_is_refused_and_not_listed(name, remedy,
                                                                tmp_path):
    """The search tier reads no flight time: a found axis is inference.  The
    listing agrees, where it gave a range in degrees."""
    _, block = reel(n_scans=2)
    path = write_bare_hdf5(tmp_path / "b.h5", np.linspace(5.0, 25.0, 300),
                           block, axis_name=name)
    with h5py.File(path, "a") as f:
        f[f"entry1/data/{name}"].attrs["units"] = "us"
    with pytest.raises(ValueError, match=remedy) as refusal:
        rx.read_pattern(path, scan=0)
    with pytest.raises(ValueError) as listing:
        list_scans(path)
    assert str(listing.value) == str(refusal.value)


# ----------------------------------- the axis's flag against the signal's unit
def _flagged(path, signal_units, flag, *, axis_name="tof", axis_units="us",
             y=None):
    """A flight-time pattern whose axis carries ``@distribution``."""
    if y is None:
        _, block = reel(n_scans=1)
        y = block[0]
    write_nexus(path, _TOF, y, axis_name=axis_name, axis_units=axis_units,
                signal_units=signal_units)
    if flag is not None:
        with h5py.File(path, "a") as f:
            f[f"entry/data/{axis_name}"].attrs["distribution"] = flag
    return path


@pytest.mark.parametrize("flag_of", [np.uint8, bool, str, np.float64,
                                     lambda v: np.array([v])],
                         ids=["uint8", "bool", "text", "float", "array"])
@pytest.mark.parametrize("units,flag,unit_says,flag_says", [
    ("Counts", 1, "counts", "density"), ("counts/us", 0, "density", "counts"),
    ("counts/us/uAh", 0, "density", "counts")])
def test_a_unit_and_a_distribution_flag_that_disagree_leave_the_basis_unknown(
        units, flag, unit_says, flag_says, flag_of, tmp_path):
    """Positive arm (#2328 round 1b): the axis's flag and the signal's unit
    state one fact, and where they disagree neither is taken.  The basis is
    ``None``, no σ is derived from the unit, the warning gives both
    statements, and a fit is refused, where the unit was taken in silence."""
    path = _flagged(tmp_path / "c.nxs", units, flag_of(flag))
    pat, found = _read(path)
    assert pat.axis == "tof" and pat.intensity_basis is None
    assert pat.sigma is None
    assert [d.code for d in found] == ["PATTERN_INTENSITY_BASIS_UNKNOWN"]
    message = found[0].message
    assert "contradicts itself on what a channel holds" in message
    assert f"/entry/data/counts has the unit {units!r}, which says {unit_says!r}" \
        in message
    assert f"/entry/data/tof has @distribution = {flag}" in message
    assert f"which says {flag_says!r}" in message.split("@distribution")[1]
    assert "pattern.intensity_basis" in found[0].suggestion
    assert "set pattern.sigma too" in found[0].suggestion
    assert "correct the statement that is wrong in the file" in found[0].suggestion
    assert pat.metadata["intensity_unit"] == units


def test_a_contradicted_basis_takes_no_sigma_from_a_counting_time(tmp_path):
    """Positive arm (the round-1b defect review): the contradiction opened the
    counting-time tier, so ``counts/us`` beside a flag of 0 got √(y·t)/t, a σ
    the file's own unit rules out, under a message that no σ was derived."""
    _, block = reel(n_scans=1)
    path = _flagged(tmp_path / "ct.nxs", "counts/us", np.uint8(0),
                    y=block[0] / 10.0)
    add_count_time(path, 10.0, units="s")
    pat, found = _read(path)
    assert pat.sigma is None
    assert [d.code for d in found] == ["PATTERN_INTENSITY_SCALED",
                                       "PATTERN_INTENSITY_BASIS_UNKNOWN"]
    assert "contradicts itself" in found[0].message


def test_a_contradicted_basis_is_not_checked_as_counts(tmp_path):
    """Neither statement is taken, so no note says the scan was read as
    counts; with a flag that agrees the check speaks."""
    _, block = reel(n_scans=1, noise=False)
    _, found = _read(_flagged(tmp_path / "s.nxs", "counts", 1, y=block[0]))
    assert [d.code for d in found] == ["PATTERN_INTENSITY_BASIS_UNKNOWN"]
    _, found = _read(_flagged(tmp_path / "s.nxs", "counts", 0, y=block[0]))
    assert [d.code for d in found] == ["PATTERN_SUB_POISSON"]


def test_a_contradicted_basis_stops_the_fit_until_the_caller_declares_it(tmp_path):
    si, bank = _silicon_and_bank()
    pat, _ = _read(_flagged(tmp_path / "c.nxs", "Counts", np.uint8(1)))
    with pytest.raises(ValueError, match="intensity_basis is None"):
        rx.Refinement(si, bank, history=False).fit(
            pat, plan="mccusker_default")
    pat.intensity_basis = "counts"
    result = rx.Refinement(si, bank, history=False).fit(
        pat, plan="mccusker_default")
    assert np.isfinite(result.statistics.rwp)
    assert "PATTERN_INTENSITY_BASIS_UNKNOWN" not in [
        d.code for d in result.diagnostics]


@pytest.mark.parametrize("units,flag,basis", [
    ("Counts", 0, "counts"), ("counts/us", 1, "density"),
    ("Counts", 2, "counts"), ("Counts", "maybe", "counts")])
def test_a_flag_that_agrees_or_says_nothing_changes_nothing(units, flag, basis,
                                                            tmp_path):
    """Negative arm: the same pattern and notes as with no flag at all."""
    bare, expected = _read(_flagged(tmp_path / "f.nxs", units, None))
    pat, found = _read(_flagged(tmp_path / "f.nxs", units, flag))
    assert pat.intensity_basis == basis
    assert pat.model_dump() == bare.model_dump()
    assert found == expected


@pytest.mark.parametrize("units", [None, "arbitrary units", "counts/ms"])
@pytest.mark.parametrize("flag,says", [(1, "'density'"), (0, "'counts'")])
def test_a_flag_beside_no_usable_unit_is_quoted_and_settles_nothing(
        units, flag, says, tmp_path):
    pat, found = _read(_flagged(tmp_path / "q.nxs", units, np.uint8(flag)))
    assert pat.intensity_basis is None
    assert [d.code for d in found] == ["PATTERN_INTENSITY_BASIS_UNKNOWN"]
    assert f"@distribution = {flag}, which says {says}" in found[0].message
    assert "uses that flag only to check a unit" in found[0].message
    assert "contradicts" not in found[0].message
    assert "state the signal's @units in the file" in found[0].suggestion


def test_a_distribution_flag_has_no_effect_on_a_2theta_pattern(tmp_path):
    tt, block = reel(n_scans=1)
    path = write_nexus(tmp_path / "a.nxs", tt, block[0], signal_units="counts")
    with h5py.File(path, "a") as f:
        f["entry/data/two_theta"].attrs["distribution"] = np.uint8(1)
    pat, found = _read(path)
    assert pat.axis == "two_theta" and pat.intensity_basis == "counts"
    assert found == []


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


@pytest.mark.parametrize("units,codes", [
    ("counts", ["PATTERN_SUB_POISSON"]),
    (None, ["PATTERN_INTENSITY_BASIS_UNKNOWN", "PATTERN_SUB_POISSON"])])
def test_a_flight_time_block_of_whole_numbers_is_checked_as_counts(units, codes,
                                                                   tmp_path):
    """The check follows the σ, not the axis: a flight-time block of whole
    numbers takes the same Poisson σ a 2θ one does, so a noise-free one is
    reported whatever its basis, and Poisson counts on it read silently."""
    _, block = reel(n_scans=1, noise=False)
    pat, found = _read(write_nexus(tmp_path / "sim.nxs", _TOF, block[0],
                                   axis_name="tof", axis_units="us",
                                   signal_units=units))
    assert pat.axis == "tof" and pat.sigma is None
    assert sorted(d.code for d in found) == codes
    _, block = reel(n_scans=1)
    _, found = _read(write_nexus(tmp_path / "counts.nxs", _TOF, block[0],
                                 axis_name="tof", axis_units="us",
                                 signal_units=units))
    assert [d.code for d in found] == codes[:-1]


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


def test_a_per_us_signal_with_a_count_time_takes_the_density_sigma(tmp_path):
    """Tier order: a signal whose unit states a count per µs takes
    ``sigma_from_density`` even where the file also states a ``count_time``,
    whose √(y·t)/t belongs to a rate per second of counting."""
    c, w, _, y = _density_bank(np.arange(6000.0, 6000.0 + 4.0 * 2001, 4.0))
    path = write_nexus(tmp_path / "dt.nxs", c, y, axis_name="tof",
                       axis_units="us", signal_units="counts/us")
    add_count_time(path, 3.7, units="s")
    pat, found = _read(path)
    np.testing.assert_allclose(np.asarray(pat.sigma),
                               np.sqrt(np.maximum(y * w, 1.0)) / w,
                               rtol=0, atol=1e-12 * np.max(1 / w))
    assert [d.code for d in found] == ["PATTERN_SIGMA_FROM_DENSITY"]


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


@pytest.mark.parametrize("kind, evidence", [
    ("events", "/entry/bank1_events is an NXevent_data group"),
    ("histogram", "/entry/detector_1/counts"),
    ("summed", "/entry/bank1_events is an NXevent_data group"),
])
def test_a_raw_spallation_run_is_refused_by_name(kind, evidence, tmp_path):
    """A run straight from the instrument holds no pattern, and the refusal says what
    to do with it (#1446, WP-2394).  The summed layout declares a 2-D signal against
    pixel offsets, and its refusal was about those names."""
    path = write_raw_spallation(tmp_path / "run.nxs", kind)
    for call in (rx.read_pattern, list_scans):
        with pytest.raises(ValueError, match="run.nxs holds raw detector data") as r:
            call(path)
        assert evidence in str(r.value)
        assert "Mantid" in str(r.value) and "SaveGSS" in str(r.value)


def test_a_focused_pattern_beside_raw_events_reads(tmp_path):
    """The raw data in a file does not hide a pattern the file declares."""
    x = np.linspace(1000.0, 20000.0, 400)
    path = write_raw_spallation(tmp_path / "both.nxs", "events",
                                focused=("tof", "us", x, np.full(400, 7.0)))
    assert len(rx.read_pattern(path).tof) == 400


def test_an_undeclared_reel_beside_raw_events_still_reads(tmp_path):
    """The search reads it with its warning, as it did before the refusal."""
    tt = np.linspace(10.0, 60.0, 300)
    path = write_raw_spallation(tmp_path / "bare.nxs", "events")
    with h5py.File(path, "a") as f:
        f["reduced/tth"], f["reduced/counts"] = tt, np.full((4, 300), 9)
    data, found = _read(path, scan=0)
    assert len(data.two_theta) == 300
    assert "PATTERN_X_AXIS_ASSUMED" in [d.code for d in found]


def test_a_fault_in_a_focused_pattern_is_the_one_named_beside_raw_events(tmp_path):
    """A d-spacing axis keeps its own refusal: the pattern is there, on the wrong axis."""
    x = np.linspace(0.5, 3.0, 400)
    path = write_raw_spallation(tmp_path / "d.nxs", "events",
                                focused=("d", "angstrom", x, np.full(400, 7.0)))
    with pytest.raises(ValueError, match="a d-spacing"):
        rx.read_pattern(path)
