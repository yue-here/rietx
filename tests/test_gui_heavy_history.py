"""The History tab's heavy history, and the file vitest draws it from (WP-2417)."""

from __future__ import annotations

from rietx.gui.attached import MADE_BY_NOTE, NOTED_BY_NOTE, PERSON
from tests.gui_heavy_history import CORPUS, HEAD, TURNS, fit_example, text, window


def test_the_page_draws_the_history_the_generator_makes(tmp_path):
    """Regenerate with ``python -m tests.gui_heavy_history``."""
    session, steps = window(fit_example(tmp_path / "fitted"), tmp_path)
    try:
        assert len(session.project.history.order) == 60
        assert sum(name.endswith("*") for name, *_ in TURNS) == 12
        assert session.project.history.head == steps[HEAD][-1]
        assert text(session) == CORPUS.read_text(encoding="utf-8")
    finally:
        session.close()


def test_a_note_written_in_the_window_says_the_person_wrote_it(tmp_path):
    """An edit's label is the window's own, so without this the graph would keep
    every edited branch in sight, or none that a person had noted."""
    session, steps = window(fit_example(tmp_path / "fitted"), tmp_path)
    try:
        node = steps["zero"][-1]
        session.history_annotate({"node_id": node, "label": "back to this one"})
        assert session.project.history.nodes[node].notes[NOTED_BY_NOTE] == PERSON
        other = steps["biso"][-1]
        session.history_annotate({"node_id": other, "scores": {"mine": 1.0}})
        assert NOTED_BY_NOTE not in session.project.history.nodes[other].notes
        assert session.project.history.nodes[other].notes[MADE_BY_NOTE] == PERSON
    finally:
        session.close()
