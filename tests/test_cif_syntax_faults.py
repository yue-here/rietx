"""``structure_from_cif`` names the fault in a malformed file.

gemmi stops on a malformed CIF with ``file:line:col: parse error`` and no
cause, and reads a number it cannot parse as NaN, which then reached the
schema as "value nan lies outside bounds" with no file, tag or value.  The
2026-10-06 MAGNDATA sweep found 70 files stopped by a bare parse error and 3 by
the NaN; every one was malformed, and each kind below is one of them,
reproduced on a hand-written file.  Each test states the edit that fixes the
file, so the message is checked for naming *that*, and the file is checked to
read once the edit is made (the positive arm: the fault named is the fault).
"""

from __future__ import annotations

import re

import pytest

from rietx.crystallography.cif import structure_from_cif

_BASE = b"""data_rocksalt
_cell_length_a 4.2
_cell_length_b 4.2
_cell_length_c 4.2
_cell_angle_alpha 90
_cell_angle_beta 90
_cell_angle_gamma 90
_symmetry_space_group_name_H-M 'F m -3 m'
_journal_name_full 'none'
loop_
_atom_site_label
_atom_site_type_symbol
_atom_site_fract_x
_atom_site_fract_y
_atom_site_fract_z
_atom_site_occupancy
Ni1 Ni 0 0 0 1
O1 O 0.5 0.5 0.5 1
"""
_GOOD = b"_journal_name_full 'none'"


@pytest.mark.parametrize("bad, named", [
    # a MacRoman en dash in an unquoted value, in a file headed CIF 2.0
    (b"_citation_journal_volume 12\xd013", "byte 0xD0 is not UTF-8"),
    ("_chemical_formula_sum “Ni O”".encode(), "typographic quotes"),
    (b"_citation_year 2010\x02", "control character (U+0002)"),
    (b"_journal_name_full 'J. Phys", "not closed on this line"),
    (b"_chemical_formula_sum Ni O", "holds whitespace and is not quoted"),
    (b"journal_name_full 'none'", "lost its underscore"),
])
def test_a_syntax_fault_is_named(tmp_path, bad, named):
    path = tmp_path / "bad.cif"
    path.write_bytes(b"#\\#CIF_2.0\n" + _BASE.replace(_GOOD, bad))
    with pytest.raises(ValueError, match="could not be read") as info:
        structure_from_cif(path)
    assert named in str(info.value)
    assert "line 10" in str(info.value)      # the line the fault is on


def test_a_fault_named_is_the_fault(tmp_path):
    """The positive arm: the same file with the named edit made reads."""
    path = tmp_path / "good.cif"
    path.write_bytes(b"#\\#CIF_2.0\n" + _BASE.replace(
        _GOOD, b"_citation_journal_volume 12-13"))
    assert len(structure_from_cif(path).phases[0].atoms) == 2


@pytest.mark.parametrize("old, new, named", [
    (b"_cell_length_c 4.2", b"_cell_length_c 4.2l(3)",
     "_cell_length_c is '4.2l(3)'"),
    (b"O1 O 0.5 0.5 0.5 1", b"O1 O 0.5(2 0.5 0.5 1",
     "_atom_site_fract_x for site 'O1' is '0.5(2'"),
])
def test_a_malformed_number_is_named(tmp_path, old, new, named):
    path = tmp_path / "bad.cif"
    path.write_bytes(_BASE.replace(old, new))
    with pytest.raises(ValueError, match="not a CIF number") as info:
        structure_from_cif(path)
    assert named in str(info.value)


@pytest.mark.parametrize("new, tag, meaning", [
    (b"O1 O . 0.5 0.5 1", "_atom_site_fract_x", "inapplicable"),
    (b"O1 O 0.5 ? 0.5 1", "_atom_site_fract_y", "unknown"),
    (b"O1 O 0.5 0.5 . 1", "_atom_site_fract_z", "inapplicable"),
])
def test_a_null_coordinate_is_refused_by_name(tmp_path, new, tag, meaning):
    """A coordinate written ``.`` or ``?`` is refused naming the file, the site
    and the tag (#913, item 1).  CIF reads ``?`` as unknown and ``.`` as
    inapplicable, never as zero; gemmi reads both as NaN, which reached the
    schema as an anonymous "value nan lies outside bounds"."""
    path = tmp_path / "null.cif"
    path.write_bytes(_BASE.replace(b"O1 O 0.5 0.5 0.5 1", new))
    with pytest.raises(ValueError, match="not as a number") as info:
        structure_from_cif(path)
    message = str(info.value)
    assert str(path) in message
    assert f"{tag} for site 'O1'" in message
    assert meaning in message


