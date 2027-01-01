# agent-access — an agent works in the project a person has open

**Opened 2026-12-19** by the maintainer: "Can we also begin work on the agent-GUI interface?"
[`../ROADMAP.md`](../ROADMAP.md) § agent-access carries the short prose, and the WP index
lists the rows. It is the second of the four steps accepted on 2026-11-06 (redesign, agent
access, desktop app, browser build).

A Claude session wrote this file the same day. The maintainer's words are quoted. The rest is
the session's wording.

## Aim

A scientist and their own agent share one refinement. The scientist sees what the agent does
in the window they already know, and decides what becomes their fit. The agent works through
the Python API it already knows.

## The sessions, as acceptance rows

Each design choice answers to one of these. A row is met when a real agent, told only what a
user's agent would be told, completes it on a public example and the person's window shows
what the row says.

| # | What the scientist says | Met when | Piece |
|---|---|---|---|
| 1 | "Refine this while I watch." | the window follows each stage of a project another process is fitting, and that project's files gain nothing from being watched | 1 |
| 2 | "I'm stuck. Look at what I have open and try something." | the agent reads the fit on the screen, tries on its own copy, and its steps appear beside the person's, which have not moved (approval mode) | 2, 3 |
| 3 | "What is this peak?" | the agent knows which range or row the person means without being told a number, answers from the fit on the screen, and changes nothing | 2, 3 |
| 4 | "Stop there, I'll take it from here." | the person goes on from the agent's last step in the same window, and no step of either is lost | 4 |
| 5 | The same as 2, from a person with no Python | it completes in Claude Desktop through the extension, and an agent in the desktop app's Code tab doing a Python task does not call the extension | 6 |

## The order

The viewer comes first by the maintainer's ruling of 2026-12-19: "One useful feature that I
feel I could build in first is just to have the GUI serve as what is currently done by rietx
watch, i.e. have a mode where we disable the refinement functionality and just have it as a
live viewer for what agentic refinement is doing in a project." Each later piece is a step
out of it.

| Piece | What it builds | WP |
|---|---|---|
| 1 Watch | the GUI as a live viewer of a project an agent is refining, refinement switched off | [2391](../wp/2391-the-gui-as-a-live-viewer.md) |
| 2 Offer | a script finds the open window, reads its fit, works in a copy and offers the result as a branch | [2390](../wp/2390-an-agent-offers-its-work-to-an-open-window.md) |
| 3 See and point | the page shows an offer when it lands, with its Rwp, its reason, Compare and Make current; the page tells the server what the person has zoomed and selected, and the agent reads it | [2401](../wp/2401-an-attached-agent-reads-what-the-person-is-looking-at.md) (what the person looks at), [2402](../wp/2402-a-proposal-names-the-agent-that-made-it.md) (which agent proposed) |
| 3a Two modes | approval or auto, set by the person in the window; the notice, Compare and Accept of piece 3 came with it | [2392](../wp/2392-approval-and-auto-modes.md) |
| 3b The panel | one list in the right panel: notes, turns and proposals, the agent's fit drawn live | [2398](../wp/2398-the-agent-panel.md) |
| 3c History beside it | One History tab in the right panel holds every step and the agent's work, in three views, and an offer declined or left can still be accepted | [2417](../wp/2417-history-in-the-right-panel-and-an-offer-accepted-after-all.md) |
| 4 Take over | a project knows who is writing it, refuses a second writer, and hands over from agent to person | [2397](../wp/2397-one-writer-per-project.md) |
| 5 A door with a key | every route of `rietx gui` asks for a key, one check in front of all of them; `attach` loses its provisional mark only after it. `rietx watch` and `rietx compare` ask for none (ruled 2026-12-22: "no key for now"), until people run rietx on shared machines | [2403](../wp/2403-every-gui-route-asks-for-a-key.md) |
| 6 The extension | the Claude Desktop extension, for people who do not use Python | [2404](../wp/2404-the-claude-desktop-extension.md) |

The command-line verbs accepted on 2026-11-06 are WP-2405, filed from row F there. They wait for someone who needs one.
Pieces 3 to 5 may be built in any order. Piece 6 comes last because it uses the others: the
key, the offer and what the page shows of it.

## The rules

1. **One writer per project.** Two processes that write one `.rex` lose a step without a
   message (measured, WP-2390 § The facts). Everyone else watches or offers.
2. **The Python API is the interface.** The agent gets a real `Project`, so nothing is
   re-exposed as a second, smaller API (WP-1303).
