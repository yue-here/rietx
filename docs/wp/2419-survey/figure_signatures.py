"""The keywords every figure function in ``rx.viz`` takes, read off its signature.

WP-2419's survey table, printed as Markdown. Run from the repository root:

    .venv/bin/python docs/wp/2419-survey/figure_signatures.py

A cell is the keyword's default. ``—`` means the function does not take it and
``required`` that it has none. The page size and the type sizes are read from the
function's source, since a literal there is a default no caller can change.
"""

from __future__ import annotations

import ast
import inspect
import sys
import textwrap

import rietx as rx

KEYWORDS = ("path", "style", "title", "figsize", "font_size", "dpi", "annotate", "ax")
SHAPES = ("plot_", "render_", "write_html")


def cell(params, name: str) -> str:
    if name not in params:
        return "—"
    default = params[name].default
    return "required" if default is inspect.Parameter.empty else f"`{default!r}`"


def literals(fn, keyword: str) -> str:
    """Every expression the function's source passes as ``keyword=``."""
    tree = ast.parse(textwrap.dedent(inspect.getsource(fn)))
    found = [ast.unparse(k.value) for c in ast.walk(tree) if isinstance(c, ast.Call)
             for k in c.keywords if k.arg == keyword]
    return ", ".join(f"`{f}`" for f in dict.fromkeys(found)) or "—"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    names = [n for n in sorted(rx.viz.__all__) if n.startswith(SHAPES)]
    print("| function | " + " | ".join(f"`{k}`" for k in KEYWORDS) + " |")
    print("|---" * (len(KEYWORDS) + 1) + "|")
    for name in names:
        params = inspect.signature(getattr(rx.viz, name)).parameters
        print(f"| `{name}` | " + " | ".join(cell(params, k) for k in KEYWORDS) + " |")
    print("\n| function | `figsize=` in the source | `fontsize=` in the source |\n|---|---|---|")
    for name in names:
        fn = getattr(rx.viz, name)
        print(f"| `{name}` | {literals(fn, 'figsize')} | {literals(fn, 'fontsize')} |")


if __name__ == "__main__":
    main()
