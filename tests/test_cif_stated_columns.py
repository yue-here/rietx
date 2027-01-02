"""What a CIF row states, read as stated: a multiplicity, a zero B, a zero occupancy.

Two readers' silences, both wrong *models* rather than wrong fits.  A site
quoted to four decimals with each coordinate rounded on its own can sit 2e-4
from its special position (the 6e site of rhombohedral-axes hematite,
x + y = 1.5002), which the orbit tolerance (1e-4) reads as a general position:
twice the oxygen, absorbed by a displacement parameter, with the file's own
stated multiplicity of 6 beside it.  And a stated
``_atom_site_B_iso_or_equiv 0.000`` or occupancy 0 was read as "absent", giving
0.5 Å² and 1.

Everything is synthetic: an R-3c oxide of the corundum type, with coordinates
made up to reproduce the mechanism, not a database record.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import gemmi
import numpy as np
import pytest

import rietx as rx
from rietx.crystallography import cif as cifmod
from rietx.crystallography.symmetry import get_spacegroup, site_orbit

CELL = """data_corundum_type
_cell_length_a 5.4300
_cell_length_b 5.4300
_cell_length_c 5.4300
_cell_angle_alpha 55.300
_cell_angle_beta 55.300
_cell_angle_gamma 55.300
_symmetry_space_group_name_H-M 'R -3 c :R'
"""

#: Fe on 4c (x, x, x); O on 6e (x, 1/2 - x, 1/4), its y rounded on its own:
#: 0.6870 + 0.8132 = 1.5002, which is 2e-4 from the position.
FE = ("Fe1", "Fe", "0.1054", "0.1054", "0.1054")
O_ROUNDED = ("O1", "O", "0.6870", "0.8132", "0.2500")
O_EXACT = ("O1", "O", "0.6870", "0.8130", "0.2500")
O_FAR = ("O1", "O", "0.3000", "0.1000", "0.2000")


def _cif(rows, extra=None):
    """A CIF whose atom loop is label, type, x, y, z plus the named columns.

    ``extra`` is ``{tag: [value per row]}``."""
    extra = extra or {}
    head = ["_atom_site_label", "_atom_site_type_symbol", "_atom_site_fract_x",
            "_atom_site_fract_y", "_atom_site_fract_z", *extra]
    body = [" ".join((*row, *(extra[tag][i] for tag in extra)))
            for i, row in enumerate(rows)]
    return CELL + "loop_\n" + "\n".join(head) + "\n" + "\n".join(body) + "\n"


def _read(tmp_path, text):
    path = tmp_path / "s.cif"
    path.write_text(text, encoding="utf-8")
    found: list = []
    return rx.Structure.from_cif(path, diagnostics=found).phases[0], found


def _multiplicity(phase, label):
    atom = next(a for a in phase.atoms if a.label == label)
    return site_orbit(get_spacegroup(phase.space_group),
                      np.array([atom.x.value, atom.y.value, atom.z.value])
                      ).multiplicity


MULT = "_atom_site_symmetry_multiplicity"
#: The current name of that item, which rietx writes.  The core dictionary
#: (3.3.0) deprecates the other, "because of historical inconsistencies in
#: practice": SHELXL-97 put the order of the site symmetry in it.
CURRENT = "_atom_site_site_symmetry_multiplicity"


@pytest.mark.parametrize("tag", [MULT, CURRENT, "_atom_site.site_symmetry_multiplicity"])
def test_a_stated_multiplicity_puts_a_rounded_site_on_its_position(tmp_path, tag):
    phase, found = _read(tmp_path, _cif([FE, O_ROUNDED], {tag: ["4", "6"]}))
    assert _multiplicity(phase, "O1") == 6
    assert _multiplicity(phase, "Fe1") == 4
    o = next(a for a in phase.atoms if a.label == "O1")
    assert (o.x.value + o.y.value) % 1.0 == pytest.approx(0.5, abs=1e-12)
    assert o.z.value == 0.25
    [snap] = [d for d in found if d.code == "SITE_SNAPPED_TO_SPECIAL_POSITION"]
    assert snap.level == "warning" and snap.where == ["phases.0.atoms.O1"]
    assert "O1" in snap.message and "multiplicity 6" in snap.message


@pytest.mark.parametrize("current, old, multiplicity", [
    ("6", "12", 6), ("12", "6", 12),      # two numbers: the current name's
    ("6", "1", 6),                        # an order under the old name
    ("?", "6", 6),                        # a null is filled from the other
])
@pytest.mark.parametrize("first", [MULT, CURRENT])
def test_the_current_name_is_read_before_the_deprecated_one(
        tmp_path, first, current, old, multiplicity):
    """A part-occupied site, so the merge of coinciding images leaves it alone
    and the stated number alone decides."""
    stated = {CURRENT: ["4", current], MULT: ["4", old]}
    phase, found = _read(tmp_path, _cif([FE, O_ROUNDED], {
        **{tag: stated[tag] for tag in sorted(stated, key=lambda t: t != first)},
        "_atom_site_occupancy": ["1", "0.3"]}))
    assert _multiplicity(phase, "O1") == multiplicity
    assert ("SITE_SNAPPED_TO_SPECIAL_POSITION" in [d.code for d in found]
            ) is (multiplicity == 6)


def test_a_current_column_of_nulls_leaves_the_deprecated_one_to_be_read(tmp_path):
    phase, _ = _read(tmp_path, _cif([FE, O_ROUNDED], {
        CURRENT: ["?", "."], MULT: ["4", "6"], "_atom_site_occupancy": ["1", "0.3"]}))
    assert _multiplicity(phase, "O1") == 6


def test_a_null_is_not_filled_from_a_column_that_disagrees(tmp_path):
    """Fe states 4 in one column and its order 3 in the other, so the 2 beside
    O1's null is an order too."""
    phase, _ = _read(tmp_path, _cif([FE, O_ROUNDED], {
        CURRENT: ["4", "?"], MULT: ["3", "2"], "_atom_site_occupancy": ["1", "0.3"]}))
    assert _multiplicity(phase, "O1") == 12


