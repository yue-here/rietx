"""One fit, the script the nightly freezes with rietx's PyInstaller hook (WP-2384, issue #1651).

``nightly.yml``'s ``frozen`` job builds the wheel, installs it and PyInstaller
into a clean venv, freezes this file and runs the result from an empty working
directory with ``RIETX_RUNS_DIR`` set. The fast suite runs it unfrozen
(``tests/test_pyinstaller_hook.py``), so its logic is tested on every PR and
the nightly tests only the freeze.

It builds the ``fap`` example's inputs from the package data (the GSAS-II
fluorapatite, the same protocol ``rietx compare`` and the example project use),
fits them with a plain :class:`~rietx.Refinement`, and checks the three facts a
freeze can lose:

* ``kernels``: the compiled tier loaded and ran, ``compiled.unavailable()``
  is ``None`` and ``compiled.enabled()`` is true. A freeze missing
  ``rietx_kernels`` still fits, on the numpy path, about ten times slower.
* ``version``: ``provenance.package_version`` is the installed version.
  Without the dist-info a frozen fit stamps ``0.0.0+dev``.
* ``runs``: exactly one run directory under the configured root, and the
  working directory still empty after the fit.

It prints one JSON object and exits 0 when all three hold, 1 when any fails.
It imports nothing but rietx and the standard library, since a frozen
application carries nothing else; ``tests/`` is outside the wheel, so the
script reaches the freeze as a file.

Usage::

    RIETX_RUNS_DIR=<empty dir> python tests/frozen_fit.py [--expect-version V]

``--expect-version`` is the version the build environment installed. Without
it the script asks ``importlib.metadata`` in its own process, which in a
freeze is the dist-info the hook copied.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time
from importlib import metadata
from pathlib import Path


def _installed_version() -> str | None:
    from rietx._about import DIST_NAME

    try:
        return metadata.version(DIST_NAME)
    except metadata.PackageNotFoundError:
        return None


def _fit():
    """The ``fap`` standard's inputs, fitted under its own plan."""
    from rietx import Refinement
    from rietx.examples import examples_dir
    from rietx.viz.compare import STANDARD_BY_KEY

    inputs = STANDARD_BY_KEY["fap"].build(examples_dir())
    refinement = Refinement(inputs.structure, inputs.instrument)
    return refinement.fit(inputs.data, plan=inputs.plan,
                          two_theta_limits=inputs.two_theta_limits)


def judge(*, unavailable: str | None, enabled: bool, stamped: str,
          expected: str | None, root: Path | None, work: Path) -> dict:
    """The three facts, each with its ``ok``, read after the fit."""
    from rietx.runs import RUN_ID_RE

    run_dirs = ([] if root is None or not root.is_dir() else sorted(
        p.name for p in root.iterdir() if p.is_dir() and RUN_ID_RE.match(p.name)))
    left = sorted(p.name for p in work.iterdir())
    return {
        "kernels": {"ok": unavailable is None and enabled,
                    "unavailable": unavailable, "enabled": enabled},
        "version": {"ok": expected is not None and stamped == expected,
                    "stamped": stamped, "expected": expected},
        "runs": {"ok": root is not None and len(run_dirs) == 1 and not left,
                 "root": None if root is None else str(root),
                 "run_dirs": run_dirs, "working_directory": left},
    }


def check(expect_version: str | None = None) -> dict:
    """Fit once and return the three facts and the verdict."""
    from rietx import runs
    from rietx.model import compiled

    work = Path.cwd()
    started = time.perf_counter()
    result = _fit()
    seconds = time.perf_counter() - started
    facts = judge(unavailable=compiled.unavailable(), enabled=compiled.enabled(),
                  stamped=result.provenance.package_version,
                  expected=expect_version or _installed_version(),
                  root=runs.configured_root(), work=work)
    return {
        "ok": all(f["ok"] for f in facts.values()),
        **facts,
        "frozen": bool(getattr(sys, "frozen", False)),
        "platform": f"{platform.system()} {platform.machine()}",
        "python": platform.python_version(),
        "status": result.status,
        "rwp": round(result.statistics.rwp, 5),
        "fit_seconds": round(seconds, 2),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--expect-version", default=None,
                        help="the rietx version the build environment installed")
    args = parser.parse_args(argv)
    from rietx._about import RUNS_DIR_ENV

    if os.environ.get(RUNS_DIR_ENV, "").strip() == "":
        print(f"frozen_fit: set {RUNS_DIR_ENV} to an empty directory", file=sys.stderr)
        return 2
    report = check(args.expect_version)
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
