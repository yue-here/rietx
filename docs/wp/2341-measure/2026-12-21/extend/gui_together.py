"""Together (flags, ordered), Together as it was (one stage) and Staged, from one start."""
import sys, time, pathlib, tempfile, warnings, os
warnings.filterwarnings("ignore"); sys.path.insert(0, os.getcwd())
import rietx as rx
from rietx.gui.session import GuiSession, GuiError
from tests.test_project import _write_xye
from tests.test_refine_synthetic import perturbed_models, synthesize

def make(tag, tmp, start):
    s, i, pat = start()
    root = tmp / f"{tag}.rex"
    p = rx.Project.create(root, pattern=pat, structure=s, instrument=i)
    return GuiSession(p, state_dir=tmp / "state"), p

def run(sess, body):
    t = time.perf_counter()
    try: sess.run(body)
    except GuiError as e: return {"refused": str(e)[:400]}
    while sess.run_state()["state"] != "idle": time.sleep(.02)
    r = sess.run_state()["run"]
    return {"status": r["status"], "rwp": r["rwp"], "stages": r.get("completed_stages"),
            "err": (r.get("error") or {}).get("message", "")[:400], "s": round(time.perf_counter()-t, 1)}

tmp = pathlib.Path(tempfile.mkdtemp())
xye = _write_xye(tmp / "s.xye", synthesize())
def synth():
    s, i = perturbed_models(); return s, i, xye
plan = rx.PLAN_PRESETS["mccusker_default"] if hasattr(rx, "PLAN_PRESETS") else None
ref_sess, ref_p = make("plan", tmp, synth)
a = run(ref_sess, {"kind": "fit"}); print("staged  ", a)
free = [r.path for r in ref_p.parameters() if r.free]; print(len(free), "free after the plan")
for tag, body in (("together", {"kind": "fit", "ticked": True}),
                  ("onestage", {"kind": "stage", "stage": {"name": "cycle", "turn_on": []}})):
    sess, p = make(tag, tmp, synth)
    print(tag, "nothing ticked:", run(sess, body))
    sess.params_patch({"vary": {f: True for f in free}}) if hasattr(sess, "params_patch") else print([n for n in dir(sess) if "param" in n])
    print(tag, run(sess, body)); print(tag, "again", run(sess, body))
sess, p = make("hand", tmp, synth)
sess.params_patch({"vary": {"phases.0.atoms.0.occ": True}})
print("hand tick + staged", run(sess, {"kind": "fit"}))
print("resolve set_aside", sess.plan_resolve().get("set_aside") if hasattr(sess, "plan_resolve") else [n for n in dir(sess) if "plan" in n])
print("then together", run(sess, {"kind": "fit", "ticked": True}))
