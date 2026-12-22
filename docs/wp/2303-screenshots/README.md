<!--
The review page for WP-2303. Pictures from ~/.cache/ghostshift/rietx/gui-visual/2117/shots.py:
the rebuilt page at /next, 1440 x 900, console crops at 2x, whole windows at 1x.
-->
# WP-2303 — a glob that matches nothing, as the console shows it

Review pictures for `../2303-a-glob-that-matches-nothing-says-so.md`. Each picture is the
rebuilt page at `/next` in a 1440 × 900 window, from this branch at b674f9175, after
`main` was merged in. The project is synthetic: a LaB6 pattern drawn by the tests' own
simulator, with no fit run yet. The steps are real clicks and keys. Open the Series
workflow, open the console, open "More settings", and type `phases.0.cel.* instrument.*`
into "Carried over". The first pattern has a typo (`cel` for `cell`), so the server answers
that it matches nothing, and the console prints that sentence. The console's string naming
the project's temporary folder is shortened in place to `"…/shots.rex"`, so it keeps its
colour.

## What to decide

Ruled 2026-12-12: A stays, the warning line in the muted ink. The maintainer: "A".

1. **How should the console draw a warning about a glob that matches nothing?** When a
   pattern typed into the GUI (a carry list, a free/fix or hold glob) matches no parameter,
   the server now says so, and the console prints the sentence as a `warning: …` line
   under the calls. Before this branch the sentence reached only the server's terminal,
   which a GUI user never sees. The wording is settled. The question is only its look.
   - A: the line is drawn like a call's answer, in the muted ink. This is how the console
     already draws a server's refusal (`refused: …`). A is built on this branch.
   - B: the line is a new kind of console line, `warning`, drawn in the warning ink
     (`--warn`, the ink other panes give a note's "Warning."). B was drawn for
     this picture by restyling the line in the browser. It is not on the branch.

   A keeps the console to the inks it has and reads the warning as one more answer. B makes
   a typo stand out among many calls, at the cost of one more ink, and a refusal would then
   stay muted while a milder warning is coloured. Lean: A, because a refusal is the
   stronger message and is muted today, so colouring only the warning would invert their
   weight. Choosing B adds `warning` to the console's line kinds, draws it in
   `gui/src/next/Console.svelte`, and rebuilds the dist.

   | A, as built | B |
   |---|---|
   | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2303-screenshots/q1-a-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2303-screenshots/q1-b-light.png" width="420"> |

<details>
<summary>Dark theme and whole windows</summary>

Each whole window boxes the region its crop shows.

| A | B |
|---|---|
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2303-screenshots/q1-a-dark.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2303-screenshots/q1-b-dark.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2303-screenshots/window-a-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2303-screenshots/window-b-light.png" width="420"> |

</details>
