"""A site orbit and a reflection list cost what the group needs (WP-2349).

Two builds paid for the group's whole operation list where its distinct
rotations suffice.  ``generate_reflections`` imaged every hkl through all
operations of the group and again through their negatives, 384 rotations for
an F-centred cubic group whose Laue group has 48.  ``site_orbit`` compared
each operation's image with every image kept so far in Python, O(|G|·m) numpy
calls per atom.  Each fix changes no number, so each row here is a guard of
WP-2347's form (§ The guard, site by site) or an equality sweep against the
build it replaced.

``symmetry.py`` holds process-wide ``lru_cache``s; every row clears them, so
its answer does not depend on which test ran first.
"""

from __future__ import annotations

import gemmi
import numpy as np

from rietx.crystallography import symmetry
from rietx.crystallography.symmetry import generate_reflections


def _clear_symmetry_caches() -> None:
    for name in dir(symmetry):
        clear = getattr(getattr(symmetry, name), "cache_clear", None)
        if clear is not None:
            clear()


def _distinct_laue_rotations(symbol: str) -> set[tuple[int, ...]]:
    """The distinct members of Rᵀ ∪ −Rᵀ, read off gemmi without the module."""
    out: set[tuple[int, ...]] = set()
    for op in gemmi.SpaceGroup(symbol).operations():
        rot_t = (np.array(op.rot, dtype=np.int64) // gemmi.Op.DEN).T
        out.add(tuple(rot_t.ravel()))
        out.add(tuple((-rot_t).ravel()))
    return out


def test_a_reflection_list_images_each_hkl_by_the_distinct_laue_rotations(
        monkeypatch) -> None:
    """A count: the rotations ``generate_reflections`` images hkl through.

    Fm-3m has 192 operations, four centring copies of 48 rotations, and its
    Laue group m-3m already holds −1, so Rᵀ ∪ −Rᵀ has 48 members.  Every
    operation twice is 384.  The orbit and its size are a function of the
    set, never of how often a member repeats.
    """
    _clear_symmetry_caches()
    seen: list[int] = []
    lift = symmetry._laue_rotations

    def counted(sg):
        out = lift(sg)
        seen.append(len(out))
        return out

    monkeypatch.setattr(symmetry, "_laue_rotations", counted)
    refl = generate_reflections("F m -3 m", (10.0, 10.0, 10.0, 90.0, 90.0, 90.0),
                                1.5406, 90.0)
    assert len(refl) > 0
    distinct = len(_distinct_laue_rotations("F m -3 m"))
    assert distinct == 48
    assert seen and max(seen) <= distinct, (
        f"generate_reflections imaged hkl through {seen} rotations; the "
        f"distinct members of Rᵀ ∪ −Rᵀ number {distinct}")
