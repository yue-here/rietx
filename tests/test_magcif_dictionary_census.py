"""Every item ``cif_mag.dic`` defines has a stance in the magCIF reader.

:mod:`rietx.crystallography.magcif` promises that "which tags does rietx know?"
is answerable as a list, and that a magnetic item the reader has no model for is
named, never dropped.  The fixture scan in ``test_magcif.py`` (section 8) checks
that promise against the tags the shipped files happen to carry; this file checks
it against the whole vocabulary, the item list of the vendored COMCIFS magnetic
dictionary (``tests/data/cif_dictionaries/cif_mag.dic``, version 0.9.9,
2026-07-16).

A stance is exactly one of:

* taken: in ``READ_TAGS`` or ``WRITTEN_TAGS`` (the two overlap by design, so
  they count as one stance);
* read past on purpose: in ``IGNORED_TAGS``, with its reason;
* refused by name: under a ``REFUSED_TAGS`` or ``DRAFT_TAGS`` prefix, or a
  ``REFUSED_SPELLINGS`` item (refused where it may be the file's only statement
  of the BNS setting transform, read past beside ``transform_BNS_Pp_abc``; a
  ``_space_group_magn_transforms`` loop whose every row's ``.source`` names
  ``OG`` or ``data_block_CURRENT`` is read past too, and those rows' stance is
  :data:`OPEN_TRANSFORM_SOURCES` below);
* open: in :data:`OPEN_ITEMS` below, which names what the reader does with the
  item today and who owns the call.  An open item has no stance in ``src/`` yet;
  listing it here is what keeps it from being forgotten.

The expected count is the dictionary's own: 197 frames, of which 179 define an
item.  The other 18 are the data block's own items, one head category, 13 loop
categories and 3 set categories, and a category is not something a file can
state a value for.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from rietx.crystallography import magcif
from rietx.crystallography.cif import structure_from_cif
from tests.cif_dictionary import DICTIONARY_DIR, read_frames
from tests.test_magcif import _IONS, _fixture

_DICTIONARY = DICTIONARY_DIR / "cif_mag.dic"

_K_NONZERO = ("other owner: the reader for a magnetic supercell stated in its "
              "parent cell (k != 0), which decides these with the OG setting "
              "and the vector forms of the moment")

#: Dictionary items with no stance in ``src/`` yet, each with what the reader
#: does with it today.  An entry leaves this table when the item gets a stance
#: in :mod:`rietx.crystallography.magcif`; the census fails while an item sits
#: in both.
OPEN_ITEMS: dict[str, str] = {
    # which group, and which structure, of a block a row belongs to
    **{tag: ("awaiting a design call: read past without a word; a block that "
             "states two groups or two structures reads as one, every row "
             "taken whichever its key names")
       for tag in ("_space_group_magn.id",
                   "_space_group_symop_magn_operation.space_group_magn_id",
                   "_space_group_symop_magn_centering.space_group_magn_id",
                   "_structure.space_group_magn_id",
                   "_atom_site_moment.structure_id")},
    # the OG setting and the vector forms of the moment
    "_space_group_magn.OG_wavevector_kxkykz": _K_NONZERO,
    "_space_group_magn.transform_OG_Pp": _K_NONZERO,
    "_space_group_magn.transform_OG_Pp_abc": _K_NONZERO,
    "_space_group_symop_magn_OG_centering.description": _K_NONZERO,
    "_space_group_symop_magn_OG_centering.id": _K_NONZERO,
    "_space_group_symop_magn_OG_centering.space_group_magn_id": _K_NONZERO,
    "_space_group_symop_magn_OG_centering.xyz": _K_NONZERO,
    "_atom_site_moment.Cartn": _K_NONZERO,
    "_atom_site_moment.Cartn_su": _K_NONZERO,
    "_atom_site_moment.crystalaxis": _K_NONZERO,
    "_atom_site_moment.crystalaxis_su": _K_NONZERO,
}

#: The same for a ``_space_group_magn_transforms`` row by its ``.source``: a
#: row :data:`magcif.TRANSFORM_SOURCES_READ_PAST` reads past that states a
#: setting the reader has no stance on yet.  An ``OG`` row states what
#: ``transform_OG_Pp_abc`` states, so it is open for the same owner, and the
#: two spellings move together.  A ``data_block_CURRENT`` row is the identity
#: and states no setting, so it is not listed.
OPEN_TRANSFORM_SOURCES: dict[str, str] = {
    "OG": _K_NONZERO,
}


def _dictionary_items(path: Path = _DICTIONARY) -> list[str]:
    """The ``_definition.id`` of every frame that defines an item.

    A frame whose scope is ``Category`` (or whose class is ``Head``, ``Loop``
    or ``Set``) defines a category, not an item, and the data block's own
    entry (key ``""``) carries no ``_definition.id``.
    """
    items = []
    for frame in read_frames(path).values():
        did = (frame.get("_definition.id") or [None])[0]
        scope = str((frame.get("_definition.scope") or ["Item"])[0] or "Item")
        cls = str((frame.get("_definition.class") or [""])[0] or "")
        if (not did or scope.lower() == "category"
                or cls.lower() in ("head", "loop", "set")):
            continue
        items.append(did)
    return items


def _stances(item: str, *, read=None, written=None, ignored=None,
             refused=None, draft=None, spellings=None,
             open_items=None) -> list[str]:
    """Every stance ``item`` has; the census asks for exactly one.

    The keyword arguments replace one list for the removal arm; by default
    each is the module's own.
    """
    read = magcif.READ_TAGS if read is None else read
    written = magcif.WRITTEN_TAGS if written is None else written
    ignored = magcif.IGNORED_TAGS if ignored is None else ignored
    refused = magcif.REFUSED_TAGS if refused is None else refused
    draft = magcif.DRAFT_TAGS if draft is None else draft
    spellings = magcif.REFUSED_SPELLINGS if spellings is None else spellings
    open_items = OPEN_ITEMS if open_items is None else open_items
    low = item.lower()
    found = []
    if low in {t.lower() for t in (*read, *written)}:
        found.append("taken")
    if low in {t.lower() for t, _why in ignored}:
        found.append("ignored")
    if any(low.startswith(p.lower()) for p, _what in refused):
        found.append("refused")
    if any(low.startswith(p.lower()) for p, _what in draft):
        found.append("draft")
    # whole items, not prefixes: transform_BNS_Pp is a prefix of the read
    # transform_BNS_Pp_abc
    if low in {t.lower() for t, _what in spellings}:
        found.append("spelling")
    if low in {t.lower() for t in open_items}:
        found.append("open")
    return found


def test_the_census_counts_the_frames_that_define_an_item():
    """The dictionary's own count: 197 frames, 179 of them items.

    A census over every frame would ask a stance of 17 categories and the
    block header, which no file can state a value for.
    """
    frames = read_frames(_DICTIONARY)
    items = _dictionary_items()
    assert len(frames) == 197
    assert len(items) == 179
    assert len({i.lower() for i in items}) == 179


def test_every_dictionary_item_has_exactly_one_stance():
    """The census itself: each of the 179 items is taken, read past with a
    reason, refused by name, or listed open with its owner, and in only one."""
    none, several = [], {}
    for item in _dictionary_items():
        found = _stances(item)
        if not found:
            none.append(item)
        elif len(found) > 1:
            several[item] = found
    assert not none, (
        f"{len(none)} cif_mag.dic items have no stance in "
        f"rietx.crystallography.magcif and are not listed open here, so a "
        f"file stating one has it dropped in silence: {sorted(none)}")
    assert not several, f"items with more than one stance: {several}"


def test_the_open_table_names_dictionary_items_only():
    """An open entry that is not a dictionary item is a typo the census would
    never notice; every entry says what happens today."""
    items = {i.lower() for i in _dictionary_items()}
    assert not {t for t in OPEN_ITEMS if t.lower() not in items}
    assert all(len(why) > 40 for why in OPEN_ITEMS.values())


@pytest.mark.parametrize("which", ["read", "written", "ignored"])
def test_removing_any_named_item_fails_the_census(which):
    """The removal arm: drop any one dictionary item from a named list and the
    census reports it unplaced.  A census that passed with an item removed
    would be checking nothing."""
    items = {i.lower(): i for i in _dictionary_items()}
    source = {"read": magcif.READ_TAGS, "written": magcif.WRITTEN_TAGS,
              "ignored": magcif.IGNORED_TAGS}[which]
    tags = [t if isinstance(t, str) else t[0] for t in source]
    checked = 0
    for tag in tags:
        if tag.lower() not in items:
            continue
        # an item both read and written keeps its stance through the other
        # list; remove it from both so the arm tests the census, not the overlap
        kwargs = {which: [t for t in source
                          if (t if isinstance(t, str) else t[0]) != tag]}
        if which in ("read", "written"):
            kwargs["read"] = [t for t in magcif.READ_TAGS if t != tag]
            kwargs["written"] = [t for t in magcif.WRITTEN_TAGS if t != tag]
        assert _stances(items[tag.lower()], **kwargs) == [], tag
        checked += 1
    assert checked >= 4


def test_removing_a_refusal_prefix_fails_the_census():
    """The same arm for the prefixes: the superspace operator list's items are
    placed only by ``_space_group_symop_magn_ssg``."""
    item = "_space_group_symop_magn_ssg_operation.algebraic"
    assert item.lower() in {i.lower() for i in _dictionary_items()}
    assert _stances(item) == ["refused"]
    refused = [(p, w) for p, w in magcif.REFUSED_TAGS
               if p != "_space_group_symop_magn_ssg"]
    assert _stances(item, refused=refused) == []


def test_an_ignored_item_is_neither_taken_nor_written_and_says_why():
    """An ignored item is not also claimed as read, and is never one the
    writer emits (a field written and not read back is lost on the next round
    trip); each carries its reason."""
    ignored = {tag for tag, _why in magcif.IGNORED_TAGS}
    assert len(ignored) == len(magcif.IGNORED_TAGS)
    assert not ignored & set(magcif.READ_TAGS)
    assert not ignored & set(magcif.WRITTEN_TAGS)
    assert all(len(why) > 40 for _tag, why in magcif.IGNORED_TAGS)


def test_no_link_to_a_group_or_a_structure_is_called_harmless():
    """A dictionary item linked to another item's key says which group or which
    structure of a block its row belongs to.  A block may state two, and the
    reader takes every row, so reading the link past changes what is built: it
    has a stance other than ignored, and so has the key it names."""
    links = {}
    for frame in read_frames(_DICTIONARY).values():
        target = (frame.get("_name.linked_item_id") or [None])[0]
        if target:
            links[frame["_definition.id"][0].lower()] = target.lower()
    assert links["_atom_site_moment.structure_id"] == "_atom_site.structure_id"
    keys = {t for t in links.values() if t.endswith(".id") or t.endswith("_id")}
    ignored = {tag.lower() for tag, _why in magcif.IGNORED_TAGS}
    assert not ignored & (set(links) | keys)


@pytest.mark.parametrize("extra", [
    '_space_group_magn.name_UNI "P 6_3 c m"',
    '_space_group_magn.point_group_name_H-M "6mm"',
])
def test_a_group_name_read_past_changes_nothing_that_is_built(tmp_path, extra):
    """A magCIF carrying another notation of its own group reads to the same
    phase, with the same diagnostics, as the file without it."""
    base = _fixture(tmp_path, "YMnO3")
    text = base.read_text(encoding="utf-8")
    with_name = tmp_path / "with_name.mcif"
    with_name.write_text(text + f"\n{extra}\n", encoding="utf-8")
    seen: dict[str, list] = {"base": [], "with": []}
    plain = structure_from_cif(str(base), moment_ions=_IONS["YMnO3"],
                               diagnostics=seen["base"])
    named = structure_from_cif(str(with_name), moment_ions=_IONS["YMnO3"],
                               diagnostics=seen["with"])
    assert named.model_dump(mode="json") == plain.model_dump(mode="json")
    assert ([d.code for d in seen["with"]] == [d.code for d in seen["base"]])


def test_removing_a_superspace_prefix_or_a_spelling_fails_the_census():
    """The removal arm for the two stances the superspace-group items and the
    BNS-transform spellings took: each item is placed by its own entry only."""
    for item, prefix in (("_space_group_magn.ssg_name", "_space_group_magn.ssg"),
                         ("_space_group_magn_ssg_transforms.Pp_superspace",
                          "_space_group_magn_ssg")):
        assert _stances(item) == ["refused"]
        refused = [(p, w) for p, w in magcif.REFUSED_TAGS if p != prefix]
        assert _stances(item, refused=refused) == [], item
    for tag, _what in magcif.REFUSED_SPELLINGS:
        assert _stances(tag) == ["spelling"], tag
        spellings = [(t, w) for t, w in magcif.REFUSED_SPELLINGS if t != tag]
        assert _stances(tag, spellings=spellings) == [], tag
    # the read spelling keeps exactly its own stance: a prefix match on
    # transform_BNS_Pp would have given it two
    assert _stances("_space_group_magn.transform_BNS_Pp_abc") == ["taken"]


def _source_stances(source: str, *, read_past=None, open_sources=None
                    ) -> list[str]:
    """Every stance a ``_space_group_magn_transforms`` row sourced ``source``
    has: ``refused``, ``identity`` (read past, stating no setting) or
    ``open``; the census asks for exactly one."""
    read_past = (magcif.TRANSFORM_SOURCES_READ_PAST if read_past is None
                 else read_past)
    open_sources = OPEN_TRANSFORM_SOURCES if open_sources is None else open_sources
    low = source.lower()
    if low not in {s.lower() for s, _why in read_past}:
        return ["refused"]
    found = []
    if low == "data_block_current":
        found.append("identity")
    if low in {s.lower() for s in open_sources}:
        found.append("open")
    return found


def test_every_transform_source_has_exactly_one_stance():
    """The census one level down, for the loop's rows: each value
    ``cif_mag.dic`` enumerates for ``_space_group_magn_transforms.source``
    refuses, is the identity, or is listed open with its owner; an ``OG`` row
    has ``transform_OG_Pp_abc``'s stance, and every source read past is one
    the dictionary enumerates.  Removing ``OG`` from the open table leaves it
    unplaced (the removal arm)."""
    frame = read_frames(_DICTIONARY)["space_group_magn_transforms.source"]
    states = [str(v) for v in frame["_enumeration_set.state"]]
    assert sorted(s.lower() for s in states) == ["bns", "data_block_current",
                                                 "og"]
    stances = {s: _source_stances(s) for s in states}
    assert stances == {"data_block_CURRENT": ["identity"], "BNS": ["refused"],
                       "OG": ["open"]}
    assert (OPEN_TRANSFORM_SOURCES["OG"]
            == OPEN_ITEMS["_space_group_magn.transform_OG_Pp_abc"])
    assert ({s.lower() for s, _why in magcif.TRANSFORM_SOURCES_READ_PAST}
            <= {s.lower() for s in states})
    assert all(len(why) > 40
               for _s, why in magcif.TRANSFORM_SOURCES_READ_PAST)
    assert _source_stances("OG", open_sources={}) == []


# ---------------------------------------------------------------------------
# what the three families do to a file
# ---------------------------------------------------------------------------

def _hexagonal(tmp_path, rows, tags, name="YMnO3"):
    """YMnO3 (120-degree axes, so a Cartesian su mixes into two components)
    with its moment loop replaced."""
    from tests.test_magcif import _moment_loop
    loop = _moment_loop(rows, tags=tags)
    path = _fixture(tmp_path, "YMnO3", moment_loop=loop)
    return path.rename(tmp_path / f"{name}.mcif")


def _moment(path, diagnostics=None):
    read = structure_from_cif(str(path), moment_ions=_IONS["YMnO3"],
                              diagnostics=diagnostics)
    return [a.moment for a in read.phases[0].atoms if a.moment][0]


def test_a_cartesian_su_column_reads_as_the_same_su_written_inline(tmp_path):
    """``Cartn_*_su`` is the dictionary's own spelling of the su that
    ``0.0000(3)`` writes inline, and the two read to one result: the same
    propagated crystal-axis esds and the same diagnostics."""
    inline = _hexagonal(tmp_path, [("Mn1", "0.0000(3)", "2.9098(5)", "0.0000")],
                        ("Cartn_x", "Cartn_y", "Cartn_z"), name="inline")
    column = _hexagonal(tmp_path, [("Mn1", "0.0000", "2.9098", "0.0000",
                                    "0.0003", "0.0005", ".")],
                        ("Cartn_x", "Cartn_y", "Cartn_z", "Cartn_x_su",
                         "Cartn_y_su", "Cartn_z_su"), name="column")
    seen: dict[str, list] = {"inline": [], "column": []}
    one = _moment(inline, seen["inline"])
    two = _moment(column, seen["column"])
    assert one.crystalaxis_x.stderr is not None       # the positive arm
    assert two.model_dump(mode="json") == one.model_dump(mode="json")
    assert ([d.code for d in seen["column"]]
            == [d.code for d in seen["inline"]])


def test_a_su_written_both_ways_must_agree(tmp_path):
    """Written inline and in the column, one su is stated twice; agreeing,
    the file reads, and disagreeing it is refused naming both, in the
    Cartesian form as the crystal-axis form always was."""
    tags = ("Cartn_x", "Cartn_y", "Cartn_z", "Cartn_x_su")
    same = _hexagonal(tmp_path, [("Mn1", "0.0000(3)", "2.9098(5)", "0.0000",
                                  "0.0003")], tags, name="same")
    assert _moment(same).crystalaxis_x.stderr is not None
    other = _hexagonal(tmp_path, [("Mn1", "0.0000(3)", "2.9098(5)", "0.0000",
                                   "0.0009")], tags, name="other")
    with pytest.raises(magcif.MagCifError,
                       match=r"Cartn_x = '0.0000\(3\)'.*Cartn_x_su = '0.0009'"):
        _moment(other)


_ROUNDED_SU = {
    # form: (tags, row with the su inline, the same row with the su alone in
    # its column, the same row with a column the inline su does not round)
    "cartesian": (("Cartn_x", "Cartn_y", "Cartn_z", "Cartn_y_su"),
                  ("Mn1", "0.0000", "2.9098(5)", "0.0000", "0.00054"),
                  ("Mn1", "0.0000", "2.9098", "0.0000", "0.00054"),
                  "0.00061"),
    "crystal-axis": (("crystalaxis_x", "crystalaxis_y", "crystalaxis_z",
                      "crystalaxis_x_su"),
                     ("Mn1", "1.50(5)", "3.00", "0.0", "0.054"),
                     ("Mn1", "1.50", "3.00", "0.0", "0.054"),
                     "0.061"),
    "spherical": (("spherical_modulus", "spherical_polar",
                   "spherical_azimuthal", "spherical_modulus_su"),
                  ("Mn1", "2.910(5)", "90.0", "90.0", "0.0054"),
                  ("Mn1", "2.910", "90.0", "90.0", "0.0054"),
                  "0.0061"),
}


@pytest.mark.parametrize("form", _ROUNDED_SU)
def test_an_inline_su_that_is_the_rounding_of_the_column_agrees(tmp_path, form):
    """``2.9098(5)`` is the rounding of ``0.00054`` to the last digit the inline
    form can print, so the two agree: the file reads, to the column's value.  A
    column the inline su does not round to (a real difference) is still
    refused, in all three forms."""
    tags, inline, column_only, other = _ROUNDED_SU[form]
    seen: dict[str, list] = {"both": [], "column": []}
    both = _moment(_hexagonal(tmp_path, [inline], tags, name="both"),
                   seen["both"])
    only = _moment(_hexagonal(tmp_path, [column_only], tags, name="column"),
                   seen["column"])
    assert both.model_dump(mode="json") == only.model_dump(mode="json")
    assert ([d.code for d in seen["both"]]
            == [d.code for d in seen["column"]])
    differ = _hexagonal(tmp_path, [(*inline[:-1], other)], tags, name="differ")
    with pytest.raises(magcif.MagCifError, match="the two disagree"):
        _moment(differ)


def test_a_spherical_su_column_is_reported_as_the_inline_su_is(tmp_path):
    """The spherical form's su is not propagated, inline or in a column, and
    ``CIF_MAGNETIC_SPHERICAL_ESD_NOT_STORED`` names it either way, so a
    component's ``stderr=None`` does not read as "not refined"."""
    inline = _hexagonal(tmp_path, [("Mn1", "2.910(5)", "90.0(3)", "90.0")],
                        ("spherical_modulus", "spherical_polar",
                         "spherical_azimuthal"), name="inline")
    column = _hexagonal(tmp_path, [("Mn1", "2.910", "90.0", "90.0",
                                    "0.005", "0.3", ".")],
                        ("spherical_modulus", "spherical_polar",
                         "spherical_azimuthal", "spherical_modulus_su",
                         "spherical_polar_su", "spherical_azimuthal_su"),
                        name="column")
    seen: dict[str, list] = {"inline": [], "column": []}
    one = _moment(inline, seen["inline"])
    two = _moment(column, seen["column"])
    assert two.model_dump(mode="json") == one.model_dump(mode="json")
    assert ([d.code for d in seen["column"]]
            == [d.code for d in seen["inline"]])
    (named,) = [d for d in seen["column"]
                if d.code == "CIF_MAGNETIC_SPHERICAL_ESD_NOT_STORED"]
    assert "spherical_modulus_su = 0.005" in named.message
    assert "spherical_polar_su = 0.3" in named.message
    assert "azimuthal" not in named.message        # no su, nothing dropped


