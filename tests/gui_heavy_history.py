"""A project's history with a lot of backtracking in it, for the History tab (WP-2417).

The maintainer's concern of 2026-12-23: "with lots of backtracking, the graph mode
becomes unwieldy".  :func:`grow` puts 60 steps on a fitted project's tree: 12 tries
that leave the line to the current fit or another try, two of them nested, with an
agent's offers and a person's notes between them.  The first six steps are the
project's own fit.  Every later step has the state of the last of those and an
invented Rwp, so it can be compared, restored and returned to, and it costs no fit.

``python -m tests.gui_heavy_history`` writes ``tests/data/gui/heavy_history.json``,
what the page is sent for this history, which ``gui/src/next/historyGraph.test.ts``
draws.  ``tests/test_gui_heavy_history.py`` holds the file equal to this.
"""

from __future__ import annotations

import json
import shutil
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

from rietx.gui.attached import (
    MADE_BY_NOTE,
    PERSON,
    PROPOSAL_ANSWER_NOTE,
    PROPOSED_FROM_NOTE,
    PROPOSED_NOTE,
    PROPOSED_TITLE_NOTE,
)
from rietx.history import tree as tree_module
from rietx.history.tree import CALL_NOTE
from rietx.schemas.history import NodeAction

CORPUS = Path(__file__).parent / "data" / "gui" / "heavy_history.json"

#: Each turn: its name here, the turn it starts from, who made it, and its steps.
#: A step is ``(stage, Rwp in per cent)``, or a parameter an edit set.  An offer
#: also has a title, a reason and an answer (``None`` while it waits).
#: ``*`` marks the 12 turns that begin a try; what follows from one is in it.
TURNS = [
    ("zero*", "plan", "you", ["instrument.zero_shift"]),
    ("zero fit", "zero", "you", [("scale_bkg", 9.14), ("displacement", 9.13), ("cell", 9.12)]),
    ("size*", "plan", "you", [("scale_bkg", 9.10), ("displacement", 9.10), ("cell", 9.08),
                              ("profile_w", 9.03), ("profile", 8.99)]),
    ("tails*", "plan", "agent", [("sample_broadening", 8.71)], "Free the crystallite size",
     "The strong peaks have wider tails than the model gives them.", "declined"),
    ("steps", "plan", "you", ["instrument.zero_shift", "phases.0.scale"]),
    ("steps fit", "steps", "you", [("cell", 8.94)]),
    ("strain", "steps fit", "agent", [("sample_broadening", 8.66), ("profile", 8.58)],
     "Let the microstrain refine", "The width left over grows with tan θ.", "accepted"),
    ("biso*", "strain", "you", ["phases.0.atoms.0.biso"]),
    ("biso fit", "biso", "you", [("biso", 8.57), ("profile", 8.55)]),
    ("biso two*", "biso", "you", ["phases.0.atoms.1.biso"]),
    ("biso two fit", "biso two", "you", [("biso", 8.56)]),
    ("texture*", "strain", "agent", [("scale_bkg", 8.57), ("texture", 8.49)],
     "Refine a 001 preferred orientation", "The 002 and 004 lines are high.", "declined"),
    ("again", "strain", "you", [("scale_bkg", 8.58), ("displacement", 8.55), ("cell", 8.52),
                                ("profile_w", 8.50), ("profile", 8.49)]),
    ("oxygen*", "again", "you", ["phases.0.atoms.4.biso"]),
    ("oxygen fit", "oxygen", "you", [("coordinates", 8.47), ("biso", 8.46)]),
    ("oxygen on", "oxygen fit", "you", [("profile", 8.45)]),
    ("anharmonic*", "oxygen fit", "agent", [("coordinates", 8.45), ("biso", 8.40)],
     "Give the oxygens one Biso", "O1 to O3 agree within their esds.", None),
    ("fluorine*", "again", "you", ["phases.0.atoms.6.occ"]),
    ("fluorine fit", "fluorine", "you", [("occupancy", 8.48)]),
    ("background*", "again", "you", ["instrument.background.c5"]),
    ("background fit", "background", "you", [("scale_bkg", 8.48), ("profile", 8.47)]),
    ("atoms", "again", "you", [("coordinates", 8.44), ("biso", 8.41)]),
    ("asymmetry*", "atoms", "agent", [("displacement", 8.41), ("profile", 8.35)], "Free the axial divergence",
     "The low-angle peaks lean to the left.", "accepted"),
    ("tidy", "atoms", "you", ["phases.0.scale"]),
    ("tidy fit", "tidy", "you", [("scale_bkg", 8.41), ("displacement", 8.40), ("cell", 8.40),
                                 ("coordinates", 8.38), ("biso", 8.36)]),
    ("last", "tidy fit", "you", [("scale_bkg", 8.36), ("displacement", 8.36), ("cell", 8.35),
                                 ("profile_w", 8.34), ("profile", 8.33)]),
    ("aniso*", "last", "agent", [("adp", 8.21)], "Refine the phosphorus anisotropically",
     "Its displacement is larger along c.", None),
]
#: The turn the person stands at.
HEAD = "last"
#: ``(after this turn, the words, the 2θ range in view)``: what the person wrote.
NOTES = [
    ("strain", "Is the shoulder near 32° real?", (31.2, 33.4)),
    ("fluorine fit", "Occupancy above 1, so not this one.", None),
    ("atoms", "Please look at the low-angle peaks next.", (8.0, 24.0)),
]
#: ``(after this turn, the title, Rwp)``: an agent's fit it did not offer.
NOT_OFFERED = [("again", "A second phase of hydroxyapatite", 8.47),
               ("last", "A split fluorine site", 8.33)]


