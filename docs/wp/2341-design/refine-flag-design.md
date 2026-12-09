# Who decides whether a parameter refines: map, survey and options

Written 2026-12-06 for a planning session with Yue. Nothing here has landed. Code citations are to
`main` at `6cb85ea3e` unless marked #2041 (PR #2041's head `280d70263`, before its GUI commits).

## How this came up

PR #2041 (WP-2335) makes `Refinement.set_vary(path, False)` hold the path through every later
plan. Yue had ruled that a parameter fixed by a user, a human or an agent, must not be freed
later. Reviewing the PR, Yue wrote: "I don't like the direction this whole thing is going in. It
feels like we're adding a lot of nuance into this function which will confuse agentic callers.
If we take a step back and look at the architecture, is there a way to make this more
clear-cut?"

Two agents then worked in parallel. One read the code and mapped every way a parameter can be
kept from moving. The other surveyed what TOPAS, GSAS-II, FullProf, MAUD, HighScore Plus and
BGMN do. This document is their two reports, checked and joined.

Rulings already made, which any design must honour:

- A parameter fixed by a user is never freed later by the package (Yue, 2026-12-05, on WP-2335).
- Loading an instrument calibration holds its terms (Yue, 2026-12-06, #2041 Q3).
- A hold is drawn as a padlock, following Figma, Photoshop and Excel (Yue, 2026-12-06, #2041 Q1).
  A held value stays editable by hand (settled by Claude under that ruling).

## The map: why a parameter does not move today

Eleven separate reasons decide whether a row refines in a stage.

| # | Reason | Who sets it | How long it lasts | Where | Does `parameters()` say why? |
|---|---|---|---|---|---|
| 1 | Locked: space group, rigid body, derived row, emission line 0's weight | the model's structure | while the model is unchanged | `params/vector.py:424`, `:1530-1538` | yes, "structurally fixed" |
| 2 | Tied, by symmetry or by the user's `tie` | table build, or `tie()` | until `untie` | `vector.py:423`; `refine.py` `_ties` | yes, "tied: = ..." |
| 3 | Fixed by the intensity mode (Le Bail and Pawley fix atoms, scale, texture) | the mode | every stage | `refine.py:379`, `:5722-5738` | yes, `mode_fixed` |
| 4 | Floating-origin hold | `Phase.floating_origin` | a model property | `vector.py:425-431` | yes |
| 5 | The caller's hold: `hold()`, `Declaration(held=)`, and with #2041 `set_vary(p, False)` | user | until `unhold`; saved as `RefinementState.holds` | `refine.py:4589`; plan globs skip it at `vector.py:4389-4401` | yes |
| 6 | The data cannot see the phase (a package action, WP-1301) | package | one stage | `refine.py:3002-3010`, `:5700-5708` | no; `StageResult.held` and `PHASE_UNCONSTRAINED` say it |
| 7 | The plan's `turn_on` and `turn_off` | plan | one `fit()`; each fit starts with everything fixed | `refine.py:5414`, `:6774-6777`, `:6828` | no. The row reads `vary=False` with an empty `held_because` |
| 8 | The free set (`_free_paths` plus a "declared" bit) | `set_vary`, and every stage through `_record_free_paths` | until the next `fit()` wipes it; `run_stage` continues from it | `refine.py:2994-3001`, `:3830`, `:5442-5458`, `:7510` | as `vary` |
| 9 | The model's own `Parameter.vary` (defaults, file readers, the calibration loader) | model or reader | `fit()` never reads it; other verbs read it until something declares a free set | `schemas/common.py:238`; `refine.py:3639-3653` | as `vary`, until the first declaration |
| 10 | A free wavelength needs a held cell | computed | per call | `vector.py:4351-4380` | yes, `needs_held_cell` |
| 11 | The package's own trial fits (rival fits, profile scans) | package | the trial | #2041's `_set_vary(declare=False)` | not shown |

### A sibling defect found while mapping

The agent measured this on the NAC test data, on a snapshot of `main`. Set the model's
`instrument.zero_shift.vary = True`. `parameters()` reports `vary=True`. A following `run_stage`
that frees only the scale leaves the zero shift unrefined. Call an unrelated
`set_vary("phases.0.scale", True)` first, and the same `run_stage` does refine the zero shift.
So whether a model's flag counts depends on whether some other verb ran before it. The cause is
`_working_table` copying the model's flags into `_free_paths` only before the first declaration
(`refine.py:3648-3653`, `:3830`). The probe script is
`/private/tmp/claude-501/s/198519755609/scratchpad/probe.py`. It is in a scratch directory and
may be cleared.

## The root cause

One flag, `vary`, has two values and four writers: the model and its readers, the user's verbs,
the plan, and the package's trial fits. It has no value meaning "nobody has decided".
`Parameter.vary` defaults to `False`, and WP-1435 counted 38 of 46 rows on LaB6 at that default.
A plan therefore cannot tell a user's fix from a default. So `fit()` takes the whole flag over.
It sets everything to fixed, then frees stage by stage.

Every mechanism added since stores something the flag cannot:

- the "declared" bit, `_free_set_declared`;
- `_user_holds`, with `hold` and `unhold`;
- `RefinementState.holds`, `.free_paths` and `.free_declared` (`schemas/history.py:356`, `:365`, `:388`);
- the `HOLD_BLOCKED_PLAN` warning;
- #2041's split between the public `set_vary` and an internal one.

A second conflation adds to it. `_free_paths` holds both what the user asked for and what the
last stage ran. Under #2041 the result is lopsided. `set_vary(p, False)` now lasts through every
later fit. `set_vary(p, True)` followed by `fit()` is still dropped without a word (WP-2335's
measurement B7).

## The survey: what other programs do

Sources: GSAS-II 5.8.4 source on disk; MAUD 3.07 source on GitHub; the FullProf 8.20 manual and
its shipped instrument files; the TOPAS 5 Technical Reference and User's Manual. HighScore Plus
rests on course slides and recall. BGMN rests on `docs/practice.md` and recall.

| Program | Who marks a parameter refined | Can a strategy free one the user fixed? | A loaded calibration arrives |
|---|---|---|---|
| TOPAS 5 | A name or `@` refines. `!` or a bare number fixes. A macro's code argument does the same (TR §2.1, §11.4.1). | No strategy exists. `quick_refine_remove` drops a parameter for one cycle only. | With the codes written in the INP or PAR file (UM pp. 25-26). |
| GSAS-II 5.8.4 | The refine flag. A Hold outranks a set flag: `Map2Dict` removes held names from the vary list (`GSASIImapvars.py:1973-1974`). | Scripting `set` frees any cleared flag but cannot beat a Hold (`GSASIIscriptable.py:4107`). A sequential run never sets flags. | Every flag `False`, zero and U, V, W, X, Y included (`GSASIIfiles.py:509-519`, `:531`). |
| FullProf 8.20 | A codeword. 0 means fixed. | No run changes a code. `Aut=1` only renumbers. | The instrument resolution file has no codewords, so the instrument part cannot refine. The zero keeps its own codeword in the `.pcr` (manual ll. 3595-3614). |
| MAUD 3.07 | A free flag per parameter. | Yes. The wizard fixes everything, then frees whole categories. A user's fix is freed with its category, the zero among them. Only a bound parameter is spared (`FilePar.java:2340-2431`, `Parameter.java:739-761`, `Instrument.java:766-777`). | With its own flags, until the wizard runs. |
| HighScore Plus | A Refine tick. | Automatic steps switch parameter types on and off. Whether they override an unticked one was not established. | Not checked. |
| BGMN with Profex | A `PARAM=` declaration. | The automatic stages act within the declared set (recall). | The ray-traced instrument function has no refinable width. |

Two programs label why a parameter is not refined. GSAS-II's least-squares dialog marks each
parameter R (refined), C (from a constraint) or F (frozen by the program after leaving its
limits), with a button to release a frozen one (`GSASIIctrlGUI.py:5287-5291`, `:5398`). Each
GSAS-II Hold carries a reason such as "User supplied" or "In rigid body"
(`GSASIImapvars.py:1587-1593`). An unticked flag carries no reason. MAUD stores four states:
manual fixed, manual free, manual bound and automatic bound (`Parameter.java:66-69`). Its wizard
protects the bound states and not the fixed one.

What the survey adds up to:

- In TOPAS, FullProf and GSAS-II the user's mark is the only authority. No step of those
  programs frees a parameter the user fixed. The mark lives in the model or input file.
- GSAS-II and FullProf deliver a loaded calibration fixed. TOPAS delivers it as written.
- MAUD's wizard is the counter-example. It re-frees a loaded zero and does not record that it
  did. rietx behaves like MAUD today.
- No surveyed program has a plan of its own that rewrites user flags. rietx's plan is the
  novelty, and it is where the need for a third value comes from.

The draft section once saved beside this file as `practice-draft.md` is now `docs/practice.md` § Fixed parameters, strategies and loaded calibrations (WP-2341 task A1, 2026-12-09).

## Options

Four things a caller wants to do, used to compare the options:

- I1: fix this parameter for good.
- I2: refine it in the next fit.
- I3: let the plan decide again.
- I4: see why a parameter is not moving.

### (0) Merge #2041 as it is

- I1 is `set_vary(p, False)` or `hold(p)`.
- I2 is `set_vary(p, True)` followed by `run_stage(...)`. A plain `fit()` drops it unless a stage names it.
- I3 is `unhold(p)`, or a literal `set_vary(p, True)`. That makes two spellings with different results.
- I4 reads `held_because`. A row the plan has not reached reads an empty string.

An agent must learn that a literal `True` lifts a hold but a glob skips held rows and warns. It
must also learn that `set_vary("*", False)` now pins everything, so clearing the free set becomes
`set_vary("*", False)` then `unhold("*")`. A model's `vary=False` holds nothing. No format change.
The work is done.

### (A) A three-valued user setting on the refinement session

The `Refinement` keeps a per-path setting with three values: fixed, free, or plan decides (the
default). It replaces `_user_holds`. User verbs write only this setting. A plan's `turn_on` and
`turn_off` act only on rows left to the plan. Symmetry, ties, the mode and the data-visibility
hold outrank everything. `vary` becomes a computed, reported value.

- I1 `set_vary(p, False)`. I2 `set_vary(p, True)`, refined in every later fit. I3 `set_vary(p, None)`.
- A glob and a literal behave the same, and the later call wins. The call warns when it moves a
  row from fixed to free. That warning guards issue #211's certified-cell case.
- I4 gets a field naming who decided: symmetry, tie, mode, you, or the plan. A plan row says
  which stage frees it, computed by the existing `would_free` (`vector.py:4403`).
- Stored format: `RefinementState` gains the setting. Old `holds` read as fixed. Old fits replay unchanged.
- What breaks: `set_vary(p, True)` followed by `fit()` now refines p. The clear-the-free-set idiom changes.
- Weak point: a decision that arrives inside a model needs a second carrier. A calibration, a
  series pattern and an imported TOPAS `!` are all such decisions. `Declaration` would grow
  `fixed=` and `free=`.
- Size: about one work package.

### (D) The same three values, stored on the model

`Parameter.vary` becomes `bool | None`, default `None`.

- The calls are the same as A. Writing `instrument.zero_shift.vary = False` on a model also means fixed for good.
- One field replaces `_user_holds`, `RefinementState.holds`, the declared bit and `Declaration(held=)`.
- A loaded calibration writes `False`, so the Q3 ruling needs no mechanism of its own. A TOPAS `!` maps to `False`.
- If a series' `carry` copies whole parameters, a fix crosses pattern boundaries without help. Today holds stop at pattern 1. Whether `carry` copies the flag was not checked.
- JSON stores `null`, so the three values survive a save and reopen.
- Stored format: a change on every model. Old flags migrate to `None` and old holds to `False`.
  That reproduces every old fit, because `fit()` never read model flags (`refine.py:5414`).
- Work: about 30 defaults in `src` set `vary=True` (for example `schemas/instrument.py:1804`) and
  must become `None`. Every reader must choose a value per flag. `joint.py` has its own `vary`
  rule. Tests set `vary=True` in 293 places, mostly table-level tests where `True` still means free.
- Size: two or three work packages.

### Dropped

- Plans that add and never remove, keeping two values. A default `False` still cannot be told
  from a fix, so I1 still needs a hold. A second `fit()` would also start from everything the
  first fit freed, which defeats staging. Once the user's word is separated from the plan's
  state, it becomes A.
- A warning when a plan re-frees a user's fix. It still needs the missing third value, and Rule 4
  asks for an action, not a message.

## Leans so far

The architecture agent leans to D, with A as the smaller fallback. Claude's lean is the same.
Neither is a clear call.

The crux is whether "I fixed this" belongs to the model or to one session. Every case that has
needed a second carrier so far arrived with a model: a calibration, a series pattern, a TOPAS
file. In TOPAS, GSAS-II and FullProf the flag lives in the model file. A loses there. D loses on
cost: it changes the stored format of every model. That stays cheap only because rietx has few
users, all in direct contact.

Evidence that would move the lean to A: `carry` or the readers cannot take the third value
without a rule of their own, or Yue wants GSAS-II's separate Hold layer, where no broad free can
ever lift a fix.

## Questions for the planning session

1. Where the user's decision lives: the model (D) or the session (A).
2. Whether `None` is the right spelling of "the plan decides" in the public API, or whether the
   third value needs a name. An agent reading `vary=None` may take it for "unknown".
3. Whether a parameter the user sets free refines from the plan's first stage, as in TOPAS and
   GSAS-II, or joins at the stage the plan would have freed it.
4. Whether `hold` and `unhold` retire with a refusal that names `set_vary`, or stay as aliases.
5. Whether a broad glob may lift a fix (A and D say the later call wins and warns), or a fix can
   only be lifted by naming the path (GSAS-II's Hold).
6. How the GUI draws three states. Today a row is a tick box or a padlock. "Left to the plan"
   needs its own mark, and that is a visual question for Yue.
7. What each file reader writes: which instrument and structure readers deliver `False`, and which `None`.
8. What happens to #2041. Its GUI commits (padlock tooltip, header dash, header press rule) carry
   over to either A or D. Its backend would be replaced. Options: close it and start the new WP
   from its branch, or merge it as a stopgap. `hold()` on `main` already protects a certified
   cell, so nothing is urgent.

## Where things are

- PR #2041, branch `wp2335-set-vary-measure`, head `67058625a`: open and held. Claim `wp-2335` is
  held by the 2026-12-05 shift.
- This write-up and the practice draft: `docs/wp/2335-design/` on #2041's branch, committed for
  discussion only. They are not on `main`.
- GUI screenshots after the padlock work: maintainer-local, `~/.cache/ghostshift/rietx/wp-2335/q1-shots-after/`.
- WP-2335's file on the branch records the Q1 ruling. The Q3 ruling and this design question
  are not yet in any project file.
