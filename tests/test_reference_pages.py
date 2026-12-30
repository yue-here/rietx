"""The Reference tab's generated pages (WP-1981, `docs/reference_pages.py`).

Each page is built at docs-build time from the code that owns its facts.  These
tests call the same generators the build does, so they need no Sphinx run.
The page contract on each generated body is `tests/test_manual.py`'s.
"""

from __future__ import annotations

import dataclasses
import importlib.util
import re
from pathlib import Path

import pytest

from rietx.help import help_registry

DOCS_DIR = Path(__file__).resolve().parent.parent / "docs"
REFERENCE_DIR = DOCS_DIR / "docs" / "reference"


def _load():
    spec = importlib.util.spec_from_file_location(
        "_reference_pages", DOCS_DIR / "reference_pages.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


reference_pages = _load()


def test_every_generated_body_is_included_by_exactly_one_page():
    """A body no page includes is built and shown nowhere; two includes are one
    page twice."""
    includes = re.compile(r"^```\{include\} [./]*_generated/(\S+)$", re.M)
    # The roadmap body is included from the Switching tab, so the scan covers
    # every page of the tree and skips the generated bodies themselves.
    pages = [p for p in sorted((DOCS_DIR / "docs").rglob("*.md"))
             if "_generated" not in p.parts and "_build" not in p.parts]
    found = [name for page in pages
             for name in includes.findall(page.read_text(encoding="utf-8"))]
    assert sorted(found) == sorted(reference_pages.BODIES)


# ----------------------------------------------------------------------
# The parameter map
# ----------------------------------------------------------------------

def test_every_parameter_glob_lands_in_exactly_one_group():
    """The build raises otherwise; this says so without one."""
    groups = reference_pages.parameter_groups()
    placed = [path for _, _, leaves in groups for _, _, members in leaves
              for entry in members for path in entry["paths"]]
    every = [path for entry in help_registry()["parameters"] for path in entry["paths"]]
    assert sorted(placed) == sorted(every)


@pytest.mark.parametrize("paths, fragment", [
    (["nowhere.at_all"], "nowhere.at_all: claimed by 0 leaves"),
    (["phases.*.cell.new", "instrument.geometry.sample_new"], "one entry split across leaves"),
])
def test_the_grouping_fails_what_it_should(paths, fragment):
    """An unplaced glob and an entry split across two leaves each raise by name."""
    entries = help_registry()["parameters"] + [{"paths": paths}]
    with pytest.raises(RuntimeError, match=re.escape(fragment)):
        reference_pages.parameter_groups(entries)


def test_a_glob_two_leaves_claim_raises(monkeypatch):
    """`*` crosses dots, so a careless leaf glob can claim another leaf's paths."""
    entries = [{"paths": ["phases.*.atoms.*.moment.dof*"]}]
    claimed = [glob for _, _, leaves in reference_pages.PARAMETER_GROUPS
               for _, _, globs in leaves for glob in globs]
    assert "phases.*.atoms.*.moment.*" in claimed
    monkeypatch.setattr(reference_pages, "PARAMETER_GROUPS", reference_pages.PARAMETER_GROUPS + (
        ("Extra", "Lead.", ((None, None, ("phases.*.atoms.*",)),)),))
    with pytest.raises(RuntimeError, match="claimed by 2 leaves"):
        reference_pages.parameter_groups(entries)


@pytest.mark.parametrize("text, rendered", [
    ("1-5 μ_B for a 3d ion", "1-5 μ<sub>B</sub> for a 3d ion"),
    ("in `μ_B` as code", "in `μ_B` as code"),
    ("a `crystalaxis_*` path", "a `crystalaxis_*` path"),
    ("lor_size", "lor_size"),
])
def test_notation_renders_outside_code_spans(text, rendered):
    assert reference_pages._notation(text) == rendered


@pytest.mark.parametrize("pages", [
    {"parameters.md": ("Cell and structure",), "elsewhere.md": ("Cell and structure",)},
    {"parameters.md": ("Cell and structure",)},
    {**reference_pages.PARAMETER_PAGES, "elsewhere.md": ("No such group",)},
])
def test_a_group_shown_twice_or_nowhere_raises(monkeypatch, pages):
    """Each group lands on exactly one parameter-map page (WP-2087)."""
    monkeypatch.setattr(reference_pages, "PARAMETER_PAGES", pages)
    with pytest.raises(RuntimeError, match="exactly once"):
        reference_pages.parameter_map()


def test_the_map_shows_every_entry_once_with_its_unit():
    """One table row and one definition per registry entry, across both pages."""
    text = "\n".join(reference_pages.parameter_map(name)
                     for name in reference_pages.PARAMETER_PAGES)
    for entry in help_registry()["parameters"]:
        first = f"`{entry['paths'][0]}`"
        assert text.count(f"| {first}") == 1, entry["paths"]
        assert f"\n{entry['title']}\n: " in text, entry["title"]
        if entry["unit"]:
            row = next(line for line in text.splitlines() if line.startswith(f"| {first}"))
            assert f"| {reference_pages._notation(entry['unit'])} |" in row, row


# ----------------------------------------------------------------------
# The other vocabularies
# ----------------------------------------------------------------------


def test_every_help_arm_has_exactly_one_reference_page():
    """An arm added to `rietx.help` renders on one page, or the build raises."""
    shared = {key for key, _, _ in reference_pages._VOCABULARIES}
    assert not shared & reference_pages._OWN_PAGE
    assert set(help_registry()) == shared | reference_pages._OWN_PAGE


def test_an_arm_on_no_page_raises(monkeypatch):
    monkeypatch.setattr(reference_pages, "_VOCABULARIES", reference_pages._VOCABULARIES[1:])
    with pytest.raises(RuntimeError, match="stage_fields"):
        reference_pages.vocabularies()


def test_the_settings_page_shows_every_entry_of_its_arms():
    text = reference_pages.vocabularies()
    registry = help_registry()
    for key, heading, _ in reference_pages._VOCABULARIES:
        assert f"\n## {heading}\n" in text, heading
        for name, entry in registry[key].items():
            assert f"\n`{name}`\n: {entry['title']}. " in text, (key, name)


def test_the_result_field_pages_show_every_field_under_its_type():
    from rietx.help import RESULT_FIELD_TYPES

    sections = {}
    for page, types in reference_pages.RESULT_FIELD_PAGES.items():
        text = reference_pages.result_field_page(page)
        on_page = dict(zip(re.findall(r"^## (\w+)$", text, flags=re.M),
                           re.split(r"^## \w+$", text, flags=re.M)[1:], strict=True))
        assert list(on_page) == [t for t in RESULT_FIELD_TYPES if t in types], page
        sections.update(on_page)
    assert sorted(sections) == sorted(RESULT_FIELD_TYPES)
    for name, entry in help_registry()["result_fields"].items():
        assert f"\n`{name}`\n: {entry['title']}. " in sections[name.split(".")[0]], name


@pytest.mark.parametrize("pages", [
    {"result-fields.md": ("RefinementResult", "StageResult", "SeriesEntry",
                          "SeriesResult", "ResidualPeak", "FlankEvidence"),
     "elsewhere.md": ("StageResult",)},
    {"result-fields.md": ("RefinementResult",)},
    {"result-fields.md": ("RefinementResult", "StageResult", "SeriesEntry",
                          "SeriesResult", "ResidualPeak", "FlankEvidence"),
     "elsewhere.md": ("NoSuchResult",)},
])
def test_a_result_type_shown_twice_or_nowhere_raises(monkeypatch, pages):
    """Each result type lands on exactly one result-field page."""
    monkeypatch.setattr(reference_pages, "RESULT_FIELD_PAGES", pages)
    with pytest.raises(RuntimeError, match="exactly one page"):
        reference_pages.result_field_page("result-fields.md")


def test_a_result_type_with_no_lead_raises(monkeypatch):
    leads = dict(reference_pages._RESULT_TYPE_LEADS)
    leads.pop("StageResult")
    monkeypatch.setattr(reference_pages, "_RESULT_TYPE_LEADS", leads)
    with pytest.raises(RuntimeError, match="StageResult"):
        reference_pages.result_field_page("result-fields.md")


@pytest.mark.parametrize("pages", [
    {"result-fields.md": ("RefinementResult", "StageResult", "ResidualPeak",
                          "TOFResidualPeak", "FlankEvidence", "StrainAnalysis"),
     "result-fields-series.md": ("SeriesResult",)},
    {"result-fields.md": ("RefinementResult", "StageResult", "ResidualPeak",
                          "TOFResidualPeak", "FlankEvidence", "StrainAnalysis", "SeriesEntry"),
     "result-fields-series.md": ("SeriesEntry", "SeriesResult")},
], ids=["a type on no page", "a type on two pages"])
def test_a_result_type_not_on_exactly_one_page_raises(monkeypatch, pages):
    monkeypatch.setattr(reference_pages, "RESULT_FIELD_PAGES", pages)
    with pytest.raises(RuntimeError, match="SeriesEntry"):
        reference_pages.result_field_page("result-fields.md")


# ----------------------------------------------------------------------
# The plan ladder
# ----------------------------------------------------------------------

def test_every_preset_has_a_ladder_with_every_stage_and_glob():
    """The old tree's hand-drawn ladder dropped a stage; a drawn one cannot."""
    from rietx.strategy.staged import PLAN_PRESETS

    text = reference_pages.plan_ladder()
    sections = re.split(r"^## ", text, flags=re.M)[1:]
    # the family order (WP-2341, A6) closes the page after the presets
    assert sections[-1].startswith("Family order")
    sections = sections[:-1]
    heading = [s.splitlines()[0].strip('`') for s in sections]
    assert heading == list(PLAN_PRESETS)
    for name, section in zip(heading, sections):
        plan = PLAN_PRESETS[name]()
        nodes = re.findall(r'^  s\d+\["(.*)"\]$', section, flags=re.M)
        assert len(nodes) == len(plan.stages)
        for node, stage in zip(nodes, plan.stages):
            lines = node.replace("\\*", "*").split("<br>")
            assert lines[:1 + len(stage.turn_on)] == [stage.name, *stage.turn_on]


def test_the_mode_substitutions_are_what_resolve_plan_runs():
    from rietx.strategy.staged import _MODE_SUBSTITUTES, PLAN_PRESETS, resolve_plan

    text = reference_pages.plan_ladder()
    for (name, mode), twin in _MODE_SUBSTITUTES.items():
        assert resolve_plan(name, mode) == PLAN_PRESETS[twin]()
        assert f"Under `{mode}`, `{name}` runs as `{twin}`." in text


def test_the_geometry_swaps_are_what_resolve_plan_runs():
    """WP-2015: the page states each swap, and resolve_plan makes it."""
    from rietx.strategy.staged import _GEOMETRY_SWAPS, resolve_plan

    text = reference_pages.plan_ladder()
    for (name, kind), (freed, held) in _GEOMETRY_SWAPS.items():
        freed_text = ", ".join(f"`{g}`" for g in freed)
        held_text = ", ".join(f"`{g}`" for g in held)
        assert (f"On a `{kind}` geometry, `{name}` frees {freed_text} in place "
                f"of {held_text} in the stage that frees the zero, under "
                "every mode.") in text
        for mode in ("rietveld", "lebail", "pawley"):
            plan = resolve_plan(name, mode, kind)
            stage = next(s for s in plan.stages
                         if set(freed) <= set(s.turn_on))
            assert not set(held) & set(stage.turn_on)
            assert not set(held) & {g for s in plan.stages for g in s.turn_on}


# ----------------------------------------------------------------------
# The diagnostic index
# ----------------------------------------------------------------------

def test_the_index_holds_every_code_the_skill_walk_finds():
    """Two walks of one source; the index's must not be the narrower."""
    import ast

    from tests.skill_surface import diagnostic_codes, is_engine_source

    root = reference_pages.SOURCE_ROOT.parent.parent
    skill = set()
    for path in (root / "src" / "rietx").rglob("*.py"):
        rel = path.relative_to(root).as_posix()
        if is_engine_source(rel):
            skill |= diagnostic_codes(ast.parse(path.read_text(encoding="utf-8")))
    index = reference_pages.diagnostic_index()
    assert skill <= set(index), sorted(skill - set(index))


def test_the_index_reaches_the_shapes_a_keyword_walk_misses(tmp_path):
    """A `GuardFinding` constructor's code, a `*_CODES` table (annotated too),
    a level, and whether a site passes a `where` (WP-2037)."""
    pkg = tmp_path / "rietx"
    (pkg / "gui").mkdir(parents=True)
    (pkg / "a.py").write_text(
        'X_CODES = (("ONE_CODE", "ONE_OMITTED"),)\n'
        "def f():\n"
        '    GuardFinding("GUARD_CODE", (), 0.0, "")\n'
        '    Diagnostic(level="warning", code="KW_CODE", message="")\n'
        '    Diagnostic(level=lv, code="RUN_CODE", where=paths, message="")\n'
        '    Diagnostic(level="info", code="EMPTY_CODE", where=[], message="")\n'
        '    Diagnostic(code="SPLAT_CODE", **kw)\n', encoding="utf-8")
    (pkg / "gui" / "b.py").write_text('E(code="GUI_CODE")\n', encoding="utf-8")
    (pkg / "c.py").write_text('_Y_CODES: tuple = ("KW_CODE", "TYPED_CODE")\n', encoding="utf-8")
    index = reference_pages.diagnostic_index(pkg)
    assert sorted(index) == ["EMPTY_CODE", "GUARD_CODE", "KW_CODE", "ONE_CODE", "ONE_OMITTED",
                             "RUN_CODE", "SPLAT_CODE", "TYPED_CODE"]
    assert index["KW_CODE"]["levels"] == {"warning"}
    assert index["RUN_CODE"]["levels"] == {""}
    assert index["GUARD_CODE"]["levels"] == set()
    # a literal empty `where` names no path; a splat or a helper cannot be read
    assert {c: index[c]["where"] for c in ("RUN_CODE", "KW_CODE", "EMPTY_CODE", "SPLAT_CODE",
                                           "GUARD_CODE")} == {
        "RUN_CODE": {True}, "KW_CODE": {False}, "EMPTY_CODE": {False}, "SPLAT_CODE": set(),
        "GUARD_CODE": set()}
    # A table that only lists a code raised elsewhere does not raise it.
    assert index["KW_CODE"]["files"] == {"rietx/a.py"}
    assert index["TYPED_CODE"]["files"] == {"rietx/c.py"}


def _misfiled_links(text: str, index: dict, where: str) -> list[str]:
    """Each link into a diagnostic page whose page is not the one that files its code."""
    link = re.compile(r"(diagnostics(?:-[a-z]+)*)(?:\.md|\.html)?#([A-Za-z0-9_-]+)")
    breaches = []
    for stem, anchor in link.findall(text):
        code = anchor.upper().replace("-", "_")
        if code in index and reference_pages.diagnostic_group(index[code]["files"], code) != stem:
            breaches.append(f"{where}: {stem}#{anchor}")
    return breaches


def test_every_link_into_a_diagnostic_page_names_the_page_that_files_the_code():
    """A code that changes page leaves its links in the manual and the tutorials
    on the old one, and a link to a page that no longer holds the anchor opens
    at the page's top.  Sphinx sees the manual's links; only this sees the
    tutorials' absolute ones."""
    index = reference_pages.diagnostic_index()
    root = DOCS_DIR.parent
    paths = [*sorted((DOCS_DIR / "docs").rglob("*.md")),
             *sorted((root / "examples" / "tutorials").glob("*.py"))]
    paths = [p for p in paths if "_generated" not in p.parts and "_build" not in p.parts]
    breaches = [b for p in paths
                for b in _misfiled_links(p.read_text(encoding="utf-8"), index,
                                         p.relative_to(root).as_posix())]
    assert not breaches, "\n".join(breaches)
    # the check can fail: a link on the page a code left, in both spellings
    stale = ("[a](diagnostics-refinement.md#stage_max_iter) "
             "[b](https://x/docs/stable/reference/diagnostics-series.html#stage-max-iter)")
    assert _misfiled_links(stale, index, "t.md") == [
        "t.md: diagnostics-refinement#stage_max_iter",
        "t.md: diagnostics-series#stage-max-iter"]


def test_the_index_is_one_link_per_code_in_order():
    """The index page is a bare list (ruled 2026-12-15, WP-2371): each line one
    code linked to its own section, and nothing else, so the page stays under
    the page contract's cap as codes are added.  Which page files a code is
    `test_every_link_into_a_diagnostic_page_names_the_page_that_files_the_code`'s."""
    index = reference_pages.diagnostic_index()
    stems = {stem for stem, _title, _areas in reference_pages.DIAGNOSTIC_GROUPS}
    item = re.compile(r"- \[`([A-Z0-9_]+)`\]\((diagnostics-[a-z]+)\.md#([a-z0-9_]+)\)")
    rows = [line for line in reference_pages.diagnostic_page().splitlines()
            if line.startswith("- ")]
    matches = [item.fullmatch(row) for row in rows]
    assert all(matches), [row for row, m in zip(rows, matches) if not m][:3]
    assert [m.group(1) for m in matches] == sorted(index)
    wrong = [m.group(0) for m in matches
             if m.group(2) not in stems or m.group(3) != m.group(1).lower()]
    assert not wrong, wrong[:3]


def test_the_index_names_each_area_page_by_its_title():
    """The table that carried each area's title is gone, so the committed page's
    hand-written list of areas is where a title shows; it follows the source."""
    page = (REFERENCE_DIR / "diagnostics.md").read_text(encoding="utf-8")
    listed = re.findall(r"^- \[([^\]]+)\]\((diagnostics-[a-z]+)\.md\):", page, re.M)
    assert sorted(listed, key=lambda pair: pair[1]) == sorted(
        ((title, stem) for stem, title, _areas in reference_pages.DIAGNOSTIC_GROUPS),
        key=lambda pair: pair[1])


# ----------------------------------------------------------------------
# The project tree
# ----------------------------------------------------------------------

def test_the_tree_names_every_writer_constant():
    text = reference_pages.project_tree()
    for module, constant, _ in reference_pages.PROJECT_ENTRIES + reference_pages.RUN_ENTRIES:
        assert f"`{module}.{constant}`" in text


def test_a_created_file_no_row_names_raises(monkeypatch):
    """A new file in a fresh project fails the build until a row describes it."""
    rows = tuple(r for r in reference_pages.PROJECT_ENTRIES if r[1] != "HISTORY_FILE")
    monkeypatch.setattr(reference_pages, "PROJECT_ENTRIES", rows)
    with pytest.raises(RuntimeError, match="history.jsonl"):
        reference_pages.project_tree()


# ----------------------------------------------------------------------
# The roadmap
# ----------------------------------------------------------------------

ROADMAP_SAMPLE = """\
## Milestones

| Milestone | Scope | Status | Acceptance |
|---|---|---|---|
| v1.9 | A cut | ✅ **shipped 2026-10-14** ([record](milestones/v1.9.md)) | rows |
| v1.10 | The next release | 🔄 **accumulating since 2026-10-14** ([record](milestones/v1.10.md)) | x |
| magnetic | The moment (was v1.6): the satellite — [§ m](#magnetic) | 🔄 **opened 2026-09-18** ([record](milestones/magnetic.md)) | rows |
| rietview | rietview (was v1.7): the figure — [WPs](wp/README.md#x): 1801 | ⬜ **queued 2026-09-27** | x |

## Work packages
"""


def test_the_roadmap_keeps_named_milestones_and_drops_maintainer_links():
    rows = reference_pages._milestone_rows(ROADMAP_SAMPLE)
    assert rows == [
        {"name": "magnetic", "scope": "The moment: the satellite",
         "status": "opened 2026-09-18", "record": "milestones/magnetic.md"},
        {"name": "rietview", "scope": "rietview: the figure",
         "status": "queued 2026-09-27", "record": None},
    ]


def test_every_export_has_one_tier_in_the_api_reference():
    """`rietx.__all__` is the floor: a new export lands in the third tier
    until the skill's index places it, and none is listed twice."""
    import rietx

    tiers = reference_pages.api_tiers()
    heads = [name.split(".")[1] for _, sections, _ in tiers for _, names in sections
             for name in names if name.count(".") == 1]
    assert set(rietx.__all__) <= set(heads), sorted(set(rietx.__all__) - set(heads))
    # the last tiers are the pages of types, one a page
    cut = -len(reference_pages.TYPE_PAGES)
    third = [n for _, s, _ in tiers[cut:] for _, names in s for n in names]
    assert len(third) == len(set(third))
    assert not set(third) & {n for _, s, _ in tiers[:cut] for _, ns in s for n in ns}


#: A Python-domain directive's opening line: its kind, then its argument.
_PY_DIRECTIVE = re.compile(r"^`{3,}\{py:(\w+)\} (\S+?)(\(.*)?$", re.M)
#: Its module, the option every entry opens with.
_PY_MODULE = re.compile(r"^`{3,}\{py:\w+\} \S+.*\n:module: (\S+)$", re.M)
#: A `py:fields` body (docs/py_fields.py): one `name: annotation = default` a
#: line, after any option line, then a blank line and what the fields mean.
_PY_FIELDS = re.compile(r"^```\{py:fields\}\n(.*?)\n```$", re.M | re.S)
_FIELD = re.compile(r"^(\w+): (.*?)(?: = (.*))?$")


def _api_bodies() -> str:
    return "\n".join(build() for name, build in reference_pages.BODIES.items()
                     if name.startswith("api"))


def _api_names() -> list[tuple[str, str | None]]:
    """(dotted name, technique) for every entry, in reading order."""
    return [(n, technique) for _, sections, technique in reference_pages.api_tiers()
            for _, names in sections for n in names]


def test_every_api_name_is_a_python_object_with_the_skills_signature():
    """Each name is a `py:` directive (WP-2022) under its own module, and its
    signature is the one `docs/skill/make_api_index.py` prints for it: the
    manual and the skill's index read one builder, so they cannot disagree."""
    index = reference_pages._api_index()
    text = _api_bodies()
    modules = [m[1] for m in _PY_MODULE.finditer(text)]
    directives = list(_PY_DIRECTIVE.finditer(text))
    assert len(modules) == len(directives)
    found = {("rx." if module == "rx" else module + ".") + m[2]: (m[1], m[3] or "")
             for module, m in zip(modules, directives, strict=True)}
    names = {n for n, _ in _api_names()}
    assert set(found) == names, sorted(set(found) ^ names)
    bullet = re.compile(r"^- `([^`]+)`")
    compared = 0
    for name, (kind, signature) in found.items():
        if kind in ("function", "method") or (kind == "class" and signature):
            assert f"{name}{signature}" == bullet.match(index._entry(name))[1], name
            compared += 1
    assert compared > 50


def test_every_models_fields_are_its_attributes():
    """The fields `make_api_index` lists for each model and dataclass are the
    lines of the `py:fields` the page nests under it, with the same annotation
    and default, and a technique's fields left to the technique's tier."""
    index = reference_pages._api_index()
    checked = 0
    for name, technique in _api_names():
        found = _PY_FIELDS.search(reference_pages._api_entry(index, name, technique))
        if not found:
            continue
        signatures = found[1].partition("\n\n")[0]
        fields = [_FIELD.match(line).groups() for line in signatures.splitlines()
                  if not line.startswith(":")]
        obj = index._resolve(name)
        skip = index.TECHNIQUE_FIELDS.get(name, frozenset()) if technique is None else frozenset()
        parts = (index.model_field_parts(obj, skip) if hasattr(obj, "model_fields")
                 else index.dataclass_field_parts(obj))
        assert fields == parts, name
        checked += 1
    assert checked > 100


def test_a_classmethod_says_it_is_one():
    """`Structure.from_cif` is called on the class, `Refinement.fit` on an
    instance, and the page tells them apart."""
    index = reference_pages._api_index()
    assert ":classmethod:" in reference_pages._api_entry(index, "rx.Structure.from_cif")
    assert ":classmethod:" not in reference_pages._api_entry(index, "rx.Refinement.fit")


def test_a_name_described_twice_is_indexed_once(monkeypatch):
    """A second description of one object fails a `-W` build, so a name an
    earlier tier already described renders with `:no-index:`."""
    tiers = [("Everyday calls", [("Reading data", ["rx.read_pattern"]), ("Refinement", []),
                                 ("Results", []), ("Peaks and indexing", [])], None),
             ("A technique", [("Its calls", ["rx.read_pattern", "rx.diagnose"])], "series"),
             ("Another", [("Its calls", ["rx.diagnose"])], "io"),
             ("A third", [("Its calls", ["rx.capabilities"])], "magnetic"),
             ("api-types.md", [("", ["rx.refine"])], None)]
    monkeypatch.setattr(reference_pages, "api_tiers", lambda: tiers)
    assert ":no-index:" not in reference_pages.api_everyday()
    blocks = [b for b in reference_pages.api_techniques().split("\n\n") if "{py:" in b]
    assert [":no-index:" in b for b in blocks] == [True, False]
    # and a name the first technique page described is a repeat on the second
    assert ":no-index:" in reference_pages.api_files()


def test_the_technique_pages_hold_every_technique_name_once():
    """`TECHNIQUE_PAGE_STARTS` cuts the technique tiers into three pages."""
    def described(text):
        return [m[2] for m in _PY_DIRECTIVE.finditer(text) if m[1] != "fields"]

    names = [reference_pages._api_module(name)[1] for _, sections, key in reference_pages.api_tiers()
             if key for _, listed in sections for name in listed]
    pages = [described(build()) for build in (reference_pages.api_techniques, reference_pages.api_files,
                                              reference_pages.api_magnetic)]
    assert all(pages)
    assert sum(pages, []) == names


def test_each_page_of_types_holds_its_own_modules_names(monkeypatch):
    """`TYPE_PAGES` files a name under the longest module prefix, a row naming
    the export first, and what no row holds under `rietx`."""
    pages = {"a.md": (("Named", ("rx.PhaseQuantity",)), ("Other", ("rietx",))),
             "b.md": (("Results", ("rietx.schemas.results",)),)}
    monkeypatch.setattr(reference_pages, "TYPE_PAGES", pages)
    names = ["rx.PhaseQuantity", "rx.CellVolume", "rx.TieSpec", "rx.__version__"]
    assert reference_pages._type_tiers(names) == [
        ("a.md", [("Named", ["rx.PhaseQuantity"]), ("Other", ["rx.TieSpec", "rx.__version__"])], None),
        ("b.md", [("Results", ["rx.CellVolume"])], None)]
    with pytest.raises(RuntimeError, match="TYPE_PAGES.*rietx.schemas.results"):
        reference_pages._type_tiers(["rx.PhaseQuantity", "rx.TieSpec"])


@pytest.mark.parametrize("keys", [["io"], ["io", "magnetic"], ["series", "magnetic", "io"]])
def test_a_technique_page_start_that_is_gone_or_first_stops_the_build(monkeypatch, keys):
    monkeypatch.setattr(reference_pages, "api_tiers", lambda: [
        ("Everyday calls", [], None), *((key, [], key) for key in keys),
        ("api-types.md", [], None)])
    for page in (reference_pages.api_techniques, reference_pages.api_files, reference_pages.api_magnetic):
        with pytest.raises(RuntimeError, match="TECHNIQUE_PAGE_STARTS"):
            page()


def test_the_everyday_tier_is_cut_into_four_pages_with_each_call_once(monkeypatch):
    """The four everyday pages hold the tier's sections in reading order, each
    section on one page, and a call placed in two sections is described once
    (`:no-index:` on the second), also across a page boundary."""
    tiers = [("Everyday calls", [("Reading data", ["rx.read_pattern"]),
                                 ("Refinement", ["rx.refine"]),
                                 ("Results", ["rx.diagnose"]),
                                 ("Peaks and indexing", ["rx.read_pattern", "rx.capabilities"])], None),
             ("Everything else in rx", [("", ["rx.Structure"])], None)]
    monkeypatch.setattr(reference_pages, "api_tiers", lambda: tiers)
    pages = [reference_pages.api_everyday(), reference_pages.api_refinement(),
             reference_pages.api_results(), reference_pages.api_indexing_export()]
    assert [p.count("{py:") for p in pages] == [1, 1, 1, 2]
    assert "## Reading data" in pages[0] and "## Refinement" in pages[1]
    assert "## Results" in pages[2] and "## Peaks and indexing" in pages[3]
    blocks = [b for b in pages[3].split("\n\n") if "{py:" in b]
    assert [":no-index:" in b for b in blocks] == [True, False]


def test_a_section_added_between_the_page_starts_lands_on_the_page_before(monkeypatch):
    """A page opens at its named section, so a new section follows the one
    above it in the reading order and is never dropped from every page."""
    sections = [("Reading data", ["rx.read_pattern"]), ("New", ["rx.diagnose"]),
                ("Refinement", ["rx.refine"]),
                ("Results", ["rx.capabilities"]), ("Peaks and indexing", ["rx.Structure"])]
    monkeypatch.setattr(reference_pages, "api_tiers",
                        lambda: [("Everyday calls", sections, None)])
    assert "## New" in reference_pages.api_everyday()
    assert "## New" not in reference_pages.api_refinement()


@pytest.mark.parametrize("titles", [
    ["Reading data", "Refinement", "The result", "Peaks and indexing"],
    ["Reading data", "Refinement", "Results", "Indexing"],
    ["Reading data", "Refinement", "Peaks and indexing", "Results"],
    ["Refinement", "Results", "Peaks and indexing"],
])
def test_a_page_start_that_is_renamed_or_moved_stops_the_build(monkeypatch, titles):
    """A renamed or reordered section would leave one everyday page empty and
    repeat its sections on another, so every page's build refuses it."""
    monkeypatch.setattr(reference_pages, "api_tiers", lambda: [
        ("Everyday calls", [(title, ["rx.diagnose"]) for title in titles], None)])
    for page in (reference_pages.api_everyday, reference_pages.api_refinement,
                 reference_pages.api_results,
                 reference_pages.api_indexing_export):
        with pytest.raises(RuntimeError, match="EVERYDAY_PAGE_STARTS"):
            page()


# ----------------------------------------------------------------------
# A Parameters list under each call (WP-2024): the parser, the rendering and
# the gate that every argument has an entry
# ----------------------------------------------------------------------

def _documented(a, b=2, *rest, **kw):
    """Summary line.

    Parameters
    ----------
    a
        The first, over
        two lines.
    b : int
        The second, with a ``code`` span and :meth:`Refinement.fit`.
    *rest, **kw
        Passed on.

    Notes
    -----
    unindented prose under a heading of its own is not an argument
    """


def test_a_parameters_section_is_one_entry_per_name_and_stops_at_a_heading():
    entries = reference_pages.parameter_entries(_documented)
    assert [name for name, _ in entries] == ["a", "b", "*rest", "**kw"]
    assert entries[0][1] == "The first, over two lines."
    assert reference_pages.call_arguments(_documented) == ["a", "b", "*rest", "**kw"]
    assert reference_pages.parameter_entries(reference_pages.parameter_entries) == []


def test_a_call_with_no_summary_line_keeps_its_fields_out_of_the_options():
    """MyST reads `:name: value` lines straight under the directive as options,
    so a body that opens on a doc field is set off by a blank line."""
    text = reference_pages._directive("function", "f(a)", ":param a: A.",
                                      options={"module": "rx"})
    assert text.splitlines()[1:4] == [":module: rx", "", ":param a: A."]


def test_an_entry_renders_as_a_doc_field_with_its_markup_as_code():
    """The Python domain draws `:param:` fields as the Parameters list; a
    variadic name's stars are escaped, or they would open emphasis."""
    fields = reference_pages._parameter_fields(reference_pages._api_index(), _documented)
    assert fields.splitlines() == [
        ":param a: The first, over two lines.",
        ":param b: The second, with a `code` span and `Refinement.fit`.",
        r":param \*rest: Passed on.",
        r":param \*\*kw: Passed on.",
    ]
    entry = reference_pages._api_entry(reference_pages._api_index(), "rx.Refinement.fit")
    assert "\n:param data: " in entry


def test_unindented_prose_inside_the_section_reads_as_a_name_the_gate_refuses():
    """The failure the heading rule in CONTRIBUTING.md prevents, made on purpose."""
    def stray(a):
        """Summary.

        Parameters
        ----------
        a
            The one argument.

        A paragraph of rationale with no heading above it.
        """
    names = [name for name, _ in reference_pages.parameter_entries(stray)]
    assert set(names) - set(reference_pages.call_arguments(stray)) == {
        "A paragraph of rationale with no heading above it."}


def _api_calls() -> dict:
    """Every name the API pages draw with a signature, once, in reading order."""
    index = reference_pages._api_index()
    calls = {}
    for name, _ in _api_names():
        obj = index._resolve(name)
        if name not in calls and reference_pages.documented_call(obj):
            calls[name] = obj
    return calls


def _stray_entries(calls: dict) -> list[str]:
    """Entries naming no argument of their call, saying nothing, or naming an
    argument an earlier entry already described."""
    stray = []
    for name, obj in calls.items():
        seen = set()
        for arg, text in reference_pages.parameter_entries(obj):
            if arg not in reference_pages.call_arguments(obj) or not text or arg in seen:
                stray.append(f"{name}: {arg!r}")
            seen.add(arg)
    return stray


def _undescribed(calls: dict) -> list[str]:
    """`name(argument)` for each argument of a call that has no entry."""
    return sorted(f"{name}({arg})" for name, obj in calls.items()
                  for arg in reference_pages.call_arguments(obj)
                  if arg not in {a for a, _ in reference_pages.parameter_entries(obj)})


def test_every_parameters_entry_names_an_argument_of_its_call():
    """An entry for an argument the signature lacks describes nothing."""
    calls = _api_calls()
    assert len(calls) > 90
    stray = _stray_entries(calls)
    assert not stray, ("Parameters entries naming no argument, saying nothing, or given twice:\n"
                       + "\n".join(stray))


def test_every_argument_on_the_api_pages_has_an_entry():
    """With no exceptions: WP-2026 emptied the baseline the gate landed with."""
    missing = _undescribed(_api_calls())
    assert not missing, (
        "arguments with no Parameters entry (CONTRIBUTING.md § A Parameters section "
        "under each call):\n" + "\n".join(missing))


def _empty_entry(a, b):
    """Summary.

    Parameters
    ----------
    a
    b
        The second.
    """


def _undocumented_b(a, b):
    """Summary.

    Parameters
    ----------
    a
        The first.
    """


def test_the_gate_refuses_an_entry_that_says_nothing():
    assert _stray_entries({"f": _empty_entry}) == ["f: 'a'"]


def test_the_gate_refuses_an_argument_described_twice():
    """What a merge that keeps both sides of an entry leaves behind."""
    def twice(a):
        """Summary.

        Parameters
        ----------
        a
            Off by default.
        a
            On by default.
        """
    assert _stray_entries({"f": twice}) == ["f: 'a'"]


@pytest.mark.parametrize("doc, message", [
    ("S.\n\nParameters\n----------\na\n    One.\n\nParameters\n----------\na\n    Two.",
     "two Parameters sections"),
    ("Parameters\n----------\na\n    One.", "no summary line"),
    ("S.\n\nParameters\n----------\na\n    One.\n\n    Notes\n    -----\n    Why.",
     "the heading 'Notes' is indented"),
])
def test_a_section_the_page_would_misprint_is_refused(doc, message):
    def call(a):
        pass
    call.__doc__ = doc
    with pytest.raises(ValueError, match=message):
        reference_pages.parameter_entries(call)


def test_the_window_tolerance_entry_states_the_code_s_default():
    """The one entry that restates a number the signature does not show."""
    from rietx.model.forward import WINDOW_AREA_TOL

    entries = dict(reference_pages.parameter_entries(
        reference_pages._api_index()._resolve("rx.Refinement.run_stage")))
    assert f"``None`` takes {WINDOW_AREA_TOL}," in entries["window_area_tol"]


def test_the_gate_names_an_argument_with_no_entry():
    assert _undescribed({"f": _undocumented_b}) == ["f(b)"]


# ----------------------------------------------------------------------
# What each field of a model means (WP-2027): the Attributes section of its
# class, or the entry `rietx.help` holds, and the gate over both
# ----------------------------------------------------------------------

def _undescribed_baseline() -> tuple[frozenset[str], int]:
    spec = importlib.util.spec_from_file_location(
        "undescribed_fields", DOCS_DIR / "undescribed_fields.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.UNDESCRIBED_FIELDS, module.UNDESCRIBED_CAP


def _api_models() -> dict:
    """Every model and dataclass the API pages draw, once, in reading order."""
    index = reference_pages._api_index()
    models = {}
    for name, _ in _api_names():
        obj = index._resolve(name)
        if name not in models and reference_pages.documented_model(obj):
            models[name] = obj
    return models


def _stray_field_entries(models: dict) -> list[str]:
    """Attributes entries naming no field of their class, saying nothing, given
    twice, or restating a field `rietx.help` describes."""
    stray = []
    for name, cls in models.items():
        fields = set(reference_pages.field_names(cls))
        owned = (fields if reference_pages.fields_owner(name)
                 else set(reference_pages.owned_fields(name, cls)))
        seen = set()
        for field, text in reference_pages.field_entries(cls):
            if field not in fields or not text or field in seen:
                stray.append(f"{name}: {field!r}")
            elif field in owned:
                stray.append(f"{name}: {field!r} is described in rietx.help")
            seen.add(field)
    return stray


def _field_baseline_problems(models: dict, baseline: frozenset[str], cap: int) -> list[str]:
    """Both ways, plus the size: a field nothing describes and no baseline line
    names, a baseline line whose field is described or gone, and a baseline
    whose size is not its cap."""
    missing = set()
    for name, cls in models.items():
        if reference_pages.fields_owner(name):
            continue
        described = ({field for field, _ in reference_pages.field_entries(cls)}
                     | set(reference_pages.owned_fields(name, cls)))
        missing |= {f"{name}.{field}" for field in reference_pages.field_names(cls)
                    if field not in described}
    problems = []
    if missing - baseline:
        problems.append("fields with no Attributes entry (CONTRIBUTING.md § An Attributes "
                        "section under each model):\n" + "\n".join(sorted(missing - baseline)))
    if baseline - missing:
        problems.append("described or gone, so delete their lines from "
                        "docs/undescribed_fields.py:\n" + "\n".join(sorted(baseline - missing)))
    if len(baseline) != cap:
        problems.append(
            f"docs/undescribed_fields.py holds {len(baseline)} lines against its cap of {cap}: "
            "the baseline only shrinks, so a new field gets an entry, and a deleted line "
            "lowers UNDESCRIBED_CAP in the same commit")
    return problems


def test_every_attributes_entry_names_a_field_help_does_not_own():
    models = _api_models()
    assert len(models) > 150
    stray = _stray_field_entries(models)
    assert not stray, ("Attributes entries naming no field, saying nothing, given twice, or "
                       "restating rietx.help:\n" + "\n".join(stray))


def test_every_field_on_the_api_pages_is_described_or_in_the_baseline():
    """`docs/undescribed_fields.py` holds what is still to write, and only shrinks."""
    problems = _field_baseline_problems(_api_models(), *_undescribed_baseline())
    assert not problems, "\n\n".join(problems)


def test_every_model_help_describes_in_part_or_whole_is_on_the_api_pages():
    """`FIELD_PATHS` and `FIELD_ARMS` name live models, each path resolves at
    least one field, and each arm holds exactly its model's fields."""
    import rietx.help

    models = _api_models()
    for name in reference_pages.FIELD_PATHS:
        assert reference_pages.owned_fields(name, models[name]), name
    for name, (arm, _) in reference_pages.FIELD_ARMS.items():
        fields = set(reference_pages.field_names(models[name]))
        assert fields <= set(getattr(rietx.help, arm)), name


@dataclasses.dataclass
class _Model:
    """Summary.

    Attributes
    ----------
    a, b
        Both of them, with ``code``.
    """

    a: int
    b: int
    c: int = 0


def test_a_models_fields_render_under_their_signatures():
    index = reference_pages._api_index()
    assert reference_pages._field_text(index, "m.Model", _Model, ["a", "b", "c"]).splitlines() == [
        ":field a: Both of them, with `code`.", ":field b: Both of them, with `code`."]
    # neighbours on one help entry share a line, with the unit and a link
    cell = reference_pages._api_entry(index, "rx.Cell")
    assert ("\n\n:field a, b, c: Lattice parameter a, b, c (Å). "
            "See [Cell](parameters.md#cell).\n") in cell
    # a model help.py describes whole gets the link alone
    result = reference_pages._api_entry(index, "rx.RefinementResult")
    assert "described under [Result fields](result-fields.md#refinementresult)." in result
    assert ":field " not in result


@dataclasses.dataclass
class _Child(_Model):
    """Summary of the child.

    Attributes
    ----------
    b
        The child's reading.
    d
        Its own.
    """

    d: int = 0


def test_an_inherited_field_shows_its_base_s_entry_unless_the_subclass_has_one():
    index = reference_pages._api_index()
    assert reference_pages._field_text(index, "m.Child", _Child, ["a", "b", "c", "d"]).splitlines() == [
        ":field a: Both of them, with `code`.", ":field b: The child's reading.",
        ":field d: Its own."]
    # the base's entry counts for the gate, and is not a stray name on the subclass
    assert _field_baseline_problems({"m": _Child}, frozenset({"m.c"}), 1) == []
    assert _stray_field_entries({"m": _Child}) == []


@pytest.mark.parametrize("baseline, cap, fragment", [
    (frozenset(), 0, "no Attributes entry"),
    (frozenset({"m.c", "m.a"}), 2, "described or gone"),
    (frozenset({"m.c"}), 2, "against its cap of 2"),
])
def test_the_field_gate_refuses(baseline, cap, fragment):
    problems = _field_baseline_problems({"m": _Model}, baseline, cap)
    assert len(problems) == 1 and fragment in problems[0], problems


def test_the_field_gate_passes_a_baseline_at_its_cap():
    assert _field_baseline_problems({"m": _Model}, frozenset({"m.c"}), 1) == []


def test_the_field_gate_refuses_an_entry_that_describes_nothing_or_restates_help():
    from rietx import Cell

    class Wrong(Cell):
        """Summary.

        Attributes
        ----------
        a
            Restated.
        gone
            No such field.
        """
    assert _stray_field_entries({"rx.Cell": Wrong}) == [
        "rx.Cell: 'a' is described in rietx.help", "rx.Cell: 'gone'"]


def test_an_attributes_name_line_with_a_description_on_it_is_refused():
    """`shift : float — the largest …` would lose its sentence, since what
    follows the colon is dropped as a type."""
    class Loses:
        """Summary.

        Attributes
        ----------
        shift : float — the largest component.
        """
    with pytest.raises(ValueError, match="more than the name"):
        reference_pages.field_entries(Loses)


# ----------------------------------------------------------------------
# The foreign-name map: hand-written, and checked against the code that reads
# and writes each format
# ----------------------------------------------------------------------

#: Column -> the modules whose string constants hold that format's names.
FOREIGN_CODE = {
    "GSAS-II": ("io/projects/gsas2.py", "io/instrument_profile.py",
                "io/instrument_tof.py", "io/recipe.py"),
    "GSAS": ("io/projects/gsas.py", "io/instrument_profile.py"),
    "TOPAS": ("io/projects/topas.py", "io/projects/topas_input.py",
              "io/projects/topas_refined.py", "io/projects/coverage.py"),
    "FullProf": ("io/projects/fullprof.py",),
}


def _string_constants(rel: str) -> set[str]:
    """Every string literal in a module that is not a docstring."""
    import ast

    tree = ast.parse((reference_pages.SOURCE_ROOT / rel).read_text(encoding="utf-8"))
    docstrings = {id(node.body[0].value) for node in ast.walk(tree)
                  if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef)
                  and node.body and isinstance(node.body[0], ast.Expr)}
    return {node.value for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and isinstance(node.value, str)
            and id(node) not in docstrings}


#: A FullProf column header the reader's module quotes, ``#: ``! Lambda1 ...``.
_PCR_HEADER = re.compile(r"``!([^`]*)")


def _pcr_header_names(rel: str) -> set[str]:
    """Every name on a ``!`` column header the module quotes from a `.pcr`.

    The FullProf reader cuts at ``!``, so the format's own names live in these
    quoted headers rather than in string constants, and its constants are
    mostly rietx's lowercase keys (`x`, `biso`, `scale`).
    """
    text = (reference_pages.SOURCE_ROOT / rel).read_text(encoding="utf-8")
    return {name for header in _PCR_HEADER.findall(text) for name in header.split()}


def _foreign_table() -> tuple[list[str], list[list[str]]]:
    text = (REFERENCE_DIR / "foreign-names.md").read_text(encoding="utf-8")
    rows = [[c.strip() for c in line.strip().strip("|").split("|")]
            for line in text.splitlines() if line.startswith("| ")]
    return rows[0], [r for r in rows[1:] if not set(r[0]) <= {"-", " "}]


def test_every_foreign_name_is_one_its_reader_or_writer_uses():
    header, rows = _foreign_table()
    assert header[1:] == list(FOREIGN_CODE)
    unknown = []
    for column, modules in FOREIGN_CODE.items():
        known = set().union(*(_string_constants(m) for m in modules))
        if column == "FullProf":
            # Exact case: folded, `X` matched rietx's own `x` key, not FullProf's.
            known = set().union(*(_pcr_header_names(m) for m in modules))
        for row in rows:
            for name in re.findall(r"`([^`]+)`", row[header.index(column)]):
                found = name in known or any(k.startswith(f"{name}(") for k in known)
                if not found:
                    unknown.append(f"{column} {name!r} (row {row[0]})")
    assert not unknown, "names no reader or writer of the format uses:\n" + "\n".join(unknown)


def test_every_rietx_path_in_the_foreign_map_is_a_parameter():
    from fnmatch import fnmatchcase

    from rietx.help import PARAMETER_HELP

    _, rows = _foreign_table()
    for row in rows:
        first = re.findall(r"`([^`]+)`", row[0])[0]
        assert any(fnmatchcase(first, glob) or fnmatchcase(glob, first)
                   for glob in PARAMETER_HELP), first


def test_the_roadmap_page_links_nothing_inside_the_planning_tree():
    text = reference_pages.roadmap_page()
    assert re.findall(r"\]\((?!https://)[^)]*\)", text) == []
    assert "| magnetic |" in text