_SUPERSPACE = {
    "_space_group_magn.ssg_name": "\"P6_3cm.1'(0,0,g)0000\"",
    "_space_group_magn.ssg_number": "185.1.13.1.m197.1",
    "_space_group_magn_ssg_transforms.id": "1",
    "_space_group_magn_ssg_transforms.Pp_superspace": "'a1,a2,a3,a4;0,0,0,0'",
    "_space_group_magn_ssg_transforms.Pp": "'[[1 0 0 0][0 1 0 0][0 0 1 0][0 0 0 1]]'",
    "_space_group_magn_ssg_transforms.source": "BNS",
    "_space_group_magn_ssg_transforms.description": "'a superspace setting'",
    "_space_group_magn_ssg_transforms.space_group_magn_id": "1",
}


@pytest.mark.parametrize("tag", [*_SUPERSPACE,
                                 "_space_group_magn_ssg_number",
                                 "_Space_Group_Magn.SSG_number"])
def test_a_commensurate_file_naming_a_superspace_group_is_refused(tmp_path,
                                                                  tag):
    """A file stating a superspace group and no modulation says its structure
    is a section of a modulated one while its operator loops state a
    commensurate one.  Refused, naming the file and the item, in either
    spelling and in any case; without the item the same file reads."""
    base = _fixture(tmp_path, "YMnO3")
    _moment(base)                                  # the positive arm
    value = _SUPERSPACE.get(tag, _SUPERSPACE["_space_group_magn.ssg_number"])
    bad = tmp_path / "ssg.mcif"
    bad.write_text(base.read_text(encoding="utf-8") + f"\n{tag} {value}\n",
                   encoding="utf-8")
    with pytest.raises(magcif.MagCifError) as err:
        _moment(bad)
    message = str(err.value)
    assert str(bad) in message and tag in message
    assert "states no modulation" in message


