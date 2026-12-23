"""The structure figure as vector shapes: a display list, then SVG (WP-1536).

:func:`display_list` turns :func:`.scene.build_scene`'s scene, seen through a
rotation and fitted into a :class:`.raster.Frame`, into flat primitives in the
PNG's pixel coordinates, each with a depth key; :func:`svg` writes them far to
near.  This is the painter's algorithm, so what the raster gets from its depth
test is bought here by cutting things up (D2):

- **An atom is the ellipse its ellipsoid projects to.**  Under a parallel
  projection that is exact: with ``A`` the top two rows of ``R·M``, the
  outline is the ellipse of shape matrix ``A·Aᵀ`` round the projected centre.
- **A stick or line is drawn only where it is outside every atom**
  (:class:`_Solids`), its own and any it passes through, and the rest is **cut
  into pieces** no longer than :data:`piece length <PIECE_FLOOR>`, so a bond
  passing behind a third atom sorts piece by piece.  :func:`joined` puts back
  together the pieces that nothing drawn between them overlaps.  A piece is
  the outline an open cylinder projects to, a rectangle closed by two
  half-ellipses.
- **Of atoms sharing a position** (a mixed site) the one reaching nearer the
  viewer is drawn last, each atom's rings straight after it, and a stick or
  line ending there starts outside the largest of them.
- **A polyhedron face is one polygon**: coplanar triangles are merged, and
  each face keys on the centroid of its own corners, so a centre atom sorts
  between its polyhedron's back and front faces.  A filled ring, or a named
  face on one plane, is one polygon too, though its corners lie on that plane
  only to within :data:`.rings.PLANAR_RING_TOLERANCE`; a named face off any
  plane is a hull, drawn face by face as a polyhedron is.  Its corners are atom
  centres, so it is cut back to where it leaves the atoms there, and its edges
  to where a stick or line running along them hides it (:func:`_cut_back`).

Shading is gradients from ``LOOK`` (D3).  An atom takes one radial gradient,
whose circles spread from the specular highlight and drift toward the light
(:data:`GRADIENT_CENTRE`), and whose stops are fitted to the raster's shade
over that atom's own outline (:func:`disc_stops`).  A picture of a sphere's
shade in one gradient is approximate, by about two levels in 255 on average,
and an ellipsoid's by a few more, its normals transforming by M⁻ᵀ.  A
stick takes a linear gradient across its width, which is exact: a cylinder's
shade is constant along every line parallel to its axis.  Depth cueing fades
within a shape: it is in an atom's fitted stops, and it is a gradient along a
line, a stick and a face, whose depth is linear.  An outline is drawn inside
the shape, as wide as the band the raster's depth step inks.

What is left of the crossing fault (1470's ``mpl_baseline.py``) is
interpenetration away from a corner: two large ellipsoids overlapping are
drawn whole, the nearer centre last.  Nothing here splits those (Non-goals).
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from xml.sax.saxutils import escape

import numpy as np

from ..._about import DIST_NAME
from . import glyphs
from .raster import Frame
from .scene import CELL_WIDTH_PX, LOOK, POLY_ALPHA, polyhedron_formula

#: The shortest a stick or line piece is cut to, in Å, whatever the smallest
#: drawn radius: below it a piece is narrower than its own stick.
PIECE_FLOOR = 0.15
#: Stops along a gradient; the raster's shade is smooth between them.
GRADIENT_STOPS = 12
#: The atom gradient's outer circle in the unit disc: how far its centre lies
#: from the disc's toward the light, and its radius.  Its focus is the
#: highlight.  The lines of equal diffuse shade on a sphere are ellipses whose
#: centres drift toward the light as they shrink, so circles drifting that way
#: follow them where circles closing on the rim put the far rim's ambient dark
#: on the lit rim too.  The two numbers minimise the misfit to
#: :func:`shade` over the disc for base colours from 0.05 to 1.
GRADIENT_CENTRE = 0.80
GRADIENT_RADIUS = 1.525
#: Samples across the unit disc the stops are fitted on.
DISC_SAMPLES = 24
#: Points sampled round a principal ring before its visible runs are kept.
RING_SAMPLES = 96
_EPS = 1e-12


def _unit(v: np.ndarray) -> np.ndarray:
    n = math.sqrt(float(v @ v))
    return v / n if n > _EPS else v


def _light() -> np.ndarray:
    return _unit(np.asarray(LOOK["light"], dtype=np.float64))


def shade(base: Sequence[float], normal) -> np.ndarray:
    """The raster's lit colour of a solid (``raster._shade``), for a normal in
    view coordinates (x right, y up, z toward the viewer) or an ``(n, 3)``
    array of them, clamped to 0..1."""
    light = _light()
    n = np.asarray(normal, dtype=np.float64)
    ndl = n @ light
    d = np.maximum(ndl, 0.0)
    rz = -light[2] + 2.0 * ndl * n[..., 2]
    spec = np.maximum(rz, 0.0) ** int(LOOK["shininess"])
    k = np.asarray(LOOK["ambient"] + LOOK["diffuse"] * d)
    col = k[..., None] * np.asarray(base, dtype=np.float64)
    return np.clip(col + np.asarray(LOOK["specular"] * spec)[..., None], 0.0, 1.0)


def highlight() -> np.ndarray:
    """Where a ball's specular peak sits, as a unit-disk offset in image
    directions (x right, y down): the half vector between light and eye."""
    h = _unit(_light() + np.array([0.0, 0.0, 1.0]))
    return np.array([h[0], -h[1]])


def _disc() -> np.ndarray:
    """Points spread evenly over the unit disc, ``(n, 2)``."""
    g = (np.arange(DISC_SAMPLES) + 0.5) * 2.0 / DISC_SAMPLES - 1.0
    x, y = (v.ravel() for v in np.meshgrid(g, g))
    inside = x * x + y * y < 1.0
    return np.stack([x[inside], y[inside]], axis=1)


def _front(minv: np.ndarray, xy: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The unit normals of an ellipsoid's front surface at the view offsets
    ``xy`` (Å from its centre, inside its outline), ``minv`` being ``M⁻¹·Rᵀ``:
    the raster's own ray test.  With them, how far each point stands toward
    the viewer from the centre."""
    q, e = xy @ minv[:, :2].T, minv[:, 2]
    a, b = float(e @ e), q @ e
    t = (-b + np.sqrt(np.maximum(b * b - a * ((q * q).sum(axis=1) - 1.0), 0.0))) / a
    n = (q + t[:, None] * e) @ minv
    return n / np.sqrt((n * n).sum(axis=1))[:, None], t


