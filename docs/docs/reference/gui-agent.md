# Working with your agent in the window

Your coding agent can work on the project you have open. It fits in a copy of its
own and offers you the result. The `History` tab of the right panel holds both sides
of that work, among the steps they made. This page is for the person at the window.
{ref}`gui-attach` has the calls the agent makes. {doc}`gui-claude-desktop` has the add-on
for Claude Desktop.

## Working with your agent

Ask your agent to work in the open window. It reaches the window with
`rietx.gui.attach()`. A dot then marks the `History` tab, and a line at the tab's head
says what the agent is doing. The note box appears at the foot. With no agent attached
neither is there.

| The line says | Meaning |
|---|---|
| `Agent is waiting for you` | it gets your next note or answer at once |
| `Agent has read your note` | it has the note and has said nothing since |
| `Agent has read your answer` | it has your `Accept`, `Decline…`, `Go back…` or `Stop`, and has said nothing since |
| `Agent is working` | the last row of the list names the work |
| `Agent is fitting` | a fit runs in its copy |
| `Agent checks notes when you message it` | it gets your note the next time you write to it, or sooner if it looks by itself |

Each row says who did the work, `You` or `Agent`, and gives Rwp before and after a
fit. A row with neither name was made outside the window, or by an older version.
Click a row to see its steps. The row you stand at is tinted and marked `current`.
The three views and their buttons are in {ref}`gui-history`.

### Notes

Type in the box at the foot and press `Enter`. The note is marked `sent`, and then
`read` once the agent has it. If you have zoomed the graph, the note carries that 2θ
range, and the line under the box says so. At full scale it carries none.

The window shows what the agent changed and the titles it gives its work. The agent's
own replies stay where you talk to it.

(gui-agent-sees)=
### Asking about what you see

You can also ask in your agent's own window, as in "What is this peak?" The agent can read
which graph is up, the 2θ range you have zoomed to, and the values, atom, background point
or picked peak you have selected. So zoom to the peak or click the row, then ask. It cannot
see the pointer, or a tab you have left.

While an agent is attached, the status bar says what it can see now, as in
`Agent sees: 24.0–31.0° 2θ, atom O1`. With nothing zoomed or selected it names the graph.

| To keep from the agent | Do this |
|---|---|
| what the line names now | Click the `×` beside it. The range stays withheld until you zoom elsewhere, and the selection until you select something else. |
| everything, for good | Clear the `Agent` box in Settings. A click on the line opens Settings. The choice holds for all your projects. |

The agent is told that you withheld something, and never what it was. A note you send
then carries no 2θ range either. The agent can still read the project and its fit.

### Proposals

A proposal is a row with a title. The count beside the tab's name is how many wait.
While another tab is up, the status bar says `Agent proposes:` and the title. Click
that to open the tab.

`Compare`, at the right of its row as in every other, draws the proposed fit over yours in
violet, with its difference below. `Largest difference` then zooms to where the two fits
differ most, in esd.

| Button | Does |
|---|---|
| `Accept` | makes it the current step. `Go back…` returns to the step you last chose yourself. |
| `Decline…` | leaves your fit where it is, and asks for a reason. The reason is optional, and the agent reads it. |

You can change your mind. A proposal you declined keeps `Compare` and `Accept`, and so does
one you accepted and then left. That one is marked `you left it`. If you have refined since,
a line says that accepting goes to the proposal's own fit and that your later steps stay in
History. The agent is told that you accepted.

A proposal can change more than parameters. Its row names each 2θ range and excluded
region it offers, and each hold of yours it releases. Where it changes how a phase is
fitted, the row says so in the words of the Parameters panel's switch, as in
`Fits by Pawley`. Accepting applies them with the steps, and going back puts yours back. Where two fits count different
channels, the row gives one Rwp, because the two do not compare.

Nothing is deleted. Every proposal's steps stay in History. `⌘Z` goes back one step at a time.

If you ask the agent for a fit you declined or left, it offers the same step again,
and that row waits for your answer as it did before.

### Approval or auto

The menu beside the agent's line says what happens to a proposal.

| Mode | A proposal |
|---|---|
| `Approval` | waits for `Accept` or `Decline…` |
| `Auto` | becomes the current step as it arrives, and its row opens with the reason showing |

Every project opens in Approval. Only you can change the mode.

In Auto the window still asks you in five cases, and the row names the one that
applies. You have edits you have not applied. Your own fit was running. You have
gone on to another step since the agent took its copy. You declined or went back from
this proposal, or from one it builds on. The agent had not read your last note or answer.

### The agent's fit

While a fit runs in the agent's copy, its calculated curve is drawn under yours,
dashed, and moves at the end of each stage. The last row gives the stage and the Rwp.
`Stop` ends that fit and tells the agent. A fit in its last moments can still finish.
A fit over part of the pattern draws that part, and the row gives its range. A fit
that ends with no proposal leaves a row marked `not proposed`.

You can open another project while the agent works. Its fit goes on in its copy, and the
project bar shows the copy under the first project. The agent can offer its result once
you open that project again. Your notes, its rows and its running fit are then back in
History. The mode is Approval again. Closing the window ends this, since the window
keeps it in memory.
