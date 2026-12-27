"""The pattern readers: dispatch, the option vocabulary, and what they repair.

Three things are asserted here that nothing else can see once a file is read.

**A repair is only allowed where it can be reported.**  Root CLAUDE.md's rule is
that a silent correction is a reader's to make, and only where the deviation is
a *report* rather than a *contradiction*.  ``ascending`` is that rule applied to
2θ ordering, and the tests below are one per row of its table — including the
two rows that **raise**, which are the load-bearing half: a file whose ranges are
stitched or whose duplicate points disagree has more than one defensible reading,
and picking one silently is exactly what this package refuses.

**A dropped reader option is not the same as a typo'd one.**  The first is
normal (a form carries a value across a change of file) and is reported; the
second is a caller error and raises.  Both are ``reader_options_for``'s.

**A sniff is bounded.**  ``head`` reads a fixed prefix, so the cost of asking ten
formats "is this yours?" does not scale with the pattern.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.io.formats import (
    METADATA_KEYS,
    PATTERN_FORMATS,
    head,
    metadata,
    require_scan,
)
from rietx.io.formats.base import (
    PatternFormat,
    ScanInfo,
    ScanNotChosen,
    ascending,
    reader_options_for,
)
from rietx.io.readers import identify_format, list_scans


def write_xy(path, tt, y, sig=None):
    rows = ([f"{a} {b}" for a, b in zip(tt, y)] if sig is None
            else [f"{a} {b} {c}" for a, b, c in zip(tt, y, sig)])
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return path


# ----------------------------------------------------------------- ascending
def test_a_scan_stored_high_to_low_is_reversed_and_says_so(tmp_path):
    """The same measurement, stored backwards — reversing loses nothing.

    Several vendor formats write a scan measured high→low, and ``PatternData``
    requires strictly increasing 2θ, so before this the file simply did not
    open.  The reversal is a *report*: no datum is invented, dropped or chosen.
    """
    p = write_xy(tmp_path / "down.xy", [30.0, 20.0, 10.0], [3.0, 2.0, 1.0])
    notes: list = []
    data = rx.read_pattern(p, diagnostics=notes)

    assert data.two_theta == [10.0, 20.0, 30.0]
    assert data.intensity == [1.0, 2.0, 3.0]     # carried with its own 2θ
    assert [d.code for d in notes] == ["PATTERN_SCAN_REVERSED"]
    # and with no list to report into it still reads: the channel is optional
    assert rx.read_pattern(p).two_theta == [10.0, 20.0, 30.0]


def test_the_esd_column_is_reversed_with_the_points_it_belongs_to(tmp_path):
    """σ is per point, so a reversal that moved only 2θ and y would silently
    re-pair every weight with the wrong channel — invisible in every plot."""
    p = write_xy(tmp_path / "down.xye", [3.0, 2.0, 1.0], [30.0, 20.0, 10.0],
                 [3.3, 2.2, 1.1])
    data = rx.read_pattern(p)
    assert data.two_theta == [1.0, 2.0, 3.0]
    assert data.sigma == [1.1, 2.2, 3.3]


def test_a_repeated_point_with_the_same_intensity_is_dropped(tmp_path):
    """A format artefact: the repeat carries no measurement the first lacks."""
    p = write_xy(tmp_path / "dup.xy", [10.0, 20.0, 20.0, 30.0],
                 [1.0, 2.0, 2.0, 3.0])
    notes: list = []
    data = rx.read_pattern(p, diagnostics=notes)

    assert data.two_theta == [10.0, 20.0, 30.0]
    assert [d.code for d in notes] == ["PATTERN_DUPLICATE_POINTS"]


def test_a_repeated_point_with_a_different_intensity_is_refused(tmp_path):
    """A contradiction, not a report — and the difference is the whole rule.

    Averaging the two invents a datum that was never measured; dropping one
    picks a measurement arbitrarily.  Both are choices the caller has to make,
    so the reader names the 2θ and stops.
    """
    p = write_xy(tmp_path / "clash.xy", [10.0, 20.0, 20.0, 30.0],
                 [1.0, 2.0, 7.0, 3.0])
    with pytest.raises(ValueError, match=r"20.*appears twice"):
        rx.read_pattern(p)


def test_stitched_ranges_are_refused_rather_than_sorted_or_concatenated(tmp_path):
    """GSAS-II concatenates, which mixes two step sizes and two counting times
    into one weighting regime.  Here the three readings are three different
    measurements and choosing between them is the caller's."""
    p = write_xy(tmp_path / "stitch.xy", [10.0, 11.0, 12.0, 10.5, 11.5],
                 [1.0, 2.0, 3.0, 4.0, 5.0])
    with pytest.raises(ValueError, match="does not run in one direction"):
        rx.read_pattern(p)


def test_the_scan_option_is_named_only_by_a_format_that_has_one(tmp_path):
    """Telling someone to select a scan in a file that cannot hold several is a
    wrong instruction, not a vague one — so ``ascending`` takes the format."""
    tt, y = [10.0, 11.0, 10.5], [1.0, 2.0, 3.0]
    # named, not indexed: ``PATTERN_FORMATS[-1]`` meant ``xy`` until WP-1407 put
    # a refusal below it, and this case wants a single-scan *reader*
    single_scan = next(f for f in PATTERN_FORMATS if f.name == "xy")
    with pytest.raises(ValueError) as plain:
        ascending(tt, y, path=tmp_path / "a.xy", fmt=single_scan)
    assert "scan=" not in str(plain.value)

    multi = PatternFormat(
        name="multi", title="Multi", extensions=(), sniff="", sigma="",
        matches=lambda p: False, read=lambda p: None, options=("scan",))
    with pytest.raises(ValueError, match="name one with scan="):
        ascending(tt, y, path=tmp_path / "a.multi", fmt=multi)


def test_a_non_constant_step_is_neither_repaired_nor_refused(tmp_path):
    """SRM 660c is 24 stitched *regions* of differing step and is entirely
    legal; only the *direction* is a question the reader may ask."""
    p = write_xy(tmp_path / "vary.xy", [10.0, 10.1, 10.3, 10.6, 11.0],
                 [1.0, 2.0, 3.0, 4.0, 5.0])
    notes: list = []
    data = rx.read_pattern(p, diagnostics=notes)
    assert len(data.two_theta) == 5 and notes == []


def test_every_registered_reader_passes_through_the_same_policy():
    """One helper, not a rule restated per format — otherwise the fourth reader
    is the one that quietly sorts instead of refusing."""
    import inspect

    from rietx.io.formats import chi, gsas, pdcif, ras, xy

    for module in (chi, gsas, pdcif, ras, xy):
        body = inspect.getsource(module)
        assert "ascending(" in body, f"{module.__name__} does not use ascending()"
        assert "diagnostics" in body


def test_the_axis_policy_is_one_function_and_one_code():
    """The same rule for the *other* thing four readers now decide.

    Factored at the fourth consumer, which is where ``io/CLAUDE.md`` said the
    trigger was: the three-way verdict (read / refuse / assume-and-say-so) is
    ``base.check_axis`` and the code is ``PATTERN_X_AXIS_ASSUMED``.  What is
    deliberately *not* shared is the classifying — four formats state their axis
    in four shapes — so this asserts the policy, not the vocabularies.
    """
    import inspect
    import re

    from rietx.io.formats import base, chi, ras, uxd

    emits = re.compile(r'code\s*=\s*"[A-Z_]*X_AXIS_ASSUMED"')
    for module in (chi, ras, uxd):
        body = inspect.getsource(module)
        assert "check_axis(" in body, f"{module.__name__} decides an axis alone"
        assert not emits.search(body), (
            f"{module.__name__} spells its own axis code; there is one, and it "
            "lives in base.check_axis")
    assert inspect.getsource(base).count('code="PATTERN_X_AXIS_ASSUMED"') == 1


# ------------------------------------------------------------- reader options
def test_an_option_this_format_does_not_take_is_dropped_but_reported(tmp_path):
    """A UI carries a value across a change of file and that is normal; an API
    caller who passed it believed they had selected something."""
    p = write_xy(tmp_path / "plain.xy", [10.0, 20.0], [1.0, 2.0])
    notes: list = []
    rx.read_pattern(p, block="_meas", diagnostics=notes)

    assert [d.code for d in notes] == ["READER_OPTION_IGNORED"]
    assert notes[0].where == ["block"] and notes[0].level == "info"


def test_an_option_no_format_takes_is_a_typo_and_raises(tmp_path):
    p = write_xy(tmp_path / "plain.xy", [10.0, 20.0], [1.0, 2.0])
    with pytest.raises(ValueError, match="unknown reader option 'blcok'"):
        rx.read_pattern(p, blcok="_meas")


def test_none_means_unspecified_rather_than_a_value():
    """``read_pattern(p, block=None)`` still reads the first block that parses,
    which is what every caller threading an absent setting through relies on."""
    pdcif = next(f for f in PATTERN_FORMATS if f.name == "pdcif")
    assert reader_options_for(pdcif, {"block": None}) == {}
    assert reader_options_for(pdcif, {"block": "_meas"}) == {"block": "_meas"}


def test_an_int_option_arrives_as_an_int_however_it_was_stored():
    """``DataRef.options`` is dict[str, str], so a scan round-trips through a
    project as "2" and has to reach the reader as the integer 2."""
    from rietx.io.formats.base import ReaderOption

    assert ReaderOption(name="scan", kind="int", help="").coerce("2") == 2
    with pytest.raises(ValueError, match="scan= takes an integer"):
        ReaderOption(name="scan", kind="int", help="").coerce("first")


def test_no_scan_named_in_a_file_of_several_is_refused_listing_them(tmp_path):
    """Which scan is the pattern is a choice the file cannot make, so a read
    with no ``scan=`` stops and lists each scan's range and step (WP-2006,
    § Rulings 23).  The listing is asked for only on the refusal."""
    listing = [ScanInfo(index=0, label="survey", n_points=3501,
                        two_theta_range=(10.0, 80.0)),
               ScanInfo(index=1, label="slow rescan", n_points=201,
                        two_theta_range=(28.0, 30.0))]
    asked: list = []

    def scans():
        asked.append(1)
        return listing

    with pytest.raises(ScanNotChosen) as refused:
        require_scan(2, None, path=tmp_path / "m.ras", scans=scans)
    assert isinstance(refused.value, ValueError)   # every reader catch still holds
    assert refused.value.scans == listing
    message = str(refused.value)
    assert "m.ras holds 2 scans and none was named" in message
    assert "scan=0: 10–80°, step 0.02°, 3501 points, survey" in message
    assert "scan=1: 28–30°, step 0.01°, 201 points, slow rescan" in message

    asked.clear()
    require_scan(2, 1, path=tmp_path / "m.ras", scans=scans)      # chosen
    require_scan(1, None, path=tmp_path / "m.ras", scans=scans)   # only one
    assert asked == []


# ---------------------------------------------------------------------- chi
def write_chi(path, x_label, tt, y, *, declared=None, n_datasets=1):
    count = len(tt) if declared is None else declared
    head_lines = [path.stem + ".tif", x_label, "Intensity",
                  f"       {count}" + (f"  {n_datasets}" if n_datasets else "")]
    rows = [f"  {a:.6f}  {b:.6f}" for a, b in zip(tt, y)]
    path.write_text("\n".join(head_lines + rows) + "\n", encoding="utf-8")
    return path


def test_the_chi_point_count_line_is_no_longer_read_as_a_data_point(tmp_path):
    """The regression this reader exists for.

    ``.chi`` line 4 is ``<npoints> [<ndatasets>]``, and ``2000 1`` is a
    perfectly good pair of floats — so the ASCII-column fallback appended it as
    a point at x = 2000, y = 1.  A phantom datum thousands of degrees outside
    the pattern, which survives every plot and quietly widens the fitted range.
    """
    tt = [10.0, 10.01, 10.02]
    p = write_chi(tmp_path / "ceo2.chi", "2-Theta Angle (Degrees)", tt,
                  [1.0, 2.0, 3.0], n_datasets=1)

    assert identify_format(p).name == "chi"
    data = rx.read_pattern(p)
    assert data.two_theta == tt              # three points, not four
    assert 3.0 not in data.two_theta         # the count line is not a datum

    # and the fallback really would have taken it: the same bytes, read as xy
    from rietx.io.formats.xy import read_xy
    assert len(read_xy(p).two_theta) == len(tt) + 1


@pytest.mark.parametrize("label,what", [
    ("q (nm^-1)", "scattering vector"),
    ("Q_A^-1", "scattering vector"),
    ("d (Angstrom)", "d-spacing"),
    ("d-spacing", "d-spacing"),
    ("2th_rad", "radians"),
    (r"Scattering angle $2\theta$ ($rad$)", "radians"),
    ("r_mm", "detector coordinate"),
    ("Azimuthal Angle (Degrees)", "azimuth"),
])
def test_an_axis_that_is_recognisably_not_two_theta_is_refused(tmp_path, label, what):
    """Reading a q axis as 2θ gives a confident wrong cell from values that
    parse perfectly — the exact failure class this package refuses.  The
    conversion needs a wavelength the file does not carry, so inventing one
    would be worse than declining."""
    p = write_chi(tmp_path / "int.chi", label, [1.0, 2.0], [1.0, 2.0])
    with pytest.raises(ValueError) as exc:
        rx.read_pattern(p)
    assert repr(label) in str(exc.value) and what in str(exc.value)


def test_a_two_theta_label_wins_over_the_d_in_degrees(tmp_path):
    """"2-Theta Angle (Degrees)" must not be read as a d axis by its own
    spelling — which is why the 2θ recogniser is consulted first."""
    p = write_chi(tmp_path / "ok.chi", "2-Theta Angle (Degrees)", [1.0, 2.0],
                  [1.0, 2.0])
    notes: list = []
    rx.read_pattern(p, diagnostics=notes)
    assert notes == []


def test_an_unrecognisable_axis_is_read_as_two_theta_and_says_so(tmp_path):
    """Unrecognisable is not the same as recognisably wrong: most files really
    are 2θ, so this reads — but the assumption is stated, with the label."""
    p = write_chi(tmp_path / "odd.chi", "Angle", [1.0, 2.0], [1.0, 2.0])
    notes: list = []
    data = rx.read_pattern(p, diagnostics=notes)

    assert [d.code for d in notes] == ["PATTERN_X_AXIS_ASSUMED"]
    assert "'Angle'" in notes[0].message
    assert data.metadata["x_label"] == "Angle"   # verbatim, never normalised


