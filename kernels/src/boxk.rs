//! The monochromator box's four kernels (WP-2324, from 1.6.0): the box twins
//! of `omega_sym`, `omega_fcj`, `bases_sym` and `bases_fcj`.  Each draws the
//! pseudo-Voigt convolved with a centred box of per-row width b, and the
//! bases add a fifth plane, ∂Ω/∂b.
//!
//! **The oracle is `rietx/model/profiles/box.py`, and every expression here
//! transcribes it**, operation for operation and association for association,
//! as `lib.rs`'s header asks of the plain kernels.  Per row, the closed form or
//! the Gauss–Legendre sum by `b < ratio·Γ` (`box.py`'s `_small`); in the closed
//! form, per element, the `erfc` pair where the box lies in one tail
//! (`zlo > 0`) and the `erf` pair where it straddles the centre
//! (`_gauss_difference`).  The box has one spelling of Ω (`box.py`'s "One
//! spelling"), so these kernels take no `spell`.  The switch ratio, 2√ln2 and
//! the quadrature's nodes and weights are arguments: `box.py`'s constants are
//! their one authority.
//!
//! **Three transcendentals, two sources.**  `atan2` and `exp` are the platform
//! C library's, through Rust's `f64::atan2` and `f64::exp`, as the symmetric
//! plain kernels call `exp` (one loop shape on every architecture: nothing here
//! vectorises, because `erf` and `atan2` are scalar calls).  Rust's std has no
//! `erf`, so `erf` and `erfc` are the `libm` crate's, a dependency (MIT): the
//! same code on every wheel.  numpy's side calls scipy's.  So the bar is
//! WP-1940's relaxed rule, transcendentals to a bound and associations as
//! written, and `tests/test_compiled_kernels.py` states and asserts the bound
//! per plane (`compiled.py` rule 3).
//!
//! **How the associations are held.**  A bound wide enough to cover two `erfc`
//! implementations (scipy's is measured at up to 33 ulp from the true value
//! below z = 6.5, the `libm` crate's at 2.4) cannot see a one-ulp change of
//! association.  So the test inverts the seam instead of switching this
//! crate's arithmetic: it puts these kernels' own `erf` and `erfc` (`box_erf`)
//! behind `box.py`'s scipy calls, and on a platform whose `atan2` and `exp`
//! agree with numpy's every plane must then land on that oracle's bits.  The
//! loops call the `libm` crate directly; nothing switches it at run time.

use crate::K4LN2;
use std::f64::consts::{LN_2, PI};

/// `box.py`'s constants: `BOX_SERIES_RATIO`, `_GAUSS_Z`, `_GL_T`, `_GL_W`.
#[derive(Clone, Copy)]
pub(crate) struct Consts<'a> {
    pub ratio: f64,
    pub gz: f64,
    pub t: &'a [f64],
    pub w: &'a [f64],
}

// --- one element ---------------------------------------------------------

/// `pseudovoigt.pseudo_voigt_basis`: pV in `_components`' arithmetic.
#[inline(always)]
pub(crate) fn pvb(x: f64, g: f64, e: f64, srp: f64) -> f64 {
    let u = x / g;
    let lor = (2.0 / (PI * g)) / (1.0 + 4.0 * u * u);
    let gau = (2.0 / g) * srp * ((-K4LN2 * u) * u).exp();
    e * lor + (1.0 - e) * gau
}

/// `pseudovoigt.pseudo_voigt_derivs`: (pV, ∂/∂x, ∂/∂Γ, ∂/∂η).
#[inline(always)]
pub(crate) fn pvd(x: f64, g: f64, e: f64, srp: f64) -> [f64; 4] {
    let u = x / g;
    let den = 1.0 + 4.0 * u * u;
    let lor = (2.0 / (PI * g)) / den;
    let gau = (2.0 / g) * srp * ((-K4LN2 * u) * u).exp();
    let pv = e * lor + (1.0 - e) * gau;
    let dl_dx = -lor * (8.0 * u / g) / den;
    let dg_dx = -gau * (2.0 * K4LN2 * u / g);
    let dl_dg = (lor / g) * (8.0 * u * u / den - 1.0);
    let dg_dg = (gau / g) * (2.0 * K4LN2 * u * u - 1.0);
    [pv, e * dl_dx + (1.0 - e) * dg_dx, e * dl_dg + (1.0 - e) * dg_dg, lor - gau]
}

/// `box._closed`: (Ω_b, ΔC_L, ΔC_G), with `_gauss_difference` folded onto |x|.
#[inline(always)]
fn closed(x: f64, g: f64, e: f64, b: f64, gz: f64) -> [f64; 3] {
    let dcl = (2.0 * b / g).atan2(1.0 + (4.0 * x * x - b * b) / (g * g)) / PI;
    let ax = x.abs();
    let zhi = gz * (ax + 0.5 * b) / g;
    let zlo = gz * (ax - 0.5 * b) / g;
    let (near, far) = if zlo > 0.0 {
        (libm::erfc(zlo), libm::erfc(zhi))
    } else {
        (libm::erf(zhi), libm::erf(zlo))
    };
    let dcg = 0.5 * (near - far);
    [(e * dcl + (1.0 - e) * dcg) / b, dcl, dcg]
}

