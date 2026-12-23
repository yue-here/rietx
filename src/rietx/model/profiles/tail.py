"""The pseudo-Voigt convolved with a one-sided, truncated exponential (WP-2351).

A flat specimen spreads each line to one side.  X-rays that enter the
specimen are diffracted below its surface and reach the detector displaced,
and a beam's footprint on a tilted plate lights a strip whose ends sit at
different distances from the focusing circle.  Each effect moves part of a
line's intensity by an amount that is never negative, so the line acquires a
tail on one side only.  Transparency decays as an exponential in the depth,
which gives the exponential profile of Cheary & Coelho (1992), *J. Appl.
Cryst.* 25, 109-121, eqs. (14)-(16).  The kernel here is that exponential,
truncated where it has fallen to :data:`TAIL_TRUNCATION` of its value at the
line, as TOPAS's ``exp_conv_const`` truncates it (TOPAS Technical Reference
v8, the convolution keywords; ``docs/practice.md`` § A one-sided tail on a
constant-wavelength line):

    K_m(s) = κ·e^{−κ s} / (1 − e^{−κ|m|})    for s between 0 and m, else 0
    κ = ln(1000) / |m|

in degrees 2θ.  The extent m is signed: m < 0 puts the tail on the low-angle
side, which is where transparency and a footprint put it.  At s = m the kernel
is 0.001 of its value at s = 0, so 1 − e^{−κ|m|} = 0.999 for every m, and the
kernel has unit area.  Its vertex, s = 0, sits at the reflection's position,
so the tail moves the line's centroid by m·⟨t⟩, :data:`TAIL_MEAN_FRACTION`
of the extent.

The line is

    Ω_m(x) = ∫ K_m(s)·pV(x − s) ds

with pV the unit-area pseudo-Voigt of FWHM Γ and mixing η
(:mod:`.pseudovoigt`).  A mirror takes m < 0 onto m > 0, since pV is even:
Ω_m(x) = Ω_{|m|}(−x).

**The closed form.**  The untruncated one-sided exponential of rate κ
convolved with each component is a closed form, and truncation at |m| is the
same convolution started again from |m| with weight e^{−κ|m|} = 0.001:

    Ω_{|m|}(y) = [E(y) − 0.001·E(y − |m|)] / 0.999,
    E = η·E_L + (1 − η)·E_G.

These are the decay halves of the back-to-back pair of Von Dreele, Jorgensen
& Windsor (1982), *J. Appl. Cryst.* 15, 581-589, eqs. (10)-(16), in the
limit of an instantaneous rise, as :mod:`.tof` evaluates them:

    E_G(y) = (κ/2)·g·erfcx(z),   z = (κσ² − y)/(σ√2),   g = e^{−y²/2σ²},
    E_L(y) = −(κ/π)·Im[e^Q E₁(Q)],   Q = −κy + iκΓ/2,

with σ = Γ/√(8 ln 2), so that one Γ serves both halves as it does in the
Thompson-Cox-Hastings pseudo-Voigt (:mod:`.tof`, decision 2).  The erfcx and
the scaled E₁ are :mod:`.tof`'s own, written on the backend op set, so every
backend draws this kernel.  Below z = 0 the Gaussian half takes the
reflection 2e^v − g·erfcx(|z|), v = (κ/2)(κσ² − 2y), which is reached only
where v < 0 (VD82 p. 584; :func:`.tof._gauss_parts`).

The partials take the same pieces.  With f the component's own profile at y:

    ∂E/∂y = κ·(f − E)
    ∂E_G/∂κ = E_G/κ + (κσ² − y)·E_G − κσ²·G
    ∂E_L/∂κ = E_L/κ − Im[Q·e^Q E₁(Q)]/π
    ∂E_G/∂Γ = [κ²σ·(E_G − G) − κ·y·G/σ] / √(8 ln 2)
    ∂E_L/∂Γ = −(κ²/2π)·Re[e^Q E₁(Q) − 1/Q]

and ∂Ω/∂|m| chains κ' = −κ/|m| through both evaluations, the second also
through its argument y − |m|.

**Small extents take a quadrature.**  As |m| → 0, κ → ∞ and the closed
form's partial in |m| is a difference of terms of size E/κ that cancel to
size pV'/κ², so its digits go as |m| shrinks.  It is also undefined at
m = 0.  Below :data:`TAIL_SERIES_RATIO`·Γ the line is the
:data:`TAIL_GAUSS_ORDER`-point Gauss rule of the kernel's own weight,
e^{−ln(1000)·t} on t ∈ [0, 1]:

    Ω_m(x) = Σ_k W_k·pV(x − m·t_k),

written as pV(x) plus the weighted differences, so that m = 0 gives the
pseudo-Voigt exactly.  The nodes and weights are constants
(:data:`_GAUSS_T`, :data:`_GAUSS_W`), computed to 60 digits by the
Stieltjes procedure and Golub & Welsch (1969), *Math. Comp.* 23, 221-230;
``tests/test_exponential_tail.py`` derives them again.  The rule is exact for
a polynomial in t of degree 2n − 1, so its error falls as (|m|/Γ)^{2n}, and
it reads m with its sign, so it needs no mirror.

**Through zero.**  The rule makes Ω_m continuous through m = 0, where it is
the pseudo-Voigt, and its partial in m is −⟨t⟩·∂pV/∂x there.  Unlike the
box's (:mod:`.box`), the column does not vanish at zero: a tail first moves
the line, and only then changes its shape.  So an extent freed from 0 has a
gradient, and it is a shift's gradient there.  A shift of the same angle law
and an extent are told apart only by the shape, at second order.

**One spelling.**  :func:`pv_tail`, :func:`pv_tail_basis` and the Ω that
:func:`pv_tail_derivs` returns are the same arithmetic, bit for bit (the
box's rule, :mod:`.box`).  The branch choice is an element-wise mask on m and
Γ, one number each per reflection; numpy sends each leading row through its
own branch only, and the traced backends evaluate both on safe inputs and
select.
"""

