"""A site that exists over part of the modulation period (WP-1933, #1450).

A crenel or a sawtooth of width w (IUCr modulated-structures dictionary,
``cif_ms.dic`` 3.2.5) gives the fraction of the period a site exists over.  Its
average occupancy is at most w, so a larger listed one is the occupancy inside
that part.  COD 4002590 lists Na and Mn at one position, each at occupancy 1
over half the period, and was read at 1.71 times its own density.  The numbers
here are synthetic, but for the dictionary's own example.
"""

from __future__ import annotations

import gemmi
import pytest

from rietx.crystallography.cif import OCCUPANCY_TOLERANCE, structure_from_cif

CODE = "CIF_OCCUPANCY_AVERAGED"

CRENEL = ("loop_\n_atom_site_occ_special_func_atom_site_label\n"
          "_atom_site_occ_special_func_crenel_c\n"
          "_atom_site_occ_special_func_crenel_w\n")
SAWTOOTH = ("loop_\n_atom_site_displace_special_func_atom_site_label\n"
            "_atom_site_displace_special_func_sawtooth_ax\n"
            "_atom_site_displace_special_func_sawtooth_c\n"
            "_atom_site_displace_special_func_sawtooth_w\n")
CRENEL_DOTTED = ("loop_\n_atom_site_occ_crenel.atom_site_label\n"
                 "_atom_site_occ_crenel.c\n_atom_site_occ_crenel.w\n")
SAWTOOTH_DOTTED = ("loop_\n_atom_site_displace_sawtooth.atom_site_label\n"
                   "_atom_site_displace_sawtooth.ax\n_atom_site_displace_sawtooth.c\n"
                   "_atom_site_displace_sawtooth.w\n")
ZIGZAG = ("loop_\n_atom_site_displace_zigzag.atom_site_label\n"
          "_atom_site_displace_zigzag.c\n_atom_site_displace_zigzag.w\n")


def cif(sites: list[str], windows: str = "", *, symbol: str = "P m -3 m",
        cell=(4, 4, 4, 90, 90, 90), modulated: bool = True) -> str:
    """A CIF of ``sites`` (``label type x y z occupancy``) and the loop of their widths."""
    names = ("length_a", "length_b", "length_c", "angle_alpha", "angle_beta", "angle_gamma")
    return "\n".join([
        "data_x", *(f"_cell_{n} {v}" for n, v in zip(names, cell, strict=True)),
        f"_space_group_name_H-M_alt '{symbol}'",
        *(["_cell_modulation_dimension 1"] if modulated else []), windows,
        "loop_", "_atom_site_label", "_atom_site_type_symbol", "_atom_site_fract_x",
        "_atom_site_fract_y", "_atom_site_fract_z", "_atom_site_occupancy", *sites, ""])


def read(tmp_path, text: str):
    path = tmp_path / "x.cif"
    path.write_text(text, encoding="utf-8", newline="\n")
    notes: list = []
    structure = structure_from_cif(path, diagnostics=notes)
    return {a.label: a.occ.value for a in structure.phases[0].atoms}, notes


@pytest.mark.parametrize("windows", [
    CRENEL + "Na1 0 0.4\nMn1 0.5 0.6",
    CRENEL_DOTTED + "Na1 0 0.4\nMn1 0.5 0.6",
    SAWTOOTH + "Na1 0.01 0 0.4\nMn1 0.02 0.5 0.6(1)",
    SAWTOOTH_DOTTED + "Na1 0.01 0 0.4\nMn1 0.02 0.5 0.6",
])
def test_two_atoms_that_take_turns_fill_one_position(tmp_path, windows):
    """Each is listed full over its own part, so the position held two atoms."""
    occ, notes = read(tmp_path, cif(
        ["Na1 Na 0 0 0 1", "Mn1 Mn 0 0 0 1", "O1 O 0.5 0.5 0.5 1"], windows))
    assert occ == pytest.approx({"Na1": 0.4, "Mn1": 0.6, "O1": 1.0})
    said = {n.code: n for n in notes}
    assert set(said) == {CODE, "IMPORT_CORRECTION_NOT_CARRIED"}
    assert said[CODE].level == "warning"
    assert said[CODE].where == ["phases.0.atoms.Na1.occ", "phases.0.atoms.Mn1.occ"]
    assert "Na1 at 0.4 (1 × 0.4), Mn1 at 0.6 (1 × 0.6)" in said[CODE].message
    assert "may or may not" not in said["IMPORT_CORRECTION_NOT_CARRIED"].message


def test_the_dictionarys_example_comes_out_at_its_composition(tmp_path):
    """delta1-CoZn7.8 (Lind et al. 2003, Acta Cryst. B59, 720), as ``cif_ms.dic``
    prints it: six sites at occupancy 1, two with a crenel and two with a
    sawtooth.  The group is C 2/m here, whose mirror the Zn sites lie on."""
    text = cif(["Co Co -0.16084 -0.3052 0.0879 1", "Zn1 Zn -0.21276 0 0.09149 1",
                "Zn2 Zn 0.41599 0 0.02151 1", "Zn3 Zn 0.27052 0 0.23105 1",
                "Zn4 Zn 0.07312 0 0.09012 1", "Zn5 Zn -0.43014 0 0.21472 1"],
               CRENEL_DOTTED + "Zn2 0.75 0.5\nZn3 0.75 0.5\n"
               + SAWTOOTH_DOTTED + "Co 0.01 0.161(6) 0.241(1)\nZn1 0.082 0.75 0.759(1)",
               symbol="C 1 2/m 1", cell=(20, 20, 20, 90, 100, 90))
    occ, _ = read(tmp_path, text)
    zinc = sum(4 * v for k, v in occ.items() if k != "Co")
    assert zinc / (8 * occ["Co"]) == pytest.approx(7.8, abs=0.01)


