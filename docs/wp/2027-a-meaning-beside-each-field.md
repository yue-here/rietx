# WP-2027 — A meaning beside each field of a model

Milestone: unscheduled · Status: 🔄 2026-12-28 — claimed by @yue-here
Track: The repo's own process
Depends on: 2024 soft (its register and gate are the pattern; fields render by `py:fields`, not `:param:`)
Priority: P3 2026-11-16 — WP-2024 set the register (CONTRIBUTING.md § A Parameters section under each call, PR #1622)

## Goal

Decide where a pydantic model's or a dataclass's **field** says what it means, and how the
manual's API pages show it; then write it for the models on the everyday page (34 models,
335 fields). The other ~110 models get a follow-up WP filed at close, sized by what this one
measured.

## Context

- Fourth of four WPs (2024-2027) splitting the maintainer's 2026-10-23 ask: a description per
  argument on the API pages. A model's fields are its arguments, and the larger half of the
  surface: counted 2026-10-23 on `main` 96078e25, 145 models and dataclasses on the three pages
  carry ~1 270 fields (everyday 34 / 335, techniques 8 / 110, everything-else 103 / 826), and
  29 fields carry a `Field(description=…)`. The rest are explained, if at all, in the class
  docstring's prose (`RefinedParameter`'s `at_bound`, in `schemas/results.py`).
- **Today's rendering.** WP-2022 drew a model's fields as one `py:fields` directive
  (`docs/py_fields.py`), one `name: annotation = default` signature line per field, anchored
  and indexed, with no body. One `py:attribute` per field was measured and refused: it took
  `api-types.md` from 38 163 to 79 932 characters, over `tests/test_manual.py`'s
  `PAGE_CHAR_CAP` = 50 000. A description per field costs more again, so **the rendering and
  the page split are this WP's first decision**, measured, not assumed: a description under
  each `py:fields` line, a collapsed block, or the types page split by module.
- **Where the text lives: a numpy `Attributes` section in the class docstring.** Settled by Claude
  under Rule 5 *Convention* (WP-2024's Parameters section is the shape for the same job) and the
  measurements below; a `decision-check` agent picked it blind, "clear call". Measured 2026-12-28 with
  pydantic 2.14:

  | Candidate | `help(Model)` | JSON schema | Dataclass | Other |
  |---|---|---|---|---|
  | `Field(description=…)` | no | a `description` per property | no equivalent before Python 3.14 | openff-interchange does this |
  | string under the field, `use_attribute_docstrings` | no | as above | pydantic warns it misbehaves | `import rietx` 6.6-6.8 s to 7.2 s |
  | string under the field, no config | no | unchanged | yes | only an IDE and a source parser see it |
  | `Attributes` section | yes | the class's one `description` string grows | yes | scipy's `OptimizeResult`; napari's models use numpy sections |
  | an entry in `help.py` | no | unchanged | yes | far from the class, and `/api/help` is already 465 kB |

  An agent is told to call `help(obj)` (the skill's API index), so the runner-up, `help.py`, loses there.
  A docstring's text is not a `SCHEMA_VERSION` bump. Settled by Claude on precedent: `0fffc9af` reworded a
  schema class's docstring with no contract note, and nothing in the package calls `model_json_schema()`.
- **How the page shows it: a "Fields" list under the stacked signatures**, the layout a call's Parameters
  list has. The `Refinement` section moved to a page of its own, `api-refinement.md`, for room.
- **help.py already describes some fields.** `StageSpec`'s fields are help.py's *stage fields*,
  and instrument presets are help.py's too (root CLAUDE.md § Conventions: what a name *is* is
  written in `help.py` and nowhere else). Those models are **generated from help.py** or link
  to it; restating them is a second authority.
- **A declared field is a claim** (root CLAUDE.md § Invariants, WP-1076): writing what a field
  means is where an empty default that reads as an answer, or a member nothing writes, shows
  up; all nine of WP-1076's surfaced while writing a manual chapter. Such a finding goes to
  the owning WP or a new one, not fixed here.
- **The skill's index** (`docs/skill/make_api_index.py`) prints field lists too; descriptions
  stay out of it (WP-2024's reasoning, and WP-2008 slims the skill).
- Tier: documentation only.

### Inherited

- **From WP-2026 (2026-12-28).** The arguments are done, and the exception list `docs/undocumented_parameters.py`
  is deleted. To copy its two-way gate for the fields, read `_baseline_problems` in `tests/test_reference_pages.py`
  at 9bb7b77d. The technique page is now two, `api-techniques.md` and `api-files-magnetic.md`, at 32 and 38 thousand
  characters against the cap of 50 000. `api-types-m-z.md` was 32 thousand.

## Non-goals

- Fields on the techniques and everything-else pages, beyond what the decision needs to be
  measured on: a follow-up WP, filed at close.
- Call parameters (WP-2024 to 2026).

## Tasks

- [x] Decide where field text lives (above), measured: a schema-dump diff, the `help()` and
  IDE view, the parser cost; written down beside WP-2024's section in `CONTRIBUTING.md`
- [x] Decide the rendering and the types page's split under `PAGE_CHAR_CAP`, measured on a
  built page
- [x] Renderer and the both-ways gate with a shrink-only baseline
- [x] The everyday pages' 33 models written: 377 fields, of which help.py owns and links 168 and 209 have an entry
- [x] File the follow-up WP for the other models, sized from this one's rate: WP-2427, 155 models and 1 372 fields
- [ ] Skill: none expected; re-check at close

## Acceptance

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_reference_pages.py tests/test_manual.py tests/test_manual_api.py tests/test_help.py tests/test_schemas.py
.venv/bin/python -m sphinx -W -q -b html docs/docs docs/docs/_build/html
.venv/bin/python docs/skill/make_api_index.py --check
.venv/bin/python -m ruff check src tests examples
```

## References

- numpydoc, *Style guide* § Attributes, numpydoc.readthedocs.io/en/latest/format.html.
- pydantic, *Fields* (`Field(description=...)`) and *JSON Schema*, docs.pydantic.dev.
- Sphinx, *autodoc* § attribute documentation comments (`#:`), sphinx-doc.org.

## Handover log

- **2026-12-22** — the types page is split by first letter, ahead of this WP (a ghostshift
  runner, PR #2462). It stood at 49 992 characters on `main` (`d62432353`) against
  `PAGE_CHAR_CAP`'s 50 000, and the merged trees of #2018 and #1475 went over. It is now two
  pages. `api-types.md` holds A to L at 20 165 characters, and `api-types-m-z.md` holds M to Z
  at 30 409. All 132 entries are byte-identical and in the same order. The code and the
  second page's name are Mike's, from PR #2271.
  Task 2's rendering decision is still open. A meaning beside each field can now spend about
  19 500 characters on the longer page before it must split again.
  *Next:* task 1, where the field text lives.
- **2026-10-23** — created with 2024, 2025 and 2026, one split of one ask; no open WP owns
  field descriptions (WP-2022 fenced them out; WP-2024's creation entry says why).
