# WP-2410 — icons where they buy room, and one tooltip for every control

Milestone: agent-access · Status: ✅ 2026-12-21 — both rounds landed (PR #2451)
Depends on: 2409 soft (the short window's one pane, and the status bar's named proposal)

## Goal

Every button, menu and disclosure in the window says what it does after a short hover, or at once
on keyboard focus, with its shortcut. The status bar never cuts a count mid-word. A narrow window
reaches every tab from one column of icons, and gives the height of two tab strips back to the
plot and the panel.

## Context

**Source.** The maintainer, 2026-12-21, after WP-2409's pictures: "both claude desktop and vs code
use icons without labels extensively. make your argument again. I think we should revisit it. for
tabs, "findings", the console button, vertical mode". Then, on the argument below: "Agree with your
points about the icons. I do think everything needs a tooltip. That seems to be standard on VS Code,
for example. It appears after a short hover. The tooltip should also contain the keyboard shortcuts.
One tension I see is that the interactive mode sliders actually look like the parameter icon, which
is commonly used. This isn't a rule, just a comment. Anyway, first think a bit more about the best
way to implement the plan, then implement for the whole interface."

**What was measured** (main at e691aedab, chromium, 2026-12-21):

- The status bar at 800 px cut "2 findings" to "indi". With a longer proposal title it cut the
  whole count, and it crushed the Console button's icon. Nothing reserved room for either.
- The graph tabs' words end at 341 px and the model tabs' at 394 px. Both fit at a 500 px window,
  so icons on a horizontal strip buy nothing.
- One icon column in place of the two strips, at 800 × 1135: the plot goes from 296 to 332 px
  tall for 44 px of width.

**Practice.** VS Code (source read 2026-12-21): the Activity Bar is icons; panel and secondary side
bar tabs are words by default, with `workbench.panel.showLabels` to change it; the problems count
is an icon and a number for errors and for warnings. `workbench.hover.delay` is 500 ms, and
1500 ms on a Mac to match the native tooltip. Fluent's NavigationView shows icons alone from 641 to
1007 px and words from 1008. WCAG 2.2 § 1.4.13: a tooltip is dismissed by Esc, and stays while
the pointer is on it. Nielsen Norman Group (2014) advises a label on every icon, from observed
cases and with nothing on frequent users.

## Design

1. **`title` stays where a tooltip is written, and one layer draws it** (`next/Tooltip.svelte`,
   mounted once). Every tooltip in the window was already a `title`. The browser's own drawing of
   it is slow, unstyled, and never appears on keyboard focus, which `gui/STYLE.md` asked for. The
   layer blanks the `title` of the control it is showing and puts it back after. A control the
   layer gets no event from keeps the browser's own, so nothing loses its words. The alternative, a
   component or an action at each of 340 controls, changes every call site for the same result.
2. **A shortcut is written once**, in `lib/keys.ts`, and read by the tooltip, the palette and the
   `?` list. A tooltip's last line is its shortcut.
3. **A test holds the coverage**: a `<button>`, `<select>` or `<summary>` with no `title` fails.
   Menu rows are exempt, since a row draws its own shortcut and is itself words on a floating layer.
4. **The icons** are one table (`lib/icons.ts`). Interactive took the sliders, since the tab is
   sliders, until the maintainer picked an S-curve with a handle (2026-12-21); Parameters is a
   table of rows, which its panel is.
5. **The rail** (`next/Rail.svelte`) replaces the two strips while the frame is stacked. A side by
   side window keeps its words. *(Extended 2026-12-21, item 7: with the icons beside them.)* A workflow's steps stay a strip over its panel, as ruled
   2026-11-07, and wrap to a second row where one is too narrow.
6. **The window's least width stays 382 px.** The graph strip set it and has left for the rail, so
   every tab, step and bar was measured again beside the rail (chromium, 420 to 360 px, three
   densities): the History strip runs out first, at 360 px.

7. **The second round** (the maintainer, 2026-12-21, having tried the build: "Icons look good. I think
   peaks doesn't need the vertical line inside it. I'd like the icons to be kept next to the
   horizontal tabs in landscape mode so that people can get used to them. One expected behavior, I
   think, is that if you click the icon in portrait mode and the screen is already showing, can it
   deselect and collapse that panel? I'm curious about your idea of the curve with the handle. Can
   you show me?" and "Try to get standard keyboard shortcuts that people would expect. At the very
   least for the tabs").
   - The icons stand beside the words while the strip has room for all of them, measured in the page
     (`lib/tabstrip.ts`). No floor moved, so no window stacks earlier.
   - A click on the rail's current icon hides its panel. A tab in a wide strip does not, as asked.
   - The keys, from the programs' source and docs read 2026-12-21:

     | Job | Key | Who has it |
     |---|---|---|
     | A tab by its place | ⌃1 to ⌃9, Alt+1 to Alt+9 off a Mac | VS Code (`editorCommands.ts`); JupyterLab has Alt+1 to Alt+0 for its side tabs |
     | Console, History, Report | the same with ⇧ | JupyterLab, Alt+Shift+number, its second set of side tabs |
     | Hide the graphs, hide the model | ⌘B, ⌥⌘B | VS Code's two side bars; JupyterLab has ⌘B for its left |
     | Hide the bottom panel | ⌘J, kept | VS Code |
     | Along a focused strip | arrows, Home, End | WAI-ARIA Authoring Practices, Tabs |
     | Redo off a Mac | Ctrl+Y, beside Ctrl+Shift+Z | Windows |

     ⌘1 and ⌘2, which hid the graphs and the model, are given up: they took the browser's own first
     two tabs. On a Mac a held Ctrl no longer counts as ⌘, so ⌃K in a text field cuts to the line's
     end again. A bottom tab's key closes the panel when its tab is up, as the findings button does.

Settled by Claude under the maintainer's words above, `gui/STYLE.md` and VS Code's practice, each
checked blind on 2026-12-21: one drawing layer over `title`; 500 ms on every platform, since the
1500 ms VS Code uses on a Mac matches a native tooltip this one replaces; a tooltip that takes no
pointer events, which departs from WCAG 2.2 SC 1.4.13; a level shown only when it has a count, and
a muted 0 when neither has; words on the bottom panel's tabs. The blind check overturned one
call: a 426 px least width, which broke `gui-overhaul` row 5's 420 px. The sliders on Interactive
go to the maintainer with the pictures.

## Tasks

- [x] `lib/keys.ts`, `lib/icons.ts`, `next/Icon.svelte`
- [x] `next/Tooltip.svelte` and its browser test, in chromium and firefox
- [x] A tooltip on every control, and the test that holds it
- [x] The status bar: the console icon, the findings as symbols and counts, the run line gives way
- [x] The rail, and the short window's threshold without the strips
- [x] `gui/STYLE.md`, the manual, pictures for the maintainer
- [x] The second round: the Peaks icon, icons beside the wide strips' words, a second click hides,
      the tabs' keys
- [x] The maintainer's pick of the Interactive icon, and the manual's screenshots retaken

## Non-goals

Redrawing the icons other panels already have.

## Acceptance

```sh
npm --prefix gui test && npm --prefix gui run check
.venv/bin/python -m pytest tests/test_gui_tooltip_browser.py tests/test_gui_layout_browser.py tests/test_gui_agent_browser.py
```

## Handover log

- **2026-12-21** (the close) — The maintainer picked the S-curve with a handle for Interactive, and
  kept the other two choices as built: a strip too narrow for both keeps its words, and hiding the
  last panel brings the other back. The manual's 30 screenshots show the new window.
  *Measured* (arm64 Mac, py3.12, `[dev]`): the tooltip, layout, inventory, GUI manual and style tests,
  87 passed and 10 skipped in chromium. The tooltip file's 10 Firefox cases pass, and 9 of 10 on
  WebKit, where a plain Tab skips buttons as Safari's does. Vitest 1254 passed.
  *Gotchas*: Playwright drives only the Firefox build it was released with. The cached
  `firefox-1543` is Playwright 1.63.0's, so `uv pip install --target <dir> playwright==1.63.0` with
  that directory on `PYTHONPATH` runs the cases this venv skips.
  *Next*: nothing here. A series' narrow graphs are WP-2411.
- **2026-12-21** (the second round) — The maintainer tried the build and liked the icons. A wide window
  now shows the same icons beside its tabs' words, so a person knows them before the window is narrow.
  Clicking the current icon in the narrow window hides its panel. Every tab has a key, taken from what
  VS Code and JupyterLab use, and `⌘1` and `⌘2` are the browser's again.
  *Done*: item 7. WP-2409 closed, its item 2 filed as WP-2411.
  *Settled, checked blind*: the tabs' chord, numbers by place, `⌘B` and `⌥⌘B`, and words kept where a
  strip is too narrow for both. A first check had read the picks in `gui/STYLE.md`, so a second was
  given the evidence alone. It agreed on those four. It leaned, as a close call, against a click on the
  last panel showing bringing the other back, and would show the maintainer, so he is asked.
  *Measured* (arm64 Mac, py3.12, `[dev]`, chromium): fast selection 19569 passed, 579 skipped, 31
  xfailed in 14 min, the five new browser cases and their five Firefox skips. Vitest 1254 passed. The
  WP's 11 added tests cost 38 s. The second round's page was not driven in Firefox or Safari.
  *Gotchas*: chromium draws an icon on a whole pixel, so a half-pixel nudge does nothing; a test that
  clicks a rail tab checks it is not the current one first, or it hides the panel. macOS can bind
  `⌃1` to switching desktops, and where a person has, the page never sees the key.
  *Next*: the maintainer's three answers (https://github.com/yue-here/rietx-review/blob/65746732f23c4234598d239129fec8b57c8179fc/2410/README.md and the last panel), then the screenshots, then the merge.
- **2026-12-21** — Every button, field and menu in the window now says what it does after half a
  second's hover, or at once from the keyboard, with its shortcut under it. A narrow window has one
  column of icons in place of two rows of tabs, so the plot is about 36 px taller. The status bar
  counts errors and warnings as a symbol and a number, and no width cuts the count.
  *Done*: all six tasks. *Found on the way and fixed*: a narrow model panel drew a phase's name over
  its space group, and the other workflows' steps ran past the edge below about 500 px.
  *Measured* (arm64 Mac, py3.12, `[dev]`, this branch on main e691aedab, other work on the
  machine): fast selection 19562 passed, 574 skipped, 31 xfailed, 2 failed in 15 min. The two
  failures were prose (a style rule's marker, a manual page 232 characters over its cap), fixed and
  rerun. Vitest 1247 passed. The added browser tests cost 26 s. The tooltip tests also pass in
  Firefox. `test_gui_undo_browser.py` failed once under load, then passed three times alone and in
  the fast run. No library text a reader receives changed.
  *Gotchas*: `next/Tooltip.svelte` blanks the `title` it is showing, so a test reads a title
  before the pointer is there; a `focusout` can arrive inside Svelte's own update, so the layer
  answers it in a microtask (`state_unsafe_mutation` otherwise).
  *Not done*: the manual's committed screenshots still show the old status bar. They are retaken
  once the maintainer has approved the look (`docs/docs/make_screenshots.py`, whose tab click
  needs the strips and so a wide window).
  *Next*: the maintainer tries the build and answers the review page, then the screenshots, then
  the merge.
