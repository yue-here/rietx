"""``render_structure``: the structure viewer's picture as an array (WP-1470).

The geometry is the GUI's (``rietx.gui.structure3d.build``), the scene rules
are the GUI's (:mod:`.scene`, held equal by a corpus), and the drawing is the
GUI's renderer solved on the CPU (:mod:`.raster`).  What this module adds is
what a browser supplied: a view named in crystallographic terms
(:mod:`.views`), a frame fitted to what is drawn, the letters (:mod:`.glyphs`),
and a PNG.

**Everything the GUI sizes in CSS pixels is scaled as the GUI scales an
export** (``gl3d.ts``, device over CSS width): a line of 2 CSS px is
``2 × long side / CANVAS_CSS_PX`` image pixels, so a 3000 px figure for print
has lines three times as wide as a 1000 px one and the same proportions.
"""

from __future__ import annotations

import copy
import functools
import math
import struct
import zlib
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np

from .._page import DPI, FONT_SIZE, PIXELS, WIDTH, check_annotate
from ..theme import TOKENS
from . import cut, glyphs, raster, rings, scene3d, vector, views
from . import report as rp
from . import scene as sc
from .report import FigureReport

#: The CSS width the GUI's pixel sizes are drawn against: an image whose long
#: side is this many pixels has the GUI's on-screen line widths and letters.
#: It is the structure canvas's long side in the GUI's default layout at a
#: 1400 × 900 window (measured 507 × 300 by ``test_structure3d_browser.py``),
#: so a render at ``size=N`` matches the GUI's own export at long side N from
#: that window.  The canvas follows the window, so this is a choice of window.
CANVAS_CSS_PX = 507.0
#: The fitted content leaves this fraction of the frame's width and height on
#: each side, ChimeraX ``view``'s default ``pad``: ``render_structure``'s
#: default ``pad``.  ``pad=0`` leaves only the room a line's half-width and a
#: letter need, 3 to 15 px at 1000 px (WP-1468).
FIT_PAD = 0.05
#: The GUI's a, b, c: ``--text-sm``, in CSS px.
LETTER_EM_CSS = 11.5
#: The title's em, in CSS px: the other figures' type, on the page they share.
TITLE_EM_CSS = FONT_SIZE / 72.0 * DPI * CANVAS_CSS_PX / PIXELS
#: A title's line pitch, in ems, and the air over and under the lines.
TITLE_LINE, TITLE_AIR = 1.4, 0.4
#: An outline is this wide, in CSS px, when ``outline=True`` (D9).
OUTLINE_CSS = 1.0
#: The default long side: an agent looking at its own picture.
DEFAULT_SIZE = PIXELS
#: The default antialiasing: samples along each side of a pixel.
DEFAULT_SUPERSAMPLE = 2
MAX_SUPERSAMPLE = 4
#: The palette a figure shown in a notebook is quantised to: the fit figure's
#: ``viz.plots._NOTEBOOK_COLOURS``, restated rather than imported because this
#: package's imports are the boundary WP-1505's split moves
#: (``tests/test_figure_boundary.py``); ``tests/test_display.py`` holds them equal.
NOTEBOOK_COLOURS = 256
#: The ground a notebook's dark copy is drawn on (WP-1970): the fit figure's
#: ``viz.plots.PALETTES["dark"]["ground"]``, restated for the same reason and
#: held equal by the same test.
NOTEBOOK_DARK_GROUND = "#1d1813"
#: The ground ``style=`` picks where ``background=`` is left at ``"auto"``.
GROUNDS = {"light": "#ffffff", "dark": NOTEBOOK_DARK_GROUND}
MODES = ("ball", "ellipsoid")
#: What ``path=`` writes, by suffix: the picture (``.png``, or ``.svg`` as vector
#: shapes, WP-1536 D1; the raster runs either way) or the scene for a ray tracer
#: (``.pov``, ``.glb``: :mod:`.scene3d`, WP-1537).
WRITERS = (".png", ".svg", ".pov", ".glb")
#: The two of them that write the scene, which carries no pixel.
SCENES = (".pov", ".glb")
#: The places tried for a site label, in order, as (right, up) signs: up and
#: to the right first, which is where every label went before #666.
LABEL_ANCHORS = ((1, 1), (1, 0), (0, 1), (-1, 1), (-1, 0), (1, -1), (0, -1), (-1, -1))
#: A label beside the atom on a diagonal has the middle of its near side this
#: many projected radii right or left of the atom's centre and as many above
#: or below it.  On an axis it is this times √2 out, the same distance.
LABEL_OFFSET = 0.72


