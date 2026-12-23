"""GSAS-II's own anisotropic fit of the PbSO4 round robin's neutron pattern (WP-2325).

The vendored ``tests/data/gsas2_pbso4.gpx`` holds an isotropic refinement, so it
carries no U_ij.  This script takes a copy, sets the X-ray histogram aside, turns
the five sites anisotropic and refines the neutron histogram twice: under the
project's own flags (a Gaussian profile, SH/L held at 0.002, the specimen
displacements free), and under the flags of rietx's axial arm.  It prints each beta_ij =
2 pi^2 a*_i a*_j U_ij beside Hill (1992) Table 9.  GSAS-II is run, never read
for code.

    <GSAS-II env>/bin/python -I docs/wp/2325-probe/gsas2_anisotropic.py \\
        tests/data/gsas2_pbso4.gpx tests/data/hill1992_pbso4_round_robin.json OUT_DIR

Run with GSAS-II 5.8.4 on 2026-12-23; the numbers are in WP-2325.
"""
import json
import math
import shutil
import sys
from pathlib import Path

import numpy as np
from GSASII import GSASIIscriptable as G2sc

SOURCE, TABLES, OUT = (Path(a) for a in sys.argv[1:4])
ORDER = ("11", "22", "33", "12", "13", "23")          # GSAS-II's U_ij order
SITES = {"Pb1": "Pb", "S2": "S", "O3": "O1", "O4": "O2", "O5": "O3"}
ROWS = {(r["atom"], r["ij"]): r for r in json.loads(
    TABLES.read_text(encoding="utf-8"))["table9"]}

for name in ("as stored", "matched"):
    path = OUT / f"pbso4_aniso_{name.split()[0]}.gpx"
    shutil.copy(SOURCE, path)
    project = G2sc.G2Project(gpxfile=str(path))
    neutron, xray = project.histograms()
    phase = project.phases()[0]
    phase.data["Histograms"][xray.name]["Use"] = False
    xray.data["Sample Parameters"]["Scale"][1] = False
    # with one wavelength given there is one cell: the per-histogram strain
    # the two-pattern project used to absorb the wavelength error goes
    strain = phase.data["Histograms"][neutron.name]["HStrain"]
    strain[0], strain[1] = [0.0] * len(strain[0]), [False] * len(strain[1])
    cell = phase.get_cell()
    astar = [1 / cell[k] for k in ("length_a", "length_b", "length_c")]
    project.data["Controls"]["data"]["max cyc"] = 20
    project.refine()
    if name == "matched":
        # rietx's axial arm: U, V, W, X, Y, the zero and SH/L free, and no
        # specimen displacement
        for axis in ("DisplaceX", "DisplaceY"):
            neutron.data["Sample Parameters"][axis] = [0.0, False]
        instrument = neutron.data["Instrument Parameters"][0]
        for term in ("U", "V", "W", "X", "Y", "Zero"):
            instrument[term][2] = True
        project.refine()
        instrument = neutron.data["Instrument Parameters"][0]
        instrument["SH/L"][1], instrument["SH/L"][2] = 0.02, True
        project.refine()
    for atom in phase.atoms():
        uiso, cia = atom.uiso, atom.cia
        atom.data[cia] = "A"
        atom.data[cia + 2:cia + 8] = [uiso] * 3 + [0.0] * 3
    project.save()
    for _ in range(3):
        project.refine()
    phase = project.phases()[0]
    cell = phase.get_cell()
    astar = [1 / cell[k] for k in ("length_a", "length_b", "length_c")]
    covariance = project.data["Covariance"]["data"]
    print(f"{name}: neutron wR {neutron.residuals['wR']:.3f} %  "
          f"converged {covariance['Rvals'].get('converged')}  "
          f"SH/L {neutron.data['Instrument Parameters'][0]['SH/L'][1]:.4f}  a {cell['length_a']:.4f}")
    inside = 0
    for i, atom in enumerate(phase.atoms()):
        for k, ij in enumerate(ORDER):
            row = ROWS.get((SITES[atom.label], ij))
            if row is None:
                continue
            factor = 2 * math.pi ** 2 * np.prod([astar[int(c) - 1] for c in ij])
            beta = atom.ADP[k] * factor
            var = f"0::AU{ij}:{i}"
            esd = (covariance["sig"][covariance["varyList"].index(var)] * factor
                   if var in covariance["varyList"] else float("nan"))
            lo, hi = row["neutron"]["range"]
            inside += lo <= beta <= hi
            print(f"  {SITES[atom.label]:2s} b{ij} {beta:9.5f} ({esd:.5f})  "
                  f"[{lo:7.4f}, {hi:7.4f}] {'in' if lo <= beta <= hi else 'OUT'}")
    print(f"  {inside} of {len(ROWS)} inside")
