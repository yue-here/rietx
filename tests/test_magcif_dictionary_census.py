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
* refused by name: under a ``REFUSED_TAGS`` or ``DRAFT_TAGS`` prefix;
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
    # component su columns: today a column su is dropped where the same su
    # written inline on the value is carried (Cartesian) or reported
    # (spherical, CIF_MAGNETIC_SPHERICAL_ESD_NOT_STORED)
    **{f"_atom_site_moment.{c}_su": (
        "awaiting a design call: the column is read past without a word, "
        "where the same su written inline on the value is carried "
        "(Cartesian) or reported (spherical)")
       for c in ("Cartn_x", "Cartn_y", "Cartn_z", "spherical_modulus",
                 "spherical_polar", "spherical_azimuthal")},
    # the superspace group: the modulation itself is under REFUSED_TAGS
    # prefixes; these name the group and its setting
    **{tag: ("awaiting a design call: read past without a word; a file that "
             "states it and no refused modulation item reads as the "
             "commensurate structure its operator loops state")
       for tag in ("_space_group_magn.ssg_name",
                   "_space_group_magn.ssg_number",
                   "_space_group_magn_ssg_transforms.description",
                   "_space_group_magn_ssg_transforms.id",
                   "_space_group_magn_ssg_transforms.Pp",
                   "_space_group_magn_ssg_transforms.Pp_superspace",
                   "_space_group_magn_ssg_transforms.source",
                   "_space_group_magn_ssg_transforms.space_group_magn_id")},
    # the BNS transform in its other spellings
    **{tag: ("awaiting a design call: read past without a word; a file that "
             "states the BNS transform only in this spelling reads with no "
             "setting, and a rewrite states none")
       for tag in ("_space_group_magn.transform_BNS_Pp",
                   "_space_group_magn_transforms.description",
                   "_space_group_magn_transforms.id",
                   "_space_group_magn_transforms.Pp",
                   "_space_group_magn_transforms.Pp_abc",
                   "_space_group_magn_transforms.source",
                   "_space_group_magn_transforms.space_group_magn_id")},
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
             refused=None, draft=None, open_items=None) -> list[str]:
    """Every stance ``item`` has; the census asks for exactly one.

    The keyword arguments replace one list for the removal arm; by default
    each is the module's own.
    """
    read = magcif.READ_TAGS if read is None else read
    written = magcif.WRITTEN_TAGS if written is None else written
    ignored = magcif.IGNORED_TAGS if ignored is None else ignored
    refused = magcif.REFUSED_TAGS if refused is None else refused
    draft = magcif.DRAFT_TAGS if draft is None else draft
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
