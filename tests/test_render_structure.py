"""WP-1470 — a structure figure drawn in Python, without a browser.

Two halves.  The **scene corpus** holds the Python copy of the structure
viewer's scene rules equal to the TypeScript original: this module writes
``tests/data/gui/scene_cases.json`` from :mod:`rietx.viz.figure3d.scene` and
``gui/src/lib/structure3d.test.ts`` replays every case against ``buildScene``,
``shownPolyhedra``, ``lookFrom`` and ``axisView``.  The fixture is committed
because vitest runs where this package is not installed, so the check here is
``test_gui_fnmatch.py``'s one step removed: replay the rules over the committed
payloads, compare, and fail naming the file.
"""

from __future__ import annotations

import functools
import json
import re
import struct
import warnings
import zlib
from pathlib import Path

import numpy as np
import pytest

from rietx.crystallography.cif import structure_from_cif
from rietx.gui import structure3d as s3
from rietx.model import compiled
from rietx.schemas.structure import AnisoU, Atom, Cell, Phase, Structure, lebail_scaffold
from rietx.viz import component, keep, recolour, render_structure, select
from rietx.viz.figure3d import cut, glyphs, raster, render, vector, views
from rietx.viz.figure3d import report as rp
from rietx.viz.figure3d import scene as sc
from rietx.viz.figure3d.render import _png
from rietx.viz.theme import TOKENS
from tests.test_structure3d import MEASURED, measured

DATA = Path(__file__).parent / "data"
FIXTURE = DATA / "gui" / "scene_cases.json"
OUTPUT = Path(__file__).parent / "output" / "figure3d"


def _p(value: float) -> dict:
    return {"value": value}


def _monoclinic(**atom_kw) -> Structure:
    """P2₁/c, β = 110°: axes not orthogonal, a general position and a centre."""
    cell = Cell(a=_p(5.0), b=_p(9.0), c=_p(7.0),
                alpha=_p(90.0), beta=_p(110.0), gamma=_p(90.0))
    atoms = [Atom(label="C1", species="C", x=_p(0.12), y=_p(0.23), z=_p(0.34), **atom_kw),
             Atom(label="O1", species="O", x=_p(0.0), y=_p(0.0), z=_p(0.0))]
    return Structure(phases=[Phase(name="mono", space_group="P 1 21/c 1",
                                   cell=cell, atoms=atoms)])


def _rutile() -> Structure:
    """P4₂/mnm with an anisotropic Ti: octahedra, most of them centred on an
    image outside the cell, at 28 kB of payload against LaB6's 64."""
    cell = Cell(a=_p(4.594), b=_p(4.594), c=_p(2.959),
                alpha=_p(90.0), beta=_p(90.0), gamma=_p(90.0))
    atoms = [Atom(label="Ti1", species="Ti", x=_p(0.0), y=_p(0.0), z=_p(0.0),
                  aniso=AnisoU.from_values([0.006, 0.006, 0.004, 0.0005, 0.0, 0.0])),
             Atom(label="O1", species="O", x=_p(0.3049), y=_p(0.3049), z=_p(0.0))]
    return Structure(phases=[Phase(name="rutile", space_group="P 42/m n m",
                                   cell=cell, atoms=atoms)])


@functools.cache
def _payloads() -> dict[str, dict]:
    """Four payloads, chosen for the rules each one reaches, and small.
    Built once a process and shared, so a caller reads them and never edits.

    Rutile has images outside the cell, anisotropic rings and polyhedra drawn
    by default; at a bond tolerance of 0.8 it has no bonds and 34 atoms that
    are there only as a polyhedron's vertices.  The two monoclinic cells have
    one and two axes that are not positive, which reach both branches of
    ``drawable``'s floor.
    """
    one_bad = AnisoU.from_values([0.02, 0.03, -0.01, 0.0, 0.0, 0.004])
    two_bad = AnisoU.from_values([0.02, -0.01, -0.01, 0.0, 0.0, 0.0])
    return {
        "rutile": s3.build(_rutile()),
        "rutile_vertex_only": s3.build(_rutile(), bond_tolerance=0.8),
        "mono_one_flat": s3.build(_monoclinic(aniso=one_bad)),
        "mono_two_flat": s3.build(_monoclinic(aniso=two_bad)),
    }


def _round(value):
    """Twelve significant figures: the replay compares at 1e-9, and the file
    is a third the size of one written at seventeen."""
    if isinstance(value, float):
        return float(f"{value:.12g}")
    if isinstance(value, list):
        return [_round(v) for v in value]
    if isinstance(value, dict):
        return {k: _round(v) for k, v in value.items()}
    return value


def _cases(payloads: dict[str, dict]) -> tuple[list, list]:
    scenes, shown = [], []
    for name, geo in payloads.items():
        species = sorted({site["species"] for site in geo["sites"]})
        default = sc.shown_polyhedra(geo, True)
        everything = list(range(len(geo["polyhedra"])))
        formulas = sorted({sc.polyhedron_formula(geo, p) for p in geo["polyhedra"]})
        options = [
            {"mode": "ball", "polyhedra": default},
            {"mode": "ball", "polyhedra": everything},
            {"mode": "ellipsoid", "exaggeration": 1.7, "cell": "#3a7d44"},
            {"mode": "ball", "hidden": species[:1], "showBoundary": False,
             "polyhedra": sc.shown_polyhedra(geo, True, hidden=species[:1],
                                             show_boundary=False)},
        ]
        # a thinner stick (WP-1533), on the payloads that draw one: without
        # bonds the case is the atoms again
        if geo["bonds"]:
            options.append({"mode": "ellipsoid", "stick": 0.5})
        # filled faces (WP-1548): one in the default grey and one in a colour
        # given, then the first species hidden, which takes away any fill with
        # an atom of it
        fills = [{"kind": "face", "vertices": [0, 1, 2], "faces": [[0, 1, 2]], "color": None},
                 {"kind": "ring", "vertices": [1, 2, 3, 4], "faces": [[0, 1, 2], [0, 2, 3]],
                  "color": "#3a7d44"}]
        options += [{"mode": "ball", "fills": fills},
                    {"mode": "ball", "hidden": species[:1], "fills": fills}]
        # rutile draws every polyhedron by default, and a repeated case is
        # 40 kB that tests nothing new
        options = [o for k, o in enumerate(options) if o not in options[:k]]
        for opt in options:
            scene = sc.build_scene(
                geo, opt["mode"], hidden=opt.get("hidden", ()),
                show_boundary=opt.get("showBoundary", True),
                exaggeration=opt.get("exaggeration", 1.0),
                polyhedra=opt.get("polyhedra", ()), cell=opt.get("cell", sc.CELL_INK),
                stick=opt.get("stick", 1.0), fills=opt.get("fills", ()))
            scenes.append({"payload": name, "options": opt, "scene": scene})
        toggles = [{"on": True}, {"on": False},
                   {"on": True, "hidden": species[:1]},
                   {"on": True, "showBoundary": False}]
        if formulas:
            toggles.append({"on": True, "formulas": {formulas[0]: not
                            any(p["drawn_by_default"] for p in geo["polyhedra"]
                                if sc.polyhedron_formula(geo, p) == formulas[0])}})
        for t in toggles:
            shown.append({"payload": name, **t, "shown": sc.shown_polyhedra(
                geo, t["on"], t.get("formulas"), t.get("hidden", ()),
                t.get("showBoundary", True))})
    return scenes, shown


def _fog(scenes: list[dict]) -> list[dict]:
    """``fog_span`` over the first scene of each payload, seen two ways: the
    opening view, and down the first lattice vector (WP-1548)."""
    cases, seen = [], set()
    for k, case in enumerate(scenes):
        if case["payload"] in seen:
            continue
        seen.add(case["payload"])
        for rotation in (sc.opening_view(), sc.look_from((1, 0, 0), (0, 0, 1))):
            cases.append({"scene": k, "rotation": rotation,
                          "span": sc.fog_span(case["scene"], rotation)})
    return cases


def _views(payloads: dict[str, dict]) -> dict:
    pairs = [((1, 0, 0), (0, 0, 1)), ((0, 0, 1), (0, 1, 0)), ((1, 2, 3), (0, 0, 1)),
             ((-2, 0.5, 1), (1, 1, 0)), ((0, 0, 1), (0, 0, 1))]   # up ∥ eye: degenerate
    return {
        "look_from": [{"eye": list(e), "up": list(u), "rotation": sc.look_from(e, u)}
                      for e, u in pairs],
        "opening": sc.opening_view(),
        "axis": [{"payload": name, "axis": k, "rotation": sc.axis_view(geo, k)}
                 for name, geo in payloads.items() for k in range(3)],
    }


def _corpus(payloads: dict[str, dict] | None = None) -> dict:
    """The corpus over ``payloads``, or over fresh ones rounded as the file
    holds them, so the scenes written are the scenes the file's payloads give."""
    payloads = _round(_payloads()) if payloads is None else payloads
    scenes, shown = _cases(payloads)
    return _round({
        "note": ("Written by tests/test_render_structure.py from "
                 "rietx.viz.figure3d.scene; replayed by "
                 "gui/src/lib/structure3d.test.ts.  Do not edit."),
        "constants": {
            "LOOK": sc.LOOK, "STICK_RADIUS": sc.STICK_RADIUS,
            "STICK_OF_SEMI_AXIS": sc.STICK_OF_SEMI_AXIS, "STICK_FLOOR": sc.STICK_FLOOR,
            "FLAT_AXIS": sc.FLAT_AXIS, "CELL_WIDTH_PX": sc.CELL_WIDTH_PX,
            "EDGE_WIDTH_PX": sc.EDGE_WIDTH_PX, "POLY_ALPHA": sc.POLY_ALPHA,
            "FILL_COLOR": sc.FILL_COLOR,
        },
        "payloads": payloads,
        "scenes": scenes,
        "shown": shown,
        "views": _views(payloads),
        "fog": _fog(scenes),
        # ambient occlusion's light directions and their map bases (WP-1538)
        "occlusion": {"directions": raster.occlusion_directions().tolist(),
                      "bases": [raster._light_basis(d).reshape(-1).tolist()
                                for d in raster.occlusion_directions()]},
    })


def _dump(corpus: dict) -> str:
    return json.dumps(corpus, separators=(",", ":"), ensure_ascii=False) + "\n"


#: A tenth of the replay's bar: ``structure3d.test.ts`` compares at 1e-9 of
#: max(1, |value|).  The committed file sits 5.5e-12 from its own replay, which
#: is the rounding of its payloads to twelve figures.
DRIFT = 1e-10


def _fields(value, where: str = "") -> set[str]:
    """Every field name ``value`` carries, by path, with a list's elements pooled."""
    if isinstance(value, dict):
        return {p for k, v in value.items()
                for p in {f"{where}.{k}"} | _fields(v, f"{where}.{k}")}
    if isinstance(value, list):
        return {p for v in value for p in _fields(v, f"{where}[]")}
    return set()


def _drift(ours, theirs, where: str = "corpus") -> str | None:
    """The first place two corpora differ, where floats within :data:`DRIFT` agree."""
    if isinstance(theirs, float) and isinstance(ours, float):
        if abs(ours - theirs) <= DRIFT * max(1.0, abs(theirs)):
            return None
    elif isinstance(theirs, list) and isinstance(ours, list) and len(ours) == len(theirs):
        return next(filter(None, (_drift(a, b, f"{where}[{k}]")
                                  for k, (a, b) in enumerate(zip(ours, theirs)))), None)
    elif isinstance(theirs, dict) and isinstance(ours, dict) and ours.keys() == theirs.keys():
        return next(filter(None, (_drift(ours[k], v, f"{where}.{k}")
                                  for k, v in theirs.items())), None)
    elif ours == theirs:
        return None
    return f"{where}: {str(ours)[:60]} against {str(theirs)[:60]}"


def test_the_committed_scene_corpus_is_current():
    """The rules replayed over the committed payloads, never over rebuilt ones.

    The payloads are the corpus's inputs.  ``structure3d.build`` breaks ties in
    distance on the last bit, and rutile's octahedron is all ties, so its vertex
    and face order moves with the platform while the picture does not.  Rebuilt,
    the file matched on the Mac that wrote it and failed on every Linux job.
    Over a fixed payload the rules are pure python.  A new case or a new payload
    field still rewrites the file, through the field names, which do not move.
    """
    committed = json.loads(FIXTURE.read_text(encoding="utf-8")) if FIXTURE.is_file() else {}
    payloads = committed.get("payloads", {})
    if _fields(payloads) != _fields(_payloads()):
        where = "corpus.payloads: a case or a field was added or removed"
        rewrite = _corpus()
    else:
        # a rule moved and the payloads did not: keep the committed ones, or
        # the rewrite carries this platform's vertex order as well
        rewrite = _corpus(payloads)
        where = _drift(json.loads(_dump(rewrite)), committed)
    if where:
        FIXTURE.write_text(_dump(rewrite), encoding="utf-8", newline="\n")
        raise AssertionError(
            f"{FIXTURE.relative_to(DATA.parent.parent)} was stale at {where}, and has "
            "been rewritten; commit it, and run `npm --prefix gui test` (the vitest "
            "replay reads the committed copy, and node never runs this suite)")


def test_the_corpus_reaches_every_rule_it_exists_for():
    """A corpus that never hides a species or floors an axis proves nothing
    about the code that does."""
    corpus = json.loads(FIXTURE.read_text(encoding="utf-8"))
    scenes = [c["scene"] for c in corpus["scenes"]]
    payloads = corpus["payloads"]
    assert any(a.get("vertex_only") for g in payloads.values() for a in g["atoms"])
    # rutile's two Ti outside the cell, and their sticks (WP-1529)
    assert any(a.get("outside_centre") for g in payloads.values() for a in g["atoms"])
    assert any(b.get("outside_centre") for g in payloads.values() for b in g["bonds"])
    assert any(a["npd"] for g in payloads.values() for a in g["atoms"])
    # a floored axis is FLAT_AXIS long, in both of drawable's branches: one
    # flat axis (mono_one_flat) and two (mono_two_flat)
    floored = {case["payload"] for case in corpus["scenes"] for a in case["scene"]["atoms"]
               for c in range(3)
               if abs(sum(a["shape"][3 * r + c] ** 2 for r in range(3)) ** 0.5
                      - sc.FLAT_AXIS) < 1e-12}
    assert {"mono_one_flat", "mono_two_flat"} <= floored
    assert any(s["faces"] for s in scenes)
    assert any(a["rings"] for s in scenes for a in s["atoms"])
    # a stick scaled off its default, on a scene that draws one (WP-1533)
    assert any(case["options"].get("stick", 1.0) != 1.0 and case["scene"]["halves"]
               for case in corpus["scenes"])
    shown = [c["shown"] for c in corpus["shown"] if c["on"]]
    whole = [len(corpus["payloads"][c["payload"]]["polyhedra"]) for c in corpus["shown"]
             if c["on"]]
    assert any(0 < len(s) < n for s, n in zip(shown, whole))   # a strict subset
    assert any(len(s) == n > 0 for s, n in zip(shown, whole))
    assert any(not s and n for s, n in zip(shown, whole))       # all switched off


@pytest.mark.parametrize("axis, up", [(0, 2), (1, 2), (2, 1)])
def test_an_axis_view_keeps_c_up_unless_it_looks_down_c(axis, up):
    """D12's convention: c up down a and down b, b up down c."""
    geo = _payloads()["mono_one_flat"]
    rotation = sc.axis_view(geo, axis)
    lattice = geo["lattice"]
    screen_y = rotation[3:6]
    toward = rotation[6:9]
    norm = sum(v * v for v in lattice[axis]) ** 0.5
    assert all(abs(toward[i] - lattice[axis][i] / norm) < 1e-12 for i in range(3))
    assert sum(screen_y[i] * lattice[up][i] for i in range(3)) > 0


# ----------------------------------------------------------------------
# the renderer
# ----------------------------------------------------------------------

@pytest.fixture(scope="module")
def nac():
    return structure_from_cif(str(DATA / "cod_1000236.cif"), aniso=True)


def _save(fig, name):
    """Every picture a test draws is written for looking at (tests/CLAUDE.md)."""
    OUTPUT.mkdir(parents=True, exist_ok=True)
    _png(OUTPUT / f"{name}.png", fig.image, None)


def _one_atom(payload: dict) -> dict:
    """A payload's first atom alone: no bonds, no frame, no polyhedra.  A dict
    edited and handed back is the customisation route D10 promises."""
    geo = dict(payload)
    geo["atoms"] = [dict(payload["atoms"][0], boundary=False)]
    geo["bonds"], geo["polyhedra"], geo["edges"] = [], [], []
    return geo


def _general_ellipsoid() -> dict:
    return s3.build(_monoclinic(
        aniso=AnisoU.from_values([0.03, 0.012, 0.02, 0.004, -0.003, 0.006])))


@pytest.mark.parametrize("kw", [
    {"mode": "ball", "polyhedra": True, "atom_labels": True},
    {"mode": "ellipsoid", "background": None, "outline": True},
    {"mode": "ball", "polyhedra": True, "atom_labels": True, "outline": True,
     "depth_cue": True},
    {"mode": "ball", "polyhedra": True, "ambient_occlusion": True},
], ids=["ball", "ellipsoid", "cued", "occluded"])
def test_the_two_paths_draw_the_same_bits_in_any_banding(nac, kw, monkeypatch):
    """The wheel's kernel and its numpy oracle call no library function, so
    the bar between them is the bit (D1).  A band boundary moves nothing on
    either path: the outline reads across one through its halo.  The numpy
    half runs without the wheel too.  A depth-cued picture is the wheel's
    ``render_rows_cued`` on the compiled side (WP-1548).  An occluded picture
    is drawn by the numpy path on both sides, from maps each side's
    ``id_plane`` built (WP-1538)."""
    images = {}
    was = compiled.set_enabled(False)
    try:
        for bands in (raster.BAND_SAMPLES, 2000):              # whole, then dozens
            monkeypatch.setattr(raster, "BAND_SAMPLES", bands)
            for on in (False, True) if compiled.available() else (False,):
                compiled.set_enabled(on)
                images[on, bands] = render_structure(nac, size=240, **kw).image
    finally:
        compiled.set_enabled(was)
    oracle = next(iter(images.values()))
    assert all(np.array_equal(image, oracle) for image in images.values()), list(images)
    assert (oracle[..., 3] > 0).sum() > 5000


def test_the_numpy_path_is_what_runs_with_the_tier_switched_off(nac, monkeypatch):
    """The fallback is only real if something runs it, and the tier switched
    on leaves it unrun wherever the wheel loaded."""
    calls = []
    band = raster._band_numpy

    def counted(*a):
        calls.append(a[:2])
        band(*a)

    monkeypatch.setattr(raster, "_band_numpy", counted)
    was = compiled.set_enabled(False)
    try:
        fig = render_structure(nac, size=160)
        off = len(calls)
        compiled.set_enabled(True)
        render_structure(nac, size=160)
    finally:
        compiled.set_enabled(was)
    assert off > 0
    assert len(calls) == (off if compiled.available() else 2 * off)
    assert (fig.image[..., 3] > 0).sum() > 1000


def test_two_renders_are_identical(nac):
    a = render_structure(nac, size=200, mode="ellipsoid").image
    b = render_structure(nac, size=200, mode="ellipsoid").image
    assert np.array_equal(a, b)


def test_a_balls_silhouette_is_its_radius_in_pixels():
    geo = _one_atom(_general_ellipsoid())
    fig = render_structure(geo, size=400, axis_labels=False, background=None)
    _save(fig, "one_ball")
    r = geo["ball_fraction"] * geo["sites"][0]["radius"] * fig.pixels_per_angstrom
    area = (fig.image[..., 3] >= 128).sum()
    assert abs(np.sqrt(area / np.pi) - r) < 0.5


