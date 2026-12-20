# The hosted manual's versions, assembled under the site's /docs/ (WP-1979).
#
# GitHub Pages deploys one fresh site per run, so nothing from an earlier
# deploy survives.  Each release therefore stores its own built tree as an
# asset on its GitHub release: release.yml builds `docs/docs/` at the tag,
# after PyPI has the package, and attaches `<dist>-docs-X.Y.Z.tar.gz`.
# pages.yml builds `main`'s tree into <site>/docs/dev/ and then runs this
# script, which
#
# - keeps the newest release of each of the last KEEP_MINORS minors, each at
#   docs/X.Y/, and copies the newest of them to docs/stable/;
# - writes docs/switcher.json, which every version's menu reads, and
#   docs/index.html, which sends /docs/ to stable/ (to dev/ before any
#   release carries a tree);
# - copies that tree's llms.txt to the site root;
# - writes a redirect stub at each page the retired old tree (`docs/manual/`)
#   published, from RETIRED, so its URLs keep working;
# - writes a redirect stub in each hosted tree at a page that RENAMED moved
#   inside the new tree, where that tree no longer holds the page;
# - writes a stub tree at each minor it no longer hosts (retired_minors), so
#   the help links an installed release prints keep reaching a page.
#
# Pruning is the same step: a minor outside the newest KEEP_MINORS is simply
# not fetched.  One tree measured 31.9 MB unpacked at v1.13.0 (139 pages,
# 13.7 MB as its asset), so the eight hosted trees take about 255 MB of Pages'
# 1 GB.  That limit is why pruning stays, and why a pruned minor gets stubs
# rather than its tree (WP-2372).
#
#     python docs/docs_versions.py site

import json as _json
import os as _os
import re as _re
import shutil as _shutil
import sys as _sys
import tarfile as _tarfile
import tempfile as _tempfile
import urllib.request as _request
from html import escape as _escape
from pathlib import Path as _Path

# `docs_version`, the version -> directory mapping, is the package's (WP-1986),
# because the GUI builds the manual's address from it too; `sphinx_shared` and
# the tests read it through here.
from rietx._about import DIST_NAME, DOCS_URL, REPO_URL, docs_version  # noqa: F401

#: How many minor releases stay reachable beside dev (WP-1979).
KEEP_MINORS = 6

#: The first minor whose help links name its own tree, `/docs/X.Y/`
#: (`rietx._about.docs_base`, WP-1986's 9th session).  An older release links
#: the retired old tree at the site root, which RETIRED's stubs serve.
FIRST_VERSIONED = (1, 10)

#: Every page the old tree (`docs/manual/`, retired by WP-1986) published on
#: 2026-10-16, as a path from the site root, and the one it gained after
#: (`02b_steering_a_refinement`, 2026-10-19), which the landing page links.
#: Each has a row in RETIRED, so none of those URLs 404s
#: (tests/test_docs_versions.py).
OLD_PAGES = """
background corrections engines estimation forward-model indexing intensities
manual method microstructure parameterisation peak-positions profiles
representation-analysis superspace
using/agents using/cli using/compatibility using/concepts using/constraints
using/data using/exports using/files using/first-refinement using/glossary
using/gui-guide using/gui-power using/gui-quickstart using/history
using/indexing using/install using/model using/qpa using/quickstart
using/recipe using/refining using/report using/results using/series
using/skill
using/tutorials/01_quickstart using/tutorials/02_simple_rietveld
using/tutorials/02b_steering_a_refinement
using/tutorials/03_peaks_indexing_lebail
using/tutorials/04_peak_shape_and_microstructure
using/tutorials/05_sequential_fits using/tutorials/06_your_own_data
""".split()