def disc_stops(colours: np.ndarray, axes: np.ndarray):
    """An atom's radial gradient in its unit disc: the focus, the outer
    circle's centre, and the stop colours, evenly spaced from the one to the
    other.

    ``axes`` holds the outline's axes as rows, unit vectors in image
    directions, and ``colours`` is what the raster draws at :func:`_disc`'s
    points.  The stops are the least-squares fit of the interpolated gradient
    to them, so they answer for the whole disc and not for one ray across it.
    """
    f = axes @ highlight()                   # the focus in the outline's axes
    c = _unit(f) * GRADIENT_CENTRE
    # the parameter t of the circle through each point: centre f + t·(c − f),
    # radius t·GRADIENT_RADIUS, the larger root of |p − centre| = radius
    p, d = _disc() - f, c - f
    a = GRADIENT_RADIUS ** 2 - float(d @ d)
    b = p @ d
    t = np.clip((-b + np.sqrt(b * b + a * (p * p).sum(axis=1))) / a, 0.0, 1.0)
    n = GRADIENT_STOPS
    k = np.minimum((t * (n - 1)).astype(np.intp), n - 2)
    w = t * (n - 1) - k
    m = np.zeros((len(t), n))
    rows = np.arange(len(t))
    m[rows, k], m[rows, k + 1] = 1.0 - w, w
    # a stop no sample reaches takes its neighbours' colour
    smooth = 1e-3 * np.diff(np.eye(n), axis=0)
    target = np.concatenate([colours, np.zeros((n - 1, 3))])
    stops = np.linalg.lstsq(np.concatenate([m, smooth]), target, rcond=None)[0]
    return f, c, np.clip(stops, 0.0, 1.0)


def _fog_factor(z, fog):
    """``raster._fogged``'s factor at depth ``z``, a number or an array of
    them; 0 without fog."""
    if fog is None:
        return 0.0 * z
    z_start, z_end, f_max, _ = fog
    return f_max * np.clip((z_start - z) / (z_start - z_end), 0.0, 1.0)


def _fogged(col, z, fog) -> np.ndarray:
    """``col``, one colour or one a row, faded by its depth ``z``."""
    col = np.asarray(col, dtype=np.float64)
    if fog is None:
        return col
    f = np.asarray(_fog_factor(z, fog))[..., None]
    return col * (1.0 - f) + np.asarray(fog[3]) * f


def _token(text: str) -> str:
    """A label as one class token."""
    return re.sub(r"\s+", "_", str(text)) or "_"


def projected_ellipse(shape_view: np.ndarray, ppa: float):
    """``(rx, ry, angle)`` of the outline an ellipsoid projects to, in image
    pixels, ``angle`` the image-frame direction of the ``rx`` axis in degrees.

    ``shape_view`` is ``R·M``: a surface point is ``c + (R·M)·u`` with
    ``|u| = 1``, so the outline is the ellipse of shape matrix ``A·Aᵀ`` with
    ``A`` the top two rows, y flipped for the image's downward y.
    """
    a = np.asarray(shape_view, dtype=np.float64)[:2] * ppa
    a[1] = -a[1]
    c = a @ a.T
    vals, vecs = np.linalg.eigh(c)          # ascending
    rx, ry = math.sqrt(max(vals[1], 0.0)), math.sqrt(max(vals[0], 0.0))
    if rx - ry <= 1e-9 * max(rx, _EPS):
        return rx, ry, 0.0
    v = vecs[:, 1]
    angle = math.degrees(math.atan2(v[1], v[0]))
    if angle <= -90.0:
        angle += 180.0
    elif angle > 90.0:
        angle -= 180.0
    return rx, ry, angle


#: Directions round a stick's rim tried when finding where it is inside an atom.
RIM_SAMPLES = 16


class _Solids:
    """The drawn ellipsoids as arrays, for asking what a segment passes inside."""

    def __init__(self, atoms: Sequence[Mapping]):
        self.pos = np.array([a["pos"] for a in atoms], dtype=np.float64).reshape(-1, 3)
        self.inverse = np.array([a["inverse"] for a in atoms], dtype=np.float64).reshape(-1, 3, 3)

    def shown(self, start: np.ndarray, axis: np.ndarray, length: float,
              radius: float = 0.0) -> list[tuple[float, float]]:
        """The runs of ``start + t·axis``, ``t`` from 0 to ``length``, outside
        every atom: what a stick or line of ``radius`` along the unit ``axis``
        shows.

        A run ends where the last of the tube's rim goes in and starts where
        the first of it comes out, so a stick cut there leaves no gap against
        its ball; for a stick from a sphere's centre that is √(R² − r²).  A
        tube wider than an atom is never inside it.
        """
        q = np.einsum("nij,nj->ni", self.inverse, start - self.pos)
        a = self.inverse @ axis
        aa = (a * a).sum(axis=1)

        def crossing(c, a, aa):
            ab = (a * c).sum(axis=-1)
            disc = ab * ab - aa * ((c * c).sum(axis=-1) - 1.0)
            root = np.sqrt(np.maximum(disc, 0.0))
            return disc > 0.0, (-ab - root) / aa, (-ab + root) / aa

        hit, lo, hi = crossing(q, a, aa)
        near = np.flatnonzero(hit & (hi > 0.0) & (lo < length))
        if len(near) and radius > 0.0:
            e1 = _unit(np.cross(axis, [1.0, 0.0, 0.0] if abs(axis[0]) < 0.9 else [0.0, 1.0, 0.0]))
            e2 = np.cross(axis, e1)
            phi = 2.0 * math.pi * np.arange(RIM_SAMPLES) / RIM_SAMPLES
            rim = radius * (np.cos(phi)[:, None] * e1 + np.sin(phi)[:, None] * e2)
            c = q[near, None, :] + np.einsum("nij,kj->nki", self.inverse[near], rim)
            hit, lo, hi = crossing(c, a[near, None, :], aa[near, None])
            lo, hi, whole = lo.max(axis=1), hi.min(axis=1), hit.all(axis=1)
        else:
            lo, hi, whole = lo[near], hi[near], np.ones(len(near), dtype=bool)
        at, out = 0.0, []
        for k in np.argsort(lo):
            if not whole[k] or hi[k] <= lo[k]:
                continue
            if lo[k] > at:
                out.append((at, min(float(lo[k]), length)))
            at = max(at, float(hi[k]))
        if at < length:
            out.append((at, length))
        return [(p, q) for p, q in out if q - p > 1e-9]


