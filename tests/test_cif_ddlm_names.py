"""A CIF that spells its items in DDLm is read as the same file in DDL1 (#2324).

gemmi 0.7.5's small-structure builder reads the DDL1 names only, so a file
stating its operator loop, Hall symbol, cell or sites under the core
dictionary's own (dotted) names lost them: origin-1 diamond read as origin 2
with twice the atoms, a dotted cell as a 1 Å cube, dotted sites as "no atom
sites found", all without a word.  ``structure_from_cif`` now reads each item of
``cif._DDLM_NAMES`` under either name, and refuses a file whose two spellings
of one item disagree.  The list is held here to two authorities: the vendored
core dictionary (each row an alias pair), and gemmi's builder measured
black-box (each item it reads has a row).
"""

from __future__ import annotations

import re

import gemmi
import pytest

from rietx.crystallography import cif as cifmod
from rietx.crystallography.cif import structure_from_cif
from tests.cif_dictionary import Dictionaries

pytestmark = pytest.mark.xdist_group("cif-registry")


@pytest.fixture(scope="module")
def dictionaries() -> Dictionaries:
    return Dictionaries()


# --- the list against the dictionary and the builder ------------------------

def test_every_row_is_a_definition_and_its_aliases(dictionaries):
    for ddlm, aliases in cifmod._DDLM_NAMES.items():
        own = dictionaries.lookup(ddlm)
        assert own is not None and own.definition_id.lower() == ddlm.lower(), ddlm
        for alias in aliases:
            found = dictionaries.lookup(alias)
            assert found is not None, alias
            assert found.definition_id.lower() == ddlm.lower(), (alias, ddlm)


#: One block holding every item a small-structure CIF usually states, in DDL1.
_RICH = """data_rich
_cell_length_a 5.1
_cell_length_b 5.2
_cell_length_c 5.3
_cell_angle_alpha 90
_cell_angle_beta 91
_cell_angle_gamma 90
_cell_volume 140.0
_space_group_name_H-M_alt 'P 1 21/c 1'
_space_group_IT_number 14
_space_group_name_Hall '-P 2ybc'
_space_group_crystal_system monoclinic
loop_
_space_group_symop_id
_space_group_symop_operation_xyz
1 x,y,z
2 -x,y+1/2,-z+1/2
3 -x,-y,-z
4 x,-y+1/2,z+1/2
loop_
_atom_type_symbol
_atom_type_oxidation_number
_atom_type_scat_dispersion_real
_atom_type_scat_dispersion_imag
Fe3+ 3 0.1 0.2
O2- -2 0.0 0.0
loop_
_atom_site_label
_atom_site_type_symbol
_atom_site_fract_x
_atom_site_fract_y
_atom_site_fract_z
_atom_site_occupancy
_atom_site_U_iso_or_equiv
_atom_site_adp_type
_atom_site_symmetry_multiplicity
_atom_site_Wyckoff_symbol
_atom_site_calc_flag
_atom_site_disorder_assembly
_atom_site_disorder_group
Fe1 Fe3+ 0.1 0.2 0.3 0.9 0.011 Uani 4 e d A 1
O1 O2- 0.4 0.15 0.35 1.0 0.02 Uiso 4 e d . .
loop_
_atom_site_aniso_label
_atom_site_aniso_U_11
_atom_site_aniso_U_22
_atom_site_aniso_U_33
_atom_site_aniso_U_12
_atom_site_aniso_U_13
_atom_site_aniso_U_23
Fe1 0.010 0.012 0.013 0.0 0.002 0.0
"""

#: The same block in the deprecated symmetry names gemmi also reads.
_RICH_SYMMETRY = (
    _RICH.replace("_space_group_name_H-M_alt", "_symmetry_space_group_name_H-M")
    .replace("_space_group_name_Hall", "_symmetry_space_group_name_Hall")
    .replace("_space_group_IT_number", "_symmetry_Int_Tables_number")
    .replace("_space_group_symop_operation_xyz", "_symmetry_equiv_pos_as_xyz")
    .replace("_space_group_symop_id", "_symmetry_equiv_pos_site_id"))
#: The same block with B in place of U (the builder reads only a U tensor).
_RICH_B = (_RICH.replace("_atom_site_U_iso_or_equiv", "_atom_site_B_iso_or_equiv")
           .replace("0.011 Uani", "0.87 Uani").replace("0.02 Uiso", "1.6 Uiso"))


def _tags(text: str) -> list[str]:
    out: list[str] = []
    for item in gemmi.cif.read_string(text).sole_block():
        if item.pair is not None:
            out.append(item.pair[0])
        elif item.loop is not None:
            out.extend(item.loop.tags)
    return out


def _built(block):
    """What gemmi's builder makes of a block, as comparable values."""
    s = gemmi.make_small_structure_from_block(block)
    c = s.cell
    return ((c.a, c.b, c.c, c.alpha, c.beta, c.gamma), s.spacegroup_hm,
            s.spacegroup_hall, s.spacegroup_number, [str(o) for o in s.symops],
            [(t.label, t.type_symbol, t.fract.x, t.fract.y, t.fract.z, t.occ,
              t.u_iso, t.disorder_group, t.aniso.u11, t.aniso.u13)
             for t in s.sites],
            [(t.symbol, t.dispersion_real, t.dispersion_imag) for t in s.atom_types])


@pytest.mark.parametrize("text", [_RICH, _RICH_SYMMETRY, _RICH_B],
                         ids=["core", "symmetry", "B"])
def test_every_item_the_builder_reads_has_a_row(text, dictionaries):
    """Rename each DDL1 tag to its dictionary name in turn: where gemmi's result
    moves, gemmi reads that tag, and the reader's list must carry it.  A gemmi
    that starts reading a new tag fails here, naming it."""
    reference = _built(gemmi.cif.read_string(text).sole_block())
    missing, read = [], 0
    for tag in _tags(text):
        found = dictionaries.lookup(tag)
        if found is None or found.definition_id.lower() == tag.lower():
            continue
        block = gemmi.cif.read_string(text).sole_block()
        block.find_values(tag).tag = found.definition_id
        if _built(block) == reference:
            continue
        read += 1
        aliases = {ddlm.lower(): [a.lower() for a in names]
                   for ddlm, names in cifmod._DDLM_NAMES.items()}
        if tag.lower() not in aliases.get(found.definition_id.lower(), []):
            missing.append(f"{found.definition_id} <- {tag}")
    assert read >= 15          # the probe reached the builder at all
    assert missing == []


# --- the issue's rows ---------------------------------------------------------

def _diamond(setting: str, sites: str = "C1 C 0 0 0 1 0.003\n",
             cell: str = "_cell_length_{}") -> str:
    lengths = "".join(f"{cell.format(n)} 3.567\n" for n in ("a", "b", "c"))
    angles = "".join(f"{cell.format(n).replace('length', 'angle')} 90\n"
                     for n in ("alpha", "beta", "gamma"))
    return ("data_diamond\n" + lengths + angles
            + "_space_group_name_H-M_alt 'F d -3 m'\n" + setting
            + "loop_\n_atom_site_label\n_atom_site_type_symbol\n"
              "_atom_site_fract_x\n_atom_site_fract_y\n_atom_site_fract_z\n"
              "_atom_site_occupancy\n_atom_site_U_iso_or_equiv\n" + sites)


_ORIGIN_1 = [op.triplet() for op in
             gemmi.find_spacegroup_by_name("F d -3 m:1").operations()]


def _loop(tag: str, ops) -> str:
    return f"loop_\n{tag}\n" + "".join(f"'{o}'\n" for o in ops)