def grow(project) -> dict[str, list[str]]:
    """Add the turns to a project whose plan has run once.  Turn → its steps."""
    tree = project.history
    steps = {"plan": list(tree.order[1:])}
    mine = tree.nodes[tree.head]
    clock = datetime(2026, 12, 23, 9, 0, tzinfo=UTC)
    real = tree_module._utcnow

    def tick() -> str:
        nonlocal clock
        clock += timedelta(seconds=97)
        return clock.isoformat(timespec="seconds")

    tree_module._utcnow = tick
    try:
        for name, start, who, made, *offer in TURNS:
            name = name.removesuffix("*")
            at, ids = steps[start][-1], []
            call = tree._next_id()
            for step in made:
                fit = isinstance(step, tuple)
                notes = {MADE_BY_NOTE: PERSON} if who == "you" else {PROPOSED_FROM_NOTE: "a copy"}
                if fit:
                    notes[CALL_NOTE] = call
                    stats = mine.metrics.statistics
                    k = step[1] / 100 / stats.rwp
                    metrics = mine.metrics.model_copy(update={"statistics": stats.model_copy(
                        update={"rwp": step[1] / 100, "gof": stats.gof * k})})
                    action = NodeAction(kind="stage", name=step[0], turn_on=[step[0]])
                else:
                    metrics, action = None, NodeAction(kind="set_value", values={step: 0.1})
                node = tree.add(parents=[at], action=action, state=mine.state,
                                metrics=metrics, notes=notes)
                at = node.id
                ids.append(at)
            if offer:
                title, why, answer = offer
                tree.annotate(at, label=why, notes={
                    PROPOSED_NOTE: why, PROPOSED_TITLE_NOTE: title,
                    **({PROPOSAL_ANSWER_NOTE: answer} if answer else {})})
            steps[name] = ids
    finally:
        tree_module._utcnow = real
    project.refinement.checkout(steps[HEAD][-1])
    return steps


def talk(session, steps: dict[str, list[str]]) -> None:
    """Put the notes and the agent's own fits in an open window."""
    after = {k: i + 1 for i, k in enumerate(session.project.history.order)}
    desk = session._desk
    desk.attached = True
    for turn, text, seen in NOTES:
        desk.send("note", after[steps[turn][-1]], text=text, two_theta=seen and list(seen))
    desk.n_read = len(desk.sent)
    for turn, title, rwp in NOT_OFFERED:
        desk.row("fit", after[steps[turn][-1]], title=title, state="done", stopped=False,
                 rwp=rwp / 100, copy=None)


def window(fitted: Path, folder: Path):
    """A session on a copy of ``fitted``, its history grown.  Session, turn → steps."""
    from rietx.gui import GuiSession
    from rietx.project import Project

    shutil.copytree(fitted, folder / "heavy.rex")
    project = Project.open(folder / "heavy.rex")
    steps = grow(project)
    session = GuiSession(project, state_dir=folder / "state")
    talk(session, steps)
    return session, steps


#: What the drawing reads of a step.
STEP = ("id", "parents", "kind", "name", "label", "tags", "notes", "rwp", "gof", "n_free")


def payload(session) -> dict:
    """What the page is sent, less what a drawing never reads."""
    history, agent = session.history(), session.agent()
    return {
        "_comment": "Written by `python -m tests.gui_heavy_history`. Do not edit.",
        "head": history["head"],
        "nodes": [{**{k: _short(n[k]) for k in STEP}, "notes": {
            k: v for k, v in n["notes"].items() if k.startswith(("propos", "made_by"))}}
                  for n in history["nodes"]],
        "turns": [{k: _short(v) for k, v in t.items()} for t in history["turns"]],
        "notes": agent["notes"], "rows": agent["rows"], "waiting": agent["waiting"],
    }


def _short(value):
    """A fit's Rwp to four figures, which every platform agrees on."""
    return round(value, 4) if isinstance(value, float) else value


def text(session) -> str:
    # one step a line, so a change to the history is a readable diff
    body = payload(session)
    lines = [f'  {json.dumps(k)}: ' + (
        "[\n    " + ",\n    ".join(json.dumps(x, ensure_ascii=False) for x in v) + "\n  ]"
        if isinstance(v, list) and v and isinstance(v[0], dict)
        else json.dumps(v, ensure_ascii=False)) for k, v in body.items()]
    return "{\n" + ",\n".join(lines) + "\n}\n"


def fit_example(state: Path) -> Path:
    """The fluorapatite example, its plan run once."""
    from rietx.gui import GuiSession

    session = GuiSession(state_dir=state)
    session.example_open({"name": "fap"})
    session.run({"kind": "fit"})
    session._worker.join(120)
    path = session.project.path
    session.close()
    return path


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        session, _ = window(fit_example(root / "fitted"), root)
        CORPUS.write_text(text(session), encoding="utf-8", newline="\n")
        session.close()
