# WP-2215 — the frame at `/next`

Review pictures for `../2215-the-frame.md`. Each shows the whole window of the rebuilt
page at 1440 × 900, one device pixel per CSS pixel, in light and in dark. The matching
prototype pictures stay outside the repository; the pull request names where they are.

- `next-main-*.png`: the `fap` example project open, both side panels showing, the
  console hidden.
- `next-console-*.png`: the console shown from the status bar's button.
- `next-wfmenu-*.png`: the workflow menu open from the top bar.
- `next-filemenu-*.png`: the File menu open from the project name.
- `next-settings-*.png`: Settings, opened from the cog.
- `next-palette-*.png`: the command palette, opened with ⌘K.
- `next-keys-*.png`: the list of keys, opened with `?`.
- `next-start-*.png`: the start screen, with no project open.
- `next-newproject-*.png`: New project, opened from the start screen.

Taken 2026-11-11 on macOS (arm64) with the cached chromium, against the dist this branch
commits, with `RIETX_STATE_DIR` pointed at a temporary directory. Every menu and dialog
was opened by a real click or key press. Retaken the same day after the review, with the
page's own fonts loaded before each shot: Instrument Sans for words, IBM Plex Mono for keys
and code, and IBM Plex Sans for the Greek in New project's `Cu Kα1/Kα2`. The panes are empty because their contents are
the later pieces' work (WP-2214, R2 to R4).

## No open question

This page asks nothing. [WP-2215](../2215-the-frame.md) is closed, and its handover log says what the pictures were for.

<details>
<summary>Every picture in this folder</summary>

| Light | Dark |
|---|---|
| `next-console`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2215-screenshots/next-console-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2215-screenshots/next-console-dark.png" width="420"> |
| `next-filemenu`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2215-screenshots/next-filemenu-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2215-screenshots/next-filemenu-dark.png" width="420"> |
| `next-keys`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2215-screenshots/next-keys-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2215-screenshots/next-keys-dark.png" width="420"> |
| `next-main`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2215-screenshots/next-main-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2215-screenshots/next-main-dark.png" width="420"> |
| `next-newproject`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2215-screenshots/next-newproject-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2215-screenshots/next-newproject-dark.png" width="420"> |
| `next-palette`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2215-screenshots/next-palette-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2215-screenshots/next-palette-dark.png" width="420"> |
| `next-settings`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2215-screenshots/next-settings-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2215-screenshots/next-settings-dark.png" width="420"> |
| `next-start`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2215-screenshots/next-start-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2215-screenshots/next-start-dark.png" width="420"> |
| `next-wfmenu`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2215-screenshots/next-wfmenu-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2215-screenshots/next-wfmenu-dark.png" width="420"> |

</details>
