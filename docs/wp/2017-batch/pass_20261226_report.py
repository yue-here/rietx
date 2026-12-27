"""WP-2017, 2026-12-26: the report's gates and the K-beta screen's numbers, halved and doubled.

These numbers move no fitted value.  They decide what a report or ``diagnose`` says.

``gates``: five converged standards of ``rietx compare`` (CPD corundum and fluorite, NIST SRM
660c, GSAS-II fluorapatite, 11-BM NAC; development data).  One known error at a time is planted
in the model without a refit, and ``build_report`` reads the pattern again.  An arm changes one
number in the source as its module loads (``pass_20261226._Rewrite``).  Counted per arm: the
reports that abstain, the reports whose list holds the planted cause (and holds it first), and
the other actions listed.

``ghosts``: the fitted peak lists of 18 Cu patterns.  The CPD round robin's 16 and SRM 660c are
monochromated, so no K-beta line reaches the detector; FAP's optics are not on record.  Counted: the most parents any
of 199 made-up wavelengths gathers (the bar is ``GHOST_MIN_PARENTS`` = 5), the most the real
K-beta gathers, and the least it gathers once a K-beta image of a tenth and of 0.14 of each
line, which is an unfiltered tube's, is added to the list, each image off its place by one
draw of its parent's position esd.

    .venv/bin/python docs/wp/2017-batch/pass_20261226_report.py          # both, resumes
    .venv/bin/python docs/wp/2017-batch/pass_20261226_report.py summary
"""

from __future__ import annotations

import ast
import copy
import importlib
import json
import os
import pickle
import subprocess
import sys
import warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pass_20261226 as p  # noqa: E402

JSONL = p.RAW / "report.jsonl"
SUMMARY = HERE / "pass_20261226_report_summary.md"
S = "rietx.report.schemas."
D = "rietx.background.diagnostics."
GATES = {S + "VALIDITY_RADIUS_FWHM": (0.2, 0.8), S + "MIN_REGION_R2": (0.25, 0.75),
         S + "MIN_REGION_CHI2_RED": (0.75, 3.0), S + "MAX_GRAM_CONDITION": (5e3, 2e4),
         S + "MIN_COEF_SIGNIFICANCE": (1.5, 6.0), S + "SEPARABILITY_MIN_SS_RATIO": (1.0, 4.0),
         S + "MATURITY_MAX_RWP": (0.175, 0.7), S + "MATURITY_MIN_MISFIT_SHARE": (0.1, 0.4),
         S + "MATURITY_MIN_EXPLAINED_FRACTION": (0.2, 0.8)}
GHOSTS = {D + "GHOST_TOL_DEG": (0.075, 0.3), D + "GHOST_MATCH_K": (1.5, 6.0),
          D + "GHOST_N_PARENTS": (4, 16), D + "GHOST_RATIO_RANGE": ((0.0025, 0.25), (0.01, 0.25)),
          D + "GHOST_RATIO_TOL": (1.0, 4.0), D + "GHOST_ESD_MAX_DEG": (0.075, 0.3)}
STANDARDS = ("corundum", "fluorite", "srm660c", "fap", "nac")
#: planted error -> (sizes, the actions that name it)
FAULTS = {
    "none": ((0,), ()),
    "zero": ((0.05, 0.2, 0.6), ("refine_zero_shift",)),
    "cell": ((0.05, 0.2, 0.6), ("refine_cell",)),
    "width": ((0.1, 0.5), ("refine_sample_size_broadening", "refine_profile_widths")),
    "biso": ((0.3, 1.5), ("refine_biso",)),
    "scale": ((0.9, 0.5), ("refine_scale",)),
    "texture": ((0.85, 0.6), ("refine_preferred_orientation",)),
}


def _base(key: str):
    path = p.RAW / f"standard_{key}.pkl"
    if not path.exists():
        import rietx as rx
        from rietx.viz import compare as c

        inp = c.STANDARD_BY_KEY[key].build(c.default_data_dir())
        kw = {"two_theta_limits": inp.two_theta_limits} if inp.two_theta_limits else {}
        data = inp.data.crop(*inp.two_theta_limits) if inp.two_theta_limits else inp.data
        ref = rx.Refinement(inp.structure, inp.instrument, history=False)
        ref.fit(inp.data, plan=inp.plan, **kw)
        path.write_bytes(pickle.dumps((ref.fitted_structure, ref.fitted_instrument, data)))
    return pickle.loads(path.read_bytes())