@dataclass(frozen=True)
class StructureFigure:
    """What :func:`render_structure` drew.

    ``image`` is ``uint8``, straight alpha;
    ``np.asarray(figure)`` and ``plt.imshow(figure)`` both take it.
    ``rotation``, ``origin`` and ``pixels_per_angstrom`` make the map
    :meth:`to_px` applies.
    ``atoms`` and ``letters`` let a caller annotate
    without re-projecting.  ``path`` can be a PNG, SVG, POV-Ray scene or glTF binary.
    ``palette`` is
    before any dimming of the images outside the cell.  A site recoloured in part
    (:func:`~rietx.viz.recolour`) appears again as ``"<label> (recoloured)"``.
    ``polyhedron_palette`` is by formula
    (``"SiO₄"``): its centre's colour before any dimming, which its faces are
    drawn in at :data:`.scene.POLY_ALPHA` opacity and its edges darker.  A formula drawn
    in two colours appears again as ``"<formula> (recoloured)"``.

    A ``candidates`` view is passed back with the same ``up`` and
    ``turn``; beside it are the ``hidden`` share and the ``empty`` share it read at 256 px
    from atoms and bonds alone.  ``recipe``, with the same first argument,
    gives ``image`` bit for
    bit.  It is JSON-serialisable, with ``view`` the rotation drawn and ``up`` and ``turn``
    folded into it.  The first argument is the caller's to keep.

    Attributes
    ----------
    image
        The picture, as an array of height × width × 4 bytes: red, green, blue and
        opacity.
    rotation
        The view drawn, as three unit vectors in the structure's Cartesian frame:
        the screen's right, its up, and toward the viewer. Pass it as ``view=`` to
        draw the same view.
    pixels_per_angstrom
        The scale of the picture, in pixels per Å.
    origin
        Where the top-left corner lies, in Å along the first two rows of
        ``rotation``.
    atoms
        One dict per atom drawn: its site, its label and species, its centre ``x``
        and ``y`` in pixels from the top-left corner, and its ``depth`` toward the
        viewer in Å. ``boundary`` is true for a repeat on the cell's far faces or
        outside it.
    letters
        The axis letters a, b and c, and where each was drawn, in the same pixels.
    path
        The file written. ``None`` where no path was given.
    palette
        The colour of each site label drawn, as ``#rrggbb``, for a legend.
    polyhedron_palette
        The colour of each kind of polyhedron drawn, by its formula.
    report
        What a look at the picture would show, as numbers.
    candidates
        The best views that ``view="auto"`` found, the one drawn first. Each is a
        dict with a ``view`` to pass back. Empty for any other view.
    recipe
        The arguments that draw this picture again: ``render_structure(structure,
        **figure.recipe)``. The structure and ``path`` are not in it.
    """
    image: np.ndarray
    rotation: list[list[float]]
    pixels_per_angstrom: float
    origin: list[float]
    atoms: list[dict]
    letters: list[dict]
    path: str | None = None
    palette: dict[str, str] = field(default_factory=dict)
    polyhedron_palette: dict[str, str] = field(default_factory=dict)
    report: FigureReport | None = None
    candidates: list[dict] = field(default_factory=list)
    recipe: dict = field(default_factory=dict)
    #: A copy of the first argument, taken at the call, which the notebook's
    #: dark copy is drawn from (WP-1970).  A copy, so a structure edited after
    #: the call cannot make the two pictures differ.
    _drawn_from: object = field(default=None, repr=False, compare=False)

    def __array__(self, dtype=None, copy=None):
        image = self.image if dtype is None else self.image.astype(dtype, copy=False)
        # numpy 2 trusts copy=True to have copied, so np.array(figure) must
        # not hand out the figure's own buffer
        return image.copy() if copy else image

    def __repr__(self) -> str:
        """Size, atom count and path, not the pixels: a notebook stores this
        beside the picture (WP-1544)."""
        h, w = self.image.shape[:2]
        return (f"StructureFigure({w}×{h} px, {len(self.atoms)} atoms drawn, "
                f"path={self.path!r})")

    def _repr_png_(self) -> tuple[bytes, dict]:
        """The picture, so a notebook cell holding a figure shows it (WP-1544).

        Drawn at half its pixel width, as a fit figure is, and never wider than
        one: the default picture takes the 760 CSS px of a figure's 7.6 in
        page.  What a cell stores is twice the width it shows, sharp on a HiDPI
        screen.  The width alone is given, so a narrow output column scales it
        whole (WP-1957).

        An opaque picture is palette-quantised as a fit figure is
        (:data:`NOTEBOOK_COLOURS`): the FAP view down c is 185 kB in
        full colour and 74 kB at 256 colours, with no banding on the shaded
        balls that 64 colours shows.  A transparent one stays in full colour,
        since a palette would cut its antialiased edge.  ``path=`` writes
        full colour either way.  Without pillow (an install made with
        ``--no-deps``) the picture is shown in full colour too, as this
        module's own encoder needs nothing."""
        shown = min(self.image.shape[1] // 2, round(100 * WIDTH))
        width = {"width": shown}
        if self.image[..., 3].min() < 255:
            return _png_bytes(self.image, None), width
        import io

        try:
            from PIL import Image
        except ImportError:
            return _png_bytes(self.image, None), width

        picture = Image.fromarray(self.image[..., :3])
        if picture.width > 2 * shown + 1:
            picture = picture.resize(
                (2 * shown, round(picture.height * 2 * shown / picture.width)),
                Image.Resampling.LANCZOS)
        palette = picture.quantize(
            colors=NOTEBOOK_COLOURS, method=Image.Quantize.MEDIANCUT,
            dither=Image.Dither.NONE)
        out = io.BytesIO()
        palette.save(out, format="PNG", optimize=True)
        return out.getvalue(), width

    def _repr_mimebundle_(self, include=None, exclude=None):
        """The picture, and on the default white ground a dark copy beside it
        as HTML, of which the frontend's theme shows one (WP-1970).

        The copy is drawn again from :attr:`recipe` on the dark page's
        ground, which picks the dark cell and letters.  A raster cannot be
        recoloured, as a fit figure is, because its antialiased edges blend
        each ink into the ground.  A figure on any other ground is the
        caller's choice, and shows alone."""
        from .._notebook import no_dark_copy, pair_html, wants_html

        png, meta = self._repr_png_()
        data, metadata = {"image/png": png}, {"image/png": meta}
        if (self._drawn_from is None or not wants_html(include, exclude)
                or self.recipe["style"] != "light"
                or _ground(self.recipe["background"], "light") != _colour("white")):
            return data, metadata
        try:
            dark = render_structure(self._drawn_from, **{
                **self.recipe, "style": "dark", "background": "auto"})
        except Exception as exc:  # noqa: BLE001 - the light figure still shows
            no_dark_copy(exc)
            return data, metadata
        data["text/html"] = pair_html(png, dark._repr_png_()[0], meta["width"])
        return data, metadata

    def to_px(self, points) -> np.ndarray:
        """Where Cartesian points land in ``image``, in pixels.

        ``points`` is in the structure's Cartesian Å, shape ``(3,)`` or
        ``(N, 3)``, the frame of ``build``'s ``pos`` and ``lattice``.  The
        answer is ``(x, y)`` from the top-left corner, x right and y down,
        shape ``(2,)`` or ``(N, 2)``: the map that placed ``atoms``.  Depth
        is dropped, since the projection is parallel.  A direction is
        ``to_px(v) - to_px([0, 0, 0])``, for an axis triad drawn beside the
        figure.
        """
        p = np.asarray(points, dtype=np.float64)
        if p.ndim not in (1, 2) or p.shape[-1] != 3:
            raise ValueError(f"points of shape {p.shape}: give (3,) or (N, 3), in Å")
        r = np.asarray(self.rotation, dtype=np.float64)
        x = (p @ r[0] - self.origin[0]) * self.pixels_per_angstrom
        y = (self.origin[1] - p @ r[1]) * self.pixels_per_angstrom
        return np.stack([x, y], axis=-1)


def _colour(value) -> tuple[float, float, float] | None:
    if value is None:
        return None
    if isinstance(value, str):
        hex_ = cut.NAMED_COLOURS.get(value.lower(), value)
        if not sc._HEX.match(hex_):
            raise ValueError(f"background {value!r}: give 'auto', 'white', 'black', "
                             "'#rrggbb', three channels in 0..1, or None")
        return tuple(sc.rgb(hex_))
    rgb = tuple(float(v) for v in value)
    if len(rgb) != 3 or not all(0.0 <= v <= 1.0 for v in rgb):
        raise ValueError(f"background {value!r}: three channels, each in 0..1")
    return rgb


def _ground(background, style: str) -> tuple[float, float, float] | None:
    """``background=`` as a colour, ``"auto"`` being ``style``'s own ground."""
    auto = isinstance(background, str) and background == "auto"
    return _colour(GROUNDS[style] if auto else background)


def _species(geometry: Mapping, names) -> list[str]:
    """The species ``hidden=`` names: a species as the legend spells it
    (``"Na1+"``), or an element, which takes all of its species.  A name the
    phase does not have is refused, since hiding nothing looks like success."""
    if isinstance(names, str):
        names = [names]
    sites = geometry["sites"]
    out: list[str] = []
    for name in names:
        match = [s["species"] for s in sites if name in (s["species"], s["element"])]
        if not match:
            have = sorted({s["species"] for s in sites})
            route = ""
            if any(s["label"] == name for s in sites):
                route = (f"; {name!r} is a site label, and one site is left out by a "
                         f"mask: keep(g, ~select(g, label={name!r}))")
            raise ValueError(f"hidden {name!r}: this phase has no such species or "
                             f"element; its species are {have}{route}")
        out += [m for m in match if m not in out]
    return out


def _site_colours(geometry: Mapping) -> Mapping:
    """The geometry with every site colour as ``#rrggbb``, refused otherwise.

    ``scene.rgb`` draws anything else mid-grey, which is the GUI's rule and
    stays.  Here an edited dict is being drawn, and a colour that changes
    nothing on the screen looks like success, as ``hidden=`` has it.
    """
    colours = []
    for k, site in enumerate(geometry["sites"]):
        try:
            colours.append(cut.site_colour(site["color"]))
        except ValueError as e:
            raise ValueError(f"sites[{k}] ({site['label']}): {e}") from None
    if colours == [s["color"] for s in geometry["sites"]]:
        return geometry
    return {**geometry, "sites": [{**s, "color": c}
                                  for s, c in zip(geometry["sites"], colours)]}


def _named(pairs) -> dict[str, str]:
    """``(name, colour)`` pairs as a legend: a name met again in another
    colour is kept as ``"<name> (recoloured)"``, then ``(recoloured 2)``."""
    out: dict[str, str] = {}
    for base, colour in pairs:
        name, n = base, 1
        while name in out and out[name] != colour:
            n += 1
            name = f"{base} (recoloured)" if n == 2 else f"{base} (recoloured {n - 1})"
        out.setdefault(name, colour)
    return out


def _on_dark_ground(geometry: Mapping) -> Mapping:
    """The geometry in its dark-ground colours
    (``structure3d.dark_ground_colours``), asked of the dict as handed in, so
    a colour edited after ``build`` is judged as it now stands."""
    from ...gui import structure3d as s3

    swap = s3.dark_ground_colours(geometry["sites"])
    if not swap:
        return geometry
    return {**geometry, "sites": [{**s, "color": swap[k]} if k in swap else s
                                  for k, s in enumerate(geometry["sites"])]}


def _palette(geometry: Mapping, scene: dict) -> dict[str, str]:
    drawn = {geometry["atoms"][a["index"]]["site"] for a in scene["atoms"]}
    sites = geometry["sites"]
    return _named((sites[k]["label"], sites[k]["color"]) for k in sorted(drawn))


def _polyhedron_palette(geometry: Mapping, scene: dict) -> dict[str, str]:
    """Each polyhedron formula drawn and its centre's colour, ordered by the
    centre's site as :func:`_palette` is.  Read off the faces the scene drew,
    so a polyhedron switched off, hidden or cut is not in it."""
    polys, sites = geometry["polyhedra"], geometry["sites"]
    drawn = sorted({f["index"] for f in scene["faces"] if f["kind"] == "polyhedron"},
                   key=lambda i: (polys[i]["site"], i))
    return _named((sc.polyhedron_formula(geometry, polys[i]), sites[polys[i]["site"]]["color"])
                  for i in drawn)


def _formulas(geometry: Mapping, polyhedra: Mapping) -> dict:
    """``polyhedra=`` as a formula switch, refused when it names a formula the
    phase has no polyhedron for: switching nothing looks like success, as
    ``hidden=`` has it, and ``"AlF6"`` for ``"AlF₆"`` is the easy slip."""
    have = {sc.polyhedron_formula(geometry, p) for p in geometry["polyhedra"]}
    unknown = sorted(set(polyhedra) - have)
    if unknown:
        raise ValueError(f"polyhedra {unknown}: this phase has no such polyhedron; "
                         f"its formulas are {sorted(have)}")
    return dict(polyhedra)


def _label_reach(scene: dict, geometry: Mapping, R: np.ndarray):
    """Points the frame must hold for the atom labels, in Å, and how far past
    them a label reaches, in CSS px, whichever of :data:`LABEL_ANCHORS` it
    takes (:func:`_labels`).

    Every anchor's near side lies within ``LABEL_OFFSET·√2`` projected radii
    of the atom's centre along x and along y, so the four points that far out
    bound them.  Past those a label runs on by at most its width, or by its
    whole height when it sits above or below.
    """
    points, reach = [], 0.0
    full = 2.0 * glyphs.HALF_BOX_UNITS * LETTER_EM_CSS / glyphs.EM_UNITS
    for a in scene["atoms"]:
        record = geometry["atoms"][a["index"]]
        if record["boundary"]:
            continue
        m = R @ np.asarray(a["shape"], dtype=np.float64).reshape(3, 3)
        r = max(float(np.linalg.norm(m[0])), float(np.linalg.norm(m[1])))
        out = LABEL_OFFSET * np.sqrt(2.0) * r
        c = R @ np.asarray(a["pos"], dtype=np.float64)
        points += [R.T @ (c + step) for step in ([out, 0.0, 0.0], [-out, 0.0, 0.0],
                                                 [0.0, out, 0.0], [0.0, -out, 0.0])]
        text = geometry["sites"][record["site"]]["label"]
        reach = max(reach, glyphs.width(text, LETTER_EM_CSS), full)
    return points, reach


def _extent(scene: dict, R: np.ndarray, with_labels: bool, extra=()):
    """The drawn content's box in view coordinates, Å: (x0, x1, y0, y1).
    ``extra`` is further points, in the structure's Å, the box must hold."""
    xs, ys = [], []
    for a in scene["atoms"]:
        c = R @ np.asarray(a["pos"], dtype=np.float64)
        m = R @ np.asarray(a["shape"], dtype=np.float64).reshape(3, 3)
        hx, hy = float(np.linalg.norm(m[0])), float(np.linalg.norm(m[1]))
        xs += [c[0] - hx, c[0] + hx]
        ys += [c[1] - hy, c[1] + hy]
    for h in scene["halves"]:
        for p in (h["from"], h["to"]):
            c = R @ np.asarray(p, dtype=np.float64)
            xs += [c[0] - h["radius"], c[0] + h["radius"]]
            ys += [c[1] - h["radius"], c[1] + h["radius"]]
    points = [p for line in scene["lines"] for p in (line["a"], line["b"])]
    points += [f["triangles"][k:k + 3] for f in scene["faces"]
               for k in range(0, len(f["triangles"]), 3)]
    if with_labels:
        points += [label["pos"] for label in scene["labels"]]
    points += list(extra)
    for p in points:
        c = R @ np.asarray(p, dtype=np.float64)
        xs.append(c[0])
        ys.append(c[1])
    if not xs:
        return -1.0, 1.0, -1.0, 1.0
    return min(xs), max(xs), min(ys), max(ys)


def _fit(extent, size, margin_css: float, pad: float = FIT_PAD) -> raster.Frame:
    """Scale and place the content box in the frame (D12, D13).

    ``size`` is the long side, the other following the content, or
    ``(width, height)`` with the content fitted inside.  ``margin_css`` is
    what pixel-sized things (a line's half-width, a letter) add beyond the
    box, in CSS px.  ``pad`` is the share of each side left empty.
    """
    x0, x1, y0, y1 = extent
    bw, bh = max(x1 - x0, 1e-6), max(y1 - y0, 1e-6)
    keep = 1.0 - 2.0 * pad
    if isinstance(size, (tuple, list)):
        if len(size) != 2:
            raise ValueError(f"size {size!r}: the long side, or (width, height)")
        width, height = (int(v) for v in size)
        if width < 1 or height < 1:
            raise ValueError(f"size {size!r}: both sides at least one pixel")
        scale = max(width, height) / CANVAS_CSS_PX
        m = margin_css * scale
        ppa = min((width * keep - 2 * m) / bw, (height * keep - 2 * m) / bh)
    else:
        long = int(size)
        if long < 16:
            raise ValueError(f"size {size!r}: at least 16 pixels")
        scale = long / CANVAS_CSS_PX
        m = margin_css * scale
        ppa = (long * keep - 2 * m) / max(bw, bh)
        other = max(1, round((min(bw, bh) * ppa + 2 * m) / keep))
        width, height = (long, other) if bw >= bh else (other, long)
    if not ppa > 0:
        raise ValueError(f"size {size!r} at pad {pad!r} leaves no room for the structure")
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return raster.Frame(width=width, height=height, x0=cx - width / (2 * ppa),
                        y0=cy + height / (2 * ppa), ppa=ppa, px_scale=scale)


def _titled(fit, size, title: str) -> tuple[raster.Frame, list[tuple], int, float]:
    """``fit(size)`` with room for ``title`` above the picture, inside ``size``.

    Returns the frame of the whole image, the title's lines as ``(text, x,
    y)`` centred on image pixels, the height of their strip and their em.  The
    picture is fitted under the strip, so the image keeps the size asked for."""
    frame = fit(size)
    w, h = frame.width, frame.height
    long = max(w, h)

    def laid(w):
        # a word wider than the image makes the type smaller: words are not cut
        em, room = TITLE_EM_CSS * long / CANVAS_CSS_PX, 0.94 * w
        em *= min(1.0, room / max([glyphs.width(word, em) for word in title.split()] + [room]))
        lines = glyphs.wrapped(title, em, room)
        return em, lines, math.ceil((len(lines) * TITLE_LINE + 2.0 * TITLE_AIR) * em)

    em, lines, strip = laid(w)
    under = h
    if isinstance(size, (tuple, list)):
        under = h - strip
    else:
        for _ in range(4):      # a narrower picture may break the title again
            if under + strip <= long:
                break
            under = long - strip
            w = max(1, round(frame.width * under / h))
            em, lines, strip = laid(w)
    if under != h:
        try:
            frame = fit((w, under))
        except ValueError as e:
            raise ValueError(
                f"size {size!r} has no room for a structure under its title") from e
    at = [(text, w / 2, (TITLE_AIR + (k + 0.5) * TITLE_LINE) * em)
          for k, text in enumerate(lines)]
    return (replace(frame, height=frame.height + strip, y0=frame.y0 + strip / frame.ppa),
            at, strip, em)


def gui_frame(scene: dict, R, width: int, height: int, css_width: float) -> raster.Frame:
    """The GUI's framing for one canvas: ``pixelsPerAngstrom`` at zoom 1, no
    pan, centred on the scene's centre.  The browser parity row draws with it,
    because the fitted frame is tighter and would otherwise be what it
    measured."""
    R = np.asarray(R, dtype=np.float64)
    ppa = min(width, height) / (2 * scene["radius"])
    c = R @ np.asarray(scene["center"], dtype=np.float64)
    return raster.Frame(width=width, height=height, x0=c[0] - width / (2 * ppa),
                        y0=c[1] + height / (2 * ppa), ppa=ppa, px_scale=width / css_width)


def _drawn_shapes(scene: dict, arrays: dict, R, frame: raster.Frame) -> dict:
    """The atoms and bond halves as drawn, projected to image pixels: what a
    label is kept clear of and counted against.

    An atom is the ellipse its ellipsoid projects to.  With ``A`` the first
    two rows of its axes in the view, in pixels, ``S = AAᵀ`` and the ellipse
    is zᵀS⁻¹z ≤ 1 about its centre.  A ball's is a disc.  A bond half is the
    segment it projects to, widened by its stick radius on every side.
    ``arrays`` is :func:`.raster.scene_arrays` of ``scene``, which leaves out
    an atom with no inverse, as the drawing does.
    """
    R = np.asarray(R, dtype=np.float64)
    c = arrays["pos"] @ R.T
    m = np.einsum("ij,njk->nik", R[:2], arrays["shape"]) * frame.ppa
    s = m @ m.transpose(0, 2, 1)
    a = arrays["from"] @ R.T
    b = arrays["to"] @ R.T

    def u(x):
        return (x - frame.x0) * frame.ppa

    def v(y):
        return (frame.y0 - y) * frame.ppa

    sxx, syy = s[:, 0, 0], s[:, 1, 1]
    px, py, qx, qy = u(a[:, 0]), v(a[:, 1]), u(b[:, 0]), v(b[:, 1])
    r = arrays["radius"] * frame.ppa
    return {"index": arrays["index"], "cx": u(c[:, 0]), "cy": v(c[:, 1]),
            # image y runs down, which turns the sign of the cross term
            "sxx": sxx, "syy": syy, "sxy": -s[:, 0, 1],
            "hx": np.sqrt(sxx), "hy": np.sqrt(syy),
            "px": px, "py": py, "qx": qx, "qy": qy, "r": r,
            "lx": np.minimum(px, qx) - r, "ux": np.maximum(px, qx) + r,
            "ly": np.minimum(py, qy) - r, "uy": np.maximum(py, qy) + r,
            "bond": np.array([h["bond"] for h in scene["halves"]], dtype=np.int64)}


def _on_atoms(box: np.ndarray, sh: dict, k: np.ndarray) -> np.ndarray:
    """Which of atoms ``k`` each box ``(x0, x1, y0, y1)`` meets, as a
    boxes × atoms mask.

    About the atom's centre the ellipse is zᵀ adj(S) z ≤ det S.  The form is
    convex, so over a box not holding the centre its least value lies on an
    edge, where it is a parabola whose minimum is clamped to the edge's span.
    """
    x0 = box[:, None, 0] - sh["cx"][k]
    x1 = box[:, None, 1] - sh["cx"][k]
    y0 = box[:, None, 2] - sh["cy"][k]
    y1 = box[:, None, 3] - sh["cy"][k]
    sxx, syy, sxy = sh["sxx"][k], sh["syy"][k], sh["sxy"][k]
    det = sxx * syy - sxy * sxy
    sy = np.divide(sxy, sxx, out=np.zeros_like(sxx), where=sxx > 0)
    sx = np.divide(sxy, syy, out=np.zeros_like(syy), where=syy > 0)

    def form(x, y):
        return syy * x * x - 2.0 * sxy * x * y + sxx * y * y

    # the two upright edges, then the two level ones
    xs, ys = np.stack([x0, x1]), np.stack([y0, y1])
    least = np.minimum(form(xs, np.clip(sy * xs, y0, y1)).min(axis=0),
                       form(np.clip(sx * ys, x0, x1), ys).min(axis=0))
    inside = (x0 < 0.0) & (0.0 < x1) & (y0 < 0.0) & (0.0 < y1)
    return (inside | (least < det)) & (det > 0.0)


def _on_halves(box: np.ndarray, sh: dict, k: np.ndarray) -> np.ndarray:
    """Which of bond halves ``k`` each box meets, as a boxes × halves mask.

    A widened segment meets a box when the segment crosses it, or passes
    within its stick radius of it.  The segment crosses the box when no axis
    separates them, of the three that could: x, y and the segment's normal.
    Apart, two convex shapes are nearest at a corner of one, so the distance
    is the least of the segment's ends to the box and the box's corners to
    the segment.
    """
    x0, x1 = box[:, None, 0], box[:, None, 1]
    y0, y1 = box[:, None, 2], box[:, None, 3]
    px, py, qx, qy = sh["px"][k], sh["py"][k], sh["qx"][k], sh["qy"][k]
    dx, dy = qx - px, qy - py
    crossing = ((np.minimum(px, qx) <= x1) & (x0 <= np.maximum(px, qx))
                & (np.minimum(py, qy) <= y1) & (y0 <= np.maximum(py, qy))
                & (np.abs(dx * ((y0 + y1) / 2 - py) - dy * ((x0 + x1) / 2 - px))
                   <= (np.abs(dy) * (x1 - x0) + np.abs(dx) * (y1 - y0)) / 2))
    ex, ey = np.stack([px, qx])[:, None], np.stack([py, qy])[:, None]
    gx = np.maximum(np.maximum(x0 - ex, ex - x1), 0.0)
    gy = np.maximum(np.maximum(y0 - ey, ey - y1), 0.0)
    near = (gx * gx + gy * gy).min(axis=0)
    cx, cy = np.stack([x0, x0, x1, x1]), np.stack([y0, y1, y0, y1])
    length2 = dx * dx + dy * dy
    along = (cx - px) * dx + (cy - py) * dy
    t = np.clip(np.divide(along, length2, out=np.zeros_like(along), where=length2 > 0.0),
                0.0, 1.0)
    fx, fy = px + t * dx - cx, py + t * dy - cy
    near = np.minimum(near, (fx * fx + fy * fy).min(axis=0))
    r = sh["r"][k]
    return crossing | (near < r * r)


def _hits(box: np.ndarray, own: int, sh: dict) -> tuple[np.ndarray, np.ndarray]:
    """For each label box ``(x0, x1, y0, y1)``, how many drawn atoms other
    than atom ``own`` it meets, and how many bonds.  A bond counts once
    however many of its halves the box meets.  Only the shapes whose bounding
    boxes meet the boxes' union are tested, so a label costs what is near it.
    """
    lo_x, hi_x = box[:, 0].min(), box[:, 1].max()
    lo_y, hi_y = box[:, 2].min(), box[:, 3].max()
    a = np.flatnonzero((sh["cx"] - sh["hx"] < hi_x) & (lo_x < sh["cx"] + sh["hx"])
                       & (sh["cy"] - sh["hy"] < hi_y) & (lo_y < sh["cy"] + sh["hy"])
                       & (sh["index"] != own))
    h = np.flatnonzero((sh["lx"] < hi_x) & (lo_x < sh["ux"])
                       & (sh["ly"] < hi_y) & (lo_y < sh["uy"]))
    atoms = _on_atoms(box, sh, a).sum(axis=1) if len(a) else np.zeros(len(box), np.int64)
    if not len(h):
        return atoms, np.zeros(len(box), np.int64)
    # a bond's halves are drawn one after the other, so its halves are a run
    bond = sh["bond"][h]
    runs = np.flatnonzero(np.r_[True, bond[1:] != bond[:-1]])
    bonds = np.logical_or.reduceat(_on_halves(box, sh, h), runs, axis=1).sum(axis=1)
    return atoms, bonds


def _labels(scene: dict, geometry: Mapping, R, frame: raster.Frame, arrays: dict, *,
            axis_labels: bool, atom_labels: bool) -> list[tuple]:
    """Every string drawn, as ``(text, x, y, is_axis, half_height, atoms,
    bonds)`` centred on image pixel ``(x, y)``, ``half_height`` in pixels.

    a, b and c sit at their anchors.  Each site label is tried at the places
    :data:`LABEL_ANCHORS` names, in order, and takes the first whose box meets
    no drawn atom but its own, no bond and no string already placed.  Where
    every place meets something it takes the one meeting fewest, the earlier
    on a tie, so the same scene gives the same picture.  ``atoms`` and
    ``bonds`` are how many of each the string's box meets where it was put,
    by :func:`_hits`, which is the test the placement made.  ``arrays`` is
    :func:`.raster.scene_arrays` of ``scene``.
    """
    R = np.asarray(R, dtype=np.float64)
    em = LETTER_EM_CSS * frame.px_scale
    half = glyphs.HALF_BOX_UNITS * em / glyphs.EM_UNITS
    if not (axis_labels or atom_labels):
        return []
    sh = _drawn_shapes(scene, arrays, R, frame)

    def at(p):
        c = R @ np.asarray(p, dtype=np.float64)
        return (c[0] - frame.x0) * frame.ppa, (frame.y0 - c[1]) * frame.ppa

    out = []
    placed = np.empty((len(scene["labels"]) + len(scene["atoms"]), 4))
    if axis_labels:
        for label in scene["labels"]:
            x, y = at(label["pos"])
            w = glyphs.width(label["text"], em)
            placed[len(out)] = (x - w / 2, x + w / 2, y - half, y + half)
            atoms, bonds = _hits(placed[len(out):len(out) + 1], -1, sh)
            out.append((label["text"], x, y, True, half, int(atoms[0]), int(bonds[0])))
    if not atom_labels:
        return out
    signs = np.asarray(LABEL_ANCHORS, dtype=np.float64)
    diagonal = (signs[:, 0] != 0.0) & (signs[:, 1] != 0.0)
    level = signs[:, 1] == 0.0
    for a in scene["atoms"]:
        if geometry["atoms"][a["index"]]["boundary"]:
            continue
        text = geometry["sites"][geometry["atoms"][a["index"]]["site"]]["label"]
        m = R @ np.asarray(a["shape"], dtype=np.float64).reshape(3, 3)
        r = max(float(np.linalg.norm(m[0])), float(np.linalg.norm(m[1]))) * frame.ppa
        x, y = at(a["pos"])
        w = glyphs.width(text, em)
        # the middle of the label's near side sits d right or left of the
        # centre and d above or below it on a diagonal, and d·√2 out on an axis
        d = LABEL_OFFSET * r
        far = d * np.sqrt(2.0)
        xs = x + signs[:, 0] * (np.where(diagonal, d, far) + w / 2)
        ys = y - signs[:, 1] * np.where(diagonal, d, np.where(level, 0.0, far + half))
        boxes = np.stack([xs - w / 2, xs + w / 2, ys - half, ys + half], axis=1)
        atoms, bonds = _hits(boxes, a["index"], sh)
        q = placed[:len(out)]
        letters = ((boxes[:, None, 0] < q[None, :, 1]) & (q[None, :, 0] < boxes[:, None, 1])
                   & (boxes[:, None, 2] < q[None, :, 3])
                   & (q[None, :, 2] < boxes[:, None, 3])).sum(axis=1)
        k = int(np.argmin(atoms + bonds + letters))
        placed[len(out)] = boxes[k]
        out.append((text, float(xs[k]), float(ys[k]), False, half, int(atoms[k]), int(bonds[k])))
    return out


def text_strokes(labels: list[tuple], frame: raster.Frame, *, accent: str, ink: str):
    """The letters :func:`_labels` placed, as strokes, and where each a, b
    and c landed."""
    em = LETTER_EM_CSS * frame.px_scale
    strokes, letters = [], []
    for text, x, y, is_axis, *_ in labels:
        strokes += glyphs.strokes(text, x, y, em, sc.rgb(accent if is_axis else ink))
        if is_axis:
            letters.append({"text": text, "x": x, "y": y})
    return strokes, letters


def _label_overlaps(labels, frame: raster.Frame) -> int:
    """Pairs of drawn strings whose boxes intersect, the box being the string's
    advance wide and the font's box tall."""
    em = LETTER_EM_CSS * frame.px_scale
    box = np.array([[x - glyphs.width(t, em) / 2, x + glyphs.width(t, em) / 2, y - h, y + h]
                    for t, x, y, _, h, *_ in labels], dtype=np.float64).reshape(-1, 4)
    n, total = len(box), 0
    for start in range(0, n, 512):
        c = box[start:start + 512]
        hit = ((c[:, None, 0] < box[None, :, 1]) & (box[None, :, 0] < c[:, None, 1])
               & (c[:, None, 2] < box[None, :, 3]) & (box[None, :, 2] < c[:, None, 3]))
        later = np.arange(start, start + len(c))[:, None] < np.arange(n)[None, :]
        total += int((hit & later).sum())
    return total


def _dangling(geometry: Mapping, scene: dict) -> int:
    """Bond halves drawn toward an atom that is not: the half ends in mid-air.

    A half left by ``hidden=`` counts too.  The legend's switch takes a
    species' own halves and leaves its neighbours' pointing at it, and round B
    printed this count as 0 on a calcite covered in O stubs, which is what an
    agent reading the report rather than the picture was told (WP-1529).

    So does a bond whose far end is not in the geometry at all, as ``build``'s
    atom cap leaves it: HKUST-1's cell trimmed to 400 atoms drew 96 such
    sticks while this count read 0, because every atom it held was drawn
    (#665).
    """
    if not scene["halves"]:
        return 0
    drawn = {a["index"] for a in scene["atoms"]}
    atoms, bonds = geometry["atoms"], geometry["bonds"]
    far = cut._far(geometry, missing=-1)
    if len(drawn) == len(atoms) and (far >= 0).all():
        return 0
    count = 0
    for h in scene["halves"]:
        bond = bonds[h["bond"]]
        end = int(far[h["bond"]]) if list(bond["a"]) == h["from"] else bond["i"]
        count += end not in drawn
    return count


def _plain(value):
    """``value`` with tuples and arrays as lists and numpy scalars as numbers,
    which is what JSON keeps of them."""
    if isinstance(value, np.ndarray):
        value = value.tolist()
    elif isinstance(value, np.generic):
        return value.item()
    return [_plain(v) for v in value] if isinstance(value, (tuple, list)) else value


def _empty(image: np.ndarray, bg) -> float:
    """The share of pixels nothing was drawn on: transparent, or the
    background colour exactly."""
    # one 32-bit compare a pixel: the four bytes read as a little-endian word,
    # alpha the top one
    word = np.ascontiguousarray(image).view("<u4")[..., 0]
    if bg is None:
        return float(((word >> 24) == 0).mean())
    r, g, b = (int(v) for v in np.floor(np.asarray(bg) * 255.0 + 0.5))
    return float((word == (r | g << 8 | b << 16 | 255 << 24)).mean())


def _png(path: Path, image: np.ndarray, dpi: float | None) -> None:
    """RGBA, 8 bits, straight alpha as the PNG standard has it, with an
    ``sRGB`` chunk and, when ``dpi`` is given, a ``pHYs`` chunk (D7, D13)."""
    path.write_bytes(_png_bytes(image, dpi))


def _png_bytes(image: np.ndarray, dpi: float | None) -> bytes:
    """The PNG :func:`_png` writes, as bytes."""
    height, width, _ = image.shape

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + image[y].tobytes() for y in range(height))
    parts = [b"\x89PNG\r\n\x1a\n",
             chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)),
             chunk(b"sRGB", b"\x00")]
    if dpi is not None:
        per_metre = round(float(dpi) / 0.0254)
        parts.append(chunk(b"pHYs", struct.pack(">IIB", per_metre, per_metre, 1)))
    parts += [chunk(b"IDAT", zlib.compress(raw, 6)), chunk(b"IEND", b"")]
    return b"".join(parts)


