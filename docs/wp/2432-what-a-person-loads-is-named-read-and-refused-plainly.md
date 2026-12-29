# WP-2432 — what a person loads is named, read and refused plainly

Milestone: gui-overhaul · Status: ✅ 2026-12-29 — phases, instrument files and refusals in the window, and `from_cif` names a phase as its file does; PRs #2698 and #2705
Depends on: —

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

## The question this WP asked, and the answer

**Python names a phase as the window does.** The maintainer, 2026-12-29: "Phase names use A." A is
the second option below. `structure_from_cif` reads `_pd_phase_name`, then `_chemical_name_mineral`,
`_common` and `_systematic`, and takes the data block's name where the file fills none. The window
calls the same reader, so `cif._phase_name` is the one place the rule is written. The words and the
layout of the load screen were approved the same day, with four other pull requests: "go to 100% of
weekly, merge all 5".

The question as it was asked. `structure_from_cif` named a phase after the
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
- [x] Skill: none. The name a CIF read gives is in `from_cif`'s own docstring and the manual
- [x] The maintainer approves the messages and the phase row's layout, and answers the question above
- [x] `structure_from_cif` names a phase from the file's own name, and the window asks it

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

### 2026-12-29 (2nd session) — Python names a phase as its file does

`from_cif` now gives a phase the name its CIF states, so two files written by one program make two
phases that can be told apart. Before, a script that joined the two CuCr₂O₄ example files got two
phases called `2p10h` and lost one phase's tick marks. No fitted number moves. PR #2705.

*Done.* `cif._phase_name` holds the order, and `gui/imports.py` no longer has its own reader.
`phase_name=` still wins. A file with none of the items keeps its data block's name. Of the CIFs in
the tree that read, 15 change name, and no tutorial or manual output printed one of the old
names.

*Measured.* The counts are in WP-2430's entry of the same day, for the one branch.

*Gotchas.* A chemical name can be long or hold a double quote. The GSAS and TOPAS writers refused
such a name already, and now say to set `phase.name`. A name with spaces comes back respelled from
`to_cif`: WP-1933's `### Inherited`.

*Generality* (the `generality-review` agent, on the order of the items): "**weak**: acting is
stronger and ruled; the order lacks evidence." It asked for other programs' orders, or a Python
warning on a repeated name. *Author:* the order is the one the maintainer approved with option A.
The warning is the third option of § The question, which was offered and not chosen.

Next: the PR merges, and this WP is closed.

### 2026-12-29 — the three load-screen notes are built, and their words wait

A person can now load several CIFs and tell the phases apart, and can name each before the project
exists. An 11-BM `.prm` loads as the instrument in both places that take one. A wrong or broken file
is answered with one sentence that says what it is and what to do, in the row it was chosen in. No
fitted number moves, because no fit path changed.

*Done.* `imports.file_phase_name` reads the CIF's own name for the window, and `wizard.ts` keeps
names apart. `imports.read_instrument` picks the reader by content. `gui/refusals.py` holds every
sentence, and `FileRefusal.svelte` folds the reader's words. The window could already rename a phase
later (Parameters, the phase band's menu, Rename…), and that box now refuses a repeat too.

*Outside the GUI.* `check_axis` raises `NotTwoTheta`, a `ValueError` with the same text. The window
must know this case, since an `.xy` states no axis and is read as 2θ, so advice to export one would
lead past the check.

*Review.* `/code-review high` found six faults in the first version, all confirmed by running them
and all fixed in one commit: the `.xy` advice above, a server error on a cut-short `.cif.gz`, a
damaged `.brml` called a foreign file, quoted and UTF-16 columns with no remedy, a cell judged by the
reader's wording, and a series that dropped the reader's words.

*Measured.* On Windows 11, Python 3.12, `[dev]`. The fast suite without the browser files: 28728
passed, 627 skipped, 30 xfailed, 3 failed. Two failures were `test_gui_dist`, which asks for a built
page and passes after a build. The third caught two patterns in `refusals.py` that could cross
lines. They were fixed, and that file, the load-screen tests and `test_gui_dist` then passed. The
suite was not run again whole. Every `test_gui_*_browser.py`: 326 passed, 10 skipped, 1 failed
(`test_gui_recovery_browser`, which passes alone). That run was before the review's fixes. The
load-screen, read-notes and series browser files passed again on the final code. Vitest: 1401. The
added tests in `test_gui_load_screen.py` take 2.5 s. The slow suite was not run.

*Settled for the maintainer to see.* Nothing went through the blind check: the words, the layout and
the Python default are the maintainer's calls, and the rest was specified in the task.

*Gotchas.* The wheel's built page is not in the diff, since `main` rebuilds it. A browser test
therefore needs `npm --prefix gui run build` first. `Series.svelte` is also edited by #2693.

Next: the maintainer reads the messages and answers the naming question. Then the WP closes, or the
answer becomes a change to `structure_from_cif` with its own note in the release.

- **2026-12-29** — created. No open WP owns any of the three: a search of `docs/wp` for the phase
  name, the instrument formats in the window and the wording of a refusal finds closed WPs only.
