# WP-2421 — A misspelt word in a file or a command is answered with the right one

Milestone: unscheduled · Status: ✅ 2026-12-25 — a misspelt stored word is answered with the right one; PRs #2612 and #2616
Track: What fires, and what stays silent
Depends on: —

## Goal

A name typed into a stored document, a `.rxt` text document, a shell command, a recipe or a
reader option is never dropped in silence. Where it is refused, the message names the word it
is close to.

## Context

WP-2302 gave this answer to the arguments of a python call: "a literal the call cannot honour
raises before any work, naming the argument and the fix"
([DESIGN-RULES](../DESIGN-RULES.md), 4). `rietx._nearmiss` holds the one "did you mean".

**The note this WP starts from** (WP-2012, on renaming `tie_axial`): "A stored plan that says
`tie_axial` is refused at open by the field's path (`plan.stages.0.tie_axial`). The message does
not offer the right name, as for every unknown field of a stored document. On an `.rxt` stage
line an unknown word is read as one more glob, also as before." Both halves were still true on
`0d06d74e8`. The second half was too mild: the stage then ran without the setting, and no error
was shown.

**The survey**, each row typed wrongly on `0d06d74e8` and again on this branch. *Silent* means
the word was dropped or misread. *Refused* means the message did not single out a word, whether
or not it listed them all. *Named* means it did.

| Where the word is typed | Before | After |
|---|---|---|
| `project.json`: a field of the document | refused | named |
| `project.json`: a word such as `mode` | refused | named |
| `project.json`: a field of a plan stage | refused, one block per stage | named, one line |
| `history.jsonl`: a field | refused with no reason | named |
| saved GUI plans: a field | refused without its place | named |
| instrument profile: a field | refused | named |
| instrument profile: the `instrument` key | a bare `KeyError` | named |
| structure or instrument JSON | refused | named |
| a schema constructor's keyword | refused | named |
| assigning a field that does not exist | refused | named |
| a key inside `Instrument.background` | refused with 11 to 14 errors | named, one error |
| `.rxt` stage line: a key after the globs | **silent**, read as a glob | named |
| `.rxt` stage line: a key after a key | refused | named |
| `.rxt` stage line: `free` | refused | named |
| `.rxt`: a block keyword | refused, and its rows blamed on the block above | named, one error |
| `.rxt`: `mode` | refused | named |
| `.rxt`: `plan` | refused | named |
| `.rxt`: a word left over on a line | **silent** | refused, quoting it |
| `.rxt`: `intensities` on a `phase` line | **silent** | named |
| `.rxt`: the method after `intensities` | refused | named |
| `.rxt`: a parameter row | refused | named |
| `.rxt`: a row's annotation | refused | named |
| `.rxt`: a glob that matches nothing | refused | named where one is close |
| `.rxt`: a peak flag | refused | named |
| a `rietx` command | refused | named |
| an option of any command | refused | named |
| `rietx index --geometry` | refused | refused, listing all three |
| `rietx index --systems` | **silent**, "no candidate cell" | named |
| `rietx index --engines` | a traceback | named |
| `rietx index --preset` | a traceback, named | named |
| `rietx skill --print`, `--agent` | refused | named |
| `rietx gui --backend`, `--solver` with no project | accepted, then every project refused | named |
| `SearchSpec`: `systems` | **silent** | named |
| `SearchSpec`: a `centrings` key | **silent** | named |
| `SearchSpec`: `shift_template` | a bare `KeyError`, in mid-search | named |
| `SearchSpecSpec`, `IndexingControls` | refused | named |
| `read_pattern`: an option's name | refused | named |
| `read_pattern`: the word given to `axis=` | refused | refused, listing both |
| recipe: a field the reader looks for | **silent** | reported, named |

39 rows: 7 silent, 31 refused and 1 named before; 0 silent, 3 refused and 36 named after.

