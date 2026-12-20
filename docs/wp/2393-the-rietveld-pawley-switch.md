# WP-2393 — the Rietveld/Pawley switch, and the structure it brings back

Milestone: gui-overhaul · Status: ✅ 2026-12-20 — the switch is a word on each phase's title line, and the space group there is clickable too
Depends on: 2321 soft (shipped the field this writes, `Phase.intensities`); 2341 soft (what a refine tick means, which task 3 restores)

## Goal

A person switches a phase between Rietveld and Pawley in the window. Switching back to
Rietveld brings the phase's structure back with its refine ticks, whether the phase went to
Pawley by the switch or by adopting an indexed cell.

## Context

**The request** (Yue, 2026-12-19, in chat): "wp to add the rietveld pawley switch to the gui. I
think if there's already a structure, if it's switched from pawley back to rv, we can bring the
original structure back (ie save it)".

**Today.** The method is the `mode` line of the Text tab, which sets `ProjectDoc.mode` for every
phase. Two acts set it without asking: a typed cell in New project (`lib/wizard.ts:modeFor`) and
Adopt (`GuiSession.index_adopt`). No control shows or changes it.

**Earlier rulings that bind the place.** The old window showed the mode in its header. Yue dropped
it as clutter on 2026-11-10 and refused the status bar on 2026-11-11 (WP-2214, row 7 and
question 3). This request asks for a control, and those two places stay ruled out.

**The method is per phase.** `Phase.intensities` (WP-2321, ruled 2026-12-02) takes `"structure"`,
`"pawley"` or `"extracted"`, and acts under `mode="rietveld"`. TOPAS, GSAS-II, FullProf and MAUD
all set the method per phase (`docs/practice.md` § A structure-free phase beside a structural
one). Yue asked about the case on 2026-12-16, of the series workflow's first fit: "do we make
allowance for the fact that maybe we do one phase as pawley and one phase as rietveld?" (WP-2243).
That step names each phase's method, and nothing in the window sets it. The field also lives in the model, so a switch is one `edit_model` history node, and ⌘Z
and History cover it. `ProjectDoc.mode` is a setting that no checkout restores.

### Measured 2026-12-19

On the two shipped examples (`rietx.examples.build_example`, `[dev]`, darwin/arm64): fit by
Rietveld, switch, fit by Pawley, switch back, fit by Rietveld.

| Question | Fluorapatite (`fap`) | NAC + CaF₂ (`nac`) |
|---|---|---|
| Atom values and scale of the switched phase moved by the Pawley fit | none | none |
| Rwp: Rietveld, Pawley, Rietveld again (field, stored plan kept) | 9.25, 8.10, 9.25 % | 9.32, 8.56, 9.32 % |
| Largest gap between the two Rietveld answers, same plan | 0.016 esd | 0.003 esd |
| The same gap when Pawley ran `pawley_default` in place of the example's plan | 4.9 esd (`axial_sl`) | 0.003 esd |
| Every phase `"pawley"` under `mode="rietveld"`, against `mode="pawley"`, same plan | 0.08 esd | identical |

So the atoms already survive a switch, and nothing new has to be stored for them. Two things do
not come back:

- **The ticks.** A staged Pawley run leaves the phase's atom and scale rows unticked: 8 of 8 on
  fluorapatite. A plan sets its own flags, so Staged recovers. Together refines only what is
  ticked, so after a switch back it would hold the scale and every Biso. A switch with no staged
  run between keeps all 8, and so does a Together run.
- **A structure that Adopt replaced.** Adopt writes a one-atom placeholder over the whole model
  (`schemas.structure.lebail_scaffold`). The old structure is then only in the history.

The 4.9 esd row is the plan's doing. `pawley_default` freed five parameters the example's plan
holds, and their new values stayed.

Two defects on the same path, reproduced on `9884436d8`:

