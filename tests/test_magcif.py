"""magCIF in and out, and the three foreign-reader refusals (WP-1328).

**No file here is vendored.** Every fixture is *typed*, and the two kinds of
number in it are cited differently, which is the rule M-5 set and this file
keeps:

* an **operator list** is a mathematical fact about a group — the same fact
  Litvin's tables print and spglib's database holds — so it is typed and
  checked by being identified back to its published BNS number
  (:func:`~rietx.crystallography.magnetic.operators.identify`), never taken on
  trust from a record;
* a **moment** is a measurement, and it is cited to the **original paper**.
  MAGNDATA is named only as the record each transcription was checked against;
  it is never cited as the source of a number, and per the standing
  citation-vs-provenance rule none of the original papers was read here — a
  wrong transcription would have to land inside the derived allowed span by
  accident, which for the constrained sites below is a real constraint.

The licence position is M-5's, re-checked and unchanged: MAGNDATA and the
Bilbao server carry no terms of use, licence or redistribution statement, so
redistribution is not clearly permitted and no entry is shipped. Entries were
read to verify these fixtures (#0.6, #0.7, #0.75, #0.642, #1.0.1, #1.10, #2.1).
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

import numpy as np
import pytest
from pydantic import ValidationError

import rietx as rx
from rietx.crystallography import magcif
from rietx.crystallography.cif import structure_from_cif, structure_to_cif
from rietx.crystallography.magnetic.operators import (
    MagneticGroup,
    identify,
    in_span,
    moment_from_cartesian,
    moment_magnitude,
    moment_to_cartesian,
)
from rietx.crystallography.symmetry import resolve_group
from rietx.io.projects import coverage
from rietx.io.projects.topas import (
    TopasInpError,
    read_topas_inp,
)
from rietx.io.projects.topas import to_structure as topas_to_structure


@pytest.fixture(autouse=True)
def _one_creation_date(monkeypatch):
    """Two files written a moment apart compare byte for byte only while they
    carry one ``_audit_creation_date``, and a run crossing midnight would not."""
    from rietx.io.cif import blocks

    monkeypatch.setattr(blocks, "_today", lambda: "2026-10-09")

# ===========================================================================
# fixtures — typed, cited, not vendored
# ===========================================================================

_HEADER = """\
#\\#CIF_2.0
data_{name}
_parent_space_group.name_H-M_alt  {parent}
_parent_space_group.IT_number     {it}
_parent_space_group.transform_Pp_abc  'a,b,c;0,0,0'

loop_
_parent_propagation_vector.id
_parent_propagation_vector.kxkykz
k1 [{k}]

_parent_space_group.child_transform_Pp_abc  '{child}'
_space_group_magn.transform_BNS_Pp_abc  '{transform}'
_space_group_magn.number_BNS  {bns}
_space_group_magn.name_BNS  {symbol}
_cell_length_a  {a}
_cell_length_b  {b}
_cell_length_c  {c}
_cell_angle_alpha  {alpha}
_cell_angle_beta   {beta}
_cell_angle_gamma  {gamma}

loop_
_space_group_symop_magn_operation.id
_space_group_symop_magn_operation.xyz
{operations}

loop_
_space_group_symop_magn_centering.id
_space_group_symop_magn_centering.xyz
{centerings}

loop_
_atom_site_label
_atom_site_type_symbol
_atom_site_fract_x
_atom_site_fract_y
_atom_site_fract_z
_atom_site_occupancy
{sites}
"""


def _magcif(tmp_path, name, *, parent, it, bns, symbol, cell, operations,
            sites, moment_loop, centerings=("x,y,z,+1",), k="0 0 0",
            child="a,b,c;0,0,0", transform="a,b,c;0,0,0", extra="") -> Path:
    """Write one magCIF fixture. One writer, so the layout is stated once."""
    a, b, c, alpha, beta, gamma = cell
    text = _HEADER.format(
        name=name, parent=f"'{parent}'", it=it, bns=bns, symbol=f'"{symbol}"',
        a=a, b=b, c=c, alpha=alpha, beta=beta, gamma=gamma, k=k, child=child,
        transform=transform,
        operations="\n".join(f"{i} {op}" for i, op in enumerate(operations, 1)),
        centerings="\n".join(f"{i} {op}" for i, op in enumerate(centerings, 1)),
        sites="\n".join(sites),
    ) + moment_loop + extra
    path = tmp_path / f"{name}.mcif"
    path.write_text(text, encoding="utf-8")
    return path


def _moment_loop(items, *, tags=("crystalaxis_x", "crystalaxis_y",
                                 "crystalaxis_z", "symmform")) -> str:
    head = "\n".join(f"_atom_site_moment.{t}" for t in ("label", *tags))
    rows = "\n".join(" ".join(str(v) for v in row) for row in items)
    return f"\nloop_\n{head}\n{rows}\n"


# --- LaMnO3 ---------------------------------------------------------------
#
# P n m a, BNS 62.448 ("P n' m a'"), k = 0.  The A-type antiferromagnet.
# Moment 3.7(1) mu_B along **a** on Mn1 at the origin: Elemans, van Laar, van
# der Veen & Loopstra (1971), *J. Solid State Chem.* **3**, 238-242.  Checked
# against MAGNDATA #0.642, which is the record and not the source.  This is
# WP-1327's second acceptance structure and the group its fit selects.
_LAMNO3 = dict(
    parent="P n m a", it=62, bns="62.448", symbol="P n' m a'",
    cell=(5.74200, 7.66800, 5.53200, 90.0, 90.0, 90.0),
    operations=("x,y,z,+1", "-x,y+1/2,-z,+1", "-x,-y,-z,+1", "x,-y+1/2,z,+1",
                "x+1/2,-y+1/2,-z+1/2,-1", "-x+1/2,-y,z+1/2,-1",
                "-x+1/2,y+1/2,z+1/2,-1", "x+1/2,y,-z+1/2,-1"),
    sites=("La1 La 0.54900 0.25000 0.01000 1",
           "Mn1 Mn 0.00000 0.00000 0.00000 1",
           "O1 O 0.98600 0.25000 0.93000 1",
           "O2 O 0.30900 0.03900 0.22400 1"),
    moment_loop=_moment_loop([("Mn1", "3.7(1)", "0.0(5)", "0.00000",
                               "mx,my,mz")]),
)

# --- Cr2WO6 ---------------------------------------------------------------
#
# P 4_2/m n m, BNS 58.395 ("P n' n m") **in the parent tetragonal setting**,
# with the non-identity `transform_BNS_Pp_abc 'b,-a,c;0,0,0'` that carries it
# to the BNS standard setting.  Cr moment in the ab plane: Zhu, Do, Cruz, Dun,
# Zhou, Mahanti & Ke (2014), *Phys. Rev. Lett.* **113**, 076406.  Checked
# against MAGNDATA #0.75, whose own record says "moment scale arbitrary" and
# writes the direction (0, 1, 0) with no magnitude — so the **direction** is
# the fact taken from it and the modulus below is the GSAS-II `Magnetic-II`
# tutorial's 2.35(2) mu_B, quoted as that page's number.  This is WP-1327's
# first acceptance structure and 58.395 is the group its fit selects.
_CR2WO6 = dict(
    parent="P  4_2/m  n  m", it=136, bns="58.395", symbol="P  n'  n  m",
    transform="b,-a,c;0,0,0",
    cell=(4.58200, 4.58200, 8.87000, 90.0, 90.0, 90.0),
    operations=("x,y,z,+1", "-x+1/2,y+1/2,-z+1/2,+1", "-x+1/2,y+1/2,z+1/2,+1",
                "x,y,-z,+1", "x+1/2,-y+1/2,-z+1/2,-1", "-x,-y,z,-1",
                "-x,-y,-z,-1", "x+1/2,-y+1/2,z+1/2,-1"),
    sites=("Cr1 Cr 0.00000 0.00000 0.33450 1",
           "W1 W 0.00000 0.00000 0.00000 1",
           "O1 O 0.30300 0.30300 0.00000 1",
           "O2 O 0.30600 0.30600 0.34000 1"),
    moment_loop=_moment_loop([("Cr1", "0.00000", "2.35(2)", "0.00000",
                               "mx,my,0")]),
)

# --- YMnO3 ----------------------------------------------------------------
#
# P 6_3 c m, BNS 185.197, type I.  **The hexagonal fixture**, and it is here
# for one reason: on 120-degree axes the crystal-axis metric is not the
# identity, so |(1.68, 3.36, 0)| is 2.9098 mu_B and the Euclidean norm is
# 3.7566 — 29 % out.  Moment: Munoz, Alonso, Martinez-Lope, Casais, Martinez &
# Fernandez-Diaz (2000), *Phys. Rev. B* **62**, 9498-9510, checked against
# MAGNDATA #0.6.  M-5 measured that the transposed symmetry action is
# invisible outside space groups 149-194, and that this structure is one of the
# three published rows that catches it, so a magnetic reader tested only on
# perovskites and rutiles would prove nothing about the conversion.
_YMNO3 = dict(
    parent="P  6_3c  m", it=185, bns="185.197", symbol="P  6_3c  m",
    cell=(6.15530, 6.15530, 11.40260, 90.0, 90.0, 120.0),
    operations=("x,y,z,+1", "x-y,x,z+1/2,+1", "-y,x-y,z,+1", "-x,-y,z+1/2,+1",
                "-x+y,-x,z,+1", "y,-x+y,z+1/2,+1", "-x+y,y,z+1/2,+1",
                "-y,-x,z+1/2,+1", "x,x-y,z+1/2,+1", "-x,-x+y,z,+1",
                "x-y,-y,z,+1", "y,x,z,+1"),
    sites=("Y1 Y 0.00000 0.00000 0.26890 1",
           "Y2 Y 0.33333 0.66667 0.22900 1",
           "Mn1 Mn 0.32080 0.00000 0.00000 1",
           "O1 O 0.31000 0.00000 0.16210 1",
           "O2 O 0.63890 0.00000 0.33670 1",
           "O3 O 0.00000 0.00000 0.47450 1",
           "O4 O 0.33333 0.66667 0.01330 1"),
    moment_loop=_moment_loop([("Mn1", "1.68", "3.36", "0.0", "mx,2mx,0")]),
)

#: |m| of YMnO3's moment under the magCIF cosine metric, and the Euclidean
#: norm that is *not* it.  Both written down because the gap is what the
#: hexagonal fixture exists to measure.
_YMNO3_MAGNITUDE = 2.9098453567157145
_YMNO3_EUCLIDEAN = math.sqrt(1.68 ** 2 + 3.36 ** 2)

# --- ScMnO3 ---------------------------------------------------------------
#
# P 6_3 c m, BNS 185.201, **type III** — the one M-5 measured as catching all
# three wrong symmetry actions.  Moment (-3.03, 0, 0) mu_B: Munoz et al.
# (2000), *Phys. Rev. B* **62**, 9498-9510; MAGNDATA #0.7.
_SCMNO3 = dict(
    parent="P  6_3c  m", it=185, bns="185.201", symbol="P  6_3c'  m'",
    cell=(5.83338, 5.83338, 11.16862, 90.0, 90.0, 120.0),
    operations=("x,y,z,+1", "x-y,x,z+1/2,+1", "-y,x-y,z,+1", "-x,-y,z+1/2,+1",
                "-x+y,-x,z,+1", "y,-x+y,z+1/2,+1", "-x+y,y,z+1/2,-1",
                "-y,-x,z+1/2,-1", "x,x-y,z+1/2,-1", "-x,-x+y,z,-1",
                "x-y,-y,z,-1", "y,x,z,-1"),
    sites=("Sc1 Sc 0.00000 0.00000 0.27470 1",
           "Sc2 Sc 0.33333 0.66667 0.23080 1",
           "Mn1 Mn 0.33160 0.00000 0.00000 1",
           "O1 O 0.30180 0.00000 0.16800 1",
           "O2 O 0.63570 0.00000 0.33290 1",
           "O3 O 0.00000 0.00000 0.46780 1",
           "O4 O 0.33333 0.66667 0.02380 1"),
    moment_loop=_moment_loop([("Mn1", "-3.03", "0.0", "0.0", "mx,0,mz")]),
)

_ALL = {"LaMnO3": _LAMNO3, "Cr2WO6": _CR2WO6, "YMnO3": _YMNO3,
        "ScMnO3": _SCMNO3}

#: Which ion each fixture's magnetic site is, and the paper's own oxidation
#: state.  magCIF has no item for this (``_atom_site_type_symbol`` states the
#: *nuclear* species and MAGNDATA writes a bare ``Mn``), so it is the caller's
#: to supply and the reader reports when it had to fall back.
_IONS = {"LaMnO3": {"Mn1": "Mn3+"}, "Cr2WO6": {"Cr1": "Cr3+"},
         "YMnO3": {"Mn1": "Mn3+"}, "ScMnO3": {"Mn1": "Mn3+"}}


def _fixture(tmp_path, key, **overrides):
    spec = dict(_ALL[key])
    spec.update(overrides)
    return _magcif(tmp_path, key, **spec)


def _read(tmp_path, key, **overrides):
    return structure_from_cif(str(_fixture(tmp_path, key, **overrides)),
                              moment_ions=_IONS[key])


def test_a_magcif_without_a_cell_item_is_refused_by_name(tmp_path):
    """A magCIF states its cell under the same six core items, and one left out
    lost the cell in silence there too (WP-1933).  The nuclear arm fills an item
    its space group gives; whether this one may is issue #1075's to rule."""
    path = _fixture(tmp_path, "LaMnO3")
    text = path.read_text(encoding="utf-8")
    path.write_text("\n".join(line for line in text.split("\n")
                              if not line.startswith("_cell_length_b")),
                    encoding="utf-8")
    with pytest.raises(ValueError, match="fills in no cell item of a magnetic CIF"):
        structure_from_cif(str(path), moment_ions=_IONS["LaMnO3"])


def test_a_magcif_with_a_null_cell_length_is_refused_by_name(tmp_path):
    """As PR #2240 left it: a null here is not filled, tied or not (#1075)."""
    path = _fixture(tmp_path, "LaMnO3")
    text = path.read_text(encoding="utf-8")
    path.write_text("\n".join("_cell_length_b ?" if line.startswith("_cell_length_b")
                              else line for line in text.split("\n")),
                    encoding="utf-8")
    with pytest.raises(ValueError, match=r"_cell_length_b is '\?', which CIF reads"):
        structure_from_cif(str(path), moment_ions=_IONS["LaMnO3"])


def _stored(phase) -> str:
    """The magnetic half of a phase, as a canonical JSON blob to hash.

    "Every stored field", spelled out rather than left to a model dump of the
    whole phase: the claim this file makes about a round trip is about the
    fields magCIF carries, and naming them is what makes the claim checkable
    when a field is added.
    """
    return json.dumps({
        "magnetic_symmetry": phase.magnetic_symmetry.model_dump(mode="json"),
        "moments": {a.label: a.moment.model_dump(mode="json")
                    for a in phase.atoms if a.moment is not None},
    }, sort_keys=True)


def _built(phase) -> str:
    """:func:`_stored` less ``MagneticSymmetry.parent``: what two files build,
    where they state one structure against different parent statements (a k
    spelled two ways, a permuted child setting, three k against one) and the
    claim is that the statement changes nothing built."""
    blob = json.loads(_stored(phase))
    del blob["magnetic_symmetry"]["parent"]
    return json.dumps(blob, sort_keys=True)


# ===========================================================================
# 1. the positive arm: the operator lists are facts, and they identify
# ===========================================================================

@pytest.mark.parametrize("key", sorted(_ALL))
def test_the_typed_operator_list_identifies_to_its_published_bns_number(key):
    """Nothing here is taken on trust from a record.

    The operator list of each fixture is typed, and what makes the typing
    checkable is that spglib identifies it back to the BNS number the paper's
    own record states — a transcription error in an operator would land the
    group somewhere else in the 1651, or on nothing at all. This is the only
    verification the fixtures' *symmetry* half gets, and it is a strong one:
    the number was not used to build the list.
    """
    spec = _ALL[key]
    group = MagneticGroup.from_xyz(spec["operations"], ["x,y,z,+1"])
    assert identify(group).bns_number == spec["bns"]


@pytest.mark.parametrize("key", sorted(_ALL))
def test_a_magcif_reads_into_wp1327s_model(tmp_path, key):
    """The whole of the read, on four published structures.

    What has to arrive: the *nuclear* space group (from
    ``_parent_space_group.name_H-M_alt``, because a magCIF states no ordinary
    H-M symbol at all and gemmi resolves none for one), the operator list
    verbatim, the BNS number and name as metadata, and the moment on the site
    the loop names.  The parent k is read only to be refused when it is not Γ
    (every fixture here states ``[0 0 0]``) and is not stored.
    """
    spec = _ALL[key]
    structure = _read(tmp_path, key)
    (phase,) = structure.phases
    assert phase.space_group  # resolved, not None
    ms = phase.magnetic_symmetry
    assert tuple(ms.operations) == tuple(spec["operations"])
    assert ms.bns_number == spec["bns"]
    assert ms.symbol == spec["symbol"]
    assert ms.uni_number == identify(ms.group()).uni_number
    moments = [a for a in phase.atoms if a.moment is not None]
    assert len(moments) == 1
    assert moments[0].moment.ion == next(iter(_IONS[key].values()))


@pytest.mark.parametrize("key", sorted(_ALL))
def test_the_published_moment_lies_in_the_span_the_operators_derive(tmp_path, key):
    """The reader's own cross-check, and the schema's.

    A moment read from a file is only meaningful if the file's own operator
    list allows it on that site, and WP-1327's schema refuses one that does not
    (``Phase._moments_are_stateable``) — so a fixture that reads at all has
    already passed that test. Asserted here explicitly, and as a **span** test
    rather than a dimension count, because M-5 measured that a wrong symmetry
    action gives the right dimension in every crystal system.
    """
    structure = _read(tmp_path, key)
    phase = structure.phases[0]
    group = phase.magnetic_symmetry.group()
    for atom in phase.atoms:
        if atom.moment is None:
            continue
        basis = group.allowed_moment_basis(
            (atom.x.value, atom.y.value, atom.z.value))
        assert basis.size, f"{atom.label} carries a moment on a forbidden site"
        assert in_span(basis, atom.moment.values())


def test_the_transform_to_the_bns_setting_is_carried_and_not_applied(tmp_path):
    """`transform_BNS_Pp_abc` is metadata, and applying it would be wrong.

    Cr2WO6's record states ``'b,-a,c;0,0,0'``: the operator list in the file is
    in the **parent tetragonal setting**, the setting the file's own cell and
    coordinates are in, and the transform is how to reach the BNS standard
    setting from there. So carrying the operators as written is the only
    reading that keeps the group, the cell and the atoms in one frame —
    transforming them would move the group away from the coordinates beside
    it.

    The measurement that this is the right way round: the list as written
    identifies as 58.395 (above), and it is *not* the list spglib's database
    serves for 58.395, which is in the BNS setting. M-5's ``transformed`` is
    what relates the two, and the check here is that this reader stores the
    file's own and records the transform rather than doing either silently.
    """
    structure = _read(tmp_path, "Cr2WO6")
    ms = structure.phases[0].magnetic_symmetry
    assert ms.setting == "b,-a,c;0,0,0"
    assert tuple(ms.operations) == tuple(_CR2WO6["operations"])
    database = rx.MagneticSymmetry.model_validate("58.395")
    assert set(database.operations) != set(ms.operations), (
        "if these agreed, the fixture would not be in a non-standard setting "
        "and the test would prove nothing")
    # ...and the two really are the same group, related by that transform.
    assert (identify(ms.group()).uni_number
            == identify(database.group()).uni_number)


@pytest.mark.parametrize("stated", [
    "a,b,c",                        # no origin part
    "BNS standard setting",         # prose (#610's form)
    "a,b;0,0,0",                    # two basis expressions
    "a,b,c;0,0",                    # two origin components
    "a,,b,c;0,0,0",                 # an empty expression inside the basis
    "a,b,c,;0,0",                   # a closing comma and two origin components
    "a,b,c,;0,0,0",                 # a comma closing the basis (a held file's form)
    "b,-a,c,;0,0,0",
    "a,b,c+1/2;0,0,0",              # a constant in a basis expression
    "a,a,c;0,0,0",                  # singular
])
def test_a_transform_with_no_transform_reading_is_refused_by_name(
        tmp_path, stated):
    """A stated ``transform_BNS_Pp_abc`` that is not a (P,p) transform is
    refused naming the file and the value, as an unreadable child transform
    already is; a stray comma is not repaired either.  On the base each of
    these read as a ``setting`` the writer then dropped, with no word."""
    path = _fixture(tmp_path, "Cr2WO6", transform=stated)
    with pytest.raises(magcif.MagCifError) as err:
        structure_from_cif(str(path), moment_ions=_IONS["Cr2WO6"])
    message = str(err.value)
    assert str(path) in message
    assert "_space_group_magn.transform_BNS_Pp_abc" in message
    assert repr(stated) in message
    assert "'?'" in message   # the one-step fix for a file that does not know


def test_a_transform_in_decimals_is_refused_saying_to_write_fractions(tmp_path):
    """``0.5a`` is a transform a person can read and the parser cannot, so the
    refusal does not call it none and names the spelling that reads.  The same
    transform in fractions reads (the control)."""
    decimal = _fixture(tmp_path, "Cr2WO6", transform="0.5a,b,2c;0.25,0,0")
    with pytest.raises(magcif.MagCifError) as err:
        structure_from_cif(str(decimal), moment_ions=_IONS["Cr2WO6"])
    assert "1/2, not 0.5" in str(err.value)
    assert "is not a (P,p) transform" not in str(err.value)
    fraction = _fixture(tmp_path, "Cr2WO6", transform="1/2a,b,2c;1/4,0,0")
    read = structure_from_cif(str(fraction), moment_ions=_IONS["Cr2WO6"])
    assert read.phases[0].magnetic_symmetry.setting == "1/2a,b,2c;1/4,0,0"


@pytest.mark.parametrize("stated", ["?", "."])
def test_a_transform_stated_as_unknown_reads_as_no_setting(tmp_path, stated):
    """``?`` and ``.`` state no transform: the file reads with no setting,
    as on the base."""
    text = _fixture(tmp_path, "Cr2WO6").read_text(
        encoding="utf-8").replace("'b,-a,c;0,0,0'", stated)
    path = tmp_path / "unknown.mcif"
    path.write_text(text, encoding="utf-8")
    structure = structure_from_cif(str(path), moment_ions=_IONS["Cr2WO6"])
    assert structure.phases[0].magnetic_symmetry.setting is None


# ===========================================================================
# 2. the round trip
# ===========================================================================

@pytest.mark.parametrize("key", sorted(_ALL))
def test_the_round_trip_is_bit_identical_on_every_stored_field(tmp_path, key):
    """read -> write -> read is bit-identical, and write -> read -> write is
    byte-identical.

    The claim is stated in this shape and not as "the written file equals the
    input" for a reason worth being explicit about: a CIF quotes a number to a
    fixed precision, so *no* writer — this one or the nuclear one beside it —
    can return a refined value with more digits than the file carries. What
    can be guaranteed, and is what a caller needs, is that the model is a fixed
    point of the pair: whatever the first read produced survives every
    subsequent write and read exactly.
    """
    first = _read(tmp_path, key)
    out1 = tmp_path / "one.cif"
    structure_to_cif(first, str(out1))
    second = structure_from_cif(str(out1))
    out2 = tmp_path / "two.cif"
    structure_to_cif(second, str(out2))
    assert _stored(first.phases[0]) == _stored(second.phases[0])
    assert out1.read_bytes() == out2.read_bytes()
    # and the hash is stable, which is what "hash them" asks for
    assert (hashlib.sha256(_stored(first.phases[0]).encode()).hexdigest()
            == hashlib.sha256(_stored(second.phases[0]).encode()).hexdigest())


def test_the_esds_survive_the_round_trip_because_the_su_tags_carry_them(tmp_path):
    """A moment's esd is 0.1-0.9 mu_B, which is why the components are *not*
    written in ``value(su)`` notation.

    LaMnO3's record states 3.7(1) and 0.0(5). Under the crystallographic
    ``value(su)`` convention every other number in a rietx CIF uses, two
    significant figures of su leave the value quoted to one decimal — and a
    refined 2.0785 +/- 0.878 would be written ``2.1(9)`` and come back as 2.1.
    So the crystal-axis components go out as their own doubles with the
    dictionary's own ``_su`` items beside them, and this asserts both halves
    arrive.
    """
    structure = _read(tmp_path, "LaMnO3")
    moment = structure.phases[0].atoms[1].moment
    assert moment.crystalaxis_x.value == 3.7
    assert moment.crystalaxis_x.stderr == pytest.approx(0.1)
    assert moment.crystalaxis_y.stderr == pytest.approx(0.5)
    assert moment.crystalaxis_z.stderr is None      # no parenthesis, no esd
    out = tmp_path / "rt.cif"
    structure_to_cif(structure, str(out))
    text = out.read_text(encoding="utf-8")
    assert "_atom_site_moment.crystalaxis_x_su" in text
    back = structure_from_cif(str(out)).phases[0].atoms[1].moment
    assert back.crystalaxis_x.stderr == pytest.approx(0.1)
    assert back.crystalaxis_y.stderr == pytest.approx(0.5)
    assert back.crystalaxis_z.stderr is None


def test_the_ion_and_the_g_round_trip_through_the_two_private_items(tmp_path):
    """The two quantities no magnetic dictionary defines.

    ``cif_mag.dic`` has no item for the magnetic **ion** (its
    ``_atom_type_scat.neutron_magnetic_j0_*`` items state the coefficients
    themselves, not which ion they are) and none for the Landé **g**. Both are
    part of the model — <j0> for Mn and for Mn3+ are different curves, and g is
    what the <j2> term of a 4f form factor needs — so losing them on a round
    trip would lose which form factor a refinement was run against. They go out
    under ``_rietx_atom_site_moment.``, namespaced, enumerated in
    :data:`~rietx.crystallography.magcif.PRIVATE_TAGS`, and asserted here to be
    the **only** non-dictionary tags the writer emits.
    """
    structure = _read(tmp_path, "LaMnO3")
    atom = structure.phases[0].atoms[1]
    structure.phases[0].atoms[1] = atom.model_copy(update={
        "moment": atom.moment.model_copy(update={"ion": "Mn3+", "g": 1.98})})
    out = tmp_path / "g.cif"
    structure_to_cif(structure, str(out))
    text = out.read_text(encoding="utf-8")
    written = {t for t in re.findall(r"(?m)^\s*(_[A-Za-z0-9_.\-]+)", text)
               if "magn" in t or "moment" in t or "propagation" in t
               or t.startswith("_parent_")}
    assert written <= set(magcif.WRITTEN_TAGS) | set(magcif.PRIVATE_TAGS)
    assert written & set(magcif.PRIVATE_TAGS) == set(magcif.PRIVATE_TAGS)
    back = structure_from_cif(str(out)).phases[0].atoms[1].moment
    assert (back.ion, back.g) == ("Mn3+", 1.98)


def test_a_g_with_twelve_significant_digits_round_trips_exactly(tmp_path):
    """The g is written at ``repr`` precision, not to six figures.

    An assumed Hund's-rule g_J is a rational — Nd3+'s is 8/11 — whose decimal
    does not end in six significant figures, so a ``:.6g`` writer returned it
    3.7e-7 to 2.9e-6 off on 156 MAGNDATA entries: a form-factor weight lost on
    the first trip and then stable, which a byte comparison of two writes
    alone cannot see.
    """
    structure = _read(tmp_path, "LaMnO3")
    atom = structure.phases[0].atoms[1]
    structure.phases[0].atoms[1] = atom.model_copy(update={
        "moment": atom.moment.model_copy(update={"g": 0.727272727273})})
    out1 = tmp_path / "one.cif"
    structure_to_cif(structure, str(out1))
    second = structure_from_cif(str(out1))
    out2 = tmp_path / "two.cif"
    structure_to_cif(second, str(out2))
    assert second.phases[0].atoms[1].moment.g == 0.727272727273
    assert _stored(structure.phases[0]) == _stored(second.phases[0])
    assert out1.read_bytes() == out2.read_bytes()


def test_the_first_read_of_a_su_is_the_double_a_second_read_gives(tmp_path):
    """``3.7000(3)`` reads an esd of 0.0003 — the nearest double — on the first
    read, and the writer's ``0.00030`` reads the same double back.

    Multiplying by ``10.0 ** -4`` rounds twice and landed 1 ulp high
    (0.00030000000000000003), so a read -> write -> read moved every such esd
    once; dividing by ``10 ** 4`` is a single correctly-rounded operation.
    """
    import gemmi

    loop = _moment_loop([("Mn1", "3.7000(3)", "0.0(3)", "0.00000", "mx,my,mz")])
    structure = _read(tmp_path, "LaMnO3", moment_loop=loop)
    first = structure.phases[0].atoms[1].moment
    out = tmp_path / "rt.cif"
    structure_to_cif(structure, str(out))
    block = gemmi.cif.read(str(out)).sole_block()
    written = [float(block.find_values(f"_atom_site_moment.crystalaxis_{n}_su")[0])
               for n in "xy"]
    second = structure_from_cif(str(out)).phases[0].atoms[1].moment
    for n, w in zip("xy", written):
        assert (getattr(first, f"crystalaxis_{n}").stderr
                == getattr(second, f"crystalaxis_{n}").stderr == w)
    assert written == [0.0003, 0.3]


def test_a_caller_supplied_ion_beats_the_files_own(tmp_path):
    """``moment_ions=`` overrides what the file wrote, and the file's own
    private item overrides nothing else.

    The precedence has to be this way round: a magCIF written by this package
    carries the ion it was refined with, and a caller correcting it — say from
    Mn3+ to Mn4+ after a chemistry argument — must win, or the override would
    be silently inert on exactly the files it is most likely to be used on.
    """
    structure = _read(tmp_path, "LaMnO3")
    out = tmp_path / "ion.cif"
    structure_to_cif(structure, str(out))
    again = structure_from_cif(str(out), moment_ions={"Mn1": "Mn4+"})
    assert again.phases[0].atoms[1].moment.ion == "Mn4+"


