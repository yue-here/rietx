"""A CIF, or a TOPAS input file, is read in time proportional to its length.

SHELXL writes the whole reflection list into the CIF as one text field, up to
167 897 lines in the files measured for WP-2006.  The readers blank a field and
then look for tags at the start of a line.  ``^\\s*`` crosses line ends, so on
the blank run each line rescanned the rest of it, and 8 000 reflections took 6 s.
``magcif._INDENT`` stays on its line.  The tests here say that it finds what
``^\\s*`` found, and that the work grows with the text and not with its square.
The TOPAS reader had the same fault in its background list, through two ``\\s*``
side by side.
"""

from __future__ import annotations

import ast
import itertools
import re
import time
from pathlib import Path

import pytest

from rietx.crystallography import cif, magcif
from rietx.crystallography.cif import structure_from_cif
from rietx.io import instrument_profile
from rietx.io.formats import zip_collection
from rietx.io.projects import topas

from .test_magcif import _ALL, _IONS, _magcif

ROOT = Path(__file__).parents[1]
_CROSSING = r"^\s*"

#: What each reader looks for at the start of a line, as (flags, tag pattern).
_TAGS = [
    *(("mi", re.escape(tag) + "[._]") for tag, _what in magcif.REFUSED_TAGS),
    *(("mi", re.escape(tag) + r"[A-Za-z0-9_.\-]*") for tag, _what in magcif.DRAFT_TAGS),
    ("m", "_atom_site_moment[._]"),
    ("m", "_space_group_(?:symop_)?magn[._]"),
    ("m", r"_space_group\.magn_"),
]

#: What may stand before a tag: every character ``\s`` matches is a line end,
#: ordinary blank space, or one of the odd ones (form feed, vertical tab, the
#: C0 separators, NEL, no-break space, line separator).
_SPACE = [" ", "\t", "\n", "\r\n", "\r", "\f", "\v", "\x1c", "\x85", "\xa0", "\u2028"]


def _found(pattern: str, text: str) -> list[tuple[int, str]]:
    return [(m.start(1), m.group(1)) for m in re.finditer(pattern, text)]


def _old_and_new(text: str) -> int:
    """Assert both indents find each tag at the same places; how many tags."""
    n = 0
    for flags, tag in _TAGS:
        old = _found(f"(?{flags}){_CROSSING}({tag})", text)
        assert _found(f"(?{flags}){magcif._INDENT}({tag})", text) == old, tag
        n += len(old)
    raw = text.encode("utf-8")
    crossing = re.compile(rb"^\s*_pd_(?:meas|proc|calc)_", re.I | re.M)
    assert ([m.end() for m in zip_collection._PDCIF_TAG.finditer(raw)]
            == [m.end() for m in crossing.finditer(raw)])
    crossing = re.compile(r"^\s*Type\s*:\s*PNT", re.M)
    assert ([m.end() for m in instrument_profile._TOF_TYPE_LINE.finditer(text)]
            == [m.end() for m in crossing.finditer(text)])
    return n


def test_every_cif_in_the_tree_states_the_same_tags(tmp_path):
    """The repository's CIFs, the vendored dictionaries, which hold every
    magnetic tag, and the magCIFs ``test_magcif`` writes, as stored and with
    their text fields blanked."""
    files = [p for d in ("src/rietx/data", "tests/data") for p in (ROOT / d).rglob("*")
             if p.suffix.lower() in {".cif", ".mcif", ".dic", ".instprm"}]
    assert len(files) > 20
    files += [_magcif(tmp_path, name, **fields) for name, fields in _ALL.items()]
    n = 0
    for path in files:
        text = path.read_bytes().decode("utf-8", errors="replace")
        n += _old_and_new(text)
        n += _old_and_new(magcif._without_text_fields(text))
    assert n > 50


def test_odd_whitespace_before_a_tag_is_read_as_before():
    """Every run of up to three whitespace characters before a tag, at the
    text's start, after a word, after a text field, and with nothing after it."""
    tags = ["_atom_site_moment.label", "_space_group_symop_magn_operation.xyz",
            "_ATOM_SITE_MOMENT_FOURIER.id", "_space_group.magn_number",
            magcif.DRAFT_TAGS[0][0] + "x", "_pd_meas_2theta", "Type:PNT"]
    n = 0
    for size in range(4):
        for run in itertools.product(_SPACE, repeat=size):
            space = "".join(run)
            n += _old_and_new("".join(
                f"{before}{space}{tag}{space}" for tag in tags
                for before in ("\n", "\nword", "\n;\nprose\n;", "\n;\n_atom_site_moment.x\n;\n")))
    assert n > 1000
    for text in ("", "\n", "_atom_site_moment.label", " \t_atom_site_moment.label", "\n" * 50):
        _old_and_new(text)


def test_the_readers_answer_as_they_did(tmp_path, monkeypatch):
    """The functions themselves, run with each indent on every fixture and on
    the same text with a construct each one refuses."""
    texts = [_magcif(tmp_path, name, **fields).read_text(encoding="utf-8")
             for name, fields in _ALL.items()]
    texts += [t.replace("\n", "\r\n") for t in texts]
    texts += [f"{texts[0]}\n;\nprose\n;\n\n\t{tag}.x 1\n"
              for tag, _what in (*magcif.REFUSED_TAGS, *magcif.DRAFT_TAGS)]
    texts += ["data_a\n_cell_length_a 4\n", "data_a\n;\n_atom_site_moment.x\n;\n"]

    def answers():
        out = []
        for text in texts:
            out.append(cif._magnetic_content(text))
            for refuse in (lambda t: magcif.refuse_draft_tags(t, "x"),
                           lambda t: magcif.refuse_modulation([], t, "x")):
                try:
                    out.append(refuse(text))
                except magcif.MagCifError as err:
                    out.append(str(err))
        return out

    monkeypatch.setattr(magcif, "_stated_tags", lambda block, wanted: [])
    monkeypatch.setattr(magcif, "_on_a_decodable_block", lambda read, block, path: read(block))
    new = answers()
    monkeypatch.setattr(magcif, "_INDENT", _CROSSING)
    assert answers() == new
    assert {type(a) for a in new} == {bool, type(None), str}