- **Undoing an Adopt leaves the project in Pawley.** `history_checkout` restores the seven atoms,
  and `ProjectDoc.mode` stays `"pawley"`.
- **`mode rietveld` is accepted over the placeholder.** `project_patch` takes it, and the fit
  ends `converged` at Rwp 64.1 % with one carbon atom. No diagnostic names the placeholder.
  `project_new` and `structure_patch` both refuse the same state. The Text tab's `apply` sets
  `doc.mode` with no check either (read, not run).

### Design

1. **The switch writes `Phase.intensities` on one phase**, through `GuiSession._edit`.
2. **Going to Pawley** keeps the atoms in place, held, as the field already does.
3. **Going back to Rietveld keeps the cell, widths and background the Pawley fit found.** That is
   what a Pawley fit before a Rietveld one is for. ⌘Z or History gives the exact earlier state.
4. **The ticks come back** for the rows Pawley held (`mode_fixed_path`), read from the last node
   on the first-parent path where this phase was `"structure"`. No stored format changes.
5. **After an Adopt, switching back restores the structure the history holds**: the phases of the
   last first-parent node whose phases are not placeholders, with their own cell, since an
   indexed cell can be in another setting or group. A phase with atoms added since the Adopt
   follows them. The instrument and background stay. It is an
   `edit_model` node whose label names the node it came from.
6. **With no structure anywhere** (a typed cell, or a project begun by indexing) the Rietveld row
   is greyed. Its reason says the phase has a cell and no atoms, and to add them from a CIF.
7. **A stored plan that is a preset's expansion is expanded again when the method changes**, by
   the switch, an Adopt, a mode edit or a checkout, because the plan is a setting no checkout
   restores. Pawley has one preset, so the Rietveld preset it replaces is kept by name in
   `ui["rietveld_plan"]` and comes back with the method. An edited plan is left alone. Otherwise `pawley_default`'s stages, which never free
   a scale, run on a Rietveld phase. The project's method is Pawley when every phase is.
8. **One representation.** Adopt and a typed cell mark their phase `"pawley"` and leave
   `ProjectDoc.mode` at `"rietveld"`, so undo covers them. A project whose stored mode is
   `"pawley"` is converted at its first switch by a node of its own that marks every phase, so one ⌘Z
   lands on all phases Pawley. The whole-fit mode's one extra act, R10's closing re-solve, moved no
   answer by more than 0.024 esd where it was widened (WP-2317, 2026-12-10). `"lebail"` projects keep their mode, and the switch is greyed there.

**Kind of ambiguity** (Rule 1): none acts unasked, because the person chooses the method. **Tier**:
named practice; no threshold. **Reference**: no independent measurement applies. The round trip
above verifies it.

## Non-goals

- Le Bail in the switch. The Text tab still takes it (Pawley leads, DESIGN-RULES Rule 5).
- Changing what `fit(mode=)` means, or any python default.
- PONKCS in the window. A phase holding `"extracted"` intensities says so and its switch is greyed,
  since leaving that state would drop its calibrated table.
- Putting a restored structure's atoms into an adopted cell.

## Tasks

- [x] A predicate beside `lebail_scaffold` that recognises its placeholder atom (label `X`, species
      `DUMMY_SPECIES`, at the origin). `project_patch` and the Text tab refuse `rietveld` over it, in
      `project_new`'s words. The run route refuses it too, beside `NoPhasesError`, since a checkout
      or an older project can reach the state without a settings edit.
- [x] The session verb: one phase, one method; design points 1 to 7, rehearsed first
      (`session.rehearse`), refused during a run. Its answer names what came back and from which node.
- [x] The ticks return (point 4).
- [x] Point 8. List every reader of `doc.mode` in `gui/session.py` first. Known: the foreign-export
      gate, which must ask whether the phases have atoms to write; `resolve_plan`'s substitution, which must
      see that every phase is Pawley; the series protocol; the preview.
