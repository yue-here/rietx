//! The two special functions of the exponential-convolved profiles, several
//! arguments at once: `e^z·E₁(z)` and `erfcx(|x|)` (WP-2351's tail, from 1.6.0).
//!
//! **The oracle is `rietx/model/profiles/tof.py`** (`_scaled_exp1_numpy` and
//! `_erfcx_abs`, the second through `faddeeva.py`), transcribed operation for
//! operation, **including what numpy does to a complex expression**: a real
//! scalar is promoted to `(r, 0)`, and a complex quotient is Smith's form, so a
//! division by a real `n` is a multiplication by `1/n`.  The series' and the
//! fraction's budgets, their switch and Weideman's coefficients are arguments:
//! the numpy modules are their one authority.
//!
//! **Where the bits may leave numpy's.**  The complex exponential and logarithm
//! are built here from the platform's `exp`, `cos`, `sin`, `ln`, `hypot` and
//! `atan2`, and numpy calls the platform's own complex routines; and numpy's
//! vector loops may fuse a complex product.  Inside the wedge the series cancels
//! by up to e^wedge, which is what carries a last-place difference to the bound
//! `tests/test_compiled_kernels.py` states.
//!
//! **One liberty, and it moves no bit.**  numpy sums the series' full budget of
//! terms.  Here the sum stops once the terms are falling (n > |z|) and the last
//! one is under ε/16 of each component of the sum: every later term is smaller
//! still, so none of them can change either component's rounding.
//!
//! **And one that may move the last place.**  The continued fraction stops on
//! |Δ−1|² where numpy stops on |Δ−1|, which needs no square root.  At a rounding
//! edge the two can stop one step apart, on a Δ within `tol` of 1.

/// `tof.py`'s constants: `_EULER_GAMMA`, `_SERIES_WEDGE`, `_SERIES_RADIUS`,
/// `_SERIES_TERMS`, `_LENTZ_STEPS`, `_LENTZ_TOL`, `_LENTZ_TINY`.
#[derive(Clone, Copy)]
pub(crate) struct E1 {
    pub euler: f64,
    pub wedge: f64,
    pub radius: f64,
    pub terms: usize,
    pub steps: usize,
    pub tol: f64,
    pub tiny: f64,
}

/// `faddeeva.py`'s constants: `_WEIDEMAN_L`, `_WEIDEMAN_A` (highest degree
/// first) and `_INV_SQRT_PI`.
#[derive(Clone, Copy)]
pub(crate) struct Weideman<'a> {
    pub l: f64,
    pub a: &'a [f64],
    pub inv_sqrt_pi: f64,
}

/// The lanes one call carries.  Each element is one long chain of dependent
/// operations, so eight at once keep the arithmetic units busy where one leaves
/// them waiting; a lane sees the operations its element alone would.
pub(crate) const L: usize = 8;
pub(crate) type V = [f64; L];

/// `e^z·E₁(z)` off the negative real axis (`tof._scaled_exp1_numpy`), on
/// [`L`] arguments at once: the series inside the wedge, the continued fraction
/// elsewhere.  A lane outside a branch runs it on a harmless argument and is
/// not read.
pub(crate) fn scaled_exp1(zr: &V, zi: &V, k: &E1) -> (V, V) {
    let mut absz = [0.0; L];
    let mut inside = [false; L];
    for i in 0..L {
        absz[i] = zr[i].hypot(zi[i]);
        inside[i] = absz[i] + zr[i] <= k.wedge && absz[i] <= k.radius;
    }
    let (mut re, mut im) = ([0.0; L], [0.0; L]);
    for branch in [true, false] {
        if !inside.contains(&branch) {
            continue;
        }
        let safe = if branch { (1.0, 1.0) } else { (100.0, 0.0) };
        let (mut r, mut m) = ([safe.0; L], [safe.1; L]);
        for i in 0..L {
            if inside[i] == branch {
                (r[i], m[i]) = (zr[i], zi[i]);
            }
        }
        let (a, b) = if branch { series(&r, &m, k) } else { fraction(&r, &m, k) };
        for i in 0..L {
            if inside[i] == branch {
                (re[i], im[i]) = (a[i], b[i]);
            }
        }
    }
    (re, im)
}

/// The series looks for its stop once in this many terms: the look costs more
/// than the terms it might save.
const CHECK_EVERY: usize = 8;