def test_a_topas_background_list_is_read_as_before():
    """Every string of up to six pieces, with the marker's space matched as it
    was, twice over: the same list, the same slots, the same markers."""
    crossing = topas._BKG_SLOT.replace(r"\s*(?:(?P<flag>[@!])\s*)?", r"\s*(?P<flag>[@!])?\s*")
    assert crossing != topas._BKG_SLOT
    unnamed = [p.replace("?P<flag>", "") for p in (crossing, topas._BKG_SLOT)]
    n = 0
    for size in range(1, 7):
        for pieces in itertools.product(["1.5", "`_0.2", " ", "\n", "@", "!"], repeat=size):
            text = "bkg" + "".join(pieces) + "\nlam"
            old, new = (re.search(f"bkg((?:{p})+)", text) for p in unnamed)
            assert (old and old.span(1)) == (new and new.span(1)), text
            if old is None:
                continue
            old, new = ([(m.span(), m["flag"]) for m in re.finditer(p, old[1])]
                        for p in (crossing, topas._BKG_SLOT))
            assert old == new, text
            n += len(old)
    assert n > 10_000


_INP = """xdd "a.xy"
bkg @ 1.0 2.0 3.0
{comment}lam ymin_on_ymax 0.001 la 1 lo 1.54 lh 0.1
str
space_group "F m -3 m"
a 4.2 b 4.2 c 4.2
site Mg x 0 y 0 z 0 occ Mg 1 beq 0.5
scale @ 0.1
"""


def _reads(tmp_path, kind: str, lines: int):
    """A callable reading one file whose text field has ``lines`` reflections,
    or a TOPAS input with as many commented lines after its background."""
    if kind == "topas":
        path = tmp_path / f"{lines}.inp"
        path.write_text(_INP.format(comment="' a commented line\n" * lines),
                        encoding="utf-8", newline="\n")
        return lambda: topas.read_topas_inp(str(path))
    field = "\n_shelx_hkl_file\n;\n" + "   1   0   0  123.45    1.23   1\n" * lines + ";\n"
    if kind == "nuclear":
        source = (ROOT / "tests/data/cod_1000055.cif").read_text(encoding="utf-8")
        path = tmp_path / f"{lines}.cif"
        ions = None
    else:
        source = _magcif(tmp_path, "Cr2WO6", **_ALL["Cr2WO6"]).read_text(encoding="utf-8")
        path = tmp_path / f"{lines}.mcif"
        ions = _IONS["Cr2WO6"]
    path.write_text(source + field, encoding="utf-8", newline="\n")
    return lambda: structure_from_cif(str(path), moment_ions=ions)


def _seconds(call) -> float:
    """The least of three runs, so a busy machine must stall all three."""
    out = []
    for _ in range(3):
        start = time.perf_counter()
        call()
        out.append(time.perf_counter() - start)
    return min(out)


@pytest.mark.parametrize("kind", ["nuclear", "magnetic", "topas"])
def test_reading_time_follows_the_length_of_the_text(tmp_path, kind):
    """Sixteen times the lines cost at most sixteen times as long where
    the work is linear, and 256 times where it is quadratic.  The bar is their
    geometric mean, four times clear of both.  It compares two sizes on one
    machine and is no speed requirement."""
    small, large = (_seconds(_reads(tmp_path, kind, n)) for n in (1000, 16000))
    assert large < 64 * small


_RE_CALLS = {"compile", "search", "match", "fullmatch", "findall", "finditer",
             "split", "sub", "subn"}


def _multiline_crossings(source: str) -> list[int]:
    """The lines calling ``re`` with a multi-line pattern that begins ``^\\s*``
    (or ``^\\s+``)."""
    out = []
    if not re.search(r"\^\\s[*+]", source):   # parsing every module takes 15 s
        return out
    for node in ast.walk(ast.parse(source)):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr in _RE_CALLS
                and getattr(node.func.value, "id", "") == "re"):
            continue
        text = ast.get_source_segment(source, node)
        if re.search(r"\^\\s[*+]", text) and re.search(
                r"\(\?[a-z]*m[a-z]*\)|\bre\.(?:M|MULTILINE)\b", text):
            out.append(node.lineno)
    return out


def test_no_multiline_pattern_opens_by_crossing_lines():
    """The class, over ``src``: the next such pattern is found here."""
    assert _multiline_crossings('re.search(r"(?mi)^\\s*_tag", t)') == [1]
    assert _multiline_crossings('re.compile(rb"^\\s+_tag", re.I | re.M)') == [1]
    assert _multiline_crossings('re.compile(r"^\\s*_tag")') == []
    found = {str(p.relative_to(ROOT)): lines for p in (ROOT / "src").rglob("*.py")
             if (lines := _multiline_crossings(p.read_text(encoding="utf-8")))}
    assert not found, f"use [^\\S\\n]* for a line's indent (WP-2006): {found}"
