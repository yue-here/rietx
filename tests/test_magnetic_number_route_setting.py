"""A magnetic group typed as a number: what its stored setting says.

``MagneticSymmetry.setting`` is magCIF's
``_space_group_magn.transform_BNS_Pp_abc``, the (P,p) from the setting the
operators are in to the BNS reference setting, and the writer puts it in the
file.  A number resolves through spglib's database, so the stored value is
right only where the database's default setting *is* the reference setting.

**The reference value is a published table, not the database.**  The rows
below are quoted from Campbell, Stokes, Perez-Mato & Rodríguez-Carvajal
(2022), "Introducing a unified magnetic space-group symbol", *Acta Cryst.*
A**78**, 99-106, supporting information Table S3 (columns ``MSG_BNS_num``,
``MSG_UNI_symb`` and ``MSG_generators``), character for character.  Each
row's generators are closed into a group here, by a parser and a product
written in this file, and compared with the operator strings the number
route stores.  Nothing on the expected side reads spglib, which is the
library the code under test reads: a test that asks the database on both
sides passes whatever setting it serves.

Run over all 1651 rows of that table (not repeated here; 38 rows are), the
database's default setting equals the published generators for 1424 groups
and differs for 227, in two classes:

* **218** groups built on one of the 24 space groups that have two origin
  choices.  The database serves origin choice 1; the table has choice 2.
* **9** orthorhombic groups (BNS 16.3, 27.80, 32.137, 34.158, 35.167,
  37.182, 42.221, 43.226, 44.231) whose database operators are the table's
  generators with two axes exchanged.

The structure-symmetry check cannot tell either class from the reference
setting, because both settings are symmetries of a structure written in
them.  Only the comparison with the published generators can fail.
"""

from __future__ import annotations

import re
from fractions import Fraction

import pytest

import rietx as rx
from rietx.crystallography.cif import structure_to_cif
from rietx.schemas.structure import Atom, Cell, MagneticSymmetry, Phase

IDENTITY_TRANSFORM = "a,b,c;0,0,0"

# Campbell et al. (2022) SI Table S3: BNS number -> (UNI symbol, generators).
#: Five of the 1424 groups whose database setting is the published one: a
#: monoclinic and a rhombohedral type-IV group, an orthorhombic and a
#: tetragonal type-III group, and 27.81, the next row after one of the nine.
CONTROLS = {
    "15.90": ("C2/c.1'_c[C2/m]",
              "(x+1/2,y+1/2,z);(-x,y,-z+1/2);(x,-y,z+1/2);(x,y,z+1/2)'"),
    "27.81": ("Pc'c'2", "(-x,y,z+1/2)';(x,-y,z+1/2)';(-x,-y,z)"),
    "62.448": ("Pn'ma'", "(-x+1/2,y+1/2,z+1/2)';(x,-y+1/2,z);(x+1/2,y,-z+1/2)'"),
    "136.499": ("P4_2'/mnm'",
                "(-y+1/2,x+1/2,z+1/2)';(x,y,-z);(-x+1/2,y+1/2,z+1/2);(y,x,z)'"),
    "167.108": ("R-3c.1'_c[R-3m]",
                "(x+2/3,y+1/3,z+1/3);(y,-x+y,-z);(x,x-y,z+1/2);(x,y,z+1/2)'"),
}

