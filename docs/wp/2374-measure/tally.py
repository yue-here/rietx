"""Final tally of stage 1's fault run: the first run, the judges' rulings and the
confirming pass, joined per fault.  Writes one compact table for the repository.

usage: tally.py [<out.json>]

A fault's id is its place in the recorded run: `<pr>-<kk>` is the kk-th `survived` row of
that pull request's record, `<pr>-T<n>` its n-th timeout.  The rulings are keyed by it, so
they belong to the recorded run alone.  A fresh run of `inject.py` numbers differently (the
fixed tool records the two import breaks of #1640 as `caught-no-report`).
`results/stage1-faults.json` holds each id beside its path, line and text.
"""
import ast
import collections
import glob
import json
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# The run's records are too large for the repository (about 5 MB): they stay in a local folder.
DATA = os.environ.get("WP2374_DATA", os.path.expanduser("~/rietx-local-data/wp2374"))
RUN = DATA + "/cap40"
CONFIRM = DATA + "/confirm/results.json"
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
COMMIT = "4e4e190eb"  # the evaluation tree: line numbers are its, whatever is checked out
JAX_ONLY = {"2025-05", "2278-01", "2278-02"}  # lines only the jax/torch backends run (judges A, C)
# the same change, or the same effect, reached twice: second -> first
DUPLICATE = {"2011-03": "2011-01", "1482-06": "1482-03", "2202-02": "2202-01"}


def wilson(k, n, z=1.96):
    if not n:
        return (0.0, 100.0)
    p = k / n
    d = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(100 * (mid - half), 1), round(100 * (mid + half), 1)


_funcs = {}


def enclosing(path, line):
    if path not in _funcs:
        spans = []
        source = subprocess.run(["git", "-C", REPO, "show", f"{COMMIT}:{path}"], capture_output=True, check=True)
        for node in ast.walk(ast.parse(source.stdout.decode("utf-8"))):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                spans.append((node.lineno, node.end_lineno, node.name))
        _funcs[path] = spans
    best = None
    for a, b, name in _funcs[path]:
        if a <= line <= b and (best is None or a >= best[0]):
            best = (a, b, name)
    return best[2] if best else "<module>"


rulings = {}
for f in sorted(glob.glob(HERE + "/rulings/rulings-*.json")):
    for r in json.load(open(f, encoding="utf-8")):
        rulings[r["id"]] = r
confirm = {}
if os.path.exists(CONFIRM):
    confirm = {r["id"]: r for r in json.load(open(CONFIRM, encoding="utf-8"))}

rows = []
for f in sorted(glob.glob(RUN + "/pr*.json")):
    j = json.load(open(f, encoding="utf-8"))
    k = t = 0
    for x in j["faults"]:
        fid = None
        if x["outcome"] == "survived":
            k += 1
            fid = f"{j['pr']}-{k:02d}"
        elif x["outcome"] == "timeout":
            t += 1
            fid = f"{j['pr']}-T{t}"
        row = dict(pr=j["pr"], id=fid, path=x["path"], line=x["line"], function=enclosing(x["path"], x["line"]),
                   kind=x["kind"], old=x["old"][:80], new=x["new"][:90], first_run=x["outcome"],
                   tests_run=x.get("ran", 0), catchers=len({t_.split("[")[0] for t_ in x["failed"]}))
        r = rulings.get(fid)
        if j["pr"] == 2286 and x["outcome"] == "survived":
            # ruled by the first session's lead reading the code (WP handover, 2026-12-16)
            real = x["path"].endswith("tail.py") and x["line"] in (380, 437, 452)
            r = dict(verdict="real" if real else "equivalent", effect="value" if real else "none",
                     why_uncaught=("unreached" if x["line"] == 380 else "below_tolerance") if real else "n/a")
        if r:
            row.update(verdict=r["verdict"], effect=r["effect"], why=r["why_uncaught"])
        c = confirm.get(fid)
        if c:
            row.update(confirm=c["outcome"], confirm_ran=c.get("ran", 0), confirm_files=len(c["files"]),
                       confirm_catchers=sorted({t_.split("[")[0] for t_ in c.get("failed", [])})[:6])
        # the final class
        if x["outcome"] in ("caught", "caught-no-report"):
            final = "caught"
        elif x["outcome"] == "uncovered":
            final = "not runnable here (jax/torch line, no test selected)"
        elif fid == "1786-T1":
            final = "caught"  # an endless loop: the run timed out, as CI would
            row["note"] = "endless loop, read from the code; counted as caught"
        elif c and c["outcome"] == "caught":
            final = "caught on the wider selection"
        elif c and c["outcome"] in ("stopped-early", "caught-unchecked"):
            final = "confirming run not settled"
        elif c and c["outcome"] == "no-report" and x.get("ran", 1) == 0:
            final = "caught"  # collection broke: import rietx raises
            row["note"] = "breaks import; the tool recorded it as survived (fixed)"
        elif x["outcome"] == "timeout":
            final = "timeout, not settled" if not c or c["outcome"] == "timeout" else "survived a rerun, not ruled"
        elif fid in JAX_ONLY:
            final = "not runnable here (jax/torch line, no test selected)"
        elif r and r["verdict"] == "equivalent":
            final = "equivalent"
        elif r and r["verdict"] == "uncertain":
            final = "uncertain"
        elif r and r["verdict"] == "real":
            final = "real uncaught: " + ("text" if r["effect"] == "text" else "value or behaviour")
            if fid in DUPLICATE:
                row["duplicate_of"] = DUPLICATE[fid]
        else:
            final = "survived, not ruled"
        row["final"] = final
        rows.append(row)

