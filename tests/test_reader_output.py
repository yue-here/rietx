"""The printout budget held against the base (WP-2238 part 6): planted breaks.

`python -m tests.reader_output --cap` runs the standard fit twice in CI's lint
job.  This file plants each case the budget exists for, with both printouts
and the base's copy of the module served in place of the fits.
"""

from __future__ import annotations

import pytest

from tests import reader_output as ro

DIAGNOSTIC = "warning[CODE]: a finding\n  at: a.path\n  help: an action"


def _printout(lines: int, diagnostics: int) -> str:
    """A printout of ``lines`` lines, ``diagnostics`` of them heading a diagnostic."""
    body = [f"  line {i}" for i in range(lines - 3 * diagnostics)]
    return "\n".join(body + [DIAGNOSTIC] * diagnostics) + "\n"


def _module(budget: dict[str, int]) -> str:
    return f"PRINTOUT_BUDGET: dict[str, int] = {budget!r}\n"


@pytest.fixture
def run(monkeypatch):
    """``cap`` against a planted base: (before, after, base source, changed paths)."""
    planted = {"changed": {"src/rietx/report/layer1.py"}}

    def go() -> int:
        monkeypatch.setattr(ro, "base_text",
                            lambda rev: (planted["before"], planted["source"]))
        monkeypatch.setattr(ro, "text_of", lambda root: planted["after"])
        import tests.skill_caps
        monkeypatch.setattr(tests.skill_caps, "changed_files",
                            lambda rev: set(planted["changed"]))
        return ro.cap("BASE", "a planted base")
    return planted, go


def test_counts_read_lines_and_diagnostic_heads():
    assert ro.counts(_printout(12, 2)) == {"lines": 12, "diagnostics": 2}
    # an indented code name in the result's own summary is no diagnostic
    assert ro.counts("  RESOLUTION_NOT_POSITIVE: warning\n")["diagnostics"] == 0


def test_this_module_pins_the_budget_it_reads():
    source = (ro.ROOT / "tests" / "reader_output.py").read_text(encoding="utf-8")
    assert ro.budget_in(source) == ro.PRINTOUT_BUDGET
    assert ro.budget_in("X = 1\n") is None


def test_growth_past_the_base_budget_fails(run, capsys):
    planted, go = run
    planted.update(before=_printout(30, 3), after=_printout(32, 3),
                   source=_module({"lines": 30, "diagnostics": 3}))
    assert go() == 1
    out = capsys.readouterr().out
    assert "prints 32 lines against the base's budget of 30" in out
    assert "change of its own" in out


def test_a_new_diagnostic_fails_even_where_lines_were_cut(run, capsys):
    planted, go = run
    planted.update(before=_printout(30, 3), after=_printout(28, 4),
                   source=_module({"lines": 30, "diagnostics": 3}))
    assert go() == 1
    assert "4 diagnostics" in capsys.readouterr().out


def test_a_raise_in_the_same_change_does_not_count(run, monkeypatch):
    planted, go = run
    monkeypatch.setattr(ro, "PRINTOUT_BUDGET", {"lines": 40, "diagnostics": 9})
    planted.update(before=_printout(30, 3), after=_printout(31, 3),
                   source=_module({"lines": 30, "diagnostics": 3}))
    assert go() == 1


def test_growth_within_the_budget_and_an_unchanged_overshoot_pass(run):
    planted, go = run
    planted.update(before=_printout(26, 2), after=_printout(29, 3),
                   source=_module({"lines": 30, "diagnostics": 3}))
    assert go() == 0
    # a platform printing more than the pin fails nothing that did not grow
    planted.update(before=_printout(33, 4), after=_printout(33, 4))
    assert go() == 0


def test_a_change_that_cannot_move_the_printout_skips_the_fit(run, monkeypatch, capsys):
    planted, go = run
    planted["changed"] = {"docs/rulings.md", ".claude/agents/decision-check.md"}
    monkeypatch.setattr(ro, "base_text", lambda rev: pytest.fail("ran the base fit"))
    monkeypatch.setattr(ro, "text_of", lambda root: pytest.fail("ran the fit"))
    import tests.skill_caps
    monkeypatch.setattr(tests.skill_caps, "changed_files",
                        lambda rev: set(planted["changed"]))
    assert ro.cap("BASE", "a planted base") == 0
    assert "can move the printout" in capsys.readouterr().out