ISSUE_ROWS = {
    "classic loop": _loop("_space_group_symop_operation_xyz", _ORIGIN_1),
    "dotted loop": _loop("_space_group_symop.operation_xyz", _ORIGIN_1),
    "classic Hall": "_space_group_name_Hall 'F 4d 2 3 -1d'\n",
    "dotted Hall": "_space_group.name_Hall 'F 4d 2 3 -1d'\n",
}


def _read(tmp_path, text, **kwargs):
    path = tmp_path / "x.cif"
    path.write_text(text, encoding="utf-8")
    diagnostics: list = []
    return structure_from_cif(path, diagnostics=diagnostics, **kwargs), diagnostics


def _group(structure) -> str:
    return structure.phases[0].space_group


@pytest.mark.parametrize("row", list(ISSUE_ROWS))
def test_origin_one_diamond_reads_in_origin_one_under_either_name(tmp_path, row):
    structure, diagnostics = _read(tmp_path, _diamond(ISSUE_ROWS[row]))
    assert _group(structure) == "F d -3 m:1"
    assert diagnostics == []


def test_a_dotted_identity_loop_is_refused_as_the_classic_one_is(tmp_path):
    """The operator check against the symbol now sees a dotted loop, and names
    the tag the file holds."""
    for tag in ("_space_group_symop_operation_xyz", "_space_group_symop.operation_xyz"):
        with pytest.raises(ValueError, match=rf"the {tag} loop's 1 operations"):
            _read(tmp_path, _diamond(_loop(tag, ["x,y,z"])))


def test_a_dotted_cell_is_read(tmp_path):
    structure, _ = _read(tmp_path, _diamond("", cell="_cell.length_{}"))
    assert structure.phases[0].cell.a.value == pytest.approx(3.567)


def test_a_dotted_symbol_alone_is_read(tmp_path):
    text = _diamond("").replace("_space_group_name_H-M_alt", "_space_group.name_H-M_alt")
    structure, _ = _read(tmp_path, text)
    assert _group(structure).startswith("F d -3 m")


def test_dotted_sites_are_read(tmp_path):
    text = _diamond("").replace("_atom_site_", "_atom_site.")
    structure, _ = _read(tmp_path, text)
    assert [a.label for a in structure.phases[0].atoms] == ["C1"]


def test_a_rich_file_reads_the_same_in_either_dictionary(tmp_path):
    """Every item, cell to aniso tensor and disorder group, spelled in DDLm, gives
    the structure and the diagnostics the DDL1 file gives."""
    dotted = _RICH
    for ddlm, aliases in cifmod._DDLM_NAMES.items():
        dotted = dotted.replace(f"\n{aliases[0]}\n", f"\n{ddlm}\n").replace(
            f"\n{aliases[0]} ", f"\n{ddlm} ")
    assert "_atom_site.disorder_group" in dotted and "_cell.length_a" in dotted
    classic, classic_diagnostics = _read(tmp_path, _RICH, aniso=True)
    ddlm, ddlm_diagnostics = _read(tmp_path, dotted, aniso=True)
    assert ddlm.model_dump() == classic.model_dump()
    assert [d.code for d in ddlm_diagnostics] == [d.code for d in classic_diagnostics]
    assert classic.phases[0].atoms[0].disorder_group == "1"


# --- both spellings in one file -----------------------------------------------

def test_two_spellings_that_disagree_are_refused_naming_both(tmp_path):
    text = _diamond("_space_group_name_Hall 'F 4d 2 3 -1d'\n"
                    "_space_group.name_Hall '-F 4vw 2vw 3'\n")
    with pytest.raises(ValueError, match=r"_space_group\.name_Hall and "
                                         r"_space_group_name_Hall are one item"):
        _read(tmp_path, text)


def test_a_loop_whose_two_spellings_disagree_names_an_operation(tmp_path):
    ops = list(_ORIGIN_1)
    shifted = ops[:2] + ["-x,-y,-z"] + ops[3:]
    text = _diamond(_loop("_space_group_symop_operation_xyz", ops)
                    + _loop("_space_group_symop.operation_xyz", shifted))
    with pytest.raises(ValueError, match=r"'-x,-y,-z' is only under "
                                         r"_space_group_symop\.operation_xyz"):
        _read(tmp_path, text)
    # the whole list beside x,y,z alone
    text = _diamond(_loop("_space_group_symop_operation_xyz", ops)
                    + _loop("_space_group_symop.operation_xyz", ["x,y,z"]))
    with pytest.raises(ValueError, match="is only under _space_group_symop_operation_xyz"):
        _read(tmp_path, text)


@pytest.mark.parametrize("tag", ["_space_group_symop_operation_xyz",
                                 "_symmetry_equiv_pos_as_xyz"])
@pytest.mark.parametrize("respell", [
    lambda ops: ops[::-1],
    lambda ops: [re.sub(r"(-?[xyz])\+([13]/[24])", r"\2+\1", o).replace("+-", "-")
                 .replace("3/4+", "-1/4+") for o in ops],
    lambda ops: [o.upper().replace(",", ", ") for o in ops],
], ids=["another order", "other terms", "case and blanks"])
def test_one_operator_list_written_two_ways_is_one_statement(tmp_path, tag, respell):
    """Operator loops compare as sets of parsed operations."""
    other = respell(list(_ORIGIN_1))
    assert other != _ORIGIN_1
    structure, diagnostics = _read(tmp_path, _diamond(
        _loop(tag, _ORIGIN_1) + _loop("_space_group_symop.operation_xyz", other)))
    assert _group(structure) == "F d -3 m:1"
    assert diagnostics == []


@pytest.mark.parametrize("item, alias", [
    ("name_H-M_alt", "_space_group_name_H-M_alt"),
    ("name_H-M_full", "_symmetry_space_group_name_H-M")])
@pytest.mark.parametrize("one, two, group", [
    ("F d -3 m:2", "F D -3 M:2", "F d -3 m:2"),
    ("Fd-3m:2", "F d -3 m:2", "F d -3 m:2"),
    ("F d -3 m", "F d -3 m:1", "F d -3 m:1"),
    ("F d -3 m", "F d -3 m:2", "F d -3 m:2"),
    ("P 42/m n m", "P4(2)/mnm", "P 42/m n m"),
    ("P 21/c", "P 1 21/c 1", "P 1 21/c 1"),
])
def test_two_symbols_of_one_group_are_one_statement(tmp_path, item, alias, one, two,
                                                    group):
    """H-M symbols compare by the group and the setting they name.  Where one
    leaves the setting out, it is read from the other, whichever name holds it."""
    base = _diamond("").split("_space_group_name")[0]
    sites = "loop_\n_atom_site" + _diamond("").split("loop_\n_atom_site")[1]
    for old, new in ((one, two), (two, one)):
        structure, diagnostics = _read(tmp_path, base + (
            f"{alias} '{old}'\n_space_group.{item} '{new}'\n") + sites)
        assert _group(structure) == group
        assert diagnostics == []


@pytest.mark.parametrize("one, two", [("F d -3 m:1", "F d -3 m:2"),
                                      ("F d -3 m", "F m -3 m"),
                                      ("R -3 m:H", "R -3 m:R")])
def test_two_symbols_of_different_settings_are_refused(tmp_path, one, two):
    text = _diamond(f"_space_group.name_H-M_alt '{two}'\n").replace(
        "_space_group_name_H-M_alt 'F d -3 m'", f"_space_group_name_H-M_alt '{one}'")
    with pytest.raises(ValueError, match=f"'{two}' against '{one}'"):
        _read(tmp_path, text)


