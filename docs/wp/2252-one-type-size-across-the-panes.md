# WP-2252 — one type size and weight across the panes

Milestone: gui-overhaul · Status: 🔄 2026-12-03 — the panes no open PR edits are at one size, PR open; the review page waits on the maintainer's look
Depends on: [2211](2211-the-history-table.md)

## Goal

Every pane at `/next` draws its words, numbers, fields and controls at the words' size and
weight, as the History tab does since WP-2211. A pane uses as few type styles as its roles
need, and a guard keeps each finished file there.

## Context

- **The rulings.** The maintainer looked at the History panes on 2026-12-02: "the mixture of
  fonts and emphasis in the details panel is chaotic and makes it hard to parse". The next day:
  "We should strive for consistency on font sizes." WP-2211 § Rulings records both.
- **The rules WP-2211 applied to History.** All text is 14 px. Names and ids are words in the
  text face. Mono is kept for numbers, dot-paths and calls. A heading takes `h3`'s weight, and
  column heads keep the muted ink at the words' weight. Fields and secondary words take the
  page's inks, never the browser's black.
- **The measurement.** WP-2211's handover measured twelve more panes on 2026-12-02, counting
  one combination per family, size, weight, style, ink and case. Its worst were Judge (29 at 5
  sizes), Parameters (23 at 6) and Candidates (18 at 3). Three causes were shared by every pane:
  form fields at 13 px in the browser's black, the step strip's names at medium weight, and the
  13 px bold `?`.
- **Which panes this WP owns.** Open PRs edit Pattern (#1976), Parameters (#1974), the Index and
  Judge steps in `Candidates.svelte` (#1970) and the space-group typesetter (#1971). Those files
  stay as they are here. The shared fixes still reach their panes.
- **The tier of each rule.** None reaches the package. The rules are the GUI's drawing.

## Non-goals

- `Pattern.svelte`, `Params.svelte`, `Candidates.svelte`, `SpaceGroup.svelte` and the space-group
  helpers. Each follows once its open PR merges.
- Today's page at `/`. `app.css` keeps its sizes, and `/next` overrides them in `next.css`.

## Tasks

- [x] The shared causes, in `next.css`: fields at the words' size and ink, with a muted
      placeholder; the icon button at the words' size; the step strip, segmented choices and
      the graphs' title line at the words' size and weight. The `?` loses its bold
      (`HelpBox.svelte`), and the action bar its smaller size (`ActionBar.svelte`).
- [x] Interactive, Plan, Text, Console, the Pick peaks and Fit peaks steps (`Indexing.svelte`)
      and Series follow History's rules.
- [x] The guard: `next/style.test.ts` lowers four files' counts, and holds every finished file at
      the words' size.
- [x] The review page, `2252-screenshots/README.md`.
- [ ] The maintainer's look at the review page.
- [x] Skill: none. The change is the GUI's drawing, not a rule for an agent driving rietx.

## Acceptance

```sh
npm --prefix gui test && npm --prefix gui run check
.venv/bin/python -m pytest tests/test_gui_layout_browser.py tests/test_gui_browser.py
```

## References

- WP-2211's handover of 2026-12-03, which holds the follow-up list and its measurement.
- `gui/STYLE.md` § Type and § Checks.

## Handover log
