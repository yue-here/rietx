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

import time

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


#: A runaway ceiling on one general-position orbit in Fm-3m, in seconds
#: (WP-2347 § Decisions, 3).  Measured serially on darwin/arm64 (WP-2349):
#: 0.9-1.3 ms a site after the fix against 70-107 ms with the coset walk; on
#: Linux x86-64 WP-2347 read 2.7 ms against 67-150 ms.  15 ms sits near the
#: geometric mean of the Linux pair, so it leaves a factor of 4.5 or more on
#: each side, and the row reads the fastest of three passes, so one stall
#: under load does not decide it.  A ceiling, never a timer
#: (``tests/CLAUDE.md`` § Budgets in tests).
ORBIT_CEILING_SECONDS = 0.015


def test_a_general_position_orbit_stays_under_its_runaway_ceiling() -> None:
    """A ceiling: ``site_orbit`` over twenty general positions of Fm-3m.

    Vectorising the coset walk changes no call count, so nothing here can be
    counted.  A general position of Fm-3m has the whole group, 192 images,
    as its orbit: the walk's worst case.
    """
    _clear_symmetry_caches()
    sg = symmetry.get_spacegroup("F m -3 m")
    xyz = np.random.default_rng(0).uniform(0.02, 0.48, (20, 3))
    symmetry.site_orbit(sg, xyz[0])          # the group's arrays, off the clock
    passes = []
    for _ in range(3):
        t0 = time.perf_counter()
        for p in xyz:
            assert symmetry.site_orbit(sg, p).multiplicity == 192
        passes.append((time.perf_counter() - t0) / len(xyz))
    assert min(passes) < ORBIT_CEILING_SECONDS, (
        f"site_orbit took {min(passes) * 1e3:.1f} ms a general position of "
        f"Fm-3m at best of three passes, over the "
        f"{ORBIT_CEILING_SECONDS * 1e3:.0f} ms runaway ceiling")


def _coset_walk(all_rot, all_tran, p, coincide):
    """``site_orbit``'s step 4 before WP-2349: each image against every one kept."""
    images: list[np.ndarray] = []
    keep: list[int] = []
    for i in range(len(all_rot)):
        q = (all_rot[i] @ p + all_tran[i]) % 1.0
        for kept in images:
            diff = np.abs(q - kept)
            if np.all(np.minimum(diff, 1.0 - diff) <= coincide):
                break
        else:
            images.append(q)
            keep.append(i)
    return np.asarray(images), keep


_ORBIT_FIELDS = ("position", "shift", "multiplicity", "stabilizer", "rot",
                 "tran", "images", "stabilizer_ops")


@pytest.mark.parametrize("sample", [
    pytest.param(True, id="sample"),
    pytest.param(False, id="all-564", marks=pytest.mark.slow)])
def test_the_vectorised_orbit_is_the_coset_walk_field_for_field(sample,
                                                                monkeypatch) -> None:
    """Every ``SiteOrbit`` field, bit for bit, on general and special positions.

    The positions are ``test_symmetry_orbits``' own: on, near and off the
    cubic ¼¼¼ and ⅛⅛⅛ sites and a hexagonal ⅓⅔ one, exact and jittered past
    the tolerance, in every setting of the trap-chosen groups.  The nightly
    takes all 564 and adds a jitter inside the tolerance, which the snap
    returns to the exact site.  ``wyckoff.stabilizer_rotations``, which now
    reads the snap without the images, is compared with the stabiliser the
    orbit reports.
    """
    from rietx.crystallography.wyckoff import stabilizer_rotations

    _clear_symmetry_caches()
    fast = symmetry._coset_images
    rng = np.random.default_rng(0)
    bases = [np.array(p) for p in ((0.1234, 0.5678, 0.9137), (0.0, 0.0, 0.0),
                                   (0.25, 0.25, 0.25), (0.5, 0.0, 0.25),
                                   (1 / 3, 2 / 3, 0.1), (0.125, 0.125, 0.125))]
    scales = (0.0, 1.01e-4) if sample else (0.0, 3e-5, 1.01e-4)
    special = 0
    for sg in _settings(sample):
        for base in bases:
            for scale in scales:
                xyz = base + scale * rng.standard_normal(3)
                monkeypatch.setattr(symmetry, "_coset_images", _coset_walk)
                before = symmetry.site_orbit(sg, xyz)
                monkeypatch.setattr(symmetry, "_coset_images", fast)
                after = symmetry.site_orbit(sg, xyz)
                for name in _ORBIT_FIELDS:
                    np.testing.assert_array_equal(
                        getattr(after, name), getattr(before, name),
                        err_msg=f"{sg.xhm()} {xyz} {name}")
                np.testing.assert_array_equal(
                    np.array(stabilizer_rotations(sg, xyz)).reshape(-1, 3, 3),
                    after.stabilizer, err_msg=f"{sg.xhm()} {xyz}")
                special += len(after.stabilizer) > 1
    assert special > 0


def test_a_comparison_that_is_not_transitive_partitions_as_the_walk_did() -> None:
    """The walk's own rule, where the periodic comparison is not an equivalence.

    Three images 0.8e-9 apart under a 1e-9 coincidence: the first matches the
    second and the second the third, the first not the third.  The walk keeps
    the first and the third, and so must the vectorised step.
    """
    rot = np.repeat(np.eye(3)[None], 3, axis=0)
    tran = np.array([[0.1, 0.2, 0.3], [0.1 + 8e-10, 0.2, 0.3],
                     [0.1 + 1.6e-9, 0.2, 0.3]])
    p = np.zeros(3)
    images, keep = symmetry._coset_images(rot, tran, p, 1e-9)
    walked, walked_keep = _coset_walk(rot, tran, p, 1e-9)
    assert keep == walked_keep == [0, 2]
    np.testing.assert_array_equal(images, walked)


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