def _at(pos) -> tuple:
    """A position as a key, to a thousandth of a picometre."""
    return tuple(round(float(v), 8) for v in pos)


def _pieces(runs, step: float):
    """Each run cut into pieces no longer than ``step``: ``(number, from, to,
    continues before, continues after)``, the numbers skipping one between
    runs so that no two pieces with an atom between them are neighbours.  A
    run's last piece ends at its end to the bit, which :func:`_stick_pieces`
    compares with the half's length."""
    number = 0
    for lo, hi in runs:
        n = max(1, math.ceil((hi - lo) / step))
        for k in range(n):
            yield (number, lo + (hi - lo) * (k / n),
                   hi if k == n - 1 else lo + (hi - lo) * ((k + 1) / n), k > 0, k < n - 1)
            number += 1
        number += 1


def _site_of(geometry: Mapping, index: int) -> str:
    return _token(geometry["sites"][geometry["atoms"][index]["site"]]["label"])


def piece_length(scene: Mapping) -> float:
    """The longest a stick or line piece may be, in Å: the smallest drawn
    semi-axis, so a piece behind an atom is never longer than the atom is
    wide, floored at :data:`PIECE_FLOOR`."""
    smallest = []
    for a in scene["atoms"]:
        if a["inverse"] is None:
            continue
        s = np.linalg.svd(np.asarray(a["shape"], dtype=np.float64).reshape(3, 3),
                          compute_uv=False)
        smallest.append(float(s.min()))
    return max(min(smallest, default=PIECE_FLOOR), PIECE_FLOOR)


def _hull(points: np.ndarray) -> list[int]:
    """Which points are the 2D convex hull's corners, counter-clockwise in a
    y-up frame (monotone chain)."""
    pts = np.round(points, 9)
    order = sorted(range(len(pts)), key=lambda k: tuple(pts[k]))

    def turn(o, a, b):
        (ox, oy), (ax, ay), (bx, by) = pts[o], pts[a], pts[b]
        return (ax - ox) * (by - oy) - (ay - oy) * (bx - ox)

    def chain(indices):
        out: list[int] = []
        for k in indices:
            while len(out) >= 2 and turn(out[-2], out[-1], k) <= 0:
                out.pop()
            out.append(k)
        return out[:-1]

    return chain(order) + chain(order[::-1])


#: The angle between the points a face's corner is cut back along, in radians.
CORNER_STEP = math.radians(10.0)


def _corner_reach(atom: Mapping, R: np.ndarray, w: np.ndarray) -> float:
    """How far along the unit view direction ``w`` from an atom's centre the
    atom hides what lies there.

    Leaving through the front of the surface, it is in sight from there on.
    Leaving through the back it is behind the atom until it is past the
    outline."""
    minv = np.asarray(atom["inverse"], dtype=np.float64).reshape(3, 3) @ R.T
    u = minv @ w
    if float(minv[:, 2] @ u) > 0.0:
        return 1.0 / math.sqrt(float(u @ u))
    a = (R @ np.asarray(atom["shape"], dtype=np.float64).reshape(3, 3))[:2]
    s = np.linalg.solve(a @ a.T, w[:2])
    return 1.0 / math.sqrt(max(float(w[:2] @ s), _EPS))


def _edge_reach(radii: tuple[float, float], w: np.ndarray, p: np.ndarray) -> float:
    """How far into a face, along its unit in-plane normal ``p`` to an edge
    along ``w``, the stick or line on that edge hides it: ``radii`` is how far
    in sight of the front it is from the axis, and how far across the screen
    where the face goes in behind it."""
    if p[2] > 0.0:
        return radii[0]
    side = _unit(np.array([w[1], -w[0], 0.0]))
    return radii[1] / max(abs(float(p @ side)), 0.1)