@pytest.mark.parametrize(("listed", "width"), [
    ("0.225", "0.225"),        # the dictionary's crenel example
    ("0.6667", "0.6667"), ("0.23", "0.225"), ("0.228(3)", "0.225(2)"),
    ("0.52(2)", "0.50(1)"), ("0.48(2)", "0.50(1)"),
    ("1", "1"), ("1", "0.995"), ("1", "?"), ("1", "."), ("1", "0"),
])
def test_an_occupancy_that_is_its_width_is_kept(tmp_path, listed, width):
    """Within rounding or three su: one number may be printed twice, and averaged
    again it would be off by the factor w."""
    occ, notes = read(tmp_path, cif([f"N1 N 0 0 0 {listed}"], CRENEL + f"N1 0.25 {width}"))
    assert occ["N1"] == gemmi.cif.as_number(listed)
    [note] = notes
    assert note.code == "IMPORT_CORRECTION_NOT_CARRIED"
    assert "may or may not" not in note.message


def test_the_bar_is_the_occupancy_tolerance_or_three_su(tmp_path):
    for over, kept in ((OCCUPANCY_TOLERANCE, True), (OCCUPANCY_TOLERANCE + 1e-4, False)):
        occ, _ = read(tmp_path, cif([f"N1 N 0 0 0 {0.5 + over}"], CRENEL + "N1 0.25 0.5"))
        assert (occ["N1"] == 0.5 + over) is kept
    # 3·hypot(0.02, 0.01) = 0.067
    for printed, value in (("0.56(2)", 0.56), ("0.57(2)", 0.285)):
        occ, _ = read(tmp_path, cif([f"N1 N 0 0 0 {printed}"], CRENEL + "N1 0.25 0.50(1)"))
        assert occ["N1"] == pytest.approx(value)


def test_an_occupancy_below_the_width_is_read_as_listed_and_said(tmp_path):
    """0.3 over half the period is an average, or 0.3 inside: the dictionary leaves it open."""
    occ, [note] = read(tmp_path, cif(["N1 N 0 0 0 0.3"], CRENEL + "N1 0.25 0.5"))
    assert occ["N1"] == 0.3
    assert note.code == "IMPORT_CORRECTION_NOT_CARRIED"
    assert " N1 (0.3, over 0.5): the listed occupancy is below" in note.message


def test_an_occupancy_the_file_leaves_out_is_a_full_one(tmp_path):
    occ, _ = read(tmp_path, cif(["N1 N 0 0 0 ?"], CRENEL + "N1 0.25 0.5"))
    assert occ["N1"] == 0.5


def test_a_zigzags_width_bounds_nothing(tmp_path):
    """Its two branches are half a period apart, so 0.5 covers the whole of it."""
    occ, [note] = read(tmp_path, cif(["N1 N 0 0 0 1"], ZIGZAG + "N1 0 0.5"))
    assert occ["N1"] == 1.0 and "period" not in note.message


def test_a_width_counts_once(tmp_path):
    occ, _ = read(tmp_path, cif(["N1 N 0 0 0 1"],
                                CRENEL + "N1 0.25 0.5\n" + SAWTOOTH + "N1 0.1 0.25 0.5"))
    assert occ["N1"] == 0.5


def test_one_element_in_two_parts_is_not_a_site_listed_twice(tmp_path):
    """The occupancies are averaged before the reader sums them at a position."""
    occ, notes = read(tmp_path, cif(["N1 N 0 0 0 1", "N2 N 0 0 0 1"],
                                    CRENEL + "N1 0.25 0.5\nN2 0.75 0.5"))
    assert occ == {"N1": 0.5, "N2": 0.5}
    assert "CIF_SITE_LISTED_TWICE" not in {n.code for n in notes}


def test_a_width_alone_says_the_structure_is_modulated(tmp_path):
    text = cif(["N1 N 0 0 0 1"], CRENEL + "N1 0.25 0.5", modulated=False)
    occ, notes = read(tmp_path, text)
    assert occ["N1"] == 0.5
    assert {n.code for n in notes} == {CODE, "IMPORT_CORRECTION_NOT_CARRIED"}


def test_a_width_that_names_no_site_is_said(tmp_path):
    """The dictionary lets the label name a rigid group."""
    occ, [note] = read(tmp_path, cif(["N1 N 0 0 0 1"], CRENEL + "mol1 0.25 0.5"))
    assert occ["N1"] == 1.0
    assert "such a fraction for mol1, which names no site here" in note.message


def test_a_renamed_label_keeps_its_width(tmp_path):
    """``N1.a`` cannot be a dot-path segment, so the reader renames it in every loop."""
    occ, notes = read(tmp_path, cif(["N1.a N 0 0 0 1"], CRENEL + "N1.a 0.25 0.5"))
    assert list(occ.values()) == [0.5]
    assert CODE in {n.code for n in notes}