def render_structure(structure, phase: int = 0, *, mode: str = "ball", view="opening",
                     up=None, turn: str | None = None, size=DEFAULT_SIZE,
                     supersample: int = DEFAULT_SUPERSAMPLE, probability: float | None = None,
                     bond_tolerance: float | None = None, max_atoms: int | None = None,
                     exaggeration: float = 1.0, stick: float = 1.0,
                     hidden=(), boundary: bool = True, cell: bool = True, polyhedra=None,
                     axis_labels: bool = True, atom_labels: bool = False,
                     outline: bool = False, depth_cue: bool = False,
                     ambient_occlusion: bool = False,
                     planar_rings=False, faces=(), background="auto", pad: float = FIT_PAD,
                     path=None, style: str = "light", title: str | None = None,
                     dpi: float | None = DPI, annotate: bool = True) -> StructureFigure:
    """Draw one phase of a structure as the GUI's structure viewer draws it.

    Parameters
    ----------
    structure
        The :class:`Structure` to draw, or the dict ``rietx.gui.structure3d.build``
        returns, which :func:`rietx.viz.keep` and :func:`rietx.viz.recolour` edit.
    phase
        Which phase to draw, counted from 0. A dict already holds one phase, so there it
        does nothing.
    mode
        ``"ball"`` draws a sphere for each atom. ``"ellipsoid"`` draws the displacement
        ellipsoid, and a sphere for an atom that has only an isotropic Biso.
    view
        The direction that points at you: ``"a"``, ``"b"``, ``"c"``, ``[u, v, w]``, the
        plane normal ``{"hkl": (h, k, l)}`` or a 3×3 rotation. ``"opening"`` looks down
        the body diagonal. ``"auto"`` picks the low-index direction that hides the
        fewest atoms.
    up
        The direction kept upright, in the forms of ``view``. ``None`` is c, or b when
        you look down c. A rotation as ``view`` refuses it.
    turn
        A further rotation about the screen's own axes, as ASE writes it:
        ``"30y,-15x"``, applied in that order. ``None`` turns nothing.
    size
        The long side in pixels, or ``(width, height)``. Lines and letters grow with it.
    supersample
        How many samples each side of a pixel takes, 1 to 4. More draws smoother edges
        and takes longer.
    probability
        The share of the atom's displacement each ellipsoid encloses, between 0 and 1.
        ``None`` is 0.5. Refused with a dict.
    bond_tolerance
        Two atoms are bonded when they are closer than this multiple of the sum of their
        radii. ``None`` is 1.15. Refused with a dict.
    max_atoms
        The most atoms the cell may hold, the copies on its faces included. A larger
        cell raises and names its count. ``None`` is 400. Refused with a dict.
    exaggeration
        A scale on the size of the ellipsoids, on top of ``probability``. It is not a
        probability, so state it beside the figure.
    stick
        A multiple of the bond sticks' radius. Above 1 a stick may show through a small
        ellipsoid.
    hidden
        A species or element to leave out, or a list of them. Half of each bond to a
        hidden atom stays; :func:`rietx.viz.keep` removes whole bonds.
    boundary
        ``False`` leaves out the atoms drawn outside the cell to complete its bonds and
        polyhedra.
    cell
        ``False`` leaves out the cell's frame and its a, b and c, and the view is fitted
        to the atoms alone.
    polyhedra
        ``True`` or ``False`` for all of them, or a switch for each formula, ``{"AlF₆":
        False}``. ``None`` draws them with balls and not with ellipsoids.
    axis_labels
        ``False`` leaves out the a, b and c on the cell's edges.
    atom_labels
        ``True`` writes each site's label beside its atom.
    outline
        ``True`` inks the silhouettes.
    depth_cue
        ``True`` fades each surface toward the background with its depth. It needs an
        opaque ``background``.
    ambient_occlusion
        ``True`` darkens each atom and stick by the share of ambient light that
        cannot reach it, each direction weighed by its cosine with the surface
        normal, read from 64 depth maps of the scene's atoms and sticks
        (WP-1538): the ambient term scales by the unoccluded share and the key
        light keeps its own. Nothing limits how far away a neighbour may be, so
        the more is drawn the darker its middle: in a block of cells an atom
        inside can come out as dark as the dimmed images outside the cell. The
        cell frame and the translucent faces neither cast nor receive it. The
        GUI viewer's ``Drawing…`` choices have the same toggle. It draws on the
        numpy path, tens of times slower than the plain picture, and an ``.svg``
        or a scene file refuses it.
    planar_rings
        ``True`` fills each flat ring of five or six bonded atoms in grey, and a
        ``"#rrggbb"`` in that colour. Flat within 0.1 Å is the only test, so a filled
        ring need not be aromatic.
    faces
        Sets of atoms to fill with a face: a list of masks from :func:`rietx.viz.select`
        and the calls beside it, or of ``(mask, "#rrggbb")`` pairs.
    background
        ``"white"``, ``"black"``, ``"#rrggbb"``, three channels from 0 to 1, or ``None``
        for transparent. ``"auto"`` is the ground of ``style``.
    pad
        The share of the frame left empty on each side, from 0 to below 0.5. 0 crops the
        picture to what is drawn.
    path
        A file to write. Its suffix picks the format: ``.png``, ``.svg``, or a scene for
        a ray tracer, ``.pov`` or ``.glb``. A scene refuses the options that style the
        picture. ``None`` writes none.
    style
        ``"light"`` or ``"dark"``: the colours, and the ground where
        ``background`` is not given.  A dark ``background`` alone takes the dark
        colours too.
    title
        Your words above the structure, inside ``size``.  They are drawn in the
        letters' strokes, which hold ASCII, °, Å, and digits, + and − as
        subscripts and superscripts; another character raises.
    dpi
        The printed resolution stored in a ``.png``, or the printed size of a ``.svg``.
        It changes no pixel. ``None`` stores none.
    annotate
        ``True`` and ``False`` draw the same picture, which carries no text about
        a result. The figure functions share the keyword ([figures](figures.md)).
        ``axis_labels`` and ``atom_labels`` switch the letters.

    Notes
    -----
    ``structure`` is a :class:`~rietx.Structure`, or the dict
    ``rietx.gui.structure3d.build`` returns, edited as you like (a colour, a
    radius, a hidden site): the renderer draws what the dict says (D10).

    From a structure the cell is drawn whole or not at all.  ``max_atoms``
    (default ``rietx.gui.structure3d.MAX_ATOMS``, 400) bounds the cell's own
    atoms with their copies on its faces, and a cell past it raises naming its
    count, as ``build(extent=...)`` raises on a block.  The bonded neighbours
    and polyhedron vertices drawn outside the cell are not counted against it.
    A dict says what was built, so ``probability``, ``bond_tolerance`` and
    ``max_atoms`` are refused with one; the report's ``cut`` counts what its
    atom cap left out.

    ``mode`` is ``"ball"`` or ``"ellipsoid"``; ``probability`` the ellipsoids'
    level (default 50 %) and ``exaggeration`` a drawing scale on top of it,
    which is not a probability.  A site with no U_ij is a sphere in this mode,
    and ``report.warnings`` counts them.  ``stick`` multiplies the mode's stick radius.
    That radius is 0.08 Å in ball mode.  In ellipsoid mode it is half the
    smallest drawn semi-axis, from 0.02 Å to 0.08 Å, and the 0.02 Å floor does
    not scale.  At ``stick ≤ 1`` every ball stays wider than its stick.  Every
    stick's rim also stays inside the ellipsoid it ends in, because a rim no
    wider than half the smallest semi-axis lies inside the inscribed sphere.
    A larger ``stick`` may poke through.  ``bond_tolerance`` is the bond
    threshold as a multiple of rᵢ + rⱼ.  ``hidden`` is species to leave out,
    with their bond halves; the other half of each bond stays, as a stub the
    report counts in ``dangling_bonds``, and ``keep`` with a mask removes a
    species with its bonds whole.  ``boundary=False`` leaves out the images
    outside the cell, or outside an ``extent`` block; the bonds that reach
    them stay, as stubs the report counts in ``dangling_bonds``.
    ``cell=False`` leaves out the cell's frame, and the a, b and c that label
    its edges go with it, so the view is fitted to the atoms alone.
    ``polyhedra`` is ``None`` for the mode's default (on for balls, off for
    ellipsoids), ``True``/``False``, or ``{formula: bool}`` switching formulas
    as the GUI's legend does (``{"AlF₆": False}``).

    ``view``, ``up`` and ``turn`` say where it is seen from
    (:func:`rietx.viz.figure3d.views.resolve`): ``"opening"``, ``"a"``,
    ``"b"``, ``"c"``, ``[u, v, w]``, ``{"hkl": (h, k, l)}`` or a rotation,
    with ``up`` defaulting to c up (b up when looking down c) and ``turn``
    ASE's ``"30y,-15x"``.  Every view is fitted to the frame.  ``"auto"``
    draws the low-index direction (indices to 2, or the opening view) that
    hides the fewest atoms and then leaves the least of the frame empty, and
    returns the runners-up in ``candidates``; the figure's ``report`` says
    what is still hidden, for ``turn=`` to work on.

    ``size`` is the long side in pixels, or ``(width, height)``;
    ``supersample`` the antialiasing, 1 to 4 samples a side.  ``pad`` is the
    share of the frame's width and height left empty on each side, 0.05 as in
    ChimeraX's ``view``; ``pad=0`` crops the picture to its ink, keeping only
    the room a line's half-width, the a, b, c and any atom labels need.
    ``style="dark"`` draws in the dark page's colours on the ground the other
    figures have there.  ``background`` is another ground, ``"white"``,
    ``"black"``, ``"#rrggbb"``, three channels in 0..1, or ``None`` for
    transparent.  Given both, the ground is ``background``'s and the colours
    drawn are ``style``'s, as on the other figures' ``ax=``; a dark
    ``background`` alone takes the dark colours too.
    ``outline=True`` inks silhouettes, off by
    default because the GUI draws none.  ``depth_cue=True`` fades each surface
    toward the background with its depth, linearly from half-way back through
    the drawn atoms to the rearmost, where it is ``scene.LOOK["fog_max"]`` of
    the way there, as the GUI's toggle does (WP-1548).  It needs an opaque
    ``background``, there being no colour to fade toward over a transparent
    one.
    ``planar_rings=True`` fills each ring of five or six bonded atoms
    lying within ``rings.PLANAR_RING_TOLERANCE`` (0.1 Å) of one plane as a
    translucent face, grey (``scene.FILL_COLOR``) or in the colour given
    instead of ``True``.  Flat is all it claims: from coordinates the package
    cannot tell an aromatic ring from any other flat one.  A ring a cell edge
    cuts closes only in a block (``structure3d.build(extent=...)``), and an
    atom of more than four drawn bonds joins none (``rings.MAX_RING_DEGREE``).
    ``faces`` fills sets of atoms you name, each a boolean mask over the
    geometry's atoms from :mod:`rietx.viz.figure3d.cut` (``select``,
    ``plane``, ``sphere``, ``component``) or a ``(mask, colour)`` pair: a set
    within 0.1 Å of a plane is drawn as the convex polygon round it, any
    other as its convex hull (``rings.face_fill``).  ``atom_labels=True`` writes each site
    label beside its atom, in the first of eight places around it clear of
    atoms, bonds and the labels before it.  The report counts what each label
    still meets.  ``path`` writes the file its suffix names: ``.png`` the
    picture, where ``dpi`` changes no pixel and records the printed size; ``.svg`` the same picture
    as vector shapes (:mod:`.vector`, WP-1536), an element for each atom, stick
    piece, face and letter, each classed by its site, in user units that are
    the PNG's pixels and with ``dpi`` setting its physical size; ``.pov`` a
    POV-Ray 3.7 scene and ``.glb`` a glTF 2.0 binary, each with the figure's
    camera and light, for a ray tracer to draw with shadows
    (:mod:`.scene3d`).  Render the ``.pov`` at the figure's size,
    ``povray +W<width> +H<height>``; a ``.glb`` opens in Blender with its
    camera.  ``outline``, ``depth_cue``, ``ambient_occlusion``,
    ``supersample``, ``title`` and ``dpi`` set how
    the picture is drawn and are refused with a scene, as is a scene with
    nothing in it (every species hidden and ``cell=False``), which glTF cannot
    hold.  The array, ``atoms``, ``letters`` and ``report`` are the PNG's
    whatever the suffix.
    """
    from ...gui import structure3d as s3

    # taken before anything reads it, for the notebook's dark copy (WP-1970)
    drawn_from = (structure.model_copy(deep=True) if hasattr(structure, "model_copy")
                  else copy.deepcopy(structure))
    if mode not in MODES:
        raise ValueError(f"mode {mode!r}: give one of {MODES}")
    s = int(supersample)
    if not 1 <= s <= MAX_SUPERSAMPLE:
        raise ValueError(f"supersample {supersample!r}: 1 to {MAX_SUPERSAMPLE}")
    suffix = None if path is None else Path(path).suffix.lower()
    if suffix is not None and suffix not in WRITERS:
        raise ValueError(f"path {str(path)!r}: render_structure writes "
                         f"{', '.join(WRITERS)}, picked by the suffix; not JPEG, whose "
                         "block artifacts smear the thin rings and lines a structure "
                         "figure is read by")
    if suffix in SCENES:
        drawn_only = [name for name, asked in (
            ("outline=", bool(outline)), ("depth_cue=", bool(depth_cue)),
            ("supersample=", s != DEFAULT_SUPERSAMPLE), ("title=", title is not None),
            ("ambient_occlusion=", ambient_occlusion is True),
            ("dpi=", dpi is not None and dpi != DPI)) if asked]
        if drawn_only:
            one = len(drawn_only) == 1
            them = "it" if one else "them"
            raise ValueError(f"{', '.join(drawn_only)} {'sets' if one else 'set'} how the "
                             f"picture is drawn, and a {suffix} scene does not carry {them}: "
                             f"leave {them} at the default, and let the ray tracer draw "
                             + ("edges and depth (POV-Ray's fog) and occlusion (set "
                                "RIETX_RADIOSITY to on in the .pov)" if suffix == ".pov" else
                                "edges, depth (Blender's mist) and occlusion (Blender's "
                                "ambient occlusion)")
                             + ", antialias and set the resolution")
    if (isinstance(pad, bool) or not isinstance(pad, (int, float, np.integer, np.floating))
            or not 0 <= pad < 0.5):
        raise ValueError(f"pad {pad!r}: the share of each side left empty, from 0 "
                         "(cropped to the ink) up to but not including 0.5")
    check_annotate(annotate)
    if style not in GROUNDS:
        raise ValueError(f"style must be one of {sorted(GROUNDS)}, not {style!r}")
    if title is not None and (lacks := glyphs.undrawable(title)):
        raise ValueError(f"title {title!r}: the picture's letters have no {' '.join(lacks)}; "
                         "they are ASCII, °, Å, and digits, + and − as subscripts and "
                         "superscripts")
    if not isinstance(depth_cue, bool):
        raise ValueError(f"depth_cue {depth_cue!r}: True or False")
    if depth_cue and background is None:
        raise ValueError("depth_cue=True fades toward the background, and "
                         "background=None has no colour to fade toward; "
                         "give an opaque background")
    if not isinstance(ambient_occlusion, bool):
        raise ValueError(f"ambient_occlusion {ambient_occlusion!r}: True or False")
    if ambient_occlusion and suffix == ".svg":
        raise ValueError("ambient_occlusion=True darkens pixels from depth maps, and an "
                         ".svg has no vector form of per-pixel darkening: write a .png "
                         "for the occluded picture, or leave ambient_occlusion at False")
    if not isinstance(planar_rings, (bool, str)):
        raise ValueError(f"planar_rings {planar_rings!r}: True, False or a colour "
                         "'#rrggbb'")
    ring_colour = (cut.site_colour(planar_rings) if isinstance(planar_rings, str)
                   else None)
    if isinstance(faces, np.ndarray):
        raise ValueError("faces: a list of masks, or of (mask, colour) pairs; one mask "
                         "is faces=[mask]")
    if dpi is not None and not 0 < float(dpi) < 1e6:
        raise ValueError(f"dpi {dpi!r}: a positive resolution, in dots per inch")
    if (isinstance(stick, bool) or not isinstance(stick, (int, float, np.integer, np.floating))
            or not 0 < stick < np.inf):
        raise ValueError(f"stick {stick!r}: a positive, finite multiple of the mode's "
                         "stick radius (1 draws the default)")
    if max_atoms is not None and (not isinstance(max_atoms, (int, np.integer))
                                  or isinstance(max_atoms, bool) or max_atoms < 1):
        raise ValueError(f"max_atoms {max_atoms!r}: a whole number of atoms, at least 1")
    if isinstance(structure, Mapping):
        if probability is not None or bond_tolerance is not None or max_atoms is not None:
            raise ValueError("probability=, bond_tolerance= and max_atoms= build the "
                             "geometry; a geometry dict has already been built with its own")
        geometry = structure
    else:
        # the cell is held to the cap, the rule build(extent=...) keeps for a
        # block: a trimmed cell draws broken bonds that read as a wrong
        # structure (#665).  Built at the cap first, so a large cell raises
        # after 400 atoms' work, and again uncapped only where the cap kept
        # out the neighbours or polyhedra past the cell, which it does not bound
        cap = s3.MAX_ATOMS if max_atoms is None else int(max_atoms)
        built = dict(
            probability=s3.DEFAULT_PROBABILITY if probability is None else probability,
            bond_tolerance=s3.BOND_TOLERANCE if bond_tolerance is None else bond_tolerance)
        geometry = s3.build(structure, phase, max_atoms=cap, **built)
        lost = geometry["cut"]
        if lost["atoms"]:
            n_cell = cap + lost["atoms"]
            raise ValueError(f"phase {phase}: {n_cell} atoms in the cell with its face "
                             f"copies, past max_atoms={cap}; pass max_atoms={n_cell} or "
                             "more to draw it whole")
        if lost["neighbours"] or lost["polyhedra"]:
            geometry = s3.build(structure, phase, max_atoms=s3._UNCAPPED, **built)
    geometry = _site_colours(geometry)
    bg = _ground(background, style)
    dark = style == "dark" or (
        bg is not None and sum(w * v for w, v in zip(sc.LOOK["luma"], bg)) < 0.5)
    tokens = TOKENS["dark" if dark else "light"]
    if dark:
        geometry = _on_dark_ground(geometry)
    hidden_asked = [hidden] if isinstance(hidden, str) else list(hidden)
    hidden = _species(geometry, hidden_asked)
    if polyhedra is None:
        on, formulas = mode == "ball", None
    elif isinstance(polyhedra, Mapping):
        on, formulas = True, _formulas(geometry, polyhedra)
    else:
        on, formulas = bool(polyhedra), None
    shown = sc.shown_polyhedra(geometry, on, formulas, hidden, boundary)
    # the frame is the payload's ``edges``; the fit reads what the scene
    # draws, so a frame left out stops holding the view open (WP-1533)
    framed = geometry if cell else {**geometry, "edges": []}
    drawing = dict(hidden=hidden, show_boundary=boundary, exaggeration=exaggeration,
                   polyhedra=shown, cell=tokens["--accent"], stick=float(stick))
    scene = sc.build_scene(framed, mode, **drawing)
    fills = (rings.ring_fills(geometry, color=ring_colour)
             if planar_rings is not False else [])
    fill_warnings = []
    drawn_atoms = {a["index"] for a in scene["atoms"]}
    for k, named in enumerate(faces):
        # a pair is (mask, colour); the recipe's JSON-plain copy is a list
        paired = (isinstance(named, (tuple, list)) and len(named) == 2
                  and isinstance(named[1], str))
        mask, colour = named if paired else (named, None)
        mask = cut._mask(geometry, mask, f"faces[{k}]")
        colour = None if colour is None else cut.site_colour(colour)
        # a face spans the atoms drawn: one a switch hides (a species, the
        # images, a polyhedron's own vertex) leaves it, and the report says so
        named_atoms = [int(i) for i in np.flatnonzero(mask)]
        kept = [i for i in named_atoms if i in drawn_atoms]
        if len(kept) == len(named_atoms):
            fills.append(rings.face_fill(geometry, named_atoms, color=colour))
            continue
        # the set as named is the caller's and raises whatever is drawn; what
        # the hiding leaves of it, too few atoms or a line, is said and skipped
        rings.face_fill(geometry, named_atoms)
        fill, reason = None, ", leaving too few to fill, so it is not drawn"
        if len(kept) >= 3:
            try:
                fill = rings.face_fill(geometry, kept, color=colour)
            except ValueError:
                reason = ", leaving them on one line, so it is not drawn"
        if fill is not None:
            fills.append(fill)
        fill_warnings.append(
            f"faces[{k}]: {len(named_atoms) - len(kept)} of its {len(named_atoms)} "
            "atoms are not drawn" + (reason if fill is None else " and are left out of it"))
    if fills:
        scene = sc.build_scene(framed, mode, fills=fills, **drawing)
    asked_axis_labels, axis_labels = axis_labels, bool(axis_labels) and bool(cell)
    margin = max([0.5 * line["width"] for line in scene["lines"]] + [0.0])
    if axis_labels:
        margin = max(margin, 0.6 * LETTER_EM_CSS)
    probe = rp.probe(scene, geometry, size, margin + 1.0,
                     functools.partial(_fit, pad=float(pad)), axis_labels)
    candidates: list[dict] = []
    if isinstance(view, str) and view == "auto":
        view, candidates = rp.choose_view(geometry, probe, up, turn)
    R = views.resolve(geometry, view, up, turn)
    extra = ()
    if atom_labels:
        extra, reach = _label_reach(scene, geometry, R)
        margin = max(margin, reach, 0.6 * LETTER_EM_CSS)
    fit = functools.partial(_fit, _extent(scene, R, axis_labels, extra),
                            margin_css=margin + 1.0, pad=float(pad))
    heading, strip, title_em = [], 0, 0.0
    if title:
        frame, heading, strip, title_em = _titled(fit, size, title)
    else:
        frame = fit(size)
    labels = _labels(scene, geometry, R, frame, probe.arrays, axis_labels=axis_labels,
                     atom_labels=atom_labels)
    strokes, letters = text_strokes(labels, frame, accent=tokens["--accent"],
                                    ink=tokens["--fg"])
    for text, x, y in heading:
        strokes += glyphs.strokes(text, x, y, title_em, sc.rgb(tokens["--fg"]))
    if suffix in SCENES and scene3d.empty(scene, strokes):
        why = ([f"hidden= leaves out {', '.join(map(str, hidden_asked))}"] if hidden else []
               ) + (["cell=False leaves out the frame"] if not cell else [])
        invalid = "is not valid glTF" if suffix == ".glb" else "is an empty union"
        raise ValueError(f"path {str(path)!r}: the scene has nothing in it, no atom, stick, "
                         f"line, face or letter ({'; '.join(why) or 'the geometry draws none'}), "
                         f"and a {suffix} of nothing {invalid}: show a species, or the cell "
                         "with cell=True")
    ol = None
    if outline:
        step = sc.stick_radius(geometry, mode, exaggeration, float(stick))
        ol = (OUTLINE_CSS * frame.px_scale, step, sc.rgb(tokens["--fg"]))
    fog = None
    if depth_cue:            # an opaque background, refused above otherwise
        span = sc.fog_span(scene, [float(v) for v in np.asarray(R).reshape(-1)])
        if span is not None:
            shift = float(R[2] @ np.asarray(scene["center"], dtype=np.float64))
            fog = (span[0] + shift, span[1] + shift, sc.LOOK["fog_max"], bg)
    # the maps are the scene's and hold no view (WP-1538 D5)
    maps = raster.occlusion_maps(scene) if ambient_occlusion else None
    image = raster.draw(scene, R, frame, supersample=s, background=bg, text=strokes,
                        outline=ol, fog=fog, occlusion=maps)
    atoms = []
    for a in scene["atoms"]:
        c = R @ np.asarray(a["pos"], dtype=np.float64)
        record = geometry["atoms"][a["index"]]
        site = geometry["sites"][record["site"]]
        atoms.append({"index": a["index"], "site": record["site"], "label": site["label"],
                      "species": site["species"], "boundary": record["boundary"],
                      "x": (c[0] - frame.x0) * frame.ppa, "y": (frame.y0 - c[1]) * frame.ppa,
                      "depth": float(c[2])})
    written = None
    if path is not None:
        target = Path(path)
        if suffix == ".pov":
            target.write_text(scene3d.pov(scene, R, frame, strokes, bg), encoding="utf-8")
        elif suffix == ".glb":
            target.write_bytes(scene3d.glb(scene, R, frame, strokes))
        elif suffix == ".svg":
            items = vector.display_list(
                scene, geometry, R, frame, labels=labels, em=LETTER_EM_CSS * frame.px_scale,
                accent=sc.rgb(tokens["--accent"]), ink=sc.rgb(tokens["--fg"]), fog=fog)
            items += [{"kind": "text", "depth": math.inf, "cls": "title", "text": text,
                       "x": x, "y": y, "em": title_em, "color": sc.rgb(tokens["--fg"])}
                      for text, x, y in heading]
            target.write_text(vector.svg(vector.joined(items), frame, background=bg, dpi=dpi,
                                         outline=ol),
                              encoding="utf-8")
        else:
            _png(target, image, dpi)
        written = str(target)
    seen = rp.look(probe, R)
    warnings = list(fill_warnings)
    if mode == "ellipsoid":
        drawn_sites = {geometry["atoms"][a["index"]]["site"] for a in scene["atoms"]}
        flat = sorted({geometry["sites"][k]["label"] for k in drawn_sites
                       if geometry["sites"][k]["npd"]})
        # a site without U_ij is a sphere in this mode too; a count, since a
        # file's hydrogens are isotropic and say so legitimately (#1056)
        spheres = sum(1 for k in drawn_sites if not geometry["sites"][k]["aniso"])
        if spheres:
            warnings.append(
                f"Drawn as spheres for want of an anisotropic displacement: {spheres} of "
                f"{len(drawn_sites)} sites (a CIF's U_ij is kept only by "
                "Structure.from_cif(..., aniso=True))")
        warnings += [f"{label}: its displacement tensor is not positive definite, so its "
                     "ellipsoid is drawn flat" for label in flat]
    if seen.unjudged:
        long_side = max(probe.size) if isinstance(probe.size, tuple) else probe.size
        warnings.append(f"{seen.unjudged} atoms cover less than one sample at {long_side} px "
                        "and are not counted in hidden")
    cuts = {"atoms": 0, "neighbours": 0, "segments": 0, "polyhedra": 0, "bonds": 0,
            **geometry.get("cut", {})}
    capped = [f"{n} {what}" for n, what in (
        (cuts["atoms"], "of the cell's atoms"),
        (cuts["neighbours"], "bonded neighbours outside it"),
        (len(geometry.get("polyhedra_dropped", [])), "coordination polyhedra")) if n]
    if capped:
        warnings.append(f"build's atom cap trimmed this cell, leaving out "
                        f"{' and '.join(capped)}; build it again with a larger max_atoms")
    if cuts["segments"]:
        warnings.append(f"{cuts['segments']} bond segments past build's cap of "
                        f"{s3.MAX_BONDS} are not drawn; lower bond_tolerance")
    report = rp.FigureReport(
        hidden=seen.hidden, hidden_atoms=seen.hidden_atoms,
        stacked=rp.stacked(scene, geometry, R, seen),
        dangling_bonds=_dangling(geometry, scene),
        label_overlaps=_label_overlaps(labels, frame),
        label_atom_overlaps=sum(label[5] for label in labels),
        label_bond_overlaps=sum(label[6] for label in labels), empty=_empty(image[strip:], bg),
        cut=cuts, note=geometry.get("note", ""), warnings=warnings)
    # every argument but the first and path: phase, probability, bond_tolerance
    # and max_atoms pick and build the geometry from a structure, and left out
    # they redraw phase 0 at the defaults with nothing said
    recipe = {k: _plain(v) for k, v in {
        "phase": phase, "mode": mode, "view": views.as_list(R), "size": size,
        "supersample": s, "probability": probability, "bond_tolerance": bond_tolerance,
        "max_atoms": max_atoms, "exaggeration": exaggeration, "stick": stick,
        "hidden": hidden_asked, "boundary": boundary, "cell": cell, "polyhedra": polyhedra,
        "axis_labels": asked_axis_labels, "atom_labels": atom_labels, "outline": outline,
        "depth_cue": depth_cue, "ambient_occlusion": ambient_occlusion,
        "planar_rings": planar_rings,
        "faces": faces,
        "background": background, "pad": pad, "style": style, "title": title, "dpi": dpi,
        "annotate": annotate}.items()}
    return StructureFigure(image=image, rotation=views.as_list(R),
                           pixels_per_angstrom=frame.ppa, origin=[float(frame.x0), float(frame.y0)],
                           atoms=atoms, letters=letters,
                           path=written, palette=_palette(geometry, scene),
                           polyhedron_palette=_polyhedron_palette(geometry, scene),
                           report=report,
                           candidates=candidates, recipe=recipe,
                           _drawn_from=drawn_from)
