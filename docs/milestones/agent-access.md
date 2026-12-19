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
| 1 Watch | the GUI as a live viewer of a project an agent is refining, refinement switched off | 2391 |
| 2 Offer | a script finds the open window, reads its fit, works in a copy and offers the result as a branch | [2390](../wp/2390-an-agent-offers-its-work-to-an-open-window.md) |
| 3 See and point | the page shows an offer when it lands, with its Rwp, its reason, Compare and Make current; the page tells the server what the person has zoomed and selected, and the agent reads it | 2390 § Follow-ons, A and B |
| 3a Two modes | approval or auto, set by the person in the window; the notice, Compare and Accept of piece 3 came with it | [2392](../wp/2392-approval-and-auto-modes.md) |
| 4 Take over | a project knows who is writing it, refuses a second writer, and hands over from agent to person | 2390 § Follow-ons, C |
| 5 A door with a key | every route asks for a token, one check in front of all of them; `attach` loses its provisional mark only after it | 2390 § Follow-ons, D |
| 6 The extension | the Claude Desktop extension, for people who do not use Python | 2390 § Follow-ons, E |

The command-line verbs accepted on 2026-11-06 are row F there, and wait for someone who needs one.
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
   edits they have not applied or a fit running, has gone on to another step, or has already
   left what the proposal builds on. The history only grows, so a proposal left alone stays in
   it.
4. **The names are `rietx.gui.attach`, `AttachedGui` and `propose`.** Asked "Use attach,
   AttachedGui and propose?" on 2026-12-19, the maintainer answered "Yes, use those". The reason
   is in WP-2390 § Context.
5. **No chat in the app, and no sign-in to Anthropic through it** (ruled 2026-11-06). The agent
   runs beside the window.
6. **The extension is the one exception to having no MCP server** (2026-10-18,
   [DESIGN.md](../DESIGN.md)). The maintainer allowed it on 2026-12-19: "this mcp is allowed". He
   was answering a description of it as "a small add-on for people who don't use Python, and it
   lets Claude press a few buttons in the rietx window they have open". Coding agents keep the
   Python API. His condition of 2026-11-06 holds: an agent running the Python API must not be
   drawn into using the extension. The desktop app's Code tab is untested for that.

## Not in scope

A chat panel, the desktop app, a general remote-control API over HTTP, and an agent on another
machine.
