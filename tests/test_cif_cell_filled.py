"""A CIF that leaves out a cell item its space group gives (WP-1933).

gemmi keeps its default cell, 1, 1, 1, 90, 90, 90, for a block that states fewer
than six items, so rutile without its b read as a cube of 1 Å with no
diagnostic.  The maintainer ruled "Fill it in" (2026-12-22, docs/rulings.md):
the reader supplies an item the space group ties or fixes and says so, and
refuses every other missing item by name.  The refusals that need no space
group are in ``test_cif_syntax_faults.py``.
"""

from __future__ import annotations

import gemmi
import pytest

from rietx.crystallography.cif import structure_from_cif
from rietx.crystallography.symmetry import cell_constraints
from rietx.params.vector import ParameterTable
from rietx.schemas.instrument import Instrument

CODE = "CIF_CELL_FILLED_FROM_SYMMETRY"
NAMES = ("a", "b", "c", "alpha", "beta", "gamma")
TAGS = {n: f"_cell_{'length' if n in 'abc' else 'angle'}_{n}" for n in NAMES}

RUTILE = (4.594, 4.594, 2.959, 90, 90, 90)
HEXAGONAL = (2.51, 2.51, 4.07, 90, 90, 120)
RHOMBOHEDRAL = (5.43, 5.43, 5.43, 55.3, 55.3, 55.3)
CUBIC = (4.2, 4.2, 4.2, 90, 90, 90)
ORTHORHOMBIC = (5.4, 7.6, 5.3, 90, 90, 90)
ANGLES = ("alpha", "beta", "gamma")


def cif(symbol: str | None, cell, *, without=(), extra: str = "",
        loop: bool = False) -> str:
    """A one-atom CIF whose cell leaves out the items named in ``without``."""
    said = [(TAGS[n], v) for n, v in zip(NAMES, cell) if n not in without]
    if loop:
        lines = ["loop_", *(t for t, _ in said), " ".join(str(v) for _, v in said)]
    else:
        lines = [f"{t} {v}" for t, v in said]
    if symbol is not None:
        lines.append(f"_symmetry_space_group_name_H-M '{symbol}'")
    return "\n".join(["data_x", *lines, *extra.splitlines(), "loop_",
                      "_atom_site_label", "_atom_site_type_symbol",
                      "_atom_site_fract_x", "_atom_site_fract_y",
                      "_atom_site_fract_z", "Ti1 Ti 0 0 0", ""])


def _read(tmp_path, text: str):
    path = tmp_path / "x.cif"
    path.write_text(text, encoding="utf-8")
    found: list = []
    structure = structure_from_cif(path, diagnostics=found)
    return structure, [d for d in found if d.code == CODE]


def _cell(structure) -> tuple[float, ...]:
    return tuple(getattr(structure.phases[0].cell, n).value for n in NAMES)