def test_an_ellipsoids_silhouette_is_the_exact_projected_ellipse():
    """Its half-extents are the norms of the first two rows of R·k·T, and its
    area π·√det of that 2 × 3 block times its transpose."""
    geo = _one_atom(_general_ellipsoid())
    fig = render_structure(geo, mode="ellipsoid", view=[1, 2, 3], size=400,
                           axis_labels=False, background=None)
    _save(fig, "one_ellipsoid")
    M = np.asarray(fig.rotation) @ (np.asarray(geo["atoms"][0]["ellipsoid"]) * geo["scale"])
    ppa = fig.pixels_per_angstrom
    inside = fig.image[..., 3] >= 128
    ys, xs = np.nonzero(inside)
    assert abs((xs.max() - xs.min() + 1) - 2 * np.linalg.norm(M[0]) * ppa) < 1.5
    assert abs((ys.max() - ys.min() + 1) - 2 * np.linalg.norm(M[1]) * ppa) < 1.5
    A = M[:2]
    assert abs(inside.sum() / (np.pi * np.sqrt(np.linalg.det(A @ A.T)) * ppa ** 2) - 1) < 0.01


def test_a_cubic_cell_seen_down_c_is_a_square():
    lab6 = structure_from_cif(str(DATA / "cod_1000055.cif"))
    fig = render_structure(lab6, view="c", hidden=["La", "B"], axis_labels=False,
                           size=300, background=None)
    _save(fig, "lab6_frame_down_c")
    ys, xs = np.nonzero(fig.image[..., 3] > 0)
    assert abs((xs.max() - xs.min()) - (ys.max() - ys.min())) <= 1
    h, w = fig.image.shape[:2]
    assert fig.image[h // 2, w // 2, 3] == 0            # a frame, not a filled square


def test_a_transparent_background_is_straight_alpha_with_no_fringe(nac):
    """Alpha is zero outside the structure, and the transparent picture
    composited over white is the white picture, to a level (D7)."""
    clear = render_structure(nac, size=240, background=None, polyhedra=True).image
    white = render_structure(nac, size=240, polyhedra=True).image
    assert clear[0, 0, 3] == 0 and clear[-1, -1, 3] == 0
    assert (clear[..., :3][clear[..., 3] == 0] == 0).all()
    a = clear[..., 3:].astype(float) / 255
    over = clear[..., :3].astype(float) * a + 255 * (1 - a)
    # the straight colour and the alpha each round to a level, and the white
    # picture rounds once more
    assert np.abs(over - white[..., :3]).max() <= 1.5
    assert (white[..., 3] == 255).all()


def test_a_polyhedron_leaves_a_translucent_pixel():
    fig = render_structure(s3.build(_rutile()), hidden=["O"], size=300, background=None,
                           axis_labels=False)
    _save(fig, "rutile_faces")
    # a pixel inside a closed polyhedron sees a back face and a front face
    alpha = fig.image[..., 3].astype(int)
    level = round((1 - (1 - sc.POLY_ALPHA) ** 2) * 255)
    assert ((alpha > level - 3) & (alpha < level + 3)).sum() > 500


def test_a_non_positive_tensor_draws_no_nan():
    geo = s3.build(_monoclinic(aniso=AnisoU.from_values([0.02, -0.01, -0.01, 0.0, 0.0, 0.0])))
    was = compiled.set_enabled(False)
    try:
        with np.errstate(invalid="raise", divide="raise"):
            fig = render_structure(geo, mode="ellipsoid", size=200, background=None)
        # the wheel cannot raise on a NaN, so it is held to the oracle instead
        compiled.set_enabled(True)
        wheel = render_structure(geo, mode="ellipsoid", size=200, background=None)
    finally:
        compiled.set_enabled(was)
    assert (fig.image[..., 3] > 0).sum() > 200
    assert np.array_equal(wheel.image, fig.image)


def test_the_png_carries_its_chunks_and_the_array(tmp_path, nac):
    fig = render_structure(nac, size=120, background=None, path=tmp_path / "nac.png", dpi=300)
    data = (tmp_path / "nac.png").read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    chunks, at, order = {}, 8, []
    while at < len(data):
        n = struct.unpack(">I", data[at:at + 4])[0]
        kind = data[at + 4:at + 8]
        body = data[at + 8:at + 8 + n]
        # a wrong CRC is a file every decoder refuses
        assert struct.unpack(">I", data[at + 8 + n:at + 12 + n])[0] \
            == zlib.crc32(kind + body) & 0xFFFFFFFF, kind
        chunks[kind] = chunks.get(kind, b"") + body
        order.append(kind)
        at += 12 + n
    assert order[0] == b"IHDR" and order[-1] == b"IEND"
    w, h, depth, colour = struct.unpack(">IIBB", chunks[b"IHDR"][:10])
    assert (w, h, depth, colour) == (fig.image.shape[1], fig.image.shape[0], 8, 6)
    assert chunks[b"sRGB"] == b"\x00"
    assert struct.unpack(">IIB", chunks[b"pHYs"]) == (11811, 11811, 1)   # 300 dpi
    rows = np.frombuffer(zlib.decompress(chunks[b"IDAT"]), dtype=np.uint8).reshape(h, 1 + 4 * w)
    assert (rows[:, 0] == 0).all()
    assert np.array_equal(rows[:, 1:].reshape(h, w, 4), fig.image)
    assert fig.path == str(tmp_path / "nac.png")
    # the default records the other figures' resolution (WP-2419)
    render_structure(nac, size=120, background=None, path=tmp_path / "plain.png")
    assert (tmp_path / "plain.png").read_bytes() == data


def test_style_and_background_give_the_colours_and_the_ground(nac):
    """``style="dark"`` is the notebook's dark copy.  Given both, the ground is
    ``background``'s and the colours ``style``'s, as on another figure's ``ax=``."""
    def ink(fig):
        return fig.letters and np.asarray(sc.rgb(TOKENS[fig.recipe["style"]]["--accent"])) * 255

    def drawn_in(fig, colour):
        return (np.abs(fig.image[..., :3].astype(float) - colour).max(axis=-1) < 12).any()

    dark = render_structure(nac, size=300, style="dark")
    assert tuple(dark.image[0, 0]) == (*bytes.fromhex(render.NOTEBOOK_DARK_GROUND[1:]), 255)
    both = render_structure(nac, size=300, style="dark", background="white")
    assert tuple(both.image[0, 0]) == (255, 255, 255, 255)
    clear = render_structure(nac, size=300, style="dark", background=None)
    assert clear.image[0, 0, 3] == 0
    for fig in (dark, both, clear):
        assert drawn_in(fig, ink(fig))
    # a dark ground alone takes the dark colours, as it did before `style=`
    black = render_structure(nac, size=300, background="black")
    assert np.array_equal(black.image, render_structure(
        nac, size=300, style="dark", background="black").image)
    # and the light default is what it was
    assert np.array_equal(render_structure(nac, size=300).image,
                          render_structure(nac, size=300, background="white").image)
    with pytest.raises(ValueError, match=r"^style must be one of \['dark', 'light'\], not 'sepia'"):
        render_structure(nac, size=60, style="sepia")


@pytest.mark.parametrize("size", [600, (600, 400), (300, 500)])
def test_a_title_is_a_strip_above_a_picture_that_keeps_its_bookkeeping(nac, tmp_path, size):
    """The image keeps the size asked for, the structure sits whole under the
    words, and ``atoms``, ``letters`` and ``to_px`` name the pixels drawn."""
    words = "Na₂Ca₃Al₂F₁₄ at 250 °C, a = 10.25 Å, the second of two scans"
    fig = render_structure(nac, size=size, title=words, path=tmp_path / "nac.svg")
    plain = render_structure(nac, size=size)
    h, w = fig.image.shape[:2]
    assert (w, h) == size if isinstance(size, tuple) else max(w, h) == size
    ink = np.abs(fig.image[..., :3].astype(float) - 255).max(axis=-1) > 40
    rows = np.flatnonzero(ink.any(axis=1))
    # the words' rows, a gap, then the structure
    gaps = np.flatnonzero(np.diff(rows) > 0.01 * h)
    under = rows[gaps[-1] + 1] if len(gaps) else 0
    assert 0 < rows[0] < under < h
    assert min(a["y"] for a in fig.atoms) > rows[gaps[-1]]
    cols = np.flatnonzero(ink[:under].any(axis=0))
    assert cols[0] > 0 and cols[-1] < w - 1                  # no letter is cut
    assert abs((cols[0] + cols[-1]) / 2 - w / 2) < 0.02 * w
    # the atoms, by to_px and by the list, and the letters: one frame
    assert len(fig.atoms) == len(plain.atoms) and len(fig.letters) == len(plain.letters)
    accent = np.asarray(sc.rgb(TOKENS["light"]["--accent"])) * 255
    for letter in fig.letters:
        x, y = round(letter["x"]), round(letter["y"])
        patch = fig.image[max(y - 8, 0):y + 9, max(x - 8, 0):x + 9, :3].reshape(-1, 3)
        assert (np.abs(patch.astype(float) - accent).max(axis=1) < 40).any(), letter
    # the SVG writes the same lines, and a recipe draws the same picture
    root = _svg_tree(tmp_path / "nac.svg")
    lines = ["".join(t.itertext()) for t in root.iter(f"{SVG}text")
             if "title" in (t.get("class") or "").split()]
    assert " ".join(lines) == words
    again = render_structure(nac, **json.loads(json.dumps(fig.recipe)))
    assert np.array_equal(again.image, fig.image)


def test_a_title_the_letters_cannot_write_is_refused(nac):
    """The font drew an unknown character as ``?``, which no caller asked for."""
    with pytest.raises(ValueError, match="have no β π; they are ASCII"):
        render_structure(nac, size=60, title="β-MnO₂, π")
    with pytest.raises(ValueError, match="no room for a structure under its title"):
        render_structure(nac, size=(400, 20), title="NAC")
    assert np.array_equal(render_structure(nac, size=60, title="").image,
                          render_structure(nac, size=60).image)


def test_a_jpeg_is_refused(tmp_path, nac):
    # the refusal names every suffix it takes (WP-1536 D1, WP-1537)
    with pytest.raises(ValueError, match=r"writes \.png, \.svg, \.pov, \.glb.*not JPEG"):
        render_structure(nac, path=tmp_path / "nac.jpg")


def test_a_switch_that_switches_nothing_is_refused(nac):
    """A formula the phase lacks, like ``hidden=``'s unknown species, would
    look like success; so would a dpi of zero in the file."""
    with pytest.raises(ValueError, match="AlF₆"):
        render_structure(nac, size=100, polyhedra={"AlF6": False})
    with pytest.raises(ValueError, match="dpi"):
        render_structure(nac, size=100, dpi=0)


# ----------------------------------------------------------------------
# views (D12)
# ----------------------------------------------------------------------

def test_the_rotation_drawn_round_trips(nac):
    fig = render_structure(nac, view=[1, 2, 0], turn="20y,-10x", size=160)
    again = render_structure(nac, view=fig.rotation, size=160)
    assert np.array_equal(fig.image, again.image)


def test_down_001_and_the_001_normal_on_a_cubic_cell_are_the_c_view(nac):
    """Compared as rotations: NAC's lattice carries 6e-16 Å off the diagonal,
    so c* leans 6e-17 from c and a bit-identical image would be luck."""
    c = render_structure(nac, view="c", size=160).rotation
    for view in ([0, 0, 1], {"hkl": (0, 0, 1)}):
        assert np.allclose(render_structure(nac, view=view, size=160).rotation, c,
                           rtol=0, atol=1e-12)


def test_a_turn_is_ases_rotation_about_the_screen():
    """'90x' tips the top toward the viewer: down c with b up becomes b toward
    the viewer with c down (``ase.utils.rotate``'s signs)."""
    geo = _payloads()["rutile"]
    R = views.resolve(geo, "c", turn="90x")
    b = np.asarray(geo["lattice"][1]) / np.linalg.norm(geo["lattice"][1])
    c = np.asarray(geo["lattice"][2]) / np.linalg.norm(geo["lattice"][2])
    assert np.allclose(R @ b, [0, 0, 1], atol=1e-12)
    assert np.allclose(R @ c, [0, -1, 0], atol=1e-12)
    assert not np.allclose(views.ase_rotation("50x,40z"), views.ase_rotation("40z,50x"))


def test_the_default_up_is_c_and_never_the_view():
    geo = _payloads()["mono_one_flat"]
    R = views.resolve(geo, [1, 1, 0])
    assert R[1] @ np.asarray(geo["lattice"][2]) > 0
    R = views.resolve(geo, [0.1, 0, 1])                   # nearest c: b up
    assert R[1] @ np.asarray(geo["lattice"][1]) > 0
    with pytest.raises(ValueError, match="parallel"):
        views.resolve(geo, "a", up=[2, 0, 0])
    with pytest.raises(ValueError, match="view= takes"):
        views.resolve(geo, "down the middle")
    with pytest.raises(ValueError, match="rotation"):
        views.resolve(geo, [[1, 0, 0], [0, 1, 0], [0, 0, -1]])


# ----------------------------------------------------------------------
# output and options
# ----------------------------------------------------------------------

def test_size_is_the_long_side_or_the_frame(nac):
    assert max(render_structure(nac, size=300).image.shape[:2]) == 300
    assert render_structure(nac, size=(320, 180)).image.shape[:2] == (180, 320)
    with pytest.raises(ValueError, match="supersample"):
        render_structure(nac, supersample=5)
    with pytest.raises(ValueError, match="mode"):
        render_structure(nac, mode="wireframe")


def test_the_anchors_say_where_each_atom_and_letter_landed(nac):
    fig = render_structure(_one_atom(_general_ellipsoid()), size=300, background=None)
    (atom,) = fig.atoms
    assert fig.image[round(atom["y"]), round(atom["x"]), 3] == 255
    fig = render_structure(nac, size=300)
    assert [letter["text"] for letter in fig.letters] == ["a", "b", "c"]
    h, w = fig.image.shape[:2]
    assert all(0 <= t["x"] < w and 0 <= t["y"] < h for t in fig.letters)


def test_to_px_is_the_map_that_placed_the_atoms(nac):
    """WP-1533: four of twelve promo scripts fitted this map by least squares
    from ``atoms``.  It is the one the renderer used, on a view down no axis of
    a monoclinic cell, with the frame left out so the fit moves."""
    geometry = s3.build(_monoclinic())
    fig = render_structure(geometry, view=[1, 2, 3], turn="20y", size=300, cell=False)
    pos = np.array([geometry["atoms"][a["index"]]["pos"] for a in fig.atoms])
    drawn = np.array([[a["x"], a["y"]] for a in fig.atoms])
    assert len(drawn) > 1 and fig.to_px(pos).shape == drawn.shape
    np.testing.assert_allclose(fig.to_px(pos), drawn, rtol=0, atol=1e-9)
    np.testing.assert_allclose(fig.to_px(pos[0]), drawn[0], rtol=0, atol=1e-9)
    with pytest.raises(ValueError, match=r"\(N, 3\)"):
        fig.to_px(pos[:, :2])
    # down c of a cubic cell with b up, a points right and b up the page
    fig = render_structure(nac, view="c", size=200)
    a, b, _ = np.asarray(s3.build(nac)["lattice"])
    zero = fig.to_px(np.zeros(3))
    np.testing.assert_allclose((fig.to_px(a) - zero) / fig.pixels_per_angstrom,
                               [np.linalg.norm(a), 0.0], atol=1e-9)
    np.testing.assert_allclose((fig.to_px(b) - zero) / fig.pixels_per_angstrom,
                               [0.0, -np.linalg.norm(b)], atol=1e-9)


def test_the_options_reach_the_picture(nac):
    base = render_structure(nac, size=200)
    no_na = render_structure(nac, size=200, hidden=["Na"]).atoms
    assert no_na and not any(a["species"].startswith("Na") for a in no_na)
    assert render_structure(nac, size=200, hidden="Na1+").atoms == no_na
    with pytest.raises(ValueError, match="no such species"):
        render_structure(nac, size=200, hidden=["Nb"])
    assert not any(a["boundary"] for a in render_structure(nac, size=200,
                                                           boundary=False).atoms)
    off = render_structure(nac, size=200, polyhedra=False)
    assert not np.array_equal(off.image, base.image)
    assert np.array_equal(render_structure(nac, size=200, polyhedra={"AlF₆": False}).image,
                          off.image)
    assert tuple(render_structure(nac, size=200, background="black").image[0, 0]) \
        == (0, 0, 0, 255)
    outlined = render_structure(nac, size=200, outline=True)
    assert (outlined.image[..., :3].sum(-1) < base.image[..., :3].sum(-1)).sum() > 500
    # the outline marks surfaces: the frame keeps its accent (it once went black)
    accent = np.asarray(sc.rgb(TOKENS["light"]["--accent"])) * 255

    def framed(img):
        return (np.abs(img[..., :3].astype(float) - accent).max(-1) < 10).sum()

    assert framed(outlined.image) > 0.9 * framed(base.image) > 50
    # a larger surface covers more of the frame, whether by probability or by
    # a drawing scale
    ink = [(render_structure(nac, size=200, mode="ellipsoid", axis_labels=False,
                             background=None, **kw).image[..., 3] > 0).sum()
           for kw in ({}, {"probability": 0.9}, {"exaggeration": 1.5})]
    assert ink[1] > ink[0] and ink[2] > ink[0]
    with pytest.raises(ValueError, match="build the geometry"):
        render_structure(s3.build(nac), probability=0.9)


# ----------------------------------------------------------------------
# letters (D8)
# ----------------------------------------------------------------------

def _near_and_far() -> tuple[dict, list[np.ndarray]]:
    """One ball twice, 6 Å apart along the line of sight and 3 Å apart
    across it, seen down z: the near copy and the far copy of one atom."""
    geo = _one_atom(_general_ellipsoid())
    atom = geo["atoms"][0]
    pos = np.asarray(atom["pos"], dtype=float)
    shifted = (pos + [3.0, 0.0, -6.0]).tolist()
    geo["atoms"] = [atom, dict(atom, pos=shifted)]
    scene = sc.build_scene(geo, "ball")
    return scene, [pos, np.asarray(shifted)]


@pytest.mark.parametrize("path", [True, False], ids=["compiled", "numpy"])
def test_fog_blends_each_copy_of_an_atom_by_its_own_depth(path, monkeypatch):
    """WP-1548 D1: f rises linearly from 0 at z_start to f_max at z_end, and
    a sample becomes mix(colour, fog colour, f).  A ball's centre sample is
    its front, at z = centre + radius, so each copy's expected pixel follows
    from the unfogged picture and its own depth, to the rounding of two
    8-bit images.  The compiled row draws with the wheel's
    ``render_rows_cued`` wherever the wheel loaded, never the numpy band."""
    monkeypatch.setattr(compiled, "_ENABLED", path)
    numpy_bands = []
    band = raster._band_numpy

    def counted(*a, **kw):
        numpy_bands.append(a[:2])
        band(*a, **kw)

    monkeypatch.setattr(raster, "_band_numpy", counted)
    scene, centres = _near_and_far()
    R = np.eye(3)
    frame = render.gui_frame(scene, R, 240, 240, 240)
    radius = scene["atoms"][0]["shape"][0]
    fronts = [c[2] + radius for c in centres]
    fog_colour = np.array([0.2, 0.4, 0.9])
    fog = (fronts[0] + 0.5, fronts[1] - 0.5, 0.8, fog_colour)
    bare = raster.draw(scene, R, frame, supersample=1)
    cued = raster.draw(scene, R, frame, supersample=1, fog=fog)
    assert bool(numpy_bands) == (not (path and compiled.available()))
    OUTPUT.mkdir(parents=True, exist_ok=True)
    _png(OUTPUT / "fog_near_far_off.png", bare, None)
    _png(OUTPUT / "fog_near_far_on.png", cued, None)
    seen = []
    for c, front in zip(centres, fronts):
        px = int((c[0] - frame.x0) * frame.ppa)
        py = int((frame.y0 - c[1]) * frame.ppa)
        f = 0.8 * min(max((fog[0] - front) / (fog[0] - fog[1]), 0.0), 1.0)
        want = (1 - f) * bare[py, px, :3] / 255 + f * fog_colour
        assert np.abs(cued[py, px, :3] / 255 - want).max() <= 1.5 / 255, (f, cued[py, px])
        seen.append(f)
    # the near copy is barely fogged and the far one nearly to f_max
    assert seen[0] < 0.1 < 0.7 < seen[1]


def test_fog_ending_in_front_of_its_start_is_refused():
    scene, _ = _near_and_far()
    frame = render.gui_frame(scene, np.eye(3), 40, 40, 40)
    with pytest.raises(ValueError, match="not in front of"):
        raster.draw(scene, np.eye(3), frame, fog=(0.0, 1.0, 0.5, (1.0, 1.0, 1.0)))


@pytest.fixture(scope="module")
def paracetamol_block():
    """Paracetamol in a 2×2×2 block: the one-cell drawing closes no benzene
    ring a cell edge cuts (WP-1548)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return s3.build(structure_from_cif(str(DATA / "cod_2104364.cif")),
                        extent=((0, 2), (0, 2), (0, 2)), max_atoms=5000)


def test_planar_rings_fill_paracetamols_benzene_and_replay(paracetamol_block):
    """WP-1548 D2: ``planar_rings=True`` adds one grey face entry a ring and
    changes only the picture; a colour for ``True`` takes the colour, and the
    recipe draws the same bits again."""
    from rietx.viz.figure3d import rings

    plain = render_structure(paracetamol_block, size=240)
    filled = render_structure(paracetamol_block, size=240, planar_rings=True)
    green = render_structure(paracetamol_block, size=240, planar_rings="#3a7d44")
    _save(filled, "planar_rings_paracetamol")
    assert not np.array_equal(plain.image, filled.image)
    assert not np.array_equal(filled.image, green.image)
    assert filled.palette == plain.palette and filled.polyhedron_palette == {}
    assert np.array_equal(render_structure(paracetamol_block, **green.recipe).image, green.image)
    scene = sc.build_scene(paracetamol_block, fills=rings.ring_fills(paracetamol_block))
    drawn = [f for f in scene["faces"] if f["kind"] == "ring"]
    assert len(drawn) == len(rings.planar_rings(paracetamol_block)) > 0
    assert all(f["color"] == sc.rgb(sc.FILL_COLOR) for f in drawn)


def test_a_fill_with_a_hidden_atom_is_not_drawn(paracetamol_block):
    from rietx.viz.figure3d import rings

    fills = rings.ring_fills(paracetamol_block)
    scene = sc.build_scene(paracetamol_block, hidden=["C"], fills=fills)
    assert not [f for f in scene["faces"] if f["kind"] != "polyhedron"]


def test_named_faces_draw_a_mask_and_replay(nac):
    """WP-1548 D4: a mask from ``cut`` fills its atoms, in the colour given
    with it, and the recipe's JSON-plain copy draws the same bits."""
    geometry = s3.build(nac)
    layer = cut.plane(geometry, (0, 0, 1), 0.0)            # planar: a polygon
    cluster = cut.sphere(geometry, (0.5, 0.5, 0.5), 3.0)   # off any plane: a hull
    plain = render_structure(geometry, size=240, polyhedra=False)
    faced = render_structure(geometry, size=240, polyhedra=False,
                             faces=[layer, (cluster, "#3a7d44")])
    _save(faced, "named_faces_nac")
    assert not np.array_equal(plain.image, faced.image)
    # polyhedra off hides the atoms only a polyhedron draws: said, never silent
    assert any(w.startswith("faces[0]:") for w in faced.report.warnings)
    again = json.loads(json.dumps(faced.recipe))
    assert np.array_equal(render_structure(geometry, **again).image, faced.image)


def test_a_face_the_hiding_leaves_on_one_line_is_said_never_raised():
    """WP-1548 D4: three Ca on one line and a P off it make a face, and
    hiding P leaves a line, which is a warning like too few atoms, never the
    raise a set the caller named on a line gets."""
    import itertools

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        geometry = s3.build(structure_from_cif(str(DATA / "fluorapatite.cif")))
    pos = np.array([a["pos"] for a in geometry["atoms"]], dtype=np.float64)
    element = [geometry["sites"][a["site"]]["element"] for a in geometry["atoms"]]
    ca = [k for k, e in enumerate(element) if e == "Ca"]
    line = next(t for t in itertools.combinations(ca, 3)
                if np.linalg.norm(np.cross(pos[t[1]] - pos[t[0]], pos[t[2]] - pos[t[0]]))
                < 1e-6 * np.linalg.norm(pos[t[1]] - pos[t[0]])
                * np.linalg.norm(pos[t[2]] - pos[t[0]]))
    mask = np.zeros(len(pos), dtype=bool)
    mask[[*line, element.index("P")]] = True
    fig = render_structure(geometry, size=120, hidden=["P"], polyhedra=False, faces=[mask])
    assert fig.report.warnings == [
        "faces[0]: 1 of its 4 atoms are not drawn, leaving them on one line, "
        "so it is not drawn"]
    with pytest.raises(ValueError, match="one line"):
        render_structure(geometry, size=120, faces=[mask & (np.array(element) == "Ca")])


@pytest.mark.parametrize("kw, says", [
    ({"faces": np.zeros(3, dtype=bool)}, "faces=\\[mask\\]"),
    ({"planar_rings": 1}, "planar_rings"),
    ({"planar_rings": "teal"}, "colour"),
    ({"faces": [np.zeros(3, dtype=bool)]}, r"faces\[0\]"),
], ids=["bare-mask", "not-bool", "bad-colour", "bad-mask"])
def test_fill_arguments_are_refused_by_name(nac, kw, says):
    with pytest.raises(ValueError, match=says):
        render_structure(nac, size=60, **kw)


def test_the_font_ships_with_its_acknowledgement():
    from importlib import resources

    doc = json.loads(resources.files("rietx.data").joinpath("hershey_simplex.json")
                     .read_text(encoding="utf-8"))
    assert "Hershey" in doc["acknowledgement"] and "NTIS" in doc["licence"]
    assert len(doc["glyphs"]) == 95


def test_the_letters_are_drawn_in_the_accent_at_their_anchors(nac):
    fig = render_structure(nac, size=600)
    accent = np.asarray(sc.rgb(TOKENS["light"]["--accent"])) * 255
    for letter in fig.letters:
        x, y = round(letter["x"]), round(letter["y"])
        # a negative start would wrap to the far edge
        patch = fig.image[max(y - 8, 0):y + 9, max(x - 8, 0):x + 9, :3]
        patch = patch.reshape(-1, 3).astype(float)
        assert (np.abs(patch - accent).max(axis=1) < 12).any(), letter
    bare = render_structure(nac, size=600, axis_labels=False)
    assert bare.letters == [] and not np.array_equal(bare.image, fig.image)
    # the labels widen the frame to hold them, so count their ink rather than
    # differencing two frames
    labelled = render_structure(nac, size=600, atom_labels=True)
    ink = np.asarray(sc.rgb(TOKENS["light"]["--fg"])) * 255

    def inked(image):
        return int((np.abs(image[..., :3].astype(float) - ink).max(axis=-1) < 12).sum())

    assert inked(labelled.image) - inked(fig.image) > 1000
    _save(labelled, "nac_atom_labels")


# ----------------------------------------------------------------------
# the figure reports on itself (WP-1503)
# ----------------------------------------------------------------------

def _stack(z_near: float = 0.75, z_far: float = 0.25, **atom_kw) -> dict:
    """Two carbon atoms one behind the other along c, in a cubic P1 cell with
    no bonds: looking down c the far one is covered, looking down a it is not."""
    cell = Cell(a=_p(6.0), b=_p(6.0), c=_p(6.0), alpha=_p(90.0), beta=_p(90.0), gamma=_p(90.0))
    atoms = [Atom(label="C1", species="C", x=_p(0.5), y=_p(0.5), z=_p(z_near), **atom_kw),
             Atom(label="C2", species="C", x=_p(0.5), y=_p(0.5), z=_p(z_far), **atom_kw)]
    return s3.build(Structure(phases=[Phase(name="stack", space_group="P 1",
                                            cell=cell, atoms=atoms)]))


@pytest.mark.skipif(not compiled.available(), reason="the rietx_kernels wheel did not load")
def test_the_id_pass_is_the_same_on_both_paths(nac):
    """One integer plane, so the bar between the wheel's kernel and numpy is
    equality."""
    for geometry in (s3.build(nac), _general_ellipsoid()):
        scene = sc.build_scene(geometry, "ball")
        arrays = raster.scene_arrays(scene)
        for view in ("opening", "c", [1, 1, 0]):
            pk = raster.pack_ids(arrays, views.resolve(geometry, view))
            frame = raster.Frame(width=200, height=160, x0=-9.0, y0=8.0, ppa=11.0, px_scale=1.0)
            was = compiled.set_enabled(True)
            try:
                a = raster.id_plane(pk, frame)
                compiled.set_enabled(False)
                b = raster.id_plane(pk, frame)
            finally:
                compiled.set_enabled(was)
            assert (a.ids >= 0).any()
            assert np.array_equal(a.ids, b.ids)
            assert np.array_equal(a.seen, b.seen) and np.array_equal(a.front, b.front)


def test_an_atom_behind_another_is_hidden_and_one_beside_it_is_not():
    geometry = _stack()
    behind = render_structure(geometry, view="c", size=300)
    (index,) = behind.report.hidden_atoms
    assert geometry["atoms"][index]["frac"][2] == pytest.approx(0.25)
    assert behind.report.hidden == 0.5
    beside = render_structure(geometry, view="a", size=300)
    assert beside.report.hidden == 0.0 and beside.report.hidden_atoms == []


def test_the_empty_share_is_what_the_image_leaves_blank():
    geometry = _stack()
    fig = render_structure(geometry, size=300, background=None)
    assert fig.report.empty == (fig.image[..., 3] == 0).mean()
    white = render_structure(geometry, size=300)
    assert white.report.empty == (white.image[..., :3] == 255).all(axis=-1).mean()
    # two balls and a cell frame in a frame fitted to them: most of it is air
    assert 0.3 < white.report.empty < 0.99
    # a frame asked to be wider than the content is emptier
    wide = render_structure(geometry, size=(900, 300), background=None)
    assert wide.report.empty > fig.report.empty


def test_a_bond_toward_an_atom_that_is_not_drawn_dangles(nac):
    geometry = s3.build(nac)
    assert render_structure(geometry, size=200).report.dangling_bonds == 0
    bare = render_structure(geometry, size=200, boundary=False)
    # counted by position, not by the bond's atom indices the report reads: a
    # half whose bond's other end has no drawn atom on it
    scene = sc.build_scene(geometry, "ball", show_boundary=False,
                           polyhedra=sc.shown_polyhedra(geometry, True, None, [], False))
    drawn = np.array([a["pos"] for a in scene["atoms"]])
    want = 0
    for h in scene["halves"]:
        bond = geometry["bonds"][h["bond"]]
        other = bond["b"] if list(bond["a"]) == h["from"] else bond["a"]
        want += bool(np.linalg.norm(drawn - np.asarray(other), axis=1).min() > 1e-6)
    assert want > 0 and bare.report.dangling_bonds == want
    # a species the caller took away leaves its neighbours' halves, which dangle
    species = geometry["sites"][0]["species"]
    asked = render_structure(geometry, size=200, hidden=[species])
    assert asked.report.dangling_bonds > 0


@pytest.mark.parametrize("name, element", [("calcite CaCO3", "Ca"), ("LaB6", "La")])
def test_the_stubs_hidden_leaves_are_the_stubs_the_report_counts(name, element):
    """Round B's calcite under ``hidden=("Ca",)`` was covered in O stubs while
    the report read 0 (WP-1529).  The count is each half the scene draws
    toward a hidden atom, and ``keep`` takes the species with its bonds whole,
    which draws none."""
    geometry = s3.build(measured(next(r for r in MEASURED if r["name"] == name)))
    fig = render_structure(geometry, size=200, hidden=(element,))
    species = sorted({s["species"] for s in geometry["sites"] if s["element"] == element})
    scene = sc.build_scene(geometry, "ball", hidden=species, polyhedra=sc.shown_polyhedra(
        geometry, True, None, species, True))
    toward = 0
    for h in scene["halves"]:
        bond = geometry["bonds"][h["bond"]]
        other = bond["b"] if list(bond["a"]) == h["from"] else bond["a"]
        toward += any(geometry["sites"][a["site"]]["element"] == element
                      and np.allclose(a["pos"], other) for a in geometry["atoms"])
    assert toward > 0 and fig.report.dangling_bonds == toward
    cut = keep(geometry, ~select(geometry, element=element))
    clean = render_structure(cut, size=400)
    assert clean.report.dangling_bonds == 0
    _save(render_structure(geometry, size=400, hidden=(element,)), f"stubs_{element}_hidden")
    _save(clean, f"stubs_{element}_kept")


@pytest.mark.parametrize("name", ["rutile TiO2", "fluorapatite", "calcite CaCO3"])
def test_the_round_b_phases_draw_no_bare_centre(name):
    """The pictures WP-1529 looks at: polyhedra on, no centre outside the cell
    without its polyhedron; the scene test is test_structure3d's."""
    geometry = s3.build(measured(next(r for r in MEASURED if r["name"] == name)))
    fig = render_structure(geometry, size=500)
    _save(fig, "bare_centres_" + name.split()[0])
    shown = sc.shown_polyhedra(geometry, True, None, [], True)
    centred = {geometry["atoms"][geometry["polyhedra"][i]["center"]]["site"] for i in shown}
    drawn = [geometry["atoms"][a["index"]] for a in fig.atoms]
    assert not any(a["outside_centre"] and a["site"] in centred for a in drawn)


def test_a_recoloured_image_is_still_a_centre_of_its_site():
    """``recolour`` points the masked images at a copy of their site, so a
    test keyed on ``atoms[k]["site"]`` lost them: dimming fluorapatite's
    images drew its 4 P outside the cell bare again."""
    geometry = s3.build(measured(next(r for r in MEASURED if r["name"] == "fluorapatite")))
    dimmed = recolour(geometry, select(geometry, boundary=True), "#cccccc")
    for g in (geometry, dimmed):
        scene = sc.build_scene(g, polyhedra=sc.shown_polyhedra(g, True))
        bare = [g["sites"][g["atoms"][a["index"]]["site"]]["element"] for a in scene["atoms"]
                if g["atoms"][a["index"]]["outside_centre"]]
        assert "P" not in bare


def test_labels_that_share_a_place_overlap(monkeypatch):
    """Two atoms one behind the other: their labels would share a place, and
    the second takes another (#666).  Held to the first place, the rule
    before, they overlap, and each sits on the other's atom."""
    geometry = _stack()
    down = render_structure(geometry, view="c", size=400, atom_labels=True)
    across = render_structure(geometry, view="a", size=400, atom_labels=True)
    assert down.report.label_overlaps == 0
    assert across.report.label_overlaps == 0
    assert render_structure(geometry, view="c", size=400).report.label_overlaps == 0
    monkeypatch.setattr(render, "LABEL_ANCHORS", render.LABEL_ANCHORS[:1])
    held = render_structure(geometry, view="c", size=400, atom_labels=True)
    assert (held.report.label_overlaps, held.report.label_atom_overlaps) == (1, 2)


# ----------------------------------------------------------------------
# site labels clear of atoms and bonds (#666, WP-1531)
# ----------------------------------------------------------------------

@functools.cache
def _paracetamol() -> dict:
    """One whole paracetamol molecule (COD 2104364), cut from a block of cells
    as issue #666 cut it, without the cell edges.  Built once a process and
    shared, so a caller reads it and never edits."""
    block = s3.build(structure_from_cif(str(DATA / "cod_2104364.cif"), aniso=True),
                     extent=((-1, 2), (-1, 2), (-1, 2)), max_atoms=4000)
    pos = np.array([a["pos"] for a in block["atoms"]])
    nitrogen = [i for i, a in enumerate(block["atoms"])
                if block["sites"][a["site"]]["element"] == "N"]
    middle = min(nitrogen, key=lambda i: float(np.linalg.norm(pos[i] - pos.mean(axis=0))))
    return {**keep(block, component(block, middle)), "edges": []}


def _label_counts(fig) -> tuple[int, int, int]:
    r = fig.report
    return r.label_overlaps, r.label_atom_overlaps, r.label_bond_overlaps


#: (label_overlaps, label_atom_overlaps, label_bond_overlaps) on the molecule
#: at 800 px.  The rule before #666 put every label up and to the right of its
#: atom, and measured (1, 2, 15) in ball mode and (0, 3, 14) in ellipsoid mode.
#: The bond left in ellipsoid mode is C9's: four bonds leave it, and every
#: place around it meets one.
PARACETAMOL_LABELS = {"ball": (0, 0, 0), "ellipsoid": (0, 0, 1)}


@pytest.mark.parametrize("mode", ["ball", "ellipsoid"])
def test_site_labels_are_placed_clear_of_atoms_and_bonds(mode):
    molecule = _paracetamol()
    fig = render_structure(molecule, mode=mode, atom_labels=True, axis_labels=False, size=800)
    _save(fig, f"labels_paracetamol_{mode}")
    assert len(fig.atoms) == 20
    assert _label_counts(fig) == PARACETAMOL_LABELS[mode]
    again = render_structure(molecule, **json.loads(json.dumps(fig.recipe)))
    assert np.array_equal(again.image, fig.image) and again.report == fig.report


@pytest.mark.parametrize("mode", ["ball", "ellipsoid"])
def test_the_counts_see_the_old_placement_land_on_bonds(mode, monkeypatch):
    """Held to the first place, the rule before #666, the labels land where
    the issue saw them: O8 on H92, H7 on N7, and across bonds."""
    monkeypatch.setattr(render, "LABEL_ANCHORS", render.LABEL_ANCHORS[:1])
    fig = render_structure(_paracetamol(), mode=mode, atom_labels=True, axis_labels=False,
                           size=800)
    _save(fig, f"labels_paracetamol_{mode}_one_place")
    assert _label_counts(fig) == {"ball": (1, 2, 15), "ellipsoid": (0, 3, 14)}[mode]


def test_a_label_with_no_clear_place_is_counted_on_what_it_meets():
    """The far atom of two, drawn at four times the near one's radius: every
    place around the near atom lies on it.  The near label keeps the first
    place and is counted once; the far one's first place is clear."""
    geometry = _stack()
    far = next(k for k, s in enumerate(geometry["sites"]) if s["label"] == "C2")
    sites = [dict(s, radius=4 * s["radius"]) if k == far else s
             for k, s in enumerate(geometry["sites"])]
    fig = render_structure({**geometry, "sites": sites}, view="c", size=400,
                           axis_labels=False, atom_labels=True)
    _save(fig, "labels_no_clear_place")
    assert _label_counts(fig) == (0, 1, 0)


@pytest.mark.parametrize("anchor", range(len(render.LABEL_ANCHORS)))
def test_a_label_in_any_place_is_inside_the_frame(anchor, monkeypatch):
    """The frame is fitted before the labels are placed, so it holds a label
    in whichever place it takes.  The frame's padding is taken away, or it
    would hide a bound that falls short.  A one-letter label is narrower than
    it is tall, which is the case the label's width alone does not bound."""
    placed = []

    def spy(*args, **kw):
        out = labels(*args, **kw)
        placed.extend(out)
        return out

    labels = render._labels
    monkeypatch.setattr(render, "_labels", spy)
    monkeypatch.setattr(render, "LABEL_ANCHORS", render.LABEL_ANCHORS[anchor:anchor + 1])
    molecule = _paracetamol()
    letters = {**molecule, "sites": [dict(s, label=s["element"]) for s in molecule["sites"]]}
    for geometry in (molecule, letters):
        placed.clear()
        fig = render_structure(geometry, atom_labels=True, axis_labels=False, size=300,
                               pad=0)
        height, width = fig.image.shape[:2]
        em = render.LETTER_EM_CSS * 300 / render.CANVAS_CSS_PX
        assert len(placed) == 20
        for text, x, y, _, half, *_ in placed:
            w = glyphs.width(text, em)
            assert 0.0 <= x - w / 2 and x + w / 2 <= width, text
            assert 0.0 <= y - half and y + half <= height, text


def test_the_label_shape_tests_agree_with_sampling():
    """The label tests are exact, and a grid of points in a box can only miss
    a sliver.  So a box a grid point of which lies in a shape meets it, and a
    box that meets a shape has a grid point in it once grown by 2 px.  The
    ellipses are no flatter than 4 to 20, so a sliver is wider than the
    grid's 0.5 px."""
    rng = np.random.default_rng(666)
    n = 30
    a, b, phi = rng.uniform(4, 20, n), rng.uniform(4, 20, n), rng.uniform(0, np.pi, n)
    c, s = np.cos(phi), np.sin(phi)
    shapes = {"cx": rng.uniform(0, 120, n), "cy": rng.uniform(0, 120, n),
              "sxx": (a * c) ** 2 + (b * s) ** 2, "syy": (a * s) ** 2 + (b * c) ** 2,
              "sxy": (a * a - b * b) * c * s,
              "px": rng.uniform(0, 120, n), "py": rng.uniform(0, 120, n),
              "r": rng.uniform(1.5, 6, n)}
    length = np.where(np.arange(n) % 10 == 0, 0.0, rng.uniform(5, 60, n))  # some are dots
    turn = rng.uniform(0, 2 * np.pi, n)
    shapes["qx"] = shapes["px"] + length * np.cos(turn)
    shapes["qy"] = shapes["py"] + length * np.sin(turn)
    x0, y0 = rng.uniform(0, 120, 60), rng.uniform(0, 120, 60)
    boxes = np.stack([x0, x0 + rng.uniform(2, 40, 60), y0, y0 + rng.uniform(2, 20, 60)], axis=1)
    # three boxes each holding a whole ellipse, which no edge of theirs meets
    held = [[shapes["cx"][k] - 25, shapes["cx"][k] + 25, shapes["cy"][k] - 25,
             shapes["cy"][k] + 25] for k in range(3)]
    boxes = np.concatenate([boxes, held])
    every = np.arange(n)
    exact = {"atoms": render._on_atoms(boxes, shapes, every),
             "halves": render._on_halves(boxes, shapes, every)}

    def sampled(box, grow):
        # no wider apart than 0.5 px, and never past the box's edges
        xs = np.linspace(box[0] - grow, box[1] + grow, int((box[1] - box[0] + 2 * grow) * 2) + 2)
        ys = np.linspace(box[2] - grow, box[3] + grow, int((box[3] - box[2] + 2 * grow) * 2) + 2)
        gx, gy = (g.ravel()[:, None] for g in np.meshgrid(xs, ys))
        ux, uy = gx - shapes["cx"], gy - shapes["cy"]
        det = shapes["sxx"] * shapes["syy"] - shapes["sxy"] ** 2
        form = shapes["syy"] * ux * ux - 2 * shapes["sxy"] * ux * uy + shapes["sxx"] * uy * uy
        dx, dy = shapes["qx"] - shapes["px"], shapes["qy"] - shapes["py"]
        along = (gx - shapes["px"]) * dx + (gy - shapes["py"]) * dy
        t = np.clip(np.divide(along, dx * dx + dy * dy, out=np.zeros_like(along),
                              where=(dx * dx + dy * dy) > 0), 0.0, 1.0)
        gap = np.hypot(shapes["px"] + t * dx - gx, shapes["py"] + t * dy - gy)
        return {"atoms": (form <= det).any(axis=0), "halves": (gap <= shapes["r"]).any(axis=0)}

    for i, box in enumerate(boxes):
        inner, outer = sampled(box, 0.0), sampled(box, 2.0)
        for kind in ("atoms", "halves"):
            assert not (inner[kind] & ~exact[kind][i]).any(), (kind, i)
            assert not (exact[kind][i] & ~outer[kind]).any(), (kind, i)
    for kind in ("atoms", "halves"):
        assert 20 < exact[kind].sum() < exact[kind].size - 20, kind


def test_keep_says_what_it_cut_and_the_report_repeats_it(nac):
    geometry = s3.build(nac)
    assert render_structure(geometry, size=200).report.cut == {"atoms": 0, "neighbours": 0, "segments": 0, "polyhedra": 0, "bonds": 0}
    from rietx.viz import keep, select
    species = geometry["sites"][0]["species"]
    some = keep(geometry, select(geometry, species=species))
    whole = keep(some, np.ones(len(some["atoms"]), dtype=bool))
    twice = keep(some, select(some, boundary=False))
    first = render_structure(some, size=200).report.cut
    assert first["bonds"] > 0
    # a cut that loses nothing adds nothing, and counts run over successive cuts
    assert render_structure(whole, size=200).report.cut == first
    both = render_structure(twice, size=200).report.cut
    assert both["bonds"] >= first["bonds"] and both["polyhedra"] >= first["polyhedra"]
    assert render_structure(twice, size=200).report.note == twice.get("note", "")


# ----------------------------------------------------------------------
# a cell past the atom cap (#665)
# ----------------------------------------------------------------------

@pytest.fixture(scope="module")
def hkust():
    """HKUST-1, Fm-3m at a = 26.27 Å: 648 atoms in the cell with its face
    copies, past the viewer's 400."""
    return structure_from_cif(str(DATA / "cod_4002052.cif"))


def test_a_trimmed_cell_is_counted_in_the_report(hkust):
    """``build``'s one cell trims to its cap, and the report counts what that
    cost.  It read ``cut {'polyhedra': 0, 'bonds': 0}``, ``dangling_bonds 0``
    and no warning over a picture of broken linkers; only ``note`` said it."""
    geometry = s3.build(hkust)
    assert geometry["n_cell"] == s3.MAX_ATOMS
    assert geometry["cut"] == {"atoms": 248, "neighbours": 96, "segments": 0, "polyhedra": 0}
    fig = render_structure(geometry, size=400)
    _save(fig, "cap_hkust1_trimmed")
    assert fig.report.cut["atoms"] == 248
    # the 96 neighbours outside the cell the cap left no room for: each bond
    # to one is drawn whole and ends on nothing
    assert fig.report.dangling_bonds == 96
    assert any("atom cap" in w and "248" in w and "max_atoms" in w
               for w in fig.report.warnings)
    # keep carries the cap's count through a cut of its own
    inside = keep(geometry, select(geometry, boundary=False))
    assert inside["cut"]["atoms"] == 248 and inside["cut"]["bonds"] > 0
    assert render_structure(inside, size=200).report.cut["atoms"] == 248


def test_polyhedra_the_cap_turned_away_are_a_warning(nac):
    """NAC's 90 atoms fit under 175, and some of its polyhedra's ligands do not."""
    small = s3.build(nac, max_atoms=175)
    assert small["cut"]["atoms"] == 0 and small["polyhedra_dropped"]
    warnings = render_structure(small, size=200).report.warnings
    n = len(small["polyhedra_dropped"])
    assert any(f"{n} coordination polyhedra" in w and "max_atoms" in w for w in warnings)


def test_a_cell_past_the_cap_raises_and_names_its_count(hkust):
    """From a structure the cell is drawn whole or not at all, the rule
    ``build(extent=...)`` keeps for a block."""
    with pytest.raises(ValueError, match="648 atoms.*max_atoms=400.*max_atoms=648"):
        render_structure(hkust, size=100)
    with pytest.raises(ValueError, match="max_atoms=647"):
        render_structure(hkust, size=100, max_atoms=647)


def test_a_cell_drawn_whole_has_no_stubs_and_replays(hkust):
    fig = render_structure(hkust, size=400, max_atoms=648)
    _save(fig, "cap_hkust1_whole")
    assert fig.report.cut == {"atoms": 0, "neighbours": 0, "segments": 0, "polyhedra": 0, "bonds": 0}
    assert fig.report.dangling_bonds == 0 and fig.report.warnings == []
    # the cap bounds the cell's own atoms; its bonded neighbours are drawn past it
    assert len(fig.atoms) > 648
    assert sum(not a["boundary"] for a in fig.atoms) == sum(
        s["multiplicity"] for s in s3.build(hkust, max_atoms=648)["sites"])
    assert fig.recipe["max_atoms"] == 648
    again = render_structure(hkust, **json.loads(json.dumps(fig.recipe)))
    assert np.array_equal(again.image, fig.image)


@pytest.mark.parametrize("value", [0, -5, 2.5, True, "648"])
def test_max_atoms_is_a_positive_whole_number(nac, value):
    with pytest.raises(ValueError, match="max_atoms"):
        render_structure(nac, size=100, max_atoms=value)


def test_max_atoms_is_refused_with_a_dict(nac):
    with pytest.raises(ValueError, match="max_atoms"):
        render_structure(s3.build(nac), size=100, max_atoms=1000)


def test_a_flat_ellipsoid_is_a_warning():
    geo = s3.build(_monoclinic(aniso=AnisoU.from_values([0.02, -0.01, -0.01, 0.0, 0.0, 0.0])))
    flat = render_structure(geo, mode="ellipsoid", size=200)
    assert any("C1" in w and "flat" in w for w in flat.report.warnings)
    assert render_structure(geo, mode="ball", size=200).report.warnings == []


def test_the_search_is_deterministic_and_returns_what_it_drew(nac):
    geometry = s3.build(nac)
    one = render_structure(geometry, view="auto", size=300)
    two = render_structure(geometry, view="auto", size=300)
    assert one.candidates == two.candidates and np.array_equal(one.image, two.image)
    assert len(one.candidates) == rp.N_CANDIDATES
    best = one.candidates[0]
    # the first candidate is the picture, and each is a view to pass back
    assert np.array_equal(render_structure(geometry, view=best["view"], size=300).image,
                          one.image)
    ranked = [(c["hidden"], c["empty"]) for c in one.candidates]
    assert ranked == sorted(ranked)
    assert render_structure(geometry, size=300).candidates == []
    with pytest.raises(ValueError, match="needs the scene"):
        views.resolve(geometry, "auto")


def test_of_a_direction_and_its_opposite_the_plainer_is_tried_first():
    """The two leave the same share empty and often hide the same atoms, so the
    order decides: fewer minus signs, then the first index positive."""
    order = [tuple(d) for d in rp.directions()]
    assert len(order) == 98 and order[:3] == [(0, 0, 1), (0, 1, 0), (1, 0, 0)]
    for k, d in enumerate(order):
        minus, other = sum(x < 0 for x in d), sum(x > 0 for x in d)
        plainer = minus < other or (minus == other and next(x for x in d if x) > 0)
        assert (order.index(tuple(-x for x in d)) > k) == plainer, d


@pytest.mark.parametrize("row", MEASURED, ids=[row["name"] for row in MEASURED])
def test_auto_never_hides_more_than_the_opening_view(row):
    """The search includes the opening view, and reads the numbers the report
    reads, so this is exact and not a tolerance."""
    geometry = s3.build(measured(row))
    opening = render_structure(geometry, view="opening", size=256)
    auto = render_structure(geometry, view="auto", size=256)
    assert auto.report.hidden <= opening.report.hidden
    assert auto.report.hidden == auto.candidates[0]["hidden"]


@pytest.mark.parametrize("kw", [
    {}, {"view": "auto"}, {"view": [1, 1, 0], "up": [0, 0, 1], "turn": "20x,-10y"},
    {"view": {"hkl": (1, 0, 0)}, "size": (300, 200), "background": (0.9, 0.9, 0.5)},
    {"mode": "ellipsoid", "hidden": "Na", "polyhedra": False, "supersample": 1},
    {"atom_labels": True, "outline": True, "background": None, "exaggeration": 1.5},
    {"stick": 0.5, "outline": True}, {"ambient_occlusion": True, "size": 160}])
def test_the_recipe_draws_the_same_picture_through_json(nac, kw):
    geometry = s3.build(nac)
    kw = dict(kw)
    fig = render_structure(geometry, size=kw.pop("size", 300), **kw)
    recipe = json.loads(json.dumps(fig.recipe))
    again = render_structure(geometry, **recipe)
    assert np.array_equal(again.image, fig.image)
    assert again.recipe == fig.recipe and again.report == fig.report
    assert "path" not in fig.recipe


@pytest.mark.parametrize("kw", [{"phase": 1}, {"mode": "ellipsoid", "probability": 0.9},
                                {"bond_tolerance": 0.05, "polyhedra": False}])
def test_the_recipe_redraws_from_a_structure_what_its_arguments_built(nac, kw):
    """From a structure, the phase and the geometry's two knobs are in the
    call; left out, the recipe drew phase 0 at the defaults.  Rutile's sticks
    all lie inside its octahedra, so the bond knob shows with them off."""
    rutile = _rutile()
    two = Structure(phases=[rutile.phases[0], nac.phases[0]])
    fig = render_structure(two, size=200, **kw)
    # the argument matters: without it the picture is another
    plain = render_structure(two, size=200, mode=kw.get("mode", "ball"),
                             polyhedra=kw.get("polyhedra"))
    assert not np.array_equal(plain.image, fig.image)
    again = render_structure(two, **json.loads(json.dumps(fig.recipe)))
    assert np.array_equal(again.image, fig.image)


def test_the_automatic_view_beside_the_opening_view():
    """The pictures the WP asks for, in tests/output/figure3d."""
    for name, geometry in (("rutile", s3.build(_rutile())),
                           ("fluorapatite", s3.build(structure_from_cif(
                               str(DATA / "fluorapatite.cif")))),
                           ("nac", s3.build(structure_from_cif(
                               str(DATA / "cod_1000236.cif"), aniso=True)))):
        opening = render_structure(geometry, view="opening", size=500)
        auto = render_structure(geometry, view="auto", size=500)
        _save(opening, f"report_{name}_opening")
        _save(auto, f"report_{name}_auto")
        assert auto.report.hidden <= opening.report.hidden


def test_hidden_may_be_a_generator_and_the_recipe_keeps_it(nac):
    """``hidden=`` read once for the recipe must still reach ``_species``."""
    listed = render_structure(nac, size=200, hidden=["Na"])
    lazy = render_structure(nac, size=200, hidden=(x for x in ["Na"]))
    assert lazy.recipe["hidden"] == ["Na"]
    assert len(lazy.atoms) == len(listed.atoms)
    assert np.array_equal(lazy.image, listed.image)


@pytest.mark.parametrize("kw, words", [({"turn": "30q"}, "turn term"),
                                       ({"up": "zzz"}, "unknown direction")])
def test_auto_names_a_bad_up_or_turn_as_the_plain_view_does(nac, kw, words):
    with pytest.raises(ValueError, match=words):
        render_structure(nac, view="auto", size=200, **kw)


# ----------------------------------------------------------------------
# the frame has a switch (WP-1533)
# ----------------------------------------------------------------------

def test_a_figure_without_its_frame_is_fitted_to_the_atoms(hkust):
    """Trial 1 of the promo take cut a 22 Å sphere from HKUST-1's 26 Å cell,
    and it drew at about a third of the frame until the script cleared
    ``edges`` by hand."""
    from rietx.viz import sphere

    g = s3.build(hkust, max_atoms=1000)
    middle = np.asarray(g["lattice"], dtype=np.float64).sum(axis=0) / 2
    ball = keep(g, sphere(g, middle.tolist(), 11.0))
    framed = render_structure(ball, size=400)
    bare = render_structure(ball, size=400, cell=False)
    _save(framed, "cell_hkust1_sphere_framed")
    _save(bare, "cell_hkust1_sphere_bare")
    accent = np.asarray(sc.rgb(TOKENS["light"]["--accent"])) * 255

    def ink(img):
        return (np.abs(img[..., :3].astype(float) - accent).max(-1) < 10).sum()

    assert ink(framed.image) > 200 and ink(bare.image) == 0
    assert bare.letters == [] and framed.letters
    # 8.5 against 16.4 px/Å, measured: the sphere fills the frame without its cell
    assert bare.pixels_per_angstrom > 1.8 * framed.pixels_per_angstrom
    assert bare.report.empty < framed.report.empty
    assert bare.recipe["cell"] is False
    again = render_structure(ball, **bare.recipe)
    assert np.array_equal(again.image, bare.image)


# ----------------------------------------------------------------------
# the stick has a width argument (WP-1533)
# ----------------------------------------------------------------------

def test_stick_one_is_the_default_bit_for_bit():
    molecule = _paracetamol()
    for mode in ("ball", "ellipsoid"):
        plain = render_structure(molecule, mode=mode, size=300, axis_labels=False)
        ones = render_structure(molecule, mode=mode, size=300, axis_labels=False, stick=1.0)
        assert np.array_equal(ones.image, plain.image)
        assert plain.recipe["stick"] == 1.0


def test_a_thinner_stick_halves_the_radius_and_replays():
    """At 100 K paracetamol's 50 % ellipsoids are small, and the promo take
    set ``scene.STICK_OF_SEMI_AXIS = 0.25`` by hand to thin the sticks, which
    a recipe could not carry.  ``stick=0.5`` is that setting."""
    molecule = _paracetamol()
    # 0.0723 Å against 0.0361 Å, measured: half the smallest drawn semi-axis
    # (0.1445 Å), and then half of that
    assert sc.stick_radius(molecule, "ellipsoid") == pytest.approx(0.07227, abs=1e-5)
    assert sc.stick_radius(molecule, "ellipsoid", stick=0.5) == (
        0.5 * sc.stick_radius(molecule, "ellipsoid"))
    assert sc.stick_radius(molecule, "ball", stick=0.5) == 0.5 * sc.STICK_RADIUS
    thick = render_structure(molecule, mode="ellipsoid", size=600, axis_labels=False)
    thin = render_structure(molecule, mode="ellipsoid", size=600, axis_labels=False,
                            stick=0.5)
    _save(thick, "stick_paracetamol_ellipsoid_1")
    _save(thin, "stick_paracetamol_ellipsoid_0.5")
    # the atoms and the frame are the same, so every pixel lost is a stick's
    assert thin.pixels_per_angstrom == thick.pixels_per_angstrom
    assert thin.atoms == thick.atoms

    def inked(img):
        return int((img[..., :3] != 255).any(-1).sum())

    assert inked(thin.image) < inked(thick.image)
    assert thin.recipe["stick"] == 0.5
    again = render_structure(molecule, **json.loads(json.dumps(thin.recipe)))
    assert np.array_equal(again.image, thin.image) and again.report == thin.report


@pytest.mark.parametrize("value", [0, -0.5, float("nan"), float("inf"), True, "0.5"])
def test_stick_is_a_positive_finite_number(value):
    with pytest.raises(ValueError, match="stick"):
        render_structure(_paracetamol(), size=100, stick=value)


# ----------------------------------------------------------------------
# an axis view stacks a site behind itself, and the report says so (WP-1533)
# ----------------------------------------------------------------------

def test_an_axis_view_stacks_rather_than_hides(hkust, nac):
    """The skill's rule sent an agent asked for an axis view to ``auto``,
    because ``hidden`` counts an atom behind a copy of its own site.  Down a
    cell axis that is the projection, and the copy in front draws it."""
    ybco = structure_from_cif(str(DATA / "cod_9007744.cif"))
    down_b = render_structure(ybco, view="b", size=400)
    assert down_b.report.hidden == down_b.report.stacked == 1.0
    down_a = render_structure(hkust, view="a", size=400, max_atoms=1000)
    _save(down_a, "stacked_hkust1_down_a")
    assert down_a.report.hidden > 0.5
    assert down_a.report.stacked == pytest.approx(down_a.report.hidden)
    # an oblique view of NAC hides atoms behind other sites: occlusion, not stacking
    opening = render_structure(nac, size=400)
    assert 0.0 <= opening.report.stacked < opening.report.hidden
    for fig in (down_b, down_a, opening):
        assert 0.0 <= fig.report.stacked <= fig.report.hidden


def test_an_ellipsoid_figure_counts_the_sites_it_drew_as_spheres():
    """#1056: a CIF read with the default ``aniso=False`` draws spheres, and the
    report says how many; the file's nine hydrogens stay spheres either way."""
    path = str(DATA / "cod_2104364.cif")
    default = render_structure(structure_from_cif(path), mode="ellipsoid", size=200)
    kept = render_structure(structure_from_cif(path, aniso=True), mode="ellipsoid", size=200)
    ball = render_structure(structure_from_cif(path), mode="ball", size=200)
    pattern = r"^Drawn as spheres for want of an anisotropic displacement: (\d+) of (\d+) sites"
    counts = [re.match(pattern, w).groups() for r in (default, kept) for w in r.report.warnings]
    assert counts == [("20", "20"), ("9", "20")]
    assert ball.report.warnings == []


def test_the_reader_counts_the_tensors_it_collapses():
    path = str(DATA / "cod_2104364.cif")
    said: list = []
    collapsed = structure_from_cif(path, diagnostics=said)
    (d,) = [d for d in said if d.code == "CIF_ANISO_COLLAPSED"]
    assert d.level == "info" and "11 sites carry U_ij" in d.message and len(d.where) == 11
    assert all(a.aniso is None for a in collapsed.phases[0].atoms
               if f"phases.0.atoms.{a.label}" in d.where)
    kept: list = []
    structure_from_cif(path, aniso=True, diagnostics=kept)
    assert not [d for d in kept if d.code == "CIF_ANISO_COLLAPSED"]


# ----------------------------------------------------------------------
# a figure cropped to its ink, and the polyhedra's colours (WP-1468, from WP-1533)
# ----------------------------------------------------------------------

def _margins(image: np.ndarray) -> list[int]:
    """The empty columns left and right and rows above and below the ink."""
    ink = image[..., 3] > 0
    rows, cols = np.flatnonzero(ink.any(1)), np.flatnonzero(ink.any(0))
    h, w = ink.shape
    return [int(cols[0]), int(w - 1 - cols[-1]), int(rows[0]), int(h - 1 - rows[-1])]


def test_pad_zero_crops_to_the_ink_and_keeps_every_map():
    """All six of the second promo take's scripts cropped ``fig.image`` to its
    alpha by hand and then shifted every anchor they read.  ``pad=0`` fits the
    frame to the ink instead, so ``to_px``, ``atoms`` and the recipe stay
    right.  YBa₂Cu₃O₇ without its cell at 1000 px: 35 and 53 px of margin at
    the default, 3 at ``pad=0`` (a line's half-width and a pixel, measured)."""
    g = s3.build(structure_from_cif(str(DATA / "cod_9007744.cif")))
    loose = render_structure(g, view=[4, 1, 0], size=1000, cell=False, background=None)
    tight = render_structure(g, view=[4, 1, 0], size=1000, cell=False, background=None, pad=0)
    _save(tight, "pad_ybco_0")
    assert loose.recipe["pad"] == render.FIT_PAD and tight.recipe["pad"] == 0
    assert min(_margins(loose.image)) > 30 and max(_margins(tight.image)) <= 4
    assert max(tight.image.shape[:2]) == max(loose.image.shape[:2]) == 1000
    assert tight.pixels_per_angstrom > 1.1 * loose.pixels_per_angstrom
    pos = np.array([g["atoms"][a["index"]]["pos"] for a in tight.atoms])
    xy = np.array([[a["x"], a["y"]] for a in tight.atoms])
    assert np.allclose(tight.to_px(pos), xy, atol=1e-9)
    again = render_structure(g, **json.loads(json.dumps(tight.recipe)))
    assert np.array_equal(again.image, tight.image)
    default = render_structure(g, view=[4, 1, 0], size=1000, cell=False, background=None,
                               pad=render.FIT_PAD)
    assert np.array_equal(default.image, loose.image)


@pytest.mark.parametrize("value", [-0.1, 0.5, float("nan"), True, "0"])
def test_pad_is_a_share_below_one_half(nac, value):
    with pytest.raises(ValueError, match="pad"):
        render_structure(nac, size=100, pad=value)


def test_the_polyhedron_palette_is_what_the_faces_were_drawn_in(nac):
    """The take-2 scripts drew a polyhedron's legend swatch from
    ``g["sites"]`` by element, guessing which site centred which formula."""
    g = s3.build(nac)
    fig = render_structure(g, size=200)
    drawn = {sc.polyhedron_formula(g, g["polyhedra"][f["index"]])
             for f in sc.build_scene(g, polyhedra=sc.shown_polyhedra(g, True))["faces"]}
    assert set(fig.polyhedron_palette) == drawn and drawn
    for formula, colour in fig.polyhedron_palette.items():
        centres = {g["sites"][p["site"]]["color"] for p in g["polyhedra"]
                   if sc.polyhedron_formula(g, p) == formula}
        assert centres == {colour}
    assert render_structure(g, size=200, polyhedra=False).polyhedron_palette == {}
    off = next(iter(fig.polyhedron_palette))
    assert off not in render_structure(g, size=200, polyhedra={off: False}).polyhedron_palette
    # one polyhedron recoloured: its formula appears a second time
    centre = next(p["center"] for p in g["polyhedra"]
                  if sc.polyhedron_formula(g, p) == off)
    mask = np.zeros(len(g["atoms"]), dtype=bool)
    mask[centre] = True
    part = render_structure(recolour(g, mask, "#ff0000"), size=200)
    assert part.polyhedron_palette[f"{off} (recoloured)"] == "#ff0000"
    assert part.polyhedron_palette[off] == fig.polyhedron_palette[off]


def test_carbon_is_lighter_on_a_dark_ground_only(monkeypatch):
    """Ruled by the maintainer 2026-11-02 (WP-1468): C draws #666666 on a dark
    ground, 3.18:1 against the GUI's #151515 where #383838 read at 1.56:1,
    and the light picture is untouched.  Only a site still in its CPK colour
    moves; a colour the caller chose, even CPK's own hex, stays theirs."""
    def carbon(fig):
        return {fig.palette[k] for k in fig.palette if k.startswith("C")}

    assert s3.DARK_GROUND == {"C": "#666666"}
    molecule = _paracetamol()
    # the payload carries the server's answer, which the GUI's dark theme reads
    assert {s.get("dark_color") for s in molecule["sites"] if s["element"] == "C"} == {"#666666"}
    assert all("dark_color" not in s for s in molecule["sites"] if s["element"] != "C")
    dark = render_structure(molecule, size=200, background="#151515")
    light = render_structure(molecule, size=200)
    _save(dark, "dark_ground_paracetamol_C")
    assert carbon(dark) == {"#666666"} and carbon(light) == {s3._CPK["C"]}
    assert carbon(render_structure(molecule, size=200, background="black")) == {"#666666"}
    monkeypatch.setattr(s3, "DARK_GROUND", {})
    assert np.array_equal(render_structure(molecule, size=200).image, light.image)
    assert not np.array_equal(
        render_structure(molecule, size=200, background="#151515").image, dark.image)
    monkeypatch.undo()
    for colour in ("#383839", s3._CPK["C"]):  # a recolour to CPK's own hex included
        chosen = recolour(molecule, select(molecule, element="C"), colour)
        assert all("dark_color" not in s for s in chosen["sites"] if s.get("recoloured"))
        kept = render_structure(chosen, size=200, background="#151515")
        assert carbon(kept) == {colour}
    # a dark-ground colour that would collide with another in the phase is not used
    monkeypatch.setattr(s3, "DARK_GROUND", {"C": s3._CPK["N"]})
    assert s3.dark_ground_colours(molecule["sites"]) == {}
    clash = render_structure(molecule, size=200, background="#151515")
    assert carbon(clash) == {s3._CPK["C"]}


# ----------------------------------------------------------------------
# ambient occlusion (WP-1538)
# ----------------------------------------------------------------------

def _sphere(index: int, pos, r: float) -> dict:
    return {"index": index, "pos": list(pos), "shape": [r, 0, 0, 0, r, 0, 0, 0, r],
            "inverse": [1 / r, 0, 0, 0, 1 / r, 0, 0, 0, 1 / r], "color": [0.6, 0.6, 0.6],
            "rings": False}


def _balls(*balls) -> dict:
    """A scene of spheres alone, centred on the origin, 4 Å its reach."""
    return {"atoms": list(balls), "halves": [], "lines": [], "faces": [], "labels": [],
            "center": [0.0, 0.0, 0.0], "radius": 4.0, "depth": 4.0}


def _sphere_points(n: int = 4000) -> np.ndarray:
    rng = np.random.default_rng(1538)
    v = rng.normal(size=(n, 3))
    return v / np.linalg.norm(v, axis=1)[:, None]


def test_the_occlusion_directions_cover_the_sphere_evenly():
    """D2's Fibonacci lattice: unit vectors, summing to nearly nothing, and
    every point of the sphere within 20° of one of them."""
    d = raster.occlusion_directions()
    assert d.shape == (raster.OCCLUSION_DIRECTIONS, 3)
    assert np.allclose(np.linalg.norm(d, axis=1), 1.0)
    assert np.linalg.norm(d.sum(axis=0)) < 0.05 * len(d)
    nearest = np.degrees(np.arccos(np.clip((_sphere_points() @ d.T).max(axis=1), -1, 1)))
    assert nearest.max() < 20.0
    for k in range(len(d)):
        basis = raster._light_basis(d[k])
        assert np.allclose(basis @ basis.T, np.eye(3)) and np.linalg.det(basis) > 0
        assert np.array_equal(basis[2], d[k])


def test_an_isolated_atom_is_unoccluded_everywhere():
    """A convex surface shadows only points facing away from the light, which
    weigh nothing, so the share is 1 up to the texel's grazing error."""
    n = _sphere_points()
    maps = raster.occlusion_maps(_balls(_sphere(0, (0, 0, 0), 1.0)))
    share = raster.occlusion(maps, n, n)
    assert share.min() > 0.98 and share.mean() > 0.999


def test_a_point_between_two_touching_atoms_is_darker_than_either_far_side():
    n = _sphere_points()
    maps = raster.occlusion_maps(_balls(_sphere(0, (-1, 0, 0), 1.0), _sphere(1, (1, 0, 0), 1.0)))
    share = raster.occlusion(maps, n + [-1.0, 0.0, 0.0], n)
    near, far = share[n[:, 0] > 0.9], share[n[:, 0] < -0.9]
    assert near.mean() < 0.5 < 0.99 < far.mean()
    # the darkening falls off from the contact: the side facing it is darker
    # than the side across from it, and the ring round the axis in between
    side = share[np.abs(n[:, 0]) < 0.1]
    assert near.mean() < side.mean() < far.mean()


def test_a_stick_casts_occlusion_on_an_atom_above_it():
    """Bond halves go into the depth maps too (``_depths``' half branch): two
    balls joined by a stick, and a third ball 0.2 Å above the stick, whose
    underside the stick darkens and whose top it leaves alone."""
    n = _sphere_points()
    ends = [_sphere(0, (-2, 0, 0), 0.5), _sphere(1, (2, 0, 0), 0.5)]
    top = _sphere(2, (0, 0, 1.0), 0.5)
    stick = [{"bond": 0, "from": [-2.0, 0.0, 0.0], "to": [0.0, 0.0, 0.0], "radius": 0.3,
              "color": [0.6, 0.6, 0.6]},
             {"bond": 0, "from": [2.0, 0.0, 0.0], "to": [0.0, 0.0, 0.0], "radius": 0.3,
              "color": [0.6, 0.6, 0.6]}]
    bare = _balls(*ends, top)
    joined = dict(bare, halves=stick)
    points = n * 0.5 + [0.0, 0.0, 1.0]
    without = raster.occlusion(raster.occlusion_maps(bare), points, n)
    with_stick = raster.occlusion(raster.occlusion_maps(joined), points, n)
    under, over = n[:, 2] < -0.9, n[:, 2] > 0.9
    assert without[under].mean() > 0.9
    assert with_stick[under].mean() < 0.7 * without[under].mean()
    assert np.allclose(with_stick[over], without[over], atol=0.01)


def _traced_share(points, normals, at: int, centres, radii) -> np.ndarray:
    """The unoccluded share by ray casting: each direction's ray from a point
    against every other sphere, with no map, texel or bias."""
    d = raster.occlusion_directions()
    w = np.maximum(normals @ d.T, 0.0)
    lit = np.ones(w.shape, dtype=bool)
    for j, (c, r) in enumerate(zip(centres, radii)):
        if j != at:
            rel = np.asarray(c) - points
            along = rel @ d.T
            miss = (rel * rel).sum(axis=1)[:, None] - along**2
            lit &= ~((along > 0.0) & (miss < r * r))
    return (w * lit).sum(axis=1) / w.sum(axis=1)


@pytest.mark.parametrize("eye", [(0.0, 0.0, 1.0), (0.3, -1.0, 0.45), (-0.8, 0.2, -0.5)],
                         ids=["down-c", "oblique", "from-behind"])
def test_the_shading_stays_on_the_side_that_faces_the_neighbour_in_any_view(eye):
    """The picture's darkening against shares ray cast in the structure's
    frame, for three spheres with no symmetry between them.  A point or normal
    left in the view's frame, a map read upside down or a bias of ten times
    the shipped one darkens the wrong side or too little of the right one, and
    without this row only the browser test, which CI skips, saw any of them."""
    centres = [(-0.6, 0.1, -0.2), (0.5, 0.5, 0.1), (0.1, -0.5, 0.75)]
    radii = [0.65, 0.5, 0.45]
    scene = _balls(*(_sphere(k, c, r) for k, (c, r) in enumerate(zip(centres, radii))))
    R = np.asarray(sc.look_from(eye, (0.0, 1.0, 0.0))).reshape(3, 3)
    size, reach = 160, 1.6
    frame = raster.Frame(size, size, -reach, reach, size / (2 * reach), 1.0)
    maps = raster.occlusion_maps(scene)
    plain = raster.draw(scene, R, frame, supersample=1)[..., :3].astype(float)
    lit = raster.draw(scene, R, frame, supersample=1, occlusion=maps)[..., :3].astype(float)
    ids = raster.id_plane(raster.pack_ids(raster.scene_arrays(scene), R), frame).ids
    drops, expected = [], []
    for k, (c, r) in enumerate(zip(centres, radii)):
        iy, ix = np.nonzero(ids == k)
        at = R @ np.asarray(c)
        x = frame.x0 + (ix + 0.5) / frame.ppa - at[0]
        y = frame.y0 - (iy + 0.5) / frame.ppa - at[1]
        n = np.stack([x, y, np.sqrt(np.maximum(r * r - x * x - y * y, 0.0))], axis=1) / r @ R
        share = _traced_share(n * r + c, n, k, centres, radii)
        expected.append(0.6 * sc.LOOK["ambient"] * 255 * (1.0 - share))
        drops.append((plain - lit)[iy, ix, 0])
    drops, expected = np.concatenate(drops), np.concatenate(expected)
    shaded = (drops > 2.0) | (expected > 2.0)
    assert shaded.sum() > 500 and expected.max() > 8.0    # there is something to misplace
    off = np.abs(drops - expected)[shaded].mean() / expected[shaded].mean()
    assert off < 0.06, off                # 0.037-0.048 on the three views


def test_occlusion_scales_the_ambient_term_and_leaves_the_key_light():
    """D3: ``base·(ambient·A + diffuse·d) + specular``; A = 1 is the plain
    shade to the bit and A = 0 removes ambient light alone."""
    look = raster._pack({"atoms": [], "halves": [], "lines": [], "faces": []},
                        np.eye(3), raster.Frame(1, 1, 0.0, 0.0, 1.0, 1.0), 1)["look"]
    n = _sphere_points(200)
    base = np.array([0.3, 0.5, 0.7])
    plain = raster._shade(base, n[:, 0], n[:, 1], n[:, 2], look)
    one = raster._shade(base, n[:, 0], n[:, 1], n[:, 2], look, np.ones(len(n)))
    zero = raster._shade(base, n[:, 0], n[:, 1], n[:, 2], look, np.zeros(len(n)))
    assert np.array_equal(plain, one)
    assert np.allclose(plain - zero, base * sc.LOOK["ambient"])


def test_ambient_occlusion_darkens_both_modes_and_is_off_by_default(nac):
    """Off by default, refused unless a bool, and on it only darkens, in both
    modes: the sticks a small ellipsoid meets shade it too, so ellipsoid mode
    loses about 0.6 of what ball mode does on its atoms, not the filing's
    atoms-only 1-3 % (``docs/wp/1538-measure/results.txt``)."""
    with pytest.raises(ValueError, match="ambient_occlusion"):
        render_structure(nac, size=100, ambient_occlusion="yes")
    darkening = {}
    for mode in ("ball", "ellipsoid"):
        plain = render_structure(nac, mode=mode, size=320)
        lit = render_structure(nac, mode=mode, size=320, ambient_occlusion=True)
        assert lit.recipe["ambient_occlusion"] and not plain.recipe["ambient_occlusion"]
        _save(lit, f"ambient_occlusion_{mode}")
        ink = plain.image[..., :3].astype(float).sum(axis=2) < 3 * 250
        drop = (plain.image[..., :3].astype(float) - lit.image[..., :3])[ink]
        assert (drop >= -1).all()                    # it only darkens
        darkening[mode] = float(drop.mean())
    assert darkening["ball"] > 3.0 and darkening["ellipsoid"] > 1.0, darkening


# ----------------------------------------------------------------------
# the scene for a ray tracer: POV-Ray and glTF (WP-1537)
# ----------------------------------------------------------------------

POV_CASE = DATA / "figure3d_one_ellipsoid.pov"
_NUMBER = re.compile(r"-?\d+(?:\.\d+)?(?:e[-+]?\d+)?")


def _pov_numbers(text: str) -> list[float]:
    return [float(x) for x in _NUMBER.findall(text)]


def _pov_matrix(text: str) -> tuple[np.ndarray, np.ndarray]:
    """A POV-Ray ``matrix <...>`` read as POV-Ray reads it: the images of x,
    y and z in turn, so the 3×3 that maps a column vector has them as columns."""
    n = _pov_numbers(text)
    assert len(n) == 12, text
    return np.array(n[:9]).reshape(3, 3).T, np.array(n[9:])


def _pov_atoms(text: str) -> list[tuple[np.ndarray, np.ndarray]]:
    return [_pov_matrix(m) for m in re.findall(
        r"sphere \{ 0, 1  // atom \d+\n.*?\n\s+(matrix <[^>]*>)", text, re.S)]


def _pov_camera(text: str) -> dict:
    block = re.search(r"camera \{(.*?)\n\}", text, re.S).group(1)
    out = {}
    for key in ("location", "direction", "right", "up"):
        out[key] = np.array(_pov_numbers(re.search(rf"{key} (<[^>]*>)", block).group(1)))
    return out


def _glb(data: bytes) -> tuple[dict, bytes]:
    """A GLB read by the container's own rules: header, then a JSON chunk and
    a BIN chunk, each 4-byte aligned, the lengths adding up to the file."""
    magic, version, total = struct.unpack_from("<III", data, 0)
    assert (magic, version, total) == (0x46546C67, 2, len(data))
    n_json, kind = struct.unpack_from("<II", data, 12)
    assert kind == 0x4E4F534A and n_json % 4 == 0
    doc = json.loads(data[20:20 + n_json])
    n_bin, kind = struct.unpack_from("<II", data, 20 + n_json)
    assert kind == 0x004E4942 and n_bin % 4 == 0
    assert 28 + n_json + n_bin == len(data)
    binary = data[28 + n_json:]
    assert doc["buffers"] == [{"byteLength": n_bin}]
    return doc, binary


def _accessor(doc: dict, binary: bytes, k: int) -> np.ndarray:
    acc = doc["accessors"][k]
    view = doc["bufferViews"][acc["bufferView"]]
    assert view["byteOffset"] % 4 == 0
    assert view["byteOffset"] + view["byteLength"] <= len(binary)
    dtype, width = {5126: ("<f4", 4), 5125: ("<u4", 4)}[acc["componentType"]]
    per = {"SCALAR": 1, "VEC3": 3}[acc["type"]]
    assert view["byteLength"] == acc["count"] * per * width
    raw = np.frombuffer(binary, dtype=dtype, count=acc["count"] * per,
                        offset=view["byteOffset"] + acc.get("byteOffset", 0))
    return raw.reshape(-1, per) if per > 1 else raw


def _check_glb(doc: dict, binary: bytes) -> None:
    """What the Khronos validator checks first, by hand: accessor bounds, the
    POSITION min/max, unit normals, indices inside their vertex count."""
    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            pos = _accessor(doc, binary, prim["attributes"]["POSITION"])
            acc = doc["accessors"][prim["attributes"]["POSITION"]]
            assert acc["min"] == pos.min(axis=0).tolist()
            assert acc["max"] == pos.max(axis=0).tolist()
            normals = _accessor(doc, binary, prim["attributes"]["NORMAL"])
            assert np.allclose(np.linalg.norm(normals, axis=1), 1.0, atol=1e-6)
            idx = _accessor(doc, binary, prim["indices"])
            assert idx.size % 3 == 0 and idx.max() < len(pos)
            assert 0 <= prim["material"] < len(doc["materials"])
    for node in doc["nodes"]:
        assert "matrix" not in node        # TRS only, so no shear can slip in


def _node_matrix(node: dict) -> np.ndarray:
    from rietx.viz.figure3d import scene3d
    return scene3d.rotation_of(node["rotation"]) * np.asarray(node["scale"])


def test_a_pov_scene_draws_each_atom_where_the_png_did_and_in_its_depth_order(nac, tmp_path):
    """The handedness check, on NAC (I2₁3, chiral).  Each atom's centre is
    taken through RIETX_VIEW and POV-Ray's orthographic camera as POV-Ray
    reads them (left-handed: x right, y up, z into the screen) and lands on
    the PNG's pixel, at the PNG's depth with the sign POV-Ray's frame gives
    it.  Written without the mirror, the picture is NAC's enantiomer: the same
    pixels with every depth reversed, so the depth is what this checks."""
    path = tmp_path / "nac.pov"
    fig = render_structure(nac, mode="ellipsoid", size=300, path=path)
    text = path.read_text(encoding="utf-8")
    view, shift = _pov_matrix(re.search(r"RIETX_VIEW = transform \{ (matrix <[^>]*>)",
                                        text).group(1))
    assert not shift.any()
    assert np.linalg.det(view) == pytest.approx(-1.0)        # the mirror is in it
    cam = _pov_camera(text)
    assert cam["direction"].tolist() == [0.0, 0.0, 1.0]
    width, height = fig.image.shape[1], fig.image.shape[0]
    assert f"+W{width} +H{height}" in text
    atoms = _pov_atoms(text)
    assert len(atoms) == len(fig.atoms)
    depths = np.array([a["depth"] for a in fig.atoms])
    assert np.ptp(depths) > 1.0          # a depth order to get wrong
    for (m, pos), drawn in zip(atoms, fig.atoms):
        p = view @ pos
        u = (p[0] - cam["location"][0]) / cam["right"][0] * width + width / 2
        v = height / 2 - (p[1] - cam["location"][1]) / cam["up"][1] * height
        assert (u, v) == pytest.approx((drawn["x"], drawn["y"]), abs=1e-6)
        assert p[2] == pytest.approx(-drawn["depth"], abs=1e-9)
        assert p[2] > cam["location"][2]          # in front of the camera
    # the key light comes from LOOK's view-space direction, mirrored
    light = re.search(r"light_source \{\n\s+(<[^>]*>).*?point_at (<[^>]*>)", text, re.S)
    toward = np.array(_pov_numbers(light.group(1))) - np.array(_pov_numbers(light.group(2)))
    look = np.asarray(sc.LOOK["light"]) / np.linalg.norm(sc.LOOK["light"])
    assert toward / np.linalg.norm(toward) == pytest.approx(look * [1, 1, -1], abs=1e-9)
    # the frame POV-Ray is told to draw is the PNG's, in Å
    ppa = fig.pixels_per_angstrom
    assert cam["right"][0] == pytest.approx(width / ppa) and cam["up"][1] == pytest.approx(
        height / ppa)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "nac_ellipsoid.pov").write_text(text, encoding="utf-8")
    _save(fig, "nac_ellipsoid_for_pov")


