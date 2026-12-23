"""C3 and C18's ramp halves, and C35: the CuCr2O4 ramp (WP-2018, task 3).

``tests/data/seqrefine_cucr2o4/``, 17 APS 11-BM patterns of CuCr2O4 and a CuO
minor phase, 6.8 to 288.7 K, chained cold to hot with WP-2301's models
(``tests/test_series_preset_ramp.py``).  Three questions:

C3, the support hold, the collapse and the cell reset, on the minor phase
(``series_sample_refine``, Rietveld):
  default      as shipped
  no_hold      no stage-start support hold (the collapse still acts)
  no_support   ``phase_support_sigma = None``: neither hold nor collapse
  no_reset     ``reset_cell_runaway`` answers nothing
C18, ``intermediate_ftol`` against those same decisions:
  ftol_none    every stage at the solver's 1e-9
The positive arm, for both: a third phase the sample lacks (cubic, a = 5.2 Å,
scale 1e-9), so something is under support in every frame:
  absent_default, absent_no_hold, absent_no_support, absent_no_reset,
  absent_ftol_none
C35, a carried ``ReflectionState`` against the equal-start seed and the floors
(the same plan in Le Bail mode, the CuO phase left out, forward and backward):
  lebail_carry[_back]     the previous pattern's intensities seed the next
  lebail_equal[_back]     ``carry_hkl_intensities=False``: every pattern starts
                          from the equal-start seed
  lebail_floor[_back]     the positive arm: every second carried intensity is
                          put on ``LEBAIL_INTENSITY_FLOOR`` first

Per frame: Rwp, the cells and scales with plain esds (``stderr_uncorrected``), what the last stage held, what
any stage held, released, collapsed or reset, and every code; for C35 the
intensities too.  The intensities go to ``$WP2018_OUT``, not into the results
file, which carries none; ``ramp_report.py`` reads both and prints the summary.

usage (repo root): python docs/wp/2018-measure/ramp.py arm [arm ...]
"""
from __future__ import annotations

import importlib
import json
import os
import sys
import time

from common import OUT, emit, patched, provenance, stages

os.environ.setdefault("RIETX_TELEMETRY", "0")

import rietx as rx  # noqa: E402
from rietx.model.forward import LEBAIL_INTENSITY_FLOOR  # noqa: E402
from tests.test_schemas import make_lab6  # noqa: E402
from tests.test_series_preset_ramp import DATA, _models  # noqa: E402

refine_module = importlib.import_module("rietx.refine")
sequential_module = importlib.import_module("rietx.sequential")

RIETVELD = ("default", "no_hold", "no_support", "no_reset", "ftol_none")
ARMS = (*RIETVELD, *(f"absent_{a}" for a in RIETVELD),
        *(f"lebail_{a}{d}" for a in ("carry", "equal", "floor") for d in ("", "_back")))


def frames():
    """``(name, T, pattern)`` cold to hot, T from the file's own header."""
    import importlib.util
    path = DATA.parents[2] / "docs/wp/2081-batch/measure_real_ramp.py"
    spec = importlib.util.spec_from_file_location("measure_real_ramp", path)
    ramp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ramp)
    return [(p.stem, ramp.temperature(p), rx.read_pattern(p))
            for p in sorted(DATA.glob("OH_*.fxye"))]


def _absent():
    """LaB6's atoms in a 5.2 Å cell, which no peak of the pattern fits."""
    phase = make_lab6().phases[0]
    phase.name = "absent"
    for n in "abc":
        getattr(phase.cell, n).value = 5.2
    phase.scale.value = 1e-9
    return phase


def _watched(real, kept: list, floor: bool):
    """``_extract_reflections``, called once per accepted pattern: keeps a copy
    in ``kept`` and, with ``floor``, hands on every second intensity on the
    floor."""
    def extract(model):
        out = real(model)
        kept.append([[list(h), float(v)] for s in out
                     for h, v in zip(s.hkl, s.intensity, strict=True)])
        for state in out if floor else ():
            state.intensity = [LEBAIL_INTENSITY_FLOOR if k % 2 else v
                               for k, v in enumerate(state.intensity)]
        return out
    return extract


