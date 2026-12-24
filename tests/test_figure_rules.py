"""WP-2419 — one set of rules for every figure function (ruled 2026-12-23).

A person or an agent who has called one figure function in ``rx.viz`` can call
the next without reading its docstring: ``path``, ``style``, ``title``,
``figsize``, ``font_size``, ``dpi`` and ``annotate`` are on each, keyword-only,
with one meaning and one default, and a figure of one panel takes ``ax=``.

The functions are found, never listed: every public ``plot*`` and ``render*`` in
the source, and every name in ``rx.viz.__all__``, is a figure function, a method
that forwards to one, or in :data:`NOT_A_FIGURE` with its reason.  So a new one
fails here until it is sorted, drawn in :data:`DRAW` and follows the rules.

What does not follow them yet is in :data:`WAITING`.  Each entry is a strict
expected failure, so the list can only shrink: an entry that starts to pass
fails the suite until it is deleted.
"""

from __future__ import annotations

import ast
import inspect
import re
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx import viz
from rietx.viz.plots import PALETTES

pytestmark = pytest.mark.xdist_group("figure-rules")

SRC = Path(rx.__file__).parent

#: The one default of each shared keyword.  ``dpi`` has none yet: its default
#: is asked in :func:`test_every_figure_has_one_default_resolution`.
SHARED = {"path": None, "style": "light", "title": None, "figsize": None,
          "font_size": 11.0, "dpi": inspect.Parameter.empty, "annotate": True}

#: The names in ``rx.viz.__all__``, and the public ``render*`` of the source,
#: that draw no figure.
NOT_A_FIGURE = {
    "write_html": "an interactive page: no inches, no dots per inch and no axes",
    "LiveSession": "records a run for `rietx watch`",
    "component": "an atom mask", "keep": "an atom mask", "plane": "an atom mask",
    "select": "an atom mask", "sphere": "an atom mask",
    "periodicity": "counts the directions a cut structure repeats in",
    "recolour": "edits the geometry a structure figure is drawn from",
    "gui.textdoc.render": "writes the project's text document",
    "io.projects.topas_refined.render_slots": "writes TOPAS keywords",
}

#: A method, and the figure function it hands every keyword to.
FORWARDS = {"schemas.results.RefinementResult.plot": "plot_result",
            "schemas.pattern.PatternData.plot": "plot_pattern",
            "schemas.sequential.SeriesResult.plot": "plot_trajectory"}

#: A shared keyword a function does not take, by the ruling's fourth rule: the
#: structure figure is an image, and follows the others where they apply.
DOES_NOT_APPLY = {
    ("render_structure", "figsize"): "an image has pixels and no page: size= sets them",
    ("render_structure", "font_size"): "its letters scale with size=, as the GUI's do",
}

#: The figures of one panel, and a call of the same function that asks for two.
ONE_PANEL = {"plot_result": {"weighted": True}, "plot_pattern": None,
             "plot_peak_list": None, "plot_strain_surface": None,
             "plot_validation": {"result": "RESULT"}}

_NOT_BUILT = "not built yet"
_ASKED = "waits for Yue's answer to question {} of the review page (yue-here/rietx-review, 2419)"
#: What does not follow the rules yet: (function, keyword) and why.
WAITING = {
    ("render_structure", "style"): _ASKED.format(3),
    ("render_structure", "title"): _ASKED.format(4),
    **{(f, "path"): _NOT_BUILT for f in ("plot_for_vlm", "plot_indexing")},
    **{(f, "title"): _NOT_BUILT for f in (
        "plot_for_vlm", "plot_indexing", "plot_peak_list", "plot_candidates",
        "plot_validation")},
    **{(f, "annotate"): _NOT_BUILT for f in (
        "plot_result", "plot_pattern", "plot_trajectory", "plot_peak_list",
        "plot_candidates", "plot_validation", "plot_indexing", "plot_for_vlm",
        "render_structure")},
    ("plot_for_vlm", "style"): _NOT_BUILT,
    **{(f, "figsize"): _NOT_BUILT for f in (
        "plot_strain_surface", "plot_trajectory", "plot_peak_list",
        "plot_candidates", "plot_validation", "plot_indexing", "plot_for_vlm")},
    **{(f, "font_size"): _NOT_BUILT for f in (
        "plot_trajectory", "plot_peak_list", "plot_candidates",
        "plot_validation", "plot_indexing", "plot_for_vlm")},
    **{(f, "ax"): _NOT_BUILT for f in ONE_PANEL},
}

