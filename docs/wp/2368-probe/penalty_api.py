"""``fit(pawley_intensity_penalty=w)`` on simulated patterns: the background, the net
intensity, and whether the esds cover the truth over many noise seeds.

python penalty_api.py ROOT OUT.json CASE[,CASE...] SEEDS WORKERS [w]

Two structures the WP had not used, named before the first run: COD 1567181
(P 2_1/a, 1206 A^3, C H N O) and COD 4003235 (C 2 c b, 4118 A^3, a lead iodide hybrid),
at `background_band.py`'s "crowded" and "tall peaks" settings; and its "few peaks" (LaB6),
which every earlier number of the WP already used.  Everything else is that script's:
0.7 A, 3-32 deg, Poisson counts over a known background, a start 300 ppm off in the cell
and 30 % low in the width, 13 Chebyshev terms.  Three arms: no penalty, the penalty, and
the true background held, which is the best any background can do.
"""
import json
import multiprocessing as mp
import sys
from concurrent.futures import ProcessPoolExecutor

ARGS = sys.argv[1:]
sys.argv = sys.argv[:2]

import background_band as B  # noqa: E402
import numpy as np  # noqa: E402

import rietx as rx  # noqa: E402
from rietx.crystallography.cif import structure_from_cif  # noqa: E402

LARGE = B.phase
FILES = {"organic": "cod_1567181.cif", "hybrid": "cod_4003235.cif"}
for kind in FILES:
    B.CASES[f"{kind} crowded"] = (kind, 0.30, 5, 200)
    B.CASES[f"{kind} tall"] = (kind, 0.30, 50, 200)


def phase(kind, strain, drift=0.0):
    if kind not in FILES:
        return LARGE(kind, strain, drift)
    p = structure_from_cif(B.ROOT / "tests" / "data" / FILES[kind]).phases[0]
    for n in "abc":
        getattr(p.cell, n).value *= 1 + drift
    p.scale = rx.Parameter(value=1.0, min=0.0)
    p.lor_size = rx.Parameter(value=0.03, min=0.0)
    p.lor_strain = rx.Parameter(value=strain, min=0.0)
    return p


B.phase = phase
PLAN = rx.RefinementPlan(stages=[
    rx.Stage("bkg", ["instrument.background.*"]), rx.Stage("cell", ["phases.*.cell.*"]),
    rx.Stage("width", ["phases.*.lor_size", "phases.*.lor_strain"])])


def truth(name, data, b):
    """The noiseless Bragg curve, and each reflection's integrated intensity."""
    kind, strain, ratio, level = B.CASES[name]
    ref = rx.Refinement(rx.Structure(phases=[phase(kind, strain)]),
                        B.instrument(B.BackgroundChebyshev.with_terms(1, vary=False)),
                        history=False)
    res = ref.evaluate(data)
    peaks = np.asarray(res.y_calc) - np.asarray(res.y_background)
    k = ratio * level / peaks.max()
    return peaks * k, {(r.h, r.k, r.l): r.intensity * k for r in ref.reflection_table(data)}


def fit(name, data, bkg, w=None):
    kind, strain, _, _ = B.CASES[name]
    ref = rx.Refinement(rx.Structure(phases=[phase(kind, 0.7 * strain, drift=3e-4)]),
                        B.instrument(bkg), history=False)
    return ref, ref.fit(data, mode="pawley", plan=PLAN, telemetry=False,
                        pawley_intensity_penalty=w)


def measure(name, ref, res, b, peaks, area):
    tt = np.asarray(res.two_theta)
    yb, net = np.asarray(res.y_background), np.asarray(res.y_calc) - np.asarray(res.y_background)
    bt = np.interp(tt, B.TT, b)
    # the last peak width of channels, where a reflection past the data's end reaches in
    end, mid, last = tt >= 29, (tt >= 15) & (tt < 29), tt >= tt[-1] - 0.15
    cell, par = phase(*B.CASES[name][:2]).cell, {p.path: p for p in res.parameters}
    z = {}
    for n in ("a", "b", "c", "beta"):
        p = par.get(f"phases.0.cell.{n}")
        if p is not None and p.stderr:
            z[n] = (p.value - getattr(cell, n).value) / p.stderr
    # each reflection's area, its esd through the same factor, against the truth's
    state = ref.snapshot().reflections[0]
    rows = {(r.h, r.k, r.l): r for r in ref.reflection_table()}
    got = []
    for hkl, i, e in zip(state.hkl, state.intensity, state.stderr, strict=True):
        r = rows.get(tuple(hkl[:3]))
        if r is None or r.intensity is None or r.merged_group is not None or not np.isfinite(e):
            continue
        if not i > 1e-3 * e:        # on its zero bound: no factor, and no two-sided esd
            continue
        t = area[tuple(hkl[:3])]
        got.append((r.two_theta, (r.intensity - t) / (e * r.intensity / i),
                    r.intensity, t))
    # each overlap group's sum, which is what such a fit measures (`overlap_groups`)
    unit = {tuple(h[:3]): i / rows[tuple(h[:3])].intensity
            for h, i in zip(state.hkl, state.intensity, strict=True)
            if tuple(h[:3]) in rows and rows[tuple(h[:3])].intensity}
    groups = []
    for g in res.overlap_groups:
        members = [tuple(h[:3]) for h in g.hkl]
        k = [unit[h] for h in members if h in unit]
        if not k or not g.stderr or any(h not in rows for h in members):
            continue
        t = float(np.median(k)) * sum(area[h] for h in members)
        groups.append((float(np.mean([rows[h].two_theta for h in members])),
                       (g.intensity - t) / g.stderr, g.intensity, t, max(k) / min(k)))
    return dict(rwp=100 * res.statistics.rwp, status=res.status, groups=groups,
                bkg_end=100 * float((yb / bt - 1)[end].mean()),
                net_end=100 * float(net[end].sum() / peaks[end].sum() - 1),
                net_mid=100 * float(net[mid].sum() / peaks[mid].sum() - 1),
                net_last=100 * float(net[last].sum() / peaks[last].sum() - 1),
                cell_z=z, n=len(state.hkl), reflections=got,
                strain=par["phases.0.lor_strain"].value if "phases.0.lor_strain" in par else None)