def test_a_pov_atoms_matrix_is_the_shapes_columns(tmp_path):
    """POV-Ray's ``matrix`` lists the images of x, y and z, so it takes M's
    columns; row by row it would draw Mᵀ, a different ellipsoid whenever M is
    not symmetric, as this general monoclinic one is not."""
    geo = _one_atom(_general_ellipsoid())
    shape = np.asarray(sc.build_scene(geo, "ellipsoid")["atoms"][0]["shape"]).reshape(3, 3)
    assert np.abs(shape - shape.T).max() > 1e-3
    path = tmp_path / "one.pov"
    render_structure(geo, mode="ellipsoid", size=64, path=path)
    [(m, pos)] = _pov_atoms(path.read_text(encoding="utf-8"))
    assert np.allclose(m, shape, rtol=0, atol=1e-11)
    assert np.allclose(pos, geo["atoms"][0]["pos"], rtol=0, atol=1e-11)
    rng = np.random.default_rng(1537)
    u = rng.normal(size=(50, 3))
    u /= np.linalg.norm(u, axis=1)[:, None]
    # every point of POV-Ray's unit sphere lands on the ellipsoid the PNG solves
    on = (u @ m.T) @ np.linalg.inv(shape).T
    assert np.allclose(np.linalg.norm(on, axis=1), 1.0, atol=1e-10)