/// Abramowitz & Stegun 5.1.11, times `e^z`.
fn series(zr: &V, zi: &V, k: &E1) -> (V, V) {
    let (mut tr, mut ti) = (*zr, *zi);
    let (mut ar, mut ai) = (*zr, *zi);
    let mut absz = [0.0; L];
    for i in 0..L {
        absz[i] = zr[i].hypot(zi[i]);
    }
    let top = absz.iter().fold(0.0, |a: f64, &b| a.max(b));
    let mut n = 2;
    while n <= k.terms {
        let end = (n + CHECK_EVERY).min(k.terms + 1);
        let (mut qr, mut qi) = ([0.0; L], [0.0; L]);
        for m in n..end {
            let inv = 1.0 / m as f64;
            for i in 0..L {
                let (pr, pi) = (-tr[i], -ti[i]);
                tr[i] = (pr * zr[i] - pi * zi[i]) * inv;
                ti[i] = (pr * zi[i] + pi * zr[i]) * inv;
                qr[i] = tr[i] * inv;
                qi[i] = ti[i] * inv;
                ar[i] += qr[i];
                ai[i] += qi[i];
            }
        }
        n = end;
        let spent = |i: usize| {
            qr[i].abs().max(qi[i].abs()) < 0.0625 * f64::EPSILON * ar[i].abs().min(ai[i].abs())
        };
        if n as f64 > top + 1.0 && (0..L).all(spent) {
            break;
        }
    }
    for i in 0..L {
        let (lr, li) = (-k.euler - absz[i].ln() + ar[i], -zi[i].atan2(zr[i]) + ai[i]);
        let e = zr[i].exp();
        let (er, ei) = (e * zi[i].cos(), e * zi[i].sin());
        ar[i] = er * lr - ei * li;
        ai[i] = er * li + ei * lr;
    }
    (ar, ai)
}

/// `num/(r + i·s)` for a real `num`, by Smith's algorithm (R. L. Smith 1962,
/// Commun. ACM 5, 435) in the order numpy evaluates it, so the bits agree; its
/// two cases are folded into one by selection.
#[inline(always)]
pub(crate) fn quot(num: f64, r: f64, s: f64) -> (f64, f64) {
    let wide = r.abs() >= s.abs();
    let (big, small) = if wide { (r, s) } else { (s, r) };
    let rat = small / big;
    let scl = 1.0 / (big + small * rat);
    let (one, two) = (num * scl, num * rat * scl);
    if wide { (one, -two) } else { (two, -one) }
}

/// Lentz's floor: an exact zero becomes `tiny`.
#[inline(always)]
fn floored(r: f64, s: f64, tiny: f64) -> (f64, f64) {
    (if (r == 0.0) & (s == 0.0) { tiny } else { r }, s)
}

/// Abramowitz & Stegun 5.1.22 by modified Lentz, from f₁ = D₁ = 1/b₁.  A lane
/// keeps its value from the step its own Δ converges at; the test is on |Δ−1|²,
/// where numpy's is on the modulus.
fn fraction(zr: &V, zi: &V, k: &E1) -> (V, V) {
    let (mut dr, mut di) = ([0.0; L], [0.0; L]);
    for i in 0..L {
        (dr[i], di[i]) = quot(1.0, zr[i] + 1.0, zi[i]);
    }
    let (mut fr, mut fi) = (dr, di);
    // C₁ = ∞, so that C₂ = b₂
    let (mut cr, mut ci) = ([f64::INFINITY; L], [0.0; L]);
    let mut done = [0u64; L];
    let tol2 = k.tol * k.tol;
    for n in 2..=k.steps {
        let m = (n - 1) as f64;
        let a = -(m * m);
        let bn = (2 * n - 1) as f64;
        let mut live = 0;
        for i in 0..L {
            let (br, bi) = (zr[i] + bn, zi[i]);
            let (er, ei) = floored(br + a * dr[i], bi + a * di[i], k.tiny);
            let (qr, qi) = quot(a, cr[i], ci[i]);
            let (gr, gi) = floored(br + qr, bi + qi, k.tiny);
            (cr[i], ci[i]) = (gr, gi);
            (dr[i], di[i]) = quot(1.0, er, ei);
            let (xr, xi) = (gr * dr[i] - gi * di[i], gr * di[i] + gi * dr[i]);
            let (hr, hi) = (fr[i] * xr - fi[i] * xi, fr[i] * xi + fi[i] * xr);
            fr[i] = if done[i] != 0 { fr[i] } else { hr };
            fi[i] = if done[i] != 0 { fi[i] } else { hi };
            let off = (xr - 1.0) * (xr - 1.0) + xi * xi;
            done[i] |= u64::from(off < tol2);
            live += 1 - done[i];
        }
        if live == 0 {
            break;
        }
    }
    (fr, fi)
}

/// `erfcx(|x|) = Re w(i|x|)` (`tof._erfcx_abs`).  On the imaginary axis every
/// complex operation of `faddeeva_w` has zero imaginary parts, so this is its
/// real arithmetic, quotients as products with the reciprocal.
#[inline(always)]
pub(crate) fn erfcx_abs(x: &V, w: Weideman<'_>) -> V {
    let (mut lm, mut inv, mut zd, mut p) = ([0.0; L], [0.0; L], [0.0; L], [w.a[0]; L]);
    for i in 0..L {
        lm[i] = w.l + x[i].abs();
        inv[i] = 1.0 / lm[i];
        zd[i] = (w.l - x[i].abs()) * inv[i];
    }
    for &k in &w.a[1..] {
        for i in 0..L {
            p[i] = p[i] * zd[i] + k;
        }
    }
    for i in 0..L {
        p[i] = (2.0 * p[i]) * (1.0 / (lm[i] * lm[i])) + w.inv_sqrt_pi * inv[i];
    }
    p
}
