"""Preferred orientation in a joint fit is each pattern's own (WP-2003).

Ruled by Yue 2026-12-22: the same powder sits differently in different holders,
so ``phases.N.preferred_orientation.*`` and ``phases.N.texture.*`` are one value
per pattern unless ``Declaration.shared`` pools them.  The patterns here are one
powder in two mounts, a flat plate and a capillary.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.params.multi import SharingMap
from rietx.schemas.structure import PreferredOrientation, SphericalHarmonicTexture

OUTPUT = Path(__file__).parent / "output"
PLATE_R, CAPILLARY_R = 0.80, 1.05


def _calcite(**block) -> rx.Structure:
    def p(value, **kw):
        return rx.Parameter(value=value, **kw)
    def atom(label, x, z, biso):
        return rx.Atom(label=label, species=label, x=p(x), y=p(0.0), z=p(z), biso=p(biso))
    return rx.Structure(phases=[rx.Phase(
        name="calcite", space_group="R -3 c:H",
        cell=rx.Cell(a=p(4.989), b=p(4.989), c=p(17.062),
                     alpha=p(90.0), beta=p(90.0), gamma=p(120.0)),
        scale=p(1e-3, min=0.0),
        atoms=[atom("Ca", 0.0, 0.0, 0.5), atom("C", 0.0, 0.25, 0.6),
               atom("O", 0.2578, 0.25, 0.9)], **block)])


def _march(r: float) -> dict:
    return {"preferred_orientation": PreferredOrientation(
        axis=(1, 0, 4), r=rx.Parameter(value=r, min=1e-6))}


def _harmonics(c2_0: float) -> dict:
    return {"texture": SphericalHarmonicTexture(
        order=2, coefficients={"c2_0": rx.Parameter(value=c2_0)})}


def _mounts() -> list[rx.Instrument]:
    return [rx.Instrument.bragg_brentano(), rx.Instrument.debye_scherrer(0.8)]


def _patterns(blocks: list[dict], seed: int = 3) -> list[rx.PatternData]:
    rng = np.random.default_rng(seed)
    out = []
    for block, instrument, (lo, hi, step) in zip(
            blocks, _mounts(), [(20.0, 110.0, 0.03), (10.0, 60.0, 0.015)], strict=True):
        grid = np.arange(lo, hi, step)
        y = np.asarray(rx.Refinement(_calcite(**block), instrument, history=False)
                       .predict(grid))
        y = 100.0 + y * 2e4 / y.max()
        out.append(rx.PatternData(two_theta=grid, intensity=rng.poisson(y).astype(float)))
    return out


def _plan(orientation: str) -> rx.RefinementPlan:
    base = ["phases.*.scale", "instrument.background.*"]
    return rx.RefinementPlan(stages=[
        rx.Stage("scale", base),
        rx.Stage("orientation", [*base, orientation, "phases.*.atoms.*.biso"])])


MARCH = "phases.0.preferred_orientation.r"
C20 = "phases.0.texture.c2_0"


def _fit(patterns, block, orientation, declare=None):
    joint = rx.JointRefinement(_calcite(**block), _mounts(), declare=declare)
    return joint, joint.fit(patterns, plan=_plan(orientation))


def _within(row, true: float) -> bool:
    return row.stderr is not None and abs(row.value - true) < 4.0 * row.stderr


@pytest.fixture(scope="module")
def two_mounts():
    return _patterns([_march(PLATE_R), _march(CAPILLARY_R)])


@pytest.mark.xdist_group("joint-orientation")
def test_each_mount_recovers_its_own_march_r(two_mounts):
    joint, result = _fit(two_mounts, _march(1.0), "phases.*.preferred_orientation.r")
    assert MARCH not in {p.path for p in result.parameters}
    for h, true in enumerate((PLATE_R, CAPILLARY_R)):
        assert _within(result.parameter(f"pattern.{h}.{MARCH}"), true)
        # each pattern's refined model carries its own value, for a writer
        r = joint.fitted_structures[h].phases[0].preferred_orientation.r
        assert r.value == result.parameter(f"pattern.{h}.{MARCH}").value
        OUTPUT.mkdir(exist_ok=True)
        result.for_pattern(h).plot(OUTPUT / f"joint_orientation_h{h}.png")
    # the structure is still one
    assert "phases.0.atoms.Ca.biso" in {p.path for p in result.parameters}


@pytest.mark.xdist_group("joint-orientation")
def test_shared_pools_the_orientation_and_the_scales_take_the_error(two_mounts):
    declare = rx.Declaration(shared=["phases.*.preferred_orientation.*"])
    _, result = _fit(two_mounts, _march(1.0), "phases.*.preferred_orientation.r", declare)
    rows = [p.path for p in result.parameters if p.path.endswith(MARCH)]
    assert rows == [MARCH]
    pooled = result.parameter(MARCH)
    assert PLATE_R + 5 * pooled.stderr < pooled.value < CAPILLARY_R - 5 * pooled.stderr


def test_each_mount_recovers_its_own_harmonic_texture():
    true = (0.6, -0.4)
    patterns = _patterns([_harmonics(c) for c in true])
    glob = "phases.*.texture.*"
    _, result = _fit(patterns, _harmonics(0.0), glob)
    for h, c in enumerate(true):
        assert _within(result.parameter(f"pattern.{h}.{C20}"), c)
    _, pooled = _fit(patterns, _harmonics(0.0), glob, rx.Declaration(shared=[glob]))
    assert [p.path for p in pooled.parameters if ".texture." in p.path] == [C20]


def test_one_mount_may_declare_the_correction_alone(two_mounts):
    """A capillary often needs no correction.  A list of starting structures can
    leave the block out of one pattern, unless the caller shares it."""
    starts = [_calcite(**_march(1.0)), _calcite()]
    patterns = _patterns([_march(PLATE_R), {}])
    joint = rx.JointRefinement(starts, _mounts())
    result = joint.fit(patterns, plan=_plan("phases.*.preferred_orientation.r"))
    assert _within(result.parameter(f"pattern.0.{MARCH}"), PLATE_R)
    assert [p.path for p in result.parameters if p.path.endswith(MARCH)] == [
        f"pattern.0.{MARCH}"]
    with pytest.raises(ValueError, match="preferred_orientation"):
        rx.JointRefinement(starts, _mounts(), declare=rx.Declaration(
            shared=["phases.*.preferred_orientation.*"]))


def test_tie_equal_refuses_a_glob_the_patterns_match_differently():
    """Only the plate declares the correction, on two phases: a bare glob read
    off pattern 0 alone would miss its rows, and a scoped one ties them."""
    def two(**block):
        phases = [_calcite(**block).phases[0] for _ in range(2)]
        phases[1].name = "calcite 2"
        return rx.Structure(phases=phases)
    joint = rx.JointRefinement([two(), two(**_march(1.0))], _mounts()[::-1])
    glob = "phases.*.preferred_orientation.r"
    with pytest.raises(ValueError, match=r"different rows in pattern 0 and pattern 1"):
        joint.tie_equal(glob)
    assert joint.tie_equal(f"pattern.1.{glob}") == [
        "pattern.1.phases.1.preferred_orientation.r"]


def test_a_negative_texture_is_named_with_its_pattern():
    """The guard names the texture *block*, which is no table entry: a
    per-pattern one is each pattern's finding, a shared one is said once."""
    from rietx.joint import _specimen_once
    from rietx.strategy.staged import GuardFinding

    def negative(_table, _model):
        return [GuardFinding.nonpositive_texture("phases.0.texture", 1, 10, -0.1, -0.2)]

    def paths(declare=None):
        joint = rx.JointRefinement(_calcite(**_harmonics(0.0)), _mounts(), declare=declare)
        found = _specimen_once(joint.mtable, [None, None], negative)
        assert all(f.message.startswith(f.paths[0]) for f in found)
        return [f.paths for f in found]

    assert paths() == [("pattern.0.phases.0.texture",), ("pattern.1.phases.0.texture",)]
    assert paths(rx.Declaration(shared=["phases.*.texture.*"])) == [("phases.0.texture",)]


def test_the_default_split_names_orientation_and_nothing_else_of_the_specimen():
    default = SharingMap()
    assert not default.is_shared(MARCH) and not default.is_shared(C20)
    assert not default.is_shared("phases.12.texture.c4_neg2")
    for path in ("phases.0.cell.a", "phases.0.atoms.Ca.biso", "phases.0.lor_size",
                 "phases.0.microstrain.dof.0", "phases.0.extinction"):
        assert default.is_shared(path)
    pooled = SharingMap(shared=["phases.*.texture.*"])
    assert pooled.is_shared(C20) and not pooled.is_shared(MARCH)