@pytest.mark.parametrize("null", [b"?", b"."])
def test_a_null_occupancy_reads_by_the_core_default(tmp_path, null):
    """An occupancy written ``.`` or ``?`` reads as 1.0, the
    ``_enumeration_default`` of ``_atom_site_occupancy`` in the IUCr core
    dictionary 2.4.5, as an absent column does (#913, item 1)."""
    path = tmp_path / "occ.cif"
    path.write_bytes(_BASE.replace(b"O1 O 0.5 0.5 0.5 1",
                                   b"O1 O 0.5 0.5 0.5 " + null))
    atoms = structure_from_cif(path).phases[0].atoms
    assert [a.occ.value for a in atoms] == [1.0, 1.0]


@pytest.mark.parametrize("old, new, tag, null", [
    (b"_cell_length_a 4.2", b"_cell_length_a ?", "_cell_length_a", "?"),
    (b"_cell_length_b 4.2", b"_cell_length_b .", "_cell_length_b", "."),
    (b"_cell_length_c 4.2", b"_cell_length_c ?", "_cell_length_c", "?"),
])
def test_a_null_cell_length_is_refused_by_name(tmp_path, old, new, tag, null):
    """A cell length written ``?`` or ``.`` that symmetry leaves free is refused
    naming the file and the tag, as a null coordinate is (#913, item 1).  gemmi
    sets no cell when a length is null and keeps its default of 1, 1, 1, 90, 90,
    90, with no NaN for the reader to find, so the file read as a 1 Å cell with
    no diagnostic (PR #1587's review, 2026-11-24).  Under ``F m -3 m``, where the
    other lengths give it, it is filled (``test_cif_cell_filled.py``)."""
    path = tmp_path / "null.cif"
    path.write_bytes(_BASE.replace(old, new).replace(b"F m -3 m", b"P -1"))
    with pytest.raises(ValueError, match="does not give") as info:
        structure_from_cif(path)
    message = str(info.value)
    assert str(path) in message
    assert f"{tag} (written {null!r})" in message
    # a length is never the 0 a source writes as '.', so that advice is a
    # coordinate's alone (PR #2240's review)
    assert "writes 0" not in message


_CELL_TAGS = ("_cell_length_a", "_cell_length_b", "_cell_length_c",
              "_cell_angle_alpha", "_cell_angle_beta", "_cell_angle_gamma")


def _without(text: bytes, *tags: str) -> bytes:
    """``text`` with the lines stating ``tags`` left out."""
    return b"\n".join(line for line in text.split(b"\n")
                      if line.split(b" ")[0].decode() not in tags)


@pytest.mark.parametrize("missing", [
    *((tag,) for tag in _CELL_TAGS),
    ("_cell_length_b", "_cell_angle_gamma"),
    _CELL_TAGS,
])
def test_a_cell_item_left_out_is_refused_by_name(tmp_path, missing):
    """A file that leaves out a cell length or angle its space group leaves free
    is refused naming the file and each missing tag, and no tag it states
    (WP-1933).  gemmi drops the whole cell where one item is missing, so the
    file read as 1, 1, 1, 90, 90, 90 in silence.  An item the space group gives
    is filled (``test_cif_cell_filled.py``)."""
    path = tmp_path / "short.cif"
    base = _BASE.replace(b"F m -3 m", b"P -1")
    path.write_bytes(_without(base, *missing))
    with pytest.raises(ValueError, match="states no ") as info:
        structure_from_cif(path)
    message = str(info.value)
    assert str(path) in message
    assert [tag for tag in _CELL_TAGS if tag in message] == list(missing)
    # the positive arm: the file with the items written reads its own cell
    path.write_bytes(base)
    cell = structure_from_cif(path).phases[0].cell
    assert (cell.a.value, cell.b.value, cell.gamma.value) == (4.2, 4.2, 90.0)


