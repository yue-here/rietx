"""WP-2017 group D: ``blocked.DENSE_JACOBIAN_MAX_BYTES`` forced each way.

The constant chooses how a *joint* solve holds its Jacobian: assembled dense
below it, in per-pattern blocks above it (``rietx.optimize.blocked``).  A
single-pattern fit never reads it (``run_least_squares`` has no layout), so
the four single-pattern protocol families of this WP's table cannot reach it.
Its three families are joint fits, chosen 2026-12-20 before any arm ran:

``pbso4``
    The IUCr PbSO4 round robin (Hill 1992), X-ray and neutron histograms of
    ``tests/data/gsas2_pbso4.gpx`` refined jointly, under the protocol of
    ``tests/test_acceptance_pbso4_round_robin.py``'s ``joint`` fixture.
    Reference: the neutron wavelength band Hill back-calculated (p. 605).
``cucr2o4``
    The APS 11-BM CuCr2O4 ramp (``tests/data/seqrefine_cucr2o4/``, development
    data), its four frames from 98.9 to 134.0 K refined jointly: the zero and
    the profile shared, each frame's cells, scales and background its own.
    Reference: the paper's transition near 130 K, read as b - c per frame
    (``tests/test_series_preset_ramp.py``); internal consistency only.
``lab6_ramp``
    The synthetic ten-pattern LaB6 ramp of ``tests/test_parametric_series.py``
    (``test_a_parametric_slope_recovers_a_known_expansion_within_its_esd``), a
    parametric line on a(T).  Reference: the simulated slope.

Each family runs twice from one start, ``blocked.set_layout("dense")`` and
``("blocked")``.  The shipped constant puts all three on the dense side (their
dense Jacobians are reported in MiB), so the dense arm is what a user runs
today and the blocked arm is what the same fit runs above the cut.  The
control is the layout each solve recorded.  The bar is 0.1 plain esd over the
larger of the two arms' esds, background rows read apart
(``tests/test_window_domain._shift``).

Run from the worktree root::

    .venv/bin/python docs/wp/2017-batch/group_d.py pbso4 cucr2o4 lab6_ramp

Writes ``<scratch>/group_d_<family>.json`` (``$GROUP_D_OUT``, default
``tests/output``) and the obs/calc/diff figures to ``tests/output/``.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

import rietx as rx  # noqa: E402
from rietx.joint import JointRefinement  # noqa: E402
from rietx.optimize import blocked  # noqa: E402

FIG = ROOT / "tests" / "output"
OUT = Path(os.environ.get("GROUP_D_OUT", FIG))
BAR = 0.1


class Probe(JointRefinement):
    """Keeps the last stage's solver outcome, which the result does not carry."""

    def _build_result(self, models, outcome, *args, **kwargs):
        self.outcome_ = outcome
        return super()._build_result(models, outcome, *args, **kwargs)


def pbso4():
    from rietx.strategy.staged import Stage
    from tests import test_acceptance_pbso4_round_robin as t

    data = [rx.read_pattern(t.GPX, scan=0), rx.read_pattern(t.GPX, scan=1)]
    plan = t._plan([Stage("wavelength", [
        "pattern.0.instrument.source.lines.0.wavelength",
        "phases.*.cell.*", "phases.*.atoms.*.dof.*"])])
    ref = Probe(t._single_crystal_structure(), [t._neutron(data[0]), t._xray(data[1])])
    fit = dict(plan=plan, two_theta_limits=[t.NEUTRON_LIMITS, t.XRAY_LIMITS])

    def reading(result):
        implied = [t.LAMBDA_NEUTRON * t.TABLE7[e]["xray"]["mean"] / bound
                   for e in ("cell.a", "cell.b", "cell.c")
                   for bound in t.TABLE7[e]["neutron"]["range"]]
        row = result.parameter("pattern.0.instrument.source.lines.0.wavelength")
        return {"lambda_n": row.value, "lambda_n_esd": row.stderr,
                "hill_band": [min(implied), max(implied)],
                "inside_band": min(implied) <= row.value <= max(implied)}

    return ref, data, fit, reading


def cucr2o4():
    from tests import test_series_preset_ramp as t

    structure, instrument = t._models()
    data = [rx.read_pattern(t.DATA / f"{frame}.fxye") for frame in t.FRAMES]
    declare = rx.Declaration(
        shared=["instrument.zero_shift", "instrument.profile.*"],
        per_pattern=["phases.*.cell.*", "phases.*.scale", "instrument.background.*"])
    ref = Probe(structure, [instrument.model_copy(deep=True) for _ in data],
                declare=declare)
    fit = dict(plan="mccusker_default")

    def reading(result):
        gaps = []
        for h in range(len(data)):
            b = result.parameter(f"pattern.{h}.phases.0.cell.b").value
            c = result.parameter(f"pattern.{h}.phases.0.cell.c").value
            gaps.append(b - c)
        return {"temperatures_K": list(t.TEMPERATURES), "b_minus_c": gaps}

    return ref, data, fit, reading