from __future__ import annotations

import math

import numpy as np

from ...backend import get_backend
from .pseudovoigt import _components, pseudo_voigt_basis, pseudo_voigt_derivs
from .tof import SQRT_8LN2, _erfcx_abs, scaled_exp1

#: The kernel's value at its far end, as a fraction of its value at the line:
#: TOPAS's truncation of ``exp_conv_const`` (named practice; the
#: Technical Reference's convention, not a physical constant).
TAIL_TRUNCATION = 0.001
#: The kernel's area before normalising, 1 − :data:`TAIL_TRUNCATION`.
_TAIL_MASS = 1.0 - TAIL_TRUNCATION
#: ln(1/:data:`TAIL_TRUNCATION`): the decay rate times the extent.
TAIL_DECAY = math.log(1.0 / TAIL_TRUNCATION)
#: ⟨t⟩ of the kernel's weight on [0, 1]: the line's centroid moves by this
#: fraction of m, 1/ln(1000) − 0.001/0.999 = 0.1437...
TAIL_MEAN_FRACTION = 1.0 / TAIL_DECAY - TAIL_TRUNCATION / _TAIL_MASS

#: Below this many FWHM, a tail is the Gauss rule rather than the closed form.
#: Set where the two branches' errors cross.  Against 40-digit numerical
#: convolution (η ∈ {0, 1}, 61 offsets over ±6Γ), ∂Ω/∂m from the closed form
#: keeps 8.7e-12 of its peak at |m| = 0.1Γ and 4.3e-11 at 0.15Γ (its digits go
#: as κ grows, and the Lorentzian's E₁ sets the floor), and from the rule
#: 2.2e-14 at 0.1Γ, 2.8e-12 at 0.15Γ and 6.5e-11 at 0.2Γ (its truncation grows
#: as (|m|/Γ)^12).  So the rule is the better branch up to about 0.18Γ for a
#: Lorentzian line and further for a Gaussian one; 0.15 sits below the worst
#: crossing.  Ω itself is within 2e-14 of its peak on either branch there.
#: ``tests/test_exponential_tail.py`` asserts the switch.  *(Chosen: WP-2351,
#: 2026-12-15 — below the measured crossing.)*
TAIL_SERIES_RATIO = 0.15
#: The order of the Gauss rule: six points integrate a polynomial in t of
#: degree 11 exactly.  Five would put the crossing lower, where the closed form
#: has fewer digits left.
TAIL_GAUSS_ORDER = 6

