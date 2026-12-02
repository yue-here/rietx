"""The private-terms gate refuses a push or gh post carrying a listed term (WP-2322).

Every list here is synthetic and lives in a temp dir: the repository names no
private term. The hook is driven as Claude Code drives it, a subprocess fed a
``PreToolUse`` payload on stdin.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / ".claude" / "hooks" / "private_terms.py"
TERM = "Zorblatite"  # synthetic; the list matches it in any case


def _run(command: str, cwd: Path, data: Path, stdin: str | None = None) -> subprocess.CompletedProcess:
    payload = stdin if stdin is not None else json.dumps(
        {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)}
    )
    env = {**os.environ, "RIETX_LOCAL_DATA": str(data)}
    return subprocess.run([sys.executable, str(HOOK)], input=payload, env=env,
                          capture_output=True, encoding="utf-8")


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.email=t@test", "-c", "user.name=t",
                    "-c", "commit.gpgsign=false", *args], cwd=cwd, check=True, capture_output=True)


@pytest.fixture
def data(tmp_path: Path) -> Path:
    """A data root whose one list holds the synthetic term on its third line."""
    root = tmp_path / "local-data"
    (root / "some-series").mkdir(parents=True)
    (root / "some-series" / "PRIVATE_TERMS.txt").write_text(
        f"# what this list is for\n\n{TERM.lower()}\n", encoding="utf-8"
    )
    return root


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A clone whose one commit is already on its remote."""
    origin, root = tmp_path / "origin.git", tmp_path / "repo"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    (root / "notes.txt").write_text(f"old line naming {TERM}\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "init")
    _git(root, "remote", "add", "origin", str(origin))
    _git(root, "push", "-q", "-u", "origin", "main")
    return root


def _commit(repo: Path, text: str, message: str = "change") -> None:
    (repo / "notes.txt").write_text(text, encoding="utf-8")
    _git(repo, "commit", "-q", "-am", message)


def test_a_gh_post_naming_a_term_is_refused_without_quoting_it(tmp_path: Path, data: Path) -> None:
    proc = _run(f'gh pr create --title "x" --body "fits {TERM.upper()} well"', tmp_path, data)
    assert proc.returncode == 2
    assert "line 3 of" in proc.stderr and "PRIVATE_TERMS.txt" in proc.stderr
    assert TERM.lower() not in proc.stderr.lower()


def test_a_body_file_is_read(tmp_path: Path, data: Path) -> None:
    (tmp_path / "body.md").write_text(f"about {TERM}\n", encoding="utf-8")
    assert _run("gh issue comment 5 --body-file body.md", tmp_path, data).returncode == 2
    assert _run("gh issue comment 5 -F body.md", tmp_path, data).returncode == 2
    (tmp_path / "body.md").write_text("clean\n", encoding="utf-8")
    assert _run("gh issue comment 5 --body-file body.md", tmp_path, data).returncode == 0


def test_a_command_that_publishes_nothing_passes(tmp_path: Path, data: Path) -> None:
    assert _run(f"echo {TERM}", tmp_path, data).returncode == 0
    assert _run(f"gh pr view 5 # {TERM}", tmp_path, data).returncode == 0


def test_no_list_means_no_gate(tmp_path: Path) -> None:
    assert _run(f'gh pr comment 5 --body "{TERM}"', tmp_path, tmp_path / "absent").returncode == 0


def test_a_push_is_refused_on_an_added_line(repo: Path, data: Path) -> None:
    _commit(repo, f"old line naming {TERM}\nnew line naming {TERM}\n")
    assert _run("git push origin HEAD", repo, data).returncode == 2


def test_a_push_is_refused_on_a_commit_message(repo: Path, data: Path) -> None:
    _commit(repo, "clean\n", message=f"fit {TERM}")
    assert _run("git push origin HEAD", repo, data).returncode == 2


def test_a_push_passes_what_is_already_public_or_removed(repo: Path, data: Path) -> None:
    """The term sits in a pushed commit and in the line this commit deletes."""
    _commit(repo, "clean\n")
    assert _run("git push origin HEAD", repo, data).returncode == 0


def test_a_push_through_git_dash_c_reads_that_repo(repo: Path, data: Path, tmp_path: Path) -> None:
    _commit(repo, f"new {TERM}\n")
    assert _run(f"git -C {repo} push origin HEAD", tmp_path, data).returncode == 2


def test_a_push_reads_a_non_utf8_line(repo: Path, data: Path) -> None:
    (repo / "latin1.txt").write_bytes(f"{TERM} caf\xe9\n".encode("latin-1"))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "change")
    assert _run("git push origin HEAD", repo, data).returncode == 2


