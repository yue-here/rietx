# WP-2006: the New project dialog, second round

Screenshots of `/next`, taken 2026-12-09 in Chrome for Testing at 2×. The pattern is one of
three 11-BM patterns from GSAS-II's sequential-refinement tutorial, read from a zip. The
instrument pictures use a Rigaku lab file. The first round's preview was a straight line
because its test file has three points a scan.

## What to decide

**Does the dialog now look right?** Your answers of 2026-12-09 are built: the dropdown stays,
and each scan's entry gives its range and step. The other changes follow your comments:

- The pattern's facts are four labelled values. The reader's name moved under "How the file
  was read".
- The Phases text is "Optional".
- Each row's label sits on the same baseline as the first line beside it. Before, the labels
  sat 0, 2.5, 2.6 and 5.5 px off.
- The dialog has no centre dots.
- The dropdowns use the text font. Typed values and file names stay in the code font.
- The instrument note read "its anode and wavelength agreeing → CuKa". It now says what the
  header gives, and that the geometry is assumed.

| A scan chosen | No scan chosen |
| --- | --- |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2006-screenshots/light-chosen.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2006-screenshots/light-unchosen.png" width="420"> |

| The instrument form open |
| --- |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2006-screenshots/light-form.png" width="420"> |

<details>
<summary>The dark theme</summary>

| A scan chosen | No scan chosen |
| --- | --- |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2006-screenshots/dark-chosen.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2006-screenshots/dark-unchosen.png" width="420"> |

| The instrument form open |
| --- |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2006-screenshots/dark-form.png" width="420"> |

</details>
