"""One search scored against several patterns (WP-2345).

A :class:`~rietx.solve.cost.SolveCost` holds one pattern's χ²(F) over its own
reflection list, at its own radiation.  Several of them on one search space add
up:

    χ²_data = Σ_k w_k·χ²_k(F_k),    χ²_floor = Σ_k w_k·χ²_floor,k,

with F_k the |F|² of the same atoms at pattern k's radiation and reflections,
and each χ²_k at its own closed-form scale.  With every w_k = 1 that is the
σ-weighted sum :class:`~rietx.joint.JointRefinement` minimises, the χ² of
independent data sets, and ``weights=`` is its argument: one positive number
per pattern.  FOX and TOPAS add their patterns' costs too (``docs/practice.md``
§ Several patterns in one structure-solution search).  Nothing here balances
one pattern against another.  A pattern that dominates shows in each one's own
χ²_k/χ²_floor,k, which the answer carries beside the total.

**One list, end to end.**  :class:`JointScattering` lays the patterns' frozen
reflection lists end to end, each stretch with its own amplitudes, and
:class:`JointCost` cuts the |F|² vector back into them.  So the tempering, the
polish and the kernels see one reflection list and one cost, and one pattern
through this path gives that pattern's own numbers bit for bit
(``tests/test_solve_patterns.py``).  A reflection two patterns share is summed
once per pattern.

**What must agree** (:func:`disagreement`).  The atoms are one set of
fractional coordinates, so every cost has to describe one cell in one setting,
extracted in one space group.  Fits of the same specimen do not return the same
cell: on Hill's PbSO₄ round-robin pair, separate Pawley fits differ by 0.21 %
in c.  :data:`SAME_CELL_RTOL` therefore
separates a second determination from another cell, and the reflection lists
are compared exactly where their ranges overlap, which catches another space
group.  A list says nothing about the cell it was made on, so two settings of
one group whose permuted axes lie within that bar of each other are not told
apart.  Costs from fits of one ``phase`` cannot differ so.
:func:`mispaired` reads the other likely slip, two lists in different orders:
an X-ray cost given the neutron instrument would be scored with scattering
lengths and nothing in the answer would say so.

Nothing here is exported from :mod:`rietx`.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from ..crystallography.metric import cell_from_metric
from .cost import NAMED_REFLECTIONS, SolveCost
from .moves import Radiation, Scattering, SearchSpace

#: The largest difference between two cells that still count as one, on each
#: axis as a fraction of its length and on the metric's off-diagonal terms in
#: the same units.  *(Chosen: WP-2345, 2026-12-22 — ConQuest's default
#: tolerance for a cell search of the Cambridge Structural Database, chosen
#: there for "typical experimental errors, and for the average difference in
#: cell dimensions observed between determinations at room and reduced
#: temperatures", User Guide 2020.1 § 12.2.1.)*
SAME_CELL_RTOL = 0.015


@dataclass(frozen=True)
class JointCost:
    """Several patterns' costs as one (module docstring).

    It answers what a search asks of a :class:`~rietx.solve.cost.SolveCost`:
    ``chi2_batch``, ``chi2_floor`` and the reflection list.  A vector of |F|²
    here is the patterns' vectors end to end, as :class:`JointScattering`
    returns them.
    """

    costs: tuple[SolveCost, ...]
    weights: tuple[float, ...]

    @property
    def d(self) -> np.ndarray:
        return np.concatenate([c.d for c in self.costs])

    @property
    def b(self) -> np.ndarray:
        """Each pattern's b at its weight, end to end."""
        return np.concatenate([w * c.b for w, c in zip(self.weights, self.costs, strict=True)])

    @property
    def chi2_floor(self) -> float:
        return float(sum(w * c.chi2_floor
                         for w, c in zip(self.weights, self.costs, strict=True)))

    def chi2_patterns(self, f2: np.ndarray) -> np.ndarray:
        """(patterns, R): each pattern's own χ², its weight not applied, for a
        stack (R, Σ N_k) of |F|² vectors."""
        f2 = np.atleast_2d(np.asarray(f2, dtype=np.float64))
        out, lo = [], 0
        for c in self.costs:
            hi = lo + len(c.d)
            out.append(c.chi2_batch(f2[:, lo:hi]))
            lo = hi
        return np.array(out)

    def chi2_batch(self, f2: np.ndarray) -> np.ndarray:
        """Σ_k w_k·χ²_k for a stack (R, Σ N_k) of |F|² vectors."""
        each = self.chi2_patterns(f2)
        total = self.weights[0] * each[0]
        for w, x in zip(self.weights[1:], each[1:], strict=True):
            total = total + w * x
        return total


class JointScattering(Scattering):
    """|F|² of one search space over several patterns' reflection lists laid
    end to end, each stretch at its own radiation (module docstring)."""

    def __init__(self, space: SearchSpace, costs: Sequence[SolveCost],
                 radiations: Sequence[Radiation]):
        parts = [Scattering(space, c.hkl, c.d, r)
                 for c, r in zip(costs, radiations, strict=True)]
        self.space = space
        self.hkl = np.concatenate([p.hkl for p in parts])
        self.d = np.concatenate([p.d for p in parts])
        self.q = np.ascontiguousarray(np.concatenate([p.q for p in parts]))
        self.ht = np.ascontiguousarray(np.concatenate([p.ht for p in parts]))
        self.amp_a = np.concatenate([p.amp_a for p in parts], axis=1)
        # f″ is a pattern's own: 0 over the reflections of one that has none
        self.amp_b = (None if all(p.amp_b is None for p in parts) else np.concatenate(
            [np.zeros_like(p.amp_a) if p.amp_b is None else p.amp_b for p in parts], axis=1))
        self.compiled_used = {"orbit_sums": 0, "orbit_sums_one": 0}