FILLED = [
    pytest.param("P 42/m n m", RUTILE, ("b",), id="tetragonal-b"),
    pytest.param("P 42/m n m", RUTILE, ("a",), id="tetragonal-a-from-b"),
    pytest.param("P 42/m n m", RUTILE, ("b", *ANGLES), id="tetragonal-b-and-angles"),
    pytest.param("P 63/m m c", HEXAGONAL, ("gamma",), id="hexagonal-gamma"),
    pytest.param("P n m a", ORTHORHOMBIC, ANGLES, id="orthorhombic-angles"),
    pytest.param("F m -3 m", CUBIC, ("b", "c", *ANGLES), id="cubic-only-a"),
    pytest.param("F m -3 m", CUBIC, ("a", "b", *ANGLES), id="cubic-only-c"),
    pytest.param("P 1 1 21/b", (5.1, 6.2, 7.3, 90, 90, 98.2), ("alpha", "beta"),
                 id="monoclinic-unique-c"),
    pytest.param("P 21/c 1 1", (5.1, 6.2, 7.3, 98.2, 90, 90), ("beta", "gamma"),
                 id="monoclinic-unique-a"),
    # a short symbol leaves its unique axis out; the stated 98.2° says which
    pytest.param("P 21/m", (5.1, 6.2, 7.3, 90, 98.2, 90), ("alpha", "gamma"),
                 id="monoclinic-short-symbol"),
    # past the 0.1 deg band beta is no reported 90, so b is the unique axis
    pytest.param("P 21/m", (5.1, 6.2, 7.3, 90, 90.11, 90), ("alpha", "gamma"),
                 id="monoclinic-short-past-the-band"),
    # a bare R symbol whose stated angles say which axes
    pytest.param("R -3 m", HEXAGONAL, ("b",), id="R-hexagonal-b"),
    pytest.param("R -3 m", RHOMBOHEDRAL, ("b", "c"), id="R-rhombohedral-b-c"),
    pytest.param("R -3 m:H", HEXAGONAL, ANGLES, id="R-named-hexagonal"),
    pytest.param("R -3 m:R", RHOMBOHEDRAL, ("beta", "gamma"), id="R-named-rhombohedral"),
    # the origin is open and no cell value depends on it
    pytest.param("F d -3 m", CUBIC, ("b", "c"), id="origin-open"),
]


@pytest.mark.parametrize("loop", [False, True])
@pytest.mark.parametrize("symbol, cell, without", FILLED)
def test_a_cell_item_symmetry_gives_is_filled_and_said(tmp_path, symbol, cell,
                                                       without, loop):
    """The file reads the cell of the same file with every item written, and one
    diagnostic names each missing tag, its value and the space group."""
    whole, none = _read(tmp_path, cif(symbol, cell, loop=loop))
    assert not none and _cell(whole) == cell
    filled, said = _read(tmp_path, cif(symbol, cell, without=without, loop=loop))
    assert filled.model_dump() == whole.model_dump()
    [diagnostic] = said
    assert diagnostic.level == "warning"
    assert diagnostic.where == [f"phases.0.cell.{n}" for n in without]
    assert [n for n in NAMES if TAGS[n] in diagnostic.message] == [
        n for n in NAMES if n in without]
    for name in without:
        assert f"{cell[NAMES.index(name)]:g}{' Å' if name in 'abc' else '°'}" in (
            diagnostic.message.split("gives ")[1])
    group = filled.phases[0].space_group
    # the value does not depend on the origin, so the message claims none
    assert repr(group.removesuffix(":2")) in diagnostic.message


def test_the_message_says_which_stated_number_a_length_came_from(tmp_path):
    _, [said] = _read(tmp_path, cif("P 42/m n m", RUTILE, without=("a",)))
    assert "gives a = b = 4.594 Å," in said.message


def test_a_filled_tie_carries_no_uncertainty_or_rounding(tmp_path):
    """The value is the stated number, its su dropped as on any cell item."""
    text = cif("P 42/m n m", ("4.59373(12)", 0, "2.9587(1)", 90, 90, 90),
               without=("b",))
    structure, _ = _read(tmp_path, text)
    assert _cell(structure)[:3] == (4.59373, 4.59373, 2.9587)


def test_every_tabulated_setting_fills_what_it_determines(tmp_path):
    """Over every setting gemmi tabulates: leave out all its symmetry gives, and
    the six numbers come back.  The tied lengths and angles expected are written
    here from the crystal system, and never by ``complete_cell``."""
    lengths, wrong = (5.1, 6.2, 7.3), []
    for sg in gemmi.spacegroup_table():
        cons = cell_constraints(sg)
        cell = dict(zip(NAMES, (*lengths, 81.0, 98.2, 104.0)))
        if sg.ext == "R":
            cell.update(b=5.1, c=5.1, beta=81.0, gamma=81.0)
        elif sg.crystal_system_str() in ("tetragonal", "trigonal", "hexagonal"):
            cell.update(b=5.1)
        elif sg.crystal_system_str() == "cubic":
            cell.update(b=5.1, c=5.1)
        cell.update(cons.fixed_angles)
        without = (*cons.ties, *cons.fixed_angles)
        if not without:
            continue
        structure, said = _read(tmp_path, cif(sg.xhm(), cell.values(), without=without))
        if _cell(structure) != tuple(cell.values()) or len(said) != 1:
            wrong.append((sg.xhm(), _cell(structure)))
    assert not wrong