def test_a_superspace_group_beside_a_modulation_is_refused_as_modulated(
        tmp_path):
    """With a modulation item present the file is a modulated structure and
    is refused as one, the superspace group named beside it."""
    base = _fixture(tmp_path, "YMnO3")
    bad = tmp_path / "modulated.mcif"
    bad.write_text(base.read_text(encoding="utf-8")
                   + "\n_space_group_magn.ssg_number 185.1.13.1.m197.1\n"
                   + "_cell_wave_vector.seq_id 1\n", encoding="utf-8")
    with pytest.raises(magcif.MagCifError,
                       match=r"states a modulated magnetic structure.*"
                             r"_space_group_magn\.ssg\*"):
        _moment(bad)


#: The modulated-structures dictionary's (``cif_ms.dic``) statements that a
#: structure is modulated, each with a value that says so (issue #1450).
_CALLED_MODULATED = {
    "_space_group_ssg_name": r"'P63cm(00\g)000'",
    "_space_group_ssg_name_IT": r"'P63cm(00\g)000'",
    "_SPACE_GROUP_SSG_WJJ_CODE": "P.1",
    "_space_group_symop_ssg_operation_algebraic": "x1,x2,x3,x4",
    "_cell_modulation_dimension": "1",
    "_cell.modulation_dimension": "2",
}


