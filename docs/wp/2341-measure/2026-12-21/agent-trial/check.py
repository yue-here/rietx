"""What each trial's saved results refined, against what the four steps asked."""
import fnmatch, json, pathlib, sys
BASE = ["phases.0.scale", "instrument.background.*", "phases.0.cell.*"]
W = ["instrument.profile.[uvwxy]"]
want = {1: BASE, 2: BASE + W + ["instrument.zero_shift"], 3: BASE + W + ["phases.0.atoms.*.biso"]}
want[4] = want[3] + ["phases.1.scale", "phases.1.cell.*"]
for d in ("a1", "a2", "b1", "b2"):
    for k, globs in want.items():
        f = pathlib.Path(__file__).parent / d / f"step{k}.json"
        if not f.exists(): print(d, k, "MISSING"); continue
        r = json.loads(f.read_text()); rows = r["parameters"]
        free = {p["path"] for p in rows if p["vary"]}
        extra = sorted(p for p in free if not any(fnmatch.fnmatch(p, g) for g in globs))
        absent = [g for g in globs if not fnmatch.filter(free, g)]
        z = next((p["value"] for p in rows if p["path"] == "instrument.zero_shift"), None)
        print(d, k, "ok " if not extra and not absent else "BAD", len(free), f"Rwp {r['statistics']['rwp']:.4f}", r["status"], "zero", z, "extra", extra[:6], "missing", absent)
