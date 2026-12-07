"""The pseudo-Voigt convolved with a centred box: a flat-topped line (WP-2324).

A constant-wavelength diffractometer with no collimator between monochromator
and specimen sees the monochromator as an extended source.  Each incident
direction ε at the specimen comes from a different point of the crystal, so
over a uniformly lit crystal ε is uniform over a width w.  The monochromator
couples direction and wavelength: from Bragg's law at its own angle θ_M,
Δλ/λ = cot θ_M · Δθ_M.  A ray reaching the specimen ε off the nominal beam
lands Δ(2θ) = ±ε + 2 tan θ · Δλ/λ from its line, and Δθ_M is ∓ε for a crystal
of narrow mosaic, so in the arrangement where the two terms oppose

    Δ(2θ) = ε · (1 − 2 tan θ / tan θ_M).

A uniform ε of width w therefore convolves every line with a centred box of
full width w·|1 − 2 tan θ / tan θ_M|, zero at the focusing angle and growing on
both sides of it.  A mosaic crystal fed a collimated beam moves the zero, and a
pure wavelength band has none.  rietx refines the general linear form

    b(θ) = | box_a + box_b · tan θ |           (degrees 2θ)

of which those are special values (``docs/docs/theory/profiles.md``,
§ Monochromator box).

**Source.**  The coupling of the specimen's angle to the monochromator's
through tan θ / tan θ_M is the one of Caglioti, Paoletti & Ricci (1958),
*Nucl. Instrum.* 3, 223-228 (doi:10.1016/0369-643X(58)90029-X), whose
resolution law (the U, V, W of :mod:`.caglioti`) treats Gaussian
transmissions.  The flat-topped case here, a uniform ε over a crystal of
narrow mosaic, is not stated there as far as we know: the paper is not held
as full text, so that is not checked.  The derivation above is from Bragg's
law, written here; the shape it gives, a convolution with a box whose width
follows an equation, is what TOPAS's ``hat`` convolution offers (Technical
Reference Table 2-3; ``docs/practice.md`` § An equation over a reflection).

**One sign.**  (box_a, box_b) and (-box_a, -box_b) draw one width to the bit.
The derivation's form has box_a = w, the monochromator's full angular
width, so a stage that frees box_a leaves it at box_a >= 0: its commit flips
both coefficients when the fit ended on the mirror
(``ParameterTable._canonicalise_box_sign``), and a saved profile or a series
trajectory carries one sign.  The line shape is then

    Ω_b(x) = (1/b) ∫_{−b/2}^{b/2} pV(x − s) ds = [C(x + b/2) − C(x − b/2)] / b

with C the cumulative function of the unit-area pseudo-Voigt of FWHM Γ and
mixing η (:mod:`.pseudovoigt`):

    C_L(x) = 1/2 + arctan(2x/Γ)/π,    C_G(x) = [1 + erf(2√ln2 · x/Γ)]/2,
    C = η C_L + (1 − η) C_G.

Each difference is taken without cancellation.  The Lorentzian one is
arctan p − arctan q with p − q = 2b/Γ > 0, which is
atan2(2b/Γ, 1 + (4x² − b²)/Γ²) on every branch.  The Gaussian one is
½[erf(z₊) − erf(z₋)] across the centre and a difference of erfc in either
tail, where erf would lose its digits to 1.  Ω_b is even in x, so the two
tails are one expression in |x|: with z_hi and z_lo the box's far and near
edges from |x|, the tail is ½[erfc(z_lo) − erfc(z_hi)] and the centre
½[erf(z_hi) − erf(z_lo)].

**Small boxes take a quadrature.**  The differences divided by b lose digits
as b → 0, and ∂Ω_b/∂b loses them fastest (a centred box is even in b, so
Ω_b = pV + b²·pV''/24 + …).  Below :data:`BOX_SERIES_RATIO` · Γ the box mean
is a :data:`BOX_GL_ORDER`-point Gauss–Legendre sum, written as pV(x) plus the
weighted node differences, so that b = 0 gives pV exactly.  The switch is
where the two branches' errors cross (the constant's comment has the
numbers), so it is below either branch's own error.

The partials share the same pieces (P = pV, D = ∂C/∂Γ = −(x/Γ)·P):

    ∂Ω_b/∂x = [P(x + b/2) − P(x − b/2)] / b
    ∂Ω_b/∂η = [ΔC_L − ΔC_G] / b
    ∂Ω_b/∂Γ = [D(x + b/2) − D(x − b/2)] / b
    ∂Ω_b/∂b = [(P(x + b/2) + P(x − b/2))/2 − Ω_b] / b

**One spelling.**  :func:`pv_box`, :func:`pv_box_basis` and the Ω that
:func:`pv_box_derivs` returns are the same arithmetic, bit for bit, so the
forward model and the analytic Jacobian's bases cannot disagree about the
line they draw.  (The plain pseudo-Voigt has two spellings for a historical
reason, :func:`.pseudovoigt.pseudo_voigt_basis`; the box has no history.)
The small-box branch draws on :func:`.pseudovoigt.pseudo_voigt_derivs`' own
arithmetic.

Every operation is the backend's (``xp``), the branch choices are element-wise
``where`` masks, and each branch is fed safe inputs, so the traced backends
differentiate it as they do the plain profile.

**numpy evaluates one branch per element; the values are the masks'.**  Both
choices are known before any transcendental is taken.  The small-box switch
reads Γ and b alone, which are one number per reflection, so a batched call
sends each row to the closed form or to the quadrature and never to both.
The Gaussian difference takes erfc on the tail elements and erf on the centre
ones, each gathered by boolean index.  Each element sees the expression
the mask form would have selected for it, on the same operands, so the two
forms agree bit for bit (``tests/test_monochromator_box.py`` holds them
``array_equal``).  The mask form stays: it is the traced backends' path, and
numpy's own wherever the switch is not one value per leading row.
"""

