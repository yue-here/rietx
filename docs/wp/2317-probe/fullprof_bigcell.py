"""WP-2317 cross-code timing: FullProf 8.20 Le Bail on the bench's bigcell pattern.

A measurement scaffold, not package code.  FullProf has no Pawley; its
whole-pattern decomposition is profile matching (Le Bail, Jbt = 2).  Run with
any python 3, from WORKDIR, which holds bigcell-pawley.xye and .json from
``export_bigcell.py``:

    python3 docs/wp/2317-probe/fullprof_bigcell.py WORKDIR [EPS] [NCY]

The free set follows rietx's ``mccusker_default`` stage for stage,
cumulatively, as five chained fp2k runs: 1 background, 2 + zero, 3 + cell,
4 + W, 5 + U, V, X, Y.  Each run's .pcr is written afresh from the values
the last one refined (read back from the .pcr fp2k rewrote, Pcr = 1), so the
Le Bail intensities restart from FullProf's own start in every run.  The scale is held (rietx force-fixes it in Le Bail).  The stop is
FullProf's own, every shift under EPS of its esd (default 0.2, the manual's
"reasonable value"), with NCY cycles a stage (default 100, rietx-bench's
cycle limit).
Units: FullProf's U, V, W are rietx's Γ_G² terms in deg²; FullProf's X
(tanθ) is rietx's y + lor_strain and its Y (1/cosθ) rietx's x + lor_size,
the X/Y swap CLAUDE.md names; S_L, D_L are rietx's axial_sl, axial_hl
(held, as rietx holds both).  The background is FullProf's 6-coefficient
polynomial (Nba = 0), the span of rietx's six Chebyshev terms, started flat
at the 10th percentile of the counts; ``rx_lebail6`` in the WP's runs gives
rietx the same start.  Weights: Ins = 0 counts, σ² = y, rietx's Poisson
fallback.  Peak range Wdt 15 FWHM (rietx: 2 % of each peak's area).
Timed: the five fp2k runs, wall clock.  Prints one RESULT line.
FullProf 8.20 is x86_64 and runs under Rosetta on an arm64 Mac.
"""
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

work = Path(sys.argv[1]).resolve()
EPS = float(sys.argv[2]) if len(sys.argv) > 2 else 0.2
NCY = int(sys.argv[3]) if len(sys.argv) > 3 else 100
FPBIN = Path.home() / "Code/rietx-bench/tools/fullprof/files"
st = json.loads((work / "bigcell-pawley.json").read_text(encoding="utf-8"))
xye = np.loadtxt(work / "bigcell-pawley.xye")
tt, y = xye[:, 0], xye[:, 1]
step = float(np.round(np.median(np.diff(tt)), 6))
run = work / f"fp-eps{EPS:g}"
run.mkdir(exist_ok=True)
STEM = "bigcell"
with open(run / f"{STEM}.dat", "w", encoding="utf-8") as fh:
    fh.write(f"{tt[0]:.4f} {step:.6f} {tt[-1]:.4f}\n")
    for i in range(0, len(y), 10):
        fh.write(" ".join(f"{v:.0f}" for v in y[i:i + 10]) + "\n")
B0 = float(np.percentile(y, 10))
BKPOS = 0.5 * (tt[0] + tt[-1])                  # the polynomial's origin, mid-range
CTHM = math.cos(math.radians(26.6)) ** 2        # graphite 2θ_m, gsas2_bigcell.py's Polariz.
(l1, _), (l2, ratio) = st["lines"]
P = dict(zero=st["zero"], bkg=[B0, 0, 0, 0, 0, 0], U=st["u"], V=st["v"], W=st["w"],
         X=st["y"] + st["lor_strain"], Y=st["x"] + st["lor_size"],
         SL=st["axial_sl"], DL=st["axial_hl"], cell=list(st["cell"]) + [90.0, 90.0, 90.0])
