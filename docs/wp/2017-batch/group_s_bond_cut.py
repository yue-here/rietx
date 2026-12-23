"""WP-2017 group S: rietx's bond cut against GSAS-II's default one.

rietx lists a pair as bonded at d <= r_A + r_B + BOND_SLACK_ANG (0.40 A), with
gemmi's covalent radii, and never lists two metals as bonded (DEMOTE_METAL_METAL),
so a metal-metal pair has no rietx cut to compare and is printed apart.  GSAS-II 5.8.4 does so at d <= 0.85 (R_A + R_B), with
its own bond radii (``atmdata.AtmSize``, first column; ``DisAglCtls['Factors']``
defaults to [0.85, 0.85] in GSASIIscriptable.py and GSASIIctrlGUI.py, and
GSASIImath.py falls back to 0.85).  The script reads GSAS-II's table from its
source file and prints the difference of the two cuts over every element-O pair
and sixteen others.  GSAS-II's placeholders ``Va`` and ``Q`` are left out: gemmi
reads an unknown symbol as its dummy element X (radius 0.5) without raising.

Run: .venv/bin/python docs/wp/2017-batch/group_s_bond_cut.py \
         ~/Code/rietx-bench/tools/gsas2/GSAS-II-5.8.4/GSASII/atmdata.py
"""
import ast
import sys

import gemmi
import numpy as np

from rietx.model.geometry import BOND_SLACK_ANG, DEMOTE_METAL_METAL

src = open(sys.argv[1], encoding="utf-8").read()
block = src[src.index("AtmSize = {"):]
size = ast.literal_eval(block[: block.index("}") + 1].split("=", 1)[1])
els = [e for e in size if e not in ("D", "T") and gemmi.Element(e).atomic_number > 0]


def rietx_cut(a, b):
    ea, eb = gemmi.Element(a), gemmi.Element(b)
    if DEMOTE_METAL_METAL and ea.is_metal and eb.is_metal:
        return None  # listed as a contact at any distance
    return ea.covalent_r + eb.covalent_r + BOND_SLACK_ANG


def gsas2_cut(a, b):
    return 0.85 * (size[a][0] + size[b][0])


pairs = [(a, "O") for a in els if a != "O"] + [
    ("C", "C"), ("C", "N"), ("C", "H"), ("N", "H"), ("O", "H"), ("Si", "Si"), ("Fe", "S"),
    ("Zn", "S"), ("Cu", "Cl"), ("Pb", "S"), ("La", "B"), ("B", "B"), ("Ca", "F"),
    ("Na", "Cl"), ("Cs", "Cl"), ("Al", "Al")]
rows, metal_metal = [], []
for a, b in pairs:
    r, g = rietx_cut(a, b), gsas2_cut(a, b)
    (metal_metal if r is None else rows).append((a, b, r, g))
diff = np.array([g - r for _, _, r, g in rows])
print(f"{len(rows)} pairs; GSAS-II cut minus rietx cut: median {np.median(diff):+.3f} A, "
      f"quartiles {np.percentile(diff, 25):+.3f} and {np.percentile(diff, 75):+.3f}, "
      f"range {diff.min():+.3f} to {diff.max():+.3f}")
for a, b, r, g in rows:
    if f"{a}-{b}" in {"Si-O", "Al-O", "Ti-O", "C-C", "C-H", "Fe-S", "Pb-S", "La-B", "Al-Al"}:
        print(f"  {a}-{b}: rietx {r:.3f}  GSAS-II {g:.3f}")
for a, b, _, g in metal_metal:
    print(f"  {a}-{b}: rietx never a bond (two metals)  GSAS-II {g:.3f}")
