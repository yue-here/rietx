"""WP-2017, 2026-12-26: what a report already says about a frame no phase was seen in.

A fit that ends with every phase unseen is a blank frame, or a phase whose peaks missed.  Where
the residual has structure the package holds nothing and says nothing of which (WP-2086).  Two
numbers a caller already has are read here on both kinds: ``statistics.durbin_watson``, which
overlaps between them, and the count of positive ``FitReport.residual_peaks``.

Real frames: the empty Kapton capillary (APS 11-BM) with LaB6, Si or NAC declared, which is
blank; and five measured patterns with a phase declared that they do not hold, which are not.
Synthetic frames (LaB6 capillary, Poisson counts, three seeds): a background hump and no phase;
a phase 5 % off its cell, at full intensity, 1/30 and 1/300 of it.  Development data.

    .venv/bin/python docs/wp/2017-batch/pass_20261226_blank.py      # about a minute
"""

from __future__ import annotations

import os
import sys
import tempfile
import warnings
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE)]
os.environ.update(RIETX_TELEMETRY="0", RIETX_COMPILED_THREADS="1", OPENBLAS_NUM_THREADS="1",
                  MPLBACKEND="Agg")


def frames():
    """(name, blank or missed, data, structure, instrument, limits)."""
    import numpy as np

    import rietx as rx
    from tests import test_acceptance_qpa_roundrobin as q
    from tests import test_instrument_hold_noise as h
    from tests import test_window_domain as w
    from tests.test_acceptance_si640c import BLANK

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "LaB6.cif"
        path.write_text(h.CIF, encoding="utf-8")
        lab6 = rx.Structure.from_cif(path)
    kapton = rx.read_pattern(BLANK)
    nac = w._protocol("nac")
    for name, st in (("LaB6", lab6), ("NAC", nac[1]),
                     ("corundum", rx.Structure(phases=[q.corundum_phase()]))):
        yield (f"empty Kapton capillary, {name} declared", "blank", kapton,
               st.model_copy(deep=True), h._start_instrument(), (3.0, 40.0))
    yield ("11-BM NAC, LaB6 declared", "missed", nac[0], lab6.model_copy(deep=True),
           h._start_instrument(), (3.0, 24.0))
    for name in ("corundum", "fluorite", "zincite"):
        yield (f"CPD {name}, LaB6 declared", "missed", rx.read_pattern(q.DATA / f"{name}.prn"),
               lab6.model_copy(deep=True), q.qarr_instrument(), None)
    data, _, ins, _, kw = w._protocol("lab6")
    yield ("NIST SRM 660c, corundum declared", "missed", data,
           rx.Structure(phases=[q.corundum_phase()]), ins, kw.get("two_theta_limits"))
    for seed in range(3):
        for height in (40.0, 400.0):
            hump = height * np.exp(-0.5 * ((h.TWO_THETA - 9.0) / 1.5) ** 2)
            base = np.asarray(h._pattern(lab6, h.A_TRUE, seed, 0.0).intensity)
            y = base + np.random.default_rng(100 + seed).poisson(hump)
            yield (f"synthetic hump of {height:g} counts, seed {seed}", "blank",
                   rx.PatternData(two_theta=h.TWO_THETA, intensity=y.astype(float)),
                   lab6.model_copy(deep=True), h._start_instrument(), None)
        for part in (1.0, 1 / 30, 1 / 300):
            yield (f"synthetic LaB6 5 % off, intensity {part:.2g}, seed {seed}", "missed",
                   h._pattern(lab6, h.A_TRUE, seed, 5e-4 * part),
                   h._with_cell(lab6, h.A_TRUE * 1.05), h._start_instrument(), None)


def main() -> None:
    import rietx as rx

    warnings.simplefilter("ignore")
    lines = ["# WP-2017, 2026-12-26: a frame no phase was seen in", "",
             "Written by `pass_20261226_blank.py`; its docstring says what a frame is.", "",
             "| Frame | Kind | Every phase unseen | Durbin-Watson d | Positive residual peaks |",
             "|---|---|---|---|---|"]
    for name, kind, data, st, ins, limits in frames():
        ref = rx.Refinement(st, ins, history=False)
        try:
            res = ref.fit(data, plan="mccusker_default",
                          **({"two_theta_limits": limits} if limits else {}))
        except Exception as exc:  # noqa: BLE001  a refused fit is a result
            lines.append(f"| {name} | {kind} | {type(exc).__name__}: {str(exc)[:90]} | | |")
            continue
        unseen = "PHASE_UNCONSTRAINED" in {d.code for d in res.diagnostics}
        peaks = ref.report().residual_peaks
        lines.append(f"| {name} | {kind} | {'yes' if unseen else 'no'} | "
                     f"{res.statistics.durbin_watson:.2f} | "
                     f"{sum(p.height_over_sigma > 0 for p in peaks)} |")
        print(lines[-1], flush=True)
    (HERE / "pass_20261226_blank_summary.md").write_bytes(("\n".join(lines) + "\n").encode())


if __name__ == "__main__":
    main()