@pytest.mark.parametrize("group, stated, name", [
    ("P 63 m c", "2", "SHELXL-97"), ("P 3", "1", "another program")])
def test_a_multiplicity_under_the_current_name_is_never_read_as_an_order(
        tmp_path, group, stated, name):
    """A rounded third computes as 6 of the 12 operations of P 63 m c, and 2 x 6 is
    12, so the true 2 passed for an order and the site kept three times its atoms."""
    text = CELL.replace("R -3 c :R", group).replace("55.300", "90", 2).replace(
        "55.300", "120") + f"_computing_structure_refinement '{name}'\n"
    row = "O1 O 0.333 0.667 0.2 0.3 " + stated + "\n"
    head = "loop_\n" + "\n".join(f"_atom_site_{k}" for k in (
        "label", "type_symbol", "fract_x", "fract_y", "fract_z", "occupancy")) + "\n"
    phase, _ = _read(tmp_path, text + head + CURRENT + "\n" + row)
    assert _multiplicity(phase, "O1") == int(stated)


@pytest.mark.parametrize("dotted, current, multiplicity", [
    ("6", "12", 6), ("12", "6", 12), ("?", "6", 6), ("6", "?", 6), ("6", "6", 6)])
def test_a_dotted_multiplicity_is_read_as_it_was_beside_a_different_current_one(
        tmp_path, dotted, current, multiplicity):
    """A release before this one read the dotted number here.  Refusing the file,
    the rule for every other item, waits for the maintainer (WP-1933)."""
    phase, _ = _read(tmp_path, _cif([FE, O_ROUNDED], {
        "_atom_site.site_symmetry_multiplicity": ["4", dotted],
        CURRENT: ["4", current], "_atom_site_occupancy": ["1", "0.3"]}))
    assert _multiplicity(phase, "O1") == multiplicity