def fit(arm: str):
    structure, instrument = _models()
    data = frames()
    if arm.startswith("lebail_"):
        kind, back = arm.split("_")[1], arm.endswith("_back")
        structure.phases = structure.phases[:1]
        runner = rx.SequentialRefinement(structure, instrument,
                                         carry_hkl_intensities=kind != "equal")
        kept: list = []
        watch = _watched(sequential_module._extract_reflections, kept, kind == "floor")
        with patched(sequential_module, "_extract_reflections", watch):
            series = runner.fit([d for _, _, d in data], x=[t for _, t, _ in data],
                                mode="lebail", plan="series_sample_refine",
                                direction="backward" if back else "forward")
        # the calls ran in chain order
        return runner, series, data, kept[::-1] if back else kept
    if arm.startswith("absent_"):
        arm = arm[len("absent_"):]
        structure.phases = [*structure.phases, _absent()]
    plan = rx.RefinementPlan.series_sample_refine()
    if arm == "no_support":
        plan.phase_support_sigma = None
    if arm == "ftol_none":
        plan.intermediate_ftol = None
    name, value = {
        "no_hold": ("_hold_unsupported_phases", lambda *a, **k: ([], {}, set())),
        "no_reset": ("reset_cell_runaway", lambda table, start: []),
    }.get(arm, ("_hold_unsupported_phases", refine_module._hold_unsupported_phases))
    runner = rx.SequentialRefinement(structure, instrument)
    with patched(refine_module, name, value):
        series = runner.fit([d for _, _, d in data], x=[t for _, t, _ in data], plan=plan)
    return runner, series, data, None


def frame_record(name, temp, st, entry, result):
    esd = {p.path: p.stderr_uncorrected for p in result.parameters}
    cells = {}
    for ip, ph in enumerate(st.phases):
        for q in ("a", "b", "c", "beta"):
            path = f"phases.{ip}.cell.{q}"
            cells[path] = [getattr(ph.cell, q).value, esd.get(path)]
        cells[f"phases.{ip}.scale"] = [ph.scale.value, esd.get(f"phases.{ip}.scale")]
    acts = [s for s in stages(result)
            if s["held"] or s["released"] or s["collapsed"] or s["cell_reset"]]
    return {"frame": name, "T": temp, "status": entry.status, "rung": str(entry.rung),
            "rwp": result.statistics.rwp, "values": cells, "acted": acts,
            "iterations": sum(s.n_iterations for s in result.stages),
            "codes": sorted({f"{d.code}:{','.join(d.where)}" for d in result.diagnostics})}


def main(arms):
    OUT.mkdir(parents=True, exist_ok=True)
    emit({"provenance": provenance(), "arms": list(arms)})
    for arm in arms:
        t0 = time.time()
        try:
            runner, series, data, kept = fit(arm)
        except Exception as exc:          # a crash is a measured outcome here
            emit({"arm": arm, "error": f"{type(exc).__name__}: {exc}"[:400]})
            continue
        rows = []
        for (name, temp, _), st, entry, result in zip(
                data, runner.fitted_structures, series.entries, runner.results_, strict=True):
            rows.append(frame_record(name, temp, st, entry, result))
        rec = {"arm": arm, "seconds": round(time.time() - t0), "frames": rows}
        if kept is not None:
            full = {name: v for (name, _, _), v in zip(data, kept, strict=True)}
            (OUT / f"ramp_{arm}_intensities.json").write_text(json.dumps(full),
                                                              encoding="utf-8")
        emit(rec)
        import matplotlib.pyplot as plt
        for k in (0, len(data) // 2, len(data) - 1):
            runner.results_[k].plot(path=str(OUT / f"ramp_{arm}_{data[k][0]}.png"))
            plt.close("all")


if __name__ == "__main__":
    main(sys.argv[1:] or ARMS)
