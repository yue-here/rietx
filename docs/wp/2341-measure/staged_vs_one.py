"""Staged plan against the same free set in one stage, from the same cold start."""
import sys
import time
import warnings

sys.path.insert(0, "examples")
warnings.simplefilter("ignore")

import rietx as rx  # noqa: E402
import nac_11bm  # noqa: E402
import srm660c_lab  # noqa: E402
from rietx.schemas.instrument import BackgroundChebyshev  # noqa: E402


def one_stage(plan):
    globs = list(dict.fromkeys(g for s in plan.stages for g in s.turn_on))
    return rx.RefinementPlan(stages=[rx.Stage("all_at_once", globs)])


def run(label, build, data, plan, limits=None):
    for kind, p in (("staged", plan), ("one stage", one_stage(plan))):
        structure, instrument = build()
        ref = rx.Refinement(structure, instrument)
        t = time.perf_counter()
        try:
            res = ref.fit(data, plan=p, two_theta_limits=limits, telemetry=False)
        except Exception as exc:  # report, do not hide
            print(f"{label:34s} {kind:9s} RAISED {type(exc).__name__}: {str(exc)[:90]}")
            continue
        dt = time.perf_counter() - t
        nfev = sum(s.n_iterations for s in res.stages)
        cell = next(q for q in res.parameters if q.path == "phases.0.cell.a")
        codes = sorted({d.code for d in res.diagnostics if d.level == "error"})
        print(f"{label:34s} {kind:9s} {res.status:9s} Rwp {res.statistics.rwp:.4f} "
              f"a {cell.value:.6f}({cell.stderr:.6f}) nfev {nfev:4d} {dt:5.1f}s {codes}")


def nac(scale_cell=1.0):
    def build():
        s = rx.Structure.from_cif(str(nac_11bm.DATA / "cod_1000236.cif"))
        for ax in "abc":
            getattr(s.phases[0].cell, ax).value *= scale_cell
        i = rx.Instrument.debye_scherrer(wavelength=nac_11bm.WAVELENGTH)
        i.profile.w.value = 2e-5
        i.profile.x.value = 2e-3
        i.background = BackgroundChebyshev.with_terms(6)
        return s, i
    return build


def lab(bkg, scale_cell=1.0):
    def build():
        s, i = srm660c_lab.build_model()
        for ax in "abc":
            getattr(s.phases[0].cell, ax).value *= scale_cell
        i.background = bkg.model_copy(deep=True)
        return s, i
    return build


nac_data = rx.read_pattern(nac_11bm.DATA / "11BM_NAC.fxye")
nac_plan = rx.RefinementPlan.mccusker_default()
nac_plan.stages.append(rx.Stage("biso", ["phases.*.atoms.*.biso"]))
for f in (1.0, 1.0002, 1.001):
    run(f"NAC 11-BM, cell x{f}", nac(f), nac_data, nac_plan, limits=(2.0, 24.0))

lab_data = rx.read_pdcif(srm660c_lab.DATA / "nist_srm660c_100a.cif", block="_meas")
bkg = srm660c_lab.auto_background(lab_data, kind="chebyshev").background
for f in (1.0, 1.001, 1.003):
    run(f"SRM 660c lab, cell x{f}", lab(bkg, f), lab_data,
        srm660c_lab.nist_protocol_plan())