# The Gauss rule of the weight e^{−ln(1000)·t}/∫ on t ∈ [0, 1], six points,
# weights summing to 1 (a mean over the kernel, not an integral); 60-digit
# Stieltjes + Golub-Welsch, rounded to double (module docstring).
_GAUSS_T = (0.021293018720056118901, 0.11154823092851192219,
            0.27043984597615075516, 0.48765117526040620963,
            0.73428863976849685213, 0.93972458124491801025)
_GAUSS_W = (0.32577140666428931885, 0.40152369580120818136,
            0.20366668365522623354, 0.056978127260072707053,
            0.010515615798135428952, 0.0015444708210681302443)


def _small(gamma, m):
    """Element-wise: the extent is below the closed form's switch."""
    xp = get_backend()
    return xp.abs(m) < TAIL_SERIES_RATIO * gamma


def _on_numpy() -> bool:
    return get_backend().name == "numpy"


# ---------------------------------------------------------------------------
# the closed form, for an extent a = |m| > 0, at y = sign(m)·x
# ---------------------------------------------------------------------------
def _one_sided(y, gamma, kappa):
    """(E_L, E_G, S(Q), Q, σ): the untruncated tail of rate κ on each
    component, at y."""
    xp = get_backend()
    sigma = gamma / SQRT_8LN2
    s2 = sigma * sigma
    z = (kappa * s2 - y) / (sigma * math.sqrt(2.0))
    v = 0.5 * kappa * (kappa * s2 - 2.0 * y)
    g = xp.exp(-(y * y) / (2.0 * s2))
    gz = g * _erfcx_abs(z)
    b_term = xp.where(z >= 0.0, gz, 2.0 * xp.exp(xp.minimum(v, 0.0)) - gz)
    e_g = 0.5 * kappa * b_term
    q = -kappa * y + 1j * (0.5 * kappa * gamma)
    sq = scaled_exp1(q)
    e_l = -(kappa / math.pi) * xp.imag(sq)
    return e_l, e_g, sq, q, sigma


def _closed(x, gamma, eta, m):
    """(Ω_m, E-differences) by the closed form; ``m`` nonzero."""
    xp = get_backend()
    sgn = xp.where(m < 0.0, -1.0, 1.0)
    a = xp.abs(m)
    y = sgn * x
    kappa = TAIL_DECAY / a
    l0, g0, *_ = _one_sided(y, gamma, kappa)
    l1, g1, *_ = _one_sided(y - a, gamma, kappa)
    dl = (l0 - TAIL_TRUNCATION * l1) / _TAIL_MASS
    dg = (g0 - TAIL_TRUNCATION * g1) / _TAIL_MASS
    return eta * dl + (1.0 - eta) * dg, dl, dg


def _closed_omega(x, gamma, eta, m):
    return (_closed(x, gamma, eta, m)[0],)


def _parts(y, gamma, eta, kappa):
    """The two halves and E's partials in y, κ and Γ at one argument:
    (E_L, E_G, E_y, E_κ, E_Γ)."""
    xp = get_backend()
    e_l, e_g, sq, q, sigma = _one_sided(y, gamma, kappa)
    _u, lor, gau = _components(y, gamma)
    s2 = sigma * sigma
    e_y = kappa * (eta * (lor - e_l) + (1.0 - eta) * (gau - e_g))
    el_k = e_l / kappa - xp.imag(q * sq) / math.pi
    eg_k = e_g / kappa + (kappa * s2 - y) * e_g - kappa * s2 * gau
    e_k = eta * el_k + (1.0 - eta) * eg_k
    el_gam = -(kappa * kappa / (2.0 * math.pi)) * xp.real(sq - 1.0 / q)
    eg_gam = (kappa * kappa * sigma * (e_g - gau) - kappa * y * gau / sigma) / SQRT_8LN2
    e_gam = eta * el_gam + (1.0 - eta) * eg_gam
    return e_l, e_g, e_y, e_k, e_gam