STAGES = [["bkg"], ["zero"], ["cell"], ["W"], ["U", "V", "X", "Y"]]


def write_pcr(path, P, free):
    n = [0]

    def c(name):
        if name not in free:
            return 0.0
        n[0] += 1
        return 10.0 * n[0] + 1.0

    cz = c("zero")
    cb = [c("bkg") for _ in range(6)]
    cU, cV, cW, cX, cY = (c(k) for k in ("U", "V", "W", "X", "Y"))
    ca, cb_, cc = c("cell"), c("cell"), c("cell")
    L = ["COMM bigcell-pawley pattern, Le Bail (WP-2317 cross-code timing)",
         "!Job Npr Nph Nba Nex Nsc Nor Dum Iwg Ilo Ias Res Ste Nre Cry Uni Cor Opt Aut",
         "   0   7   1   0   0   0   0   0   0   0   0   0   0   0   0   0   0   0   0",
         "!Ipr Ppl Ioc Mat Pcr Ls1 Ls2 Ls3 NLI Prf Ins Rpa Sym Hkl Fou Sho Ana",
         "   0   0   1   0   1   0   4   0   0   3   0   1   0   0   0   0   0",
         "! Lambda1  Lambda2    Ratio    Bkpos    Wdt    Cthm     muR   AsyLim   Rpolarz  2nd-muR",
         f" {l1:.7f} {l2:.7f} {ratio:.5f} {BKPOS:7.3f} 15.0000  {CTHM:.4f}  0.0000  160.00    0.0000  0.0000",
         "!NCY  Eps  R_at  R_an  R_pr  R_gl     Thmin       Step       Thmax    PSD    Sent0",
         f" {NCY:3d}  {EPS:.4f}  1.00  1.00  1.00  1.00 {tt[0]:10.4f} {step:10.6f} {tt[-1]:10.4f}   0.000   0.000",
         "!", "!"]
    body = ["!  Zero    Code    SyCos    Code   SySin    Code  Lambda     Code MORE",
            f" {P['zero']:.6f} {cz:.1f} 0.000000 0.0 0.00000 0.0 0.000000 0.00 0",
            "!   Background coefficients/codes (Polynomial of 6th degree)",
            " " + " ".join(f"{b:.6f}" for b in P["bkg"]), " " + " ".join(f"{x:.2f}" for x in cb),
            "!-------------------------------------------------------------------------------",
            "bigcell",
            "!Nat Dis Ang Pr1 Pr2 Pr3 Jbt Irf Isy Str Furth       ATZ    Nvk Npr More",
            "   0   0   0 0.0 0.0 1.0   2   0   0   0   0     0.000   0   7   0",
            "!", "!", f"{st['spacegroup']}                  <--Space group symbol",
            "!-------> Profile Parameters for Pattern #   1",
            "!  Scale          Shape1      Bov      Str1      Str2      Str3   Strain-Model",
            " 1.0000000 0.0 0.0 0.0 0.0 0.0 0", " 0.00 0 0 0 0 0",
            "!       U         V          W           X          Y        GauSiz   LorSiz Size-Model",
            f" {P['U']:.7f} {P['V']:.7f} {P['W']:.7f} {P['X']:.7f} {P['Y']:.7f} 0.0000000 0.0 0",
            f" {cU:.2f} {cV:.2f} {cW:.2f} {cX:.2f} {cY:.2f} 0.00 0.0",
            "!     a          b         c        alpha      beta       gamma      #Cell Info",
            " " + " ".join(f"{x:.6f}" for x in P["cell"]),
            f" {ca:.2f} {cb_:.2f} {cc:.2f} 0.00 0.00 0.00",
            "!  Pref1    Pref2      Asy1     Asy2     Asy3     Asy4      S_L      D_L",
            f"  0.0 0.0 0.0 0.0 0.0 0.0 {P['SL']:.6f} {P['DL']:.6f}",
            "  0.0 0.0 0.0 0.0 0.0 0.0 0.00 0.00",
            "!  2Th1/TOF1    2Th2/TOF2  Pattern to plot", f"  {tt[0]:.3f}  {tt[-1]:.3f}  1"]
    L += [f" {n[0]:6d}    !Number of refined parameters", "!"] + body
    Path(path).write_text("\n".join(L) + "\n", encoding="utf-8")


