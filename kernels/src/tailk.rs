//! The one-sided exponential tail's four kernels (WP-2351, from 1.6.0): the
//! tail twins of `omega_sym`, `omega_fcj`, `bases_sym` and `bases_fcj`.  Each
//! draws the pseudo-Voigt convolved with a truncated exponential of per-row
//! signed extent m, and the bases add a fifth plane, ∂Ω/∂m.
//!
//! **The oracle is `rietx/model/profiles/tail.py`, and every expression here
//! transcribes it**, operation for operation and association for association, as
//! `lib.rs`'s header asks of the plain kernels.  Per row, the closed form or the
//! Gauss rule by `|m| < ratio·Γ` (`tail.py`'s `_small`).  The tail has one
//! spelling of Ω (`tail.py`'s "One spelling"), so these kernels take no
//! `spell`.  Every constant those modules choose is an argument: `tail.py`,
//! `tof.py` and `faddeeva.py` are their one authority.
//!
//! **The bar** is the relaxed rule's, transcendentals to a bound and
//! associations as written.  The closed form's two special functions are
//! `special.rs`'s, whose series cancels by up to e⁸, so a plane is held to
//! 3·ε·e⁸ of the terms it adds, and the Gauss rule's rows, whose only library
//! call is `exp`, to 1e-14 of theirs (`tests/test_compiled_kernels.py`).  A bound that wide cannot see a
//! regrouped expression, so the test puts these kernels' own two functions
//! (`tail_special`) behind `tail.py`, and on a platform whose `exp` agrees with
//! numpy's every plane must then land on that oracle's bits.

use crate::boxk::{pvb, pvd};
use crate::special::{E1, L, V, Weideman, erfcx_abs, quot, scaled_exp1};
use crate::K4LN2;
use std::f64::consts::{LN_2, PI, SQRT_2};

/// The numpy modules' constants: `TAIL_SERIES_RATIO`, `TAIL_TRUNCATION`,
/// `TAIL_DECAY`, `_GAUSS_T`, `_GAUSS_W`, `SQRT_8LN2`, and `special.rs`'s two sets.
#[derive(Clone, Copy)]
pub(crate) struct Consts<'a> {
    pub ratio: f64,
    pub trunc: f64,
    pub decay: f64,
    pub t: &'a [f64],
    pub w: &'a [f64],
    pub s8: f64,
    pub weideman: Weideman<'a>,
    pub e1: E1,
}

/// One row's line: Γ, η, m, the branch, and what the closed form reads of them.
#[derive(Clone, Copy)]
struct Row {
    g: f64,
    e: f64,
    m: f64,
    small: bool,
    sgn: f64,
    a: f64,
    kappa: f64,
    sigma: f64,
    s2: f64,
    mass: f64,
    srp: f64,
}

impl Row {
    #[inline(always)]
    fn new(g: f64, e: f64, m: f64, k: &Consts<'_>) -> Row {
        let a = m.abs();
        let sigma = g / k.s8;
        Row {
            g,
            e,
            m,
            small: a < k.ratio * g,
            sgn: if m < 0.0 { -1.0 } else { 1.0 },
            a,
            kappa: k.decay / a,
            sigma,
            s2: sigma * sigma,
            mass: 1.0 - k.trunc,
            srp: (LN_2 / PI).sqrt(),
        }
    }
}

// --- the closed form, on L elements of one row ---------------------------

/// `tail._one_sided` at y: E_L, E_G and S(Q) = sr + i·si, with Q = qr + i·qi.
struct OneSided {
    e_l: V,
    e_g: V,
    sr: V,
    si: V,
    qr: V,
    qi: f64,
}

#[inline(always)]
fn one_sided(y: &V, r: &Row, k: &Consts<'_>) -> OneSided {
    let kappa = r.kappa;
    let qi = 0.5 * kappa * r.g;
    let (mut z, mut e_g, mut e_l, mut qr) = ([0.0; L], [0.0; L], [0.0; L], [0.0; L]);
    for i in 0..L {
        z[i] = (kappa * r.s2 - y[i]) / (r.sigma * SQRT_2);
        qr[i] = -kappa * y[i];
    }
    let cx = erfcx_abs(&z, k.weideman);
    for i in 0..L {
        let g = (-(y[i] * y[i]) / (2.0 * r.s2)).exp();
        let gz = g * cx[i];
        let b_term = if z[i] >= 0.0 {
            gz
        } else {
            let v = 0.5 * kappa * (kappa * r.s2 - 2.0 * y[i]);
            2.0 * v.min(0.0).exp() - gz
        };
        e_g[i] = 0.5 * kappa * b_term;
    }
    let (sr, si) = scaled_exp1(&qr, &[qi; L], &k.e1);
    for i in 0..L {
        e_l[i] = -(kappa / PI) * si[i];
    }
    OneSided { e_l, e_g, sr, si, qr, qi }
}