@pytest.mark.parametrize("legacy, dotted, read", [
    ("F d -3 m:2", "F d -3 m", "F d -3 m:2"),
    ("F d -3 m", "F d -3 m:2", "F d -3 m:2"),
    ("R -3 m:H", "R -3 m", "R -3 m:H"),
    ("P 1 21/n 1", "not a symbol", "P 1 21/n 1"),
    ("P n m a", "P 21/n 21/m 21/a", "P n m a"),
    ("F d -3 m:2", "F d -3 m:1", None),
    ("P 1 21/c 1", "P 1 21/n 1", None),
])
def test_a_dotted_alt_symbol_does_not_replace_the_older_tags_setting(
        tmp_path, legacy, dotted, read):
    """The older tag is ``name_H-M_full``'s alias, so the two are two items, and
    gemmi reads ``name_H-M_alt`` alone: an origin-2 file read in origin 1."""
    text = (_diamond("").split("_space_group_name")[0]
            + f"_symmetry_space_group_name_H-M '{legacy}'\n"
              f"_space_group.name_H-M_alt '{dotted}'\n"
              "loop_\n_atom_site" + _diamond("").split("loop_\n_atom_site")[1])
    if read is None:
        with pytest.raises(ValueError, match=(
                "_space_group.name_H-M_alt '" + re.escape(dotted)
                + "' and _symmetry_space_group_name_H-M '" + re.escape(legacy))):
            _read(tmp_path, text)
        return
    structure, diagnostics = _read(tmp_path, text)
    assert structure.phases[0].space_group == read
    assert not diagnostics


_ALT, _FULL, _OLD = ("_space_group.name_H-M_alt", "_space_group.name_H-M_full",
                     "_symmetry_space_group_name_H-M")
_ALT1 = "_space_group_name_H-M_alt"


def _two_symbols(tags, symbols, extra: str = "") -> str:
    return (_diamond("").split("_space_group_name")[0]
            + "".join(f"{t} '{s}'\n" for t, s in zip(tags, symbols)) + extra
            + "loop_\n_atom_site" + _diamond("").split("loop_\n_atom_site")[1])


@pytest.mark.parametrize("tags", [
    (_ALT, _OLD), ("_space_group_name_H-M_alt", _OLD),
    (_ALT, "_space_group_name_H-M_alt"), (_FULL, _OLD), (_ALT, _FULL)],
    ids=["dotted alt", "undotted alt", "alt twice", "full twice", "both dotted"])
@pytest.mark.parametrize("symbols", [("F d -3 m:1", "F d -3 m:2"),
                                     ("P n m a", "P b n m"),
                                     ("F d -3 m:1", "F -4 3 m")],
                         ids=["origin", "axes", "group"])
def test_symbols_that_contradict_are_read_where_the_file_settles_them(
        tmp_path, tags, symbols):
    """Ruled 2026-12-24 (#2548): operators or a Hall symbol decide, under either
    spelling, whichever symbol they bear out.  ``F -4 3 m`` is another group than
    ``F d -3 m``, so the symbol handed on has to be the one that agrees."""
    for symbol in symbols:
        sg = gemmi.SpaceGroup(symbol)
        ops = [op.triplet() for op in sg.operations()]
        for extra in (_loop("_space_group_symop_operation_xyz", ops),
                      _loop("_space_group_symop.operation_xyz", ops),
                      f"_space_group_name_Hall '{sg.hall}'\n",
                      f"_space_group.name_Hall '{sg.hall}'\n"):
            structure, diagnostics = _read(tmp_path, _two_symbols(tags, symbols, extra))
            assert _group(structure) == symbol
            assert diagnostics == []


def _operators(symbol: str) -> list[str]:
    return [op.triplet() for op in gemmi.SpaceGroup(symbol).operations()]


def _generators(symbol: str) -> list[str]:
    """The operators of ``symbol`` in order, less those the earlier ones give."""
    kept: list[gemmi.Op] = []
    for op in map(gemmi.Op, _operators(symbol)):
        if op.triplet() not in cifmod._closure(kept):
            kept.append(op.wrap())
    return [op.triplet() for op in kept]


#: One fault each in a list of operators, as a hand-edited file shows it
_FAULTY = {
    "x,y,z left out": lambda ops: ops[1:],
    "x,y,z twice": lambda ops: ops + ops[:1],
    "one twice": lambda ops: ops + ops[-1:],
    "all twice": lambda ops: ops + ops,
    "a blank row": lambda ops: ops + ["?"],
    "the last left out": lambda ops: ops[:-1],
}
_COMPLETED = "CIF_OPERATORS_COMPLETED"
_LOOP_TAGS = ("_symmetry_equiv_pos_as_xyz", "_space_group_symop_operation_xyz",
              "_space_group_symop.operation_xyz")


@pytest.mark.parametrize("fault", [*_FAULTY, "generators"])
@pytest.mark.parametrize("symbols", [
    ("P n m a", "P b n m"), ("F d -3 m:1", "F d -3 m:2"), ("C 1 2/c 1", "I 1 2/a 1"),
    ("P 1 21/c 1", "P 1 21/n 1")], ids=" ".join)
def test_a_faulty_operator_list_still_settles_two_symbols(tmp_path, symbols, fault):
    """Review of PR #2614: such a list was thrown away and the file refused, with
    a message that asked for operators."""
    for order in (symbols, symbols[::-1]):
        for symbol, tag in zip(symbols * 2, _LOOP_TAGS):
            ops = (_generators(symbol) if fault == "generators"
                   else _FAULTY[fault](_operators(symbol)))
            structure, diagnostics = _read(
                tmp_path, _two_symbols((_ALT1, _OLD), order, _loop(tag, ops)))
            assert _group(structure) == symbol
            (note,) = diagnostics
            assert note.code == _COMPLETED and tag in note.message
            other, = set(symbols) - {symbol}
            assert f"{symbol!r} agrees" in note.message
            assert f"{other!r} names another setting of that space group" in note.message


@pytest.mark.parametrize("fault", [*_FAULTY, "generators"])
@pytest.mark.parametrize("symbol, listed", [
    ("P n m a", "P b n m"), ("F d -3 m", "F d -3 m:2"), ("F d -3 m:1", "F d -3 m:2"),
    ("C m 2 m", "C m 2 m")])
def test_a_faulty_operator_list_decides_for_one_symbol_too(tmp_path, symbol, listed, fault):
    """As the whole list does.  The symbol's own setting was read, or for ``C m 2 m``
    less its last operator ``P m 2 m``, and nothing said so."""
    ops = (_generators(listed) if fault == "generators"
           else _FAULTY[fault](_operators(listed)))
    structure, diagnostics = _read(tmp_path, _two_symbols(
        (_ALT1,), (symbol,), _loop(_LOOP_TAGS[0], ops)))
    assert _group(structure) == listed
    clean, notes = _read(tmp_path, _two_symbols(
        (_ALT1,), (symbol,), _loop(_LOOP_TAGS[0], _operators(listed))))
    assert _group(clean) == listed and notes == []
    # every operator is there and the symbol agrees, so the row changes nothing
    agrees = listed.startswith(symbol)
    silent = agrees and ("twice" in fault or "blank" in fault)
    assert [d.code for d in diagnostics] == ([] if silent else [_COMPLETED])
    if not silent:
        said = "agrees" if agrees else "names another setting of that space group"
        assert f"The file's symbol {symbol!r} {said}." in diagnostics[0].message