def test_moment_ions_take_the_files_label_where_the_reader_renames_it(tmp_path):
    """A label off the allow-list is renamed at read (``Mn(1)`` to ``Mn_1_``,
    WP-2140), and ``moment_ions`` keyed by the file's own label still reaches
    that site rather than being refused as a misspelling."""
    structure = _read(tmp_path, "LaMnO3")
    out = tmp_path / "ion.cif"
    structure_to_cif(structure, str(out))
    text = out.read_text(encoding="utf-8")
    out.write_text(re.sub(r"(?m)(^|\s)Mn1(?=\s)", r"\1'Mn(1)'", text), encoding="utf-8")
    again = structure_from_cif(str(out), moment_ions={"Mn(1)": "Mn4+"})
    (mn,) = [a for a in again.phases[0].atoms if a.label.startswith("Mn")]
    assert mn.label == "Mn_1_" and mn.moment.ion == "Mn4+"


# ===========================================================================
# 3. the three moment forms, and the metric
# ===========================================================================

def test_the_crystal_axis_magnitude_is_the_cosine_metric_not_the_euclidean_norm(
        tmp_path):
    """On 120-degree axes the two differ by 29 %, and the file may state either
    number in ``_atom_site_moment.magnitude``.

    ``cif_mag.dic`` defines the crystal-axis basis as **unit vectors** along a,
    b, c, so |m| = sqrt(m.G.m) with G the cosine metric and not sqrt(sum m_i^2)
    — the trap M-5 wrote ``moment_magnitude`` for. This reader cross-checks a
    stated magnitude against the components under that metric, so a file
    quoting the Euclidean norm is refused naming the metric, and one quoting
    the right number reads. YMnO3's (1.68, 3.36, 0) is 2.9098 mu_B and 3.7566
    Euclidean.
    """
    assert moment_magnitude((1.68, 3.36, 0.0), _YMNO3["cell"]) == pytest.approx(
        _YMNO3_MAGNITUDE)
    good = _moment_loop([("Mn1", "1.68", "3.36", "0.0", f"{_YMNO3_MAGNITUDE:.5f}")],
                        tags=("crystalaxis_x", "crystalaxis_y", "crystalaxis_z",
                              "magnitude"))
    _read(tmp_path, "YMnO3", moment_loop=good)          # reads
    bad = _moment_loop([("Mn1", "1.68", "3.36", "0.0", f"{_YMNO3_EUCLIDEAN:.5f}")],
                       tags=("crystalaxis_x", "crystalaxis_y", "crystalaxis_z",
                             "magnitude"))
    with pytest.raises(magcif.MagCifError, match="Euclidean norm"):
        _read(tmp_path, "YMnO3", moment_loop=bad)


def test_a_rounded_magnitude_reads_within_its_own_stated_precision(tmp_path):
    """D5(i), false positive class 1 (77% of the measured cluster). A file
    stating its magnitude to fewer significant figures than the crystal-axis
    components imply is self-consistent, just imprecisely rounded -- YMnO3's
    true cosine-metric magnitude is 2.9098453... mu_B; stating it as the
    1-sig-fig "3" is off by 0.090, which the old fixed 0.02 mu_B tolerance
    refused outright. The fix compares against the stated text's own
    precision (no su here, so half its last printed digit: "3" -> 0 decimals
    -> 0.5 mu_B), which covers the rounding.
    """
    loop = _moment_loop([("Mn1", "1.68", "3.36", "0.0", "3")],
                        tags=("crystalaxis_x", "crystalaxis_y", "crystalaxis_z",
                              "magnitude"))
    structure = _read(tmp_path, "YMnO3", moment_loop=loop)
    assert structure.phases[0].atoms[2].moment.crystalaxis_x.value == 1.68
    # negative control: a magnitude stated to full precision must still
    # agree closely -- rounding tolerance is not a blanket exemption
    tight = _moment_loop([("Mn1", "1.68", "3.36", "0.0", "3.00000")],
                         tags=("crystalaxis_x", "crystalaxis_y", "crystalaxis_z",
                               "magnitude"))
    with pytest.raises(magcif.MagCifError, match="mu_B"):
        _read(tmp_path, "YMnO3", moment_loop=tight)


def test_a_negative_stated_magnitude_is_a_sign_convention_not_a_mismatch(tmp_path):
    """D5(ii), false positive class 2 (11% of the measured cluster). A file
    stating a *negative* magnitude alongside a components row that already
    encodes the sign geometrically is a common shorthand for "antiparallel to
    the reference direction" -- comparing the signed stated value against the
    unsigned derived norm used to double the apparent gap. The fix compares
    |magnitude| to the (always non-negative) derived norm.
    """
    loop = _moment_loop(
        [("Mn1", "1.68", "3.36", "0.0", f"-{_YMNO3_MAGNITUDE:.5f}")],
        tags=("crystalaxis_x", "crystalaxis_y", "crystalaxis_z", "magnitude"))
    structure = _read(tmp_path, "YMnO3", moment_loop=loop)
    assert structure.phases[0].atoms[2].moment.crystalaxis_y.value == 3.36
    # negative control: the same magnitude, positive, reads identically --
    # this is genuinely a sign-convention no-op, not a separate leniency
    positive = _moment_loop(
        [("Mn1", "1.68", "3.36", "0.0", f"{_YMNO3_MAGNITUDE:.5f}")],
        tags=("crystalaxis_x", "crystalaxis_y", "crystalaxis_z", "magnitude"))
    baseline = _read(tmp_path, "YMnO3", moment_loop=positive)
    assert _stored(structure.phases[0]) == _stored(baseline.phases[0])
    # and doubling the gap the old (signed) comparison made is still refused
    # once it is a *real* mismatch, not just a flipped sign: a magnitude with
    # the wrong sign *and* the wrong size
    wrong = _moment_loop([("Mn1", "1.68", "3.36", "0.0", "-1.00000")],
                         tags=("crystalaxis_x", "crystalaxis_y", "crystalaxis_z",
                               "magnitude"))
    with pytest.raises(magcif.MagCifError, match="mu_B"):
        _read(tmp_path, "YMnO3", moment_loop=wrong)


def test_a_genuine_magnitude_mismatch_past_stated_precision_still_refuses(
        tmp_path):
    """D5(iii), the real class (11% of the measured cluster): a magnitude
    that disagrees with its components by far more than any plausible
    rounding or sign confusion stays refused -- this is the check's whole
    point, and neither of the two false-positive fixes above may weaken it.
    """
    # 0.35 mu_B off, stated to full precision (no rounding or sign story can
    # explain this away)
    off = _moment_loop(
        [("Mn1", "1.68", "3.36", "0.0", f"{_YMNO3_MAGNITUDE + 0.35:.5f}")],
        tags=("crystalaxis_x", "crystalaxis_y", "crystalaxis_z", "magnitude"))
    with pytest.raises(magcif.MagCifError, match="mu_B"):
        _read(tmp_path, "YMnO3", moment_loop=off)
    # and an explicit magnitude_su column narrower than the gap still refuses
    su_loop = _moment_loop(
        [("Mn1", "1.68", "3.36", "0.0", f"{_YMNO3_MAGNITUDE + 0.35:.5f}", "0.01")],
        tags=("crystalaxis_x", "crystalaxis_y", "crystalaxis_z", "magnitude",
              "magnitude_su"))
    with pytest.raises(magcif.MagCifError, match="mu_B"):
        _read(tmp_path, "YMnO3", moment_loop=su_loop)
    # ...but a magnitude_su wide enough to cover the gap is read, not refused
    # -- the file's own stated uncertainty is the authority once it is given
    wide_su_loop = _moment_loop(
        [("Mn1", "1.68", "3.36", "0.0", f"{_YMNO3_MAGNITUDE + 0.35:.5f}", "0.4")],
        tags=("crystalaxis_x", "crystalaxis_y", "crystalaxis_z", "magnitude",
              "magnitude_su"))
    _read(tmp_path, "YMnO3", moment_loop=wide_su_loop)


def test_the_magnitude_tolerance_also_covers_the_components_own_rounding(
        tmp_path):
    """D5(i), a second false-positive shape found by re-measuring the sweep
    on the fixed tree: a magnitude compared only against *its own* last
    printed digit still refused 7 of 540 real, previously-loading MAGNDATA
    entries, because the derived norm is itself only as precise as the
    (also rounded, coarser) components it came from -- YMnO3's coarse "1.68,
    3.36" components (2 decimals) carry their own +-0.005 mu_B rounding,
    which the cosine metric can amplify past a 3-decimal magnitude's own
    +-0.0005 mu_B tolerance alone.

    Fixed by propagating each component's own imprecision (its su where
    stated, else half its own last printed digit) through the metric and
    adding it to the magnitude's tolerance -- an L1, first-order worst-case
    bound, deliberately generous since two independent roundings essentially
    never cancel exactly.
    """
    # true cosine-metric magnitude is 2.9098453... (YMnO3, see above); stated
    # to 3 decimals as "2.906" the gap (0.003845) is 7.7x the magnitude's own
    # last-digit tolerance alone, but within the combined one
    loop = _moment_loop([("Mn1", "1.68", "3.36", "0.0", "2.906")],
                        tags=("crystalaxis_x", "crystalaxis_y", "crystalaxis_z",
                              "magnitude"))
    _read(tmp_path, "YMnO3", moment_loop=loop)
    # negative control: explicit, narrow esds on *both* components that carry
    # the tolerance override the "half the last digit" guess with a tighter
    # one, and the same gap against that narrower combined tolerance refuses
    tight_loop = _moment_loop(
        [("Mn1", "1.6800(1)", "3.3600(1)", "0.0", "2.906")],
        tags=("crystalaxis_x", "crystalaxis_y", "crystalaxis_z", "magnitude"))
    with pytest.raises(magcif.MagCifError, match="mu_B"):
        _read(tmp_path, "YMnO3", moment_loop=tight_loop)


def test_the_spherical_form_converts_to_the_vector_M5_gives(tmp_path):
    """``cif_mag.dic``'s spherical frame is x || a, z || c*, and that is
    ``adp.cartesian_basis``'s own frame — which is why this conversion needs no
    second convention.

    Asserted rather than assumed, because it is load-bearing and invisible: the
    Cholesky factor of the direct metric is upper triangular with a positive
    diagonal, so its first column is along +x (hence x || a) and a x b is along
    +z (hence z || c*). If ``cartesian_basis`` ever chose a different
    orientation — the docstring says the choice "cancels in every quantity
    reported here", which is true of eigenvalues and traces and **not** of a
    spherical angle — every spherical moment in the package would silently
    rotate. This test is the thing that would notice.
    """
    from rietx.crystallography.adp import cartesian_basis

    cell = _YMNO3["cell"]
    basis = cartesian_basis(*cell)
    assert np.allclose(np.tril(basis, -1), 0.0), "x || a requires upper triangular"
    assert np.all(np.diag(basis) > 0)
    a_hat = basis[:, 0] / np.linalg.norm(basis[:, 0])
    c_star = np.cross(basis[:, 0], basis[:, 1])
    assert np.allclose(a_hat, [1, 0, 0])
    assert np.allclose(c_star / np.linalg.norm(c_star), [0, 0, 1])

    components = (1.68, 3.36, 0.0)
    cartesian = moment_to_cartesian(components, cell)
    modulus = float(np.linalg.norm(cartesian))
    polar = math.degrees(math.acos(cartesian[2] / modulus))
    azimuth = math.degrees(math.atan2(cartesian[1], cartesian[0])) % 360.0
    assert modulus == pytest.approx(_YMNO3_MAGNITUDE)
    spherical = _moment_loop(
        [("Mn1", f"{modulus:.10f}", f"{polar:.10f}", f"{azimuth:.10f}")],
        tags=("spherical_modulus", "spherical_polar", "spherical_azimuthal"))
    read = _read(tmp_path, "YMnO3", moment_loop=spherical)
    got = [a.moment for a in read.phases[0].atoms if a.moment][0]
    assert got.values() == pytest.approx(components, abs=1e-9)


def test_the_cartesian_form_converts_to_the_same_vector(tmp_path):
    """The third form ``cif_mag.dic`` defines, read for the same reason: a form
    this reader did not take would be a moment silently dropped."""
    cell = _YMNO3["cell"]
    cartesian = moment_to_cartesian((1.68, 3.36, 0.0), cell)
    loop = _moment_loop([("Mn1", *[f"{v:.10f}" for v in cartesian])],
                        tags=("Cartn_x", "Cartn_y", "Cartn_z"))
    read = _read(tmp_path, "YMnO3", moment_loop=loop)
    got = [a.moment for a in read.phases[0].atoms if a.moment][0]
    assert got.values() == pytest.approx((1.68, 3.36, 0.0), abs=1e-9)
    assert np.allclose(moment_from_cartesian(cartesian, cell), (1.68, 3.36, 0.0))



def test_a_cartesian_rows_su_propagates_through_the_linear_conversion(tmp_path):
    """Review of #478, item 4: a Cartesian row's su used to be parsed and
    dropped, leaving ``stderr=None`` on every component, which reads as "not
    refined".

    The conversion is linear, so the esds go through it exactly to first
    order: σ_i² = Σ_j J_ij²·σ_j², J the inverse of the crystal-axis-to-
    Cartesian matrix, built here from ``moment_to_cartesian`` rather than the
    function under test.  A component whose Cartesian sources state no su gets
    none — on 120° axes z draws on Cartn_z alone, so it stays ``None`` while
    x and y, which both draw on Cartn_x and Cartn_y, carry an esd.
    """
    cell = _YMNO3["cell"]
    loop = _moment_loop([("Mn1", "0.0000(3)", "2.9098(5)", "0.0000")],
                        tags=("Cartn_x", "Cartn_y", "Cartn_z"))
    diagnostics: list = []
    read = structure_from_cif(str(_fixture(tmp_path, "YMnO3",
                                           moment_loop=loop)),
                              moment_ions=_IONS["YMnO3"],
                              diagnostics=diagnostics)
    got = [a.moment for a in read.phases[0].atoms if a.moment][0]
    forward = np.column_stack([moment_to_cartesian(np.eye(3)[i], cell)
                               for i in range(3)])
    jac = np.linalg.inv(forward)
    sigma = np.array([0.0003, 0.0005, 0.0])
    want = np.sqrt((jac ** 2) @ sigma ** 2)
    assert got.crystalaxis_x.stderr == pytest.approx(want[0], rel=1e-12)
    assert got.crystalaxis_y.stderr == pytest.approx(want[1], rel=1e-12)
    assert got.crystalaxis_z.stderr is None
    assert got.crystalaxis_x.stderr > 0.0003     # cos 120° mixes y into x
    assert not [d for d in diagnostics if d.code.endswith("_ESD_NOT_STORED")]


def test_a_spherical_rows_su_is_named_where_it_is_not_carried(tmp_path):
    """The other half of item 4: (modulus, polar, azimuth) → components is
    nonlinear and singular on the pole, so the su is not propagated — and is
    reported, ``CIF_MAGNETIC_SPHERICAL_ESD_NOT_STORED``, rather than left as a
    ``None`` that says "not refined".  A row that also states the
    crystal-axis form takes that form's su and raises nothing."""
    loop = _moment_loop([("Mn1", "2.910(5)", "90.0(3)", "90.0")],
                        tags=("spherical_modulus", "spherical_polar",
                              "spherical_azimuthal"))
    diagnostics: list = []
    read = structure_from_cif(str(_fixture(tmp_path, "YMnO3",
                                           moment_loop=loop)),
                              moment_ions=_IONS["YMnO3"],
                              diagnostics=diagnostics)
    got = [a.moment for a in read.phases[0].atoms if a.moment][0]
    assert [p.stderr for p in (got.crystalaxis_x, got.crystalaxis_y,
                               got.crystalaxis_z)] == [None, None, None]
    (named,) = [d for d in diagnostics
                if d.code == "CIF_MAGNETIC_SPHERICAL_ESD_NOT_STORED"]
    assert "Mn1" in named.message
    assert "2.910(5)" in named.message and "90.0(3)" in named.message
    assert "azimuthal = 90.0" not in named.message     # no su, nothing dropped
    label = next(a.label for a in read.phases[0].atoms if a.moment)
    assert named.where == [f"phases.0.atoms.{label}.moment"]

    both = _moment_loop([("Mn1", "1.6801", "3.3602", "0.0",
                          "2.910(5)", "90.0(3)", "90.0")],
                        tags=("crystalaxis_x", "crystalaxis_y", "crystalaxis_z",
                              "spherical_modulus", "spherical_polar",
                              "spherical_azimuthal"))
    quiet: list = []
    structure_from_cif(str(_fixture(tmp_path, "YMnO3", moment_loop=both)),
                       moment_ions=_IONS["YMnO3"], diagnostics=quiet)
    assert not [d for d in quiet
                if d.code == "CIF_MAGNETIC_SPHERICAL_ESD_NOT_STORED"]

def test_two_forms_that_disagree_are_refused_naming_the_site(tmp_path):
    """Both are the same vector in ``cif_mag.dic``, so a file stating two
    different ones contradicts itself and this reader does not pick a side."""
    cell = _YMNO3["cell"]
    wrong = moment_to_cartesian((3.36, 1.68, 0.0), cell)     # x and y swapped
    loop = _moment_loop(
        [("Mn1", "1.68", "3.36", "0.0", *[f"{v:.6f}" for v in wrong])],
        tags=("crystalaxis_x", "crystalaxis_y", "crystalaxis_z",
              "Cartn_x", "Cartn_y", "Cartn_z"))
    with pytest.raises(magcif.MagCifError, match="contradicts itself"):
        _read(tmp_path, "YMnO3", moment_loop=loop)


def test_a_su_is_read_in_the_place_of_the_last_decimal(tmp_path):
    """The CIF su convention, and its three traps, on the parser itself."""
    assert magcif.parse_su("3.7(1)") == (3.7, pytest.approx(0.1))
    assert magcif.parse_su("0.549(12)") == (0.549, pytest.approx(0.012))
    assert magcif.parse_su("1.") == (1.0, None)          # MAGNDATA writes this
    assert magcif.parse_su("-3.03") == (-3.03, None)
    assert magcif.parse_su("123(25)") == (123.0, pytest.approx(25.0))
    with pytest.raises(ValueError, match="exponential"):
        magcif.parse_su("1.2e-3(4)")
    with pytest.raises(ValueError):
        magcif.parse_su("?")


_NULL_COMPONENT_ROWS = {
    # form: (fixture, tags, row with {null} in one component cell)
    "crystal-axis": ("LaMnO3", ("crystalaxis_x", "crystalaxis_y",
                                "crystalaxis_z"),
                     ("Mn1", "3.7(1)", "{null}", "0.00000")),
    "Cartesian": ("YMnO3", ("Cartn_x", "Cartn_y", "Cartn_z"),
                  ("Mn1", "0.0", "2.9098", "{null}")),
    "spherical": ("YMnO3", ("spherical_modulus", "spherical_polar",
                            "spherical_azimuthal"),
                  ("Mn1", "2.9098", "{null}", "90.0")),
}


@pytest.mark.parametrize("null, meaning", [("?", "unknown"),
                                           (".", "inapplicable")])
@pytest.mark.parametrize("form", sorted(_NULL_COMPONENT_ROWS))
def test_a_null_moment_component_is_refused_not_read_as_zero(tmp_path, form,
                                                             null, meaning):
    """#602: ``Mn1 3.7(1) ? 0.0`` was read as (3.7, 0, 0) with nothing said.

    In CIF ``?`` is *unknown* and ``.`` *inapplicable* (the CIF 1.1 syntax
    specification); ``cif_mag.dic`` gives no moment component a
    default, so neither has a value, and a zero is a claim the file did not
    make.  The refusal names the site, the item and what the null means."""
    key, tags, row = _NULL_COMPONENT_ROWS[form]
    loop = _moment_loop([tuple(v.format(null=null) for v in row)], tags=tags)
    item = tags[row.index("{null}") - 1]
    with pytest.raises(magcif.MagCifError) as err:
        _read(tmp_path, key, moment_loop=loop)
    text = str(err.value)
    assert "'Mn1'" in text and f"{form} form" in text
    assert f"_atom_site_moment.{item} = '{null}' ({meaning})" in text


def test_the_same_cell_holding_a_number_reads_that_number(tmp_path):
    """The positive arm of #602: the row the refusal fires on, with a number in
    the null's place, reads that number, so the refusal is about the null."""
    loop = _moment_loop([("Mn1", "3.7(1)", "1.7", "0.00000")],
                        tags=("crystalaxis_x", "crystalaxis_y", "crystalaxis_z"))
    moment = _read(tmp_path, "LaMnO3", moment_loop=loop).phases[0].atoms[1].moment
    assert moment.values() == pytest.approx((3.7, 1.7, 0.0))


def test_a_form_a_row_leaves_entirely_null_is_a_form_it_does_not_use(tmp_path):
    """A loop carrying two forms fills the one a row does not state with ``.``
    in every cell; that row reads from its other form, as before #602.  A
    ``?`` in an su item is an esd not known, which is ``stderr=None``."""
    loop = _moment_loop(
        [("Mn1", "1.68", "3.36", "0.0", "?", ".", ".", ".")],
        tags=("crystalaxis_x", "crystalaxis_y", "crystalaxis_z",
              "crystalaxis_x_su", "Cartn_x", "Cartn_y", "Cartn_z"))
    read = _read(tmp_path, "YMnO3", moment_loop=loop)
    got = [a.moment for a in read.phases[0].atoms if a.moment][0]
    assert got.values() == pytest.approx((1.68, 3.36, 0.0))
    assert got.crystalaxis_x.stderr is None


# ===========================================================================
# 4. the negative controls
# ===========================================================================

_MODULATION = {
    "moment Fourier": "\nloop_\n_atom_site_moment_Fourier.atom_site_label\n"
                      "_atom_site_moment_Fourier.axis\n"
                      "_atom_site_moment_Fourier.wave_vector_seq_id\n"
                      "Mn1 x 1\n",
    "cell wave vector": "\nloop_\n_cell_wave_vector.seq_id\n_cell_wave_vector.x\n"
                        "_cell_wave_vector.y\n_cell_wave_vector.z\n"
                        "1 0.128 0.0 0.0\n",
    "moment special function":
        "\nloop_\n_atom_site_moment_special_func.atom_site_label\n"
        "_atom_site_moment_special_func.sawtooth_ax\n"
        "Mn1 1.0\n",
    "superspace group": "\n_superspace_group.name  'Pnma(00g)s00'\n",
    # CIF data names are case-insensitive, so the category is matched so too
    "cell wave vector, upper case": "\n_CELL_WAVE_VECTOR.SEQ_ID 1\n",
}


@pytest.mark.parametrize("what", sorted(_MODULATION))
def test_a_modulated_magcif_is_refused_by_name(tmp_path, what):
    """A moment that varies from cell to cell has no shape in this model, and
    reading its k = 0 amplitude alone would return a collinear structure for a
    modulated one — a structure that looks complete.

    Refused by **tag**, so the refusal does not depend on this reader
    recognising what the modulation *means*: the category is enough.
    """
    with pytest.raises(magcif.MagCifError, match="modulated magnetic structure"):
        _read(tmp_path, "LaMnO3", extra=_MODULATION[what])


def test_the_modulation_flag_alone_is_enough_to_refuse(tmp_path):
    """``_atom_site_moment.modulation_flag yes`` says the stated components are
    an *average* moment, which is not the moment — so the row is refused even
    with no Fourier loop beside it."""
    loop = _moment_loop([("Mn1", "3.7", "0.0", "0.0", "yes")],
                        tags=("crystalaxis_x", "crystalaxis_y", "crystalaxis_z",
                              "modulation_flag"))
    with pytest.raises(magcif.MagCifError, match="modulation_flag"):
        _read(tmp_path, "LaMnO3", moment_loop=loop)


def test_a_magnetic_supercell_is_refused_naming_what_would_be_needed(tmp_path):
    """The k != 0 fence, and it is a statement about WP-1327's model.

    A commensurate k != 0 structure is stated in its magnetic supercell — the
    generic MAGNDATA record, e.g. ``child_transform_Pp_abc 'a,b,2c;0,0,0'``
    with k = (0, 1, 1/2) — listing the asymmetric unit of its own magnetic
    group in that cell.  WP-1327 builds a magnetic phase in the parent cell,
    and building it from these sites under the parent's operators may place
    atoms the file does not state or count one orbit twice.  The refusal does
    not say which of the two a file would hit: the read in the file's own cell
    (WP-1918 I-c) takes both, and the parent route already detects the double
    count exactly (``_orbit_mismatch``; ruled by Mike, 2026-12-08).

    So it is refused, and the message names the case and what would be needed.
    """
    with pytest.raises(magcif.MagCifError, match="not the parent cell"):
        _read(tmp_path, "LaMnO3", child="a,b,2c;0,0,0", k="0 1 1/2")
    # ...and a k != 0 alone is enough, even with no transform stated
    with pytest.raises(magcif.MagCifError, match="magnetic supercell"):
        _read(tmp_path, "LaMnO3", k="1/2 0 0")



def test_the_parent_record_is_read_as_stated_and_written_back(tmp_path):
    """WP-1918 I-b: ``_parent_space_group`` and ``_parent_propagation_vector``
    are read into one ``MagneticSymmetry.parent`` record, each as stated, and
    no k is reduced: a decimal Γ keeps its spelling.  WP-1911 C-f: the writer
    states the record back, so it survives a round trip, the decimal Γ's
    spelling included."""
    from rietx.schemas.structure import MagneticParent

    structure = _read(tmp_path, "LaMnO3")
    assert structure.phases[0].magnetic_symmetry.parent == MagneticParent(
        space_group="P n m a", child_transform_Pp_abc="a,b,c;0,0,0",
        propagation_vectors=(("0", "0", "0"),))
    stated = _read(tmp_path, "LaMnO3", k="0.0 1 -1.00").phases[0]
    assert stated.magnetic_symmetry.parent.propagation_vectors == (
        ("0.0", "1", "-1.00"),)
    path = tmp_path / "out.mcif"
    structure.to_cif(str(path))
    assert (structure_from_cif(str(path)).phases[0].magnetic_symmetry.parent
            == structure.phases[0].magnetic_symmetry.parent)
    again = tmp_path / "again.mcif"
    rx.Structure(phases=[stated]).to_cif(str(again))
    assert structure_from_cif(str(again)).phases[0].magnetic_symmetry.parent == (
        stated.magnetic_symmetry.parent)


def test_an_integer_k_in_a_centred_parent_is_kept_not_read_as_gamma(tmp_path):
    """WP-1918 I-b and its acceptance: an integer k in an F-centred parent is a
    zone-boundary vector, not Γ.  The file is stated in the parent's own cell
    (|det| = 1), so it reads there as it did, and the record keeps
    k = (1, 0, 0) as the file wrote it, never (0, 0, 0)."""
    phase = _read(tmp_path, "LaMnO3", parent="F m -3 m", k="1 0 0").phases[0]
    assert phase.magnetic_symmetry.parent.space_group == "F m -3 m"
    assert phase.magnetic_symmetry.parent.propagation_vectors == (("1", "0", "0"),)


def test_every_parent_k_is_kept_in_file_order(tmp_path):
    """WP-1918 I-b (ruled by Mike, 2026-12-08): the record keeps every k the
    file states, in its order, so a read and a write keep them all.
    cif_mag.dic's own example, the star of X in an F-centred parent (k1
    [0 0 1], k2 [0 1 0], k3 [1 0 0]), keeps all three and none reads as Γ;
    before this record the file's k was read for the refusal alone and then
    forgotten.  The structure reads exactly as it did with one k.  One k stated
    under both tags is kept once."""
    structure = _read(tmp_path, "LaMnO3", parent="F m -3 m",
                      k="0 0 1]\nk2 [0 1 0]\nk3 [1 0 0")
    parent = structure.phases[0].magnetic_symmetry.parent
    assert parent.space_group == "F m -3 m"
    assert parent.propagation_vectors == (
        ("0", "0", "1"), ("0", "1", "0"), ("1", "0", "0"))
    assert _built(structure.phases[0]) == _built(
        _read(tmp_path, "LaMnO3", parent="F m -3 m", k="1 0 0").phases[0])
    twice = _read(tmp_path, "LaMnO3", k="0 0 0",
                  extra="\n_magnetic_propagation_vector_kxkykz '0 0 0'\n")
    assert twice.phases[0].magnetic_symmetry.parent.propagation_vectors == (
        ("0", "0", "0"),)
    # two rows of the dictionary's own loop are two statements, both kept
    rows = _read(tmp_path, "LaMnO3", k="1 0 0]\nk2 [1 0 0")
    assert rows.phases[0].magnetic_symmetry.parent.propagation_vectors == (
        ("1", "0", "0"), ("1", "0", "0"))


def test_every_parent_k_is_written_back_as_one_keyed_loop(tmp_path):
    """WP-1911 C-f: the record's k go out in one ``_parent_propagation_vector``
    loop keyed ``k1`` … in its order, so the star of X in an F-centred parent
    (cif_mag.dic's own example) reads back with all three, and the second
    write is byte for byte the first."""
    structure = _read(tmp_path, "LaMnO3", parent="F m -3 m",
                      k="0 0 1]\nk2 [0 1 0]\nk3 [1 0 0")
    one, two = tmp_path / "one.mcif", tmp_path / "two.mcif"
    structure.to_cif(str(one))
    assert ("loop_\n_parent_propagation_vector.id\n"
            "_parent_propagation_vector.kxkykz\n"
            "k1 [0 0 1]\nk2 [0 1 0]\nk3 [1 0 0]\n") in one.read_text(encoding="utf-8")
    back = structure_from_cif(str(one))
    assert back.phases[0].magnetic_symmetry.parent == (
        structure.phases[0].magnetic_symmetry.parent)
    back.to_cif(str(two))
    assert one.read_bytes() == two.read_bytes()