def _closed_derivs(x, gamma, eta, m):
    """The closed form's (Ω, ∂/∂x, ∂/∂Γ, ∂/∂η, ∂/∂m) (module docstring)."""
    xp = get_backend()
    sgn = xp.where(m < 0.0, -1.0, 1.0)
    a = xp.abs(m)
    y = sgn * x
    kappa = TAIL_DECAY / a
    l0, g0, y0, k0, gm0 = _parts(y, gamma, eta, kappa)
    l1, g1, y1, k1, gm1 = _parts(y - a, gamma, eta, kappa)
    t = TAIL_TRUNCATION
    # Ω exactly as _closed spells it (one spelling)
    dl = (l0 - t * l1) / _TAIL_MASS
    dg = (g0 - t * g1) / _TAIL_MASS
    omega = eta * dl + (1.0 - eta) * dg
    d_y = (y0 - t * y1) / _TAIL_MASS
    d_gam = (gm0 - t * gm1) / _TAIL_MASS
    d_eta = dl - dg
    dk_da = -kappa / a
    d_a = ((k0 - t * k1) * dk_da + t * y1) / _TAIL_MASS
    return omega, sgn * d_y, d_gam, d_eta, sgn * d_a


# ---------------------------------------------------------------------------
# the Gauss rule, for small |m| (either sign, and m = 0)
# ---------------------------------------------------------------------------
def _series_omega(x, gamma, eta, m):
    p0 = pseudo_voigt_basis(x, gamma, eta)
    series = p0
    for t, w in zip(_GAUSS_T, _GAUSS_W, strict=True):
        series = series + w * (pseudo_voigt_basis(x - m * t, gamma, eta) - p0)
    return (series,)


def _series_derivs(x, gamma, eta, m):
    """The rule's five: :func:`.pseudovoigt.pseudo_voigt_derivs`' columns
    summed over the shifted nodes, and ∂/∂m as −Σ W_k t_k·∂pV/∂x(x − m t_k)."""
    p0, d0x, d0g, d0e = pseudo_voigt_derivs(x, gamma, eta)
    series, s_dx, s_dg, s_de = p0, d0x, d0g, d0e
    s_dm = 0.0 * d0x
    for t, w in zip(_GAUSS_T, _GAUSS_W, strict=True):
        a, ax, ag, ae = pseudo_voigt_derivs(x - m * t, gamma, eta)
        series = series + w * (a - p0)
        s_dx = s_dx + w * (ax - d0x)
        s_dg = s_dg + w * (ag - d0g)
        s_de = s_de + w * (ae - d0e)
        s_dm = s_dm - (w * t) * ax
    return series, s_dx, s_dg, s_de, s_dm


# ---------------------------------------------------------------------------
# the branch choice
# ---------------------------------------------------------------------------
def _by_mask(closed, series, x, gamma, eta, m):
    """Both branches everywhere, selected element-wise: the traced backends'
    path.  The closed form is fed the small extents lifted to the switch,
    with their sign, so it never divides by a zero extent on the elements the
    mask discards."""
    xp = get_backend()
    small = _small(gamma, m)
    lifted = xp.where(m < 0.0, -1.0, 1.0) * TAIL_SERIES_RATIO * gamma
    got_c = closed(x, gamma, eta, xp.where(small, lifted, m))
    got_s = series(x, gamma, eta, m)
    return tuple(xp.where(small, s, c) for s, c in zip(got_s, got_c, strict=True))


def _by_rows(closed, series, x, gamma, eta, m):
    """numpy: each leading row through its own branch only, or ``None`` where
    the switch is not one value per leading row (:mod:`.box`'s rule)."""
    small = np.asarray(_small(gamma, m))
    if not small.any():
        return closed(x, gamma, eta, m)
    if small.all():
        return series(x, gamma, eta, m)
    n = small.shape[0]
    if small.size != n or np.ndim(x) != small.ndim or np.shape(x)[0] != n:
        return None
    rows = small.reshape(n)

    def take(a, sel):
        a = np.asarray(a)
        return a[sel] if a.ndim and a.shape[0] == n else a

    shape = np.broadcast_shapes(np.shape(x), np.shape(gamma), np.shape(eta),
                                np.shape(m))
    out = None
    for sel, branch in ((~rows, closed), (rows, series)):
        got = branch(take(x, sel), take(gamma, sel), take(eta, sel), take(m, sel))
        if out is None:
            out = tuple(np.empty(shape) for _ in got)
        for plane, vals in zip(out, got, strict=True):
            plane[sel] = vals
    return out


def _evaluate(closed, series, x, gamma, eta, m):
    if _on_numpy():
        got = _by_rows(closed, series, x, gamma, eta, m)
        if got is not None:
            return got
    return _by_mask(closed, series, x, gamma, eta, m)