def test_the_pov_text_matches_the_committed_small_case(tmp_path):
    """The whole text, unrendered, against ``tests/data/figure3d_one_ellipsoid.pov``:
    the words exactly, the numbers to 1e-9 (a platform's last bits move them).
    After a deliberate change, regenerate it with the call below and read the diff."""
    path = tmp_path / "one.pov"
    render_structure(_one_atom(_general_ellipsoid()), mode="ellipsoid", size=64, path=path)
    ours, theirs = path.read_text(encoding="utf-8"), POV_CASE.read_text(encoding="utf-8")
    assert _NUMBER.sub("#", ours) == _NUMBER.sub("#", theirs)
    assert np.allclose(_pov_numbers(ours), _pov_numbers(theirs), rtol=1e-9, atol=1e-9)


def test_a_glb_parses_and_its_nodes_are_each_atoms_shape(nac, tmp_path):
    """The container (magic, version, chunk lengths), the validator's first
    checks by hand, each atom's node reproducing its ``shape`` to 1e-12 up to
    the sign of an axis (the ellipsoid and its rings are symmetric under it),
    and the camera: looking down the view's -z with half the frame as its
    magnification."""
    from rietx.viz.figure3d import scene3d
    for mode in ("ball", "ellipsoid"):
        path = tmp_path / f"nac_{mode}.glb"
        fig = render_structure(nac, mode=mode, size=300, path=path)
        doc, binary = _glb(path.read_bytes())
        _check_glb(doc, binary)
        assert {"KHR_lights_punctual", "KHR_materials_unlit"} <= set(doc["extensionsUsed"])
        R = np.asarray(fig.rotation)
        nodes = {n["name"]: n for n in doc["nodes"] if n["name"].startswith("atom ")}
        assert len(nodes) == len(fig.atoms)
        geometry = s3.build(nac)
        scene = sc.build_scene(geometry, mode, polyhedra=sc.shown_polyhedra(
            geometry, mode == "ball", None, [], True))
        for atom in scene["atoms"]:
            node = nodes[f"atom {atom['index']}"]
            m = np.asarray(atom["shape"]).reshape(3, 3)
            got = _node_matrix(node)
            signs = np.sign(np.sum(got * m, axis=0))
            assert np.abs(got * signs - m).max() < 1e-12
            assert np.abs(np.asarray(node["translation"]) - atom["pos"]).max() < 1e-12
        # a bond half's node carries the unit cylinder (y from 0 to 1) from
        # its atom to the bond's middle
        half = scene["halves"][0]
        node = next(n for n in doc["nodes"] if n["name"] == f"bond {half['bond']}")
        ends = [_node_matrix(node) @ y + node["translation"] for y in ([0, 0, 0], [0, 1, 0])]
        assert np.abs(np.array(ends) - [half["from"], half["to"]]).max() < 1e-12
        # every stroke of the letters lies in the camera's plane, on the PNG's pixels
        to_px = np.array([[1, 0, 0], [0, -1, 0]]) * fig.pixels_per_angstrom
        for node in (n for n in doc["nodes"] if n["name"] == "stroke"):
            for y in ([0, 0, 0], [0, 1, 0]):
                v = R @ (_node_matrix(node) @ y + node["translation"])
                px = to_px @ v - to_px @ [fig.origin[0], fig.origin[1], 0]
                assert 0 <= px[0] <= fig.image.shape[1] and 0 <= px[1] <= fig.image.shape[0]
        strokes = [n for n in doc["nodes"] if n["name"] == "stroke"]
        assert strokes and len({round(float((R @ n["translation"])[2]), 9) for n in strokes}) == 1
        # the light shines down its own -z, toward -LOOK['light'] in the view
        light = next(n for n in doc["nodes"] if "extensions" in n)
        shines = R @ -scene3d.rotation_of(light["rotation"])[:, 2]
        look = np.asarray(sc.LOOK["light"]) / np.linalg.norm(sc.LOOK["light"])
        assert np.abs(shines + look).max() < 1e-12
        camera = next(n for n in doc["nodes"] if "camera" in n)
        assert np.abs(scene3d.rotation_of(camera["rotation"]) - R.T).max() < 1e-12
        ortho = doc["cameras"][0]["orthographic"]
        ppa = fig.pixels_per_angstrom
        assert ortho["xmag"] == pytest.approx(fig.image.shape[1] / ppa / 2)
        assert ortho["ymag"] == pytest.approx(fig.image.shape[0] / ppa / 2)
        OUTPUT.mkdir(parents=True, exist_ok=True)
        (OUTPUT / f"nac_{mode}.glb").write_bytes(path.read_bytes())


