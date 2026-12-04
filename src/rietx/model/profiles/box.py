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
§ Monochromator box).  The derivation is from Bragg's law alone, written
here; the shape it gives, a convolution with a box whose width follows an
equation, is what TOPAS's ``hat`` convolution offers (Technical Reference
Table 2-3; ``docs/practice.md`` § An equation over a reflection).  The line shape is then

    Ω_b(x) = (1/b) ∫_{−b/2}^{b/2} pV(x − s) ds = [C(x + b/2) − C(x − b/2)] / b

with C the cumulative function of the unit-area pseudo-Voigt of FWHM Γ and
mixing η (:mod:`.pseudovoigt`):

    C_L(x) = 1/2 + arctan(2x/Γ)/π,    C_G(x) = [1 + erf(2√ln2 · x/Γ)]/2,
    C = η C_L + (1 − η) C_G.

Each difference is taken without cancellation.  The Lorentzian one is
arctan p − arctan q with p − q = 2b/Γ > 0, which is
atan2(2b/Γ, 1 + (4x² − b²)/Γ²) on every branch.  The Gaussian one is
½[erf(z₊) − erf(z₋)] across the centre and a difference of erfc in either
tail, where erf would lose its digits to 1.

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
"""

from __future__ import annotations

import math

from ...backend import get_backend
from .pseudovoigt import _4LN2, pseudo_voigt_derivs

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


def _cdf_differences(x, gamma, b):
    """(ΔC_L, ΔC_G): the two components' cumulative functions differenced
    across the box [x − b/2, x + b/2], each without cancellation."""
    xp = get_backend()
    dcl = xp.arctan2(2.0 * b / gamma,
                     1.0 + (4.0 * x * x - b * b) / (gamma * gamma)) / xp.pi
    zp = _GAUSS_Z * (x + 0.5 * b) / gamma
    zm = _GAUSS_Z * (x - 0.5 * b) / gamma
    # each branch is evaluated everywhere and selected; all three are finite
    # at every input, so the unselected ones carry no NaN into a trace
    right = 0.5 * (xp.erfc(zm) - xp.erfc(zp))
    left = 0.5 * (xp.erfc(-zp) - xp.erfc(-zm))
    centre = 0.5 * (xp.erf(zp) - xp.erf(zm))
    dcg = xp.where(zm > 0.0, right, xp.where(zp < 0.0, left, centre))
    return dcl, dcg


def _closed_inputs(gamma, b):
    """b with the small boxes lifted to the switch, so the closed form never
    divides by a zero box on the branch the mask discards."""
    xp = get_backend()
    return xp.where(_small(gamma, b), BOX_SERIES_RATIO * gamma, b)


def _omega(x, gamma, eta, b):
    """Ω_b, and the closed form's (ΔC_L, ΔC_G, b_safe) for the partials."""
    xp = get_backend()
    bs = _closed_inputs(gamma, b)
    dcl, dcg = _cdf_differences(x, gamma, bs)
    closed = (eta * dcl + (1.0 - eta) * dcg) / bs
    p0 = pseudo_voigt_derivs(x, gamma, eta)[0]
    series = p0
    for t, w in zip(_GL_T, _GL_W, strict=True):
        s = 0.5 * t * b
        series = series + w * ((pseudo_voigt_derivs(x + s, gamma, eta)[0] - p0)
                               + (pseudo_voigt_derivs(x - s, gamma, eta)[0] - p0))
    return xp.where(_small(gamma, b), series, closed), dcl, dcg, bs


def pv_box(x, gamma, eta, b):
    """Unit-area Ω_b at offsets ``x`` (degrees), FWHM Γ, mixing η, box width b.

    Broadcasts like :func:`.pseudovoigt.pseudo_voigt`.  b = 0 gives the
    pseudo-Voigt in :func:`.pseudovoigt.pseudo_voigt_basis`' arithmetic,
    exactly.
    """
    return _omega(x, gamma, eta, b)[0]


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
    xp = get_backend()
    omega, dcl, dcg, bs = _omega(x, gamma, eta, b)
    small = _small(gamma, b)
    # closed form, at the lifted box
    p_hi, dx_hi, _g_hi, _e_hi = pseudo_voigt_derivs(x + 0.5 * bs, gamma, eta)
    p_lo, dx_lo, _g_lo, _e_lo = pseudo_voigt_derivs(x - 0.5 * bs, gamma, eta)
    c_dx = (p_hi - p_lo) / bs
    c_de = (dcl - dcg) / bs
    c_dg = -((x + 0.5 * bs) * p_hi - (x - 0.5 * bs) * p_lo) / (gamma * bs)
    c_omega = (eta * dcl + (1.0 - eta) * dcg) / bs
    c_db = (0.5 * (p_hi + p_lo) - c_omega) / bs
    # the quadrature, at the box itself
    _p0, s_dx, s_dg, s_de = pseudo_voigt_derivs(x, gamma, eta)
    d0x, d0g, d0e = s_dx, s_dg, s_de
    s_db = 0.0 * s_dx
    for t, w in zip(_GL_T, _GL_W, strict=True):
        s = 0.5 * t * b
        _a, ax, ag, ae = pseudo_voigt_derivs(x + s, gamma, eta)
        _c, cx, cg, ce = pseudo_voigt_derivs(x - s, gamma, eta)
        s_dx = s_dx + w * ((ax - d0x) + (cx - d0x))
        s_dg = s_dg + w * ((ag - d0g) + (cg - d0g))
        s_de = s_de + w * ((ae - d0e) + (ce - d0e))
        s_db = s_db + w * (0.5 * t) * (ax - cx)
    return (omega,
            xp.where(small, s_dx, c_dx),
            xp.where(small, s_dg, c_dg),
            xp.where(small, s_de, c_de),
            xp.where(small, s_db, c_db))

