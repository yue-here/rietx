# WP-2389 — the run controls: what Refine runs, the plan in the text, and what a run leaves on screen

Milestone: gui-overhaul · Status: ✅ 2026-12-19 — Together or Staged, the plan as comments, and a last-run line; Yue approved the screens and the words; PR #2379
Depends on: —

## Goal

The action bar's Refine choice reads "Together" or "Staged (<plan name>)". The Text tab shows no live plan while the first is chosen. A run is answered on screen however fast it was.

## Context

### Yue's words (2026-12-19), verbatim

> "For the refine toggle, the options should be standard and staged, and then for staged in
> brackets, the name of the stage. Of course, take into account what happens if people save
> their own stage with a really long name."

> "In the text mode, my expectation would kind of be that if we switch to the none stage plan,
> the plan would disappear or be commented out or something."

> "sometimes when you do a refinement cycle, it's so fast that there's no visible feedback. the
> cycle text in the console appears and disappears before it's noticeable. What is the best
> practice here for informing the user that something has happened?"

"The name of the stage" is read as the name of the selected plan. His words replace two of his
earlier ones, WP-2227 § Rulings 4 ("Staged plan, 6 stages") and 6 ("As ticked"), amended there.

### Rulings, on the screens (Yue, 2026-12-19, through the shift's coordinator), verbatim

> "go with your leans, except renaming as ticked to standard. I don't want to change all of the
> other names. Can we say something like "together" or classic? come up with some ideas"

What it settles:

1. "Staged (<plan name>)", the plan as comments, the last-run line, and no marks on the moved
   values in the Parameters tab all stand as built.
2. The built-in plans keep their titles ("Standard (profile only)" and the two beside it). The
   first build had retitled them so "Standard" could name the choice.
3. The first choice is not "Standard". Shown a list of words the same day, he picked "Together".
   It is final. It is written once for the page (`gui/src/lib/refine.ts`) and once for the document
   (`textdoc.py:TICKED_WORD`), held equal by a test. The manual and `gui/STYLE.md` state it too.

### What was measured before the change

On the fluorapatite example, at 1440 px, the status bar's words for a repeated refine were on
screen for about 135 ms (Staged) and 180 to 200 ms (As ticked), then the bar was empty. The run
itself took 0.16 to 0.21 s. A repeated refine of a converged model makes one residual evaluation
and moves no value: the largest shift over esd is exactly 0.0, on fluorapatite and on NAC. So
"no value changed" is an equality test and needs no threshold.

### Practice: feedback for a run too fast to see

Read on 2026-12-19 unless marked recall.

- Response-time limits are 0.1 s (feels instant), 1 s (flow of thought) and 10 s (attention)
  (Nielsen, nngroup.com/articles/response-times-3-important-limits). An animation shown for under
  1 s distracts, and people worry about what flashed (nngroup.com/articles/progress-indicators).
- Android's `ContentLoadingProgressBar` holds a bar at least 500 ms once shown. VS Code's status
  bar holds progress 150 ms. Carbon holds a success state 1.5 s.
- clig.dev: "If you change state, tell the user." WCAG 2.2 SC 4.1.3 wants results, waiting and
  progress exposed to a screen reader; SC 2.2.1 allows a vanishing message only where the
  information stays available elsewhere.
- VS Code keeps a tick and the last run's duration beside a finished task or test run. JupyterLab
  turns `[*]` into the cell's count.
- GSAS-II titles its closing dialog "Refinement results, Rw=…" with the maximum shift/sigma, and
  its table says "(no parameter changes to display)" when nothing moved (GSASIIdataGUI.py,
  GSASIIctrlGUI.py). FullProf stops when every shift is under a set fraction of its esd.
  Profex marks a running and a finished job by a colour in its plot margin.

So: hold the running state briefly, then leave a result that stays. Shift over esd is the number
the field's programs already end a job on.

### Practice: a section that is switched off

- TOPAS comments it (`'`, `/* */`), or wraps it in `#ifdef` or `if 0 { … }`, which its manual
  calls equivalent to a block comment; `!name` fixes a parameter in place.
- FullProf's `.pcr` comments are not saved when the program rewrites the file. GSAS-II keeps a
  phase's parameters behind a `Use` tick box.
- `sshd_config` and `postgresql.conf` ship their unused settings as comments. VS Code's settings
  migration once deleted a commented-out setting (its issue 211151), which is the risk of a
  program that rewrites a file people comment in.
- No source was found that argues comment, delete or off-flag against each other.

### The three designs for the plan block while no plan will run

| | Absent | Written as comments | Present, with an off line |
|---|---|---|---|
| What Apply does with it | an absent block means no plan | reads `plan none` and no stage | must skip live-looking stages |
| Survives off and on | in the project only | in the project, and on screen | yes |
| On from the text alone | only by typing a whole plan | uncomment, `⌘/` | change one word |
| What an outside agent concludes | there is no plan | no plan runs, and one is kept | stages that look live and are not |
| Grammar or stored format | none | none: `plan none` and `#` exist | a new keyword, or a new meaning for one |

Comments win. The stages read as switched off with no rule to learn, the plan is one keystroke
from running, and neither `FORMAT_VERSION` nor the grammar moves. An absent block loses the plan
from the document, and an off line leaves stages that look live. The other two readings still
work when typed: `plan none` over live stages is off, and a deleted block is off.

## Settled

Settled by Claude on 2026-12-19, on the measurements and the practice above, and then shown to
Yue (§ Rulings, on the screens).

