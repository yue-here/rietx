- **Going back to a step in the History also brings back its excluded regions, 2θ range, fit
  mode and plan.** `Restore`, `Branch from here…`, `Refinement.checkout` and
  `Refinement.branch` set the project's to the step's, and the next run uses them. One line says
  what changed. `⌘Z` still takes back one thing at a time (WP-1990). Before, the excluded regions stayed as they
  were, and after going back a single stage could use the step's range where a full fit used the
  project's.
- **`Restore` in the History goes back to the step whole** (WP-2140). It does what
  `Make current` in a row's menu did, and that entry is gone. The first row has `Restore` too. It used to load the step's values as pending edits, and to refuse a step from before
  an atom or a phase was added, removed or replaced.
- **Each step in a history file now stores its excluded regions, and in a project the mode and plan
  it was made under** (WP-1990, WP-2140). Files from earlier releases open as before. Going back to
  one of their steps leaves your excluded regions and plan alone, and says so for the regions. A release before this one refuses a file with the new steps.
- `rx.replay` and the curve of a step are drawn on the points its fit counted, whatever you exclude
  now. For a step that does not record its regions, `replay` reports `HISTORY_OTHER_CHANNELS` and
  the Report tab says `fitted over other channels` (WP-1990).
- **A step that ended with an atom on a special position is drawn as its fit.** On a half-occupied
  split pair that had closed onto its mirror, going back drew 24.1 % for a fit at 7e-8 %, and the
  CIF was written with no message. The atom now keeps the number of images the fit gave it
  (WP-1990).
