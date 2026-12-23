"""Which data block ``structure_from_cif`` reads in a file of several (#1063, item 1).

The rule is the format's, not a guess: a block with no tags, or only the AUDIT
category's (how the block was made: ``cif_core.dic`` files AUDIT under
PUBLICATION), states no structure, so where every other block is such a one,
the one block with atom sites is the file's structure.  Anything else of
several blocks is refused, naming the blocks.  The magnetic arm's cases, from
the issue's Cr2WO6 files, are in ``test_magcif.py``; these are the ordinary
nuclear file, where the rule applies the same way, and the controls.
"""

from __future__ import annotations

import gzip

import pytest

from rietx.crystallography.cif import structure_from_cif

_ROCKSALT = """\
data_rocksalt
_cell_length_a 4.2
_cell_length_b 4.2
_cell_length_c 4.2
_cell_angle_alpha 90
_cell_angle_beta 90
_cell_angle_gamma 90
_symmetry_space_group_name_H-M 'F m -3 m'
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


def _read(tmp_path, text):
    path = tmp_path / "blocks.cif"
    path.write_text(text, encoding="utf-8")
    diagnostics: list = []
    phase = structure_from_cif(str(path), diagnostics=diagnostics).phases[0]
    return phase, [d for d in diagnostics if d.code == "CIF_EMPTY_BLOCK_SKIPPED"]


def _sites(phase):
    return [(a.label, a.species, a.x.value, a.y.value, a.z.value)
            for a in phase.atoms]


def test_a_single_block_reads_with_nothing_said(tmp_path):
    """The positive arm: the file alone reads as it always did."""
    phase, skipped = _read(tmp_path, _ROCKSALT)
    assert skipped == []
    assert _sites(phase) == [("Ni1", "Ni", 0.0, 0.0, 0.0),
                             ("O1", "O", 0.5, 0.5, 0.5)]


@pytest.mark.parametrize("before, after", [
    ("data_global\n\n", ""),
    ("", "\ndata_trailer\n_audit_conform_dict_name  cif_core.dic\n"),
], ids=["empty block first", "audit-only block last"])
def test_a_nuclear_structure_beside_blocks_stating_nothing_reads(
        tmp_path, before, after):
    """The rule is not the magnetic arm's: an ordinary structure beside an
    empty or audit-only block reads exactly as the file alone, wherever the
    other block sits, and the skipped block is named."""
    reference, _ = _read(tmp_path, _ROCKSALT)
    phase, (skipped,) = _read(tmp_path, before + _ROCKSALT + after)
    assert _sites(phase) == _sites(reference)
    assert phase.space_group == reference.space_group
    assert phase.name == "rocksalt"
    assert "read from data_rocksalt" in skipped.message


def test_a_publication_block_beside_the_structure_keeps_the_refusal(tmp_path):
    """The control on the rule's reach: a block stating anything beyond
    ``_audit_`` items (here a journal's) is not skipped, so the file is refused
    as before.  The message now names the blocks and what the other one
    states, where it used to say the file was not a CIF; it keeps gemmi's
    "single data block expected", which callers match on."""
    text = ("data_global\n_journal_name_full  'Synthetic'\n"
            "_publ_section_title  'two blocks'\n\n" + _ROCKSALT)
    path = tmp_path / "publication.cif"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError) as refused:
        structure_from_cif(str(path))
    message = str(refused.value)
    assert "single data block expected, got 2" in message
    assert "the atom sites are in data_rocksalt" in message
    assert "data_global states _journal_name_full, _publ_section_title" in message
    assert "does not read as a CIF" not in message


def test_blocks_with_no_atom_sites_at_all_are_refused_naming_that(tmp_path):
    """Nothing to read: no block holds atom sites."""
    path = tmp_path / "none.cif"
    path.write_text("data_one\n_journal_name_full 'x'\n\ndata_two\n"
                    "_cell_length_a 4.2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no block holds atom sites"):
        structure_from_cif(str(path))


# --------------------------------------------------------------------------
# #2508: a file saved in Latin-1.  gemmi keeps a quoted value's bytes and
# decodes them as UTF-8 when it is asked for the value, so a file with an
# accented author name read or raised a bare UnicodeDecodeError by which
# value was asked for.
# --------------------------------------------------------------------------

_AUTHOR = "'Rodríguez, J.'"


def _outcome(tmp_path, text, encoding):
    """What reading ``text`` saved in ``encoding`` gives: the structure, or the refusal."""
    path = tmp_path / "encoded.cif"
    path.write_text(text, encoding=encoding)
    diagnostics: list = []
    try:
        phase = structure_from_cif(str(path), diagnostics=diagnostics).phases[0]
    except ValueError as exc:
        assert type(exc) is ValueError, repr(exc)  # not a bare UnicodeDecodeError
        assert str(path) in str(exc)
        return str(exc)
    return phase.model_dump(), [(d.code, d.message) for d in diagnostics]


@pytest.mark.parametrize("text, refused", [
    (f"data_global\n_audit_author_name {_AUTHOR}\n" + _ROCKSALT, None),
    (f"data_global\n_audit_author_address\n;\n{_AUTHOR}\n;\n" + _ROCKSALT, None),
    ("data_global\n_audit_creation_method x\n"
     + _ROCKSALT.replace("loop_", f"_chemical_name_common {_AUTHOR}\nloop_"), None),
    (f"data_global\n_publ_contact_author_name {_AUTHOR}\n" + _ROCKSALT,
     "data_global states _publ_contact_author_name"),
    (_ROCKSALT + f"_audit_author_name {_AUTHOR}\n" + _ROCKSALT.replace("rocksalt", "two"),
     "2 of them hold atom sites"),
    (_ROCKSALT + f"_publ_contact_author_name {_AUTHOR}\n", None),
], ids=["audit block", "audit text field", "the structure's own block",
        "publication block", "two structures", "one block"])
def test_a_latin_1_file_reads_as_its_utf_8_twin(tmp_path, text, refused):
    """#2508: the same structure, or the same refusal naming the blocks, in both encodings."""
    utf8 = _outcome(tmp_path, text, "utf-8")
    assert _outcome(tmp_path, text, "latin-1") == utf8
    assert refused in utf8 if refused else not isinstance(utf8, str)


def test_a_latin_1_byte_in_the_symbol_is_refused_naming_the_file(tmp_path):
    """The sibling in a one-block file: a value the reader itself asks for."""
    text = _ROCKSALT.replace("'F m -3 m'", "'F m -3 m í'")
    for encoding in ("utf-8", "latin-1"):
        assert "unrecognised space group" in _outcome(tmp_path, text, encoding)


def test_latin_1_labels_that_differ_in_one_accent_stay_two_labels(tmp_path):
    """A loop naming either site still finds it: neither byte is lost in the decoding."""
    text = (_ROCKSALT.replace("Ni1 Ni", "'Nié' Ni").replace("O1 O", "'Niè' O")
            + "loop_\n_atom_site_aniso_label\n"
            + "".join(f"_atom_site_aniso_U_{ij}\n" for ij in (11, 22, 33, 12, 13, 23))
            + "'Nié' 0.01 0.01 0.01 0 0 0\n'Niè' 0.02 0.02 0.02 0 0 0\n")
    utf8 = _outcome(tmp_path, text, "utf-8")
    assert not isinstance(utf8, str), utf8
    assert _outcome(tmp_path, text, "latin-1") == utf8


@pytest.mark.parametrize("encoding", ["utf-8", "latin-1"])
def test_a_gzipped_cif_reads_as_the_plain_file_does(tmp_path, encoding):
    """gemmi opens ``.cif.gz`` by itself; its compressed bytes are not a Latin-1 text."""
    text = f"data_global\n_audit_author_name {_AUTHOR}\n" + _ROCKSALT
    path = tmp_path / "blocks.cif.gz"
    path.write_bytes(gzip.compress(text.encode(encoding)))
    assert structure_from_cif(str(path)).phases[0] == _read(tmp_path, text)[0]
