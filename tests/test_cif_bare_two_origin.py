"""A CIF that names a two-origin group by a bare symbol is read in origin 1, and says so.

A space-group type with two origin choices (24 of them: 48, 50, 59, ... 227,
228) is two operator lists, and the H-M symbol alone cannot say which.  The
core CIF dictionary says so of ``_space_group.name_H-M_alt``: it may carry the
basis but not the origin, which only the Hall symbol or the operators fix.
A file that states neither leaves the choice open.  gemmi's reading takes
origin choice 2 there, and before this change the reader kept it and said
nothing, at read or at fit: diamond written in origin choice 1 (C at 0, 0, 0)
came back as ``F d -3 m:2`` with 16 C in the cell.  A ``Phase`` typed with the
same string is read in origin choice 1 and reports
``SPACE_GROUP_SETTING_ASSUMED`` (DESIGN-RULES Rule 1).  The reader now does
both the same way, naming origin 2 as the other reading and how to state it.

The controls: a file whose operator loop, legacy ``_symmetry_equiv_pos_as_xyz``
loop or Hall symbol fixes the origin, a symbol that names its setting, a
single-setting group, and a rhombohedral group (whose axes the cell fixes).
"""

from __future__ import annotations

import gemmi
import pytest

from rietx.crystallography.cif import structure_from_cif

CODE = "SPACE_GROUP_SETTING_ASSUMED"

#: (bare symbol, IT number, cell, one site in origin-choice-1 coordinates)
FAMILIES = {
    "diamond, F d -3 m": ("F d -3 m", 227, (3.567, 3.567, 3.567, 90, 90, 90),
                          ("C1", "C", 0.0, 0.0, 0.0)),
    "P n n n": ("P n n n", 48, (5.1, 6.2, 7.3, 90, 90, 90),
                ("Cu1", "Cu", 0.0, 0.0, 0.0)),
    "I 41/a m d": ("I 41/a m d", 141, (3.785, 3.785, 9.514, 90, 90, 90),
                   ("Ti1", "Ti", 0.0, 0.0, 0.0)),
}


def _cif(symbol_lines: str, cell, site) -> str:
    label, species, x, y, z = site
    return ("data_toy\n" + symbol_lines
            + "".join(f"_cell_{k} {v}\n" for k, v in zip(
                ("length_a", "length_b", "length_c", "angle_alpha",
                 "angle_beta", "angle_gamma"), cell))
            + "loop_\n_atom_site_label\n_atom_site_type_symbol\n"
              "_atom_site_fract_x\n_atom_site_fract_y\n_atom_site_fract_z\n"
            + f"{label} {species} {x} {y} {z}\n")


def _read(tmp_path, text):
    path = tmp_path / "toy.cif"
    path.write_text(text, encoding="utf-8")
    diagnostics: list = []
    structure = structure_from_cif(path, diagnostics=diagnostics)
    return structure, [d for d in diagnostics if d.code == CODE]


def _ops_loop(xhm: str, tag: str = "_space_group_symop_operation_xyz") -> str:
    return ("loop_\n" + tag + "\n" + "".join(
        f"'{op.triplet()}'\n" for op in gemmi.SpaceGroup(xhm).operations()))


@pytest.mark.parametrize("family", FAMILIES)
@pytest.mark.parametrize("tag", ["_space_group_name_H-M_alt",
                                 "_symmetry_space_group_name_H-M"])
@pytest.mark.parametrize("with_number", [False, True], ids=["bare", "with IT number"])
def test_a_bare_two_origin_symbol_reports_the_origin_it_took(
        tmp_path, family, tag, with_number):
    symbol, number, cell, site = FAMILIES[family]
    lines = f"{tag} '{symbol}'\n"
    if with_number:
        lines += f"_space_group_IT_number {number}\n"
    structure, found = _read(tmp_path, _cif(lines, cell, site))

    # origin choice 1, as the same symbol typed into a Phase
    assert structure.phases[0].space_group == f"{symbol}:1"
    assert len(found) == 1
    d = found[0]
    assert d.level == "warning"
    assert d.where == ["phases.0.space_group"]
    assert f"It was resolved to {symbol}:1" in d.message
    assert f"{symbol}:2" in d.message
    # how to state the other origin, in the file's own terms
    assert "_space_group_symop_operation_xyz" in d.suggestion
    assert "_space_group_name_Hall" in d.suggestion
    assert f"If '{symbol}:2' is meant" in d.suggestion
    assert f"otherwise write '{symbol}:1'" in d.suggestion


