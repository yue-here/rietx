"""Run the WP-2317 GSAS-II driver with HessianLSQ's per-refinement outcome logged."""
import runpy
import sys

from GSASII import GSASIImath as G2mth

orig = G2mth.HessianLSQ


def wrapped(*a, **k):
    r = orig(*a, **k)
    info = r[2]
    print("HLSQ num_cyc", info.get("num cyc"), "nfev", info.get("nfev"), "converged",
          info.get("Converged"), "DelChi2", info.get("DelChi2"), "lamMax", info.get("lamMax"),
          "aborted", "Ouch#4" in info, "maxcyc", k.get("maxcyc"), "ftol", k.get("ftol"), flush=True)
    return r


G2mth.HessianLSQ = wrapped
driver = sys.argv[1]
sys.argv = [driver] + sys.argv[2:]
runpy.run_path(driver, run_name="__main__")
