"""The site's visit counter (`docs/analytics.py`), which `pages.yml` adds last."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"_{name}", ROOT / "docs" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


analytics = _load("analytics")


def test_each_page_a_reader_visits_is_counted_once(tmp_path):
    """A redirect stub is skipped because its target counts the visit, and a
    second run adds nothing."""
    page = "<!doctype html><html><body><p>θ</p></body></html>\n"
    files = {
        "index.html": page,
        "docs/1.10/guides/check.html": page,
        "docs/index.html": _load("docs_versions").redirect_page("stable/", "https://x/"),
        "docs/dev/_static/webpack-macros.html": page,
        "lite/fragment.html": "<p>no body tag</p>",
    }
    for name, text in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8")

    assert analytics.add(tmp_path) == 2
    assert analytics.add(tmp_path) == 0
    for name, text in files.items():
        want = (text.replace("</body>", f"{analytics.SNIPPET}\n</body>")
                if text is page and "_static" not in name else text)
        assert (tmp_path / name).read_text(encoding="utf-8") == want, name


def test_the_deploy_adds_the_counter_after_every_build():
    """A build that ran after the step would publish pages nobody counts, so the
    upload is the next step. A fork's deploy does not count its readers here."""
    workflow = (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
    steps = re.split(r"^      - ", workflow, flags=re.MULTILINE)
    counter, = (i for i, step in enumerate(steps) if "docs/analytics.py site" in step)
    assert "if: github.repository == 'yue-here/rietx'\n" in steps[counter]
    assert steps[counter + 1].startswith("uses: actions/upload-pages-artifact@")