def test_a_parent_record_writes_only_what_it_states(tmp_path):
    """A field the record leaves ``None`` is left out of the file, and a phase
    with no parent record writes no ``_parent_*`` item at all."""
    from rietx.schemas.structure import MagneticParent

    phase = _read(tmp_path, "LaMnO3").phases[0]
    for parent, present in (
            (MagneticParent(space_group="P n m a"),
             {"_parent_space_group.name_H-M_alt"}),
            (MagneticParent(propagation_vectors=(("0", "0", "0"),)),
             {"_parent_propagation_vector.id", "_parent_propagation_vector.kxkykz"}),
            (None, set())):
        out = tmp_path / "only.mcif"
        rx.Structure(phases=[phase.model_copy(update={
            "magnetic_symmetry": phase.magnetic_symmetry.model_copy(
                update={"parent": parent})})]).to_cif(str(out))
        written = {line.split()[0] for line in
                   out.read_text(encoding="utf-8").splitlines()
                   if line.startswith("_parent_")}
        assert written == present, parent
        assert structure_from_cif(str(out)).phases[0].magnetic_symmetry.parent == parent


def test_a_displacive_child_states_no_magnetic_k(tmp_path):
    """#2466: ``magnetic_supercell`` keeps a distortion's k on the record, and
    the dictionary's item is a magnetic one.  Written, it also sent files the
    reader reads to the supercell refusal: every child here reads back."""
    from rietx.crystallography.magnetic.supercell import magnetic_supercell
    from tests.test_parent_cell import _candidates, _lamno3

    for group in ("parent", "magnetic"):
        for cand in _candidates((0.5, 0, 0)):
            phase = magnetic_supercell(_lamno3(), cand, nuclear_group=group).phase
            assert phase.magnetic_symmetry.parent.propagation_vectors
            assert phase.magnetic_symmetry.group().is_grey
            out = tmp_path / "child.cif"
            rx.Structure(phases=[phase]).to_cif(str(out))
            assert "_parent_propagation_vector" not in out.read_text(encoding="utf-8")
            back = structure_from_cif(str(out)).phases[0]
            assert len(back.atoms) == len(phase.atoms)


def test_a_parent_k_component_that_is_not_a_number_is_refused_unwritten(tmp_path):
    """``kxkykz`` is three reals, and a component with whitespace or a bracket
    in it would change how the row splits, so the writer refuses it by the
    record's field and index before any file is written."""
    from rietx.schemas.structure import MagneticParent

    phase = _read(tmp_path, "LaMnO3").phases[0]
    bad = phase.model_copy(update={
        "magnetic_symmetry": phase.magnetic_symmetry.model_copy(update={
            "parent": MagneticParent(propagation_vectors=(
                ("0", "0", "0"), ("1/2", "0 0", "0")))})})
    out = tmp_path / "bad.mcif"
    with pytest.raises(magcif.MagCifError,
                       match=r"propagation_vectors\[1\].*'0 0' is not a number"):
        rx.Structure(phases=[bad]).to_cif(str(out))
    assert not out.exists()
    # a fraction over zero is no number either, though it looks like one
    zero = bad.model_copy(update={
        "magnetic_symmetry": bad.magnetic_symmetry.model_copy(update={
            "parent": MagneticParent(propagation_vectors=(("1/0", "0", "0"),))})})
    with pytest.raises(magcif.MagCifError, match="'1/0' is not a number"):
        rx.Structure(phases=[zero]).to_cif(str(out))
    assert not out.exists()
    assert all(magcif._K_NUMERAL.match(c) for c in
               ("0", "-1", "+1/2", "1/02", "0.0", "-1.00", "0.", ".5", "5e-1"))
    # a trailing newline splits the row, and a digit outside ASCII is a file no
    # CIF parser opens
    for component in ("0\n", "\u0660"):
        split = bad.model_copy(update={
            "magnetic_symmetry": bad.magnetic_symmetry.model_copy(update={
                "parent": MagneticParent(
                    propagation_vectors=((component, "0", "0"),))})})
        with pytest.raises(magcif.MagCifError, match="is not a number"):
            rx.Structure(phases=[split]).to_cif(str(out))
        assert not out.exists()


@pytest.mark.parametrize("symbol, setting", [
    ("P 4/n m m", "P 4/n m m:1"),      # bare, and it names two origins
    ("P 4/n m m:2", "P 4/n m m:2"),    # stated
    ("P 4/m m m", "P 4/m m m"),        # one setting: kept as typed
])
def test_a_supercell_files_parent_symbol_names_the_transforms_setting(
        tmp_path, symbol, setting):
    """The child transform is a map from one setting of the parent, so the file
    names that setting.  A bare ``P 4/n m m`` is origin choice 1 here; read as
    choice 2, it puts three quarters of this child's O, carried back through
    the transform, off the parent's orbit.  The check is gemmi's operations of
    the written symbol on the written sites."""
    import gemmi

    from rietx.crystallography.magnetic.isotropy import candidates
    from rietx.crystallography.magnetic.supercell import magnetic_supercell

    xyz = (0.1, 0.23, 0.31)
    phase = _supercell_phase()
    parent = phase.model_copy(update={
        "space_group": symbol, "magnetic_symmetry": None, "atoms": [
            phase.atoms[0].model_copy(update={"label": "Mn1", "moment": None}),
            phase.atoms[0].model_copy(update={
                "label": "O1", "species": "O", "moment": None,
                **{n: phase.atoms[0].x.model_copy(update={"value": v})
                   for n, v in zip("xyz", xyz, strict=True)}})]})
    child = magnetic_supercell(
        parent, candidates(symbol, (0.0, 0.0, 0.0), (0, 0, "1/2")).candidates[0],
        magnetic_species=["Mn1"], ion={"Mn1": "Mn3+"}).phase
    path = tmp_path / "child.mcif"
    rx.Structure(phases=[child]).to_cif(str(path))
    block = gemmi.cif.read(str(path)).sole_block()
    written = gemmi.cif.as_string(
        block.find_value("_parent_space_group.name_H-M_alt"))
    assert written == setting
    assert gemmi.cif.as_string(block.find_value(
        "_parent_space_group.child_transform_Pp_abc")) == "a,b,2c;0,0,0"
    orbit = [op.apply_to_xyz(list(xyz))
             for op in gemmi.SpaceGroup(written).operations()]
    rows = [r for r in block.find("_atom_site_", [
        "type_symbol", "fract_x", "fract_y", "fract_z"]) if r[0] == "O"]
    assert rows
    for row in rows:
        x, y, z = (float(v) for v in list(row)[1:])
        assert any(all(abs((a - b + 0.5) % 1.0 - 0.5) < 1e-9 for a, b in
                       zip((x, y, 2 * z), image, strict=True))
                   for image in orbit), list(row)


def test_a_document_with_propagation_vector_parent_opens(tmp_path):
    """WP-1918 I-b: ``propagation_vector_parent`` vanished with no alias, and a
    document written before still opens, its k the one entry of
    ``parent.propagation_vectors``.  An explicit new-name value wins."""
    from rietx.schemas.structure import MagneticParent, MagneticSymmetry

    old = {"operations": ["x,y,z,+1"], "propagation_vector_parent": ["1/2", "0", "0"]}
    assert MagneticSymmetry.model_validate(old).parent == MagneticParent(
        propagation_vectors=(("1/2", "0", "0"),))
    both = {**old, "parent": {"space_group": "P n m a",
                              "propagation_vectors": [["0", "0", "1/2"]]}}
    assert MagneticSymmetry.model_validate(both).parent == MagneticParent(
        space_group="P n m a", propagation_vectors=(("0", "0", "1/2"),))
    partial = {**old, "parent": {"space_group": "P n m a"}}
    assert MagneticSymmetry.model_validate(partial).parent == MagneticParent(
        space_group="P n m a", propagation_vectors=(("1/2", "0", "0"),))
    assert MagneticSymmetry.model_validate(
        {**old, "propagation_vector_parent": None}).parent is None
    # through a whole saved Structure, as a project's JSON stores it
    structure = _read(tmp_path, "LaMnO3")
    blob = json.loads(structure.model_dump_json())
    blob["phases"][0]["magnetic_symmetry"].pop("parent")
    blob["phases"][0]["magnetic_symmetry"]["propagation_vector_parent"] = ["0", "0", "1/2"]
    back = rx.Structure.model_validate(blob)
    assert back.phases[0].magnetic_symmetry.parent.propagation_vectors == (
        ("0", "0", "1/2"),)
    with pytest.raises(ValueError, match="child_transform_Pp_abc"):
        MagneticParent(child_transform_Pp_abc="2a,b")
    with pytest.raises(ValueError, match="propagation_vectors=None"):
        MagneticParent(propagation_vectors=())
    # an instance takes the old k too, never drops it
    assert MagneticSymmetry(
        operations=["x,y,z,+1"], parent=MagneticParent(space_group="P n m a"),
        propagation_vector_parent=("1/2", "0", "0")).parent == MagneticParent(
        space_group="P n m a", propagation_vectors=(("1/2", "0", "0"),))


def test_the_manual_describes_the_transform_tag_the_writer_writes():
    """Review of #628, item 1: ``using/exports.md`` still said a supercell's
    ``setting`` prose was copied into ``transform_BNS_Pp_abc``, which this
    writer no longer does (the test above).  The manual page that states what
    goes into the tag must say it is left out for anything that is not a (P,p)
    transform, and no page may say prose is copied into it."""
    root = Path(__file__).resolve().parents[1] / "docs" / "docs"
    for page in root.rglob("*.md"):
        text = " ".join(page.read_text(encoding="utf-8").split())
        assert "copied verbatim into `_space_group_magn.transform_BNS_Pp_abc`" \
            not in text, page
    chapter = root / "reference" / "structure-files.md"
    text = " ".join(chapter.read_text(encoding="utf-8").split())
    assert "(P,p) transform" in text or "(P,p) from the current" in text, chapter
    assert "left out" in text, chapter

def _supercell_phase():
    """A phase ``magnetic_supercell`` built (#477): P 4/m m m doubled along c,
    k = (0, 0, 1/2), stated in the magnetic cell, one nuclear orbit split into
    its magnetic sites."""
    from rietx.crystallography.magnetic.isotropy import candidates
    from rietx.crystallography.magnetic.supercell import magnetic_supercell
    from rietx.schemas.structure import Atom, Cell, Phase

    def p(v):
        return rx.Parameter(value=v)

    parent = Phase(
        name="tetragonal", space_group="P 4/m m m",
        cell=Cell(a=p(4.0), b=p(4.0), c=p(4.2), alpha=p(90.0), beta=p(90.0),
                  gamma=p(90.0)),
        atoms=[Atom(label="Mn1", species="Mn", x=p(0.0), y=p(0.0), z=p(0.0),
                    biso=p(0.4)),
               Atom(label="O1", species="O", x=p(0.5), y=p(0.5), z=p(0.5),
                    biso=p(0.6))])
    truth = candidates("P 4/m m m", (0.0, 0.0, 0.0), (0, 0, "1/2"))[0]
    return magnetic_supercell(parent, truth, magnetic_species=["Mn1"],
                              ion={"Mn1": "Mn3+"}, magnitude=3.0).phase


def test_a_magnetic_supercell_phase_states_its_parent_in_its_own_cell(tmp_path):
    """WP-1911 C-f: a supercell phase is written as magCIF states one, in its
    own cell with its own operator loops, beside the parent's symbol, the
    child transform and k, and the nuclear group's own symbol and operation
    loop.  The parent record the reader keeps from that file is the one the
    phase holds."""
    import gemmi

    phase = _supercell_phase()
    stated = phase.magnetic_symmetry.parent
    assert stated.space_group == "P 4/m m m"
    assert stated.child_transform_Pp_abc is not None
    assert stated.propagation_vectors is not None
    path = tmp_path / "supercell.mcif"
    structure_to_cif(rx.Structure(phases=[phase]), str(path))
    text = path.read_text(encoding="utf-8")
    block = gemmi.cif.read(str(path)).sole_block()

    assert magcif.read_parent(block, text, str(path)) == stated
    assert "loop_\n_parent_propagation_vector.id\n_parent_propagation_vector.kxkykz\n" \
        f"k1 [{' '.join(stated.propagation_vectors[0])}]\n" in text
    assert list(block.find_values("_space_group_symop_magn_operation.xyz")) == (
        phase.magnetic_symmetry.operations)
    assert block.find_value("_space_group_name_H-M_alt") is not None
    assert len(block.find_values("_space_group_symop_operation_xyz")) > 0


@pytest.mark.xfail(strict=True, raises=magcif.MagCifError,
                   reason="WP-1918 I-c reads a k != 0 supercell magCIF in its "
                          "own cell; until it lands the reader refuses the "
                          "file C-f writes")
def test_a_magnetic_supercell_phase_reads_back_with_its_parent_and_k(tmp_path):
    """WP-1911 C-f's acceptance, with WP-1918 I-c: a written k != 0 phase
    reads back in its own cell with its parent and k.  Operators, moments,
    positions and the predicted pattern survive, and so does
    ``MagneticSymmetry.parent``.  Strict: it fails once I-c lifts the
    refusal, so the marker is removed with it."""
    phase = _supercell_phase()
    path = tmp_path / "supercell.mcif"
    structure_to_cif(rx.Structure(phases=[phase]), str(path))
    try:
        back = structure_from_cif(str(path)).phases[0]
    except magcif.MagCifError as refused:
        # only the supercell refusal I-c lifts keeps this an expected failure
        assert "not the parent cell" in str(refused)
        raise

    assert back.space_group == phase.space_group
    assert [(a.label, a.x.value, a.y.value, a.z.value) for a in back.atoms] == [
        (a.label, a.x.value, a.y.value, a.z.value) for a in phase.atoms]
    for field in ("operations", "centerings", "bns_number", "setting", "parent"):
        assert (getattr(back.magnetic_symmetry, field)
                == getattr(phase.magnetic_symmetry, field)), field
    assert {a.label: (a.moment.values(), a.moment.ion) for a in back.atoms
            if a.moment is not None} == {
        a.label: (a.moment.values(), a.moment.ion) for a in phase.atoms
        if a.moment is not None}

    # the phase scale is a fit quantity a magCIF does not carry, and the
    # statement's is the parent's over |det P|², so the read-back takes it
    grid = np.linspace(10.0, 90.0, 2001)
    instrument = rx.Instrument.constant_wavelength_neutron(1.54, fwhm_deg=0.35)
    y0, y1 = (np.asarray(rx.Refinement(rx.Structure(phases=[ph]),
                                       instrument).predict(grid))
              for ph in (phase, back.model_copy(update={
                  "name": phase.name, "scale": phase.scale.model_copy()})))
    assert np.max(np.abs(y1 - y0)) <= 1e-9 * np.max(y0)


def _written_transform(tmp_path, phase) -> list[str]:
    path = tmp_path / "transform.mcif"
    structure_to_cif(rx.Structure(phases=[phase]), str(path))
    return [line.split(None, 1)[1].strip("'\"")
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.startswith("_space_group_magn.transform_BNS_Pp_abc")]


def _mnf2(magnetic_symmetry):
    from rietx.schemas.structure import Atom, Cell, Moment, Phase

    def p(v):
        return rx.Parameter(value=v)

    return Phase(
        name="MnF2", space_group="P 42/m n m",
        cell=Cell(a=p(4.87), b=p(4.87), c=p(3.31), alpha=p(90.0), beta=p(90.0),
                  gamma=p(90.0)),
        atoms=[Atom(label="Mn1", species="Mn", x=p(0.0), y=p(0.0), z=p(0.0),
                    biso=p(0.3),
                    moment=Moment.from_values((0.0, 0.0, 4.6), "Mn2+")),
               Atom(label="F1", species="F", x=p(0.305), y=p(0.305), z=p(0.0),
                    biso=p(0.3))],
        magnetic_symmetry=magnetic_symmetry)


def test_the_transform_tag_holds_a_transform_or_is_not_written(tmp_path):
    """#610: ``transform_BNS_Pp_abc`` received free text — the database's
    "BNS standard setting (spglib magnetic database, …)" and the supercell's
    "child cell a,b,2c;0,0,0 of P 4/m m m" — which rietx's own parser refuses.

    ``cif_mag.dic`` defines the item as the (P,p) from the current setting to
    the BNS one, with a semicolon between the parts.  A group built from its
    number is in the BNS standard setting, so it is the identity; the supercell
    builder does not derive one (its parent -> child map is a different
    transform), so the tag is omitted; prose a caller put in ``setting`` is
    omitted too.  Every value written parses."""
    from rietx.crystallography.magnetic.isotropy import candidates
    from rietx.crystallography.magnetic.operators import parse_transform
    from rietx.crystallography.magnetic.supercell import magnetic_supercell
    from rietx.schemas.structure import Atom, Cell, MagneticSymmetry, Phase

    database = MagneticSymmetry.model_validate("136.499")
    assert database.setting == "a,b,c;0,0,0"
    assert _written_transform(tmp_path, _mnf2(database)) == ["a,b,c;0,0,0"]

    prose = database.model_copy(update={"setting": "BNS standard setting "
                                        "(spglib magnetic database)"})
    assert _written_transform(tmp_path, _mnf2(prose)) == []
    stated = database.model_copy(update={"setting": "b,-a,c;0,0,0"})
    (written,) = _written_transform(tmp_path, _mnf2(stated))
    assert written == "b,-a,c;0,0,0"
    parse_transform(written)

    def p(v):
        return rx.Parameter(value=v)

    parent = Phase(
        name="tetragonal", space_group="P 4/m m m",
        cell=Cell(a=p(4.0), b=p(4.0), c=p(4.2), alpha=p(90.0), beta=p(90.0),
                  gamma=p(90.0)),
        atoms=[Atom(label="Mn1", species="Mn", x=p(0.0), y=p(0.0), z=p(0.0),
                    biso=p(0.4))])
    truth = candidates("P 4/m m m", (0.0, 0.0, 0.0), (0, 0, "1/2"))[0]
    child = magnetic_supercell(parent, truth, magnetic_species=["Mn1"],
                               ion={"Mn1": "Mn3+"}, magnitude=3.0)
    assert child.phase.magnetic_symmetry.setting is None
    assert child.transform in child.phase.name
    assert _written_transform(tmp_path, child.phase) == []


def test_an_all_integer_k_is_gamma_not_a_supercell(tmp_path):
    """D2: k = (1, 1, 1) is Gamma identically -- a propagation vector is only
    ever physically meaningful modulo the reciprocal lattice, so an all-integer
    nonzero k states no enlargement at all and must read exactly like k = 0.

    Before the fix, ``is_commensurate_zero`` compared each component against
    literal ``0.0``, so every all-integer k != (0, 0, 0) -- (1, 1, 1), (0, 0, 1),
    (1, 0, 0), all present in the MAGNDATA corpus -- was refused as if it were a
    genuine k != 0 magnetic supercell, even with an identity child transform
    stating no cell enlargement.
    """
    structure = _read(tmp_path, "LaMnO3", k="1 1 1")
    baseline = _read(tmp_path, "LaMnO3")
    # the file's own stated k is still carried verbatim (it is not silently
    # rewritten to (0, 0, 0)) -- what changes is that it no longer triggers
    # the supercell refusal, and the moments/symmetry read exactly as k = 0's
    phase, base_phase = structure.phases[0], baseline.phases[0]
    assert phase.space_group == base_phase.space_group
    assert {a.label: a.moment.model_dump(mode="json") for a in phase.atoms
            if a.moment is not None} == {
        a.label: a.moment.model_dump(mode="json") for a in base_phase.atoms
        if a.moment is not None}
    # ...and a single-component integer offset reads the same way
    structure2 = _read(tmp_path, "LaMnO3", k="0 0 1")
    phase2 = structure2.phases[0]
    assert phase2.space_group == base_phase.space_group
    # negative control: a genuine non-integer commensurate k != 0 is still refused
    with pytest.raises(magcif.MagCifError, match="magnetic supercell"):
        _read(tmp_path, "LaMnO3", k="1/2 0 0")
    # ...and a mix of an integer and a genuine fractional component is refused too
    with pytest.raises(magcif.MagCifError, match="magnetic supercell"):
        _read(tmp_path, "LaMnO3", k="1 1/2 0")



def test_a_decimal_k_that_is_exactly_an_integer_is_gamma(tmp_path):
    """Review of #478, follow-up: ``[0.0 0.0 0.0]`` was refused as "not a
    rational, so this is an incommensurate structure".  A decimal whose
    fraction is all zeros is an integer and reads as Γ; nothing else a decimal
    can say is taken — ``0.5`` and ``0.128`` still refuse."""
    baseline = _built(_read(tmp_path, "LaMnO3").phases[0])
    for k in ("0.0 0.0 0.0", "1.0 0 -1.00", "0. 0 0"):
        assert _built(_read(tmp_path, "LaMnO3", k=k).phases[0]) == baseline
    assert magcif.is_commensurate_zero(("0.0", "1.0", "-2.000"))
    assert not magcif.is_commensurate_zero(("0.0", "0.0", "0.5"))
    with pytest.raises(magcif.MagCifError, match="not judged commensurate or incommensurate"):
        _read(tmp_path, "LaMnO3", k="0.0 0.0 0.5")
    with pytest.raises(magcif.MagCifError, match="magnetic supercell"):
        _read(tmp_path, "LaMnO3", k="0.0 0.0 1/2")

def test_a_k_given_only_under_the_draft_kvector_tag_still_reaches_the_supercell_refusal(
        tmp_path):
    """Review of #1257, follow-up 1: ``refuse_a_magnetic_supercell`` read only
    ``_parent_propagation_vector.kxkykz``, so a file stating k != 0 under the
    draft's ``_magnetic_propagation_vector_kxkykz`` alone skipped the refusal.
    Quoted loop rows, a bracketed value and a single-item spelling all count;
    k = 0 under that tag still reads (the control beside the dictionary's
    items, as in the test above)."""
    for value in ("1 '1/2 0 0'", "1 [1/2 0 0]"):
        extra = ("\nloop_\n_magnetic_propagation_vector_seq_id\n"
                 f"_magnetic_propagation_vector_kxkykz\n{value}\n")
        with pytest.raises(magcif.MagCifError, match="magnetic supercell") as e:
            _read(tmp_path, "LaMnO3", extra=extra)
        assert "_magnetic_propagation_vector_kxkykz" in str(e.value)
    with pytest.raises(magcif.MagCifError, match="magnetic supercell"):
        _read(tmp_path, "LaMnO3",
              extra="\n_magnetic_propagation_vector_kxkykz '0 1/2 0'\n")
    assert magcif.propagation_vectors(
        "_magnetic_propagation_vector_kxkykz '1/2 0 0'\n") == (
        ("1/2", "0", "0"),)
    baseline = _stored(_read(tmp_path, "LaMnO3").phases[0])
    zero = ("\nloop_\n_magnetic_propagation_vector_seq_id\n"
            "_magnetic_propagation_vector_kxkykz\n1 '0 0 0'\n")
    assert _stored(_read(tmp_path, "LaMnO3", extra=zero).phases[0]) == baseline


def test_a_draft_tag_inside_a_text_field_is_not_a_draft_tag(tmp_path):
    """Review of #1257, follow-up 2: ``refuse_draft_tags`` matched
    ``^\\s*<tag>`` over the raw text, so a line of a semicolon text field that
    began with a draft tag refused a dictionary-conformant file.  The field's
    content is prose, not a tag; a real draft tag outside it still refuses."""
    field = ("\n_publ_section_comment\n;\n"
             "_magnetic_atom_site_moment_label is the draft's name for it.\n"
             "  _magnetic_cell_length_a likewise.\n;\n")
    baseline = _stored(_read(tmp_path, "LaMnO3").phases[0])
    assert _stored(_read(tmp_path, "LaMnO3", extra=field).phases[0]) == baseline
    with pytest.raises(magcif.MagCifError,
                       match="pre-2016 draft magnetic-CIF tags") as e:
        _read(tmp_path, "LaMnO3",
              extra=field + "\n_magnetic_cell_length_b  5.0\n")
    assert "_magnetic_cell_length_b" in str(e.value)
    assert "_magnetic_cell_length_a" not in str(e.value)
    # the helper keeps the delimiters and the line count
    text = "a\n;\n_x\n;\nb"
    assert magcif._without_text_fields(text) == "a\n;\n\n;\nb"


def test_every_raw_text_scan_skips_text_fields(tmp_path):
    """Review of #1284, item 1 (``refuse_modulation``): ``refuse_draft_tags``
    was one of four raw-text scans of one shape.  A file whose only matching
    lines sit in a ``_publ_section_comment`` reads, and the same line outside
    a field still refuses."""
    field = ("\n_publ_section_comment\n;\n_atom_site_moment_Fourier_param is "
             "the modulated moment's name.\n;\n")
    baseline = _stored(_read(tmp_path, "LaMnO3").phases[0])
    assert _stored(_read(tmp_path, "LaMnO3", extra=field).phases[0]) == baseline
    with pytest.raises(magcif.MagCifError, match="modulated"):
        _read(tmp_path, "LaMnO3",
              extra="\n_atom_site_moment_Fourier_param_id 1\n")


def test_a_k_quoted_in_a_text_field_is_not_a_k(tmp_path):
    """Review of #1284, item 1 (``propagation_vectors``): a k quoted in prose
    is not a k, under either spelling, so a nuclear-cell file is not refused."""
    baseline = _stored(_read(tmp_path, "LaMnO3").phases[0])
    for tag in ("_parent_propagation_vector.kxkykz [1/2 0 0]",
                "_magnetic_propagation_vector_kxkykz '1/2 0 0'"):
        field = f"\n_publ_section_comment\n;\n{tag}\n;\n"
        assert magcif.propagation_vectors(field) == ()
        assert _stored(_read(tmp_path, "LaMnO3", extra=field).phases[0]) == baseline
    assert magcif.propagation_vectors(
        "_parent_propagation_vector.kxkykz [1/2 0 0]\n") == (("1/2", "0", "0"),)


def test_a_moment_tag_in_a_text_field_does_not_make_a_cif_magnetic(tmp_path):
    """Review of #1284, item 1 (``_magnetic_content``): a nuclear CIF whose
    prose mentions ``_atom_site_moment.`` stays on the nuclear arm."""
    from rietx.crystallography import cif
    prose = "\n_publ_section_comment\n;\n_atom_site_moment.label is a tag.\n;\n"
    nuclear = (Path(__file__).parent / "data" / "fluorapatite.cif").read_text(encoding="utf-8")
    assert not cif._magnetic_content(nuclear + prose)
    assert cif._magnetic_content(nuclear + "\n_atom_site_moment.label x\n")
    path = tmp_path / "n.cif"
    path.write_text(nuclear + prose, encoding="utf-8")
    assert structure_from_cif(str(path)).phases[0].magnetic_symmetry is None


def test_the_supercell_refusal_names_the_k_tag_the_file_used(tmp_path):
    """Review of #1284, item 2: the refusal named both spellings for every
    file.  It now names the one(s) the file stated, with that tag's k."""
    with pytest.raises(magcif.MagCifError, match="magnetic supercell") as e:
        _read(tmp_path, "LaMnO3", k="1/2 0 0")
    msg = str(e.value)
    assert "_parent_propagation_vector.kxkykz [1/2 0 0]" in msg
    assert "_magnetic_propagation_vector_kxkykz" not in msg
    with pytest.raises(magcif.MagCifError, match="magnetic supercell") as e:
        _read(tmp_path, "LaMnO3", k="0 0 0",
              extra="\n_magnetic_propagation_vector_kxkykz '0 1/2 0'\n")
    msg = str(e.value)
    assert "_magnetic_propagation_vector_kxkykz [0 1/2 0]" in msg
    assert "_parent_propagation_vector" not in msg


def test_a_k_column_listed_before_its_id_is_read(tmp_path):
    """Review of #1284, follow-up 1: both k readers stopped the value at the
    next tag line, so they saw a loop's rows only when ``kxkykz`` was its last
    column, and a k != 0 listed before its ``id`` read as Γ.  The column is
    found by the loop's header now, the rows are read in order, and k = 0 in
    the reordered loop still reads."""
    def reordered(k):
        path = _fixture(tmp_path, "LaMnO3", k=k)
        text = path.read_text(encoding="utf-8")
        swapped = text.replace(
            "_parent_propagation_vector.id\n_parent_propagation_vector.kxkykz\n"
            f"k1 [{k}]\n",
            "_parent_propagation_vector.kxkykz\n_parent_propagation_vector.id\n"
            f"[{k}] k1\n")
        assert swapped != text
        path.write_text(swapped, encoding="utf-8")
        return structure_from_cif(str(path), moment_ions=_IONS["LaMnO3"])

    with pytest.raises(magcif.MagCifError, match="magnetic supercell") as e:
        reordered("1/2 0 0")
    assert "_parent_propagation_vector.kxkykz [1/2 0 0]" in str(e.value)
    baseline = _stored(_read(tmp_path, "LaMnO3").phases[0])
    assert _stored(reordered("0 0 0").phases[0]) == baseline
    draft = ("\nloop_\n_magnetic_propagation_vector_kxkykz\n"
             "_magnetic_propagation_vector_seq_id\n'1/2 0 0' 1\n")
    with pytest.raises(magcif.MagCifError, match="magnetic supercell") as e:
        _read(tmp_path, "LaMnO3", extra=draft)
    assert "_magnetic_propagation_vector_kxkykz [1/2 0 0]" in str(e.value)
    assert magcif.propagation_vectors(
        "loop_\n_parent_propagation_vector.kxkykz\n"
        "_parent_propagation_vector.id\n[0 0 0] k1\n[1/2 0 0] k2\n") == (
        ("0", "0", "0"), ("1/2", "0", "0"))


def test_the_draft_reader_reads_an_unquoted_four_token_row_as_id_and_k(tmp_path):
    """Review of #1284, follow-up 2: the draft reader's fallback for a row with
    no quote or bracket had no test.  It reads ``id k1 k2 k3`` from a row of
    exactly four tokens, so a malformed k != 0 row errs toward the refusal
    rather than reading as Γ, and no other row shape is guessed into a k.
    Pinned as it stands."""
    loop = ("\nloop_\n_magnetic_propagation_vector_seq_id\n"
            "_magnetic_propagation_vector_kxkykz\n{row}\n")
    assert magcif.propagation_vectors(loop.format(row="1 1/2 0 0")) == (
        ("1/2", "0", "0"),)
    with pytest.raises(magcif.MagCifError, match="magnetic supercell") as e:
        _read(tmp_path, "LaMnO3", extra=loop.format(row="1 1/2 0 0"))
    assert "_magnetic_propagation_vector_kxkykz [1/2 0 0]" in str(e.value)
    for row in ("1/2 0 0", "1 1/2 0 0 0", "1 1/2 0"):
        assert magcif.propagation_vectors(loop.format(row=row)) == ()