from __future__ import annotations

import math

import numpy as np
import scipy.special

from ...backend import get_backend
from .pseudovoigt import _4LN2, pseudo_voigt_basis, pseudo_voigt_derivs

#: Below this many FWHM, a box's mean is the Gauss–Legendre sum instead of the
#: closed form.  Arithmetic: the closed form's rounding grows as the box
#: shrinks (∂Ω_b/∂b divides a difference of size b²·pV'' by b, so its error is
#: about ε·pV/b against a value of b·pV''), and the quadrature's truncation
#: shrinks as (b/Γ)^(2n).  At 0.05 the two are measured at about 2e-12 and
#: 4e-13 of ∂Ω_b/∂b's peak, and about 2e-15 and 1e-16 of Ω_b's
#: (η ∈ {0, 0.5, 1}, against 40-digit arithmetic;
#: ``tests/test_monochromator_box.py``), so the switch moves no value by more than
#: either branch's own error.
BOX_SERIES_RATIO = 0.05
#: The Gauss–Legendre order of the small-box branch.  Five points integrate a
#: polynomial of degree 9 exactly, so the truncation is O((b/Γ)^10): 1e-16 of
#: Ω_b at the switch.  Three points would need a switch near 3e-3, where the
#: closed form's ∂Ω_b/∂b keeps only seven digits (measured as above).
BOX_GL_ORDER = 5

# the positive nodes of the five-point rule on [−1, 1] and their weights,
# halved so the five weights sum to 1 (a mean over the box, not an integral);
# the centre node's weight is what the pairs leave, so it never appears
_GL_T = (math.sqrt(5.0 - 2.0 * math.sqrt(10.0 / 7.0)) / 3.0,
         math.sqrt(5.0 + 2.0 * math.sqrt(10.0 / 7.0)) / 3.0)
_GL_W = ((322.0 + 13.0 * math.sqrt(70.0)) / 1800.0,
         (322.0 - 13.0 * math.sqrt(70.0)) / 1800.0)
#: 2√ln2: the Gaussian CDF's argument per unit x/Γ
_GAUSS_Z = math.sqrt(_4LN2)


def box_width(two_theta_deg, box_a, box_b):
    """b(θ) = |box_a + box_b · tan θ| in degrees 2θ, at peak positions in 2θ.

    θ is half the position the line is drawn at, so a shift of the peak moves
    its box with it.  The traced backends differentiate |·| to sign(·), which
    is 0 at the focusing zero, where Ω_b's own slope in b vanishes anyway.
    """
    xp = get_backend()
    return xp.abs(box_a + box_b * xp.tan(xp.radians(two_theta_deg) * 0.5))