@pytest.mark.parametrize("ops, said", [
    (lambda ops: ops[1:], "leaves out 1 of the 8 operators of 'P b n m' (x,y,z). The"),
    (lambda ops: ops + ops[:1], "lists all 8 operators of 'P b n m', with 1 row repeated. The"),
    (lambda ops: ops + ["?", "?"],
     "lists all 8 operators of 'P b n m', with 2 rows left blank. The"),
    (lambda ops: [*ops[1:], ops[1], "."], "leaves out 1 of the 8 operators of 'P b n m' "
     "(x,y,z), with 1 row repeated and 1 row left blank. The")])
def test_a_completed_list_is_described_as_the_file_has_it(tmp_path, ops, said):
    """A whole list with a row repeated was called "not the full list"."""
    _, (note,) = _read(tmp_path, _two_symbols(
        (_ALT1,), ("P n m a",), _loop(_LOOP_TAGS[0], ops(_operators("P b n m")))))
    assert f"the {_LOOP_TAGS[0]} loop {said}" in note.message


def _on_cell(text: str, cell) -> str:
    for name, value in zip(("length_a", "length_b", "length_c",
                            "angle_alpha", "angle_beta", "angle_gamma"), cell):
        text = re.sub(rf"(_cell[_.]{name}) \S+", rf"\1 {value}", text)
    return text


_CELL_SAYS = pytest.mark.parametrize("cell, own, listed", [
    ((10, 11, 12, 90, 100, 90), "P 1 21/c 1", "P 1 1 21/b"),
    ((10, 11, 12, 90, 90.05, 90), "P 1 21/c 1", "P 1 1 21/b"),
    ((10, 11, 12, 90, "90.02(1)", 90), "P 21/c", "P 1 1 21/b"),
    ((10, 10, 12, 90, 90, 120), "R -3 m", "R -3 m:R"),
    ((10, 10, 12, 90, 90, 120), "R -3 m:H", "R -3 m:R"),
    ((10, 10, 10, 80, 80, 80), "R -3 m:R", "R -3 m:H")], ids=str)


@_CELL_SAYS
@pytest.mark.parametrize("fault", ["x,y,z left out", "x,y,z twice", "a blank row"])
@pytest.mark.parametrize("dotted", [False, True])
def test_a_faulty_list_does_not_outrank_the_cell(tmp_path, cell, own, listed, fault, dotted):
    """Second review of PR #2614: the setting read had to fit the cell on ``main``,
    and a mended list then gave one the parameter table refuses."""
    text = _on_cell(_two_symbols((_ALT1,), (own,), _loop(
        _LOOP_TAGS[0], _FAULTY[fault](_operators(listed)))), cell)
    if dotted:
        text = text.replace("_cell_", "_cell.")
    structure, diagnostics = _read(tmp_path, text)
    phase = structure.phases[0]
    assert gemmi.SpaceGroup(phase.space_group).number == gemmi.SpaceGroup(listed).number
    assert phase.space_group != listed and diagnostics == []
    assert phase.cell.beta.value == float(str(cell[4]).split("(")[0])


def test_a_whole_list_still_outranks_the_cell(tmp_path):
    text = _two_symbols((_ALT1,), ("P 1 21/c 1",),
                        _loop(_LOOP_TAGS[0], _operators("P 1 1 21/b")))
    structure, _ = _read(tmp_path, _on_cell(text, (10, 11, 12, 90, 100, 90)))
    assert _group(structure) == "P 1 1 21/b"


@_CELL_SAYS
def test_the_cell_is_asked_before_a_faulty_list_settles_two_symbols(
        tmp_path, cell, own, listed):
    if own in ("P 21/c", "R -3 m"):
        return                         # these agree with ``listed``
    for pair in ((own, listed), (listed, own)):
        def text(ops, pair=pair):
            return _on_cell(_two_symbols((_ALT1, _OLD), pair,
                                         _loop(_LOOP_TAGS[0], ops[1:])), cell)

        with pytest.raises(ValueError, match="cannot use .they generate .*cell fits less"):
            _read(tmp_path, text(_operators(listed)))
        structure, _ = _read(tmp_path, text(_operators(own)))
        assert _group(structure) == own


def test_a_symbol_the_listed_rows_cannot_belong_to_is_ruled_out(tmp_path):
    """Seven of ``P n m a``'s eight operators are no list of ``P 1``, whose one row
    could hold one mistake.  Two rows could be ``P -1``'s, or ``P 1``'s and a slip."""
    for pair in (("P n m a", "P 1"), ("P 1", "P n m a")):
        structure, (note,) = _read(tmp_path, _two_symbols(
            (_ALT1, _OLD), pair, _loop(_LOOP_TAGS[0], _operators("P n m a")[:-1])))
        assert _group(structure) == "P n m a"
        assert "'P 1' names another space group" in note.message


def test_gemmi_alone_finds_no_group_or_the_wrong_one_in_a_faulty_list():
    """What ``_complete_operators`` is there for.  A gemmi that answers better
    makes it unneeded, and this says so."""
    def found(ops):
        return gemmi.find_spacegroup_by_ops(gemmi.GroupOps([gemmi.Op(o) for o in ops]))

    whole = _operators("C m 2 m")
    assert found(whole).hm == "C m 2 m"
    assert found(whole[1:]) is None and found(whole + whole[:1]) is None
    assert found([op for op in whole if op != "x+1/2,y+1/2,z"]).hm == "P m 2 m"


def test_a_centring_translation_left_out_is_put_back(tmp_path):
    """gemmi reads the primitive group from what is left."""
    ops = _operators("C m 2 m")
    ops.remove("x+1/2,y+1/2,z")
    structure, _ = _read(tmp_path, _two_symbols(
        (_ALT1,), ("C m 2 m",), _loop(_LOOP_TAGS[0], ops)))
    assert _group(structure) == "C m 2 m"


@pytest.mark.parametrize("symbols, ops, why", [
    # under half of P m m m's list, or P 2 2 2's generators
    (("P 2 2 2", "P m m m"), ["x,y,z", "-x,-y,z", "-x,y,-z"],
     "they could be a faulty list of 'P 2 2 2' or of 'P m m m'"),
    # half of P n m a's list, which is P 21 21 21 on another origin
    (("P n m a", "P 21 21 21"), ["x,y,z", "-x+1/2,-y,z+1/2", "-x,y+1/2,-z"],
     "they generate no tabulated setting"),
    # P 2 2 2's list with one sign lost, or P m m m's generators
    (("P 2 2 2", "P m m m"), ["x,y,z", "-x,-y,z", "-x,y,-z", "x,y,-z"],
     "they could be a faulty list of 'P m m m' or of 'P 2 2 2'"),
    # P 1 2/m 1's list with two rows blank, or P -1's
    (("P -1", "P 1 2/m 1"), ["x,y,z", "-x,-y,-z", "?", "?"],
     "they could be a faulty list of 'P -1' or of 'P 1 2/m 1'"),
    # P -1's second line overwritten, or P 1's line twice
    (("P -1", "P 1"), ["x,y,z", "x,y,z"], "x,y,z is the only one"),
    # generators of neither
    (("P n m a", "P b n m"), ["-x,-y,-z", "y,x,z"], "they generate no tabulated setting"),
    (("P n m a", "P b n m"), _operators("P 1 21/c 1")[1:],
     "they generate 'P 1 21/c 1', which no symbol in the file names"),
    (("P n m a", "P b n m"), ["x,y,z", "x,x,z"], "'x,x,z' is not a symmetry operator"),
    (("P n m a", "P b n m"), ["x,y,z", "x+y,y,z"], "they generate no tabulated setting"),
    (("P n m a", "P b n m"), ["x,y,z", "nonsense"], "'nonsense' is not a symmetry operator"),
])
@pytest.mark.parametrize("tags", [(_ALT1, _OLD), (_ALT, _FULL)])
def test_an_operator_list_that_leaves_the_group_open_is_refused_for_that(
        tmp_path, tags, symbols, ops, why):
    """The refusal says the list is there and why it is unusable, never that it is
    missing."""
    for pair in (symbols, symbols[::-1]):
        with pytest.raises(ValueError, match="name different space groups") as refusal:
            _read(tmp_path, _two_symbols(tags, pair, _loop(_LOOP_TAGS[0], ops)))
        assert (f"it lists operators in {_LOOP_TAGS[0]} that this reader cannot use "
                f"({why})") in str(refusal.value)
        assert "would)" not in str(refusal.value)