def _pyfai(path, unit, x, y, *, heading=None):
    """pyFAI's ``save1D`` layout (``pyFAI/io/integration_writer/default.py``):
    ``#`` lines on the geometry, the file's own name, the column heading."""
    lines = ["# == pyFAI calibration ==", "# Distance Sample to Detector: 0.2 m",
             "# Wavelength: 7.000000e-11 m", "# Mask applied: False",
             "# Polarization factor: None", "# Normalization factor: 1.0",
             f"# --> {path.name}",
             heading or f"#{unit:>14}  {'I':>14}  {'sigma':>14}"]
    lines += [f"{a:14.6e}  {b:14.6e} {b ** 0.5:14.6e}" for a, b in zip(x, y)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


@pytest.mark.parametrize("unit, what", [
    ("q_nm^-1", "scattering vector"), ("q_A^-1", "scattering vector"),
    ("2th_rad", "radians"), ("r_mm", "detector coordinate"),
    ("d_A", "d-spacing"), ("d*2_A^-2", "1/d²"),
    ("log10(q.m)_None", "scattering vector"), ("chi_deg", "azimuth"),
])
def test_a_pyfai_text_file_not_in_two_theta_is_refused(tmp_path, unit, what):
    """Q is the default unit of pyFAI's ``integrate1d``, and its text file was
    read as 2θ with no message: a peak at 20° was read at 31.17°."""
    x = np.linspace(7.8, 61.4, 50)
    p = _pyfai(tmp_path / "int.dat", unit, x, np.full(50, 100.0))
    with pytest.raises(ValueError, match="column heading") as exc:
        rx.read_pattern(p)
    assert repr(unit) in str(exc.value) and what in str(exc.value)


def test_a_pyfai_text_file_in_degrees_reads_and_an_unknown_unit_says_so(tmp_path):
    x, y = np.linspace(5.0, 40.0, 50), np.arange(50.0) + 100.0
    notes: list = []
    data = rx.read_pattern(_pyfai(tmp_path / "a.dat", "2th_deg", x, y),
                           diagnostics=notes)
    assert notes == [] and data.two_theta[-1] == 40.0

    # pyFAI 2025.12 to 2026.9 write the heading's format string where the file
    # has a σ column, so the unit is in no line of the file
    lost = "#{str(dim1_unit):14s}  {'I':14s}  {'sigma':14s}"
    for heading, unit in ((lost, "dim1_unit"), (None, "qip_nm^-1")):
        notes = []
        rx.read_pattern(_pyfai(tmp_path / "b.dat", "qip_nm^-1", x, y,
                               heading=heading), diagnostics=notes)
        assert [d.code for d in notes] == ["PATTERN_X_AXIS_ASSUMED"]
        assert unit in notes[0].message
        # the caller's word settles an unreadable heading
        notes = []
        rx.read_pattern(tmp_path / "b.dat", axis="two_theta", diagnostics=notes)
        assert notes == []


@pytest.mark.parametrize("heading, what", [
    ("# Q (1/A)  I", "scattering vector"), ("Q[nm-1],I(q)", "scattering vector"),
    ("# d-spacing (A) I", "d-spacing"), ("# 2theta (rad)", "radians"),
    ("# Q (1/A)", "scattering vector"), ("# d [Å]", "d-spacing"), ("# d / Å, I", "d-spacing"),
    ("# Q\tI\n# 1/A\tcounts", "scattering vector"),
    ("# theta I", None), ("# Position\tCounts", None),
])
def test_a_column_heading_states_the_axis(tmp_path, heading, what):
    p = tmp_path / "h.xy"
    p.write_text(heading + "\n1.0 10\n1.1 12\n1.2 11\n", encoding="utf-8")
    notes: list = []
    if what is None:
        rx.read_pattern(p, diagnostics=notes)
        assert "PATTERN_X_AXIS_ASSUMED" in [d.code for d in notes]
        return
    with pytest.raises(ValueError, match=what):
        rx.read_pattern(p, diagnostics=notes)
    with pytest.raises(ValueError, match="contradict"):
        rx.read_pattern(p, axis="two_theta")


@pytest.mark.parametrize("header", [
    "# 2theta I", "# 2Theta (deg), Intensity (counts)", "# x y", "# Angle Intensity",
    "# Raw counts", "# Q range 1 to 5 A-1, I think", "# Sample (batch 3)",
    "# D", "# Q", "# D (batch 3)", "# chi",
    "# d = 1.54 I = 100", "/*\n# PWDR a.xye Bank 1\n*/",
    "# Q was not used\n# 2theta  I  esd",
])
def test_a_heading_in_two_theta_and_prose_above_the_data_read_in_silence(
        tmp_path, header):
    p = tmp_path / "h.xy"
    p.write_text(header + "\n10.0 10\n10.1 12\n10.2 11\n", encoding="utf-8")
    notes: list = []
    assert rx.read_pattern(p, diagnostics=notes).two_theta == [10.0, 10.1, 10.2]
    assert notes == []


def test_the_count_gate_is_what_keeps_an_xy_with_a_prose_header_out(tmp_path):
    """The shape gate alone is not decisive — a three-line prose header over a
    lone integer passes it — so where neither the suffix nor line 2 says
    ``.chi``, line 4's own claim is checked against the rows that follow.  That read is O(N) and is the one stated exemption to the
    bounded-head rule; it runs only behind the shape gate."""
    tt, y = [10.0, 10.01, 10.02], [1.0, 2.0, 3.0]
    honest = write_chi(tmp_path / "real.chi", "2-Theta", tt, y)
    lying = write_chi(tmp_path / "prose.xy", "measured on Monday", tt, y, declared=999)

    assert identify_format(honest).name == "chi"
    assert identify_format(lying).name == "xy"   # falls through, as it should


def _declares(kind, n, held):
    """``held`` of ``n`` declared points, 10° on by 0.02°, in ``kind``'s layout."""
    x = [10.0 + 0.02 * i for i in range(held)]
    y = [100 + i % 7 for i in range(held)]
    if kind == "chi":
        return ".chi", "i.tif\n2-Theta Angle (Degrees)\nIntensity\n %d\n" % n + "".join(
            f" {a:.6e} {b:.6e}\n" for a, b in zip(x, y))
    if kind.startswith("uxd"):
        width = int(kind[3:])
        return ".uxd", ("_FILEVERSION=2\n_DRIVE='COUPLED'\n_STEPTIME=1.0\n"
                        f"_STEPSIZE=0.02\n_START=10.0\n_STEPCOUNT={n}\n_COUNTS\n") + "".join(
            "  ".join(map(str, y[i:i + width])) + "\n" for i in range(0, held, width))
    bank = f"title\nBANK 1 {n} {n} CONS 1000.00 2.0 0 0 {kind.upper()}\n"
    if kind == "fxye":
        return ".fxye", bank + "".join(
            f"{100 * a:15.6f}{b:15.4f}{b ** .5:12.5f}\n" for a, b in zip(x, y))
    per, cell = {"std": (10, lambda b: f" 1{b:6d}"),
                 "esd": (5, lambda b: f"{b:8.1f}{b ** .5:8.2f}")}[kind]
    return ".gsas", bank + "".join("".join(map(cell, y[i:i + per])) + "\n"
                                   for i in range(0, held, per))


@pytest.mark.parametrize("kind", ["chi", "uxd10", "uxd8", "fxye", "std", "esd"])
def test_a_file_holding_fewer_points_than_it_declares_says_so(tmp_path, kind):
    """A copy cut short was read as a whole pattern with no message.

    1003 is a multiple of neither row length, so the last row is a short one: a
    whole ``.uxd`` of 1003 counts, 8 to a line, read as 378 points at wrong 2θ.
    """
    for held in (1003, 500):
        suffix, text = _declares(kind, 1003, held)
        p = tmp_path / f"{kind}{held}{suffix}"
        p.write_text(text, encoding="utf-8")
        notes: list = []
        data = rx.read_pattern(p, diagnostics=notes)
        # an ESD bank pads its last record with zero pairs, cut at the count
        assert len(data.intensity) == held
        assert data.two_theta[-1] == pytest.approx(10.0 + 0.02 * (held - 1))
        if held == 1003:
            assert notes == []
        else:
            assert [(d.code, d.value) for d in notes] == [("PATTERN_FEWER_POINTS_THAN_DECLARED", 503.0)]
            assert "declares 1003 points" in notes[0].message


def test_a_chi_cut_short_keeps_its_axis_and_its_sigma(tmp_path):
    """A cut ``.chi`` fell to the text reader, which read Q as 2θ in silence."""
    rows = "".join(f" {1 + .01 * i:.6e} 1.0e+02 1.0e+01\n" for i in range(50))
    for name, tail in (("q.chi", ""), ("q.txt", "")):
        p = tmp_path / name
        p.write_text("i.tif\nQ (Inverse Nanometres)\nIntensity\n 1000\n" + rows + tail,
                     encoding="utf-8")
        assert identify_format(p).name == "chi"
        with pytest.raises(ValueError, match="scattering vector"):
            rx.read_pattern(p)
    rows = rows.replace("1.0e+01", "9.0e+00", 1)      # not one σ on every point
    for tail in (" 1.5", " 1.500000e+00 1.0e+02", " 1.500000e+00 1.0e"):
        p = tmp_path / "t.chi"
        p.write_text("i.tif\n2-Theta\nIntensity\n 1000\n" + rows + tail, encoding="utf-8")
        notes: list = []
        data = rx.read_pattern(p, diagnostics=notes)
        assert len(data.intensity) == 50 and data.sigma[-1] == 10.0
        assert [d.code for d in notes] == ["PATTERN_FEWER_POINTS_THAN_DECLARED"]


# ---------------------------------------------------------------------- dif
PEAK_LIST = """\
Quartz, SiO2
  D-SPACING   INTENSITY   H  K  L
     4.25510      16.29    1  0  0
     3.34350     100.00    1  0  1
     2.45680       9.15    1  1  0
     2.28150       8.09    1  0  2
     2.23670       4.29    1  1  1
"""


def test_a_peak_list_is_refused_by_name_rather_than_refined_against(tmp_path):
    """~30 delta functions are not a profile, and Rwp will not say so.

    The ASCII fallback reads a ``.dif`` perfectly happily; the refinement that
    follows fits every background coefficient, every width and every scale to a
    picture of a diffractogram.  So the file is claimed *in order to be
    declined*, and the refusal names what to do instead.
    """
    p = tmp_path / "quartz.dif"
    p.write_text(PEAK_LIST, encoding="utf-8")

    fmt = identify_format(p)
    assert fmt.name == "dif_peaklist" and fmt.refuses
    with pytest.raises(ValueError) as exc:
        rx.read_pattern(p)
    assert "quartz.dif" in str(exc.value) and "peak list" in str(exc.value)
    assert "index_pattern" in str(exc.value)   # the tool that does take positions


def test_the_evidence_is_the_hkl_columns_not_the_suffix(tmp_path):
    """A real profile someone named ``.dif`` still opens: the suffix is a
    filename and the Miller indices are the format."""
    p = tmp_path / "actually_a_scan.dif"
    p.write_text("\n".join(f"{10 + i * 0.02:.4f} {i}" for i in range(60)),
                 encoding="utf-8")

    assert identify_format(p).name == "xy"
    assert len(rx.read_pattern(p).two_theta) == 60


def test_a_peak_list_under_another_suffix_is_not_claimed(tmp_path):
    """The converse, stated so the pair is symmetric: matching needs *both*, so
    this reader cannot start claiming ASCII files with integer columns."""
    p = tmp_path / "quartz.txt"
    p.write_text(PEAK_LIST, encoding="utf-8")
    assert identify_format(p).name != "dif_peaklist"


def test_a_refusal_is_an_entry_in_capabilities_not_a_side_table():
    """``reader_formats`` would mean two things if refusals lived elsewhere; the
    field says which an entry is, so a client can tell "we can open this" from
    "we know what this is and it is the wrong kind of file"."""
    caps = rx.capabilities()
    by_name = {r.name: r for r in caps.reader_formats}
    assert by_name["dif_peaklist"].refuses
    assert all(by_name[f.name].refuses is None
               for f in PATTERN_FORMATS if f.refuses is None)


@pytest.mark.parametrize("rows, claimed", [(0, False), (1, False), (2, False),
                                            (3, True), (60, True)])
def test_a_dif_is_a_peak_list_from_its_third_hkl_row(tmp_path, rows, claimed):
    """``dif._MIN_ROWS``, from both sides.  A scan may open with a line or two
    of numbers that read as a reflection row (start, stop, three integers); it
    still opens, and those lines are dropped and named.  A table of three
    reflections has no such reading, whatever stands around it."""
    from rietx.io.formats.dif import looks_dif

    scan = "".join(f"{10 + 0.02 * i:.2f} {500 + i % 7}\n" for i in range(60))
    p = tmp_path / "s.dif"
    p.write_text("10.0 11.18 0 1 2\n" * rows + scan, encoding="utf-8")
    assert looks_dif(p) is claimed
    if claimed:
        with pytest.raises(ValueError, match="peak list"):
            rx.read_pattern(p)
        return
    notes: list = []
    data = rx.read_pattern(p, diagnostics=notes)
    assert len(data.two_theta) == 60 and data.two_theta[0] == 10.0
    assert [d.code for d in notes] == ["PATTERN_ROWS_DROPPED"] * bool(rows)


def test_three_hkl_rows_are_the_shortest_whole_table_and_no_scan_has_one():
    """Where ``dif._MIN_ROWS`` sits.  Below it is what a scan shows by accident;
    at it is the whole table of a cubic metal under Cr Kα, three lines.
    Diamond there holds two, so its table without column names opens as a scan."""
    from rietx.crystallography.symmetry import generate_reflections
    from rietx.io.formats.dif import _HKL_ROW, _MIN_ROWS

    def lines(symbol, a):
        return len(generate_reflections(symbol, (a, a, a, 90.0, 90.0, 90.0),
                                        2.28970, 180.0).hkl)

    metals = {("I m -3 m", 2.8665): 3, ("I m -3 m", 3.024): 3,      # Fe, V
              ("I m -3 m", 3.165): 3, ("F m -3 m", 3.524): 3}       # W, Ni
    assert {key: lines(*key) for key in metals} == metals
    assert min(metals.values()) == _MIN_ROWS
    assert lines("F d -3 m:1", 3.567) == 2                          # diamond

    # measured column scans, by laboratory: none has a line that reads as one
    scans = {"APS 11-BM": "11BM_*.xy*", "ILL D1B": "d1b_co3o4_quench/*.dat",
             "ILL D1B, GSAS-II": "gsas2_d1b_ba6co6.xye",
             "HFIR HB-2A": "gsas2_hb2a_*.dat", "LLB G4.1": "llb_g41_*.xy",
             "CPD round robin": "qarr/*.prn", "X'Pert": "srm1976a_*.xy"}
    for lab, pattern in scans.items():
        files = sorted(DATA.glob(pattern))
        assert files, lab
        for p in files:
            text = p.read_text(encoding="utf-8", errors="replace")
            assert not any(map(_HKL_ROW.match, text.splitlines())), p.name


# --------------------------------------------------------------- counts test
@pytest.mark.parametrize("stored", ["float32", "4 decimals"])
@pytest.mark.parametrize("t", [0.31, 1.0, 10.0])
def test_a_rate_is_read_back_as_counts_through_its_storage(stored, t):
    """``INTEGRAL_TOL`` covers what storing a rate does to ``y·t``.  A 4-byte
    float is off by 6e-8 of itself, so 1e4 counts come back within 6e-4; four
    printed decimals are off by 5e-5·t, 5e-4 at 10 s."""
    from rietx.io.formats.base import integral, sigma_by_arithmetic

    counts = np.arange(10_001, dtype=np.float64)
    rate = counts / t
    rate = (rate.astype(np.float32).astype(np.float64) if stored == "float32"
            else np.round(rate, 4))
    assert integral(rate * t)
    notes: list = []
    sigma = sigma_by_arithmetic(rate, t, "cps", path="r.raw", diagnostics=notes)
    assert notes == []
    if t != 1.0:      # at one second the stored values are the counts
        assert sigma == pytest.approx(np.sqrt(np.maximum(rate * t, 1.0)) / t)


def test_a_scale_that_is_no_counting_time_never_reads_as_counts():
    """The other side of ``INTEGRAL_TOL``: a scan of 1000 points or more times a
    factor that is no whole number leaves some point off an integer by ten
    times as much or more (0.033 at 3 counts and a real `.ras`'s 84.3047 for
    84), and σ is then withheld aloud, never derived from the wrong count.

    A strong rate stored in 4 bytes fails the same way: from about 2e4 counts
    the storage alone passes 1e-3, so the true time does not verify either, and
    so does a rate printed to four decimals over more than about 20 s."""
    from rietx.io.formats.base import INTEGRAL_TOL, integral, sigma_by_arithmetic

    rng = np.random.default_rng(2006)
    for level in (3, 100, 10_000):
        counts = rng.poisson(level, 1000).astype(np.float64)
        for factor in (0.5, 1.25, 0.31, 84.3047 / 84.0, np.pi, 100.0 / 3.0):
            y = counts * factor
            assert not integral(y), (level, factor)
            assert np.abs(y - np.round(y)).max() > 10 * INTEGRAL_TOL
    # four decimals hold a rate to 5e-5, which 20 s turns into the bar
    slow = np.round(np.arange(1000, 2000) / 97.0, 4)
    strong = np.full(1000, 1e5) + np.arange(1000)
    rate = (strong / 0.31).astype(np.float32).astype(np.float64)
    for y, t in ((counts * 0.31, 0.31), (rate, 0.31), (slow, 97.0)):
        notes: list = []
        assert sigma_by_arithmetic(y, t, "cps", path="r.raw",
                                   diagnostics=notes) is None
        assert [d.code for d in notes] == ["PATTERN_INTENSITY_SCALED"]


@pytest.mark.slow
def test_the_sniff_window_decides_no_committed_file(monkeypatch):
    """``HEAD_BYTES`` bounds what a dispatch costs and no committed file's
    reader rests on it: an eighth of the window and eight times it claim every
    file under tests/data alike, the notes, scripts and archives aside.  What a file may put before its
    evidence is bounded by the two tests that place it 6 kB and 32 kB in."""
    import importlib
    import pkgutil

    import rietx.io.formats as formats
    import rietx.io.projects as projects
    from rietx.io import readers
    from rietx.io.formats import base
    from rietx.io.projects import registry

    modules = [importlib.import_module(m.name) for package in (formats, projects)
               for m in pkgutil.iter_modules(package.__path__, package.__name__ + ".")]
    modules += [formats, projects, readers]
    real, window = base.head, base.HEAD_BYTES
    readers_of_head = [m for m in modules if getattr(m, "head", None) is real]
    holders = [m for m in modules if hasattr(m, "HEAD_BYTES")]
    assert base in readers_of_head and registry in readers_of_head

    data = Path(__file__).parent / "data"
    files = [p for p in sorted(data.rglob("*")) if p.is_file()
             and p.suffix not in (".md", ".py", ".npz", ".json", ".pov")]
    assert sum(p.stat().st_size > window for p in files) > 50

    def claims(size):
        def bounded(path, n=None):
            return real(path, size if n is None else n)

        out = {}
        with monkeypatch.context() as mp:
            for m in readers_of_head:
                mp.setattr(m, "head", bounded)
            for m in holders:
                mp.setattr(m, "HEAD_BYTES", size)
            for p in files:
                for identify in (readers.identify_format,
                                 registry.identify_project_format):
                    try:
                        found = identify(p).name
                    except ValueError:
                        found = None
                    out[str(p.relative_to(data)), identify.__name__] = found
        return out

    here = claims(window)
    assert len({v for v in here.values()}) > 10
    assert claims(window // 8) == here == claims(window * 8)
    # and the comparison can see a window that is too small
    assert claims(1024) != here


# --------------------------------------------------------------------- head
def test_the_head_read_is_bounded_and_reports_the_mark(tmp_path):
    """A sniff may not cost O(file): the predecessor decoded a whole file and
    then sliced the head off it, once per registered format."""
    from rietx.io.formats.base import HEAD_BYTES

    p = tmp_path / "big.xy"
    p.write_text("BANK 1\n" + "0.0 1.0\n" * 40_000, encoding="utf-8")
    assert p.stat().st_size > 4 * HEAD_BYTES
    h = head(p)
    assert len(h.raw) == HEAD_BYTES and h.encoding == "utf-8" and h.bom is False
    assert h.text.startswith("BANK 1")


@pytest.mark.parametrize("mark,codec", [
    (b"\xef\xbb\xbf", "utf-8-sig"),
    (b"\xff\xfe", "utf-16"),
    (b"\xfe\xff", "utf-16"),
])
def test_a_byte_order_mark_names_the_codec_and_strips_itself(tmp_path, mark, codec):
    """Load-bearing beyond the encoding: ASCII-range UTF-16LE is *valid* UTF-8
    with interleaved NULs, so the mark is what will separate a Windows vendor
    export from a binary file when ``xy`` stops being total."""
    body = "BANK 1"
    raw = mark + (body.encode("utf-16-le") if mark == b"\xff\xfe"
                  else body.encode("utf-16-be") if mark == b"\xfe\xff"
                  else body.encode("utf-8"))
    p = tmp_path / "marked.txt"
    p.write_bytes(raw)
    h = head(p)
    assert h.encoding == codec and h.bom is True
    assert h.text == body          # the mark itself is not part of the text


def test_head_is_not_cached_because_restage_re_reads_the_same_path(tmp_path):
    """A path-keyed cache would be a correctness hazard for exactly the file a
    user just replaced — which is what the GUI's restage does."""
    p = tmp_path / "same.xy"
    p.write_text("first\n", encoding="utf-8")
    assert head(p).text.startswith("first")
    p.write_text("second\n", encoding="utf-8")
    assert head(p).text.startswith("second")


# ----------------------------------------------------------------- dispatch
def test_a_gsas_file_is_claimed_by_content_not_by_suffix(tmp_path):
    """``.raw`` is a GSAS extension *and* Bruker's binary one; the two are held
    disjoint by construction (a BANK record against magic bytes), so the name
    on the file never decides."""
    p = tmp_path / "misnamed.dat"
    p.write_text("BANK 1 3 3 CONS 1000.0 100.0 0 0 STD\n  1  2  3\n",
                 encoding="utf-8")
    assert identify_format(p).name == "gsas"


# --------------------------------------------------------------- gsas ESD
def write_gsas_esd(path: Path, intensities, esds, *, start=5000.0, step=10.0,
                   title="synthetic ESD bank") -> Path:
    """A GSAS ESD bank, packed at the field *positions* the format declares.

    The layout is written **literally** here — eight characters to a field,
    five (intensity, esd) pairs to an 80-column record — and nothing is
    imported from ``rietx.io.formats.gsas``.  A writer that shares its
    constants with the parser can only confirm that the parser agrees with
    itself (`src/rietx/io/CLAUDE.md` § Adding a format), and the whole point
    of this fixture is that the *position* of a field carries meaning the
    whitespace between fields does not.

    ``start`` and ``step`` are centidegrees, as the BANK record's are.
    """
    assert len(intensities) == len(esds)
    fields = [f"{v:8.1f}" for pair in zip(intensities, esds, strict=True)
              for v in pair]
    assert all(len(f) == 8 for f in fields), (
        "a value overflowed its 8-character field, so this fixture would be "
        "testing a file GSAS could not have written")
    while len(fields) % 10:                      # pad the last record, as GSAS does
        fields.append(f"{0.0:8.1f}")
    records = ["".join(fields[i:i + 10]) for i in range(0, len(fields), 10)]
    assert all(len(r) == 80 for r in records)
    path.write_text(
        f"{title}\n"
        f"BANK 1 {len(intensities)} {len(records)} CONS "
        f"{start:.6f} {step:.6f} 0 0 ESD\n" + "\n".join(records) + "\n",
        encoding="utf-8")
    return path


def test_an_esd_intensity_that_fills_its_field_keeps_its_own_number(tmp_path):
    """The bug real APS 11-BM standards patterns exposed, in a synthetic bank.

    An ESD field is eight characters.  An intensity of 100000.0 or more written
    to one decimal fills all eight, so **no separating space is left** and the
    field abuts the esd in front of it: ``11BM_LaB6.raw``'s line 1050 reads
    ``… 64175.2   298.5101641.3   375.8``, and splitting it on whitespace
    yields nine numbers where the record holds ten.  Every channel after that
    point is then shifted — on that file it happened to raise, because two
    decimal points do not parse, but a bank whose values carry no decimal point
    would have fused into a plausible wrong number instead.

    Reading the field by position is what makes the record's own arithmetic
    hold, so that is what is asserted: the numbers back out exactly as written.
    ``tests/data/README.md`` § GSAS ESD records which real files established
    this and why none of them is vendored.
    """
    intensity = [1998.8, 27996.3, 41437.0, 64175.2, 101641.3, 157086.4,
                 224981.5, 999999.9, 287704.3, 42.0]
    esd = [44.7, 167.3, 203.6, 253.3, 318.8, 396.3, 474.3, 1000.0, 536.4, 6.5]
    p = write_gsas_esd(tmp_path / "highcount.gsa", intensity, esd)

    # the fixture really does pack the offending layout, not merely a big
    # number: the record it wrote has no space at that boundary, and so a
    # whitespace split of it loses values.
    record = p.read_text(encoding="utf-8").splitlines()[2]
    assert "253.3101641.3" in record, (
        "this fixture is not packing the fusion it exists for")
    assert len(record.split()) == 9, "the record holds ten fields, not nine"

    d = rx.read_pattern(p)
    assert d.intensity == pytest.approx(intensity, abs=0.0)
    assert d.sigma == pytest.approx(esd, abs=0.0)
    assert d.two_theta == pytest.approx(
        [50.0 + 0.1 * i for i in range(len(intensity))])


def test_an_esd_field_that_is_not_a_number_is_refused_by_name(tmp_path):
    """A positional read can no longer fall back on "whatever splitting gives",
    so the field that does not parse has to say *which* field it was — the
    reader's own boundary, per `src/rietx/io/CLAUDE.md` § Refusals.  ``float``'s
    unaided complaint names neither the file nor the column."""
    p = write_gsas_esd(tmp_path / "corrupt.gsa", [10.0] * 10, [3.0] * 10)
    lines = p.read_text(encoding="utf-8").splitlines()
    lines[2] = lines[2][:16] + "    n/a " + lines[2][24:]
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")

    with pytest.raises(ValueError) as exc:
        rx.read_pattern(p)
    assert "corrupt.gsa" in str(exc.value)
    assert "17-24" in str(exc.value) and "'n/a'" in str(exc.value)


def test_an_esd_value_out_of_its_columns_is_refused_by_name(tmp_path):
    """``1234.5678`` written across the boundary at character 16 is ten values
    by column (1234.56, then 78) and nine by whitespace, so the record states
    two different banks and the reader refuses it.  The PSI HRPT reader's rule
    (``test_a_value_across_a_column_boundary_is_refused``): a token crossing a
    boundary must end on one, which a full-width value fused to its neighbour
    does (``test_an_esd_intensity_that_fills_its_field_keeps_its_own_number``).
    """
    p = write_gsas_esd(tmp_path / "across.gsa", [100.0] * 10, [10.0] * 10)
    lines = p.read_text(encoding="utf-8").splitlines()
    lines[3] = "     1.5 1234.5678      " + "   100.0" * 7
    assert len(lines[3]) == 80
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")

    with pytest.raises(ValueError) as exc:
        rx.read_pattern(p)
    msg = str(exc.value)
    assert msg.startswith("across.gsa: ")
    assert "data record 2 of the ESD bank" in msg
    assert "characters 10-18" in msg and "'1234.5678'" in msg
    assert "1234.56 and 78" in msg


def test_a_project_keeps_the_repairs_in_memory_and_out_of_project_json(tmp_path):
    """They are a deterministic function of bytes + reader + options, and
    ``DataRef`` records all three — so a ``project.json`` field would be a
    second authority.  Putting the repairs in the reader also puts them under
    the fingerprint check, which is what says "a reader change, not a corrupt
    project" if one ever changes."""
    from tests.test_refine_synthetic import perturbed_models

    p = write_xy(tmp_path / "down.xy", [30.0, 20.0, 10.0], [3.0, 2.0, 1.0])
    structure, ins = perturbed_models()
    project = rx.Project.create(tmp_path / "rev.rex", pattern=p,
                                structure=structure, instrument=ins)

    assert [d.code for d in project.data_diagnostics] == ["PATTERN_SCAN_REVERSED"]
    stored = (tmp_path / "rev.rex" / "project.json").read_text(encoding="utf-8")
    assert "PATTERN_SCAN_REVERSED" not in stored
    # …and re-reading reproduces them, because the bytes and the reader did
    assert [d.code for d in rx.Project.open(project.path).data_diagnostics] == [
        "PATTERN_SCAN_REVERSED"]


def test_a_binary_file_is_refused_by_name_rather_than_by_traceback(tmp_path):
    """The failure this seam exists to remove.

    ``xy`` used to be the *total* fallback, so opening a Bruker binary reached
    ``read_text`` and raised a bare ``UnicodeDecodeError`` — a message about
    codecs, from a user who asked to open a diffraction pattern.  Now nothing
    claims it and the refusal names the formats this build does read, built
    from the registry so a format added tomorrow appears in it.

    The bytes here used to *be* a Bruker header, which this build now reads —
    so the case is written as what it always meant: a binary file no registered
    format claims.  A Bruker binary that is merely broken is refused by its own
    reader instead, which is a better message and a different test.

    The **name** moved too, and for the same kind of reason: a binary ``.raw``
    now has its own refusal (six vendors write that suffix), so this case has to
    be a binary file whose suffix claims nothing in order to still reach the
    terminal message.
    """
    p = tmp_path / "d8.dat"
    p.write_bytes(b"\x89PNG\r\n\x1a\n" + bytes(range(256)) * 8)

    with pytest.raises(ValueError) as refusal:
        rx.read_pattern(p)
    message = str(refusal.value)
    assert "d8.dat" in message and "looks binary" in message
    # every **reader**'s title, and no refusal's: a format recognised in order
    # to be declined is not something this build can read, so listing one under
    # "Supported" would contradict the sentence it follows
    for fmt in PATTERN_FORMATS:
        assert (fmt.title in message) is (fmt.refuses is None), fmt.name
    # what made it binary: how many NULs, and where the first one is
    assert "8 of its 2056 bytes are NUL, the first at offset 8" in message


def _fullprof_ins0(nul: bool, wave: int = 0, count_line: bool = True) -> bytes:
    """The issue #1834 layout: ``!`` lines, a start-step-end line, ten counts a line.

    WinPLOTR leaves a NUL in the ``! Initial format:`` comment, so ``nul``
    plants one there, as the deposit's 1.6 K file carries it.  ``wave`` lifts
    every other line of counts, so the first column no longer falls steadily.
    ``count_line=False`` drops the start-step-end line.  The ``Ins = 0`` reader
    then declines the file, and the refusals of WP-2309 (a) and (b) are what a
    caller meets.
    """
    counts = [1000 - 4 * i + (37 * i) % 50 + wave * ((i // 10) % 2)
              for i in range(400)]
    body = "".join(" ".join(f"{c:7d}" for c in counts[i:i + 10]) + "\n"
                   for i in range(0, 400, 10))
    return ("! MAB 200 K\n! Initial format:" + ("\x00" if nul else "")
            + " INSTRM_0\n" + ("  10.000  0.050  29.950\n" if count_line else "")
            + body).encode()


def test_a_nul_in_a_comment_of_a_text_file_is_named_by_offset_and_line(tmp_path):
    """WP-2309 (b): one NUL is the dispatch's binary test, and a text file can
    carry one.  The refusal used to call such a file binary.  It now names the
    NUL's offset and line, shows the line, and says the NUL is the cause."""
    p = tmp_path / "MAB_200K.dat"
    p.write_bytes(_fullprof_ins0(nul=True, count_line=False))

    with pytest.raises(ValueError) as refusal:
        rx.read_pattern(p)
    message = str(refusal.value)

    assert "looks binary" not in message
    assert ("its 3240 bytes hold 1 NUL byte, at offset 29, on line 2 "
            "('! Initial format:\\x00 INSTRM_0')") in message
    assert "delete the NUL and read it again" in message


def test_a_run_of_nuls_in_text_is_named_and_may_be_a_cut_off_write(tmp_path):
    """Zero-filled blocks are also what an interrupted write leaves, so the
    advice to delete the NULs is said with that caution beside it."""
    p = tmp_path / "cut.dat"
    p.write_bytes(b"! title\n10.00 100\n" + b"\x00" * 16 + b"10.10 101\n")

    with pytest.raises(ValueError) as refusal:
        rx.read_pattern(p)
    message = str(refusal.value)

    assert "16 NUL bytes, the first at offset 18, on line 3" in message
    assert "a write that was cut off" in message


def test_a_nul_in_a_classic_mac_text_file_is_named_by_line_too(tmp_path):
    """A file whose lines end in a lone carriage return is text as well."""
    p = tmp_path / "mac.dat"
    p.write_bytes(b"! head\r! Initial format:\x00 X\r"
                  + b"".join(f"{10 + 0.1 * i:.2f} {100 + i}\r".encode()
                             for i in range(20)))

    with pytest.raises(ValueError) as refusal:
        rx.read_pattern(p)
    message = str(refusal.value)

    assert "looks binary" not in message
    assert "on line 2 ('! Initial format:\\x00 X')" in message


def test_utf16_text_without_a_mark_is_named_as_utf16(tmp_path):
    """Every other byte NUL is UTF-16 with no byte-order mark, and deleting the
    NULs is not the advice for it."""
    p = tmp_path / "u16.xy"
    p.write_bytes("".join(f"{10 + 0.1 * i:.2f} {100 + i}\n"
                          for i in range(20)).encode("utf-16-le"))

    with pytest.raises(ValueError) as refusal:
        rx.read_pattern(p)
    message = str(refusal.value)

    assert "UTF-16 text written without a byte-order mark" in message
    assert "delete the NUL" not in message


def test_a_nul_far_along_its_line_stays_inside_the_quoted_line(tmp_path):
    """A long line is cut to fit the message.  The cut keeps the NUL in view,
    since the NUL is what the quote is there to show."""
    p = tmp_path / "long.dat"
    p.write_bytes(b"! " + b"x" * 80 + b"\x00 tail\n"
                  + b"".join(f"{10 + 0.1 * i:.2f} {100 + i}\n".encode()
                             for i in range(20)))

    with pytest.raises(ValueError) as refusal:
        rx.read_pattern(p)
    message = str(refusal.value)

    assert "on line 1 ('…" in message
    assert "xx\\x00 tail')" in message


def test_nuls_on_separate_lines_are_not_called_a_cut_off_write(tmp_path):
    """A write that was cut off leaves a block of NULs.  Two single NULs on
    two comment lines are no such block, so the caution stays out."""
    p = tmp_path / "two.dat"
    p.write_bytes(b"! a\x00\n! b\x00\n"
                  + b"".join(f"{10 + 0.1 * i:.2f} {100 + i}\n".encode()
                             for i in range(20)))

    with pytest.raises(ValueError) as refusal:
        rx.read_pattern(p)
    message = str(refusal.value)

    assert "2 NUL bytes, the first at offset 3, on line 1" in message
    assert "delete the NULs and read it again" in message
    assert "cut off" not in message


def test_the_project_door_names_no_nul_that_did_not_close_it(tmp_path):
    """The project sniffs read past a NUL, so a NUL in a text file is not why
    they declined it.  That door says nothing about such a NUL.  UTF-16 with
    no byte-order mark keeps its remedy there, and a binary file is still
    called binary."""
    from rietx.io.projects import identify_project_format

    text = tmp_path / "notes.txt"
    text.write_bytes(b"! a note\x00\nnothing a refinement program wrote\n")
    with pytest.raises(ValueError) as refusal:
        identify_project_format(text)
    assert "NUL" not in str(refusal.value)

    u16 = tmp_path / "u16.txt"
    u16.write_bytes("! a note\nnothing a refinement program wrote\n"
                    .encode("utf-16-le"))
    with pytest.raises(ValueError) as refusal:
        identify_project_format(u16)
    message = str(refusal.value)
    assert "UTF-16 text written without a byte-order mark" in message
    assert "no text format opened" not in message

    blob = tmp_path / "blob.bin"
    blob.write_bytes(bytes(range(256)) * 4)
    with pytest.raises(ValueError, match=r"it looks binary: 4 of its 1024"):
        identify_project_format(blob)


def test_a_wide_ascending_column_past_180_keeps_the_axis_refusal(tmp_path):
    """Only a falling first column is the width's symptom.  A rising one past
    180° may be a flight time, and the axis refusal says how to declare one."""
    p = tmp_path / "tof4.xy"
    p.write_text("".join(f"{5000 + 10 * i} {100 + i} 10.0 0.5\n"
                         for i in range(50)), encoding="utf-8")

    with pytest.raises(ValueError, match="No scattering angle exceeds 180") as e:
        rx.read_pattern(p)
    assert "axis='tof'" in str(e.value)


@pytest.mark.parametrize("wave, symptom", [
    (300, "does not run in one direction"),   # the order check
    (0, None),                                # reversed, then past 180°
])
def test_rows_of_ten_counts_are_refused_for_their_width(tmp_path, wave, symptom):
    """WP-2309 (a): ``xy`` took the ten-number rows as the file's data and read
    their first two numbers as (2θ, y).  The order check then refused the
    counts with a story about concatenated ranges, or, where the first column
    fell steadily, the scan was reversed and refused as an axis past 180°.
    The width is the cause, so the refusal names it and the line in both."""
    p = tmp_path / "MAB_200K.dat"
    p.write_bytes(_fullprof_ins0(nul=False, wave=wave, count_line=False))

    with pytest.raises(ValueError) as refusal:
        rx.read_pattern(p)
    message = str(refusal.value)

    assert message.startswith("MAB_200K.dat: its data rows hold 10 numbers each "
                              "(line 3: '1000 ")
    assert "Concatenating" not in message and "x axis runs" not in message
    assert "the first column reaches 1" in message
    cause = refusal.value.__cause__
    assert (cause is None) if symptom is None else symptom in str(cause)


def test_a_wide_file_whose_first_columns_are_a_scan_still_reads(tmp_path):
    """The width refusal fires only where the read already failed, so a file
    whose first three columns read as a scan reads by them (the D1B
    spreadsheet export's shape, ``tests/test_d1b_co3o4_quench.py``).  Ruled
    2026-12-01, "warn and read for now" (WP-2309 (a′)): the read says which
    columns it took, since a third column that is a weight fits wrong weights
    in silence."""
    p = tmp_path / "wide.dat"
    p.write_text("".join(f"{10 + 0.1 * i:.2f}\t{100 + i}\t{10.0}\t\t1.0\t{i}\n"
                         for i in range(50)), encoding="utf-8")
    found: list = []

    pattern = rx.read_pattern(p, diagnostics=found)

    assert len(pattern.two_theta) == 50
    assert list(pattern.sigma) == [10.0] * 50
    (d,) = [d for d in found if d.code == "PATTERN_COLUMNS_IGNORED"]
    assert d.level == "warning" and d.value == 5.0 and d.where == ["sigma"]
    assert "rows hold 5 numbers each (line 1:" in d.message
    assert "columns 4 to 5 were not read" in d.message
    assert "Column 3 was taken as the esd of column 2" in d.message

    three = tmp_path / "three.xye"
    three.write_text("".join(f"{10 + 0.1 * i:.2f} {100 + i} 10.0\n"
                             for i in range(50)), encoding="utf-8")
    found = []
    rx.read_pattern(three, diagnostics=found)
    assert "PATTERN_COLUMNS_IGNORED" not in {d.code for d in found}

    # a rising first column past 180° is refused, so no columns were taken
    past = tmp_path / "past.dat"
    past.write_text("".join(f"{170 + 0.5 * i:.2f} {100 + i} 10.0 {i}\n"
                            for i in range(50)), encoding="utf-8")
    found = []
    with pytest.raises(ValueError, match="No scattering angle exceeds 180"):
        rx.read_pattern(past, diagnostics=found)
    assert "PATTERN_COLUMNS_IGNORED" not in {d.code for d in found}


def test_a_stitched_wide_scan_inside_180_keeps_the_order_refusal(tmp_path):
    """The width is blamed only on evidence that the first column is no
    angle, a value past 180°.  A four-column 2θ scan of two stitched ranges
    is a scan, and its refusal still says the ranges are stitched."""
    p = tmp_path / "stitched.dat"
    p.write_text("".join(f"{t:.2f} 100 10 1\n" for t in
                         [10 + 0.1 * i for i in range(20)]
                         + [11 + 0.1 * i for i in range(20)]),
                 encoding="utf-8")

    with pytest.raises(ValueError, match="does not run in one direction"):
        rx.read_pattern(p)


@pytest.mark.parametrize("name, n, first, last, y0, zero_last", [
    ("MAB_200K.dat", 879, 4.63537, 136.33537, 8787.0, True),    # no NUL
    ("MAB_1p6K.dat", 880, 4.57399, 136.42399, 25065.0, False),  # 7 NULs
    ("MAB_100K.dat", 879, 4.63537, 136.33537, 7249.0, True),    # NULs, a bare LF
])
def test_the_deposit_files_read_with_the_range_their_count_line_states(
        name, n, first, last, y0, zero_last):
    """WP-2309, issue #1834: the WinPLOTR files of the Mendeley deposit read as
    FullProf reads them, with FullProf's point counts (its ``.out`` files).
    The file carries no σ, so none is read and every counted channel is
    weighted by √y, as FullProf weights it (WP-2337).  A final count of 0 has
    no weight, as FullProf and GSAS-II fit it: it becomes an excluded region,
    since the fallback would fit it at σ = 1 as a measured zero."""
    path = DATA / "fullprof_ins0" / name
    found: list = []
    pattern = rx.read_pattern(path, diagnostics=found)

    assert identify_format(path).name == "fullprof_ins0"
    tt = np.asarray(pattern.two_theta)
    assert len(tt) == n
    assert tt[0] == pytest.approx(first, abs=1e-9)
    assert tt[-1] == pytest.approx(last, abs=1e-6)
    assert np.diff(tt) == pytest.approx(0.15, abs=1e-9)
    assert pattern.intensity[0] == y0
    y = np.asarray(pattern.intensity)
    assert pattern.sigma is None
    assert pattern.sig()[y > 0] == pytest.approx(np.sqrt(y[y > 0]))
    codes = [d.code for d in found]
    assert "PATTERN_SIGMA_NONPOSITIVE" not in codes
    assert ("PATTERN_ZERO_WEIGHT_EXCLUDED" in codes) is zero_last
    assert list(np.flatnonzero(~pattern.in_range_mask())) == (
        [n - 1] if zero_last else [])
    assert len(pattern.excluded_regions) == int(zero_last)


def test_winplotr_s_sigma_warning_is_reported_with_the_file_it_came_from():
    """The 200 K and 1.6 K headers say their σ "will not be rigourously right",
    and name the summed file they were converted from.  The 100 K header says
    neither, and nothing is reported."""
    found: list = []
    rx.read_pattern(DATA / "fullprof_ins0" / "MAB_200K.dat", diagnostics=found)
    scaled = [d for d in found if d.code == "PATTERN_INTENSITY_SCALED"]
    assert len(scaled) == 1
    assert "line 6 of the header" in scaled[0].message
    assert "'MAB_200K_2files_500MON.xy'" in scaled[0].message
    assert "imaguitarist" not in scaled[0].message   # the name, not the path

    found = []
    rx.read_pattern(DATA / "fullprof_ins0" / "MAB_100K.dat", diagnostics=found)
    assert "PATTERN_INTENSITY_SCALED" not in {d.code for d in found}


def _ins0(tmp_path, text: str, name: str = "f.dat"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def test_the_issue_layout_reads_with_or_without_its_nul(tmp_path):
    """The synthetic file of the issue's layout reads, with its NUL or without
    it.  FullProf skips any header line, NUL or not."""
    for nul in (False, True):
        p = tmp_path / f"nul{nul}.dat"
        p.write_bytes(_fullprof_ins0(nul=nul))
        pattern = rx.read_pattern(p)
        assert len(pattern.two_theta) == 400
        assert pattern.two_theta[-1] == pytest.approx(29.95)


def test_any_header_line_and_any_number_of_counts_to_a_line_reads(tmp_path):
    """FullProf 8.20 read a header line without ``!`` and a blank one, text
    after the count line's three numbers, commas, and ragged lines of counts
    (``tests/data/README.md`` § FullProf ``Ins = 0``)."""
    p = _ins0(tmp_path, "a title without a mark\n\n# another\n"
                        " 10.0 0.5 12.0  a comment\n"
                        "1 2\n3, 4\n5\n")
    pattern = rx.read_pattern(p)
    assert list(pattern.two_theta) == [10.0, 10.5, 11.0, 11.5, 12.0]
    assert list(pattern.intensity) == [1, 2, 3, 4, 5]


@pytest.mark.parametrize("values, held", [("1 2 3 4", 4), ("1 2 3 4 5 6", 6)])
def test_a_value_count_other_than_the_count_line_s_is_refused(
        tmp_path, values, held):
    """The count line states the number of points, and so does the data.  A
    disagreement is refused either way: read to the count line's number,
    FullProf's own ``Ins = 1`` example returned garbage."""
    p = _ins0(tmp_path, f"! t\n 10.0 0.5 12.0\n{values}\n")
    with pytest.raises(ValueError) as refusal:
        rx.read_pattern(p)
    message = str(refusal.value)
    assert message.startswith("f.dat: the count line on line 2 gives 5 points "
                              "(10° to 12° at 0.5°)")
    assert f"holds {held} values after it" in message
    assert "Ins other than 0" in message


def test_a_line_after_the_count_line_that_is_not_numbers_is_refused(tmp_path):
    p = _ins0(tmp_path, "! t\n 10.0 0.5 12.0\n1 2 3 4\n5 n/a\n")
    with pytest.raises(ValueError, match=r"line 4 \(.5 n/a.\) is not a row"):
        rx.read_pattern(p)


def test_a_count_of_zero_or_below_has_no_weight(tmp_path):
    """FullProf fits a count of 0 or -5 at no weight ("Intensity fixed to 1.0
    and variance to 1E6").  The run of them becomes one excluded region and is
    reported as the reader's act, never as a σ the file wrote (WP-2337).  The
    values stay the file's, and every other point keeps σ = √y."""
    p = _ins0(tmp_path, "! t\n 10.0 0.5 12.0\n9 0 -5 16 25\n")
    found: list = []
    pattern = rx.read_pattern(p, diagnostics=found)
    assert list(pattern.intensity) == [9, 0, -5, 16, 25]
    assert pattern.sigma is None
    assert pattern.excluded_regions == [(10.25, 11.25)]
    assert list(pattern.in_range_mask()) == [True, False, False, True, True]
    assert list(pattern.sig()[pattern.in_range_mask()]) == [3, 4, 5]
    (note,) = [d for d in found if d.code == "PATTERN_ZERO_WEIGHT_EXCLUDED"]
    assert note.level == "info" and note.value == 2.0
    assert note.message == (
        "f.dat: 2 of 5 points have a count of zero or below, at 2θ 10.5-11°. "
        "FullProf gives such a point no weight, so they became 1 excluded "
        "region(s); the counts stay as written.")
    assert "PATTERN_SIGMA_NONPOSITIVE" not in {d.code for d in found}


def test_an_ins0_file_reads_as_the_poisson_fallback_it_is(tmp_path):
    """WP-2337: the format carries no σ, so the reader returns none, and the
    checks that read a missing σ run.  A value no count can take is reported
    by ``PATTERN_INTENSITY_NOT_COUNTS``, which a computed σ = √y used to
    silence.  The count below zero is excluded and still counted, since one
    such value shows the column is not raw counts (a background-subtracted
    file).  ``nonpositive_sigma`` has no σ to act on and is reported as
    ignored."""
    p = _ins0(tmp_path, "! t\n 10.0 0.5 12.0\n0.5 -2 3 4 5\n")
    found: list = []
    pattern = rx.read_pattern(p, diagnostics=found, nonpositive_sigma="poisson")
    assert pattern.sigma is None
    (not_counts,) = [d for d in found if d.code == "PATTERN_INTENSITY_NOT_COUNTS"]
    assert not_counts.value == 2.0
    assert "1 between 0 and 1 and 1 below 0" in not_counts.message
    assert "each fitted point is weighted" in not_counts.message
    codes = [d.code for d in found]
    assert "PATTERN_ZERO_WEIGHT_EXCLUDED" in codes
    assert "READER_OPTION_IGNORED" in codes


def _rate_scan(tmp_path, background, seed, *, dead=False, t=2.0):
    """A Poisson scan written as a ``_2THETACPS`` block, so the reader derives
    σ = √(y·t)/t: ``background`` raw counts a step under one peak."""
    rng = np.random.default_rng(seed)
    tt = 10 + 0.02 * np.arange(1500)
    peak = np.exp(-4 * np.log(2) * ((tt - 20) / 0.1) ** 2)
    counts = rng.poisson(background * (1 + 5 * peak)).astype(float)
    if dead:
        counts[750:752] = [2.0, 3.0]
    path = write_uxd(tmp_path / f"b{background}-{seed}-{dead}.uxd", [dict(
        drive="COUPLED", marker="_2THETACPS", steptime=t,
        rows=[(f"{a:.4f}", f"{c / t:.4f}") for a, c in zip(tt, counts)])])
    found: list = []
    data = rx.read_pattern(path, diagnostics=found)
    assert data.sigma is not None
    return tt, data, [d for d in found if d.code == "PATTERN_DEAD_CHANNELS"]


@pytest.mark.parametrize("background", [0.3, 1, 3, 10, 30, 100, 300, 2000])
def test_honest_counting_never_looks_dead_under_a_derived_sigma(tmp_path, background):
    """WP-2337, ruled 2026-12-22: the dead-channel check stays on for a σ the
    reader derived from a counting time.  Its weight-ratio test needs a level
    about 100 times the count, and Poisson scatter does not reach that at any
    background, a channel that counted zero included."""
    from rietx.background.diagnostics import diagnose

    for seed in range(3):
        _, data, warned = _rate_scan(tmp_path, background, seed)
        assert not warned, (background, seed)
        assert diagnose(data).dead_channels == []


@pytest.mark.parametrize("background", [300, 2000])
def test_a_dead_pair_is_found_under_a_derived_sigma(tmp_path, background):
    """Two channels of 2-3 counts under a level whose own scatter is √level:
    no live channel reads that, so the pair is reported at its 2θ."""
    for seed in range(3):
        tt, _, warned = _rate_scan(tmp_path, background, seed, dead=True)
        (found,) = warned
        assert f"{tt[750]:.2f}" in found.message, found.message


def test_a_count_line_with_a_negative_step_reads_reversed(tmp_path):
    p = _ins0(tmp_path, "! t\n 12.0 -0.5 10.0\n1 2 3 4 5\n")
    found: list = []
    pattern = rx.read_pattern(p, diagnostics=found)
    assert list(pattern.two_theta) == [10.0, 10.5, 11.0, 11.5, 12.0]
    assert list(pattern.intensity) == [5, 4, 3, 2, 1]
    assert "PATTERN_SCAN_REVERSED" in {d.code for d in found}


def test_a_column_file_is_not_taken_for_counts(tmp_path):
    """Two gates keep a table of columns with ``xy``.  A first column that
    steps by one constant is an abscissa, so a column file below a
    start-step-end line is not this layout.  Rows as wide as the candidate
    count line make it one row of a table (a TOPAS hkl list has one)."""
    columns = _ins0(tmp_path, " 10.0 0.5 30.0\n" + "".join(
        f"{10 + 0.5 * i:.1f} {100 + i}\n" for i in range(41)), "cols.xy")
    assert identify_format(columns).name == "xy"
    # 0.0167113° printed to four places steps 0.0167 and 0.0168: one
    # constant to the printed precision
    printed = _ins0(tmp_path, " 10.0 0.0167113 10.5013\n" + "".join(
        f"{10 + 0.0167113 * i:.4f} {100 + i}\n" for i in range(31)), "four.xy")
    assert identify_format(printed).name == "xy"
    table = _ins0(tmp_path, "".join(f"0 {i} {i + 3} 2 7.6 0.15\n"
                                    for i in range(8)), "hkl.txt")
    assert identify_format(table).name == "xy"


def test_counts_that_repeat_or_are_not_finite_are_not_an_abscissa(tmp_path):
    """Low counts whose first fields run 4, 4, 5, 5, … step by one constant
    to the unit, but repeat, so they are counts.  A NaN opening a row of
    counts reaches the step gate too, and the sniff must not raise on it."""
    counts = []
    for r in range(40):
        counts += [3 + (r + 1) // 2] + [3 + (r + 1) // 2 + j % 3 for j in range(9)]
    body = "".join(" ".join(f"{c:7d}" for c in counts[i:i + 10]) + "\n"
                   for i in range(0, 400, 10))
    rising = _ins0(tmp_path, "! low\n  10.000  0.050  29.950\n" + body,
                   "rising.dat")
    assert identify_format(rising).name == "fullprof_ins0"
    assert len(rx.read_pattern(rising).two_theta) == 400

    for bad in ("nan", "inf"):
        p = _ins0(tmp_path, f"! t\n 10.0 0.5 14.5\n1 2 3 4 5\n{bad} 7 8 9 10\n",
                  f"{bad}.dat")
        assert identify_format(p).name == "fullprof_ins0"
        assert len(rx.read_pattern(p).two_theta) == 9    # the row dropped
    huge = _ins0(tmp_path, "! t\n 0 1e-310 1e10\n1 2 3 4 5\n", "huge.dat")
    assert identify_format(huge).name != "fullprof_ins0"


# ---------------------------------------------------------- FullProf Ins = 8
# PSI's HRPT file (WP-2338, issue #2019).  The NAC8 standard is not vendorable
# (tests/data/README.md § PSI HRPT pattern files), so every file here is
# written at the format's own widths: ten values to a line in fields of 8.

def write_ins8(path: Path, y, sigma, *, start: float = 3.55,
               step: float = 0.05, end: float | None = None,
               footer: bool = True, line2: str | None = None,
               field: str = "{:8.1f}") -> Path:
    """A PSI ``Ins = 8`` file: title, ``lambda=`` line, count line, the counts
    and then the σ, each block ten to a line, then ``key=value`` lines."""
    if end is None:
        end = start + step * (len(y) - 1)

    def block(values):
        return "".join("".join(field.format(v) for v in values[i:i + 10]) + "\n"
                       for i in range(0, len(values), 10))

    if line2 is None:
        line2 = "lambda=  1.88600, T= 298.998, dT=  0.121, Date='2022-05-03 11:32:46'"
    path.write_text(
        "HRPT, NAC, a synthetic file, a4=3.550{2}_corr_last5deg\n"
        f"{line2}\n"
        f"{start:8.3f}{step:8.3f}{end:8.3f} 12000000., sample=\"NAC, synthetic\"\n"
        + block(list(y)) + block(list(sigma))
        + ("Filelist='hrpt2022n001234.hdf'\nNumor=1234\na4=3.550\n"
           "radcol='rc1'\ncalibration='synthetic'\n" if footer else ""),
        encoding="utf-8")
    return path


_NAC_N = 3220
_NAC_Y = [1000.0 + 400.0 * np.sin(i / 7.0) ** 8 for i in range(_NAC_N)]
_NAC_S = [round(float(np.sqrt(v)) / 3.0, 1) for v in _NAC_Y]


@pytest.mark.parametrize("footer", [True, False])
def test_an_hrpt_file_reads_3220_points_with_its_own_sigma(footer, tmp_path):
    """WP-2338's acceptance on the NAC8 standard's layout: 3220 points from
    3.55° to 164.5°, the counts block then the σ block, with and without the
    ``key=value`` lines after it.  σ is the file's, never √y, and λ, T, the
    title and the sample are recorded."""
    p = write_ins8(tmp_path / "hrpt.dat", _NAC_Y, _NAC_S, footer=footer)
    assert identify_format(p).name == "fullprof_ins8"
    found: list = []
    pattern = rx.read_pattern(p, diagnostics=found)
    tt = np.asarray(pattern.two_theta)
    assert len(tt) == _NAC_N
    assert tt[0] == pytest.approx(3.55, abs=1e-9)
    assert tt[-1] == pytest.approx(164.5, abs=1e-9)
    assert pattern.intensity == pytest.approx([round(v, 1) for v in _NAC_Y])
    assert pattern.sigma == pytest.approx(_NAC_S)
    assert found == []
    meta = pattern.metadata
    assert meta["format"] == "fullprof_ins8"
    assert float(meta["wavelength"]) == 1.886
    assert float(meta["temperature_k"]) == 298.998
    assert meta["sample"] == "NAC, synthetic"
    assert meta["title"].startswith("HRPT, NAC")
    assert meta["probe"] == "neutron"


@pytest.mark.parametrize("title, neutron", [
    ("HRPT, NAC", True), ("DMC NAC 2.45", True), ("HRPT_NAC", True), ("\ufeffHRPT", True),
    ("NAC, measured on HRPT", False), ("HRPTX", False), ("", False)])
def test_a_psi_file_is_a_neutron_pattern_where_its_title_names_the_instrument(
        title, neutron, tmp_path):
    """FullProf's ``Ins = 8`` is a layout, so only the title can say.  The GUI's
    import form pre-filled an X-ray instrument for an HRPT file (WP-2338)."""
    from rietx.gui.imports import suggest_instrument

    p = write_ins8(tmp_path / "t.dat", [100.0] * 20, [10.0] * 20)
    _, rest = p.read_text(encoding="utf-8").split("\n", 1)
    p.write_text(f"{title}\n{rest}", encoding="utf-8")
    meta = rx.read_pattern(p).metadata
    assert meta.get("probe") == ("neutron" if neutron else None)
    assert (suggest_instrument(meta) is None) is neutron


@pytest.mark.parametrize("change, held", [(-1, 6439), (+1, 6441)])
def test_a_file_one_value_off_is_refused_naming_both_counts(change, held,
                                                            tmp_path):
    sigma = _NAC_S[:change] if change < 0 else _NAC_S + [5.0]
    p = write_ins8(tmp_path / "off.dat", _NAC_Y, sigma)
    with pytest.raises(ValueError) as refusal:
        rx.read_pattern(p)
    message = str(refusal.value)
    assert message.startswith("off.dat: the count line on line 3 gives 3220 "
                              "points (3.55° to 164.5° at 0.05°)")
    assert "should hold 6440 values" in message
    assert f"It holds {held}" in message


def test_a_value_filling_its_field_is_read_by_column(tmp_path):
    """Eight characters a field, as the manual's (10F8.0) reads: two values
    that fill their fields fuse into one token in a whitespace split."""
    y = [12345678.0, 23456789.0] + [100.0] * 10
    p = write_ins8(tmp_path / "full.dat", y, [9.5] * 12, start=10.0, step=0.1,
                   field="{:8.0f}")
    assert "1234567823456789" in p.read_text(encoding="utf-8")
    pattern = rx.read_pattern(p)
    assert pattern.intensity[:3] == [12345678.0, 23456789.0, 100.0]
    assert len(pattern.two_theta) == 12


def test_a_row_out_of_its_columns_is_refused_naming_the_line(tmp_path):
    """A row in free format is read one way by token and another by column,
    and the file does not say which it means."""
    p = write_ins8(tmp_path / "free.dat", [100.0] * 20, [10.0] * 20,
                   start=10.0, step=0.1)
    lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
    lines[4] = " ".join(["100.0"] * 10) + "\n"
    p.write_text("".join(lines), encoding="utf-8")
    with pytest.raises(ValueError, match=r"free\.dat: line 5 .* fields of 8 "):
        rx.read_pattern(p)


def test_a_sigma_block_that_does_not_start_a_new_line_is_refused(tmp_path):
    """FullProf reads each block with its own (10F8.0), so the σ block starts
    a new line.  Run on from a short last line of counts, it is refused."""
    n = 15
    p = tmp_path / "run.dat"
    values = [100.0] * n + [10.0] * n
    body = "".join("".join(f"{v:8.1f}" for v in values[i:i + 10]) + "\n"
                   for i in range(0, 2 * n, 10))
    p.write_text("t\nlambda= 1.494, T= 300\n  10.000   0.100  11.400\n" + body,
                 encoding="utf-8")
    assert identify_format(p).name == "fullprof_ins8"
    with pytest.raises(ValueError,
                       match=r"run\.dat: line 5 holds 10 values where the "
                             r"layout puts 5"):
        rx.read_pattern(p)


def test_lines_after_the_data_are_not_read(tmp_path):
    """FullProf reads nothing after the σ block, and neither does the reader:
    a row of numbers below the footer is not a lost point.  A blank line
    splitting the two blocks still fails the count, which names it."""
    p = write_ins8(tmp_path / "more.dat", [100.0] * 20, [10.0] * 20,
                   start=10.0, step=0.1)
    p.write_text(p.read_text(encoding="utf-8") + "   1.0   2.0\n",
                 encoding="utf-8")
    assert len(rx.read_pattern(p).two_theta) == 20

    split = p.read_text(encoding="utf-8").splitlines(keepends=True)
    split.insert(5, "\n")
    p.write_text("".join(split), encoding="utf-8")
    with pytest.raises(ValueError) as refusal:
        rx.read_pattern(p)
    message = str(refusal.value)
    assert "It holds 20" in message
    assert "Line 6 ('') ended the data" in message
    assert "Ins = 0 layout" not in message


def test_a_sigma_of_zero_leaves_the_fit_and_keeps_its_value(tmp_path):
    p = write_ins8(tmp_path / "zero.dat", [100.0] * 12, [10.0] * 11 + [0.0],
                   start=10.0, step=0.1)
    found: list = []
    pattern = rx.read_pattern(p, diagnostics=found)
    assert pattern.sigma[-1] == 0.0
    assert list(np.flatnonzero(pattern.nonpositive_sigma_mask())) == [11]
    assert "PATTERN_SIGMA_NONPOSITIVE" in {d.code for d in found}


def test_without_its_lambda_line_the_file_is_refused_naming_this_reader(
        tmp_path):
    """Line 2 is PSI's writer, not the format, and it is what the claim reads.
    Without it the file falls to the Ins = 0 reader, whose refusal names the
    value count and the reader that would read it."""
    p = write_ins8(tmp_path / "bare.dat", [100.0] * 20, [10.0] * 20,
                   start=10.0, step=0.1, line2="a second title line",
                   footer=False)
    assert identify_format(p).name == "fullprof_ins0"
    with pytest.raises(ValueError) as refusal:
        rx.read_pattern(p)
    assert "holds 40 values" in str(refusal.value)
    assert "fullprof_ins8 reader when its line 2 opens with lambda=" in str(
        refusal.value)


def test_a_column_file_with_a_lambda_line_still_reads_as_xy(tmp_path):
    """A three-column file in 8-character columns under a ``lambda=`` line:
    its first row reads as a count line of one point, so the first data row
    holding three values is what keeps the Ins = 8 claim off it."""
    p = tmp_path / "xye.dat"
    rows = "".join(f"{10 + 0.02 * i:8.3f}{1000 + i:8.1f}{31.6:8.1f}\n"
                   for i in range(50))
    p.write_text("a sample\nlambda= 1.5406\n" + rows, encoding="utf-8")
    assert identify_format(p).name == "xy"
    assert len(rx.read_pattern(p).two_theta) == 50


def test_a_value_across_a_column_boundary_is_refused(tmp_path):
    """Nine values by whitespace, ten by column: ``1234.5678`` crosses the
    boundary at character 16 and would read as 1234.56 and 78."""
    p = write_ins8(tmp_path / "across.dat", [100.0] * 10, [10.0] * 10,
                   start=10.0, step=0.1)
    lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
    lines[4] = "     1.5 1234.5678      " + "   100.0" * 7 + "\n"
    p.write_text("".join(lines), encoding="utf-8")
    with pytest.raises(ValueError, match=r"across\.dat: line 5 "):
        rx.read_pattern(p)


def test_a_line_2_without_commas_still_gives_lambda_and_t(tmp_path):
    p = write_ins8(tmp_path / "bare2.dat", [100.0] * 12, [10.0] * 12,
                   start=10.0, step=0.1, line2="lambda= 2.4586 T=  1.502 dT= 0.006")
    meta = rx.read_pattern(p).metadata
    assert float(meta["wavelength"]) == 2.4586
    assert float(meta["temperature_k"]) == 1.502


def test_one_block_of_counts_under_a_lambda_line_names_the_ins0_reading(
        tmp_path):
    p = tmp_path / "ins0.dat"
    body = "".join("".join(f"{100.0 + i + j:8.1f}" for j in range(10)) + "\n"
                   for i in range(0, 20, 10))
    p.write_text("t\nlambda= 1.5406\n  10.000   0.100  11.900\n" + body,
                 encoding="utf-8")
    with pytest.raises(ValueError, match=r"It holds 20, .* the shape of "
                                         r"FullProf's Ins = 0 layout"):
        rx.read_pattern(p)


def test_an_unclaimed_binary_raw_names_six_vendors_and_picks_none(tmp_path):
    """``.raw`` belongs to six unrelated vendors and this build reads two of
    them, so "not a pattern this build can read" invites the reasonable but
    wrong conclusion that the file is corrupt.  The refusal claims to recognise
    nothing — the format most likely to land here is Stoe's, which has no
    description in any licence anywhere, so asserting a vendor would be exactly
    the guess this area exists to prevent."""
    p = tmp_path / "stoe.raw"
    p.write_bytes(b"\x00\x01\x02\x03" + bytes(range(256)) * 8)

    with pytest.raises(ValueError) as refusal:
        rx.read_pattern(p)
    message = str(refusal.value)

    assert "stoe.raw" in message
    assert "6 unrelated vendors" in message
    for vendor in ("Bruker/Siemens DIFFRAC", "GSAS", "Rigaku", "Scintag",
                   "Shimadzu", "Stoe"):
        assert vendor in message
    # it says which this build reads, and offers a way out
    assert "v2 (single-range), v3 and v4" in message and "PC-APD" in message
    assert "ASCII" in message
    # and it names no vendor as *this* file's
    assert "is a Stoe" not in message


def test_a_real_raw_is_never_routed_to_the_unclaimed_refusal(tmp_path):
    """The entry sits below every reader, so the ordering cannot go wrong —
    asserted rather than trusted, because the message it would give is
    confidently unhelpful about a file that reads perfectly."""
    from tests.writers_xrd import CORUNDUM_HEAD, write_philips_rd, write_raw4

    bruker = write_raw4(tmp_path / "bruker.raw", [
        dict(start=10.0, step=0.02, intensity=[500.0 + i % 7 for i in range(50)])])
    philips = write_philips_rd(tmp_path / "philips.raw", CORUNDUM_HEAD)

    assert rx.io.readers.identify_format(bruker).name == "bruker_raw"
    assert rx.io.readers.identify_format(philips).name == "philips_rd"
    assert len(rx.read_pattern(bruker).two_theta) == 50


def test_a_pks_or_udi_is_refused_as_a_peak_list_on_its_name(tmp_path):
    """Unlike ``.dif`` this is a suffix match, because no sample of either
    format could be obtained to write a content test against — and the refusal
    says so rather than implying a check it did not do."""
    for name, vendor in (("scan.pks", "Stoe"), ("scan.udi", "PANalytical")):
        p = tmp_path / name
        p.write_text("; peak list\n  10.00   1234   1 1 0\n"
                     "  20.00    567   2 0 0\n", encoding="utf-8")

        with pytest.raises(ValueError) as refusal:
            rx.read_pattern(p)
        message = str(refusal.value)

        assert name in message and vendor in message
        assert "declined on its name" in message


def test_a_real_profile_misnamed_pks_still_opens(tmp_path):
    """``.dif``'s escape, kept: a suffix is a filename.  Dropping it would make
    a genuine two-column scan a lab happened to name ``.pks`` unopenable with
    nothing to do about it."""
    p = tmp_path / "profile.pks"
    p.write_text("".join(f"{10.0 + 0.02 * i:.2f} {500 + i % 7}\n"
                         for i in range(40)), encoding="utf-8")

    assert rx.io.readers.identify_format(p).name == "xy"
    assert len(rx.read_pattern(p).two_theta) == 40


def test_the_pks_escape_survives_a_comment_header_and_a_short_scan(tmp_path):
    """The escape's gate predicts whether ``xy`` would open the file, so it has
    to skip the lines ``xy`` skips: a ``#`` header is the commonest shape a
    two-column export has, and counting those lines against it closed the escape
    for exactly the files it exists to let out.  The bounded read's cut line is
    dropped for the same reason it is dropped at all — only when the read *was*
    bounded, or an eight-row profile is refused for being seven rows long."""
    commented = tmp_path / "header.pks"
    commented.write_text("# sample: alumina\n! 2theta intensity\n" +
                         "".join(f"{10.0 + 0.02 * i:.2f} {500 + i % 7}\n"
                                 for i in range(40)), encoding="utf-8")
    short = tmp_path / "short.udi"
    short.write_text("".join(f"{10.0 + 0.02 * i:.2f} {500 + i % 7}\n"
                             for i in range(8)), encoding="utf-8")

    assert rx.io.readers.identify_format(commented).name == "xy"
    assert len(rx.read_pattern(commented).two_theta) == 40
    assert rx.io.readers.identify_format(short).name == "xy"

    # xy reads `;` separators and a trailing `#`/`!` comment (WP-1952), so the
    # gate standing in for it lets those profiles out too
    for name, row in (("semi.pks", "{:.2f};{}\n"), ("noted.udi", "{:.2f} {}  # ok\n")):
        p = tmp_path / name
        p.write_text("".join(row.format(10.0 + 0.02 * i, 500 + i % 7)
                             for i in range(40)), encoding="utf-8")
        assert rx.io.readers.identify_format(p).name == "xy"
        assert len(rx.read_pattern(p).two_theta) == 40

    footed = tmp_path / "footed.pks"        # a footer far below the opening rows
    footed.write_text("".join(f"{10 + 0.02 * i:.2f} {100 + i % 7}\n"
                              for i in range(1200)) + "End of data\n", encoding="utf-8")
    assert len(rx.read_pattern(footed).two_theta) == 1200

    # nor does NUL padding below the opening 4 kB make a text scan binary
    padded = tmp_path / "padded.xy"
    padded.write_bytes(footed.read_bytes().replace(b"End of data\n", b"\0" * 512))
    assert rx.io.readers.identify_format(padded).name == "xy"

    # and a peak list is still one: its rows carry an hkl and its header is not
    # a comment marker either reader knows
    peaks = tmp_path / "real.pks"
    peaks.write_text("; peak list\n  10.00   1234   1 1 0\n"
                     "  20.00    567   2 0 0\n", encoding="utf-8")
    with pytest.raises(ValueError, match="declined on its name"):
        rx.read_pattern(peaks)


@pytest.mark.parametrize("rows, opens", [(0, False), (1, False), (7, False),
                                         (8, True), (60, True)])
def test_a_pks_of_numeric_rows_is_a_scan_from_its_eighth(tmp_path, rows, opens):
    """``peaklist._MIN_ROWS``, both sides: a short table of positions and
    heights keeps the refusal that points at ``index_pattern``."""
    p = tmp_path / "bare.pks"
    p.write_text("".join(f"{20 + 1.3 * i:.2f} {500 + 91 * i}\n" for i in range(rows)),
                 encoding="utf-8")
    if opens:
        assert len(rx.read_pattern(p).two_theta) == rows
    else:
        with pytest.raises(ValueError, match="index_pattern"):
            rx.read_pattern(p)


def _said_a_peak_list(path):
    found: list = []
    rx.read_pattern(path, diagnostics=found)
    return [d for d in found if d.code == "PATTERN_MAY_BE_PEAK_LIST"]


#: A cubic cell's first lines, a = 4.05 Å at Cu Kα1, printed to two decimals.
_CUBIC_LINES = (38.47, 44.72, 65.10, 78.23, 82.43, 99.08, 112.05, 116.57, 137.46)


@pytest.mark.parametrize("suffix", [".pks", ".udi"])
def test_a_bare_peak_list_that_opens_as_a_scan_is_named(tmp_path, suffix):
    """Nine reflections as plain numbers: enough rows to open, and nothing in the
    file but the spacing says it is not a scan."""
    p = tmp_path / f"cubic{suffix}"
    p.write_text("".join(f"{t:.2f} {1000 // (i + 1)}\n"
                         for i, t in enumerate(_CUBIC_LINES)), encoding="utf-8")
    [d] = _said_a_peak_list(p)
    assert d.level == "warning" and d.where == ["two_theta"]
    assert d.value == pytest.approx(137.46 - 116.57)
    assert "index_pattern" in d.suggestion
    # the same rows under a scan's own suffix are not doubted: no name says so
    q = tmp_path / "cubic.xy"
    q.write_bytes(p.read_bytes())
    assert _said_a_peak_list(q) == []


@pytest.mark.parametrize("step, fmt", [
    (0.02, "{:.2f}"),
    (0.013, "{:.2f}"),        # a step finer than its printing: 0.01 and 0.02 alternate
    (0.0131303, "{:.4f}"),    # a PIXcel step
    (0.02, "{:.10f}"),        # single precision, printed past what it holds
    (0.02, "{:g}"),
])
def test_a_scan_named_pks_is_not_called_a_peak_list(tmp_path, step, fmt):
    x = np.float32(10.0) + np.arange(4000, dtype=np.float32) * np.float32(step)
    p = tmp_path / "scan.pks"
    rows, last = [], None
    for i, v in enumerate(x):
        text = fmt.format(float(v))
        if text != last:                  # a repeat is another check's business
            rows.append(f"{text} {500 + i % 7}\n")
        last = text
    p.write_text("".join(rows), encoding="utf-8")
    assert _said_a_peak_list(p) == []


def test_the_even_step_bound_is_two_units_of_the_last_place():
    """A position is off by half a unit, a step by one, two steps by two."""
    from rietx.io.formats.peaklist import uneven_steps

    assert not uneven_steps(np.array([10.0, 10.02, 10.06]))   # 0.02 against 0.04
    assert uneven_steps(np.array([10.0, 10.02, 10.07]))       # 0.02 against 0.05
    assert uneven_steps(np.array([10.0, 20.0, 40.0]))         # whole tens, printed to 1
    assert not uneven_steps(np.array([10.0, 11.3]))           # one step differs from nothing


# ---------------------------------------------------------- total scattering
#: Synthetic files in the header shapes of the three writers (issue #1240).
#: Numbers are made up; the shapes are the writers' own output layouts, and
#: PDFgetX2's lines end in CRLF because the real files were written on Windows.
_R = [0.5 + 0.1 * i for i in range(40)]
_Q = [1.0 + 0.2 * i for i in range(40)]


def _rows(x, n_extra=0):
    pad = "    1.000000e+000" * n_extra
    return "".join(f"  {a:.6e}    {(-1) ** i * 0.3 * a:.6e}{pad}\n"
                   for i, a in enumerate(x))


def _pdfgetx2(fname, s_label, columns, x, n_extra=0, pad_lines=0):
    head_lines = [
        "History written:  Mon Jan  1 00:00:00 2024", "Produced by someone",
        "####### Get_XPDF #######", "", "##### General_Setting",
        "title=X-ray PDF",
        "iqfilesurfix=.iq    sqfilesurfix=.sq    fqfilesurfix=.fq    grfilesurfix=.gr",
        "##### Sample_Setup information    num_atoms=2",
        "#L symbol valence fractions z user_f1 user_f2 user_macoef",
        "Ce   0   1.000000   58   0.000000   0.000000   0.000000",
        *[f"padkey{i}=0    other{i}=1.000000" for i in range(pad_lines)],
        f"#F {fname}", "#D Mon Jan  1 00:00:01 2024", "#C ", f"#S 1    {s_label}",
        "#D ", f"#L {columns}"]
    text = "\n".join(head_lines) + "\n" + _rows(x, n_extra)
    return text.replace("\n", "\r\n")


def _pdfgetx3(outputtype, columns, x):
    return ("[DEFAULT]\n\nversion = diffpy.pdfgetx-2.1.0\n\n"
            "# input and output specifications\ndataformat = twotheta\n"
            f"inputfile = sample.xy\noutputtype = {outputtype}\n\n"
            "# PDF calculation setup\nmode = xray\nwavelength = 0.1617\n"
            "composition = Ce 1.0 O 2.0\nrpoly = 0.9\nqmaxinst = 25\nqmin = 0.5\n"
            "qmax = 25\n\n# End of config ------------------------------\n\n"
            f"#### start data\n#S 1\n#L {columns}\n" + _rows(x))


_TOTAL_SCATTERING_SHAPES = {
    # issue #192's case: a small file whose one header line labels r against G(r)
    "small.dat": ("#L r(A) G(r)\n" + _rows(_R), "G(r)", "#L line"),
    "x2.gr": (_pdfgetx2("x2.gr", "G(r)", "r(A)    G(r)    d_r    d_Gr", _R, 2),
              "G(r)", "PDFgetX2"),
    # a real PDFgetX2 header runs to about 6 kB, past the 4 kB sniff window, so
    # its #L line is out of reach and the banner is what is matched
    "x2_long.gr": (_pdfgetx2("x2_long.gr", "G(r)", "r(A)    G(r)    d_r    d_Gr",
                             _R, 2, pad_lines=150), "G(r)", "PDFgetX2"),
    "x2.sq": (_pdfgetx2("x2.sq", "S(Q)", "Q(/A)    S(Q)    d_Q    d_S(Q)    Ce-Ce",
                        _Q, 3), "S(Q)", "PDFgetX2"),
    "x2.fq": (_pdfgetx2("x2.fq", "F(Q)", "Q(/A)    F(Q)    d_Q    d_F(Q)", _Q, 2),
              "F(Q)", "PDFgetX2"),
    "x3.gr": (_pdfgetx3("gr", "r(Å)  G(Å$^{-2}$)", _R), "G(r)", "PDFgetX3"),
    "x3.sq": (_pdfgetx3("sq", "Q(Å$^{-1}$)  S(a.u.)", _Q), "S(Q)", "PDFgetX3"),
    "x3.fq": (_pdfgetx3("fq", "Q(Å$^{-1}$)  F(Å$^{-1}$)", _Q), "F(Q)", "PDFgetX3"),
    # PDFgetX3 1.0 writes its configuration block behind "#", with CRLF ends;
    # the #L line is cut so only the header can claim it
    "x3v1.gr": ("".join("#" + line + "\r\n" for line in _pdfgetx3(
        "gr", "x", []).replace("version = diffpy.pdfgetx-2.1.0",
                                "version = pdfgetx3-1.0-r2152-20130314")
        .split("#### start data")[0].splitlines())
        + "#### start data\r\n#S 1\r\n" + _rows(_R).replace("\n", "\r\n"),
        "G(r)", "PDFgetX3"),
    "bare.gr": ("".join(f"{a:.4f} {0.3 * a:.4f}\n" for a in _R), "G(r)",
                "matched on the name and not the columns"),
}


@pytest.mark.parametrize("name", sorted(_TOTAL_SCATTERING_SHAPES))
def test_a_total_scattering_file_is_refused_by_name_not_read_as_2theta(tmp_path, name):
    """Issue #1240: every one of these fell to ``xy`` and came back as a 2θ
    pattern with nothing a reader would act on.  Each is now claimed, refused
    with ``PATTERN_TOTAL_SCATTERING`` at ``error``, and the message names the
    function, the evidence that matched and #192."""
    from rietx.io.formats import TotalScatteringRefused

    text, function, evidence = _TOTAL_SCATTERING_SHAPES[name]
    p = tmp_path / name
    p.write_bytes(text.encode("utf-8"))

    fmt = identify_format(p)
    assert fmt.name == "total_scattering" and fmt.refuses
    diags = []
    with pytest.raises(TotalScatteringRefused) as refusal:
        rx.read_pattern(p, diagnostics=diags)
    assert isinstance(refusal.value, ValueError)   # every refusal's class
    message = str(refusal.value)
    assert name in message and function in message and evidence in message
    assert "#192" in message
    assert [(d.level, d.code) for d in diags] == [("error", "PATTERN_TOTAL_SCATTERING")]
    assert refusal.value.diagnostic is diags[0]
    # the escape is offered exactly where only the name was evidence
    assert ("opens under any other name" in message) == (name == "bare.gr")


def test_a_2theta_xy_and_a_q_axis_chi_are_not_claimed_as_total_scattering(tmp_path):
    """The converse arm.  Only an #L label line, a writer's header or the
    suffix claims a file: a 2θ ``.xy`` whose comment mentions G(r) still reads,
    a SPEC-style ``#L`` labelling 2θ still reads, an ``#L`` labelling an
    intensity on Q is a diffraction pattern and is not this code's, and a
    Q-axis ``.chi`` keeps the answer its own reader gives."""
    rows = "".join(f"{10.0 + 0.02 * i:.2f} {500 + i % 7}\n" for i in range(60))
    mentions = tmp_path / "scan.xy"
    mentions.write_text("# compare with the G(r) from PDFgetX3 later\n" + rows,
                        encoding="utf-8")
    spec = tmp_path / "spec.dat"
    spec.write_text("#S 1 ascan\n#L 2Theta  Detector\n" + rows, encoding="utf-8")
    iq = tmp_path / "iq.dat"
    iq.write_text("#L Q(1/A)  I(Q)\n" + rows, encoding="utf-8")

    for p in (mentions, spec):
        assert identify_format(p).name == "xy"
        assert len(rx.read_pattern(p).two_theta) == 60
    assert identify_format(iq).name == "xy"

    chi = tmp_path / "qaxis.chi"
    chi.write_text("qaxis.chi\nQ (A-1)\nIntensity\n    60\n" + rows, encoding="utf-8")
    assert identify_format(chi).name == "chi"
    with pytest.raises(ValueError, match="scattering vector"):
        rx.read_pattern(chi)


def test_a_byte_order_mark_means_text_even_though_utf16_is_full_of_nuls(tmp_path):
    """The one carve-out, and it is not hypothetical: ASCII-range UTF-16LE is
    *valid* UTF-8 with interleaved NULs, and Windows vendor software exports it.
    Before this such a file died with "no numeric data found", so the reach is
    strictly new."""
    p = tmp_path / "windows.xy"
    p.write_bytes("﻿10 1\n20 2\n30 3\n".encode("utf-16-le"))

    assert identify_format(p).name == "xy"
    assert rx.read_pattern(p).two_theta == [10.0, 20.0, 30.0]


def test_the_registry_order_is_the_dispatch_order():
    """The first format whose ``matches`` returns True reads the file, so the
    tuple's order is behaviour and ``xy`` being last **of the readers** is the
    whole of why anything else is ever reached.

    One entry sits below it and it is not a reader: ``raw_unclaimed`` refuses a
    binary ``.raw`` every reader has already declined, and its position is what
    makes that safe — reached last, it cannot shadow anything, so no ordering
    mistake can route a real Bruker or Philips file into a message that names
    six vendors and picks none.  That is asserted as a property of what the
    entry *is* rather than as its index, so a second such refusal does not
    silently slip above a reader.
    """
    names = [f.name for f in PATTERN_FORMATS]
    readers = [f.name for f in PATTERN_FORMATS if f.refuses is None]

    assert readers[-1] == "xy"
    assert names[-1] == "raw_unclaimed"
    assert len(set(names)) == len(names)
    # every entry after the last reader is a refusal
    assert all(f.refuses is not None
               for f in PATTERN_FORMATS[names.index("xy") + 1:])


# --------------------------------------------------------------------- gsas
def write_gsas(path, *, bintype, flag, body, nchan, nrec=1,
               coeffs=(1000.0, 250.0, 0, 0)):
    """A GSAS bank, packed literally: ``BANK`` record then the rows given.

    The record is written in the vendor's own field order — bank number, channel
    count, record count, bintype, then the bintype's coefficients, then the type
    flag **last**.  ``flag=None`` writes no flag at all, which is legal and means
    STD; ``coeffs`` is variable-length because that order is what puts a
    *coefficient* in the flag's position when a file writes an odd number of them.
    """
    head_line = " ".join(["BANK", "1", str(nchan), str(nrec), bintype,
                          *(str(c) for c in coeffs)])
    if flag is not None:
        head_line += f" {flag}"
    path.write_text(f"a synthetic {bintype}/{flag} bank\n{head_line}\n{body}",
                    encoding="utf-8")
    return path


def gsas_esd_rows(pairs):
    """(intensity, esd) pairs as ESD records: ten 8-character fields to a row."""
    flat = [v for pair in pairs for v in pair]
    assert all(len(f"{v:8.1f}") == 8 for v in flat)     # no field overflows
    return "".join("".join(f"{v:8.1f}" for v in flat[i:i + 10]) + "\n"
                   for i in range(0, len(flat), 10))


def gsas_fxye_rows(rows):
    """(centidegrees, y, esd) triples, free-format as the spec has FXYE."""
    return "".join(f"{a:15.4f}{b:15.4f}{c:15.4f}\n" for a, b, c in rows)


#: Six (intensity, esd) pairs — twelve numbers, and **twelve divides by three**,
#: which is the whole trap: that was the only gate a non-CONS bank had to pass
#: before being read as three-column FXYE.  The values are chosen so the wrong
#: reading comes out *ascending* and therefore survives ``ascending``'s
#: non-monotone refusal: every third number (10, 20, 30, 40) rises.
_ESD_PAIRS = [(10.0, 3.2), (100.0, 20.0), (105.0, 10.2),
              (30.0, 5.5), (120.0, 40.0), (130.0, 11.4)]


@pytest.mark.parametrize("bintype", [
    "LOG6",                                 # a flight time on a clock with no table
    "COND", "CONQ", "LPSD", "EDS",          # d-spacing, Q, detector position, energy
])
def test_a_bintype_whose_axis_has_nowhere_to_go_is_refused_by_name(tmp_path, bintype):
    """`PatternData` holds a 2θ and a flight time; these are neither.

    Read as FXYE — which is what a non-``CONS`` bank was once forced into — the
    file's own x column comes back divided by 100 and labelled degrees, so a
    d-spacing or a Q presents as a perfectly plausible scan.  This is the axis
    policy's *recognisably something else* row reached through the bintype, and
    the refusal names the file, the bintype and what its axis actually holds.

    `COND` and `CONQ` are in the list on purpose: they share three characters
    with `CONS` and are different axes, so they are what a prefix match would
    have swallowed.  `LOG6` is here rather than beside the two TOF bintypes read
    below because its step table is the Los Alamos Model 6 clock's and is not in
    the data file at all — the axis is a flight time and is still not
    establishable.
    """
    tof = [1000.0 + 250.0 * i for i in range(37)]
    rows = [(t, 500.0, 22.4) for t in tof]
    p = write_gsas(tmp_path / f"{bintype.lower()}.gsa", bintype=bintype,
                   flag="FXYE", body=gsas_fxye_rows(rows), nchan=len(rows))
    with pytest.raises(ValueError) as e:
        rx.read_pattern(p)
    assert p.name in str(e.value) and bintype in str(e.value)

    # the same bytes with the one bintype that *is* established parse, so the
    # refusal above is the bintype's doing and not a broken fixture
    ok = write_gsas(tmp_path / "cons.gsa", bintype="CONS", flag="FXYE",
                    body=gsas_fxye_rows(rows), nchan=len(rows))
    assert rx.read_pattern(ok).two_theta[0] == pytest.approx(10.0)


@pytest.mark.parametrize("bintype", ["RALF", "SLOG", "TIME_MAP"])
def test_a_tof_bintype_with_its_own_x_column_reads_as_microseconds(tmp_path, bintype):
    """The other half of the same decision, now the axis has somewhere to go.

    **The bintype decides the fold**, which is the whole point: these are the
    identical bytes the ``CONS`` control below reads as centidegrees, and the
    manual's own words for an FXYE x column are "centidegrees for CW data or
    microseconds for TOF data".
    """
    tof = [1000.0 + 250.0 * i for i in range(37)]
    rows = [(t, 500.0, 22.4) for t in tof]
    p = write_gsas(tmp_path / f"{bintype.lower()}_fxye.gsa", bintype=bintype,
                   flag="FXYE", body=gsas_fxye_rows(rows), nchan=len(rows))
    data = rx.read_pattern(p)
    assert data.axis == "tof"
    assert data.two_theta is None
    assert data.tof[0] == pytest.approx(1000.0)
    assert data.tof[-1] == pytest.approx(tof[-1])

    ok = write_gsas(tmp_path / "cons.gsa", bintype="CONS", flag="FXYE",
                    body=gsas_fxye_rows(rows), nchan=len(rows))
    assert rx.read_pattern(ok).two_theta[0] == pytest.approx(10.0)


def test_a_ralf_bank_of_esd_pairs_is_not_read_as_three_column_fxye(tmp_path):
    """The bintype/type-flag conflation, at the value count that hid it.

    A bank's binning says nothing about how its records are packed, so a ``RALF``
    bank whose flag says ``ESD`` holds (intensity, esd) pairs — but the old code
    forced every non-``CONS`` bank to FXYE unless its value count failed a
    divisible-by-three test, which twelve numbers pass.  Six channels then came
    back as four points whose 2θ were intensities and whose intensities were
    esds, ascending and plausible.
    """
    flat = [v for pair in _ESD_PAIRS for v in pair]
    assert len(flat) % 3 == 0                    # the fixture really is the trap
    body = gsas_esd_rows(_ESD_PAIRS)
    p = write_gsas(tmp_path / "ralf_esd.gsa", bintype="RALF", flag="ESD",
                   body=body, nchan=len(_ESD_PAIRS))
    with pytest.raises(ValueError) as e:
        rx.read_pattern(p)
    assert p.name in str(e.value) and "RALF" in str(e.value)

    # and the identical records under the established bintype read as the pairs
    # they are — which is what says the flag was never the problem
    ok = write_gsas(tmp_path / "cons_esd.gsa", bintype="CONST", flag="ESD",
                    body=body, nchan=len(_ESD_PAIRS))
    d = rx.read_pattern(ok)
    assert d.intensity == [y for y, _ in _ESD_PAIRS]
    assert d.sigma == [s for _, s in _ESD_PAIRS]
    assert d.two_theta == [pytest.approx(10.0 + 2.5 * i)
                           for i in range(len(_ESD_PAIRS))]


def test_an_unrecognised_bintype_is_refused_rather_than_assumed(tmp_path):
    """A bintype the manual does not define is the weaker case of the same rule:
    what its x axis means is not established *at all*, so there is nothing to
    fall back to."""
    p = write_gsas(tmp_path / "mystery.gsa", bintype="QSTEP", flag="FXYE",
                   body=gsas_fxye_rows([(1000.0, 5.0, 2.2), (1100.0, 6.0, 2.4)]),
                   nchan=2)
    with pytest.raises(ValueError, match="QSTEP"):
        rx.read_pattern(p)


@pytest.mark.parametrize("flag", ["ALT", "FXY"])
def test_a_type_flag_with_no_layout_here_is_refused_by_name(tmp_path, flag):
    """Both were read as *counts only* — the STD default, reached silently.

    An ALT record holds x, intensity and an error; an FXY record holds x and
    intensity.  Neither layout is implemented, and falling through to STD put
    the file's own x column into the intensity array and synthesized an axis
    from the bank record in its place.  The output even said so: the pattern
    came back tagged ``gsas-alt``, the flag used as a label and not a decision.
    """
    body = ("".join(f"{t * 100:8.0f}{y:7.0f}{e:6.0f}\n"
                    for t, y, e in [(10.0, 100.0, 10.0), (11.0, 5000.0, 71.0),
                                    (12.0, 120.0, 11.0)])
            if flag == "ALT" else
            "".join(f"{t:12.5f} {y:12.3f}\n"
                    for t, y in [(10.0, 100.0), (11.0, 5000.0), (12.0, 120.0)]))
    p = write_gsas(tmp_path / f"{flag.lower()}.gsa", bintype="CONS", flag=flag,
                   body=body, nchan=3)
    with pytest.raises(ValueError) as e:
        rx.read_pattern(p)
    assert p.name in str(e.value) and flag in str(e.value)


def test_an_unrecognised_type_flag_is_refused_rather_than_read_as_std(tmp_path):
    """The general case: a flag nobody recognises says nothing about a layout,
    so there is no default that is better than a refusal."""
    p = write_gsas(tmp_path / "mystery_flag.gsa", bintype="CONS", flag="XYZW",
                   body="  10 20 30 40\n", nchan=4)
    with pytest.raises(ValueError, match="XYZW"):
        rx.read_pattern(p)


@pytest.mark.parametrize("coeffs", [
    (1000.0, 20.0, 0, 0),        # the shape every real fixture writes
    (1000.0, 20.0),              # c3/c4 omitted
    (1000.0, 20.0, 0),           # an *odd* coefficient count — the trap below
])
def test_a_bank_stating_no_type_flag_is_still_read_as_std(tmp_path, coeffs):
    """``STD`` is the default and has to stay one, which is what makes refusing
    an unrecognised flag a narrow change rather than a wide one.

    The third row is why the flag is matched as a **keyword**: the flag is the
    last field on the record, after the bintype's coefficients, so a record
    writing an odd number of them leaves a coefficient in the flag's position.
    Reading ``0`` there as a flag would refuse a file that parses correctly —
    and before this change it was read as one, and tagged the pattern
    ``gsas-0``.
    """
    p = write_gsas(tmp_path / "noflag.gsa", bintype="CONST", flag=None,
                   body="      10      20      30      40\n", nchan=4,
                   coeffs=coeffs)
    d = rx.read_pattern(p)
    assert d.intensity == [10.0, 20.0, 30.0, 40.0]
    assert d.two_theta == [pytest.approx(10.0 + 0.2 * i) for i in range(4)]
    assert d.sigma is None                       # counts only, Poisson fallback
    assert d.metadata["format"] == "gsas-std"


# -------------------------------------------------- gsas STD: (I2, F6.0) fields

def gsas_std_rows(pairs):
    """(counter number, value) pairs as STD records, packed **literally**.

    Larson & Von Dreele (2004), LAUR 86-748, "GSAS raw powder file", p. 217:
    ``(10(I2,F6.0))`` as ``(NCTR(I), YO(I))``, ten 8-character fields to a
    record.  ``None`` as a counter number writes the field blank.  Nothing is
    imported from ``rietx.io.formats.gsas``.
    """
    fields = [("  " if n is None else f"{n:2d}") + f"{v:6.0f}" for n, v in pairs]
    assert all(len(f) == 8 for f in fields)
    return "".join("".join(fields[i:i + 10]) + "\n"
                   for i in range(0, len(fields), 10))


#: Counts that do not track the counter numbers: the counter number steps
#: 3 → 20 → 1 partway through while the counts run on smoothly, which is the
#: shape of the GSAS-II tutorial pattern the misread was found on (#1061).
_STD_COUNTS = [29.0, 24.0, 27.0, 21.0, 22.0, 32.0, 29.0, 24.0, 22.0, 25.0,
               31.0, 28.0, 1684.0, 999999.0, 30.0]
_STD_COUNTERS = [3] * 6 + [20] * 6 + [1] * 3


def test_an_std_bank_that_writes_its_counter_numbers_reads_the_counts(tmp_path):
    """The counter number is a field of its own and never enters the intensity.

    Split on whitespace, these 15 fields came back as 30 numbers, the counter
    numbers alternating with the counts and cut at the channel count, so the
    first half of the counts lay on the whole axis.  999 999 fills its six
    characters, as the manual allows.
    """
    p = write_gsas(tmp_path / "counters.gda", bintype="CONST", flag=None,
                   body=gsas_std_rows(zip(_STD_COUNTERS, _STD_COUNTS)),
                   nchan=len(_STD_COUNTS), nrec=2, coeffs=(600, 5, 0, 0))
    notes: list = []
    d = rx.read_pattern(p, diagnostics=notes)
    assert d.intensity == _STD_COUNTS
    assert len(d.two_theta) == len(_STD_COUNTS)
    assert d.two_theta[0] == pytest.approx(6.0)
    assert d.two_theta[-1] == pytest.approx(6.0 + 0.05 * 14)
    # the esd stays the Poisson fallback on the value as written: the manual
    # states σ = √I only, and not how it follows for NCTR > 1 (#1061)
    assert d.sigma is None
    assert d.metadata["format"] == "gsas-std"
    # ... and the report says so: file, code and the NCTR range found
    scaled = [n for n in notes if n.code == "PATTERN_INTENSITY_SCALED"]
    assert len(scaled) == 1
    assert "counters.gda" in scaled[0].message
    assert "run 1 to 20" in scaled[0].message
    assert scaled[0].where == ["intensity", "sigma"]


@pytest.mark.parametrize("counter", [None, 0, 1])
def test_a_blank_zero_or_unit_counter_number_reads_the_same(tmp_path, counter):
    """"If NCTR is zero or missing it is taken as one" — and the counts are equal."""
    p = write_gsas(tmp_path / "unit.gda", bintype="CONST", flag="STD",
                   body=gsas_std_rows((counter, v) for v in _STD_COUNTS),
                   nchan=len(_STD_COUNTS), nrec=2, coeffs=(600, 5, 0, 0))
    notes: list = []
    assert rx.read_pattern(p, diagnostics=notes).intensity == _STD_COUNTS
    assert not [n for n in notes if n.code == "PATTERN_INTENSITY_SCALED"]


@pytest.mark.parametrize("bad, where", [
    (" x    29", "first two characters"),        # a counter number that is not one
    (" 3  ab12", "last six characters"),          # a value that is not a number
    (" 3      ", "last six characters"),          # a counter number and no value
])
def test_an_std_field_out_of_layout_is_refused_by_name(tmp_path, bad, where):
    body = gsas_std_rows([(1, 10.0)]).rstrip("\n") + bad[:8] + "\n"
    p = write_gsas(tmp_path / "bad.gda", bintype="CONST", flag="STD",
                   body=body, nchan=2, coeffs=(600, 5, 0, 0))
    with pytest.raises(ValueError) as e:
        rx.read_pattern(p)
    msg = str(e.value)
    assert p.name in msg and "STD" in msg and where in msg
    assert "characters 9-16 of data record 1" in msg


def _gsas_behind_long_time_map(path, *, table_rows, data_rows=40):
    """A ``TIME_MAP`` bank behind a step table long enough to push its ``BANK``
    record past the sniff window — the shape of a real HIPD@LANSCE file
    (``vnb5053.dat`` from the GSAS distribution's examples), packed literally
    here because that file cannot be vendored (its data carries the Regents of
    the University of California's copyright, which the distribution's own notice
    does not waive).

    The layout is written out, never taken from the parser: a ``TIME_MAP``
    header line, ``table_rows`` records of ten 8-column integers (the tabulated
    step map), then a bank record naming ``TIME_MAP`` with its *one* coefficient
    — the map number — and an ``STD`` flag, then counts.  The single coefficient
    is the point: a real TIME_MAP bank writes a lone map number where a CONS
    bank writes a start angle and a step, so its record does not fit the CONS
    field count.
    """
    lines = ["TIME_MAP10   703   71 TIME_MAP  50 CONLOG[0.30:0.0005]"]
    lines += ["".join(f"{1000 + r * 10 + k:8d}" for k in range(10))
              for r in range(table_rows)]
    bank_offset = len(("\n".join(lines) + "\n").encode("utf-8"))
    lines.append("BANK  1  7550  755 TIME_MAP   1 STD 00000000")
    lines += ["".join(f"{100 + r * 10 + k:8d}" for k in range(10))
              for r in range(data_rows)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path, bank_offset


def test_a_bank_past_the_sniff_window_is_still_claimed_as_gsas(tmp_path):
    """A ``TIME_MAP`` step table can push the first ``BANK`` record past 4 kB
    (the real ``vnb5053.dat``: byte 6068), and the sniff once read only 4 kB —
    so a real GSAS file was not claimed and fell to the ``xy`` catch-all, which
    read its fixed-format records as columns and refused with the wrong cause
    (a 2θ axis it never had).  The 64 kB window holds it (WP-2006 Ruling 19).
    """
    from rietx.io.formats.base import HEAD_BYTES
    p, bank_offset = _gsas_behind_long_time_map(
        tmp_path / "vnb.dat", table_rows=4096 // 80 + 30)
    assert 4096 < bank_offset < HEAD_BYTES   # past the old window, inside this one
    assert identify_format(p).name == "gsas"


def test_a_time_map_bank_past_the_window_refuses_by_name_not_as_missing(tmp_path):
    """Once the sniff claims it, the bank is refused for *what it is* — a
    TIME_MAP flight-time bank — not as a 2θ-direction error (unfixed sniff, from
    ``xy``) and not as a missing BANK record.

    That last is why the bintype is read off a *loose* header match: a real
    TIME_MAP bank writes one coefficient where the strict CONS record parse
    needs two, so matching with that parse first skipped the bank and reported
    it absent — a file plainly holding a ``BANK`` record told it had none, and
    the by-name refusal #142 built never reached.
    """
    p, _ = _gsas_behind_long_time_map(
        tmp_path / "vnb.dat", table_rows=4096 // 80 + 30)
    with pytest.raises(ValueError) as e:
        rx.read_pattern(p)
    msg = str(e.value)
    assert p.name in msg and "TIME_MAP" in msg
    assert "no BANK record" not in msg


def test_a_time_map_bank_writes_one_coefficient_and_is_refused_by_name(tmp_path):
    """The bintype gate must not depend on the CONS coefficient count — and this
    isolates that from the sniff, the bank sitting well inside the window.

    A real TIME_MAP bank writes a single coefficient (the map number), so the
    strict CONS record regex — a start angle and a step, two coefficients —
    never matched it, and the by-name refusal sat behind a match a TIME_MAP bank
    cannot make; before this it came back ``no BANK record found``.  The axis
    decision is taken off the bank *header*, which every bintype shares, for
    exactly this reason.
    """
    p = write_gsas(tmp_path / "onecoeff.gsa", bintype="TIME_MAP", flag="STD",
                   body="     100     200     300\n", nchan=3, coeffs=(1,))
    with pytest.raises(ValueError) as e:
        rx.read_pattern(p)
    assert p.name in str(e.value) and "TIME_MAP" in str(e.value)


def test_a_cons_bank_whose_record_will_not_parse_refuses_by_name(tmp_path):
    """The loose-header read has its own failure mode, and it must not fall back
    to the pre-existing lie.

    A ``CONS`` bank matching the *header* but not the record — the bintype is
    read, the two coefficients a CONS bank owes are absent — is now reachable
    precisely because the header match is a relaxation of the record match.  It
    raises naming the file rather than falling through to ``no BANK record
    found``, which is the same defect this module fixed one bintype over: a file
    plainly containing a ``BANK`` line told it has none.
    """
    p = write_gsas(tmp_path / "nocoeff.gsa", bintype="CONS", flag="STD",
                   body="     100     200     300\n", nchan=3, coeffs=())
    with pytest.raises(ValueError) as e:
        rx.read_pattern(p)
    msg = str(e.value)
    assert p.name in msg
    assert "no BANK record found" not in msg, (
        "the header matched, so the refusal must say the record could not be "
        "read rather than claim the file has no bank at all")


# ---------------------------------------------------------------------- ras
DATA = Path(__file__).parent / "data"


def write_ras(path, rows, *, axis="TwoThetaTheta", unit_y="counts",
              step=None, speed=None, speed_unit=None, comment=None, extra=()):
    """One-scan ``.ras`` bytes.  Text format, so a writer module would buy the
    round-trip nothing — the circularity the binary formats need it for is in
    packing *offsets*, and there are none here."""
    header = [f'*MEAS_SCAN_AXIS_X "{axis}"', f'*MEAS_SCAN_UNIT_Y "{unit_y}"']
    for key, value in (("MEAS_SCAN_STEP", step), ("MEAS_SCAN_SPEED", speed),
                       ("MEAS_SCAN_SPEED_UNIT", speed_unit),
                       ("FILE_COMMENT", comment)):
        if value is not None:
            header.append(f'*{key} "{value}"')
    header.extend(extra)
    body = ["*RAS_INT_START"]
    body += [" ".join(f"{v}" for v in row) for row in rows]
    body.append("*RAS_INT_END")
    lines = (["*RAS_DATA_START", "*RAS_HEADER_START", *header, "*RAS_HEADER_END"]
             + body + ["*RAS_DATA_END"])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_the_real_scan_reads_and_carries_the_anode_its_header_names(tmp_path):
    """The fixture is a real SmartLab export (NIMS M-DaC_XRD, MIT), and what it
    proves that a synthetic file cannot is that these header keys are spelled
    the way an instrument actually spells them."""
    data = rx.read_pattern(DATA / "rigaku_nims.ras")

    assert identify_format(DATA / "rigaku_nims.ras").name == "ras"
    assert len(data.two_theta) == 3501
    assert (data.two_theta[0], data.two_theta[-1]) == (25.0, 60.0)
    assert data.metadata["anode"] == "Cu"
    assert data.metadata["wavelength"] == "1.540593"
    assert data.metadata["scan_count"] == "1"


def test_whole_counts_get_the_poisson_fallback_rather_than_an_invented_sigma():
    """``sigma is None`` is the *correct* answer here, not a missing one: the
    fallback √max(y,1) is exactly right for a raw count, and the file's
    intensities are integers to the last of 3501 points."""
    data = rx.read_pattern(DATA / "rigaku_nims.ras")

    assert data.sigma is None
    assert all(float(v).is_integer() for v in data.intensity)
    assert data.metadata["intensity_unit"] == "counts"      # and it agrees


def test_a_rate_gets_a_sigma_derived_from_the_counts_it_was_a_rate_of(tmp_path):
    """20 counts in 0.3 s is 66.6667 cps, and its σ is √20/0.3 — not √66.6667.
    The counting time comes from the header's own step and speed."""
    counts = [20, 31, 47, 53]
    t = 0.3
    p = write_ras(tmp_path / "rate.ras",
                  [(10.0 + 0.03 * i, round(c / t, 4)) for i, c in enumerate(counts)],
                  unit_y="cps", step=0.03, speed=6.0, speed_unit="deg/min")

    notes: list = []
    data = rx.read_pattern(p, diagnostics=notes)

    assert data.metadata["count_time_s"] == "0.3"
    assert data.sigma is not None
    for got, n in zip(data.sigma, counts):
        assert got == pytest.approx(n ** 0.5 / t, rel=1e-4)
    assert "PATTERN_INTENSITY_SCALED" not in [d.code for d in notes]


def test_the_speed_unit_is_read_because_deg_per_minute_is_not_deg_per_second(tmp_path):
    """The same numbers with the unit changed are a different counting time by a
    factor of 60, hence a σ wrong by √60. So the unit is read, and a header that
    does not state one leaves the time *unknown* rather than assumed."""
    rows = [(10.0 + 0.03 * i, round(c / 0.3, 4)) for i, c in enumerate([20, 31, 47, 53])]

    per_second = rx.read_pattern(write_ras(tmp_path / "s.ras", rows, unit_y="cps",
                                           step=0.03, speed=6.0, speed_unit="deg/sec"))
    unstated = rx.read_pattern(write_ras(tmp_path / "u.ras", rows, unit_y="cps",
                                         step=0.03, speed=6.0))

    # 0.005 s per step makes y·t nowhere near whole, so nothing is established
    assert per_second.sigma is None and unstated.sigma is None
    assert "count_time_s" not in unstated.metadata


def test_the_declared_intensity_unit_is_a_claim_and_does_not_decide_sigma(tmp_path):
    """Measured on real files: ``rigaku-xrd-analysis``'s ``example.ras`` declares
    counts and stores 84.3047, which no scale makes integral. Trusting the label
    there would apply √y to a quantity that is not a count, so the label is
    recorded and the arithmetic decides."""
    p = write_ras(tmp_path / "lying.ras",
                  [(10.0 + 0.004 * i, v) for i, v in
                   enumerate([84.3047, 84.1685, 73.4107, 75.6654])],
                  unit_y="counts", step=0.004, speed=2.0, speed_unit="deg/min")

    notes: list = []
    data = rx.read_pattern(p, diagnostics=notes)

    assert data.sigma is None
    assert data.metadata["intensity_unit"] == "counts"          # recorded verbatim
    scaled = [d for d in notes if d.code == "PATTERN_INTENSITY_SCALED"]
    assert len(scaled) == 1 and "0.12 s per point" in scaled[0].message


def test_a_rocking_curve_is_refused_rather_than_refined_as_a_pattern(tmp_path):
    """An ω scan is a real, common export whose points parse perfectly. Reading
    one as 2θ is the confident-wrong-cell class, so it is refused by name — the
    ``.chi`` axis policy one module over, applied to a header key."""
    p = write_ras(tmp_path / "rock.ras", [(15.55 + 0.004 * i, 84.0) for i in range(4)],
                  axis="Omega")

    with pytest.raises(ValueError) as refusal:
        rx.read_pattern(p)
    assert "rock.ras" in str(refusal.value) and "rocking curve" in str(refusal.value)


def test_an_unrecognised_axis_is_read_as_two_theta_and_says_so(tmp_path):
    p = write_ras(tmp_path / "odd.ras", [(10.0 + i, 5.0) for i in range(4)],
                  axis="TwoThetaChi")

    notes: list = []
    data = rx.read_pattern(p, diagnostics=notes)

    assert len(data.two_theta) == 4
    assert [d.code for d in notes if d.code == "PATTERN_X_AXIS_ASSUMED"]
    assert "*MEAS_SCAN_AXIS_X" in notes[0].message


def test_a_scan_is_selected_never_concatenated(tmp_path):
    """Two passes generally differ in step and counting time, so merging them
    puts two weighting regimes in one residual. ``scan=`` picks; nothing joins."""
    path = DATA / "rigaku_multiscan.ras"

    first = rx.read_pattern(path, scan=0)
    second = rx.read_pattern(path, scan=1)

    assert first.two_theta == [10.0, 10.5, 11.0]
    assert second.two_theta == [20.0, 20.5, 21.0]
    assert second.metadata["scan"] == "1"
    assert second.metadata["scan_count"] == "2"


def test_a_real_multi_scan_file_read_with_no_scan_is_refused():
    with pytest.raises(ScanNotChosen, match=r"(?s)holds 2 scans.*Shared by every scan: "
                       r"step 0\.5°, 3 points\..*list_scans\(path\).*"
                       r"scan=0: 10–11°, Low angle scan\n  scan=1: 20–21°, High"):
        rx.read_pattern(DATA / "rigaku_multiscan.ras")
    chosen: list = []
    rx.read_pattern(DATA / "rigaku_multiscan.ras", scan=1, diagnostics=chosen)
    assert chosen == [] or all(d.where != ["scan"] for d in chosen)


def test_what_every_scan_shares_is_said_once():
    """A reel of 101 scans differing only in ω: the range, step and point count
    tell none of them apart, so they are said once and each line carries what
    does."""
    with pytest.raises(ScanNotChosen) as refused:
        rx.read_pattern(DATA / "panalytical_mesh.xrdml")
    head, *lines = str(refused.value).split("\n")
    assert "Shared by every scan: 67.45–69.95°, step 0.009846°, 255 points." in head
    assert len(lines) == 101
    assert lines[0] == "  scan=0: 2Theta 67.45–69.95°, Omega 60.97°"
    assert not any("points" in line for line in lines)


def test_the_index_command_refuses_in_its_own_spelling_and_takes_scan(capsys):
    """The command line has no ``scan=``, so its refusal says ``--scan`` and a
    usage error replaces the traceback."""
    from rietx.cli import main

    with pytest.raises(SystemExit) as stop:
        main(["index", str(DATA / "rigaku_multiscan.ras"), "--wavelength", "1.54"])
    assert stop.value.code == 2
    err = capsys.readouterr().err
    assert "Pass --scan <n>" in err and "--scan 1: 20–21°" in err
    assert "list_scans" not in err                     # no python call on a shell


def test_a_scan_the_file_does_not_have_is_refused_by_number():
    with pytest.raises(ValueError, match="holds 2 scan"):
        rx.read_pattern(DATA / "rigaku_multiscan.ras", scan=7)


def test_listing_scans_labels_them_with_what_the_file_calls_them():
    """A picker showing "Scan 0" and "Scan 1" has told the user nothing they did
    not already know."""
    scans = list_scans(DATA / "rigaku_multiscan.ras")

    assert [s.label for s in scans] == ["Low angle scan", "High angle scan"]
    assert [s.two_theta_range for s in scans] == [(10.0, 11.0), (20.0, 21.0)]
    assert [s.n_points for s in scans] == [3, 3]


def test_listing_scans_of_a_format_that_has_none_is_a_refusal_not_an_empty_list():
    """"This file has one scan" and "this format has no scan structure" are
    different answers, and only the second is true of a pdCIF."""
    with pytest.raises(ValueError, match="one measurement per file"):
        list_scans(DATA / "nist_srm660c_100a.cif")


def test_a_constant_attenuator_column_is_read_in_silence():
    """One factor over the whole scan scales every point alike, so nothing a
    refinement of the scan reads rests on whether it was applied (WP-2004)."""
    notes: list = []
    data = rx.read_pattern(DATA / "rigaku_three_column.ras", diagnostics=notes)

    assert data.intensity == [250.0, 310.5, 480.2, 390.7]     # column 2, untouched
    assert "RAS_ATTENUATOR_PRESENT" not in [d.code for d in notes]


def test_choosing_a_scan_and_enumerating_them_are_two_halves_of_one_fact():
    """The biconditional: a format that lets a caller choose a scan must be able
    to say what there is to choose between, and one that cannot hold several has
    nothing to enumerate."""
    for fmt in PATTERN_FORMATS:
        assert ("scan" in fmt.options) == (fmt.scans is not None), fmt.name


def test_every_key_a_reader_writes_is_one_the_vocabulary_declares():
    """Two consumers *match* on these keys — the wizard's anode pre-selection and
    the scan count in a preview — and neither can match on a name each reader
    spells for itself."""
    for fixture in ("rigaku_nims.ras", "11BM_NAC.fxye", "qarr/corundum.prn",
                    "nist_srm660c_100a.cif"):
        keys = set(rx.read_pattern(DATA / fixture).metadata)
        assert keys <= set(METADATA_KEYS), (fixture, keys - set(METADATA_KEYS))
    assert all(prose for prose in METADATA_KEYS.values())

    with pytest.raises(ValueError, match="undeclared pattern metadata key"):
        metadata(source_file="a.ras", detector_serial="XYZ")


def test_the_schema_is_a_parser_boundary_like_any_other(tmp_path):
    """A ``PatternData`` validator is the last boundary a reader crosses, and its
    refusal must name the file like every other one.

    Found by the truncation harness rather than by reading: a ``.XRA`` cut short
    enough to lose its ``BANK`` record fell through to ``xy``, parsed one point,
    and raised pydantic's report — which passed "the refusal names the file"
    only because pydantic *echoed* the metadata dict, filename included. One
    more metadata key pushed the name past that echo's truncation and the
    invariant failed, having never held.
    """
    p = write_xy(tmp_path / "onepoint.xy", [15.0], [3.0])

    with pytest.raises(ValueError) as refusal:
        rx.read_pattern(p)
    message = str(refusal.value)
    assert "onepoint.xy" in message and "at least 2 points" in message
    assert "pydantic" not in message and "validation error" not in message


# --------------------------------------------------------------- philips rd
def test_a_philips_rd_reproduces_its_own_prn_conversion_bit_for_bit():
    """The strongest claim any binary reader here makes, and it is available
    only because the IUCr CPD kit publishes the *same scans* in two formats:
    ``qarr/corundum.rd`` is the original logged file and ``qarr/corundum.prn``
    is a conversion of it that this repo already committed for the QPA
    acceptance.  So the oracle is independent of everything in this module."""
    rd = rx.read_pattern(DATA / "qarr" / "corundum.rd")
    prn = rx.read_pattern(DATA / "qarr" / "corundum.prn")

    assert rd.intensity == prn.intensity          # all 7251, exactly
    assert rd.two_theta == pytest.approx(prn.two_theta, abs=5e-10)
    assert rx.io.readers.identify_format(DATA / "qarr" / "corundum.rd").name \
        == "philips_rd"


def test_the_rd_intensities_are_root_compressed_not_raw():
    """Read raw, the ``uint16`` gives a profile with every peak in the right
    place and every intensity wrong — the failure no reader can see in its own
    output.  The gap is large and one-directional, so this cannot pass by
    accident: the raw maximum is 829 where the count is 6872."""
    import numpy as np

    raw = np.frombuffer((DATA / "qarr" / "corundum.rd").read_bytes(),
                        dtype="<u2", count=7251, offset=250).astype(np.int64)
    data = rx.read_pattern(DATA / "qarr" / "corundum.rd")

    assert raw.max() == 829
    assert max(data.intensity) == 6872.0
    assert data.intensity == [float(v * v // 100) for v in raw]


def test_the_two_prn_converters_disagree_by_one_count_on_exactly_one_file():
    """``qarr/cpd-1e.rd`` is committed because it is the exception, and the
    fixture exists so a successor does not "fix" the reader to chase it: the
    kit's ``.prn`` converter truncates on fifteen files and this one's rounds.
    The reader truncates — what xylib and the other fifteen conversions do — so
    this file is off by exactly one count where the rounding differs, and by
    nothing anywhere else."""
    rd = rx.read_pattern(DATA / "qarr" / "cpd-1e.rd")
    prn = rx.read_pattern(DATA / "qarr" / "cpd-1e.prn")

    off = [b - a for a, b in zip(rd.intensity, prn.intensity) if a != b]
    assert set(off) == {1.0}
    assert len(off) == 2108


def test_a_philips_rd_reports_the_anode_it_states_twice():
    """The anode is the one enumerated code with a consumer, and decoding it
    makes the file say ``Cu`` twice — once as the code at offset 85 and once as
    λα1 — which is what lets ``suggest_instrument`` resolve by agreement."""
    from rietx.gui.imports import suggest_instrument

    data = rx.read_pattern(DATA / "qarr" / "corundum.rd")

    assert data.metadata["anode"] == "Cu"
    assert data.metadata["wavelength"] == "1.540562"
    assert data.metadata["sample"] == "CPD RR Corundum"
    assert suggest_instrument(data.metadata)["radiation"] == "CuKa"


def test_a_wrong_data_offset_is_caught_by_the_maximum_value_field(tmp_path):
    """Offset 136 holds ``max(v)`` in all 28 real files and is in no published
    description.  It is the sharpest of the three gates because a ``.rd`` read
    at the wrong offset still *looks* like a diffraction pattern."""
    from tests.writers_xrd import CORUNDUM_HEAD, write_philips_rd

    p = write_philips_rd(tmp_path / "lying.rd", CORUNDUM_HEAD, stated_max=999)

    with pytest.raises(ValueError, match="records a maximum stored value of 999"):
        rx.read_pattern(p)


def test_a_length_that_disagrees_with_the_header_is_refused(tmp_path):
    from tests.writers_xrd import CORUNDUM_HEAD, write_philips_rd

    p = write_philips_rd(tmp_path / "short.rd", CORUNDUM_HEAD, end=99.0)

    with pytest.raises(ValueError, match=r"short\.rd is V3RD.*should be"):
        rx.read_pattern(p)


def test_bytes_past_the_last_point_are_refused(tmp_path):
    """Same gate from the other side: the header says how long the file is."""
    from tests.writers_xrd import CORUNDUM_HEAD, write_philips_rd

    p = write_philips_rd(tmp_path / "trailing.rd", CORUNDUM_HEAD,
                         trailing=b"\x01\x02")

    with pytest.raises(ValueError, match="and it is"):
        rx.read_pattern(p)


def test_a_v5_reads_only_when_the_length_gate_holds(tmp_path):
    """V5 has no real file anywhere and its data offset rests on one description
    copied twice.  It is read because ``n`` comes from the header, so
    ``len == 810 + 2n`` tests the header offsets and the data start jointly and
    a wrong 810 cannot shift the pattern silently.  The refusal says so."""
    from tests.writers_xrd import CORUNDUM_HEAD, write_philips_rd

    counts = CORUNDUM_HEAD
    good = write_philips_rd(tmp_path / "good.sd", counts, version=b"V5RD")

    assert rx.read_pattern(good).intensity == [float(c) for c in counts]

    # the same bytes claiming to be V5 with a V3-sized header: 560 bytes short
    v3 = write_philips_rd(tmp_path / "mislabelled.sd", counts)
    raw = bytearray(v3.read_bytes())
    raw[:4] = b"V5RD"
    (tmp_path / "mislabelled.sd").write_bytes(bytes(raw))

    with pytest.raises(ValueError, match="No V5 file was obtainable anywhere"):
        rx.read_pattern(tmp_path / "mislabelled.sd")


def test_a_damaged_angle_triple_is_refused_by_name_not_by_overflow(tmp_path):
    """The three doubles at offset 214 are bytes like any other, and a damaged
    header can hold a denormal step or an infinity.  ``round()`` answers those
    with an ``OverflowError`` that names neither the file nor the field — and
    ``OverflowError`` is outside every caller's allowlist, so it reaches the GUI
    import route as a 500 rather than as a refusal."""
    import struct

    for step, start, end in ((5e-324, 5.0, 50.0),       # span overflows
                             (0.02, 5.0, float("inf")),  # so does the range
                             (float("nan"), 5.0, 50.0)):
        buf = bytearray(b"\x00" * 300)
        buf[0:4] = b"V3RD"
        buf[214:238] = struct.pack("<3d", step, start, end)
        p = tmp_path / f"damaged_{step:g}_{end:g}.rd"
        p.write_bytes(bytes(buf))

        with pytest.raises(ValueError, match="which is not a scan"):
            rx.read_pattern(p)


def test_philips_rd_and_bruker_raw_are_disjoint_in_both_directions(tmp_path):
    """``.raw`` is written by six unrelated vendors and ``.rd`` by two, so
    neither reader may trust a suffix.  Both match on magic bytes, so a Philips
    file named ``.raw`` still reaches this reader and a Bruker file named
    ``.rd`` still reaches that one."""
    from tests.writers_xrd import CORUNDUM_HEAD, write_philips_rd, write_raw4

    philips = write_philips_rd(tmp_path / "philips.raw", CORUNDUM_HEAD)
    bruker = write_raw4(tmp_path / "bruker.rd", [
        dict(start=10.0, step=0.02, intensity=[500.0 + i % 7 for i in range(50)])])

    assert rx.io.readers.identify_format(philips).name == "philips_rd"
    assert rx.io.readers.identify_format(bruker).name == "bruker_raw"


# ---------------------------------------------------------------------- udf
#: The 19 keys every one of the 56 real ``.udf`` files carries, in their order,
#: with the values an ASU PANalytical Aeris wrote on 3 June 2025.  No real file
#: can be vendored — all three repositories holding them declare no licence — so
#: the header is reproduced as *facts read off them* (`tests/data/README.md`
#: § Philips has the table) and the tests below synthesize from it.
AERIS_HEADER = [
    ("SampleIdent", "2025_06_03_CeO2_3_60_8min"),
    ("Title1", "CeO2 Standard"),
    ("Title2", ""),
    ("DiffrType", "?"),
    ("DiffrNumber", "1"),
    ("Anode", "Cu"),
    ("LabdaAlpha1", " 1.540598"),
    ("LabdaAlpha2", " 1.544426"),
    ("RatioAlpha21", " 0.50000"),
    ("DivergenceSlit", "Fixed, 1/2"),
    ("ReceivingSlit", "UNDEFINED"),
    ("MonochromatorUsed", "NO"),
    ("GeneratorVoltage", "  40"),
    ("TubeCurrent", "  15"),
    ("FileDateTime", "03-jun-2025 15:55"),
    ("ScanType", "CONTINUOUS"),
    ("ScanStepTime", " 18.87"),
]

#: PyXRD's own inline UDF test data, verbatim under **BSD-2** — the one
#: vendorable fixture this format has.  Unlike its ``.rd`` sibling it is valid
#: as committed: UDF is plain ASCII, so the raw-string prefix does it no harm.
#: It carries **5** of the 19 keys, and ends its block ``0/`` where every real
#: file ends ``425,/``, which is the evidence that the comma is optional.
PYXRD_UDF_FIXTURE = """SampleIdent,Sample5 ,/
Title1,Dat2rit program ,/
Title2,Sample5 ,/
DataAngleRange,   5.0000, 5.6400,/
ScanStepSize,     0.020,/
RawScan
    8000,    7000,    6000,    5000,    4000,    3000,    2000,    1000
    800,     700,     600,     500,     400,     300,     200,     100
    80,      70,      60,      50,      40,      30,      20,      10
    8,       7,       6,       5,       4,       3,       2,       1
    0/"""


def write_udf(path, values, *, lo=3.00043, step=0.01086644,
              hi=None, header=AERIS_HEADER, marker="RawScan", comma=True):
    """A ``.udf`` in the real files' shape: 19 keys, a marker, eight per line.

    ``hi`` defaults to the end angle the range and step imply, so a caller that
    wants the two to *disagree* has to say so — which is the gate under test.
    """
    hi = lo + step * (len(values) - 1) if hi is None else hi
    lines = [f"{k},{v},/" for k, v in header]
    lines += [f"DataAngleRange, {lo:9.5f}, {hi:9.5f},/",
              f"ScanStepSize, {step:.11f},/", marker]
    rows = [values[i:i + 8] for i in range(0, len(values), 8)]
    body = [",".join(f"{v:8.0f}" for v in row) for row in rows]
    path.write_text("\n".join(lines) + "\n" + ",\n".join(body)
                    + ("," if comma else "") + "/\n", encoding="utf-8")
    return path


def test_a_udf_reconstructs_its_axis_and_reports_what_the_header_knows(tmp_path):
    """The abscissa is not stored: it is ``DataAngleRange`` plus ``ScanStepSize``."""
    counts = [3819, 3775, 3890, 3829, 3764, 3811, 3894, 3752, 3827, 3784]
    p = write_udf(tmp_path / "aeris.udf", counts)

    data = rx.read_pattern(p)

    assert rx.io.readers.identify_format(p).name == "udf"
    assert len(data.two_theta) == 10
    assert data.two_theta[0] == pytest.approx(3.00043)
    assert data.two_theta[1] - data.two_theta[0] == pytest.approx(0.01086644)
    assert data.intensity == [float(c) for c in counts]
    assert data.metadata["anode"] == "Cu"
    assert data.metadata["wavelength"] == "1.540598"
    assert data.metadata["wavelength_alpha2"] == "1.544426"
    # whole numbers are counts, whose σ is the package's Poisson fallback
    assert data.sigma is None


def test_a_udf_value_may_contain_commas_so_a_line_splits_on_the_first_only(tmp_path):
    """``DivergenceSlit,Fixed, 1/2,/`` is two fields and ``Title1`` runs to ten
    in the real corpus.  Splitting on every comma is the obvious parse and would
    make the title ``CeO2`` and the slit ``Fixed``."""
    header = [(k, v) for k, v in AERIS_HEADER if k != "Title1"]
    header.insert(1, ("Title1", "CBN - Sorbic Acid, Slurry, Heptane, 5/9/25, JL"))
    p = write_udf(tmp_path / "commas.udf", [10, 20, 30, 40], header=header)

    data = rx.read_pattern(p)

    assert data.metadata["title"] == "CBN - Sorbic Acid, Slurry, Heptane, 5/9/25, JL"


def test_an_empty_udf_value_is_a_present_key_not_an_absent_one(tmp_path):
    """``Title2,,/`` occurs in nearly every real file."""
    p = write_udf(tmp_path / "empty.udf", [10, 20, 30, 40])

    data = rx.read_pattern(p)

    # Title2 is empty in AERIS_HEADER and no metadata key claims it; what the
    # test pins is that the *parse* survived it and the next keys still landed
    assert data.metadata["sample"] == "2025_06_03_CeO2_3_60_8min"
    assert "title" in data.metadata


def test_a_udf_whose_two_length_statements_disagree_is_refused(tmp_path):
    """The file says how long it is twice — a range plus a step, and a count of
    values — and the two agree in all 56 real files.  A disagreement puts the 2θ
    of *every* point in doubt, so it is a contradiction and not a repair."""
    p = write_udf(tmp_path / "short.udf", [10, 20, 30, 40], hi=3.1)

    with pytest.raises(ValueError, match=r"short\.udf.*points.*data block holds 4"):
        rx.read_pattern(p)


def test_a_udf_step_that_is_not_a_number_is_refused_by_name(tmp_path):
    """``DataAngleRange`` and ``ScanStepSize`` are free text, so ``nan`` and
    ``inf`` parse as floats and a denormal step overflows the point count.
    ``round()`` refuses all three without naming the file — an ``OverflowError``
    on the infinities, a bare ``ValueError`` on the NaN — so the scan gate asks
    for a finite span rather than only for a positive one."""
    for step in ("5e-324", "nan", "inf"):
        p = tmp_path / f"bad_{step}.udf"
        p.write_text(f"DataAngleRange, 5.0, 50.0,/\nScanStepSize, {step},/\n"
                     "RawScan\n1,2,3,/\n", encoding="utf-8")

        with pytest.raises(ValueError, match="do not describe a scan"):
            rx.read_pattern(p)


def test_the_terminating_comma_is_optional(tmp_path):
    """Every real file ends ``425,/``; PyXRD's vendorable fixture ends ``0/``."""
    a = write_udf(tmp_path / "with.udf", [10, 20, 30, 40], comma=True)
    b = write_udf(tmp_path / "without.udf", [10, 20, 30, 40], comma=False)

    assert rx.read_pattern(a).intensity == rx.read_pattern(b).intensity


def test_the_vendorable_pyxrd_fixture_parses_on_five_keys(tmp_path):
    """It carries 5 of the 19 keys, so the reader must require only the two that
    make an abscissa — a vocabulary check would reject the one file that ships."""
    p = tmp_path / "pyxrd.udf"
    p.write_text(PYXRD_UDF_FIXTURE, encoding="utf-8")

    data = rx.read_pattern(p)

    assert rx.io.readers.identify_format(p).name == "udf"
    assert len(data.two_theta) == 33
    assert data.two_theta[0] == pytest.approx(5.0)
    assert data.two_theta[-1] == pytest.approx(5.64)
    assert data.intensity[0] == 8000.0 and data.intensity[-1] == 0.0
    assert "anode" not in data.metadata


def test_a_udf_derives_no_counting_time_from_scan_step_time(tmp_path):
    """``ScanStepTime`` is not seconds per step on a PIXcel-class detector: the
    Aeris writes 18.87 for a scan its own name calls eight minutes over 5246
    points.  Recording it as ``count_time_s`` would make every derived σ wrong."""
    p = write_udf(tmp_path / "time.udf", [10, 20, 30, 40])

    assert "count_time_s" not in rx.read_pattern(p).metadata


def test_a_udf_with_scaled_intensities_withholds_sigma_and_says_so(tmp_path):
    """The format declares no intensity unit, so arithmetic is all there is."""
    p = tmp_path / "rate.udf"
    header = "\n".join(f"{k},{v},/" for k, v in AERIS_HEADER)
    p.write_text(header + "\nDataAngleRange,   3.00000,   3.06000,/\n"
                 "ScanStepSize, 0.02000,/\nRawScan\n"
                 "  3.5,  4.25,  5.75,  6.5,/\n", encoding="utf-8")

    notes: list = []
    data = rx.read_pattern(p, diagnostics=notes)

    assert data.sigma is None
    assert [n.code for n in notes] == ["PATTERN_INTENSITY_SCALED"]


def test_a_udf_seeds_the_instrument_hint_without_the_three_candidate_guess(tmp_path):
    """The header states the anode *and* both wavelengths exactly, so the hint
    resolves by agreement rather than by matching λ against Kα1/Kα2/weighted
    mean.  This is why ``RatioAlpha21`` earns no ``METADATA_KEYS`` entry: the
    CuKa preset already carries the 0.5 every real file states, so a declared
    key would have no consumer (WP-1076)."""
    from rietx.gui.imports import suggest_instrument

    p = write_udf(tmp_path / "hint.udf", [10, 20, 30, 40])

    hint = suggest_instrument(rx.read_pattern(p).metadata)

    assert hint["radiation"] == "CuKa"
    assert hint["why"].startswith("The header gives the anode")
    assert "the wavelength" in hint["why"]


# ---------------------------------------------------------------------- uxd
def write_uxd(path, ranges, *, anode="Cu", wl1=1.540600, radius=250.0):
    """A ``.uxd`` of one or more ranges.  No real ``.uxd`` could be vendored —
    the only obtainable ones are GPL or carry no licence at all — so these are
    synthesized, and every structural claim they make was verified against a
    real file first (`tests/data/README.md` names which)."""
    lines = ["; written by tests", "_FILEVERSION=2", f"_ANODE='{anode}'",
             f"_WL1={wl1:.6f}", f"_GONIOMETER_RADIUS={radius:.6f}"]
    for n, r in enumerate(ranges, start=1):
        lines.append(f"; (Data for Range number {n})")
        lines.append(f"_DRIVE='{r['drive']}'")
        for key in ("STEPTIME", "STEPSIZE", "START", "2THETA"):
            if key.lower() in r:
                lines.append(f"_{key}={r[key.lower()]:.6f}")
        lines.append(r["marker"])
        for row in r["rows"]:
            lines.append("   " + "      ".join(f"{v}" for v in row))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_the_block_marker_is_read_as_two_facts_not_looked_up_as_a_name(tmp_path):
    """``_2THETA`` means "there is a position column"; ``COUNTS``/``CPS`` is the
    unit.  Independent, so the four spellings are two bits rather than a table."""
    counts = [3, 5, 8, 6]
    paired = write_uxd(tmp_path / "paired.uxd", [dict(
        drive="COUPLED", marker="_2THETACOUNTS", steptime=1.0,
        rows=[(10.0 + 0.02 * i, c) for i, c in enumerate(counts)])])
    implied = write_uxd(tmp_path / "implied.uxd", [dict(
        drive="COUPLED", marker="_COUNTS", steptime=1.0, stepsize=0.02,
        start=10.0, rows=[(c,) for c in counts])])

    a, b = rx.read_pattern(paired), rx.read_pattern(implied)
    assert a.two_theta == pytest.approx(b.two_theta)     # start + i·step
    assert a.intensity == b.intensity == [3.0, 5.0, 8.0, 6.0]
    assert a.metadata["intensity_unit"] == "counts" and a.sigma is None


def test_a_cps_block_gets_its_sigma_from_steptime(tmp_path):
    """Structural, so it is trusted: unlike ``.ras``'s free-text unit field, the
    unit here is the token that opens the block and cannot disagree with it."""
    p = write_uxd(tmp_path / "rate.uxd", [dict(
        drive="COUPLED", marker="_2THETACPS", steptime=4.0,
        rows=[(10.0 + 0.02 * i, c / 4.0) for i, c in enumerate([12, 20, 33, 41])])])

    data = rx.read_pattern(p)

    assert data.metadata["intensity_unit"] == "cps"
    assert data.metadata["count_time_s"] == "4.0"
    for got, n in zip(data.sigma, [12, 20, 33, 41]):
        assert got == pytest.approx(n ** 0.5 / 4.0, rel=1e-9)


def test_a_cps_block_without_a_steptime_withholds_sigma_and_says_so(tmp_path):
    p = write_uxd(tmp_path / "nortime.uxd", [dict(
        drive="COUPLED", marker="_2THETACPS",
        rows=[(10.0 + 0.02 * i, 3.5 * i + 1) for i in range(4)])])

    notes: list = []
    data = rx.read_pattern(p, diagnostics=notes)

    assert data.sigma is None
    assert [d.code for d in notes] == ["PATTERN_INTENSITY_SCALED"]


def test_the_drive_decides_the_axis_because_the_marker_name_lies(tmp_path):
    """The finding this reader is built around: a rocking curve and a pole figure
    are both stored under a marker called ``_2THETACOUNTS``. Four of the five
    real ``.uxd`` files read while writing this are not 2θ scans at all."""
    rocking = write_uxd(tmp_path / "rock.uxd", [dict(
        drive="THETA", marker="_2THETACOUNTS", steptime=1.0,
        rows=[(-1.0 + 0.04 * i, 100) for i in range(4)])])

    with pytest.raises(ValueError) as refusal:
        rx.read_pattern(rocking)
    assert "rock.uxd" in str(refusal.value) and "rocking curve" in str(refusal.value)
    assert "_2THETACOUNTS" in str(refusal.value)     # the trap, named in the refusal


def test_a_detector_scan_reads_because_two_theta_is_what_it_steps(tmp_path):
    p = write_uxd(tmp_path / "det.uxd", [dict(
        drive="2THETA", marker="_2THETACOUNTS", steptime=1.0,
        rows=[(10.0 + 0.02 * i, 100 + i) for i in range(4)])], radius=350.0)

    data = rx.read_pattern(p)

    assert data.metadata["scan_axis"] == "2THETA"
    assert data.metadata["goniometer_radius_mm"] == "350.0"


def test_ranges_of_different_counting_time_are_selected_never_joined(tmp_path):
    """Not academic: one real 153-range file carries ``_STEPTIME`` of both 2 s
    and 20 s. Concatenating those puts measurements a factor of ten apart in
    counting statistics under one Poisson assumption."""
    p = write_uxd(tmp_path / "two.uxd", [
        dict(drive="COUPLED", marker="_2THETACOUNTS", steptime=2.0,
             rows=[(10.0 + 0.1 * i, 40 + i) for i in range(4)]),
        dict(drive="COUPLED", marker="_2THETACOUNTS", steptime=20.0,
             rows=[(20.0 + 0.1 * i, 400 + i) for i in range(4)]),
    ])

    with pytest.raises(ScanNotChosen, match="COUPLED 20–20.3°"):
        rx.read_pattern(p)
    first = rx.read_pattern(p, scan=0)
    second = rx.read_pattern(p, scan=1)

    assert first.two_theta[0] == 10.0 and second.two_theta[0] == 20.0
    assert first.metadata["count_time_s"] == "2.0"
    assert second.metadata["count_time_s"] == "20.0"
    assert [s.label for s in list_scans(p)] == ["COUPLED 10–10.3°", "COUPLED 20–20.3°"]


def test_counts_with_no_position_column_and_no_step_is_refused(tmp_path):
    """``_COUNTS`` puts the whole x axis in ``_START`` and ``_STEPSIZE``. Without
    them there is no axis — and a default step of 1 would be an invented one."""
    p = write_uxd(tmp_path / "bare.uxd", [dict(
        drive="COUPLED", marker="_COUNTS", steptime=1.0,
        rows=[(c,) for c in (3, 5, 8, 6)])])

    with pytest.raises(ValueError, match="no 2θ axis to read"):
        rx.read_pattern(p)


def test_an_unknown_block_marker_is_named_rather_than_skipped(tmp_path):
    p = tmp_path / "odd.uxd"
    p.write_text("_FILEVERSION=2\n_DRIVE='COUPLED'\n_INTENSITIES\n10.0 5\n11.0 6\n",
                 encoding="utf-8")

    with pytest.raises(ValueError, match="_INTENSITIES"):
        rx.read_pattern(p)


# -------------------------------------------------------------------- xrdml
#: FAIRmat's own reader output for the same file, vendored beside it — an
#: independent implementation's answer, which is what makes it an oracle rather
#: than a transcription of ours.  It records array *shapes* and the header
#: metadata; the intensities themselves it does not carry.
def _oracle(stem: str) -> dict:
    import json

    return json.loads((DATA / f"{stem}.json").read_text(encoding="utf-8"))


def test_the_real_powder_scan_matches_its_independent_oracle():
    """Every field the oracle carries, against the reader — not a sample of them.

    The oracle is FAIRmat's ``readers-xrd`` output for this exact file
    (Apache-2.0, vendored with it), so agreement is a cross-implementation
    check on the element paths, not a round-trip through our own understanding.
    """
    oracle = _oracle("panalytical_powder.xrdml")
    data = rx.read_pattern(DATA / "panalytical_powder.xrdml")

    assert len(data.two_theta) == int(oracle["2Theta"].strip("(),"))
    assert len(data.intensity) == int(oracle["intensity"].strip("(),"))
    assert data.metadata["scan_axis"] == oracle["metadata"]["scan_axis"]
    assert data.metadata["anode"] == oracle["metadata"]["source"]["anode_material"]
    assert float(data.metadata["wavelength"]) == float(
        oracle["metadata"]["source"]["kAlpha1"])
    assert float(data.metadata["wavelength_alpha2"]) == float(
        oracle["metadata"]["source"]["kAlpha2"])
    assert data.metadata["scan_count"] == "1"
    # not in the oracle, and the reason the reader bothers: two of the four
    # bragg_brentano numbers need not be typed when the file already knows them
    assert data.metadata["goniometer_radius_mm"] == "240.0"


def test_raw_counts_get_no_sigma_because_the_poisson_fallback_is_right():
    """``sigma=None`` here is the *correct* answer, not a missing one — the
    stored values are the detector's own integers."""
    data = rx.read_pattern(DATA / "panalytical_powder.xrdml")

    assert data.sigma is None
    assert data.metadata["intensity_unit"] == "counts"
    assert all(float(v).is_integer() for v in data.intensity)


def test_the_beam_attenuator_is_applied_and_sigma_goes_through_it():
    """The finding this reader is built around, on the file that established it.

    A single point of the GaAs 004 substrate reflection was measured behind a
    188× foil, and the raw series *dips* there — 1341, 14602, **1877**, 13749 —
    which is the attenuation and not a profile.  So the stored counts are the
    attenuated ones, the reported intensity is their product, and σ is
    √counts·a rather than √y: the case GSAS-II gets wrong by weighting 1/y.
    """
    notes: list = []
    data = rx.read_pattern(DATA / "panalytical_attenuator.xrdml", diagnostics=notes)

    apex = max(range(len(data.intensity)), key=lambda i: data.intensity[i])
    assert data.intensity[apex] == 1877.0 * 188.0
    assert data.intensity[apex - 1] == 14602.0 and data.intensity[apex + 1] == 13749.0
    assert data.sigma is not None
    assert data.sigma[apex] == pytest.approx(1877.0 ** 0.5 * 188.0)
    # and nowhere else: an unattenuated point's σ is what the fallback would be
    assert data.sigma[apex - 1] == pytest.approx(14602.0 ** 0.5)
    assert [d.code for d in notes] == ["XRDML_ATTENUATOR_APPLIED"]
    assert "66.1" in notes[0].message and "188" in notes[0].message


def test_a_reciprocal_space_map_is_scans_and_one_must_be_named():
    """101 scans in one file, so reading one is a choice the call makes."""
    with pytest.raises(ScanNotChosen) as refused:
        rx.read_pattern(DATA / "panalytical_mesh.xrdml")
    assert len(refused.value.scans) == 101
    assert "scan=100:" in str(refused.value)

    data = rx.read_pattern(DATA / "panalytical_mesh.xrdml", scan=0)
    assert data.metadata["scan_count"] == "101"
    assert data.metadata["scan"] == "0"
    assert rx.read_pattern(DATA / "panalytical_mesh.xrdml",
                           scan=100).metadata["scan"] == "100"


def test_a_stack_of_identical_ranges_is_labelled_by_what_differs():
    """``ScanInfo.label`` may not be invented, and "2Theta 67.45–69.95°" a
    hundred and one times tells a picker nothing.  What separates the scans is
    the axis each was fixed at, which is knowable only across the whole list."""
    scans = list_scans(DATA / "panalytical_mesh.xrdml")

    assert len(scans) == 101
    assert len({s.label for s in scans}) == 101
    assert all("Omega" in s.label for s in scans)
    assert all(s.n_points == 255 for s in scans)


def test_the_position_list_form_is_read_as_written():
    """Three forms exist and the mesh uses the third: 2θ written out per point
    rather than as a start and an end."""
    data = rx.read_pattern(DATA / "panalytical_mesh.xrdml", scan=0)

    assert len(data.two_theta) == 255
    assert data.two_theta[0] == pytest.approx(67.45053915)
    assert data.two_theta[-1] == pytest.approx(69.95146085)


def test_both_schema_versions_are_claimed_because_nothing_matches_the_namespace():
    """1.6 and 2.1 are both current in the wild; keying on either would refuse
    half the files a lab owns."""
    versions = set()
    for stem in ("panalytical_powder", "panalytical_attenuator", "panalytical_mesh"):
        path = DATA / f"{stem}.xrdml"
        assert identify_format(path).name == "xrdml"
        versions.add(path.read_text(encoding="utf-8")
                     .split('xmlns="', 1)[1].split('"', 1)[0])
    assert len(versions) == 2


def write_xrdml(path: Path, *, scan_axis="Gonio", start=10.0, end=13.0,
                counts=(10, 20, 30, 40), element="counts", unit="counts",
                attenuation=None, count_time="1.0", count_times=None,
                incident="", diffracted="", sample_mode=None, omega=None,
                non_ambient="", root="xrdMeasurements",
                namespace="http://www.xrdml.com/XRDMeasurement/2.1") -> Path:
    """A minimal but schema-shaped ``.xrdml`` — for the cases no fixture holds."""
    attn = ("" if attenuation is None else
            f"<beamAttenuationFactors>{' '.join(map(str, attenuation))}"
            "</beamAttenuationFactors>")
    time = "" if count_time is None else (
        f'<commonCountingTime unit="seconds">{count_time}</commonCountingTime>')
    mode = "" if sample_mode is None else f' sampleMode="{sample_mode}"'
    after = f"<diffractedBeamPath>{diffracted}</diffractedBeamPath>" if diffracted else ""
    fixed = ("" if omega is None else '<positions axis="Omega" unit="deg">'
             f"<commonPosition>{omega}</commonPosition></positions>")
    if count_times is not None:
        time = (f'<countingTimes unit="seconds">{" ".join(map(str, count_times))}'
                "</countingTimes>")
    path.write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<{root} xmlns="{namespace}">'
        f'<sample><id>S1</id><name></name></sample>'
        f'<xrdMeasurement measurementType="Scan"{mode}>'
        f'<usedWavelength><kAlpha1 unit="Angstrom">1.5405980</kAlpha1>'
        f'<kAlpha2 unit="Angstrom">1.5444260</kAlpha2></usedWavelength>'
        f'<incidentBeamPath><radius unit="mm">240.00</radius>'
        f'<xRayTube><anodeMaterial>Cu</anodeMaterial></xRayTube>'
        f'{incident}</incidentBeamPath>{after}'
        f'<scan scanAxis="{scan_axis}" status="Completed"><dataPoints>'
        f'<positions axis="2Theta" unit="deg">'
        f'<startPosition>{start}</startPosition>'
        f'<endPosition>{end}</endPosition></positions>{fixed}'
        f'{time}{attn}'
        f'<{element} unit="{unit}">{" ".join(map(str, counts))}</{element}>'
        f'</dataPoints>{non_ambient}</scan></xrdMeasurement></{root}>',
        encoding="utf-8")
    return path


def test_a_rocking_curve_is_refused_by_the_axis_it_names(tmp_path):
    p = write_xrdml(tmp_path / "rock.xrdml", scan_axis="Omega")

    with pytest.raises(ValueError) as refusal:
        rx.read_pattern(p)
    assert "rock.xrdml" in str(refusal.value)
    assert "rocking curve" in str(refusal.value)


def test_a_rate_gets_a_derived_sigma_from_the_files_own_counting_time(tmp_path):
    p = write_xrdml(tmp_path / "rate.xrdml", element="intensities", unit="cps",
                    counts=(10.0, 20.0, 30.0, 40.0), count_time="4.0")

    data = rx.read_pattern(p)

    assert data.sigma is not None
    assert data.sigma[0] == pytest.approx((10.0 * 4.0) ** 0.5 / 4.0)
    assert data.metadata["count_time_s"] == "4.0"


def test_a_rate_with_no_counting_time_withholds_sigma_and_says_why(tmp_path):
    p = write_xrdml(tmp_path / "bare.xrdml", element="intensities", unit="cps",
                    count_time=None)

    notes: list = []
    data = rx.read_pattern(p, diagnostics=notes)

    assert data.sigma is None
    assert [d.code for d in notes] == ["PATTERN_INTENSITY_SCALED"]
    assert "<commonCountingTime>" in notes[0].message


def test_a_fixed_two_theta_is_not_a_pattern_however_the_scan_axis_is_spelled(
        tmp_path):
    """``scanAxis`` can say ``Gonio`` on a scan whose 2θ never moved — a φ or χ
    scan written by software that did not update the attribute.  The positions
    are the authority when they contradict it."""
    p = tmp_path / "fixed.xrdml"
    p.write_text(
        '<?xml version="1.0"?><xrdMeasurements '
        'xmlns="http://www.xrdml.com/XRDMeasurement/2.1"><xrdMeasurement>'
        '<scan scanAxis="Gonio"><dataPoints>'
        '<positions axis="2Theta"><commonPosition>33.0</commonPosition></positions>'
        '<positions axis="Phi"><startPosition>0</startPosition>'
        '<endPosition>90</endPosition></positions>'
        '<counts unit="counts">1 2 3 4</counts>'
        '</dataPoints></scan></xrdMeasurement></xrdMeasurements>', encoding="utf-8")

    with pytest.raises(ValueError, match="single fixed position"):
        rx.read_pattern(p)


def test_a_position_list_that_disagrees_with_the_data_is_refused(tmp_path):
    p = tmp_path / "short.xrdml"
    p.write_text(
        '<?xml version="1.0"?><xrdMeasurements '
        'xmlns="http://www.xrdml.com/XRDMeasurement/2.1"><xrdMeasurement><scan '
        'scanAxis="2Theta"><dataPoints><positions axis="2Theta">'
        '<listPositions>10 11 12</listPositions></positions>'
        '<counts unit="counts">1 2 3 4</counts>'
        '</dataPoints></scan></xrdMeasurement></xrdMeasurements>', encoding="utf-8")

    with pytest.raises(ValueError, match="3 positions for 4"):
        rx.read_pattern(p)


def test_xml_that_is_not_an_xrdml_is_not_claimed_by_this_reader(tmp_path):
    """The sniff is the **root element**, not the suffix: a `.xrdml`-named
    something-else keeps falling down the registry rather than being parsed as a
    measurement it is not.  It lands on the text catch-all, which refuses it by
    name — which is the whole point of the catch-all being a reader and not a
    fallback that guesses."""
    p = tmp_path / "other.xrdml"
    p.write_text('<?xml version="1.0"?><plotData><x>1</x></plotData>',
                 encoding="utf-8")

    assert identify_format(p).name == "xy"
    with pytest.raises(ValueError) as refusal:
        rx.read_pattern(p)
    assert "other.xrdml" in str(refusal.value)


def test_a_prefixed_root_element_is_still_claimed(tmp_path):
    """A default namespace is what the real files use, but a prefix is legal —
    and a sniff that reads ``<x:xrdMeasurements>`` as an element named ``x`` is
    the kind of near-miss that shows up only on somebody else's export."""
    p = tmp_path / "prefixed.xrdml"
    p.write_text('<?xml version="1.0"?><x:xrdMeasurements '
                 'xmlns:x="http://www.xrdml.com/XRDMeasurement/1.6">'
                 '<x:xrdMeasurement><x:scan scanAxis="Gonio"><x:dataPoints>'
                 '<x:positions axis="2Theta"><x:startPosition>10</x:startPosition>'
                 '<x:endPosition>13</x:endPosition></x:positions>'
                 '<x:counts unit="counts">1 2 3 4</x:counts>'
                 '</x:dataPoints></x:scan></x:xrdMeasurement></x:xrdMeasurements>',
                 encoding="utf-8")

    assert identify_format(p).name == "xrdml"
    assert len(rx.read_pattern(p).two_theta) == 4


def test_a_comment_before_the_root_does_not_decide_the_sniff(tmp_path):
    """A comment may legally contain angle brackets, so it is stripped before the
    first element is looked for — otherwise a `<scan>` mentioned in prose wins."""
    p = tmp_path / "commented.xrdml"
    p.write_text('<?xml version="1.0"?><!-- written by <scan> exporter -->'
                 '<xrdMeasurements xmlns="http://www.xrdml.com/XRDMeasurement/1.6">'
                 '<xrdMeasurement><scan scanAxis="Gonio"><dataPoints>'
                 '<positions axis="2Theta"><startPosition>10</startPosition>'
                 '<endPosition>13</endPosition></positions>'
                 '<counts unit="counts">1 2 3 4</counts>'
                 '</dataPoints></scan></xrdMeasurement></xrdMeasurements>',
                 encoding="utf-8")

    assert identify_format(p).name == "xrdml"
    assert len(rx.read_pattern(p).two_theta) == 4


# --------------------------------------------------------------------- rasx
def write_rasx(path: Path, scans, *, manifest_only=(), omit_conditions=False,
               root_extra="") -> Path:
    """A minimal but manifest-shaped ``.rasx`` — the cases no fixture holds.

    A zip of text files, so the circularity a binary writer has to manage does
    not arise here: what this restates from the reader's understanding is the
    *manifest convention*, and that is written down in the reader's docstring
    from four real archives.
    """
    import zipfile

    groups, members = [], {}
    for i, scan in enumerate(scans):
        profile = f"Profile{i}.txt"
        conditions = f"MesurementConditions{i}.xml"
        rows = "\n".join("\t".join(f"{v}" for v in row) for row in scan["rows"])
        members[f"Data{i}/{profile}"] = "﻿" + rows + "\n"
        listed = f'<ContentHashList Name="{profile}" ContentHash="0" />'
        if not omit_conditions:
            members[f"Data{i}/{conditions}"] = (
                '﻿<?xml version="1.0" encoding="utf-8"?><MeasurementConditions>'
                f'<HWConfigurations><XrayGenerator><TargetName>Cu</TargetName>'
                f'<WavelengthKalpha1>1.540593</WavelengthKalpha1>'
                f'</XrayGenerator></HWConfigurations><ScanInformation>'
                f'<AxisName>{scan.get("axis", "TwoThetaTheta")}</AxisName>'
                f'<Step>{scan.get("step", 0.02)}</Step>'
                f'<Speed>{scan.get("speed", 1.0)}</Speed>'
                f'<SpeedUnit>deg/min</SpeedUnit>'
                f'<IntensityUnit>{scan.get("unit", "counts")}</IntensityUnit>'
                f'<SampleName>{scan.get("sample", "")}</SampleName>'
                '</ScanInformation></MeasurementConditions>')
            listed += f'<ContentHashList Name="{conditions}" ContentHash="0" />'
        groups.append(f'<Data{i} Type="Profile">{listed}</Data{i}>')

    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("root.xml", '﻿<?xml version="1.0" encoding="utf-8"?>'
                         f'<Root Version="1.1.0.0">{"".join(groups)}{root_extra}'
                         "</Root>")
        for name, text in members.items():
            archive.writestr(name, text.encode("utf-8"))
        for name in manifest_only:
            archive.writestr(name, "not a profile\n")
    return path


def test_the_real_rasx_powder_scan_reads_whole():
    data = rx.read_pattern(DATA / "rigaku_powder.rasx")

    assert len(data.two_theta) == 2726
    assert data.two_theta[0] == 10.0 and data.two_theta[-1] == 119.0
    assert data.metadata["scan_axis"] == "TwoTheta"
    assert data.metadata["anode"] == "Cu"
    assert data.metadata["wavelength"] == "1.540593"
    assert data.metadata["count_time_s"] == "2.4"      # 0.04° ÷ 1 deg/min × 60


def test_the_declared_unit_is_refuted_by_arithmetic_in_this_container_too():
    """A correction to this WP's own premise, which recorded cps as *verified by
    fixture* for `.rasx`.

    Two of the three real files declare ``<IntensityUnit>counts</IntensityUnit>``
    and store values like 170.55354309082 that no scale makes integral; the
    third declares counts and *is* integral to the last of 7001 points.  So this
    is the same free-text lie ``.ras`` tells, and the same arithmetic settles it
    — which is why both formats call one function.
    """
    lying: list = []
    liar = rx.read_pattern(DATA / "rigaku_powder.rasx", diagnostics=lying)
    honest: list = []
    truth = rx.read_pattern(DATA / "rigaku_zno_counts.rasx", diagnostics=honest)

    assert liar.metadata["intensity_unit"] == truth.metadata["intensity_unit"]
    # and the liar is a scan of 2θ alone, ω fixed at 10° (WP-2425)
    assert [d.code for d in lying] == ["PATTERN_INTENSITY_SCALED",
                                       "PATTERN_SCAN_AT_FIXED_INCIDENCE"]
    assert liar.sigma is None       # withheld, and said so
    assert honest == [] and truth.sigma is None   # withheld, and correct
    assert all(float(v).is_integer() for v in truth.intensity)


def test_the_manifest_is_the_authority_not_the_name_list(tmp_path):
    """A zip may carry anything; ``root.xml`` is what says which members are
    scans and in which order."""
    p = write_rasx(tmp_path / "two.rasx",
                   [dict(rows=[(10.0, 5.0), (10.02, 6.0), (10.04, 7.0)]),
                    dict(rows=[(20.0, 1.0), (20.02, 2.0), (20.04, 3.0)])],
                   manifest_only=("Data9/Profile9.txt", "thumbnail.png"))

    assert [s.index for s in list_scans(p)] == [0, 1]
    assert rx.read_pattern(p, scan=1).two_theta == [20.0, 20.02, 20.04]


def test_a_rasx_of_two_scans_read_with_no_scan_is_refused(tmp_path):
    p = write_rasx(tmp_path / "two.rasx",
                   [dict(rows=[(10.0, 5.0), (10.02, 6.0)]),
                    dict(rows=[(20.0, 1.0), (20.02, 2.0)])])
    with pytest.raises(ScanNotChosen, match="holds 2 scans"):
        rx.read_pattern(p)

    assert rx.read_pattern(p, scan=0).metadata["scan_count"] == "2"


def test_a_manifest_naming_a_member_the_archive_lacks_is_refused_by_name(tmp_path):
    """The other half of "the manifest is the authority": a real profile member
    is present, so the sniff claims the file, and the manifest still points
    somewhere else.  Following the name list instead would read it happily."""
    import zipfile

    p = tmp_path / "hollow.rasx"
    with zipfile.ZipFile(p, "w") as archive:
        archive.writestr("root.xml", '<Root><Data0 Type="Profile">'
                         '<ContentHashList Name="Profile7.txt" /></Data0></Root>')
        archive.writestr("Data0/Profile0.txt", "10 1\n11 2\n")

    assert identify_format(p).name == "rasx"
    with pytest.raises(ValueError, match="internally inconsistent"):
        rx.read_pattern(p)


def test_a_member_past_the_cap_is_refused_rather_than_materialised(tmp_path,
                                                                   monkeypatch):
    """``ZipInfo.file_size`` is a number in the archive's own header, so it is
    the one a bomb lies about — hence ``read(cap + 1)`` and a length test rather
    than a size check before reading."""
    from rietx.io.formats import rasx

    p = write_rasx(tmp_path / "big.rasx",
                   [dict(rows=[(10.0 + 0.01 * i, 5.0) for i in range(200)])])
    monkeypatch.setattr(rasx, "MAX_MEMBER_BYTES", 64)

    with pytest.raises(ValueError, match="larger than"):
        rx.read_pattern(p)


def test_a_zip_that_is_not_a_rasx_is_not_claimed(tmp_path):
    """Zip magic says "an archive"; only a ``Data<N>/Profile<N>.txt`` member says
    whose.  Other zip-container formats sit in the same registry, so the sniff
    has to be about the manifest and never about the magic alone."""
    import zipfile

    p = tmp_path / "other.rasx"
    with zipfile.ZipFile(p, "w") as archive:
        archive.writestr("notes.txt", "not a diffraction file at all")

    # not a rasx (no manifest member), and no vendor manifest at all, so the zip
    # collection claims it on opening; the read finds no member a reader claims
    # and refuses, naming the file (WP-1315, round 2: the sniff reads no member)
    assert identify_format(p).name == "zip_collection"
    with pytest.raises(ValueError, match=r"other\.rasx holds no member .* 0 patterns"):
        rx.read_pattern(p)


def test_the_attenuator_column_is_reported_here_exactly_as_in_ras(tmp_path):
    """One vendor's unstated convention, not one format's — so the two
    containers share the contract and the code.  No specification states whether
    column 2 is already corrected for the factor, and applying it twice or not at
    all are both wrong, so the reader says which points a changing one affects."""
    p = write_rasx(tmp_path / "attn.rasx", [dict(
        rows=[(10.0, 5.0, 1.0), (10.02, 6.0, 10.0), (10.04, 7.0, 1.0)])])

    notes: list = []
    data = rx.read_pattern(p, diagnostics=notes)

    assert data.intensity == [5.0, 6.0, 7.0]          # never applied
    (found,) = [d for d in notes if d.code == "RAS_ATTENUATOR_PRESENT"]
    assert "10.02" in found.message and "2 values" in found.message
    assert found.where == ["intensity", "sigma"]


def test_a_rocking_curve_in_a_rasx_is_refused_on_the_vendors_vocabulary(tmp_path):
    p = write_rasx(tmp_path / "rock.rasx", [dict(
        axis="Omega", rows=[(10.0, 5.0), (10.02, 6.0), (10.04, 7.0)])])

    with pytest.raises(ValueError, match="rocking curve"):
        rx.read_pattern(p)


def test_the_scan_information_block_wins_over_a_like_named_leaf_elsewhere(
        tmp_path):
    """``Step`` and ``Speed`` are generic enough for an optics or alignment block
    to carry one, and a first-wins flatten over the whole document would then
    derive the counting time — and every σ with it — from somebody else's step."""
    import zipfile

    p = write_rasx(tmp_path / "shadow.rasx", [dict(
        step=0.02, speed=1.0, unit="cps",
        rows=[(10.0 + 0.02 * i, 1.5) for i in range(4)])])
    with zipfile.ZipFile(p) as archive:
        names = archive.namelist()
        members = {n: archive.read(n) for n in names}
    conditions = next(n for n in names if "Conditions" in n)
    members[conditions] = members[conditions].replace(
        b"<ScanInformation>",
        b"<Optics><Step>99</Step><Speed>99</Speed></Optics><ScanInformation>")
    with zipfile.ZipFile(p, "w") as archive:
        for name, raw in members.items():
            archive.writestr(name, raw)

    # 0.02° ÷ 1 deg/min × 60 = 1.2 s, not 99/99
    assert rx.read_pattern(p).metadata["count_time_s"] == "1.2"


def test_a_group_with_no_conditions_still_yields_its_points(tmp_path):
    """The points are the pattern and the header is metadata, so losing the
    second is a thinner answer rather than no answer."""
    p = write_rasx(tmp_path / "bare.rasx",
                   [dict(rows=[(10.0, 5.0), (10.02, 6.0), (10.04, 7.0)])],
                   omit_conditions=True)

    notes: list = []
    data = rx.read_pattern(p, diagnostics=notes)

    assert data.two_theta == [10.0, 10.02, 10.04]
    assert "anode" not in data.metadata
    # …and the axis is unknown rather than assumed silently
    assert [d.code for d in notes] == ["PATTERN_X_AXIS_ASSUMED"]


# --------------------------------------------------------------------- brml
def write_brml(path: Path, scans, *, manifest=None, unit="Counts") -> Path:
    """A minimal but view-shaped ``.brml`` — the cases no vendorable file holds.

    The column layout is written *from* ``DataViews`` here exactly as the reader
    reads it back, which is the honest limit of a synthesized fixture: what it
    exercises is the failure paths, not the format.  The two real files are what
    established the layout, and `tests/data/README.md` records what each showed.
    """
    import zipfile

    members, refs = {}, []
    for i, scan in enumerate(scans):
        rows = "".join(f"<Datum>{','.join(str(v) for v in row)}</Datum>"
                       for row in scan["rows"])
        recorded = scan.get("recorded_length", 1)
        names = scan.get("axes", ("TwoTheta", "Theta"))
        axes = "".join(f'<FieldDefinitions FieldName="{a}" AxisId="{a}" />'
                       for a in names)
        # the recorded channel sits after the two fixed ones and every axis —
        # computed rather than fixed, which is the reader's own rule applied to
        # the writer, and the only way a one-axis scan can be written at all
        recorded_start = 2 + len(names)
        name = f"Experiment0/RawData{i}.xml"
        members[name] = (
            '<?xml version="1.0"?><RawData '
            'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            '<TubeMaterial>Cu</TubeMaterial><WaveLength Unit="Å" Value="1.5406" />'
            f'<DataRoutes><DataRoute RouteFlag="{scan.get("flag", "Measured")}">'
            f'<ScanInformation ScanName="{scan.get("scan_name", "TwoThetaOmegaScan")}" />'
            f'{rows}{scan.get("optics", "")}<DataViews>'
            '<RawDataView xsi:type="FixedRawDataView" Start="0" Length="1" '
            'LogicName="MeasuredTime" Unit="s" />'
            '<RawDataView xsi:type="FixedRawDataView" Start="1" Length="1" '
            'LogicName="AbsorptionFactor" Unit="" />'
            f'<RawDataView xsi:type="VaryingRawDataView" Start="2" '
            f'Length="{len(names)}">'
            f'<Varying>{axes}</Varying></RawDataView>'
            f'<RawDataView xsi:type="RecordedRawDataView" '
            f'Start="{recorded_start}" '
            f'Length="{recorded}"><Recording>'
            f'<Unit Prefix="None" Base="{unit}" /></Recording></RawDataView>'
            '</DataViews></DataRoute></DataRoutes></RawData>')
        refs.append(f"<string>{name}</string>")

    listed = "".join(refs) if manifest is None else manifest
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("Experiment0/DataContainer.xml",
                         '<?xml version="1.0"?><DataContainer '
                         f'RawDataLength="{len(scans)}">'
                         f"<RawDataReferenceList>{listed}</RawDataReferenceList>"
                         "</DataContainer>")
        for name, text in members.items():
            archive.writestr(name, text)
    return path


def test_the_real_brml_reads_through_its_own_channel_description():
    """No index is counted: in this file 2θ is column 2 and the intensity is
    column **7**, which is why GSAS-II's fixed ``entry[2]``/``entry[4]`` is a
    coincidence of one layout rather than the format."""
    data = rx.read_pattern(DATA / "bruker_absorber.brml")

    assert len(data.two_theta) == 2001
    assert data.two_theta[0] == 44.0 and data.two_theta[-1] == 48.0
    assert data.metadata["scan_axis"] == "TwoThetaOmegaScan"
    assert data.metadata["anode"] == "Cu"
    assert data.metadata["wavelength"] == "1.5406"
    assert data.metadata["intensity_unit"] == "Counts"
    assert data.metadata["count_time_s"] == "1.0"


def test_the_bruker_absorber_is_already_applied_so_only_sigma_goes_through_it():
    """The third answer from a third vendor, and the same structural test.

    In this file ``y`` is not integral, ``y × a`` is not, and ``y / a`` **is**;
    and the stored series runs continuously across the point where the absorber
    engages while ``y / a`` steps by a factor of seven.  So Bruker stores the
    corrected intensity — nothing is multiplied — but the Poisson quantity is
    still ``y / a``, so σ = √(y/a)·a.
    """
    notes: list = []
    data = rx.read_pattern(DATA / "bruker_absorber.brml", diagnostics=notes)

    apex = max(range(len(data.intensity)), key=lambda i: data.intensity[i])
    assert data.intensity[apex] == 495559.8          # stored, not multiplied
    assert data.sigma is not None
    assert data.sigma[apex] == pytest.approx((495559.8 / 8.3) ** 0.5 * 8.3)
    # the counted quantity really is y/a: whole numbers, to the last point
    assert all(abs(v / 8.3 - round(v / 8.3)) < 1e-3 or abs(v - round(v)) < 1e-3
               for v in data.intensity)
    assert [d.code for d in notes] == ["BRML_ABSORBER_ENGAGED"]
    assert "8.3" in notes[0].message


def test_a_detector_frame_is_refused_rather_than_read_as_a_profile(tmp_path):
    """``EJZ060_13_004_RSM.brml`` records 1280 channels per row and still claims
    ``AxisId="TwoTheta"`` in its ``ScanAxes``, so the axis check passes and only
    the recorded view's own ``Length`` says what the rows are."""
    p = write_brml(tmp_path / "psd.brml", [dict(
        recorded_length=1280,
        rows=[(1, 1, 44.0 + 0.01 * i, 18.0) + tuple(range(1280))
              for i in range(4)])])

    with pytest.raises(ValueError) as refusal:
        rx.read_pattern(p)
    assert "psd.brml" in str(refusal.value)
    assert "position-sensitive-detector frame" in str(refusal.value)


def test_a_scan_with_no_two_theta_axis_is_refused_by_what_it_does_step(tmp_path):
    p = write_brml(tmp_path / "rock.brml", [dict(
        axes=("Theta",), scan_name="RockingCurveScan",
        rows=[(1, 1, 18.0 + 0.01 * i, 5) for i in range(4)])])   # 2θ never moves

    with pytest.raises(ValueError) as refusal:
        rx.read_pattern(p)
    assert "rocking curve" in str(refusal.value)


def test_the_manifest_orders_the_scans_because_the_name_list_does_not(tmp_path):
    """A real 801-scan archive stores its members …20, 22, 21,
    experimentCollection.xml, 23…, so the zip's own order is not the scans'."""
    p = write_brml(tmp_path / "many.brml",
                   [dict(rows=[(1, 1, 10.0 + 0.01 * i, 5.0, 100 + i)
                               for i in range(4)]),
                    dict(rows=[(1, 1, 30.0 + 0.01 * i, 5.0, 200 + i)
                               for i in range(4)])])
    with pytest.raises(ScanNotChosen, match="holds 2 scans"):
        rx.read_pattern(p)

    first = rx.read_pattern(p, scan=0)
    second = rx.read_pattern(p, scan=1)

    assert first.two_theta[0] == 10.0 and second.two_theta[0] == 30.0
    assert [s.index for s in list_scans(p)] == [0, 1]


def _with_extra_route(path: Path, flag: str) -> Path:
    """The same ``.brml`` with a second ``DataRoute`` spliced in."""
    import zipfile

    with zipfile.ZipFile(path) as archive:
        container = archive.read("Experiment0/DataContainer.xml").decode()
        raw = archive.read("Experiment0/RawData0.xml").decode()
    doubled = raw.replace("</DataRoutes>",
                          f'<DataRoute RouteFlag="{flag}"><Datum>1,1,90,45,7'
                          "</Datum></DataRoute></DataRoutes>")
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("Experiment0/DataContainer.xml", container)
        archive.writestr("Experiment0/RawData0.xml", doubled)
    return path


def test_a_processed_route_beside_the_measured_one_is_not_what_gets_fitted(
        tmp_path):
    """A processed route is somebody else's background subtraction; refining
    against it unasked is the silent substitution this package refuses.  Where
    exactly one route says ``Measured``, that is the answer and the rest are
    ignored — where two do, choosing is the file's job and the reader stops."""
    rows = [(1, 1, 10.0 + 0.01 * i, 5.0, 100 + i) for i in range(4)]

    ignored = _with_extra_route(
        write_brml(tmp_path / "one.brml", [dict(rows=rows)]), "Processed")
    assert rx.read_pattern(ignored).two_theta[0] == 10.0

    ambiguous = _with_extra_route(
        write_brml(tmp_path / "two.brml", [dict(rows=rows)]), "Measured")
    with pytest.raises(ValueError, match="not exactly one marked Measured"):
        rx.read_pattern(ambiguous)


def test_the_xsi_prefix_is_resolved_rather_than_matched_as_text(tmp_path):
    """The prefix is the document's to choose — ``xsi:`` here, ``xs:`` in the
    next file — and ElementTree resolves it away, so matching the literal string
    would break on a file this reader must still open."""
    import zipfile

    p = write_brml(tmp_path / "prefixed.brml",
                   [dict(rows=[(1, 1, 10.0 + 0.01 * i, 5.0, 100 + i)
                               for i in range(4)])])
    with zipfile.ZipFile(p) as archive:
        container = archive.read("Experiment0/DataContainer.xml").decode()
        raw = archive.read("Experiment0/RawData0.xml").decode()
    renamed = raw.replace("xmlns:xsi=", "xmlns:zz=").replace("xsi:type=", "zz:type=")
    with zipfile.ZipFile(p, "w") as archive:
        archive.writestr("Experiment0/DataContainer.xml", container)
        archive.writestr("Experiment0/RawData0.xml", renamed)

    assert len(rx.read_pattern(p).two_theta) == 4


def test_a_manifest_naming_a_missing_raw_data_is_refused_by_name(tmp_path):
    p = write_brml(tmp_path / "hollow.brml",
                   [dict(rows=[(1, 1, 10.0, 5.0, 100)])],
                   manifest="<string>Experiment0/RawData9.xml</string>")

    assert identify_format(p).name == "brml"
    with pytest.raises(ValueError, match="internally inconsistent"):
        rx.read_pattern(p)


# ------------------------------------------- zip containers zipfile can't read
# Issue #1593 item 3: ``zipfile`` raises ``NotImplementedError``,
# ``RuntimeError`` and ``zlib.error`` for archives and members it cannot read,
# and none is the ``ValueError``/``OSError`` a reader's refusal must be
# (``io/CLAUDE.md`` § Refusals).  Each archive below is a valid ``.rasx`` or
# ``.brml`` rewritten member for member, so the container is the only change.
def _zip_container(kind: str, path: Path) -> Path:
    if kind == "rasx":
        return write_rasx(path, [dict(rows=[(10.0 + 0.02 * i, 5.0 + i)
                                            for i in range(20)])])
    return write_brml(path, [dict(rows=[(1, 1, 10.0 + 0.02 * i, 5.0, 500 + i)
                                        for i in range(20)])])


def _rewritten(src: Path, dst: Path, *, compress_type=None, **info) -> Path:
    import zipfile

    with zipfile.ZipFile(src) as old, zipfile.ZipFile(dst, "w") as new:
        for member in old.infolist():
            zinfo = zipfile.ZipInfo(member.filename, member.date_time)
            zinfo.compress_type = (zipfile.ZIP_STORED if compress_type is None
                                   else compress_type)
            for name, value in info.items():
                setattr(zinfo, name, value)
            new.writestr(zinfo, old.read(member.filename))
    return dst


def _patched_headers(path: Path, *, local: int, central: int, value: int,
                     flag: bool = False) -> Path:
    """Write ``value`` into a two-byte field of every local and central header
    (OR it in when ``flag``): ``zipfile`` refuses to *write* the values these
    tests need.  The members are stored text, so no header signature occurs
    inside one."""
    raw = bytearray(path.read_bytes())
    for signature, offset in ((b"PK\x03\x04", local), (b"PK\x01\x02", central)):
        at = raw.find(signature)
        while at >= 0:
            field = int.from_bytes(raw[at + offset:at + offset + 2], "little")
            field = field | value if flag else value
            raw[at + offset:at + offset + 2] = field.to_bytes(2, "little")
            at = raw.find(signature, at + 4)
    path.write_bytes(bytes(raw))
    return path


def _corrupt_streams(path: Path, *, at: int) -> Path:
    """Invert byte ``at`` of each member's compressed stream: for deflate the
    first byte, which then names block type 3 ("invalid block type"); for LZMA
    the range coder's first byte, which must be zero (after zip's 4-byte LZMA
    header and the 5 property bytes).  Either is refused before the CRC is
    ever checked."""
    import zipfile

    raw = bytearray(path.read_bytes())
    with zipfile.ZipFile(path) as archive:
        for member in archive.infolist():
            offset = member.header_offset
            start = (offset + 30
                     + int.from_bytes(raw[offset + 26:offset + 28], "little")
                     + int.from_bytes(raw[offset + 28:offset + 30], "little"))
            raw[start + at] ^= 0xFF
    path.write_bytes(bytes(raw))
    return path


@pytest.mark.parametrize("kind", ["rasx", "brml"])
def test_a_zip_version_past_6_3_is_not_claimed_by_a_vendor_sniff(tmp_path, kind):
    """``ZipFile()`` raises ``NotImplementedError`` ("zip file version 6.4") when
    the central directory's version-needed byte is over 63.  Both sniffs open
    the archive, and let it escape ``identify_format`` before #1593."""
    from rietx.io.formats.brml import looks_brml
    from rietx.io.formats.rasx import looks_rasx

    p = _rewritten(_zip_container(kind, tmp_path / f"good.{kind}"),
                   tmp_path / f"v64.{kind}", extract_version=64)

    assert looks_rasx(p) is False
    assert looks_brml(p) is False
    with pytest.raises(ValueError) as refusal:
        rx.read_pattern(p)
    assert p.name in str(refusal.value)


@pytest.mark.parametrize("kind", ["rasx", "brml"])
def test_a_zip_version_past_6_3_is_refused_by_the_reader_called_directly(
        tmp_path, kind):
    """``read_rasx`` and ``read_brml`` are exported, so a caller can reach
    ``_archive`` without the sniff: the ``NotImplementedError`` is converted
    there too."""
    from rietx.io.formats.brml import read_brml
    from rietx.io.formats.rasx import read_rasx

    p = _rewritten(_zip_container(kind, tmp_path / f"good.{kind}"),
                   tmp_path / f"v64.{kind}", extract_version=64)

    reader = read_rasx if kind == "rasx" else read_brml
    with pytest.raises(ValueError, match="not a readable one") as refusal:
        reader(p)
    assert p.name in str(refusal.value)


@pytest.mark.parametrize("kind", ["rasx", "brml"])
@pytest.mark.parametrize("damage", ["deflate64", "encrypted", "corrupt deflate",
                                    "corrupt lzma"])
def test_a_member_zipfile_cannot_read_is_refused_by_name(tmp_path, kind, damage):
    """The archive opens and the sniff claims it, so the member read is where
    ``zipfile``'s exception has to become a refusal: ``NotImplementedError``
    for Deflate64 (method 9, which Windows writes for large archives),
    ``RuntimeError`` for an encrypted member, ``zlib.error`` and
    ``lzma.LZMAError`` for a corrupt stream."""
    import zipfile

    good = _zip_container(kind, tmp_path / f"good.{kind}")
    p = tmp_path / f"bad.{kind}"
    if damage == "deflate64":
        _patched_headers(_rewritten(good, p), local=8, central=10, value=9)
    elif damage == "encrypted":
        _patched_headers(_rewritten(good, p), local=6, central=8, value=1,
                         flag=True)
    elif damage == "corrupt deflate":
        _corrupt_streams(_rewritten(good, p, compress_type=zipfile.ZIP_DEFLATED),
                         at=0)
    else:
        _corrupt_streams(_rewritten(good, p, compress_type=zipfile.ZIP_LZMA),
                         at=9)

    assert identify_format(p).name == kind
    with pytest.raises(ValueError, match="could not be decompressed") as refusal:
        rx.read_pattern(p)
    assert p.name in str(refusal.value)


# --------------------------------------------------------------------------- #
# Bruker/Siemens .raw — the binary DIFFRAC formats
#
# The real fixture is the only evidence about the format, and it is evidence
# about *structure* alone: FAIRmat scrambled its intensities before publishing
# it (tests/data/README.md carries the measurement).  So the numbers asserted
# from it are header numbers, the synthesized files carry every value assertion,
# and one test below pins the scrambling itself — otherwise a later session
# reads "7134 real points from a real diffractometer" and writes an acceptance
# row against intensities that are noise.
# --------------------------------------------------------------------------- #

RAW4 = DATA / "bruker_raw4_scrambled.raw"


def test_the_real_v4_fixture_reports_the_header_its_instrument_wrote():
    d = rx.read_pattern(RAW4)

    assert len(d.two_theta) == 7134
    assert d.two_theta[0] == pytest.approx(10.0)
    assert d.two_theta[-1] == pytest.approx(85.04129916, abs=1e-6)
    assert d.metadata["scan_axis"] == "2Theta"
    assert d.metadata["scan_count"] == "1"
    assert d.metadata["anode"] == "Cu"
    assert d.metadata["sample"] == "HeOx-1001-nsp-sps-900C-10min-01-poliert"
    # milliseconds, not seconds: 310 ms × 7134 steps is a 37-minute scan and
    # seconds would make it 25 days
    assert float(d.metadata["count_time_s"]) == pytest.approx(0.310003, abs=1e-6)
    assert float(d.metadata["wavelength"]) == pytest.approx(1.5406, abs=1e-6)


def test_the_real_v4_fixtures_intensities_are_not_a_diffraction_profile():
    """The fixture proves structure and metadata, never values — pinned here.

    A profile stepped at 0.0105° has adjacent channels on the same peak, so its
    lag-1 autocorrelation is near one; this file's is ~0.016 and its
    point-to-point scatter is √2 times its own spread, which is what independent
    values look like.  Nearly a third of the intensities are negative.
    """
    import numpy as np

    y = np.asarray(rx.read_pattern(RAW4).intensity)

    assert abs(np.corrcoef(y[:-1], y[1:])[0, 1]) < 0.1
    assert np.diff(y).std() / y.std() == pytest.approx(np.sqrt(2), abs=0.1)
    assert (y < 0).mean() > 0.3


def test_the_real_v4_fixture_withholds_sigma_because_no_scale_verifies():
    """v4 declares no intensity unit anywhere, so arithmetic has to decide — and
    on this file it decides nothing, which is the third answer and not a
    missing one."""
    diagnostics = []
    d = rx.read_pattern(RAW4, diagnostics=diagnostics)

    assert d.sigma is None
    # a third of its scrambled values are negative, which no count is (WP-1952)
    assert [x.code for x in diagnostics] == ["PATTERN_INTENSITY_SCALED",
                                             "PATTERN_INTENSITY_NOT_COUNTS"]


def test_the_range_count_is_walked_not_counted_from_the_drive_names():
    """``2Theta`` appears **twice** in this single-range file — once as a drive
    record and once as the scan-axis record — so a reader that counts the string
    to find its banks (GSAS-II does) reports two ranges where there is one."""
    assert RAW4.read_bytes().count(b"2Theta") == 2
    assert rx.read_pattern(RAW4).metadata["scan_count"] == "1"
    assert len(list_scans(RAW4)) == 1


def test_the_datum_stride_is_the_one_declared_not_a_fixed_four_or_eight(tmp_path):
    """The bug both other readers have, in both directions.

    GSAS-II reads ``datumSize`` and then reads ``nSteps`` *consecutive* float32s;
    FAIRmat hard-codes an 8-byte stride as "interleaved float32 pairs".  Written
    at 4 and at 8, the same intensities must come back the same.
    """
    from tests.writers_xrd import write_raw4

    y = [100.0 + (i % 13) for i in range(300)]
    narrow = write_raw4(tmp_path / "d4.raw",
                        [dict(start=10.0, step=0.02, intensity=y, datum_size=4)])
    wide = write_raw4(tmp_path / "d8.raw",
                      [dict(start=10.0, step=0.02, intensity=y, datum_size=8)])
    twelve = write_raw4(tmp_path / "d12.raw",
                        [dict(start=10.0, step=0.02, intensity=y, datum_size=12)])

    assert rx.read_pattern(narrow).intensity == y
    assert rx.read_pattern(wide).intensity == y
    assert rx.read_pattern(twelve).intensity == y


def test_a_datum_that_cannot_hold_a_float32_is_refused(tmp_path):
    from tests.writers_xrd import write_raw4

    p = write_raw4(tmp_path / "thin.raw",
                   [dict(start=10.0, step=0.02, intensity=[1.0, 2.0, 3.0],
                         datum_size=2)])

    with pytest.raises(ValueError, match="datum of 2 bytes"):
        rx.read_pattern(p)


def test_a_second_range_is_a_scan_to_choose_between_never_a_continuation(tmp_path):
    from tests.writers_xrd import write_raw4

    p = write_raw4(tmp_path / "two.raw", [
        dict(start=10.0, step=0.02, intensity=[100.0 + i % 7 for i in range(200)]),
        dict(start=40.0, step=0.05, intensity=[50.0 + i % 5 for i in range(150)]),
    ])

    with pytest.raises(ScanNotChosen, match="holds 2 scans"):
        rx.read_pattern(p)
    first = rx.read_pattern(p, scan=0)
    assert len(first.two_theta) == 200
    assert first.two_theta[0] == pytest.approx(10.0)
    assert first.metadata["scan_count"] == "2"

    second = rx.read_pattern(p, scan=1, diagnostics=[])
    assert len(second.two_theta) == 150
    assert second.two_theta[0] == pytest.approx(40.0)
    assert [s.n_points for s in list_scans(p)] == [200, 150]

    with pytest.raises(ValueError, match="scan=2 is not one of them"):
        rx.read_pattern(p, scan=2)


def test_a_rocking_curve_is_refused_by_what_it_actually_is(tmp_path):
    """The drive record says the scan stepped θ with the detector fixed.  Its
    points parse perfectly and would refine to a confidently wrong cell."""
    from tests.writers_xrd import write_raw4

    p = write_raw4(tmp_path / "rock.raw", [dict(
        start=10.0, step=0.01, intensity=[500.0] * 50, scan_type="Rocking Curve",
        drives=(("2Theta", 34.0, 0), ("Theta", 10.0, 2)))])

    with pytest.raises(ValueError, match="rocking curve about θ"):
        rx.read_pattern(p)


def test_an_unfamiliar_drive_is_read_as_two_theta_and_says_so(tmp_path):
    from tests.writers_xrd import write_raw4

    p = write_raw4(tmp_path / "odd.raw", [dict(
        start=10.0, step=0.01, intensity=[500.0] * 50, scan_type="Custom Scan",
        drives=(("Gimbal", 10.0, 2),))])

    diagnostics = []
    assert len(rx.read_pattern(p, diagnostics=diagnostics).two_theta) == 50
    assert "PATTERN_X_AXIS_ASSUMED" in [x.code for x in diagnostics]


def test_a_flagged_drive_counts_as_the_scanned_one_only_at_the_start_angle_itself(tmp_path):
    """The drive test is absolute, 1e-6° and no relative term (WP-2006 Ruling 5).

    numpy's default ``rtol`` would widen it to 1e-4° at a 10° start, enough to
    take a flagged θ drive 5e-5° off the start as the scanned axis and refuse a
    locked-coupled scan.  At the written tolerance the flag and the position
    disagree, so the scan type answers, as for an unflagged file.
    """
    from tests.writers_xrd import write_raw4

    p = write_raw4(tmp_path / "near.raw", [dict(
        start=10.0, step=0.01, intensity=[500.0] * 50, step_time_ms=1000.0,
        drives=(("2Theta", 10.0, 0), ("Theta", 10.00005, 2)))])

    diagnostics = []
    assert len(rx.read_pattern(p, diagnostics=diagnostics).two_theta) == 50
    assert [x.code for x in diagnostics] == []


def test_the_scan_type_answers_when_no_drive_record_is_flagged(tmp_path):
    """The flag is one file's evidence, so it is never the only statement asked.

    With nothing flagged, the file still says what *kind* of scan it is, and a
    locked-coupled one steps 2θ whatever its drive records look like.
    """
    from tests.writers_xrd import write_raw4

    p = write_raw4(tmp_path / "unflagged.raw", [dict(
        start=10.0, step=0.01, intensity=[500.0] * 50, step_time_ms=1000.0,
        drives=(("2Theta", 10.0, 0), ("Theta", 5.0, 0)))])

    diagnostics = []
    assert len(rx.read_pattern(p, diagnostics=diagnostics).two_theta) == 50
    assert [x.code for x in diagnostics] == []

    # and a scan type that is recognisably *not* 2θ is refused there too — a
    # file saying "Psi Scan" has told us its abscissa, and nothing about its
    # drive records makes that less true
    tilt = write_raw4(tmp_path / "unflagged_psi.raw", [dict(
        start=10.0, step=0.01, intensity=[500.0] * 50, scan_type="Psi Scan",
        drives=(("2Theta", 10.0, 0),))])
    with pytest.raises(ValueError, match="ψ tilt"):
        rx.read_pattern(tilt)

    # only an *unfamiliar* one is assumed, which is this reader's ignorance
    unknown = write_raw4(tmp_path / "unflagged_odd.raw", [dict(
        start=10.0, step=0.01, intensity=[500.0] * 50, scan_type="Bespoke Sweep",
        step_time_ms=1000.0,
        drives=(("2Theta", 10.0, 0),))])
    diagnostics = []
    rx.read_pattern(unknown, diagnostics=diagnostics)
    assert [x.code for x in diagnostics] == ["PATTERN_X_AXIS_ASSUMED"]


def test_the_flagged_record_must_also_sit_at_the_ranges_start_angle(tmp_path):
    """Two statements that have to agree.  A flag on a drive parked somewhere
    else is not the abscissa, so the scan type answers instead — and here it
    says the scan is a coupled one, which reads."""
    from tests.writers_xrd import write_raw4

    p = write_raw4(tmp_path / "parked.raw", [dict(
        start=10.0, step=0.01, intensity=[500.0] * 50, step_time_ms=1000.0,
        drives=(("2Theta", 10.0, 0), ("Phi", 271.0, 2)))])

    diagnostics = []
    assert len(rx.read_pattern(p, diagnostics=diagnostics).two_theta) == 50
    assert [x.code for x in diagnostics] == []


def test_counts_take_the_poisson_fallback_and_a_rate_gets_a_derived_sigma(tmp_path):
    from tests.writers_xrd import write_raw4

    counts = write_raw4(tmp_path / "counts.raw", [dict(
        start=10.0, step=0.02, intensity=[400.0 + i % 9 for i in range(120)])])
    assert rx.read_pattern(counts).sigma is None       # the fallback is correct

    # odd counts over a 2 s step: the stored rate is a half-integer, so it is
    # not counts, and y·t is whole, so it is that count divided by the time
    rate = write_raw4(tmp_path / "cps.raw", [dict(
        start=10.0, step=0.02, step_time_ms=2000.0,
        intensity=[(401.0 + 2 * (i % 9)) / 2.0 for i in range(120)])])
    d = rx.read_pattern(rate)
    assert d.sigma is not None
    assert d.sigma[0] == pytest.approx((401.0 ** 0.5) / 2.0, rel=1e-6)


def test_a_range_header_whose_segments_overrun_its_size_is_refused(tmp_path):
    """The self-consistency gate: a mis-parsed length walks into the intensity
    records and finds plausible-looking segments there, so "ended exactly where
    it said it would" is the difference between a parse and a coincidence."""
    from tests.writers_xrd import write_raw4

    p = write_raw4(tmp_path / "overrun.raw",
                   [dict(start=10.0, step=0.02, intensity=[100.0] * 60)],
                   header_overrun=-20)

    assert identify_format(p).name == "bruker_raw"
    with pytest.raises(ValueError, match="overrun"):
        rx.read_pattern(p)


def test_a_range_declaring_more_points_than_the_file_holds_is_refused(tmp_path):
    from tests.writers_xrd import write_raw4

    p = write_raw4(tmp_path / "short.raw",
                   [dict(start=10.0, step=0.02, intensity=[100.0] * 60)])
    p.write_bytes(p.read_bytes()[:-120])

    with pytest.raises(ValueError, match="truncated"):
        rx.read_pattern(p)


def test_an_undescribed_raw_version_is_refused_by_its_version_not_a_traceback(
        tmp_path):
    """v1 has no description at all, so it is named rather than guessed at.  A
    parser written with nothing to check it against is how a reader comes to
    return a plausible wrong pattern, which is what this whole seam exists to
    stop."""
    p = tmp_path / "v1.raw"
    p.write_bytes(b"RAW " + b"\x00" * 4000)

    assert identify_format(p).name == "bruker_raw"
    with pytest.raises(ValueError, match="RAW version 1.*no description"):
        rx.read_pattern(p)


def test_the_two_raw_formats_are_disjoint_in_both_directions(tmp_path):
    """A GSAS file named ``.raw`` still reaches ``gsas``; a Bruker file named
    ``.gsas`` still reaches ``bruker_raw``.  Magic bytes against a ``BANK``
    record — the sets cannot overlap, and both directions are tested because
    only one of them is the one dispatch order would fix."""
    from tests.writers_xrd import write_raw4

    gsas_named_raw = tmp_path / "gsas.raw"
    gsas_named_raw.write_text(
        "a title\nBANK 1 4 4 CONST 1000.0 20.0 0 0 STD\n"
        "     100     110     120     130\n", encoding="utf-8")
    assert identify_format(gsas_named_raw).name == "gsas"

    bruker_named_gsas = write_raw4(
        tmp_path / "bruker.gsas",
        [dict(start=10.0, step=0.02, intensity=[100.0] * 60)])
    assert identify_format(bruker_named_gsas).name == "bruker_raw"


def test_a_range_stored_high_to_low_is_reversed_and_says_so(tmp_path):
    from tests.writers_xrd import write_raw4

    p = write_raw4(tmp_path / "down.raw", [dict(
        start=40.0, step=-0.02, intensity=[100.0 + i for i in range(50)])])

    diagnostics = []
    d = rx.read_pattern(p, diagnostics=diagnostics)
    assert d.two_theta[0] < d.two_theta[-1]
    assert d.intensity[0] == 149.0
    assert "PATTERN_SCAN_REVERSED" in [x.code for x in diagnostics]


def test_the_alternate_range_marker_is_read_the_same_way(tmp_path):
    """Two values mark a range — 0 and 160 — and neither is a segment type."""
    from tests.writers_xrd import write_raw4

    p = write_raw4(tmp_path / "marker160.raw",
                   [dict(start=10.0, step=0.02, intensity=[100.0] * 60)],
                   marker=160)

    assert len(rx.read_pattern(p).two_theta) == 60


# --------------------------------------------------------------------------- #
# .raw v2 (RAW2) — two agreeing descriptions and one real file (WP-2059)
#
# The real file, Durham's `Pbso4.raw`, carries no licence and is never vendored:
# `tests/local_data.py` registers it, and the last test here reads it only where
# it has been fetched.  Every other v2 file is packed by `write_raw2` from its
# own literal offsets, with the counts of the same pattern as GSAS-II's tutorial
# holds it in `gsas2_pbso4.gpx` (in the tree under the GSAS-II licence).
# --------------------------------------------------------------------------- #


def _pbso4_xray_from_the_gpx():
    """The X-ray histogram of ``gsas2_pbso4.gpx``: 6000 points, 10-159.975°."""
    import numpy as np

    d = rx.read_pattern(DATA / "gsas2_pbso4.gpx", scan=1)
    return np.asarray(d.two_theta), np.asarray(d.intensity)


def test_a_v2_file_reads_to_the_counts_it_was_packed_with(tmp_path):
    from tests.writers_xrd import write_raw2

    x, y = _pbso4_xray_from_the_gpx()
    p = write_raw2(tmp_path / "pbso4.raw", y, start=10.0, step=0.025)

    assert identify_format(p).name == "bruker_raw"
    notes: list = []
    d = rx.read_pattern(p, diagnostics=notes)
    assert d.intensity == y.tolist()
    assert len(d.two_theta) == 6000
    # float32 start and step, as the file holds them: 0.025 is not exact in
    # float32, so the last point is 159.975 to within that rounding
    assert d.two_theta == pytest.approx(x.tolist(), abs=1e-5)
    assert d.sigma is None                       # whole counts: Poisson is right
    assert d.metadata["format"] == "bruker_raw"
    assert d.metadata["scan_count"] == "1"
    assert notes == []
    assert [s.n_points for s in list_scans(p)] == [6000]


def test_the_v2_data_offset_is_the_header_length_the_file_declares(tmp_path):
    """The real file's block header is 68 bytes; another length moves the data,
    and a reader holding 0x144 as a constant reads the counts from inside it."""
    from tests.writers_xrd import write_raw2

    y = [500.0 + i % 13 for i in range(300)]
    p = write_raw2(tmp_path / "long_header.raw", y, header_length=100)

    assert p.stat().st_size == 0x100 + 100 + 4 * 300
    assert rx.read_pattern(p).intensity == y


def test_v2_counts_are_the_files_with_none_raised_to_one(tmp_path):
    """GSAS-II raises every count below 1 to 1; the counts here are the file's.

    A zero count is a measurement, and a value the arithmetic cannot call a
    count is withheld a σ and reported, as for the other two versions."""
    from tests.writers_xrd import write_raw2

    whole = write_raw2(tmp_path / "zeros.raw", [0.0, 3.0, 0.0, 7.0] * 20)
    assert rx.read_pattern(whole).intensity[:4] == [0.0, 3.0, 0.0, 7.0]

    notes: list = []
    scaled = write_raw2(tmp_path / "scaled.raw", [0.25, -2.0, 4.5, 9.0] * 20)
    d = rx.read_pattern(scaled, diagnostics=notes)
    assert d.intensity[:4] == [0.25, -2.0, 4.5, 9.0]
    # 0.25 and -2.0 are no count, and the Poisson floor holds them (WP-1952)
    assert [n.code for n in notes] == ["PATTERN_INTENSITY_SCALED",
                                       "PATTERN_INTENSITY_NOT_COUNTS"]


def _set_header_length(p, value):
    raw = bytearray(p.read_bytes())
    raw[0x100:0x102] = value.to_bytes(2, "little")
    p.write_bytes(bytes(raw))


#: Each gate's broken twin: the writer's keywords, then a byte edit after it,
#: then the words the refusal must contain.  The intact twin of every case is
#: the same call without the break, and it has to read first.
_V2_BROKEN = {
    "two blocks": (dict(blocks=2), None, "declares 2 blocks, a multi-range v2"),
    "no blocks": (dict(blocks=0), None, "declares 0 blocks"),
    "no points": (dict(points=0, counts=[]), None, "declares 0 points"),
    "a byte past the counts": (dict(trailing=b"\x00"), None,
                               "would end at offset 484, and the file is 485"),
    "a point count one too many": (dict(points=41), None,
                                   "and 41 points, so its counts would end"),
    "a header length that moves the data": (
        {}, lambda p: _set_header_length(p, 72),
        "declares a length of 72 bytes"),
    "the last count cut short": (
        {}, lambda p: p.write_bytes(p.read_bytes()[:-2]),
        "would end at offset 484, and the file is 482 bytes"),
}


@pytest.mark.parametrize("case", sorted(_V2_BROKEN))
def test_each_v2_gate_refuses_its_broken_twin_by_name(case, tmp_path):
    """Every gate is one a real file can fail, and each is shown failable: the
    twin without the break reads to its counts first, so a refusal here is the
    gate's and not the writer's."""
    from tests.writers_xrd import write_raw2

    options, edit, refusal = _V2_BROKEN[case]
    counts = options.pop("counts", [100.0 + i for i in range(40)])
    intact = write_raw2(tmp_path / "intact.raw", [100.0 + i for i in range(40)])
    assert rx.read_pattern(intact).intensity == [100.0 + i for i in range(40)]

    broken = write_raw2(tmp_path / "broken.raw", counts, **options)
    if edit is not None:
        edit(broken)
    assert identify_format(broken).name == "bruker_raw"
    with pytest.raises(ValueError, match=refusal) as caught:
        rx.read_pattern(broken)
    assert "broken.raw" in str(caught.value)


def test_the_real_v2_file_reads_to_its_6001_pinned_counts():
    """Durham's ``Pbso4.raw``, where it has been fetched (local-only, WP-2059).

    The pin is this published file's own numbers, stated against the gpx
    histogram of the same pattern so no count is retyped: the two agree at 5998
    of their 6000 common points, the RAW file reads 278 and 276 where the gpx
    has 275 at 143.375° and 153.725°, and it has one more point, 368 counts at
    160°.  TOPAS, run as a black box on the file, returned the same 6001
    (issue #1164)."""
    import numpy as np

    from tests import local_data

    where = local_data.dataset("durham-topas/pbso4")
    if where is None:
        pytest.skip("Pbso4.raw is not fetched: python -m tests.local_data "
                    "durham-topas/pbso4")

    x, y = _pbso4_xray_from_the_gpx()
    expected = y.copy()
    for angle, raw_count in ((143.375, 278.0), (153.725, 276.0)):
        at = int(np.argmin(abs(x - angle)))
        assert abs(x[at] - angle) < 1e-6 and expected[at] == 275.0
        expected[at] = raw_count
    expected = np.append(expected, 368.0)

    notes: list = []
    d = rx.read_pattern(where / "Pbso4.raw", diagnostics=notes)
    assert len(d.intensity) == 6001
    assert d.intensity == expected.tolist()
    assert d.two_theta[0] == 10.0
    assert d.two_theta[-1] == pytest.approx(160.0, abs=1e-5)
    assert d.sigma is None
    assert notes == []


# --------------------------------------------------------------------------- #
# .raw v3 (RAW1.01) — three agreeing descriptions and no file at all
#
# Everything here is synthesized, so it exercises the reader's arithmetic and
# its gates, never the format.  What makes v3 shippable on that footing is the
# gates themselves: `data_record_length == 4 + 8·popcount(varying_parameters)`
# cannot be satisfied by a header read at the wrong offset, and the declared
# ranges have to account for the whole file.
# --------------------------------------------------------------------------- #


def test_a_v3_range_reads_its_header_and_its_counts(tmp_path):
    from tests.writers_xrd import write_raw3

    y = [400.0 + i % 11 for i in range(250)]
    p = write_raw3(tmp_path / "one.raw", [dict(start=10.0, step=0.02,
                                               intensity=y, step_time=1.0)],
                   sample="corundum", radius=280.0)

    assert identify_format(p).name == "bruker_raw"
    d = rx.read_pattern(p)
    assert d.intensity == y
    assert d.two_theta[0] == pytest.approx(10.0)
    assert d.two_theta[-1] == pytest.approx(10.0 + 0.02 * 249)
    assert d.metadata["sample"] == "corundum"
    assert d.metadata["anode"] == "Cu"
    assert d.metadata["scan_axis"] == "locked coupled"
    assert float(d.metadata["goniometer_radius_mm"]) == pytest.approx(280.0)
    assert d.sigma is None                       # integral counts, Poisson is right


def test_the_v3_data_starts_past_the_extra_records_the_header_counts(tmp_path):
    """The field GSAS-II's literal ``+40`` is standing in for.

    Optional records sit between a range header and its data, and their total
    size is declared at +256.  A reader that ignores it reads the first datum
    from inside one of them — which is why GSAS-II carries a bare ``except``
    that retries the whole block 40 bytes earlier.
    """
    from tests.writers_xrd import write_raw3

    y = [500.0 + i for i in range(60)]
    plain = write_raw3(tmp_path / "plain.raw",
                       [dict(start=10.0, step=0.02, intensity=y)])
    padded = write_raw3(tmp_path / "extras.raw",
                        [dict(start=10.0, step=0.02, intensity=y,
                              extras=[(100, 40), (110, 32)])])

    assert padded.stat().st_size == plain.stat().st_size + 72
    assert rx.read_pattern(padded).intensity == y


def test_a_v3_datum_is_the_declared_record_not_four_bytes(tmp_path):
    """`data_record_length` is 4 + 8 per varying parameter, so a scan that
    stores a measured 2θ has 12-byte data records — and the measured column is
    used, which is the whole reason it is written."""
    from tests.writers_xrd import write_raw3

    y = [300.0 + i for i in range(40)]
    # a deliberately *uneven* axis, so reading start + i·step would differ
    measured = [10.0 + 0.02 * i + 0.001 * (i % 3) for i in range(40)]
    p = write_raw3(tmp_path / "varying.raw",
                   [dict(start=10.0, step=0.02, intensity=y, two_theta=measured)])

    d = rx.read_pattern(p)
    assert d.intensity == y
    assert d.two_theta == pytest.approx(measured)


def test_a_v3_record_length_disagreeing_with_its_varying_bits_is_refused(tmp_path):
    """The gate that says the header was parsed at all: the two fields are
    written by the same instrument from the same fact, so a header read at the
    wrong offset will not satisfy them both."""
    from tests.writers_xrd import write_raw3

    p = write_raw3(tmp_path / "bad.raw",
                   [dict(start=10.0, step=0.02, intensity=[1.0] * 30,
                         varying=0b101, record_length=4)])

    with pytest.raises(ValueError, match="wants 20"):
        rx.read_pattern(p)


def test_v3_ranges_are_scans_and_one_must_be_named(tmp_path):
    from tests.writers_xrd import write_raw3

    p = write_raw3(tmp_path / "two.raw", [
        dict(start=10.0, step=0.02, intensity=[100.0] * 200),
        dict(start=40.0, step=0.01, intensity=[50.0] * 300, extras=[(150, 24)]),
    ])

    with pytest.raises(ScanNotChosen, match="holds 2 scans"):
        rx.read_pattern(p)
    assert len(rx.read_pattern(p, scan=0).two_theta) == 200
    assert len(rx.read_pattern(p, scan=1).two_theta) == 300
    assert [s.n_points for s in list_scans(p)] == [200, 300]


def test_a_vt_reel_surfaces_its_own_series_coordinate(tmp_path):
    """The temperature each range records reaches a caller (WP-1110 item 17).

    v3 has parsed this field since the reader shipped and then dropped it, so
    an agent refining a 68-pattern in-situ reel read ``_Range.temperature_k``
    off this module's private ``_parse`` to recover the 318/323/333 K its own
    trajectory was indexed by.  On an in-situ run the series coordinate *is*
    the experiment: without it there is no ``x=`` for ``refine_sequential``.

    It reaches two surfaces because two questions are asked at different
    times — ``list_scans`` before choosing a scan, the pattern's metadata
    after reading one — and the label carries it as well as the field, since
    every range of a reel scans the same axis over the same angles and would
    otherwise enumerate as N identical rows.
    """
    from tests.writers_xrd import write_raw3

    p = write_raw3(tmp_path / "ramp.raw", [
        dict(start=10.0, step=0.02, intensity=[100.0] * 60, temperature=t)
        for t in (318.0, 323.0, 333.0)
    ])

    assert [s.temperature_k for s in list_scans(p)] == [318.0, 323.0, 333.0]
    assert "318 K" in list_scans(p)[0].label
    assert rx.read_pattern(p, scan=1).metadata["temperature_k"] == "323.0"


def test_a_range_recording_no_temperature_says_nothing(tmp_path):
    """Absent is not ambient.

    The v3 field is zero-filled when the instrument had no temperature to
    record, and ``metadata()`` drops a ``None``, so the key is missing rather
    than present with a number nobody measured — the same rule the σ fallback
    follows one rank up.
    """
    from tests.writers_xrd import write_raw3

    p = write_raw3(tmp_path / "ambient.raw",
                   [dict(start=10.0, step=0.02, intensity=[100.0] * 60)])

    assert "temperature_k" not in rx.read_pattern(p).metadata
    assert list_scans(p)[0].temperature_k is None
    assert "K" not in list_scans(p)[0].label


@pytest.mark.parametrize("code,what", [
    (3, "rocking curve about θ"), (5, "φ rotation"), (12, "ψ tilt"),
    (14, "reciprocal-space map"),
])
def test_a_v3_scan_type_that_is_not_a_profile_is_refused_by_name(code, what,
                                                                 tmp_path):
    from tests.writers_xrd import write_raw3

    p = write_raw3(tmp_path / f"t{code}.raw",
                   [dict(start=10.0, step=0.02, intensity=[100.0] * 40,
                         scan_type=code)])

    with pytest.raises(ValueError, match=what):
        rx.read_pattern(p)


def test_a_v3_scan_type_this_reader_has_no_name_for_is_assumed_and_says_so(
        tmp_path):
    """The enum has one source, so an unfamiliar code is this reader's ignorance
    and not the file's fault — which is the assumed arm, not the refused one."""
    from tests.writers_xrd import write_raw3

    p = write_raw3(tmp_path / "psd.raw",
                   [dict(start=10.0, step=0.02, intensity=[100.0] * 40,
                         scan_type=130)])          # a PSD fast scan: abscissa unclear

    diagnostics = []
    assert len(rx.read_pattern(p, diagnostics=diagnostics).two_theta) == 40
    assert [x.code for x in diagnostics] == ["PATTERN_X_AXIS_ASSUMED"]


def test_v3_refuses_a_file_its_declared_ranges_do_not_account_for(tmp_path):
    """The global gate, and the reason v3 ships without a fixture: if the
    arithmetic is right the last range ends on EOF or on a pad, and if it is
    wrong what is left over is counts -- so the gate reads the leftover's
    content, and says where the first byte of it is."""
    from tests.writers_xrd import write_raw3

    p = write_raw3(tmp_path / "extra_tail.raw",
                   [dict(start=10.0, step=0.02, intensity=[100.0] * 40)],
                   trailing=b"\x00" * 32 + b"\x00\x00\x96\x43" * 8)  # f32 300.0

    with pytest.raises(ValueError, match="unaccounted for.*first non-zero"):
        rx.read_pattern(p)


def test_v3_reads_a_file_whose_leftover_is_a_zero_pad(tmp_path):
    """A real DIFFRAC VT reel pads past its last range -- measured: 3280 zero
    bytes past 82 ranges of a 318-1123 K reel, which the length-only gate
    refused outright.  A range read at the wrong offset leaves counts behind
    and counts are not zeros, so the pad is admitted by content while the
    ranges still have to account for everything before it."""
    from tests.writers_xrd import write_raw3

    p = write_raw3(tmp_path / "padded.raw",
                   [dict(start=10.0, step=0.02, intensity=[100.0] * 40)],
                   trailing=b"\x00" * 3280)

    assert len(rx.read_pattern(p).two_theta) == 40


def test_a_v3_range_count_that_is_not_a_count_is_refused(tmp_path):
    from tests.writers_xrd import write_raw3

    p = write_raw3(tmp_path / "many.raw",
                   [dict(start=10.0, step=0.02, intensity=[100.0] * 40)])
    raw = bytearray(p.read_bytes())
    raw[12:16] = (999_999).to_bytes(4, "little")
    p.write_bytes(bytes(raw))

    with pytest.raises(ValueError, match="not a number of measurements"):
        rx.read_pattern(p)


# ----------------------------------------------- FullProf's XYDATA heading
def _xydata(path: Path, *, temp: str | None = "4.25", inter: str = "1.0 1.0 0",
            heading_number: bool = False) -> Path:
    """A synthetic FullProf ``Ins = 10`` file: the keyword, five heading lines
    (the manual's, PDF p. 74), then x y σ rows of a small peak on 100 counts."""
    heading = ["TITLE synthetic", "COND: neutrons",
               "12.5 7.0 1.0" if heading_number else "FILE: synthetic.xys",
               f"TEMP {temp}" if temp is not None else "! no temperature",
               f"INTER {inter} 0.05"]
    rows = [f"{10 + 0.1 * i:.3f} {100.0 + 50.0 * (i == 50):.3f} 10.0"
            for i in range(120)]
    path.write_text("\n".join(["XYDATA", *heading, *rows]) + "\n",
                    encoding="utf-8")
    return path


def test_an_xydata_heading_carries_its_temperature(tmp_path):
    """``TEMP tsamp`` becomes the series coordinate; main before this dropped it.

    The positive arm is the same file with no ``TEMP``, which says nothing,
    and a plain two-column file, which never had a heading to read.
    """
    read = rx.read_pattern(_xydata(tmp_path / "t.xys", temp="4.25  4.31"))
    assert read.metadata["temperature_k"] == "4.25"
    assert read.intensity[0] == 100.0 and read.sigma[0] == 10.0
    assert len(read.intensity) == 120
    silent = rx.read_pattern(_xydata(tmp_path / "n.xys", temp=None))
    assert "temperature_k" not in silent.metadata
    plain = write_xy(tmp_path / "plain.xy", [10.0, 10.1, 10.2], [1.0, 2.0, 3.0])
    assert "temperature_k" not in rx.read_pattern(plain).metadata


@pytest.mark.parametrize("name, kelvin", [
    ("11BM_NAC.fxye", "298.0"), ("11BM_LaB6_cBN_mg2044.xye", "295.0"),
    ("seqrefine_cucr2o4/OH_00.fxye", "6.778")])
def test_an_11bm_header_states_the_specimen_temperature(name, kelvin):
    """APS 11-BM writes ``# Temp (K) =`` into both files it exports, and two
    readers claim them.  GSAS-II 5.8.4 reads the line (``G2pwd_fxye.py``)."""
    assert rx.read_pattern(DATA / name).metadata["temperature_k"] == kelvin


@pytest.mark.parametrize("line", [
    "# Temp (K) = 0.0", "# Temp (K) = unknown", "# Temp (K) = nan",
    "# Temp (C) = 25.0", "# Furnace Temp (K) = 400.0", "# Temperature = 300"])
def test_a_temperature_line_of_another_spelling_or_no_value_is_not_read(tmp_path, line):
    """Only the spelling that names the quantity and the unit is read."""
    p = tmp_path / "other.xye"
    p.write_text(line + "\n10.0 1.0 1.0\n10.1 2.0 1.0\n10.2 3.0 1.0\n", encoding="utf-8")
    assert "temperature_k" not in rx.read_pattern(p).metadata


def test_a_d1b_temp_line_of_three_values_reads_its_first():
    """ILL's D1B writes three values on ``TEMP``; the manual names one,
    ``tsamp``, and the reader keeps that one and surfaces no other (WP-1952).
    The third is a round value on every tracked file, and the empty
    cryostat's first value, 330 K at a 120 K set point, is still what is read:
    there was no sample to measure, and the reader does not choose."""
    d1b = DATA / "d1b_co3o4_quench"
    assert rx.read_pattern(d1b / "873q-300K.dat").metadata["temperature_k"] == "298.377"
    assert rx.read_pattern(d1b / "vanadium_can_120K.dat").metadata["temperature_k"] == "330.0"


def test_an_xydata_heading_line_is_never_read_as_a_point(tmp_path):
    """The manual makes the five lines after the keyword a heading, numeric or not."""
    read = rx.read_pattern(_xydata(tmp_path / "h.xys", heading_number=True))
    assert len(read.intensity) == 120
    assert min(read.two_theta) == pytest.approx(10.0)


def _xydata_two_column(path: Path, inter: str) -> Path:
    """The same file with no σ column, so σ is the reader's to derive."""
    rows = [f"{10 + 0.1 * i:.3f} {100.0 + 50.0 * (i == 50):.3f}" for i in range(120)]
    path.write_text("\n".join(["XYDATA", "TITLE synthetic", "COND: neutrons",
                               "FILE: synthetic.xys", "TEMP 4.25",
                               f"INTER {inter} 0.05", *rows]) + "\n",
                    encoding="utf-8")
    return path


def test_an_xydata_multiplier_is_applied_as_the_manual_defines_it(tmp_path):
    """#1064: ``fac_x`` multiplies x, ``fac_y`` multiplies y and σ (FullProf
    manual, 2001, PDF p. 74, ``Ins = 10``), and a factor other than 1 says so.

    Main before this refused the file by name ("fac_y = 2"), and before #1080
    read it as written.  The unit factors of the same file are the negative
    arm: the numbers are the file's and nothing is reported.
    """
    notes: list = []
    read = rx.read_pattern(_xydata(tmp_path / "y.xys", inter="1.0 2.0 0"),
                           diagnostics=notes)
    assert read.intensity[0] == 200.0 and read.intensity[50] == 300.0
    assert read.sigma[0] == 20.0
    assert read.two_theta[0] == pytest.approx(10.0)
    (note,) = [n for n in notes if n.code == "XYDATA_INTER_APPLIED"]
    assert note.level == "info" and "fac_y = 2" in note.message
    assert note.where == ["intensity", "sigma"]

    notes = []
    read = rx.read_pattern(_xydata(tmp_path / "x.xys", inter="0.5 1.0 0"),
                           diagnostics=notes)
    assert read.two_theta[0] == pytest.approx(5.0)
    assert read.two_theta[-1] == pytest.approx(0.5 * (10 + 0.1 * 119))
    assert read.intensity[0] == 100.0 and read.sigma[0] == 10.0
    (note,) = [n for n in notes if n.code == "XYDATA_INTER_APPLIED"]
    assert "fac_x = 0.5" in note.message and note.where == ["two_theta"]

    notes = []
    unit = rx.read_pattern(_xydata(tmp_path / "u.xys", inter="1.0000 1.0000 2"),
                           diagnostics=notes)
    assert unit.intensity[0] == 100.0 and unit.sigma[0] == 10.0
    assert "XYDATA_INTER_APPLIED" not in [n.code for n in notes]


def test_an_xydata_multiplier_without_a_sigma_column_gives_the_poisson_sigma_of_the_product(
        tmp_path):
    """No σ column: σ is √(fac_y·y), the Poisson value of the multiplied y.

    The manual does not say whether FullProf multiplies before or after
    taking √y.  FullProf 8.20 run as a black box on synthetic files refines a
    file of y/2 under ``fac_y = 2`` to the same χ² as the file of y under
    ``fac_y = 1``, which is √(fac_y·y); fac_y·√y would have halved it.  So σ
    stays the fallback, computed on the multiplied intensity.
    """
    notes: list = []
    read = rx.read_pattern(_xydata_two_column(tmp_path / "p.xys", "1.0 2.0 0"),
                           diagnostics=notes)
    assert read.intensity[0] == 200.0 and read.sigma is None
    assert read.sig()[0] == pytest.approx(200.0 ** 0.5)
    (note,) = [n for n in notes if n.code == "XYDATA_INTER_APPLIED"]
    assert note.where == ["intensity"] and "no σ column" in note.message


@pytest.mark.parametrize(("inter", "named"), [
    ("1.0 1.0 1", "Interpol = 1"), ("1.0 0.0 0", "fac_y = 0"),
    ("-1.0 1.0 0", "fac_x = -1"), ("1.0 nan 0", "fac_y = nan")])
def test_an_xydata_interpolation_or_unusable_multiplier_is_refused_by_name(
        tmp_path, inter, named):
    """Interpolating to a constant step would read a different pattern from
    FullProf's, and a multiplier that is not positive would reverse or collapse
    the axis or flip every intensity's sign: each is refused, naming the value."""
    with pytest.raises(ValueError, match=named):
        rx.read_pattern(_xydata(tmp_path / "f.xys", inter=inter))


# ----------------------------------------------- pdCIF: the net intensity column
# ``_pd_proc_intensity_net`` is the item a TOPAS deposit writes (WP-1806, #561).
# It is read last of the intensity items, reported every time it is the one
# read, and a column labelled net that never comes near zero is reported as
# still carrying its background.  Nothing is repaired: y is the file's.

def _write_pdcif(path, columns: dict[str, list[float]]):
    """A one-block pdCIF holding ``columns`` as one loop, 2θ first; a ``str``
    cell is written as it is (``?`` and ``.`` are the CIF nulls)."""
    tags = list(columns)
    rows = zip(*(columns[t] for t in tags))
    text = ("data_synthetic\nloop_\n" + "".join(f"{t}\n" for t in tags)
            + "".join(" ".join(v if isinstance(v, str) else repr(float(v)) for v in r)
                      + "\n" for r in rows))
    path.write_text(text, encoding="utf-8")
    return path


_TT = [10.0, 10.01, 10.02, 10.03, 10.04, 10.05]
_Y = [400.0, 410.0, 900.0, 1200.0, 420.0, 405.0]
#: weights with a variable counting time folded in, so σ = 1/√w is not √y
_W = [0.0050, 0.0049, 0.0011, 0.0016, 0.0048, 0.0049]


def test_a_net_column_reads_with_its_weights_and_is_reported(tmp_path):
    """T1: the item TOPAS deposits, refused before it was in ``_PDCIF_Y``."""
    p = _write_pdcif(tmp_path / "net.cif", {
        "_pd_proc_2theta_corrected": _TT, "_pd_proc_ls_weight": _W,
        "_pd_proc_intensity_net": _Y})
    found: list = []
    pat = rx.read_pattern(p, diagnostics=found)
    assert pat.intensity == _Y
    assert pat.sigma == pytest.approx([1 / w ** 0.5 for w in _W], rel=1e-12)
    assert "PATTERN_INTENSITY_NET" in [d.code for d in found]
    assert pat.metadata["intensity_item"] == "_pd_proc_intensity_net"


def _deposit(point_ids=range(1, 7)) -> str:
    """Issue #1449's shape: an IUCr profile whose first column is the point id."""
    return ("# deposited profile\n\ndata_demo_profile\nloop_\n _pd_proc_point_id\n"
            " _pd_proc_2theta_corrected\n _pd_proc_intensity_total\n"
            " _pd_calc_intensity_total\n"
            + "".join(f"{i} {t:.2f} {y:.1f} {0.98 * y:.1f}\n"
                      for i, t, y in zip(point_ids, _TT, _Y, strict=True)))


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16"])
@pytest.mark.parametrize("suffix", [".rtv", ".txt", ".TXT", ".dat", ""])
def test_a_pdcif_profile_is_read_as_one_whatever_its_suffix(tmp_path, suffix, encoding):
    """Issue #1449.  Read as plain columns the point id is 2θ and 2θ is the
    intensity, and with ids under 180 nothing refuses it.  The ``block`` option
    is honoured, so no ``READER_OPTION_IGNORED`` either."""
    p = tmp_path / f"demo{suffix}"
    p.write_text(_deposit(), encoding=encoding)
    found: list = []
    pat = rx.read_pattern(p, block="profile", diagnostics=found)
    assert identify_format(p).name == pat.metadata["format"] == "pdcif"
    assert pat.two_theta == _TT and pat.intensity == _Y
    assert found == []


@pytest.mark.parametrize("text", [
    # a structure CIF names no profile
    "data_s\n_cell_length_a 5.0\nloop_\n_atom_site_label\n_atom_site_occupancy\nC1 1.0\n",
    # columns under a title that mentions the items without being a CIF
    "from _pd_proc_2theta_corrected _pd_proc_intensity_net\n10 1\n11 2\n",
    # an intensity loop whose range states no step
    "data_r\n_pd_meas_2theta_range_min 10\n_pd_meas_2theta_range_max 11\n"
    "loop_\n_pd_meas_counts_total\n"
    + "".join(f"{100 + i}\n" for i in range(11)),
    # a CIF-looking title over two plain columns
    "data_run3\n" + "".join(f"{10 + 0.1 * i:.1f} {100 + i}\n" for i in range(12)),
])
def test_text_that_is_no_pdcif_profile_is_not_claimed_as_one(tmp_path, text):
    p = tmp_path / "a.txt"
    p.write_text(text, encoding="utf-8")
    assert identify_format(p).name == "xy"


def _constant_step(n: int, lo="10", hi="12", inc="0.02", family="_pd_meas",
                   item="_pd_meas_counts_total", points: int | None = None) -> str:
    """A profile whose 2θ is a range, the dictionary's place for a constant step."""
    count = "" if points is None else f"{family}_number_of_points {points}\n"
    return (f"data_run\n{family}_2theta_range_min {lo}\n{family}_2theta_range_max {hi}\n"
            f"{family}_2theta_range_inc {inc}\n{count}loop_\n{item}\n"
            + "".join(f"{100 + i % 7}\n" for i in range(n)))


@pytest.mark.parametrize("family,item", [
    ("_pd_meas", "_pd_meas_counts_total"), ("_pd_proc", "_pd_proc_intensity_total"),
    # the intensity's own family states no range, so the other's is its axis
    ("_pd_meas", "_pd_proc_intensity_total")])
@pytest.mark.parametrize("suffix", [".cif", ".txt"])
def test_a_constant_step_pdcif_reads_its_range(tmp_path, suffix, family, item):
    p = tmp_path / f"run{suffix}"
    p.write_text(_constant_step(101, family=family, item=item), encoding="utf-8")
    found: list = []
    pat = rx.read_pattern(p, diagnostics=found)
    assert pat.metadata["format"] == "pdcif" and found == []
    assert np.allclose(pat.two_theta, np.arange(101) * 0.02 + 10.0, atol=1e-12)
    assert pat.intensity[:3] == [100.0, 101.0, 102.0]


@pytest.mark.parametrize("lo,hi,inc,n,points", [
    ("5", "50.0026", "0.009", 5000, 5000),        # COD 1567181: a rounded step
    ("2.81000", "99.99191", "0.01", 9719, None),  # COD 1550439
    ("2", "35", ".005", 6601, 6601),              # COD 2242872
    ("10", "12.0098", "0.02", 101, None)])        # 100.49 steps, half a step at most
def test_a_constant_step_range_as_deposited(tmp_path, lo, hi, inc, n, points):
    """The range three deposits state beside their count, on a synthetic profile."""
    p = tmp_path / "run.cif"
    p.write_text(_constant_step(n, lo, hi, inc, points=points), encoding="utf-8")
    tt = np.array(rx.read_pattern(p).two_theta)
    assert (tt.size, tt[0], tt[-1]) == (n, float(lo), float(hi))
    assert np.ptp(np.diff(tt)) < 1e-9


@pytest.mark.parametrize("n,points,inc", [
    (100, None, "0.02"), (90, 101, "0.02"), (101, 90, "0.02"), (90, 90, "0.02"),
    # 100 points put the step at 0.0202, which rounds to 0.02 all the same
    (100, 101, "0.02"), (101, None, "0"), (101, None, "-0.02"), (1, None, "0.02")])
def test_a_constant_step_range_that_does_not_fit_its_points_is_refused(
        tmp_path, n, points, inc):
    p = tmp_path / "run.cif"
    p.write_text(_constant_step(n, inc=inc, points=points), encoding="utf-8")
    with pytest.raises(ValueError, match=r"run\.cif.*2θ from 10 to 12°"):
        rx.read_pattern(p)
    # 100.51 steps: past the half step that the deposited ranges above stay under
    p.write_text(_constant_step(101, "10", "12.0102", "0.02"), encoding="utf-8")
    with pytest.raises(ValueError, match="holds 101"):
        rx.read_pattern(p)


def test_a_2theta_column_outranks_a_range_beside_it(tmp_path):
    p = tmp_path / "run.cif"
    p.write_text(_constant_step(5) + _deposit().split("\n", 2)[2], encoding="utf-8")
    pat = rx.read_pattern(p)
    assert pat.metadata["block"] == "demo_profile" and pat.two_theta == _TT


@pytest.mark.parametrize("positions,named", [
    ("_pd_meas_time_of_flight", "times of flight"), ("_pd_proc_recip_len_Q", "values of Q"),
    ("_pd_proc_d_spacing", "d-spacings"), ("_pd_proc_point_id", "no 2θ")])
def test_a_pdcif_with_no_2theta_says_what_it_has(tmp_path, positions, named):
    p = tmp_path / "bank.cif"
    p.write_text(f"data_bank\nloop_\n{positions}\n_pd_proc_intensity_total\n"
                 + "".join(f"{1 + i} {100 + i}\n" for i in range(30)), encoding="utf-8")
    with pytest.raises(ValueError, match=named):
        rx.read_pattern(p)


def test_a_pdcif_cut_short_says_how_many_points_are_missing(tmp_path):
    p = tmp_path / "cut.cif"
    p.write_text(_deposit().replace("loop_", "_pd_proc_number_of_points 9\nloop_"),
                 encoding="utf-8")
    found: list = []
    assert rx.read_pattern(p, diagnostics=found).two_theta == _TT
    assert [(d.code, d.value) for d in found] == [("PATTERN_FEWER_POINTS_THAN_DECLARED", 3.0)]
    # a count of the measurement says nothing about a processed column
    p.write_text(_deposit().replace("loop_", "_pd_meas_number_of_points 9\nloop_"),
                 encoding="utf-8")
    found.clear()
    rx.read_pattern(p, diagnostics=found)
    assert found == []


def test_the_pdcif_claim_is_case_blind_as_cif_is(tmp_path):
    p = tmp_path / "upper.txt"
    p.write_text(_deposit().replace("_pd_proc", "_PD_PROC")
                 .replace("data_", "DATA_").replace("loop_", "LOOP_"), encoding="utf-8")
    assert rx.read_pattern(p).two_theta == _TT


def test_the_same_values_as_a_total_column_read_identically_and_say_nothing(tmp_path):
    """T2, the control: only the item's name differs, so only the report may."""
    net = _write_pdcif(tmp_path / "net.cif", {
        "_pd_proc_2theta_corrected": _TT, "_pd_proc_ls_weight": _W,
        "_pd_proc_intensity_net": _Y})
    total = _write_pdcif(tmp_path / "total.cif", {
        "_pd_proc_2theta_corrected": _TT, "_pd_proc_ls_weight": _W,
        "_pd_proc_intensity_total": _Y})
    found: list = []
    a, b = rx.read_pattern(net), rx.read_pattern(total, diagnostics=found)
    assert (a.two_theta, a.intensity, a.sigma) == (b.two_theta, b.intensity, b.sigma)
    assert found == []
    assert "intensity_item" not in b.metadata


def test_a_total_column_beside_a_net_one_wins(tmp_path):
    """T3: net is last, so a file stating both reads as it did before."""
    p = _write_pdcif(tmp_path / "both.cif", {
        "_pd_proc_2theta_corrected": _TT, "_pd_proc_ls_weight": _W,
        "_pd_proc_intensity_net": [v - 300.0 for v in _Y],
        "_pd_proc_intensity_total": _Y})
    found: list = []
    pat = rx.read_pattern(p, diagnostics=found)
    assert pat.intensity == _Y
    assert found == []


def test_a_net_columns_own_su_wins_over_the_weights(tmp_path):
    """T4: the su suffix rule reaches the net item with no code of its own."""
    su = [21.0, 22.0, 33.0, 37.0, 22.5, 21.5]
    p = _write_pdcif(tmp_path / "su.cif", {
        "_pd_proc_2theta_corrected": _TT, "_pd_proc_ls_weight": _W,
        "_pd_proc_intensity_net": _Y, "_pd_proc_intensity_net_su": su})
    assert rx.read_pattern(p).sigma == su


def test_the_acridine_deposit_reads_its_weights_and_its_net_column_disagrees():
    """T5, the real file (COD 2242872, ``tests/data/README.md``).

    Its weights carry a variable counting time, so w·y is about 1 at low angle
    and about 5 from 26 to 30°: a σ taken as √y instead would weigh the high
    half wrongly by up to √5.  Its net column never comes within 14σ of zero,
    so the contradiction fires.
    """
    import numpy as np

    found: list = []
    pat = rx.read_pattern(DATA / "cod_2242872.cif", diagnostics=found)
    tt, y = np.array(pat.two_theta), np.array(pat.intensity)
    s = np.array(pat.sigma)
    assert len(tt) == 6601
    assert (tt[0], tt[-1]) == (2.002, 35.002)
    wy = y / s ** 2
    assert np.median(wy[tt < 18.0]) == pytest.approx(1.05, abs=0.02)
    assert np.median(wy[(tt >= 26.0) & (tt < 30.0)]) == pytest.approx(5.1, abs=0.1)
    codes = [d.code for d in found]
    assert codes == ["PATTERN_INTENSITY_NET", "PATTERN_NET_HAS_BACKGROUND"]
    assert found[1].level == "warning"
    assert found[1].value == pytest.approx(14.12, abs=0.01)


def test_a_net_column_with_a_true_zero_baseline_is_only_reported(tmp_path):
    """T6, the contradiction's negative arm: a subtracted pattern returns to
    within noise of zero between its peaks, so only the info code fires."""
    import numpy as np

    rng = np.random.default_rng(1806)
    tt = np.round(np.arange(10.0, 12.0, 0.01), 4)
    peak = 2000.0 * np.exp(-0.5 * ((tt - 11.0) / 0.03) ** 2)
    sig = np.sqrt(peak + 100.0)      # a background of 100 was subtracted
    y = peak + rng.normal(0.0, 1.0, tt.size) * sig
    p = _write_pdcif(tmp_path / "zero.cif", {
        "_pd_proc_2theta_corrected": tt.tolist(),
        "_pd_proc_ls_weight": (1.0 / sig ** 2).tolist(),
        "_pd_proc_intensity_net": y.tolist()})
    found: list = []
    rx.read_pattern(p, diagnostics=found)
    assert [d.code for d in found] == ["PATTERN_INTENSITY_NET"]


def _offset_net(tmp_path, name, extra=None):
    """A net column riding 300 counts above zero everywhere, with its weights."""
    cols = {"_pd_proc_2theta_corrected": _TT, "_pd_proc_ls_weight": _W,
            "_pd_proc_intensity_net": [v + 300.0 for v in _Y]}
    cols.update(extra or {})
    found: list = []
    rx.read_pattern(_write_pdcif(tmp_path / name, cols), diagnostics=found)
    return [d for d in found if d.code == "PATTERN_NET_HAS_BACKGROUND"]


def test_the_suggestion_tells_the_two_readings_apart_and_prescribes_neither(tmp_path):
    """T6c: whether a column still carries a background is a fact about the
    file's history.  The warning gives the minimum and its 2θ and names both
    readings; the suggestion says how to tell them apart (y against
    y - bkg_calc where the file states one, an empty baseline otherwise) and
    names each reading's fix, so it never says to hold the curve outright."""
    plain, = _offset_net(tmp_path, "plain.cif")
    assert "so the background was not subtracted" not in plain.message
    assert "a background was left in" in plain.message
    assert "no empty baseline" in plain.message
    assert "2θ = " in plain.message
    assert plain.suggestion.startswith("tell the two readings apart")
    assert "look for an empty stretch of baseline" in plain.suggestion
    assert "y - _pd_proc_intensity_bkg_calc" not in plain.suggestion
    held, = _offset_net(tmp_path, "held.cif", {
        "_pd_proc_intensity_bkg_calc": [300.0] * len(_TT)})
    assert held.suggestion.startswith("tell the two readings apart")
    assert "compare y with y - _pd_proc_intensity_bkg_calc" in held.suggestion
    assert "BackgroundFixedPlusChebyshev" in held.suggestion
    assert "already be subtracted" in held.suggestion


def test_a_column_already_subtracted_by_the_files_curve_is_not_told_to_hold_it(
        tmp_path):
    """T6e: the depositor subtracted ``_pd_proc_intensity_bkg_calc`` and the
    pattern is windowed onto a peak cluster, so the warning fires on a column
    that is already net.  Holding the curve would count the background twice,
    so the suggestion must not prescribe that, and must say how to see it."""
    import numpy as np

    rng = np.random.default_rng(1806)
    tt = np.round(np.arange(10.95, 11.05, 0.01), 4)
    peak = 2000.0 * np.exp(-0.5 * ((tt - 11.0) / 0.03) ** 2)
    sig = np.sqrt(peak + 100.0)
    y = peak + rng.normal(0.0, 1.0, tt.size) * sig      # already net
    p = _write_pdcif(tmp_path / "sub.cif", {
        "_pd_proc_2theta_corrected": tt.tolist(),
        "_pd_proc_ls_weight": (1.0 / sig ** 2).tolist(),
        "_pd_proc_intensity_net": y.tolist(),
        "_pd_proc_intensity_bkg_calc": [100.0] * tt.size})
    found: list = []
    rx.read_pattern(p, diagnostics=found)
    warn, = [d for d in found if d.code == "PATTERN_NET_HAS_BACKGROUND"]
    assert not warn.suggestion.startswith("hold")
    assert "compare y with y - _pd_proc_intensity_bkg_calc" in warn.suggestion
    assert "when y - it reaches zero" in warn.suggestion
    assert "may already be subtracted" in warn.suggestion


def test_a_subtracted_pattern_windowed_onto_a_peak_cluster_misfires(tmp_path):
    """T6d, the threshold's stated failure case: with no empty baseline in range
    a truly subtracted column never nears zero, and the warning fires.  Pinned
    so the limit stays written down in ``help.py`` and the skill row."""
    import numpy as np

    rng = np.random.default_rng(1806)
    tt = np.round(np.arange(10.95, 11.05, 0.01), 4)
    peak = 2000.0 * np.exp(-0.5 * ((tt - 11.0) / 0.03) ** 2)
    sig = np.sqrt(peak + 100.0)
    y = peak + rng.normal(0.0, 1.0, tt.size) * sig
    p = _write_pdcif(tmp_path / "window.cif", {
        "_pd_proc_2theta_corrected": tt.tolist(),
        "_pd_proc_ls_weight": (1.0 / sig ** 2).tolist(),
        "_pd_proc_intensity_net": y.tolist()})
    found: list = []
    rx.read_pattern(p, diagnostics=found)
    assert [d.code for d in found] == ["PATTERN_INTENSITY_NET",
                                       "PATTERN_NET_HAS_BACKGROUND"]


def test_a_calculated_net_column_alone_is_still_refused(tmp_path):
    """T7: ``_pd_calc_intensity_net`` is a model, never a measurement."""
    p = _write_pdcif(tmp_path / "calc.cif", {
        "_pd_proc_2theta_corrected": _TT, "_pd_calc_intensity_net": _Y})
    with pytest.raises(ValueError, match="no pdCIF pattern block found"):
        rx.read_pattern(p)


def test_a_single_zero_weight_excludes_that_point_and_keeps_the_column(tmp_path):
    """T8: the pdCIF dictionary defines a zero ``_pd_proc_ls_weight`` as "a data
    point not used for refinement" (``_pd_proc.ls_weight``).  One zero used to
    drop the whole column to the Poisson fallback with no diagnostic, so every
    other point lost its weight; now that point alone is excluded."""
    import numpy as np

    w = list(_W)
    w[2] = 0.0
    p = _write_pdcif(tmp_path / "zero_w.cif", {
        "_pd_proc_2theta_corrected": _TT, "_pd_proc_ls_weight": w,
        "_pd_proc_intensity_total": _Y})
    found: list = []
    pat = rx.read_pattern(p, diagnostics=found)
    kept = [i for i in range(len(_TT)) if i != 2]
    assert [pat.sigma[i] for i in kept] == pytest.approx(
        [1 / w[i] ** 0.5 for i in kept], rel=1e-12)
    assert pat.excluded_regions == [pytest.approx((10.015, 10.025))]
    mask = pat.in_range_mask()
    assert mask.tolist() == [True, True, False, True, True, True]
    assert [d.code for d in found] == ["PATTERN_ZERO_WEIGHT_EXCLUDED"]
    assert found[0].value == 1.0
    assert np.isfinite(pat.sigma).all()


def _esd_deposit(weights=None, scale=1.0) -> str:
    """Issue #1449's snippet: one peak on 1000 counts, the weight column √y."""
    import numpy as np

    tt = 5.0 + 0.01 * np.arange(41)
    y = scale * (1000 + 500 * np.exp(-((tt - 5.2) / 0.03) ** 2))
    w = scale * np.sqrt(y / scale) if weights is None else weights(y)
    return ("data_demo_profile\nloop_\n _pd_proc_point_id\n"
            " _pd_proc_2theta_corrected\n _pd_proc_intensity_net\n"
            " _pd_calc_intensity_net\n _pd_proc_ls_weight\n"
            + "".join(f"{i} {a:.2f} {b:.8g} {0.98 * b:.8g} {c:.8g}\n"
                      for i, (a, b, c) in enumerate(zip(tt, y, w), 1)))


def _read_text(path, text):
    path.write_text(text, encoding="utf-8")
    found: list = []
    return rx.read_pattern(path, diagnostics=found), {d.code: d for d in found}


@pytest.mark.parametrize("suffix", [".rtv", ".cif"])
def test_a_weight_column_of_esds_is_read_and_reported(tmp_path, suffix):
    """Issue #1449.  The column is still 1/σ², the dictionary's definition, and
    the warning gives the σ that makes against √y.  The net column's own check
    divides by the column itself, never by that σ."""
    import numpy as np

    pat, found = _read_text(tmp_path / f"demo{suffix}", _esd_deposit())
    y = np.array(pat.intensity)
    assert np.array(pat.sigma) == pytest.approx(y ** -0.25, rel=1e-6)
    warn = found["PATTERN_WEIGHT_SCALES_AS_ESD"]
    assert warn.level == "warning" and warn.where == ["_pd_proc_ls_weight"]
    assert warn.value == pytest.approx(0.5, abs=1e-6)
    assert "as y^0.50" in warn.message
    assert "a median σ of 0.00562·√y" in warn.message
    assert "own median is 1·√y" in warn.message
    assert "original file again" in warn.suggestion
    net = found["PATTERN_NET_HAS_BACKGROUND"]
    assert net.value == pytest.approx(1000 ** 0.5, rel=1e-6)
    assert "with the weight column taken as σ" in net.message
    assert found["PATTERN_WEIGHT_SCALES_AS_ESD"] in pat.diagnostics


def test_the_advice_for_an_esd_column_gives_the_right_sigma(tmp_path):
    """Written out as 2θ, intensity and σ, the file reads with σ = √y."""
    import numpy as np

    pat, _ = _read_text(tmp_path / "demo.cif", _esd_deposit())
    esd = 1.0 / np.array(pat.sigma) ** 2
    out = "".join(f"{a} {b} {c}\n" for a, b, c in
                  zip(pat.two_theta, pat.intensity, esd, strict=True))
    again, found = _read_text(tmp_path / "demo.xye", out)
    assert again.sigma == pytest.approx(np.sqrt(pat.intensity), rel=1e-6)
    assert found == {}


@pytest.mark.parametrize("weights", [
    lambda y: 1.0 / y,             # counts
    lambda y: 100.0 / y,           # counts under a scaled weight
    lambda y: 0.0 * y + 0.01,      # one weight for every point
], ids=["counts", "scaled", "constant"])
def test_a_column_of_weights_is_not_called_esds(tmp_path, weights):
    pat, found = _read_text(tmp_path / "w.cif", _esd_deposit(weights))
    assert "PATTERN_WEIGHT_SCALES_AS_ESD" not in found
    assert "with the weight column" not in "".join(d.message for d in found.values())


@pytest.mark.parametrize("w", ["31.623", "0.001"])
def test_a_flat_pattern_says_nothing_about_its_weight_column(tmp_path, w):
    """The stated limit: every intensity equal leaves no slope to read, and a
    mean of equal logarithms that rounds must not make one."""
    rows = "".join(f"{10 + 0.01 * i:.2f} 1000.1 {w}\n" for i in range(41))
    _, found = _read_text(tmp_path / "flat.cif", (
        "data_flat\nloop_\n_pd_proc_2theta_corrected\n_pd_proc_intensity_total\n"
        "_pd_proc_ls_weight\n" + rows))
    assert set(found) == {"PATTERN_SIGMA_CONSTANT"}


@pytest.mark.parametrize("scale", [1e-6, 0.01, 1e5])
def test_rescaled_intensities_and_esds_give_the_same_warning(tmp_path, scale):
    """Intensity and σ scaled together are the same measurement."""
    _, one = _read_text(tmp_path / "a.cif", _esd_deposit())
    _, other = _read_text(tmp_path / "b.cif", _esd_deposit(scale=scale))
    assert set(other) == set(one)
    for code in ("PATTERN_WEIGHT_SCALES_AS_ESD", "PATTERN_NET_HAS_BACKGROUND"):
        assert other[code].value == pytest.approx(one[code].value, rel=1e-5)


def test_the_slope_skips_points_with_no_logarithm():
    """A net column can go below zero and a zero weight marks an unused point."""
    import numpy as np

    from rietx.io.formats.pdcif import weight_slope

    y = np.array([-3.0, 0.0, 10.0, 100.0, 1000.0, 50.0])
    w = np.array([5.0, 5.0, 10.0, 100.0, 1000.0, 0.0]) ** 0.5
    assert weight_slope(y, w) == pytest.approx(0.5, rel=1e-12)
    assert weight_slope(-y[2:5], w[2:5]) is None


def _zero_weight_pdcif(path):
    w = list(_W)
    w[2] = 0.0
    return _write_pdcif(path, {
        "_pd_proc_2theta_corrected": _TT, "_pd_proc_ls_weight": w,
        "_pd_proc_intensity_total": _Y})


def test_a_callers_excluded_region_joins_the_readers_zero_weight_one(tmp_path):
    """T8b: ``Project.create(excluded_regions=...)`` used to assign over the
    reader's exclusions, so a zero-weight point re-entered the fit at the
    Poisson placeholder sigma.  Both must be excluded, and survive a reopen."""
    from tests.test_refine_synthetic import perturbed_models

    p = _zero_weight_pdcif(tmp_path / "zero_w.cif")
    structure, ins = perturbed_models()
    project = rx.Project.create(tmp_path / "zw.rex", pattern=p,
                                structure=structure, instrument=ins,
                                excluded_regions=[(10.035, 10.045)])
    for proj in (project, rx.Project.open(project.path)):
        assert proj.data.in_range_mask().tolist() == [
            True, True, False, True, False, True]
        assert len(proj.doc.excluded_regions) == 2


def test_a_series_members_own_exclusions_survive_the_projects_regions(tmp_path):
    """T8c: the same replacement at ``gui/series.py``'s ``read_members``, where a
    series of zero-weight pdCIFs lost them even with no region set by the user."""
    from types import SimpleNamespace

    from rietx.gui import series as series_mod

    p = _zero_weight_pdcif(tmp_path / "zero_w.cif")
    setup = SimpleNamespace(members=[SimpleNamespace(path=p, options={})])
    bare, = series_mod.read_members(setup, [])
    assert bare.in_range_mask().tolist() == [True, True, False, True, True, True]
    both, = series_mod.read_members(setup, [(10.035, 10.045)])
    assert both.in_range_mask().tolist() == [
        True, True, False, True, False, True]
    # a pattern already read takes the regions on a copy, not on itself
    held, = series_mod.read_members(setup, [(10.035, 10.045)], lambda _m: bare)
    assert held.in_range_mask().tolist() == both.in_range_mask().tolist()
    assert bare.in_range_mask().tolist() == [True, True, False, True, True, True]


def test_zero_weight_runs_at_the_ends_and_a_descending_scan(tmp_path):
    """T9: runs at either end are closed intervals of their own points only,
    and a scan stored high to low keeps each zero on its own point."""
    w = [0.0, 0.0, 0.0011, 0.0016, 0.0048, 0.0]
    p = _write_pdcif(tmp_path / "ends.cif", {
        "_pd_proc_2theta_corrected": _TT[::-1], "_pd_proc_ls_weight": w[::-1],
        "_pd_proc_intensity_total": _Y[::-1]})
    found: list = []
    pat = rx.read_pattern(p, diagnostics=found)
    assert pat.two_theta == _TT
    assert pat.in_range_mask().tolist() == [False, False, True, True, True, False]
    assert len(pat.excluded_regions) == 2
    assert [d.code for d in found] == ["PATTERN_SCAN_REVERSED",
                                       "PATTERN_ZERO_WEIGHT_EXCLUDED"]
    assert found[1].value == 3.0


def test_a_weight_column_with_no_positive_weight_is_not_read(tmp_path):
    """T10: all zeros would exclude every point; the column is read as no
    weights, the Poisson fallback, and ``PATTERN_WEIGHT_UNUSABLE`` says so."""
    p = _write_pdcif(tmp_path / "zeros.cif", {
        "_pd_proc_2theta_corrected": _TT, "_pd_proc_ls_weight": [0.0] * len(_TT),
        "_pd_proc_intensity_total": _Y})
    found: list = []
    pat = rx.read_pattern(p, diagnostics=found)
    assert pat.sigma is None and pat.excluded_regions == []
    assert [d.code for d in found] == ["PATTERN_WEIGHT_UNUSABLE"]
    assert found[0].value == 0.0
    assert "no positive weight" in found[0].message
    assert "Poisson" in found[0].message


def test_a_negative_weight_falls_back_to_poisson_and_says_so(tmp_path):
    """T10b: a negative weight has no σ; the column is not read, and the
    diagnostic counts the negative entries."""
    w = list(_W)
    w[1], w[4] = -w[1], -w[4]
    p = _write_pdcif(tmp_path / "neg.cif", {
        "_pd_proc_2theta_corrected": _TT, "_pd_proc_ls_weight": w,
        "_pd_proc_intensity_total": _Y})
    found: list = []
    pat = rx.read_pattern(p, diagnostics=found)
    assert pat.sigma is None and pat.excluded_regions == []
    assert [d.code for d in found] == ["PATTERN_WEIGHT_UNUSABLE"]
    assert found[0].value == 2.0
    assert "2 negative weight(s)" in found[0].message


@pytest.mark.parametrize("null", ["?", "."])
def test_a_cif_null_among_positive_weights_is_counted_as_missing(tmp_path, null):
    """T10d (Yue, round 1): ``?`` and ``.`` read as NaN. Five of the six
    weights are positive, so the message must not say "no positive weight";
    the column is still dropped, as in 1.10.0, and the null is counted on its
    own beside any negative entries."""
    w = list(_W)
    w[2] = null
    p = _write_pdcif(tmp_path / "null.cif", {
        "_pd_proc_2theta_corrected": _TT, "_pd_proc_ls_weight": w,
        "_pd_proc_intensity_total": _Y})
    found: list = []
    pat = rx.read_pattern(p, diagnostics=found)
    assert pat.sigma is None and pat.excluded_regions == []
    assert [d.code for d in found] == ["PATTERN_WEIGHT_UNUSABLE"]
    assert found[0].value == 1.0
    assert "1 missing weight(s)" in found[0].message
    assert "no positive weight" not in found[0].message
    assert "negative" not in found[0].message
    # a negative and two nulls in the same column: each counted on its own
    w[0], w[4] = -w[0], "?"
    p = _write_pdcif(tmp_path / "both.cif", {
        "_pd_proc_2theta_corrected": _TT, "_pd_proc_ls_weight": w,
        "_pd_proc_intensity_total": _Y})
    found = []
    rx.read_pattern(p, diagnostics=found)
    assert found[0].value == 3.0
    assert "1 negative weight(s) and 2 missing weight(s)" in found[0].message


def _left_out_pdcif(path, **columns):
    """The authors fitted 10.01° to 10.03°: outside it the weight and the
    calculated intensity are both ``.``, as GSAS writes a deposit."""
    return _write_pdcif(path, {
        "_pd_proc_2theta_corrected": _TT, "_pd_meas_intensity_total": _Y,
        "_pd_proc_ls_weight": [".", *_W[1:4], ".", "."],
        "_pd_calc_intensity_total": [".", 405.0, 890.0, 1190.0, ".", "."], **columns})


def test_a_range_the_authors_left_out_is_excluded(tmp_path):
    """WP-2006: the empty runs at the ends become excluded regions, the file's
    other weights are used, and the note counts the points and gives their
    share.  Taking the regions away fits every point again."""
    found: list = []
    pat = rx.read_pattern(_left_out_pdcif(tmp_path / "e.cif"), diagnostics=found)
    assert pat.two_theta == _TT and pat.intensity == _Y
    assert pat.in_range_mask().tolist() == [False, True, True, True, False, False]
    assert pat.sigma[1:4] == pytest.approx([w ** -0.5 for w in _W[1:4]])
    (note,) = found
    assert (note.level, note.code, note.value) == ("info", "PATTERN_ZERO_WEIGHT_EXCLUDED", 3.0)
    assert note.where == ["_pd_proc_ls_weight", "_pd_calc_intensity_total"]
    assert note.message == (
        "e.cif: 3 of 6 points (50 %), at 2θ 10-10° and 10.04-10.05°, have neither a "
        "weight nor a calculated intensity, so the file's authors left them out of "
        "their fit. They became 2 excluded region(s); every other point keeps σ = 1/√w.")
    pat.excluded_regions = []
    assert pat.in_range_mask().all()
    assert np.isfinite(pat.sig()).all()


def test_a_zero_weight_keeps_its_meaning_beside_a_range_left_out(tmp_path):
    """The dictionary's zero excludes its own point, and the note says which
    points each mark took."""
    w = [".", _W[1], 0.0, _W[3], ".", "."]
    found: list = []
    pat = rx.read_pattern(_left_out_pdcif(tmp_path / "z.cif", _pd_proc_ls_weight=w),
                          diagnostics=found)
    assert pat.in_range_mask().tolist() == [False, True, False, True, False, False]
    (note,) = found
    assert note.value == 4.0
    assert "1 of 6 points carry _pd_proc_ls_weight = 0" in note.message
    assert "3 of 6 points (50 %)" in note.message


@pytest.mark.parametrize("columns", [
    # nothing beside the weight says the points were left out
    {"_pd_calc_intensity_total": [400.0, 405.0, 890.0, 1190.0, 415.0, 400.0]},
    # a missing weight inside the scan
    {"_pd_proc_ls_weight": [".", _W[1], ".", _W[3], ".", "."],
     "_pd_calc_intensity_total": [".", 405.0, ".", 1190.0, ".", "."]},
    # unknown, which marks nothing
    {"_pd_proc_ls_weight": ["?", *_W[1:4], "?", "?"]},
    # one of two calculated columns has a value there
    {"_pd_calc_intensity_net": [4.0, 5.0, 6.0, 7.0, 8.0, 9.0]},
    # a negative weight costs the column as before
    {"_pd_proc_ls_weight": [".", -_W[1], _W[2], _W[3], ".", "."]},
])
def test_any_other_missing_weight_still_costs_the_column(tmp_path, columns):
    found: list = []
    pat = rx.read_pattern(_left_out_pdcif(tmp_path / "d.cif", **columns), diagnostics=found)
    assert pat.sigma is None and pat.excluded_regions == []
    assert [d.code for d in found] == ["PATTERN_WEIGHT_UNUSABLE"]


def test_the_weights_say_what_was_fitted_where_the_su_gives_sigma(tmp_path):
    """55 of the 97 COD deposits with a range left out write the su on the
    intensity, ``153(7)``.  It stays σ on every point, and the weight column
    still says which points were used, on a scan stored high to low too."""
    y = [f"{v:.0f}({k})" for v, k in zip(_Y, (21, 22, 31, 36, 23, 24))]
    columns = {"_pd_meas_intensity_total": y,
               "_pd_proc_ls_weight": [".", 0.0, _W[2], _W[3], ".", "."]}
    su = [21.0, 22.0, 31.0, 36.0, 23.0, 24.0]
    p = _left_out_pdcif(tmp_path / "su.cif", **columns)
    found: list = []
    pat = rx.read_pattern(p, diagnostics=found)
    assert pat.sigma == su
    assert pat.in_range_mask().tolist() == [False, False, True, True, False, False]
    assert found[-1].message.endswith("every other point keeps the file's σ.")
    columns["_pd_proc_2theta_corrected"] = _TT
    columns["_pd_calc_intensity_total"] = [".", 405.0, 890.0, 1190.0, ".", "."]
    back = rx.read_pattern(_write_pdcif(tmp_path / "back.cif",
                                        {k: v[::-1] for k, v in columns.items()}))
    assert back.sigma == su and back.excluded_regions == pat.excluded_regions


def test_a_series_member_keeps_the_range_its_authors_left_out(tmp_path):
    from types import SimpleNamespace

    from rietx.gui import series as series_mod

    p = _left_out_pdcif(tmp_path / "m.cif")
    setup = SimpleNamespace(members=[SimpleNamespace(path=p, options={})])
    member, = series_mod.read_members(setup, [])
    assert member.in_range_mask().tolist() == [False, True, True, True, False, False]


@pytest.mark.parametrize("own_su", [False, True])
def test_a_project_from_before_keeps_its_fit_and_is_told(tmp_path, own_su):
    """1.14.0 recorded no region for a range the authors left out, and no σ
    where one empty weight had cost the column.  Opening such a project moves
    no number, and the note gives the call that leaves the points out."""
    import json

    from tests.test_refine_synthetic import perturbed_models

    y = {"_pd_meas_intensity_total": [f"{v:.0f}({20 + k})" for k, v in enumerate(_Y)]} if own_su else {}
    structure, ins = perturbed_models()
    project = rx.Project.create(tmp_path / "p.rex", structure=structure, instrument=ins,
                                pattern=_left_out_pdcif(tmp_path / "e.cif", **y))
    again = rx.Project.open(project.path)
    assert again.data.in_range_mask().sum() == 3 and again.data.sigma is not None
    assert "saved without" not in again.data_diagnostics[0].message

    doc = project.path / "project.json"
    raw = json.loads(doc.read_text(encoding="utf-8"))
    regions, raw["excluded_regions"] = raw["excluded_regions"], []
    raw["patterns"][0]["has_sigma"] = own_su
    doc.write_text(json.dumps(raw), encoding="utf-8")
    old = rx.Project.open(project.path)
    assert old.data.in_range_mask().all()
    assert (old.data.sigma is None) is not own_su
    (note,) = old.data_diagnostics
    assert note.message.count("saved without 2 of these regions") == 1
    assert ("√max(y, 1)" in note.message) is not own_su
    assert f"set_excluded_regions({[tuple(r) for r in regions]})" in note.message
    assert old.data.diagnostics == old.data_diagnostics

    # a wider region of the user's own already leaves every such point out
    raw["excluded_regions"] = [[regions[0][0] - 1, regions[0][1]], [regions[1][0], 170.0]]
    doc.write_text(json.dumps(raw), encoding="utf-8")
    (note,) = rx.Project.open(project.path).data_diagnostics
    assert "saved without" not in note.message
    assert ("√max(y, 1)" in note.message) is not own_su


def test_a_usable_weight_column_does_not_fire_the_fallback_code(tmp_path):
    """T10c: positive weights, and weights with zeros among positives, read."""
    for name, w in (("pos", list(_W)), ("zero", [0.0] + list(_W[1:]))):
        p = _write_pdcif(tmp_path / f"{name}.cif", {
            "_pd_proc_2theta_corrected": _TT, "_pd_proc_ls_weight": w,
            "_pd_proc_intensity_total": _Y})
        found: list = []
        pat = rx.read_pattern(p, diagnostics=found)
        assert pat.sigma is not None
        assert "PATTERN_WEIGHT_UNUSABLE" not in [d.code for d in found]