def test_a_commented_out_k_is_not_a_k(tmp_path):
    """Review of #1284, round-2 follow-up 1: a ``#`` that begins a token
    outside a quoted string starts a CIF comment, but both k readers read a
    commented-out k line as a k, so a nuclear-cell file was refused.  A
    trailing comment no longer adds its k beside the real one, and a ``#``
    inside a token or a quoted string is still data."""
    baseline = _stored(_read(tmp_path, "LaMnO3").phases[0])
    for line in ("# _parent_propagation_vector.kxkykz [1/2 0 0]",
                 "#_magnetic_propagation_vector_kxkykz '1/2 0 0'"):
        assert magcif.propagation_vectors(line + "\n") == ()
        assert _stored(_read(tmp_path, "LaMnO3",
                             extra=f"\n{line}\n").phases[0]) == baseline
    assert magcif.propagation_vectors(
        "_parent_propagation_vector.kxkykz [0 0 0]  # was [1/2 0 0]\n") == (
        ("0", "0", "0"),)
    for row in ("' #1' [1/2 0 0]", "k#1 [1/2 0 0]"):
        assert magcif.propagation_vectors(
            "loop_\n_parent_propagation_vector.id\n"
            f"_parent_propagation_vector.kxkykz\n{row}\n") == (("1/2", "0", "0"),)


def test_a_k_on_a_text_field_s_opening_line_is_not_a_k(tmp_path):
    """Review of #1284, round-2 follow-up 2: text after the ``;`` that opens a
    field is the field's first line in CIF 1.1, but ``_without_text_fields``
    kept that line whole, so a k written there read as one.  It keeps only the
    ``;`` and the line count now, and a closing line stays whole."""
    baseline = _stored(_read(tmp_path, "LaMnO3").phases[0])
    for tag in ("_parent_propagation_vector.kxkykz [1/2 0 0]",
                "_magnetic_propagation_vector_kxkykz '1/2 0 0'"):
        field = f"\n_publ_section_comment\n;{tag}\nmore prose\n;\n"
        assert magcif.propagation_vectors(field) == ()
        assert _stored(_read(tmp_path, "LaMnO3", extra=field).phases[0]) == baseline
    assert magcif._without_text_fields(";a tag\nprose\n; after") == ";\n\n; after"


def test_a_quoted_bracketed_k_is_read(tmp_path):
    """First review of #1378, item 1: ``main`` searched the whole value for the
    bracket, so ``'[1/2 0 0]'`` (the quoted form CIF 1.1 asks of a value with
    spaces) read as k; the new value pattern took it as one quoted token and
    ``_k_components`` rejected its opening quote, so the k read as Γ.  One level
    of quotes comes off first."""
    for k in ("'[1/2 0 0]'", '"[1/2 0 0]"'):
        for text in (f"_parent_propagation_vector.kxkykz {k}\n",
                     f"loop_\n_parent_propagation_vector.id\n"
                     f"_parent_propagation_vector.kxkykz\nk1 {k}\n",
                     f"loop_\n_parent_propagation_vector.kxkykz\n"
                     f"_parent_propagation_vector.id\n{k} k1\n"):
            assert magcif.propagation_vectors(text) == (("1/2", "0", "0"),)
    path = _fixture(tmp_path, "LaMnO3", k="1/2 0 0")
    text = path.read_text(encoding="utf-8")
    assert "k1 [1/2 0 0]" in text
    path.write_text(text.replace("k1 [1/2 0 0]", "k1 '[1/2 0 0]'"),
                    encoding="utf-8")
    with pytest.raises(magcif.MagCifError, match="magnetic supercell"):
        structure_from_cif(str(path), moment_ions=_IONS["LaMnO3"])
    # the dictionary's tag still takes no bare quoted list
    assert magcif.propagation_vectors(
        "_parent_propagation_vector.kxkykz '1/2 0 0'\n") == ()


def test_a_loop_holding_a_text_field_never_hides_a_k(tmp_path):
    """First review of #1378, item 2: a text field leaves its two ``;`` lines
    as tokens, so a row count that came out whole by accident lost the second k.
    A loop holding one is read as a malformed loop, where every quoted or
    bracketed value counts."""
    text = ("loop_\n_parent_propagation_vector.kxkykz\n"
            "_parent_propagation_vector.note\n[0 0 0]\n;\nfirst\n;\n"
            "[1/2 0 0]\n;\nsecond\n;\n")
    assert magcif.propagation_vectors(text) == (
        ("0", "0", "0"), ("1/2", "0", "0"))


def test_a_decimal_k_in_the_parent_cell_is_refused_with_its_own_sentence(tmp_path):
    """#1833, item 2 (WP-1918 I-a): a decimal k with no supercell transform
    gets its own lead-in and its own "what would be needed", a modulated-moment
    model naming #678, and none of the supercell sentences.  The k is not
    called incommensurate either: a decimal is not judged (review of #478).
    Shaped on Fe₂SiO₄'s file (k [0.7757 0 0] in the parent cell; the deposit
    doi:10.7488/ds/2439), synthetic here."""
    with pytest.raises(magcif.MagCifError) as err:
        _read(tmp_path, "LaMnO3", k="0.7757 0 0")
    msg = str(err.value)
    assert "states a k ≠ 0 in the parent cell" in msg
    assert "[0.7757 0 0]" in msg
    assert "not judged commensurate or incommensurate" in msg
    assert "modulated-moment (superspace) model" in msg and "#678" in msg
    assert "not the parent cell" not in msg
    assert "nuclear space group of the supercell" not in msg


def test_a_decimal_k_in_a_supercell_is_commensurate(tmp_path):
    """#1833, item 1 (WP-1918 I-a): a k written as decimals in a file whose
    child transform is a supercell is never called incommensurate.  Whether it
    repeats in that cell is computed exactly, Pᵀk with no tolerance (ruled by Mike
    2026-12-10).  Where it does, the refusal says k is
    commensurate with that cell: MnO's shape (k [0.5 0.5 0.5],
    '2a,2b,2c;0,0,0', |det| = 8), synthetic here.  Where it does not, the
    decimals may round a k that does (``0.3333`` in ``3c``), so the refusal
    claims only what the file states: Yue's ``0.128`` in ``7c`` from the
    review of #2101, item 1, which the determinant alone had called
    commensurate."""
    with pytest.raises(magcif.MagCifError) as err:
        _read(tmp_path, "LaMnO3", child="2a,2b,2c;0,0,0", k="0.5 0.5 0.5")
    msg = str(err.value)
    assert "[0.5 0.5 0.5]" in msg
    assert ("commensurate k ≠ 0 structure stated in its magnetic supercell "
            "of 8 parent cells; k is commensurate with that cell: in the child "
            "cell's basis it is Pᵀk = [1 1 1], integral") in msg
    assert "incommensurate" not in msg
    for child, k, size in (("a,b,7c;0,0,0", "0 0 0.128", 7),
                           ("a,b,3c;0,0,0", "0 0 0.3333", 3)):
        with pytest.raises(magcif.MagCifError) as err:
            _read(tmp_path, "LaMnO3", child=child, k=k)
        msg = str(err.value)
        assert f"[{k}]" in msg
        assert (f"The file states this k with a supercell of {size} parent "
                f"cells, so it is treated as commensurate with that cell."
                ) in msg
        # the claim the code did not check is not made anywhere else in the
        # message either (a decimal misfit says only what the file states)
        assert "commensurate k ≠ 0 structure" not in msg
        assert "determinant settles" not in msg
        assert "contradict" not in msg and "Pᵀk" not in msg
        assert "incommensurate" not in msg
        assert "WP-1918 plans" in msg


def test_a_rational_k_in_a_supercell_is_checked_exactly(tmp_path):
    """Ruled by Mike 2026-12-10: a k written as rationals is the value
    it states, so Pᵀk decides exactly whether it repeats in the child cell.
    1/7 in ``a,b,7c`` does (Pᵀk = [0 0 1]).  1/3 in ``a,b,2c`` does not
    (Pᵀk = [0 0 2/3]), and the refusal names the contradiction, k, the
    transform and Pᵀk, and points at no reading in the file's own cell,
    which could not repair a file that contradicts itself (3 of 881
    MAGNDATA supercell files with k ≠ 0 have this shape; the review of
    #2101, item 1)."""
    with pytest.raises(magcif.MagCifError) as err:
        _read(tmp_path, "LaMnO3", child="a,b,7c;0,0,0", k="0 0 1/7")
    msg = str(err.value)
    assert ("magnetic supercell of 7 parent cells; k is commensurate with "
            "that cell: in the child cell's basis it is Pᵀk = [0 0 1]") in msg
    assert "contradict" not in msg
    with pytest.raises(magcif.MagCifError) as err:
        _read(tmp_path, "LaMnO3", child="a,b,2c;0,0,0", k="0 0 1/3")
    msg = str(err.value)
    assert "'a,b,2c;0,0,0', |det| = 2" in msg
    assert "[0 0 1/3]" in msg
    assert "the two contradict each other" in msg
    assert "Pᵀk = [0 0 2/3], which is not integral" in msg
    assert "WP-1918 plans" not in msg
    assert "treated as commensurate" not in msg
    assert "incommensurate" not in msg


def test_a_k_zero_superstructure_is_named_as_one(tmp_path):
    """WP-1918 I-a: an enlarged child cell with k = 0 is the nuclear
    structure's own superstructure, not a magnetic supercell, and a child cell
    smaller than the parent's is named as that, with k = 0 or k ≠ 0."""
    with pytest.raises(magcif.MagCifError) as err:
        _read(tmp_path, "LaMnO3", child="2a,b,c;0,0,0", k="0 0 0")
    msg = str(err.value)
    assert "|det| = 2, and it states k = 0" in msg
    assert "k = 0 nuclear superstructure of the parent" in msg
    assert "magnetic supercell" not in msg
    with pytest.raises(magcif.MagCifError) as err:
        _read(tmp_path, "LaMnO3", child="a/2,b,c;0,0,0", k="0 0 0")
    msg = str(err.value).split(".mcif", 1)[1]
    assert "a cell smaller than the parent cell" in msg
    assert "|det| = 1/2" in msg
    assert "superstructure" not in msg
    # the review of #2101, item 2: with k ≠ 0 too, a smaller cell is named as
    # that, with the k the file states, and never as a supercell of 1/2 cells
    with pytest.raises(magcif.MagCifError) as err:
        _read(tmp_path, "LaMnO3", child="a/2,b,c;0,0,0", k="1/2 0 0")
    msg = str(err.value).split(".mcif", 1)[1]
    assert "a cell smaller than the parent cell" in msg
    assert "|det| = 1/2, and it states _parent_propagation_vector.kxkykz [1/2 0 0]" in msg
    assert "magnetic supercell" not in msg and "superstructure" not in msg


def test_a_child_transform_that_does_not_parse_is_named(tmp_path):
    """WP-1918 I-a: a child transform the reader cannot parse states
    *something*; the refusal names it as unparsed rather than as a
    supercell."""
    with pytest.raises(magcif.MagCifError) as err:
        _read(tmp_path, "LaMnO3", child="a,b;0,0,0", k="0 0 0")
    msg = str(err.value)
    assert "is not a usable (P,p) transform" in msg
    assert "magnetic supercell" not in msg


def test_a_singular_child_transform_is_named_as_singular(tmp_path):
    """A child transform that parses to a singular matrix has no cell; the
    refusal quotes the parser's reason instead of calling it unparsed."""
    with pytest.raises(magcif.MagCifError) as err:
        _read(tmp_path, "LaMnO3", child="a,b,0;0,0,0", k="0 0 0")
    msg = str(err.value).split(".mcif", 1)[1]
    assert "is not a usable (P,p) transform" in msg
    assert "is singular: |P| = 0" in msg


def test_a_rational_k_with_no_supercell_names_the_missing_transform(tmp_path):
    """WP-1918 I-a: a rational k ≠ 0 with no child transform enlarging the
    cell names the transform as what would be needed."""
    with pytest.raises(magcif.MagCifError) as err:
        _read(tmp_path, "LaMnO3", k="1/2 0 0")
    msg = str(err.value)
    assert "states a commensurate k ≠ 0 in a cell that is not enlarged" in msg
    assert "child_transform_Pp_abc is missing" in msg


def test_a_parent_setting_change_is_read_not_refused(tmp_path):
    """``_parent_space_group.transform_Pp_abc`` non-identity is a record of
    which setting the *symbol* was tabulated in, never a statement that the
    file's own cell is a supercell of anything — both real MAGNDATA fixtures
    this bug was found on (0.93 Ca2Fe2O5 'c,b,-a;0,0,0', 0.1084 Sr2Fe2O5
    '-b,a,c;0,0,0') carry exactly this shape and neither is a supercell.  The
    bug this guards against: an earlier version of
    ``refuse_a_magnetic_supercell`` refused any file whose parent transform
    was non-identity, which refused the *majority* of MAGNDATA's
    non-standard-setting entries outright.

    The fix reads this file exactly as it reads the identity-transform
    baseline: the nuclear group comes from the file's own magnetic operators
    (:func:`~rietx.crystallography.magcif.nuclear_operations`), which do not
    depend on what ``transform_Pp_abc`` says at all, so a |det| = 1 parent
    transform is inert metadata once the operators — not the symbol plus its
    reference-setting transform — are what the phase is built from."""
    text = _fixture(tmp_path, "LaMnO3").read_text(encoding="utf-8").replace(
        "_parent_space_group.transform_Pp_abc  'a,b,c;0,0,0'",
        "_parent_space_group.transform_Pp_abc  'c,a,b;0,0,0'")
    path = tmp_path / "setting.mcif"
    path.write_text(text, encoding="utf-8")
    structure = structure_from_cif(str(path), moment_ions=_IONS["LaMnO3"])
    baseline = _read(tmp_path, "LaMnO3")
    phase, base_phase = structure.phases[0], baseline.phases[0]
    assert phase.space_group == base_phase.space_group == "P n m a"
    assert _stored(phase) == _stored(base_phase)


def test_a_child_setting_permutation_is_read_not_refused(tmp_path):
    """The supercell predicate is the *child* transform's determinant, not
    whether it is exactly the identity: a |det| = 1 permutation of the
    magnetic cell's own axes (with k = 0 beside it) is a setting choice on
    that cell, not an enlargement of it, and reads exactly like the
    identity-transform baseline."""
    structure = _read(tmp_path, "LaMnO3", child="c,a,b;0,0,0")
    baseline = _read(tmp_path, "LaMnO3")
    assert _built(structure.phases[0]) == _built(baseline.phases[0])


@pytest.mark.parametrize("transform,expected", [
    (None, 1),
    ("a,b,c;0,0,0", 1),
    ("c,a,b;0,0,0", 1),          # a permutation -- a setting change, not a supercell
    ("-b,a,c;0,0,0", 1),         # MAGNDATA 0.1084's own parent transform
    ("2a,b,c;0,0,0", 2),         # a real supercell along a
    ("a,b,2c;0,0,0", 2),
])
def test_transform_determinant_is_the_supercell_fingerprint(transform, expected):
    """The predicate :func:`~rietx.crystallography.magcif.refuse_a_magnetic_supercell`
    now runs on: |det(P)|, never on whether P is exactly the identity."""
    assert magcif._transform_determinant(transform) == expected


def test_an_ima2_type_setting_mismatch_reads_in_the_setting_the_operators_state(
        tmp_path):
    """Bug B, synthetic. gemmi's tabulated operator table for a Hermann-Mauguin
    symbol can sit in a different setting than a magCIF's own magnetic
    operators state — measured on space group 46 (Ima2): MAGNDATA/Bilbao's
    setting for BNS 46.245 disagrees pointwise with gemmi's canonical
    ``I m a 2`` table. The operator list below *is* the public BNS 46.245
    table (verified independently two lines down, by identifying it back to
    its own number, exactly as every other fixture in this file is checked);
    the atom position and the moment are invented for this test and are not
    copied from any MAGNDATA record — no MAGNDATA file is added to this tree.

    Building the phase from the bare label ``"I m a 2"`` would attach gemmi's
    frame to a right-looking name — silent corruption, not a raise. The
    reader derives the nuclear operations from the file itself and finds the
    one tabulated setting of type 46 that contains them, ``I b m 2``, and
    reports the substitution.
    """
    import gemmi

    from rietx.crystallography.symmetry import operator_key, operator_keys

    ops = ("x,y,z,+1", "-x,-y,z,+1", "x,-y+1/2,z,-1", "-x,y+1/2,z,-1")
    cent = ("x,y,z,+1", "x+1/2,y+1/2,z+1/2,+1")
    assert identify(MagneticGroup.from_xyz(ops, cent)).bns_number == "46.245"

    path = _magcif(
        tmp_path, "ima2_synthetic", parent="I m a 2", it=46, bns="46.245",
        symbol="I m' a' 2", cell=(5.0, 15.0, 5.5, 90.0, 90.0, 90.0),
        operations=ops, centerings=cent,
        sites=("Fe1 Fe 0.00000 0.00000 0.00000 1",),
        moment_loop=_moment_loop([("Fe1", "0.0", "0.0", "2.00000", "0,0,mz")]),
    )
    diagnostics: list = []
    structure = structure_from_cif(str(path), moment_ions={"Fe1": "Fe3+"},
                                   diagnostics=diagnostics)
    (phase,) = structure.phases
    assert phase.space_group == "I b m 2"

    def keys(xyz):
        return frozenset(operator_key(np.asarray(op.rot) / op.DEN,
                                      np.asarray(op.tran) / op.DEN)
                         for op in map(gemmi.Op, xyz))

    derived = magcif.nuclear_operations(phase.magnetic_symmetry)
    taken = operator_keys(gemmi.find_spacegroup_by_name("I b m 2"))
    assert keys(derived) <= taken
    assert not keys(derived) <= operator_keys(
        gemmi.find_spacegroup_by_name("I m a 2")), (
        "the fixture must reproduce a real mismatch")
    assert phase.atoms[0].moment.crystalaxis_z.value == pytest.approx(2.0)
    (hit,) = [d for d in diagnostics if d.code == "CIF_MAGNETIC_NUCLEAR_SETTING"]
    assert "I m a 2" in hit.message and "I b m 2" in hit.message


def test_a_setting_no_tabulated_symbol_names_is_read_as_its_operation_list(
        tmp_path):
    """Synthetic, tier 3 of the nuclear-group rule (#457 on #448's field): the
    inversion centre moved to (1/4, 0, 0). No tabulated setting of P-1 has it
    there, so a phase built from the symbol would put the inversion at the
    origin — every moment's image on the wrong site. The phase carries the
    file's own operations instead, in the file's order, under a bracketed
    label naming the type, and says so; the orbit is the file's, and a CIF
    round trip gives the same phase back."""
    path = _magcif(
        tmp_path, "shifted_p1bar", parent="P -1", it=2, bns="2.4",
        symbol="P -1", cell=(5.0, 6.0, 7.0, 90.0, 90.0, 90.0),
        operations=("x,y,z,+1", "-x+1/2,-y,-z,+1"), centerings=("x,y,z,+1",),
        sites=("Fe1 Fe 0.10000 0.20000 0.30000 1",),
        moment_loop=_moment_loop([("Fe1", "0.0", "0.0", "2.00000", "mx,my,mz")]),
    )
    diagnostics: list = []
    structure = structure_from_cif(str(path), moment_ions={"Fe1": "Fe3+"},
                                   diagnostics=diagnostics)
    (phase,) = structure.phases
    assert phase.space_group == "P -1 [unnamed in this cell]"
    assert phase.symmetry_operations == ["x,y,z", "-x+1/2,-y,-z"]
    group = resolve_group(phase.space_group, phase.symmetry_operations)
    images = sorted(tuple(round(v % 1.0, 6) for v in op.apply_to_xyz(
        [0.1, 0.2, 0.3])) for op in group.operations())
    assert images == [(0.1, 0.2, 0.3), (0.4, 0.8, 0.7)]
    (hit,) = [d for d in diagnostics
              if d.code == "CIF_MAGNETIC_NUCLEAR_SETTING"]
    assert "own list of 2 operations" in hit.message
    assert "'P -1 [unnamed in this cell]'" in hit.message
    assert "'P -1'" in hit.message and "not all operations" in hit.message
    assert not [d for d in diagnostics if d.code == "CIF_MAGNETIC_NUCLEAR_GROUP"]

    # "file" takes the same tier; "parent" refuses by name and says what
    # "auto" took
    assert structure_from_cif(str(path), moment_ions={"Fe1": "Fe3+"},
                              nuclear_group="file") == structure
    with pytest.raises(magcif.MagCifError,
                       match=r"(?s)nuclear_group='parent'.*'P -1'.*"
                             r"own group as its operation list"):
        structure_from_cif(str(path), moment_ions={"Fe1": "Fe3+"},
                           nuclear_group="parent")

    out = tmp_path / "shifted_p1bar_out.cif"
    structure.to_cif(str(out))
    again = structure_from_cif(str(out))
    assert again.model_dump() == structure.model_dump()


def test_a_tier_3_phase_predicts_as_its_origin_shifted_standard_setting(
        tmp_path):
    """The tier-3 phase is the group, not a label: moving the origin to the
    inversion centre gives standard P-1 with the atom at x - 1/4, and |F|²
    does not see an origin, so the two predict the same pattern, nuclear and
    magnetic. The refinement CIF then carries the list back."""
    from rietx.io.exporters import write_refinement_cif

    path = _magcif(
        tmp_path, "shifted_p1bar", parent="P -1", it=2, bns="2.4",
        symbol="P -1", cell=(5.0, 6.0, 7.0, 90.0, 90.0, 90.0),
        operations=("x,y,z,+1", "-x+1/2,-y,-z,+1"), centerings=("x,y,z,+1",),
        sites=("Fe1 Fe 0.10000 0.20000 0.30000 1",),
        moment_loop=_moment_loop([("Fe1", "0.0", "0.0", "2.00000", "mx,my,mz")]),
    )
    shifted = structure_from_cif(str(path), moment_ions={"Fe1": "Fe3+"})
    (phase,) = shifted.phases
    atom = phase.atoms[0]
    standard = rx.Structure(phases=[phase.model_copy(update={
        "space_group": "P -1", "symmetry_operations": None,
        "magnetic_symmetry": phase.magnetic_symmetry.model_copy(update={
            "operations": ["x,y,z,+1", "-x,-y,-z,+1"]}),
        "atoms": [atom.model_copy(update={
            "x": atom.x.model_copy(update={"value": atom.x.value - 0.25})})],
    })])
    instrument = rx.Instrument.constant_wavelength_neutron(2.0)
    two_theta = np.arange(5.0, 120.0, 0.05)
    y_shifted = np.asarray(rx.Refinement(shifted, instrument).predict(two_theta))
    y_standard = np.asarray(rx.Refinement(standard, instrument).predict(two_theta))
    assert y_shifted.max() > 0
    np.testing.assert_allclose(y_shifted, y_standard, rtol=1e-9,
                               atol=1e-9 * y_standard.max())

    ref = rx.Refinement(shifted, instrument)
    data = rx.PatternData(two_theta=two_theta.tolist(),
                          intensity=(y_shifted + 10.0).tolist())
    result = ref.fit(data, plan=rx.RefinementPlan(stages=[
        rx.Stage("scale", ["phases.*.scale"])]))
    out = tmp_path / "refined.cif"
    write_refinement_cif(result, ref.fitted_structure, ref.instrument, out)
    (back,) = structure_from_cif(str(out)).phases
    assert back.space_group == phase.space_group
    assert back.symmetry_operations == phase.symmetry_operations
    assert back.magnetic_symmetry == phase.magnetic_symmetry
    assert back.atoms[0].moment == ref.fitted_structure.phases[0].atoms[0].moment


def test_an_operation_list_in_no_tabulated_orientation_is_refused_by_name(
        tmp_path):
    """Synthetic, the edge of tier 3: a two-fold along [110]. No tabulated
    setting has that rotation (monoclinic unique axes are a, b or c), so an
    ``OperatorGroup`` would have no crystal system to take its cell ties from
    and would fail at the first tie on gemmi's table. The reader refuses it
    first, by name, saying what would make it readable.

    The group is BNS 5.13 (C2): a two-fold along [110] of this lattice has a
    C-centred conventional cell.  The fixture stated 3.1 (P2) until #193
    amendment 3b made a contradicted number a refusal that fires first."""
    path = _magcif(
        tmp_path, "diagonal_two_fold", parent="P 1", it=1, bns="5.13",
        symbol="C 2", cell=(5.0, 5.0, 7.0, 90.0, 90.0, 90.0),
        operations=("x,y,z,+1", "y,x,-z,+1"), centerings=("x,y,z,+1",),
        sites=("Fe1 Fe 0.10000 0.20000 0.30000 1",),
        moment_loop=_moment_loop([("Fe1", "0.0", "0.0", "2.00000", "mx,my,mz")]),
    )
    with pytest.raises(magcif.MagCifError,
                       match=r"(?s)axis orientation no tabulated setting has.*"
                             r"conventional setting"):
        structure_from_cif(str(path), moment_ions={"Fe1": "Fe3+"})


def test_a_parent_orbit_split_by_the_magnetic_group_is_not_counted_twice(
        tmp_path):
    """Synthetic. A magCIF lists the asymmetric unit of the *magnetic* group,
    and a symmetry-lowering one can split a parent orbit into two listed
    sites: here P1 (type I) in a P-1 parent, with Fe1 and its inversion image
    Fe2 stated separately, antiparallel — a moment arrangement inversion (an
    axial vector is even under it) forbids, so the magnetic group really is
    lower. Built under the parent the two sites would be one orbit counted
    twice in |F_N|²; the reader builds the phase under the group the file's
    own operators state and reports why (measured on the MAGNDATA mirror:
    this shape is roughly one read entry in five)."""
    path = _magcif(
        tmp_path, "split_p1", parent="P -1", it=2, bns="1.1",
        symbol="P 1", cell=(5.0, 6.0, 7.0, 90.0, 90.0, 90.0),
        operations=("x,y,z,+1",), centerings=("x,y,z,+1",),
        sites=("Fe1 Fe 0.10000 0.20000 0.30000 1",
               "Fe2 Fe 0.90000 0.80000 0.70000 1"),
        moment_loop=_moment_loop([("Fe1", "0.0", "0.0", "2.00000", "mx,my,mz"),
                                  ("Fe2", "0.0", "0.0", "-2.00000", "mx,my,mz")]),
    )
    diagnostics: list = []
    structure = structure_from_cif(
        str(path), moment_ions={"Fe1": "Fe3+", "Fe2": "Fe3+"},
        diagnostics=diagnostics)
    (phase,) = structure.phases
    assert phase.space_group == "P 1"
    (hit,) = [d for d in diagnostics if d.code == "CIF_MAGNETIC_NUCLEAR_SETTING"]
    assert "'Fe1' has 2 images under 'P -1' and 1 under" in hit.message


def test_a_subgroup_magnetic_group_keeps_the_parent_where_no_orbit_shrinks(
        tmp_path):
    """The negative arm of the test above, and WP-1327's own shape: a
    magnetic group that is a proper subgroup of the parent, on a site whose
    orbit it does not shrink (an inversion centre, fixed by the inversion the
    magnetic group drops), keeps the parent as the nuclear group — the phase
    1327's acceptance refines (Cr₂WO₆: ``Pn'nm`` in ``P4₂/mnm``)."""
    path = _magcif(
        tmp_path, "kept_p1", parent="P -1", it=2, bns="1.1",
        symbol="P 1", cell=(5.0, 6.0, 7.0, 90.0, 90.0, 90.0),
        operations=("x,y,z,+1",), centerings=("x,y,z,+1",),
        sites=("Fe1 Fe 0.00000 0.00000 0.00000 1",),
        moment_loop=_moment_loop([("Fe1", "0.0", "0.0", "2.00000", "mx,my,mz")]),
    )
    diagnostics: list = []
    kept = structure_from_cif(str(path), moment_ions={"Fe1": "Fe3+"},
                              diagnostics=diagnostics)
    assert kept.phases[0].space_group == "P -1"
    assert not [d for d in diagnostics
                if d.code == "CIF_MAGNETIC_NUCLEAR_SETTING"]
    # and the same group with the site moved off the centre is not the parent:
    # its parent orbit would be two atoms and the file states one
    moved = tmp_path / "moved_p1.mcif"
    moved.write_text(path.read_text(encoding="utf-8").replace(
        "Fe1 Fe 0.00000 0.00000 0.00000", "Fe1 Fe 0.10000 0.20000 0.30000"),
        encoding="utf-8")
    assert structure_from_cif(
        str(moved), moment_ions={"Fe1": "Fe3+"}).phases[0].space_group == "P 1"


def test_a_site_inside_the_orbit_merge_counts_as_on_the_parent_position(
        tmp_path):
    """The injected case for ``_ORBIT_MERGE_TOL`` (WP-2006, Mike's ruling on
    PR #1636). ``P m' m' 2`` under parent ``P m m m``, O at (0.25, 0.3, z): the
    parent's mirror carries z to -z, so the two images are 2z apart. Inside
    the merge they count as one position, the parent is taken and z is stored
    at 0 with ``CIF_SITE_TWINS_MERGED``; outside it the file's own group is
    taken and z is kept."""
    from rietx.crystallography.symmetry import TWIN_COORD_TOL

    tol = magcif._ORBIT_MERGE_TOL
    # the merged arm also needs the twin step to reach z, the kept arm not
    assert 0.4 * tol <= TWIN_COORD_TOL < 0.6 * tol

    def read(z):
        path = _magcif(
            tmp_path, f"pmm2_{z:.8f}", parent="P m m m", it=47, bns="25.60",
            symbol="P m' m' 2", cell=(4.0, 5.0, 6.0, 90.0, 90.0, 90.0),
            operations=("x,y,z,+1", "-x,-y,z,+1", "x,-y,z,-1", "-x,y,z,-1"),
            sites=("Fe1 Fe 0.00000 0.00000 0.00000 1",
                   f"O1 O 0.25000 0.30000 {z:.8f} 1"),
            moment_loop=_moment_loop([("Fe1", "0.0", "0.0", "2.00000",
                                       "0,0,mz")]),
        )
        diagnostics: list = []
        phase = structure_from_cif(str(path), moment_ions={"Fe1": "Fe3+"},
                                   diagnostics=diagnostics).phases[0]
        (oxygen,) = [a for a in phase.atoms if a.label == "O1"]
        return phase.space_group, oxygen.z.value, {d.code for d in diagnostics}

    group, z, codes = read(0.4 * tol)
    assert (group, z) == ("P m m m", 0.0)
    assert "CIF_SITE_TWINS_MERGED" in codes
    group, z, codes = read(0.6 * tol)
    assert group == "P m m 2"
    assert z == pytest.approx(0.6 * tol)
    assert "CIF_SITE_TWINS_MERGED" not in codes