def tail_extent_floor(gamma):
    """The smallest |m| the closed form is evaluated at: below it, the rule."""
    return TAIL_SERIES_RATIO * gamma


def pv_tail(x, gamma, eta, m):
    """Unit-area Ω_m at offsets ``x`` (degrees), FWHM Γ, mixing η, signed
    extent m (degrees; m < 0 tails to low angle).

    Broadcasts like :func:`.pseudovoigt.pseudo_voigt`.  m = 0 gives the
    pseudo-Voigt in :func:`.pseudovoigt.pseudo_voigt_basis`' arithmetic,
    exactly.
    """
    return _evaluate(_closed_omega, _series_omega, x, gamma, eta, m)[0]


def pv_tail_basis(x, gamma, eta, m):
    """Ω_m for a Jacobian caller that wants no partials: :func:`pv_tail`
    itself, named for the seat the plain profile's basis spelling holds."""
    return pv_tail(x, gamma, eta, m)


def pv_tail_derivs(x, gamma, eta, m):
    """(Ω_m, ∂Ω/∂x, ∂Ω/∂Γ, ∂Ω/∂η, ∂Ω/∂m), closed forms (module docstring).

    The Ω returned is :func:`pv_tail`'s to the bit.
    """
    return _evaluate(_closed_derivs, _series_derivs, x, gamma, eta, m)


# ---------------------------------------------------------------------------
# the tailed line's width, for the compile's consumers that read a FWHM
# ---------------------------------------------------------------------------
#: :func:`tailed_fwhm`'s root finds stop when their bracket is this fraction
#: of Γ wide: the half-maximum crossings to it, the maximum to its square
#: root, which moves the peak height by about its square.  *(Chosen: WP-2351,
#: 2026-12-15 — far finer than the grouping's comparison or the census's
#: integral resolves, for a few more steps of a superlinear search.)*
_FWHM_BRACKET_TOL = 1e-12
#: A cap on each root find's steps and on the step doublings; over η ∈ {0, ½, 1}
#: and |m|/Γ from 1e-3 to 100 the maximum takes 35 and a crossing 15.
#: *(Chosen: WP-2351, 2026-12-15 — a runaway guard several times the most
#: measured, never reached.)*
_FWHM_MAX_STEPS = 200


def _illinois(f, lo, hi, tol, f_lo=None, f_hi=None):
    """Element-wise root of ``f(x, k)`` on brackets with ``f(lo) > 0 >=
    f(hi)``, by the Illinois modified regula falsi (Dowell & Jarratt 1971,
    *BIT* 11, 168-174), until every bracket is under ``tol`` wide or its root
    is hit.  ``k`` indexes the elements ``x`` holds: each step evaluates
    only the brackets still open; ``f_lo`` and ``f_hi``, where the caller
    holds them, spare the first two evaluations."""
    every = np.arange(lo.size)
    f_lo = f(lo, every) if f_lo is None else f_lo
    f_hi = f(hi, every) if f_hi is None else f_hi
    kept = np.zeros(lo.shape, dtype=np.int8)   # +1 lo kept last step, -1 hi
    for _ in range(_FWHM_MAX_STEPS):
        k = np.flatnonzero(hi - lo > tol)
        if not k.size:
            break
        a, b, fa, fb = lo[k], hi[k], f_lo[k], f_hi[k]
        with np.errstate(invalid="ignore", divide="ignore"):
            x = (a * fb - b * fa) / (fb - fa)
        x = np.where(np.isfinite(x) & (x > a) & (x < b), x, 0.5 * (a + b))
        fx = f(x, k)
        up = fx > 0.0
        # a side kept twice running has its value halved (Illinois)
        fb = np.where(up & (kept[k] == -1), 0.5 * fb, fb)
        fa = np.where(~up & (kept[k] == 1), 0.5 * fa, fa)
        lo[k] = np.where(up, x, a)
        f_lo[k] = np.where(up, fx, fa)
        hi[k] = np.where(up, b, x)
        f_hi[k] = np.where(up, fb, fx)
        kept[k] = np.where(up, -1, 1)
        lo[k] = np.where(fx == 0.0, x, lo[k])
    return 0.5 * (lo + hi)


