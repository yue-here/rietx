"""Collate WP-2004's inventory into inventory.json (task 1; no tiers).

    .venv/bin/python docs/wp/2004-batch/collate_inventory.py              # writes inventory.json
    .venv/bin/python docs/wp/2004-batch/collate_inventory.py --skeleton   # prints the ids a judgement needs

One item per gate, action kind, abstention kind, basis kind and Layer-1 template the
report can emit; per audit-table row the WP owns (the report's constants, codes,
suggestion sites and `Refinement.summary` defaults, plus WP-2002's B13 hand-off); and
per number the table cannot see (a numeric default at an unseated report function, a
literal compared against inside `report/`, an array).  Everything mechanical is derived
from the tree, as WP-2005's script does: vocabularies from the `Literal` types, rows and
tiers from `rietx._audit.ROWS`, codes from `docs/reference_pages.diagnostic_index()`,
definitions and readers by AST.

The only hand-written input is `judgements.json` beside this file: per item what it
withholds or asserts, what a caller sees without it, and for a literal its role.  The
script stops on an item with no judgement, and on a judgement for an item the tree no
longer has, so a change in the tree is a failure, not a silent omission.
"""
from __future__ import annotations

import ast
import json
import sys
import typing
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent.parent
sys.path.insert(0, str(REPO / "docs"))
from reference_pages import diagnostic_index  # noqa: E402

from rietx import _audit  # noqa: E402
from rietx.report import layer1  # noqa: E402
from rietx.report import schemas as report_schemas  # noqa: E402

SRC = REPO / "src" / "rietx"
REPORT = SRC / "report"
#: The vocabularies the report emits, each a `Literal` in report/schemas.py.
VOCABULARIES = ("GateCode", "ActionKind", "AbstentionKind", "BasisKind")
#: Row-name prefixes this WP owns (`_audit.WALKED`: report, purposes.py; its comment:
#: schemas/results.py and schemas/suggest.py, and optimize/statistics.py's report-facing rows).
OWNED = ("rietx.report.", "rietx.purposes.", "rietx.schemas.results.",
         "rietx.schemas.suggest.", "rietx.optimize.statistics.")
#: WP-2002's batch class B13, ruled yes (2002-batch/rulings.md): 15 rows handed to this WP.
B13 = ("rietx.background.diagnostics.COVERAGE_", "rietx.background.diagnostics.CUTOFF_",
       "rietx.optimize.identifiability.", "rietx.refine.MAGNETIC_TICK_PURITY")
#: Action rows on record fields are WP-2002's (the stage's record), already tiered there.
ACTION_OWNER_2002 = ("rietx.schemas.results.StageResult.", "rietx.schemas.results.RefinementResult.",
                     "rietx.schemas.results.Statistics.")
#: Arithmetic identities and halving/doubling, never listed as a literal.
TRIVIAL = {0, 1, -1, 2, 0.5}
ROLES = {"threshold", "unit", "arithmetic", "numerical floor", "listing cap", "count",
         "solver setting"}
#: Open pull requests that change an item, by the item ids they touch (read 2026-12-20).
OPEN_PRS = {
    2248: ("Mike: names the sample-width kinds among the stiff-background action's "
           "alternatives and adds a clause telling line tails from a hump",
           ("action_kind:increase_background_flexibility",)),
    2312: ("Mike: removes MAGNETIC_WIDTH_MOVED_MOMENT, STAGE_FREES_MAGNETIC_WIDTH_WITH_MOMENT "
           "and their threshold under the ruling on #1075",
           ("row:rietx.report.schemas.MAGNETIC_WIDTH_MOMENT_SHIFT_SIGMA",)),
}


#: Heuristics with no number the walk can see: an ordering, a fallback, a model choice
#: (the `_audit` docstring's "What the guard cannot see").  Each names a function the
#: script checks exists, and a text the source must contain there.
HAND = (
    ("ordering:suggestion_rank", "rietx/report/layer2.py", "suggest_actions",
     "actions.sort(key=lambda a: -a.confidence)"),
    ("ordering:report_action_rank", "rietx/report/__init__.py", "_stamped",
     "actions.sort(key=lambda a: -a.confidence)"),
    ("ordering:region_rank", "rietx/report/layer0.py", "build_layer0",
     "regions.sort(key=lambda r: -r.chi2_share)"),
    ("ordering:two_model_reading", "rietx/report/__init__.py", "_reading_models",
     "def _reading_models("),
    ("ordering:flank_test", "rietx/report/layer0.py", "on_drawn_flank",
     "def on_drawn_flank("),
    ("ordering:rival_fits", "rietx/report/layer2.py", "predict_then_verify",
     "def predict_then_verify("),
)


def rel(p: Path) -> str:
    return p.relative_to(REPO).as_posix()


def number(node: ast.AST) -> bool:
    return (isinstance(node, ast.Constant) and isinstance(node.value, (int, float))
            and not isinstance(node.value, bool))


