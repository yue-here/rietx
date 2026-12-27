"""What a reader of a standard fit receives, before and after a change.

    python -m tests.reader_output         # the diff against this change's base
    python -m tests.reader_output --show  # this tree's text alone
    python -m tests.reader_output --cap   # the budget check CI's lint job runs

**Why.**  rietx hands its reader, a person or an agent, text it reads as an
answer: ``str(result)``, ``str(report)`` and each diagnostic.  A change can make
that text longer or emptier with every test green, because no test pins what
a fit *prints*.  WP-2010 added a 930-character sentence to every Rietveld
report, the same for every fit with the same free parameters, and it reached
the maintainer only because its author flagged the length.  The maintainer
ruled on 2026-11-01 that the package should pass no junk back to a reader, and
on 2026-11-22 (WP-2238) that each change is settled per PR and checked blind,
with the whole diff shown to him once per release.  So `/pr-review` and
`/wp-handover` run this, and `docs/RELEASING.md` step 2 runs it against the
last tag.

**What it runs**: `examples/srm660c_lab.py`'s model and plan on the NIST LaB6
pattern, about 5 s, then prints the result, the report and every diagnostic,
and names the parameters `result.parameters` holds.  Those names are what a
caller writes in a plan, and no other line of this fit names an atom's
(WP-2140 respelled every one and the text did not move).
Two runs of one tree print identical text on one machine, so any line in the
diff is the change's.  It is one fit.  A field added to another result type
shows in the generated `docs/skill/rietx/references/api*.md` instead.

**The base tree** is `git archive` of :func:`tests.skill_caps.base` (the
merge-base with `origin/main`, or ``RIETX_CAPS_BASE``) into a temporary
directory.  This file's probe runs against that tree's ``src`` in a child
process, so a base that predates this file is still read.  Where that probe
fails on the base, because it calls something the base lacks, the base's own
copy of this file probes it instead.  It exits 1 when the
texts differ, and 2 when there is no base to compare with.

**The budget** (WP-2238 part 6).  A diff judged one change at a time lets the
printout grow a line per change, each one reasonable alone, and the maintainer
ruled on 2026-11-21 that "if everything is highlighted, nothing is".  So
`PRINTOUT_BUDGET` caps the lines and the diagnostics the fit prints, as
`tests/skill_caps.py` caps the skill.  `--cap` fails a change that grows
either count past the budget **as the base has it**, so a change cannot raise
the budget it is measured against.  Growth is paid by a cut, or by a raise
merged as a change of its own.  A raise is a change to what a reader receives,
so it is settled in its PR with a blind check (`docs/rulings.md`
§ Delegations).  Both counts come from one machine, so a platform that prints
a line more than another fails nothing that did not grow.  A change touching
nothing under `src/`, `examples/`, `tests/` or `pyproject.toml` cannot move the
printout, and `--cap` passes it without running the fit.
"""

from __future__ import annotations

import ast
import difflib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#: The standard fit's printout, pinned at what it printed on 2026-12-04
#: (macOS arm64): 30 lines, 3 of them diagnostics' heads, then 31 lines from
#: the one ``at:`` line of ``CONSTRAINT_ACTIVE``'s ``where``.  Raise it only in
#: a change of its own (the module docstring).
PRINTOUT_BUDGET: dict[str, int] = {"lines": 31, "diagnostics": 3}

#: Each diagnostic's text opens at column 0 with its level, after rustc's
#: ``warning[CODE]:`` (``Diagnostic.__str__``).  The result's and the report's
#: own lines are indented or open otherwise.
DIAGNOSTIC_HEAD = re.compile(r"^(?:info|warning|error)\[", re.M)

#: Opens the line of parameter names.  The fit does not print it, so
#: :data:`PRINTOUT_BUDGET` does not count it.
NAMES = "result.parameters: "

#: A change touching none of these cannot move the printout.
CAN_MOVE_IT = ("src/", "examples/", "tests/", "pyproject.toml")


def probe(root: Path) -> str:
    """The text a reader of the standard fit receives, built from ``root``."""
    sys.path[:0] = [str(root / "src"), str(root / "examples")]
    import srm660c_lab as example

    import rietx as rx

    data = rx.read_pdcif(example.DATA / "nist_srm660c_100a.cif", block="_meas")
    structure, instrument = example.build_model()
    instrument.background = example.auto_background(data, kind="chebyshev").background
    refinement = rx.Refinement(structure, instrument)
    result = refinement.fit(data, plan=example.nist_protocol_plan())
    report = refinement.report(plan=example.nist_protocol_plan())
    lines = [str(result), str(report)] + [str(d) for d in result.diagnostics]
    lines.append(NAMES + " ".join(p.path for p in result.parameters))
    return "\n".join(lines) + "\n"