#: A retired old-tree page and the new-tree page that replaces it, both
#: without `.html`; the new one may carry a `#heading`.  WP-1986 retired the
#: whole old tree at once (2026-10-22): its Part 2 pages were already the new
#: tree's Theory chapters, its front page goes to the new one, Part 1 maps
#: chapter by chapter, and the tutorials render under Start.
RETIRED: dict[str, str] = {
    "manual": "index",
    "background": "theory/background",
    "corrections": "theory/corrections",
    "engines": "theory/engines",
    "estimation": "theory/estimation",
    "forward-model": "theory/forward-model",
    "indexing": "theory/indexing",
    "intensities": "theory/intensities",
    "method": "theory/method",
    "microstructure": "theory/microstructure",
    "parameterisation": "theory/parameterisation",
    "peak-positions": "theory/peak-positions",
    "profiles": "theory/profiles",
    "representation-analysis": "theory/representation-analysis",
    "superspace": "theory/superspace",
    "using/agents": "reference/programs",
    "using/cli": "reference/cli",
    "using/compatibility": "reference/compatibility",
    "using/concepts": "concepts/fit",
    "using/constraints": "reference/parameter-table#ties",
    "using/data": "reference/data",
    "using/exports": "reference/exports",
    "using/files": "reference/pattern-files",
    "using/first-refinement": "start/first-fit",
    "using/glossary": "reference/parameters",
    "using/gui-guide": "reference/gui-guide",
    "using/gui-power": "reference/gui-power",
    "using/gui-quickstart": "start/gui-quickstart",
    "using/history": "reference/history",
    "using/indexing": "reference/indexing",
    "using/install": "start/install",
    "using/model": "reference/parameter-table",
    "using/qpa": "reference/qpa",
    "using/quickstart": "start/tutorials",
    "using/recipe": "reference/recipe",
    "using/refining": "reference/refinement",
    "using/report": "reference/report",
    "using/results": "reference/result",
    "using/series": "reference/series",
    "using/skill": "reference/agents",
    # The notebooks are copied in at build (`sphinx_shared.copy_tutorials`).
    "using/tutorials/01_quickstart": "start/tutorials/01_quickstart",
    "using/tutorials/02_simple_rietveld": "start/tutorials/02_simple_rietveld",
    "using/tutorials/02b_steering_a_refinement": "start/tutorials/02b_steering_a_refinement",
    # renamed for the Pawley check it walks through (WP-2062)
    "using/tutorials/03_peaks_indexing_lebail": "start/tutorials/03_peaks_indexing_pawley",
    "using/tutorials/04_peak_shape_and_microstructure":
        "start/tutorials/04_peak_shape_and_microstructure",
    "using/tutorials/05_sequential_fits": "start/tutorials/05_sequential_fits",
    "using/tutorials/06_your_own_data": "start/tutorials/06_your_own_data",
}

#: A page of the new tree renamed inside it, old -> new, both without `.html`.
#: A tree built before the rename still holds the old page and is left alone.
#: A tree built after it gets a stub at the old address, so a link into
#: `stable/`, `dev/` or a kept minor keeps working.
RENAMED: dict[str, str] = {
    # renamed for the Pawley check it walks through (WP-2062)
    "start/tutorials/03_peaks_indexing_lebail": "start/tutorials/03_peaks_indexing_pawley",
}