3. **The person chooses whether a proposal waits for them.** The maintainer, 2026-12-19: "I think
   there should be the option of the branch or directly. My inspiration on this would be current
   coding agents which have auto mode versus approval mode." WP-2392 builds the two modes. The
   rest of this rule is settled by Claude as the reading of it, put to him and not corrected.
   Approval is the default: the branch waits and the person's fit does not move. The person
   sets the mode in the window, and the agent never does. Auto adds the same branch and makes it
   current, with the old fit one step away in History. Auto asks instead when the person has
   edits they have not applied or a fit running, has gone on to another step, has already
   left what the proposal builds on, or has sent a note or answer the agent has not read. The history only grows, so a proposal left alone stays in
   it.
4. **The names are `rietx.gui.attach`, `AttachedGui` and `propose`.** Asked "Use attach,
   AttachedGui and propose?" on 2026-12-19, the maintainer answered "Yes, use those". The reason
   is in WP-2390 § Context.
5. **The app hosts no model, and nobody signs in to Anthropic through it** (ruled 2026-11-06).
   The agent runs beside the window and answers there. On what the window shows of the agent, the
   maintainer ruled on 2026-12-19: "Changes only in the window." So the window shows a
   proposal's title, its reason and what it changed, and none of the agent's replies. Asked the
   same day "May the window have a box for notes from you to the agent?", he answered "Yes, we
   can have a note box." Until then this rule read "No chat in the app". Those were this file's
   words for the 2026-11-06 ruling, and they forbade more than he had ruled.
6. **The extension is the one exception to having no MCP server** (2026-10-18,
   [DESIGN.md](../DESIGN.md)). The maintainer allowed it on 2026-12-19: "this mcp is allowed". He
   was answering a description of it as "a small add-on for people who don't use Python, and it
   lets Claude press a few buttons in the rietx window they have open". Coding agents keep the
   Python API. His condition of 2026-11-06 holds: an agent running the Python API must not be
   drawn into using the extension. The desktop app's Code tab is untested for that.

## The panel

Planned on 2026-12-19 in a session with the maintainer, after pieces 1, 2 and 3a were built or
drafted. He asked for "a separate agent control dialog panel in the same vein as current LLM
chatbot dialogues, so that the user can see the flow of changes", and pictured "our history
tree, but condensed into larger semantic nodes". A fresh Opus agent reviewed the plan against
the code before he ruled on it. The third column holds what that review settled. None of it is
built.

What he said, in order:

- "Changes only in the window." It is rule 5.
- On following the agent's fit: "If stage by stage is not expensive, it would be good to see
  the live changes that the agent are making." It adds no time to a fit, since every fit already
  records its curves at each stage.
- On a file explorer: "what they want to see is an overview of the project. But sometimes
  that's grounded by knowing what's happening to the files."
- "we should build for the claude desktop user also."
- "ok your proposed changes, but run a review of your plan first". The proposals were a record
  on each step of how it was made, a `title` beside `why` on `propose`, and a prototype of the
  agent's fit drawn live from its copy.
- "Yes, we can have a note box."