/// y = sign(m)·x and y − |m|, the closed form's two arguments.
#[inline(always)]
fn arguments(x: &V, r: &Row) -> (V, V) {
    let (mut y0, mut y1) = ([0.0; L], [0.0; L]);
    for i in 0..L {
        y0[i] = r.sgn * x[i];
        y1[i] = y0[i] - r.a;
    }
    (y0, y1)
}

/// `tail._closed`'s Ω.
#[inline(always)]
fn closed_omega(x: &V, r: &Row, k: &Consts<'_>) -> V {
    let (y0, y1) = arguments(x, r);
    let (p, q) = (one_sided(&y0, r, k), one_sided(&y1, r, k));
    let mut out = [0.0; L];
    for i in 0..L {
        let dl = (p.e_l[i] - k.trunc * q.e_l[i]) / r.mass;
        let dg = (p.e_g[i] - k.trunc * q.e_g[i]) / r.mass;
        out[i] = r.e * dl + (1.0 - r.e) * dg;
    }
    out
}

/// `tail._parts`: (E_L, E_G, E_y, E_κ, E_Γ) at y.
#[inline(always)]
fn parts(y: &V, r: &Row, k: &Consts<'_>) -> [V; 5] {
    let s = one_sided(y, r, k);
    let (g, e, kappa, sigma, s2) = (r.g, r.e, r.kappa, r.sigma, r.s2);
    let (mut o_y, mut o_k, mut o_g) = ([0.0; L], [0.0; L], [0.0; L]);
    for i in 0..L {
        let (yv, e_l, e_g) = (y[i], s.e_l[i], s.e_g[i]);
        // `pseudovoigt._components`
        let u = yv / g;
        let lor = (2.0 / (PI * g)) / (1.0 + 4.0 * u * u);
        let gau = (2.0 / g) * r.srp * ((-K4LN2 * u) * u).exp();
        o_y[i] = kappa * (e * (lor - e_l) + (1.0 - e) * (gau - e_g));
        let im_qs = s.qr[i] * s.si[i] + s.qi * s.sr[i];
        let el_k = e_l / kappa - im_qs / PI;
        let eg_k = e_g / kappa + (kappa * s2 - yv) * e_g - kappa * s2 * gau;
        o_k[i] = e * el_k + (1.0 - e) * eg_k;
        let el_gam = -(kappa * kappa / (2.0 * PI)) * (s.sr[i] - quot(1.0, s.qr[i], s.qi).0);
        let eg_gam = (kappa * kappa * sigma * (e_g - gau) - kappa * yv * gau / sigma) / k.s8;
        o_g[i] = e * el_gam + (1.0 - e) * eg_gam;
    }
    [s.e_l, s.e_g, o_y, o_k, o_g]
}

/// `tail._closed_derivs`: (Ω, ∂/∂x, ∂/∂Γ, ∂/∂η, ∂/∂m).
#[inline(always)]
fn closed_derivs(x: &V, r: &Row, k: &Consts<'_>) -> [V; 5] {
    let (y0, y1) = arguments(x, r);
    let ([l0, g0, d0, k0, w0], [l1, g1, d1, k1, w1]) = (parts(&y0, r, k), parts(&y1, r, k));
    let t = k.trunc;
    let dk_da = -r.kappa / r.a;
    let mut out = [[0.0; L]; 5];
    for i in 0..L {
        let dl = (l0[i] - t * l1[i]) / r.mass;
        let dg = (g0[i] - t * g1[i]) / r.mass;
        out[0][i] = r.e * dl + (1.0 - r.e) * dg;
        out[1][i] = r.sgn * ((d0[i] - t * d1[i]) / r.mass);
        out[2][i] = (w0[i] - t * w1[i]) / r.mass;
        out[3][i] = dl - dg;
        out[4][i] = r.sgn * (((k0[i] - t * k1[i]) * dk_da + t * d1[i]) / r.mass);
    }
    out
}

// --- the Gauss rule ------------------------------------------------------