def test_a_sheared_shape_is_baked_into_its_own_mesh(tmp_path):
    """glTF allows no shear in a node, so an atom whose matrix does not
    decompose carries it in its points: each is ``M·u`` of the unit sphere's."""
    from rietx.viz.figure3d import scene3d
    unit, band, rest = scene3d.ring_sphere()
    for last in (0.1, -0.1):             # a mirroring matrix is folded, not drawn inside out
        geo = _one_atom(_general_ellipsoid())
        geo["atoms"] = [dict(geo["atoms"][0], ellipsoid=[[0.2, 0.08, 0.0], [0.0, 0.15, 0.0],
                                                         [0.0, 0.0, last]])]
        shape = np.asarray(sc.build_scene(geo, "ellipsoid")["atoms"][0]["shape"]).reshape(3, 3)
        assert scene3d.trs(shape) is None
        path = tmp_path / "sheared.glb"
        render_structure(geo, mode="ellipsoid", size=64, path=path)
        doc, binary = _glb(path.read_bytes())
        _check_glb(doc, binary)
        [node] = [n for n in doc["nodes"] if n["name"].startswith("atom ")]
        assert "rotation" not in node and "scale" not in node
        prims = doc["meshes"][node["mesh"]]["primitives"]
        pts = _accessor(doc, binary, prims[0]["attributes"]["POSITION"])
        folded = shape if last > 0 else shape @ np.diag([-1.0, 1.0, 1.0])
        assert np.abs(pts - unit @ folded.T).max() < 1e-6       # float32
        for prim in prims:
            tri = pts[_accessor(doc, binary, prim["indices"]).reshape(-1, 3)].astype(float)
            n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            assert (np.einsum("ij,ij->i", n, tri.sum(axis=1)) > 0).all()