def _reflections(rows) -> str:
    names = ", ".join(str(tuple(int(v) for v in h)) for h in rows[:NAMED_REFLECTIONS])
    more = len(rows) - NAMED_REFLECTIONS
    return names + (f" and {more} more" if more > 0 else "")


def _cell_text(gstar: np.ndarray) -> str:
    a, b, c, al, be, ga = cell_from_metric(np.linalg.inv(gstar))
    return f"{a:.4f} {b:.4f} {c:.4f} Å, {al:.2f} {be:.2f} {ga:.2f}°"


def _absent(a: SolveCost, b: SolveCost) -> np.ndarray:
    """The reflections of ``a``'s list that ``b``'s lacks, or holds with
    another multiplicity, where ``b``'s cell puts them inside ``b``'s range."""
    held = {tuple(h): float(m) for h, m in zip(b.hkl.tolist(), b.multiplicity, strict=True)}
    d = 1.0 / np.sqrt(np.einsum("ni,ij,nj->n", a.hkl, b.gstar, a.hkl))
    inside = (d >= b.d.min()) & (d <= b.d.max())
    odd = [held.get(tuple(h)) != float(m)
           for h, m in zip(a.hkl.tolist(), a.multiplicity, strict=True)]
    return a.hkl[inside & np.array(odd)]


def disagreement(costs: Sequence[SolveCost]) -> str | None:
    """Why these costs are not one phase's in one cell, naming the pattern, or
    ``None`` where they agree (module docstring).  Every later cost is compared
    with the first."""
    if len(costs) == 1:
        return None
    for k, c in enumerate(costs):
        if c.gstar is None:
            return f"pattern {k}'s cost states no cell: build it with SolveCost.from_pawley"
        if not c.chi2_floor > 0.0:
            return (f"pattern {k}'s χ² floor is {c.chi2_floor:g}, not positive, so its share "
                    "of the search has no scale")
    first = costs[0]
    g0 = np.linalg.inv(first.gstar)
    scale = np.sqrt(np.outer(np.diag(g0), np.diag(g0)))
    for k, c in enumerate(costs[1:], start=1):
        off = float(np.max(np.abs(np.linalg.inv(c.gstar) - g0) / (2.0 * scale)))
        if off > SAME_CELL_RTOL:
            return (f"pattern {k}'s cost was extracted on another cell than pattern 0's: "
                    f"{_cell_text(c.gstar)} against {_cell_text(first.gstar)}, "
                    f"{100 * off:.2g} % apart where {100 * SAME_CELL_RTOL:g} % is the most two "
                    "determinations of one cell are taken to differ by. Give each pattern's "
                    "cost on the same phase, in the same setting")
        for a, b, ia, ib in ((first, c, 0, k), (c, first, k, 0)):
            rows = _absent(a, b)
            if len(rows):
                return (f"pattern {ia}'s cost holds {len(rows)} reflection(s) that pattern "
                        f"{ib}'s lacks, or counts with another multiplicity, inside pattern "
                        f"{ib}'s own range ({_reflections(rows)}), so the two were extracted in "
                        "different space groups. Extract every pattern in the phase's group")
    return None


def mispaired(costs: Sequence[SolveCost], instruments: Sequence) -> str | None:
    """Why ``instruments[k]`` is not the instrument of ``costs[k]``, or ``None``.

    Two tests, neither with a tolerance: the probe differs, or another of the
    instruments has a first wavelength nearer the cost's than its own does.  The
    second is asked only where one of the two resonates (``source.dispersion``):
    a wavelength reaches the search through f′ and f″ alone, so any other
    exchange moves no number.  A cost that records no probe or wavelength (one
    built by hand) is not judged."""
    neutron = [ins.source.kind.startswith("neutron") for ins in instruments]
    for k, (c, n) in enumerate(zip(costs, neutron, strict=True)):
        if c.neutron is not None and c.neutron != n:
            probe = {True: "a neutron", False: "an X-ray"}
            return (f"pattern {k}'s cost was extracted with {probe[c.neutron]} source and its "
                    f"instrument has {probe[n]} one: give each cost the instrument of its own "
                    "fit, in the same order")
    lam = [float(getattr(ins.source, "primary_wavelength", np.inf)) for ins in instruments]
    resonant = [getattr(ins.source, "dispersion", None) is not None for ins in instruments]
    for k, c in enumerate(costs):
        if c.wavelength is None:
            continue
        gap = [abs(x - c.wavelength) for x in lam]
        j = min((j for j in range(len(lam)) if neutron[j] == neutron[k]), key=gap.__getitem__)
        if gap[j] < gap[k] and (resonant[j] or resonant[k]):
            return (f"pattern {k}'s cost was extracted at {c.wavelength:.5g} Å, which is "
                    f"instrument {j}'s wavelength ({lam[j]:.5g} Å) and not instrument {k}'s "
                    f"({lam[k]:.5g} Å): give each cost the instrument of its own fit, in the "
                    "same order")
    return None


__all__ = ["SAME_CELL_RTOL", "JointCost", "JointScattering", "disagreement", "mispaired"]
