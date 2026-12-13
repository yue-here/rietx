"""Simulate one TOF bank in GSAS-II 5.8.4; save x, ycalc, background and the reflection list.

Usage: python -I g2sim.py <instprm> <cif> <out.npz> <workdir>

GSAS-II is run, never read: only its documented scripting API and its
documented data tree (GSASIIobj, "Phase Tree Items" / "Powder Reflection Data
Structure") are used.  The phase's sample broadening is switched off (size
1e6 um, mustrain 0) so the only Lorentzian width is the instrument's.
"""
import os
import sys

import numpy as np
from GSASII import GSASIIscriptable as G2sc

instprm, cif, out, work = sys.argv[1:5]
os.makedirs(work, exist_ok=True)
proj = G2sc.G2Project(newgpx=os.path.join(work, "sim.gpx"))
phase = proj.add_phase(cif, phasename="LaB6", fmthint="CIF")
hist = proj.add_simulated_powder_histogram(
    "sim", instprm, 9.0, 32.0, Npoints=20000, phases=[phase], scale=1000.0)
hap = phase.data["Histograms"][hist.name]
hap["Size"][1][0] = 1.0e6
hap["Mustrain"][1][0] = 0.0
proj.do_refinements([{}])
x = np.asarray(hist.getdata("x"), float)
yc = np.asarray(hist.getdata("ycalc"), float)
bk = np.asarray(hist.getdata("background"), float)
refl = hist.reflections()
rl = np.asarray(refl[list(refl)[0]]["RefList"], float)
np.savez(out, x=x, yc=yc, bk=bk, refl=rl)
print("points", x.size, "ymax", (yc - bk).max(), "nrefl", rl.shape[0],
      "gam range", rl[:, 7].min(), rl[:, 7].max())
