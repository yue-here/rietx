"""What the Console prints as Python is Python (WP-2140).

The Console shows each act as the call that does it, and a reader copies the
line. Two kinds of line did not parse: a Windows path pasted between quotes,
whose backslashes Python reads as escapes, and `rx.PlanSpec(…the ticked
parameters)`, prose inside a call.

The page's half is read off its source, with no browser: every string there
that opens like a call is found, each `${…}` in it is given a value, and the
result is compiled. A value between quotes is a path with a backslash and a
quote in it, so only one written through `py` or `JSON.stringify` survives.
"""

from __future__ import annotations

import ast
import itertools
import re
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / "gui" / "src"

#: How a line the Console prints as a call opens: a name the script's preamble
#: binds, or one of the few other receivers the page writes.
CALL = re.compile(r"(?:(?:p|ref|rx|structure|instrument|session|shutil|result|screen|token|del|import)"
                  r"(?:\.[A-Za-z_]| = | (?=structure))|Path\(|open\(|cfg)")
#: An interpolation that writes a Python literal itself.
LITERAL = re.compile(r"^\s*(?:py|call|JSON\.stringify)\(")
NASTY = 'C:\\Users\\N"x'


def _template(text: str, i: int) -> tuple[list[str | None], list[str], int]:
    """The template literal at ``text[i] == '`'``: its parts, with ``None`` for
    each interpolation, those interpolations, and where it ends."""
    parts: list[str | None] = [""]
    holes: list[str] = []
    i += 1
    while text[i] != "`":
        if text[i] == "\\":
            parts[-1] += {"n": "\n"}.get(text[i + 1], text[i + 1])
            i += 2
        elif text.startswith("${", i):
            start = i = i + 2
            depth = 1
            while depth:
                if text[i] == "`":
                    i = _template(text, i)[2]
                    continue
                depth += {"{": 1, "}": -1}.get(text[i], 0)
                i += 1
            holes.append(text[start:i - 1])
            parts += [None, ""]
        else:
            parts[-1] += text[i]
            i += 1
    return parts, holes, i + 1


def _is_call(text: str, at: int, said: str) -> bool:
    """Whether the string opening at ``at`` is a line the Console prints as a call."""
    before = text[max(0, at - 40):at]
    if re.search(r"^\s*(?://|\*|/\*)[^\n]*$", text[:at].rpartition("\n")[2]):
        return False   # a comment's
    if re.search(r"\becho:[^,;{}]*$|^    \}, $", before.rpartition("\n")[2]):
        return False   # a palette row's hint, which the Console never prints
    if re.search(r"\bsay\??\.?\((?:\"call\",)?\s*$", before):
        return not re.match(r"#|refused:|warning:|(?:call|output|comment|refusal|event)$", said)
    return bool(CALL.match(said)) and bool(re.search(r"\(| = ", said))


def _calls(text: str):
    """Each string of a source file that the Console prints as a call, with its line."""
    i = 0
    while (i := text.find("`", i)) >= 0:
        line = text.count("\n", 0, i) + 1
        if not _is_call(text, i, text[i + 1:i + 200]):
            i += 1
            continue
        parts, holes, i = _template(text, i)
        # a literal written over several lines, joined by `+`
        while (more := re.compile(r"\s*\+\s*[`\"]").match(text, i)):
            if text[more.end() - 1] == '"':
                end = text.index('"', more.end())
                parts[-1] += text[more.end():end]
                i = end + 1
                continue
            again, held, i = _template(text, more.end() - 1)
            parts[-1] += again[0]
            parts += again[1:]
            holes += held
        yield line, parts, holes
    for m in re.finditer(r'"((?:[^"\\\n]|\\.)*)"|\'((?:[^\'\\\n]|\\.)*)\'', text):
        said = m[1] if m[1] is not None else m[2]
        if _is_call(text, m.start(), said):
            yield text.count("\n", 0, m.start()) + 1, [said.replace('\\"', '"')], []


def _reads(parts: list[str | None], holes: list[str]) -> str | None:
    """``None`` when some value for each hole makes the line Python, else the line."""
    choices = []
    left = ""
    k = 0
    for part in parts:
        if part is not None:
            left = part
            continue
        quoted = left.endswith('"') or left.endswith("'")
        choices.append((NASTY,) if quoted else ('"x"',) if LITERAL.match(holes[k])
                       # a number, a name, or an argument that may be left out
                       else ("1", "", "x"))
        k += 1
    said = ""
    for values in itertools.product(*choices):
        fill = iter(values)
        said = "".join(next(fill) if part is None else part for part in parts)
        try:
            ast.parse(said)
        except SyntaxError:
            continue
        return None
    return said


SOURCES = [p for p in sorted([*SRC.rglob("*.svelte"), *SRC.rglob("*.ts")])
           if ".test." not in p.name]


def test_every_call_the_page_writes_is_python():
    found, broken = 0, []
    for path in SOURCES:
        for line, parts, holes in _calls(path.read_text(encoding="utf-8")):
            found += 1
            if (said := _reads(parts, holes)) is not None:
                broken.append(f"{path.relative_to(SRC).as_posix()}:{line}: {said}")
    assert found > 40, "the scan no longer finds the page's calls"
    assert not broken, "\n".join(broken)


@pytest.mark.parametrize("written, holds", [
    ('`ref.write_cif("${to}")`', False),
    ("`ref.write_cif(${py(to)})`", True),
    ("`p.fit(plan=rx.PlanSpec(…the ticked parameters))`", False),
    ("`p.fit(plan=rx.PlanSpec())  # …the ticked parameters`", True),
    ("`ref.set_vary(${py(paths)}, True${more})`", True),
])
def test_the_scan_can_fail(written, holds):
    [(_, parts, holes)] = _calls(written)
    assert (_reads(parts, holes) is None) is holds