def test_cell_items_apart_are_refused(tmp_path):
    """Six items of which some sit in a loop and some outside it lost the cell
    the same way: gemmi takes them only together.  All six in one loop reads."""
    angles = [t for t in _CELL_TAGS if "angle" in t]
    path = tmp_path / "apart.cif"
    path.write_bytes(_without(_BASE, *angles) + (
        "loop_\n" + "\n".join(angles) + "\n90 90 90\n").encode())
    with pytest.raises(ValueError, match="in different places") as info:
        structure_from_cif(path)
    assert str(path) in str(info.value)
    path.write_bytes(_without(_BASE, *_CELL_TAGS) + (
        "loop_\n" + "\n".join(_CELL_TAGS) + "\n4.2 4.2 4.2 90 90 90\n").encode())
    assert structure_from_cif(path).phases[0].cell.a.value == 4.2


def test_a_dotted_cell_is_read_and_refused_under_its_own_names(tmp_path):
    """A cell stated under the DDLm names is read (#2324), and a refusal of one
    of its numbers names the tag the file holds."""
    path = tmp_path / "dotted.cif"
    dotted = (_BASE.replace(b"_cell_length_", b"_cell.length_")
              .replace(b"_cell_angle_", b"_cell.angle_"))
    path.write_bytes(dotted)
    assert structure_from_cif(path).phases[0].cell.a.value == 4.2
    path.write_bytes(re.sub(rb"(_cell.length_b) \S+", rb"\1 -4.2", dotted))
    with pytest.raises(ValueError, match=r"_cell\.length_b is -4\.2"):
        structure_from_cif(path)
    path.write_bytes(re.sub(rb"(_cell.length_b) \S+", rb"\1 5.1(3", dotted))
    with pytest.raises(ValueError, match=r"_cell\.length_b is '5\.1\(3'"):
        structure_from_cif(path)


@pytest.mark.parametrize("symbol", ["F m -3 m", "P -1"])
@pytest.mark.parametrize("tag, value", [
    *(("_cell_length_b", v) for v in ("0", "0.0(1)", "-4.2")),
    *(("_cell_angle_beta", v) for v in ("0", "-90", "180", "200")),
])
def test_an_impossible_cell_number_is_refused_by_name(tmp_path, tag, value,
                                                      symbol):
    """A length at or below zero, or an angle outside 0 to 180 degrees, is a
    cell of no specimen, refused naming the file, the tag and the value
    (WP-1933).  A zero length read as 0.0 Å in silence; a zero angle was
    refused as a file that does not read as a CIF."""
    old = f"{tag} {'4.2' if 'length' in tag else '90'}\n".encode()
    assert old in _BASE
    path = tmp_path / "impossible.cif"
    path.write_bytes(_BASE.replace(b"F m -3 m", symbol.encode())
                     .replace(old, f"{tag} {value}\n".encode()))
    with pytest.raises(ValueError) as info:
        structure_from_cif(path)
    assert f"{path}: {tag} is {value}, and a cell " in str(info.value)


@pytest.mark.parametrize("angles, reads", [
    ((20, 20, 170), False),       # one angle wider than the other two together
    ((60, 60, 120), False),       # exactly as wide: the three axes lie in a plane
    ((120, 120, 120), False),     # a full turn: flat again
    # flat as printed, where a float sum lands a rounding off 2 x 44.9
    ((10.7, 34.2, 44.9), False),
    ((60, 60, 119.9), True),
    ((119.9, 120, 120), True),
])
def test_angles_that_form_no_cell_are_refused(tmp_path, angles, reads):
    """Three angles each in range can still close on no corner; the two flat
    cases are refused and a cell just inside each edge reads."""
    text = _BASE.replace(b"F m -3 m", b"P -1").decode()
    for name, value in zip(("alpha", "beta", "gamma"), angles):
        text = text.replace(f"_cell_angle_{name} 90", f"_cell_angle_{name} {value}")
    path = tmp_path / "angles.cif"
    path.write_text(text, encoding="utf-8")
    if reads:
        cell = structure_from_cif(path).phases[0].cell
        assert (cell.alpha.value, cell.beta.value, cell.gamma.value) == angles
        return
    with pytest.raises(ValueError, match="form no cell") as info:
        structure_from_cif(path)
    assert str(path) in str(info.value)
