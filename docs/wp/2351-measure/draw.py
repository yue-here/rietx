"""WP-2351 intensity case: draw a three-phase Cu Ka Bragg-Brentano pattern,
convolve a one-sided truncated exponential tail onto it, fit without one."""
import sys
from pathlib import Path

import numpy as np

import rietx as rx
from rietx.model.forward import compile_model
from rietx.params.vector import ParameterTable
from rietx.schemas.instrument import BackgroundChebyshev

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tests.test_acceptance_qpa_roundrobin import corundum_phase, fluorite_phase, zincite_phase  # noqa: E402

LN = np.log(0.001)


def truth():
    phases = [corundum_phase(), zincite_phase(), fluorite_phase()]
    scales = {"corundum": 4.0e-3, "zincite": 2.4e-3, "fluorite": 3.0e-3}
    for p in phases:
        p.scale.value = scales[p.name]
        p.lor_size.value = 0.02
    s = rx.Structure(phases=phases)
    ins = rx.Instrument.bragg_brentano(radiation="CuKa")
    ins.profile.u.value = 0.004
    ins.profile.v.value = -0.002
    ins.profile.w.value = 0.0025
    ins.profile.x.value = 0.015
    ins.background = BackgroundChebyshev(
        coefficients=[rx.Parameter(value=v) for v in (300.0, -50.0, 25.0)])
    return s, ins


def evaluate(s, ins, tt):
    pat = rx.PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    model = compile_model(s, ins, pat, mode="rietveld")
    t = ParameterTable(s, ins)
    return model.evaluate(t.decode(t.x0()))


def tail(tt_fine, y_fine, m_of):
    """Convolve a unit-area truncated exponential, K(t) ~ exp(ln(0.001) t/|m|)
    on 0 <= t <= |m|.  m < 0 moves intensity from a point at p to p - t.

    Each source point spreads its own intensity over its own tail, with m read
    at the source, so the area is conserved where m varies with angle."""
    step = tt_fine[1] - tt_fine[0]
    out = np.zeros_like(y_fine)
    m = m_of(tt_fine)
    for j in range(len(tt_fine)):
        mj = m[j]
        n = int(np.ceil(abs(mj) / step))
        if n == 0:
            out[j] += y_fine[j]
            continue
        t = np.arange(n + 1) * step
        k = np.exp(LN * t / abs(mj))
        k[0] *= 0.5
        k[-1] *= 0.5
        k /= k.sum()
        i = j + np.arange(n + 1) * (-1 if mj < 0 else 1)
        ok = (i >= 0) & (i < len(y_fine))
        np.add.at(out, i[ok], k[ok] * y_fine[j])
    return out


def draw(m_of, seed=11, lo=10.0, hi=130.0, step=0.02, sub=10):
    s, ins = truth()
    fine = np.arange(lo - 2, hi + 2 + 1e-9, step / sub)
    y = evaluate(s, ins, fine)
    yt = y if m_of is None else tail(fine, y, m_of)
    keep = (fine >= lo - 1e-9) & (fine <= hi + 1e-9)
    tt, yt = fine[keep][::sub], yt[keep][::sub]
    rng = np.random.default_rng(seed)
    yobs = rng.poisson(np.maximum(yt, 1.0)).astype(float)
    return rx.PatternData(two_theta=tt.tolist(), intensity=yobs.tolist()), yt
