"""WP-2053's probe: can a pattern tell a split pair from one elongated atom?

Issue #1010's toy, rebuilt as a script: Pnma, constant-wavelength neutrons at
1.5 Å, 10-150° 2θ (d_min 0.78 Å), about 2×10⁴ counts at the strongest point.
O1 sits on the mirror at y = 1/4 (Wyckoff 4c).  Two arms draw the data:

* ``split``: O1 is a pair at ±d/2 along b across the mirror, a general atom
  at occupancy 1/2 with an isotropic B of 0.6 Å².
* ``single``: O1 is one atom on the mirror whose U along b is larger by d²/4
  (Bachmann & Schulz 1984, *Acta Cryst.* A40, 668: the two share their first
  and second moments).

Each pattern is fitted twice, as the issue's probe did: M1, the split pair with
an isotropic B and the occupancy held at 1/2; and M0a, one atom on the mirror
with an anisotropic U, started at U₀ + d²/4 along b.  Δχ² = χ²(M0a) − χ²(M1),
unreduced, so a positive number favours the split pair.  M0a has two more free
parameters than M1 (four U^ij against one B, two coordinates against three).

Beside each refit stands what :meth:`~rietx.Refinement.split_site_tests`
predicts without refitting, from each fit: from M1 it is χ²(M0a) − χ²(M1), and
from M0a χ²(M1) − χ²(M0a), so it should read the refit's Δχ² and its negative.
"-" is a fit holding no site the test qualifies (M0a's O1 with its major axis
in the mirror, or isotropic).

Run from the repository root::

    .venv/bin/python -m tests.split_site_probe            # noise-free, then seeds 0-2
    .venv/bin/python -m tests.split_site_probe --seeds 5  # noise-free, then seeds 0-4

Each row takes about two seconds.  The fits' plots go to ``tests/output/``.
A synthetic toy only: no measured data enters it.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

import rietx as rx
from rietx.schemas.plan import CLOSING_WINDOW_TOL

P = rx.Parameter
#: O1's index in the toy's atom list
O1 = 2
#: the b axis, Å: the split runs along it, across the mirror at y = 1/4
B_AXIS = 7.69
#: the isotropic B of the truth's O1, Å², and the matching U
B0 = 0.6
U0 = B0 / (8 * np.pi ** 2)
GRID = np.arange(10.0, 150.0, 0.05)
#: the split distances the issue's table runs over, Å
DISTANCES = (0.0, 0.05, 0.10, 0.15, 0.20, 0.30)
#: where the fits start a split, Å: d = 0 is a pair the solver cannot leave
START_FLOOR = 0.02
FREE = rx.Stage("all", ["phases.*.scale", "phases.*.atoms.*.dof.*",
                        "phases.*.atoms.*.biso", "phases.*.atoms.*.adp.*"])


def toy(o1_y: float, occ: float = 1.0, aniso: rx.AnisoU | None = None) -> rx.Phase:
    """WP-2052's Pnma toy with O1 at (0.49, ``o1_y``, 0.07)."""
    def atom(lab, sp, x, y, z, b, o=1.0, an=None):
        return rx.Atom(label=lab, species=sp, x=P(value=x), y=P(value=y),
                       z=P(value=z), occ=P(value=o), biso=P(value=b), aniso=an)
    return rx.Phase(
        name="toy", space_group="P n m a", scale=P(value=0.016023),
        cell=rx.Cell(a=P(value=5.74), b=P(value=B_AXIS), c=P(value=5.54),
                     alpha=P(value=90.0), beta=P(value=90.0),
                     gamma=P(value=90.0)),
        atoms=[atom("A", "La", 0.05, 0.25, 0.99, 0.4),
               atom("Bs", "Mn", 0.0, 0.0, 0.5, 0.3),
               atom("O1", "O", 0.49, o1_y, 0.07, B0, occ, aniso),
               atom("O2", "O", 0.28, 0.04, 0.72, 0.6)])


def split_toy(d: float) -> rx.Phase:
    """O1 as a pair d apart across the mirror; one atom on it at d = 0."""
    if d == 0.0:
        return toy(0.25)
    return toy(0.25 + d / (2 * B_AXIS), occ=0.5)


def single_toy(d: float) -> rx.Phase:
    """O1 on the mirror, its U along b larger than U₀ by d²/4."""
    return toy(0.25, aniso=rx.AnisoU.from_values([U0, U0 + d * d / 4, U0, 0, 0, 0]))


def instrument() -> rx.Instrument:
    instr = rx.Instrument.constant_wavelength_neutron(1.5, fwhm_deg=0.3)
    return instr.model_copy(update={"background": rx.BackgroundChebyshev(
        coefficients=[P(value=200.0)] + [P(value=0.0)] * 3)})


