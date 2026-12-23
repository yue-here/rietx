"""A calibration writer refuses what its own reader refuses (WP-2375).

``src/rietx/io/CLAUDE.md`` § Project writers: "Refuse on the way out whatever
the reader refuses on the way in, and refuse it where the value is still in
hand."  ``read_gsas_prm`` and ``read_gsas2_instprm`` refuse an (X, Y) pair
whose Lorentzian FWHM X/cosθ + Y·tanθ goes negative below 2θ = 180° (WP-2002),
and until this WP ``write_gsas_prm`` and ``write_gsas2_instprm`` wrote one:
a file this package wrote and then refused to read.

Three groups.  The pair, which a fit reaches inside the default bounds.  The
rows a caller reaches only by widening a bound by hand, each held to the
outcome measured for it.  And the property the rule states, over every row:
the writer refuses, or the reader reads the file back.  No refinement runs
here, so no figure is drawn.
"""

from __future__ import annotations

import pytest

import rietx as rx
from rietx.io.instrument_profile import (
    from_instrument,
    from_instrument_gsas2,
    read_gsas2_instprm,
    read_gsas_prm,
)
from rietx.model.profiles.caglioti import lorentzian_negative_above
from rietx.schemas.instrument import TCHZ_BOUNDS

#: (format, text builder, file writer, reader)
WRITERS = [
    pytest.param("prm", from_instrument, rx.write_gsas_prm, read_gsas_prm,
                 id="prm"),
    pytest.param("instprm", from_instrument_gsas2, rx.write_gsas2_instprm,
                 read_gsas2_instprm, id="instprm"),
]


def _capillary(x: float | None = None, y: float | None = None) -> rx.Instrument:
    inst = rx.Instrument.debye_scherrer(wavelength=0.41)
    if x is not None:
        inst.profile.x.value = x
    if y is not None:
        inst.profile.y.value = y
    return inst


def _doublet() -> rx.Instrument:
    return rx.Instrument.bragg_brentano()


def _hold(param, value: float) -> None:
    """Set a value as a caller who means it would: widen the bound it is past."""
    if value < param.min:
        param.min = value - abs(value) - 1.0
    if value > param.max:
        param.max = value + abs(value) + 1.0
    param.value = value


# ---------------------------------------------------------------------------
# The pair: reachable inside the default bounds
# ---------------------------------------------------------------------------

#: x, y and the 2θ above which the width is negative, as the message prints it.
REFUSED_PAIRS = [(0.02, -0.05, "47.156"), (0.0, -0.01, "0.000")]


@pytest.mark.parametrize("x, y, edge", REFUSED_PAIRS)
@pytest.mark.parametrize("fmt, to_text, to_file, read", WRITERS)
def test_a_pair_with_a_negative_lorentzian_width_is_refused_before_any_file(
        tmp_path, fmt, to_text, to_file, read, x, y, edge):
    """The audit's finding.  Both values sit inside the default box, so no
    widened bound is needed to reach it; the refusal names both arguments, the
    crossing and the reader that would have refused the file."""
    assert TCHZ_BOUNDS["x"][0] <= x <= TCHZ_BOUNDS["x"][1]
    assert TCHZ_BOUNDS["y"][0] <= y <= TCHZ_BOUNDS["y"][1]
    assert lorentzian_negative_above(x, y) < 180.0
    inst = _capillary(x, y)

    with pytest.raises(ValueError) as text_refusal:
        to_text(inst)
    message = str(text_refusal.value)
    assert "instrument.profile.x" in message
    assert "instrument.profile.y" in message
    assert f"negative above 2θ = {edge}°" in message
    assert read.__name__ in message
    assert "save_instrument_profile" in message

    out = tmp_path / f"refused.{fmt}"
    with pytest.raises(ValueError, match=r"instrument\.profile\.y"):
        to_file(inst, out)
    assert not out.exists()