/// `tail._series_omega`: pV plus the weighted node differences.
#[inline(always)]
fn series_omega(x: f64, r: &Row, k: &Consts<'_>) -> f64 {
    let p0 = pvb(x, r.g, r.e, r.srp);
    let mut series = p0;
    for (&t, &w) in k.t.iter().zip(k.w) {
        series = series + w * (pvb(x - r.m * t, r.g, r.e, r.srp) - p0);
    }
    series
}

/// `tail._series_derivs`: the rule over `pvd`'s columns, and ∂/∂m.
#[inline(always)]
fn series_derivs(x: f64, r: &Row, k: &Consts<'_>) -> [f64; 5] {
    let [p0, d0x, d0g, d0e] = pvd(x, r.g, r.e, r.srp);
    let (mut series, mut s_dx, mut s_dg, mut s_de) = (p0, d0x, d0g, d0e);
    let mut s_dm = 0.0 * d0x;
    for (&t, &w) in k.t.iter().zip(k.w) {
        let [a, ax, ag, ae] = pvd(x - r.m * t, r.g, r.e, r.srp);
        series = series + w * (a - p0);
        s_dx = s_dx + w * (ax - d0x);
        s_dg = s_dg + w * (ag - d0g);
        s_de = s_de + w * (ae - d0e);
        s_dm = s_dm - (w * t) * ax;
    }
    [series, s_dx, s_dg, s_de, s_dm]
}

/// Ω_m on L elements, through the row's branch.
#[inline(always)]
fn omega_v(x: &V, r: &Row, k: &Consts<'_>) -> V {
    if r.small { x.map(|v| series_omega(v, r, k)) } else { closed_omega(x, r, k) }
}

/// The five on L elements, through the row's branch.
#[inline(always)]
fn derivs_v(x: &V, r: &Row, k: &Consts<'_>) -> [V; 5] {
    if !r.small {
        return closed_derivs(x, r, k);
    }
    let mut out = [[0.0; L]; 5];
    for i in 0..L {
        let d = series_derivs(x[i], r, k);
        for (o, v) in out.iter_mut().zip(d) {
            o[i] = v;
        }
    }
    out
}

/// A window's points from `at`, minus `shift`: L of them, the last repeated
/// past the window's end, and how many are the window's own.
#[inline(always)]
fn lanes(xs: &[f64], at: usize, shift: f64) -> (V, usize) {
    let n = L.min(xs.len() - at);
    let mut v = [0.0; L];
    for i in 0..L {
        v[i] = xs[at + i.min(n - 1)] - shift;
    }
    (v, n)
}

// --- the loops -----------------------------------------------------------

/// Ω_m on symmetric rows `rows[lo..hi]`.
#[allow(clippy::too_many_arguments)]
pub(crate) unsafe fn omega_sym_tail_loop(
    out: *mut f64, ow: usize, x: &[f64], xw: usize, rows: &[i64], pos: &[f64], w1: &[f64],
    w2: &[f64], width: &[i64], tm: &[f64], k: Consts<'_>, lo: usize, hi: usize) {
    for &j in &rows[lo..hi] {
        let j = j as usize;
        let (r, p) = (Row::new(w1[j], w2[j], tm[j], &k), pos[j]);
        let n = width[j] as usize;
        let xs = &x[j * xw..j * xw + n];
        let o = unsafe { out.add(j * ow) };
        for at in (0..n).step_by(L) {
            let (v, own) = lanes(xs, at, p);
            let got = omega_v(&v, &r, &k);
            for (i, &val) in got[..own].iter().enumerate() {
                unsafe { *o.add(at + i) = val };
            }
        }
    }
}

/// Node-weighted Ω_m on one FCJ bucket's rows `rows[lo..hi]`, the node sum
/// innermost and from 0.0 in node order, as `omega_fcj_box`'s.
#[allow(clippy::too_many_arguments)]
pub(crate) unsafe fn omega_fcj_tail_loop(
    out: *mut f64, ow: usize, x: &[f64], xw: usize, rows: &[i64], w1: &[f64], w2: &[f64],
    width: &[i64], tm: &[f64], phi: &[f64], om: &[f64], nn: usize, k: Consts<'_>, lo: usize,
    hi: usize) {
    for b in lo..hi {
        let j = rows[b] as usize;
        let r = Row::new(w1[j], w2[j], tm[j], &k);
        let n = width[j] as usize;
        let (ph, wt) = (&phi[b * nn..b * nn + nn], &om[b * nn..b * nn + nn]);
        let xs = &x[j * xw..j * xw + n];
        let o = unsafe { out.add(j * ow) };
        for at in (0..n).step_by(L) {
            let mut s = [0.0; L];
            for m in 0..nn {
                let got = omega_v(&lanes(xs, at, ph[m]).0, &r, &k);
                for i in 0..L {
                    s[i] += wt[m] * got[i];
                }
            }
            for (i, &val) in s[..L.min(n - at)].iter().enumerate() {
                unsafe { *o.add(at + i) = val };
            }
        }
    }
}