@pytest.mark.parametrize("true, other", [
    ("P n m a", "P 21 21 21"), ("P 21 21 21", "P n m a"), ("P 2 2 2", "P m m m"),
    ("P n m a", "P b n m"), ("C 1 2/c 1", "P 1 2/c 1"), ("P 1 2/c 1", "C 1 2/c 1"),
    ("P 4/m", "P 4/m m m"), ("R -3 c:H", "R 3 c:H")])
def test_one_fault_never_completes_a_list_to_another_group(true, other):
    """Each list of ``true``'s operators cut short, or with one sign, translation or
    axis mistyped in one row, or one row copied over the next."""
    ops = _operators(true)
    faulty = [ops[:k] for k in range(1, len(ops))]
    for k, op in enumerate(ops):
        first, rest = op.split(",", 1)
        wrong = [("-" + first).replace("--", "") + "," + rest, first + "+1/2," + rest,
                 re.sub("[+-]1/2", "", op, count=1), ops[k - 1]]
        faulty += [[*ops[:k], one, *ops[k + 1:]] for one in wrong if one != op]
    for listed in faulty:
        block = gemmi.cif.read_string(_two_symbols(
            (_ALT1, _OLD), (true, other), _loop(_LOOP_TAGS[0], listed))).sole_block()
        notes: list = []
        cifmod._complete_operators("x.cif", block, notes)
        if notes:
            assert cifmod._settled_setting(block).xhm() == true, listed


def test_an_operator_list_of_another_group_leaves_one_symbol_as_it_reads(tmp_path):
    """Issue #913 declined to refuse a list that is no group."""
    structure, diagnostics = _read(tmp_path, _two_symbols(
        (_ALT1,), ("P n m a",), _loop(_LOOP_TAGS[0], _operators("P 1 21/c 1")[1:])))
    assert _group(structure) == "P n m a" and diagnostics == []


@pytest.mark.parametrize("tags", [
    ["_Symmetry_Equiv_Pos_As_Xyz"], ["_Space_Group_Symop.Operation_XYZ"],
    list(_LOOP_TAGS[:2]), list(_LOOP_TAGS[1:]), list(_LOOP_TAGS)], ids=" ".join)
def test_a_faulty_list_is_completed_under_any_case_and_every_tag(tmp_path, tags):
    loop = "\n".join(["loop_", *tags, *(" ".join([f"'{op}'"] * len(tags))
                                       for op in _operators("P b n m")[1:]), ""])
    structure, (note,) = _read(tmp_path, _two_symbols((_ALT1,), ("P n m a",), loop))
    assert _group(structure) == "P b n m"
    assert any(tag in note.message for tag in tags)


def test_a_completed_list_keeps_the_loops_other_columns(tmp_path):
    ops = _operators("P b n m")[1:]
    loop = ("loop_\n_symmetry_equiv_pos_site_id\n_symmetry_equiv_pos_as_xyz\n"
            + "".join(f"{k} '{op}'\n" for k, op in enumerate(ops, 2)))
    structure, (note,) = _read(tmp_path, _two_symbols((_ALT1,), ("P n m a",), loop))
    assert _group(structure) == "P b n m"
    assert "leaves out 1 of the 8 operators of 'P b n m' (x,y,z)" in note.message


@pytest.mark.parametrize("extra", [
    "", "_space_group_name_Hall 'nonsense'\n",
    _loop("_space_group_symop_operation_xyz", ["nonsense"]),
], ids=["nothing", "a Hall symbol of no group", "operators that do not parse"])
@pytest.mark.parametrize("tags", [(_ALT, _OLD), (_ALT, _ALT1), (_FULL, _OLD),
                                  (_ALT, _FULL), (_ALT1, _OLD), (_ALT1, _FULL)])
def test_symbols_that_contradict_are_refused_where_nothing_settles_them(
        tmp_path, tags, extra):
    with pytest.raises(ValueError, match="delete the (one|symbol) that is wrong") as refusal:
        _read(tmp_path, _two_symbols(tags, ("P n m a", "P b n m"), extra))
    assert "'P n m a'" in str(refusal.value) and "'P b n m'" in str(refusal.value)


#: ``alt`` and the older item, in each spelling of the two tags
_EVERY_SPELLING = [(a, f) for a in (_ALT1, _ALT) for f in (_OLD, _FULL)]


@pytest.mark.parametrize("tags", _EVERY_SPELLING)
@pytest.mark.parametrize("alt, full", [
    ("F d -3 m:1", "F d -3 m:2"), ("P n m a", "P b n m"), ("R -3 m:H", "R -3 m:R"),
    ("P n m a", "P n a 21"), ("P n n n:1", "F d -3 m"), ("P 21/c", "P 21/n"),
    ("P 1", "P n m a")])
def test_one_refusal_however_the_tags_are_spelled(tmp_path, tags, alt, full):
    """Issue #2548, ruled 2026-12-24.  A space-group number does not settle it,
    whichever symbol it agrees with: only operators or a Hall symbol do."""
    numbers = [gemmi.find_spacegroup_by_name(s).number for s in (alt, full)]
    for extra in ("", *(f"_space_group_IT_number {n}\n" for n in numbers)):
        for one, two in ((alt, full), (full, alt)):
            with pytest.raises(ValueError) as refusal:
                _read(tmp_path, _two_symbols(tags, (one, two), extra))
            assert str(refusal.value) == (
                f"{tmp_path / 'x.cif'}: {tags[0]} '{one}' and {tags[1]} '{two}' name "
                f"different space groups or settings, and nothing in the file settles "
                f"which is right (its symmetry operators or a Hall symbol would), so "
                f"it is not read; delete the one that is wrong, or correct it")