**Not changed.**
- `Stage(turnon=)` is a dataclass, and python's `TypeError` names the wrong keyword only.
- The bodies of the GUI's `/api` routes were not surveyed. The wire is provisional by declaration.
- `RunMeta` and `RunStatus` admit extra fields, so that versions can read each other's run records.
- An extra top-level key of an instrument profile loads as before, since files may hold a note.

**Tier.** No threshold is new. Closeness is `_nearmiss`'s 0.6 cutoff, which every older surface
uses. The recipe report is a sixth site of `RECIPE_FIELD_DROPPED`, and its row in
`rietx._audit` says so. A code of its own at `warning` would say more, and would need a name.

## Non-goals

- A misspelt word is never read as the word it is close to.
- No format, version or name changes. A field a migration moves is still moved before validation.

## Tasks

- [x] `schemas.common.Base`: constructor, stored document and assignment name the likely field or word
- [x] The project, history, saved-plan and instrument-profile readers name the file and the word in one line
- [x] `SearchSpec` refuses the words `SearchSpecSpec` refuses, through one checker
- [x] Monoclinic I may be asked for, in both forms, and the default search is unchanged (Mike, 2026-12-25)
- [x] The `.rxt` parser: stage words, left-over words, and a near miss on each refusal
- [x] The command line: commands, options and `rietx index`'s three word lists
- [x] Reader options and recipe fields
- [x] Tests from the live vocabularies (`tests/test_stored_words.py`)
- [x] Manual, help entry, audit row and release note
- [x] Skill: none. The message is the package's own output, and the `RECIPE_FIELD_DROPPED` row gained its second level
- [x] Merge with the next stack
- [x] Close, once PR #2616 has merged

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_stored_words.py tests/test_textdoc.py tests/test_search_controls.py -n 2 --dist loadgroup
.venv/bin/python -m ruff check src tests examples
```

## References

[`../practice.md`](../practice.md) § How an API meets a caller's mistake.

## Handover log

- **2026-12-25 (third)** — PR #2645 merged today as main `660fb960c` and closed #2635. It is the pull
  request the entry below leaves to Mike, and it changes what this WP says about the letters.
  - *A caller may ask for A or B again.* `SearchSpec`, `SearchSpecSpec` and project files accept
    monoclinic A and I, and orthorhombic A and B. A and B are answered in C, on C's axes. The
    default search is unchanged.
  - *I is reported with β obtuse*, on the shortest a and c that keep the centring. Asked for with
    C or A, it is answered in C, so one lattice makes one row.
  - *Left.* Two C lattices on the same axes can still merge into one row. That is recorded in
    [2007](2007-indexing-codes-constants-and-gates.md) § Inherited.
- **2026-12-25 (second)** — closed. PR #2616 merged today as main `95d352c94`, so Mike's ruling is
  built: `SearchSpec` refuses a misspelt word, and a caller may ask for monoclinic I.
  - *Whose the rest is.* Mike takes three things in a pull request of his own, on the branch
    `fix/index-centring-letter-2635`: the wrong letter that a search asked for A or B returns
    (#2635), the obtuse angle of an I cell, and one row for a lattice found under both C and I.
    Nothing is left here.
  - *Also changed.* The manual's indexing page lost 1,433 characters of repetition. Its built twin
    had reached 50,014 against the cap of 50,000, and Mike's pull request adds A and B to it.
- **2026-12-25** — Mike ruled on PR #2616 and the branch holds his answer. A misspelt word, an
  empty list and a bare string stay refused. A caller may ask for monoclinic I, which the
  default search leaves out. Monoclinic A and orthorhombic A and B stay refused, since main
  returns them under the wrong letter (#2635), and the error says to ask for C. Cubic C,
  tetragonal C, hexagonal R and monoclinic B stay refused.
  - *Done.* `engines.ASKABLE_CENTRINGS` is `CENTRINGS` and monoclinic I. `check_search_words`
    reads it, so `SearchSpec`, `SearchSpecSpec` and project files answer alike.
  - *Measured*, on simulated lines of the I cell 9.0, 5.7, 10.4 Å, β = 95° (Windows, Python
    3.12). Asked for I, each of the three engines completes a box of 5 to 11 Å and ranks the
    lattice first, and its cell gives all 44 lines to 1e-6° 2θ. On a simulated I 2/a pattern the
    full run grades the cell `high`, the Pawley fit leaves no peak unmatched, and the extinction
    screen ranks `I 1 a 1` first. Asked for C, `dichotomy` finds simulated A and B lattices first,
    with the right letter. Default searches of six simulated lattices give the same candidates,
    digit for digit, on main and on this branch.
  - *Correction to the entry below.* It says that a search asked for A ranks the right cell. It
    ranks the right lattice under the wrong letter. The lines were not compared (#2635).
  - *Left as it is.* Asked for I beside C, one lattice comes back twice, once per letter, and in
    a run cut short the engines' agreement split between the two. The manual says so. An I cell
    is reported in the setting the engine found, so β may be below 90°:
    `reduce.conventional_setting` re-sets P, C and A only. The GUI's form offers P and C,
    from `Capabilities.centrings`, so a project file that asks for I shows neither ticked.
  - *Next.* PR #2616 merges and this WP closes. A and B join the list with the fix of #2635.
- **2026-12-24 (second)** — `SearchSpec` refuses an unknown word on this branch, and PR #2616 asks
  Mike whether it should. Measured since the entry below: a monoclinic search in the I or A
  setting runs today and ranks the right cell first, on simulated lines of a 9.0, 5.7, 10.4 Å,
  β = 95° cell. This branch refuses it, because `CENTRINGS` lists P and C for monoclinic. GSAS-II
  offers I2/m and A2/m (`bravaisSymb`, `GSASIIpwdGUI.py`). So the list may have to grow first.
- **2026-12-24** — created and built. A person who misspells a name in a project file, the GUI's
  Text tab, a shell command or a recipe is now told which name was probably meant. Eight
  misspellings used to pass without a word, and the survey above lists them. No open WP owned the
  class: WP-2302 is closed, and WP-2012 owns the axial ratios alone.
  - *Done.* One function rewrites pydantic's error (`schemas.common._name_the_likely_word`), so
    every schema answers alike. `complaint` puts such an error on one line for a reader that
    names its file. The `.rxt` parser, the `rietx` commands, the reader options and the recipe
    reader use `_nearmiss` directly.
  - *Measured.* Building a `Parameter` took 2.5 and 2.8 µs before, and 3.1 and 3.4 µs after (this
    PC, two runs a side, each the fastest of five repeats). Reading an `Instrument` from JSON
    moved by less than the runs differ.
  - *Settled by Claude, not by a person.* A `decision-check` agent weighed the three below and
    reached the same picks. Its check was blind on item 2 only. It said that its searches had
    shown it the code of items 1 and 3 first, so its agreement there is weak evidence.
    1. A misspelt recipe field is reported and the recipe is still read, because the format
       admits extra fields. The alternative refuses a file main reads today. The checker
       picked `warning` for its level. It is `info`: the audit table holds a code to one level
       and asks for a second code otherwise, and this job was told to add no name.
    2. On a `.rxt` stage line a word with no dot and no wildcard is refused, unless the stored
       plan already holds it. Without that exemption an old document would stop applying.
    3. `SearchSpec` refuses the words its stored form refuses, as WP-2302's rule asks. The code
       is under `src/rietx/indexing/`, so the checker sent the call to Mike (docs/rulings.md,
       2026-12-15). **Mike has not been asked yet.** The check is a branch of its own,
       `wp2421-searchspec-words`, and its pull request asks. `rietx index` checks its own words
       either way.
  - *Settled by Claude, checked by nobody.* A union with no discriminator reports only the
    member its `kind` names (1 error where `Instrument.background` gave 11 to 14). A note at the
    top level of an instrument profile still loads.
  - *Next.* Mike answers item 3 on that pull request. This WP then closes.
  - *2026-12-24, later.* The rest merged in PR #2612. Mike is asked in PR #2616.