@pytest.mark.parametrize("looped", [False, True], ids=["item", "loop"])
@pytest.mark.parametrize("tag", _CALLED_MODULATED)
def test_a_magnetic_file_called_modulated_is_refused_by_the_tag(tmp_path, tag, looped):
    """Issue #1450: such a file read as commensurate with nothing said.  The
    same item with no value, or a modulation dimension of 0, reads as the file
    without it, with the same diagnostics."""
    without = _read_with_codes(_cr2wo6(tmp_path, "", "without"))

    def stating(value: str, name: str):
        return _cr2wo6(tmp_path, f"loop_\n{tag}\n{value}\n" if looped
                       else f"{tag} {value}", name)

    path = stating(_CALLED_MODULATED[tag], "stated")
    with pytest.raises(magcif.MagCifError) as err:
        _read_cr2wo6(path)
    assert (f"{path} calls its structure modulated ({tag}) and states no "
            f"modulation item") in str(err.value)
    silent = ["?", ".", "'?'"]
    if "dimension" in tag:
        silent += ["0", "'0'"]
    for k, value in enumerate(silent):
        assert _read_with_codes(stating(value, f"silent{k}")) == without, value


def test_a_modulation_dimension_of_no_number_is_refused(tmp_path):
    """Only 0 says the structure is not modulated."""
    for value in ("one", "-1", "1(1)"):
        with pytest.raises(magcif.MagCifError, match="calls its structure modulated"):
            _read_cr2wo6(_cr2wo6(tmp_path, f"_cell_modulation_dimension {value}", "odd"))