def test_an_underscore_screw_axis_symbol_normalises_before_the_lookup(tmp_path):
    """D4, synthetic. MAGNDATA writes a parent H-M symbol's screw-axis
    subscript with an underscore (``P 2_1/c``) -- a standard IUCr spelling --
    but gemmi's lookup table does not accept it verbatim: verified directly,
    ``gemmi.find_spacegroup_by_name("P 2_1/c")`` returns ``None`` while
    ``"P 21/c"`` resolves. Before the fix, ``resolve_nuclear_symmetry`` passed
    the file's own spelling straight through and raised "unrecognised space
    group" on every underscore-spelled entry (measured: ~108/1388 in-scope
    MAGNDATA entries, `P 2_1/n`, `P 2_1/c`, `P 2_1/a`, `P 2_1/m`, `P 2_1`).

    The operator list below is invented to isolate the normalisation
    mechanism -- not a claim about any real magnetic structure -- and is
    deliberately the plain four operations of ``P 1 21/c 1`` (b-unique) with
    time reversal ``+1`` throughout, a colourless (type I) description.
    """
    ops = ("x,y,z,+1", "-x,y+1/2,-z+1/2,+1", "-x,-y,-z,+1", "x,-y+1/2,z+1/2,+1")
    cent = ("x,y,z,+1",)
    path = _magcif(
        tmp_path, "p21c_synthetic", parent="P 2_1/c", it=14, bns="14.75",
        symbol="P 2_1/c", cell=(6.0, 7.0, 8.0, 90.0, 99.0, 90.0),
        operations=ops, centerings=cent,
        sites=("Fe1 Fe 0.10000 0.20000 0.30000 1",),
        moment_loop=_moment_loop([("Fe1", "0.0", "0.0", "2.00000", "0,0,mz")]),
    )
    structure = structure_from_cif(str(path), moment_ions={"Fe1": "Fe3+"})
    (phase,) = structure.phases
    assert phase.space_group.startswith("P 1 21/c 1")
    assert phase.atoms[0].moment.crystalaxis_z.value == pytest.approx(2.0)
    # negative control: an unrelated, genuinely unresolvable symbol still raises
    with pytest.raises(ValueError, match="unrecognised space group"):
        structure_from_cif(str(_magcif(
            tmp_path, "bad_symbol", parent="Q 9_9/z", it=14, bns="14.75",
            symbol="Q 9_9/z", cell=(6.0, 7.0, 8.0, 90.0, 99.0, 90.0),
            operations=ops, centerings=cent,
            sites=("Fe1 Fe 0.10000 0.20000 0.30000 1",),
            moment_loop=_moment_loop([("Fe1", "0.0", "0.0", "2.00000", "0,0,mz")]),
        )), moment_ions={"Fe1": "Fe3+"})


def test_tier_one_names_the_group_the_positions_refine_under(tmp_path):
    """Issue #457 ask 1: taking the parent is never silent. Cr₂WO₆'s magnetic
    group ``Pn'nm`` drops the parent's 4-fold, so its own family group is
    ``P n n m``, index 2 in ``P 4₂/m n m``; the positions refine under the
    parent, which carries constraints the file's operators do not impose, and
    ``CIF_MAGNETIC_NUCLEAR_GROUP`` names both groups, the index and the
    magnetic group. The file text is built here from the paper's operators."""
    diagnostics: list = []
    structure = structure_from_cif(str(_fixture(tmp_path, "Cr2WO6")),
                                   moment_ions=_IONS["Cr2WO6"],
                                   diagnostics=diagnostics)
    assert structure.phases[0].space_group == "P 42/m n m"
    (hit,) = [d for d in diagnostics if d.code == "CIF_MAGNETIC_NUCLEAR_GROUP"]
    assert hit.level == "info" and hit.value == 2.0
    assert ("positions refine under 'P 42/m n m', index 2 over the file's own "
            "'P n n m'; moments under the file's magnetic group") in hit.message
    assert "58.395" in hit.message
    assert not [d for d in diagnostics
                if d.code == "CIF_MAGNETIC_NUCLEAR_SETTING"]


def test_tier_one_at_index_one_says_the_two_groups_are_one(tmp_path):
    """LaMnO₃'s ``Pn'ma'`` is type III, so dropping time reversal gives back
    all of ``P n m a``: the parent *is* the file's own group, the index is 1,
    and the message says so rather than quoting an index."""
    diagnostics: list = []
    structure_from_cif(str(_fixture(tmp_path, "LaMnO3")),
                       moment_ions=_IONS["LaMnO3"], diagnostics=diagnostics)
    (hit,) = [d for d in diagnostics if d.code == "CIF_MAGNETIC_NUCLEAR_GROUP"]
    assert hit.value == 1.0
    assert "positions refine under 'P n m a', the file's own group;" in hit.message
    assert "index" not in hit.message.split(".mcif: ", 1)[1]
    # and "file" there is the same group, so it says the same thing
    again: list = []
    structure_from_cif(str(_fixture(tmp_path, "LaMnO3")),
                       moment_ions=_IONS["LaMnO3"], nuclear_group="file",
                       diagnostics=again)
    assert ([d.message for d in again if d.code.startswith("CIF_MAGNETIC_NUC")]
            == [hit.message])


def test_nuclear_group_file_takes_the_family_group_and_says_why(tmp_path):
    """Issue #457 ask 2, ``"file"``: the same Cr₂WO₆ text refines its
    positions under the file's own ``P n n m``, reported by the tier-2 code
    with the caller's choice as the reason, and the moments are untouched."""
    diagnostics: list = []
    path = str(_fixture(tmp_path, "Cr2WO6"))
    structure = structure_from_cif(path, moment_ions=_IONS["Cr2WO6"],
                                   nuclear_group="file",
                                   diagnostics=diagnostics)
    assert structure.phases[0].space_group == "P n n m"
    (hit,) = [d for d in diagnostics
              if d.code == "CIF_MAGNETIC_NUCLEAR_SETTING"]
    assert "positions refine under 'P n n m', the file's own group" in hit.message
    assert "nuclear_group='file'" in hit.message
    assert not [d for d in diagnostics
                if d.code == "CIF_MAGNETIC_NUCLEAR_GROUP"]
    auto = structure_from_cif(path, moment_ions=_IONS["Cr2WO6"])
    assert _stored(structure.phases[0]) == _stored(auto.phases[0])


def test_nuclear_group_parent_on_a_split_orbit_is_refused_by_name(tmp_path):
    """Issue #457 ask 2, ``"parent"``: forcing the parent onto a file whose
    magnetic group splits one parent orbit into two listed sites raises,
    naming the site, both multiplicities and what ``"auto"`` would have done,
    rather than falling through to the file's group."""
    path = _magcif(
        tmp_path, "split_p1_forced", parent="P -1", it=2, bns="1.1",
        symbol="P 1", cell=(5.0, 6.0, 7.0, 90.0, 90.0, 90.0),
        operations=("x,y,z,+1",), centerings=("x,y,z,+1",),
        sites=("Fe1 Fe 0.10000 0.20000 0.30000 1",
               "Fe2 Fe 0.90000 0.80000 0.70000 1"),
        moment_loop=_moment_loop([("Fe1", "0.0", "0.0", "2.00000", "mx,my,mz"),
                                  ("Fe2", "0.0", "0.0", "-2.00000", "mx,my,mz")]),
    )
    ions = {"Fe1": "Fe3+", "Fe2": "Fe3+"}
    with pytest.raises(magcif.MagCifError,
                       match=r"(?s)nuclear_group='parent'.*'P -1'.*'Fe1' has 2 "
                             r"images under 'P -1' and 1 under.*"
                             r"nuclear_group='auto' would have taken the "
                             r"file's own group 'P 1'"):
        structure_from_cif(str(path), moment_ions=ions, nuclear_group="parent")
    # and "parent" where the parent holds is exactly "auto"
    cr = str(_fixture(tmp_path, "Cr2WO6"))
    assert (structure_from_cif(cr, moment_ions=_IONS["Cr2WO6"],
                               nuclear_group="parent").phases[0].space_group
            == "P 42/m n m")


def test_nuclear_group_takes_only_its_three_words(tmp_path):
    with pytest.raises(ValueError, match="nuclear_group='family'"):
        structure_from_cif(str(_fixture(tmp_path, "Cr2WO6")),
                           nuclear_group="family")


def test_a_moment_outside_the_allowed_span_is_refused_through_the_reader(tmp_path):
    """WP-1327's schema refusal, asserted to fire **through** the reader.

    Cr1 in Cr2WO6 has an in-plane span ([1 0 0], [0 1 0] under 58.395), so a
    moment with a c component is outside it. The schema names the site and the
    allowed basis; what this test is for is that the reader does not somehow
    build around it — a reader that sanitised the moment would turn a
    contradictory file into a confident wrong answer.
    """
    loop = _moment_loop([("Cr1", "0.0", "2.35", "1.5", "mx,my,0")])
    with pytest.raises(ValueError, match="Cr1"):
        _read(tmp_path, "Cr2WO6", moment_loop=loop)



def test_a_missing_centring_loop_is_read_as_trivial_and_named(tmp_path):
    """Review of #478, follow-up: a file with no centring loop was read as
    ``x,y,z,+1`` in silence.  MAGNDATA always writes the loop, so this is a
    hand-written file, where a forgotten anti-centring is a different group;
    the reading is unchanged and now says what it assumed."""
    path = _fixture(tmp_path, "LaMnO3")
    text = path.read_text(encoding="utf-8")
    loop = ("loop_\n_space_group_symop_magn_centering.id\n"
            "_space_group_symop_magn_centering.xyz\n1 x,y,z,+1\n")
    assert loop in text
    path.write_text(text.replace(loop, ""), encoding="utf-8")
    diagnostics: list = []
    read = structure_from_cif(str(path), moment_ions=_IONS["LaMnO3"],
                              diagnostics=diagnostics)
    assert read.phases[0].magnetic_symmetry.centerings == ["x,y,z,+1"]
    (named,) = [d for d in diagnostics
                if d.code == "CIF_MAGNETIC_CENTERING_ASSUMED"]
    assert named.where == ["phases.0.magnetic_symmetry.centerings"]
    quiet: list = []
    _ = structure_from_cif(str(_fixture(tmp_path, "LaMnO3")),
                           moment_ions=_IONS["LaMnO3"], diagnostics=quiet)
    assert "CIF_MAGNETIC_CENTERING_ASSUMED" not in {d.code for d in quiet}



def _number_refusal(path, ions):
    """The refusal a contradicted number raises, and the record it leaves."""
    diagnostics: list = []
    with pytest.raises(magcif.MagCifError) as excinfo:
        structure_from_cif(str(path), moment_ions=ions, diagnostics=diagnostics)
    (named,) = [d for d in diagnostics
                if d.code == "CIF_MAGNETIC_NUMBER_MISMATCH"]
    return str(excinfo.value), named


def _number_diagnostics(path, ions):
    diagnostics: list = []
    read = structure_from_cif(str(path), moment_ions=ions,
                              diagnostics=diagnostics)
    return read, [d for d in diagnostics
                  if d.code == "CIF_MAGNETIC_NUMBER_MISMATCH"]


def test_a_mistyped_bns_number_is_refused_naming_both_groups(tmp_path):
    """#193 amendment 3b, test 1 (reversing #605's warning): LaMnO3's 62.448
    operators beside ``number_BNS 62.447``.

    The reader cannot tell which side is wrong, so it loads neither: the
    message names the file, the stated number with its tag and the name the
    file gave it, the group the loops generate, and each side's operation
    count, so an agent can correct one line from the text alone."""
    path = _fixture(tmp_path, "LaMnO3", bns="62.447", symbol="P n m a")
    message, named = _number_refusal(path, _IONS["LaMnO3"])
    assert named.level == "error"
    assert named.where == ["phases.0.magnetic_symmetry.bns_number"]
    assert message.startswith("CIF_MAGNETIC_NUMBER_MISMATCH: ")
    assert str(path) in message
    assert "_space_group_magn.number_BNS '62.447' (name_BNS 'P n m a')" in message
    assert "generate BNS 62.448 (OG 62.8.509, UNI 546)" in message
    assert "'62.447' has 8 × 1 = 8 operations per cell" in message
    assert "list 8 operations × 1 centring = 8" in message
    assert "set number_BNS to 62.448" in message
    assert named.message in message and named.suggestion in message


def test_the_corrected_number_loads_and_round_trips(tmp_path):
    """#193 amendment 3b, test 2: the same file with the one line the refusal
    names corrected loads with no record, keeps its number and name, and is a
    fixed point of write and read."""
    path = _fixture(tmp_path, "LaMnO3", bns="62.447", symbol="P n m a")
    message, _ = _number_refusal(path, _IONS["LaMnO3"])
    assert "set number_BNS to 62.448" in message
    text = path.read_text(encoding="utf-8")
    line = "_space_group_magn.number_BNS  62.447\n"
    assert line in text
    path.write_text(text.replace(line, "_space_group_magn.number_BNS  62.448\n"),
                    encoding="utf-8")
    first, quiet = _number_diagnostics(path, _IONS["LaMnO3"])
    assert quiet == []
    ms = first.phases[0].magnetic_symmetry
    assert (ms.bns_number, ms.symbol) == ("62.448", "P n m a")
    out1, out2 = tmp_path / "one.cif", tmp_path / "two.cif"
    structure_to_cif(first, str(out1))
    second = structure_from_cif(str(out1))
    structure_to_cif(second, str(out2))
    assert _stored(first.phases[0]) == _stored(second.phases[0])
    assert out1.read_bytes() == out2.read_bytes()


def test_a_stated_og_number_is_checked_the_same_way(tmp_path):
    """The OG number is the same kind of label; a wrong one is refused the
    same way, and the right one (62.448 is OG 62.8.509 in spglib's table) is
    kept silently."""
    og = identify(_read(tmp_path, "LaMnO3").phases[0]
                  .magnetic_symmetry.group()).og_number
    read, quiet = _number_diagnostics(
        _fixture(tmp_path, "LaMnO3", extra=f"_space_group_magn.number_OG {og}\n"),
        _IONS["LaMnO3"])
    assert quiet == []
    assert read.phases[0].magnetic_symmetry.og_number == og
    message, _ = _number_refusal(
        _fixture(tmp_path, "LaMnO3", extra="_space_group_magn.number_OG 1.1.1\n"),
        _IONS["LaMnO3"])
    assert "_space_group_magn.number_OG '1.1.1'" in message
    assert f"OG {og}" in message
    assert f"set number_OG to {og}" in message


def test_a_number_naming_no_group_is_refused_and_says_so(tmp_path):
    """A stated number outside the table has no size to give; the clause
    saying so is the evidence that the number is the wrong side."""
    message, _ = _number_refusal(_fixture(tmp_path, "LaMnO3", bns="62.9999"),
                                 _IONS["LaMnO3"])
    assert "number_BNS '62.9999' names no magnetic space group" in message


def test_a_forgotten_anti_centring_is_refused_by_the_stated_number(tmp_path):
    """#193 amendment 3b, test 3 (#605's second arm): a C2'/m' (12.62) file
    whose centring loop states only the identity is a P group of half the
    order (10.46).  The stated 12.62 is the one cross-check that sees it, and
    the operation counts in the message (8 against 4) point at the loop."""
    from rietx.crystallography.magnetic.operators import magnetic_group

    full = magnetic_group("12.62")
    operations, centerings = full.xyz_strings()
    assert len(centerings) == 2                     # x,y,z,+1 and the C one
    path = _magcif(
        tmp_path, "c2m", parent="C 1 2/m 1", it=12, bns="12.62",
        symbol="C2'/m'", cell=(9.1, 6.2, 7.3, 90.0, 111.0, 90.0),
        operations=operations, centerings=("x,y,z,+1",),
        sites=("Mn1 Mn 0.11 0.00 0.37 1",),
        moment_loop=_moment_loop([("Mn1", "1.0", "0.0", "2.0")],
                                 tags=("crystalaxis_x", "crystalaxis_y",
                                       "crystalaxis_z")))
    message, named = _number_refusal(path, {"Mn1": "Mn2+"})
    assert "_space_group_magn.number_BNS '12.62'" in message
    assert "generate BNS 10.46" in message
    assert "'12.62' has 4 × 2 = 8 operations per cell" in message
    assert "list 4 operations × 1 centring = 4" in message
    assert "centring loop" in named.suggestion
    # the published loop, restored, loads under its stated number
    fixed = _magcif(
        tmp_path, "c2m_fixed", parent="C 1 2/m 1", it=12, bns="12.62",
        symbol="C2'/m'", cell=(9.1, 6.2, 7.3, 90.0, 111.0, 90.0),
        operations=operations, centerings=centerings,
        sites=("Mn1 Mn 0.11 0.00 0.37 1",),
        moment_loop=_moment_loop([("Mn1", "1.0", "0.0", "2.0")],
                                 tags=("crystalaxis_x", "crystalaxis_y",
                                       "crystalaxis_z")))
    read, quiet = _number_diagnostics(fixed, {"Mn1": "Mn2+"})
    assert quiet == []
    assert read.phases[0].magnetic_symmetry.bns_number == "12.62"


def test_a_correct_file_in_a_non_standard_setting_loads_unchanged(tmp_path):
    """#193 amendment 3b, test 4: Cr2WO6's operators are 58.395 in the parent
    tetragonal setting (``b,-a,c;0,0,0`` from the BNS one), not the list the
    database serves.  The number labels the type, so it is no mismatch: the
    file loads with no record, its operators, number, name and transform
    stored as written."""
    path = _fixture(tmp_path, "Cr2WO6")
    read, quiet = _number_diagnostics(path, _IONS["Cr2WO6"])
    assert quiet == []
    ms = read.phases[0].magnetic_symmetry
    database = rx.MagneticSymmetry.model_validate("58.395")
    assert set(database.operations) != set(ms.operations)
    assert tuple(ms.operations) == tuple(_CR2WO6["operations"])
    assert (ms.bns_number, ms.symbol, ms.setting) == (
        _CR2WO6["bns"], _CR2WO6["symbol"], "b,-a,c;0,0,0")


def test_a_stated_number_the_operators_are_keeps_number_and_name(tmp_path):
    """The positive arm: every fixture states its true number, which is kept
    with its name and raises nothing."""
    for key in _ALL:
        read, named = _number_diagnostics(_fixture(tmp_path, key), _IONS[key])
        ms = read.phases[0].magnetic_symmetry
        assert named == [], key
        assert ms.bns_number == _ALL[key]["bns"] == identify(ms.group()).bns_number
        assert ms.symbol == _ALL[key]["symbol"]


def test_the_writer_refuses_a_number_its_operators_contradict(tmp_path):
    """A ``MagneticSymmetry`` built by hand with a wrong number is the case the
    reader cannot reach; the writer refuses it by name rather than put a group
    into the file that its own loops contradict."""
    read = _read(tmp_path, "LaMnO3")
    phase = read.phases[0]
    bad = phase.model_copy(update={"magnetic_symmetry": phase.magnetic_symmetry
                                   .model_copy(update={"bns_number": "62.447"})})
    broken = read.model_copy(update={"phases": [bad]})
    with pytest.raises(magcif.MagCifError,
                       match=r"bns_number '62\.447' \(the operators are '62\.448'\)"):
        structure_to_cif(broken, str(tmp_path / "bad.cif"))
    structure_to_cif(read, str(tmp_path / "good.cif"))

def test_a_misspelled_moment_ions_or_g_key_is_refused(tmp_path):
    """Review of #478, follow-up: ``moment_ions={"Mn_1": ...}`` against a loop
    labelled ``Mn1`` was ignored, and Mn1 took the neutral atom's form factor.
    A key naming no moment row is refused, naming the key and the labels."""
    path = str(_fixture(tmp_path, "LaMnO3"))
    with pytest.raises(magcif.MagCifError) as excinfo:
        structure_from_cif(path, moment_ions={"Mn_1": "Mn3+"})
    assert "moment_ions" in str(excinfo.value)
    assert "'Mn_1'" in str(excinfo.value) and "'Mn1'" in str(excinfo.value)
    with pytest.raises(magcif.MagCifError, match="moment_g"):
        structure_from_cif(path, moment_ions={"Mn1": "Mn3+"},
                           moment_g={"La1": 2.0})
    structure_from_cif(path, moment_ions={"Mn1": "Mn3+"}, moment_g={"Mn1": 2.0})

def test_a_moment_on_a_site_the_block_does_not_name_is_refused(tmp_path):
    """The whole magnetic contribution of a site, dropped because a label was
    misspelled, is the silent-drop failure in its purest form."""
    loop = _moment_loop([("Mn2", "3.7", "0.0", "0.0", "mx,my,mz")])
    with pytest.raises(magcif.MagCifError, match="not an _atom_site_label"):
        _read(tmp_path, "LaMnO3", moment_loop=loop)


def test_two_rows_for_one_site_are_refused(tmp_path):
    """Two moments on one site is a magnetic supercell stated in the parent
    cell — the same construct the supercell refusal is about, arriving by
    another route."""
    loop = _moment_loop([("Mn1", "3.7", "0.0", "0.0", "mx,my,mz"),
                         ("Mn1", "-3.7", "0.0", "0.0", "mx,my,mz")])
    with pytest.raises(magcif.MagCifError, match="two rows"):
        _read(tmp_path, "LaMnO3", moment_loop=loop)


def test_moments_with_no_operator_loop_are_refused(tmp_path):
    """A moment is only meaningful under a magnetic space group: it is the
    operator list that gives it an allowed subspace and an orbit."""
    text = _fixture(tmp_path, "LaMnO3").read_text(encoding="utf-8")
    text = re.sub(r"loop_\n_space_group_symop_magn_operation\.id\n"
                  r"_space_group_symop_magn_operation\.xyz\n(?:\d+ \S+\n)+", "",
                  text)
    path = tmp_path / "noops.mcif"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(magcif.MagCifError, match="operator list is not optional"):
        structure_from_cif(str(path))


def test_a_moment_row_with_no_moment_in_it_is_refused(tmp_path):
    """Reading it as zero would state a moment the file did not."""
    loop = "\nloop_\n_atom_site_moment.label\n_atom_site_moment.symmform\n" \
           "Mn1 mx,my,mz\n"
    with pytest.raises(magcif.MagCifError, match="no moment in any of the three"):
        _read(tmp_path, "LaMnO3", moment_loop=loop)


def test_a_magcif_with_no_resolvable_space_group_is_refused_by_name(tmp_path):
    """The operator list alone does not give the nuclear group: a type-III
    group is an index-2 subgroup of the parent, so the nuclear symmetry is
    strictly *higher* than the operators state, and inventing it from them
    would build a phase with the wrong absences and the wrong multiplicities.
    """
    text = _fixture(tmp_path, "ScMnO3").read_text(encoding="utf-8").replace(
        "_parent_space_group.name_H-M_alt  'P  6_3c  m'", "")
    path = tmp_path / "nosg.mcif"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(magcif.MagCifError, match="index-2 subgroup"):
        structure_from_cif(str(path))


_PARENT_ALT = "_parent_space_group.name_H-M_alt  'P  4_2/m  n  m'"


def _parent_tags(tmp_path, replacement: str) -> Path:
    """Cr2WO6 with its ``name_H-M_alt`` line replaced, so one fixture carries
    every combination of the two parent tags."""
    text = _fixture(tmp_path, "Cr2WO6").read_text(encoding="utf-8")
    assert text.count(_PARENT_ALT) == 1
    path = tmp_path / "parent_tags.mcif"
    path.write_text(text.replace(_PARENT_ALT, replacement), encoding="utf-8")
    return path


def _parent_read(path):
    diagnostics: list = []
    read = structure_from_cif(str(path), moment_ions=_IONS["Cr2WO6"],
                              diagnostics=diagnostics)
    return read.phases[0], [d for d in diagnostics
                            if d.code == "CIF_MAGNETIC_PARENT_TAG_UNDEFINED"]


@pytest.mark.parametrize("tag", ["_parent_space_group.name_H-M",
                                 "_parent_space_group_name_H-M"])
def test_the_undefined_parent_tag_is_read_where_alt_is_absent_and_named(
        tmp_path, tag):
    """Issue #1063, item 2: FullProf writes the parent symbol under
    ``_parent_space_group.name_H-M``, which ``cif_mag.dic`` 0.9.9 does not
    define, and every such file was refused as stating no space group.  The tag
    can mean only ``name_H-M_alt``, so it is read where that is absent, and an
    info diagnostic names the tag the symbol came from."""
    reference, _ = _parent_read(_fixture(tmp_path, "Cr2WO6"))
    phase, (named,) = _parent_read(
        _parent_tags(tmp_path, f"{tag}  'P  4_2/m  n  m'"))
    assert phase.space_group == reference.space_group
    assert _stored(phase) == _stored(reference)
    assert named.level == "info"
    assert named.where == ["phases.0.space_group"]
    assert tag in named.message and "'P  4_2/m  n  m'" in named.message


def test_both_parent_tags_naming_one_setting_read_silently(tmp_path):
    """The same setting spelled two ways is no contradiction, and the
    dictionary's item is the one taken."""
    reference, _ = _parent_read(_fixture(tmp_path, "Cr2WO6"))
    phase, named = _parent_read(_parent_tags(
        tmp_path, f"{_PARENT_ALT}\n_parent_space_group.name_H-M  'P 42/m n m'"))
    assert named == []
    assert phase.space_group == reference.space_group


def test_both_parent_tags_naming_different_groups_are_refused_quoting_both(
        tmp_path):
    """Two parent symbols that disagree are a file contradicting itself, and
    nothing in it says which is wrong, so neither is chosen."""
    path = _parent_tags(
        tmp_path, f"{_PARENT_ALT}\n_parent_space_group.name_H-M  'P 4/m m m'")
    with pytest.raises(magcif.MagCifError) as refused:
        structure_from_cif(str(path), moment_ions=_IONS["Cr2WO6"])
    assert "'P  4_2/m  n  m'" in str(refused.value)
    assert "'P 4/m m m'" in str(refused.value)


def test_the_dictionary_parent_tag_alone_reads_as_before(tmp_path):
    """The control: a file stating only ``name_H-M_alt``, as MAGNDATA writes
    it, reads with no new diagnostic."""
    phase, named = _parent_read(_fixture(tmp_path, "Cr2WO6"))
    assert named == []
    assert phase.space_group.startswith("P 42/m n m")


def _beside(tmp_path, *, before: str = "", after: str = "",
            bare: bool = False) -> Path:
    """Cr2WO6 with other data blocks written before or after its own, and its
    block renamed to a bare ``data_`` when ``bare``."""
    magic, rest = _fixture(tmp_path, "Cr2WO6").read_text(
        encoding="utf-8").split("\n", 1)
    assert magic == "#\\#CIF_2.0" and rest.startswith("data_Cr2WO6\n")
    if bare:
        rest = rest.replace("data_Cr2WO6\n", "data_\n", 1)
    path = tmp_path / "blocks.mcif"
    path.write_text(f"{magic}\n{before}{rest}{after}", encoding="utf-8")
    return path


def _block_read(path):
    diagnostics: list = []
    read = structure_from_cif(str(path), moment_ions=_IONS["Cr2WO6"],
                              diagnostics=diagnostics)
    return read.phases[0], [d for d in diagnostics
                            if d.code == "CIF_EMPTY_BLOCK_SKIPPED"]


def _sites(phase):
    return [(a.label, a.species, a.x.value, a.y.value, a.z.value, a.occ.value)
            for a in phase.atoms]


@pytest.mark.parametrize("before, bare, chosen, said", [
    ("data_global\n\n", False, "data_Cr2WO6", "data_global (no tags)"),
    ("data_global\n\n", True, "data_,", "data_global (no tags)"),
    ("data_global\n_audit_creation_method  'synthetic'\n\n", False,
     "data_Cr2WO6", "data_global (only _audit_creation_method)"),
    ("data_global\n_audit.creation_method  'synthetic'\n\n", False,
     "data_Cr2WO6", "data_global (only _audit.creation_method)"),
], ids=["empty", "bare structure block", "audit only", "audit, DDLm spelling"])
def test_a_block_that_states_nothing_is_skipped_and_named(
        tmp_path, before, bare, chosen, said):
    """Issue #1063, item 1: an empty ``data_global`` ahead of the structure
    block, or one holding only ``_audit_`` items, made the reader refuse the
    file as "not a CIF".  AUDIT records how the block was made and states no
    cell, site or symmetry (``cif_core.dic``), so the one block with atom
    sites is read, exactly as the file alone reads, and an info diagnostic
    names each block skipped."""
    reference, none = _block_read(_fixture(tmp_path, "Cr2WO6"))
    assert none == []
    phase, (skipped,) = _block_read(_beside(tmp_path, before=before, bare=bare))
    assert phase.space_group == reference.space_group
    assert _sites(phase) == _sites(reference)
    assert _stored(phase) == _stored(reference)
    assert phase.name == ("phase_1" if bare else reference.name)
    assert skipped.level == "info"
    assert skipped.where == ["phases.0"]
    assert f"read from {chosen}" in skipped.message
    assert said in skipped.message


@pytest.mark.parametrize("before", ["", "data_global\n\n"],
                         ids=["two blocks", "three blocks"])
