"""What ΣI₀² should be: the free fit's answer, or each stage's starting intensities.

python penalty_scale.py ROOT SEEDS

The WP's first probe took I₀ from the stage's start, which on a first stage is the flat
start of the compile.  The argument takes ΣI₀² from the fit that gives χ²_R, once for every
stage.  Each is run with the plan in stages and all at once: a weight should mean the same
in both.
"""
import sys

SEEDS = int(sys.argv[2])
sys.argv = sys.argv[:2]

import penalty_api as A  # noqa: E402

import rietx.model.forward as F  # noqa: E402

BUILD = F.CompiledModel._build_pawley_penalty

if __name__ == "__main__":
    for name in ("organic crowded", "hybrid crowded", "crowded"):
        for seed in range(1, SEEDS + 1):
            data, b = A.B.simulate(name, seed)
            peaks, area = A.truth(name, data, b)
            for arm, fn in (("free fit", BUILD),
                            ("stage start", lambda self, weight, total: BUILD(self, weight))):
                F.CompiledModel._build_pawley_penalty = fn
                line = f"{name:16s} seed {seed}  I0 from {arm:12s}"
                for staged in (True, False):
                    kind, strain, _, _ = A.B.CASES[name]
                    ref = A.rx.Refinement(
                        A.rx.Structure(phases=[A.B.phase(kind, 0.7 * strain, drift=3e-4)]),
                        A.B.instrument(A.B.cheb(13, data)), history=False)
                    res = ref.fit(data, mode="pawley", plan=A.PLAN, telemetry=False,
                                  staged=staged, pawley_intensity_penalty=0.3)
                    m = A.measure(name, ref, res, b, peaks, area)
                    z = max(abs(v) for v in m["cell_z"].values())
                    line += (f"   {'stages' if staged else 'at once'}: background end "
                             f"{m['bkg_end']:+6.1f}% net end {m['net_end']:+6.0f}% mid "
                             f"{m['net_mid']:+5.0f}% cell worst |z| {z:.1f}")
                print(line, flush=True)
