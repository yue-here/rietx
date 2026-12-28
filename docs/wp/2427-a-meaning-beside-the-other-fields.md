# WP-2427 — A meaning beside each field of the other models

Milestone: unscheduled · Status: 🔄 2026-12-28 — claimed by @yue-here
Track: The repo's own process
Depends on: 2027 (where the text lives, how the page shows it, the gate)
Priority: P3 2026-12-28 — as WP-2027: a reader can still find most of these in the class's prose

## Goal

Every field of every model on the API pages says what it means, and `docs/undescribed_fields.py` is deleted. The
gate in `tests/test_reference_pages.py` then takes no exceptions, as WP-2026 left the gate for arguments.

## Context

- WP-2027 settled the rules and wrote the everyday pages. Read `CONTRIBUTING.md` § An Attributes section under
  each model first. The text is a numpy `Attributes` section in the class docstring.
- **What is left**, counted 2026-12-28 from the baseline: 1 372 fields of 155 models. The counts per page follow.
  The last column adds the 121 characters a described field cost on the everyday pages (209 fields).

  | Page | Models | Fields | Characters now | Characters when written |
  |---|---|---|---|---|
  | `api-techniques.md` | 8 | 65 | 32 412 | 40 000 |
  | `api-files-magnetic.md` | 19 | 217 | 37 728 | 64 000 |
  | `api-types.md` | 54 | 448 | 21 562 | 76 000 |
  | `api-types-m-z.md` | 74 | 642 | 31 788 | 109 000 |

  `PAGE_CHAR_CAP` is 50 000, so three of the four pages split again. The two types pages are cut by first letter
  today. A cut by module puts models that are read together on one page.
- **One session writes about 200 fields**, each checked against the code that writes it and the code that reads
  it. So this is about seven sessions, one group of models each, and the baseline shrinks in every commit.
- **Text that exists already and moves.** 38 `Field(description=...)` strings, in `schemas/plan.py` (18) and
  `schemas/indexing.py` (20). Some class docstrings put a field's text on the `name :` line, which the
  renderer refuses for a model that has an `Attributes` section. `#:` comments hold most of the rest, for a developer and not a reader.
- **Inherited fields.** `rx.MagneticTrajectory` and `rx.QPATrajectory` inherit theirs from `rx.Trajectory`. Decide
  whether the renderer reads the base's section or links to it, before writing them.
- **Fields `rietx.help` owns** are linked and never restated. `FIELD_PATHS` and `FIELD_ARMS` in
  `docs/reference_pages.py` hold the links. `rx.TOFSource` and the indexing controls (`SEARCH_FIELD_HELP`) need a row.
- **The mistake to expect.** Review found six of WP-2027's entries that gave only some of the reasons for an empty
  value. Read every early return of the function that fills the model before writing what `None` means.

## Non-goals

- The skill's index, which carries no field descriptions (WP-2027).
- Fixing a field found wrong on the way. It goes to the WP that owns it.

## Tasks

- [x] Cut the three pages that will not fit, before the text goes in
- [x] Decide how an inherited field is shown: its base's entry, in place on the subclass
- [ ] `api-techniques.md` and `api-files-magnetic.md`: 27 models, 282 fields
- [ ] The types pages, A to L: 54 models, 448 fields
- [ ] The types pages, M to Z: 74 models, 642 fields
- [ ] Move the 38 `Field(description=...)` strings
- [ ] Delete `docs/undescribed_fields.py` and its half of the gate

## Acceptance

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_reference_pages.py tests/test_manual.py tests/test_manual_api.py tests/test_help.py tests/test_schemas.py
.venv/bin/python -m sphinx -W -q -b html docs/docs docs/docs/_build/html
.venv/bin/python docs/skill/make_api_index.py --check
.venv/bin/python -m ruff check src tests examples
```

## References

- numpydoc, *Style guide* § Attributes, numpydoc.readthedocs.io/en/latest/format.html.

## Handover log

- **2026-12-28** — created at WP-2027's close, which its Goal asked for. No open WP owns field descriptions.
