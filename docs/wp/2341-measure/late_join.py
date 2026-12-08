"""Where a parameter the caller set to refine joins a staged plan.

Three rules, each emulated by editing the plan's stage list, since the
three-valued switch does not exist yet:

  stage one   the extra globs are freed with the plan's first stage
  own place   each extra family gets its own stage where the standard order
              (RefinementPlan.mccusker_structural) puts it
  last stage  every extra is freed together in one stage after the plan's last

Same model, same start, same final free set in all three.  Each row's "worst"
column compares the run with the "own place" run from the same start, so the
"own place" rows read 0.00 by construction.  The "against its shipped-start
run" lines compare each rough start's "own place" run with the shipped
start's.  The WP's reference (the three rules' common answer from the shipped
start) is reached through those two comparisons.

worst() looks only at paths both runs report, so a row that leaves
RefinementResult.parameters in one run (a held phase, WP-1999) is not counted.
It also compares coordinate DOF rows, which CLAUDE.md says a judgement across
fits should skip; no reported worst path is one.

Run from the repository root (it imports from examples/).
"""
import dataclasses
import sys
import time
import warnings

sys.path.insert(0, "examples")
warnings.simplefilter("ignore")

import rietx as rx  # noqa: E402
import srm660c_lab  # noqa: E402
from rietx.examples import examples_dir  # noqa: E402

S = rx.Stage
SCALE_BKG = S("scale_bkg", ["phases.*.scale", "instrument.background.*"])
ZERO = S("zero", ["instrument.zero_shift"])
ZERO_DISP = S("zero_disp", ["instrument.zero_shift",
                            "instrument.geometry.sample_displacement"])
CELL = S("cell", ["phases.*.cell.*"])
PROFILE_W = S("profile_w", ["instrument.profile.w"])
PROFILE = S("profile", ["instrument.profile.u", "instrument.profile.v",
                        "instrument.profile.x", "instrument.profile.y"])
COORDS = S("coordinates", ["phases.*.atoms.*.dof.*"])
BISO = S("biso", ["phases.*.atoms.*.biso"])


def copy(stage):
    return dataclasses.replace(stage, turn_on=list(stage.turn_on),
                               turn_off=list(stage.turn_off))


def plans(base, extras, after):
    """The three variants.  ``after`` is the base stage name the extras'
    own stages follow; None appends them."""
    globs = [g for e in extras for g in e.turn_on]
    one = [copy(s) for s in base]
    one[0] = dataclasses.replace(one[0], turn_on=list(one[0].turn_on) + globs)
    own = [copy(s) for s in base]
    at = len(own) if after is None else [s.name for s in own].index(after) + 1
    own[at:at] = [copy(e) for e in extras]
    last = [copy(s) for s in base] + [S("extras", globs)]
    return {"own place": own, "stage one": one, "last stage": last}


def table_of(res):
    return {p.path: (p.value, p.stderr) for p in res.parameters}


def worst(res, ref):
    """Largest |difference| in units of the reference run's esd, and its path."""
    a, b = table_of(res), table_of(ref)
    out = (0.0, "")
    for path, (v, _) in a.items():
        if path in b and b[path][1]:
            d = abs(v - b[path][0]) / b[path][1]
            if d > out[0]:
                out = (d, path)
    return out


def run(case, build, data, base, extras, after, limits, starts):
    shipped_ref = None
    for start_name, cell_factor in starts:
        ref_result = None
        for kind, stages in plans(base, extras, after).items():
            structure, instrument = build()
            for phase in structure.phases:
                for ax in "abc":
                    getattr(phase.cell, ax).value *= cell_factor
            ref = rx.Refinement(structure, instrument)
            t = time.perf_counter()
            try:
                res = ref.fit(data, plan=rx.RefinementPlan(stages=stages),
                              two_theta_limits=limits, telemetry=False)
            except Exception as exc:
                print(f"{case:22s} {start_name:8s} {kind:10s} RAISED "
                      f"{type(exc).__name__}: {str(exc)[:80]}", flush=True)
                continue
            dt = time.perf_counter() - t
            if kind == "own place":
                ref_result = res
                if shipped_ref is None:
                    shipped_ref = res
                else:
                    # the reference itself: does it land where the shipped start did?
                    d0, path0 = worst(res, shipped_ref)
                    print(f"{case:22s} {start_name:8s} own place against its shipped-start "
                          f"run: worst {d0:.2f} esd {path0}", flush=True)
            nfev = sum(s.n_iterations for s in res.stages)
            errs = sorted({d.code for d in res.diagnostics if d.level == "error"})
            d, path = worst(res, ref_result) if ref_result is not None else (float("nan"), "")
            print(f"{case:22s} {start_name:8s} {kind:10s} {res.status:9s} "
                  f"Rwp {res.statistics.rwp:.4f} nfev {nfev:4d} {dt:5.1f}s "
                  f"worst {d:8.2f} esd {path} {errs}", flush=True)


