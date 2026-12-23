"""WP-2017 group N, follow-up: ``FLOOR_SEED_UM2`` on a fit that frees extinction.

Group N scaled the whole step table at once on four protocols, none of which refines
extinction, so the µm² size was not reached.  SRM 660c with ``phases.*.extinction`` freed
from 1e-3 (``test_acceptance_srm660c.py::test_srm660c_extinction_does_no_harm``) reaches it:
the row ends on its floor of 0, where the difference step is that size.  Arms: the µm² size
×1, ×10 and ÷10, the deg sizes left alone.

    python docs/wp/2017-batch/group_n_um2.py          # a few seconds
"""

from __future__ import annotations

import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

import rietx as rx  # noqa: E402
import rietx.optimize.least_squares as ls  # noqa: E402
from tests import conftest  # noqa: E402


def main() -> None:
    warnings.simplefilter("ignore")
    print("rietx", rx.__file__)
    data, base, _ = conftest.srm660c_baseline.__wrapped__()
    shipped = ls.FLOOR_SEEDS["um^2"]
    try:
        for factor in (1.0, 10.0, 0.1):
            ls.FLOOR_SEEDS["um^2"] = shipped * factor
            ref = base.branch()
            ref.structure.phases[0].extinction = 0.0
            res = ref.run_stage(data, rx.Stage("extinction", ["phases.*.extinction"], seed=1e-3))
            row = res.parameter("phases.0.extinction")
            print(f"x{factor:g}: extinction {row.value:g} esd {row.stderr:.6f} at_bound "
                  f"{row.at_bound} Rwp {res.statistics.rwp:.9f}")
    finally:
        ls.FLOOR_SEEDS["um^2"] = shipped


if __name__ == "__main__":
    main()