def lab6_ramp():
    from rietx.schemas.parametric import CoordinateTable, ParametricEquation
    from tests.test_sequential import A0, RAMP, _simulate, _start_models

    temps = [300.0 + 100.0 * k for k in range(10)]
    data = [_simulate(A0 * (1.0 + RAMP * (t - 300.0) / 100.0), seed=k)
            for k, t in enumerate(temps)]
    structure, ins = _start_models()
    ref = Probe(structure, [ins] * len(temps), declare=rx.Declaration(
        shared=["instrument.zero_shift", "instrument.profile.*"],
        parametric=[ParametricEquation(name="a", target="phases.0.cell.a",
                                       basis="polynomial", terms=[[], ["T"]])]),
        coordinates=CoordinateTable(columns={"T": temps}, units={"T": "K"}))
    fit = dict(plan="mccusker_default")
    truth = A0 * RAMP / 100.0

    def reading(result):
        _intercept, slope = result.parametric
        return {"slope": slope.value, "slope_esd": slope.esd, "truth": truth,
                "slope_from_truth_esd": (slope.value - truth) / slope.esd}

    return ref, data, fit, reading


FAMILIES = {"pbso4": pbso4, "cucr2o4": cucr2o4, "lab6_ramp": lab6_ramp}


def _rows(result):
    return {p.path: (p.value, p.stderr) for p in result.parameters}


def _worst(dense, block, *, background):
    worst, n = (0.0, None), 0
    for path, (v0, e0) in dense.items():
        if (".instrument.background." in path) != background or path not in block:
            continue
        v1, e1 = block[path]
        esds = [e for e in (e0, e1) if e is not None and np.isfinite(e) and e > 0.0]
        if not esds:
            continue
        n += 1
        worst = max(worst, (abs(v1 - v0) / max(esds), path), key=lambda t: t[0])
    return {"shift_esd": worst[0], "path": worst[1], "rows": n}


def _esd_ratio(dense, block):
    worst = (0.0, None)
    for path, (_v, e0) in dense.items():
        e1 = block.get(path, (None, None))[1]
        if e0 and e1 and np.isfinite(e0) and np.isfinite(e1):
            worst = max(worst, (abs(e1 / e0 - 1.0), path), key=lambda t: t[0])
    return {"rel": worst[0], "path": worst[1]}


def run(name):
    FIG.mkdir(parents=True, exist_ok=True)
    arms = {}
    for layout in blocked.LAYOUTS:
        ref, data, fit, reading = FAMILIES[name]()
        was = blocked.set_layout(layout)
        try:
            t0 = time.perf_counter()
            result = ref.fit(data, telemetry=False, **fit)
            wall = time.perf_counter() - t0
        finally:
            blocked.set_layout(was)
        jac = ref.outcome_.jac
        shape = list(jac.shape) if isinstance(jac, np.ndarray) else None
        for h in sorted({0, len(data) - 1}):
            result.for_pattern(h).plot(FIG / f"group_d_{name}_{layout}_h{h}.png")
        arms[layout] = {
            "recorded_layout": ref.outcome_.jacobian_layout,
            "status": result.status,
            "rwp": result.statistics.rwp,
            "evaluations": sum(s.n_iterations for s in result.stages),
            "stages": len(result.stages),
            "wall_s": wall,
            "codes": sorted({d.code for d in result.diagnostics}),
            "reading": reading(result),
            "rows": _rows(result),
            "n_free": len(ref.outcome_.theta),
            "dense_jacobian": shape,
            "dense_mib": 8 * shape[0] * shape[1] / 2**20 if shape else None,
        }
    d, b = arms["dense"], arms["blocked"]
    out = {
        "family": name,
        "control": {k: arms[k]["recorded_layout"] for k in arms},
        "structural": _worst(d["rows"], b["rows"], background=False),
        "background": _worst(d["rows"], b["rows"], background=True),
        "esd_rel": _esd_ratio(d["rows"], b["rows"]),
        "missing_esd": sorted(
            p for p in d["rows"]
            if bool(d["rows"][p][1]) != bool(b["rows"].get(p, (None, None))[1])),
        "rwp_rel": abs(b["rwp"] / d["rwp"] - 1.0),
        "codes_equal": d["codes"] == b["codes"],
        "arms": {k: {f: v for f, v in a.items() if f != "rows"} for k, a in arms.items()},
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"group_d_{name}.json").write_text(
        json.dumps(out, indent=1, default=lambda x: None if x is None or (
            isinstance(x, float) and not math.isfinite(x)) else str(x)),
        encoding="utf-8")
    s, g = out["structural"], out["background"]
    print(f"{name}: control {out['control']}; structural {s['shift_esd']:.2e} esd "
          f"({s['path']}, {s['rows']} rows); background {g['shift_esd']:.2e} esd; "
          f"esd rel {out['esd_rel']['rel']:.1e}; Rwp rel {out['rwp_rel']:.1e}; "
          f"codes equal {out['codes_equal']}; evals {d['evaluations']}/{b['evaluations']}; "
          f"wall {d['wall_s']:.1f}/{b['wall_s']:.1f} s; status {d['status']}/{b['status']}; "
          f"reading dense {d['reading']} blocked {b['reading']}", flush=True)
    return out


if __name__ == "__main__":
    for family in sys.argv[1:] or list(FAMILIES):
        run(family)