@pytest.mark.parametrize("tags", _EVERY_SPELLING)
@pytest.mark.parametrize("one, two, group", [
    ("P n m a", "pnma", "P n m a"),
    ("P n m a", "P 21/n 21/m 21/a", "P n m a"),
    ("C m c e", "C m c a", "C m c a"),
    ("C c c e:2", "C c c a:2", "C c c a:2"),
    ("C c c b:1", "C c c a:1", None),
    ("C m m e", "C m m b", "C m m b"),
    ("Cmme", "C m m b", "C m m b"),
    ("C 2/m 2/m 2/e", "C m m b", "C m m b"),
    ("A e m m", "A c m m", "A c m m"),
    ("C c c e:2", "C c c b:2", "C c c b:2"),
    ("C c c e", "C c c b:2", "C c c b:2"),
    ("P 21/c", "P 1 21/c 1", "P 1 21/c 1"),
    ("P 21/m", "P 1 1 21/m", "P 1 1 21/m"),
    ("C2", "C 1 1 2", "C 1 1 2"),
    ("C21", "C 1 1 21", "C 1 1 21"),
    ("B2", "B 1 2 1", "B 1 2 1"),
    ("P 3 2", "P 3 2 1", "P 3 2 1"),
    ("R 3 :H", "R 3:H", "R 3:H"),
    ("F d -3 m", "F d -3 m:1", "F d -3 m:1"),
    ("F d -3 m", "F d -3 m:2", "F d -3 m:2"),
    ("C c c e", "C c c a:2", "C c c a:2"),
    ("P n m a", "no table holds this", "P n m a"),
])
def test_symbols_that_agree_are_never_refused(tmp_path, tags, one, two, group):
    """Two spellings of one setting agree, and a symbol that leaves the setting
    open is answered by one that names it, whichever tag holds which."""
    for pair in ((one, two), (two, one)):
        text = _two_symbols(tags, pair)
        if one == "P 3 2":             # gemmi alone reads it as P 32
            text = text.replace("_cell_angle_gamma 90", "_cell_angle_gamma 120")
        structure, diagnostics = _read(tmp_path, text)
        assert _group(structure) == (group or pair[0])
        assert diagnostics == []


def test_no_spelling_of_a_tabulated_symbol_contradicts_it():
    """The refusal rests on what a symbol means, so each way of writing one of
    gemmi's settings has to share a setting with the symbol itself."""
    settings = cifmod._hm_settings
    for sg in gemmi.spacegroup_table():
        symbol = sg.xhm()
        for spelling in (sg.hm, symbol.replace(":", " :"), symbol.replace(" ", ""),
                         symbol.lower(), symbol.replace(" ", "_"),
                         " ".join(p for p in sg.hm.split() if p != "1")):
            named = settings(gemmi.cif.quote(spelling))
            assert not named or named & settings(gemmi.cif.quote(symbol)), (
                symbol, spelling)


def test_a_bare_symbol_two_tags_repeat_keeps_its_open_origin(tmp_path):
    """Neither tag says which origin, so origin 1 is read and said (WP-2006)."""
    structure, diagnostics = _read(
        tmp_path, _two_symbols((_ALT1, _OLD), ("F d -3 m", "Fd-3m")))
    assert _group(structure) == "F d -3 m:1"
    assert [d.code for d in diagnostics] == ["SPACE_GROUP_SETTING_ASSUMED"]


@pytest.mark.parametrize("angles, alt, legacy, read", [
    ((90, 90, 120), "R -3 m", "R -3 m:R", "R -3 m:H"),
    ((90, 100, 90), "P 21/m", "P 1 1 21/m", "P 1 21/m 1")])
def test_a_bare_undotted_symbol_the_cell_answers_stays_as_it_read(
        tmp_path, angles, alt, legacy, read):
    """Such a file opened and fitted before #2548, on the axes its cell states."""
    text = _two_symbols((_ALT1, _OLD), (alt, legacy))
    for name, angle in zip(("alpha", "beta", "gamma"), angles):
        text = text.replace(f"_cell_angle_{name} 90", f"_cell_angle_{name} {angle}")
    assert _group(_read(tmp_path, text)[0]) == read


@pytest.mark.parametrize("tags", _EVERY_SPELLING)
@pytest.mark.parametrize("alt, legacy, read", [
    ("P 21/m", "P 1 1 21/m", "P 1 21/m 1"), ("P 21/c", "P 21/c 1 1", "P 1 21/c 1"),
    ("C 2/c", "C 1 1 2/c", "C 1 2/c 1"), ("P 21/n", "P 1 1 21/n", "P 1 21/n 1")])
@pytest.mark.parametrize("beta", ["90.002", "90.05(1)", "90.08", "100"])
def test_the_one_angle_off_90_says_which_axis_is_unique(tmp_path, tags, alt, legacy, read, beta):
    """The older symbol fixes β, so reading it put a stated 90.05° back to 90°."""
    text = _two_symbols(tags, (alt, legacy)).replace("_cell_angle_beta 90",
                                                    f"_cell_angle_beta {beta}")
    structure, diagnostics = _read(tmp_path, text)
    assert _group(structure) == read and diagnostics == []
    assert structure.phases[0].cell.beta.value == float(beta.split("(")[0])


def test_two_angles_off_90_say_nothing_of_the_unique_axis(tmp_path):
    text = _two_symbols((_ALT1, _OLD), ("P 21/m", "P 1 1 21/m"))
    for name in ("beta", "gamma"):
        text = text.replace(f"_cell_angle_{name} 90", f"_cell_angle_{name} 90.05")
    assert _group(_read(tmp_path, text)[0]) == "P 1 1 21/m"


@pytest.mark.parametrize("tags", _EVERY_SPELLING)
def test_the_origin_letter_of_icsd_names_the_origin(tmp_path, tags):
    """``S`` is origin 1 and ``Z`` origin 2, and gemmi knows neither."""
    for letter, origin in (("S", 1), ("Z", 2)):
        for symbol in (f"F d -3 m {letter}", f"Fd-3m{letter}"):
            for other in ("F d -3 m", f"F d -3 m:{origin}", symbol):
                for pair in ((symbol, other), (other, symbol)):
                    structure, diagnostics = _read(tmp_path, _two_symbols(tags, pair))
                    assert _group(structure) == f"F d -3 m:{origin}" and diagnostics == []
            for pair in ((symbol, f"F d -3 m:{3 - origin}"),
                         (f"F d -3 m:{3 - origin}", symbol)):
                with pytest.raises(ValueError, match="nothing in the file settles"):
                    _read(tmp_path, _two_symbols(tags, pair))


@pytest.mark.parametrize("letter", "SZ")
@pytest.mark.parametrize("other", ["F d -3 m:1", "F d -3 m:2", "F d -3 m"])
def test_a_refusal_quotes_the_origin_letter_the_file_has(tmp_path, letter, other):
    for pair in ((f"F d -3 m {letter}", other), (other, f"F d -3 m {letter}")):
        with pytest.raises(ValueError, match="a different group") as refusal:
            _read(tmp_path, _two_symbols((_ALT1, _OLD), pair, _loop(
                _LOOP_TAGS[0], _operators("F -4 3 m"))))
        assert any(f"the H-M symbol {symbol!r} names" in str(refusal.value)
                   for symbol in pair)


def test_an_origin_letter_is_read_only_after_a_symbol_with_two_origins():
    for symbol in ("P 21/m S", "R -3 m Z", "P n m a Z", "S", "", "F d -3 m:2"):
        assert cifmod._plain_origin(symbol) == symbol


def test_an_operator_list_under_its_own_label_is_kept(tmp_path):
    """A bracketed label names the loop beside it, here one no table holds."""
    label, ops = "P 1 [doubled along a]", ["x,y,z", "x+1/2,y,z"]
    structure, _ = _read(tmp_path, _two_symbols(
        (_ALT1, _OLD), (label, "P 1"), _loop("_space_group_symop_operation_xyz", ops)))
    assert _group(structure) == label
    assert structure.phases[0].symmetry_operations == ops


def test_a_magnetic_files_ordinary_symbols_are_not_compared(tmp_path):
    """That path is not this rule's: its operators are the magnetic ones."""
    text = _magnetic(tmp_path)
    alone, _ = _read(tmp_path, text.replace(
        "_cell_length_a", f"{_ALT1} 'I m a 2'\n_cell_length_a", 1))
    both, _ = _read(tmp_path, text.replace(
        "_cell_length_a", f"{_ALT1} 'I m a 2'\n{_OLD} 'I b m 2'\n_cell_length_a", 1))
    assert _group(alone) == _group(both)