def test_a_magnetic_composite_is_refused(tmp_path):
    """The cell is as wrong for a magnetic file as for a nuclear one."""
    path = _cr2wo6(tmp_path, "_cell_subsystems_number 2", "composite")
    with pytest.raises(ValueError, match="composite crystal of 2 subsystems"):
        _read_cr2wo6(path)


_TRANSFORM_LINE = "_space_group_magn.transform_BNS_Pp_abc  'b,-a,c;0,0,0'"
_SPELLINGS = {
    "_space_group_magn.transform_BNS_Pp":
        "'[[0 1 0 0][-1 0 0 0][0 0 1 0][0 0 0 1]]'",
    "_space_group_magn_transforms.id": "1",
    "_space_group_magn_transforms.Pp": "'[[0 1 0][-1 0 0][0 0 1]]'",
    "_space_group_magn_transforms.Pp_abc": "'b,-a,c;0,0,0'",
    "_space_group_magn_transforms.source": "BNS",
    "_space_group_magn_transforms.description": "'the BNS setting'",
    "_space_group_magn_transforms.space_group_magn_id": "1",
}


def _cr2wo6(tmp_path, replacement: str, name: str):
    from tests.test_magcif import _CR2WO6, _magcif
    path = _magcif(tmp_path, "Cr2WO6", **_CR2WO6)
    text = path.read_text(encoding="utf-8")
    assert text.count(_TRANSFORM_LINE) == 1
    out = tmp_path / f"{name}.mcif"
    out.write_text(text.replace(_TRANSFORM_LINE, replacement),
                   encoding="utf-8")
    return out


def _read_cr2wo6(path):
    return structure_from_cif(str(path), moment_ions=_IONS["Cr2WO6"])


def _read_with_codes(path):
    seen: list = []
    read = structure_from_cif(str(path), moment_ions=_IONS["Cr2WO6"],
                              diagnostics=seen)
    return read.model_dump(mode="json"), [d.code for d in seen]


@pytest.mark.parametrize("tag", [*_SPELLINGS,
                                 "_space_group_magn_transform_BNS_Pp",
                                 "_SPACE_GROUP_MAGN_TRANSFORMS.PP_ABC"])
def test_a_bns_transform_only_in_a_spelling_not_read_is_refused(tmp_path, tag):
    """The BNS transform is read from ``transform_BNS_Pp_abc`` alone.  A file
    whose only statement of a setting transform is one of the dictionary's
    other spellings is refused, naming the file, the item and the spelling
    that reads; read past it would leave ``setting=None`` and a rewrite stating
    no transform.  Beside ``transform_BNS_Pp_abc`` the same item is read past:
    the file reads to the same phase and the same diagnostics as with
    ``transform_BNS_Pp_abc`` alone."""
    stated_path = _cr2wo6(tmp_path, _TRANSFORM_LINE, "stated")
    stated = _read_with_codes(stated_path)
    assert stated[0]["phases"][0]["magnetic_symmetry"]["setting"] == \
        "b,-a,c;0,0,0"
    value = _SPELLINGS.get(tag) or _SPELLINGS.get(
        "_space_group_magn.transform_BNS_Pp" if "BNS" in tag
        else "_space_group_magn_transforms.Pp_abc")
    alone = _cr2wo6(tmp_path, f"{tag}  {value}", "alone")
    with pytest.raises(magcif.MagCifError) as err:
        _read_cr2wo6(alone)
    message = str(err.value)
    assert str(alone) in message and tag in message
    assert "_space_group_magn.transform_BNS_Pp_abc" in message
    beside = _cr2wo6(tmp_path, f"{_TRANSFORM_LINE}\n{tag}  {value}", "beside")
    assert _read_with_codes(beside) == stated


