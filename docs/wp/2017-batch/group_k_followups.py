"""WP-2017 group K, two follow-ups: what ``MODEL_FAR_FROM_DATA`` does in a series and by mode.

``ramp``  The series guides' synthetic LaB6 ramp (``examples/guides/_lab6_ramp.py``), seven
frames under ``mccusker_default``, with frame 4 drawn from a cell 3 % larger, so frame 5 warm
starts 3 % off.  Prints each frame's rungs, Rwp and cell against the truth.

``weak``  A primitive orthorhombic synthetic with about 275 reflections on 2834 channels, its
cell and start exact, at three scales and two Poisson draws, fitted in Rietveld, Pawley and
Le Bail.  The phase's strength is its matched-filter sigma, sqrt(sum(bragg^2 / background)).

    python docs/wp/2017-batch/group_k_followups.py          # both, under a minute
"""

from __future__ import annotations

import sys
import warnings
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE.parents[2] / "examples" / "guides")]

from _lab6_ramp import TEMPERATURES, TRUE_A, ramp, simulate, starting_model  # noqa: E402

import rietx as rx  # noqa: E402
from rietx.model.forward import compile_model  # noqa: E402
from rietx.params.vector import ParameterTable  # noqa: E402
from rietx.schemas.common import Parameter  # noqa: E402
from rietx.schemas.structure import Cell, Structure  # noqa: E402
from tests import planted_series as ps  # noqa: E402

CODE = "MODEL_FAR_FROM_DATA"


def ramp_with_a_jump() -> None:
    frames = list(ramp())
    frames[4] = simulate(TRUE_A[4] * 1.03, seed=15)
    series = rx.refine_sequential(frames, *starting_model(), x=TEMPERATURES,
                                  plan=rx.RefinementPlan.mccusker_default())
    for e in series.entries:
        a = next(p.value for p in e.parameters if p.path == "phases.0.cell.a")
        true = TRUE_A[e.index] * (1.03 if e.index == 4 else 1.0)
        print(f"frame {e.index} {e.rungs_tried} Rwp {e.statistics.rwp:.3f} a {a:.4f} "
              f"(true {true:.4f}) flagged {CODE in {d.code for d in e.diagnostics}}")
    print("series codes", [d.code for d in series.diagnostics])


def _weak(scale: float) -> Structure:
    phase = ps._perovskite(3.95).model_copy(deep=True)
    phase.space_group = "P m m m"
    phase.cell = Cell(a=Parameter(value=7.9, vary=True), b=Parameter(value=8.3),
                      c=Parameter(value=9.1), alpha=Parameter(value=90.0),
                      beta=Parameter(value=90.0), gamma=Parameter(value=90.0))
    phase.atoms = [ps._atom("A", "Sr", 0, 0, 0, 0.6), ps._atom("B", "Sr", 0.5, 0, 0, 0.6)]
    phase.scale.value = scale
    return Structure(phases=[phase])


def weak_phase_by_mode() -> None:
    tt = np.arange(3.0, 20.0, 0.006)
    grid = rx.PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    for scale in (1.2e-7, 1.6e-7, 2e-7):
        st, ins = _weak(scale), ps._instrument(ps.TRUE_BKG)
        model, table = compile_model(st, ins, grid, mode="rietveld"), ParameterTable(st, ins)
        values = table.decode(table.x0())
        y, bkg = np.asarray(model.evaluate(values)), np.asarray(model.background(values))
        sigma = float(np.sqrt(np.sum((y - bkg) ** 2 / bkg)))
        for seed in (0, 1):
            draw = np.random.default_rng(seed).poisson(y).astype(float)
            data = rx.PatternData(two_theta=tt.tolist(), intensity=draw.tolist())
            out = []
            for mode in ("rietveld", "pawley", "lebail"):
                r = rx.Refinement(_weak(scale), ps._instrument(ps.TRUE_BKG),
                                  history=False).fit(data, mode=mode,
                                                      plan="mccusker_default")
                out.append(f"{mode} {'FLAGGED' if CODE in {d.code for d in r.diagnostics} else 'silent'}")
            print(f"{sigma:.1f} sigma, seed {seed}: " + ", ".join(out), flush=True)


if __name__ == "__main__":
    warnings.simplefilter("ignore")
    print("rietx", rx.__file__)
    ramp_with_a_jump()
    weak_phase_by_mode()