/// Ω_m and its four partials on symmetric rows `rows[lo..hi]`; the position
/// plane is −∂/∂x, as `derivative_bases` stores it.
#[allow(clippy::too_many_arguments)]
pub(crate) unsafe fn bases_sym_tail_loop(
    o: [*mut f64; 5], ow: usize, x: &[f64], xw: usize, rows: &[i64], pos: &[f64], w1: &[f64],
    w2: &[f64], width: &[i64], tm: &[f64], k: Consts<'_>, lo: usize, hi: usize) {
    for &j in &rows[lo..hi] {
        let j = j as usize;
        let (r, p) = (Row::new(w1[j], w2[j], tm[j], &k), pos[j]);
        let n = width[j] as usize;
        let xs = &x[j * xw..j * xw + n];
        for at in (0..n).step_by(L) {
            let (v, own) = lanes(xs, at, p);
            let mut got = derivs_v(&v, &r, &k);
            got[1] = got[1].map(|d| -d);
            for (plane, vals) in o.iter().zip(&got) {
                for (i, &val) in vals[..own].iter().enumerate() {
                    unsafe { *plane.add(j * ow + at + i) = val };
                }
            }
        }
    }
}

/// Every basis plane for one FCJ bucket's rows `rows[lo..hi]`, ∂Ω/∂m among
/// them, in one pass over the nodes, as `bases_fcj_box`'s.  The outputs are Ω,
/// ∂/∂pos, ∂/∂Γ, ∂/∂η, ∂/∂m, ∂/∂(S/L), ∂/∂(H/L); the last two only with
/// `has_ax`.
#[allow(clippy::too_many_arguments)]
pub(crate) unsafe fn bases_fcj_tail_loop(
    o: [*mut f64; 7], ow: usize, x: &[f64], xw: usize, rows: &[i64], w1: &[f64], w2: &[f64],
    width: &[i64], tm: &[f64], phi: &[f64], om: &[f64], dphi: &[f64], dom: &[f64],
    dphi_sl: &[f64], dom_sl: &[f64], dphi_hl: &[f64], dom_hl: &[f64], nn: usize, has_ax: bool,
    k: Consts<'_>, lo: usize, hi: usize) {
    for b in lo..hi {
        let j = rows[b] as usize;
        let r = Row::new(w1[j], w2[j], tm[j], &k);
        let n = width[j] as usize;
        let nb = b * nn;
        let (ph, wt) = (&phi[nb..nb + nn], &om[nb..nb + nn]);
        // the position-like planes, (output, ∂φ, ∂ω): ∂/∂pos and the axial pair
        let shifts = [(1, dphi, dom), (5, dphi_sl, dom_sl), (6, dphi_hl, dom_hl)];
        let shifts = &shifts[..if has_ax { 3 } else { 1 }];
        let xs = &x[j * xw..j * xw + n];
        for at in (0..n).step_by(L) {
            let mut sum = [[0.0; L]; 7];
            let mut moved = [[0.0; L]; 3];
            for m in 0..nn {
                let [pv, ddx, ddg, dde, ddm] = derivs_v(&lanes(xs, at, ph[m]).0, &r, &k);
                let w = wt[m];
                for i in 0..L {
                    sum[0][i] += w * pv[i];
                    sum[2][i] += w * ddg[i];
                    sum[3][i] += w * dde[i];
                    sum[4][i] += w * ddm[i];
                }
                for (&(out, dp, dw), b) in shifts.iter().zip(&mut moved) {
                    let (dw, wdp) = (dw[nb + m], w * dp[nb + m]);
                    for i in 0..L {
                        sum[out][i] += dw * pv[i];
                        b[i] += wdp * ddx[i];
                    }
                }
            }
            for (&(out, ..), b) in shifts.iter().zip(&moved) {
                for i in 0..L {
                    sum[out][i] -= b[i];
                }
            }
            for (plane, vals) in o.iter().zip(&sum).take(if has_ax { 7 } else { 5 }) {
                for (i, &val) in vals[..L.min(n - at)].iter().enumerate() {
                    unsafe { *plane.add(j * ow + at + i) = val };
                }
            }
        }
    }
}