#: Where an anchor of a retired page went, when the page RETIRED names does not
#: hold it under the same id: old page -> {old id: new page, and its `#heading`
#: where the anchor has one}.  A stub looks the reader's fragment up here first,
#: and any other fragment goes to RETIRED's page as before.  Three sets are
#: complete (WP-1986, 2026-11-13).  The old glossary's sections went to four
#: pages, so each has a row.  Each anchor an installed release's help links
#: carry into a retired page (`rietx.help`'s `anchor`, v1.0 to v1.9) goes where
#: the current release sends the same entry; the rest of those land on their
#: own id.  And each anchor a released README links (v1.0 to v1.9, kept for good
#: on PyPI's release pages) goes where the current README sends the same
#: feature.  tests/test_manual.py checks all three sets, and every row here,
#: against the built manual.
MOVED_ANCHORS: dict[str, dict[str, str]] = {
    "estimation": {
        # Convergence left the estimation chapter for its own (WP-2317 R6).
        "convergence": "theory/convergence",
        # The esd sections left it for their own chapter (WP-2132).
        **{section: f"theory/esds#{section}" for section in (
            "esds-and-the-bérar-lelann-inflation", "esds-and-the-berar-lelann-inflation",
            "why-the-uncorrected-esd-is-too-small",
            "the-factor", "what-other-programs-report", "esds-of-derived-quantities",
            "a-derived-esd-describes-one-basin", "an-interval-for-a-parameter-on-its-bound",
            "a-moment-angle-at-a-direction-the-symmetry-fixes",
            "a-scale-and-a-b-the-range-cannot-separate", "a-combination-of-three-or-more")},
    },
    "using/glossary": {
        "glossary": "reference/parameters",
        "looking-one-up-in-code": "reference/settings#looking-one-up-in-code",
        "entry-fields": "reference/settings#entry-fields",
        # The two authored fields and where their ranges come from, now told
        # under the fields themselves.
        "limitations": "reference/settings#entry-fields",
        "parameters": "reference/parameters",
        "stage-settings": "reference/settings#stage-settings",
        "plan-presets": "reference/plans",
        "peak-flags": "reference/settings#peak-flags",
        "diagnostic-codes": "reference/diagnostics",
        "peak-origins": "reference/settings#peak-origins",
        "reader-options": "reference/settings#reader-options",
        "instrument-preset-fields": "reference/settings#instrument-preset-fields",
        "indexing-search-settings": "reference/settings#indexing-search-settings",
    },
    "background": {
        "additive-models-never-subtraction": "theory/background#additive-background-models",
        "localised-flexibility-explicit-background-peaks": "theory/background#explicit-humps",
    },
    "corrections": {
        "secondary-extinction": "theory/corrections#primary-extinction",
    },
    "microstructure": {
        "the-positivity-cone-the-seed-and-how-to-read-the-guard":
            "theory/microstructure#the-positivity-cone-the-seed-and-the-guard",
    },
    "using/cli": {
        "rietx-compare-did-that-correction-help": "reference/cli#rietx-compare",
    },
    "using/concepts": {
        "refinement-plans": "reference/plans",
    },
    "using/data": {
        "a-neutron-source": "reference/instrument#neutron-source",
        "a-time-of-flight-bank": "reference/instrument#time-of-flight-peak-shape",
    },
    "using/exports": {
        "a-figure-of-the-structure": "reference/figures",
    },
    "using/files": {
        "refinement-files-another-program-wrote": "reference/foreign-models",
        "writing-one-back": "reference/foreign-writers",
    },
    "using/indexing": {
        "fitting-peaks-you-name": "reference/peaks#fitting-peaks-you-name",
        "the-systematic-shift-and-the-window-it-opens":
            "reference/peaks#the-systematic-shift-and-the-window-it-opens",
    },
    "using/model": {
        "declared-extra-peaks": "theory/profiles#declared-extra-peaks",
    },
    "using/refining": {
        "a-moment-stated-and-refined": "reference/magnetic",
        "watching-a-run": "reference/cli#rietx-watch",
    },
    "using/results": {
        "reading-an-object-in-a-notebook-or-a-terminal":
            "reference/result#objects-in-a-notebook-or-a-terminal",
    },
    "using/series": {
        "a-joint-fit-shares-parameters-instead": "reference/joint",
    },
}


def retired_target(old: str, fragment: str = "") -> str:
    """The new-tree page, with its `#heading`, that a retired page's stub opens
    for a reader arriving with `fragment`."""
    moved = MOVED_ANCHORS.get(old, {})
    if fragment in moved:
        return moved[fragment]
    new = RETIRED[old]
    # A row naming a heading of its own drops the reader's, as the stub does.
    return f"{new}#{fragment}" if fragment and "#" not in new else new