def test_origin_one_diamond_is_told_what_each_origin_implies(tmp_path):
    """The case that read silently as 16 C.  C at 0, 0, 0 is 8a under
    origin choice 1 and 16c under origin choice 2, so the composition each
    setting implies is what separates them (issue #217's discriminator)."""
    symbol, _, cell, site = FAMILIES["diamond, F d -3 m"]
    structure, found = _read(
        tmp_path, _cif(f"_space_group_name_H-M_alt '{symbol}'\n", cell, site))
    assert structure.phases[0].space_group == "F d -3 m:1"
    assert len(found) == 1
    assert "F d -3 m:2 → C16" in found[0].message
    assert "F d -3 m:1 → C8" in found[0].message


@pytest.mark.parametrize("family", FAMILIES)
@pytest.mark.parametrize("origin", ["1", "2"])
@pytest.mark.parametrize("how", ["symop loop", "legacy loop", "Hall symbol"])
def test_a_file_that_fixes_the_origin_does_not_warn(tmp_path, family, origin, how):
    symbol, _, cell, site = FAMILIES[family]
    xhm = f"{symbol}:{origin}"
    lines = f"_space_group_name_H-M_alt '{symbol}'\n"
    if how == "symop loop":
        lines += _ops_loop(xhm)
    elif how == "legacy loop":
        lines += _ops_loop(xhm, "_symmetry_equiv_pos_as_xyz")
    else:
        lines += f"_space_group_name_Hall '{gemmi.SpaceGroup(xhm).hall}'\n"
    structure, found = _read(tmp_path, _cif(lines, cell, site))
    assert found == []
    assert structure.phases[0].space_group == xhm


@pytest.mark.parametrize("origin", ["1", "2"])
def test_a_symbol_that_names_its_origin_does_not_warn(tmp_path, origin):
    _, _, cell, site = FAMILIES["diamond, F d -3 m"]
    structure, found = _read(tmp_path, _cif(
        f"_space_group_name_H-M_alt 'F d -3 m:{origin}'\n", cell, site))
    assert found == []
    assert structure.phases[0].space_group == f"F d -3 m:{origin}"


@pytest.mark.parametrize("symbol, cell", [
    # one setting only
    ("F m -3 m", (4.05, 4.05, 4.05, 90, 90, 90)),
    # hexagonal against rhombohedral axes: the cell says which, so nothing is assumed
    ("R -3 c", (4.99, 4.99, 17.06, 90, 90, 120)),
    ("R -3 c", (6.37, 6.37, 6.37, 46.1, 46.1, 46.1)),
])
def test_a_symbol_with_nothing_open_does_not_warn(tmp_path, symbol, cell):
    _, found = _read(tmp_path, _cif(f"_space_group_name_H-M_alt '{symbol}'\n",
                                    cell, ("Ca1", "Ca", 0.0, 0.0, 0.0)))
    assert found == []


@pytest.mark.parametrize("tag, lines", [
    ("_space_group_symop.operation_xyz",
     _ops_loop("F d -3 m:1", "_space_group_symop.operation_xyz")),
    ("_space_group.name_Hall",
     f"_space_group.name_Hall '{gemmi.SpaceGroup('F d -3 m:1').hall}'\n"),
])
def test_a_ddlm_spelling_the_reader_does_not_take_is_named(tmp_path, tag, lines):
    """The DDLm spellings are not read, so origin choice 1 is assumed; the
    suggestion names the tag rather than saying the file states none."""
    _, _, cell, site = FAMILIES["diamond, F d -3 m"]
    structure, found = _read(tmp_path, _cif(
        "_space_group_name_H-M_alt 'F d -3 m'\n" + lines, cell, site))
    assert structure.phases[0].space_group == "F d -3 m:1"
    assert len(found) == 1
    assert f"states {tag} only in the DDLm spelling" in found[0].suggestion
    assert "states no _space_group_symop_operation_xyz" not in found[0].suggestion
    assert "'F d -3 m:2'" in found[0].suggestion


@pytest.mark.parametrize("tag", ["_space_group_IT_coordinate_system_code",
                                 "_space_group.IT_coordinate_system_code"])
@pytest.mark.parametrize("family, code", [
    ("diamond, F d -3 m", "1"), ("diamond, F d -3 m", "2"),
    ("I 41/a m d", "2"), ("P n n n", "2abc"), ("P n n n", "1abc")])
