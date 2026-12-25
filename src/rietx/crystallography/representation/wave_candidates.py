"""The candidate (magnetic) superspace groups on a line of q, with the waves
each allows per site.

For a parent space group, a declared line of q and a kind, every group the
line's small irreps give (:mod:`.incommensurate`), each with its irrep's
characters and the number of free Fourier parameters
:func:`rietx.crystallography.superspace.constraints.allowed_waves` finds on
each site and harmonic.  It enumerates and picks none (DESIGN-RULES rule 1,
second kind): absences and a score are a later step.  It lives here, not in
``superspace/``, because ``superspace/`` imports nothing from
``representation/``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np

from ..superspace.constraints import (
    _action,
    _check_setting,
    _fixed_basis,
    _require_harmonic,
    _require_kind,
    _site_frame,
    _warn_bare_symbol,
)
from ..superspace.operators import SuperspaceGroup
from ..symmetry import SITE_TOL
from .incommensurate import (
    isotropy_superspace_groups,
    line_irreps,
    line_order_parameter,
    n1_superspace_group,
)


@dataclass(frozen=True, eq=False)
class WaveCandidate:
    """One group a small irrep on the line gives, with its per-site counts.

    The irrep is identified by ``characters`` (its characters on the coset
    representatives of ``little``, the little group G_k on the line), never by
    a label.  ``order_parameter_dimension`` is the dimension of the order
    parameter's subspace a multidimensional irrep's isotropy group fixes (the
    free real parameters of its modes; Gallego et al. 2016, *J. Appl. Cryst.*
    **49**, 1941, Fig. 6 prints it as n for one atom carrying each mode
    once), and ``None`` for a one-dimensional irrep's N = 1 group.  ``counts`` maps
    (site label, harmonic) to the number of free real parameters
    (:attr:`AllowedWaves.n_free`) the group allows there.
    """

    group: SuperspaceGroup
    characters: np.ndarray
    little: object
    irrep_dimension: int
    order_parameter_dimension: int | None
    counts: Mapping


def candidate_groups(space_group, q, *, lambdas, kind: str, sites,
                     harmonics: Sequence[int] = (1,)) -> tuple[WaveCandidate, ...]:
    """Every (magnetic) superspace group the small irreps on a line give,
    with the free-parameter counts each allows on each site.  No pick.

    ``space_group`` is the parent (any symbol gemmi resolves; one that names no
    setting where the tables hold several, such as ``"P 4/n m m"``, is read in
    the first, with a warning that names the others); ``q`` the
    declared line (``"(0,β,0)"`` or a :class:`.ModulationVector`); ``lambdas``
    the position on it, which the little group needs to be built at (the
    groups do not depend on it); ``kind`` one of :data:`WAVE_KINDS` (a moment
    gives magnetic groups, containing {1′|000½}; a displacement or an
    occupation gives superspace groups); ``sites`` the average structure's
    sites, a mapping label → position or a sequence (labelled by index), in
    the parent's setting; ``harmonics`` the n ≥ 1 to count.

    Each one-dimensional small irrep gives one group, by the N = 1 rule
    (:func:`~rietx.crystallography.representation.incommensurate.n1_superspace_group`);
    a larger one gives one per class of order-parameter directions
    (:func:`~rietx.crystallography.representation.incommensurate.isotropy_superspace_groups`).
    Perez-Mato, Ribeiro, Petříček & Aroyo (2012), *J. Phys.: Condens. Matter*
    **24**, 163201, §§ 3-4.  The list is enumerated, never ranked: absences
    and a score belong to a later step.
    """
    kind = _require_kind(kind)
    if isinstance(harmonics, (int, np.integer)):
        raise TypeError(f"harmonics is a sequence of integers n >= 1, such as "
                        f"({int(harmonics)},), not the bare integer {harmonics!r}")
    ns = [_require_harmonic(h) for h in harmonics]
    if isinstance(sites, Mapping):
        labelled = dict(sites)
    else:
        seq = list(sites)
        if seq and all(isinstance(x, (int, float, np.integer, np.floating)) for x in seq):
            raise TypeError(f"sites is a mapping label -> position or a sequence of "
                            f"positions, not one position {tuple(seq)!r}; pass "
                            f"[{tuple(seq)!r}]")
        labelled = dict(enumerate(seq))
    _warn_bare_symbol(space_group, labelled.values(), caller="candidate_groups")
    parity = "magnetic" if kind == "magnetic" else "displacive"
    out = []
    for irrep in line_irreps(space_group, q, lambdas):
        lop = line_order_parameter(irrep, kind=parity)
        if irrep.dimension == 1:
            found = [(n1_superspace_group(lop), None)]
        else:
            found = [(iso.group, int(iso.dimension))
                     for iso in isotropy_superspace_groups(lop)]
        for group, opd in found:
            _check_setting(group, space_group)
            counts = {}
            for label, pos in labelled.items():
                ops, r_nu, stab, _, _ = _site_frame(group, pos, SITE_TOL)
                for n in ns:
                    counts[(label, n)] = int(_fixed_basis(
                        [_action(ops[i], n, r_nu, kind) for i in stab]).shape[0])
            out.append(WaveCandidate(group=group,
                                     characters=np.array(irrep.characters),
                                     little=irrep.little,
                                     irrep_dimension=int(irrep.dimension),
                                     order_parameter_dimension=opd,
                                     counts=counts))
    return tuple(out)


__all__ = ["WaveCandidate", "candidate_groups"]