def test_two_blocks_with_atom_sites_are_refused_with_their_count(
        tmp_path, before):
    """The dissent the reading rule leaves standing: two structures in one
    file are two answers, and nothing in the file says which is meant, so the
    read is refused.  The message counts the blocks with atom sites (not every
    block) and names them, and no longer says the file is not a CIF."""
    second = _fixture(tmp_path, "Cr2WO6").read_text(
        encoding="utf-8").split("\n", 1)[1].replace(
            "data_Cr2WO6\n", "data_second\n", 1)
    path = _beside(tmp_path, before=before, after=f"\n{second}")
    with pytest.raises(ValueError) as refused:
        structure_from_cif(str(path), moment_ions=_IONS["Cr2WO6"])
    message = str(refused.value)
    blocks = 3 if before else 2
    assert f"got {blocks}, and 2 of them hold atom sites" in message
    assert "data_Cr2WO6" in message and "data_second" in message
    assert "not yet supported" in message
    assert "does not read as a CIF" not in message


_DRAFT_SITES = """\
loop_
_magnetic_atom_site_label
_magnetic_atom_site_type_symbol
_magnetic_atom_site_fract_x
_magnetic_atom_site_fract_y
_magnetic_atom_site_fract_z
Cr1 Cr 0.00000 0.00000 0.33450
W1 W 0.00000 0.00000 0.00000
"""

_DRAFT_CELL = "".join(f"_magnetic_cell_{tag}  {value}\n" for tag, value in (
    ("length_a", 4.582), ("length_b", 4.582), ("length_c", 8.87),
    ("angle_alpha", 90), ("angle_beta", 90), ("angle_gamma", 90)))

_DRAFT_OPERATIONS = """\
loop_
_magnetic_space_group_symop_id
_magnetic_space_group_symop_operation_xyz
1 x,y,z,+1
2 -x,-y,z,-1
"""

_DRAFT_MOMENTS = """\
loop_
_magnetic_atom_site_moment_label
_magnetic_atom_site_moment_crystalaxis_mx
_magnetic_atom_site_moment_crystalaxis_my
_magnetic_atom_site_moment_crystalaxis_mz
Cr1 0.0 2.35 0.0
"""

_ORDINARY_HALF = """\
_space_group_name_H-M_alt  'P 42/m n m'
_cell_length_a  4.582
_cell_length_b  4.582
_cell_length_c  8.87
_cell_angle_alpha  90
_cell_angle_beta   90
_cell_angle_gamma  90
loop_
_atom_site_label
_atom_site_type_symbol
_atom_site_fract_x
_atom_site_fract_y
_atom_site_fract_z
Cr1 Cr 0.00000 0.00000 0.33450
W1 W 0.00000 0.00000 0.00000
"""


@pytest.mark.parametrize("body, families, tags", [
    (_DRAFT_CELL + _DRAFT_OPERATIONS + _DRAFT_SITES + _DRAFT_MOMENTS,
     ("_magnetic_atom_site_*", "_magnetic_cell_*",
      "_magnetic_space_group_symop_operation_*"),
     ("_magnetic_atom_site_fract_x", "_magnetic_atom_site_label")),
    (_ORDINARY_HALF + _DRAFT_OPERATIONS + _DRAFT_MOMENTS,
     ("_magnetic_atom_site_*", "_magnetic_space_group_symop_operation_*"),
     ("_magnetic_atom_site_moment_crystalaxis_mx",
      "_magnetic_atom_site_moment_label")),
], ids=["all draft", "draft magnetic half"])
def test_the_pre_2016_draft_tags_are_refused_by_name(tmp_path, body,
                                                     families, tags):
    """Issue #1063, item 3: ``cif_mag.dic`` defines none of the draft's
    ``_magnetic_atom_site_``, ``_magnetic_cell_`` or
    ``_magnetic_space_group_symop_operation_`` items, under any name or alias.
    A file written wholly in them was refused as "no atom sites found", and
    one whose sites were ordinary read as its nuclear half with the moments
    dropped in silence.  Both are refused, naming the tags and the families."""
    path = tmp_path / "draft.mcif"
    path.write_text(f"data_draft\n{body}", encoding="utf-8")
    with pytest.raises(magcif.MagCifError) as refused:
        structure_from_cif(str(path))
    message = str(refused.value)
    assert "pre-2016 draft magnetic-CIF tags" in message
    assert all(family in message for family in families)
    assert all(tag in message for tag in tags)
    assert "no atom sites found" not in message


def test_other_magnetic_spellings_beside_the_dictionary_items_still_read(
        tmp_path):
    """The control on the refusal's reach: ``_magnetic_`` spellings outside
    the three draft families, written beside the dictionary's own items, are
    no reason to refuse, and the file reads as it does without them."""
    reference, _ = _block_read(_fixture(tmp_path, "Cr2WO6"))
    extra = ("\n_magnetic_space_group_standard_setting  'no'\n"
             "loop_\n_magnetic_propagation_vector_seq_id\n"
             "_magnetic_propagation_vector_kxkykz\n1 '0 0 0'\n")
    phase, _ = _block_read(_fixture(tmp_path, "Cr2WO6", extra=extra))
    assert _sites(phase) == _sites(reference)
    assert _stored(phase) == _stored(reference)


# ===========================================================================
# 5. what the reader says it did
# ===========================================================================

def test_an_uncharged_type_symbol_on_a_moment_is_refused_naming_the_ions(tmp_path):
    """MAGNDATA writes a bare ``Mn`` for a site that is chemically Mn3+, and
    <j0> for Mn2+ and Mn3+ are different curves.  A bare label leaves the
    oxidation state open and the moment depends on it, so the read is refused
    (the 2026-12-20 ruling, reversing #1806's reading as the census's Mn2+,
    which is wrong for LaMnO3), naming the site, the Mn ions with their
    census shares, the neutral spelling and the ``moment_ions=`` entry that
    states one; stating it reads, with no ion diagnostic at all."""
    with pytest.raises(magcif.MagCifError) as err:
        structure_from_cif(str(_fixture(tmp_path, "LaMnO3")))
    text = str(err.value)
    for part in ("'Mn1'", "'Mn' states no oxidation state", "No ion is assumed",
                 "'Mn2+' (66%)", "'Mn3+' (22%)", "'Mn0' for the neutral atom",
                 "moment_ions={'Mn1': '<ion>'}"):
        assert part in text, (part, text)
    assert "moment_g" not in text           # a 3d ion needs no g
    quiet: list = []
    stated = structure_from_cif(str(_fixture(tmp_path, "LaMnO3")),
                                moment_ions={"Mn1": "Mn3+"}, diagnostics=quiet)
    assert stated.phases[0].atoms[1].moment.ion == "Mn3+"
    assert stated.phases[0].atoms[1].moment.g is None
    assert not [d for d in quiet if "ION" in d.code or "LANDE" in d.code]


def _charged_cr_fixture(tmp_path, symbol="Cr3+"):
    """Cr2WO6's own cited geometry with the magnetic site's type symbol written with its charge."""
    sites = (f"Cr1 {symbol} 0.00000 0.00000 0.33450 1",) + _CR2WO6["sites"][1:]
    return _fixture(tmp_path, "Cr2WO6", sites=sites)


_LOOP = ("loop_\n_rietx_atom_site_moment.label\n_rietx_atom_site_moment.ion\n_rietx_atom_site_moment.g\n"
         "{label} {ion} {g}\n")


def _with_loop(path, label, ion, g="."):
    """``path``'s text with rietx's own ion and g loop appended, which the reader takes the ion and g from."""
    out = path.with_name(path.stem + "_loop.mcif")
    out.write_text(path.read_text(encoding="utf-8") + "\n" + _LOOP.format(label=label, ion=ion, g=g), encoding="utf-8")
    return out


def test_the_refusal_offers_the_ion_in_the_file_and_both_routes_read(tmp_path):
    """Yue's review of #2434, item 2: where ``Structure.from_cif`` cannot be called (the GUI's import reads a file
    and passes no ``moment_ions``), the file can state the ion itself, and the refusal says how: in rietx's own
    ``_rietx_atom_site_moment`` loop (any ion, the neutral atom, and a g), or, for a charged ion, as the site's
    ``_atom_site_type_symbol`` written with its charge.  Both read, with the moment on that ion, the same moment a
    ``moment_ions=`` read gives; the type-symbol route also makes it the site's species."""
    bare = _fixture(tmp_path, "Cr2WO6")
    with pytest.raises(magcif.MagCifError) as err:
        structure_from_cif(str(bare))
    text = str(err.value)
    for part in ("`_rietx_atom_site_moment` loop with `.label`, `.ion`", "'Cr1'",
                 "`_atom_site_type_symbol` (as `Cr3+`)", "also makes it the site's species"):
        assert part in text, (part, text)
    by_argument = structure_from_cif(str(bare), moment_ions={"Cr1": "Cr3+"}).phases[0].atoms[0]
    by_loop = structure_from_cif(str(_with_loop(bare, "Cr1", "Cr3+"))).phases[0].atoms[0]
    by_symbol = structure_from_cif(str(_charged_cr_fixture(tmp_path))).phases[0].atoms[0]
    assert by_symbol.moment == by_argument.moment == by_loop.moment and by_loop.moment.ion == "Cr3+"
    assert by_symbol.species == "Cr3+" and by_argument.species == by_loop.species == "Cr"
    # the neutral atom the message offers as `Cr0` is stated in the loop, never as a type symbol
    assert structure_from_cif(str(_with_loop(bare, "Cr1", "Cr0"))).phases[0].atoms[0].moment.ion == "Cr0"


def test_the_gui_import_refuses_with_the_file_route_and_reads_a_file_that_states_the_ion(tmp_path):
    """The GUI's two readers call ``structure_from_cif`` with no ``moment_ions``, so a person there gets the
    refusal's text and nothing else: it must name a way that works from a file, and each way must read.  Both GUI
    readers are driven: the import step's ``preview_cif`` and the session's structure payload."""
    from rietx.gui.imports import UploadRefused, UploadStore, preview_cif
    from rietx.gui.session import GuiError, _structure_form

    store = UploadStore(tmp_path / "uploads")
    bare = store.stage("cif", "bare.mcif", _fixture(tmp_path, "Cr2WO6").read_bytes())
    with pytest.raises(UploadRefused) as up:
        preview_cif(bare)
    with pytest.raises(GuiError) as form:
        _structure_form({"upload": bare.token}, store)
    # the page folds the reader's words under Details, and its sentence points there
    for exc in (up, form):
        assert "Details says what to correct" in str(exc.value)
        assert "_rietx_atom_site_moment` loop with" in exc.value.details[0]["said"]
    # one fixture file per call (the helpers write the same name), so read each before building the next
    texts = {"charged.mcif": _charged_cr_fixture(tmp_path).read_bytes()}
    texts["loop.mcif"] = _with_loop(_fixture(tmp_path, "Cr2WO6"), "Cr1", "Cr3+").read_bytes()
    for name, data in texts.items():
        staged = store.stage("cif", name, data)
        assert preview_cif(staged)["structure"]["phases"][0]["atoms"][0]["moment"]["ion"] == "Cr3+", name
        assert _structure_form({"upload": staged.token}, store).phases[0].atoms[0].moment.ion == "Cr3+", name


def test_a_4f_site_reads_in_the_file_through_the_loop_with_its_g_and_not_through_the_type_symbol(tmp_path):
    """A bare Dy needs a Landé g as well.  The loop carries it, so the GUI reads the site with ion and g; a Dy
    written ``Dy3+`` as its type symbol still lacks the g and is refused, as the phase refuses a 4f ion with none."""
    from rietx.gui.imports import UploadStore, preview_cif

    bare = _bare_site_fixture(tmp_path, "Dy")
    with pytest.raises(magcif.MagCifError) as err:
        structure_from_cif(str(bare))
    assert "moment_g={'Dy1': <g>}" in str(err.value) and "`.g` rows for 'Dy1'" in str(err.value)
    loop = _with_loop(bare, "Dy1", "Dy3+", "1.333")
    moment = preview_cif(UploadStore(tmp_path / "up").stage("cif", "dy.mcif", loop.read_bytes()))[
        "structure"]["phases"][0]["atoms"][1]["moment"]
    assert (moment["ion"], moment["g"]) == ("Dy3+", 1.333)
    dy3 = tmp_path / "dy3.mcif"
    dy3.write_text(bare.read_text(encoding="utf-8").replace("Dy1 Dy ", "Dy1 Dy3+ "), encoding="utf-8")
    with pytest.raises(Exception, match="Give g explicitly"):
        structure_from_cif(str(dy3))


def _bare_site_fixture(tmp_path, element):
    """LaMnO3's own real, cited geometry and operator list, with the magnetic
    site's type symbol and label swapped to a bare ``element`` — a synthetic
    ion substitution to exercise the reader, not a claim that any real
    compound of that element has this structure."""
    sites = ("La1 La 0.54900 0.25000 0.01000 1",
             f"{element}1 {element} 0.00000 0.00000 0.00000 1",
             "O1 O 0.98600 0.25000 0.93000 1",
             "O2 O 0.30900 0.03900 0.22400 1")
    moment_loop = _moment_loop([(f"{element}1", "3.7(1)", "0.0(5)", "0.00000",
                                 "mx,my,mz")])
    return _fixture(tmp_path, "LaMnO3", sites=sites, moment_loop=moment_loop)


@pytest.mark.parametrize("element, offered", [
    ("Dy", "'Dy3+'"), ("Ce", "'Ce3+'"), ("Ti", "'Ti3+'"), ("Eu", "'Eu2+'"),
])
def test_every_bare_type_symbol_on_a_moment_is_refused(tmp_path, element, offered):
    """No element is read by default any more: a lanthanide whose census ion
    carries a moment (Dy, Ce: #1806 read them as Dy3+, Ce3+ and assumed a
    Landé g too) is refused like a d0 one (Ti4+) or a J = 0 one (Eu3+).  A
    4f/5f refusal also names ``moment_g=``, since that ion's g must be stated
    as well (issue #257 A5)."""
    path = _bare_site_fixture(tmp_path, element)
    with pytest.raises(magcif.MagCifError) as err:
        structure_from_cif(str(path))
    text = str(err.value)
    for part in (f"'{element}1'", f"'{element}' states no oxidation state",
                 offered, f"moment_ions={{'{element}1': '<ion>'}}"):
        assert part in text, (part, text)
    assert ("moment_g=" in text) == (element in ("Dy", "Ce", "Eu"))


def test_every_bare_moment_site_of_a_file_is_named_in_one_refusal():
    """A file with several bare moment sites is refused once, naming every
    site, each element's ions, and the one ``moment_ions=`` (and, for the 4f
    site without a g, ``moment_g=``) that reads it — not one site per try."""
    from rietx.crystallography.cif import _bare_moment_sites_refusal

    text = _bare_moment_sites_refusal(
        "x.mcif", {"Mn1": "Mn", "Mn2": "Mn", "Dy1": "Dy"},
        {"Mn1": None, "Mn2": None, "Dy1": None})
    for part in ("'Mn1' (Mn), 'Mn2' (Mn), 'Dy1' (Dy)", "'Mn3+' (22%)", "'Dy3+'",
                 "moment_ions={'Mn1': '<ion>', 'Mn2': '<ion>', 'Dy1': '<ion>'}",
                 "moment_g={'Dy1': <g>}"):
        assert part in text, (part, text)
    assert text.count("'Mn' states no oxidation state") == 1
    stated_g = _bare_moment_sites_refusal("x.mcif", {"Dy1": "Dy"}, {"Dy1": 1.3})
    assert "moment_g" not in stated_g


def test_an_element_the_table_has_no_row_of_is_refused_by_the_table(tmp_path):
    """Negative control (element axis): a bare symbol this table has no row
    of at all (a 5d element) is refused by the table's own message."""
    path = _bare_site_fixture(tmp_path, "Re")
    with pytest.raises(magcif.MagCifError,
                       match=r"no magnetic form factor for 'Re'") as err:
        structure_from_cif(str(path))
    # no ion of it can be stated, so none is asked for
    assert "No moment_ions= entry reads 'Re1'" in str(err.value)
    assert "Pass moment_ions=" not in str(err.value)


def test_a_file_mixing_a_stateable_site_and_one_with_no_row_asks_for_the_first_only():
    from rietx.crystallography.cif import _bare_moment_sites_refusal

    text = _bare_moment_sites_refusal("x.mcif", {"Mn1": "Mn", "Re1": "Re"},
                                      {"Mn1": None, "Re1": None})
    assert "Pass moment_ions={'Mn1': '<ion>'} to" in text, text
    assert "No moment_ions= entry reads 'Re1'" in text, text


@pytest.mark.parametrize("occ, says, never", [
    ("Re", "No charge on the site line changes that", "Write the charge"),
    ("Y", "No charge on the site line changes that", "Write the charge"),
    ("Dy", "needs its Landé g on that line: mg", "No charge on the site line"),
])
def test_a_topas_refusal_offers_only_a_fix_that_works(tmp_path, occ, says, never):
    """An element with no form-factor row has no charge to write, and a 4f ion
    needs ``mg`` beside its charge; the refusal says which."""
    text = _TOPAS_TUTORIAL_P1.replace("occ Mn 1", f"occ {occ} 1")
    with pytest.raises(TopasInpError) as err:
        topas_to_structure(read_topas_inp(_inp(tmp_path, text)))
    assert says in str(err.value) and never not in str(err.value), str(err.value)


def test_a_stated_ce2_ion_is_refused_with_the_label_misprint(tmp_path):
    """A caller who states Ce2+ is refused by name, and told why: the only
    tabulated "Ce2+" row is a Ce3+ calculation (#626)."""
    path = _bare_site_fixture(tmp_path, "Ce")
    with pytest.raises(ValidationError, match=r"'Ce2\+'.*Ce3\+ calculation"):
        structure_from_cif(str(path), moment_ions={"Ce1": "Ce2+"},
                           moment_g={"Ce1": 0.8})


def test_a_stated_lanthanide_ion_reads_with_its_stated_g(tmp_path):
    """Positive control: the bare-Dy site reads once its ion and g are stated,
    each the caller's own value, and nothing is reported as assumed."""
    path = _bare_site_fixture(tmp_path, "Dy")
    diagnostics: list = []
    structure = structure_from_cif(str(path), moment_ions={"Dy1": "Dy2+"},
                                   moment_g={"Dy1": 1.5},
                                   diagnostics=diagnostics)
    atom = structure.phases[0].atoms[1]
    assert atom.moment.ion == "Dy2+" and atom.moment.g == 1.5
    assert not [d for d in diagnostics if "ION" in d.code or "LANDE" in d.code]


def test_an_explicitly_stated_ion_with_no_g_still_refuses_exactly_as_before(
        tmp_path):
    """An explicitly *stated* 4f ion (``moment_ions={"Dy1": "Dy3+"}``) with no
    g gets the ``resolve_g`` refusal naming it (issue #257 A5): stating one
    fact and not the other is the caller's own gap, and the reader assumes no
    g for it."""
    path = _bare_site_fixture(tmp_path, "Dy")
    with pytest.raises(ValidationError, match="4f/5f ion"):
        structure_from_cif(str(path), moment_ions={"Dy1": "Dy3+"})


@pytest.mark.parametrize("key,expected", [("LaMnO3", 3), ("Cr2WO6", 2),
                                          ("YMnO3", 1), ("ScMnO3", 2)])
def test_symmform_agrees_with_the_derived_subspace_on_every_fixture(
        tmp_path, key, expected):
    """``symmform`` is the producer's own constraint and the operators are
    rietx's, and the two agreeing on four published structures is evidence
    about the fixtures that neither side gives alone.

    It is a dimension comparison, which root ``CLAUDE.md`` warns is the weak
    form of a span test — and the right one here for a reason that does not
    apply there: the two sides come from *independent* sources, the file's
    producer and this package's operator algebra, so agreement is information
    about the file. The moment's own membership of the derived span is checked
    exactly, by the schema, one layer up.

    ``YMnO3``'s ``mx,2mx,0`` is the case that makes this more than a token
    count: one free parameter over two non-zero components, matching the
    derived basis [[1 2 0]].
    """
    diagnostics: list = []
    structure_from_cif(str(_fixture(tmp_path, key)), moment_ions=_IONS[key],
                       diagnostics=diagnostics)
    (hit,) = [d for d in diagnostics if d.code == "CIF_MAGNETIC_SYMMFORM"]
    assert hit.level == "info", hit.message
    assert hit.value == expected
    assert f"has {expected}" in hit.message


def test_a_symmform_that_disagrees_with_the_operators_warns(tmp_path):
    """...and warns rather than refuses, because the operators are the model
    (decision D-4) and the file's symmform is a record. A warning is what says
    the two sources disagree about the same site."""
    loop = _moment_loop([("Cr1", "0.0", "2.35", "0.0", "mx,my,mz")])
    diagnostics: list = []
    structure_from_cif(str(_fixture(tmp_path, "Cr2WO6", moment_loop=loop)),
                       moment_ions=_IONS["Cr2WO6"], diagnostics=diagnostics)
    (hit,) = [d for d in diagnostics if d.code == "CIF_MAGNETIC_SYMMFORM"]
    assert hit.level == "warning"
    assert "3 free parameters" in hit.message and "has 2" in hit.message


def test_a_magnitude_esd_the_structure_cannot_hold_is_named(tmp_path):
    """``magnitude_su`` is the esd of the *modulus*, which is a property of the
    fit and not of the structure — WP-1327 keeps it in
    ``FitReport.magnetic[i].magnitude_esd`` — so a Structure has nowhere to put
    it and the read says so rather than dropping it."""
    loop = _moment_loop(
        [("Mn1", "3.70000", "0.00000", "0.00000", "3.70000", "0.09000")],
        tags=("crystalaxis_x", "crystalaxis_y", "crystalaxis_z",
              "magnitude", "magnitude_su"))
    diagnostics: list = []
    structure_from_cif(str(_fixture(tmp_path, "LaMnO3", moment_loop=loop)),
                       moment_ions=_IONS["LaMnO3"], diagnostics=diagnostics)
    (hit,) = [d for d in diagnostics
              if d.code == "CIF_MAGNETIC_MAGNITUDE_ESD_NOT_STORED"]
    assert hit.value == pytest.approx(0.09)
    assert "FitReport.magnetic" in hit.suggestion


# ===========================================================================
# 6. nothing changes for a file with no magnetic block
# ===========================================================================

_NUCLEAR_CIFS = ("cod_1000055.cif", "fluorapatite.cif")


@pytest.mark.parametrize("name", _NUCLEAR_CIFS)
@pytest.mark.parametrize("aniso", [False, True])
def test_a_nuclear_cif_reads_and_writes_bit_identically(tmp_path, name, aniso):
    """The negative control for the whole rung: a file with no magnetic block
    must take exactly the path it always did, and the writer must emit no
    magnetic tag for a phase with no ``magnetic_symmetry``.

    Measured against the parent commit as well, once, and recorded in the
    handover report: all four shipped CIF fixtures hash identically on the
    structure, the diagnostics and the written bytes. What is asserted *here*
    is the environment-independent half — that the pair is a fixed point and
    that no magnetic tag appears — because a hash pinned in a test would be a
    claim about this machine's gemmi and pydantic rather than about the code.
    """
    source = Path(__file__).parent / "data" / name
    first = structure_from_cif(str(source), aniso=aniso)
    assert first.phases[0].magnetic_symmetry is None
    assert all(a.moment is None for a in first.phases[0].atoms)
    out1 = tmp_path / "a.cif"
    structure_to_cif(first, str(out1))
    text = out1.read_text(encoding="utf-8")
    assert "magn" not in text and "_atom_site_moment" not in text
    second = structure_from_cif(str(out1), aniso=aniso)
    out2 = tmp_path / "b.cif"
    structure_to_cif(second, str(out2))
    assert out1.read_bytes() == out2.read_bytes()


# ===========================================================================
# 7. the TOPAS stance
# ===========================================================================

_TOPAS_MAG = """\
str
   phase_name "Cr2WO6"
   space_group "P 42/m n m"
   mag_space_group "P n' n m"
   a 4.58200 b 4.58200 c 8.87000
   scale 0.0001
   site Cr1 x 0 y 0 z 0.33450 occ Cr+3 1 beq 0.3 mlx 0 mly @ 2.35 mlz 0
   site W1  x 0 y 0 z 0       occ W+6  1 beq 0.3
   site O1  x 0.30300 y 0.30300 z 0       occ O-2 1 beq 0.5
   site O2  x 0.30600 y 0.30600 z 0.34000 occ O-2 1 beq 0.5
"""


def _inp(tmp_path, text, name="mag.inp") -> str:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return str(path)


def test_the_registry_splits_the_magnetic_construct_by_keyword():
    """WP-1328's coverage task, asserted as the table rather than as behaviour.

    The one ``magnetic structure`` row at ``REFUSED`` over eight keywords is
    gone, and what replaces it is four stances that each say something
    different:

    * the site moments and the Landé g are **READ** (the build is behind
      ``to_structure(magnetic_symmetry=...)``, the way ``adps`` is behind
      ``aniso=True``);
    * ``mag_space_group`` is **READ**: a BNS or OG number is the group (and a
      ``str`` stating no ``space_group`` takes its nuclear group from it),
      while a Shubnikov *symbol*, which no dependency here parses, is carried
      as metadata and the build refuses a moment-bearing phase by name;
    * ``mag_only``/``mag_only_for_mag_sites`` stay **REFUSED**, now with the
      argument they always needed — a phase with no nuclear structure factor
      has no shape in WP-1327's model, which is a moment on a nuclear phase
      sharing one scale;
    * ``mag_atom_out`` is **IGNORED**, beside ``atom_out``, because an output
      directive carries nothing to read. (WP-1328's task list puts it in the
      read group; there is nothing in it to read, and the deviation is in the
      handover report.)
    """
    assert coverage.stance("mlx") is coverage.Stance.READ
    assert coverage.stance("mly") is coverage.Stance.READ
    assert coverage.stance("mlz") is coverage.Stance.READ
    assert coverage.stance("mg") is coverage.Stance.READ
    assert coverage.stance("mag_space_group") is coverage.Stance.READ
    assert coverage.stance("mag_only") is coverage.Stance.REFUSED
    assert coverage.stance("mag_only_for_mag_sites") is coverage.Stance.REFUSED
    assert coverage.stance("mag_atom_out") is coverage.Stance.IGNORED
    assert coverage.feature("mag_atom_out") is coverage.feature("atom_out")
    # a READ keyword is not scanned, because finding it changes nothing
    assert not {"mlx", "mly", "mlz", "mg"} & coverage.SCANNED
    assert {"mag_only", "mag_only_for_mag_sites"} <= coverage.SCANNED
    assert "mag_space_group" not in coverage.SCANNED
    # and the sentence that is now false is gone from the whole registry
    assert not [f for f in coverage.FEATURES
                if "no magnetic model" in f.why]


def test_a_topas_magnetic_phase_reads_with_the_moments_in_place(tmp_path):
    """The acceptance bullet: the moments arrive, and so does the stance."""
    diagnostics: list = []
    model = read_topas_inp(_inp(tmp_path, _TOPAS_MAG), diagnostics=diagnostics)
    (phase,) = model.phases
    assert phase.mag_space_group == "P n' n m"
    assert phase.space_group == "P 42/m n m"
    assert phase.sites[0].moment == {"mlx": 0.0, "mly": 2.35, "mlz": 0.0}
    assert phase.sites[0].vary["mly"] is True
    assert [s.moment for s in phase.sites[1:]] == [None, None, None]
    assert not model.coverage.reported     # every construct here is read

    built: list = []
    structure = topas_to_structure(model, magnetic_symmetry="58.395",
                                   diagnostics=built)
    (out,) = structure.phases
    assert out.magnetic_symmetry.bns_number == "58.395"
    # `mly 2.35` is fractional: 2.35 of the 4.582 Å b edge, in mu_B
    assert out.atoms[0].moment.values() == pytest.approx((0.0, 2.35 * 4.582,
                                                          0.0))
    assert out.atoms[0].moment.ion == "Cr3+"    # `occ Cr+3` normalises to it
    # WP-2341 B2: the reader carries the file's flag again
    assert out.atoms[0].moment.vary is None
    codes = [d.code for d in built]
    assert "TOPAS_MOMENT_CONVENTION" in codes
    assert "TOPAS_MOMENT_G_HELD" not in codes           # the file states no mg


@pytest.mark.parametrize("mg, refined", [
    ("mg @ 1.9", True),        # `@`: refined
    ("mg g_cr 1.9", True),     # a name is itself the refine flag (TR § 2.1)
    ("mg ! 1.9", False),       # held in the file, held here: nothing to say
    ("mg 1.9", False),
])
def test_a_refined_lande_g_is_reported_held(tmp_path, mg, refined):
    """#603: `mg` is refinable in TOPAS (Technical Reference § 9, p. 66, "The Lande
    splitting factor can be refined using the site-dependent parameter mg")
    and `Moment.g` is a plain float, so a refined g arrives held at the
    file's value. The read said nothing; it now says so, naming the site."""
    text = _TOPAS_MAG.replace("mly @ 2.35 mlz 0", f"mly @ 2.35 mlz 0 {mg}")
    assert text != _TOPAS_MAG
    model = read_topas_inp(_inp(tmp_path, text))
    assert model.phases[0].sites[0].moment["mg"] == 1.9
    built: list = []
    structure = topas_to_structure(model, magnetic_symmetry="58.395",
                                   diagnostics=built)
    assert structure.phases[0].atoms[0].moment.g == 1.9   # the value arrives
    held = [d for d in built if d.code == "TOPAS_MOMENT_G_HELD"]
    if not refined:
        assert held == []
        return
    (d,) = held
    assert d.level == "warning"
    assert d.where == ["phases.0.atoms.Cr1.moment.g"]
    assert "'Cr1' (g = 1.9)" in d.message and "held" in d.message


