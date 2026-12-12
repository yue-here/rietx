"""The shipped field against the scatter of the fitted background over noise seeds (WP-2368).

python field_coverage.py ROOT [seeds]

The probe's "few peaks" case (LaB6, 3-32°, λ 0.7 Å), where no intensity sits on its
zero bound, with a 4- and a 13-term Chebyshev.  Per channel: the median over seeds
of the field, against the standard deviation of y_background over the same seeds.
A ratio near 1 is an esd that means what it says.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
N = int(sys.argv[2]) if len(sys.argv) > 2 else 40
sys.argv = [sys.argv[0], str(ROOT)]
sys.path[:0] = [str(ROOT / "docs" / "wp" / "2368-probe")]

import background_band as B  # noqa: E402
import numpy as np  # noqa: E402

if __name__ == "__main__":
    for terms in (4, 13):
        curves, fields, on_bound = [], [], 0
        for seed in range(1, N + 1):
            data, _ = B.simulate("few peaks", seed)
            r, res, _ = B.fit("few peaks", data, B.cheb(terms, data))
            on_bound += int(np.sum(r._model.pawley_x0() <= 1e-9))
            curves.append(np.asarray(res.y_background))
            fields.append(np.array([np.nan if e is None else e for e in res.y_background_esd]))
        scatter = np.std(curves, axis=0, ddof=1)
        ratio = np.nanmedian(fields, axis=0) / scatter
        q = np.percentile(ratio, [5, 50, 95])
        print(f"chebyshev {terms}: {N} seeds, intensities on the zero bound {on_bound}; "
              f"field / scatter over the channels: 5th {q[0]:.2f}, median {q[1]:.2f}, "
              f"95th {q[2]:.2f}", flush=True)