def test_a_magnetic_files_current_multiplicity_is_left_unread(tmp_path):
    """magCIF reading is Mike's to rule (``docs/rulings.md``), and the number may
    count the magnetic group's positions; the deprecated one is read as it was."""
    moment = ("loop_\n_atom_site_moment.label\n_atom_site_moment.crystalaxis_x\n"
              "_atom_site_moment.crystalaxis_y\n_atom_site_moment.crystalaxis_z\n"
              "Fe1 0 0 0\n")
    for tag, unread in ((CURRENT, True), (MULT, False)):
        text = _cif([FE, O_ROUNDED], {
            tag: ["4", "6"], "_atom_site_occupancy": ["1", "0.3"]}) + moment
        block = gemmi.cif.read_string(text).sole_block()
        assert cifmod._magnetic_content(text)
        cifmod._read_ddlm_names(block, "s.cif", magnetic=True)
        stated = cifmod._site_statements(block)["O1"]["multiplicity"]
        assert stated == (None if unread else 6)


@pytest.mark.parametrize("position, su, written", [
    ((1 / 3, 2 / 3, 0.25), (0.02, 0.02, None), 2),
    ((0.1587, 0.3174, 0.25), (0.02, 0.04, None), 6),
    ((0.1587, 0.3174, 0.0571), (0.02, 0.04, 0.022), 12),
], ids=["thirds", "x,2x,1/4", "x,2x,z"])
@pytest.mark.parametrize("occupancy", [0.05, 0.3])
def test_our_own_file_of_a_poorly_measured_site_reads_back_at_its_multiplicity(
        tmp_path, position, su, written, occupancy):
    """An su of 0.02 leaves three decimals, and 0.159, 0.317 is 1e-3 off x, 2x:
    the site read back as 24 atoms a cell for the 12 the file states."""
    def p(value, stderr=None):
        return rx.Parameter(value=value, stderr=stderr)

    x, y, z = (p(v, s) for v, s in zip(position, su, strict=True))
    cell = rx.Cell(a=p(5.7), b=p(5.7), c=p(9.1), alpha=p(90.0), beta=p(90.0),
                   gamma=p(120.0))
    phase = rx.Phase(
        name="site", space_group="P 63/m m c", cell=cell,
        atoms=[rx.Atom(label="Fe1", species="Fe", x=x, y=y, z=z, occ=p(occupancy))])
    path = tmp_path / "back.cif"
    rx.Structure(phases=[phase]).to_cif(path)
    text = path.read_text(encoding="utf-8")
    assert f"{position[0]:.3f}(20)" in text and CURRENT in text
    back, _ = _read(tmp_path, text)
    assert _multiplicity(phase, "Fe1") == written
    assert _multiplicity(back, "Fe1") == written


def test_without_a_stated_multiplicity_the_snap_is_not_the_one_that_acts(tmp_path):
    """The negative arm: the column is what makes the *snap* act.  Without it
    the 2e-4 site is no longer left a general position (its images sit ~1e-3 Å
    from their twins, which ``CIF_SITE_TWINS_MERGED`` collapses and says so),
    but nothing is reported as a snap to a stated multiplicity."""
    phase, found = _read(tmp_path, _cif([FE, O_ROUNDED]))
    assert not [d for d in found if "SNAPPED" in d.code]
    [merged] = [d for d in found if d.code == "CIF_SITE_TWINS_MERGED"]
    assert merged.where == ["phases.0.atoms.O1"]
    assert _multiplicity(phase, "O1") == 6


def test_a_wyckoff_symbol_states_the_multiplicity_too(tmp_path):
    wy = "_atom_site_Wyckoff_symbol"
    phase, _ = _read(tmp_path, _cif([FE, O_ROUNDED], {wy: ["4c", "6e"]}))
    assert _multiplicity(phase, "O1") == 6


def test_a_site_already_on_its_position_and_a_general_site_are_untouched(tmp_path):
    exact, found = _read(tmp_path, _cif([FE, O_EXACT], {MULT: ["4", "6"]}))
    assert not [d for d in found if "SNAPPED" in d.code]
    general, found = _read(tmp_path, _cif([FE, O_FAR], {MULT: ["4", "12"]}))
    assert _multiplicity(general, "O1") == 12
    assert not found or not [d for d in found
                             if d.code in ("SITE_SNAPPED_TO_SPECIAL_POSITION",
                                           "CIF_SITE_MULTIPLICITY_DISAGREES")]