def test_a_quoted_placeholder_beside_a_value_is_not_a_second_value(tmp_path):
    structure, _ = _read(tmp_path, _diamond("").replace(
        "loop_", "_space_group.name_Hall '?'\n_cell.length_a '?'\nloop_", 1))
    assert structure.phases[0].cell.a.value == pytest.approx(3.567)


@pytest.mark.parametrize("short, full", [
    ("P n m a", "P 21/n 21/m 21/a"), ("P 42/m n m", "P 42/m 21/n 2/m"),
    ("R -3 c", "R -3 2/c"), ("P 63/m m c", "P 63/m 2/m 2/c"),
    ("P m -3 m", "P 4/m -3 2/m"), ("I a -3 d", "I 41/a -3 2/d"),
    ("I m m m", "I 2/m 2/m 2/m (body centred)")])
def test_a_short_symbol_beside_the_full_one_is_one_statement(tmp_path, short, full):
    """``name_H-M_full`` is defined to hold the full symbol, and the older tag that
    is its alias mostly holds the short one.  Main reads these files."""
    text = (_diamond("").split("_space_group_name")[0]
            + f"_symmetry_space_group_name_H-M '{short}'\n"
              f"_space_group.name_H-M_full '{full}'\n"
              "loop_\n_atom_site" + _diamond("").split("loop_\n_atom_site")[1])
    structure, _ = _read(tmp_path, text)
    assert structure.phases[0].space_group.split(":")[0] == short
    if short == "P n m a":
        with pytest.raises(ValueError, match="gives them different values"):
            _read(tmp_path, text.replace("'P n m a'", "'P b c a'"))


@pytest.mark.parametrize("alt, legacy, group, codes", [
    ("R -3 2/m", "R -3 m", "R -3 m:R", []),
    ("P 2/n 2/n 2/n", "P n n n", "P n n n:1", ["SPACE_GROUP_SETTING_ASSUMED"]),
    ("C 1 21/c 1", "C 1 2/c 1", "C 1 2/c 1", []),
])
def test_a_full_symbol_gemmi_lacks_gives_way_to_the_short_one(
        tmp_path, alt, legacy, group, codes):
    """As main reads each: the short symbol's setting, and its open origin said."""
    a, angles = 5.0, {"R": (55,) * 3, "P": (90,) * 3, "C": (90, 100, 90)}[alt[0]]
    lengths = (a,) * 3 if alt[0] == "R" else (5.0, 6.0, 7.0)
    text = ("data_x\n" + "".join(f"_cell_length_{n} {v}\n" for n, v in zip("abc", lengths))
            + "".join(f"_cell_angle_{n} {v}\n"
                      for n, v in zip(("alpha", "beta", "gamma"), angles))
            + f"_space_group.name_H-M_alt '{alt}'\n"
              f"_symmetry_space_group_name_H-M '{legacy}'\n"
              "loop_\n_atom_site" + _diamond("").split("loop_\n_atom_site")[1])
    structure, diagnostics = _read(tmp_path, text)
    assert structure.phases[0].space_group == group
    assert [d.code for d in diagnostics] == codes


def test_an_exponent_no_decimal_holds_is_refused_as_a_value_error(tmp_path):
    with pytest.raises(ValueError, match="_cell"):
        _read(tmp_path, _diamond("").replace(
            "_cell_length_a 3.567",
            "_cell_length_a 1e1000001(3)\n_cell.length_a 1.0e1000001(3)"))


def test_atom_types_that_differ_do_not_refuse_a_file(tmp_path):
    """Nothing in the reader takes a number from the atom type loop."""
    loops = ("loop_\n_atom_type_symbol\n_atom_type_oxidation_number\nC0+ 0\n"
             "loop_\n_atom_type.symbol\n_atom_type.oxidation_number\nSi0+ 0\nC0+ 0\n")
    structure, _ = _read(tmp_path, _diamond("").replace("loop_", loops + "loop_", 1))
    assert structure.phases[0].cell.a.value == pytest.approx(3.567)


def test_a_refusal_quotes_the_tag_that_holds_the_value(tmp_path):
    """The symbol read is the older tag's, so the refusal names that tag."""
    text = _diamond(_loop("_space_group_symop_operation_xyz", ["x,y,z"])).replace(
        "_space_group_name_H-M_alt 'F d -3 m'",
        "_symmetry_space_group_name_H-M 'F d -3 m:2'\n_space_group.name_H-M_alt 'F d -3 m'")
    with pytest.raises(ValueError) as said:
        _read(tmp_path, text)
    assert "'F d -3 m:2'" in str(said.value)
    assert "_space_group.name_H-M_alt 'F d -3 m:2'" not in str(said.value)


def test_a_repeated_label_is_refused_under_the_files_aniso_tag(tmp_path):
    text = _diamond("", "C1 C 0 0 0 1 0.003\nC1 C 0.5 0 0 1 0.003\n") + (
        "loop_\n_atom_site_aniso.label\n_atom_site_aniso.U_11\nC1 0.003\n")
    with pytest.raises(ValueError, match=r"_atom_site_aniso\.label names"):
        _read(tmp_path, text)


def _magnetic(tmp_path) -> str:
    """A magCIF whose operators say ``I b m 2`` and whose parent symbol ``I m a 2``."""
    from tests.test_magcif import _magcif, _moment_loop

    return _magcif(
        tmp_path, "ima2", parent="I m a 2", it=46, bns="46.245", symbol="I m' a' 2",
        cell=(5.0, 15.0, 5.5, 90.0, 90.0, 90.0),
        operations=("x,y,z,+1", "-x,-y,z,+1", "x,-y+1/2,z,-1", "-x,y+1/2,z,-1"),
        centerings=("x,y,z,+1", "x+1/2,y+1/2,z+1/2,+1"), sites=("Fe1 Fe3+ 0 0 0 1",),
        moment_loop=_moment_loop([("Fe1", "0.0", "0.0", "2.0", "0,0,mz")])
    ).read_text(encoding="utf-8")


@pytest.mark.parametrize("tag", ["_space_group.name_H-M_alt", "_space_group.name_H-M_full"])
def test_a_dotted_symbol_does_not_take_the_magnetic_operators_place(tmp_path, tag):
    """A magCIF's nuclear group comes from its magnetic operators."""
    text = _magnetic(tmp_path)
    alone, said = _read(tmp_path, text)
    both, said_too = _read(tmp_path, text.replace(
        "_cell_length_a", f"{tag} 'I m a 2'\n_cell_length_a", 1))
    assert alone.phases[0].space_group == both.phases[0].space_group == "I b m 2"
    assert [d.code for d in said] == [d.code for d in said_too]


def test_a_placeholder_operator_beside_a_loop_is_not_a_second_list(tmp_path):
    """A template's lone ``?`` states no operator, whichever name holds it."""
    for null, loop in (("_space_group_symop_operation_xyz", "_space_group_symop.operation_xyz"),
                       ("_space_group_symop.operation_xyz", "_symmetry_equiv_pos_as_xyz")):
        structure, diagnostics = _read(tmp_path, _diamond(
            f"{null} ?\n" + _loop(loop, _ORIGIN_1)))
        assert _group(structure) == "F d -3 m:1"
        assert diagnostics == []


@pytest.mark.parametrize("name_first", [True, False])
def test_the_number_that_says_more_is_read(tmp_path, name_first):
    """``3.567`` beside ``3.5670(20)`` is one number, and the uncertainty is read
    whichever name holds it; so is ``3.567(2)`` beside ``3.5670(20)``."""
    for pair in (("3.567", "3.5670(20)"), ("3.567(2)", "3.5670(20)")):
        old, new = pair if name_first else pair[::-1]
        structure, _ = _read(tmp_path, _diamond("").replace(
            "_cell_length_a 3.567", f"_cell_length_a {old}\n_cell.length_a {new}"))
        assert structure.phases[0].cell.a.value == pytest.approx(3.567)