class Tree:
    """Every module under src/rietx, parsed once, with each node's enclosing function."""

    def __init__(self) -> None:
        self.modules: dict[Path, ast.Module] = {}
        self.owner: dict[Path, dict[ast.AST, str]] = {}
        for p in sorted(SRC.rglob("*.py")):
            if "gui" in p.relative_to(SRC).parts[:1]:
                continue
            tree = ast.parse(p.read_text(encoding="utf-8"), filename=rel(p))
            self.modules[p] = tree
            owner: dict[ast.AST, str] = {}

            def visit(node: ast.AST, name: str) -> None:
                for child in ast.iter_child_nodes(node):
                    inner = (child.name if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef,
                                                               ast.ClassDef)) else name)
                    owner[child] = inner
                    visit(child, inner)

            visit(tree, "<module>")
            self.owner[p] = owner

    def definition(self, module: str, name: str) -> str | None:
        """file:line of a module-level assignment of `name` in dotted `module`."""
        path = SRC / Path(*module.split(".")[1:])
        for cand in (path.with_suffix(".py"), path / "__init__.py"):
            tree = self.modules.get(cand)
            if tree is None:
                continue
            for node in tree.body:
                targets = (node.targets if isinstance(node, ast.Assign)
                           else [node.target] if isinstance(node, ast.AnnAssign) else [])
                if any(isinstance(t, ast.Name) and t.id == name for t in targets):
                    return f"{rel(cand)}:{node.lineno}"
        return None

    def readers(self, name: str) -> list[str]:
        """`file:function` for every load of `name` (a bare name or an attribute)."""
        out: set[str] = set()
        for p, tree in self.modules.items():
            for node in ast.walk(tree):
                hit = ((isinstance(node, ast.Name) and node.id == name
                        and isinstance(node.ctx, ast.Load))
                       or (isinstance(node, ast.Attribute) and node.attr == name))
                if hit:
                    out.add(f"{rel(p)}:{self.owner[p].get(node, '<module>')}")
        return sorted(out)

    def string_sites(self, value: str) -> list[str]:
        """`file:function` for every string constant equal to `value` outside report/schemas.py."""
        out: set[str] = set()
        for p, tree in self.modules.items():
            if p == REPORT / "schemas.py":
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and node.value == value:
                    out.add(f"{rel(p)}:{self.owner[p].get(node, '<module>')}")
        return sorted(out)


def vocabulary_items(tree: Tree) -> list[dict]:
    items = []
    for vocab in VOCABULARIES:
        members = typing.get_args(getattr(report_schemas, vocab))
        part = {"GateCode": "gate", "ActionKind": "action kind",
                "AbstentionKind": "abstention kind", "BasisKind": "basis kind"}[vocab]
        for m in members:
            items.append({"id": f"{part.replace(' ', '_')}:{m}", "part": part, "name": m,
                          "vocabulary": f"rietx.report.schemas.{vocab}",
                          "emitted_at": tree.string_sites(m), "tier": "no row"})
    tt = __import__("numpy").linspace(10.0, 120.0, 8)
    for observable in ("position", "width"):
        for name in layer1._templates(observable, tt, 1.5406):
            geoms = sorted(g for g, names in layer1.POSITION_TEMPLATES.items() if name in names)
            items.append({"id": f"template:{observable}:{name}", "part": "template",
                          "name": f"{observable}:{name}",
                          "vocabulary": "rietx.report.layer1._templates",
                          "geometries": geoms if observable == "position" else ["all"],
                          "emitted_at": tree.string_sites(name), "tier": "no row"})
    return items


def row_items(tree: Tree) -> list[dict]:
    idx = diagnostic_index()
    report_codes = {c for c, e in idx.items()
                    if any(f.startswith(("rietx/report/", "rietx/purposes")) for f in e["files"])}
    baseline = set(_audit.UNAUDITED_BASELINE)
    items = []
    for r in _audit.ROWS:
        n = r.name
        code = n.split(".")[0]
        if r.kind == "code" and n in report_codes:
            part, where = "code", sorted(idx[n]["files"])
        elif r.kind == "suggestion" and code in report_codes:
            part, where = "suggestion", sorted(idx[code]["files"])
        elif r.kind == "suggestion" and n.startswith(OWNED):
            part, where = "suggestion", []
        elif r.kind == "default" and n.startswith("rietx.refine.Refinement.summary"):
            part, where = "default (seated)", []
        elif r.kind == "constant" and n.startswith(OWNED + B13):
            part = "constant"
            module, name = n.rsplit(".", 1)
            where = [tree.definition(module, name)]
        elif r.kind == "action" and n.startswith(OWNED) and not n.startswith(ACTION_OWNER_2002):
            part, where = "action", []
        else:
            continue
        item = {"id": f"row:{n}", "part": part, "name": n, "tier": r.tier,
                "on_unaudited_baseline": n in baseline, "where": where}
        if r.kind in ("constant", "default", "suggestion"):
            item["value"] = _audit.normal(r.value)
        if part == "code":
            item["levels"] = sorted(idx[n]["levels"])
        if part == "constant":
            item["readers"] = tree.readers(n.rsplit(".", 1)[1])
            item["under_thresholds_version"] = n.startswith("rietx.report.schemas.")
            item["handed_by"] = "WP-2002 B13" if n.startswith(B13) else None
        items.append(item)
    return items