/// `box._closed_derivs`: (Ω_b, ∂/∂x, ∂/∂Γ, ∂/∂η, ∂/∂b).
#[inline(always)]
fn closed_derivs(x: f64, g: f64, e: f64, b: f64, gz: f64, srp: f64) -> [f64; 5] {
    let [omega, dcl, dcg] = closed(x, g, e, b, gz);
    let hi = x + 0.5 * b;
    let lo = x - 0.5 * b;
    let p_hi = pvb(hi, g, e, srp);
    let p_lo = pvb(lo, g, e, srp);
    [omega,
     (p_hi - p_lo) / b,
     -(hi * p_hi - lo * p_lo) / (g * b),
     (dcl - dcg) / b,
     (0.5 * (p_hi + p_lo) - omega) / b]
}

/// `box._series_omega`: pV plus the weighted node differences.
#[inline(always)]
fn series_omega(x: f64, g: f64, e: f64, b: f64, k: Consts<'_>, srp: f64) -> f64 {
    let p0 = pvb(x, g, e, srp);
    let mut series = p0;
    for (&t, &w) in k.t.iter().zip(k.w) {
        let s = 0.5 * t * b;
        series = series + w * ((pvb(x + s, g, e, srp) - p0) + (pvb(x - s, g, e, srp) - p0));
    }
    series
}

/// `box._series_derivs`: the quadrature of `pvd`'s columns, and ∂/∂b.
#[inline(always)]
fn series_derivs(x: f64, g: f64, e: f64, b: f64, k: Consts<'_>, srp: f64) -> [f64; 5] {
    let [p0, d0x, d0g, d0e] = pvd(x, g, e, srp);
    let (mut series, mut s_dx, mut s_dg, mut s_de) = (p0, d0x, d0g, d0e);
    let mut s_db = 0.0 * d0x;
    for (&t, &w) in k.t.iter().zip(k.w) {
        let s = 0.5 * t * b;
        let [a, ax, ag, ae] = pvd(x + s, g, e, srp);
        let [c, cx, cg, ce] = pvd(x - s, g, e, srp);
        series = series + w * ((a - p0) + (c - p0));
        s_dx = s_dx + w * ((ax - d0x) + (cx - d0x));
        s_dg = s_dg + w * ((ag - d0g) + (cg - d0g));
        s_de = s_de + w * ((ae - d0e) + (ce - d0e));
        s_db = s_db + w * (0.5 * t) * (ax - cx);
    }
    [series, s_dx, s_dg, s_de, s_db]
}