#: What ``annotate=False`` takes out, as a pattern each removed text matches,
#: over the form of the figure that draws the most.  An empty tuple is a figure
#: with nothing to remove, which still takes the keyword.
ANNOTATIONS = {
    "plot_result": (r"rietveld .*GoF",),
    "plot_pattern": (),
    "plot_strain_surface": (r"σ²\(M\) < 0 over",),
    "plot_trajectory": (r"largest forward-backward gap",),
    "plot_peak_list": (r"usable lines, source=",),
    "plot_candidates": (r"ranked candidates:", r"^#1 .*indexed.*M20.*\[low: fom_panel_reduced\]"),
    "plot_validation": (r"validation of P m -3 m: Rwp=",),
    "plot_indexing": (r"usable lines, source=", r"ranked candidates:", r"^#1 .*indexed",
                      r"validation of P m -3 m: Rwp="),
    "plot_for_vlm": (r"Rwp=.*GoF", r"model error in noise units", r"^R1$", r"^R1: "),
    "render_structure": (),
}


# -- what there is to draw ---------------------------------------------------

LAM = 1.5406


@pytest.fixture(scope="module")
def drawn():
    """The input of each figure, closed-form, so no fit is run."""
    from rietx.schemas.common import Provenance
    from rietx.schemas.indexing import (
        CellCandidate,
        FigureOfMerit,
        IndexingResult,
        PawleyValidation,
        PeakList,
    )
    from rietx.schemas.results import RefinedParameter, RefinementResult, Statistics
    from rietx.schemas.sequential import DirectionGap, SeriesEntry, SeriesResult
    from tests.test_schemas import make_lab6
    from tests.test_stephens import _L4_ROW, _brucite_coef, _strain_from_coef, brucite

    stamp = Provenance(package_version="test", created_utc="2026-12-24T00:00:00Z")
    tt = np.arange(15.0, 60.0, 0.05)
    lines = [21.4, 30.4, 37.5, 43.6, 49.1, 54.1]
    peaks = sum(a * np.exp(-0.5 * ((tt - c) / 0.12) ** 2)
                for a, c in zip((900, 2000, 700, 400, 800, 300), lines, strict=True))
    bkg = 60.0 + 0.2 * tt
    y = bkg + 1.1 * peaks + 6.0 * np.sin(9.0 * tt)
    stats = Statistics(rwp=0.0812, rp=0.06, rexp=0.05, chi2=2.6, gof=1.62, n_points=900,
                       n_free_parameters=8)
    result = RefinementResult(
        mode="rietveld", status="converged", statistics=stats, parameters=[],
        two_theta=tt.tolist(), y_obs=y.tolist(), y_calc=(bkg + peaks).tolist(),
        y_background=bkg.tolist(), sigma=np.sqrt(y).tolist(), ticks={"LaB6": lines},
        provenance=stamp)
    pattern = rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist())
    found = PeakList.from_positions(np.asarray(lines), LAM,
                                    intensity=np.array([900.0, 2000, 700, 400, 800, 300]))
    a = 4.157
    caveats = ["fom_panel_reduced", "engines_disagree", "geometric_ambiguity", "not_validated"]
    cands = [CellCandidate(
        cell=(a * k, a * k, a * k, 90.0, 90.0, 90.0), cell_esd=(0.0,) * 6, system="cubic",
        centring="P", volume=(a * k) ** 3, n_indexed=6, n_lines=6, confidence="low",
        confidence_caveats=caveats[:n], fom=[FigureOfMerit(
            name="m20", value=31.4, n_lines=6, n_possible=8, k_sigma=3.0)])
        for k, n in ((1.0, 1), (2.0, 4))]
    check = PawleyValidation(rwp=0.1, gof=1.2, space_group="P m -3 m", n_reflections=20,
                             predicted_but_absent=1, unmatched_observed=1,
                             predicted_but_absent_two_theta=[33.0],
                             unmatched_observed_two_theta=[45.2])
    path = "phases.0.cell.a"
    series = SeriesResult(
        entries=[SeriesEntry(index=i, label=f"p{i}", x=float(i), statistics=stats,
                             reseeded=i == 1, parameters=[RefinedParameter(
                                 path=path, value=4.0 + 0.01 * i, stderr=1e-3)])
                 for i in range(4)],
        direction_gaps=[DirectionGap(path=path, label="p1", index=1, forward=4.01,
                                     backward=4.0, gap=0.01, gap_esd=3.1, forward_rung="warm",
                                     backward_rung="warm")])
    coef = _brucite_coef(600.0)
    coef[_L4_ROW] = -50.0 * abs(coef[_L4_ROW])
    return {
        "result": result, "pattern": pattern, "peaks": found, "candidates": cands,
        "validation": check, "series": series, "path": path,
        "strain": brucite(_strain_from_coef(coef, vary=False)), "structure": make_lab6(),
        "indexing": IndexingResult(
            candidates=cands, engines_run=["trial_error"], systems_searched=["cubic"],
            wavelength=LAM, n_usable_lines=6,
            provenance=stamp.model_copy(update={"notes": {"shift_allowance_deg": "0.05"}}))}