_TAG = _re.compile(r"v(\d+)\.(\d+)\.(\d+)")
_MINOR = _re.compile(r"\d+\.\d+")
#: The start of a markdown link target that is relative to its file.
_RELATIVE_LINK = _re.compile(r"\]\((?![a-z][a-z0-9+.-]*:|/|#)")


def asset_name(version: str) -> str:
    """The release asset holding one release's built tree."""
    return f"{DIST_NAME}-docs-{version}.tar.gz"


def kept_releases(releases: list[dict]) -> list[tuple[str, str]]:
    """(minor, version) to host, newest first, from the GitHub releases API.

    Drafts, prereleases and any release without a tree are skipped, so the
    releases cut before WP-1979 drop out by themselves.
    """
    newest: dict[tuple[int, int], tuple[int, str]] = {}
    for release in releases:
        match = _TAG.fullmatch(release["tag_name"])
        if release["draft"] or release["prerelease"] or not match:
            continue
        version = release["tag_name"][1:]
        if asset_name(version) not in {asset["name"] for asset in release["assets"]}:
            continue
        major, minor, patch = (int(part) for part in match.groups())
        if (major, minor) not in newest or patch > newest[major, minor][0]:
            newest[major, minor] = (patch, version)
    minors = sorted(newest, reverse=True)[:KEEP_MINORS]
    return [(f"{major}.{minor}", newest[major, minor][1]) for major, minor in minors]


def retired_minors(releases: list[dict], kept: list[tuple[str, str]]) -> list[str]:
    """Each released minor whose help links name `/docs/X.Y/` and that the site
    does not host, newest first (WP-2372).

    That is every minor from FIRST_VERSIONED on outside `kept`: one pruned by
    KEEP_MINORS, and one whose tree never reached its release or had its
    asset deleted (docs/RELEASING.md).  Drafts and prereleases print `dev`
    links, so they are skipped.
    """
    hosted = {minor for minor, _ in kept}
    found = set()
    for release in releases:
        match = _TAG.fullmatch(release["tag_name"])
        if release["draft"] or release["prerelease"] or not match:
            continue
        major, minor, _ = (int(part) for part in match.groups())
        if (major, minor) >= FIRST_VERSIONED and f"{major}.{minor}" not in hosted:
            found.add((major, minor))
    return [f"{major}.{minor}" for major, minor in sorted(found, reverse=True)]


def switcher_entries(minors: list[str]) -> list[dict]:
    """The version menu: dev, then each kept minor with the newest as stable.

    `version` is what a build's `version_match` names, so the stable entry
    carries its minor and both stable/ and docs/X.Y/ mark it as current.  The
    theme shows its banner on any version that is not the `preferred` one.
    """
    entries = [{"name": "dev", "version": "dev", "url": "/docs/dev/"}]
    for index, minor in enumerate(minors):
        if index == 0:
            entries.append({"name": f"{minor} (stable)", "version": minor,
                            "url": "/docs/stable/", "preferred": True})
        else:
            entries.append({"name": minor, "version": minor, "url": f"/docs/{minor}/"})
    return entries


def _js(value) -> str:
    """`value` as a script literal that cannot close the `<script>` element."""
    return _json.dumps(value).replace("<", "\\u003c")


