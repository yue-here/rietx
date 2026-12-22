"""WP-2350: does the summary's "next:" line help on GSAS-II's SeqRefine CuCr2O4 ramp?

For each 11-BM frame: scale, background, cell, zero shift and CuCr2O4's Biso and coordinates are
fitted, then the printed line is read, isotropic Lorentzian strain is freed, and the line is read
again. A second fit frees all six Stephens coefficients in place of the isotropic term. On three
frames the line's advice on one Stephens coefficient is followed, seeded and unseeded.

    PYTHONPATH=src python docs/wp/2350-measure/probe_ramp.py $PWD OH_00 OH_26 OH_53
"""
import sys, importlib.util, warnings, os, json
os.environ["RIETX_TELEMETRY"]="0"; warnings.simplefilter("ignore")
R=sys.argv[1]; frames=sys.argv[2:]
spec=importlib.util.spec_from_file_location("ramp",R+"/docs/wp/2081-batch/measure_real_ramp.py"); ramp=importlib.util.module_from_spec(spec); spec.loader.exec_module(ramp)
import numpy as np, rietx as rx
assert rx.__file__.startswith(R)
from rietx.schemas.structure import StephensStrain
def W(r): return float(np.sum(((np.asarray(r.y_obs)-np.asarray(r.y_calc))/np.asarray(r.sig()))**2))
base=rx.RefinementPlan(stages=[rx.Stage("scale_bkg",["phases.*.scale","instrument.background.*"]),
  rx.Stage("cell",["phases.*.cell.*","instrument.zero_shift"]),
  rx.Stage("biso",["phases.0.atoms.*.biso","phases.0.atoms.*.dof.*"])])
for f in frames:
    data=rx.read_pattern(ramp.DATA/f"{f}.fxye"); T=ramp.temperature(ramp.DATA/f"{f}.fxye")
    def start(blk):
        s,i=ramp.models()
        if blk: s.phases[0].microstrain=StephensStrain()
        q=rx.Refinement(s,i); q.fit(data,plan=base); return q
    q=start(False); l0=q._next_parameter_line().strip()
    iso=q.run_stage(data,rx.Stage("iso",["phases.0.lor_strain"])); l1=q._next_parameter_line().strip()
    p=start(True); ani=p.run_stage(data,rx.Stage("ani",["phases.0.microstrain.dof.*"],strain_seed=1000.0))
    print(f"{f} T {T:.1f} iso {W(iso):.0f} rwp {iso.statistics.rwp:.4f} | aniso {W(ani):.0f} rwp {ani.statistics.rwp:.4f} {ani.status}\n   line0 {l0}\n   line1 {l1}",flush=True)
    if f in("OH_00","OH_26","OH_53"):
        for name,kw in (("strain_seed",{"strain_seed":1000.0}),("no seed",{}),("strain_seed 200",{"strain_seed":200.0})):
            z=start(True); a=z.run_stage(data,rx.Stage("y",["instrument.profile.y"])); sg=z.suggest(data)
            g=next((g for g in sg.groups if "microstrain" in g.members[0].path),None)
            b=z.run_stage(data,rx.Stage("d",[g.members[0].path],**kw))
            print(f"   block line {g.members[0].path} {name}: predicted {g.gain:.0f} real {W(a)-W(b):.0f} {b.status}",flush=True)
