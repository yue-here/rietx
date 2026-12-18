"""WP-2382 acceptance probe: the first two rounds' claims, rerun on the built kind.

Run from a checkout:  python probe3.py ROOT OUT.jsonl [CASES [SEEDS]]
The data, the clicked points and the plan are probe.py's (synthetic LaB6 over a
known background with a hump; 12 troughs clicked at the mean of 21 channels;
scale, cell and both Biso refined, the profile held at the truth).  The
background is rietx.BackgroundManual itself, with no design swap: refined
(every height free) or held (every height held with Refinement.hold), cubic or
linear.  Each row carries the held-point check's two codes as the fit reported
them.
"""
import json, sys, time, warnings
from pathlib import Path

import numpy as np
from scipy.ndimage import uniform_filter1d

ROOT = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(ROOT / "src"), str(ROOT), str(ROOT / "tests")]
warnings.simplefilter("ignore")
import rietx as rx  # noqa: E402
from rietx.model.forward import compile_model  # noqa: E402
from rietx.params.vector import ParameterTable  # noqa: E402
from rietx.schemas.instrument import BackgroundChebyshev  # noqa: E402
from test_schemas import make_lab6  # noqa: E402

assert ROOT in Path(rx.__file__).resolve().parents, rx.__file__
TT = np.arange(4.0, 50.0, 0.01)
BISO = {"La": 0.30, "B": 0.40}
LEVEL, RATIO = 300.0, 20.0
CASES = {"sharp": 0.03, "broad": 0.40}
ARMS = ("cubic refined", "linear refined", "cubic held")


def true_background():
    hump = 0.35 * np.exp(-4 * np.log(2) * ((TT - 22.0) / 9.0) ** 2)
    return LEVEL * (1.0 + 1.2 * np.exp(-(TT - 4.0) / 8.0) + hump)


def phase(lor_size, start=False):
    p = make_lab6().phases[0]
    p.scale.value = 1.0
    for a in p.atoms:
        a.biso.value = 1.0 if start else BISO[a.label]
    if start:
        for n in "abc":
            getattr(p.cell, n).value *= 1 + 3e-4
    p.lor_size.value, p.lor_strain.value = lor_size, 0.0
    p.lor_size.vary = p.lor_strain.vary = False
    return p


def instrument(bkg):
    ins = rx.Instrument.debye_scherrer(wavelength=0.7)
    ins.source.dispersion = None
    ins.profile.w.value = 0.0016
    ins.background = bkg
    return ins


def simulate(case, seed):
    s = rx.Structure(phases=[phase(CASES[case])])
    ins = instrument(BackgroundChebyshev.with_terms(1, vary=False))
    m = compile_model(s, ins, rx.PatternData(two_theta=TT.tolist(), intensity=[1.0] * len(TT)))
    t = ParameterTable(s, ins)
    pk = np.asarray(m.evaluate(t.decode(t.x0())))
    k = RATIO * LEVEL / pk.max()
    y = np.random.default_rng(seed).poisson(true_background() + k * pk).astype(float)
    return rx.PatternData(two_theta=TT.tolist(), intensity=y.tolist(),
                          sigma=np.sqrt(np.maximum(y, 1)).tolist()), k


def user_points(y, n=12):
    ys = uniform_filter1d(y, 41, mode="nearest")
    nominal = np.linspace(0, len(y) - 1, n).astype(int)
    half = max((len(y) // (n - 1)) // 3, 25)
    out = []
    for c in nominal:
        lo, hi = max(c - half, 0), min(c + half, len(y))
        i = lo + int(np.argmin(ys[lo:hi]))
        i = 0 if c == 0 else len(y) - 1 if c == len(y) - 1 else i
        a, z = max(i - 10, 0), min(i + 11, len(y))
        out.append((float(TT[i]), float(y[a:z].mean())))
    return sorted(dict(out).items())


def fit(case, data, k, arm):
    curve, mode = arm.split()
    pts = user_points(np.asarray(data.intensity))
    bkg = rx.BackgroundManual.from_points([p[0] for p in pts], [p[1] for p in pts],
                                          curve=curve)
    s = rx.Structure(phases=[phase(CASES[case], start=True)])
    s.phases[0].scale.value = 1.1 * k
    S = rx.Stage
    plan = rx.RefinementPlan(stages=[
        S("scale", ["phases.*.scale", "instrument.background.*"]),
        S("cell", ["phases.*.cell.*"]), S("biso", ["phases.*.atoms.*.biso"])])
    ref = rx.Refinement(s, instrument(bkg), history=False)
    if mode == "held":
        ref.hold("instrument.background.h*")
    return ref.fit(data, plan=plan, telemetry=False)


def main():
    out = Path(sys.argv[2])
    cases = sys.argv[3].split(",") if len(sys.argv) > 3 else list(CASES)
    seeds = int(sys.argv[4]) if len(sys.argv) > 4 else 8
    with out.open("w", encoding="utf-8") as fh:
        for case in cases:
            for seed in range(seeds):
                data, k = simulate(case, seed)
                for arm in ARMS:
                    t = time.perf_counter()
                    res = fit(case, data, k, arm)
                    P = {p.path: p for p in res.parameters}
                    row = dict(case=case, seed=seed, arm=arm, rwp=res.statistics.rwp,
                               scale_err=P["phases.0.scale"].value / k - 1,
                               seconds=round(time.perf_counter() - t, 2))
                    for i, lab in enumerate(BISO):
                        b = P[f"phases.0.atoms.{i}.biso"]
                        row[f"{lab}_err"] = b.value - BISO[lab]
                        row[f"{lab}_esd"] = b.stderr
                    above = [d for d in res.diagnostics
                             if d.code == "BACKGROUND_POINT_ABOVE_DATA"]
                    row["points_above"] = len(above[0].where) if above else 0
                    row["held_reported"] = any(d.code == "BACKGROUND_POINTS_HELD"
                                               for d in res.diagnostics)
                    fh.write(json.dumps(row) + "\n")
                    fh.flush()


if __name__ == "__main__":
    main()