def redirect_page(url: str, canonical: str, moved: dict[str, str] | None = None) -> str:
    """An HTML stub that sends a reader on, for a host with no redirects.

    A meta refresh drops the `#fragment` the reader arrived with, so where the
    target names no heading of its own a script carries it over first.  That is
    what keeps an installed release's help links landing on their section:
    their anchors are `<theory chapter>.html#<heading>` at the site root, and
    each Theory chapter kept its heading ids when it moved under /docs/.
    `moved` maps a fragment to the address it went to instead (MOVED_ANCHORS),
    which the script tries first.  The refresh stays as the fallback for a
    reader without scripts.
    """
    forward = ""
    carry = "" if "#" in url else " + location.hash"
    if moved:
        # A fragment such as `constructor` reads an Object property, which is
        # not a string, so it falls through to the default like any other.
        forward = (f"<script>var to = {_js(moved)}[location.hash.slice(1)];\n"
                   f'location.replace(typeof to === "string" ? to : {_js(url)}{carry})'
                   "</script>\n")
    elif carry:
        forward = f"<script>location.replace({_js(url)}{carry})</script>\n"
    return ('<!doctype html>\n<meta charset="utf-8">\n'
            + forward +
            f'<meta http-equiv="refresh" content="0; url={_escape(url)}">\n'
            f'<link rel="canonical" href="{_escape(canonical)}">\n'
            f'<title>Moved</title>\n<p>This page has moved to <a href="{_escape(url)}">'
            f'{_escape(canonical)}</a>.</p>\n')


def assemble(site: _Path, kept: list[tuple[str, str]], fetch,
             retired: list[str] | tuple[str, ...] = ()) -> None:
    """Lay out <site>/docs/ around the dev tree already built there.

    `fetch(version)` returns the path of that release's tarball.  `retired`
    lists the minors no longer hosted (`retired_minors`), each of which gets a
    stub tree.
    """
    docs = site / "docs"
    if not (docs / "dev" / "index.html").is_file():
        raise SystemExit(f"{docs / 'dev'} holds no built tree; build main's first")
    clash = set(retired) & ({minor for minor, _ in kept} | {"dev", "stable"})
    if clash or not all(_MINOR.fullmatch(minor) for minor in retired):
        raise SystemExit(f"a retired minor must be X.Y and not hosted: {sorted(retired)}")
    # A second run over the same site replaces each tree rather than merging into it.
    for name in [minor for minor, _ in kept] + ["stable", *retired]:
        _shutil.rmtree(docs / name, ignore_errors=True)
    for minor, version in kept:
        with _tarfile.open(fetch(version)) as archive:
            archive.extractall(docs / minor, filter="data")
    if kept:
        _shutil.copytree(docs / kept[0][0], docs / "stable")
    minors = [minor for minor, _ in kept]
    (docs / "switcher.json").write_text(
        _json.dumps(switcher_entries(minors), indent=1) + "\n", encoding="utf-8", newline="\n")
    target = "stable" if kept else "dev"
    (docs / "index.html").write_text(
        redirect_page(f"{target}/", f"{DOCS_URL}/docs/{target}/"), encoding="utf-8", newline="\n")
    # The llms.txt proposal puts the file at the site's root.  It is the hosted
    # tree's own with its links rebased onto that tree, and dev's until a
    # release carries one (WP-1980, docs/markdown_twin.py).
    tree = target if (docs / target / "llms.txt").is_file() else "dev"
    if (docs / tree / "llms.txt").is_file():
        text = (docs / tree / "llms.txt").read_text(encoding="utf-8")
        (site / "llms.txt").write_text(
            _RELATIVE_LINK.sub(f"](/docs/{tree}/", text), encoding="utf-8", newline="\n")
    def hosted(new: str) -> str:
        page, _, heading = new.partition("#")
        # A page retired on main is in dev at once and in stable only from the next
        # release, so until then the stub sends the reader to dev.  A heading
        # added on main is the same case one rank down.
        built = docs / target / f"{page}.html"
        tree = target if built.is_file() and (
            not heading or f'id="{heading}"' in built.read_text(encoding="utf-8")) else "dev"
        return f"/docs/{tree}/{page}.html" + (f"#{heading}" if heading else "")

    for old, new in RETIRED.items():
        path = hosted(new)
        moved = {fragment: hosted(to) for fragment, to in MOVED_ANCHORS.get(old, {}).items()}
        stub = site / f"{old}.html"
        stub.parent.mkdir(parents=True, exist_ok=True)
        stub.write_text(redirect_page(path, DOCS_URL + path, moved), encoding="utf-8", newline="\n")

    for tree in ["dev", *(["stable"] if kept else []), *minors]:
        for old, new in RENAMED.items():
            stub = docs / tree / f"{old}.html"
            if stub.exists() or not (docs / tree / f"{new}.html").is_file():
                continue
            path = f"/docs/{tree}/{new}.html"
            stub.parent.mkdir(parents=True, exist_ok=True)
            stub.write_text(redirect_page(path, DOCS_URL + path), encoding="utf-8", newline="\n")

    # A retired minor's address keeps its pages as stubs into the newest hosted
    # tree, the reader's fragment carried over (WP-2372).  Its own page list
    # went with its tree, so the list is every page a hosted release tree
    # holds, plus RENAMED's old names, less the theme's `_static/` files.  Each
    # stub sends the reader to a page that tree holds, never to another stub,
    # so none can loop.  A renamed page goes to its new name, and a page the
    # tree lacks goes to the tree's front page.  A heading that has since left
    # its page is in MOVED_ANCHORS, under the old-tree page whose successor that
    # page is (the estimation chapter's `convergence`, WP-2317 R6), so the stub
    # tries those rows first, as RETIRED's stubs do.
    if retired:
        moved_from: dict[str, dict[str, str]] = {}
        for old, successor in RETIRED.items():
            if "#" not in successor:
                moved_from.setdefault(successor, {}).update(MOVED_ANCHORS.get(old, {}))
        trees = [target, *minors]
        pages = {page.relative_to(docs / tree).as_posix()[:-len(".html")]
                 for tree in trees for page in (docs / tree).rglob("*.html")
                 if not page.relative_to(docs / tree).as_posix().startswith("_static/")}
        pages |= set(RENAMED)
        for page in sorted(pages):
            # RENAMED first: the hosted tree may hold the old name as a stub.
            new = RENAMED.get(page, page)
            if not (docs / target / f"{new}.html").is_file():
                new = page if (docs / target / f"{page}.html").is_file() else "index"
            path = f"/docs/{target}/{new}.html"
            # A renamed page's rows may sit under either of its names.
            rows = {**moved_from.get(RENAMED.get(page, page), {}), **moved_from.get(page, {})}
            moved = {fragment: hosted(to) for fragment, to in rows.items()}
            for minor in retired:
                stub = docs / minor / f"{page}.html"
                stub.parent.mkdir(parents=True, exist_ok=True)
                stub.write_text(redirect_page(path, DOCS_URL + path, moved), encoding="utf-8", newline="\n")