def test_a_stated_multiplicity_the_coordinates_cannot_reach_is_named(tmp_path):
    """The file says 6 and the site is nowhere near a 6e position: nothing is
    moved, and the disagreement is reported rather than resolved."""
    phase, found = _read(tmp_path, _cif([FE, O_FAR], {MULT: ["4", "6"]}))
    assert _multiplicity(phase, "O1") == 12
    [d] = [d for d in found if d.code == "CIF_SITE_MULTIPLICITY_DISAGREES"]
    assert d.where == ["phases.0.atoms.O1"]
    assert "file 6, computed 12" in d.message


def test_a_column_of_site_symmetry_orders_disagrees_with_nothing(tmp_path):
    """SHELXL-97 wrote the order of the site symmetry under this tag: 3 for Fe on
    4c, 2 for O on 6e and 1 for a general site, where 12 operations give the
    multiplicities 4, 6 and 12."""
    phase, found = _read(tmp_path, _cif([FE, O_EXACT, ("O2", *O_FAR[1:])],
                                        {MULT: ["3", "2", "1"]}))
    assert [_multiplicity(phase, k) for k in ("Fe1", "O1", "O2")] == [4, 6, 12]
    assert not [d for d in found if "MULTIPLICITY" in d.code or "SNAPPED" in d.code]


@pytest.mark.parametrize("stated, named", [
    (["3", "4", "1"], ["O1"]),      # one site the column has wrong
    (["3", "2", "."], ["Fe1", "O1"]),   # no general site: the numbers could be either
])
def test_a_column_that_is_not_the_orders_throughout_is_still_named(
        tmp_path, stated, named):
    _, found = _read(tmp_path, _cif([FE, O_EXACT, ("O2", *O_FAR[1:])],
                                    {MULT: stated}))
    [d] = [d for d in found if d.code == "CIF_SITE_MULTIPLICITY_DISAGREES"]
    assert all(f"{label}" in d.message for label in named)


@pytest.mark.parametrize("tag", ["_computing_structure_refinement", "_audit_creation_method",
                                 "_refine_ls_extinction_method"])
def test_shelxl_orders_are_read_where_every_site_is_special(tmp_path, tag):
    """With no general site the numbers could be either, and the file naming
    SHELXL settles it: 3 and 2 are orders, and no site was named as wrong."""
    text = _cif([FE, O_EXACT], {MULT: ["3", "2"]})
    _, found = _read(tmp_path, text)
    assert "CIF_SITE_MULTIPLICITY_DISAGREES" in [d.code for d in found]
    _, found = _read(tmp_path, text.replace(
        "loop_", f"{tag} 'SHELXL-97 (Sheldrick, 1997)'\nloop_", 1))
    assert not [d for d in found if "MULTIPLICITY" in d.code or "SNAPPED" in d.code]


def test_one_site_printed_off_its_position_does_not_unmake_the_orders(tmp_path):
    """The other sites say the column holds orders, so 2 on a site 1e-3 off 6e
    means 6 positions: it is moved there, and no other site is named."""
    near = ("O1", "O", "0.6875", "0.8135", "0.2500")
    phase, found = _read(tmp_path, _cif([FE, near, ("O2", *O_FAR[1:])],
                                        {MULT: ["3", "2", "1"]}))
    assert [_multiplicity(phase, k) for k in ("Fe1", "O1", "O2")] == [4, 6, 12]
    assert [d.code for d in found] == ["SITE_SNAPPED_TO_SPECIAL_POSITION"]
    # the file says 2, so the message says what its 6 is
    assert "order of the site symmetry, 12 over the multiplicity" in found[0].message


def test_a_wyckoff_number_is_never_read_as_an_order(tmp_path):
    """``2a`` and ``1a`` count positions, so the relation is not looked for there."""
    wy = "_atom_site_Wyckoff_symbol"
    _, found = _read(tmp_path, _cif([FE, O_EXACT, ("O2", *O_FAR[1:])],
                                    {wy: ["3c", "2e", "1f"]}))
    assert "CIF_SITE_MULTIPLICITY_DISAGREES" in [d.code for d in found]