/// Ω_b at one element, through the row's branch.
#[inline(always)]
fn omega1(x: f64, g: f64, e: f64, b: f64, small: bool, k: Consts<'_>, srp: f64)
                        -> f64 {
    if small { series_omega(x, g, e, b, k, srp) } else { closed(x, g, e, b, k.gz)[0] }
}

/// The five at one element, through the row's branch.
#[inline(always)]
fn derivs1(x: f64, g: f64, e: f64, b: f64, small: bool, k: Consts<'_>, srp: f64)
                         -> [f64; 5] {
    if small { series_derivs(x, g, e, b, k, srp) } else { closed_derivs(x, g, e, b, k.gz, srp) }
}

// --- the loops -----------------------------------------------------------

/// Ω_b on symmetric rows `rows[lo..hi]`.
#[allow(clippy::too_many_arguments)]
pub(crate) unsafe fn omega_sym_box_loop(
    out: *mut f64, ow: usize, x: &[f64], xw: usize, rows: &[i64], pos: &[f64], w1: &[f64],
    w2: &[f64], width: &[i64], bw: &[f64], k: Consts<'_>, lo: usize, hi: usize) {
    let srp = (LN_2 / PI).sqrt();
    for r in lo..hi {
        let j = rows[r] as usize;
        let (g, e, p, b) = (w1[j], w2[j], pos[j], bw[j]);
        let small = b < k.ratio * g;
        let n = width[j] as usize;
        let xs = &x[j * xw..j * xw + n];
        let o = unsafe { out.add(j * ow) };
        for c in 0..n {
            unsafe { *o.add(c) = omega1(xs[c] - p, g, e, b, small, k, srp) };
        }
    }
}

/// Node-weighted Ω_b on one FCJ bucket's rows `rows[lo..hi]`, the node sum
/// innermost and from 0.0 in node order, as `omega_fcj`'s arm64 shape.
#[allow(clippy::too_many_arguments)]
pub(crate) unsafe fn omega_fcj_box_loop(
    out: *mut f64, ow: usize, x: &[f64], xw: usize, rows: &[i64], w1: &[f64], w2: &[f64],
    width: &[i64], bw: &[f64], phi: &[f64], om: &[f64], nn: usize, k: Consts<'_>, lo: usize,
    hi: usize) {
    let srp = (LN_2 / PI).sqrt();
    for r in lo..hi {
        let j = rows[r] as usize;
        let (g, e, b) = (w1[j], w2[j], bw[j]);
        let small = b < k.ratio * g;
        let n = width[j] as usize;
        let xs = &x[j * xw..j * xw + n];
        let (ph, wt) = (&phi[r * nn..r * nn + nn], &om[r * nn..r * nn + nn]);
        let o = unsafe { out.add(j * ow) };
        for c in 0..n {
            let xv = xs[c];
            let mut s = 0.0;
            for m in 0..nn {
                s += wt[m] * omega1(xv - ph[m], g, e, b, small, k, srp);
            }
            unsafe { *o.add(c) = s };
        }
    }
}

/// Ω_b and its four partials on symmetric rows `rows[lo..hi]`; the position
/// plane is −∂/∂x, as `derivative_bases` stores it.
#[allow(clippy::too_many_arguments)]
pub(crate) unsafe fn bases_sym_box_loop(
    o: [*mut f64; 5], ow: usize, x: &[f64], xw: usize, rows: &[i64], pos: &[f64], w1: &[f64],
    w2: &[f64], width: &[i64], bw: &[f64], k: Consts<'_>, lo: usize, hi: usize) {
    let [o_om, o_dp, o_dg, o_de, o_db] = o;
    let srp = (LN_2 / PI).sqrt();
    for r in lo..hi {
        let j = rows[r] as usize;
        let (g, e, p, b) = (w1[j], w2[j], pos[j], bw[j]);
        let small = b < k.ratio * g;
        let n = width[j] as usize;
        let xs = &x[j * xw..j * xw + n];
        let base = j * ow;
        for c in 0..n {
            let [om, dx, dg, de, db] = derivs1(xs[c] - p, g, e, b, small, k, srp);
            unsafe {
                *o_om.add(base + c) = om;
                *o_dp.add(base + c) = -dx;
                *o_dg.add(base + c) = dg;
                *o_de.add(base + c) = de;
                *o_db.add(base + c) = db;
            }
        }
    }
}

/// Every basis plane for one FCJ bucket's rows `rows[lo..hi]`, ∂Ω/∂b among
/// them, in one pass over the nodes: `bases_fcj`'s sums, each node's
/// pseudo-Voigt replaced by Ω_b.  The outputs are Ω, ∂/∂pos, ∂/∂Γ, ∂/∂η,
/// ∂/∂b, ∂/∂(S/L), ∂/∂(H/L); the last two only with `has_ax`.
#[allow(clippy::too_many_arguments)]
pub(crate) unsafe fn bases_fcj_box_loop(
    o: [*mut f64; 7], ow: usize, x: &[f64], xw: usize, rows: &[i64], w1: &[f64], w2: &[f64],
    width: &[i64], bw: &[f64], phi: &[f64], om: &[f64], dphi: &[f64], dom: &[f64],
    dphi_sl: &[f64], dom_sl: &[f64], dphi_hl: &[f64], dom_hl: &[f64], nn: usize, has_ax: bool,
    k: Consts<'_>, lo: usize, hi: usize) {
    let [o_om, o_dp, o_dg, o_de, o_db, o_sl, o_hl] = o;
    let srp = (LN_2 / PI).sqrt();
    for r in lo..hi {
        let j = rows[r] as usize;
        let (g, e, b) = (w1[j], w2[j], bw[j]);
        let small = b < k.ratio * g;
        let n = width[j] as usize;
        let xs = &x[j * xw..j * xw + n];
        let nb = r * nn;
        let (ph, wt, dph, dw) = (&phi[nb..nb + nn], &om[nb..nb + nn], &dphi[nb..nb + nn],
                                 &dom[nb..nb + nn]);
        let base = j * ow;
        for c in 0..n {
            let xv = xs[c];
            let (mut s_om, mut s_dg, mut s_de, mut s_db) = (0.0, 0.0, 0.0, 0.0);
            let (mut a_pos, mut b_pos) = (0.0, 0.0);
            let (mut a_sl, mut b_sl, mut a_hl, mut b_hl) = (0.0, 0.0, 0.0, 0.0);
            for m in 0..nn {
                let [pv, ddx, ddg, dde, ddb] = derivs1(xv - ph[m], g, e, b, small, k, srp);
                let w = wt[m];
                s_om += w * pv;
                s_dg += w * ddg;
                s_de += w * dde;
                s_db += w * ddb;
                a_pos += dw[m] * pv;
                b_pos += (w * dph[m]) * ddx;
                if has_ax {
                    a_sl += dom_sl[nb + m] * pv;
                    b_sl += (w * dphi_sl[nb + m]) * ddx;
                    a_hl += dom_hl[nb + m] * pv;
                    b_hl += (w * dphi_hl[nb + m]) * ddx;
                }
            }
            unsafe {
                *o_om.add(base + c) = s_om;
                *o_dp.add(base + c) = a_pos - b_pos;
                *o_dg.add(base + c) = s_dg;
                *o_de.add(base + c) = s_de;
                *o_db.add(base + c) = s_db;
                if has_ax {
                    *o_sl.add(base + c) = a_sl - b_sl;
                    *o_hl.add(base + c) = a_hl - b_hl;
                }
            }
        }
    }
}