#: One call of each figure function, in the form that writes the most text and,
#: for a function in :data:`ONE_PANEL`, draws one panel.
DRAW = {
    "plot_result": lambda d, **k: viz.plot_result(d["result"], **k),
    "plot_pattern": lambda d, **k: viz.plot_pattern(d["pattern"], **k),
    "plot_strain_surface": lambda d, **k: viz.plot_strain_surface(
        d["strain"], n_directions=300, **k),
    "plot_trajectory": lambda d, **k: viz.plot_trajectory(d["series"], d["path"], **k),
    "plot_peak_list": lambda d, **k: viz.plot_peak_list(d["peaks"], d["pattern"], **k),
    "plot_candidates": lambda d, **k: viz.plot_candidates(d["candidates"], d["peaks"], **k),
    "plot_validation": lambda d, **k: viz.plot_validation(
        d["validation"], **{key: d["result"] if v == "RESULT" else v for key, v in k.items()}),
    "plot_indexing": lambda d, **k: viz.plot_indexing(
        d["indexing"], d["peaks"], data=d["pattern"],
        validation=(d["validation"], d["result"]), **k),
    "plot_for_vlm": lambda d, **k: viz.plot_for_vlm(d["result"], **k),
    "render_structure": lambda d, **k: viz.render_structure(
        d["structure"], **{"size": 160, "atom_labels": True, **k}),
}


def _figures(out) -> dict:
    """``{name: Figure}``, one entry or :func:`plot_indexing`'s three."""
    return out if isinstance(out, dict) else {"": out}


def _texts(out) -> list[str]:
    """Every text on the page, tick numbers and empty strings left out."""
    from matplotlib.text import Text

    said = []
    for fig in _figures(out).values():
        fig.canvas.draw()
        ticks = {id(t) for ax in fig.axes for axis in (ax.xaxis, ax.yaxis)
                 for t in axis.get_ticklabels(which="both")}
        said += [t.get_text() for t in fig.findobj(Text)
                 if t.get_visible() and t.get_text().strip() and id(t) not in ticks]
    return sorted(said)


def _pixels(out) -> list[np.ndarray]:
    if hasattr(out, "image"):
        return [out.image]
    for fig in _figures(out).values():
        fig.canvas.draw()
    return [np.asarray(fig.canvas.buffer_rgba()).copy() for fig in _figures(out).values()]


def _same(one, two) -> bool:
    return all(np.array_equal(a, b) for a, b in zip(_pixels(one), _pixels(two), strict=True))


@pytest.fixture(autouse=True)
def _closed():
    yield
    import matplotlib.pyplot as plt
    plt.close("all")


# -- the live surface --------------------------------------------------------