def main(site: _Path) -> None:
    # The API lists releases newest first, 100 to a page.  The
    # token only lifts the API's rate limit.  A download goes without it, since
    # it redirects to a storage host that refuses a second credential.
    api = REPO_URL.replace("https://github.com/", "https://api.github.com/repos/")
    headers = {"Accept": "application/vnd.github+json"}
    if _os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {_os.environ['GITHUB_TOKEN']}"
    # Every page, since retired_minors needs every minor ever released.
    releases: list[dict] = []
    while True:
        page = len(releases) // 100 + 1
        request = _request.Request(f"{api}/releases?per_page=100&page={page}", headers=headers)
        with _request.urlopen(request) as response:
            batch = _json.load(response)
        releases += batch
        if len(batch) < 100:
            break
    kept = kept_releases(releases)
    retired = retired_minors(releases, kept)
    with _tempfile.TemporaryDirectory() as scratch:
        def fetch(version: str) -> _Path:
            path = _Path(scratch) / asset_name(version)
            url = f"{REPO_URL}/releases/download/v{version}/{asset_name(version)}"
            with _request.urlopen(url) as response, path.open("wb") as out:
                _shutil.copyfileobj(response, out)
            return path

        assemble(site, kept, fetch, retired)
    print("docs/: dev" + "".join(f", {minor} ({version})" for minor, version in kept)
          + "".join(f", {minor} (stubs)" for minor in retired))


if __name__ == "__main__":
    main(_Path(_sys.argv[1]))