#: One group from each of the 24 space groups with two origin choices, of all
#: four types.  The published generators are in origin choice 2.
TWO_ORIGIN = {
    "48.259": ("Pn'nn", "(-x,y+1/2,z+1/2)';(x+1/2,-y,z+1/2);(x+1/2,y+1/2,-z)"),
    "50.284": ("Pban.1'_a[Pbmb]",
               "(-x,y+1/2,z);(x+1/2,-y,z);(x+1/2,y+1/2,-z);(x+1/2,y,z)'"),
    "59.405": ("Pmmn.1", "(-x+1/2,y,z);(x,-y+1/2,z);(x+1/2,y+1/2,-z)"),
    "68.512": ("Ccca.1'",
               "(x+1/2,y+1/2,z);(-x+1/2,y,z+1/2);(x+1/2,-y+1/2,z+1/2);"
               "(x+1/2,y,-z);(x,y,z)'"),
    "70.529": ("Fd'dd",
               "(x+1/2,y+1/2,z);(x+1/2,y,z+1/2);(-x,y+1/4,z+1/4)';"
               "(x+1/4,-y,z+1/4);(x+1/4,y+1/4,-z)"),
    "85.64": ("P4/n.1'_c[P4/n]", "(-y+1/2,x,z);(x+1/2,y+1/2,-z);(x,y,z+1/2)'"),
    "86.67": ("P4_2/n.1", "(-y,x+1/2,z+1/2);(x+1/2,y+1/2,-z)"),
    "88.82": ("I4_1/a.1'",
              "(x+1/2,y+1/2,z+1/2);(-y+3/4,x+1/4,z+1/4);(x,y+1/2,-z);(x,y,z)'"),
    "125.365": ("P4/n'bm",
                "(-y+1/2,x,z);(x+1/2,y+1/2,-z)';(-x,y+1/2,z);(y+1/2,x+1/2,z)"),
    "126.384": ("P4/nnc.1'_c[P4/nbm]",
                "(-y+1/2,x,z);(x+1/2,y+1/2,-z);(-x,y+1/2,z+1/2);"
                "(y+1/2,x+1/2,z+1/2);(x,y,z+1/2)'"),
    "129.411": ("P4/nmm.1", "(-y+1/2,x,z);(x+1/2,y+1/2,-z);(-x+1/2,y,z);(y,x,z)"),
    "130.424": ("P4/ncc.1'",
                "(-y+1/2,x,z);(x+1/2,y+1/2,-z);(-x+1/2,y,z+1/2);(y,x,z+1/2);"
                "(x,y,z)'"),
    "133.461": ("P4_2/n'bc",
                "(-y+1/2,x,z+1/2);(x+1/2,y+1/2,-z)';(-x,y+1/2,z);"
                "(y+1/2,x+1/2,z+1/2)"),
    "134.480": ("P4_2/nnm.1'_c[P4/nbm]",
                "(-y+1/2,x,z+1/2);(x+1/2,y+1/2,-z);(-x,y+1/2,z+1/2);"
                "(y+1/2,x+1/2,z);(x,y,z+1/2)'"),
    "137.507": ("P4_2/nmc.1",
                "(-y+1/2,x,z+1/2);(x+1/2,y+1/2,-z);(-x+1/2,y,z);(y,x,z+1/2)"),
    "138.520": ("P4_2/ncm.1'",
                "(-y+1/2,x,z+1/2);(x+1/2,y+1/2,-z);(-x+1/2,y,z+1/2);(y,x,z);"
                "(x,y,z)'"),
    "141.553": ("I4_1/a'md",
                "(x+1/2,y+1/2,z+1/2);(-y+1/4,x+3/4,z+1/4);(x,y+1/2,-z)';"
                "(-x,y,z);(y+3/4,x+3/4,z+1/4)"),
    "142.570": ("I4_1/acd.1'_c[rP4_2/nnm]",
                "(x+1/2,y+1/2,z+1/2);(-y+1/4,x+3/4,z+1/4);(x,y+1/2,-z);"
                "(-x,y,z+1/2);(y+1/4,x+1/4,z+1/4);(x,y,z+1/2)'"),
    "201.18": ("Pn-3.1", "(x+1/2,y+1/2,-z);(-z,-x,-y)"),
    "203.27": ("Fd-3.1'", "(x+1/2,y+1/2,z);(x+1/4,y+1/4,-z);(-z,-x,-y);(x,y,z)'"),
    "222.100": ("Pn'-3'n", "(x+1/2,y+1/2,-z)';(-z,-x,-y)';(y+1/2,x+1/2,z+1/2)"),
    "224.115": ("Pn-3m.1'_I[Im-3m]",
                "(x+1/2,y+1/2,-z);(-z,-x,-y);(y,x,z);(x+1/2,y+1/2,z+1/2)'"),
    "227.131": ("Fd-3m'", "(x+1/2,y+1/2,z);(x+1/4,y+1/4,-z);(-z,-x,-y);(y,x,z)'"),
    "228.135": ("Fd-3c.1'",
                "(x+1/2,y+1/2,z);(x+1/4,y+1/4,-z);(-z,-x,-y);"
                "(y+1/2,x+1/2,z+1/2);(x,y,z)'"),
}