def test_the_ringed_sphere_lays_its_triangles_on_the_rings_edges():
    """The band is where the smallest unit-frame coordinate is under
    ``ring_width``, the shader's rule: every band triangle lies inside it and
    every other triangle outside, and the two cover the sphere."""
    from rietx.viz.figure3d import scene3d
    points, band, rest = scene3d.ring_sphere()
    w = sc.LOOK["ring_width"]
    assert np.allclose(np.linalg.norm(points, axis=1), 1.0, atol=1e-15)

    def least(tris):
        corners = points[np.asarray(tris)]
        return np.abs(corners).min(axis=2).max(axis=1), np.abs(corners).min(axis=2).min(axis=1)

    hi, _ = least(band)
    _, lo = least(rest)
    assert hi.max() <= w + 1e-12 and lo.min() >= w - 1e-12
    corners = points[np.asarray(band + rest)]
    area = 0.5 * np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0],
                                         corners[:, 2] - corners[:, 0]), axis=1).sum()
    assert area == pytest.approx(4 * np.pi, rel=0.01)
    # wound outward, as glTF's front faces are
    n = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    assert (np.einsum("ij,ij->i", n, corners.sum(axis=1)) > 0).all()


@pytest.mark.parametrize("suffix", [".pov", ".glb"])
@pytest.mark.parametrize("kw", [{"outline": True}, {"depth_cue": True}, {"supersample": 4},
                                {"supersample": 1}, {"dpi": 600}, {"title": "NAC"},
                                {"ambient_occlusion": True}])
def test_a_png_only_switch_is_refused_with_a_scene(nac, tmp_path, suffix, kw):
    """Every keyword that only changes how the picture is drawn is refused
    with a scene suffix, which would drop it without a word (#1666's review)."""
    path = tmp_path / f"nac{suffix}"
    name = f"{next(iter(kw))}="
    with pytest.raises(ValueError, match=rf"^{name} sets how the picture is drawn, and a "
                                         rf"{re.escape(suffix)} scene does not carry it"):
        render_structure(nac, path=path, **kw)
    assert not path.exists()


def test_ambient_occlusion_is_refused_with_an_svg_and_names_the_png(nac, tmp_path):
    """An .svg is drawn from vector items with no per-pixel darkening, so the
    option would be dropped without a word and the file would disagree with the
    call that wrote it (#1641's review); the default, spelled out, is accepted."""
    path = tmp_path / "nac.svg"
    with pytest.raises(ValueError, match=r"ambient_occlusion=True .*no vector form.*\.png"):
        render_structure(nac, size=64, path=path, ambient_occlusion=True)
    assert not path.exists()
    render_structure(nac, size=64, path=path, ambient_occlusion=False)
    assert path.exists()


def test_the_pov_refusal_of_occlusion_names_the_switch_that_draws_it(nac, tmp_path):
    """POV-Ray's cast shadows are not ambient occlusion.  The scene draws it
    through ``RIETX_RADIOSITY``, which the file is written with off."""
    with pytest.raises(ValueError, match="RIETX_RADIOSITY"):
        render_structure(nac, path=tmp_path / "nac.pov", ambient_occlusion=True)
    with pytest.raises(ValueError, match="Blender's ambient occlusion") as glb:
        render_structure(nac, path=tmp_path / "nac.glb", ambient_occlusion=True)
    assert "POV" not in str(glb.value) and "RIETX" not in str(glb.value)
    path = tmp_path / "plain.pov"
    render_structure(nac, path=path, size=64)
    assert "#declare RIETX_RADIOSITY = off;" in path.read_text(encoding="utf-8")


def test_the_png_only_refusal_names_every_switch_it_refuses(nac, tmp_path):
    with pytest.raises(ValueError, match=r"^outline=, supersample=, dpi= set how the picture"):
        render_structure(nac, path=tmp_path / "nac.glb", outline=True, supersample=3, dpi=600)
    # the defaults, spelled out, are what a scene is written at
    render_structure(nac, size=64, path=tmp_path / "nac.glb", outline=False,
                     depth_cue=False, supersample=2, title=None, dpi=300)
    render_structure(nac, size=64, path=tmp_path / "nac.glb", dpi=None)
    _check_glb(*_glb((tmp_path / "nac.glb").read_bytes()))


@pytest.mark.parametrize("suffix", [".pov", ".glb"])
def test_a_scene_with_nothing_in_it_is_refused(nac, tmp_path, suffix):
    """Every species hidden and the cell left out draws nothing: a .glb of it
    has a zero-byte buffer, which glTF refuses, and a .pov an empty union
    (#1666's review).  The same switches with the cell kept write a scene."""
    species = sorted({site["species"] for site in s3.build(nac)["sites"]})
    path = tmp_path / f"empty{suffix}"
    with pytest.raises(ValueError, match=rf"the scene has nothing in it.*hidden= leaves out "
                                         rf"{re.escape(', '.join(species))}; cell=False "
                                         rf"leaves out the frame"):
        render_structure(nac, hidden=species, cell=False, atom_labels=True, size=64,
                         path=path)
    assert not path.exists()
    # the cell's frame alone is a scene
    render_structure(nac, hidden=species, size=64, path=path)
    if suffix == ".glb":
        doc, binary = _glb(path.read_bytes())
        _check_glb(doc, binary)
        assert doc["buffers"][0]["byteLength"] >= 1
        assert {n["name"] for n in doc["nodes"]} >= {"line", "stroke"}
    else:
        assert "cylinder {" in path.read_text(encoding="utf-8")
    # and the PNG of nothing is still drawn, an empty frame its report counts
    fig = render_structure(nac, hidden=species, cell=False, size=64)
    assert fig.report.empty == 1.0


# ----------------------------------------------------------------------
# WP-1536: the same picture as an SVG
# ----------------------------------------------------------------------

SVG = "{http://www.w3.org/2000/svg}"


def _svg_tree(path: Path):
    import xml.etree.ElementTree as ET
    return ET.parse(path).getroot()