def _cut_back(corners: np.ndarray, R: np.ndarray, by_pos: Mapping, along: Mapping) -> np.ndarray:
    """A face's outline in the view, ``corners`` in order round it, less what
    its own corner atoms and the sticks or lines along its edges hide.

    A face runs through the centre of each atom at its corners, and a painter
    puts all of it over the atom or none.  The raster's depth test shows it
    from where it comes out of the ball, so that is where it is cut: each edge
    moves in by what lies along it and each corner becomes the arc it leaves
    its atom by.
    """
    n = len(corners)
    v = corners @ R.T
    keys = [_at(c) for c in corners]
    inset = []
    for i in range(n):
        j = (i + 1) % n
        w = _unit(v[j] - v[i])
        away = v.mean(axis=0) - v[i]
        p = _unit(away - (away @ w) * w)
        radii = along.get(frozenset((keys[i], keys[j])))
        inset.append(0.0 if radii is None else _edge_reach(radii, w, p))
    out = []
    for i in range(n):
        after, before = v[(i + 1) % n] - v[i], v[i - 1] - v[i]
        u = _unit(after)
        cos = float(u @ _unit(before))
        omega = math.acos(min(max(cos, -1.0), 1.0))
        q = _unit(_unit(before) - cos * u)
        d1, d2 = inset[i], inset[i - 1]
        # past the middle of an edge its other end's atom answers
        limit = 0.5 * math.sqrt(min(float(after @ after), float(before @ before)))
        atoms = by_pos.get(keys[i], ())

        def reach(phi):
            w = math.cos(phi) * u + math.sin(phi) * q
            return min(max((_corner_reach(a, R, w) for a in atoms), default=0.0), limit)

        lo, hi = 0.0, omega
        for _ in range(6):                  # where the arc meets each edge, moved in
            lo = math.asin(min(d1 / max(reach(lo), _EPS), 1.0)) if d1 else 0.0
            hi = omega - (math.asin(min(d2 / max(reach(hi), _EPS), 1.0)) if d2 else 0.0)
        if not atoms or lo >= hi:
            sin = max(math.sin(omega), 1e-6)
            out.append(v[i] + (d2 * u + d1 * (math.cos(omega) * u + math.sin(omega) * q)) / sin)
            continue
        steps = max(1, math.ceil((hi - lo) / CORNER_STEP))
        for k in range(steps, -1, -1):      # in from the edge before, out by the next
            phi = lo + (hi - lo) * k / steps
            out.append(v[i] + reach(phi) * (math.cos(phi) * u + math.sin(phi) * q))
    return np.asarray(out)[:, :2]


def display_list(scene: Mapping, geometry: Mapping, rotation, frame: Frame, *,
                 labels: Sequence[tuple] = (), em: float = 0.0,
                 accent=(0.0, 0.0, 0.0), ink=(0.0, 0.0, 0.0), fog=None) -> list[dict]:
    """Every primitive of the picture, sorted far to near.

    Each is a dict with ``kind`` (``atom``, ``ring``, ``stick``, ``line``,
    ``face`` or ``text``), ``depth`` (view z, toward the viewer; text sorts
    last), ``cls`` (D5's class) and the shape in image pixels.  ``labels``
    are ``render._labels``' strings and ``em`` their size in pixels; their
    ``accent``/``ink`` colours are rgb triples.  ``fog`` is the raster's
    ``(z_start, z_end, f_max, colour)`` or ``None``.
    """
    R = np.asarray(rotation, dtype=np.float64).reshape(3, 3)
    ppa = frame.ppa

    def px(c):
        return ((float(c[0]) - frame.x0) * ppa, (frame.y0 - float(c[1])) * ppa)

    items: list[dict] = []
    fog_colour = None if fog is None else tuple(fog[3])
    disc = _disc()
    drawn = [a for a in scene["atoms"] if a["inverse"] is not None]
    solids = _Solids(drawn)
    by_pos: dict[tuple, list] = {}
    for order, a in enumerate(drawn):
        by_pos.setdefault(_at(a["pos"]), []).append(a)
        c = R @ np.asarray(a["pos"], dtype=np.float64)
        shape = np.asarray(a["shape"], dtype=np.float64).reshape(3, 3)
        sv = R @ shape
        rx, ry, angle = projected_ellipse(sv, ppa)
        t = math.radians(angle)
        axes = np.array([[math.cos(t), math.sin(t)], [-math.sin(t), math.cos(t)]])
        site = _site_of(geometry, a["index"])
        cx, cy = px(c)
        # a tie in depth goes to the atom reaching nearer the viewer, so of two
        # sites sharing a position (a mixed site) the larger along the line of
        # sight is drawn last, near enough what the raster's depth test shows
        # (which sees 1/|M⁻¹ẑ| on the centre ray, not this support); each
        # atom's rings follow it, so a larger atom drawn later covers them
        reach = math.sqrt(float(sv[2] @ sv[2]))
        tie = (reach, order)
        # the disc's points as view offsets, y up
        xy = (disc * (rx, ry)) @ axes * (1.0 / ppa, -1.0 / ppa)
        minv = np.asarray(a["inverse"], dtype=np.float64).reshape(3, 3) @ R.T
        normals, proud = _front(minv, xy)
        z = float(c[2])
        gradient = disc_stops(_fogged(shade(a["color"], normals), z + proud, fog), axes)
        items.append({"kind": "atom", "depth": float(c[2]), "tie": (*tie, 0),
                      "cls": f"atom {site}",
                      "cx": cx, "cy": cy, "rx": rx, "ry": ry, "angle": angle,
                      # how far the front stands proud of the outline's plane
                      "bulge": 1.0 / math.sqrt(float(minv[:, 2] @ minv[:, 2])),
                      "gradient": gradient, "fog": _fog_factor(z, fog),
                      "fog_colour": fog_colour})
        if a["rings"]:
            items += _rings(a, R, shape, c, px, ppa, site, fog, (*tie, 1))

    step = piece_length(scene)
    for number, h in enumerate(scene["halves"]):
        items += _stick_pieces(h, number, geometry, solids, R, px, ppa, step, fog)

    for number, line in enumerate(scene["lines"]):
        # hidden inside every atom it ends in or passes through (a polyhedron's
        # vertex, an atom on a cell edge), or its pieces nearer than the atom's
        # centre would sort in front of the ball they are inside
        a = np.asarray(line["a"], dtype=np.float64)
        b = np.asarray(line["b"], dtype=np.float64)
        length = math.sqrt(float((b - a) @ (b - a)))
        if length < 1e-9:
            continue
        w = (b - a) / length
        runs = solids.shown(a, w, length, 0.5 * line["width"] * frame.px_scale / ppa)
        cls = "cell" if line["width"] == CELL_WIDTH_PX else "edge"
        A, wv = R @ a, R @ w
        fade = _fade(line["color"], float(A[2]), float(A[2] + wv[2] * length),
                     lambda z, A=A, wv=wv: px(A + wv * (z - A[2]) / wv[2]), fog)
        for k, t0, t1, _, _ in _pieces(runs, step):
            p, q = A + wv * t0, A + wv * t1
            z = float(p[2] + q[2]) / 2
            items.append({"kind": "line", "depth": z, "cls": cls, "a": px(p), "b": px(q),
                          "of": ("line", number), "piece": k,
                          "width": line["width"] * frame.px_scale,
                          "color": tuple(_fogged(line["color"], float(A[2]), fog)),
                          "gradient": fade})

    # the sticks and lines drawn from corner to corner of a face
    along: dict[frozenset, tuple[float, float]] = {}
    for line in scene["lines"]:
        along[frozenset((_at(line["a"]), _at(line["b"])))] = (
            0.0, 0.5 * line["width"] * frame.px_scale / ppa)
    for h in scene["halves"]:
        bond = geometry["bonds"][h["bond"]]
        along[frozenset((_at(bond["a"]), _at(bond["b"])))] = (h["radius"], h["radius"])

    light = _light()
    polys = geometry.get("polyhedra", [])
    for face in scene["faces"]:
        if face["kind"] == "polyhedron":
            cls = f"face {_token(polyhedron_formula(geometry, polys[face['index']]))}"
        else:
            cls = f"fill {face['kind']}"
        items += _faces(face, R, px, light, cls, fog, by_pos, along)

    for text, x, y, is_axis, *_ in labels:
        # a site label's text is its site's label, so it carries the site's
        # class as every other element of the site does (D5)
        items.append({"kind": "text", "depth": math.inf, "cls": "label axis" if is_axis
                      else f"label {_token(text)}", "x": float(x), "y": float(y),
                      "text": str(text),
                      "em": float(em), "color": tuple(accent if is_axis else ink)})
    # stable: equal keys keep the scene's order, as the GUI's LEQUAL test does
    items.sort(key=lambda it: (it["depth"], it.get("tie", (0.0, 0, 0))))
    return items