def _defined() -> dict[str, str]:
    """``{dotted name: bare name}`` of every public ``plot*`` and ``render*``
    function and method in the source."""
    out = {}
    for file in sorted(SRC.rglob("*.py")):
        text = file.read_text(encoding="utf-8")
        if not re.search(r"def (plot|render)", text):   # parsing all of it took 10 s
            continue
        module = ".".join(file.relative_to(SRC).with_suffix("").parts)
        tree = ast.parse(text)
        for node, owner in [(n, "") for n in tree.body] + [
                (m, f"{c.name}.") for c in tree.body if isinstance(c, ast.ClassDef)
                for m in c.body]:
            if isinstance(node, ast.FunctionDef) and re.match(r"plot|render", node.name):
                out[f"{module}.{owner}{node.name}"] = node.name
    return out


def _figure_functions() -> list[str]:
    return [n for n in viz.__all__ if n not in NOT_A_FIGURE]


def test_every_drawing_function_is_sorted():
    """Both ways: nothing unsorted in the source or in ``rx.viz``, and no entry
    here for a name that is gone."""
    figures = set(_figure_functions())
    assert figures == set(DRAW) == set(ANNOTATIONS), (
        "a new name in rx.viz.__all__ is a figure function, which goes in DRAW and "
        "ANNOTATIONS, or belongs in NOT_A_FIGURE with its reason")
    live = _defined()
    assert not [d for d, bare in live.items()
                if bare not in figures and d not in FORWARDS and d not in NOT_A_FIGURE]
    assert set(FORWARDS) <= set(live)
    assert set(NOT_A_FIGURE) <= set(viz.__all__) | set(live)
    named = set(WAITING) | set(DOES_NOT_APPLY)
    assert {f for f, _ in named} <= figures and {k for _, k in named} <= {*SHARED, "ax"}


@pytest.mark.parametrize("method", sorted(FORWARDS))
def test_a_plot_method_hands_every_keyword_to_its_function(method):
    import importlib

    module, cls, name = method.rsplit(".", 2)
    fn = getattr(getattr(importlib.import_module(f"rietx.{module}"), cls), name)
    params = inspect.signature(fn).parameters
    assert params["path"].default is None
    assert any(p.kind is p.VAR_KEYWORD for p in params.values())
    assert re.search(rf"return {FORWARDS[method]}\(self,.*path=path, \*\*kw\)",
                     inspect.getsource(fn))


# -- one meaning per keyword -------------------------------------------------

def _signature(name: str, keyword: str) -> None:
    params = inspect.signature(getattr(viz, name)).parameters
    assert keyword in params, f"{name} does not take {keyword}="
    p = params[keyword]
    assert p.kind is p.KEYWORD_ONLY
    if SHARED[keyword] is not inspect.Parameter.empty:
        assert p.default == SHARED[keyword]


def _path(name, draw, tmp_path):
    """The file the caller names, in the format its suffix names."""
    draw()  # optional: the figure is handed back either way
    for suffix in (".png",) if name == "plot_for_vlm" else (".png", ".svg"):
        out = draw(path=tmp_path / f"nac{suffix}")
        want = ([f"nac_{k}{suffix}" for k in out] if name == "plot_indexing"
                else [f"nac{suffix}"])
        assert sorted(p.name for p in tmp_path.iterdir()) == sorted(want)
        for p in tmp_path.iterdir():
            head = p.read_bytes()[:400]
            assert head.startswith(b"\x89PNG") if suffix == ".png" else b"<svg" in head
            p.unlink()
    if name == "plot_indexing":
        draw(path=str(tmp_path / "scan_1.5"))   # a stem, not a format
        assert (tmp_path / "scan_1.5_peaks.png").exists()


def _style(name, draw, tmp_path):
    """Light or dark, by name, and another name refused with the choices."""
    from matplotlib.colors import to_hex

    for fig in _figures(draw(style="dark")).values():
        assert to_hex(fig.get_facecolor()) == PALETTES["dark"]["ground"]
    with pytest.raises(ValueError, match="style must be one of.*dark.*light"):
        draw(style="sepia")