def test_the_svg_ellipse_lies_on_the_rasters_silhouette():
    """Points on the projected ellipse are within half a pixel of the raster's
    own hit test: half a pixel in hits, half a pixel out misses (D2)."""
    geo = _general_ellipsoid()
    scene = sc.build_scene(geo, "ellipsoid")
    R = views.resolve(geo, "opening", None, None)
    frame = raster.Frame(width=400, height=400, x0=-6.0, y0=6.0, ppa=400 / 12.0,
                         px_scale=1.0)
    checked = 0
    for a in scene["atoms"]:
        sv = R @ np.asarray(a["shape"]).reshape(3, 3)
        rx, ry, angle = vector.projected_ellipse(sv, frame.ppa)
        minv = np.asarray(a["inverse"]).reshape(3, 3) @ R.T
        e = minv[:, 2]
        t = np.radians(angle)
        u, v = np.array([np.cos(t), np.sin(t)]), np.array([-np.sin(t), np.cos(t)])
        for phi in np.linspace(0.0, 2 * np.pi, 24, endpoint=False):
            edge = rx * np.cos(phi) * u + ry * np.sin(phi) * v       # image px
            out = edge / np.hypot(*edge)
            for step, inside in ((-0.5, True), (0.5, False)):
                dx, dy = (edge + step * out) / frame.ppa
                q = minv[:, :2] @ np.array([dx, -dy])                # view, y up
                disc = (q @ e) ** 2 - (e @ e) * (q @ q - 1.0)
                assert (disc >= 0.0) == inside, (a["index"], phi, step)
            checked += 1
        assert rx > ry or rx == pytest.approx(ry)
    assert checked >= 24


def _exit(atom, w, r=0.0) -> float:
    """How far from ``atom``'s centre along ``w`` a tube of radius ``r`` comes
    out of it, as the writer asks: 0 where it is never inside."""
    pos = np.asarray(atom["pos"], dtype=np.float64)
    return vector._Solids([atom]).shown(pos, np.asarray(w), 100.0, r)[0][0]


def test_a_trimmed_stick_starts_where_its_rim_leaves_its_atom():
    """A stick is cut where the first point of its rim leaves the ellipsoid,
    so no wedge of background opens between stick and ball (D2): exactly
    √(R² − r²) on a sphere, and on an ellipsoid one rim point on the surface
    with the rest inside."""
    sphere = {"pos": [1.0, 2.0, 3.0], "inverse": sc.invert3([0.5, 0, 0, 0, 0.5, 0, 0, 0, 0.5])}
    w = np.array([0.6, 0.0, 0.8])
    assert _exit(sphere, w, 0.08) == pytest.approx(np.sqrt(0.25 - 0.0064), abs=1e-3)
    assert _exit(sphere, w) == pytest.approx(0.5, abs=1e-12)
    assert _exit(sphere, w, 0.6) == 0.0          # wider than the ball
    geo = s3.build(_rutile())                # an anisotropic Ti, and bonds
    scene = sc.build_scene(geo, "ellipsoid")
    # a half starts at its atom's centre, or at an image of it drawn there
    atoms = {tuple(np.round(a["pos"], 8)): a for a in scene["atoms"]}
    checked = 0
    for h in scene["halves"]:
        own = atoms.get(tuple(np.round(h["from"], 8)))
        if own is None:
            continue
        A, B = np.asarray(h["from"]), np.asarray(h["to"])
        w = (B - A) / np.linalg.norm(B - A)
        r = h["radius"]
        t = _exit(own, w, r)
        assert 0.0 < t < _exit(own, w)
        minv = np.asarray(own["inverse"]).reshape(3, 3)
        e1 = np.cross(w, [1.0, 0.0, 0.0] if abs(w[0]) < 0.9 else [0.0, 1.0, 0.0])
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(w, e1)
        rim = [np.linalg.norm(minv @ (w * t + r * (np.cos(f) * e1 + np.sin(f) * e2)))
               for f in np.linspace(0.0, 2 * np.pi, vector.RIM_SAMPLES, endpoint=False)]
        assert max(rim) == pytest.approx(1.0, abs=1e-9)
        checked += 1
    assert checked
    # and the display list's first piece starts at that point's projection
    frame = raster.Frame(width=400, height=400, x0=-6.0, y0=6.0, ppa=400 / 12.0, px_scale=1.0)
    items = vector.display_list(scene, geo, np.eye(3), frame)
    h = scene["halves"][0]
    own = atoms[tuple(np.round(h["from"], 8))]
    A, B = np.asarray(h["from"]), np.asarray(h["to"])
    w = (B - A) / np.linalg.norm(B - A)
    p = A + w * _exit(own, w, h["radius"])
    want = ((p[0] - frame.x0) * frame.ppa, (frame.y0 - p[1]) * frame.ppa)
    starts = [it["a"] for it in items if it["kind"] == "stick"]
    assert min(np.hypot(s[0] - want[0], s[1] - want[1]) for s in starts) < 1e-6


def test_a_line_ending_at_an_atom_is_trimmed_at_its_surface():
    """A polyhedron edge or cell edge from an atom's centre starts where its
    width leaves the atom's surface, as a stick does, so no piece of it sorts
    in front of the ball it is inside; an end at no atom is left alone."""
    r = 0.5
    m = [r, 0.0, 0.0, 0.0, r, 0.0, 0.0, 0.0, r]
    geo = {"sites": [{"label": "A1"}], "atoms": [{"site": 0}], "bonds": [], "polyhedra": []}
    scene = {"atoms": [{"index": 0, "pos": [0.0, 0.0, 0.0], "shape": m,
                        "inverse": sc.invert3(m), "color": [0.5, 0.5, 0.5], "rings": False}],
             "halves": [], "faces": [], "labels": [],
             "lines": [{"a": [0.0, 0.0, 0.0], "b": [2.0, 0.0, 1.0], "color": [0, 0, 0],
                        "width": sc.EDGE_WIDTH_PX}]}
    frame = raster.Frame(width=300, height=300, x0=-3.0, y0=3.0, ppa=50.0, px_scale=1.0)
    items = vector.display_list(scene, geo, np.eye(3), frame)
    pieces = [it for it in items if it["kind"] == "line"]
    w = np.array([2.0, 0.0, 1.0]) / np.sqrt(5.0)
    half = 0.5 * sc.EDGE_WIDTH_PX / frame.ppa
    t = _exit(scene["atoms"][0], w, half)
    assert t == pytest.approx(np.sqrt(r * r - half * half), abs=1e-3)
    first = min(pieces, key=lambda it: it["a"][0])
    assert first["a"] == pytest.approx((150.0 + w[0] * t * frame.ppa, 150.0), abs=1e-9)
    last = max(pieces, key=lambda it: it["b"][0])
    assert last["b"] == pytest.approx((250.0, 150.0), abs=1e-9)
    ball = next(k for k, it in enumerate(items) if it["kind"] == "atom")
    assert all(items.index(it) > ball for it in pieces)    # all of it in front


def _crossing(sign: float) -> tuple[dict, dict]:
    """1470's crossing fault in its smallest form: a bond seen down z, tilted
    so the half on the right has its mean depth in front of a third ball at
    the origin while its middle passes behind it; ``sign=-1`` turns it round,
    its mean depth behind the ball and its middle in front."""
    def ball(pos, r):
        m = [r, 0.0, 0.0, 0.0, r, 0.0, 0.0, 0.0, r]
        return {"pos": list(pos), "shape": m, "inverse": sc.invert3(m),
                "color": [0.5, 0.5, 0.5], "rings": False}
    mid = (0.0, 0.0, -2.2 * sign)
    ends = [(-2.0, 0.0, mid[2]), (2.0, 0.0, 3.6 * sign)]
    geo = {"sites": [{"label": "A1"}, {"label": "B1"}],
           "atoms": [{"site": 0}, {"site": 0}, {"site": 1}],
           "bonds": [{"i": 0, "j": 1, "a": list(ends[0]), "b": list(ends[1])}],
           "polyhedra": []}
    scene = {"atoms": [{"index": 0, **ball(ends[0], 0.3)}, {"index": 1, **ball(ends[1], 0.3)},
                       {"index": 2, **ball((0.0, 0.0, 0.0), 0.6)}],
             "halves": [{"bond": 0, "from": list(ends[0]), "to": list(mid),
                         "radius": 0.1, "color": [0.9, 0.1, 0.1]},
                        {"bond": 0, "from": list(ends[1]), "to": list(mid),
                         "radius": 0.1, "color": [0.9, 0.1, 0.1]}],
             "lines": [], "faces": [], "labels": []}
    return scene, geo


@pytest.mark.parametrize("sign", [1.0, -1.0], ids=["rising", "falling"])
def test_a_bond_passing_a_third_ball_sorts_piece_by_piece(sign):
    """The crossing fault (WP-1470's ``mpl_baseline.py``) repaired.  The half
    on the right averages in front of the ball while its middle passes behind
    it, so drawn whole it would sort wrong one way or the other; cut, every
    piece over the ball's disc lying wholly behind the ball's centre is drawn
    before it, and every piece wholly in front of its surface after it."""
    scene, geo = _crossing(sign)
    frame = raster.Frame(width=300, height=300, x0=-3.0, y0=3.0, ppa=50.0, px_scale=1.0)
    items = vector.display_list(scene, geo, np.eye(3), frame)
    ball = next(k for k, it in enumerate(items) if it["cls"] == "atom B1")
    right = scene["halves"][1]
    A, B = np.asarray(right["from"]), np.asarray(right["to"])

    def z_at(px_x):                          # the bond's depth at an image x
        x = px_x / frame.ppa + frame.x0
        return A[2] + (B[2] - A[2]) * (x - A[0]) / (B[0] - A[0])

    behind = in_front = 0
    for k, it in enumerate(items):
        if it["kind"] != "stick" or min(it["a"][0], it["b"][0]) < 150.0:
            continue
        xs = [(x - 150.0) / frame.ppa for x in (it["a"][0], it["b"][0])]
        if max(abs(x) for x in xs) >= 0.6:
            continue                         # not wholly over the disc
        zs = [z_at(it["a"][0]), z_at(it["b"][0])]
        surface = [np.sqrt(0.36 - x * x) for x in xs]
        if max(zs) < 0.0:
            assert k < ball
            behind += 1
        elif all(z > s for z, s in zip(zs, surface)):
            assert k > ball
            in_front += 1
    # rising, the middle runs behind the ball; falling, in front of it
    assert (behind if sign > 0 else in_front) >= 2
    # drawn whole, the half's one depth would put all of it on one side
    assert (np.mean([A[2], B[2]]) > 0) == (sign > 0)


def test_the_svg_is_the_pngs_picture_in_shapes(tmp_path, nac):
    """D1, D4, D5: the suffix picks the format, the array is the PNG's, every
    drawn atom is one ellipse classed by its site, and the letters are text."""
    png = render_structure(nac, size=400, path=tmp_path / "nac.png", dpi=300)
    fig = render_structure(nac, size=400, path=tmp_path / "nac.svg", dpi=300)
    assert np.array_equal(fig.image, png.image)
    assert fig.path == str(tmp_path / "nac.svg")
    root = _svg_tree(tmp_path / "nac.svg")
    h, w = fig.image.shape[:2]
    assert root.get("viewBox") == f"0 0 {w} {h}"
    assert root.get("width") == f"{w / 300:.4f}in"
    ellipses = root.findall(f"{SVG}ellipse")
    assert len(ellipses) == len(fig.atoms)
    labels = {a["label"] for a in fig.atoms}
    assert {e.get("class").split()[1] for e in ellipses} == labels
    assert all(e.get("class").split()[0] == "atom" for e in ellipses)
    texts = root.findall(f"{SVG}text")
    assert sorted(t.text for t in texts) == sorted(L["text"] for L in fig.letters)
    for t in texts:
        at = next(L for L in fig.letters if L["text"] == t.text)
        assert float(t.get("x")) == pytest.approx(at["x"], abs=0.01)
        assert float(t.get("y")) == pytest.approx(at["y"], abs=0.01)
        # the stroke font's baseline, where the PNG's letters stand
        assert t.get("dy") == "0.3em"
    assert root.find(f"{SVG}rect").get("class") == "background"
    # every fill url names a gradient the document defines
    ids = {g.get("id") for g in root.iter() if g.tag.endswith("Gradient")}
    used = {re.match(r"url\(#(\w+)\)", e.get("fill")).group(1)
            for e in root.iter() if (e.get("fill") or "").startswith("url(")}
    assert used and used <= ids
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "nac_svg.svg").write_bytes((tmp_path / "nac.svg").read_bytes())
    _save(png, "nac_svg")


@pytest.mark.parametrize("kw", [
    {"mode": "ellipsoid", "background": None, "outline": True},
    {"mode": "ball", "polyhedra": True, "atom_labels": True, "depth_cue": True},
], ids=["ellipsoid", "polyhedra"])
def test_the_svg_carries_every_switch(tmp_path, kw):
    fig = render_structure(_rutile(), size=300, path=tmp_path / "r.svg", **kw)
    root = _svg_tree(tmp_path / "r.svg")
    classes = [e.get("class") or "" for e in root.iter()]
    assert ("background" in classes) == (kw.get("background", "white") is not None)
    if kw["mode"] == "ellipsoid":
        assert any(c.startswith("ring ") for c in classes)
        assert any(c.endswith(" outline") for c in classes)
        assert any(c.startswith("stick ") for c in classes)
    else:
        assert any(c.startswith("face TiO") for c in classes)
        texts = root.findall(f"{SVG}text")
        assert len(texts) == 3 + sum(not a["boundary"] for a in fig.atoms)
        # a site label carries its site's class, as every element of the site does
        sites = {a["label"] for a in fig.atoms}
        named = [t.get("class").split() for t in texts if t.get("class") != "label axis"]
        assert named and all(c[0] == "label" and c[1] in sites for c in named)
        # depth cueing fades the rearmost atom's gradient toward the ground,
        # and the uncued drawing of the same view leaves it alone
        plain = dict(kw, depth_cue=False)
        render_structure(_rutile(), size=300, path=tmp_path / "plain.svg", **plain)
        ground = _hex_rgb(root.find(f"{SVG}rect").get("fill"))
        cued, bare = (_rear_stops(_svg_tree(tmp_path / name)) for name in ("r.svg", "plain.svg"))
        assert np.abs(cued - ground).mean() < np.abs(bare - ground).mean() - 0.05
    _save(fig, f"rutile_svg_{kw['mode']}")
    (OUTPUT / f"rutile_svg_{kw['mode']}.svg").write_bytes((tmp_path / "r.svg").read_bytes())


def _hex_rgb(text: str) -> np.ndarray:
    return np.array([int(text[k:k + 2], 16) / 255 for k in (1, 3, 5)])


def _rear_stops(root) -> np.ndarray:
    """The stop colours of the rearmost atom's gradient: the first ellipse
    drawn, the document being far to near."""
    gid = re.match(r"url\(#(\w+)\)", root.find(f"{SVG}ellipse").get("fill")).group(1)
    grad = next(g for g in root.iter() if g.get("id") == gid)
    return np.array([_hex_rgb(st.get("stop-color")) for st in grad.findall(f"{SVG}stop")])


def _classes(path: Path) -> list[list[str]]:
    return [(e.get("class") or "").split() for e in _svg_tree(path).iter()]


def test_the_svg_draws_each_planar_ring_as_one_polygon(tmp_path, paracetamol_block):
    """``planar_rings=`` reaches the SVG, and a ring is one polygon however
    far its fan's triangles tilt from one another, so it sorts as one shape
    rather than as four pieces each in front of or behind a neighbour."""
    from rietx.viz.figure3d import rings

    render_structure(paracetamol_block, size=240, path=tmp_path / "plain.svg")
    render_structure(paracetamol_block, size=240, path=tmp_path / "rings.svg",
                     planar_rings=True)
    assert not [c for c in _classes(tmp_path / "plain.svg") if c[:2] == ["fill", "ring"]]
    filled = [e for e in _svg_tree(tmp_path / "rings.svg").iter(f"{SVG}polygon")
              if e.get("class").split()[:2] == ["fill", "ring"]]
    found = rings.planar_rings(paracetamol_block)
    assert len(filled) == len(found) > 0
    # translucent as a whole: Preview draws a gradient's fill-opacity wrongly in a PDF
    assert {e.get("opacity") for e in filled} == {str(sc.POLY_ALPHA)}


def test_the_svg_draws_named_faces_and_leaves_hidden_atoms_out(tmp_path, nac):
    """``faces=`` and ``hidden=`` reach the SVG as they reach the PNG: a named
    face is filled polygons classed ``fill face``, and a hidden element's
    sites have no element at all."""
    geometry = s3.build(nac)
    fluorine = {s["label"] for s in geometry["sites"] if s["species"].rstrip("1-") == "F"}
    render_structure(geometry, size=240, path=tmp_path / "plain.svg", polyhedra=False)
    render_structure(geometry, size=240, path=tmp_path / "faced.svg", polyhedra=False,
                     faces=[cut.plane(geometry, (0, 0, 1), 0.0)])
    render_structure(geometry, size=240, path=tmp_path / "hidden.svg", hidden=["F"])
    plain = _classes(tmp_path / "plain.svg")
    assert not [c for c in plain if c[:2] == ["fill", "face"]]
    assert [c for c in _classes(tmp_path / "faced.svg") if c[:2] == ["fill", "face"]]
    assert fluorine and any(fluorine & set(c) for c in plain)
    assert not any(fluorine & set(c) for c in _classes(tmp_path / "hidden.svg"))


def _mixed(order: str) -> Structure:
    """Pm-3m with Ca1 and Sr1 sharing ½,½,½ at half occupancy each, Sr1's
    tensor three times Ca1's, listed in ``order``, and O1 at ½,½,0."""
    cell = Cell(a=_p(4.0), b=_p(4.0), c=_p(4.0),
                alpha=_p(90.0), beta=_p(90.0), gamma=_p(90.0))
    site = {"Ca1": ("Ca", 0.01), "Sr1": ("Sr", 0.03)}
    atoms = [Atom(label=label, species=site[label][0], x=_p(0.5), y=_p(0.5), z=_p(0.5),
                  occ=_p(0.5), aniso=AnisoU.from_values([site[label][1]] * 3 + [0.0] * 3))
             for label in (order[:3], order[3:])]
    atoms.append(Atom(label="O1", species="O", x=_p(0.5), y=_p(0.5), z=_p(0.0)))
    return Structure(phases=[Phase(name="mixed", space_group="P m -3 m", cell=cell,
                                   atoms=atoms)])


@pytest.mark.parametrize("order", ["Ca1Sr1", "Sr1Ca1"])
def test_a_mixed_sites_atoms_sort_with_their_rings_and_trim_at_the_largest(order):
    """Two sites sharing a position: each atom's rings come straight after its
    own ellipse, so the larger atom, drawn last, covers the smaller's; and a
    stick from there starts where it leaves the larger atom, whichever site
    the scene lists last, so no stub of it is drawn over the larger ball."""
    geo = s3.build(_mixed(order))
    centre = np.array([2.0, 2.0, 2.0])
    frame = raster.Frame(width=400, height=400, x0=-2.0, y0=6.0, ppa=50.0, px_scale=1.0)
    cpx = ((centre[0] - frame.x0) * frame.ppa, (frame.y0 - centre[1]) * frame.ppa)
    scene = sc.build_scene(geo, "ellipsoid")
    items = vector.display_list(scene, geo, np.eye(3), frame)
    here = []                                # what is drawn at the shared centre
    for it in items:
        if it["kind"] not in ("atom", "ring") or it["depth"] != pytest.approx(centre[2]):
            continue
        xy = [(it["cx"], it["cy"])] if it["kind"] == "atom" else it["points"]
        if max(np.hypot(x - cpx[0], y - cpx[1]) for x, y in xy) < frame.ppa:
            here.append(it["cls"].split())
    assert here[0] == ["atom", "Ca1"] and ["atom", "Sr1"] in here
    big = here.index(["atom", "Sr1"])
    assert all(c[1] == "Ca1" for c in here[:big]) and all(c[1] == "Sr1" for c in here[big:])
    assert ["ring", "Ca1"] in here[:big] and ["ring", "Sr1"] in here[big:]

    # a tilted view of the balls, so no stick is seen end on
    tx, ty = np.radians(30.0), np.radians(20.0)
    R = (np.array([[1, 0, 0], [0, np.cos(tx), -np.sin(tx)], [0, np.sin(tx), np.cos(tx)]])
         @ np.array([[np.cos(ty), 0, np.sin(ty)], [0, 1, 0], [-np.sin(ty), 0, np.cos(ty)]]))
    scene = sc.build_scene(geo, "ball")
    items = vector.display_list(scene, geo, R, frame)
    shared = [a for a in scene["atoms"] if np.allclose(a["pos"], centre)]
    assert len(shared) == 2

    def px(p):
        c = R @ p
        return np.array([(c[0] - frame.x0) * frame.ppa, (frame.y0 - c[1]) * frame.ppa])

    checked = 0
    for number, h in enumerate(scene["halves"]):
        if not np.allclose(h["from"], centre):
            continue
        w = np.asarray(h["to"]) - centre
        w /= np.linalg.norm(w)
        trims = [_exit(a, w, h["radius"]) for a in shared]
        d = px(centre + w) - px(centre)
        first = min((it for it in items if it.get("of") == ("half", number)),
                    key=lambda it: np.hypot(*(np.asarray(it["a"]) - px(centre))))
        s = float((np.asarray(first["a"]) - px(centre)) @ d / (d @ d))
        assert s == pytest.approx(max(trims), abs=1e-6)
        assert max(trims) > min(trims) + 0.05
        checked += 1
    assert checked >= 2


