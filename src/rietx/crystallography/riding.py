"""Riding hydrogens on a rigid body: which X–H length, for which radiation (WP-1810).

A hydrogen in a rigid body rides with it: its template point is fixed relative
to its parent atom, so it adds no parameter.  What has to be chosen is the
**length** of the parent–H vector, and the right one depends on what the data
measure:

* **X-ray** data see the hydrogen's electron density, which the bond pulls
  toward the parent, so the refined X–H is 0.1–0.15 Å shorter than the
  internuclear distance.  The convention is SHELXL's riding-model defaults
  (Sheldrick 2015, *Acta Cryst.* C71, 3–8, and the SHELXL ``AFIX``/``HFIX``
  documentation it describes): aromatic and sp² C–H 0.93 Å, tertiary C–H
  0.98, CH₂ 0.97, CH₃ 0.96, hydroxyl O–H 0.82, N–H 0.86 Å.  These are the
  room-temperature defaults a molecular template usually carries.
* **Neutron** data see the nucleus, so the length is the internuclear mean:
  Allen, Watson, Brammer, Orpen & Taylor, *International Tables for
  Crystallography* Vol. C (2006), § 9.5, Table 9.5.1.1 (pp. 801, 808), whose
  X–H rows are from neutron structures only (its Note 21) and uncorrected for
  libration: aromatic C–H 1.083, C=C–H 1.077, X₃C–H 1.099, X₂C–H₂ 1.092,
  C–CH₃ 1.059, alcohol O–H 0.967, acid O–H 1.015, X₂N–H 1.009 Å (the H—N(3)
  row, n = 95, Note 21).  The table's X₃N⁺–H row (1.033 Å, n = 87) is not
  typed: the X-ray column has no ammonium length to pair it with.  The
  pairing of ``NH`` is itself a choice: SHELXL's 0.86 Å is its planar N–H
  (``AFIX 43``), while X₂N–H does not restrict the nitrogen's hybridisation.
  It is a fair pair for a riding default, not a like-for-like row.
* **A joint X-ray + neutron fit takes the neutron lengths**: the hydrogen's
  scattering signal is in the neutron pattern (a design choice of this
  package), and the X-ray pattern barely constrains it.  So
  :func:`riding_radiation` answers ``"neutron"`` whenever any pattern is
  neutron.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

import numpy as np

#: X–H lengths (Å) by bond class and radiation; see the module docstring for
#: the source of each column.  ``None`` = no tabulated value: refused (no entry is ``None`` today).
RIDING_LENGTHS: dict[str, dict[str, float | None]] = {
    "xray": {"aromatic_CH": 0.93, "sp2_CH": 0.93, "CH": 0.98, "CH2": 0.97,
             "CH3": 0.96, "OH": 0.82, "acid_OH": 0.82, "NH": 0.86},
    "neutron": {"aromatic_CH": 1.083, "sp2_CH": 1.077, "CH": 1.099, "CH2": 1.092,
                "CH3": 1.059, "OH": 0.967, "acid_OH": 1.015, "NH": 1.009},
}


#: Å: an H closer than this to its parent gives no parent→H direction
RIDING_MIN_SEPARATION = 1e-6


def riding_radiation(instruments) -> str:
    """``"neutron"`` if any pattern is a neutron one, else ``"xray"``.

    One instrument or several (a joint fit).  A joint X-ray + neutron fit
    takes the neutron lengths, where the hydrogen signal is.
    """
    if not isinstance(instruments, Iterable) or hasattr(instruments, "source"):
        instruments = [instruments]
    from ..schemas.instrument import NEUTRON_SOURCE_KINDS

    kinds = {getattr(ins.source, "kind", "xray_cw") for ins in instruments}
    return "neutron" if kinds & NEUTRON_SOURCE_KINDS else "xray"


def riding_length(bond_class: str, radiation: str) -> float:
    """The X–H length (Å) for ``bond_class`` under ``radiation``."""
    try:
        value = RIDING_LENGTHS[radiation][bond_class]
    except KeyError:
        raise ValueError(
            f"no riding-H length for class {bond_class!r} under {radiation!r}; "
            f"classes: {sorted(RIDING_LENGTHS['xray'])}, radiations: "
            f"{sorted(RIDING_LENGTHS)}") from None
    if value is None:
        raise ValueError(
            f"{bond_class!r} has no tabulated {radiation} length in the source "
            "this table is typed from; give the length explicitly")
    return float(value)


def _nearest_parent(pts, heavy, i) -> int:
    """The index in ``heavy`` of the non-riding atom nearest to atom ``i``: the
    one rule both :func:`riding_parents` and :func:`set_riding_lengths` find a
    parent by."""
    d = np.linalg.norm(pts[heavy] - pts[i], axis=1)
    return heavy[int(np.argmin(d))]


def riding_parents(body) -> dict[str, str]:
    """Each riding H of ``body`` and its parent atom, by label.

    The parent is the nearest template atom that is not itself riding, the
    rule :func:`set_riding_lengths` places the H by.  A body whose atoms all
    ride has no parent for them and is refused.  On a Z-matrix body (WP-1814)
    the parent is the H line's ``b``, the atom it is placed from, which the
    schema requires to be a non-riding atom.
    """
    if getattr(body, "zmatrix", None):
        line = {z.atom: z for z in body.zmatrix if z.atom is not None}
        return {h: body.zmatrix[line[h].b].atom for h in body.riding}
    labels = list(body.atoms)
    pts = np.asarray(body.template, dtype=np.float64)
    heavy = [i for i, lab in enumerate(labels) if lab not in body.riding]
    if body.riding and not heavy:
        raise ValueError(f"rigid body {body.name!r} has no parent atom for its H")
    out = {}
    for h in body.riding:
        out[h] = labels[_nearest_parent(pts, heavy, labels.index(h))]
    return out


def _moved_by(zmatrix, h: int) -> list[tuple[int, str]]:
    """The lines a change of line ``h``'s length ``r`` moves, as ``(line, role)``.

    A length moves the atom of line ``h`` along the ray from its ``b``, P, so
    a line placed from it moves unless the change leaves its frame alone
    (the placement of ``fragments.zmatrix_points``).  As ``b`` it always moves (its own length is measured
    from that atom).  As ``c`` it moves unless the line's ``b`` is P, since
    the angle is read from the unit vector b→c and that vector keeps its
    direction.  As ``d`` it moves unless P is the line's ``b`` or ``c``,
    since the half-plane through b, c and d then holds the whole ray.  A line
    a moved line places moves with it, and is found by testing that line.
    """
    p = zmatrix[h].b
    out = []
    for k, z in enumerate(zmatrix):
        if z.b == h:
            out.append((k, "b"))
        elif z.c == h and z.b != p:
            out.append((k, "c"))
        elif z.d == h and p not in (z.b, z.c):
            out.append((k, "d"))
    return out


def set_riding_lengths(body, classes: Mapping[str, str], radiation: str):
    """A copy of ``body`` with each riding H at its class's length from its parent.

    ``classes`` maps an H label to its bond class (``"CH3"``, ``"OH"``, …).
    The parent is the nearest template atom that is neither in ``classes`` nor
    already in ``body.riding`` (the template carries no species, so a label is
    what marks an H), and the H moves along the parent→H direction only, so
    every angle about the parent is kept.  An H label that is not a body atom,
    and an H that sits on its parent (no direction to keep), are refused by
    name.  The H labels are recorded in ``RigidBody.riding``, which is what the
    CIF writer flags ``R``/``calc``; the copy is validated, as a constructed
    body is.

    On a Z-matrix body (WP-1814) the parent is the H line's ``b`` and the
    length is that line's ``r``, held: the line's angle and dihedral keep the
    direction, and the template is rewritten from the Z-matrix.  An H another
    line is placed from in a way that a new length would move (``_moved_by``)
    is refused before any line is rewritten, naming the H and each line, since
    a riding length that moves another line's point (an atom or a dummy) is
    not a riding H.
    """
    from ..schemas.structure import RigidBody, ZLine, zmatrix_template

    if getattr(body, "zmatrix", None):
        unknown = sorted(set(classes) - set(body.atoms))
        if unknown:
            raise ValueError(f"rigid body {body.name!r} has no atoms {unknown}")
        doc = body.model_dump()
        index = {z["atom"]: k for k, z in enumerate(doc["zmatrix"]) if z["atom"] is not None}
        length = {h: riding_length(cls, radiation) for h, cls in classes.items()}
        # the first line has no length to set, and is refused below; an H
        # already at its length moves nothing
        moved = [(h, refs) for h in classes
                 if (z := body.zmatrix[index[h]]).b is not None
                 and z.r.value != length[h]
                 and (refs := _moved_by(body.zmatrix, index[h]))]
        if moved:
            def line(k):
                lab = body.zmatrix[k].atom
                return f"line {k} ({lab})" if lab is not None else f"line {k} (a dummy)"
            raise ValueError(
                f"rigid body {body.name!r}: "
                + "; ".join(f"{h!r} is the {', '.join(f'{role} of {line(k)}' for k, role in refs)}"
                            for h, refs in moved)
                + ", so a riding length on it would move that point too.  Place each "
                "such line from heavy atoms (its b, c and d), then set the riding lengths")
        for h in classes:
            line = doc["zmatrix"][index[h]]
            if line["b"] is None:
                raise ValueError(f"rigid body {body.name!r}: {h!r} is the Z-matrix's "
                                 "first atom and has no parent to ride on")
            line["r"] = {**line["r"], "value": length[h], "vary": False}
        lines = [ZLine.model_validate(z) for z in doc["zmatrix"]]
        doc["template"] = zmatrix_template(lines, body.zmatrix_origin)
        doc["riding"] = sorted(set(body.riding) | set(classes), key=list(body.atoms).index)
        return RigidBody.model_validate(doc)

    labels = list(body.atoms)
    unknown = sorted(set(classes) - set(labels))
    if unknown:
        raise ValueError(f"rigid body {body.name!r} has no atoms {unknown}")
    pts = np.asarray(body.template, dtype=np.float64).copy()
    heavy = [i for i, lab in enumerate(labels)
             if lab not in classes and lab not in body.riding]
    if not heavy:
        raise ValueError(f"rigid body {body.name!r} has no parent atom for its H")
    for h, cls in classes.items():
        length = riding_length(cls, radiation)
        i = labels.index(h)
        parent = _nearest_parent(pts, heavy, i)
        v = pts[i] - pts[parent]
        norm = float(np.linalg.norm(v))
        if not norm > RIDING_MIN_SEPARATION:
            raise ValueError(
                f"rigid body {body.name!r}: {h!r} sits on its parent "
                f"{labels[parent]!r} ({norm:.3g} Å apart), so it has no "
                "direction to ride along")
        pts[i] = pts[parent] + v / norm * length
    riding = sorted(set(body.riding) | set(classes), key=labels.index)
    return RigidBody.model_validate({
        **body.model_dump(),
        "template": [tuple(float(c) for c in p) for p in pts], "riding": riding})
