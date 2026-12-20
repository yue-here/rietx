"""WP-2017 group S: rietx's bond cut against GSAS-II's default one.

rietx lists a pair as bonded at d <= r_A + r_B + BOND_SLACK_ANG (0.40 A), with
gemmi's covalent radii.  GSAS-II 5.8.4 does so at d <= 0.85 (R_A + R_B), with
its own bond radii (``atmdata.AtmSize``, first column; ``DisAglCtls['Factors']``
defaults to [0.85, 0.85] in GSASIIscriptable.py and GSASIIctrlGUI.py, and
GSASIImath.py falls back to 0.85).  The script reads GSAS-II's table from its
source file and prints the difference of the two cuts over every element-O pair
and sixteen others (115 pairs on GSAS-II 5.8.4).

Run: .venv/bin/python docs/wp/2017-batch/group_s_bond_cut.py \
         ~/Code/rietx-bench/tools/gsas2/GSAS-II-5.8.4/GSASII/atmdata.py
"""
import ast
import sys

import gemmi
import numpy as np

src = open(sys.argv[1], encoding="utf-8").read()
block = src[src.index("AtmSize = {"):]
size = ast.literal_eval(block[: block.index("}") + 1].split("=", 1)[1])
els = [e for e in size if e not in ("D", "T")]


def rietx_cut(a, b):
    return gemmi.Element(a).covalent_r + gemmi.Element(b).covalent_r + 0.40


def gsas2_cut(a, b):
    return 0.85 * (size[a][0] + size[b][0])


pairs = [(a, "O") for a in els if a != "O"] + [
    ("C", "C"), ("C", "N"), ("C", "H"), ("N", "H"), ("O", "H"), ("Si", "Si"), ("Fe", "S"),
    ("Zn", "S"), ("Cu", "Cl"), ("Pb", "S"), ("La", "B"), ("B", "B"), ("Ca", "F"),
    ("Na", "Cl"), ("Cs", "Cl"), ("Al", "Al")]
rows = []
for a, b in pairs:
    try:
        rows.append((a, b, rietx_cut(a, b), gsas2_cut(a, b)))
    except (KeyError, RuntimeError, ValueError):
        continue
diff = np.array([g - r for _, _, r, g in rows])
print(f"{len(rows)} pairs; GSAS-II cut minus rietx cut: median {np.median(diff):+.3f} A, "
      f"quartiles {np.percentile(diff, 25):+.3f} and {np.percentile(diff, 75):+.3f}, "
      f"range {diff.min():+.3f} to {diff.max():+.3f}")
for a, b, r, g in rows:
    if f"{a}-{b}" in {"Si-O", "Al-O", "Ti-O", "C-C", "C-H", "Fe-S", "Pb-S", "La-B", "Al-Al"}:
        print(f"  {a}-{b}: rietx {r:.3f}  GSAS-II {g:.3f}")