def text_of(root: Path, script: Path | None = None) -> str:
    """:func:`probe` on ``root``, in a child process so two trees never share imports.

    ``script`` is the copy of this file whose probe runs, this one by default."""
    run = subprocess.run(
        [sys.executable, "-W", "ignore", str(script or __file__), "--probe", str(root)],
        capture_output=True, encoding="utf-8",
        env={**os.environ, "RIETX_TELEMETRY": "0"})
    if run.returncode != 0:
        raise SystemExit(f"the probe failed on {root}:\n{run.stderr}")
    return run.stdout


def base_text(rev: str) -> tuple[str, str]:
    """The base's printout, and the base's copy of this file ("" where it has none)."""
    with tempfile.TemporaryDirectory() as tmp:
        archive = subprocess.run(["git", "-C", str(ROOT), "archive", rev],
                                 capture_output=True, check=True)
        subprocess.run(["tar", "-x", "-C", tmp], input=archive.stdout, check=True)
        mine = Path(tmp) / "tests" / "reader_output.py"
        try:
            before = text_of(Path(tmp))
        except SystemExit:
            # this tree's probe may call what the base lacks (a renamed
            # example function); the base's own probe reads the base
            if not mine.exists():
                raise
            before = text_of(Path(tmp), mine)
        return before, mine.read_text(encoding="utf-8") if mine.exists() else ""


def counts(text: str) -> dict[str, int]:
    """The two numbers :data:`PRINTOUT_BUDGET` caps, read off a printout."""
    return {"lines": sum(not line.startswith(NAMES) for line in text.splitlines()),
            "diagnostics": len(DIAGNOSTIC_HEAD.findall(text))}


def budget_in(source: str) -> dict[str, int] | None:
    """``PRINTOUT_BUDGET`` as a version of this file writes it, read by AST.

    ``None`` for a version that has none."""
    for node in ast.parse(source).body:
        target = (node.target if isinstance(node, ast.AnnAssign)
                  else node.targets[0] if isinstance(node, ast.Assign) else None)
        if isinstance(target, ast.Name) and target.id == "PRINTOUT_BUDGET":
            try:
                return dict(ast.literal_eval(node.value))
            except ValueError:
                raise SystemExit("printout budget: the base writes PRINTOUT_BUDGET "
                                 "as something other than a literal dict") from None
    return None


def over_budget(before: str, after: str, budget: dict[str, int]) -> list[str]:
    """Each count this change grew past ``budget``, as a sentence saying what to do."""
    was, now = counts(before), counts(after)
    return [f"the standard fit prints {now[k]} {k} against the base's budget of "
            f"{budget[k]} (the base printed {was[k]}). Cut as many, or raise "
            f"PRINTOUT_BUDGET in a change of its own. A raise is a change to "
            f"what a reader receives, settled in its PR with a blind check."
            for k in budget if k in now and now[k] > budget[k] and now[k] > was[k]]


def cap(rev: str, how: str) -> int:
    """``--cap``: 0 within the base's budget, 1 when this change grew past it."""
    from tests.skill_caps import changed_files

    if not any(path.startswith(CAN_MOVE_IT) for path in changed_files(rev)):
        print(f"printout budget: nothing changed against {how} can move the printout")
        return 0
    before, base_source = base_text(rev)
    budget = budget_in(base_source)
    if budget is None:
        budget = PRINTOUT_BUDGET
    failures = over_budget(before, text_of(ROOT), budget)
    for failure in failures:
        print(f"printout budget: {failure}")
    if not failures:
        print(f"printout budget: within {budget} against {how} ({rev[:9]})")
    return 1 if failures else 0


def main(argv: list[str]) -> int:
    if argv[:1] == ["--probe"]:
        sys.stdout.write(probe(Path(argv[1])))
        return 0
    if argv[:1] == ["--show"]:
        sys.stdout.write(text_of(ROOT))
        return 0
    from tests.skill_caps import base

    rev, how = base()
    if rev is None:
        print(f"reader output: {how}")
        return 2
    if argv[:1] == ["--cap"]:
        return cap(rev, how)
    before, _ = base_text(rev)
    after = text_of(ROOT)
    if before == after:
        print(f"reader output: unchanged against {how} ({rev[:9]})")
        return 0
    print(f"reader output: CHANGED against {how} ({rev[:9]})")
    sys.stdout.writelines(difflib.unified_diff(
        before.splitlines(keepends=True), after.splitlines(keepends=True),
        fromfile=f"base {rev[:9]}", tofile="this tree"))
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
