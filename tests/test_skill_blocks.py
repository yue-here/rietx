"""Every python block of the skill's reference files runs.

An agent copies a block, so a block that raises costs it the call the file was
opened for.  Hunt 4 found two: the Pawley call of the indexing loop, which has
needed a plan since a parameter's refine flag gained a third value (WP-2341),
and a ``max()`` of a list that is empty on most fits.

Each block runs with the names its file says are in scope, on synthetic
patterns.  Only the search is narrowed, to the cubic system.  SKILL.md's own
block is ``examples/skill_worked_default.py`` (``tests/test_examples.py``).
"""

from __future__ import annotations

import re
import warnings
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

import rietx as rx

REFERENCES = Path(__file__).resolve().parents[1] / "docs" / "skill" / "rietx" / "references"
_FENCE = re.compile(r"^```python\n(.*?)^```", re.S | re.M)
BLOCKS = [pytest.param(path.name, m.group(1),
                       id=f"{path.stem}:{text[:m.start()].count(chr(10)) + 1}")
          for path in sorted(REFERENCES.glob("*.md"))
          for text in [path.read_text(encoding="utf-8")]
          for m in _FENCE.finditer(text)]


def _p(value, **kw):
    return rx.Parameter(value=value, **kw)


def _phase(name, group, cell, atoms):
    return rx.Phase(
        name=name, space_group=group, scale=_p(1e-3, min=0.0),
        cell=rx.Cell(**{k: _p(v) for k, v in zip(
            ("a", "b", "c", "alpha", "beta", "gamma"), cell, strict=True)}),
        atoms=[rx.Atom(label=label, species=el, x=_p(x), y=_p(y), z=_p(z), biso=_p(0.5))
               for label, el, x, y, z in atoms])


def _corundum():
    return _phase("Al2O3", "R -3 c", (4.759, 4.759, 12.992, 90.0, 90.0, 120.0),
                  [("Al1", "Al", 0.0, 0.0, 0.3522), ("O1", "O", 0.3063, 0.0, 0.25)])


def _fluorite():
    return _phase("CaF2", "F m -3 m", (5.4637,) * 3 + (90.0,) * 3,
                  [("Ca1", "Ca", 0.0, 0.0, 0.0), ("F1", "F", 0.25, 0.25, 0.25)])


def _instrument():
    ins = rx.Instrument.bragg_brentano()
    ins.profile.w.value, ins.profile.x.value = 0.004, 0.04
    ins.background.coefficients[0].value = 100.0
    return ins


def _measure(phases, seed=0, tt=np.arange(20.0, 100.0, 0.025)):
    """Counts from ``phases``, each brought to 5000 at its top peak, on a specimen
    0.03 mm off the axis, so a report has something to suggest."""
    structure = rx.Structure(phases=phases)
    displaced = _instrument()
    displaced.geometry.sample_displacement.value = 0.03
    y = np.full(tt.size, 100.0)
    for phase in phases:
        one = np.asarray(rx.Refinement(rx.Structure(phases=[phase]), displaced,
                                       history=False).predict(tt)) - 100.0
        phase.scale.value *= 5e3 / float(one.max())
        y += one * 5e3 / float(one.max())
    counts = np.random.default_rng(seed).poisson(y).astype(float)
    return structure, rx.PatternData(two_theta=tt.tolist(), intensity=counts.tolist())


def _scope(name: str, code: str) -> dict:
    """The names ``name`` has in scope where ``code`` stands."""
    if name == "diagnostics-indexing.md" and "result.diagnostics" not in code:
        _, data = _measure([_fluorite()])
        instrument = _instrument()
        return {"rietx": rx, "data": data, "instrument": instrument,
                "peaks": rx.pick_peaks(data, instrument)}
    structure, data = _measure([_corundum(), _fluorite()])
    instrument = _instrument()
    if name == "series.md":
        patterns = [data, _measure([_corundum(), _fluorite()], seed=1)[1]]
        return {"rx": rx, "patterns": patterns, "structure": structure,
                "calibrated_instrument": instrument, "temperatures": [300.0, 310.0]}
    scope = {"rx": rx, "data": data, "structure": structure, "instrument": instrument}
    if "microstrain" in code:
        structure.phases[0].microstrain = rx.StephensStrain.isotropic(
            500.0, structure.phases[0].cell)
        return scope
    ref = rx.Refinement(structure, instrument)
    if "stage_reports" not in code:
        plan = "mccusker_default"
        if "predict_then_verify" in code:       # the displacement is left to find
            plan = rx.RefinementPlan(stages=[rx.Stage("scale", [
                "phases.*.scale", "instrument.background.*", "instrument.profile.x"])])
        if "profile_fraction" in code:
            plan = rx.RefinementPlan(stages=[rx.Stage("all", [
                "phases.*.scale", "instrument.background.*", "phases.*.cell.*",
                "instrument.geometry.sample_displacement", "phases.1.lor_size"])])
        result = ref.fit(data, plan=plan)
        scope |= {"result": result, "report": ref.report(plan=plan)}
    return scope | {"ref": ref}


_index_pattern = rx.index_pattern


def _cubic_search(peaks, *, data, instrument, spec=None):
    spec = replace(spec or rx.indexing.SearchSpec(), systems=("cubic",))
    return _index_pattern(peaks, data=data, instrument=instrument, spec=spec)


@pytest.mark.parametrize("name, code", BLOCKS)
def test_a_block_of_the_skill_runs(name, code, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(rx, "index_pattern", _cubic_search)
    # the pick a caller makes after the caveats, which the gate withholds here
    monkeypatch.setattr(rx.IndexingResult, "best_or_none", lambda self: self.candidates[0])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        exec(compile(code, name, "exec"), _scope(name, code))


def test_the_blocks_are_found():
    assert {"diagnostics-indexing.md", "history.md", "judging.md", "series.md"} <= {
        param.values[0] for param in BLOCKS}