def tailed_fwhm(gamma, eta, m):
    """Full width at half maximum of the tailed line Ω_m (:func:`pv_tail`),
    in the units of Γ and m, element-wise over broadcast arrays.

    The pseudo-Voigt's two components share the FWHM Γ, so the untailed line
    is exactly Γ wide, and m = 0 returns Γ itself.  A tail widens the line by
    much less than |m|: the kernel (Cheary & Coelho 1992, *J. Appl. Cryst.*
    25, 109-121) falls to half its value at the line within ln 2/ln 1000 ≈
    0.1 of its extent, so the convolved FWHM grows far more slowly than
    Γ + |m|: 1.95Γ at |m| = 10Γ for η = 0 and 2.45Γ for η = 1, against 11Γ
    (``docs/wp/2351-measure/grouping_width.py``).  This is the width the
    compile's Pawley overlap grouping, Altomare's census interval and the
    refinement's width census (``PEAK_WIDTH_LAW_MISMATCH``) read for a tailed
    line (WP-2351).

    Numerical, since the line has no closed-form FWHM.  By the mirror
    (module docstring) the width of Ω_m is that of Ω_{|m|}, whose maximum
    lies on [0, |m|]: ∂Ω/∂x is a positive pV′ averaged under the kernel
    below 0 and a negative one beyond |m|.  The maximum is the root of
    ∂Ω/∂x (:func:`pv_tail_derivs`) on that interval; each half-maximum
    crossing is bracketed by doubling a step from it, Γ to begin with, and
    found on :func:`pv_tail`, every root by :func:`_illinois` to
    :data:`_FWHM_BRACKET_TOL`·Γ.  Against a brute-force FWHM (a grid of
    Γ/4000, its maximum and crossings then refined by scipy) it agrees to
    1e-9 relative over η ∈ {0, ½, 1} and |m|/Γ up to 10, across the
    small-extent switch and both signs (``tests/test_exponential_tail.py``;
    measured 1.6e-13).

    Compile-time and numpy only: it runs once a stage over the reflection
    list (about thirty evaluations of the kernel, most on a shrinking subset
    of it; 0.3 s for 5000 reflections), never on the θ path, under the numpy
    backend the compile runs on.  A non-finite or non-positive Γ, or a
    non-finite η or m, returns Γ as given.
    """
    gamma, eta, m = np.broadcast_arrays(np.asarray(gamma, dtype=np.float64),
                                        np.asarray(eta, dtype=np.float64),
                                        np.asarray(m, dtype=np.float64))
    out = np.array(gamma, dtype=np.float64)
    live = ((m != 0.0) & np.isfinite(m) & np.isfinite(eta) & np.isfinite(gamma)
            & (gamma > 0.0))
    if not live.any():
        return out
    g, e, a = gamma[live], eta[live], np.abs(m[live])
    tol = _FWHM_BRACKET_TOL * g
    def slope(y, k):
        return pv_tail_derivs(y, g[k], e[k], a[k])[1]

    # ∂Ω/∂x > 0 at y = 0 and < 0 at |m|, both strictly, so [0, |m|] brackets
    # the maximum; a long tail's lies within Γ of the line, and a probe at Γ
    # narrows those brackets before the search
    every = np.arange(a.size)
    probe = np.minimum(a, g)
    f_probe = slope(probe, every)
    narrow = f_probe <= 0.0
    hi, f_hi = probe, f_probe
    wide = np.flatnonzero(~narrow)
    hi[wide] = a[wide]
    f_hi[wide] = slope(a[wide], wide)
    y_max = _illinois(slope, np.zeros_like(a), hi, np.sqrt(_FWHM_BRACKET_TOL) * g,
                      f_hi=f_hi)
    half = 0.5 * pv_tail(y_max, g, e, a)

    def crossing(side):
        # Ω falls monotonically away from its maximum: double the step
        # until it is below half, then find the crossing in the last doubling
        def above(s, k):
            return pv_tail(y_max[k] + side * s, g[k], e[k], a[k]) - half[k]

        step = g.copy()
        f_step = above(step, np.arange(step.size))
        for _ in range(_FWHM_MAX_STEPS):
            k = np.flatnonzero(f_step > 0.0)
            if not k.size:
                break
            step[k] = 2.0 * step[k]
            f_step[k] = above(step[k], k)
        return _illinois(above, np.zeros_like(step), step, tol,
                         f_lo=half.copy(), f_hi=f_step)

    out[live] = crossing(-1.0) + crossing(1.0)
    return out