def _box(it: Mapping) -> tuple[float, float, float, float]:
    """An item's bounding box in image pixels, with a pixel's margin for the
    ink its stroke or its antialiasing puts outside its shape."""
    if it["kind"] == "atom":
        r = max(it["rx"], it["ry"])
        xs, ys = (it["cx"] - r, it["cx"] + r), (it["cy"] - r, it["cy"] + r)
        pad = 1.0
    else:
        pts = it["points"] if "points" in it else (it["a"], it["b"])
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        pad = 1.0 + (it["r"] + it["minor"] if it["kind"] == "stick" else it.get("width", 0.0))
    return min(xs) - pad, max(xs) + pad, min(ys) - pad, max(ys) + pad


def joined(items: Sequence[dict]) -> list[dict]:
    """The display list with each stick's and line's pieces put back together
    wherever nothing drawn between them touches them.

    The cuts are there for what passes between two pieces of one bond
    (:func:`display_list`), and most bonds have nothing pass.  Joined, such a
    bond half is one shape to select in an editor, and shows no seam.  A piece
    moves later in the order to join the next, so it may cross only items its
    own box misses.  Pieces that depth cueing fades apart stay apart.
    """
    shapes = [k for k, it in enumerate(items) if it["kind"] != "text"]
    boxes = np.full((len(items), 4), np.nan)
    if shapes:
        boxes[shapes] = [_box(items[k]) for k in shapes]
    out: list[dict | None] = list(items)
    runs: dict[tuple, list[int]] = {}        # what each bond half or line has open
    for k, it in enumerate(items):
        if "of" not in it:
            continue
        run = runs.get(it["of"], [])
        if run:
            last = out[run[-1]]
            between = boxes[run[-1] + 1:k]
            clear = not any(((between[:, 0] < b[1]) & (b[0] < between[:, 1])
                             & (between[:, 2] < b[3]) & (b[2] < between[:, 3])).any()
                            for b in boxes[run])
            lo, hi = last["piece"], last.get("last", last["piece"])
            same = last.get("fog") == it.get("fog") and last["color"] == it["color"]
            if clear and same and it["piece"] in (lo - 1, hi + 1):
                before = it["piece"] < lo
                out[k] = {**it, "piece": min(lo, it["piece"]), "last": max(hi, it["piece"]),
                          "a": it["a"] if before else last["a"],
                          "b": last["b"] if before else it["b"]}
                if "continues" in it:
                    ends = (it, last) if before else (last, it)
                    out[k]["continues"] = (ends[0]["continues"][0], ends[1]["continues"][1])
                out[run[-1]] = None
                runs[it["of"]] = [*run, k]
                continue
        runs[it["of"]] = [k]
    return [it for it in out if it is not None]


def _rings(atom, R, shape, c, px, ppa, site, fog, tie) -> list[dict]:
    """The visible runs of an ellipsoid's three principal rings, as polylines,
    sorting at the atom's own depth straight after it (``tie``)."""
    inverse = np.asarray(atom["inverse"], dtype=np.float64).reshape(3, 3)
    base = np.asarray(atom["color"], dtype=np.float64)
    lum = float(np.asarray(LOOK["luma"]) @ base)
    mid = base * (LOOK["ambient"] + 0.5 * LOOK["diffuse"])
    ink = (mid + LOOK["ring_lighten"] * (1.0 - mid) if lum < LOOK["ring_dark"]
           else mid * LOOK["ring_darken"])
    ink = _fogged(np.clip(ink, 0.0, 1.0), float(c[2]), fog)
    phi = np.linspace(0.0, 2.0 * math.pi, RING_SAMPLES, endpoint=False)
    out = []
    for k in range(3):
        i, j = [m for m in range(3) if m != k]
        u = np.zeros((RING_SAMPLES, 3))
        u[:, i], u[:, j] = np.cos(phi), np.sin(phi)
        pts = c + (R @ shape @ u.T).T
        nz = (R @ inverse.T @ u.T).T[:, 2]  # the normal's view z, M⁻ᵀ·u
        seen = nz > 0.0
        if not seen.any():
            continue
        width = max(2.0 * LOOK["ring_width"] * ppa
                    * math.hypot(*(R @ shape[:, k])[:2]), 0.5)
        for run in _runs(seen):
            out.append({"kind": "ring", "depth": float(c[2]), "tie": tie, "cls": f"ring {site}",
                        "points": [px(pts[m]) for m in run], "width": width,
                        "color": tuple(ink)})
    return out