def nac(two_phase):
    def build():
        s = rx.Structure.from_cif(examples_dir() / "cod_1000236.cif")
        s.phases[0].name = "NAC"
        if two_phase:
            def site(label, species, xyz, biso):
                x, y, z = (rx.Parameter(value=v) for v in xyz)
                return rx.Atom(label=label, species=species, x=x, y=y, z=z,
                               biso=rx.Parameter(value=biso, min=0.0, max=25.0))
            s.phases.append(rx.Phase(
                name="CaF2", space_group="F m -3 m", cell=rx.Cell.cubic(5.4631),
                atoms=[site("Ca", "Ca2+", (0, 0, 0), 0.6),
                       site("F", "F1-", (0.25, 0.25, 0.25), 0.9)]))
        i = rx.Instrument.debye_scherrer(wavelength=0.4139090)
        i.profile.w.value = 2e-5
        i.profile.x.value = 2e-3
        i.background = rx.BackgroundChebyshev.with_terms(6)
        return s, i
    return build


def fap():
    s = rx.Structure.from_cif(examples_dir() / "fluorapatite.cif")
    i = rx.Instrument.bragg_brentano(radiation="CuKa")
    i.background = rx.BackgroundChebyshev.with_terms(6)
    return s, i


nac_data = rx.read_pattern(examples_dir() / "11BM_NAC.fxye")
fap_data = rx.read_pattern(examples_dir() / "FAP.XRA")
lab_data = rx.read_pdcif(srm660c_lab.DATA / "nist_srm660c_100a.cif", block="_meas")
lab_bkg = srm660c_lab.auto_background(lab_data, kind="chebyshev").background


def lab6():
    s, i = srm660c_lab.build_model()
    i.background = lab_bkg.model_copy(deep=True)
    return s, i


SYN = [("shipped", 1.0), ("rough", 1.0005), ("rougher", 1.001)]
LAB = [("shipped", 1.0), ("rough", 1.002), ("rougher", 1.003)]
default = [SCALE_BKG, ZERO, CELL, PROFILE_W, PROFILE]
lab_plan = [SCALE_BKG, ZERO_DISP, CELL, PROFILE_W, PROFILE]

which = sys.argv[1:] or [str(n) for n in range(1, 10)]
if "1" in which:    # extras at the end of the standard order
    run("1 NAC +coords+biso", nac(False), nac_data, default, [COORDS, BISO],
        None, (2, 24), SYN)
if "2" in which:
    run("2 NAC+CaF2 +coords+biso", nac(True), nac_data, default, [COORDS, BISO],
        None, (2, 24), SYN)
if "3" in which:
    run("3 FAP lab +coords+biso", fap, fap_data, lab_plan, [COORDS, BISO],
        None, (15, 130), LAB)
if "4" in which:
    nist = [copy(s) for s in srm660c_lab.nist_protocol_plan().stages if s.name != "biso"]
    run("4 LaB6 lab +biso", lab6, lab_data, nist, [BISO], None, None, LAB)
if "5" in which:    # extras whose own place is mid-plan: the profile
    run("5 NAC+CaF2 +profile", nac(True), nac_data,
        [SCALE_BKG, ZERO, CELL, COORDS, BISO], [PROFILE_W, PROFILE],
        "cell", (2, 24), SYN)
if "6" in which:
    run("6 FAP lab +profile", fap, fap_data,
        [SCALE_BKG, ZERO_DISP, CELL, COORDS, BISO], [PROFILE_W, PROFILE],
        "cell", (15, 130), LAB)
# the adversarial case for a late join: the plan never names the cell (as
# lab_calibrate does not), so under "last stage" the profile and structure
# stages run before the cell has moved
if "7" in which:
    run("7 NAC+CaF2 +zero+cell", nac(True), nac_data,
        [SCALE_BKG, PROFILE_W, PROFILE, COORDS, BISO], [ZERO, CELL],
        "scale_bkg", (2, 24), SYN)
if "8" in which:
    run("8 FAP lab +zero+cell", fap, fap_data,
        [SCALE_BKG, PROFILE_W, PROFILE, COORDS, BISO], [ZERO_DISP, CELL],
        "scale_bkg", (15, 130), LAB)
if "9" in which:
    nist = [copy(s) for s in srm660c_lab.nist_protocol_plan().stages if s.name != "cell"]
    run("9 LaB6 lab +cell", lab6, lab_data, nist, [CELL], "disp", None, LAB)