def _plant(st, ins, fault: str, size: float, fwhm: float, mid: float) -> None:
    import numpy as np

    import rietx as rx
    from rietx.schemas.structure import PreferredOrientation

    phase = st.phases[0]
    if fault == "zero":
        ins.zero_shift.value += size * fwhm
    elif fault == "cell":
        x = size * fwhm * np.pi / 180 / (2 * np.tan(np.radians(mid / 2)))
        for name in ("a", "b", "c"):
            getattr(phase.cell, name).value *= 1 + x
    elif fault == "width":
        phase.lor_size.value += size * fwhm
    elif fault == "biso":
        for atom in phase.atoms:
            atom.biso.value += size
    elif fault == "scale":
        phase.scale.value *= size
    elif fault == "texture":
        cubic = abs(phase.cell.a.value - phase.cell.c.value) < 1e-9
        phase.preferred_orientation = PreferredOrientation(
            axis=(1, 1, 1) if cubic else (0, 0, 1), r=rx.Parameter(value=size))


def _gates() -> list[dict]:
    import numpy as np

    from rietx.report import build_report
    from tests.test_fitreport_layers import _result_for

    def report(st, ins, data):
        res, model, values = _result_for(st, ins, data)
        return build_report(res, model=model, values=values, structure=st, instrument=ins)

    out = []
    for key in STANDARDS:
        st0, ins0, data = _base(key)
        att = [a for a in report(st0, ins0, data).attribution if a.mean_fwhm > 0]
        fwhm = float(np.median([a.mean_fwhm for a in att]))
        mid = float(np.median([a.mean_two_theta for a in att]))
        for fault, (sizes, causes) in FAULTS.items():
            for size in sizes:
                st, ins = copy.deepcopy(st0), copy.deepcopy(ins0)
                _plant(st, ins, fault, size, fwhm, mid)
                rep = report(st, ins, data)
                active = [a.kind for a in rep.suggested_actions if a.active]
                out.append({"standard": key, "fault": fault, "size": size,
                            "abstained": str(rep.abstained_kind or ""), "actions": active,
                            "hit": any(a in causes for a in active),
                            "first": bool(active) and active[0] in causes,
                            "others": len([a for a in active if a not in causes])})
    return out


def _peak_lists() -> dict:
    path = p.RAW / "peak_lists.pkl"
    if not path.exists():
        import numpy as np

        import rietx as rx
        from rietx.indexing.pick import pick_peaks
        from tests import test_window_domain as w
        from tests.test_acceptance_qpa_roundrobin import DATA

        patterns = {f.stem: rx.read_pattern(f) for f in sorted(DATA.glob("*.prn"))}
        patterns |= {name: w._protocol(name)[0] for name in ("lab6", "fap")}
        ins = rx.Instrument.bragg_brentano(radiation="CuKa")
        lists = {}
        for name, data in patterns.items():
            peaks = pick_peaks(data, ins).peaks
            tt = np.asarray(data.two_theta, dtype=float)
            lists[name] = (np.array([q.two_theta for q in peaks]),
                           np.array([q.intensity for q in peaks]),
                           np.array([q.two_theta_esd for q in peaks]),
                           (float(tt[0]), float(tt[-1])))
        path.write_bytes(pickle.dumps(lists))
    return pickle.loads(path.read_bytes())


def _ghosts() -> list[dict]:
    import numpy as np

    from rietx.background import diagnostics as d

    lam = 1.54056
    ratio = d._KBETA[d.identify_anode(lam)] / lam
    out = []
    rng = np.random.default_rng(20261226)
    for name, (tt, inten, esd, (lo, hi)) in _peak_lists().items():
        def support(tt, inten, esd, r, lo=lo, hi=hi):
            cands, _ = d._ghost_candidates(tt, inten, esd, None, r, lo, hi,
                                           tol_deg=d.GHOST_TOL_DEG, k_sigma=d.GHOST_MATCH_K)
            return d._ghost_consensus(cands)[0]

        ratios = d._ghost_control_ratios(tt, inten, esd, lam, k=199, span=(0.80, 1.0),
                                         tol_deg=d.GHOST_TOL_DEG, k_sigma=d.GHOST_MATCH_K)
        row = {"pattern": name, "n_peaks": len(tt), "real": support(tt, inten, esd, ratio),
               "control": max((support(tt, inten, esd, float(r)) for r in ratios), default=0)}
        for leak in (0.10, 0.14):
            ghost = 2 * np.degrees(np.arcsin(np.sin(np.radians(tt / 2)) * ratio))
            keep = (ghost > lo) & (ghost < hi) & np.isfinite(esd) & (esd < 0.15)
            ghost = ghost + rng.normal(size=len(tt)) * np.where(keep, esd, 0.0)
            row[f"leak_{leak}"] = support(np.r_[tt, ghost[keep]], np.r_[inten, leak * inten[keep]],
                                          np.r_[esd, esd[keep]], ratio)
        out.append(row)
    return out


