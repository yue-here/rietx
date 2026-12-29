# WP-2433 — a series among the example projects

Milestone: gui-overhaul · Status: 🔄 2026-12-29 — the CuCr₂O₄ temperature ramp opens from the start screen as a series, ready to run
Depends on: 2376 (a series saved with its project); 2301 (the preset a series runs); 1986 (files downloaded on first use)

## Goal

The start screen and `list_examples()` offer a series of patterns. It opens with every pattern,
its temperature, both phases and the instrument in place, so the next click is Run.

## Context

### What the maintainer said

Yue, 2026-12-28: "should have a series dataset in the example gallery, come up with some options".
Yue picked option A, the CuCr₂O₄ temperature ramp measured at 11-BM.

### The data

`tests/data/seqrefine_cucr2o4/`: 17 APS 11-BM patterns from 6.778 to 288.7 K, one GSAS instrument
file (λ = 0.413263 Å) and two starting CIFs, 7.14 MB. Provenance, the per-file table and the
reference values are in `tests/data/README.md` § WP-2003 series family B. The structure changes
near 130 K, from tetragonal `I4₁/amd` when warm to orthorhombic `Fddd` when cold, and the specimen
holds 1.1 wt % CuO (Suchomel *et al.* 2012).

**Licence.** The GSAS-II Open Source License permits "use and redistribution, with or without
modification" where the notice goes along. The files stay in this repository. A user's machine
downloads them from it, with the notice, and the project keeps a copy of the notice.

### Seams

- `rietx.examples.SERIES` declares a series example. `viz.compare.STANDARDS` holds one pattern
  an entry, so a series does not fit there.
- `rietx.examples.fetch` downloads (WP-1986). `REMOTE_COMMIT` moved to a commit that holds the
  ramp and the notice. The two older files have the same bytes there.
- `rietx.gui.series_store` already saves a series in a project's `series/` folder (WP-2376), so
  the build writes that folder and no stored format changed.
- **Tier.** Nothing here reads data or decides for a fit, so no row joins `rietx._audit`.

### What was measured

2026-12-29, the whole series as the window runs it (17 patterns, forward, each warm from the
last), Windows 11, Ryzen 9 3900X, `[dev]` venv, one run each beside another session's tests.

| Preset | Seconds | b − c at 6.8 K (Å) | b − c at 111 K | b − c at 123 K | b − c at 289 K |
|---|---|---|---|---|---|
| `mccusker_default` | 23 | 0.0088 | 0.0057 | 0.0048 | 0.0027 |
| `series_sample_refine` | 30 | 0.0056 | 0.0017 | −0.00002 | −0.00001 |

The published cell at 10 K has its two longer axes 0.0075 Å apart, and they are equal in truth
above about 130 K. The default preset frees no width for the specimen, so it fits the missing
width as a split that never closes.

### Settled by Claude

1. **The example stores the `series_sample_refine` preset.** The maintainer ruled on 2026-12-23
   that an example stores no plan, because the window then called it "this project's plan". A
   stored preset is shown by its own name, so that reason does not apply here. The
   alternative, the default preset, never closes b and c.
2. **The project's own pattern is the coldest one**, where the series starts and where the
   tutorial's models were made. The alternative is the warmest.
3. **Oxygen starts at a Biso of 0.3 Å²**, the value `tests/test_series_preset_ramp.py` uses.
   The tutorial's CIF states a negative Uiso, −0.004 Å².
4. **The temperature axis is labelled `Temperature (K)`**, the words the window uses when it
   reads temperatures from file headers.

## Non-goals

- No new stored format, and no second series example.
- The data does not enter the wheel.

## Tasks

- [x] The example's declaration, its build and the downloads
- [x] Tests: listed, ready to run, offline message, hashes
- [x] Manual lines, the licence record, the rulebook line
- [x] Pictures of the start screen, the Series page and the finished run, looked at

## Acceptance

`.venv/bin/python -m pytest tests/test_example_projects.py`

## Handover log
