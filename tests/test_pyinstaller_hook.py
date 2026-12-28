"""The PyInstaller hook rietx ships for itself (WP-1950, issue #898).

What can be checked without PyInstaller: the entry point PyInstaller looks
for is declared and resolves, it names a directory holding the hook, and the
hook asks for each of the four things a freeze cannot see by following
imports. The freeze itself (a one-fit script on the compiled tier, stamping
the installed version, recording where ``RIETX_RUNS_DIR`` says) was run by
hand in WP-1950, with the same script frozen from a tree without the hook as
its control. Since WP-2384 ``nightly.yml``'s ``frozen`` job repeats it on
Linux and Windows with ``tests/frozen_fit.py``, and the last three tests here
run that script unfrozen.
"""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import tomllib
from importlib.metadata import entry_points
from pathlib import Path

import pytest

import rietx
from rietx.__pyinstaller import get_hook_dirs

ROOT = Path(__file__).resolve().parents[1]
GROUP = "pyinstaller40"
TARGET = "rietx.__pyinstaller:get_hook_dirs"
#: the one-fit script nightly.yml freezes (WP-2384)
FROZEN_FIT = ROOT / "tests" / "frozen_fit.py"


def _hook() -> Path:
    (directory,) = get_hook_dirs()
    return Path(directory) / "hook-rietx.py"


def test_pyproject_declares_the_entry_point_pyinstaller_reads():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["entry-points"][GROUP] == {"hook-dirs": TARGET}


def test_the_installed_entry_point_resolves_to_the_hook():
    """What PyInstaller does at analysis time, short of PyInstaller: find the
    group, load the function, and look for ``hook-<package>.py`` there."""
    found = [e for e in entry_points(group=GROUP) if e.value == TARGET]
    if not found:
        pytest.skip("this install predates the entry point: reinstall rietx "
                    "(uv pip install -e \".[dev]\") so its dist-info carries it")
    (point,) = found
    assert point.load() is get_hook_dirs
    assert _hook().is_file()
    assert Path(get_hook_dirs()[0]).is_absolute()


def test_the_hook_package_imports_nothing_from_pyinstaller():
    """``rietx.__pyinstaller`` is importable on an install without PyInstaller,
    which is every install: only the hook file, run inside a build, may."""
    source = (Path(get_hook_dirs()[0]) / "__init__.py").read_text(encoding="utf-8")
    assert "PyInstaller" not in "".join(
        ast.unparse(n) for n in ast.walk(ast.parse(source))
        if isinstance(n, ast.Import | ast.ImportFrom))


def test_the_hook_asks_for_what_a_freeze_cannot_see():
    """Data files, every submodule, the kernel wheel and the dist-info: each
    absent from a freeze that follows imports alone (the hook's docstring)."""
    tree = ast.parse(_hook().read_text(encoding="utf-8"))
    called = {n.func.id for n in ast.walk(tree)
              if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert {"collect_data_files", "collect_submodules", "copy_metadata"} <= called
    names = {t.id for n in ast.walk(tree) if isinstance(n, ast.Assign)
             for t in n.targets if isinstance(t, ast.Name)}
    assert {"hiddenimports", "datas"} <= names
    constants = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant)}
    assert "rietx_kernels" in constants
    import rietx.model.compiled as compiled
    assert "import rietx_kernels" in Path(compiled.__file__).read_text(encoding="utf-8")


