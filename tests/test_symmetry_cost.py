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
import pytest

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


def _every_operation_twice(sg) -> np.ndarray:
    """The rotations before WP-2349: every operation's Rᵀ, then its negative."""
    rot_t = np.rint(np.transpose(symmetry.rotation_matrices(sg),
                                 (0, 2, 1))).astype(np.int64)
    return np.concatenate([rot_t, -rot_t], axis=0)


#: a cell each setting allows: its free parameters at these values, the tied
#: edges and the fixed angles filled in by the setting itself
_FREE_VALUES = {"a": 5.1, "b": 6.3, "c": 7.4, "alpha": 82.0, "beta": 97.0,
                "gamma": 104.0}


def _settings(sample: bool) -> list[gemmi.SpaceGroup]:
    from tests.space_group_sample import TRAP_SAMPLE

    out = [sg for sg in gemmi.spacegroup_table()
           if not sample or sg.number in TRAP_SAMPLE]
    assert len(out) == (74 if sample else 564)
    return out


@pytest.mark.parametrize("sample", [
    pytest.param(True, id="sample"),
    pytest.param(False, id="all-564", marks=pytest.mark.slow)])
def test_the_distinct_rotations_give_the_same_reflection_list(sample,
                                                              monkeypatch) -> None:
    """``hkl``, multiplicity, d and order, element for element, in every setting.

    The Rᵀ action is the module's trap: a wrong one keeps the orbit *count*
    right in every crystal system, so the sweep takes every setting of the
    trap-chosen groups (the nightly all 564), each at a cell its own
    constraints allow, and compares against the build that imaged through
    every operation twice.  ``reflection_orbits`` reads the same helper.
    """
    _clear_symmetry_caches()
    distinct = symmetry._laue_rotations
    for sg in _settings(sample):
        free = symmetry.free_cell_names(sg)
        cell = symmetry.complete_cell(sg, {k: _FREE_VALUES[k] for k in free})
        args = (sg.xhm(), tuple(cell[k] for k in symmetry.CELL_NAMES), 1.5406, 70.0)
        monkeypatch.setattr(symmetry, "_laue_rotations", _every_operation_twice)
        before = generate_reflections(*args)
        orbits_before = symmetry.reflection_orbits(sg.xhm(), before.hkl[:40])
        monkeypatch.setattr(symmetry, "_laue_rotations", distinct)
        after = generate_reflections(*args)
        orbits_after = symmetry.reflection_orbits(sg.xhm(), before.hkl[:40])
        assert len(after) > 0, sg.xhm()
        np.testing.assert_array_equal(after.hkl, before.hkl, err_msg=sg.xhm())
        np.testing.assert_array_equal(after.multiplicity, before.multiplicity,
                                      err_msg=sg.xhm())
        np.testing.assert_array_equal(after.d, before.d, err_msg=sg.xhm())
        assert len(orbits_after) == len(orbits_before)
        for a, b in zip(orbits_after, orbits_before, strict=True):
            np.testing.assert_array_equal(a, b, err_msg=sg.xhm())
