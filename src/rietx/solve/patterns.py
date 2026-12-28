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
extracted in one space group.  Two of the ways to break that are refused,
neither by a tolerance: reflection lists that differ where the patterns'
ranges overlap, which is another space group, and a cell that comes nearer
another pattern's when its axes are put in another order its absences allow.
The third is not
seen: another choice of cell that keeps the reflection list and the axis order,
such as β for 180° − β, or c for −(a + c) in P 2₁.  One set of coordinates does
not describe both, and only the reported cells show it.

How far apart two determinations of one cell may lie is reported and not
judged.  On Hill's PbSO₄ round-robin pair, separate Pawley fits differ by
0.21 %; a molecular crystal measured warm and cold can differ by several times
that and is still one structure.  Each pattern's cell stands in the answer
(:class:`~rietx.solve.solution.SolvePattern`) for the caller to compare.  Each
pattern's |F|² is taken at its own cell, so the difference costs the sum no
accuracy; what it asks is whether one set of coordinates holds at both.

:func:`mispaired` reads the other likely slip, two lists in different orders:
an X-ray cost given the neutron instrument would be scored with scattering
lengths and nothing in the answer would say so.

Nothing here is exported from :mod:`rietx`.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import combinations, permutations

import numpy as np

from ..crystallography.metric import cell_from_metric
from ..schemas.instrument import NEUTRON_SOURCE_KINDS
from .cost import NAMED_REFLECTIONS, SolveCost
from .moves import Radiation, Scattering, SearchSpace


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


def _reads_as(b: SolveCost, order: tuple[int, ...], a: SolveCost) -> bool:
    """Whether ``b``'s list with its axes in ``order`` is still ``a``'s, inside
    ``a``'s range.  Indices are compared without their signs: a representative's
    signs are its orbit's convention, and no reflection condition of a group
    with two exchangeable axes reads them."""
    held = {(*map(abs, h), float(m))
            for h, m in zip(a.hkl.tolist(), a.multiplicity, strict=True)}
    hkl = b.hkl[:, list(order)]
    d = 1.0 / np.sqrt(np.einsum("ni,ij,nj->n", hkl, a.gstar, hkl))
    inside = (d >= a.d.min()) & (d <= a.d.max())
    return all((*map(abs, h), float(m)) in held
               for h, m in zip(hkl[inside].tolist(), b.multiplicity[inside], strict=True))


def _axis_order(a: SolveCost, b: SolveCost) -> str | None:
    """The order of ``b``'s axes that brings its metric nearer ``a``'s than the
    order given does, or ``None``.  An order the absences or multiplicities rule
    out is not one: P n m a's axes are named by its conditions, so a perovskite
    whose a and c cross on cooling keeps its setting."""
    ga, gb = np.linalg.inv(a.gstar), np.linalg.inv(b.gstar)
    scale = np.sqrt(np.outer(np.diag(ga), np.diag(ga)))
    gap = {p: float(np.max(np.abs(gb[np.ix_(p, p)] - ga) / scale))
           for p in permutations(range(3)) if p == (0, 1, 2) or _reads_as(b, p, a)}
    best = min(gap, key=gap.__getitem__)
    # equal axes tie, and the inverse leaves a tie apart by rounding
    if gap[(0, 1, 2)] - gap[best] < 1e-9:
        return None
    return " ".join("abc"[i] for i in best)


def disagreement(costs: Sequence[SolveCost]) -> str | None:
    """Why these costs are not one phase's in one setting, naming the patterns,
    or ``None`` where no test tells them apart (module docstring).  Every pair
    is compared, so the order of the list does not matter."""
    if len(costs) == 1:
        return None
    for k, c in enumerate(costs):
        if c.gstar is None:
            return f"pattern {k}'s cost states no cell: build it with SolveCost.from_pawley"
        if not c.chi2_floor > 0.0:
            return (f"pattern {k}'s χ² floor is {c.chi2_floor:g}, not positive, so its share "
                    "of the search has no scale")
    for (i, a), (k, b) in combinations(enumerate(costs), 2):
        for x, y, ix, iy in ((a, b, i, k), (b, a, k, i)):
            rows = _absent(x, y)
            if len(rows):
                return (f"pattern {ix}'s cost holds {len(rows)} reflection(s) that pattern "
                        f"{iy}'s lacks, or counts with another multiplicity, inside pattern "
                        f"{iy}'s own range ({_reflections(rows)}), so the two were extracted in "
                        "different space groups. Extract every pattern in the phase's group")
        order = _axis_order(a, b)
        if order is not None:
            return (f"pattern {k}'s cell ({_cell_text(b.gstar)}) is nearer pattern {i}'s "
                    f"({_cell_text(a.gstar)}) with its axes in the order {order}, so the two "
                    "costs were extracted in different settings, or in fits that do not agree "
                    "which of two near-equal axes is which. Extract both on the same phase, "
                    "with one cell")
    return None


def mispaired(costs: Sequence[SolveCost], instruments: Sequence) -> str | None:
    """Why ``instruments[k]`` is not the instrument of ``costs[k]``, or ``None``.

    Two tests, neither with a tolerance: the probe differs, or another of the
    instruments has a first wavelength nearer the cost's than its own does.  A
    wavelength reaches the search through f′ and f″ alone, and the answer names
    each pattern by it.  Pass each fit's *fitted* instrument: a cost keeps
    its refined wavelength, which can lie nearer another pattern's nominal one.
    Not judged: a cost that records no probe or wavelength (one built by hand),
    and a wrong X-ray wavelength no listed instrument is nearer to."""
    neutron = [ins.source.kind in NEUTRON_SOURCE_KINDS for ins in instruments]
    for k, (c, n) in enumerate(zip(costs, neutron, strict=True)):
        if c.neutron is not None and c.neutron != n:
            probe = {True: "a neutron", False: "an X-ray"}
            return (f"pattern {k}'s cost was extracted with {probe[c.neutron]} source and its "
                    f"instrument has {probe[n]} one: give each cost the instrument of its own "
                    "fit, in the same order")
    lam = [float(getattr(ins.source, "primary_wavelength", np.inf)) for ins in instruments]
    for k, c in enumerate(costs):
        if c.wavelength is None:
            continue
        gap = [abs(x - c.wavelength) for x in lam]
        j = min((j for j in range(len(lam)) if neutron[j] == neutron[k]), key=gap.__getitem__)
        if gap[j] < gap[k]:
            return (f"pattern {k}'s cost was extracted at {c.wavelength:.5g} Å, which is "
                    f"instrument {j}'s wavelength ({lam[j]:.5g} Å) and not instrument {k}'s "
                    f"({lam[k]:.5g} Å): give each cost the instrument of its own fit, in the "
                    "same order")
    return None


__all__ = ["JointCost", "JointScattering", "disagreement", "mispaired"]