@pytest.mark.parametrize("x, y", [(0.05, -0.02), (0.02, -0.02), (0.02, 0.0)])
@pytest.mark.parametrize("fmt, to_text, to_file, read", WRITERS)
def test_a_legal_pair_round_trips_negative_y_included(
        tmp_path, fmt, to_text, to_file, read, x, y):
    """A negative Y whose width stays at or above zero to 2θ = 180° is a
    calibration both readers take, so the writers must still write it.
    ``y = -x`` is the edge: the width reaches zero only at 2θ = 180°."""
    assert lorentzian_negative_above(x, y) >= 180.0
    out = tmp_path / f"legal.{fmt}"
    to_file(_capillary(x, y), out)
    back = read(out)
    assert back.profile.x.value == pytest.approx(x, rel=1e-12)
    assert back.profile.y.value == pytest.approx(y, rel=1e-12, abs=0.0)


@pytest.mark.parametrize("fmt, to_text, to_file, read", WRITERS)
def test_both_fixes_the_refusal_names_work(tmp_path, fmt, to_text, to_file, read):
    """The message offers two ways out, and each is checked rather than
    asserted: raising Y to −X gives a file that reads back, and the native
    profile file keeps the pair as it stands."""
    x, y = 0.02, -0.05
    inst = _capillary(x, y)
    with pytest.raises(ValueError, match=r"instrument\.profile\.y to -0\.02 or above"):
        to_text(inst)

    raised = _capillary(x, -x)
    out = tmp_path / f"raised.{fmt}"
    to_file(raised, out)
    assert read(out).profile.y.value == pytest.approx(-x, rel=1e-12)

    native = tmp_path / "kept.json"
    rx.save_instrument_profile(inst, native)
    kept = rx.load_instrument_profile(native)
    assert (kept.profile.x.value, kept.profile.y.value) == (x, y)


# ---------------------------------------------------------------------------
# The siblings: reachable only past a bound the caller widened
# ---------------------------------------------------------------------------

def _negative_x(i):
    _hold(i.profile.x, -0.01)


def _negative_w(i):
    _hold(i.profile.w, -0.001)


def _u_past_the_box(i):
    _hold(i.profile.u, 1.0e6)


def _y_past_the_box(i):
    _hold(i.profile.y, 500.0)


def _x_inside_the_box(i):
    _hold(i.profile.x, 5.0)


def _negative_axial(i):
    _hold(i.geometry.axial_sl, -0.01)


def _negative_axial_positive_sum(i):
    _hold(i.geometry.axial_sl, -0.01)
    _hold(i.geometry.axial_hl, 0.05)


def _polarization_above_one(i):
    _hold(i.source.polarization, 1.2)


def _polarization_below_zero(i):
    _hold(i.source.polarization, -0.1)


def _negative_doublet_weight(i):
    _hold(i.source.lines[1].weight, -0.1)


def _tiny_wavelength(i):
    _hold(i.source.lines[0].wavelength, 1.0e-4)


def _the_pair(i):
    i.profile.x.value, i.profile.y.value = 0.02, -0.05


def _nothing(i):
    pass


#: (edit, base instrument, the argument a .prm refusal names or None where the
#: file reads back, the same for an .instprm).  Each outcome was measured on
#: ``main`` at 2e2ceb3a7 as "written, then refused by the reader" wherever a
#: name stands here, bar the doublet weight under ``.prm``, already refused.
#: The two rows past the box were refused by the ``.prm`` reader there too;
#: that reader now widens its box as the ``.instprm`` reader does.
SIBLINGS = [
    (_nothing, _capillary, None, None),
    (_nothing, _doublet, None, None),
    (_the_pair, _capillary, "profile.y", "profile.y"),
    (_negative_x, _capillary, "profile.x", "profile.x"),
    (_negative_w, _capillary, "profile.w", "profile.w"),
    (_u_past_the_box, _capillary, None, None),
    (_y_past_the_box, _capillary, None, None),
    (_x_inside_the_box, _capillary, None, None),
    (_negative_axial, _capillary, "geometry.axial_sl",
     "geometry.axial_sl + axial_hl"),
    (_negative_axial_positive_sum, _capillary, "geometry.axial_sl", None),
    (_polarization_above_one, _capillary, "source.polarization",
     "source.polarization"),
    (_polarization_below_zero, _capillary, "source.polarization",
     "source.polarization"),
    (_negative_doublet_weight, _doublet, "weight", "source.lines.1.weight"),
    (_tiny_wavelength, _capillary, "source.lines.0.wavelength", None),
]


