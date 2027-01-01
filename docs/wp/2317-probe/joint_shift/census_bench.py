"""The census over R6's bench: five single fits and two series.

usage: CENSUS=<dir> python census_bench.py KEY [KEY ...]
"""
from __future__ import annotations

import os
import sys

import census  # noqa: F401
import measure  # noqa: I001  (before census, which patches the driver it restores)

for key in sys.argv[1:]:
    os.environ["PYTEST_CURRENT_TEST"] = f"bench::{key}"
    if key in ("cucr2o4", "cpd1"):
        measure.r6.run_series(key, "shipped")
    else:
        measure.r6.run_single(key, "shipped")
    print(key, flush=True)