def pattern(phase: rx.Phase, seed: int | None) -> rx.PatternData:
    """The phase's pattern, noise-free (``seed=None``) or Poisson-sampled."""
    y = np.asarray(rx.Refinement(rx.Structure(phases=[phase]), instrument(),
                                 history=False).predict(GRID))
    if seed is not None:
        y = np.random.default_rng(seed).poisson(y).astype(float)
    return rx.PatternData(two_theta=GRID.tolist(), intensity=y.tolist(),
                          sigma=np.sqrt(np.maximum(y, 1.0)).tolist())


def fit(phase: rx.Phase, data: rx.PatternData):
    """One stage over scale, coordinates and displacements, then the closing one.

    The closing windows are declared, because ``predict`` draws the truth on
    them (WP-2052's fixture states why).
    """
    ref = rx.Refinement(rx.Structure(phases=[phase]), instrument(), history=False)
    res = ref.fit(data, plan=rx.RefinementPlan(
        stages=[FREE], closing_window_tol=CLOSING_WINDOW_TOL), telemetry=False)
    return ref, res


def chi2(res) -> float:
    """Σ((y_obs − y_calc)/σ)², unreduced, over the fitted channels."""
    r = (np.asarray(res.y_obs) - np.asarray(res.y_calc)) / res.sig()
    return float(r @ r)


def row(arm: str, d: float, seed: int | None) -> dict:
    """Both fits of one pattern and the refit Δχ² = χ²(M0a) − χ²(M1)."""
    truth = split_toy(d) if arm == "split" else single_toy(d)
    data = pattern(truth, seed)
    start = max(d, START_FLOOR)
    ref1, res1 = fit(split_toy(start), data)
    ref0, res0 = fit(single_toy(start), data)
    pred = {}
    for name, ref in (("M1", ref1), ("M0a", ref0)):
        rows = _quiet_tests(ref, data)
        pred[name] = rows[0].delta_chi2 if rows else None
    o1 = ref1.structure.phases[0].atoms[O1]
    u = ref0.structure.phases[0].atoms[O1].aniso.values()
    return {"arm": arm, "d": d, "seed": seed, "data": data,
            "fits": {"M1": (ref1, res1), "M0a": (ref0, res0)},
            "chi2_M1": chi2(res1), "chi2_M0a": chi2(res0),
            "delta_chi2": chi2(res0) - chi2(res1),
            "predicted_M1": pred["M1"], "predicted_M0a": pred["M0a"],
            "d_M1": 2 * abs(o1.y.value - 0.25) * B_AXIS,
            # U⊥ is the mean of the a-c block's principal values, its trace / 2
            "bound_M0a": 2 * np.sqrt(max(u[1] - 0.5 * (u[0] + u[2]), 0.0))}


def _quiet_tests(ref, data):
    """The test on O1; where O1 does not qualify, the warning saying so is the
    probe's "-"."""
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        return ref.split_site_tests(data, sites=["O1"])


def _num(v) -> str:
    return "      -" if v is None else f"{v:+7.1f}"


def _plot(r: dict) -> None:
    from rietx.viz.plots import plot_result

    out = Path(__file__).parent / "output"
    out.mkdir(exist_ok=True)
    tag = f"split_site_probe_{r['arm']}_{r['d']:.2f}_{r['seed']}"
    for name, (_, res) in r["fits"].items():
        plot_result(res, path=str(out / f"{tag}_{name}.png"))
        # the high-angle end, where the fourth-order difference lives
        plot_result(res, path=str(out / f"{tag}_{name}_high.png"),
                    two_theta_limits=(110.0, 150.0))


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seeds", type=int, default=3,
                    help="Poisson seeds per row after the noise-free one")
    args = ap.parse_args(argv)
    seeds = [None, *range(args.seeds)]
    print("arm     d (Å)  seed   χ²(M1)    χ²(M0a)   Δχ²      from M1  from M0a"
          "  M1's d   M0a's 2√(U22−U⊥)")
    for arm in ("split", "single"):
        for d in DISTANCES:
            for seed in seeds:
                r = row(arm, d, seed)
                print(f"{arm:7s} {d:5.2f}  {'-' if seed is None else seed!s:>4}  "
                      f"{r['chi2_M1']:8.1f}  {r['chi2_M0a']:8.1f}  "
                      f"{r['delta_chi2']:+7.1f}  {_num(r['predicted_M1'])}  "
                      f"{_num(r['predicted_M0a'])}   {r['d_M1']:7.3f}  {r['bound_M0a']:7.3f}",
                      flush=True)
                if d == DISTANCES[-1] and seed == 0:
                    _plot(r)


if __name__ == "__main__":
    main()
