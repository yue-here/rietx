# WP-2432 — what a person loads is named, read and refused plainly

Milestone: gui-overhaul · Status: 🔄 2026-12-29
Depends on: —
Priority: P2 2026-12-29 — two phases of one name lose one phase's tick marks and stop a series, from two ordinary CIFs

## Goal

Two CIFs loaded in the window make two phases with two names, and a person can type each name before
the project exists. The window reads the GSAS and GSAS-II instrument files a beamline hands out. A
file it cannot read is refused in one short sentence that says what the file is and what to do.

## Context

**Source.** The maintainer tested the GUI on 2026-12-28 and wrote, verbatim:

- "I loaded multiple cifs and all phases were given the same name, default names should be made
  unique (important for series mode etc). The user should also have the option to enter the name on
  the load screen."
- "Should be able to load common instrument formats like the 11BM .prm by default"
- "Make loading errors more readable/actionable"

A checking session reproduced each on `main` at `70e9b7e07c` the same day.

**Names.** `structure_from_cif` names a phase after the CIF's data block. The two CIFs of
`tests/data/seqrefine_cucr2o4` are both `data_2p10h`, and their `_pd_phase_name` items say `CuO` and
`CuCr2O4`. Reflection ticks are a dict keyed by phase name, so with one name twice:

- one phase's 106 tick marks vanish from the figure;
- the report names a misfit at 10.022° after the wrong reflection, 31.8 peak widths off;
- the phase fractions table has two rows of one name;
- a series refuses to run.

Rwp does not change, and nothing warned.

**Instrument files.** `read_gsas_prm` and `read_gsas2_instprm` exist in Python (WP-2146). The two
places in the window that take an instrument file called `load_instrument_profile` alone.

**Messages.** Every refusal joined the reader's exception to a prefix, in `gui/imports.py` and
`gui/session.py`. The Python exceptions keep their text: they are written for a caller with a
traceback in front of them. Every sentence the page shows is in `gui/refusals.py`, and
`test_gui_load_screen.REFUSED` holds the set against the files that raise it. The wording is Claude's
and waits on the maintainer.

**The kind of ambiguity** (Rule 1). A phase's own name in its file is the first kind: the file states
it. A geometry the file does not state is the third, so the window asks and assumes nothing.

## Open question for the maintainer

**Should Python name a phase as the window now does?** `structure_from_cif` still names it after the
data block, and `Structure` takes two phases of one name without a word. A Python caller who loads
the two CIFs above and joins their phases sees what the window's user saw: one phase's tick marks
missing from every figure, two rows of one name in the phase fractions, and a refusal from
`refine_sequential`. Either change moves what a default does for every user, so it was not made here.
The options:

- leave it, and pass `phase_name=` as the documentation shows;
- `structure_from_cif` reads the file's own name first, which changes the name in every script that
  prints one or finds a phase by it;
- `Structure` refuses or warns of a repeated name.

PR #2685 (WP-2429, open) matches phases by name, so a repeat costs more once it lands.

## Non-goals

- A 3D view of a structure on the load screen. The maintainer will choose where it goes.
- The Peaks graph.
- The refusals that are not about a chosen file. Opening a project keeps `Project.open`'s own
  sentence, which names one of seven causes and its remedy (WP-1005). Copying, moving, saving and
  exporting join the operating system's words to a prefix, and those name the folder. An agent's
  proposal (`session.py`, "does not read as a project") has no person choosing a file.
- The GSAS files the Python readers refuse (WP-2146 and the readers' own docstrings).

## Tasks

- [x] The window names a phase from its file, keeps names apart, and takes a typed one
- [x] The window reads `.prm` and `.instprm` files, in both places
- [x] A refused file says what it is and what to do, with the reader's words under Details
- [x] Skill: none. An agent driving rietx calls the Python readers, and none of them changed

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_load_screen.py tests/test_gui_load_screen_browser.py
npm --prefix gui test && npm --prefix gui run check
```

The two CIFs of `tests/data/seqrefine_cucr2o4` give two names in New project and in Replace from CIF.
A typed name reaches the project. `OH_00.prm` gives 0.413263 Å in both places. Each family of
message has a test, an empty file included.

## References

`_pd_phase_name`: the IUCr powder dictionary, `cif_pd.dic`. `_chemical_name_*`: the core dictionary.

## Handover log

- **2026-12-29** — created. No open WP owns any of the three: a search of `docs/wp` for the phase
  name, the instrument formats in the window and the wording of a refusal finds closed WPs only.
