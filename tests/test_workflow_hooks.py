"""The SessionStart workflow scan (.claude/hooks/session_start.py, WP-1061).

WP-1116 gave it its second coverage rule (commit order, which sees a miss
inside the same day) and taught it the heading entry form; the tests below
carry the measurement that shaped each.

The hook is stdlib-only and lives outside the package on purpose (it must not
depend on the venv it checks), so it is loaded here by file path and its scan
functions are driven directly against tmp_path git fixtures — no subprocess
output parsing.
"""

from __future__ import annotations

import datetime
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HOOK_PATH = ROOT / ".claude" / "hooks" / "session_start.py"

_spec = importlib.util.spec_from_file_location("wp_session_start_hook", HOOK_PATH)
hook = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hook)


def _git(cwd: Path, *args: str, date: str | None = None) -> None:
    env = os.environ.copy()
    if date is not None:
        env["GIT_AUTHOR_DATE"] = f"{date}T12:00:00"
        env["GIT_COMMITTER_DATE"] = f"{date}T12:00:00"
    subprocess.run(
        ["git", "-c", "user.email=wp@test", "-c", "user.name=wp",
         "-c", "commit.gpgsign=false", *args],
        cwd=cwd, env=env, check=True, capture_output=True,
    )


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    (root / "docs" / "wp").mkdir(parents=True)
    _git(root, "init", "-q", "-b", "main")
    return root


def write_wp(
    root: Path, num: str, glyph: str, entry_dates: list[str], with_log: bool = True
) -> None:
    text = f"# WP-{num} — fixture\n\nMilestone: v1.0 · Status: {glyph}\n\n## Goal\n\nx.\n"
    if with_log:
        text += "\n## Handover log\n\n"
        text += "".join(f"- **{d}** — an entry.\n" for d in entry_dates)
    (root / "docs" / "wp" / f"{num}-fixture.md").write_text(text, encoding="utf-8")


def commit_wp(root: Path, num: str, date: str, code: bool = False) -> None:
    """Commit the tree as one ``WP-NNNN:`` commit.

    ``code=True`` also writes a source file, which is what makes the commit
    *substantive* — a commit touching only the WP file, docs or ``.claude/`` is
    ritual and owes no handover of its own (hook ``_is_ritual``).
    """
    if code:
        src = root / "src" / "fixture.py"
        src.parent.mkdir(exist_ok=True)
        src.write_text(f"# {num} {date}\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", f"WP-{num}: fixture work", date=date)


def make_venv(root: Path, target: Path) -> None:
    sp = root / ".venv" / "lib" / "python3.12" / "site-packages"
    sp.mkdir(parents=True)
    (sp / "_editable_impl_rietx.pth").write_text(f"{target}\n", encoding="utf-8")


def test_healthy_state_renders_one_line(repo: Path) -> None:
    write_wp(repo, "9001", "✅ 2026-08-02 — done", ["2026-08-02"])
    commit_wp(repo, "9001", "2026-08-01")
    make_venv(repo, repo / "src")
    assert hook.handover_findings(repo) == []
    out = hook.render(repo)
    assert len(out.splitlines()) == 1
    assert "venv ok" in out
    assert "⚠" not in out


def test_open_wp_with_later_commit_flags_repair(repo: Path) -> None:
    write_wp(repo, "9002", "🔄 2026-08-01 — in flight", ["2026-08-01"])
    commit_wp(repo, "9002", "2026-08-03")
    (finding,) = hook.handover_findings(repo)
    assert finding.severity == "repair"
    assert (finding.wp, finding.glyph) == ("9002", "🔄")
    assert (finding.commit_date, finding.entry_date) == ("2026-08-03", "2026-08-01")
    out = hook.render(repo)
    assert hook.REPAIR_HINT in out
    assert hook.in_flight_wps(repo) == ["9002"]
    assert "in flight: WP-9002" in out


def test_open_wp_with_no_handover_log_flags_repair(repo: Path) -> None:
    # the shape the first live run found on main: ⬜ WP, commits, no log section
    write_wp(repo, "9003", "⬜", [], with_log=False)
    commit_wp(repo, "9003", "2026-08-03")
    (finding,) = hook.handover_findings(repo)
    assert finding.severity == "repair"
    assert finding.entry_date is None
    assert "no handover entry" in hook.render(repo)


def test_closed_wp_with_later_commit_is_soft_note(repo: Path) -> None:
    write_wp(repo, "9004", "✅ 2026-08-01 — shipped", ["2026-08-01"])
    commit_wp(repo, "9004", "2026-08-03")
    (finding,) = hook.handover_findings(repo)
    assert finding.severity == "note"
    out = hook.render(repo)
    assert "post-close commits not in the log" in out
    assert hook.REPAIR_HINT not in out


def test_same_day_miss_is_caught_by_commit_order(repo: Path) -> None:
    """The pre-WP-1116 blind spot: three sessions in one day is this repo's
    normal cadence (WP-1109, 2026-08-20), so a day-dated rule could only catch
    a miss that survived past midnight.  Order catches it inside the day."""
    write_wp(repo, "9005", "🔄 2026-08-03 — in flight", ["2026-08-03"])
    commit_wp(repo, "9005", "2026-08-03")  # the handover: touches the WP file
    commit_wp(repo, "9005", "2026-08-03", code=True)  # then work, un-handed-over
    (finding,) = hook.handover_findings(repo)
    assert (finding.severity, finding.basis) == ("repair", "order")
    assert finding.entry_date == "2026-08-03"  # same day, and still flagged
    assert "WP file not touched since" in hook.render(repo)


def test_ritual_commits_after_the_handover_do_not_flag(repo: Path) -> None:
    """The handover ritual spans several commits — a CLAUDE.md rule, the
    ROADMAP sync, a merge — and they land *after* the WP file's own edit.
    Requiring the WP file to come last flagged three healthy WPs on this
    repo's history (1016, 1059, 1078)."""
    write_wp(repo, "9006", "✅ 2026-08-03 — shipped", ["2026-08-03"])
    commit_wp(repo, "9006", "2026-08-03", code=True)
    write_wp(repo, "9006", "✅ 2026-08-03 — shipped", ["2026-08-03", "2026-08-03"])
    commit_wp(repo, "9006", "2026-08-03")  # the handover entry
    (repo / "CLAUDE.md").write_text("a standing rule.\n", encoding="utf-8")
    commit_wp(repo, "9006", "2026-08-03")  # protocol step 6, its own commit
    assert hook.handover_findings(repo) == []


def test_heading_entries_count_as_entries(repo: Path) -> None:
    """A multi-session day needs a per-session heading, which a date bullet
    cannot express.  Reading only bullets is what made this scan flag WP-1109
    and WP-1110 on 2026-08-20 when both had been handed over."""
    path = repo / "docs" / "wp" / "9007-fixture.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "# WP-9007 — fixture\n\nMilestone: v1.1 · Status: 🔄 2026-08-03 — x\n\n"
        "## Handover log\n\n"
        "### 2026-08-03 (second session) — more\n\nbody.\n\n"
        "### 2026-08-03 — first\n\nbody.\n",
        encoding="utf-8",
    )
    commit_wp(repo, "9007", "2026-08-03")
    assert hook.wp_file_state(repo, "9007")[2] == "2026-08-03"
    assert hook.handover_findings(repo) == []


def test_the_window_is_days_so_a_busy_day_cannot_hide_a_miss(repo: Path) -> None:
    """The scan read the last 50 commits until 2026-10-10, when main took 88 in
    one day and two WPs a day behind sat 99 and 101 commits back, unflagged.
    The window now ends at HEAD's date and reaches back ``WINDOW_DAYS``."""
    write_wp(repo, "9009", "🔄 2026-08-01 — in flight", ["2026-08-01"])
    commit_wp(repo, "9009", "2026-08-02", code=True)
    for i in range(60):
        _git(repo, "commit", "-q", "--allow-empty", "-m", f"other work {i}",
             date="2026-08-03")
    (finding,) = hook.handover_findings(repo)
    assert (finding.wp, finding.basis) == ("9009", "date")
    _git(repo, "commit", "-q", "--allow-empty", "-m", "a fortnight on",
         date="2026-08-20")
    assert hook.handover_findings(repo) == []


def test_repo_line_measures_against_origin_main(repo: Path, tmp_path: Path) -> None:
    """The local ``main`` is whatever was last fetched into it; on 2026-08-26 it
    sat 91 commits stale and the scan called a merged branch "ahead 90"."""
    write_wp(repo, "9008", "✅ 2026-08-02 — done", ["2026-08-02"])
    commit_wp(repo, "9008", "2026-08-01")
    _git(repo, "init", "-q", "--bare", str(tmp_path / "remote.git"))
    _git(repo, "remote", "add", "origin", str(tmp_path / "remote.git"))
    _git(repo, "push", "-q", "origin", "main")
    _git(repo, "checkout", "-q", "-b", "feature")
    make_venv(repo, repo / "src")
    assert "ahead 0 / behind 0 vs origin/main · merged" in hook.repo_line(repo)
    commit_wp(repo, "9008", "2026-08-02", code=True)
    line = hook.repo_line(repo)
    assert "ahead 1 / behind 0 vs origin/main" in line and "merged" not in line


def test_sessions_sharing_assigns_a_cwd_to_its_deepest_worktree(tmp_path: Path) -> None:
    """``.claude/worktrees/pr-bench`` lies *under* the main checkout and is a
    different tree, so containment alone would report a bench session to a
    main-checkout session and the reverse.  Deepest registered root wins."""
    main = tmp_path / "repo"
    bench = main / ".claude" / "worktrees" / "pr-bench"
    bench.mkdir(parents=True)
    sessions = [
        hook.Session(1, "05-04:02:33", str(main)),
        hook.Session(2, "00:10", str(bench)),
        hook.Session(3, "00:05", str(main / "src")),  # below the root: still its tree
        hook.Session(4, "00:01", str(tmp_path / "elsewhere")),
        hook.Session(5, "00:01", str(main)),  # the session running the scan
    ]
    roots = [main, bench]
    assert [s.pid for s in hook.sessions_sharing(main, sessions, roots, {5})] == [1, 3]
    assert [s.pid for s in hook.sessions_sharing(bench, sessions, roots, set())] == [2]
    out = hook.SHARED_HINT
    assert "one session per tree" in out