#: The nine, each with the pair of axes whose exchange carries the database's
#: operators onto the published generators (measured, not published).
AXES_EXCHANGED = {
    "16.3": ("P2'2'2", "(x,-y,-z)';(-x,y,-z)';(-x,-y,z)", (1, 2)),
    "27.80": ("Pc'c2'", "(-x,y,z+1/2)';(x,-y,z+1/2);(-x,-y,z)'", (0, 1)),
    "32.137": ("Pb'a2'", "(-x+1/2,y+1/2,z)';(x+1/2,-y+1/2,z);(-x,-y,z)'", (0, 1)),
    "34.158": ("Pn'n2'",
               "(-x+1/2,y+1/2,z+1/2)';(x+1/2,-y+1/2,z+1/2);(-x,-y,z)'", (0, 1)),
    "35.167": ("Cm'm2'", "(x+1/2,y+1/2,z);(-x,y,z)';(x,-y,z);(-x,-y,z)'", (0, 1)),
    "37.182": ("Cc'c2'",
               "(x+1/2,y+1/2,z);(-x,y,z+1/2)';(x,-y,z+1/2);(-x,-y,z)'", (0, 1)),
    "42.221": ("Fm'm2'",
               "(x+1/2,y+1/2,z);(x+1/2,y,z+1/2);(-x,y,z)';(x,-y,z);(-x,-y,z)'",
               (0, 1)),
    "43.226": ("Fd'd2'",
               "(x+1/2,y+1/2,z);(x+1/2,y,z+1/2);(-x+1/4,y+1/4,z+1/4)';"
               "(x+1/4,-y+1/4,z+1/4);(-x,-y,z)'", (0, 1)),
    "44.231": ("Im'm2'",
               "(x+1/2,y+1/2,z+1/2);(-x,y,z)';(x,-y,z);(-x,-y,z)'", (0, 1)),
}

NOT_THE_REFERENCE_SETTING = {
    **TWO_ORIGIN, **{k: v[:2] for k, v in AXES_EXCHANGED.items()}}

_ONE = ((1, 0, 0), (0, 1, 0), (0, 0, 1))


# ---------------------------------------------------------------------------
# a parser and a group product of this file's own
# ---------------------------------------------------------------------------
def _operation(xyz: str, time_reversal: int):
    """(rotation, translation mod 1, time-reversal sign) of one xyz triplet."""
    rotation = [[0, 0, 0] for _ in range(3)]
    shift = [Fraction(0)] * 3
    parts = xyz.split(",")
    assert len(parts) == 3, xyz
    for row, part in enumerate(parts):
        for sign, token in re.findall(r"([+-]?)(\d+/\d+|\d+|[xyz])", part):
            s = -1 if sign == "-" else 1
            if token in "xyz":
                rotation[row]["xyz".index(token)] = s
            else:
                shift[row] += s * Fraction(token)
    return (tuple(map(tuple, rotation)), tuple(v % 1 for v in shift),
            time_reversal)


def _published(generators: str):
    """A Table S3 generator list, ``(…);(…)'``: a prime is time reversal."""
    out = []
    for item in generators.split(";"):
        primed = item.endswith("'")
        out.append(_operation(item.rstrip("'").strip("()"), -1 if primed else 1))
    return out


def _stored(symmetry: MagneticSymmetry):
    """The magCIF strings a ``MagneticSymmetry`` stores, ``x,y,z,+1``."""
    out = []
    for text in [*symmetry.operations, *symmetry.centerings]:
        xyz, sign = text.rsplit(",", 1)
        out.append(_operation(xyz, int(sign)))
    return out


def _product(a, b):
    (ra, ta, ea), (rb, tb, eb) = a, b
    rotation = tuple(tuple(sum(ra[i][k] * rb[k][j] for k in range(3))
                           for j in range(3)) for i in range(3))
    shift = tuple((sum(ra[i][k] * tb[k] for k in range(3)) + ta[i]) % 1
                  for i in range(3))
    return rotation, shift, ea * eb


