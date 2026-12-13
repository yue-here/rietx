"""The refined Lorentzian width when the TRUE background is held: is it the background's fault?

python width_at_true_background.py ROOT
"""
import numpy as np

import background_band as B

if __name__ == "__main__":
    for name in ("crowded", "very crowded", "few peaks", "tall peaks"):
        true = B.phase(*B.CASES[name][:2])
        for seed in range(1, 6):
            data, b = B.simulate(name, seed)
            _, res, _ = B.fit(name, data, B.held(b), False)
            P = {p.path.rsplit(".", 1)[-1]: p for p in res.parameters}
            def w(x, y, tt):
                t = np.radians(tt / 2)
                return x / np.cos(t) + y * np.tan(t)
            x, y = P["lor_size"], P["lor_strain"]
            tt = (10, 20, 30)
            got = " ".join(f"{w(x.value, y.value, a)/w(true.lor_size.value, true.lor_strain.value, a):.2f}" for a in tt)
            print(f"{name:13s} seed {seed} size {x.value:.4f}({x.stderr or 0:.4f}) true 0.03  "
                  f"strain {y.value:.3f}({y.stderr or 0:.3f}) true {B.CASES[name][1]}  "
                  f"width/true at 10,20,30 deg: {got}", flush=True)