def read_back(text, P):
    """Refined values from the .pcr fp2k rewrote, by the comment line above each."""
    L = text.splitlines()
    for i, line in enumerate(L):
        if line.startswith("!  Zero"):
            P["zero"] = float(L[i + 1].split()[0])
        elif line.startswith("!   Background"):
            P["bkg"] = [float(v) for v in L[i + 1].split()[:6]]
        elif line.startswith("!       U"):
            t = [float(v) for v in L[i + 1].split()[:5]]
            P.update(U=t[0], V=t[1], W=t[2], X=t[3], Y=t[4])
        elif line.startswith("!     a "):
            P["cell"] = [float(v) for v in L[i + 1].split()[:6]]
    return P


env = dict(os.environ, FULLPROF=str(FPBIN))
free, steps, cyc_total = set(), [], 0
t0 = time.perf_counter()
for k, s in enumerate(STAGES):
    free |= set(s)
    write_pcr(run / f"{STEM}.pcr", P, free)
    for ext in (".out", ".prf"):  # never read a stale stage's or run's output
        (run / f"{STEM}{ext}").unlink(missing_ok=True)
    ts = time.perf_counter()
    with open(run / f"console{k + 1}.log", "w", encoding="utf-8") as fh:
        proc = subprocess.run([str(FPBIN / "fp2k"), STEM], cwd=run, env=env, stdout=fh,
                              stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                              timeout=3000)
    if proc.returncode != 0 or not (run / f"{STEM}.out").exists():
        sys.exit(f"stage {k + 1}: fp2k exited {proc.returncode} without a fresh "
                 f"{STEM}.out; see {run / f'console{k + 1}.log'}")
    out = (run / f"{STEM}.out").read_text(errors="replace")
    (run / f"stage{k + 1}.out").write_text(out, encoding="utf-8")
    cyc = [int(x) for x in re.findall(r"=> CYCLE No\.:\s+(\d+)", out)]
    conv = "Convergence reached" in out
    steps.append((round(time.perf_counter() - ts, 3), max(cyc) if cyc else 0, conv))
    cyc_total += max(cyc) if cyc else 0
    P = read_back((run / f"{STEM}.pcr").read_text(errors="replace"), P)
wall = time.perf_counter() - t0
rows = []
for line in (run / f"{STEM}.prf").read_text(errors="replace").splitlines():
    t = line.split()
    if len(t) >= 4:
        try:
            rows.append([float(t[0]), float(t[1]), float(t[2])])
        except ValueError:
            pass
a = np.array(rows)
a = a[(a[:, 0] >= tt[0] - 1e-6) & (a[:, 0] <= tt[-1] + 1e-6)]
a = a[np.r_[True, np.diff(a[:, 0]) > 0]]
w = 1.0 / np.maximum(a[:, 1], 1.0)
chi2 = float(np.sum(w * (a[:, 1] - a[:, 2]) ** 2))
rwp = float(math.sqrt(chi2 / np.sum(w * a[:, 1] ** 2)))
nref = re.findall(r"=> Number of reflections:\s*(\d+)|Number of reflections.*?:\s*(\d+)", out)
print("RESULT " + json.dumps(dict(eps=EPS, wall=wall, rwp=rwp, chi2=chi2, points=len(a),
                                  cycles=cyc_total, steps=steps, cell=P["cell"][:3], zero=P["zero"],
                                  UVWXY=[P[k] for k in "UVWXY"], bkg=P["bkg"], nref=nref[:2])),
      flush=True)