def _title(name, draw, tmp_path):
    """The caller's words are added, and nothing rietx wrote goes."""
    plain, titled = _texts(draw()), _texts(draw(title="250 °C, second scan"))
    ours = [t for t in titled if "250 °C, second scan" in t]
    assert len(ours) == len(_figures(draw()))
    # a title may share its artist with rietx's own line, on a line of its own
    left = sorted(filter(None, "\n".join(titled).replace("250 °C, second scan", "").split("\n")))
    assert left == sorted("\n".join(plain).split("\n"))


def _figsize(name, draw, tmp_path):
    """The page, in inches, and every text stays on it."""
    for fig in _figures(draw(figsize=(7.0, 6.5))).values():
        assert tuple(fig.get_size_inches()) == (7.0, 6.5)
        fig.canvas.draw()
        if name not in ("plot_result", "plot_pattern"):   # item 9: names in the margin
            box = fig.get_tightbbox()
            assert box.x0 >= -0.02 and box.y0 >= -0.02 and box.x1 <= 7.02 and box.y1 <= 6.52


def _sizes(out) -> dict[str, float]:
    from matplotlib.text import Text

    got = {}
    for key, fig in _figures(out).items():
        fig.canvas.draw()
        for t in fig.findobj(Text):
            words = re.sub(r"\s+", " ", t.get_text()).strip()
            if t.get_visible() and words:
                got[key, words] = t.get_fontsize()
    return got


def _font_size(name, draw, tmp_path):
    """All the type follows it, in proportion."""
    small, large = _sizes(draw()), _sizes(draw(font_size=16.5))
    shared = small.keys() & large.keys()
    assert len(shared) >= 0.5 * len(small)
    for words in shared:
        assert large[words] == pytest.approx(1.5 * small[words]), words


def _dpi(name, draw, tmp_path):
    """Dots per inch of the picture, and of the file."""
    from PIL import Image

    out = draw(dpi=60, path=tmp_path / "f.png")
    if name != "render_structure":
        assert {fig.dpi for fig in _figures(out).values()} == {60}
    for file in tmp_path.iterdir():
        assert Image.open(file).info["dpi"] == pytest.approx((60, 60), abs=0.05)


def _annotate(name, draw, tmp_path):
    """Takes out what :data:`ANNOTATIONS` names and leaves every other word."""
    whole, bare = draw(), draw(annotate=False)
    assert _same(whole, draw(annotate=True))
    if not ANNOTATIONS[name]:
        assert _same(whole, bare)
    else:
        said, left = _texts(whole), _texts(bare)
        for pattern in ANNOTATIONS[name]:
            assert any(re.search(pattern, t) for t in said), (pattern, said)
            assert not any(re.search(pattern, t) for t in left), (pattern, left)
        gone = [t for t in said if t not in left]
        assert all(any(re.search(p, t) for p in ANNOTATIONS[name])
                   or re.match(r"#\d ", t) for t in gone), gone
        # a text cut short keeps its start: a candidate's cell, a parameter's name
        assert all(any(s.startswith(t) for s in said) for t in left), left
    with pytest.raises(ValueError, match="annotate=.*title="):
        draw(annotate="250 °C, second scan")


CHECKS = {"path": _path, "style": _style, "title": _title, "figsize": _figsize,
          "font_size": _font_size, "dpi": _dpi, "annotate": _annotate}


def _cases():
    for name in _figure_functions():
        for keyword in CHECKS:
            if (name, keyword) in DOES_NOT_APPLY:
                continue
            why = WAITING.get((name, keyword))
            yield pytest.param(name, keyword, id=f"{name}-{keyword}", marks=(
                [pytest.mark.xfail(strict=True, reason=why)] if why else []))


@pytest.mark.parametrize("name, keyword", list(_cases()))
def test_a_shared_keyword_means_one_thing(drawn, tmp_path, name, keyword):
    _signature(name, keyword)
    CHECKS[keyword](name, lambda **k: DRAW[name](drawn, **k), tmp_path)


@pytest.mark.parametrize("name, keyword", sorted(DOES_NOT_APPLY))
def test_a_keyword_that_does_not_apply_is_not_taken(name, keyword):
    assert keyword not in inspect.signature(getattr(viz, name)).parameters