- [x] `.rxt`: a phase whose method is not `"structure"` says so, under the field's own name,
      `intensities`. The parser, `lib/rxt.ts` and `test_textdoc` follow.
- [x] Where the switch sits: Yue chose (b) on 2026-12-20, from the review page. Options drawn: (a) two radio rows in the phase band's ⋯ menu, with the word
      "Pawley" on the band only while it applies; (b) the method as a word on every phase band that
      opens the menu; (c) a segmented choice inside the open phase section. Claude leans to (a):
      the band carries the word only when it is news, and the ⋯ already holds the phase's actions.
- [x] The frontend, its rows in the palette (`lib/palette.ts:menuCommands`), and the console echo.
- [x] Tests: the round trip on `fap` as below; undo of an Adopt; the restore after an Adopt; the
      greyed row; a `pawley`-mode project converted. A browser test clicks the switch.
- [x] The space group on the title line opens its dialog on a click (Yue, 2026-12-20: "I think that
      should also behave in a similar way"), and its `⋯` row goes, as an atom's did in WP-2388.
- [x] Manual: the GUI guide's phase menu, the quickstart's "asks for no intensity mode" passage, and
      `gui-power.md`'s route and grammar rows. Skill: none, since it adds no python surface.

## Acceptance

1. On `fap`, Rietveld, switch, Staged, switch back, Staged: every atom value is unchanged by the
   Pawley leg, and the two Rietveld answers agree within 0.1 esd on every parameter (0.016 measured).
2. The same trip ending in Together refines the 8 rows that were ticked before it.
3. Adopt a cell over `fap`, then switch to Rietveld: the seven atoms are back. ⌘Z after an Adopt
   gives a Rietveld project.
4. No project fits the placeholder atom by Rietveld from the window.
5. Yue approves the screens.

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
npm --prefix gui test && npm --prefix gui run check
.venv/bin/python -m ruff check src tests examples
```

## References

Pawley (1981), *J. Appl. Cryst.* 14, 357. The survey of per-phase methods is in `docs/practice.md`.

## Handover log

- **2026-12-20** — closed. Yue chose where the switch sits: each phase's title line now always says
  how the phase is fitted, and clicking that word changes it. He asked for the space group beside the
  name to work the same way, so clicking it opens the dialog that changes it. Clicking anywhere else
  on the line still folds the phase.
  - *Done.* `Params.svelte`: two menu buttons on the band; the fold button's box lies under the whole
    band, so no part of it stopped folding. The `⋯` loses both rows and keeps Rename…, Add atom… and
    Replace from CIF…; the palette keeps its commands for both. While edits are pending or a run is
    on, a click on the space group says why it waits. `gui/STYLE.md`'s Menu button row, the guide,
    the workflows page, the quickstart and the release note follow.
  - *Settled by Claude, Yue's to reverse.* The two rows leave the `⋯`: WP-2388 took an atom's label
    and species out of its menu when they became editable in place. The crystal system stays inside
    the space group's button, since the group decides it.
  - *Measured* (`[dev]`, darwin/arm64, beside other sessions' work; `main` at `286820c77` merged in):
    fast selection 18949 passed, 583 skipped, 31 xfailed, none failed, at a load of 20 to 45. Two browser cases
    (`test_undo_steps_back_across_an_applied_edit_and_a_run` and the background graph's stale hold) failed once at that load
    and passed 3 of 3 rerun alone. vitest 1202 passed, svelte-check 0. The browser files that touch the title line pass with
    playwright 1.66.1. The name and the symbol share a baseline to 0.01 px; a long name wraps.
  - *Found.* `test_every_row_of_the_section_is_reached[keys]` row 244 failed in 2 of 7 parallel runs and
    never alone. An explanation closes when its panel scrolls, and under load the scroll the test's own
    click makes is reported after the click. A scroll owed at the click closed it on demand, in code
    this branch does not touch. The test now waits for the scroll.
  - Next: nothing here. The gaps under the entry below stand, and none has been asked for.

- **2026-12-19 (2nd session)** — built, and waiting on one look. A person can now switch a phase
  between Rietveld and Pawley from the phase's `⋯` in the Parameters tab, and back, without losing
  anything: the atoms stay, the refine ticks return, and a structure replaced by an indexed cell
  comes back from the history. Undo takes any of it back. Building it also showed that `⌘Z` within
  a second of any model edit left the old picture on screen, which is fixed for every panel. What
  is open is where the switch sits, which is Yue's to choose from a page of pictures.
  - *Done.* `gui/method.py` (the rules), `GuiSession.structure_method`, the refusals at every route
    that could fit the placeholder, the plan following the method, the `.rxt` word, the panel, the
    palette rows, the manual section (`gui-workflows.md`), the release note. Option (a) is what is built.
  - *Measured* (`[dev]`, darwin/arm64, beside another session's suite; `main` at `6ebd019f7` merged in):
    fast selection 18943 passed, 589 skipped, 31 xfailed, none failed. 24 of the 25 added tests ran there
    (8.3 s in all, 5.6 s of it the `fap` round trip's three fits), and the browser one only with playwright; vitest 1200 passed; svelte-check 0. Browser files, run with a scratch
    playwright 1.66.1 since no job in CI runs them: all GUI files passed before the merge (44 + 120),
    and six of them, 70 cases, after it. `⌘Z` straight after a switch left the panel stale in 79 of 80
    tries, and in 0 of 80 once an edit woke the state stream. No full selection: nothing here moves a
    fit's number.
  - *Settled by Claude, Yue's to reverse.* A row Pawley holds draws the held mark and leaves the free
    count, while its stored tick stays for the switch back; the ticks drawn live had said 12 free where
    4 were. The Rietveld preset put aside is kept by name in `ui["rietveld_plan"]`. Phases with atoms
    added after an Adopt stay when the structure returns. A pattern-only project created as Pawley
    keeps the whole-fit mode until a cell is adopted, having no phase to mark. Adopt over a project
    in the old whole-fit mode converts it first, in its own step.
  - *Known and left.* A tie or hold on an atom that an Adopt removed does not return with the
    structure. Undoing an Adopt in a Le Bail project leaves it in
    Rietveld mode, since only the model is in the history. A TOPAS, FullProf or GSAS file of a Pawley phase with atoms is written, and does
    not say the phase was last fitted by Pawley.
  - *Review.* `/code-review high --fix`, two passes: an odd quote in a Pawley phase's name made the
    Text tab refuse every edit. Fixed, with a test. *Generality*: no row of the audit table changed,
    and the session added no threshold or unasked action, so the judge was not sent. *Reader output*:
    unchanged.
  - *Gotchas.* `test_gui_dist.py` fails locally without `RIETX_STALE_DIST=skip`, since the dist is
    main's to rebuild. `gui-guide.md` sits just under the page cap, so the next section goes elsewhere.
  - Next: Yue's pick on the review page
    ([2393](https://github.com/yue-here/rietx-review/blob/94a9c510930c3fd41fd3f795f012e5d905b49a2b/2393/README.md)).
    (a) closes the WP as it stands. (b) or (c) is a change to `Params.svelte` alone, with the menu
    test in `menus.test.ts` and the browser test following it.

- **2026-12-19** — created. A person will be able to change a phase between Rietveld and Pawley
  without editing text, and lose nothing by trying. Measuring first showed that the atoms already
  survive, so the work is the control, the ticks, the structure an Adopt replaced, and two
  defects. WP-2321 owned the control as one clause of its task 8. It is split out because it lands
  alone and 2321 waits on a TOPAS protocol ruling; 2321 now points here. Design points 3, 5 and 8
  are settled by Claude on the practice survey and the table above, and are Yue's to reverse.
  Next: task 1, then the review page.
