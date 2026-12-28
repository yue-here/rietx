"""A CIF atom whose element the reader could not settle (WP-1933, issue #752).

Where a file has no type column the reader takes each element from the atom
label.  ``Ow1`` names no element, and ``Ho1`` on a hydroxyl hydrogen names the
wrong one.  Both are said and neither is changed: the reader proposes no element.
"""

from __future__ import annotations

import gemmi
import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.cif import _formula_elements

UNREAD = "CIF_SPECIES_UNREAD"
FOREIGN = "CIF_SPECIES_NOT_IN_FORMULA"


def cif(labels, *, formula: str | None = None, types=(), tag="_chemical_formula_sum") -> str:
    """One atom per label in ``P 1``, with a type column only where ``types`` is given."""
    said = [] if formula is None else [f"{tag} '{formula}'"]
    rows = [f"'{label}' {types[k] if types else ''} 0.{k + 1} 0.2 0.3"
            for k, label in enumerate(labels)]
    return "\n".join([
        "data_x", *said, *(f"_cell_length_{n} 6" for n in "abc"),
        *(f"_cell_angle_{n} 90" for n in ("alpha", "beta", "gamma")),
        "_space_group_name_H-M_alt 'P 1'", "loop_", "_atom_site_label",
        *(["_atom_site_type_symbol"] if types else []),
        "_atom_site_fract_x", "_atom_site_fract_y", "_atom_site_fract_z", *rows, ""])


def _read(tmp_path, *args, **kwargs):
    path = tmp_path / "x.cif"
    path.write_text(cif(*args, **kwargs), encoding="utf-8")
    found: list = []
    structure = rx.Structure.from_cif(path, diagnostics=found)
    return structure, [d for d in found if d.code in (UNREAD, FOREIGN)]


def _predict(structure):
    return rx.Refinement(structure, rx.Instrument.bragg_brentano(
        radiation="CuKa")).predict(np.arange(20.0, 40.0, 0.5))


def test_every_atom_with_no_element_is_in_one_warning(tmp_path):
    structure, [said] = _read(tmp_path, ["Ow1", "Cu1", "Wat1", "X1"])
    # as written, as before the warning existed
    assert [a.species for a in structure.phases[0].atoms] == ["Ow1", "Cu", "Wat1", "X1"]
    assert (said.code, said.level) == (UNREAD, "warning")
    assert said.where == [f"phases.0.atoms.{n}.species" for n in ("Ow1", "Wat1", "X1")]
    assert said.message.endswith("x.cif: no element could be read for 'Ow1', 'Wat1', 'X1'.")
    for k in (0, 2, 3):
        assert f'structure.phases[0].atoms[{k}].species = "<element>"' in said.suggestion
    assert "atoms[1]" not in said.suggestion


def test_the_assignment_the_warning_gives_is_the_one_that_works(tmp_path):
    structure, [said] = _read(tmp_path, ["Ow1", "Cu1"])
    with pytest.raises(ValueError, match="'Ow1'"):
        _predict(structure)
    exec(said.suggestion.split(": ", 1)[1].replace("<element>", "O"), {"structure": structure})
    assert structure.phases[0].atoms[0].species == "O"
    _predict(structure)


def test_a_long_list_spells_four_assignments_and_names_every_atom(tmp_path):
    _, [said] = _read(tmp_path, [f"M{k}" for k in range(1, 8)])
    assert len(said.where) == 7 and "'M7'" in said.message
    assert said.suggestion.count("<element>") == 4
    assert said.suggestion.endswith("and the same for atoms[4], atoms[5], atoms[6]")


def test_a_stated_type_no_table_reads_is_said_with_what_the_file_wrote(tmp_path):
    _, [said] = _read(tmp_path, ["Mn1", "O1"], types=["Mn3.47+", "O"])
    assert said.code == UNREAD
    assert "'Mn1' (species 'Mn3.47+')" in said.message and "'O1'" not in said.message


def test_a_species_only_the_neutron_table_reads_is_not_said(tmp_path):
    assert _read(tmp_path, ["D1", "O1"], types=["D", "O"], formula="D2 O")[1] == []