def _small(gamma, b):
    """Element-wise: the box is below the closed form's switch."""
    return b < BOX_SERIES_RATIO * gamma


def _on_numpy() -> bool:
    """Whether the bound backend is numpy, where a mask can be read before
    the work it selects is done (module docstring)."""
    return get_backend().name == "numpy"


def _gauss_difference(x, gamma, b):
    """ΔC_G: the Gaussian's cumulative function differenced across the box
    [x − b/2, x + b/2], without cancellation.

    Folded onto |x| (Ω_b is even in x): erfc at both edges where the whole
    box lies in one tail, erf at both where it straddles the centre.
    """
    xp = get_backend()
    ax = xp.abs(x)
    zhi = _GAUSS_Z * (ax + 0.5 * b) / gamma
    zlo = _GAUSS_Z * (ax - 0.5 * b) / gamma
    tail = zlo > 0.0
    if _on_numpy():
        # gathered, evaluated and scattered back by boolean index.  Never the
        # ufuncs' ``where=``: scipy 1.17's special functions return wrong
        # values under it and corrupt memory (measured on erf, erfc, i0e and
        # gammaln with numpy 2.4.6; scipy 1.18.1 is correct), and 1.17 is the
        # newest scipy a Python 3.11 install resolves to.
        zhi, zlo = np.broadcast_arrays(zhi, zlo)
        tail = zlo > 0.0
        centre = ~tail
        near = np.empty(zlo.shape)
        far = np.empty(zlo.shape)
        near[tail] = scipy.special.erfc(zlo[tail])
        far[tail] = scipy.special.erfc(zhi[tail])
        near[centre] = scipy.special.erf(zhi[centre])
        far[centre] = scipy.special.erf(zlo[centre])
        return 0.5 * (near - far)
    # both branches are evaluated everywhere and selected; each is finite at
    # every input, so the unselected one carries no NaN into a trace
    near = xp.where(tail, xp.erfc(zlo), xp.erf(zhi))
    far = xp.where(tail, xp.erfc(zhi), xp.erf(zlo))
    return 0.5 * (near - far)


def _closed(x, gamma, eta, b):
    """(Ω_b, ΔC_L, ΔC_G) by the closed form.  ``b`` is nonzero: a caller
    selecting between branches lifts the small boxes first."""
    xp = get_backend()
    dcl = xp.arctan2(2.0 * b / gamma,
                     1.0 + (4.0 * x * x - b * b) / (gamma * gamma)) / xp.pi
    dcg = _gauss_difference(x, gamma, b)
    return (eta * dcl + (1.0 - eta) * dcg) / b, dcl, dcg


def _closed_omega(x, gamma, eta, b):
    return (_closed(x, gamma, eta, b)[0],)


def _closed_derivs(x, gamma, eta, b):
    """The closed form's (Ω_b, ∂/∂x, ∂/∂Γ, ∂/∂η, ∂/∂b), from the pseudo-Voigt
    at the box's two edges (module docstring)."""
    omega, dcl, dcg = _closed(x, gamma, eta, b)
    hi = x + 0.5 * b
    lo = x - 0.5 * b
    p_hi = pseudo_voigt_basis(hi, gamma, eta)
    p_lo = pseudo_voigt_basis(lo, gamma, eta)
    return (omega,
            (p_hi - p_lo) / b,
            -(hi * p_hi - lo * p_lo) / (gamma * b),
            (dcl - dcg) / b,
            (0.5 * (p_hi + p_lo) - omega) / b)


def _series_omega(x, gamma, eta, b):
    """Ω_b by the Gauss–Legendre sum, as pV(x) plus the weighted node
    differences, so that b = 0 gives pV exactly."""
    p0 = pseudo_voigt_basis(x, gamma, eta)
    series = p0
    for t, w in zip(_GL_T, _GL_W, strict=True):
        s = 0.5 * t * b
        series = series + w * ((pseudo_voigt_basis(x + s, gamma, eta) - p0)
                               + (pseudo_voigt_basis(x - s, gamma, eta) - p0))
    return (series,)