def test_a_species_typed_two_ways_is_one_statement(tmp_path):
    text = (_diamond("").split("loop_")[0].replace("F d -3 m", "P 1")
            + "loop_\n_atom_site_label\n_atom_site_type_symbol\n"
              "_atom_site.type_symbol\n_atom_site_fract_x\n_atom_site_fract_y\n"
              "_atom_site_fract_z\nFe1 Fe3+ {} 0 0 0\n")
    structure, _ = _read(tmp_path, text.format("Fe+3"))
    assert structure.phases[0].atoms[0].species == "Fe3+"
    with pytest.raises(ValueError, match=r"Fe2\+ against Fe3\+"):
        _read(tmp_path, text.format("Fe2+"))


@pytest.mark.parametrize("order", [(0, 1), (1, 0)], ids=["same order", "another order"])
def test_a_category_split_over_two_loops_is_joined_by_its_key(tmp_path, order):
    """One loop of sites under each name: the columns are matched by label.  A
    column of the second loop was dropped, so the occupancy read as 1."""
    rows = ["Ca1 0.25", "O1 0.5"]
    text = (_diamond("").split("loop_")[0].replace("F d -3 m", "P 1")
            + "loop_\n_atom_site_label\n_atom_site_type_symbol\n_atom_site_fract_x\n"
              "_atom_site_fract_y\n_atom_site_fract_z\nCa1 Ca 0 0 0\nO1 O 0.5 0.5 0.5\n"
              "loop_\n_atom_site.label\n_atom_site.occupancy\n"
            + "".join(rows[k] + "\n" for k in order))
    structure, _ = _read(tmp_path, text)
    assert [(a.label, a.occ.value) for a in structure.phases[0].atoms] == [
        ("Ca1", 0.25), ("O1", 0.5)]
    with pytest.raises(ValueError, match="_atom_site.label and _atom_site_label"):
        _read(tmp_path, text.replace("O1 0.5\n", "O2 0.5\n"))


def test_two_spellings_that_agree_read_as_one(tmp_path):
    text = _diamond("_space_group_name_Hall 'F 4d 2 3 -1d'\n"
                    "_space_group.name_Hall 'F 4d 2  3 -1d'\n"
                    "_cell.length_a 3.5670\n")
    structure, diagnostics = _read(tmp_path, text)
    assert _group(structure) == "F d -3 m:1"
    assert diagnostics == []


@pytest.mark.parametrize("null", ["?", "."])
@pytest.mark.parametrize("classic, dotted", [("'F 4d 2 3 -1d'", None),
                                             (None, "'F 4d 2 3 -1d'")])
def test_a_null_beside_a_value_is_not_a_second_value(tmp_path, null, classic, dotted):
    """``?`` and ``.`` state nothing, so a file that writes one name as a null and
    the other as a value states the item once, whichever name holds the value."""
    text = _diamond(f"_space_group_name_Hall {classic or null}\n"
                    f"_space_group.name_Hall {dotted or null}\n")
    structure, diagnostics = _read(tmp_path, text)
    assert _group(structure) == "F d -3 m:1"
    assert diagnostics == []


def test_a_null_under_one_name_is_filled_row_by_row(tmp_path):
    """A loop holding both spellings of one column, each null where the other has
    the value, reads every row."""
    sites = ("Ca1 Ca 0 0 0 ? 0.5\nCa2 Ca 0.5 0.5 0.5 0.25 .\n")
    text = (_diamond("").split("loop_")[0].replace("F d -3 m", "P 1")
            + "loop_\n_atom_site_label\n_atom_site_type_symbol\n"
              "_atom_site_fract_x\n_atom_site_fract_y\n_atom_site_fract_z\n"
              "_atom_site_occupancy\n_atom_site.occupancy\n" + sites)
    structure, _ = _read(tmp_path, text)
    assert [a.occ.value for a in structure.phases[0].atoms] == [0.5, 0.25]


@pytest.mark.parametrize("item", ["name_H-M_alt", "name_H-M_full", "name_Hall",
                                  "IT_number"])
def test_a_null_dotted_symmetry_item_does_not_hide_the_symbol(tmp_path, item):
    """A null symbol renamed to the DDL1 name would stand in front of the one the
    file states: diamond moved to the other origin without a word."""
    text = _diamond("").replace("_space_group_name_H-M_alt",
                                "_symmetry_space_group_name_H-M")
    (tmp_path / "bare").mkdir()
    alone, _ = _read(tmp_path / "bare", text)
    beside, _ = _read(tmp_path, text.replace(
        "loop_\n_atom_site", f"_space_group.{item} ?\nloop_\n_atom_site", 1))
    assert _group(beside) == _group(alone)


def test_one_value_with_its_uncertainty_under_one_name_only(tmp_path):
    """DDLm gives the uncertainty an item of its own, so ``3.567`` with
    ``_cell.length_a_su`` is DDL1's ``3.567(2)``, the same number."""
    text = _diamond("").replace("_cell_length_a 3.567", "_cell_length_a 3.567(2)\n"
                                "_cell.length_a 3.567\n_cell.length_a_su 0.002")
    structure, _ = _read(tmp_path, text)
    assert structure.phases[0].cell.a.value == pytest.approx(3.567)
    for other in ("3.568", "3.567(3)"):
        with pytest.raises(ValueError, match=r"_cell\.length_a and _cell_length_a"):
            _read(tmp_path, text.replace("_cell.length_a 3.567", f"_cell.length_a {other}"))


def test_a_null_in_a_dotted_cell_is_refused_under_the_files_own_tag(tmp_path):
    """Symmetry leaves ``a`` free in P -1, and gives it in F d -3 m, where it is
    filled (WP-1933); either way the message names the tag the file holds."""
    text = _diamond("", cell="_cell.length_{}").replace(
        "_cell.length_a 3.567", "_cell.length_a ?")
    with pytest.raises(ValueError, match=r"states no _cell\.length_a \(written '\?'\)"):
        _read(tmp_path, text.replace("F d -3 m", "P -1"))
    structure, diagnostics = _read(tmp_path, text)
    assert structure.phases[0].cell.a.value == pytest.approx(3.567)
    filled = [d.message for d in diagnostics if d.code == "CIF_CELL_FILLED_FROM_SYMMETRY"]
    assert len(filled) == 1 and "_cell.length_a (written '?')" in filled[0]


def test_an_unusable_dotted_symmetry_item_is_named_as_the_file_spells_it(tmp_path):
    _, diagnostics = _read(tmp_path, _diamond("_space_group.name_Hall 'F d -3 m'\n"))
    assert ["SPACE_GROUP_SETTING_ASSUMED"] == [d.code for d in diagnostics]
    assert "states _space_group.name_Hall 'F d -3 m', which" in diagnostics[0].suggestion


def test_a_refusal_names_the_files_tag_beside_a_renamed_label(tmp_path):
    """A label that is no path segment is renamed in the block (WP-2140), and
    a refusal further on still names the dotted tag the file holds."""
    text = _diamond("", sites="C(1) C 0 ? 0 1 0.003\n").replace(
        "_atom_site_", "_atom_site.")
    with pytest.raises(ValueError, match=r"_atom_site\.fract_y.* is '\?'"):
        _read(tmp_path, text)