def test_a_quote_in_a_site_label_keeps_the_svg_well_formed(tmp_path):
    geo = s3.build(_rutile())
    geo = {**geo, "sites": [dict(s, label=s["label"] + '"x') for s in geo["sites"]]}
    render_structure(geo, size=200, path=tmp_path / "q.svg")
    root = _svg_tree(tmp_path / "q.svg")
    assert any((e.get("class") or "").endswith('"x') for e in root.iter())


# --- the same picture (issue #1614)

def _ball(pos, r=0.5, color=(0.5, 0.5, 0.5), index=0) -> dict:
    m = [r, 0.0, 0.0, 0.0, r, 0.0, 0.0, 0.0, r]
    return {"index": index, "pos": list(pos), "shape": m, "inverse": sc.invert3(m),
            "color": list(color), "rings": False}


def _bare(atoms=(), lines=(), faces=(), halves=(), bonds=()) -> tuple[dict, dict]:
    """A scene of what is given, every atom of one site, and its payload."""
    scene = {"atoms": [dict(a, index=k) for k, a in enumerate(atoms)], "lines": list(lines),
             "faces": list(faces), "halves": list(halves), "labels": []}
    return scene, {"sites": [{"label": "A1"}], "atoms": [{"site": 0}] * max(len(atoms), 1),
                   "bonds": list(bonds), "polyhedra": []}


FLAT = raster.Frame(width=300, height=300, x0=-3.0, y0=3.0, ppa=50.0, px_scale=1.0)


def _gradient_at(focus, centre, stops, p) -> np.ndarray:
    """What an SVG renderer paints at the unit-disc points ``p``: the largest
    ``t`` whose circle, from the focus to the outer one, passes through."""
    out = []
    ts = np.linspace(0.0, 2.0, 4001)
    circles = focus + ts[:, None] * (centre - focus)
    for q in p:
        t = ts[np.argmin(np.abs(np.hypot(*(q - circles).T) - ts * vector.GRADIENT_RADIUS))]
        out.append([np.interp(min(t, 1.0), np.linspace(0, 1, len(stops)), stops[:, c])
                    for c in range(3)])
    return np.array(out)


def test_an_svg_ball_is_lit_as_the_rasters_is():
    """One gradient cannot hold a sphere's shade exactly, and circles closing
    on the rim put the far rim's ambient dark on the lit rim, about 50 levels
    in 255 too dark there.  Fitted, it is within 2.5 levels on average."""
    base = (0.5, 0.5, 0.5)
    scene, geo = _bare([_ball((0.0, 0.0, 0.0), 1.0, base)])
    ball = vector.display_list(scene, geo, np.eye(3), FLAT)[0]
    focus, centre, stops = ball["gradient"]
    p = vector._disc()
    z = np.sqrt(1.0 - (p * p).sum(axis=1))
    # the ball's axes are the image's, y down
    lit = vector.shade(base, np.stack([p[:, 0], -p[:, 1], z], axis=1))
    miss = 255 * np.abs(_gradient_at(focus, centre, stops, p) - lit).mean(axis=1)
    assert miss.mean() < 2.5
    toward = p @ (vector.highlight() / np.hypot(*vector.highlight()))
    rim = (np.hypot(*p.T) > 0.9) & (toward > 0.7)
    assert rim.sum() > 10 and miss[rim].mean() < 8.0


def test_a_cell_edge_is_hidden_inside_an_atom_it_passes_through():
    """An atom on a cell edge: the edge's near half, inside the ball, sorted
    in front of the ball's centre and was drawn over it."""
    line = {"a": [-2.0, 0.0, -1.0], "b": [2.0, 0.0, 1.0], "color": [0, 0, 0],
            "width": sc.CELL_WIDTH_PX}
    scene, geo = _bare([_ball((0.0, 0.0, 0.0))], lines=[line])
    items = vector.display_list(scene, geo, np.eye(3), FLAT)
    half = 0.5 * sc.CELL_WIDTH_PX / FLAT.ppa
    out = np.sqrt(0.25 - half * half) * 2.0 / np.sqrt(5.0) * FLAT.ppa    # on the screen
    xs = sorted((it["a"][0] - 150.0, it["b"][0] - 150.0) for it in items if it["kind"] == "line")
    assert all(b <= -out + 1e-3 or a >= out - 1e-3 for a, b in xs)
    assert (xs[0][0], xs[-1][1]) == pytest.approx((-100.0, 100.0))
    order = [it["kind"] for it in vector.joined(items)]
    assert order == ["line", "atom", "line"]           # behind it, then before it


def _triangle(tilt: float) -> tuple[np.ndarray, dict]:
    c, s = np.cos(tilt), np.sin(tilt)
    v = np.array([[-1.5, -1.0, 0.0], [1.5, -1.0, 0.0], [0.0, 1.8, 0.0]])
    v = v @ np.array([[1, 0, 0], [0, c, s], [0, -s, c]])
    n = np.cross(v[1] - v[0], v[2] - v[0])
    return v, {"kind": "face", "index": 0, "triangles": v.tolist(),
               "normals": (n / np.linalg.norm(n)).tolist(), "color": [0.2, 0.6, 0.2],
               "centroid": v.mean(axis=0).tolist()}


def test_a_face_starts_where_it_comes_out_of_the_balls_at_its_corners():
    """Its corners are atom centres, so the raster shows a face from where it
    leaves each ball; drawn whole it tinted the atoms it was nearer than."""
    v, face = _triangle(0.0)
    scene, geo = _bare([_ball(p, 0.5) for p in v], faces=[face])
    (shape,) = [it for it in vector.display_list(scene, geo, np.eye(3), FLAT)
                if it["kind"] == "face"]
    p = np.asarray(shape["points"]) / FLAT.ppa * [1, -1] + [FLAT.x0, FLAT.y0]
    away = np.hypot(*(p[:, None] - v[None, :, :2]).transpose(2, 0, 1)).min(axis=1)
    assert away == pytest.approx(np.full(len(p), 0.5), abs=1e-9)     # flat on: the outline
    # its top turned to the viewer, it comes out through the lower balls'
    # fronts, inside their outlines, and goes in behind the top one's
    v, face = _triangle(np.radians(60.0))
    assert v[2, 2] > 1.0
    scene, geo = _bare([_ball(p, 0.5) for p in v], faces=[face])
    (shape,) = [it for it in vector.display_list(scene, geo, np.eye(3), FLAT)
                if it["kind"] == "face"]
    p = np.asarray(shape["points"]) / FLAT.ppa * [1, -1] + [FLAT.x0, FLAT.y0]
    away = np.hypot(*(p[:, None] - v[None, :, :2]).transpose(2, 0, 1))
    top = away.argmin(axis=1) == 2
    assert top.sum() >= 3 and away[top, 2] == pytest.approx(np.full(top.sum(), 0.5), abs=1e-9)
    low = away[~top].min(axis=1)
    assert low.max() == pytest.approx(0.5, abs=1e-9) and low.min() < 0.35


def test_an_outline_lies_inside_the_atom_and_fades_with_it():
    """The raster inks inside the silhouette: a stroke centred on the rim
    widened every ball, and stayed black where depth cueing had paled it."""
    scene, geo = _bare([_ball((-1.0, 0.0, 1.0)), _ball((1.0, 0.0, -1.0))])
    fog = (0.0, -1.0, 0.7, (1.0, 1.0, 1.0))
    items = vector.display_list(scene, geo, np.eye(3), FLAT, fog=fog)
    text = vector.svg(items, FLAT, outline=(1.0, 0.08, (0.0, 0.0, 0.0)))
    found = re.findall(r'cx="(\S+)".*? rx="(\S+)".*? stroke="(\S+)" stroke-width="(\S+)"', text)
    ink = {float(cx): (float(rx) + float(w) / 2, colour, float(w)) for cx, rx, colour, w in found}
    assert ink[100.0][0] == ink[200.0][0] == pytest.approx(25.0, abs=0.01)
    assert (ink[100.0][1], ink[200.0][1]) == ("#000000", "#b3b3b3")
    # a ball this deep falls the raster's depth step before its edge: where
    # sqrt(R² − ρ²) drops 0.08 Å over a pixel, and out from there
    rho = 0.5 - ink[100.0][2] / FLAT.ppa
    drop = np.sqrt(0.25 - rho ** 2) - np.sqrt(0.25 - (rho + 1.0 / FLAT.ppa) ** 2)
    assert drop == pytest.approx(0.08, abs=2e-3)


def test_a_cued_face_and_line_fade_along_their_depth():
    """Depth is linear across a plane, so two or four stops are the raster's
    fog; one colour a shape was not."""
    fog = (0.5, -0.5, 0.7, (1.0, 1.0, 1.0))
    v, face = _triangle(np.radians(40.0))
    line = {"a": [0.0, 2.6, 1.0], "b": [2.0, 2.6, -1.0], "color": [0, 0, 0], "width": 2}
    scene, geo = _bare(lines=[line], faces=[face])
    items = vector.joined(vector.display_list(scene, geo, np.eye(3), FLAT, fog=fog))
    (ln,), (fc,) = ([it for it in items if it["kind"] == k] for k in ("line", "face"))
    start, end, stops = ln["gradient"]                  # far to near
    assert (start, end) == (pytest.approx((250.0, 20.0)), pytest.approx((150.0, 20.0)))
    assert [t for t, _ in stops] == pytest.approx([0.0, 0.25, 0.75, 1.0])
    assert [c[0] for _, c in stops] == pytest.approx([0.7, 0.7, 0.0, 0.0])
    start, end, stops = fc["gradient"]
    flat = np.array(face["normals"])
    for corner in v:
        at = np.array([(corner[0] - FLAT.x0) * FLAT.ppa, (FLAT.y0 - corner[1]) * FLAT.ppa])
        axis = np.subtract(end, start)
        t = float((at - start) @ axis / (axis @ axis))
        base = np.array(face["color"]) * (sc.LOOK["ambient"] + sc.LOOK["face_diffuse"]
                                          * max(float(flat @ vector._light()), 0.0))
        got = [np.interp(t, [s for s, _ in stops], [c[k] for _, c in stops]) for k in range(3)]
        assert got == pytest.approx(raster._fogged(base, corner[2], (*fog[:3], np.ones(3))))


def test_a_puckered_face_seen_face_on_is_cued_in_one_colour():
    """Its corners differ in depth and its mean plane does not, so there is no
    direction to fade along: the gradient's ends were 0/0, written as ``nan``."""
    v = np.array([[1, 1, 0.08], [-1, 1, -0.08], [-1, -1, 0.08], [1, -1, -0.08]])
    tri = v[[[0, 1, 2], [0, 2, 3]]]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    face = {"kind": "face", "index": 0, "triangles": tri.tolist(),
            "normals": (n / np.linalg.norm(n, axis=1)[:, None]).tolist(),
            "color": [0.2, 0.6, 0.2], "centroid": [0.0, 0.0, 0.0]}
    scene, geo = _bare(faces=[face])
    (shape,) = vector.display_list(scene, geo, np.eye(3), FLAT, fog=(1.0, -1.0, 0.7, (1, 1, 1)))
    assert shape["gradient"] is None
    assert "nan" not in vector.svg([shape], FLAT)


def test_every_half_reaches_over_its_bonds_middle():
    """Half a pixel past it, or an antialiased seam shows there: rounding in
    the last cut left about one half in ten short of its own length."""
    geo = s3.build(measured(next(r for r in MEASURED if r["name"] == "LaB6")))
    scene = sc.build_scene(geo, "ball")
    R = np.asarray(views.resolve(geo, "opening", None, None)).reshape(3, 3)
    items = vector.display_list(scene, geo, R, FLAT)
    checked = 0
    for number, h in enumerate(scene["halves"]):
        x, y, _ = R @ np.asarray(h["to"])
        mid = np.array([(x - FLAT.x0) * FLAT.ppa, (FLAT.y0 - y) * FLAT.ppa])
        ends = [it for it in items if it.get("of") == ("half", number)
                and np.hypot(*(np.asarray(it["b"]) - mid)) < 0.6]
        if ends:
            last = max(ends, key=lambda it: it["piece"])
            assert np.hypot(*(np.asarray(last["b"]) - mid)) == pytest.approx(0.5, abs=1e-6)
            assert last["continues"][1]
            checked += 1
    assert checked > 100


def test_pieces_with_nothing_between_them_are_drawn_as_one():
    """A bond half nothing crosses is one shape; the crossing one stays cut,
    and what covers what is unchanged."""
    halves = [{"bond": 0, "from": [-2.0, 0.0, 0.5], "to": [0.0, 0.0, 0.0], "radius": 0.1,
               "color": [0.9, 0.1, 0.1]}]
    bond = {"i": 0, "j": 0, "a": [-2.0, 0.0, 0.5], "b": [2.0, 0.0, -0.5]}
    scene, geo = _bare([_ball((-2.0, 0.0, 0.5), 0.3)], halves=halves, bonds=[bond])
    items = vector.display_list(scene, geo, np.eye(3), FLAT)
    whole = [it for it in vector.joined(items) if it["kind"] == "stick"]
    cut_up = sorted((it for it in items if it["kind"] == "stick"), key=lambda it: it["piece"])
    assert len(cut_up) > 3 and len(whole) == 1
    assert (whole[0]["a"], whole[0]["b"]) == (cut_up[0]["a"], cut_up[-1]["b"])
    assert whole[0]["continues"] == (False, True)
    # over the ball a rising bond goes from in front to behind: two shapes at least
    scene, geo = _crossing(1.0)
    crossed = vector.joined(vector.display_list(scene, geo, np.eye(3), FLAT))
    ball = next(k for k, it in enumerate(crossed) if it["cls"] == "atom B1")
    right = [k for k, it in enumerate(crossed) if it.get("of") == ("half", 1)]
    assert min(right) < ball < max(right)


def _on_top(items, height, width) -> np.ndarray:
    """Which item's shape is drawn last at each pixel's centre, of the opaque
    solids: what a viewer of the SVG sees there."""
    top = np.full((height, width), -1)
    for k, it in enumerate(items):
        if it["kind"] not in ("atom", "stick"):
            continue
        x0, x1, y0, y1 = vector._box(it)            # the pixels its box holds
        box = (slice(max(int(y0), 0), max(int(y1) + 1, 0)),
               slice(max(int(x0), 0), max(int(x1) + 1, 0)))
        y, x = np.mgrid[box[0].start:min(box[0].stop, height),
                        box[1].start:min(box[1].stop, width)] + 0.5
        if it["kind"] == "atom":
            u, v = x - it["cx"], y - it["cy"]
            t = np.radians(it["angle"])
            inside = (((u * np.cos(t) + v * np.sin(t)) / it["rx"]) ** 2
                      + ((v * np.cos(t) - u * np.sin(t)) / it["ry"]) ** 2) <= 1.0
        else:
            a, b, n = (np.asarray(it[k]) for k in ("a", "b", "across"))
            length = np.hypot(*(b - a))
            w = (b - a) / max(length, 1e-9)
            s = (x - a[0]) * w[0] + (y - a[1]) * w[1]
            c = (x - a[0]) * n[0] + (y - a[1]) * n[1]
            cap = it["minor"] * np.sqrt(np.maximum(1.0 - (c / it["r"]) ** 2, 0.0))
            inside = (np.abs(c) <= it["r"]) & (s >= -cap) & (s <= length + cap)
        top[box][inside] = k
    return top


@pytest.mark.parametrize("row", MEASURED, ids=[row["name"] for row in MEASURED])
@pytest.mark.parametrize("mode", ["ball", "ellipsoid"])
def test_the_svg_puts_in_front_what_the_depth_test_does(row, mode):
    """The painter's order against the raster's own id pass, at every pixel of
    the 21 measured phases: which atom or bond half is seen there.  At worst
    1.6 % of the drawn pixels differ for balls and 2.8 % for ellipsoids, from
    edges and from sticks running into one another where they meet.  Sticks
    not cut at the atoms' surfaces score 4.7 to 12.4 % and 2.0 to 6.8 %.  A
    bond crossing a third atom is too few pixels to show here, and the
    crossing tests hold that."""
    geo = s3.build(measured(row))
    scene = sc.build_scene(geo, mode)
    R = views.resolve(geo, "opening", None, None)
    frame = render._fit(render._extent(scene, R, False), 300, 1.0)
    items = vector.joined(vector.display_list(scene, geo, R, frame))
    top = _on_top(items, frame.height, frame.width)
    # an item as the id pass numbers it: atoms by their place, then the halves
    pk = raster.pack_ids(raster.scene_arrays(scene), R)
    seen = raster.id_plane(pk, frame).ids
    n = len(pk["atom_c"])
    # two sites sharing a position are one ball to look at
    at = [tuple(np.round(((c[0] - frame.x0) * frame.ppa, (frame.y0 - c[1]) * frame.ppa, c[2]), 6))
          for c in pk["atom_c"]]
    centres = {key: k for k, key in enumerate(at)}
    seen = np.array([-1, *(centres[key] for key in at), *range(n, n + len(pk["half_a"]))])[seen + 1]
    drawn = np.array([-1] + [
        centres[tuple(np.round((it["cx"], it["cy"], it["depth"]), 6))] if it["kind"] == "atom"
        else n + it["of"][1] if it["kind"] == "stick" else -1 for it in items])[top + 1]
    ink = (seen >= 0) | (drawn >= 0)
    assert ink.mean() > 0.05
    assert (drawn != seen)[ink].mean() < {"ball": 0.03, "ellipsoid": 0.035}[mode]


def test_a_cell_only_phase_renders_as_a_frame_in_the_frames_colour():
    """A bare cell takes no atom to frame it: the edges fill the picture, and
    nothing in it is the placeholder carbon's grey (WP-2004)."""
    figure = render_structure(
        lebail_scaffold("R -3 c", (4.7591, 4.7591, 12.9918, 90, 90, 120)))
    assert figure.report.note == "No atoms"
    assert figure.atoms == []
    drawn = figure.image[figure.image[..., 3] > 0][:, :3].astype(int)
    drawn = drawn[(drawn < 250).any(axis=-1)]
    assert len(drawn) > 1000
    # every inked pixel is orange, red well over blue
    assert ((drawn[:, 0] - drawn[:, 2]) > 0).all()