def _closure(generators) -> frozenset:
    """The group the generators span, modulo lattice translations."""
    identity = (_ONE, (Fraction(0),) * 3, 1)
    group, frontier = {identity}, [identity]
    while frontier:
        fresh = []
        for g in frontier:
            for h in generators:
                product = _product(g, h)
                if product not in group:
                    group.add(product)
                    fresh.append(product)
        frontier = fresh
        assert len(group) <= 192 * 2 * 4, "the generators do not close"
    return frozenset(group)


def _axes_exchanged(group, i: int, j: int) -> frozenset:
    """The same group with basis vectors ``i`` and ``j`` exchanged."""
    order = list(range(3))
    order[i], order[j] = j, i
    return frozenset(
        (tuple(tuple(r[order[a]][order[b]] for b in range(3)) for a in range(3)),
         tuple(t[order[a]] for a in range(3)), e) for r, t, e in group)


def _determinant(r) -> int:
    return (r[0][0] * (r[1][1] * r[2][2] - r[1][2] * r[2][1])
            - r[0][1] * (r[1][0] * r[2][2] - r[1][2] * r[2][0])
            + r[0][2] * (r[1][0] * r[2][1] - r[1][1] * r[2][0]))


def _moment_images(group, moment) -> set:
    """Images of an axial vector under every operation but the identity:
    m' = ε·det(R)·R·m (Campbell et al. 2022, § 2.2).  Orthorhombic groups
    only: the integer rotation is then the crystal-axis action."""
    out = set()
    for r, t, e in group:
        if r == _ONE and e == 1:
            continue
        sign = e * _determinant(r)
        out.add(tuple(round(sign * sum(r[i][k] * moment[k] for k in range(3)), 9)
                      for i in range(3)))
    return out


def _phase(bns: str) -> Phase:
    """A phase whose magnetic group is typed as a BNS number.  One atom at a
    general position and no moment: the writer needs a phase, not a physical
    structure, and the cell is one every group here admits."""
    def p(v):
        return rx.Parameter(value=v)

    hexagonal = bns.startswith("167.")
    cell = Cell(a=p(5.0), b=p(5.0), c=p(5.0), alpha=p(90.0), beta=p(90.0),
                gamma=p(120.0 if hexagonal else 90.0))
    return Phase(name=f"BNS {bns}", space_group="P 1", cell=cell,
                 atoms=[Atom(label="X1", species="Fe", x=p(0.11), y=p(0.23),
                             z=p(0.37), biso=p(0.3))],
                 magnetic_symmetry=bns)


def _written_transform(tmp_path, phase: Phase) -> list[str]:
    path = tmp_path / "phase.mcif"
    structure_to_cif(rx.Structure(phases=[phase]), str(path))
    text = path.read_text(encoding="utf-8")
    assert "_space_group_symop_magn_operation.xyz" in text  # a magCIF was written
    return [line.split(None, 1)[1].strip().strip("'\"")
            for line in text.splitlines()
            if line.startswith("_space_group_magn.transform_BNS_Pp_abc")]


# ---------------------------------------------------------------------------
# the table as quoted
# ---------------------------------------------------------------------------
def test_the_quoted_rows_are_the_38_the_docstring_names():
    assert len(CONTROLS) == 5
    assert len(TWO_ORIGIN) == 24
    assert len({bns.split(".")[0] for bns in TWO_ORIGIN}) == 24  # one a family
    assert len(AXES_EXCHANGED) == 9
    assert len({**CONTROLS, **NOT_THE_REFERENCE_SETTING}) == 38


def test_the_parser_reads_a_prime_as_time_reversal_and_closes_a_group():
    """The helpers' own arm: Pn'ma' (BNS 62.448) has eight operations, four of
    them primed, and the identity is not one of the primed four."""
    group = _closure(_published(CONTROLS["62.448"][1]))
    assert len(group) == 8
    assert sum(1 for _, _, e in group if e == -1) == 4
    assert (_ONE, (Fraction(0),) * 3, 1) in group
    assert (_ONE, (Fraction(0),) * 3, -1) not in group