1. **The plan is written as comments under `plan none`.** Grounds: the table. Alternative: the
   block absent, the other half of his sentence.
2. **The choice is kept in `project.json` as `ui.refine`**, an open dict of view choices
   (WP-1044), so the server can render the block. Absent means Staged. It was the session's
   before. Alternative: a typed field, which changes the stored format.
3. **The last-run line gives the largest shift in esd**, the figure GSAS-II shows and FullProf
   stops on, in place of a count of changed values, which is nearly always all of them.
4. **A run's words are held 500 ms**, Android's figure. Nothing waits for them.
5. **"Cycles" counts the solver's steps**: residual evaluations less each stage's first, which is
   the start itself. Alternative: evaluations, a word the field does not use.
6. **A title's own brackets become a comma inside the choice's**, as in "Staged (Standard, profile
   only)", so the button closes one bracket. The title is unchanged everywhere else.
7. **The stored value is `ticked` and the stage's name stays `cycle`**, so a change of word touches
   no project and no history node.

## Non-goals

- Marking the values a run moved in the Parameters tab. Drawn as an option and declined by Yue.
- A verdict on a run. A threshold calling a fit better or worse is a trigger
  (`docs/rulings.md` § Triggers).
- The API's own names: `mccusker_default`, `Project.fit`, `Project.run_stage`.

## Tasks

- [x] The toggle: two words, the plan's name cut inside its brackets, the row unmoved
- [x] The text: the plan as comments while none will run, and the text moving the toggle
- [x] The feedback: the words held, the last-run line, its failed, stopped and unchanged forms
- [x] Two answers drawn over a newer frame (§ Handover log)
- [x] Tests, the manual, `gui/STYLE.md`, WP-2227's two rulings amended
- [x] Skill: none. The GUI's choice is not on an agent's surface, and `plan none` is read as before
- [x] Yue's look at the screens (§ Rulings, on the screens)
- [x] Yue's word for the first choice, "Together", in its two constants, the manual and
      `gui/STYLE.md`

## Acceptance

`.venv/bin/python -m pytest tests/test_gui_refine_browser.py tests/test_textdoc.py` with
playwright installed, and `npm --prefix gui test`. Yue approved the screens and the words on 2026-12-19.

## Handover log

### 2026-12-19 — built and approved (PR #2379)

The Refine choice now reads "Together" or "Staged", with the plan's name in brackets, and a long
name is cut without moving the row. With the first chosen the Text tab shows the plan as comments,
and uncommenting it there moves the choice back to Staged. A refine that ends in a fifth of a
second is now seen: its words stay up half a second, and the status bar then keeps a line saying
what the run did, or that no value changed, until the next one. No stored format changed.

*Done.*
- `gui/session.py`: `run.moves` on the run frame (`rwp_before`, `n_free`, `n_moved`,
  `max_shift`, `cycles`, `intensities`). A checkout clears the run record, since the model is no
  longer the one the run left.
- `gui/textdoc.py`: `refine_choice`, `Delta.refine`, and the block as comments under `plan none`.
  A project with no plan used to render `plan none`; it now renders the plan a run would use.
- `gui/src/next`: `lastrun.ts` words the line, `ActionBar.svelte` draws the choice, and
  `Frame.svelte` owns the hold and the saving. `lib/sync.ts:withPlanOf` swaps the plan block and
  keeps an edit elsewhere in the text.
- History labels a run of the first choice with its word. The stage's stored name stays `cycle`.

*Two defects found on the way, both older than this WP and fixed here.* A run that ended before
its route answered was reported by the stream first. The answer, which says `running`, was then
drawn over it, and the window stayed busy until another event. The same happened on Stop.

*Review.* `/code-review high --fix` found eight defects and fixed them in the second commit. The
two that would have shown a wrong sentence: a run that moved only atom positions was said to have
changed nothing, because a position's parameter is a step that reads zero on both sides of a run;
and a Pawley run with nothing ticked was said to have refined nothing. Two of its fixes have no
test of their own: a second run request refused before the model is read, and a choice pressed
during a run over typed text.

*Measured* (macOS arm64, `[dev]` with playwright): 1174 vitest
and svelte-check clean. 781 passed, 1 skipped and 1 failed over `tests/test_gui_*.py`, the text,
docs-consistency, portability and manual-API tests. Ruff, vale and the `-W` manual build are clean.
The full suite is CI's run on the pushed head, not a local one.

*The one failure* is row 244 in the `keys` section of `tests/test_gui_inventory_browser.py`, where a
help box did not open within 5 s. It passes alone. Main's copy failed on the same row once in 8 runs
under ten busy processes, so it is older than this WP, and its cause is not found. Row 235 also
failed once here. The likely cause was the new wait in that file, which returned before the server held the run, so the `⌘.`
after it could stop nothing. It now waits for Stop to be enabled, and the section passed 8 of 8
under the same load.

*The combined page.* The branch then took in WP-2387 (#2377) and WP-2388 (#2378) as plain merges,
so this pull request carries all three. On that tree: 1188 vitest; 1006 passed and 2 skipped over
`tests/test_gui_*.py` and the text, docs, manual, portability and workflow-hook tests, row 244
included. One test still pressed the old `As ticked` button, and presses `Together` now.

*Gotchas.* CI runs no GUI browser test, so run `tests/test_gui_refine_browser.py` by hand. `npm
--prefix gui run build` needs the venv's `bin` first on the PATH. The choice is kept with the
project now, so a browser test that shares a server sets it back.

**Next:** nothing is left in this work package. Yue approved the screens and the words, so the
pull request merges on green.