def unseen_items(tree: Tree) -> list[dict]:
    """Numbers in report/ the audit walk cannot see."""
    items = []
    for p in sorted(REPORT.glob("*.py")):
        mod = tree.modules[p]
        owner = tree.owner[p]
        for node in ast.walk(mod):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                a = node.args
                pairs = (list(zip(a.args[len(a.args) - len(a.defaults):], a.defaults))
                         + [(k, d) for k, d in zip(a.kwonlyargs, a.kw_defaults) if d is not None])
                for arg, d in pairs:
                    if number(d):
                        items.append({"id": f"default:{rel(p)}:{node.name}:{arg.arg}",
                                      "part": "default (unseated)", "name": f"{node.name}({arg.arg}=)",
                                      "value": d.value, "where": [f"{rel(p)}:{d.lineno}"],
                                      "tier": "no row"})
            if isinstance(node, ast.Compare):
                for c in (node.left, *node.comparators):
                    if number(c) and c.value not in TRIVIAL:
                        fn = owner.get(node, "<module>")
                        items.append({"id": f"literal:{rel(p)}:{fn}:{c.value!r}",
                                      "part": "inline literal", "name": f"{fn}: {ast.unparse(node)}",
                                      "value": c.value, "where": [f"{rel(p)}:{node.lineno}"],
                                      "tier": "no row"})
        for node in mod.body:
            if (isinstance(node, ast.Assign) and isinstance(node.value, ast.Call)
                    and any(number(x) for x in node.value.args)):
                name = ast.unparse(node.targets[0])
                items.append({"id": f"array:{rel(p)}:{name}", "part": "array",
                              "name": f"{name} = {ast.unparse(node.value)}",
                              "value": [x.value for x in node.value.args if number(x)],
                              "where": [f"{rel(p)}:{node.lineno}"], "tier": "no row"})
    seen: dict[str, int] = Counter()
    for it in items:  # two identical literals in one function get distinct ids
        seen[it["id"]] += 1
        if seen[it["id"]] > 1:
            it["id"] += f"#{seen[it['id']]}"
    return items


def hand_items() -> list[dict]:
    items = []
    for id_, path, function, text in HAND:
        lines = (SRC.parent / path).read_text(encoding="utf-8").splitlines()
        hits = [i + 1 for i, line in enumerate(lines) if text in line]
        if not hits:
            raise SystemExit(f"{id_}: {text!r} is no longer in {path}")
        items.append({"id": id_, "part": "ordering", "name": function,
                      "where": [f"src/{path}:{n}" for n in hits], "tier": "no row"})
    return items


def main() -> int:
    tree = Tree()
    items = vocabulary_items(tree) + row_items(tree) + unseen_items(tree) + hand_items()
    for number_, (what, ids) in OPEN_PRS.items():
        for it in items:
            if it["id"] in ids:
                it.setdefault("open_prs", []).append(f"#{number_}: {what}")
    if "--skeleton" in sys.argv:
        for it in items:
            print(it["id"], "|", it.get("where") or it.get("emitted_at") or it.get("readers"))
        return 0
    judgements = json.loads((HERE / "judgements.json").read_text(encoding="utf-8"))
    ids = {it["id"] for it in items}
    missing = sorted(ids - judgements.keys())
    stale = sorted(judgements.keys() - ids)
    bad = []
    for it in items:
        j = judgements.get(it["id"])
        if j is None:
            continue
        for key in ("asserts", "without"):
            text = j.get(key, "").rstrip()
            if not text.endswith((".", ")")):
                bad.append(f"{it['id']}: {key} is empty or cut short")
        if it["part"] in ("inline literal", "default (unseated)", "array"):
            if j.get("role") not in ROLES:
                bad.append(f"{it['id']}: role {j.get('role')!r} not in {sorted(ROLES)}")
        it.update({k: j[k] for k in ("asserts", "without", "role") if k in j})
    if missing or stale or bad:
        for label, rows in (("no judgement", missing), ("judgement for no item", stale),
                            ("malformed", bad)):
            for r in rows:
                print(f"{label}: {r}", file=sys.stderr)
        return 1
    by_part = Counter(it["part"] for it in items)
    by_tier: dict[str, Counter] = defaultdict(Counter)
    for it in items:
        by_tier[it["part"]][str(it["tier"])] += 1
    roles = Counter(it["role"] for it in items if "role" in it)
    out = {"counts": {"items": len(items), "by_part": dict(by_part),
                      "tiers_by_part": {k: dict(v) for k, v in by_tier.items()},
                      "unseen_by_role": dict(roles),
                      "thresholds_version": report_schemas.THRESHOLDS_VERSION},
           "items": items}
    (HERE / "inventory.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n",
                                         encoding="utf-8")
    print(json.dumps(out["counts"], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