REFUSED = [
    pytest.param("P 42/m n m", RUTILE, ("c",), "",
                 "space group 'P 42/m n m' does not give c.", id="tetragonal-c"),
    pytest.param("F m -3 m", CUBIC, NAMES, "", "does not give a or b or c.",
                 id="cubic-no-length"),
    pytest.param("P 1 1 21/b", (5.1, 6.2, 7.3, 90, 90, 98.2), ("gamma",), "",
                 "does not give gamma.", id="monoclinic-free-angle"),
    pytest.param("P -1", (5.1, 6.2, 7.3, 81, 82, 83), ("beta",), "",
                 "does not give beta.", id="triclinic"),
    # a bare R symbol: the missing angles are what tells its axes apart
    pytest.param("R -3 m", HEXAGONAL, ANGLES, "",
                 "open between 'R -3 m:H', 'R -3 m:R'", id="R-bare-no-angle"),
    pytest.param("R -3 m", HEXAGONAL, ("gamma",), "",
                 "open between 'R -3 m:H', 'R -3 m:R'", id="R-bare-no-gamma"),
    # with all three angles stated the axes are known, so c is what is missing
    pytest.param("R -3 m", HEXAGONAL, ("c",), "", "'R -3 m:H' does not give c.",
                 id="R-bare-hexagonal-c"),
    # beta = gamma = 90 leaves which axis is unique open, so alpha is too
    pytest.param("P 21/m", (5.1, 6.2, 7.3, 90, 90, 90), ("alpha",), "",
                 "leaves the value open between", id="monoclinic-short-at-90"),
    pytest.param("P 21/m", (5.1, 6.2, 7.3, 90, 90.09, 90), ("alpha",), "",
                 "leaves the value open between", id="monoclinic-short-inside-the-band"),
    pytest.param(None, RUTILE, ("b",), "", "names no space group",
                 id="no-space-group"),
    pytest.param("P4(2)/mnm", RUTILE, ("b",), "", "'P4(2)/mnm' names no setting",
                 id="unreadable-symbol"),
    pytest.param("P 42/m n m", RUTILE, ("b",), "_space_group_IT_number 58",
                 "disagree: _symmetry_space_group_name_H-M 'P 42/m n m', space "
                 "group number 58", id="number-disagrees"),
    pytest.param("P 42/m n m", RUTILE, ("b",),
                 "_space_group_name_H-M_alt 'P n n m'", "disagree", id="tags-disagree"),
    pytest.param("P 42/m n m", RUTILE, ("b",), "_space_group_name_Hall '-P 2 2n'",
                 "disagree", id="hall-disagrees"),
    pytest.param("P 42/m n m", RUTILE, ("b",),
                 "loop_\n_space_group_symop_operation_xyz\nx,y,z\n-x,-y,-z",
                 "disagree", id="loop-disagrees"),
    pytest.param("P 42/m n m", RUTILE, ("b",),
                 "loop_\n_space_group_symop_operation_xyz\nx,y,z\ny,x,z+1/3",
                 "its operator loop names no setting", id="loop-is-no-group"),
    # the numbers the file does state contradict its symbol
    pytest.param("P 42/m n m", (4.594, 4.594, 2.959, 90, 90, 93), ("b",), "",
                 "contradicts its space group", id="stated-angle-contradicts"),
    pytest.param("F m -3 m", (4.2, 4.2, 5.0, 90, 90, 90), ("a",), "",
                 "(a = b = 4.2 Å), its cell contradicts", id="stated-lengths-disagree"),
]