def test_a_push_reads_a_name_no_added_line_carries(repo: Path, data: Path) -> None:
    """A pure rename and an empty file put their new name on no `+` line."""
    _git(repo, "mv", "notes.txt", f"{TERM}.txt")
    _git(repo, "commit", "-q", "-m", "rename")
    assert _run("git push origin HEAD", repo, data).returncode == 2


@pytest.mark.parametrize("command", ["git -c core.pager=cat push origin HEAD", "git --no-pager push origin HEAD",
                                     'git -C "{repo}" push origin HEAD'])
def test_a_push_behind_global_options_is_read(command: str, repo: Path, data: Path, tmp_path: Path) -> None:
    _commit(repo, f"new {TERM}\n")
    assert _run(command.format(repo=repo), tmp_path if "{repo}" in command else repo, data).returncode == 2


@pytest.mark.parametrize("command", ["gh pr review 5 --comment --body '{t}'", "gh pr merge 5 --body '{t}'",
                                     "gh issue close 5 --comment '{t}'", "gh api repos/o/r/issues/5/comments -f body='{t}'"])
def test_every_gh_write_is_read(command: str, tmp_path: Path, data: Path) -> None:
    assert _run(command.format(t=TERM), tmp_path, data).returncode == 2


def test_every_body_file_spelling_is_read(tmp_path: Path, data: Path) -> None:
    (tmp_path / "my notes.md").write_text(f"about {TERM}\n", encoding="utf-8")
    assert _run('gh pr create --body-file "my notes.md"', tmp_path, data).returncode == 2
    assert _run("gh release create v1 --notes-file 'my notes.md'", tmp_path, data).returncode == 2
    assert _run("gh api repos/o/r/issues -F 'body=@my notes.md'", tmp_path, data).returncode == 2


def test_a_push_quoted_in_a_gh_body_still_gates_the_post(tmp_path: Path, data: Path) -> None:
    """Outside a repository the push half cannot run, and the text is read before it."""
    assert _run(f'gh pr comment 5 --body "run git push origin HEAD; {TERM}"', tmp_path, data).returncode == 2


def test_a_push_reads_a_merge_resolution(repo: Path, data: Path) -> None:
    _git(repo, "checkout", "-q", "-b", "side")
    _commit(repo, "side\n")
    _git(repo, "checkout", "-q", "main")
    _commit(repo, "main\n")
    subprocess.run(["git", "merge", "-q", "side"], cwd=repo, capture_output=True)  # conflicts
    (repo / "notes.txt").write_text(f"resolved as {TERM}\n", encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "merge")
    assert _run("git push origin HEAD", repo, data).returncode == 2


def test_a_bom_does_not_hide_the_first_term(tmp_path: Path, repo: Path) -> None:
    root = tmp_path / "bom-data"
    root.mkdir()
    (root / "PRIVATE_TERMS.txt").write_text(f"{TERM}\n", encoding="utf-8-sig")
    assert _run(f'gh pr comment 5 --body "{TERM}"', repo, root).returncode == 2


def test_an_internal_error_fails_open_and_says_so(tmp_path: Path, data: Path) -> None:
    proc = _run("", tmp_path, data, stdin="not json")
    assert proc.returncode == 1  # 0 hides stderr in the debug log; 2 would block
    assert "gate disabled by" in proc.stderr


def test_the_gate_is_registered_on_bash() -> None:
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    commands = [hook["command"] for block in settings["hooks"]["PreToolUse"]
                if "Bash" in block["matcher"].split("|") for hook in block["hooks"]]
    assert any(c.endswith("/.claude/hooks/private_terms.py") for c in commands)