| Part | What it builds | What the review settled |
|---|---|---|
| A title | `propose(copy, why, title=...)`. The title is required and at most 60 characters, and an empty or longer one is refused before any work. A row shows the title, and the reason shows when the row is opened | The title is its own key in the step's `notes`. The step's `label` already holds the reason, and the person's Note… overwrites it |
| Who made a step | The window marks each step it commits, and a proposal is marked already. The page labels them You and Agent. A step with neither mark gets no label | The mark is a `notes` key, so the stored format does not change and an older rietx still opens the project. It is left out of the comparison that matches a copy's steps to the person's. A test walks every route that commits a step |
| Turns | One press of Refine, one proposal, or a run of hand edits is one row in History, opened to see its steps. The row carries Rwp before and after and the counts of parameters freed and held, computed by rietx from the steps | A call id is written as a `notes` key at commit, because the steps of one press cannot be recovered from what they carry today. Python computes the grouping, in the history the page already reads |
| The agent's fit, live | The window draws the calculated curve of a fit running in the agent's copy, dashed, at each stage, with Stop | A prototype comes first. `copy_project()` puts a copy in a folder the window owns, and the window looks there, so no route takes a path. It uses WP-2391's run reader, which first comes out of the watching window's class. A copy fitted over another range draws part of a curve, and the row says so |
| Notes to the agent | A box in the panel, present while an agent is attached. A note carries what the person has zoomed or selected (the range in view. An agent reads the selection, and the view without a note, from `attach().view`, WP-2401. A note's own selection is an open question in WP-2402). Declining a proposal can carry a reason. A call that waits lets an agent sleep until a note or a decision arrives | A reason is a note beside the answer WP-2392 writes, and `Proposal.status` gains no value. A note on a step is an annotation, and a free note lives in the window's memory. One call to the window is capped at 120 s, so the wait repeats |
| A released hold | An offer that releases a hold the person set says so in its row | A hold binds a plan. An agent can release one in its copy |

**Rule 1 is enforced since WP-2397** (PR #2411). A second window, or an agent that fits a
project a person has open, is refused before any work and told who has it.

**The order, as ruled on 2026-12-19 after the prototype.** The maintainer lifted his hold on
WP-2391 and WP-2392 ("go on everything") and expects "more testing to work out all of the
kinks". WP-2392 came first, since the panel builds on it. Row C follows. Then the panel: the three `notes`
keys, the feed tab with its note states, and settings in a proposal. WP-2391 follows for
many-pattern work, showing an agent's series in the Series workflow's graphs. The extension is
last. The sections below say what the prototype and his later rulings changed in each.

**The intended flow for one pattern.** The person asks their agent to refine. The agent creates
the project, opens the window on it, fits on a copy and proposes. The person watches, or starts
editing. The watching window of piece 1 stays for a series, which has no path through a copy,
and for a fit that began before a window was open.

**The Claude Desktop user.** Claude's own sandbox runs on Anthropic's servers and cannot reach
a server on the person's machine ([Cowork safety](https://claude.com/docs/cowork/safety.md), read
2026-12-19). The extension runs on that machine. Nothing pushes into a Desktop chat, so Claude
learns of a note when it next calls a tool, and every tool brings it (WP-2404). The extension presses five buttons in the window and
runs no code Claude writes (ruled 2026-12-23: "build a, and let me try it"). The choice was between
that and Python through the app's own interpreter, as Blender's connector does inside Blender.

**The explorer** is [WP-2438](../wp/2438-the-project-bar.md), built 2026-12-31. It is a list of projects, each with the agent's copies and
its live runs under it, and its files one click down.

### What a prototype changed

A throwaway prototype was built the same day on branch `mvp-agent-panel`, which is never to
merge. The maintainer drove the window while a Claude session played the agent from Python.
Notes, accepts, declines and a go-back each reached the agent within 0.1 s. He then ruled:

- "the agent interaction should be in the right side panel rather than the console. users will
  want to view the fit on one side and view the chat on the other." The feed is a tab of the
  right panel, and the Turns view leaves History.
- "the user messages should be positioned in chronological order with the agent actions." The
  feed is one list in time order, and the note box sits at its foot.
- "It will be important to have immediate feedback when the agent starts to work." A note shows
  that it was sent, then that the agent read it. The agent then sends a working title of at
  most 60 characters. A line says whether an agent is waiting on the window.
- "The initial proposed fit in dotted gray is quite difficult to view against the data." A
  proposal is drawn in a colour, with its difference curve, and the graph can zoom to where the
  two fits differ most. He added that "the individual peaks view might become more useful in
  agent mode". He chose violet on 2026-12-20.
- "any autonomous fitting process can be led by the agent. So, for example, switching to poly
  mode, adding excluded zones, adding other phases. These should all be possible." He meant
  Pawley mode. This amends what WP-2390 built. There a proposal carries steps, the mode, the 2θ
  limits and the excluded regions stay the person's, and the agent is only warned. In the trial
  he asked the agent to exclude the pattern below 20°, accepted its proposal, and the window
  moved to the refitted step with nothing excluded. A proposal therefore offers its settings
  with its steps, the row names each one, and accepting applies both. One that differs in a
  setting it does not offer is refused. A new phase is a step already and needs nothing new.

What the trial found beyond his rulings:

| Finding | What follows |
|---|---|
| A fit the agent tried and did not offer drew live and then left nothing | The agent closes a try with a title, and the feed keeps a row "no proposal". A finished or stopped fit leaves a row too |
| In auto mode a proposal lands with its reason folded away, and he asked why | A proposal that lands by itself opens with its reason showing |
| A note sent at full zoom carried the whole pattern as its range | It carries no range |
| A decline with no reason gives the agent nothing to act on | The agent offers nothing more until the person writes, in a note or in its chat. They may have gone back only to look at their own fit. Asked for that fit, the agent offers it again and the same step waits (WP-2404, his trial of 2026-12-23) |
| While the agent fits it cannot wait on the window, so the line says nobody is listening | The line needs a third state |
| At full scale the proposal's curve covers the data and the last fit | Open, and his to judge |
| Console and Report stay in the bottom panel in the prototype | They stay there. He moved History out of it on 2026-12-23: "I think the history panel should be moved out of console and into the right panel". The same day he chose one History tab for the steps and the agent's work, as a list, a graph or a table (WP-2417) |

The two calls the prototype added, `working(title)` and `no_offer(title)`, carry prototype
names. The names are the maintainer's, and he has ruled on them
(§ What he chose on the built panel).

### Many patterns

Ruled the same day. The maintainer expects "a reasonable number of people doing single fits,
but also many people doing series, batch, sequential, or other multiple pattern fits". Those
people hold a folder of pattern files in their instrument's format, perhaps instrument
parameters, and their own notes on the experiment. Because that layout differs every time:

- "agents should be responsible for discovering the structure of the data and planning the
  strategy."
- "What I want the GUI to do is to just serve as a window for the user to look into what's
  happening. Potentially to pass a note to the agent".
- "for this type of work, it should primarily just provide visibility rather than
  functionality."

What follows from it:

| Consequence | Detail |
|---|---|
| The window gains no further series set-up | It already has a Series workflow for a series a person sets up by hand: add files, give each its value on the series axis, sort, run, and read the Trends and Map graphs (`docs/docs/reference/gui-workflows.md` § Series). He confirmed it: "we do have series fitting in the GUI for simple series". That stays. Nothing is added for a layout it cannot express. The agent handles those through the python API |
| The read-only viewer of piece 1 is the window for this work | It shows whatever the agent runs, from the record every fit already writes. A series reuses the Series workflow's Pattern, Trends and Map graphs, which already draw the trends and the stepped fits he looks at first. A batch and a joint fit have no view yet. A run of a kind with no view still shows its title, state and last curve |
| A series has no accept | The proposal, with its accept and decline, stays the path for one pattern in a project the person owns |
| A note is the one thing the person sends | It carries what they are looking at: the run, the pattern and the 2θ range. Stop stays |
| The agent's organisation of the data is shown | "I think showing the agent's organization of the data is valuable." A wrong order or a wrong axis value fits every pattern well and falsifies the trend. The Series workflow's Patterns table already lists each file, its place in the order and its axis value. An agent's series fills that table, with a line saying where the order and the values came from |
| The explorer lists the agent's runs | It does not organise the person's folder |

He called these ideas "still quite tentative", so this section is a direction and not yet a
plan. When a series ends he looks first at "parameter trends and maybe scroll through the fits
to see that they are fitting properly". One reason for the viewer is that people often ask
Claude for plots after an autonomous refinement. He is unsure whether a series' plots are
constrained enough for the window to offer directly, as a single fit's are.

### What he chose on the built panel

On 2026-12-20 the maintainer answered the five questions on WP-2398's pictures with "your leans on the agent panel."
He took each recommendation put to him:

- the proposed fit is violet, and so is any step compared in History;
- it lies over the last fit;
- Console and Report stay in the bottom panel;
- the Approval or Auto menu sits at the head of the Agent tab (since 2026-12-23 of History, which
  holds the agent's work, WP-2417);
- the names are `working`, `finish_without_proposal`, `wait_for_reply`, `Reply`, `unread`, `title`
  and `project_settings`, the last on `propose` and on `Proposal`.

### What he chose on the viewer

On 2026-12-20 he answered the four questions on WP-2391's pictures with "Yes to all", taking each
lean put to him:

- a series writes each pattern's values and curves beside its run record, at the cost recorded in
  [WP-2391](../wp/2391-the-gui-as-a-live-viewer.md) § Answered by the maintainer;
- a series inside a project records its values and no curves;
- the option is `--watch`, for a project or a folder;
- the watching window's top bar is tinted and starts with an eye and the word Watching.

### Settled by Claude

| Call | Grounds | The alternative |
|---|---|---|
| The record of who made a step is a `notes` key | WP-2390 stored a proposal's reason the same way, and Rule 5 builds the smallest thing. The maintainer had said yes in outline to a stored field, and was told of the change | a typed field on the step, which an older rietx would refuse |
| The row does not say where on the pattern the fit changed | no step stores a curve, so it costs two rebuilds of the model for each turn, and it would be a new heuristic. Compare draws both curves | compute it when a row is opened |
| `title` is required | Rule 4, *A new API*: a call the window cannot show is refused before any work | optional, with the reason's first line shown in its place |

## Not in scope

A panel that shows the agent's replies or hosts a model, the desktop app, a general
remote-control API over HTTP, and an agent on another machine.
