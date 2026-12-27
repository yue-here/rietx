"""The candidate (magnetic) superspace groups on a line of q, with the waves
each allows per site.

For a parent space group, a declared line of q and a kind, the groups the
line's small irreps give (:mod:`.incommensurate`), each with its irrep's
characters and the number of free Fourier parameters
:func:`rietx.crystallography.superspace.constraints.allowed_waves` finds on
each site and harmonic.  A candidate group can be smaller than the parent, and
then a parent orbit splits into several of its orbits: every one is counted.
An irrep whose groups cannot be built is left out by name, and the list then
says it is incomplete.  It enumerates and picks none (DESIGN-RULES rule 1,
second kind): absences and a score are a later step.  It lives here, not in
``superspace/``, because ``superspace/`` imports nothing from
``representation/``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from numbers import Real

import numpy as np

from ..superspace.constraints import (
    _action,
    _check_setting,
    _fixed_basis,
    _hits,
    _require_harmonic,
    _require_items,
    _require_kind,
    _require_position,
    _require_space_group,
    _site_frame,
    _warn_bare_symbol,
    _warn_near_special,
)
from ..superspace.operators import SuperspaceGroup
from ..symmetry import _COINCIDENCE_TOL, OperatorGroup, SiteOrbit, as_group, site_orbit
from .incommensurate import (
    isotropy_superspace_groups,
    line_irreps,
    line_order_parameter,
    n1_superspace_group,
)


@dataclass(frozen=True, eq=False)
class SplitOrbit:
    """One orbit of a candidate group inside a site's parent orbit.

    ``position`` is a representative, a member of the parent orbit in [0, 1).
    For this orbit's waves pass it to
    :func:`rietx.crystallography.superspace.constraints.allowed_waves` with
    ``tol=orbit.tol``, the site tolerance the orbit was read at: the position is
    already snapped, and at the default tolerance one close to a higher
    special position can snap again, onto another orbit.  ``multiplicity`` is the orbit's number of
    positions in the parent's cell, and ``counts`` maps a harmonic to the
    orbit's number of free real parameters (:attr:`.AllowedWaves.n_free`).
    """

    position: np.ndarray
    multiplicity: int
    counts: Mapping
    tol: float


@dataclass(frozen=True, eq=False)
class WaveCandidate:
    """One group a small irrep on the line gives, with its per-site counts.

    The irrep is identified by ``characters`` (its characters on the coset
    representatives of ``little``, the little group G_k on the line), never by
    a label.  ``order_parameter_dimension`` is the dimension of the order
    parameter's subspace a multidimensional irrep's isotropy group fixes (the
    free real parameters of its modes; Gallego et al. 2016, *J. Appl. Cryst.*
    **49**, 1941, Fig. 6 prints it as n for one atom carrying each mode
    once), and ``None`` for a one-dimensional irrep's N = 1 group.

    ``orbits`` maps a site label to the orbits its parent orbit splits into
    under ``group`` (:class:`SplitOrbit`; one when it does not split), the
    first holding the given position.  Their multiplicities sum to the
    parent orbit's.  They are the orbits of the position snapped under the parent
    group: for the waves pass :class:`SplitOrbit`'s ``position`` and ``tol``, since
    ``group`` can snap a given position that is slightly off a special one elsewhere.
    """

    group: SuperspaceGroup
    characters: np.ndarray
    little: object
    irrep_dimension: int
    order_parameter_dimension: int | None
    orbits: Mapping

    @property
    def counts(self) -> dict:
        """(site label, harmonic) → the free real parameters the group allows on
        the whole parent orbit of the site, summed over :attr:`orbits`."""
        return {(label, n): sum(o.counts[n] for o in split)
                for label, split in self.orbits.items() for n in split[0].counts}


@dataclass(frozen=True, eq=False)
class LeftOutIrrep:
    """A small irrep of the line whose groups are not built, and why.

    ``characters``, ``little`` and ``irrep_dimension`` identify the irrep as
    :class:`WaveCandidate`'s do; ``reason`` is the refusal of
    :func:`~rietx.crystallography.representation.incommensurate.line_order_parameter`.
    """

    characters: np.ndarray
    little: object
    irrep_dimension: int
    reason: str


@dataclass(frozen=True, eq=False, repr=False)
class CandidateGroups:
    """The candidates on a line, and the irreps of the line left out.

    ``built`` holds the candidates of every irrep that can be built and
    ``left_out`` names each irrep that cannot (:class:`LeftOutIrrep`), so the
    list is ``complete`` when ``left_out`` is empty.  ``groups`` is the
    complete list: it raises ``ValueError``, naming what is missing, when the
    list is not.  The record is neither iterable nor sized, so a partial list
    is only ever read by its name, ``built``.
    """

    built: tuple[WaveCandidate, ...]
    left_out: tuple[LeftOutIrrep, ...]

    @property
    def complete(self) -> bool:
        """True when every small irrep of the line gave its groups."""
        return not self.left_out

    @property
    def groups(self) -> tuple[WaveCandidate, ...]:
        """Every candidate on the line; refused when an irrep was left out."""
        if self.left_out:
            raise ValueError(
                f"the candidate list is incomplete: {len(self.left_out)} irrep(s) of the "
                f"line are not in it ({_reasons(self.left_out)}). Read .built for the "
                f"{len(self.built)} candidate(s) of the other irreps and .left_out for these")
        return self.built

    def __repr__(self) -> str:
        state = ("complete" if self.complete else
                 f"INCOMPLETE, left out: {_reasons(self.left_out)}")
        return f"<CandidateGroups: {len(self.built)} built, {state}>"


def _reasons(left_out: Sequence[LeftOutIrrep]) -> str:
    """The irreps by dimension and characters, those with one reason together."""
    by_reason: dict[str, list[str]] = {}
    for x in left_out:
        chi = ", ".join(f"{complex(np.round(c, 4) + 0.0):.4g}" for c in x.characters)
        by_reason.setdefault(x.reason, []).append(f"{x.irrep_dimension}-dimensional ({chi})")
    return "; ".join(f"characters, in the order of little.rotations, {', '.join(names)}: {why}"
                     for why, names in by_reason.items())


def _split_orbits(group: SuperspaceGroup, parent: SiteOrbit, ns: Sequence[int],
                  kind: str) -> tuple[SplitOrbit, ...]:
    """The orbits of ``group`` that make up one orbit of its parent group.

    The members are already snapped onto the parent's special position, so the
    group's own stabilisers are read at the coincidence tolerance.
    """
    out = []
    covered: set[int] = set()
    for i, member in enumerate(parent.images):
        if i in covered:
            continue
        ops, r_nu, stab, images, _ = _site_frame(group, member, _COINCIDENCE_TOL)
        hit = {j for im in images for j in _hits(parent.images, im, _COINCIDENCE_TOL)}
        if len(hit) != len(images) or hit & covered:  # pragma: no cover - a subgroup partitions
            raise ArithmeticError(
                f"the group's orbit of {tuple(float(x) for x in member)} has {len(images)} "
                f"members, not a part of the parent orbit of {parent.multiplicity}")
        covered |= hit
        counts = {n: int(_fixed_basis([_action(ops[k], n, r_nu, kind)
                                       for k in stab]).shape[0]) for n in ns}
        out.append(SplitOrbit(position=np.array(r_nu), multiplicity=len(images),
                              counts=counts, tol=_COINCIDENCE_TOL))
    return tuple(out)


def candidate_groups(space_group, q, *, lambdas, kind: str, sites,
                     harmonics: Sequence[int] = (1,)) -> CandidateGroups:
    """The (magnetic) superspace groups the small irreps on a line give, with
    the free-parameter counts each allows on each site.  No pick.

    ``space_group`` is the parent (any symbol gemmi resolves; one that names no
    setting where the tables hold several, such as ``"P 4/n m m"``, is read in
    the first, with a warning that names the others); ``q`` the
    declared line (``"(0,β,0)"`` or a :class:`.ModulationVector`); ``lambdas``
    the position on it, which the little group needs to be built at (the
    groups do not depend on it); ``kind`` one of :data:`WAVE_KINDS` (a moment
    gives magnetic groups, containing {1′|000½}; a displacement or an
    occupation gives superspace groups); ``sites`` the average structure's
    sites, a mapping label → position or a sequence (labelled by index), in
    the parent's setting (one just off a special position, such as
    (0.333, 0.667, z), is not moved there, with a warning); ``harmonics``
    the n ≥ 1 to count.

    Each one-dimensional small irrep gives one group, by the N = 1 rule
    (:func:`~rietx.crystallography.representation.incommensurate.n1_superspace_group`);
    a larger one gives one per class of order-parameter directions
    (:func:`~rietx.crystallography.representation.incommensurate.isotropy_superspace_groups`).
    Perez-Mato, Ribeiro, Petříček & Aroyo (2012), *J. Phys.: Condens. Matter*
    **24**, 163201, §§ 3-4.  The list is enumerated, never ranked: absences
    and a score belong to a later step.

    Returns a :class:`CandidateGroups`.  Its ``groups`` is the list when every
    irrep of the line could be built.  Where some could not (on P 4/m along
    (0,0,γ), the two conjugate irreps that inversion pairs), ``groups`` raises,
    ``built`` holds the candidates of the others and ``left_out`` names each
    missing irrep with the reason.  When none could, the call raises
    ``NotImplementedError``.

    A site stands for its whole orbit under ``space_group``, which a smaller
    candidate group splits.  :attr:`WaveCandidate.counts` is the total over
    that parent orbit; :attr:`WaveCandidate.orbits` lists each split orbit
    with a representative position, its multiplicity, its own counts and the
    tolerance to read it back at.
    """
    kind = _require_kind(kind)
    if isinstance(space_group, OperatorGroup):
        raise TypeError(
            f"space_group is an OperatorGroup (label {space_group.label!r}), and an "
            f"irrep's order parameter is built in a tabulated setting found by its label, "
            f"not from the operation list. Pass the symbol of its setting, such as "
            f"'P 4/n m m:2'; for a setting that has no symbol, restate the structure in "
            f"one that has")
    _require_space_group(space_group, "a gemmi.SpaceGroup")
    if isinstance(harmonics, (int, np.integer)):
        raise TypeError(f"harmonics is a sequence of integers n >= 1, such as "
                        f"({int(harmonics)},), not the bare integer {harmonics!r}")
    ns = [_require_harmonic(h) for h in _require_items(
        harmonics, "harmonics", "a sequence of integers n >= 1, such as (1,)")]
    if isinstance(sites, Mapping):
        labelled = dict(sites)
    else:
        seq = _require_items(sites, "sites",
                             "a mapping label -> position or a sequence of positions")
        if seq and all(isinstance(x, Real) for x in seq):
            one = tuple(float(x) for x in seq)
            raise TypeError(f"sites is a mapping label -> position or a sequence of "
                            f"positions, not one position {one!r}; pass [{one!r}]")
        labelled = dict(enumerate(seq))
    positions = {label: _require_position(pos, f"site {label!r}")
                 for label, pos in labelled.items()}
    _warn_bare_symbol(space_group, positions.values(), caller="candidate_groups")
    _warn_near_special(as_group(space_group),
                       {f"site {label!r}": x for label, x in positions.items()},
                       caller="candidate_groups")
    parity = "magnetic" if kind == "magnetic" else "displacive"
    irreps = line_irreps(space_group, q, lambdas)
    parents = {label: site_orbit(as_group(space_group), pos)
               for label, pos in positions.items()}
    built, left_out = [], []
    for irrep in irreps:
        try:
            lop = line_order_parameter(irrep, kind=parity)
        except NotImplementedError as exc:
            left_out.append(LeftOutIrrep(characters=np.array(irrep.characters),
                                         little=irrep.little,
                                         irrep_dimension=int(irrep.dimension),
                                         reason=str(exc)))
            continue
        if irrep.dimension == 1:
            found = [(n1_superspace_group(lop), None)]
        else:
            found = [(iso.group, int(iso.dimension))
                     for iso in isotropy_superspace_groups(lop)]
        for group, opd in found:
            _check_setting(group, space_group)
            built.append(WaveCandidate(group=group,
                                       characters=np.array(irrep.characters),
                                       little=irrep.little,
                                       irrep_dimension=int(irrep.dimension),
                                       order_parameter_dimension=opd,
                                       orbits={label: _split_orbits(group, parent, ns, kind)
                                               for label, parent in parents.items()}))
    if not built:
        raise NotImplementedError(
            f"none of the line's {len(left_out)} small irreps can be built, so there is "
            f"no candidate group to list: {_reasons(left_out)}")
    return CandidateGroups(built=tuple(built), left_out=tuple(left_out))


__all__ = ["CandidateGroups", "LeftOutIrrep", "SplitOrbit", "WaveCandidate",
           "candidate_groups"]