def _printed_special_positions(rng, count=60):
    """``(sg, exact, printed)``: special positions of settings whose operations
    reach the most a row can, printed to three decimals."""
    from rietx.crystallography.symmetry import _group_arrays, group_key

    for symbol in ("R -3 c:H", "P 63/m m c", "F d -3 m:2", "I a -3 d", "P 4/n m m:2",
                   "R -3 c:R", "P 3 2 1", "C 1 2/c 1"):
        sg = get_spacegroup(symbol)
        _, rot, tran = _group_arrays(group_key(sg))
        for _ in range(count):
            p = rng.random(3)
            op = int(rng.integers(1, len(rot)))
            for _ in range(80):        # the point one operation leaves in place
                image = rot[op] @ p + tran[op]
                p = (p + image - np.round(image - p)) / 2
            image = rot[op] @ p + tran[op]
            if np.abs(image - p - np.round(image - p)).max() < 1e-9:
                yield sg, rot, tran, p % 1.0, np.round(p % 1.0, 3)


def test_the_snap_covers_what_three_decimals_can_move_a_site():
    """:data:`CIF_STATED_MULTIPLICITY_SNAP_TOL`'s arithmetic: each coordinate is off
    by at most 5e-4, so an operation that keeps the exact site moves the printed one
    by at most 1e-3 along an axis, and some printed sites need all of it."""
    from rietx.crystallography.cif import CIF_STATED_MULTIPLICITY_SNAP_TOL

    need = []
    for _, rot, tran, exact, printed in _printed_special_positions(
            np.random.default_rng(2006)):
        def gap(x, rot=rot, tran=tran):
            d = rot @ x + tran - x
            return np.abs(d - np.round(d)).max(axis=1)
        need.append(gap(printed)[gap(exact) < 1e-8].max())
    assert len(need) > 100
    assert max(need) == pytest.approx(CIF_STATED_MULTIPLICITY_SNAP_TOL, abs=1e-9)


def test_a_site_one_operation_moves_by_the_whole_bar_is_snapped(tmp_path):
    """x + y = 1.501, both rounded up: 1e-3 from 6e, the far edge of the bar.  At
    1.502 no printing to three decimals explains it."""
    at = ("O1", "O", "0.6875", "0.8135", "0.2500")
    phase, found = _read(tmp_path, _cif([FE, at], {MULT: ["4", "6"]}))
    assert _multiplicity(phase, "O1") == 6
    assert "SITE_SNAPPED_TO_SPECIAL_POSITION" in [d.code for d in found]
    past = ("O1", "O", "0.6880", "0.8140", "0.2500")
    _, found = _read(tmp_path, _cif([FE, past], {MULT: ["4", "6"]}))
    assert "SITE_SNAPPED_TO_SPECIAL_POSITION" not in [d.code for d in found]


# ------------------------------------------------------ a stated zero is a value


def test_a_stated_zero_b_and_a_stated_zero_occupancy_are_read_as_stated(tmp_path):
    cols = {"_atom_site_B_iso_or_equiv": ["0.000(75)", "0.400"],
            "_atom_site_occupancy": ["1.0", "0.0"]}
    phase, _ = _read(tmp_path, _cif([FE, O_EXACT], cols))
    fe, o = phase.atoms
    assert fe.biso.value == 0.0
    assert o.occ.value == 0.0


@pytest.mark.parametrize("stated, said", [("0", True), ("0.0067", False)])
def test_a_stated_zero_beside_a_tensor_is_not_called_u_eq(tmp_path, stated, said):
    """TOPAS writes ``0`` in the isotropic column of a site it refined with U_ij.
    The zero is read as stated, and the note said the site was read as U_eq."""
    tensor = ("loop_\n_atom_site_aniso_label\n" + "\n".join(
        f"_atom_site_aniso_U_{ij}" for ij in ("11", "22", "33", "12", "13", "23"))
        + "\nFe1 0.0067 0.0067 0.0067 0.001 0.001 0.001\n")
    cols = {"_atom_site_U_iso_or_equiv": [stated, "0.005"]}
    phase, found = _read(tmp_path, _cif([FE, O_EXACT], cols) + tensor)
    (note,) = [d for d in found if d.code == "CIF_ANISO_COLLAPSED"]
    assert (phase.atoms[0].biso.value == 0.0) is said
    assert ("0 for Fe1" in note.message) is said
    assert ("read as U_eq" in note.message) is not said