@pytest.mark.parametrize("symbol, cell, without, extra, why", REFUSED)
def test_a_cell_item_symmetry_does_not_settle_is_refused(tmp_path, symbol, cell,
                                                         without, extra, why):
    with pytest.raises(ValueError) as info:
        _read(tmp_path, cif(symbol, cell, without=without, extra=extra))
    message = str(info.value)
    assert message.startswith(f"{tmp_path / 'x.cif'} states no ")
    assert [n for n in NAMES if TAGS[n] in message] == [n for n in NAMES if n in without]
    assert why in message


@pytest.mark.parametrize("extra", [
    "_space_group_name_Hall '-R 3 2\"'",
    "loop_\n_space_group_symop_operation_xyz\n"
    + "\n".join(op.triplet() for op in gemmi.SpaceGroup("R -3 m:H").operations()),
])
def test_a_statement_that_names_the_axes_settles_a_bare_symbol(tmp_path, extra):
    """The Hall symbol or the operator loop says what the bare R symbol leaves
    open, so the angles that would have said it are filled."""
    structure, said = _read(tmp_path, cif("R -3 m", HEXAGONAL, without=ANGLES,
                                          extra=extra))
    assert _cell(structure) == HEXAGONAL and len(said) == 1


def test_a_symbol_the_tables_do_not_name_is_passed_over(tmp_path):
    """The old SHELX spelling beside a loop that names the group: the reader takes
    the loop for a whole cell, and for a missing b too.  A number that disagrees
    with the loop still refuses the file."""
    loop = "loop_\n_space_group_symop_operation_xyz\n" + "\n".join(
        op.triplet() for op in gemmi.SpaceGroup("P 42/m n m").operations())
    structure, [said] = _read(tmp_path, cif("P4(2)/mnm", RUTILE, without=("b",),
                                            extra=loop))
    assert _cell(structure) == RUTILE and "'P 42/m n m'" in said.message
    with pytest.raises(ValueError, match="disagree"):
        _read(tmp_path, cif("P4(2)/mnm", RUTILE, without=("b",),
                            extra="_space_group_IT_number 58\n" + loop))


def test_filled_angles_that_form_no_cell_are_refused(tmp_path):
    with pytest.raises(ValueError, match="form no cell"):
        _read(tmp_path, cif("R -3 m:R", (5, 5, 5, 125, 125, 125),
                            without=("beta", "gamma")))


@pytest.mark.parametrize("bad, said", [("?", "is '?'"), (".", "is '.'"),
                                       ("4,594", "'4,594'")])
@pytest.mark.parametrize("name", ["a", "c"])
def test_a_bad_number_beside_a_missing_item_is_named_for_what_it_is(tmp_path, name,
                                                                    bad, said):
    """Also where it is the number the missing one would come from."""
    cell = [4.594, 0, 2.959, 90, 90, 90]
    cell[NAMES.index(name)] = bad
    with pytest.raises(ValueError) as info:
        _read(tmp_path, cif("P 42/m n m", cell, without=("b",)))
    assert f"{TAGS[name]} " in str(info.value) and said in str(info.value)


def test_a_filled_cell_builds_its_parameter_table(tmp_path):
    """The table refuses a tied value off its source, so a filled cell that
    builds is one a fit takes."""
    structure, _ = _read(tmp_path, cif("P 42/m n m", RUTILE, without=("b", *ANGLES)))
    table = ParameterTable(structure, Instrument.debye_scherrer(1.0))
    assert table.decode(table.x0())["phases.0.cell.b"] == 4.594


def test_no_diagnostics_list_still_reads(tmp_path):
    path = tmp_path / "x.cif"
    path.write_text(cif("P 42/m n m", RUTILE, without=("b",)), encoding="utf-8")
    assert _cell(structure_from_cif(path)) == RUTILE