def test_the_transforms_loop_is_refused_naming_every_column(tmp_path):
    """The dictionary's own example shape: a loop of transforms, one row
    sourced BNS, with no ``transform_BNS_Pp_abc``.  Each of its columns is
    named; the same loop beside ``transform_BNS_Pp_abc`` reads."""
    loop = ("loop_\n_space_group_magn_transforms.id\n"
            "_space_group_magn_transforms.Pp_abc\n"
            "_space_group_magn_transforms.source\n"
            "1 'b,-a,c;0,0,0' BNS\n")
    path = _cr2wo6(tmp_path, loop, "loop")
    with pytest.raises(magcif.MagCifError) as err:
        _read_cr2wo6(path)
    for column in ("id", "Pp_abc", "source"):
        assert f"_space_group_magn_transforms.{column}" in str(err.value)
    beside = _cr2wo6(tmp_path, f"{_TRANSFORM_LINE}\n{loop}", "loop_beside")
    assert (_read_with_codes(beside)
            == _read_with_codes(_cr2wo6(tmp_path, _TRANSFORM_LINE, "stated")))


@pytest.mark.parametrize("value", ["?", ".", "?   # not known"])
@pytest.mark.parametrize("tags", [
    ("_space_group_magn.ssg_name",),
    ("_space_group_magn.ssg_number", "_space_group_magn.ssg_name"),
    ("_SPACE_GROUP_MAGN_SSG_NUMBER",),
    ("_space_group_magn.transform_BNS_Pp",),
    ("_space_group_magn_transforms.Pp_abc", "_space_group_magn_transforms.source"),
], ids=lambda t: t[0])
def test_an_item_written_unknown_or_inapplicable_states_nothing(tmp_path, tags, value):
    """A CIF template lists items it has no value for as ``?`` or ``.``.  Those
    name no superspace group and state no transform, so the file reads as the
    same file without them does, on main and here; the tests above are the
    positive arm, the same items with a value."""
    without = _read_with_codes(_cr2wo6(tmp_path, "", "without"))
    lines = "\n".join(f"{tag}  {value}" for tag in tags)
    assert _read_with_codes(_cr2wo6(tmp_path, lines, "placeholder")) == without


def test_a_superspace_number_beside_an_unknown_name_is_still_refused(tmp_path):
    """One item with a value is a statement, and the refusal names it alone."""
    path = _cr2wo6(tmp_path, "_space_group_magn.ssg_name  ?\n"
                   "_space_group_magn.ssg_number  185.1.13.1.m197.1", "one")
    with pytest.raises(magcif.MagCifError, match="names a magnetic superspace group") as err:
        _read_cr2wo6(path)
    assert "_space_group_magn.ssg_number" in str(err.value)
    assert "ssg_name" not in str(err.value)


@pytest.mark.parametrize("value", ["?", "."])
@pytest.mark.parametrize("tag", [
    "_space_group_magn.ssg_name",
    "_space_group_magn.ssg_number",
    "_space_group_magn_ssg_name",
    "_space_group_magn.transform_BNS_Pp",
], ids=str)
def test_an_unknown_value_on_the_next_line_states_nothing(tmp_path, tag, value):
    """CIF allows an item's value on the line after its tag, so whether an item
    states anything is decided from the parsed value, not from the tag's line.
    The positive arm: the same layout with a value is still refused."""
    without = _read_with_codes(_cr2wo6(tmp_path, "", "without"))
    assert _read_with_codes(_cr2wo6(tmp_path, f"{tag}\n{value}",
                                    "next_line")) == without
    stated = _cr2wo6(tmp_path, f"{tag}\n{_SPELLINGS.get(tag, _SUPERSPACE['_space_group_magn.ssg_number'])}",
                     "next_line_stated")
    with pytest.raises(magcif.MagCifError):
        _read_cr2wo6(stated)


@pytest.mark.parametrize("prefix, columns", [
    ("_space_group_magn_transforms.", ("id", "Pp_abc", "source")),
    ("_space_group_magn_transforms_", ("id", "Pp_abc", "source")),
    ("_space_group_magn_ssg_transforms.", ("id", "Pp_superspace", "source")),
], ids=["dotted", "flat", "superspace"])
@pytest.mark.parametrize("row", ["? ? ?", ". . .", "? . ?"])
def test_a_loop_whose_only_row_is_unknown_states_nothing(tmp_path, prefix,
                                                         columns, row):
    """A template's loop with one row of ``?`` states no transform and names no
    superspace group: the file reads as it does without the loop.  The positive
    arm is the loop with a stated row, above and below."""
    without = _read_with_codes(_cr2wo6(tmp_path, "", "without"))
    loop = ("loop_\n" + "".join(f"{prefix}{c}\n" for c in columns)
            + f"{row}\n")
    assert _read_with_codes(_cr2wo6(tmp_path, loop, "unknown_row")) == without
    stated = loop + "2 'b,-a,c;0,0,0' BNS\n"
    with pytest.raises(magcif.MagCifError):
        _read_cr2wo6(_cr2wo6(tmp_path, stated, "stated_row"))


@pytest.mark.parametrize("tag, value", [
    ("_space_group_magn.ssg_name", "'P(0,0,g)'"),
    ("_space_group_magn.ssg_number", "185.1.13.1.m197.1"),
])
def test_an_item_second_on_its_line_is_seen(tmp_path, tag, value):
    """An item written after another on the same line is as stated as one on
    a line of its own: the superspace group is named, and the file is refused."""
    path = _cr2wo6(tmp_path, f"{_TRANSFORM_LINE}  {tag} {value}", "second")
    with pytest.raises(magcif.MagCifError,
                       match="names a magnetic superspace group") as err:
        _read_cr2wo6(path)
    assert tag in str(err.value)