def test_an_absent_b_and_an_absent_occupancy_keep_their_defaults(tmp_path):
    """The other side of the same test: no column, no statement."""
    phase, _ = _read(tmp_path, _cif([FE, O_EXACT]))
    assert all(a.biso.value == pytest.approx(0.5) for a in phase.atoms)
    assert all(a.occ.value == 1.0 for a in phase.atoms)


def test_a_null_b_is_not_a_statement(tmp_path):
    cols = {"_atom_site_B_iso_or_equiv": ["?", "0.400"]}
    phase, _ = _read(tmp_path, _cif([FE, O_EXACT], cols))
    assert phase.atoms[0].biso.value == pytest.approx(0.5)
    assert phase.atoms[1].biso.value == pytest.approx(0.4)


# ------------------------------------------- a snap inside the file's own rounding
# WP-2037: a coordinate printed to d decimals is any value within half its last
# digit (cif.CIF_PRINTED_ROUNDING), so a snap that moves no coordinate further
# is the file's rounding and not a statement of the file's.

FAP = "tests/data/fluorapatite.cif"


def _fap_with_ca1(tmp_path, x: str, y: str):
    text = Path(FAP).read_text(encoding="utf-8").replace(
        "Ca1 Ca 0.3333333333 0.6666666667", f"Ca1 Ca {x} {y}")
    return _read(tmp_path, text)


def test_a_snap_inside_the_files_printed_rounding_is_read_on_the_position(tmp_path):
    """The bundled fluorapatite prints Ca1 as 0.3333333333, 0.6666666667:
    3.3e-11 from 1/3 against a half-digit of 5e-11, and the same site printed
    to five decimals is 3.3e-6 against 5e-6.  Either way the site is stored on
    its special position, and neither the reader nor the fit's own check
    reports a snap the file did not make."""
    from rietx.refine import _symmetry_silence_diagnostics

    found: list = []
    structure = rx.Structure.from_cif(FAP, diagnostics=found)
    assert not [d for d in found if d.code == "SITE_SNAPPED_TO_SPECIAL_POSITION"]
    assert not [d for d in _symmetry_silence_diagnostics(structure, "rietveld")
                if d.code == "SITE_SNAPPED_TO_SPECIAL_POSITION"]
    ca1 = structure.phases[0].atoms[0]
    assert (ca1.x.value, ca1.y.value) == pytest.approx((1 / 3, 2 / 3), abs=1e-15)
    assert ca1.z.value == 0.001913                    # a free coordinate is untouched
    assert _multiplicity(structure.phases[0], "Ca1") == 4
    phase, found = _fap_with_ca1(tmp_path, "0.33333", "0.66667")
    assert not [d for d in found if d.code == "SITE_SNAPPED_TO_SPECIAL_POSITION"]
    assert _multiplicity(phase, "Ca1") == 4


def test_a_snap_past_the_files_printed_rounding_is_still_reported(tmp_path):
    """Ca1 printed 0.33334: 6.7e-6 from 1/3, inside the orbit tolerance and
    past the half-digit of 5e-6, so the snap is the reader's and it says so.
    (Further out, at 6.7e-5, the twin merge reaches the site first and reports
    it as ``CIF_SITE_TWINS_MERGED``.)"""
    phase, found = _fap_with_ca1(tmp_path, "0.33334", "0.66667")
    [snap] = [d for d in found if d.code == "SITE_SNAPPED_TO_SPECIAL_POSITION"]
    assert snap.where == ["phases.0.atoms.Ca1"] and "Ca1" in snap.message
    assert _multiplicity(phase, "Ca1") == 4


def test_the_rounding_test_is_exact_decimal_arithmetic():
    """1/8 printed 0.12 is exactly half a digit away, a tie, and within; one
    part in 10⁴ further is not.  In floats the tie is 4.4e-18 outside."""
    from rietx.crystallography.cif import _printed_decimal, _within_printed_rounding

    printed = tuple(_printed_decimal(t) for t in ("0.12", "0.25(3)", "0"))
    assert printed[1] == Decimal("0.25")
    assert _within_printed_rounding((0.125, 0.25, 0.0), printed)
    assert not _within_printed_rounding((0.1251, 0.25, 0.0), printed)
    assert _within_printed_rounding((1.125, 0.25, 0.0), printed)  # a lattice translation
    assert _printed_decimal("?") is None and _printed_decimal("1/3") is None
    assert not _within_printed_rounding((0.125, 0.25, 0.0), None)