@pytest.mark.xfail(strict=True, reason=_ASKED.format(1))
def test_every_figure_has_one_default_resolution():
    assert len({inspect.signature(getattr(viz, n)).parameters["dpi"].default
                for n in _figure_functions()}) == 1


@pytest.mark.parametrize("name", [
    pytest.param(n, marks=[pytest.mark.xfail(strict=True, reason=_ASKED.format(2))]
                 if n in ("plot_trajectory", "plot_peak_list", "plot_candidates",
                          "plot_validation", "plot_indexing", "plot_for_vlm") else [])
    for n in DRAW if n != "render_structure"])
def test_the_default_type_is_the_size_font_size_says(drawn, name):
    assert set(_sizes(DRAW[name](drawn)).values()) == {SHARED["font_size"]}


# -- the caller's own axes ---------------------------------------------------

def _two_axes(name):
    """A caller's figure of two axes, the second of the kind ``name`` draws in."""
    import matplotlib.pyplot as plt

    fig = plt.figure(figsize=(9, 4), dpi=70)
    return fig, fig.add_subplot(1, 2, 1), fig.add_subplot(
        1, 2, 2, projection="3d" if name == "plot_strain_surface" else None)


@pytest.mark.parametrize("name", [
    pytest.param(n, marks=[pytest.mark.xfail(strict=True, reason=WAITING[n, "ax"])]
                 if (n, "ax") in WAITING else []) for n in ONE_PANEL])
def test_a_figure_of_one_panel_is_drawn_in_the_callers_axes(drawn, name):
    import matplotlib.pyplot as plt

    p = inspect.signature(getattr(viz, name)).parameters["ax"]
    assert p.default is None and p.kind is p.KEYWORD_ONLY

    fig, left, right = _two_axes(name)
    left.plot([0, 1], [2, 3])
    fig.canvas.draw()
    half = fig.canvas.get_width_height()[0] // 2
    before = np.asarray(fig.canvas.buffer_rgba())[:, :half - 40].copy()
    place, rc = right.get_subplotspec(), dict(plt.rcParams)
    out = DRAW[name](drawn, ax=right, title="mine")
    assert out is fig and plt.fignum_exists(fig.number)
    assert tuple(fig.get_size_inches()) == (9, 4) and fig.dpi == 70
    assert dict(plt.rcParams) == rc and right.get_subplotspec().get_gridspec().figure is fig
    assert place is not None
    fig.canvas.draw()
    assert np.array_equal(np.asarray(fig.canvas.buffer_rgba())[:, :half - 40], before)
    assert right.get_title() .startswith("mine") and not left.get_title()

    # what would act on a figure that is the caller's, or be ignored
    for keyword, value in (("figsize", (4, 3)), ("dpi", 77), ("path", "x.png")):
        with pytest.raises(ValueError, match=f"{keyword}=.*ax="):
            DRAW[name](drawn, ax=right, **{keyword: value})
    assert not Path("x.png").exists()
    # the likeliest misuse: the array plt.subplots hands back
    with pytest.raises(ValueError, match="ax= takes one matplotlib Axes"):
        DRAW[name](drawn, ax=np.array([left, right]))
    if ONE_PANEL[name] is not None:
        (asked, _), = ONE_PANEL[name].items()
        with pytest.raises(ValueError, match=f"ax=.*{asked}="):
            DRAW[name](drawn, ax=right, **ONE_PANEL[name])


def test_a_figure_of_several_panels_takes_no_axes():
    for name in set(_figure_functions()) - set(ONE_PANEL):
        assert "ax" not in inspect.signature(getattr(viz, name)).parameters, name


def test_a_figure_function_that_breaks_a_rule_is_caught():
    """The checks above fail on a stand-in that lacks a keyword, or gives one
    another default."""
    def plot_stand_in(data, *, path=None, style="dark"):
        """Draws nothing."""

    viz.plot_stand_in = plot_stand_in
    try:
        _signature("plot_stand_in", "path")
        with pytest.raises(AssertionError, match="does not take title="):
            _signature("plot_stand_in", "title")
        with pytest.raises(AssertionError):
            _signature("plot_stand_in", "style")
    finally:
        del viz.plot_stand_in