def test_a_git_status_with_no_answer_is_not_called_clean(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = hook._git
    monkeypatch.setattr(hook, "_git", lambda root, *a: None if a[0] == "status" else real(root, *a))
    line = hook.repo_line(repo)
    assert "uncommitted changes unknown" in line and "clean" not in line


def test_session_rows_skip_the_pty_host_helpers() -> None:
    """A session's background shells run as ``claude --bg-pty-host``; one such
    orphan sat in the checkout for five days (pid 48273, 2026-08-26)."""
    ps = (
        "15964 11:44 /Users/yue/.local/share/claude/ClaudeCode.app/Contents/MacOS/claude"
        " --bg-pty-host /tmp/cc-x\n"
        "45077 06:46:12 claude\n"
        "17432 05:10 claude --model sonnet\n"
        "  999 00:01 /usr/bin/python3 claude-something\n"
    )
    assert hook._session_rows(ps) == [(45077, "06:46:12"), (17432, "05:10")]


def test_hook_cwd_without_a_payload_is_none() -> None:
    """Under pytest stdin is not a hook pipe; the read must answer None, and
    quickly, rather than raise or wait."""
    assert hook.hook_cwd() is None


# --------------------------------------------------------------------------- #
# The worktree-only gate (.claude/hooks/worktree_only.py): the main checkout is
# read-only for a session.
# --------------------------------------------------------------------------- #

_gate_spec = importlib.util.spec_from_file_location(
    "worktree_only_hook", ROOT / ".claude" / "hooks" / "worktree_only.py"
)
gate = importlib.util.module_from_spec(_gate_spec)
_gate_spec.loader.exec_module(gate)


@pytest.fixture
def repo_with_worktree(repo: Path) -> tuple[Path, Path]:
    (repo / "README").write_text("x\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "init")
    wt = repo / ".claude" / "worktrees" / "wp9001"
    _git(repo, "worktree", "add", "-q", "-b", "wp9001", str(wt))
    return repo, wt


def _edit(path: Path) -> dict:
    return {"tool_name": "Edit", "tool_input": {"file_path": str(path)}}


def _bash(command: str, cwd: Path) -> dict:
    return {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)}


def test_gate_refuses_edits_in_the_main_checkout_only(
    repo_with_worktree: tuple[Path, Path], tmp_path: Path
) -> None:
    main, wt = repo_with_worktree
    assert gate.refusal(_edit(main / "src" / "new.py")) is not None  # dir need not exist
    assert gate.refusal(_edit(main / "README")) is not None
    assert gate.refusal(_edit(wt / "README")) is None  # a worktree under the checkout
    assert gate.refusal(_edit(tmp_path / "elsewhere" / "note.md")) is None  # no repo
    assert gate.refusal({"tool_name": "Read", "tool_input": {"file_path": str(main / "README")}}) is None


def test_gate_refuses_head_moving_git_in_the_main_checkout_only(
    repo_with_worktree: tuple[Path, Path],
) -> None:
    main, wt = repo_with_worktree
    assert gate.refusal(_bash("git add -A && git commit -m x", main)) is not None
    assert gate.refusal(_bash("git checkout -b feature", main)) is not None
    assert gate.refusal(_bash("git stash push -u", main)) is not None
    assert gate.refusal(_bash("git log --oneline -3 && gh pr list", main)) is None
    assert gate.refusal(_bash("git fetch origin main && git worktree list", main)) is None
    assert gate.refusal(_bash("git commit -m x", wt)) is None
    # addressed at another tree by -C: that tree's business, not this gate's
    assert gate.refusal(_bash(f"git -C {wt} reset --hard origin/main", main)) is None


def test_gate_reason_names_the_fix(repo_with_worktree: tuple[Path, Path]) -> None:
    main, _ = repo_with_worktree
    reason = gate.refusal(_edit(main / "README"))
    assert "EnterWorktree" in reason and "claude -w" in reason


def test_gate_guards_this_checkout_and_not_another_repository(
    repo_with_worktree: tuple[Path, Path], tmp_path: Path
) -> None:
    """WP-1410: the gate exists because sessions share ONE checkout's tree.

    Before scoping it refused any repository's main checkout, which caught auto
    memory the moment ``~/.claude/projects/<slug>/memory`` was symlinked into a
    configuration repo, and caught every unrelated clone besides. The session's
    own checkout must stay refused; the rest are not this gate's business.
    """
    main, _ = repo_with_worktree
    other = tmp_path / "other"
    other.mkdir()
    _git(other, "init", "-q", "-b", "main")
    (other / "README").write_text("x\n", encoding="utf-8")
    _git(other, "add", "-A")
    _git(other, "commit", "-q", "-m", "init")

    # auto memory, as it is once linked into a repo shared between machines
    memory = tmp_path / "dotclaude" / "projects" / "-main"
    memory.mkdir(parents=True)
    (memory / "memory").symlink_to(other / "notes")
    (other / "notes").mkdir()

    def edit_from_session(path: Path) -> dict:
        return {"tool_name": "Edit", "tool_input": {"file_path": str(path)},
                "cwd": str(main)}

    assert gate.refusal(edit_from_session(main / "README")) is not None
    assert gate.refusal(edit_from_session(memory / "memory" / "note.md")) is None
    assert gate.refusal(edit_from_session(other / "README")) is None


def test_gate_without_a_cwd_guards_every_checkout(
    repo_with_worktree: tuple[Path, Path], tmp_path: Path
) -> None:
    """No ``cwd`` is no claim about the session, so the gate fails closed.

    Scoping reads the payload's ``cwd`` and nothing else. ``CLAUDE_PROJECT_DIR``
    describes the process rather than the call, so under a test harness it named
    a repository the payload never mentioned and allowed an edit that should
    have been refused.

    *Every* checkout, which is what fails closed means: the second repository
    below is the assertion the name makes, and without it a fallback flipped to
    "allow when the scope is unknown" would leave this test green.
    """
    main, wt = repo_with_worktree
    other = tmp_path / "another"
    other.mkdir()
    _git(other, "init", "-q", "-b", "main")
    (other / "README").write_text("x\n", encoding="utf-8")
    _git(other, "add", "-A")
    _git(other, "commit", "-q", "-m", "init")

    assert gate.refusal(_edit(main / "README")) is not None
    assert gate.refusal(_edit(other / "README")) is not None
    assert gate.refusal(_edit(wt / "README")) is None


def test_gate_fail_open_announces_itself() -> None:
    """A gate disabled by an internal error must not look like a working one.

    The first draft of WP-1410's scoping referenced an unimported ``os``; every
    case passed as allowed, the main checkout included, and nothing said so. The
    fail-open stays, because a bricked session costs more than a missed refusal.
    Reached here as a subprocess fed a payload that raises, which is how Claude
    Code reaches it.

    The exit code is the whole message. A ``PreToolUse`` hook's stderr reaches
    the session only on a non-zero, non-2 exit, which Claude Code renders as a
    hook error and runs the tool anyway; on exit 0 the line goes to the debug
    log and announces nothing. 2 would block, which is not fail-open.
    """
    proc = subprocess.run(
        [sys.executable, str(ROOT / ".claude" / "hooks" / "worktree_only.py")],
        input="not json", text=True, capture_output=True,
    )
    assert proc.returncode != 2, "must still fail open"
    assert proc.returncode != 0, "exit 0 sends stderr to the debug log, not the session"
    assert "gate disabled by" in proc.stderr


def test_venv_pointer_resolution(repo: Path, tmp_path: Path) -> None:
    assert "no .venv" in hook.venv_flag(repo)
    make_venv(repo, tmp_path / "other-tree" / "src")
    flag = hook.venv_flag(repo)
    assert "not this tree" in flag
    assert hook.VENV_FIX in flag  # the fix is printed verbatim
    (
        repo / ".venv" / "lib" / "python3.12" / "site-packages"
        / "_editable_impl_rietx.pth"
    ).write_text(f"{repo / 'src'}\n", encoding="utf-8")
    assert hook.venv_flag(repo) is None


def test_a_windows_venv_is_read_and_its_fix_runs_there(repo: Path) -> None:
    """A Windows venv keeps packages in Lib/site-packages and its interpreter at
    Scripts/python.exe; the check read only the POSIX layout and the fix named
    .venv/bin/python, which uv refuses there (WP-2385)."""
    sp = repo / ".venv" / "Lib" / "site-packages"
    sp.mkdir(parents=True)
    (sp / "_editable_impl_rietx.pth").write_text(f"{repo / 'src'}\n", encoding="utf-8")
    assert hook.venv_flag(repo) is None
    assert "bin/python" not in hook.VENV_FIX and "--python .venv " in hook.VENV_FIX


def test_a_setuptools_finder_with_a_drive_letter_path_is_read(repo: Path) -> None:
    """setuptools' finder holds repr-quoted paths, so on Windows `'C:\\\\...'`."""
    sp = repo / ".venv" / "lib" / "python3.12" / "site-packages"
    sp.mkdir(parents=True)
    quoted = repr(str(repo / "src" / "rietx"))
    (sp / "__editable___rietx_finder.py").write_text(
        f"MAPPING = {{'rietx': {quoted}}}\n", encoding="utf-8")
    flag = hook.venv_flag(repo)
    assert flag is None, flag


def _fake_python(venv: Path, cpu: int | None) -> None:
    """A stand-in interpreter: a 64-bit Mach-O header naming *cpu*, or a fat one."""
    (venv / "bin").mkdir(parents=True, exist_ok=True)
    head = (b"\xca\xfe\xba\xbe\x00\x00\x00\x02" if cpu is None
            else b"\xcf\xfa\xed\xfe" + cpu.to_bytes(4, "little"))
    (venv / "bin" / "python").write_bytes(head + bytes(24))


def test_a_translated_venv_is_flagged_with_a_native_fix(tmp_path: Path) -> None:
    """A Rosetta venv imports the right tree and passes every test, only slower
    and down another evaluation path (WP-1940's probe interpreter, 2026-10-11),
    so the pointer check cannot see it and the header check must."""
    venv = tmp_path / ".venv"
    _fake_python(venv, 0x01000007)  # CPU_TYPE_X86_64
    assert hook.macho_arch(venv / "bin" / "python") == "x86_64"
    flag = hook.arch_flag(venv, "arm64")
    assert "x86_64" in flag and "uv venv --clear --python" in flag
    assert hook.arch_flag(venv, "x86_64") is None  # native on an Intel Mac
    _fake_python(venv, 0x0100000C)  # CPU_TYPE_ARM64
    assert hook.arch_flag(venv, "arm64") is None
    _fake_python(venv, None)  # universal: runs natively on either machine
    assert hook.macho_arch(venv / "bin" / "python") is None
    assert hook.arch_flag(venv, "arm64") is None
    assert hook.arch_flag(tmp_path / "absent", "arm64") is None


def test_the_venv_request_names_the_architecture_only_where_it_must() -> None:
    expected = "cpython-3.12-macos-aarch64-none" if sys.platform == "darwin" else "3.12"
    assert hook.python_request("arm64") == expected
    assert hook.python_request("x86_64") == "3.12"
    assert hook.python_request(hook.HOST_ARCH) in hook.VENV_FIX


# --------------------------------------------------------------------------- #
# The parser against the REAL corpus.
#
# Every test above builds its own WP file, in the one spelling the parser was
# written for -- so between them they could not notice that no WP in this repo
# uses it.  TEMPLATE.md writes `- **YYYY-MM-DD**`; every real handover log
# writes `### YYYY-MM-DD — title`, so the scan read the whole corpus as having
# no handover entries and flagged every open WP with recent commits as
# `repair first`.  tests/CLAUDE.md § Guards that go quiet: a guard that pins a
# copy of a string living somewhere else tests the copy, not the thing.
# --------------------------------------------------------------------------- #

REPO_ROOT = Path(__file__).resolve().parents[1]


def _wp_files_with_a_log() -> list[Path]:
    out = []
    for path in sorted((REPO_ROOT / "docs" / "wp").glob("[0-9]*.md")):
        _, sep, log = path.read_text(encoding="utf-8").partition("## Handover log")
        if sep and log.strip():
            out.append(path)
    return out


def test_the_parser_reads_every_real_handover_log() -> None:
    """The scan must find an entry date in every WP that has entries.

    This is the guard the synthetic tests cannot be: it reads the corpus the
    hook actually runs against, so a WP-file convention that drifts away from
    the parser fails here instead of going quiet.
    """
    files = _wp_files_with_a_log()
    assert len(files) > 5, f"expected a real corpus, found {len(files)} WP logs"
    unread = [
        p.name for p in files
        if hook.wp_file_state(REPO_ROOT, p.name[:4])[2] is None
    ]
    assert not unread, (
        "handover logs the session-start scan cannot read a date out of "
        f"(so every open one of them is flagged 'repair first'): {unread}"
    )


def test_both_entry_spellings_parse() -> None:
    """The template's bullet and the corpus's heading are both entries.

    Pinned together so neither can be dropped in favour of the other without
    a red test -- the drift above was silent precisely because only one of
    them was ever exercised.
    """
    assert hook._ENTRY_DATE_RE.findall("- **2026-08-20** — an entry.") == ["2026-08-20"]
    assert hook._ENTRY_DATE_RE.findall("### 2026-08-20 — an entry") == ["2026-08-20"]
    assert hook._ENTRY_DATE_RE.findall("## 2026-08-20 — an entry") == ["2026-08-20"]
    # not an entry: prose that merely opens with a date, and an undated heading
    assert hook._ENTRY_DATE_RE.findall("2026-08-20 was the day") == []
    assert hook._ENTRY_DATE_RE.findall("### the third session") == []


# --------------------------------------------------------------------------- #
# The handover-owed nudge (.claude/hooks/handover_owed.py): a WP session's last
# act is /wp-handover, not a summary of it.  Fires on Stop, once, only where a
# WP branch is at rest with the command never run (measured 2026-09-02).
# --------------------------------------------------------------------------- #

_owed_spec = importlib.util.spec_from_file_location(
    "handover_owed_hook", ROOT / ".claude" / "hooks" / "handover_owed.py"
)
owed = importlib.util.module_from_spec(_owed_spec)
_owed_spec.loader.exec_module(owed)


@pytest.fixture
def wp_branch_at_rest(repo: Path, tmp_path: Path) -> tuple[Path, Path]:
    """A pushed ``wp9001`` worktree carrying one substantive WP commit."""
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    (repo / "README").write_text("x\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "init")
    _git(repo, "remote", "add", "origin", str(origin))
    _git(repo, "push", "-q", "-u", "origin", "main")
    wt = repo / ".claude" / "worktrees" / "wp9001"
    _git(repo, "worktree", "add", "-q", "-b", "wp9001-fixture", str(wt))
    (wt / "docs" / "wp").mkdir(parents=True, exist_ok=True)
    write_wp(wt, "9001", "🔄", ["2026-09-02"])
    commit_wp(wt, "9001", "2026-09-02", code=True)
    _git(wt, "push", "-q", "-u", "origin", "wp9001-fixture")
    return repo, wt


def _stop(tree: Path, transcript: Path | None = None, **extra) -> dict:
    payload = {"cwd": str(tree), "session_id": "s1", "hook_event_name": "Stop"}
    if transcript is not None:
        payload["transcript_path"] = str(transcript)
    payload.update(extra)
    return payload


def _transcript(tmp_path: Path, name: str, body: str) -> Path:
    p = tmp_path / name
    p.write_text(body, encoding="utf-8")
    return p


def test_nudge_fires_on_a_wp_branch_at_rest(
    wp_branch_at_rest: tuple[Path, Path], tmp_path: Path
) -> None:
    _, wt = wp_branch_at_rest
    t = _transcript(tmp_path, "quiet.jsonl", '{"type":"assistant","text":"done"}\n')
    reason = owed.nudge(_stop(wt, t))
    assert reason is not None
    assert "WP-9001" in reason and "wp9001-fixture" in reason
    assert "/wp-handover 9001" in reason  # the command, spelled to be run


def test_nudge_names_the_branch_s_wp_not_the_newest_commit_s(
    wp_branch_at_rest: tuple[Path, Path], tmp_path: Path
) -> None:
    """A session that also touched another WP is still handed over on its own."""
    _, wt = wp_branch_at_rest
    _git(wt, "branch", "-m", "wp9001-fixture", "wp9002-fixture")
    t = _transcript(tmp_path, "quiet.jsonl", "{}\n")
    reason = owed.nudge(_stop(wt, t))
    assert reason is not None and "WP-9002" in reason  # not 9001, the commit's


def test_the_hook_s_own_source_does_not_look_like_a_handover(
    wp_branch_at_rest: tuple[Path, Path], tmp_path: Path
) -> None:
    """Reading the hook or these tests must not silence the hook.

    Both sentinels are assembled from fragments precisely so that neither file
    contains one; spelled out, they matched the transcript of every session
    that opened either, which is a false negative in the one place it hurts —
    the session maintaining the gate (measured 2026-09-02).
    """
    for path in (
        ROOT / ".claude" / "hooks" / "handover_owed.py",
        Path(__file__),
    ):
        assert not owed._HANDOVER_RAN_RE.search(path.read_text(encoding="utf-8")), path
    # and the reason it prints is not a match either, or one nudge silences the next
    _, wt = wp_branch_at_rest
    reason = owed.nudge(_stop(wt, _transcript(tmp_path, "quiet.jsonl", "{}\n")))
    assert reason and not owed._HANDOVER_RAN_RE.search(reason)


def test_nudge_is_silent_once_the_command_has_run(
    wp_branch_at_rest: tuple[Path, Path], tmp_path: Path
) -> None:
    _, wt = wp_branch_at_rest
    # Assembled, not spelled: a literal here would land in the transcript of
    # any session that reads this file and silence the hook for it.
    cmd = "wp-" + "handover"
    for name, body in (
        ("skill.jsonl", '{"name":"Skill","input":{"skill": "%s"}}\n' % cmd),
        ("scoped.jsonl",
         '{"name":"Skill","input":{"skill":".claude/worktrees/t:%s"}}\n' % cmd),
        ("typed.jsonl", f"<command-{'name'}>/{cmd}</command-name>\n"),
    ):
        assert owed.nudge(_stop(wt, _transcript(tmp_path, name, body))) is None
    # merely reading or naming the command is not running it
    named = '{"name":"Bash","input":{"command":"cat .claude/skills/wp-handover/SKILL.md"}}\n'
    assert owed.nudge(_stop(wt, _transcript(tmp_path, "named.jsonl", named))) is not None


def test_nudge_never_blocks_two_stops_in_a_row(
    wp_branch_at_rest: tuple[Path, Path], tmp_path: Path
) -> None:
    _, wt = wp_branch_at_rest
    t = _transcript(tmp_path, "quiet.jsonl", "{}\n")
    assert owed.nudge(_stop(wt, t, stop_hook_active=True)) is None


def test_nudge_is_silent_mid_flight(
    wp_branch_at_rest: tuple[Path, Path], tmp_path: Path
) -> None:
    """Dirty tree or unpushed work is a session still working, not one ending."""
    _, wt = wp_branch_at_rest
    t = _transcript(tmp_path, "quiet.jsonl", "{}\n")
    (wt / "src" / "fixture.py").write_text("# edited\n", encoding="utf-8")
    assert owed.nudge(_stop(wt, t)) is None
    commit_wp(wt, "9001", "2026-09-02")
    assert owed.nudge(_stop(wt, t)) is None  # clean again, but unpushed
    _git(wt, "push", "-q")
    assert owed.nudge(_stop(wt, t)) is not None


def test_nudge_needs_a_wp_branch_that_added_something(
    wp_branch_at_rest: tuple[Path, Path], tmp_path: Path
) -> None:
    main, wt = wp_branch_at_rest
    t = _transcript(tmp_path, "quiet.jsonl", "{}\n")
    assert owed.nudge(_stop(main, t)) is None  # main adds nothing to origin/main
    _git(wt, "branch", "-m", "wp9001-fixture", "tidy-up")
    assert owed.nudge(_stop(wt, t)) is None  # commits, but not a WP branch
    assert owed.nudge(_stop(tmp_path, t)) is None  # not a repository at all


def test_nudge_does_not_require_a_wp_prefixed_commit(
    wp_branch_at_rest: tuple[Path, Path], tmp_path: Path
) -> None:
    """A docs-only WP session owes its handover as much as a code one.

    Its commits are ``docs:``/``tooling:`` (39 of the last 400 on main), and
    the branch — not the commit subject — is what names the WP.
    """
    main, wt = wp_branch_at_rest
    _git(wt, "reset", "-q", "--hard", "origin/main")
    (wt / "note.md").write_text("prose\n", encoding="utf-8")
    _git(wt, "add", "-A")
    _git(wt, "commit", "-q", "-m", "docs: a paragraph")
    _git(wt, "push", "-q", "--force")
    reason = owed.nudge(_stop(wt, _transcript(tmp_path, "quiet.jsonl", "{}\n")))
    assert reason is not None and "WP-9001" in reason


def test_nudge_asks_once_per_head(
    wp_branch_at_rest: tuple[Path, Path], tmp_path: Path
) -> None:
    """A session that says "not finished" is not asked again until work lands."""
    _, wt = wp_branch_at_rest
    t = _transcript(tmp_path, "quiet.jsonl", "{}\n")
    assert owed.nudge(_stop(wt, t)) is not None
    assert owed.nudge(_stop(wt, t)) is None
    assert owed.nudge(_stop(wt, t, session_id="s2")) is not None  # a new session asks
    commit_wp(wt, "9001", "2026-09-03", code=True)
    _git(wt, "push", "-q")
    assert owed.nudge(_stop(wt, t)) is not None  # more work landed


def test_nudge_fails_silent_on_a_signal_it_cannot_measure(
    wp_branch_at_rest: tuple[Path, Path], tmp_path: Path
) -> None:
    """No readable transcript reads as "ran": never block on an unmeasured claim."""
    _, wt = wp_branch_at_rest
    assert owed.nudge(_stop(wt)) is None
    assert owed.nudge(_stop(wt, tmp_path / "missing.jsonl")) is None


# --------------------------------------------------------------------------- #
# The WP claim (.claude/hooks/wp_claim.py, WP-1422): one WP per session, so two
# sessions never spend a day on the same work.
# --------------------------------------------------------------------------- #

_claim_spec = importlib.util.spec_from_file_location(
    "wp_claim_hook", ROOT / ".claude" / "hooks" / "wp_claim.py"
)
claim = importlib.util.module_from_spec(_claim_spec)
_claim_spec.loader.exec_module(claim)

_create_spec = importlib.util.spec_from_file_location(
    "worktree_create_hook", ROOT / ".claude" / "hooks" / "worktree_create.py"
)
create = importlib.util.module_from_spec(_create_spec)
_create_spec.loader.exec_module(create)


@pytest.mark.parametrize(
    "name,wp",
    [
        ("wp1422-the-wp-two-sessions-picked", "1422"),
        ("1331-landing-page", "1331"),  # the repo writes both spellings
        ("wp-1422-x", "1422"),
        ("1422", "1422"),
        ("pr-bench", None),  # the bench claims nothing and must not
        ("termplot", None),
        ("wpem-benchmark", None),  # four digits required, not "any digits"
        ("main", None),
    ],
)
def test_a_name_declares_a_wp_or_declares_nothing(name: str, wp: str | None) -> None:
    assert claim.wp_from_name(name) == wp


@pytest.fixture
def two_trees(repo: Path) -> tuple[Path, Path, Path]:
    """A checkout with two WP worktrees, one of them nested inside the other.

    Nested because this repo really does that — ``.claude/worktrees/wp1402-x/
    .claude/worktrees/wp1403-y`` on 2026-09-15 — and containment alone would
    then assign the inner tree's session to the outer one as well.
    """
    (repo / "README").write_text("x\n", encoding="utf-8")
    # The real repo's rule, so the porcelain assertion below is about the claim
    # store and not about the fixture's own worktree directories.
    (repo / ".gitignore").write_text(".claude/worktrees/\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "init")
    outer = repo / ".claude" / "worktrees" / "wp9101-outer"
    _git(repo, "worktree", "add", "-q", "-b", "wp9101-outer", str(outer))
    inner = outer / ".claude" / "worktrees" / "wp9102-inner"
    _git(repo, "worktree", "add", "-q", "-b", "wp9102-inner", str(inner))
    return repo, outer, inner


def _sess(pid: int, cwd: Path, age: str = "01:00"):
    return hook.Session(pid, age, str(cwd))


def _porcelain(tree: Path) -> str:
    return subprocess.run(
        ["git", "status", "--porcelain"], cwd=tree, capture_output=True, text=True
    ).stdout.strip()


def test_the_main_checkout_claims_nothing(two_trees: tuple[Path, Path, Path]) -> None:
    """It is read-only for a session (worktree_only.py), so it holds no WP."""
    main, _outer, _inner = two_trees
    trees = claim.worktree_branches(main)
    assert claim.main_checkout(trees) == main.resolve()
    assert [h.wp for h in claim.occupancy(trees, [], set(), {}, main)] == ["9101", "9102"]


def test_a_session_holds_the_deepest_tree_that_contains_it(
    two_trees: tuple[Path, Path, Path]
) -> None:
    main, outer, inner = two_trees
    trees = claim.worktree_branches(main)
    sessions = [_sess(11, outer), _sess(22, inner / "src"), _sess(33, main)]
    by_wp = {h.wp: h for h in claim.occupancy(trees, sessions, set(), {}, main)}
    assert [s.pid for s in by_wp["9101"].sessions] == [11]
    assert [s.pid for s in by_wp["9102"].sessions] == [22]


def test_the_scanning_session_is_not_reported_as_a_holder(
    two_trees: tuple[Path, Path, Path]
) -> None:
    """Excluded by pid, so a session is never blocked by its own presence."""
    main, outer, _inner = two_trees
    trees = claim.worktree_branches(main)
    holders = claim.occupancy(trees, [_sess(11, outer)], {11}, {}, main)
    assert [h.held for h in holders] == [False, False]


def test_a_claim_overrides_the_branch_the_tree_is_on(
    two_trees: tuple[Path, Path, Path]
) -> None:
    """The measured case: a tree resumed for a different WP than it is named
    for (2026-09-15, tree ``wp1404-*``, branch ``wp1413-*``, working 1413)."""
    main, outer, _inner = two_trees
    assert claim.write_claim(main, outer, "9199", by="session") is not None
    trees = claim.worktree_branches(main)
    held = {
        h.worktree: h
        for h in claim.occupancy(trees, [], set(), claim.read_claims(main), main)
    }[outer.resolve()]
    assert (held.wp, held.source, held.branch) == ("9199", "claim", "wp9101-outer")

    assert claim.release_claim(main, outer) is True
    assert claim.release_claim(main, outer) is False  # idempotent
    back = {
        h.worktree: h
        for h in claim.occupancy(trees, [], set(), claim.read_claims(main), main)
    }[outer.resolve()]
    assert (back.wp, back.source) == ("9101", "branch")


def test_the_store_is_shared_by_every_worktree_and_tracked_by_none(
    two_trees: tuple[Path, Path, Path]
) -> None:
    """Git guarantees the common dir is one directory for the whole repository,
    which is why a claim crosses branches that never merge."""
    main, outer, inner = two_trees
    dirs = {claim.claims_dir(t) for t in (main, outer, inner)}
    assert len(dirs) == 1 and None not in dirs
    claim.write_claim(main, outer, "9199")
    for tree in (main, outer, inner):
        assert claim.read_claims(tree, prune=False)[outer.resolve()].wp == "9199"
        assert _porcelain(tree) == ""


def test_a_claim_dies_with_its_worktree(two_trees: tuple[Path, Path, Path]) -> None:
    """Pruned on read, so the ledger can never describe a tree that is gone and
    there is no expiry policy to tune.  A stale claim would be a false alarm,
    and a false alarm costs more than no alarm (session_start.py's docstring)."""
    main, outer, _inner = two_trees
    claim.write_claim(main, outer, "9199")
    _git(main, "worktree", "remove", "--force", str(outer))
    assert claim.read_claims(main) == {}
    assert list(claim.claims_dir(main).glob("*.json")) == []


def test_an_unreadable_claim_is_dropped_rather_than_raised(
    two_trees: tuple[Path, Path, Path]
) -> None:
    main, outer, _inner = two_trees
    claim.write_claim(main, outer, "9199")
    junk = claim.claims_dir(main) / "junk.json"
    junk.write_text("{not json", encoding="utf-8")
    assert set(claim.read_claims(main)) == {outer.resolve()}
    assert not junk.exists()


def test_two_live_trees_on_one_wp_are_the_clash(
    two_trees: tuple[Path, Path, Path]
) -> None:
    main, outer, inner = two_trees
    claim.write_claim(main, inner, "9101")  # inner now says it is on outer's WP
    trees = claim.worktree_branches(main)
    holders = claim.occupancy(
        trees, [_sess(11, outer), _sess(22, inner)], set(), claim.read_claims(main), main
    )
    assert claim.clashes(holders) == ["9101"]
    assert claim.clashes([h for h in holders if h.worktree == outer.resolve()]) == []


def test_a_closed_wp_whose_tree_was_kept_is_not_reported(
    two_trees: tuple[Path, Path, Path]
) -> None:
    """Four of this repo's six trees on 2026-09-15 were finished work whose
    directory had not been removed.  Printing them puts the live row fifth."""
    main, _outer, inner = two_trees
    trees = claim.worktree_branches(main)
    holders = claim.occupancy(trees, [_sess(11, inner)], set(), {}, main)
    rows = claim.bears_on_a_clash(holders, {"9101": "✅", "9102": "✅"})
    assert [(h.wp, h.held) for h in rows] == [("9102", True)]  # held survives closing
    assert [h.wp for h in claim.bears_on_a_clash(holders, {"9101": "🔄"})] == ["9101", "9102"]


def test_held_elsewhere_excludes_this_tree(two_trees: tuple[Path, Path, Path]) -> None:
    main, outer, inner = two_trees
    trees = claim.worktree_branches(main)
    holders = claim.occupancy(trees, [_sess(11, outer), _sess(22, inner)], set(), {}, main)
    assert [h.wp for h in claim.held_elsewhere(holders, outer)] == ["9102"]
    assert [h.wp for h in claim.held_elsewhere(holders, None)] == ["9101", "9102"]


def test_the_refusal_names_the_holder_and_the_way_past_it(
    two_trees: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A refusal with no override is a trap: a session parked idle in a tree it
    has finished with would block the next one for ever."""
    main, outer, _inner = two_trees
    monkeypatch.setattr(create.session_start, "live_sessions", lambda: [_sess(11, outer)])
    monkeypatch.setattr(create.session_start, "_ancestors", lambda: set())

    message = create.clash_refusal(main, "9101")
    assert "pid 11" in message and "wp9101-outer" in message
    # Read back as a POSIX shell reads it: a bare Windows path lost its backslashes.
    (command,) = [line for line in message.splitlines() if "release --worktree" in line]
    assert shlex.split(command)[-1] == str(outer.resolve())

    assert create.clash_refusal(main, "9102") == ""  # a dormant tree never refuses
    assert create.clash_refusal(main, "9999") == ""  # nothing at all


def test_the_session_start_line_is_silent_without_a_second_tree(repo: Path) -> None:
    """A machine running one session prints nothing here, so the flag stays
    worth reading on the day it fires."""
    write_wp(repo, "9001", "✅ 2026-08-02 — done", ["2026-08-02"])
    commit_wp(repo, "9001", "2026-08-01")
    make_venv(repo, repo / "src")
    assert hook.claim_lines(repo) == []
    assert len(hook.render(repo).splitlines()) == 1


def test_the_session_start_line_names_the_other_session(
    two_trees: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    main, outer, inner = two_trees
    write_wp(main, "9102", "🔄 2026-09-15 — in flight", ["2026-09-15"])
    monkeypatch.setattr(hook, "live_sessions", lambda: [_sess(22, inner, "03:14")])
    monkeypatch.setattr(hook, "_ancestors", lambda: set())

    (line,) = hook.claim_lines(outer)
    assert "WP-9102 held by pid 22 up 03:14" in line
    assert "wp9102-inner" in line and hook.CLAIM_HINT in line
    assert hook.claim_lines(inner) == []  # its own tree is not news to it


def test_a_wp_tree_with_no_wp_branch_falls_back_to_its_own_name(
    two_trees: tuple[Path, Path, Path]
) -> None:
    """The third ``source`` value, which nothing else reaches.

    A detached HEAD has no branch to read, and a branch renamed to something
    that names no WP is the same case.  Declared as a vocabulary member, so it
    needs a producer and a test naming it (WP-1076's class).
    """
    main, outer, _inner = two_trees
    _git(outer, "checkout", "-q", "--detach")
    trees = claim.worktree_branches(main)
    assert trees[outer.resolve()] is None
    held = {h.worktree: h for h in claim.occupancy(trees, [], set(), {}, main)}[outer.resolve()]
    assert (held.wp, held.source, held.branch) == ("9101", "tree", None)
    assert held.provenance == "from the tree"


def test_a_claim_says_who_declared_it_and_when(
    two_trees: tuple[Path, Path, Path]
) -> None:
    """``by`` and ``declared`` are written into every claim; this reads them.

    The create hook's automatic claim and a session's correction are the two
    cases, and ``source`` alone says "claim" for both.
    """
    main, outer, inner = two_trees
    _git(outer, "checkout", "-q", "--detach")  # no branch to outrank the hook's claim
    claim.write_claim(main, outer, "9199", by="worktree")
    claim.write_claim(main, inner, "9198", by="session")
    stored = claim.read_claims(main)
    assert {c.by for c in stored.values()} == {"worktree", "session"}

    trees = claim.worktree_branches(main)
    by_path = {h.worktree: h for h in claim.occupancy(trees, [], set(), stored, main)}
    # The stored date, not today's: this asserts that provenance renders the
    # fields the claim carries, never that the clock agrees with itself.
    when = stored[outer.resolve()].declared
    assert by_path[outer.resolve()].provenance == f"from the claim, by worktree {when}"
    assert by_path[inner.resolve()].provenance == f"from the claim, by session {when}"
    assert claim.describe(by_path[outer.resolve()], main).endswith(
        f"(from the claim, by worktree {when})"
    )


def test_the_create_hooks_claim_never_outranks_the_branch(
    two_trees: tuple[Path, Path, Path]
) -> None:
    """The claim written from a tree's *name* is the weakest source, not the
    strongest, so it cannot pin a resumed tree to the WP it was named for.

    This is the measured case (2026-09-15: tree ``wp1404-*``, branch
    ``wp1413-*``, working 1413) run forward through the hook that makes trees.
    Ranked with a session's claim, the automatic one re-elevated the tree name
    above the branch and answered 9101 for ever.
    """
    main, outer, _inner = two_trees
    _git(outer, "checkout", "-q", "-b", "wp9199-resumed")
    claim.write_claim(main, outer, "9101", by="worktree")  # what the create hook wrote
    trees = claim.worktree_branches(main)
    held = {
        h.worktree: h
        for h in claim.occupancy(trees, [], set(), claim.read_claims(main), main)
    }[outer.resolve()]
    assert (held.wp, held.source, held.provenance) == ("9199", "branch", "from the branch")

    # A session saying so is the correction, and it still outranks the branch.
    claim.write_claim(main, outer, "9101", by="session")
    corrected = {
        h.worktree: h
        for h in claim.occupancy(trees, [], set(), claim.read_claims(main), main)
    }[outer.resolve()]
    assert (corrected.wp, corrected.source) == ("9101", "claim")


def test_the_main_checkout_is_gits_first_tree_not_the_shallowest_path(
    two_trees: tuple[Path, Path, Path], tmp_path: Path
) -> None:
    """A worktree outside ``.claude/worktrees`` can sit above the checkout.

    Under the shallowest-path rule that tree was called the main checkout and
    dropped from the scan, so the one tree a session had gone out of its way to
    make was the one nobody could see.
    """
    main, _outer, _inner = two_trees
    outside = tmp_path / "wp9103-outside"  # one path component; main has many
    _git(main, "worktree", "add", "-q", "-b", "wp9103-outside", str(outside))
    trees = claim.worktree_branches(main)
    assert claim.main_checkout(trees) == main.resolve()
    assert "9103" in {h.wp for h in claim.occupancy(trees, [], set(), {}, main)}


def test_a_dormant_row_says_dormant_rather_than_held_by_no_session(
    two_trees: tuple[Path, Path, Path]
) -> None:
    """Two states are the whole vocabulary, and one line may not claim both."""
    main, outer, _inner = two_trees
    trees = claim.worktree_branches(main)
    (holder,) = [h for h in claim.occupancy(trees, [], set(), {}, main) if h.wp == "9101"]
    line = claim.describe(holder, main)
    assert line.startswith("WP-9101 dormant in") and "no session" not in line


# --------------------------------------------------------------------------- #
# The ghostshift half (WP-2077): a runner works in an ``agent-<id>`` tree whose
# only process is the shift lead's, in the main checkout, so the process scan
# reads its tree as dormant.  The shift's claim, a ref on origin, says otherwise.
# --------------------------------------------------------------------------- #


def _out(cwd: Path, *args: str, stdin: str | None = None) -> str:
    return subprocess.run(
        ["git", "-c", "user.email=wp@test", "-c", "user.name=wp", *args],
        cwd=cwd, input=stdin, check=True, capture_output=True, text=True,
    ).stdout.strip()


def _ghost_claim(repo: Path, item: str, taken: float, pr: int | None = None) -> None:
    """Push a claim shaped as ghostshift's ``claim.py`` writes one."""
    record = {"owner": "laptop-ab12-c0ffee", "item": item, "taken": taken, "pr": pr,
              "at": "2026-11-02T00:00:00+00:00"}
    empty = _out(repo, "mktree", stdin="")
    sha = _out(repo, "commit-tree", empty, stdin=json.dumps(record))
    _out(repo, "push", "-q", "origin", f"{sha}:{claim.GHOST_NS}/{item}")


@pytest.fixture
def ghost_origin(two_trees: tuple[Path, Path, Path], tmp_path: Path):
    """The two-tree checkout plus a runner's tree and a bare origin to hold claims."""
    main, _outer, _inner = two_trees
    origin = tmp_path / "origin.git"
    _git(tmp_path, "init", "-q", "--bare", str(origin))
    _git(main, "remote", "add", "origin", str(origin))
    runner = main / ".claude" / "worktrees" / "agent-a1b2c3"
    _git(main, "worktree", "add", "-q", "-b", "wp9103-runner", str(runner))
    return main, runner


def test_a_ghostshift_claim_is_read_off_origin(ghost_origin) -> None:
    main, _runner = ghost_origin
    _ghost_claim(main, "wp-9103", 1_000.0, pr=77)
    _ghost_claim(main, "issue-55", 1_000.0)
    assert claim.read_ghost_claims(main) == []  # nothing until fetched
    assert claim.fetch_ghost_claims(main)
    claims = {c.item: c for c in claim.read_ghost_claims(main)}
    assert claims["wp-9103"] == claim.GhostClaim(
        "wp-9103", "9103", "laptop-ab12-c0ffee", 1_000.0, 77)
    assert claims["issue-55"].wp is None  # not a WP, so no WP row
    # A record this cannot read is skipped: the create hook calls this, and a
    # raise there would refuse every WP tree.
    empty = _out(main, "mktree", stdin="")
    for item, body in (("wp-9104", "[1, 2]"), ("wp-9105", '{"taken": "soon"}')):
        sha = _out(main, "commit-tree", empty, stdin=body)
        _out(main, "push", "-q", "origin", f"{sha}:{claim.GHOST_NS}/{item}")
    assert claim.fetch_ghost_claims(main)
    assert sorted(c.item for c in claim.read_ghost_claims(main)) == ["issue-55", "wp-9103"]
    for item in ("wp-9104", "wp-9105"):
        _out(main, "push", "-q", "origin", f":{claim.GHOST_NS}/{item}")
    # A released claim leaves the local copy on the next fetch.
    _out(main, "push", "-q", "origin", f":{claim.GHOST_NS}/issue-55")
    assert claim.fetch_ghost_claims(main)
    assert [c.item for c in claim.read_ghost_claims(main)] == ["wp-9103"]


@pytest.mark.parametrize(
    "pr,age_h,pr_state,live",
    [
        (None, 1, None, True),  # no PR, inside 24 h
        (None, 25, None, False),  # no PR, past 24 h: free
        (77, 99, True, True),  # a PR still open holds it however old
        (77, 1, False, False),  # merged or closed: free
        (77, 1, None, None),  # gh could not say
    ],
)
def test_a_ghostshift_claim_frees_as_claim_py_says(pr, age_h, pr_state, live) -> None:
    c = claim.GhostClaim("wp-9103", "9103", "o", 0.0, pr)
    assert claim.ghost_live(c, lambda n: pr_state, age_h * 3600.0) is live


def test_the_refusal_fires_on_a_live_ghostshift_claim_only(
    ghost_origin, monkeypatch: pytest.MonkeyPatch
) -> None:
    main, _runner = ghost_origin
    _ghost_claim(main, "wp-9103", time.time(), pr=77)
    state = {"value": "OPEN\n"}
    monkeypatch.setattr(claim, "_gh", lambda root, *a, **k: state["value"])

    message = claim.ghost_refusal(main, "9103")
    assert "laptop-ab12-c0ffee" in message and "PR #77" in message
    assert "claim.py release wp-9103" in message  # the way past it
    assert f"git push origin :{claim.GHOST_NS}/wp-9103" in message
    assert claim.ghost_refusal(main, "9101") == ""  # no claim on that WP

    state["value"] = "MERGED\n"
    assert claim.ghost_refusal(main, "9103") == ""
    state["value"] = None  # gh offline: an unknown state never refuses
    assert claim.ghost_refusal(main, "9103") == ""


def test_status_calls_a_runner_tree_held_rather_than_dormant(
    ghost_origin, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    """The measured miss: /wp-start offered a live runner's tree to resume."""
    main, runner = ghost_origin
    _ghost_claim(main, "wp-9103", time.time())
    monkeypatch.setattr(claim.sibling("session_start"), "live_sessions", lambda: [])
    monkeypatch.setattr(claim, "_gh", lambda root, *a, **k: "[]")

    claim._status(main, main)
    out = capsys.readouterr().out
    (row,) = [line for line in out.splitlines() if "agent-a1b2c3" in line]
    assert "held by ghostshift laptop-ab12-c0ffee" in row and "dormant" not in row
    assert "⚠ WP-9103 held by ghostshift laptop-ab12-c0ffee" in out
    (outer_row,) = [line for line in out.splitlines() if "WP-9101 " in line]
    assert "dormant" in outer_row  # an unclaimed tree is untouched

    # Naming another WP narrows the claim list, never the table's answer.
    claim._status(main, main, "9101")
    out = capsys.readouterr().out
    (row,) = [line for line in out.splitlines() if "agent-a1b2c3" in line]
    assert "held by ghostshift" in row
    assert "none holds WP-9101" in out

    # From the runner's own tree, its claim is named as possibly its own.
    claim._status(main, runner, "9103")
    assert "a runner's own claim" in capsys.readouterr().out


def test_a_process_table_nobody_can_read_is_never_called_empty(
    ghost_origin, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    """An empty list read every tree as dormant, so /wp-start would offer a tree
    a live session sat in (WP-2385).  The scan says it could not look, and so
    does every reader: the start report's first line and the claim table."""
    main, _runner = ghost_origin
    monkeypatch.setattr(hook, "_run", lambda *args: None)
    monkeypatch.setattr(hook.windows_probe, "process_table", lambda: None)
    assert hook.live_sessions() is None

    monkeypatch.setattr(claim.sibling("session_start"), "live_sessions", lambda: None)
    monkeypatch.setattr(claim, "_gh", lambda root, *a, **k: "[]")
    claim._status(main, main)
    (row,) = [line for line in capsys.readouterr().out.splitlines() if "WP-9101 " in line]
    assert hook.UNSEEN in row and "dormant" not in row

    monkeypatch.setattr(hook, "live_sessions", lambda: None)
    (first, *_) = hook.render(main).splitlines()
    assert "other sessions unseen" in first
    assert hook.claim_lines(main) == []  # nothing seen, so nothing claimed


def test_a_session_nobody_can_place_leaves_no_tree_dormant(
    ghost_origin, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    """It may sit in any tree.  A tree another session is seen in stays held."""
    main, _runner = ghost_origin
    inner = next(t for t in claim.worktree_branches(main) if t.name == "wp9102-inner")
    scan = [_sess(22, inner), hook.Session(33, "00:10", None)]
    monkeypatch.setattr(claim.sibling("session_start"), "live_sessions", lambda: scan)
    monkeypatch.setattr(claim, "_gh", lambda root, *a, **k: "[]")
    claim._status(main, main)
    out = capsys.readouterr().out
    (outer_row,) = [line for line in out.splitlines() if "WP-9101 " in line]
    assert "unknown: claude pid 33 is running" in outer_row and "dormant" not in out
    (inner_row,) = [line for line in out.splitlines() if "WP-9102 " in line]
    assert "held by pid 22" in inner_row

    monkeypatch.setattr(hook, "live_sessions", lambda: scan)
    monkeypatch.setattr(hook, "_ancestors", lambda: set())
    assert "claude pid 33 in a folder this scan cannot read" in hook.render(main).splitlines()[0]
    monkeypatch.setattr(hook, "_ancestors", lambda: {33})  # the session running the scan
    assert "pid 33" not in hook.render(main)


@pytest.mark.parametrize(("still_runs", "found"), [(True, [(999999999, None)]), (False, [])])
def test_a_missing_lsof_does_not_drop_a_running_session(
    still_runs: bool, found: list, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``ps`` lists the session and nothing says where it sits.  Dropped, its
    tree read as dormant; kept only while it runs, a session that ended between
    the two reads costs nothing."""
    from types import SimpleNamespace

    def run(*args: str):
        if args[:2] == ("ps", "-axwwo"):
            return "999999999 00:10 claude\n"
        return "999999999\n" if args[0] == "ps" and still_runs else None

    monkeypatch.setattr(hook, "sys", SimpleNamespace(platform="linux"))
    monkeypatch.setattr(hook, "_run", run)
    assert [(s.pid, s.cwd) for s in hook.live_sessions()] == found


# --------------------------------------------------------------------------- #
# The Windows half (.claude/hooks/windows_probe.py, WP-2385).  The rules are
# pure and run everywhere; the two calls into kernel32 run on Windows.
# --------------------------------------------------------------------------- #

probe = hook.windows_probe


def test_windows_places_a_session_by_the_record_its_own_process_wrote(tmp_path: Path) -> None:
    P = probe.Proc
    table = {
        1: P(0, "powershell.exe", 100),
        10: P(1, "claude.exe", 200),  # recorded
        11: P(10, "claude.exe", 210),  # its search helper
        20: P(1, "claude.exe", 300),  # a Remote Control server
        21: P(20, "claude.exe", 310),  # the recorded session it hosts
        30: P(1, "claude.exe", 400, desktop=True),
        31: P(30, "claude.exe", 410, desktop=True),
        32: P(30, "claude.exe", 420),  # the app's own session, recorded
    }
    records = [
        {"pid": 10, "procStart": 200, "cwd": "C:/a"},
        {"pid": 21, "procStart": "310", "cwd": "C:/b"},
        {"pid": 32, "procStart": 420, "cwd": "C:/c"},
        {"pid": 99, "procStart": 1, "cwd": "C:/gone"},  # its process has ended
        {"pid": 1, "procStart": 50, "cwd": "C:/reused"},  # a crash's file, its pid reused
        {"cwd": "C:/no-pid"},
    ]
    sessions = tmp_path / ".claude" / "sessions"
    sessions.mkdir(parents=True)
    for i, record in enumerate(records):
        (sessions / f"{i}.json").write_text(json.dumps(record), encoding="utf-8")
    (sessions / "torn.json").write_text('{"pid": ', encoding="utf-8")
    read = probe.session_records([tmp_path / ".claude", tmp_path / ".claude", tmp_path / "absent"])
    assert len(read) == len(records)
    assert probe.place(table, read) == {10: "C:/a", 21: "C:/b", 32: "C:/c"}


@pytest.mark.parametrize(
    "record",
    [
        None,  # its config directory is one the scan does not know
        {"pid": 10, "procStart": 199, "cwd": "C:/a"},  # another process's, before this pid's reuse
        {"pid": 10, "procStart": 200},  # a Claude Code that writes no cwd
        {"pid": 10, "cwd": "C:/a"},  # one that writes no start time cannot be told from a stale file
    ],
)
def test_windows_keeps_a_claude_process_it_cannot_place(record) -> None:
    table = {10: probe.Proc(0, "claude.exe", 200), 11: probe.Proc(0, "python.exe", 200)}
    assert probe.place(table, [record] if record else []) == {10: None}


@pytest.mark.parametrize(
    ("record", "found"),
    [
        ({"pid": 10, "procStart": 200, "cwd": "C:/a"}, {10: "C:/a"}),
        ({"pid": 10, "procStart": 200}, {10: None}),  # writes no cwd
        ({"pid": 10, "cwd": "C:/a"}, {10: None}),  # writes no start time
        ({"pid": 10, "procStart": 199, "cwd": "C:/a"}, {}),  # the pid is another program's now
    ],
)
def test_windows_keeps_a_node_session_its_record_cannot_place(record: dict, found: dict) -> None:
    """An old npm install runs as ``node.exe``, so its record is the only sign
    of it.  Dropped for lacking a folder, its tree read as dormant."""
    assert probe.place({10: probe.Proc(0, "node.exe", 200)}, [record]) == found


def test_windows_takes_no_reused_pid_for_a_parent() -> None:
    P = probe.Proc
    table = {5: P(7, "bash.exe", 300), 7: P(9, "claude.exe", 200), 9: P(5, "x.exe", 250)}
    assert probe.ancestors(table, 5) == {7}  # 9 is younger than 7, so it started nothing older
    helper = {10: P(0, "claude.exe", 500), 11: P(10, "claude.exe", 400)}
    placed = probe.place(helper, [{"pid": 10, "procStart": 500, "cwd": "C:/a"}])
    assert placed == {10: "C:/a", 11: None}


def test_windows_ages_read_as_ps_prints_them() -> None:
    now = 1_800_000_000.0
    born = lambda ago: int((now - ago) * 1e7) + probe._FILETIME_UNIX  # noqa: E731
    assert [probe.etime(born(s), now) for s in (7, 3661, 90061)] == ["00:07", "01:01:01", "01-01:01:01"]
    assert probe.etime(None, now) == "?"


@pytest.mark.skipif(sys.platform != "win32", reason="kernel32's process table")
def test_the_windows_process_table_holds_this_process_and_its_parent() -> None:
    table = probe.process_table()
    born = (table[os.getpid()].started - probe._FILETIME_UNIX) / 1e7
    assert 0 <= time.time() - born < 86400
    assert os.getppid() in probe.ancestors(table, os.getpid())


def test_the_start_report_is_about_the_tree_the_payload_names(repo: Path, tmp_path: Path) -> None:
    """The hook starts in the launch checkout, and the session may sit in a
    worktree.  ``select`` cannot wait on a Windows pipe, so the payload was
    never read there (WP-2385)."""
    script = ROOT / ".claude" / "hooks" / "session_start.py"
    launch = tmp_path / "launch"
    launch.mkdir()
    out = subprocess.run(
        [sys.executable, str(script)], input=json.dumps({"cwd": str(repo)}).encode(),
        cwd=launch, capture_output=True, timeout=60,
    ).stdout.decode("utf-8")
    assert Path(out.split(" @ ")[0]).resolve() == repo.resolve()


# --------------------------------------------------------------------------- #
# The contributor half (WP-1422): a clash with someone on another machine, which
# no local process scan can see.
# --------------------------------------------------------------------------- #


def _pr(number, title, body="", author="someone", branch="pr/x", files=()):
    return {
        "number": number, "title": title, "body": body,
        "author": {"login": author}, "headRefName": branch,
        "updatedAt": "2026-09-10T12:00:00Z", "isDraft": False,
        "files": [{"path": p} for p in files],
    }


def test_a_pr_that_names_no_wp_is_still_reached_through_its_issue(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The measured shape of every contributor PR on this repo, 2026-09-15.

    `pr/cell-degenerate-guard`, `pr/skill-recipe-rows-7g` and `cw-neutron-seed`
    were all on forks, so absent from `git ls-remote origin`, and not one named
    a WP in its branch, title or body.  They cite issues, and WP files cite the
    issues they close, so PR -> issue -> WP is the only chain that reaches them.
    """
    (repo / "docs" / "wp").mkdir(parents=True, exist_ok=True)
    (repo / "docs" / "wp" / "9301-bounds.md").write_text(
        "# WP-9301\n\nCloses #283.\n", encoding="utf-8"
    )
    monkeypatch.setattr(
        claim, "_gh",
        lambda root, *a, **k: json.dumps([
            _pr(289, "lattice: name a degenerate cell (#283)", branch="pr/cell-guard")
        ]),
    )
    (pr,) = claim.open_prs(repo)
    assert (pr.wps, pr.issues, pr.chain, pr.author) == ((), (283,), (283,), "someone")

    (o,) = claim.overlaps([pr], claim.wp_issue_citations(repo))
    assert (o.wp, o.via) == ("9301", "issue #283")


def test_a_pr_that_names_a_wp_outright_does_not_go_through_an_issue(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Title, an edited WP file or the branch: the direct claim, which beats
    the issue chain and must not also produce issue rows."""
    (repo / "docs" / "wp").mkdir(parents=True, exist_ok=True)
    (repo / "docs" / "wp" / "9301-bounds.md").write_text("Closes #283.\n", encoding="utf-8")
    citations = claim.wp_issue_citations(repo)

    monkeypatch.setattr(claim, "_gh", lambda root, *a, **k: json.dumps([
        _pr(330, "WP-9302: something", body="see #283"),
    ]))
    (pr,) = claim.open_prs(repo)
    assert pr.wps == ("9302",)
    (o,) = claim.overlaps([pr], citations)
    assert (o.wp, o.via) == ("9302", "names it")

    monkeypatch.setattr(claim, "_gh", lambda root, *a, **k: json.dumps([
        _pr(331, "no wp here", files=["docs/wp/9303-thing.md", "src/x.py"]),
    ]))
    (pr,) = claim.open_prs(repo)
    assert pr.wps == ("9303",)  # the WP file it edits


def test_this_session_s_own_pr_is_not_reported_back_to_it(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (repo / "docs" / "wp").mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(claim, "_gh", lambda root, *a, **k: json.dumps([
        _pr(330, "WP-9302: mine", branch="wp9302-mine"),
        _pr(331, "WP-9304: someone else's", branch="wp9304-theirs"),
    ]))
    prs = claim.open_prs(repo)
    assert [o.wp for o in claim.overlaps(prs, {})] == ["9302", "9304"]
    assert [o.wp for o in claim.overlaps(prs, {}, branch="wp9302-mine")] == ["9304"]


def test_gh_declining_is_not_an_empty_table(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """"No PRs" and "could not look" must not read alike: only the second
    should stop a session trusting what it sees."""
    monkeypatch.setattr(claim, "_gh", lambda root, *a, **k: None)
    assert claim.open_prs(repo) is None
    monkeypatch.setattr(claim, "_gh", lambda root, *a, **k: "not json{")
    assert claim.open_prs(repo) is None
    monkeypatch.setattr(claim, "_gh", lambda root, *a, **k: "[]")
    assert claim.open_prs(repo) == []


def test_a_listing_at_gh_s_limit_reads_as_possibly_cut_off(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """gh stops at ``--limit`` and says nothing, so a list that reached it may
    be the first part of a longer backlog (WP-2312).  The limit asked for is
    the constant the guard compares against, so the two cannot drift."""
    asked = []

    def fake(root, *a, **k):
        asked.append(a)
        return json.dumps([_pr(n, f"pr {n}") for n in range(1, claim.OPEN_PR_LIMIT + 1)])

    monkeypatch.setattr(claim, "_gh", fake)
    prs = claim.open_prs(repo)
    listing = asked[0]
    assert listing[listing.index("--limit") + 1] == str(claim.OPEN_PR_LIMIT)
    assert claim.listing_cut(prs)
    assert not claim.listing_cut(prs[:-1])
    assert not claim.listing_cut(None)  # "could not look" is its own answer


def test_a_pr_missing_from_a_cut_list_is_unknown_not_closed() -> None:
    """A ghostshift claim naming a PR past the cut read as closed and was
    dropped from ``status`` (WP-2312); only an uncut list can say closed."""
    from types import SimpleNamespace

    cut = [SimpleNamespace(number=n) for n in range(1, claim.OPEN_PR_LIMIT + 1)]
    assert claim.pr_open_in(cut)(1) is True
    assert claim.pr_open_in(cut)(99_999) is None
    assert claim.pr_open_in(cut[:-1])(99_999) is False
    assert claim.pr_open_in(None)(1) is None


def test_one_broad_issue_does_not_fill_the_table_with_one_pr(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Measured: issue #287 is cited by five WP files, so printing per WP gave
    PR #291 five of the first live table's eight rows.  Grouping by PR shows the
    fan-out as a list, which is also what it is — weaker evidence than a PR that
    names one WP — with no threshold invented to say so."""
    wpdir = repo / "docs" / "wp"
    wpdir.mkdir(parents=True, exist_ok=True)
    for n in ("9401", "9402", "9403", "9404", "9405"):
        (wpdir / f"{n}-x.md").write_text("Closes #287.\n", encoding="utf-8")
    monkeypatch.setattr(claim, "_gh", lambda root, *a, **k: json.dumps([
        _pr(291, "skill: rows join 7g (#287)"),
    ]))
    found = claim.overlaps(claim.open_prs(repo), claim.wp_issue_citations(repo))
    assert len(found) == 5
    grouped = claim.by_pull_request(found)
    assert len(grouped) == 1
    pr, touched = grouped[0]
    assert pr.number == 291 and len(touched) == 5
    line = claim.describe_pull_request(pr, touched)
    assert "WP-9401, WP-9402, WP-9403, WP-9404, WP-9405" in line
    assert line.count("#291") == 1


def test_a_wp_file_with_no_issue_citation_matches_nothing(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    wpdir = repo / "docs" / "wp"
    wpdir.mkdir(parents=True, exist_ok=True)
    (wpdir / "9501-quiet.md").write_text("# WP-9501\n\nNo issue here.\n", encoding="utf-8")
    monkeypatch.setattr(claim, "_gh", lambda root, *a, **k: json.dumps([
        _pr(289, "something (#283)"),
    ]))
    assert claim.wp_issue_citations(repo) == {"9501": set()}
    assert claim.overlaps(claim.open_prs(repo), claim.wp_issue_citations(repo)) == []


def test_a_claim_pr_is_recognised_before_it_says_anything(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The branch names the WP, so a draft PR claims it from its first push.

    `/wp-start` step 4b opens the claim before the title is written and
    sometimes before a WP file is touched, so the branch has to be a source in
    its own right — it is the one thing a claim PR always has.
    """
    monkeypatch.setattr(claim, "_gh", lambda root, *a, **k: json.dumps([
        _pr(400, "", body="", branch="wp9601-the-thing"),
    ]))
    (pr,) = claim.open_prs(repo)
    assert pr.wps == ("9601",)
    (o,) = claim.overlaps([pr], {})
    assert (o.wp, o.via) == ("9601", "names it")


def test_the_stronger_sources_still_outrank_the_branch(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Title, then the WP file edited, then the branch.  A branch outlives the
    work it was cut for — a tree resumed for another WP keeps its old name — so
    it is the weakest of the three and must stay last."""
    monkeypatch.setattr(claim, "_gh", lambda root, *a, **k: json.dumps([
        _pr(401, "WP-9602: titled", branch="wp9601-stale"),
        _pr(402, "untitled", branch="wp9601-stale", files=["docs/wp/9603-x.md"]),
    ]))
    titled, filed = claim.open_prs(repo)
    assert titled.wps == ("9602",)  # title beats the branch
    assert filed.wps == ("9603",)  # the WP file beats the branch


def test_a_branch_naming_no_wp_claims_nothing(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every contributor PR measured on 2026-09-15 had such a branch
    (`pr/cell-degenerate-guard`), and they must still reach a WP by issue
    alone rather than by a branch that says nothing."""
    monkeypatch.setattr(claim, "_gh", lambda root, *a, **k: json.dumps([
        _pr(403, "lattice: a degenerate cell (#283)", branch="pr/cell-degenerate-guard"),
    ]))
    (pr,) = claim.open_prs(repo)
    assert pr.wps == () and pr.issues == (283,)
    assert [o.via for o in claim.overlaps([pr], {"9604": {283}})] == ["issue #283"]


def test_a_draft_claim_reads_as_a_draft(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A claim PR is a draft until the work is handed over, so the table has to
    say so: a draft holds the WP exactly as a ready PR does, and the reader
    needs to tell "claimed, in flight" from "finished, in review"."""
    raw = _pr(404, "WP-9605: claimed", branch="wp9605-x")
    raw["isDraft"] = True
    monkeypatch.setattr(claim, "_gh", lambda root, *a, **k: json.dumps([raw]))
    (pr,) = claim.open_prs(repo)
    assert pr.draft is True
    line = claim.describe_pull_request(pr, [("9605", "names it")])
    assert "(draft)" in line


# WP-2046: the check printed "none touching WP-1956" while PR #941 built all of
# it.  Its body named WP-1325 first, in passing, which was read as the claim and
# stopped the issue chain; and run from WP-1956's own tree, the own-PR filter
# dropped every row on WP-1956.


def _gh_answering(prs: list, pull_requests: tuple = ()):
    """A ``gh`` that lists *prs* and says which numbers are pull requests."""

    def gh(root, *args, **kw):
        if args[:2] == ("api", "graphql"):
            query = next(a for a in args if a.startswith("query="))
            asked = [int(n) for n in re.findall(r"issueOrPullRequest\(number: (\d+)\)", query)]
            kind = {n: "PullRequest" if n in pull_requests else "Issue" for n in asked}
            return json.dumps({"data": {"repository": {
                f"n{n}": {"__typename": t} for n, t in kind.items()
            }}})
        return json.dumps(prs)

    return gh


def test_a_body_mention_is_a_reference_and_the_issue_chain_still_runs(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """#941's shape: a body naming another WP first, the issue in the title.

    The issue reaches the WP citing it, and the body's WP stays a row of its
    own, marked as a mention rather than a claim.
    """
    wpdir = repo / "docs" / "wp"
    (wpdir / "9701-null-window.md").write_text("# WP-9701\n\nFrom #916.\n", encoding="utf-8")
    (wpdir / "9702-other.md").write_text("# WP-9702\n\nCites #941.\n", encoding="utf-8")
    monkeypatch.setattr(claim, "_gh", _gh_answering([
        _pr(941, "containment: the null window (#916)", author="contributor",
            body="Builds on WP-9325's fixture. Closes the gap.", branch="null-window"),
    ]))
    (pr,) = claim.open_prs(repo)
    assert (pr.wps, pr.mentions, pr.chain) == ((), ("9325",), (916,))
    found = claim.overlaps([pr], claim.wp_issue_citations(repo))
    assert [(o.wp, o.via) for o in found] == [("9325", "mentions it"), ("9701", "issue #916")]


def test_from_the_wp_s_own_tree_a_contributor_s_pr_still_shows(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The own-PR filter takes the tree's PR by head branch, never its WP.

    A fork may reuse the branch name, so a cross-repository PR is never the
    session's own.
    """
    (repo / "docs" / "wp" / "9701-x.md").write_text("From #916.\n", encoding="utf-8")
    fork = _pr(941, "containment (#916)", author="contributor", branch="wp9701-x")
    fork["isCrossRepository"] = True
    monkeypatch.setattr(claim, "_gh", _gh_answering([
        _pr(950, "WP-9701: the null window", author="me", branch="wp9701-x"), fork,
    ]))
    prs = claim.open_prs(repo)
    found = claim.overlaps(prs, claim.wp_issue_citations(repo), branch="wp9701-x")
    assert [(o.wp, o.pr.number) for o in found] == [("9701", 941)]


def test_status_from_the_wp_s_tree_lists_the_contributor_s_pr(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
) -> None:
    """The acceptance, end to end: `status NNNN` from WP-NNNN's own worktree."""
    (repo / "docs" / "wp" / "9701-x.md").write_text("From #916.\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "init")
    tree = tmp_path / "wp9701-x"
    _git(repo, "worktree", "add", "-q", "-b", "wp9701-x", str(tree))
    monkeypatch.setattr(claim, "_gh", _gh_answering([
        _pr(950, "WP-9701: the null window", author="me", branch="wp9701-x"),
        _pr(941, "containment (#916)", author="contributor", body="See WP-9325.",
            branch="null-window"),
    ]))
    claim._status(tree, tree, "9701")
    out = capsys.readouterr().out.split("Open pull requests")[1]
    assert "PR #941 by contributor" in out and "WP-9701 (issue #916)" in out
    assert "#950" not in out


def test_the_chain_follows_title_and_closing_issues_never_a_pull_request(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """WP files cite PR numbers too, so a PR followed as an issue linked one
    contributor PR to five WPs, one of them real (#1284, 2026-11-02).  A body's
    other numbers are context; a closing keyword is GitHub's own parse."""
    wpdir = repo / "docs" / "wp"
    (wpdir / "9801-a.md").write_text("Landed as PR #1257.\n", encoding="utf-8")
    (wpdir / "9802-b.md").write_text("See #1153.\n", encoding="utf-8")
    (wpdir / "9803-c.md").write_text("From #998.\n", encoding="utf-8")
    raw = _pr(1284, "magCIF follow-ups to #1257", body="see #1153; closes #998")
    raw["closingIssuesReferences"] = [{"number": 998}]
    monkeypatch.setattr(claim, "_gh", _gh_answering([raw], pull_requests=(1257,)))
    (pr,) = claim.open_prs(repo)
    assert pr.chain == (998,) and pr.issues == (998, 1153, 1257)
    assert [o.wp for o in claim.overlaps([pr], claim.wp_issue_citations(repo))] == ["9803"]

    # gh cannot classify: the title's number stays, an extra row and never a lost one.
    monkeypatch.setattr(claim, "_gh", lambda root, *a, **k: json.dumps([raw]))
    (pr,) = claim.open_prs(repo)
    assert pr.chain == (998, 1257)


def test_a_pr_naming_wps_only_by_their_files_names_every_one(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A rulings PR edits seven WP files and its title names none; the first
    file alone would hide the other six."""
    monkeypatch.setattr(claim, "_gh", _gh_answering([
        _pr(1317, "Record the rulings", branch="rulings",
            files=["docs/wp/9901-a.md", "docs/wp/9902-b.md", "docs/wp/README.md"]),
    ]))
    (pr,) = claim.open_prs(repo)
    assert pr.wps == ("9901", "9902")
    assert [o.wp for o in claim.overlaps([pr], {})] == ["9901", "9902"]


def test_one_unresolvable_number_does_not_void_the_classification(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``gh api graphql`` exits 1 when one alias resolves to nothing (a
    discussion, a typo), and still prints the others' data."""
    raw = _pr(1284, "follow-ups to #1257 (see discussion #99999)")

    def gh(root, *args, partial=False, **kw):
        if args[:2] == ("api", "graphql"):
            return json.dumps({"data": {"repository": {
                "n1257": {"__typename": "PullRequest"}, "n99999": None,
            }}, "errors": [{"type": "NOT_FOUND"}]}) if partial else None
        return json.dumps([raw])

    monkeypatch.setattr(claim, "_gh", gh)
    (pr,) = claim.open_prs(repo)
    assert pr.chain == (99999,)


def test_a_closing_reference_to_another_repository_is_not_followed(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw = _pr(1300, "a fix")
    raw["url"] = "https://github.com/o/r/pull/1300"
    raw["closingIssuesReferences"] = [
        {"number": 998, "url": "https://github.com/o/r/issues/998"},
        {"number": 5, "url": "https://github.com/elsewhere/lib/issues/5"},
    ]
    monkeypatch.setattr(claim, "_gh", _gh_answering([raw]))
    (pr,) = claim.open_prs(repo)
    assert pr.chain == (998,)


# --------------------------------------------------------------------------- #
# The issue backlog (.claude/skills/issue-review/backlog.py): /issue-review's
# table, one row an open issue, cross-referenced against the planning record
# and origin/main.  Network-free here: the cross-reference is a pure function
# of what the three gh calls and git log return.
# --------------------------------------------------------------------------- #

_backlog_spec = importlib.util.spec_from_file_location(
    "issue_backlog", ROOT / ".claude" / "skills" / "issue-review" / "backlog.py"
)
backlog = importlib.util.module_from_spec(_backlog_spec)
_backlog_spec.loader.exec_module(backlog)


def _issue(n: int, **kw) -> "backlog.Issue":
    base = dict(
        number=n, title=f"issue {n}", author="someone", created="2026-09-01",
        updated="2026-09-01", labels=(), body=f"body of {n}", comments=(),
        url=f"https://example/{n}",
    )
    base.update(kw)
    return backlog.Issue(**base)


def test_a_citation_is_the_number_with_a_boundary() -> None:
    """The same regex wp_claim reads WP files with, so #284 never matches #2840."""
    assert backlog.cited_numbers("fixes #284, see #2840 and #28") == frozenset({284, 2840, 28})
    assert backlog.cited_numbers("") == frozenset()


@pytest.mark.parametrize(
    "paths,placement",
    [
        (["docs/wp/1416-x.md", "docs/ROADMAP.md", "tests/test_docs_consistency.py"], True),
        (["gui/CLAUDE.md", ".claude/skills/pr-review/SKILL.md"], True),
        (["docs/wp/1416-x.md", "src/rietx/io/formats/xy.py"], False),
        (["docs/docs/reference/parameters.md"], False),  # for a docs issue, the fix
        ([], False),  # a merge commit lists no files and is no evidence
    ],
)
def test_a_placement_touches_only_the_planning_record(paths: list, placement: bool) -> None:
    """The three triage PRs cited every issue they filed and bumped the ROADMAP
    cap in a test file, so the session-start hook's docs-only reading missed
    them: 65 of 86 open issues read as "landed" on 2026-09-21."""
    assert backlog.is_placement(paths) is placement


def test_the_row_separates_placements_from_landings_and_names_the_untriaged() -> None:
    issues = [_issue(266, author="yue-here"), _issue(284, author="mustachefeeling"),
              _issue(374, author="yue-here"), _issue(407, author="newcomer")]
    citations = {"1416": {266}, "1338": {284, 287}}
    statuses = {"1416": "⬜", "1338": "🔄"}
    refs = [
        backlog.Reference("merged PR", "PR #326 (2026-09-15)", frozenset({266, 284}), True),
        backlog.Reference("merged PR", "PR #292 (2026-09-10)", frozenset({284})),
        backlog.Reference("commit", "2a2f0ba9 2026-09-09 skill: rows", frozenset({284})),
        backlog.Reference("open PR", "#385 (them)", frozenset({374})),
    ]
    rows = backlog.cross_reference(issues, citations, statuses, frozenset({374}), refs)
    by = {r.issue.number: r for r in rows}
    assert by[266].wps == (("1416", "⬜"),)
    assert by[266].landed == () and by[266].placed == ("PR #326 (2026-09-15)",)
    assert by[284].landed == ("PR #292 (2026-09-10)", "2a2f0ba9 2026-09-09 skill: rows")
    assert by[374].wps == () and by[374].roadmap and by[374].triaged
    assert by[374].open_prs == ("#385 (them)",)
    assert not by[407].triaged
    text = backlog.table(rows, today=backlog.date(2026, 9, 21))
    assert text.count(backlog.UNTRIAGED) == 1 and "ROADMAP" in text
    pr = backlog.wp_claim.PullRequest
    prs = (pr(385, "", "them", "", "", False, (), (374,), (), (374,), True),
           pr(386, "", "mustachefeeling", "", "", False, (), (), (), (), True))
    assert backlog.summary(rows, prs).splitlines() == [
        "4 open; 1 untriaged; 1 with a landed reference; 1 cited by an open PR",
        "untriaged: #407",
        "landed reference: #284",
        "not by mustachefeeling or yue-here: #407 newcomer, PR #385 them",
    ]


def test_the_commit_log_parser_skips_merges_and_reads_the_file_list() -> None:
    """``--name-only`` with the record format: a merge commit has two parents
    and lists no files; a fix lists its code; a placement lists the record."""
    log = (
        "\x1e19d5c7e7\x1fp1 p2\x1f2026-09-20\x1fMerge pull request #408 from x\x1f\x1f\n"
        "\x1e1f8e9071\x1fp1\x1f2026-09-01\x1fschemas: Atom inherits bounds (#204)\x1f\x1f\n"
        "src/rietx/schemas/structure.py\ntests/test_schemas.py\n\n"
        "\x1eb3e1a4c2\x1fp1\x1f2026-09-15\x1fdocs: the triage\x1fplaces #266\n\x1f\n"
        "docs/wp/1416-x.md\ndocs/ROADMAP.md\n\n"
    )
    refs = backlog.parse_commit_log(log)
    assert [(r.label[:8], r.placement, sorted(r.cited)) for r in refs] == [
        ("1f8e9071", False, [204]),
        ("b3e1a4c2", True, [266]),
    ]


def test_wp_statuses_read_the_glyph_off_the_milestone_line(tmp_path: Path) -> None:
    wp = tmp_path / "docs" / "wp"
    wp.mkdir(parents=True)
    (wp / "9001-x.md").write_text("# WP-9001\n\nMilestone: unscheduled · Status: ⬜\n", encoding="utf-8")
    (wp / "9002-y.md").write_text("# WP-9002\n\nMilestone: v1.6 · Status: 🔄 2026-09-19 — claimed\n", encoding="utf-8")
    (wp / "9003-z.md").write_text("# WP-9003\n\nno status line\n", encoding="utf-8")
    (wp / "TEMPLATE.md").write_text("Milestone: v0.X · Status: ⬜\n", encoding="utf-8")
    assert backlog.wp_statuses(tmp_path) == {"9001": "⬜", "9002": "🔄", "9003": "?"}


def test_the_issue_file_carries_body_comments_and_both_reference_kinds() -> None:
    issue = _issue(390, comments=(("them", "2026-09-18T20:31:01Z", "a reply"),))
    row = backlog.Row(issue, (("1418", "⬜"),), False, (), ("PR #391 (2026-09-18)",), ("PR #326 (2026-09-15)",))
    text = backlog.issue_file(row)
    for needle in ("# #390 — issue 390", "body of 390", "### them · 2026-09-18T20:31:01Z", "a reply",
                   "cited by: WP-1418 ⬜", "PR #391 (2026-09-18)", "PR #326 (2026-09-15)"):
        assert needle in text


def test_the_table_notes_a_listing_that_reached_gh_s_limit(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    """Both listings are read against their limit before ``only`` narrows the
    issues, since the limit is on what gh returned (WP-2312)."""
    from types import SimpleNamespace

    issues = [_issue(n) for n in range(1, backlog.ISSUE_LIMIT + 1)]
    prs = [SimpleNamespace(number=10_000 + n, author="someone", issues=())
           for n in range(backlog.wp_claim.OPEN_PR_LIMIT)]
    monkeypatch.setattr(backlog, "fetch_issues", lambda root: (issues, None))
    monkeypatch.setattr(backlog.wp_claim, "open_prs", lambda root: prs)
    monkeypatch.setattr(backlog, "merged_pr_references", lambda root: ([], None))
    monkeypatch.setattr(backlog, "commit_references", lambda root, since: [])
    monkeypatch.chdir(repo)

    assert backlog.main(["backlog.py", str(repo / "out"), "7"]) == 0
    out = capsys.readouterr().out
    assert f"limit of {backlog.ISSUE_LIMIT} open issues" in out
    assert f"limit of {backlog.wp_claim.OPEN_PR_LIMIT} open PRs" in out

    monkeypatch.setattr(backlog, "fetch_issues", lambda root: (issues[:-1], None))
    monkeypatch.setattr(backlog.wp_claim, "open_prs", lambda root: prs[:-1])
    assert backlog.main(["backlog.py", str(repo / "out")]) == 0
    assert "limit of" not in capsys.readouterr().out


def test_the_landed_column_says_how_far_back_it_can_see() -> None:
    """A merged PR's body reaches the table only through the merged listing,
    since the commit parser skips merges; a full listing whose oldest-opened PR
    is newer than the oldest open issue (gh lists by creation, not merge), or a
    shallow clone, is said (WP-2312)."""
    def merged(n: int, day: str):
        return [backlog.Reference("merged PR", f"PR #{i}", frozenset(), False, day) for i in range(n)]

    full = merged(backlog.MERGED_LIMIT, "2026-11-01")
    (note,) = backlog.reach_notes(full, "2026-09-01", shallow=False)
    assert "opened since 2026-11-01" in note
    assert backlog.reach_notes(full, "2026-11-02", shallow=False) == []  # reaches past it
    assert backlog.reach_notes(full[:-1], "2026-09-01", shallow=False) == []  # the whole list
    assert backlog.reach_notes(None, "2026-09-01", shallow=False) == []  # gh declined: main says so
    (note,) = backlog.reach_notes([], "2026-09-01", shallow=True)
    assert "shallow" in note


_TRIAGE = ROOT / ".claude" / "skills" / "pr-review"


def _triage_node(number: int, files: list, headlines: list, rollup: list) -> dict:
    return {
        "number": number, "title": f"PR {number}", "author": {"login": "someone"},
        "headRefOid": f"{number:040d}", "updatedAt": "2026-11-27T00:00:00Z",
        "changedFiles": len(files), "mergeStateStatus": "CLEAN", "isDraft": False,
        "files": {"totalCount": len(files),
                  "nodes": [{"path": p, "additions": a, "deletions": d} for p, a, d in files]},
        "latestReviews": {"nodes": [{"author": {"login": "yue-here"}, "authorAssociation": "OWNER",
                                     "state": "COMMENTED", "submittedAt": "2026-11-26T00:00:00Z",
                                     "commit": {"oid": "f" * 40}}]},
        "statusCheckRollup": {"nodes": rollup},
        "commits": {"totalCount": len(headlines),
                    "nodes": [{"commit": {"messageHeadline": h}} for h in headlines]},
    }


@pytest.mark.skipif(shutil.which("jq") is None, reason="jq is not installed")
def test_the_triage_rows_carry_what_the_rank_reads(tmp_path: Path) -> None:
    """`/pr-review` triage pages through every open PR with its own GraphQL
    query and reads only the rows `triage.jq` computes (WP-2312), so the rank's
    inputs (reviewable lines, collision degree, the WP evidence) are pinned
    here, and every field the fixture feeds the filter is one the query asks for."""
    one = _triage_node(1, [("src/a.py", 10, 2), ("tests/data/big.xy", 900, 0),
                           ("docs/wp/1234-x.md", 3, 1), ("tests/conftest.py", 1, 0)],
                       ["WP-1234: the work", "a fix", "WP-1234: more"],
                       [{"commit": {"statusCheckRollup": {"state": "SUCCESS"}}}])
    # the bench runs the GUI build's scripts and root config, the docs build's conf.py and the
    # installer's and its own session's config; gui/src/, config-named or not, is read in the diff
    two = _triage_node(2, [("src/a.py", 1, 1), ("docs/ROADMAP.md", 2, 0), ("gui/package.json", 1, 0),
                           ("gui/vite.config.ts", 1, 0), ("gui/src/App.svelte", 4, 4),
                           ("gui/src/lib/x.config.ts", 1, 0), ("gui/scripts/vendor.py", 1, 0),
                           ("docs/docs/conf.py", 1, 0), ("hatch.toml", 1, 0), ("uv.toml", 1, 0),
                           (".mcp.json", 1, 0), ("tox.ini", 1, 0)],
                       ["no prefix"], [])
    pages = [{"data": {"repository": {"pullRequests": {
        "totalCount": 3, "pageInfo": {"hasNextPage": h, "endCursor": "c"}, "nodes": [n]}}}}
        for n, h in ((one, True), (two, False))]
    raw = tmp_path / "triage.json"
    raw.write_text(json.dumps(pages), encoding="utf-8")
    out = subprocess.run(["jq", "-c", "-f", str(_TRIAGE / "triage.jq"), str(raw)],
                         capture_output=True, encoding="utf-8", check=True).stdout
    table = json.loads(out)
    assert table["open"] == 3 and len(table["rows"]) == 2  # a lost page shows
    first, second = table["rows"]
    assert first["reviewable"] == 12 + 4 + 1  # tests/data/ is not reviewed
    assert first["degree"] == second["degree"] == 1  # src/a.py is shared
    assert first["governance"] == ["WP-1234"] and second["governance"] == ["ROADMAP.md"]
    assert first["execution"] == ["tests/conftest.py"]
    assert second["execution"] == ["gui/package.json", "gui/vite.config.ts", "gui/scripts/vendor.py",
                                   "docs/docs/conf.py", "hatch.toml", "uv.toml", ".mcp.json"]
    assert first["wpCommits"] == ["WP-1234"] and second["wpCommits"] == []
    assert first["latestReviews"][0]["commit"] == "f" * 40
    assert (first["ci"], second["ci"]) == ("SUCCESS", None)
    # GitHub's `files` and `latestReviews` are nullable: one null PR must not sink the triage
    bare = {**_triage_node(3, [], [], []), "files": None, "latestReviews": None, "changedFiles": 5}
    raw.write_text(json.dumps([{"data": {"repository": {"pullRequests": {
        "totalCount": 1, "pageInfo": {"hasNextPage": False, "endCursor": None},
        "nodes": [bare]}}}}]), encoding="utf-8")
    row = json.loads(subprocess.run(["jq", "-c", "-f", str(_TRIAGE / "triage.jq"), str(raw)],
                                    capture_output=True, encoding="utf-8",
                                    check=True).stdout)["rows"][0]
    assert (row["filesListed"], row["changedFiles"], row["latestReviews"]) == (0, 5, [])
    query = (_TRIAGE / "triage.graphql").read_text(encoding="utf-8")
    nested = {"totalCount", "nodes", "path", "additions", "deletions", "login", "authorAssociation",
              "state", "submittedAt", "commit", "oid", "messageHeadline"}
    for name in {k for node in (one, two) for k in node} | nested:
        assert re.search(rf"\b{name}\b", query), name


# --------------------------------------------------------------------------- #
# The WP index's merge driver (.claude/hooks/wp_index.py, WP-1507): two
# branches filing a WP each append adjacent rows, which git's line merge
# reports as a conflict.  Driven through a real `git merge` in a tmp repo,
# because what matters is what git does with the driver, not the function.
# --------------------------------------------------------------------------- #

_index_spec = importlib.util.spec_from_file_location(
    "wp_index", ROOT / ".claude" / "hooks" / "wp_index.py"
)
wp_index = importlib.util.module_from_spec(_index_spec)
sys.modules["wp_index"] = wp_index  # a dataclass resolves annotations through it
_index_spec.loader.exec_module(wp_index)

_ROADMAP_FIXTURE = (
    "# Roadmap\n\n## Work packages\n\n### Unscheduled\n\n"
    "The WPs are in [the index](wp/README.md#unscheduled).\n"
)


def _file_wp(root: Path, num: str, status: str = "⬜", tier: str = "P2") -> None:
    (root / "docs" / "wp" / f"{num}-fixture.md").write_text(
        f"# WP-{num} — fixture {num}\n\nMilestone: unscheduled · Status: {status}\n"
        f"Depends on: —\nPriority: {tier} 2026-09-27 — a fixture\n\n## Goal\n\nx.\n\n"
        "## Handover log\n\n- **2026-09-27** — made.\n",
        encoding="utf-8",
    )
    index = root / "docs" / "wp" / "README.md"
    index.write_text(wp_index.generate(root), encoding="utf-8")


def _two_branches(root: Path, ours, theirs) -> subprocess.CompletedProcess:
    """A base with two WPs, `ours` and `theirs` applied on two branches, merged."""
    (root / "docs" / "ROADMAP.md").write_text(_ROADMAP_FIXTURE, encoding="utf-8")
    (root / ".gitattributes").write_text("docs/wp/README.md merge=wpindex\n", encoding="utf-8")
    _file_wp(root, "0001")
    _file_wp(root, "0002")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    _git(root, "checkout", "-qb", "theirs")
    theirs(root)
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "theirs")
    _git(root, "checkout", "-q", "main")
    ours(root)
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "ours")
    return subprocess.run(
        ["git", "-c", "user.email=wp@test", "-c", "user.name=wp", "-c", "commit.gpgsign=false",
         "merge", "-q", "theirs", "-m", "merge"],
        cwd=root, capture_output=True, text=True, check=False,
    )


def _set_driver(root: Path) -> None:
    command = hook.MERGE_DRIVER.replace(
        "python3 .claude/hooks/wp_index.py",
        f'"{sys.executable}" "{ROOT / ".claude" / "hooks" / "wp_index.py"}"',
    )
    _git(root, "config", "merge.wpindex.driver", command)


def test_session_start_sets_the_index_merge_driver_once(repo: Path) -> None:
    hook.ensure_merge_driver(repo)
    got = subprocess.run(["git", "config", "--get", "merge.wpindex.driver"],
                         cwd=repo, capture_output=True, text=True, check=True)
    assert got.stdout.strip() == hook.MERGE_DRIVER
    config = (repo / ".git" / "config").read_text(encoding="utf-8")
    hook.ensure_merge_driver(repo)
    assert (repo / ".git" / "config").read_text(encoding="utf-8") == config


def test_two_branches_filing_adjacent_rows_merge_clean(tmp_path: Path) -> None:
    """The control first: without the driver, git conflicts on the index."""
    def ours(root: Path) -> None:
        _file_wp(root, "0003")

    def theirs(root: Path) -> None:
        _file_wp(root, "0004", tier="P1")
        (root / "docs" / "wp" / "0001-fixture.md").write_text(
            (root / "docs" / "wp" / "0001-fixture.md").read_text(encoding="utf-8")
            .replace("Status: ⬜", "Status: 🔄 2026-09-27"),
            encoding="utf-8",
        )
        (root / "docs" / "wp" / "README.md").write_text(wp_index.generate(root), encoding="utf-8")

    control = tmp_path / "control"
    control.mkdir()
    _git(control, "init", "-q", "-b", "main")
    (control / "docs" / "wp").mkdir(parents=True)
    assert _two_branches(control, ours, theirs).returncode != 0
    assert "<<<<<<<" in (control / "docs" / "wp" / "README.md").read_text(encoding="utf-8")

    root = tmp_path / "driven"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    (root / "docs" / "wp").mkdir(parents=True)
    _set_driver(root)
    merged = _two_branches(root, ours, theirs)
    assert merged.returncode == 0, merged.stdout + merged.stderr
    index = (root / "docs" / "wp" / "README.md").read_text(encoding="utf-8")
    assert "<<<<<<<" not in index
    assert index == wp_index.generate(root)
    assert all(f"[{n}](" in index for n in ("0001", "0002", "0003", "0004"))


def test_a_row_both_branches_changed_gets_gits_markers(tmp_path: Path) -> None:
    """The driver declines, and the `|| git merge-file` half writes markers."""
    def rated(tier: str):
        def edit(root: Path) -> None:
            _file_wp(root, "0002", tier=tier)
        return edit

    root = tmp_path / "driven"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    (root / "docs" / "wp").mkdir(parents=True)
    _set_driver(root)
    merged = _two_branches(root, rated("P1"), rated("P3"))
    assert merged.returncode != 0
    assert "<<<<<<<" in (root / "docs" / "wp" / "README.md").read_text(encoding="utf-8")


def test_a_crlf_index_is_stale_and_rerunning_writes_lf(tmp_path: Path) -> None:
    """`.gitattributes` is `* -text`, so the index's bytes are what ships.
    `write_text` left to the platform writes CRLF on Windows, and `read_text`
    folds CRLF back, so a CRLF index used to pass `--check` and survive a
    rerun.  Run as a script in a tmp tree, where its ROOT is that tree."""
    script = tmp_path / ".claude" / "hooks" / "wp_index.py"
    script.parent.mkdir(parents=True)
    script.write_bytes((ROOT / ".claude" / "hooks" / "wp_index.py").read_bytes())
    (tmp_path / "docs" / "wp").mkdir(parents=True)
    (tmp_path / "docs" / "ROADMAP.md").write_bytes(_ROADMAP_FIXTURE.encode("utf-8"))
    _file_wp(tmp_path, "0001")
    index = tmp_path / "docs" / "wp" / "README.md"
    lf = wp_index.generate(tmp_path).encode("utf-8")
    assert b"\r" not in lf
    index.write_bytes(lf.replace(b"\n", b"\r\n"))

    def run(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(script), *args],
                              capture_output=True, text=True, check=False)

    check = run("--check")
    assert check.returncode == 1, "a CRLF index passed --check"
    assert "is stale: run" in check.stderr
    assert run().returncode == 0
    assert index.read_bytes() == lf
    assert run("--check").returncode == 0


def test_a_depends_link_the_other_branch_renumbered_is_declined() -> None:
    """One branch renumbers a WP, the other files a row depending on it.  The
    row merges in unchanged, linking a file the merged tree lacks, so the
    driver declines rather than write a row regenerating would not."""
    groups = wp_index.roadmap_groups(_ROADMAP_FIXTURE)

    def text(*specs: tuple[str, str]) -> str:
        hs = [wp_index.Header(n, f"{n}-x.md", f"t {n}", "unscheduled", None, "⬜", None,
                              "P2", dep) for n, dep in specs]
        return wp_index.render(groups, wp_index.rows_from_headers(hs, groups))

    base = text(("0001", "—"))
    ours = text(("0001", "—"), ("0002", "0001"))
    theirs = text(("0009", "—"))
    with pytest.raises(wp_index.Conflict, match="0002"):
        wp_index.merge(base, ours, theirs)


def test_a_week_old_release_tag_with_merges_since_owes_a_release(repo: Path) -> None:
    """The weekly cut (WP-1540): silent inside the week, and with nothing merged."""
    (repo / "README").write_text("x\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "init", date="2026-09-01")
    _git(repo, "tag", "v1.0.0")
    tagged = datetime.date(2026, 9, 1)
    assert hook.release_flag(repo, today=tagged + datetime.timedelta(days=30)) is None

    _git(repo, "checkout", "-q", "-b", "feature")
    (repo / "x.py").write_text("y\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "work", date="2026-09-02")
    _git(repo, "checkout", "-q", "main")
    _git(repo, "merge", "-q", "--no-ff", "-m", "merge", "feature", date="2026-09-02")

    assert hook.release_flag(repo, today=tagged + datetime.timedelta(days=6)) is None
    flag = hook.release_flag(repo, today=tagged + datetime.timedelta(days=7))
    assert flag is not None and "v1.0.0 is 7 days old, 1 merges since" in flag


# --------------------------------------------------------------------------- #
# The PR-subscribe nudge (.claude/hooks/pr_subscribe.py, WP-1988): a PR this
# session puts up for review is one it watches.
# --------------------------------------------------------------------------- #

_sub_spec = importlib.util.spec_from_file_location(
    "pr_subscribe_hook", ROOT / ".claude" / "hooks" / "pr_subscribe.py"
)
pr_subscribe = importlib.util.module_from_spec(_sub_spec)
_sub_spec.loader.exec_module(pr_subscribe)

_PR_URL = "https://github.com/yue-here/rietx/pull/1013\n"
_READY = '✓ Pull request yue-here/rietx#1013 is marked as "ready for review"\n'


def _ran(command: str, stdout: str = "", stderr: str = "") -> dict:
    return {"tool_name": "Bash", "tool_input": {"command": command},
            "tool_response": {"stdout": stdout, "stderr": stderr}}


@pytest.mark.parametrize(
    "command, stdout, stderr",
    [
        ('gh pr create --title "WP-9001: x" --body y', _PR_URL, ""),
        ("gh pr ready", "", _READY),
        ("git push origin HEAD && gh pr ready 1013", "", _READY),
        ("gh -R yue-here/rietx pr ready 1013", "", _READY),
        # a newline separates commands as `;` does
        ("git push origin HEAD\ngh pr ready 1013", "", _READY),
        ("if true; then gh pr ready; fi", "", _READY),
        ("(gh pr ready)", "", _READY),
        # a heredoc body is data: an apostrophe or a "--draft" in it is not shell
        ("gh pr create --title x --body-file - <<'EOF'\ndon't\nEOF", _PR_URL, ""),
        ("gh pr create --title x --body-file - <<'EOF'\nnot --draft\nEOF", _PR_URL, ""),
        # a ref after a newline in the output keeps its owner
        ("gh pr ready", "", "note\n" + _READY.removeprefix("✓ Pull request ")),
    ],
)
def test_a_pr_put_up_for_review_is_named(command: str, stdout: str, stderr: str) -> None:
    assert pr_subscribe.target(_ran(command, stdout, stderr)) == ("yue-here", "rietx", 1013)


@pytest.mark.parametrize(
    "command, stdout",
    [
        # /wp-start step 4b's claim: still in flight, so not watched yet
        ('gh pr create --draft --title "WP-9001: x" --body y', _PR_URL),
        ("gh pr create -d --title x", _PR_URL),
        ("gh pr ready --undo", _READY),
        # names a PR without making one reviewable
        ("gh pr view --json url", _PR_URL),
        ("echo gh pr ready", _READY),
        # a create that failed prints no PR, and a nudge about none is noise
        ("gh pr create --title x", ""),
    ],
)
def test_a_draft_a_read_or_a_failure_is_silent(command: str, stdout: str) -> None:
    assert pr_subscribe.target(_ran(command, stdout)) is None


def test_the_mcp_calls_read_the_draft_flag() -> None:
    created = {"tool_name": "mcp__github__create_pull_request",
               "tool_input": {"owner": "o", "repo": "r", "title": "t", "head": "h"},
               "tool_response": [{"type": "text", "text": '{"number": 7, "state": "open"}'}]}
    assert pr_subscribe.target(created) == ("o", "r", 7)
    # the PR object carries `body` ahead of `html_url`: a cited PR must not win
    cited = json.dumps({"number": 7, "body": "see https://github.com/o/r/pull/3",
                        "html_url": "https://github.com/o/r/pull/7"})
    assert pr_subscribe.target(
        {**created, "tool_response": [{"type": "text", "text": cited}]}
    ) == ("o", "r", 7)
    created["tool_input"]["draft"] = True
    assert pr_subscribe.target(created) is None

    readied = {"tool_name": "mcp__github__update_pull_request",
               "tool_input": {"owner": "o", "repo": "r", "pullNumber": 7, "draft": False}}
    assert pr_subscribe.target(readied) == ("o", "r", 7)
    readied["tool_input"].pop("draft")  # a title edit, not a ready
    assert pr_subscribe.target(readied) is None


def test_the_nudge_reaches_the_model_and_fails_open_visibly() -> None:
    """``additionalContext`` on exit 0 is what the model reads; exit 1 is what the user does."""
    hook_path = ROOT / ".claude" / "hooks" / "pr_subscribe.py"
    proc = subprocess.run(
        [sys.executable, str(hook_path)],
        input=json.dumps(_ran("gh pr ready", "", _READY)), text=True, capture_output=True,
    )
    assert proc.returncode == 0
    out = json.loads(proc.stdout)["hookSpecificOutput"]
    assert out["hookEventName"] == "PostToolUse"
    assert "subscribe_pr_activity" in out["additionalContext"]
    assert "pullNumber=1013" in out["additionalContext"]
    assert ".claude/skills/steward/SKILL.md" in out["additionalContext"]
    assert (ROOT / ".claude" / "skills" / "steward" / "SKILL.md").is_file()

    quiet = subprocess.run(
        [sys.executable, str(hook_path)],
        input=json.dumps(_ran("gh pr view")), text=True, capture_output=True,
    )
    assert (quiet.returncode, quiet.stdout) == (0, "")

    broken = subprocess.run(
        [sys.executable, str(hook_path)], input="not json", text=True, capture_output=True,
    )
    assert broken.returncode == 1 and "failed open" in broken.stderr


def test_the_nudge_is_registered_for_every_call_it_reads() -> None:
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    matchers = [
        group["matcher"] for group in settings["hooks"]["PostToolUse"]
        if any("pr_subscribe.py" in h["command"] for h in group["hooks"])
    ]
    assert len(matchers) == 1
    assert set(matchers[0].split("|")) >= {
        "Bash", "mcp__github__create_pull_request", "mcp__github__update_pull_request"
    }


# ---------------------------------------------------------------------------
# The folder-rulebook pointer (.claude/hooks/folder_rulebook.py): the app loads
# a folder's CLAUDE.md only for a file in the checkout the session works in,
# so an agent working in another checkout is told which rulebook to read.

_book_spec = importlib.util.spec_from_file_location(
    "folder_rulebook_hook", ROOT / ".claude" / "hooks" / "folder_rulebook.py"
)
folder_rulebook = importlib.util.module_from_spec(_book_spec)
_book_spec.loader.exec_module(folder_rulebook)


@pytest.fixture
def two_checkouts(tmp_path: Path) -> tuple[Path, Path]:
    """A main checkout and a worktree nested inside it, each with the same rulebooks."""
    home = (tmp_path / "home").resolve()
    other = home / ".claude" / "worktrees" / "runner"
    for root, marker in ((home, "dir"), (other, "file")):
        (root / "tests" / "data").mkdir(parents=True)
        (root / "src" / "pkg" / "io" / "formats").mkdir(parents=True)
        if marker == "dir":
            (root / ".git").mkdir()
        else:  # a worktree's .git is a file
            (root / ".git").write_text("gitdir: elsewhere\n", encoding="utf-8")
        for book in ("CLAUDE.md", "tests/CLAUDE.md", "src/pkg/CLAUDE.md", "src/pkg/io/CLAUDE.md"):
            (root / book).write_text("rules\n", encoding="utf-8")
        (root / "tests" / "data" / "x.py").write_text("", encoding="utf-8")
        (root / "src" / "pkg" / "io" / "formats" / "y.py").write_text("", encoding="utf-8")
        (root / "pyproject.toml").write_text("", encoding="utf-8")
    return home, other


def _filed_under(session_dir: Path, session: str = "s1", agent: str | None = None) -> str:
    """Where the app files a transcript: under a folder named after the session's directory."""
    folder = Path("/somewhere/.claude/projects") / re.sub(r"[^A-Za-z0-9]", "-", str(session_dir))
    if agent is None:
        return str(folder / f"{session}.jsonl")
    return str(folder / session / "subagents" / f"agent-{agent}.jsonl")


def _touch(
    path: Path, session_dir: Path | None, tool: str = "Read", agent: str | None = "a1",
    session: str = "s1", helper_transcript: bool = False,
) -> dict:
    """A file tool's payload, from an agent of a session working in ``session_dir``."""
    payload = {"tool_name": tool, "tool_input": {"file_path": str(path)}, "session_id": session}
    if agent is not None:
        payload["agent_id"] = agent
    if session_dir is not None:
        payload["transcript_path"] = _filed_under(
            session_dir, session, agent if helper_transcript else None
        )
    return payload


def test_the_pointer_names_the_rulebook_of_a_file_in_another_checkout(
    two_checkouts: tuple[Path, Path], tmp_path: Path
) -> None:
    home, other = two_checkouts
    state = tmp_path / "state"
    text = folder_rulebook.pointer(_touch(other / "tests" / "data" / "x.py", home), state)
    assert text is not None and str(other / "tests" / "CLAUDE.md") in text
    # The session's own copy is the app's to load, and is never the one named.
    assert str(home / "tests" / "CLAUDE.md") not in text
    assert "Read tool" in text and "already in your context" in text
    # It says where the file is, which is true in every case, and never that the app
    # failed to load the rulebook, which is false for a session that moved trees.
    assert "did not load" not in text


def test_the_pointer_is_silent_where_the_app_loads_the_rulebook(
    two_checkouts: tuple[Path, Path], tmp_path: Path
) -> None:
    home, other = two_checkouts
    state = tmp_path / "state"
    assert folder_rulebook.pointer(_touch(home / "tests" / "data" / "x.py", home), state) is None
    # A session working in the worktree is served there, and not in the main checkout.
    assert folder_rulebook.pointer(_touch(other / "tests" / "data" / "x.py", other), state) is None
    assert folder_rulebook.pointer(_touch(home / "tests" / "data" / "x.py", other), state)
    # A helper's own transcript path sits two folders deeper and names the same session folder.
    deep = _touch(other / "tests" / "data" / "x.py", other, agent="a9", helper_transcript=True)
    assert folder_rulebook.pointer(deep, state) is None


def _hook_argv(event: str) -> list[str]:
    """A worktree hook's command as the argument list a host spawns, the project
    directory substituted the way both hosts substitute it in the exec form."""
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    (hook,) = [h for group in settings["hooks"][event] for h in group["hooks"]]
    words = [hook["command"], *hook["args"]] if "args" in hook else hook["command"].split()
    return [w.replace("${CLAUDE_PROJECT_DIR}", str(ROOT)) for w in words]


def test_the_hooks_the_desktop_app_runs_itself_name_no_shell_variable() -> None:
    """On Windows the desktop app runs a worktree hook through ``cmd.exe``, from the main
    checkout's root, so ``"$CLAUDE_PROJECT_DIR"`` reached python as literal text and no
    session could start (WP-2385, the app's log of 2026-12-18).  A placeholder is allowed
    only in the exec form's ``args``, which both hosts substitute themselves (the hooks
    reference; the app's code, 2026-12-20)."""
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    for event in ("WorktreeCreate", "WorktreeRemove"):
        for group in settings["hooks"][event]:
            for hook in group["hooks"]:
                assert "$" not in hook["command"] and "%" not in hook["command"], (event, hook)
                for arg in hook.get("args", []):
                    assert "%" not in arg and "$" not in arg.replace("${CLAUDE_PROJECT_DIR}", ""), (event, arg)
        script = _hook_argv(event)[-1]
        assert (ROOT / script).is_file(), (event, script)


_remove_spec = importlib.util.spec_from_file_location(
    "worktree_remove_hook", ROOT / ".claude" / "hooks" / "worktree_remove.py"
)
worktree_remove = importlib.util.module_from_spec(_remove_spec)
_remove_spec.loader.exec_module(worktree_remove)


def _remove_hook(repo: Path, path: Path) -> subprocess.CompletedProcess:
    """Run the WorktreeRemove hook as the desktop app does: from the main checkout's root,
    with that root as the payload's ``cwd`` and the tree as its ``worktree_path``.  The hook
    once read the tree from ``cwd``, so in the app it aimed at the main checkout, which git
    refuses to remove, and every archived session left its tree (WP-2385, 2026-12-20)."""
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
    return subprocess.run(
        [sys.executable, str(ROOT / ".claude" / "hooks" / "worktree_remove.py")],
        cwd=repo, input=json.dumps({"worktree_path": str(path), "cwd": str(repo)}),
        capture_output=True, text=True, encoding="utf-8", env=env, timeout=60,
    )


def test_the_remove_hook_takes_the_tree_and_keeps_the_branch(repo_with_worktree: tuple[Path, Path]) -> None:
    repo, wt = repo_with_worktree
    done = _remove_hook(repo, wt)
    assert (done.returncode, done.stderr) == (0, "")
    assert not wt.exists()
    assert subprocess.run(["git", "-C", str(repo), "rev-parse", "--verify", "-q", "refs/heads/wp9001"],
                          capture_output=True).returncode == 0


def test_the_remove_hook_leaves_a_folder_git_never_listed(repo: Path) -> None:
    """The retry deletes a directory itself, so a payload path that is not a worktree
    must never reach it (WP-2385)."""
    stray = repo / ".claude" / "worktrees" / "not-a-tree"
    stray.mkdir(parents=True)
    (stray / "keep.txt").write_text("x\n", encoding="utf-8")
    done = _remove_hook(repo, stray)
    assert done.returncode == 0 and "left alone" in done.stderr
    assert (stray / "keep.txt").is_file()


@pytest.mark.skipif(sys.platform != "win32", reason="only Windows refuses to delete a directory a process sits in")
def test_the_remove_hook_outlasts_a_process_sitting_in_the_tree(repo_with_worktree: tuple[Path, Path]) -> None:
    """The desktop app removes the tree while the session's shell is still in it.  git then
    deletes its record and fails on the directory, and the tree stayed (WP-2385, 2026-12-19)."""
    repo, wt = repo_with_worktree
    holder = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(1.5)"], cwd=wt)
    try:
        time.sleep(0.3)
        done = _remove_hook(repo, wt)
    finally:
        holder.wait()
    assert (done.returncode, done.stderr) == (0, "")
    assert not wt.exists()


@pytest.mark.parametrize("project_dir", ["main", "tree"])
def test_the_remove_hook_as_configured_runs_from_a_folder_inside_the_tree(
    repo_with_worktree: tuple[Path, Path], project_dir: str
) -> None:
    """The CLI runs the hook in the session's directory, which is the tree, or a folder in
    it once the PowerShell tool has moved there (measured 2026-12-20, Claude Code 2.1.353).
    A script named relative to that directory was not found, and the tree stayed.  On
    Windows a hook sitting in the tree cannot delete it either.  ``claude -w`` makes the
    project directory the tree itself."""
    repo, wt = repo_with_worktree
    inside = wt / "sub"
    inside.mkdir()
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(repo if project_dir == "main" else wt)}
    done = subprocess.run(
        [sys.executable, *_hook_argv("WorktreeRemove")[1:]],
        cwd=inside, input=json.dumps({"worktree_path": str(wt), "cwd": str(inside)}),
        capture_output=True, text=True, encoding="utf-8", env=env, timeout=60,
    )
    assert (done.returncode, done.stderr) == (0, "")
    assert _goes(wt)


def _goes(path: Path) -> bool:
    """Whether ``path`` is gone within the remove hook's retry, which a hook started inside
    the tree hands to a detached copy of itself.  The bound is a runaway guard."""
    guard = time.monotonic() + worktree_remove.RETRY_SECONDS + 10
    while path.exists() and time.monotonic() < guard:
        time.sleep(0.1)
    return not path.exists()


def test_the_remove_hook_does_not_wait_on_its_own_parent_sitting_in_the_tree(
    repo_with_worktree: tuple[Path, Path]
) -> None:
    """A parent process the hook was started from in the tree, such as the Git Bash of the
    shell form, holds the tree on Windows until the hook exits.  The hook waited its whole
    20 s for it (CLI 2.1.353, 2026-12-20); git's record goes at the first attempt.  The
    folder goes once the parent has exited: CPython's venv launcher is such a parent too,
    and the 2026-12-20 nightly kept the folder (WP-2385)."""
    repo, wt = repo_with_worktree
    parent = "import subprocess, sys; sys.exit(subprocess.run(sys.argv[1:]).returncode)"
    start = time.monotonic()
    done = subprocess.run(
        [sys.executable, "-c", parent, sys.executable, *_hook_argv("WorktreeRemove")[1:]],
        cwd=wt, input=json.dumps({"worktree_path": str(wt), "cwd": str(wt)}),
        capture_output=True, text=True, encoding="utf-8",
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(repo)}, timeout=60,
    )
    assert done.returncode == 0
    assert time.monotonic() - start < 10
    listed = subprocess.run(["git", "-C", str(repo), "worktree", "list", "--porcelain"],
                            capture_output=True, text=True, encoding="utf-8").stdout
    assert wt.name not in listed
    assert _goes(wt)


def test_the_remove_hook_finishes_once_git_has_deleted_its_own_script(
    repo_with_worktree: tuple[Path, Path]
) -> None:
    """Under ``claude -w`` the project directory is the tree, so the hook that runs is the
    tree's own copy, and git deletes it at the first attempt.  The copy left to finish the
    job must not need that file (WP-2385 review, 2026-12-21)."""
    repo, wt = repo_with_worktree
    script = wt / ".claude" / "hooks" / "worktree_remove.py"
    script.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / ".claude" / "hooks" / "worktree_remove.py", script)
    parent = "import subprocess, sys; sys.exit(subprocess.run(sys.argv[1:]).returncode)"
    done = subprocess.run(
        [sys.executable, "-c", parent, sys.executable, str(script)],
        cwd=wt, input=json.dumps({"worktree_path": str(wt), "cwd": str(wt)}),
        capture_output=True, text=True, encoding="utf-8",
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(wt)}, timeout=60,
    )
    assert (done.returncode, done.stderr) == (0, "")
    assert _goes(wt)


def test_the_start_checkout_is_never_read_off_the_project_directory(
    two_checkouts: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The 2026-12-16 live test: in the app ``CLAUDE_PROJECT_DIR`` is the main checkout
    whatever worktree a session works in.  The first version read it, gave a worktree
    session a pointer for its own tree and said nothing about a file in the main checkout."""
    home, other = two_checkouts
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(home))
    state = tmp_path / "state"
    assert folder_rulebook.pointer(_touch(other / "tests" / "data" / "x.py", other, agent=None), state) is None
    assert folder_rulebook.pointer(_touch(home / "tests" / "data" / "x.py", other, agent=None), state)
    # A runner: a helper of that session, working in a third tree of its own.
    runner = home / ".claude" / "worktrees" / "agent-1"
    (runner / "tests").mkdir(parents=True)
    (runner / ".git").write_text("gitdir: elsewhere\n", encoding="utf-8")
    (runner / "tests" / "CLAUDE.md").write_text("rules\n", encoding="utf-8")
    payload = {**_touch(runner / "tests" / "z.py", other, agent="r1"), "cwd": str(runner)}
    assert str(runner / "tests" / "CLAUDE.md") in folder_rulebook.pointer(payload, state)


def test_without_a_transcript_the_main_thread_is_judged_by_its_cwd(
    two_checkouts: tuple[Path, Path], tmp_path: Path
) -> None:
    home, other = two_checkouts
    state = tmp_path / "state"
    target = other / "tests" / "data" / "x.py"
    main_thread = {**_touch(target, None, agent=None), "cwd": str(other / "tests")}
    assert folder_rulebook.pointer(main_thread, state) is None
    # So is one whose transcript path names no session folder.
    odd = {**main_thread, "transcript_path": "/nowhere/log.jsonl"}
    assert folder_rulebook.pointer(odd, state) is None
    # A transcript folder is the whole answer: a session filed under one checkout whose
    # cwd is another (a `cd`, or a move between trees) is given the pointer there.
    moved = {**_touch(target, home, agent=None), "cwd": str(other)}
    assert folder_rulebook.pointer(moved, state)
    # A helper's cwd says nothing about its parent's, and no signal at all is no claim:
    # the pointer is given, since a spare one costs a line and a missing one the rulebook.
    helper = {**_touch(target, None, agent="h1"), "cwd": str(other)}
    assert folder_rulebook.pointer(helper, state)
    assert folder_rulebook.pointer(_touch(target, None, agent=None), tmp_path / "state-b")


def test_the_pointer_compares_checkouts_through_a_symlink(
    two_checkouts: tuple[Path, Path], tmp_path: Path
) -> None:
    """macOS spells its temp directory two ways; a session directory or a file given
    by the other spelling is still the same checkout."""
    home, _ = two_checkouts
    alias = tmp_path / "alias"
    try:
        alias.symlink_to(home, target_is_directory=True)
    except OSError:
        pytest.skip("this platform refuses the symlink")
    state = tmp_path / "state"
    assert folder_rulebook.pointer(_touch(alias / "tests" / "data" / "x.py", alias), state) is None
    assert folder_rulebook.pointer(_touch(alias / "tests" / "data" / "x.py", home), state) is None
    by_cwd = {**_touch(home / "tests" / "data" / "x.py", None, agent=None), "cwd": str(alias)}
    assert folder_rulebook.pointer(by_cwd, state) is None


def test_the_pointer_names_every_folder_rulebook_and_never_the_root_one(
    two_checkouts: tuple[Path, Path], tmp_path: Path
) -> None:
    home, other = two_checkouts
    deep = other / "src" / "pkg" / "io" / "formats" / "y.py"
    assert folder_rulebook.rulebooks(deep) == [
        other / "src" / "pkg" / "io" / "CLAUDE.md", other / "src" / "pkg" / "CLAUDE.md"
    ]
    text = folder_rulebook.pointer(_touch(deep, home), tmp_path / "state")
    assert text.count("holds the rules") == 2 and f"`{other / 'CLAUDE.md'}`" not in text
    # A file at the root has only the root rulebook above it; a file in no checkout has none.
    assert folder_rulebook.pointer(_touch(other / "pyproject.toml", home), tmp_path / "state") is None
    loose = tmp_path / "loose" / "tests"
    loose.mkdir(parents=True)
    (loose / "CLAUDE.md").write_text("rules\n", encoding="utf-8")
    assert folder_rulebook.rulebooks(loose / "x.py") == []


def test_the_pointer_is_given_once_per_agent_and_rulebook(
    two_checkouts: tuple[Path, Path], tmp_path: Path
) -> None:
    home, other = two_checkouts
    state = tmp_path / "state"
    one = other / "tests" / "data" / "x.py"
    assert folder_rulebook.pointer(_touch(one, home), state)
    assert folder_rulebook.pointer(_touch(one, home, tool="Edit"), state) is None
    assert folder_rulebook.pointer(_touch(other / "tests" / "CLAUDE.md", home), state) is None
    # Another agent of the same session, the session itself, and another session each get their own.
    assert folder_rulebook.pointer(_touch(one, home, agent="a2"), state)
    assert folder_rulebook.pointer(_touch(one, home, agent=None), state)
    assert folder_rulebook.pointer(_touch(one, home, session="s2"), state)
    # A second rulebook above a later file is still new to the first agent.
    deep = other / "src" / "pkg" / "io" / "formats" / "y.py"
    assert folder_rulebook.pointer(_touch(deep, home), state).count("holds the rules") == 2


def test_reading_the_rulebook_itself_is_the_pointer_followed(
    two_checkouts: tuple[Path, Path], tmp_path: Path
) -> None:
    home, other = two_checkouts
    state = tmp_path / "state"
    assert folder_rulebook.pointer(_touch(other / "tests" / "CLAUDE.md", home), state) is None
    assert folder_rulebook.pointer(_touch(other / "tests" / "data" / "x.py", home), state) is None


def test_the_pointer_ignores_other_tools_and_survives_a_missing_signal(
    two_checkouts: tuple[Path, Path], tmp_path: Path
) -> None:
    home, other = two_checkouts
    target = other / "tests" / "data" / "x.py"
    bash = {"tool_name": "Bash", "tool_input": {"command": f"cat {target}"}, "session_id": "s1"}
    assert folder_rulebook.pointer(bash, tmp_path / "state") is None
    assert folder_rulebook.pointer({"tool_name": "Read", "tool_input": {}}, tmp_path / "s") is None
    # A store that cannot be written repeats the pointer and never loses it.
    blocked = tmp_path / "blocked"
    blocked.write_text("a file where the store's folder should be\n", encoding="utf-8")
    assert folder_rulebook.pointer(_touch(target, home), blocked)
    assert folder_rulebook.pointer(_touch(target, home), blocked)
    # A relative path is read against the payload's cwd.
    relative = {**_touch(Path("tests/data/x.py"), home), "cwd": str(other)}
    assert str(other / "tests" / "CLAUDE.md") in folder_rulebook.pointer(relative, tmp_path / "state-b")
    # A transcript path of an unknown shape is no claim.
    odd = {**_touch(target, None), "transcript_path": "/nowhere/log.jsonl"}
    assert folder_rulebook.pointer(odd, tmp_path / "state-c")


def test_the_pointer_reaches_the_model_and_fails_open_visibly(
    two_checkouts: tuple[Path, Path], tmp_path: Path
) -> None:
    home, other = two_checkouts
    hook_path = ROOT / ".claude" / "hooks" / "folder_rulebook.py"
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(other), "TMPDIR": str(tmp_path)}
    payload = json.dumps(
        _touch(other / "src" / "pkg" / "io" / "formats" / "y.py", home, session="subprocess")
    )
    proc = subprocess.run(
        [sys.executable, str(hook_path)], input=payload, text=True, capture_output=True, env=env,
    )
    assert proc.returncode == 0
    out = json.loads(proc.stdout)["hookSpecificOutput"]
    assert out["hookEventName"] == "PostToolUse"
    assert str(other / "src" / "pkg" / "io" / "CLAUDE.md") in out["additionalContext"]
    # The hooks reference cuts hook text at 10 000 characters; a pointer stays far under it.
    assert len(out["additionalContext"]) < 2_000

    again = subprocess.run(
        [sys.executable, str(hook_path)], input=payload, text=True, capture_output=True, env=env,
    )
    assert (again.returncode, again.stdout) == (0, "")

    broken = subprocess.run(
        [sys.executable, str(hook_path)], input="not json", text=True, capture_output=True, env=env,
    )
    assert broken.returncode == 1 and "failed open" in broken.stderr


def test_every_tracked_folder_rulebook_is_one_the_pointer_finds() -> None:
    """The four real rulebooks (and any added later) are reachable from a file beside them."""
    tracked = subprocess.run(
        ["git", "ls-files", "*CLAUDE.md"], cwd=ROOT, text=True, capture_output=True, check=True,
    ).stdout.split()
    nested = [ROOT / name for name in tracked if "/" in name]
    assert len(nested) >= 4
    for book in nested:
        assert book in folder_rulebook.rulebooks(book.parent / "any_file.py")
    assert folder_rulebook.rulebooks(ROOT / "pyproject.toml") == []


def test_the_pointer_is_registered_for_file_tools_and_tolerates_an_older_tree(
    tmp_path: Path,
) -> None:
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    groups = [
        group for group in settings["hooks"]["PostToolUse"]
        if any("folder_rulebook.py" in h["command"] for h in group["hooks"])
    ]
    assert len(groups) == 1
    assert set(groups[0]["matcher"].split("|")) == set(folder_rulebook.FILE_TOOLS)
    (command,) = [h["command"] for h in groups[0]["hooks"]]
    # The command runs from the project directory, and a checkout that predates this
    # file must be silence, never an error after every file read.
    older = subprocess.run(
        ["sh", "-c", command], input="{}", text=True, capture_output=True,
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(tmp_path)},
    )
    assert (older.returncode, older.stdout, older.stderr) == (0, "", "")
    here = subprocess.run(
        ["sh", "-c", command], input="{}", text=True, capture_output=True,
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(ROOT)},
    )
    assert (here.returncode, here.stdout) == (0, "")


# --- main's slow suite, after merging (WP-2413) ---------------------------


def _slow_gh(*conclusions):
    """A ``_gh`` whose newest-first nightly runs end the slow job this way."""
    def fake(root, *a, **k):
        if a[:2] == ("run", "list"):
            return json.dumps([
                {"databaseId": i, "headSha": f"{i}" * 40, "createdAt": f"day {i}", "url": f"run/{i}"}
                for i in range(len(conclusions))
            ])
        return json.dumps({"jobs": [
            {"name": "fast suite (Windows)", "conclusion": "failure"},
            {"name": f"{claim.SLOW_JOB} (Linux)", "conclusion": conclusions[int(a[2])]},
        ]})
    return fake


@pytest.mark.parametrize("conclusions, said", [
    (("success", "failure"), "green at 000000000"),
    (("failure", "success"), "RED at 000000000"),
    (("", "cancelled", "failure"), "RED at 222222222"),  # going, cancelled: no verdict
    (("", "skipped"), "no verdict"),
])
def test_the_slow_suite_line_reads_the_newest_verdict(
    repo: Path, monkeypatch: pytest.MonkeyPatch, conclusions, said
) -> None:
    monkeypatch.setattr(claim, "_gh", _slow_gh(*conclusions))
    assert said in claim.describe_slow(claim.slow_suite(repo))


def test_a_slow_run_cut_off_at_its_time_limit_is_said_beside_an_older_green(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GitHub calls a job past ``timeout-minutes`` cancelled (the 2026-10-30 and
    10-31 nightlies), so a hung test would otherwise read as the last green."""
    monkeypatch.setattr(claim, "_gh", _slow_gh("", "cancelled", "success"))
    said = claim.describe_slow(claim.slow_suite(repo))
    assert "green at 222222222" in said and "1 newer run(s) cancelled" in said and "run/1" in said
    monkeypatch.setattr(claim, "_gh", _slow_gh("", "success", "cancelled"))
    assert "cancelled" not in claim.describe_slow(claim.slow_suite(repo))


@pytest.mark.parametrize("answer", [None, "not json{", '[{"number": 1}]'])
def test_an_unreadable_slow_suite_is_never_called_green(
    repo: Path, monkeypatch: pytest.MonkeyPatch, answer
) -> None:
    monkeypatch.setattr(claim, "_gh", lambda root, *a, **k: answer)
    assert "could not say" in claim.describe_slow(claim.slow_suite(repo))


def test_the_slow_suite_job_and_scopes_are_the_workflow_s() -> None:
    """A renamed job reads as "no verdict", and a scope the nightly does not
    declare makes ``gh workflow run`` fail on every merge."""
    flows = ROOT / ".github" / "workflows"
    nightly = (flows / "nightly.yml").read_text(encoding="utf-8")
    assert f"\n    name: {claim.SLOW_JOB}" in nightly
    options = re.search(r"options: \[(.*)\]", nightly)[1].split(", ")
    handover = (ROOT / ".claude/skills/wp-handover/SKILL.md").read_text(encoding="utf-8")
    due = (flows / "slow-due.yml").read_text(encoding="utf-8")
    used = re.findall(r"-f scope=(\w+)", due + handover)
    assert set(used) == {"slow", "branch"} and set(used) < set(options)
    # a run of the browser tests alone is titled by `run-name`, and it must not
    # count as the slow suite's run of the last six hours
    assert "format(' ({0})', inputs.scope)" in nightly and "browser" in options
    assert '.displayTitle != "nightly (browser)"' in due


def test_no_job_is_skipped_on_the_draft_state_an_event_carries() -> None:
    """GitHub counts a skipped required check as passed, and an event made just
    before ``gh pr ready`` still says draft (WP-2413).  So a job checks it
    against the API, and a draft never reports the required ``ci-ok``."""
    flows = ROOT / ".github" / "workflows"
    for flow in sorted(flows.glob("*.yml")):
        lines = [line.strip() for line in flow.read_text(encoding="utf-8").splitlines()]
        reads = [line for line in lines if "event.pull_request.draft" in line]
        assert all(line.startswith(("#", "EVENT_DRAFT: ")) for line in reads), (flow.name, reads)
    gate = (flows / "ci.yml").read_text(encoding="utf-8").split("\n  ci-ok:\n")[1]
    assert "name: ${{ needs.changes.outputs.scope == 'draft' && " in gate
    assert "|| 'ci-ok' }}" in gate and "\n    if: always()\n" in gate