def _runs(mask: np.ndarray) -> list[list[int]]:
    """The cyclic runs of ``True`` in ``mask``, each a list of indices."""
    n = len(mask)
    if mask.all():
        return [list(range(n)) + [0]]
    start = int(np.argmin(mask))            # a False: no run wraps past it
    runs, cur = [], []
    for s in range(1, n + 1):
        m = (start + s) % n
        if mask[m]:
            cur.append(m)
        elif cur:
            runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    return [r for r in runs if len(r) >= 2]


def _stick_pieces(h, number, geometry, solids, R, px, ppa, step, fog) -> list[dict]:
    """A bond half, left out inside the atoms it meets and cut into pieces."""
    # a half's end is its atom's centre, or an image of it the bond reaches
    # across a cell face: the site is the bond's, the atom whatever is drawn there
    bond = geometry["bonds"][h["bond"]]
    own = bond["i"] if list(h["from"]) == list(bond["a"]) else bond["j"]
    A = np.asarray(h["from"], dtype=np.float64)
    B = np.asarray(h["to"], dtype=np.float64)
    length = math.sqrt(float((B - A) @ (B - A)))
    if length < 1e-9:
        return []
    w = (B - A) / length
    runs = solids.shown(A, w, length, h["radius"])
    Av, Bv = R @ A, R @ B
    wv = R @ w
    side = np.array([wv[1], -wv[0], 0.0])  # across the axis, in the screen
    if float(side @ side) < 1e-18:
        return []                           # seen end on: its atom covers it
    side = side / math.sqrt(float(side @ side))
    r = h["radius"] * ppa
    site = _site_of(geometry, own)
    mid = (Av + Bv) / 2
    centre = px(mid)
    across = np.array([side[0], -side[1]])  # image directions
    g0 = (centre[0] - across[0] * r, centre[1] - across[1] * r)
    g1 = (centre[0] + across[0] * r, centre[1] + across[1] * r)
    f = (np.array([0.0, 0.0, 1.0]) - wv[2] * wv)
    f = _unit(f)
    # how far the front stands proud of the axis, and of the sides
    bulge = h["radius"] / math.hypot(wv[0], wv[1])
    stops = []
    for k in range(GRADIENT_STOPS):
        s = -1.0 + 2.0 * k / (GRADIENT_STOPS - 1)
        normal = s * side + math.sqrt(max(0.0, 1.0 - s * s)) * f
        stops.append((k / (GRADIENT_STOPS - 1), shade(h["color"], normal),
                      bulge * math.sqrt(max(0.0, 1.0 - s * s))))
    # a piece reaches half a pixel over each piece it continues, and over the
    # other half at the bond's middle, so no antialiased seam shows there
    lap = wv * (0.5 / (ppa * max(math.hypot(wv[0], wv[1]), 1e-9)))
    out = []
    for k, t0, t1, before, after in _pieces(runs, step):
        after = after or t1 >= length
        p, q = Av + wv * t0, Av + wv * t1
        z = float(p[2] + q[2]) / 2
        out.append({"kind": "stick", "depth": z, "cls": f"stick {site}",
                    "a": px(p - lap if before else p),
                    "b": px(q + lap if after else q), "r": r,
                    "across": (float(across[0]), float(across[1])), "color": tuple(h["color"]),
                    "minor": r * abs(float(wv[2])),
                    "bulge": bulge,
                    "gradient": (g0, g1, [(t, _fogged(col, z + up, fog)) for t, col, up in stops]),
                    "of": ("half", number), "piece": k,
                    "continues": (before, after), "toward": float(wv[2]), "fog": _fog_factor(z, fog),
                    "fog_colour": None if fog is None else tuple(fog[3])})
    return out


def _faces(face, R, px, light, cls, fog, by_pos, along) -> list[dict]:
    """A face entry's triangles, merged into one polygon per plane.

    A fill (a ring, or a named face) whose triangles all face one way is an
    open fan over a convex polygon (:func:`.rings.ring_fills`,
    :func:`.rings.face_fill`) and is one polygon whatever its deviation from
    a plane; a closed hull always holds triangles facing apart, and is split
    by plane as a polyhedron is.  Each is cut back where the atoms at its
    corners, and the sticks between them, hide it (:func:`_cut_back`)."""
    tri = np.asarray(face["triangles"], dtype=np.float64).reshape(-1, 3, 3)
    nrm = np.asarray(face["normals"], dtype=np.float64).reshape(-1, 3)
    base = np.asarray(face["color"], dtype=np.float64)
    planes: dict[tuple, list[int]] = {}
    if face["kind"] != "polyhedron" and len(nrm) and bool((nrm @ nrm[0] > 0.0).all()):
        planes[()] = list(range(len(nrm)))
    else:
        for t, n in enumerate(nrm):
            key = (*np.round(n, 6), round(float(n @ tri[t, 0]), 6))
            planes.setdefault(key, []).append(t)
    out = []
    for members in planes.values():
        # each corner once: a fan repeats its first vertex in every triangle
        points = tri[members].reshape(-1, 3)
        corners = points[np.unique(np.round(points, 9), axis=0, return_index=True)[1]]
        verts = corners @ R.T
        nv = R @ _unit(nrm[members].sum(axis=0))
        if abs(nv[2]) < 1e-12:
            continue                        # seen edge on
        if nv[2] < 0.0:
            nv = -nv                        # lit from the side it shows
        d = max(float(nv @ light), 0.0)
        col = base * (LOOK["ambient"] + LOOK["face_diffuse"] * d)
        z = float(verts[:, 2].mean())
        # the way depth rises across the screen, and where on it the plane is at a
        # depth; the plane's own depths, since a puckered fill's corners leave it
        # and seen face on it has no slope to spread theirs along
        centre, slope = verts.mean(axis=0), -nv[:2] / nv[2]
        depths = centre[2] + (verts[:, :2] - centre[:2]) @ slope

        def at(z, centre=centre, slope=slope):
            return px(centre[:2] + slope * (z - centre[2]) / float(slope @ slope))

        ring = _hull(verts[:, :2])
        if len(ring) < 3:
            continue
        out.append({"kind": "face", "depth": z, "cls": cls,
                    "points": [px(p) for p in _cut_back(corners[ring], R, by_pos, along)],
                    "color": tuple(_fogged(np.clip(col, 0.0, 1.0), z, fog)),
                    "gradient": _fade(np.clip(col, 0.0, 1.0), float(depths.min()),
                                      float(depths.max()), at, fog)})
    return out