def one(constant: str, value) -> None:
    os.environ.setdefault("RIETX_TELEMETRY", "0")
    os.environ.setdefault("MPLBACKEND", "Agg")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ["RIETX_COMPILED_THREADS"] = "1"
    sys.path.insert(0, str(p.ROOT))
    if constant in GATES or constant in GHOSTS:
        module, _, name = constant.rpartition(".")
        rewrite = p._Rewrite(module, name, value)
        sys.meta_path.insert(0, rewrite)
        importlib.import_module(module)
        assert rewrite.done == 1, (constant, rewrite.done)
        assert getattr(sys.modules[module], name) == value
    warnings.simplefilter("ignore")
    out = {"constant": constant, "value": value}
    if constant == "shipped" or constant in GATES:
        out["gates"] = _gates()
    if constant == "shipped" or constant in GHOSTS:
        out["ghosts"] = _ghosts()
    print("ROW " + json.dumps(out), flush=True)


def _run(task) -> None:
    constant, value = task
    out = subprocess.run([sys.executable, __file__, "one", constant, repr(value)],
                         capture_output=True, text=True, encoding="utf-8")
    rows = [line[4:] for line in out.stdout.splitlines() if line.startswith("ROW ")]
    with JSONL.open("a", encoding="utf-8", newline="\n") as f:
        f.writelines(r + "\n" for r in rows)
    print(constant, value, len(rows), "" if rows else out.stderr[-600:], flush=True)


def _load() -> list[dict]:
    if not JSONL.exists():
        return []
    return [json.loads(line) for line in JSONL.read_text(encoding="utf-8").splitlines()]


def sweep() -> None:
    p.RAW.mkdir(parents=True, exist_ok=True)
    seen = {r["constant"] + repr(r["value"]).replace("[", "(").replace("]", ")") for r in _load()}
    if "shippedNone" not in seen:
        _run(("shipped", None))         # writes the fits and peak lists every arm reads
    tasks = [(c, v) for c, vs in {**GATES, **GHOSTS}.items() for v in vs]
    with ThreadPoolExecutor(p.WORKERS) as pool:
        list(pool.map(_run, [t for t in tasks if t[0] + repr(t[1]) not in seen]))


def summary() -> None:
    lines = ["# WP-2017, 2026-12-26: the report's gates and the K-beta screen", "",
             "Written by `pass_20261226_report.py summary`; its docstring says what is counted.", "",
             "## Gates", "",
             "| Number | Value | Abstains | Cause listed | first | Others listed "
             "| Reports whose list changed |", "|---" * 7 + "|"]
    rows = _load()
    shipped = next(r for r in rows if r["constant"] == "shipped")
    key = {(g["standard"], g["fault"], g["size"]): g["actions"] for g in shipped["gates"]}
    for r in rows:
        g = r.get("gates")
        if g:
            planted = [x for x in g if x["fault"] != "none"]
            changed = sum(x["actions"] != key[(x["standard"], x["fault"], x["size"])] for x in g)
            lines.append(f"| `{r['constant'].removeprefix('rietx.')}` | {r['value']} | "
                         f"{sum(bool(x['abstained']) for x in g)} of {len(g)} | "
                         f"{sum(x['hit'] for x in planted)} of {len(planted)} | "
                         f"{sum(x['first'] for x in planted)} | {sum(x['others'] for x in g)} | "
                         f"{changed} |")
    lines += ["", "## Ghosts", "",
              "| Number | Value | Made-up wavelength, most parents | Real K-beta, most "
              "| Leak 0.10, least | Leak 0.14, least | Leak 0.14 found, of 18 |",
              "|---" * 7 + "|"]
    for r in rows:
        g = r.get("ghosts")
        if g:
            lines.append(f"| `{r['constant'].removeprefix('rietx.')}` | {r['value']} | "
                         f"{max(x['control'] for x in g)} | {max(x['real'] for x in g)} | "
                         f"{min(x['leak_0.1'] for x in g)} | {min(x['leak_0.14'] for x in g)} | "
                         f"{sum(x['leak_0.14'] >= 5 for x in g)} |")
    SUMMARY.write_bytes(("\n".join(lines) + "\n").encode())
    print("\n".join(lines))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "one":
        one(sys.argv[2], ast.literal_eval(sys.argv[3]) if len(sys.argv) > 3 else None)
    elif len(sys.argv) > 1 and sys.argv[1] == "summary":
        summary()
    else:
        sweep()