@pytest.mark.parametrize("tag", ["_chemical_formula_sum", "_chemical_formula.sum"])
def test_an_element_the_formula_lacks_is_said_and_kept(tmp_path, tag):
    structure, [said] = _read(tmp_path, ["Cu1", "Ho1"], formula="H2 Cu O2", tag=tag)
    assert [a.species for a in structure.phases[0].atoms] == ["Cu", "Ho"]
    assert (said.code, said.level) == (FOREIGN, "warning")
    assert said.where == ["phases.0.atoms.Ho1.species"]
    assert "'H2 Cu O2'" in said.message and "'Ho1' was read as Ho" in said.message
    assert 'structure.phases[0].atoms[1].species = "<element>"' in said.suggestion


@pytest.mark.parametrize("formula", [
    None, "?", ".", "HOCU", "CU2HO", "C6 H6 x(H2 O)", "Ho Cu O2", "HO CU O2", "Ho0.02 Cu0.98 O2"])
def test_a_formula_that_settles_nothing_or_has_the_element_is_silent(tmp_path, formula):
    assert _read(tmp_path, ["Cu1", "Ho1"], formula=formula)[1] == []


def test_a_stated_type_is_not_compared_with_the_formula(tmp_path):
    assert _read(tmp_path, ["Cu1", "Ho1"], types=["Cu", "Ho"], formula="Cu O2")[1] == []


@pytest.mark.parametrize("formula,elements", [
    ("Cu H O2 S", {"Cu", "H", "O", "S"}), ("D2 O", {"H", "O"}), ("H2O", {"H", "O"}),
    ("CU O4 S", {"C", "U", "Cu", "O", "S"}), ("CO2", {"C", "O", "Co"}), ("Fe.5 O", {"Fe", "O"}),
    ("CU2O", {"C", "U", "Cu", "O"}), ("NI2O3", {"N", "I", "Ni", "O"}), ("CaCO3", {"Ca", "C", "O"}),
    ("AL2 O3", {"Al", "O"}), ("NA CL", {"Na", "Cl"}), ("COs2", {"C", "Os"}), ("cu o2", {"Cu", "O"}),
    ("T2 O", {"H", "O"}),
    ("CUSO4", None), ("Xx O", None), ("", None), ("Fe2+ O", None)])
def test_the_elements_of_a_formula(formula, elements):
    assert _formula_elements(formula) == (None if elements is None else frozenset(elements))
    assert gemmi.Element("Xx").atomic_number == 0


def test_the_assignment_follows_its_atom_when_the_model_changes(tmp_path):
    """The GUI shows a file's notes for as long as its atoms are there."""
    from rietx.history.tree import _rows_now

    structure, said = _read(tmp_path, ["Cu1", "Ow1", "Wat1"])
    first, _ = _read(tmp_path, ["O1"])
    [phase], [other] = structure.phases, first.phases
    other = other.model_copy(update={"name": "other"})
    now = phase.model_copy(update={"atoms": phase.atoms[1:]})
    [row] = _rows_now(said, structure, rx.Structure(phases=[other, now]))
    assert row.where == ["phases.1.atoms.Ow1.species", "phases.1.atoms.Wat1.species"]
    assert "structure.phases[1].atoms[0].species" in row.suggestion
    assert "structure.phases[1].atoms[1].species" in row.suggestion
    # one of the two is gone, so the list of assignments is not the model's
    gone = phase.model_copy(update={"atoms": phase.atoms[:2]})
    [row] = _rows_now(said, structure, rx.Structure(phases=[gone]))
    assert row.where == ["phases.0.atoms.Ow1.species"] and row.suggestion is None


def test_a_formula_with_long_counts_is_read_in_one_pass():
    """Each count had many splits, so a word that failed late took hours."""
    word = "".join(f"{s}1234567890" for s in ("C", "H", "N", "O", "S", "P", "K", "F", "B"))
    assert _formula_elements(word + "-") is None
    assert _formula_elements(word) == frozenset("CHNOSPKFB")


def test_the_fit_time_refusal_lists_every_unread_atom(tmp_path):
    """It named the first alone, so a file with five took five attempts."""
    structure, _ = _read(tmp_path, ["Ow1", "Cu1", "Wat1"])
    second, _ = _read(tmp_path, ["O1", "M1"])
    structure.phases.append(second.phases[0].model_copy(update={"name": "second"}))
    with pytest.raises(ValueError) as refused:
        _predict(structure)
    message = str(refused.value)
    assert "phase 'x' atom 0 ('Ow1')" in message and "; atom 2 ('Wat1')" in message
    assert "phase 'second' atom 1 ('M1')" in message
    assert message.count("; ") == 2 and "Cu1" not in message