def _fade(col, z0: float, z1: float, at, fog):
    """A flat shape's depth cueing as a linear gradient, ``(from, to, stops)``
    as a stick's, or ``None`` where one colour does.

    ``at`` gives the image point where the shape is at a depth.  Exact: depth
    is linear along a line and across a plane, and the fog linear in depth
    between where it starts and where it ends, so a stop at each will do."""
    lo, hi = min(z0, z1), max(z0, z1)
    if fog is None or abs(_fog_factor(lo, fog) - _fog_factor(hi, fog)) < 1.0 / 255.0:
        return None
    depths = [lo, *sorted(z for z in fog[:2] if lo < z < hi), hi]
    return at(lo), at(hi), [((z - lo) / (hi - lo), _fogged(col, z, fog)) for z in depths]


# ----------------------------------------------------------------------
# the SVG
# ----------------------------------------------------------------------

def _attr(text: str) -> str:
    """Text for a double-quoted attribute: a CIF label may hold a quote."""
    return escape(text, {'"': "&quot;"})


def _num(v: float) -> str:
    """A coordinate to a hundredth of a pixel, without trailing zeros."""
    text = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def _hex(col) -> str:
    c = np.clip(np.asarray(col, dtype=np.float64), 0.0, 1.0)
    return "#" + "".join(f"{int(math.floor(v * 255.0 + 0.5)):02x}" for v in c)


def svg(items: Sequence[dict], frame: Frame, *, background=None, dpi: float | None = None,
        outline=None) -> str:
    """The display list as an SVG document, far to near.

    User units are the PNG's pixels, so ``StructureFigure.atoms`` and
    ``letters`` hold for both.  ``background`` is an rgb triple or ``None``
    for transparent; ``dpi`` sets the physical width and height, as it sets
    the PNG's ``pHYs``; ``outline`` is ``(width_px, depth step in Å, rgb)``,
    the raster's tuple, and inks a band inside each atom's rim and each
    stick's sides (:func:`_ink_width`), faded as its element is.  Every element
    carries D5's class, so selecting one ``Ca1`` selects them all.
    """
    w, h = frame.width, frame.height
    if dpi is not None:
        size = f'width="{w / float(dpi):.4f}in" height="{h / float(dpi):.4f}in"'
    else:
        size = f'width="{w}" height="{h}"'
    head = [f'<svg xmlns="http://www.w3.org/2000/svg" {size} viewBox="0 0 {w} {h}">',
            f"<title>{DIST_NAME} structure figure</title>"]
    defs: list[str] = []
    body: list[str] = []
    if background is not None:
        body.append(f'<rect class="background" width="{w}" height="{h}" '
                    f'fill="{_hex(background)}"/>')
    gradients: dict[str, str] = {}

    def paint(tag: str, place: str, stops) -> str:
        """A gradient's ``url``; two alike are one definition."""
        text = place + ">" + "".join(
            f'<stop offset="{t:.4f}" stop-color="{_hex(c)}"/>' for t, c in stops)
        if text not in gradients:
            gradients[text] = f"g{len(gradients)}"
            defs.append(f'<{tag} id="{gradients[text]}" {text}</{tag}>')
        return f"url(#{gradients[text]})"

    def linear(start, end, stops) -> str:
        return paint("linearGradient", 'gradientUnits="userSpaceOnUse" '
                     f'x1="{_num(start[0])}" y1="{_num(start[1])}" '
                     f'x2="{_num(end[0])}" y2="{_num(end[1])}"', stops)

    for it in items:
        kind = it["kind"]
        if kind == "atom":
            focus, centre, stops = it["gradient"]
            fx, fy, gx, gy = (0.5 + 0.5 * v for v in (*focus, *centre))
            fill = paint("radialGradient", f'cx="{gx:.4f}" cy="{gy:.4f}" '
                         f'r="{0.5 * GRADIENT_RADIUS:.4f}" fx="{fx:.4f}" fy="{fy:.4f}"',
                         [(k / (GRADIENT_STOPS - 1), c) for k, c in enumerate(stops)])
            rot = (f' transform="rotate({_num(it["angle"])} {_num(it["cx"])} {_num(it["cy"])})"'
                   if it["angle"] else "")
            rx, ry, rim = it["rx"], it["ry"], ""
            if outline is not None:
                # a stroke is centred on its path, so the path moves in by half
                # of it and the ink ends where the atom does
                r = math.sqrt(rx * ry)
                ink = min(_ink_width(outline, r, it["bulge"]), rx, ry)
                rx, ry = rx - 0.5 * ink, ry - 0.5 * ink
                rim = f' stroke="{_hex(_ink(it, outline))}" stroke-width="{_num(ink)}"'
            body.append(f'<ellipse class="{_attr(it["cls"])}" cx="{_num(it["cx"])}" '
                        f'cy="{_num(it["cy"])}" rx="{_num(rx)}" ry="{_num(ry)}"'
                        f'{rot} fill="{fill}"{rim}/>')
        elif kind == "ring":
            pts = " ".join(f"{_num(x)},{_num(y)}" for x, y in it["points"])
            body.append(f'<polyline class="{_attr(it["cls"])}" points="{pts}" fill="none" '
                        f'stroke="{_hex(it["color"])}" stroke-width="{_num(it["width"])}" '
                        'stroke-linecap="round" stroke-linejoin="round"/>')
        elif kind == "stick":
            body.append(_stick_path(it, linear(*it["gradient"]), outline))
        elif kind == "line":
            (ax, ay), (bx, by) = it["a"], it["b"]
            ink = _hex(it["color"]) if it["gradient"] is None else linear(*it["gradient"])
            body.append(f'<line class="{_attr(it["cls"])}" x1="{_num(ax)}" y1="{_num(ay)}" '
                        f'x2="{_num(bx)}" y2="{_num(by)}" stroke="{ink}" '
                        f'stroke-width="{_num(it["width"])}" stroke-linecap="square"/>')
        elif kind == "face":
            pts = " ".join(f"{_num(x)},{_num(y)}" for x, y in it["points"])
            # opacity and not fill-opacity: of a gradient, macOS's Preview draws
            # the second wrongly in the PDF rsvg-convert makes
            fill = _hex(it["color"]) if it["gradient"] is None else linear(*it["gradient"])
            body.append(f'<polygon class="{_attr(it["cls"])}" points="{pts}" '
                        f'fill="{fill}" opacity="{POLY_ALPHA}"/>')
        elif kind == "text":
            # dy puts the baseline where the PNG's strokes have it, and every
            # converter reads it; dominant-baseline not all of them do
            body.append(f'<text class="{_attr(it["cls"])}" x="{_num(it["x"])}" '
                        f'y="{_num(it["y"])}" font-family="Helvetica, Arial, sans-serif" '
                        f'font-size="{_num(it["em"])}" text-anchor="middle" '
                        f'dy="{glyphs.MIDDLE_UNITS / glyphs.EM_UNITS:g}em" fill="{_hex(it["color"])}">'
                        f'{escape(it["text"])}</text>')
    parts = head
    if defs:
        parts += ["<defs>", *defs, "</defs>"]
    return "\n".join([*parts, *body, "</svg>", ""])