# ---------------------------------------------------------------------------
# what the number route stores
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("bns", sorted(CONTROLS))
def test_a_group_in_the_reference_setting_stores_the_identity(bns, tmp_path):
    """Where the database's setting is the published one, the identity
    transform is a true statement, and it is stored and written."""
    symmetry = MagneticSymmetry.model_validate(bns)
    assert _closure(_stored(symmetry)) == _closure(_published(CONTROLS[bns][1]))
    assert symmetry.setting == IDENTITY_TRANSFORM
    assert _written_transform(tmp_path, _phase(bns)) == [IDENTITY_TRANSFORM]


@pytest.mark.parametrize("bns", sorted(NOT_THE_REFERENCE_SETTING))
def test_a_group_in_another_setting_states_no_identity_transform(bns, tmp_path):
    """The 33: the stored operators are not the published generators' group,
    so the identity is not their transform to the reference setting.  No
    transform was computed, so none is stored and none is written.

    The first assertion is the classification's own guard: if a later
    database serves one of these in the published setting, this fails and the
    class it was filed under is stale."""
    symmetry = MagneticSymmetry.model_validate(bns)
    published = _closure(_published(NOT_THE_REFERENCE_SETTING[bns][1]))
    assert _closure(_stored(symmetry)) != published
    assert symmetry.setting != IDENTITY_TRANSFORM
    assert symmetry.setting is None
    assert _written_transform(tmp_path, _phase(bns)) == []


@pytest.mark.parametrize("bns", sorted(AXES_EXCHANGED))
def test_the_nine_are_the_published_generators_with_two_axes_exchanged(bns):
    """What the number returns today for the nine, pinned so that a change of
    setting cannot land without changing this test."""
    _, generators, (i, j) = AXES_EXCHANGED[bns]
    stored = _closure(_stored(MagneticSymmetry.model_validate(bns)))
    published = _closure(_published(generators))
    assert len(stored) == len(published)
    assert _axes_exchanged(stored, i, j) == published
    others = [pair for pair in ((0, 1), (0, 2), (1, 2)) if pair != (i, j)]
    assert all(_axes_exchanged(stored, *pair) != published for pair in others)


def test_a_typed_moment_is_a_different_structure_in_the_two_settings_of_27_80():
    """Why the nine matter: a moment typed on the crystal axes has different
    images under the database's operators and under the published generators
    of Pc'c2' (BNS 27.80).  Both operator sets are symmetries of a P c c 2
    structure, so the structure-symmetry check passes either."""
    moment = (1.0, 0.3, 0.2)
    stored = _closure(_stored(MagneticSymmetry.model_validate("27.80")))
    published = _closure(_published(AXES_EXCHANGED["27.80"][1]))
    assert _moment_images(stored, moment) == {
        (1.0, -0.3, -0.2), (1.0, -0.3, 0.2), (1.0, 0.3, -0.2)}
    assert _moment_images(published, moment) == {
        (-1.0, 0.3, -0.2), (-1.0, 0.3, 0.2), (1.0, 0.3, -0.2)}


def test_the_classes_count_218_and_9_over_the_1651_groups():
    """The rule that decides the stored value, counted over every group: 218
    on a two-origin space group, the nine by number, 1424 at the identity.
    The three counts are those of the comparison with Table S3 of Campbell et
    al. (2022) over all 1651 rows."""
    from rietx.crystallography.magnetic.operators import (
        N_MAGNETIC_SPACE_GROUPS,
        _transform_to_reference_setting,
        magnetic_group,
    )

    unknown = [uni for uni in range(1, N_MAGNETIC_SPACE_GROUPS + 1)
               if _transform_to_reference_setting(uni) is None]
    assert len(unknown) == 218 + 9
    nine = {magnetic_group(uni).bns_number for uni in unknown} & set(AXES_EXCHANGED)
    assert nine == set(AXES_EXCHANGED)
    families = {magnetic_group(uni).bns_number.split(".")[0] for uni in unknown
                if magnetic_group(uni).bns_number not in AXES_EXCHANGED}
    assert families == {bns.split(".")[0] for bns in TWO_ORIGIN}
    assert all(_transform_to_reference_setting(uni) == IDENTITY_TRANSFORM
               for uni in range(1, N_MAGNETIC_SPACE_GROUPS + 1)
               if uni not in unknown)
