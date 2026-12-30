"""A CIF symmetry code, ``n_klm``: the one place that writes it and reads it back.

``n`` counts from 1 in the operations the space group lists, and k, l, m are
the whole cells added along a, b and c, each plus 5 (cif_core's
``_geom_bond.site_symmetry_1``, IUCr core dictionary).  ``"."`` is the atom as
it is stored.  The geometry table prints these codes, and a
:class:`~rietx.schemas.results.GeometryRequest` and a restraint take them
(WP-2435).

A document from release 1.15 or before held an image as a number and a shift.
Where they have no single code, its reader keeps a **held** text instead,
which no input accepts (:func:`fault` says why): two codes joined by ``|``
where the number has two readings, ``?_k,l,m`` for a shift with no operation,
and ``n_k,l,m`` for a shift no code can write, both in whole cells.

Private, and importing nothing from the package, so ``schemas`` can use it.
"""

from __future__ import annotations

from collections.abc import Sequence

#: A CIF symmetry code ``n_klm`` encodes each lattice translation as one digit
#: offset by 5, so it can express shifts in −4…+4 only.  An image needing more
#: (reachable only when a stored fractional coordinate sits several cells out)
#: carries ``None`` here and ``?`` in the exported loop; the distance and its
#: esd are unaffected.  A builder of restraints raises on one, and a stored
#: restraint that holds one is named when its history opens.
SYMMETRY_CODE_MAX_SHIFT = 4

#: The atom as it is stored.
AS_STORED = "."

#: What separates the two codes of a stored number that has two readings.
_OR = "|"


def write(op: int, shift: Sequence[float]) -> str | None:
    """The code of operation ``op``, counted from 0, plus ``shift`` whole cells.

    ``None`` where a shift needs more than one digit.
    """
    n = [int(round(float(v))) for v in shift]
    if any(abs(v) > SYMMETRY_CODE_MAX_SHIFT for v in n):
        return None
    return f"{op + 1}_{5 + n[0]}{5 + n[1]}{5 + n[2]}"


def write_held(op: int | None, shift: Sequence[int]) -> str:
    """:func:`write`, or the held text where the image has no code."""
    if op is None:
        return "?_" + ",".join(str(int(v)) for v in shift)
    return write(op, shift) or f"{op + 1}_" + ",".join(str(int(v)) for v in shift)


def either(codes: Sequence[str]) -> str:
    """The held text of a stored number that could mean any of ``codes``, some
    of which may be held texts themselves."""
    return _OR.join(dict.fromkeys(c for code in codes for c in readings(code)))


def readings(code: str) -> list[str]:
    """The codes a held text joins, or the code alone."""
    return code.split(_OR)


def two_readings(code: str) -> bool:
    """Whether a held text joins the codes a stored number could mean."""
    return _OR in code


def no_operation(code: str) -> bool:
    """Whether a held text is a shift with no operation, which no fit read."""
    return code.startswith("?_")


def held_images(code: str) -> list[tuple[int, tuple[int, int, int]]]:
    """``(operation counted from 0, shift)`` of each image a held text names:
    one, or both of a number with two readings."""
    out = []
    for one in readings(code):
        n, _, klm = one.partition("_")
        a, b, c = (map(int, klm.split(",")) if "," in klm else (int(d) - 5 for d in klm))
        out.append((int(n) - 1, (a, b, c)))
    return out


def fault(code: str) -> str | None:
    """Why ``code`` is no symmetry code, or ``None`` where it is one."""
    if code == AS_STORED:
        return None
    if two_readings(code):
        said = " or ".join(repr(c) for c in readings(code))
        return (f"a stored number could mean {said}, since its atom sits on a special "
                "position and may have been moved there after the number was written; "
                "set the one whose distance is meant")
    if no_operation(code):
        return (f"a stored shift of ({code[2:]}) cells names no operation, and was "
                "ignored for the nearest image; set the code of the image meant, or "
                "None for the nearest")
    n, _, klm = code.partition("_")
    # ascii, since str.isdigit takes a superscript and int() does not
    if n.isdigit() and n.isascii() and klm.count(",") == 2:
        return (f"a stored shift of ({klm}) cells has no code, which holds one digit an "
                f"axis; add whole cells to the atom's coordinates to bring it within "
                f"{SYMMETRY_CODE_MAX_SHIFT}, and set the new code in the same edit")
    if not (code.isascii() and n.isdigit() and len(klm) == 3 and klm.isdigit()):
        return (f"symmetry code {code!r} is not of the CIF form 'n_klm' (operation n, "
                "lattice shift k-5, l-5, m-5)")
    return None


def read(code: str, n_ops: int) -> tuple[int, tuple[int, int, int]] | None:
    """``(operation counted from 0, shift)`` of ``code``, ``None`` for ``"."``.

    Raises where it is no code, or names an operation past the ``n_ops`` the
    group lists.  A digit 0 is read as the −5 it states, as the geometry
    request always did, though :func:`write` stops at −4.
    """
    said = fault(code)
    if said is not None:
        raise ValueError(said)
    if code == AS_STORED:
        return None
    n, _, klm = code.partition("_")
    if not 1 <= int(n) <= n_ops:
        raise ValueError(f"symmetry code {code!r} names operation {int(n)}, "
                         f"but the space group lists {n_ops}")
    return int(n) - 1, (int(klm[0]) - 5, int(klm[1]) - 5, int(klm[2]) - 5)