def _ink_width(outline, r: float, bulge: float) -> float:
    """How far in from the edge of a round solid the raster's outline reaches,
    in pixels.

    The raster inks a sample with another within the outline's width that lies
    more than its depth step behind.  Within that width of the edge the other
    is off the solid; further in, a solid of radius ``r`` pixels standing
    ``bulge`` Å proud of its edge still falls away by the step, so a large
    ball wears a wider rim.  In units of ``r`` and ``bulge`` the profile is a
    unit circle, and the innermost inked point starts the chord ``d`` across
    and ``k`` down.
    """
    d = outline[0] / max(r, _EPS)
    k = outline[1] / max(bulge, _EPS)
    reach = min(d, 1.0)
    chord = math.hypot(d, k)
    if chord < 2.0:
        mid = math.sqrt(1.0 - 0.25 * chord * chord) / chord
        if mid * d >= 0.5 * k:              # both ends on the front
            reach = max(reach, min(1.0 - (mid * k - 0.5 * d), 1.0))
    return reach * r


def _ink(it: Mapping, outline) -> np.ndarray:
    """The outline's colour on one element, faded as the element is."""
    ink = np.asarray(outline[2], dtype=np.float64)
    if not it["fog"]:
        return ink
    return ink * (1.0 - it["fog"]) + np.asarray(it["fog_colour"]) * it["fog"]


def _stick_path(it: dict, fill: str, outline) -> str:
    """A piece's outline: its sides, closed at each end by the outer half of
    the ellipse its circular section projects to."""
    (ax, ay), (bx, by) = it["a"], it["b"]
    nx, ny = it["across"]
    r, minor = it["r"], it["minor"]
    angle = _num(math.degrees(math.atan2(ny, nx)))
    p0 = (ax + nx * r, ay + ny * r)
    p1 = (bx + nx * r, by + ny * r)
    p2 = (bx - nx * r, by - ny * r)
    p3 = (ax - nx * r, ay - ny * r)
    # in the image's y-down frame sweep 1 turns from +n toward (−n_y, n_x), so
    # one flag bulges the end at b away from a and the end at a away from b
    dx, dy = bx - ax, by - ay
    sweep = 1 if (nx * dy - ny * dx) > 0 else 0
    d = (f"M{_num(p0[0])},{_num(p0[1])} L{_num(p1[0])},{_num(p1[1])} "
         f"A{_num(r)},{_num(minor)} {angle} 0 {sweep} {_num(p2[0])},{_num(p2[1])} "
         f"L{_num(p3[0])},{_num(p3[1])} "
         f"A{_num(r)},{_num(minor)} {angle} 0 {sweep} {_num(p0[0])},{_num(p0[1])} Z")
    out = f'<path class="{_attr(it["cls"])}" d="{d}" fill="{fill}"/>'
    if outline is not None:
        ink = _ink_width(outline, r, it["bulge"])
        q = r - 0.5 * ink                   # inside the stick's sides, as an atom's rim is
        # the far end's rim bulges back over the piece behind and covers its
        # sides' ink there, so these sides start as far back as it reaches;
        # not where the stick leaves an atom
        over = it["minor"] * math.sqrt(max(0.0, 1.0 - (1.0 - ink / r) ** 2))
        run = max(math.hypot(dx, dy), _EPS)
        ux, uy = dx / run * over, dy / run * over
        if it["toward"] < 0.0 and it["continues"][1]:
            bx, by = bx + ux, by + uy
        elif it["toward"] > 0.0 and it["continues"][0]:
            ax, ay = ax - ux, ay - uy
        sides = " ".join(f"M{_num(ax + s * nx * q)},{_num(ay + s * ny * q)} "
                         f"L{_num(bx + s * nx * q)},{_num(by + s * ny * q)}" for s in (1, -1))
        out += (f'<path class="{_attr(it["cls"])} outline" d="{sides}" fill="none" '
                f'stroke="{_hex(_ink(it, outline))}" stroke-width="{_num(ink)}"/>')
    return out