def _sibling_cases():
    for edit, base, prm_names, instprm_names in SIBLINGS:
        for (fmt, to_text, to_file, read), names in zip(
                (w.values for w in WRITERS), (prm_names, instprm_names),
                strict=True):
            yield pytest.param(
                edit, base, to_file, read, names, fmt,
                id=f"{edit.__name__.lstrip('_')}-{base.__name__.lstrip('_')}-{fmt}")


@pytest.mark.parametrize("edit, base, to_file, read, names, fmt",
                         list(_sibling_cases()))
def test_the_writer_refuses_or_the_reader_reads_the_file_back(
        tmp_path, edit, base, to_file, read, names, fmt):
    """The rule as a property, with each row also held to its own outcome so
    the property cannot go quiet by every row refusing.  A refusal names the
    argument and leaves nothing on disk; a written file reads back."""
    inst = base()
    edit(inst)
    out = tmp_path / f"sibling.{fmt}"
    try:
        to_file(inst, out)
    except ValueError as exc:
        assert names is not None, f"refused a file its reader takes: {exc}"
        assert names in str(exc)
        assert not out.exists()
        return
    assert names is None, f"wrote a value the reader refuses: {names}"
    read(out)


def test_the_sibling_table_holds_both_outcomes_for_both_writers():
    """A guard on the table above: each writer keeps at least one row it
    refuses and one edited row it writes, so neither arm of the property test
    is vacuous."""
    for column in (2, 3):
        outcomes = [row[column] for row in SIBLINGS if row[0] is not _nothing]
        assert any(name is None for name in outcomes)
        assert any(name is not None for name in outcomes)


# ---------------------------------------------------------------------------
# The reader's half: one rule for a width past the default box
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("attr, value", [("u", 1.0e6), ("v", -1.0e6),
                                         ("y", 500.0), ("x", 400.0)])
@pytest.mark.parametrize("fmt, to_text, to_file, read", WRITERS)
def test_a_width_past_the_default_box_reads_back_with_the_box_widened(
        tmp_path, fmt, to_text, to_file, read, attr, value):
    """The default box seeds a lab pattern and a file is its writer's claim,
    so both readers widen the box for a finite width past it.  The ``.prm``
    reader refused one until WP-2375, which left the two siblings disagreeing
    and the ``.prm`` writer with a file its reader would not take."""
    low, high = TCHZ_BOUNDS[attr]
    assert not low <= value <= high
    inst = _capillary()
    _hold(getattr(inst.profile, attr), value)
    out = tmp_path / f"wide.{fmt}"
    to_file(inst, out)
    back = getattr(read(out).profile, attr)
    assert back.value == pytest.approx(value, rel=1e-12)
    assert back.min <= back.value <= back.max


@pytest.mark.parametrize("letter", ["U", "Y"])
@pytest.mark.parametrize("spelling", ["inf", "-inf", "1e400"])
def test_a_non_finite_width_in_an_instprm_is_refused_naming_the_file(
        tmp_path, letter, spelling):
    """Widening is for a value, and infinity is not one: before WP-2375 the
    ``.instprm`` reader moved the bound to infinity and handed back an
    instrument whose width was ``inf``."""
    text = from_instrument_gsas2(_capillary())
    lines = [f"{letter}:{spelling}" if line.startswith(f"{letter}:") else line
             for line in text.splitlines()]
    assert f"{letter}:{spelling}" in lines
    path = tmp_path / "non_finite.instprm"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match=r"non_finite\.instprm"):
        read_gsas2_instprm(path)