@pytest.mark.parametrize("value", ["'?'", '"."', "'.'", ";\n;"])
@pytest.mark.parametrize("tag", ["_space_group_magn.ssg_name",
                                 "_space_group_magn.transform_BNS_Pp"])
def test_a_quoted_unknown_or_an_empty_text_field_states_nothing(
        tmp_path, tag, value):
    """``transform_BNS_Pp_abc`` written ``'?'`` already reads as no setting
    (:func:`~rietx.crystallography.magcif._value` unquotes before it looks),
    so the items beside it say the same of the same token."""
    sep = "" if value.startswith(";") else "  "
    text = f"{tag}{sep}{value}" if not value.startswith(";") else f"{tag}\n{value}"
    without = _read_with_codes(_cr2wo6(tmp_path, "", "without"))
    assert _read_with_codes(_cr2wo6(tmp_path, text, "token")) == without


def _transforms_loop(rows, columns=("id", "Pp_abc", "source"),
                     prefix="_space_group_magn_transforms."):
    return ("loop_\n" + "".join(f"{prefix}{c}\n" for c in columns)
            + "".join(" ".join(row) + "\n" for row in rows))


_OG_ROW = ("'a/2,b,c;0,0,0'", "OG")
_BNS_PP = "'b,-a,c;0,0,0'"

#: One loop per kind of row, and the rows the refusal names (``None``: the
#: loop is read past).
_ROW_KINDS = {
    # quoted, as cif_mag.dic's example writes it: bare, data_ opens a block
    "identity": ([("1", "'a,b,c;0,0,0'", "'data_block_CURRENT'")], None),
    "OG": ([("1", *_OG_ROW)], None),
    "OG and identity, any case": (
        [("1", "'a/2,b,c;0,0,0'", "og"),
         ("2", "'a,b,c;0,0,0'", "'Data_Block_Current'")], None),
    "BNS": ([("1", _BNS_PP, "BNS")], ["id 1 (source BNS)"]),
    "source .": ([("1", _BNS_PP, ".")], ["id 1 (no source)"]),
    "source ?": ([("1", _BNS_PP, "?")], ["id 1 (no source)"]),
    "OG and BNS": ([("1", *_OG_ROW), ("2", _BNS_PP, "BNS")],
                   ["id 2 (source BNS)"]),
    "another data block": ([("1", "'a/2,b,c;0,0,0'", "'data_block_205763'")],
                           ["id 1 (source data_block_205763)"]),
}


@pytest.mark.parametrize("flat", [False, True], ids=["dotted", "flat"])
@pytest.mark.parametrize("kind", [*_ROW_KINDS, "no source column"])
def test_a_transforms_loop_is_refused_by_its_rows_sources(tmp_path, kind, flat):
    """With no ``transform_BNS_Pp_abc``, the loop is read past only where
    every row's ``.source`` names ``OG`` or ``data_block_CURRENT`` (any
    case): an identity row states no setting, and an OG row states what
    ``transform_OG_Pp_abc`` states, which is read past too.  A row sourced
    ``BNS``, or stating no source (``.``, ``?`` or no column), may be the BNS
    transform, so the file is refused naming that row and not the others.
    Beside ``transform_BNS_Pp_abc`` every kind reads as that item alone does.
    The positive arm, which fails on the reader before this ruling: the same
    rows sourced ``OG`` read to the same phase and diagnostics as the file
    with no transform at all."""
    prefix = ("_space_group_magn_transforms_" if flat
              else "_space_group_magn_transforms.")
    if kind == "no source column":
        rows, columns = [("1", _BNS_PP, "'the BNS setting'")], (
            "id", "Pp_abc", "description")
        named = ["id 1 (no source)"]
        as_og = [("1", _BNS_PP, "OG")]
    else:
        rows, named = _ROW_KINDS[kind]
        columns = ("id", "Pp_abc", "source")
        as_og = [(row[0], row[1], "OG") for row in rows]
    none = _read_with_codes(_cr2wo6(tmp_path, "", "none"))
    assert none[0]["phases"][0]["magnetic_symmetry"]["setting"] is None
    og_path = _cr2wo6(tmp_path, _transforms_loop(
        as_og, ("id", "Pp_abc", "source"), prefix), "og")
    assert _read_with_codes(og_path) == none           # the positive arm
    loop = _transforms_loop(rows, columns, prefix)
    alone = _cr2wo6(tmp_path, loop, "alone")
    if named is None:
        assert _read_with_codes(alone) == none
    else:
        with pytest.raises(magcif.MagCifError) as err:
            _read_cr2wo6(alone)
        message = str(err.value)
        assert str(alone) in message
        assert f"{prefix}id" in message
        assert "_space_group_magn.transform_BNS_Pp_abc" in message
        for row in named:
            assert row in message
        assert "(source OG)" not in message
    stated = _read_with_codes(_cr2wo6(tmp_path, _TRANSFORM_LINE, "stated"))
    beside = _cr2wo6(tmp_path, f"{_TRANSFORM_LINE}\n{loop}", "beside")
    assert _read_with_codes(beside) == stated


def test_a_supercell_file_is_refused_for_the_supercell_before_its_transform(
        tmp_path):
    """A k != 0 file with a BNS row in a transforms loop and no
    ``transform_BNS_Pp_abc`` is refused for the supercell, the reason that
    stays after the transform is restated: telling it to restate the
    transform first would send the writer to a second refusal."""
    from tests.test_magcif import _CR2WO6, _magcif
    path = _magcif(tmp_path, "Cr2WO6", **{**_CR2WO6, "transform": "?",
                                          "k": "1/2 0 0"},
                   extra="\n" + _transforms_loop([("1", _BNS_PP, "BNS")]))
    with pytest.raises(magcif.MagCifError) as err:
        _read_cr2wo6(path)
    assert "magnetic supercell" in str(err.value)
    assert "setting transform" not in str(err.value)


@pytest.mark.parametrize("case", ["author", "author, lone CR", "description",
                                  "source", "matrix", "matrix, same line",
                                  "single beside OG"])