def _series_derivs(x, gamma, eta, b):
    """The quadrature's five: :func:`.pseudovoigt.pseudo_voigt_derivs`'
    columns summed over the shifted nodes, and ∂/∂b as
    Σ w_k (t_k/2)·∂pV/∂x(x ± b·t_k/2)."""
    p0, d0x, d0g, d0e = pseudo_voigt_derivs(x, gamma, eta)
    series, s_dx, s_dg, s_de = p0, d0x, d0g, d0e
    s_db = 0.0 * d0x
    for t, w in zip(_GL_T, _GL_W, strict=True):
        s = 0.5 * t * b
        a, ax, ag, ae = pseudo_voigt_derivs(x + s, gamma, eta)
        c, cx, cg, ce = pseudo_voigt_derivs(x - s, gamma, eta)
        series = series + w * ((a - p0) + (c - p0))
        s_dx = s_dx + w * ((ax - d0x) + (cx - d0x))
        s_dg = s_dg + w * ((ag - d0g) + (cg - d0g))
        s_de = s_de + w * ((ae - d0e) + (ce - d0e))
        s_db = s_db + w * (0.5 * t) * (ax - cx)
    return series, s_dx, s_dg, s_de, s_db


def _by_mask(closed, series, x, gamma, eta, b):
    """Both branches everywhere, selected element-wise: the traced backends'
    path.  The closed form is fed the small boxes lifted to the switch, so it
    never divides by a zero box on the elements the mask discards."""
    xp = get_backend()
    small = _small(gamma, b)
    got_c = closed(x, gamma, eta, xp.where(small, BOX_SERIES_RATIO * gamma, b))
    got_s = series(x, gamma, eta, b)
    return tuple(xp.where(small, s, c) for s, c in zip(got_s, got_c, strict=True))


def _by_rows(closed, series, x, gamma, eta, b):
    """numpy: each leading row through its own branch only, or ``None`` where
    the switch is not one value per leading row (module docstring)."""
    small = np.asarray(_small(gamma, b))
    if not small.any():
        return closed(x, gamma, eta, b)
    if small.all():
        return series(x, gamma, eta, b)
    n = small.shape[0]
    if small.size != n or np.ndim(x) != small.ndim or np.shape(x)[0] != n:
        return None
    rows = small.reshape(n)

    def take(a, sel):
        a = np.asarray(a)
        return a[sel] if a.ndim and a.shape[0] == n else a

    shape = np.broadcast_shapes(np.shape(x), np.shape(gamma), np.shape(eta),
                                np.shape(b))
    out = None
    for sel, branch in ((~rows, closed), (rows, series)):
        got = branch(take(x, sel), take(gamma, sel), take(eta, sel), take(b, sel))
        if out is None:
            out = tuple(np.empty(shape) for _ in got)
        for plane, vals in zip(out, got, strict=True):
            plane[sel] = vals
    return out


def _evaluate(closed, series, x, gamma, eta, b):
    if _on_numpy():
        got = _by_rows(closed, series, x, gamma, eta, b)
        if got is not None:
            return got
    return _by_mask(closed, series, x, gamma, eta, b)


def pv_box(x, gamma, eta, b):
    """Unit-area Ω_b at offsets ``x`` (degrees), FWHM Γ, mixing η, box width b.

    Broadcasts like :func:`.pseudovoigt.pseudo_voigt`.  b = 0 gives the
    pseudo-Voigt in :func:`.pseudovoigt.pseudo_voigt_basis`' arithmetic,
    exactly.
    """
    return _evaluate(_closed_omega, _series_omega, x, gamma, eta, b)[0]


def pv_box_basis(x, gamma, eta, b):
    """Ω_b for a Jacobian caller that wants no partials: :func:`pv_box`
    itself, named for the seat the plain profile's basis spelling holds."""
    return pv_box(x, gamma, eta, b)


def pv_box_derivs(x, gamma, eta, b):
    """(Ω_b, ∂Ω_b/∂x, ∂Ω_b/∂Γ, ∂Ω_b/∂η, ∂Ω_b/∂b), closed forms.

    The module docstring has the formulas.  The small-box branch is the
    quadrature of :func:`.pseudovoigt.pseudo_voigt_derivs`' columns at the
    shifted nodes, and ∂/∂b there is Σ w_k (t_k/2)·∂pV/∂x(x + b·t_k/2), so the
    partials, like Ω_b, take pV's own at b = 0.
    """
    return _evaluate(_closed_derivs, _series_derivs, x, gamma, eta, b)