def job(a):
    name, seed, w = a
    data, b = B.simulate(name, seed)
    peaks, area = truth(name, data, b)
    out = {}
    for arm, kw in (("no penalty", dict(bkg=B.cheb(13, data))),
                    (f"penalty {w:g}", dict(bkg=B.cheb(13, data), w=w)),
                    ("true background", dict(bkg=B.held(b)))):
        out[arm] = measure(name, *fit(name, data, **kw), b, peaks, area)
    return name, seed, out


def summary(rows):
    for name in dict.fromkeys(r[0] for r in rows):
        mine = [r[2] for r in rows if r[0] == name]
        for arm in mine[0]:
            v = [m[arm] for m in mine]
            z = np.array([x for m in v for x in m["cell_z"].values()])
            refl = np.array([(t, zz) for m in v for t, zz, _, _ in m["reflections"]])
            med = {k: np.median([m[k] for m in v]) for k in ("bkg_end", "net_end", "net_mid", "net_last", "rwp")}
            line = (f"{name:16s}{arm:16s}{len(v):3d} seeds  Rwp {med['rwp']:5.2f}  background end "
                    f"{med['bkg_end']:+5.0f}%  net intensity end {med['net_end']:+5.0f}% mid "
                    f"{med['net_mid']:+5.0f}% last 0.15 deg {med['net_last']:+5.0f}%  cell |z| median {np.median(abs(z)):.2f} worst "
                    f"{abs(z).max():.1f} inside 1/2 esd {100*np.mean(abs(z)<1):.0f}/{100*np.mean(abs(z)<2):.0f}%")
            for lo, hi in ((3, 15), (15, 29), (29, 32)):
                q = refl[(refl[:, 0] >= lo) & (refl[:, 0] < hi), 1]
                line += (f"  I {lo}-{hi} deg: {100*np.mean(abs(q)<1):.0f}/{100*np.mean(abs(q)<2):.0f}%"
                         f" mean z {q.mean():+.2f}" if len(q) else f"  I {lo}-{hi}: none")
            g = np.array([(q[0], q[1]) for m in v for q in m["groups"]])
            for lo, hi in ((3, 15), (15, 29), (29, 32)):
                q = g[(g[:, 0] >= lo) & (g[:, 0] < hi), 1] if len(g) else g
                line += (f"  group sums {lo}-{hi} deg: {100*np.mean(abs(q)<1):.0f}/"
                         f"{100*np.mean(abs(q)<2):.0f}% mean z {q.mean():+.2f}" if len(q) else "")
            print(line, flush=True)
        paired(name, mine)


def paired(name, mine):
    """The penalised fit's group sums with the free fit's esds, last 3 deg, on the groups
    both fits made of the same reflections (one true sum)."""
    free, under, _ = mine[0]
    n, z = 0, []
    for m in mine:
        esd = {round(t, 9): (i - t) / zz for _, zz, i, t, _ in m[free]["groups"]}
        for tt, _, i, t, _ in m[under]["groups"]:
            n += tt >= 29
            if tt >= 29 and round(t, 9) in esd:
                z.append((i - t) / esd[round(t, 9)])
    if z:
        print(f"{name:16s}penalised sums, free fit's esds, 29-32 deg: {len(z)} of {n} groups, "
              f"inside 1/2 esd {100*np.mean(np.abs(z) < 1):.0f}/{100*np.mean(np.abs(z) < 2):.0f}%, "
              f"worst {np.max(np.abs(z)):.2f}", flush=True)


if __name__ == "__main__":
    _, out, cases, seeds, workers = ARGS[:5]
    w = float(ARGS[5]) if len(ARGS) > 5 else 0.3
    jobs = [(c, s, w) for s in range(1, int(seeds) + 1) for c in cases.split(",")]
    with ProcessPoolExecutor(int(workers), mp_context=mp.get_context("spawn")) as ex:
        rows = list(ex.map(job, jobs))
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(rows, fh)
    summary(rows)