def test_a_latin_1_file_is_judged_by_its_magnetic_items(tmp_path, case):
    """A magCIF saved in Latin-1, its accent in one item or another.

    The search for the other spellings asked gemmi for every value of the
    block, so an accented author name beside no ``transform_BNS_Pp_abc``
    raised ``UnicodeDecodeError`` on a file that read before.  It reads as the
    file with no transform does, and so does an accented ``.description`` in a
    loop read past.  Nothing that may be the BNS transform is lost with the
    bytes: a ``.source`` that is not UTF-8 names no reference, and a matrix
    beside the author's name, one with an accent of its own that shares its
    line with another item, and a single item beside an OG loop all refuse.
    """
    author = "_audit_author_name  'Rodr\u00edguez-Carvajal, J.'"
    loop = _transforms_loop([("1", *_OG_ROW, "'r\u00e9f\u00e9rence OG'")],
                            ("id", "Pp_abc", "source", "description"),
                            "_space_group_magn_transforms.")
    replacement = {
        "author": author, "description": loop,
        # one value to gemmi, two lines to a reader of text
        "author, lone CR": f"{author}\n_audit_creation_method 'a\rb'",
        "source": loop.replace(" OG ", " 'OG\u00e9' "),
        "matrix": f"{author}\n_space_group_magn.transform_BNS_Pp "
                  f"{_SPELLINGS['_space_group_magn.transform_BNS_Pp']}",
        "matrix, same line": "_audit_creation_method x "
                             "_space_group_magn.transform_BNS_Pp '\u00e9'",
        "single beside OG": loop + "_space_group_magn_transforms.Pp '\u00e9'"
    }[case]
    path = _cr2wo6(tmp_path, replacement, case)
    path.write_bytes(path.read_bytes().decode("utf-8").encode("latin-1"))
    if case.startswith(("author", "description")):
        assert _read_with_codes(path) == _read_with_codes(
            _cr2wo6(tmp_path, "", "none"))
    else:
        with pytest.raises(magcif.MagCifError, match="BNS transform only in"):
            _read_cr2wo6(path)


def test_the_bns_matrix_refuses_beside_a_loop_read_past(tmp_path):
    """The matrix ``transform_BNS_Pp`` is always the BNS transform, so it
    refuses beside a loop of OG rows; the refusal names the matrix alone,
    since the loop is read past.  Without the matrix the same file reads."""
    loop = _transforms_loop([("1", *_OG_ROW)])
    matrix = ("_space_group_magn.transform_BNS_Pp  "
              + _SPELLINGS["_space_group_magn.transform_BNS_Pp"])
    _read_cr2wo6(_cr2wo6(tmp_path, loop, "loop_only"))  # the positive arm
    both = _cr2wo6(tmp_path, f"{matrix}\n{loop}", "both")
    with pytest.raises(magcif.MagCifError) as err:
        _read_cr2wo6(both)
    message = str(err.value)
    assert "_space_group_magn.transform_BNS_Pp," not in message
    assert "_space_group_magn.transform_BNS_Pp." in message
    assert "_space_group_magn_transforms" not in message


_PARSED_CASES = {
    # CIF allows an item once per block, so the parts carry different items
    "two loops, one without a source": (
        _transforms_loop([("1", "OG")], ("id", "source"))
        + _transforms_loop([(_BNS_PP, "'the BNS setting'")],
                           ("Pp_abc", "description")),
        "row 1 (no source)"),
    "a loop and a single item": (
        _transforms_loop([("1", "OG")], ("id", "source"))
        + f"_space_group_magn_transforms.Pp_abc {_BNS_PP}\n",
        "the row stated outside a loop (no source)"),
    "items sharing a line": (
        "loop_ _space_group_magn_transforms.Pp_abc "
        "_space_group_magn_transforms.source\n" + f"{_BNS_PP} BNS\n",
        "row 1 (source BNS)"),
    "a null id": (_transforms_loop([("?", _BNS_PP, "BNS")]),
                  "row 1 (source BNS)"),
    "a single source in both spellings, differing": (
        f"_space_group_magn_transforms.Pp_abc {_BNS_PP}\n"
        "_space_group_magn_transforms.source BNS\n"
        "_space_group_magn_transforms_source OG\n",
        "the row stated outside a loop (source BNS / OG)"),
    "a loop's source in both spellings, differing": (
        "loop_\n_space_group_magn_transforms.Pp_abc\n"
        "_space_group_magn_transforms.source\n"
        "_space_group_magn_transforms_source\n" + f"{_BNS_PP} BNS OG\n",
        "row 1 (source BNS / OG)"),
    "one loop in both spellings": (
        "loop_\n_space_group_magn_transforms.id\n"
        "_space_group_magn_transforms.Pp_abc\n"
        "_space_group_magn_transforms_source\n" + "1 'a/2,b,c;0,0,0' OG\n",
        None),
}


@pytest.mark.parametrize("case", list(_PARSED_CASES))
def test_a_transforms_loop_is_read_from_the_parsed_block(tmp_path, case):
    """The rows are read from the parsed block, so the shapes a line scan
    misses still decide: a category split over two loops, or a loop and a
    single item, has a row with no source and refuses; items sharing a line
    are found; a null ``id`` names the row by its place; a source written in
    both spellings with two values names no one reference and refuses; one
    loop written in both spellings is one set of rows.  Beside ``transform_BNS_Pp_abc`` every
    case reads as that item alone does."""
    text, named = _PARSED_CASES[case]
    none = _read_with_codes(_cr2wo6(tmp_path, "", "none"))
    path = _cr2wo6(tmp_path, text, "case")
    if named is None:
        assert _read_with_codes(path) == none
    else:
        with pytest.raises(magcif.MagCifError) as err:
            _read_cr2wo6(path)
        message = str(err.value)
        assert named in message and "(source OG)" not in message
        assert "id  (" not in message
    stated = _read_with_codes(_cr2wo6(tmp_path, _TRANSFORM_LINE, "stated"))
    beside = _cr2wo6(tmp_path, f"{_TRANSFORM_LINE}\n{text}", "beside")
    assert _read_with_codes(beside) == stated
