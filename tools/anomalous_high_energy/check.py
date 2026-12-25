"""Check the written f′/f″ grid against the calculation it samples (WP-1925).

    python -I tools/anomalous_high_energy/check.py EPDL2025.ALL
"""

import importlib.util
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("regenerate", HERE / "regenerate.py")
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)
WRITTEN = HERE.parents[1] / "src/rietx/data/f1f2_EPDL2025_high.dat"


def blocks(path):
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#S"):
            rows = out[int(line.split()[1])] = []
        elif line and not line.startswith("#"):
            rows.append([float(v) for v in line.split()])
    return {z: np.array(rows) for z, rows in out.items()}


def main(epdl):
    low, high, sigma = blocks(gen.CROMER_LIBERMAN), blocks(WRITTEN), gen.read_photoelectric(epdl)
    rng = np.random.default_rng(0)
    worst_f1, worst_f2, offset = [], [], []
    for z, rows in high.items():
        grid = np.vstack([low[z][-1:], rows])
        energy, barn = sigma[z].T
        f2 = barn * energy / (2 * gen.R_E_ANGSTROM * gen.HC_EV_ANGSTROM * 1e8)
        fine, fine_f2 = gen.densify(energy, f2)
        shift = grid[0, 1] - gen.kramers_kronig(gen.JOIN_EV, fine, fine_f2)
        x = np.exp(rng.uniform(np.log(gen.JOIN_EV + 10), np.log(gen.TOP_EV - 100), 40))
        i = np.searchsorted(grid[:, 0], x) - 1
        keep = grid[i + 1, 2] <= grid[i, 2]          # an edge interval is refused at read
        x, i = x[keep], i[keep]
        log = np.log(grid[:, 0])
        t = (np.log(x) - log[i]) / (log[i + 1] - log[i])
        f1_read = (1 - t) * grid[i, 1] + t * grid[i + 1, 1]
        f2_read = np.exp((1 - t) * np.log(grid[i, 2]) + t * np.log(grid[i + 1, 2]))
        f1_exact = np.array([gen.kramers_kronig(v, fine, fine_f2) for v in x]) + shift
        f2_exact = np.interp(x, fine, fine_f2)
        first = i > 0                                # the first interval holds the join's offset
        worst_f1.append((np.abs(f1_read - f1_exact).max(), z))
        worst_f2.append((np.abs(f2_read / f2_exact - 1)[first].max(), z))
        offset.append((np.interp(gen.JOIN_EV, fine, fine_f2) - grid[0, 2], z))
    print("interpolation, worst f' error (e, Z):", max(worst_f1))
    print("interpolation, worst relative f'' error (fraction, Z):", max(worst_f2))
    print("f'' of EPDL2025 less Cromer-Liberman at 70 keV (e, Z):", min(offset), "to", max(offset))


if __name__ == "__main__":
    main(sys.argv[1])