def _by_label(tmp_path, label: str, types: str = ""):
    """A one-site CIF, with a type column only where ``types`` gives its token."""
    path = tmp_path / "labels.cif"
    path.write_text(
        "data_l\n_cell_length_a 4\n_cell_length_b 4\n_cell_length_c 4\n"
        "_cell_angle_alpha 90\n_cell_angle_beta 90\n_cell_angle_gamma 90\n"
        "_space_group_name_H-M_alt 'P 1'\nloop_\n_atom_site_label\n"
        + ("_atom_site_type_symbol\n" if types else "")
        + "_atom_site_fract_x\n_atom_site_fract_y\n_atom_site_fract_z\n"
        f"'{label}' {types} 0 0 0\n", encoding="utf-8")
    found: list = []
    atom = rx.Structure.from_cif(path, diagnostics=found).phases[0].atoms[0]
    return atom.species, [d.message for d in found if d.code == "CIF_SPECIES_NORMALISED"]


@pytest.mark.parametrize("label,species", [
    # the core dictionary's own examples, and the labels the hunt met
    ("C12", "C"), ("Ca3g28", "Ca"), ("Fe3+17", "Fe3+"), ("H*251", "H"),
    ("C_a_phe_83_a_0", "C"), ("Zn_Zn_301_A_0", "Zn"),
    ("Fe3+", "Fe3+"), ("O2-", "O2-"), ("Cl1-_a", "Cl1-"), ("O(1)", "O"), ("C1A", "C"),
    # the charge is not plain, so the element alone
    ("O1-2", "O"), ("O-1", "O"), ("Fe+3", "Fe")])
@pytest.mark.parametrize("types", ["", "?"])
def test_a_label_gives_the_species_where_no_type_is_stated(tmp_path, label, species, types):
    """``_atom_site.type_symbol``: "If absent, component 0 of the
    ``_atom_site.label`` must be used to specify atomic type."  ``Fe3+`` gave
    ``Fe3_``, the renamed label, which no table knows."""
    read, notes = _by_label(tmp_path, label, types)
    assert read == species
    assert len(notes) == 1 and repr(label) in notes[0] and repr(species) in notes[0]


def test_labels_read_as_one_species_share_one_note(tmp_path):
    """A file with no type column has a raw form per atom; a note per atom said one
    thing 32 times on a file that is right (COD 9015625)."""
    path = tmp_path / "many.cif"
    path.write_text(
        "data_l\n_cell_length_a 4\n_cell_length_b 4\n_cell_length_c 4\n"
        "_cell_angle_alpha 90\n_cell_angle_beta 90\n_cell_angle_gamma 90\n"
        "_space_group_name_H-M_alt 'P 1'\nloop_\n_atom_site_label\n"
        "_atom_site_fract_x\n_atom_site_fract_y\n_atom_site_fract_z\n"
        "Pb1 0 0 0\n" + "".join(f"S{k} 0.{k} 0.5 0.5\n" for k in range(1, 7)),
        encoding="utf-8")
    found: list = []
    rx.Structure.from_cif(path, diagnostics=found)
    assert [d.code for d in found] == ["CIF_SPECIES_NORMALISED"] * 2
    assert "'Pb1'" in found[0].message
    assert "'S1', 'S2', 'S3', 'S4' and 2 more" in found[1].message
    assert "were read as 'S'" in found[1].message
    assert found[1].where == [f"phases.0.atoms.S{k}.species" for k in range(1, 7)]


@pytest.mark.parametrize("label", ["Wat1", "OW1", "M1", "T1", "Al/Si1", "Fe"])
def test_a_label_of_no_one_element_is_left_as_written(tmp_path, label):
    assert _by_label(tmp_path, label) == (label, [])


def test_a_stated_type_outranks_the_label(tmp_path):
    assert _by_label(tmp_path, "Fe3+", "Mn") == ("Mn", [])