def test_the_hook_leaves_out_what_the_wheel_leaves_out():
    """An editable install has the ``CLAUDE.md`` rulebooks inside the package,
    and ``collect_data_files`` would take them; the wheel excludes them."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    wheel_excludes = project["tool"]["hatch"]["build"]["targets"]["wheel"]["exclude"]
    tree = ast.parse(_hook().read_text(encoding="utf-8"))
    (call,) = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
               and isinstance(n.func, ast.Name) and n.func.id == "collect_data_files"]
    assert [k.arg for k in call.keywords] == ["excludes"]
    (excluded,) = [ast.literal_eval(n.value) for n in ast.walk(tree)
                   if isinstance(n, ast.Assign) and ast.unparse(n.targets[0])
                   == ast.unparse(call.keywords[0].value)]
    assert "**/CLAUDE.md" in wheel_excludes
    assert set(wheel_excludes) <= set(excluded)


def test_the_static_directories_the_hook_collects_are_inside_the_package():
    """``collect_data_files`` takes only files under the package, so a page
    directory that moved outside it would leave a frozen app without it."""
    package = Path(rietx.__file__).resolve().parent
    from rietx.viz.chart import CHART_DIR
    from rietx.watch import STATIC_DIR as WATCH_STATIC
    for directory in (Path(CHART_DIR), Path(WATCH_STATIC)):
        assert directory.resolve().is_relative_to(package), directory


# ---------------------------------------------------------------------------
# The script the nightly freezes (WP-2384, issue #1651), run unfrozen here so
# its logic is tested on every PR and the nightly tests only the freeze. One
# subprocess fit of the ``fap`` standard, ~5 s on the compiled tier: the
# subprocess is the point, since the facts are a fresh process's (its run
# root, its working directory, its telemetry switch, which conftest turns off).

def _env_for_script(runs_dir: Path) -> dict[str, str]:
    from rietx._about import COMPILED_ENV, RUNS_DIR_ENV, TELEMETRY_ENV

    env = {k: v for k, v in os.environ.items()
           if k not in (TELEMETRY_ENV, COMPILED_ENV)}
    env[RUNS_DIR_ENV] = str(runs_dir)
    return env


def test_the_frozen_fit_script_holds_its_three_facts_unfrozen(tmp_path):
    from importlib.metadata import version

    from rietx._about import DIST_NAME

    work, runs_dir = tmp_path / "work", tmp_path / "runs"
    work.mkdir()
    done = subprocess.run(
        [sys.executable, str(FROZEN_FIT), "--expect-version", version(DIST_NAME)],
        cwd=work, env=_env_for_script(runs_dir), capture_output=True,
        text=True, encoding="utf-8", timeout=600)
    assert done.returncode == 0, done.stdout + done.stderr
    report = json.loads(done.stdout)
    assert report["ok"] and not report["frozen"]
    assert report["kernels"] == {"ok": True, "unavailable": None, "enabled": True}
    assert report["version"]["stamped"] == version(DIST_NAME)
    (run_dir,) = report["runs"]["run_dirs"]
    assert (runs_dir / run_dir / "meta.json").is_file()
    assert report["runs"]["working_directory"] == []
    assert report["status"] == "converged"


def test_the_frozen_fit_script_fails_each_fact_it_checks(tmp_path):
    """The three ways a freeze goes wrong, each read as a failure: the numpy
    path, the fallback version stamp, and a run recorded anywhere but the
    configured root (no run directory there, a file in the working directory)."""
    from tests import frozen_fit

    work, root = tmp_path / "work", tmp_path / "runs"
    work.mkdir()
    root.mkdir()
    (work / "stray.txt").write_text("x", encoding="utf-8")
    facts = frozen_fit.judge(unavailable="no module named rietx_kernels",
                             enabled=False, stamped="0.0.0+dev",
                             expected="1.14.0", root=root, work=work)
    assert [name for name, fact in facts.items() if fact["ok"]] == []
    assert facts["runs"]["run_dirs"] == []
    assert facts["runs"]["working_directory"] == ["stray.txt"]
    # a loaded but switched-off tier is the numpy path too
    assert not frozen_fit.judge(unavailable=None, enabled=False, stamped="1",
                                expected="1", root=root, work=work)["kernels"]["ok"]
    # no metadata to compare against is a failure, never a pass
    assert not frozen_fit.judge(unavailable=None, enabled=True, stamped="0.0.0+dev",
                                expected=None, root=root, work=work)["version"]["ok"]


def test_the_frozen_fit_script_refuses_without_a_run_root(monkeypatch, capsys):
    from rietx._about import RUNS_DIR_ENV
    from tests import frozen_fit

    monkeypatch.delenv(RUNS_DIR_ENV, raising=False)
    assert frozen_fit.main([]) == 2
    assert RUNS_DIR_ENV in capsys.readouterr().err