def test_a_topas_moment_with_no_group_supplied_is_refused_by_name(tmp_path):
    """The refusal that survives WP-1328, and the real gap behind it.

    TOPAS states the group as a Shubnikov **symbol** and M-5 refuses symbols by
    name — spglib exposes UNI, BNS and OG *numbers* and no symbol table, and
    guessing one is how a fit lands under the wrong group. So the moments read,
    the symbol is metadata, and building refuses until a group is supplied.
    """
    model = read_topas_inp(_inp(tmp_path, _TOPAS_MAG))
    with pytest.raises(TopasInpError) as excinfo:
        topas_to_structure(model)
    message = str(excinfo.value)
    assert "Shubnikov" in message
    assert "Cr2WO6" in message and "'Cr1'" in message
    assert "P n' n m" in message                 # the symbol the file wrote
    assert "magnetic_symmetry=" in message       # and the way out


def test_a_topas_mag_only_phase_is_refused_by_name(tmp_path):
    """``mag_only`` is a phase with no nuclear structure factor, and WP-1327's
    model is a moment on a nuclear phase sharing one scale — so importing its
    sites as an ordinary phase would add the nuclear intensity the file says is
    not there."""
    text = _TOPAS_MAG.replace("mlz 0", "mlz 0 mag_only")
    model = read_topas_inp(_inp(tmp_path, text))
    (hit,) = model.coverage.refused
    assert hit.feature.name == "magnetic-only phase"
    with pytest.raises(TopasInpError, match="no nuclear structure factor"):
        topas_to_structure(model, magnetic_symmetry="58.395")



def test_an_unresolvable_mag_space_group_number_is_refused_naming_the_file(
        tmp_path):
    """Review of #478, item 2, the reviewer's reproduction: a ``str`` with
    ``mag_space_group 999.1``, no ``space_group`` and no moment.

    Its nuclear group comes from the number, so the number is resolved while
    building — and it used to be resolved outside the guard that turns a
    schema error into a :class:`TopasInpError`, reaching the caller as a bare
    pydantic ``ValidationError`` naming no file (``io/CLAUDE.md``).
    """
    path = _inp(tmp_path, """\
str
   phase_name "x"
   mag_space_group 999.1
   a 5.0 b 6.0 c 7.0
   site Fe1 x 0 y 0 z 0 occ Fe+3 1 beq 0.3
""")
    with pytest.raises(TopasInpError) as excinfo:
        topas_to_structure(read_topas_inp(path))
    assert not isinstance(excinfo.value, ValidationError)
    message = str(excinfo.value)
    assert path in message and "'x'" in message and "999.1" in message

def test_a_magnetic_symmetry_for_a_phase_that_states_no_moment_is_refused(
        tmp_path):
    """A magnetic space group on a phase with no moment constrains nothing and
    contributes nothing, so storing it would be a claim the file never made."""
    text = _TOPAS_MAG.replace(" mlx 0 mly @ 2.35 mlz 0", "")
    model = read_topas_inp(_inp(tmp_path, text))
    assert topas_to_structure(model).phases[0].magnetic_symmetry is None
    with pytest.raises(TopasInpError,
                       match="no phase being built states a site moment"):
        topas_to_structure(model, magnetic_symmetry="58.395")
    with pytest.raises(TopasInpError, match="state no mlx/mly/mlz"):
        topas_to_structure(model, magnetic_symmetry={"Cr2WO6": "58.395"})


def test_one_spec_for_two_magnetic_phases_is_refused(tmp_path):
    """Which phase a single group belongs to is not a reader's guess."""
    text = _TOPAS_MAG + _TOPAS_MAG.replace('"Cr2WO6"', '"Cr2WO6_second"')
    model = read_topas_inp(_inp(tmp_path, text))
    with pytest.raises(TopasInpError, match="Which phase it belongs to"):
        topas_to_structure(model, magnetic_symmetry="58.395")
    built = topas_to_structure(model, magnetic_symmetry={
        "Cr2WO6": "58.395", "Cr2WO6_second": "58.395"})
    assert all(p.magnetic_symmetry is not None for p in built.phases)


def test_a_stated_moment_component_that_cannot_be_resolved_refuses(tmp_path):
    """The rule ``beq``, ``x`` and the ADP tensor already follow, extended to
    the moment: substituting 0 for a stated ``mlx`` is a moment pointing
    somewhere else, and |F_m|^2 is quadratic in it, so the error does not
    announce itself as an obviously broken pattern."""
    text = _TOPAS_MAG.replace("mly @ 2.35", "mly = Get(nothing);")
    with pytest.raises(TopasInpError, match="cannot read mly from site line"):
        read_topas_inp(_inp(tmp_path, text))


#: A ``str`` in the syntax of the Durham LaMnO₃ magnetic tutorial's
#: ``maglamno3_riet_04.inp`` (an ISODISTORT P1 export): ``mag_space_group 1.1``
#: and **no** ``space_group``, the moment resolved through a ``prm`` equation
#: carrying the equation's value after ``;:``. Synthetic: the tutorial is named
#: for its syntax only, and every number here is this file's own (the tutorial
#: states no licence). The ``MM_CrystalAxis_Display`` line TOPAS prints beside
#: the moment is left out until a TOPAS run of this str supplies it.
_TOPAS_TUTORIAL_P1 = """\
str
   phase_name "LaMnO3_P1"
   mag_space_group 1.1
   prm  Mn_1_dmlx  0.06810
   prm  Mn_1_mlx  = 0  + Mn_1_dmlx;:  0.06810`
   prm  Mn_1_mly  = 0  + 0.60240;:  0.60240`
   prm  Mn_1_mlz  = 0  + 0.04130;:  0.04130`
   a     5.61240
   b     5.83170
   c     7.74410
   al   90.00000
   be   90.00000
   ga   90.00000
   scale 0.01
   site La_1  x 0.98710 y 0.05230 z 0.25000 occ La 1 beq 1.0
   site Mn_1  x 0.00000 y 0.50000 z 0.00000 occ Mn 1 beq 1.0
      mlx = Mn_1_mlx; mly = Mn_1_mly; mlz = Mn_1_mlz;
   site O1_1  x 0.08120 y 0.48150 z 0.25000 occ O 1 beq 1.0
"""

#: The edges of the fixture's cell, in Å.
_TUTORIAL_EDGES = (5.61240, 5.83170, 7.74410)


def test_a_topas_moment_in_the_tutorials_syntax_is_fractional(tmp_path):
    """``mlx mly mlz`` reached through ``prm`` equations in a
    ``mag_space_group``-only ``str`` are fractional-basis components, so the
    stored crystal-axis moment is each times its edge.

    The TOPAS 6 Technical Reference § 9, p. 65 states it (Fmagc = L·Fmag with
    m = {mlx, mly, mlz}), a TOPAS 6 run measured it (2026-09-25), and the
    oblique-cell test below pins the conversion against TOPAS's L·m. This one
    pins the tutorial's *syntax*: the ``prm`` route, the ``;:`` values, and a
    ``str`` with no ``space_group``. The old crystal-axis reading stored
    (0.06810, 0.60240, 0.04130) and is 2.9 μ_B off here.  The
    ``MM_CrystalAxis_Display`` line TOPAS prints for this ``str`` is not in
    the fixture yet: it comes from a TOPAS run, and nothing here stands in
    for it.
    """
    diagnostics: list = []
    # the tutorial writes `occ Mn`, which states no charge and is refused
    # (test_a_topas_moment_site_with_no_charge_is_refused); Mn+3 is LaMnO3's
    model = read_topas_inp(_inp(tmp_path, _TOPAS_TUTORIAL_P1.replace(
        "occ Mn 1", "occ Mn+3 1")), diagnostics=diagnostics)
    (phase,) = model.phases                 # a `mag_space_group`-only str reads
    assert phase.space_group == "" and phase.mag_space_group == "1.1"
    built: list = []
    structure = topas_to_structure(model, diagnostics=built)
    (out,) = structure.phases
    assert out.magnetic_symmetry.bns_number == "1.1"
    assert out.space_group == "P 1"         # derived: the family group of 1.1
    mn = next(a for a in out.atoms if a.label == "Mn_1")
    fractional = (0.06810, 0.60240, 0.04130)
    assert mn.moment.values() == tuple(
        m * edge for m, edge in zip(fractional, _TUTORIAL_EDGES))
    codes = {d.code: d for d in built}
    assert "TOPAS_MOMENT_CONVENTION" in codes
    assert "fractional" in codes["TOPAS_MOMENT_CONVENTION"].message
    assert "MM_CrystalAxis_Display" in codes["TOPAS_MOMENT_CONVENTION"].suggestion
    read = codes["TOPAS_MAGNETIC_GROUP_READ"]
    assert read.where == ["phases.0.magnetic_symmetry", "phases.0.space_group"]
    assert "'P 1'" in read.message


def test_a_topas_moment_on_an_oblique_cell_is_a_per_axis_scale_not_a_rotation(
        tmp_path):
    """On a monoclinic cell the stored crystal-axis vector is
    ``(mlx·|a|, mly·|b|, mlz·|c|)``, and its Cartesian form is exactly
    TOPAS's ``L·m`` — the lattice matrix applied to (mlx, mly, mlz).

    The oblique cell is what separates the readings: the crystal-axis one
    (the old reader) stores (0.4, −0.3, 0.3), and a Cartesian-components one
    would rotate the vector off the per-axis scale. Both fail here.
    """
    text = ('str\n phase_name "mono"\n mag_space_group 1.1\n'
            ' a 5.2 b 6.9 c 8.4 al 90 be 115 ga 90\n scale 0.01\n'
            ' site Mn1 x 0.13 y 0.27 z 0.41 occ Mn+2 1 beq 0.5 '
            'mlx 0.4 mly -0.3 mlz 0.3\n')
    structure = topas_to_structure(read_topas_inp(_inp(tmp_path, text)))
    (out,) = structure.phases
    stored = np.array(out.atoms[0].moment.values())
    np.testing.assert_allclose(stored, [0.4 * 5.2, -0.3 * 6.9, 0.3 * 8.4],
                               rtol=0, atol=1e-12)
    from rietx.crystallography.adp import cartesian_basis

    cell = (5.2, 6.9, 8.4, 90.0, 115.0, 90.0)
    np.testing.assert_allclose(
        moment_to_cartesian(stored, cell),
        cartesian_basis(*cell) @ np.array([0.4, -0.3, 0.3]),
        rtol=0, atol=1e-12)
    assert moment_magnitude(stored, cell) == pytest.approx(3.2452, abs=1e-4)



#: TOPAS-64 v6's own per-reflection table for the oblique-cell ``str`` below
#: (run 2026-09-25 as a black-box oracle; ``tests/data/README.md`` has the row).
#: Columns h k l M d Th I_no_scale_pks I_after_scale_pks, the magnetic term
#: alone (``mag_only_for_mag_sites``); our input, TOPAS's output, verbatim.
_TOPAS_MONO3 = Path(__file__).parent / "data" / "topas_moment_basis_A_mono3_mag_hkl.txt"

#: The ``str`` that table was computed from, minus TOPAS's own peak-shape and
#: output lines: one Mn²⁺ site in BNS 1.1 on a β = 115° cell, a moment on all
#: three axes, ``mg 2`` so f = ⟨j₀⟩.
_TOPAS_MONO3_STR = ('str\n phase_name "A_mono3_mag"\n mag_space_group 1.1\n'
                    ' a 5.2 b 6.9 c 8.4 al 90 be 115 ga 90\n scale 1\n'
                    ' site Mn1 x 0.13 y 0.27 z 0.41 occ Mn+2 1 beq 0\n'
                    '    mlx 0.4 mly -0.3 mlz 0.3 mg 2\n')


def _magnetic_f2_by_hkl(phase) -> dict:
    """rietx's own |F_M⊥|² per reflection, keyed by the Friedel-canonical hkl,
    on the constant-wavelength neutron grid the TOPAS run used."""
    from rietx.model.forward import compile_model
    from rietx.params.vector import ParameterTable

    structure = rx.Structure(phases=[phase])
    instrument = rx.Instrument.constant_wavelength_neutron(2.41)
    tt = np.arange(5.0, 100.0 + 1e-9, 0.01)
    pattern = rx.PatternData(two_theta=tt.tolist(),
                             intensity=np.ones_like(tt).tolist())
    model = compile_model(structure, instrument, pattern, mode="rietveld")
    table = ParameterTable(structure, instrument)
    values = table.decode(table.x0())
    cell = tuple(values[f"phases.0.cell.{k}"]
                 for k in ("a", "b", "c", "alpha", "beta", "gamma"))
    reflections = model.phases[0].reflections
    d = np.asarray(reflections.d, dtype=float)
    f2 = np.asarray(model._magnetic_f2(0, d, values, cell), dtype=float)
    return {_friedel(tuple(int(v) for v in h)): f
            for h, f in zip(reflections.hkl, f2)}


def _friedel(hkl: tuple) -> tuple:
    return max(hkl, tuple(-v for v in hkl))


def test_topas_own_intensities_rerun_the_equal_d_pair_check(tmp_path):
    """The 54-pair ratio check behind ``TOPAS_MOMENT_CONVENTION``, as an
    artefact rather than a sentence (review of #478, follow-up).

    On a b-unique monoclinic cell (h k l) and (h −k l) have the same d, so
    their intensity ratio cancels the form factor, the Lorentz factor, the
    multiplicity and the scale, and is |F_M⊥|² over |F_M⊥|² alone: a function
    of the moment's *direction* only.  The moment is read through the TOPAS
    reader itself, so the reading under test is the one a user gets.  All 60
    strong pairs (both members ≥ 1 % of the table's strongest; the kit's 54
    also asked every candidate reading to predict both strong) match TOPAS to
    7e-10 in the log ratio under the fractional reading, the table printing ten
    figures; the crystal-axis reading — the one this reader took before the
    measurement — misses the median pair by ×1.58, past the 10 % the kit
    pre-registered as "disagrees".
    """
    topas: dict = {}
    for line in _TOPAS_MONO3.read_text(encoding="utf-8").splitlines():
        *hkl, _m, _d, _th, i_no_scale, _i = line.split()
        topas[_friedel(tuple(int(v) for v in hkl))] = float(i_no_scale)
    strongest = max(topas.values())
    strong = {key for key, i in topas.items() if i >= 1e-2 * strongest}
    pairs = sorted({tuple(sorted((key, _friedel((key[0], -key[1], key[2])))))
                    for key in strong if key[1] != 0
                    and _friedel((key[0], -key[1], key[2])) in strong})
    assert len(pairs) == 60, len(pairs)

    (phase,) = topas_to_structure(read_topas_inp(
        _inp(tmp_path, _TOPAS_MONO3_STR))).phases
    fractional = _magnetic_f2_by_hkl(phase)
    worst = max(abs(math.log((topas[p] / topas[q])
                             / (fractional[p] / fractional[q])))
                for p, q in pairs)
    assert worst < 1e-8, worst

    atom = phase.atoms[0]
    crystal_axis = phase.model_copy(update={"atoms": [atom.model_copy(update={
        "moment": atom.moment.model_copy(update={
            n: rx.Parameter(value=v, unit="mu_B") for n, v in zip(
                ("crystalaxis_x", "crystalaxis_y", "crystalaxis_z"),
                (0.4, -0.3, 0.3))})})]})
    old = _magnetic_f2_by_hkl(crystal_axis)
    misses = sorted(abs(math.log((topas[p] / topas[q]) / (old[p] / old[q])))
                    for p, q in pairs)
    assert misses[len(misses) // 2] > math.log(1.10)

def test_a_mag_space_group_only_phase_with_a_symbol_is_refused_by_name(
        tmp_path):
    """No ``space_group``, and a ``mag_space_group`` that is a *symbol*: there
    is no operator list to derive the nuclear group from, so the build refuses
    naming the phase and the symbol rather than guessing a group — whether or
    not the phase states a moment."""
    text = ('str\n phase_name "bare"\n mag_space_group "P n\' m a\'"\n'
            ' a 5.7 b 7.6 c 5.5\n scale 0.01\n'
            ' site Mn1 x 0 y 0 z 0 occ Mn+3 1 beq 0.5\n')
    model = read_topas_inp(_inp(tmp_path, text))
    assert model.phases[0].space_group == ""
    with pytest.raises(TopasInpError, match="states no space_group") as exc:
        topas_to_structure(model)
    assert "P n' m a'" in str(exc.value) and "'bare'" in str(exc.value)
    # a str stating neither group is still a skipped block, as before
    neither = read_topas_inp(_inp(tmp_path, text.replace(
        ' mag_space_group "P n\' m a\'"\n', ""), name="neither.inp"))
    assert not neither.phases
    (skipped,) = neither.skipped_blocks
    assert skipped.lacked == "space_group"


def test_a_topas_moment_site_with_no_charge_is_refused(tmp_path):
    """The tutorial's own ``occ Mn`` on a moment site states no oxidation
    state, and the moment depends on it, so the build is refused, naming the
    site, the Mn ions to choose from and TOPAS's own spelling of a charge
    (the 2026-12-20 ruling, reversing #1806's most-common-ion reading).  The
    same file with ``occ Mn+3`` builds (the test above)."""
    model = read_topas_inp(_inp(tmp_path, _TOPAS_TUTORIAL_P1))
    with pytest.raises(TopasInpError) as err:
        topas_to_structure(model)
    text = str(err.value)
    for part in ("'Mn_1'", "'Mn' states no oxidation state", "'Mn3+' (22%)",
                 "'Mn0' for the neutral atom", "occ Mn+2 for Mn2+"):
        assert part in text, (part, text)


def test_mag_only_for_mag_sites_stays_refused_in_the_tutorials_two_str_idiom(
        tmp_path):
    """``mag_only_for_mag_sites`` switches a site's nuclear term off, and the
    file that uses it (the Durham tutorial's ``maglamno3_riet_02.inp`` layout)
    states the nuclear structure in one ``str`` and restates the magnetic site
    in a second, ``mag_space_group``-only one carrying the keyword. Both now
    read as phases; *building* them without the keyword would count Mn's
    nuclear scattering twice, so it is refused, not dropped with a
    diagnostic."""
    text = ('str\n phase_name "LaMnO3"\n space_group Pnma\n'
            ' a 5.8120 b 7.7030 c 5.5810\n scale 0.01\n'
            ' site Mn x 0 y 0 z 0 occ Mn 1 beq 1.0\n'
            'str\n phase_name "LaMnO3_magnetic"\n mag_only_for_mag_sites\n'
            ' a 5.8120 b 7.7030 c 5.5810\n mag_space_group 62.448\n'
            ' site Mn x 0 y 0 z 0 occ Mn 1 beq 1.0\n'
            ' mlx @ 0.66120 mly @ 0.03140 mlz @ 0.01870\n scale 0.01\n')
    model = read_topas_inp(_inp(tmp_path, text))
    assert [p.name for p in model.phases] == ["LaMnO3", "LaMnO3_magnetic"]
    (hit,) = model.coverage.refused
    assert hit.feature.name == "magnetic-only phase"
    with pytest.raises(TopasInpError, match="twice"):
        topas_to_structure(model)


# ===========================================================================
# 8. the completeness oracle: nothing magnetic is dropped in silence
# ===========================================================================

#: Every magnetic keyword and tag the readers of this package know about,
#: derived from the declarations rather than restated — the vocabulary of
#: :mod:`rietx.crystallography.magcif` plus the magnetic rows of
#: :mod:`rietx.io.projects.coverage` — so a construct added to either shows up
#: here without anyone remembering to add it.
def _magnetic_vocabulary() -> set[str]:
    tags = set(magcif.READ_TAGS) | set(magcif.PRIVATE_TAGS)
    tags |= {tag for tag, _what in magcif.REFUSED_TAGS}
    tags |= {tag for tag, _why in magcif.IGNORED_TAGS}
    tags |= {tag for tag, _what in magcif.DRAFT_TAGS}
    tags |= {tag for tag, _what in magcif.REFUSED_SPELLINGS}
    keywords = {kw for feat in coverage.FEATURES for kw in feat.keywords
                if kw.startswith("mag") or kw in ("mlx", "mly", "mlz", "mg")}
    return tags | keywords


def test_no_shipped_fixture_carries_a_magnetic_construct_without_a_stance():
    """The oracle the acceptance asks for: **no reader drops a magnetic
    construct silently**, asserted over the whole shipped fixture set with a
    grep-derived list.

    Two halves, and the second is why this is a control and not a tautology:

    1. every magnetic token found in any shipped fixture must be one this
       package declares a stance on — a tag in
       :data:`~rietx.crystallography.magcif.READ_TAGS`, its known-and-ignored
       list (each with its reason) or its refused list, or a keyword with a
       row in :mod:`~rietx.io.projects.coverage`;
    2. the shipped set is *recorded*, so if someone adds a magnetic fixture the
       count changes and this test says so. Today it is zero, which is exactly
       what makes the synthetic fixtures above the only coverage of the magnetic
       readers — a fact worth failing on rather than assuming.
    """
    root = Path(__file__).parent / "data"
    vocabulary = _magnetic_vocabulary()
    #: tokens that *look* magnetic in a data file and are not: `mag` appears in
    #: "magnitude", "image", "magnesium"; the scan is anchored to a CIF tag or
    #: a TOPAS/FullProf keyword at a token boundary, and every hit has to have
    #: a stance.
    token = re.compile(r"(?m)(?:^\s*(_[A-Za-z0-9_.\-]*magn[A-Za-z0-9_.\-]*)"
                       r"|\b(mag_[a-z_]+|ml[xyz]|mg)\b)")
    found: dict[str, set[str]] = {}
    for path in sorted(root.rglob("*")):
        if path.is_dir() or path.suffix in (".xye", ".fxye", ".xy", ".dat",
                                            ".raw", ".png"):
            continue
        # the vendored COMCIFS dictionaries define every magnetic tag and
        # state no magnetic structure, so they are not fixtures a reader meets
        if "cif_dictionaries" in path.relative_to(root).parts:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="strict")
        except (UnicodeDecodeError, OSError):
            continue
        for match in token.finditer(text):
            hit = match.group(1) or match.group(2)
            found.setdefault(hit, set()).add(str(path.relative_to(root)))
    undeclared = {hit: sorted(where) for hit, where in found.items()
                  if hit not in vocabulary
                  and not any(hit.startswith(t) for t in vocabulary)}
    assert not undeclared, (
        f"magnetic constructs in shipped fixtures with no declared stance: "
        f"{undeclared}. Add a row to io/projects/coverage.py or to "
        f"crystallography/magcif.py's tag lists — a construct with no stance "
        f"is one that is dropped in silence.")
    assert not found, (
        f"a shipped fixture now carries a magnetic construct ({sorted(found)}) "
        f"where none did when WP-1328 landed. That is not a failure — it is "
        f"this test saying the magnetic readers now have a shipped fixture and "
        f"the synthetic ones above are no longer their only coverage. Update "
        f"this assertion, and point the round-trip tests at the new file.")



def test_a_known_and_ignored_tag_is_not_listed_as_read_and_says_why():
    """Review of #478, item 3: four tags sat in ``READ_TAGS`` that no code
    reads, and the stance test above counted membership as the stance.

    Each now sits in ``IGNORED_TAGS`` with the reason it changes nothing that
    is built, the two lists are disjoint, and no ignored tag is one the writer
    emits (a tag written and never read back would be a field lost on the next
    round trip).
    """
    ignored = {tag for tag, _why in magcif.IGNORED_TAGS}
    # the four moved out of READ_TAGS stay ignored; the rest of the list is
    # the dictionary census's (test_magcif_dictionary_census.py)
    assert ignored >= {"_space_group_magn.name_OG",
                       "_parent_space_group.IT_number",
                       "_parent_space_group.transform_Pp_abc",
                       "_atom_site_moment.refinement_flags_magnetic"}
    assert not ignored & set(magcif.READ_TAGS)
    assert not ignored & set(magcif.WRITTEN_TAGS)
    assert all(len(why) > 40 for _tag, why in magcif.IGNORED_TAGS)

def test_every_written_magnetic_tag_is_one_the_reader_takes_back(tmp_path):
    """The writer's vocabulary is a subset of the reader's, checked on a real
    file rather than by comparing two lists.

    A tag written and not read is a field lost on the next round trip, and the
    two lists agreeing on paper is not evidence that the code uses them.
    """
    structure = _read(tmp_path, "Cr2WO6")
    out = tmp_path / "w.cif"
    structure_to_cif(structure, str(out))
    written = {t for t in re.findall(r"(?m)^\s*(_[A-Za-z0-9_.\-]+)",
                                     out.read_text(encoding="utf-8"))
               if "magn" in t or "moment" in t or "propagation" in t
               or t.startswith("_parent_")}
    assert written, "the writer emitted no magnetic tag at all"
    readable = set(magcif.READ_TAGS) | set(magcif.PRIVATE_TAGS) | {
        # the loop `id` columns, which are keys and carry no model state
        "_space_group_symop_magn_operation.id",
        "_space_group_symop_magn_centering.id",
        "_parent_propagation_vector.id",
    }
    assert written <= readable, sorted(written - readable)
    assert set(magcif.WRITTEN_TAGS) >= written - set(magcif.PRIVATE_TAGS)


# ===========================================================================
# 9. the refined write-back: where the modulus esd goes, and what a fixed
#    precision costs
# ===========================================================================

def test_a_refined_moment_writes_its_modulus_esd_and_survives_the_round_trip(
        tmp_path):
    """The exporter's hook, on the numbers WP-1327's Cr2WO6 fit actually gives.

    A refined moment's components carry **no** ``stderr`` by design (WP-1327:
    they are written back from the DOFs and the DOF that carries the esd is the
    modulus), so ``_atom_site_moment.magnitude_su`` is where the uncertainty
    goes and ``write_refinement_cif`` supplies it from
    ``phases.i.atoms.j.moment.dof0`` — the one writer, never recomputed.

    The precision claim is asserted rather than hoped for: 2.0784535703041347
    is written as the shortest text for its double (``_moment_number``), so
    the value that comes back is the one that was refined, bit for bit, and so
    is the modulus esd — and every subsequent read and write is exact too.
    """
    import gemmi

    from rietx.crystallography.cif import write_structure_block

    fitted = 2.0784535703041347
    esd = 0.06551
    structure = _read(tmp_path, "Cr2WO6")
    phase = structure.phases[0]
    atom = phase.atoms[0]
    assert atom.label == "Cr1"
    phase = phase.model_copy(update={"atoms": [
        atom.model_copy(update={"moment": atom.moment.model_copy(update={
            "crystalaxis_x": rx.Parameter(value=-1.1419873752181259e-06,
                                          vary=True, unit="mu_B"),
            "crystalaxis_y": rx.Parameter(value=fitted, vary=True,
                                          unit="mu_B"),
            "crystalaxis_z": rx.Parameter(value=0.0, vary=True, unit="mu_B"),
        })}), *phase.atoms[1:]]})

    doc = gemmi.cif.Document()
    block = doc.add_new_block("refined")
    write_structure_block(block, phase, moment_magnitude_esds={"Cr1": esd})
    out = tmp_path / "refined.cif"
    doc.write_file(str(out))
    assert "_atom_site_moment.magnitude_su" in out.read_text(encoding="utf-8")

    diagnostics: list = []
    first = structure_from_cif(str(out), diagnostics=diagnostics)
    got = first.phases[0].atoms[0].moment
    assert got.crystalaxis_y.value == fitted
    assert got.crystalaxis_y.stderr is None      # the components never had one
    (named,) = [d for d in diagnostics
                if d.code == "CIF_MAGNETIC_MAGNITUDE_ESD_NOT_STORED"]
    assert named.value == esd

    # ...and from here on it is exact
    out2 = tmp_path / "again.cif"
    structure_to_cif(first, str(out2))
    second = structure_from_cif(str(out2))
    assert _stored(first.phases[0]) == _stored(second.phases[0])


#: A moment along YMnO3's tied ``mx,2mx,0`` direction whose five-decimal
#: rounding leaves the line: (0.1456956, 0.2913912) prints ``0.14570 0.29139``,
#: 4e-6 μ_B off it, past ``in_span``'s 1e-6.  Synthetic — the *shape* of the
#: case a solver's own ``write_magcifs`` output was refused on (2026-09-23).
_TIED_X = 0.1456956


def _ymno3_with_tied_moment(tmp_path):
    phase = _read(tmp_path, "YMnO3").phases[0]
    j = next(i for i, a in enumerate(phase.atoms) if a.moment is not None)
    atom = phase.atoms[j]
    moment = atom.moment.model_copy(update={
        name: rx.Parameter(value=value, unit="mu_B")
        for name, value in zip(("crystalaxis_x", "crystalaxis_y",
                                "crystalaxis_z"),
                               (_TIED_X, 2 * _TIED_X, 0.0))})
    atoms = [a.model_dump() for a in phase.atoms]
    atoms[j] = atom.model_copy(update={"moment": moment}).model_dump()
    # validated, not model_copy'd: the moment is on the line to float
    # precision, so the in-memory model passes the check the reader applies
    phase = rx.Phase.model_validate({**phase.model_dump(), "atoms": atoms})
    return rx.Structure(phases=[phase]), j


def test_a_moment_on_a_tied_direction_reads_back_from_its_own_writer(tmp_path):
    """The writer's file passes the reader's span test on the moment it wrote.

    The reproduction first: the site allows only [1, 2, 0], and the same moment
    rounded to five decimals per component — what the writer printed until
    2026-09-24 — is outside that span at the validator's 1e-6, so the reader
    refused its own writer's file.  Written as the double itself it comes back
    exactly, and exactly on the line.
    """
    structure, j = _ymno3_with_tied_moment(tmp_path)
    phase = structure.phases[0]
    atom = phase.atoms[j]
    basis = phase.magnetic_symmetry.group().allowed_moment_basis(
        (atom.x.value, atom.y.value, atom.z.value))
    assert [list(map(int, r)) for r in basis] == [[1, 2, 0]]
    assert in_span(basis, atom.moment.values())
    assert not in_span(basis, [round(v, 5) for v in atom.moment.values()])

    out = tmp_path / "tied.cif"
    structure_to_cif(structure, str(out))
    back = structure_from_cif(str(out)).phases[0].atoms[j].moment
    assert list(back.values()) == list(atom.moment.values())