tot = collections.Counter(r["final"] for r in rows)
print("ALL", len(rows))
for key, n in sorted(tot.items(), key=lambda kv: -kv[1]):
    print(f"  {n:4d}  {key}")
caught = tot["caught"] + tot["caught on the wider selection"]
real = [r for r in rows if r["final"].startswith("real uncaught")]
real_nd = [r for r in real if "duplicate_of" not in r]
val = [r for r in real_nd if r["final"].endswith("behaviour")]
txt = [r for r in real_nd if r["final"].endswith("text")]
unc = tot["uncertain"]
print(f"real uncaught {len(real)} ({len(real_nd)} after merging {len(real) - len(real_nd)} duplicates): "
      f"value/behaviour {len(val)}, text {len(txt)}")
for name, kk in (("all real", len(real_nd)), ("value or behaviour", len(val)), ("all real + uncertain", len(real_nd) + unc)):
    n = caught + len(real_nd) + (unc if name.endswith("uncertain") else 0)
    print(f"  {name}: {kk} of {n} = {100 * kk / n:.1f} %, interval {wilson(kk, n)}")
places = collections.Counter((r["pr"], r["path"], r["function"]) for r in real_nd)
print(f"distinct functions holding a real uncaught fault: {len(places)}; "
      f"value/behaviour only: {len({(r['pr'], r['path'], r['function']) for r in val})}")
for (pr, path, fn), n in sorted(places.items(), key=lambda kv: -kv[1])[:12]:
    print(f"   {n:2d}  #{pr} {path}::{fn}")
why = collections.Counter(r.get("why") for r in real_nd)
print("why uncaught:", dict(why))
print("\nby fault kind: caught / real uncaught (duplicates merged) / share of real faults uncaught")
for kind in sorted({r["kind"] for r in rows}):
    kc = sum(1 for r in rows if r["kind"] == kind and r["final"].startswith("caught"))
    kr = sum(1 for r in real_nd if r["kind"] == kind)
    print(f"  {kind:11s} {kc:4d} / {kr:3d} / {100 * kr / (kc + kr):.1f} %, interval {wilson(kr, kc + kr)}")
print("\nper pull request: caught / real value-behaviour / real text / equivalent / uncertain / other")
for pr in sorted({r["pr"] for r in rows}):
    rr = [r for r in rows if r["pr"] == pr]
    c = collections.Counter(r["final"] for r in rr)
    cg = c["caught"] + c["caught on the wider selection"]
    v = sum(1 for r in rr if r["final"].endswith("behaviour") and "duplicate_of" not in r)
    tx = sum(1 for r in rr if r["final"].endswith("text") and "duplicate_of" not in r)
    other = len(rr) - cg - sum(1 for r in rr if r["final"].startswith("real")) - c["equivalent"] - c["uncertain"]
    n = cg + v + tx
    rate = f"{100 * (v + tx) / n:.0f} %" if n else "-"
    print(f"  #{pr}: {len(rr):3d} faults  {cg:3d} / {v:2d} / {tx:2d} / {c['equivalent']:2d} / {c['uncertain']} / {other}   uncaught {rate}  widened {c['caught on the wider selection']}")
flip = [r for r in rows if r.get("confirm") == "caught" and r.get("verdict") == "equivalent"]
print("ruled equivalent yet caught on the wider selection:", [r["id"] for r in flip])
print("caught on the wider selection:", [(r["id"], r.get("verdict"), r.get("why")) for r in rows if r["final"] == "caught on the wider selection"])
print("confirm pending:", [r["id"] for r in rows if r["id"] and r["id"] not in confirm and r["id"] != "1786-T1"])
if len(sys.argv) > 1:
    with open(sys.argv[1], "w", encoding="utf-8") as out:  # one fault a line, so a diff reads
        out.write('{"tree": "' + COMMIT + '", "totals": ' + json.dumps(dict(tot)) + ', "faults": [\n')
        # a fault the first run caught keeps only what a count needs; the rest keep their text
        slim = [r if r["first_run"] != "caught" else {k: r[k] for k in ("pr", "path", "line", "kind", "catchers", "final")}
                for r in rows]
        out.write(",\n".join(json.dumps(r, ensure_ascii=False) for r in slim))
        out.write("\n]}\n")