def test_a_stated_coordinate_system_code_is_named_not_denied(
        tmp_path, tag, family, code):
    """``_space_group_IT_coordinate_system_code`` states an origin the core
    dictionary says "cannot be used to define the coordinate system", so it is
    not read: the setting is still origin 1 and still reported.  The
    suggestion names the origin the file states there, and how to make it the
    one read, rather than telling the file it states none."""
    symbol, _, cell, site = FAMILIES[family]
    n = code[0]
    structure, found = _read(tmp_path, _cif(
        f"_space_group_name_H-M_alt '{symbol}'\n{tag} {code}\n", cell, site))
    assert structure.phases[0].space_group == f"{symbol}:1"
    assert len(found) == 1
    said = found[0].suggestion
    assert f"states origin choice {n} in {tag}" in said
    assert "states no _space_group_symop_operation_xyz" not in said
    assert f"'{symbol}:{n}'" in said
    if n == "2":
        assert f"If '{symbol}:2' is meant" in said
        assert f"otherwise write '{symbol}:1'" in said
    else:
        assert f"It was read as '{symbol}:1', the origin the file states" in said


@pytest.mark.parametrize("family", FAMILIES)
@pytest.mark.parametrize("origin", ["1", "2"])
def test_an_origin_named_in_the_legacy_tag_beside_a_bare_one_is_read(
        tmp_path, family, origin):
    """gemmi takes the H-M symbol from ``_space_group_name_H-M_alt`` alone where
    both tags are present, so a legacy tag that names the origin was ignored:
    the file read as origin 1 with a warning that it states no origin.  The two
    tags agree on the group and one names the setting, so nothing is assumed."""
    symbol, _, cell, site = FAMILIES[family]
    structure, found = _read(tmp_path, _cif(
        f"_symmetry_space_group_name_H-M '{symbol}:{origin}'\n"
        f"_space_group_name_H-M_alt '{symbol}'\n", cell, site))
    assert structure.phases[0].space_group == f"{symbol}:{origin}"
    assert found == []


@pytest.mark.parametrize("lines", [
    "_space_group_symop_operation_xyz ?\n",
    "_symmetry_equiv_pos_as_xyz ?\n",
    "_space_group_symop_operation_xyz .\n",
    "loop_\n_space_group_symop_operation_xyz\n?\n",
    "_space_group_name_Hall '?'\n",
    "_space_group_symop_operation_xyz ?\n_space_group_name_Hall ?\n",
], ids=["symop item ?", "legacy item ?", "symop item .", "symop loop ?", "quoted Hall ?",
        "both ?"])
def test_a_placeholder_states_no_origin(tmp_path, lines):
    """A template's ``?`` is an entry, not a statement.  gemmi falls back on the
    symbol for it (origin 2), so counting it as stated operators or a stated
    Hall symbol left the file read in origin 2 with nothing said."""
    symbol, _, cell, site = FAMILIES["diamond, F d -3 m"]
    structure, found = _read(tmp_path, _cif(
        f"_space_group_name_H-M_alt '{symbol}'\n" + lines, cell, site))
    assert structure.phases[0].space_group == "F d -3 m:1"
    assert len(found) == 1
    assert found[0].suggestion.startswith(
        "The file states no _space_group_symop_operation_xyz loop and no "
        "_space_group_name_Hall, ")


@pytest.mark.parametrize("lines, said", [
    # the H-M symbol pasted into the Hall item
    ("_space_group_name_Hall 'F d -3 m'\n",
     "states _space_group_name_Hall 'F d -3 m', which names no tabulated setting"),
    # a well-formed Hall symbol of an origin the tables do not hold
    ("_symmetry_space_group_name_Hall 'F 41 2 3 -1d'\n",
     "states _symmetry_space_group_name_Hall 'F 41 2 3 -1d', which names no "
     "tabulated setting"),
    # one operator that cannot be parsed
    (_ops_loop("F d -3 m:2") + "'x,y,oops'\n",
     "lists operators in _space_group_symop_operation_xyz that this reader "
     "cannot use"),
], ids=["H-M symbol as Hall", "untabulated Hall", "unparsable operator"])
def test_an_entry_that_fixes_no_setting_is_named_not_denied(tmp_path, lines, said):
    symbol, _, cell, site = FAMILIES["diamond, F d -3 m"]
    structure, found = _read(tmp_path, _cif(
        f"_space_group_name_H-M_alt '{symbol}'\n" + lines, cell, site))
    assert structure.phases[0].space_group == "F d -3 m:1"
    assert len(found) == 1
    suggestion = found[0].suggestion
    assert suggestion.startswith(f"The file {said}, ")
    assert "'F d -3 m:1' (the one taken) or 'F d -3 m:2'" in suggestion