def test_a_tied_moment_round_trips_bit_and_byte_identically(tmp_path):
    """read → write → read is bit-identical on every stored field, and
    write → read → write byte-identical, on the synthetic tied moment — the
    fixed-point claim the four published fixtures make, on a moment whose
    components carry every digit a refinement leaves in them."""
    structure, _ = _ymno3_with_tied_moment(tmp_path)
    out0 = tmp_path / "zero.cif"
    structure_to_cif(structure, str(out0))
    first = structure_from_cif(str(out0))
    out1 = tmp_path / "one.cif"
    structure_to_cif(first, str(out1))
    second = structure_from_cif(str(out1))
    out2 = tmp_path / "two.cif"
    structure_to_cif(second, str(out2))
    assert _stored(structure.phases[0]) == _stored(first.phases[0])
    assert _stored(first.phases[0]) == _stored(second.phases[0])
    assert out0.read_bytes() == out1.read_bytes() == out2.read_bytes()


# ===========================================================================
# 9b. a refined oblique cell: the magnitude is computed on the printed cell
#     (review of #478, item 1)
# ===========================================================================

#: A refined angle carries more digits than the core writer prints: β goes out
#: as ``100.1235(12)``.  Synthetic numbers, the reviewer's reproduction.
_REFINED_BETA = 100.123456789
_REFINED_BETA_ESD = 0.0012
_OBLIQUE_MOMENT = 3.1234567891


def _refined_oblique(tmp_path, *, sites, moments, cell, angle, esd, parent,
                     it, bns, operations, name="oblique", ions=None):
    """A magCIF read, then its one refinable angle set to a refined double."""
    path = _magcif(tmp_path, name, parent=parent, it=it, bns=bns,
                   symbol=parent, cell=cell, operations=operations,
                   sites=sites, moment_loop=_moment_loop(moments))
    phase = structure_from_cif(str(path), moment_ions=ions).phases[0]
    update = {n: rx.Parameter(value=angle, stderr=esd)
              for n in (("alpha", "beta", "gamma") if cell[3] == cell[4]
                        == cell[5] else ("beta",))}
    phase = phase.model_copy(update={
        "cell": phase.cell.model_copy(update=update)})
    return rx.Phase.model_validate(phase.model_dump())


def _moment_row(path) -> dict[str, str]:
    """The first ``_atom_site_moment`` row of a written file, by column name."""
    import gemmi

    block = gemmi.cif.read(str(path)).sole_block()
    names = ["label", "crystalaxis_x", "crystalaxis_y", "crystalaxis_z",
             "crystalaxis_x_su", "crystalaxis_y_su", "crystalaxis_z_su",
             "magnitude", "magnitude_su"]
    table = block.find("_atom_site_moment.", names)
    return dict(zip(names, (table[0][i] for i in range(len(names))),
                    strict=True))


def _write_refined(tmp_path, phase, esds, name="refined.cif"):
    import gemmi

    from rietx.crystallography.cif import write_structure_block

    doc = gemmi.cif.Document()
    write_structure_block(doc.add_new_block("refined"), phase,
                          moment_magnitude_esds=esds)
    out = tmp_path / name
    doc.write_file(str(out))
    return out


def _one_site_magnetic(parent, cell6, label, moment):
    """A phase on ``parent``'s site 1a under the k = 0 candidate ``label``."""
    from rietx.crystallography.magnetic.isotropy import candidates
    from rietx.schemas.structure import MagneticSymmetry, Moment
    from tests.test_magnetic import atom, cell

    (found,) = [c for c in candidates(parent, (0.0, 0.0, 0.0), (0, 0, 0))
                .candidates if c.label == label]
    ops, cent = found.group.xyz_strings()
    return rx.Phase(
        name="oblique", space_group=parent, cell=cell(*cell6),
        atoms=[atom("M1", "Fe", (0.0, 0.0, 0.0),
                    moment=Moment.from_values(moment, "Fe3+"))],
        magnetic_symmetry=MagneticSymmetry(operations=list(ops),
                                           centerings=list(cent)))


def test_a_moment_along_a_symmetry_fixed_axis_writes_its_component_su(
        tmp_path):
    """MnF2 (136.499): symmetry fixes the Mn moment along c, so the modulus
    is its one degree of freedom and ``crystalaxis_z`` *is* the modulus.  Its
    su is ``magnitude_su``, written in the component's own ``_su`` column;
    the two components symmetry fixes at zero keep ``.``.  On the base every
    component su was ``.``, so a reader taking the components and their su
    columns got a refined moment with no uncertainty.  The file reads back
    through the magCIF reader with that su on the component, and a rewrite is
    a fixed point."""
    from tests.test_magnetic import _mnf2

    phase = _mnf2((0.0, 0.0, 4.648772416080094))
    out = _write_refined(tmp_path, phase, {"Mn": 0.022203386387162478})
    row = _moment_row(out)
    assert row["crystalaxis_z_su"] == row["magnitude_su"] == "0.022203386387162478"
    assert row["crystalaxis_x_su"] == row["crystalaxis_y_su"] == "."
    back = structure_from_cif(str(out), moment_ions={"Mn": "Mn2+"})
    m = back.phases[0].atoms[0].moment
    assert m.crystalaxis_z.stderr == 0.022203386387162478
    assert m.crystalaxis_x.stderr is None and m.crystalaxis_y.stderr is None
    again = tmp_path / "again.cif"
    structure_to_cif(back, str(again))
    assert _moment_row(again)["crystalaxis_z_su"] == "0.022203386387162478"


@pytest.mark.parametrize("parent, cell6, label, moment, share", [
    # P4/mmm, BNS 65.486 on 1a: basis (1,-1,0); |m| = t*sqrt(2), so each
    # nonzero component carries su(|m|)/sqrt(2)
    ("P 4/m m m", (4.0, 4.0, 5.0, 90.0, 90.0, 90.0), "S10(rank 1)#2",
     (1.3, -1.3, 0.0), (1 / math.sqrt(2), 1 / math.sqrt(2), None)),
    # P6/mmm, BNS 65.486 on 1a: basis (1,1,0); gamma = 120 deg makes a + b a
    # vector of length a, so |m| = t and both components carry the full su
    ("P 6/m m m", (4.0, 4.0, 5.0, 90.0, 90.0, 120.0), "S12(rank 1)#2",
     (1.7, 1.7, 0.0), (1.0, 1.0, None)),
])
def test_an_oblique_symmetry_fixed_direction_writes_each_component_share(
        tmp_path, parent, cell6, label, moment, share):
    """The rule is su(m_i) = |u_i|·su(|m|), u = m/|m| in the file's own
    crystal-axis components under the cosine metric ``cif_mag.dic`` defines,
    not a Cartesian cosine.  The shares here are worked by hand from the cell,
    not read from the writer: on the hexagonal cell the two components are
    both the modulus, so each carries the whole su."""
    phase = _one_site_magnetic(parent, cell6, label, moment)
    from rietx.crystallography.magnetic.operators import MagneticGroup
    basis = MagneticGroup.from_xyz(
        phase.magnetic_symmetry.operations,
        phase.magnetic_symmetry.centerings).allowed_moment_basis(
            (0.0, 0.0, 0.0))
    assert len(basis) == 1, "the fixture must fix the direction"
    su = 0.0371
    row = _moment_row(_write_refined(tmp_path, phase, {"M1": su}))
    for axis, want in zip("xyz", share, strict=True):
        got = row[f"crystalaxis_{axis}_su"]
        if want is None:
            assert got == "."
        else:
            assert float(got) == pytest.approx(want * su, rel=1e-12, abs=0)
    assert float(row["magnitude_su"]) == su


def test_a_moment_with_free_directions_keeps_its_component_su_unwritten(
        tmp_path):
    """Two or more free directions need the full covariance, which is a
    larger change: every component su stays ``.``, and the file is
    byte-identical to one written without the rule (the same phase with no
    modulus esd differs only in ``magnitude_su``)."""
    phase = _one_site_magnetic("P 4/m m m", (4.0, 4.0, 5.0, 90.0, 90.0, 90.0),
                               "S10(a,b)", (1.1, 0.4, 0.0))
    row = _moment_row(_write_refined(tmp_path, phase, {"M1": 0.05}))
    assert [row[f"crystalaxis_{a}_su"] for a in "xyz"] == [".", ".", "."]
    assert row["magnitude_su"] == "0.05"


def test_a_direction_the_fit_held_keeps_its_component_su_unwritten(tmp_path):
    """The narrow reading's separating case.  The cubic collinear moment has
    one free parameter after the fit, the modulus, because both angles are
    held: the powder cannot see the direction (Shirane 1959, *Acta Cryst.*
    12, 282, p. 284).  Two starts give components 2.1 mu_B apart at the same
    modulus, so a share of su(|m|) on each would be two files contradicting
    each other, each "measured".  Symmetry does not fix this direction, so
    all three stay ``.``; ``magnitude_su`` is written as before.  This fails
    under the wide reading (any moment with one free parameter)."""
    from tests.test_magnetic import _cubic_phase, _fit

    rows = []
    for k, start in enumerate(((2.0, 0.5, 0.5), (0.5, 0.5, 2.0))):
        ref, result = _fit(_cubic_phase((3.0, 0.0, 0.0)), _cubic_phase(start))
        assert set(result.stages[-1].held) == {
            "phases.0.atoms.M.moment.dof1", "phases.0.atoms.M.moment.dof2"}
        out = tmp_path / f"cubic{k}.cif"
        ref.write_cif(str(out))
        row = _moment_row(out)
        assert [row[f"crystalaxis_{a}_su"] for a in "xyz"] == [".", ".", "."]
        assert row["magnitude_su"] != "."
        rows.append(row)
    # the two files' components really are far apart at one modulus
    gap = max(abs(float(rows[0][f"crystalaxis_{a}"])
                  - float(rows[1][f"crystalaxis_{a}"])) for a in "xyz")
    assert gap > 2.0
    assert float(rows[0]["magnitude"]) == pytest.approx(
        float(rows[1]["magnitude"]), abs=1e-6)


def _round_trip_twice(tmp_path, phase, esds=None, diagnostics=None):
    """write -> read -> write -> read, the first write through the exporter's
    own block writer so a ``magnitude_su`` can be supplied per site."""
    import gemmi

    from rietx.crystallography.cif import write_structure_block

    doc = gemmi.cif.Document()
    write_structure_block(doc.add_new_block("refined"), phase,
                          moment_magnitude_esds=esds)
    out0 = tmp_path / "refined.cif"
    doc.write_file(str(out0))
    first = structure_from_cif(str(out0), diagnostics=diagnostics)
    out1 = tmp_path / "one.cif"
    structure_to_cif(first, str(out1))
    second = structure_from_cif(str(out1))
    out2 = tmp_path / "two.cif"
    structure_to_cif(second, str(out2))
    third = structure_from_cif(str(out2))
    return out0, first, second, third, (out1, out2)


def test_a_refined_oblique_cell_reads_back_from_its_own_writer(tmp_path):
    """The reviewer's reproduction: ``P -1``, Fe1's moment (3.1234567891, 0,
    3.1234567891), β = 100.123456789(12).

    The core writer prints β as ``100.1235(12)``; the magnitude used to be
    computed on the unrounded β, 1.8e-6 μ_B away from what the reader
    recomputes on the printed one, against a stated precision of 6e-11, and
    the reader refused the file.  It is now computed on the printed cell, so
    it is exactly the reader's number: the moment comes back bit for bit and
    every field is a fixed point from the first read on.
    """
    phase = _refined_oblique(
        tmp_path, parent="P -1", it=2, bns="2.4",
        operations=("x,y,z,+1", "-x,-y,-z,+1"),
        cell=(5.1, 6.2, 7.3, 90.0, 100.0, 90.0),
        angle=_REFINED_BETA, esd=_REFINED_BETA_ESD,
        sites=("Fe1 Fe 0.0 0.0 0.0 1",),
        moments=[("Fe1", _OBLIQUE_MOMENT, "0", _OBLIQUE_MOMENT, "mx,my,mz")],
        ions={"Fe1": "Fe3+"})
    # the reproduction: the unrounded cell's |m| is not the printed cell's
    printed = (5.1, 6.2, 7.3, 90.0, 100.1235, 90.0)
    m = (_OBLIQUE_MOMENT, 0.0, _OBLIQUE_MOMENT)
    assert abs(moment_magnitude(m, phase.cell.lengths_angles())
               - moment_magnitude(m, printed)) > 1e-6
    out0, first, second, third, (out1, out2) = _round_trip_twice(
        tmp_path, phase)
    assert "100.1235(12)" in out0.read_text(encoding="utf-8")
    assert _stored(first.phases[0]) == _stored(phase)
    assert first.phases[0].cell.beta.value == 100.1235
    assert first.model_dump() == second.model_dump() == third.model_dump()
    assert out1.read_bytes() == out2.read_bytes()


def test_a_fixed_moment_beside_a_refined_one_reads_back(tmp_path):
    """``write_refinement_cif``'s two rows: a refined site with a
    ``magnitude_su`` and a **fixed** one with none.

    The fixed site is the one the old writer could not escape — no su widens
    its tolerance, so the magnitude has to be exactly the reader's number —
    and both are written through the exporter's block writer.
    """
    phase = _refined_oblique(
        tmp_path, parent="P -1", it=2, bns="2.4",
        operations=("x,y,z,+1", "-x,-y,-z,+1"),
        cell=(5.1, 6.2, 7.3, 90.0, 100.0, 90.0),
        angle=_REFINED_BETA, esd=_REFINED_BETA_ESD,
        sites=("Fe1 Fe 0.0 0.0 0.0 1", "Fe2 Fe 0.5 0.5 0.5 1"),
        moments=[("Fe1", _OBLIQUE_MOMENT, "0", _OBLIQUE_MOMENT, "mx,my,mz"),
                 ("Fe2", "-1.9876543219", "0.4321987654", "2.2468013579",
                  "mx,my,mz")],
        ions={"Fe1": "Fe3+", "Fe2": "Fe3+"})
    diagnostics: list = []
    out0, first, second, third, (out1, out2) = _round_trip_twice(
        tmp_path, phase, {"Fe1": 0.0655}, diagnostics=diagnostics)
    assert "_atom_site_moment.magnitude_su" in out0.read_text(encoding="utf-8")
    for want, got in zip(phase.atoms, first.phases[0].atoms):
        assert got.moment.values() == want.moment.values()
    assert [d.where for d in diagnostics
            if d.code == "CIF_MAGNETIC_MAGNITUDE_ESD_NOT_STORED"] == [
        ["phases.0.atoms.Fe1.moment"]]
    assert _stored(first.phases[0]) == _stored(phase)
    assert first.model_dump() == second.model_dump() == third.model_dump()
    assert out1.read_bytes() == out2.read_bytes()


def test_a_rhombohedral_cell_on_rhombohedral_axes_reads_back(tmp_path):
    """R -3 on rhombohedral axes, α = β = γ refined to a double.

    The third shape the reviewer named: all three angles are printed rounded,
    and a moment along the three-fold, (m, m, m), has a magnitude that turns
    on every one of them.
    """
    third = 1.2345678901
    phase = _refined_oblique(
        tmp_path, parent="R -3", it=148, bns="148.17",
        operations=("x,y,z,+1", "z,x,y,+1", "y,z,x,+1",
                    "-x,-y,-z,+1", "-z,-x,-y,+1", "-y,-z,-x,+1"),
        cell=(5.4, 5.4, 5.4, 56.0, 56.0, 56.0),
        angle=56.123456789, esd=0.0011,
        sites=("Fe1 Fe 0.0 0.0 0.0 1",),
        moments=[("Fe1", third, third, third, "mx,mx,mx")],
        ions={"Fe1": "Fe3+"})
    assert phase.space_group.endswith(":R")
    out0, first, second, three, (out1, out2) = _round_trip_twice(
        tmp_path, phase)
    assert first.phases[0].cell.alpha.value == 56.1235
    assert first.phases[0].atoms[0].moment.values() == (third, third, third)
    assert _stored(first.phases[0]) == _stored(phase)
    assert first.model_dump() == second.model_dump() == three.model_dump()
    assert out1.read_bytes() == out2.read_bytes()


def test_the_modulus_esd_comes_from_the_dof_row_and_nowhere_else(tmp_path):
    """``_moment_esds`` reads ``phases.i.atoms.j.moment.dof0`` and does not
    recompute anything (WP-1076: one writer per number).

    A site whose moment did not refine is **absent** from the mapping and the
    writer puts a CIF ``.`` there — inapplicable, which is the right word: a
    component written back from a held modulus has no esd of its own, and a
    ``0`` there would state a moment known exactly.
    """
    from rietx.io.exporters import _moment_esds

    structure = _read(tmp_path, "LaMnO3")
    phase = structure.phases[0]

    class _Row:
        def __init__(self, path, stderr):
            self.path, self.stderr = path, stderr

    class _Result:
        parameters = [_Row("phases.0.atoms.Mn1.moment.dof0", 0.3275),
                      _Row("phases.0.atoms.Mn1.dof.0", 0.001)]

    assert _moment_esds(_Result(), 0, phase) == {"Mn1": pytest.approx(0.3275)}

    class _NoEsd:
        parameters = [_Row("phases.0.atoms.Mn1.moment.dof0", None)]

    assert _moment_esds(_NoEsd(), 0, phase) == {}
    assert magcif._number_or_dot(None) == "."
    assert magcif._number_or_dot(float("nan")) == "."
    assert magcif._number_or_dot(0.3275) == "0.3275"
    # a phase with no magnetic symmetry is not even walked
    nuclear = phase.model_copy(update={
        "magnetic_symmetry": None,
        "atoms": [a.model_copy(update={"moment": None}) for a in phase.atoms]})
    assert _moment_esds(_Result(), 0, nuclear) == {}


# ===========================================================================
# 10. the FullProf `.pcr` stance, and why it is a refusal
# ===========================================================================

def _pcr_fixtures():
    """The `.pcr` fixture writers, borrowed from the reader's own test file.

    Imported rather than re-typed: those fixtures are the corpus evidence for
    the two magnetic sub-grammars — every line of them is quoted from a named
    real file — and a second copy here would be a second thing to keep true.
    """
    from tests.test_projects_fullprof import _magnetic_isy1, _magnetic_isy2, _pcr, _phase

    return _pcr, _phase, _magnetic_isy1, _magnetic_isy2


def test_a_jbt_1_phase_is_refused_with_the_argument_wp1327_left_standing(tmp_path):
    """The refusal survives WP-1327, and the *reason* had to change.

    Until this rung the sentence was "rietx has no magnetic scattering model",
    and WP-1327 made that false. A stale reason in a refusal is the diagnostic
    that is true of an intermediate state and false of the reported one, so it
    is replaced by the two reasons that are still true:

    * a ``Jbt = 1`` phase is a **pure magnetic** phase — its own ``Scale``, no
      nuclear structure factor, only the magnetic atoms listed, a form-factor
      label in the species column and ``P -1`` as the symbol — which is
      FullProf's spelling of a TOPAS ``mag_only``, and WP-1327's model is a
      moment on a *nuclear* phase sharing one scale;
    * its symmetry is a magnetic **representation** and not a Shubnikov
      operator list.

    The second is the one worth measuring, and the corpus's own fixture
    measures it: ``SYMM Y, X, -Z+1`` with ``MSYM -u,-v,w`` gives a moment
    matrix of diag(−1, −1, 1) where the Shubnikov axial action ε·det(R)·R for
    that rotation is (v, u, −w). The two disagree, so those lines cannot both
    be read as one magnetic space-group operator, and **which reading is right
    is not something any file on this tree settles** — so the conversion is
    refused rather than guessed. A wrong ε is a fit under the wrong magnetic
    group, reported with a confident esd.
    """
    from rietx.io.projects.fullprof import (
        MAGNETIC_PHASE_REFUSAL,
        FullProfPcrError,
        read_fullprof_pcr,
    )
    from rietx.io.projects.fullprof import to_structure as pcr_to_structure

    _pcr, _phase, _magnetic_isy1, _magnetic_isy2 = _pcr_fixtures()

    # the measurement the refusal's second half rests on
    rotation = np.array([[0, 1, 0], [1, 0, 0], [0, 0, -1]])   # SYMM Y, X, -Z+1
    msym = np.diag([-1, -1, 1])                               # MSYM -u,-v,w
    axial = round(float(np.linalg.det(rotation))) * rotation
    assert not np.array_equal(msym, axial)
    assert not np.array_equal(msym, -axial)

    path = _pcr(tmp_path, "mag.pcr", _phase(), _magnetic_isy1())
    model = read_fullprof_pcr(path)
    assert len(model.magnetic_phases) == 1
    with pytest.raises(FullProfPcrError) as excinfo:
        pcr_to_structure(model)
    message = str(excinfo.value)
    assert "pure magnetic" in message
    assert "magnetic *representation*" in message or "representation" in message
    assert "no magnetic scattering model" not in message   # the stale reason
    assert MAGNETIC_PHASE_REFUSAL in message


def test_nuclear_only_still_names_what_it_omitted(tmp_path):
    """The omission is the caller's declared choice, which is not the same as
    the omission being invisible.

    ``nuclear_only=True`` returns the nuclear subset; the channel then says
    which phases went and how large they were — the sub-grammar, the site
    count, the propagation vectors, which moment columns are non-zero and the
    phase's own R_Bragg — so a caller can see the size of what they asked to
    drop.
    """
    from rietx.io.projects.fullprof import read_fullprof_pcr
    from rietx.io.projects.fullprof import to_structure as pcr_to_structure

    _pcr, _phase, _magnetic_isy1, _magnetic_isy2 = _pcr_fixtures()
    path = _pcr(tmp_path, "mag.pcr", _phase(), _magnetic_isy1(), _magnetic_isy2())
    model = read_fullprof_pcr(path)
    diagnostics: list = []
    structure = pcr_to_structure(model, nuclear_only=True,
                                 diagnostics=diagnostics)
    assert len(structure.phases) == 1
    omitted = [d for d in diagnostics
               if d.code == "FULLPROF_MAGNETIC_PHASE_OMITTED"]
    assert len(omitted) == 2
    assert all(d.level == "warning" for d in omitted)
    assert "Jbt 1" in omitted[0].message and "Isy -1" in omitted[0].message
    assert "Isy -2" in omitted[1].message
    assert omitted[0].value is not None                 # its own R_Bragg


def test_a_fourier_component_phase_is_refused_naming_the_form(tmp_path):
    """``Jbt`` values this reader has no file for are refused, and the message
    names the **Fourier-component** magnetic form explicitly.

    Two different fences in one sentence, and they are worth keeping apart. A
    phase whose moments are stated as amplitudes per propagation vector is
    outside rietx's magnetic model *whatever* its Jbt — WP-1327 carries a
    single commensurate moment per site, and this is the same fence
    ``Structure.from_cif`` states by name for a magCIF's
    ``_atom_site_moment_Fourier`` loop. But **which** Jbt selects that layout
    is something this reader does not claim to know, because no file it was
    written against states one, and a wrong guess desynchronises every line
    after it: a ``.pcr`` is positional.
    """
    from rietx.io.projects.fullprof import FullProfPcrError, read_fullprof_pcr

    _pcr, _phase, _magnetic_isy1, _magnetic_isy2 = _pcr_fixtures()
    path = _pcr(tmp_path, "fourier.pcr", _phase(jbt=5, isy=-1))
    with pytest.raises(FullProfPcrError) as excinfo:
        read_fullprof_pcr(path)
    message = str(excinfo.value)
    assert "Jbt = 5" in message
    assert "Fourier-component" in message
    assert "not** something this reader claims to know" in message


# ------------------------------------------- a moment printed short of its relation

_DIAGONAL_MOMENT = """data_diagonal
_cell_length_a 4.0
_cell_length_b 4.0
_cell_length_c 5.0
_cell_angle_alpha 90
_cell_angle_beta 90
_cell_angle_gamma 90
_parent_space_group.name_H-M_alt 'P 4/m m m'
_parent_space_group.child_transform_Pp_abc 'a,b,c;0,0,0'
loop_
_space_group_symop_magn_operation.id
_space_group_symop_magn_operation.xyz
1 x,y,z,+1
2 -x,-y,z,-1
3 -x,-y,-z,+1
4 x,y,-z,-1
5 y,x,-z,+1
6 -y,-x,-z,-1
7 -y,-x,z,+1
8 y,x,z,-1
loop_
_space_group_symop_magn_centering.id
_space_group_symop_magn_centering.xyz
1 x,y,z,+1
loop_
_atom_site_label
_atom_site_type_symbol
_atom_site_fract_x
_atom_site_fract_y
_atom_site_fract_z
_atom_site_occupancy
Mn1 Mn 0 0 0 1
loop_
_atom_site_moment.label
_atom_site_moment.crystalaxis_x
_atom_site_moment.crystalaxis_y
_atom_site_moment.crystalaxis_z
Mn1 {mx} {my} 0
"""


#: The ion of the diagonal and three-fold fixtures' one site, which a magCIF
#: cannot state and a bare ``Mn`` leaves open.
_MN2 = {"Mn1": "Mn2+"}


def test_a_moment_printed_short_of_its_symmetry_relation_is_put_on_it(tmp_path):
    """The two-fold along [1 1 0] (``y,x,-z,+1``) allows only m_x = m_y on the
    origin, and a file printing the components to different decimals (2.001,
    2.0) states a box that contains points of that line: it is read, on the
    line, and ``CIF_MAGNETIC_MOMENT_ON_ALLOWED`` names the move.  The expected
    moment is worked by hand: the box is ±5e-4 on x and ±0.05 on y, and the
    point of m_x = m_y nearest the printed one in those units is where
    |m − 2.001|/5e-4 = |m − 2.0|/0.05, m = 2.001 − 5e-4·0.001/0.0505."""
    path = tmp_path / "diagonal.mcif"
    path.write_text(_DIAGONAL_MOMENT.format(mx="2.001", my="2.0"),
                    encoding="utf-8")
    diagnostics: list = []
    moment = structure_from_cif(path, moment_ions=_MN2, diagnostics=diagnostics
                                ).phases[0].atoms[0].moment
    expected = 2.001 - 5e-4 * 0.001 / 0.0505
    assert moment.values() == pytest.approx((expected, expected, 0.0),
                                             abs=1e-12)
    (hit,) = [d for d in diagnostics
              if d.code == "CIF_MAGNETIC_MOMENT_ON_ALLOWED"]
    assert hit.value == pytest.approx(0.001 - 5e-4 * 0.001 / 0.0505, abs=1e-12)


def test_a_moment_off_its_relation_by_more_than_the_print_is_still_refused(tmp_path):
    """2.2 against 2.0, each ±0.05: no point of m_x = m_y is in the box, so
    the file and its group do disagree, and the phase's own check refuses it
    exactly as before."""
    path = tmp_path / "diagonal.mcif"
    path.write_text(_DIAGONAL_MOMENT.format(mx="2.2", my="2.0"),
                    encoding="utf-8")
    with pytest.raises(ValidationError, match="not compatible with"):
        structure_from_cif(path, moment_ions=_MN2)


def test_a_moment_already_on_its_relation_is_left_alone(tmp_path):
    path = tmp_path / "diagonal.mcif"
    path.write_text(_DIAGONAL_MOMENT.format(mx="2.0", my="2.0"),
                    encoding="utf-8")
    diagnostics: list = []
    moment = structure_from_cif(path, moment_ions=_MN2, diagnostics=diagnostics
                                ).phases[0].atoms[0].moment
    assert moment.values() == (2.0, 2.0, 0.0)
    assert not [d for d in diagnostics
                if d.code == "CIF_MAGNETIC_MOMENT_ON_ALLOWED"]


_THREEFOLD_MOMENT = _DIAGONAL_MOMENT.replace("P 4/m m m", "P 2 3").replace(
    """1 x,y,z,+1
2 -x,-y,z,-1
3 -x,-y,-z,+1
4 x,y,-z,-1
5 y,x,-z,+1
6 -y,-x,-z,-1
7 -y,-x,z,+1
8 y,x,z,-1
""", """1 x,y,z,+1
2 z,x,y,+1
3 y,z,x,+1
""").replace("Mn1 {mx} {my} 0", "Mn1 {mx} {my} {mz}").replace(
    "_cell_length_c 5.0", "_cell_length_c 4.0")


def test_a_component_printed_as_a_bare_zero_is_not_moved_by_its_half_width(tmp_path):
    """The three-fold along [1 1 1] allows only m_x = m_y = m_z.  ``0.5 0.5 0``
    prints z as a bare ``0``, whose box is ±0.5 μ_B, so the print alone admits
    (0.4545, 0.4545, 0.4545): a component the file states as zero moved 0.45
    μ_B.  The shift cap (``MOMENT_FORM_AGREEMENT_MU_B``) refuses it, while a
    genuinely rounded ``0.501 0.5 0.5`` (the same site) is still put on the
    line."""
    path = tmp_path / "threefold.mcif"
    path.write_text(_THREEFOLD_MOMENT.format(mx="0.5", my="0.5", mz="0"),
                    encoding="utf-8")
    with pytest.raises(ValidationError, match="not compatible with"):
        structure_from_cif(path, moment_ions=_MN2)
    path.write_text(_THREEFOLD_MOMENT.format(mx="0.501", my="0.5", mz="0.5"),
                    encoding="utf-8")
    moment = structure_from_cif(path, moment_ions=_MN2).phases[0].atoms[0].moment
    assert moment.values()[0] == pytest.approx(moment.values()[1], abs=1e-9)
    assert moment.values()[1] == pytest.approx(moment.values()[2], abs=1e-9)


def test_a_moment_component_the_symmetry_leaves_free_keeps_its_print():
    """On a site allowing m_y = 2·m_x with m_z free, only x and y have a
    relation to meet.  A Chebyshev fit alone is degenerate in z, and its
    solver moved m_z = 1.5 by the whole 0.02 μ_B cap for nothing (WP-2016);
    the second programme leaves it where the file printed it."""
    from rietx.crystallography.magcif import moment_within_print

    class _Printed:
        def values(self):
            return (2.045, 4.089, 1.5)

    row = {"crystalaxis_x": "2.045", "crystalaxis_y": "4.089", "crystalaxis_z": "1.5"}
    components, shift = moment_within_print(_Printed(), row, [[1, 2, 0], [0, 0, 1]])
    assert components == pytest.approx((2.0446666666666667, 4.0893333333333333, 1.5),
                                       abs=1e-12)
    assert components[2] == 1.5
    assert shift == pytest.approx(1 / 3000, abs=1e-12)
